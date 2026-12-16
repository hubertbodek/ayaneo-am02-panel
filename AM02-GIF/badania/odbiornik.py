"""Offline test of the stock AM02 UI3 transfer functions. Mock C++ streams, clock, serial I/O and shared memory in RAM."""

import hashlib
import struct
import zlib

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
from unicorn.arm_const import UC_ARM_REG_SP as SP


class Receiver:
    def __init__(self, filename, files):
        self.files = files
        self.opened = None
        self.shared = bytes(218)
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        u.mem_map(0x10000, 0x220000, UC_PROT_READ | UC_PROT_WRITE)
        u.mem_map(0x300000, 0x100000, UC_PROT_READ | UC_PROT_WRITE)
        if (
            hashlib.sha256(filename.read_bytes()).hexdigest()
            != "8155980dfb6a3c3343eaf9df5c72a40f9f7c1227f8738fcd94947706b1545dd7"
        ):
            raise RuntimeError("vendor file mismatch")
        with filename.open("rb") as f:
            for s in ELFFile(f).iter_segments():
                if s["p_type"] == "PT_LOAD":
                    u.mem_write(s["p_vaddr"], s.data())
        u.mem_protect(0x11000, 0x6000, UC_PROT_READ | UC_PROT_EXEC)
        self.hooks = {
            0x20F74,
            0x239FC,
            0x236A8,
            0x39514,
            0x3EEC0,
            0x15B84,
            0x11910,
            0x16318,
            0x1642C,
            0xAF970,
            0xAF810,
            0x13D78,
            0x13DDC,
            0x13DAC,
            0x181B8,
            0x1D4F4,
            0x13AAC,
            0x13E10,
            0x13E50,
            0x13EB8,
            0x1C9A0,
            0x3D434,
            0x1C9A8,
            0x9762C,
            0x9D3B0,
            0x13A80,
            0x13C6C,
            0x9E198,
        }
        for addr in sorted(self.hooks):
            u.mem_protect(addr & ~4095, 4096, UC_PROT_READ | UC_PROT_EXEC)
            u.hook_add(UC_HOOK_CODE, self.hook, begin=addr, end=addr)

    def hook(self, u, pc, n, user):
        a, b, c = (u.reg_read(r) for r in (R0, R1, R2))

        def name():
            return bytes(u.mem_read(b, 230)).split(b"\0")[0].decode("ascii")

        result = 0
        if pc == 0x20F74:
            result = int(self.opened is not None)
        elif pc == 0x239FC:
            self.opened = None
        elif pc == 0x236A8:
            self.opened = name()
            assert c == 36
            self.files[self.opened] = b""
        elif pc == 0x39514:
            assert self.opened and c == len(self.raw)
            self.files[self.opened] += bytes(u.mem_read(b, c))
        elif pc == 0x3EEC0:
            self.checking = name()
        elif pc == 0x15B84:
            result = zlib.crc32(self.files.get(self.checking, b""))
        elif pc == 0x11910:
            assert c == 29
            self.replies.append(bytes(u.mem_read(b, c)))
        elif pc == 0x16318:
            assert c == len(self.shared)
            u.mem_write(b, self.shared)
        elif pc == 0x1642C:
            assert c == len(self.shared)
            self.shared = bytes(u.mem_read(b, c))
        elif pc == 0xAF970:
            u.mem_write(a, bytes(u.mem_read(b, c)))
            result = a
        elif pc == 0xAF810:
            u.mem_write(a, bytes([b]) * c)
            result = a
        elif pc == 0x13D78:
            result = 0x304000
        elif pc == 0x13DDC:
            result = self.count
        elif pc == 0x181B8:
            assert not self.count
            self.count = len(self.raw)
            u.mem_write(0x304000, self.raw)
        u.reg_write(R0, result)
        u.reg_write(PC, u.reg_read(LR))

    def run(self, tx, raw=b""):
        assert len(tx) == 253 and tx[:4] == struct.pack("<I", zlib.crc32(tx[4:]))
        op = tx[4]
        if op == 9:
            assert 0 < len(raw) == struct.unpack_from("<I", tx, 5)[0] <= 8192
        self.count = 0
        self.raw = raw
        self.replies = []
        u = self.u
        stop = 0x14000
        u.mem_write(0x301000, tx)
        for reg, v in [(SP, 0x3FFF00), (R0, 0x300000), (R1, 0x301000), (LR, stop)]:
            u.reg_write(reg, v)
        try:
            u.emu_start(
                {8: 0x12E34, 9: 0x1301C, 10: 0x132B0}[op],
                stop,
                timeout=2000000,
                count=1500000,
            )
        except Exception:
            print("stopped at", hex(u.reg_read(PC)), "LR", hex(u.reg_read(LR)))
            raise
        assert u.reg_read(PC) == stop
        return self.replies
