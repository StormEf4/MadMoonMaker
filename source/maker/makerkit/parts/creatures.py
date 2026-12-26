"""
The creatures part (the runtime's En_Maker_Creature, maker/runtime/parts/creatures.py): an enemy drawn as any model of
either game's. A room's
  {"kind": "creature", "pos": [x, y, z], "yaw": 0, "creature": "stalfos"}
is a ready-made one (makerkit/fighters.py: Ocarina of Time's enemies and the maker's), or one of the project's own:
  "creatures": {"guard": {"creature": "stalfos", "health": 20, "speed": 5},
                "imp": {"look": {"model": "oot:kw1/gKokiriGirlSkel", "poses": {"walk": "Run"}}, "cards": ["rush"]}}
and any of these on the item or in "creatures" goes over what it starts from:
- look: its body, scale its size (1: its own, 0.1 to 5), tough what hurts it (parts/fight.py);
- health: how much it takes (the Kokiri Sword's slash is 1, a jump attack 2: 1 to 200);
- idle: what it does until it notices Link: "stand", "wander" (within "roam" of where it was put), "buried" or "patrol":
  its beat, from its place to each point of its "path" (rooms.py) and back the way it came, or "round": true, on to its
  place from the last; notice how far off it sees him;
- catches: a guard, which doesn't fight: it sees Link (before it, or by it) and he's back where he came into the scene;
- move: how it goes once it has: "chase", "circle", "keep" (its distance), "flee" or "stay"; speed how fast (units a
  frame); hops, along in hops; steady, a blow doesn't stop what it's doing;
- cards: its attacks, up to 4 (parts/fight.py's cards), one now and then ("pause" frames between them) by their weights
  and how far off Link is ("near", "far"); touch the damage of bumping into it (16 a heart);
- drop: what it leaves (DROPS); bursts, it goes up in an explosion; lens, seen only with the Lens of Truth;
- flag: set as it's beaten, and it's gone for good (or for the cycle: a project flag's own kind).
"""

import struct

from ..base import at, need
from . import fight

HEALTH, PAUSE, NOTICE, ROAM = (4, 1, 200), (40, 5, 200), (400, 50, 2000), (200, 40, 800)  # (default, least, most)
SPEED, TOUCH, SCALE = (3, 0, 12), (8, 0, 80), (1, 0.1, 5)
CARDS_MAX = 4  # CREATURE_CARDS
IDLES = {"stand": "CREATURE_IDLE_STAND", "wander": "CREATURE_IDLE_WANDER", "buried": "CREATURE_IDLE_BURIED",
         "patrol": "CREATURE_IDLE_PATROL"}
FLAGS = {"lens": "CREATURE_LENS", "hops": "CREATURE_HOPS", "steady": "CREATURE_STEADY", "bursts": "CREATURE_BURSTS",
         "catches": "CREATURE_CATCHES"}
# What it leaves: a row of the game's own table of enemies' drops (z_en_item00.c's sDropTable: sixteen things a row)
DROPS = {"nothing": -1, "a_bit_of_everything": 0x00, "hearts": 0x70, "rupees": 0x90, "arrows": 0xA0, "bombs": 0xB0,
         "magic": 0xD0, "sticks_and_nuts": 0xE0}
KEYS = ("kind", "pos", "yaw", "half_days", "creature", "look", "scale", "tough", "health", "idle", "roam", "notice",
        "move", "speed", "cards", "pause", "touch", "drop", "flag", "path", "round", *FLAGS)


def tables(S):
    """The editor's creature view: each number's range, and its menus"""
    return {"health": list(HEALTH), "pause": list(PAUSE), "notice": list(NOTICE), "roam": list(ROAM),
            "speed": list(SPEED), "touch": list(TOUCH), "scale": list(SCALE), "cards_max": CARDS_MAX,
            "idles": list(IDLES), "drops": list(DROPS), "flags": list(FLAGS)}


def prepare(ctx):
    if not ctx.runtime.has("MOD_MAKER_TABLE_CREATURES"):
        return
    ctx.declare("MOD_MAKER_TABLE_CREATURES", "ModMakerCreatureRec")
    ctx.kinds["creature"] = put_creature
    ctx.creatures = {}  # A creature's record's bytes -> its index
    own = ctx.project.get("creatures") or {}
    need(isinstance(own, dict), "the project's \"creatures\" are {name: creature}", "creatures", "creatures-form")


def record(ctx, value, where):
    """A creature's record: (its index, its body)"""
    rt = ctx.runtime
    name = value if isinstance(value, str) else value.get("creature") if isinstance(value, dict) else None
    own = ctx.project.get("creatures") or {}
    need(isinstance(value, (str, dict)), f"{where}: a creature is a name, or {{\"look\": ..., ...}}")
    need(name is None or isinstance(name, dict) or name in own or name in fight.FIGHTERS,
         f"{where}: there's no creature called {name!r}", None if isinstance(value, str) else "creature",
         "creature-unknown")
    c = fight.creature_of(ctx.project, value)
    unknown = sorted(set(c) - set(KEYS))
    need(not unknown, f"{where}: a creature has no {', '.join(unknown)}", unknown[0] if unknown else None)
    need(c.get("look") is not None, f"{where}: a creature needs a body: a ready-made one (\"creature\"), or its own "
                                    "\"look\"", "look", "creature-bodiless")
    body = fight.Body(ctx, c["look"], where)
    objects = list(body.extra.get("objects") or [])
    tough = fight.tough_of(ctx, c, c["look"], where)
    scale = fight.amount(c.get("scale"), SCALE, where, "size", "scale")
    cards = c.get("cards")
    cards = [] if cards is None else cards
    need(isinstance(cards, list) and len(cards) <= CARDS_MAX, f"{where}: a creature has at most {CARDS_MAX} attacks",
         "cards")
    first, _ = fight.deal(ctx, cards, where, body, objects) if cards else (0, 0)
    idle, move = c.get("idle", "stand"), c.get("move", "chase")
    need(idle in IDLES, f"{where}: until it sees Link it does one of {', '.join(IDLES)}", "idle")
    need(move in fight.MOVES, f"{where}: how it moves is one of {', '.join(fight.MOVES)}", "move")
    drop = c.get("drop", "a_bit_of_everything")
    need(drop in DROPS, f"{where}: what it leaves is one of {', '.join(DROPS)}", "drop")
    flags = sum(rt.value(v) for k, v in FLAGS.items() if c.get(k))
    size = round(scale * body.spec.get("size", 1) * 100)

    def n(key, limits, what):
        return fight.amount(c.get(key), limits, where, what, key)
    rec = struct.pack(">HhhBBhhhBBHBB", body.index, max(1, min(0x7FFF, size)), int(n("health", HEALTH, "health")),
                      rt.value(IDLES[idle]), rt.value(fight.MOVES[move]), round(n("speed", SPEED, "speed") * 10),
                      int(n("notice", NOTICE, "sight")), int(n("roam", ROAM, "wandering")),
                      int(n("pause", PAUSE, "pause")), len(cards), first or 0, int(n("touch", TOUCH, "touch")), flags)
    rec += tough + struct.pack(">h", DROPS[drop]) + ctx.flag_bytes(c.get("flag"), f"{where}'s flag", "flag")
    path = rt.value("CREATURE_NO_PATH")
    if idle == "patrol":
        need("path" in c, f"{where}: it walks a beat, and has none: the points it goes to", "path", "path-form")
        path = ctx.scene.path_number(c["path"], where)
    rec += struct.pack(">HB", path, 1 if c.get("round") else 0)
    index = ctx.creatures.get(rec)
    if index is None:
        index = ctx.creatures[rec] = ctx.record("MOD_MAKER_TABLE_CREATURES", rec)
    body.extra = {"objects": list(dict.fromkeys(objects))} if objects else {}
    return index, body


def put_creature(ctx, item, where):
    where = f"{where}'s creature"
    index, body = record(ctx, item, where)
    if ctx.room is not None:  # (it's what clears its room: an event or a chest may wait for that)
        ctx.puzzles_enemies.setdefault((ctx.scene.name, ctx.room.index), []).append("creature")
    return ctx.runtime.actor("ACTOR_EN_MAKER_CREATURE"), index, body.obj, body.extra
