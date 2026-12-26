"""
What each of a game's rooms is papered with: a room's display lists followed as the console's microcode (F3DEX2) runs
them, and each triangle with the texture it has on. From the maker's own ROM, of either game; the list of the games'
floors and walls is made with it (maker/make_textures.py), and a temple's rooms are given theirs back (temple.py).

  Reader({segment: (row, bytes)})   .run(an address): .uses gets a Use for each triangle with a texture that tiles
  lists(data)                       a room's display lists
  room(read, scene's row, room's row)    a room's Uses
  thing(read, row, addresses)       those of some of an object's display lists (a floor an actor draws)
"""

import collections
import math
import struct

from . import gameroom

SCENE, ROOM, OBJECT = gameroom.SCENE_SEGMENT, gameroom.ROOM_SEGMENT, 6
FORMATS = {(0, 2): "rgba16", (2, 1): "ci8", (2, 0): "ci4", (4, 0): "i4"}  # (G_IM_FMT_, G_IM_SIZ_ of a tile)
# A render mode's kind of surface, a see-through one's and one laid on another's, and that what's under shows through
ZMODE, ZMODE_XLU, ZMODE_DEC, FORCE_BL = 0xC00, 0x800, 0xC00, 0x4000
UNLIT = 0x20000  # G_LIGHTING: with it off a corner's colour is its own
SAME = 0.5      # Two faces no further apart than this lie on each other
# A triangle: its texture (its file's row, its place there, format, width, height, palette's (row, place) or None, which
# ways it mirrors), how far up it faces (1 a floor, -1 a ceiling), its area, units a texel, its corners, their mean colour
# (None where the light says it), whether it's a veil over the rest (water, a cobweb, the light that plays under water),
# and whether it's laid on another face, which it hides (a carpet, a slab with writing on)
Use = collections.namedtuple("Use", "row at format width height palette mirror up area units corners shade over laid")


def words(data, at):
    return struct.unpack_from(">II", data, at)


class Reader:
    """A room's display lists, followed as the console's microcode (F3DEX2) runs them: each triangle, and the texture it
    has on"""

    def __init__(self, files):
        self.files = files  # {segment: (its row, its bytes)}
        self.image, self.palettes = None, {}  # {where in the texture memory a palette's loaded: (its address, colours)}
        self.lit, self.over, self.mode = True, False, 0
        self.scale = 1  # What its corners' texture coordinates are shrunk by, both ways together
        self.on, self.tiles, self.sizes, self.loaded, self.corners = True, {}, {}, {}, {}
        self.uses = []

    def run(self, address, deep=0):
        row, data = self.files.get(address >> 24 & 15, (None, None))
        at = address & 0xFFFFFF
        while data is not None and deep < 9 and at + 8 <= len(data):
            w0, w1 = words(data, at)
            at += 8
            op = w0 >> 24
            if op == 0xDF:
                return
            if op == 0xDE:
                self.run(w1, deep + 1)
                if w0 >> 16 & 0xFF:
                    return
            elif op == 0xFD:
                self.image = w1
            elif op == 0xF0:
                place = self.tiles.get(w1 >> 24 & 7, (0, 0, 0))[2]
                self.palettes.pop(place, None)  # (the last loaded is the last of them)
                self.palettes[place] = (self.image, (w1 >> 14 & 0x3FF) + 1)
            elif op == 0xF5:
                self.tiles[w1 >> 24 & 7] = (w0 >> 21 & 7, w0 >> 19 & 3, w0 & 0x1FF, w1 >> 18 & 3, w1 >> 8 & 3,
                                            w1 >> 10 & 15, w1 & 15, w1 >> 20 & 15)
            elif op == 0xF3:
                self.loaded[self.tiles.get(w1 >> 24 & 7, (0, 0, 0))[2]] = self.image
            elif op == 0xF2:
                self.sizes[w1 >> 24 & 7] = ((w1 >> 12 & 0xFFF) // 4 + 1, (w1 & 0xFFF) // 4 + 1)
            elif op == 0xD7:
                self.on, self.scale = bool(w0 & 0xFE), (w1 >> 16) * (w1 & 0xFFFF) / 0x10000 ** 2
            elif op == 0xE2:
                size = (w0 & 0xFF) + 1
                mask = ((1 << size) - 1) << (32 - (w0 >> 8 & 0xFF) - size)
                self.mode = self.mode & ~mask | w1 & mask
            elif op == 0xD9:
                self.lit = bool((self.lit and w0 & UNLIT) or w1 & UNLIT)
            elif op == 1:
                n, end = w0 >> 12 & 0xFF, w0 >> 1 & 0x7F
                _, held = self.files.get(w1 >> 24 & 15, (None, None))
                for k in range(n if held is not None else 0):
                    if (w1 & 0xFFFFFF) + 16 * k + 16 <= len(held):
                        self.corners[end - n + k] = struct.unpack_from(">3h2x2h3B", held, (w1 & 0xFFFFFF) + 16 * k)
            elif op in (5, 6, 7):
                for w in (w0, w1) if op != 5 else (w0,):
                    self.triangle([(w >> s & 0xFF) // 2 for s in (16, 8, 0)])

    def triangle(self, corners):
        tile = self.tiles.get(0)
        image = tile and self.loaded.get(tile[2])
        if not self.on or not image or not all(c in self.corners for c in corners):
            return
        fmt = FORMATS.get(tile[:2])
        row, _ = self.files.get(image >> 24 & 15, (None, None))
        if fmt is None or row is None or (tile[3] | tile[4]) & 2:  # (one that stops at its edge doesn't tile)
            return
        palette = None
        if fmt[:2] == "ci":
            palette = self.palette(tile[7] if fmt == "ci4" else 0)
            if palette is None:
                return
        a, b, c = (self.corners[k] for k in corners)
        u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
        normal = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        twice = math.sqrt(sum(k * k for k in normal))
        texels = abs((b[3] - a[3]) * (c[4] - a[4]) - (c[3] - a[3]) * (b[4] - a[4])) / 1024 * self.scale
        for shift in tile[5:7]:
            texels *= 0.5 ** (shift if shift < 11 else shift - 16)
        if twice and texels:
            shade = None if self.lit else [(a[k] + b[k] + c[k]) / 3 for k in (5, 6, 7)]
            on = self.mode & ZMODE == ZMODE_DEC
            over = self.over or self.mode & ZMODE == ZMODE_XLU or on and bool(self.mode & FORCE_BL)
            self.uses.append(Use(row, image & 0xFFFFFF, fmt, *self.sizes.get(0, (0, 0)), palette, [tile[4], tile[3]],
                                 normal[1] / twice, twice / 2, math.sqrt(twice / texels), (a[:3], b[:3], c[:3]), shade,
                                 over, on and not over))

    def palette(self, n):
        """(its file's row, its place there) of the palette a tile's told to use, its nth 16 colours"""
        at = 0x100 + 16 * n
        for start, (address, colours) in reversed(self.palettes.items()):
            if start <= at < start + colours:
                row, _ = self.files.get(address >> 24 & 15, (None, None))
                return None if row is None else (row, (address & 0xFFFFFF) + 2 * (at - start))
        return None


def lists(data):
    """[(a room's display list's address, whether it's drawn after the rest)] (its header's room shape: every kind of it)"""
    at = gameroom._header(data, ROOM)[gameroom.CMD_ROOM_SHAPE][1]
    kind, count = data[at], data[at + 1]
    if kind == 1:  # (a picture behind it)
        return [(words(data, words(data, at)[1] & 0xFFFFFF)[0], False)]
    rows = words(data, at)[1] & 0xFFFFFF
    return [(a, bool(n)) for k in range(count)
            for n, a in enumerate(words(data, rows + 8 * k) if kind == 0 else words(data, rows + 16 * k + 8)) if a]


def facing(use):
    """Which of a room's faces it's one of: "floor", "wall" or "ceiling" """
    return "floor" if use.up > 0.7 else "ceiling" if use.up < -0.7 else "wall"


def thing(read, row, addresses):
    """The Uses of some display lists of an object (its file's row), as an actor of its draws them"""
    reader = Reader({OBJECT: (row, read(row))})
    for address in addresses:
        reader.run(address)
    return reader.uses


def room(read, scene_row, room_row):
    """A room's Uses: `read` one of a game's files' reader (oot.files, mm.files)"""
    reader = Reader({SCENE: (scene_row, read(scene_row)), ROOM: (room_row, read(room_row))})
    for address, reader.over in lists(read(room_row)):
        reader.run(address)
    return reader.uses
