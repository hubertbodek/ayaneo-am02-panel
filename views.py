#!/usr/bin/env python3
"""Registry of AM02 screen views and the switch between them.

The AM02-GIF/clock-views.bin layout holds every view at once. The frame type
decides which one is visible, so switching writes nothing to the panel.

A new view is a module with frames(state, now) and notice(text, now), an entry
in VIEWS, and code that draws its frame in AM02-GIF/research/build-views.py.
"""
import argparse
import os
from pathlib import Path
import sys

# With -I the script directory is not added to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import view_day
import view_shift
import view_signal

VIEWS = {
    "day": (view_day, "chart of agent work over the last six hours"),
    "signal": (view_signal, "the whole screen as a lamp: running, ready, waiting"),
    "shift": (view_shift, "a fox, a frog and an owl at their desks"),
}
DEFAULT = "day"
CHOICE = Path.home() / ".config/am02/view"


def chosen(path):
    """View name from the file. A missing file or unknown name means the default view."""
    try:
        with open(path, encoding="utf-8", errors="replace") as file:
            name = file.read(64).strip()
    except OSError:
        name = ""
    return name if name in VIEWS else DEFAULT


def choose(name, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(path.name + ".new")
    fresh.write_text(name + "\n", encoding="utf-8")
    os.replace(fresh, path)


def main(argv=None, path=CHOICE):
    parser = argparse.ArgumentParser(description="Choose the AM02 screen view.")
    parser.add_argument("view", nargs="?", choices=VIEWS, help="omit to list the views")
    name = parser.parse_args(argv).view
    if name:
        choose(name, path)
        print(f"Selected {name}. The screen will change within a few seconds.")
        return
    for key, (_, text) in VIEWS.items():
        print("*" if key == chosen(path) else " ", f"{key:8}", text)


if __name__ == "__main__":
    main()
