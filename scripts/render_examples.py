"""Build documentation previews using fictitious appointments and sample values."""

import sys
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from custom_components.eink_display.const import DEFAULTS  # noqa: E402
from custom_components.eink_display.renderer import render  # noqa: E402
from custom_components.eink_display.weather import observations  # noqa: E402

now = datetime(2026, 12, 9, 13, 0, tzinfo=ZoneInfo("Europe/Berlin"))
snapshot = {
    "now": now,
    "battery": 89,
    "train_updated": now.isoformat(),
    "trains": [
        {
            "lines": ["S1"],
            "departure": "2026-12-09T13:34:00+01:00",
            "scheduled": "13:31",
            "visible_until": "2026-12-09T14:00:00+01:00",
            "arrival": "13:48",
            "delay": 3,
            "origin_name": "Ludwigshafen Hbf",
            "destination_name": "Böhl-Iggelheim Bahnhof",
            "platform": "5",
            "arrival_platform": "2",
        },
        {
            "lines": ["S2"],
            "departure": "2026-12-09T14:03:00+01:00",
            "scheduled": "14:03",
            "visible_until": "2026-12-09T14:33:00+01:00",
            "arrival": "14:18",
            "delay": 0,
            "origin_name": "Ludwigshafen Hbf",
            "destination_name": "Böhl-Iggelheim Bahnhof",
            "platform": "5",
            "arrival_platform": "2",
        },
    ],
    "weather": {
        "state": "partlycloudy",
        "attributes": {
            "temperature": 7.5,
            "temperature_unit": "°C",
            "humidity": 74,
            "wind_speed": 11,
            "wind_speed_unit": "km/h",
        },
        "forecast": [
            {
                "datetime": f"2026-12-{day:02d}T12:00:00+01:00",
                "temperature": high,
                "templow": low,
                "condition": cond,
            }
            for day, high, low, cond in [
                (9, 8, 2, "partlycloudy"),
                (10, 6, 1, "rainy"),
                (11, 5, 0, "sunny"),
            ]
        ],
    },
}
output = ROOT / "docs" / "previews"
output.mkdir(parents=True, exist_ok=True)
for page in ("fahrplan", "wetter"):
    data = {**snapshot, "page": page}
    settings = DEFAULTS
    (output / (page + ".png")).write_bytes(render(data, settings))
footer_settings = deepcopy(DEFAULTS)
footer_settings["weather_fields"][0].update(label="Außen", train_footer=True)
footer_values, _ = observations(footer_settings, snapshot["weather"], {})
(output / "fahrplan-wetter.png").write_bytes(
    render({**snapshot, "page": "fahrplan", "train_footer": footer_values[0]}, footer_settings)
)
station = {
    **snapshot,
    "page": "wetter",
    "weather_fields": [
        {"label": "Außen", "value": "7,5", "unit": "°C"},
        {"label": "Luftfeuchte", "value": "74", "unit": "%"},
        {"label": "Wind", "value": "11,0", "unit": "km/h"},
        {"label": "Windböen", "value": "22,0", "unit": "km/h"},
        {"label": "Regen heute", "value": "0,4", "unit": "mm"},
        {"label": "Luftdruck", "value": "1013", "unit": "hPa"},
    ],
}
(output / "wetterstation.png").write_bytes(
    render(station, {**DEFAULTS, "weather_layout": "grid", "weather_title": "Wetterstation Garten"})
)
print(output)
