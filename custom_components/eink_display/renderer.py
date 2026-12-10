"""Native 800x480 monochrome layouts. No browser, HTML or font downloads."""

import re
from datetime import datetime
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .tile_icons import draw_tile_icon

WIDTH, HEIGHT = 800, 480
FONTS = Path(__file__).parent / "fonts"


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
    title = settings["train_title"] if page == "fahrplan" else settings["dashboard_title"]
    canvas.text(20, 15, title, 30, True, 550)
    canvas.text(620, 19, now.strftime("%d.%m.%Y"), 22, width=160)
    canvas.rule(58)
    if page == "fahrplan":
        render_trains(canvas, snapshot, settings)
    elif page == "wetter":
        render_dashboard(canvas, snapshot)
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


def render_dashboard(c, snapshot):
    tiles = snapshot.get("dashboard_tiles", [])[:6]
    if not tiles:
        c.text(20, 180, "Kacheln im Reiter Dashboard auswählen", 28, width=760)
        return
    columns = 1 if len(tiles) == 1 else 2 if len(tiles) in (2, 4) else 3
    rows = (len(tiles) + columns - 1) // columns
    gap = 12
    width, height = (760 - gap * (columns - 1)) // columns, (350 - gap * (rows - 1)) // rows
    for index, tile in enumerate(tiles):
        x = 20 + (index % columns) * (width + gap)
        y = 76 + (index // columns) * (height + gap)
        center = x + width // 2
        c.draw.rounded_rectangle(
            (x, y, x + width, y + height), radius=12, fill=1, outline=0, width=2
        )
        c.centered_text(center, y + 10, tile["label"], 16, width - 24)
        draw_tile_icon(c.draw, center - 32, y + 32, tile["icon"])
        value = clean(tile["value"]) + (
            " " + tile["unit"] if tile.get("unit") and tile["value"] != "–" else ""
        )
        top = y + 106
        available = height - 118
        size = min(42, available)
        lines = []
        while size >= 18:
            lines = c.lines(value, width - 24, size, True)
            if len(lines) * (size + 4) - 4 <= available:
                break
            size -= 2
        size = max(18, size)
        max_lines = max(1, (available + 4) // (size + 4))
        lines = c.lines(value, width - 24, size, True)
        for i, line in enumerate(lines[:max_lines]):
            if i == max_lines - 1 and len(lines) > max_lines:
                line = line.rstrip() + "…"
            while line and font(size, True).getlength(line) > width - 24:
                line = line[:-2] + "…"
            c.text(
                center - font(size, True).getlength(line) / 2,
                top + i * (size + 4),
                line,
                size,
                True,
                width - 24,
            )
