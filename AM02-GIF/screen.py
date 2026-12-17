#!/usr/bin/env python3
"""AYANEO AM02 UI 3. Switch the clock view or restore its stock layout."""

import argparse
import contextlib
import datetime
import hashlib
import struct
import sys
import time
import zlib
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import panel as a

CLOCK = "ui/clock_page2.bin"
FIRST = "ui/clock_page.bin"
GIF = "images/xx/am02lab.gif"
SPRITES = "images/xx/am02shift.png"
PREFIX = "/data/app/minipc-screen-launcher/assets/default/raw/"
STOCK = "clock-stock.bin"
MOD = "clock-gif.bin"
VIEWS = "clock-views.bin"
ART = "AM02-home-lab.gif"
SHIFT = "shift.png"
HASH = {
    STOCK: "69c967b6da908d97884460da255e626a8833a3ab2112463f420eef61dc483ee7",
    MOD: "fca0d0be17db65d0f167f5c21368d05b5402e77968dbf45c90efab91049e5c9d",
    VIEWS: "452e3e85cdec7a99cd6662bd223ac89ba361e367ea510dbcb4d9f061fe20634c",
    ART: "d4351d474558b9ad1591f5723876ad39fca28a92a5edb786b761fdf0e4706cc5",
    SHIFT: "2cce53ecfab7da4ed8dc5d996253cad2e6b2934a014f48223cc89824c482bd6a",
}
FIRST_CRC = 0x7EDA04AC
# Earlier view layouts: the chart alone, the chart with the lamp, and all three
# views with other widget names. The last one draws the same frames as VIEWS.
OLD_VIEWS = (0x54B4EBF0, 0x51DDA9F5, 0x5EC58A36)
BLOCK = 4096


def require(valid, reason):
    if not valid:
        raise a.PanelError(reason)


def asset(key):
    data = (BASE / key).read_bytes()
    require(
        hashlib.sha256(data).hexdigest() == HASH[key], f"Unexpected contents of {key}."
    )
    return data


def frame(op, key=None, size=0, crc=0, progress=0):
    b = bytearray(253)
    struct.pack_into("<BII", b, 4, op, size, crc)
    if op == 9:
        require(0 < size <= BLOCK and 0 <= progress <= 100, "Invalid block.")
        struct.pack_into("<f", b, 15, progress)
    elif op == 13:
        require(key is None and size == crc == 0, "Restart takes no parameters.")
    else:
        require(
            (op == 10 and key in (CLOCK, GIF, SPRITES, FIRST))
            or (op == 8 and key in (CLOCK, GIF, SPRITES)),
            "Resource not allowed.",
        )
        name = (PREFIX + key).encode("ascii")
        b[15 : 15 + len(name)] = name
    b[:4] = a.crc(b)
    return bytes(b)


def request(port, tx):
    rx = a.validate(tx, port.transfer(tx))
    require(
        rx[4:12] == struct.pack("<I", tx[4]) + tx[5:9], "Response parameter mismatch."
    )
    return rx


def check(port, key):
    for attempt in range(2):
        time.sleep(0.28)
        try:
            rx = request(port, frame(10, key))
            crc = struct.unpack_from("<I", rx, 12)[0]
            print(f"{key}  CRC32 {crc:08x}", flush=True)
            return crc
        except a.PanelError:
            if attempt:
                raise
            time.sleep(0.65)
            a.identify(port)


def send(port, key, code):
    require(
        (key == CLOCK and code in (STOCK, MOD, VIEWS))
        or (key, code) in ((GIF, ART), (SPRITES, SHIFT)),
        "Not an allowed pair of files.",
    )
    data = asset(code)
    print("Sending", code, flush=True)
    time.sleep(0.25)
    request(port, frame(8, key, size=len(data)))
    time.sleep(0.25)
    for offset in range(0, len(data), BLOCK):
        part = data[offset : offset + BLOCK]
        progress = (offset + len(part)) * 100 / len(data)
        expected = zlib.crc32(part)
        header = frame(9, size=len(part), crc=expected, progress=progress)
        for attempt in range(6):
            request(port, header)
            rx = port.transfer(part)
            require(
                len(rx) == 29 and rx[4:12] == struct.pack("<II", 4, 0),
                "Block not acknowledged.",
            )
            if rx[:4] == struct.pack("<I", expected):
                break
            print("The panel rejected a block, retrying.", offset, flush=True)
            time.sleep(0.4)
        else:
            raise a.PanelError("Too many transmission errors.")
        if offset // BLOCK % 8 == 7 or progress == 100:
            print(f"  {progress:.0f}%", flush=True)
        time.sleep(0.04)
    require(check(port, key) == zlib.crc32(data), "Wrong file checksum after closing.")


def telemetry(mode, metrics):
    require(mode in (0, 1), "Unknown clock.")
    b = bytearray(
        a.telemetry(datetime.datetime.now(), metrics, ["HOME LAB", "NODE 01"])
    )
    b[131] = mode
    b[:4] = a.crc(b)
    return bytes(b)


def show(port, mode, seconds=0):
    end = time.monotonic() + seconds
    last = a.cpu_times()
    frames = 0
    while frames < 3 or time.monotonic() < end:
        time.sleep(0.7 if frames else 0.28)
        m, last = a.measure(last)
        tx = telemetry(mode, m)
        try:
            rx = request(port, tx)
        except a.PanelError:
            time.sleep(0.5)
            a.identify(port)
            time.sleep(0.28)
            rx = request(port, tx)
        version = int.from_bytes(rx[16:20], "little")
        if frames == 0:
            print(
                f"UI {version}   Backlight {rx[28]}   Mode {mode + 1}", flush=True
            )
        require(version == 3, "Different UI version. Stopping.")
        require(rx[28] == 1, "The panel is off. Touch it to wake it.")
        frames += 1
    print(f"Telemetry replies {frames}", flush=True)


def restart_ui(port):
    """Restarts only the panel's graphical program. Writes nothing.

    A file write opens its upgrade page, sometimes several times. That page leaves
    timers behind which open the stats every second until a restart.
    """
    print("Restarting the panel UI.", flush=True)
    time.sleep(0.28)
    try:
        request(port, frame(13))
    except a.PanelError:
        pass  # The panel replies only after the restart, often too late.
    for attempt in range(5):
        time.sleep(2)
        try:
            a.identify(port)
            return
        except a.PanelError:
            if attempt == 4:
                raise


def preflight(port):
    a.identify(port)
    require(
        check(port, FIRST) == FIRST_CRC, "The first clock does not match the UI 3 package."
    )
    clock = check(port, CLOCK)
    image = check(port, GIF)
    return clock, image


def run(port, action, seconds=0):
    if action == "clock":
        a.identify(port)
        show(port, 0, seconds)
        return
    clock, image = preflight(port)
    if action == "status":
        check(port, SPRITES)
        return
    if action == "restart":
        restart_ui(port)
        return
    stock = zlib.crc32(asset(STOCK))
    if action == "gif":
        require(
            clock == zlib.crc32(asset(MOD)) and image == zlib.crc32(asset(ART)),
            "No verified animation on the panel.",
        )
        show(port, 1, seconds)
        return
    require(action in ("install", "views", "restore"), "Unknown action.")
    show(port, 0)
    if action == "restore":
        if clock == stock:
            print("The clock is already the stock one.")
            return
        require(
            clock
            in (0, 0xEA24FCC7, *OLD_VIEWS, zlib.crc32(asset(VIEWS)), *partial(VIEWS)),
            "Unknown clock layout. Not overwriting it.",
        )
        replace_clock(port, STOCK)
        return
    if action == "views":
        views = zlib.crc32(asset(VIEWS))
        require(
            clock in (stock, views, zlib.crc32(asset(MOD)), *OLD_VIEWS, *partial(VIEWS)),
            "The clock differs from the known versions.",
        )
        # The image goes first. The old layout does not use it, so an interruption is harmless.
        sprites = check(port, SPRITES)
        if sprites != zlib.crc32(asset(SHIFT)):
            replace_image(port, SPRITES, SHIFT, sprites)
        if clock == views:
            print("The views layout is already on the panel.")
            return
        replace_clock(port, VIEWS)
        return
    data = asset(ART)
    new = zlib.crc32(asset(MOD))
    require(clock in (stock, new), "The clock differs from the known versions.")
    if clock == new:
        require(
            image == zlib.crc32(data),
            "Restore the stock clock before installing again.",
        )
        print("The files are already on the panel.")
        return
    if image != zlib.crc32(data):
        replace_image(port, GIF, ART, image)
    require(
        check(port, GIF) == zlib.crc32(data) and check(port, CLOCK) == stock,
        "Unexpected resources before the change.",
    )
    replace_clock(port, MOD)


def partial(code):
    """Checksums of a file interrupted at a block boundary."""
    data = asset(code)
    return {zlib.crc32(data[:n]) for n in range(BLOCK, len(data), BLOCK)}


def replace_image(port, key, code, current):
    """Sends the image if the panel lacks it or holds a truncated copy."""
    require(current in (0, *partial(code)), "Unknown image file. Not overwriting it.")
    try:
        send(port, key, code)
    finally:
        show(port, 0)
        restart_ui(port)


def replace_clock(port, code):
    try:
        send(port, CLOCK, code)
    except (a.PanelError, OSError, KeyboardInterrupt):
        # Make sure the clock was not left empty or truncated.
        time.sleep(2)
        a.identify(port)
        status = check(port, CLOCK)
        if status in (0, *partial(code)) and check(port, FIRST) == FIRST_CRC:
            print("Restoring the original after an interrupted write.", flush=True)
            send(port, CLOCK, STOCK)
        if status != zlib.crc32(asset(code)):
            raise
    finally:
        show(port, 0)
        restart_ui(port)


@contextlib.contextmanager
def connect():
    if a.WINDOWS:
        import ctypes

        state = ctypes.windll.kernel32.SetThreadExecutionState
        require(state(0x80000001), "Cannot hold off sleep.")
        try:
            with a.windows_serial(a.windows_target()) as port:
                yield port
        finally:
            state(0x80000000)
    else:
        require(sys.platform.startswith("linux"), "Windows or Linux required.")
        device = a.linux_target()
        a.check_port(device)
        with a.linux_serial(device) as port:
            yield port


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=["test", "status", "gif", "clock", "install", "views", "restore", "restart"],
        nargs="?",
        default="test",
    )
    parser.add_argument(
        "--seconds",
        type=int,
        default=0,
        help="How long to send metrics for gif or clock, up to 3600",
    )
    arg = parser.parse_args()
    require(0 <= arg.seconds <= 3600, "Time out of range.")
    if arg.action == "test":
        for k in HASH:
            data = asset(k)
            print(f"{k}  {len(data)} B  CRC32 {zlib.crc32(data):08x}")
        print("Files are valid. No port was opened.")
        return
    with connect() as port:
        run(port, arg.action, arg.seconds)


if __name__ == "__main__":
    try:
        main()
    except (OSError, a.PanelError) as err:
        print("Stopped.", err, file=sys.stderr)
        sys.exit(1)
