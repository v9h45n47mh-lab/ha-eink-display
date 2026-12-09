"""Start-only plans derive ranges independently for every weekday."""

from copy import deepcopy
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from custom_components.eink_display.schedule import plan_due, resolve
from custom_components.eink_display.settings import migration_notes, validate

TZ = ZoneInfo("Europe/Berlin")


def start(time, days, page="fahrplan"):
    return {
        "days": days,
        "start": time,
        "page": page,
        "interval": 3600,
        "alternative_page": "wetter" if page == "fahrplan" else "",
    }


def test_day_specific_next_start_and_order_do_not_modify_saved_rows():
    settings = validate(
        {
            "weekly_schedule": [
                start("00:00", list(range(7))),
                start("06:00", [0], "wetter"),
                start("08:00", [1], "off"),
            ]
        }
    )
    saved = deepcopy(settings)
    for day, expected_end in [(7, "06:00"), (8, "08:00"), (9, "24:00")]:
        now = datetime(2026, 12, day, 5, tzinfo=TZ)
        selection = resolve(now, settings, {})
        assert (selection["start"], selection["end"]) == ("00:00", expected_end)
    assert settings == saved
    settings["weekly_schedule"].reverse()
    assert resolve(datetime(2026, 12, 7, 6, tzinfo=TZ), settings, {})["page"] == "wetter"


def test_adding_moving_and_removing_starts_recalculates_previous_end():
    rows = [start("06:00", [2]), start("12:00", [2], "wetter")]
    settings = validate({"weekly_schedule": rows})
    now = datetime(2026, 12, 9, 7, tzinfo=TZ)
    assert resolve(now, settings, {})["end"] == "12:00"
    settings["weekly_schedule"][1]["start"] = "09:00"
    assert resolve(now, settings, {})["end"] == "09:00"
    settings["weekly_schedule"].pop()
    assert resolve(now, settings, {})["end"] == "24:00"
    assert resolve(now.replace(hour=23, minute=59), settings, {})["page"] == "fahrplan"


def test_before_first_start_uses_fallback_without_carrying_yesterday():
    settings = validate(
        {"page": "off", "weekly_schedule": [start("06:00", [0]), start("22:00", [6], "wetter")]}
    )
    assert resolve(datetime(2026, 12, 13, 23, tzinfo=TZ), settings, {})["page"] == "wetter"
    assert resolve(datetime(2026, 12, 14, 5, tzinfo=TZ), settings, {})["page"] == "off"
    assert resolve(datetime(2026, 12, 14, 6, tzinfo=TZ), settings, {})["page"] == "fahrplan"


def test_last_minute_is_a_real_start_and_next_due_is_midnight():
    settings = validate({"weekly_schedule": [start("00:00", [2]), start("23:59", [2], "off")]})
    now = datetime(2026, 12, 9, 23, 58, 50, tzinfo=TZ)
    selection = resolve(now, settings, {})
    assert selection["end"] == "23:59"
    assert plan_due(now, settings, selection) - now.timestamp() == 10
    now = now.replace(minute=59)
    selection = resolve(now, settings, {})
    assert selection["page"] == "off" and selection["end"] == "24:00"
    assert plan_due(now, settings, selection) - now.timestamp() == 10


def test_exception_next_start_ignores_weekly_starts_and_other_days():
    settings = validate(
        {
            "weekly_schedule": [start("00:00", [2]), start("14:00", [2], "off")],
            "exception_calendar": "calendar.free",
            "exception_schedule": [
                start("12:00", [2], "wetter"),
                start("13:00", [3]),
                start("16:00", [2], "off"),
            ],
        }
    )
    events = {"calendar.free": [{"start": "2026-12-09", "end": "2026-12-10"}]}
    now = datetime(2026, 12, 9, 13, tzinfo=TZ)
    assert resolve(now.replace(hour=11), settings, events)["source"] == "Wochenplan"
    assert resolve(now, settings, events)["end"] == "16:00"
    assert resolve(now.replace(hour=15), settings, events)["page"] == "wetter"
    assert resolve(now.replace(hour=16), settings, events)["page"] == "off"


def test_v4_migration_discards_manual_ends_but_preserves_starts_and_options():
    old = {
        "settings_version": 4,
        "weekly_schedule": [
            {**start("06:00", [0, 1]), "end": "08:00"},
            {**start("12:00", [0], "wetter"), "end": "16:00"},
        ],
        "exception_schedule": [{**start("10:00", [0]), "end": "15:00"}],
    }
    original = deepcopy(old)
    updated = validate(old, migrate=True)
    assert old == original
    assert updated["settings_version"] == 5
    assert updated["weekly_schedule"] == [start("06:00", [0, 1]), start("12:00", [0], "wetter")]
    assert all(
        "end" not in row
        for key in ("weekly_schedule", "exception_schedule")
        for row in updated[key]
    )
    assert any("Endzeiten" in note for note in migration_notes(old))
    assert migration_notes(updated) == []
    assert validate(updated) == updated
    with pytest.raises(ValueError):
        validate(old)


@pytest.mark.parametrize(
    "bad",
    [
        {"weekly_schedule": [start("06:00", [0, 1]), start("06:00", [1, 2])]},
        {"exception_schedule": [start("06:00", [0]), start("06:00", [0], "off")]},
        {"weekly_schedule": [{**start("06:00", [0]), "end": "08:00"}]},
        {"weekly_schedule": [start("24:00", [0])]},
    ],
)
def test_duplicate_starts_and_manual_end_fields_are_rejected(bad):
    with pytest.raises(ValueError):
        validate(bad)


def test_same_start_on_disjoint_days_and_across_plans_is_valid():
    validate(
        {
            "weekly_schedule": [start("06:00", [0]), start("06:00", [1], "wetter")],
            "exception_schedule": [start("06:00", [0])],
        }
    )
