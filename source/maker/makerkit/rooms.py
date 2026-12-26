"""
A project's rooms on a grid, translated into a scene description of the kit's (tools/scenekit.py's Scene): what the
plan promised a non-coder, rooms drawn on a grid with heights, floor and wall looks, ready pieces (columns, ruins,
stairs), joined by doors and openings. The kit's generators make the rest: scenekit's binary backend (the runtime's
scenes, makerkit/scene.py) and its checks (Scene.check), modelkit's pieces and collision, texkit's textures. Standard
library only, no file read: the app runs it in the browser (Pyodide), the kit's tools/ beside it.

    translate(scene_desc, put=None, exits=None, check=True, music=None, cameras=None, entrances=0)
        -> Translation (.scene, a scenekit.Scene; .rooms)

Units are the game's (a step is about 40, Link about 50 tall); x grows east, z south (the game's map: north is -z);
heights are y; a yaw is in degrees, 0 facing +z (south), 90 facing +x (east).

A scene:
  {"name": "keep", "title": "keep_title", "kind": "dungeon", "outdoor": false, "music": "NA_BGM_CAVERN",
   "rooms": [ROOM, ...], "doors": [WAY, ...], "spawns": [SPAWN, ...]}
  kind       "dungeon" (the default: ROOM_TYPE_DUNGEON, the dungeon keep), "normal" or "indoors";
  outdoor    under the game's sky (its rooms open above unless they say otherwise; light through the day);
  music      an NA_BGM_ name (NA_BGM_NO_MUSIC by default).

A grid room:
  {"name": "hall", "at": [x, z], "cell": 100, "floor": 0, "height": 300, "ceiling": true,
   "cells": ["aaaa..", "aabbcc", "pp.bcc"],
   "legend": {"a": 0, "b": {"floor": 60, "look": "tiles"}, "p": "pit",
              "c": {"stairs": "e", "from": 60, "to": 120}},
   "look": {"floor": LOOK, "wall": LOOK, "ceiling": LOOK},
   "pieces": [PIECE, ...], "exits": [{"box": [x0, z0, x1, z1], "to": TO}], "put": [THING, ...]}
  at         the grid's north-west corner, world x and z (its smallest);
  cell       a cell's side, 25 to 400 (50 or 100 are good); at most 64 cells a side;
  floor      the room's base height, world y: every height in the room is from it (0 by default);
  height     its walls' top above the base, 140 to 2000 (240 by default): its ceiling's height;
  ceiling    whether it has a ceiling (true by default; false in an outdoor scene): open, its walls stop at `height`;
  cells      the plan, row by row, row 0 its north edge (-z), each row as long, each letter a key of the legend;
             "." or " " is no cell: outside the room (inside its outline, a solid block, walled round);
  legend     what each letter is (a BRUSH);
  look       the room's looks (each part's default; a brush may change its own floor's and walls');
  exits      exit pads by box (also a brush's "exit"): Link stepping on one leaves by it.

A brush (a legend entry): a number (a floor at that height), "pit", or
  {"floor": h}                         a floor h above the room's base (0 by default);
  {"pit": true}                        no floor: Link falls in and voids out (the game's respawn: back where he came
                                       into the room, a little hurt). Its bottom is the void floor, 300 under the
                                       lowest floor round it;
  {"slope": D, "from": h0, "to": h1}   a ramp rising toward D ("n", "s", "e", "w": up the plan, down it, right, left)
                                       from h0 to h1 over the whole run of this brush's cells along D (so a ramp three
                                       cells long is three letters in a row of one brush); at most 3 up for 4 along;
  {"stairs": D, "from": h0, "to": h1}  the same, drawn as a flight of steps (about 20 high each; walked as the ramp);
  "water": h                           with any of the above: water over the cell, its surface h above the base (deep
                                       enough, 60 or more, to swim in; the same level wherever it touches; a
                                       floor beside it at most 14 over its surface, for Link to climb out onto);
  "look": LOOK, "wall": LOOK           its floor's look, and its sides' (its cliffs and the room's walls beside it);
  "surface": S                         its floor underfoot: stone (the default; wood for planks, grass for grass),
                                       wood, plank, grass, dirt, sand, snow, ice (Link slides) or hot (it burns);
  "climb": true                        its sides (its cliffs) can be climbed, as vines or a ladder, whatever their look;
  "exit": TO                           an exit pad: stepping on it, Link leaves by TO.
Where two cells' heights differ (and no ramp joins them), the higher one's side is a cliff down to the lower: Link
climbs one up to about his height, and a higher one is a wall to him (but one to climb). Round the room's outline, walls
up to its top.

A look: [r, g, b] (a plain colour), a texture's name (texkit's: rock, strata, roots, sinew, bone, mire, masonry, glyphs,
tiles, planks, grass, bricks, cobbles, hexes, mosaic, knots, plates, scales, crystal, bark, ivy, weave, sand, snow),
one of the games' own ("oot:forest_temple/wall_3": game_textures.py) or {"texture": name,
"color": [r, g, b], "size": units across one texture (192)}: the colour is what it comes out on average.

A piece (modelkit's ruin pieces and setpieces.py's, with their collision), standing on a flat cell's floor:
  {"piece": KIND, "cell": [column, row] (or "at": [x, z]), "yaw": deg, "look": LOOK, "seed": n, ...its sizes}
  column         "radius" (24), "height" (200), "sides" (6), "broken" (0 whole, to 0.8 snapped off);
  broken_column  the same, broken 0.5 by default;
  block          "wide" (80), "tall" (60), "deep" (80), "chipped" (0.3): a block of stone;
  wall           "length" (200), "tall" (120), "thick" (30), "broken" (0.4), "merlons" (0): a ruined wall along x;
  arch           "span" (100), "tall" (200), "thick" (30), "deep" (40): an arch over a way, its two piers solid;
  stairs         "steps" (4), "rise" (20), "run" (30), "wide" (80): a flight rising toward its yaw's way;
  spire          "radius" (30), "height" (240): a twisting spire;
  hut            "radius" (80), "tall" (90), "roof" (70), "door" (0): a squat round hut;
  statue, obelisk, pedestal, fountain, well, pavilion, crystals, boulder, tree, mushroom, fence, lamp, table, bookcase:
                 setpieces.py's, each with its sizes there (SIZES) and a look of its own where "look" says none; those
                 with a second part (SECOND: a fountain's water, a tree's leaves...) have its look as "second".

A box room (makerkit's first rooms, scene.py's: still taken as they are, a one-level room):
  {"name": "entry", "box": [x0, z0, x1, z1], "floor": 0, "height": 240, "floor_color": [r, g, b],
   "wall_color": [r, g, b], "ceiling": true, "exits": [...], "put": [...]}
Two box rooms joined by a door stand WAY_WALL (40) apart, as scene.py has them; two grid rooms joined by a way touch,
their cells meeting along the way's wall (the kit stands their walls apart there: scenekit's Scene.stood). Anywhere
else two rooms' cells don't touch: leave a cell between them.

A way between rooms:
  {"kind": "door", "rooms": ["a", "b"], "at": [x, z] (or a number along the wall), "lock": LOCK,
   "wide": n, "tall": n}
  kind    door (a wooden door), shutter (a sliding one), boss (the boss's door: always locked by the boss key, opened
          only from its second room), hall (a dark loading hall), opening (open: no door);
  rooms   [the room behind it, the room it faces] (a lock to the clear or a switch bars it from the second's side;
          a boss door opens only from there);
  at      where on the rooms' shared wall (its middle by default);
  lock    "clear" (a shutter: shut from its second room's side until that room's enemies are all beaten),
          {"switch": n} (a shutter, until switch flag n), {"key": n} (a door's, a shutter's or a boss door's: a small
          key, the boss key for a boss door, switch flag n keeping it open once it's opened);
  wide, tall   a hall's or an opening's gap (100 by 140 and 120 by 160; a hall at most 280 wide, an opening 360);
          a door's is its model's (60 by 100, a shutter 80 by 110, a boss door 120 by 160).
  Its floor is flat and one height on both sides, 70 out from the wall, and its wall stands at least 10 past it either
  side and above.

A spawn: {"room": "a", "cell": [column, row] (or "pos": [x, y, z]: y is the floor's), "yaw": deg,
          "mode": "walk" | "stand" | "run", "name": "UPPER_CASE"}. Walking in or running, Link goes on ahead by himself
          (WALK_IN), through any wall: with no clear floor that far before him he stands instead.
TO (an exit's): "back" (out the way Link came in), a game entrance's name ("SOUTH_CLOCK_TOWN"), {"game": NAME,
"spawn": n}, or what the caller's exits hook takes (makerkit's: {"scene": name, "spawn": n}, a project's scene).
A THING put in a room: {"kind": ..., "pos": [x, y, z] or "cell": [column, row], "yaw": deg, ...}: the caller's put
hook makes it (a part's kind); without one, only {"kind": "actor", "actor": "ACTOR_X", "params": n, "object":
"OBJECT_X"} is taken. A cell's spot is its middle, on its floor; by its pos, a "thing" or a "prop" may be over a pit
too. "raise": n has it that high over it, and "on": "wall" hangs it on the wall its back is to beside its cell (with no
yaw, the first there is), "raise" over the floor (60 unless it says). "path": where one that goes along a path goes from
its place, point after point, each a cell or a [x, y, z]: a path of the scene's own (scenekit.ScenePath), its place the
first point.

What scenekit's checks would refuse is caught first and said as the project's error, naming the scene, the room and
the cell (MakerError): never a traceback of the kit's.
"""

import math
import re
import sys

from . import fights, game_textures
from .base import BACK, MakerError, Quiet, at, guard, need, report

try:
    import modelkit
    import scenekit
    import texkit
except ImportError:  # (in a checkout: the kit's tools/ beside maker/. No file is read here)
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
    import modelkit  # noqa: E402
    import scenekit  # noqa: E402
    import texkit  # noqa: E402

from . import setpieces  # noqa: E402 (its shapes are modelkit's)

CELL_MIN, CELL_MAX = 40, 400  # (a cell's two sides never closer than Link's push: scenekit.LINK_PUSH)
GRID_MAX = 64  # Cells a side
HEIGHT_MIN, HEIGHT_MAX = 140, 2000
ROOM_MIN, ROOM_MAX = 120, 6000  # A box room's sides
ROOMS_MAX, DOORS_MAX, EXITS_MAX = scenekit.ROOMS_MAX, scenekit.DOORS_MAX, scenekit.EXITS_MAX
SPAWNS_MAX = scenekit.SPAWNS_MAX  # An entrance's spawn is 5 bits
DOORWAYS = scenekit.DOORWAYS
HEIGHT_DEFAULT = 240
HEADROOM = 70  # A floor at least this far under its room's top (Link stands about 50 tall)
SLOPE_MAX = 0.75  # A ramp's rise over its run: steeper, and Link slides back down it
STEP_RISE = 20  # A flight's steps about this tall
PIT_DEPTH = 300  # A pit's void floor this far under the lowest floor round it
# A body of water's way out: a floor beside it at most this far over its surface. Link swims with his body about 34
# under the surface (measured in the proof's pool) and climbs out onto a ledge 17.8 to 49 over his body (Player's
# Player_ActionHandler_12, the human form's ageProperties unk_14)
CLIMB_OUT = 14
SWIM_DEPTH = 60  # Water shallower than this is waded
DOOR_MARGIN = 10  # A doorway's wall goes on at least this far either side and above it (scenekit.doorway_errors: 4)
DOOR_FLOOR = 70  # Flat floor this far out from a way's wall on both sides (scenekit.DOOR_STEPS)
WAYS = {"hall": (100, 140), "opening": (120, 160)}  # Their gaps' default (wide, tall)
# The widest gap Link can't walk past the loading zone at: En_Holl's half widths (z_en_holl.h: 150 a hall's, 200 an
# opening's) less his radius, both sides
WAY_WIDE_MAX = {"hall": 280, "opening": 360}
WAY_TALL_MIN = 100
MERGE_MAX = 1600  # A face spans at most this (its texture's coordinates: scenekit._scroll_errors)
DIRS = {"n": (2, -1), "s": (2, 1), "e": (0, 1), "w": (0, -1)}  # (axis: 0 x, 2 z; the way it rises along it)
PLACES = ("floor", "wall")  # Where a thing put in a room is ("on")
BACKS = ((0, -1, 0), (-1, 0, 90), (0, 1, 180), (1, 0, 270))  # The wall a hung thing's back is to: (x, z, its yaw)
# What hangs on a wall: how high over its floor unless its "raise" says, and how far out of it (a body's, a prop's by its
# name; the rest flat on it)
HANG = {"creature": (20, 18), "enemy": (20, 18), "gong": (100, 4)}
HANG_FLAT = (60, 1)
PATH_POINTS = 31  # The points a path goes to, at most, after the place it starts from
SURFACES = ("stone", "wood", "plank", "grass", "dirt", "sand", "snow", "ice", "hot")
TEXTURE_SURFACE = {"planks": "wood", "grass": "grass", "mire": "dirt"}
KINDS = {"dungeon": "ROOM_TYPE_DUNGEON", "normal": "ROOM_TYPE_NORMAL", "indoors": "ROOM_TYPE_INDOORS"}
SPAWN_MODES = {"walk": "PLAYER_START_MODE_E", "stand": "PLAYER_START_MODE_B", "run": "PLAYER_START_MODE_F"}
SPAWN_MARGIN = 30
# How far ahead of where he comes in the floor must be clear for Link to walk in, or run: the game has him go about 50 on
# (120 at most, running) before he's his maker's, with no look for a wall (Player_Action_35: through one and out of the
# room, he falls out of the scene), and his own width past that
WALK_IN = {"PLAYER_START_MODE_E": 60, "PLAYER_START_MODE_F": 140}
WALK_STEP = 10  # Looked at every this far
WALK_RISE = 30  # The floor there at most this much over the last (about Player's own look for walls: 26.8 over his feet)
TEXTURE_SIZE = 192
LOOKS = {"floor": (110, 110, 100), "wall": (120, 110, 100), "ceiling": (60, 54, 48)}
UNTINTED = (255, 255, 255)  # One of the games' own textures has its own colours: this tints it
PIT_COLOUR = (10, 8, 8)
EXIT_COLOUR = (8, 8, 10)
WATER = (60, 110, 170, 150)  # The water's surface: its colour and alpha (a Scroll of texkit's water)
WAY_WALL = scenekit.WAY_WALL
BOX_TILE = 200  # A box room's floor checks (scene.py's TILE)
NO_CELL = ".  "
EPS = 1e-6


class Look:
    """A part's look: a texture (texkit's, one of the games' or None) and a colour"""

    def __init__(self, texture, colour, size=TEXTURE_SIZE):
        self.texture, self.colour, self.size = texture, tuple(colour), int(size)

    def key(self):
        return (self.texture, self.colour, self.size)

    def part(self):
        """The model part's colour: scenekit's Tiled for a texture, its Filled for one of the games' own"""
        if game_textures.is_one(self.texture):
            entry = game_textures.look_of(self.texture)
            what = scenekit.Filled(game_textures.hole_name(self.texture, self.colour), game_textures.STANDINS[entry["use"]],
                                   [m * c // 255 for m, c in zip(entry["mean"], self.colour)],
                                   game_textures.hole_size(entry), game_textures.HOLE_COMMANDS, self.size,
                                   game_textures.whole(entry))
            what.id, what.tint = self.texture, self.colour
            return what
        return scenekit.Tiled(self.texture, self.colour, self.size) if self.texture else self.colour


def _keys(key, *more):
    """A problem's key (where in the value being read), and more keys under it"""
    return ([] if key is None else list(key) if isinstance(key, (list, tuple)) else [key]) + list(more)


def _colour(v, what, key=None):
    need(isinstance(v, (list, tuple)) and len(v) == 3 and all(isinstance(c, int) and not isinstance(c, bool)
                                                              and 0 <= c <= 255 for c in v),
         f"{what}: a colour is [red, green, blue], each 0 to 255", key, "colour")
    return tuple(v)


def _games(id, what, key):
    """One of the games' own textures' line in the lists (game_textures.py)"""
    entry = game_textures.look_of(id)
    need(entry is not None, f"{what}: the games have no texture {id!r} in the lists", key, "texture-unknown")
    return entry


def look_of(v, default, what, key=None):
    if v is None:
        return default
    if game_textures.is_one(v):
        return Look(v, UNTINTED, _games(v, what, key)["size"])
    if isinstance(v, str):
        need(v in texkit.TILED_TEXTURES, f"{what}: no texture {v!r} (one of {', '.join(texkit.TILED_TEXTURES)})",
             key, "texture-unknown")
        return Look(v, default.colour if default.texture is None else default.colour)
    if isinstance(v, (list, tuple)):
        return Look(None, _colour(v, what, key))
    need(isinstance(v, dict) and set(v) <= {"texture", "color", "size"}, f"{what}: a look is [r, g, b], a texture's "
                                                                          "name or {\"texture\", \"color\", \"size\"}",
         key, "look-form")
    tex = v.get("texture")
    own, wide = default.colour, TEXTURE_SIZE
    if game_textures.is_one(tex):  # (its own colours and size, unless it's said otherwise)
        own, wide = UNTINTED, _games(tex, what, _keys(key, "texture"))["size"]
    need(game_textures.is_one(tex) or tex is None or tex in texkit.TILED_TEXTURES,
         f"{what}: no texture {tex!r} (one of {', '.join(texkit.TILED_TEXTURES)})", _keys(key, "texture"),
         "texture-unknown")
    size = v.get("size", wide)
    need(isinstance(size, int) and 32 <= size <= 1024, f"{what}: a texture's size is 32 to 1024 units across",
         _keys(key, "size"))
    return Look(tex, _colour(v["color"], what, _keys(key, "color")) if "color" in v else own, size)


def _num(v, what, lo=-20000, hi=20000, key=None):
    need(isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi,
         f"{what}: a number from {lo} to {hi}", key)
    return v


def _xz(v, what, key=None):
    need(isinstance(v, (list, tuple)) and len(v) == 2, f"{what}: [x, z]", key)
    return tuple(_num(c, what, key=_keys(key, k)) for k, c in enumerate(v))


# ---------------------------------------------------------------------------------------------------------------------
# A room's cells


class Cell:
    """A cell of a room: its kind ("floor", "slope", "stairs", "pit"), its heights (world y), its looks, its water's
    level, its exit, its floor's surface and whether its sides are climbed"""

    def __init__(self, kind, y=0.0, rise=None, floor=None, wall=None, water=None, exit=None, surface="stone",
                 brush=None, climb=False):
        self.kind, self.y, self.rise = kind, y, rise  # rise: (axis, sign, t0, t1, y0, y1) for a ramp's run
        self.floor, self.wall, self.water, self.exit, self.surface = floor, wall, water, exit, surface
        self.brush, self.climb = brush, climb

    def copy(self):
        c = Cell(self.kind, self.y, self.rise, self.floor, self.wall, self.water, self.exit, self.surface, self.brush,
                 self.climb)
        return c

    def height(self, x, z):
        if self.rise is None:
            return self.y
        axis, sign, t0, t1, y0, y1 = self.rise
        t = (x if axis == 0 else z)
        f = (t - t0) / (t1 - t0)
        if sign < 0:
            f = 1.0 - f
        return y0 + (y1 - y0) * min(1.0, max(0.0, f))

    def flat(self):
        return self.rise is None


class Grid:
    """A room's plan: its lines (xs, zs: world x and z, rising) and its cells [(i, j)] (None outside it)"""

    def __init__(self, xs, zs, cells):
        self.xs, self.zs, self.cells = list(xs), list(zs), cells

    def cell(self, i, j):
        if 0 <= i < len(self.xs) - 1 and 0 <= j < len(self.zs) - 1:
            return self.cells.get((i, j))
        return None

    def find(self, x, z):
        """(i, j) of the cell at a point, or None"""
        i = next((k for k in range(len(self.xs) - 1) if self.xs[k] - EPS <= x <= self.xs[k + 1] + EPS), None)
        j = next((k for k in range(len(self.zs) - 1) if self.zs[k] - EPS <= z <= self.zs[k + 1] + EPS), None)
        return None if i is None or j is None else (i, j)

    def split(self, xs=(), zs=()):
        """New lines at these x and z (an exit pad's edges, a way's sides), each cell split along them"""
        nx = sorted(set(self.xs) | {x for x in xs if self.xs[0] < x < self.xs[-1]})
        nz = sorted(set(self.zs) | {z for z in zs if self.zs[0] < z < self.zs[-1]})
        cells = {}
        for i in range(len(nx) - 1):
            for j in range(len(nz) - 1):
                old = self.find((nx[i] + nx[i + 1]) / 2, (nz[j] + nz[j + 1]) / 2)
                c = self.cells.get(old) if old else None
                if c is not None:
                    cells[(i, j)] = c.copy()
        self.xs, self.zs, self.cells = nx, nz, cells

    def box(self, i, j):
        return self.xs[i], self.zs[j], self.xs[i + 1], self.zs[j + 1]


class GridRoom:
    """A room as translated: its name, index, base height (y), grid and top; its Place entries and objects (the
    parts' puts), and its scenekit Room once made"""

    def __init__(self, scene, index, desc):
        self.desc, self.index = desc, index
        need(isinstance(desc, dict), f"scene {scene.name!r}, room {index}: a room is {{\"box\": [x0, z0, x1, z1], "
                                     "...} or a grid ({\"cells\", \"legend\", ...})", code="room-form")
        self.name = desc.get("name", f"room{index}")
        need(isinstance(self.name, str) and self.name, f"scene {scene.name!r}: room {index}'s name is a word", "name")
        self.where = f"scene {scene.name!r}, room {self.name!r}"
        self.places, self.objects = [], []
        self.exits = []  # (x0, z0, x1, z1, exit number from 1): the pads (makerkit's parts read them)
        self.holes = []  # (axis, at, u0, u1, y0, y1): the ways' doorways in its walls
        self.boxed = "box" in desc
        self.y = _num(desc.get("floor", 0), f"{self.where}'s floor", key="floor")
        self.h = _num(desc.get("height", HEIGHT_DEFAULT), f"{self.where}'s height", HEIGHT_MIN, HEIGHT_MAX, "height")
        self.top = self.y + self.h
        self.ceiling = bool(desc.get("ceiling", not scene.outdoor))
        kind = desc.get("kind", scene.kind)
        need(kind in KINDS, f"{self.where}: its kind is one of {', '.join(KINDS)}", "kind")
        self.kind_name = kind
        self.kind = KINDS[kind]
        self.cell_size = None
        self.origin = None  # (a grid room's) its grid's north-west corner, its cells' (0, 0)
        if self.boxed:
            self._box(desc)
        else:
            self._grid(desc)

    # ------------------------------------------------------------------------------------- reading it

    def _looks(self, desc):
        looks = desc.get("look") or {}
        need(isinstance(looks, dict) and set(looks) <= set(LOOKS), f"{self.where}: its look is {{\"floor\", \"wall\", "
                                                                    "\"ceiling\"}, each a look", "look")
        return {k: look_of(looks.get(k), Look(None, LOOKS[k]), f"{self.where}'s {k} look", ["look", k]) for k in LOOKS}

    def cell_key(self, i, j):
        """The key of a cell (i, j) of its grid as it is now (split along exit pads and ways' sides): its row of the
        room's cells, or a box room's box"""
        if self.boxed or self.origin is None:
            return "box"
        x0, z0, x1, z1 = self.grid.box(i, j)
        return ["cells", int(((z0 + z1) / 2 - self.origin[1]) // self.cell_size)]

    def cell_name(self, i, j):
        """A cell (i, j) of its grid as it is now, as the project names it: (column, row)"""
        if self.boxed or self.origin is None:
            return f"({i}, {j})"
        x0, z0, x1, z1 = self.grid.box(i, j)
        return (f"({int(((x0 + x1) / 2 - self.origin[0]) // self.cell_size)}, "
                f"{int(((z0 + z1) / 2 - self.origin[1]) // self.cell_size)})")

    def _box(self, desc):
        """A box room (scene.py's): one level, its floor in checks, its walls and ceiling plain"""
        box = desc.get("box")
        need(isinstance(box, (list, tuple)) and len(box) == 4, f"{self.where}: its box is [x0, z0, x1, z1]", "box")
        x0, z0, x1, z1 = (int(_num(v, f"{self.where}'s box", key="box")) for v in box)
        need(x1 > x0 and z1 > z0, f"{self.where}: its box [x0, z0, x1, z1] has x1 > x0 and z1 > z0", "box")
        need(ROOM_MIN <= x1 - x0 <= ROOM_MAX and ROOM_MIN <= z1 - z0 <= ROOM_MAX,
             f"{self.where}: a room is {ROOM_MIN} to {ROOM_MAX} wide and deep", "box")
        floor = Look(None, _colour(desc["floor_color"], f"{self.where}'s floor_color", "floor_color")) \
            if "floor_color" in desc else Look(None, LOOKS["floor"])
        wall = Look(None, _colour(desc["wall_color"], f"{self.where}'s wall_color", "wall_color")) \
            if "wall_color" in desc else Look(None, LOOKS["wall"])
        self.looks = {"floor": floor, "wall": wall,
                      "ceiling": Look(None, tuple(max(0, min(255, int(round(c * 0.45)))) for c in wall.colour))}
        # Its floor in checks (scene.py's): lines every BOX_TILE, every other check a little darker
        xs = sorted({x0, x1} | {x for x in range(x0 // BOX_TILE * BOX_TILE, x1, BOX_TILE) if x0 < x < x1})
        zs = sorted({z0, z1} | {z for z in range(z0 // BOX_TILE * BOX_TILE, z1, BOX_TILE) if z0 < z < z1})
        cells = {}
        dark = Look(None, tuple(int(round(c * 0.84)) for c in floor.colour))
        for i in range(len(xs) - 1):
            for j in range(len(zs) - 1):
                odd = (int(((xs[i] + xs[i + 1]) / 2) // BOX_TILE) + int(((zs[j] + zs[j + 1]) / 2) // BOX_TILE)) % 2
                cells[(i, j)] = Cell("floor", self.y, floor=dark if odd else floor, wall=wall)
        self.grid = Grid(xs, zs, cells)

    def _grid(self, desc):
        where = self.where
        need("cells" in desc and "legend" in desc, f"{where}: a room is a grid (\"cells\" and \"legend\") or a box",
             code="room-form")
        at = _xz(desc.get("at", [0, 0]), f"{where}'s at", "at")
        size = desc.get("cell", 100)
        need(isinstance(size, int) and not isinstance(size, bool) and CELL_MIN <= size <= CELL_MAX,
             f"{where}: its cell is {CELL_MIN} to {CELL_MAX}", "cell")
        self.cell_size, self.origin = size, at
        rows = desc["cells"]
        need(isinstance(rows, list) and rows and all(isinstance(r, str) for r in rows),
             f"{where}: its cells are a list of rows, each a string of the legend's letters", "cells")
        width = len(rows[0])
        for j, r in enumerate(rows):
            need(len(r) == width, f"{where}: its rows are all one length ({width}), and row {j} is {len(r)}",
                 ["cells", j], "cells-width")
        need(1 <= width <= GRID_MAX and len(rows) <= GRID_MAX, f"{where}: at most {GRID_MAX} cells a side", "cells")
        legend = desc["legend"]
        need(isinstance(legend, dict), f"{where}: its legend is {{letter: brush}}", "legend")
        self.looks = self._looks(desc)
        xs = [at[0] + i * size for i in range(width + 1)]
        zs = [at[1] + j * size for j in range(len(rows) + 1)]
        letters = {}
        for j, row in enumerate(rows):
            for i, ch in enumerate(row):
                if ch in NO_CELL:
                    continue
                need(ch in legend, f"{where}, cell ({i}, {j}): {ch!r} isn't in its legend", ["cells", j],
                     "legend-missing")
                letters[(i, j)] = ch
        need(letters, f"{where}: it has no cells", "cells")
        cells = {}
        for (i, j), ch in letters.items():
            cells[(i, j)] = self._brush(legend[ch], ch, i, j, letters, xs, zs)
        self.grid = Grid(xs, zs, cells)

    def _brush(self, b, ch, i, j, letters, xs, zs):
        where = f"{self.where}, cell ({i}, {j}) ({ch!r})"
        key = ["legend", ch]
        if isinstance(b, (int, float)) and not isinstance(b, bool):
            b = {"floor": b}
        elif b == "pit":
            b = {"pit": True}
        need(isinstance(b, dict), f"{where}: a brush is a height, \"pit\" or {{...}}", key, "brush-form")
        known = {"floor", "pit", "slope", "stairs", "from", "to", "water", "look", "wall", "surface", "exit", "climb"}
        need(set(b) <= known, f"{where}: a brush has no {(sorted(set(b) - known) or [''])[0]!r} ({', '.join(sorted(known))})",
             key, "brush-form")
        floor = look_of(b.get("look"), self.looks["floor"], f"{where}'s look", key + ["look"])
        wall = look_of(b.get("wall"), self.looks["wall"], f"{where}'s wall", key + ["wall"])
        surface = b.get("surface", TEXTURE_SURFACE.get(floor.texture, "stone"))
        need(surface in SURFACES, f"{where}: its surface is one of {', '.join(SURFACES)}", key + ["surface"])
        water = b.get("water")
        if water is not None:
            water = self.y + _num(water, f"{where}'s water", key=key + ["water"])
        exit_, climb = b.get("exit"), b.get("climb", False)
        need(isinstance(climb, bool), f"{where}: its climb is true or false", key + ["climb"])
        ramp = "slope" if "slope" in b else "stairs" if "stairs" in b else None
        if b.get("pit"):
            need(ramp is None and "floor" not in b, f"{where}: a pit has no floor, ramp or stairs", key, "brush-form")
            need(water is None and exit_ is None, f"{where}: a pit has no water or exit", key, "brush-form")
            need(not climb, f"{where}: a pit has no sides to climb", key, "brush-form")
            return Cell("pit", 0.0, floor=Look(None, PIT_COLOUR), wall=wall, surface="void", brush=ch)
        if ramp:
            d = b[ramp]
            need(d in DIRS, f"{where}: its {ramp} rises toward \"n\", \"s\", \"e\" or \"w\"", key + [ramp])
            need("from" in b and "to" in b, f"{where}: its {ramp} goes \"from\" a height \"to\" another", key,
                 "brush-form")
            y0 = self.y + _num(b["from"], f"{where}'s from", key=key + ["from"])
            y1 = self.y + _num(b["to"], f"{where}'s to", key=key + ["to"])
            need(y0 != y1, f"{where}: its {ramp} goes from one height to another", key + ["to"])
            axis, sign = DIRS[d]
            # Its run: this brush's cells in a line along the way it rises
            if axis == 0:
                a = i
                while (a - 1, j) in letters and letters[(a - 1, j)] == ch:
                    a -= 1
                c = i
                while (c + 1, j) in letters and letters[(c + 1, j)] == ch:
                    c += 1
                t0, t1 = xs[a], xs[c + 1]
            else:
                a = j
                while (i, a - 1) in letters and letters[(i, a - 1)] == ch:
                    a -= 1
                c = j
                while (i, c + 1) in letters and letters[(i, c + 1)] == ch:
                    c += 1
                t0, t1 = zs[a], zs[c + 1]
            need(abs(y1 - y0) <= SLOPE_MAX * (t1 - t0) + EPS,
                 f"{where}: its {ramp} rises {abs(y1 - y0):g} over {t1 - t0:g}: too steep to walk up (at most "
                 f"{SLOPE_MAX:g} up for 1 along: draw it longer)", key, "too-steep")
            # (y0 at its low end, y1 at its high end: "from" is the end it rises from)
            return Cell(ramp, y0, (axis, sign, t0, t1, y0, y1), floor, wall, water, exit_, surface, ch, climb)
        y = self.y + _num(b.get("floor", 0), f"{where}'s floor", key=key + ["floor"])
        return Cell("floor", y, None, floor, wall, water, exit_, surface, ch, climb)

    # ------------------------------------------------------------------------------------- asked by the parts

    def inside(self, x, z, margin=0, pits=False):
        """Whether (x, z) stands on a cell of the room with a floor (or a pit, `pits`), `margin` from its edges"""
        for dx, dz in ((0, 0), (margin, 0), (-margin, 0), (0, margin), (0, -margin)):
            at = self.grid.find(x + dx, z + dz)
            c = self.grid.cells.get(at) if at else None
            if c is None or c.kind == "pit" and not pits:
                return False
        return True

    def floor_at(self, x, z):
        """The floor's height under (x, z) (None: no cell, or a pit)"""
        at = self.grid.find(x, z)
        c = self.grid.cells.get(at) if at else None
        return None if c is None or c.kind == "pit" else c.height(x, z)

    def lowest(self):
        """Its lowest floor's height (its pits' floor is PIT_DEPTH under it)"""
        return min((c.y if c.flat() else min(c.rise[4], c.rise[5]) for c in self.grid.cells.values() if c.kind != "pit"),
                   default=self.y)

    def placed(self, item, where):
        """A thing as one at a pos: its cell's middle on the floor there, or on the wall ("on"), "raise" over it (a
        "thing"'s or a "prop"'s own is left to it)"""
        if "on" in item:
            item = self.hung(item, where)
        item = dict(item)
        if "cell" in item:
            item["pos"] = list(self.spot(item.pop("cell"), where))
        pos = item.get("pos")
        need(isinstance(pos, (list, tuple)) and len(pos) == 3 and all(isinstance(v, (int, float)) and
                                                                      not isinstance(v, bool) for v in pos),
             f"{where}: its pos is [x, y, z] (or its cell)", "pos", "pos-form")
        if "raise" in item and item.get("kind") not in ("thing", "prop"):
            up = _num(item.pop("raise"), f"{where}: how high it's raised", -2000, 2000, key="raise")
            item["pos"] = [pos[0], pos[1] + up, pos[2]]
        if "path" in item:
            item["path"] = self.path(item["path"], pos, where)
        return item

    def path(self, points, pos, where):
        """A path's points ("path": where it goes from its own place, each a cell or a [x, y, z]) as world ones, its own
        place the first"""
        need(isinstance(points, (list, tuple)) and 1 <= len(points) <= PATH_POINTS,
             f"{where}: its path is the points it goes to, 1 to {PATH_POINTS} of them", "path", "path-form")
        out = [[int(round(v)) for v in pos]]
        for k, p in enumerate(points):
            need(isinstance(p, (list, tuple)) and len(p) in (2, 3) and all(isinstance(v, (int, float)) and
                                                                           not isinstance(v, bool) for v in p),
                 f"{where}: a point of its path is a cell, [column, row], or [x, y, z]", ["path", k], "path-form")
            p = self.spot(p, f"{where}'s path", ["path", k]) if len(p) == 2 else [int(round(v)) for v in p]
            if list(p) != out[-1]:
                out.append(list(p))
        need(len(out) > 1, f"{where}: its path goes nowhere: give it a point off its own place", "path", "path-form")
        return out

    def hung(self, item, where):
        """A thing that hangs on a wall ("on": "wall"), as one at a pos: on its cell's side its back is to (its yaw's
        other side; with no yaw, the first that has a wall), "raise" over the floor there and a little out of the wall
        (HANG). A "thing"'s BACK is the way to the wall, for its model has a depth of its own (parts/things.py)"""
        need(item["on"] in PLACES, f"{where}: a thing stands on the \"floor\" or hangs on the \"wall\"", "on")
        out = {k: v for k, v in item.items() if k != "on"}
        if item["on"] == "floor":
            return out
        need("cell" in item, f"{where}: a thing on the wall says its cell, the wall its back is to beside it", "cell",
             "wall-cell")
        x, y, z = self.spot(item["cell"], where)
        up, off = HANG.get(item.get("prop" if item.get("kind") == "prop" else "kind"), HANG_FLAT)
        up, half = item.get("raise", up), self.cell_size / 2
        need(isinstance(up, (int, float)) and not isinstance(up, bool) and 0 <= up <= 2000,
             f"{where}: how high it hangs is 0 to 2000", "raise")

        def wall(dx, dz):
            """Whether there's a wall that high on that side: no floor past it, or a floor higher up"""
            floor = self.floor_at(x + dx * (half + 2), z + dz * (half + 2))
            at_ = self.grid.find(x + dx * (half + 2), z + dz * (half + 2))
            pit = at_ and self.grid.cells.get(at_) is not None and floor is None
            return not pit and (floor is None or floor >= y + up)
        if "yaw" in item:
            yaw = _num(item["yaw"], f"{where}'s yaw", key="yaw")
            back = min(BACKS, key=lambda b: abs((yaw - b[2] + 180) % 360 - 180))
            need(wall(*back[:2]), f"{where}: it hangs on the wall behind it, and there's none behind it there: turn it "
                                  "its back to a wall, or move it to a cell beside one", "yaw", "wall-none")
        else:
            back = next((b for b in BACKS if wall(*b[:2])), None)
            need(back is not None, f"{where}: it hangs on a wall, and there's none beside its cell: move it to one "
                                   "that has a wall", "cell", "wall-none")
        dx, dz, yaw = back
        out.pop("cell")
        out.update({"pos": [x + dx * (half - off), y, z + dz * (half - off)], "yaw": yaw, "raise": up})
        if item.get("kind") == "thing":
            out[BACK] = [dx, dz]
        return out

    def spot(self, cell, what, key="cell"):
        """(x, y, z) of a cell's middle, on its floor"""
        need(isinstance(cell, (list, tuple)) and len(cell) == 2 and all(isinstance(v, int) for v in cell),
             f"{what}: its cell is [column, row]", key)
        need(not self.boxed, f"{what}: a box room has no cells (give its pos)", key)
        i, j = cell
        # (the cell as the project draws it: the grid may be split along exit pads and ways' sides since)
        found = self.grid.find(self.origin[0] + (i + 0.5) * self.cell_size, self.origin[1] + (j + 0.5) *
                               self.cell_size) if 0 <= i < GRID_MAX and 0 <= j < GRID_MAX else None
        c = self.grid.cells.get(found) if found else None
        need(c is not None and c.kind != "pit", f"{what}: cell ({i}, {j}) of room {self.name!r} has no floor", key,
             "cell-no-floor")
        x0, z0 = self.origin[0] + i * self.cell_size, self.origin[1] + j * self.cell_size
        x1, z1 = x0 + self.cell_size, z0 + self.cell_size
        x, z = (x0 + x1) / 2, (z0 + z1) / 2
        return round(x), round(c.height(x, z)), round(z)


# ---------------------------------------------------------------------------------------------------------------------
# Faces


def _face(points, normal):
    """A face wound to face `normal`, its points whole, repeated points dropped; None if it has no area"""
    pts = []
    for p in points:
        q = tuple(int(round(v)) for v in p)
        if not pts or q != pts[-1]:
            pts.append(q)
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    if len(pts) < 3:
        return None
    n = modelkit.face_normal_f(pts) if len(pts) >= 3 else None
    if n is None or math.sqrt(sum(v * v for v in n)) < 0.5:
        return None
    # (no three in a line at its first point: modelkit.collision splits from there)
    for k in range(len(pts)):
        a, b, c = pts[0], pts[1], pts[2]
        u = [b[m] - a[m] for m in range(3)]
        w = [c[m] - a[m] for m in range(3)]
        cr = modelkit.cross(u, w)
        if math.sqrt(sum(v * v for v in cr)) > 1e-3:
            break
        pts = pts[1:] + pts[:1]
    else:
        return None
    return modelkit.wound(pts, normal)


def _crossed(face, way, over):
    """Whether a way (points on the floor, each a little on from the last) goes through an upright face, a wall's or a
    piece's side, `over` its floor"""
    (xa, _, za), (xb, _, zb) = way[0], way[-1]
    if all(p[0] < min(xa, xb) for p in face) or all(p[0] > max(xa, xb) for p in face) or \
            all(p[2] < min(za, zb) for p in face) or all(p[2] > max(za, zb) for p in face):
        return False
    n = modelkit.face_normal_f(face)
    if abs(n[1]) >= 0.5:
        return False
    for p, q in zip(way, way[1:]):
        y = max(p[1], q[1]) + over  # (a step's side isn't in the way: up it he steps, and down it he walks off)
        p, q = (p[0], y, p[2]), (q[0], y, q[2])
        a, b = (sum(n[k] * (o[k] - face[0][k]) for k in range(3)) for o in (p, q))
        if (a > 0) == (b > 0):
            continue
        at = [p[k] + (q[k] - p[k]) * a / (a - b) for k in range(3)]
        turns = [sum(n[k] * v for k, v in enumerate(modelkit.cross([w[m] - u[m] for m in range(3)],
                                                                   [at[m] - u[m] for m in range(3)])))
                 for u, w in zip(face, face[1:] + face[:1])]
        if all(v >= 0 for v in turns) or all(v <= 0 for v in turns):
            return True
    return False


def _rects(grid, key):
    """Cells merged into rectangles of one key (None: left out), at most MERGE_MAX across: [(i0, j0, i1, j1, key)]"""
    used = set()
    out = []
    ni, nj = len(grid.xs) - 1, len(grid.zs) - 1
    for j in range(nj):
        for i in range(ni):
            if (i, j) in used or (i, j) not in grid.cells:
                continue
            k = key(grid.cells[(i, j)], i, j)
            if k is None:
                continue
            i1 = i
            while i1 + 1 < ni and (i1 + 1, j) not in used and (i1 + 1, j) in grid.cells and \
                    key(grid.cells[(i1 + 1, j)], i1 + 1, j) == k and grid.xs[i1 + 2] - grid.xs[i] <= MERGE_MAX:
                i1 += 1
            j1 = j
            while j1 + 1 < nj and grid.zs[j1 + 2] - grid.zs[j] <= MERGE_MAX and \
                    all((ii, j1 + 1) not in used and (ii, j1 + 1) in grid.cells and
                        key(grid.cells[(ii, j1 + 1)], ii, j1 + 1) == k for ii in range(i, i1 + 1)):
                j1 += 1
            for ii in range(i, i1 + 1):
                for jj in range(j, j1 + 1):
                    used.add((ii, jj))
            out.append((i, j, i1, j1, k))
    return out


class Faces:
    """A room's faces as they're gathered: the model's by look, the collision's by surface (and exit)"""

    def __init__(self):
        self.model, self.collision = {}, {}
        self.looks = {}

    def add(self, face, look=None, surface=None, exit_=0, model=True, collision=True):
        if face is None:
            return
        if model and look is not None:
            k = look.key() if isinstance(look, Look) else ("scroll", look)
            self.looks[k] = look
            self.model.setdefault(k, []).append(face)
        if collision and surface is not None:
            self.collision.setdefault((surface, exit_), []).append(face)

    def again(self, scale, up):
        """All its faces so far once more, `scale` times their size round the world's middle and `up` over it, their
        textures as much smaller"""
        def small(faces):
            return [face for face in (_face([(x * scale, y * scale + up, z * scale) for x, y, z in f],
                                            modelkit.face_normal_f(f)) for f in faces) if face is not None]
        for k, faces in list(self.model.items()):
            look = self.looks[k]
            if isinstance(look, Look):
                look = Look(look.texture, look.colour, max(1, round(look.size * scale)))
                self.looks[look.key()] = look
                self.model.setdefault(look.key(), []).extend(small(faces))
        for k, faces in self.collision.items():
            faces += small(faces)

    def parts(self):
        model = []
        for k, faces in self.model.items():
            look = self.looks[k]
            model.append((look.part() if isinstance(look, Look) else look, faces))
        collision = [((s, faces, {"exit": e}) if e else (s, faces)) for (s, e), faces in self.collision.items()]
        return model, collision


def _vertical(axis, at, u0, u1, b0, b1, t0, t1, facing):
    """A vertical face on the plane x = at (axis 0) or z = at (axis 2), from u0 to u1 along it, its bottom b0 to b1
    and its top t0 to t1 (heights at u0 and u1), facing +1 or -1 along the axis; [] where its top isn't above its
    bottom (split where they cross)"""
    def pt(u, y):
        return (at, y, u) if axis == 0 else (u, y, at)

    normal = (facing, 0, 0) if axis == 0 else (0, 0, facing)
    d0, d1 = t0 - b0, t1 - b1
    if d0 <= EPS and d1 <= EPS:
        return []
    if d0 > EPS and d1 > EPS:
        f = _face([pt(u0, b0), pt(u1, b1), pt(u1, t1), pt(u0, t0)], normal)
        return [f] if f else []
    # They cross: the part where the top is above
    k = d0 / (d0 - d1)
    uc, yc = u0 + (u1 - u0) * k, b0 + (b1 - b0) * k
    f = _face([pt(u0, b0), pt(uc, yc), pt(u0, t0)], normal) if d0 > EPS else \
        _face([pt(uc, yc), pt(u1, b1), pt(u1, t1)], normal)
    return [f] if f else []


# ---------------------------------------------------------------------------------------------------------------------
# Pieces: modelkit's, each (its model's faces, its collision's) round the origin, standing on y 0


HULL_MIN = 40  # A piece's collision at least this across: two of its walls closer would push Link through (LINK_PUSH)


def _box_hull(x0, x1, y0, y1, z0, z1):
    """A solid box's faces but its foot, at least HULL_MIN across"""
    if x1 - x0 < HULL_MIN:
        x0, x1 = (x0 + x1 - HULL_MIN) / 2, (x0 + x1 + HULL_MIN) / 2
    if z1 - z0 < HULL_MIN:
        z0, z1 = (z0 + z1 - HULL_MIN) / 2, (z0 + z1 + HULL_MIN) / 2
    return [f for f in modelkit.box(x0, x1, y0, y1, z0, z1) if modelkit.face_normal_f(f)[1] > -0.5]


PIECE_SIZES = {
    "column": {"radius": (24, 8, 80), "height": (200, 40, 1200), "sides": (6, 4, 12), "broken": (0.0, 0.0, 0.8)},
    "broken_column": {"radius": (24, 8, 80), "height": (200, 40, 1200), "sides": (6, 4, 12),
                      "broken": (0.5, 0.1, 0.8)},
    "block": {"wide": (80, 10, 400), "tall": (60, 10, 400), "deep": (80, 10, 400), "chipped": (0.3, 0.0, 1.0)},
    "wall": {"length": (200, 40, 1000), "tall": (120, 20, 600), "thick": (30, 10, 120), "broken": (0.4, 0.0, 0.9),
             "merlons": (0, 0, 80)},
    "arch": {"span": (100, 60, 400), "tall": (200, 100, 800), "thick": (30, 10, 100), "deep": (40, 10, 200)},
    "stairs": {"steps": (4, 1, 20), "rise": (20, 8, 30), "run": (30, 20, 80), "wide": (80, 30, 400)},
    "spire": {"radius": (30, 10, 120), "height": (240, 60, 1200)},
    "hut": {"radius": (80, 40, 300), "tall": (90, 40, 300), "roof": (70, 20, 300), "door": (0, 0, 120)},
    **setpieces.SIZES,
}


def piece_faces(kind, size, seed):
    """(model faces, its second part's (setpieces.SECOND; [] for a kind of one part), collision faces) of a piece round
    the origin, standing on y 0"""
    if kind in setpieces.SIZES:
        return (*setpieces.faces(kind, size, seed), setpieces.hull(kind, size, _box_hull))
    model, hull = _ruin(kind, size, seed)
    return model, [], hull


def piece_looks(kind, p, walls, where=""):
    """The looks a piece `p` of `kind` is drawn in: (its own, its second part's), the room's `walls` where its kind has
    none of its own"""
    own, second = (walls if v is None else look_of(v, walls, where) for v in setpieces.LOOKS.get(kind, (None, None)))
    return [look_of(p.get("look"), own, f"{where}'s look", "look"),
            look_of(p.get("second"), second, f"{where}'s second look", "second")]


def _ruin(kind, size, seed):
    s = size
    if kind in ("column", "broken_column"):
        r, h = s["radius"], s["height"]
        model = modelkit.broken_column(r, h, sides=int(s["sides"]), seed=seed, broken=s["broken"])
        top = h * (1.0 - s["broken"]) if s["broken"] else h
        b = r * 1.3
        return model, _box_hull(-b, b, 0, top, -b, b)
    if kind == "block":
        model = modelkit.ruin_block(s["wide"], s["tall"], s["deep"], seed=seed, chipped=s["chipped"])
        return model, _box_hull(-s["wide"] / 2, s["wide"] / 2, 0, s["tall"] * (1 - s["chipped"] * 0.25),
                                -s["deep"] / 2, s["deep"] / 2)
    if kind == "wall":
        model = modelkit.translate(modelkit.ruin_wall(s["length"], s["tall"], s["thick"], seed=seed,
                                                      broken=s["broken"], merlons=s["merlons"]),
                                   -s["length"] / 2, 0, 0)
        half = s["length"] / 2
        return model, _box_hull(-half, half, 0, s["tall"] * (1 - s["broken"] / 2), -s["thick"] / 2, s["thick"] / 2)
    if kind == "arch":
        half, d, thick = s["span"] / 2, s["deep"] / 2, s["thick"]
        model = modelkit.ruin_arch(s["span"], s["tall"], thick, s["deep"], seed=seed)
        spring = s["tall"] - half - thick
        hull = _box_hull(-half - max(thick, HULL_MIN), -half, 0, spring, -d, d) + \
            _box_hull(half, half + max(thick, HULL_MIN), 0, spring, -d, d)
        return model, hull
    if kind == "stairs":
        n, rise, run, w = int(s["steps"]), s["rise"], s["run"], max(s["wide"], HULL_MIN) / 2
        length, top = n * run, n * rise
        model = modelkit.translate(modelkit.ruin_stairs(n, rise, run, s["wide"]), 0, 0, -length / 2)
        z0, z1 = -length / 2, length / 2
        hull = [modelkit.wound([(-w, 0, z0), (w, 0, z0), (w, top, z1), (-w, top, z1)], (0, 1, -1)),
                modelkit.wound([(-w, 0, z0), (-w, 0, z1), (-w, top, z1)], (-1, 0, 0)),
                modelkit.wound([(w, 0, z0), (w, 0, z1), (w, top, z1)], (1, 0, 0)),
                modelkit.wound([(-w, 0, z1), (w, 0, z1), (w, top, z1), (-w, top, z1)], (0, 0, 1))]
        return model, hull
    if kind == "spire":
        r = s["radius"]
        model = modelkit.twisted_spire(r, s["height"], seed=seed)
        return model, _box_hull(-r, r, 0, s["height"] * 0.6, -r, r)
    if kind == "hut":
        r = s["radius"]
        model = modelkit.dome_hut(r, s["tall"], s["roof"], seed=seed, door=s["door"])
        k = r * 0.94
        return model, _box_hull(-k, k, 0, s["tall"], -k, k)
    raise MakerError(f"no piece {kind!r}")


# ---------------------------------------------------------------------------------------------------------------------
# The scene


class Way:
    """A way between two rooms as placed: its kind, rooms (behind, faces), plane (axis, at), its middle along the plane
    (u), its floor (y), its gap (wide, tall), yaw and lock"""

    def __init__(self, k, kind, a, b, axis, at, u, y, wide, tall, yaw, lock):
        self.k, self.kind, self.a, self.b = k, kind, a, b
        self.axis, self.at, self.u, self.y, self.wide, self.tall, self.yaw, self.lock = \
            axis, at, u, y, wide, tall, yaw, lock

    def pos(self):
        return (round(self.at), round(self.y), round(self.u)) if self.axis == 0 else \
            (round(self.u), round(self.y), round(self.at))


class Translation:
    """A project's scene translated: .scene (scenekit.Scene), .rooms (GridRoom, the scene's order), .ways (Way),
    .exits (scenekit's exit strings, exit n is .exits[n - 1])"""

    def __init__(self, desc, put, exit_to, spawns_max=scenekit.SPAWNS_MAX):
        need(isinstance(desc, dict), "a scene is {\"name\", \"rooms\", ...}", code="scene-form")
        self.desc = desc
        self.name = desc.get("name", "scene")
        self.kind = desc.get("kind", "dungeon")
        need(self.kind in KINDS, f"scene {self.name!r}: its kind is one of {', '.join(KINDS)}", "kind")
        self.outdoor = bool(desc.get("outdoor", False))
        self.time_speed = 3  # How fast the day goes in its rooms (scenekit.Room's: the project's "clock")
        self.put_hook, self.exit_to, self.spawns_max = put, exit_to, spawns_max
        rooms = desc.get("rooms") or []
        need(isinstance(rooms, list) and 1 <= len(rooms) <= scenekit.ROOMS_MAX,
             f"scene {self.name!r}: 1 to {scenekit.ROOMS_MAX} rooms", "rooms", "rooms-count")
        # Each room read on its own: one that can't be read is its own error and left out (what names it is quiet)
        self.rooms, self.bad, self.bad_names = [], set(), set()
        for i, r in enumerate(rooms):
            with guard("rooms", i, topic="room") as g:
                room = GridRoom(self, i, r)
                need(room.name not in [o.name for o in self.rooms], f"scene {self.name!r}: two rooms have one name",
                     "name", "room-twice")
                self.rooms.append(room)
            if g.failed:
                self.bad.add(i)
                self.bad_names.add(r.get("name", f"room{i}") if isinstance(r, dict) else i)
        self.ways, self.exits, self.spawns, self.water, self.paths = [], [], [], [], []
        self.on = 0  # (a switch flag that's set as the scene's entered, 0 for none: parts/puzzles.py's flag_from_start)
        self.col = None  # (the scene's collision, once checked: makerkit's meter reads it)
        self.music, self.cameras, self.entrances = desc.get("music", "NA_BGM_NO_MUSIC"), {}, 0
        self.by = (0, 0, 0)  # (how far it's written moved over from where its project has it: moved.py)

    def told(self, x, z):
        """A spot as the project has it, for a problem's words"""
        return f"({self.along(0, x):g}, {self.along(2, z):g})"

    def along(self, axis, v):
        """A place along x (axis 0) or z (2) as the project has it"""
        return round(v - self.by[axis], 1)

    def room(self, name, what, key=None):
        for r in self.rooms:
            if r.name == name or (isinstance(name, int) and not isinstance(name, bool) and r.index == name):
                return r
        if isinstance(name, (str, int)) and (name in self.bad_names or name in self.bad):
            raise Quiet(f"{what} names room {name!r}, which couldn't be read")
        raise MakerError(f"{what} names no room {name!r}", key, "room-unknown")

    # ------------------------------------------------------------------------------------- exits

    def exit_number(self, to, where, key="to"):
        e = self.exit_to(to, where, key)
        if e not in self.exits:
            need(len(self.exits) < scenekit.EXITS_MAX, f"scene {self.name!r}: more than {scenekit.EXITS_MAX} exits",
                 key, "too-many-exits")
            self.exits.append(e)
        return self.exits.index(e) + 1

    def path_number(self, points, where, key="path"):
        """A path of the scene's (world points, GridRoom.path), its number in its path list"""
        points = [tuple(p) for p in points]
        if points not in self.paths:
            need(len(self.paths) < scenekit.PATHS_MAX, f"{where}: scene {self.name!r} has more than "
                                                       f"{scenekit.PATHS_MAX} paths", key, "too-many-paths")
            self.paths.append(points)
        return self.paths.index(points)

    def read_exits(self):
        for r in self.rooms:
            for k, e in enumerate(r.desc.get("exits") or []):
                with guard("rooms", r.index, "exits", k, topic="exit"):
                    where = f"{r.where}, exit {k}"
                    need(isinstance(e, dict) and isinstance(e.get("box"), (list, tuple)) and len(e["box"]) == 4,
                         f"{where}: an exit's box is [x0, z0, x1, z1]", "box")
                    x0, z0, x1, z1 = (_num(v, where, key="box") for v in e["box"])
                    g = r.grid
                    need(g.xs[0] <= x0 < x1 <= g.xs[-1] and g.zs[0] <= z0 < z1 <= g.zs[-1], f"{where}: its box is "
                                                                                              "inside the room", "box")
                    pads = [c for (i, j), c in g.cells.items()
                            if x0 <= (g.xs[i] + g.xs[i + 1]) / 2 <= x1 and z0 <= (g.zs[j] + g.zs[j + 1]) / 2 <= z1]
                    need(all(c.kind != "pit" for c in pads), f"{where}: an exit pad over a pit", "box")
                    n = self.exit_number(e.get("to", "back"), where)
                    g.split((x0, x1), (z0, z1))
                    r.exits.append((x0, z0, x1, z1, n))
                    for (i, j), c in g.cells.items():
                        cx, cz = (g.xs[i] + g.xs[i + 1]) / 2, (g.zs[j] + g.zs[j + 1]) / 2
                        if x0 <= cx <= x1 and z0 <= cz <= z1:
                            c.exit = e.get("to", "back")
                            c.exit_n = n
                            if r.boxed:
                                c.floor = Look(None, EXIT_COLOUR)
            legend = r.desc.get("legend") or {}
            numbered = {}
            for (i, j), c in sorted(r.grid.cells.items(), key=lambda kv: (kv[0][1], kv[0][0])):
                if c.exit is not None and not hasattr(c, "exit_n"):
                    if c.brush not in numbered:
                        with guard("rooms", r.index, "legend", c.brush, topic="exit") as g:
                            numbered[c.brush] = self.exit_number(c.exit, f"{r.where}, cell {r.cell_name(i, j)}'s "
                                                                         "exit", "exit")
                        if g.failed:
                            numbered[c.brush] = 0
                    c.exit_n = numbered[c.brush]
                    if "look" not in legend.get(c.brush, {}):
                        c.floor = Look(None, EXIT_COLOUR)  # (an exit pad dark, as scene.py's, unless it has a look)

    # ------------------------------------------------------------------------------------- ways

    def outline(self, r):
        """The room's outline: [(axis, at, u0, u1, facing into the room, the cell)] of each cell edge with no cell
        of the room beyond it"""
        g = r.grid
        out = []
        for (i, j), c in g.cells.items():
            x0, z0, x1, z1 = g.box(i, j)
            if g.cell(i - 1, j) is None:
                out.append((0, x0, z0, z1, 1, (i, j)))
            if g.cell(i + 1, j) is None:
                out.append((0, x1, z0, z1, -1, (i, j)))
            if g.cell(i, j - 1) is None:
                out.append((2, z0, x0, x1, 1, (i, j)))
            if g.cell(i, j + 1) is None:
                out.append((2, z1, x0, x1, -1, (i, j)))
        return out

    def shared(self, a, b, gap):
        """Where rooms a and b meet: their outlines' edges on one plane, `gap` apart (0 touching; WAY_WALL for two box
        rooms joined by a door), facing away from each other: [(axis, plane, u0, u1, a's side's facing)], the plane
        the middle between them"""
        out, others = [], self.outline(b)
        for ax, at, u0, u1, fa, _ in self.outline(a):
            for bx, bt, v0, v1, fb, _ in others:
                if ax != bx or fa != -fb or abs((at - fa * gap) - bt) > EPS:
                    continue
                lo, hi = max(u0, v0), min(u1, v1)
                if hi - lo > EPS:
                    out.append((ax, at - fa * gap / 2, lo, hi, fa))
        # Joined into runs along each plane
        out.sort()
        runs = []
        for s in out:
            if runs and runs[-1][0] == s[0] and abs(runs[-1][1] - s[1]) < EPS and abs(runs[-1][3] - s[2]) < EPS \
                    and runs[-1][4] == s[4]:
                runs[-1] = (s[0], s[1], runs[-1][2], s[3], s[4])
            else:
                runs.append(s)
        return runs

    def read_ways(self):
        doors = self.desc.get("doors") or []
        need(isinstance(doors, list), f"scene {self.name!r}: its doors are a list", "doors")
        need(len(doors) <= scenekit.DOORS_MAX, f"scene {self.name!r}: more than {scenekit.DOORS_MAX} doors", "doors",
             "too-many-doors")
        for k, d in enumerate(doors):
            with guard("doors", k, topic="door") as g:
                way = self.way(k, d)
            if not g.failed:
                self.ways.append(way)

    def way(self, k, d):
        where = f"scene {self.name!r}, door {k}"
        need(isinstance(d, dict), f"{where}: a way is {{\"kind\", \"rooms\", ...}}", code="door-form")
        kind = d.get("kind", "door")
        need(kind != "hole", f"{where}: a hole down to a room below isn't drawn on the grid yet: join the rooms with "
                             "stairs and a way", "kind")
        need(kind in ("door", "shutter", "boss", "hall", "opening"),
             f"{where}: its kind is one of door, shutter, boss, hall, opening", "kind")
        names = d.get("rooms")
        need(isinstance(names, (list, tuple)) and len(names) == 2, f"{where}: its rooms are [behind, facing]",
             "rooms")
        a, b = self.room(names[0], where, ["rooms", 0]), self.room(names[1], where, ["rooms", 1])
        need(a is not b, f"{where}: joins a room to itself", "rooms")
        where = f"{where} (a {kind} from {a.name!r} to {b.name!r})"
        # Where they meet: touching, or (two box rooms joined by a door, scene.py's) WAY_WALL apart
        runs = self.shared(a, b, 0)
        gap = 0
        if not runs and a.boxed and b.boxed:
            runs, gap = self.shared(a, b, WAY_WALL), WAY_WALL
        need(runs, f"{where}: the two rooms don't meet: a way stands where their cells touch, along a wall of both"
                   + (f" (two box rooms joined by a door stand {WAY_WALL} apart)" if a.boxed and b.boxed else ""),
             "rooms", "door-apart")
        if kind in scenekit.DOORWAYS:
            wide, tall = scenekit.DOORWAYS[kind]
            need("wide" not in d and "tall" not in d, f"{where}: a {kind}'s gap is its model's, {wide} by {tall}",
                 "wide" if "wide" in d else "tall")
        else:
            wide, tall = d.get("wide", WAYS[kind][0]), d.get("tall", WAYS[kind][1])
            need(isinstance(wide, int) and 40 <= wide <= WAY_WIDE_MAX[kind],
                 f"{where}: its gap is 40 to {WAY_WIDE_MAX[kind]} wide (the game's loading zone's)", "wide")
            need(isinstance(tall, int) and WAY_TALL_MIN <= tall, f"{where}: its gap is at least {WAY_TALL_MIN} tall",
                 "tall")
        at = d.get("at")
        if at is None:
            run = max(runs, key=lambda s: s[3] - s[2])
            u = (run[2] + run[3]) / 2
        elif isinstance(at, (list, tuple)):
            x, z = _xz(at, f"{where}'s at", "at")
            run = min(runs, key=lambda s: abs((x if s[0] == 0 else z) - s[1]) +
                      max(0.0, s[2] - (z if s[0] == 0 else x), (z if s[0] == 0 else x) - s[3]))
            u = z if run[0] == 0 else x
        else:
            u = _num(at, f"{where}'s at", key="at")
            fits = [s for s in runs if s[2] <= u <= s[3]]
            need(fits, f"{where}: at {self.along(2 - runs[0][0], u):g} isn't on the rooms' shared wall", "at")
            run = fits[0]
        axis, plane, lo, hi, fa = run
        need(lo + wide / 2 + DOOR_MARGIN <= u <= hi - wide / 2 - DOOR_MARGIN,
             f"{where}: its middle ({self.along(2 - axis, u):g}) is too near the end of the rooms' shared wall "
             f"({self.along(2 - axis, lo):g} to {self.along(2 - axis, hi):g}): a {wide}-wide gap needs {DOOR_MARGIN} of "
             "wall beyond it either side", "at")
        # The rooms' walls on its plane (a box room's side grown to it: scene.py's rooms stood WAY_WALL apart), then
        # its floor: flat and one height on both sides, DOOR_FLOOR out from its wall (a's cells on its walls' facing
        # side of the plane, b's on the other)
        if gap:
            for room, side in ((a, fa), (b, -fa)):
                self.grow(room, axis, plane + side * gap / 2, plane)
        heights = set()
        for room, side in ((a, fa), (b, -fa)):
            g = room.grid
            for t in range(1, DOOR_FLOOR + 1, 5):
                for s in (-wide / 2, 0.0, wide / 2):
                    x, z = (plane + side * t, u + s) if axis == 0 else (u + s, plane + side * t)
                    at_ = g.find(x, z)
                    c = g.cells.get(at_) if at_ else None
                    cell = f"room {room.name!r}, cell {at_}"
                    need(c is not None, f"{where}: no floor of room {room.name!r} {t} units out from it", "at",
                         "door-floor")
                    need(c.kind == "floor", f"{where}: {cell} beside it is a {c.kind}: a way's floor is flat, "
                                            f"{DOOR_FLOOR} out from it on both sides", "at", "door-floor")
                    need(c.water is None and c.exit is None, f"{where}: {cell} beside it has water or an exit: a "
                                                             f"way's floor is dry, {DOOR_FLOOR} out on both sides",
                         "at", "door-floor")
                    heights.add(round(c.y))
        need(len(heights) == 1, f"{where}: the floors either side of it aren't one height ({sorted(heights)})",
             "rooms", "door-floors")
        y = heights.pop()
        for room in (a, b):
            need(room.top - y >= tall + DOOR_MARGIN, f"{where}: room {room.name!r}'s walls stop "
                                                     f"{room.top - y:g} over its floor: its gap is {tall} tall, and "
                                                     f"{DOOR_MARGIN} of wall above it", "rooms", "door-tall")
        # Facing the second room
        if axis == 0:
            yaw = 90 if fa < 0 else 270  # (a's wall faces -x: a is west of the plane, b east)
        else:
            yaw = 0 if fa < 0 else 180
        lock = d.get("lock")
        if lock == "clear":
            need(kind == "shutter", f"{where}: only a shutter is locked to the clear", "lock")
        elif isinstance(lock, dict) and set(lock) == {"switch"}:
            need(kind == "shutter", f"{where}: only a shutter is locked to a switch flag", "lock")
            lock = lock["switch"]
            need(isinstance(lock, int) and not isinstance(lock, bool) and 0 <= lock <= 0x7F,
                 f"{where}: a lock's switch flag is 0 to 127", ["lock", "switch"])
        elif isinstance(lock, dict) and set(lock) == {"key"}:
            need(kind in scenekit.KEY_LOCKS, f"{where}: a lock by a key is a door's, a shutter's or a boss door's",
                 "lock")
            need(scenekit.key_lock(lock) is not None, f"{where}: a key lock's switch flag (what keeps it open once "
                                                      "unlocked) is 0 to 127", ["lock", "key"])
            lock = {"key": lock["key"]}
        else:
            need(lock is None, f"{where}: a lock is \"clear\", {{\"switch\": n}} or {{\"key\": n}}", "lock")
        need(kind != "boss" or isinstance(lock, dict), f"{where}: a boss door is always locked: {{\"key\": n}}",
             "lock")
        w = Way(k, kind, a, b, axis, plane, u, y, wide, tall, yaw, lock)
        for room in (a, b):
            room.holes.append((axis, plane, u - wide / 2, u + wide / 2, y, y + tall))
        return w

    def grow(self, room, axis, old, new):
        """A box room's side at `old` moved out to `new` (its cells there with it)"""
        g = room.grid
        lines = g.xs if axis == 0 else g.zs
        for k, v in enumerate(lines):
            if abs(v - old) < EPS:
                lines[k] = new

    def check_touching(self):
        """Two rooms whose cells overlap, or touch with no way on that wall, or whose walls face away from each other
        closer than Link's push: their walls would stand back to back (the game pushes him through them:
        scenekit.LINK_PUSH). A way's wall is the kit's to stand apart (scenekit.Scene.stood). Said at the second
        room's path"""
        push = int(scenekit.LINK_PUSH)
        outlines = {r.index: self.outline(r) for r in self.rooms}
        for i, a in enumerate(self.rooms):
            for b in self.rooms[i + 1:]:
                with guard("rooms", b.index, topic="room"):
                    self.apart(a, b, outlines, push)

    def apart(self, a, b, outlines, push):
        key = "box" if b.boxed else "cells"
        ga, gb = a.grid, b.grid
        if a.y >= b.top + push or b.y >= a.top + push:
            return  # (one over the other: no wall of theirs is behind the other's)
        if ga.xs[0] < gb.xs[-1] and gb.xs[0] < ga.xs[-1] and ga.zs[0] < gb.zs[-1] and gb.zs[0] < ga.zs[-1] and \
                a.y < b.top and b.y < a.top:
            for (i, j) in gb.cells:
                x0, z0, x1, z1 = gb.box(i, j)
                found = ga.find((x0 + x1) / 2, (z0 + z1) / 2)
                need(found is None or found not in ga.cells, f"scene {self.name!r}: rooms {a.name!r} and {b.name!r} "
                                                             f"overlap (room {b.name!r}'s cell {b.cell_name(i, j)})",
                     b.cell_key(i, j) if not b.boxed else key, "room-overlap")
        for ax, at, u0, u1, fa, cell in outlines[a.index]:
            for bx, bt, v0, v1, fb, _ in outlines[b.index]:
                if ax != bx or fa != -fb or min(u1, v1) - max(u0, v0) <= EPS:
                    continue
                gap = (at - bt) * fa  # (b's wall behind a's: a's wall faces into a, away from b)
                if not -EPS < gap < push + 1:
                    continue
                axis = "x" if ax == 0 else "z"
                if gap < EPS:
                    if any(w.axis == ax and abs(w.at - at) < EPS and {w.a.index, w.b.index} == {a.index, b.index}
                           for w in self.ways):
                        continue
                    raise MakerError(f"scene {self.name!r}: rooms {a.name!r} and {b.name!r} touch along the wall at "
                                     f"{axis} = {self.along(ax, at):g} (room {a.name!r}'s cell {a.cell_name(*cell)}) "
                                     "with no way there: leave a cell between them, or join them there", key,
                                     "room-touch")
                if a.boxed and b.boxed and abs(gap - WAY_WALL) < EPS:
                    continue
                raise MakerError(f"scene {self.name!r}: rooms {a.name!r} and {b.name!r} stand {gap:g} apart by room "
                                 f"{a.name!r}'s cell {a.cell_name(*cell)} ({axis} = {self.along(ax, at):g}): 0 or "
                                 f"under {push + 1} the game pushes Link through their walls (rooms joined by a door "
                                 f"stand {WAY_WALL} apart)", key, "room-gap")

    # ------------------------------------------------------------------------------------- the faces

    def faces(self, r):
        """Room r's faces: (model parts, collision parts, water boxes)"""
        g, f = r.grid, Faces()
        pit_y = r.pit_y = r.lowest() - PIT_DEPTH

        def bottom(c, x, z):
            return pit_y if c.kind == "pit" else c.height(x, z)

        for (i, j), c in g.cells.items():
            high = max(c.rise[4], c.rise[5]) if c.rise else c.y
            need(c.kind == "pit" or high <= r.top - HEADROOM, f"{r.where}, cell {r.cell_name(i, j)}: its floor at "
                                                              f"{high - r.y:g} is within {HEADROOM} of the room's top "
                                                              f"({r.h:g}): raise its height", "height", "headroom")
        # Floors: flat ones merged, the model's by height and look, the collision's by height, surface and exit
        for drawn in (True, False):
            for i0, j0, i1, j1, key in _rects(g, lambda c, i, j: (("flat", c.y, c.floor.key() if drawn else
                                                                    (c.surface, getattr(c, "exit_n", 0))))
                                               if c.kind == "floor" else ("pit",) if c.kind == "pit" else None):
                x0, x1, z0, z1 = g.xs[i0], g.xs[i1 + 1], g.zs[j0], g.zs[j1 + 1]
                c = g.cells[(i0, j0)]
                y = pit_y if key[0] == "pit" else c.y
                face = _face([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], (0, 1, 0))
                f.add(face, c.floor if drawn else None, None if drawn else c.surface, getattr(c, "exit_n", 0))
        # Ramps: each cell a quad (planar); a flight's steps drawn over its run
        flights = {}
        for (i, j), c in g.cells.items():
            if c.kind not in ("slope", "stairs"):
                continue
            x0, z0, x1, z1 = g.box(i, j)
            pts = [(x, c.height(x, z), z) for x, z in ((x0, z0), (x1, z0), (x1, z1), (x0, z1))]
            face = _face(pts, (0, 1, 0))
            f.add(face, c.floor if c.kind == "slope" else None, c.surface, getattr(c, "exit_n", 0))
            if c.kind == "stairs":
                flights.setdefault((c.rise, c.floor.key(), c.wall.key()), []).append((i, j, c))
        for (rise, _, _), cells in flights.items():
            self.steps(f, g, rise, cells)
        # Sides: between two cells of the room (a cliff, faced toward the lower) and round its outline (a wall)
        records = []
        nx, nz = len(g.xs) - 1, len(g.zs) - 1
        for i in range(nx + 1):
            for j in range(nz):
                self.side(records, g, r, 0, g.xs[i], g.zs[j], g.zs[j + 1], g.cell(i - 1, j), g.cell(i, j), bottom)
        for j in range(nz + 1):
            for i in range(nx):
                self.side(records, g, r, 2, g.zs[j], g.xs[i], g.xs[i + 1], g.cell(i, j - 1), g.cell(i, j), bottom)
        for rec in self.merged(records):
            for piece in self.holed(r, rec):
                axis, at, u0, u1, b0, b1, t0, t1, facing, look, kind = piece
                for face in _vertical(axis, at, u0, u1, b0, b1, t0, t1, facing):
                    f.add(face, look, "climbable" if kind == "climb" else "stone")
        # The walls a fight of the game's own has round it (fights.py's "walls"), from the lowest floor to the top
        for (x0, z0), (x1, z1), (nx, nz) in (w for row in self.fights_of(r) for w in row.get("walls", ())):
            low = r.lowest()
            f.add(_face([(x0, low, z0), (x1, low, z1), (x1, r.top, z1), (x0, r.top, z0)], (nx, 0, nz)), r.looks["wall"],
                  "stone")
        # The ceiling
        if r.ceiling:
            ceiling = r.looks["ceiling"]
            for i0, j0, i1, j1, _ in _rects(g, lambda c, i, j: 1):
                x0, x1, z0, z1 = g.xs[i0], g.xs[i1 + 1], g.zs[j0], g.zs[j1 + 1]
                f.add(_face([(x0, r.top, z0), (x1, r.top, z0), (x1, r.top, z1), (x0, r.top, z1)], (0, -1, 0)),
                      ceiling, "stone")
        # Water: its boxes and its surface
        water = []
        # A fight's own pool (fights.py's "pool"): one water, its scene's first, whose surface its boss draws and drains
        pool, levels = next((row["pool"] for row in self.fights_of(r) if "pool" in row), None), []
        for i0, j0, i1, j1, level in _rects(g, lambda c, i, j: c.water):
            x0, x1, z0, z1 = g.xs[i0], g.xs[i1 + 1], g.zs[j0], g.zs[j1 + 1]
            for ii in range(i0, i1 + 1):
                for jj in range(j0, j1 + 1):
                    c = g.cells[(ii, jj)]
                    deep = level - max(c.height(x, z) for x in g.xs[ii:ii + 2] for z in g.zs[jj:jj + 2])
                    need(deep > 0, f"{r.where}, cell {r.cell_name(ii, jj)}: its water's surface ({level - r.y:g}) is "
                                   "under its floor", ["legend", c.brush, "water"], "water-under")
            if pool and pool[0] <= x0 and x1 <= pool[2] and pool[1] <= z0 and z1 <= pool[3]:
                levels.append(level)
                continue
            surface = _face([(x0, level, z0), (x1, level, z0), (x1, level, z1), (x0, level, z1)], (0, 1, 0))
            f.add(surface, scenekit.Scroll("water", WATER, (2, 3), 160), None)
            water.append(scenekit.Water(round(level), (round(x0), round(z0)), (round(x1), round(z1)), r.index))
        if pool:
            need(levels, f"{r.where}: the boss who fights in it lives in the water of its pool: give it some", "cells",
                 "fight-pool")
            self.water.append(scenekit.Water(round(levels[0]), pool[:2], pool[2:], r.index))
        wet = {k for k, c in g.cells.items() if c.water is not None}
        bodies = []
        for start in sorted(wet):
            if any(start in b for b in bodies):
                continue
            body, todo = set(), [start]
            while todo:
                i, j = todo.pop()
                if (i, j) not in body:
                    body.add((i, j))
                    todo += [n for n in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)) if n in wet]
            bodies.append(body)
            level = g.cells[start].water
            lows = [(c.y if c.flat() else min(c.rise[4], c.rise[5])) for i, j in body
                    for c in (g.cells.get(n) for n in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)))
                    if c is not None and c.water is None and c.kind != "pit"]
            need(any(h - level <= CLIMB_OUT for h in lows),
                 f"{r.where}, cell {r.cell_name(*start)}: its water has no way out: Link swimming climbs out onto a "
                 f"floor at most {CLIMB_OUT} over its surface ({level - r.y:g}), and none beside it is that low",
                 ["legend", g.cells[start].brush, "water"], "water-no-way-out")
        # Pieces
        for k, p in enumerate(r.desc.get("pieces") or []):
            with guard("pieces", k, topic="piece"):
                self.piece(f, r, k, p)
        for row in self.fights_of(r):
            if "mini" in row:  # (its room once more, small: where Link's a giant)
                f.again(*row["mini"])
        model, collision = f.parts()
        return model, collision, water

    @staticmethod
    def fights_of(r):
        """The fights of the game's put in room `r` (fights.py's rows): its scene stands where they're fought (moved.py)"""
        put = r.desc.get("put")
        names = [item.get("fight") for item in (put if isinstance(put, list) else []) if isinstance(item, dict)]
        return [fights.FIGHTS[name] for name in names if isinstance(name, str) and name in fights.FIGHTS]

    def steps(self, f, g, rise, cells):
        """A flight's steps drawn over its cells (its ramp is the collision): treads and risers, about STEP_RISE each"""
        axis, sign, t0, t1, y0, y1 = rise
        n = max(1, int(round(abs(y1 - y0) / STEP_RISE)))
        look, wall = cells[0][2].floor, cells[0][2].wall
        # Its width: the cells' span across it
        if axis == 0:
            a0 = min(g.zs[j] for i, j, _ in cells)
            a1 = max(g.zs[j + 1] for i, j, _ in cells)
        else:
            a0 = min(g.xs[i] for i, j, _ in cells)
            a1 = max(g.xs[i + 1] for i, j, _ in cells)
        lo, hi = (y0, y1) if y1 > y0 else (y1, y0)
        up = sign if y1 > y0 else -sign  # (the way the steps rise along the axis)
        for k in range(n):
            # Step k: from the low end, its tread at lo + (k + 1) * rise
            ta = t0 + (t1 - t0) * k / n if up > 0 else t1 - (t1 - t0) * k / n
            tb = t0 + (t1 - t0) * (k + 1) / n if up > 0 else t1 - (t1 - t0) * (k + 1) / n
            y = lo + (hi - lo) * (k + 1) / n
            ylo = lo + (hi - lo) * k / n
            if axis == 0:
                tread = [(ta, y, a0), (tb, y, a0), (tb, y, a1), (ta, y, a1)]
                riser = [(ta, ylo, a0), (ta, ylo, a1), (ta, y, a1), (ta, y, a0)]
                normal = (-up, 0, 0)
            else:
                tread = [(a0, y, ta), (a1, y, ta), (a1, y, tb), (a0, y, tb)]
                riser = [(a0, ylo, ta), (a1, ylo, ta), (a1, y, ta), (a0, y, ta)]
                normal = (0, 0, -up)
            f.add(_face(tread, (0, 1, 0)), look, None)
            f.add(_face(riser, normal), wall, None)

    def side(self, records, g, r, axis, at, u0, u1, ca, cb, bottom):
        """The faces on one cell edge (plane `at` along `axis`, from u0 to u1): ca on its low side, cb on its high"""
        if ca is None and cb is None:
            return

        def h(c, u):
            return bottom(c, at, u) if axis == 0 else bottom(c, u, at)

        if ca is None or cb is None:
            c = cb if ca is None else ca
            facing = 1 if ca is None else -1
            b0, b1 = h(c, u0), h(c, u1)
            if c.kind == "stairs":
                b0 = b1 = min(c.rise[4], c.rise[5])
            records.append((axis, at, u0, u1, b0, b1, r.top, r.top, facing, c.wall, "wall"))
            return
        a0, a1, bb0, bb1 = h(ca, u0), h(ca, u1), h(cb, u0), h(cb, u1)
        if abs(a0 - bb0) < EPS and abs(a1 - bb1) < EPS:
            return
        # The higher side's face, facing the lower (either way where they cross)
        for hi, lo, c_hi, facing in (((a0, a1), (bb0, bb1), ca, 1), ((bb0, bb1), (a0, a1), cb, -1)):
            if hi[0] > lo[0] + EPS or hi[1] > lo[1] + EPS:
                kind = "climb" if c_hi.climb else "cliff"
                records.append((axis, at, u0, u1, lo[0], lo[1], hi[0], hi[1], facing, c_hi.wall, kind))

    def merged(self, records):
        """Flat faces on one plane, of one look and kind, next to each other, joined (at most MERGE_MAX long)"""
        flat = [rec for rec in records if abs(rec[4] - rec[5]) < EPS and abs(rec[6] - rec[7]) < EPS]
        other = [rec for rec in records if rec not in flat]
        flat.sort(key=lambda rec: (rec[0], rec[1], rec[8], rec[4], rec[6], repr(rec[9].key()), rec[10], rec[2]))
        out = []
        for rec in flat:
            if out:
                p = out[-1]
                if p[0] == rec[0] and abs(p[1] - rec[1]) < EPS and p[8] == rec[8] and abs(p[4] - rec[4]) < EPS and \
                        abs(p[6] - rec[6]) < EPS and p[9].key() == rec[9].key() and p[10] == rec[10] and \
                        abs(p[3] - rec[2]) < EPS and rec[3] - p[2] <= MERGE_MAX:
                    out[-1] = p[:3] + (rec[3],) + p[4:]
                    continue
            out.append(rec)
        return out + other

    def holed(self, r, rec):
        """A face with the room's doorways on its plane cut out of it"""
        pieces = [rec]
        for axis, at, h0, h1, y0, y1 in r.holes:
            nxt = []
            for p in pieces:
                if p[0] != axis or abs(p[1] - at) > EPS or p[3] <= h0 + EPS or p[2] >= h1 - EPS:
                    nxt.append(p)
                    continue
                need(abs(p[4] - p[5]) < EPS and abs(p[6] - p[7]) < EPS and p[10] == "wall",
                     f"{r.where}: a way's doorway at {'x' if axis == 0 else 'z'} = {self.along(axis, at):g} meets a "
                     "cliff or a ramp",
                     "cells" if not r.boxed else "box", "door-cliff")
                bottom, top = p[4], p[6]
                if p[2] < h0:
                    nxt.append(p[:3] + (h0,) + p[4:])
                if p[3] > h1:
                    nxt.append(p[:2] + (h1,) + p[3:])
                lo, hi = max(p[2], h0), min(p[3], h1)
                if top > y1 + EPS:
                    nxt.append(p[:2] + (lo, hi, y1, y1, top, top) + p[8:])
                if bottom < y0 - EPS:
                    nxt.append(p[:2] + (lo, hi, bottom, bottom, y0, y0) + p[8:])
            pieces = nxt
        return pieces

    def piece(self, f, r, k, p):
        where = f"{r.where}, piece {k}"
        need(isinstance(p, dict) and p.get("piece") in PIECE_SIZES,
             f"{where}: a piece is {{\"piece\": one of {', '.join(PIECE_SIZES)}, ...}}", "piece")
        kind = p["piece"]
        sizes = {}
        for name, (default, lo, hi) in PIECE_SIZES[kind].items():
            sizes[name] = _num(p.get(name, default), f"{where}'s {name}", lo, hi, name)
        known = set(PIECE_SIZES[kind]) | {"piece", "cell", "at", "yaw", "look", "seed"} | \
            ({"second"} if kind in setpieces.SECOND else set())
        need(set(p) <= known, f"{where}: a {kind} has no {(sorted(set(p) - known) or [''])[0]!r}",
             (sorted(set(p) - known) or [None])[0], "piece-key")
        if "cell" in p:
            x, y, z = r.spot(p["cell"], where)
        else:
            x, z = _xz(p.get("at"), f"{where}'s at (or its cell)", "at")
            y = r.floor_at(x, z)
            need(y is not None, f"{where}: no floor at {self.told(x, z)}", "at")
        at = r.grid.find(x, z)
        c = r.grid.cells.get(at)
        need(c is not None and c.kind == "floor" and c.water is None and c.exit is None,
             f"{where}: it stands on a flat, dry cell with no exit (cell {r.cell_name(*at) if at else None})",
             "cell" if "cell" in p else "at", "piece-floor")
        for w in self.ways:
            if r in (w.a, w.b):
                wx, _, wz = w.pos()
                need(math.hypot(x - wx, z - wz) >= w.wide / 2 + 60, f"{where}: it stands in way {w.k}'s way (keep it "
                                                                    f"{w.wide // 2 + 60} from its middle)",
                     "cell" if "cell" in p else "at", "piece-in-way")
        yaw = _num(p.get("yaw", 0), f"{where}'s yaw", -360, 360, "yaw")
        seed = p.get("seed", k)
        need(isinstance(seed, int), f"{where}: its seed is a whole number", "seed")
        *parts, hull = piece_faces(kind, sizes, seed)
        for model, look in zip(parts, piece_looks(kind, p, r.looks["wall"], where)):
            for face in modelkit.placed(model, x, y, z, yaw):
                f.add(_face(face, modelkit.face_normal_f(face)), look, None)
        hull = modelkit.placed(hull, x, y, z, yaw)
        for face in hull:
            for px, _, pz in face:
                need(r.inside(px, pz), f"{where}: it reaches past the room's floor at {self.told(px, pz)}: move it "
                                       "in, or make it smaller", "cell" if "cell" in p else "at", "piece-outside")
            f.add(_face(face, modelkit.face_normal_f(face)), None, "stone")

    # ------------------------------------------------------------------------------------- spawns and things

    def read_spawns(self):
        spawns = self.desc.get("spawns") or []
        need(isinstance(spawns, list) and 1 <= len(spawns) <= self.spawns_max,
             f"scene {self.name!r}: 1 to {self.spawns_max} spawns (where Link comes in)", "spawns", "spawns-count")
        for k, s in enumerate(spawns):
            with guard("spawns", k, topic="spawn"):
                self.spawns.append(self.spawn(k, s))

    def spawn(self, k, s):
        where = f"scene {self.name!r}, spawn {k}"
        need(isinstance(s, dict), f"{where}: a spawn is {{\"room\", \"cell\" or \"pos\", \"yaw\"}}",
             code="spawn-form")
        r = self.room(s.get("room", 0), where, "room")
        if "cell" in s:
            x, y, z = r.spot(s["cell"], where)
        else:
            pos = s.get("pos")
            need(isinstance(pos, (list, tuple)) and len(pos) == 3, f"{where}: its pos is [x, y, z] (or its cell)",
                 "pos")
            x, z = round(_num(pos[0], where, key="pos")), round(_num(pos[2], where, key="pos"))
            need(r.inside(x, z, SPAWN_MARGIN), f"{where}: it's outside room {r.name!r}'s floor (keep it "
                                               f"{SPAWN_MARGIN} inside its walls, off a pit)", "pos", "pos-outside")
            y = round(r.floor_at(x, z))
        at_ = r.grid.find(x, z)
        need(getattr(r.grid.cells[at_], "exit_n", 0) == 0, f"{where}: it stands on an exit pad",
             "cell" if "cell" in s else "pos", "spawn-on-exit")
        mode = s.get("mode", "walk")
        need(mode in SPAWN_MODES, f"{where}: its mode is one of {', '.join(SPAWN_MODES)}", "mode")
        name = s.get("name")
        need(name is None or (isinstance(name, str) and re.fullmatch(r"[A-Z][A-Z0-9_]*", name)),
             f"{where}: its name is upper case", "name")
        return scenekit.Spawn((x, y, z), yaw=int(_num(s.get("yaw", 0), where, -360, 360, "yaw")), room=r.index,
                              mode=SPAWN_MODES[mode], name=name)

    def walks_in(self, s, collision):
        """Whether Link can come in by spawn `s` as it says: a floor all the way he goes on by himself (WALK_IN), no pit,
        no way out, no wall and no piece of its room's (`collision`: its faces) across it"""
        far, r = WALK_IN.get(s.mode, 0), self.rooms[s.room]
        ax, az = math.sin(math.radians(s.yaw)), math.cos(math.radians(s.yaw))
        way, y = [], s.pos[1]
        for d in range(0, far + 1, WALK_STEP):
            x, z = s.pos[0] + ax * d, s.pos[2] + az * d
            c = r.grid.cells.get(r.grid.find(x, z)) if r.inside(x, z) else None
            if c is None or getattr(c, "exit_n", 0) or c.height(x, z) > y + WALK_RISE:
                return False
            y = c.height(x, z)
            way.append((x, y, z))
        return not any(_crossed(face, way, WALK_RISE + 1) for part in (collision if far else ()) for face in part[1])

    def read_things(self):
        for r in self.rooms:
            things = r.desc.get("put") or []
            with guard("rooms", r.index, topic="room") as g:
                need(isinstance(things, list), f"{r.where}: what's put in it is a list", "put", "put-form")
            if g.failed:
                continue
            for k, item in enumerate(things):
                kind = item.get("kind") if isinstance(item, dict) else None
                with guard("rooms", r.index, "put", k, topic=kind if isinstance(kind, str) else "put"):
                    self.thing(r, item, f"{r.where}, its put {k}")

    def thing(self, r, item, where):
        """What the put hook makes of a thing put in room r: [(actor, pos, rot, params, object)], each maybe with a
        sixth, a dict of the Place's own ({"half_days": n, "raw": "z", "cs": [scenekit.Cutscene's keywords, ...]})"""
        need(isinstance(item, dict), f"{where}: a thing is {{\"kind\", \"pos\" or \"cell\", ...}}", code="put-form")
        item = r.placed(item, where)
        for got in self.put_hook(self, r, item, where) or ():
            actor, place_pos, rot, params, obj = got[:5]
            entry = got[5] if len(got) > 5 else {}
            x, _, z = place_pos
            # (a "thing" or a "prop" may hang over a pit, by its pos: a platform that carries Link across, a crystal)
            over = item.get("kind") in ("thing", "prop")
            need(r.inside(x, z, pits=over), f"{where}: at {self.told(x, z)} it's outside room {r.name!r}'s floor", "pos",
                 "pos-outside")
            r.places.append(scenekit.Place(actor, tuple(int(round(v)) for v in place_pos),
                                           tuple(int(round(v)) for v in rot), params,
                                           half_days=entry.get("half_days", 0), raw=entry.get("raw", ""),
                                           cs=tuple(scenekit.Cutscene(**c) for c in entry.get("cs", ()))))
            for o in [obj] + list(entry.get("objects", [])):
                if o and o not in r.objects:
                    r.objects.append(o)

    # ------------------------------------------------------------------------------------- all of it

    def make(self, check=True):
        """The scene read, its problems each said where it is (a check goes on past them: makerkit/base.py), then made
        and checked by the kit's checks unless `check` is false. A scene with problems isn't made (Quiet)"""
        rep = report()
        errors = len(rep.errors) if rep is not None else 0
        with guard(topic="scene"):
            self.read_exits()
        with guard(topic="scene"):
            self.read_ways()
        with guard(topic="scene"):
            self.check_touching()
        with guard(topic="spawn"):
            self.read_spawns()
        self.read_things()
        faces = {}
        for r in self.rooms:
            with guard("rooms", r.index, topic="room"):
                faces[r.index] = self.faces(r)
        if self.bad or (rep is not None and len(rep.errors) > errors):
            raise Quiet(f"scene {self.name!r}: it has problems, said where they are")
        for s in self.spawns:
            if not self.walks_in(s, faces[s.room][1]):
                s.mode = SPAWN_MODES["stand"]
        rooms = []
        for r in self.rooms:  # (a fight's pool is in it already, first)
            model, collision, water = faces[r.index]
            self.water += water
            r.model, r.collision = model, collision
            room = scenekit.Room(model, collision, places=r.places, objects=r.objects, kind=r.kind,
                                 time_speed=self.time_speed, camera=self.cameras.get(r.kind_name))
            r.room = room
            rooms.append(room)
        doors = [scenekit.Door(w.kind, w.pos(), w.yaw, (w.a.index, w.b.index), lock=w.lock) for w in self.ways]
        exits = self.exits or [scenekit.WAY_BACK]
        keep = "GAMEPLAY_DANGEON_KEEP" if self.kind == "dungeon" else None
        self.scene = scenekit.Scene(
            about=str(self.desc.get("about", self.name)), rooms=rooms, spawns=self.spawns, exits=exits,
            music=self.music, keep=keep, doors=doors, water=self.water, outdoor=self.outdoor,
            entrances=self.entrances, paths=[scenekit.ScenePath(p) for p in self.paths])
        if check:
            self.check()
        return self

    def check(self):
        """scenekit's checks (Scene.check, and its ways' walls: doorway_errors, way_wall_errors), as the project's
        error: at the room's path when the kit names one room (the scene's otherwise), its rooms and ways by the
        project's names"""
        try:
            self.col = self.scene.check(self.name)
            errors = self.scene.doorway_errors() + self.scene.way_wall_errors()
        except ValueError as e:
            errors = [str(e)]
        if errors:
            text = "; ".join(errors)
            rooms = {int(n) for n in re.findall(r"\broom (\d+)", text) if int(n) < len(self.rooms)}
            key = ["rooms", rooms.pop()] if len(rooms) == 1 else None
            raise MakerError(self.said(text), key, "kit-refuses")

    def said(self, text):
        """scenekit's words with the project's names for its rooms and ways"""
        text = re.sub(r"\broom (\d+)", lambda m: f"room {self.rooms[int(m.group(1))].name!r}"
                      if int(m.group(1)) < len(self.rooms) else m.group(0), text)
        text = re.sub(r"\bway (\d+) \(a (\w+) at \([^)]*\)\)", lambda m: f"door {m.group(1)} (a {m.group(2)})", text)
        return f"scene {self.name!r}: the kit refuses it: {text.split(': ', 1)[-1]}"

    def measure(self):
        """Each room's numbers: its model's vertices and triangles (as drawn: its walls stood apart at its ways), its
        collision's polygons and vertices; and the scene's collision's"""
        out = []
        for r in self.rooms:
            model = self.scene.room_model(r.index)
            faces = [face for part in model if isinstance(part[1], (list, tuple)) for face in part[1]]
            verts = {tuple(p) for face in faces for p in face}
            tris = sum(len(face) - 2 for face in faces)
            col = modelkit.collision("m", self.scene.room_parts(r.index), "NULL", scenekit.STATIC_POLYS_MAX, "")
            out.append({"room": r.name, "model_vertices": len(verts), "model_triangles": tris,
                        "collision_polys": col.polys, "collision_vertices": col.vertices,
                        "places": len(r.places), "objects": len(self.scene.room_objects(r.index))})
        return out


def put_actor(tr, room, item, where):
    """The put hook's default: {"kind": "actor", "actor": "ACTOR_X", "params": n, "object": "OBJECT_X", "pos": [...],
    "yaw": deg}: [(actor, pos, rot, params, object)]"""
    need(item.get("kind") == "actor", f"{where}: kind {item.get('kind')!r} needs the runtime's parts (only \"actor\" "
                                      "is taken here)", "kind", "kind-unknown")
    actor = item.get("actor")
    need(isinstance(actor, (str, int)) and actor, f"{where}: an actor names its \"actor\" (ACTOR_X)", "actor")
    params = item.get("params", 0)
    need(isinstance(params, (int, str)), f"{where}: its params are a number", "params")
    obj = item.get("object")
    if obj in ("GAMEPLAY_KEEP", "GAMEPLAY_FIELD_KEEP", "GAMEPLAY_DANGEON_KEEP"):
        obj = None
    return [(actor, item["pos"], (0, int(item.get("yaw", 0)), 0), params, obj)]


def exit_to(to, where, key=None):
    """The default exit_to: "back", a game entrance's name, or {"game": NAME, "spawn": n} (a project's way to one):
    scenekit's exit. A project's own scenes are makerkit's to name (its writer's hook, makerkit/scene.py)"""
    if to in (None, "back"):
        return scenekit.WAY_BACK
    if isinstance(to, str) and re.fullmatch(r"[A-Z][A-Z0-9_]*", to):
        return scenekit.entrance(to, 0)
    if isinstance(to, dict) and isinstance(to.get("game"), str):
        spawn = to.get("spawn", 0)
        need(isinstance(spawn, int) and 0 <= spawn < SPAWNS_MAX, f"{where}: its spawn is 0 to {SPAWNS_MAX - 1}",
             _keys(key, "spawn"))
        return scenekit.entrance(to["game"], spawn)
    raise MakerError(f"{where}: it leads \"back\", to a game entrance by name (SOUTH_CLOCK_TOWN) or to "
                     "{\"game\": NAME, \"spawn\": n}", key, "entrance-form")


def translate(desc, put=None, exits=None, check=True, music=None, cameras=None, entrances=0,
              spawns_max=scenekit.SPAWNS_MAX):
    """A project's scene as a scenekit Scene (Translation.scene), its rooms on a grid (or box rooms), checked by the
    kit's checks unless `check` is false. put(translation, room, item, where) -> [(actor, pos, rot, params, object)]
    (each maybe with a sixth, {"half_days": n, "raw": "z"}: Translation.thing) makes each thing put in a room
    (put_actor by default); exits(to, where, key) -> scenekit's exit (exit_to by default). makerkit's own scenes give
    their music (a song's number or NA_BGM_ name: the scene's "music" by default), their rooms' cameras ({a room's
    kind: a CAM_SET_*}; each kind's own by default: scenekit.ROOM_CAMERAS), how many entrances they have
    (scenekit.Scene's `entrances`) and how many spawns they take. Its problems are said where each is
    (makerkit/base.py: inside a check, it goes on past them, and a scene with any isn't made: Quiet)"""
    tr = Translation(desc, put or put_actor, exits or exit_to, spawns_max)
    if music is not None:
        tr.music = music
    tr.cameras, tr.entrances = cameras or {}, entrances
    return tr.make(check)


