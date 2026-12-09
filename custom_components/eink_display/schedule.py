"""Weekly display plans and calendar exceptions in the HA time zone."""

import re
from datetime import datetime, timedelta

from .const import PAGES


def minute(value, end=False):
    if not isinstance(value, str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError("Zeiten bitte als HH:MM zwischen 00:00 und 23:59 eingeben.")
    # The UI's last minute means the end of the day, without a 23:59 gap.
    return 1440 if end and value == "23:59" else int(value[:2]) * 60 + int(value[3:])


def validate_rows(rows):
    if not isinstance(rows, list) or len(rows) > 100:
        raise ValueError("Höchstens 100 Zeitintervalle pro Plan.")
    occupied = [[] for _ in range(7)]
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"days", "start", "end", "page", "interval"}:
            raise ValueError("Ungültiges Zeitintervall.")
        days = row["days"]
        if (
            not isinstance(days, list)
            or not days
            or len(days) > 7
            or any(type(day) is not int or day not in range(7) for day in days)
            or len(set(days)) != len(days)
        ):
            raise ValueError("Mindestens einen gültigen Wochentag auswählen.")
        start, end = minute(row["start"]), minute(row["end"], end=True)
        if start >= end:
            raise ValueError(
                "Das Ende muss nach dem Beginn liegen. Über Nacht zwei Intervalle anlegen."
            )
        if not isinstance(row["page"], str) or row["page"] not in PAGES:
            raise ValueError("Bitte einen gültigen Inhalt auswählen.")
        if type(row["interval"]) is not int or not 60 <= row["interval"] <= 86400:
            raise ValueError("Aktualisierung: ganze Sekunden zwischen 60 und 86400.")
        for day in days:
            if any(
                start < other_end and end > other_start for other_start, other_end in occupied[day]
            ):
                raise ValueError(
                    "Zeitintervalle desselben Plans dürfen sich an einem Tag nicht überschneiden."
                )
            occupied[day].append((start, end))


def validate_plan(data):
    if type(data["schedule_enabled"]) is not bool:
        raise ValueError("Zeitplan aktiv muss ein Schalter sein.")
    validate_rows(data["weekly_schedule"])
    rules = data["calendar_rules"]
    if not isinstance(rules, list) or len(rules) > 10:
        raise ValueError("Höchstens zehn Kalenderregeln.")
    for rule in rules:
        if not isinstance(rule, dict) or set(rule) != {"name", "calendars", "match", "intervals"}:
            raise ValueError("Ungültige Kalenderregel.")
        if not isinstance(rule["name"], str) or not rule["name"].strip() or len(rule["name"]) > 80:
            raise ValueError(
                "Bitte einen Namen für die Kalenderregel vergeben (maximal 80 Zeichen)."
            )
        if not isinstance(rule["match"], str) or len(rule["match"]) > 100:
            raise ValueError("Kalender-Suchtext darf höchstens 100 Zeichen enthalten.")
        entities = rule["calendars"]
        if (
            not isinstance(entities, list)
            or not 1 <= len(entities) <= 10
            or any(
                not isinstance(e, str) or not re.fullmatch(r"calendar\.[a-z0-9_]+", e)
                for e in entities
            )
        ):
            raise ValueError("Bitte einen bis zehn Kalender für die Regel auswählen.")
        validate_rows(rule["intervals"])


def migrate_windows(settings, windows):
    """Preserve v0.1's page and fast/slow times in the new visible editor."""
    edges = sorted({0, 1440, *(edge for pair in windows for edge in pair)})
    rows = []
    for start, end in zip(edges, edges[1:]):
        active = any(a <= start < b if a < b else start >= a or start < b for a, b in windows)
        interval = settings["fast_interval"] if active else settings["slow_interval"]
        if rows and rows[-1]["interval"] == interval:
            rows[-1]["end"] = "23:59" if end == 1440 else f"{end // 60:02}:{end % 60:02}"
        else:
            rows.append(
                {
                    "days": list(range(7)),
                    "start": f"{start // 60:02}:{start % 60:02}",
                    "end": "23:59" if end == 1440 else f"{end // 60:02}:{end % 60:02}",
                    "page": settings["page"],
                    "interval": interval,
                }
            )
    return rows


def event_date(value, tz):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.replace(tzinfo=tz) if parsed.tzinfo is None else parsed.astimezone(tz)
    except ValueError:
        return None


def rule_active(rule, events, now):
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=1)
    match = rule["match"].strip().casefold()
    for entity in rule["calendars"]:
        for event in events.get(entity, []):
            event_start, event_end = (
                event_date(event.get("start"), now.tzinfo),
                event_date(event.get("end"), now.tzinfo),
            )
            if (
                event_start
                and event_end
                and event_start < end
                and event_end > start
                and (not match or match in str(event.get("summary", "")).casefold())
            ):
                return True
    return False


def matching_row(rows, now):
    current = now.hour * 60 + now.minute
    return next(
        (
            row
            for row in rows
            if now.weekday() in row["days"]
            and minute(row["start"]) <= current < minute(row["end"], end=True)
        ),
        None,
    )


def resolve(now, settings, events):
    """First matching calendar interval, then weekly interval, then explicit fallback."""
    fallback = {
        "page": settings["page"],
        "interval": settings["slow_interval"],
        "source": "Standardanzeige",
    }
    if not settings["schedule_enabled"]:
        return {**fallback, "source": "Manuell"}
    for index, rule in enumerate(settings["calendar_rules"]):
        if rule_active(rule, events, now) and (row := matching_row(rule["intervals"], now)):
            return {**row, "source": rule["name"], "rule": f"calendar-{index}"}
    if row := matching_row(settings["weekly_schedule"], now):
        return {**row, "source": "Wochenplan", "rule": "weekly"}
    return fallback


def plan_due(now, settings, selection, events=None):
    """Never sleep past a plan boundary or local midnight, including DST folds."""
    interval = selection["interval"]
    start = minute(selection.get("start", "00:00"))
    anchor = now.replace(hour=start // 60, minute=start % 60, second=0, microsecond=0, fold=0)
    candidates = [
        anchor.timestamp()
        + (int((now.timestamp() - anchor.timestamp()) // interval) + 1) * interval
    ]
    if selection["page"] == "off":
        candidates = []  # Empty panel has no periodic redraw; only plan boundaries matter.
    rows = settings["weekly_schedule"] + [
        row
        for rule in settings["calendar_rules"]
        if rule_active(rule, events or {}, now)
        for row in rule["intervals"]
    ]
    for day_delta in (0, 1):
        day = now.date() + timedelta(days=day_delta)
        edges = {0, 1440}
        if settings["schedule_enabled"]:
            edges |= {
                minute(row[key], end=key == "end")
                for row in rows
                if day.weekday() in row["days"]
                for key in ("start", "end")
            }
        for edge in edges:
            for fold in (0, 1):
                boundary = datetime(day.year, day.month, day.day, tzinfo=now.tzinfo) + timedelta(
                    minutes=edge
                )
                timestamp = boundary.replace(fold=fold).timestamp()
                if timestamp > now.timestamp():
                    candidates.append(timestamp)
    return min(candidates)
