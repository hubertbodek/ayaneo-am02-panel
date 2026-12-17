"""Offline tests of the AM02 protocol, without UART access."""
import datetime
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import sqlite3
import am02


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = json.loads(Path(__file__).with_name("frames.json").read_text())
        cls.samples = {k: (bytes.fromhex(v["tx"]), bytes.fromhex(v["rx"]))
                       for k, v in data.items()}

    def test_handshake(self):
        tx, rx = self.samples["probe"]
        self.assertEqual(tx, am02.PROBE)
        self.assertEqual(tx[:4], am02.crc(tx))
        self.assertEqual(am02.validate(tx, rx), rx)

    @patch.object(am02.sys, "platform", "linux")
    @patch.object(am02.time, "sleep")
    def test_linux_zero_probe(self, sleep):
        tx, rx = self.samples["probe"]
        port = Mock()
        port.transfer.side_effect = [bytes(29), rx]
        self.assertEqual(am02.identify(port), rx)
        self.assertEqual([c.args for c in port.transfer.call_args_list], [(tx,), (tx,)])
        port.transfer.side_effect = [bytes(29), bytes(29)]
        self.assertRaises(am02.PanelError, am02.identify, port)
        port.transfer.side_effect = [b"!" * 29]
        self.assertRaises(am02.PanelError, am02.identify, port)

    @patch.object(am02.http.client, "HTTPConnection")
    def test_t3(self, connection):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            self.assertEqual(am02.t3_status(folder), "T3 OFF")
            (folder/"server-runtime.json").write_text('{"port":3773}')
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"authenticated":false}'
            dbpath = folder/"statev2.sqlite"
            self.assertEqual(am02.t3_status(folder), "T3 ?")
            self.assertFalse(dbpath.exists())
            db = sqlite3.connect(dbpath, isolation_level=None)
            try:
                db.executescript("""
                    CREATE TABLE orchestration_v2_projection_runs(status, completed_at);
                    CREATE TABLE orchestration_v2_projection_subagents(status, completed_at, child_thread_id);
                    INSERT INTO orchestration_v2_projection_runs VALUES ('completed',1);
                """)
                self.assertEqual(am02.t3_status(folder), "T3 IDLE")
                db.execute("INSERT INTO orchestration_v2_projection_runs VALUES ('queued',NULL)")
                self.assertEqual(am02.t3_status(folder), "T3 Q 1")
                db.execute("INSERT INTO orchestration_v2_projection_runs VALUES ('waiting',NULL)")
                self.assertEqual(am02.t3_status(folder), "T3 WAIT 1")
                db.execute("INSERT INTO orchestration_v2_projection_runs VALUES ('running',NULL)")
                db.execute("""INSERT INTO orchestration_v2_projection_subagents VALUES
                              ('running',NULL,NULL), ('running',NULL,'child'), ('running',1,NULL)""")
                self.assertEqual(am02.t3_status(folder), "T3 RUN 2")
                connection.return_value.request.side_effect = ConnectionRefusedError()
                self.assertEqual(am02.t3_status(folder), "T3 OFF")
            finally:
                db.close()

    @patch.object(am02, "uptime", return_value="1d 02h")
    def test_t3_labels(self, uptime):
        for sec, label in [(0, "CPU 42%"), (5, "RAM 7/30G"), (10, "UP 1d 02h"), (15, "CPU 42%")]:
            labels = am02.t3_fields("T3 RUN 2", dict(cpu=42, used=7, total=30), sec)
            self.assertEqual(labels[1:], ["T3 RUN 2", label])

    def test_protocol_frames(self):
        for name, (tx, rx) in self.samples.items():
            with self.subTest(name=name):
                self.assertEqual(len(tx), 253)
                self.assertEqual(am02.validate(tx, rx), rx)
                self.assertRaises(am02.PanelError, am02.validate, tx, rx[:-1])
                self.assertRaises(am02.PanelError, am02.validate, tx, bytes(29))
                self.assertRaises(am02.PanelError, am02.validate, tx, rx[:4]+b"\x07"+rx[5:])

    def test_screen_values(self):
        now = datetime.datetime(2024, 1, 2, 12, 0, 4)
        m = dict(cpu=34, cpu_w=12, cpu_c=53, cpu_mhz=3100,
                 gpu=26, gpu_w=6, gpu_c=48, gpu_mhz=1200,
                 used=13, total=31, tdp=18, fps=55)
        self.assertEqual(am02.telemetry(now, m, ["HOMELAB", "AYANEO", "TEST  "]),
                         self.samples["markers"][0])

    def test_wake(self):
        tx, rx = self.samples["wake"]
        frame = am02.telemetry(datetime.datetime(2024, 1, 2, 12, 0, 2),
                               dict(cpu=25, used=8, total=32),
                               ["HOMELAB", "AYANEO", "ONLINE"], wake=True)
        self.assertEqual(tx, frame)
        self.assertEqual(self.samples["off_status"][1][28], 0)
        self.assertNotEqual(tx[:4], rx[:4])
        self.assertEqual(am02.crc(tx), rx[:4])
        self.assertEqual(rx[28], 1)
        self.assertEqual(self.samples["on_status"][1][28], 1)

    def test_label_bounds(self):
        b = am02.telemetry(datetime.datetime.now(), dict(used=1, total=31),
                           ["X"*100, "Y"*100, "Z"*100])
        self.assertEqual(len(b), 253)
        self.assertEqual(b[133:181], b"X"*15+b"\0"+b"Y"*15+b"\0"+b"Z"*15+b"\0")
        self.assertFalse(any(b[181:]))

    def test_text_fields(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "clock.txt"
            p.write_text("LAB\nCPU {cpu}\nRAM {ram}\n")
            m = dict(cpu=34.1, used=13, total=31)
            self.assertEqual(am02.text_fields(p, m), ["LAB", "CPU 34%", "RAM 13/31G"])
            p.write_text("LAB\nHOST\nUP {up}\n")
            self.assertRegex(am02.text_fields(p, m)[2], r"^UP [0-9]+[dh] [0-9]{2}[hm]$")

    def test_linux_detection(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            def put(name, value):
                p = root/name
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(value)
            put("class/dmi/id/sys_vendor", "AYANEO")
            put("class/dmi/id/product_name", "Retro Mini PC AM02")
            put("class/tty/ttyS1/port", "0x3F8")
            put("class/tty/ttyS1/console", "N")
            put("class/tty/ttyS1/type", "4")
            put("class/tty/console/active", "tty0")
            self.assertEqual(am02.linux_target(root), "/dev/ttyS1")
            put("class/tty/ttyS1/console", "Y")
            self.assertRaises(am02.PanelError, am02.linux_target, root)
            put("class/tty/ttyS1/console", "N")
            put("class/tty/ttyS1/port", "0x2F8")
            self.assertRaises(am02.PanelError, am02.linux_target, root)
            put("class/tty/ttyS1/port", "0x3F8")
            put("class/dmi/id/sys_vendor", "OTHER")
            self.assertRaises(am02.PanelError, am02.linux_target, root)

    def test_linux_sensors(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            cpu = root / "class/hwmon/hwmon1"
            gpu = root / "class/hwmon/hwmon2"
            cpu.mkdir(parents=True)
            (gpu/"device").mkdir(parents=True)
            (cpu/"name").write_text("k10temp")
            (cpu/"temp1_input").write_text("53500")
            (gpu/"name").write_text("amdgpu")
            (gpu/"device/gpu_busy_percent").write_text("26")
            (gpu/"freq1_input").write_text("1200000000")
            result = am02.sensors(root)
            self.assertEqual(result["cpu_c"], 53)
            self.assertEqual(result["gpu"], 26)
            self.assertEqual(result["gpu_mhz"], 1200)
            self.assertEqual(result["gpu_c"], 0)


if __name__ == "__main__":
    unittest.main()
