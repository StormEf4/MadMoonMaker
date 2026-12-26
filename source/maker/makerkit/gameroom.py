"""
The game's own rooms, read from the maker's own ROM (maker/README.md, "The game's rooms"): what the editor's place
picker shows, so that a maker puts a place (a door into the project, a thing) on a floor of a room of the game's with
a click, never a number typed. Bytes in, JSON out, the same in CPython and in the editor's worker (Pyodide):

  scenes(S)              {"scenes": [{"scene": "SCENE_CLOCKTOWER", "id": 111, "name": "South Clock Town", "rooms": 1},
                         ...]}: every scene of the game's a place can go in, by name
  room(S, scene, room)   one of its rooms, as the picker draws it from above: its collision ("vertices" [x, y, z, ...],
                         "triangles" [a, b, c, ...] and each one's kind, "kinds", an index into KINDS: floor, wall or
                         ceiling by its normal as the game sorts them; "exits" and "voids", the triangles that are a
                         loading zone or a floor that voids Link out; "exit_ids", which of the scene's zones each of
                         the "exits" is), its "bounds", its "water" boxes, the scene's "spawns" in it, its "actors" and
                         the "doors" into it, each by its manifest's name, with its place and yaw (degrees, as a
                         place's: 0 faces +z, 90 faces +x; None where the actor's entry keeps the number as its own),
                         and an actor's "rot" (each axis's 9 bits, as its entry has them)
  leads(S, scene)        {a loading zone's number (its "exit_ids"): (the scene of the game's it leads to, which of its
                         entrances)}, for temple.py; and arrivals(S, scene), [(room, pos, yaw)] of a scene's entrances

S is the editor's worker's state: S.manifest the runtime's (a Runtime, or its manifest's dict), S.plain the maker's
own ROM (Majora's Mask US 1.0, as .z64 bytes) or None. Where each scene's files are is the manifest's ("game_scenes":
each scene's file and its rooms' as rows of the plain ROM's file table, from the decomp's own list of the ROM's files,
checked against your ROM as the runtime is built: maker/runtime/manifest.py, which calls check_rows). The rest is read
from the ROM as the game reads it: its file table (rom.dma_rows), Yaz0 (yaz0.decompress), the scene file's header (its
room list, collision, spawns and entrance list, and its doors between rooms: z64scene.h's SceneCmd) and each room
file's (its actors, and its shape's display lists). The scene's collision is one for all its rooms: in a scene of
several rooms, a room's triangles are those whose middle is over the room's own drawn triangles (their cells of
COVER_CELL): a wall's or a ceiling's within their heights there (give or take COVER_MARGIN), a floor's near one of its
drawn floors' there (FLOOR_MARGIN: a room's walls rise past the floor of a room over it, its floors don't). Only numbers and the manifest's names come out, never the
ROM's bytes; and a fixture written from it is the ROM's, kept out of the repository.

The answers are kept per ROM (per (scene, room), and each scene's file read once), so a room asked again is at once.

    python3 -m makerkit.gameroom ROM --scene SCENE_CLOCKTOWER --room 0 [--runtime maker/out/runtime.json]
                                     [--out FIXTURE.json]
"""

import struct
import time

from . import rom as romkit
from . import yaz0
from .base import MakerError, need
from .rooms import scenekit  # (the kit's, where rooms.py finds it)
from .runtime import Runtime

APP_CALLS = ("scenes", "room")

# The header commands read here (z64scene.h, SceneCommandTypeID), each 8 bytes: its code, a byte, and a word
CMD_SPAWN_LIST, CMD_ACTOR_LIST, CMD_COL_HEADER, CMD_ROOM_LIST, CMD_ENTRANCE_LIST = 0x00, 0x01, 0x03, 0x04, 0x06
CMD_ROOM_SHAPE, CMD_TRANSI_ACTOR_LIST, CMD_EXIT_LIST, CMD_END = 0x0A, 0x0E, 0x13, 0x14
CMD_PATH_LIST, CMD_LIGHTS = 0x0D, 0x0F
COMMANDS_MAX = 64
SCENE_SEGMENT, ROOM_SEGMENT = 2, 3
ROM_Z64 = b"\x80\x37\x12\x40"

# The kinds of a collision triangle, by its normal's y as BgCheck sorts them (z_bgcheck.c: a floor over
# COLPOLY_SNORMAL(0.5f), a ceiling under COLPOLY_SNORMAL(-0.8f), a wall between)
KINDS = ("floor", "wall", "ceiling")
FLOOR_NY = 16383
CEILING_NY = -26213
VOID_FLOORS = (5, 12, 13)  # The floor properties that void Link out (scenekit's VOID_FLOORS)
WATERBOX_ROOM_ALL = 0x3F  # A water box in every room (z64bgcheck.h)
ACTOR_ROT_KEPT_Y = 0x8000  # An actor entry's id flag: its y rotation kept as it is, not degrees (Actor_SpawnEntry)

# A scene of several rooms: a room's collision is the scene's triangles over its own drawn ones
COVER_CELL = 100
COVER_MARGIN = 60  # A wall's or a ceiling's middle within the room's drawn heights in its cell, give or take this
FLOOR_MARGIN = 40  # A floor's within one of the room's drawn floors' (a triangle facing up) in its cell
DL_STEPS_MAX = 200000  # A display list walked no further (a loop in a damaged file)

_CACHE = {"rom": None, "manifest": None, "plain": None, "rows": None, "scenes": {}, "rooms": {}}


# ---------------------------------------------------------------------------------------------------------------------
# The app's calls


def scenes(S):
    """{"scenes": [{"scene", "id", "name", "rooms"}]}: every scene of the game's a place can go in (the game's own, not
    the runtime's or the maker's: a place is a change to the game's rooms), by name. Needs no ROM"""
    rt = _runtime(S)
    out = []
    for scene, info in rt.game_scenes.items():
        if not info["rooms"] or scene not in rt.scenes:
            continue
        out.append({"scene": scene, "id": rt.scenes[scene], "name": scene_name(scene, info),
                    "rooms": len(info["rooms"])})
    out.sort(key=lambda s: (s["name"].lower(), s["scene"]))
    return {"scenes": out}


def room(S, scene, room):
    """One room of a scene of the game's, as the place picker shows it (this module's notes): read from S.plain"""
    t0 = time.perf_counter()
    rt = _runtime(S)
    need(isinstance(scene, str) and scene in rt.game_scenes, f"{scene!r} isn't a scene of the game's",
         code="game-scene-unknown")
    info = rt.game_scenes[scene]
    room = int(room)
    need(0 <= room < len(info["rooms"]), f"{scene_name(scene, info)} has rooms 0 to {len(info['rooms']) - 1}",
         code="game-room-unknown")
    plain, rows = _rom(S, rt)
    key = (scene, room)
    if key not in _CACHE["rooms"]:
        sc = _scene(plain, rows, scene, info)
        _CACHE["rooms"][key] = _room(plain, rows, rt, scene, info, sc, room)
    out = dict(_CACHE["rooms"][key])
    out["ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return out


def leads(S, scene):
    """Where a scene's loading zones lead: {its number: (the scene of the game's, which of its entrances)}. The number
    in its list is an entrance: the entrance scene's 7 bits, then which of its 32, then its cutscene's layer (z64save.h's
    ENTRANCE)"""
    rt = _runtime(S)
    plain, rows = _rom(S, rt)
    names = {n: name for name, n in rt.entrance_scenes.items()}
    of = {name: s for s, info in rt.game_scenes.items() for name in info["entrances"]}
    out = {}
    for n, value in _scene(plain, rows, scene, rt.game_scenes[scene])["zones"].items():
        to = of.get(names.get(value >> 9))
        if to is not None:
            out[n] = (to, (value >> 4) & 0x1F)
    return out


def paths(S, scene):
    """[[(x, y, z), ...]]: a scene's paths, by their numbers (what its actors that walk one name)"""
    rt = _runtime(S)
    plain, rows = _rom(S, rt)
    return _scene(plain, rows, scene, rt.game_scenes[scene])["paths"]


def arrivals(S, scene):
    """[(room, [x, y, z], yaw)]: where Link comes in by each of a scene's entrances"""
    rt = _runtime(S)
    plain, rows = _rom(S, rt)
    return _scene(plain, rows, scene, rt.game_scenes[scene])["arrivals"]


def scene_name(scene, info=None):
    """A scene's name for a maker: its first entrance scene's ("SOUTH_CLOCK_TOWN": "South Clock Town", each word
    WORDS' where it has one), or NAMES'"""
    if scene in NAMES:
        return NAMES[scene]
    entrances = (info or {}).get("entrances") or []
    words = (entrances[0] if entrances else scene[len("SCENE_"):]).lower().split("_")
    return " ".join(WORDS.get(w) or (w if (i and w in SMALL_WORDS) else w.capitalize()) for i, w in enumerate(words))


SMALL_WORDS = ("the", "of", "and", "to", "in", "on", "a", "du")
# The words of the entrance scenes' names that a maker reads otherwise (an apostrophe, a typo)
WORDS = {"kings": "King's", "fishermans": "Fisherman's", "gohts": "Goht's", "graveryard": "Graveyard",
         "gyorgs": "Gyorg's", "darlings": "Darling's", "ikanas": "Ikana's", "hags": "Hag's", "majoras": "Majora's",
         "mayors": "Mayor's", "odolwas": "Odolwa's", "pirates": "Pirates'", "sakons": "Sakon's",
         "swordmans": "Swordsman's", "twinmolds": "Twinmold's", "dampes": "Dampe's"}
# The scenes whose entrance scene's name isn't the one to show
NAMES = {"SCENE_SPOT00": "Cutscene Map"}


def floor_at(answer, x, z):
    """The highest floor of a room() answer at (x, z): {"y", "triangle"} or None (the picker's pick, in Python: the
    tests'). A point on a triangle's edge is on it"""
    v, t = answer["vertices"], answer["triangles"]
    best = None
    for i, kind in enumerate(answer["kinds"]):
        if kind != 0:
            continue
        a, b, c = (3 * t[3 * i + k] for k in range(3))
        ax, ay, az, bx, by, bz, cx, cy, cz = v[a], v[a + 1], v[a + 2], v[b], v[b + 1], v[b + 2], v[c], v[c + 1], \
            v[c + 2]
        d = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
        if d == 0:
            continue
        u = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / d
        w = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / d
        if min(u, w, 1 - u - w) < -1e-9:
            continue
        y = u * ay + w * by + (1 - u - w) * cy
        if best is None or y > best["y"]:
            best = {"y": y, "triangle": i}
    return best


def check_rows(plain, game_scenes, files):
    """The manifest's rows against a plain ROM (maker/runtime/manifest.py, as the runtime is built): its file table has
    `files` rows, and each scene's file names exactly its rooms' rows in its room list. [error, ...]"""
    errors = []
    plain = _z64(plain)
    rows = romkit.dma_rows(plain)
    if len(rows) != files:
        return [f"the ROM's file table has {len(rows)} files, the list {files}"]
    for scene, info in game_scenes.items():
        try:
            data = _file(plain, rows[info["file"]])
            listed = _room_list(data, _header(data, SCENE_SEGMENT))
        except MakerError as e:
            errors.append(f"{scene}: {e}")
            continue
        mine = [rows[r][1:3] for r in info["rooms"]]
        if listed != mine:
            errors.append(f"{scene}: its room list has {len(listed)} rooms, the list {len(mine)}"
                          if len(listed) != len(mine) else f"{scene}: its rooms aren't the list's files")
    return errors


# ---------------------------------------------------------------------------------------------------------------------
# The ROM, its files and their headers


def _runtime(S):
    rt = S.manifest if hasattr(S, "manifest") else S["manifest"]
    if not isinstance(rt, Runtime):
        rt = Runtime(rt)
    need(rt.game_scenes, "this runtime's manifest has no game_scenes (an older runtime: build it again)",
         code="runtime-old")
    return rt


def _z64(data):
    data = data if isinstance(data, (bytes, bytearray)) else bytes(data)
    return data if data[:4] == ROM_Z64 else romkit.to_z64(data)


def _rom(S, rt):
    """(the plain ROM in .z64 order, its file table's rows), kept while S.plain and the manifest are the same"""
    plain = S.plain if hasattr(S, "plain") else S.get("plain")
    need(plain is not None, "the game's rooms are read from your ROM: choose it first", code="rom-none")
    if _CACHE["rom"] is not plain or _CACHE["manifest"] is not rt.game_scenes:
        z64 = _z64(plain)
        rows = romkit.dma_rows(z64)
        need(rt.game_files is None or len(rows) == rt.game_files,
             f"this ROM's file table has {len(rows)} files, the plain game's {rt.game_files}: give the editor your own "
             "ROM of Majora's Mask (US 1.0), not the runtime's or a project's", code="rom-not-plain")
        _CACHE.update(rom=plain, manifest=rt.game_scenes, plain=z64, rows=rows, scenes={}, rooms={})
    return _CACHE["plain"], _CACHE["rows"]


def _file(plain, row, upto=None):
    """A file of the ROM by its row of the file table, Yaz0 read where it's compressed (`upto`: its start only)"""
    _, vs, ve, rs, re_ = row
    need(rs != 0xFFFFFFFF and ve > vs, f"the ROM's file at 0x{vs:X} isn't in it", code="rom-file")
    if re_ == 0:
        return bytes(plain[rs:rs + min(ve - vs, upto if upto is not None else ve - vs)])
    return yaz0.decompress(plain[rs:re_], upto)


def _header(data, segment, at=0):
    """{code: (its byte, the offset in the file its word names or the word itself)} of a header's commands, the first
    of each code, to its end"""
    out = {}
    for i in range(COMMANDS_MAX):
        o = at + 8 * i
        if o + 8 > len(data):
            break
        code, data1 = data[o], data[o + 1]
        if code == CMD_END:
            return out
        word = struct.unpack_from(">I", data, o + 4)[0]
        out.setdefault(code, (data1, (word & 0xFFFFFF) if (word >> 24) == segment else None))
    return out


def _room_list(data, header):
    """[(vromStart, vromEnd)] of a scene's rooms, from its room list"""
    if CMD_ROOM_LIST not in header:
        return []
    n, off = header[CMD_ROOM_LIST]
    need(off is not None and off + 8 * n <= len(data), "its room list isn't in its file", code="rom-file")
    return [struct.unpack_from(">II", data, off + 8 * i) for i in range(n)]


def _yaw(raw, raw_id):
    """An actor entry's yaw in degrees, as Actor_SpawnEntry reads it (its 9 bits), or None where its id says the bits
    are kept as they are (the actor's own number, not a rotation)"""
    return None if raw_id & ACTOR_ROT_KEPT_Y else ((raw >> 7) & 0x1FF) % 360


# ---------------------------------------------------------------------------------------------------------------------
# A scene: its collision, spawns and doors


def _scene(plain, rows, scene, info):
    if scene in _CACHE["scenes"]:
        return _CACHE["scenes"][scene]
    data = _file(plain, rows[info["file"]])
    head = _header(data, SCENE_SEGMENT)
    listed = _room_list(data, head)
    need(listed == [rows[r][1:3] for r in info["rooms"]], f"{scene}'s room list isn't the runtime's manifest's: "
         "this ROM isn't the plain game's, or the runtime's build doesn't know it", code="rom-not-plain")
    sc = {"collision": _collision(data, head), "spawns": _spawns(data, head, len(listed)), "doors": _doors(data, head)}
    sc["zones"] = zones(data, head, sc["collision"])
    sc["arrivals"], sc["paths"] = arrive(data, head, sc["spawns"], len(listed)), walks(data, head)
    _CACHE["scenes"][scene] = sc
    return sc


def zones(data, head, col):
    """{a loading zone's number: its entry of the scene's exit list} of those its collision has"""
    if CMD_EXIT_LIST not in head or head[CMD_EXIT_LIST][1] is None:
        return {}
    off = head[CMD_EXIT_LIST][1]
    return {n: struct.unpack_from(">H", data, off + 2 * (n - 1))[0] for n in sorted({p[4] for p in col["polys"]} - {0})
            if off + 2 * n <= len(data)}


def walks(data, head):
    """The points of a scene's paths, by its path list"""
    if CMD_PATH_LIST not in head or head[CMD_PATH_LIST][1] is None:
        return []
    return [p["points"] for p in scenekit.path_list(data, head[CMD_PATH_LIST][1])]


def arrive(data, head, spawns, rooms):
    """[(room, pos, yaw)] of a scene's entrances, by its entrance list and its spawns (_spawns')"""
    return [(r, spawns[spawn]["pos"], spawns[spawn]["yaw"] or 0) for spawn, r in _entrances(data, head)
            if spawn < len(spawns) and r < rooms]


def _collision(data, head):
    """The scene's collision (CollisionHeader, z64bgcheck.h): {"vertices": [(x, y, z)], "polys": [(a, b, c, kind,
    the number of the loading zone it is or 0, void)], "water": [...]}"""
    need(CMD_COL_HEADER in head and head[CMD_COL_HEADER][1] is not None, "the scene has no collision",
         code="rom-file")
    off = head[CMD_COL_HEADER][1]
    nv, = struct.unpack_from(">H", data, off + 0x0C)
    vo, = struct.unpack_from(">I", data, off + 0x10)
    npoly, = struct.unpack_from(">H", data, off + 0x14)
    po, so = struct.unpack_from(">II", data, off + 0x18)
    nw, = struct.unpack_from(">H", data, off + 0x24)
    wo, = struct.unpack_from(">I", data, off + 0x28)
    vo, po, so, wo = (a & 0xFFFFFF for a in (vo, po, so, wo))
    need(vo + 6 * nv <= len(data) and po + 16 * npoly <= len(data), "the scene's collision isn't in its file",
         code="rom-file")
    vertices = list(struct.iter_unpack(">3h", data[vo:vo + 6 * nv]))
    surfaces = {}
    polys = []
    for stype, va, vb, vc, _nx, ny, _nz, _d in struct.iter_unpack(">4H4h", data[po:po + 16 * npoly]):
        kind = 0 if ny > FLOOR_NY else (2 if ny < CEILING_NY else 1)
        if stype not in surfaces:
            s0 = struct.unpack_from(">I", data, so + 8 * stype)[0] if so + 8 * stype + 4 <= len(data) else 0
            surfaces[stype] = ((s0 >> 8) & 0x1F, (s0 >> 26) & 0xF)
        exit_, prop = surfaces[stype]
        a, b, c = va & 0x1FFF, vb & 0x1FFF, vc & 0x1FFF
        if max(a, b, c) < nv:
            polys.append((a, b, c, kind, exit_, kind == 0 and prop in VOID_FLOORS))
    water = []
    for i in range(nw if wo + 16 * nw <= len(data) else 0):
        x, y, z, xlen, zlen, props = struct.unpack_from(">5h2xI", data, wo + 16 * i)  # (WaterBox, z64bgcheck.h)
        if (props >> 19) & 1:
            continue  # (disabled)
        water.append({"x": x, "y": y, "z": z, "xlen": xlen, "zlen": zlen, "room": (props >> 13) & 0x3F})
    return {"vertices": vertices, "polys": polys, "water": water}


def _spawns(data, head, rooms):
    """Link's spawns (the spawn list, ActorEntry each) with the rooms the entrance list puts each in"""
    if CMD_SPAWN_LIST not in head or head[CMD_SPAWN_LIST][1] is None:
        return []
    n, off = head[CMD_SPAWN_LIST]
    out = []
    for i in range(n):
        if off + 16 * (i + 1) > len(data):
            break
        raw_id, x, y, z, _rx, ry, _rz, params = struct.unpack_from(">H6hH", data, off + 16 * i)
        out.append({"spawn": i, "pos": [x, y, z], "yaw": _yaw(ry, raw_id), "params": params, "rooms": set()})
    for spawn, r in _entrances(data, head):
        if spawn < len(out) and r < rooms:
            out[spawn]["rooms"].add(r)
    return out


def _entrances(data, head):
    """[(spawn, room)] of the scene's entrance list. It has no length: it's read to the next thing the header names"""
    if CMD_ENTRANCE_LIST not in head or head[CMD_ENTRANCE_LIST][1] is None:
        return []
    start = head[CMD_ENTRANCE_LIST][1]
    ends = [o for _, o in head.values() if o is not None and o > start]
    end = min(ends + [start + 2 * 256, len(data)])
    return [(data[o], data[o + 1]) for o in range(start, end - 1, 2)]


def _doors(data, head):
    """The doors between rooms (the transition actor list: TransitionActorEntry each), with the rooms on their sides"""
    if CMD_TRANSI_ACTOR_LIST not in head or head[CMD_TRANSI_ACTOR_LIST][1] is None:
        return []
    n, off = head[CMD_TRANSI_ACTOR_LIST]
    out = []
    for i in range(n):
        if off + 16 * (i + 1) > len(data):
            break
        front, _, back, _, raw_id, x, y, z, ry, params = struct.unpack_from(">bBbBh3hhH", data, off + 16 * i)
        out.append({"door": i, "id": abs(raw_id) & 0x1FFF, "pos": [x, y, z], "yaw": ((ry >> 7) & 0x1FF) % 360,
                    "params": params, "rooms": [front, back]})
    return out


# ---------------------------------------------------------------------------------------------------------------------
# A room: its actors, and where it is in a scene of several


def _room(plain, rows, rt, scene, info, sc, room):
    several = len(info["rooms"]) > 1
    row = rows[info["rooms"][room]]
    # One room: only its header and actor list are read (the start of its file); several: the whole, for its shape
    data = _file(plain, row, None if several else 0x400)
    head = _header(data, ROOM_SEGMENT)
    actors = []
    if CMD_ACTOR_LIST in head and head[CMD_ACTOR_LIST][1] is not None:
        n, off = head[CMD_ACTOR_LIST]
        if off + 16 * n > len(data) and not several:
            data = _file(plain, row, off + 16 * n)
        names = _actor_names(rt)
        for i in range(n):
            if off + 16 * (i + 1) > len(data):
                break
            raw_id, x, y, z, rx, ry, rz, params = struct.unpack_from(">H6hH", data, off + 16 * i)
            aid = raw_id & 0x1FFF
            actors.append({"actor": names.get(aid, f"0x{aid:03X}"), "id": aid, "pos": [x, y, z],
                           "rot": [(r >> 7) & 0x1FF for r in (rx, ry, rz)], "yaw": _yaw(ry, raw_id),
                           "params": params})
    names = _actor_names(rt)
    spawns = [{"spawn": s["spawn"], "pos": s["pos"], "yaw": s["yaw"], "params": s["params"]}
              for s in sc["spawns"] if room in s["rooms"] or (not s["rooms"] and not several)]
    doors = [dict(d, actor=names.get(d["id"], f"0x{d['id']:03X}")) for d in sc["doors"] if room in d["rooms"]]
    return {"scene": scene, "room": room, "name": scene_name(scene, info), "rooms": len(info["rooms"]),
            "id": rt.scenes.get(scene), **shape(sc["collision"], data, head, room, several), "spawns": spawns,
            "actors": actors, "doors": doors}


def shape(col, data, head, room, several, more=()):
    """A room's own of its scene's collision (_collision's), by its file and its header: the room() answer's
    "whole_scene" to "water" (ootroom.py's too: the two games keep their rooms alike). `more`: polys of the collision
    that are its too"""
    keep = None
    if several:
        cover = _cover(data, head)
        if cover:
            keep = [p for p in col["polys"] if _covered(cover, col["vertices"], p)] + list(more)
    whole = keep is None
    polys = col["polys"] if whole else keep
    # The triangles' vertices, each once, in the order they're first named
    index, vertices, triangles, kinds, exits, exit_ids, voids = {}, [], [], [], [], [], []
    for t, (a, b, c, kind, exit_, void) in enumerate(polys):
        for v in (a, b, c):
            if v not in index:
                index[v] = len(index)
                vertices.extend(col["vertices"][v])
            triangles.append(index[v])
        kinds.append(kind)
        if exit_:
            exits.append(t)
            exit_ids.append(exit_)
        if void:
            voids.append(t)
    if vertices:
        lo = [min(vertices[k::3]) for k in range(3)]
        hi = [max(vertices[k::3]) for k in range(3)]
    else:
        lo = hi = [0, 0, 0]
    water = [{k: w[k] for k in ("x", "y", "z", "xlen", "zlen")} for w in col["water"]
             if w["room"] in (room, WATERBOX_ROOM_ALL)]
    return {"whole_scene": whole, "bounds": {"min": lo, "max": hi}, "kind_names": list(KINDS),
            "vertices": vertices, "triangles": triangles, "kinds": kinds, "exits": exits, "exit_ids": exit_ids,
            "voids": voids, "water": water}


def _actor_names(rt):
    names = getattr(rt, "_actor_names", None)
    if names is None:
        names = {i: name for name, i in rt.actors.items()}
        rt._actor_names = names
    return names


def _cover(data, head):
    """{(cell x, cell z): [lowest y, highest y, [(lowest, highest) of each drawn floor]]} of the room's drawn
    triangles (its shape's display lists, F3DEX2), each triangle's box over the cells of COVER_CELL it crosses, a floor
    a triangle that faces up (wound counter-clockwise seen from above, as the game's are); None where its shape can't
    be read"""
    if CMD_ROOM_SHAPE not in head or head[CMD_ROOM_SHAPE][1] is None:
        return None
    off = head[CMD_ROOM_SHAPE][1]
    if off + 12 > len(data):
        return None
    kind, n = data[off], data[off + 1]
    entries = struct.unpack_from(">I", data, off + 4)[0]
    lists = []
    if kind == 0:  # ROOM_SHAPE_TYPE_NORMAL: {opa, xlu} each
        lists = [a for i in range(n) for a in _words(data, entries, 8 * i, 2)]
    elif kind == 1:  # ROOM_SHAPE_TYPE_IMAGE: its one {opa, xlu}
        lists = _words(data, entries, 0, 2)
    elif kind == 2:  # ROOM_SHAPE_TYPE_CULLABLE: {center, radius, opa, xlu} each
        lists = [a for i in range(n) for a in _words(data, entries, 16 * i + 8, 2)]
    cover = {}
    for dl in lists:
        if (dl >> 24) == ROOM_SEGMENT:
            _walk(data, dl & 0xFFFFFF, cover)
    return cover or None


def _words(data, addr, at, count):
    if (addr >> 24) != ROOM_SEGMENT:
        return []
    o = (addr & 0xFFFFFF) + at
    if o + 4 * count > len(data):
        return []
    return list(struct.unpack_from(f">{count}I", data, o))


def _walk(data, pc, cover):
    """A display list's triangles into `cover`: G_VTX loads the vertex buffer, G_TRI1, G_TRI2 and G_QUAD draw from it,
    G_DL calls or branches (in the room's own segment), G_ENDDL returns"""
    vbuf = [None] * 64
    stack = []
    size = len(data)
    for _ in range(DL_STEPS_MAX):
        if pc + 8 > size:
            if not stack:
                return
            pc = stack.pop()
            continue
        w0, w1 = struct.unpack_from(">II", data, pc)
        pc += 8
        op = w0 >> 24
        if op == 0x01:  # G_VTX
            n = (w0 >> 12) & 0xFF
            v0 = ((w0 & 0xFF) >> 1) - n
            a = w1 & 0xFFFFFF
            if (w1 >> 24) == ROOM_SEGMENT and v0 >= 0 and v0 + n <= 64 and a + 16 * n <= size:
                for i in range(n):
                    vbuf[v0 + i] = struct.unpack_from(">3h", data, a + 16 * i)
        elif op == 0x05:  # G_TRI1
            _tri(vbuf, (w0 >> 16) & 0xFF, (w0 >> 8) & 0xFF, w0 & 0xFF, cover)
        elif op in (0x06, 0x07):  # G_TRI2, G_QUAD
            _tri(vbuf, (w0 >> 16) & 0xFF, (w0 >> 8) & 0xFF, w0 & 0xFF, cover)
            _tri(vbuf, (w1 >> 16) & 0xFF, (w1 >> 8) & 0xFF, w1 & 0xFF, cover)
        elif op == 0xDE:  # G_DL
            if (w1 >> 24) == ROOM_SEGMENT:
                if not (w0 >> 16) & 0xFF:
                    stack.append(pc)
                pc = w1 & 0xFFFFFF
        elif op == 0xDF:  # G_ENDDL
            if not stack:
                return
            pc = stack.pop()


def _tri(vbuf, a, b, c, cover):
    a, b, c = a >> 1, b >> 1, c >> 1
    if max(a, b, c) >= 64:
        return
    va, vb, vc = vbuf[a], vbuf[b], vbuf[c]
    if va is None or vb is None or vc is None:
        return
    lo_y, hi_y = min(va[1], vb[1], vc[1]), max(va[1], vb[1], vc[1])
    ux, uy, uz = vb[0] - va[0], vb[1] - va[1], vb[2] - va[2]
    wx, wy, wz = vc[0] - va[0], vc[1] - va[1], vc[2] - va[2]
    nx, ny, nz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
    floor = (lo_y, hi_y) if ny > 0 and 4 * ny * ny > nx * nx + ny * ny + nz * nz else None  # (facing up, within 60°)
    for cx in range(min(va[0], vb[0], vc[0]) // COVER_CELL, max(va[0], vb[0], vc[0]) // COVER_CELL + 1):
        for cz in range(min(va[2], vb[2], vc[2]) // COVER_CELL, max(va[2], vb[2], vc[2]) // COVER_CELL + 1):
            span = cover.get((cx, cz))
            if span is None:
                cover[(cx, cz)] = span = [lo_y, hi_y, []]
            else:
                if lo_y < span[0]:
                    span[0] = lo_y
                if hi_y > span[1]:
                    span[1] = hi_y
            if floor is not None and floor not in span[2]:
                span[2].append(floor)


def _covered(cover, vertices, poly):
    """Whether a collision triangle's middle is over the room's drawn triangles: a floor's near a drawn floor's
    height, a wall's or a ceiling's within their heights"""
    a, b, c = vertices[poly[0]], vertices[poly[1]], vertices[poly[2]]
    x, y, z = (a[0] + b[0] + c[0]) / 3, (a[1] + b[1] + c[1]) / 3, (a[2] + b[2] + c[2]) / 3
    span = cover.get((int(x // COVER_CELL), int(z // COVER_CELL)))
    if span is None:
        return False
    if poly[3] == 0:
        return any(lo - FLOOR_MARGIN <= y <= hi + FLOOR_MARGIN for lo, hi in span[2])
    return span[0] - COVER_MARGIN <= y <= span[1] + COVER_MARGIN


# ---------------------------------------------------------------------------------------------------------------------
# The command line


def main(argv=None):
    import argparse
    import json
    import sys
    from pathlib import Path
    from types import SimpleNamespace

    ap = argparse.ArgumentParser(prog="python3 -m makerkit.gameroom", description="A room of the game's, read from your "
                                 "own ROM, as the editor's place picker has it (JSON: numbers and names only)")
    ap.add_argument("rom", help="your ROM of Majora's Mask (US 1.0)")
    ap.add_argument("--scene", help="the scene, by its SCENE_ name (none: the list of scenes)")
    ap.add_argument("--room", type=int, default=0)
    ap.add_argument("--runtime", default=str(Path(__file__).resolve().parents[1] / "out/runtime.json"),
                    help="the runtime's manifest (maker/out/runtime.json)")
    ap.add_argument("--out", help="write the JSON here (a fixture: it's read from your ROM, so keep it out of the "
                    "repository)")
    args = ap.parse_args(argv)
    S = SimpleNamespace(manifest=Runtime(args.runtime), plain=Path(args.rom).read_bytes(), bps=None)
    try:
        answer = room(S, args.scene, args.room) if args.scene else scenes(S)
    except MakerError as e:
        sys.exit(f"gameroom: {e}")
    text = json.dumps(answer, separators=(",", ":"))
    if args.out:
        Path(args.out).write_text(text + "\n")
        if args.scene:
            print(f"{answer['name']} ({args.scene}), room {args.room}: {len(answer['kinds'])} triangles "
                  f"({answer['kinds'].count(0)} floors), {len(answer['spawns'])} spawns, {len(answer['actors'])} "
                  f"actors, {len(answer['doors'])} doors, in {answer['ms']} ms: {args.out}")
        else:
            print(f"{len(answer['scenes'])} scenes: {args.out}")
    else:
        print(text)


if __name__ == "__main__":
    main()
