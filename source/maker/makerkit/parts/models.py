"""
The models part: any of the game's models as a thing's shape or a person's look (the runtime's catalog of them,
maker/runtime/parts/models.py, in its manifest; drawn by maker/runtime/src/kit/maker_model.inc.c). A thing or a person
names one by its catalog id, and says how it looks:
  "model": "an1/gAnju1Skel",
  "model_look": {"anim": "Wait with tray",      which of its animations, by name (its first by default; Link's bodies:
                                                one of the animation library's, "stand_empty_handed")
                 "speed": 1.0, "play": "loop" | "once" | "hold", "frame": 0,
                 "faces": ["Eye open", ...],    a face for each of its places for one (its first by default)
                 "paints": [[r, g, b], null],   a colour for each of the parts its actor colours (its own by default)
                 "tint": [r, g, b], "wash": 0.4,    the whole of it washed with a colour, 0 (none) to 1
                 "talk": "Look up relieved"}    a person's: its animation while they talk (none: it carries on)
as a record of MOD_MAKER_TABLE_MODELS (ModMakerModelRec), one for all that look the same. The object it's in goes in
its room's object list, so the meter counts it.

One of Ocarina of Time's ("oot:tr/gKotakeSkel": oot.py's list) is asked for in the same words. Its object is one of the
project's own, packed from the maker's Ocarina ROM and never in what's shared (ootpack.py); its Links move by Majora's
Mask's Link's animations where it has the same one, and by Ocarina's own, packed with them, where it hasn't.
"""

import struct

from .. import gfxread, oot
from ..base import at, need

KINDS = {"list": 0, "skel": 1, "flex": 2, "lod": 3, "player": 4, "skin": 5}
PLAYS = {"loop": 0, "once": 1, "hold": 2}
LOOK_KEYS = ("anim", "speed", "play", "frame", "faces", "paints", "tint", "wash", "talk")
PLAYER_IDLE = "stand_empty_handed"
FIRST_SEGMENT = 8
OWN = "own"  # (an animation of Ocarina's Link's that Majora's hasn't got: packed with him)


def prepare(ctx):
    if ctx.runtime.has("MOD_MAKER_TABLE_MODELS"):
        ctx.declare("MOD_MAKER_TABLE_MODELS", "ModMakerModelRec")
    ctx.models = {}  # A record's bytes -> its index


def model_of(ctx, item, where):
    """The catalog's entry for an item's "model\""""
    need(ctx.runtime.has("MOD_MAKER_TABLE_MODELS"), f"{where}: this runtime draws none of the game's models (build it "
                                                    "again)", "model", "runtime-old")
    entry = ctx.runtime.model(item.get("model"))
    need(entry is not None, f"{where}: the game has no model called {item.get('model')!r}", "model", "model-unknown")
    return entry


def animation(ctx, entry, name, where, key):
    """(address, frames, the other file it's in or None) of one of a model's animations by name (None: its first), or
    (0, 1, None) for one with none"""
    anims = entry.get("anims")
    if anims == "link":
        entry = ctx.runtime.animation("link", name or PLAYER_IDLE)
        need(entry is not None, f"{where}: Link has no animation called {name!r}", key, "anim-unknown")
        return entry["addr"], entry["frames"], None
    if name is None and not anims:
        return 0, 1, None
    got = anims[0] if name is None else next((a for a in anims or [] if a[0] == name), None)
    need(got is not None, f"{where}: {entry['name']} has no animation called {name!r}" +
         (f" (it has {', '.join(a[0] for a in anims)})" if anims else ""), key, "anim-unknown")
    if entry["kind"] == "player" and got[3]:
        return (*link_animation(ctx, got), None)
    if entry["kind"] == "player":  # (Ocarina's alone: in his object, by its header's place)
        return got[1], got[2], OWN
    return got[1], got[2], got[3] if len(got) > 3 else None


def link_animation(ctx, anim):
    """(address, frames) of one of Ocarina's Links' animations: Majora's Mask's own Link has it by the same symbol"""
    entry = next((entry for entry in ctx.runtime.animations_of("link") if entry.get("symbol") == anim[3]), None)
    need(entry is not None, f"internal: Majora's Mask has no {anim[3]}")
    return entry["addr"], entry["frames"]


def acted(entry, moved, address, file):
    """Where the runtime reads one of a model's animations (animation()'s address and file), its object the game's or
    the project's (`moved`: ootpack.py's Piece)"""
    if moved is None or not address or (entry["kind"] == "player" and file != OWN):
        return address
    return moved.at(address, None if file == OWN else file)


def colour(value, where, key):
    need(isinstance(value, (list, tuple)) and len(value) == 3 and
         all(isinstance(c, (int, float)) and 0 <= c <= 255 for c in value), f"{where}: a colour is [red, green, blue]",
         key, "color")
    return [int(c) for c in value]


def put_model(ctx, item, where):
    """A model's record: (its index, its catalog entry, its object, what an entry of the room's list says of it)"""
    rt = ctx.runtime
    entry = model_of(ctx, item, where)
    look = item.get("model_look") or {}
    need(isinstance(look, dict), f"{where}: how its model looks is {{\"anim\": ..., \"faces\": [...], ...}}",
         "model_look")
    with at("model_look"):
        unknown = sorted(set(look) - set(LOOK_KEYS))
        need(not unknown, f"{where}: how its model looks has no {', '.join(unknown)}", unknown[0] if unknown else None)
    name, moved = entry["object"], None
    if oot.is_one(item["model"]):
        name, moved = ctx.objects.of(item["model"], where)
    with at("model_look"):
        rec = pack(ctx, entry, look, where, name, moved)
    index = ctx.models.get(rec)
    if index is None:
        index = ctx.models[rec] = ctx.record("MOD_MAKER_TABLE_MODELS", rec)
    obj = rt.object(name)
    if moved is not None:
        return index, entry, obj, {}
    more = [entry["from"]] if entry.get("from") else []
    if entry["object"] in ("GAMEPLAY_FIELD_KEEP", "GAMEPLAY_DANGEON_KEEP") and ctx.room is not None and \
            (entry["object"] == "GAMEPLAY_DANGEON_KEEP") != (ctx.scene.kind == "dungeon"):
        more.append(entry["object"])  # (the other kind of scene's keep: an object like any other here)
    return index, entry, obj, {"objects": more} if more else {}


def lift(entry, scale=1.0, tall=1.0):
    """How far a model is raised to stand on the spot it's put at (a chandelier's origin is its top, a hat's its
    middle). One drawn from its feet, or with roots a little under them, stands as it is"""
    low, high = entry["box"][1], entry["box"][4]
    if -0.2 * (high - low) - 1 <= low <= 0.1 * (high - low) + 1:
        return 0
    return round(-low * scale * tall)


def pack(ctx, entry, look, where, obj, moved=None):
    """A model's record, in the object called `obj`: its own, or the project's (`moved`: ootpack.py's Piece, which says
    where each address went)"""
    rt = ctx.runtime

    def went(address, file=None):
        return moved.at(address, file) if moved is not None and address else address
    other = "from" in entry  # (its animations are in another object)
    lists, segments = rt.value("MAKER_MODEL_LISTS_MAX"), rt.value("MAKER_MODEL_SEGMENTS")
    play = look.get("play", "loop")
    need(play in PLAYS, f"{where}: its animation plays one of {', '.join(PLAYS)}", "play")
    anim, frames, file = animation(ctx, entry, look.get("anim"), where, "anim")
    talk = 0
    if look.get("talk"):
        got, _, its = animation(ctx, entry, look["talk"], where, "talk")
        talk = acted(entry, moved, got, its)
    speed = round(float(look.get("speed", 1.0)) * 100)
    need(0 <= speed <= 1000, f"{where}: its animation's speed is 0 to 10", "speed")
    frame = int(look.get("frame", 0))
    need(0 <= frame < 0x7FFF, f"{where}: its animation's frame is 0 or more", "frame")
    face = [0] * segments
    chosen = look.get("faces") or []
    need(isinstance(chosen, list), f"{where}: its faces are a list", "faces")
    for k, (segment, faces) in enumerate(entry.get("faces") or []):
        name = chosen[k] if k < len(chosen) else None
        got = faces[0] if name is None else next((f for f in faces if f[0] == name), None)
        need(got is not None, f"{where}: {entry['name']} has no face called {name!r} there", ["faces", k],
             "face-unknown")
        face[segment - FIRST_SEGMENT] = went(*got[1:])
    paint, shade = [bytes(4)] * (1 + segments), bytes(4)
    given = look.get("paints") or []
    need(isinstance(given, list), f"{where}: its colours are a list", "paints")
    for k, (segment, bits, own, *its) in enumerate(entry.get("paints") or []):
        c = given[k] if k < len(given) and given[k] is not None else None
        place = 0 if segment == 0 else 1 + segment - FIRST_SEGMENT
        if 0 <= place <= segments:
            paint[place] = bytes(colour(own if c is None else c, where, ["paints", k]) + [bits])
            if its and c is None:  # (its own colour, and the shade the game has with it: one for all it has it with)
                shade = bytes([*its[0], shade[3] | 1 << place])
    tint = colour(look.get("tint", [255, 255, 255]), where, "tint")
    wash = float(look.get("wash", 0.5 if "tint" in look else 0))
    need(0 <= wash <= 1, f"{where}: how much it's washed with its colour is 0 (none) to 1 (all)", "wash")
    ats = [went(a) for a in entry["at"]]
    need(len(ats) <= lists, f"internal: a model of {len(ats)} lists")
    box = [max(-32767, min(32767, int(round(v)))) for v in entry["box"]]
    turn = [int(round(a * 65536 / 360)) & 0xFFFF for a in entry.get("tilt") or (0, 0, 0)]
    rec = struct.pack(">hh4BHBB", rt.object(obj), rt.object(entry["from"]) if other and moved is None else 0,
                      KINDS[entry["kind"]], len(ats) if entry["kind"] == "list" else 1,
                      (entry.get("empty", 0) >> FIRST_SEGMENT) & 0xFF, (entry.get("still", 0) >> FIRST_SEGMENT) & 0xFF,
                      entry.get("see", 0), PLAYS[play], round(wash * 255))
    rec += struct.pack(f">{lists}I", *ats, *[0] * (lists - len(ats)))
    rec += struct.pack(">IIhh", acted(entry, moved, anim, file), talk, speed, frame if frames <= 0 else min(frame, frames - 1))
    rec += struct.pack(f">{segments}I", *face) + b"".join(paint) + bytes(tint + [entry.get("setup", gfxread.USUAL)])
    segment, limb, over, moves = entry.get("moves") or (0, entry.get("limb", 0), 0, ())
    given = 0
    if moves:  # (ModMakerModelMoves: once in the pool, whoever has it)
        said = struct.pack(">4B", len(moves), segment, over, 0) + b"".join(
            struct.pack(">6h", *v, *[0] * (6 - len(v))) for v in moves)
        given = ctx.models.get(said) or ctx.pool.add(said)
        ctx.models[said] = given
    rec += struct.pack(">ff3H6h", entry["scale"], entry.get("root", 1.0), *turn, *box)
    rec += struct.pack(">BBI", entry.get("matrices", 0), limb, given) + shade + bytes([entry.get("alpha", 255), 0, 0, 0])
    return rec
