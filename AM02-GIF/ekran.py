#!/usr/bin/env python3
"""AYANEO AM02 UI 3. Zmiana widoku zegara lub przywrócenie jego fabrycznego układu."""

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
SPRITES = "images/xx/am02zmiana.png"
PREFIX = "/data/app/minipc-screen-launcher/assets/default/raw/"
STOCK = "clock-stock.bin"
MOD = "clock-gif.bin"
WIDOKI = "clock-widoki.bin"
ART = "AM02-home-lab.gif"
ZMIANA = "zmiana.png"
HASH = {
    STOCK: "69c967b6da908d97884460da255e626a8833a3ab2112463f420eef61dc483ee7",
    MOD: "fca0d0be17db65d0f167f5c21368d05b5402e77968dbf45c90efab91049e5c9d",
    WIDOKI: "89956925d1083e136bee404d54dbffd710cc4297eea42f0161cf04ad5a0f2890",
    ART: "d4351d474558b9ad1591f5723876ad39fca28a92a5edb786b761fdf0e4706cc5",
    ZMIANA: "2cce53ecfab7da4ed8dc5d996253cad2e6b2934a014f48223cc89824c482bd6a",
}
FIRST_CRC = 0x7EDA04AC
# Wcześniejsze układy widoków: sam wykres, potem Doba z Sygnałem.
OLD_VIEWS = (0x54B4EBF0, 0x51DDA9F5)
BLOCK = 4096


def require(valid, reason):
    if not valid:
        raise a.PanelError(reason)


def asset(key):
    data = (BASE / key).read_bytes()
    require(
        hashlib.sha256(data).hexdigest() == HASH[key], f"Inna zawartość pliku {key}."
    )
    return data


def frame(op, key=None, size=0, crc=0, progress=0):
    b = bytearray(253)
    struct.pack_into("<BII", b, 4, op, size, crc)
    if op == 9:
        require(0 < size <= BLOCK and 0 <= progress <= 100, "Niepoprawny blok.")
        struct.pack_into("<f", b, 15, progress)
    elif op == 13:
        require(key is None and size == crc == 0, "Restart nie ma parametrów.")
    else:
        require(
            (op == 10 and key in (CLOCK, GIF, SPRITES, FIRST))
            or (op == 8 and key in (CLOCK, GIF, SPRITES)),
            "Niedozwolony zasób.",
        )
        name = (PREFIX + key).encode("ascii")
        b[15 : 15 + len(name)] = name
    b[:4] = a.crc(b)
    return bytes(b)


def request(port, tx):
    rx = a.validate(tx, port.transfer(tx))
    require(
        rx[4:12] == struct.pack("<I", tx[4]) + tx[5:9], "Niezgodny parametr odpowiedzi."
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
        (key == CLOCK and code in (STOCK, MOD, WIDOKI))
        or (key, code) in ((GIF, ART), (SPRITES, ZMIANA)),
        "Brak dozwolonej pary plików.",
    )
    data = asset(code)
    print("Wysyłam", code, flush=True)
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
                "Brak potwierdzenia bloku.",
            )
            if rx[:4] == struct.pack("<I", expected):
                break
            print("Panel odrzucił blok, ponawiam.", offset, flush=True)
            time.sleep(0.4)
        else:
            raise a.PanelError("Zbyt wiele błędów transmisji.")
        if offset // BLOCK % 8 == 7 or progress == 100:
            print(f"  {progress:.0f}%", flush=True)
        time.sleep(0.04)
    require(check(port, key) == zlib.crc32(data), "Błędna suma pliku po zamknięciu.")


def telemetry(mode, metrics):
    require(mode in (0, 1), "Nieznany zegar.")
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
                f"UI {version}   Podświetlenie {rx[28]}   Tryb {mode + 1}", flush=True
            )
        require(version == 3, "Inna wersja UI. Przerywam.")
        require(rx[28] == 1, "Dotknij wygaszonego panelu, by go obudzić.")
        frames += 1
    print(f"Potwierdzenia telemetrii {frames}", flush=True)


def restart_ui(port):
    """Restartuje sam program graficzny panelu. Niczego nie zapisuje.

    Zapis pliku otwiera w nim stronę aktualizacji, czasem kilka razy. Zostają
    po niej liczniki, które co sekundę otwierają statystyki, aż do restartu.
    """
    print("Uruchamiam ponownie interfejs panelu.", flush=True)
    time.sleep(0.28)
    try:
        request(port, frame(13))
    except a.PanelError:
        pass  # Panel odpowiada dopiero po restarcie, często za późno.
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
        check(port, FIRST) == FIRST_CRC, "Pierwszy zegar nie odpowiada pakietowi UI 3."
    )
    clock = check(port, CLOCK)
    image = check(port, GIF)
    return clock, image


def run(port, action, seconds=0):
    if action == "zegar":
        a.identify(port)
        show(port, 0, seconds)
        return
    clock, image = preflight(port)
    if action == "stan":
        check(port, SPRITES)
        return
    if action == "restart":
        restart_ui(port)
        return
    stock = zlib.crc32(asset(STOCK))
    if action == "gif":
        require(
            clock == zlib.crc32(asset(MOD)) and image == zlib.crc32(asset(ART)),
            "Brak zweryfikowanej animacji.",
        )
        show(port, 1, seconds)
        return
    require(action in ("wgraj", "widoki", "przywroc"), "Nieznana operacja.")
    show(port, 0)
    if action == "przywroc":
        if clock == stock:
            print("Zegar jest już fabryczny.")
            return
        require(
            clock
            in (0, 0xEA24FCC7, *OLD_VIEWS, zlib.crc32(asset(WIDOKI)), *partial(WIDOKI)),
            "Inny układ zegara. Nie nadpisuję go.",
        )
        replace_clock(port, STOCK)
        return
    if action == "widoki":
        views = zlib.crc32(asset(WIDOKI))
        require(
            clock in (stock, views, zlib.crc32(asset(MOD)), *OLD_VIEWS, *partial(WIDOKI)),
            "Zegar różni się od znanych wersji.",
        )
        # Najpierw obrazek. Stary układ go nie używa, więc przerwa nie szkodzi.
        sprites = check(port, SPRITES)
        if sprites != zlib.crc32(asset(ZMIANA)):
            replace_image(port, SPRITES, ZMIANA, sprites)
        if clock == views:
            print("Układ widoków jest już na panelu.")
            return
        replace_clock(port, WIDOKI)
        return
    data = asset(ART)
    new = zlib.crc32(asset(MOD))
    require(clock in (stock, new), "Zegar różni się od znanych wersji.")
    if clock == new:
        require(
            image == zlib.crc32(data),
            "Wróć do fabrycznego zegara przed ponowną instalacją.",
        )
        print("Pliki już są na panelu.")
        return
    if image != zlib.crc32(data):
        replace_image(port, GIF, ART, image)
    require(
        check(port, GIF) == zlib.crc32(data) and check(port, CLOCK) == stock,
        "Niewłaściwe zasoby przed zmianą.",
    )
    replace_clock(port, MOD)


def partial(code):
    """Sumy układu przerwanego na granicy bloku."""
    data = asset(code)
    return {zlib.crc32(data[:n]) for n in range(BLOCK, len(data), BLOCK)}


def replace_image(port, key, code, current):
    """Wysyła obrazek, jeśli na panelu go nie ma albo jest ucięty."""
    require(current in (0, *partial(code)), "Obcy plik graficzny. Nie nadpisuję go.")
    try:
        send(port, key, code)
    finally:
        show(port, 0)
        restart_ui(port)


def replace_clock(port, code):
    try:
        send(port, CLOCK, code)
    except (a.PanelError, OSError, KeyboardInterrupt):
        # Upewnij się, że zegar nie został pusty ani ucięty.
        time.sleep(2)
        a.identify(port)
        status = check(port, CLOCK)
        if status in (0, *partial(code)) and check(port, FIRST) == FIRST_CRC:
            print("Odtwarzam oryginał po przerwanym zapisie.", flush=True)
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
        require(state(0x80000001), "Nie można wstrzymać usypiania.")
        try:
            with a.windows_serial(a.windows_target()) as port:
                yield port
        finally:
            state(0x80000000)
    else:
        require(sys.platform.startswith("linux"), "Wymagany Windows lub Linux.")
        device = a.linux_target()
        a.check_port(device)
        with a.linux_serial(device) as port:
            yield port


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=["test", "stan", "gif", "zegar", "wgraj", "widoki", "przywroc", "restart"],
        nargs="?",
        default="test",
    )
    parser.add_argument(
        "--sekundy",
        type=int,
        default=0,
        help="Czas podawania statystyk dla gif lub zegar, maks. 3600",
    )
    arg = parser.parse_args()
    require(0 <= arg.sekundy <= 3600, "Czas poza zakresem.")
    if arg.action == "test":
        for k in HASH:
            data = asset(k)
            print(f"{k}  {len(data)} B  CRC32 {zlib.crc32(data):08x}")
        print("Pliki poprawne. Nie otwierano portu.")
        return
    with connect() as port:
        run(port, arg.action, arg.sekundy)


if __name__ == "__main__":
    try:
        main()
    except (OSError, a.PanelError) as err:
        print("Przerwano.", err, file=sys.stderr)
        sys.exit(1)
