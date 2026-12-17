"""Offline tests of the Day view: database reads and frames."""
import datetime
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import am02
import view_day

NOW = datetime.datetime(2026, 12, 17, 18, 42).astimezone()
SCHEMA = """
CREATE TABLE orchestration_v2_projection_runs(run_id, thread_id, ordinal, provider, status,
    requested_at, completed_at, payload_json);
CREATE TABLE orchestration_v2_projection_threads(thread_id, archived_at, deleted_at, payload_json);
CREATE TABLE orchestration_v2_projection_subagents(thread_id, provider, child_thread_id, status,
    started_at, completed_at, updated_at);
CREATE TABLE orchestration_v2_projection_runtime_requests(thread_id, created_at, resolved_at);
"""


def ago(minutes):
    return NOW - datetime.timedelta(minutes=minutes)


def run(agent="Claude", start=0, minutes=1):
    return view_day.Run(agent, ago(start), ago(start - minutes))


def live(agent="Claude", start=0):
    return view_day.Run(agent, ago(start), None)


def state(**values):
    return view_day.State([], [], [], [], 0)._replace(**values)


def lab_text(frame):
    """How the ARM launcher builds labText: %s, 4 spaces, %s, 4 spaces, %s%s, 4 spaces, %s."""
    raw = am02.telemetry(NOW, dict(used=1, total=2), fields=view_day.fields(frame))
    a, b, c, d, e = (raw[o:raw.index(0, o)].decode("ascii")
                     for o in (149, 165, 209, 221, 197))
    return f"{a}    {b}    {c}{d}    {e}"


def parse(frame):
    """The same as the fscript script in the layout."""
    s = lab_text(frame)
    assert len(s) == 91 and s[0] == s[90]
    return s[0], s[1:15] + s[19:50] + s[54:76] + s[80:90]


class Frames(unittest.TestCase):
    def show(self, now=NOW, **values):
        result = {}
        for frame in view_day.frames(state(**values), now):
            kind, payload = parse(frame)
            self.assertEqual(frame, kind + payload + kind)
            result[kind] = payload
        s, p = result["S"], result["P"]
        self.assertEqual(int(s[0]) % 4, int(p[0]))
        return dict(mode=int(s[0]), head=s[1:31].strip(), sub=s[31:].strip(),
                    right=[p[1 + i * 17:18 + i * 17].strip() for i in range(4)],
                    tick=int(result["A"][:2]), hour=int(result["A"][2:4]),
                    bars=result["A"][4:] + result["B"][:22])

    def test_working(self):
        v = self.show(live=[live(start=24), live("Codex", 12), live(start=6), live("agy", 2)],
                      runs=[run(start=60, minutes=10)])
        self.assertEqual(v["head"], "4 agents running")
        self.assertEqual(v["sub"], "1 task today, 10 min of work")
        self.assertEqual(v["right"], ["2 Claude", "since 18:18", "Codex, agy", "since 18:30"])
        self.assertEqual(self.show(live=[live()])["head"], "1 agent running")

    def test_waiting_beats_ready(self):
        v = self.show(live=[live(start=24), live("Codex", 12)], waiting=[live(start=4)],
                      ready=[run(start=9)])
        self.assertEqual((v["mode"], v["head"]), (1, "Claude waiting 4 min"))
        self.assertEqual(v["right"], ["Claude waiting", "since 18:38", "1 running", "since 18:30"])

    def test_ready(self):
        v = self.show(ready=[run(start=12, minutes=0)] * 3, failed=1)
        self.assertEqual((v["mode"], v["head"], v["sub"]),
                         (2, "3 to review", "including 1 failed"))
        self.assertEqual(v["right"], ["3 ready", "since 18:30", "", ""])

    def test_quiet_and_night(self):
        self.assertEqual(self.show()["head"], "Nothing waiting")
        night = NOW.replace(hour=2, minute=14)
        yesterday = [view_day.Run("Codex", night - datetime.timedelta(hours=5),
                              night - datetime.timedelta(hours=4))]
        v = self.show(now=night, runs=yesterday)
        self.assertEqual((v["mode"], v["head"], v["sub"]),
                         (4, "Quiet since 22:14", "1 task yesterday, 60 min of work"))
        self.assertEqual(self.show(now=night, live=[live()])["mode"], 0)

    def test_bars(self):
        v = self.show(runs=[run(start=0, minutes=0), run("Codex", 42, 4), run(start=42, minutes=99),
                            run(start=view_day.SLOTS * 4)])
        levels = [divmod(view_day.ALPHABET.index(c), 9) for c in v["bars"]]
        self.assertEqual(len(levels), view_day.SLOTS)
        # 18:42 is bar 10 of its hour, 18:00 is bar 0.
        self.assertEqual({i: x for i, x in enumerate(levels) if x != (0, 0)},
                         {0: (1, 0), 10: (8, 5)})
        self.assertEqual((v["tick"], v["hour"]), (11, 18))

    def test_wire_is_plain_ascii(self):
        self.assertEqual((len(view_day.ALPHABET), len(set(view_day.ALPHABET))), (81, 81))
        self.assertFalse(set(view_day.ALPHABET) & set(" \"'%\\`"))
        self.assertRaises(UnicodeEncodeError, list, view_day.fields(view_day.pack("S", "é")))
        for frame in view_day.frames(state(live=[live("x" * 40)] * 12), NOW):
            self.assertEqual(len(frame), 79)
        for frame in view_day.notice("T3 not responding", NOW):
            parse(frame)

    def test_telemetry_keeps_metrics_and_selects_second_clock(self):
        m = dict(cpu=34, used=13, total=31)
        plain = am02.telemetry(NOW, m)
        raw = am02.telemetry(NOW, m, fields=view_day.fields(view_day.pack("S", "0")))
        self.assertEqual((len(raw), raw[131], raw[:4]), (253, 1, am02.crc(raw)))
        self.assertEqual(raw[4:131], plain[4:131])
        self.assertFalse(any(raw[133:149]) or any(raw[232:]))

    def test_feed_restarts_on_change(self):
        feed = view_day.Feed()
        feed.update(["S1", "P1", "A1", "B1"])
        self.assertEqual([feed.next() for _ in range(3)], ["S1", "P1", "A1"])
        feed.update(["S1", "P1", "A2", "B2"])
        self.assertEqual(feed.next(), "B2")
        feed.update(["S2", "P1", "A2", "B2"])
        self.assertEqual(feed.next(), "S2")


class Database(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "statev2.sqlite"
        self.db = sqlite3.connect(self.path, isolation_level=None)
        self.addCleanup(self.db.close)
        self.db.executescript(SCHEMA)

    def thread(self, name, status, start, end=None, provider="claudeAgent", ordinal=1, **payload):
        z = view_day.utc
        self.db.execute("INSERT INTO orchestration_v2_projection_runs VALUES (?,?,?,?,?,?,?,?)",
                        (f"{name}{ordinal}", name, ordinal, provider, status, z(ago(start)),
                         None if end is None else z(ago(end)), "{}"))
        if ordinal == 1:
            self.db.execute("INSERT INTO orchestration_v2_projection_threads VALUES (?,?,?,?)",
                            (name, None, None, json.dumps(payload)))

    def test_read(self):
        ms = lambda minutes: int(ago(minutes).timestamp() * 1000)
        self.thread("new", "completed", 20, 10, opens={"openedAt": ms(20)})
        self.thread("failed", "failed", 20, 9)
        self.thread("seen", "completed", 20, 10, opens={"openedAt": ms(5)})
        self.thread("settled", "completed", 20, 10, settledAt="x")
        self.thread("subagent", "completed", 20, 10, lineage={"relationshipToParent": "subagent"})
        self.thread("old", "completed", 800, 790)
        self.thread("resumed", "completed", 20, 10, provider="codex")
        self.thread("resumed", "running", 5, provider="codex", ordinal=2)
        self.thread("asking", "running", 6)
        self.thread("ancient", "completed", 3000, 2990)
        for name, resolved in (("asking", None), ("asking", "x"), ("seen", None)):
            self.db.execute("INSERT INTO orchestration_v2_projection_runtime_requests VALUES (?,?,?)",
                            (name, view_day.utc(ago(4)), resolved))
        self.db.executemany("INSERT INTO orchestration_v2_projection_subagents VALUES (?,?,?,?,?,?,?)", [
            ("asking", "antigravity", None, "running", view_day.utc(ago(3)), None, view_day.utc(ago(1))),
            ("asking", "codex", "child", "running", view_day.utc(ago(3)), None, view_day.utc(ago(1)))])
        s = view_day.read(self.path, NOW)
        self.assertEqual(len(s.runs), 7)
        self.assertEqual(sorted(r.agent for r in s.live), ["Claude", "Codex", "agy"])
        self.assertEqual([(r.agent, r.start) for r in s.waiting], [("Claude", ago(4))])
        self.assertEqual(([r.end for r in s.ready], s.failed), ([ago(10), ago(9)], 1))

    def test_missing_table_is_an_sqlite_error(self):
        self.db.execute("DROP TABLE orchestration_v2_projection_threads")
        self.assertRaises(sqlite3.Error, view_day.read, self.path, NOW)


if __name__ == "__main__":
    unittest.main()
