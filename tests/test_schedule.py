from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from custom_components.eink_display.const import DEFAULTS
from custom_components.eink_display.settings import interval_at, next_due, validate


@pytest.mark.parametrize(
    "clock,seconds",
    [
        ("05:59", 300),
        ("06:00", 60),
        ("07:59", 60),
        ("08:00", 300),
        ("11:59", 300),
        ("12:00", 60),
        ("15:59", 60),
        ("16:00", 300),
    ],
)
def test_requested_schedule_boundaries(clock, seconds):
    now = datetime.fromisoformat("2026-12-09T" + clock).replace(tzinfo=ZoneInfo("Europe/Berlin"))
    assert interval_at(now, DEFAULTS) == seconds


def test_schedule_boundary_preempts_slow_interval():
    now = datetime(2026, 12, 9, 5, 59, 45, tzinfo=ZoneInfo("Europe/Berlin"))
    assert next_due(now, DEFAULTS) - now.timestamp() == 15


def test_overnight_window_and_dst():
    settings = validate({"fast_windows": "22:00-03:00"})
    for fold in (0, 1):
        now = datetime(2026, 10, 25, 2, 59, 30, fold=fold, tzinfo=ZoneInfo("Europe/Berlin"))
        assert interval_at(now, settings) == 60
        assert 0 < next_due(now, settings) - now.timestamp() <= 60


@pytest.mark.parametrize(
    "input_value",
    [
        {"base_url": "javascript:alert(1)"},
        {"base_url": "http://user:pass@example.com"},
        {"base_url": "http://example.com/?token=x"},
        {"fast_windows": "27:00-28:00"},
        {"fast_interval": 0},
        {"slow_interval": float("nan")},
        {"page": "unknown"},
        {"calendar_entities": "calendar.school"},
        {"text": "a" * 3001},
        {"device_key": "replacement"},
    ],
)
def test_reject_invalid_settings(input_value):
    with pytest.raises(ValueError):
        validate(input_value)
