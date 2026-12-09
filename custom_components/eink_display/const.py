"""Constants for E-Ink Display Manager."""

DOMAIN = "eink_display"
VERSION = "0.2.0"
NAME = "E-Ink Display Manager"
PAGES = {
    "fahrplan": "Fahrplan",
    "wetter": "Wetter",
    "kalender": "Kalender",
    "text": "Text",
    "auto": "Seitenwechsel",
}
DEFAULTS = {
    "base_url": "http://homeassistant.local:8123",
    "page": "fahrplan",
    "train_entity": "sensor.vrn_schulbahn",
    "weather_entity": "",
    "calendar_entities": [],
    "text": "Willkommen zuhause!",
    "text_title": "Notizen",
    "fast_windows": "06:00-08:00,12:00-16:00",
    "fast_interval": 60,
    "slow_interval": 300,
    "rotation_interval": 300,
    "font_size": 28,
    "schedule_enabled": True,
    "weekly_schedule": [
        {
            "days": list(range(7)),
            "start": "00:00",
            "end": "23:59",
            "page": "fahrplan",
            "interval": 300,
        }
    ],
    "calendar_rules": [],
}
