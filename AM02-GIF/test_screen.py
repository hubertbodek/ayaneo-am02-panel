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
import screen as app


class Panel:
    def __init__(self):
        self.files = {
            app.FIRST: 0x7EDA04AC,
            app.CLOCK: 0xEA24FCC7,
            app.GIF: 0x031829E3,
            app.SPRITES: zlib.crc32(app.asset(app.SHIFT)),
        }
        self.modes = []
        self.version = 3
        self.restarts = 0
        self.silent = 0

    def transfer(self, tx):
        if len(tx) != 253 or app.a.crc(tx) != tx[:4]:
            raise AssertionError("Invalid request or CRC")
        if self.silent:
            self.silent -= 1
            raise app.a.PanelError("No UART response.")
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
        elif op == 13:
            self.restarts += 1
            self.silent = 2
            raise app.a.PanelError("No UART response.")
        elif tx != app.a.PROBE:
            raise AssertionError(f"Unexpected write or command {op}")
        return bytes(rx)


class WritablePanel(Panel):
    """Accepts op 8 and 9. cut breaks the transfer after that many blocks."""

    def __init__(self, clock, cut=None):
        super().__init__()
        self.files[app.CLOCK] = clock
        self.data, self.expect, self.cut = b"", 0, cut
        self.key, self.written = None, []

    def transfer(self, tx):
        if self.expect:
            size, self.expect = self.expect, 0
            if len(tx) != size:
                raise AssertionError("Invalid block")
            if self.cut == 0:
                self.cut = None
                raise app.a.PanelError("Interrupted")
            if self.cut:
                self.cut -= 1
            self.data += tx
            self.files[self.key] = zlib.crc32(self.data)
            return struct.pack("<III", zlib.crc32(tx), 4, 0) + bytes(17)
        if tx[4] == 8:
            path = tx[15:].split(b"\0", 1)[0].decode()
            self.key = path[len(app.PREFIX):]
            if path != app.PREFIX + self.key or self.key not in (app.CLOCK, app.SPRITES):
                raise AssertionError("Unexpected file")
            self.written.append(self.key)
            self.data, self.files[self.key] = b"", 0
        elif tx[4] == 9:
            self.expect = struct.unpack_from("<I", tx, 5)[0]
        else:
            return super().transfer(tx)
        return tx[:4] + struct.pack("<I", tx[4]) + tx[5:9] + bytes(17)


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
        app.run(self.port, "status")
        self.assertEqual(self.port.modes, [])
        app.run(self.port, "gif")
        app.run(self.port, "clock")
        self.assertEqual(self.port.modes, [1, 1, 1, 0, 0, 0])
        self.assertEqual(self.port.restarts, 0)

    def test_restart_waits_for_panel(self):
        files = dict(self.port.files)
        app.run(self.port, "restart")
        self.assertEqual((self.port.restarts, self.port.silent), (1, 0))
        self.assertEqual((self.port.files, self.port.modes), (files, []))
        self.assertEqual(app.frame(13)[4:], bytes([13]) + bytes(248))

    def test_no_reinstall(self):
        app.run(self.port, "install")
        self.assertEqual(self.port.modes, [0, 0, 0])

    def test_mismatch_refuses_writes(self):
        for key in (app.FIRST, app.CLOCK, app.GIF):
            with self.subTest(key=key), patch.dict(self.port.files, {key: 123}):
                with self.assertRaises(app.a.PanelError):
                    app.run(self.port, "install")
                with self.assertRaises(app.a.PanelError):
                    app.run(self.port, "gif")
        self.assertNotIn(1, self.port.modes)

    def test_reject_other_ui(self):
        self.port.version = 2
        self.port.files[app.CLOCK] = 0x758BBBB4
        self.port.files[app.GIF] = 0
        with self.assertRaises(app.a.PanelError):
            app.run(self.port, "install")

    def test_views_install_and_restore(self):
        views = zlib.crc32(app.asset(app.VIEWS))
        for before in (0x758BBBB4, 0xEA24FCC7, *app.OLD_VIEWS, *app.partial(app.VIEWS)):
            with self.subTest(before=before):
                port = WritablePanel(before)
                app.run(port, "views")
                self.assertEqual(port.files[app.CLOCK], views)
                self.assertEqual(port.restarts, 1)
                app.run(port, "restore")
                self.assertEqual(port.files[app.CLOCK], 0x758BBBB4)
                self.assertEqual(port.restarts, 2)
        port = WritablePanel(views)
        app.run(port, "views")
        self.assertEqual(port.data, b"")

    def test_sprites_go_before_layout(self):
        sprites = zlib.crc32(app.asset(app.SHIFT))
        for before in (0, *app.partial(app.SHIFT)):
            with self.subTest(before=before):
                port = WritablePanel(app.OLD_VIEWS[-1])
                port.files[app.SPRITES] = before
                app.run(port, "views")
                self.assertEqual(port.written, [app.SPRITES, app.CLOCK])
                self.assertEqual(port.files[app.SPRITES], sprites)
                self.assertEqual(port.restarts, 2)
        # An interrupted image leaves the layout alone, and the next attempt completes it.
        port = WritablePanel(app.OLD_VIEWS[-1], 3)
        port.files[app.SPRITES] = 0
        with self.assertRaises(app.a.PanelError):
            app.run(port, "views")
        self.assertEqual(port.files[app.CLOCK], app.OLD_VIEWS[-1])
        self.assertEqual(port.restarts, 1)
        app.run(port, "views")
        self.assertEqual(port.files[app.SPRITES], sprites)
        self.assertEqual(port.files[app.CLOCK], zlib.crc32(app.asset(app.VIEWS)))
        port = WritablePanel(app.OLD_VIEWS[-1])
        port.files[app.SPRITES] = 123
        with self.assertRaises(app.a.PanelError):
            app.run(port, "views")
        self.assertEqual(port.written, [])

    def test_views_interrupted_restores_stock(self):
        for cut in (0, 1, 2):
            with self.subTest(cut=cut):
                port = WritablePanel(0xEA24FCC7, cut)
                with self.assertRaises(app.a.PanelError):
                    app.run(port, "views")
                self.assertEqual(port.files[app.CLOCK], 0x758BBBB4)
                self.assertEqual(port.restarts, 1)

    def test_views_refuses_unknown_clock(self):
        with self.assertRaises(app.a.PanelError):
            app.run(WritablePanel(123), "views")

    def test_unrelated_assets_blocked(self):
        for op, key in [(8, app.FIRST), (8, "other"), (10, "other")]:
            with self.assertRaises(app.a.PanelError):
                app.frame(op, key)


if __name__ == "__main__":
    unittest.main()
