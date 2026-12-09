"""Battery values from the receiver or a selected HA percentage/voltage sensor."""

import math

# Same piecewise curve used by the E1001 receiver (Seeed battery example).
CURVE = [
    (3.27, 0),
    (3.30, 5),
    (3.41, 10),
    (3.49, 20),
    (3.58, 30),
    (3.68, 40),
    (3.75, 50),
    (3.80, 60),
    (3.85, 70),
    (3.91, 80),
    (3.96, 90),
    (4.15, 100),
]


def percentage(value, unit):
    try:
        number = float(value)
        if isinstance(value, bool) or not math.isfinite(number):
            return None
    except ValueError, TypeError, OverflowError:
        return None
    if unit == "%":
        return round(number) if 0 <= number <= 100 else None
    if unit not in ("V", "mV"):
        return None
    if unit == "mV":
        number /= 1000
    # Reject clearly invalid measurements rather than inventing a flat/charged battery.
    if not 2.5 <= number <= 4.5:
        return None
    if number <= CURVE[0][0]:
        return 0
    for (low, a), (high, b) in zip(CURVE, CURVE[1:]):
        if number <= high:
            return round(a + (number - low) / (high - low) * (b - a))
    return 100


def reading(settings, states, telemetry):
    entity = settings["battery_entity"]
    if entity:
        state = states.get(entity)
        value = (
            percentage(state.state, state.attributes.get("unit_of_measurement")) if state else None
        )
        warning = (
            ""
            if value is not None
            else f"Akku: {entity} liefert keinen gültigen Prozent- oder Spannungswert (% / V / mV)."
        )
        return value, entity, warning
    warning = (
        ""
        if telemetry is not None
        else "Akku: noch kein Wert vom Display. In den Einstellungen einen Batteriesensor wählen oder Empfängerfirmware ab 0.3.0 installieren."
    )
    return telemetry, "Display", warning
