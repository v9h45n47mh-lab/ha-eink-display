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


def validate(value):
    if not isinstance(value, dict):
        raise ValueError("Einstellungen müssen ein Objekt sein.")
    if set(value) - set(DEFAULTS):
        raise ValueError("Unbekannte Einstellung.")
    data = {**deepcopy(DEFAULTS), **deepcopy(value)}
    for key in (
        "base_url",
        "page",
        "train_entity",
        "weather_entity",
        "text",
        "text_title",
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
    for key, domain in (("train_entity", "sensor"), ("weather_entity", "weather")):
        if data[key] and not re.fullmatch(domain + r"\.[a-z0-9_]+", data[key]):
            raise ValueError(f"Ungültige Entität: {key}")
    calendars = data["calendar_entities"]
    if (
        not isinstance(calendars, list)
        or len(calendars) > 10
        or any(
            not isinstance(x, str) or not re.fullmatch(r"calendar\.[a-z0-9_]+", x)
            for x in calendars
        )
    ):
        raise ValueError("Bitte höchstens zehn Kalender auswählen.")
    data["calendar_entities"] = list(dict.fromkeys(calendars))
    if len(data["text"]) > 3000 or len(data["text_title"]) > 80:
        raise ValueError("Text höchstens 3000 Zeichen, Titel höchstens 80 Zeichen.")
    for key, minimum, maximum in (
        ("fast_interval", 60, 86400),
        ("slow_interval", 60, 86400),
        ("rotation_interval", 60, 86400),
        ("font_size", 22, 38),
        ("alternative_duration", 60, 3600),
    ):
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
    alternatives = data["alternative_pages"]
    if (
        not isinstance(alternatives, list)
        or len(alternatives) > 4
        or any(
            not isinstance(page, str) or page not in ("fahrplan", "wetter", "kalender", "text")
            for page in alternatives
        )
        or len(set(alternatives)) != len(alternatives)
    ):
        raise ValueError(
            "Alternative Karten: Fahrplan, Wetter, Kalender oder Text einmal auswählen."
        )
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
