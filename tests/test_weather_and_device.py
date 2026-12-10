from copy import deepcopy
from datetime import timedelta
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from homeassistant.core import SupportsResponse
from PIL import Image

from custom_components.eink_display.const import DEFAULTS, DOMAIN
from custom_components.eink_display.http import DeviceView, ManagementView
from custom_components.eink_display.renderer import Canvas, render
from custom_components.eink_display.settings import validate


def station_settings():
    return validate(
        {
            "page": "wetter",
            "schedule_enabled": False,
            "weather_forecast_hours": 0,
            "weather_fields": [
                {
                    "metric": "temperature",
                    "entity": "sensor.outside",
                    "label": "Außen",
                    "decimals": 1,
                },
                {
                    "metric": "precipitation",
                    "entity": "sensor.rain",
                    "label": "Regen heute",
                    "decimals": 2,
                },
            ],
        }
    )


async def test_station_only_units_zero_and_unavailable(runtime, hass, now):
    runtime.settings = station_settings()
    hass.states.async_set("sensor.outside", "45.5", {"unit_of_measurement": "°F"})
    hass.states.async_set("sensor.rain", "0", {"unit_of_measurement": "mm"})
    with patch.object(runtime, "service", side_effect=AssertionError("No weather provider needed")):
        snapshot = await runtime.snapshot(now, "wetter")
    assert snapshot["weather_fields"] == [
        {"label": "Außen", "value": "45,5", "unit": "°F"},
        {"label": "Regen heute", "value": "0,00", "unit": "mm"},
    ]
    assert all(warning.startswith("Akku:") for warning in snapshot["warnings"])
    hass.states.async_set("weather.house", "sunny", {"temperature": 99})
    runtime.settings["weather_entity"] = "weather.house"
    hass.states.async_set("sensor.outside", "unavailable")
    snapshot = await runtime.snapshot(now, "wetter")
    assert snapshot["weather_fields"][0]["value"] == "–"  # Never silently change source.
    assert any("sensor.outside" in warning for warning in snapshot["warnings"])
    assert snapshot["weather_fields"][1]["value"] == "0,00"


async def test_weather_mixed_forecast_cache_and_disabled(runtime, hass, now):
    runtime.settings = validate({"weather_entity": "weather.house"})
    runtime.settings["weather_fields"][0]["entity"] = "sensor.outside"
    hass.states.async_set("sensor.outside", "8.4", {"unit_of_measurement": "°C"})
    hass.states.async_set("weather.house", "sunny", {"temperature": 99, "humidity": 73})
    calls = []

    async def forecasts(call):
        calls.append(call.data)
        return {"weather.house": {"forecast": [{"datetime": now.isoformat(), "temperature": 10}]}}

    hass.services.async_register(
        "weather", "get_forecasts", forecasts, supports_response=SupportsResponse.ONLY
    )
    a = await runtime.snapshot(now, "wetter")
    b = await runtime.snapshot(now + timedelta(minutes=5), "wetter")
    assert a["weather"]["forecast"] == b["weather"]["forecast"]
    assert a["weather_fields"][0]["value"] == "8,4"
    assert a["weather_fields"][1]["value"] == "73"
    assert calls == [{"entity_id": "weather.house", "type": "hourly"}]
    runtime.settings["weather_forecast_hours"] = 0
    await runtime.snapshot(now + timedelta(hours=1), "wetter")
    assert len(calls) == 1


@pytest.mark.parametrize("value", ["nan", "inf", "-inf", "unknown", "abc"])
async def test_invalid_sensor_values_are_not_numbers(value, runtime, hass, now):
    runtime.settings = station_settings()
    hass.states.async_set("sensor.outside", value)
    assert (await runtime.snapshot(now, "wetter"))["weather_fields"][0]["value"] == "–"


@pytest.mark.parametrize(
    "change",
    [
        {"weather_forecast_hours": 4},
        {"weather_forecast_hours": True},
        {"weather_layout": "html"},
        {"weather_title": " "},
        {"weather_fields": []},
        {"weather_fields": DEFAULTS["weather_fields"] * 3},
        {"weather_fields": [{"metric": "custom", "entity": "", "label": "X", "decimals": 0}]},
        {
            "weather_fields": [
                {"metric": "temperature", "entity": "switch.relay", "label": "X", "decimals": 0}
            ]
        },
        {"alternative_page": "off"},
        {"alternative_page": []},
        {"alternative_duration": 0},
    ],
)
def test_invalid_new_settings_rejected(change):
    with pytest.raises(ValueError):
        validate(change)


@pytest.mark.parametrize("layout", ["hero", "grid"])
@pytest.mark.parametrize("forecast_hours", [0, 3])
def test_six_weather_values_fit_body(layout, forecast_hours, now):
    settings = validate({"weather_layout": layout, "weather_forecast_hours": forecast_hours})
    fields = [{"label": "Messwert " + str(i), "value": "1234,56", "unit": "hPa"} for i in range(6)]
    snapshot = {
        "page": "wetter",
        "now": now,
        "weather_fields": fields,
        "weather": {"state": "sunny"},
    }
    calls = []
    original = Canvas.text

    def record(self, x, y, value, size=28, bold=False, width=None):
        calls.append((x, y, value, size))
        return original(self, x, y, value, size, bold, width)

    with patch.object(Canvas, "text", record):
        png = render(snapshot, settings)
    assert Image.open(BytesIO(png)).mode == "1"
    values = [call for call in calls if str(call[2]).startswith("1234")]
    assert len(values) == 6
    assert all(
        20 <= x < 780 and y + size < (299 if forecast_hours else 438) for x, y, _, size in values
    )


def test_off_is_fully_white_and_revision_independent_of_footer(now):
    settings = validate({"page": "off"})
    png = render({"page": "off", "now": now, "battery": 89, "warnings": ["error"]}, settings)
    assert Image.open(BytesIO(png)).getextrema() == (255, 255)
    assert png == render({"page": "off", "now": now + timedelta(days=1)}, settings)


async def test_off_interval_and_calendar_resume(runtime, now):
    off = {
        "days": list(range(7)),
        "start": "12:00",
        "page": "off",
        "interval": 60,
        "alternative_page": "",
    }
    resume = {**off, "start": "16:00", "page": "fahrplan", "interval": 300}
    runtime.settings = validate({"page": "fahrplan", "weekly_schedule": [off, resume]})
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        await runtime.ensure()
    assert runtime.page == "off"
    assert runtime.due == now.replace(hour=16).timestamp()
    with patch(
        "custom_components.eink_display.runtime.dt_util.utcnow", return_value=now.replace(hour=16)
    ):
        await runtime.ensure()
    assert runtime.page == "fahrplan"
    runtime.settings["exception_calendar"] = "calendar.free"
    runtime.settings["exception_schedule"] = [off, resume]
    events = {"calendar.free": [{"start": "2026-12-09", "end": "2026-12-10"}]}
    from custom_components.eink_display.schedule import resolve

    assert resolve(now, runtime.settings, events)["page"] == "off"
    assert resolve(now.replace(hour=16), runtime.settings, events)["page"] == "fahrplan"


async def test_alternatives_return_without_changing_plan(runtime, now):
    runtime.settings = validate({"alternative_duration": 60})
    original = deepcopy(runtime.settings)
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        await runtime.alternative("next")
        assert runtime.page == "wetter"
        await runtime.alternative("previous")
        assert runtime.page == "fahrplan" and runtime.override is None
        await runtime.alternative("previous")
        assert runtime.page == "wetter"
    with patch(
        "custom_components.eink_display.runtime.dt_util.utcnow",
        return_value=now + timedelta(seconds=60),
    ):
        await runtime.ensure()
    assert runtime.page == "fahrplan" and runtime.override is None
    assert runtime.settings == original


async def test_plan_boundary_ends_alternative(runtime, now):
    runtime.settings = validate(
        {
            "page": "off",
            "weekly_schedule": [
                {
                    "days": list(range(7)),
                    "start": "00:00",
                    "page": "fahrplan",
                    "interval": 300,
                    "alternative_page": "wetter",
                },
                {
                    "days": list(range(7)),
                    "start": "13:01",
                    "page": "off",
                    "interval": None,
                    "alternative_page": "",
                },
            ],
        }
    )
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        await runtime.alternative("next")
        assert runtime.override
    with patch(
        "custom_components.eink_display.runtime.dt_util.utcnow",
        return_value=now + timedelta(minutes=1),
    ):
        await runtime.ensure()
    assert runtime.page == "off" and runtime.override is None


async def test_preview_isolated_and_telemetry_authorized(runtime, hass):
    runtime.settings = validate({"page": "fahrplan", "schedule_enabled": False})
    await runtime.ensure()
    before = runtime.png, deepcopy(runtime.settings), runtime.revision
    hass.data[DOMAIN] = {"entries": {runtime.entry.entry_id: runtime}}
    app = web.Application()

    @web.middleware
    async def user(request, handler):
        request["hass_user"] = SimpleNamespace(is_admin=request.headers.get("Test-Admin") == "yes")
        return await handler(request)

    app.middlewares.append(user)
    for view in (ManagementView(hass), DeviceView(hass)):

        async def handler(request, view=view):
            return await getattr(view, request.method.lower())(request, **request.match_info)

        app.router.add_route("*", view.url, handler)
    async with TestClient(TestServer(app)) as client:
        url = "/api/eink_display/manage/display-one/weather_preview"
        assert (await client.post(url, json=station_settings())).status == 403
        response = await client.post(url, json=station_settings(), headers={"Test-Admin": "yes"})
        assert response.status == 200 and (await response.json())["preview"]
        assert before == (runtime.png, runtime.settings, runtime.revision)
        url = "/api/eink_display/device/display-one/telemetry"
        assert (await client.post(url, json={"battery": 89})).status == 401
        headers = {"X-Eink-Key": "test-key-one"}
        for invalid in [True, -1, 101, "89", None, float("nan")]:
            assert (
                await client.post(url, json={"battery": invalid}, headers=headers)
            ).status == 400
        assert (await client.post(url, json={"battery": 89}, headers=headers)).status == 200
        assert runtime.battery == 89
        assert (
            runtime.png != before[0]
        )  # First valid telemetry replaces the unknown placeholder immediately.
        text = []
        original = Canvas.text

        def record(self, x, y, value, *args, **kwargs):
            text.append((x, y, value))
            return original(self, x, y, value, *args, **kwargs)

        with patch.object(Canvas, "text", record):
            await runtime.ensure(force=True)
        assert any(x > 700 and y == 450 and value == "89 %" for x, y, value in text)


async def test_malformed_forecast_keeps_station_and_rotation(runtime, hass, now):
    runtime.settings = station_settings()
    runtime.settings.update(
        weather_entity="weather.house", weather_forecast_hours=3, train_entity=""
    )
    hass.states.async_set("sensor.outside", "8", {"unit_of_measurement": "°C"})
    hass.states.async_set("weather.house", "sunny", {"temperature": 9})

    async def malformed(call):
        return {"weather.house": {"forecast": None}}

    hass.services.async_register(
        "weather", "get_forecasts", malformed, supports_response=SupportsResponse.ONLY
    )
    snapshot = await runtime.snapshot(now, "wetter")
    assert snapshot["weather"]["forecast"] == []
    assert snapshot["weather_fields"][0]["value"] == "8,0"
    assert any("Stundenvorhersage" in warning for warning in snapshot["warnings"])
    assert render(snapshot, runtime.settings)
    runtime.settings["weather_entity"] = ""
