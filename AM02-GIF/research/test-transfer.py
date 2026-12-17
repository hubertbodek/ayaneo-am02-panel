import struct
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from receiver import Receiver

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import screen as app


def fresh():
    return Receiver(
        device,
        {app.PREFIX + k: (root / k).read_bytes() for k in (app.FIRST, app.CLOCK)},
    )


class Port:
    def __init__(self, em):
        self.em = em
        self.pending = None
        self.reject = 0
        self.corrupt = False
        self.fail = False
        self.writes = []
        self.modes = []
        self.commands = []

    def transfer(self, tx):
        if self.pending is not None:
            hdr = self.pending
            self.pending = None
            wrong = self.corrupt and not self.reject
            if wrong:
                tx = bytes([tx[0] ^ 1]) + tx[1:]
            before = dict(self.em.files)
            first, ack = self.em.run(hdr, tx)
            assert first == self.early
            if wrong:
                assert before == self.em.files
                self.reject += 1
            assert struct.unpack_from("<Hf", self.em.shared, 12)[0] == 1
            assert (
                struct.unpack_from("<f", self.em.shared, 14)[0]
                == struct.unpack_from("<f", hdr, 15)[0]
            )
            return ack
        assert len(tx) == 253 and tx[:4] == app.a.crc(tx)
        op = tx[4]
        self.commands.append(op)
        if op in (1, 2):
            if op == 2:
                self.modes.append(tx[131])
            return tx[:5] + bytes(11) + struct.pack("<I", 3) + bytes(8) + bytes([1])
        if op == 9:
            if self.fail:
                self.fail = False
                raise app.a.PanelError("outage")
            self.pending = tx
            self.early = tx[:4] + struct.pack("<I", 9) + tx[5:9] + bytes(17)
            return self.early
        if op == 8:
            self.writes.append(tx[15:].split(b"\0")[0].decode("ascii"))
        return self.em.run(tx)[0]


def test():
    p = Port(fresh())
    p.corrupt = True
    original = dict(p.em.files)
    app.run(p, "install")
    assert p.reject == 1
    assert p.writes == [app.PREFIX + app.GIF, app.PREFIX + app.CLOCK]
    assert p.em.files[app.PREFIX + app.GIF] == app.asset(app.ART)
    assert p.em.files[app.PREFIX + app.CLOCK] == app.asset(app.MOD)
    assert p.em.files[app.PREFIX + app.FIRST] == original[app.PREFIX + app.FIRST]
    print("ARM 8/9/10. Byte match after corrupt block rejection and retransmission.")
    app.run(p, "gif")
    assert p.modes[-1] == 1
    app.run(p, "clock")
    assert p.modes[-1] == 0
    app.run(p, "install")
    assert len(p.writes) == 2
    app.run(p, "restore")
    assert all(p.em.files[k] == v for k, v in original.items())
    print("Second install skipped. All original files restored byte for byte.")
    p.fail = True
    try:
        app.run(p, "install")
    except app.a.PanelError as e:
        assert str(e) == "outage"
    else:
        raise AssertionError
    assert all(p.em.files[k] == v for k, v in original.items())
    print("Fault after opening clock file. Restored stock.")
    for k in [app.CLOCK, app.GIF, app.FIRST]:
        q = Port(fresh())
        q.em.files[app.PREFIX + k] = b"unknown resource"
        try:
            app.run(q, "install")
        except app.a.PanelError:
            pass
        else:
            raise AssertionError
        assert not q.writes
    print("Unknown files rejected. PASS")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit(
            "python test-transfer.py <folder containing launcher-comm and release/>"
        )
    fw = Path(sys.argv[1])
    root = fw / "release/assets/default/raw"
    device = fw / "launcher-comm"
    with (
        patch.object(app.time, "sleep", lambda dt: None),
        patch.object(app.a, "WINDOWS", True),
        patch.object(app.a, "cpu_times", lambda: (0, 0)),
        patch.object(app.a, "measure", lambda _: ({"used": 0, "total": 31}, None)),
    ):
        test()
