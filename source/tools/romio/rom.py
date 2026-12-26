"""
An N64 ROM, read: its byte order put right, what it is (identify), its file table (dmadata) and its files decompressed.

Numbers only: what a caller gets is a file's bytes in memory, to read numbers from; nothing here prints or writes a
byte.
"""

import hashlib
import os
import struct
import sys
from collections import namedtuple
from pathlib import Path

# The codecs are the patcher's (tools/fillkit.py, beside this package): the mod's one Yaz0 and MIO0 decoder
_TOOLS = str(Path(__file__).resolve().parent.parent)
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
import fillkit  # noqa: E402

# The ROMs the mod knows, by the sha1 of their .z64 form (the user's own copies, never in the repository)
KNOWN = {
    "d6133ace5afaa0882cf214cf88daba39e266c078": ("mm", "Majora's Mask (US)"),
    "ad69c91157f6705e8ab06c79fe08aad47bb57ba7": ("oot", "Ocarina of Time (US 1.0)"),
    "9bef1128717f958171a4afac3ed78ee2bb4e86ce": ("sm64", "Super Mario 64 (US)"),
}
# What a header's game code (0x3B: media, two letters, region) names, for a ROM that isn't one of KNOWN
GAMES = {"ZS": ("mm", "Majora's Mask"), "ZL": ("oot", "Ocarina of Time"), "SM": ("sm64", "Super Mario 64")}
REGIONS = {"E": "US", "J": "Japan", "P": "Europe", "D": "Germany", "F": "France", "U": "Australia"}
# Where the ROM a game needs is, for a reader run by hand or by a test: the one given, else the environment's
# (MOD_OOT_ROM, MOD_SM64_ROM: CI's downloads, a session's copies), else a ROM of that game in rom/ (git-ignored)
ENV = {"oot": "MOD_OOT_ROM", "sm64": "MOD_SM64_ROM", "mm": "MOD_MM_ROM"}
MOD = Path(__file__).resolve().parent.parent.parent

Z64, N64, V64 = b"\x80\x37\x12\x40", b"\x40\x12\x37\x80", b"\x37\x80\x40\x12"
DmaEntry = namedtuple("DmaEntry", "vrom_start vrom_end rom_start rom_end")
# The file table's first entry (makerom, 0 to 0x1060, raw): how the table is found when no place is given
DMADATA_FIRST = struct.pack(">IIII", 0, 0x1060, 0, 0)


class RomError(ValueError):
    pass


def u8(d, o):
    return d[o]


def u16(d, o):
    return struct.unpack_from(">H", d, o)[0]


def s16(d, o):
    return struct.unpack_from(">h", d, o)[0]


def u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


def sha1(data):
    return hashlib.sha1(data).hexdigest()


def order(data):
    """'z64' (big-endian), 'n64' (little-endian words) or 'v64' (byte-swapped halves), or None"""
    head = bytes(data[:4])
    return {Z64: "z64", N64: "n64", V64: "v64"}.get(head)


def to_z64(data):
    """The ROM in .z64 byte order (what every sha1 here is of)"""
    kind = order(data)
    if kind is None:
        raise RomError("not an N64 ROM (its first word is none of the three byte orders')")
    if kind == "z64":
        return bytes(data)
    a = bytearray(data)
    if kind == "v64":
        a[0::2], a[1::2] = data[1::2], data[0::2]
    else:
        a[0::4], a[1::4], a[2::4], a[3::4] = data[3::4], data[2::4], data[1::4], data[0::4]
    return bytes(a)


def header(rom):
    """(title, game code, revision) of a .z64 ROM's header"""
    title = rom[0x20:0x34].decode("ascii", "replace").strip("\0 ")
    code = rom[0x3B:0x3F].decode("ascii", "replace")
    return title, code, rom[0x3F]


def identify(data):
    """What a ROM is: {game, name, sha1, known, message}. A ROM the mod doesn't know is named from its header (its
    game, region and revision), and the message says what the mod needs instead"""
    rom = to_z64(data)
    digest = sha1(rom)
    if digest in KNOWN:
        game, name = KNOWN[digest]
        return dict(game=game, name=name, sha1=digest, known=True, message=name)
    title, code, revision = header(rom)
    game, gname = GAMES.get(code[1:3], (None, "an N64 ROM (%s)" % (title or "no title")))
    region = REGIONS.get(code[3:4], "region %r" % code[3:4])
    name = "%s, %s, revision %d" % (gname, region, revision) if game else gname
    need = next((n for g, n in KNOWN.values() if g == game), None)
    message = "%s: the mod needs %s" % (name, need) if need else "%s: not a ROM the mod uses" % name
    return dict(game=game, name=name, sha1=digest, known=False, message=message)


def rom_path(game, given=None):
    """The ROM a reader reads for `game`: `given`, else the environment's (ENV), else a file in rom/ whose header names
    that game; None if there's none"""
    for p in (given, os.environ.get(ENV.get(game, ""), "")):
        if p:
            return Path(p)
    folder = MOD / "rom"
    for p in sorted(folder.glob("*")) if folder.is_dir() else ():
        if p.suffix.lower() not in (".z64", ".n64", ".v64") or not p.is_file():
            continue
        with open(p, "rb") as f:
            head = f.read(0x40)
        try:
            code = header(to_z64(head))[1]
        except RomError:
            continue
        if GAMES.get(code[1:3], (None,))[0] == game:
            return p
    return None


def find_dmadata(rom, hint=None):
    """The file table's place: `hint` if the table starts there, else the first place its first entry is found"""
    if hint is not None and rom[hint:hint + 16] == DMADATA_FIRST:
        return hint
    at = rom.find(DMADATA_FIRST)
    while at >= 0 and at % 16:
        at = rom.find(DMADATA_FIRST, at + 1)
    if at < 0:
        raise RomError("no file table (dmadata) in this ROM")
    return at


def dma_entries(rom, at):
    """Every entry of the file table at `at`, to the all-zero one that ends it"""
    out = []
    i = at
    while i + 16 <= len(rom):
        e = DmaEntry(*struct.unpack_from(">IIII", rom, i))
        if e.vrom_start == 0 and e.vrom_end == 0 and out:
            break
        out.append(e)
        i += 16
    return out


class Rom:
    """A ROM read into memory, in .z64 order: its identity, file table, and files decompressed on demand"""

    def __init__(self, source, dmadata=None):
        if isinstance(source, (bytes, bytearray)):
            raw, self.path = bytes(source), None
        else:
            self.path = Path(source)
            raw = self.path.read_bytes()
        self.order = order(raw)
        self.data = to_z64(raw)
        self.identity = identify(self.data)
        self.sha1 = self.identity["sha1"]
        self._dmadata_hint = dmadata
        self._entries = None
        self._files = {}

    # The file table is read on first use: a ROM without one (Mario 64's) is still a Rom
    @property
    def dmadata(self):
        if self._entries is None:
            self._at = find_dmadata(self.data, self._dmadata_hint)
            self._entries = dma_entries(self.data, self._at)
        return self._at

    @property
    def entries(self):
        self.dmadata
        return self._entries

    def codec(self, index):
        """How file `index` is stored: 'yaz0', 'raw', or 'absent' (a deleted file's entry)"""
        e = self.entries[index]
        if e.rom_start == 0xFFFFFFFF or e.vrom_end <= e.vrom_start:
            return "absent"
        return "yaz0" if e.rom_end else "raw"

    def size(self, index):
        e = self.entries[index]
        return e.vrom_end - e.vrom_start

    def file(self, index):
        """File `index` decompressed (its size checked against its entry's)"""
        if index not in self._files:
            e, kind = self.entries[index], self.codec(index)
            if kind == "absent":
                raise RomError("file %d has no data in this ROM" % index)
            if kind == "raw":
                data = self.data[e.rom_start:e.rom_start + (e.vrom_end - e.vrom_start)]
            else:
                try:
                    data = fillkit.yaz0(self.data[e.rom_start:e.rom_end])
                except fillkit.FillError as err:
                    raise RomError("file %d: %s" % (index, err)) from None
            if len(data) != e.vrom_end - e.vrom_start:
                raise RomError("file %d decompresses to 0x%X bytes, its entry says 0x%X" %
                               (index, len(data), e.vrom_end - e.vrom_start))
            self._files[index] = data
        return self._files[index]

    def file_sha1(self, index):
        return sha1(self.file(index))

    def index(self, vrom_start, vrom_end=None):
        """The file whose entry starts at `vrom_start` (and ends at `vrom_end`), or None"""
        for i, e in enumerate(self.entries):
            if e.vrom_start == vrom_start and (vrom_end is None or e.vrom_end == vrom_end):
                return i
        return None

    def find(self, size, digest=None):
        """The files of this decompressed size (and sha1, when given)"""
        out = [i for i in range(len(self.entries)) if self.codec(i) != "absent" and self.size(i) == size]
        if digest is not None:
            out = [i for i in out if self.file_sha1(i) == digest]
        return out

    def range(self, start, end):
        """Bytes [start, end) of the ROM itself (a ROM without a file table's segments)"""
        if not 0 <= start <= end <= len(self.data):
            raise RomError("ROM range 0x%X-0x%X outside the ROM" % (start, end))
        return self.data[start:end]
