from copy import deepcopy
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from homeassistant.core import HomeAssistant

from custom_components.eink_display.const import DEFAULTS
from custom_components.eink_display.runtime import DisplayRuntime


@pytest.fixture
def now():
    return datetime(2026, 12, 9, 13, 0, tzinfo=ZoneInfo("Europe/Berlin"))


@pytest.fixture
def trips():
    return [
        {
            "lines": ["S1"],
            "departure": "2026-12-09T13:31:00+01:00",
            "visible_until": "2026-12-09T14:00:00+01:00",
            "scheduled": "13:31",
            "arrival": "13:45",
            "arrival_scheduled": "13:45",
            "delay": 0,
            "origin_name": "Ludwigshafen Hbf",
            "destination_name": "Böhl-Iggelheim Bahnhof",
            "platform": "5",
            "arrival_platform": "2",
        }
    ]


@pytest.fixture
async def hass(tmp_path):
    instance = HomeAssistant(str(tmp_path))
    await instance.config.async_set_time_zone("Europe/Berlin")
    yield instance
    await instance.async_stop(force=True)


@pytest.fixture
def entry():
    return SimpleNamespace(
        entry_id="display-one",
        title="Testdisplay",
        options={**deepcopy(DEFAULTS), "schedule_enabled": False},
        data={"device_key": "test-key-one"},
    )


@pytest.fixture
def runtime(hass, entry):
    return DisplayRuntime(hass, entry)
