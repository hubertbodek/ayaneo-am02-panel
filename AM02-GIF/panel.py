# AM02 UART, Python 3.9+. https://github.com/hubertbodek/ayaneo-am02-panel/tree/890529b
import contextlib
import os
import re
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

PROBE = bytes.fromhex("51 8f 5a 69 01") + bytes(248)
WINDOWS = sys.platform == "win32"


class PanelError(Exception):
    pass


def crc(frame):
    return struct.pack("<I", zlib.crc32(frame[4:]))


def telemetry(now, m, labels=()):
    """Pozycje od początku całej ramki. Pola bez pomiarów pozostają zerowe."""
    b = bytearray(253)
    b[4] = 2
    for start, device in ((33, "cpu"), (49, "gpu")):
        struct.pack_into(
            "<ffII",
            b,
            start,
            m.get(device, 0),
            m.get(device + "_w", 0),
            m.get(device + "_c", 0),
            m.get(device + "_mhz", 0),
        )
    struct.pack_into("<II", b, 65, m["used"], m["total"])
    struct.pack_into("<I", b, 81, m.get("rpm", 0))
    struct.pack_into("<ff", b, 105, m.get("tdp", 0), m.get("fps", 0))
    b[121] = 1  # English
    struct.pack_into(
        "<H6B",
        b,
        123,
        now.year,
        now.month,
        now.day,
        now.isoweekday() % 7,
        now.hour,
        now.minute,
        now.second,
    )
    b[132] = 1  # 24 h
    # W kolejności składania labText przez aplikację ARM v3.
    for offset, limit, line in zip(
        (149, 165, 209, 221, 197), (15, 15, 11, 11, 11), labels
    ):
        raw = re.sub(r"[^ -~]", "?", line)[:limit].encode("ascii")
        b[offset : offset + len(raw)] = raw
    b[:4] = crc(b)
    return bytes(b)


def validate(tx, rx):
    if len(rx) != 29 or rx[:4] != crc(tx) or rx[4] != tx[4]:
        raise PanelError(f"Niepoprawna odpowiedź panelu ({len(rx)} B).")
    if tx == PROBE and rx[:5] != PROBE[:5]:
        raise PanelError("Nie rozpoznano AM02.")
    return rx


def identify(port):
    reply = port.transfer(PROBE)
    # Linux na AM02 potrafi zwrócić 29 zer tuż po otwarciu ttyS0.
    if sys.platform.startswith("linux") and reply == bytes(29):
        time.sleep(0.6)
        reply = port.transfer(PROBE)
    return validate(PROBE, reply)


def linux_target(root=Path("/sys")):
    def read(path):
        return (root / path).read_text().strip()

    if read("class/dmi/id/sys_vendor").upper() != "AYANEO" or not (
        read("class/dmi/id/product_name").upper().endswith("RETRO MINI PC AM02")
        or read("class/dmi/id/board_name").upper() == "AM02"
    ):
        raise PanelError("Model komputera nie pasuje do AYANEO AM02.")
    found = []
    for p in (root / "class/tty").glob("ttyS[0-9]*/port"):
        try:
            if int(read(p), 0) == 0x3F8 and int(read(p.parent / "type"), 0) > 0:
                found.append(p.parent)
        except (OSError, ValueError):
            continue
    if len(found) != 1:
        raise PanelError(
            "Brak jednoznacznego aktywnego UART 0x3F8. Sprawdź instrukcję."
        )
    tty = found[0]
    if (
        read(tty / "console") != "N"
        or tty.name in read("class/tty/console/active").split()
    ):
        raise PanelError(f"{tty.name} jest konsolą systemową. Przerywam.")
    return "/dev/" + tty.name


def windows_target():
    import winreg

    def val(path, key):
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
            return winreg.QueryValueEx(k, key)[0]

    bios = r"HARDWARE\DESCRIPTION\System\BIOS"
    if (
        val(bios, "SystemManufacturer").upper() != "AYANEO"
        or val(bios, "BaseBoardProduct").upper() != "AM02"
        or val(
            r"SYSTEM\CurrentControlSet\Enum\ACPI\PNP0500\1\Device Parameters",
            "PortName",
        )
        != "COM1"
        or val(r"HARDWARE\DEVICEMAP\SERIALCOMM", r"\Device\Serial0") != "COM1"
    ):
        raise PanelError("Nie rozpoznano płyty AM02 z fabrycznym COM1.")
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
                deadline = time.monotonic() + 3.5

                def wait(writing):
                    remaining = deadline - time.monotonic()
                    r = [] if writing else [fd]
                    w = [fd] if writing else []
                    if remaining <= 0 or not any(select.select(r, w, [], remaining)):
                        raise PanelError("Brak odpowiedzi UART.")

                t.tcflush(fd, t.TCIFLUSH)
                sent = 0
                while sent < len(tx):
                    wait(True)
                    n = os.write(fd, tx[sent:])
                    if not n:
                        raise PanelError("Niepełny zapis.")
                    sent += n
                rx = bytearray()
                while len(rx) < 29:
                    wait(False)
                    chunk = os.read(fd, 29 - len(rx))
                    if not chunk:
                        raise PanelError("Port zamknięty.")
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
    k.CreateFileW.argtypes = [
        w.LPCWSTR,
        w.DWORD,
        w.DWORD,
        c.c_void_p,
        w.DWORD,
        w.DWORD,
        w.HANDLE,
    ]
    k.CreateFileW.restype = w.HANDLE
    h = w.HANDLE(k.CreateFileW(device, 0xC0000000, 0, None, 3, 0, None))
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
        timeout = (w.DWORD * 5)(0, 0, 3500, 0, 2500)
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
                    raise PanelError("Niepełny zapis.")
                ok(k.ReadFile(h, rx, len(rx), c.byref(n), None))
                return rx.raw[: n.value]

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
        if not c.windll.kernel32.GetSystemTimes(
            c.byref(idle), c.byref(kernel), c.byref(user)
        ):
            raise c.WinError()
        return idle.value, kernel.value + user.value
    with open("/proc/stat") as fp:
        ticks = list(map(int, fp.readline().split()[1:9]))
    return ticks[3] + ticks[4], sum(ticks)


def memory():
    if WINDOWS:
        import ctypes as c

        data = (c.c_uint64 * 8)()
        data[0] = 64
        if not c.windll.kernel32.GlobalMemoryStatusEx(c.byref(data)):
            raise c.WinError()
        total, available = data[1], data[2]
    else:
        info = {
            line.split(":")[0]: int(line.split()[1]) * 1024
            for line in Path("/proc/meminfo").read_text().splitlines()
        }
        total, available = info["MemTotal"], info["MemAvailable"]
    return (total - available) >> 30, total >> 30


def number(path, scale, limit):
    try:
        n = int(path.read_text().strip()) // scale
        return n if 0 <= n <= limit else 0
    except (OSError, ValueError):
        return 0


def sensors(root=Path("/sys")):
    mhz = [
        number(p, 1000, 9000)
        for p in (root / "devices/system/cpu/cpufreq").glob("policy*/scaling_cur_freq")
    ]
    m = {"cpu_mhz": round(sum(mhz) / max(1, len(mhz)))}
    for dev in (root / "class/hwmon").glob("hwmon*"):
        try:
            name = (dev / "name").read_text().strip()
        except OSError:
            continue
        if name == "k10temp":
            m["cpu_c"] = number(dev / "temp1_input", 1000, 125)
        if name == "amdgpu":
            m["gpu_c"] = number(dev / "temp1_input", 1000, 125)
            m["gpu"] = number(dev / "device/gpu_busy_percent", 1, 100)
            m["gpu_mhz"] = number(dev / "freq1_input", 1000000, 5000)
    return m


def measure(last):
    current = cpu_times()
    idle, total = (a - b for a, b in zip(current, last))
    usage = (100.0 * (total - idle) / total) if total > 0 else 0
    used, ram = memory()
    m = {"cpu": min(100, max(0, usage)), "used": used, "total": ram}
    if not WINDOWS:
        m.update(sensors())
    return m, current


def check_port(device):

    import stat

    tty = Path(device).name
    if not stat.S_ISCHR(os.stat(device).st_mode):
        raise PanelError("To nie jest urządzenie znakowe.")
    service = Path("/usr/bin/systemctl")
    if service.is_file() and Path("/run/systemd/system").is_dir():
        res = subprocess.run(
            [str(service), "is-active", "--quiet", "serial-getty@" + tty + ".service"],
            timeout=4,
            check=False,
        )
        if res.returncode not in (3, 4):
            raise PanelError(
                f"Na {device} działa konsola serial-getty lub nie można sprawdzić jej stanu. Port pozostał zamknięty."
            )
    fuser = Path("/usr/bin/fuser")
    if fuser.is_file():
        res = subprocess.run([str(fuser), "-s", device], timeout=4, check=False)
        if res.returncode != 1:
            raise PanelError(
                "Port jest w użyciu albo nie można potwierdzić jego dostępności."
            )
