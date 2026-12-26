#!/usr/bin/env python3
"""The mod's patcher: makes the game from the player's own three ROMs ("the fill").

The published patch (.bps) holds no byte of Ocarina of Time or Super Mario 64. Each piece of theirs the mod uses is a
zero-filled hole in the mod's ROM, and the mod's ROM carries a table (the fill table, below) saying how to rebuild
every piece from the player's own OoT and SM64 ROMs: where each source file is, its size and SHA-1, and a short program
of integer-only ops. This file applies the .bps to the player's Majora's Mask ROM, rebuilds and checks each piece,
writes it into its hole with a mark the game reads at boot, and recomputes the N64 header's CIC-6105 checksum.

It is one file, the standard library only (tools/test_fill.py holds its import allow-list), Python 3.9 or newer, and
never imports another file of the mod's: the build ships it as mm-mod-patcher.py, and the browser page
(tools/templates/patcher/mm-mod-patcher.html) runs the same text under Pyodide. The readers (tools/romio/) and
tools/foreign.py may import it for its codecs and formats.

The player's command:

    python3 mm-mod-patcher.py [FOLDER]
        FOLDER (default: here) holds the .bps and the three ROMs, under any names, in any byte order (.z64, .n64, .v64,
        or inside a .zip). Writes mm-mod.z64 there.
    python3 mm-mod-patcher.py --mm MM --bps PATCH --oot OOT --sm64 SM64 [--out OUT]
    python3 mm-mod-patcher.py --rom ROM --fill-only --oot OOT --sm64 SM64 [--out OUT] [--partial]
        fills a ROM of the mod's that's already patched (the build's path; --partial fills what the given ROMs allow)
    python3 mm-mod-patcher.py --rom ROM --info [--json]      what its fill table says, and each piece's state
    python3 mm-mod-patcher.py --identify FILE...             what each file is
    ... --pool-off "Name,Name"   (with any of the making ones, or --rom alone) those entries of the item pool left
                                 out of the game ("" puts every one back in)
    python3 mm-mod-patcher.py --rom ROM --pool               the item pool's entries, and which are out (or the
                                                            folder's or --mm/--bps's game, made in memory)

Everything it prints is names, counts, offsets and hashes: never a byte of a ROM.


The fill table (format 2)
=========================

A versioned byte table in the mod's ROM, written by tools/foreign.py (`encode_table`) into src/static's
mod_foreign_static.c (an uncompressed file, like every src/static file), its holes' places fixed up after linking
(`write_holes`), and read here (`find_table`, `decode_table`). All numbers are big-endian; every section starts on a
4-byte boundary; every offset is from the table's first byte.

Header (0x40 bytes)
    0x00  char[8]  magic "WTF-FILL"
    0x08  u16      format version: 2 (1 had no base op; a table of another format is refused by name, never read)
    0x0A  u16      header size: 0x40
    0x0C  u32      table size, from the magic to the end of the marks
    0x10  u32      CRC-32 (zlib's) of the table from 0x00 to the marks' offset, this field counted as zero
    0x14  u16      source count S
    0x16  u16      piece count P
    0x18  u32      sources' offset: S records of 0x30 bytes
    0x1C  u32      ranges' offset: R records of 0x1C bytes
    0x20  u32      range count R
    0x24  u32      pieces' offset: P records of 0x30 bytes
    0x28  u32      ops' offset
    0x2C  u32      ops' size in bytes
    0x30  u32      strings' offset: names, ASCII, each ended by a 0 byte (offset 0 is the empty name)
    0x34  u32      strings' size
    0x38  u32      marks' offset: P words, the table's last bytes
    0x3C  u32      0

Source (0x30 bytes): a file of a source ROM, decompressed
    0x00  u8       game: 1 Majora's Mask (the player's own, unpatched), 2 Ocarina of Time, 3 Super Mario 64
    0x01  u8       codec: 0 raw, 1 Yaz0, 2 MIO0 (a file-table source follows its ROM's file table instead)
    0x02  u8       locator: 1 the ROM's file table (dmadata) by VROM start; 2 a ROM range
    0x03  u8       0
    0x04  u32      name (strings' offset)
    0x08  u32      locator 1: the file's VROM start; 2: its ROM start
    0x0C  u32      locator 1: 0; 2: its ROM end (exclusive; 0 for a MIO0 block whose end isn't known)
    0x10  u32      the decompressed file's size
    0x14  u8[20]   the decompressed file's SHA-1
    0x28  u32      its first range (an index into the ranges)
    0x2C  u32      its range count (0: the file's SHA-1 is its only gate)

Range (0x1C bytes): a per-range gate, the SHA-1 of bytes the ops read from a source
    0x00  u32      offset in the decompressed file
    0x04  u32      length
    0x08  u8[20]   SHA-1

Piece (0x30 bytes)
    0x00  u16      id: its line's place in src/mod_foreign.def; its mark is MARK_BASE + id
    0x02  u16      segments: bit n set when its display lists may use segment n (the segment audit's map)
    0x04  u32      name (strings' offset)
    0x08  u32      size
    0x0C  u32      hole: the VROM start of the mod's file that holds it (0 until the build fixes the table up)
    0x10  u32      hole: its offset in that file
    0x14  u32      ops: their offset from the ops' start
    0x18  u32      ops: their size in bytes
    0x1C  u8[20]   the piece's SHA-1

Op: u8 opcode, u8 argument count N, u16 0, then N u32 arguments
    1 copy   SOURCE FROM TO LEN        source bytes [FROM, FROM+LEN) to the piece at TO (SOURCE: a source's index)
    2 reloc  TO SEG ADD                the address word at TO: ((w & 0xFFFFFF) + ADD) & 0xFFFFFF | SEG << 24
    3 put32  TO WORD...                the mod's own words at TO (budget: a sixteenth of the piece, and 4 KB)
    4 zero   TO LEN                    zeros at TO
    5 xform  NAME SOURCE FROM LEN TO OUTLEN PARAM...
                                       the transform NAME (strings' offset) of source bytes [FROM, FROM+LEN) with its
                                       integer params, OUTLEN bytes written at TO (TRANSFORMS)
    6 base   SEG PIECE                 the piece's relocs into SEG count from the start of the piece PIECE (a piece's
                                       id: the piece itself, or the one that holds SEG), which lies at its hole's
                                       offset in its file: that offset is added to each of their sites once the piece
                                       is built and checked (based)
    A piece runs in three phases whatever its ops' order: copy, zero and xform (which write each byte of the piece
    once between them and the put32s), then reloc (each inside a copy), then put32. So its bytes don't depend on the
    order its program lists them in. Its SHA-1 is of those bytes; then its bases are applied (based), so a program
    never depends on where the build put the holes. An unknown op is refused by name, never skipped.

A piece placed at an offset of its file (a scene's file or a room's: the game runs their headers from the file's first
byte, so the hole comes after the mod's own bytes) has a base for its own segment naming itself, and one for each
segment another piece holds (a room's segment 2, its scene file's piece); a piece at offset 0 (an object's file, the
hole alone) needs none. Without bases, every reloc of a piece is into one segment, its own; with them, every reloc is
into a based segment, and a base naming another piece names one that bases that segment on itself. A table whose piece
lies at an offset, with relocs and no base for its own segment, is refused (write_holes, fill): its pointers would be
off by it.

Marks: P words, mark i for piece record i: 0 while its hole is empty, MARK_BASE + id once filled and checked. The game
reads them at boot (its ModForeign_Has); a ROM whose pieces are all marked is left as it is.

The item pool (version 1)
=========================

The mod's items as the player chooses them (the page's tick boxes, --pool-off): a record in the mod's ROM (src/static's
mod_item_static.c, uncompressed, built from src/mod_pool.def), found by its magic as the fill table is (one place in
the ROM's uncompressed files where it decodes; none: a ROM of the mod's from before the pool, which has no choice to
make), listed by name and its mask written; the game reads the mask as it first asks about an item (ModItem_InPool),
and an entry out of the pool is never given. Big-endian, 0x20 bytes then the entries:
    0x00  char[8]  magic "WTF-POOL"
    0x08  u16      version: 1
    0x0A  u16      entry count N, 1 to 32
    0x0C  u16      entry size: 0x20
    0x0E  u16      0
    0x10  u32      the out-of-pool mask: bit i set, entry i out (0 as the build makes it: every one in)
    0x14  u32[3]   0
Entry (0x20 bytes): u8[4] its items' ids (0xFF after the last; the first never 0xFF), char[28] its name (1 to 27
printable ASCII characters, no comma, then 0s), unique by name whatever the case. --pool-off sets the mask to exactly
the entries it names (the rest in), then the header's checksum is computed again; without it the mask is left as it is.

How the patcher finds the table: it reads the ROM's own file table (dmadata, found by its pattern: the first entry
makerom 0-0x1060, the third dmadata itself), and in every uncompressed file (romEnd 0) looks for the magic at a
4-byte boundary. A place counts only when the table there decodes: a known version, every offset inside it, its
CRC-32 right. Exactly one must; none means the ROM isn't one of the mod's (or one from before the fill), two are
refused. Each hole is found the same way: its file by VROM start in the file table (it must be uncompressed), the hole
at that file's ROM start plus its offset, wholly inside the file, past 0x1000, and overlapping no other hole and not
the table.

How sources are found and gated: a file-table source is the file at its VROM in the source ROM's own dmadata (OoT 1.0
at 0x7430, or found by its pattern), Yaz0 or raw as that table says; a range source is its ROM range, MIO0 or raw. A
source passes when its decompressed SHA-1 is right, or when every one of its ranges' SHA-1s is (so another revision of
the game passes when the bytes the mod reads are the same). Every range holds RANGE_MIN bytes or more, and so does
every source: a short read is gated inside a wider range (widen_ranges), never by a SHA-1 of a few bytes, which a
search would find. When the place it names fails, other files of its size (file table) or other MIO0 blocks of its
size (ranges) are tried. Then the piece's SHA-1 is checked before anything is
written. Only US 1.0 (OoT) and US (SM64) are tested.
"""

import argparse
import array
import hashlib
import io
import json
import os
import struct
import sys
import zipfile
import zlib

FORMAT_VERSION = 2
MAGIC = b"WTF-FILL"
MARK_BASE = 0x57544600  # "WTF\0": a piece's mark is MARK_BASE + its id
HEADER_SIZE = 0x40
SOURCE_SIZE = 0x30
RANGE_SIZE = 0x1C
PIECE_SIZE = 0x30
MAX_PIECES = 0x100  # ids 0-0xFF: a mark is MARK_BASE + id
PUT32_MAX_BYTES = 0x1000  # and at most a sixteenth of the piece
# The fewest bytes a gated range (and a source) holds: its SHA-1 is committed in the program and the ROM's table, and the
# SHA-1 of a short run is found by search, which would give its bytes away (a short read is gated inside a wider range)
RANGE_MIN = 64
DEFAULT_SEGMENTS = 1 << 6
OUT_NAME = "mm-mod.z64"
CIC_START, CIC_END = 0x1000, 0x101000

GAMES = {"mm": 1, "oot": 2, "sm64": 3}
GAME_KEYS = {v: k for k, v in GAMES.items()}
GAME_NAMES = {"mm": "Majora's Mask", "oot": "Ocarina of Time", "sm64": "Super Mario 64"}
CODECS = {"raw": 0, "yaz0": 1, "mio0": 2}
CODEC_KEYS = {v: k for k, v in CODECS.items()}
LOCATORS = {"file": 1, "range": 2}
LOCATOR_KEYS = {v: k for k, v in LOCATORS.items()}
OPS = {"copy": 1, "reloc": 2, "put32": 3, "zero": 4, "xform": 5, "base": 6}
OP_KEYS = {v: k for k, v in OPS.items()}

# The releases the mod is made from: sha1 of the .z64 form -> (game, version)
KNOWN_ROMS = {
    "d6133ace5afaa0882cf214cf88daba39e266c078": ("mm", "US 1.0"),
    "ad69c91157f6705e8ab06c79fe08aad47bb57ba7": ("oot", "US 1.0"),
    "9bef1128717f958171a4afac3ed78ee2bb4e86ce": ("sm64", "US"),
}
NEEDED = {"mm": "US 1.0", "oot": "US 1.0", "sm64": "US"}
MM_DECOMPRESSED_MD5 = "f46493eaa0628827dbd6ad3ecd8d65d6"  # the US 1.0 dump with its files decompressed
MM_RETAIL_CRC32 = 0xB428D8A7  # the US 1.0 cartridge dump's, the .bps's source
# Header: game id (0x3C-0x3D) -> game; (game, region 0x3E, revision 0x3F) -> version
HEADER_GAMES = {b"ZS": "mm", b"ZL": "oot", b"SM": "sm64"}
REGIONS = {"E": "US", "J": "Japan", "P": "Europe", "U": "Australia", "D": "Germany", "F": "France", "S": "Spain",
           "I": "Italy"}
VERSIONS = {
    ("mm", "E", 0): "US 1.0", ("mm", "J", 0): "Japan 1.0", ("mm", "J", 1): "Japan 1.1",
    ("mm", "P", 0): "Europe 1.0", ("mm", "P", 1): "Europe 1.1",
    ("oot", "E", 0): "US 1.0", ("oot", "E", 1): "US 1.1", ("oot", "E", 2): "US 1.2",
    ("oot", "J", 0): "Japan 1.0", ("oot", "J", 1): "Japan 1.1", ("oot", "J", 2): "Japan 1.2",
    ("oot", "P", 0): "Europe 1.0", ("oot", "P", 1): "Europe 1.1",
    ("sm64", "E", 0): "US", ("sm64", "J", 0): "Japan", ("sm64", "J", 3): "Japan (Shindou)",
    ("sm64", "P", 0): "Europe",
}
ORDER_NAMES = {"z64": "big-endian .z64", "v64": "byte-swapped .v64", "n64": "word-swapped .n64"}

# Named transforms (the xform op): name -> (function, parameter count, or None for any). Each is pure, integer-only
# (no float anywhere) and deterministic: function(source_bytes, params) returns exactly the bytes it writes, its params
# the mod's own numbers, never a value read from a source. Each has a test of its own on synthetic input in
# tools/test_fill.py (Fast3D to F3DEX2, SM64's geo layouts, animations and samples come with the pieces that need them).


def _round_div(num, den):
    """num / den rounded half away from zero, in integers (den > 0)"""
    q = (2 * abs(num) + den) // (2 * den)
    return q if num >= 0 else -q


def _s16(v):
    return max(-0x8000, min(0x7FFF, v))


def xform_vtx_taper(data, params):
    """vtx_taper TOP RAMP K_ROOT K_TIP K_LONG K_DEEP: a blade's vertices (16-byte Vtx records, big-endian s16 x, y, z
    first; the rest of each record kept: its normal or colour and texture coordinates) made sleeker below TOP, the
    blade pointing down -y from it. Its tip is the records' lowest y (found here, never a param). A vertex d below TOP
    has its x scaled by K_ROOT at TOP to K_TIP at the tip (linear in d), its z by K_DEEP and its distance from TOP by
    K_LONG (all in thousandths); over its first RAMP units below TOP each scale eases in from 1000, so the blade meets
    what's above TOP (the guard) without a step. Rounded half away from zero, clamped to s16; the records at or above
    TOP untouched."""
    top, ramp, k_root, k_tip, k_long, k_deep = params
    if len(data) % 16 or not data:
        raise FillError("vtx_taper: %#x bytes, not whole 16-byte vertices" % len(data))
    if ramp <= 0 or min(k_root, k_tip, k_long, k_deep) <= 0:
        raise FillError("vtx_taper: its ramp and scales are positive")
    top = top - 0x10000 if top >= 0x8000 else top  # a u32 param read back as s16
    ys = [struct.unpack_from(">h", data, i + 2)[0] for i in range(0, len(data), 16)]
    length = top - min(ys)
    if length <= 0:
        raise FillError("vtx_taper: no vertex lies below its top")
    out = bytearray(data)
    for i in range(0, len(data), 16):
        x, y, z = struct.unpack_from(">hhh", data, i)
        if y >= top:
            continue
        d = top - y
        e = min(d, ramp)
        # x's scale over length * ramp * 1000: K_ROOT to K_TIP along the blade, eased in from 1000 over the ramp
        kx = 1000 * length * ramp + (k_root * length + (k_tip - k_root) * d - 1000 * length) * e
        kz = 1000 * ramp + (k_deep - 1000) * e
        struct.pack_into(">hhh", out, i, _s16(_round_div(x * kx, 1000 * length * ramp)),
                         _s16(top - _round_div(d * k_long, 1000)), _s16(_round_div(z * kz, 1000 * ramp)))
    return bytes(out)


# Fast3D (Super Mario 64's microcode) to F3DEX2 (Majora's Mask's): each command 8 bytes in both, so a list is
# converted in place, command by command, its length kept. Its geometry mode bits by name (Fast3D's -> F3DEX2's: the
# two culls and smooth shading move; the rest are the same bits)
F3D_GEOMETRY = {0x1: 0x1, 0x4: 0x4, 0x200: 0x200000, 0x1000: 0x200, 0x2000: 0x400, 0x10000: 0x10000,
                0x20000: 0x20000, 0x40000: 0x40000, 0x80000: 0x80000, 0x100000: 0x100000}
F3D_VERTICES = 16          # Fast3D's vertex buffer
F3D_LIGHT_FIRST, F3D_LIGHT_LAST = 0x86, 0x94  # G_MOVEMEM's light slots, two apart
LIGHT_SIZE = 16
# G_CC_PASS2 as cycle 2 of a G_SETCOMBINE: colour (0 - 0) * 0 + COMBINED, alpha the same; the bits of cycle 2 in each
# word, and its value there
CC_CYCLE2_W0, CC_PASS2_W0 = 0x1FF, (15 << 5) | 31
CC_CYCLE2_W1 = (0xF << 24) | (7 << 21) | (7 << 18) | (7 << 6) | (7 << 3) | 7
CC_PASS2_W1 = (15 << 24) | (7 << 21) | (7 << 18) | (7 << 3)


def _f3d_geometry(bits, where):
    out = 0
    for b in range(32):
        if bits >> b & 1:
            if (1 << b) not in F3D_GEOMETRY:
                raise FillError("f3d_to_f3dex2: %s: geometry mode bit %#x isn't one it converts" % (where, 1 << b))
            out |= F3D_GEOMETRY[1 << b]
    return out


def xform_f3d_to_f3dex2(data, params):
    """f3d_to_f3dex2 PASS2: a run of Fast3D display lists (Super Mario 64's) as F3DEX2's, command by command, in place:
    the same length, and word 1 of every command that holds an address (G_VTX, G_DL, G_MOVEMEM, G_SETTIMG, a segment's
    G_MOVEWORD) copied unchanged, so the program's relocations still land on its words (keeps_words). G_VTX of n to
    slot v0 (n <= 16, v0 + n <= 16); G_TRI1 (its indices ten times a slot, its flag's corner first as F3DEX2's macro
    puts it); G_DL (call or branch), G_ENDDL; G_MOVEMEM of a light (slot k: F3DEX2's offset 48 + 24k); G_TEXTURE;
    G_SETOTHERMODE_L/H (shift and length to F3DEX2's); G_SET/CLEARGEOMETRYMODE (F3D_GEOMETRY's bits); G_MOVEWORD of the
    light count or a segment; G_SETCOMBINE, its cycle 2 made G_CC_PASS2 (COMBINED) when PASS2 is 1 (Majora's Mask's
    2-cycle setup, its fog in the blender), kept when 0; the RDP's other commands (0xE6-0xFD) as they are. Anything
    else (a matrix, a texture rectangle, a cull, a pop, another G_MOVEMEM or G_MOVEWORD) is refused by name."""
    (pass2,) = params
    if pass2 not in (0, 1):
        raise FillError("f3d_to_f3dex2: PASS2 is 0 or 1")
    if len(data) % 8 or not data:
        raise FillError("f3d_to_f3dex2: %#x bytes, not whole 8-byte commands" % len(data))
    out = bytearray(len(data))
    for i in range(0, len(data), 8):
        w0, w1 = struct.unpack_from(">II", data, i)
        op = w0 >> 24
        where = "the command at %#x (%#04x)" % (i, op)
        if op == 0x04:      # G_VTX
            n, v0 = ((w0 >> 20) & 0xF) + 1, (w0 >> 16) & 0xF
            if w0 & 0xFFFF != n * 16 or v0 + n > F3D_VERTICES:
                raise FillError("f3d_to_f3dex2: %s: G_VTX of %d to slot %d (%d bytes)" % (where, n, v0, w0 & 0xFFFF))
            w0 = 0x01 << 24 | n << 12 | (v0 + n) << 1
        elif op == 0xBF:    # G_TRI1
            flag, idx = w1 >> 24, [(w1 >> s) & 0xFF for s in (16, 8, 0)]
            if w0 & 0xFFFFFF or any(v % 10 or v // 10 >= F3D_VERTICES for v in idx):
                raise FillError("f3d_to_f3dex2: %s: a triangle's indices %s aren't slots of the buffer" % (where, idx))
            a, b, c = [v // 10 * 2 for v in idx]
            a, b, c = (a, b, c) if flag == 0 else (b, c, a) if flag == 1 else (c, a, b)
            w0, w1 = 0x05 << 24 | a << 16 | b << 8 | c, 0
        elif op == 0xB8:    # G_ENDDL
            w0, w1 = 0xDF << 24, 0
        elif op == 0x06:    # G_DL: a call (0) or a branch (1)
            if w0 & 0xFFFF or (w0 >> 16) & 0xFF > 1:
                raise FillError("f3d_to_f3dex2: %s: a G_DL that's neither a call nor a branch" % where)
            w0 = 0xDE << 24 | (w0 & 0xFF0000)
        elif op == 0x03:    # G_MOVEMEM: a light only
            slot, length = (w0 >> 16) & 0xFF, w0 & 0xFFFF
            if not F3D_LIGHT_FIRST <= slot <= F3D_LIGHT_LAST or slot % 2 or length != LIGHT_SIZE:
                raise FillError("f3d_to_f3dex2: %s: G_MOVEMEM to %#x of %d bytes, not a light" % (where, slot, length))
            k = (slot - F3D_LIGHT_FIRST) // 2
            w0 = 0xDC << 24 | ((length - 1) // 8) << 19 | ((48 + 24 * k) // 8) << 8 | 0x0A
        elif op == 0xBB:    # G_TEXTURE
            on = w0 & 0xFF
            if (w0 >> 16) & 0xFF or on > 1:
                raise FillError("f3d_to_f3dex2: %s: a G_TEXTURE it doesn't know" % where)
            w0 = 0xD7 << 24 | (w0 & 0x3F00) | on << 1
        elif op in (0xB9, 0xBA):  # G_SETOTHERMODE_L, _H
            shift, length = (w0 >> 8) & 0xFF, w0 & 0xFF
            if (w0 >> 16) & 0xFF or not length or shift + length > 32:
                raise FillError("f3d_to_f3dex2: %s: shift %d, length %d" % (where, shift, length))
            w0 = (0xE2 if op == 0xB9 else 0xE3) << 24 | (32 - shift - length) << 8 | (length - 1)
        elif op in (0xB6, 0xB7):  # G_CLEARGEOMETRYMODE, G_SETGEOMETRYMODE
            if w0 & 0xFFFFFF:
                raise FillError("f3d_to_f3dex2: %s: a geometry mode with a first word" % where)
            bits = _f3d_geometry(w1, where)
            w0, w1 = (0xD9 << 24 | (~bits & 0xFFFFFF), 0) if op == 0xB6 else (0xD9FFFFFF, bits)
        elif op == 0xBC:    # G_MOVEWORD: the light count (G_MW_NUMLIGHT) or a segment (G_MW_SEGMENT)
            index, offset = w0 & 0xFF, (w0 >> 8) & 0xFFFF
            if index == 2 and offset == 0 and 0x80000040 <= w1 <= 0x80000100 and not w1 % 32:
                w1 = ((w1 - 0x80000000) // 32 - 1) * 24
            elif index != 6 or offset % 4 or offset >= 64:
                raise FillError("f3d_to_f3dex2: %s: G_MOVEWORD %d at %d, not the light count or a segment" % (
                    where, index, offset))
            w0 = 0xDB << 24 | index << 16 | offset
        elif op == 0xFC:    # G_SETCOMBINE
            if pass2:
                w0 = (w0 & ~CC_CYCLE2_W0) | CC_PASS2_W0
                w1 = (w1 & ~CC_CYCLE2_W1) | CC_PASS2_W1
        elif not 0xE6 <= op <= 0xFD:
            raise FillError("f3d_to_f3dex2: %s: an opcode it doesn't convert" % where)
        struct.pack_into(">II", out, i, w0, w1)
    return bytes(out)


def xform_geo_joints(data, params):
    """geo_joints COUNT OFFSET...: a run of a Super Mario 64 geo layout as its animated parts' joints: for each of the
    COUNT offsets (each a GEO_ANIMATED_PART command's in the run, 0x13, 12 bytes), its translation from its parent (s16
    x, y, z: the command's bytes 2..7), in the params' order; the output zero-padded to a multiple of 16"""
    if not params or params[0] != len(params) - 1 or not params[0]:
        raise FillError("geo_joints: COUNT, then COUNT offsets")
    out = bytearray()
    for off in params[1:]:
        if off % 4 or off + 12 > len(data):
            raise FillError("geo_joints: an animated part at %#x, outside the run (%#x bytes)" % (off, len(data)))
        if data[off] != 0x13:
            raise FillError("geo_joints: the command at %#x is %#04x, not an animated part" % (off, data[off]))
        out += data[off + 2:off + 8]
    return bytes(out + bytes(-len(out) % 16))


ANIM_ROW = 128           # an animation row: 64 s16 (the root's translation, each part's rotation, a zero pad)
ANIM_HEAD = 16           # an animation's head in the piece: rows, start, loopStart, flags, rowSize, first, pad


def xform_sm64_anim_rows(data, params):
    """sm64_anim_rows PARTS: one Super Mario 64 animation (its table row's bytes: the header, the channel index and the
    values, its offsets from its own start) as rows a frame, for a stream that reads one row a frame. Out: a head of
    six u16 (rows, start and loopStart counted from the first frame kept, the flags, the row size 128, the first frame
    kept) and four zero bytes; then a row for each frame from the first kept to loopEnd: channel c (the root's x, y, z,
    then each part's x, y, z) at frame f is its values[start_c + min(f, count_c - 1)] (the game's own rule), the rest
    of the row zeros. The frames kept start at startFrame for an animation played once (flag 1), else at the lesser of
    startFrame and loopStart; loopStart is clamped into the rows. Refused: a part count not PARTS, a channel with no
    values, an index or value past the run, nothing to keep."""
    (parts,) = params
    if len(data) < 0x18:
        raise FillError("sm64_anim_rows: %#x bytes, shorter than an animation's header" % len(data))
    flags, _div, start, loop_start, loop_end, bones, values_at, index_at, _length = struct.unpack_from(
        ">hhhhhhIII", data, 0)
    channels = 3 + 3 * bones
    if bones != parts or 2 * channels + 2 > ANIM_ROW:
        raise FillError("sm64_anim_rows: %d parts, not %d" % (bones, parts))
    if index_at + 4 * channels > len(data):
        raise FillError("sm64_anim_rows: its index runs past the run")
    first = start if flags & 1 else min(start, loop_start)
    first = max(first, 0)
    rows = loop_end - first
    if rows <= 0:
        raise FillError("sm64_anim_rows: no frame from %d to its end %d" % (first, loop_end))
    index = [struct.unpack_from(">HH", data, index_at + 4 * c) for c in range(channels)]
    for count, at in index:
        if count == 0 or values_at + 2 * (at + count) > len(data):
            raise FillError("sm64_anim_rows: a channel's values (%d at %d) past the run, or none" % (count, at))
    clamp = lambda v: max(0, min(v - first, rows - 1))  # noqa: E731
    out = bytearray(struct.pack(">HHHHHH", rows, clamp(start), clamp(loop_start), flags & 0xFFFF, ANIM_ROW, first))
    out += bytes(ANIM_HEAD - len(out))
    for f in range(first, loop_end):
        row = bytearray(ANIM_ROW)
        for c, (count, at) in enumerate(index):
            row[2 * c:2 * c + 2] = data[values_at + 2 * (at + min(f, count - 1)):][:2]
        out += row
    return bytes(out)


EDIT_LOW, EDIT_JUMP, EDIT_HIGH, EDIT_SKIP = 0, 1, 2, 3  # An edit_words edit's top two bits
EDITS_A_WORD = 3  # The most of a piece's words its edits may change: one in this many


def xform_edit_words(data, params):
    """edit_words EDIT...: a run of a game's own code and its tables with some of the numbers in it made others (where a
    field of a structure is, the function a call goes to), the rest as it is. Each EDIT is of the word SKIP words past
    the last one's (the first, from the run's start; 0: the same word again), by its top two bits:
        0  SKIP (14 bits) HALF (16)   its low half made HALF
        1  SKIP (4 bits) TO (26)      its low 26 bits made TO: where a jump goes
        2  SKIP (14 bits) HALF (16)   its high half made HALF
        3  SKIP (30 bits)             nothing: a skip too far for the next one's own
    A piece's edits are at most a third of its words (check_piece): numbers for the game's own code, never code."""
    if len(data) % 4:
        raise FillError("edit_words takes whole words")
    words = list(struct.unpack(">%dI" % (len(data) // 4), data))
    at = 0
    for edit in params:
        kind = edit >> 30
        at += edit & 0x3FFFFFFF if kind == EDIT_SKIP else edit >> 26 & 0xF if kind == EDIT_JUMP else edit >> 16 & 0x3FFF
        if kind == EDIT_SKIP:
            continue
        if at >= len(words):
            raise FillError("edit_words: an edit past its run")
        if kind == EDIT_LOW:
            words[at] = words[at] & 0xFFFF0000 | edit & 0xFFFF
        elif kind == EDIT_HIGH:
            words[at] = words[at] & 0xFFFF | (edit & 0xFFFF) << 16
        else:
            words[at] = words[at] & 0xFC000000 | edit & 0x03FFFFFF
    return struct.pack(">%dI" % len(words), *words)


# name -> (function, its param count or None, keeps_words): keeps_words, the same length out as in with every word a
# relocation lands on unchanged, so the run may hold pointer words (build_piece checks each)
TRANSFORMS = {"vtx_taper": (xform_vtx_taper, 6, False), "f3d_to_f3dex2": (xform_f3d_to_f3dex2, 1, True),
              "geo_joints": (xform_geo_joints, None, False),
              "sm64_anim_rows": (xform_sm64_anim_rows, 1, False), "edit_words": (xform_edit_words, None, False)}


def keeps_words(name):
    """Whether a transform keeps its run's words a relocation lands on (TRANSFORMS' third column)"""
    t = TRANSFORMS.get(name, ())
    return len(t) > 2 and bool(t[2])


class FillError(Exception):
    """What went wrong, in words a player can act on."""


class MissingRoms(FillError):
    """A hollow piece's game wasn't given: .games, the games' keys."""

    def __init__(self, games):
        self.games = games
        FillError.__init__(self, "missing: your %s ROM%s" % (
            " and ".join("%s (%s)" % (GAME_NAMES[g], NEEDED[g]) for g in games), "s" if len(games) > 1 else ""))


def sha1_hex(data):
    return hashlib.sha1(data).hexdigest()


# ------------------------------------------------------------------------------------------------- ROMs, byte order

def rom_order(data):
    """'z64', 'v64' (byte-swapped), 'n64' (word-swapped) or None, from the first word."""
    magic = bytes(data[:4])
    return {b"\x80\x37\x12\x40": "z64", b"\x37\x80\x40\x12": "v64", b"\x40\x12\x37\x80": "n64"}.get(magic)


def to_z64(data):
    """The ROM in .z64 (big-endian) byte order, or None when it isn't an N64 ROM."""
    order = rom_order(data)
    if order is None or len(data) % 4:
        return None
    if order == "z64":
        return bytes(data)
    a = array.array("H" if order == "v64" else "I")
    if order == "n64" and a.itemsize != 4:
        return b"".join(bytes(data[i:i + 4])[::-1] for i in range(0, len(data), 4))
    a.frombytes(bytes(data))
    a.byteswap()
    return a.tobytes()


class RomInfo:
    """What a file is: its game and version (from its SHA-1, else its header), and for a ROM of the mod's, its state."""

    def __init__(self, name, data, order, game, version, exact, sha1, mod=None, note=""):
        self.name, self.data, self.order = name, data, order
        self.game, self.version, self.exact, self.sha1 = game, version, exact, sha1
        self.mod = mod  # None, or the fill's state: 'hollow', 'filled', 'partly filled'
        self.note = note

    def label(self):
        if self.data is None:
            return "not an N64 ROM"
        if self.game is None:
            title = bytes(self.data[0x20:0x34]).decode("ascii", "replace").strip()
            return "not Majora's Mask, Ocarina of Time or Super Mario 64 (its header says %r)" % title
        if self.mod:
            return "Majora's Mask mod (%s)" % self.mod
        return "%s (%s)" % (GAME_NAMES[self.game], self.version)

    def describe(self):
        text = "%s: %s" % (self.name, self.label())
        if self.order and self.order != "z64":
            text += ", " + ORDER_NAMES[self.order]
        if self.note:
            text += ": " + self.note
        return text


def _header_version(game, data):
    region = chr(data[0x3E]) if 0x20 <= data[0x3E] < 0x7F else "?"
    rev = data[0x3F]
    if (game, region, rev) in VERSIONS:
        return VERSIONS[(game, region, rev)]
    return "%s, revision %d" % (REGIONS.get(region, "region " + region), rev)


def identify(source, name=None):
    """What a ROM is, from a path or its bytes (in any byte order): a RomInfo, its .data the .z64 form (None when the
    file isn't an N64 ROM)."""
    if isinstance(source, (bytes, bytearray, memoryview)):
        raw, name = source, name or "the ROM"
    else:
        with open(source, "rb") as f:
            raw = f.read()
        name = name or os.path.basename(str(source))
    order = rom_order(raw)
    data = to_z64(raw) if order else None
    if data is None or len(data) < 0x1000:
        return RomInfo(name, None, None, None, None, False, None)
    sha = sha1_hex(data)
    if sha in KNOWN_ROMS:
        game, version = KNOWN_ROMS[sha]
        return RomInfo(name, data, order, game, version, True, sha)
    game = HEADER_GAMES.get(bytes(data[0x3C:0x3E]))
    if game is None:
        title = bytes(data[0x20:0x34]).upper()
        for key, prefix in (("mm", b"ZELDA MAJORA"), ("oot", b"THE LEGEND OF ZELDA"), ("sm64", b"SUPER MARIO 64")):
            if title.startswith(prefix):
                game = key
    if game is None:
        return RomInfo(name, data, order, None, None, False, sha)
    version = _header_version(game, data)
    if game == "mm":
        try:
            _at, table = find_table(data)
        except FillError:
            table = None
        if table is not None:
            states = set(_piece_states(data, table, quiet=True))
            mod = "hollow" if states <= {"hollow"} else "filled" if states == {"filled"} else "partly filled"
            return RomInfo(name, data, order, game, version, False, sha, mod=mod)
        if hashlib.md5(data).hexdigest() == MM_DECOMPRESSED_MD5:
            return RomInfo(name, data, order, game, "US 1.0, decompressed", False, sha,
                           note="the patch needs the original (compressed) US 1.0 dump")
    if version == NEEDED[game]:
        note = "not the dump the mod is made from (a hack, a bad dump or a decompressed one?): its files are checked " \
               "one by one"
    else:
        note = "the mod is made from %s; its files are checked one by one, and it's refused if the ones the mod " \
               "reads differ" % NEEDED[game]
    if game == "mm":
        note = ("not the original dump the patch is made from (a hack or a bad dump?)" if version == NEEDED["mm"]
                else "the patch needs Majora's Mask %s" % NEEDED["mm"])
    return RomInfo(name, data, order, game, version, False, sha, note=note)


# ------------------------------------------------------------------------------------------------- codecs

def yaz0(data, start=0):
    """Yaz0 (Zelda's file compression) decoded, from data[start:]."""
    if bytes(data[start:start + 4]) != b"Yaz0":
        raise FillError("not Yaz0 data")
    size = struct.unpack_from(">I", data, start + 4)[0]
    out = bytearray(size)
    s, d = start + 16, 0
    try:
        while d < size:
            code = data[s]
            s += 1
            for _ in range(8):
                if d >= size:
                    break
                if code & 0x80:
                    out[d] = data[s]
                    d += 1
                    s += 1
                else:
                    b1, b2 = data[s], data[s + 1]
                    s += 2
                    r = d - ((b1 & 0x0F) << 8 | b2) - 1
                    n = b1 >> 4
                    if n == 0:
                        n = data[s] + 0x12
                        s += 1
                    else:
                        n += 2
                    d = _lz_copy(out, d, r, n, size)
                code = (code << 1) & 0xFF
    except IndexError:
        raise FillError("damaged Yaz0 data (it ends early)")
    return bytes(out)


def mio0(data, start=0):
    """MIO0 (Super Mario 64's compression) decoded, from data[start:]."""
    if bytes(data[start:start + 4]) != b"MIO0":
        raise FillError("not MIO0 data")
    size, comp, raw = struct.unpack_from(">III", data, start + 4)
    out = bytearray(size)
    bits_at, ci, ri = start + 16, start + comp, start + raw
    word = nbits = d = 0
    try:
        while d < size:
            if nbits == 0:
                word = struct.unpack_from(">I", data, bits_at)[0]
                bits_at += 4
                nbits = 32
            bit = word & 0x80000000
            word = (word << 1) & 0xFFFFFFFF
            nbits -= 1
            if bit:
                out[d] = data[ri]
                ri += 1
                d += 1
            else:
                v = data[ci] << 8 | data[ci + 1]
                ci += 2
                d = _lz_copy(out, d, d - (v & 0xFFF) - 1, (v >> 12) + 3, size)
    except (IndexError, struct.error):
        raise FillError("damaged MIO0 data (it ends early)")
    return bytes(out)


def _lz_copy(out, d, r, n, size):
    """An LZ back-reference: n bytes from r to d (overlapping repeats what it has just written); returns the new d."""
    if r < 0:
        raise FillError("damaged compressed data (a copy from before its start)")
    n = min(n, size - d)
    dist = d - r
    if dist >= n:
        out[d:d + n] = out[r:r + n]
    else:
        out[d:d + n] = (bytes(out[r:d]) * (n // dist + 1))[:n]
    return d + n


def decode(codec, data, start=0, end=None):
    """A source's bytes from a ROM: raw [start, end), or a Yaz0 or MIO0 block at start (end bounds what it reads)."""
    block = data[start:end] if end else data[start:]
    if codec == "raw":
        return bytes(block)
    if codec == "yaz0":
        return yaz0(block)
    if codec == "mio0":
        return mio0(block)
    raise FillError("unknown codec %r" % codec)


# ------------------------------------------------------------------------------------------------- BPS patches

def _bps_number(patch, p):
    value, shift = 0, 1
    while True:
        x = patch[p]
        p += 1
        value += (x & 0x7F) * shift
        if x & 0x80:
            return value, p
        shift <<= 7
        value += shift


def bps_info(patch):
    """(source size, target size, source CRC-32, target CRC-32) of a BPS patch, checking its own CRC-32."""
    if len(patch) < 19 or bytes(patch[:4]) != b"BPS1":
        raise FillError("the patch isn't a BPS patch")
    patch_crc = struct.unpack_from("<I", patch, len(patch) - 4)[0]
    if zlib.crc32(memoryview(patch)[:-4]) != patch_crc:
        raise FillError("the .bps file is damaged (its own checksum is wrong): download it again")
    try:
        ssize, p = _bps_number(patch, 4)
        tsize, p = _bps_number(patch, p)
    except IndexError:
        raise FillError("the .bps file is damaged")
    scrc, tcrc = struct.unpack_from("<II", patch, len(patch) - 12)
    return ssize, tsize, scrc, tcrc


def bps_apply(source, patch):
    """The patched ROM (a bytearray): the patch's source, target and own CRC-32s checked, every action's bounds too."""
    ssize, tsize, scrc, tcrc = bps_info(patch)
    if len(source) != ssize or zlib.crc32(source) != scrc:
        raise FillError("the Majora's Mask ROM isn't the one the patch was made from (it needs Majora's Mask %s)"
                        % NEEDED["mm"])
    end = len(patch) - 12
    try:
        _ssize, p = _bps_number(patch, 4)
        _tsize, p = _bps_number(patch, p)
        meta, p = _bps_number(patch, p)
        p += meta
        out = bytearray(tsize)
        o = srel = trel = 0
        while p < end:
            d, p = _bps_number(patch, p)
            action, length = d & 3, (d >> 2) + 1
            if o + length > tsize:
                raise FillError("the .bps file is damaged (it writes past its target)")
            if action == 0:  # SourceRead
                if o + length > ssize:
                    raise FillError("the .bps file is damaged (it reads past its source)")
                out[o:o + length] = source[o:o + length]
            elif action == 1:  # TargetRead
                if p + length > end:
                    raise FillError("the .bps file is damaged (it ends early)")
                out[o:o + length] = patch[p:p + length]
                p += length
            elif action == 2:  # SourceCopy
                d, p = _bps_number(patch, p)
                srel += -(d >> 1) if d & 1 else d >> 1
                if srel < 0 or srel + length > ssize:
                    raise FillError("the .bps file is damaged (it copies from outside its source)")
                out[o:o + length] = source[srel:srel + length]
                srel += length
            else:  # TargetCopy, which may overlap what it writes
                d, p = _bps_number(patch, p)
                trel += -(d >> 1) if d & 1 else d >> 1
                if trel < 0 or trel >= o:
                    raise FillError("the .bps file is damaged (it copies from outside what it has written)")
                gap = o - trel
                if gap >= length:
                    out[o:o + length] = out[trel:trel + length]
                else:
                    out[o:o + length] = (bytes(out[trel:o]) * (length // gap + 1))[:length]
                trel += length
            o += length
    except IndexError:
        raise FillError("the .bps file is damaged (it ends early)")
    if o != tsize or zlib.crc32(out) != tcrc:
        raise FillError("applying the patch gave the wrong result")
    return out


# ------------------------------------------------------------------------------------------------- the header's CRC

def cic6105(rom):
    """The N64 header's two checksum words (8 bytes, for 0x10-0x18) as the CIC-6105 boot code computes them over
    0x1000-0x101000: what ipl3checksum computes for CIC_X105."""
    if len(rom) < CIC_END:
        raise FillError("the ROM is too small (%#x bytes)" % len(rom))
    m = 0xFFFFFFFF
    t1 = t2 = t3 = t4 = t5 = t6 = 0xDF26F436
    words = struct.unpack_from(">%dI" % ((CIC_END - CIC_START) // 4), rom, CIC_START)
    boot = struct.unpack_from(">64I", rom, 0x40 + 0x710)
    for n, d in enumerate(words):
        s = (t6 + d) & m
        if s < t6:
            t4 = (t4 + 1) & m
        t6 = s
        t3 ^= d
        sh = d & 0x1F
        r = ((d << sh) | (d >> (32 - sh))) & m if sh else d
        t5 = (t5 + r) & m
        t2 = t2 ^ r if t2 > d else t2 ^ t6 ^ d
        t1 = (t1 + (boot[n & 0x3F] ^ d)) & m
    return struct.pack(">II", t6 ^ t4 ^ t3, t5 ^ t2 ^ t1)


# ------------------------------------------------------------------------------------------------- Zelda's file table

def find_dmadata(rom, hint=None):
    """The offset of a Zelda ROM's file table (dmadata): its first entry makerom {0, 0x1060, 0, 0}, its third the
    table itself (at the hint first: OoT 1.0's 0x7430, MM's 0x1A500)."""
    pattern = struct.pack(">IIII", 0, 0x1060, 0, 0)

    def table_at(at):
        if at % 16 or at + 48 > len(rom) or bytes(rom[at:at + 16]) != pattern:
            return False
        vs, _ve, rs, _re = struct.unpack_from(">IIII", rom, at + 32)
        return vs == at or rs == at

    if hint is not None and table_at(hint):
        return hint
    i = rom.find(pattern)
    while i >= 0:
        if table_at(i):
            return i
        i = rom.find(pattern, i + 1)
    raise FillError("its file table (dmadata) isn't where a Zelda ROM has it")


def dma_entries(rom, hint=None):
    """The file table's entries, (vromStart, vromEnd, romStart, romEnd) each."""
    at = find_dmadata(rom, hint)
    out = []
    o = at
    while o + 16 <= len(rom):
        e = struct.unpack_from(">IIII", rom, o)
        if o != at and e[0] == 0 and e[1] == 0:
            break
        out.append(e)
        o += 16
    return out


def dma_file(rom, entry):
    """A file of the file table, decompressed (raw when its romEnd is 0, else Yaz0)."""
    vs, ve, rs, re_ = entry
    if rs == 0xFFFFFFFF or ve < vs:
        raise FillError("file %#x isn't in this ROM" % vs)
    if re_ == 0:
        if rs + (ve - vs) > len(rom):
            raise FillError("file %#x runs past the ROM's end" % vs)
        return bytes(rom[rs:rs + (ve - vs)])
    if re_ > len(rom) or re_ < rs:
        raise FillError("file %#x runs past the ROM's end" % vs)
    return yaz0(rom[rs:re_])


# ------------------------------------------------------------------------------------------------- the table's parts

class Source:
    """A source file: where it is in its game's ROM, its decompressed size and SHA-1, and its per-range gates
    [(offset, length, sha1 hex)]."""

    def __init__(self, name, game, locator, a, b=0, codec="raw", size=0, sha1="", ranges=()):
        self.name, self.game, self.locator, self.a, self.b = name, game, locator, a, b
        self.codec, self.size, self.sha1 = codec, size, sha1
        self.ranges = [tuple(r) for r in ranges]

    def key(self):
        return (self.name, self.game, self.locator, self.a, self.b, self.codec, self.size, self.sha1,
                tuple(self.ranges))

    def __eq__(self, other):
        return isinstance(other, Source) and self.key() == other.key()

    def __repr__(self):
        return "Source(%r, %s %s %#x)" % (self.name, self.game, self.locator, self.a)

    def where(self):
        if self.locator == "file":
            return "the file at VROM %#x" % self.a
        return "ROM %#x-%#x" % (self.a, self.b) if self.b else "ROM %#x" % self.a


class Piece:
    """A piece: its size, SHA-1 and ops (tuples, as the program's lines name them), its id and segment map, and its
    hole (the VROM start of the mod's file that holds it, and the offset in it). Its roots [(name, offset, kind)] are
    the places in it the game's code names (the program's root lines, which tools/foreign.py writes into the piece's
    header as #defines); they aren't in the table, and the patcher never needs them."""

    def __init__(self, name, size, sha1="", ops=(), id=0, segments=DEFAULT_SEGMENTS, hole_vrom=0, hole_offset=0,
                 roots=()):
        self.name, self.size, self.sha1 = name, size, sha1
        self.ops = [tuple(op) for op in ops]
        self.id, self.segments = id, segments
        self.hole_vrom, self.hole_offset = hole_vrom, hole_offset
        self.roots = [tuple(r) for r in roots]

    def key(self):
        return (self.name, self.size, self.sha1, tuple(self.ops), self.id, self.segments, self.hole_vrom,
                self.hole_offset)

    def __eq__(self, other):
        return isinstance(other, Piece) and self.key() == other.key()

    def __repr__(self):
        return "Piece(%r, %#x)" % (self.name, self.size)

    def games(self, sources):
        return sorted({sources[op[1] if op[0] == "copy" else op[2]].game for op in self.ops
                       if op[0] in ("copy", "xform")})


class Table:
    """The fill table: its sources and pieces; read from a ROM, also where it is (at) and its marks."""

    def __init__(self, sources, pieces, marks=None, version=FORMAT_VERSION):
        self.sources = list(sources)
        self.pieces = list(pieces)
        self.marks = list(marks) if marks is not None else [0] * len(self.pieces)
        self.version = version
        self.at = 0
        self.size = 0
        self.marks_at = 0

    def source_map(self):
        return {s.name: s for s in self.sources}


def _check_name(name, what):
    if not name or len(name) > 120 or any(not (c.isalnum() or c in "_:.-") for c in name) or not name.isascii():
        raise FillError("%s name %r: letters, digits and _ : . - only" % (what, name))


def _u32(v, what):
    if not isinstance(v, int) or v < 0 or v > 0xFFFFFFFF:
        raise FillError("%s: %r isn't a 32-bit number" % (what, v))
    return v


# ------------------------------------------------------------------------------------------------- the interpreter

def check_piece(piece, sources, pieces=None):
    """Refuses a program the patcher can't run exactly: unknown ops or sources, a read past its source or outside its
    ranges, a write past the piece, bytes written twice or not at all (copy, zero and xform cover the piece once
    between them and the put32s), a reloc not inside a copy, put32s over their budget, a size not a multiple of 8, or
    bases that don't cover its relocs (the docstring's rule). sources: name -> Source; pieces (the table's, name ->
    Piece), when given, the pieces its bases name: each one of them, basing that segment on itself."""
    size = piece.size
    if not isinstance(size, int) or size <= 0 or size % 8:
        raise FillError("%s: its size %r isn't a positive multiple of 8" % (piece.name, size))
    writes, relocs, puts = [], [], []
    bases = {}
    put_bytes = 0
    for op in piece.ops:
        kind = op[0]
        args = op[1:]
        where = "%s: %s" % (piece.name, " ".join(str(a) for a in op))
        if kind not in OPS:
            raise FillError("%s: unknown op" % where)
        if kind == "base":
            if len(args) != 2 or not isinstance(args[0], int) or not 0 <= args[0] <= 0x0F:
                raise FillError("%s: base takes SEG (0-15) PIECE" % where)
            _check_name(args[1], "a base's piece")
            if args[0] in bases:
                raise FillError("%s: two bases for segment %d" % (where, args[0]))
            if not piece.segments >> args[0] & 1:
                raise FillError("%s: segment %d isn't in its segment map" % (where, args[0]))
            bases[args[0]] = args[1]
            continue
        for a in args[1:] if kind in ("copy",) else args[2:] if kind == "xform" else args:
            _u32(a, where)
        if kind == "copy":
            if len(args) != 4:
                raise FillError("%s: copy takes SOURCE FROM TO LEN" % where)
            src, frm, to, length = args
            if src not in sources:
                raise FillError("%s: no source %r" % (where, src))
            _check_read(piece, sources[src], frm, length, where)
            writes.append((to, to + length, "copy"))
        elif kind == "zero":
            if len(args) != 2:
                raise FillError("%s: zero takes TO LEN" % where)
            writes.append((args[0], args[0] + args[1], "zero"))
        elif kind == "xform":
            if len(args) < 6:
                raise FillError("%s: xform takes NAME SOURCE FROM LEN TO OUTLEN PARAM..." % where)
            name, src, frm, length, to, outlen = args[:6]
            if name not in TRANSFORMS:
                raise FillError("%s: no transform %r (a patcher from another build?)" % (where, name))
            count = TRANSFORMS[name][1]
            if count is not None and len(args) - 6 != count:
                raise FillError("%s: %s takes %d params" % (where, name, count))
            if src not in sources:
                raise FillError("%s: no source %r" % (where, src))
            _check_read(piece, sources[src], frm, length, where)
            if keeps_words(name) and outlen != length:
                raise FillError("%s: %s keeps its run's words, so it writes as many bytes as it reads" % (where, name))
            writes.append((to, to + outlen, "xform-words" if keeps_words(name) else "xform"))
        elif kind == "reloc":
            if len(args) != 3:
                raise FillError("%s: reloc takes TO SEG ADD" % where)
            to, seg, add = args
            if to % 4 or seg > 0x0F or add > 0xFFFFFF:
                raise FillError("%s: reloc's site must be a word, its segment 0-15, its addend under 0x1000000"
                                % where)
            relocs.append((to, to + 4, where))
        elif kind == "put32":
            if len(args) < 2:
                raise FillError("%s: put32 takes TO WORD..." % where)
            to = args[0]
            if to % 4:
                raise FillError("%s: put32's place must be a word" % where)
            puts.append((to, to + 4 * (len(args) - 1), where))
            put_bytes += 4 * (len(args) - 1)
    edited = [op for op in piece.ops if op[0] == "xform" and op[1] == "edit_words"]
    edits = sum(e >> 30 != EDIT_SKIP for op in edited for e in op[7:])
    if edits * EDITS_A_WORD > sum(op[4] // 4 for op in edited):
        raise FillError("%s: its edit_words change %d words, over a third of the words they read" % (piece.name, edits))
    budget = min(size // 16, PUT32_MAX_BYTES)
    if put_bytes > budget:
        raise FillError("%s: its put32s write %d bytes, over their budget of %d (a sixteenth of the piece, at most "
                        "4 KB: the mod's own words only)" % (piece.name, put_bytes, budget))
    for s, e, _k in writes + [(s, e, "put32") for s, e, _w in puts] + [(s, e, "reloc") for s, e, _w in relocs]:
        if e <= s or e > size:
            raise FillError("%s: an op writes [%#x, %#x), outside the piece (%#x bytes)" % (piece.name, s, e, size))
    writes.sort()
    for (s1, e1, k1), (s2, e2, k2) in zip(writes, writes[1:]):
        if s2 < e1:
            raise FillError("%s: %s at %#x and %s at %#x write the same bytes" % (piece.name, k1, s1, k2, s2))
    puts.sort()
    for (s1, e1, w1), (s2, _e2, _w2) in zip(puts, puts[1:]):
        if s2 < e1:
            raise FillError("%s: two put32s write the same bytes" % w1)
    # A put32 lies over copies or where nothing else writes; the rest of the piece is copy, zero and xform
    for s, e, w in puts:
        for ws, we, wk in writes:
            if s < we and ws < e and wk != "copy":
                raise FillError("%s: a put32 may lie over a copy, or where nothing else writes, not over a %s"
                                % (w, wk))
    covered = sorted(writes + [(s, e, "put32") for s, e, _w in puts])
    at = 0
    for s, e, _k in covered:
        if s > at:
            raise FillError("%s: bytes [%#x, %#x) are written by no op (an explicit zero, if they're zeros)"
                            % (piece.name, at, s))
        at = max(at, e)
    if at < size:
        raise FillError("%s: bytes [%#x, %#x) are written by no op (an explicit zero, if they're zeros)"
                        % (piece.name, at, size))
    read = {op[1] for op in piece.ops if op[0] == "copy"} | {op[2] for op in piece.ops if op[0] == "xform"}
    for name in sorted(read):
        source = sources[name]
        if source.size < RANGE_MIN:
            raise FillError("%s: its source %s is %d bytes, under %d: its SHA-1 would give its bytes away" % (
                piece.name, name, source.size, RANGE_MIN))
        for off, length, _h in source.ranges:
            if length < RANGE_MIN:
                raise FillError("%s: %s's range at %#x is %d bytes, under %d: its SHA-1 would give its bytes away "
                                "(gate a short read inside a wider range: fillkit.widen_ranges)" % (
                                    piece.name, name, off, length, RANGE_MIN))
    names = set()
    for root in getattr(piece, "roots", ()):
        # (A number root is a number the code names, not a place: a voice's BYTES, its whole length, may be the size)
        inside = (len(root) in (3, 4) and isinstance(root[1], int) and
                  (0 <= root[1] <= 0xFFFFFFFF if len(root) == 3 and root[2] == "number" else 0 <= root[1] < size))
        if (not inside or root[0] in names
                or (len(root) == 4 and (not isinstance(root[3], int) or root[3] <= 0 or root[1] + root[3] > size))):
            raise FillError("%s: its root %r isn't a name once, at an offset inside the piece, and a kind (and a size "
                            "inside the piece)" % (piece.name, root))
        _check_name(root[0], "a root's")
        _check_name(root[2], "a root's kind")
        names.add(root[0])
    relocs.sort()
    for (s1, _e1, w1), (s2, _e2, _w2) in zip(relocs, relocs[1:]):
        if s2 == s1:
            raise FillError("%s: two relocs at one site" % w1)
    _check_bases(piece, bases, pieces)
    for s, e, w in relocs:
        if not any(ws <= s and e <= we and wk in ("copy", "xform-words") for ws, we, wk in writes):
            raise FillError("%s: a reloc's site must lie inside one copy, or one transform that keeps its words (it "
                            "rewrites a word of the source's)" % w)
        if any(ps < e and s < pe for ps, pe, _pw in puts):
            raise FillError("%s: a reloc's site is under a put32" % w)


def _check_bases(piece, bases, pieces):
    """The base rule (the docstring's): without bases, every reloc into one segment (its own); with them, every reloc
    into a based segment, one of them based on the piece itself, and (pieces given) each other one on a piece of the
    table that bases that segment on itself"""
    segs = sorted({op[2] for op in piece.ops if op[0] == "reloc"})
    if not bases:
        if len(segs) > 1:
            raise FillError("%s: its relocs go into segments %s, but a piece with no base op relocates only into its "
                            "own (one into another piece's segment needs a base naming that piece)"
                            % (piece.name, ", ".join("%d" % s for s in segs)))
        return
    loose = [s for s in segs if s not in bases]
    if loose:
        raise FillError("%s: its relocs into segment %s have no base, and the piece has bases: each reloc of a based "
                        "piece counts from the start of a piece that a base names" % (piece.name, loose[0]))
    if piece.name not in bases.values():
        raise FillError("%s: it has bases, but none for its own segment naming itself" % piece.name)
    if pieces is None:
        return
    for seg, name in sorted(bases.items()):
        if name == piece.name:
            continue
        other = pieces.get(name)
        if other is None:
            raise FillError("%s: its base for segment %d names %s, which isn't a piece of the table" % (
                piece.name, seg, name))
        if ("base", seg, name) not in other.ops:
            raise FillError("%s: its base for segment %d names %s, which doesn't hold that segment (it has no base "
                            "for segment %d naming itself)" % (piece.name, seg, name, seg))


def piece_bases(piece):
    """{segment: piece name} of a piece's base ops"""
    return {op[1]: op[2] for op in piece.ops if op[0] == "base"}


def _base_words(piece, data, pieces, sign):
    """The piece's bytes with each reloc site into a based segment moved by its piece's hole offset (sign 1: based,
    -1: unbased), each checked to point inside that piece; raises FillError naming the site"""
    bases = piece_bases(piece)
    if not bases:
        return bytes(data)
    out = bytearray(data)
    for op in piece.ops:
        if op[0] != "reloc" or op[2] not in bases:
            continue
        _k, to, seg, _add = op
        other = pieces.get(bases[seg])
        if other is None:
            raise FillError("%s: its base for segment %d names %s, which isn't a piece of the table" % (
                piece.name, seg, bases[seg]))
        w = struct.unpack_from(">I", out, to)[0]
        off = (w & 0xFFFFFF) - (other.hole_offset if sign < 0 else 0)
        if w >> 24 != seg or not 0 <= off < other.size:
            raise FillError("%s: the word at %#x points outside %s (%#x bytes), so its base can't be applied: the "
                            "fixup is refused" % (piece.name, to, other.name, other.size))
        new = off + (other.hole_offset if sign > 0 else 0)
        if new > 0xFFFFFF:
            raise FillError("%s: the word at %#x would point past its segment once based: the fixup is refused" % (
                piece.name, to))
        struct.pack_into(">I", out, to, seg << 24 | new)
    return bytes(out)


def based(piece, data, pieces):
    """A built piece's bytes as they go into its hole: each reloc site into a based segment plus the hole offset of
    the piece its base names (pieces: name -> Piece, the table's, their holes fixed up)"""
    return _base_words(piece, data, pieces, 1)


def unbased(piece, data, pieces):
    """A hole's bytes as the piece was built (what its SHA-1 is of): based's inverse, each site checked"""
    return _base_words(piece, data, pieces, -1)


def check_offsets(table):
    """Refuses a table whose piece lies at an offset of its file with relocs and no base for its own segment (its
    pointers would be off by that offset; a piece with no pointer, plain data, may lie anywhere)"""
    for p in table.pieces:
        if p.hole_offset and any(op[0] == "reloc" for op in p.ops) and p.name not in piece_bases(p).values():
            raise FillError("%s: its hole is at offset %#x of its file, but its program has no base naming itself: "
                            "its pointers would be off by that much, so the table is refused" % (p.name,
                                                                                                p.hole_offset))


def _check_read(piece, source, frm, length, where):
    if length <= 0 or frm + length > source.size:
        raise FillError("%s: it reads [%#x, %#x) of %s, which is %#x bytes" % (where, frm, frm + length, source.name,
                                                                             source.size))
    if source.ranges and not _inside_ranges(frm, frm + length, source.ranges):
        raise FillError("%s: it reads [%#x, %#x) of %s, outside its gated ranges" % (where, frm, frm + length,
                                                                                    source.name))


def _inside_ranges(s, e, ranges):
    for rs, rl, _h in sorted(ranges):
        if rs <= s < rs + rl:
            s = rs + rl
            if s >= e:
                return True
    return False


def build_piece(piece, sources, files):
    """A piece's bytes from its program: sources name -> Source, files name -> the decompressed source bytes."""
    check_piece(piece, sources)
    buf = bytearray(piece.size)
    for op in piece.ops:
        if op[0] == "copy":
            _k, src, frm, to, length = op
            data = files[src]
            if frm + length > len(data):
                raise FillError("%s: a copy runs past %s" % (piece.name, src))
            buf[to:to + length] = data[frm:frm + length]
        elif op[0] == "xform":
            name, src, frm, length, to, outlen = op[1:7]
            out = TRANSFORMS[name][0](bytes(files[src][frm:frm + length]), tuple(op[7:]))
            if not isinstance(out, (bytes, bytearray)) or len(out) != outlen:
                raise FillError("%s: the transform %s didn't give %#x bytes" % (piece.name, name, outlen))
            buf[to:to + outlen] = out
            if keeps_words(name):
                # Every word a relocation lands on in its run is the source's, unchanged
                for r in piece.ops:
                    if r[0] == "reloc" and to <= r[1] < to + outlen:
                        at = frm + r[1] - to
                        if out[r[1] - to:r[1] - to + 4] != files[src][at:at + 4]:
                            raise FillError("%s: the transform %s changed the word at %#x a relocation lands on" % (
                                piece.name, name, r[1]))
    for op in piece.ops:
        if op[0] == "reloc":
            _k, to, seg, add = op
            w = struct.unpack_from(">I", buf, to)[0]
            struct.pack_into(">I", buf, to, (((w & 0xFFFFFF) + add) & 0xFFFFFF) | seg << 24)
    for op in piece.ops:
        if op[0] == "put32":
            struct.pack_into(">%dI" % (len(op) - 2), buf, op[1], *op[2:])
    return bytes(buf)


def read_ranges(piece):
    """Each source's bytes the piece's ops read, merged: {source name: [(offset, length)]}."""
    reads = {}
    for op in piece.ops:
        if op[0] == "copy":
            reads.setdefault(op[1], []).append((op[2], op[2] + op[4]))
        elif op[0] == "xform":
            reads.setdefault(op[2], []).append((op[3], op[3] + op[4]))
    out = {}
    for name, spans in reads.items():
        merged = []
        for s, e in sorted(spans):
            if merged and s <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        out[name] = [(s, e - s) for s, e in merged]
    return out


def widen_ranges(spans, size):
    """Spans [(offset, length)] of a source of `size` bytes as gated ranges: merged where they meet, each short one
    widened to RANGE_MIN bytes (on, then back, inside the source) and merged again. [(offset, length)]"""
    merged = []
    for s, length in sorted(spans):
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], s + length)
        else:
            merged.append([s, s + length])
    for r in merged:
        if r[1] - r[0] < RANGE_MIN:
            r[1] = min(size, r[0] + RANGE_MIN)
            r[0] = max(0, r[1] - RANGE_MIN)
    out = []
    for s, e in sorted(merged):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(s, e - s) for s, e in out]


def gate_ranges(pieces, files):
    """The per-range gates of the sources the pieces read: {source name: [(offset, length, sha1 hex)]}, each RANGE_MIN
    bytes or more (widen_ranges), for the readers and tools/foreign.py to write (they have the source files)."""
    spans = {}
    for piece in pieces:
        for name, rs in read_ranges(piece).items():
            spans.setdefault(name, []).extend(rs)
    return {name: [(s, n, sha1_hex(files[name][s:s + n])) for s, n in widen_ranges(rs, len(files[name]))]
            for name, rs in spans.items()}


# ------------------------------------------------------------------------------------------------- the table, in bytes

def encode_table(table):
    """The fill table's bytes (format 2) for a Table: its marks zero unless the Table has some."""
    sources, pieces = table.sources, table.pieces
    if len(pieces) > MAX_PIECES or len(sources) > 0xFFFF:
        raise FillError("too many pieces or sources for the table")
    by_name = {}
    for i, s in enumerate(sources):
        _check_name(s.name, "a source's")
        if s.name in by_name:
            raise FillError("two sources named %s" % s.name)
        if s.game not in GAMES or s.codec not in CODECS or s.locator not in LOCATORS:
            raise FillError("%s: unknown game, codec or locator" % s.name)
        if s.locator == "file" and s.game == "sm64":
            raise FillError("%s: Super Mario 64 has no file table (a range, then)" % s.name)
        if s.locator == "range" and s.codec == "raw" and s.b - s.a != s.size:
            raise FillError("%s: a raw range is its file: its end less its start must be its size" % s.name)
        by_name[s.name] = i
    smap = table.source_map()
    ids, pmap = set(), {}
    for p in pieces:
        _check_name(p.name, "a piece's")
        if not 0 <= p.id < MAX_PIECES or p.id in ids:
            raise FillError("%s: its id %r isn't unique and under %d" % (p.name, p.id, MAX_PIECES))
        if p.name in pmap:
            raise FillError("two pieces named %s" % p.name)
        ids.add(p.id)
        pmap[p.name] = p
    for p in pieces:
        if not 0 <= p.segments <= 0xFFFF:
            raise FillError("%s: its segment map must be a 16-bit mask" % p.name)
        check_piece(p, smap, pmap)
    strings = bytearray(b"\0")
    string_at = {"": 0}

    def name_at(text):
        if text not in string_at:
            string_at[text] = len(strings)
            strings.extend(text.encode("ascii") + b"\0")
        return string_at[text]

    src_recs, range_recs = bytearray(), bytearray()
    nranges = 0
    for s in sources:
        digest = _sha1_bytes(s.sha1, s.name)
        src_recs += struct.pack(">BBBBIIII", GAMES[s.game], CODECS[s.codec], LOCATORS[s.locator], 0,
                                name_at(s.name), _u32(s.a, s.name), _u32(s.b, s.name), _u32(s.size, s.name))
        src_recs += digest + struct.pack(">II", nranges, len(s.ranges))
        for off, length, h in s.ranges:
            if off + length > s.size or length <= 0:
                raise FillError("%s: a range runs past the file" % s.name)
            range_recs += struct.pack(">II", off, length) + _sha1_bytes(h, s.name)
            nranges += 1
    piece_recs, ops = bytearray(), bytearray()
    for p in pieces:
        start = len(ops)
        for op in p.ops:
            if op[0] == "copy":
                args = (by_name[op[1]],) + tuple(op[2:])
            elif op[0] == "xform":
                args = (name_at(op[1]), by_name[op[2]]) + tuple(op[3:])
            elif op[0] == "base":
                args = (op[1], pmap[op[2]].id)
            else:
                args = tuple(op[1:])
            if len(args) > 0xFF:
                raise FillError("%s: an op with more than 255 arguments" % p.name)
            ops += struct.pack(">BBH%dI" % len(args), OPS[op[0]], len(args), 0, *args)
        piece_recs += struct.pack(">HHIIIIII", p.id, p.segments, name_at(p.name), p.size, _u32(p.hole_vrom, p.name),
                                  _u32(p.hole_offset, p.name), start, len(ops) - start)
        piece_recs += _sha1_bytes(p.sha1, p.name)
    o_src = HEADER_SIZE
    # The marks start at an 8-byte boundary (the game reads them with one DMA, which wants its RAM and ROM addresses
    # 8-aligned: z_mod_foreign.c), so the names are padded to it
    while (o_src + len(src_recs) + len(range_recs) + len(piece_recs) + len(ops) + len(strings)) % 8:
        strings.append(0)
    o_rng = o_src + len(src_recs)
    o_pcs = o_rng + len(range_recs)
    o_ops = o_pcs + len(piece_recs)
    o_str = o_ops + len(ops)
    o_mrk = o_str + len(strings)
    marks = table.marks if table.marks else [0] * len(pieces)
    total = o_mrk + 4 * len(pieces)
    head = MAGIC + struct.pack(">HHII", FORMAT_VERSION, HEADER_SIZE, total, 0)
    head += struct.pack(">HHIIIIIIIIII", len(sources), len(pieces), o_src, o_rng, nranges, o_pcs, o_ops, len(ops),
                        o_str, len(strings), o_mrk, 0)
    body = bytearray(head + src_recs + range_recs + piece_recs + ops + strings)
    struct.pack_into(">I", body, 0x10, zlib.crc32(body))
    body += struct.pack(">%dI" % len(pieces), *marks)
    assert len(body) == total
    return bytes(body)


def _sha1_bytes(h, what):
    try:
        b = bytes.fromhex(h) if isinstance(h, str) else bytes(h)
    except ValueError:
        b = b""
    if len(b) != 20:
        raise FillError("%s: its SHA-1 isn't 40 hex digits" % what)
    return b


def decode_table(data, at=0):
    """The Table at data[at:]: its magic, version, offsets and CRC-32 checked."""
    if bytes(data[at:at + 8]) != MAGIC:
        raise FillError("no fill table there")
    if at + HEADER_SIZE > len(data):
        raise FillError("the fill table is damaged (it runs past the ROM's end)")
    version, hsize, total, crc = struct.unpack_from(">HHII", data, at + 8)
    if version != FORMAT_VERSION:
        raise FillError("this ROM's fill table is format %d, and this patcher reads format %d (it's from %s build): "
                        "use the patcher from the same build as the patch" % (
                            version, FORMAT_VERSION, "a newer" if version > FORMAT_VERSION else "an older"))
    (nsrc, npcs, o_src, o_rng, nrng, o_pcs, o_ops, ops_size, o_str, str_size, o_mrk,
     _zero) = struct.unpack_from(">HHIIIIIIIIII", data, at + 0x14)
    if hsize != HEADER_SIZE or total > len(data) - at or total % 4:
        raise FillError("the fill table's header is damaged")
    for off, length in ((o_src, nsrc * SOURCE_SIZE), (o_rng, nrng * RANGE_SIZE), (o_pcs, npcs * PIECE_SIZE),
                        (o_ops, ops_size), (o_str, str_size)):
        if off % 4 or off < HEADER_SIZE or off + length > o_mrk:
            raise FillError("the fill table's header is damaged")
    if o_mrk % 4 or o_mrk + 4 * npcs != total:
        raise FillError("the fill table's header is damaged")
    body = bytearray(data[at:at + o_mrk])
    struct.pack_into(">I", body, 0x10, 0)
    if zlib.crc32(body) != crc:
        raise FillError("the fill table is damaged (its CRC-32 is wrong)")
    strings = bytes(data[at + o_str:at + o_str + str_size])

    def name(off):
        if off >= len(strings):
            raise FillError("the fill table's names are damaged")
        end = strings.find(b"\0", off)
        if end < 0:
            raise FillError("the fill table's names are damaged")
        return strings[off:end].decode("ascii", "replace")

    ranges = [struct.unpack_from(">II", data, at + o_rng + RANGE_SIZE * i)
              + (bytes(data[at + o_rng + RANGE_SIZE * i + 8:at + o_rng + RANGE_SIZE * (i + 1)]).hex(),)
              for i in range(nrng)]
    sources = []
    for i in range(nsrc):
        r = at + o_src + SOURCE_SIZE * i
        game, codec, loc, _z, nm, a, b, size = struct.unpack_from(">BBBBIIII", data, r)
        digest = bytes(data[r + 0x14:r + 0x28]).hex()
        first, count = struct.unpack_from(">II", data, r + 0x28)
        if game not in GAME_KEYS or codec not in CODEC_KEYS or loc not in LOCATOR_KEYS or first + count > nrng:
            raise FillError("the fill table's sources are damaged (or from a newer patcher)")
        sources.append(Source(name(nm), GAME_KEYS[game], LOCATOR_KEYS[loc], a, b, CODEC_KEYS[codec], size, digest,
                              ranges[first:first + count]))
    pieces = []
    for i in range(npcs):
        r = at + o_pcs + PIECE_SIZE * i
        pid, segs, nm, size, hole_vrom, hole_off, op_at, op_len = struct.unpack_from(">HHIIIIII", data, r)
        digest = bytes(data[r + 0x1C:r + 0x30]).hex()
        if op_at + op_len > ops_size:
            raise FillError("the fill table's pieces are damaged")
        ops = []
        o, end = at + o_ops + op_at, at + o_ops + op_at + op_len
        while o < end:
            code, argc, _z = struct.unpack_from(">BBH", data, o)
            if o + 4 + 4 * argc > end:
                raise FillError("the fill table's ops are damaged")
            if code not in OP_KEYS:
                raise FillError("%s: the fill table has an op of kind %d, which this patcher (format %d: ops %s) "
                                "doesn't know; it's refused, never skipped: use the patcher from the same build as "
                                "the patch" % (name(nm), code, FORMAT_VERSION,
                                               ", ".join("%d %s" % (v, k) for v, k in sorted(OP_KEYS.items()))))
            args = list(struct.unpack_from(">%dI" % argc, data, o + 4))
            kind = OP_KEYS[code]
            try:
                if kind == "copy":
                    args[0] = sources[args[0]].name
                elif kind == "xform":
                    args[0] = name(args[0])
                    args[1] = sources[args[1]].name
            except IndexError:
                raise FillError("the fill table's ops are damaged")
            ops.append((kind,) + tuple(args))
            o += 4 + 4 * argc
        pieces.append(Piece(name(nm), size, digest, ops, pid, segs, hole_vrom, hole_off))
    by_id = {p.id: p.name for p in pieces}
    for p in pieces:
        for i, op in enumerate(p.ops):
            if op[0] == "base":
                if len(op) != 3 or op[2] not in by_id:
                    raise FillError("the fill table's ops are damaged (%s: a base naming no piece)" % p.name)
                p.ops[i] = ("base", op[1], by_id[op[2]])
    marks = list(struct.unpack_from(">%dI" % npcs, data, at + o_mrk))
    table = Table(sources, pieces, marks, version)
    table.at, table.size, table.marks_at = at, total, at + o_mrk
    return table


def _magic_places(rom, magic):
    """[(offset, its file's end)] of `magic` at a word boundary of every uncompressed file of the ROM's file table"""
    try:
        entries = dma_entries(rom)
    except FillError:
        raise FillError("this isn't a ROM of the mod's (it has no Zelda file table)")
    out = []
    for vs, ve, rs, re_ in entries:
        if re_ != 0 or rs == 0xFFFFFFFF or ve <= vs:
            continue
        start, end = rs, min(rs + (ve - vs), len(rom))
        i = rom.find(magic, start, end)
        while i >= 0:
            if (i - start) % 4 == 0:
                out.append((i, end))
            i = rom.find(magic, i + 1, end)
    return out


def find_table(rom):
    """(offset, Table) of the fill table in a ROM of the mod's: looked for in every uncompressed file of its file table,
    at a word boundary, the one place where it decodes."""
    found, errors = [], []
    for i, _end in _magic_places(rom, MAGIC):
        try:
            found.append((i, decode_table(rom, i)))
        except FillError as e:
            errors.append(str(e))
    if len(found) > 1:
        raise FillError("this ROM has %d fill tables (at %s): it isn't one the build made"
                        % (len(found), ", ".join("%#x" % f[0] for f in found)))
    if not found:
        if errors:
            raise FillError(errors[0])
        raise FillError("this isn't a ROM of the mod's with OoT and Mario 64 parts (it has no fill table)")
    return found[0]


# ------------------------------------------------------------------------------------------------- the item pool

POOL_MAGIC = b"WTF-POOL"
POOL_VERSION = 1
POOL_HEADER = 0x20
POOL_ENTRY = 0x20
POOL_MAX = 32
POOL_NAME_MAX = 27
POOL_NO_ITEM = 0xFF


class Pool:
    """The item pool's record in a ROM: its place, its entries' names and items, and the out-of-pool mask"""

    def __init__(self, at, names, items, out):
        self.at, self.names, self.items, self.out = at, names, items, out

    @property
    def mask_at(self):
        return self.at + 0x10

    def off(self):
        """The names of the entries out of the pool"""
        return [n for i, n in enumerate(self.names) if self.out >> i & 1]


def decode_pool(rom, at, end=None):
    """The Pool at `at` (its file ending at `end`), or FillError saying why it isn't one"""
    end = len(rom) if end is None else end
    if bytes(rom[at:at + 8]) != POOL_MAGIC or at + POOL_HEADER > end:
        raise FillError("no item pool record there")
    version, count, size, zero, out = struct.unpack_from(">HHHHI", rom, at + 8)
    if version != POOL_VERSION:
        raise FillError("its item pool is of version %d, and this patcher reads version %d: use the patcher that came "
                        "with the patch (the same build)" % (version, POOL_VERSION))
    if size != POOL_ENTRY or not 1 <= count <= POOL_MAX or zero or any(rom[at + 0x14:at + POOL_HEADER]) or \
            at + POOL_HEADER + count * POOL_ENTRY > end or out >> count:
        raise FillError("its item pool record is damaged")
    names, items = [], []
    for i in range(count):
        e = at + POOL_HEADER + i * POOL_ENTRY
        ids = [b for b in rom[e:e + 4] if b != POOL_NO_ITEM]
        raw = bytes(rom[e + 4:e + POOL_ENTRY])
        name = raw.split(b"\0", 1)[0]
        if not ids or rom[e] == POOL_NO_ITEM or not 1 <= len(name) <= POOL_NAME_MAX or any(raw[len(name):]) or \
                b"," in name or not all(32 <= c < 127 for c in name):
            raise FillError("its item pool record is damaged (entry %d)" % i)
        names.append(name.decode("ascii"))
        items.append(ids)
    if len({n.lower() for n in names}) != count:
        raise FillError("its item pool record is damaged (two entries of one name)")
    return Pool(at, names, items, out)


def find_pool(rom):
    """The ROM's item pool (a Pool), found as the fill table is; None for a ROM of the mod's without one (from before
    the pool); two refused"""
    found, errors = [], []
    for i, end in _magic_places(rom, POOL_MAGIC):
        try:
            found.append(decode_pool(rom, i, end))
        except FillError as e:
            errors.append(str(e))
    if len(found) > 1:
        raise FillError("this ROM has %d item pool records: it isn't one the build made" % len(found))
    if not found and errors:
        raise FillError(errors[0])
    return found[0] if found else None


def pool_off_names(text):
    """--pool-off's list (names, a comma between): its names, blanks dropped"""
    return [n.strip() for n in (text or "").split(",") if n.strip()]


def set_pool(rom, off, log=None):
    """The item pool's mask written into a ROM of the mod's (a bytearray, .z64 order): exactly the entries named in
    `off` out of the pool (their names, any case), the rest in, then the header's checksum again. True when it changed.
    An unknown name is refused, listing the entries"""
    pool = find_pool(rom)
    if pool is None:
        if off:
            raise FillError("this game has no item pool (a patch from before it): nothing can be left out")
        return False
    by = {n.lower(): i for i, n in enumerate(pool.names)}
    mask = 0
    for name in off:
        if name.lower() not in by:
            raise FillError("%r isn't an entry of the item pool: they are %s" % (name, ", ".join(pool.names)))
        mask |= 1 << by[name.lower()]
    if log:
        log("the item pool: %d of %d in%s" % (len(pool.names) - bin(mask).count("1"), len(pool.names),
                                               "; left out: " + ", ".join(n for i, n in enumerate(pool.names)
                                                                          if mask >> i & 1) if mask else ""))
    if mask == pool.out:
        return False
    struct.pack_into(">I", rom, pool.mask_at, mask)
    rom[0x10:0x18] = cic6105(rom)
    return True


def table_holes(rom, table, entries=None):
    """Each piece's hole as a ROM offset, found through the ROM's file table and checked: its file uncompressed, the
    hole inside it, past 0x1000, overlapping no other hole and not the table."""
    entries = entries if entries is not None else dma_entries(rom)
    by_vrom = {}
    for e in entries:
        by_vrom.setdefault(e[0], e)
    holes = []
    for p in table.pieces:
        if p.hole_vrom == 0 and p.hole_offset == 0:
            raise FillError("%s: the table has no place for its hole (the build didn't fix the table up)" % p.name)
        e = by_vrom.get(p.hole_vrom)
        if e is None:
            raise FillError("%s: no file at VROM %#x holds its hole" % (p.name, p.hole_vrom))
        vs, ve, rs, re_ = e
        if re_ != 0:
            raise FillError("%s: the file holding its hole is compressed" % p.name)
        if p.hole_offset + p.size > ve - vs:
            raise FillError("%s: its hole runs past the end of its file" % p.name)
        at = rs + p.hole_offset
        if at < CIC_START or at + p.size > len(rom):
            raise FillError("%s: its hole (%#x) is outside the ROM's files" % (p.name, at))
        holes.append(at)
    spans = sorted([(h, h + p.size, p.name) for h, p in zip(holes, table.pieces)] +
                   [(table.at, table.at + table.size, "the fill table")])
    for (s1, e1, n1), (s2, _e2, n2) in zip(spans, spans[1:]):
        if s2 < e1:
            raise FillError("%s and %s overlap" % (n1, n2))
    return holes


def write_holes(rom, holes):
    """The build's fix-up after linking (tools/foreign.py): each piece's hole, {piece name: (file VROM start, offset
    in it)}, written into the ROM's table, its CRC-32 and the ROM's header checksum recomputed. Every hole is checked
    as the patcher checks it."""
    at, table = find_table(rom)
    if set(holes) != {p.name for p in table.pieces}:
        raise FillError("the holes given aren't the table's pieces")
    for p in table.pieces:
        p.hole_vrom, p.hole_offset = holes[p.name]
    check_offsets(table)
    data = encode_table(table)
    if len(data) != table.size:
        raise FillError("the table changed size")
    data = data[:table.marks_at - at] + bytes(rom[table.marks_at:at + table.size])
    rom[at:at + len(data)] = data
    table = decode_table(rom, at)
    table_holes(rom, table)
    rom[0x10:0x18] = cic6105(rom)
    return table


# ------------------------------------------------------------------------------------------------- the programs (text)

def parse_program(text, where="the program"):
    """A committed program (tools/fills/<name>.fill: derived numbers only) as (Piece, [Source]). Its lines:

        fill 2
        piece NAME size N sha1 H [segments S,S...]
        source NAME GAME file VROM size N sha1 H [codec C]          (C: what the file is in the ROM the mod is
        source NAME GAME range START END size N sha1 H codec C        made from: raw, yaz0 or mio0)
        range SOURCE OFFSET LENGTH SHA1
        copy SOURCE FROM TO LEN
        reloc TO SEG ADD
        put32 TO WORD...
        zero TO LEN
        xform NAME SOURCE FROM LEN TO OUTLEN [PARAM...]
        base SEG PIECE                                              (PIECE by name: the table gives its id)
        root NAME OFFSET KIND [SIZE]                                (a place the game's code names: not in the table;
                                                                     SIZE a data root's, in bytes)

    Numbers in hex (0x...) or decimal; '#' starts a comment. The piece's id and hole are the build's, not the
    program's."""
    piece, sources, ranges, ops, roots, seen_format = None, [], {}, [], [], False
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].split()
        if not line:
            continue
        at = "%s, line %d" % (where, n)
        try:
            kind = line[0]
            if kind == "fill":
                if line[1:] != [str(FORMAT_VERSION)]:
                    raise FillError("%s: format %s, and this reads %d" % (at, " ".join(line[1:]), FORMAT_VERSION))
                seen_format = True
            elif not seen_format:
                raise FillError("%s: a program starts with 'fill %d'" % (at, FORMAT_VERSION))
            elif kind == "piece":
                if piece is not None:
                    raise FillError("%s: one piece a program" % at)
                kv = _pairs(line[2:], at)
                segs = DEFAULT_SEGMENTS
                if "segments" in kv:
                    segs = 0
                    for s in kv.pop("segments").split(","):
                        segs |= 1 << int(s, 0)
                piece = Piece(line[1], int(kv.pop("size"), 0), kv.pop("sha1"), segments=segs)
                _no_more(kv, at)
            elif kind == "source":
                name, game, loc = line[1], line[2], line[3]
                if loc == "file":
                    a, b, rest = int(line[4], 0), 0, line[5:]
                elif loc == "range":
                    a, b, rest = int(line[4], 0), int(line[5], 0), line[6:]
                else:
                    raise FillError("%s: a source is 'file' or 'range'" % at)
                kv = _pairs(rest, at)
                codec = kv.pop("codec")
                if game not in GAMES or codec not in CODECS:
                    raise FillError("%s: unknown game or codec" % at)
                sources.append(Source(name, game, loc, a, b, codec, int(kv.pop("size"), 0), kv.pop("sha1")))
                _no_more(kv, at)
            elif kind == "range":
                ranges.setdefault(line[1], []).append((int(line[2], 0), int(line[3], 0), line[4]))
                if len(line) != 5:
                    raise FillError("%s: range takes SOURCE OFFSET LENGTH SHA1" % at)
            elif kind == "root":
                if len(line) not in (4, 5):
                    raise FillError("%s: root takes NAME OFFSET KIND [SIZE]" % at)
                roots.append((line[1], int(line[2], 0), line[3]) + tuple(int(x, 0) for x in line[4:]))
            elif kind == "base":
                if len(line) != 3:
                    raise FillError("%s: base takes SEG PIECE" % at)
                ops.append((kind, int(line[1], 0), line[2]))
            elif kind in ("copy", "reloc", "put32", "zero", "xform"):
                if kind == "copy":
                    ops.append((kind, line[1]) + tuple(int(x, 0) for x in line[2:]))
                elif kind == "xform":
                    ops.append((kind, line[1], line[2]) + tuple(int(x, 0) for x in line[3:]))
                else:
                    ops.append((kind,) + tuple(int(x, 0) for x in line[1:]))
            else:
                raise FillError("%s: unknown line %r" % (at, kind))
        except (IndexError, KeyError, ValueError):
            raise FillError("%s: can't read %r" % (at, raw.strip()))
    if piece is None:
        raise FillError("%s: no piece line" % where)
    names = {s.name for s in sources}
    for name in ranges:
        if name not in names:
            raise FillError("%s: ranges of an unknown source %s" % (where, name))
    for s in sources:
        s.ranges = sorted(ranges.get(s.name, []))
    piece.ops = ops
    piece.roots = roots
    check_piece(piece, {s.name: s for s in sources})
    return piece, sources


def _pairs(tokens, at):
    if len(tokens) % 2:
        raise FillError("%s: expected KEY VALUE pairs" % at)
    return dict(zip(tokens[0::2], tokens[1::2]))


def _no_more(kv, at):
    if kv:
        raise FillError("%s: unknown %s" % (at, ", ".join(sorted(kv))))


def format_program(piece, sources, header=()):
    """A program's text (what parse_program reads), each header line a comment."""
    lines = ["# " + h for h in header]
    lines.append("fill %d" % FORMAT_VERSION)
    segs = ",".join("%d" % i for i in range(16) if piece.segments >> i & 1)
    lines.append("piece %s size %#x sha1 %s segments %s" % (piece.name, piece.size, piece.sha1, segs))
    for s in sources:
        if s.locator == "file":
            lines.append("source %s %s file %#x size %#x sha1 %s codec %s" % (s.name, s.game, s.a, s.size, s.sha1,
                                                                            s.codec))
        else:
            lines.append("source %s %s range %#x %#x size %#x sha1 %s codec %s" % (s.name, s.game, s.a, s.b, s.size,
                                                                                  s.sha1, s.codec))
        for off, length, h in s.ranges:
            lines.append("range %s %#x %#x %s" % (s.name, off, length, h))
    for op in piece.ops:
        if op[0] == "copy":
            lines.append("copy %s %s" % (op[1], " ".join("%#x" % v for v in op[2:])))
        elif op[0] == "xform":
            lines.append("xform %s %s %s" % (op[1], op[2], " ".join("%#x" % v for v in op[3:])))
        elif op[0] == "reloc":
            lines.append("reloc %#x %d %#x" % op[1:])
        elif op[0] == "base":
            lines.append("base %d %s" % op[1:])
        else:
            lines.append("%s %s" % (op[0], " ".join("%#x" % v for v in op[1:])))
    for root in getattr(piece, "roots", ()):
        lines.append("root %s %#x %s" % root[:3] + "".join(" %#x" % v for v in root[3:]))
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------------------------------------- finding sources

def find_source(source, rom, label="the ROM", cache=None):
    """A source's decompressed bytes from its game's ROM (.z64 order), found and gated (module docstring); raises a
    FillError naming what didn't match."""
    tried = []
    for where, getter in _source_candidates(source, rom, cache):
        try:
            data = getter()
        except FillError as e:
            tried.append("%s: %s" % (where, e))
            continue
        verdict = _gate(source, data)
        if verdict:
            return data, verdict, where
        tried.append("%s: %s" % (where, "differs" if len(data) == source.size else "is %#x bytes, not %#x"
                                 % (len(data), source.size)))
    why = "; ".join(tried[:3]) + ("; and %d more of its size" % (len(tried) - 3) if len(tried) > 3 else "")
    raise FillError("%s isn't in your %s as the mod needs it (%s). The mod is made from %s %s."
                    % (source.name, label, why or "nothing of its size", GAME_NAMES[source.game],
                       NEEDED[source.game]))


def _gate(source, data):
    if len(data) == source.size and sha1_hex(data) == source.sha1:
        return "file"
    if source.ranges and all(off + length <= len(data) and sha1_hex(data[off:off + length]) == h
                             for off, length, h in source.ranges):
        return "ranges"
    return None


def _source_candidates(source, rom, cache):
    cache = cache if cache is not None else {}
    if source.locator == "file":
        if "dma" not in cache:
            try:
                cache["dma"] = dma_entries(rom, 0x7430 if source.game == "oot" else 0x1A500)
            except FillError as e:
                cache["dma"] = e
        entries = cache["dma"]
        if isinstance(entries, FillError):
            raise FillError("%s: your %s ROM's %s" % (source.name, GAME_NAMES[source.game], entries))
        first = [e for e in entries if e[0] == source.a]
        same_size = [e for e in entries if e[0] != source.a and e[1] - e[0] == source.size]
        for e in first[:1] + same_size[:64]:
            yield ("VROM %#x" % e[0]), (lambda e=e: dma_file(rom, e))
    else:
        yield ("ROM %#x" % source.a), (lambda: decode(source.codec, rom, source.a, source.b or None))
        if source.codec == "mio0":
            head = b"MIO0" + struct.pack(">I", source.size)
            i, n = rom.find(head), 0
            while i >= 0 and n < 64:
                if i != source.a:
                    n += 1
                    yield ("ROM %#x" % i), (lambda i=i: mio0(rom, i))
                i = rom.find(head, i + 1)


# ------------------------------------------------------------------------------------------------- the fill

class FillReport:
    """What a fill did: pieces filled now, filled already, left hollow [(name, games)], notes; and whether the ROM
    changed (and, from patch_files, whether a .bps was applied)."""

    def __init__(self):
        self.filled, self.present, self.missing, self.notes = [], [], [], []
        self.changed = self.patched = False


def _piece_states(rom, table, quiet=False, holes=None):
    """Each piece's state: 'hollow' (mark 0, hole zeros), 'filled' (marked, its bytes right); anything else raises
    (or, quiet, is 'damaged')."""
    try:
        holes = holes if holes is not None else table_holes(rom, table)
    except FillError:
        if quiet:
            return ["damaged"] * len(table.pieces)
        raise
    out = []
    pmap = {p.name: p for p in table.pieces}
    for p, mark, at in zip(table.pieces, table.marks, holes):
        hole = memoryview(rom)[at:at + p.size]
        if mark == 0 and not any(hole):
            out.append("hollow")
        elif mark == MARK_BASE + p.id and _hole_sha1(p, hole, pmap) == p.sha1:
            out.append("filled")
        elif quiet:
            out.append("damaged")
        elif mark == 0:
            raise FillError("%s: its hole isn't empty and it isn't marked filled: this ROM isn't as the build made it"
                            % p.name)
        elif mark == MARK_BASE + p.id:
            raise FillError("%s: marked filled, but its bytes aren't right: this ROM is damaged" % p.name)
        else:
            raise FillError("%s: its mark is damaged" % p.name)
    return out


def _hole_sha1(piece, hole, pieces):
    """The SHA-1 of a hole's bytes unbased (what the piece's SHA-1 is of), or None when its bases don't undo"""
    try:
        return sha1_hex(unbased(piece, bytes(hole), pieces))
    except FillError:
        return None


def fill(rom, roms, partial=False, labels=None, log=None):
    """Fills a ROM of the mod's (a bytearray, .z64 order) in place from the player's ROMs, {game: .z64 bytes}. Pieces
    already filled are checked and left; when every piece is, nothing changes. Without partial, every game a hollow
    piece needs must be given. Returns a FillReport."""
    log = log or (lambda text: None)
    labels = labels or {}
    report = FillReport()
    if len(rom) < CIC_END:
        raise FillError("the ROM is too small to be one of the mod's")
    at, table = find_table(rom)
    if bytes(rom[0x10:0x18]) != cic6105(rom):
        raise FillError("the ROM's header checksum is wrong: it isn't as the build or this patcher made it")
    holes = table_holes(rom, table)
    check_offsets(table)
    states = _piece_states(rom, table, holes=holes)
    smap = table.source_map()
    todo = []
    for p, state in zip(table.pieces, states):
        if state == "filled":
            report.present.append(p.name)
            continue
        need = [g for g in p.games(smap) if g not in roms]
        if need:
            report.missing.append((p.name, need))
        else:
            todo.append(p)
    if report.missing and not partial:
        raise MissingRoms(sorted({g for _n, need in report.missing for g in need}, key=list(GAMES).index))
    if not todo:
        return report
    files, caches = {}, {}
    for p in todo:
        for name in sorted({op[1] if op[0] == "copy" else op[2] for op in p.ops if op[0] in ("copy", "xform")}):
            if name in files:
                continue
            s = smap[name]
            label = labels.get(s.game) or "%s ROM" % GAME_NAMES[s.game]
            data, verdict, where = find_source(s, roms[s.game], label, caches.setdefault(s.game, {}))
            files[name] = data
            if verdict == "ranges":
                report.notes.append("%s: not the same file as in %s %s, but every part the mod reads is"
                                    % (name, GAME_NAMES[s.game], NEEDED[s.game]))
            log("  %s: %s, %#x bytes, sha1 %s (%s)" % (name, where, len(data), sha1_hex(data)[:12],
                                                     "its parts match" if verdict == "ranges" else "matches"))
    pmap = {q.name: q for q in table.pieces}
    for p in todo:
        data = build_piece(p, smap, files)
        if sha1_hex(data) != p.sha1:
            raise FillError("%s: what came out of your ROMs isn't what the mod expects (sha1 %s, not %s)"
                            % (p.name, sha1_hex(data)[:12], p.sha1[:12]))
        data = based(p, data, pmap)
        i = table.pieces.index(p)
        rom[holes[i]:holes[i] + p.size] = data
        struct.pack_into(">I", rom, table.marks_at + 4 * i, MARK_BASE + p.id)
        report.filled.append(p.name)
        log("  %s: %#x bytes at %#x, sha1 %s" % (p.name, p.size, holes[i], p.sha1[:12]))
    rom[0x10:0x18] = cic6105(rom)
    report.changed = True
    return report


def table_summary(rom):
    """What a ROM's fill table says, as JSON-able numbers, names and hashes (--info)."""
    at, table = find_table(rom)
    try:
        holes = table_holes(rom, table)
    except FillError:
        holes = [None] * len(table.pieces)
    states = _piece_states(rom, table, quiet=True, holes=None if None in holes else holes)
    smap = table.source_map()
    return {
        "format": table.version, "table": at, "table_size": table.size, "marks": table.marks_at,
        "pieces": [{"id": p.id, "name": p.name, "size": p.size, "sha1": p.sha1, "segments": p.segments,
                    "hole_vrom": p.hole_vrom, "hole_offset": p.hole_offset, "hole_rom": h, "state": st,
                    "games": p.games(smap), "ops": len(p.ops),
                    "bases": [[s, n] for s, n in sorted(piece_bases(p).items())]}
                   for p, h, st in zip(table.pieces, holes, states)],
        "sources": [{"name": s.name, "game": s.game, "locator": s.locator, "a": s.a, "b": s.b, "codec": s.codec,
                     "size": s.size, "sha1": s.sha1, "ranges": len(s.ranges)} for s in table.sources],
    }


# ------------------------------------------------------------------------------------------------- the front doors

def _expand(files):
    """Every file given, a .zip's members among them: [(name, bytes)]."""
    out = []
    for name, data in files.items():
        if bytes(data[:4]) == b"PK\x03\x04":
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    for info in z.infolist():
                        if not info.is_dir() and info.file_size <= 0x8000000:
                            out.append(("%s/%s" % (name, info.filename), z.read(info)))
            except (zipfile.BadZipFile, OSError, RuntimeError):
                pass
        else:
            out.append((name, data))
    return out


def patch_files(files, out_name=OUT_NAME, partial=False, log=print, pool_off=None):
    """The player's path, for the command line's folder and the browser page alike: files {name: bytes}, in any order
    (the .bps, the ROMs, a .zip of them); `pool_off`, the item pool's entries to leave out (names; None: the mask as it
    is). Returns (output name, the game's bytes, report). Raises FillError."""
    patches, roms = [], []
    for name, data in _expand(files):
        if bytes(data[:4]) == b"BPS1":
            patches.append((name, data))
        elif rom_order(data):
            roms.append(identify(data, name))
    for info in roms:
        log(info.describe())
    mm_base = [r for r in roms if r.game == "mm" and not r.mod]
    mod_roms = [r for r in roms if r.mod]
    if len(patches) > 1:
        raise FillError("several .bps files (%s): keep only the one that came with this patcher"
                        % ", ".join(n for n, _d in patches))
    if patches:
        pname, patch = patches[0]
        _ssize, _tsize, scrc, _tcrc = bps_info(patch)
        base = [r for r in mm_base if zlib.crc32(r.data) == scrc]
        if not base:
            needs = ("Majora's Mask %s, the original dump (sha1 %s)" % (NEEDED["mm"], _known_sha1("mm"))
                     if scrc == MM_RETAIL_CRC32 else "the ROM it was made from (CRC-32 %08X)" % scrc)
            if mm_base:
                raise FillError("%s, %s, isn't the ROM the patch is made from: it needs %s" % (
                    mm_base[0].name, mm_base[0].label(), needs))
            raise FillError("no Majora's Mask ROM: put %s beside the patch" % needs)
        log("applying %s to %s" % (pname, base[0].name))
        rom = bps_apply(base[0].data, patch)
    elif mod_roms:
        log("filling %s" % mod_roms[0].name)
        rom = bytearray(mod_roms[0].data)
    else:
        raise FillError("no .bps patch: put the patch (mm-mod.bps) beside your ROMs")
    sources, labels = {}, {}
    for game in ("oot", "sm64", "mm"):
        cands = [r for r in roms if r.game == game and not r.mod]
        cands.sort(key=lambda r: not r.exact)
        if cands:
            sources[game] = cands[0].data
            labels[game] = "%s ROM (%s)" % (GAME_NAMES[game], cands[0].version)
    try:
        report = fill(rom, sources, partial=partial, labels=labels, log=log)
    except MissingRoms as e:
        raise FillError("%s: add %s too, beside the patch (the .bps alone, in any BPS patcher, makes the game "
                        "without its Ocarina of Time and Mario 64 parts)" % (e, "them" if len(e.games) > 1 else "it"))
    report.patched = bool(patches)
    for note in report.notes:
        log("note: " + note)
    if pool_off is not None and set_pool(rom, pool_off, log):
        report.changed = True
    if not report.changed and not report.patched:
        log("%s is already filled: it's left as it is" % mod_roms[0].name)
    return out_name, bytes(rom), report


def _known_sha1(game):
    for sha, (g, _v) in KNOWN_ROMS.items():
        if g == game:
            return sha
    return "?"


def _read_folder(folder):
    files = {}
    for entry in sorted(os.listdir(folder)):
        path = os.path.join(folder, entry)
        if not os.path.isfile(path):
            continue
        size = os.path.getsize(path)
        if size < 16 or size > 0x8000000:
            continue
        with open(path, "rb") as f:
            head = f.read(4)
        if head in (b"BPS1", b"PK\x03\x04") or rom_order(head):
            with open(path, "rb") as f:
                files[entry] = f.read()
    return files


def _write(path, data, log):
    tmp = path + ".part"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    log("wrote %s (%d MiB, sha1 %s)" % (os.path.basename(path), len(data) // 0x100000, sha1_hex(data)[:12]))


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="mm-mod-patcher.py",
        description="Makes the mod from your own Majora's Mask (US 1.0), Ocarina of Time (US 1.0) and "
                    "Super Mario 64 (US) ROMs and the mod's .bps patch.")
    ap.add_argument("folder", nargs="?", help="a folder holding the .bps and the three ROMs (default: here)")
    ap.add_argument("--mm", help="your Majora's Mask (US 1.0) ROM")
    ap.add_argument("--bps", help="the mod's .bps patch")
    ap.add_argument("--oot", help="your Ocarina of Time (US 1.0) ROM")
    ap.add_argument("--sm64", help="your Super Mario 64 (US) ROM")
    ap.add_argument("--rom", help="a ROM of the mod's, already patched (with --fill-only or --info)")
    ap.add_argument("--fill-only", action="store_true", help="fill --rom (no .bps)")
    ap.add_argument("--partial", action="store_true", help="fill what the ROMs given allow (the build's)")
    ap.add_argument("--out", help="where to write the game (default: %s beside the inputs)" % OUT_NAME)
    ap.add_argument("--info", action="store_true", help="what --rom's fill table says")
    ap.add_argument("--json", action="store_true", help="--info as JSON")
    ap.add_argument("--identify", nargs="+", metavar="FILE", help="what each file is")
    ap.add_argument("--pool-off", metavar="NAMES", help="the item pool's entries left out of the game, a comma between "
                    "(--pool lists them); without it the ROM's choice is kept")
    ap.add_argument("--pool", action="store_true", help="list the item pool's entries (of --rom, or of the game the "
                    "folder or --mm/--bps make, in memory), and which are out")
    a = ap.parse_args(argv)
    log = print
    pool_off = pool_off_names(a.pool_off) if a.pool_off is not None else None
    try:
        if a.identify:
            for path in a.identify:
                log(identify(path).describe())
            return 0
        if a.info:
            if not a.rom:
                raise FillError("--info needs --rom")
            info = identify(a.rom)
            if info.data is None:
                raise FillError(info.describe())
            summary = table_summary(info.data)
            if a.json:
                log(json.dumps(summary, indent=1))
            else:
                log("%s: fill table format %d at %#x, %d pieces, %d sources" % (
                    info.name, summary["format"], summary["table"], len(summary["pieces"]), len(summary["sources"])))
                for p in summary["pieces"]:
                    log("  %3d %-32s %#9x bytes  %-8s %s  sha1 %s" % (
                        p["id"], p["name"], p["size"], p["state"], "+".join(p["games"]), p["sha1"][:12]))
            return 0
        if a.pool:
            if a.rom:
                info = identify(a.rom)
                if info.data is None:
                    raise FillError(info.describe())
                data = info.data
            else:
                files = (_read_folder(a.folder or ".") if not a.mm else
                         {os.path.basename(p): open(p, "rb").read() for p in (a.mm, a.bps, a.oot, a.sm64) if p})
                _name, data, _report = patch_files(files, partial=True, log=lambda t: None)
            pool = find_pool(bytearray(data))
            if pool is None:
                log("no item pool in this game (a patch from before it)")
                return 0
            log("the item pool (%d entries; --pool-off \"Name,Name\" leaves some out):" % len(pool.names))
            for i, name in enumerate(pool.names):
                log("  %-4s %s" % ("out" if pool.out >> i & 1 else "in", name))
            return 0
        if a.rom or a.mm or a.bps:
            files = {}
            for path in (a.rom, a.mm, a.bps, a.oot, a.sm64):
                if path:
                    with open(path, "rb") as f:
                        files[os.path.basename(path) if os.path.basename(path) not in files else path] = f.read()
            if a.rom and not a.fill_only and pool_off is None:
                raise FillError("--rom fills a ROM of the mod's: give --fill-only (or --info, --pool, --pool-off)")
            if a.fill_only and (a.mm or a.bps):
                raise FillError("--fill-only fills --rom: no --mm or --bps")
            base = os.path.dirname(os.path.abspath(a.rom or a.mm or a.bps))
            out = a.out or os.path.join(base, OUT_NAME)
            if a.rom and os.path.abspath(out) == os.path.abspath(a.rom) and not a.out:
                out = os.path.splitext(a.rom)[0] + "-filled.z64"
            _name, data, report = patch_files(files, partial=a.partial, log=log, pool_off=pool_off)
        else:
            folder = a.folder or "."
            files = _read_folder(folder)
            here = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else folder
            if not files and not a.folder and os.path.isdir(here):
                folder, files = here, _read_folder(here)
            if not files:
                raise FillError("nothing to patch in %s: put the .bps and your three ROMs there"
                                % os.path.abspath(folder))
            out = a.out or os.path.join(folder, OUT_NAME)
            _name, data, report = patch_files(files, partial=a.partial, log=log, pool_off=pool_off)
        if report.missing:
            log("left hollow (no ROM given for them): %s" % ", ".join(n for n, _g in report.missing))
        if not report.changed and not report.patched:
            return 0
        _write(out, data, log)
        log("done: %d pieces filled, %d were already" % (len(report.filled), len(report.present)))
        return 0
    except (FillError, OSError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
