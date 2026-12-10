from datetime import timedelta
from io import BytesIO

import pytest
from PIL import Image

from custom_components.eink_display.const import DEFAULTS
from custom_components.eink_display.renderer import Canvas, render, visible_trains


@pytest.mark.parametrize("page", ["fahrplan", "wetter"])
def test_native_monochrome_pages(page, now, trips):
    snapshot = {
        "page": page,
        "now": now,
        "trains": trips,
        "weather": {"state": "sunny", "attributes": {"temperature": 7.5, "temperature_unit": "°C"}},
        "events": [{"start": "2026-12-09T14:00:00+01:00", "summary": "Testtermin"}],
    }
    image = Image.open(BytesIO(render(snapshot, DEFAULTS)))
    assert image.size == (800, 480)
    assert image.mode == "1"
    assert {value for _, value in image.getcolors()} == {0, 255}
    # The full-width separators occupy the usable display area.
    assert image.getpixel((20, 438)) == 0
    assert image.getpixel((779, 438)) == 0
    if page == "fahrplan":
        assert image.getpixel((20, 58)) == 0
    assert image.getpixel((0, 0)) == 255


def test_visibility_expired_future_and_broken_records(now, trips):
    invalid = [{}, {"departure": "not a date"}, None]
    future = {**trips[0], "departure": (now + timedelta(hours=3)).isoformat()}
    expired = {**trips[0], "visible_until": now.isoformat()}
    assert visible_trains([*invalid, future, expired, *trips], now) == trips


def test_long_text_wraps_and_big_font_does_not_crash(now):
    text = "SehrLangesWort" * 100 + "\nGrüße aus Böhl-Iggelheim."
    settings = {**DEFAULTS, "font_size": 38}
    png = render({"page": "fahrplan", "now": now, "train_error": text}, settings)
    assert Image.open(BytesIO(png)).size == (800, 480)
    assert all(len(line) < 100 for line in Canvas().lines(text, 760, 38))


@pytest.mark.parametrize(
    "changes",
    [{"cancelled": True}, {"missing": True}, {"delay": 12, "messages": ["Signalstörung"]}],
)
def test_train_special_states(changes, now, trips):
    assert render({"page": "fahrplan", "now": now, "trains": [{**trips[0], **changes}]}, DEFAULTS)
