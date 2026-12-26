"""
The props part: the game's own things by name, that a dungeon, a wood or a town is made of. Each is the game's own actor,
as it is in the game (its logic, its model, its sounds), with its params built from plain fields. A room's
  {"kind": "prop", "prop": "boulder", "pos": [x, y, z], "yaw": 0, "variant": "snow", "path": [[4, 9]], "round": true}
is one of PROPS below, each with the fields its row has, and no others:
- variant: which of its kinds; size; speed ("slow", "normal", "fast"): the first is what it is unless it says;
- path: where it goes from its place (rooms.py: each point a cell or a [x, y, z]) and back the way it came, or "round":
  true, on to its place from the last. Some need one, some stand still without; a trap that goes straight has one point;
  "wait": how long it rests at each end, in seconds; "breaks": a boulder breaks at its end and comes again;
- drop, and "flag": what's in it, as a pot's, and the collectible flag that keeps it taken (puzzles.py);
- sets: the switch flag it sets as it's broken, melted, burned, struck or pushed home. Set, it stays so;
- appears_on, gone_on, moves_on, stops_on: the switch flag that brings it, puts it out, starts it or stops it;
- cells: how many squares of 60 a statue goes, the way it's turned; chain: how many links a mine hangs or floats on;
- on: "wall", for what may hang on one; raise: how high over its floor it is, and its whole path with it. Without it,
  what hangs from the ceiling is there, what floats is at the water's surface, and a lift is as high as it is deep.
What a prop needs of its scene is said if it's missing: the dungeon keep (a scene of kind "dungeon"), the field keep (an
outdoor scene that isn't), water at its spot.
"""

from ..base import MakerError, need
from . import puzzles

CELL = 60  # What a statue is pushed at a time
OPEN_SKY = 260  # Where a thing from the ceiling hangs in a room without one, over the floor
SPEEDS = ("normal", "slow", "fast")


def P(actor, params=0, **fields):
    """A prop's row: its actor (its object its profile's, and the room's more in "objects"), its params with nothing said
    (one for each variant, or one), and its fields (PROPS says each); a value is what is added to its params, or (that,
    {"x": n}): n a plain number of its entry's rotation, which some of the game's actors read theirs from"""
    return dict(fields, actor=actor, params=params if isinstance(params, dict) else {None: params})


def turn(axis, slow, normal, fast):
    """Speeds the actor reads as a rotation of its entry"""
    return {"normal": (0, {axis: normal}), "slow": (0, {axis: slow}), "fast": (0, {axis: fast})}


def bits(shift, slow, normal, fast):
    """Speeds the actor reads from its params"""
    return {"normal": normal << shift, "slow": slow << shift, "fast": fast << shift}


# The game's sounds of a place, that go on by themselves (gAudioEnvironmentalSfx)
SOUNDS = {"waterfall": 3, "great_waterfall": 2, "river": 0, "waves": 1, "small_waves": 19, "fountain": 8, "drain": 9,
          "bubbles": 14, "boiling": 18, "lava": 5, "fire": 7, "crowd": 10, "cows": 15}
HOOKSHOT_COLOURS = {"blue": 0, "sand": 0x40, "green": 0x80, "white": 0xC0}

# A path's: where its number goes in the params ("at"), and "most" it can say (126 unless it does); what stands for none
# ("none"), or the rotation its speed is, nothing without a path ("still"): it needs one if it has neither. How the actor
# goes on from its last point: "again" the bits that have it go on from the first (closed, that's round), and without
# them it turns back by itself, or as "back" has it; "loops": it always goes on from the first, so one that turns back is
# given its way back too; "one_way": it only ever goes there and back; "straight": one point, along the room's x, its z
# or straight up.
# A flag's: where its number goes ("at", 7 bits, or "rot" the rotation it is), what it adds "with" it, and with none:
# "none", or "needed" (it can't do without: True, or the field it goes with), "unset" its plain rotations then, or
# "start": it's there from the start, on the scene's flag that's set as Link comes in; "only" the variant that has it.
# "keep": the keep its model is in; "water": it's in water, "top" floating on it; "hangs": from the ceiling, that far
# under it; "wall": it's for a wall; "up": how high over its spot it is (its model's own depth); "objects": more its
# room loads. A keep's, and the objects', may be by variant.
PROPS = {
    # What Link stands on
    "water_lily": P("ACTOR_BG_LOTUS", water="top"),
    "deku_lift": P("ACTOR_OBJ_DANPEILIFT", speed=turn("z", 20, 40, 70), path={"at": 0, "again": 1 << 12, "still": "z"},
                   up=40),
    "wooden_lift": P("ACTOR_OBJ_RAILLIFT", speed=turn("z", 15, 30, 60), path={"at": 0, "again": 1 << 12, "still": "z"},
                     moves_on={"rot": "x", "with": 1 << 13}, up=42),
    "flower_lift": P("ACTOR_OBJ_RAILLIFT", {"wood": 0x8000, "painted": (0x8000, {"back": "z"})}, speed=turn("z", 15, 30, 60),
                     path={"at": 0, "again": 1 << 12, "still": "z"}, moves_on={"rot": "x", "with": 1 << 13}, up=20),
    "bean_lift": P("ACTOR_OBJ_BEAN", 0x0080, speed={"normal": (0, {"z": 0}), "fast": (0, {"z": 1}), "fastest": (0, {"z": 2})},
                   path={"at": 8, "most": 62, "loops": True}, up=3),
    "falling_lift": P("ACTOR_OBJ_LIFT", 1 << 8, size={"large": 0, "small": 1}, up=10,
                      sets={"at": 1, "unset": {"z": 60}}),
    "pirate_lift": P("ACTOR_OBJ_Y2LIFT", up=20),
    "tower_block": P("ACTOR_BG_F40_BLOCK", path={"at": 2, "most": 62, "one_way": True}, moves_on={"at": 9, "needed": True},
                     up=80),
    "boat": P("ACTOR_OBJ_BOAT", path={"at": 7, "most": 30, "again": 1 << 14}, water="top"),
    "ice_floe": P("ACTOR_OBJ_DRIFTICE", size={"small": 0, "medium": 1, "large": 2},
                  speed=bits(9, 0, 1, 3), path={"at": 2, "again": 1 << 12, "none": (7 << 9) | (0x7F << 2)},
                  plain={"x": 3}, water="top"),
    "spinning_flowers": P("ACTOR_OBJ_ROTLIFT", {"flowers": 0, "gold": 0x4000, "spikes": 1}),
    "water_jet": P("ACTOR_OBJ_HUNSUI", {"steady": 4 << 12, "bobs": 2 << 12}),
    "lens_platform": P("ACTOR_OBJ_VISIBLOCK", up=20),
    "ladder": P("ACTOR_BG_LADDER", size={"short": 0, "medium": 1, "tall": 2, "tallest": 3},
                appears_on={"at": 8, "start": True}),
    # What the hookshot takes, and the Deku flower
    "hookshot_post": P("ACTOR_OBJ_HSBLOCK", {"still": 0, "rises": 1}, moves_on={"at": 8, "only": "rises", "needed": True},
                       colour=HOOKSHOT_COLOURS),
    "hookshot_target": P("ACTOR_OBJ_HSBLOCK", 2, colour=HOOKSHOT_COLOURS),
    "tree_stump": P("ACTOR_OBJ_HSSTUMP", appears_on={"at": 0, "with": 0x1000}),
    "deku_flower": P("ACTOR_OBJ_ETCETERA", {"pink": 0x007F, "gold": 0x017F}),
    # Traps
    "boulder": P("ACTOR_EN_GOROIWA", {"stone": 0, "wood": 0x4000, "snow": 0x8000}, size={"big": 0, "small": 0x1000},
                 speed=turn("x", 0, 2, 4), path={"at": 0, "again": 0, "back": 3 << 8, "breaks": 1 << 8}),
    "spiked_log": P("ACTOR_OBJ_SPINYROLL", size={"short": 0, "long": 0x4000, "longest": 0x8000},
                    speed=bits(7, 0, 2, 5), wait=10, path={"at": 0, "none": 0x7F, "straight": True}),
    "spiked_post": P("ACTOR_OBJ_VSPINYROLL", size={"short": 0, "tall": 0x4000}, speed=bits(7, 0, 2, 5), wait=10,
                     path={"at": 0, "none": 0x7F, "straight": True}),
    "blade_trap": P("ACTOR_OBJ_TOGE", {"always": 0, "springs": (0, {"z": 20})}, size={"small": 0, "big": 0x4000},
                    speed=bits(8, 1, 4, 7), wait=11, path={"at": 0, "straight": True}),
    "mine": P("ACTOR_OBJ_MINE", speed=bits(8, 0, 2, 5), path={"at": 0, "none": 0xFF, "loops": True}),
    "hanging_mine": P("ACTOR_OBJ_MINE", 0x1000, chain=(0, 40, 10), hangs=0),
    "sea_mine": P("ACTOR_OBJ_MINE", 0x2000, chain=(0, 40, 6), water=True),
    "flame_jet": P("ACTOR_BG_SPOUT_FIRE"),
    "fire_ring": P("ACTOR_OBJ_FIRESHIELD", size={"small": 0, "medium": 0x4000, "large": 0x8000},
                   gone_on={"at": 0, "none": 0x7F, "with": 0x2000, "without": 0x3F00}),
    "flying_pot": P("ACTOR_EN_TUBO_TRAP", keep="dungeon", drop=8, flag=0),
    "fire_eye": P("ACTOR_EN_HONOTRAP", {"one": 0, "three": 3}, keep="dungeon", wall=True),
    "icicle": P("ACTOR_BG_ICICLE", {"falls": 0xFF01, "grows_again": 0xFF02}, hangs=120),
    "ice_spike": P("ACTOR_BG_ICICLE", 0xFF00),
    "great_icicle": P("ACTOR_OBJ_BIGICICLE", 0x5A00, sets={"at": 0, "none": 0xFF}, hangs=0),
    "bumper": P("ACTOR_OBJ_BOYO"),
    "vortex": P("ACTOR_EN_STREAM", size={"large": 0, "small": 1}, water=True),
    "falling_rocks": P("ACTOR_EN_WATER_EFFECT", 1, hangs=0),
    "wind": P("ACTOR_OBJ_WIND", {"gust": 28 << 7, "gale": 1 << 7}, stops_on={"at": 0, "none": 0x7F}, lies=True),
    # What Link breaks, burns or melts
    "barrel": P("ACTOR_OBJ_TARU", drop=0, flag=8),
    "wooden_panel": P("ACTOR_OBJ_TARU", 0x80, size={"narrow": 0, "wide": 0x100}, sets={"at": 0, "needed": True}),
    "beehive": P("ACTOR_OBJ_COMB", {"drops": 0, "bees": 0x80}, drop=0, flag=8, hangs=12, objects=["OBJECT_BEE"]),
    "flowerpot": P("ACTOR_OBJ_FLOWERPOT", drop=0, flag=8),
    "snowball": P("ACTOR_OBJ_SNOWBALL2", drop=0, flag=8),
    "great_snowball": P("ACTOR_OBJ_SNOWBALL", drop=0, flag=8),
    "ice_block": P("ACTOR_OBJ_ICE_POLY", size={"small": 60, "medium": 100, "large": 180}, sets={"at": 8, "none": 0xFF00}),
    "rock": P("ACTOR_EN_ISHI", {"plain": 0x01F8, "bugs": 0x01FA, "drops": 0x0038}, objects=["OBJECT_ISHI"]),
    "silver_boulder": P("ACTOR_EN_ISHI", 0x0001, keep="field", sets={"at": 9, "needed": True}),
    "brown_boulder": P("ACTOR_OBJ_BOMBIWA", {"rounded": 0, "flat": 0x100}, sets={"at": 0, "needed": True}),
    "bronze_boulder": P("ACTOR_OBJ_HAMISHI", keep="field", sets={"at": 0, "needed": True}),
    "great_boulder": P("ACTOR_OBJ_HUGEBOMBIWA", {"tall": 0, "wide": 0x100}, sets={"at": 0, "needed": True}),
    "bomb_flower": P("ACTOR_EN_BOMBF", 0xFFFF),
    "sun_block": P("ACTOR_OBJ_LIGHTBLOCK", size={"small": 0, "large": 1}, sets={"at": 8, "needed": True}),
    "web": P("ACTOR_BG_SPDWEB", {"wall": 1, "floor": 0}, sets={"at": 8, "needed": True}),
    "web_tent": P("ACTOR_OBJ_SPIDERTENT", {"wide": 0, "narrow": 1}, sets={"at": 8, "needed": True}),
    "ivy": P("ACTOR_BG_DKJAIL_IVY", sets={"at": 0, "needed": True}),
    # What Link works
    "sun_switch": P("ACTOR_OBJ_LIGHTSWITCH", {"stays": 0, "flips": 0x10}, sets={"at": 8, "needed": True}),
    "goron_switch": P("ACTOR_BG_HAKUGIN_SWITCH", sets={"at": 8, "needed": True}),
    "stone_switch": P("ACTOR_BG_F40_SWITCH", sets={"at": 9, "needed": True}),
    "armos_statue": P("ACTOR_OBJ_ARMOS", cells=True, sets={"at": 0, "needed": "cells"}),
    "stone_block": P("ACTOR_OBJ_PZLBLOCK", {"carved": 0x1000, "faces": 0x0700}, cells=True, sets={"at": 0, "needed": "cells"},
                     keep={"faces": "dungeon"}, objects={"carved": ["OBJECT_SECOM_OBJ"]}),
    "ice_slider": P("ACTOR_OBJ_SKATEBLOCK", 0x000F, keep="dungeon"),
    # What grows
    "bush": P("ACTOR_EN_KUSA", keep="field"),
    "bushes": P("ACTOR_OBJ_MURE2", {"patch": 1, "ring": 0}, keep="field"),
    "rock_ring": P("ACTOR_OBJ_MURE2", 0x1F02, keep="field"),
    "grass": P("ACTOR_EN_KUSA", {"tall": 2, "regrows": 1}, objects=["OBJECT_KUSA"]),
    "tree": P("ACTOR_EN_WOOD02", {"small": 0xFF02, "medium": 0xFF01, "large": 0xFF00, "leafy": 0xFF05, "village": 0xFF0A}),
    "shrub": P("ACTOR_EN_WOOD02", {"small": 0xFF0B, "large": 0xFF0C, "dark": 0xFF11, "dark_large": 0xFF12}),
    "great_tree": P("ACTOR_OBJ_TREE", {"large": 0x80FF, "small": 0x00FF}),
    "palm": P("ACTOR_OBJ_YASI", {"plain": 0, "nuts": 0x8000}),
    "snowy_tree": P("ACTOR_EN_SNOWWD", 0x0100),
    "flowers": P("ACTOR_OBJ_HANA"),
    # Animals
    "cucco": P("ACTOR_EN_NIW", 0xFFFF),
    "chicks": P("ACTOR_EN_NWC", 0x0FFF, objects=["OBJECT_NIW"]),
    "dog": P("ACTOR_EN_DG", {"runs": 20 << 5, "walks": 21 << 5}, path={"at": 10, "most": 62, "loops": True}),
    "cow": P("ACTOR_EN_COW"),
    "fish": P("ACTOR_OBJ_MURE", {"few": 0x2322, "many": 0x6322}, keep="field", water=True),
    "bugs": P("ACTOR_OBJ_MURE", 0x2323, keep="field"),
    "butterflies": P("ACTOR_OBJ_MURE", 0x2324, keep="field"),
    "gulls": P("ACTOR_EN_TANRON4", {"few": 5, "many": 9}),
    # Towns, treasure, and what's in the air
    "rupees": P("ACTOR_OBJ_MURE3", {"ring": 2 << 13, "row": 1 << 13, "column": 0}, sets={"at": 0, "needed": True}),
    "flag": P("ACTOR_EN_HATA"),
    "milk_can": P("ACTOR_OBJ_MILK_BIN"),
    "postbox": P("ACTOR_EN_PST"),
    "wall_clock": P("ACTOR_OBJ_TOKEIDAI", {"small": 0xA07F, "large": 0x907F}, wall=True),
    "gravestone": P("ACTOR_OBJ_HAKAISI", {"plain": 0xFF00, "carved": 0xFF01, "round": 0xFF02}),
    "gong": P("ACTOR_OBJ_DORA", wall=True),
    "straw_cow": P("ACTOR_OBJ_HARIKO", up=6),
    "glow": P("ACTOR_EN_LIGHT", {"orange": 0x07F0, "gold": 0x07F9, "yellow": 0x07FA, "lime": 0x07FB, "green": 0x07F3,
                                "cyan": 0x07FF, "blue": 0x07F2, "violet": 0x07FD, "pink": 0x07FC}),
    "weather": P("ACTOR_OBJECT_KANKYO", {"snow": 3, "light_snow": 2, "bubbles": 4}),
    "sparkles": P("ACTOR_DEMO_KANKYO"),
    "dripping_water": P("ACTOR_EN_WATER_EFFECT", 0xFF, hangs=0),
    "smoke": P("ACTOR_OBJ_FUNEN", size={"large": 0, "small": 1}),
    "sound": P("ACTOR_OBJ_SOUND", {name: 0x80 | n for name, n in SOUNDS.items()}),
    "spring": P("ACTOR_EN_TEST5", {"cold": 0, "hot": 1}, water=True),
}
CHOICES = ("size", "speed", "colour")
FLAGS = ("sets", "appears_on", "gone_on", "moves_on", "stops_on")
KEYS = ("kind", "prop", "pos", "yaw", "half_days", "on", "raise", "variant")


def fields(name):
    """What a prop's row has: the keys it takes beside where it is"""
    row = PROPS[name]
    out = ["variant"] if None not in row["params"] else []
    out += [k for k in CHOICES + FLAGS if k in row] + (["wait"] if "wait" in row else [])
    if "path" in row:
        out += ["path"] + ([] if row["path"].get("straight") or row["path"].get("one_way") else ["round"])
    out += ["breaks"] if "breaks" in row.get("path", {}) else []
    return out + [k for k in ("cells", "chain", "drop", "flag") if k in row]


def table():
    """Every prop and what a maker can say of it, for the format's schema and the editor (schema.py): its choices, each
    its first by default; its path ("needed", or "free": it stands still without one); its flags, each "needed" or
    "free" ("cells": needed if it goes any squares; [need, variant]: that variant's alone); and what it needs round it"""
    out = {}
    for name, row in PROPS.items():
        e = out[name] = {k: list(row[k]) for k in CHOICES if k in row}
        if None not in row["params"]:
            e["variant"] = list(row["params"])
        if "path" in row:
            way = row["path"]
            e["path"] = "free" if "none" in way or "still" in way else "needed"
            e.update({k: True for k in ("straight", "breaks") if k in way})
        e.update({k: True for k in ("round", "wait", "cells", "drop", "flag") if k in fields(name)})
        if "chain" in row:
            e["chain"] = list(row["chain"])
        for key in FLAGS:
            if key in row:
                need_ = {None: "free", True: "needed"}.get(row[key].get("needed"), row[key].get("needed"))
                e.setdefault("flags", {})[key] = [need_, row[key]["only"]] if "only" in row[key] else need_
        e.update({k: row[k] for k in ("keep", "water", "hangs", "wall", "up") if k in row})
    return out


def prepare(ctx):
    ctx.kinds["prop"] = put_prop


def pick(row, item, key, where):
    """A choice's value: (its bits, its plain rotations)"""
    options = row["params"] if key == "variant" else row[key]
    v = item.get(key, next(iter(options)))
    need(v in options, f"{where}: its {key} is one of {', '.join(str(o) for o in options)}", key)
    got = options[v]
    return got if isinstance(got, tuple) else (got, {})


def put_prop(ctx, item, where):
    rt = ctx.runtime
    name = item.get("prop")
    need(name in PROPS, f"{where}: there's no {name!r} among the game's things ({', '.join(PROPS)})", "prop",
         "prop-unknown")
    row, where = PROPS[name], f"{where}'s {name}"
    takes = fields(name)
    unknown = sorted(k for k in item if k not in KEYS and k not in takes)
    need(not unknown and ("variant" in takes or "variant" not in item), f"{where} has no {', '.join(unknown or ['variant'])}",
         unknown[0] if unknown else "variant")
    params, plain = pick(row, item, "variant", where) if "variant" in takes else (row["params"][None], {})
    variant = item.get("variant", next(iter(row["params"])))
    keeps(ctx, of(row, "keep", variant), where)
    plain = dict(row.get("plain", {}), **plain)
    up = height_of(ctx.room, row, item, where)
    for key in CHOICES:
        if key in row:
            more, turned = pick(row, item, key, where)
            params, plain = params + more, dict(plain, **turned)
    if "path" in row:
        params += path_of(ctx, row, item, up, where)
        if item.get("path") is None and "still" in row["path"]:
            plain[row["path"]["still"]] = 0
    if "back" in plain:  # (the actor's other look is for a speed under nothing)
        axis = plain.pop("back")
        plain[axis] = -plain[axis]
    if "wait" in row:
        rest = item.get("wait", 1)
        need(isinstance(rest, (int, float)) and not isinstance(rest, bool) and 0 <= rest <= 3.5,
             f"{where}: it rests 0 to 3.5 seconds at each end", "wait")
        params += round(rest * 2) << row["wait"]
    if "cells" in row:
        plain.update(pushed(item, where))
    for key in FLAGS:
        if key in row:
            more, turned = flag_of(ctx, row[key], item, key, variant, where)
            params, plain = params + more, dict(plain, **turned)
    if "drop" in row:
        drop = puzzles.choice(item, "drop", puzzles.DROPS, "nothing", where)
        params += (puzzles.DROPS[drop] << row["drop"]) + (puzzles.collectible_flag(item, where) << row["flag"])
    if "chain" in row:
        lo, hi, links = row["chain"]
        links = item.get("chain", links)
        need(isinstance(links, int) and not isinstance(links, bool) and lo <= links <= hi,
             f"{where}: its chain is {lo} to {hi} links", "chain")
        params += links
    entry = {"up": up, "plain": plain, "objects": of(row, "objects", variant) or []}
    if row.get("lies"):  # (a wind goes the way its actor's up points: laid down, the way it's turned)
        entry["turn"] = (90, 0)
    return rt.actor(row["actor"]), params, rt.object(rt.m["actor_objects"][row["actor"]]), entry


def of(row, key, variant):
    """A row's word that may be by variant"""
    got = row.get(key)
    return got.get(variant) if isinstance(got, dict) else got


def keeps(ctx, keep, where):
    if keep == "dungeon":
        puzzles.in_dungeon(ctx, where, "it")
    elif keep == "field":
        need(ctx.room is not None and ctx.scene.kind != "dungeon" and ctx.scene.outdoor,
             f"{where}: it's only for an outdoor place (a scene that's \"outdoor\", its kind not \"dungeon\")", "kind",
             "field-only")


def height_of(room, row, item, where):
    """How far over its spot it is"""
    level = None
    if row.get("water") and room is not None:
        x, y, z = item["pos"]
        cell = room.grid.cells.get(room.grid.find(x, z))
        level = cell.water if cell is not None else None
        need(level is not None and level > y, f"{where}: it's for water, and there's none where it is: put it on a pool "
                                              "or a lake", "pos", "prop-water")
    if "raise" in item:
        return item["raise"]
    if row.get("water") == "top" and level is not None:
        return level - item["pos"][1]
    return max(0, ceiling_of(room, item) - row["hangs"]) if "hangs" in row else row.get("up", 0)


def rise(room, item):
    """The same for a picture of its room (preview.py), nothing where it can't be said: the check says why"""
    row = PROPS.get(item.get("prop")) if isinstance(item.get("prop"), str) else None
    try:
        up = height_of(room, row, item, "it") if row else 0
    except MakerError:
        up = row.get("up", 0)
    return up if isinstance(up, (int, float)) else 0


def flag_of(ctx, flagged, item, key, variant, where):
    """A switch flag of its: (its bits, its plain rotation)"""
    if "only" in flagged and variant != flagged["only"]:
        need(item.get(key) is None, f"{where}: only one that {flagged['only']} has a \"{key}\"", key)
        return 0, {}
    if item.get(key) is None:
        needed = flagged.get("needed") if flagged.get("needed") != "cells" else item.get("cells", 1)
        need(not needed, f"{where}: it needs a switch flag (\"{key}\")", key, "prop-flag")
        if "start" in flagged:
            return puzzles.flag_from_start(ctx, where, key) << flagged["at"], {}
        return flagged.get("none", 0) + flagged.get("without", 0), flagged.get("unset", {})
    n = puzzles.switch_flag(item[key], where, "its flag", key)
    need(n != flagged.get("none"), f"{where}: its flag is 0 to {n - 1}", key)
    if "rot" in flagged:
        return flagged.get("with", 0), {flagged["rot"]: n}
    return flagged.get("with", 0) + (n << flagged["at"]), {}


def path_of(ctx, row, item, up, where):
    """Its path's bits"""
    way, points = row["path"], item.get("path")
    if points is None:
        need("none" in way or "still" in way, f"{where}: it goes along a path, and has none: the points it goes to", "path",
             "path-form")
        return way.get("none", 0)
    need(ctx.room is not None, f"{where}: one that goes along a path is put only in a room of the project's own scenes",
         "path", "maker-scene-only")
    more, y = 0, item["pos"][1]
    if row.get("water") == "top":  # (over beds of any depth, its water has one surface)
        points = [[x, y, z] for x, _, z in points]
    if way.get("straight"):
        need(len(points) == 2 and sum(a != b for a, b in zip(*points)) == 1,
             f"{where}: it goes straight, to one point: along the room, across it, or up and down", "path", "path-straight")
    elif item.get("breaks") and "breaks" in way:
        more = way["breaks"]
    elif item.get("round"):
        points, more = points + [points[0]], way.get("again", 0)
    elif way.get("loops"):
        points = points + points[-2::-1]
    else:
        more = way.get("back", 0)
    n = ctx.scene.path_number([(x, v + up, z) for x, v, z in points], where)
    need(n <= way.get("most", 126), f"{where}: its path is number {n} of the scene's, and it knows only the first "
                                  f"{way.get('most', 126) + 1}: put it before the scene's other things that go along one",
         "path", "too-many-paths")
    return more + (n << way["at"])


def pushed(item, where):
    """A statue's way: "cells" squares, the way it's turned (its entry's x and z rotations)"""
    n = item.get("cells", 1)
    need(isinstance(n, int) and not isinstance(n, bool) and 0 <= n <= 15, f"{where}: it goes 0 to 15 squares", "cells")
    return {"x": n, "z": {90: 0, 270: 1, 0: 2, 180: 3}[round(item.get("yaw", 0) / 90) * 90 % 360]}


def ceiling_of(room, item):
    """How far over its spot the ceiling is"""
    if room is None or not getattr(room, "ceiling", False):
        return OPEN_SKY
    return max(0, room.top - item["pos"][1])
