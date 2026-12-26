"""
The runtime's ROM, read and written: its table (src/static/mod_maker_static.c, found by its magic), its file table
(dmadata), the pool's row in it and the rows kept for a project's files, the pool and the files put past the ROM's last
file, the header's checksum made again (CIC-6105, as the boot code computes it); BPS patches made, applied and composed
(one patch from the plain ROM: runtime.bps's actions with a project's changes); and the plain ROM recognised in any
byte order (as the kit's patcher does it, tools/fillkit.py's to_z64 and identify).
"""

import array
import hashlib
import re
import struct
import zlib

from .base import MakerError, need
from .files import FILES_GAP

TABLE_MAGIC = b"MKRUNTIM"
POOL_ALIGN = 0x10
ROM_MAX = 0x4000000  # 64 MB: what the cartridge space and the flash carts take
ROM_STEP = 0x100000  # A ROM that grows grows to a whole megabyte
PLAIN_SHA1 = "d6133ace5afaa0882cf214cf88daba39e266c078"  # Majora's Mask, US 1.0, as dumped (.z64 order)
PLAIN_DECOMPRESSED_MD5 = "f46493eaa0628827dbd6ad3ecd8d65d6"  # the same with its files decompressed


def find_table(rom):
    """The runtime's table: {"at", "format", "runtime", "pool_vrom"}"""
    at = rom.find(TABLE_MAGIC)
    need(at >= 0 and rom.find(TABLE_MAGIC, at + 1) < 0,
         "this isn't the Zelda maker runtime's ROM (its table, MKRUNTIM, isn't in it once): build it with "
         "maker/build-runtime.sh, and give makerkit that ROM, never a project's")
    fmt, runtime, pool_vrom = struct.unpack_from(">III", rom, at + 8)
    return {"at": at, "format": fmt, "runtime": runtime, "pool_vrom": pool_vrom}


def find_dmadata(rom):
    """The ROM's file table (dmadata): its first row makerom {0, 0x1060, 0, 0}, its third the table itself"""
    pattern = struct.pack(">IIII", 0, 0x1060, 0, 0)
    i = rom.find(pattern)
    while i >= 0:
        if i % 16 == 0:
            vs, _ve, rs, _re = struct.unpack_from(">IIII", rom, i + 32)
            if vs == i or rs == i:
                return i
        i = rom.find(pattern, i + 1)
    raise MakerError("the ROM's file table (dmadata) isn't there")


def dma_rows(rom):
    """[(row offset, vromStart, vromEnd, romStart, romEnd)] of the file table, up to its end (a row of zeros)"""
    at = find_dmadata(rom)
    rows = []
    o = at
    while o + 16 <= len(rom):
        vs, ve, rs, re_ = struct.unpack_from(">IIII", rom, o)
        if o != at and vs == 0 and ve == 0:
            break
        rows.append((o, vs, ve, rs, re_))
        o += 16
    return rows


def pool_row(rom, pool_vrom):
    """The pool's row of the file table: (row offset, the physical end of every other file)"""
    rows = dma_rows(rom)
    need(not any(r[1] >= pool_vrom + FILES_GAP for r in rows),
         "this ROM has a project in it already: give makerkit the runtime's own ROM (maker/out/runtime.z64)")
    mine = [r for r in rows if r[1] == pool_vrom]
    need(len(mine) == 1, f"the pool's file (VROM 0x{pool_vrom:X}) isn't a row of the ROM's file table once")
    row = mine[0]
    need(row[1] == max(r[1] for r in rows),
         "the pool's file isn't the last of the ROM layout: this runtime was built wrong (maker/runtime/parts/core.py)")
    end = 0
    for o, vs, ve, rs, re_ in rows:
        if o == row[0] or rs == 0xFFFFFFFF:
            continue
        end = max(end, (re_ if re_ else rs + (ve - vs)))
    return row[0], end


def file_rows(rom):
    """Where a project's files' rows go: (the offset of the file table's end, how many rows fit from there with the
    end after them). The rows past the end, to the table's own end (its own row's, the third), are the runtime's for
    them (mod_maker.h's MOD_MAKER_FILE_ROWS), zeros while they're empty"""
    at = find_dmadata(rom)
    end = at + len(dma_rows(rom)) * 16
    vs, ve = struct.unpack_from(">II", rom, at + 32)
    room = (at + (ve - vs) - end) // 16 - 1
    free = 0
    while free < room and rom[end + 16 * (free + 1):end + 16 * (free + 2)] == bytes(16):
        free += 1
    return end, free


def place(rom, pool, files=()):
    """A copy of the runtime's ROM with a project in: `pool` (bytes, its size a multiple of 16) as the pool's file,
    uncompressed, and each of `files` ([(vromStart, vromEnd, its bytes, compressed)], FileTable.packed()) a file with a
    row of the file table of its own, written from the table's end on (the end after them). All of it past every other
    file, where the ROM has room, else past its end (the ROM grows a megabyte at a time, up to 64 MB), each 16-byte
    aligned. (the new ROM, {"pool_at": the pool's offset, "files": [(vromStart, vromEnd, romStart, romEnd)], "ranges":
    the ranges [(start, end)] that changed, "end": where the project ends})"""
    table = find_table(rom)
    row, end = pool_row(rom, table["pool_vrom"])
    rows_at, free = file_rows(rom)
    need(len(pool) % POOL_ALIGN == 0, "internal: the pool's size isn't a multiple of 16")
    need(len(files) <= free, f"the project has {len(files)} scene and room files, and the runtime's ROM has rows for "
                             f"{free}: build the runtime again (maker/build-runtime.sh)")
    start = (end + POOL_ALIGN - 1) // POOL_ALIGN * POOL_ALIGN
    at = start + len(pool)
    placed = []
    for vs, ve, data, small in files:
        at = (at + POOL_ALIGN - 1) // POOL_ALIGN * POOL_ALIGN
        placed.append((vs, ve, at, at + len(data) if small else 0, data))
        at += len(data)
    stop = (at + POOL_ALIGN - 1) // POOL_ALIGN * POOL_ALIGN
    size = len(rom)
    if stop > size:
        size = (stop + ROM_STEP - 1) // ROM_STEP * ROM_STEP
    need(size <= ROM_MAX, f"the project is {(stop - start) // 1024} KB: past the 64 MB a ROM can be")
    out = bytearray(rom)
    out += bytes(size - len(rom))
    out[start:stop] = bytes(stop - start)
    out[start:start + len(pool)] = pool
    for vs, ve, rs, re_, data in placed:
        out[rs:rs + len(data)] = data
    vs = table["pool_vrom"]
    out[row:row + 16] = struct.pack(">IIII", vs, vs + len(pool), start, 0)
    out[rows_at:rows_at + 16 * len(placed)] = b"".join(struct.pack(">IIII", *p[:4]) for p in placed)
    out[0x10:0x18] = cic6105(out)
    ranges = [(0x10, 0x18), (row, row + 16), (rows_at, rows_at + 16 * len(placed)), (start, stop)]
    if size > len(rom):
        ranges.append((len(rom), size))
    return bytes(out), {"pool_at": start, "files": [p[:4] for p in placed], "ranges": ranges, "end": stop}


def cic6105(rom):
    """The header's two checksum words for CIC-6105 (over 0x1000-0x101000), as the boot code computes them"""
    m = 0xFFFFFFFF
    t1 = t2 = t3 = t4 = t5 = t6 = 0xDF26F436
    words = struct.unpack_from(">%dI" % (0x100000 // 4), rom, 0x1000)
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


def _bps_number(n):
    out = bytearray()
    while True:
        x = n & 0x7F
        n >>= 7
        if n == 0:
            out.append(0x80 | x)
            return bytes(out)
        out.append(x)
        n -= 1


def bps_create(source, target, ranges):
    """A BPS patch from `source` to `target` (which may be longer), where only `ranges` [(start, end)] and the bytes
    past the source's end can differ: the rest read from the source, each differing run written out (equal runs under
    16 bytes kept in it)"""
    out = bytearray(b"BPS1") + _bps_number(len(source)) + _bps_number(len(target)) + _bps_number(0)
    runs = []
    cut = [(max(0, a), min(len(target), b)) for a, b in sorted(ranges)]
    for start, end in cut:
        i = start
        while i < end:
            if i < len(source) and source[i] == target[i]:
                i += 1
                continue
            j = i
            same = 0
            while j < end and same < 16:
                same = same + 1 if (j < len(source) and source[j] == target[j]) else 0
                j += 1
            runs.append((i, j - same))
            i = j
    # (merged: a run that starts inside the one before, as overlapping ranges make)
    merged = []
    for a, b in runs:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(b, merged[-1][1]))
        else:
            merged.append((a, b))
    at = 0
    for start, end in merged:
        if start > at:
            out += _bps_number(((start - at - 1) << 2) | 0)  # SourceRead
        out += _bps_number(((end - start - 1) << 2) | 1) + target[start:end]  # TargetRead
        at = end
    if at < len(target):
        need(len(source) >= len(target), "internal: the patch's target is longer than its ranges cover")
        out += _bps_number(((len(target) - at - 1) << 2) | 0)
    out += struct.pack("<II", zlib.crc32(source), zlib.crc32(target))
    out += struct.pack("<I", zlib.crc32(out))
    return bytes(out)


def _bps_read_number(patch, at):
    data, shift = 0, 1
    while True:
        x = patch[at]
        at += 1
        data += (x & 0x7F) * shift
        if x & 0x80:
            return data, at
        shift <<= 7
        data += shift


def _bps_head(patch):
    """A BPS patch's header: (source size, target size, where its actions start, where they end, source CRC)"""
    need(bytes(patch[:4]) == b"BPS1", "not a BPS patch")
    src_size, at = _bps_read_number(patch, 4)
    dst_size, at = _bps_read_number(patch, at)
    meta, at = _bps_read_number(patch, at)
    end = len(patch) - 12
    return src_size, dst_size, at + meta, end, struct.unpack_from("<I", patch, end)[0]


def bps_apply(source, patch):
    """`patch` (BPS) applied to `source`: the target (the patch checked against both CRCs)"""
    src_size, dst_size, at, end, src_crc = _bps_head(patch)
    need(src_size == len(source), "the patch is for a ROM of another size")
    need(zlib.crc32(source) == src_crc, "the patch is for another ROM")
    p = bytes(patch)
    out = bytearray()
    src_rel = dst_rel = 0
    while at < end:
        x = p[at]
        if x & 0x80:
            data = x & 0x7F
            at += 1
        else:
            data, at = _bps_read_number(p, at)
        kind = data & 3
        length = (data >> 2) + 1
        if kind == 0:
            n = len(out)
            out += source[n:n + length]
        elif kind == 1:
            out += p[at:at + length]
            at += length
        else:
            x = p[at]
            if x & 0x80:
                d = x & 0x7F
                at += 1
            else:
                d, at = _bps_read_number(p, at)
            if kind == 2:
                src_rel += -(d >> 1) if d & 1 else d >> 1
                out += source[src_rel:src_rel + length]
                src_rel += length
            else:
                dst_rel += -(d >> 1) if d & 1 else d >> 1
                n = len(out)
                if dst_rel + length <= n:
                    out += out[dst_rel:dst_rel + length]
                else:
                    # (a copy of what it's writing: its last n - dst_rel bytes over and over)
                    run = out[dst_rel:n]
                    out += (run * (length // len(run) + 1))[:length]
                dst_rel += length
    need(len(out) == dst_size and zlib.crc32(out) == struct.unpack_from("<I", patch, len(patch) - 8)[0],
         "the patch doesn't make the ROM it was made for")
    return bytes(out)


class _BpsWriter:
    def __init__(self, src_size, dst_size):
        self.out = bytearray(b"BPS1") + _bps_number(src_size) + _bps_number(dst_size) + _bps_number(0)
        self.at = self.src_rel = self.dst_rel = 0

    def _act(self, kind, length):
        self.out += _bps_number(((length - 1) << 2) | kind)
        self.at += length

    def _rel(self, now, to):
        d = to - now
        self.out += _bps_number((abs(d) << 1) | (d < 0))

    def source_read(self, length):
        self._act(0, length)

    def target_read(self, data):
        if data:
            self._act(1, len(data))
            self.out += data

    def source_copy(self, length, where):
        self._act(2, length)
        self._rel(self.src_rel, where)
        self.src_rel = where + length

    def target_copy(self, length, where):
        self._act(3, length)
        self._rel(self.dst_rel, where)
        self.dst_rel = where + length

    def bytes_of(self, data, at):
        """`data`, the target's bytes from `at`: written, a run of one byte (32 or more) as its first byte copied on"""
        i = 0
        for m in re.finditer(rb"(.)\1{31,}", data, re.S):
            self.target_read(data[i:m.start() + 1])
            self.target_copy(m.end() - m.start() - 1, at + m.start())
            i = m.end()
        self.target_read(data[i:])

    def finish(self, src_crc, target):
        need(self.at == len(target), "internal: the composed patch's size")
        self.out += struct.pack("<II", src_crc, zlib.crc32(target))
        self.out += struct.pack("<I", zlib.crc32(self.out))
        return bytes(self.out)


def bps_compose(base_patch, base_target, target, ranges):
    """One BPS patch from `base_patch`'s source straight to `target`: `target` is `base_target` (what base_patch makes)
    changed only in `ranges` [(start, end)] and past base_target's end. base_patch's actions are kept as they are,
    their bytes copied, outside the ranges (a copy from the target that reads a changed range written out instead),
    and the ranges' bytes written in: nothing is compared byte by byte, so it takes a read of base_patch and the
    changed bytes"""
    src_size, dst_size, at, end, src_crc = _bps_head(base_patch)
    need(dst_size == len(base_target), "internal: the runtime's patch doesn't make the runtime's ROM")
    changed = []
    for a, b in sorted((max(0, a), min(len(target), b)) for a, b in list(ranges) + [(dst_size, len(target))]):
        if a >= b:
            continue
        if changed and a <= changed[-1][1]:
            changed[-1] = (changed[-1][0], max(b, changed[-1][1]))
        else:
            changed.append((a, b))
    changed.append((len(target) + 1, len(target) + 1))  # (none past the end)
    p = bytes(base_patch)
    w = _BpsWriter(src_size, len(target))
    o = src_rel = dst_rel = 0
    ci = 0
    run = -1  # where a stretch of base_patch's actions, copied as they are, starts (-1: none)
    while at < end:
        a0 = at
        x = p[at]
        if x & 0x80:
            data = x & 0x7F
            at += 1
        else:
            data, at = _bps_read_number(p, at)
        kind = data & 3
        length = (data >> 2) + 1
        e = o + length
        where = 0
        if kind == 1:
            where = at
            at += length
        elif kind >= 2:
            x = p[at]
            if x & 0x80:
                d = x & 0x7F
                at += 1
            else:
                d, at = _bps_read_number(p, at)
            where = (src_rel if kind == 2 else dst_rel) + (-(d >> 1) if d & 1 else d >> 1)
        while changed[ci][1] <= o:
            ci += 1
        plain = changed[ci][0] >= e
        if plain and kind == 3:
            for ca, cb in changed:
                if where < cb and ca < where + length:
                    plain = False
                    break
        if plain and run < 0 and w.at == o and w.src_rel == src_rel and w.dst_rel == dst_rel:
            run = a0
        if not plain or run < 0:
            if run >= 0:
                w.out += p[run:a0]
                w.at, w.src_rel, w.dst_rel = o, src_rel, dst_rel
                run = -1
            pos = max(o, w.at)
            while pos < e:
                ca, cb = changed[ci]
                if ca <= pos:
                    w.bytes_of(target[pos:cb], pos)
                    pos = cb
                    while changed[ci][1] <= pos:
                        ci += 1
                    continue
                stop = min(e, ca)
                skip = pos - o
                if kind == 0:
                    w.source_read(stop - pos)
                elif kind == 1:
                    w.target_read(p[where + skip:where + stop - o])
                elif kind == 2:
                    w.source_copy(stop - pos, where + skip)
                elif any(where + skip < b and a < where + stop - o for a, b in changed):
                    w.target_read(base_target[pos:stop])
                else:
                    w.target_copy(stop - pos, where + skip)
                pos = stop
        if kind == 2:
            src_rel = where + length
        elif kind == 3:
            dst_rel = where + length
        o = e
    if run >= 0:
        w.out += p[run:end]
        w.at, w.src_rel, w.dst_rel = o, src_rel, dst_rel
    if w.at < len(target):
        w.bytes_of(target[w.at:], w.at)
    return w.finish(src_crc, target)


def to_z64(data):
    """A ROM in .z64 (big-endian) byte order, from .z64, .v64 (byte-swapped) or .n64 (word-swapped); None when it isn't
    an N64 ROM (tools/fillkit.py's to_z64)"""
    order = {b"\x80\x37\x12\x40": "z64", b"\x37\x80\x40\x12": "v64", b"\x40\x12\x37\x80": "n64"}.get(bytes(data[:4]))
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


def plain_rom(data):
    """The player's own ROM, checked to be Majora's Mask US 1.0 as dumped (its SHA-1, in .z64 order, as the kit's
    patcher knows it): the ROM in .z64 order, or a MakerError that says what it is instead"""
    rom = to_z64(data)
    need(rom is not None and len(rom) >= 0x1000, "this isn't an N64 ROM (a .z64, .v64 or .n64 file)")
    if hashlib.sha1(rom).hexdigest() == PLAIN_SHA1:
        return rom
    if hashlib.md5(rom).hexdigest() == PLAIN_DECOMPRESSED_MD5:
        raise MakerError("this is Majora's Mask US 1.0 with its files decompressed: the patch needs the original "
                         "(compressed) dump")
    if find_table_or_none(rom) is not None:
        raise MakerError("this is a ROM of the Zelda maker's already: give the plain game, Majora's Mask US 1.0")
    title = bytes(rom[0x20:0x34]).decode("ascii", "replace").strip()
    if bytes(rom[0x3C:0x3E]) == b"ZS":
        raise MakerError(f"this is Majora's Mask ({title}), but not the US 1.0 dump the maker needs (another version, "
                         "a hack or a bad dump?)")
    raise MakerError(f"this isn't Majora's Mask US 1.0 (its header says {title!r})")


def find_table_or_none(rom):
    try:
        return find_table(rom)
    except MakerError:
        return None
