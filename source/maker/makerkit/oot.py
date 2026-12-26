"""
Ocarina of Time's own things, read from the maker's own ROM of it (US 1.0), as models.py reads Majora's Mask's
(maker/README.md, "Ocarina of Time's models"). The maker gives that ROM or doesn't: everything else works without it.

  models(S)              {"groups": [[key, words], ...], "list": [model, ...]}: every model of it a maker can place
                         (oot_models.json beside this: names, addresses and sizes only, written by
                         maker/oot/make_models.py), each id starting "oot:"
  model(S, id, look)     one of them as the game draws it: models.py's answer

S.oot is the maker's Ocarina ROM as .z64 bytes, or None. Its files are read one at a time, as they're asked for (Yaz0
where they're compressed): the whole of it is never decompressed. What comes out is for the maker's own screen and
their own built game (ootpack.py): it's never saved into a project, a shared patch or the repository.
"""

import hashlib
import json
import struct
from pathlib import Path

from . import rom as romkit
from . import yaz0
from .base import MakerError, need

APP_CALLS = ("models",)
PREFIX = "oot:"
SHA1 = "ad69c91157f6705e8ab06c79fe08aad47bb57ba7"  # US 1.0, in .z64 order (tools/romio's too)
DMADATA, FILES = 0x7430, 1510  # Its file table, and its rows
TITLE = b"THE LEGEND OF ZELDA "

FILES_KEPT = 24  # Files kept read, the last used
_LIST = {}
_CACHE = {"rom": None, "files": {}}


def catalog():
    """oot_models.json, read once: its models by id in "by_id", each of Links' animations the list's own "link\""""
    if not _LIST:
        got = json.loads(Path(__file__).with_name("oot_models.json").read_text())
        for m in got["list"]:
            if m.get("anims") == "link":
                m["anims"] = got["link"]
        got["by_id"] = {m["id"]: m for m in got["list"]}
        _LIST.update(got)
    return _LIST


def is_one(id):
    return isinstance(id, str) and id.startswith(PREFIX)


def entry(id):
    """A model's entry in the list, or None"""
    return catalog()["by_id"].get(id)


def plain_rom(data):
    """The maker's Ocarina ROM, checked to be US 1.0 as dumped: in .z64 order, or a MakerError that says what it is"""
    rom = romkit.to_z64(data)
    need(rom is not None and len(rom) >= 0x1000, "this isn't an N64 ROM (a .z64, .v64 or .n64 file)")
    if hashlib.sha1(rom).hexdigest() == SHA1:
        return rom
    title = bytes(rom[0x20:0x34])
    said = title.decode("ascii", "replace").strip()
    if title == TITLE:
        raise MakerError("this is Ocarina of Time, but not the US 1.0 dump the maker reads (another version, a hack or "
                         "a bad dump?)")
    if bytes(rom[0x3C:0x3E]) == b"ZS":
        raise MakerError("this is Majora's Mask: it goes in the other place, and Ocarina of Time goes here")
    raise MakerError(f"this isn't Ocarina of Time US 1.0 (its header says {said!r})")


def files(S):
    """{a row of its file table: that file's bytes}'s reader, kept while the ROM is the same"""
    rom = S.oot if hasattr(S, "oot") else (S.get("oot") if isinstance(S, dict) else None)
    need(rom is not None, "Ocarina of Time's things are read from your ROM of it: choose it first", code="oot-none")
    if _CACHE["rom"] is not rom:
        _CACHE.update(rom=rom, files={})
    kept = _CACHE["files"]

    def read(row):
        if row not in kept:
            need(0 <= row < FILES, f"Ocarina of Time has no file {row}", code="rom-file")
            while len(kept) >= FILES_KEPT:
                del kept[next(iter(kept))]
            vs, ve, rs, re_ = struct.unpack_from(">4I", rom, DMADATA + 16 * row)
            need(rs != 0xFFFFFFFF and ve > vs, f"Ocarina of Time's file {row} isn't in it", code="rom-file")
            kept[row] = bytes(rom[rs:rs + ve - vs]) if re_ == 0 else yaz0.decompress(rom[rs:re_])
        else:
            kept[row] = kept.pop(row)
        return kept[row]
    return read


def vrom(rom, row):
    """Where a row of its file table is, in its own numbering (its VROM)"""
    return struct.unpack_from(">I", rom, DMADATA + 16 * row)[0]


def models(S):
    """The list, for the editor's picker (whether or not there's a ROM yet)"""
    got = catalog()
    return {"groups": got["groups"], "list": got["list"]}
