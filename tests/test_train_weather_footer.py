"""One weather observation in the train footer, using the existing image cadence."""

from copy import deepcopy
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

import pytest
from PIL import Image

from custom_components.eink_display.const import DEFAULTS
from custom_components.eink_display.renderer import Canvas, font, render
from custom_components.eink_display.settings import validate


def selected_settings(**extra):
    fields = deepcopy(DEFAULTS["weather_fields"])
    fields[0].update(entity="sensor.outside", label="Außen", train_footer=True)
    return validate({"schedule_enabled": False, "weather_fields": fields, **extra})


def test_older_fields_opt_out_without_changing_original_settings():
    old = deepcopy(DEFAULTS)
    for field in old["weather_fields"]:
        field.pop("train_footer")
    updated = validate(old, migrate=True)
    assert all(field["train_footer"] is False for field in updated["weather_fields"])
    assert all("train_footer" not in field for field in old["weather_fields"])


@pytest.mark.parametrize("bad", ["yes", 1, None])
def test_selection_must_be_boolean(bad):
    settings = selected_settings()
    settings["weather_fields"][0]["train_footer"] = bad
    with pytest.raises(ValueError):
        validate(settings)


def test_multiple_selected_observations_rejected():
    settings = selected_settings()
    settings["weather_fields"][1]["train_footer"] = True
    with pytest.raises(ValueError, match="höchstens einen"):
        validate(settings)


@pytest.mark.parametrize(
    "value,expected", [("0", "0,0"), ("-3.45", "-3,5"), ("unavailable", "–"), ("nan", "–")]
)
async def test_selected_sensor_only_no_forecast_or_fallback(runtime, hass, now, value, expected):
    runtime.settings = selected_settings(weather_entity="weather.house")
    hass.states.async_set("sensor.outside", value, {"unit_of_measurement": "°F"})
    hass.states.async_set("weather.house", "sunny", {"temperature": 99})
    with patch.object(runtime, "service", side_effect=AssertionError("No provider request")):
        snapshot = await runtime.snapshot(now, "fahrplan")
    assert snapshot["train_footer"] == {"label": "Außen", "value": expected, "unit": "°F"}
    assert not any("Luftfeuchte" in w or "Wind" in w for w in snapshot["warnings"])
    assert any("sensor.outside" in w for w in snapshot["warnings"]) == (expected == "–")


async def test_weather_attribute_uses_same_format_without_forecast(runtime, hass, now):
    runtime.settings = selected_settings(weather_entity="weather.house")
    runtime.settings["weather_fields"][0]["entity"] = ""
    hass.states.async_set("weather.house", "sunny", {"temperature": 7.5, "temperature_unit": "°C"})
    with patch.object(runtime, "service", side_effect=AssertionError("No forecast request")):
        snapshot = await runtime.snapshot(now, "fahrplan")
    assert snapshot["train_footer"]["value"] == "7,5"
    assert snapshot["train_footer"]["unit"] == "°C"
    hass.states.async_set("weather.house", "unavailable")
    assert (await runtime.snapshot(now, "fahrplan"))["train_footer"]["value"] == "–"


async def test_unselected_and_off_never_read_weather(runtime, now):
    runtime.settings = validate({})
    assert "train_footer" not in await runtime.snapshot(now, "fahrplan")
    runtime.settings = selected_settings()
    with patch("custom_components.eink_display.runtime.observations", side_effect=AssertionError):
        assert "train_footer" not in await runtime.snapshot(now, "off")


async def test_weather_footer_follows_train_refresh_interval(runtime, hass, now):
    runtime.settings = selected_settings()
    hass.states.async_set("sensor.outside", "7.5", {"unit_of_measurement": "°C"})
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        await runtime.ensure()
    original = runtime.png
    hass.states.async_set("sensor.outside", "9.5", {"unit_of_measurement": "°C"})
    with patch(
        "custom_components.eink_display.runtime.dt_util.utcnow",
        return_value=now + timedelta(seconds=30),
    ):
        await runtime.ensure()
    assert runtime.png == original
    with patch(
        "custom_components.eink_display.runtime.dt_util.utcnow",
        return_value=now + timedelta(minutes=5),
    ):
        await runtime.ensure()
    assert runtime.png != original


@pytest.mark.parametrize(
    "label,value,unit", [("Außen", "7,5", "°C"), ("Außen", "–", "°C"), ("W" * 30, "1013", "hPa")]
)
def test_footer_is_centered_preserves_value_and_other_footer_items(now, label, value, unit):
    calls = []
    original = Canvas.text

    def record(self, x, y, text, size=28, bold=False, width=None):
        calls.append((x, y, text, size))
        return original(self, x, y, text, size, bold, width)

    snapshot = {
        "page": "fahrplan",
        "now": now,
        "train_updated": (now - timedelta(minutes=2)).isoformat(),
        "battery": 89,
        "train_footer": {"label": label, "value": value, "unit": unit},
    }
    with patch.object(Canvas, "text", record):
        png = render(snapshot, selected_settings())
    center = next(c for c in calls if c[1] == 450 and 220 <= c[0] <= 400)
    x, _, text, size = center
    assert x + font(size).getlength(text) / 2 == pytest.approx(400)
    assert x >= 220 and x + font(size).getlength(text) <= 580
    assert text.endswith(value + (" " + unit if value != "–" else ""))
    assert any(c[2] == "Stand: 12:58" for c in calls)
    assert any(c[2] == "89 %" for c in calls)
    assert Image.open(BytesIO(png)).mode == "1"
    assert Image.open(
        BytesIO(render({**snapshot, "page": "off"}, selected_settings()))
    ).getextrema() == (255, 255)
    no_selection = {key: value for key, value in snapshot.items() if key != "train_footer"}
    image = Image.open(BytesIO(render(no_selection, DEFAULTS)))
    assert image.crop((220, 448, 580, 475)).getextrema() == (255, 255)
