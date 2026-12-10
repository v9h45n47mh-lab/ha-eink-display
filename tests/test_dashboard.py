"""Dashboard sources, safe state semantics, upgrades and display geometry."""

from copy import deepcopy
from datetime import datetime, timedelta
from io import BytesIO
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from PIL import Image, ImageChops

from custom_components.eink_display.const import DEFAULTS, PAGES
from custom_components.eink_display.dashboard import ICONS, dashboard_values
from custom_components.eink_display.renderer import (
    DASHBOARD_MIN_VALUE_SIZE,
    DASHBOARD_VALUE_SIZE,
    Canvas,
    font,
    render,
)
from custom_components.eink_display.select import PageSelect
from custom_components.eink_display.settings import validate
from custom_components.eink_display.tile_icons import draw_tile_icon


def configured(*tiles, **kwargs):
    return validate({"dashboard_tiles": list(tiles), **kwargs})


def source(kind="entity", entity="sensor.test", **extra):
    return {"kind": kind, "entity": entity, "icon": "info", "label": "Test", **extra}


def plan(hass, entries, entity="sensor.essensplaner_wochenplan", **attrs):
    hass.states.async_set(entity, "1", {"entries": entries, "meals": [], **attrs})


@pytest.mark.parametrize("version", [None, 4, 5])
def test_upgrade_preserves_measurements_and_schedule_but_drops_all_forecasts(version):
    old = deepcopy(DEFAULTS)
    for key in ("dashboard_title", "dashboard_tiles"):
        old.pop(key, None)
    for field in old["weather_fields"]:
        field.pop("id")
    old.update(
        dashboard_title="Alter Titel",
        weather_title="Wetter",
        weather_forecast_days=3,
        weather_forecast_hours=3,
        weather_layout="hero",
        weather_show_condition=True,
    )
    if version is None:
        old.pop("settings_version")
    else:
        old["settings_version"] = version
    original = deepcopy(old)
    new = validate(old, migrate=True)
    assert old == original
    assert "dashboard_title" not in new
    assert new["weather_fields"][0]["metric"] == "temperature"
    assert new["weekly_schedule"] == original["weekly_schedule"]
    assert [t["kind"] for t in new["dashboard_tiles"]] == ["weather"] * 3 + ["meal", "dishwasher"]
    assert (
        not {
            "weather_title",
            "weather_forecast_hours",
            "weather_forecast_days",
            "weather_layout",
            "weather_show_condition",
        }
        & new.keys()
    )
    assert validate(new, migrate=True) == new


def test_upgrade_six_weather_fields_keeps_all_sources_and_limits_tiles():
    fields = [
        {"metric": "temperature", "entity": "sensor.temp", "label": f"Wert {n}", "decimals": 1}
        for n in range(6)
    ]
    fields[5]["train_footer"] = True
    new = validate({"weather_fields": fields})
    assert len(new["weather_fields"]) == 6
    assert new["weather_fields"][5]["train_footer"]
    assert len(new["dashboard_tiles"]) == 6
    assert [t["kind"] for t in new["dashboard_tiles"]][-2:] == ["meal", "dishwasher"]


@pytest.mark.parametrize(
    "tiles",
    [
        [source()] * 7,
        [source(icon="missing")],
        [source(kind="service")],
        [source(entity="script.open_door")],
        [source(attribute="{{ now() }}")],
        [source(decimals=True)],
        [source(kind="text", value=" ")],
        [{"kind": "weather", "weather_id": "missing"}],
        [{"kind": "weather", "weather_id": "weather-1"}] * 2,
    ],
)
def test_invalid_dashboard_is_rejected(tiles):
    with pytest.raises(ValueError):
        configured(*tiles)


def test_dashboard_page_label_keeps_existing_protocol_key(runtime):
    assert PAGES["wetter"] == "Dashboard"
    select = PageSelect(runtime)
    assert "Dashboard" in select.options and "Wetter" not in select.options


async def test_meal_auto_reads_actual_today_not_visible_week(hass, now):
    now = now.replace(hour=12)
    settings = configured(source("meal", "", label="Essen heute", icon="meal"))
    plan(
        hass,
        {now.date().isoformat(): {"title": "Spaghetti mit Tomatensauce"}},
        days=[{"date": "2020-01-01", "entry": {"title": "Altes Gericht"}}],
    )
    values, warnings = dashboard_values(settings, hass.states, now)
    assert values[0]["value"] == "Spaghetti mit Tomatensauce" and not warnings
    assert (
        dashboard_values(settings, hass.states, now + timedelta(days=1))[0][0]["value"]
        == "Nicht geplant"
    )
    plan(hass, {now.date().isoformat(): {"title": "Kartoffelsuppe"}})
    assert dashboard_values(settings, hass.states, now)[0][0]["value"] == "Kartoffelsuppe"


async def test_meal_local_midnight_and_legacy_day_entries(hass):
    now = datetime(2026, 12, 10, 0, 5, tzinfo=ZoneInfo("Europe/Berlin"))
    hass.states.async_set(
        "sensor.meals",
        "2",
        {
            "meals": [{"id": "m1", "name": "Gemüsecurry"}],
            "days": [
                {"date": "2026-12-09", "entry": {"title": "Gestern"}},
                {"date": "2026-12-10", "entry": {"meal_id": "m1"}},
            ],
        },
    )
    values, warnings = dashboard_values(
        configured(source("meal", "sensor.meals")), hass.states, now
    )
    assert values[0]["value"] == "Gemüsecurry" and not warnings


async def test_meal_ambiguity_and_missing_explicit_source_never_guess(hass, now):
    for entity in ("sensor.meals_one", "sensor.meals_two"):
        plan(hass, {}, entity)
    for entity in ("", "sensor.gone"):
        values, warnings = dashboard_values(configured(source("meal", entity)), hass.states, now)
        assert values[0]["value"] == "Nicht verfügbar" and warnings
    assert (
        dashboard_values(configured(source("meal", "sensor.meals_one")), hass.states, now)[0][0][
            "value"
        ]
        == "Nicht geplant"
    )


async def test_dishwasher_uses_current_assignment_not_history(hass, now):
    settings = configured(source("dishwasher", "input_select.spuelmaschine_dienst"))
    for person in ("Maximilian", "Paul", "Vera/Manuel"):
        hass.states.async_set("input_select.spuelmaschine_dienst", person)
        assert dashboard_values(settings, hass.states, now)[0][0]["value"] == person


@pytest.mark.parametrize(
    "entity,state,attrs,expected",
    [
        ("lock.front", "locked", {}, "Verriegelt"),
        ("lock.front", "unlocked", {}, "Entriegelt"),
        ("lock.front", "jammed", {}, "Blockiert"),
        ("binary_sensor.lock", "on", {"device_class": "lock"}, "Entriegelt"),
        ("binary_sensor.lock", "off", {"device_class": "lock"}, "Verriegelt"),
        ("binary_sensor.window", "on", {"device_class": "window"}, "Offen"),
        ("binary_sensor.window", "off", {"device_class": "window"}, "Geschlossen"),
        ("binary_sensor.door", "on", {"device_class": "door"}, "Offen"),
        ("switch.lamp", "off", {}, "Aus"),
        ("cover.blinds", "open", {}, "Offen"),
    ],
)
async def test_house_status_semantics(entity, state, attrs, expected, hass, now):
    hass.states.async_set(entity, state, attrs)
    values, warnings = dashboard_values(configured(source(entity=entity)), hass.states, now)
    assert values[0]["value"] == expected and not warnings


@pytest.mark.parametrize(
    "number,unit,expected", [("0", "W", "0,0"), ("-730", "W", "-730,0"), ("2.35", "kWh", "2,4")]
)
async def test_energy_keeps_source_units_and_zero(number, unit, expected, hass, now):
    hass.states.async_set("sensor.pv", number, {"unit_of_measurement": unit})
    values, warnings = dashboard_values(
        configured(source("energy", "sensor.pv", icon="solar")), hass.states, now
    )
    assert values[0]["value"] == expected and values[0]["unit"] == unit and not warnings


async def test_attribute_and_static_text(hass, now):
    hass.states.async_set("sensor.pv", "5", {"unit_of_measurement": "kWh", "power": {"value": 0}})
    values, warnings = dashboard_values(
        configured(
            source("energy", "sensor.pv", attribute="power.value", unit="W", decimals=0),
            source("text", "", value="Heute um 18 Uhr essen"),
        ),
        hass.states,
        now,
    )
    assert values[0]["value"] == "0" and values[0]["unit"] == "W"
    assert values[1]["value"] == "Heute um 18 Uhr essen" and not warnings


@pytest.mark.parametrize("state", ["unknown", "unavailable", "nan", "inf", "-inf", "kaputt"])
async def test_invalid_energy_is_never_zero(state, hass, now):
    hass.states.async_set("sensor.pv", state)
    values, warnings = dashboard_values(configured(source("energy", "sensor.pv")), hass.states, now)
    assert values[0]["value"] == "Nicht verfügbar" and warnings


async def test_only_selected_tiles_read_and_no_commands_or_forecasts(runtime, hass, now):
    runtime.settings = configured(
        source("text", "", value="Hallo"), page="wetter", schedule_enabled=False
    )
    with (
        patch.object(runtime, "service", side_effect=AssertionError("No services")),
        patch.object(type(hass.states), "get", side_effect=AssertionError("No source needed")),
    ):
        result = await runtime.snapshot(now, "wetter")
    assert result["dashboard_tiles"][0]["value"] == "Hallo"
    assert not any("Temperatur" in warning for warning in result["warnings"])
    with patch(
        "custom_components.eink_display.runtime.dashboard_values",
        side_effect=AssertionError("No dashboard during off"),
    ):
        assert "dashboard_tiles" not in await runtime.snapshot(now, "off")


async def test_weather_reference_survives_field_order_and_label_changes(hass, now):
    settings = configured(
        {"kind": "weather", "weather_id": "weather-1"}, weather_entity="weather.home"
    )
    hass.states.async_set("weather.home", "cloudy", {"temperature": 12.3, "humidity": 80})
    settings["weather_fields"].reverse()
    settings["weather_fields"][-1]["label"] = "Außentemperatur"
    values, _ = dashboard_values(settings, hass.states, now)
    assert values[0] == {
        "label": "Außentemperatur",
        "value": "12,3",
        "unit": "°C",
        "icon": "temperature",
    }


@pytest.mark.parametrize("count", range(7))
def test_one_to_six_tiles_fit_display_and_long_values_wrap(count, now):
    tiles = [
        {
            "label": "Spülmaschinendienst",
            "icon": "dishwasher",
            "value": "Kartoffelauflauf mit Gemüse und vegetarischen Frikadellen"
            if n == 0
            else "1234,5 kWh",
            "unit": "",
        }
        for n in range(count)
    ]
    calls = []
    original = Canvas.text

    def record(self, x, y, value, size=28, bold=False, width=None):
        calls.append((x, y, value, size, bold))
        return original(self, x, y, value, size, bold, width)

    with patch.object(Canvas, "text", record):
        image = Image.open(
            BytesIO(
                render(
                    {"page": "wetter", "now": now, "dashboard_tiles": tiles, "battery": 74},
                    validate({}),
                )
            )
        )
    assert image.size == (800, 480) and image.mode == "1"
    assert not any(value in ("Dashboard", "Spülmaschinendienst") for _, _, value, _, _ in calls)
    if count:
        assert all(
            DASHBOARD_MIN_VALUE_SIZE <= size <= DASHBOARD_VALUE_SIZE
            for _, y, _, size, _ in calls if y < 438
        )
    for x, y, text, size, bold in calls:
        assert x >= 20 and x + font(size, bold).getlength(text) <= 781
        assert y + size < 480
        if 20 <= y < 438:
            assert y + size < 427
    assert any(value == "74 %" for _, _, value, _, _ in calls)


@pytest.mark.parametrize("icon", ICONS)
def test_icon_bounds(icon):
    c = Canvas()
    draw_tile_icon(c.draw, 20, 100, icon)
    bounds = ImageChops.invert(c.image.convert("L")).getbbox()
    assert bounds and 20 <= bounds[0] < bounds[2] <= 84 and 100 <= bounds[1] < bounds[3] <= 164


def test_meal_name_uses_both_available_lines_with_six_tiles(now):
    title = "Spaghetti mit Tomatensauce"
    tiles = [{"label": "Essen heute", "icon": "meal", "value": title, "unit": ""}] * 6
    with patch.object(Canvas, "text") as drawn:
        render({"page": "wetter", "now": now, "dashboard_tiles": tiles}, validate({}))
    first_tile_lines = [
        call.args[2] for call in drawn.call_args_list
        if 20 <= call.args[0] < 265 and 124 <= call.args[1] < 217
    ]
    assert " ".join(first_tile_lines) == title


def test_only_overwide_values_shrink_and_keep_units_on_one_line(now):
    texts = ["5,6 °C", "Nicht verfügbar", "123456,78 kWh", "Maximilian", "Offen", "2,3 kW"]
    tiles = [{"label": "", "icon": "info", "value": text, "unit": ""} for text in texts]
    with patch.object(Canvas, "text") as drawn:
        render({"page": "wetter", "now": now, "dashboard_tiles": tiles}, validate({}))
    values = [call.args for call in drawn.call_args_list if call.args[1] < 438]
    assert [args[2] for args in values] == texts
    assert values[0][3] == values[3][3] == values[4][3] == values[5][3] == DASHBOARD_VALUE_SIZE
    for args in values[1:3]:
        assert DASHBOARD_MIN_VALUE_SIZE <= args[3] < DASHBOARD_VALUE_SIZE
        assert font(args[3], True).getlength(args[2]) <= 229
        assert font(args[3] + 1, True).getlength(args[2]) > 229


@pytest.mark.parametrize("storage", ["entries", "days"])
@pytest.mark.parametrize("timestamp,offset", [
    ("2026-12-10T12:59:59", 0), ("2026-12-10T13:00:00", 1),
    ("2026-12-10T23:59:59", 1), ("2026-12-11T00:00:00", 0),
    ("2026-12-31T13:00:00", 1), ("2026-03-29T13:00:00", 1),
])
async def test_meal_switches_at_local_thirteen(storage, timestamp, offset, hass):
    now = datetime.fromisoformat(timestamp).replace(tzinfo=ZoneInfo("Europe/Berlin"))
    day = now.date()
    entries = {day.isoformat(): {"title": "Heute"},
               (day + timedelta(days=1)).isoformat(): {"title": "Morgen"}}
    attrs = {"meals": [], storage: entries if storage == "entries" else
             [{"date": date, "entry": entry} for date, entry in entries.items()]}
    hass.states.async_set("sensor.meals", "2", attrs)
    settings = configured(source("meal", "sensor.meals"))
    values, warnings = dashboard_values(settings, hass.states, now)
    assert values[0]["value"] == ("Morgen" if offset else "Heute")
    assert values[0]["label"] == ("Essen morgen" if offset else "Essen heute")
    assert not warnings


async def test_no_tomorrow_meal_does_not_fall_back_to_today(hass, now):
    plan(hass, {now.date().isoformat(): {"title": "Heute"}})
    values, warnings = dashboard_values(configured(source("meal", "")), hass.states, now)
    assert values[0]["value"] == "Nicht geplant" and not warnings
    hass.states.async_set("sensor.essensplaner_wochenplan", "unavailable")
    values, warnings = dashboard_values(configured(source("meal", "")), hass.states, now)
    assert values[0]["value"] == "Nicht verfügbar" and warnings


async def test_meal_renders_at_thirteen_even_with_daily_refresh(runtime, hass, now):
    runtime.settings = configured(source("meal", ""), page="wetter", schedule_enabled=False,
                                  slow_interval=86400)
    plan(hass, {now.date().isoformat(): {"title": "Heute"},
                (now.date() + timedelta(days=1)).isoformat(): {"title": "Morgen"}})
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now-timedelta(seconds=1)):
        await runtime.ensure()
    before = runtime.revision
    assert runtime.due == now.timestamp()
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        await runtime.ensure()
    assert runtime.revision != before
    assert runtime.due == (now+timedelta(days=1)).replace(hour=0).timestamp()
