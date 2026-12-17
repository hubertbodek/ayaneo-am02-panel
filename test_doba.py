"""Testy offline widoku Doba: odczyt bazy, ramki i zgodność z układem."""
import datetime
import json
from pathlib import Path
import runpy
import sqlite3
import tempfile
import unittest

import am02
import doba

HERE = Path(__file__).resolve().parent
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
    return doba.Run(agent, ago(start), ago(start - minutes))


def live(agent="Claude", start=0):
    return doba.Run(agent, ago(start), None)


def state(**values):
    return doba.State([], [], [], [], 0)._replace(**values)


def lab_text(frame):
    """Składanie labText przez launcher ARM: %s, 4 spacje, %s, 4 spacje, %s%s, 4 spacje, %s."""
    raw = am02.telemetry(NOW, dict(used=1, total=2), fields=doba.fields(frame))
    a, b, c, d, e = (raw[o:raw.index(0, o)].decode("ascii")
                     for o in (149, 165, 209, 221, 197))
    return f"{a}    {b}    {c}{d}    {e}"


def parse(frame):
    """To samo, co skrypt fscript w układzie."""
    s = lab_text(frame)
    assert len(s) == 91 and s[0] == s[90]
    return s[0], s[1:15] + s[19:50] + s[54:76] + s[80:90]


class Frames(unittest.TestCase):
    def show(self, now=NOW, **values):
        result = {}
        for frame in doba.frames(state(**values), now):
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
        self.assertEqual(v["head"], "4 agenci w toku")
        self.assertEqual(v["sub"], "dzisiaj 1 zadanie, 10 min pracy")
        self.assertEqual(v["right"], ["2 Claude", "od 18:18", "Codex, agy", "od 18:30"])
        self.assertEqual(self.show(live=[live()] * 5)["head"], "5 agent{w w toku")

    def test_waiting_beats_ready(self):
        v = self.show(live=[live(start=24), live("Codex", 12)], waiting=[live(start=4)],
                      ready=[run(start=9)])
        self.assertEqual((v["mode"], v["head"]), (1, "Claude czeka 4 min"))
        self.assertEqual(v["right"], ["Claude czeka", "od 18:38", "1 w toku", "od 18:30"])

    def test_ready(self):
        v = self.show(ready=[run(start=12, minutes=0)] * 3, failed=1)
        self.assertEqual((v["mode"], v["head"], v["sub"]),
                         (2, "3 do sprawdzenia", "w tym 1 nieudane"))
        self.assertEqual(v["right"], ["3 gotowe", "od 18:30", "", ""])

    def test_quiet_and_night(self):
        self.assertEqual(self.show()["head"], "Nic nie czeka")
        night = NOW.replace(hour=2, minute=14)
        yesterday = [doba.Run("Codex", night - datetime.timedelta(hours=5),
                              night - datetime.timedelta(hours=4))]
        v = self.show(now=night, runs=yesterday)
        self.assertEqual((v["mode"], v["head"], v["sub"]),
                         (4, "Cisza od 22:14", "wczoraj 1 zadanie, 60 min pracy"))
        self.assertEqual(self.show(now=night, live=[live()])["mode"], 0)

    def test_bars(self):
        v = self.show(runs=[run(start=0, minutes=0), run("Codex", 42, 4), run(start=42, minutes=99),
                            run(start=doba.SLOTS * 4)])
        levels = [divmod(doba.ALPHABET.index(c), 9) for c in v["bars"]]
        self.assertEqual(len(levels), doba.SLOTS)
        # 18:42 to słupek 10 w swojej godzinie, 18:00 słupek 0.
        self.assertEqual({i: x for i, x in enumerate(levels) if x != (0, 0)},
                         {0: (1, 0), 10: (8, 5)})
        self.assertEqual((v["tick"], v["hour"]), (11, 18))

    def test_wire_is_plain_ascii(self):
        self.assertEqual((len(doba.ALPHABET), len(set(doba.ALPHABET))), (81, 81))
        self.assertFalse(set(doba.ALPHABET) & set(" \"'%\\`"))
        self.assertRaises(UnicodeEncodeError, list, doba.fields(doba.pack("S", "ą")))
        for frame in doba.frames(state(live=[live("x" * 40)] * 12), NOW):
            self.assertEqual(len(frame), 79)
        for frame in doba.notice("T3 nie odpowiada", NOW):
            parse(frame)

    def test_telemetry_keeps_metrics_and_selects_second_clock(self):
        m = dict(cpu=34, used=13, total=31)
        plain = am02.telemetry(NOW, m)
        raw = am02.telemetry(NOW, m, fields=doba.fields(doba.pack("S", "0")))
        self.assertEqual((len(raw), raw[131], raw[:4]), (253, 1, am02.crc(raw)))
        self.assertEqual(raw[4:131], plain[4:131])
        self.assertFalse(any(raw[133:149]) or any(raw[232:]))

    def test_feed_restarts_on_change(self):
        feed = doba.Feed()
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
        z = doba.utc
        self.db.execute("INSERT INTO orchestration_v2_projection_runs VALUES (?,?,?,?,?,?,?,?)",
                        (f"{name}{ordinal}", name, ordinal, provider, status, z(ago(start)),
                         None if end is None else z(ago(end)), "{}"))
        if ordinal == 1:
            self.db.execute("INSERT INTO orchestration_v2_projection_threads VALUES (?,?,?,?)",
                            (name, None, None, json.dumps(payload)))

    def test_read(self):
        ms = lambda minutes: int(ago(minutes).timestamp() * 1000)
        self.thread("nowy", "completed", 20, 10, opens={"openedAt": ms(20)})
        self.thread("padl", "failed", 20, 9)
        self.thread("widziany", "completed", 20, 10, opens={"openedAt": ms(5)})
        self.thread("zamkniety", "completed", 20, 10, settledAt="x")
        self.thread("podagent", "completed", 20, 10, lineage={"relationshipToParent": "subagent"})
        self.thread("stary", "completed", 800, 790)
        self.thread("wraca", "completed", 20, 10, provider="codex")
        self.thread("wraca", "running", 5, provider="codex", ordinal=2)
        self.thread("pyta", "running", 6)
        self.thread("martwy", "completed", 3000, 2990)
        for name, resolved in (("pyta", None), ("pyta", "x"), ("widziany", None)):
            self.db.execute("INSERT INTO orchestration_v2_projection_runtime_requests VALUES (?,?,?)",
                            (name, doba.utc(ago(4)), resolved))
        self.db.executemany("INSERT INTO orchestration_v2_projection_subagents VALUES (?,?,?,?,?,?,?)", [
            ("pyta", "antigravity", None, "running", doba.utc(ago(3)), None, doba.utc(ago(1))),
            ("pyta", "codex", "dziecko", "running", doba.utc(ago(3)), None, doba.utc(ago(1)))])
        s = doba.read(self.path, NOW)
        self.assertEqual(len(s.runs), 7)
        self.assertEqual(sorted(r.agent for r in s.live), ["Claude", "Codex", "agy"])
        self.assertEqual([(r.agent, r.start) for r in s.waiting], [("Claude", ago(4))])
        self.assertEqual(([r.end for r in s.ready], s.failed), ([ago(10), ago(9)], 1))

    def test_missing_table_is_an_sqlite_error(self):
        self.db.execute("DROP TABLE orchestration_v2_projection_threads")
        self.assertRaises(sqlite3.Error, doba.read, self.path, NOW)


class Layout(unittest.TestCase):
    def test_binary_matches_builder(self):
        folder = HERE / "AM02-GIF"
        module = runpy.run_path(str(folder / "badania/build-doba.py"))
        codec = runpy.run_path(str(folder / "badania/am02-inspect.py"))
        built = module["build"]((folder / "clock-stock.bin").read_bytes(), codec)
        self.assertEqual(built, (folder / "clock-doba.bin").read_bytes())
        code = module["script"](module["OPEN"]) + module["script"](module["TIMER"])
        # Tego firmware panelu nie ma albo się na tym wywraca.
        self.assertNotIn("widget_get_child", code)
        self.assertNotRegex(code, r"\bvar\b")


if __name__ == "__main__":
    unittest.main()
