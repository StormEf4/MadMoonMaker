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
7. What else the game has there, its grass, its flames, its traps, its lifts, goes back in last, nearest its own places
   and out of the way of all that (temple_props.py).

A boss of Majora's Mask, and a small one, is the game's own (fights.py): the big ones in the game's own rooms, as big as
they are there and in their own scenes (lairs.py), the small ones where they are in the temple. One of Ocarina of Time's
is one of the maker's own (fighters.py), in an arena made after its room. And Link has what he'd have by then
(temple_links.py).
"""

import hashlib
import heapq
import math
import time

from . import fights, game_textures, gameroom, lairs, moved, ootroom, skins, temple_links, temple_props
from .base import need
from .fighters import FIGHTERS
from .lattice import CELL, HOP, SIDES, STEP, around, between, cell_of, near, snap
from .parts import puzzles
from .rooms import PATH_POINTS, SPAWN_MODES, WALK_IN, WALK_RISE
from .runtime import Runtime

APP_CALLS = ("temples", "temple", "own_room")

RISE = 30           # What a way cut for him rises a cell (slopes: Floor.slopes)
BUILT, DUG = 2.2, 4.2  # What a cell raised or lowered for a way costs it (one that's walked as it is: 1), and a new one
BESIDE = 8          # How many cells outside a room a way is looked for
TRIES = 40000       # Steps a way is looked for in before a stair's put there instead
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
FLOORS_MOST, FLOOR_LEAST = 4, 5  # Floors a room has of the game's own at most, and the cells one's worth having for
PATCHES_TO = 40     # Kinds of floor a room has before its patches are left out
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
ASIDE = 2000        # Cells between the game's scenes that share one of the project's, as they're read
FAR_OUT = 10        # A loading zone at least this many cells from where Link comes in is another way out
ISLAND = 4          # Cells a platform over a pit has, at least, to get a way of its own
WALL_AT = 50        # A wall this far over a floor is one Link can't step over or jump onto
PIT_DEPTH = 300     # A pit is this deep (rooms.PIT_DEPTH)
JETTY = 5           # Cells to the nearest dry floor, past which a stair in the water stands on a jetty of its own
SEA_DEEP, SEA_WIDE = 400, 1500  # A sea: water this deep, over more cells than this
PIT_ROUND = 8       # Cells of a pit there are round the floor over it, at most
ABYSS_ROUND = 5     # and of one that's nothing at all (a course's is long: its edge is what counts)
ROOF_ABYSS = 540    # ... round a long course in the air: the higher, the fewer of the game's lookup boxes its floors are in
ASIDE_LAIR = 1000   # From a scene's rooms to its boss's own room of the game's beside them
STANDS_LEAST = 4    # A wizard's stands, at least (parts/boss.py's STANDS_MIN)
ROOF_LOW = 75       # Over the top of a wall inside a room, to the floor of the room over it
WALL_TOP = 300      # ... and one whose top is no further than this over it is there to look over: the rest go right up
SAME_GATE = 500     # Two loading zones are one gate, seen from its two sides, if each leads this near to the other

# The temples: their scenes in the order they're played, the song (of Ocarina's: its own, oot_songs.py), the looks its
# rooms are given (texkit's textures, the maker's own; of Ocarina's: its own, oot_textures.py), its boss's scene (its
# "lair") and its boss: a fight of the game's own (fights.py's "fight"), or one of fighters.py's ("boss", and its song),
# whose arena is the last scene's last room. Names, never numbers read from the ROM
TEMPLES = {
    "woodfall": {
        "papers": "woodfall_temple", "scenes": ["SCENE_MITURIN"], "lair": "SCENE_MITURIN_BS", "music": ["NA_BGM_WOODFALL_TEMPLE"],
        "looks": [(("planks", (132, 104, 66)), ("roots", (92, 88, 60)), (44, 46, 34)),
                  (("grass", (92, 116, 66)), ("strata", (96, 86, 62)), (40, 42, 32))],
        "fight": "odolwa"},
    "snowhead": {
        "papers": "snowhead_temple", "scenes": ["SCENE_HAKUGIN"], "blocks": True, "lair": "SCENE_HAKUGIN_BS", "music": ["NA_BGM_SNOWHEAD_TEMPLE"],
        "looks": [(("masonry", (150, 164, 182)), ("masonry", (112, 128, 152)), (62, 72, 92)),
                  (("tiles", (164, 178, 196)), ("rock", (120, 136, 160)), (66, 78, 98))],
        "fight": "goht"},
    "greatbay": {
        "papers": "great_bay_temple", "scenes": ["SCENE_SEA"], "blocks": True, "lair": "SCENE_SEA_BS", "music": ["NA_BGM_GREAT_BAY_TEMPLE"],
        "looks": [(("tiles", (104, 132, 140)), ("tiles", (76, 104, 122)), (34, 50, 62)),
                  (("masonry", (120, 128, 118)), ("strata", (84, 108, 116)), (36, 50, 58))],
        "fight": "gyorg"},
    "stonetower": {
        "papers": "stone_tower_temple", "scenes": ["SCENE_INISIE_N", "SCENE_INISIE_R"], "lair": "SCENE_INISIE_BS",
        "music": ["NA_BGM_STONE_TOWER_TEMPLE", "NA_BGM_INV_STONE_TOWER_TEMPLE"],
        "looks": [(("glyphs", (150, 132, 98)), ("masonry", (124, 106, 80)), (56, 46, 36)),
                  (("masonry", (142, 124, 100)), ("strata", (116, 96, 76)), (48, 40, 34))],
        "fight": "twinmold"},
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
    # Majora's Mask's smaller ones, in the order the game has them
    "opening": {
        "small": True, "name": "The Way to Clock Town", "scenes": ["SCENE_OPENINGDAN"], "blocks": True,
        "papers": ("clock_tower", "way_to_town"), "music": ["NA_BGM_CAVERN"],
        "looks": [("mm:clock_tower/floor_1", "mm:clock_tower/wall_1", (34, 40, 34)),
                  ("mm:clock_tower/floor_1", "mm:clock_tower/wall_2", (38, 36, 32))]},
    "dekupalace": {
        "small": True, "scenes": ["SCENE_22DEKUCITY", "SCENE_DEKU_KING"], "joined": True, "blocks": True,
        "papers": ("deku_palace", "termina_field", "swamp"), "music": ["NA_BGM_DEKU_PALACE"],
        "looks": [("mm:deku_palace/floor_1", "mm:deku_palace/wall_2", (52, 70, 44)),
                  ("mm:deku_palace/floor_2", "mm:deku_palace/wall_1", (60, 52, 36))]},
    "dekushrine": {
        "small": True, "scenes": ["SCENE_DANPEI"], "blocks": True, "papers": "deku_palace", "music": ["NA_BGM_CAVERN"],
        "looks": [("mm:deku_palace/wall_7", "mm:deku_palace/wall_4", (44, 44, 34)),
                  ("mm:deku_palace/wall_7", "mm:deku_palace/wall_5", (46, 42, 32))]},
    "swampspiders": {
        "small": True, "scenes": ["SCENE_KINSTA1"], "blocks": True, "papers": ("swamp", "swamp_spiders"),
        "prize": "GI_MASK_TRUTH",
        "music": ["NA_BGM_CAVERN"],
        "looks": [("mm:swamp/floor_3", "mm:swamp/wall_3", "mm:swamp/ceiling_3"),
                  ("mm:swamp/floor_4", "mm:swamp/wall_4", "mm:swamp/ceiling_2")]},
    "pirates": {
        "small": True, "name": "Pirates' Fortress", "scenes": ["SCENE_TORIDE", "SCENE_KAIZOKU", "SCENE_PIRATE"],
        "joined": True, "blocks": True,
        "papers": ("pirates_fortress", "deku_palace", "mountain", "great_bay", "woodfall_temple"),
        "music": ["NA_BGM_PIRATES_FORTRESS"],
        "looks": [("mm:pirates_fortress/floor_1", "mm:pirates_fortress/wall_1", (52, 48, 42)),
                  ("mm:pirates_fortress/floor_3", "mm:pirates_fortress/wall_2", (54, 48, 40))]},
    "oceanspiders": {
        "small": True, "scenes": ["SCENE_KINDAN2"], "blocks": True, "papers": ("great_bay", "deku_palace", "ocean_spiders"),
        "prize": "GI_WALLET_GIANT",
        "music": ["NA_BGM_CAVERN"],
        "looks": [("mm:deku_palace/wall_15", "mm:great_bay/wall_5", (40, 42, 40)),
                  ("mm:great_bay/wall_11", "mm:great_bay/wall_10", (40, 38, 34))]},
    "graveyard": {
        "small": True, "name": "Beneath the Graveyard", "titles": {"SCENE_DANPEI2TEST": "Beneath Dampe's House"},
        "scenes": ["SCENE_HAKASHITA", "SCENE_DANPEI2TEST"], "blocks": True, "papers": ("graves", "deku_palace"),
        "music": ["NA_BGM_CAVERN"],
        "looks": [("mm:graves/floor_1", "mm:graves/wall_1", (42, 40, 36)),
                  ("mm:graves/floor_2", "mm:graves/wall_3", (40, 38, 34))]},
    "well": {
        "small": True, "scenes": ["SCENE_REDEAD"], "blocks": True, "papers": ("ikana", "beneath_the_well"),
        "music": ["NA_BGM_CAVERN"],
        "looks": [("mm:ikana/floor_1", "mm:ikana/wall_3", (44, 40, 34)),
                  ("mm:ikana/floor_1", "mm:ikana/wall_6", (42, 38, 34))]},
    "ikanacastle": {
        "small": True, "name": "Ancient Castle of Ikana", "scenes": ["SCENE_CASTLE"], "joined": True, "blocks": True,
        "papers": ("ikana_castle", "ikana"), "music": ["NA_BGM_IKANA_CASTLE"],
        "looks": [("mm:ikana_castle/floor_1", "mm:ikana_castle/wall_1", "mm:ikana_castle/ceiling_1"),
                  ("mm:ikana_castle/floor_2", "mm:ikana/wall_2", (48, 42, 36))],
        "lair": "SCENE_IKNINSIDE", "fight": "igos"},
    "secretshrine": {
        "small": True, "scenes": ["SCENE_RANDOM"], "blocks": True, "papers": ("ikana", "woodfall_temple", "secret_shrine"),
        "after": {1: (2, 3, 4, 5)},
        "music": ["NA_BGM_CAVERN"],
        "looks": [("mm:ikana/floor_3", "mm:ikana/ceiling_1", "mm:ikana/ceiling_1"),
                  ("mm:ikana/floor_12", "mm:ikana/wall_8", "mm:ikana/ceiling_1")]},
    "sakons": {
        "small": True, "scenes": ["SCENE_SECOM"], "papers": ("town_houses", "sakons_hideout"),
        "music": ["NA_BGM_CAVERN"], "gift": ("GI_MASK_COUPLE", (2, 0, -1083), 0x45),
        "looks": [("mm:town_houses/floor_2", "mm:town_houses/wall_3", (44, 38, 34)),
                  ("mm:town_houses/floor_8", "mm:town_houses/wall_7", (42, 38, 36))]},
    "moon": {
        "small": True, "name": "The Moon", "joined": True, "blocks": True, "papers": "moon",
        "scenes": [("SCENE_SOUGEN", "SCENE_LAST_DEKU"), "SCENE_LAST_GORON", "SCENE_LAST_ZORA", "SCENE_LAST_LINK"],
        "within": {"SCENE_SOUGEN": 22}, "abyss": ("SCENE_LAST_GORON",),
        "ways": {"SCENE_LAST_DEKU": ("SCENE_SOUGEN", "ACTOR_EN_JS", 1), "SCENE_LAST_GORON": ("SCENE_SOUGEN", "ACTOR_EN_JS", 2),
                 "SCENE_LAST_ZORA": ("SCENE_SOUGEN", "ACTOR_EN_JS", 3), "SCENE_LAST_LINK": ("SCENE_SOUGEN", "ACTOR_EN_JS", 4)},
        "music": ["NA_BGM_WOODFALL_TEMPLE", "NA_BGM_SNOWHEAD_TEMPLE", "NA_BGM_GREAT_BAY_TEMPLE", "NA_BGM_CAVERN"],
        "looks": [("mm:moon/floor_1", "mm:moon/wall_5", (52, 60, 70)), ("mm:moon/floor_4", "mm:moon/wall_6", (50, 58, 60))],
        "lair": "SCENE_LAST_BS", "lair_in": 0, "lair_by": ("SCENE_SOUGEN", "ACTOR_EN_JS", 0), "fight": "majora"},
    # ... and Ocarina of Time's
    "royaltomb": {
        "small": True, "game": "oot", "scenes": ["royal_tomb"], "blocks": True, "music": ["oot:dodongos_cavern"],
        "looks": [("oot:royal_tomb/floor_1", "oot:royal_tomb/wall_1", (40, 38, 34)),
                  ("oot:royal_tomb/floor_2", "oot:royal_tomb/wall_2", (38, 36, 34))]},
    "bottomwell": {
        "small": True, "game": "oot", "scenes": ["bottom_of_the_well"], "blocks": True, "music": ["oot:shadow_temple"],
        "papers": ("bottom_of_the_well", "shadow_temple", "fire_temple"),
        "looks": [("oot:shadow_temple/wall_2", "oot:shadow_temple/wall_1", (32, 30, 32)),
                  ("oot:shadow_temple/wall_1", "oot:shadow_temple/wall_3", (34, 30, 30))]},
    "dampesgrave": {
        "small": True, "game": "oot", "scenes": ["dampes_grave"], "blocks": True, "music": ["oot:dodongos_cavern"],
        "papers": ("dampes_grave", "royal_tomb"),
        "looks": [("oot:royal_tomb/floor_1", "oot:dampes_grave/wall_1", (40, 38, 34)),
                  ("oot:royal_tomb/floor_1", "oot:dampes_grave/wall_2", (38, 36, 34))]},
    "icecavern": {
        "small": True, "game": "oot", "scenes": ["ice_cavern"], "blocks": True, "music": ["oot:ice_cavern"],
        "looks": [("oot:ice_cavern/floor_1", "oot:ice_cavern/wall_2", (66, 84, 104)),
                  ("oot:ice_cavern/floor_3", "oot:ice_cavern/wall_1", (62, 80, 100))]},
    "hideout": {
        "small": True, "game": "oot", "name": "Thieves' Hideout", "scenes": ["gerudos_fortress", "thieves_hideout"],
        "joined": True, "blocks": True, "music": ["oot:gerudo_valley"], "papers": "thieves_hideout",
        "looks": [("oot:thieves_hideout/floor_3", "oot:thieves_hideout/wall_3", (56, 46, 36)),
                  ("oot:thieves_hideout/floor_1", "oot:thieves_hideout/wall_1", (60, 50, 38))]},
    "gerudotraining": {
        "small": True, "game": "oot", "scenes": ["gerudo_training"], "blocks": True, "music": ["oot:dodongos_cavern"],
        "looks": [("oot:gerudo_training/floor_1", "oot:gerudo_training/wall_1", "oot:gerudo_training/ceiling_1"),
                  ("oot:gerudo_training/floor_2", "oot:gerudo_training/wall_2", "oot:gerudo_training/ceiling_1")]},
    "escape": {
        "small": True, "game": "oot", "name": "The Escape from Ganon's Castle",
        "scenes": ["tower_outside", "tower_falling", "castle_falling"], "joined": True, "blocks": True,
        "papers": ("castle_falling", "ganons_castle"), "music": ["oot:escape"],
        "looks": [("oot:castle_falling/floor_1", "oot:castle_falling/wall_3", (44, 36, 38)),
                  ("oot:ganons_castle/floor_2", "oot:ganons_castle/wall_1", (40, 34, 38))],
        "lair": "ganon_boss", "boss_music": "oot:ganon", "boss": "ganon"},
}

# What stands for a creature of the game's the maker hasn't got: (one of puzzles.ENEMIES, a variant), (one of fighters.py's
# creatures, None), or a small boss of fighters.py's
STANDINS = {
    "ACTOR_EN_TANRON1": ("bad_bat", "swarm"), "ACTOR_EN_BBFALL": ("keese", "fire"), "ACTOR_EN_EGOL": ("eyegore", None),
    "ACTOR_BOSS_05": ("deku_baba", "big"), "ACTOR_EN_ENCOUNT1": ("shellblade", "normal"),
    "ACTOR_OBJ_ARMOS": ("armos", "normal"), "ACTOR_EN_ELFBUB": None, "ACTOR_EN_GE2": ("pirate_guard", None),
    "ACTOR_EN_LOOK_NUTS": ("deku_guard", None), "ACTOR_EN_GUARD_NUTS": ("deku_guard", None),
    "ACTOR_EN_SW": ("gold_skulltula", None),
    "ACTOR_EN_RAILGIBUD": ("gibdo", "normal"), "ACTOR_EN_HINT_SKB": ("stalchild", "normal"),
    "ACTOR_EN_ENCOUNT3": ("garo", None),
}
SMALL_FIGHTS = {row["actor"]: name for name, row in fights.FIGHTS.items() if row["group"] == "small"}
# The game's guards that walk a beat: where each one's params have its path (its lowest bit, a mask that's all set for none)
BEATS = {"ACTOR_EN_GE2": (10, 0x3F), "ACTOR_EN_LOOK_NUTS": (7, 0x1F)}
BEAT_NEAR, BEAT_UP = 3, 100  # A beat's point is the free cell nearest it, at most this many cells off, and this high
ALONE = ("big_poe",)  # Creatures that are one to a room (the game's others of it there are its fires, to choose from)
ON_WALLS = ("gold_skulltula", "oot_gold_skulltula")  # Creatures that cling to a wall: beside one, their backs to it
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
SWITCH_FLOOR, SWITCH_EYE = (0, 1, 5), 2                    # Obj_Switch's types (z_obj_switch.h)
DOOR_CLEAR, DOOR_SWITCH, DOOR_ONE_WAY, DOOR_KEY, DOOR_BOSS = (1, 6), (2, 7), 3, 4, 5  # Door_Shutter's (its params' 7-9)
HOLL_DOWN = 1                                              # En_Holl's vertical kind
UPSIDE_DOWN = 180
# Where each actor that's built again has its switch flag: its params' lowest bit of it, or its z rotation
FLAG_AT = {"ACTOR_OBJ_SWITCH": 8, "ACTOR_OBJ_LIGHTSWITCH": 8, "ACTOR_OBJ_SYOKUDAI": 0, "ACTOR_OBJ_ROOMTIMER": 9,
           "ACTOR_EN_BOX": "z", "ACTOR_OBJ_FIRESHIELD": 0, "ACTOR_OBJ_BIGICICLE": 0, "ACTOR_OBJ_ICE_POLY": 8,
           "ACTOR_OBJ_BOMBIWA": 0, "ACTOR_OBJ_HAMISHI": 0, "ACTOR_EN_ISHI": 9, "ACTOR_OBJ_LIGHTBLOCK": 8,
           "ACTOR_BG_SPDWEB": 8, "ACTOR_OBJ_SPIDERTENT": 8, "ACTOR_BG_DKJAIL_IVY": 0, "ACTOR_BG_HAKUGIN_SWITCH": 8,
           "ACTOR_OBJ_MURE3": 0}
SWITCH_KEPT = 0x40  # The switch flags kept for the cycle are under this (scenekit.SWITCH_RANGES): a stair loads the
#                     scene again, and what's past it is lost
EYE_MODEL = "gameplay_dangeon_keep/gEyeSwitchGoldDL"
GATE_MODEL, GATE_UP = "secom_obj/@1A58", 200  # Sakon's Hideout's gates, and how far they go up
BELT_FLAGS = (0x46, 0x47)  # The switches there that only drive its belt
EYE_UP, EYE_NEAR = 40, 6  # How high an eye's put on its wall, and how many cells from its place at most
CLING_UP = 40  # How high over its floor a creature of the walls is at most
TOWN_DOOR = {"what": "door", "scene": "SCENE_CLOCKTOWER", "room": 0, "pos": [-398, 0, -521], "yaw": 157,
             "way_back": True}  # (the samples' and the other templates')


def _look(v):
    """A plan's look as a project has it: a texture and its colour, one of Ocarina's textures, or a plain colour"""
    if isinstance(v, str):
        return {"texture": v}
    return {"texture": v[0], "color": list(v[1])} if isinstance(v[0], str) else list(v)


def temples(S):
    rt = gameroom._runtime(S)
    return {"temples": [{"id": k, "name": name_of(rt, t), "game": t.get("game", "mm"), "small": "small" in t}
                        for k, t in TEMPLES.items()
                        if "game" in t or all(s in rt.game_scenes for s in scenes_of(t))]}


def temple(S, id):
    t0 = time.perf_counter()
    need(id in TEMPLES, f"there's no temple {id!r}", code="temple-unknown")
    rt = gameroom._runtime(S)
    project, notes = Builder(S, rt, id, TEMPLES[id]).project()
    return {"id": id, "name": project["name"], "project": project, "notes": notes,
            "ms": round((time.perf_counter() - t0) * 1000, 1)}


def own_room(S, fight):
    """The room of the game's own that one of its bosses is fought in (fights.py's "fight": the big ones, each with a
    scene to itself), for any project: {"scene": a scene of the maker's (the boss in his place in it, leaving nothing
    behind yet, and where Link comes in), "name": the boss's}"""
    plan = next((t for t in TEMPLES.values() if t.get("fight") == fight), None)
    need(plan is not None, f"no boss of the game's called {fight!r} has a room of its own", code="temple-unknown")
    papers = Papers(S, "mm", plan["papers"])
    return {"scene": boss_scene(S, gameroom._runtime(S), plan, papers), "name": fights.FIGHTS[fight]["name"]}


def boss_scene(S, rt, plan, papers):
    """A temple's boss's own room of the game's as a scene of the maker's"""
    room, spawn = lairs.lair(read_rooms(S, rt, plan, plan["lair"]), plan["fight"], papers,
                             [_look(v) for v in plan["looks"][0]], {n: drop for drop, n in puzzles.DROPS.items()})
    open_ = {"kind": "normal", "outdoor": True} if fights.FIGHTS[plan["fight"]].get("sky") else {"kind": "dungeon"}
    return dict({"name": "lair"}, **open_, rooms=[room], doors=[], spawns=[spawn])


def scenes_of(t):
    """The game's scenes a temple is made of, its boss's apart"""
    return [s for each in t["scenes"] for s in ([each] if isinstance(each, str) else each)]


def name_of(rt, t):
    return t.get("name") or scene_name(rt, t, scenes_of(t)[0])


def scene_name(rt, t, scene):
    return t.get("titles", {}).get(scene) or \
        (ootroom.name(scene) if "game" in t else gameroom.scene_name(scene, rt.game_scenes[scene]))


def read_rooms(S, rt, t, scene):
    """Every room of one of a temple's scenes, from the ROM of its game (gameroom.room's answers), each with its scene's
    file's row and its own ("files")"""
    if "game" in t:
        row, paths = ootroom.DUNGEONS[scene][0], ootroom.paths(S, scene)
        return [dict(ootroom.room(S, rt, scene, i), files=(row, row + 1 + i), paths=paths)
                for i in range(ootroom.rooms(scene))]
    info, paths = rt.game_scenes[scene], gameroom.paths(S, scene)
    return [dict(gameroom.room(S, scene, i), files=(info["file"], row), paths=paths)
            for i, row in enumerate(info["rooms"])]


def leads(S, t, scene):
    """Where a scene's loading zones lead: {its number: (the scene, which of its entrances)}"""
    return ootroom.leads(S, scene) if "game" in t else gameroom.leads(S, scene)


def arrival(S, t, scene, n):
    """(room, pos) of one of a scene's entrances"""
    room, pos, _ = (ootroom.arrivals(S, scene) if "game" in t else gameroom.arrivals(S, scene))[n]
    return room, pos


def aside(read, first, far, k):
    """A room's answer as the k-th scene's of a dungeon of several in one: its rooms numbered from `first`, and all of
    it `far` further east than where the game has it"""
    if not k:
        return read
    move = lambda pos: [pos[0] + far, pos[1], pos[2]]
    v = read["vertices"]
    return dict(read, vertices=[c + far if i % 3 == 0 else c for i, c in enumerate(v)],
                water=[dict(w, x=w["x"] + far) for w in read["water"]],
                spawns=[dict(s, pos=move(s["pos"]), spawn=s["spawn"] + 100 * k) for s in read["spawns"]],
                actors=[dict(a, pos=move(a["pos"]), **({"beat": [move(p) for p in a["beat"]]} if "beat" in a else {}))
                        for a in read["actors"]],
                paths=[[move(p) for p in path] for path in read["paths"]],
                doors=[dict(d, pos=move(d["pos"]), door=d["door"] + 100 * k, rooms=[r + first for r in d["rooms"]],
                            params=d["params"] + (100 * k << 10)) for d in read["doors"]])


class Papers:
    """What the game's rooms are papered with, of the textures a look can have (game_textures.py): each triangle's, in the
    picture's own words, so one the game keeps in two files is the same"""

    def __init__(self, S, game, group):
        self.S, self.game = S, game
        self.read = game_textures.GAMES[game].files(S)
        groups = [group] if isinstance(group, str) else group
        self.ids = {self.sha(t): t["id"] for t in game_textures.catalog()["list"]
                    if t["group"] in groups and game_textures.game_of(t) == game}
        self.known, self.rooms = {}, {}

    def sha(self, entry):
        raw = game_textures.raw(self.S, entry)
        return raw and hashlib.sha1(raw).digest()

    def of(self, files):
        """[(a texture's id, its Use)] of a room's triangles that aren't water or a web over the rest, what's laid on
        another first"""
        if files not in self.rooms:
            uses = [use for use in skins.room(self.read, *files) if not use.over]
            self.rooms[files] = self.named(sorted(uses, key=lambda use: not use.laid))
        return self.rooms[files]

    def drawn(self, object, addresses):
        """[(a texture's id, its Use)] of what an object of the game's draws (skins.thing)"""
        return self.named(skins.thing(self.read, gameroom._runtime(self.S).models["files"][object], addresses))

    def named(self, uses):
        """Those of some Uses whose texture is one a look can have, with its id"""
        out = []
        for use in uses:
            key = (use.row, use.at, use.palette)
            if key not in self.known:
                entry = {"id": self.game + ":", "row": use.row, "at": use.at, "format": use.format,
                         "width": use.width, "height": use.height}
                if use.palette is not None:
                    entry["palette"] = use.palette
                self.known[key] = self.ids.get(self.sha(entry)) \
                    if game_textures.fits(use.format, use.width, use.height) else None
            if self.known[key]:
                out.append((self.known[key], use))
        return out


# ---------------------------------------------------------------------------------------------------------------------
# A room of the game's on the lattice


class Room:
    """One room of the game's scene: its floors on the lattice ({cell: [heights]}), its patches and the anchors on it
    (a way's or a thing's cell and height)"""

    def __init__(self, index, read, far=0, finer=False):
        self.index, self.read, self.far, self.finer = index, read, far, finer
        self.heights = self.sample(read)
        # (finer: the cells with nothing but a floor that voids Link out)
        self.hole = {c for c in self.sample(read, void=True) if c not in self.heights} if finer else set()
        self.anchors = []  # [(cell, y)]: where its ways stand
        if finer:
            self.shoal()

    def shoal(self):
        """A sea's bed brought up to where Link swims over it, and of a wide one only what's round its shores"""
        deep, shore = set(), set()
        for (i, j), ys in self.heights.items():
            spot = [(i + 0.5) * CELL, 0, (j + 0.5) * CELL]
            for k, y in enumerate(ys):
                spot[1] = y
                top = self.sea(spot)
                if top is not None and top - y >= SEA_DEEP:
                    deep.add((i, j))
                else:
                    shore.add((i, j))
                if top is not None and top - y > DEEP:
                    ys[k] = snap(top - DEEP)
            self.heights[(i, j)] = sorted(set(ys))
        if len(deep) > SEA_WIDE and shore:
            row, kept = list(shore), set(shore)
            for _ in range(PIT_ROUND):
                row = [n for n in dict.fromkeys(n for c in row for n in near(c)) if n in deep and n not in kept]
                kept |= set(row)
            self.heights = {c: ys for c, ys in self.heights.items() if c in kept}

    @staticmethod
    def sample(read, void=False):
        """{cell: [height, ...]}: each floor over a cell (at 3 or more of its 5 samples), from the lowest (`void`: of
        those that void Link out)"""
        v, t = read["vertices"], read["triangles"]
        voids = set(read["voids"])
        at = ((0.5, 0.5), (0.22, 0.22), (0.78, 0.22), (0.22, 0.78), (0.78, 0.78))
        hits = {}
        for i, kind in enumerate(read["kinds"]):
            if kind != 0 or (i in voids) != void:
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

    def abyss(self):
        """The cells there's no floor at all in, that Link gets to over the edge of one: up to the room's walls"""
        v, t = self.read["vertices"], self.read["triangles"]
        shut = set()  # Cells a wall stands on, from under the floors to over them
        for i, kind in enumerate(self.read["kinds"]):
            if kind != 1:
                continue
            p = [v[3 * t[3 * i + k]:3 * t[3 * i + k] + 3] for k in range(3)]
            for a, b in ((p[0], p[1]), (p[1], p[2]), (p[2], p[0])):
                n = max(1, int(max(abs(a[0] - b[0]), abs(a[2] - b[2])) / (CELL / 2)))
                shut |= {cell_of(a[0] + (b[0] - a[0]) * k / n, a[2] + (b[2] - a[2]) * k / n) for k in range(n + 1)}
        i0, i1 = min(c[0] for c in self.heights), max(c[0] for c in self.heights)
        j0, j1 = min(c[1] for c in self.heights), max(c[1] for c in self.heights)
        out, row = set(), list(self.heights)
        for _ in range(ABYSS_ROUND):
            row = [n for n in dict.fromkeys(n for c in row for n in near(c)) if n not in out and
                   n not in self.heights and (n not in shut or any(m in self.heights for m in near(n))) and
                   i0 <= n[0] <= i1 and j0 <= n[1] <= j1]
            out |= set(row)
        return out

    def sea(self, pos):
        """The water's surface over a spot, or None where it's dry"""
        over = [w["y"] for w in self.read["water"] if w["y"] - pos[1] >= 2 * STEP and
                w["x"] <= pos[0] <= w["x"] + w["xlen"] and w["z"] <= pos[2] <= w["z"] + w["zlen"]]
        return max(over) if over else None

    def walls(self, cells):
        """{cell: its top, or None}: the cells of a floor ({cell: height}) that the game's walls inside the room stand
        on (a hedge, a fence, a cell's bars), one cell thick, none where the floor would come apart that Link walks
        round. None: a wall that goes right up"""
        v, t = self.read["vertices"], self.read["triangles"]
        shut = {}  # {(cell, the one east or south of it): [how far along from the first the wall is, its top]}
        for i, kind in enumerate(self.read["kinds"]):
            if kind != 1:
                continue
            p = [v[3 * t[3 * i + k]:3 * t[3 * i + k] + 3] for k in range(3)]
            low, high, cut = min(q[1] for q in p), max(q[1] for q in p), {}
            for ci in range(min(q[0] for q in p) // CELL - 1, max(q[0] for q in p) // CELL + 1):
                for cj in range(min(q[2] for q in p) // CELL - 1, max(q[2] for q in p) // CELL + 1):
                    h = cells.get((ci, cj))
                    if h is None:
                        continue
                    for n in ((ci + 1, cj), (ci, cj + 1)):
                        if n not in cells or abs(cells[n] - h) > HOP:
                            continue
                        y = max(h, cells[n]) + WALL_AT
                        if not low <= y <= high:
                            continue
                        if y not in cut:  # (where the wall is at that height: a line on the plan)
                            cut[y] = [(a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]),
                                       a[2] + (b[2] - a[2]) * (y - a[1]) / (b[1] - a[1]))
                                      for a, b in ((p[0], p[1]), (p[1], p[2]), (p[2], p[0]))
                                      if min(a[1], b[1]) <= y <= max(a[1], b[1]) and a[1] != b[1]]
                        if len(cut[y]) < 2:
                            continue
                        a, b = cut[y][0], cut[y][1]
                        if len(cut[y]) > 2 and a == b:
                            b = cut[y][2]
                        k = 1 if n[1] == cj else 0  # (the line's coordinate that both cells' middles share)
                        at, along = ((cj if k else ci) + 0.5) * CELL, ((ci if k else cj) + 0.5) * CELL
                        if a[k] == b[k] or (a[k] - at) * (b[k] - at) > 0:
                            continue
                        x = a[1 - k] + (b[1 - k] - a[1 - k]) * (at - a[k]) / (b[k] - a[k])
                        if along <= x <= along + CELL:
                            got = shut.setdefault(((ci, cj), n), [[], 0])
                            got[0].append((x - along) / CELL)
                            got[1] = max(got[1], high)
        kept = {n for c, _ in self.anchors for n in [c] + near(c)}
        by = {}
        for (a, b), (ats, _) in shut.items():
            off = sum(ats) / len(ats)
            by.setdefault(a, {})[b] = off
            by.setdefault(b, {})[a] = 1 - off
        out = {}

        def open_(a, b):
            return b in cells and b not in out and b not in by.get(a, ()) and abs(cells[a] - cells[b]) <= HOP

        def whole_without(c):
            round_ = [n for n in near(c) if open_(c, n)]
            if len(round_) < 2:
                return True
            left, seen, todo = set(round_[1:]), {c, round_[0]}, [round_[0]]
            while todo and left:
                at = todo.pop(0)
                for n in near(at):
                    if n not in seen and open_(at, n):
                        seen.add(n)
                        left.discard(n)
                        todo.append(n)
            return not left

        todo = {c for c in by if c not in kept}
        while todo:
            c = min(todo, key=lambda c: (-sum(n not in out for n in by[c]), sum(by[c].values()) / len(by[c]), c))
            todo.discard(c)
            if all(n in out for n in by[c]) or not whole_without(c):
                continue
            top = max(shut.get((c, n), shut.get((n, c)))[1] for n in by[c])
            out[c] = snap(top) if top - cells[c] <= WALL_TOP else None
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
    def __init__(self, room, cells, name, home):
        self.room, self.name, self.home = room, name, home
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
        self.hole, self.walls = set(), {}  # Cells of the game's pits, and of its walls inside the room (Room.walls)
        self.stood = set()        # Those of the two that are in it (Dungeon.stand_in)
        self.gates = {}           # {a gate's cell: the switch flag it's up by}
        self.roof = ROOF          # How high its walls go over its highest floor: more where something long hangs there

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
            if not shore and self.home.finer:  # (a tunnel under water: a canal)
                shore = [snap(min(self.water[c] for c in body))]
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
                if c not in self.walls:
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

    def _ahead(self, end, free):
        """{cell: the least a way from it to `end` can cost, whatever their heights}, over the floor there is and what
        may be dug beside it: a cell with no way at all isn't in it"""
        (x0, x1), (z0, z1) = ((min(c[k] for c in self.h) - BESIDE, max(c[k] for c in self.h) + BESIDE) for k in (0, 1))
        far, heap = {end: 0.0}, [(0.0, end)]
        while heap:
            d, c = heapq.heappop(heap)
            if d > far[c]:
                continue
            d += 1.0 if c in self.h else DUG
            for m in near(c):
                if d < far.get(m, 1e9) and x0 <= m[0] <= x1 and z0 <= m[1] <= z1 and m not in self.pads and \
                        (m in self.h or free(m)):
                    far[m] = d
                    heapq.heappush(heap, (d, m))
        return far

    def _cut(self, end, free):
        ys = list(self.h.values())
        low, high = min(ys), max(ys)
        heap, n, told, best, times = [], 0, {}, set(), {}
        goal, ahead = self.h[end], self._ahead(end, free)
        bit = {c: 1 << k for k, c in enumerate(ahead)}  # (the cells behind a node are a mask of these)

        def left(c, y):  # The steps there are to go, at the least
            return max(ahead[c], abs(goal - y) / HOP - 1)

        for c in self.reached():
            if c in ahead:
                y = self.h[c] if c not in self.water else self.water[c] + WATER_UNDER
                heapq.heappush(heap, (left(c, y), n, 0.0, c, y, None))
                n += 1
        spent = 0
        while heap and spent < TRIES:
            _, _, cost, c, y, back = heapq.heappop(heap)
            state = (c, y, back and back[0])  # (where from too: a way doubling back on itself is no way)
            if state in best or times.get((c, y), 0) > 1:  # (from two sides at the most: the ways it's likely to be)
                continue
            best.add(state)
            times[(c, y)] = times.get((c, y), 0) + 1
            spent += 1
            behind = bit[c] | (back[3] if back else 0)
            node = (c, y, back, behind)
            if c == end:
                return self._apply(node)
            # (swimming, he's at his water's surface: out of it onto a floor hardly over that, and no higher)
            swims = c in self.water and y == self.water[c] + WATER_UNDER
            for m in near(c):
                if m not in ahead or behind & bit[m]:
                    continue
                turn = 0.8 if back and (c[0] - back[0][0], c[1] - back[0][1]) != (m[0] - c[0], m[1] - c[1]) else 0
                have, wet = self.h.get(m), m in self.water
                if m in self.fixed or m == end:
                    if wet or not -HOP <= have - y <= (HOP if c not in self.water else CLIMB - WATER_UNDER):
                        continue
                    options = ((have, 1.0),)
                else:
                    options = []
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
                            options.append((t, BUILT + away / 60 + (DUG - BUILT if have is None else 0) +
                                            (1.5 if d else 0) + turn))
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

    def islands(self, free):
        """A way to each platform over a pit, the nearest first: the game's Link flies there, or is pulled there"""
        for _ in range(24):
            self.seen = self.reached()
            bodies = [b for b in self.lost() if len(b) >= ISLAND and not any(c in self.water for c in b) and
                      any(n in self.hole for c in b for n in near(c))]
            if not bodies:
                return
            shore = [c for c in self.seen if any(n not in self.seen for n in near(c))]
            _, body = min((min(abs(a[0] - b[0]) + abs(a[1] - b[1]) for a in shore for b in body), body)
                          for body in map(sorted, bodies))
            i, j = sum(c[0] for c in body) / len(body), sum(c[1] for c in body) / len(body)
            if not self.carve(min(body, key=lambda c: abs(c[0] - i) + abs(c[1] - j)), free):
                self.hole -= {n for c in body for n in near(c)}  # (left alone)
                for c in body:
                    del self.h[c]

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

    def whole_without(self, *cells):
        """Whether he still gets everywhere in it with something solid on a cell, or on several"""
        blocked = self.solid.union(cells)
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

    def steps(self, side):
        """The same, and the one beside it where its middle is between two"""
        i, j = self.step(side)
        return {(i, j), (i, j) if self.u % CELL else (i, j - 1) if self.axis == 0 else (i - 1, j)}

    def at(self):
        return [self.line * CELL, self.u] if self.axis == 0 else [self.u, self.line * CELL]


class Link:
    """A pair of stairs between two floors: on each a pad and the cell Link comes out on"""

    def __init__(self, a, b):
        self.ends = [a, b]  # each [Floor, (cell, y) it's near]
        self.pad, self.out = [None, None], [None, None]
        self.spawn = [None, None]

    def floors(self):
        return [self.ends[0][0], self.ends[1][0]]


# ---------------------------------------------------------------------------------------------------------------------
# A scene of the game's, built again


def joined(start, pairs):
    """{floor: how many ways it is from the nearest of `start`} of every one that pairs of them (their doors', their
    stairs') lead to"""
    far, row = {f: 0 for f in start}, list(start)
    while row:
        row = list(dict.fromkeys(g for f in row for pair in pairs if f in pair for g in pair if g not in far))
        far.update((g, max(far.values()) + 1) for g in row)
    return far


def closest(f, g):
    """(how far it is, a stair between them) where two floors come nearest each other"""
    mine, theirs = ({c for c in e.h if c not in e.fixed} or set(e.h) for e in (f, g))
    row, over, steps = theirs, set(theirs), 0
    while not mine & row:
        row = {n for c in row for n in near(c)} - over
        over |= row
        steps += 1
    pairs = [(abs(f.h[a] - g.h[b]), a, b) for a in mine & row for b in around(a, steps) if b in theirs]
    up, a, b = min(pairs)
    return steps * CELL + up, Link([f, (a, f.h[a])], [g, (b, g.h[b])])


class Dungeon:
    """`scenes`: the game's scene it is, or several small ones side by side in one of the project's (ASIDE apart, the
    first where it is; only one of them may use switch flags)"""

    def __init__(self, S, rt, scenes, plan, number, notes):
        self.scenes = [scenes] if isinstance(scenes, str) else list(scenes)
        self.S, self.rt, self.scene, self.plan, self.number, self.notes = S, rt, self.scenes[0], plan, number, notes
        self.name = "temple" if number == 0 else f"temple_{number + 1}"
        # (the smaller dungeons: the game's pits, its walls inside the rooms and its other ways out, in their places)
        self.finer, self.outs = "small" in plan, []
        self.chains = []  # [({switch flags}, the one set once they all are)]
        self.rooms, self.first = [], {}  # (first: {a scene: (its first room's number, how far it's moved)})
        for k, scene in enumerate(self.scenes):
            first, far = len(self.rooms), k * ASIDE * CELL
            self.first[scene] = (first, far)
            self.rooms += [Room(first + i, aside(r, first, far, k), far // CELL, self.finer)
                           for i, r in enumerate(read_rooms(S, rt, plan, scene))]
            if scene in plan.get("abyss", ()):  # (nothing at all under its ways, not even a floor that voids Link out)
                for r in self.rooms[first:]:
                    r.hole |= r.abyss()
            within = plan.get("within", {}).get(scene)
            if within is not None:  # (a plain: what's near its middle)
                for r in self.rooms[first:]:
                    r.heights = {c: ys for c, ys in r.heights.items()
                                 if math.hypot(c[0] + 0.5 - far // CELL, c[1] + 0.5) <= within}
        self.flags = {}  # {a switch flag of the game's past SWITCH_KEPT: one that's kept}
        self.events = []
        self.ways, self.links = [], []
        self.lair, self.on = None, None  # Its boss's arena, and (floor, cell) of the pad to one in a scene of its own
        self.read_ways()

    def build(self):
        self.place()
        self.part()
        self.join()

    # ------------------------------------------------------------------------------------- its loading zones

    def zones(self):
        """[((scene, entrance) it leads to, room, pos)] of the game's loading zones in it: each in the room that has the
        most of it, its middle at its foot"""
        out = []
        for scene, (first, _) in self.first.items():
            to, by_zone = leads(self.S, self.plan, scene), {}
            for r in self.rooms[first:first + sum(1 for q in self.rooms if q.far == self.rooms[first].far)]:
                v, t = r.read["vertices"], r.read["triangles"]
                for k, zone in zip(r.read["exits"], r.read["exit_ids"]):
                    by_zone.setdefault(zone, {}).setdefault(r.index, []).extend(
                        v[3 * t[3 * k + c]:3 * t[3 * k + c] + 3] for c in range(3))
            for zone, rooms in sorted(by_zone.items()):
                if zone in to:
                    room = max(rooms, key=lambda r: (len(rooms[r]), -r))
                    at = rooms[room]
                    out.append((to[zone], room, [(min(p[0] for p in at) + max(p[0] for p in at)) // 2,
                                                 min(p[1] for p in at),
                                                 (min(p[2] for p in at) + max(p[2] for p in at)) // 2]))
        return out

    def arrival(self, scene, n):
        """(room, pos) where Link comes in by one of its scenes' entrances"""
        first, far = self.first[scene]
        room, pos = arrival(self.S, self.plan, scene, n)
        return room + first, [pos[0] + far, pos[1], pos[2]]

    def actor(self, scene, name, k):
        """(room, pos) of the k-th actor of a name in one of its scenes"""
        first, far = self.first[scene]
        found = [(r.index, a["pos"]) for r in self.rooms if r.index >= first and r.far * CELL == far
                 for a in r.read["actors"] if a["actor"] == name]
        return found[k]

    def gate(self, room, pos):
        """A way out of a room to another of the temple's scenes, or to another end of its own: where it stands, one of
        its ways from now on"""
        got = self.rooms[room].surface(cell_of(pos[0], pos[2]), pos[1])
        self.rooms[room].anchors.append(got or (cell_of(pos[0], pos[2]), snap(pos[1])))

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
                if "extra" not in a:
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

    def make_floors(self, gates=()):
        """`gates`: the rooms with ways to other scenes, or to other ends of its own (Builder.gates)"""
        self.share()
        self.floors, self.of = [], {}
        on = {r for d in self.doors for r in d[0]} | {r for s in self.stairs for r in (s[0], s[2])} | set(gates)
        parted, across = {}, []
        for r in self.rooms:
            if r.index in on or r.index == self.entry_room():
                parted[r.index] = []
                for cells in r.floors():
                    whole = self.whole_part(r, cells)
                    parts = self.narrow(r, whole)
                    parted[r.index] += parts
                    across += [(r.index, *ends) for ends in self.across(whole, parts)]
        self.fold(parted)
        for r in self.rooms:
            parts = parted.get(r.index, ())
            for k, cells in enumerate(parts):
                name = f"room{r.index + 1}" + (f"_{LETTERS[k]}" if len(parts) > 1 else "")
                f = Floor(r, cells, name, self)
                self.floors.append(f)
                self.of.setdefault(r.index, []).append(f)
                if self.finer:
                    f.walls = r.walls(f.h)
                    f.h = {c: y for c, y in f.h.items() if c not in f.walls}
            self.holes(r)
        need(len(self.floors) <= ROOMS_MAX, f"this temple comes to {len(self.floors)} rooms, past the maker's "
                                            f"{ROOMS_MAX}", code="temple-rooms")
        for r, a, b in across:
            f, g = (next((f for f in self.of[r] if f.h.get(c) == y), None) for c, y in (a, b))
            if f is not None and g is not None and f is not g:
                self.links.append(Link([f, a], [g, b]))

    @staticmethod
    def across(whole, parts):
        """[((cell, height), (cell, height))]: where Link walks from one part of a floor cut in two (Dungeon.narrow) to
        another, a stair for each place he does, however wide"""
        out = []
        for a in parts:
            for b in parts:
                for k in (0, 1):
                    line = {}
                    for c in a if a is not b else ():
                        way = [tuple(c[m] + (n if m == k else 0) for m in (0, 1)) for n in range(4)]
                        if way[3] in b and all(n in whole for n in way) and \
                                all(abs(whole[m] - whole[n]) <= HOP for m, n in zip(way, way[1:])):
                            line.setdefault(c[k], []).append(way)
                    for ways in line.values():
                        ways.sort()
                        run = []
                        for way in ways + [None]:
                            if run and (way is None or way[0][1 - k] != run[-1][0][1 - k] + 1):
                                m, *_, n = run[len(run) // 2]
                                out.append(((m, whole[m]), (n, whole[n])))
                                run = []
                            run.append(way)
        return out

    def holes(self, r):
        """A room's pits, each cell the floor's that's nearest: of floors over one another, the lowest's"""
        floors = sorted(self.of.get(r.index, ()), key=lambda f: (f.low(), f.name))
        floors = [f for k, f in enumerate(floors) if not any(c in g.h for g in floors[:k] for c in f.h)]
        row, whose = [(c, f) for f in floors for c in sorted(f.h)], {}
        while row:
            later = []
            for c, f in row:
                for n in near(c):
                    if n in r.hole and n not in whose:
                        whose[n] = f
                        later.append((n, f))
            row = later
        for c, f in whose.items():
            f.hole.add(c)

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
        left, bodies = set(cells) | r.hole, []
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
        return {c: cells[c] for b in kept for c in b if c in cells}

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
        order = {"boss": 0, "shutter": 1, "door": 1, "hall": 3}
        group = {f: [f] for f in self.floors}
        for rooms, pos, yaw, kind, lock in sorted(self.doors, key=lambda d: (not isinstance(d[4], dict), order[d[3]],
                                                                             d[4] is None)):
            floors = [self.floor_near(r, pos) for r in rooms]
            s, c = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
            axis, sign = (0, 1 if s > 0 else -1) if abs(s) > abs(c) else (2, 1 if c > 0 else -1)
            t, u = (pos[0], pos[2]) if axis == 0 else (pos[2], pos[0])
            tops = [self.rooms[r].sea(pos) for r in rooms] if self.finer else [None]
            if None not in tops:  # (a door under water: on a jetty over it, for a Link who only swims)
                pos = [pos[0], min(tops) + WATER_UNDER, pos[2]]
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
        """A stair between two floors of one room wherever no way of the game's leads from one to the other (a way to
        another of the temple's scenes leads on from there: Builder.whole)"""
        while True:
            seen = joined([self.floor_near(self.entry_room(), self.entry_pos())] +
                          [f for link in self.links for f in link.floors() if f.home is not link.ends[0][0].home or
                           f.home is not link.ends[1][0].home],
                          [w.floors for w in self.ways] + [link.floors() for link in self.links])
            lost = [f for f in self.floors if f not in seen]
            pairs = [(abs(f.low() - g.low()), k, f, g) for k, f in enumerate(lost) for g in self.of[f.room.index]
                     if g in seen and f.h and g.h]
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
            self.links.append(closest(g, f)[1])

    def entry_pos(self):
        read = next(r for r in self.rooms if r.index == self.entry_room()).read
        return next((s["pos"] for s in read["spawns"] if s["spawn"] == 0), [0, 0, 0])

    def move(self, group, dx, dz):
        for f in group:
            f.shift = (dx, dz)
            f.h = {(i + dx, j + dz): y for (i, j), y in f.h.items()}
            f.fixed = {(i + dx, j + dz) for i, j in f.fixed}
            f.flat = {(i + dx, j + dz) for i, j in f.flat}
            f.hole = {(i + dx, j + dz) for i, j in f.hole}
            f.walls = {(i + dx, j + dz): top for (i, j), top in f.walls.items()}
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
                   [y for link in self.links for e, (c, y) in link.ends if e is f and not (self.finer and self.at_sea(f, c, y))]
            boxes = [dict(w, x=w["x"] + f.shift[0] * CELL, z=w["z"] + f.shift[1] * CELL) for w in f.room.read["water"]]
            f.flood(boxes, min(ways) if ways else None)
            f.pools()
            f.smooth()

    def at_sea(self, f, cell, y):
        """Whether a stair's spot is under water: it comes out over it, on the shore or a jetty"""
        return f.room.sea([(cell[0] - f.shift[0] + 0.5) * CELL, y, (cell[1] - f.shift[1] + 0.5) * CELL]) is not None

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

    def free(self, f, held=False, through=False):
        """Which cells outside room f may be dug for it: clear of every room beside it (`held`: of what they can't
        spare: Dungeon.claim), and of its own walls (`through`: those too)"""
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
        return lambda c: c not in near_them and (through or c not in f.walls)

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
        for k, (room, pos) in enumerate(self.outs):
            f = self.floor_near(room, pos) if room in self.of else None
            self.outs[k] = f and (f, self.pad(f, self.shifted(f, cell_of(pos[0], pos[2])), snap(pos[1]), None)[0])
        for f in self.floors:
            if f.start is None and f.h:
                f.start = max(f.h, key=lambda c: sum(n in f.h for n in near(c)))
            for end in list(f.ends):
                if not f.carve(end, self.free(f)) and not (f.walls and f.carve(end, self.free(f, through=True))):
                    self.climb(f, end)
            if f.start is not None:
                f.open_up(self.free(f))
                if f.hole:
                    f.islands(self.free(f))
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

    def unstand(self):
        """The game's pits and walls inside the rooms taken out again: no way is made through them"""
        for f in self.floors:
            for c in f.stood:
                f.h.pop(c, None)
            f.stood = set()

    def reach(self):
        self.unstand()
        self.settle()
        for f in self.floors:
            f.seen = f.reached() if f.start is not None else {}
            f.prune()
            f.seen = f.reached() if f.start is not None else {}
            f.traps()
        for f in self.floors:
            if f.seen and (f.hole or f.walls):
                self.stand_in(f)

    def stand_in(self, f):
        """The game's pits and its walls inside a room, once all that's walked in it is made: a pit where the game has
        only a floor that voids Link out, a few cells round the floor and clear of the rooms beside and under it; a
        wall's cells as high as the wall is"""
        low, high = f.low(), f.high()
        beside, under, top = set(), set(), 9999
        for g in self.floors:
            if g is f or not g.h:
                continue
            l1, h1 = self.span(g)
            if l1 >= high + ROOF or h1 <= low - PIT_DEPTH - UNDER:
                if l1 > high:
                    top = min(top, l1)
                continue
            cells = {n for c in g.h for n in [c] + near(c)}
            if l1 < high + ROOF and h1 > low:
                beside |= cells
            under |= cells
            if l1 > high:
                top = min(top, l1)
        ends = [(min(c[k] for c in f.h), max(c[k] for c in f.h)) for k in (0, 1)]
        spare = [(SIDE_MAX - (b - a + 1)) // 2 for a, b in ends]
        inside = lambda c: all(a - s <= c[k] <= b + s for k, ((a, b), s) in enumerate(zip(ends, spare)))
        row = [c for c in f.h if any(n in f.hole for n in near(c))]
        for _ in range(PIT_ROUND):
            row = [n for n in dict.fromkeys(n for c in row for n in near(c))
                   if n in f.hole and n not in f.h and n not in under and inside(n)]
            for c in row:
                f.h[c] = low
                f.pit.add(c)
                f.stood.add(c)
        for c, y in sorted(f.walls.items()):
            by = [f.h[n] for n in near(c) if n in f.h and n not in f.walls and n not in f.pit]
            if y is None or c in f.h or c in beside or not by or not inside(c):
                continue
            y = max(y, max(by) + HOP + STEP)
            if y + ROOF_LOW < top:
                f.h[c] = y
                f.stood.add(c)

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
            return d * 40 + abs(f.h[c] - y) + (120 if open_ < clear else 0) + ((4000 if self.finer else 400) if c in f.fixed else 0) + \
                (300 if self.by_hall(f, c) else 0)

        cells = [c for c in f.h if c not in f.water and c not in f.pads]
        if self.finer and f.water:
            dry = min((max(abs(c[0] - cell[0]), abs(c[1] - cell[1])) for c in cells), default=LAID)
            wet = min(f.water, key=lambda c: (max(abs(c[0] - cell[0]), abs(c[1] - cell[1])), c))
            if dry > JETTY + max(abs(wet[0] - cell[0]), abs(wet[1] - cell[1])):  # (a jetty in the water, for it alone)
                f.h[wet] = snap(f.water.pop(wet) + WATER_UNDER)
                return wet
        if not cells:
            f.h[cell] = snap(y)
            return cell
        return min(sorted(cells), key=cost)

    def stair(self, link):
        """A stair's pad and the cell before it, on each of its floors (of this scene's)"""
        for k, (f, (cell, y)) in enumerate(link.ends):
            if f.home is self:
                link.pad[k], link.out[k] = self.pad(f, cell, y, link)

    def pad(self, f, cell, y, link):
        """(an exit pad on a floor near a spot, the cell before it), one of its ends from now on"""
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
        f.ends.append(out)
        if f.start is None:
            f.start = out
        return pad, out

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
        self.minis, self.later = [], []
        self.left = []  # [(floor, actor, what it is)]: what temple_props.py puts back, once the rest is in
        self.chests, self.collected = set(), set()

    def run(self):
        d = self.d
        for r in d.rooms:
            if r.index not in d.of:
                continue
            tilted = "SCENE_INISIE" in d.scene
            actors = [a for a in r.read["actors"] if not (tilted and a["rot"][0] == UPSIDE_DOWN)]
            order = {"ACTOR_EN_BOX": 0, "ACTOR_OBJ_NOZOKI": 0, "ACTOR_OBJ_SWITCH": 1, "ACTOR_OBJ_LIGHTSWITCH": 1,
                     "ACTOR_OBJ_PZLBLOCK": 1, "ACTOR_OBJ_SYOKUDAI": 2, **dict.fromkeys(BEATS, 2)}
            for a in sorted(actors, key=lambda a: order.get(a["actor"], 3)):
                f = d.floor_near(r.index, a["pos"])
                call = getattr(self, "do_" + (a["actor"] or "ACTOR_")[len("ACTOR_"):].lower(), None)
                thing = temple_props.read(a)
                if call is not None:
                    call(f, a, a["params"])
                elif thing:
                    self.left.append((f, a, thing))
                    f.roof = max(f.roof, temple_props.roof(thing))
                else:
                    self.creature(f, a)
        for f, a, put in self.later:
            cell = self.spot(f, a, solid=False, reach=40)
            if cell is not None:
                self.put(f, cell, put)
        for f in d.floors:
            if f.gates and not self.gates_open(f):
                self.notes.append(f"{f.name}'s gates can't all be opened from inside it: left out")
                f.puts = [(c, t) for c, t in f.puts if "moves_on" not in t]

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
                # (two as near as each other: the one on its side of the cell it was in)
                by = math.dist(((c[0] + 0.5) * CELL, (c[1] + 0.5) * CELL),
                               (a["pos"][0] + (c0[0] - cell_of(a["pos"][0], a["pos"][2])[0]) * CELL,
                                a["pos"][2] + (c0[1] - cell_of(a["pos"][0], a["pos"][2])[1]) * CELL)) \
                    if self.d.finer else 0
                cells.append((dist * 40 + abs(f.h[c] - y) * 0.7, by, c))
        for *_, c in sorted(cells)[:40]:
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
        ring = temple_props.ringed(self.d, f, cell, a)
        put = {"kind": "chest", "yaw": self.facing(f, cell, a["yaw"] or 0), "item": name, "flag": flag}
        if ring:
            put["_ring"], cells, f.face[cell] = ring
            f.used |= cells
            f.solid |= cells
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
        if f.gates and (p >> 8) & 0x7F in BELT_FLAGS:
            return
        flag = self.d.switch((p >> 8) & 0x7F)
        if (p & 7) == SWITCH_EYE and self.eye(f, a, flag):
            return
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
        """A crystal switch: the game's own, struck by anything"""
        self.put(f, cell, {"kind": "switch", "type": "crystal", "flag": flag}, solid=True)

    def eye(self, f, a, flag):
        """An eye switch: the game's look, on the wall by its place, struck by anything and low enough for a sword (who
        plays this dungeon alone may have no bow). False with no wall by a free cell near it"""
        wall = self.wall(f, a, near=EYE_NEAR) if self.rt.model(EYE_MODEL) else None
        if wall is None:
            return False
        cell, yaw, _ = wall
        f.sets.add(flag)
        self.put(f, cell, {"kind": "thing", "model": EYE_MODEL, "on": "wall", "yaw": yaw, "raise": EYE_UP,
                           "shadow": False, "hit": "flag", "flag": {"switch": flag}})
        return True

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

    def do_obj_kibako(self, f, a, p):
        self.pots(f, a, dict(kind="crate", **self.drop(p, 0)), solid=True)

    def do_obj_kibako2(self, f, a, p):
        self.pots(f, a, dict(kind="crate", **self.drop(p, 0)), solid=True)

    def do_en_item00(self, f, a, p):
        name = self.pickups.get(p & 0xFF)
        cell = self.spot(f, a, solid=False, reach=6)
        if name and cell is not None and name not in puzzles.KEY_PICKUPS + ("heart_piece",):
            self.put(f, cell, {"kind": "pickup", "item": name})

    def do_en_dg(self, f, a, p):
        """A dog, on its way about the room"""
        n = (p >> 10) & 0x3F
        cell = self.spot(f, a, solid=False, reach=6)
        if cell is not None and n < len(f.room.read["paths"]):
            way = {k: v for k, v in self.beat(f, dict(a, beat=f.room.read["paths"][n]), cell).items() if k in ("path", "round")}
            if way:
                self.put(f, cell, dict(way, kind="prop", prop="dog"))

    def do_obj_oshihiki(self, f, a, p):
        cell = self.spot(f, a, reach=4)
        if cell is not None and all(n in f.seen for n in near(cell)) and "block" not in f.kinds:
            f.kinds.add("block")
            self.put(f, cell, {"kind": "block", "size": "small"}, solid=True)

    def do_obj_nozoki(self, f, a, p):
        """A gate of Sakon's Hideout (the actor's other kinds are its belt and what rides it), up as its switch is
        pressed, or once no foe's left on its near side"""
        cell = self.d.shifted(f, cell_of(a["pos"][0], a["pos"][2]))
        if (p >> 7) & 3 or cell not in f.h or cell in f.used or self.rt.model(GATE_MODEL) is None:
            return
        flag = self.d.switch(p & 0x7F)
        if p & 0x200:
            flag = self.d.free_flag()
            cols, rows = [c[0] for c in f.h], [c[1] for c in f.h]
            area = [min(cols) * CELL, cell[1] * CELL, (max(cols) + 1) * CELL, (max(rows) + 1) * CELL]
            self.later.append((f, a, {"kind": "event", "when": {"beaten": area}, "then": {"set": {"switch": flag}}}))
        f.gates[cell] = flag
        self.put(f, cell, {"kind": "thing", "model": GATE_MODEL, "yaw": int(a["yaw"] or 0), "solid": "box",
                           "stretch": [1, 1.5, 1], "shadow": False, "moves_on": {"switch": flag}, "moves": "up",
                           "moves_by": GATE_UP})
        gift = self.d.plan.get("gift")
        if gift and not self.chests:
            # (what its belt carries, at its end)
            item, pos, flag = gift
            self.do_en_box(f, dict(a, pos=pos, rot=(0, 0, flag), yaw=0), (CHEST_SWITCH[0] << 12) | 0)
            f.puts[-1][1].update({"item": item, "size": "big"})

    def do_obj_pzlblock(self, f, a, p):
        """A push block of a puzzle's: where it is, in a room whose floor is the game's cell for cell"""
        cell = self.d.shifted(f, cell_of(a["pos"][0], a["pos"][2]))
        if f.gates and cell in f.seen and cell not in f.used:
            self.put(f, cell, {"kind": "block", "size": "small"})

    def gates_open(self, f):
        """Whether one Link opens every gate of a floor, from where he comes into it: its switches and foes, as each
        gate lets him to them"""
        flags, height = set(), dict(f.h)
        while True:
            for c, flag in f.gates.items():
                if flag not in flags:
                    f.h.pop(c, None)
            seen = f.reached()
            f.h = dict(height)
            foes = [(c, c in seen) for c, t in f.puts if t["kind"] in FOES]
            more = set()
            for c, t in f.puts:
                if t["kind"] == "switch" and c in seen:
                    more.add(t["flag"])
                area = (t.get("when") or {}).get("beaten")
                if area and all(there for (i, j), there in foes if area[0] <= (i + 0.5) * CELL <= area[2] and
                                area[1] <= (j + 0.5) * CELL <= area[3]):
                    more.add(t["then"]["set"]["switch"])
            if more <= flags:
                return all(flag in flags for flag in f.gates.values())
            flags |= more

    def creature(self, f, a):
        actor = a["actor"]
        small = a.get("small_boss") or SMALL_FIGHTS.get(actor)
        if small:
            if "boss" not in f.kinds:
                cell = self.spot(f, a, solid=False, reach=20)
                if cell is not None:
                    f.kinds.add("boss")
                    self.minis.append((f, cell, small if "small_boss" in a else self.fight(f, a, small, cell)))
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
        if f.enemies >= ENEMIES_A_ROOM or (name not in kinds and len(kinds) >= KINDS_A_ROOM) or \
                (name in ALONE and name in kinds):
            return
        if name in ON_WALLS:
            return self.on_wall(f, a, name)
        cell = self.spot(f, a, solid=False, wet=wet, reach=10, off=CALM)
        if cell is None:
            return
        f.enemies += 1
        put = {"kind": "creature", "creature": name} if variant is None else \
            {"kind": "enemy", "enemy": name, "variant": variant}
        if actor in BEATS or "beat" in a:
            put.update(self.beat(f, a, cell))
        elif name == "deku_guard":  # (those by the door to the throne, who only bar the way)
            put.update({"yaw": int(a["yaw"] or 0), "idle": "stand", "catches": False})
        self.put(f, cell, put)

    def fight(self, f, a, name, cell):
        """A small boss of the game's, fought as it is there (fights.py): at its own spot, of its own kind, with its own
        stands, and under a ceiling as high as its fight goes"""
        d, row = self.d, fights.FIGHTS[name]
        (x, _, z), turn = a["pos"], a["rot"][2]
        put = {"kind": "boss", "fight": name, "yaw": int(a["yaw"] or 0)}
        if cell == d.shifted(f, cell_of(x, z)):
            put["pos"] = [x + f.shift[0] * CELL, f.h[cell], z + f.shift[1] * CELL]
        for variant, (_, by) in row.get("variants", {}).items():
            if by.get("params", a["params"]) == a["params"] and by.get("turn", turn) == turn:
                put["variant"] = variant
        if "stands" in row:
            stands = [d.shifted(f, cell_of(b["pos"][0], b["pos"][2])) for b in f.room.read["actors"]
                      if b["actor"] == row["stands"]]
            stands = [c for c in dict.fromkeys(stands) if c in f.h and c not in f.water]
            if len(stands) >= STANDS_LEAST:
                put["stands"] = stands
        if row.get("loses"):
            put["lost"] = {"scene": d.name, "spawn": 0}
        f.roof = max(f.roof, row["tall"])
        return put

    def beat(self, f, a, start):
        """What a guard does: its path in the game as cells of its floor from its own place on, or where it stands"""
        d, points = self.d, a.get("beat")
        if points is None:
            at, none = BEATS[a["actor"]]
            n = (a["params"] >> at) & none
            points = f.room.read["paths"][n] if n != none and n < len(f.room.read["paths"]) else ()
        cells, free = [start], [c for c in f.seen if c not in f.water and c not in f.solid and c not in f.pads]
        for x, y, z in points:
            c0 = d.shifted(f, cell_of(x, z))
            far = lambda c: (max(abs(c[0] - c0[0]), abs(c[1] - c0[1])) * 40 + abs(f.h[c] - y) * 0.7, c)
            c = min(free, key=far, default=None)
            if c is None or max(abs(c[0] - c0[0]), abs(c[1] - c0[1])) > BEAT_NEAR or abs(f.h[c] - y) > BEAT_UP or \
                    c == cells[-1]:
                continue
            walk = f.path(cells[-1], c)
            if walk is None:
                continue
            # (as straight as it can: only the corners it can't cut)
            k = 0
            while k < len(walk) - 1:
                n = max((j for j in range(k + 1, len(walk)) if self.straight(f, walk[k], walk[j])), default=k + 1)
                k = n
                cells.append(walk[k])
        for p, q in zip(cells, cells[1:]):
            f.flat |= {c for c in between(p, q) if c in f.h}
        round_ = len(cells) > 3 and self.straight(f, cells[-1], cells[0])
        if round_ and cells[-1] == cells[0]:
            cells.pop()
        if len(cells) < 2 or len(cells) - 1 > PATH_POINTS:
            return {"yaw": int(a["yaw"] or 0), "idle": "stand"}
        return dict({"yaw": int(a["yaw"] or 0), "idle": "patrol", "path": cells[1:]}, **({"round": True} if round_ else {}))

    def straight(self, f, a, b):
        """Whether a creature walks straight from one cell to another: floor all the way, with no more than a step"""
        n = 4 * max(abs(b[0] - a[0]), abs(b[1] - a[1]))
        way = [a]
        for k in range(1, n + 1):
            c = (math.floor(a[0] + 0.5 + (b[0] - a[0]) * k / n), math.floor(a[1] + 0.5 + (b[1] - a[1]) * k / n))
            if c != way[-1]:
                way.append(c)
        return all(c in f.h and c not in f.water and c not in f.solid and c not in f.pit and c not in f.pads
                   for c in way) and all(abs(f.h[p] - f.h[q]) <= HOP for p, q in zip(way, way[1:]))

    def wall(self, f, a, near=99):
        """(the free cell beside a wall that's nearest a thing's place, the yaw of what hangs on it, how high the wall
        is there or None): the wall it's on in the game first. None with none within `near` cells"""
        c0 = self.d.shifted(f, cell_of(a["pos"][0], a["pos"][2]))
        best = None
        for c in f.seen:
            if c in f.water or c in f.used or c in f.flat or c in f.pads:
                continue
            for dx, dz in SIDES:
                n = (c[0] + dx, c[1] + dz)
                if n not in f.h or f.h[n] - f.h[c] >= 2 * CELL and n not in f.pit:
                    far = max(abs(c[0] - c0[0]), abs(c[1] - c0[1]))
                    yaw = {(1, 0): 270, (-1, 0): 90, (0, 1): 180, (0, -1): 0}[(dx, dz)]
                    turned = abs((yaw - int(a["yaw"] or 0) + 180) % 360 - 180)
                    cost = far * 40 + abs(f.h[c] - a["pos"][1]) * 0.3 + turned * 0.3
                    if far <= near and (best is None or (cost, c, yaw) < best[:3]):
                        best = (cost, c, yaw, f.h[n] - f.h[c] if n in f.h else None)
        return best and best[1:]

    def on_wall(self, f, a, name):
        """A creature that clings to a wall, low enough for a sword"""
        wall = self.wall(f, a)
        if wall is None:
            return
        cell, yaw, _ = wall
        f.enemies += 1
        up = max(0, min(CLING_UP, int(a["pos"][1] - f.h[cell]) - CLING_UP))
        self.put(f, cell, {"kind": "creature", "creature": name, "on": "wall", "yaw": yaw, "raise": up})

    def do_en_talk_gibud(self, f, a, p):
        """A Gibdo that stands before a door for what it wants: beaten, it opens it"""
        cell = self.spot(f, a, solid=False, reach=10)
        if cell is None:
            return
        flag = self.d.switch((p >> 4) & 0x7F)
        f.sets.add(flag)
        f.enemies += 1
        self.put(f, cell, {"kind": "creature", "creature": "gibdo_guard", "yaw": int(a["yaw"] or 0), "flag": {"switch": flag}})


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


# ---------------------------------------------------------------------------------------------------------------------
# Played on paper


class Solver:
    """A scene, or scenes joined by their own ways, as a player goes through them: what's reached with the small keys
    used on a set of doors, and what must be opened so that it can always be finished. A flag and a key are their own
    scene's: (its number, the flag)"""

    def __init__(self, dungeons, notes):
        self.ds, self.notes = dungeons, notes
        self.floors = [f for d in dungeons for f in d.floors]
        self.ways = [w for d in dungeons for w in d.ways]
        self.links = list(dict.fromkeys(link for d in dungeons for link in d.links))
        self.entry = dungeons[0].entry

    @staticmethod
    def own(f, flags):
        return {(f.home.number, flag) for flag in flags}

    def beatable(self, f):
        """Whether a room has something to beat, all of it with a sword"""
        foes = [t for _, t in f.puts if t["kind"] in FOES]
        return bool(foes) or "boss" in f.kinds

    def explore(self, opened):
        """(rooms reached, flags set, {a scene's number: the small keys found there}, the scenes whose boss key is, the
        key doors reached unopened)"""
        rooms, flags = {self.entry}, set()
        while True:
            before = (len(rooms), len(flags))
            keys, boss = {d.number: 0 for d in self.ds}, set()
            for f in rooms:
                flags |= self.own(f, f.sets)
                if self.beatable(f):
                    flags |= self.own(f, f.cleared)
                flags |= self.own(f, f.enter)
                for _, t in f.puts:
                    if t["kind"] == "chest" and self.there(f, t, flags):
                        keys[f.home.number] += t["item"] == "GI_KEY_SMALL"
                        if t["item"] == "GI_KEY_BOSS":
                            boss.add(f.home.number)
            for d in self.ds:
                flags |= {(d.number, flag) for four, flag in d.chains if all((d.number, n) in flags for n in four)}
            locked = []
            for w in self.ways:
                a, b = w.floors
                if (a in rooms) == (b in rooms):
                    continue
                lock, n = w.lock, a.home.number
                if w.kind == "boss":
                    ok = b in rooms and n in boss
                elif isinstance(lock, dict) and "key" in lock:
                    ok = (n, lock["key"]) in opened
                    if not ok:
                        locked.append(w)
                elif isinstance(lock, dict):
                    ok = (n, lock["switch"]) in flags or a in rooms
                else:
                    ok = lock != "clear" or a in rooms or self.beatable(b)
                if ok:
                    rooms |= {a, b}
            for link in self.links:
                a, b = link.ends[0][0], link.ends[1][0]
                if a in rooms or b in rooms:
                    rooms |= {a, b}
            if (len(rooms), len(flags)) == before:
                return rooms, flags, keys, boss, locked

    def there(self, f, t, flags):
        """Whether a chest can be opened: it has appeared, and the ring of fire round it is out"""
        if "_ring" in t and (f.home.number, t["_ring"]["flag"]) not in flags:
            return False
        appear = t.get("appear")
        if appear is None:
            return True
        return self.beatable(f) if appear == "cleared" else (f.home.number, appear["switch"]) in flags

    def run(self, goals):
        """Locks opened until every order of the small keys goes on, and everything's reached: first what waits for a
        switch nothing here sets (the game's by a thing of its own: it waits for the room's creatures instead, where
        it has some), then whatever still shuts Link out"""
        set_ = {flag for f in self.floors
                for flag in self.own(f, f.sets | set(f.enter) | (set(f.cleared) if self.beatable(f) else set()))}
        set_ |= {(d.number, flag) for d in self.ds for _, flag in d.chains}
        for f in self.floors:
            for _, t in f.puts:
                if t["kind"] == "chest" and isinstance(t.get("appear"), dict) and \
                        (f.home.number, t["appear"]["switch"]) not in set_:
                    self.instead(t, "appear", f, f"A chest of {f.name}")
                if "_ring" in t and (f.home.number, t["_ring"]["flag"]) not in set_:
                    self.unring(t, f)
        for w in self.ways:
            if w.kind != "boss" and isinstance(w.lock, dict) and "switch" in w.lock and \
                    (w.floors[0].home.number, w.lock["switch"]) not in set_:
                lock = {"lock": w.lock}
                self.instead(lock, "lock", w.floors[1], f"The door between {w.floors[0].name} and {w.floors[1].name}")
                w.lock = lock.get("lock")
        for _ in range(200):
            stuck = self.stuck()
            if stuck is not None:
                stuck.lock = None
                self.notes.append(f"The door between {stuck.floors[0].name} and {stuck.floors[1].name} isn't locked")
                continue
            keys = {(w.floors[0].home.number, w.lock["key"]) for w in self.ways
                    if w.kind != "boss" and isinstance(w.lock, dict) and "key" in w.lock}
            rooms, flags, _, boss, _ = self.explore(keys)
            shut = [w for w in self.ways if (w.floors[0] in rooms) != (w.floors[1] in rooms)]
            barred = next((w for w in shut if w.kind != "boss"), None)
            if barred is not None:
                barred.lock = None
                self.notes.append(f"The door between {barred.floors[0].name} and {barred.floors[1].name} isn't barred")
                continue
            hidden = [(f, t) for f in rooms for _, t in f.puts if t["kind"] == "chest" and not self.there(f, t, flags)]
            if hidden:
                for f, t in hidden:
                    if "_ring" in t:
                        self.unring(t, f)
                    else:
                        del t["appear"]
                        self.notes.append(f"A chest of {f.name} is there from the start")
                continue
            if not shut:
                break
            far, home = self.ways_from_entry(), shut[0].floors[0].home
            f = max((f for f in rooms - set(goals) if f.home is home),
                    key=lambda f: (len(f.seen) >= 2 * SMALL, far.get(f, 0), f.name))
            self.notes.append(f"The boss key is in {f.name}")
            self.key(f, "GI_KEY_BOSS")
        return self

    def unring(self, t, f):
        del t["_ring"]
        self.notes.append(f"A chest of {f.name} has no ring of fire round it")

    def ways_from_entry(self):
        """{Floor: how many doors and stairs it is from where Link comes in}"""
        pairs = [w.floors for w in self.ways if w.kind != "boss"] + [[e[0] for e in link.ends] for link in self.links]
        far, todo = {self.entry: 0}, [self.entry]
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
        used = {t["flag"] for g in f.home.floors for _, t in g.puts if t["kind"] == "chest"}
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
            spare = {n for n, found in keys.items() if found > sum(1 for m, _ in opened if m == n)}
            on = [w for w in locked if w.floors[0].home.number in spare]
            if locked and not on:
                return locked[0]
            for w in on:
                todo.append(opened | {(w.floors[0].home.number, w.lock["key"])})
        return None


# ---------------------------------------------------------------------------------------------------------------------
# The project


class Builder:
    def __init__(self, S, rt, id, plan):
        self.S, self.rt, self.id, self.plan, self.notes = S, rt, id, plan, []

    def project(self):
        rt, plan = self.rt, self.plan
        title = name_of(rt, plan)
        lair = plan.get("lair")
        out = {"format": "maker-2", "name": title,
               "about": f"{title}, read from your own copy of the game and built again of the maker's own parts: every "
                        "wall, chest and creature can be changed. Its doors, keys and switches are the game's; where "
                        "the game asks for a form or an item to get somewhere, there are slopes and stairs",
               "text": {}, "flags": [], "cards": {},
               # Its own game begins in it; and its clock is its game's: Ocarina of Time's stands still in a dungeon
               "start": {"scene": "temple", "spawn": 0}, "begin": "dungeon",
               "clock": "still" if plan.get("game") == "oot" else "runs", "scenes": []}
        link = temple_links.link_of(self.id)
        if link:
            out["link"] = link
        if lair:
            out["flags"] += ["boss_beaten", "boss_heart"]
            if "boss" in plan:
                out["text"]["boss_title"] = {"text": scene_name(rt, plan, lair).split("'s ")[0], "box": "title"}
        parts = [Dungeon(self.S, rt, scene, plan, n, self.notes) for n, scene in enumerate(plan["scenes"])]
        gates = self.gates(parts)
        for d in parts:
            if d.finer:
                self.ways_out(d, parts)
            d.make_floors({r for gate in gates for e, r, _ in gate if e is d} | {r for r, _ in d.outs})
        for gate in gates:
            link = Link(*([d.floor_near(r, pos), (cell_of(pos[0], pos[2]), snap(pos[1]))] for d, r, pos in gate))
            for d in dict.fromkeys(d for d, _, _ in gate):
                d.links.append(link)
        if gates:
            self.whole(parts)
        for n, d in enumerate(parts):
            d.build()
            if lair and n == plan.get("lair_in", len(parts) - 1):
                self.lair(d, lair, out["cards"])
        left = []
        for n, d in enumerate(parts):
            d.reach()
            d.halls()
            f = Furnish(d, rt, self.notes)
            f.run()
            left.append(f.left)
            for floor, cell, small in f.minis:
                flag = f"beaten_{floor.name}" + (f"_{n + 1}" if n else "")
                out["flags"].append(flag)
                small = small if isinstance(small, dict) else dict(boss_of(small, out["cards"]), music="oot:mini_boss")
                floor.puts.append((cell, dict(small, reward={"flag": flag})))
            self.locks(d)
            if plan.get("prize") and not n:
                self.prize(d)
            for room, rooms in plan.get("after", {}).items() if not n else ():
                self.after(d, room, rooms)
        for ds in [parts] if plan.get("joined") else [[d] for d in parts]:
            Solver(ds, self.notes).run([d.lair or d.on[0] for d in ds if d.lair or d.on])
        for d in parts:
            self.sticks(d)
        papers = Papers(self.S, plan.get("game", "mm"), plan.get("papers", parts[0].scene))
        writers = [Writer(d, plan, n, parts, papers) for n, d in enumerate(parts)]
        for w in writers:
            w.number()
        for w in writers:
            w.lead()
        for d, w, things in zip(parts, writers, left):
            temple_props.Rest(d, rt, w.height).run(things)
        for n, d in enumerate(parts):
            title_key = "title" if n == 0 else f"title_{n + 1}"
            name = title if n == 0 else scene_name(rt, plan, d.scene)
            if len(name) > TITLE_WIDE:
                name = "\n".join(name.rsplit(" ", 1))
            out["text"][title_key] = {"text": name}
            out["scenes"].append(writers[n].scene(title_key))
        if "fight" in plan:
            self.own_lair(out["scenes"], papers)
        out["places"] = [dict(TOWN_DOOR, to={"scene": "temple", "spawn": 0})]
        return out, list(dict.fromkeys(self.notes))

    def gates(self, parts):
        """[((a Dungeon, room, pos), (a Dungeon, room, pos))]: the loading zones that join a temple's own scenes (a plan
        with "joined"), each a pair of stairs. A zone that leads near one that leads back near it is the same gate, each
        end where Link comes out there; one that puts him back in the room he left (a pit, a guard's catch) is none. A
        plan's "ways" are gates too, for scenes the game goes to by a talk: {scene: (another, an actor's name, which of
        them)}: from beside that one, to where Link comes into the scene"""
        if not self.plan.get("joined"):
            return []
        home = {scene: d for d in parts for scene in d.scenes}
        found = [((d, room, pos), (home[to],) + home[to].arrival(to, n)) for d in parts
                 for (to, n), room, pos in d.zones() if to in home]

        def by(a, b):
            return a[0] is b[0] and max(abs(a[2][0] - b[2][0]), abs(a[2][2] - b[2][2])) <= SAME_GATE

        out, done = [], []
        for k, (a, b) in enumerate(found):
            if k in done or a[:2] == b[:2]:
                continue
            back = next((j for j, (c, e) in enumerate(found) if j > k and by(c, b) and by(e, a)), None)
            if back is not None:
                done.append(back)
                a = found[back][1]
            out.append((a, b))
        for scene, (at, name, k) in self.plan.get("ways", {}).items():
            out.append(((home[at],) + home[at].actor(at, name, k), (home[scene],) + home[scene].arrival(scene, 0)))
        for gate in out:
            for d, room, pos in gate:
                d.gate(room, pos)
        return out

    def whole(self, parts):
        """Every floor of a temple whose scenes are joined is come to from where Link first does: where no way of the
        game's leads onto one (he jumps down to it there, or swings up), a stair from the nearest of its room's that is,
        the furthest in of those as near: no short way in"""
        ways = [link.floors() for d in parts for link in d.links]
        for d in parts:
            ways += [[d.floor_near(r, pos) for r in rooms] for rooms, pos, *_ in d.doors]
            ways += [[d.floor_near(a, pa), d.floor_near(b, pb)] for a, pa, b, pb in d.stairs]
        entry = parts[0].floor_near(parts[0].entry_room(), parts[0].entry_pos())
        while True:
            seen = joined([entry], ways)
            stairs = []
            for f in (f for d in parts for f in d.floors if f not in seen and f.h):
                for g in f.home.of[f.room.index]:
                    if g in seen and g.h:
                        far, link = closest(g, f)
                        stairs.append(((far // STOREY, -seen[g], far, len(stairs)), f.home, link))
            if not stairs:
                break
            _, d, link = min(stairs, key=lambda p: p[0])
            d.links.append(link)
            ways.append(link.floors())
        for d in parts:  # (nothing leads to the rest in the game either)
            d.links = [link for link in d.links if link.ends[0][0] in seen]

    def all_beaten(self, d, rooms, f):
        """The switch flag set, by events in floor f, once each of a scene's `rooms` (floors) has been cleared"""
        flags = []
        for g in rooms:
            flags.append(d.free_flag())
            g.cleared.append(flags[-1])
            cell = next(c for c in g.seen if c not in g.used and c not in g.water)
            g.puts.append((cell, {"kind": "event", "when": {"cleared": True}, "then": {"set": {"switch": flags[-1]}}}))
        spot = next(c for c in f.seen if c not in f.used and c not in f.water)
        while len(flags) > 1:
            four, rest = flags[:4], flags[4:]
            flag = d.free_flag()
            d.chains.append((set(four), flag))
            f.puts.append((spot, {"kind": "event", "when": {"flags": [{"switch": n} for n in four]},
                                  "then": {"set": {"switch": flag}}}))
            flags = rest + [flag]
        return flags[0]

    def after(self, d, room, rooms):
        """A chest the game shows once other rooms are done with (a plan's "after": {its room: theirs}, by number): once
        those are cleared"""
        f = next(f for f in d.of[room] if any(t["kind"] == "chest" for _, t in f.puts))
        chest = next(t for _, t in f.puts if t["kind"] == "chest" and isinstance(t.get("appear"), dict))
        chest["appear"] = {"switch": self.all_beaten(d, [d.of[r][0] for r in rooms], f)}

    def prize(self, d):
        """What a house gives for all of its creatures beaten (a plan's "prize": the item in a chest by the way in)"""
        f = d.entry
        flag = self.all_beaten(d, [g for g in d.floors if g.seen and any(t["kind"] in FOES for _, t in g.puts)], f)
        free = [c for c in f.seen if c not in f.used and c not in f.flat and c not in f.water and f.whole_without(c)]
        need(free, "no room for this place's prize", code="temple-prize")
        cell = min(sorted(free), key=lambda c: abs(abs(c[0] - d.entry_cell[0]) + abs(c[1] - d.entry_cell[1]) - 4))
        used = {t["flag"] for g in d.floors for _, t in g.puts if t["kind"] == "chest"}
        f.used.add(cell)
        f.solid.add(cell)
        f.puts.append((cell, {"kind": "chest", "yaw": 0, "item": self.plan["prize"], "size": "big",
                              "appear": {"switch": flag}, "flag": next(n for n in range(32) if n not in used)}))

    def ways_out(self, d, parts):
        """A scene's other ways out of the dungeon (d.outs: (room, pos)): its loading zones that lead to none of the
        dungeon's own scenes, away from where Link comes in and from each other"""
        home = {scene for e in parts for scene in e.scenes} | {self.plan.get("lair")}
        seen = [] if d.number else [(d.entry_room(), d.entry_pos())]
        for (to, _), room, pos in d.zones():
            if to not in home and all(max(abs(pos[0] - at[0]), abs(pos[2] - at[2])) >= FAR_OUT * CELL or
                                      abs(pos[1] - at[1]) >= STOREY for _, at in seen):
                seen.append((room, pos))
                d.gate(room, pos)
                d.outs.append((room, pos))

    def way_to(self, d, scene):
        """(room, pos) of the way to the boss's scene that has no boss door: a loading zone, or beside someone the game
        has Link talk to (a plan's "lair_by")"""
        if "lair_by" in self.plan:
            return d.actor(*self.plan["lair_by"])
        for (to, _), room, pos in d.zones():
            if to == scene and room in d.of:
                return room, pos
        return next(((r.index, r.read["way_on"]) for r in d.rooms if r.index in d.of and r.read.get("way_on")), None)

    def before(self, d, scene):
        """(the floor before the boss's arena, the cell and the height of the way to it there, its boss door)"""
        boss = next((w for w in d.ways if w.kind == "boss"), None)
        if boss is not None:
            return boss.floors[0], boss.step(0), boss.y, boss
        # (no boss door: the lair is past the loading zone of the game's own way to it)
        way = self.way_to(d, scene)
        need(way is not None, "this temple has no way to its boss", code="temple-boss")
        ante, at = d.floor_near(*way), way[1]
        return ante, d.shifted(ante, cell_of(at[0], at[2])), snap(at[1]), None

    def way_in(self, d, ante, step, y, boss):
        """(the cell of that floor for the stair to the arena, its height): as far past the boss door as it goes, and,
        where there's no more than the door's own floor, dug deeper for it"""
        far = [c for c in ante.h if c not in ante.fixed]
        end = step, y
        if boss is not None and far:
            c = max(sorted(far), key=lambda c: abs(c[0] - step[0]) + abs(c[1] - step[1]))
            end = c, ante.h[c]
        elif boss is not None:
            free, out = d.free(ante), boss.step(1)
            for c in boss.cells(0)[-PAD_DEEP * 2:]:
                for k in range(1, 4):
                    n = (c[0] + k * (step[0] - out[0]), c[1] + k * (step[1] - out[1]))
                    if n not in ante.h and free(n):
                        ante.h[n] = ante.h[step]
                        end = n, ante.h[n]
        return end

    def own_lair(self, scenes, papers):
        """The boss's own room of the game's, the last of the project's scenes, or beside the rooms of the one that's
        its (a plan's "lair_in": a project has only so many scenes)"""
        plan = self.plan
        lair = boss_scene(self.S, self.rt, plan, papers)
        (room,), (spawn,) = lair["rooms"], lair["spawns"]
        boss = next(t for t in room["put"] if t["kind"] == "boss")
        boss["reward"] = {"flag": "boss_beaten", "heart": "boss_heart", "warp": "back"}
        if "lair_in" in plan:
            scene = scenes[plan["lair_in"]]
            west = min(r["at"][0] for r in scene["rooms"]) - ASIDE_LAIR
            by = (west - room["at"][0] - len(room["cells"][0]) * room["cell"], 0, 0)
            beside = moved.scene_moved({"rooms": [room], "spawns": [spawn]}, by)
            scene["rooms"] += beside["rooms"]
            scene["spawns"] += beside["spawns"]
        else:
            scenes.append(lair)

    def lair(self, d, scene, cards):
        """The boss's arena, from its own scene, past the boss door's little room: a stair leads to it (a pad with no
        way back, to one of the game's own: own_lair)"""
        d.unstand()
        ante, step, y, boss = self.before(d, scene)
        if "fight" in self.plan:
            d.on = ante, d.pad(ante, *self.way_in(d, ante, step, y, boss), None)[0]
            self.reached(d, ante)
            return
        room = max((Room(len(d.rooms), r) for r in read_rooms(self.S, self.rt, self.plan, scene)),
                   key=lambda r: len(r.heights))
        # (an arena bigger than a room can be, or a sea with a rock in it: its middle, at the height most of it has)
        disc = {(i, j) for i in range(-10, 10) for j in range(-10, 10) if (i + 0.5) ** 2 + (j + 0.5) ** 2 <= 101}
        near_ = {c: y for c, ys in room.heights.items() if c in disc for y in ys[:1]}
        level = max(sorted(set(near_.values())), key=list(near_.values()).count) if near_ else 0
        cells = {c: level for c, y in near_.items() if abs(y - level) <= 2 * HOP}
        if len(cells) * 2 < len(disc):
            cells = {c: level for c in disc}
        f = Floor(room, cells, "lair", d)
        edge, down = -min(c[0] for c in cells), d.south - min(c[1] for c in cells)
        f.h = {(i + edge, j + down): y for (i, j), y in f.h.items()}
        f.shift = (edge, down)
        south = max(c[1] for c in f.h)
        mid = [c for c in f.h if c[1] == south]
        pad = min(mid, key=lambda c: abs(c[0] - edge))
        link = Link([ante, (step, y)], [f, (pad, level)])
        d.floors.append(f)
        d.of[room.index] = [f]
        d.lair = f
        link.ends[0][1] = self.way_in(d, ante, step, y, boss)
        d.links.append(link)
        d.stair(link)
        for floor in (ante, f):
            self.reached(d, floor)
        cells = [c for c in f.h if c not in f.fixed]
        cell = min(sorted(cells), key=lambda c: abs(c[0] - edge) + abs(c[1] - (south - 14)))
        f.used.add(cell)
        f.kinds.add("boss")
        f.puts.append((cell, dict(boss_of(self.plan["boss"], cards), title="boss_title", music=self.plan["boss_music"],
                                  reward={"flag": "boss_beaten", "heart": "boss_heart", "warp": "back"})))

    @staticmethod
    def reached(d, f):
        """A floor's ways all walkable to, the one just made with them"""
        for end in list(f.ends):
            if not f.carve(end, d.free(f)):
                d.climb(f, end)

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
                if t["kind"] == "creature" and (FIGHTERS[t["creature"]].get("creature") or {}).get("catches"):
                    t["catches"] = False  # (a guard to be beaten fights)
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

    def __init__(self, d, plan, number, parts, papers):
        self.d, self.plan, self.place, self.parts, self.papers = d, plan, number, parts, papers

    def number(self):
        """Its spawns: where Link first comes in, then each of its stairs' ends"""
        d = self.d
        self.spawns = spawns = [{"room": d.entry.name, "cell": None, "at": d.entry_cell, "yaw": 0, "mode": "walk"}]
        for link in d.links:
            for k in (0, 1):
                f, pad, out = link.ends[k][0], link.pad[k], link.out[k]
                if f.home is not d:
                    continue
                link.spawn[k] = len(spawns)
                yaw = {(1, 0): 90, (-1, 0): 270, (0, 1): 0, (0, -1): 180}[(out[0] - pad[0], out[1] - pad[1])]
                spawns.append({"room": f.name, "cell": None, "at": out, "yaw": yaw, "mode": "stand"})
        need(len(spawns) <= SPAWNS_MAX, f"this temple comes to {len(spawns)} stairs' ends, past {SPAWNS_MAX}",
             code="temple-spawns")

    def lead(self):
        """Its exits: {Floor: {cell: where it leads}}"""
        d = self.d
        self.exits = {}
        for link in d.links:
            for k in (0, 1):
                f, to = link.ends[k][0], link.ends[1 - k][0].home
                if f.home is d:
                    self.exits.setdefault(f, {})[link.pad[k]] = {"scene": to.name, "spawn": link.spawn[1 - k]}
        for f, pad in filter(None, d.outs):
            if f in d.floors:
                self.exits.setdefault(f, {})[pad] = "back"
        if d.on:  # (to its boss's own room: a scene's only spawn, or this one's last: Builder.own_lair)
            f, pad = d.on
            self.exits.setdefault(f, {})[pad] = {"scene": d.name, "spawn": len(self.spawns)} \
                if "lair_in" in self.plan else {"scene": "lair", "spawn": 0}
        self.way_out(self.spawns[0])

    def scene(self, title):
        d, spawns = self.d, self.spawns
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
        return {"name": d.name, "title": title, "kind": "dungeon",
                "music": music[min(self.place, len(music) - 1)], "rooms": rooms, "doors": doors, "spawns": spawns}

    def way_out(self, spawn):
        """The way back out beside where Link comes in, and, in the last room of a temple of two halves, the way on. A
        scene joined to the first by its own ways has neither"""
        d = self.d
        f, at = d.entry, d.entry_cell
        yaw = d.entry_yaw
        if self.place and self.plan.get("joined"):
            spawn["yaw"] = int(round(yaw / 90.0)) % 4 * 90
            self.face(spawn)
            return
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
        to = "back" if self.place == 0 else {"scene": self.parts[0].name, "spawn": 0}
        self.exits.setdefault(f, {})[pad] = to
        self.face(spawn)
        if self.place + 1 < len(self.parts) and not self.plan.get("joined"):
            goal = self.last_room()
            cells = [c for c in goal.seen if c not in goal.used and c not in goal.flat and c not in goal.water and
                     all(n in goal.seen for n in near(c)) and goal.whole_without(c)]
            cells = cells or [c for c in goal.seen if c not in goal.used and c not in goal.flat]
            cell = max(sorted(cells), key=lambda c: abs(c[0] - goal.start[0]) + abs(c[1] - goal.start[1]))
            goal.flat.add(cell)
            self.exits.setdefault(goal, {})[cell] = {"scene": self.parts[self.place + 1].name, "spawn": 0}

    def face(self, spawn):
        """Link comes in facing the way his spawn says, walking in on the floor ahead of him (WALK_IN: he goes on
        through a wall). With none there he's turned to the side with the most of it; before a step up or a drop he
        stands"""
        f, at, yaw = self.d.entry, self.d.entry_cell, spawn["yaw"]
        least = math.ceil((WALK_IN[SPAWN_MODES["walk"]] - CELL / 2) / CELL)

        def ahead(yaw):
            """(the floor's cells ahead, up to four, how many of them he can walk in on)"""
            step, cells, on = {0: (0, 1), 90: (1, 0), 180: (0, -1), 270: (-1, 0)}[yaw % 360], [], True
            walk = 0
            for n in range(1, 5):
                c, last = (at[0] + step[0] * n, at[1] + step[1] * n), (cells or [at])[-1]
                if c not in f.h or c in f.pit or c in f.pads or c in self.exits.get(f, ()):
                    break
                cells.append(c)
                on = on and abs(f.h[c] - f.h[last]) <= WALK_RISE
                walk += on
            return cells, walk

        if not ahead(yaw)[0]:
            yaw = max((yaw + 90, yaw + 270, yaw + 180), key=lambda y: (ahead(y)[1], len(ahead(y)[0]))) % 360
        cells, walk = ahead(yaw)
        spawn["yaw"] = yaw
        if walk < least:
            spawn["mode"] = "stand"
        f.fixed.update(cells[:least])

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
        cells = {(c[0] - f.shift[0] - f.room.far, c[1] - f.shift[1]): c for c in f.h}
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
                    if u >= 0 and w >= 0 and u + w <= 1 and off < floors.get(c, (60,))[0] - skins.SAME:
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
            # (a thing is at its cell, or at a spot of its own; its path's points are either too)
            room["put"] = [dict({"kind": t["kind"]}, **({} if "pos" in t else {"cell": [c[0] - x0, c[1] - z0]}),
                                **{k: v for k, v in t.items() if k != "kind"}) for c, t in f.puts]
            for t in room["put"]:
                for key in ("path", "stands"):
                    if key in t:
                        t[key] = [[p[0] - x0, p[1] - z0] if len(p) == 2 else p for p in t[key]]
        return room

    def height(self, f):
        """Its walls' top: over its highest floor and its ways, under the room over it (never one beside it, past a door)"""
        d = self.d
        need_ = [f.high() + 75] + [w.y + ROOF_MIN[w.kind] for w in d.ways if f in w.floors]
        want = max([f.high() + (ROOF_ABYSS if d.scene in self.plan.get("abyss", ()) else f.roof)] + need_)
        for g in d.floors:
            if g is not f and g.h and g.low() >= f.high() and g.low() - UNDER < want and \
                    any(n in g.h and (n == c or not d.between(f, g, c, n)) for c in f.h for n in [c] + near(c)):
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
