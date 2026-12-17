#!/usr/bin/env python3
"""AYANEO Retro Mini PC AM02 · UART panel. Python 3.9+, standard library only."""
import argparse
import contextlib
import datetime
import http.client
import json
import os
from pathlib import Path
import re
import sqlite3
import struct
import sys
import time
import zlib

PROBE = bytes.fromhex("51 8f 5a 69 01") + bytes(248)
WINDOWS = sys.platform == "win32"


class PanelError(Exception):
    pass


def crc(frame):
    return struct.pack("<I", zlib.crc32(frame[4:]))


def telemetry(now, m, labels=(), wake=False, fields=None):
    """Offsets count from the start of the whole frame. Fields without readings stay zero.

    fields is a view frame from views.py: (offset, bytes). It selects the second clock.
    """
    b = bytearray(253)
    b[4] = 2
    for start, device in ((33, "cpu"), (49, "gpu")):
        struct.pack_into("<ffII", b, start, m.get(device, 0), m.get(device+"_w", 0),
                         m.get(device+"_c", 0), m.get(device+"_mhz", 0))
    struct.pack_into("<II", b, 65, m["used"], m["total"])
    struct.pack_into("<I", b, 81, m.get("rpm", 0))
    struct.pack_into("<ff", b, 105, m.get("tdp", 0), m.get("fps", 0))
    b[121] = 1  # English
    struct.pack_into("<H6B", b, 123, now.year, now.month, now.day,
                     now.isoweekday() % 7, now.hour, now.minute, now.second)
    b[132] = 1  # 24 h
    for offset, line in zip((133, 149, 165), labels):
        raw = re.sub(r"[^ -~]", "?", line)[:15].encode("ascii")
        b[offset:offset+len(raw)] = raw
    if fields is not None:
        b[131] = 1
        for offset, raw in fields:
            b[offset:offset+len(raw)] = raw
    b[:4] = crc(b)
    if wake:
        # AYASpace 3.0.0.29 sets the flags only AFTER computing the CRC.
        # The reply contains the CRC of the whole modified payload.
        b[13:15] = b"\x01\x01"
    return bytes(b)


def validate(tx, rx):
    if len(rx) != 29 or rx[:4] != crc(tx) or rx[4] != tx[4]:
        raise PanelError(f"Invalid panel reply ({len(rx)} B).")
    if tx == PROBE and rx[:5] != PROBE[:5]:
        raise PanelError("AM02 not recognized.")
    return rx


def identify(port):
    reply = port.transfer(PROBE)
    # Native Linux on AM02 can return 29 zero bytes just after opening ttyS0.
    if sys.platform.startswith("linux") and reply == bytes(29):
        time.sleep(0.6)
        reply = port.transfer(PROBE)
    return validate(PROBE, reply)


def linux_target(root=Path("/sys")):
    def read(path):
        return (root / path).read_text().strip()
    if read("class/dmi/id/sys_vendor").upper() != "AYANEO" or not (
            read("class/dmi/id/product_name").upper().endswith("RETRO MINI PC AM02")
            or read("class/dmi/id/board_name").upper() == "AM02"):
        raise PanelError("This computer is not an AYANEO AM02.")
    found = []
    for p in (root / "class/tty").glob("ttyS[0-9]*/port"):
        try:
            if int(read(p), 0) == 0x3f8 and int(read(p.parent / "type"), 0) > 0:
                found.append(p.parent)
        except (OSError, ValueError):
            continue
    if len(found) != 1:
        raise PanelError("No single active UART at 0x3F8. See the instructions.")
    tty = found[0]
    if read(tty / "console") != "N" or tty.name in read("class/tty/console/active").split():
        raise PanelError(f"{tty.name} is a system console. Stopping.")
    return "/dev/" + tty.name


def windows_target():
    import winreg
    def val(path, key):
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            return winreg.QueryValueEx(k, key)[0]
    bios = r"HARDWARE\DESCRIPTION\System\BIOS"
    if (val(bios, "SystemManufacturer").upper() != "AYANEO" or
            val(bios, "BaseBoardProduct").upper() != "AM02" or
            val(r"SYSTEM\CurrentControlSet\Enum\ACPI\PNP0500\1\Device Parameters",
                "PortName") != "COM1" or
            val(r"HARDWARE\DEVICEMAP\SERIALCOMM", r"\Device\Serial0") != "COM1"):
        raise PanelError("No AM02 board with the factory COM1 found.")
    return "COM1"


@contextlib.contextmanager
def linux_serial(device):
    import fcntl
    import select
    import termios as t
    fd = os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK | os.O_NOFOLLOW)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.ioctl(fd, t.TIOCEXCL)
        old = t.tcgetattr(fd)
        new = t.tcgetattr(fd)
        new[:6] = [0, 0, t.CS8 | t.CREAD | t.CLOCAL, 0, t.B115200, t.B115200]
        new[6][t.VMIN], new[6][t.VTIME] = 0, 0
        t.tcsetattr(fd, t.TCSANOW, new)

        class Port:
            @staticmethod
            def transfer(tx):
                deadline = time.monotonic() + 1.6
                def wait(writing):
                    remaining = deadline - time.monotonic()
                    r = [] if writing else [fd]
                    w = [fd] if writing else []
                    if remaining <= 0 or not any(select.select(r, w, [], remaining)):
                        raise PanelError("No UART response.")
                t.tcflush(fd, t.TCIFLUSH)
                sent = 0
                while sent < len(tx):
                    wait(True)
                    n = os.write(fd, tx[sent:])
                    if not n:
                        raise PanelError("Incomplete write.")
                    sent += n
                rx = bytearray()
                while len(rx) < 29:
                    wait(False)
                    chunk = os.read(fd, 29-len(rx))
                    if not chunk:
                        raise PanelError("Port closed.")
                    rx.extend(chunk)
                return bytes(rx)
        try:
            yield Port()
        finally:
            t.tcsetattr(fd, t.TCSANOW, old)
    finally:
        os.close(fd)


@contextlib.contextmanager
def windows_serial(device):
    import ctypes as c
    from ctypes import wintypes as w
    k = c.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD,
                              w.DWORD, w.HANDLE]
    k.CreateFileW.restype = w.HANDLE
    h = w.HANDLE(k.CreateFileW(device, 0xc0000000, 0, None, 3, 0, None))
    if h.value == w.HANDLE(-1).value:
        raise c.WinError(c.get_last_error())

    def ok(result):
        if not result:
            raise c.WinError(c.get_last_error())

    try:
        old, cfg = c.create_string_buffer(28), c.create_string_buffer(28)
        struct.pack_into("<I", old, 0, 28)
        ok(k.GetCommState(h, old))
        cfg.raw = old.raw
        struct.pack_into("<III", cfg, 0, 28, 115200, 1)
        struct.pack_into("BBB", cfg, 18, 8, 0, 0)
        timeout = (w.DWORD * 5)(0, 0, 1400, 0, 1200)
        before = (w.DWORD * 5)()
        ok(k.GetCommTimeouts(h, before))
        ok(k.SetCommState(h, cfg))

        class Port:
            @staticmethod
            def transfer(tx):
                n = w.DWORD()
                rx = c.create_string_buffer(29)
                ok(k.PurgeComm(h, 8))
                ok(k.WriteFile(h, tx, len(tx), c.byref(n), None))
                if n.value != len(tx):
                    raise PanelError("Incomplete write.")
                ok(k.ReadFile(h, rx, len(rx), c.byref(n), None))
                return rx.raw[:n.value]
        try:
            ok(k.SetCommTimeouts(h, timeout))
            yield Port()
        finally:
            k.SetCommTimeouts(h, before)
            k.SetCommState(h, old)
    finally:
        k.CloseHandle(h)


def cpu_times():
    if WINDOWS:
        import ctypes as c
        idle, kernel, user = c.c_uint64(), c.c_uint64(), c.c_uint64()
        if not c.windll.kernel32.GetSystemTimes(c.byref(idle), c.byref(kernel), c.byref(user)):
            raise c.WinError()
        return idle.value, kernel.value + user.value
    with open("/proc/stat") as fp:
        ticks = list(map(int, fp.readline().split()[1:9]))
    return ticks[3]+ticks[4], sum(ticks)


def memory():
    if WINDOWS:
        import ctypes as c
        data = (c.c_uint64 * 8)()
        data[0] = 64
        if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(data)):
            raise c.WinError()
        total, available = data[1], data[2]
    else:
        info = {line.split(":")[0]: int(line.split()[1]) * 1024
                for line in Path("/proc/meminfo").read_text().splitlines()}
        total, available = info["MemTotal"], info["MemAvailable"]
    return (total-available) >> 30, total >> 30


def number(path, scale, limit):
    try:
        n = int(path.read_text().strip()) // scale
        return n if 0 <= n <= limit else 0
    except (OSError, ValueError):
        return 0


def sensors(root=Path("/sys")):
    mhz = [number(p, 1000, 9000) for p in
           (root/"devices/system/cpu/cpufreq").glob("policy*/scaling_cur_freq")]
    m = {"cpu_mhz": round(sum(mhz)/max(1, len(mhz)))}
    for dev in (root/"class/hwmon").glob("hwmon*"):
        try:
            name = (dev/"name").read_text().strip()
        except OSError:
            continue
        if name == "k10temp":
            m["cpu_c"] = number(dev/"temp1_input", 1000, 125)
        if name == "amdgpu":
            m["gpu_c"] = number(dev/"temp1_input", 1000, 125)
            m["gpu"] = number(dev/"device/gpu_busy_percent", 1, 100)
            m["gpu_mhz"] = number(dev/"freq1_input", 1000000, 5000)
    return m


def measure(last):
    current = cpu_times()
    idle, total = (a-b for a, b in zip(current, last))
    usage = (100.0 * (total-idle) / total) if total > 0 else 0
    used, ram = memory()
    m = dict(cpu=min(100, max(0, usage)), used=used, total=ram)
    if not WINDOWS:
        m.update(sensors())
    return m, current


def uptime():
    if WINDOWS:
        import ctypes as c
        ticks = c.windll.kernel32.GetTickCount64
        ticks.restype = c.c_uint64
        seconds = ticks() // 1000
    else:
        seconds = int(float(Path("/proc/uptime").read_text().split()[0]))
    hours, minutes = divmod(seconds // 60, 60)
    if hours >= 24:
        return f"{hours//24}d {hours%24:02}h"
    return f"{hours}h {minutes:02}m"


def text_fields(path, m):
    lines = ["HOMELAB", "HOME LAB", "NODE 01"]
    if path:
        try:
            with path.open("rb") as f:
                lines = f.read(256).decode("ascii", "replace").splitlines()[:3]
        except FileNotFoundError:
            pass
    values = {"{cpu}": f"{m['cpu']:.0f}%", "{ram}": f"{m['used']}/{m['total']}G",
              "{os}": "WINDOWS" if WINDOWS else "LINUX"}
    if any("{up}" in line for line in lines):
        values["{up}"] = uptime()
    for token, value in values.items():
        lines = [line.replace(token, value) for line in lines]
    return lines


def t3_activity(database):
    # A subagent with its own T3 thread is already counted in the runs table.
    with contextlib.closing(sqlite3.connect(
            database.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.1)) as db:
        counts = dict(db.execute("""
            SELECT status, count(*) FROM (
                SELECT status FROM orchestration_v2_projection_runs
                WHERE completed_at IS NULL AND status IN
                    ('preparing','starting','running','waiting','queued')
                UNION ALL
                SELECT status FROM orchestration_v2_projection_subagents
                WHERE child_thread_id IS NULL AND completed_at IS NULL
                    AND status IN ('pending','starting','running','waiting')
            ) GROUP BY status
        """))
    active = sum(counts.get(k, 0) for k in ('preparing', 'starting', 'running'))
    waiting = counts.get('waiting', 0)
    queued = counts.get('queued', 0) + counts.get('pending', 0)
    if active:
        return f"T3 RUN {active}"
    if waiting:
        return f"T3 WAIT {waiting}"
    if queued:
        return f"T3 Q {queued}"
    return "T3 IDLE"


def t3_status(folder, read=t3_activity):
    try:
        runtime = json.loads((folder / "server-runtime.json").read_text())
        port = runtime["port"]
        if type(port) is not int or not 1 <= port <= 65535:
            return "T3 ?"
        with contextlib.closing(http.client.HTTPConnection(
                "127.0.0.1", port, timeout=0.35)) as conn:
            conn.request("GET", "/api/auth/session")
            response = conn.getresponse()
            if response.status != 200 or "authenticated" not in json.loads(response.read(4096)):
                return "T3 ?"
    except (OSError, http.client.HTTPException):
        return "T3 OFF"
    except (ValueError, KeyError, TypeError):
        return "T3 ?"
    try:
        return read(folder / "statev2.sqlite")
    except (OSError, sqlite3.Error, ValueError):
        return "T3 ?"


def t3_fields(status, m, elapsed):
    page = int(elapsed // 5) % 3
    if page == 0:
        detail = f"CPU {m['cpu']:.0f}%"
    elif page == 1:
        detail = f"RAM {m['used']}/{m['total']}G"
    else:
        detail = "UP " + uptime()
    return ["HOMELAB", status, detail]


class View:
    """The chosen T3 view. Reads the state rarely, computes frames every second."""

    def __init__(self, choice, folder):
        # With -I the script directory is not added to sys.path.
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import view_day
        import views
        self.day, self.views = view_day, views
        self.choice, self.folder, self.feed = choice, folder, view_day.Feed()

    def check(self):
        """Refreshes the choice and the state. Returns a line for the log."""
        name = self.views.chosen(self.choice)
        self.module = self.views.VIEWS[name][0]
        self.state = s = t3_status(self.folder, self.day.read)
        if isinstance(s, str):
            return f"{name} | {s}"
        return (f"{name} | T3 running {len(s.live)}, waiting {len(s.waiting)}, "
                f"ready {len(s.ready)}")

    def frames(self, now):
        if isinstance(self.state, str):
            text = "T3 nie odpowiada" if self.state == "T3 OFF" else "Brak danych z T3"
            return self.module.notice(text, now)
        return self.module.frames(self.state, now)

    def fields(self, now):
        self.feed.update(self.frames(now))
        return self.day.fields(self.feed.next())


def run(args):
    if not WINDOWS and not sys.platform.startswith("linux"):
        raise PanelError("Only Windows and Linux are supported.")
    if args.preview:
        start = cpu_times()
        time.sleep(0.5)
        m, _ = measure(start)
        if args.view:
            view = View(args.view, args.t3)
            print(view.check(), *view.frames(datetime.datetime.now().astimezone()), sep="\n")
            return
        labels = t3_fields(t3_status(args.t3), m, 0) if args.t3 else text_fields(args.status, m)
        tx = telemetry(datetime.datetime.now(), m, labels)
        print("Clock text | " + " | ".join(line[:15] for line in labels[1:]))
        print(f"Preview without the UART. {m}\n{len(tx)} B, CRC {tx[:4].hex(' ')}")
        return
    device = windows_target() if WINDOWS else linux_target()
    print(f"AYANEO AM02 | {device} | 115200 8N1", flush=True)
    if args.check:
        print("Compatible hardware. The port stayed closed.")
        return
    open_port = windows_serial if WINDOWS else linux_serial
    with open_port(device) as port:
        reply = identify(port)
        print(f"Panel recognized. Reply {len(reply)} B, CRC {reply[:4].hex(' ')}", flush=True)
        if args.probe:
            return
        start = time.monotonic()
        last = cpu_times()
        previous = None
        count = failures = 0
        wake_pending = args.wake
        next_check = 0
        status = None
        view = View(args.view, args.t3) if args.view else None
        while True:
            time.sleep(0.55 if count == 0 else args.interval)
            m, last = measure(last)
            now = datetime.datetime.now()
            wake = wake_pending and previous == 0
            if args.t3:
                tick = time.monotonic()
                if tick >= next_check:
                    current = view.check() if view else t3_status(args.t3)
                    if status != current:
                        print(current, flush=True)
                    status = current
                    next_check = tick + 3
                labels = () if view else t3_fields(status, m, tick - start)
            else:
                labels = text_fields(args.status, m)
            tx = telemetry(now, m, labels, wake=wake,
                           fields=view.fields(now.astimezone()) if view else None)
            try:
                reply = validate(tx, port.transfer(tx))
            except PanelError as e:
                failures += 1
                if failures >= 2 or wake:
                    raise
                print(f"{e} Repeating identification.", file=sys.stderr, flush=True)
                time.sleep(0.3)
                identify(port)
                continue
            failures = 0
            count += 1
            lit = reply[28]
            if lit not in (0, 1):
                raise PanelError("Unknown backlight state.")
            if not args.quiet or lit != previous:
                state = "ON" if lit else "OFF"
                print(f"{now:%H:%M:%S} | panel {state} | CPU {m['cpu']:.1f}% | "
                      f"RAM {m['used']}/{m['total']} GiB | ACK {reply[:4].hex()}", flush=True)
            if args.events:
                action, value = struct.unpack_from("<II", reply, 20)
                if action:
                    print(f"Panel event {action}, value {value} (not acted on).", flush=True)
            previous = lit
            if wake:
                wake_pending = False
                if lit != 1:
                    raise PanelError("The panel did not confirm waking up.")
            elif lit == 1:
                wake_pending = False
            if args.wake and not args.run and not wake_pending:
                print("The panel reports ON.")
                return
            if args.seconds and time.monotonic()-start >= args.seconds and not wake_pending:
                print(f"Finished after {count} acknowledged frames.")
                return


def main():
    for channel in (sys.stdout, sys.stderr):
        if hasattr(channel, "reconfigure"):
            channel.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Drive the AYANEO AM02 screen. Without options, preview only.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="check the model and port without opening it")
    mode.add_argument("--probe", action="store_true", help="send identification only")
    mode.add_argument("--preview", action="store_true", help="read local data without the UART")
    mode.add_argument("--run", action="store_true", help="update the screen until Ctrl+C")
    parser.add_argument("--wake", action="store_true", help="wake a blank screen once")
    parser.add_argument("--seconds", type=int, default=0, help="run time in seconds, 0 = no limit")
    parser.add_argument("--interval", type=float, default=1.0, help="pause between frames, 0.5–5 s")
    display = parser.add_mutually_exclusive_group()
    display.add_argument("--status", type=Path, help="file with up to three lines of ASCII text")
    display.add_argument("--t3", type=Path, metavar="USERDATA",
                         help="T3 Code status, CPU, RAM and uptime (the ~/.t3/userdata directory)")
    parser.add_argument("--view", type=Path, metavar="FILE",
                        help="with --t3: the view named in this file, needs the views layout on the panel")
    parser.add_argument("--events", action="store_true", help="print panel events")
    parser.add_argument("--quiet", action="store_true", help="only state changes and errors")
    args = parser.parse_args()
    if args.wake and (args.check or args.probe or args.preview):
        parser.error("--wake can only be combined with --run")
    if args.view and not args.t3:
        parser.error("--view requires --t3")
    if not 0.5 <= args.interval <= 5 or args.seconds < 0 or (args.seconds and not args.run):
        parser.error("Check the --interval or --seconds range and the --run mode.")
    if not (args.check or args.probe or args.run or args.wake):
        args.preview = True
    try:
        run(args)
    except KeyboardInterrupt:
        print("\nStopped.")
    except (PanelError, OSError, ValueError, KeyError) as e:
        print(f"AM02 | {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
