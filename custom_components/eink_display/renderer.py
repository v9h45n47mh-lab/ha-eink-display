"""Native 800x480 monochrome layouts. No browser, HTML or font downloads."""

import re
from datetime import datetime
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .weather import observations

WIDTH, HEIGHT = 800, 480
FONTS = Path(__file__).parent / "fonts"
CONDITIONS = {
    "clear-night": "Klare Nacht",
    "cloudy": "Bewölkt",
    "exceptional": "Ungewöhnliches Wetter",
    "fog": "Nebel",
    "hail": "Hagel",
    "lightning": "Gewitter",
    "lightning-rainy": "Gewitterregen",
    "partlycloudy": "Leicht bewölkt",
    "pouring": "Starkregen",
    "rainy": "Regen",
    "snowy": "Schnee",
    "snowy-rainy": "Schneeregen",
    "sunny": "Sonnig",
    "windy": "Windig",
    "windy-variant": "Windig / bewölkt",
}
WEEKDAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")


@lru_cache(maxsize=64)
def font(size, bold=False):
    return ImageFont.truetype(
        str(FONTS / ("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf")), size
    )


def parse_date(value, zone):
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=zone) if parsed.tzinfo is None else parsed.astimezone(zone)
    except ValueError:
        return None


def clean(value, fallback="–"):
    if value is None or value == "":
        return fallback
    return " ".join(str(value).split())


def number(value, suffix=""):
    try:
        return f"{float(value):g}".replace(".", ",") + suffix
    except ValueError, TypeError:
        return "–"


def station_name(value):
    return re.sub(r"\bBahnhof\b", "Bhf", clean(value))


def line_label(value):
    labels = []
    for item in value if isinstance(value, list) else [value]:
        label = clean(item, "")
        if match := re.match(r"^S\s*(\d+[A-Za-z]?)\b", label):
            label = "S" + match[1]
        if label and label not in labels:
            labels.append(label)
    return " / ".join(labels)


class Canvas:
    def __init__(self):
        self.image = Image.new("1", (WIDTH, HEIGHT), 1)
        self.draw = ImageDraw.Draw(self.image)
        self.draw.fontmode = "1"

    def text(self, x, y, value, size=28, bold=False, width=None):
        value = clean(value, "")
        face = font(size, bold)
        if width is not None and face.getlength(value) > width:
            while value and face.getlength(value + "…") > width:
                value = value[:-1]
            value += "…"
        self.draw.text((x, y), value, font=face, fill=0, anchor="lt")

    def lines(self, value, width, size=28, bold=False):
        face = font(size, bold)
        result = []
        for paragraph in str(value).splitlines() or [""]:
            line = ""
            for word in paragraph.split():
                if line and face.getlength(line + " " + word) > width:
                    result.append(line)
                    line = ""
                while face.getlength(word) > width:
                    piece = word
                    while piece and face.getlength(piece) > width:
                        piece = piece[:-1]
                    if not piece:
                        break
                    result.append(piece)
                    word = word[len(piece) :]
                line = (line + " " + word).strip()
            result.append(line)
        return result

    def paragraph(self, x, y, value, width=760, size=28, max_lines=8, bold=False):
        lines = self.lines(value, width, size, bold)
        for index, line in enumerate(lines[:max_lines]):
            if index == max_lines - 1 and len(lines) > max_lines:
                line = line.rstrip() + " …"
            self.text(x, y + index * (size + 10), line, size, bold, width)

    def rule(self, y):
        self.draw.line((20, y, 780, y), fill=0, width=2)

    def centered_text(self, x, y, value, size=18, width=360):
        value = clean(value, "")
        face = font(size)
        if face.getlength(value) > width:
            while value and face.getlength(value + "…") > width:
                value = value[:-1]
            value += "…"
        self.text(x - face.getlength(value) / 2, y, value, size)


def render(snapshot, settings):
    canvas = Canvas()
    now = snapshot["now"]
    page = snapshot["page"]
    if page == "off":
        output = BytesIO()
        canvas.image.save(output, format="PNG", optimize=True)
        return output.getvalue()
    title = settings["train_title"] if page == "fahrplan" else settings["weather_title"]
    canvas.text(20, 15, title, 30, True, 550)
    canvas.text(620, 19, now.strftime("%d.%m.%Y"), 22, width=160)
    canvas.rule(58)
    if page == "fahrplan":
        render_trains(canvas, snapshot, settings)
    elif page == "wetter":
        render_weather(canvas, snapshot, settings)
    canvas.rule(438)
    updated = parse_date(snapshot.get("train_updated"), now.tzinfo) if page == "fahrplan" else now
    canvas.text(20, 450, "Stand: " + (updated.strftime("%H:%M") if updated else "–"), 18)
    if page == "fahrplan" and (field := snapshot.get("train_footer")):
        value = field["value"]
        if field["unit"] and value != "–":
            value += " " + field["unit"]
        label = clean(field["label"], "")
        if font(18).getlength(label + ": " + value) > 360:
            while label and font(18).getlength(label + "…: " + value) > 360:
                label = label[:-1]
            label = label + "…" if label else ""
        canvas.centered_text(400, 450, (label + ": " if label else "") + value)
    if page != "fahrplan" and snapshot.get("warnings"):
        canvas.text(605, 450, "Hinweis", 18, True)
    label = f"{snapshot['battery']:.0f} %" if snapshot.get("battery") is not None else "– %"
    canvas.text(780 - font(18).getlength(label), 450, label, 18)
    output = BytesIO()
    canvas.image.save(output, format="PNG", optimize=True)
    return output.getvalue()


def visible_trains(trips, now):
    result = []
    for trip in trips if isinstance(trips, list) else []:
        if not isinstance(trip, dict):
            continue
        departure = parse_date(trip.get("departure"), now.tzinfo)
        until = parse_date(trip.get("visible_until") or trip.get("departure"), now.tzinfo)
        if departure and until and now < until and departure.timestamp() <= now.timestamp() + 7200:
            result.append(trip)
    return sorted(result, key=lambda x: parse_date(x["departure"], now.tzinfo))


def render_trains(c, snapshot, settings):
    if error := snapshot.get("train_error"):
        c.paragraph(20, 82, error, bold=True, max_lines=3)
        return
    trains = visible_trains(snapshot.get("trains", []), snapshot["now"])
    if not trains:
        c.paragraph(
            20,
            90,
            "Keine beobachtete Abfahrt in den nächsten zwei Stunden.",
            size=settings["font_size"],
            max_lines=5,
        )
        return
    size = settings["font_size"]
    row_height = max(112, 2 * (size + 8) + 32)
    limit = min(settings["train_max_connections"], max(1, 352 // row_height))
    for index, trip in enumerate(trains[:limit]):
        y = 78 + index * row_height
        departure = parse_date(trip.get("departure"), snapshot["now"].tzinfo)
        line = line_label(trip.get("lines", []))
        line_size = 30
        while line_size > 12 and font(line_size, True).getlength(line) > 74:
            line_size -= 1
        c.text(20, y + 20, line, line_size, True, 74)
        c.text(
            108,
            y,
            station_name(trip.get("origin_name")),
            size,
            width=405 if settings["train_show_platforms"] else 525,
        )
        c.text(
            108,
            y + size + 8,
            station_name(trip.get("destination_name")),
            size,
            width=405 if settings["train_show_platforms"] else 525,
        )
        if settings["train_show_platforms"]:
            c.text(
                530,
                y + 3,
                "Gl. " + clean(trip.get("platform") or trip.get("planned_platform")),
                23,
                width=105,
            )
            c.text(530, y + size + 11, "Gl. " + clean(trip.get("arrival_platform")), 23, width=105)
        cancelled = trip.get("cancelled")
        c.text(
            650,
            y - 2,
            trip.get("scheduled") if cancelled else departure.strftime("%H:%M"),
            34,
            True,
            130,
        )
        c.text(
            650,
            y + size + 6,
            trip.get("arrival_scheduled") if cancelled else trip.get("arrival"),
            32,
            False,
            130,
        )
        note = ""
        if cancelled:
            note = "Fällt aus"
        elif trip.get("missing"):
            note = "Kein aktueller VRN-Treffer"
        else:
            try:
                delay = int(trip.get("delay") or 0)
            except TypeError, ValueError:
                delay = 0
            if delay > 0:
                note = f"+{delay} Min · geplant {clean(trip.get('scheduled'))}"
            messages = trip.get("messages", [])
            if (
                settings["train_show_messages"]
                and delay > 0
                and isinstance(messages, list)
                and messages
            ):
                note += " · " + " · ".join(map(str, messages))
        if note:
            c.text(108, y + 2 * (size + 8), note, 19, True, 672)
        if index < min(len(trains), limit) - 1:
            c.rule(y + row_height - 10)
    if len(trains) > limit:
        c.text(20, 412, f"+ {len(trains) - limit} weitere Verbindungen", 18)


def render_weather(c, snapshot, settings):
    weather = snapshot.get("weather") or {}
    fields = snapshot.get("weather_fields")
    if fields is None:
        fields, _ = observations(settings, weather, {})
    show_forecast = settings["weather_forecast_days"] > 0
    top, bottom = 78, 286 if show_forecast else 424
    condition = weather.get("state")
    if settings["weather_show_condition"] and condition not in (None, "unavailable", "unknown"):
        c.text(20, top, CONDITIONS.get(condition, condition), 26, True, 760)
        top += 42

    # Always fit the selected fields before the forecast/footer; no resizing of the PNG.
    def tile(x, y, width, height, item, large=False):
        c.text(x, y, item["label"], 19, width=width)
        value = item["value"] + (
            " " + item["unit"] if item["unit"] and item["value"] != "–" else ""
        )
        size = min(82 if large else 38, max(22, height - 33))
        while size > 22 and font(size, True).getlength(value) > width:
            size -= 2
        c.text(x, y + 29, value, size, True, width)

    if settings["weather_layout"] == "hero" and len(fields) > 1:
        tile(20, top, 350, bottom - top, fields[0], True)
        rest = fields[1:]
        columns = 1 if len(rest) <= 3 else 2
        rows = (len(rest) + columns - 1) // columns
        height = (bottom - top) // rows
        for i, item in enumerate(rest):
            width = 390 // columns
            tile(
                400 + (i % columns) * width, top + (i // columns) * height, width - 12, height, item
            )
    else:
        columns = 1 if len(fields) == 1 else 2 if len(fields) <= 4 else 3
        rows = (len(fields) + columns - 1) // columns
        for i, item in enumerate(fields):
            width, height = 768 // columns, (bottom - top) // rows
            tile(
                20 + (i % columns) * width,
                top + (i // columns) * height,
                width - 14,
                height,
                item,
                len(fields) == 1,
            )
    if not show_forecast:
        return
    c.rule(299)
    forecast = [item for item in weather.get("forecast", []) if isinstance(item, dict)]
    if not forecast:
        c.text(20, 330, "Keine Tagesvorhersage verfügbar", 24, width=760)
        return
    days = settings["weather_forecast_days"]
    unit = weather.get("attributes", {}).get("temperature_unit", "°C")
    for i, item in enumerate(forecast[:days]):
        width = 768 // days
        x = 20 + i * width
        day = parse_date(item.get("datetime"), snapshot["now"].tzinfo)
        label = f"{WEEKDAYS[day.weekday()]} {day:%d.%m.}" if day else "–"
        c.text(x, 314, label, 22, True, width - 12)
        c.text(
            x,
            351,
            number(item.get("temperature")) + " / " + number(item.get("templow")) + " " + unit,
            25,
            True,
            width - 12,
        )
        c.text(
            x,
            395,
            CONDITIONS.get(item.get("condition"), clean(item.get("condition"))),
            19,
            width=width - 12,
        )
