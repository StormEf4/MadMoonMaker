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

from . import gameroom, oot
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
    0x06: "GI_HOOKSHOT", 0x07: "GI_DEKU_STICKS_1", 0x08: "GI_HOOKSHOT", 0x09: "GI_HOOKSHOT", 0x0A: "GI_LENS_OF_TRUTH",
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

# Its creatures: Majora's Mask's own where it has them too (puzzles.ENEMIES and a variant), one of fighters.py's creatures
# where it hasn't (and None), or one of its bosses for the ones fought alone; by a params' value where it matters
CREATURES = {
    0x02: ("stalfos", None), 0x0E: ("octorok", "normal"), 0x11: ("wallmaster", "waits"),
    0x12: ("dodongo", "small"), 0x13: ("keese", "normal"), 0x1B: ("tektite", "blue"), 0x1D: ("peahat", "normal"),
    0x25: ("lizalfos", None), 0x2B: ("gohma_larva", None), 0x2F: ("baby_dodongo", None), 0x34: ("biri", None),
    0x35: ("biri", None), 0x37: ("skulltula", "normal"), 0x38: ("torch_slug", None), 0x3A: ("stinger", None),
    0x54: ("armos", "normal"), 0x55: ("deku_baba", "normal"), 0x60: ("mad_scrub", "hides"), 0x63: ("bari", None),
    0x69: ("bubble", "normal"), 0x8A: ("beamos", "near"), 0x8E: ("floormaster", "normal"),
    0x90: ("redead", "standing"), 0x91: ("poe_sister", "red"), 0x93: ("poe_sister", "red"),
    0xC5: ("shellblade", "normal"), 0xC7: ("mini_baba", "mini"), 0xDD: ("like_like", "normal"),
    0xDF: ("deku_baba", "big"), 0x113: ("iron_knuckle", "silver"), 0x121: ("freezard", "still"),
    0x192: ("mad_scrub", "hides"), 0x1AF: ("wolfos", "normal"), 0x1B0: ("stalchild", "normal"),
    0x1C0: ("guay", "normal"),
    0x0D: ("poe", None), 0x1C: ("leever", None), 0x4B: ("club_moblin", None), 0x115: ("skull_kid", None),
    0x18C: ("stinger", None), 0x197: ("gerudo_thief", None), 0xF6: ("anubis", None), 0x186: ("gerudo_guard", None),
    0x95: ("oot_gold_skulltula", None),
    0x33: "dark_link", 0x99: "flare_dancer", 0xC6: "big_octo", 0xA4: "dead_hand",
}
KEESE = {0: "fire", 1: "fire", 2: "normal", 3: "perched", 4: "ice"}
SISTERS = ("green", "red", "blue", "purple")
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
    enemy, variant = got
    if id == 0x13:
        variant = KEESE.get(p & 0x7FFF, "normal")
    elif id == 0x1B:
        variant = "red" if p == 0xFFFF else "blue"
    elif id == 0x55:
        variant = "big" if p == 1 else "normal"
    elif id in (0x91, 0x93):
        variant = SISTERS[(p >> 8) & 3]
    elif id == 0x25 and p & 0xFF == 0xFE:
        enemy = "oot_dinolfos"
    elif id == 0x90 and p & 0xFF in (0xFD, 0xFE):
        enemy, variant = "gibdo", None
    elif id == 0x1AF:
        variant = "white" if p & 0xFF else "normal"
    elif id == GUARD:  # (to and fro ahead of where it is, its params' high byte in tenths of the frames it goes)
        return {"actor": None, "params": p, "stand": got, "walks": 0 if p & 0xFF else (p >> 8) * 10 * GUARD_SPEED}
    return {"actor": None, "params": p, "stand": (enemy, variant)}
