"""
The puzzles part (the runtime's En_Maker_Event, maker/runtime/parts/puzzles.py, and the game's own puzzle pieces and
enemies by name): what a room's `put` list can have for a dungeon.

The event, a record of MOD_MAKER_TABLE_EVENTS (ModMakerEventRec), the actor's params its index, unseen where it stands:
  {"kind": "event", "pos": [x, y, z],
   "when": {"flags": [FLAG, ...], "any": false,          up to 4 flags: all of them set (or any one, "any": true)
            "cleared": true | "room name",                a room's enemies all beaten (true: the event's own room)
            "beaten": [x0, z0, x1, z1] | [x0, y0, z0, x1, y1, z1],   no foe left of a part of the room: none in it,
                                                          and none that was put there gone after Link
            "inside": [x0, z0, x1, z1] | [x0, y0, z0, x1, y1, z1],   Link inside a box (4 numbers: from the floor up)
            "after": seconds},                            what it asks held this long, in a row (20 frames a second)
   "then": {"set": FLAG} | {"clear": FLAG} | {},          what it does to a flag
   "chime": true,                                         the solved chime as it happens
   "look": {"at": [x, y, z], "seconds": 3},               a short look at a spot as it happens (or "look": [x, y, z])
   "cutscene": "a cutscene's name",                      a cutscene of the project's played as it happens (cutscenes.py;
                                                          never with a look)
   "every": false}                                        every time its condition comes to hold again (else once)
A FLAG is a project flag's name or {"switch": n} (as makerkit's flags are: {"chest": n}, {"collectible": n},
{"cleared": room}). Its saved state is its flag: a once event that sets its flag is done whenever its flag is set. With
nothing in "when", it happens as Link comes into its room ("after" later).

The game's own pieces, each the game's actor with its params built from its fields (the numbers from the runtime's
manifest, read from the game's own headers; "flag" a switch flag of the scene, a number or {"switch": n}):
  {"kind": "switch", "flag": n, "mode": "once" | "toggle" | "hold", "big": false}     a floor switch (Obj_Switch)
  {"kind": "switch", "type": "crystal" | "eye", "flag": n, "mode": "once" | "toggle"}  its crystal, set by anything that
                                                                                       strikes it, or its eye, by an
                                                                                       arrow ("on": "wall")
  {"kind": "chest", "item": "GI_RUPEE_RED", "flag": n, "size": "small" | "big",        a chest (En_Box): what it holds by
   "appear": {"switch": n} | "cleared", "falls": false, "yaw": 0}                      the game's get-item name, or one
                                                                                       of the project's own items by
                                                                                       its id or name; its chest flag
                                                                                       (0 to 31), appearing on a switch
                                                                                       flag or the room's clear (one
                                                                                       that "falls" falls in from its
                                                                                       pos, up in the air, to the floor
                                                                                       under it); its yaw the way its
                                                                                       front faces (Link opens it
                                                                                       there)
  {"kind": "pot", "drop": "rupee_green", "flag": n}                                    a pot (Obj_Tsubo)
  {"kind": "crate", "big": false, "drop": "rupee_green", "flag": n}                    a crate (Obj_Kibako, _Kibako2):
                                                                                       a small one breaks to the
                                                                                       sword, a big one only to a
                                                                                       bomb, a powder keg or a
                                                                                       Goron's punch
  {"kind": "torch", "lit": "lit" | "unlit" | "by_switch" | "sets_switch", "flag": n}  a torch (Obj_Syokudai): lit
                                                                                       from the start, unlit (Link
                                                                                       can light it), lit while its
                                                                                       switch flag is set, or setting
                                                                                       it once Link lights it
  {"kind": "block", "size": "small" | "medium" | "large", "gone_on": n | "appears_on": n}   a push block (Obj_Oshihiki):
                                                                                       Link grabs it (A) and pushes or
                                                                                       pulls it 60 a time; a small one
                                                                                       in any form, a medium or large
                                                                                       one only with a Zora's or a
                                                                                       Goron's strength
  {"kind": "enemy", "enemy": "keese", "variant": "normal"}                             an enemy (ENEMIES below); one of
                                                                                       Ocarina's that flies along a path
                                                                                       (oot_actors.PATHS) has a "path"
                                                                                       (rooms.py), round and round
  {"kind": "pickup", "item": "rupee_red", "flag": n}                                   a pickup (En_Item00) on the floor
Small keys and the boss key, the game's own, only in a room of the project's scenes: a chest's "GI_KEY_SMALL" or
"GI_KEY_BOSS" ("size": "ornate", the game's boss key chest, if it likes), a pickup's "small_key" (its "flag" keeps it
taken). Each scene counts its own (a key from one opens doors of that one: maker/runtime/src/mod_maker_keys.h); a door
locked by one is the scene's {"lock": {"key": n}} (makerkit/scene.py), and the key counter shows in a scene with one.
A pot's, a crate's and a pickup's "flag" is a collectible flag (1 to 127: once taken, it's gone for the cycle; none,
taken again each visit). The floor switch, the push block and a dungeon pot need the dungeon keep: their scene's kind is
"dungeon". The game ties maps and compasses to its own dungeons: a chest holds neither.
A chest of one of the project's items is the runtime's (En_Maker_Item's chest kind, maker/runtime/src/overlays/actors/
ovl_En_Maker_Item/z_en_maker_item.h): the game's own chest from OBJECT_BOX, solid as En_Box is, opened with the kit's
chest of the mod's (ModChestMod: the item held up with its "about" box), its opened kept by its chest flag as En_Box's;
the game's En_Box can't hold one (its item is a get-item of the game's in 7 bits of its params, and Player has no
get-item row for a mod item). Every other key is En_Box's, read the same, with the same rules.
"""

import math
import struct

from ..base import MakerError, at, guard, need, warn
from .. import oot_actors
from . import items as items_part

FRAMES_A_SECOND = 20  # The game's update rate (R_UPDATE_RATE 3: 60 / 3)
INSIDE_BELOW, INSIDE_ABOVE = 100, 300  # A 4-number box's height round the room's floor
LOOK_SECONDS = 3.0
FALL_FROM_MIN = 60  # A falling chest's pos at least this far over its room's floor (it falls from there)

# A pot's or crate's drop: its row of the game's drop table (D_801AE194, z_en_item00.c: func_800A8150's index)
DROPS = {"nothing": 0, "rupee_green": 1, "rupee_blue": 2, "rupee_red": 4, "rupee_purple": 5, "rupee_huge": 7,
         "heart": 10, "hearts_3": 11, "heart_piece": 12, "magic_small": 14, "magic_big": 15, "fairy": 17,
         "deku_nuts": 19, "bombs": 21, "deku_stick": 25, "arrows_10": 30, "arrows_30": 31}

# A pickup's item (ITEM00_*, z_en_item00.h)
PICKUPS = {"rupee_green": "ITEM00_RUPEE_GREEN", "rupee_blue": "ITEM00_RUPEE_BLUE", "rupee_red": "ITEM00_RUPEE_RED",
           "rupee_purple": "ITEM00_RUPEE_PURPLE", "rupee_huge": "ITEM00_RUPEE_HUGE", "heart": "ITEM00_RECOVERY_HEART",
           "heart_piece": "ITEM00_HEART_PIECE", "magic_small": "ITEM00_MAGIC_JAR_SMALL",
           "magic_big": "ITEM00_MAGIC_JAR_BIG", "deku_nut": "ITEM00_DEKU_NUTS_1", "deku_nuts": "ITEM00_DEKU_NUTS_10",
           "deku_stick": "ITEM00_DEKU_STICK", "bombs": "ITEM00_BOMBS_A", "arrows_10": "ITEM00_ARROWS_10",
           "arrows_30": "ITEM00_ARROWS_30", "small_key": "ITEM00_SMALL_KEY"}
# What only a room of the project's own scenes may hold: the keys, counted on its scene's own dungeon index (in a room
# of the game's, the game's index, or none, would count them)
KEY_CHEST_ITEMS = ("GI_KEY_SMALL", "GI_KEY_BOSS")
KEY_PICKUPS = ("small_key",)

# The enemies: (actor, its object, {variant: params, a name of its header's or a number}, the first variant's the
# default). The numbers are what the game's own rooms put there, each switch flag and range its "none" (0xFF, 0x7F or
# 0x3F, as its Init reads it), so none waits on a flag or stays beaten by one
ENEMIES = {
    "keese": ("ACTOR_EN_FIREFLY", "OBJECT_FIREFLY", {"normal": "KEESE_NORMAL_FLY", "perched": "KEESE_NORMAL_PERCH",
                                                      "fire": "KEESE_FIRE_FLY", "ice": "KEESE_ICE_FLY"}),
    "chuchu": ("ACTOR_EN_SLIME", "OBJECT_SLIME", {"blue": "EN_SLIME_TYPE_BLUE", "green": "EN_SLIME_TYPE_GREEN",
                                                  "yellow": "EN_SLIME_TYPE_YELLOW", "red": "EN_SLIME_TYPE_RED"}),
    "deku_baba": ("ACTOR_EN_DEKUBABA", "OBJECT_DEKUBABA", {"normal": "DEKUBABA_NORMAL", "big": "DEKUBABA_BIG"}),
    "mini_baba": ("ACTOR_EN_KAREBABA", "OBJECT_DEKUBABA", {"mini": "KAREBABA_MINI"}),
    "skulltula": ("ACTOR_EN_ST", "OBJECT_ST", {"normal": 0x003F}),
    "guay": ("ACTOR_EN_CROW", "OBJECT_CROW", {"normal": "GUAY_TYPE_NORMAL"}),
    "wolfos": ("ACTOR_EN_WF", "OBJECT_WF", {"normal": 0xFF00, "white": 0xFF01}),
    "stalchild": ("ACTOR_EN_SKB", "OBJECT_SKB", {"normal": 0x0000}),
    "tektite": ("ACTOR_EN_TITE", "OBJECT_TITE", {"red": 0xFFFF, "blue": 0xFFFE}),
    "leever": ("ACTOR_EN_NEO_REEBA", "OBJECT_RB", {"small": 0x00FF, "big": 0x80FF}),
    "boe": ("ACTOR_EN_MKK", "OBJECT_MKK", {"black": 0xFF00, "white": 0xFF01}),
    "bubble": ("ACTOR_EN_BB", "OBJECT_BB", {"normal": 0xFFFF}),
    "bad_bat": ("ACTOR_EN_BAT", "OBJECT_BAT", {"flying": 0xFF01, "perched": 0xFF9F, "swarm": 0xFF04}),
    "real_bombchu": ("ACTOR_EN_RAT", "OBJECT_RAT", {"normal": 0x0028}),
    "snapper": ("ACTOR_EN_KAME", "OBJECT_TL", {"normal": 0x0000}),
    "hiploop": ("ACTOR_EN_PP", "OBJECT_PP", {"masked": 0x0000, "bare": 0x0001}),
    "dragonfly": ("ACTOR_EN_GRASSHOPPER", "OBJECT_GRASSHOPPER", {"normal": 0x0000}),
    "giant_bee": ("ACTOR_EN_BEE", "OBJECT_BEE", {"normal": 0x0000}),
    "mad_scrub": ("ACTOR_EN_DEKUNUTS", "OBJECT_DEKUNUTS", {"hides": 0xFF00, "stays": 0xFF02}),
    "nejiron": ("ACTOR_EN_BAGUO", "OBJECT_GMO", {"normal": 0x0000}),
    "eeno": ("ACTOR_EN_SNOWMAN", "OBJECT_SNOWMAN", {"small": 0xFF00, "big": 0xFF01}),
    "freezard": ("ACTOR_EN_FZ", "OBJECT_FZ", {"still": 0x0002, "turns": 0x8002, "rises": 0x4002}),
    "like_like": ("ACTOR_EN_RR", "OBJECT_RR", {"normal": 0x0000}),
    "armos": ("ACTOR_EN_AM", "OBJECT_AM", {"normal": 0xFFFF}),
    "beamos": ("ACTOR_EN_VM", "OBJECT_VM", {"near": 0x0500, "far": 0x0800}),
    "death_armos": ("ACTOR_EN_FAMOS", "OBJECT_FAMOS", {"normal": 0x00FF}),
    "poe": ("ACTOR_EN_POH", "OBJECT_PO", {"normal": 0x00FF}),
    "redead": ("ACTOR_EN_RD", "OBJECT_RD", {"standing": 0x7F01, "crouching": 0x7F05, "clapping": 0x7F06,
                                             "spinning": 0x7F07}),
    "gibdo": ("ACTOR_EN_RD", "OBJECT_RD", {"normal": 0xFFFE}),
    "wallmaster": ("ACTOR_EN_WALLMAS", "OBJECT_WALLMASTER", {"near": 0x0001, "waits": 0x0000}),
    "floormaster": ("ACTOR_EN_FLOORMAS", "OBJECT_WALLMASTER", {"normal": 0x0000}),
    "dodongo": ("ACTOR_EN_DODONGO", "OBJECT_DODONGO", {"small": 0x0000, "big": 0x0001}),
    "peahat": ("ACTOR_EN_PEEHAT", "OBJECT_PH", {"normal": 0x0000}),
    "dinolfos": ("ACTOR_EN_DINOFOS", "OBJECT_DINOFOS", {"normal": 0x0000}),
    "iron_knuckle": ("ACTOR_EN_IK", "OBJECT_IK", {"silver": 0xFF01, "black": 0xFF02, "white": 0xFF03}),
    "poe_sister": ("ACTOR_EN_PO_SISTERS", "OBJECT_PO_SISTERS", {"red": 0x0100, "blue": 0x0200, "green": 0x0300,
                                                                 "purple": 0x0000}),
    "big_poe": ("ACTOR_EN_BIGPO", "OBJECT_BIGPO", {"normal": 0xFF00}),
    "garo_master": ("ACTOR_EN_JSO2", "OBJECT_JSO", {"normal": 0x0001}),
    "takkuri": ("ACTOR_EN_THIEFBIRD", "OBJECT_THIEFBIRD", {"normal": 0x0000}),
    "octorok": ("ACTOR_EN_OKUTA", "OBJECT_OKUTA", {"normal": 0xFF00}),
    "shellblade": ("ACTOR_EN_SB", "OBJECT_SB", {"normal": 0x0000}),
    "skullfish": ("ACTOR_EN_PR2", "OBJECT_PR", {"normal": 0x0102, "calm": 0x0000}),
    "desbreko": ("ACTOR_EN_PR", "OBJECT_PR", {"normal": 0x0F00}),
    "dexihand": ("ACTOR_EN_WDHAND", "OBJECT_WDHAND", {"normal": 0x1932}),
    "lily_pad": ("ACTOR_EN_RAF", "OBJECT_RAF", {"normal": 0x0F7F}),
    # Ocarina of Time's own, by that game's code (oot_actors.py: its actor there, its object the project's)
    **{name: (actor, None, variants) for name, (actor, variants) in oot_actors.ENEMIES.items()},
}

# Obj_Switch (z_obj_switch.h): params (flag << 8) | (subtype << 4) | type. (Its crystal that can be locked on is never
# made: Init leaves it without its colours' animation, which its Draw reads)
SWITCH_TYPES = {"floor": "OBJSWITCH_TYPE_FLOOR", "crystal": "OBJSWITCH_TYPE_CRYSTAL", "eye": "OBJSWITCH_TYPE_EYE"}
SWITCH_MODES = {"once": "OBJSWITCH_SUBTYPE_ONCE", "toggle": "OBJSWITCH_SUBTYPE_TOGGLE", "hold": "OBJSWITCH_SUBTYPE_RESET"}
# Obj_Syokudai (z_obj_syokudai.h): params (type << 12) | lit 0x800 | (group size << 7) | flag
TORCH_LIT = {"by_switch": ("OBJ_SYOKUDAI_TYPE_SWITCH_CAUSES_FLAME", 0),
             "sets_switch": ("OBJ_SYOKUDAI_TYPE_FLAME_CAUSES_SWITCH", 0),
             "lit": ("OBJ_SYOKUDAI_TYPE_NO_SWITCH", 0x800), "unlit": ("OBJ_SYOKUDAI_TYPE_NO_SWITCH", 0)}
# A torch's group (params bits 7-10): Obj_Syokudai reads its switch flag in play only with one, so a torch lit by its
# switch is a group of one (it lights as the flag is set, and goes out if it's cleared); one that sets its flag is none
# (lit, it sets the flag at once)
TORCH_GROUP_OF_ONE = 1 << 7
# Obj_Oshihiki (z_obj_oshihiki.h): params (flag << 8) | (colour << 4) | kind; kinds 0-2 (its sizes) are gone once their
# switch flag is set, 3-5 there only once it is; a flag byte of 0x80 or more is none
BLOCK_SIZES = {"small": 0, "medium": 1, "large": 2}
BLOCK_NO_FLAG = 0xFF
# Obj_Tsubo (z_obj_tsubo.h): params (flag << 9) | (type << 7) | drop; type 2 the pot of OBJECT_TSUBO (any scene)
POT_TYPE = 2
# Obj_Kibako (z_obj_kibako.h): params (bank << 15) | (flag << 8) | drop; bank 1 its own object, OBJECT_KIBAKO
CRATE_BANK = 1


def prepare(ctx):
    ctx.declare("MOD_MAKER_TABLE_EVENTS", "ModMakerEventRec")
    for kind, put in (("event", put_event), ("switch", put_switch), ("chest", put_chest), ("pot", put_pot),
                      ("crate", put_crate), ("torch", put_torch), ("block", put_block), ("enemy", put_enemy),
                      ("pickup", put_pickup)):
        ctx.kinds[kind] = put
    ctx.puzzles_enemies = {}  # (scene, room index) -> enemies put there (for an event's "cleared")
    ctx.puzzles_cleared = []  # (scene, room index, where, its path) of each event or chest asking for a room's clear
    ctx.puzzles_waiting = []  # (scene, room index, where, its path, who it waits for: oot_actors.WAITS_FOR)


def finish(ctx):
    for scene, room, where, path in ctx.puzzles_cleared:
        if not ctx.puzzles_enemies.get((scene, room)):
            with at(path=path):
                warn(f"{where}: it waits for room {room} of scene {scene!r} to be cleared, and no enemy is put there "
                     "(the game clears a room as its last enemy is beaten: with none, never)", code="clear-no-enemy")
    for scene, room, where, path, other in ctx.puzzles_waiting:
        if other not in ctx.puzzles_enemies[scene, room]:
            with at(path=path):
                warn(f"{where}: it stays in the ground until a hand of its ({other!r}) has hold of Link, and there's none "
                     f"in room {room} of scene {scene!r}", code="no-hands")


# ------------------------------------------------------------------------------------------------------------- helpers

def switch_flag(ref, where, what="its flag", key="flag"):
    """A switch flag of the scene: n or {"switch": n} (0 to 127); `key` where it's read (its problems' path)"""
    if isinstance(ref, dict) and set(ref) == {"switch"}:
        ref = ref["switch"]
    need(isinstance(ref, int) and not isinstance(ref, bool), f"{where}: {what} is a switch flag of the scene's: a "
                                                              "number, or {\"switch\": n} (the game's pieces read "
                                                              "only those)", key, "switch-flag")
    need(0 <= ref <= 0x7F, f"{where}: a switch flag is 0 to 127", key, "switch-flag")
    return ref


def flag_from_start(ctx, where, key="flag"):
    """The scene's switch flag that's set as Link comes into it (the runtime does it: its ModMakerScene's `on`), for what
    the game has appear on one: the last of the cycle's that nothing in the scene's project names"""
    rt, scene = ctx.runtime, ctx.scene
    need(scene is not None, f"{where}: in a scene of the game's it needs a switch flag (\"{key}\")", key, "prop-flag")
    if not scene.on:
        need(rt.has("MOD_MAKER_SCENE_ON"), f"{where}: one that's there from the start needs a newer runtime (build it "
                                           "again), or a switch flag", key, "runtime-old")
        named = set(flags_named(scene.desc))
        scene.on = next((n for n in range(rt.value("MOD_MAKER_SCENE_ON"), 0, -1) if n not in named), 0)
        need(scene.on, f"{where}: the scene's switch flags are all used, and it needs one of its own to be there from "
                       f"the start: free one of 1 to {rt.value('MOD_MAKER_SCENE_ON')}", key, "switch-flag")
    return scene.on


FLAG_KEYS = {"switch", "flag", "key", "sets", "appear", "appears_on", "gone_on", "moves_on", "stops_on"}


def flags_named(v):
    """Every number a scene's description gives as a switch flag, or may (a pot's is a collectible's: no matter)"""
    if isinstance(v, dict):
        for k, x in v.items():
            if k in FLAG_KEYS and isinstance(x, int):
                yield x
            else:
                yield from flags_named(x)
    elif isinstance(v, list):
        for x in v:
            yield from flags_named(x)


def collectible_flag(item, where):
    n = item.get("flag")
    if n is None:
        return 0
    if isinstance(n, dict) and set(n) == {"collectible"}:
        n = n["collectible"]
    need(isinstance(n, int) and 1 <= n <= 0x7F, f"{where}: its flag is a collectible flag of the scene's, 1 to 127 "
                                                "(none: taken again each visit)", "flag", "collectible-flag")
    return n


def value_of(rt, name):
    """A variant's params by a runtime's manifest: a number, or a name of the game's headers"""
    return name if isinstance(name, int) else rt.value(name)


def value(ctx, name, where):
    if isinstance(name, int):
        return name
    need(ctx.runtime.has(name), f"{where}: this runtime doesn't know {name} (build it again)", code="runtime-old")
    return ctx.runtime.value(name)


def in_dungeon(ctx, where, what):
    """A piece of the dungeon keep's: only in a maker scene whose kind is "dungeon" (its special files load the keep)"""
    need(ctx.room is not None, f"{where}: {what} is put only in a room of the project's own scenes", "kind",
         "maker-scene-only")
    need(ctx.scene.kind == "dungeon", f"{where}: {what} needs the dungeon keep: scene {ctx.scene.name!r}'s kind is "
                                      "\"dungeon\"", "kind", "dungeon-only")


def choice(item, key, options, default, where):
    v = item.get(key, default)
    need(v in options, f"{where}: its {key} is one of {', '.join(str(o) for o in options)}", key)
    return v


# ------------------------------------------------------------------------------------------------------------- event

def put_event(ctx, item, where):
    rt = ctx.runtime
    when = item.get("when") or {}
    need(isinstance(when, dict), f"{where}: an event's \"when\" is {{\"flags\": [...], \"cleared\": ..., \"beaten\": "
                                 "[...], \"inside\": [...], \"after\": seconds}", "when")
    unknown = set(when) - {"flags", "any", "cleared", "beaten", "inside", "after"}
    need(not unknown, f"{where}: an event's \"when\" has no {', '.join(sorted(unknown))}", ["when", min(unknown or [""])])
    bits = 0
    flags = when.get("flags") or []
    need(isinstance(flags, list), f"{where}: its flags are a list", ["when", "flags"])
    limit = rt.value("EN_MAKER_EVENT_FLAGS_MAX")
    need(len(flags) <= limit, f"{where}: an event asks at most {limit} flags", ["when", "flags"])
    if flags:
        bits |= rt.value("EN_MAKER_EVENT_WHEN_FLAGS")
    flag_bytes = b"".join(ctx.flag_bytes(f, f"{where}'s flag {k}", ["when", "flags", k]) for k, f in enumerate(flags))
    flag_bytes += ctx.flag_bytes(None, where) * (limit - len(flags))
    room = 0
    if when.get("cleared") not in (None, False):
        bits |= rt.value("EN_MAKER_EVENT_WHEN_CLEARED")
        with at("when", "cleared"):
            room = cleared_room(ctx, when["cleared"], where)
    box = foes = (0, 0, 0, 0, 0, 0)
    if when.get("inside") is not None:
        bits |= rt.value("EN_MAKER_EVENT_WHEN_INSIDE")
        with at("when", "inside"):
            box = inside_box(ctx, when["inside"], where)
    if when.get("beaten") is not None:
        need(rt.has("EN_MAKER_EVENT_WHEN_BEATEN"), f"{where}: this runtime has no events that wait for a part of a "
                                                    "room's foes (build it again)", ["when", "beaten"], "runtime-old")
        bits |= rt.value("EN_MAKER_EVENT_WHEN_BEATEN")
        with at("when", "beaten"):
            foes = inside_box(ctx, when["beaten"], where, "beaten")
    after = int(round(float(when.get("after", 0)) * FRAMES_A_SECOND))
    need(0 <= after <= 0xFFFF, f"{where}: its \"after\" is 0 to {0xFFFF // FRAMES_A_SECOND} seconds", ["when", "after"])
    then = item.get("then") or {}
    need(isinstance(then, dict) and len(then) <= 1 and set(then) <= {"set", "clear"},
         f"{where}: an event's \"then\" is {{\"set\": FLAG}}, {{\"clear\": FLAG}} or {{}}", "then")
    act, target, then_key = rt.value("EN_MAKER_EVENT_ACT_NONE"), None, "then"
    if "set" in then:
        act, target, then_key = rt.value("EN_MAKER_EVENT_ACT_SET"), then["set"], ["then", "set"]
        need(target is not None, f"{where}: what it sets is a flag", then_key)
    elif "clear" in then:
        act, target, then_key = rt.value("EN_MAKER_EVENT_ACT_CLEAR"), then["clear"], ["then", "clear"]
        need(target is not None, f"{where}: what it clears is a flag", then_key)
    look = item.get("look")
    look_at, look_frames = (0, 0, 0), 0
    if look is not None:
        if isinstance(look, (list, tuple)):
            look = {"at": look}
        need(isinstance(look, dict) and isinstance(look.get("at"), (list, tuple)) and len(look["at"]) == 3,
             f"{where}: its look is {{\"at\": [x, y, z], \"seconds\": n}}", "look")
        look_at = tuple(int(v) for v in look["at"])
        look_frames = int(round(float(look.get("seconds", LOOK_SECONDS)) * FRAMES_A_SECOND))
        lo, hi = rt.value("EN_MAKER_EVENT_LOOK_MIN"), rt.value("EN_MAKER_EVENT_LOOK_MAX")
        need(lo <= look_frames <= hi, f"{where}: a look lasts {lo / FRAMES_A_SECOND:g} to {hi / FRAMES_A_SECOND:g} "
                                      "seconds", ["look", "seconds"])
    rec = struct.pack(">BBBB", bits, len(flags), 1 if when.get("any") else 0, 1 if item.get("every") else 0)
    rec += flag_bytes
    rec += struct.pack(">3h3h", *box)
    rec += struct.pack(">BBH", room, act, after)
    rec += ctx.flag_bytes(target, f"{where}'s \"then\"", then_key)
    rec += struct.pack(">BBH3h", 1 if item.get("chime", True) else 0, 1 if look is not None else 0, look_frames,
                       *look_at)
    cutscene = 0
    if item.get("cutscene") is not None:
        need(look is None, f"{where}: an event has a look or a cutscene, not both", "cutscene", "event.cutscene")
        need(rt.has("offsetof(ModMakerEventRec, cutscene)"), f"{where}: this runtime has no cutscenes (build it "
                                                              "again)", "cutscene", "runtime-old")
        from . import cutscenes
        cutscene = cutscenes.index_of(ctx, item.get("cutscene"), where) + 1
        cs = ctx.project["cutscenes"][cutscene - 1]
        need(ctx.room is not None, f"{where}: a cutscene plays from an event in a room of the project's own scenes",
             "cutscene", "event.cutscene")
        need(cs.get("scene") == ctx.scene.name, f"{where}: cutscene {item.get('cutscene')!r} "
             f"happens in scene {cs.get('scene')!r}, not this one", "cutscene", "event.cutscene")
        ctx.at_run_time(rt.actor("ACTOR_EN_MAKER_CUTSCENE"))
    rec += struct.pack(">Bx3h3h", cutscene, *foes)
    index = ctx.record("MOD_MAKER_TABLE_EVENTS", rec)
    return rt.actor("ACTOR_EN_MAKER_EVENT"), index, 0


def cleared_room(ctx, ref, where):
    """The room an event's or a chest's "cleared" names: true (its own), a room's name (of its scene), or a number (a
    room of the game's, in a place)"""
    if ctx.room is not None:
        room = ctx.room if ref is True else ctx.scene.room(ref, where)
        ctx.puzzles_cleared.append((ctx.scene.name, room.index, where, _path()))
        return room.index
    need(isinstance(ref, int) and not isinstance(ref, bool) and 0 <= ref < 32,
         f"{where}: in a room of the game's, \"cleared\" names its room by number (0 to 31)")
    return ref


def _path():
    from ..base import report
    return report().keys() if report() else []


def inside_box(ctx, box, where, key="inside"):
    need(isinstance(box, (list, tuple)) and len(box) in (4, 6), f"{where}: \"{key}\" is [x0, z0, x1, z1] or "
                                                                "[x0, y0, z0, x1, y1, z1]", code="event.inside")
    if len(box) == 4:
        floor = ctx.room.y if ctx.room is not None else 0
        x0, z0, x1, z1 = (int(v) for v in box)
        y0, y1 = floor - INSIDE_BELOW, floor + INSIDE_ABOVE
    else:
        x0, y0, z0, x1, y1, z1 = (int(v) for v in box)
    need(x0 < x1 and y0 < y1 and z0 < z1, f"{where}: \"inside\"'s box goes from its low corner to its high one",
         code="event.inside")
    return (x0, y0, z0, x1, y1, z1)


# ------------------------------------------------------------------------------------------------------------- pieces

def put_switch(ctx, item, where):
    what = choice(item, "type", SWITCH_TYPES, "floor", where)
    in_dungeon(ctx, where, "a floor switch" if what == "floor" else f"the game's {what} switch")
    mode = choice(item, "mode", SWITCH_MODES, "once", where)
    kind = SWITCH_TYPES[what]
    if what != "floor":
        need(mode != "hold", f"{where}: only a floor switch is held down (a crystal or an eye is struck once, or on and "
                             "off)", "mode", "switch-hold")
        need(not item.get("big"), f"{where}: only a floor switch has a big one", "big", "switch-big")
    elif item.get("big"):
        kind = "OBJSWITCH_TYPE_FLOOR_LARGE"
    flag = switch_flag(item.get("flag"), where)
    params = (flag << 8) | (value(ctx, SWITCH_MODES[mode], where) << 4) | value(ctx, kind, where)
    return ctx.runtime.actor("ACTOR_OBJ_SWITCH"), params, ctx.runtime.object("GAMEPLAY_DANGEON_KEEP")


def put_chest(ctx, item, where):
    rt = ctx.runtime
    name = item.get("item")
    own = isinstance(name, str) and not name.startswith("GI_")
    if own:
        # One of the project's own items: the runtime's chest of it (its En_Box holds only a get-item of the game's)
        need(hasattr(ctx, "item_slot") and rt.has("EN_MAKER_ITEM_CHEST"), f"{where}: this runtime has no chest for "
                                                                          "the project's items (build it again)",
             "item", "runtime-old")
        need(name in items_part.slots(ctx), f"{where}: a chest's item is a get-item name of the game's (GI_RUPEE_RED, "
                                            f"GI_HEART_PIECE...) or one of the project's items: there's none called "
                                            f"{name!r}", "item", "item-unknown")
        slot = ctx.item_slot(name, where, "item")
    else:
        need(isinstance(name, str) and rt.has(name), f"{where}: a chest's item is a get-item name of the game's this "
                                                     "runtime offers (GI_RUPEE_RED, GI_HEART_PIECE...: "
                                                     "maker/runtime/parts/puzzles.py's CHEST_ITEMS), or one of the "
                                                     "project's items by its id or name", "item", "gi-unknown")
        gi = rt.value(name)
        need(0 < gi <= 0x7F or rt.has("ENBOX_ITEM_HIGH"), f"{where}: this runtime has no chest for {name} (build it "
                                                          "again)", "item", "runtime-old")
        need(name not in KEY_CHEST_ITEMS or ctx.room is not None, f"{where}: a key ({name}) is put only in a room of "
                                                                  "the project's own scenes (each counts its own "
                                                                  "keys)", "item", "maker-scene-only")
    flag = item.get("flag")
    if isinstance(flag, dict) and set(flag) == {"chest"}:
        flag = flag["chest"]
    need(isinstance(flag, int) and 0 <= flag <= 0x1F, f"{where}: a chest's flag is a chest flag of the scene's, 0 to "
                                                      "31 (opened is kept for the cycle)", "flag", "chest-flag")
    size = choice(item, "size", ("small", "big", "ornate"), "small", where)
    appear = item.get("appear")
    plain = {}
    need(size != "ornate" or appear is None, f"{where}: the ornate chest (the game's boss key chest) is there from the "
                                             "start (only a small or big one appears)", "appear")
    if size == "ornate":
        kind = "ENBOX_TYPE_BIG_ORNATE"
    elif appear is None:
        kind = "ENBOX_TYPE_SMALL" if size == "small" else "ENBOX_TYPE_BIG"
    elif appear == "cleared":
        kind = "ENBOX_TYPE_SMALL_ROOM_CLEAR" if size == "small" else "ENBOX_TYPE_BIG_ROOM_CLEAR"
        if ctx.room is not None:
            ctx.puzzles_cleared.append((ctx.scene.name, ctx.room.index, where, _path() + ["appear"]))
    else:
        # Its switch flag is its entry's z rotation (ENBOX_GET_SWITCH_FLAG): a room of the project's scenes only
        need(ctx.room is not None, f"{where}: a chest that appears on a switch flag is put only in a room of the "
                                   "project's own scenes", "appear", "maker-scene-only")
        plain["z"] = switch_flag(appear, where, "what it appears on", "appear")
        falls = "_FALL" if item.get("falls") else ""
        # (En_Box drops a falling chest from where its entry is: up in the air, as the game's own are)
        if falls and isinstance(item.get("pos"), (list, tuple)) and len(item["pos"]) == 3 and \
                item["pos"][1] < ctx.room.y + FALL_FROM_MIN:
            warn(f"{where}: a chest that falls in falls from its pos: put it up in the air ({FALL_FROM_MIN} or more "
                 "over the floor), or it lands where it is", "pos", "chest-falls-low")
        kind = ("ENBOX_TYPE_SMALL_SWITCH_FLAG" if size == "small" else "ENBOX_TYPE_BIG_SWITCH_FLAG") + falls
    if own:
        # En_Maker_Item's chest kind: its fields as En_Box's kinds (z_en_maker_item.h), its slot as a pickup's
        appear_as = ("THERE" if appear is None else "CLEARED" if appear == "cleared" else
                     "FALLS" if item.get("falls") else "SWITCH")
        params = (rt.value("EN_MAKER_ITEM_CHEST") |
                  (rt.value(f"EN_MAKER_ITEM_APPEAR_{appear_as}") << rt.value("EN_MAKER_ITEM_CHEST_APPEAR_SHIFT")) |
                  (rt.value(f"EN_MAKER_ITEM_CHEST_{size.upper()}") << rt.value("EN_MAKER_ITEM_CHEST_SIZE_SHIFT")) |
                  (flag << rt.value("EN_MAKER_ITEM_CHEST_FLAG_SHIFT")) | slot)
        params -= 0x10000  # (its chest bit the top one: the game's params are signed, a place line's too)
        actor = rt.actor("ACTOR_EN_MAKER_ITEM")
    else:
        params = ((value(ctx, kind, where) & 0xF) << 12) | ((gi & 0x7F) << 5) | flag
        if gi > 0x7F:  # (its eighth bit its entry's x rotation: the runtime's own reading, runtime/parts/puzzles.py)
            plain["x"] = rt.value("ENBOX_ITEM_HIGH")
        actor = rt.actor("ACTOR_EN_BOX")
    # (its yaw is the way its front faces, where Link stands to open it: En_Box turns its model half round itself, and
    # the runtime's chest likewise; both draw OBJECT_BOX)
    out = (actor, params, rt.object("OBJECT_BOX"))
    return out + ({"plain": plain},) if plain else out


def put_pot(ctx, item, where):
    drop = choice(item, "drop", DROPS, "nothing", where)
    params = (collectible_flag(item, where) << 9) | (POT_TYPE << 7) | DROPS[drop]
    return ctx.runtime.actor("ACTOR_OBJ_TSUBO"), params, ctx.runtime.object("OBJECT_TSUBO")


def put_crate(ctx, item, where):
    rt = ctx.runtime
    drop = choice(item, "drop", DROPS, "nothing", where)
    flag = collectible_flag(item, where)
    if item.get("big"):
        params = (value(ctx, "OBJKIBAKO2_CONTENTS_COLLECTIBLE", where) << 15) | (flag << 8) | DROPS[drop]
        return rt.actor("ACTOR_OBJ_KIBAKO2"), params, rt.object("OBJECT_KIBAKO2")
    params = (CRATE_BANK << 15) | (flag << 8) | DROPS[drop]
    return rt.actor("ACTOR_OBJ_KIBAKO"), params, rt.object("OBJECT_KIBAKO")


def put_torch(ctx, item, where):
    lit = choice(item, "lit", TORCH_LIT, "lit", where)
    kind, start = TORCH_LIT[lit]
    none = value(ctx, "OBJ_SYOKUDAI_SWITCH_FLAG_NONE", where)
    if lit in ("by_switch", "sets_switch"):
        flag = switch_flag(item.get("flag"), where)
        need(flag != none, f"{where}: a torch's switch flag is 0 to {none - 1} (its {none} is none)", "flag")
    else:
        need("flag" not in item, f"{where}: a torch {lit} has no switch flag (one lit by its switch, \"by_switch\", or "
                                 "that sets it, \"sets_switch\", has)", "flag")
        flag = none
    group = TORCH_GROUP_OF_ONE if lit == "by_switch" else 0
    params = (value(ctx, kind, where) << 12) | start | group | flag
    return ctx.runtime.actor("ACTOR_OBJ_SYOKUDAI"), params, ctx.runtime.object("OBJECT_SYOKUDAI")


def put_block(ctx, item, where):
    in_dungeon(ctx, where, "a push block")
    size = choice(item, "size", BLOCK_SIZES, "medium", where)
    kind, flag = BLOCK_SIZES[size], BLOCK_NO_FLAG
    need(not ("gone_on" in item and "appears_on" in item), f"{where}: a block is gone on a switch or appears on one, "
                                                           "not both", "appears_on")
    if "gone_on" in item:
        flag = switch_flag(item["gone_on"], where, "what it's gone on", "gone_on")
    elif "appears_on" in item:
        flag, kind = switch_flag(item["appears_on"], where, "what it appears on", "appears_on"), kind + 3
    params = (flag << 8) | kind
    return ctx.runtime.actor("ACTOR_OBJ_OSHIHIKI"), params, ctx.runtime.object("GAMEPLAY_DANGEON_KEEP")


def begins(room, item, name, variant):
    """How far over its spot one of Ocarina's begins: as high as that game has it, where it's put on the floor"""
    x, y, z = item["pos"]
    floor = None if room is None else room.floor_at(x, z)
    if floor is None or abs(y - floor) >= 1:
        return 0
    under = oot_actors.HANGS.get(name, oot_actors.HANGS.get((name, variant)))
    over = min(room.top - floor, oot_actors.UNDER_THE_SKY) if not room.ceiling else room.top - floor
    if under is not None:
        return max(1, over - under)
    return min(oot_actors.UP.get(name, oot_actors.UP.get((name, variant), 0)), max(0, over - 40))


def rise(room, item):
    """The same for a picture of its room (preview.py): an enemy put there, whichever it is"""
    name = item.get("enemy")
    return begins(room, item, name, item.get("variant")) if isinstance(name, str) and name in oot_actors.ENEMIES else 0


TO_AND_FRO = 240  # How far one that flies along a path, and was given none, goes the way it looks (less at a wall)


def flight(ctx, item, name, variant, where):
    """The params' bits of the path one goes along"""
    way = oot_actors.PATHS.get((name, variant))
    if way is None:
        need(item.get("path") is None, f"{where}: this enemy doesn't go along a path", "path", "no-path")
        return 0
    need(ctx.room is not None, f"{where}: one that goes along a path is put only in a room of the project's own scenes",
         "path", "maker-scene-only")
    points, (at_, most, up) = item.get("path"), way
    (x, y, z), yaw = item["pos"], item.get("yaw", 0)
    if points is None:
        spots = [(round(x + far * math.sin(math.radians(yaw + turn))), round(z + far * math.cos(math.radians(yaw + turn))))
                 for turn in (0, 180, 90, 270) for far in (TO_AND_FRO, TO_AND_FRO // 2)]
        to = next((s for s in spots if ctx.room.floor_at(*s) is not None), spots[0])
        points = [(round(x), round(y), round(z)), (to[0], round(y), to[1])]
    else:
        floor = ctx.room.floor_at(x, z)
        points = [points[0]] + [(a, b + (0 if floor is None else round(y - floor)), c) for a, b, c in points[1:]]
    n = ctx.scene.path_number([(a, b + up, c) for a, b, c in points], where)
    need(n <= most, f"{where}: its path is number {n} of the scene's, and it knows only the first {most + 1}: put it "
                    "before the scene's other things that go along one", "path", "too-many-paths")
    return n << at_


def put_enemy(ctx, item, where):
    rt = ctx.runtime
    name = item.get("enemy")
    need(name in ENEMIES, f"{where}: its enemy is one of {', '.join(ENEMIES)}", "enemy")
    actor, obj, variants = ENEMIES[name]
    variant = choice(item, "variant", variants, next(iter(variants)), where)
    if ctx.room is not None:
        ctx.puzzles_enemies.setdefault((ctx.scene.name, ctx.room.index), []).append(name)
    if obj is None:  # (one of Ocarina of Time's own, by its own code)
        actor, (obj, *more) = ctx.objects.creature(actor, f"{where}'s enemy", "enemy")
        if name in oot_actors.SWIMS and ctx.room is not None:
            x, y, z = item["pos"]
            cell = ctx.room.grid.cells.get(ctx.room.grid.find(x, z))
            if cell is None or cell.water is None or cell.water <= y:
                warn(f"{where}: it lives in water, and there's none where it is: it's gone as Link comes in", "pos",
                     "no-water")
        if name in oot_actors.WAITS_FOR and ctx.room is not None:
            ctx.puzzles_waiting.append((ctx.scene.name, ctx.room.index, where, _path(), oot_actors.WAITS_FOR[name]))
        entry = {"objects": more, "up": begins(ctx.room, item, name, variant)}
        if name in oot_actors.WAITS:
            entry["plain"] = {"z": oot_actors.WAITS[name]}
        return rt.actor(actor), variants[variant] | flight(ctx, item, name, variant, where), rt.object(obj), entry
    need(item.get("path") is None, f"{where}: this enemy doesn't go along a path", "path", "no-path")
    return rt.actor(actor), value(ctx, variants[variant], where), rt.object(obj)


def put_pickup(ctx, item, where):
    name = choice(item, "item", PICKUPS, "rupee_green", where)
    need(name not in KEY_PICKUPS or ctx.room is not None, f"{where}: a key is put only in a room of the project's own "
                                                          "scenes (each counts its own keys)", "item", "maker-scene-only")
    params = (collectible_flag(item, where) << 8) | value(ctx, PICKUPS[name], where)
    # (a heart lying in a room is drawn from its own object, which the game's rooms with one list: unseen without it)
    return ctx.runtime.actor("ACTOR_EN_ITEM00"), params, ctx.runtime.object("OBJECT_GI_HEART") if name == "heart" else 0


__all__ = ["prepare", "finish", "MakerError"]
