"""Validation and clock calculations without Home Assistant dependencies."""

import math
import re
from copy import deepcopy
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from .const import DEFAULTS, PAGES
from .schedule import migrate_windows, validate_plan
from .weather import validate_weather


def windows(value):
    result = []
    for item in value.split(","):
        if not item.strip():
            continue
        match = re.fullmatch(r"\s*([0-2]\d):([0-5]\d)-([0-2]\d):([0-5]\d)\s*", item)
        if not match:
            raise ValueError("Zeitfenster wie 06:00-08:00,12:00-16:00 eingeben.")
        h1, m1, h2, m2 = map(int, match.groups())
        if h1 > 23 or h2 > 23:
            raise ValueError("Stunden müssen zwischen 00 und 23 liegen.")
        result.append((h1 * 60 + m1, h2 * 60 + m2))
    return result


def migration_notes(value):
    if value.get("settings_version") == 5:
        return []
    notes = []
    if any(
        row.get("page") in ("text", "kalender", "auto") for row in value.get("weekly_schedule", [])
    ) or value.get("page") in ("text", "kalender", "auto"):
        notes.append(
            "Entfallene Ansichten wurden auf Display aus umgestellt. Bitte den Zeitplan prüfen und speichern."
        )
    if value.get("calendar_rules"):
        notes.append(
            "Feiertage/Ferien verwenden jetzt einen Kalender. Kalender und Intervalle der ersten bisherigen Regel wurden übernommen; bitte prüfen und speichern."
        )
    if any(
        "end" in row
        for key in ("weekly_schedule", "exception_schedule")
        for row in value.get(key, [])
    ):
        notes.append(
            "Der Zeitplan verwendet jetzt nur Startzeiten. Bisherige Endzeiten entfallen; "
            "Abschnitte gelten bis zum nächsten Start am selben Tag, zuletzt bis Tagesende. "
            "Bitte die angezeigten Intervalle prüfen und speichern."
        )
    return notes


def migrate_options(value):
    data = deepcopy(value)
    if data.get("settings_version") == 5:
        return data
    if data.get("settings_version") not in (None, 4):
        raise ValueError("Unbekannte Einstellungsversion.")
    alternatives = data.pop("alternative_pages", ["wetter"])
    rules = data.pop("calendar_rules", [])
    first = rules[0] if rules else {}
    data.setdefault("exception_calendar", (first.get("calendars") or [""])[0])
    data.setdefault("exception_schedule", first.get("intervals", []))
    for key in ("text", "text_title", "calendar_entities", "rotation_interval"):
        data.pop(key, None)

    def adapt(row):
        row.pop("end", None)
        if row.get("page") in ("text", "kalender", "auto"):
            row["page"] = "off"
        row.setdefault(
            "alternative_page",
            next(
                (p for p in alternatives if p in ("fahrplan", "wetter") and p != row.get("page")),
                "",
            ),
        )
        if row.get("page") == "off":
            row["interval"], row["alternative_page"] = None, ""

    for row in data.get("weekly_schedule", []) + data["exception_schedule"]:
        adapt(row)
    if data.get("page") in ("text", "kalender", "auto"):
        data["page"] = "off"
    data.setdefault(
        "alternative_page",
        next(
            (
                p
                for p in alternatives
                if p in ("fahrplan", "wetter") and p != data.get("page", "fahrplan")
            ),
            "",
        ),
    )
    data["settings_version"] = 5
    return data


def validate(value, *, migrate=False):
    if not isinstance(value, dict):
        raise ValueError("Einstellungen müssen ein Objekt sein.")
    if migrate:
        value = migrate_options(value)
    # Accept stored options and drafts from versions through 0.6.0 without
    # mutating them. The current condition no longer belongs to the station page.
    value = deepcopy(value)
    if "weather_forecast_days" in value:
        days = value.pop("weather_forecast_days")
        value.setdefault("weather_forecast_hours", days)
    value.pop("weather_show_condition", None)
    if set(value) - set(DEFAULTS):
        raise ValueError("Unbekannte Einstellung.")
    data = {**deepcopy(DEFAULTS), **deepcopy(value)}
    for key in (
        "base_url",
        "page",
        "train_entity",
        "weather_entity",
        "train_title",
        "battery_entity",
        "exception_calendar",
        "alternative_page",
        "fast_windows",
    ):
        if not isinstance(data[key], str):
            raise ValueError(f"Ungültiger Text: {key}")
    url = urlsplit(data["base_url"])
    if (
        url.scheme not in ("http", "https")
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or url.fragment
        or url.path not in ("", "/")
    ):
        raise ValueError(
            "Die HA-Adresse muss eine HTTP(S)-Basisadresse ohne Pfad oder Zugangsdaten sein."
        )
    try:
        _ = url.port
    except ValueError as error:
        raise ValueError("Ungültiger Port in der HA-Adresse.") from error
    data["base_url"] = data["base_url"].rstrip("/")
    if data["page"] not in PAGES:
        raise ValueError("Unbekannte Seite.")
    for key, domain in (
        ("train_entity", "sensor"),
        ("weather_entity", "weather"),
        ("battery_entity", "sensor"),
        ("exception_calendar", "calendar"),
    ):
        if data[key] and not re.fullmatch(domain + r"\.[a-z0-9_]+", data[key]):
            raise ValueError(f"Ungültige Entität: {key}")
    if data["settings_version"] != 5:
        raise ValueError("Unbekannte Einstellungsversion.")
    if not 1 <= len(data["train_title"].strip()) <= 80:
        raise ValueError("Fahrplantitel: 1 bis 80 Zeichen.")
    for key in ("train_show_platforms", "train_show_messages"):
        if type(data[key]) is not bool:
            raise ValueError("Ungültiger Fahrplanschalter.")
    if data["alternative_page"] not in ("", "fahrplan", "wetter"):
        raise ValueError("Ungültige alternative Ansicht.")
    if data["page"] == "off" or data["alternative_page"] == data["page"]:
        data["alternative_page"] = ""
    if data["page"] == "off":
        data["slow_interval"] = None
    for key, minimum, maximum in (
        ("fast_interval", 60, 86400),
        ("slow_interval", 60, 86400),
        ("train_max_connections", 1, 3),
        ("font_size", 22, 38),
        ("alternative_duration", 60, 3600),
    ):
        if key == "slow_interval" and data["page"] == "off":
            continue
        number = data[key]
        if (
            isinstance(number, bool)
            or not isinstance(number, (int, float))
            or not math.isfinite(number)
            or int(number) != number
            or not minimum <= number <= maximum
        ):
            raise ValueError(f"{key}: ganze Zahl zwischen {minimum} und {maximum} eingeben.")
        data[key] = int(number)
    windows(data["fast_windows"])
    if "weekly_schedule" not in value and "fast_windows" in value:
        data["weekly_schedule"] = migrate_windows(data, windows(data["fast_windows"]))
    validate_plan(data)
    validate_weather(data)
    return data


def interval_at(now, settings):
    minute = now.hour * 60 + now.minute
    active = any(
        (start <= minute < end if start < end else minute >= start or minute < end)
        for start, end in windows(settings["fast_windows"])
    )
    return settings["fast_interval"] if active else settings["slow_interval"]


def next_due(now, settings):
    """Align to clock intervals and re-evaluate at every schedule boundary, including DST."""
    interval = interval_at(now, settings)
    candidates = [(int(now.timestamp()) // interval + 1) * interval]
    for day_delta in (0, 1):
        day = now.date() + timedelta(days=day_delta)
        for pair in windows(settings["fast_windows"]):
            for minute in pair:
                for fold in (0, 1):
                    boundary = datetime(
                        day.year,
                        day.month,
                        day.day,
                        minute // 60,
                        minute % 60,
                        tzinfo=now.tzinfo,
                        fold=fold,
                    )
                    if boundary.timestamp() > now.timestamp():
                        candidates.append(boundary.timestamp())
    return min(candidates)
