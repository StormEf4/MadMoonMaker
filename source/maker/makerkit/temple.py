"""
The game's temples as templates (maker/README.md, "The game's temples"): a temple read from the maker's own ROM and
built again as an ordinary project, of nothing but what a maker has: rooms on a grid with heights, slopes and water,
the maker's doors and locks, chests, switches, torches, blocks, creatures and a boss. So every wall can be painted
over, every chest changed, and the whole of it checked, built and played like a dungeon made by hand.

  temples(S)      {"temples": [{"id", "name"}]}: the temples there are (names the runtime's manifest's; needs no ROM)
  temple(S, id)   {"id", "name", "project": the project, "notes": what was changed on the way (words), "ms"}

S is the editor's worker's state, as gameroom.py's. Nothing of a temple is in this file: TEMPLES names its scenes, its
songs and the looks it's given, and every room, door, chest and creature is read from the ROM as it's asked for. The
project it makes is the maker's own, on their computer: never kept in the repository or the site.

How a scene is built again (Dungeon):

1. Each room's floors (gameroom.room's triangles) are sampled on one lattice for the whole scene, CELL units a cell and
   heights in steps of STEP; floors a step apart join into patches (Room.patches). A room whose patches lie over one
   another (a walkway round a pool, a tower) is parted into floors, each a room of its own (Room.floors), since a grid
   has one height a cell.
2. The ways between rooms: each of the game's doors is set on the lattice's nearest line, with flat floor either side
   (Way). The game's spiral stairs, its holes in a floor, and a door whose two rooms can't stand side by side are pairs
   of stair pads (Link): an exit pad here, a spawn there. A group of rooms that only stairs join is moved clear of the
   others.
3. Where rooms would overlap or touch, the walls between them are made (Dungeon.part).
4. Every room is made walkable from its first way to each of the others and to what matters in it (Floor.carve): the
   game's lifts, flowers, hookshot posts and forms are the plain Link's steps, cut or built a slope at a time where the
   room has none. What can't be reached so gets stairs.
5. What's in the rooms is put in as the maker's own kinds (Dungeon.furnish), each on a dry flat cell Link can reach,
   none in the only way through.
6. It's played on paper (Dungeon.solve): every lock and hidden chest must be openable with what's found before it, in
   any order the small keys are used; one that isn't is opened, and the notes say so. So every temple can be finished.
"""

import hashlib
import heapq
import math
import time

from . import game_textures, gameroom, ootroom, skins
from .base import need
from .fighters import FIGHTERS
from .parts import puzzles
from .runtime import Runtime

APP_CALLS = ("temples", "temple")

CELL = 60           # A cell's side: the game's temples are laid out in 30s
STEP = 15           # Heights are multiples of this
HOP = 45            # Link hops up this much without stopping (and down): two cells this far apart are joined
RISE = 30           # What a way cut for him rises a cell (slopes: Floor.slopes)
CLIMB = 14          # Out of water onto a floor at most this far over its surface (rooms.CLIMB_OUT)
WATER_UNDER = 10    # A pool's surface under the floor round it
DEEP = 120          # A pool's floor under its surface, at most: Link swims, and the plan stays simple
HALL_WORKS = 230    # An open way changes rooms by where Link is this near it (z_en_holl.c: 200, and a little)
PAD_DEEP = 2        # A door's flat floor, cells out from it on each side (rooms.DOOR_FLOOR: 70 units)
ROOF = 180          # A room's walls over its highest floor
UNDER = 45          # ... and under the floor over it (rooms.Translation.apart: a wall's push)
ROOF_MIN = {"boss": 185, "shutter": 135, "door": 125, "hall": 155}  # ... over the floor of a way of this kind
SIDE_MAX = 62       # A room's cells a side, at most (rooms.GRID_MAX, less a way cut outside it)
LOOKED_AT = 300     # A floor Link can't reach is kept if it's this near the one he's on
SMALL = 10          # A patch of fewer cells, with no way on it, is no floor of its own
TITLE_WIDE = 22     # A title's letters a line
ROOMS_MAX, WAYS_MAX, SPAWNS_MAX, EXITS_MAX = 32, 48, 32, 31
GAP = 3             # Cells between groups of rooms moved apart
WORTH_A_WAY = 40    # Cells of floor out of reach that are worth a way cut to them
STOREY = 450        # Two parts of a room with ways on them, further than this apart, are storeys: a stair, not a ramp
HUNG = 120          # A door this far over the floor on both its sides, at most, is on it
LEVELS = 9          # Heights a room has, at most, before its ways are cut
LAID = 200          # Cells across the space they're laid out in
SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))
FLOORS_MOST, FLOOR_LEAST = 4, 5  # Floors a room has of the game's own at most, and the cells one's worth having for
PATCHES_TO = 40     # Kinds of floor a room has before its patches are left out
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"

# The temples: their scenes in the order they're played (each its boss's scene, whose arena is the last one's lair),
# the song (of Ocarina's: its own, oot_songs.py), the looks its rooms are given (texkit's textures, the maker's own; of
# Ocarina's: its own, oot_textures.py), and its boss (one of fighters.py's) and that one's song. Names, never numbers
# read from the ROM
TEMPLES = {
    "woodfall": {
        "papers": "woodfall_temple", "scenes": ["SCENE_MITURIN"], "lair": "SCENE_MITURIN_BS", "music": ["NA_BGM_WOODFALL_TEMPLE"],
        "looks": [(("planks", (132, 104, 66)), ("roots", (92, 88, 60)), (44, 46, 34)),
                  (("grass", (92, 116, 66)), ("strata", (96, 86, 62)), (40, 42, 32))],
        "boss": "odolwa"},
    "snowhead": {
        "papers": "snowhead_temple", "scenes": ["SCENE_HAKUGIN"], "blocks": True, "lair": "SCENE_HAKUGIN_BS", "music": ["NA_BGM_SNOWHEAD_TEMPLE"],
        "looks": [(("masonry", (150, 164, 182)), ("masonry", (112, 128, 152)), (62, 72, 92)),
                  (("tiles", (164, 178, 196)), ("rock", (120, 136, 160)), (66, 78, 98))],
        "boss": "goht"},
    "greatbay": {
        "papers": "great_bay_temple", "scenes": ["SCENE_SEA"], "blocks": True, "lair": "SCENE_SEA_BS", "music": ["NA_BGM_GREAT_BAY_TEMPLE"],
        "looks": [(("tiles", (104, 132, 140)), ("tiles", (76, 104, 122)), (34, 50, 62)),
                  (("masonry", (120, 128, 118)), ("strata", (84, 108, 116)), (36, 50, 58))],
        "boss": "gyorg"},
    "stonetower": {
        "papers": "stone_tower_temple", "scenes": ["SCENE_INISIE_N", "SCENE_INISIE_R"], "lair": "SCENE_INISIE_BS",
        "music": ["NA_BGM_STONE_TOWER_TEMPLE", "NA_BGM_INV_STONE_TOWER_TEMPLE"],
        "looks": [(("glyphs", (150, 132, 98)), ("masonry", (124, 106, 80)), (56, 46, 36)),
                  (("masonry", (142, 124, 100)), ("strata", (116, 96, 76)), (48, 40, 34))],
        "boss": "twinmold"},
    # Ocarina of Time's, by ootroom.py's names of their scenes
    "dekutree": {
        "game": "oot", "scenes": ["deku_tree"], "blocks": True, "lair": "deku_tree_boss",
        "music": ["oot:deku_tree"],
        "looks": [("oot:deku_tree/floor_2", "oot:deku_tree/wall_2", "oot:deku_tree/ceiling_5"),
                  ("oot:deku_tree/floor_1", "oot:deku_tree/wall_11", "oot:deku_tree/ceiling_3")],
        "boss_music": "oot:boss", "boss": "gohma"},
    "dodongos": {
        "game": "oot", "scenes": ["dodongos_cavern"], "blocks": True, "lair": "dodongos_cavern_boss",
        "music": ["oot:dodongos_cavern"],
        "looks": [("oot:dodongos_cavern/floor_3", "oot:dodongos_cavern/wall_2", "oot:dodongos_cavern/ceiling_1"),
                  ("oot:dodongos_cavern/floor_9", "oot:dodongos_cavern/wall_5", "oot:dodongos_cavern/ceiling_2")],
        "boss_music": "oot:dinosaur_boss", "boss": "king_dodongo"},
    "jabujabu": {
        "game": "oot", "scenes": ["jabu_jabu"], "blocks": True, "lair": "jabu_jabu_boss",
        "music": ["oot:jabu_jabu"],
        "looks": [("oot:jabu_jabu/floor_3", "oot:jabu_jabu/wall_2", "oot:jabu_jabu/ceiling_2"),
                  ("oot:jabu_jabu/floor_5", "oot:jabu_jabu/wall_5", "oot:jabu_jabu/ceiling_2")],
        "boss_music": "oot:boss", "boss": "barinade"},
    "forest": {
        "game": "oot", "scenes": ["forest_temple"], "blocks": True, "lair": "forest_temple_boss",
        "music": ["oot:forest_temple"],
        "looks": [("oot:forest_temple/floor_1", "oot:forest_temple/wall_2", (42, 44, 36)),
                  ("oot:forest_temple/floor_6", "oot:forest_temple/wall_3", (40, 40, 34))],
        "boss_music": "oot:boss", "boss": "phantom_ganon"},
    "fire": {
        "game": "oot", "scenes": ["fire_temple"], "blocks": True, "lair": "fire_temple_boss",
        "music": ["oot:fire_temple"],
        "looks": [("oot:fire_temple/floor_3", "oot:fire_temple/wall_3", (62, 32, 26)),
                  ("oot:fire_temple/floor_2", "oot:fire_temple/wall_1", (58, 30, 24))],
        "boss_music": "oot:dinosaur_boss", "boss": "volvagia"},
    "water": {
        "game": "oot", "scenes": ["water_temple"], "blocks": True, "lair": "water_temple_boss",
        "music": ["oot:water_temple"],
        "looks": [("oot:water_temple/floor_1", "oot:water_temple/wall_2", (36, 50, 68)),
                  ("oot:water_temple/floor_2", "oot:water_temple/wall_13", (34, 48, 66))],
        "boss_music": "oot:boss", "boss": "morpha"},
    "shadow": {
        "game": "oot", "scenes": ["shadow_temple"], "blocks": True, "lair": "shadow_temple_boss",
        "music": ["oot:shadow_temple"],
        "looks": [("oot:shadow_temple/floor_1", "oot:shadow_temple/wall_3", (34, 30, 34)),
                  ("oot:shadow_temple/floor_1", "oot:shadow_temple/wall_2", (32, 28, 32))],
        "boss_music": "oot:boss", "boss": "bongo_bongo"},
    "spirit": {
        "game": "oot", "scenes": ["spirit_temple"], "blocks": True, "lair": "spirit_temple_boss",
        "music": ["oot:spirit_temple"],
        "looks": [("oot:spirit_temple/floor_3", "oot:spirit_temple/wall_1", (66, 52, 36)),
                  ("oot:spirit_temple/floor_1", "oot:spirit_temple/wall_3", (62, 48, 34))],
        "boss_music": "oot:boss", "boss": "twinrova"},
    "ganons": {
        "game": "oot", "scenes": ["ganons_castle", "ganons_tower"], "blocks": True, "lair": "ganondorf_boss",
        "music": ["oot:ganons_castle"],
        "looks": [("oot:ganons_castle/floor_2", "oot:ganons_castle/wall_5", (40, 36, 48)),
                  ("oot:ganons_castle/floor_5", "oot:ganons_castle/wall_4", (38, 34, 46))],
        "boss_music": "oot:ganondorf", "boss": "ganondorf"},
}

# What stands for a creature of the game's the maker hasn't got: (one of puzzles.ENEMIES, a variant), (one of fighters.py's
# creatures, None), or a small boss of fighters.py's
STANDINS = {
    "ACTOR_EN_TANRON1": ("bad_bat", "swarm"), "ACTOR_EN_BBFALL": ("keese", "fire"), "ACTOR_EN_EGOL": ("iron_knuckle", "silver"),
    "ACTOR_BOSS_05": ("deku_baba", "big"), "ACTOR_BOSS_04": ("octorok", "normal"), "ACTOR_EN_ENCOUNT1": ("shellblade", "normal"),
    "ACTOR_OBJ_ARMOS": ("armos", "normal"), "ACTOR_EN_ELFBUB": None,
}
SMALL_BOSSES = {"ACTOR_EN_PAMETFROG": "gekko", "ACTOR_EN_BIGSLIME": "gekko", "ACTOR_EN_WIZ": "garo_master",
                "ACTOR_EN_DEATH": "gomess"}
# The creatures that live in water, and those a sword can't beat (or that come back): never what a lock waits for
SWIMMERS = ("skullfish", "desbreko", "lily_pad")
NEVER_BEATEN = ("beamos", "death_armos", "armos", "wallmaster", "lily_pad", "dexihand", "skullfish", "desbreko",
                "octorok", "shellblade", "bubble", "freezard", "floormaster", "poe", "like_like", "hiploop", "nejiron")
FOES = ("enemy", "creature")
FOE = ("stalchild", "normal")  # What stands for those in a room that must be cleared
CALM = 5            # No creature stands within this many cells of a stair's end: one blow there, and Link's back on its pad
ENEMIES_A_ROOM, KINDS_A_ROOM, POTS_A_ROOM = 6, 4, 6
# What a chest of the temple's own things (its map, its compass, a stray fairy: tied to the game's own temples) holds
CHEST_FOR = {"GI_MAP": "GI_RUPEE_PURPLE", "GI_COMPASS": "GI_RUPEE_PURPLE", "GI_STRAY_FAIRY": "GI_RUPEE_RED"}
STRAY_FAIRY, MAP, COMPASS = 0x11, 0x3E, 0x3F  # (GetItemId, z64item.h: those the manifest leaves out)
CHEST_BIG, CHEST_ORNATE = (0, 1, 3, 4, 9, 10, 11), 2       # En_Box's types (z_en_box.h)
CHEST_CLEAR, CHEST_SWITCH = (1, 7), (3, 8, 11, 12)
SWITCH_FLOOR = (0, 1, 5)                                   # Obj_Switch's types (z_obj_switch.h)
DOOR_CLEAR, DOOR_SWITCH, DOOR_ONE_WAY, DOOR_KEY, DOOR_BOSS = (1, 6), (2, 7), 3, 4, 5  # Door_Shutter's (its params' 7-9)
HOLL_DOWN = 1                                              # En_Holl's vertical kind
UPSIDE_DOWN = 180
# Where each actor that's built again has its switch flag: its params' lowest bit of it, or its z rotation
FLAG_AT = {"ACTOR_OBJ_SWITCH": 8, "ACTOR_OBJ_LIGHTSWITCH": 8, "ACTOR_OBJ_SYOKUDAI": 0, "ACTOR_OBJ_ROOMTIMER": 9,
           "ACTOR_EN_BOX": "z"}
SWITCH_KEPT = 0x40  # The switch flags kept for the cycle are under this (scenekit.SWITCH_RANGES): a stair loads the
#                     scene again, and what's past it is lost
SWITCH_MODEL = "gameplay_dangeon_keep/gCrystalSwitchDiamondDL"
TOWN_DOOR = {"what": "door", "scene": "SCENE_CLOCKTOWER", "room": 0, "pos": [-398, 0, -521], "yaw": 157,
             "way_back": True}  # (the samples' and the other templates')


def _look(v):
    """A plan's look as a project has it: a texture and its colour, one of Ocarina's textures, or a plain colour"""
    if isinstance(v, str):
        return {"texture": v}
    return {"texture": v[0], "color": list(v[1])} if isinstance(v[0], str) else list(v)


def temples(S):
    rt = gameroom._runtime(S)
    return {"temples": [{"id": k, "name": name_of(rt, t), "game": t.get("game", "mm")} for k, t in TEMPLES.items()
                        if "game" in t or all(s in rt.game_scenes for s in t["scenes"])]}


def temple(S, id):
    t0 = time.perf_counter()
    need(id in TEMPLES, f"there's no temple {id!r}", code="temple-unknown")
    rt = gameroom._runtime(S)
    project, notes = Builder(S, rt, id, TEMPLES[id]).project()
    return {"id": id, "name": project["name"], "project": project, "notes": notes,
            "ms": round((time.perf_counter() - t0) * 1000, 1)}


def name_of(rt, t):
    return scene_name(rt, t, t["scenes"][0])


def scene_name(rt, t, scene):
    return ootroom.name(scene) if "game" in t else gameroom.scene_name(scene, rt.game_scenes[scene])


def read_rooms(S, rt, t, scene):
    """Every room of one of a temple's scenes, from the ROM of its game (gameroom.room's answers), each with its scene's
    file's row and its own ("files")"""
    if "game" in t:
        row = ootroom.DUNGEONS[scene][0]
        return [dict(ootroom.room(S, rt, scene, i), files=(row, row + 1 + i)) for i in range(ootroom.rooms(scene))]
    info = rt.game_scenes[scene]
    return [dict(gameroom.room(S, scene, i), files=(info["file"], row)) for i, row in enumerate(info["rooms"])]


class Papers:
    """What the game's rooms are papered with, of the textures a look can have (game_textures.py): each triangle's, in the
    picture's own words, so one the game keeps in two files is the same"""

    def __init__(self, S, game, group):
        self.S, self.game = S, game
        self.read = game_textures.GAMES[game].files(S)
        self.ids = {self.sha(t): t["id"] for t in game_textures.catalog()["list"]
                    if t["group"] == group and game_textures.game_of(t) == game}
        self.known, self.rooms = {}, {}

    def sha(self, entry):
        raw = game_textures.raw(self.S, entry)
        return raw and hashlib.sha1(raw).digest()

    def of(self, files):
        """[(a texture's id, its Use)] of a room's triangles that aren't water or a web over the rest"""
        if files not in self.rooms:
            out = self.rooms[files] = []
            for use in skins.room(self.read, *files):
                key = (use.row, use.at, use.palette)
                if key not in self.known:
                    entry = {"id": self.game + ":", "row": use.row, "at": use.at, "format": use.format,
                             "width": use.width, "height": use.height}
                    if use.palette is not None:
                        entry["palette"] = use.palette
                    self.known[key] = self.ids.get(self.sha(entry)) \
                        if game_textures.fits(use.format, use.width, use.height) else None
                if self.known[key] and not use.over:
                    out.append((self.known[key], use))
        return self.rooms[files]


def snap(y):
    return int(round(y / STEP)) * STEP


def cell_of(x, z):
    return int(math.floor(x / CELL)), int(math.floor(z / CELL))


def near(c):
    return [(c[0] + dx, c[1] + dz) for dx, dz in SIDES]


# ---------------------------------------------------------------------------------------------------------------------
# A room of the game's on the lattice


class Room:
    """One room of the game's scene: its floors on the lattice ({cell: [heights]}), its patches and the anchors on it
    (a way's or a thing's cell and height)"""

    def __init__(self, index, read):
        self.index, self.read = index, read
        self.heights = self.sample(read)
        self.anchors = []  # [(cell, y)]: where its ways stand

    @staticmethod
    def sample(read):
        """{cell: [height, ...]}: each floor over a cell (at 3 or more of its 5 samples), from the lowest"""
        v, t = read["vertices"], read["triangles"]
        voids = set(read["voids"])
        at = ((0.5, 0.5), (0.22, 0.22), (0.78, 0.22), (0.22, 0.78), (0.78, 0.78))
        hits = {}
        for i, kind in enumerate(read["kinds"]):
            if kind != 0 or i in voids:
                continue
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = (v[3 * t[3 * i + k]:3 * t[3 * i + k] + 3] for k in range(3))
            d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
            if d == 0:
                continue
            for ci in range(min(ax, bx, cx) // CELL, max(ax, bx, cx) // CELL + 1):
                for cj in range(min(az, bz, cz) // CELL, max(az, bz, cz) // CELL + 1):
                    for k, (fx, fz) in enumerate(at):
                        x, z = (ci + fx) * CELL, (cj + fz) * CELL
                        a = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d
                        b = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d
                        if a >= -1e-6 and b >= -1e-6 and a + b <= 1 + 1e-6:
                            hits.setdefault((ci, cj), []).append((a * ay + b * by + (1 - a - b) * cy, k))
        out = {}
        for c, ys in hits.items():
            ys.sort()
            groups = [[ys[0]]]
            for y in ys[1:]:
                if y[0] - groups[-1][-1][0] <= HOP / 2:
                    groups[-1].append(y)
                else:
                    groups.append([y])
            kept = sorted({snap(g[len(g) // 2][0]) for g in groups if len({k for _, k in g}) >= 3})
            if kept:
                out[c] = kept
        return out

    def surface(self, cell, y, reach=3):
        """(cell, height) of the floor nearest a spot: near it on the plan, and at or under its height"""
        best = None
        for (i, j), hs in self.heights.items():
            d = max(abs(i - cell[0]), abs(j - cell[1]))
            if d > reach:
                continue
            for h in hs:
                cost = d * 40 + (abs(h - y) if h <= y + STEP else 2 * abs(h - y))
                if best is None or cost < best[0]:
                    best = (cost, (i, j), h)
        return best and best[1:]

    def patches(self):
        """The room's floors joined where Link hops from one cell to the next: [{cell: height}], one height a cell"""
        seen, out = set(), []
        for c in sorted(self.heights):
            for h in self.heights[c]:
                if (c, h) in seen:
                    continue
                patch, todo = {}, [(c, h)]
                seen.add((c, h))
                while todo:
                    at, y = todo.pop()
                    if at in patch:
                        continue
                    patch[at] = y
                    for n in near(at):
                        for k in self.heights.get(n, ()):
                            if abs(k - y) <= HOP and (n, k) not in seen:
                                seen.add((n, k))
                                todo.append((n, k))
                out.append(patch)
        return out

    def floors(self):
        """The room as one floor or more, from the lowest ([{cell: height}]): a patch that lies over another by more
        than a third of the smaller, with a way on it, is a floor of its own; one with none (a pool's floor, under
        walkways) is what shows round the floor it shows most of itself round"""
        wanted = []
        for p in self.patches():
            ways = sum(1 for c, y in self.anchors if self._on(p, c, y))
            wanted.append((p, ways))
        out = []
        for p, ways in sorted(wanted, key=lambda w: (w[1] == 0, -len(w[0]))):
            if not ways and len(p) < SMALL and out:
                self._fill(out, p)
                continue
            fits = None
            for f in out:
                over = sum(1 for c in p if c in f)
                if over * 3 <= min(len(p), len(f)) and (not ways or self._apart(p, f) <= STOREY) and \
                        (fits is None or self._apart(p, f) < self._apart(p, fits)):
                    fits = f
            if fits is None:
                if ways or not out:
                    out.append(dict(p))
                    continue
                fits = max(out, key=lambda f: sum(1 for c in p if c not in f))
            for c, y in p.items():
                fits.setdefault(c, y)
        out.sort(key=lambda f: sum(f.values()) / len(f))
        return out or [{}]

    @staticmethod
    def _on(patch, c, y):
        return any(n in patch and abs(patch[n] - y) <= HOP for n in [c] + near(c))

    @staticmethod
    def _apart(p, f):
        return abs(sum(p.values()) / len(p) - sum(f.values()) / len(f))

    @staticmethod
    def _fill(floors, p):
        """A small patch no way is on: the cells it has that no floor has, on the floor nearest its height"""
        y = sum(p.values()) / len(p)
        f = min(floors, key=lambda f: abs(sum(f.values()) / len(f) - y))
        if any(n in f for c in p for n in near(c)):
            for c, h in p.items():
                f.setdefault(c, h)


# ---------------------------------------------------------------------------------------------------------------------
# A floor: a room of the project's


class Floor:
    def __init__(self, room, cells, name):
        self.room, self.name = room, name
        self.h = dict(cells)      # {cell: height}
        self.water = {}           # {cell: its surface}
        self.fixed = set()        # Cells no one changes: a way's floor, a stair, what's been made walkable
        self.flat = set()         # Cells that stay flat: a way's floor, a stair and what stands on one
        self.pads = {}            # {cell: a Link's end}: exit pads
        self.jumps = {}           # {a stair's end in it: the other end}, for stairs from one part of it to another
        self.start = None         # Where Link is as he comes in: the cell the rest is reached from
        self.ends = []            # Cells that must be reached
        self.top = None
        self.puts, self.kinds = [], set()
        self.used = set()         # Cells with something on them
        self.pit = set()          # Cells there's no way back up from: a pit's
        self.solid = set()        # Cells he can't walk through: a chest's, a crate's...
        self.face = {}            # {a solid thing's cell: where he stands before it}
        # The switch flags set in it: by its switches and torches; its torches' alone; once it's cleared; as he comes in
        self.sets, self.torches, self.cleared, self.enter = set(), set(), [], []
        self.shift = (0, 0)       # How far it's moved from where it is in the game, in cells
        self.enemies = 0

    def low(self):
        return min(self.h.values()) if self.h else 0

    def high(self):
        return max(self.h.values()) if self.h else 0

    def span(self):
        return self.low(), self.high() + ROOF

    # ------------------------------------------------------------------------------------- water

    def flood(self, boxes, dry_under):
        """The game's water over the floor: under its surface, and under every way's floor (a way is dry)"""
        for w in boxes:
            level = w["y"]
            if dry_under is not None:
                level = min(level, dry_under)
            for c, y in self.h.items():
                x, z = (c[0] + 0.5) * CELL, (c[1] + 0.5) * CELL
                if w["x"] <= x <= w["x"] + w["xlen"] and w["z"] <= z <= w["z"] + w["zlen"] and \
                        y <= level - 2 * STEP and c not in self.fixed:
                    self.water[c] = level

    def pools(self):
        """Each pool's surface just under the lowest floor round it, so Link climbs out; one with none round it dry"""
        for c in list(self.water):
            if c not in self.h:
                del self.water[c]
        left = set(self.water)
        while left:
            body, todo = set(), [left.pop()]
            while todo:
                c = todo.pop()
                body.add(c)
                for n in near(c):
                    if n in left:
                        left.discard(n)
                        todo.append(n)
            shore = [self.h[n] for c in body for n in near(c) if n in self.h and n not in self.water]
            if not shore or len(body) < 4:
                for c in body:
                    del self.water[c]
                    self.h[c] = min(shore, default=self.h[c])
                continue
            level = min(shore) - WATER_UNDER
            for c in body:
                self.water[c] = level
                deep = snap(level + WATER_UNDER - DEEP)
                self.h[c] = max(deep, self.h[c]) if self.h[c] <= level - 4 * STEP else snap(level + WATER_UNDER) - \
                    4 * STEP

    def level(self):
        """Its heights brought down to a few: its ways' first, then those most of it is at, each at least a hop's half
        from the rest (more, in a cave of many)"""
        ys = [y for c, y in self.h.items()]
        order = sorted(set(ys), key=lambda y: (-ys.count(y), y))
        held = sorted({self.h[c] for c in self.fixed if c in self.h})
        gap = RISE
        while True:
            kept = list(held)
            for y in order:
                if all(abs(y - k) >= gap for k in kept):
                    kept.append(y)
            if len(kept) <= LEVELS or gap >= 6 * RISE:
                break
            gap += STEP
        for c, y in self.h.items():
            if c not in self.fixed:
                self.h[c] = min(kept, key=lambda k: (abs(k - y), k))

    def blocks(self):
        """Its outline and its cliffs on every other line of the lattice, but for what's fixed: half the faces, for a
        temple of round rooms and winding ledges"""
        squares = {}
        for c in self.h:
            squares.setdefault((c[0] // 2, c[1] // 2), []).append(c)
        out = {c: self.h[c] for c in self.fixed if c in self.h}
        for (i, j), cells in squares.items():
            if len(cells) < 2:
                continue
            ys = [self.h[c] for c in cells]
            y = max(sorted(set(ys)), key=ys.count)
            for c in [(2 * i + a, 2 * j + b) for a in (0, 1) for b in (0, 1)]:
                out.setdefault(c, y)
        self.h = out

    # ------------------------------------------------------------------------------------- walking it

    def step(self, a, b, h=None):
        """Whether Link goes from cell a to b and back (h: heights to read in place of its own)"""
        h = h or self.h
        wa, wb = self.water.get(a), self.water.get(b)
        if wa is not None and wb is not None:
            return True
        if wa is not None or wb is not None:
            level, floor = (wa, h[b]) if wa is not None else (wb, h[a])
            return -HOP <= floor - level <= CLIMB
        return abs(h[a] - h[b]) <= HOP

    def reached(self, start=None):
        start = start or self.start
        seen, todo = {start: None}, [start]
        while todo:
            c = todo.pop()
            for n in near(c):
                if n in self.h and n not in seen and n not in self.pads and self.step(c, n):
                    seen[n] = c
                    todo.append(n)
            far = self.jumps.get(c)
            if far is not None and far not in seen:
                seen[far] = c
                todo.append(far)
        return seen

    def path(self, start, end):
        """The cells of the shortest walk from start to end, both in it, or None"""
        seen, row = {start: None}, [start]
        while row:
            nxt = []
            for c in row:
                if c == end:
                    out = [c]
                    while seen[out[-1]] is not None:
                        out.append(seen[out[-1]])
                    return out[::-1]
                for n in near(c) + ([self.jumps[c]] if c in self.jumps else []):
                    if n in self.h and n not in seen and (n not in self.pads or n == end) and \
                            (self.step(c, n) or n == self.jumps.get(c)):
                        seen[n] = c
                        nxt.append(n)
            row = nxt
        return None

    def carve(self, end, free):
        """A way for Link from where he comes in to `end`: as the room is, or its cells raised, lowered or dug (`free`
        says which cells outside it may be) a slope at a time, the least there is to change. Whether there is one"""
        walk = self.path(self.start, end)
        if walk is None:
            before = dict(self.h)
            walk = self._cut(end, free)
            if walk is not None:
                self._widen([c for c in walk if c not in self.water], before, free)
                walk += self.path(self.start, walk[0]) or []  # (and how he comes to where it starts)
        if walk is None:
            return False
        self.fixed.update(c for c in walk if c not in self.water)
        return True

    def _cut(self, end, free):
        ys = list(self.h.values())
        low, high = min(ys), max(ys)
        best, heap, n, told = set(), [], 0, {}
        goal = self.h[end]

        def left(c, y):  # The steps there are to go, at the least
            return max(abs(c[0] - end[0]) + abs(c[1] - end[1]), abs(goal - y) / HOP - 1)

        for c in self.reached():
            y = self.h[c] if c not in self.water else self.water[c] + WATER_UNDER
            heapq.heappush(heap, (left(c, y), n, 0.0, c, y, None))
            n += 1
        spent = 0
        while heap and spent < 60000:
            _, _, cost, c, y, back = heapq.heappop(heap)
            state = (c, y, back and back[0])  # (where from too: a way doubling back on itself is no way)
            if state in best:
                continue
            best.add(state)
            spent += 1
            node = (c, y, back)
            if c == end:
                return self._apply(node)
            behind = set()
            b = back
            while b is not None:
                behind.add(b[0])
                b = b[2]
            for m in near(c):
                turn = 0.8 if back and (c[0] - back[0][0], c[1] - back[0][1]) != (m[0] - c[0], m[1] - c[1]) else 0
                if m in behind or m in self.pads and m != end:
                    continue
                have = self.h.get(m)
                if have is None and not free(m):
                    continue
                wet = m in self.water
                if m in self.fixed or m == end:
                    if m in self.water or not -HOP <= have - y <= (HOP if c not in self.water else CLIMB - WATER_UNDER):
                        continue
                    options = ((have, 1.0),)
                else:
                    options = []
                    # (swimming, he's at his water's surface: out of it onto a floor hardly over that, and no higher)
                    swims = c in self.water and y == self.water[c] + WATER_UNDER
                    over = CLIMB - WATER_UNDER if swims else HOP
                    if have is not None and not wet and -HOP <= have - y <= over:
                        options.append((have, 1.0))
                    if wet and (self.water[m] + WATER_UNDER == y if swims else
                                -HOP <= self.water[m] + WATER_UNDER - y and y - self.water[m] <= CLIMB):
                        options.append((self.water[m] + WATER_UNDER, 1.2))
                    for d in (-RISE, 0) if swims else (-RISE, 0, RISE):
                        t = y + d
                        if low <= t <= high and t != have:
                            # (a bridge costs the same however deep it is under it, and goes straight and flat: no
                            # winding stair where a walkway will do)
                            away = min(120, abs(t - have) if have is not None else abs(t - goal) / 2)
                            options.append((t, 2.2 + away / 60 + (2 if have is None else 0) + (1.5 if d else 0) + turn))
                for t, extra in options:
                    so_far = cost + extra
                    if so_far < told.get((m, t, c), 1e9):
                        told[(m, t, c)] = so_far
                        n += 1
                        heapq.heappush(heap, (so_far + left(m, t), n, so_far, m, t, node))
        return None

    def _widen(self, walk, before, free):
        """What was built for a way, a cell wider on both sides where there's nothing there: no tightrope"""
        on = set(walk)
        for a, c, b in zip([walk[:1] and walk[0]] + walk, walk, walk[1:] + walk[-1:]):
            if before.get(c) == self.h[c]:
                continue
            along = {(abs(a[0] - c[0]), abs(a[1] - c[1])), (abs(b[0] - c[0]), abs(b[1] - c[1]))}
            for n in near(c):
                if (abs(n[0] - c[0]), abs(n[1] - c[1])) in along or n in on or n in self.fixed or n in self.pads or \
                        n in self.flat:
                    continue
                if n in self.h and n not in self.water and abs(self.h[n] - self.h[c]) <= HOP or \
                        n not in self.h and not free(n):
                    continue
                self.h[n] = self.h[c]
                self.water.pop(n, None)

    def _apply(self, node):
        walk = []
        while node is not None:
            walk.append((node[0], node[1]))
            node = node[2]
        for c, y in walk:
            if c in self.water:
                if y == self.water[c] + WATER_UNDER and c in self.h:
                    continue  # (swum)
                del self.water[c]
            self.h[c] = y
        return [c for c, _ in walk[::-1]]

    # ------------------------------------------------------------------------------------- tidying it

    def smooth(self):
        """Lone cells of a height of their own taken to their neighbours', where they're near it, and single cells
        sticking out of its outline left out: fewer steps to trip on, and fewer faces"""
        for _ in range(2):
            for c in sorted(self.h):
                if c in self.fixed or c in self.water:
                    continue
                on = [n for n in near(c) if n in self.h]
                if len(on) <= 1 and on:
                    del self.h[c]  # (a spur)
                    continue
                y = self.h[c]
                round_ = [self.h[n] for n in near(c) if n in self.h and n not in self.water]
                if round_.count(y) <= 1 and round_:
                    most = max(sorted(set(round_)), key=round_.count)
                    if round_.count(most) >= 2 and abs(most - y) <= HOP:
                        self.h[c] = most

    def lost(self):
        """The parts of the floor Link can't reach, each a set of cells he could walk"""
        left = set(self.h) - set(self.seen) - set(self.pads) - self.fixed
        out = []
        for c in sorted(left):
            if c not in left:
                continue
            left.discard(c)
            body, todo = set(), [c]
            while todo:
                c = todo.pop()
                body.add(c)
                for n in near(c):
                    if n in left and self.step(c, n):
                        left.discard(n)
                        todo.append(n)
            out.append(body)
        return sorted(out, key=lambda b: (-len(b), min(b)))

    def open_up(self, free):
        """A way down to (or up to) each big part of the room no way of the game's leads to on foot: its lower floor,
        that the game's Link reached with a form or a flower"""
        for _ in range(3):
            self.seen = self.reached()
            body = next((b for b in self.lost() if (len(b) >= WORTH_A_WAY or
                                                    len(b) >= SMALL and 3 * len(b) >= len(self.h)) and not any(c in self.water for c in b) and
                         any(n in self.seen and abs(self.h[n] - self.h[c]) <= LOOKED_AT for c in b for n in near(c))),
                        None)
            if body is None:
                return
            # (the middle of it: the way keeps clear of its walls)
            i, j = sum(c[0] for c in body) / len(body), sum(c[1] for c in body) / len(body)
            if not self.carve(min(sorted(body), key=lambda c: abs(c[0] - i) + abs(c[1] - j)), free):
                return

    def prune(self):
        """What Link can't reach: floor standing apart from where he goes is left out; a scrap beside it is made level
        with it; what he'd fall into and never leave is a pool in a room with water, or a pit; the rest (a ledge, a
        tower's top) is there to look at"""
        self.pit = set()
        for body in self.lost():
            shore = sorted({self.h[n] for c in body for n in near(c) if n in self.seen and n not in self.water})
            falls = any(n in self.seen and n not in self.water and self.h[c] < self.h[n]
                        for c in body for n in near(c))
            if falls and len(body) >= SMALL:
                for c in body:
                    if self.h[c] >= shore[0]:
                        continue
                    if self.room.read["water"]:
                        self.water[c] = shore[0] - WATER_UNDER
                        self.h[c] = max(self.h[c], snap(shore[0] - DEEP)) if self.h[c] <= shore[0] - 4 * STEP else \
                            shore[0] - 4 * STEP
                    else:
                        self.pit.add(c)
                continue
            for c in body:
                if len(body) < SMALL and shore:
                    self.water.pop(c, None)
                    self.h[c] = shore[0]
                elif not shore or max(self.h[c] - shore[-1], shore[0] - self.h[c]) > LOOKED_AT:
                    self.water.pop(c, None)
                    del self.h[c]
        # No wider than a room can be, round where he goes
        if self.seen:
            for k in (0, 1):
                ways = [c[k] for c in list(self.fixed) + list(self.pads)] or [self.start[k]]
                low = max(min(c[k] for c in self.h), min((min(ways) + max(ways)) // 2 - SIDE_MAX // 2, min(ways)))
                for c in [c for c in self.h if not low <= c[k] < low + SIDE_MAX]:
                    self.water.pop(c, None)
                    del self.h[c]

    def falls(self, a, b):
        """Whether Link gets from cell a to b beside it any way at all: a step, a drop, into water or out where it's
        low"""
        if b in self.pit or b not in self.h:
            return False
        wa, wb = self.water.get(a), self.water.get(b)
        up = (self.h[b] if wb is None else wb) - (self.h[a] if wa is None else wa)
        return wa is not None and wb is not None or up <= (CLIMB if wa is not None else HOP)

    def traps(self):
        """Nowhere he can get into and never out of: a hollow he drops into is filled with water to where he climbs
        out, in a room with water, or a pit"""
        for turn in range(5):
            there = self._spread(self.seen, lambda c, n: self.falls(c, n))
            back = self._spread(self.seen, lambda c, n: self.falls(n, c))
            left = there - back
            if not left:
                return
            while left:
                body, todo = set(), [min(left)]
                left.discard(todo[0])
                while todo:
                    c = todo.pop()
                    body.add(c)
                    for n in near(c):
                        if n in left:
                            left.discard(n)
                            todo.append(n)
                shore = [self.h[n] for c in body for n in near(c) if n in self.seen and n not in self.water]
                for c in body:
                    if turn < 4 and shore and (self.room.read["water"] or c in self.water):
                        self.water[c] = min(shore) - WATER_UNDER
                        self.h[c] = max(min(self.h[c], min(shore) - 4 * STEP), snap(min(shore) - DEEP))
                    else:
                        self.water.pop(c, None)
                        self.pit.add(c)
            self.seen = self.reached()

    def whole_without(self, cell):
        """Whether he still gets everywhere in it with something solid on a cell"""
        blocked = self.solid | {cell}
        if self.start in blocked:
            return False
        seen, todo = {self.start}, [self.start]
        while todo:
            at = todo.pop()
            for n in near(at) + ([self.jumps[at]] if at in self.jumps else []):
                if n in self.h and n not in seen and n not in blocked and n not in self.pads and \
                        (self.step(at, n) or n == self.jumps.get(at)):
                    seen.add(n)
                    todo.append(n)
        return set(self.ends) | set(self.face.values()) <= seen and set(self.seen) <= seen | blocked

    def _spread(self, cells, goes):
        seen, todo = set(cells), list(cells)
        while todo:
            c = todo.pop()
            for n in near(c):
                if n in self.h and n not in seen and n not in self.pads and n not in self.pit and goes(c, n):
                    seen.add(n)
                    todo.append(n)
        return seen

    def slopes(self, lines=()):
        """{cell: (the way it rises, from, to, where its run starts)}: a run of cells each the same rise over the last,
        a flat one at both ends, drawn as one slope (no steeper than the maker's: rooms.SLOPE_MAX), none on the row
        beside a way's wall (`lines`: (axis, line)), whose ends the kit closes against steps only, and none that would
        take a step beside it away"""
        out, mid = {}, {}

        def steps_kept(c, y, dx, dz):
            for n in ((c[0] + dz, c[1] + dx), (c[0] - dz, c[1] - dx)):
                if n not in self.h or n in self.pit:
                    continue
                wet = self.water.get(n)
                was, now, most = (self.h[c] - wet, y - wet, CLIMB) if wet is not None else \
                    (abs(self.h[c] - self.h[n]), abs(y - mid.get(n, self.h[n])), HOP)
                if was <= most < now:
                    return False
            return True

        kept = self.flat | set(self.pads) | self.used | self.pit
        for axis, line in lines:
            kept |= {c for c in self.h if c[0 if axis == 0 else 1] in (line - 1, line)}
        for axis, (dx, dz), up, down in ((0, (1, 0), "e", "w"), (2, (0, 1), "s", "n")):
            for c in sorted(self.h, key=lambda c: (c[1], c[0]) if axis == 0 else c):
                before = (c[0] - dx, c[1] - dz)
                if c in out or c in self.water or c in kept or before not in self.h or before in self.water or \
                        before in self.pit:
                    continue
                d = self.h[c] - self.h[before]
                if d == 0 or abs(d) > HOP or before in out:
                    continue
                run, at = [], c
                while at in self.h and at not in self.water and at not in kept and at not in out and \
                        self.h[at] - self.h[before] == d * (len(run) + 1):
                    run.append(at)
                    at = (at[0] + dx, at[1] + dz)
                # (the cell past the run is its top or its foot; a run that ends flat ends on its own last cell, and one
                # that ends at a corner or an edge keeps its last cell flat)
                past = self.h[at] if at in self.h and not (at in self.water or at in out or at in self.pit) else None
                if past is not None and past - self.h[before] == d * (len(run) + 1):
                    end = past
                elif run and past == self.h[run[-1]]:
                    end = past
                elif len(run) > 1:
                    end = self.h[run.pop()]
                else:
                    continue
                rise = end - self.h[before]
                if not run or abs(rise) > 0.74 * CELL * len(run):
                    continue
                at_ = {c: self.h[before] + rise * (k + 0.5) / len(run) for k, c in enumerate(run)}
                if not all(steps_kept(c, y, dx, dz) for c, y in at_.items()):
                    continue
                mid.update(at_)
                y0, y1 = (self.h[before], end) if d > 0 else (end, self.h[before])
                for r in run:
                    out[r] = (up if d > 0 else down, y0, y1, run[0][0 if axis == 0 else 1])
        return out


class Way:
    """A door between two floors: its kind, its lock, its plane (axis, line), its middle along it, its floor's height,
    and the cells of its flat floor on each side"""

    def __init__(self, kind, lock, axis, line, u, y, sign):
        self.kind, self.lock, self.axis, self.line, self.u, self.y, self.sign = kind, lock, axis, line, u, y, sign
        self.floors = [None, None]  # [behind it, the one it faces]

    def cells(self, side):
        """Its flat floor's cells on a side (0 behind it, 1 before it)"""
        half = {"boss": 70, "hall": 62, "shutter": 50, "door": 40}[self.kind]
        lo, hi = int(math.floor((self.u - half) / CELL)), int(math.ceil((self.u + half) / CELL)) - 1
        out = []
        for k in range(PAD_DEEP):
            ahead = (self.sign if side else -self.sign) > 0
            t = self.line + k if ahead else self.line - 1 - k
            for a in range(lo, hi + 1):
                out.append((t, a) if self.axis == 0 else (a, t))
        return out

    def near(self, c):
        """Whether an open way is at work where a cell is"""
        x, z = (c[0] + 0.5) * CELL, (c[1] + 0.5) * CELL
        off, along = (x - self.line * CELL, z - self.u) if self.axis == 0 else (z - self.line * CELL, x - self.u)
        return abs(off) < HALL_WORKS and abs(along) < HALL_WORKS

    def step(self, side):
        """The cell Link steps onto, coming through to that side"""
        t = self.line if (self.sign if side else -self.sign) > 0 else self.line - 1
        a = int(math.floor(self.u / CELL))
        return (t, a) if self.axis == 0 else (a, t)

    def at(self):
        return [self.line * CELL, self.u] if self.axis == 0 else [self.u, self.line * CELL]


class Link:
    """A pair of stairs between two floors: on each a pad and the cell Link comes out on"""

    def __init__(self, a, b):
        self.ends = [a, b]  # each [Floor, (cell, y) it's near]
        self.pad, self.out = [None, None], [None, None]
        self.spawn = [None, None]


# ---------------------------------------------------------------------------------------------------------------------
# A scene of the game's, built again


class Dungeon:
    def __init__(self, S, rt, scene, plan, number, notes):
        self.rt, self.scene, self.plan, self.number, self.notes = rt, scene, plan, number, notes
        self.name = "temple" if number == 0 else f"temple_{number + 1}"
        self.rooms = [Room(i, r) for i, r in enumerate(read_rooms(S, rt, plan, scene))]
        self.flags = {}  # A switch flag of the game's past SWITCH_KEPT -> one that's kept
        self.events = []
        self.read_ways()
        self.share()
        self.make_floors()
        self.place()
        self.part()
        self.join()

    # ------------------------------------------------------------------------------------- the ways

    def read_ways(self):
        """The game's doors: self.doors [(rooms, pos, yaw, kind, lock)], self.stairs [(room, pos, room, pos)]"""
        rt, seen = self.rt, {}
        for r in self.rooms:
            for d in r.read["doors"]:
                seen[d["door"]] = d
        self.doors, self.stairs = [], []
        shutter, holl, spiral = (rt.actor(a) for a in ("ACTOR_DOOR_SHUTTER", "ACTOR_EN_HOLL", "ACTOR_DOOR_SPIRAL"))
        holes = set()
        for k, d in sorted(seen.items()):
            p, (a, b) = d["params"], d["rooms"]
            kind = (p >> 7) & 7
            if d["id"] == spiral:
                other = seen.get(p >> 10)
                if other is not None and other["id"] == spiral and k < p >> 10:
                    self.stairs.append((a, d["pos"], other["rooms"][0], other["pos"]))
            elif a == b:
                continue
            elif d["id"] == holl and kind == HOLL_DOWN:
                if (a, b) not in holes:  # (several holes in one floor: one stair)
                    holes.add((a, b))
                    self.stairs.append((a, d["pos"], b, d["pos"]))
            elif d["id"] == holl:
                self.doors.append(((a, b), d["pos"], d["yaw"], "hall", None))
            elif d["id"] == shutter:
                lock, flag = None, p & 0x7F
                if kind in DOOR_CLEAR:
                    lock = "clear"
                elif kind in DOOR_SWITCH:
                    lock = {"switch": self.switch(flag)}
                elif kind == DOOR_KEY:
                    lock = {"key": self.switch(flag)}
                elif kind == DOOR_BOSS:
                    lock = {"key": self.switch(flag)}
                elif kind == DOOR_ONE_WAY:
                    lock = "behind"
                self.doors.append(((a, b), d["pos"], d["yaw"], "boss" if kind == DOOR_BOSS else "shutter", lock))
            else:
                self.doors.append(((a, b), d["pos"], d["yaw"], "door", None))
        for (a, b), pos, *_ in self.doors:
            # (a door hung over its floor, a lip or a mouth: the way is on the higher of its two floors)
            under = [self.rooms[r].surface(cell_of(pos[0], pos[2]), pos[1], 2) for r in (a, b)]
            if all(u is not None and HOP < pos[1] - u[1] <= HUNG for u in under):
                pos[1] = max(u[1] for u in under)
            for r in (a, b):
                self.rooms[r].anchors.append((cell_of(pos[0], pos[2]), snap(pos[1])))
        for a, pa, b, pb in self.stairs:
            self.rooms[a].anchors.append((cell_of(pa[0], pa[2]), snap(pa[1])))
            got = self.rooms[b].surface(cell_of(pb[0], pb[2]), pb[1])
            self.rooms[b].anchors.append(got or (cell_of(pb[0], pb[2]), snap(pb[1])))

    def share(self):
        """A floor two rooms' models both cover (a pipe seen from both its ends), given to one: the room whose own
        things and ways are the nearer walk"""
        far, todo = {}, []
        def begin(r, cell, y):
            at = self.rooms[r].surface(cell, y, 2)
            if at is not None and abs(at[1] - y) <= LOOKED_AT and (r,) + at not in far:
                far[(r,) + at] = 0
                todo.append((r,) + at)

        for r in self.rooms:
            for a in r.read["actors"]:
                begin(r.index, cell_of(a["pos"][0], a["pos"][2]), a["pos"][1])
        for (a, b), pos, yaw, *_ in self.doors:
            dx, dz = math.sin(math.radians(yaw)) * 1.5 * CELL, math.cos(math.radians(yaw)) * 1.5 * CELL
            begin(a, cell_of(pos[0] - dx, pos[2] - dz), pos[1])
            begin(b, cell_of(pos[0] + dx, pos[2] + dz), pos[1])
        while todo:
            later = []
            for r, c, y in todo:
                for n in near(c):
                    for h in self.rooms[r].heights.get(n, ()):
                        if abs(h - y) <= HOP and (r, n, h) not in far:
                            far[(r, n, h)] = far[(r, c, y)] + 1
                            later.append((r, n, h))
            todo = later
        held = {}
        for r in self.rooms:
            for c, ys in r.heights.items():
                for y in ys:
                    held.setdefault((c, y), []).append(r.index)
        for (c, y), rooms in held.items():
            if len(rooms) > 1:
                best = min(rooms, key=lambda r: (far.get((r, c, y), 9999), r))
                for r in rooms:
                    if r != best:
                        left = [h for h in self.rooms[r].heights[c] if h != y]
                        self.rooms[r].heights[c] = left
                        if not left:
                            del self.rooms[r].heights[c]

    def switch(self, flag):
        """A switch flag of the game's as the project's: itself, or one that's kept through a stair"""
        if flag < SWITCH_KEPT:
            return flag
        if flag not in self.flags:
            self.flags[flag] = self.free_flag()
        return self.flags[flag]

    def free_flag(self):
        if not hasattr(self, "taken"):
            self.taken = set()
            for r in self.rooms:
                self.taken |= {d["params"] & 0x7F for d in r.read["doors"]}
                for a in r.read["actors"]:
                    at = FLAG_AT.get(a["actor"])
                    if at is not None:
                        self.taken.add((a["rot"][2] if at == "z" else a["params"] >> at) & 0x7F)
        n = next((n for n in range(1, SWITCH_KEPT) if n not in self.taken), None)
        need(n is not None, "this temple uses every switch flag", code="temple-flags")
        self.taken.add(n)
        return n

    # ------------------------------------------------------------------------------------- its floors

    def make_floors(self):
        self.floors, self.of = [], {}
        joined = {r for d in self.doors for r in d[0]} | {r for s in self.stairs for r in (s[0], s[2])}
        parted = {r.index: [p for cells in r.floors() for p in self.narrow(r, self.whole_part(r, cells))]
                  for r in self.rooms
                  if r.index in joined or r.index == self.entry_room()}
        self.fold(parted)
        for r in self.rooms:
            parts = parted.get(r.index, ())
            for k, cells in enumerate(parts):
                name = f"room{r.index + 1}" + (f"_{'abcdefgh'[k]}" if len(parts) > 1 else "")
                f = Floor(r, cells, name)
                self.floors.append(f)
                self.of.setdefault(r.index, []).append(f)
        need(len(self.floors) <= ROOMS_MAX, f"this temple comes to {len(self.floors)} rooms, past the maker's "
                                            f"{ROOMS_MAX}", code="temple-rooms")

    @staticmethod
    def narrow(r, cells):
        """A floor longer than a room can be, cut across where it's thinnest: a boat's river, a long bridge"""
        out, todo = [], [cells]
        while todo:
            p = todo.pop()
            k = next((k for k in (0, 1) if p and max(c[k] for c in p) - min(c[k] for c in p) >= SIDE_MAX - 4), None)
            if k is None:
                out.append(p)
                continue
            low, high = min(c[k] for c in p), max(c[k] for c in p)
            ways = [c[k] for c, _ in r.anchors if any(n in p for n in [c] + near(c))]
            third = (high - low) // 3

            def cost(t):
                return sum(1 for c in p if c[k] in (t, t + 1)) + 200 * any(abs(t - w) < 5 for w in ways)

            at = min(range(low + third, high - third + 1), key=lambda t: (cost(t), abs(2 * t - low - high)))
            for part in ({c: y for c, y in p.items() if c[k] < at}, {c: y for c, y in p.items() if c[k] > at + 1}):
                if len(part) >= SMALL:
                    todo.append(part)
        return out or [cells]

    @staticmethod
    def fold(parted):
        """Floors over one another made one again, where the temple has more rooms than a project can (its lair is one
        too): the two that hide the fewest cells of each other first, then the smallest"""
        while sum(len(parts) for parts in parted.values()) >= ROOMS_MAX:
            pairs = [(sum(1 for c in a if c in b), min(len(a), len(b)), r, i, j) for r, parts in parted.items()
                     for i, a in enumerate(parts) for j, b in enumerate(parts) if i < j]
            if not pairs:
                return
            _, _, r, i, j = min(pairs)
            a, b = parted[r][i], parted[r].pop(j)
            big, small = (a, b) if len(a) >= len(b) else (b, a)
            parted[r][i] = {**small, **big}

    @staticmethod
    def whole_part(r, cells):
        """A floor without what's far off it (a pipe's end seen from another room): the parts of it with a way on
        them, and what's within a cell or two of those"""
        left, bodies = set(cells), []
        while left:
            body, todo = set(), [left.pop()]
            while todo:
                c = todo.pop()
                body.add(c)
                for n in [(c[0] + i, c[1] + j) for i in range(-2, 3) for j in range(-2, 3)]:
                    if n in left:
                        left.discard(n)
                        todo.append(n)
            bodies.append(body)
        ways = [c for c, y in r.anchors if any(abs(cells.get(n, 9999) - y) <= 2 * HOP for n in [c] + near(c))]
        kept = [b for b in bodies if any(n in b for c in ways for n in [c] + near(c))] or [max(bodies, key=len)] \
            if bodies else []
        return {c: cells[c] for b in kept for c in b}

    def entry_room(self):
        for r in self.rooms:
            for s in r.read["spawns"]:
                if s["spawn"] == 0:
                    return r.index
        return 0

    def floor_near(self, room, pos):
        """The floor of a room a spot is on: the one with the nearest height beside it"""
        at, y = cell_of(pos[0], pos[2]), pos[1]

        def far(f):
            c = self.shifted(f, at)
            best = min((max(abs(i - c[0]), abs(j - c[1])) * 25 + abs(h - y) for (i, j), h in f.h.items()
                        if max(abs(i - c[0]), abs(j - c[1])) <= 6), default=None)
            return best if best is not None else 1000 + abs((sum(f.h.values()) / len(f.h) if f.h else y) - y)

        return min(self.of[room], key=far)

    # ------------------------------------------------------------------------------------- side by side

    def place(self):
        """Which doors stand between rooms side by side (self.ways), and which are stairs (self.links): locked ones
        first, each kept if its two groups of rooms fit together. The groups are then moved clear of each other"""
        self.ways, self.links = [], []
        order = {"boss": 0, "shutter": 1, "door": 1, "hall": 3}
        group = {f: [f] for f in self.floors}
        for rooms, pos, yaw, kind, lock in sorted(self.doors, key=lambda d: (not isinstance(d[4], dict), order[d[3]],
                                                                             d[4] is None)):
            floors = [self.floor_near(r, pos) for r in rooms]
            s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
            axis, sign = (0, 1 if s > 0 else -1) if abs(s) > abs(c) else (2, 1 if c > 0 else -1)
            t, u = (pos[0], pos[2]) if axis == 0 else (pos[2], pos[0])
            way = Way(kind, lock, axis, int(round(t / CELL)), int(round(u / 10.0)) * 10, snap(pos[1]), sign)
            way.floors = floors
            if any(w.floors in (floors, floors[::-1]) for w in self.ways) and lock is None:
                continue  # (a second plain door between the same two)
            if self.fits(way, group):
                self.fix(way)
                self.ways.append(way)
                a, b = group[floors[0]], group[floors[1]]
                if a is not b:
                    a += b
                    for f in b:
                        group[f] = a
            else:
                self.links.append(Link([floors[0], (cell_of(pos[0], pos[2]), way.y)],
                                       [floors[1], (cell_of(pos[0], pos[2]), way.y)]))
        for a, pa, b, pb in self.stairs:
            fa, fb = self.floor_near(a, pa), self.floor_near(b, pb)
            self.links.append(Link([fa, (cell_of(pa[0], pa[2]), snap(pa[1]))],
                                   [fb, (cell_of(pb[0], pb[2]), snap(pb[1]))]))
        self.whole()
        self.groups = []
        for f in self.floors:
            if not any(group[f] is g for g in self.groups):
                self.groups.append(group[f])
        # Moved: laid in rows, each group beside the last (the space is LAID cells wide)
        x = z = deep = 0
        for g in self.groups:
            cells = [c for f in g for c in f.h]
            cells += [c for w in self.ways if w.floors[0] in g for s in (0, 1) for c in w.cells(s)]
            west, north = min(c[0] for c in cells), min(c[1] for c in cells)
            wide, tall = max(c[0] for c in cells) - west + 1, max(c[1] for c in cells) - north + 1
            if x and x + wide > LAID:
                x, z, deep = 0, z + deep + GAP + 4, 0  # (4: room for a way cut outside it)
            self.move(g, x - west, z - north)
            x += wide + GAP + 4
            deep = max(deep, tall)
        self.south = z + deep + GAP + 4

    def whole(self):
        """A stair between two floors of one room wherever no way of the game's leads from one to the other"""
        while True:
            seen = {self.floor_near(self.entry_room(), self.entry_pos())}
            while True:
                more = {f for pair in [w.floors for w in self.ways] + [[e[0] for e in link.ends] for link in self.links]
                        if seen & set(pair) for f in pair} - seen
                if not more:
                    break
                seen |= more
            lost = [f for f in self.floors if f not in seen]
            pairs = [(abs(f.low() - g.low()), k, f, g) for k, f in enumerate(lost) for g in seen
                     if g.room is f.room and f.h and g.h]
            if not pairs:
                for f in lost:  # (nothing leads to it in the game either)
                    self.floors.remove(f)
                    self.of[f.room.index].remove(f)
                    if not self.of[f.room.index]:
                        del self.of[f.room.index]
                self.ways = [w for w in self.ways if w.floors[0] in seen]
                self.links = [link for link in self.links if link.ends[0][0] in seen]
                return
            _, _, f, g = min(pairs, key=lambda p: p[:2])
            a, b = min(((a, b) for a in f.h if a not in f.fixed for b in g.h if b not in g.fixed),
                       key=lambda p: (abs(p[0][0] - p[1][0]) + abs(p[0][1] - p[1][1]), p),
                       default=(min(f.h), min(g.h)))
            self.links.append(Link([g, (b, g.h[b])], [f, (a, f.h[a])]))

    def entry_pos(self):
        read = next(r for r in self.rooms if r.index == self.entry_room()).read
        return next((s["pos"] for s in read["spawns"] if s["spawn"] == 0), [0, 0, 0])

    def move(self, group, dx, dz):
        for f in group:
            f.shift = (dx, dz)
            f.h = {(i + dx, j + dz): y for (i, j), y in f.h.items()}
            f.fixed = {(i + dx, j + dz) for i, j in f.fixed}
            f.flat = {(i + dx, j + dz) for i, j in f.flat}
        for w in self.ways:
            if w.floors[0] in group:
                w.line += dx if w.axis == 0 else dz
                w.u += (dz if w.axis == 0 else dx) * CELL
        for link in self.links:
            for end in link.ends:
                if end[0] in group:
                    (i, j), y = end[1]
                    end[1] = ((i + dx, j + dz), y)

    def shifted(self, f, c):
        return c[0] + f.shift[0], c[1] + f.shift[1]

    def fits(self, way, group):
        """Whether a door's flat floors are free, and the rooms it would bring together can stand so"""
        a, b = way.floors
        if a is b:
            return False
        mine = [set(way.cells(0)), set(way.cells(1))]
        for w in self.ways:
            for side in (0, 1):
                theirs = set(w.cells(side))
                for k in (0, 1):
                    reach = mine[k] | {n for c in mine[k] for n in near(c)}
                    if w.floors[side] is way.floors[k]:
                        if any(c in mine[k] for c in theirs) and w.y != way.y:
                            return False
                    elif reach & theirs and group[w.floors[side]] in (group[a], group[b]):
                        return False
        if group[a] is group[b]:
            return True
        for f in group[a]:
            for g in group[b]:
                if self.clash(f, g):
                    return False
        return True

    def clash(self, f, g):
        """Whether two rooms are too much in each other's place to be parted by a wall"""
        (l0, h0), (l1, h1) = self.span(f), self.span(g)
        if l0 >= h1 or l1 >= h0:
            return False
        both = sum(1 for c in f.h if c in g.h)
        held = sum(1 for c in f.h if c in g.h and c in f.fixed and c in g.fixed)
        small, large = sorted((len(f.h), len(g.h)))
        return held > 0 or both * 3 > large or (both * 4 > small and small >= 60)

    def span(self, f):
        """A room's heights, its floor to its walls' top, under the floor over it where it's one of a tall room's"""
        low, high = f.span()
        over = [g.low() for g in self.of.get(f.room.index, []) if g is not f and g.low() > f.high()]
        return low, min([high] + over)

    def fix(self, way):
        """A door's flat floor put in both its rooms"""
        for side in (0, 1):
            f = way.floors[side]
            for c in way.cells(side):
                f.h[c] = way.y
                f.fixed.add(c)
                f.flat.add(c)

    def between(self, f, g, a, b):
        """Whether a way of rooms f and g stands on the line between their cells a and b"""
        axis = 0 if a[0] != b[0] else 2
        line = max(a[0], b[0]) if axis == 0 else max(a[1], b[1])
        return any(w.axis == axis and w.line == line and w.floors in ([f, g], [g, f]) for w in self.ways)

    def part(self):
        """Rooms that overlap or touch with no way between them, parted: the cell goes from the one that can spare it"""
        for f in self.floors:
            f.level()
            if self.plan.get("blocks"):
                f.blocks()
        for i, f in enumerate(self.floors):
            for g in self.floors[i + 1:]:
                (l0, h0), (l1, h1) = self.span(f), self.span(g)
                if l0 >= h1 or l1 >= h0:
                    continue
                for c in sorted(f.h):
                    if c not in f.h:
                        continue
                    for n in [c] + near(c):
                        if n not in g.h or c not in f.h or (n != c and self.between(f, g, c, n)):
                            continue
                        spare = f if (c in f.h and c not in f.fixed and (n in g.fixed or len(f.h) >= len(g.h))) else g
                        cell = c if spare is f else n
                        if cell not in spare.fixed:
                            del spare.h[cell]
        # Water, once each room has its own floor
        for f in self.floors:
            ways = [w.y for w in self.ways if f in w.floors] + \
                   [y for link in self.links for e, (_, y) in link.ends if e is f]
            boxes = [dict(w, x=w["x"] + f.shift[0] * CELL, z=w["z"] + f.shift[1] * CELL) for w in f.room.read["water"]]
            f.flood(boxes, min(ways) if ways else None)
            f.pools()
            f.smooth()

    def claim(self, f, cell):
        """A cell for room f, taken from the rooms beside it that can spare it"""
        (l0, h0) = self.span(f)
        for g in self.floors:
            l1, h1 = self.span(g)
            if g is not f and l0 < h1 and l1 < h0:
                for n in [cell] + near(cell):
                    if n in g.h and n not in g.fixed and (n == cell or not self.between(f, g, cell, n)):
                        del g.h[n]
                        g.water.pop(n, None)

    def free(self, f, held=False):
        """Which cells outside room f may be dug for it: clear of every room beside it (`held`: of what they can't
        spare: Dungeon.claim)"""
        (l0, h0) = self.span(f)
        others = []
        for g in self.floors:
            if g is not f:
                l1, h1 = self.span(g)
                if l0 < h1 and l1 < h0:
                    others.append(g)

        near_them = set()
        for g in others:
            for c in g.fixed if held else g.h:
                near_them.add(c)
                near_them.update(near(c))
        return lambda c: c not in near_them

    # ------------------------------------------------------------------------------------- walkable

    def join(self):
        """Every room walkable between its ways, its stairs and where Link first comes in"""
        entry = next((r for r in self.rooms if r.index == self.entry_room()), self.rooms[0])
        spawn = next((s for s in entry.read["spawns"] if s["spawn"] == 0), None)
        pos = spawn["pos"] if spawn else [0, 0, 0]
        self.entry = self.floor_near(entry.index, pos)
        self.entry_cell = self.stand(self.entry, self.shifted(self.entry, cell_of(pos[0], pos[2])), pos[1])
        self.entry_yaw = (spawn or {}).get("yaw") or 0
        self.entry.fixed.add(self.entry_cell)
        self.entry.flat.add(self.entry_cell)
        for f in self.floors:
            f.ends = [w.step(side) for w in self.ways for side in (0, 1) if w.floors[side] is f]
            if f is self.entry:
                f.ends.insert(0, self.entry_cell)
            if f.ends:
                f.start = f.ends[0]
        for link in list(self.links):
            self.stair(link)
        for f in self.floors:
            if f.start is None and f.h:
                f.start = max(f.h, key=lambda c: sum(n in f.h for n in near(c)))
            for end in list(f.ends):
                if not f.carve(end, self.free(f)):
                    self.climb(f, end)
            if f.start is not None:
                f.open_up(self.free(f))
        self.reach()

    def settle(self):
        """What was cut or left out moved some rooms' heights: those that touch now, parted again"""
        for i, f in enumerate(self.floors):
            for g in self.floors[i + 1:]:
                (l0, h0), (l1, h1) = self.span(f), self.span(g)
                if l0 >= h1 or l1 >= h0:
                    continue
                for c in sorted(f.h):
                    for n in [c] + near(c):
                        if c not in f.h or n not in g.h or n != c and self.between(f, g, c, n):
                            continue
                        spare, cell = (f, c) if c not in f.fixed else (g, n)
                        if cell not in spare.fixed:
                            del spare.h[cell]
                            spare.water.pop(cell, None)

    def reach(self):
        self.settle()
        for f in self.floors:
            f.seen = f.reached() if f.start is not None else {}
            f.prune()
            f.seen = f.reached() if f.start is not None else {}
            f.traps()

    def by_hall(self, f, c):
        """Whether a cell is where an open way (the game's En_Holl) is at work: put there by a stair, Link would be
        taken for one who has just come through it, and get the room on its other side"""
        return any(w.kind == "hall" and f in w.floors and w.near(c) for w in self.ways)

    def halls(self):
        """An open way is a sliding door where it can't be kept clear of: a stair comes out by it all the same (there's
        nowhere else in its room), or the room's so small that it's at work all over it"""
        for w in self.ways:
            if w.kind == "hall" and (any(link.ends[k][0] in w.floors and w.near(link.out[k])
                                         for link in self.links for k in (0, 1) if link.out[k]) or
                                     any(all(w.near(c) for c in f.seen if c not in f.water and
                                             all(n in f.seen for n in near(c))) for f in w.floors)):
                w.kind = "shutter"

    def stand(self, f, cell, y, clear=1):
        """The dry cell of f nearest a spot, with its neighbours round it, none of them a way's floor"""
        def cost(c):
            d = max(abs(c[0] - cell[0]), abs(c[1] - cell[1]))
            open_ = sum(1 for n in near(c) if n in f.h and n not in f.water and f.h[n] == f.h[c] and n not in f.pads)
            return d * 40 + abs(f.h[c] - y) + (120 if open_ < clear else 0) + (400 if c in f.fixed else 0) + \
                (300 if self.by_hall(f, c) else 0)

        cells = [c for c in f.h if c not in f.water and c not in f.pads]
        if not cells:
            f.h[cell] = snap(y)
            return cell
        return min(sorted(cells), key=cost)

    def stair(self, link):
        """A stair's pad and the cell before it, on each of its floors"""
        for k, (f, (cell, y)) in enumerate(link.ends):
            pad = self.stand(f, cell, y)
            beside = [n for n in near(pad) if n not in f.pads and (n in f.h or self.free(f, held=True)(n))]
            beside.sort(key=lambda n: (self.by_hall(f, n), n not in f.h, n in f.water, abs(f.h.get(n, 1000) - f.h[pad]),
                                       -sum(m in f.h and m not in f.water for m in near(n))))
            need(beside, f"{f.name} has no floor for a stair", code="temple-stair")
            out = beside[0]
            self.claim(f, out)
            if out not in f.fixed:
                f.h[out] = f.h[pad]
                f.water.pop(out, None)
            f.pads[pad] = link
            f.fixed |= {pad, out}
            f.flat |= {pad, out}
            link.pad[k], link.out[k] = pad, out
            f.ends.append(out)
            if f.start is None:
                f.start = out

    def climb(self, f, end):
        """A part of a floor no slope reaches: a stair of its own up to it"""
        link = Link([f, (f.start, f.h[f.start])], [f, (end, f.h[end])])
        part = f.reached(end)
        room_for = self.free(f, held=True)
        for k, cells in enumerate((f.reached(), part)):
            free = [c for c in cells if c not in f.water and c not in f.pads and c not in f.fixed]
            pick = None
            for pad in sorted(free, key=lambda c: (self.by_hall(f, c), sum(n in f.h for n in near(c)), c)):
                out = next((n for n in near(pad) if n in cells and n not in f.water and f.h[n] == f.h[pad] and
                            n not in f.pads), None)
                if out is not None:
                    pick = (pad, out)
                    break
            if pick is None:  # (two cells of floor made beside it, taken from a room that can spare them)
                pick = next(((pad, out) for c in sorted(cells) if c not in f.water and c not in f.pads
                             for out in near(c) if out not in f.h and room_for(out)
                             for pad in near(out) if pad not in f.h and room_for(pad)), None)
                if pick is None:
                    self.notes.append(f"A corner of {f.name} can't be reached")
                    f.ends.remove(end)
                    return
                y = f.h[next(c for c in near(pick[1]) if c in cells)]
                for c in pick:
                    self.claim(f, c)
                    f.h[c] = y
            pad, out = pick
            f.pads[pad] = link
            f.fixed |= {pad, out}
            f.flat |= {pad, out}
            link.pad[k], link.out[k] = pad, out
        self.links.append(link)
        f.jumps[link.out[0]], f.jumps[link.out[1]] = link.out[1], link.out[0]


# ---------------------------------------------------------------------------------------------------------------------
# What's in the rooms


class Furnish:
    """A scene's things put in its rooms as the maker's own kinds"""

    def __init__(self, dungeon, rt, notes):
        self.d, self.rt, self.notes = dungeon, rt, notes
        self.items = {v: k for k, v in rt.values.items() if k.startswith("GI_") and k != "GI_MAX"}
        for n, name in ((STRAY_FAIRY, "GI_STRAY_FAIRY"), (MAP, "GI_MAP"), (COMPASS, "GI_COMPASS")):
            self.items.setdefault(n, name)
        self.enemies = {}
        for name, (actor, _, variants) in puzzles.ENEMIES.items():
            if name != "gibdo":
                self.enemies[actor] = (name, {puzzles.value_of(rt, v) & 0xFFFF: k for k, v in variants.items()},
                                       next(iter(variants)))
        self.drops = {v: k for k, v in puzzles.DROPS.items()}
        self.pickups = {rt.value(v): k for k, v in puzzles.PICKUPS.items() if rt.has(v)}
        self.minis = []
        self.chests, self.collected = set(), set()

    def run(self):
        d = self.d
        for r in d.rooms:
            if r.index not in d.of:
                continue
            tilted = "SCENE_INISIE" in d.scene
            actors = [a for a in r.read["actors"] if not (tilted and a["rot"][0] == UPSIDE_DOWN)]
            order = {"ACTOR_EN_BOX": 0, "ACTOR_OBJ_SWITCH": 1, "ACTOR_OBJ_LIGHTSWITCH": 1, "ACTOR_OBJ_SYOKUDAI": 2}
            for a in sorted(actors, key=lambda a: order.get(a["actor"], 3)):
                f = d.floor_near(r.index, a["pos"])
                call = getattr(self, "do_" + (a["actor"] or "ACTOR_")[len("ACTOR_"):].lower(), None)
                if call is not None:
                    call(f, a, a["params"])
                else:
                    self.creature(f, a)

    def spot(self, f, a, solid=True, wet=False, reach=14, must=False, off=0):
        """The free flat cell nearest a thing's place that Link reaches (`solid`: not the only way through; `must`: a
        niche for it where there's none; `off`: this many cells from where he comes in by a stair)"""
        c0 = self.d.shifted(f, cell_of(a["pos"][0], a["pos"][2]))
        y = a["pos"][1]
        lands = [link.out[k] for link in self.d.links for k in (0, 1) if link.ends[k][0] is f] if off else ()
        cells = []
        for c in f.seen:
            if (c in f.water) != wet or c in f.used or c in f.flat or c in f.pads:
                continue
            dist = max(abs(c[0] - c0[0]), abs(c[1] - c0[1]))
            if off and any(max(abs(c[0] - e[0]), abs(c[1] - e[1])) < off for e in lands):
                continue
            if dist <= reach:
                cells.append((dist * 40 + abs(f.h[c] - y) * 0.7, c))
        for _, c in sorted(cells)[:40]:
            if solid and not f.whole_without(c):
                continue
            return c
        return self.niche(f, c0, y) if must else None

    def niche(self, f, c0, y):
        """A cell of floor more in a wall nearest a spot, for what must have a place in a room of walkways"""
        free = self.d.free(f)
        spots = [(max(abs(n[0] - c0[0]), abs(n[1] - c0[1])) * 40 + abs(f.h[c] - y) * 0.7, n, c) for c in f.seen
                 if c not in f.water and c not in f.used and c not in f.flat and c not in f.pads
                 for n in near(c) if n not in f.h and free(n) and sum(m in f.h for m in near(n)) == 1]
        if not spots:
            return None
        _, n, c = min(spots)
        f.h[n] = f.h[c]
        f.seen[n] = c
        return n

    def put(self, f, cell, thing, solid=False):
        f.used.add(cell)
        if solid:
            f.solid.add(cell)
            if cell not in f.face:
                beside = [n for n in near(cell) if n in f.seen and n not in f.solid and n not in f.water]
                if beside:
                    f.face[cell] = min(beside, key=lambda n: (abs(f.h[n] - f.h[cell]), n))
        thing = dict(thing)
        kind = thing.pop("kind")
        f.puts.append((cell, dict({"kind": kind}, **thing)))

    # ------------------------------------------------------------------------------------- each kind

    def do_en_box(self, f, a, p):
        kind, item, flag = p >> 12, (p >> 5) & 0x7F, p & 0x1F
        cell = self.spot(f, a, reach=40, must=True)
        if cell is None:
            self.notes.append(f"A chest of {f.name} had no floor to stand on")
            return
        name = self.items.get(item, "GI_RUPEE_RED")
        name = CHEST_FOR.get(name, name)
        while flag in self.chests:
            flag = (flag + 1) % 32
        self.chests.add(flag)
        put = {"kind": "chest", "yaw": self.facing(f, cell, a["yaw"] or 0), "item": name, "flag": flag}
        if kind == CHEST_ORNATE:
            put["size"] = "ornate"
        elif kind in CHEST_BIG:
            put["size"] = "big"
        if kind in CHEST_CLEAR:
            put["appear"] = "cleared"
        elif kind in CHEST_SWITCH:
            put["appear"] = {"switch": self.d.switch(a["rot"][2] & 0x7F)}
        self.put(f, cell, put, solid=True)

    def facing(self, f, cell, yaw):
        """A chest's yaw: the way it faced, turned to where Link can stand before it"""
        best = None
        for (dx, dz), y in zip(SIDES, (90, 270, 0, 180)):
            n = (cell[0] + dx, cell[1] + dz)
            if n in f.seen and n not in f.water and n not in f.used and abs(f.h[n] - f.h[cell]) <= STEP:
                off = abs((yaw - y + 180) % 360 - 180)
                if best is None or off < best[0]:
                    best = (off, y, n)
        if best is None:
            return int(yaw)
        f.face[cell] = best[2]
        f.flat.add(best[2])
        return best[1]

    def do_obj_switch(self, f, a, p):
        flag = self.d.switch((p >> 8) & 0x7F)
        cell = self.spot(f, a, solid=(p & 7) not in SWITCH_FLOOR, reach=40, must=True)
        if cell is None:
            return
        f.sets.add(flag)
        if (p & 7) in SWITCH_FLOOR:
            put = {"kind": "switch", "flag": flag}
            if (p & 7) == 5:
                put["big"] = True
            self.put(f, cell, put)
        else:
            self.crystal(f, cell, flag)

    def crystal(self, f, cell, flag):
        """An eye or a crystal switch: the crystal's model, struck by anything, low enough for a sword"""
        if self.rt.model(SWITCH_MODEL) is None:
            self.put(f, cell, {"kind": "switch", "flag": flag})
            return
        self.put(f, cell, {"kind": "thing", "model": SWITCH_MODEL, "scale": CRYSTAL_SCALE(self.rt), "solid": "round",
                           "hit": "flag", "flag": {"switch": flag}}, solid=True)

    def do_obj_lightswitch(self, f, a, p):
        cell = self.spot(f, a, reach=40, must=True)
        if cell is not None and (p >> 4) & 3 != 3:
            flag = self.d.switch((p >> 8) & 0x7F)
            f.sets.add(flag)
            self.crystal(f, cell, flag)

    def do_obj_syokudai(self, f, a, p):
        cell = self.spot(f, a)
        if cell is None:
            return
        kind, flag = p >> 12, p & 0x7F
        if flag != 0x7F and kind == 1:
            flag = self.d.switch(flag)
            if flag in f.torches:
                self.put(f, cell, {"kind": "torch", "lit": "lit"}, solid=True)  # (a group's: one of them sets it)
                return
            f.torches.add(flag)
            f.sets.add(flag)
            self.put(f, cell, {"kind": "torch", "lit": "sets_switch", "flag": flag}, solid=True)
        elif flag != 0x7F and kind == 0:
            self.put(f, cell, {"kind": "torch", "lit": "by_switch", "flag": self.d.switch(flag)}, solid=True)
        else:
            self.put(f, cell, {"kind": "torch", "lit": "lit" if p & 0x800 else "unlit"}, solid=True)

    def do_obj_roomtimer(self, f, a, p):
        flag = self.d.switch((p >> 9) & 0x7F)
        cell = self.spot(f, a, solid=False)
        if cell is not None:
            f.cleared.append(flag)
            self.put(f, cell, {"kind": "event", "when": {"cleared": True}, "then": {"set": {"switch": flag}}})

    def pots(self, f, a, thing, solid=False):
        n = sum(1 for _, t in f.puts if t["kind"] in ("pot", "crate"))
        cell = self.spot(f, a, solid=solid, reach=6) if n < POTS_A_ROOM else None
        if cell is not None:
            self.put(f, cell, thing, solid=solid)

    def drop(self, p, flag):
        out = {"drop": self.drops.get(p & 0x1F, "rupee_green")}
        if 0 < flag < 0x80 and flag not in self.collected:
            self.collected.add(flag)
            out["flag"] = flag
        return out

    def do_obj_tsubo(self, f, a, p):
        self.pots(f, a, dict(kind="pot", **self.drop(p, 0)))

    do_en_tubo_trap = do_obj_tsubo

    def do_obj_kibako(self, f, a, p):
        self.pots(f, a, dict(kind="crate", **self.drop(p, 0)), solid=True)

    do_obj_taru = do_obj_kibako

    def do_obj_kibako2(self, f, a, p):
        self.pots(f, a, dict(kind="crate", **self.drop(p, 0)), solid=True)

    def do_en_item00(self, f, a, p):
        name = self.pickups.get(p & 0xFF)
        cell = self.spot(f, a, solid=False, reach=6)
        if name and cell is not None and name not in puzzles.KEY_PICKUPS + ("heart_piece",):
            self.put(f, cell, {"kind": "pickup", "item": name})

    def do_obj_oshihiki(self, f, a, p):
        cell = self.spot(f, a, reach=4)
        if cell is not None and all(n in f.seen for n in near(cell)) and "block" not in f.kinds:
            f.kinds.add("block")
            self.put(f, cell, {"kind": "block", "size": "small"}, solid=True)

    def creature(self, f, a):
        actor = a["actor"]
        small = a.get("small_boss") or SMALL_BOSSES.get(actor)
        if small:
            if "boss" not in f.kinds:
                cell = self.spot(f, a, solid=False, reach=20)
                if cell is not None:
                    f.kinds.add("boss")
                    self.minis.append((f, cell, small))
                    f.used.add(cell)
            return
        got = a.get("stand") or STANDINS.get(actor)
        if got is None:
            if actor not in self.enemies:
                return
            name, by_params, first = self.enemies[actor]
            got = (name, by_params.get(a["params"], first))
        name, variant = got
        wet = name in SWIMMERS
        kinds = {t[t["kind"]] for _, t in f.puts if t["kind"] in FOES}
        if f.enemies >= ENEMIES_A_ROOM or (name not in kinds and len(kinds) >= KINDS_A_ROOM):
            return
        cell = self.spot(f, a, solid=False, wet=wet, reach=10, off=CALM)
        if cell is None:
            return
        f.enemies += 1
        self.put(f, cell, {"kind": "creature", "creature": name} if variant is None else
                 {"kind": "enemy", "enemy": name, "variant": variant})


def boss_of(key, cards):
    """One of fighters.py's bosses as a room's, his attacks cards of the project's (`cards`), so that each can be opened
    and changed. One hurt only once he's knocked down is hurt as he rests too: what knocks him down may not be Link's yet"""
    fighter = FIGHTERS[key]
    fight = fighter.get("boss") or {"health": 10, "phases": [{"cards": fighter["cards"], "order": "random", "pause": 45}]}
    phases = []
    for phase in fight["phases"]:
        deck = []
        for card in phase["cards"]:
            stem = f"{key}_{card['kind']}"
            same = next((n for n, c in cards.items() if n.startswith(stem) and c == card), None)
            if same is None:
                same = next(n for n in (stem, *(f"{stem}_{k}" for k in range(2, 99))) if n not in cards)
                cards[same] = dict(card)
            deck.append(same)
        phases.append(dict(phase, cards=deck))
    out = {"kind": "boss", "yaw": 0, "look": key, "scale": fighter.get("boss_size", 1),
           "health": fight["health"], "phases": phases}
    tough = fighter.get("tough") or {}
    if tough.get("armour") == "down":
        out["tough"] = dict(tough, armour="opening")
    return out


def CRYSTAL_SCALE(rt):
    """The crystal's size: about 50 tall, whatever its model's own units"""
    m = rt.model(SWITCH_MODEL)
    tall = (m["box"][4] - m["box"][1]) * m["scale"]
    return round(max(0.02, min(10.0, 50.0 / tall)), 2) if tall > 0 else 1.0


# ---------------------------------------------------------------------------------------------------------------------
# Played on paper


class Solver:
    """The scene as a player goes through it: what's reached with the small keys used on a set of doors, and what must
    be opened so that it can always be finished"""

    def __init__(self, dungeon, notes):
        self.d, self.notes = dungeon, notes

    def beatable(self, f):
        """Whether a room has something to beat, all of it with a sword"""
        foes = [t for _, t in f.puts if t["kind"] in FOES]
        return bool(foes) or "boss" in f.kinds

    def explore(self, opened):
        """(rooms reached, flags set, small keys found, whether the boss key is, the key doors reached unopened)"""
        d = self.d
        rooms, flags = {d.entry}, set()
        while True:
            before = (len(rooms), len(flags))
            keys, boss = 0, False
            for f in rooms:
                flags |= f.sets
                if self.beatable(f):
                    flags |= set(f.cleared)
                flags |= set(f.enter)
                for _, t in f.puts:
                    if t["kind"] == "chest" and self.there(f, t, flags):
                        keys += t["item"] == "GI_KEY_SMALL"
                        boss = boss or t["item"] == "GI_KEY_BOSS"
            locked = []
            for w in d.ways:
                a, b = w.floors
                if (a in rooms) == (b in rooms):
                    continue
                lock = w.lock
                if w.kind == "boss":
                    ok = b in rooms and boss
                elif isinstance(lock, dict) and "key" in lock:
                    ok = lock["key"] in opened
                    if not ok:
                        locked.append(w)
                elif isinstance(lock, dict):
                    ok = lock["switch"] in flags or a in rooms
                else:
                    ok = lock != "clear" or a in rooms or self.beatable(b)
                if ok:
                    rooms |= {a, b}
            for link in d.links:
                a, b = link.ends[0][0], link.ends[1][0]
                if a in rooms or b in rooms:
                    rooms |= {a, b}
            if (len(rooms), len(flags)) == before:
                return rooms, flags, keys, boss, locked

    def there(self, f, t, flags):
        appear = t.get("appear")
        if appear is None:
            return True
        return self.beatable(f) if appear == "cleared" else appear["switch"] in flags

    def run(self, goals):
        """Locks opened until every order of the small keys goes on, and everything's reached: first what waits for a
        switch nothing here sets (the game's by a thing of its own: it waits for the room's creatures instead, where
        it has some), then whatever still shuts Link out"""
        d = self.d
        set_ = {flag for f in d.floors for flag in f.sets | set(f.enter) | (set(f.cleared) if self.beatable(f) else set())}
        for f in d.floors:
            for _, t in f.puts:
                if t["kind"] == "chest" and isinstance(t.get("appear"), dict) and t["appear"]["switch"] not in set_:
                    self.instead(t, "appear", f, f"A chest of {f.name}")
        for w in d.ways:
            if w.kind != "boss" and isinstance(w.lock, dict) and w.lock.get("switch", next(iter(set_), None)) not in set_:
                lock = {"lock": w.lock}
                self.instead(lock, "lock", w.floors[1], f"The door between {w.floors[0].name} and {w.floors[1].name}")
                w.lock = lock.get("lock")
        for _ in range(200):
            stuck = self.stuck()
            if stuck is not None:
                stuck.lock = None
                self.notes.append(f"The door between {stuck.floors[0].name} and {stuck.floors[1].name} isn't locked")
                continue
            keys = {w.lock["key"] for w in d.ways if w.kind != "boss" and isinstance(w.lock, dict) and "key" in w.lock}
            rooms, flags, _, boss, _ = self.explore(keys)
            shut = [w for w in d.ways if (w.floors[0] in rooms) != (w.floors[1] in rooms)]
            barred = next((w for w in shut if w.kind != "boss"), None)
            if barred is not None:
                barred.lock = None
                self.notes.append(f"The door between {barred.floors[0].name} and {barred.floors[1].name} isn't barred")
                continue
            hidden = [(f, t) for f in rooms for _, t in f.puts if t["kind"] == "chest" and not self.there(f, t, flags)]
            if hidden:
                for f, t in hidden:
                    del t["appear"]
                    self.notes.append(f"A chest of {f.name} is there from the start")
                continue
            if not shut:
                break
            far = self.ways_from_entry()
            f = max(rooms - set(goals), key=lambda f: (len(f.seen) >= 2 * SMALL, far.get(f, 0), f.name))
            self.notes.append(f"The boss key is in {f.name}")
            self.key(f, "GI_KEY_BOSS")
        return self

    def ways_from_entry(self):
        """{Floor: how many doors and stairs it is from where Link comes in}"""
        d = self.d
        pairs = [w.floors for w in d.ways if w.kind != "boss"] + [[e[0] for e in link.ends] for link in d.links]
        far, todo = {d.entry: 0}, [d.entry]
        while todo:
            f = todo.pop(0)
            for a, b in pairs:
                for g in ((b,) if a is f else (a,) if b is f else ()):
                    if g not in far:
                        far[g] = far[f] + 1
                        todo.append(g)
        return far

    def instead(self, thing, key, f, what):
        """What waits for a switch nothing sets: for its room's creatures, or for nothing"""
        if self.beatable(f):
            thing[key] = "cleared" if key == "appear" else "clear"
            self.notes.append(f"{what} waits for {f.name}'s creatures")
        else:
            del thing[key]
            self.notes.append(f"{what} is there from the start" if key == "appear" else f"{what} isn't barred")

    def key(self, f, item):
        cell = next((c for c in sorted(f.seen, key=lambda c: -sum(n in f.seen for n in near(c)))
                     if c not in f.used and c not in f.flat and c not in f.water), None)
        need(cell is not None, "no room for the boss key", code="temple-key")
        used = {t["flag"] for g in self.d.floors for _, t in g.puts if t["kind"] == "chest"}
        f.used.add(cell)
        f.puts.append((cell, {"kind": "chest", "yaw": 0, "item": item, "size": "big",
                              "flag": next(n for n in range(32) if n not in used)}))

    def stuck(self):
        """A door locked by a small key a player could find themself with none for, whatever order they opened the
        others in, or None"""
        seen, todo = set(), [frozenset()]
        while todo:
            opened = todo.pop()
            if opened in seen:
                continue
            seen.add(opened)
            _, _, keys, _, locked = self.explore(opened)
            if locked and keys <= len(opened):
                return locked[0]
            for w in locked:
                todo.append(opened | {w.lock["key"]})
        return None


# ---------------------------------------------------------------------------------------------------------------------
# The project


class Builder:
    def __init__(self, S, rt, id, plan):
        self.S, self.rt, self.id, self.plan, self.notes = S, rt, id, plan, []

    def project(self):
        rt, plan = self.rt, self.plan
        title = name_of(rt, plan)
        lair = plan["lair"]
        boss_title = scene_name(rt, plan, lair).split("'s ")[0]
        out = {"format": "maker-2", "name": title,
               "about": f"{title}, read from your own copy of the game and built again of the maker's own parts: every "
                        "wall, chest and creature can be changed. Its doors, keys and switches are the game's; where "
                        "the game asks for a form or an item to get somewhere, there are slopes and stairs",
               "text": {"boss_title": {"text": boss_title, "box": "title"}},
               "flags": ["boss_beaten", "boss_heart"],
               "cards": {},
               "start": {"scene": "temple", "spawn": 0}, "scenes": []}
        parts = []
        for n, scene in enumerate(plan["scenes"]):
            d = Dungeon(self.S, rt, scene, plan, n, self.notes)
            last = n == len(plan["scenes"]) - 1
            if last:
                self.lair(d, lair, out["cards"])
            d.reach()
            d.halls()
            f = Furnish(d, rt, self.notes)
            f.run()
            mini = "oot:mini_boss" if self.plan.get("game") == "oot" else "NA_BGM_MINI_BOSS"
            for floor, cell, key in f.minis:
                flag = f"beaten_{floor.name}" + (f"_{n + 1}" if n else "")
                out["flags"].append(flag)
                floor.puts.append((cell, dict(boss_of(key, out["cards"]), music=mini,
                                              reward={"flag": flag})))
            self.locks(d)
            Solver(d, self.notes).run([d.lair] if last else [])
            self.sticks(d)
            parts.append(d)
        papers = Papers(self.S, plan.get("game", "mm"), plan.get("papers", plan["scenes"][0]))
        for n, d in enumerate(parts):
            title_key = "title" if n == 0 else f"title_{n + 1}"
            name = scene_name(rt, plan, d.scene)
            if len(name) > TITLE_WIDE:
                name = "\n".join(name.rsplit(" ", 1))
            out["text"][title_key] = {"text": name}
            out["scenes"].append(Writer(d, plan, n, title_key, parts, papers).scene())
        out["places"] = [dict(TOWN_DOOR, to={"scene": "temple", "spawn": 0})]
        return out, list(dict.fromkeys(self.notes))

    def lair(self, d, scene, cards):
        """The boss's arena, from its own scene, past the boss door's little room: a stair leads to it"""
        room = max((Room(len(d.rooms), r) for r in read_rooms(self.S, self.rt, self.plan, scene)),
                   key=lambda r: len(r.heights))
        # (an arena bigger than a room can be, or a sea with a rock in it: its middle, at the height most of it has)
        disc = {(i, j) for i in range(-10, 10) for j in range(-10, 10) if (i + 0.5) ** 2 + (j + 0.5) ** 2 <= 101}
        near_ = {c: y for c, ys in room.heights.items() if c in disc for y in ys[:1]}
        level = max(sorted(set(near_.values())), key=list(near_.values()).count) if near_ else 0
        cells = {c: level for c, y in near_.items() if abs(y - level) <= 2 * HOP}
        if len(cells) * 2 < len(disc):
            cells = {c: level for c in disc}
        f = Floor(room, cells, "lair")
        boss = next((w for w in d.ways if w.kind == "boss"), None)
        if boss is not None:
            ante, step, out, y = boss.floors[0], boss.step(0), boss.step(1), boss.y
        else:  # (no boss door: the lair is past the loading zone of the game's own way to it)
            at = next((r.read["way_on"] for r in d.rooms if r.index in d.of and r.read.get("way_on")), None)
            need(at is not None, "this temple has no way to its boss", code="temple-boss")
            ante = d.floor_near(next(r.index for r in d.rooms if r.index in d.of and r.read.get("way_on")), at)
            step, y = d.shifted(ante, cell_of(at[0], at[2])), snap(at[1])
        edge, down = -min(c[0] for c in cells), d.south - min(c[1] for c in cells)
        f.h = {(i + edge, j + down): y for (i, j), y in f.h.items()}
        f.shift = (edge, down)
        south = max(c[1] for c in f.h)
        mid = [c for c in f.h if c[1] == south]
        pad = min(mid, key=lambda c: abs(c[0] - edge))
        link = Link([ante, (step, y)], [f, (pad, level)])
        d.floors.append(f)
        d.of[room.index] = [f]
        d.lair, d.boss_cell = f, None
        # (the ante room deep enough for its stair)
        far = [c for c in ante.h if c not in ante.fixed]
        if far and boss is not None:
            c = max(sorted(far), key=lambda c: abs(c[0] - step[0]) + abs(c[1] - step[1]))
            link.ends[0][1] = (c, ante.h[c])
        elif boss is not None:  # (no more than its boss door's floor: dug deeper, for a stair)
            free = d.free(ante)
            for c in boss.cells(0)[-PAD_DEEP * 2:]:
                for k in range(1, 4):
                    n = (c[0] + k * (step[0] - out[0]), c[1] + k * (step[1] - out[1]))
                    if n not in ante.h and free(n):
                        ante.h[n] = ante.h[step]
                        link.ends[0][1] = (n, ante.h[n])
        d.links.append(link)
        d.stair(link)
        for floor in (ante, f):
            for end in list(floor.ends):
                if not floor.carve(end, d.free(floor)):
                    d.climb(floor, end)
        cells = [c for c in f.h if c not in f.fixed]
        d.boss_cell = min(sorted(cells), key=lambda c: abs(c[0] - edge) + abs(c[1] - (south - 14)))
        f.used.add(d.boss_cell)
        f.kinds.add("boss")
        f.puts.append((d.boss_cell, dict(
            boss_of(self.plan["boss"], cards), title="boss_title", music=self.plan.get("boss_music", "NA_BGM_BOSS"),
            reward={"flag": "boss_beaten", "heart": "boss_heart", "warp": "back"})))

    def locks(self, d):
        """The locks the maker's doors have: a door the game opens only from one side opens for good once Link has been
        in the room behind it; a door that waits for a room to be cleared waits only for creatures a sword beats"""
        for w in d.ways:
            if w.lock == "behind":
                f = w.floors[0]
                flag = d.free_flag()
                cell = next((c for c in f.seen if c not in f.used and c not in f.water), f.start)
                f.enter.append(flag)
                f.puts.append((cell, {"kind": "event", "then": {"set": {"switch": flag}}, "chime": False}))
                w.lock = {"switch": flag}
        waits = {w.floors[1] for w in d.ways if w.lock == "clear"}
        waits |= {f for f in d.floors if f.cleared or
                  any(t["kind"] == "chest" and t.get("appear") == "cleared" for _, t in f.puts)}
        for f in waits:
            for _, t in f.puts:
                if t["kind"] == "enemy" and t["enemy"] in NEVER_BEATEN:
                    t.update(enemy=FOE[0], variant=FOE[1])
                elif t["kind"] == "creature" and "blade" not in (FIGHTERS[t["creature"]].get("tough") or {}).get(
                        "hurts", ("blade",)):
                    t["tough"] = {}
            if f.seen and "boss" not in f.kinds and not any(t["kind"] in FOES for _, t in f.puts):
                # (the game's own come from something of its own)
                free = [c for c in f.seen if c not in f.used and c not in f.flat and c not in f.water]
                free.sort(key=lambda c: (-min(abs(c[0] - e[0]) + abs(c[1] - e[1]) for e in f.ends or [f.start]), c))
                for c in free[:3:2]:
                    f.used.add(c)
                    f.puts.append((c, {"kind": "enemy", "enemy": FOE[0], "variant": FOE[1]}))

    def sticks(self, d):
        """A torch that opens something can always be lit: fire in its room, and a stick to carry it"""
        for f in d.floors:
            if not f.torches:
                continue
            free = [c for c in f.seen if c not in f.used and c not in f.flat and c not in f.water]
            free.sort(key=lambda c: (abs(c[0] - f.start[0]) + abs(c[1] - f.start[1]), c))
            things = [{"kind": "pot", "drop": "deku_stick"}]
            if not any(t["kind"] == "torch" and t.get("lit") == "lit" for _, t in f.puts):
                things.append({"kind": "torch", "lit": "lit"})
            for t, c in zip(things, free[3:]):
                f.used.add(c)
                f.puts.append((c, t))


class Writer:
    """A scene of the project's, as its file has it"""

    def __init__(self, d, plan, number, title, parts, papers):
        self.d, self.plan, self.number, self.title, self.parts, self.papers = d, plan, number, title, parts, papers

    def scene(self):
        d = self.d
        spawns = [{"room": d.entry.name, "cell": None, "at": d.entry_cell, "yaw": 0, "mode": "walk"}]
        for link in d.links:
            for k in (0, 1):
                f, pad, out = link.ends[k][0], link.pad[k], link.out[k]
                link.spawn[k] = len(spawns)
                yaw = {(1, 0): 90, (-1, 0): 270, (0, 1): 0, (0, -1): 180}[(out[0] - pad[0], out[1] - pad[1])]
                spawns.append({"room": f.name, "cell": None, "at": out, "yaw": yaw, "mode": "stand"})
        need(len(spawns) <= SPAWNS_MAX, f"this temple comes to {len(spawns)} stairs' ends, past {SPAWNS_MAX}",
             code="temple-spawns")
        self.exits = {}  # {Floor: {cell: where it leads}}
        for link in d.links:
            for k in (0, 1):
                f = link.ends[k][0]
                self.exits.setdefault(f, {})[link.pad[k]] = {"scene": d.name, "spawn": link.spawn[1 - k]}
        self.way_out(spawns[0])
        rooms, origin = [], {}
        for f in d.floors:
            if not f.h or f.start is None:
                continue
            rooms.append(self.room(f, origin))
        for s in spawns:
            i, j = s.pop("at")
            f = next(f for f in d.floors if f.name == s["room"])
            s["cell"] = [i - origin[f][0], j - origin[f][1]]
        doors = []
        for w in d.ways:
            door = {"kind": w.kind, "rooms": [f.name for f in w.floors], "at": w.at()}
            if w.lock is not None:
                door["lock"] = w.lock
            doors.append(door)
        music = self.plan["music"]
        return {"name": d.name, "title": self.title, "kind": "dungeon",
                "music": music[min(self.number, len(music) - 1)], "rooms": rooms, "doors": doors, "spawns": spawns}

    def way_out(self, spawn):
        """The way back out beside where Link comes in, and, in the last room of a temple of two halves, the way on"""
        d = self.d
        f, at = d.entry, d.entry_cell
        yaw = d.entry_yaw
        behind = {0: (0, -1), 90: (-1, 0), 180: (0, 1), 270: (1, 0)}[int(round(yaw / 90.0)) % 4 * 90]
        sides = sorted(SIDES, key=lambda s: -(s[0] * behind[0] + s[1] * behind[1]))
        taken = f.used | f.flat | set(f.pads)
        pad = None
        for s in sides[:3]:
            n = (at[0] + s[0], at[1] + s[1])
            if n not in taken and (f.whole_without(n) if n in f.h else d.free(f)(n)):
                pad, way = n, s
                break
        if pad is None:
            pad = next(c for c in sorted(f.seen, key=lambda c: abs(c[0] - at[0]) + abs(c[1] - at[1]))
                       if c != at and c not in taken and c not in f.water and f.whole_without(c))
            way = behind
        f.h[pad] = f.h[at]
        f.water.pop(pad, None)
        f.pit.discard(pad)
        f.flat.add(pad)
        f.fixed.add(pad)
        f.solid.add(pad)
        spawn["yaw"] = {(1, 0): 270, (-1, 0): 90, (0, 1): 180, (0, -1): 0}[way]
        to = "back" if self.number == 0 else {"scene": self.parts[0].name, "spawn": 0}
        self.exits.setdefault(f, {})[pad] = to
        if self.number + 1 < len(self.parts):
            goal = self.last_room()
            cells = [c for c in goal.seen if c not in goal.used and c not in goal.flat and c not in goal.water and
                     all(n in goal.seen for n in near(c)) and goal.whole_without(c)]
            cells = cells or [c for c in goal.seen if c not in goal.used and c not in goal.flat]
            cell = max(sorted(cells), key=lambda c: abs(c[0] - goal.start[0]) + abs(c[1] - goal.start[1]))
            goal.flat.add(cell)
            self.exits.setdefault(goal, {})[cell] = {"scene": self.parts[self.number + 1].name, "spawn": 0}

    def last_room(self):
        """The room the game goes on from, or the one with the temple's big item in it: where its first half ends"""
        for r in self.d.rooms:
            if r.index in self.d.of and r.read.get("way_on"):
                return self.d.floor_near(r.index, r.read["way_on"])
        for f in self.d.floors:
            if any(t["kind"] == "chest" and t["item"] == "GI_ARROW_LIGHT" for _, t in f.puts):
                return f
        return self.d.floors[-1]

    def papered(self, f):
        """The game's own floor, wall and ceiling where this floor of its room is (None where it has none a look can
        have), and {cell: its floor's, where it isn't the most of them}"""
        cells = {(c[0] - f.shift[0], c[1] - f.shift[1]): c for c in f.h}
        near_, low, high = {n for c in cells for n in [c] + near(c)}, f.low() - 40, self.height(f) + 40
        floors, most = {}, {"floor": {}, "wall": {}, "ceiling": {}}
        for id, use in self.papers.of(f.room.read["files"]):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = use.corners
            face = skins.facing(use)
            if face != "floor":
                middle = cell_of((ax + bx + cx) / 3, (az + bz + cz) / 3)
                if low <= (ay + by + cy) / 3 <= high + (400 if face == "ceiling" else 0) and \
                        (middle in near_ or any(cell_of(x, z) in near_ for x, _, z in use.corners)):
                    most[face][id] = most[face].get(id, 0) + use.area
                continue
            wide = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
            if not wide:
                continue
            for i in range(min(ax, bx, cx) // CELL, max(ax, bx, cx) // CELL + 1):
                for j in range(min(az, bz, cz) // CELL, max(az, bz, cz) // CELL + 1):
                    if (i, j) not in cells:
                        continue
                    x, z = (i + 0.5) * CELL, (j + 0.5) * CELL
                    u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / wide
                    w = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / wide
                    c = cells[(i, j)]
                    off = abs(u * ay + w * by + (1 - u - w) * cy - f.h[c])
                    if u >= 0 and w >= 0 and u + w <= 1 and off < floors.get(c, (60,))[0]:
                        floors[c] = (off, id)
        for _, id in floors.values():
            most["floor"][id] = most["floor"].get(id, 0) + 1
        first = {k: max(v, key=v.get) if v else None for k, v in most.items()}
        worth = {id for id in sorted(most["floor"], key=most["floor"].get)[-FLOORS_MOST:]
                 if most["floor"][id] >= FLOOR_LEAST}
        return first, {c: id for c, (_, id) in floors.items() if id != first["floor"] and id in worth}

    def room(self, f, origin):
        d = self.d
        xs, zs = [c[0] for c in f.h], [c[1] for c in f.h]
        x0, z0 = min(xs), min(zs)
        origin[f] = (x0, z0)
        base = f.low()
        looks = self.plan["looks"][f.room.index % len(self.plan["looks"])]
        floor, wall, ceiling = looks
        own, patches = self.papered(f)
        floor, wall, ceiling = own["floor"] or floor, own["wall"] or wall, own["ceiling"] or ceiling
        mid = (f.low() + f.high()) / 2
        slopes = f.slopes([(w.axis, w.line) for w in d.ways if f in w.floors])
        exits = self.exits.get(f, {})
        keys, legend, plan = {}, {}, {}
        for c in sorted(f.h, key=lambda c: (c[1], c[0])):
            y = f.h[c] - base
            if c in exits:
                brush = {"floor": y, "exit": exits[c],
                         "look": {"texture": "glyphs", "color": [196, 164, 84]}}
            elif c in f.pit:
                brush = {"pit": True}
            elif c in slopes:
                way, y0, y1, at = slopes[c]
                brush = {"slope": way, "from": y0 - base, "to": y1 - base, "_run": at}
            elif c in f.water:
                brush = {"floor": y, "water": f.water[c] - base}
            else:
                brush = {"floor": y}
                if c in patches and len(keys) < PATCHES_TO:
                    brush["look"] = patches[c]
                if f.h[c] > mid + 3 * STEP and isinstance(floor, tuple):
                    brush["look"] = {"texture": floor[0], "color": [min(255, int(v * 1.14)) for v in floor[1]]}
            key = repr(sorted(brush.items(), key=lambda kv: kv[0]))
            if key not in keys:
                need(len(keys) < len(LETTERS), f"{f.name} has more than {len(LETTERS)} kinds of floor",
                     code="temple-letters")
                keys[key] = LETTERS[len(keys)]
                brush.pop("_run", None)
                legend[keys[key]] = brush if set(brush) != {"floor"} else brush["floor"]
            plan[c] = keys[key]
        rows = ["".join(plan.get((i, j), ".") for i in range(x0, max(xs) + 1)) for j in range(z0, max(zs) + 1)]
        room = {"name": f.name, "at": [x0 * CELL, z0 * CELL], "cell": CELL, "floor": base,
                "height": self.height(f) - base, "cells": rows, "legend": legend,
                "look": {part: _look(v) for part, v in (("floor", floor), ("wall", wall), ("ceiling", ceiling))}}
        if f.puts:
            room["put"] = [dict({"kind": t["kind"], "cell": [c[0] - x0, c[1] - z0]},
                                **{k: v for k, v in t.items() if k != "kind"}) for c, t in f.puts]
        return room

    def height(self, f):
        """Its walls' top: over its highest floor and its ways, under the room over it"""
        d = self.d
        need_ = [f.high() + 75] + [w.y + ROOF_MIN[w.kind] for w in d.ways if f in w.floors]
        want = max([f.high() + ROOF] + need_)
        for g in d.floors:
            if g is not f and g.h and g.low() >= f.high() and g.low() - UNDER < want and \
                    any(n in g.h for c in f.h for n in [c] + near(c)):
                want = max(max(need_), g.low() - UNDER)
        return max(want, f.low() + 140)


def main(argv=None):
    """python3 -m makerkit.temple ROM --out FOLDER [ID ...]: the temples' projects as files, for the smoke test. They
    hold the game's layouts: keep them out of any repository"""
    import argparse
    import json
    from pathlib import Path
    from types import SimpleNamespace

    from . import oot, rom

    ap = argparse.ArgumentParser(description=main.__doc__)
    ap.add_argument("rom")
    ap.add_argument("ids", nargs="*", metavar="ID", help=", ".join(TEMPLES))
    ap.add_argument("--runtime", default="out/runtime.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--oot", help="your ROM of Ocarina of Time (US 1.0), for its dungeons")
    a = ap.parse_args(argv)
    S = SimpleNamespace(manifest=Runtime(json.loads(Path(a.runtime).read_text())),
                        plain=rom.plain_rom(Path(a.rom).read_bytes()),
                        oot=oot.plain_rom(Path(a.oot).read_bytes()) if a.oot else None)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for id in a.ids or [k for k, t in TEMPLES.items() if a.oot or "game" not in t]:
        got = temple(S, id)
        (Path(a.out) / f"{id}.json").write_text(json.dumps(got["project"], indent=1) + "\n")
        print(f"{got['name']}: {got['ms'] / 1000:.1f} s", *got["notes"], sep="\n  ")


if __name__ == "__main__":
    main()
