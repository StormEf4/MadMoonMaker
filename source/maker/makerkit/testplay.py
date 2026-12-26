"""
Test builds: start here (maker/README.md, "Test-play: start here"). A test build is the project written as ever, and
its pool's header names where the game starts (mod_maker.h's testStart): the runtime sends the first scene after
power-on or a reset there instead of the title, with a new file made in RAM. It's for the maker's own play, never
shared: the shared build (no `test`) keeps 0 there, its bytes as before.

A test (api.build's `test`, the command line's --test):
  None                              the shared build;
  {"scene": S, "room": R}           Link in that room (each a name, or its place in its list from 0; the room the
                                    scene's first by default): at the first of the scene's spawns in it, else at a
                                    spawn added for the test build (`room_spawn`): on the room's free floor cell nearest
                                    its middle, standing, facing its first door;
  {"start": true}                   the project's own start ("start"), else its first scene's first spawn.

prepare(project, runtime, test) gives the project to write (a copy, with the added spawn) and what Link starts at,
{"scene", "room", "spawn", ...}; answer(ctx, chosen) its entrance, once the project is written (Context.entrance).
smoke_plan(project, runtime) gives the smoke test's builds: every room of every scene, each with a spawn.
"""

import copy
import math

from . import rooms
from .base import MakerError, Quiet, Report, checking, need

# A spot for an added spawn stays this far from a thing put in the room (Link's about 20 across: a pot, a chest, a
# person), from a doorway (its loading plane and its door's swing) and from an exit pad's edge
CLEAR_THING = 60
CLEAR_WAY = 90
CLEAR_EXIT = 40
HALL_WORKS = 230  # An open way changes rooms by where Link is, this near it on both axes (z_en_holl.c: 200, and a little)
CLEAR_PIECE = 40  # (past a piece's own half size)
BOSS_OFF = 300  # Where the room has it, this far from a boss: his fight begins as Link comes in, and some are huge
BOX_STEP = 50  # A box room's spots tried: a lattice this fine over its floor


def _index(items, ref, what, key):
    """The place of `ref` (a "name", or a place in the list from 0) in a list of dicts"""
    for i, it in enumerate(items):
        if isinstance(it, dict) and it.get("name", f"{what}{i}") == ref:
            return i
    if isinstance(ref, int) and not isinstance(ref, bool) and 0 <= ref < len(items):
        return ref
    raise MakerError(f"the test names no {what} {ref!r}", key, f"test-{what}")


def _room_name(scene, i):
    room = (scene.get("rooms") or [])[i]
    return room.get("name", f"room{i}") if isinstance(room, dict) else f"room{i}"


def _spawn_room(scene, spawn):
    """The room index a spawn of the scene stands in (its "room", a name or an index; 0 by default)"""
    ref = spawn.get("room", 0) if isinstance(spawn, dict) else 0
    rooms_ = scene.get("rooms") or []
    for i, r in enumerate(rooms_):
        if isinstance(r, dict) and r.get("name", f"room{i}") == ref:
            return i
    return ref if isinstance(ref, int) and not isinstance(ref, bool) and 0 <= ref < len(rooms_) else None


def _piece_half(p):
    """About half a piece's size across (its biggest)"""
    sizes = [2 * p.get("radius", 0)] + [p.get(k, 0) for k in ("wide", "deep", "length", "span", "thick")]
    sizes += [p.get("steps", 0) * p.get("run", 30)]
    sizes = [s for s in sizes if isinstance(s, (int, float)) and not isinstance(s, bool)]
    return max(sizes + [80]) / 2


def _translated(desc):
    """The scene as rooms.py reads it, its things left out (no part's hook) and the kit's checks not run, its problems
    kept aside (the build itself says them where they are): None when it can't be read"""
    with checking(Report()):
        try:
            return rooms.translate(desc, put=lambda tr, room, item, where: [], check=False,
                                   exits=lambda to, where, key=None: rooms.scenekit.WAY_BACK)
        except (MakerError, Quiet):
            return None


def room_spawn(scene, room_index):
    """A spawn for Link in room `room_index` of a project's scene (its dict): on the room's free floor cell nearest its
    middle (flat, dry, no pit or exit pad, clear of its things, pieces, doorways and pads; where it can be, well off a
    boss, and clear of its open ways, which would take him for one just come through and give him the room behind),
    standing, facing its first door (the first of the scene's doors that it's a side of; its middle with none). A grid
    room's spawn is a cell of it, a box room's a pos. None when the room has no such floor (Quiet when the scene can't
    be read: the build says why, where it is)"""
    tr = _translated(scene)
    if tr is None:
        raise Quiet("the scene can't be read: its own problems say why")
    room = next((r for r in tr.rooms if r.index == room_index), None)
    if room is None:
        return None
    g = room.grid
    # Its middle as the project draws it (its box's, its grid's: the translation may have moved its lines since)
    if room.boxed:
        x0, z0, x1, z1 = room.desc["box"]
    else:
        rows = room.desc["cells"]
        x0, z0 = room.origin
        x1, z1 = x0 + room.cell_size * len(rows[0]), z0 + room.cell_size * len(rows)
    mx, mz = (x0 + x1) / 2, (z0 + z1) / 2
    keep, bosses = [], []  # (x, z, how far), (x, z)
    for item in room.desc.get("put") or []:
        if not isinstance(item, dict):
            continue
        try:
            x, _, z = room.spot(item["cell"], "a thing") if "cell" in item else item["pos"]
            keep.append((float(x), float(z), CLEAR_THING))
            if item.get("kind") == "boss":
                bosses.append((float(x), float(z)))
        except (MakerError, KeyError, TypeError, ValueError):
            continue
    for p in room.desc.get("pieces") or []:
        if not isinstance(p, dict):
            continue
        try:
            x, _, z = room.spot(p["cell"], "a piece") if "cell" in p else (p["at"][0], 0, p["at"][1])
            keep.append((float(x), float(z), _piece_half(p) + CLEAR_PIECE))
        except (MakerError, KeyError, TypeError, ValueError, IndexError):
            continue
    ways = [w for w in tr.ways if room in (w.a, w.b)]
    for w in ways:
        x, _, z = w.pos()
        keep.append((x, z, CLEAR_WAY))

    def pad_near(x, z):
        return any(x0 - CLEAR_EXIT <= x <= x1 + CLEAR_EXIT and z0 - CLEAR_EXIT <= z <= z1 + CLEAR_EXIT
                   for x0, z0, x1, z1, _ in room.exits)

    def free(x, z):
        at = g.find(x, z)
        c = g.cells.get(at) if at else None
        if c is None or c.kind != "floor" or not c.flat() or c.water is not None or c.exit is not None or \
                getattr(c, "exit_n", 0):
            return False
        if not room.inside(x, z, rooms.SPAWN_MARGIN) or pad_near(x, z):
            return False
        return all(math.hypot(x - kx, z - kz) >= d for kx, kz, d in keep)

    if room.boxed:
        # (a lattice through its middle)
        nx, nz = int((x1 - x0) / 2 // BOX_STEP), int((z1 - z0) / 2 // BOX_STEP)
        spots = [(mx + i * BOX_STEP, mz + j * BOX_STEP, None) for i in range(-nx, nx + 1) for j in range(-nz, nz + 1)]
    else:
        size, (ox, oz) = room.cell_size, room.origin
        rows = room.desc["cells"]
        spots = [(ox + (i + 0.5) * size, oz + (j + 0.5) * size, (i, j))
                 for j in range(len(rows)) for i in range(len(rows[j])) if rows[j][i] not in rooms.NO_CELL]
    spots = [s for s in spots if free(s[0], s[1])]
    if not spots:
        return None
    halls = [w.pos() for w in ways if w.kind == "hall"]

    def by_hall(x, z):
        return any(max(abs(x - hx), abs(z - hz)) < HALL_WORKS for hx, _, hz in halls)

    def by_boss(x, z):
        return max([0] + [BOSS_OFF - math.hypot(x - bx, z - bz) for bx, bz in bosses])

    x, z, cell = min(spots, key=lambda s: (by_hall(s[0], s[1]), by_boss(s[0], s[1]), math.hypot(s[0] - mx, s[1] - mz),
                                           s[1], s[0]))
    if ways:
        fx, _, fz = ways[0].pos()
    else:
        fx, fz = mx, mz
    yaw = 0 if math.hypot(fx - x, fz - z) < 1 else int(round(math.degrees(math.atan2(fx - x, fz - z))))
    if yaw <= -180:
        yaw += 360
    spawn = {"room": room.name, "yaw": yaw, "mode": "stand"}
    if cell is not None:
        spawn["cell"] = [cell[0], cell[1]]
    else:
        spawn["pos"] = [int(round(x)), int(round(room.floor_at(x, z))), int(round(z))]
    return spawn


def prepare(project, runtime, test):
    """(the project to write, what Link starts at: {"scene": its name, "room": its room's name or None, "spawn": n,
    "added": the spawn added for the test build or None, "to": the entrance as the project names it}). The project
    is the one given unless a spawn is added (a copy then). A test that can't be is a MakerError, at "/test" """
    need(isinstance(test, dict), "a test is {\"scene\": ..., \"room\": ...} or {\"start\": true}", "test",
         "test-form")
    scenes = project.get("scenes") or []
    need(isinstance(scenes, list) and scenes, "a test build needs a scene to start in", "test", "test-scene")
    if test.get("start"):
        need(set(test) <= {"start"}, "a test is {\"scene\": ..., \"room\": ...} or {\"start\": true}", "test",
             "test-form")
        start = project.get("start")
        if isinstance(start, dict) and "game" in start:
            return project, {"scene": start["game"], "room": None, "spawn": start.get("spawn", 0), "added": None,
                             "to": start}
        if isinstance(start, dict) and "scene" in start:
            s = _index(scenes, start["scene"], "scene", "test")
            k = start.get("spawn", 0)
        else:
            s, k = 0, 0
        scene = scenes[s]
        spawns = scene.get("spawns") or [] if isinstance(scene, dict) else []
        need(isinstance(k, int) and 0 <= k < len(spawns), f"the project's start has no spawn {k} to start at", "test",
             "test-spawn")
        r = _spawn_room(scene, spawns[k])
        name = scene.get("name", f"scene{s}")
        return project, {"scene": name, "room": None if r is None else _room_name(scene, r), "spawn": k,
                         "added": None, "to": {"scene": name, "spawn": k}}
    need(set(test) <= {"scene", "room"} and "scene" in test,
         "a test is {\"scene\": ..., \"room\": ...} or {\"start\": true}", "test", "test-form")
    s = _index(scenes, test["scene"], "scene", "test")
    scene = scenes[s]
    need(isinstance(scene, dict) and isinstance(scene.get("rooms"), list) and scene["rooms"],
         f"the test's scene {test['scene']!r} has no rooms", "test", "test-room")
    r = _index(scene["rooms"], test.get("room", 0), "room", "test")
    name, room = scene.get("name", f"scene{s}"), _room_name(scene, r)
    spawns = scene.get("spawns") or []
    for k, sp in enumerate(spawns):
        if _spawn_room(scene, sp) == r:
            return project, {"scene": name, "room": room, "spawn": k, "added": None,
                             "to": {"scene": name, "spawn": k}}
    most = runtime.value("MOD_MAKER_SPAWNS")
    need(len(spawns) < most, f"scene {name!r} has {len(spawns)} spawns, the most a scene has: there's none left for "
                             f"the test's start in room {room!r}", "test", "test-spawn")
    added = room_spawn(scene, r)
    need(added is not None, f"room {room!r} of scene {name!r} has no free floor to start on (flat and dry, off its "
                            "pads and pits, clear of its things and doors)", "test", "test-floor")
    project = copy.deepcopy(project)
    project["scenes"][s].setdefault("spawns", []).append(added)
    k = len(spawns)
    return project, {"scene": name, "room": room, "spawn": k, "added": added, "to": {"scene": name, "spawn": k}}


def smoke_plan(project, runtime):
    """The smoke test's builds (maker/README.md, "The smoke test"): every room of every scene, each with a spawn to put
    Link at, in as few test builds as the scenes' spawns allow. {"builds": [{"project": a copy of the project with the
    spawns it adds, "test": the build's start (its first room's), "rooms": [{"scene", "room", "room_index", "spawn",
    "added"}]}], "unchecked": [{"scene", "room", "why"}]}. The first build has every room that has a spawn of its own,
    and as many of the rest as each scene has spawns left; a scene with more rooms without one than that has them over
    further builds (a copy of the project each, with that batch's spawns). A room with no free floor (room_spawn), or
    in a scene that has every spawn it can hold and none in the room, isn't checked: it's said why"""
    most = runtime.value("MOD_MAKER_SPAWNS")
    scenes = [s for s in project.get("scenes") or [] if isinstance(s, dict)]
    first, batches, unchecked = [], {}, []  # batches: build number -> [(scene index, room index, spawn)]
    for s, scene in enumerate(project.get("scenes") or []):
        if not isinstance(scene, dict):
            continue
        name = scene.get("name", f"scene{s}")
        spawns = scene.get("spawns") or []
        free = most - len(spawns)
        lacking = 0
        for r in range(len(scene.get("rooms") or [])):
            room = _room_name(scene, r)
            k = next((k for k, sp in enumerate(spawns) if _spawn_room(scene, sp) == r), None)
            if k is not None:
                first.append({"scene": name, "room": room, "room_index": r, "spawn": k, "added": None})
                continue
            if free <= 0:
                unchecked.append({"scene": name, "room": room, "why": f"its scene has {len(spawns)} spawns, the most a "
                                  "scene has, and none in this room: Link has nowhere to start in it"})
                continue
            try:
                added = room_spawn(scene, r)
            except Quiet:
                unchecked.append({"scene": name, "room": room, "why": "its scene can't be read (makerkit check says "
                                                                      "why)"})
                continue
            if added is None:
                unchecked.append({"scene": name, "room": room, "why": "it has no free floor to start Link on (flat "
                                                                      "and dry, off its pads and pits, clear of its "
                                                                      "things and doors)"})
                continue
            batches.setdefault(lacking // free, []).append((s, r, added))
            lacking += 1
    builds = []
    for b in range(max([1 if first else 0] + [n + 1 for n in batches])):
        copy_ = copy.deepcopy(project)
        rooms_ = list(first) if b == 0 else []
        for s, r, added in batches.get(b, []):
            scene = copy_["scenes"][s]
            spawns = scene.setdefault("spawns", [])
            spawns.append(added)
            rooms_.append({"scene": scene.get("name", f"scene{s}"), "room": _room_name(scene, r), "room_index": r,
                           "spawn": len(spawns) - 1, "added": added})
        if rooms_:
            order = {sc.get("name", f"scene{i}"): i for i, sc in enumerate(scenes)}
            rooms_.sort(key=lambda e: (order.get(e["scene"], 0), e["room_index"]))
            builds.append({"project": copy_, "test": {"scene": rooms_[0]["scene"], "room": rooms_[0]["room"]},
                           "rooms": rooms_})
    return {"builds": builds, "unchecked": unchecked}


def answer(ctx, chosen):
    """The answer's "test": what Link starts at, with its entrance (the project written: ctx.entrance), which the pool's
    header takes as its testStart"""
    entrance = ctx.entrance(chosen["to"], "the test's start")
    ctx.pool.test_start = entrance
    return {"scene": chosen["scene"], "room": chosen["room"], "spawn": chosen["spawn"], "entrance": entrance,
            "added": chosen["added"]}
