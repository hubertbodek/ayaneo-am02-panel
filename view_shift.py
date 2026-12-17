"""Shift view for the AM02. The fox is Claude, the frog is Codex, the owl is agy.

The panel draws the scene from AM02-GIF/shift.png. The computer only tells it who
is doing what. Everything fits in a single Z frame (view_day.py describes the split
into fields):

    night, daylight outside, who waves (0 nobody, 1-3), desks (3), pages (3),
    clock (5), ready (2), their age (7), desk captions (3 of 9),
    waiting time (7), how many more wait (2), bottom caption (17)

Desks: 0 working, 1 idle, 2 empty, 3 empty with work running, 4 mug, 5 asleep.
"""
import math

import view_day
import view_signal

CAST = ("Claude", "Codex", "agy")
WORKS, IDLE, AWAY, LEFT_ON, REST, SLEEPS = range(6)
PAGES = 6           # tallest stack of pages on a desk


def seat(agent):
    """The agent's desk. An unknown provider sits at the last one."""
    return CAST.index(agent) if agent in CAST else len(CAST) - 1


def lasted(since, now):
    """m:ss or "1h 12m". Hours only from ten hours up."""
    hours = int((now - since).total_seconds()) // 3600
    if hours < 1:
        return view_signal.lasted(since, now)
    minutes = int((now - since).total_seconds()) // 60 % 60
    return f"{hours}h {minutes}m" if hours < 10 else f"{min(hours, 999)}h"


def daylight(now):
    """Whether it is day in central Poland, accurate to about a quarter of an hour."""
    half = 6.1 - 2.1 * math.cos((now.timetuple().tm_yday + 10) / 365 * 2 * math.pi)
    noon = 10.7 + now.utcoffset().total_seconds() / 3600
    return abs(now.hour + now.minute / 60 - noon) < half


def desk(live, waits, now):
    """Desk state and the caption below it."""
    count = len(live) - waits
    if count < 1:
        return (AWAY if waits else IDLE), ""
    if waits:
        # The database does not say which of these tasks waits, so no time here.
        return LEFT_ON, f"{min(count, 99)}x"
    times = f"{min(count, 99)}x " if count > 1 else ""
    since = lasted(min(r.start for r in live), now)
    # The caption must not run under the next desk. With several tasks only the
    # hours remain, and from ten tasks up only the minutes too.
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
            # Only the one who has waited longest walks up to the window.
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
            bottom = "dzisiaj " + view_day.plural(today, "zadanie", "zadania", "zada}")
            if len(bottom) > 17:
                bottom = f"dzisiaj zada}} {today}"
    others = len(waiting) - 1
    return [view_day.pack("Z", "".join((
        str(int(night)), str(int(daylight(now))), str(seat(first.agent) + 1 if first else 0),
        *map(str, desks), *map(str, pages), f"{now:%H:%M}",
        f"{min(len(ready), 99) if ready and not first else '':<2}",
        f"{lasted(ready[0].end, now) if ready and not first else '':7}",
        *(f"{sign:9}" for sign in signs),
        f"{lasted(first.start, now) if first else '':7}",
        f"{f'+{min(others, 9)}' if others > 0 else '':2}",
        f"{bottom[:17]:17}")))]


def notice(text, now):
    """A notice about trouble must be readable from afar, so no scene here."""
    return view_signal.notice(text, now)
