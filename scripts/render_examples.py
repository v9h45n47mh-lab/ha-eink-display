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
    },
}
output = ROOT / "docs" / "previews"
output.mkdir(parents=True, exist_ok=True)
for page in ("fahrplan",):
    data = {**snapshot, "page": page}
    settings = DEFAULTS
    (output / (page + ".png")).write_bytes(render(data, settings))
footer_settings = deepcopy(DEFAULTS)
footer_settings["weather_fields"][0].update(label="Außen", train_footer=True)
footer_values, _ = observations(footer_settings, snapshot["weather"], {})
(output / "fahrplan-wetter.png").write_bytes(
    render({**snapshot, "page": "fahrplan", "train_footer": footer_values[0]}, footer_settings)
)
tiles = [
    {"label": "Temperatur", "value": "5,6", "unit": "°C", "icon": "temperature"},
    {"label": "Wind", "value": "5,5", "unit": "km/h", "icon": "wind"},
    {"label": "PV-Leistung", "value": "2,3", "unit": "kW", "icon": "solar"},
    {"label": "Essen heute", "value": "Spaghetti mit Tomatensauce", "unit": "", "icon": "meal"},
    {"label": "Spülmaschinendienst", "value": "Maximilian", "unit": "", "icon": "dishwasher"},
    {"label": "Küchenfenster", "value": "Geschlossen", "unit": "", "icon": "window"},
]
(output / "dashboard.png").write_bytes(render({**snapshot, "page": "wetter", "dashboard_tiles": tiles}, DEFAULTS))
weather_tiles = [
    {"label": "Temperatur", "value": "5,6", "unit": "°C", "icon": "temperature"},
    {"label": "Wind", "value": "5,5", "unit": "km/h", "icon": "wind"},
    {"label": "Helligkeit", "value": "5,1", "unit": "lx", "icon": "brightness"},
]
(output / "dashboard-wetter.png").write_bytes(render({**snapshot, "page": "wetter", "dashboard_tiles": weather_tiles}, DEFAULTS))
print(output)
