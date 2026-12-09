from copy import deepcopy
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import SupportsResponse

from custom_components.eink_display.const import DEFAULTS
from custom_components.eink_display.schedule import plan_due, resolve, rule_active
from custom_components.eink_display.settings import validate

TZ = ZoneInfo("Europe/Berlin")


def slot(start="00:00", end="23:59", page="fahrplan", interval=300, days=None):
    return dict(
        days=list(range(7)) if days is None else days,
        start=start,
        end=end,
        page=page,
        interval=interval,
    )


def rule(name="Ferien", intervals=None):
    return dict(
        name=name,
        calendars=["calendar.schulfreie_tage"],
        match="",
        intervals=intervals or [slot(page="wetter")],
    )


def config(**changes):
    return validate({**deepcopy(DEFAULTS), **changes})


def test_fresh_setup_is_all_week_all_day_and_independent():
    a, b = validate({}), validate({})
    assert a["weekly_schedule"] == [slot()]
    for day in range(7):
        now = datetime(2026, 12, 7 + day, 23, 59, 59, tzinfo=TZ)
        assert resolve(now, a, {})["source"] == "Wochenplan"
    a["weekly_schedule"][0]["days"].clear()
    assert b["weekly_schedule"][0]["days"] == list(range(7))


def test_legacy_intervals_migrate_without_changing_cadence():
    old = {
        key: value
        for key, value in DEFAULTS.items()
        if key not in ("weekly_schedule", "calendar_rules", "schedule_enabled")
    }
    old["page"] = "text"
    new = validate(old)
    assert len(new["weekly_schedule"]) == 5
    for hour, expected in [(5, 300), (6, 60), (8, 300), (12, 60), (16, 300)]:
        selected = resolve(datetime(2026, 12, 9, hour, 0, tzinfo=TZ), new, {})
        assert (selected["page"], selected["interval"]) == ("text", expected)


def test_day_specific_intervals_boundaries_and_fallback():
    settings = config(
        weekly_schedule=[
            slot("06:00", "08:00", interval=60, days=[2]),
            slot("08:00", "17:00", page="kalender", days=[2]),
        ],
        page="text",
    )
    for day, hour, page in [
        (9, 5, "text"),
        (9, 6, "fahrplan"),
        (9, 8, "kalender"),
        (9, 17, "text"),
        (10, 6, "text"),
    ]:
        assert resolve(datetime(2026, 12, day, hour, tzinfo=TZ), settings, {})["page"] == page


@pytest.mark.parametrize(
    "bad",
    [
        [slot(days=[])],
        [slot(days=[True])],
        [slot(days=[7])],
        [slot(days=[1, 1])],
        [slot("22:00", "06:00")],
        [slot("00:00", "24:00")],
        [slot(interval=True)],
        [slot(interval=59)],
        [slot(page="oops")],
        [slot(), slot("06:00", "08:00")],
    ],
)
def test_reject_ambiguous_or_malformed_intervals(bad):
    with pytest.raises(ValueError):
        config(weekly_schedule=bad)


def test_disjoint_days_and_adjacent_intervals_are_valid():
    config(
        weekly_schedule=[
            slot("00:00", "08:00", days=[0]),
            slot("08:00", "23:59", days=[0]),
            slot(days=[1]),
        ]
    )


def test_calendar_priority_text_filter_exclusive_end_and_day_scope():
    now = datetime(2026, 12, 9, 7, tzinfo=TZ)
    vacation = {**rule(), "match": "FERIEN"}
    holiday = rule("Feiertag", [slot(page="text")])
    settings = config(calendar_rules=[vacation, holiday])
    events = {
        "calendar.schulfreie_tage": [
            {"start": "2026-12-08", "end": "2026-12-10", "summary": "Winterferien"}
        ]
    }
    assert resolve(now, settings, events)["page"] == "wetter"
    assert not rule_active(vacation, events, now + timedelta(days=1))
    settings["calendar_rules"][0]["match"] = "Ostern"
    assert resolve(now, settings, events)["source"] == "Feiertag"
    # A timed event also marks this local date as an exception day, before it starts.
    timed = {
        "calendar.schulfreie_tage": [
            {"start": "2026-12-09T14:00:00+01:00", "end": "2026-12-09T15:00:00+01:00"}
        ]
    }
    assert rule_active(holiday, timed, now)


def test_calendar_gaps_return_to_weekly_plan():
    settings = config(calendar_rules=[rule(intervals=[slot("12:00", "16:00", page="kalender")])])
    now = datetime(2026, 12, 9, 7, tzinfo=TZ)
    events = {"calendar.schulfreie_tage": [{"start": "2026-12-09", "end": "2026-12-10"}]}
    assert resolve(now, settings, events)["source"] == "Wochenplan"
    assert resolve(now.replace(hour=13), settings, events)["page"] == "kalender"


def test_plan_rechecks_at_boundaries_midnight_and_dst():
    settings = config(weekly_schedule=[slot("06:00", "08:00", interval=86400)])
    now = datetime(2026, 12, 9, 5, 59, 45, tzinfo=TZ)
    assert plan_due(now, settings, resolve(now, settings, {})) - now.timestamp() == 15
    now = now.replace(hour=23, minute=59, second=50)
    assert plan_due(now, settings, resolve(now, settings, {})) - now.timestamp() == 10
    for month, day in [(3, 29), (10, 25)]:
        for fold in (0, 1):
            now = datetime(2026, month, day, 2, 59, 30, tzinfo=TZ, fold=fold)
            assert 0 < plan_due(now, settings, resolve(now, settings, {})) - now.timestamp() <= 300


async def test_calendar_changes_preempt_long_image_interval_and_failures_warn(runtime, hass):
    calls = []
    appointments = []

    async def events(call):
        calls.append(call.data)
        return {"calendar.schulfreie_tage": {"events": appointments.copy()}}

    hass.services.async_register(
        "calendar", "get_events", events, supports_response=SupportsResponse.ONLY
    )
    runtime.settings = config(
        weekly_schedule=[slot(page="text", interval=3600)], calendar_rules=[rule()]
    )
    now = datetime(2026, 12, 9, 7, 0, tzinfo=TZ)
    with patch("custom_components.eink_display.runtime.dt_util.utcnow", return_value=now):
        await runtime.ensure()
        assert runtime.page == "text"
        await runtime.ensure()
        assert len(calls) == 1
    appointments.append({"start": "2026-12-09", "end": "2026-12-10", "summary": "Ferien"})
    with patch(
        "custom_components.eink_display.runtime.dt_util.utcnow",
        return_value=now + timedelta(minutes=5),
    ):
        await runtime.ensure()
        assert runtime.page == "wetter"
        assert runtime.summary()["schedule"]["source"] == "Ferien"
    with patch.object(runtime, "service", side_effect=RuntimeError("offline")):
        events, warnings = await runtime.calendar_schedule(now + timedelta(minutes=10))
        assert events["calendar.schulfreie_tage"]  # last known today, not silently discarded
        assert warnings
        events, warnings = await runtime.calendar_schedule(now + timedelta(days=1))
        assert not events["calendar.schulfreie_tage"]  # yesterday cannot extend a holiday
        assert warnings


async def test_manual_selection_pauses_plan_and_can_resume(runtime):
    updates = []
    with patch.object(
        runtime.hass,
        "config_entries",
        SimpleNamespace(async_update_entry=lambda entry, options: updates.append(options)),
    ):
        await runtime.set_page("text")
        assert updates[-1]["schedule_enabled"] is False
        assert updates[-1]["page"] == "text"
        runtime.settings = updates[-1]
        await runtime.set_page("plan")
        assert updates[-1]["schedule_enabled"] is True


def test_cadence_anchors_to_local_interval_start_not_utc():
    now = datetime(2026, 12, 9, 6, 0, tzinfo=TZ)
    settings = config(weekly_schedule=[slot("06:00", "16:00", interval=7200)])
    assert plan_due(now, settings, resolve(now, settings, {})) == now.replace(hour=8).timestamp()


def test_unrelated_day_or_inactive_calendar_does_not_add_refresh():
    now = datetime(2026, 12, 9, 5, 29, tzinfo=TZ)
    settings = config(
        weekly_schedule=[slot("05:30", "08:00", days=[0])],
        calendar_rules=[rule(intervals=[slot("05:30", "08:00")])],
        slow_interval=7200,
    )
    # Wednesday: Monday and an inactive holiday must not insert a 05:30 refresh.
    assert (
        plan_due(now, settings, resolve(now, settings, {}))
        == now.replace(hour=6, minute=0).timestamp()
    )
