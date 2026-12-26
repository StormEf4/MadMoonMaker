#!/usr/bin/env python3
"""
The readers' own tests (tools/romio/): scripts/check.sh runs them with no ROM, on data the test makes itself, never
anything of a ROM's:

- codecs: tools/fillkit.py's Yaz0 and MIO0 decoders (the readers' own) on the test's own encoders' blocks (literals,
  short and long back references, overlapping copies), a cut block refused;
- rom: the three byte orders, what a ROM is (a known one, another revision named), its file table found where it's
  said to be and by its first entry, a raw file, a Yaz0 file and a deleted one, a file found by its size and sha1;
- gbi: an object of the test's own (vertices, RGBA16, CI4 with its palette, IA8 by LOADTILE, a light, a matrix, a call,
  a branch, a G_BRANCH_Z, a texture rectangle, a call into a draw-time segment, a texture of another file at segment
  4): its triangles, pointer words, reads and segments; each triangle's texture as the RDP reads it at the triangle
  (from TMEM where the render tile points, a palette loaded after its texture, a CI4 tile's palette number, vertices
  loaded before the texture), and the renderer's alpha cut-out by the combiner; and its refusals (an opcode it doesn't know, a list off its
  file, a load past it, a pointer into a segment not given, a list nested too deep, one that runs on);
- program: a program written, read back, checked (each refusal: a byte written twice or never, a reloc on a word no
  copy wrote, too many of the mod's own words, a copy no range hashes) and applied, a source that differs only where
  the piece doesn't read still taken, one that differs where it reads refused;
- pack: the object packed from its roots (lists, a LOD skeleton with its far lists made the near ones, a collision
  header with its camera), the program applied to its sources giving the piece, every range at its source's alignment,
  segment 4's texture packed in, and the piece's lists walked again drawing exactly what the source's do; a room's lists
  packed against its scene's piece (pointers into the scene file relocated into it);
- oot: header commands, a collision header (its surfaces' fields as the game's macros lay them out, a conveyor floor
  and its exit, a value whose meaning differs in Majora's Mask and a flag bit MM alone has, each refused unless
  allowed), room shapes, a skeleton's limb type, names;
- Fast3D: lists of the test's own (lights loaded by one list lighting the next, a call, a branch, a texture, a texture
  rectangle) and its refusals (F3DEX2's opcodes, a vertex past slot 16, a load whose length isn't its count's, a
  triangle index not ten times a slot, a segment not given, the 10-deep stack);
- sm64: a geo layout using every command at each of its sizes (calls, branches, the node levels), its body (parts,
  parents, joints, lists, a switch's cases, a sibling a switch hides, a level of detail, the layers' order) drawn with
  one state, and its refusals; a small Mario 64 ROM (level scripts walked both ways, a model's segments, an
  animation table and a sound bank) read whole by sm64.Sm64, and each refusal.

With an Ocarina of Time ROM (MOD_OOT_ROM, or a path given), it also asserts the designs' numbers (the Temple of
Time's scene and rooms, their triangles and vertices, its collision; adult Link's skeleton and meshes) and packs the
quest's proof piece, object_toki_objects; with a Super Mario 64 ROM (MOD_SM64_ROM, or a path given), Mario's (his
group's segments, 20 parts with their parents, 752, 514 and 212 triangles, his eyes, 209 animations, the voice bank).
It prints only sizes, counts, segments and hashes; without a ROM, it says what it skipped.

Usage: tools/test_romio.py [ROM...]   (each ROM told by its header: OoT's, Mario 64's, in any byte order)
"""

import os
import random
import struct
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fillkit  # noqa: E402
from romio import gbi, oot, pack, program, render, rom, sm64  # noqa: E402

FAILS = []
CHECKS = [0]


def check(cond, what):
    CHECKS[0] += 1
    if not cond:
        FAILS.append(what)
        print(f"FAIL: {what}", file=sys.stderr)


def raises(fn, what, errors=(ValueError,)):
    CHECKS[0] += 1
    try:
        fn()
    except errors:
        return
    FAILS.append(what)
    print(f"FAIL: {what} (no refusal)", file=sys.stderr)


# --- a tiny F3DEX2 encoder, for the test's own display lists

def c(w0, w1=0):
    return struct.pack(">II", w0 & 0xFFFFFFFF, w1 & 0xFFFFFFFF)


def a6(off, seg=6):
    return (seg << 24) | off


def VTX(addr, n, v0=0):
    return c(0x01 << 24 | n << 12 | (v0 + n) << 1, addr)


def TRI1(x, y, z):
    return c(0x05 << 24 | x * 2 << 16 | y * 2 << 8 | z * 2)


def TRI2(x, y, z, u, v, w):
    return c(0x06 << 24 | x * 2 << 16 | y * 2 << 8 | z * 2, u * 2 << 16 | v * 2 << 8 | w * 2)


def DL(addr, branch=False):
    return c(0xDE << 24 | (1 << 16 if branch else 0), addr)


END = c(0xDF << 24)


def SETTIMG(fmt, siz, width, addr):
    return c(0xFD << 24 | fmt << 21 | siz << 19 | (width - 1), addr)


def SETTILE(fmt, siz, tile):
    return c(0xF5 << 24 | fmt << 21 | siz << 19, tile << 24)


def LOADBLOCK(tile, texels):
    return c(0xF3 << 24, tile << 24 | (texels - 1) << 12)


def LOADTILE(tile, uls, ult, lrs, lrt):
    return c(0xF4 << 24 | (uls * 4) << 12 | ult * 4, tile << 24 | (lrs * 4) << 12 | lrt * 4)


def LOADTLUT(tile, count):
    return c(0xF0 << 24, tile << 24 | (count - 1) << 14)


def SETTILESIZE(tile, w, h):
    return c(0xF2 << 24, tile << 24 | ((w - 1) * 4) << 12 | (h - 1) * 4)


def MTX(addr):
    return c(0xDA << 24 | 0x380000, addr)


def MOVEMEM(addr, size, idx=10):
    return c(0xDC << 24 | ((size - 1) // 8) << 19 | idx, addr)


def GEOMODE(clear, setbits):
    return c(0xD9 << 24 | (clear & 0xFFFFFF), setbits)


TEXRECT = c(0xE4 << 24) + c(0xE1 << 24, 0x00100020) + c(0xF1 << 24, 0x04000400)


def BRANCH_Z(addr):
    return c(0xE1 << 24, addr) + c(0x04 << 24 | 0x000002, 0x7FFF)


# --- the test's object (segment 6) and a second file read through segment 4

O_VTX, O_T1, O_PAL, O_T2, O_GAP, O_T3, O_LIGHT, O_MTX = 0x000, 0x080, 0x100, 0x120, 0x1A0, 0x1C0, 0x240, 0x250
O_SUB, O_MAIN, O_TAIL, O_SUB2, O_LIMBS, O_TABLE, O_SKEL, O_FAR = 0x2C0, 0x300, 0x420, 0x480, 0x500, 0x530, 0x540, 0x550
MAIN_COMMANDS = 34  # the main list's, to its branch (the word after it is never read)
O_COL, O_CVTX, O_CPOLY, O_SURF, O_CAMS, O_CAMDATA, O_SIZE = 0x580, 0x5B0, 0x5D0, 0x5F0, 0x600, 0x608, 0x800
K_TEX, K_SIZE = 0x100, 0x400


def surface0(bgcam, exit_, floor_type, unk18, wall_type, floor_property, soft, horse):
    """SURFACETYPE0 as the games' bgcheck headers write it"""
    return (bgcam & 0xFF) | (exit_ & 0x1F) << 8 | (floor_type & 0x1F) << 13 | (unk18 & 7) << 18 | \
        (wall_type & 0x1F) << 21 | (floor_property & 0xF) << 26 | (soft & 1) << 30 | (horse & 1) << 31


def surface1(material, floor_effect, light, echo, hookshot, conveyor_speed, conveyor_direction, unk27):
    return (material & 0xF) | (floor_effect & 3) << 4 | (light & 0x1F) << 6 | (echo & 0x3F) << 11 | \
        (hookshot & 1) << 17 | (conveyor_speed & 7) << 18 | (conveyor_direction & 0x3F) << 21 | (unk27 & 1) << 27


def build_object(material=2, vib_flag=0x2000):
    rnd = random.Random(7)
    d = bytearray(rnd.getrandbits(8) for _ in range(O_SIZE))  # every byte the piece doesn't reach is noise
    spans = []

    def put(off, b):
        assert not any(off < e and s < off + len(b) for s, e in spans), "the test object's parts overlap at 0x%X" % off
        spans.append((off, off + len(b)))
        d[off:off + len(b)] = b

    for i in range(8):
        put(O_VTX + 16 * i, struct.pack(">hhhHhhBBBB", 10 * i, -5 * i, 3 * i, 0, 32 * i, 16 * i, i, 2 * i, 3 * i, 255))
    put(O_MAIN, (GEOMODE(0xFFFFFF, 0x00020000) + MOVEMEM(a6(O_LIGHT), 0x10) +
                 SETTIMG(0, 2, 1, a6(O_T1)) + SETTILE(0, 2, 7) + LOADBLOCK(7, 64) + SETTILE(0, 2, 0) +
                 SETTILESIZE(0, 8, 8) + VTX(a6(O_VTX), 4) + TRI1(0, 1, 2) +
                 MTX(0x0D000040) + DL(0x08000000) +
                 SETTIMG(0, 2, 1, a6(O_PAL)) + LOADTLUT(7, 16) +
                 SETTIMG(2, 2, 1, a6(O_T2)) + SETTILE(2, 2, 7) + LOADBLOCK(7, 64) + SETTILE(2, 0, 0) +
                 SETTILESIZE(0, 16, 16) + DL(a6(O_SUB)) +
                 SETTIMG(4, 1, 8, 0x04000000 | K_TEX) + SETTILE(4, 1, 7) + LOADBLOCK(7, 64) + SETTILE(4, 1, 0) +
                 SETTILESIZE(0, 8, 8) + VTX(a6(O_VTX + 0x40), 4) + TRI2(0, 1, 2, 1, 2, 3) +
                 TEXRECT + BRANCH_Z(a6(O_SUB2)) + MTX(a6(O_MTX)) + GEOMODE(~0x00020000, 0) +
                 DL(a6(O_TAIL), branch=True) + c(0xD3 << 24)))  # past the branch: never read
    assert len(d) == O_SIZE and len(GEOMODE(0, 0)) * (MAIN_COMMANDS + 1) <= O_TAIL - O_MAIN
    put(O_SUB, VTX(a6(O_VTX + 0x20), 4) + TRI2(0, 1, 2, 0, 2, 3) + END)
    put(O_TAIL, (SETTIMG(3, 1, 16, a6(O_T3)) + SETTILE(3, 1, 7) + LOADTILE(7, 0, 0, 15, 7) + SETTILE(3, 1, 0) +
                 SETTILESIZE(0, 16, 8) + VTX(a6(O_VTX), 3) + TRI1(0, 1, 2) + END))
    put(O_SUB2, VTX(a6(O_VTX + 0x50), 3) + TRI1(2, 1, 0) + END)
    put(O_FAR, VTX(a6(O_VTX), 3) + TRI1(0, 1, 2) + END)
    # Three LOD limbs: the root (child 1) with the main list near and a far one; its child (sibling 2) with the sub
    # list near and none far; the last with none
    put(O_LIMBS, struct.pack(">hhhBBII", 0, 40, 0, 1, 0xFF, a6(O_MAIN), a6(O_FAR)))
    put(O_LIMBS + 0x10, struct.pack(">hhhBBII", 0, 10, 5, 0xFF, 2, a6(O_SUB), 0))
    put(O_LIMBS + 0x20, struct.pack(">hhhBBII", 3, 0, 0, 0xFF, 0xFF, 0, 0))
    put(O_TABLE, struct.pack(">III", a6(O_LIMBS), a6(O_LIMBS + 0x10), a6(O_LIMBS + 0x20)))
    put(O_SKEL, struct.pack(">IB3xB3x", a6(O_TABLE), 3, 2))
    # A collision header: four vertices, two polygons (the second a conveyor floor into exit 1), a camera with data
    put(O_COL, struct.pack(">3h3hH2xIH2xIIIH2xI", -100, 0, -100, 100, 0, 100, 4, a6(O_CVTX), 2, a6(O_CPOLY),
                           a6(O_SURF), a6(O_CAMS), 0, 0))
    put(O_CVTX, struct.pack(">12h", -100, 0, -100, 100, 0, -100, 100, 0, 100, -100, 0, 100))
    put(O_CPOLY, struct.pack(">4H4h", 0, 0, 1, 2, 0, 0x7FFF, 0, 0) +
        struct.pack(">4H4h", 1, 0, 2 | vib_flag, 3, 0, 0x7FFF, 0, 0))
    put(O_SURF, struct.pack(">II", surface0(0, 0, 0, 0, 1, 0, 0, 0), surface1(material, 0, 2, 5, 0, 0, 0, 0)) +
        struct.pack(">II", surface0(0, 1, 0, 0, 0, 0, 0, 0), surface1(2, 0, 0, 5, 0, 2, 16, 0)))
    put(O_CAMS, struct.pack(">HhI", 0x1F, 3, a6(O_CAMDATA)))
    put(O_CAMDATA, bytes(range(0x12)))
    keep = bytearray(rnd.getrandbits(8) for _ in range(K_SIZE))
    return bytes(d), bytes(keep)


def _matches(data, window, max_len, min_len=3):
    """A greedy LZ77 parse for the test's encoders: [(literal byte) | (distance, length)]"""
    out, i, n = [], 0, len(data)
    last = {}
    while i < n:
        best_len, best_dist = 0, 0
        if i + min_len <= n:
            key = data[i:i + 3]
            for j in reversed(last.get(key, [])[-16:]):
                if i - j > window:
                    break
                k = 0
                while k < max_len and i + k < n and data[j + k] == data[i + k]:
                    k += 1
                if k > best_len:
                    best_len, best_dist = k, i - j
        if best_len >= min_len:
            out.append((best_dist, best_len))
            for p in range(i, i + best_len):
                last.setdefault(data[p:p + 3], []).append(p)
            i += best_len
        else:
            out.append(data[i])
            last.setdefault(data[i:i + 3], []).append(i)
            i += 1
    return out


def yaz0_encode(data):
    """A valid Yaz0 block of `data` (greedy, for the test: not the game's compressor's bytes)"""
    out = bytearray(b"Yaz0" + struct.pack(">I", len(data)) + bytes(8))
    tokens = _matches(data, 0x1000, 0xFF + 0x12)
    for g in range(0, len(tokens), 8):
        group = tokens[g:g + 8]
        code_at = len(out)
        out.append(0)
        code = 0
        for bit, t in enumerate(group):
            if isinstance(t, int):
                code |= 0x80 >> bit
                out.append(t)
                continue
            dist, n = t
            d = dist - 1
            if n >= 0x12:
                out += bytes((d >> 8, d & 0xFF, n - 0x12))
            else:
                out += bytes((((n - 2) << 4) | (d >> 8), d & 0xFF))
        out[code_at] = code
    return bytes(out)


def mio0_encode(data):
    """A valid MIO0 block of `data` (greedy, for the test)"""
    tokens = _matches(data, 0x1000, 0xF + 3)
    words, comp, raw = [], bytearray(), bytearray()
    for i, t in enumerate(tokens):
        if i % 32 == 0:
            words.append(0)
        if isinstance(t, int):
            words[-1] |= 0x80000000 >> (i % 32)
            raw.append(t)
        else:
            dist, n = t
            v = ((n - 3) << 12) | (dist - 1)
            comp += bytes((v >> 8, v & 0xFF))
    layout = b"".join(struct.pack(">I", w) for w in words)
    comp_at = 0x10 + len(layout)
    raw_at = comp_at + len(comp)
    return b"MIO0" + struct.pack(">III", len(data), comp_at, raw_at) + layout + bytes(comp) + bytes(raw)


def test_codec():
    """The readers read with the patcher's decoders (tools/fillkit.py): blocks of the test's own encoders"""
    rnd = random.Random(1)
    samples = [b"", b"a", bytes(300), b"abc" * 200 + bytes(rnd.getrandbits(8) for _ in range(700)) + b"xyz" * 90,
               bytes(rnd.getrandbits(8) for _ in range(2000)), b"ab" * 5000]
    for data in samples:
        y = yaz0_encode(data)
        check(fillkit.yaz0(y) == data and struct.unpack_from(">I", y, 4)[0] == len(data),
              f"Yaz0 round trip of {len(data)}")
        m = mio0_encode(data)
        check(fillkit.mio0(m) == data and struct.unpack_from(">I", m, 4)[0] == len(data),
              f"MIO0 round trip of {len(data)}")
    long = b"ab" * 5000
    check(len(yaz0_encode(long)) < len(long) // 20, "Yaz0's long back references (a third byte) are used")
    raises(lambda: fillkit.yaz0(yaz0_encode(samples[3])[:40]), "a cut Yaz0 block is refused", (fillkit.FillError,))
    raises(lambda: fillkit.mio0(mio0_encode(samples[3])[:40]), "a cut MIO0 block is refused", (fillkit.FillError,))
    raises(lambda: fillkit.yaz0(b"Yaz1" + bytes(12)), "a block that isn't Yaz0 is refused", (fillkit.FillError,))


def fake_rom(code="CZLE", revision=1):
    """A small ROM laid out as OoT's: header, file table at 0x7430 (makerom, boot, a raw file, a Yaz0 file, a deleted
    one), its files after it"""
    rom_ = bytearray(0x20000)
    struct.pack_into(">I", rom_, 0, 0x80371240)
    rom_[0x20:0x34] = b"THE LEGEND OF ZELDA "
    rom_[0x3B:0x3F] = code.encode()
    rom_[0x3F] = revision
    raw = bytes(range(256)) * 4
    plain = b"the yaz0 file " * 60
    packed = yaz0_encode(plain)
    entries = [(0, 0x1060, 0, 0), (0x1060, 0x7430, 0x1060, 0), (0x8000, 0x8000 + len(raw), 0x8000, 0),
               (0x9000, 0x9000 + len(plain), 0xA000, 0xA000 + len(packed)), (0xB000, 0xB100, 0xFFFFFFFF, 0xFFFFFFFF)]
    for i, e in enumerate(entries):
        struct.pack_into(">IIII", rom_, 0x7430 + 16 * i, *e)
    rom_[0x8000:0x8000 + len(raw)] = raw
    rom_[0xA000:0xA000 + len(packed)] = packed
    return bytes(rom_), raw, plain


def test_rom():
    data, raw, plain = fake_rom()
    n64 = bytearray(len(data))
    n64[0::4], n64[1::4], n64[2::4], n64[3::4] = data[3::4], data[2::4], data[1::4], data[0::4]
    v64 = bytearray(len(data))
    v64[0::2], v64[1::2] = data[1::2], data[0::2]
    check(rom.order(data) == "z64" and rom.order(bytes(n64)) == "n64" and rom.order(bytes(v64)) == "v64",
          "the three byte orders are told apart")
    check(rom.to_z64(bytes(n64)) == data and rom.to_z64(bytes(v64)) == data, "n64 and v64 put back into z64 order")
    raises(lambda: rom.to_z64(bytes(64)), "a file that isn't a ROM is refused")
    who = rom.identify(data)
    check(who["game"] == "oot" and not who["known"] and "revision 1" in who["message"] and
          "Ocarina of Time (US 1.0)" in who["message"], f"another revision is named: {who['message']}")
    check(rom.identify(fake_rom("NSME", 0)[0])["game"] == "sm64", "a Mario 64 header is named")
    check("not a ROM the mod uses" in rom.identify(fake_rom("NXXE", 0)[0])["message"], "another game is named")
    for hint in (0x7430, None, 0x1234):
        r = rom.Rom(bytes(v64), dmadata=hint)
        check(r.dmadata == 0x7430 and len(r.entries) == 5, f"the file table found (hint {hint})")
    r = rom.Rom(data)
    check(r.codec(2) == "raw" and r.file(2) == raw, "a raw file read")
    check(r.codec(3) == "yaz0" and r.file(3) == plain, "a Yaz0 file decompressed")
    check(r.codec(4) == "absent", "a deleted file's entry")
    raises(lambda: r.file(4), "a deleted file isn't read")
    check(r.find(len(plain)) == [3] and r.find(len(plain), rom.sha1(plain)) == [3] and
          r.find(len(plain), "0" * 40) == [], "a file found by its size and sha1")
    check(r.index(0x9000) == 3 and r.index(0x9000, 0x9001) is None, "a file found by its VROM")
    mine = os.environ.pop(rom.ENV["oot"], None)  # the caller's, put back after
    try:
        check(rom.rom_path("oot", "/x/given.z64") == Path("/x/given.z64"), "rom_path takes the path given")
        os.environ[rom.ENV["oot"]] = "/x/env.z64"
        check(rom.rom_path("oot") == Path("/x/env.z64"), "rom_path takes MOD_OOT_ROM")
    finally:
        os.environ.pop(rom.ENV["oot"], None)
        if mine is not None:
            os.environ[rom.ENV["oot"]] = mine


def object_walk(d, keep, draw=(8, 0xD)):
    w = gbi.Walk({6: d, 4: keep}, draw=draw)
    for root in (O_MAIN, O_FAR):
        w.run(a6(root))
    return w


def test_gbi():
    d, keep = build_object()
    w = object_walk(d, keep)
    # Triangles: main 1 + sub 2 + main 2 + sub2 1 + tail 1 = 7, far 1. Vertex loads: one before each of those 6 draws.
    # Calls: segment 8's, the sub list, the branch on depth and the branch to the tail
    check(len(w.tris) == 8, f"the object's triangles: {len(w.tris)}")
    check(w.calls == 4 and w.vtx_loads == 6, f"calls {w.calls}, vertex loads {w.vtx_loads}")
    check(dict(w.draw_calls) == {8: 1}, f"the call into draw-time segment 8: {dict(w.draw_calls)}")
    check(w.refs[4] == 1 and w.refs[8] == 1 and w.refs[0xD] == 1, f"segment references {dict(w.refs)}")
    kinds = {(r.seg, r.start, r.end, r.kind) for r in w.reads}
    for want in ((6, O_T1, O_T1 + 0x80, "tex"), (6, O_PAL, O_PAL + 0x20, "tlut"), (6, O_T2, O_T2 + 0x80, "tex"),
                 (6, O_T3, O_T3 + 0x80, "tex"), (6, O_LIGHT, O_LIGHT + 0x10, "mem"), (6, O_MTX, O_MTX + 0x40, "mtx"),
                 (4, K_TEX, K_TEX + 0x40, "tex"), (6, O_SUB2, O_SUB2 + 0x18, "dl")):
        check(want in kinds, f"the walk reads {want}")
    check(not any(r.start <= O_GAP < r.end for r in w.reads if r.seg == 6), "the unreached gap isn't read")
    main_end = max(r.end for r in w.reads if r.seg == 6 and r.start == O_MAIN and r.kind == "dl")
    check(main_end == O_MAIN + 8 * MAIN_COMMANDS, f"the main list ends at its branch: 0x{main_end:X}")
    ops = {(s.op, s.target) for s in w.sites}
    for want in ((0x04, a6(O_SUB2)), (0xDC, a6(O_LIGHT)), (0xDA, a6(O_MTX)), (0xDA, 0x0D000040), (0xDE, 0x08000000),
                 (0xFD, 0x04000000 | K_TEX)):
        check(want in ops, f"the pointer word {want[0]:02X} -> 0x{want[1]:08X} is a site")
    check(not any(s.target == 0x00100020 for s in w.sites), "a texture rectangle's RDPHALF_1 isn't an address")
    # Lighting is on from the main list's first command to just before its branch to the tail: main, sub, sub2's 6
    check(w.lit_tris == 6 and w.lit, f"triangles drawn lit: {w.lit_tris}")
    s = gbi.summary(w)
    check(s["textures"] == 4 and s["textures_by_segment"] == {6: 3, 4: 1}, f"textures {s['textures_by_segment']}")
    check(s["formats"] == {"RGBA16": 1, "CI4": 1, "IA8": 1, "I8": 1}, f"formats {s['formats']}")

    def walk(data, root, **kw):
        gbi.Walk({6: data}, draw=(8, 0xD), **kw).run(a6(root))

    bad = bytearray(d)
    bad[O_SUB:O_SUB + 8] = c(0xD3 << 24)
    raises(lambda: walk(bytes(bad), O_SUB), "an opcode the walker doesn't know is refused")
    raises(lambda: walk(d[:O_SUB + 8], O_SUB), "a list that runs off its file is refused")
    bad = bytearray(d)
    bad[O_SUB:O_SUB + 24] = SETTIMG(0, 2, 1, a6(O_SIZE - 0x10)) + LOADBLOCK(7, 64) + END
    raises(lambda: walk(bytes(bad), O_SUB), "a load past its file is refused")
    bad[O_SUB:O_SUB + 16] = VTX(0x05000000, 4) + END
    raises(lambda: walk(bytes(bad), O_SUB), "a pointer into a segment neither given nor draw-time is refused")
    w2 = gbi.Walk({6: bytes(bad)}, draw=(), strict=False)
    w2.run(a6(O_SUB))
    check(w2.unknown_refs[5] == 1, "not strict, it's counted instead")
    bad[O_SUB:O_SUB + 8] = DL(a6(O_SUB))
    raises(lambda: walk(bytes(bad), O_SUB), "a list nested deeper than the microcode's stack is refused")
    bad[O_SUB:O_SUB + 8] = DL(a6(O_SUB), branch=True)
    raises(lambda: walk(bytes(bad), O_SUB, max_commands=500), "a list that runs on is refused")


def SETTILE_AT(fmt, siz, tile, tmem=0, pal=0, line=0):
    """G_SETTILE with its TMEM address, palette number and line"""
    return c(0xF5 << 24 | fmt << 21 | siz << 19 | line << 9 | tmem, tile << 24 | pal << 20)


def test_texture_state():
    """The texture a triangle is drawn with is the RDP's at the triangle, read from TMEM where the render tile points:
    adult Link's shins and hands (OoT's lists load a texture, then its palette through the same load tile, and draw
    vertices loaded before the texture was set) drew white offline when it was taken at the vertex load from the load
    tile's last image"""
    img, img2, pal = 0x100, 0x200, 0x300
    lst = (VTX(a6(0x400), 3) +                                                     # loaded before any texture
           SETTIMG(2, 2, 1, a6(img)) + SETTILE_AT(2, 2, 7) + LOADBLOCK(7, 64) +    # the image into TMEM 0
           SETTILE_AT(2, 1, 0, line=1) + SETTILESIZE(0, 8, 8) +
           SETTIMG(0, 2, 1, a6(pal)) + SETTILE_AT(0, 2, 7, tmem=0x100) + LOADTLUT(7, 256) +  # its palette after it
           SETTILE_AT(2, 1, 0, line=1) +                                           # a SETTILE keeps the tile's size
           TRI1(0, 1, 2) +
           # A CI4 tile's palette number: 16 entries further for each
           SETTILE_AT(2, 0, 0, pal=3) + TRI1(0, 1, 2) +
           # A second image at TMEM 0x80, the render tile pointed there; the first still at 0 for a tile pointed back
           SETTIMG(2, 2, 1, a6(img2)) + SETTILE_AT(2, 2, 7, tmem=0x80) + LOADBLOCK(7, 64) +
           SETTILE_AT(2, 1, 0, tmem=0x80, line=1) + TRI1(0, 1, 2) +
           SETTILE_AT(2, 1, 0, line=1) + TRI1(0, 1, 2) + END)
    data = lst + bytes(0x500 - len(lst))
    w = gbi.Walk({6: data}, draw=())
    w.run(a6(0))
    keys = [t[0][9] for t in w.tris]
    check(keys == [(a6(img), "CI", 8, 8, 8, a6(pal)), (a6(img), "CI", 4, 8, 8, a6(pal) + 3 * 16 * 2),
                   (a6(img2), "CI", 8, 8, 8, a6(pal)), (a6(img), "CI", 8, 8, 8, a6(pal))],
          f"each triangle's texture at its draw, from TMEM, with its palette: {keys}")
    check(all(len({v[9] for v in t}) == 1 for t in w.tris), "a triangle's corners share its texture")
    s = gbi.summary(w)
    check(sum(s["formats"].values()) == 2 and "on another tile" not in s["formats"],
          f"both images drawn, neither counted on another tile: {s['formats']}")

    # The renderer: a texel's alpha cuts a triangle out only where the combiner's alpha reads it
    tex_alpha = COMBINE(((1, 8, 4, 7), (7, 7, 7, 1)), ((1, 8, 4, 7), (7, 7, 7, 1)))   # alpha TEXEL0
    whole = COMBINE(((1, 8, 4, 7), (7, 7, 7, 6)), ((0, 8, 3, 7), (7, 7, 7, 0)))       # alpha 1, then COMBINED

    def word(cmb):
        return ((struct.unpack(">I", cmb[:4])[0] & 0xFFFFFF) << 32) | struct.unpack(">I", cmb[4:])[0]

    check(render.alpha_reads_texel(word(tex_alpha)) and not render.alpha_reads_texel(word(whole)),
          "a combiner's alpha read from the texel, or whole")
    drawn = []
    for cutout in (True, False):
        pic = render.Picture(size=16, bg=(0, 0, 0))
        tex = ([(200, 100, 50, 0)], 1, 1, ((1.0, 0, 0, 0), (1.0, 0, 0, 0), 0), (1, 1))
        pic.add([(0, 0, 0), (10, 0, 0), (10, 10, 0)], None, [(255, 255, 255, 255)] * 3, [(0, 0)] * 3, tex,
                cutout=cutout)
        drawn.append(sum(1 for row in pic.draw(yaw=0, pitch=0) for px in row if px != [0, 0, 0]))
    check(drawn[0] == 0 and drawn[1] > 0, f"a clear texel cuts out only a triangle whose alpha reads it: {drawn}")


def COMBINE(cycle0, cycle1):
    """G_SETCOMBINE of each cycle's (colour, alpha), each (a, b, c, d) by their numbers"""
    (ca0, cb0, cc0, cd0), (aa0, ab0, ac0, ad0) = cycle0
    (ca1, cb1, cc1, cd1), (aa1, ab1, ac1, ad1) = cycle1
    return c(0xFC << 24 | ca0 << 20 | cc0 << 15 | aa0 << 12 | ac0 << 9 | ca1 << 5 | cc1,
             cb0 << 28 | cb1 << 24 | aa1 << 21 | ac1 << 18 | cd0 << 15 | ab0 << 12 | ad0 << 9 | cd1 << 6 |
             ab1 << 3 | ad1)


def test_call_walk():
    # Cycle 0: (TEXEL1 - TEXEL0) * ENV_ALPHA + TEXEL0, alpha 1; cycle 1: COMBINED * SHADE, alpha COMBINED
    cmb = COMBINE(((2, 1, 12, 1), (7, 7, 7, 6)), ((0, 8, 4, 7), (7, 7, 7, 0)))
    word = ((struct.unpack(">I", cmb[:4])[0] & 0xFFFFFF) << 32) | struct.unpack(">I", cmb[4:])[0]
    got = gbi.combine_inputs(word)
    check(got == ((("TEXEL1", "TEXEL0", "ENV_ALPHA", "TEXEL0"), ("0", "0", "0", "1")),
                  (("COMBINED", "0", "SHADE", "0"), ("0", "0", "0", "COMBINED"))), f"a combiner decoded: {got}")
    check(gbi.combine_reads(word) == ["COMBINED", "ENV_ALPHA", "SHADE", "TEXEL0", "TEXEL1"] and
          gbi.combine_reads(word, "1CYCLE") == ["ENV_ALPHA", "TEXEL0", "TEXEL1"], "what it reads, by its cycles")
    prim_only = COMBINE(((1, 8, 3, 7), (7, 7, 7, 1)), ((1, 8, 3, 7), (7, 7, 7, 1)))
    vtx = bytes(16 * 3)
    lst = (cmb + c(0xFA << 24) + c(0xE3 << 24 | (32 - 20 - 2) << 8 | 1, 1 << 20) + DL(0x08000000) +
           SETTILESIZE(1, 8, 8) + VTX(a6(0x100), 3) + TRI1(0, 1, 2) +
           prim_only + c(0xFB << 24) + DL(0x0A000000) + DL(0x0B000010) + TRI1(0, 1, 2) + DL(0x09000000) + END)
    data = lst + bytes(0x100 - len(lst)) + vtx
    w = gbi.CallWalk({6: data}, draw=(8, 9, 0xA, 0xB))
    w.run(a6(0))
    sites = [(cs.target, cs.at, cs.cycle, cs.prim, cs.env, cs.prim_set, cs.env_set, cs.tiles) for cs in w.call_sites]
    check(sites == [(8, 0x1C, "2CYCLE", False, True, True, False, (1,)),
                    (0xA, 0x4C, "2CYCLE", True, False, True, True, ()),
                    (0xB, 0x54, "2CYCLE", True, False, True, True, ()),
                    (9, 0x64, None, False, False, True, True, ())],
          f"each call into a draw-time segment, with what draws after it: {sites}")
    check(dict(w.draw_calls) == {8: 1, 9: 1, 0xA: 1, 0xB: 1} and len(w.tris) == 2, "the walk's own records kept")
    w2 = gbi.CallWalk({6: data}, draw=(8, 9, 0xA, 0xB))
    w2.run(a6(0x28))
    check(w2.call_sites[0].prim_set is False and w2.call_sites[0].cycle is None,
          "each root starts with no colour set and the game's cycle type")


def toy_program():
    src = bytes(range(64)) * 4
    files = [program.File("t:src", "oot", ("dma", 9), len(src), program.sha1(src))]
    # (The copy's 0x20 bytes gated inside a range of RANGE_MIN: a sha1 of fewer would give them away)
    ranges = [program.Range("t:src", 0x10, 0x40, program.sha1(src[0x10:0x50]))]
    ops = [("copy", "t:src", 0x10, 0x0, 0x20), ("zero", 0x20, 0x20), ("reloc", 0x8, 6, 0x123),
           ("put32", 0x24, (0xDF000000,))]  # put32 over a zeroed word: 4 bytes, the budget of a 0x40 piece
    body = bytearray(src[0x10:0x30] + bytes(0x20))
    w = struct.unpack_from(">I", body, 8)[0]
    struct.pack_into(">I", body, 8, (((w & 0xFFFFFF) + 0x123) & 0xFFFFFF) | 6 << 24)
    struct.pack_into(">I", body, 0x24, 0xDF000000)
    p = program.Program("toy", 0x40, program.sha1(bytes(body)), {6: "own", 8: "draw"}, files, ranges, ops,
                        [program.Root("ROOT_DL", 0x20, "dl")])
    return p, src, bytes(body)


def test_program():
    p, src, body = toy_program()
    check(p.check() == [], f"a sound program checks: {p.check()}")
    text = p.text()
    q = program.Program.parse(text)
    check(q.text() == text and q.ops == p.ops and q.files == p.files, "a program read back is the same")
    check(text.splitlines()[0].startswith("# Generated by"), "a program's first line says what wrote it")
    check(program.apply(p, {"t:src": src}) == body, "a program applied gives its piece")
    check(p.defines("FOREIGN_TOY") == [("FOREIGN_TOY_SIZE", 0x40), ("FOREIGN_TOY_ROOT_DL", 0x20)], "its defines")
    elsewhere = bytearray(src)
    elsewhere[0x80] ^= 0xFF
    check(program.apply(p, {"t:src": bytes(elsewhere)}) == body,
          "a source that differs only where the piece doesn't read is taken (its ranges' sha1s)")
    inside = bytearray(src)
    inside[0x18] ^= 0xFF
    raises(lambda: program.apply(p, {"t:src": bytes(inside)}), "a source that differs where it's read is refused")
    raises(lambda: program.apply(p, {}), "a missing source is refused")

    def broken(**change):
        q = program.Program.parse(text)
        for k, v in change.items():
            setattr(q, k, v)
        return q.check()

    check(broken(ops=p.ops + [("zero", 0x30, 0x8)]), "a byte written twice is refused")
    check(broken(ops=[o for o in p.ops if o[0] != "zero"]), "bytes no op writes are refused")
    check(broken(ops=p.ops + [("reloc", 0x28, 6, 0)]), "a reloc on a word no copy wrote is refused")
    over = p.ops + [("put32", 0x28, (1, 2, 3))]
    check(broken(ops=over) == ["put32 writes 16 bytes, over its budget of 4"],
          f"put32 over its budget (1/16 of the piece) is refused: {broken(ops=over)}")
    check(broken(ranges=[]), "a copy no range hashes is refused")
    short = [program.Range("t:src", 0x10, 0x20, program.sha1(src[0x10:0x30]))]
    check(any("under 64 bytes" in b for b in broken(ranges=short)), f"a range under {program.RANGE_MIN} bytes is "
          f"refused (its sha1 would give its bytes away): {broken(ranges=short)}")
    beside = [program.Range("t:src", 0x18, 0x40, program.sha1(src[0x18:0x58]))]
    check(any("no range line hashes it" in b for b in broken(ranges=beside)), "a copy reaching outside its range is "
          "refused")
    tiny = [program.File("t:src", "oot", ("dma", 9), 0x30, program.sha1(src[:0x30]))]
    check(any("under 64" in b for b in broken(files=tiny)), "a file under RANGE_MIN bytes is refused")
    # The ranges' one rule (fillkit.widen_ranges): a short run widened on, then back, inside its file, and merged
    widen = fillkit.widen_ranges
    check(widen([(0x10, 0x20)], 0x100) == [(0x10, 0x40)] and widen([(0xF8, 8)], 0x100) == [(0xC0, 0x40)] and
          widen([(0, 8), (0x20, 8)], 0x100) == [(0, 0x60)] and widen([(0x40, 0x80)], 0x100) == [(0x40, 0x80)] and
          widen([(0, 0x10), (0x10, 0x10)], 0x100) == [(0, 0x40)], "short runs widened to RANGE_MIN and merged")
    check(broken(size=0x44), "a size that isn't a multiple of 16 is refused")
    raises(lambda: program.Program.parse(text.replace("reloc", "transform")), "an op the format doesn't have")
    raises(lambda: program.Program.parse(text.replace("format mmwtf-fill 2", "format mmwtf-fill 9")),
           "another format is refused")
    raises(lambda: program.Program.parse(text.replace("format mmwtf-fill 2", "format mmwtf-fill 1")),
           "the format before the base op is refused")
    # A data root's size: kept by the text, its header's NAME_SIZE
    sized = program.Program.parse(text + "root LIGHTS 0x30 data 0x10\n")
    check(sized.check() == [] and sized.roots[-1] == program.Root("LIGHTS", 0x30, "data", 0x10) and
          ("FOREIGN_TOY_LIGHTS_SIZE", 0x10) in sized.defines("FOREIGN_TOY"), "a data root's size, and its define")
    check(program.Program.parse(text + "root LIGHTS 0x30 data 0x20\n").check(), "a data root past the piece refused")
    # The bases: a reloc into another segment needs one; a based piece bases its own segment on itself
    check(broken(ops=p.ops + [("base", 6, "toy")]) == [], "a piece based on itself")
    check(broken(ops=p.ops + [("base", 6, "other")]), "bases with none naming the piece itself refused")
    check(broken(ops=p.ops + [("base", 8, "toy")]), "a base for a draw-time segment refused")
    q = program.Program.parse(text)
    q.segments[2], q.holders[2] = "piece", "scene"
    check(q.check(), "a segment another piece holds, with no base naming it, refused")
    q.ops = q.ops + [("base", 6, "toy"), ("base", 2, "scene")]
    check(q.check() == [] and program.Program.parse(q.text()).text() == q.text(), "a based program read back")
    body2 = program.based(q, body, {"toy": 0x80, "scene": 0x40})
    check(struct.unpack_from(">I", body2, 8)[0] == struct.unpack_from(">I", body, 8)[0] + 0x80 and
          program.unbased(q, body2, {"toy": 0x80, "scene": 0x40}) == body, "based and unbased")
    raises(lambda: program.unbased(q, body, {"toy": 0x200000, "scene": 0x40}), "unbased refuses a word below its base")


def srcs_bytes(srcs):
    return {src.name: src.data for src in srcs.values()}


def object_packer(d, keep, far="near"):
    srcs = {6: pack.Source("t:obj", "oot", ("dma", 5), d), 4: pack.Source("t:keep", "oot", ("dma", 1), keep)}
    p = pack.Packer("t_obj", srcs, seg=6, draw=(8, 0xD))
    p.dl("TAIL_DL", a6(O_TAIL))
    tree = p.skeleton("SKEL", a6(O_SKEL), limb="lod", far=far)
    counts = p.collision("COL", a6(O_COL))
    return p, tree, counts


def test_pack():
    d, keep = build_object()
    p, tree, counts = object_packer(d, keep)
    check(tree == [(1, 0xFF), (0xFF, 2), (0xFF, 0xFF)], f"the skeleton's tree {tree}")
    check(counts == dict(vertices=4, polygons=2, waterboxes=0, surfaces=2, bgcams=1), f"the collision {counts}")
    piece = p.pack()
    pr = piece.program
    check(pr.check() == [] and piece.size % 16 == 0, f"the piece's program checks: {pr.check()}")
    srcs = {"t:obj": d, "t:keep": keep}
    check(program.apply(program.Program.parse(pr.text()), srcs) == piece.image,
          "the program, written and read back, applied to the sources rebuilds the piece")
    check(all(dst % 16 == s % 16 for _, s, _, dst in piece.layout), "every range keeps its source's alignment")
    runs = [o[4] for o in pr.ops if o[0] == "copy"]
    check(min(r.length for r in pr.ranges) >= program.RANGE_MIN and min(runs) < program.RANGE_MIN,
          f"every gated range {program.RANGE_MIN} bytes or more, its short copies' runs (the shortest 0x{min(runs):X}) "
          f"widened inside their files: {[hex(r.length) for r in pr.ranges]}")
    check(piece.map(6, O_GAP) is None and piece.map(6, O_FAR) is None, "the gap and the far list aren't kept")
    check(piece.size < O_SIZE, f"the piece is smaller than the object: 0x{piece.size:X}")
    check({f.name for f in pr.files} == {"t:obj", "t:keep"}, "both sources are named")
    a = piece.audit()
    check(set(a.refs) <= {6, 8, 0xD} and 4 not in a.refs, f"no reference left to segment 4: {dict(a.refs)}")
    src_walk = gbi.Walk({6: d, 4: keep}, draw=(8, 0xD))
    for root in (O_TAIL, O_MAIN, O_SUB):
        src_walk.run(a6(root))
    check(a.signature() == src_walk.signature() and len(a.tris) == 10,  # tail 1, main 7 (with its tail), sub 2
          "the piece's lists draw exactly what the source's do (positions, uvs, colours, matrices, texture bytes)")
    roots = piece.roots
    check(set(roots) == {"TAIL_DL", "SKEL", "COL"} and roots["TAIL_DL"] == piece.map(6, O_TAIL), f"roots {roots}")
    sk = roots["SKEL"]
    table = struct.unpack_from(">I", piece.image, sk)[0]
    limb0 = struct.unpack_from(">I", piece.image, (table & 0xFFFFFF))[0] & 0xFFFFFF
    near, far = struct.unpack_from(">II", piece.image, limb0 + 8)
    check(table >> 24 == 6 and near == far == a6(piece.map(6, O_MAIN)), "the far list is pointed at the near one")
    col = oot.Collision(piece.image, roots["COL"], 6)
    check((col.n_vertices, col.n_polygons, len(col.surfaces), len(col.bgcams)) == (4, 2, 2, 1),
          "the packed collision reads back")
    check(col.bgcams[0][2] == a6(piece.map(6, O_CAMDATA)), "its camera's data pointer is relocated")
    p2, _, _ = object_packer(d, keep, far="keep")
    check(p2.pack().map(6, O_FAR) is not None, "far lists are kept unless made the near ones")
    raises(lambda: pack.Packer("x", {6: pack.Source("t:obj", "oot", ("dma", 5), d)}, draw=(8, 0xD)).dl(
        "M", a6(O_MAIN)), "a list reading a segment the piece wasn't given is refused", (ValueError,))

    # Packed for another segment (out_seg: adult Link drawn through 0x0E): the same bytes but each own pointer's
    # segment byte, its map and roots at 0x0E, drawn the same
    srcs = {6: pack.Source("t:obj", "oot", ("dma", 5), d), 4: pack.Source("t:keep", "oot", ("dma", 1), keep)}
    pe = pack.Packer("t_obj", srcs, seg=6, draw=(8, 0xD), out_seg=0xE)
    pe.dl("TAIL_DL", a6(O_TAIL))
    pe.skeleton("SKEL", a6(O_SKEL), limb="lod", far="near")
    pe.collision("COL", a6(O_COL))
    pE = pe.pack()
    sites = {o[1] for o in pE.program.ops if o[0] == "reloc"}
    diff = [i for i in range(piece.size) if piece.image[i] != pE.image[i]]
    check(pE.size == piece.size and diff and all(i in sites and piece.image[i] == 6 and pE.image[i] == 0xE
                                                 for i in diff),
          "packed at 0x0E: the same bytes but the segment byte of each own pointer")
    check(pE.seg == 0xE and pE.program.segments.get(0xE) == "own" and 6 not in pE.program.segments and
          all(o[2] == 0xE for o in pE.program.ops if o[0] == "reloc") and pE.program.check() == [],
          f"its program's map and relocs are segment 0x0E's: {pE.program.segments}")
    ae = pE.audit()
    check(set(ae.refs) <= {0xE, 8, 0xD} and ae.signature() == src_walk.signature() and pE.roots == piece.roots and
          all(a >> 24 == 0xE for _, a in pE.dl_roots), "walked at 0x0E it draws what the source does")
    check(program.apply(program.Program.parse(pE.program.text()), srcs_bytes(srcs)) == pE.image,
          "its program rebuilds it")
    raises(lambda: pack.Packer("x", srcs, seg=6, draw=(8, 0xD), out_seg=0xD), "an output segment set at draw time",
           (ValueError,))
    raises(lambda: pack.Packer("x", srcs, seg=6, draw=(8, 0xD), out_seg=4), "an output segment the piece reads",
           (ValueError,))

    # A run reshaped (Packer.xform: the awakened Master Sword's blade): its copy split around an xform op, the image
    # the transform's, the program (written and read back) rebuilding it, the rest of the piece unchanged
    taper = (0, 1, 500, 500, 1000, 1000)
    px, _, _ = object_packer(d, keep)
    px.xform("vtx_taper", a6(O_VTX), 0x80, taper)
    pX = px.pack()
    at = piece.map(6, O_VTX)
    xf = [o for o in pX.program.ops if o[0] == "xform"]
    check(xf == [("xform", "vtx_taper", "t:obj", O_VTX, 0x80, at, 0x80, taper)] and pX.program.check() == [],
          f"one xform op over the vertices, the copy around it split: {xf}")
    check(pX.image[at:at + 0x80] == fillkit.xform_vtx_taper(d[O_VTX:O_VTX + 0x80], taper) and
          pX.image[:at] == piece.image[:at] and pX.image[at + 0x80:] == piece.image[at + 0x80:],
          "the vertices tapered, every other byte as the plain piece's")
    check(program.apply(program.Program.parse(pX.program.text()), srcs_bytes(srcs)) == pX.image,
          "its program, written and read back, rebuilds the reshaped piece")
    pbad, _, _ = object_packer(d, keep)
    pbad.xform("vtx_taper", a6(O_LIMBS), 0x10, taper)  # a limb: a pointer word in the run
    raises(pbad.pack, "a transformed run holding a pointer word is refused", (ValueError,))
    raises(lambda: object_packer(d, keep)[0].xform("vtx_taper", a6(O_VTX), 0x80, (1, 2)),
           "a transform given the wrong count of params is refused", (ValueError,))

    # A room's lists reading its scene's file: the scene piece takes what they read there, the room's pointers into
    # it are relocated into the scene piece
    scene = bytearray(0x100)
    for i in range(3):
        scene[0x10 + 16 * i:0x20 + 16 * i] = struct.pack(">hhhHhhBBBB", i, 2 * i, 0, 0, 0, 0, 9, 9, 9, 9)
    scene[0x40:0x60] = bytes(range(0x20))
    scene[0x80:0x98] = VTX(0x02000010, 3) + TRI1(0, 1, 2) + END  # its vertices after 16 unread bytes: they move
    room = bytearray(0x100)
    room[0:0x40] = (SETTIMG(0, 2, 1, 0x02000040) + SETTILE(0, 2, 7) + LOADBLOCK(7, 16) + SETTILE(0, 2, 0) +
                    VTX(0x03000080, 3) + TRI1(0, 1, 2) + DL(0x02000080) + END)
    for i in range(3):
        room[0x80 + 16 * i:0x90 + 16 * i] = struct.pack(">hhhHhhBBBB", 5, i, 7, 0, 1, 1, 1, 1, 1, 1)
    scene, room = bytes(scene), bytes(room)
    rp = pack.Packer("t_room", {3: pack.Source("t:room", "oot", ("dma", 8), room)}, seg=3,
                     external={2: (scene, None)})
    rp.dl("ENTRY0_OPA_DL", 0x03000000)
    sp = pack.Packer("t_scene", {2: pack.Source("t:scene", "oot", ("dma", 7), scene)}, seg=2)
    sp.adopt(rp.walk)
    scene_piece = sp.pack()
    rp.external[2] = (scene, scene_piece)
    room_piece = rp.pack()
    check(scene_piece.map(2, 0) is None or scene_piece.map(2, 0x40) is not None, "the scene piece keeps the texture")
    a = room_piece.audit(others=(scene_piece,))
    rw = gbi.Walk({2: scene, 3: room})
    rw.run(0x03000000)
    check(a.signature() == rw.signature() and len(a.tris) == 2, "the room drawn against its scene piece is the same")
    check(room_piece.program.count("reloc") == 3 and scene_piece.program.count("reloc") == 1,
          "the room's pointers into the scene and into itself, and the scene list's own, are relocated")
    rpr = room_piece.program
    check(rpr.bases == {3: "t_room", 2: "t_scene"} and rpr.segments.get(2) == "piece" and rpr.holders == {2: "t_scene"}
          and rpr.check() == [] and program.Program.parse(rpr.text()).text() == rpr.text(),
          "a room reading its scene's piece is based: its own segment on itself, segment 2 on the scene's piece")
    # Based, as the patcher writes them after the mod's headers: the lists walked in the files as the game has them
    # (each hole at its offset of its file) draw the same
    sp2 = pack.Packer("t_scene", {2: pack.Source("t:scene", "oot", ("dma", 7), scene)}, seg=2, based=True)
    sp2.adopt(rp.walk)
    scene_based = sp2.pack()
    check(scene_based.program.bases == {2: "t_scene"} and scene_based.program.count("reloc") == 1 and
          scene_based.image == scene_piece.image, "a based scene piece: its pointers all relocated, its own based")
    offs = {"t_scene": 0x30, "t_room": 0x50}
    scene_file = bytes(0x30) + program.based(scene_based.program, scene_based.image, offs)
    room_file = bytes(0x50) + program.based(rpr, room_piece.image, offs)
    fw = gbi.Walk({2: scene_file, 3: room_file})
    fw.run(0x03000000 + 0x50)
    check(fw.signature() == rw.signature(), "the based room in its file, beside its based scene file, draws the same")


def test_oot():
    d, keep = build_object()
    hdr = struct.pack(">BBHI", 0x15, 0, 0, 0x13) + struct.pack(">BBHI", 0x04, 2, 0, 0x02000040) + \
        struct.pack(">BBHI", 0x14, 0, 0, 0)
    cmds = oot.commands(hdr, 0, 2)
    check([x.code for x in cmds] == [0x15, 0x04, 0x14] and cmds[1].d1 == 2, "a header's commands")
    raises(lambda: oot.commands(b"\x30" + bytes(7), 0, 2), "a header command the reader doesn't know is refused")
    raises(lambda: oot.commands(hdr[:16], 0, 2), "a header with no END is refused")
    w0 = surface0(3, 7, 5, 0, 9, 11, 1, 0)
    w1 = surface1(13, 2, 21, 40, 1, 3, 33, 0)
    f = oot.surface_fields(w0, w1)
    check((f["bgcam"], f["exit"], f["floor_type"], f["wall_type"], f["floor_property"], f["soft"]) ==
          (3, 7, 5, 9, 11, 1), f"SURFACETYPE0's fields read back: {f}")
    check((f["material"], f["floor_effect"], f["light"], f["echo"], f["hookshot"], f["conveyor_speed"],
           f["conveyor_direction"]) == (13, 2, 21, 40, 1, 3, 33), "SURFACETYPE1's fields read back")
    check(oot.surface_problems(f) == [], "every value of it means the same in MM")
    col = oot.Collision(d, O_COL, 6)
    check((col.n_vertices, col.n_polygons, len(col.surfaces), len(col.bgcams)) == (4, 2, 2, 1), "collision counts")
    check(col.exits() == [1] and dict(col.conveyors) == {1: 1} and col.problems() == [],
          "its conveyor floor into exit 1, and nothing that means something else")
    d3, _ = build_object(material=3, vib_flag=0x4000)
    col3 = oot.Collision(d3, O_COL, 6)
    check(col3.problems() == ["surface type 0: material 3", "1 polygons with mm_only_4000"],
          f"OoT's material 3 (JABU) and MM's own flag bit are refused: {col3.problems()}")
    check(col3.problems(allowed={("material", 3), "mm_only_4000"}) == [], "unless the description maps them")
    shape0 = bytearray(0x40)
    shape0[0:12] = struct.pack(">BB2xII", 0, 1, 0x03000010, 0x03000018)
    shape0[0x10:0x18] = struct.pack(">II", 0x03000100, 0)
    rs = oot.RoomShape(bytes(shape0), 0)
    check(rs.type == 0 and rs.entries == [(0x03000100, 0)] and rs.lists() == [0x03000100], "room shape type 0")
    shape2 = bytearray(0x40)
    shape2[0:12] = struct.pack(">BB2xII", 2, 1, 0x03000010, 0x03000020)
    shape2[0x10:0x20] = struct.pack(">3hhII", 0, 0, 0, 500, 0x03000200, 0x03000300)
    check(oot.RoomShape(bytes(shape2), 0).entries == [(0x03000200, 0x03000300)], "room shape type 2 (cullable)")
    shape2[0] = 1
    raises(lambda: oot.RoomShape(bytes(shape2), 0), "room shape type 1 (a prerendered background) is refused")
    limb, flex, limbs = oot.skeleton(d, O_SKEL)
    check(limb == "lod" and flex == 2 and len(limbs) == 3 and limbs[0].dls == (a6(O_MAIN), a6(O_FAR)),
          "a LOD skeleton told by its limbs' spacing")
    std = bytearray(d)
    std[O_TABLE:O_TABLE + 12] = struct.pack(">III", a6(O_LIMBS), a6(O_LIMBS + 0xC), a6(O_LIMBS + 0x18))
    check(oot.skeleton(bytes(std), O_SKEL)[0] == "standard", "a standard one too")
    std[O_TABLE:O_TABLE + 12] = struct.pack(">III", a6(O_LIMBS), a6(O_LIMBS + 0xC), a6(O_LIMBS + 0x20))
    raises(lambda: oot.skeleton(bytes(std), O_SKEL), "limbs of no one spacing need their type given")
    # An object's piece checks its roots as the ROM has them: a skeleton's limb and flex counts, a list root opening
    # as a list does, the draw-time segments a root may read
    class FakeOot:
        def object_source(self, ref):
            return pack.Source("t:" + ref, "oot", ("dma", 5 if ref == "OBJ" else 1), d if ref == "OBJ" else keep)

    def obj_piece(**kw):
        return oot.ObjectPiece("t_obj", "OBJ", draw=(8, 0xD), reads={4: "KEEP"}, **kw).pack(FakeOot())

    good = obj_piece(skeletons=[("SKEL", O_SKEL, "lod")], limbs=3, flex=2, dls=[("MAIN_DL", O_MAIN)], far="near",
                     out_seg=0xE)
    check(good.seg == 0xE and good.program.segments.get(0xE) == "own", "an object's piece packed for segment 0x0E")
    raises(lambda: obj_piece(skeletons=[("SKEL", O_SKEL, "lod")], limbs=4), "a skeleton of another limb count",
           (ValueError,))
    raises(lambda: obj_piece(skeletons=[("SKEL", O_SKEL, "lod")], flex=3), "a skeleton of another flex count",
           (ValueError,))
    raises(lambda: obj_piece(dls=[("SUB_DL", O_SUB)]), "a root that opens with a vertex load, not as a list",
           (ValueError,))
    raises(lambda: obj_piece(dls=[("MAIN_DL", O_MAIN)], root_draw=(0xC,)), "a root calling a draw-time segment its "
           "piece's roots may not read", (ValueError,))
    check(obj_piece(dls=[("MAIN_DL", O_MAIN)], root_draw=(8, 0xD)).roots.get("MAIN_DL") is not None,
          "a root reading only the segments its piece allows")
    check(oot.lookup(oot.OBJECT_NAMES, "OBJECT_TOKI_OBJECTS", "object") == 0x5E and
          oot.lookup(oot.SCENE_NAMES, "tokinoma_scene", "scene") == 0x43 and
          oot.lookup(oot.SCENE_NAMES, "SCENE_TEMPLE_OF_TIME", "scene") == 0x43 and
          oot.lookup(oot.OBJECT_NAMES, "0x14", "object") == 0x14, "names and ids")
    check(len(oot.OBJECT_NAMES) == oot.US10["object_rows"] and len(oot.SCENE_NAMES) == oot.US10["scene_rows"],
          "a name for every object row and scene")
    raises(lambda: oot.lookup(oot.OBJECT_NAMES, "OBJECT_NOTHING", "object"), "an unknown name is refused")


# --- Super Mario 64: a tiny Fast3D encoder, a geo layout, level scripts, an animation table and a sound bank, all
# the test's own, laid out as a small ROM the whole reader (sm64.Sm64) runs on

def F_VTX(addr, n, v0=0):
    return c(0x04 << 24 | (n - 1) << 20 | v0 << 16 | n * 16, addr)


def F_TRI1(x, y, z):
    return c(0xBF << 24, x * 10 << 16 | y * 10 << 8 | z * 10)


def F_DL(addr, branch=False):
    return c(0x06 << 24 | (1 << 16 if branch else 0), addr)


def F_LIGHT(addr, slot, size=16):
    return c(0x03 << 24 | (0x86 + 2 * slot) << 16 | size, addr)


def F_GEOMODE(setting, bits):
    return c((0xB7 if setting else 0xB6) << 24, bits)


F_END = c(0xB8 << 24)
F_TEXRECT = c(0xE4 << 24) + c(0xB4 << 24, 0x00100020) + c(0xB3 << 24, 0x04000400)
F_COMBINE = c(0xFC << 24 | 0x127E24, 0xFFFFF9FC)


def a4(off):
    return 0x04000000 | off


# Segment 4: vertices, two lights (ambient then diffuse, as a Lights1), a texture, and five lists
S_VTX, S_LIGHT_A, S_LIGHT_B, S_TEX = 0x000, 0x140, 0x160, 0x180
S_TORSO, S_HEAD, S_SUB, S_HAND, S_WING, S_SIZE = 0x200, 0x260, 0x2A0, 0x300, 0x340, 0x400


def build_seg4():
    d = bytearray(S_SIZE)
    for i in range(20):
        struct.pack_into(">hhhHhhBBBB", d, S_VTX + 16 * i, 4 * i, -i, 2 * i, 0, 32 * i, 16 * i, 10, 20, 30, 255)
    d[S_LIGHT_A:S_LIGHT_A + 24] = bytes(range(1, 25))
    d[S_LIGHT_B:S_LIGHT_B + 24] = bytes(range(31, 55))
    d[S_TEX:S_TEX + 0x20] = bytes(range(0x40, 0x60))
    # The torso loads the lights; the head draws in them (one state), then calls a textured sub list
    torso = (F_LIGHT(a4(S_LIGHT_A + 8), 0) + F_LIGHT(a4(S_LIGHT_A), 1) + F_COMBINE + F_VTX(a4(S_VTX), 4) +
             F_TRI1(0, 1, 2) + F_TRI1(1, 2, 3) + F_END)
    head = F_VTX(a4(S_VTX + 0x40), 3, 13) + F_TRI1(13, 14, 15) + F_DL(a4(S_SUB)) + F_TEXRECT + F_END
    sub = (SETTIMG(0, 2, 1, a4(S_TEX)) + SETTILE(0, 2, 7) + LOADBLOCK(7, 16) + SETTILE(0, 2, 0) +
           SETTILESIZE(0, 4, 4) + F_VTX(a4(S_VTX + 0x80), 3) + F_TRI1(0, 1, 2) + F_END)
    hand = F_LIGHT(a4(S_LIGHT_B + 8), 0) + F_VTX(a4(S_VTX + 0xB0), 3) + F_TRI1(2, 1, 0) + F_DL(a4(S_SUB), True)
    wing = F_VTX(a4(S_VTX + 0xE0), 3) + F_TRI1(0, 1, 2) + F_END
    for off, b in ((S_TORSO, torso), (S_HEAD, head), (S_SUB, sub), (S_HAND, hand), (S_WING, wing)):
        assert len(b) <= 0x60 and not any(d[off:off + len(b)])
        d[off:off + len(b)] = b
    return bytes(d)


def geo_cmd(cmd, p=0, h=0, *words, halves=()):
    return bytes((cmd, p)) + struct.pack(">h", h) + b"".join(struct.pack(">h", x) for x in halves) + \
        b"".join(struct.pack(">I", w) for w in words)


GF_ASM, GF_SWITCH, GF_HIDES, GF_HELD, GF_CAMERA = 0x80000010, 0x80000020, 0x80000030, 0x80000040, 0x80000050
TEST_FUNCTIONS = {GF_ASM: ("test_asm", "asm", (), None), GF_SWITCH: ("test_switch", "switch", ("a", "b"), None),
                  GF_HIDES: ("test_cap", "switch", ("on", "off"), "TRANSLATE_ROTATE"),
                  GF_HELD: ("test_held", "held", (), None)}
G_SUB1, G_SUB2 = 0x200, 0x240


def build_geo():
    """A geo layout using every command (each size of each), in segment 0x17: a root of nodes the body doesn't draw,
    then four parts (a root, a torso, its head with a switch and wings, a hand) and a part at each of two distances"""
    a17 = lambda off: 0x17000000 | off  # noqa: E731
    OPEN, CLOSE = geo_cmd(0x04), geo_cmd(0x05)
    main = (geo_cmd(0x0B) + OPEN +
            geo_cmd(0x08, 0, 2, halves=(0, 0, 320, 240)) + geo_cmd(0x09, 0, 100) +
            geo_cmd(0x0A, 0, 45, halves=(100, 0)) +
            geo_cmd(0x0A, 1, 45, GF_CAMERA, halves=(100, 0)) + geo_cmd(0x0C, 1) +
            geo_cmd(0x0F, 0, 1, GF_CAMERA, halves=(0, 0, 0, 0, 0, 0)) + geo_cmd(0x19, 0, 1, GF_CAMERA) +
            geo_cmd(0x1A, 0, 0, 0) + geo_cmd(0x1E, 0, 0, 0) + geo_cmd(0x1F, 0, 0, 0, 0, 0) + geo_cmd(0x1B, 0, 1) +
            geo_cmd(0x06, 0, 1) + geo_cmd(0x07, 0, 1) + geo_cmd(0x20, 0, 300) + geo_cmd(0x17) +
            geo_cmd(0x16, 0, 1, halves=(180, 100)) +
            geo_cmd(0x13, 1, 0, 0, halves=(0, 0)) + OPEN +                          # part 0, the root
            geo_cmd(0x00, 0, 0, a17(G_SUB1)) +                                    # a call: END comes back
            geo_cmd(0x02, 1, 0, a17(G_SUB2)) +                                    # a branch RETURN comes back from
            geo_cmd(0x10, 0x00, 0, halves=(1, 2, 3, 4, 5, 6)) + geo_cmd(0x10, 0x10, 1, halves=(2, 3)) +
            geo_cmd(0x10, 0x20, 1, halves=(2, 3)) + geo_cmd(0x10, 0x30, 90) +
            geo_cmd(0x1D, 0, 0, 0x10000) +
            geo_cmd(0x13, 1, 5, a4(S_TORSO), halves=(0, 0)) + OPEN +               # part 1, the torso
            geo_cmd(0x18, 0, 0, GF_ASM) +
            geo_cmd(0x13, 1, 7, 0, halves=(0, 0)) + OPEN +                          # part 2, the head
            geo_cmd(0x0E, 0, 0, GF_HIDES) + OPEN +
            geo_cmd(0x15, 1, 0, a4(S_HEAD)) + geo_cmd(0x15, 1, 0, a4(S_HAND)) + CLOSE +
            geo_cmd(0x10, 0x84, 0, a4(S_WING), halves=(0, 0, 0, 0, 0, 0)) +       # the wings, layer 4, hidden
            CLOSE +
            geo_cmd(0x13, 1, 9, 0, halves=(1, 1)) + OPEN +                          # part 3, the hand
            geo_cmd(0x0E, 0, 1, GF_SWITCH) + OPEN +
            geo_cmd(0x1D, 0x81, 0, 0x10000, a4(S_HAND)) + geo_cmd(0x15, 1, 0, a4(S_TORSO)) + CLOSE +
            geo_cmd(0x1C, 0, 1, GF_HELD, halves=(2, 3)) + CLOSE +
            geo_cmd(0x0D, 0, 0, halves=(-100, 100)) + OPEN + geo_cmd(0x13, 1, 0, a4(S_WING), halves=(0, 0)) +
            CLOSE +
            geo_cmd(0x0D, 0, 0, halves=(100, 500)) + OPEN + geo_cmd(0x13, 1, 0, a4(S_SUB), halves=(0, 0)) + CLOSE +
            CLOSE + CLOSE + CLOSE + geo_cmd(0x01))
    sub1 = (geo_cmd(0x14, 0, 1, halves=(2, 3)) + geo_cmd(0x14, 0x80, 1, 0, halves=(2, 3)) + geo_cmd(0x01))
    sub2 = (geo_cmd(0x11, 0, 1, halves=(2, 3)) + geo_cmd(0x11, 0x80, 1, 0, halves=(2, 3)) +
            geo_cmd(0x12, 0, 1, halves=(2, 3)) + geo_cmd(0x12, 0x80, 1, 0, halves=(2, 3)) +
            geo_cmd(0x10, 0x90, 1, 0, halves=(2, 3)) + geo_cmd(0x1D, 0x80, 0, 0x10000, 0) + geo_cmd(0x03))
    assert len(main) <= G_SUB1 and len(sub1) <= G_SUB2 - G_SUB1
    d = bytearray(0x300)
    d[0:len(main)] = main
    d[G_SUB1:G_SUB1 + len(sub1)] = sub1
    d[G_SUB2:G_SUB2 + len(sub2)] = sub2
    return bytes(d)


def level_cmd(cmd, length, h=0, *words, bytes_=None):
    head = bytes((cmd, length)) + (bytes_ if bytes_ is not None else struct.pack(">h", h))
    return head + b"".join(struct.pack(">I", w) for w in words)


SM_ENTRY, SM_SCRIPTS, SM_SEG4, SM_GEO, SM_TEX = 0x1000, 0x1100, 0x2000, 0x3000, 0x3400
SM_ANIMS, SM_CTL, SM_TBL, SM_FIXED, SM_SIZE = 0x4000, 0x4800, 0x4C00, 0x4E00, 0x5000
SM_TABLE = dict(entry=(SM_ENTRY, SM_ENTRY + 0x40), mario_model=1, mario_geo=0x17000000, anim_table=SM_ANIMS,
                anims=4, ctl=SM_CTL, tbl=SM_TBL, banks=1)


def build_anims():
    """Four animations of two parts (9 channels): a once one (some channels held, some moving and clamped), one with
    no horizontal translation, one with no vertical, one with none"""
    out, rows = bytearray(8 + 8 * 4), []
    struct.pack_into(">II", out, 0, 4, 0)
    for k, flags in enumerate((0x01, 0x08, 0x10, 0x40)):
        channels = [(3, 0), (1, 3), (2, 4)] + [(1, 6)] * 3 + [(4, 7), (1, 6), (1, 11)]
        values = [10, 20, 30, 40, 50, 60, 0, 100, 200, 300, 400, 7]
        body = ANIM_HEAD(flags, 189, 0, 0, 4, 2, 0x18 + 4 * 9, 0x18, 0) + \
            b"".join(struct.pack(">HH", *ch) for ch in channels) + struct.pack(">%dh" % len(values), *values)
        rows.append((len(out), len(body)))
        out += body + bytes(-len(body) % 4)
    for k, row in enumerate(rows):
        struct.pack_into(">II", out, 8 + 8 * k, *row)
    return bytes(out)


def ANIM_HEAD(flags, divisor, start, loop_start, loop_end, bones, values_at, index_at, length):
    return struct.pack(">hhhhhhIII", flags, divisor, start, loop_start, loop_end, bones, values_at, index_at, length)


TUNE_16K, TUNE_22K = 0x3F000000, 0x3F3066BD  # 0.5 and about 0.689 (22,050 Hz at 32,000)


def build_sound():
    """A .ctl of one bank: three instruments (the second empty) and a drum; two samples (one looped, with its state),
    each with its book; a .tbl of one sample file holding their frames"""
    body = bytearray(0x200)
    I0, I2, DRUMS, DRUM, SA, SB, BA, BB, LA, LB = 0x10, 0x30, 0x50, 0x58, 0x70, 0x88, 0xA0, 0xF0, 0x120, 0x130
    struct.pack_into(">IIII", body, 0, DRUMS, I0, 0, I2)
    struct.pack_into(">BBBBI" + "II" * 3, body, I0, 0, 0, 127, 10, 0, 0, 0, SA, TUNE_16K, 0, 0)
    struct.pack_into(">BBBBI" + "II" * 3, body, I2, 0, 0, 127, 10, 0, SB, TUNE_22K, SB, TUNE_22K, 0, 0)
    struct.pack_into(">I", body, DRUMS, DRUM)
    struct.pack_into(">BBBxII", body, DRUM, 10, 64, 0, SA, TUNE_16K)
    struct.pack_into(">IIIII", body, SA, 0, 0x10, LA, BA, 18)     # frames at 0x10 of the sample file: 2 frames
    struct.pack_into(">IIIII", body, SB, 0, 0x00, LB, BB, 9)      # frames at 0: 1 frame
    struct.pack_into(">ii", body, BA, 2, 2)
    struct.pack_into(">ii", body, BB, 2, 1)
    struct.pack_into(">IIi", body, LA, 0, 32, 0)
    struct.pack_into(">IIi", body, LB, 0, 16, -1)
    ctl = struct.pack(">hhII", 1, 1, 0x10, 16 + len(body)) + bytes(4) + struct.pack(">IIII", 3, 1, 0, 0) + body
    tbl = struct.pack(">hhII", 2, 1, 0x10, 0x30) + bytes(4) + bytes(range(1, 0x31))
    return ctl, tbl, dict(sa=SA, sb=SB, ba=BA, bb=BB, la=LA, lb=LB)


def fake_sm64(entry_first=0x1B):
    """A small Mario 64 ROM: a header, the entry script (segment 0x10), the scripts it runs (segment 0x14), segment 4
    as MIO0, the geo layout raw, an animation table and the sound files"""
    rom_ = bytearray(SM_SIZE)
    struct.pack_into(">I", rom_, 0, 0x80371240)
    rom_[0x20:0x34] = b"SUPER MARIO 64      "
    rom_[0x3B:0x3F] = b"NSME"
    seg4 = mio0_encode(build_seg4())
    geo = build_geo()
    s14 = lambda off: 0x14000000 | off  # noqa: E731
    entry = (level_cmd(entry_first, 4) +
             level_cmd(0x00, 0x10, 0x14, SM_SCRIPTS, SM_SCRIPTS + 0x100, s14(0)) +   # EXECUTE the scripts
             level_cmd(0x03, 4, 1) + level_cmd(0x05, 8, 0, 0x10000014))              # SLEEP, then JUMP to itself
    scripts = bytearray(0x100)
    main = (level_cmd(0x18, 0x0C, 4, SM_SEG4, SM_SEG4 + len(seg4)) +
            level_cmd(0x17, 0x0C, 0x17, SM_GEO, SM_GEO + len(geo)) +
            level_cmd(0x0C, 0x0C, 0, 1, s14(0x80), bytes_=bytes((0, 0))) +             # JUMP_IF: both ways
            level_cmd(0x06, 8, 0, s14(0xA0)) +                                          # JUMP_LINK: the model
            level_cmd(0x21, 8, (4 << 12) | 0x20, a4(S_WING)) +                          # a model of a list, layer 4
            level_cmd(0x16, 0x10, 0, 0x80400000, SM_FIXED, SM_FIXED + 0x20) +
            level_cmd(0x13, 4, 1) + level_cmd(0x02, 4))                                 # SET_REG, EXIT
    other = level_cmd(0x1A, 0x0C, 9, SM_TEX, SM_TEX + 0x40) + level_cmd(0x02, 4)
    model = level_cmd(0x22, 8, 1, 0x17000000) + level_cmd(0x07, 4)
    scripts[0:len(main)] = main
    scripts[0x80:0x80 + len(other)] = other
    scripts[0xA0:0xA0 + len(model)] = model
    rom_[SM_ENTRY:SM_ENTRY + len(entry)] = entry
    rom_[SM_SCRIPTS:SM_SCRIPTS + 0x100] = scripts
    rom_[SM_SEG4:SM_SEG4 + len(seg4)] = seg4
    rom_[SM_GEO:SM_GEO + len(geo)] = geo
    rom_[SM_TEX:SM_TEX + 0x40] = mio0_encode(bytes(range(0x30)))[:0x40].ljust(0x40, b"\0")
    anims = build_anims()
    rom_[SM_ANIMS:SM_ANIMS + len(anims)] = anims
    ctl, tbl, _ = build_sound()
    rom_[SM_CTL:SM_CTL + len(ctl)] = ctl
    rom_[SM_TBL:SM_TBL + len(tbl)] = tbl
    return bytes(rom_), seg4, geo


def test_fast3d():
    seg4 = build_seg4()
    w = gbi.Fast3D({4: seg4}, geometry=gbi.G_LIGHTING, numlights=1)
    for root in (S_TORSO, S_HEAD):
        w.run(a4(root))
    # torso 2 + head 1 + its sub list 1; the head's draws in the torso's lights
    check(len(w.tris) == 4 and w.vtx_loads == 3 and w.calls == 1, f"Fast3D: {len(w.tris)} triangles, "
          f"{w.vtx_loads} loads, {w.calls} calls")
    check(w.unlit_by_light == 0 and w.lit_tris == 4, "lights loaded by one list light the next (one state)")
    light = (a4(S_LIGHT_A + 8), a4(S_LIGHT_A))
    check([m[0] for m in w.materials] == [light] * 4, f"each triangle's lights: {w.materials}")
    check(w.light_sets == set(light), "the lights loaded")
    alone = gbi.Fast3D({4: seg4}, geometry=gbi.G_LIGHTING, numlights=1)
    alone.run(a4(S_HEAD))
    check(alone.unlit_by_light == 2, f"the head run alone draws before any light: {alone.unlit_by_light}")
    check(alone.materials[1][2] is not None and alone.materials[0][2] is None, "the sub list's triangle is textured")
    kinds = {(r.start, r.end, r.kind) for r in w.reads}
    for want in ((S_LIGHT_A + 8, S_LIGHT_A + 24, "mem"), (S_LIGHT_A, S_LIGHT_A + 16, "mem"),
                 (S_TEX, S_TEX + 0x20, "tex"), (S_VTX + 0x40, S_VTX + 0x70, "vtx")):
        check(want in kinds, f"the Fast3D walk reads {want}")
    ops = {(s.op, s.target) for s in w.sites}
    check({(0x03, a4(S_LIGHT_A)), (0x04, a4(S_VTX + 0x40)), (0x06, a4(S_SUB)), (0xFD, a4(S_TEX))} <= ops,
          "its pointer words: lights, vertices, a call, a texture")
    check(not any(s.target == 0x00100020 for s in w.sites), "a texture rectangle's half-words aren't addresses")
    tri = w.tris[2]
    check([v[2:5] for v in tri] == [(4 * i, -i, 2 * i) for i in (4, 5, 6)], "the head's corners from slots 13-15")
    branch = gbi.Fast3D({4: seg4})
    branch.run(a4(S_HAND))
    check(len(branch.tris) == 2 and branch.calls == 1, "a branch (G_DL, no push) runs its list and ends this one")
    s = gbi.summary(w)
    check(s["lights"] == 2 and s["materials"] == 2 and s["unlit_by_light"] == 0, f"the summary's lights {s}")

    def walk(data, root):
        gbi.Fast3D({4: data}).run(a4(root))

    for what, cmd in (("F3DEX2's G_TRI1 (0x05)", c(0x05 << 24)), ("F3DEX2's G_SETOTHERMODE_L (0xE2)", c(0xE2 << 24)),
                      ("a G_VTX past slot 16", F_VTX(a4(S_VTX), 3, 14)),
                      ("a G_VTX whose length isn't its count's", c(0x04 << 24 | 2 << 20 | 0x20, a4(S_VTX))),
                      ("a triangle index not ten times a slot", c(0xBF << 24, 5 << 16 | 10 << 8 | 20)),
                      ("a pointer into a segment not given", F_VTX(0x05000000, 3))):
        bad = bytearray(seg4)
        bad[S_WING:S_WING + 16] = cmd + F_END
        raises(lambda: walk(bytes(bad), S_WING), f"Fast3D refuses {what}")
    bad = bytearray(seg4)
    bad[S_WING:S_WING + 8] = F_DL(a4(S_WING))
    raises(lambda: walk(bytes(bad), S_WING), "a list nested past Fast3D's 10-deep stack is refused")
    deep = gbi.Fast3D({4: bytes(bad)})
    try:
        deep.run(a4(S_WING))
    except gbi.GbiError as e:
        check("(10)" in str(e), f"Fast3D's stack is 10 deep: {e}")


def test_pack_fast3d():
    """The packer on Mario 64's kind of piece (made up): lists walked as Fast3D and converted to F3DEX2 in place as
    they're filled (fillkit's f3d_to_f3dex2: its pointer words kept, relocated after), joints read from a geo layout
    into a data root of the piece's own (geo_joints), a number root, and the piece drawn through another segment"""
    seg4, geo = build_seg4(), build_geo()
    srcs = {4: pack.Source("sm64:seg4", "sm64", ("mio0", SM_SEG4, SM_SEG4 + 0x80), seg4),
            0x17: pack.Source("sm64:geo", "sm64", ("raw", SM_GEO, SM_GEO + len(geo)), geo)}

    def packer():
        return pack.Packer("t", srcs, seg=4, out_seg=0x0E, walker=gbi.Fast3D,
                           walker_args=dict(geometry=gbi.G_LIGHTING, numlights=1))

    p = packer()
    p.dl("TORSO", a4(S_TORSO))
    end = max(r.end for r in p.walk.reads if r.kind == "dl")
    p.xform("f3d_to_f3dex2", a4(S_TORSO), end - S_TORSO, (1,))
    parts = sm64.Body(sm64.Geo({4: seg4, 0x17: geo}, 0x17000000), functions=TEST_FUNCTIONS).parts
    lo = min(pt.at for pt in parts) & 0xFFFFFF
    hi = max(pt.at for pt in parts) & 0xFFFFFF
    p.derive("JOINTS", 0x17000000 | lo, hi + 12 - lo, "geo_joints",
             (len(parts),) + tuple((pt.at & 0xFFFFFF) - lo for pt in parts))
    p.number("PARTS", len(parts))
    piece = p.pack()
    check(not piece.program.check(), f"the converted piece's program is sound: {piece.program.check()}")
    check({o[1] for o in piece.program.ops if o[0] == "xform"} == {"f3d_to_f3dex2", "geo_joints"} and
          {f.name for f in piece.program.files} == {"sm64:seg4", "sm64:geo"},
          "its ops: the lists converted and the joints derived, from both its sources")
    roots = {r.name: r for r in piece.program.roots}
    check(roots["PARTS"].kind == "number" and roots["PARTS"].offset == 5 and roots["JOINTS"].kind == "data" and
          roots["JOINTS"].size == 32, f"its roots: {roots}")
    j = roots["JOINTS"].offset
    check(struct.unpack_from(">15h", piece.image, j) == (0, 0, 0, 5, 0, 0, 7, 0, 0, 9, 1, 1, 0, 0, 0),
          "the joints, each part's (x, y, z) from its parent in draw order")
    a = gbi.Fast3D({4: seg4}, geometry=gbi.G_LIGHTING, numlights=1)
    a.run(a4(S_TORSO))
    b = gbi.Walk({0x0E: piece.image}, strict=True)
    b.run(piece.dl_roots[0][1])
    check(a.signature() == b.signature() and len(b.tris) == 2 and b.refs == Counter({0x0E: 4}),
          "the converted torso walked as F3DEX2 draws the source's triangles, every pointer into segment 0x0E")
    vtx = [s for s in b.sites if s.op == gbi.G_VTX]
    check(len(vtx) == 1 and vtx[0].target >> 24 == 0x0E, "its G_VTX's address relocated over the converted word")
    # The eye check's walks (render.py, kit.py sm64 render): the same looks (lights by slot, the combiner's cycle 1)
    la = render.Fast3DLook({4: seg4}, geometry=gbi.G_LIGHTING, numlights=1)
    la.run(a4(S_TORSO))
    lb = render.F3dex2Look({0x0E: piece.image}, strict=True, numlights=1, geometry=gbi.G_LIGHTING)
    lb.run(piece.dl_roots[0][1])
    amb, ((diffuse, direction),) = la.looks[0][2]
    check(la.looks == lb.looks and len(la.looks) == 2 and amb == (1, 2, 3) and diffuse == (9, 10, 11) and
          direction == (17, 18, 19), "the source's and the converted torso's looks: its lights loaded by slot, the "
          "ambient after the diffuse")
    q = packer()
    q.dl("TORSO", a4(S_TORSO))
    q.xform("vtx_taper", a4(S_TORSO), 0x40, (0, 1, 1000, 1000, 1000, 1000))
    raises(lambda: q.pack(), "a transform that doesn't keep its words, over pointer words, is refused",
           (pack.PackError,))
    raises(lambda: packer().derive("J", 0x17000000, 0x10, "f3d_to_f3dex2", (1,)),
           "a derived root by a transform that keeps its words is refused", (pack.PackError,))


def test_sm64_render():
    """render.py's pieces for Mario 64's body: a part posed from its parent (SM64's joint, then Rz Ry Rx), a vertex lit
    by its own lights, and cycle 1 of a combiner, each worked by hand"""
    m = render.sm64_pose([None, 0], [(0, 0, 0), (10, 0, 0)], (1, 2, 3), [(0, 16384, 0), (0, 0, 0)])
    p = render.apply(m[1], (0, 0, 0))
    check(all(abs(a - b) < 1e-6 for a, b in zip(p, (1, 2, -7))),
          f"a child 10 along x, its root at (1, 2, 3) turned 90 degrees about y: at (1, 2, -7) ({p})")
    lights = ((10, 20, 30), (((100, 100, 100), (0, 0, 127)),))
    check(render._lit((0, 0, 2), lights, 7) == (110, 120, 130, 7), "lit facing its light: the ambient plus the diffuse")
    check(render._lit((0, 0, -1), lights, 255) == (10, 20, 30, 255), "lit facing away: the ambient alone")
    check(render._lit((0, 0, 1), ((200, 200, 200), lights[1]), 255)[0] == 255, "lit past 255: clamped")
    shade = ((("0", "0", "0", "SHADE"), ("0", "0", "0", "SHADE")))
    blend = ((("TEXEL0", "SHADE", "TEXEL0_ALPHA", "SHADE"), ("0", "0", "0", "1")))
    s, tex = (40, 80, 120, 200), (240, 0, 0, 255)
    check(render._cc(shade, s, tex, (0,) * 4, (0,) * 4) == [40, 80, 120, 200], "G_CC_SHADE: the shade")
    check(render._cc(blend, s, tex, (0,) * 4, (0,) * 4) == [240, 0, 0, 255] and
          render._cc(blend, s, tex[:3] + (0,), (0,) * 4, (0,) * 4) == [40, 80, 120, 255],
          "a decal blended on the shade by its texel's alpha: the texel where it's whole, the shade where it's clear")


def test_geo():
    seg4, geo_data = build_seg4(), build_geo()
    segs = {4: seg4, 0x17: geo_data}
    g = sm64.Geo(segs, 0x17000000)
    check(set(g.counts) == {v[0] for v in sm64.GEO.values()}, "every geo command parsed: " +
          ", ".join(sorted({v[0] for v in sm64.GEO.values()} - set(g.counts))))
    check(len(g.roots) == 1 and g.roots[0].name == "NODE_START", "the layout's one root")
    sizes = {k: v for k, v in g.counts.items()}
    check(sizes["TRANSLATE_ROTATE"] == 6 and sizes["SCALE"] == 3 and sizes["BILLBOARD"] == 2 and
          sizes["TRANSLATE"] == 2 and sizes["ROTATE"] == 2 and sizes["CAMERA_FRUSTUM"] == 2,
          f"the commands of two sizes, each: {sizes}")
    check(g.functions[GF_CAMERA] == 3 and g.functions[GF_SWITCH] == 1, "the functions the layout names")
    dls = {t for _, k, t in g.sites if k == "dl"}
    check({a4(S_TORSO), a4(S_HEAD), a4(S_HAND), a4(S_WING), a4(S_SUB)} == dls, f"the lists it names: {dls}")
    b = sm64.Body(g, functions=TEST_FUNCTIONS)
    check([(p.index, p.parent) for p in b.parts] == [(0, None), (1, 0), (2, 1), (3, 1), (4, 1)],
          f"the parts and their parents, the near one at distance 0: {[(p.index, p.parent) for p in b.parts]}")
    check([p.joint for p in b.parts[:4]] == [(0, 0, 0), (5, 0, 0), (7, 0, 0), (9, 1, 1)], "each part's joint")
    check([(u.part, u.address) for u in b.lists] == [(1, a4(S_TORSO)), (2, a4(S_HEAD)), (3, a4(S_HAND)),
                                                     (4, a4(S_WING))],
          f"the lists drawn (case 0 of each switch, the wings hidden): {[hex(u.address) for u in b.lists]}")
    check(b.lists[2].via == ("SCALE",), "a list drawn through a scale node")
    check([(c.function, c.case, c.cases) for c in b.choices] == [("test_cap", 0, 2), ("test_switch", 0, 2)],
          "the switches' choices")
    check(b.asms == [(1, "test_asm", 0)] and b.held == [(3, "test_held", 0)], "its functions on their parts")
    far = sm64.Body(g, cases={"test_cap": 1, ("test_switch", 1): 1}, distance=200, wings=True,
                    functions=TEST_FUNCTIONS)
    check([(u.part, u.address, u.layer) for u in far.lists] == [(1, a4(S_TORSO), 1), (2, a4(S_HAND), 1),
                                                                (2, a4(S_WING), 4), (3, a4(S_TORSO), 1),
                                                                (4, a4(S_SUB), 1)],
          f"other cases, the wings and the far part: {[(u.part, hex(u.address), u.layer) for u in far.lists]}")
    check([u.layer for u in far.draw_order()] == [1, 1, 1, 1, 4], "drawn by layer, then in order")
    w, per_part, spans = sm64.draw_body(b, segs)
    check(per_part == [0, 2, 2, 2, 1] and len(w.tris) == 7 and w.unlit_by_light == 0,
          f"the body drawn with one state: {per_part}")
    raises(lambda: sm64.Body(g), "a geo function the reader doesn't know is refused", (sm64.Sm64Error,))
    check(sm64.Body(g, strict=False).unknown[GF_ASM] == 1, "not strict, it's counted")
    raises(lambda: sm64.Body(g, cases={"test_switch": 2}, functions=TEST_FUNCTIONS), "a case a switch lacks",
           (sm64.Sm64Error,))
    for what, at, cmd in (("a geo command the reader doesn't know", 0, b"\x21\0\0\0"),
                          ("a RETURN with no branch", 0, geo_cmd(0x03)),
                          ("a CLOSE with no node open", 0, geo_cmd(0x05)),
                          ("a geo layout in a segment not given", 0, geo_cmd(0x02, 0, 0, 0x05000000))):
        bad = bytearray(geo_data)
        bad[at:at + len(cmd)] = cmd
        raises(lambda: sm64.Geo({4: seg4, 0x17: bytes(bad)}, 0x17000000), f"{what} is refused", (sm64.Sm64Error,))
    loop = geo_cmd(0x02, 0, 0, 0x17000000)
    raises(lambda: sm64.Geo({0x17: loop}, 0x17000000, max_commands=100), "a layout that runs on is refused",
           (sm64.Sm64Error,))
    # A body piece's level of detail and the parts it leaves out (a far piece's head), refused before any ROM is read
    raises(lambda: sm64.BodyPiece("t_far", {"own": {}}, [("DL_A", 1, "own")], lod="far"),
           "a body piece at a level of detail SM64 lacks is refused", (sm64.Sm64Error,))
    raises(lambda: sm64.BodyPiece("t_far", {"own": {}}, [("DL_A", 1, "own"), ("DL_HEAD", 3, "own")], lod="medium",
                                  exclude={3}), "a body piece naming a list of a part it leaves out is refused",
           (sm64.Sm64Error,))


def test_sm64():
    data, seg4, geo_data = fake_sm64()
    sm = sm64.Sm64(data, table=SM_TABLE)
    check(sm.rom.identity["game"] == "sm64" and not sm.rom.identity["known"], "a Mario 64 ROM of the test's own")
    sc = sm.scripts()
    check(sc.loads == {sm64.Load("raw", 0x14, SM_SCRIPTS, SM_SCRIPTS + 0x100),
                       sm64.Load("mio0", 4, SM_SEG4, SM_SEG4 + len(seg4)),
                       sm64.Load("raw", 0x17, SM_GEO, SM_GEO + len(geo_data)),
                       sm64.Load("mio0", 9, SM_TEX, SM_TEX + 0x40)},
          f"the level scripts' loads, both ways of the JUMP_IF: {sc.loads}")
    check(sc.fixed == {(SM_FIXED, SM_FIXED + 0x20)} and sc.unreadable == 0, "a FIXED_LOAD's range")
    check(set(sc.models) == {1, 0x20} and sc.models[0x20][0].layer == 4 and sc.models[0x20][0].kind == "dl",
          "the models: one from a geo layout (in a JUMP_LINK), one from a list with its layer")
    m = sm.model()
    check(m.address == 0x17000000 and sm.model_segments() == {4: ("mio0", SM_SEG4, SM_SEG4 + len(seg4)),
                                                              0x17: ("raw", SM_GEO, SM_GEO + len(geo_data))},
          "MODEL 1's geo, and the two segments it and its lists are in")
    src = sm.sources()
    check(src[4].locator == ("mio0", SM_SEG4, SM_SEG4 + len(seg4)) and src[4].data == build_seg4() and
          src[4].game == "sm64", "its segments as a packer's sources (the fill's locators)")
    body = sm64.Body(sm.geo(), functions=TEST_FUNCTIONS)
    check(len(body.parts) == 5, "its body through the ROM")
    t = sm.anims()
    a = t.anim(0)
    check(len(t) == 4 and (a.flags, a.divisor, a.frames, a.bones, a.n_values, a.moving) == (1, 189, 4, 2, 12, 3),
          f"the animation table: {len(t)}; anim 0's header and channels")
    check([a.value(0, f) for f in range(5)] == [10, 20, 30, 30, 30] and a.value(6, 9) == 400 and a.value(1, 2) == 40,
          "a channel's value at a frame, its last past its count")
    check(a.pose(1) == ((20, 40, 60), [(0, 0, 0), (200, 0, 7)]), f"a pose: {a.pose(1)}")
    check([t.anim(k).translation(0) for k in range(4)] == [(10, 40, 50), (0, 40, 0), (10, 0, 50), (0, 0, 0)],
          "the flags drop the horizontal, the vertical, or all of the root's translation")
    check(sm64.flag_names(0x09) == ["once", "no horizontal translation"], "the flags' names")
    snd = sm.sound()
    _, _, at = build_sound()
    bk = snd.bank(0)
    body_at = SM_CTL + 0x10 + 16
    check(bk["n_instruments"] == 3 and bk["instruments"][1] is None and bk["n_drums"] == 1, "a bank's instruments")
    check([s.which for s in bk["instruments"][2] if s] == ["low", "normal"] and bk["instruments"][0][1].sample.number
          == 1 and bk["instruments"][2][0].sample.number == 0 and bk["drums"][0].sample.number == 1,
          "each sound's sample, numbered by its place in the sample file")
    sa, sb = sorted(bk["samples"], key=lambda s: s.at)
    check((sa.at, sa.frames_at, sa.size, sa.book_at, sa.book_size, sa.loop_at, sa.loop_size, sa.state_at) ==
          (body_at + at["sa"], SM_TBL + 0x10 + 0x10, 18, body_at + at["ba"], 8 + 16 * 4, body_at + at["la"], 16, None),
          "an unlooped sample: its frames, book and loop in the ROM")
    check((sb.loop_count, sb.loop_size, sb.state_at, sb.book_size, sb.order, sb.predictors) ==
          (-1, 48, body_at + at["lb"] + 16, 8 + 16 * 2, 2, 1), "a looped one: its loop state's place")
    check(sm64.rate(bk["instruments"][0][1].tuning) == 16000 and sm64.rate(bk["instruments"][2][0].tuning) == 22050,
          "a tuning's rate")
    raises(lambda: sm64.Sm64(fake_sm64(entry_first=0x1C)[0], table=SM_TABLE),
           "an entry script not where the table has it is refused", (rom.RomError,))
    raises(lambda: sm64.Sm64(fake_rom()[0], table=SM_TABLE), "an OoT ROM isn't read as Mario 64", (rom.RomError,))
    bad = bytearray(data)
    struct.pack_into(">II", bad, SM_ANIMS + 8, 8 + 8 * 4, 0x2000)
    raises(lambda: sm64.AnimTable(bytes(bad), SM_ANIMS), "an animation row past the ROM is refused",
           (sm64.Sm64Error,))
    bad = bytearray(data)
    struct.pack_into(">h", bad, SM_ANIMS + struct.unpack_from(">I", bad, SM_ANIMS + 8)[0] + 10, 9)
    raises(lambda: sm64.AnimTable(bytes(bad), SM_ANIMS).anim(0), "an index past its animation is refused",
           (sm64.Sm64Error,))
    bad = bytearray(data)
    struct.pack_into(">I", bad, body_at + at["sa"] + 16, 0x40)
    raises(lambda: sm64.SoundIndex(bytes(bad), SM_CTL, SM_TBL).bank(0), "a sample's frames past its file are refused",
           (sm64.Sm64Error,))
    raises(lambda: sm64.SoundIndex(data, SM_CTL, SM_TBL, banks=38), "a sound index of another count is refused",
           (sm64.Sm64Error,))
    bad = bytearray(data)
    bad[SM_SCRIPTS + 0x0C + 1] = 0
    raises(lambda: sm64.Scripts(bytes(bad), SM_TABLE["entry"]), "a level-script command of length 0 is refused",
           (sm64.Sm64Error,))
    bad[SM_SCRIPTS + 0x0C:SM_SCRIPTS + 0x0E] = b"\x3D\x04"
    raises(lambda: sm64.Scripts(bytes(bad), SM_TABLE["entry"]), "a level-script command the reader doesn't know",
           (sm64.Sm64Error,))
    check(sm64.sample_name(8, 4) == "yahoo" and sm64.sample_name(10, 4) == "on_fire" and
          sm64.sample_name(10, 14) is None and sm64.sample_name(9, 0) is None,
          "the voice banks' names (8's, 10's first fourteen: Mario's; no other's)")


# --- with the user's OoT ROM: the designs' verified numbers

def test_with_rom(path):
    o = oot.Oot(path)
    check(o.rom.identity["known"] and o.rom.dmadata == 0x7430 and len(o.rom.entries) == 1510,
          "OoT US 1.0: its file table at 0x7430, 1510 files")
    check(len(o.objects()) == 0x192 - 20, f"the object table's set rows: {len(o.objects())}")
    s = o.scene("SCENE_TEMPLE_OF_TIME")
    check((s.index, len(s.data)) == (1152, 0x127A0), "the Temple of Time's scene: file 1152, 0x127A0 bytes")
    rooms = s.rooms()
    check([(r.index, r.vrom_end - r.vrom_start) for r in rooms] == [(1153, 0x171E0), (1154, 0x70D0)],
          "its rooms: files 1153 and 1154, 0x171E0 and 0x70D0 bytes")
    for r, (tris, verts) in zip(rooms, ((638, 1241), (410, 786))):
        w = s.room(r.n).walk()
        check((len(w.tris), len(w.vertices())) == (tris, verts),
              f"room {r.n}: {len(w.tris)} triangles, {len(w.vertices())} vertices (want {tris}, {verts})")
    col = s.collision()
    check((col.n_vertices, col.n_polygons, len(col.surfaces), len(col.bgcams)) == (534, 531, 14, 2),
          "its collision: 534 vertices, 531 polygons, 14 surface types, 2 cameras")
    check(col.problems() == [] and dict(col.conveyors) == {12: 2} and col.exits() == [1],
          "every surface value means the same in MM; the exit floor (type 12) a conveyor into exit 1")
    scene_piece, room_pieces = oot.pack_scene(o, s)
    for r, rp in zip(rooms, room_pieces):
        a = rp.audit(others=(scene_piece,))
        check(a.signature() == s.room(r.n).walk().signature(), f"room {r.n} packed draws the same")
    # The scene for a scene of the mod's own: its pieces based, each drawn the same at a hole past a header
    sp = oot.ScenePiece("t_temple", "SCENE_TEMPLE_OF_TIME", rooms=(0, 1))
    packed = sp.pack_all(o)
    check([n for n, _, _ in packed] == ["t_temple", "t_temple_room_0", "t_temple_room_1"] and sp.names == [
        n for n, _, _ in packed], "a ScenePiece's pieces: its scene file's, then each room's")
    sizes = [p.size for _, _, p in packed]
    check(sizes == [0x87B0, 0x16AD0, 0x67A0], "its pieces' sizes: " + ", ".join("0x%X" % z for z in sizes))
    progs = [p.program for _, _, p in packed]
    check(all(not pr.check() for pr in progs), "their programs check: " + "; ".join(
        "; ".join(pr.check()) for pr in progs))
    check(progs[0].bases == {2: "t_temple"} and progs[1].bases == {3: "t_temple_room_0", 2: "t_temple"} and
          progs[2].bases == {3: "t_temple_room_1", 2: "t_temple"}, "each based on itself, a room's segment 2 on "
          "the scene file's piece")
    roots = {r.name: r for r in progs[0].roots}
    check(roots["LIGHT_SETTINGS"].size == 13 * oot.LIGHT_SETTING and roots["COLLISION"].kind == "collision",
          "the scene file piece's roots: its collision, and its 13 light settings with their size")
    offsets = {"t_temple": 0x40, "t_temple_room_0": 0x80, "t_temple_room_1": 0xC0}
    images = {}
    for (n, _, p), pr in zip(packed, progs):
        srcs = {f.name: o.rom.file(f.locator[1]) for f in pr.files}
        check(program.apply(program.Program.parse(pr.text()), srcs) == p.image, f"{n}: its program rebuilds it")
        images[n] = program.based(pr, p.image, offsets)
        check(program.unbased(pr, images[n], offsets) == p.image, f"{n}: based and unbased again, the same bytes")
    for r, (n, _, p) in zip(rooms, packed[1:]):
        segs = {2: bytes(0x40) + images["t_temple"], 3: bytes(offsets[n]) + images[n]}
        w = gbi.Walk(segs, draw=oot.SCENE_DRAW)
        for root in p.program.roots:
            w.run((3 << 24) | (offsets[n] + root.offset))
        check(w.signature() == s.room(r.n).walk().signature(), f"{n}: based, at its hole's offset, drawn the same")
    # The calls into the draw-time segments, and what draws after each (the scene's materials are chosen from them)
    calls = {n: s.room(n).walk(calls=True).call_sites for n in (0, 1)}
    by_seg = {n: Counter(cs.target for cs in calls[n]) for n in calls}
    check(by_seg == {0: {0xA: 5, 0xB: 4, 8: 1, 9: 1, 0xC: 1}, 1: {0xD: 1}},
          f"its 13 calls into segments 8 to 0xD: {by_seg}")
    env = sum(cs.env and "ENV_ALPHA" in cs.reads for n in calls for cs in calls[n])
    prim = sorted(cs.target for n in calls for cs in calls[n] if cs.prim)
    check(env == 11 and prim == [8, 9, 0xB, 0xB, 0xB, 0xB, 0xC, 0xD] and
          all(cs.cycle is None and cs.prim_set for n in calls for cs in calls[n]) and
          not any(cs.env_set for n in calls for cs in calls[n]),
          f"11 read the environment's alpha after the call ({env}); 8, 9, 0xB, 0xC and 0xD's the primitive colour "
          f"({prim}), each after a list of the room's set it; no list of the rooms' sets the environment colour or "
          f"the cycle type (the game's)")
    # Its collision's floors, spawns and exit floor (the landmarks a description is checked against)
    spawns, entrances = s.spawns(), s.entrances()
    check(len(spawns) == 8 and len(entrances) == 8 and len(col.vertices) == 534 and len(col.polygons) == 531,
          "8 spawns and entrances; the collision's vertices and polygons read")
    on_floor = [sp_.index for sp_ in spawns if col.floor_at(*sp_.pos) is not None]
    check(on_floor == list(range(8)), f"every spawn over a floor of the scene's collision: {on_floor}")
    check([p.index for p in col.exit_polygons(1)] == [479, 480], "exit 1's floor: polygons 479 and 480")
    check([(t.front, t.back) for t in s.transition_places()] == [(0, 1)], "one door between rooms 0 and 1")
    boy = o.object_source("OBJECT_LINK_BOY")
    keep = o.object_source("OBJECT_GAMEPLAY_KEEP")
    limb, flex, limbs = oot.skeleton(boy.data, 0x377F4)
    check((limb, flex, len(limbs)) == ("lod", 18, 21), "adult Link: 21 LOD limbs, 18 with lists")
    near_t = near_v = 0
    for lb in limbs:
        if lb.dls[0]:
            w = gbi.Walk({6: boy.data, 4: keep.data}, draw=oot.SKELETON_DRAW)
            w.run(lb.dls[0])
            near_t += len(w.tris)
            near_v += len(w.vertices())
    check((near_t, near_v) == (735, 1049), f"adult Link's near meshes: {near_t} triangles, {near_v} vertices")
    adult = oot.ObjectPiece("t_link_adult", "OBJECT_LINK_BOY", skeletons=[("SKEL", 0x377F4, "lod")], far="near",
                            reads={4: "OBJECT_GAMEPLAY_KEEP"}, draw=oot.SKELETON_DRAW).pack(o)
    check(4 not in adult.audit().refs, "adult Link packed reads nothing of segment 4 (OoT's keep packed in)")

    # The proof piece: object_toki_objects packed from its roots (its description, tools/fills/oot_toki_objects.py),
    # applied, walked again
    import foreign  # noqa: PLC0415 - the fill's build side, which loads the pieces' descriptions

    # (a mod's own piece: the kit has none, so without its description it's skipped, as the trial and new-actor's
    # stand-ins skip it: tools/kit_parts/templates.py's KIT_FOREIGN)
    if not (Path(foreign.MOD) / foreign.FILLS / "oot_toki_objects.py").exists():
        print("   the proof piece: skipped (no tools/fills/oot_toki_objects.py: the kit has no pieces; "
              "tools/kit.py new-foreign makes one)")
        print(f"   the Temple of Time packed: scene piece 0x{scene_piece.size:X}, rooms " +
              ", ".join(f"0x{rp.size:X} ({rp.program.count('reloc')} relocations)" for rp in room_pieces) +
              f"; adult Link (body, far lists made the near ones) 0x{adult.size:X}")
        return
    d = foreign.load_description("oot_toki_objects").PIECE
    p = d.packer(o)
    piece = p.pack()
    pr = piece.program
    srcs = {f.name: o.rom.file(f.locator[1]) for f in pr.files}
    rebuilt = program.apply(program.Program.parse(pr.text()), srcs)
    a = piece.audit()
    same = a.signature() == p.walk.signature()
    check(rebuilt == piece.image and same and 4 not in a.refs and set(a.refs) <= {6, 8, 9},
          "object_toki_objects: its program rebuilds it, it draws as its source, and reads nothing of segment 4")
    src_refs = ", ".join(f"0x{k:X} {v}" for k, v in sorted(p.walk.refs.items()))
    out_refs = ", ".join(f"0x{k:X} {v}" for k, v in sorted(a.refs.items()))
    kept = {f.name: sum(o[4] for o in pr.ops if o[0] == "copy" and o[1] == f.name) for f in pr.files}
    print(f"   the proof piece {pr.name}: 0x{piece.size:X} bytes (the object is 0x{len(srcs[pr.files[0].name]):X}), "
          f"sha1 {pr.sha1}; {pr.count('copy')} copies, {pr.count('zero')} zeros, {pr.count('reloc')} relocations; "
          f"kept: " + ", ".join(f"{k} 0x{v:X}" for k, v in kept.items()))
    print(f"   its lists' segment references: in OoT's object {src_refs}; packed {out_refs} (segment 4, OoT's "
          f"gameplay_keep, packed in); {len(a.tris)} triangles, drawn the same: {same}")
    print(f"   the Temple of Time packed: scene piece 0x{scene_piece.size:X}, rooms " +
          ", ".join(f"0x{rp.size:X} ({rp.program.count('reloc')} relocations)" for rp in room_pieces) +
          f"; adult Link (body, far lists made the near ones) 0x{adult.size:X}")


# --- with the user's Mario 64 ROM: the designs' verified numbers

MARIO_PARENTS = [None, 0, 1, 2, 2, 4, 5, 6, 2, 8, 9, 10, 1, 12, 13, 14, 1, 16, 17, 18]
MARIO_HIGH = [0, 72, 118, 190, 0, 36, 28, 46, 0, 36, 28, 46, 0, 30, 20, 26, 0, 30, 20, 26]


def test_sm64_with_rom(path):
    sm = sm64.Sm64(path)
    check(sm.rom.identity["known"], "Super Mario 64 US, by its sha1")
    sc = sm.scripts()
    check(len(sc.loads) == 133 and sc.unreadable == 0, f"the level scripts: {len(sc.loads)} distinct segment loads")
    m = sm.model()
    segs = sm.model_segments()
    check(m.kind == "geo" and m.address == sm64.US["mario_geo"] and segs == sm64.US["mario_segments"],
          "MODEL_MARIO: geo 0x17002DD4, segment 4 MIO0 0x114750-0x1279B0, segment 0x17 raw 0x1279B0-0x12A7E0")
    check(len(sm.segment(*segs[4])) == 0x35378, "segment 4 decompresses to 0x35378 bytes")
    counts = {}
    for lod in ("high", "medium", "low"):
        body, w, per_part, _ = sm.body(lod=lod)
        counts[lod] = len(w.tris)
        check(len(body.parts) == 20 and [p.parent for p in body.parts] == MARIO_PARENTS,
              f"Mario's {lod} body: 20 animated parts with their parents")
        check(w.unlit_by_light == 0, f"his {lod} body drawn in the game's order: no triangle before a light")
        if lod == "high":
            check(per_part == MARIO_HIGH, f"each part's high-poly triangles: {per_part}")
            check(len(w.vertices()) == 944 and len(w.images) == 5, "944 vertices, 5 textures")
    check(counts == {"high": 752, "medium": 514, "low": 212}, f"752, 514 and 212 triangles: {counts}")
    eyes = set()
    for case in range(8):
        _, w, per_part, _ = sm.body(cases={"geo_switch_mario_eyes": case})
        eyes.add(per_part[3])
    check(eyes == {190}, "each of the eye switch's 8 heads is 190 triangles")
    alone = gbi.Fast3D(sm.segments(), geometry=sm64.INIT_GEOMETRY, numlights=sm64.INIT_LIGHTS)
    alone.run(0x040119A0)
    check(alone.unlit_by_light > 0, "his head's list run alone draws before any light (its logo takes the torso's)")
    t = sm.anims()
    check(len(t) == 209 and t.end == 0x579C16, f"the animation table: {len(t)} animations, to 0x{t.end:X}")
    every = t.all()
    check({(a.bones, a.divisor, len(a.channels)) for a in every} == {(20, 189, 63)},
          "every animation: 20 parts, 63 channels, the divisor 189")
    a0 = t.anim(0)
    check((a0.at, a0.flags, a0.loop_end, a0.values_at, a0.index_at, a0.length) ==
          (0x4EC690, 1, 34, 0x114, 0x18, 0xB40), "animation 0's header")
    snd = sm.sound()
    check((snd.ctl_revision, len(snd), snd.tbl_revision, len(snd.tbl_rows)) == (1, 38, 2, 38),
          "the sound files: 38 banks, 38 sample files")
    voice = snd.bank(8)
    vs = voice["samples"]
    check(voice["n_instruments"] == 27 and len(vs) == 27 and
          [inst[1].sample.number for inst in voice["instruments"]] == list(range(27)),
          "bank 8 (Mario's voice): 27 instruments, instrument k playing the k-th sample")
    check({(s.order, s.predictors, s.loop_count) for s in vs} == {(2, 2, 0)} and
          {sm64.rate(inst[1].tuning) for inst in voice["instruments"]} == {16000},
          "its samples: 16 kHz, order 2, 2 predictors, unlooped")
    check(voice["tbl"] == (snd.tbl + 0x74930, 0x454C0), "its sample file: 0x74930 into the .tbl, 0x454C0 bytes")
    ms = {sm64.sample_name(8, s.number): s.size // 9 * 16 * 1000 // 16000 for s in vs}
    check((ms["yahoo"], ms["here_we_go"], ms["snoring3"]) == (947, 1423, 10914),
          f"yahoo, here we go and snoring3 last 0.95, 1.42 and 10.91 s: {ms['yahoo']}, {ms['here_we_go']}, "
          f"{ms['snoring3']} ms")
    other = snd.bank(10)
    rates = Counter(sm64.rate(i[1].tuning) for i in other["instruments"] if i)
    check(other["n_instruments"] == 24 and [k for k, i in enumerate(other["instruments"]) if i is None] == [3] and
          len(other["samples"]) == 23 and rates == {16000: 14, 22050: 9},
          "bank 10: 24 instruments, slot 3 empty, 23 samples (9 at 22.05 kHz)")
    # Its first fourteen, Mario's, named by their lengths (tools/romio/sm64_names.py's VOICE_NAMES_10)
    ms10 = {sm64.sample_name(10, s.number): s.size // 9 * 16 * 1000 // 16000 for s in other["samples"]}
    check((ms10["waaaooow"], ms10["hoohoo"], ms10["dying"], ms10["mama_mia"], ms10["drowning"]) ==
          (2752, 622, 1754, 916, 1341) and len([n for n in ms10 if n]) == 14,
          f"bank 10's waaaooow, hoohoo, dying, mama mia and drowning last 2.75, 0.62, 1.75, 0.92 and 1.34 s: {ms10}")
    # (the pieces below are a mod's own, tools/fills/: the kit has none, so without their descriptions they're
    # skipped, as the proof piece is)
    if not (HERE / "fills" / "sm64_mario.py").exists():
        print("   Mario's pieces: skipped (no tools/fills/sm64_mario*.py: the kit has no pieces; tools/kit.py "
              "new-foreign makes one)")
        print(f"   Mario: geo 0x{m.address:08X}, segment 4 sha1 {rom.sha1(sm.segment(*segs[4]))[:12]}, 20 parts, "
              f"{counts['high']}/{counts['medium']}/{counts['low']} triangles; {len(t)} animations; "
              f"bank 8 {len(vs)} voice samples")
        return
    # His body as the fill's piece (tools/fills/sm64_mario.py): his lists converted and audited against the source's
    desc = load_fill("sm64_mario")
    packer = desc.PIECE.packer(sm)
    piece = packer.pack()
    kept = sum(b - a for _s, a, b, _d in piece.layout)
    roots = piece.program.roots
    check(len([r for r in roots if r.kind == "dl"]) == 19 and kept == 41472 and
          sum(1 for r in roots if r.name.startswith("PARENT_")) == 19,
          f"sm64_mario: 20 parts' joints and parents, 19 list roots, 41,472 bytes kept ({kept})")
    check(packer.audited == 3044, f"its four cases' 3,044 triangles drawn as the source's ({packer.audited})")
    # His far body as its own piece (tools/fills/sm64_mario_far.py): SM64's medium lists but the head's, which it
    # leaves out and the near piece's head stands in for (its joints the near piece's too)
    fdesc = load_fill("sm64_mario_far")
    fpacker = fdesc.PIECE.packer(sm)
    fpiece = fpacker.pack()
    fkept = sum(b - a for _s, a, b, _d in fpiece.layout)
    froots = fpiece.program.roots
    check(len(froots) == 16 and all(r.kind == "dl" for r in froots) and fkept == 16064 and
          len(fpiece.image) == 0x3EE0 and "DL_HEAD" not in {r.name for r in froots},
          f"sm64_mario_far: 16 list roots and no joints, no head, 16,064 bytes kept in 0x3EE0 ({len(froots)}, "
          f"{fkept}, 0x{len(fpiece.image):X})")
    check(fpacker.audited == 708, f"its two cases' 708 triangles drawn as the source's ({fpacker.audited})")
    # His animations as the fill's data piece (tools/fills/sm64_mario_anims.py): a row a frame of each def line's
    adesc = load_fill("sm64_mario_anims")
    apiece = adesc.PIECE.pack(sm)
    aroots = {r.name: r for r in apiece.program.roots}
    rows = sum((r.size - 16) // 128 for r in aroots.values())
    check(len(aroots) == 99 and rows == 2818 and len(apiece.image) == 0x58730,
          f"sm64_mario_anims: 99 animations, 2,818 rows, 0x58730 bytes ({len(aroots)}, {rows}, "
          f"0x{len(apiece.image):X})")
    tj = aroots["TRIPLE_JUMP"].offset
    head = struct.unpack_from(">6H", apiece.image, tj)
    a = t.anim(193)
    row = struct.unpack_from(">63h", apiece.image, tj + 16 + 128 * (18 - head[5]))
    check(head[0] == a.loop_end - head[5] and head[4] == 128 and
          list(row) == [a.value(c, 18) for c in range(63)],
          "sm64_mario_anims: the triple jump's head, and its row at frame 18 the reader's 63 channels")
    # His voice as the fill's pieces (tools/fills/sm64_mario_voice.py): each sample's frames and its book, each piece an
    # exact range of the ROM (its hole's first byte the range's)
    vdesc = load_fill("sm64_mario_voice")
    vpieces = {n: pc for n, _pk, pc in vdesc.PIECE.pack_all(sm)}
    _snd, vfound = vdesc.PIECE._found(sm)
    sizes, same = [], True
    for short, smp in vfound:
        fr, bk = vpieces[f"sm64_mario_voice_{short}"], vpieces[f"sm64_mario_voice_{short}_book"]
        sizes.append(smp.size)
        same = same and fr.image[:smp.size] == sm.data[smp.frames_at:smp.frames_at + smp.size] and \
            bk.image == sm.data[smp.book_at + 8:smp.book_at + 8 + 64]
    books = {bytes(vpieces[n].image) for n in vpieces if n.endswith("_book")}
    check(len(vpieces) == 12 and same and len(books) == 6 and sizes == [1882, 2052, 2692, 2692, 8524, 5544],
          f"sm64_mario_voice: 12 pieces, six samples' frames ({sizes} bytes) and six distinct books, each the ROM's "
          "own range")
    # His other voice lines (tools/fills/sm64_mario_voice_more.py): banks 8 and 10, each piece the ROM's own range
    mdesc = load_fill("sm64_mario_voice_more")
    mpieces = {n: pc for n, _pk, pc in mdesc.PIECE.pack_all(sm)}
    _snd, mfound = mdesc.PIECE._found(sm)
    msizes, msame = [], True
    for short, smp in mfound:
        fr, bk = mpieces[f"sm64_mario_voice_more_{short}"], mpieces[f"sm64_mario_voice_more_{short}_book"]
        msizes.append(smp.size)
        msame = msame and fr.image[:smp.size] == sm.data[smp.frames_at:smp.frames_at + smp.size] and \
            bk.image == sm.data[smp.book_at + 8:smp.book_at + 8 + 64]
    mbooks = {bytes(mpieces[n].image) for n in mpieces if n.endswith("_book")}
    check(len(mpieces) == 32 and msame and len(mbooks) == 16 and sum(msizes) == 0x23AC2,
          f"sm64_mario_voice_more: 32 pieces, 16 samples' frames (0x{sum(msizes):X} bytes) of banks 8 and 10 and 16 "
          "distinct books, each the ROM's own range")
    print(f"   Mario: geo 0x{m.address:08X}, segment 4 sha1 {rom.sha1(sm.segment(*segs[4]))[:12]}, 20 parts, "
          f"{counts['high']}/{counts['medium']}/{counts['low']} triangles; {len(t)} animations; "
          f"bank 8 {len(vs)} voice samples")


def load_fill(name):
    """A description of tools/fills/ (a piece the readers pack)"""
    import importlib.util  # noqa: PLC0415
    spec = importlib.util.spec_from_file_location("fill_" + name, HERE / "fills" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def roms_given(paths):
    """{game: path} of the ROMs given, each told by its header (any order, any of the three byte orders)"""
    out = {}
    for p in paths:
        with open(p, "rb") as f:
            head = f.read(0x40)
        try:
            code = rom.header(rom.to_z64(head))[1]
        except rom.RomError:
            sys.exit(f"{p}: not an N64 ROM")
        out[rom.GAMES.get(code[1:3], (None,))[0]] = p
    return out


def main():
    test_codec()
    test_rom()
    test_gbi()
    test_call_walk()
    test_texture_state()
    test_program()
    test_pack()
    test_oot()
    test_fast3d()
    test_geo()
    test_sm64()
    test_pack_fast3d()
    test_sm64_render()
    given = roms_given(sys.argv[1:])
    found = {}
    for game in ("oot", "sm64"):
        path = rom.rom_path(game, given.get(game))
        if path is not None and path.is_file():
            found[game] = path
    if "oot" in found:
        test_with_rom(found["oot"])
    if "sm64" in found:
        test_sm64_with_rom(found["sm64"])
    if FAILS:
        print(f"{len(FAILS)} of the readers' {CHECKS[0]} tests failed")
        sys.exit(1)
    with_roms = "".join(("; with your OoT ROM, its numbers and the proof piece" if "oot" in found else "",
                         "; with your Mario 64 ROM, Mario's numbers" if "sm64" in found else ""))
    print(f"== the readers' own tests passed ({CHECKS[0]}: codecs, ROMs, display lists (F3DEX2 and Fast3D), "
          f"programs, the packer, OoT's formats, Mario 64's{with_roms})")
    if "oot" not in found:
        print("== skipped: no Ocarina of Time ROM (MOD_OOT_ROM): the Temple of Time's and adult Link's numbers")
    if "sm64" not in found:
        print("== skipped: no Super Mario 64 ROM (MOD_SM64_ROM): Mario's parts, triangles, animations and voice")


if __name__ == "__main__":
    main()
