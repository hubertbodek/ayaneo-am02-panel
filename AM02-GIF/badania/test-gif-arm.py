"""Replay a GIF in a CPU emulator using only the file decoder from this AM02 package.
Guest code runs without system calls, hardware, network or filesystem access.
C library operations are simulated in memory. Confirm pixels and delays independently.
"""

import hashlib
import struct
from pathlib import Path

from elftools.elf.elffile import ELFFile
from PIL import Image, ImageSequence
from unicorn import (
    UC_ARCH_ARM,
    UC_HOOK_CODE,
    UC_MODE_ARM,
    UC_PROT_EXEC,
    UC_PROT_READ,
    UC_PROT_WRITE,
    Uc,
)
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)


def test(lib, source):
    if not __debug__:
        raise RuntimeError("Run without -O so validation is enabled")
    if Path(source).stat().st_size > 1_000_000:
        raise ValueError("Choose a GIF up to 1 MB")
    raw = Path(source).read_bytes()
    if raw[6:10] != struct.pack("<HH", 960, 400):
        raise ValueError("Expected 960 x 400")
    if Path(lib).stat().st_size != 17453372:
        raise ValueError("Expected the AM02 UI v3 libawtk.so")
    if not raw.startswith((b"GIF89a", b"GIF87a")) or len(raw) > 1_000_000:
        raise ValueError("GIF size or format")
    if (
        hashlib.sha256(Path(lib).read_bytes()).hexdigest()
        != "fc1b8ed766675b4d9c0f53ca5c9f58dea1e52b2b7721dcea118912b57999c72b"
    ):
        raise ValueError("different decoder version")
    u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    # Memory-only input, outputs and emulated stack are separate from ARM code.
    ctx = 0x500000
    blob = 0x600000
    end = 0x410000
    sp = 0x9FFF00
    heap = 0xA00000
    u.mem_map(0x1000, 0x400000, UC_PROT_READ)
    with Path(lib).open("rb") as f:
        elf = ELFFile(f)
        for seg in elf.iter_segments():
            if seg["p_type"] == "PT_LOAD":
                offset = seg["p_vaddr"]
                data = seg.data()
                skip = max(0, 0x1000 - offset)
                u.mem_write(offset + skip, data[skip:])
    u.mem_protect(0x63000, 0xD000, UC_PROT_READ | UC_PROT_EXEC)
    u.mem_protect(0x149000, 0x7000, UC_PROT_READ | UC_PROT_EXEC)
    u.mem_map(ctx, 0x500000, UC_PROT_READ | UC_PROT_WRITE)
    u.mem_map(heap, 0x6000000, UC_PROT_READ | UC_PROT_WRITE)
    u.mem_write(blob, raw)
    u.mem_write(
        ctx + 0xA8, struct.pack("<4I", blob, blob + len(raw), blob, blob + len(raw))
    )
    u.mem_write(sp, struct.pack("<2I", ctx + 272, ctx + 276))

    allocs = {}

    def alloc(size):
        nonlocal heap
        assert 0 < size <= 30000000
        slot = heap
        heap += (size + 15) & ~15
        allocs[slot] = size
        return slot

    def shim(uc, addr, size, unused):
        a, b, c = (
            uc.reg_read(i) for i in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2)
        )
        # Addresses refer to PLT entries of the exact, hash-checked library.
        # tk_alloc, tk_realloc, memset, memcpy and tk_free are the only stubs.
        if addr == 0x66634:
            a = alloc(a)
        elif addr == 0x66898:
            if b > 1024 * 1024:
                assert a >= 0xA00000 and b < 25000000
                if allocs[a] < b:
                    slot = alloc(25000000)
                    uc.mem_write(slot, bytes(uc.mem_read(a, allocs[a])))
                    a = slot
            else:
                slot = alloc(b)
                uc.mem_write(slot, bytes(uc.mem_read(a, min(allocs[a], b))))
                a = slot
        elif addr == 0x68140:
            assert c < 30000000
            if c:
                uc.mem_write(a, bytes([b & 255]) * c)
        elif addr == 0x6AAEC:
            assert c < 30000000
            if c:
                uc.mem_write(a, bytes(uc.mem_read(b, c)))
        elif addr == 0x68668:
            pass
        else:
            raise ValueError(f"not a supported library operation {addr:x}")
        uc.reg_write(UC_ARM_REG_R0, a)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))

    u.hook_add(UC_HOOK_CODE, shim, begin=0x63788, end=0x6EFF7)
    for reg, val in (
        (UC_ARM_REG_SP, sp),
        (UC_ARM_REG_LR, end),
        (UC_ARM_REG_R0, ctx),
        (UC_ARM_REG_R1, ctx + 260),
        (UC_ARM_REG_R2, ctx + 264),
        (UC_ARM_REG_R3, ctx + 268),
    ):
        u.reg_write(reg, val)
    # stbi__load_gif_main.constprop.0. Stop at our synthetic return address.
    try:
        u.emu_start(0x14EF9C, end, timeout=30000000)
    finally:
        print("pc", hex(u.reg_read(UC_ARM_REG_PC)), flush=True)
    assert u.reg_read(UC_ARM_REG_PC) == end
    addr = u.reg_read(UC_ARM_REG_R0)
    delays, w, h, n, channels = struct.unpack("<5I", u.mem_read(ctx + 260, 20))
    print(source, hex(addr), w, h, n, channels, flush=True)
    assert 0 < n <= 16 and w == 960 and h == 400 and addr in allocs
    durations = struct.unpack(f"<{n}I", u.mem_read(delays, 4 * n))
    im = Image.open(source)
    assert im.n_frames == n and (w, h) == im.size
    sha = hashlib.sha256()
    for i, frame in enumerate(ImageSequence.Iterator(im)):
        got = bytes(u.mem_read(addr + i * w * h * 4, w * h * 4))
        ref = frame.convert("RGBA").tobytes()
        assert got == ref, (i, "pixels differ")
        assert frame.info["duration"] == durations[i], (i, durations[i])
        sha.update(got)
    print("MATCH", durations, sha.hexdigest())


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lib", type=Path, help="release/bin/libawtk.so, AM02 UI 3")
    parser.add_argument(
        "gif",
        type=Path,
        nargs="?",
        default=Path(__file__).with_name("AM02-home-lab.gif"),
        help="Opaque full-frame GIF, 960 x 400, up to 16 frames",
    )
    args = parser.parse_args()
    test(args.lib, args.gif)
