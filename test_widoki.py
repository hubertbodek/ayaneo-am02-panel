"""Testy offline: widok Sygnał, wybór widoku i zgodność układu z plikiem źródłowym."""
import contextlib
import io
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

import am02
import doba
import sygnal
from test_doba import NOW, ago, live, parse, run, state
import widoki

HERE = Path(__file__).resolve().parent


def show(now=NOW, **values):
    """Pola ramki L odczytane tak, jak robi to skrypt układu."""
    frame, = sygnal.frames(state(**values), now)
    kind, p = parse(frame)
    assert kind == "L" and len(frame) == 79
    return (int(p[0]), p[7:23].strip(), p[23:63].strip(), p[63:].strip()), int(p[4:7]), int(p[1:4])


class Sygnal(unittest.TestCase):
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
        self.assertEqual(show(night, live=[doba.Run("Claude", night, None)])[0][0], 0)

    def test_every_waiting_time_fits(self):
        bars = []
        for minutes in range(0, 24 * 60, 5):
            since = live(start=minutes)
            (mode, big, *_), bar, size = show(live=[since], waiting=[since])
            width = sum(sygnal.WIDTHS[c] for c in big) / 1000 * size / sygnal.LINE
            self.assertLessEqual(width, sygnal.ROOM)
            self.assertEqual((mode, bar % 16), (1, 0))
            bars.append(bar)
        self.assertEqual((bars[0], bars[1], bars[3], max(bars)), (0, 320, 960, 960))

    def test_notice(self):
        for name, (module, _) in widoki.WIDOKI.items():
            for text in ("T3 nie odpowiada", "Brak danych z T3"):
                with self.subTest(name=name):
                    self.assertIn(text, "".join(module.notice(text, NOW)))


class Choice(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "am02/widok"

    def test_choose_and_list(self):
        self.assertEqual(widoki.chosen(self.path), "doba")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            widoki.main(["sygnal"], self.path)
            widoki.main([], self.path)
        self.assertEqual(widoki.chosen(self.path), "sygnal")
        self.assertIn("* sygnal", out.getvalue())
        self.assertEqual([p.name for p in self.path.parent.iterdir()], ["widok"])
        self.path.write_bytes(b"\xff obcy")
        self.assertEqual(widoki.chosen(self.path), "doba")

    def test_running_client_follows_the_file(self):
        view = am02.View(self.path, Path("."))
        with patch.object(am02, "t3_status", return_value=state(live=[live()])):
            self.assertTrue(view.check().startswith("doba | T3 w toku 1"))
            kinds = [next(iter(view.fields(NOW)))[1][:1] for _ in range(5)]
            self.assertEqual(kinds, [b"S", b"P", b"A", b"B", b"S"])
            widoki.choose("sygnal", self.path)
            self.assertTrue(view.check().startswith("sygnal | "))
            self.assertEqual(next(iter(view.fields(NOW)))[1][:1], b"L")
            widoki.choose("doba", self.path)
            view.check()
            self.assertEqual(next(iter(view.fields(NOW)))[1][:1], b"S")
        with patch.object(am02, "t3_status", return_value="T3 OFF"):
            self.assertEqual(view.check(), "doba | T3 OFF")
            self.assertIn("T3 nie odpowiada", view.frames(NOW)[0])


class Layout(unittest.TestCase):
    def test_binary_matches_builder(self):
        folder = HERE / "AM02-GIF"
        module = runpy.run_path(str(folder / "badania/build-widoki.py"))
        codec = runpy.run_path(str(folder / "badania/am02-inspect.py"))
        built = module["build"]((folder / "clock-stock.bin").read_bytes(), codec)
        self.assertEqual(built, (folder / "clock-widoki.bin").read_bytes())
        code = module["script"](module["OPEN"]) + module["script"](module["TIMER"])
        # Tego firmware panelu nie ma albo się na tym wywraca.
        self.assertNotIn("widget_get_child", code)
        self.assertNotRegex(code, r"\bvar\b")


if __name__ == "__main__":
    unittest.main()
