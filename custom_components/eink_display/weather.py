"""Weather page validation and current observations, including standalone stations."""

import math
import re

# Attribute and unit on weather.*; sensor.* always supplies its own unit unchanged.
METRICS = {
    "temperature": ("temperature", "temperature_unit", "°C"),
    "apparent_temperature": ("apparent_temperature", "temperature_unit", "°C"),
    "humidity": ("humidity", None, "%"),
    "wind_speed": ("wind_speed", "wind_speed_unit", "km/h"),
    "wind_gust_speed": ("wind_gust_speed", "wind_speed_unit", "km/h"),
    "wind_bearing": ("wind_bearing", None, "°"),
    "pressure": ("pressure", "pressure_unit", "hPa"),
    "precipitation": (None, None, ""),
    "uv_index": ("uv_index", None, ""),
    "illuminance": (None, None, ""),
    "custom": (None, None, ""),
}


def validate_weather(data):
    if (
        not isinstance(data["weather_title"], str)
        or not 1 <= len(data["weather_title"].strip()) <= 80
    ):
        raise ValueError("Wettertitel: 1 bis 80 Zeichen.")
    if data["weather_layout"] not in ("hero", "grid"):
        raise ValueError("Unbekanntes Wetterlayout.")
    if type(data["weather_show_condition"]) is not bool:
        raise ValueError("Wetterzustand anzeigen muss ein Schalter sein.")
    days = data["weather_forecast_days"]
    if type(days) is not int or days not in range(4):
        raise ValueError("Vorhersage: 0 bis 3 Tage.")
    fields = data["weather_fields"]
    if not isinstance(fields, list) or not 1 <= len(fields) <= 6:
        raise ValueError("Bitte einen bis sechs Wettermesswerte konfigurieren.")
    for field in fields:
        required = {"metric", "entity", "label", "decimals"}
        if (
            not isinstance(field, dict)
            or not required <= set(field)
            or set(field) - required - {"train_footer"}
        ):
            raise ValueError("Ungültiger Wettermesswert.")
        field.setdefault("train_footer", False)
        if type(field["train_footer"]) is not bool:
            raise ValueError("Im Fahrplan anzeigen muss ein Schalter sein.")
        if not isinstance(field["metric"], str) or field["metric"] not in METRICS:
            raise ValueError("Unbekannter Wettermesswert.")
        if not isinstance(field["entity"], str) or (
            field["entity"] and not re.fullmatch(r"sensor\.[a-z0-9_]+", field["entity"])
        ):
            raise ValueError("Bitte einen Sensor als Wetterquelle auswählen.")
        if METRICS[field["metric"]][0] is None and not field["entity"]:
            raise ValueError("Für Regen, Helligkeit und eigene Messwerte einen Sensor auswählen.")
        if not isinstance(field["label"], str) or not 1 <= len(field["label"].strip()) <= 30:
            raise ValueError("Messwertbeschriftung: 1 bis 30 Zeichen.")
        if type(field["decimals"]) is not int or field["decimals"] not in range(3):
            raise ValueError("Nachkommastellen: 0 bis 2.")
    if sum(field["train_footer"] for field in fields) > 1:
        raise ValueError("Bitte höchstens einen Messwert für die Fahrplan-Fußzeile auswählen.")


def observations(settings, weather, states):
    """Explicit sensor mappings never silently fall back to another source."""
    result, warnings = [], []
    attrs = weather.get("attributes", {})
    weather_ok = weather.get("state") not in (None, "unknown", "unavailable")
    for field in settings["weather_fields"]:
        attribute, unit_attribute, default_unit = METRICS[field["metric"]]
        unit, value = "", None
        if field["entity"]:
            state = states.get(field["entity"])
            if state:
                value = state.state
                unit = state.attributes.get("unit_of_measurement") or ""
        elif weather_ok:
            value = attrs.get(attribute)
            unit = attrs.get(unit_attribute, default_unit) if unit_attribute else default_unit
        try:
            numeric = float(value)
            if isinstance(value, bool) or not math.isfinite(numeric):
                raise ValueError
            text = f"{numeric:.{field['decimals']}f}".replace(".", ",")
        except ValueError, TypeError, OverflowError:
            text = "–"
            warnings.append(
                f"{field['label']}: kein gültiger Messwert ({field['entity'] or 'Wetter-Entität'})."
            )
        result.append({"label": field["label"], "value": text, "unit": str(unit)})
    return result, warnings
