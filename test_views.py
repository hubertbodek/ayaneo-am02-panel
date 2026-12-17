"""Offline tests: Signal and Shift views, view choice, and layout files matching their builders."""
import contextlib
import datetime
import io
from pathlib import Path
import runpy
import tempfile
import unittest
import zlib
from unittest.mock import patch

import am02
from test_view_day import NOW, ago, live, parse, run, state
import view_day
import view_shift
import view_signal
import views

HERE = Path(__file__).resolve().parent


def show(now=NOW, **values):
    """Fields of the L frame, read the way the layout script does it."""
    frame, = view_signal.frames(state(**values), now)
    kind, p = parse(frame)
    assert kind == "L" and len(frame) == 79
    return (int(p[0]), p[7:23].strip(), p[23:63].strip(), p[63:].strip()), int(p[4:7]), int(p[1:4])


class Signal(unittest.TestCase):
    def test_states(self):
        busy = [live(start=24.4), live("Codex", 12)]
        for values, expected in [
            (dict(live=busy), (0, "W TOKU 2", "Claude 24:24", "18:42")),
            (dict(live=busy, waiting=[live("Codex", 4)]),
             (1, "CZEKA 4 MIN", "Codex, w toku 1", "18:42")),
            (dict(live=busy, waiting=busy, ready=[run(start=9)]),
             (1, "CZEKA 24 MIN", "Claude, Codex", "18:42")),
            (dict(live=busy, ready=[run(start=72, minutes=0)] * 3),
             (2, "GOTOWE 3", "Czeka 1 h 12 min, w toku 2", "18:42")),
            (dict(ready=[run(start=5)], failed=1), (2, "GOTOWE 1", "w tym 1 nieudane", "18:42")),
            (dict(runs=[run()] * 5), (3, "18:42", "Nic nie czeka, dzisiaj 5 zada}", "")),
            ({}, (3, "18:42", "Nic nie czeka", "")),
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(show(**values)[0], expected)

    def test_night(self):
        night = NOW.replace(hour=2, minute=14)
        self.assertEqual(show(night)[0], (4, "02:14", "Cisza", ""))
        self.assertEqual(show(night, ready=[run()])[0][2], "1 do sprawdzenia")
        self.assertEqual(show(night, live=[view_day.Run("Claude", night, None)])[0][0], 0)

    def test_every_waiting_time_fits(self):
        bars = []
        for minutes in range(0, 24 * 60, 5):
            since = live(start=minutes)
            (mode, big, *_), bar, size = show(live=[since], waiting=[since])
            width = sum(view_signal.WIDTHS[c] for c in big) / 1000 * size / view_signal.LINE
            self.assertLessEqual(width, view_signal.ROOM)
            self.assertEqual((mode, bar % 16), (1, 0))
            bars.append(bar)
        self.assertEqual((bars[0], bars[1], bars[3], max(bars)), (0, 320, 960, 960))

    def test_notice(self):
        for name, (module, _) in views.VIEWS.items():
            for text in ("T3 nie odpowiada", "Brak danych z T3"):
                with self.subTest(name=name):
                    self.assertIn(text, "".join(module.notice(text, NOW)))


def scene(now=NOW, **values):
    """Fields of the Z frame: state digits and texts."""
    frame, = view_shift.frames(state(**values), now)
    kind, p = parse(frame)
    assert kind == "Z" and len(frame) == 79
    cuts = (9, 14, 16, 23, 32, 41, 50, 57, 59, 76)
    return p[:9], [p[a:b].strip() for a, b in zip(cuts, cuts[1:])]


class Shift(unittest.TestCase):
    def test_states(self):
        busy = [live(start=24.4), live("Codex", 12), live("Codex", 3)]
        ready = [run(start=72, minutes=0)] * 9 + [run("agy", 5, 0)]
        for values, digits, texts in [
            (dict(live=busy), "000001000", "18:42|||24:24|2x 12:00||||"),
            (dict(live=busy, ready=ready), "000001601", "18:42|10|1h 12m|24:24|2x 12:00||||"),
            # The fox walks up to the window, its desk is empty.
            (dict(live=busy, waiting=[live(start=4)], ready=ready), "001201601",
             "18:42||||2x 12:00||4:00||"),
            # Codex has a second task running, so its lamp stays on.
            (dict(live=busy, waiting=[live("Codex", 65), live(start=1)]), "002131000",
             "18:42||||1x||1h 5m|+1|"),
            (dict(ready=ready), "000111601", "18:42|10|1h 12m||||||"),
            (dict(runs=[run()] * 5), "000444000", "18:42||||||||dzisiaj 5 zada}"),
            (dict(live=[live("other", 2)]), "000110000", "18:42|||||2:00|||"),
        ]:
            with self.subTest(texts=texts):
                got = scene(**values)
                self.assertEqual((got[0], "|".join(got[1])), (digits, texts))

    def test_night(self):
        night = NOW.replace(hour=2, minute=14)
        self.assertEqual(scene(night, runs=[run()])[0], "100555000")
        self.assertEqual(scene(night, ready=[view_day.Run("Codex", night, night)])[0], "100555010")
        self.assertEqual(scene(night, live=[view_day.Run("Claude", night, None)])[0], "000011000")

    def test_daylight(self):
        for month, sunrise, sunset in ((12, 7.7, 15.5), (3, 5.9, 18), (6, 4.3, 21), (9, 6.4, 18.8)):
            offset = datetime.timezone(datetime.timedelta(hours=2 if month in (6, 9) else 1))
            noon = datetime.datetime(2026, month, 21, 12, tzinfo=offset)
            for hour, day in ((sunrise - .6, 0), (sunrise + .6, 1), (sunset - .6, 1), (sunset + .6, 0)):
                with self.subTest(month=month, hour=hour):
                    now = noon + datetime.timedelta(hours=hour - 12)
                    self.assertEqual(view_shift.daylight(now), bool(day))

    def test_texts_fit_and_have_glyphs(self):
        folder = HERE / "AM02-GIF/research"
        art = runpy.run_path(str(folder / "build-shift.py"))
        places = runpy.run_path(str(folder / "build-views.py"))["PLACES"]
        widths = {c: w for c, (w, _) in art["GLYPHS"].items()}

        def width(text, pixel=3):
            self.assertLessEqual(set(text) - {" "}, set(widths))
            return sum(widths.get(c, art["SPACE"]) for c in text) * pixel

        for minutes in [*range(0, 800, 7), 14000]:
            for count in (1, 3, 12, 120):
                jobs = [live(start=minutes)] * count
                _, texts = scene(live=jobs, waiting=jobs, ready=[run(start=minutes, minutes=0)])
                self.assertLessEqual(width(texts[6], 6), 288)
                _, texts = scene(live=jobs, ready=[run(start=minutes, minutes=0)] * count)
                self.assertLessEqual(width(texts[3]), 184)
                self.assertLessEqual(width(texts[2]), 224)
                self.assertTrue(texts[3].endswith(("m", "h")) or ":" in texts[3])
        for count in (*range(1, 130), 999):
            text = scene(runs=[run(start=0)] * count)[1][-1]
            self.assertLessEqual(width(text), 560)
            self.assertRegex(text, rf"^dzisiaj ({count} zada(nie|nia|}})|zada}} {count})$")
        for name in ("Claude czeka", "Codex czeka", "agy czeka", "gotowe"):
            self.assertLessEqual(width(name), 272)
        # Large letters cover only digits and times.
        self.assertLessEqual(set("0123456789:hm"), set(art["LARGE"]))
        slots = [slot for start, count, *_ in places for slot in range(start, start + count)]
        self.assertEqual(slots, list(range(90)))


class Choice(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "am02/view"

    def test_choose_and_list(self):
        self.assertEqual(views.chosen(self.path), "day")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            views.main(["signal"], self.path)
            views.main([], self.path)
        self.assertEqual(views.chosen(self.path), "signal")
        self.assertIn("* signal", out.getvalue())
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["view"])
        self.path.write_bytes(b"\xff other")
        self.assertEqual(views.chosen(self.path), "day")

    def test_running_client_follows_the_file(self):
        view = am02.View(self.path, Path("."))
        with patch.object(am02, "t3_status", return_value=state(live=[live()])):
            self.assertTrue(view.check().startswith("day | T3 running 1"))
            kinds = [next(iter(view.fields(NOW)))[1][:1] for _ in range(5)]
            self.assertEqual(kinds, [b"S", b"P", b"A", b"B", b"S"])
            views.choose("signal", self.path)
            self.assertTrue(view.check().startswith("signal | "))
            self.assertEqual(next(iter(view.fields(NOW)))[1][:1], b"L")
            views.choose("day", self.path)
            view.check()
            self.assertEqual(next(iter(view.fields(NOW)))[1][:1], b"S")
        with patch.object(am02, "t3_status", return_value="T3 OFF"):
            self.assertEqual(view.check(), "day | T3 OFF")
            self.assertIn("T3 nie odpowiada", view.frames(NOW)[0])


class Layout(unittest.TestCase):
    def test_sprites_match_builder(self):
        folder = HERE / "AM02-GIF"
        art = runpy.run_path(str(folder / "research/build-shift.py"))
        rows, spots = art["sheet"]()

        def pixels(data):
            """Header and unpacked pixels. The zlib stream itself varies between versions."""
            size = int.from_bytes(data[33:37], "big")
            assert data[37:41] == b"IDAT"
            return data[:33], zlib.decompress(data[41:41 + size])

        self.assertEqual(pixels(art["png"](rows)), pixels((folder / "shift.png").read_bytes()))
        self.assertEqual({len(row) for row in rows}, {960})
        self.assertTrue(all(x < 1000 and y < 10000 for x, y in spots.values()))

    def test_binary_matches_builder(self):
        folder = HERE / "AM02-GIF"
        module = runpy.run_path(str(folder / "research/build-views.py"))
        codec = runpy.run_path(str(folder / "research/am02-inspect.py"))
        built = module["build"]((folder / "clock-stock.bin").read_bytes(), codec)
        self.assertEqual(built, (folder / "clock-views.bin").read_bytes())
        code = module["script"](module["OPEN"]) + module["script"](module["TIMER"])
        # The panel firmware lacks these or crashes on them.
        self.assertNotIn("widget_get_child", code)
        self.assertNotRegex(code, r"\bvar\b")


if __name__ == "__main__":
    unittest.main()
