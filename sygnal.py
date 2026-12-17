"""Widok Sygnał na AM02. Cały ekran jest jedną lampką: podejść czy nie.

Wszystko mieści się w jednej ramce typu L (podział na pola opisuje doba.py):

    stan, rozmiar napisu (3), pasek czekania w px (3), napis (16),
    dół z lewej (40), dół z prawej (14)

Stany: 0 praca, 1 pytanie, 2 gotowe, 3 cisza, 4 noc.
"""
import collections

import doba

# Szerokość znaków SourceHanSansCN_Bold1 w tysięcznych firetu.
WIDTHS = dict(zip("ACEGHIKMNOTUWZ: ", (641, 656, 615, 717, 757, 330, 686, 853, 749, 770, 625,
                                       748, 915, 613, 325, 227)), **dict.fromkeys("0123456789", 590))
ROOM = 868          # px na duży napis
LINE = 1.448        # wysokość wiersza fontu w firetach, AWTK liczy rozmiar od niej
LARGEST = 420
FULL = 15 * 60      # po tylu sekundach czekania pasek wypełnia ekran


def size(text):
    """Największy rozmiar, przy którym napis mieści się w wierszu."""
    ems = sum(WIDTHS[c] for c in text) / 1000
    return min(LARGEST, int(ROOM * LINE / ems))


def lasted(since, now):
    seconds = max(0, int((now - since).total_seconds()))
    if seconds < 3600:
        return f"{seconds // 60}:{seconds % 60:02}"
    return f"{seconds // 3600} h {seconds // 60 % 60} min"


def waited(seconds):
    minutes = seconds // 60
    if not minutes:
        return "CZEKA"
    return f"CZEKA {minutes} MIN" if minutes < 100 else f"CZEKA {minutes // 60} H"


def lamp(mode, big, left, right="", bar=0):
    return [doba.pack("L", f"{mode}{size(big):03}{bar:03}{big:16}{left[:40]:40}{right[:14]}")]


def frames(state, now):
    runs, live, waiting, ready, failed = state
    clock = f"{now:%H:%M}"
    busy = f", w toku {len(live)}" if live else ""
    if (now.hour >= 22 or now.hour < 7) and not live:
        return lamp(4, clock, f"{len(ready)} do sprawdzenia" if ready else "Cisza")
    if waiting:
        seconds = max(0, int((now - waiting[0].start).total_seconds()))
        names = collections.Counter(r.agent for r in waiting)
        who = ", ".join(a if n == 1 else f"{n} {a}" for a, n in names.most_common())
        others = len(live) - len(waiting)
        # Skok co 16 px, żeby panel nie rysował całego ekranu co sekundę.
        bar = min(960, seconds * 960 // FULL // 16 * 16)
        return lamp(1, waited(seconds), who + (f", w toku {others}" if others > 0 else ""),
                    clock, bar)
    if ready:
        left = f"w tym {failed} nieudane" if failed else f"Czeka {lasted(ready[0].end, now)}"
        return lamp(2, f"GOTOWE {len(ready)}", left + busy, clock)
    if live:
        first = min(live, key=lambda r: r.start)
        return lamp(0, f"W TOKU {len(live)}", f"{first.agent} {lasted(first.start, now)}", clock)
    today = sum(r.start.date() == now.date() for r in runs)
    return lamp(3, clock, "Nic nie czeka" + (
        ", dzisiaj " + doba.plural(today, "zadanie", "zadania", "zada}") if today else ""))


def notice(text, now):
    return lamp(3, f"{now:%H:%M}", text)
