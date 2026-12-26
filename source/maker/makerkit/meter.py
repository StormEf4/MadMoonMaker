"""
The memory meter: for each room and each scene of a project, what the game will need of its memory against what it
has, every limit's number the runtime's manifest's (maker/runtime/manifest.py: read from the build, never by hand).
A check puts it in its "measures", and warns of a reading past WARN of its limit ("meter.<what>", where it is) and
errs past the limit itself.

A reading is {"used": n, "limit": n} (bytes, or a count). A room's four have "empty" too, what a room with nothing in it
uses of the same limit (what the game itself needs), which the editor's fullness bar starts from. They are:
- "heap": the actors' heap (the ZeldaArena): what its actors take (each kind's overlay once, each one's instance, each
  block with its node; the doors that touch it; what its things spawn as the game runs, ctx.at_run_time's; what every
  maker scene has, BASELINE; and what Link can still bring at any moment, BURST) against what's left of the heap once
  the scene's own files are in (the kit's model of the play state's arena, tools/mod_memory.py's left_for_scene, less
  the collision's fixed budget, the interface's parameter_static, the scene file, the room buffer and ARENA_SLACK). "heap_door": the same as Link goes through a
  door, with the room on the other side's actors in too (the largest of its doors');
- "objects": the object space: gameplay_keep, the scene's sub-keep, Link's object, the room's object list, the
  objects of what its things spawn as the game runs, those of what the project's items throw or swing (an item's
  "model": it's in from its first use, in any room) and the largest item-get object (an item Link is given is shown by
  its object), each 16-aligned as scenekit.object_space counts them, against the scene's object space; "object_slots"
  its slots. A room a hall joins to another (a dark loading hall, HALL) counts both rooms' objects and their things'
  (each once) where that's more: in the hall's middle the game holds the room ahead's list while either room is the
  current one, and the room Link turns back to keeps it (EnHoll_VisibleIdle: its list is read once, as the room ahead
  loads), so a room's reading names the hall's other room ("hall") when it's that one's. A room with no object list
  of its own (its header has no object list command) keeps the list of the room Link came from: its reading counts
  the largest of those it's reached from through rooms like it, and names it ("kept").
A scene's: "room_buffer" (the game sizes it from the largest room, or the largest pair of rooms a door joins: the
heap's loss, in every room's "heap"), "collision_nodes" (the static collision's lookup, its polygons by the
subdivisions they touch, at most: against the nodes BgCheck_Allocate leaves of its budget), "collision_verts" (13
bits), "rooms", "spawns", "exits", "doors". The project's: "flags" (kept and for the cycle), "items" (slots),
"messages" (text ids), "widest_line" (its widest line against its box's most), "scenes".
"""

from .base import at, error, warn
from .rooms import DOORS_MAX, EXITS_MAX, ROOMS_MAX

WARN = 0.8  # A reading past this share of its limit is a warning
# What a room of a maker scene's heap holds before anything of the project's: Player's instance, Tatl (En_Elf), and
# what the game keeps for its own (the arena's first blocks). Measured (maker/README.md, "Checks and the meter")
BASELINE_ACTORS = ("ACTOR_PLAYER", "ACTOR_EN_ELF")
CLOCK_ACTOR = "ACTOR_EN_TEST4"  # The day's clock, first in every room's list
LINK_OBJECT = "OBJECT_LINK_CHILD"  # Link's object in the object space (the largest of his forms')
# What Link and the game can still bring into any moment of a room, each in a block of its own: a bomb and its blast,
# an arrow and a fire arrow, a spin attack and its dust (tools/mod_memory.py's MARGIN_BURST; names only, their sizes the
# manifest's)
BURST = ("ACTOR_EN_BOM", "ACTOR_EN_CLEAR_TAG", "ACTOR_EN_ARROW", "ACTOR_ARROW_FIRE", "ACTOR_EN_M_THUNDER",
         "ACTOR_EFF_DUST")
# What of play's arena the model doesn't place (alignments, Play_Init's smaller allocations): measured 480 to 496
# bytes in every sample's scenes (maker/README.md, "Checks and the meter"), kept at about twice that
ARENA_SLACK = 1024
GET_ITEM_OBJECTS = "OBJECT_GI_"  # The objects an item Link is given is shown by (the meter counts the largest)
KEEPS = ("GAMEPLAY_KEEP", "GAMEPLAY_DANGEON_KEEP", "GAMEPLAY_FIELD_KEEP")
HALL = "hall"  # The way whose middle holds one room's objects while the other is current (a room's "objects")
VERTS_MAX = 0x2000  # A collision polygon's vertex index is 13 bits


def a16(n):
    return (n + 15) & ~15


def held_words(why):
    """What a room's object reading counts beside its own list, in words"""
    if not why:
        return ""
    if why[0] == "kept":
        return f"with room {why[1]!r}'s objects, which it keeps (it has no list of its own)"
    return f"both rooms of the hall to {why[1]!r}"


def reading(used, limit, **more):
    out = {"used": used, "limit": limit}
    out.update(more)
    return out


class Meter:
    def __init__(self, ctx):
        self.ctx = ctx
        m = ctx.runtime.m
        self.sizes = m.get("actor_sizes") and {**m["actor_sizes"], **ctx.objects.actor_sizes()}
        self.objects = {**(m.get("object_sizes") or {}), **ctx.objects.sizes()}
        self.mem = m.get("memory")
        self.v = ctx.runtime.values
        self.node = self.v.get("sizeof(ArenaNode)", 16)
        self.actor_names = {i: n for n, i in ctx.runtime.actors.items()}
        self.actor_objects = m.get("actor_objects") or {}
        self.burst = [ctx.runtime.actors[n] for n in BURST if n in ctx.runtime.actors]
        self.get_item = max((a16(size) for n, size in self.objects.items() if n.startswith(GET_ITEM_OBJECTS)),
                            default=0)
        self.object_names = {i: n for n, i in ctx.runtime.objects.items()}

    def check(self, what, r, why=""):
        """A reading's warning or error, at the path being read (`why`: what it counts besides its own, said)"""
        share = r["used"] / r["limit"] if r["limit"] else (0 if not r["used"] else 2)
        r["share"] = round(share, 3)
        why = f" ({why})" if why else ""
        if share > 1:
            error(f"the meter: {what}{why} needs {r['used']} of {r['limit']}: past what the game has",
                  code=f"meter.{what}")
        elif share > WARN:
            warn(f"the meter: {what}{why} needs {r['used']} of {r['limit']} ({share:.0%}): near what the game has",
                 code=f"meter.{what}")
        return r

    # ---------------------------------------------------------------------------------------------------- actors

    def actor_bytes(self, ids):
        """(each kind's overlay once, each instance) of the actors `ids`, each block with its node"""
        kinds = set()
        overlays = instances = 0
        for i in ids:
            name = self.actor_names.get(i)
            overlay, instance = self.sizes.get(name, (0, 0)) if name else (0, 0)
            instances += a16((instance or 0) + self.node)
            if overlay and name not in kinds:
                kinds.add(name)
                overlays += a16(overlay + self.node)
        return overlays, instances

    def room_actors(self, scene, r):
        """The actor ids a room of the scene has: its list (the clock first), and the doors touching it"""
        rt = self.ctx.runtime
        ids = [rt.actor(CLOCK_ACTOR)] + list(r.actor_ids)
        ids += [actor for rooms, actor in scene.door_ids if r.index in rooms]
        return ids + [rt.actors[a] for a, n in self.spawned(scene, r) for _ in range(n) if a in rt.actors]

    def spawned(self, scene, r):
        """[(ACTOR_X, how many)] the room's things spawn as the game runs (ctx.at_run_time's)"""
        return self.ctx.run_time.get((scene.name, r.index), [])

    def room_objects(self, scene, r):
        """{object: its bytes, 16-aligned} of a room's object space: its list's (by name, or its id where the runtime
        names none), the objects of what its things spawn as the game runs, and those of what Link's items are drawn as
        when he uses them (parts/items.py, "model": he can use one in any room)"""
        out = {}
        for o in r.object_ids:
            name = self.object_names.get(o)
            out[name or o] = a16(self.objects.get(name, 0))
        for a, _ in self.spawned(scene, r):
            name = self.actor_objects.get(a)
            if name and name not in out and name not in KEEPS:  # (the keeps are in every scene's already)
                out[name] = a16(self.objects.get(name, 0))
        sub = "GAMEPLAY_DANGEON_KEEP" if scene.kind == "dungeon" else "GAMEPLAY_FIELD_KEEP"
        for o in self.ctx.item_objects:
            name = self.object_names.get(o, o)
            if name not in ("GAMEPLAY_KEEP", sub):
                out.setdefault(name, a16(self.objects.get(name, 0)))
        return out

    def baseline(self):
        return sum(a16((self.sizes.get(n, (0, 0))[1] or 0) + self.node) +
                   (a16(self.sizes.get(n, (0, 0))[0] + self.node) if self.sizes.get(n, (0, 0))[0] else 0)
                   for n in BASELINE_ACTORS)

    # ---------------------------------------------------------------------------------------------------- scenes

    def heap_left(self, file_size, buffer):
        """What's left of the play state's arena for the actors once a maker scene's own files are in"""
        mem, v = self.mem, self.v
        collision = mem["collision_mem"] - v["sizeof(CollisionContext)"]
        return (mem["left_for_scene"] - collision - a16(mem.get("parameter_static", 0)) - a16(file_size or 0) -
                a16(buffer) - ARENA_SLACK)

    def nodes(self, scene):
        """(the static lookup's nodes at most, the most BgCheck_Allocate leaves of its budget), from the scene's
        collision as the kit wrote it (scene.col: modelkit's, its polygons' count, its bounds and its triangles)"""
        col = getattr(scene, "col", None)
        mem, v = self.mem, self.v
        sub = mem["subdivisions"]
        fixed = (sub[0] * sub[1] * sub[2] * v["sizeof(StaticLookup)"] + (col.polys if col else 0) +
                 mem["dyna_nodes"] * v["sizeof(SSNode)"] + mem["dyna_polys"] * v["sizeof(CollisionPoly)"] +
                 mem["dyna_verts"] * v["sizeof(Vec3s)"] + v["sizeof(CollisionContext)"])
        most = (mem["collision_mem"] - fixed) // v["sizeof(SSNode)"]
        if not col:
            return 0, most
        lo, hi = col.bounds
        length = [max(float(int((hi[k] - lo[k]) / sub[k]) + 1), v["BGCHECK_SUBDIV_MIN"]) for k in range(3)]
        over = v["BGCHECK_SUBDIV_OVERLAP"]
        count = 0
        for pts, _, _ in col.triangles:
            cells = 1
            for k in range(3):
                a = min(p[k] for p in pts) - over - lo[k]
                b = max(p[k] for p in pts) + over - lo[k]
                cells *= min(sub[k] - 1, max(0, int(b // length[k]))) - min(sub[k] - 1, max(0, int(a // length[k]))) + 1
            count += cells
        return count, most

    def scene(self, i, sc):
        rt, mem = self.ctx.runtime, self.mem
        out = {"path": f"/scenes/{i}", "name": sc.name}
        files = sc.files
        pairs = [(files.get(a, 0) + files.get(b, 0), [a, b]) for (a, b), _ in sc.door_ids]
        buffer, which = max([(size, [k]) for k, size in files.items()] + pairs, default=(0, []))
        out["scene_file"] = sc.file_size
        out["room_buffer"] = {"used": buffer, "rooms": which}
        left = self.heap_left(sc.file_size, buffer)
        out["heap_left"] = left
        out["rooms_count"] = self.check("rooms", reading(len(sc.rooms) + len(sc.bad), ROOMS_MAX))
        out["spawns"] = self.check("spawns", reading(len(sc.spawns), rt.value("MOD_MAKER_SPAWNS")))
        out["exits"] = self.check("exits", reading(len(sc.exits), EXITS_MAX))
        out["doors"] = self.check("doors", reading(len(sc.door_ids), DOORS_MAX))
        nodes, most = self.nodes(sc)
        col = getattr(sc, "col", None)
        verts = col.vertices if col else 0
        out["collision_nodes"] = self.check("collision_nodes", reading(nodes, most, polys=col.polys if col else 0))
        out["collision_verts"] = self.check("collision_verts", reading(verts, VERTS_MAX))
        keep = mem.get("object_space")
        fixed = a16(self.objects.get("GAMEPLAY_KEEP", 0)) + a16(self.objects.get(LINK_OBJECT, 0))
        if sc.kind == "dungeon":
            fixed += a16(self.objects.get("GAMEPLAY_DANGEON_KEEP", 0))
        base = self.baseline()
        empty = base + sum(self.actor_bytes([rt.actor(CLOCK_ACTOR)] + self.burst))
        slots_empty = 2 + (sc.kind == "dungeon") + 1
        own, objects = {}, {}
        for r in sc.rooms:
            overlays, instances = self.actor_bytes(self.room_actors(sc, r) + self.burst)
            own[r.index] = (overlays, instances)
            objects[r.index] = self.room_objects(sc, r)
        names = {r.index: r.name for r in sc.rooms}
        halls = [(w.a.index, w.b.index) for w in getattr(sc, "ways", []) if w.kind == HALL]
        listed = {r.index for r in sc.rooms if r.object_ids}
        joins = [tuple(pair) for pair, _ in sc.door_ids] + [(w.a.index, w.b.index) for w in getattr(sc, "ways", [])]

        def kept_from(k):
            """The rooms whose object list a room with none of its own may still hold: those Link reaches it from,
            through rooms with none of their own"""
            if k in listed:
                return []
            seen, todo, out = {k}, [k], []
            while todo:
                here = todo.pop()
                for pair in joins:
                    if here not in pair:
                        continue
                    for o in pair:
                        if o in seen or o not in objects:
                            continue
                        seen.add(o)
                        (out if o in listed else todo).append(o)
            return sorted(out)
        rooms = []
        for r in sc.rooms:
            with at("rooms", r.index):
                overlays, instances = own[r.index]
                used = base + overlays + instances
                room = {"path": f"/scenes/{i}/rooms/{r.index}", "name": r.name, "file": files.get(r.index),
                        "actors": len(self.room_actors(sc, r)), "overlays": overlays, "instances": instances}
                room["heap"] = self.check("heap", reading(used, left, empty=empty))
                # Through a door: both rooms' actors (each kind's overlay once)
                worst = used
                for pair, _ in sc.door_ids:
                    if r.index in pair:
                        other = [k for k in pair if k != r.index]
                        ids = self.room_actors(sc, r) + sum((self.room_actors(sc, o) for o in sc.rooms
                                                             if o.index in other), [])
                        worst = max(worst, base + sum(self.actor_bytes(ids + self.burst)))
                room["heap_door"] = self.check("heap_door", reading(worst, left, empty=empty))
                # Its own objects, or with a hall's other room's (HALL), whichever is more; a room with no object
                # list of its own keeps the list of the room Link came from (its header has no object list command)
                held = [(objects[r.index], None)] + [
                    ({**objects[r.index], **objects[o]}, ("hall", names[o])) for pair in halls if r.index in pair
                    for o in pair if o != r.index and o in objects] + [
                    ({**objects[r.index], **objects[o]}, ("kept", names[o])) for o in kept_from(r.index)]
                most, why = max(((sum(h.values()), why) for h, why in held), key=lambda x: x[0])
                slots, why_slots = max(((len(h), why) for h, why in held), key=lambda x: x[0])
                room["objects"] = self.check("objects", reading(
                    fixed + most + self.get_item, keep, empty=fixed + self.get_item,
                    **({why[0]: why[1]} if why else {})), held_words(why))
                room["object_slots"] = self.check("object_slots", reading(
                    slots_empty + slots, self.v["OBJECT_SLOTS"], empty=slots_empty,
                    **({why_slots[0]: why_slots[1]} if why_slots else {})), held_words(why_slots))
                rooms.append(room)
        out["rooms"] = rooms
        return out


def measure(ctx):
    """The project's readings (the module's notes), its warnings and errors kept as the check's"""
    rt = ctx.runtime
    if not rt.m.get("actor_sizes") or not rt.m.get("memory"):
        warn("the meter: this runtime's manifest has no memory numbers (an older runtime: build it again)",
             code="meter.runtime-old")
        return {}
    m = Meter(ctx)
    out = {"warn_share": WARN}
    keep, cycle = ctx.flag_counts
    with at("flags"):
        out["flags_kept"] = m.check("flags", reading(keep, rt.value("MOD_MAKER_FLAGS_KEEP")))
        out["flags_cycle"] = m.check("flags", reading(cycle, rt.value("MOD_MAKER_FLAGS_CYCLE")))
    with at("items"):
        out["items"] = m.check("items", reading(len(getattr(ctx, "item_slots", None) and
                                                    set(ctx.item_slots.values()) or ()),
                                                rt.value("MOD_MAKER_ITEM_SLOTS") if rt.has("MOD_MAKER_ITEM_SLOTS")
                                                else 0))
    with at("text"):
        out["messages"] = m.check("messages", reading(len(ctx.text.names), ctx.text.max))
        widest = max(((px / most if most else 0, px, most, name) for name, (px, most) in ctx.text.widest.items()),
                     default=None)
        if widest:
            out["widest_line"] = reading(widest[1], widest[2], path="/".join([""] + [
                str(k) for k in ctx.text.paths.get(widest[3], [])]))
    with at("scenes"):
        out["scenes_count"] = m.check("scenes", reading(len(ctx.scene_numbers), rt.value("MOD_MAKER_SCENES")))
    out["scenes"] = []
    for i, sc in sorted(getattr(ctx, "scenes_seen", {}).items()):
        with at("scenes", i):
            out["scenes"].append(m.scene(i, sc))
    return out


def table(measures):
    """The meter as lines of text (makerkit check --meter)"""
    def r(x):
        return f"{x['used']}/{x['limit']} ({x['used'] / x['limit']:.0%})" if x and x.get("limit") else "-"
    lines = [f"project: flags {r(measures.get('flags_kept'))} kept, {r(measures.get('flags_cycle'))} cycle; items "
             f"{r(measures.get('items'))}; messages {r(measures.get('messages'))}; widest line "
             f"{r(measures.get('widest_line'))}; scenes {r(measures.get('scenes_count'))}"]
    for s in measures.get("scenes", []):
        lines.append(f"scene {s['name']}: file {s['scene_file']}, room buffer {s['room_buffer']['used']} (rooms "
                     f"{s['room_buffer']['rooms']}), heap left {s['heap_left']}, collision nodes "
                     f"{r(s['collision_nodes'])}, verts {r(s['collision_verts'])}, spawns {r(s['spawns'])}, exits "
                     f"{r(s['exits'])}, doors {r(s['doors'])}")
        for room in s["rooms"]:
            lines.append(f"  room {room['name']}: file {room['file']}, {room['actors']} actors (overlays "
                         f"{room['overlays']}, instances {room['instances']}); heap {r(room['heap'])}, through a door "
                         f"{r(room['heap_door'])}; objects {r(room['objects'])}, slots {r(room['object_slots'])}")
    return "\n".join(lines)
