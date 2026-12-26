"""
The games' own floors, walls and ceilings as a room's look (maker/README.md, "The games' floors and walls"): Majora's
Mask's {"texture": "mm:woodfall_temple/floor_1"} and Ocarina of Time's {"texture": "oot:forest_temple/wall_3"} in a look,
where one of the maker's own textures' names goes (rooms.py).

The lists (mm_textures.json and oot_textures.json, by maker/make_textures.py) have where each is in its ROM and nothing of
what it looks like but its mean colour. The maker's own screens read the picture from the maker's own ROM; the built game
has a hole for it in its scene's file and the fill's program for the hole (ootpack.py), as it has for Ocarina's models:
Majora's Mask's are filled in from the copy every player gives anyway, Ocarina's by whoever has both games. The hole is
the texture and the few commands that load it (HOLE_COMMANDS). Until it's filled those are nothing at all (a command of
zeros is the console's no-op), so the room is drawn with the texture loaded before them: one of the maker's own
(STANDINS), in the mean colour (scenekit's Filled).

  textures(S)            the lists, for the editor's picker
  picture(S, id)         {"width", "height", "rgba"} of one, for the maker's screen
  look_of(id)            an entry, or None
  hole(entry, at, tint)  what its hole is once filled: the copies its program makes, its own words, its zeros
"""

import json
import struct
from pathlib import Path

from . import mm, oot
from .base import need

HERE = Path(__file__).parent
GAMES = {"mm": mm, "oot": oot}  # Each game's files' reader: its textures' ids begin with its key
TITLES = {"mm": "Majora's Mask", "oot": "Ocarina of Time"}
SIDES = (16, 32, 64, 128)  # What a texture's sides may be
MEMORY = 4096  # The texture memory: all of it, or half with a palette in the other
PALETTES = {"ci8": 512, "ci4": 32}  # A palette's bytes, by format
BITS = {"rgba16": 16, "ci8": 8, "ci4": 4, "i4": 4}  # A texel's
STANDINS = {"floor": "tiles", "wall": "masonry", "ceiling": "rock"}  # texkit's, for a player without the ROM
STANDIN_SIZE = 64  # ... each this many texels a side: what the faces' coordinates are in
APP_CALLS = ("textures", "picture")
_LIST = {}


def catalog():
    """{"list": every entry, "by_id", "groups": {a game: [[a place's key, its name]]}}"""
    if not _LIST:
        got = {"list": [], "groups": {}}
        for game in GAMES:
            read = json.loads((HERE / f"{game}_textures.json").read_text())
            got["groups"][game] = read["groups"]
            got["list"] += read["list"]
        got["by_id"] = {t["id"]: t for t in got["list"]}
        _LIST.update(got)
    return _LIST


def is_one(id):
    return isinstance(id, str) and id.partition(":")[0] in GAMES


def game_of(entry):
    """Which game's it is: a key of GAMES"""
    return entry["id"].partition(":")[0]


def there(S, game):
    """Whether the maker's own ROM of a game is here"""
    name = "plain" if game == "mm" else game
    return (S.get(name) if isinstance(S, dict) else getattr(S, name, None)) is not None


def look_of(id):
    return catalog()["by_id"].get(id)


def name_of(entry):
    """What it's called: "Forest Temple's wall 3" """
    use, _, n = entry["id"].rpartition("/")[2].partition("_")
    title = dict(catalog()["groups"][game_of(entry)])[entry["group"]]
    return f"{title}'s {use} {n}"


def textures(S):
    """The lists, for the editor's picker (whether or not there's a ROM yet)"""
    got = catalog()
    return {"games": [{"id": g, "name": TITLES[g], "groups": got["groups"][g]} for g in GAMES],
            "list": [{"id": t["id"], "group": t["group"], "use": t["use"], "size": t["size"], "mean": t["mean"],
                      "name": name_of(t)} for t in got["list"]]}


# ----------------------------------------------------------------------------------------------- out of the maker's ROM

def _bytes(entry):
    """Its texels' bytes"""
    return entry["width"] * entry["height"] * BITS[entry["format"]] // 8


def whole(entry):
    """How many of the stand-in's periods it takes for the whole pattern to come round again, both ways: one that's
    mirrored, or taller than it's wide, takes more than one"""
    across, down = entry.get("mirror", (0, 0))
    return max(2, entry["height"] * (2 if down else 1) // entry["width"])


def fits(format, width, height):
    """Whether the texture memory holds one, and it's no strip"""
    return width in SIDES and height in SIDES and height <= 4 * width and \
        width * height * BITS[format] // 8 <= (MEMORY // 2 if format in PALETTES else MEMORY)


def raw(S, entry):
    """Its bytes in the maker's ROM, its palette's after them; None where the file ends before they do"""
    read = GAMES[game_of(entry)].files(S)
    data = read(entry["row"])
    out = data[entry["at"]:entry["at"] + _bytes(entry)]
    if len(out) != _bytes(entry):
        return None
    if "palette" in entry:
        row, at = entry["palette"]
        size = PALETTES[entry["format"]]
        palette = read(row)[at:at + size]
        return out + palette if len(palette) == size else None
    return out


def pixels(S, entry):
    """Its picture, as RGBA bytes"""
    data = raw(S, entry)
    n, size = entry["width"] * entry["height"], _bytes(entry)
    texels = data[:size] if BITS[entry["format"]] != 4 else [v for b in data[:size] for v in (b >> 4, b & 15)]
    out = bytearray(4 * n)
    if entry["format"] == "i4":
        for k in range(3):
            out[k::4] = bytes(17 * v for v in texels)
        out[3::4] = b"\xFF" * n
        return bytes(out)
    if "palette" in entry:
        palette = struct.unpack_from(f">{PALETTES[entry['format']] // 2}H", data, size)
        colours = [palette[k] for k in texels]
    else:
        colours = struct.unpack(f">{n}H", data)
    five = [(k << 3) | (k >> 2) for k in range(32)]
    out[0::4] = bytes(five[c >> 11] for c in colours)
    out[1::4] = bytes(five[c >> 6 & 31] for c in colours)
    out[2::4] = bytes(five[c >> 1 & 31] for c in colours)
    out[3::4] = bytes(255 * (c & 1) for c in colours)
    return bytes(out)


def picture(S, id):
    entry = look_of(id)
    need(entry is not None, f"no texture {id!r}", code="texture-unknown")
    return {"id": id, "width": entry["width"], "height": entry["height"], "rgba": pixels(S, entry)}


# ----------------------------------------------------------------------------------------------- in the scene's file

def hole_name(id, tint):
    """Its hole's name in a scene: one for each colour it's tinted there"""
    return id.partition(":")[2].replace("/", "_") + ("" if tuple(tint) == (255,) * 3 else "_%02x%02x%02x" % tuple(tint))


HOLE_COMMANDS = 16  # Room for either format's load, the rest of it no-ops
HOLE_LEAST = 16 * 8 * HOLE_COMMANDS  # A piece's own words are at most a sixteenth of it (fillkit's check_piece)
FORMATS = {"rgba16": (0, 2), "ci8": (2, 1), "ci4": (2, 0), "i4": (4, 0)}  # G_IM_FMT_, G_IM_SIZ_
SIZ_16 = 2
TMEM_PALETTE = 0x100  # Where the texture memory's palettes begin


def commands_at(entry):
    """Where in its hole its commands are: last, after its texels, its palette and what fills it up"""
    return max(_bytes(entry) + PALETTES.get(entry["format"], 0), HOLE_LEAST - 8 * HOLE_COMMANDS)


def hole_size(entry):
    return commands_at(entry) + 8 * HOLE_COMMANDS


def _log2(n):
    return n.bit_length() - 1


def load(entry, at, tint):
    """The commands that load it over the stand-in, its bytes at `at` (a segment address): what gsDPLoadTextureBlock (or
    _4b) and gsDPLoadTLUT_pal256 (or _pal16) write, and the primitive's colour its faces are tinted by"""
    w, h = entry["width"], entry["height"]
    fmt, size = FORMATS[entry["format"]]
    indexed = entry["format"] in PALETTES
    out = [(0xE7000000, 0), (0xFA000000, tint[0] << 24 | tint[1] << 16 | tint[2] << 8 | 255),
           (0xE3001001, 0x00008000 if indexed else 0)]  # gsDPSetTextureLUT(G_TT_RGBA16, or G_TT_NONE after another's)
    if indexed:
        out += [(0xFD000000 | SIZ_16 << 19, at + _bytes(entry)), (0xE8000000, 0), (0xF5000000 | TMEM_PALETTE, 7 << 24),
                (0xE6000000, 0), (0xF0000000, 7 << 24 | (PALETTES[entry["format"]] // 2 - 1) << 14), (0xE7000000, 0)]
    line = w * BITS[entry["format"]] // 64  # A row's 64-bit words
    # (its period is the stand-in's 64 texels: a narrower one's coordinates are halved, a wider one's doubled)
    shift = (_log2(STANDIN_SIZE) - _log2(w)) & 15
    across, down = entry.get("mirror", (0, 0))
    tile = down << 18 | _log2(h) << 14 | shift << 10 | across << 8 | _log2(w) << 4 | shift
    out += [(0xFD000000 | fmt << 21 | SIZ_16 << 19, at), (0xF5000000 | fmt << 21 | SIZ_16 << 19, 7 << 24), (0xE6000000, 0),
            (0xF3000000, 7 << 24 | (_bytes(entry) // 2 - 1) << 12 | (2048 + line - 1) // line), (0xE7000000, 0),
            (0xF5000000 | fmt << 21 | size << 19 | line << 9, tile), (0xF2000000, (w - 1) << 14 | (h - 1) << 2)]
    return out


def hole(entry, at, tint):
    """What its hole at `at` (a segment address) holds once it's filled: ([(its file's row, from, to, length)], (to, its
    own words), its zeros [(to, length)])"""
    n = _bytes(entry)
    copies = [(entry["row"], entry["at"], 0, n)]
    if "palette" in entry:
        copies.append((*entry["palette"], n, PALETTES[entry["format"]]))
        n += copies[1][3]
    to = commands_at(entry)
    words = [w for command in load(entry, at, tint) for w in command]
    end, size = to + 4 * len(words), hole_size(entry)
    return copies, (to, words), [(a, b - a) for a, b in ((n, to), (end, size)) if b > a]
