"""Small, dependency-free monochrome symbols for display tiles."""

from math import cos, pi, sin


def draw_tile_icon(draw, x, y, icon):
    """Draw a selected symbol inside a 64×64 box."""

    def line(points, width=3):
        draw.line([(x + px, y + py) for px, py in points], fill=0, width=width)

    def box(rect, radius=0, fill=1, width=3):
        coords = tuple(v + (x if i % 2 == 0 else y) for i, v in enumerate(rect))
        draw.rounded_rectangle(coords, radius=radius, fill=fill, outline=0, width=width)

    def ellipse(rect, fill=1, width=3):
        draw.ellipse(
            tuple(v + (x if i % 2 == 0 else y) for i, v in enumerate(rect)),
            fill=fill,
            outline=0,
            width=width,
        )

    def sun(cx=32, cy=31, r=12):
        ellipse((cx - r, cy - r, cx + r, cy + r))
        for i in range(8):
            a = i * pi / 4
            line([(round(cx + cos(a) * d), round(cy + sin(a) * d)) for d in (r + 5, r + 10)])

    if icon == "temperature":
        box((25, 4, 39, 43), radius=7)
        ellipse((19, 34, 45, 60))
        line([(32, 13), (32, 47)], 5)
        ellipse((26, 41, 38, 53), fill=0)
        for yy in (12, 21, 30):
            line([(43, yy), (50, yy)], 2)
    elif icon in ("humidity", "rain"):
        draw.polygon(
            [
                (x + 32, y + 5),
                (x + 12, y + 32),
                (x + 11, y + 43),
                (x + 17, y + 54),
                (x + 32, y + 60),
                (x + 47, y + 54),
                (x + 53, y + 43),
                (x + 52, y + 32),
            ],
            fill=0,
        )
        draw.polygon(
            [
                (x + 32, y + 11),
                (x + 16, y + 34),
                (x + 15, y + 43),
                (x + 20, y + 51),
                (x + 32, y + 56),
                (x + 44, y + 51),
                (x + 49, y + 43),
                (x + 48, y + 34),
            ],
            fill=1,
        )
        if icon == "humidity":
            line([(24, 45), (40, 29)], 2)
            ellipse((22, 27, 28, 33), width=2)
            ellipse((36, 41, 42, 47), width=2)
    elif icon == "wind":
        line([(5, 20), (43, 20), (50, 15), (50, 9), (44, 5), (38, 9)])
        line([(5, 31), (54, 31), (59, 27), (59, 22)])
        line([(5, 42), (37, 42), (44, 47), (44, 54), (38, 58), (32, 54)])
    elif icon in ("sun", "brightness"):
        sun()
    elif icon == "pressure":
        ellipse((7, 7, 57, 57))
        line([(32, 32), (47, 19)], 4)
        ellipse((28, 28, 36, 36), fill=0)
        for angle in range(0, 360, 60):
            a = angle * pi / 180
            line([(round(32 + cos(a) * r), round(32 + sin(a) * r)) for r in (18, 22)], 2)
    elif icon == "meal":
        ellipse((18, 13, 49, 51))
        line([(8, 8), (8, 56)])
        line([(3, 8), (3, 23), (13, 23), (13, 8)])
        line([(57, 8), (53, 24), (57, 29), (57, 56)])
    elif icon == "dishwasher":
        box((7, 5, 57, 59), radius=4)
        line([(9, 17), (55, 17)])
        ellipse((44, 9, 49, 14), fill=0, width=1)
        ellipse((20, 27, 44, 51))
        line([(13, 27), (13, 52)], 2)
        line([(51, 27), (51, 52)], 2)
        line([(12, 54), (52, 54)], 2)
    elif icon == "lock":
        box((19, 5, 45, 40), radius=13)
        box((11, 27, 53, 59), radius=5)
        ellipse((28, 36, 36, 44), fill=0)
        line([(32, 41), (32, 50)])
    elif icon == "window":
        box((6, 5, 58, 59))
        line([(32, 6), (32, 58)])
        line([(7, 32), (57, 32)])
        line([(27, 36), (27, 45)])
        line([(37, 36), (37, 45)])
    elif icon == "door":
        box((13, 4, 51, 60))
        line([(19, 59), (19, 10), (45, 10), (45, 59)])
        ellipse((37, 32, 41, 36), fill=0, width=1)
    elif icon == "solar":
        sun(46, 16, 5)
        line([(13, 29), (50, 29), (58, 51), (5, 51), (13, 29)])
        line([(21, 29), (18, 51)], 2)
        line([(32, 29), (32, 51)], 2)
        line([(42, 29), (46, 51)], 2)
        line([(9, 40), (54, 40)], 2)
        line([(32, 52), (32, 59)])
        line([(20, 59), (44, 59)])
    elif icon == "car":
        line([(14, 28), (22, 14), (43, 14), (51, 28)])
        line([(32, 15), (32, 27)], 2)
        box((6, 27, 58, 48), radius=5)
        line([(9, 35), (16, 35)], 2)
        line([(48, 35), (55, 35)], 2)
        ellipse((12, 41, 25, 54))
        ellipse((39, 41, 52, 54))
    elif icon == "battery":
        box((4, 16, 55, 49), radius=4)
        box((55, 25, 61, 40), fill=0)
        for xx in (12, 25, 38):
            box((xx, 23, xx + 7, 42), fill=0, width=1)
    elif icon == "power":
        draw.polygon(
            [
                (x + 36, y + 3),
                (x + 12, y + 35),
                (x + 28, y + 35),
                (x + 23, y + 61),
                (x + 53, y + 24),
                (x + 36, y + 24),
            ],
            fill=0,
        )
    elif icon == "home":
        line([(3, 29), (32, 6), (61, 29)])
        line([(11, 24), (11, 58), (53, 58), (53, 24)])
        box((26, 38, 39, 58))
    elif icon == "person":
        ellipse((21, 5, 43, 27))
        box((12, 32, 52, 59), radius=12)
    elif icon == "plug":
        line([(23, 5), (23, 23)], 4)
        line([(41, 5), (41, 23)], 4)
        box((14, 22, 50, 44), radius=8)
        line([(32, 44), (32, 59)], 4)
    else:
        ellipse((7, 7, 57, 57))
        ellipse((29, 17, 35, 23), fill=0, width=1)
        line([(32, 30), (32, 47)], 4)
