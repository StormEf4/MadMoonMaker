"""
Majora's Mask's own files, read from the maker's own ROM of it as it was dumped (US 1.0, the one the patches are made
from): what the game's own floors and walls come from (oot_textures.py). oot.py's shape, for this game.

  files(S)          {a row of the ROM's file table: that file's bytes}'s reader (S.plain: the ROM, in any byte order)
  vrom(rom, row)    where a row of its file table is, in its own numbering
"""

import struct

from . import rom as romkit
from . import yaz0
from .base import need

DMADATA, FILES = 0x1A500, 1552  # Its file table (US 1.0's), and its rows
FILES_KEPT = 24  # Files kept read, the last used
_CACHE = {"rom": None, "z64": None, "files": {}}


def z64(rom):
    """The ROM in .z64 order, kept while it's the same one"""
    if _CACHE["rom"] is not rom:
        data = rom if isinstance(rom, (bytes, bytearray)) else bytes(rom)
        _CACHE.update(rom=rom, z64=data if data[:4] == b"\x80\x37\x12\x40" else romkit.to_z64(data), files={})
    return _CACHE["z64"]


def files(S):
    rom = S.get("plain") if isinstance(S, dict) else getattr(S, "plain", None)
    need(rom is not None, "Majora's Mask's things are read from your ROM of it: choose it first", code="rom-none")
    rom = z64(rom)
    kept = _CACHE["files"]

    def read(row):
        if row in kept:
            kept[row] = kept.pop(row)
            return kept[row]
        need(0 <= row < FILES, f"Majora's Mask has no file {row}", code="rom-file")
        while len(kept) >= FILES_KEPT:
            del kept[next(iter(kept))]
        vs, ve, rs, re_ = struct.unpack_from(">4I", rom, DMADATA + 16 * row)
        need(rs != 0xFFFFFFFF and ve > vs, f"Majora's Mask's file {row} isn't in it", code="rom-file")
        kept[row] = bytes(rom[rs:rs + ve - vs]) if re_ == 0 else yaz0.decompress(rom[rs:re_])
        return kept[row]
    return read


def vrom(rom, row):
    return struct.unpack_from(">I", z64(rom), DMADATA + 16 * row)[0]
