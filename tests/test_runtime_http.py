from types import SimpleNamespace
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from homeassistant.core import SupportsResponse

from custom_components.eink_display.const import DOMAIN
from custom_components.eink_display.http import DeviceView, DisplaysView, ManagementView
from custom_components.eink_display.image import DisplayImage


async def test_cached_render_and_image_entity(runtime, hass, now):
    runtime.settings = {**runtime.settings, "page": "text"}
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


async def test_calendar_service_aggregation_and_cache(runtime, hass, now):
    calls = []

    async def events(call):
        calls.append(call.data)
        return {
            call.data["entity_id"]: {
                "events": [
                    {
                        "start": "2026-12-09T14:00:00+01:00",
                        "end": "2026-12-09T15:00:00+01:00",
                        "summary": "Termin",
                    }
                ]
            }
        }

    hass.services.async_register(
        "calendar", "get_events", events, supports_response=SupportsResponse.ONLY
    )
    runtime.settings = {**runtime.settings, "calendar_entities": ["calendar.one", "calendar.two"]}
    data = await runtime.snapshot(now, "kalender")
    assert len(data["events"]) == 2
    await runtime.snapshot(now, "kalender")
    assert len(calls) == 2


async def test_weather_failure_keeps_current_observation(runtime, hass, now):
    hass.states.async_set("weather.house", "rainy", {"temperature": 5})
    runtime.settings = {**runtime.settings, "weather_entity": "weather.house"}
    data = await runtime.snapshot(now, "wetter")
    assert data["weather"]["attributes"]["temperature"] == 5
    assert data["warnings"]


async def test_device_protocol_permissions_and_ack(runtime, hass):
    runtime.settings = {**runtime.settings, "page": "text"}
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
    runtime.entry.options = {**runtime.settings, "page": "text", "text": "Neue Seite"}
    await runtime.reconfigure()
    assert runtime.page == "text"
    assert runtime.revision
