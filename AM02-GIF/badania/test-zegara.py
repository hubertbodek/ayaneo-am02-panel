"""Verify the AM02 UI 3 secondary-clock layout using the vendor ARM UI reader offline."""

import runpy
from hashlib import sha256
from pathlib import Path
from struct import pack, unpack

from elftools.elf.elffile import ELFFile
from unicorn import (
    UC_ARCH_ARM,
    UC_HOOK_CODE,
    UC_MODE_ARM,
    UC_PROT_EXEC,
    UC_PROT_READ,
    UC_PROT_WRITE,
    Uc,
)
from unicorn.arm_const import UC_ARM_REG_LR as LR
from unicorn.arm_const import UC_ARM_REG_PC as PC
from unicorn.arm_const import UC_ARM_REG_R0 as R0
from unicorn.arm_const import UC_ARM_REG_R1 as R1
from unicorn.arm_const import UC_ARM_REG_R2 as R2
from unicorn.arm_const import UC_ARM_REG_R3 as R3
from unicorn.arm_const import UC_ARM_REG_SP as SP


def parse_arm(root, raw):
    u = Uc(UC_ARCH_ARM, UC_MODE_ARM)

    # No OS and no virtual peripherals. Only map the two file readers and intercept UI construction.
    def maplib(file, sha, base, code):
        if sha256(file.read_bytes()).hexdigest() != sha:
            raise ValueError("library version")
        u.mem_map(base + 0x1000, 0x400000, UC_PROT_READ)
        with file.open("rb") as f:
            elf = ELFFile(f)
            for seg in elf.iter_segments():
                if seg["p_type"] == "PT_LOAD":
                    a = seg["p_vaddr"]
                    blob = seg.data()
                    skip = max(0, 0x1000 - a)
                    u.mem_write(base + a + skip, blob[skip:])
        for addr, n in code:
            u.mem_protect(base + addr, n, UC_PROT_READ | UC_PROT_EXEC)

    lib = root / "bin"
    bias = 0x500000
    maplib(
        lib / "libawtk.so",
        "fc1b8ed766675b4d9c0f53ca5c9f58dea1e52b2b7721dcea118912b57999c72b",
        0,
        [(0x63000, 0xD000), (0x10F000, 0x1000)],
    )
    maplib(
        lib / "libtkc.so",
        "d508221120d00dd48aa0de3283a6dd8dbb003b1305ae6b3b789abd3a2e724f4d",
        bias,
        [(0x2A000, 0x6000), (0x69000, 0x2000)],
    )
    ctx = 0xA00000
    ui = ctx + 0x1000
    builder = ctx + 0x800
    done = 0x410000
    u.mem_map(ctx, 0x20000, UC_PROT_READ | UC_PROT_WRITE)
    u.mem_write(ui, raw)
    for reg, v in [
        (SP, ctx + 0x1FFF0),
        (LR, done),
        (R0, ctx),
        (R1, ui),
        (R2, len(raw)),
        (R3, builder),
    ]:
        u.reg_write(reg, v)

    def string(addr):
        if not ui <= addr < ui + len(raw):
            raise ValueError("bad string offset")
        return (
            bytes(u.mem_read(addr, ui + len(raw) - addr))
            .split(b"\0")[0]
            .decode("utf-8")
        )

    rb = {
        0x65F50: 0x6953C,
        0x68104: 0x69988,
        0x65854: 0x69E68,
        0x6E890: 0x69F68,
        0x6ED1C: 0x695C0,
        0x673A8: 0x6A040,
        0x694B4: 0x697B4,
    }
    stack = []
    roots = []
    events = []

    def hook(uc, addr, n, user):
        if addr in rb:
            uc.reg_write(PC, bias + rb[addr])
            return
        a, b, c = (uc.reg_read(r) for r in (R0, R1, R2))
        result = 0
        if addr == bias + 0x2B844:
            uc.mem_write(a, bytes(uc.mem_read(b, c)))
            result = a
        elif addr == bias + 0x2E4B4:
            result = len(bytes(uc.mem_read(a, b)).split(b"\0")[0])
        elif addr == 0x6DD74:
            kind, x, y, w, h = unpack("<32siiii", uc.mem_read(b, 48))
            node = {
                "type": kind.split(b"\0")[0].decode("ascii"),
                "rect": [x, y, w, h],
                "props": [],
                "children": [],
            }
            (stack[-1]["children"] if stack else roots).append(node)
            stack.append(node)
        elif addr == 0x6D690:
            stack[-1]["props"].append([string(b), string(c)])
        elif addr == 0x6466C:
            stack.pop()
        elif addr in (0x6C4F0, 0x65FEC, 0x6E140):
            events.append(addr)
        else:
            raise ValueError(f"Unexpected emulator call {addr:x}")
        uc.mem_write(builder + 32, pack("<I", int(bool(stack))))
        uc.reg_write(R0, result)
        uc.reg_write(PC, uc.reg_read(LR))

    for start, end in ((0x63788, 0x6EFF7), (bias + 0x2AEE8, bias + 0x2FEFF)):
        u.hook_add(UC_HOOK_CODE, hook, begin=start, end=end)
    u.emu_start(0x10F154, done, timeout=2000000)
    # The ARM reader exits at cursor+1 == capacity, leaving the root to ui_builder_on_end.
    assert (
        u.reg_read(PC) == done
        and u.reg_read(R0) == 0
        and len(roots) == 1
        and stack == roots
    )
    assert events[0] == 0x6C4F0 and events[-1] == 0x6E140
    return roots[0]


def build(root, codec):
    raw = (root / "assets/default/raw/ui/clock_page2.bin").read_bytes()
    if (
        sha256(raw).hexdigest()
        != "69c967b6da908d97884460da255e626a8833a3ab2112463f420eef61dc483ee7"
    ):
        raise ValueError("Not the expected stock clock")
    original = codec["decode"](raw)
    assert original == parse_arm(root, raw)
    tree = codec["decode"](raw)
    gesture = tree["children"][0]
    view = gesture["children"][0]
    assert gesture["type"] == "gesture" and view["type"] == "view"
    # Full size, opaque last child. Keep all labels and leave pointer events to the gesture container.
    view["children"].append(
        {
            "type": "gif",
            "rect": [0, 0, 960, 400],
            "props": [
                ["name", "homelab"],
                ["sensitive", "false"],
                ["scale_x", "1"],
                ["scale_y", "1"],
                ["loop", "2147483647"],
                ["image", "am02lab"],
            ],
            "children": [],
        }
    )
    out = codec["encode"](tree)
    assert codec["decode"](out) == tree
    parsed = parse_arm(root, out)
    assert parsed == tree
    added = parsed["children"][0]["children"][0]["children"].pop()
    assert parsed == original and codec["encode"](parsed) == raw
    print(
        "ARM UI reader accepted stock and new layout. Restored stock byte-for-byte in RAM.",
        added,
    )
    return out


if __name__ == "__main__":
    import sys

    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("python test-zegara.py <folder containing release/>")
    here = Path(__file__).resolve().parent
    root = Path(sys.argv[1]) / "release"
    codec = runpy.run_path(str(here / "am02-inspect.py"))
    data = build(root, codec)
    assert data == (here.parent / "clock-gif.bin").read_bytes()
    assert (root / "assets/default/raw/ui/clock_page2.bin").read_bytes() == (
        here.parent / "clock-stock.bin"
    ).read_bytes()
    print(len(data), sha256(data).hexdigest())
