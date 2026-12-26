"""
What a boss and a creature share (the runtime's fighting kit, maker/runtime/src/kit/maker_fight.inc.c): a body, any of
the models either game has with an animation for each thing it does, and attack cards.

A body (a boss's "look", a creature's "creature") is a ready-made one's name (makerkit/fighters.py: "gohma",
"stalfos"...) or
  {"like": "gohma",                    a ready-made one to start from (none: from nothing), then its own:
   "model": "oot:sa/gSariaSkel",       any model of the catalog's ("model_look": as a thing's: its faces, colours, wash)
   "poses": {"stand": "Wait", "walk": "Walk", "attack": "Point"},     an animation for each thing it does (POSES; one it
                                       hasn't is its standing one, and its standing one is its model's first)
   "radius": 30, "height": 80,         its body, world units at its own size (its model's by default)
   "lift": 60, "dips": true, "bobs": true,     how high it floats; it comes down in its openings; up and down a little
   "parts": [["oot:...", [side, up, ahead], attack animation or null, its other or null], ...],  models beside it (2)
   "tail": [model, how many, how far apart],                          models following it, one behind the other
   "voice": "lizard"}                  its sounds: a line of fighters.VOICES (null: the maker's)
as a record of MOD_MAKER_TABLE_BODIES (ModMakerBodyRec).

What hurts it ("tough": a boss's or a creature's own, else its body's):
  {"armour": "none" | "opening" | "down" | "front",     hurt always; in its openings alone; only once it's knocked down;
                                       or not from the front, but in its openings (a shield)
   "stuns": ["bomb", "arrow"],         the weapons that knock it down (WEAPONS), whatever its armour
   "hurts": ["bomb"]}                  the only weapons that hurt it (none said: all of them)

A card is a name of the project's "cards", or one written in place: {"kind": one of KINDS, ...its numbers} (LIMITS, each
kind's own; KIND_WORDS says what each does):
  "windup" frames of tell, "recovery" frames of opening, "damage" (16 a heart), "speed" (units a frame), "range",
  "count", "hold" (frames its blow goes on), "weight" (how often it comes up, dealt at random), "near" and "far" (only
  while Link's this far, at least and at most), "element" (ELEMENTS: its colours, and fire burns, shock throws him down
  sparking), "windup_anim" and "attack_anim" (animations of its body's for this card alone);
  a grab's "grip" and "finish", a volley's "spread", the balls' "rally" (how often it strikes one back), and what a summon
  calls in: "actor" (with "params", "object"), or "creature": a creature of the maker's.
As records of MOD_MAKER_TABLE_CARDS (ModMakerCardRec), a phase's or a creature's in a row.
"""

import struct

from .. import fighters, oot
from ..base import at, guard, need, warn
from . import models

FIGHTERS, VOICES, POSES = fighters.FIGHTERS, fighters.VOICES, fighters.POSES
NONE = 0xFFFF  # MAKER_BODY_NONE
FLAME = "flame"  # The kit's stand-in: no model
BODY_KEYS = ("like", "model", "model_look", "poses", "radius", "height", "lift", "dips", "bobs", "parts", "tail",
             "voice", "size")
TOUGH_KEYS = ("armour", "stuns", "hurts")
PARTS_MAX = 2
RADIUS, HEIGHT, LIFT = (30, 5, 300), (70, 10, 600), (0, 0, 400)  # (default, least, most)
TAIL_MAX = 12  # MAKER_BODY_TAIL_MAX

KINDS = {"charge": "CHARGE", "slam": "SLAM", "volley": "VOLLEY", "summon": "SUMMON", "grab": "GRAB", "swipe": "SWIPE",
         "spin": "SPIN", "beam": "BEAM", "breath": "BREATH", "rain": "RAIN", "burrow": "BURROW", "orbs": "ORBS",
         "vanish": "VANISH", "rest": "REST"}
FINISHES = {"throw": "MAKER_FINISH_THROW", "crush": "MAKER_FINISH_CRUSH"}
SPREADS = {"stream": "MAKER_SPREAD_STREAM", "fan": "MAKER_SPREAD_FAN", "ring": "MAKER_SPREAD_RING"}
ELEMENTS = ("plain", "fire", "ice", "shock", "light", "dark", "poison", "water")
WEAPONS = ("blade", "arrow", "fire", "ice", "light", "bomb", "nut", "hookshot", "goron", "zora", "deku", "other")
ARMOURS = ("none", "opening", "down", "front")
MOVES = {"chase": "MOD_STEER_CHASE", "circle": "MOD_STEER_CIRCLE", "keep": "MOD_STEER_KEEP_RANGE",
         "flee": "MOD_STEER_FLEE", "stay": "MOD_STEER_STAND"}
# Each kind's numbers: (default, least, most); speed in units a frame (the runtime's sMakerLimits, in tenths)
WIND, REST = (25, 10, 120), (30, 10, 120)
HURT = (16, 0, 80)
NONE_OF = (0, 0, 0)
LIMITS = {
    "charge": {"damage": HURT, "speed": (12, 4, 30), "range": (600, 100, 2000), "count": (1, 1, 1),
               "windup": (30, 10, 120), "recovery": (40, 10, 120)},
    "slam": {"damage": HURT, "speed": (8, 2, 20), "range": (400, 100, 1500), "count": (1, 1, 1),
             "windup": (35, 10, 120), "recovery": (45, 10, 120)},
    "volley": {"damage": (8, 0, 80), "speed": (15, 5, 40), "range": (800, 200, 3000), "count": (3, 1, 16),
               "windup": WIND, "recovery": REST},
    "summon": {"damage": (0, 0, 80), "speed": NONE_OF, "range": (120, 60, 600), "count": (2, 1, 6),
               "windup": (30, 10, 120), "recovery": REST},
    "grab": {"damage": HURT, "speed": (12, 6, 30), "range": (400, 100, 600), "count": (1, 1, 1),
             "windup": (35, 10, 120), "recovery": (50, 10, 120), "hold": (60, 20, 150), "grip": (1, 1, 4)},
    "swipe": {"damage": HURT, "speed": (6, 0, 30), "range": (70, 30, 400), "windup": (20, 10, 120), "recovery": REST,
              "hold": (18, 6, 60)},
    "spin": {"damage": HURT, "speed": (6, 0, 20), "range": (50, 10, 300), "windup": WIND, "recovery": (40, 10, 120),
             "hold": (60, 20, 200)},
    "beam": {"damage": HURT, "range": (20, 8, 80), "windup": (30, 10, 120), "recovery": (40, 10, 120),
             "hold": (45, 15, 120)},
    "breath": {"damage": HURT, "range": (240, 80, 500), "windup": WIND, "recovery": (36, 10, 120),
               "hold": (40, 15, 120)},
    "rain": {"damage": HURT, "range": (240, 0, 600), "count": (6, 1, 20), "windup": (30, 10, 120), "recovery": REST},
    "burrow": {"damage": HURT, "speed": (8, 2, 25), "range": (80, 30, 300), "windup": (20, 10, 120),
               "recovery": (45, 10, 120), "hold": (90, 20, 200)},
    "orbs": {"damage": HURT, "speed": (11, 4, 20), "count": (1, 1, 5), "windup": WIND, "recovery": (20, 10, 120),
             "rally": (0, 0, 5)},
    "vanish": {"range": (220, 60, 800), "count": (1, 1, 4), "windup": (12, 10, 120), "recovery": (12, 10, 120),
               "hold": (20, 8, 60)},
    "rest": {"windup": (10, 10, 120), "recovery": (10, 10, 120), "hold": (50, 10, 200)},
}
# What each does, in the words the editor says it in
KIND_WORDS = {
    "charge": "Runs at Link", "slam": "Leaps onto Link, and the ground shakes in a ring", "volley": "Shoots at Link",
    "summon": "Calls in helpers", "grab": "Grabs Link and throws or crushes him", "swipe": "Strikes in front of it",
    "spin": "Spins after Link", "beam": "A beam that turns after Link", "breath": "Breathes fire, ice or worse",
    "rain": "Rocks (or lightning) fall round Link", "burrow": "Digs under, and comes up beneath Link",
    "orbs": "Balls that follow Link; strike them back with a blade", "vanish": "Vanishes, and comes back near Link",
    "rest": "Rests: a moment to strike it"}
DECK_MAX = 12  # MOD_ATTACKS_MAX: a shuffled deck's cards, its weights' copies
CARD_KEYS = ("kind", "weight", "near", "far", "element", "windup_anim", "attack_anim")
NEAR = 2000
# A card's blow, in frames, as the runtime plays it (maker_fight.inc.c's ModMakerFight_Play)
BLOW_FRAMES = {"slam": 24 + 30, "shot_every": 6, "summon": 20, "orb_every": 14, "rock_every": 9, "rock_falls": 28}


# ---------------------------------------------------------------------------------------------------------- the body

def poses_of(text):
    """{pose: animation} of a ready-made body's one line of them"""
    return dict(p.split("=", 1) for p in text.split("; ") if p)


def body_of(value):
    """A body as said, its ready-made one's things filled in: None for the stand-in flame. (Nothing is checked: what
    isn't a body is an empty one)"""
    if value is None or value == FLAME:
        return None
    said = {"like": value} if isinstance(value, str) else value if isinstance(value, dict) else {}
    base = FIGHTERS.get(said.get("like")) if isinstance(said.get("like"), str) else None
    out = {}
    if base:
        out = {k: base[k] for k in ("model", "radius", "height", "lift", "dips", "bobs", "parts", "tail", "voice", "size")
               if k in base}
        out["poses"] = poses_of(base["poses"])
        if "look" in base:
            out["model_look"] = base["look"]
    if said.get("model") and said["model"] != out.get("model"):
        # (Another model on it: none of the first one's animations, size or shape are its own)
        out = {k: v for k, v in out.items() if k in ("lift", "dips", "bobs", "voice")}
    poses = said.get("poses")
    out.update({k: v for k, v in said.items() if k not in ("like", "poses")})
    out["poses"] = dict(out.get("poses") or {}, **(poses if isinstance(poses, dict) else {}))
    return out


def cards_said(project, cards):
    """A list of cards as said, each a card's own dict (a name's looked up; what isn't one left out)"""
    named = project.get("cards") if isinstance(project.get("cards"), dict) else {}
    for c in cards if isinstance(cards, list) else ():
        if isinstance(c, dict) and "card" in c:
            c = c["card"]
        c = named.get(c) if isinstance(c, str) else c
        if isinstance(c, dict):
            yield c


def creature_of(project, value):
    """A creature as said (a name: the project's own "creatures", else a ready-made one; or its own dict, "creature" or
    "like" the one it starts from), its things filled in"""
    own = project.get("creatures") if isinstance(project.get("creatures"), dict) else {}
    said = {"creature": value} if isinstance(value, str) else value if isinstance(value, dict) else {}
    name = said.get("creature")
    out = {}
    if isinstance(name, str) and name in own and isinstance(own[name], dict) and own[name].get("creature") != name:
        out = creature_of(dict(project, creatures={k: v for k, v in own.items() if k != name}), own[name])
    elif isinstance(name, str) and name in FIGHTERS:
        fighter = FIGHTERS[name]
        out = dict(fighter.get("creature") or {}, look=name)
        if "cards" in fighter:
            out["cards"] = fighter["cards"]
        elif "boss" in fighter:
            out["cards"] = fighter["boss"]["phases"][0]["cards"][:4]
    elif isinstance(name, dict):
        out = creature_of(project, name)
    out.update({k: v for k, v in said.items() if k not in ("creature", "kind", "pos", "yaw")})
    return out


def asked(project):
    """Every model a project's bosses and creatures are drawn as: (its id, the animations asked of it, its look), for
    what packs Ocarina of Time's (ootpack.used)"""
    seen = []

    def body(value, cards):
        b = body_of(value)
        if not b or not isinstance(b.get("model"), str):
            return
        anims = [None, *b["poses"].values()]
        for c in cards:
            anims += [c[k] for k in ("windup_anim", "attack_anim") if isinstance(c.get(k), str)]
        look = b.get("model_look") if isinstance(b.get("model_look"), dict) else {}
        yield b["model"], anims, look
        for p in b.get("parts") or ():
            if isinstance(p, list) and len(p) >= 2:
                yield p[0], [None, *(a for a in p[2:4] if a)], {}
        if isinstance(b.get("tail"), list) and b["tail"]:
            yield b["tail"][0], [None], {}

    def creature(value):
        c = creature_of(project, value)
        key = repr(c)
        if key in seen:
            return
        seen.append(key)
        cards = list(cards_said(project, c.get("cards")))
        yield from body(c.get("look"), cards)
        yield from summons(cards)

    def summons(cards):
        for c in cards:
            if c.get("kind") == "summon" and c.get("creature") is not None:
                yield from creature(c["creature"])

    def walk(value):
        if isinstance(value, dict):
            if value.get("kind") == "boss":
                cards = [c for ph in value.get("phases") or () if isinstance(ph, dict)
                         for c in cards_said(project, ph.get("cards"))]
                yield from body(value.get("look"), cards)
                yield from summons(cards)
            elif value.get("kind") == "creature":
                yield from creature(value)
            else:
                for v in value.values():
                    yield from walk(v)
        elif isinstance(value, list):
            for v in value:
                yield from walk(v)
    yield from walk({k: v for k, v in project.items() if k not in ("cards", "creatures")})


def amount(value, limits, where, what, key):
    """A number within its limits (its default if none's said)"""
    default, lo, hi = limits
    v = default if value is None else value
    need(isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi,
         f"{where}: its {what} is {lo} to {hi} (it's {v!r})", key)
    return v


class Body:
    """A body put in the game: `index` its record's, `obj` its object, `extra` what else its room's list needs, and the
    way to an address of one of its animations by name (`address`)"""

    def __init__(self, ctx, value, where, key="look"):
        rt = ctx.runtime
        self.ctx, self.where, self.index, self.obj, self.extra = ctx, where, NONE, 0, {}
        self.entry = self.moved = None
        self.spec = {}
        if isinstance(value, str):
            need(value == FLAME or value in FIGHTERS,
                 f"{where}: there's no ready-made body called {value!r}", key, "fighter-unknown")
        else:
            need(value is None or isinstance(value, dict), f"{where}: its body is a ready-made one's name, or "
                                                           "{\"model\": ..., \"poses\": {...}}", key)
        if isinstance(value, dict):
            unknown = sorted(set(value) - set(BODY_KEYS))
            need(not unknown, f"{where}: a body has no {', '.join(unknown)}", [key, unknown[0]] if unknown else key)
            need(value.get("like") is None or value["like"] in FIGHTERS,
                 f"{where}: there's no ready-made body called {value.get('like')!r}", [key, "like"], "fighter-unknown")
            need(value.get("like") or value.get("model"), f"{where}: its body needs a model", [key, "model"])
        spec = body_of(value)
        if spec is None:
            return
        self.spec = spec
        self.size = amount(spec.get("size"), (1, 0.05, 20), where, "body's size", [key, "size"])
        with at(key):
            self.model, self.entry, self.obj, more = models.put_model(ctx, spec, where)
            self.moved = ctx.objects.of(spec["model"], where)[1] if oot.is_one(spec["model"]) else None
        objects = list(more.get("objects") or [])
        parts, places, poses = [], [], []
        listed = spec.get("parts") or []
        need(isinstance(listed, list) and len(listed) <= PARTS_MAX, f"{where}: at most {PARTS_MAX} models beside it",
             [key, "parts"])
        for k, p in enumerate(listed):
            with at(key, "parts", k):
                need(isinstance(p, list) and 2 <= len(p) <= 4 and isinstance(p[1], list) and len(p[1]) == 3,
                     f"{where}: a model beside it is [model, [side, up, ahead], attack animation, its other]")
                index, entry, obj, name = self.other(p[0], objects)
                parts.append(index)
                places.append([int(v) for v in p[1]])
                poses.append([self.address(a, entry, name) if a else 0 for a in (*p[2:4], None, None)[:2]])
        while len(parts) < PARTS_MAX:
            parts.append(NONE)
            places.append([0, 0, 0])
            poses.append([0, 0])
        tail = spec.get("tail")
        tail_of = (NONE, 0, 0)
        if tail:
            with at(key, "tail"):
                need(isinstance(tail, list) and len(tail) == 3 and 1 <= tail[1] <= TAIL_MAX and 5 <= tail[2] <= 400,
                     f"{where}: what follows it is [model, how many (1 to {TAIL_MAX}), how far apart (5 to 400)]")
                tail_of = (self.other(tail[0], objects)[0], int(tail[1]), int(tail[2]))
        box = self.entry["box"]
        wide = max(abs(box[0]), abs(box[3]), abs(box[5])) if len(box) == 6 else 30
        self.radius = amount(spec.get("radius"), (max(8, min(90, round(wide * 0.7))), *RADIUS[1:]), where,
                             "body's radius", [key, "radius"])
        self.height = amount(spec.get("height"), (max(15, min(400, round(box[4] - box[1]))), *HEIGHT[1:]), where,
                             "body's height", [key, "height"])
        self.lift = amount(spec.get("lift"), LIFT, where, "float", [key, "lift"])
        flags = (rt.value("MAKER_BODY_DIPS") if spec.get("dips") else 0) | \
                (rt.value("MAKER_BODY_BOBS") if spec.get("bobs") else 0)
        said = spec.get("poses") or {}
        for p in said:
            need(p in POSES, f"{where}: a body's poses are {', '.join(POSES)}", [key, "poses", p])
        moves = []
        for p in POSES:
            with at(key, "poses", p):
                name = said.get(p)
                moves.append(self.address(name) if name or (p == "stand" and self.moving) else 0)
        voice = spec.get("voice")
        need(voice is None or voice in VOICES, f"{where}: its voice is one of {', '.join(VOICES)}", [key, "voice"])
        cries = [rt.value("NA_SE_EN_" + s) for s in VOICES[voice]] if voice else [0] * 4
        base = -box[1] if box[1] < -0.2 * (box[4] - box[1]) - 1 or box[1] > 0.1 * (box[4] - box[1]) + 1 else 0
        rec = struct.pack(">HhhhhBBHh", self.model, int(self.radius), int(self.height), max(-3000, min(3000, round(base))),
                          int(self.lift), flags, tail_of[1], tail_of[0], tail_of[2])
        rec += struct.pack(">2H6h", *parts, *places[0], *places[1]) + struct.pack(">10I", *moves)
        rec += struct.pack(">4I4H", *poses[0], *poses[1], *cries)
        self.index = ctx.bodies.get(rec)
        if self.index is None:
            self.index = ctx.bodies[rec] = ctx.record("MOD_MAKER_TABLE_BODIES", rec)
        if objects:
            self.extra = {"objects": list(dict.fromkeys(objects))}

    @property
    def moving(self):
        return self.entry is not None and self.entry["kind"] != "list" and bool(self.entry.get("anims"))

    def other(self, model, objects):
        """Another model of its body's: (its record's index, its entry, its object, its id), its object in its room"""
        index, entry, obj, more = models.put_model(self.ctx, {"model": model}, self.where)
        name = next(n for n, i in self.ctx.runtime.m["objects"].items() if i == obj)
        objects.extend([name, *(more.get("objects") or [])])
        return index, entry, obj, model

    def has(self, name):
        """Whether its model has an animation of that name (Link's are his own thousand: address() asks them)"""
        anims = self.entry.get("anims")
        return anims == "link" or any(a[0] == name for a in anims or ())

    def address(self, name, entry=None, model=None):
        """Where one of its animations is, by name, as the runtime reads it"""
        moved = self.moved
        if entry is not None:
            moved = self.ctx.objects.of(model, self.where)[1] if oot.is_one(model) else None
        entry = entry or self.entry
        need(entry is not None and entry["kind"] != "list", f"{self.where}: its body has no animations", None,
             "anim-unknown")
        need(isinstance(name, str) or name is None, f"{self.where}: an animation is its name", None, "anim-unknown")
        got, _, file = models.animation(self.ctx, entry, name, self.where, None)
        return models.acted(entry, moved, got, file)


# ------------------------------------------------------------------------------------------------- what hurts it

def tough_of(ctx, item, look, where):
    """What hurts it as the runtime's ModMakerTough's bytes: its own, else its ready-made body's"""
    rt = ctx.runtime
    base = FIGHTERS.get(look if isinstance(look, str) else look.get("like") if isinstance(look, dict) else None) or {}
    tough = item.get("tough", base.get("tough"))
    tough = {} if tough is None else tough
    need(isinstance(tough, dict) and set(tough) <= set(TOUGH_KEYS),
         f"{where}: what hurts it is {{\"armour\", \"stuns\", \"hurts\"}}", "tough")
    armour = tough.get("armour", "none")
    need(armour in ARMOURS, f"{where}: its armour is one of {', '.join(ARMOURS)}", ["tough", "armour"])
    bits = []
    for key in ("hurts", "stuns"):
        listed = tough.get(key) or []
        need(isinstance(listed, list) and all(w in WEAPONS for w in listed),
             f"{where}: weapons are {', '.join(WEAPONS)}", ["tough", key])
        bits.append(sum(rt.value("MAKER_WEAPON_" + w.upper()) for w in dict.fromkeys(listed)))
    need(armour != "down" or bits[1], f"{where}: only hurt once it's knocked down, so something has to knock it down "
                                      "(\"stuns\")", ["tough", "stuns"], "never-down")
    return struct.pack(">HHBx", bits[0], bits[1], rt.value("MAKER_ARMOUR_" + armour.upper()))


# --------------------------------------------------------------------------------------------------------- the cards

def number(card, key, kind, where):
    if key not in LIMITS[kind]:
        need(key not in card, f"{where}: a {kind} card has no {key}", key)
        return 0
    default, lo, hi = LIMITS[kind][key]
    v = card.get(key, default)
    need(isinstance(v, (int, float)) and not isinstance(v, bool), f"{where}: its {key} is a number", key)
    if lo == hi:
        return lo
    need(lo <= v <= hi, f"{where}: a {kind} card's {key} is {lo} to {hi} (it's {v})", key)
    return v


def deck_max(ctx):
    return ctx.runtime.m.get("values", {}).get("BOSS_MAKER_DECK_MAX", DECK_MAX)


def weight_of(ctx, card, where, weight=None):
    """A card's weight: the phase's for it, else its own, else 1"""
    w = card.get("weight", 1) if weight is None else weight
    need(isinstance(w, int) and not isinstance(w, bool) and 1 <= w <= deck_max(ctx),
         f"{where}: a card's weight is a whole number, 1 to {deck_max(ctx)} (it's {w!r})", "weight")
    return w


def called(ctx, card, where, objects):
    """(actor, params, object) of what a summon card calls in: a creature of the maker's, or an actor of the game's"""
    rt = ctx.runtime
    count = int(number(card, "count", "summon", where))
    if card.get("creature") is not None:
        need("actor" not in card, f"{where}: a summon card calls in a creature or an actor, not both", "creature")
        need(ctx.calling < 2, f"{where}: what it calls in calls in too much", "creature", "summon-deep")
        from . import creatures
        ctx.calling += 1
        try:
            with at("creature"):
                index, body = creatures.record(ctx, card["creature"], f"{where}'s creature")
        finally:
            ctx.calling -= 1
        ctx.at_run_time("ACTOR_EN_MAKER_CREATURE", count)
        if body.obj:
            objects.append(next(n for n, i in rt.m["objects"].items() if i == body.obj))
        objects.extend(body.extra.get("objects") or [])
        return rt.actor("ACTOR_EN_MAKER_CREATURE"), index, 0
    need(isinstance(card.get("actor"), str), f"{where}: a summon card says what it calls in: a \"creature\", or one of "
                                             "the game's enemies (\"actor\": \"ACTOR_EN_...\")", "actor")
    with at("actor"):
        actor = rt.actor(card["actor"])
    ctx.at_run_time(card["actor"], count)
    params = int(card.get("params", 0))
    need(-0x8000 <= params <= 0xFFFF, f"{where}: its params fit the game's 16 bits", "params")
    name = card.get("object") or rt.m.get("actor_objects", {}).get(card["actor"])
    with at("object"):
        obj = rt.object(name) if name else 0
    return actor, params - 0x10000 if params > 0x7FFF else params, obj


def check_card(ctx, card, where, weight=None, body=None, objects=None):
    """A card as the runtime's ModMakerCardRec's bytes (its weight the phase's, if it gives one; its animations `body`'s;
    the objects what it calls in needs put in `objects`)"""
    need(isinstance(card, dict), f"{where}: a card is {{\"kind\": ..., ...}}", code="card-form")
    kind = card.get("kind")
    need(kind in KINDS, f"{where}: a card's kind is one of {', '.join(KINDS)}", "kind")
    rt = ctx.runtime
    actor = params = obj = 0
    if kind == "summon":
        actor, params, obj = called(ctx, card, where, objects if objects is not None else [])
    speed = number(card, "speed", kind, where)
    finish = card.get("finish", "throw")
    need(kind == "grab" or "finish" not in card, f"{where}: only a grab card has a finish", "finish")
    need(finish in FINISHES, f"{where}: a grab's finish is one of {', '.join(FINISHES)}", "finish")
    spread = card.get("spread", "stream")
    need(kind == "volley" or "spread" not in card, f"{where}: only a volley card has a spread", "spread")
    need(spread in SPREADS, f"{where}: a volley's spread is one of {', '.join(SPREADS)}", "spread")
    ends = rt.value(SPREADS[spread]) if kind == "volley" else rt.value(FINISHES[finish])
    element = card.get("element", "plain")
    need(element in ELEMENTS, f"{where}: what it's made of is one of {', '.join(ELEMENTS)}", "element")
    grip = number(card, "rally" if kind == "orbs" else "grip", kind, where)
    near, far = (int(amount(card.get(k), (0, 0, NEAR), where, k, k)) for k in ("near", "far"))
    need(far == 0 or near < far, f"{where}: it's played nearer than \"far\" and further than \"near\"", "far")
    anims = []
    for key in ("windup_anim", "attack_anim"):
        name = card.get(key)
        if name is None or body is None or body.entry is None:
            anims.append(0)
            continue
        with at(key):
            # (A card dealt by several bodies names the animation of one of them: another plays its own)
            if isinstance(name, str) and not body.has(name):
                warn(f"{where}: {body.entry['name']} has no animation called {name!r}: it plays its own instead",
                     code="card-anim")
                anims.append(0)
                continue
            anims.append(body.address(name))
    return struct.pack(">BBBBhhhhhhhhBBBxIIhhI", rt.value("MAKER_CARD_" + KINDS[kind]),
                       int(number(card, "damage", kind, where)), int(number(card, "count", kind, where)),
                       weight_of(ctx, card, where, weight), int(round(speed * 10)),
                       int(number(card, "range", kind, where)), int(number(card, "windup", kind, where)),
                       int(number(card, "recovery", kind, where)), actor, params, obj,
                       int(number(card, "hold", kind, where)), int(grip), ends,
                       rt.value("MAKER_ELEMENT_" + element.upper()), *anims, near, far, 0)


def deal(ctx, cards, where, body, objects):
    """A list of cards' records, in a row: (the first's index, their weights' sum)"""
    named = ctx.project.get("cards") or {}
    blobs = []
    for j, c in enumerate(cards):
        with at("cards", j, topic="card"):
            if isinstance(c, dict) and "card" in c:
                need(set(c) <= {"card", "weight"}, f"{where}, card {j + 1}: a named card in a list is "
                                                   "{\"card\": name, \"weight\": n}")
                c, weight = c["card"], weight_of(ctx, c, f"{where}, card {j + 1}")
                key = "card"
            else:
                weight, key = None, None
            if isinstance(c, str):
                need(isinstance(named, dict) and c in named, f"{where}: there's no card called {c!r} in the project's "
                                                             "cards", key, "card-unknown")
                with guard(path=["cards", c], topic="card") as g:
                    blob = check_card(ctx, named[c], f"card {c!r}", weight, body, objects)
                need(not g.failed, f"{where}: card {c!r} has problems of its own", key, "card-bad")
            else:
                blob = check_card(ctx, c, f"{where}, card {j + 1}", weight, body, objects)
        blobs.append(blob)
    # (All at once, after what they call in has had its own records: a list's are one after another)
    first = None
    for blob in blobs:
        index = ctx.record("MOD_MAKER_TABLE_CARDS", blob)
        first = index if first is None else first
    return first, sum(b[3] for b in blobs)


def prepare(ctx):
    ctx.bodies = {}  # A body's record's bytes -> its index
    ctx.calling = 0  # How deep in what's called in by what's called in
    if ctx.runtime.has("MOD_MAKER_TABLE_BODIES"):
        ctx.declare("MOD_MAKER_TABLE_BODIES", "ModMakerBodyRec")
    ctx.declare("MOD_MAKER_TABLE_CARDS", "ModMakerCardRec")


def book():
    """The editor's list of all that fights (fighters.json, web/make-page.py's): every ready-made body with what it does
    as a boss and as a creature, and what a body, a card and a creature can be"""
    from . import boss, creatures
    keep = ("name", "group", "model", "look", "lift", "parts", "tail", "voice", "tough", "creature", "boss", "cards",
            "boss_size", "size")
    return {"fighters": {k: dict({n: f[n] for n in keep if n in f}, poses=poses_of(f["poses"]))
                         for k, f in FIGHTERS.items()},
            "poses": list(POSES), "voices": list(VOICES), "kinds": list(KINDS), "kind_words": KIND_WORDS,
            "finishes": list(FINISHES), "spreads": list(SPREADS), "elements": list(ELEMENTS),
            "weapons": list(WEAPONS), "armours": list(ARMOURS), "moves": list(MOVES), "parts_max": PARTS_MAX,
            "near": NEAR, "limits": {k: {n: list(v) for n, v in lim.items()} for k, lim in LIMITS.items()},
            "blow": BLOW_FRAMES, "deck_max": DECK_MAX, "creature": creatures.tables(None), "boss": boss.numbers()}


def tables(S):
    """What a card can be, for the editor's views, with the runtime's own most of a deck"""
    return {"kinds": list(KINDS), "finishes": list(FINISHES),
            "limits": {k: {n: list(v) for n, v in lim.items()} for k, lim in LIMITS.items()}, "blow": BLOW_FRAMES,
            "deck_max": S.manifest.m.get("values", {}).get("BOSS_MAKER_DECK_MAX", DECK_MAX)}
