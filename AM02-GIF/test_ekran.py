"""Offline UI 3 regression tests. No hardware, external libraries or firmware needed."""

import io
import struct
import sys
import unittest
import zlib
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ekran as app


class Panel:
    def __init__(self):
        self.files = {app.FIRST: 0x7EDA04AC, app.CLOCK: 0xEA24FCC7, app.GIF: 0x031829E3}
        self.modes = []
        self.version = 3

    def transfer(self, tx):
        if len(tx) != 253 or app.a.crc(tx) != tx[:4]:
            raise AssertionError("Invalid request or CRC")
        op = tx[4]
        rx = bytearray(29)
        rx[:5] = tx[:5]
        if op == 10:
            key = tx[15:].split(b"\0", 1)[0].decode("ascii")
            crc = {app.PREFIX + k: v for k, v in self.files.items()}[key]
            struct.pack_into("<I", rx, 12, crc)
        elif op == 2:
            self.modes.append(tx[131])
            rx[16], rx[28] = self.version, 1
        elif tx != app.a.PROBE:
            raise AssertionError(f"Unexpected write or command {op}")
        return bytes(rx)


class OfflineTests(unittest.TestCase):
    def setUp(self):
        self.port = Panel()
        for ctx in (
            redirect_stdout(io.StringIO()),
            patch.object(app.time, "sleep"),
            patch.object(app.a, "cpu_times", return_value=(0, 0)),
            patch.object(
                app.a, "measure", return_value=({"used": 4, "total": 31}, None)
            ),
        ):
            ctx.__enter__()
            self.addCleanup(ctx.__exit__, None, None, None)

    def test_assets(self):
        self.assertEqual(zlib.crc32(app.asset(app.STOCK)), 0x758BBBB4)
        self.assertEqual(zlib.crc32(app.asset(app.MOD)), self.port.files[app.CLOCK])
        gif = app.asset(app.ART)
        self.assertEqual(zlib.crc32(gif), self.port.files[app.GIF])
        self.assertEqual(struct.unpack_from("<HH", gif, 6), (960, 400))

    def test_switch_without_writing(self):
        app.run(self.port, "stan")
        self.assertEqual(self.port.modes, [])
        app.run(self.port, "gif")
        app.run(self.port, "zegar")
        self.assertEqual(self.port.modes, [1, 1, 1, 0, 0, 0])

    def test_no_reinstall(self):
        app.run(self.port, "wgraj")
        self.assertEqual(self.port.modes, [0, 0, 0])

    def test_mismatch_refuses_writes(self):
        for key in self.port.files:
            with self.subTest(key=key), patch.dict(self.port.files, {key: 123}):
                with self.assertRaises(app.a.PanelError):
                    app.run(self.port, "wgraj")
                with self.assertRaises(app.a.PanelError):
                    app.run(self.port, "gif")
        self.assertNotIn(1, self.port.modes)

    def test_reject_other_ui(self):
        self.port.version = 2
        self.port.files[app.CLOCK] = 0x758BBBB4
        self.port.files[app.GIF] = 0
        with self.assertRaises(app.a.PanelError):
            app.run(self.port, "wgraj")

    def test_unrelated_assets_blocked(self):
        for op, key in [(8, app.FIRST), (8, "other"), (10, "other")]:
            with self.assertRaises(app.a.PanelError):
                app.frame(op, key)


if __name__ == "__main__":
    unittest.main()
