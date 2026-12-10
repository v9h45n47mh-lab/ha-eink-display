"""Local monochrome weather symbols drawn directly on the 800×480 image."""

from math import cos, pi, sin


def draw_weather_icon(draw, x, y, condition):
    """Draw a 64×64 symbol; unknown conditions use a neutral outlined diamond."""

    def line(points, width=3):
        draw.line([(x + px, y + py) for px, py in points], fill=0, width=width)

    def ellipse(box, fill=1, outline=0, width=3):
        draw.ellipse(
            tuple(v + (x if i % 2 == 0 else y) for i, v in enumerate(box)),
            fill=fill,
            outline=outline,
            width=width,
        )

    def sun(cx=32, cy=31, radius=12):
        ellipse((cx - radius, cy - radius, cx + radius, cy + radius))
        for i in range(8):
            angle = i * pi / 4
            line(
                [
                    (round(cx + cos(angle) * r), round(cy + sin(angle) * r))
                    for r in (radius + 5, radius + 11)
                ]
            )

    def cloud():
        ellipse((5, 24, 31, 47), fill=0)
        ellipse((17, 12, 47, 45), fill=0)
        ellipse((36, 24, 60, 47), fill=0)
        draw.rectangle((x + 17, y + 29, x + 47, y + 47), fill=0)
        ellipse((8, 27, 28, 44), outline=1, width=1)
        ellipse((20, 15, 44, 42), outline=1, width=1)
        ellipse((39, 27, 57, 44), outline=1, width=1)
        draw.rectangle((x + 17, y + 29, x + 47, y + 44), fill=1)

    def rain(heavy=False):
        for px in (16, 32, 48):
            line([(px + 2, 51), (px - 2, 60)], 4 if heavy else 3)

    def snow(cx):
        line([(cx, 50), (cx, 62)], 2)
        line([(cx - 5, 53), (cx + 5, 59)], 2)
        line([(cx - 5, 59), (cx + 5, 53)], 2)

    if condition == "sunny":
        sun()
    elif condition == "clear-night":
        ellipse((10, 7, 54, 53), fill=0)
        ellipse((27, 3, 60, 40), outline=1, width=1)
    elif condition == "windy":
        line([(5, 20), (43, 20), (50, 15), (50, 9), (44, 5), (38, 9)])
        line([(5, 31), (54, 31), (59, 27), (59, 22)])
        line([(5, 42), (37, 42), (44, 47), (44, 54), (38, 58), (32, 54)])
    elif condition in (
        "cloudy",
        "partlycloudy",
        "rainy",
        "pouring",
        "snowy",
        "snowy-rainy",
        "hail",
        "lightning",
        "lightning-rainy",
        "fog",
        "windy-variant",
    ):
        if condition == "partlycloudy":
            sun(20, 20, 8)
        cloud()
        if condition in ("rainy", "pouring"):
            rain(condition == "pouring")
        elif condition == "snowy":
            for cx in (18, 45):
                snow(cx)
        elif condition == "snowy-rainy":
            line([(17, 51), (13, 61)])
            snow(44)
        elif condition == "hail":
            for cx in (16, 32, 48):
                ellipse((cx - 2, 54, cx + 2, 58), fill=0, width=1)
        elif condition in ("lightning", "lightning-rainy"):
            draw.polygon(
                [
                    (x + px, y + py)
                    for px, py in [(31, 38), (23, 53), (32, 53), (28, 63), (43, 46), (34, 46)]
                ],
                fill=0,
            )
            if condition == "lightning-rainy":
                line([(13, 51), (9, 60)])
                line([(54, 51), (50, 60)])
        elif condition in ("fog", "windy-variant"):
            line([(5, 53), (49, 53)])
            line([(15, 61), (59, 61)])
    else:
        line([(32, 8), (56, 32), (32, 56), (8, 32), (32, 8)])
        line([(32, 22), (32, 34)])
        ellipse((30, 40, 34, 44), fill=0, width=1)
