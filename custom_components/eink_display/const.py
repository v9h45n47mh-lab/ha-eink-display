"""Constants for E-Ink Display Manager."""

DOMAIN = "eink_display"
VERSION = "0.8.0"
NAME = "E-Ink Display Manager"
PAGES = {
    "fahrplan": "Fahrplan",
    "wetter": "Dashboard",
    "off": "Display aus",
}
DEFAULTS = {
    "settings_version": 5,
    "base_url": "http://homeassistant.local:8123",
    "page": "fahrplan",
    "train_entity": "sensor.vrn_schulbahn",
    "train_title": "Fahrplan",
    "train_max_connections": 3,
    "train_show_platforms": True,
    "train_show_messages": True,
    "battery_entity": "",
    "weather_entity": "",
    "dashboard_title": "Dashboard",
    "dashboard_tiles": [
        {"kind": "weather", "weather_id": "weather-1"},
        {"kind": "weather", "weather_id": "weather-2"},
        {"kind": "weather", "weather_id": "weather-3"},
        {"kind": "meal", "label": "Essen heute", "icon": "meal", "entity": ""},
        {
            "kind": "dishwasher",
            "label": "Spülmaschinendienst",
            "icon": "dishwasher",
            "entity": "input_select.spuelmaschine_dienst",
        },
    ],
    "weather_fields": [
        {
            "id": "weather-1",
            "metric": "temperature",
            "entity": "",
            "label": "Temperatur",
            "decimals": 1,
            "train_footer": False,
        },
        {
            "id": "weather-2",
            "metric": "humidity",
            "entity": "",
            "label": "Luftfeuchte",
            "decimals": 0,
            "train_footer": False,
        },
        {
            "id": "weather-3",
            "metric": "wind_speed",
            "entity": "",
            "label": "Wind",
            "decimals": 1,
            "train_footer": False,
        },
    ],
    "alternative_page": "wetter",
    "alternative_duration": 300,
    "fast_windows": "06:00-08:00,12:00-16:00",
    "fast_interval": 60,
    "slow_interval": 300,
    "font_size": 28,
    "schedule_enabled": True,
    "weekly_schedule": [
        {
            "days": list(range(7)),
            "start": "00:00",
            "page": "fahrplan",
            "interval": 300,
            "alternative_page": "wetter",
        }
    ],
    "exception_calendar": "",
    "exception_schedule": [],
}
