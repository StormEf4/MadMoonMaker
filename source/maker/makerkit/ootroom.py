"""
Ocarina of Time's dungeons, read from the maker's own ROM of it (US 1.0; oot.py) as gameroom.py reads Majora's Mask's
rooms, so that temple.py builds them again the same way (maker/README.md, "The game's temples"):

  rooms(scene)            how many rooms one of DUNGEONS' scenes has
  name(scene)             its name for a maker
  leads(S, scene)         where its loading zones lead among them, and arrivals(S, scene) where Link comes in: gameroom's
  room(S, rt, scene, i)   one of its rooms, as gameroom.room answers it, in Majora's Mask's words: the two games keep a
                          scene's files alike (its header, collision, doors, actors), but number their actors, items and
                          flags their own ways, so each door, chest, switch and creature is given here as the actor of
                          Majora's Mask it's like, with that one's params (ACTORS, DOORS, ITEMS, and LIKE for a trap,
                          a plant or a lift); one with no like is left out. Four keys more: an actor's "stand", the
                          maker's creature that stands for it, by name; its "extra", for what its room can do without
                          (temple_props.py puts it back where there's space for it); its "slides", what a blade or a
                          boulder goes along that this game keeps no path for (_thing); and "way_on", where the room
                          leads on to the dungeon's boss's scene, or None

Nothing of a dungeon is here: DUNGEONS has each scene's row of the ROM's file table, checked against its own room list
as it's read, and its name. No picture, model or sound of Ocarina of Time's is used: a dungeon made from it is of the
maker's own looks and Majora's Mask's things, and builds with that ROM alone.
"""

import math
import struct

from . import gameroom, oot, oot_actors
from .base import need

# Each scene: its file's row of the ROM's file table (its rooms' are the rows after it), its rooms, its name
DUNGEONS = {
    "deku_tree": (1137, 12, "Inside the Deku Tree"),
    "dodongos_cavern": (1007, 17, "Dodongo's Cavern"),
    "jabu_jabu": (1202, 16, "Inside Jabu-Jabu's Belly"),
    "forest_temple": (1113, 23, "Forest Temple"),
    "fire_temple": (1085, 27, "Fire Temple"),
    "water_temple": (1159, 23, "Water Temple"),
    "shadow_temple": (1219, 23, "Shadow Temple"),
    "spirit_temple": (1282, 29, "Spirit Temple"),
    "ganons_castle": (1417, 20, "Inside Ganon's Castle"),
    "ganons_tower": (1375, 10, "Ganon's Tower"),
    "deku_tree_boss": (1366, 2, "Queen Gohma"),
    "dodongos_cavern_boss": (1363, 2, "King Dodongo"),
    "jabu_jabu_boss": (1329, 2, "Barinade"),
    "forest_temple_boss": (1243, 2, "Phantom Ganon"),
    "fire_temple_boss": (1332, 2, "Volvagia"),
    "water_temple_boss": (1372, 2, "Morpha"),
    "spirit_temple_boss": (1388, 4, "Twinrova"),
    "shadow_temple_boss": (1369, 2, "Bongo Bongo"),
    "ganondorf_boss": (1386, 1, "Ganondorf"),
    "bottom_of_the_well": (1447, 7, "Bottom of the Well"),
    "ice_cavern": (1312, 12, "Ice Cavern"),
    "gerudo_training": (1248, 11, "Gerudo Training Ground"),
    "gerudos_fortress": (1063, 2, "Gerudo's Fortress"),
    "thieves_hideout": (1440, 6, "Thieves' Hideout"),
    "royal_tomb": (1459, 3, "Royal Family's Tomb"),
    "dampes_grave": (1401, 7, "Dampe's Grave"),
    "tower_outside": (1397, 1, "Ganon's Tower, falling"),
    "tower_falling": (1481, 5, "Inside the falling tower"),
    "castle_falling": (1493, 2, "Inside the falling castle"),
    "ganon_boss": (1487, 1, "Ganon"),
}
# The scenes that others lead into, by that game's number of them
NUMBERS = {0x0C: "thieves_hideout", 0x0E: "tower_falling", 0x0F: "castle_falling", 0x1A: "tower_outside",
           0x4F: "ganon_boss", 0x5D: "gerudos_fortress"}
CODE, CODE_AT, ENTRANCES = 27, 0x800110A0, 0x800F9C90  # Its code file's row, where it's in memory, its entrance table

MORE_NEAR = 400  # A floor no room draws is the nearest one's within this
NO_FLAG, NO_FLAG_MM = 0x3F, 0x7F  # A switch flag that's none: Ocarina's have 6 bits, Majora's Mask's 7
DOOR, SHUTTER, HOLL = 0x09, 0x2E, 0x23
DOOR_LOCKED = 1                   # En_Door's type opened by a small key
# Door_Shutter's types as Majora's Mask's: cleared, by a switch, from one side, the boss's, by a small key
SHUTTERS = {1: 1, 2: 2, 3: 3, 4: 2, 5: 5, 7: 2, 0xB: 4}
HOLL_DOWN = (1, 2, 5)             # En_Holl's that are a hole or a shaft (z_en_holl.c)

# What's in a room, by its actor's number: what it's like, and how its params read
BOX, ITEM00, SWITCH, TORCH, BLOCK, TIMER, LIGHT, RUPEES = 0x0A, 0x15, 0x12A, 0x5E, 0xFF, 0x187, 0x150, 0x117
POTS = {0x111: "ACTOR_OBJ_TSUBO", 0x110: "ACTOR_OBJ_KIBAKO", 0x1A0: "ACTOR_OBJ_KIBAKO2"}
# What temple_props.py puts back: those Majora's Mask has too, and reads the same way, or has one like of any params
LIKE = {
    0x125: ("ACTOR_EN_KUSA", None), 0x94: ("ACTOR_OBJ_MURE", None), 0x11C: ("ACTOR_EN_HONOTRAP", None),
    0x1C7: ("ACTOR_BG_ICICLE", None), 0x12C: ("ACTOR_OBJ_LIFT", None),
    0x4C: ("ACTOR_EN_BOMBF", 0), 0x0C: ("ACTOR_BG_SPOUT_FIRE", 0), 0x11D: ("ACTOR_EN_TUBO_TRAP", 0),
    0x15F: ("ACTOR_OBJ_HUNSUI", 0), 0x26: ("ACTOR_EN_HATA", 0), 0xF0: ("ACTOR_EN_LIGHT", 2),
}
FLAME, HOOKSHOT, BLADES, RING, BOULDER, ICE, WEB, ROCK, LOG, FIRE_ROCK, MIRROR_BOULDER, POE_TORCH = (
    0x08, 0x12D, 0x80, 0x49, 0x130, 0xEF, 0x0F, 0x127, 0x51, 0xB5, 0xF9, 0x105)
POE_FLAMES = (13, 8, 2, 3)        # Its four sisters' torches' colours, as En_Light numbers them
ICE_SIZES = {1: 60}               # Bg_Ice_Shelter's small one, as Obj_Ice_Poly is sized (the others: 100)
BIG_RINGS = (0, 1, 3, 5, 6)       # Bg_Hidan_Curtain's types that burn round something wide
BLADE_FAR, BLADE_ON = 40, 1200    # En_Trap: a step of how far it goes, and how far one goes that only a wall stops

# Its chests' items (GetItemID there) by Majora's Mask's names; one it hasn't got by one that does what it did there
ITEMS = {
    0x01: "GI_BOMBS_5", 0x02: "GI_DEKU_NUTS_5", 0x03: "GI_BOMBCHUS_10", 0x04: "GI_QUIVER_30", 0x05: "GI_QUIVER_30",
    0x06: "GI_MASK_ZORA", 0x07: "GI_DEKU_STICKS_1", 0x08: "GI_HOOKSHOT", 0x09: "GI_HOOKSHOT", 0x0A: "GI_LENS_OF_TRUTH",
    0x0D: "GI_MASK_GORON", 0x29: "GI_SHIELD_HERO", 0x2A: "GI_SHIELD_HERO", 0x2B: "GI_SHIELD_MIRROR",
    0x2C: "GI_MASK_GORON", 0x2D: "GI_MASK_ZORA", 0x2E: "GI_MASK_ZORA", 0x2F: "GI_MASK_BUNNY", 0x32: "GI_BOMB_BAG_20",
    0x33: "GI_BOMB_BAG_30", 0x35: "GI_MASK_GORON", 0x36: "GI_MASK_GORON", 0x3D: "GI_HEART_CONTAINER",
    0x3E: "GI_HEART_PIECE", 0x3F: "GI_KEY_BOSS", 0x42: "GI_KEY_SMALL", 0x44: "GI_RUPEE_BLUE",
    0x48: "GI_RECOVERY_HEART", 0x49: "GI_ARROWS_10", 0x4A: "GI_ARROWS_10", 0x4B: "GI_ARROWS_30",
    0x4C: "GI_RUPEE_GREEN", 0x4D: "GI_RUPEE_BLUE", 0x4E: "GI_RUPEE_RED", 0x55: "GI_RUPEE_PURPLE",
    0x56: "GI_RUPEE_HUGE", 0x58: "GI_ARROW_FIRE", 0x59: "GI_ARROW_ICE", 0x5A: "GI_ARROW_LIGHT", 0x64: "GI_DEKU_NUTS_10",
    0x66: "GI_BOMBS_10", 0x67: "GI_BOMBS_20", 0x6A: "GI_BOMBCHUS_5", 0x6B: "GI_BOMBCHUS_20",
}
MAP, COMPASS = 0x41, 0x40
MAP_MM, COMPASS_MM = 0x3E, 0x3F  # (temple.py's: its manifest leaves them out)
OTHER_ITEM = "GI_RUPEE_RED"

# Its creatures, by its own code (oot_actors.ENEMIES): one's name, and which of its params say which of its variants (one
# they don't name: its first). What isn't there yet has a body of the maker's (fighters.py): a guard (and None), or one
# fought alone
CREATURES = {
    0x02: ("oot_stalfos", 0xFF, {3: "ceiling"}), 0x0D: ("oot_poe", 0xFF, {2: "sharp", 3: "flat"}),
    0x0E: ("oot_octorok", 0, {}), 0x11: ("oot_wallmaster", 0, {}), 0x12: ("oot_dodongo", 0, {}),
    0x13: ("oot_keese", 0xFFFF, {0: "fire", 1: "fire", 3: "perched", 4: "ice", 0x8003: "unseen"}),
    0x1B: ("oot_tektite", 0xFFFF, {0xFFFE: "blue"}), 0x1C: ("oot_leever", 0xFF, {1: "big"}),
    0x1D: ("oot_peahat", 0xFFFF, {0: "flying"}), 0x25: ("oot_lizalfos", 0, {}),
    0x2B: ("oot_gohma_larva", 0xFF, {8: "ceiling"}), 0x2F: ("oot_baby_dodongo", 0, {}), 0x34: ("oot_biri", 0, {}),
    0x35: ("oot_tailpasaran", 0, {}), 0x37: ("oot_skulltula", 0xFF, {1: "big", 2: "unseen"}),
    0x38: ("oot_torch_slug", 0, {}), 0x3A: ("oot_stinger", 0xFF, {0: "four"}),
    0x4B: ("oot_moblin", 0xFFFF, {0xFFFF: "spear"}), 0x54: ("oot_armos", 0xFFFF, {0: "statue"}),
    0x55: ("oot_deku_baba", 0xFF, {1: "big"}), 0x60: ("oot_mad_scrub", 0, {}), 0x63: ("oot_bari", 0, {}),
    0x69: ("oot_bubble", 0xFF, {0xFE: "red", 0xFD: "white", 0xFC: "green", 0xFB: "big_green"}),
    0x8A: ("oot_beamos", 0xFF, {0: "large"}), 0x8E: ("oot_floormaster", 0x8000, {0x8000: "unseen"}),
    0x90: ("oot_redead", 0xFF, {0: "walking", 2: "crying", 3: "unseen"}),
    0x91: ("oot_poe_sister", 0x300, {0x100: "red", 0x200: "blue", 0x300: "green"}),
    0x93: ("oot_poe_sister", 0x300, {0x100: "red", 0x200: "blue", 0x300: "green"}), 0x99: ("oot_flare_dancer", 0, {}),
    0xA4: ("oot_dead_hand", 0, {}), 0xA5: ("oot_dead_hands_hand", 0, {}), 0xB6: ("oot_flobbery", 0, {}),
    0xC5: ("oot_shell_blade", 0, {}), 0xC7: ("oot_withered_deku_baba", 0, {}), 0xDD: ("oot_like_like", 0, {}),
    0xDE: ("oot_tentacle", 0xFF, {1: "green", 2: "blue"}), 0xDF: ("oot_electric_tentacle", 0, {}),
    0xEC: ("oot_spike", 0, {}), 0xF6: ("oot_anubis", 0, {}),
    0x113: ("oot_iron_knuckle", 0xFF, {2: "black", 3: "white"}), 0x115: ("oot_skull_kid", 0, {}),
    0x121: ("oot_freezard", 0xFFFF, {0xFFFF: "rises"}), 0x18C: ("oot_water_stinger", 0, {}),
    0x192: ("oot_mad_scrub", 0, {}), 0x197: ("oot_gerudo_thief", 0, {}), 0x1AF: ("oot_wolfos", 0xFF, {1: "white"}),
    0x1B0: ("oot_stalchild", 0xFF, {5: "big"}), 0x1C0: ("oot_guay", 0, {}),
    0x186: ("gerudo_guard", None), 0x95: ("oot_gold_skulltula", None), 0x33: "dark_link", 0xC6: "big_octo",
}
# Those of another name by their params: (their actor, its params' low byte)
OTHERS = {(0x25, 0xFE): "oot_dinolfos", (0x90, 0xFE): "oot_gibdo", (0x90, 0xFD): "oot_gibdo"}
WALLTULA = 0x95                   # En_Sw: a gold one's params have GOLD, the rest are plain
GOLD = 0x8000
GUARD, GUARD_SPEED = 0x186, 2.0  # En_Ge2, and how fast it walks its beat (z_en_ge2.c)

_CACHE = {"rom": None, "scenes": {}, "rooms": {}}


def rooms(scene):
    return DUNGEONS[scene][1]


def name(scene):
    return DUNGEONS[scene][2]


def room(S, rt, scene, i):
    read = oot.files(S)
    rom = S.oot if hasattr(S, "oot") else S["oot"]
    if _CACHE["rom"] is not rom:
        _CACHE.update(rom=rom, scenes={}, rooms={})
    if (scene, i) not in _CACHE["rooms"]:
        _CACHE["rooms"][(scene, i)] = _room(read, rom, rt, scene, i)
    return _CACHE["rooms"][(scene, i)]


def _span(rom, row):
    return struct.unpack_from(">II", rom, oot.DMADATA + 16 * row)


def _yaw(raw):
    return int(round((raw & 0xFFFF) * 360 / 65536)) % 360


def _scene(read, rom, scene):
    if scene not in _CACHE["scenes"]:
        row, n, _ = DUNGEONS[scene]
        data = read(row)
        head = gameroom._header(data, gameroom.SCENE_SEGMENT)
        need(gameroom._room_list(data, head) == [_span(rom, row + 1 + k) for k in range(n)],
             f"Ocarina of Time's {name(scene)} isn't where it should be in this ROM", code="rom-not-plain")
        spawns = gameroom._spawns(data, head, n)
        for k, s in enumerate(spawns):
            s["yaw"] = _yaw(struct.unpack_from(">H", data, head[gameroom.CMD_SPAWN_LIST][1] + 16 * k + 10)[0])
        doors = gameroom._doors(data, head)
        for k, d in enumerate(doors):
            d["yaw"] = _yaw(struct.unpack_from(">H", data, head[gameroom.CMD_TRANSI_ACTOR_LIST][1] + 16 * k + 12)[0])
        col = gameroom._collision(data, head)
        _CACHE["scenes"][scene] = {"collision": col, "spawns": spawns, "doors": doors,
                                   "zones": gameroom.zones(data, head, col),
                                   "arrivals": gameroom.arrive(data, head, spawns, n),
                                   "paths": gameroom.walks(data, head),
                                   "more": _more(col, [read(row + 1 + k) for k in range(n)]) if n > 1 else {}}
    return _CACHE["scenes"][scene]


def _kept(S, scene):
    read = oot.files(S)
    rom = S.oot if hasattr(S, "oot") else S["oot"]
    if _CACHE["rom"] is not rom:
        _CACHE.update(rom=rom, scenes={}, rooms={})
    return read, _scene(read, rom, scene)


def leads(S, scene):
    """{a loading zone's number: (the scene of NUMBERS' it leads to, which of its entrances)}: the exit list's number is
    a row of the entrance table (a scene, one of its entrances, how it fades)"""
    read, sc = _kept(S, scene)
    out = {}
    for n, value in sc["zones"].items():
        at = ENTRANCES - CODE_AT + 4 * value
        code = read(CODE)
        if at + 2 <= len(code) and code[at] in NUMBERS:
            out[n] = (NUMBERS[code[at]], code[at + 1])
    return out


def arrivals(S, scene):
    return _kept(S, scene)[1]["arrivals"]


def paths(S, scene):
    return _kept(S, scene)[1]["paths"]


def _more(col, files):
    """{room: [the floors no room draws near where they are, in the room that draws the nearest over or under them]}: a
    pool's bottom, the flat floor under a drawn one that swells"""
    covers = [gameroom._cover(data, gameroom._header(data, gameroom.ROOM_SEGMENT)) or {} for data in files]
    v, out = col["vertices"], {}
    for p in col["polys"]:
        if p[3] != 0 or p[5] or any(gameroom._covered(cover, v, p) for cover in covers):
            continue
        corners = [v[k] for k in p[:3]]
        mid = [sum(c[k] for c in corners) / 3 for k in range(3)]
        spots = [mid] + [[(mid[k] + 2 * c[k]) / 3 for k in range(3)] for c in corners]
        best = None
        for r, cover in enumerate(covers):
            for x, y, z in spots:
                span = cover.get((int(x // gameroom.COVER_CELL), int(z // gameroom.COVER_CELL)))
                if span is None:
                    continue
                far = min((max(lo - y, y - hi, 0) for lo, hi in span[2] or [span[:2]]))
                if far <= MORE_NEAR and (best is None or far < best[0]):
                    best = (far, r)
        if best:
            out.setdefault(best[1], []).append(p)
    return out


def _room(read, rom, rt, scene, i):
    row, n, title = DUNGEONS[scene]
    sc = _scene(read, rom, scene)
    data = read(row + 1 + i)
    head = gameroom._header(data, gameroom.ROOM_SEGMENT)
    shape = gameroom.shape(sc["collision"], data, head, i, n > 1, sc["more"].get(i, ()))
    spawns = [{k: s[k] for k in ("spawn", "pos", "yaw", "params")} for s in sc["spawns"] if i in s["rooms"]]
    doors = [got for got in (_door(rt, d) for d in sc["doors"] if i in d["rooms"]) if got]
    actors = []
    if gameroom.CMD_ACTOR_LIST in head and head[gameroom.CMD_ACTOR_LIST][1] is not None:
        count, off = head[gameroom.CMD_ACTOR_LIST]
        for k in range(count):
            if off + 16 * (k + 1) > len(data):
                break
            id, x, y, z, _rx, ry, rz, params = struct.unpack_from(">H3h4H", data, off + 16 * k)
            id &= 0x1FFF
            got = _actor(rt, id, params, rz)
            if not got:
                got = _thing(id, params, _yaw(ry))
                got = got and dict(got, extra=True)
            if got:
                if "walks" in got:
                    far, yaw = got.pop("walks"), math.radians(_yaw(ry))
                    got["beat"] = [[x + far * math.sin(yaw), y, z + far * math.cos(yaw)]] if far else []
                actors.append(dict({"id": None, "pos": [x, y, z], "rot": [0, 0, 0], "yaw": _yaw(ry)}, **got))
    return dict({"scene": scene, "room": i, "name": title, "rooms": n, "id": None}, **shape, spawns=spawns,
                actors=actors, doors=doors, way_on=_way_on(shape, spawns))


def _way_on(shape, spawns):
    """The middle of the room's loading zone that no spawn is beside (the one the dungeon is come in by is): the way to
    its boss"""
    v, t = shape["vertices"], shape["triangles"]
    best = None
    for k in shape["exits"]:
        mid = [sum(v[3 * t[3 * k + c] + axis] for c in range(3)) / 3 for axis in range(3)]
        far = min((max(abs(mid[a] - s["pos"][a]) for a in range(3)) for s in spawns if s["spawn"] == 0), default=9999)
        if far > 500 and (best is None or far > best[0]):
            best = (far, mid)
    return best and [int(c) for c in best[1]]


def _flag(n):
    return NO_FLAG_MM if n & 0x3F == NO_FLAG else n & 0x3F


def _door(rt, d):
    p, id = d["params"], d["id"]
    actor, kind = "ACTOR_EN_DOOR", 0
    if id == HOLL:
        actor, kind = "ACTOR_EN_HOLL", 1 if (p >> 6) & 7 in HOLL_DOWN else 0
    elif id == SHUTTER:
        actor, kind = "ACTOR_DOOR_SHUTTER", SHUTTERS.get((p >> 6) & 0xF, 0)
    elif id == DOOR and (p >> 7) & 7 == DOOR_LOCKED:
        actor, kind = "ACTOR_DOOR_SHUTTER", SHUTTERS[0xB]
    return dict(d, actor=actor, id=rt.actor(actor), params=kind << 7 | _flag(p))


def _thing(id, p, yaw):
    """The same for what a room can do without ("extra": temple_props.py's), or None. "slides": what a blade or a boulder
    goes along that the game keeps no path for: [(the way it goes, how far, how far back from its place)], any one of
    them"""
    if id in LIKE:
        actor, params = LIKE[id]
        return {"actor": actor, "params": p if params is None else params}
    if id == FLAME:
        return {"actor": "ACTOR_EN_LIGHT", "params": p & 0xF}
    if id == POE_TORCH:
        return {"actor": "ACTOR_EN_LIGHT", "params": POE_FLAMES[(p >> 8) & 3]}
    if id == HOOKSHOT:
        return {"actor": "ACTOR_OBJ_HSBLOCK", "params": p & 3 | _flag(p >> 8) << 8}
    if id == RING:
        return {"actor": "ACTOR_OBJ_FIRESHIELD", "params": (2 if p >> 12 in BIG_RINGS else 1) << 14 | _flag(p)}
    if id == BOULDER:
        return {"actor": "ACTOR_EN_GOROIWA", "params": p & 0x3FF, "rot": [2, 0, 0]}
    if id == MIRROR_BOULDER:
        return {"actor": "ACTOR_EN_GOROIWA", "params": 0x3FF, "rot": [2, 0, 0], "slides": [(90, 176, 176)]}
    if id == ICE:
        return {"actor": "ACTOR_OBJ_ICE_POLY", "params": ICE_SIZES.get((p >> 8) & 7, 100) |
                (0xFF if p & 0x40 or p & 0x3F == NO_FLAG else p & 0x3F) << 8}
    if id == WEB:
        return {"actor": "ACTOR_BG_SPDWEB", "params": min(p >> 12, 1) | _flag(p) << 8}
    if id == ROCK:
        return {"actor": "ACTOR_OBJ_BOMBIWA", "params": _flag(p)}
    if id == LOG:  # (its other kind's a ladder that falls)
        return None if p >> 8 else {"actor": "ACTOR_OBJ_SPINYROLL", "params": 1 << 14 | NO_FLAG_MM}
    if id == FIRE_ROCK:  # (what falls from the ceiling, and what has fallen)
        return {5: {"actor": "ACTOR_EN_WATER_EFFECT", "params": 1}, 6: {"actor": "ACTOR_EN_ISHI", "params": 0}}.get(p)
    if id == BLADES:
        far, pace = (p >> 12) * BLADE_FAR, (p >> 8) & 0xF
        if p & 0x10:    # (straight on, from wall to wall)
            ways = [(yaw, BLADE_ON, BLADE_ON)]
        elif p & 0x20:  # (round a middle: across it, here)
            ways, pace = [(90, pace * BLADE_FAR, pace * BLADE_FAR), (0, pace * BLADE_FAR, pace * BLADE_FAR)], 4
        else:           # (out at Link, the ways it may)
            ways = [((yaw + turn) % 360, far, 0) for bit, turn in ((1, 0), (2, 180), (4, 90), (8, 270)) if p & bit]
        return {"actor": "ACTOR_OBJ_TOGE", "params": min(pace, 7) << 8 | 0xFF, "rot": [0, 0, 0 if p & 0x30 else 20],
                "slides": ways} if ways else None
    return None


def _actor(rt, id, p, rz):
    """{"actor", "params", ...} of Majora's Mask's that's like one of Ocarina's, or None"""
    if id == BOX:
        item = (p >> 5) & 0x7F
        gi = MAP_MM if item == MAP else COMPASS_MM if item == COMPASS else rt.value(ITEMS.get(item, OTHER_ITEM))
        return {"actor": "ACTOR_EN_BOX", "params": (p & 0xF000) | gi << 5 | p & 0x1F, "rot": [0, 0, _flag(rz)]}
    if id == SWITCH:
        return {"actor": "ACTOR_OBJ_SWITCH", "params": _flag(p >> 8) << 8 | {1: 0, 3: 3, 4: 3}.get(p & 7, p & 7)}
    if id == RUPEES:  # (silver rupees, and what counts them: a switch in their room)
        if p >> 12 == 0:
            return {"actor": "ACTOR_OBJ_SWITCH", "params": _flag(p) << 8}
        return {"actor": "ACTOR_EN_ITEM00", "params": rt.value("ITEM00_RUPEE_BLUE")} if p >> 12 == 1 else None
    if id == TORCH:
        return {"actor": "ACTOR_OBJ_SYOKUDAI", "params": (p & 0xF000) | (0x800 if p & 0x400 else 0) | _flag(p)}
    if id == TIMER:
        return {"actor": "ACTOR_OBJ_ROOMTIMER", "params": _flag(p >> 10) << 9}
    if id == LIGHT:
        return {"actor": "ACTOR_OBJ_LIGHTSWITCH", "params": _flag(p >> 8) << 8}
    if id == BLOCK:
        return {"actor": "ACTOR_OBJ_OSHIHIKI", "params": 0}
    if id in POTS:
        return {"actor": POTS[id], "params": 0}
    if id == ITEM00:
        return {"actor": "ACTOR_EN_ITEM00", "params": p & 0xFF}
    got = CREATURES.get(id)
    if got is None:
        return None
    if isinstance(got, str):
        return {"actor": None, "params": p, "small_boss": got}
    if id == WALLTULA and not p & GOLD:
        return {"actor": None, "params": p, "stand": ("oot_skullwalltula", "normal")}
    if id == GUARD:  # (to and fro ahead of where it is, its params' high byte in tenths of the frames it goes)
        return {"actor": None, "params": p, "stand": got, "walks": 0 if p & 0xFF else (p >> 8) * 10 * GUARD_SPEED}
    if len(got) == 2:
        return {"actor": None, "params": p, "stand": got}
    enemy, mask, by = got
    enemy = OTHERS.get((id, p & 0xFF), enemy)
    variant = by.get(p & mask, next(iter(oot_actors.ENEMIES[enemy][1])))
    out = {"actor": None, "params": p, "stand": (enemy, variant)}
    if (enemy, variant) in oot_actors.PATHS:
        out["flies"] = p >> oot_actors.PATHS[enemy, variant][0]  # (the number of the scene's path it goes along)
    return out
