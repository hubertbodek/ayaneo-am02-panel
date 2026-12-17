"""Widok Zmiana na AM02. Lis to Claude, żaba Codex, sowa agy.

Scenę rysuje panel z obrazka AM02-GIF/zmiana.png. Komputer mówi mu tylko, kto co
robi. Wszystko mieści się w jednej ramce typu Z (podział na pola opisuje doba.py):

    noc, dzień za oknem, kto macha (0 nikt, 1-3), biurka (3), kartki (3),
    zegar (5), gotowe (2), ich czas (7), podpisy biurek (3 po 9),
    czas czekania (7), ilu jeszcze czeka (2), dolny napis (17)

Biurka: 0 praca, 1 przerwa, 2 puste, 3 puste z pracą w toku, 4 kubek, 5 sen.
"""
import math

import doba
import sygnal

CAST = ("Claude", "Codex", "agy")
WORKS, IDLE, AWAY, LEFT_ON, REST, SLEEPS = range(6)
PAGES = 6           # najwyższy stos kartek na biurku


def seat(agent):
    """Biurko agenta. Nieznany dostawca siada przy ostatnim."""
    return CAST.index(agent) if agent in CAST else len(CAST) - 1


def lasted(since, now):
    """m:ss albo "1h 12m". Od dziesięciu godzin same godziny."""
    hours = int((now - since).total_seconds()) // 3600
    if hours < 1:
        return sygnal.lasted(since, now)
    minutes = int((now - since).total_seconds()) // 60 % 60
    return f"{hours}h {minutes}m" if hours < 10 else f"{min(hours, 999)}h"


def daylight(now):
    """Czy w środkowej Polsce jest dzień. Dokładność do około kwadransa."""
    half = 6.1 - 2.1 * math.cos((now.timetuple().tm_yday + 10) / 365 * 2 * math.pi)
    noon = 10.7 + now.utcoffset().total_seconds() / 3600
    return abs(now.hour + now.minute / 60 - noon) < half


def desk(live, waits, now):
    """Stan biurka i podpis pod nim."""
    count = len(live) - waits
    if count < 1:
        return (AWAY if waits else IDLE), ""
    if waits:
        # Baza nie mówi, które z tych zadań czeka, więc bez czasu.
        return LEFT_ON, f"{min(count, 99)}x"
    times = f"{min(count, 99)}x " if count > 1 else ""
    since = lasted(min(r.start for r in live), now)
    # Podpis nie może wejść pod sąsiednie biurko. Przy kilku zadaniach zostają
    # same godziny, a od dziesięciu także same minuty.
    if count > 1:
        since = since.split()[0]
    if count > 9 and ":" in since:
        since = since.split(":")[0] + "m"
    return WORKS, times + since


def frames(state, now):
    runs, live, waiting, ready, _ = state
    night = (now.hour >= 22 or now.hour < 7) and not live
    first = waiting[0] if waiting else None
    desks, signs, pages = [], [], []
    for i in range(len(CAST)):
        mine = [r for r in live if seat(r.agent) == i]
        waits = sum(seat(r.agent) == i for r in waiting)
        pose, sign = desk(mine, waits, now)
        if waits and seat(first.agent) != i:
            # Do okna idzie tylko ten, kto czeka najdłużej.
            pose = WORKS if pose == LEFT_ON else IDLE
        desks.append(pose)
        signs.append(sign)
        pages.append(min(PAGES, sum(seat(r.agent) == i for r in ready)))
    bottom = ""
    if night:
        desks = [SLEEPS] * len(CAST)
    elif not (live or waiting or ready):
        desks = [REST] * len(CAST)
        today = sum(r.start.date() == now.date() for r in runs)
        if today:
            bottom = "dzisiaj " + doba.plural(today, "zadanie", "zadania", "zada}")
            if len(bottom) > 17:
                bottom = f"dzisiaj zada}} {today}"
    others = len(waiting) - 1
    return [doba.pack("Z", "".join((
        str(int(night)), str(int(daylight(now))), str(seat(first.agent) + 1 if first else 0),
        *map(str, desks), *map(str, pages), f"{now:%H:%M}",
        f"{min(len(ready), 99) if ready and not first else '':<2}",
        f"{lasted(ready[0].end, now) if ready and not first else '':7}",
        *(f"{sign:9}" for sign in signs),
        f"{lasted(first.start, now) if first else '':7}",
        f"{f'+{min(others, 9)}' if others > 0 else '':2}",
        f"{bottom[:17]:17}")))]


def notice(text, now):
    """Komunikat o kłopocie ma być czytelny z daleka, więc bez scenki."""
    return sygnal.notice(text, now)
