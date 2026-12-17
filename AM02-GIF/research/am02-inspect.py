#!/usr/bin/env python3
"""Offline inventory for the AYANEO AM02 AWTK release tree. Read-only.

Usage: python3 am02-inspect.py PATH_TO_EXTRACTED_RELEASE [--json]
This file neither executes the launcher nor accesses any serial device.
"""

import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

MAGIC = b"\x12\x12\x22\x11"
DESC = struct.Struct("<32siiii")


def decode(raw):
    """AM02 widget records. Keep all properties, in order, even duplicate keys."""
    if raw[:4] != MAGIC:
        raise ValueError("unrecognized AWTK header")
    pos = 4

    def cstring():
        nonlocal pos
        end = raw.index(b"\0", pos)
        value = raw[pos:end].decode("utf-8")
        pos = end + 1
        return value

    def widget(depth=0):
        nonlocal pos
        if depth > 64 or pos + DESC.size > len(raw):
            raise ValueError("invalid depth or short widget descriptor")
        tag, x, y, w, h = DESC.unpack_from(raw, pos)
        kind = tag.split(b"\0", 1)[0].decode("ascii")
        if not kind or tag != kind.encode().ljust(32, b"\0"):
            raise ValueError("invalid widget type")
        pos += DESC.size
        props, children = [], []
        while key := cstring():
            props.append([key, cstring()])
        while pos < len(raw) and raw[pos]:
            children.append(widget(depth + 1))
        if pos >= len(raw):
            raise ValueError("unterminated widget")
        pos += 1
        return {
            "type": kind,
            "rect": [x, y, w, h],
            "props": props,
            "children": children,
        }

    tree = widget()
    if pos != len(raw):
        raise ValueError("unexpected trailing data")
    return tree


def encode(tree):
    """Reconstruct in memory to ensure no layout information was lost."""

    def part(node):
        desc = DESC.pack(node["type"].encode("ascii"), *node["rect"])
        attrs = b"".join(
            s.encode("utf-8") + b"\0" for pair in node["props"] for s in pair
        )
        children = b"".join(part(child) for child in node["children"])
        return desc + attrs + b"\0" + children + b"\0"

    return MAGIC + part(tree)


def walk(node):
    yield node
    for child in node["children"]:
        yield from walk(child)


def inventory(root):
    root = root.resolve(strict=True)
    results = {"layouts": {}, "gifs": {}}
    for path in sorted(root.glob("assets/*/raw/ui/*.bin")):
        if path.stat().st_size > 1_000_000:
            raise ValueError(f"oversized layout {path.name}")
        raw = path.read_bytes()
        tree = decode(raw)
        if encode(tree) != raw:
            raise ValueError(f"round-trip failed for {path.name}")
        results["layouts"][path.relative_to(root).as_posix()] = tree
    if not results["layouts"]:
        raise ValueError("point to the release directory containing assets/")
    for path in sorted(root.glob("assets/*/raw/images/*/*.gif")):
        with path.open("rb") as f:
            header = f.read(10)
        if header[:6] not in (b"GIF87a", b"GIF89a") or len(header) != 10:
            raise ValueError(f"invalid GIF header {path.name}")
        width, height = struct.unpack_from("<HH", header, 6)
        results["gifs"][path.relative_to(root).as_posix()] = [
            width,
            height,
            path.stat().st_size,
        ]
    launcher = root / "bin/minipc-screen-launcher"
    if launcher.is_file():
        with launcher.open("rb") as f:
            digest = hashlib.sha256()
            for chunk in iter(lambda: f.read(65536), b""):
                digest.update(chunk)
        results["launcher_sha256"] = digest.hexdigest()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument(
        "--json", action="store_true", help="print complete widget trees"
    )
    args = parser.parse_args()
    try:
        info = inventory(args.release)
    except (OSError, ValueError, struct.error) as error:
        print("STOP |", error, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(info, indent=2))
    else:
        print("Launcher SHA-256", info.get("launcher_sha256", "-"))
        for path, tree in info["layouts"].items():
            widgets = list(walk(tree))
            print(f"OK {path}  {len(widgets)} widgets")
            for node in widgets:
                name = dict(node["props"]).get("name")
                if name in ("labText", "gif"):
                    print(f"   {name} | x, y, w, h = {node['rect']}")
        for path, (w, h, size) in info["gifs"].items():
            print(f"{path}  {w} x {h}  {size} B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
