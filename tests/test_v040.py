from copy import deepcopy
from datetime import timedelta
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from PIL import Image

from custom_components.eink_display.battery import percentage
from custom_components.eink_display.const import PAGES
from custom_components.eink_display.renderer import Canvas, render
from custom_components.eink_display.settings import migration_notes, validate


def row(start="00:00", end="23:59", page="fahrplan", alt="wetter", interval=300):
    return {
        "days": list(range(7)),
        "start": start,
        "end": end,
        "page": page,
        "alternative_page": alt,
        "interval": interval,
    }


def test_legacy_migration_preserves_sources_and_times():
    old = {
        "page": "auto",
        "text": "Old",
        "text_title": "Title",
        "calendar_entities": ["calendar.old"],
        "rotation_interval": 300,
        "train_entity": "sensor.my_trains",
        "weather_entity": "weather.house",
        "alternative_pages": ["kalender", "wetter"],
        "weekly_schedule": [
            {
                "days": [0, 1, 2, 3, 4],
                "start": "06:00",
                "end": "08:00",
                "page": "fahrplan",
                "interval": 60,
            }
        ],
        "calendar_rules": [
            {
                "name": "Ferien",
                "match": "Ferien",
                "calendars": ["calendar.schulfreie_tage"],
                "intervals": [
                    {
                        "days": [0, 1, 2, 3, 4, 5, 6],
                        "start": "00:00",
                        "end": "23:59",
                        "page": "text",
                        "interval": 300,
                    }
                ],
            }
        ],
    }
    original = deepcopy(old)
    settings = validate(old, migrate=True)
    assert old == original
    assert settings["page"] == "off" and settings["slow_interval"] is None
    assert (
        settings["train_entity"] == "sensor.my_trains"
        and settings["weather_entity"] == "weather.house"
    )
    assert settings["weekly_schedule"][0]["interval"] == 60
    assert settings["weekly_schedule"][0]["alternative_page"] == "wetter"
    assert settings["exception_calendar"] == "calendar.schulfreie_tage"
    assert settings["exception_schedule"][0]["interval"] is None
    assert not set(settings) & {"calendar_rules", "alternative_pages", "text", "rotation_interval"}
    assert migration_notes(old)
    assert validate(settings) == settings


@pytest.mark.parametrize("page", ["text", "kalender", "auto"])
def test_removed_pages_not_selectable(page):
    assert page not in PAGES
    with pytest.raises(ValueError):
        validate({"page": page})
    with pytest.raises(ValueError):
        validate({"weekly_schedule": [row(page=page)]})


def test_off_normalizes_options_and_sort_order_does_not_change_schedule(now):
    from custom_components.eink_display.schedule import resolve

    settings = validate(
        {"weekly_schedule": [row("12:00", "16:00"), row("06:00", "08:00", page="off")]}
    )
    assert settings["weekly_schedule"][1]["interval"] is None
    assert settings["weekly_schedule"][1]["alternative_page"] == ""
    selected = resolve(now, settings, {})
    settings["weekly_schedule"].reverse()
    assert resolve(now, settings, {}) == selected
    with pytest.raises(ValueError):
        validate({"exception_calendar": ["calendar.one", "calendar.two"]})


async def test_off_never_rerenders_on_clock_battery_or_manual_refresh(runtime, now):
    runtime.settings = validate(
        {"weekly_schedule": [row("12:00", "16:00", page="off")], "page": "wetter"}
    )
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        await runtime.ensure()
    original = runtime.png, runtime.last_render, runtime.revision
    assert Image.open(BytesIO(runtime.png)).getextrema() == (255, 255)
    assert runtime.summary()["next_refresh"] is None
    with (
        patch(
            "custom_components.eink_display.runtime.dt_util.utcnow",
            return_value=now + timedelta(minutes=10),
        ),
        patch(
            "custom_components.eink_display.runtime.render",
            side_effect=AssertionError("Off must not redraw"),
        ),
    ):
        runtime.battery = 89
        await runtime.ensure(force=True)
        await runtime.alternative("next")
        await runtime.resume()
    assert (runtime.png, runtime.last_render, runtime.revision) == original
    with patch(
        "custom_components.eink_display.runtime.dt_util.utcnow", return_value=now.replace(hour=16)
    ):
        await runtime.ensure()
    assert runtime.page == "wetter" and runtime.rendered_battery == 89


async def test_alternative_is_per_interval_and_per_exception(runtime, now):
    runtime.settings = validate(
        {
            "weekly_schedule": [
                row("12:00", "14:00", alt=""),
                row("14:00", "16:00", page="wetter", alt="fahrplan"),
            ]
        }
    )
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        await runtime.alternative("next")
        assert runtime.page == "fahrplan" and runtime.override is None
    with patch(
        "custom_components.eink_display.runtime.dt_util.utcnow", return_value=now.replace(hour=14)
    ):
        await runtime.ensure()
        assert runtime.page == "wetter"
        await runtime.alternative("next")
        assert runtime.page == "fahrplan"
        await runtime.alternative("previous")
        assert runtime.page == "wetter" and runtime.override is None
    runtime.settings["exception_calendar"] = "calendar.free"
    runtime.settings["exception_schedule"] = [row(page="fahrplan", alt="wetter")]
    with (
        patch.object(
            runtime,
            "calendar_schedule",
            return_value=({"calendar.free": [{"start": "2026-12-09", "end": "2026-12-10"}]}, []),
        ),
        patch(
            "custom_components.eink_display.runtime.dt_util.utcnow",
            return_value=now.replace(hour=14),
        ),
    ):
        await runtime.alternative("next")
        assert runtime.page == "wetter" and runtime.override["base"]["rule"] == "exception"


@pytest.mark.parametrize(
    "value,unit,result",
    [
        (89, "%", 89),
        (0, "%", 0),
        (101, "%", None),
        (3.75, "V", 50),
        (3750, "mV", 50),
        (4.18, "V", 100),
        (0, "V", None),
        ("unavailable", "%", None),
        ("nan", "%", None),
        (True, "%", None),
        (89, "", None),
    ],
)
def test_battery_percent_or_voltage(value, unit, result):
    assert percentage(value, unit) == result


async def test_missing_battery_visible_and_first_sensor_value_renders(runtime, hass, now):
    runtime.settings = validate(
        {"battery_entity": "sensor.eink_battery", "schedule_enabled": False, "slow_interval": 3600}
    )
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        captured = []
        original = Canvas.text

        def record(self, x, y, value, *args, **kwargs):
            captured.append(value)
            return original(self, x, y, value, *args, **kwargs)

        with patch.object(Canvas, "text", record):
            await runtime.ensure()
        assert "– %" in captured
        assert runtime.summary()["battery_warning"]
        before = runtime.revision
        hass.states.async_set("sensor.eink_battery", "89", {"unit_of_measurement": "%"})
        await runtime.ensure()
        assert runtime.revision != before and runtime.rendered_battery == 89
        assert runtime.summary()["battery_source"] == "sensor.eink_battery"
        assert runtime.summary()["battery_warning"] == ""
        # Subsequent small battery changes use the configured refresh interval.
        hass.states.async_set("sensor.eink_battery", "88", {"unit_of_measurement": "%"})
        with patch("custom_components.eink_display.runtime.render", side_effect=AssertionError):
            await runtime.ensure()


async def test_old_firmware_uses_selected_ha_voltage(runtime, hass, now):
    runtime.settings = validate({"battery_entity": "sensor.eink_voltage"})
    hass.states.async_set("sensor.eink_voltage", "3.91", {"unit_of_measurement": "V"})
    assert runtime.battery_reading()[0] == 80
    runtime.battery = 40
    assert runtime.battery_reading()[0] == 80  # Explicit source wins, never another device.
    hass.states.async_set("sensor.eink_voltage", "unknown")
    assert runtime.battery_reading()[0] is None


async def test_manual_off_can_be_left_without_null_cadence(runtime):
    runtime.settings = validate({"page": "off", "schedule_enabled": False})
    updates = []
    with patch.object(
        runtime.hass,
        "config_entries",
        SimpleNamespace(async_update_entry=lambda entry, options: updates.append(options)),
    ):
        await runtime.set_page("wetter")
    assert updates[0]["page"] == "wetter" and updates[0]["slow_interval"] == 300


def test_train_options_affect_render(now, trips):
    settings = validate(
        {
            "train_title": "Schulweg",
            "train_max_connections": 1,
            "train_show_platforms": False,
            "train_show_messages": False,
        }
    )
    trip = {**trips[0], "delay": 7, "messages": ["Signalstörung"]}
    drawn = []
    original = Canvas.text

    def record(self, x, y, value, *args, **kwargs):
        drawn.append(str(value))
        return original(self, x, y, value, *args, **kwargs)

    with patch.object(Canvas, "text", record):
        render({"page": "fahrplan", "now": now, "trains": [trip, trip]}, settings)
    assert "Schulweg" in drawn and not any("Gl." in t or "Signalstörung" in t for t in drawn)
    assert any("+7 Min" in t for t in drawn)
    assert "+ 1 weitere Verbindungen" in drawn
