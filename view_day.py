"""Day view for the AM02. T3 agent work as a chart of the last six hours.

The panel holds the AM02-GIF/clock-views.bin layout and draws everything itself.
The computer only sends ordinary telemetry. The launcher joins five text fields
into a hidden labText, and the layout script reads 79-byte frames from it:

    type (1)  data (77)  type (1)

    S  mode, headline (30), second line (46)
    P  mode, four labels of 17 characters to the right of the "now" line
    A  position of the full hour (2), hour (2), bars 0-72
    B  remaining bars
    L  Signal view, described in view_signal.py
    Z  Shift view, described in view_shift.py

The type repeated at the end detects a read in the middle of a write. Frames
circulate forever, so a lost one returns after four seconds.

The labels on the screen are in Polish. The wire carries ASCII only, so "{" stands
for ó and "}" for ń. The panel font lacks the other Polish letters.
"""
import collections
import contextlib
import datetime
import json
import math
import sqlite3

SLOTS = 95          # bars, 0 = newest
MINUTES = 4         # per bar
STEP = 7            # px per bar
HEIGHTS = (0, 6, 10, 16, 23, 32, 42, 54, 66)
ALPHABET = "".join(chr(c) for c in range(35, 120) if chr(c) not in "%'\\`")[:81]
PAYLOAD = 77
FIRST_PART = PAYLOAD - 4
# Offset in the UART frame and length, in the order labText is assembled.
FIELDS = ((149, 15), (165, 31), (209, 11), (221, 11), (197, 11))
NAMES = {"claudeAgent": "Claude", "codex": "Codex", "antigravity": "agy"}
ACTIVE = ("preparing", "starting", "running", "waiting", "queued")
RECENT = datetime.timedelta(hours=12)

Run = collections.namedtuple("Run", "agent start end")
State = collections.namedtuple("State", "runs live waiting ready failed")


def when(text):
    """Local time from ISO 8601. Python 3.9 does not know the Z suffix."""
    return datetime.datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone()


def read(database, now=None):
    """Agent state from the T3 database, opened read-only."""
    now = now or datetime.datetime.now().astimezone()
    marks = ",".join("?" * len(ACTIVE))
    with contextlib.closing(sqlite3.connect(
            database.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.1)) as db:
        runs = [Run(NAMES.get(p, p), when(start), when(end)) for p, start, end in db.execute("""
            SELECT provider, coalesce(json_extract(payload_json, '$.startedAt'), requested_at),
                   completed_at
            FROM orchestration_v2_projection_runs WHERE completed_at >= ?""",
            (since(now),))]
        # A subagent with its own thread is already counted in the runs table.
        live = [Run(NAMES.get(p, p), when(start), None) for p, start in db.execute(f"""
            SELECT provider, requested_at FROM orchestration_v2_projection_runs
            WHERE completed_at IS NULL AND status IN ({marks})
            UNION ALL
            SELECT provider, coalesce(started_at, updated_at)
            FROM orchestration_v2_projection_subagents
            WHERE child_thread_id IS NULL AND completed_at IS NULL
                AND status IN ('pending','starting','running','waiting')""", ACTIVE)]
        waiting = [Run(NAMES.get(p, p), when(start), None) for p, start in db.execute(f"""
            SELECT r.provider, min(q.created_at)
            FROM orchestration_v2_projection_runtime_requests q
            JOIN orchestration_v2_projection_runs r ON r.thread_id = q.thread_id
            WHERE q.resolved_at IS NULL AND r.completed_at IS NULL AND r.status IN ({marks})
            GROUP BY r.run_id ORDER BY 2""", ACTIVE)]
        ready, failed = [], 0
        for provider, status, end, payload in db.execute("""
                SELECT r.provider, r.status, r.completed_at, t.payload_json
                FROM orchestration_v2_projection_threads t
                JOIN orchestration_v2_projection_runs r ON r.thread_id = t.thread_id
                WHERE t.archived_at IS NULL AND t.deleted_at IS NULL
                    AND r.status IN ('completed','failed') AND r.completed_at >= ?
                    AND r.ordinal = (SELECT max(ordinal) FROM orchestration_v2_projection_runs
                                     WHERE thread_id = t.thread_id)
                ORDER BY r.completed_at""", (utc(now - RECENT),)):
            thread = json.loads(payload)
            end = when(end)
            # The server sets lastVisitedAt on completion. opens.openedAt (ms)
            # records a person opening the thread.
            opened = (thread.get("opens") or {}).get("openedAt") or 0
            if (thread.get("settledAt") or thread.get("snoozedUntil")
                    or (thread.get("lineage") or {}).get("relationshipToParent") == "subagent"
                    or opened / 1000 > end.timestamp()):
                continue
            ready.append(Run(NAMES.get(provider, provider), end, end))
            failed += status == "failed"
    return State(runs, live, waiting, ready, failed)


def utc(moment):
    moment = moment.astimezone(datetime.timezone.utc)
    return moment.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def since(now):
    """From yesterday's midnight. At night the second line sums up the previous day."""
    day = now.date() - datetime.timedelta(days=1)
    return utc(datetime.datetime.combine(day, datetime.time()).astimezone())


def plural(n, one, few, many):
    """Polish has three plural forms: 1, 2-4 (but not 12-14) and the rest."""
    if n == 1:
        return f"{n} {one}"
    return f"{n} {few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many}"


def summary(runs, day, word):
    done = [r for r in runs if r.start.date() == day]
    minutes = round(sum((r.end - r.start).total_seconds() for r in done) / 60)
    work = f"{minutes} min" if minutes < 600 else f"{minutes // 60} h"
    return f"{word} {plural(len(done), 'zadanie', 'zadania', 'zada}')}, {work} pracy"


def group(runs):
    """Two lines about one half of the chart: who and since when."""
    if not runs:
        return "", ""
    names = collections.Counter(r.agent for r in runs)
    who = ", ".join(a if n == 1 else f"{n} {a}" for a, n in names.most_common())
    if len(who) > 17:
        who = f"{len(runs)} w toku"
    return who, f"od {min(r.start for r in runs):%H:%M}"


def slot_of(moment):
    """Bar number in local time, so that full hours fall on a boundary."""
    return int((moment.timestamp() + moment.utcoffset().total_seconds()) // 60 // MINUTES)


def bars(runs, now):
    """One character per bar. Value = 9 * height above the axis + height below it."""
    levels = [[0, 0] for _ in range(SLOTS)]
    for r in runs:
        slot = slot_of(now) - slot_of(r.start)
        if not 0 <= slot < SLOTS:
            continue
        px = max(6, math.sqrt(max(0, (r.end - r.start).total_seconds()) / 60) * 14)
        level = min(range(1, 9), key=lambda i: abs(HEIGHTS[i] - px))
        lane = r.agent != "Claude"
        levels[slot][lane] = max(levels[slot][lane], level)
    return "".join(ALPHABET[9 * up + down] for up, down in levels)


def frames(state, now):
    """Four frames. The order is the priority: labels first, then the chart."""
    runs, live, waiting, ready, failed = state
    night = (now.hour >= 22 or now.hour < 7) and not live
    mode = 0
    head = plural(len(live), "agent", "agenci", "agent{w") + " w toku"
    sub = summary(runs, now.date(), "dzisiaj")
    claude = [r for r in live if r.agent == "Claude"]
    right = [*group(claude), *group([r for r in live if r.agent != "Claude"])]
    if night:
        head = f"Cisza od {max(r.end for r in runs):%H:%M}" if runs else "Cisza"
        day = now.date() - datetime.timedelta(days=now.hour < 7)
        sub = (f"{len(ready)} do sprawdzenia" if ready
               else summary(runs, day, "wczoraj" if now.hour < 7 else "dzisiaj"))
    elif waiting:
        mode, first = 1, waiting[0]
        minutes = int((now - first.start).total_seconds() // 60)
        head = f"{first.agent} czeka" + (f" {minutes} min" if minutes else "")
        sub = f"{len(waiting)} pytania bez odpowiedzi" if len(waiting) > 1 else "na Tw{j ruch"
        others = live[:]
        for w in waiting:
            match = next((r for r in others if r.agent == w.agent), None)
            if match:
                others.remove(match)
        right = [f"{first.agent} czeka"[:17], f"od {first.start:%H:%M}", *rest(others)]
    elif ready:
        mode = 2
        head = f"{len(ready)} do sprawdzenia"
        sub = (f"w tym {plural(failed, 'nieudane', 'nieudane', 'nieudanych')}" if failed
               else sub)
        right = [plural(len(ready), "gotowe", "gotowe", "gotowych"),
                 f"od {ready[0].end:%H:%M}", *rest(live)]
    elif not live:
        head = "Nic nie czeka"
    chart = bars(runs, now)
    return [
        pack("S", f"{mode + 4 * night}{head[:30]:30}{sub[:46]:46}"),
        pack("P", str(mode) + "".join(f"{t[:17]:17}" for t in right)),
        pack("A", f"{now.minute // MINUTES + 1:02}{now.hour:02}{chart[:FIRST_PART]}"),
        pack("B", chart[FIRST_PART:]),
    ]


def rest(live):
    return (f"{len(live)} w toku", group(live)[1]) if live else ("", "")


def notice(text, now):
    """No data from T3. The chart stays, because it shows what already happened."""
    return [pack("S", f"0{text:30}{'':46}"), pack("P", "0" + " " * 68)]


def pack(kind, payload):
    return kind + payload.ljust(PAYLOAD) + kind


def fields(frame):
    """Splits a frame into telemetry fields: (offset, bytes)."""
    raw, start = frame.encode("ascii"), 0
    for offset, size in FIELDS:
        yield offset, raw[start:start + size]
        start += size


class Feed:
    """Picks the frame for each second. A state change restarts the cycle."""

    def __init__(self):
        self.frames, self.index = [], 0

    def update(self, frames):
        if frames[:2] != self.frames[:2]:
            self.index = 0
        self.frames = frames

    def next(self):
        frame = self.frames[self.index % len(self.frames)]
        self.index += 1
        return frame
