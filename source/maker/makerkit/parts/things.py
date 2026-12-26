"""
The things part (the runtime's En_Maker_Thing, maker/runtime/parts/things.py): a room's
  {"kind": "thing", "pos": [x, y, z], "yaw": 0, "color": [r, g, b], "scale": 1.0,
   "motion": "still" | "spin" | "bob" | "circle" | "float" | "slide" | "lift" | "rock" | "face", "speed": n,
   "radius": n, "start": 0.0,
   "touch": "none" | "heal" | "hurt" | "rupees" | "flag", "amount": n, "flag": FLAG, "once": false, "need": FLAG}
as a record of MOD_MAKER_TABLE_THINGS (ModMakerThingRec), the actor's params its index. A heal or hurt's amount is
health (16 a heart), a rupees' rupees; "flag" sets its flag when touched (a pressure pad, a token); "once" takes it
away for good once touched (its flag set: a pickup); "need" shows it only while that flag is set.
It's a diamond, or any of the game's models ("model" and "model_look": models.py), which may also be
   "stretch": [wide, tall, deep], "lean": [forward, sideways] in degrees, "shadow": false, "raise": n (over the floor),
   "solid": "none" | "round" | "box",            Link kept off it, or its whole box (he stands on it and rides it)
   "hit": "none" | "break" | "flag", "hits": n, "drop": "heart"...     what striking it does: it breaks and leaves its
                                                 drop (its flag, if it has one, set), or sets its flag, after n hits
Motions: spin turns it (speed: binary angle a frame), bob moves it up and down (radius each way), circle round its spot,
float bobs and turns it, slide goes back and forth the way it faces (radius each way), lift up from its spot (radius
high) and down, rock from side to side (radius degrees), face turns it to Link; "start" (0 to 1) is where in its motion
it begins, so two needn't be in step.
"""

import struct

from ..base import need
from . import models, puzzles

MOTIONS = {"still": 0, "spin": 1, "bob": 2, "circle": 3, "float": 4, "slide": 5, "lift": 6, "rock": 7, "face": 8}
SPEEDS = {"float": 0x300, "slide": 0x180, "lift": 0x180, "rock": 0x300, "face": 0x400}  # (the newer motions' own)
RADII = {"float": 8, "slide": 100, "lift": 100, "rock": 8}
TOUCHES = {"none": 0, "heal": 1, "hurt": 2, "rupees": 3, "flag": 4}
SOLIDS = {"none": 0, "round": 1, "box": 2}
HITS = {"none": 0, "break": 1, "flag": 2}
DROPS = ["nothing"] + [k for k in puzzles.PICKUPS if k not in puzzles.KEY_PICKUPS + ("heart_piece",)]
NO_DROP = 0xFF
MODEL_KEYS = ("model_look", "stretch", "lean", "solid", "hit", "hits", "drop")
FARTHEST = 32767


def prepare(ctx):
    ctx.declare("MOD_MAKER_TABLE_THINGS", "ModMakerThingRec")
    ctx.kinds["thing"] = put_thing


def numbers(item, key, default, n, lo, hi, where, what):
    v = item.get(key, default)
    need(isinstance(v, (list, tuple)) and len(v) == n and
         all(isinstance(x, (int, float)) and not isinstance(x, bool) and lo <= x <= hi for x in v),
         f"{where}: {what}, each {lo} to {hi}", key)
    return v


def choice(item, key, options, where, what):
    v = item.get(key, next(iter(options)))
    need(v in options, f"{where}: {what} is one of {', '.join(options)}", key)
    return v


def up_of(rt, item):
    """How far over its spot a thing with a model stands (models.lift), before its own raise"""
    m = rt.model(item.get("model")) if rt is not None and isinstance(item.get("model"), str) else None
    stretch = item.get("stretch") or (1, 1, 1)
    return models.lift(m, float(item.get("scale", 1.0)), float(stretch[1])) if m else 0


def put_thing(ctx, item, where):
    motion = choice(item, "motion", MOTIONS, where, "a thing's motion")
    touch = choice(item, "touch", TOUCHES, where, "a thing's touch")
    solid = choice(item, "solid", SOLIDS, where, "what of it is solid")
    hit = choice(item, "hit", HITS, where, "what striking it does")
    drop = choice(item, "drop", DROPS, where, "what it leaves as it breaks")
    color = list(item.get("color", [255, 255, 255]))
    need(len(color) == 3 and all(0 <= int(c) <= 255 for c in color), f"{where}: a colour is [red, green, blue]",
         "color")
    scale = int(round(float(item.get("scale", 1.0)) * 100))
    need(2 <= scale <= 1000, f"{where}: a thing's scale is 0.02 to 10", "scale")
    once = bool(item.get("once"))
    if touch == "flag" or hit == "flag" or once:
        need(item.get("flag") is not None, f"{where}: a thing that sets a flag (touch or hit \"flag\", or \"once\") "
                                           "names it", "flag")
    shape, model, obj, entry = 0, 0, 0, {}
    if item.get("model") is not None:
        shape = 1
        model, _, obj, entry = models.put_model(ctx, item, where)
    else:
        for key in MODEL_KEYS:
            need(key not in item, f"{where}: only a thing with a \"model\" has a \"{key}\"", key, "model-needed")
    speed = int(item.get("speed", SPEEDS.get(motion, 0)))
    radius = int(item.get("radius", RADII.get(motion, 0)))
    for key, v in (("speed", speed), ("radius", radius)):
        need(-FARTHEST <= v <= FARTHEST, f"{where}: its {key} is at most {FARTHEST}", key)
    stretch = numbers(item, "stretch", (1, 1, 1), 3, 0.1, 10, where, "its stretch is [wide, tall, deep]")
    lean = numbers(item, "lean", (0, 0), 2, -180, 180, where, "its lean is [forward, sideways] in degrees")
    hits = int(item.get("hits", 1))
    need(1 <= hits <= 100, f"{where}: it takes 1 to 100 hits", "hits")
    start = float(item.get("start", 0))
    need(0 <= start <= 1, f"{where}: where its motion starts is 0 to 1", "start")
    rec = struct.pack(">BBBB4Bhhhh", shape, MOTIONS[motion], TOUCHES[touch], 1 if once else 0, *(int(c) for c in color),
                      255, scale, speed, radius, int(item.get("amount", 0)))
    rec += ctx.flag_bytes(item.get("flag"), where, "flag") + ctx.flag_bytes(item.get("need"), where, "need")
    rec += struct.pack(">H6B3h2H", model, SOLIDS[solid], HITS[hit], hits,
                       NO_DROP if drop == "nothing" else ctx.runtime.value(puzzles.PICKUPS[drop]),
                       0 if item.get("shadow", True) else 1, int(start * 256) & 0xFF,
                       *(int(round(v * 100)) for v in stretch),
                       *(int(round(v * 65536 / 360)) & 0xFFFF for v in lean))
    index = ctx.record("MOD_MAKER_TABLE_THINGS", rec)
    raised = item.get("raise", 0)
    need(isinstance(raised, (int, float)) and not isinstance(raised, bool) and -FARTHEST <= raised <= FARTHEST,
         f"{where}: how high it's raised is a number", "raise")
    entry = dict(entry, up=raised + up_of(ctx.runtime, item))
    return ctx.runtime.actor("ACTOR_EN_MAKER_THING"), index, obj, entry
