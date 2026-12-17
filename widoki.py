#!/usr/bin/env python3
"""Baza widoków ekraniku AM02 i przełącznik między nimi.

Układ AM02-GIF/clock-widoki.bin zawiera wszystkie widoki naraz. O tym, który
widać, decyduje typ ramki, więc przełączenie niczego nie zapisuje na panelu.

Nowy widok to moduł z funkcjami frames(state, now) i notice(text, now), wpis
w WIDOKI oraz rysowanie jego ramki w AM02-GIF/badania/build-widoki.py.
"""
import argparse
import os
from pathlib import Path
import sys

# Przy -I katalog skryptu nie trafia do sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import doba
import sygnal
import zmiana

WIDOKI = {
    "doba": (doba, "wykres pracy agentów z ostatnich sześciu godzin"),
    "sygnal": (sygnal, "cały ekran jako lampka: w toku, gotowe, czeka"),
    "zmiana": (zmiana, "lis, żaba i sowa przy biurkach"),
}
DOMYSLNY = "doba"
WYBOR = Path.home() / ".config/am02/widok"


def chosen(path):
    """Nazwa widoku z pliku. Brak pliku lub obca nazwa oznacza widok domyślny."""
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            name = file.read(64).strip()
    except OSError:
        name = ""
    return name if name in WIDOKI else DOMYSLNY


def choose(name, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(path.name + ".nowy")
    fresh.write_text(name + "\n", encoding="utf-8")
    os.replace(fresh, path)


def main(argv=None, path=WYBOR):
    parser = argparse.ArgumentParser(description="Wybiera widok ekraniku AM02.")
    parser.add_argument("widok", nargs="?", choices=WIDOKI, help="bez nazwy pokazuje listę")
    name = parser.parse_args(argv).widok
    if name:
        choose(name, path)
        print(f"Wybrano {name}. Ekranik zmieni się w ciągu kilku sekund.")
        return
    for key, (_, text) in WIDOKI.items():
        print("*" if key == chosen(path) else " ", f"{key:8}", text)


if __name__ == "__main__":
    main()
