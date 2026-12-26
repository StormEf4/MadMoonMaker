#!/usr/bin/env python3
"""The patcher's own tests (tools/fillkit.py), on inputs the test makes itself: no ROM, no network.

    test_fill.py [DECOMP_DIR]            everything below (check.sh; check.yml also runs it on Python 3.9)
    test_fill.py --static                only the import allow-list and the Python 3.9 syntax pre-check
    test_fill.py --write-case DIR        the synthetic player's case for the browser page's test under node
                                         (tools/test_fill_page.js): DIR/files/ (a .bps and three ROMs), DIR/expected.txt
                                         and DIR/mm-mod-patcher.html (the page, built from its template)

What it proves: the Yaz0 and MIO0 decoders against hand-made streams and tiny encoders; bps_apply on patches using all
four actions (overlapping TargetCopy too) and its CRC-32 refusals; cic6105 against ipl3checksum (the decomp's venv,
when it's there; a number it computed otherwise); identify on swapped headers and other releases; the fill table and
the program text round trip; the interpreter's refusals; the fill end to end on made-up ROMs of the three games (found
through their file tables, gated by file and by range, moved files found again), partial and idempotent; the player's
paths (a folder, the command line, the browser page's Python entry).
"""

import ast
import hashlib
import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
MOD_DIR = os.path.dirname(HERE)
FILLKIT = os.path.join(HERE, "fillkit.py")
PAGE_TEMPLATE = os.path.join(HERE, "templates", "patcher", "mm-mod-patcher.html")
PAGE_MARK = "@@MMWTF_PATCHER_PY_BASE64@@"

# fillkit's import allow-list: the standard library modules Pyodide and every CPython from 3.9 have, no more (it is
# copied to players as is). A new import goes here only with a reason.
ALLOWED_IMPORTS = {"argparse", "array", "hashlib", "io", "json", "os", "struct", "sys", "zipfile", "zlib"}
PYTHON_FLOOR = (3, 9)

# cic6105 of synth_cic_rom(), as ipl3checksum 1.3.1 computes it for CIC_X105 (checked again whenever the decomp's venv
# is there)
CIC_EXPECTED = "5B832E155BCF5CE7"

FAILS = []


def load_fillkit():
    spec = importlib.util.spec_from_file_location("fillkit", FILLKIT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fk = None


def check(cond, what):
    if not cond:
        FAILS.append(what)
        print("FAIL: " + what)


def refuses(fn, words, what):
    """fn() must raise fillkit.FillError whose text has every one of words."""
    try:
        fn()
    except fk.FillError as e:
        text = str(e)
        missing = [w for w in words if w not in text]
        check(not missing, "%s: refused, but its message lacks %s: %s" % (what, missing, text))
        return text
    except Exception as e:  # noqa: BLE001 - any other exception is the bug this looks for
        check(False, "%s: raised %s, not a FillError: %s" % (what, type(e).__name__, e))
        return None
    check(False, "%s: not refused" % what)
    return None


# ------------------------------------------------------------------------------------------------- static checks

def static_checks():
    with open(FILLKIT, encoding="utf-8") as f:
        src = f.read()
    try:
        tree = ast.parse(src, feature_version=PYTHON_FLOOR)
    except SyntaxError as e:
        check(False, "fillkit.py has syntax newer than Python %d.%d: line %s: %s" % (PYTHON_FLOOR + (e.lineno, e.msg)))
        return
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                check(False, "fillkit.py line %d: a relative import (it imports nothing of the mod's)" % node.lineno)
                continue
            names = [node.module.split(".")[0]]
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in (
                "__import__", "eval", "exec"):
            check(False, "fillkit.py line %d: %s() (imports are only the allow-list's)" % (node.lineno, node.func.id))
            continue
        else:
            continue
        for name in names:
            check(name in ALLOWED_IMPORTS, "fillkit.py line %d imports %s, outside its allow-list (tools/test_fill.py"
                  " ALLOWED_IMPORTS: the standard library Pyodide and Python %d.%d have)" % (
                      (node.lineno, name) + PYTHON_FLOOR))
    # Python 3.10+ names its syntax check can't see (methods and keywords)
    for bad in (".removeprefix(", ".removesuffix(", "strict=True", ".bit_count(", "hashlib.file_digest"):
        check(bad not in src, "fillkit.py uses %s, newer than Python %d.%d" % ((bad,) + PYTHON_FLOOR))


# ------------------------------------------------------------------------------------------------- tiny encoders

def prng(seed, n):
    """Deterministic bytes on every Python (SHA-256 in counter mode)."""
    out = bytearray()
    i = 0
    while len(out) < n:
        out += hashlib.sha256(b"%s:%d" % (seed.encode(), i)).digest()
        i += 1
    return bytes(out[:n])


def lz_matches(data, max_dist, min_len, max_len):
    """Greedy LZ parse: [(literal byte) or (dist, length)], dist >= 1 (overlap allowed)."""
    heads = {}
    out = []
    i = 0
    while i < len(data):
        best = (0, 0)
        key = data[i:i + 3]
        if len(key) == 3:
            for j in reversed(heads.get(key, [])[-24:]):
                if i - j > max_dist:
                    break
                n = 0
                while n < max_len and i + n < len(data) and data[j + n] == data[i + n]:
                    n += 1
                if n > best[1]:
                    best = (i - j, n)
        if best[1] >= min_len:
            out.append(best)
            for k in range(i, i + best[1]):
                heads.setdefault(data[k:k + 3], []).append(k)
            i += best[1]
        else:
            out.append(data[i])
            heads.setdefault(key, []).append(i)
            i += 1
    return out


def yaz0_encode(data):
    toks = lz_matches(data, 0x1000, 3, 0x111)
    body = bytearray()
    for g in range(0, len(toks), 8):
        group = toks[g:g + 8]
        code = 0
        chunk = bytearray()
        for k, t in enumerate(group):
            if isinstance(t, int):
                code |= 0x80 >> k
                chunk.append(t)
            else:
                dist, n = t
                d = dist - 1
                if n >= 0x12:
                    chunk += bytes([d >> 8, d & 0xFF, n - 0x12])
                else:
                    chunk += bytes([(n - 2) << 4 | d >> 8, d & 0xFF])
        body.append(code)
        body += chunk
    return b"Yaz0" + struct.pack(">I", len(data)) + bytes(8) + bytes(body)


def mio0_encode(data):
    toks = lz_matches(data, 0x1000, 3, 18)
    bits, comp, raw = [], bytearray(), bytearray()
    for t in toks:
        if isinstance(t, int):
            bits.append(1)
            raw.append(t)
        else:
            dist, n = t
            bits.append(0)
            comp += struct.pack(">H", (n - 3) << 12 | (dist - 1))
    while len(bits) % 32:
        bits.append(0)
    layout = bytearray()
    for i in range(0, len(bits), 32):
        w = 0
        for b in bits[i:i + 32]:
            w = w << 1 | b
        layout += struct.pack(">I", w)
    comp_off = 16 + len(layout)
    raw_off = comp_off + len(comp)
    return b"MIO0" + struct.pack(">III", len(data), comp_off, raw_off) + bytes(layout) + bytes(comp) + bytes(raw)


def bps_number(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            return bytes(out)
        out.append(x)
        n -= 1


def bps_make(source, target, actions, metadata=b""):
    """A BPS patch from actions: ('sr', n), ('tr', n), ('sc', n, source offset), ('tc', n, target offset)."""
    out = bytearray(b"BPS1" + bps_number(len(source)) + bps_number(len(target)) + bps_number(len(metadata)))
    out += metadata
    o = srel = trel = 0
    for act in actions:
        kind, n = act[0], act[1]
        code = {"sr": 0, "tr": 1, "sc": 2, "tc": 3}[kind]
        out += bps_number((n - 1) << 2 | code)
        if kind == "tr":
            out += target[o:o + n]
        elif kind in ("sc", "tc"):
            rel = srel if kind == "sc" else trel
            delta = act[2] - rel
            out += bps_number((abs(delta) << 1) | (1 if delta < 0 else 0))
            if kind == "sc":
                srel = act[2] + n
            else:
                trel = act[2] + n
        o += n
    out += struct.pack("<II", zlib.crc32(source), zlib.crc32(target))
    out += struct.pack("<I", zlib.crc32(out))
    return bytes(out)


def bps_diff(source, target, block=64):
    """A plain patch: SourceRead where a block is the same, TargetRead where it isn't."""
    actions = []
    o = 0
    while o < len(target):
        n = min(block, len(target) - o)
        same = o + n <= len(source) and source[o:o + n] == target[o:o + n]
        kind = "sr" if same else "tr"
        if actions and actions[-1][0] == kind:
            actions[-1] = (kind, actions[-1][1] + n)
        else:
            actions.append((kind, n))
        o += n
    return bps_make(source, target, actions)


# ------------------------------------------------------------------------------------------------- made-up ROMs

def n64_header(rom, title, code, rev):
    rom[0:4] = b"\x80\x37\x12\x40"
    rom[0x20:0x34] = title.encode("ascii").ljust(20, b" ")
    rom[0x3B:0x3F] = code.encode("ascii")
    rom[0x3F] = rev


def zelda_rom(size, title, code, rev, files, dma_at, seed):
    """A made-up Zelda ROM: header, boot code, a file table at dma_at (makerom, boot, itself, then files), each file
    (vrom, bytes, 'yaz0' | 'raw') placed after it. Returns (rom, {vrom: (rom start, rom end)})."""
    rom = bytearray(prng(seed, size))
    n64_header(rom, title, code, rev)
    entries = [(0, 0x1060, 0, 0), (0x1060, dma_at, 0x1060, 0)]
    table_size = 16 * (len(files) + 4)
    entries.append((dma_at, dma_at + table_size, dma_at, 0))
    at = (dma_at + table_size + 0xFF) & ~0xFF
    places = {}
    for vrom, data, codec, *where in files:
        if where:
            at = where[0]
        blob = yaz0_encode(data) if codec == "yaz0" else data
        rom[at:at + len(blob)] = blob
        entries.append((vrom, vrom + len(data), at, at + len(blob) if codec == "yaz0" else 0))
        places[vrom] = (at, at + len(blob))
        at = (at + len(blob) + 0xF) & ~0xF
    assert at <= size, "the made-up ROM's files don't fit"
    for i, e in enumerate(entries + [(0, 0, 0, 0)]):
        struct.pack_into(">IIII", rom, dma_at + 16 * i, *e)
    return rom, places


def with_cic(rom):
    rom[0x10:0x18] = fk.cic6105(rom)
    return rom


def pool_record(entries, version=1, out=0):
    """The item pool's record as the build writes it (tools/fillkit.py, "The item pool"): entries [(ids, name)]"""
    rec = bytearray(b"WTF-POOL" + struct.pack(">HHHHI", version, len(entries), 0x20, 0, out) + bytes(12))
    for ids, name in entries:
        rec += bytes(ids + [0xFF] * (4 - len(ids))) + name.encode("ascii").ljust(28, b"\0")
    return rec


class Case:
    """The made-up world: an OoT and an SM64 ROM, a Majora's Mask ROM, the mod's hollow ROM and its .bps."""

    def __init__(self, oot_dma=0x7430):
        self.oot_x = prng("oot x", 0x600) + bytes(0x100) + prng("oot x2", 0x200)  # some zeros: Yaz0 runs
        self.oot_x = self.oot_x[:0x880] + b"\x06\x00\x01\x00" + self.oot_x[0x884:]  # an address word at 0x880
        # Two more, for the based pieces: into a room's own segment (3) and into its scene file's (2)
        self.oot_x = (self.oot_x[:0x8C0] + b"\x03\x00\x00\x40\x00\x00\x00\x00\x02\x00\x00\x10" +
                      self.oot_x[0x8CC:])
        self.oot_y = prng("oot y", 0x300)
        self.oot_keep = (prng("oot keep", 0x40) * 6) + prng("oot keep2", 0x140)
        self.oot, self.oot_places = zelda_rom(
            0x40000, "THE LEGEND OF ZELDA", "CZLE", 0,
            [(0x10000, self.oot_x, "yaz0"), (0x20000, self.oot_y, "raw"), (0x30000, self.oot_keep, "yaz0")],
            oot_dma, "oot rom")
        self.mario = prng("sm64 mario", 0x500) + prng("sm64 m", 0x40) * 8
        self.mario_raw = prng("sm64 raw", 0x60)
        self.sm64 = bytearray(prng("sm64 rom", 0x30000))
        n64_header(self.sm64, "SUPER MARIO 64", "NSME", 0)
        blob = mio0_encode(self.mario)
        self.mio0_at = 0x11000
        self.sm64[self.mio0_at:self.mio0_at + len(blob)] = blob
        self.mio0_end = self.mio0_at + len(blob)
        self.raw_at = 0x1F000
        self.sm64[self.raw_at:self.raw_at + 0x60] = self.mario_raw
        self.sources = [
            fk.Source("oot:x", "oot", "file", 0x10000, 0, "yaz0", len(self.oot_x), fk.sha1_hex(self.oot_x)),
            fk.Source("oot:y", "oot", "file", 0x20000, 0, "raw", len(self.oot_y), fk.sha1_hex(self.oot_y)),
            fk.Source("oot:keep", "oot", "file", 0x30000, 0, "yaz0", len(self.oot_keep),
                      fk.sha1_hex(self.oot_keep)),
            fk.Source("sm64:mario", "sm64", "range", self.mio0_at, self.mio0_end, "mio0", len(self.mario),
                      fk.sha1_hex(self.mario)),
            fk.Source("sm64:raw", "sm64", "range", self.raw_at, self.raw_at + 0x60, "raw", 0x60,
                      fk.sha1_hex(self.mario_raw)),
        ]
        self.files = {"oot:x": self.oot_x, "oot:y": self.oot_y, "oot:keep": self.oot_keep, "sm64:mario": self.mario,
                      "sm64:raw": self.mario_raw}
        self.pieces = [
            # A whole object, with a reloc and one word of the mod's own
            fk.Piece("object_test_whole", 0x900, ops=[("copy", "oot:x", 0, 0, 0x900), ("reloc", 0x880, 6, 0x40),
                                                     ("put32", 0x10, 0xDF000000)], id=0),
            # Packed from two files of OoT's: ranges of each, a run of one reshaped (vtx_taper: the patcher page's
            # test runs the transform too), a zero tail
            fk.Piece("object_test_packed", 0x400, ops=[("copy", "oot:y", 0x100, 0, 0x100),
                                                      ("xform", "vtx_taper", "oot:y", 0x200, 0x80, 0x100, 0x80,
                                                       0x10, 0x40, 850, 550, 1000, 750),
                                                      ("copy", "oot:keep", 0x40, 0x180, 0x200),
                                                      ("zero", 0x380, 0x80)], id=1, segments=(1 << 6) | (1 << 4)),
            # Mario 64's: a MIO0 block and a raw range; its id leaves a gap (marks follow the records, not the ids)
            fk.Piece("object_test_mario", 0x780, ops=[("copy", "sm64:mario", 0, 0, 0x700),
                                                     ("copy", "sm64:raw", 0, 0x700, 0x60),
                                                     ("zero", 0x760, 0x20)], id=3),
            # A scene of another game's: its scene file's piece and a room's, each at an offset of its file (after
            # the mod's header), their relocs based: the scene's into its own segment 2, the room's into its own 3
            # and into the scene file's 2
            fk.Piece("scene_test", 0x100, ops=[("copy", "oot:x", 0x800, 0, 0x100),
                                               ("reloc", 0x80, 2, self.add(0x880, 0x40)), ("base", 2, "scene_test")],
                     id=4, segments=1 << 2),
            fk.Piece("scene_test_room_0", 0x100, ops=[("copy", "oot:x", 0x800, 0, 0x100),
                                                      ("reloc", 0xC0, 3, self.add(0x8C0, 0x20)),
                                                      ("reloc", 0xC8, 2, self.add(0x8C8, 0x60)),
                                                      ("base", 3, "scene_test_room_0"), ("base", 2, "scene_test")],
                     id=5, segments=(1 << 3) | (1 << 2)),
        ]
        smap = {s.name: s for s in self.sources}
        for p in self.pieces:
            p.sha1 = fk.sha1_hex(fk.build_piece(p, smap, self.files))
        gates = fk.gate_ranges(self.pieces, self.files)
        for s in self.sources:
            s.ranges = gates.get(s.name, [])
        self.table = fk.Table(self.sources, self.pieces)
        self.table_bytes = fk.encode_table(self.table)
        # Majora's Mask: a compressed file, the static file the table is in (at 0x20, not its start), a file with a
        # hole inside the CIC's first megabyte and one with two holes past it
        mm_code = prng("mm code", 0x2000)
        static = bytearray(prng("mm static", 0x40)) + bytearray(len(self.table_bytes) + 0x40)
        static[0x20:0x20 + len(self.table_bytes)] = self.table_bytes
        # The item pool's record after it (at a word boundary): three entries, the first of two items
        self.pool_names = ["Compass and Clockwork", "Paper Mask", "Sealing Stone"]
        pool_in_static = len(static)
        static += pool_record([([0xD0, 0xD1], "Compass and Clockwork"), ([0xDB], "Paper Mask"),
                               ([0xDC, 0xDD], "Sealing Stone")])
        holes_a = bytearray(prng("mm a", 0x40)) + bytes(0x400) + prng("mm a2", 0x40)
        holes_b = bytearray(0x900) + bytearray(prng("mm b", 0x80)) + bytearray(0x7C0)
        # The scene's files: the mod's own header first, the hole after it
        scene_file = bytearray(prng("mm scene", 0x40)) + bytes(0x100) + prng("mm scene2", 0x20)
        room_file = bytearray(prng("mm room", 0x80)) + bytes(0x100)
        self.mm_files = [(0x40000, mm_code, "yaz0"), (0x60000, static, "raw"), (0x80000, holes_a, "raw", 0x80000),
                         (0xA0000, holes_b, "raw", 0x180000), (0xC0000, scene_file, "raw"),
                         (0xE0000, room_file, "raw")]
        base_files = [(0x40000, mm_code, "yaz0"), (0x60000, prng("mm static", 0x40), "raw")]
        self.mm_base = with_cic(zelda_rom(0x200000, "ZELDA MAJORA'S MASK", "NZSE", 0, base_files, 0x1A500,
                                          "mm rom")[0])
        hollow, self.mm_places = zelda_rom(0x200000, "ZELDA MAJORA'S MASK", "NZSE", 0, self.mm_files, 0x1A500,
                                           "mm rom")
        self.pool_at = self.mm_places[0x60000][0] + pool_in_static
        self.unfixed = with_cic(bytearray(hollow))  # its table's holes not yet fixed up
        self.holes = {"object_test_whole": (0xA0000, 0), "object_test_packed": (0x80000, 0x40),
                      "object_test_mario": (0xA0000, 0x980), "scene_test": (0xC0000, 0x40),
                      "scene_test_room_0": (0xE0000, 0x80)}
        self.hollow = bytearray(self.unfixed)
        fk.write_holes(self.hollow, self.holes)
        self.bps = bps_diff(self.mm_base, self.hollow)
        self.roms = {"oot": bytes(self.oot), "sm64": bytes(self.sm64)}

    def add(self, at, target):
        """A reloc's amount: the address word of oot_x at `at` made to point at `target`"""
        return (target - (struct.unpack_from(">I", self.oot_x, at)[0] & 0xFFFFFF)) & 0xFFFFFF

    def filled(self):
        rom = bytearray(self.hollow)
        fk.fill(rom, self.roms)
        return rom


def swapped(data, order):
    import array
    a = array.array("H" if order == "v64" else "I", bytes(data))
    a.byteswap()
    return a.tobytes()


# ------------------------------------------------------------------------------------------------- the tests

def test_codecs():
    # Hand-assembled streams (from the formats, not from the test's own encoder): "abc" then a copy of 9 back 3
    y = b"Yaz0" + struct.pack(">I", 12) + bytes(8) + bytes([0xE0]) + b"abc" + bytes([0x70, 0x02])
    check(fk.yaz0(y) == b"abcabcabcabc", "Yaz0: a hand-made stream (an overlapping copy)")
    # ... a three-byte copy (0x12 + n) after one literal: 1 + 0x14 bytes of 'z'
    y = b"Yaz0" + struct.pack(">I", 0x15) + bytes(8) + bytes([0x80]) + b"z" + bytes([0x00, 0x00, 0x02])
    check(fk.yaz0(y) == b"z" * 0x15, "Yaz0: a hand-made three-byte copy")
    m = b"MIO0" + struct.pack(">III", 12, 0x14, 0x16) + struct.pack(">I", 0xE0000000) + struct.pack(">H", 0x6002) + \
        b"abc"
    check(fk.mio0(m) == b"abcabcabcabc", "MIO0: a hand-made stream")
    for name, data in (("random", prng("r", 777)), ("runs", b"\0" * 300 + b"\x01" * 5 + b"\0" * 70),
                       ("pattern", (b"0123456789" * 90)[:901]), ("short", b"ab"), ("empty", b""),
                       ("long run", b"q" * 0x500), ("mixed", prng("m", 64) * 9 + prng("n", 100))):
        check(fk.yaz0(yaz0_encode(data)) == data, "Yaz0 round trip: " + name)
        check(fk.mio0(mio0_encode(data)) == data, "MIO0 round trip: " + name)
    # At an offset, as the patcher reads them out of a ROM
    blob = prng("pad", 13) + yaz0_encode(b"hello hello hello")
    check(fk.yaz0(blob, 13) == b"hello hello hello", "Yaz0 at an offset")
    refuses(lambda: fk.yaz0(yaz0_encode(prng("t", 200))[:40]), ["Yaz0", "ends early"], "Yaz0 cut short")
    refuses(lambda: fk.yaz0(b"Yaz0" + struct.pack(">I", 8) + bytes(8) + bytes([0x00, 0x70, 0x05])),
            ["before its start"], "Yaz0 copying from before its start")
    refuses(lambda: fk.mio0(mio0_encode(prng("t", 200))[:30]), ["MIO0", "ends early"], "MIO0 cut short")
    refuses(lambda: fk.yaz0(b"Yaz1" + bytes(20)), ["not Yaz0"], "not Yaz0")
    refuses(lambda: fk.mio0(b"MI00" + bytes(20)), ["not MIO0"], "not MIO0")


def test_bps():
    src = bytearray(prng("bps src", 600))
    tgt = bytearray(src)
    tgt[10:20] = b"0123456789"           # changed
    tgt[100:150] = src[300:350]          # copied from elsewhere in the source
    tgt[200:260] = b"\x07" * 60          # a run: TargetCopy overlapping what it writes
    tgt[400:450] = tgt[10:60]            # copied from earlier in the target (a backwards TargetCopy)
    tgt += b"tail!"
    actions = [("sr", 10), ("tr", 10), ("sr", 80), ("sc", 50, 300), ("sc", 50, 150), ("tr", 1), ("tc", 59, 200),
               ("sc", 140, 260), ("tc", 50, 10), ("sr", 150), ("tr", 5)]
    patch = bps_make(bytes(src), bytes(tgt), actions, metadata=b"made by the test")
    check(fk.bps_apply(bytes(src), patch) == tgt, "BPS: all four actions, overlapping TargetCopy, backwards copies")
    check(fk.bps_info(patch) == (len(src), len(tgt), zlib.crc32(src), zlib.crc32(tgt)), "BPS: its header and CRCs")
    bad = bytearray(patch)
    bad[len(bad) // 2] ^= 0xFF
    refuses(lambda: fk.bps_apply(bytes(src), bytes(bad)), ["damaged", "checksum"], "BPS: a damaged patch")
    other = bytearray(src)
    other[5] ^= 1
    refuses(lambda: fk.bps_apply(bytes(other), patch), ["isn't the one the patch was made from"],
            "BPS: another source")
    refuses(lambda: fk.bps_apply(bytes(src[:-1]), patch), ["isn't the one"], "BPS: a source of another size")
    # A patch whose own CRC is right but whose target CRC isn't: the result is refused
    wrong = bytearray(patch[:-4])
    struct.pack_into("<I", wrong, len(wrong) - 4, zlib.crc32(tgt) ^ 1)
    wrong += struct.pack("<I", zlib.crc32(wrong))
    refuses(lambda: fk.bps_apply(bytes(src), bytes(wrong)), ["wrong result"], "BPS: the target's CRC")
    # Malformed actions are refused, never an IndexError or a resized result
    ahead = bps_make(bytes(src), bytes(tgt), [("sr", 10), ("tc", 10, 15)] + [("tr", len(tgt) - 20)])
    refuses(lambda: fk.bps_apply(bytes(src), ahead), ["damaged"], "BPS: a TargetCopy from bytes not yet written")
    past = bps_make(bytes(src), bytes(tgt), [("sc", 20, len(src) - 5), ("tr", len(tgt) - 20)])
    refuses(lambda: fk.bps_apply(bytes(src), past), ["damaged"], "BPS: a SourceCopy past the source")
    refuses(lambda: fk.bps_apply(bytes(src), b"IPS1" + bytes(40)), ["isn't a BPS"], "BPS: not a BPS patch")


def synth_cic_rom():
    rom = bytearray(prng("cic", 0x101000 + 0x2000))
    n64_header(rom, "CIC TEST", "NXXE", 0)
    return rom


def ipl3checksum_of(rom, decomp):
    """ipl3checksum's CIC-6105 checksum of a ROM, run by the decomp's venv: None when it isn't there."""
    for py in (os.path.join(decomp, ".venv", "bin", "python3"), os.path.join(decomp, ".venv", "bin", "python")):
        if os.path.exists(py):
            break
    else:
        return None
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "rom.z64")
        with open(path, "wb") as f:
            f.write(rom)
        r = subprocess.run([py, "-c", "import ipl3checksum, sys\n"
                            "c = ipl3checksum.calculateChecksum(open(sys.argv[1], 'rb').read(), "
                            "ipl3checksum.CICKind.CIC_X105)\nprint('%08X%08X' % c)", path],
                           capture_output=True, text=True)
    if r.returncode:
        return None
    return r.stdout.strip()


def test_cic(decomp):
    rom = synth_cic_rom()
    got = fk.cic6105(rom).hex().upper()
    check(got == CIC_EXPECTED, "cic6105 on the made-up ROM: %s, not ipl3checksum's %s" % (got, CIC_EXPECTED))
    theirs = ipl3checksum_of(rom, decomp) if decomp else None
    if theirs is None:
        print("== cic6105 against ipl3checksum: its recorded number (no decomp venv here)")
    else:
        check(got == theirs, "cic6105 against ipl3checksum now: %s, not %s" % (got, theirs))
        rom2 = bytearray(rom)
        rom2[0x80000] ^= 0x5A  # a byte inside the checksummed megabyte changes it, and they still agree
        check(fk.cic6105(rom2).hex().upper() == ipl3checksum_of(rom2, decomp) != got,
              "cic6105 against ipl3checksum on a changed ROM")
        print("== cic6105 against ipl3checksum: they agree")
    refuses(lambda: fk.cic6105(bytes(0x1000)), ["too small"], "cic6105 on a small ROM")


def test_identify():
    base = bytearray(prng("ident", 0x2000))
    for title, code, rev, game, label in (
            ("THE LEGEND OF ZELDA", "CZLE", 1, "oot", "Ocarina of Time (US 1.1)"),
            ("THE LEGEND OF ZELDA", "CZLE", 2, "oot", "Ocarina of Time (US 1.2)"),
            ("THE LEGEND OF ZELDA", "CZLJ", 0, "oot", "Ocarina of Time (Japan 1.0)"),
            ("SUPER MARIO 64", "NSMJ", 3, "sm64", "Super Mario 64 (Japan (Shindou))"),
            ("SUPER MARIO 64", "NSMP", 0, "sm64", "Super Mario 64 (Europe)"),
            ("ZELDA MAJORA'S MASK", "NZSP", 1, "mm", "Majora's Mask (Europe 1.1)"),
            ("ZELDA MAJORA'S MASK", "NZSE", 7, "mm", "Majora's Mask (US, revision 7)")):
        rom = bytearray(base)
        n64_header(rom, title, code, rev)
        for order in ("z64", "v64", "n64"):
            data = bytes(rom) if order == "z64" else swapped(rom, order)
            info = fk.identify(data, "x." + order)
            check(info.game == game and info.label() == label and info.order == order and not info.exact,
                  "identify %s %s: %s, %s" % (label, order, info.label(), info.order))
            check(info.data == bytes(rom), "identify %s %s: its .z64 form" % (label, order))
            if game != "mm":
                check("checked one by one" in info.note and fk.NEEDED[game] in info.note,
                      "identify %s: its note names what the mod needs: %s" % (label, info.note))
    info = fk.identify(b"\x01\x02\x03\x04" * 0x500, "notes.txt")
    check(info.game is None and "not an N64 ROM" in info.describe(), "identify: not a ROM")
    rom = bytearray(base)
    n64_header(rom, "PILOTWINGS64", "NPWE", 0)
    check(fk.identify(bytes(rom)).game is None, "identify: another game")
    # The title when the game id isn't one of the three's
    n64_header(rom, "THE LEGEND OF ZELDA", "NXXE", 0)
    check(fk.identify(bytes(rom)).game == "oot", "identify: by its title")
    check(fk.to_z64(swapped(rom, "v64")) == bytes(rom) and fk.to_z64(swapped(rom, "n64")) == bytes(rom),
          "to_z64 on both swaps")


def test_table_and_programs(case):
    table = fk.decode_table(case.table_bytes)
    check(table.sources == case.sources and table.pieces == case.pieces, "the table round trip: sources and pieces")
    check(table.marks == [0] * len(case.pieces) and table.size == len(case.table_bytes),
          "the table round trip: marks and size")
    check(fk.encode_table(table) == case.table_bytes, "the table encodes to the same bytes again")
    check(case.table_bytes[:8] == b"WTF-FILL" and struct.unpack_from(">H", case.table_bytes, 8)[0] == 2,
          "the table's magic and version")
    bad = bytearray(case.table_bytes)
    bad[0x50] ^= 1
    refuses(lambda: fk.decode_table(bytes(bad)), ["CRC-32"], "a damaged table")
    newer = bytearray(case.table_bytes)
    struct.pack_into(">H", newer, 8, 3)
    refuses(lambda: fk.decode_table(bytes(newer)), ["format 3", "format 2", "newer build", "same build"],
            "a table of format 3")
    older = bytearray(case.table_bytes)
    struct.pack_into(">H", older, 8, 1)
    refuses(lambda: fk.decode_table(bytes(older)), ["format 1", "format 2", "older build"], "a table of format 1")
    # An op of a kind this patcher doesn't know: refused by name (its piece, its kind), never skipped
    unknown = bytearray(case.table_bytes)
    o_ops = struct.unpack_from(">I", unknown, 0x28)[0]
    unknown[o_ops] = 9
    struct.pack_into(">I", unknown, 0x10, 0)
    struct.pack_into(">I", unknown, 0x10, zlib.crc32(bytes(unknown[:struct.unpack_from(">I", unknown, 0x38)[0]])))
    refuses(lambda: fk.decode_table(bytes(unknown)), ["object_test_whole", "kind 9", "never skipped", "6 base"],
            "an op of an unknown kind")
    refuses(lambda: fk.decode_table(case.table_bytes[:0x30]), ["damaged"], "a table cut short")
    marked = bytearray(case.table_bytes)
    struct.pack_into(">I", marked, len(marked) - 4, fk.MARK_BASE + 3)
    check(fk.decode_table(bytes(marked)).marks == [0] * (len(case.pieces) - 1) + [fk.MARK_BASE + 3],
          "the marks lie outside the CRC")
    # Programs: text round trip, and the text is numbers, names and hashes only
    for piece in case.pieces:
        used = {op[1] for op in piece.ops if op[0] == "copy"}
        bases = [op for op in piece.ops if op[0] == "base"]
        srcs = [s for s in case.sources if s.name in used]
        text = fk.format_program(piece, srcs, ["Generated by tools/test_fill.py"])
        p2, s2 = fk.parse_program(text)
        check(p2.ops == piece.ops and p2.size == piece.size and p2.sha1 == piece.sha1 and
              p2.segments == piece.segments and s2 == srcs and (not bases or "\nbase %d %s\n" % bases[0][1:] in text),
              "program round trip: " + piece.name)
        check(fk.format_program(p2, s2, ["Generated by tools/test_fill.py"]) == text,
              "program text is canonical: " + piece.name)
    # A program's roots (the places the game's code names, written into the piece's header): kept by the text, never
    # in the table, refused outside the piece or twice
    rooted = ("fill 2\npiece x size 0x10 sha1 %s\nzero 0 0x10\nroot DOOR_DL 0x8 dl\nroot COL 0x0 collision\n"
              "root LIGHTS 0x4 data 0xc\n" % ("0" * 40))
    rp, _rs = fk.parse_program(rooted)
    check(rp.roots == [("DOOR_DL", 8, "dl"), ("COL", 0, "collision"), ("LIGHTS", 4, "data", 12)] and
          fk.format_program(rp, []).endswith("root DOOR_DL 0x8 dl\nroot COL 0x0 collision\nroot LIGHTS 0x4 data 0xc\n"),
          "a program's roots kept, in order, a data root with its size")
    refuses(lambda: fk.parse_program(rooted.replace("data 0xc", "data 0x10")), ["root"], "a data root past the piece")
    refuses(lambda: fk.parse_program(rooted.replace("0x8 dl", "0x10 dl")), ["root"], "a root past the piece")
    refuses(lambda: fk.parse_program(rooted.replace("COL", "DOOR_DL")), ["root"], "a root named twice")
    # A number root is a number, not a place: a voice's BYTES may be its piece's whole size (frames a multiple of 16)
    np_, _ns = fk.parse_program(rooted + "root BYTES 0x10 number\n")
    check(np_.roots[-1] == ("BYTES", 0x10, "number"), "a number root as large as the piece is kept")
    check(struct.unpack_from(">I", case.table_bytes, 0x38)[0] % 8 == 0, "the marks start at an 8-byte boundary")
    refuses(lambda: fk.parse_program("fill 3\n"), ["format 3"], "a program of format 3")
    refuses(lambda: fk.parse_program("fill 1\n"), ["format 1", "reads 2"], "a program of format 1")
    refuses(lambda: fk.parse_program("piece x size 0x10 sha1 00\n"), ["starts with 'fill 2'"], "no format line")
    refuses(lambda: fk.parse_program("fill 2\npiece x size 0x10 sha1 %s\nbogus 1\n" % ("0" * 40)), ["unknown line"],
            "an unknown line")
    refuses(lambda: fk.parse_program("fill 2\npiece x size 0x8 sha1 %s\nsource oot:a oot file 0x10 size 0x8 sha1 %s "
                                     "codec yaz0 extra 1\nzero 0 8\n" % ("0" * 40, "0" * 40)), ["unknown extra"],
            "an unknown key")
    refuses(lambda: fk.encode_table(fk.Table([fk.Source("sm64:a", "sm64", "file", 0x10, 0, "raw", 8, "0" * 40)],
                                             [])), ["no file table"], "an SM64 file-table source")
    refuses(lambda: fk.encode_table(fk.Table(case.sources, case.pieces + [fk.Piece("dup", 8, "0" * 40,
                                                                                   [("zero", 0, 8)], id=3)])),
            ["isn't unique"], "two pieces of one id")


def interp_refusals(case):
    smap = {s.name: s for s in case.sources}

    def build(size, ops, sources=smap):
        return fk.build_piece(fk.Piece("t", size, ops=ops), sources, case.files)

    out = build(0x10, [("copy", "oot:x", 0x880, 0, 8), ("reloc", 0, 9, 0x10), ("zero", 8, 8)])
    check(out[:4] == b"\x09\x00\x01\x10", "reloc: the address word moved and its segment set")
    wrap = dict(case.files)
    wrap["oot:y"] = b"\x06\xff\xff\xf0" + bytes(0x2FC)
    out = fk.build_piece(fk.Piece("t", 8, ops=[("copy", "oot:y", 0, 0, 4), ("reloc", 0, 6, 0x20), ("zero", 4, 4)]),
                         {"oot:y": fk.Source("oot:y", "oot", "file", 0x20000, 0, "raw", 0x300, "0" * 40)}, wrap)
    check(out[:4] == b"\x06\x00\x00\x10", "reloc: the offset wraps in 24 bits, never into the segment")
    out = build(0x40, [("copy", "oot:x", 0, 0, 0x40), ("put32", 4, 0x12345678)])
    check(out[4:8] == b"\x12\x34\x56\x78" and out[:4] == case.oot_x[:4] and out[8:] == case.oot_x[8:0x40],
          "put32 over a copy")
    out = build(0x80, [("zero", 8, 0x78), ("put32", 0, 1, 2)])
    check(out == struct.pack(">II", 1, 2) + bytes(0x78), "put32 where nothing else writes")
    refuses(lambda: build(0x10, [("copy", "oot:x", 0x8F8, 0, 0x10)]), ["reads [0x8f8, 0x908)", "0x900 bytes"],
            "a copy past its file")
    refuses(lambda: build(0x10, [("copy", "oot:zz", 0, 0, 0x10)]), ["no source"], "an unknown source")
    # A gated range, or a source, under RANGE_MIN bytes: its SHA-1, committed, would give its bytes away
    short = {"oot:s": fk.Source("oot:s", "oot", "file", 0x30000, 0, "raw", 0x300, "0" * 40,
                                ranges=[(0, 0x20, "0" * 40)])}
    refuses(lambda: fk.build_piece(fk.Piece("t", 0x10, ops=[("copy", "oot:s", 0, 0, 0x10)]), short,
                                   {"oot:s": bytes(0x300)}), ["range at 0x0 is 32 bytes, under 64"], "a short range")
    tiny = {"oot:t": fk.Source("oot:t", "oot", "file", 0x30000, 0, "raw", 0x30, "0" * 40)}
    refuses(lambda: fk.build_piece(fk.Piece("t", 0x10, ops=[("copy", "oot:t", 0, 0, 0x10)]), tiny,
                                   {"oot:t": bytes(0x30)}), ["is 48 bytes, under 64"], "a source under RANGE_MIN")
    check(fk.widen_ranges([(0x10, 8), (0x200, 0x80)], 0x300) == [(0x10, 0x40), (0x200, 0x80)],
          "widen_ranges: a short read gated inside RANGE_MIN bytes, a long one as it is")
    refuses(lambda: build(0x10, [("copy", "oot:x", 0, 0, 0x10), ("zero", 8, 8)]), ["write the same bytes"],
            "a byte written twice")
    refuses(lambda: build(0x10, [("copy", "oot:x", 0, 0, 8)]), ["written by no op"], "bytes nothing writes")
    refuses(lambda: build(0x10, [("copy", "oot:x", 0, 0, 0x10), ("copy", "oot:x", 0, 0x10, 8)]),
            ["outside the piece"], "a write past the piece")
    refuses(lambda: build(0x10, [("zero", 0, 0x10), ("reloc", 0, 6, 0)]), ["inside one copy"], "a reloc on zeros")
    refuses(lambda: build(0x10, [("copy", "oot:x", 0, 0, 0x10), ("reloc", 2, 6, 0)]), ["must be a word"],
            "a reloc not on a word")
    refuses(lambda: build(0x10, [("copy", "oot:x", 0, 0, 0x10), ("reloc", 0, 16, 0)]), ["0-15"],
            "a reloc to segment 16")
    refuses(lambda: build(0x10, [("copy", "oot:x", 0, 0, 0x10), ("reloc", 0, 6, 0), ("reloc", 0, 6, 4)]),
            ["two relocs"], "two relocs at one site")
    refuses(lambda: build(0x40, [("copy", "oot:x", 0, 0, 0x40), ("put32", 0, 1), ("reloc", 0, 6, 0)]),
            ["under a put32"], "a reloc under a put32")
    refuses(lambda: build(0x40, [("copy", "oot:x", 0, 0, 0x40), ("put32", 0, 1, 2)]),
            ["8 bytes", "budget of 4"], "put32 over its budget")
    big = 0x20000
    refuses(lambda: build(big, [("zero", 0, big - 0x1004), ("put32", big - 0x1004) + (0,) * 0x401]),
            ["over their budget of 4096"], "put32 over its 4 KB budget")
    refuses(lambda: build(0x40, [("zero", 0, 0x40), ("put32", 0, 1)]), ["not over a zero"], "put32 over zeros")
    refuses(lambda: build(0x100, [("zero", 0xC, 0xF4), ("put32", 0, 1, 2), ("put32", 4, 3, 4)]), ["two put32s"],
            "two put32s overlapping")
    refuses(lambda: build(0x0C, [("zero", 0, 0x0C)]), ["multiple of 8"], "a size not a multiple of 8")
    refuses(lambda: build(0x10, [("bogus", 0, 0x10)]), ["unknown op"], "an unknown op")
    refuses(lambda: build(0x10, [("xform", "nope", "oot:x", 0, 4, 0, 0x10)]), ["no transform", "another build"],
            "an unknown transform")
    gated = {"oot:x": fk.Source("oot:x", "oot", "file", 0x10000, 0, "yaz0", 0x900, "0" * 40,
                                [(0, 0x100, "0" * 40)])}
    refuses(lambda: build(0x10, [("copy", "oot:x", 0xF8, 0, 0x10)], gated), ["outside its gated ranges"],
            "a read outside the ranges")
    # vtx_taper (the awakened Master Sword's blade): hand-made vertices, the exact results worked by hand
    def vtx(x, y, z, rest=b"\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08"):
        return struct.pack(">hhh", x, y, z) + rest

    # TOP 100, RAMP 50, x 800 at TOP to 400 at the tip, length 1000, depth 500; the tip at y -900 (length 1000)
    params = (100, 50, 800, 400, 1000, 500)
    out = fk.xform_vtx_taper(vtx(10, 200, 7) + vtx(100, 100, 40) + vtx(100, 75, 40) + vtx(-100, -400, -40) +
                             vtx(1000, -900, 30), params)
    want = (vtx(10, 200, 7) + vtx(100, 100, 40) +  # at or above TOP: untouched
            vtx(90, 75, 30) +     # d 25, half the ramp: x's 790 eased to 895 (89.5 away from zero), z's 500 to 750
            vtx(-60, -400, -20) + # d 500, past the ramp: x * 600, z * 500
            vtx(400, -900, 15))   # the tip: x * 400
    check(out == want, "vtx_taper: hand-made vertices tapered as worked by hand, each record's tail kept")
    out = fk.xform_vtx_taper(vtx(-3, 50, 0) + vtx(0, 0, 0), (100, 1, 1000, 1000, 1000, 1000))
    check(out == vtx(-3, 50, 0) + vtx(0, 0, 0), "vtx_taper: all scales 1000 change nothing")
    out = fk.xform_vtx_taper(vtx(30000, -30000, 0) + vtx(1, 0, 0), (100, 1, 2000, 2000, 2000, 1000))
    check(out[:6] == struct.pack(">hhh", 32767, -32768, 0), "vtx_taper: a result past s16 clamped")
    check(fk.xform_vtx_taper(vtx(-5, 90, 3) + vtx(0, -10, 0), (100, 1, 500, 500, 1000, 1000))[:6] ==
          struct.pack(">hhh", -3, 90, 3), "vtx_taper: -2.5 rounded away from zero")
    refuses(lambda: fk.xform_vtx_taper(vtx(0, 0, 0)[:12], params), ["whole 16-byte"], "vtx_taper on a cut record")
    refuses(lambda: fk.xform_vtx_taper(vtx(0, 200, 0), params), ["below its top"], "vtx_taper with nothing below TOP")
    check(fk.TRANSFORMS["vtx_taper"][1] == 6, "vtx_taper takes its six params")
    # A transform registered as a feature would (made up for the test, and taken out after it)
    fk.TRANSFORMS["test_swap16"] = (lambda data, params: bytes(b for i in range(0, len(data), 2)
                                                                for b in (data[i + 1], data[i])), 0)
    fk.TRANSFORMS["test_short"] = (lambda data, params: data[:2], None)
    try:
        out = build(0x10, [("xform", "test_swap16", "oot:x", 0, 0x10, 0, 0x10)])
        check(out == bytes(b for i in range(0, 0x10, 2) for b in (case.oot_x[i + 1], case.oot_x[i])),
              "a registered transform runs on its source's bytes")
        refuses(lambda: build(0x10, [("xform", "test_swap16", "oot:x", 0, 0x10, 0, 0x10, 5)]), ["takes 0 params"],
                "a transform given params it doesn't take")
        refuses(lambda: build(0x10, [("xform", "test_short", "oot:x", 0, 0x10, 0, 0x10)]), ["didn't give 0x10"],
                "a transform giving the wrong length")
        refuses(lambda: build(0x40, [("xform", "test_swap16", "oot:x", 0, 0x40, 0, 0x40), ("put32", 0, 1)]),
                ["not over a xform"], "put32 over a transform's bytes")
    finally:
        del fk.TRANSFORMS["test_swap16"], fk.TRANSFORMS["test_short"]
    # The bases (a piece at an offset of its file): every reloc of a based piece into a based segment, its own based on
    # itself; without bases, its relocs into one segment
    def based_piece(ops, segments=(1 << 3) | (1 << 2), name="r"):
        return fk.Piece(name, 0x10, ops=[("copy", "oot:x", 0x8C0, 0, 0x10)] + ops, segments=segments)

    two = [("reloc", 0, 3, 0), ("reloc", 8, 2, 0)]
    refuses(lambda: fk.check_piece(based_piece(two), smap), ["segments 2, 3", "needs a base"],
            "a reloc into another piece's segment without a base")
    refuses(lambda: fk.check_piece(based_piece(two + [("base", 3, "r")]), smap), ["segment 2 have no base"],
            "a based piece with a reloc into a segment no base names")
    refuses(lambda: fk.check_piece(based_piece(two + [("base", 3, "s"), ("base", 2, "s")]), smap),
            ["none for its own segment naming itself"], "bases without one naming the piece itself")
    refuses(lambda: fk.check_piece(based_piece(two + [("base", 3, "r"), ("base", 2, "s")], segments=1 << 3), smap),
            ["segment 2 isn't in its segment map"], "a base for a segment not in the map")
    refuses(lambda: fk.check_piece(based_piece(two + [("base", 3, "r"), ("base", 3, "r")]), smap),
            ["two bases for segment 3"], "two bases for one segment")
    refuses(lambda: fk.check_piece(based_piece(two + [("base", 3, "r"), ("base", 16, "r")]), smap),
            ["base takes SEG (0-15)"], "a base for segment 16")
    ok = based_piece(two + [("base", 3, "r"), ("base", 2, "s")])
    fk.check_piece(ok, smap)
    refuses(lambda: fk.check_piece(ok, smap, {"r": ok}), ["names s, which isn't a piece of the table"],
            "a base naming a piece the table hasn't")
    plain = fk.Piece("s", 0x10, ops=[("zero", 0, 0x10)], segments=1 << 2)
    refuses(lambda: fk.check_piece(ok, smap, {"r": ok, "s": plain}), ["doesn't hold that segment"],
            "a base naming a piece that doesn't base that segment on itself")

    # The phases: the order a program lists its ops in doesn't change the piece
    a = build(0x40, [("copy", "oot:x", 0x880, 0, 8), ("reloc", 0, 6, 4), ("put32", 4, 7), ("zero", 8, 0x38)])
    b = build(0x40, [("put32", 4, 7), ("reloc", 0, 6, 4), ("zero", 8, 0x38), ("copy", "oot:x", 0x880, 0, 8)])
    check(a == b, "ops run in phases, whatever their order")


def test_sm64_transforms():
    """Super Mario 64's transforms on hand-made commands, each result worked by hand: f3d_to_f3dex2 (one of each row of
    its table, a turned triangle, each refusal) and geo_joints"""
    def cmds(*words):
        return struct.pack(">%dI" % len(words), *words)

    conv = lambda data, pass2=1: fk.xform_f3d_to_f3dex2(data, (pass2,))  # noqa: E731
    rows = [
        ((0x043C0040, 0x04000100), (0x01004020, 0x04000100), "G_VTX of 4 to slot 12: n << 12, (v0 + n) << 1"),
        ((0xBF000000, 0x00000A14), (0x05000204, 0), "G_TRI1 (0, 1, 2): its indices twice the slot, word 1 zero"),
        ((0xBF000000, 0x01000A14), (0x05020400, 0), "G_TRI1 with flag 1: (1, 2, 0), its flat-shading corner first"),
        ((0xBF000000, 0x02000A14), (0x05040002, 0), "G_TRI1 with flag 2: (2, 0, 1)"),
        ((0xB8000000, 0), (0xDF000000, 0), "G_ENDDL"),
        ((0x06000000, 0x04001000), (0xDE000000, 0x04001000), "G_DL, a call, its address kept"),
        ((0x06010000, 0x04001000), (0xDE010000, 0x04001000), "G_DL, a branch"),
        ((0x03860010, 0x04000200), (0xDC08060A, 0x04000200), "G_MOVEMEM of light 1: G_MV_LIGHT at 48"),
        ((0x03880010, 0x04000210), (0xDC08090A, 0x04000210), "G_MOVEMEM of light 2: at 72"),
        ((0xBB000901, 0xFFFFFFFF), (0xD7000902, 0xFFFFFFFF), "G_TEXTURE, level 1 tile 1 on, its scales kept"),
        ((0xB9000302, 0x00000000), (0xE2001B01, 0), "G_SETOTHERMODE_L shift 3 length 2: 27, 1"),
        ((0xBA001402, 0x00100000), (0xE3000A01, 0x00100000), "G_SETOTHERMODE_H shift 20 length 2: 10, 1"),
        ((0xB6000000, 0x00002000), (0xD9FFFBFF, 0), "G_CLEARGEOMETRYMODE of the back cull: F3DEX2's 0x400 cleared"),
        ((0xB7000000, 0x00023205), (0xD9FFFFFF, 0x00220605), "G_SETGEOMETRYMODE: both culls and smooth shading move"),
        ((0xBC000002, 0x80000040), (0xDB020000, 24), "G_MOVEWORD of one light: 24"),
        ((0xBC001806, 0x04000000), (0xDB060018, 0x04000000), "G_MOVEWORD of segment 6, its address kept"),
        ((0xFC127E24, 0xFFFFF9FC), (0xFC127FFF, 0xFFFFF838), "G_SETCOMBINE: its cycle 2 made G_CC_PASS2"),
        ((0xE7000000, 0), (0xE7000000, 0), "an RDP command as it is"),
        ((0xFD100000, 0x04003000), (0xFD100000, 0x04003000), "G_SETTIMG as it is"),
    ]
    for before, after, what in rows:
        check(conv(cmds(*before)) == cmds(*after), "f3d_to_f3dex2: " + what)
    check(conv(cmds(0xFC127E24, 0xFFFFF9FC), 0) == cmds(0xFC127E24, 0xFFFFF9FC),
          "f3d_to_f3dex2: PASS2 0 keeps the combiner")
    whole = b"".join(cmds(*r[0]) for r in rows)
    check(conv(whole) == b"".join(cmds(*r[1]) for r in rows), "f3d_to_f3dex2: a run of them, command by command")
    for words, why, what in [
            ((0x04F10100, 0x04000000), ["G_VTX of 16 to slot 1"], "a G_VTX past the buffer (to slot 17)"),
            ((0x04300030, 0x04000000), ["G_VTX of 4 to slot 0 (48 bytes)"], "a G_VTX whose length isn't its count's"),
            ((0xBD000000, 0), ["0xbd", "doesn't convert"], "G_POPMTX, an opcode it doesn't convert"),
            ((0x03800010, 0x04000000), ["G_MOVEMEM to 0x80", "not a light"], "G_MOVEMEM to the viewport"),
            ((0xBF000000, 0x00000A0F), ["aren't slots"], "a triangle index (15) that isn't ten times a slot"),
            ((0xBF000000, 0x000A14A0), ["aren't slots"], "a triangle index past the buffer (slot 16)"),
            ((0xB7000000, 0x00800000), ["bit 0x800000"], "a geometry bit it doesn't know"),
            ((0xBC000004, 0), ["G_MOVEWORD 4"], "a G_MOVEWORD of another kind"),
            ((0xE4000000, 0), ["doesn't convert"], "a texture rectangle (its halves differ)")]:
        refuses(lambda: conv(cmds(*words)), why, "f3d_to_f3dex2 refuses " + what)
    refuses(lambda: conv(cmds(0xB8000000, 0, 0xB8000000, 0)[:12]), ["whole 8-byte"], "f3d_to_f3dex2 refuses a run cut mid-command")
    refuses(lambda: fk.xform_f3d_to_f3dex2(cmds(0xB8000000, 0), (2,)), ["PASS2 is 0 or 1"], "a PASS2 of 2")
    check(fk.keeps_words("f3d_to_f3dex2") and not fk.keeps_words("vtx_taper") and not fk.keeps_words("geo_joints"),
          "only f3d_to_f3dex2 keeps its words")
    # In a program: a relocation inside its run lands on a word it kept; one it changed is refused by the patcher
    src = cmds(0x04300040, 0x04000020, 0xBF000000, 0x00000A14, 0xB8000000, 0) + bytes(0x68)
    smap = {"sm64:t": fk.Source("sm64:t", "sm64", "range", 0x1000, 0x1080, "raw", 0x80, "0" * 40,
                                [(0, 0x80, "0" * 40)])}
    files = {"sm64:t": src}

    def piece(ops):
        return fk.Piece("t", 0x80, ops=[("xform", "f3d_to_f3dex2", "sm64:t", 0, 0x18, 0, 0x18, 1),
                                        ("copy", "sm64:t", 0x18, 0x18, 0x68)] + ops, segments=1 << 14)

    out = fk.build_piece(piece([("reloc", 4, 14, 0x100)]), smap, files)
    check(out[:0x18] == cmds(0x01004008, 0x0E000120, 0x05000204, 0, 0xDF000000, 0),
          "f3d_to_f3dex2 in a program: the lists converted, the G_VTX's address relocated")
    refuses(lambda: fk.build_piece(piece([("reloc", 0, 14, 0)]), smap, files), ["changed the word at 0x0"],
            "a relocation onto a word the transform changed")
    refuses(lambda: fk.check_piece(fk.Piece("t", 0x80, ops=[("xform", "f3d_to_f3dex2", "sm64:t", 0, 0x18, 0, 0x20, 1),
                                                            ("zero", 0x20, 0x60)]), smap),
            ["writes as many bytes as it reads"], "a transform that keeps its words, its length changed")
    refuses(lambda: fk.check_piece(fk.Piece("t", 0x80, ops=[("xform", "vtx_taper", "sm64:t", 0, 0x20, 0, 0x20, 1, 1,
                                                             1, 1, 1, 1), ("zero", 0x20, 0x60),
                                                            ("reloc", 4, 6, 0)]), smap),
            ["inside one copy, or one transform that keeps"], "a relocation inside a transform that doesn't keep")
    # geo_joints: two animated parts' translations, in the params' order
    geo = cmds(0x13010001, 0x00020003, 0x04000000, 0x13010000, 0xFFFF0005, 0)
    check(fk.xform_geo_joints(geo, (2, 12, 0)) == struct.pack(">6h", 0, -1, 5, 1, 2, 3) + bytes(4),
          "geo_joints: (x, y, z) of each part in order, padded to 16")
    refuses(lambda: fk.xform_geo_joints(geo, (2, 12, 4)), ["at 0x4 is 0x00", "not an animated part"],
            "geo_joints on a command that isn't an animated part")
    refuses(lambda: fk.xform_geo_joints(geo, (1, 16)), ["outside the run"], "geo_joints past its run")
    refuses(lambda: fk.xform_geo_joints(geo, (2, 0)), ["COUNT, then COUNT offsets"], "geo_joints short of its count")



def test_sm64_anim_rows():
    """sm64_anim_rows on a hand-made animation of two parts (nine channels: one moving, one static, one shorter than
    the frames, six sharing a value), each row worked by hand, and its refusals"""
    def anim(flags, start, loop_start, loop_end, bones=2, index=None, values=(10, 11, 12, 20, 30, 31, -5)):
        index = index if index is not None else [(3, 0), (1, 3), (2, 4)] + [(1, 6)] * 6
        values_at = 0x18
        index_at = values_at + 2 * len(values)
        head = struct.pack(">hhhhhhIII", flags, 0, start, loop_start, loop_end, bones, values_at, index_at, 0)
        return (head + struct.pack(">%dh" % len(values), *values) +
                b"".join(struct.pack(">HH", c, a) for c, a in index))

    def row(*vals):
        return struct.pack(">%dh" % len(vals), *vals) + bytes(fk.ANIM_ROW - 2 * len(vals))

    rows = lambda data, parts=2: fk.xform_sm64_anim_rows(data, (parts,))  # noqa: E731
    still = (-5,) * 6
    out = rows(anim(0, 2, 0, 3))
    check(out[:fk.ANIM_HEAD] == struct.pack(">6H", 3, 2, 0, 0, 128, 0) + bytes(4),
          "sm64_anim_rows: a looping animation's head (3 rows, start 2, loop from 0, row size 128, first 0)")
    check(out[fk.ANIM_HEAD:] == row(10, 20, 30, *still) + row(11, 20, 31, *still) + row(12, 20, 31, *still),
          "sm64_anim_rows: each frame's row, a static channel and one past its count held at their last value")
    out = rows(anim(1, 1, 0, 3))
    check(out == struct.pack(">6H", 2, 0, 0, 1, 128, 1) + bytes(4) + row(11, 20, 31, *still) + row(12, 20, 31, *still),
          "sm64_anim_rows: an animation played once keeps its frames from startFrame (first 1, two rows)")
    out = rows(anim(0, 0, 5, 3))
    check(out[:fk.ANIM_HEAD] == struct.pack(">6H", 3, 0, 2, 0, 128, 0) + bytes(4),
          "sm64_anim_rows: a loopStart past the frames clamped to the last row")
    refuses(lambda: rows(anim(0, 0, 0, 3), 3), ["2 parts, not 3"], "sm64_anim_rows: a part count not PARTS")
    refuses(lambda: rows(anim(0, 0, 0, 3, index=[(0, 0)] + [(1, 0)] * 8)), ["or none"],
            "sm64_anim_rows: a channel with no values")
    refuses(lambda: rows(anim(0, 0, 0, 3, index=[(3, 40)] + [(1, 0)] * 8)), ["past the run"],
            "sm64_anim_rows: a channel's values past the run")
    refuses(lambda: rows(anim(0, 0, 0, 3)[:-4]), ["index runs past"], "sm64_anim_rows: an index cut short")
    refuses(lambda: rows(anim(1, 3, 0, 3)), ["no frame from 3"], "sm64_anim_rows: nothing to keep")
    refuses(lambda: rows(bytes(0x10)), ["shorter than an animation's header"], "sm64_anim_rows: a run too short")


def test_edit_words(case):
    """edit_words on six words of a made-up code: each kind of edit, a skip of nought and one past its own bits, and what
    a piece's check refuses"""
    word = 0x8C820144, 0x0C0101A4, 0x3C048000, 0x24840040, 0x03E00008, 0x00000000
    data = struct.pack(">6I", *word)
    low = lambda n, half: n << 16 | half  # noqa: E731
    jump = lambda n, to: 1 << 30 | n << 26 | to  # noqa: E731
    high = lambda n, half: 2 << 30 | n << 16 | half  # noqa: E731
    skip = lambda n: 3 << 30 | n  # noqa: E731
    run = lambda *edits: struct.unpack(">6I", fk.xform_edit_words(data, edits))  # noqa: E731
    check(run() == word, "edit_words: no edits, the run as it is")
    check(run(low(0, 0x13C), jump(1, 0x23456), high(1, 0x3C05), low(0, 0x8012), low(1, 0xFFF0)) ==
          (0x8C82013C, 0x0C023456, 0x3C058012, 0x2484FFF0) + word[4:],
          "edit_words: a low half, a jump, a high half and the same word's low, each past the last one's")
    check(run(skip(4), low(0, 9), jump(1, 0x3FFFFFF)) == word[:4] + (0x03E00009, 0x03FFFFFF),
          "edit_words: a skip, and a jump's bits only (its word's top six its own)")
    refuses(lambda: run(low(6, 1)), ["an edit past its run"], "edit_words: an edit past the run")
    refuses(lambda: fk.xform_edit_words(data[:-1], ()), ["whole words"], "edit_words: a run that isn't words")
    smap = {"oot:y": fk.Source("oot:y", "oot", "file", 0x20000, 0, "raw", 0x300, "0" * 40)}

    def piece(*edits):
        return fk.Piece("t", 0x60, ops=[("xform", "edit_words", "oot:y", 0, 0x60, 0, 0x60) + edits])

    out = fk.build_piece(piece(low(1, 0x1234), high(22, 0x5678)), smap, case.files)
    check(out == case.oot_y[:6] + b"\x12\x34" + case.oot_y[8:0x5C] + b"\x56\x78" + case.oot_y[0x5E:0x60],
          "edit_words in a piece's program")
    fk.check_piece(piece(*[low(1, 0)] * 8), smap)
    refuses(lambda: fk.check_piece(piece(*[low(1, 0)] * 9), smap), ["change 9 words, over a third"],
            "edit_words: more edits than a third of the words")
    refuses(lambda: fk.build_piece(fk.Piece("t", 0x60, ops=[("xform", "edit_words", "oot:y", 0, 0x60, 0, 0x5C),
                                                            ("zero", 0x5C, 4)]), smap, case.files), ["didn't give"],
            "edit_words: another length out than in")


def test_fill(case):
    rom = bytearray(case.hollow)
    states = fk.table_summary(rom)
    check([p["state"] for p in states["pieces"]] == ["hollow"] * len(case.pieces), "the hollow ROM's pieces are hollow")
    check(states["pieces"][3]["bases"] == [[2, "scene_test"]] and
          states["pieces"][4]["bases"] == [[2, "scene_test"], [3, "scene_test_room_0"]], "--info lists the bases")
    check(fk.identify(bytes(rom)).mod == "hollow", "identify: a hollow ROM of the mod's")
    report = fk.fill(rom, case.roms)
    check(report.filled == [p.name for p in case.pieces] and report.changed, "fill: every piece filled")
    holes = fk.table_holes(rom, fk.find_table(rom)[1])
    pmap = {p.name: p for p in fk.find_table(rom)[1].pieces}
    for p, at in zip(case.pieces, holes):
        check(fk.sha1_hex(fk.unbased(p, rom[at:at + p.size], pmap)) == p.sha1, "fill: %s's bytes" % p.name)
        check((fk.sha1_hex(rom[at:at + p.size]) == p.sha1) == (not fk.piece_bases(p)),
              "fill: %s's bytes as built only when it has no base" % p.name)
    # The based pieces: each reloc site counts from the start of its piece's hole in its file (the scene's at 0x40,
    # the room's at 0x80)
    word = lambda i, o: struct.unpack_from(">I", rom, holes[i] + o)[0]  # noqa: E731
    check(word(3, 0x80) == 0x02000040 + 0x40, "based: the scene piece's pointer into itself, past its file's header")
    check(word(4, 0xC0) == 0x03000020 + 0x80 and word(4, 0xC8) == 0x02000060 + 0x40,
          "based: the room's pointers into itself and into the scene file's piece")
    check(fk.based(case.pieces[4], fk.unbased(case.pieces[4], rom[holes[4]:holes[4] + 0x100], pmap), pmap) ==
          bytes(rom[holes[4]:holes[4] + 0x100]), "based and unbased undo each other")
    check(holes[1] < fk.CIC_END and holes[0] > fk.CIC_END, "the made-up holes lie inside and past the CIC's range")
    check(bytes(rom[0x10:0x18]) == fk.cic6105(rom) != bytes(case.hollow[0x10:0x18]), "fill: the CIC recomputed")
    at, table = fk.find_table(rom)
    check(table.marks == [fk.MARK_BASE + p.id for p in case.pieces] and [p.id for p in case.pieces] == [0, 1, 3, 4, 5],
          "fill: the marks, MARK_BASE + id")
    check(fk.identify(bytes(rom)).mod == "filled", "identify: a filled ROM of the mod's")
    # Only the holes, the marks and the header changed
    diff = [i for i in range(len(rom)) if rom[i] != case.hollow[i]]
    allowed = [(0x10, 0x18), (table.marks_at, table.marks_at + 4 * len(case.pieces))] + [(h, h + p.size) for h, p in
                                                                         zip(holes, case.pieces)]
    check(all(any(s <= i < e for s, e in allowed) for i in diff), "fill writes nowhere but holes, marks, header")
    # Idempotent: a filled ROM is recognised and left as it is
    again = bytearray(rom)
    report = fk.fill(again, case.roms)
    check(again == rom and not report.changed and report.present == [p.name for p in case.pieces],
          "fill on a filled ROM changes nothing")
    report = fk.fill(again, {})
    check(again == rom and not report.changed, "a filled ROM needs no source ROM")
    # Partial: OoT only (the build with one secret), then Mario 64
    part = bytearray(case.hollow)
    refuses(lambda: fk.fill(bytearray(case.hollow), {"oot": case.roms["oot"]}), ["missing", "Super Mario 64 (US)"],
            "fill without Mario 64")
    report = fk.fill(part, {"oot": case.roms["oot"]}, partial=True)
    check(report.filled == ["object_test_whole", "object_test_packed", "scene_test", "scene_test_room_0"] and
          report.missing == [("object_test_mario", ["sm64"])], "partial fill: OoT's pieces")
    check(fk.identify(bytes(part)).mod == "partly filled", "identify: a partly filled ROM")
    fk.fill(part, {"sm64": case.roms["sm64"]})
    check(part == rom, "partial, then the rest: the same ROM as one fill")
    # Refusals
    broken = bytearray(rom)
    broken[holes[0] + 5] ^= 1
    refuses(lambda: fk.fill(broken, case.roms), ["object_test_whole", "marked filled", "damaged"],
            "a filled piece whose bytes changed")
    dirty = bytearray(case.hollow)
    dirty[holes[2] + 3] = 1
    refuses(lambda: fk.fill(dirty, case.roms), ["object_test_mario", "isn't empty"], "a hole not empty")
    badcic = bytearray(case.hollow)
    badcic[0x11] ^= 1
    refuses(lambda: fk.fill(badcic, case.roms), ["header checksum"], "a ROM whose header checksum is wrong")
    refuses(lambda: fk.fill(bytearray(case.unfixed), case.roms), ["no place for its hole"], "a table not fixed up")
    refuses(lambda: fk.fill(bytearray(case.mm_base), case.roms), ["no fill table"], "Majora's Mask itself")
    two = bytearray(case.hollow)
    two[holes[0]:holes[0] + len(case.table_bytes)] = case.table_bytes  # a second table, in an uncompressed file
    refuses(lambda: fk.find_table(two), ["2 fill tables"], "a ROM with two tables")
    refuses(lambda: fk.write_holes(bytearray(case.unfixed), {"object_test_whole": (0xA0000, 0)}),
            ["aren't the table's pieces"], "write_holes with pieces missing")
    overlap = dict(case.holes)
    overlap["object_test_mario"] = (0xA0000, 0x800)
    refuses(lambda: fk.write_holes(bytearray(case.unfixed), overlap), ["overlap"], "holes that overlap")
    past = dict(case.holes)
    past["object_test_mario"] = (0xA0000, 0xC00)
    refuses(lambda: fk.write_holes(bytearray(case.unfixed), past), ["past the end of its file"],
            "a hole past its file's end")
    comp = dict(case.holes)
    comp["object_test_whole"] = (0x40000, 0)
    refuses(lambda: fk.write_holes(bytearray(case.unfixed), comp), ["compressed"], "a hole in a compressed file")
    # A piece with pointers at an offset of its file and no base for its own segment: refused, never filled off by it
    moved = dict(case.holes)
    moved["object_test_whole"] = (0xA0000, 0x10)
    refuses(lambda: fk.write_holes(bytearray(case.unfixed), moved), ["object_test_whole", "offset 0x10",
                                                                    "no base naming itself"],
            "a piece at an offset with no base")
    # A based piece whose hole holds a pointer outside the piece its base names: unbasing it refuses, so it's damaged
    off = bytearray(rom)
    struct.pack_into(">I", off, holes[4] + 0xC8, 0x02000040 + 0x100)
    check(fk.table_summary(off)["pieces"][4]["state"] == "damaged", "a based piece pointing outside: damaged")
    refuses(lambda: fk.based(case.pieces[4], bytes(0x100), pmap), ["scene_test_room_0", "points outside",
                                                                   "fixup is refused"],
            "a base applied to a word not into its segment")


def test_sources(case):
    smap = {s.name: s for s in case.sources}
    # The file table found by its pattern when it isn't at OoT 1.0's place
    moved = Case(oot_dma=0x7800)
    data, verdict, where = fk.find_source(smap["oot:x"], moved.oot)
    check(data == case.oot_x and verdict == "file", "a source through a file table found by its pattern")
    # Another revision: a byte the mod doesn't read differs (the ranges pass), then one it does (refused)
    oot2 = bytearray(case.oot)
    y_at = case.oot_places[0x20000][0]
    oot2[y_at + 0x10] ^= 0xFF  # outside [0x100, 0x280), the bytes object_test_packed reads
    data, verdict, _w = fk.find_source(smap["oot:y"], oot2)
    check(verdict == "ranges", "a source that differs where the mod doesn't read passes by its ranges")
    rom = bytearray(case.hollow)
    report = fk.fill(rom, {"oot": bytes(oot2), "sm64": case.roms["sm64"]})
    check(rom == case.filled() and any("every part the mod reads" in n for n in report.notes),
          "fill from another revision whose read bytes match: the same ROM, and a note")
    oot2[y_at + 0x120] ^= 0xFF
    refuses(lambda: fk.find_source(smap["oot:y"], oot2, "Ocarina of Time ROM (US 1.1)"),
            ["oot:y", "Ocarina of Time ROM (US 1.1)", "VROM 0x20000", "differs", "Ocarina of Time US 1.0"],
            "a source whose read bytes differ")
    # A file at another VROM (same size): found among the files of its size
    oot3 = bytearray(case.oot)
    dma = fk.find_dmadata(oot3)
    for i in range(3, 6):
        vs, ve, rs, re_ = struct.unpack_from(">IIII", oot3, dma + 16 * i)
        if vs == 0x10000:
            struct.pack_into(">IIII", oot3, dma + 16 * i, vs + 0x4000, ve + 0x4000, rs, re_)
    data, verdict, where = fk.find_source(smap["oot:x"], oot3)
    check(data == case.oot_x and where == "VROM 0x14000", "a file moved in VROM, found by its size")
    # A MIO0 block at another ROM offset: found by its header
    sm2 = bytearray(case.sm64)
    blob = bytes(sm2[case.mio0_at:case.mio0_end])
    sm2[case.mio0_at:case.mio0_end] = bytes(len(blob))
    sm2[0x18000:0x18000 + len(blob)] = blob
    data, verdict, where = fk.find_source(smap["sm64:mario"], sm2)
    check(data == case.mario and where == "ROM 0x18000", "a MIO0 block moved, found by its header")
    refuses(lambda: fk.find_source(smap["sm64:raw"], bytes(0x30000)), ["sm64:raw", "Super Mario 64 US"],
            "a raw range that isn't there")
    refuses(lambda: fk.find_source(smap["oot:x"], bytes(0x30000)), ["file table"], "a ROM with no file table")


def test_pool(case):
    """The item pool: found and listed, its mask written (the CIC right), the refusals, and the player's paths"""
    rom = case.filled()
    pool = fk.find_pool(rom)
    check(pool is not None and pool.at == case.pool_at and pool.names == case.pool_names and pool.out == 0 and
          pool.items == [[0xD0, 0xD1], [0xDB], [0xDC, 0xDD]], "the item pool found and decoded")
    lines = []
    check(fk.set_pool(rom, ["paper mask", "Sealing Stone"], lines.append), "set_pool: a change")
    check(struct.unpack_from(">I", rom, case.pool_at + 0x10)[0] == 6 and bytes(rom[0x10:0x18]) == fk.cic6105(rom) and
          fk.find_pool(rom).off() == ["Paper Mask", "Sealing Stone"] and "1 of 3 in" in lines[-1],
          "set_pool: the mask written, the CIC right (%s)" % lines)
    check(not fk.set_pool(rom, ["Sealing Stone", "Paper Mask"]), "set_pool: the same choice changes nothing")
    check(fk.set_pool(rom, []) and rom == case.filled(), "set_pool: every entry back in, the ROM as the build made it")
    refuses(lambda: fk.set_pool(rom, ["Hookshot"]), ["'Hookshot' isn't an entry", "Paper Mask"], "an unknown name")
    old = bytearray(case.mm_base)
    check(fk.find_pool(old) is None and not fk.set_pool(old, []), "a game without an item pool: nothing to do")
    refuses(lambda: fk.set_pool(old, ["Paper Mask"]), ["no item pool"], "leaving out of a game without a pool")
    for what, change, words in (
            ("another version", lambda r, a: struct.pack_into(">H", r, a + 8, 2), ["version 2", "same build"]),
            ("a mask past its entries", lambda r, a: struct.pack_into(">I", r, a + 0x10, 8), ["damaged"]),
            ("a name with a comma", lambda r, a: r.__setitem__(slice(a + 0x44, a + 0x46), b"o,"), ["entry 1"]),
            ("two of one name", lambda r, a: r.__setitem__(slice(a + 0x44, a + 0x51), b"Sealing Stone"),
             ["damaged"])):
        bad = case.filled()
        change(bad, case.pool_at)
        refuses(lambda: fk.find_pool(bad), words, "a pool record with %s" % what)
    check(fk.pool_off_names(" Paper Mask,, sealing stone ") == ["Paper Mask", "sealing stone"], "--pool-off's list")
    # The player's paths: the folder, --pool and --pool-off on the command line
    with tempfile.TemporaryDirectory() as d:
        write_player_files(case, d)
        name, data, report = fk.patch_files(fk._read_folder(d), log=lambda t: None, pool_off=["Paper Mask"])
        check(fk.find_pool(bytearray(data)).off() == ["Paper Mask"] and bytes(data[0x10:0x18]) == fk.cic6105(data),
              "patch_files with pool_off")
        rc, text = captured_main([d, "--pool"])
        check(rc == 0 and "in   Paper Mask" in text and "3 entries" in text, "--pool on the folder: %s" % text)
        out = os.path.join(d, "out.z64")
        rc = quiet_main([d, "--pool-off", "Compass and Clockwork", "--out", out])
        rc2, text = captured_main(["--rom", out, "--pool"])
        check(rc == 0 and rc2 == 0 and "out  Compass and Clockwork" in text and "in   Paper Mask" in text,
              "--pool-off on the folder, --pool on its game: %s" % text)
        rc = quiet_main(["--rom", out, "--pool-off", "", "--out", out])
        with open(out, "rb") as f:
            check(rc == 0 and f.read() == case.filled(), "--pool-off \"\" puts every entry back")
        rc, text = captured_main([d, "--pool-off", "Hookshot"])
        check(rc == 1 and "isn't an entry" in text, "--pool-off with an unknown name: an error, exit 1")


def write_player_files(case, folder):
    """The player's folder: the .bps, Majora's Mask as .v64, OoT as .n64, SM64 zipped."""
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "mm-mod.bps"), "wb") as f:
        f.write(case.bps)
    with open(os.path.join(folder, "my majora dump.v64"), "wb") as f:
        f.write(swapped(case.mm_base, "v64"))
    with open(os.path.join(folder, "zelda.n64"), "wb") as f:
        f.write(swapped(case.oot, "n64"))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("Super Mario 64 (USA).z64", bytes(case.sm64))
    with open(os.path.join(folder, "mario.zip"), "wb") as f:
        f.write(buf.getvalue())
    with open(os.path.join(folder, "readme.txt"), "w") as f:
        f.write("not a ROM\n")


def test_player(case):
    want = case.filled()
    with tempfile.TemporaryDirectory() as d:
        write_player_files(case, d)
        files = fk._read_folder(d)
        lines = []
        name, data, report = fk.patch_files(files, log=lines.append)
        check(data == want and name == fk.OUT_NAME and report.patched, "patch_files: the player's folder")
        check(any("Majora's Mask (US 1.0), byte-swapped .v64" in l for l in lines) and
              any("Ocarina of Time (US 1.0), word-swapped .n64" in l for l in lines) and
              any("mario.zip/Super Mario 64 (USA).z64: Super Mario 64 (US)" in l for l in lines),
              "patch_files names each ROM: %s" % lines[:4])
        # The command line on the folder, then on its own output (already filled: left as it is)
        out = os.path.join(d, fk.OUT_NAME)
        rc = quiet_main([d])
        with open(out, "rb") as f:
            check(rc == 0 and f.read() == want, "the command line on the folder")
        before = os.stat(out).st_mtime_ns
        rc = quiet_main(["--rom", out, "--fill-only"])
        check(rc == 0 and os.stat(out).st_mtime_ns == before and not os.path.exists(out[:-4] + "-filled.z64"),
              "the command line on a filled ROM: nothing written")
        # Explicit paths, and the build's --fill-only on the hollow ROM
        hollow = os.path.join(d, "hollow.z64")
        with open(hollow, "wb") as f:
            f.write(case.hollow)
        with open(os.path.join(d, "oot.z64"), "wb") as f:
            f.write(case.oot)
        with open(os.path.join(d, "sm64.z64"), "wb") as f:
            f.write(case.sm64)
        out2 = os.path.join(d, "filled.z64")
        rc = quiet_main(["--rom", hollow, "--fill-only", "--oot", os.path.join(d, "oot.z64"), "--sm64",
                         os.path.join(d, "sm64.z64"), "--out", out2])
        with open(out2, "rb") as f:
            check(rc == 0 and f.read() == want, "--rom --fill-only")
        out3 = os.path.join(d, "explicit.z64")
        rc = quiet_main(["--mm", os.path.join(d, "my majora dump.v64"), "--bps",
                         os.path.join(d, "mm-mod.bps"), "--oot", os.path.join(d, "zelda.n64"), "--sm64",
                         os.path.join(d, "sm64.z64"), "--out", out3])
        with open(out3, "rb") as f:
            check(rc == 0 and f.read() == want, "--mm --bps --oot --sm64")
        out4 = os.path.join(d, "partial.z64")
        rc = quiet_main(["--rom", hollow, "--fill-only", "--partial", "--oot", os.path.join(d, "oot.z64"), "--out",
                         out4])
        info = fk.table_summary(bytearray(open(out4, "rb").read()))
        check(rc == 0 and [p["state"] for p in info["pieces"]] == ["filled", "filled", "hollow", "filled", "filled"],
              "--partial")
        rc, text = captured_main(["--rom", out4, "--info", "--json"])
        check(rc == 0 and json.loads(text)["pieces"][2]["state"] == "hollow", "--info --json")
        rc, text = captured_main(["--identify", os.path.join(d, "zelda.n64"), out])
        check(rc == 0 and "Ocarina of Time (US 1.0), word-swapped .n64" in text and "(filled)" in text, "--identify")
    # What a player gets wrong
    files = {"p.bps": case.bps, "mm.z64": bytes(case.mm_base), "oot.z64": bytes(case.oot)}
    refuses(lambda: fk.patch_files(files, log=lambda t: None),
            ["missing", "Super Mario 64 (US)", "beside the patch", "the .bps alone"], "the player without Mario 64")
    files = {"p.bps": case.bps, "mm.z64": bytes(case.mm_base)}
    refuses(lambda: fk.patch_files(files, log=lambda t: None),
            ["Ocarina of Time (US 1.0) and Super Mario 64 (US)", "add them"], "the player with neither")
    other = bytearray(case.mm_base)
    other[0x1000] ^= 1
    text = refuses(lambda: fk.patch_files({"p.bps": case.bps, "mm.z64": bytes(other), "oot.z64": bytes(case.oot),
                                           "sm.z64": bytes(case.sm64)}, log=lambda t: None),
                   ["mm.z64, Majora's Mask (", "), isn't the ROM the patch is made from: it needs", "CRC-32"],
                   "another Majora's Mask ROM")
    check(text is None or text.count("the patch") == 1, "another Majora's Mask ROM: one sentence, its file named once "
          "(%s)" % text)
    refuses(lambda: fk.patch_files({"p.bps": case.bps, "oot.z64": bytes(case.oot)}, log=lambda t: None),
            ["no Majora's Mask ROM"], "no Majora's Mask ROM")
    refuses(lambda: fk.patch_files({"a.bps": case.bps, "b.bps": case.bps}, log=lambda t: None),
            ["several .bps"], "two patches")
    refuses(lambda: fk.patch_files({"oot.z64": bytes(case.oot)}, log=lambda t: None), ["no .bps"], "no patch")
    rc, text = captured_main(["--rom", "/nonexistent/x.z64", "--fill-only"])
    check(rc == 1 and "error:" in text, "the command line on a missing file: an error, exit 1")


def quiet_main(argv):
    return captured_main(argv)[0]


def captured_main(argv):
    out, err = io.StringIO(), io.StringIO()
    old = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        rc = fk.main(argv)
    finally:
        sys.stdout, sys.stderr = old
    return rc, out.getvalue() + err.getvalue()


def build_page(template, py_text):
    """The page players get: the template with the patcher's text in it (what the build does)."""
    import base64
    if template.count(PAGE_MARK) != 1:
        raise SystemExit("error: %s must hold %s once" % (PAGE_TEMPLATE, PAGE_MARK))
    return template.replace(PAGE_MARK, base64.b64encode(py_text.encode("utf-8")).decode("ascii"))


def page_glue(page):
    start = page.index('<script type="text/x-python" id="page-glue">') + len(
        '<script type="text/x-python" id="page-glue">')
    return page[start:page.index("</script>", start)]


class FakeU8:
    """A JS Uint8Array as Pyodide hands it to Python (to_bytes)."""

    def __init__(self, data):
        self.data = bytes(data)

    def to_bytes(self):
        return self.data


def test_page(case):
    with open(PAGE_TEMPLATE, encoding="utf-8") as f:
        template = f.read()
    with open(FILLKIT, encoding="utf-8") as f:
        py_text = f.read()
    page = build_page(template, py_text)
    check("cdn.jsdelivr.net/npm/pyodide@" in page and 'integrity="sha384-' in page, "the page pins Pyodide")
    import re
    versions = set(re.findall(r"pyodide@([0-9.]+)/", page)) | set(re.findall(r'PYODIDE_VERSION = "([^"]+)"', page))
    check(len(versions) == 1, "the page names one Pyodide version: %s" % sorted(versions))
    # The page's Python entry, run here as the page runs it (tools/test_fill_page.js runs it under Pyodide)
    glue = {}
    exec(compile(page_glue(page), "page-glue", "exec"), glue)
    import base64
    b64 = page.split('id="patcher-py">', 1)[1].split("</script>", 1)[0].strip()
    check(glue["load_patcher"](base64.b64decode(b64).decode("utf-8")) == fk.FORMAT_VERSION, "page: the patcher loads")
    with tempfile.TemporaryDirectory() as d:
        write_player_files(case, d)
        items = [[n, FakeU8(data)] for n, data in sorted(fk._read_folder(d).items())]
    res = glue["page_patch"](items)
    check(res["ok"] and res["data"] == case.filled() and res["name"] == fk.OUT_NAME, "page: the player's files")
    check(res["pool"] == [[n, False] for n in case.pool_names], "page: the item pool's tick boxes")
    res = glue["page_pool"](["Sealing Stone"])
    check(res["ok"] and fk.find_pool(bytearray(res["data"])).off() == ["Sealing Stone"] and
          res["sha1"] == fk.sha1_hex(res["data"]), "page: an entry unticked")
    res = glue["page_pool"]([])
    check(res["ok"] and res["data"] == case.filled(), "page: every entry ticked again")
    res = glue["page_pool"](["Hookshot"])
    check(not res["ok"] and "isn't an entry" in res["log"][-1], "page: an unknown entry refused")
    check(glue["page_describe"]("zelda.n64", FakeU8(swapped(case.oot, "n64"))).startswith(
        "zelda.n64: Ocarina of Time (US 1.0), word-swapped .n64: not the dump"), "page: a file described")
    check(glue["page_describe"]("p.bps", FakeU8(case.bps)).startswith("p.bps: the patch"), "page: the patch described")
    res = glue["page_patch"]([["mm.z64", FakeU8(case.mm_base)], ["p.bps", FakeU8(case.bps)]])
    check(not res["ok"] and "missing" in res["log"][-1] and "data" not in res, "page: a refusal is its log's line")
    res = glue["page_patch"]([["done.z64", FakeU8(res and case.filled())]])
    check(res["ok"] and "data" not in res and "already filled" in res["log"][-1], "page: a filled ROM left as it is")
    # A patch made by another build: its table of another format, or with an op this patcher doesn't know, refused by
    # name in the page's log (never filled, never skipped)
    def other_format(t, o):
        struct.pack_into(">H", t, o + 8, 3)

    def unknown_op(t, o):
        t[o + struct.unpack_from(">I", t, o + 0x28)[0]] = 9

    for what, change, words in (("another format", other_format, ["format 3", "same build"]),
                                ("an unknown op", unknown_op, ["kind 9", "never skipped"])):
        rom = bytearray(case.hollow)
        at = fk.find_table(rom)[0]
        change(rom, at)
        marks = struct.unpack_from(">I", rom, at + 0x38)[0]
        struct.pack_into(">I", rom, at + 0x10, 0)
        struct.pack_into(">I", rom, at + 0x10, zlib.crc32(bytes(rom[at:at + marks])))
        with_cic(rom)
        items = [["mm.z64", FakeU8(case.mm_base)], ["p.bps", FakeU8(bps_diff(case.mm_base, rom))],
                 ["oot.z64", FakeU8(case.oot)], ["sm64.z64", FakeU8(case.sm64)]]
        res = glue["page_patch"](items)
        check(not res["ok"] and "data" not in res and all(w in res["log"][-1] for w in words),
              "page: a patch with %s refused by name: %s" % (what, res["log"][-1:]))
    return page


def write_case(folder):
    case = Case()
    want = case.filled()
    write_player_files(case, os.path.join(folder, "files"))
    with open(PAGE_TEMPLATE, encoding="utf-8") as f:
        template = f.read()
    with open(FILLKIT, encoding="utf-8") as f:
        page = build_page(template, f.read())
    with open(os.path.join(folder, "mm-mod-patcher.html"), "w", encoding="utf-8") as f:
        f.write(page)
    with open(os.path.join(folder, "expected.txt"), "w") as f:
        f.write("%s %s\n" % (fk.OUT_NAME, fk.sha1_hex(want)))
        off = bytearray(want)
        fk.set_pool(off, [case.pool_names[0]])
        f.write("pool %s\n" % fk.sha1_hex(off))  # the game with the first entry unticked
    print("wrote the page's case to %s: %s sha1 %s" % (folder, fk.OUT_NAME, fk.sha1_hex(want)))


def main():
    global fk
    args = sys.argv[1:]
    static_checks()
    if args[:1] == ["--static"]:
        print("== fillkit.py: its imports in the allow-list (%s), its syntax Python %d.%d's" % (
            ", ".join(sorted(ALLOWED_IMPORTS)), PYTHON_FLOOR[0], PYTHON_FLOOR[1]))
        return 1 if FAILS else 0
    fk = load_fillkit()
    if args[:1] == ["--write-case"]:
        write_case(args[1])
        return 0
    decomp = args[0] if args else os.path.join(MOD_DIR, "decomp")
    print("== Python %d.%d.%d" % sys.version_info[:3])
    test_codecs()
    test_bps()
    test_cic(decomp)
    test_identify()
    case = Case()
    test_table_and_programs(case)
    interp_refusals(case)
    test_sm64_transforms()
    test_sm64_anim_rows()
    test_edit_words(case)
    test_fill(case)
    test_sources(case)
    test_player(case)
    test_pool(case)
    test_page(case)
    if FAILS:
        print("error: %d of the patcher's tests failed" % len(FAILS), file=sys.stderr)
        return 1
    print("== the patcher's tests pass: codecs, BPS, CIC-6105, identify, the table and programs, the interpreter's "
          "refusals, the fill (partial, idempotent, other revisions), the player's paths, the item pool and the "
          "page's entry")
    return 0


if __name__ == "__main__":
    sys.exit(main())
