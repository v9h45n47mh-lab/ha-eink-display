"""Read-only dashboard tiles from HA states, with no forecast or service calls."""

import math
import re
from copy import deepcopy
from datetime import timedelta

from .const import DEFAULTS
from .weather import observations

ICONS = {
    "temperature": "Temperatur",
    "humidity": "Luftfeuchte",
    "wind": "Wind",
    "rain": "Regen",
    "pressure": "Luftdruck",
    "sun": "Sonne",
    "brightness": "Helligkeit",
    "meal": "Essen",
    "dishwasher": "Spülmaschine",
    "lock": "Schloss",
    "window": "Fenster",
    "door": "Tür",
    "solar": "Solaranlage",
    "car": "Auto",
    "battery": "Batterie",
    "power": "Energie",
    "home": "Haus",
    "person": "Person",
    "plug": "Steckdose",
    "info": "Information",
}
METRIC_ICONS = {
    "temperature": "temperature",
    "apparent_temperature": "temperature",
    "humidity": "humidity",
    "wind_speed": "wind",
    "wind_gust_speed": "wind",
    "wind_bearing": "wind",
    "pressure": "pressure",
    "precipitation": "rain",
    "uv_index": "sun",
    "illuminance": "brightness",
    "custom": "info",
}
TILE_DEFAULTS = {
    "weather_id": "",
    "entity": "",
    "attribute": "",
    "value": "",
    "label": "",
    "icon": "",
    "unit": "",
    "decimals": 1,
}
KINDS = {"weather", "meal", "dishwasher", "energy", "entity", "text"}
ENTITY_PATTERN = r"(?:sensor|binary_sensor|input_select|select|input_text|input_number|input_boolean|lock|cover|switch|light|weather)\.[a-z0-9_]+"


def normalize_dashboard(value):
    """Keep old sensor mappings and page keys; retire all forecast/layout options."""
    data = deepcopy(value)
    for key in (
        "weather_forecast_days",
        "weather_forecast_hours",
        "weather_show_condition",
        "weather_layout",
        "weather_title",
        "dashboard_title",
    ):
        data.pop(key, None)
    fields = data.setdefault("weather_fields", deepcopy(DEFAULTS["weather_fields"]))
    if isinstance(fields, list):
        used = {f.get("id") for f in fields if isinstance(f, dict) and isinstance(f.get("id"), str)}
        next_id = 1
        for field in fields:
            if not isinstance(field, dict) or "id" in field:
                continue
            while f"weather-{next_id}" in used:
                next_id += 1
            field["id"] = f"weather-{next_id}"
            used.add(field["id"])
        if "dashboard_tiles" not in data:
            data["dashboard_tiles"] = [
                {"kind": "weather", "weather_id": f["id"]}
                for f in fields[:4]
                if isinstance(f, dict) and "id" in f
            ] + deepcopy(DEFAULTS["dashboard_tiles"][-2:])
    return data


def validate_dashboard(data):
    tiles = data["dashboard_tiles"]
    if not isinstance(tiles, list) or len(tiles) > 6:
        raise ValueError("Auf dem Dashboard sind höchstens sechs Kacheln möglich.")
    ids = {f["id"] for f in data["weather_fields"]}
    selected = set()
    for tile in tiles:
        if not isinstance(tile, dict) or set(tile) - {"kind", *TILE_DEFAULTS}:
            raise ValueError("Ungültige Dashboardkachel.")
        if not isinstance(tile.get("kind"), str) or tile["kind"] not in KINDS:
            raise ValueError("Unbekannte Kachelart.")
        for key, default in TILE_DEFAULTS.items():
            tile.setdefault(key, default)
        for key, maximum in (
            ("label", 30),
            ("icon", 30),
            ("weather_id", 80),
            ("entity", 255),
            ("attribute", 120),
            ("value", 240),
            ("unit", 20),
        ):
            if not isinstance(tile[key], str) or len(tile[key]) > maximum:
                raise ValueError(f"Ungültiges Kachelfeld: {key}.")
        if tile["icon"] and tile["icon"] not in ICONS:
            raise ValueError("Unbekanntes Kachelsymbol.")
        if type(tile["decimals"]) is not int or tile["decimals"] not in range(3):
            raise ValueError("Nachkommastellen: 0 bis 2.")
        if tile["entity"] and not re.fullmatch(ENTITY_PATTERN, tile["entity"]):
            raise ValueError("Bitte eine passende Home-Assistant-Entität auswählen.")
        if tile["attribute"] and not re.fullmatch(
            r"[a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+)*", tile["attribute"]
        ):
            raise ValueError("Attribut als Name oder Pfad wie power.value angeben.")
        if tile["kind"] == "weather":
            if tile["weather_id"] not in ids or tile["weather_id"] in selected:
                raise ValueError("Wettermesswert fehlt oder ist bereits auf dem Dashboard.")
            selected.add(tile["weather_id"])
        else:
            if not tile["label"].strip() or not tile["icon"]:
                raise ValueError("Beschriftung und Symbol der Kachel wählen.")
            if tile["kind"] in ("entity", "energy", "dishwasher") and not tile["entity"]:
                raise ValueError("Bitte eine Datenquelle für die Kachel wählen.")
            if tile["kind"] == "text" and not tile["value"].strip():
                raise ValueError("Bitte einen Text für die Kachel eingeben.")


def meal_source(states, entity):
    if entity:
        return states.get(entity)
    candidates = [
        s
        for s in states.async_all("sensor")
        if isinstance(s.attributes.get("meals"), list)
        and (
            isinstance(s.attributes.get("entries"), dict)
            or isinstance(s.attributes.get("days"), list)
        )
    ]
    return candidates[0] if len(candidates) == 1 else None


def meal_for_date(state, day):
    attrs = state.attributes
    date = day.isoformat()
    if isinstance(attrs.get("entries"), dict):
        entry = attrs["entries"].get(date)
    elif isinstance(attrs.get("days"), list):
        entry = next(
            (
                day.get("entry")
                for day in attrs["days"]
                if isinstance(day, dict) and day.get("date") == date
            ),
            None,
        )
    else:
        raise ValueError("Quelle ist kein Essensplaner-Wochenplan")
    if entry is None:
        return "Nicht geplant"
    if not isinstance(entry, dict):
        raise ValueError("Ungültiger Essensplaneintrag")
    title = entry.get("title")
    if not title and entry.get("meal_id") and isinstance(attrs.get("meals"), list):
        title = next(
            (
                meal.get("name")
                for meal in attrs["meals"]
                if isinstance(meal, dict) and meal.get("id") == entry["meal_id"]
            ),
            None,
        )
    if not isinstance(title, str) or not title.strip():
        raise ValueError("Gericht hat keinen Namen")
    return " ".join(title.split())


def attribute_value(attrs, path):
    if path in attrs:
        return attrs[path]
    value = attrs
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            return None
        value = value[part]
    return value


def state_text(state, raw):
    domain = state.entity_id.split(".", 1)[0]
    if domain == "lock":
        return {
            "locked": "Verriegelt",
            "unlocked": "Entriegelt",
            "jammed": "Blockiert",
            "locking": "Wird verriegelt",
            "unlocking": "Wird entriegelt",
            "open": "Offen",
            "opening": "Öffnet",
        }.get(raw, str(raw))
    if domain == "cover":
        return {
            "open": "Offen",
            "closed": "Geschlossen",
            "opening": "Öffnet",
            "closing": "Schließt",
            "stopped": "Gestoppt",
        }.get(raw, str(raw))
    if raw in ("on", "off"):
        device_class = state.attributes.get("device_class")
        labels = {
            "window": ("Offen", "Geschlossen"),
            "door": ("Offen", "Geschlossen"),
            "garage_door": ("Offen", "Geschlossen"),
            "opening": ("Offen", "Geschlossen"),
            "lock": ("Entriegelt", "Verriegelt"),
            "motion": ("Bewegung", "Keine Bewegung"),
            "occupancy": ("Belegt", "Frei"),
            "presence": ("Anwesend", "Abwesend"),
            "moisture": ("Feucht", "Trocken"),
            "smoke": ("Rauch erkannt", "Kein Rauch"),
            "safety": ("Unsicher", "Sicher"),
            "battery": ("Niedrig", "Normal"),
            "problem": ("Störung", "OK"),
            "connectivity": ("Verbunden", "Getrennt"),
        }.get(device_class, ("Ein", "Aus"))
        return labels[raw == "off"]
    return str(raw)


def entity_reading(tile, state):
    raw = attribute_value(state.attributes, tile["attribute"]) if tile["attribute"] else state.state
    if raw is None or raw in ("unknown", "unavailable", "") or isinstance(raw, (dict, list, tuple)):
        raise ValueError("Kein gültiger Entitätswert")
    unit = tile["unit"] or (
        str(state.attributes.get("unit_of_measurement") or "") if not tile["attribute"] else ""
    )
    if isinstance(raw, bool):
        return ("Ja" if raw else "Nein"), unit
    try:
        numeric = float(raw)
    except ValueError, TypeError:
        if tile["kind"] == "energy":
            raise ValueError("Kein numerischer Energiewert") from None
        return (state_text(state, raw) if not tile["attribute"] else str(raw)), unit
    if not math.isfinite(numeric):
        raise ValueError("Kein endlicher Messwert")
    return f"{numeric:.{tile['decimals']}f}".replace(".", ","), unit


def dashboard_values(settings, states, now):
    """Resolve only selected tiles; never send commands to the source entities."""
    values, warnings = [], []
    fields = {f["id"]: f for f in settings["weather_fields"]}
    for tile in settings["dashboard_tiles"]:
        kind = tile["kind"]
        value = {
            "label": tile.get("label", ""),
            "icon": tile.get("icon", "info"),
            "value": "Nicht verfügbar",
            "unit": "",
        }
        if kind == "weather":
            field = fields[tile["weather_id"]]
            entity = settings["weather_entity"]
            state = states.get(entity) if entity and not field["entity"] else None
            weather = {"state": state.state, "attributes": state.attributes} if state else {}
            readings, notes = observations({"weather_fields": [field]}, weather, states)
            value.update(readings[0])
            value["label"] = tile.get("label") or field["label"]
            value["icon"] = tile.get("icon") or METRIC_ICONS[field["metric"]]
            warnings.extend(notes)
        elif kind == "text":
            value["value"] = tile["value"]
        else:
            if kind == "meal":
                tomorrow = now.hour >= 13
                day = now.date() + timedelta(days=int(tomorrow))
                value["label"] = "Essen morgen" if tomorrow else "Essen heute"
            state = (
                meal_source(states, tile["entity"])
                if kind == "meal"
                else states.get(tile["entity"])
            )
            try:
                if state is None or state.state in ("unknown", "unavailable"):
                    raise ValueError("Quelle fehlt oder ist nicht verfügbar")
                if kind == "meal":
                    value["value"] = meal_for_date(state, day)
                else:
                    value["value"], value["unit"] = entity_reading(tile, state)
            except ValueError, TypeError:
                warnings.append(
                    f"{value['label']}: Datenquelle prüfen oder im Reiter Dashboard auswählen."
                )
        values.append(value)
    return values, warnings
