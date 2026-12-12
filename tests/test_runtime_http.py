import hashlib
import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from custom_components.eink_display.const import DOMAIN
from custom_components.eink_display.http import DeviceView, DisplaysView, ManagementView
from custom_components.eink_display.image import DisplayImage
from custom_components.eink_display.settings import validate


async def test_cached_render_and_image_entity(runtime, hass, now):
    runtime.settings = {**runtime.settings, "page": "fahrplan"}
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        await runtime.ensure()
        original = runtime.png
        with patch(
            "custom_components.eink_display.runtime.render",
            side_effect=AssertionError("Unexpected rendering"),
        ):
            await runtime.ensure()
        image = DisplayImage(hass, runtime)
        assert await image.async_image() is original
        assert image.image_last_updated == now
        assert runtime.due > now.timestamp()
        assert "device_key" not in str(runtime.summary())


async def test_weather_failure_keeps_current_observation(runtime, hass, now):
    hass.states.async_set("weather.house", "rainy", {"temperature": 5})
    runtime.settings = {**runtime.settings, "weather_entity": "weather.house"}
    data = await runtime.snapshot(now, "wetter")
    assert data["dashboard_tiles"][0]["value"] == "5,0"
    assert data["warnings"]


async def test_device_protocol_permissions_and_ack(runtime, hass):
    runtime.settings = {**runtime.settings, "page": "fahrplan"}
    await runtime.ensure()
    hass.data[DOMAIN] = {"entries": {runtime.entry.entry_id: runtime}}
    app = web.Application()
    view = DeviceView(hass)

    async def handler(request):
        return await getattr(view, request.method.lower())(request, **request.match_info)

    app.router.add_route("*", view.url, handler)
    async with TestClient(TestServer(app)) as client:
        base = "/api/eink_display/device/display-one/"
        assert (await client.get(base + "status")).status == 401
        headers = {"X-Eink-Key": "another-display-key"}
        assert (await client.get(base + "status", headers=headers)).status == 401
        headers = {"X-Eink-Key": "test-key-one"}
        response = await client.get(base + "status", headers=headers)
        result = await response.json()
        assert len(result["revision"]) == 24
        assert runtime.last_seen is not None
        assert (await client.get(base + "image?revision=old", headers=headers)).status == 409
        response = await client.get(base + "image?revision=" + result["revision"], headers=headers)
        assert response.content_type == "image/png"
        assert await response.read() == runtime.png
        assert (
            await client.post(base + "ack", json={"revision": "old"}, headers=headers)
        ).status == 409
        assert runtime.last_ack is None
        assert (
            await client.post(base + "ack", json={"revision": result["revision"]}, headers=headers)
        ).status == 200
        assert runtime.ack_revision == runtime.revision
        assert runtime.last_ack is not None


async def test_receiver_can_distinguish_new_content_from_page_changes(runtime, hass, now):
    runtime.settings = validate(
        {
            "page": "wetter",
            "schedule_enabled": False,
            "alternative_page": "fahrplan",
        }
    )
    hass.data[DOMAIN] = {"entries": {runtime.entry.entry_id: runtime}}
    app = web.Application()
    view = DeviceView(hass)

    async def handler(request):
        return await getattr(view, request.method.lower())(request, **request.match_info)

    app.router.add_route("*", view.url, handler)
    base = "/api/eink_display/device/display-one/"
    headers = {"X-Eink-Key": "test-key-one"}
    async with TestClient(TestServer(app), headers=headers) as client:
        async def frame():
            status = await (await client.get(base + "status")).json()
            image = await client.get(base + "image", params={"revision": status["revision"]})
            assert image.status == 200
            assert hashlib.sha256(await image.read()).hexdigest()[:24] == status["revision"]
            return status

        with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now) as clock:
            first = await frame()
            assert first["page"] == "wetter"
            assert await frame() == first
            clock.return_value = now + timedelta(minutes=1)
            await client.post(base + "refresh")
            later = await frame()
            assert later["page"] == first["page"] and later["revision"] != first["revision"]
            await client.post(base + "next")
            train = await frame()
            assert train["page"] == "fahrplan" and train["revision"] != later["revision"]
            stale = await client.get(base + "image", params={"revision": later["revision"]})
            assert stale.status == 409
            await client.post(base + "previous")
            assert await frame() == later
            runtime.entry.options = {"page": "off", "schedule_enabled": False}
            await runtime.reconfigure()
            blank = await frame()
            assert blank["page"] == "off" and blank["revision"] != later["revision"]
            await client.post(base + "refresh")
            assert await frame() == blank


async def test_existing_receiver_export_preserves_connection_and_requires_admin(runtime, hass):
    runtime.entry.data.update(api_key="test-api", ota_password="test-ota")
    hass.data[DOMAIN] = {"entries": {runtime.entry.entry_id: runtime}}
    view = ManagementView(hass)
    request = {"hass_user": SimpleNamespace(is_admin=False)}
    with pytest.raises(web.HTTPForbidden):
        await view.get(request, runtime.entry.entry_id, "firmware")
    request["hass_user"].is_admin = True
    for _ in range(2):
        response = await view.get(request, runtime.entry.entry_id, "firmware")
        assert response.headers["Cache-Control"] == "no-store"
        yaml = json.loads(response.text)["yaml"]
        assert 'device_name: "eink-isplay-one"' in yaml
        assert 'display_server: "http://homeassistant.local:8123/api/eink_display/device/display-one"' in yaml
        assert 'display_key: "test-key-one"' in yaml and 'key: "test-api"' in yaml
        assert 'password: "test-ota"' in yaml and "!secret wifi_password" in yaml
        assert "@@" not in yaml


async def test_management_requires_admin(runtime, hass):
    hass.data[DOMAIN] = {"entries": {runtime.entry.entry_id: runtime}}
    app = web.Application()

    @web.middleware
    async def user(request, handler):
        request["hass_user"] = SimpleNamespace(is_admin=request.headers.get("Test-Admin") == "yes")
        return await handler(request)

    app.middlewares.append(user)
    for view in (DisplaysView(hass), ManagementView(hass)):

        async def handler(request, view=view):
            return await getattr(view, request.method.lower())(request, **request.match_info)

        app.router.add_route("*", view.url, handler)
    async with TestClient(TestServer(app)) as client:
        assert (await client.get("/api/eink_display/displays")).status == 403
        headers = {"Test-Admin": "yes"}
        assert (await client.get("/api/eink_display/displays", headers=headers)).status == 200
        response = await client.post(
            "/api/eink_display/manage/display-one/settings",
            json={"base_url": "file:///etc/passwd"},
            headers=headers,
        )
        assert response.status == 400


async def test_stop_removes_timer(runtime):
    await runtime.start()
    assert runtime.unsub is not None
    await runtime.stop()


async def test_reconfigure_changes_page(runtime):
    runtime.entry.options = {**runtime.settings, "page": "wetter", "dashboard_title": "Neue Seite"}
    await runtime.reconfigure()
    assert runtime.page == "wetter"
    assert runtime.revision
