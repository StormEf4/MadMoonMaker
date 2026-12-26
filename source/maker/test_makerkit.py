#!/usr/bin/env python3
"""
makerkit's own tests that need no ROM (maker/README.md, "Testing"): Yaz0 written and read back, a project's files
placed in a made-up runtime ROM (its file table's rows, the ROM grown), and one patch composed from another's actions
and a target's changes, applied by makerkit (and by Floating IPS, flips, when it's installed).

    python3 maker/test_makerkit.py
"""

import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from makerkit import files as fileskit  # noqa: E402
from makerkit import rom as romkit  # noqa: E402
from makerkit import yaz0  # noqa: E402


def yaz0_reference(data):
    """Yaz0 read as the game reads it (src/boot/yaz0.c), byte by byte"""
    size = struct.unpack_from(">I", data, 4)[0]
    out = bytearray()
    s = 16
    while len(out) < size:
        code = data[s]
        s += 1
        for _ in range(8):
            if len(out) == size:
                break
            if code & 0x80:
                out.append(data[s])
                s += 1
            else:
                n, back = data[s] >> 4, ((data[s] & 0xF) << 8) | data[s + 1]
                s += 2
                if n == 0:
                    n = data[s] + 0x10
                    s += 1
                for _ in range(n + 2):
                    out.append(out[-back - 1])
            code = (code << 1) & 0xFF
    assert len(out) == size, "a copy ran past the end"
    return bytes(out)


def test_yaz0():
    rnd = random.Random(7)
    words = [bytes(rnd.randrange(256) for _ in range(rnd.randrange(3, 40))) for _ in range(50)]
    cases = {
        "empty": b"",
        "one": b"\x42",
        "zeros": bytes(100000),
        "random": bytes(rnd.randrange(256) for _ in range(70000)),
        "words": b"".join(rnd.choice(words) for _ in range(20000)),
        "runs": b"".join(bytes([rnd.randrange(4)]) * rnd.randrange(1, 300) for _ in range(3000)),
        "far": bytes(rnd.randrange(256) for _ in range(4090)) * 5,
    }
    for name, data in cases.items():
        z = yaz0.compress(data)
        assert z[:4] == b"Yaz0" and struct.unpack_from(">I", z, 4)[0] == len(data), name
        assert yaz0_reference(z) == data, f"yaz0 {name}: the game's way of reading it"
        assert yaz0.decompress(z) == data, f"yaz0 {name}: makerkit's"
    print(f"yaz0: {len(cases)} cases read back as written")


def fake_runtime(size=0x200000, pool_vrom=0x3000000, reserve=20):
    """A made-up runtime ROM: a file table (its first row makerom's, its third its own) with the pool's row last and
    `reserve` rows of zeros after its end, the runtime's table (MKRUNTIM) and a few files"""
    rnd = random.Random(3)
    rom = bytearray(rnd.randbytes(size))
    dma = 0x1000 + 0x1060
    rows = [(0, 0x1060, 0, 0), (0x1060, dma, 0x1060, 0)]
    n = 6 + 1 + reserve  # its rows, the end, the reserve
    rows.append((dma, dma + 16 * n, dma, 0))
    rows += [(0x10000, 0x18000, 0x10000, 0), (0x20000, 0x30000, 0x20000, 0x28000), (pool_vrom, pool_vrom + 16, 0x30000, 0)]
    for i, r in enumerate(rows):
        rom[dma + 16 * i:dma + 16 * i + 16] = struct.pack(">IIII", *r)
    rom[dma + 16 * len(rows):dma + 16 * n] = bytes(16 * (n - len(rows)))
    rom[0x18000:0x18020] = romkit.TABLE_MAGIC + struct.pack(">III", 3, 0x1234, pool_vrom) + bytes(12)
    rom[0x20000:0x20020] = bytes(32)  # (zeros, as the rows past the table's end: a patch may copy them from there)
    return bytes(rom), pool_vrom


class FakeRuntime:
    def __init__(self, rows):
        self.rows = rows

    def value(self, name):
        return self.rows


def test_place():
    rom, pool_vrom = fake_runtime()
    table = fileskit.FileTable(FakeRuntime(20), pool_vrom)
    rnd = random.Random(5)
    datas = [bytes([rnd.randrange(3)]) * 40000, rnd.randbytes(30001), bytes(1000)]
    vroms = [table.add(d, f"file {i}") for i, d in enumerate(datas)]
    assert vroms[0][0] == pool_vrom + fileskit.FILES_GAP and all(v[0] % 16 == 0 and v[1] % 16 == 0 for v in vroms)
    pool = rnd.randbytes(0x1E0000)  # past the ROM's end: it grows
    out, info = romkit.place(rom, pool, table.packed())
    assert len(out) == 0x300000, "the ROM grows to a whole megabyte"
    rows = {r[1]: r for r in romkit.dma_rows(out)}
    for (vs, ve), data in zip(vroms, datas):
        o, _, end, rs, re_ = rows[vs]
        got = yaz0.decompress(out[rs:re_]) if re_ else out[rs:rs + ve - vs]
        assert end == ve and got[:len(data)] == data and rs % 16 == 0, f"file at 0x{vs:X}"
    assert rows[vroms[1][0]][4] == 0, "a file Yaz0 can't make smaller goes in as it is"
    assert out[info["pool_at"]:info["pool_at"] + len(pool)] == pool and rows[pool_vrom][2] == pool_vrom + len(pool)
    assert len(romkit.dma_rows(out)) == len(romkit.dma_rows(rom)) + len(datas), "the table's end after the files"
    # Only the ranges place() names have changed
    keep = bytearray(out[:len(rom)])
    for a, b in info["ranges"]:
        keep[a:min(b, len(rom))] = rom[a:min(b, len(rom))]
    assert bytes(keep) == rom, "a byte changed outside the ranges"
    table = fileskit.FileTable(FakeRuntime(30), pool_vrom)
    for i in range(21):
        table.add(b"x" * 16, f"file {i}")
    try:
        romkit.place(rom, bytes(16), table.packed())
        raise AssertionError("21 files placed with 20 rows")
    except romkit.MakerError:
        pass
    print("place: the pool, three files (two compressed) and their rows, the ROM grown; too many files refused")
    return rom, out, info


def test_compose(base, target, ranges):
    rnd = random.Random(9)
    plain = bytearray(base)
    for _ in range(200):  # the plain ROM: the runtime's with stretches different, so the base patch has every kind
        at = rnd.randrange(len(plain) - 5000)
        n = rnd.randrange(1, 5000)
        plain[at:at + n] = rnd.randbytes(n) if n % 2 else bytes(n)
    plain = bytes(plain)
    w = romkit._BpsWriter(len(plain), len(base))

    def actions(stop):
        """SourceRead, TargetRead, SourceCopy and TargetCopy actions to `stop`"""
        while w.at < stop:
            at = w.at
            n = min(stop - at, rnd.randrange(1, 9000))
            kind = rnd.randrange(4)
            src = plain.find(base[at:at + n]) if kind == 2 else base.rfind(base[at:at + n], 0, at) if kind == 3 else -1
            if kind == 0 and plain[at:at + n] == base[at:at + n]:
                w.source_read(n)
            elif kind == 2 and src >= 0:
                w.source_copy(n, src)
            elif kind == 3 and src >= 0:
                w.target_copy(n, src)
            else:
                w.target_read(base[at:at + n])

    rows_end, _ = romkit.file_rows(base)
    actions(0x20000)
    w.target_copy(32, rows_end)  # (a copy of zeros from the rows the target fills: written out in the composed patch)
    actions(len(base))
    base_patch = w.finish(zlib.crc32(plain), base)
    assert romkit.bps_apply(plain, base_patch) == base
    patch = romkit.bps_compose(base_patch, base, target, ranges)
    assert romkit.bps_apply(plain, patch) == target, "the composed patch makes the target"
    flips = shutil.which("flips")
    if flips:
        with tempfile.TemporaryDirectory(prefix="p3-makerkit-") as d:
            Path(d, "plain").write_bytes(plain)
            Path(d, "patch.bps").write_bytes(patch)
            subprocess.run([flips, "--apply", str(Path(d, "patch.bps")), str(Path(d, "plain")), str(Path(d, "out"))],
                           check=True, stdout=subprocess.DEVNULL)
            assert Path(d, "out").read_bytes() == target, "flips makes the target from the composed patch"
    print(f"compose: a base patch of every kind of action and the target's changes in one patch ({len(patch)} bytes), "
          f"applied by makerkit{' and flips' if flips else ''}")


def test_orders():
    z64 = b"\x80\x37\x12\x40" + bytes(range(256)) * 16
    v64 = bytes(b for i in range(0, len(z64), 2) for b in (z64[i + 1], z64[i]))
    n64 = b"".join(z64[i:i + 4][::-1] for i in range(0, len(z64), 4))
    assert romkit.to_z64(v64) == z64 and romkit.to_z64(n64) == z64 and romkit.to_z64(z64) == z64
    assert romkit.to_z64(b"nope" * 8) is None
    try:
        romkit.plain_rom(z64)
        raise AssertionError("a made-up ROM taken for the plain game")
    except romkit.MakerError:
        pass
    print("byte orders: .v64 and .n64 read as .z64; a ROM that isn't the plain game refused")


if __name__ == "__main__":
    test_yaz0()
    base, target, info = test_place()
    test_compose(base, target, info["ranges"])
    test_orders()
    print("makerkit: every test passed")
