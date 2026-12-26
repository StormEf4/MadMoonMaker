"""
The maker's scenes, written by the kit's own scene writer. Each scene of a project, of box rooms or rooms on a grid, is
translated into a scene of the kit's (makerkit/rooms.py: rooms.Translation, its .scene a scenekit.Scene), checked by
the kit's own checks, and its files assembled by the kit's binary backend (scenekit.scene_files: binkit, byte for byte
what IDO makes of the kit's C, with the runtime's manifest's names), each room's file then the scene's given to the
file table (files.py, ctx.files), its room list naming its rooms' VROMs (scenekit.put_room_vroms). No compiler and no
file read: the app runs it in the browser.

A scene in a project (rooms.py's notes are the whole of a room's, a way's and a spawn's vocabulary):
  {"name": "hall", "title": "hall_title", "kind": "dungeon", "music": "NA_BGM_...",
   "rooms": [{"name": "entry", "box": [x0, z0, x1, z1], "floor": 0, "height": 240, ...} or a room on a grid,
             each with its "put": [{"kind": "thing", ...}, {"kind": "actor", "actor": "ACTOR_X", ...}]],
   "doors": [{"kind": "door", "rooms": ["entry", "inner"], "at": 0, "lock": ...}],
   "spawns": [{"room": "entry", "pos": [x, y, z], "yaw": 180, "mode": "walk"}]}

What the maker gives the kit's scene, besides the translation:
- its entrances: MOD_MAKER_SPAWNS of them, as the runtime's entrance table has (ENTR_SCENE_MOD_MAKER_n, spawn k):
  entrance k is spawn k, or spawn 0 when the scene has fewer (scenekit.Scene's `entrances`);
- its kind: its rooms' types (dungeon, normal or indoors, a room's own kind if it names one), the dungeon keep in a
  dungeon, and its sound (the kit's audio spec for its rooms); each room's camera is CAM_SET_DUNGEON0 in a dungeon and
  CAM_SET_NORMAL0 otherwise, as the maker's rooms have always had;
- its music: an NA_BGM_ name, none by default;
- its exits: where each leads, through the project's entrances (project.Context.entrance: "back", a spawn of the
  project's scenes, or an entrance of the game's), as scenekit's exits;
- what its parts put in its rooms: each an actor of the room's list after the clock (the kit puts the clock first in
  every room), its object in the room's list unless it's one of the game's keeps;
- its draw config: the kit's animated materials (a grid room's water) need SCENE_DRAW_CFG_MAT_ANIM.

Its problems are the project's, each where it is (makerkit/base.py): the translator's at its room, cell, piece, door,
spawn or put; the kit's checks refusing the scene at the room they name, or at the scene; the binary backend failing is
a bug of the kit's or makerkit's (an internal error), never the project's.
"""

import struct

from . import rooms
from .base import MakerError, need

import binkit  # noqa: E402 (the kit's tools/, which rooms.py puts on the path in a checkout)
import scenekit  # noqa: E402

KINDS = tuple(rooms.KINDS)
CAMERAS = {"dungeon": "CAM_SET_DUNGEON0", "normal": "CAM_SET_NORMAL0", "indoors": "CAM_SET_NORMAL0"}
_ASSEMBLERS = {}  # The binary backend's assembler, one a runtime (its names: the manifest's scene_names)


def assembler(rt):
    """The binary backend for the runtime's names, made once a process (binkit.Assembler)"""
    if rt.id not in _ASSEMBLERS:
        names = rt.m.get("scene_names")
        need(names, "the runtime's manifest has no scene names (an older runtime: build it again)",
             code="runtime-old")
        _ASSEMBLERS.clear()
        _ASSEMBLERS[rt.id] = binkit.Assembler(names)
    return _ASSEMBLERS[rt.id]


def exit_of(ctx, to, where, key):
    """An exit of the project's (ctx.entrance: "back", {"scene": ..., "spawn": n} or {"game": ..., "spawn": n}) as
    scenekit's: WAY_BACK, or ENTRANCE(scene, spawn) by the entrance scene's name"""
    value = ctx.entrance(to, where, key)
    if value == 0xFFFF:
        return scenekit.WAY_BACK
    index, spawn = (value >> 9) & 0x7F, (value >> 4) & 0x1F
    names = [n for n, i in ctx.runtime.entrance_scenes.items() if i == index]
    need(names, f"internal: {where}: the runtime has no entrance scene {index}", key, "internal")
    return scenekit.entrance(names[0], spawn)


def meter_facts(ctx, tr):
    """What the meter reads of a scene (meter.py), from its translation as far as it went: each room's actors
    (actor_ids, the clock left out), their entries as its file has them after the clock's (actors: 16 bytes each, a
    put's at its index among the room's puts) and its objects (object_ids: its list as the kit writes it,
    Scene.room_objects': its ways' objects first, a boss door's, then its own), and the ways' actors (door_ids:
    [((room behind, room it faces), actor id)])"""
    rt, scene = ctx.runtime, getattr(tr, "scene", None)
    heads = scenekit.way_heads([(w.kind, (w.a.index, w.b.index)) for w in tr.ways])
    for r in tr.rooms:
        r.actor_ids = [rt.actor(p.actor) for p in r.places]
        r.actors = [struct.pack(">HhhhhhhH", i | sum(scenekit.RAW_BITS[a] for a in p.raw), *p.pos,
                                scenekit._rot(p.rot[0], (p.half_days >> 7) & 7),
                                scenekit._rot(p.rot[1], scene.place_cs(p) if scene else 0x7F),
                                scenekit._rot(p.rot[2], p.half_days & 0x7F), p.params & 0xFFFF)
                    for i, p in zip(r.actor_ids, r.places)]
        names = scenekit.room_object_list(r.objects, heads.get(r.index, []))
        r.object_ids = [rt.object(n) if n in rt.objects else int(n, 0) for n in names]
    tr.door_ids = [((w.a.index, w.b.index), rt.actor(scenekit.DOOR_KINDS[w.kind][0])) for w in tr.ways]


def write(ctx, number, desc):
    """A project's scene as the maker's scene `number`: its rooms' files and its scene file, each a file of its own
    (files.py, its room list naming its rooms' VROMs), its parts' actors in its rooms. Returns its translation
    (rooms.Translation, with the files' sizes and its draw config) and its scene file's (vromStart, vromEnd)"""
    rt = ctx.runtime
    ctx.scenes_seen = getattr(ctx, "scenes_seen", {})
    spawns = rt.value("MOD_MAKER_SPAWNS")
    name = desc.get("name", f"scene{number}")
    music = ctx.sequence(desc.get("music"), f"scene {name!r}'s music", "music")

    def put(tr, room, item, where):
        ctx.scene, ctx.room = tr, room
        return [ctx.put(item, where)]

    tr = rooms.Translation(desc, put, lambda to, where, key: exit_of(ctx, to, where, key), spawns)
    tr.music, tr.cameras, tr.entrances, tr.time_speed = music, CAMERAS, spawns, ctx.time_speed
    tr.files, tr.file_size, tr.door_ids = {}, None, []
    tr.by = ctx.moves[number].by if number in ctx.moves else tr.by
    ctx.scenes_seen[number] = tr  # (the meter's, a scene with problems too)
    ctx.scene = tr
    try:
        need(len(desc.get("rooms") or []) <= rt.value("MOD_MAKER_ROOMS"),
             f"scene {name!r}: the runtime has room for {rt.value('MOD_MAKER_ROOMS')} rooms a scene", "rooms",
             "too-many-rooms")
        tr.make(check=True)
    finally:
        ctx.scene = ctx.room = None
        meter_facts(ctx, tr)
    exits, most = scenekit.description_exit_types(tr.scene), rt.value("MODBOSS_SEAL_EXITS_MAX")
    need(exits <= most or not any(t.get("kind") == "boss" for r in desc["rooms"] for t in r.get("put") or []),
         f"scene {name!r} has a boss and {exits} kinds of floor that lead out of it: a boss locks at most {most} as its "
         "fight begins, so it would never begin. Fewer ways out, or the same look and surface on more of them", "rooms",
         "too-many-exits")
    places = {}
    try:
        scene_file, room_files = scenekit.scene_files(tr.scene, assembler(rt), name=f"mod_maker_{number}", places=places)
    except binkit.BinError as e:
        raise MakerError(f"internal: scene {name!r}: the kit's binary backend can't write it ({e}): a bug of the kit's "
                         "or makerkit's, not the project's", code="internal")
    except ValueError as e:
        raise MakerError(tr.said(str(e)), code="kit-refuses")
    vroms = []
    for r, blob in zip(tr.rooms, room_files):
        tr.files[r.index] = len(blob)
        vroms.append(ctx.files.add(blob, f"{r.where}'s file"))
    scene_file = scenekit.put_room_vroms(scene_file, vroms)
    tr.file_size = len(scene_file)
    if tr.scene.materials():
        need(rt.has("SCENE_DRAW_CFG_MAT_ANIM"), f"scene {name!r}: its water needs a newer runtime (build it again)",
             code="runtime-old")
        tr.draw_config = rt.value("SCENE_DRAW_CFG_MAT_ANIM")
    else:
        tr.draw_config = rt.value("SCENE_DRAW_CFG_DEFAULT")
    span = ctx.files.add(scene_file, f"scene {name!r}'s file", hole=bool(places))
    for hole, what in tr.scene.filled_textures().items():
        ctx.objects.texture(what, span[0], places[hole], f"scene {name!r}'s walls and floors")
    return tr, span
