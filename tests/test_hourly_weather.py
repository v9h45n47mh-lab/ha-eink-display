from copy import deepcopy
from datetime import datetime
from io import BytesIO
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import SupportsResponse
from PIL import Image

from custom_components.eink_display.renderer import Canvas, render, upcoming_hours
from custom_components.eink_display.settings import validate
from custom_components.eink_display.weather_icons import draw_weather_icon


def item(time, temperature=6.5, condition="cloudy"):
    return {"datetime": time, "temperature": temperature, "condition": condition, "templow": -12}


@pytest.mark.parametrize("count", range(4))
@pytest.mark.parametrize("version", [None, 4, 5])
def test_legacy_weather_options_are_migrated_without_mutation(count, version):
    old = {"weather_forecast_days": count, "weather_show_condition": True}
    if version is not None:
        old["settings_version"] = version
    before = deepcopy(old)
    settings = validate(old, migrate=True)
    assert settings["weather_forecast_hours"] == count
    assert "weather_forecast_days" not in settings
    assert "weather_show_condition" not in settings
    assert old == before
    assert validate(settings, migrate=True) == settings


def test_new_hour_setting_takes_precedence_over_old_draft():
    assert (
        validate({"weather_forecast_hours": 2, "weather_forecast_days": 3})[
            "weather_forecast_hours"
        ]
        == 2
    )


def test_only_next_three_hours_sorted_unique_and_in_local_time():
    now = datetime(2026, 12, 10, 7, 51, tzinfo=ZoneInfo("Europe/Berlin"))
    data = [item(f"2026-12-10T{h:02d}:00:00Z") for h in [9, 5, 7, 12, 6, 8, 7]]
    data += [None, {}, item("broken")]
    selected = upcoming_hours(data, now, 3)
    assert [time.strftime("%H:%M") for time, _ in selected] == ["08:00", "09:00", "10:00"]
    assert upcoming_hours(data, now, 0) == []
    assert len(upcoming_hours(data, now, 1)) == 1
    # Cached data is filtered again at each render, including an exact hour boundary.
    assert [time.hour for time, _ in upcoming_hours(data, now.replace(hour=8, minute=0), 3)] == [
        9,
        10,
    ]


@pytest.mark.parametrize(
    "current,times,expected",
    [
        (
            "2026-12-10T23:51:00+01:00",
            ["2026-12-10T23:00:00Z", "2026-12-11T00:00:00Z", "2026-12-11T01:00:00Z"],
            ["00:00", "01:00", "02:00"],
        ),
        (
            "2026-03-29T01:51:00+01:00",
            ["2026-03-29T01:00:00Z", "2026-03-29T02:00:00Z", "2026-03-29T03:00:00Z"],
            ["03:00", "04:00", "05:00"],
        ),
        (
            "2026-10-25T01:51:00+02:00",
            ["2026-10-25T00:00:00Z", "2026-10-25T01:00:00Z", "2026-10-25T02:00:00Z"],
            ["02:00", "02:00", "03:00"],
        ),
    ],
)
def test_forecast_across_midnight_and_dst(current, times, expected):
    now = datetime.fromisoformat(current).astimezone(ZoneInfo("Europe/Berlin"))
    assert [
        t.strftime("%H:%M") for t, _ in upcoming_hours([item(t) for t in times], now, 3)
    ] == expected


def test_weather_renders_icons_time_temperature_without_current_condition(now):
    snapshot = {
        "page": "wetter",
        "now": now,
        "battery": 74,
        "weather_fields": [{"label": "Temperatur", "value": "5,6", "unit": "°C"}],
        "weather": {
            "state": "cloudy",
            "attributes": {"temperature_unit": "°C"},
            "forecast": [item(f"2026-12-09T{h}:00:00+01:00", h / 2) for h in [14, 15, 16, 17]],
        },
    }
    texts = []
    original = Canvas.text

    def record(self, x, y, value, *args, **kwargs):
        texts.append((x, y, value))
        return original(self, x, y, value, *args, **kwargs)

    with patch.object(Canvas, "text", record):
        image = Image.open(BytesIO(render(snapshot, validate({}))))
    assert image.size == (800, 480) and image.mode == "1"
    assert not any(value in ("Bewölkt", "cloudy") or "/" in str(value) for _, _, value in texts)
    assert [v for _, y, v in texts if y == 373] == ["14:00", "15:00", "16:00"]
    assert [v for _, y, v in texts if y == 404] == ["7 °C", "7,5 °C", "8 °C"]
    assert (20, 78, "Temperatur") in texts
    for center in (146, 399, 652):
        assert image.crop((center - 32, 305, center + 32, 369)).getextrema() == (0, 255)
    assert (20, 450, "Stand: 13:00") in texts
    assert any(v == "74 %" for _, _, v in texts)


@pytest.mark.parametrize("forecast", [None, [], [item("bad")], [item("2026-12-08T12:00:00Z")]])
def test_missing_or_expired_hourly_forecast_shows_explicit_message(now, forecast):
    with patch.object(Canvas, "text") as text:
        render({"page": "wetter", "now": now, "weather": {"forecast": forecast}}, validate({}))
    assert any(call.args[2] == "Keine Stundenvorhersage verfügbar" for call in text.call_args_list)


async def test_daily_only_provider_does_not_replace_station_or_fallback_to_daily(
    runtime, hass, now
):
    runtime.settings = validate(
        {
            "weather_entity": "weather.house",
            "weather_fields": [
                {
                    "metric": "temperature",
                    "entity": "sensor.station",
                    "label": "Außen",
                    "decimals": 1,
                }
            ],
        }
    )
    hass.states.async_set("sensor.station", "5.6", {"unit_of_measurement": "°C"})
    hass.states.async_set("weather.house", "cloudy", {"temperature": 99})
    calls = []

    async def daily_only(call):
        calls.append(call.data)
        raise ValueError("Hourly forecasts not supported")

    hass.services.async_register(
        "weather", "get_forecasts", daily_only, supports_response=SupportsResponse.ONLY
    )
    snapshot = await runtime.snapshot(now, "wetter")
    assert calls == [{"entity_id": "weather.house", "type": "hourly"}]
    assert snapshot["weather_fields"][0]["value"] == "5,6"
    assert snapshot["weather"]["forecast"] == []
    assert any("Stundenvorhersage" in warning for warning in snapshot["warnings"])


@pytest.mark.parametrize(
    "condition",
    [
        "sunny",
        "clear-night",
        "cloudy",
        "partlycloudy",
        "rainy",
        "pouring",
        "snowy",
        "snowy-rainy",
        "hail",
        "lightning",
        "lightning-rainy",
        "fog",
        "windy",
        "windy-variant",
        "exceptional",
        None,
    ],
)
def test_icons_fit_their_monochrome_slot(condition):
    c = Canvas()
    draw_weather_icon(c.draw, 20, 305, condition)
    from PIL import ImageChops

    bounds = ImageChops.invert(c.image.convert("L")).getbbox()
    assert bounds and 20 <= bounds[0] < bounds[2] <= 84 and 305 <= bounds[1] < bounds[3] <= 369
