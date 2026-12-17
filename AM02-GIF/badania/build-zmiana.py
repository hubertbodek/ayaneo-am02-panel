"""Rysuje AM02-GIF/zmiana.png, arkusz kafelków widoku Zmiana. Nie otwiera portu.

Scena ma 240 x 100 dużych pikseli po 4 px ekranu. Każdy kafelek jest gotowym,
nieprzezroczystym wycinkiem sceny, więc panel tylko kopiuje prostokąty. Litery
mają własną siatkę 3 lub 6 px. Współrzędne z arkusza trafiają do układu przez
build-widoki.py.

Kształty liter pochodzą z fontu Jersey 10. Copyright 2023 The Soft Type Project
Authors (https://github.com/scfried/soft-type-jersey), SIL Open Font License 1.1,
pełny tekst w OFL-Jersey.txt.
"""

import struct
import sys
import zlib
from pathlib import Path

PIXEL = 4
WIDTH = 960
DESKS = (66, 112, 158)
TILE = (-5, 22, 46, 46)     # wycinek biurka względem jego lewej krawędzi
STAND = (33, 63, 23, 34)    # postać, która podeszła do okna i macha
WINDOW = (6, 10, 44, 38)
LEDS = (211, 53, 2, 23)
PHASES = 9                  # tyle klatek ma miganie diod

CREAM, INK, RUST, GOLD = "#f4e9cf", "#2a1a10", "#b43a12", "#ffd98a"
WALL, LIT, FLOOR, DARK = "#1d4048", "#285660", "#122a31", "#0c171b"
TOP, DESK = "#a8683f", "#7d4b2f"
GREEN = "#76d275"

HEADS = {
    "fox": """b..............b bb............bb blb..........blb bllbbbbbbbbbbllb
              bbbbbbbbbbbbbbbb bbbbbbbbbbbbbbbb bbbeebbbbbbeebbb bbbeebbbbbbeebbb
              llbbbbbbbbbbbbll lllllbbnnbblllll .lllllbnnblllll. ...llllllllll...""",
    "frog": """..bbbb....bbbb.. .bllllb..bllllb. .bleelb..bleelb. .bleelbbbbleelb.
               bbbbbbbbbbbbbbbb bbbbbbbbbbbbbbbb bbbbbbbbbbbbbbbb bnbbbbbbbbbbbbnb
               bbnnnnnnnnnnnnbb llllllllllllllll .llllllllllllll. ...llllllllll...""",
    "owl": """bb............bb bbbb........bbbb bbbbbbbbbbbbbbbb bbllllbbbbllllbb
              bllllllbbllllllb blleellbblleellb blleellnnlleellb bllllllnnllllllb
              bbllllbnnbllllbb bbbbbbbbbbbbbbbb .bbbbbbbbbbbbbb. ...bbbbbbbbbb...""",
}
COATS = {
    "fox": {"b": "#e2702d", "l": "#f7e3c3", "e": "#1b1512", "n": "#1b1512"},
    "frog": {"b": "#5fa844", "l": "#d9ebb0", "e": "#16210f", "n": "#2c5a20"},
    "owl": {"b": "#8d6fae", "l": "#eadff2", "e": "#1c1426", "n": "#f0b53c"},
}
CAST = tuple(HEADS)
MOON = "..###... ....##.. .....##. .....##. .....##. #...###. ######.. ..###...".split()

# Szerokość i 14 wierszy bitów. "}" to ń, jak w pozostałych widokach.
GLYPHS = {
    "0": (7, "0 0 3c 7e 66 66 66 66 66 66 7e 3c 0 0"),
    "1": (4, "0 0 e e 6 6 6 6 6 6 6 6 0 0"),
    "2": (8, "0 0 7c fe c6 e 1c 38 70 e0 fe fe 0 0"),
    "3": (8, "0 0 7c fe c6 6 3c 3c 6 c6 fe 7c 0 0"),
    "4": (7, "0 0 6 e 1e 36 66 66 7e 7e 6 6 0 0"),
    "5": (7, "0 0 7e 7e 60 60 7c 3e 6 66 7e 3c 0 0"),
    "6": (8, "0 0 7c fe c6 c0 fc fe c6 c6 fe 7c 0 0"),
    "7": (7, "0 0 7e 7e 6 6 e 1c 1c 18 18 18 0 0"),
    "8": (8, "0 0 7c fe c6 c6 7c fe c6 c6 fe 7c 0 0"),
    "9": (8, "0 0 7c fe c6 c6 fe 7e 6 c6 fe 7c 0 0"),
    ":": (3, "0 0 0 0 6 6 0 0 0 0 6 6 0 0"),
    "h": (8, "0 0 c0 c0 dc fe c6 c6 c6 c6 c6 c6 0 0"),
    "m": (11, "0 0 0 0 6cc 7fe 666 666 666 666 666 666 0 0"),
    "+": (7, "0 0 0 0 18 18 7e 7e 18 18 0 0 0 0"),
    "x": (8, "0 0 0 0 c6 ee 7c 38 7c ee c6 c6 0 0"),
    "C": (8, "0 0 7c fe e6 c0 c0 c0 c0 e6 fe 7c 0 0"),
    "a": (8, "0 0 0 0 7c fe 6 7e fe c6 fe 76 0 0"),
    "c": (8, "0 0 0 0 7c fe c6 c0 c0 c6 fe 7c 0 0"),
    "d": (8, "0 0 6 6 7e fe c6 c6 c6 c6 fe 76 0 0"),
    "e": (8, "0 0 0 0 7c fe c6 fe fe c0 fe 7c 0 0"),
    "g": (8, "0 0 0 0 7e fe c6 c6 c6 fe 76 6 fe 7c"),
    "i": (3, "0 0 6 6 0 6 6 6 6 6 6 6 0 0"),
    "j": (4, "0 0 6 6 0 6 6 6 6 6 6 6 e c"),
    "k": (7, "0 0 60 60 66 66 6c 78 6c 66 66 66 0 0"),
    "l": (3, "0 0 6 6 6 6 6 6 6 6 6 6 0 0"),
    "n": (8, "0 0 0 0 dc fe c6 c6 c6 c6 c6 c6 0 0"),
    "o": (8, "0 0 0 0 7c fe c6 c6 c6 c6 fe 7c 0 0"),
    "s": (7, "0 0 0 0 3c 7e 60 7c 3e 6 7e 3c 0 0"),
    "t": (6, "0 0 8 18 18 3e 3e 18 18 18 1e e 0 0"),
    "u": (8, "0 0 0 0 c6 c6 c6 c6 c6 c6 fe 76 0 0"),
    "w": (11, "0 0 0 0 666 666 666 666 666 76e 3fc 198 0 0"),
    "y": (7, "0 0 0 0 66 66 66 66 76 3e 1c 38 70 60"),
    "z": (8, "0 0 0 0 fe fe e 1c 38 70 fe fe 0 0"),
    "}": (8, "8 18 30 0 dc fe c6 c6 c6 c6 c6 c6 0 0"),
}
SPACE = 4
LARGE = "0123456789:hm"     # tylko te znaki są też w dużym rozmiarze
# Nazwa kroju: piksel litery, kolor, tło.
INKS = {
    "podloga": (3, CREAM, FLOOR),
    "zloty": (3, GOLD, FLOOR),
    "sciana": (3, CREAM, WALL),
    "dymek": (3, INK, CREAM),
    "duzy": (6, CREAM, WALL),
    "czeka": (6, RUST, CREAM),
}


class Canvas:
    def __init__(self, width, height):
        self.rows = [[DARK] * width for _ in range(height)]

    def rect(self, color, x, y, w, h):
        for row in self.rows[max(0, y):y + h]:
            for i in range(max(0, x), min(len(row), x + w)):
                row[i] = color

    def cut(self, x, y, w, h):
        return [row[x:x + w] for row in self.rows[y:y + h]]


def critter(c, kind, x, y, body=0, shut=False):
    coat, head = COATS[kind], HEADS[kind].split()
    if body:
        c.rect(coat["b"], x + 2, y + 11, 12, body)
        c.rect(coat["l"], x + 5, y + 12, 6, body - 1)
    for j, line in enumerate(head):
        for i, q in enumerate(line):
            if q == "e" and shut and head[j + 1][i] == "e":
                q = "b" if kind == "fox" else "l"
            if q != ".":
                c.rect(coat[q], x + i, y + j, 1, 1)


def room():
    """Pusta ściana, podłoga, okno nocą, szafa i trzy zgaszone biurka."""
    c = Canvas(240, 100)
    c.rect(WALL, 0, 0, 240, 84)
    c.rect(FLOOR, 0, 84, 240, 16)
    window(c, False)
    c.rect(DARK, 205, 80, 30, 4)
    c.rect("#3a4a50", 206, 34, 28, 48)
    c.rect(DARK, 209, 38, 22, 10)
    for i in range(4):
        c.rect(DARK, 209, 52 + i * 7, 22, 4)
        c.rect("#4d6168", 215, 53 + i * 7, 14, 2)
    for x in DESKS:
        desk(c, x)
    return c


def window(c, day):
    c.rect("#d9c9a3", 6, 10, 44, 38)
    c.rect("#86b7cf" if day else "#22406e", 8, 12, 40, 34)
    if day:
        c.rect("#ffe08a", 35, 15, 6, 8)
        c.rect("#ffe08a", 34, 16, 8, 6)
        for x, y, w in ((11, 19, 11), (13, 17, 6), (32, 26, 12), (36, 24, 5)):
            c.rect("#dcebf0", x, y, w, 2)
    else:
        for j, line in enumerate(MOON):
            for i, q in enumerate(line):
                if q == "#":
                    c.rect("#f3e6b8", 34 + i, 15 + j, 1, 1)
    c.rect("#d9c9a3", 27, 12, 2, 34)
    for x, y, w in ((8, 36, 9), (17, 32, 7), (24, 41, 3), (30, 34, 8), (38, 30, 10)):
        c.rect("#3f5f70" if day else "#101c30", x, y, w, 46 - y)
    for x, y in ((11, 39), (20, 35), (33, 38), (42, 34), (44, 40)):
        c.rect("#2f4a5a" if day else "#f0c766", x, y, 2, 2)


def desk(c, x, kind=None, lit=False, quiet=False, asleep=False, bob=0, shut=False):
    """Biurko z lampą. Bez kind nikt przy nim nie siedzi."""
    if lit:
        for y in range(30, 68):
            half = 5 + (y - 30 >> 1)
            c.rect(LIT, x + 18 - half, y, half * 2, 1)
    c.rect(DARK, x + 12, 26, 12, 2)
    c.rect(GOLD if lit else DARK, x + 13, 28, 10, 2)
    c.rect(DARK, x + 17, 22, 2, 4)
    if kind:
        y = 57 if asleep else 54 if quiet else 50 + bob if lit else 52
        critter(c, kind, x + 10, y, 12 if lit else 8, shut or asleep)
    c.rect(TOP, x, 67, 36, 3)
    c.rect(DESK, x + 2, 70, 3, 14)
    c.rect(DESK, x + 31, 70, 3, 14)
    c.rect(DESK, x + 5, 70, 26, 4)
    if quiet:
        c.rect(CREAM, x + 28, 63, 4, 4)
        c.rect(CREAM, x + 32, 64, 1, 2)
    elif not asleep:
        c.rect(DARK, x + 10, 60, 16, 7)
        c.rect("#e9f2d0" if lit else "#24393f", x + 17, 63, 2, 1)
        if lit and kind:
            c.rect(COATS[kind]["b"], x + 7, 64 + bob, 4, 3)
            c.rect(COATS[kind]["b"], x + 25, 65 - bob, 4, 3)


# Kolejność kafelków jednej postaci. Skrypt układu liczy numer kafelka z niej.
POSES = (
    {"lit": True}, {"lit": True, "bob": 1},
    {"lit": True, "shut": True}, {"lit": True, "bob": 1, "shut": True},
    {}, {"shut": True},
    {"quiet": True}, {"quiet": True, "shut": True},
    {"asleep": True},
)
EMPTY = ({}, {"lit": True})         # puste biurko, zgaszone i zapalone
# Podskok, ręka w górze, zamknięte oczy.
WAVES = ((2, 1, 0), (1, 1, 0), (1, 0, 0), (0, 0, 0), (0, 1, 0), (0, 0, 1), (0, 1, 1))


def desks():
    """Wycinki biurek: POSES dla każdej postaci, na końcu dwa puste."""
    for kind, pose in [(k, p) for k in CAST for p in POSES] + [(None, p) for p in EMPTY]:
        c = room()
        c.rect(WALL, 60, 0, 144, 84)
        desk(c, DESKS[0], kind, **pose)
        yield c.cut(DESKS[0] + TILE[0], *TILE[1:])


def waves():
    for kind in CAST:
        for hop, up, shut in WAVES:
            c, x, y, coat = room(), 34, 66 - hop, COATS[kind]["b"]
            c.rect(DARK, x + 1, 94, 14, 2)
            critter(c, kind, x, y, 15, shut)
            foot = "#f0b53c" if kind == "owl" else coat
            c.rect(foot, x + 3, y + 26, 4, 3)
            c.rect(foot, x + 9, y + 26, 4, 3)
            c.rect(coat, x + 14, y + (8 if up else 12), 3, 6)
            c.rect(coat, x + 16, y + (4 if up else 10), 3, 5)
            yield c.cut(*STAND)


def leds():
    for phase in range(PHASES):
        c = room()
        for i in range(4):
            on = (phase + i * 3) % PHASES < 5
            c.rect(GREEN if on else "#2f5a3a", 211, 53 + i * 7, 2, 2)
        yield c.cut(*LEDS)


def big(rows, times=PIXEL):
    return [[q for q in row for _ in range(times)] for row in rows for _ in range(times)]


def line(name):
    """Pasek liter jednego kroju. Duże litery nie mają znaków pod linią."""
    pixel, ink, paper = INKS[name]
    rows = [[] for _ in range(14)]
    for char, (width, bits) in GLYPHS.items():
        if pixel == 6 and char not in LARGE:
            continue
        for row, value in zip(rows, bits.split()):
            row += [ink if int(value, 16) >> width - 1 - i & 1 else paper for i in range(width)]
    return big(rows[2:12] if pixel == 6 else rows, pixel)


def sheet():
    """Piksele arkusza i położenie każdego kafelka."""
    day = room()
    window(day, True)
    tiles = [("pokoj", big(room().rows)), ("dzien", big(day.cut(*WINDOW)))]
    tiles += [(f"b{i}", big(t)) for i, t in enumerate(desks())]
    tiles += [(f"m{i}", big(t)) for i, t in enumerate(waves())]
    tiles += [(f"d{i}", big(t)) for i, t in enumerate(leds())]
    tiles += [(name, line(name)) for name in INKS]
    spots, rows, shelf, x = {}, [], 0, 0
    for name, tile in sorted(tiles, key=lambda t: -len(t[1])):
        width = len(tile[0])
        if x + width > WIDTH or name in INKS or not rows:
            shelf, x = len(rows), 0
            rows += [[DARK] * WIDTH for _ in tile]
        for row, part in zip(rows[shelf:], tile):
            row[x:x + width] = part
        spots[name] = (x, shelf)
        x += width
    return rows, spots


def png(rows):
    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))
    colors = {c: bytes.fromhex(c[1:]) + b"\xff" for row in rows for c in row}
    raw = b"".join(b"\0" + b"".join(colors[c] for c in row) for row in rows)
    head = struct.pack(">IIBBBBB", len(rows[0]), len(rows), 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    default = Path(__file__).resolve().parents[1] / "zmiana.png"
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else default
    pixels, _ = sheet()
    target.write_bytes(png(pixels))
    print(target, f"{len(pixels[0])} x {len(pixels)}", target.stat().st_size, "B")
