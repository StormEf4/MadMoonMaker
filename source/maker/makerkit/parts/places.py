"""
The places part (the core's: the kit's scene additions table, mod_place.h): the project's changes to the game's own
rooms, each a line of the place module registered for its scene as Link enters it (ModMakerPlaceRec).
  {"what": "door", "scene": "SCENE_CLOCKTOWER", "room": 0, "pos": [x, y, z], "yaw": 157,
   "to": {"scene": "hall", "spawn": 0}, "way_back": true}            a door out of the game's room into the project
  {"what": "add", "scene": "SCENE_X", "room": 0, "put": {"kind": ..., "pos": [...], ...}}   something put in
  {"what": "skip", "scene": "SCENE_X", "room": 0, "actor": "ACTOR_X", "pos": [...]}           an entry left out
  {"what": "exit", "scene": "SCENE_X", "exit": n, "to": {...}}        one of the scene's exits sent elsewhere
  {"what": "grotto", "scene": "SCENE_X", "room": -1, "to": {...}}     its grotto holes lead into the project
Each can have "when": {"half_days": [...], "need": FLAG, "unless": FLAG, "variants": true, "any_layer": true,
"item": ITEM (there only while Link has the project's item: its id or name), "not_item": ITEM (only while it's there
for him to get)}.
A door's place is on open, flat ground (tools/kit.py room shows a room's, from your own ROM).
"""

import struct

from ..base import at, guard, need, s16

WHAT = ("add", "skip", "door", "exit", "grotto")


def prepare(ctx):
    ctx.declare("MOD_MAKER_TABLE_PLACES", "ModMakerPlaceRec")


def finish(ctx):
    doors = {}
    lines = ctx.project.get("places") or []
    per_scene = {}
    need(isinstance(lines, list), "the project's places are a list", "places", "places-form")
    for k, line in enumerate(lines):
        with guard("places", k, topic="place"):
            place(ctx, k, line, doors, per_scene)


def place(ctx, k, line, doors, per_scene):
    """Place k: a line of the place module's for its scene"""
    where = f"place {k}"
    need(isinstance(line, dict), f"{where}: a place is {{\"what\": ..., \"scene\": SCENE_X, ...}}",
         code="place-form")
    what = line.get("what")
    need(what in WHAT, f"{where}: what it does is one of {', '.join(WHAT)}", "what")
    rt = ctx.runtime
    with at("scene"):
        scene = rt.scene_id(line.get("scene", ""))
    per_scene[scene] = per_scene.get(scene, 0) + 1
    need(per_scene[scene] <= rt.value("MOD_MAKER_SCENE_LINES"),
         f"{where}: more than {rt.value('MOD_MAKER_SCENE_LINES')} places in one scene", "scene",
         "too-many-places")
    room = int(line.get("room", 0 if what in ("add", "skip", "door") else -1))
    flags = 0
    exit_index = 0
    actor = new = params = obj = 0
    pos = rot = (0, 0, 0)
    entrance = 0
    if what == "door":
        n = doors.get(scene, 0)
        need(n < rt.value("MODPLACE_EXIT_MAX"), f"{where}: more than {rt.value('MODPLACE_EXIT_MAX')} doors in "
                                                "one scene", "scene", "too-many-doors")
        doors[scene] = n + 1
        exit_index = rt.value("MODPLACE_EXIT_FIRST") + n
        pos = tuple(int(v) for v in line["pos"])
        rot = (0, int(line.get("yaw", 0)) % 360, 0)
        entrance = ctx.entrance(line.get("to"), where, "to")
        if line.get("way_back", True):
            flags |= rt.value("MODPLACE_WAY_BACK")
    elif what == "add":
        item = line.get("put")
        need(isinstance(item, dict), f"{where}: an add puts something: \"put\": {{\"kind\": ..., \"pos\": ...}}",
             "put")
        kind = item.get("kind")
        need(kind in ctx.kinds, f"{where}: kind {kind!r} is none this runtime has", ["put", "kind"], "kind-unknown")
        need(isinstance(item.get("pos"), list) and len(item["pos"]) == 3, f"{where}: its pos is [x, y, z]",
             ["put", "pos"], "pos-form")
        with at("put", topic=kind):
            actor, params, obj, *more = ctx.kinds[kind](ctx, item, where)
            params -= 0x10000 if 0x8000 <= params <= 0xFFFF else 0  # (its line's are signed)
            entry = more[0] if more else {}
            keeps = ctx.keeps()
            need(not any(entry.get("plain", {}).values()) and "turn" not in entry and
                 all(rt.object(o) in keeps for o in entry.get("objects", ())),
                 f"{where}: set up like this it can be put only in a room of the project's own scenes",
                 code="maker-scene-only")
        if obj in keeps:
            obj = 0
        x, y, z = item["pos"]
        pos = (int(x), int(y + entry.get("up", 0)), int(z))
        rot = (0, int(item.get("yaw", 0)) % 360, 0)
        if line.get("all_rooms"):
            flags |= rt.value("MODPLACE_ALL_ROOMS")
    elif what == "skip":
        need("actor" in line, f"{where}: a skip names the \"actor\" it leaves out (ACTOR_X)", "actor")
        with at("actor"):
            actor = rt.actor(line["actor"])
        pos = tuple(int(v) for v in line["pos"])
    elif what == "exit":
        exit_index = int(line["exit"])
        need(0 <= exit_index < rt.value("MODPLACE_EXIT_FIRST"), f"{where}: the scene's exit is 0 to "
                                                                f"{rt.value('MODPLACE_EXIT_FIRST') - 1}", "exit")
        entrance = ctx.entrance(line.get("to"), where, "to")
    elif what == "grotto":
        entrance = ctx.entrance(line.get("to"), where, "to")
    when = line.get("when") or {}
    cond = 0
    if when.get("variants"):
        cond |= rt.value("MODCOND_VARIANTS")
    if when.get("any_layer"):
        cond |= rt.value("MODCOND_ANY_LAYER")
    item = 0
    for key in ("item", "not_item"):
        if when.get(key) is not None:
            need(item == 0, f"{where}: a place asks for one item at most (\"item\" or \"not_item\")",
                 ["when", key])
            need(hasattr(ctx, "item_id"), f"{where}: this runtime has no items", ["when", key], "runtime-old")
            with at("when", key):
                item = ctx.item_id(when[key], where)
            cond |= rt.value(f"MODCOND_{key.upper()}")
    half = 0
    for h in when.get("half_days") or []:
        need(h in HALF_DAYS_BITS, f"{where}: a half-day is one of {', '.join(HALF_DAYS_BITS)}", ["when", "half_days"])
        half |= HALF_DAYS_BITS[h]
    rec = struct.pack(">BbBBhhhh3h3h3hHhHHHHBB", rt.value(f"MODPLACE_{what.upper()}"), room, flags, exit_index,
                      actor, new, s16(params, f"{where}'s params", "put"), obj, *pos, *rot, 0, 0, 0, entrance, scene,
                      cond, half, 0, 0, 0, 0)
    rec += ctx.flag_bytes(when.get("need"), where, ["when", "need"]) + \
        ctx.flag_bytes(when.get("unless"), where, ["when", "unless"])
    rec += struct.pack(">BB2x", item, 0)
    ctx.record("MOD_MAKER_TABLE_PLACES", rec)


# The half-days (HALFDAYBIT_*: z64actor.h), by the day and the time of it: the first day's from its dawn
HALF_DAYS_BITS = {"day1": 1 << 7, "night1": 1 << 6, "day2": 1 << 5, "night2": 1 << 4, "day3": 1 << 3,
                  "night3": 1 << 2}
