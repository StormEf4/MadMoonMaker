#!/usr/bin/env python3
"""
The scene additions table (sPlaceLines, src/code/z_mod_place.c; src/mod_place.h): every line makes sense, where the
compiler can't see it (check.sh never runs the game).

- The table ends with its MODPLACE_NONE line, and each line before it has all its fields (and its condition all of
  its own);
- its scene is a real one (SCENE_*, not an unset id; the game's or the mod's own, src/mod_scenes.def), and its condition asks only what a place can: never ANY_SCENE,
  ROOM (the line's room is asked), STAGE, NOT_BEATEN or NEVER_BEATEN (a boss's), its room and stages 0, its flags of
  the kinds there are; a TRANSITION's never what Link wears (he isn't spawned yet when it's asked);
- its actors are in the actor table (not unset slots), an ADD's or a REPLACE's object is the one its actor's profile
  names (read from the actor's source), and a field its kind doesn't read is 0;
- its room is -1 or a room number, its places fit in the scene's units, its rotations are degrees, its flags its
  kind's;
- an ENTRANCE(scene, spawn) names a spawn its scene has (src/code/z_scene_table.c);
- an EXIT's exit is one of the scene's own (below MODPLACE_EXIT_FIRST), a DOOR's is its own (from MODPLACE_EXIT_FIRST,
  below MODPLACE_EXIT_FIRST + MODPLACE_EXIT_MAX), and no two lines of a scene send the same exit;
- a GROTTO (the room's grotto holes sent elsewhere) leads into a scene of the mod's own (tools/check_scenes.py: one
  whose way out is the way back), holds on every layer (MODCOND_ANY_LAYER) and is in a scene of the game's;
- an EXIT with MODPLACE_ARRIVE (Link landed at its pos, facing its rot's y, in its params' room) leads into a scene of
  the game's (the mod's have spawns of their own), and no other DOOR or EXIT line of its scene leads to its entrance
  (the module knows it by where Link goes);
- no two lines change one entry (the same actor at the same place in the same room), and a scene has at most
  SCENE_LINES_MAX lines;
- a solid piece put in (ACTOR_OBJ_MOD_SOLID, mod_solid.h) has MODSOLID_PARAMS(piece, flag, variant) for its params:
  a line of src/mod_solids.def, a switch flag (0 to 0x7F) or, with MODSOLID_PLACE_FLAG, a place flag's row name, and
  only the variant's names.
- an enemy's params given as MODENEMY_PARAMS(drop, flag, how) (mod_enemy.h) name one of the game's drop tables (0x00
  to 0x100 by 0x10) or MODENEMY_NO_DROP, a switch flag (0 to 0x7F) or, with MODENEMY_STAY_PLACE, a place flag's row
  name, and only the kit's names for how it stays dead and its own bits (MODENEMY_OWN(0 to 3)), never a number
  (enemy_params: check_scenes.py asks it of an enemy's Place in a room of the mod's own too).
- a room's list has at most UNDO_MAX SKIP and REPLACE lines (a line of room -1 counted in every room);
- an actor whose profile names a sub-keep (GAMEPLAY_FIELD_KEEP, GAMEPLAY_DANGEON_KEEP: Obj_Switch, Door_Ana...) is put
  only in a scene that loads it: a scene of the mod's by its description's keep, one of the game's (with the ROM) by its
  file's, on each layer and variant the line holds in.
- a remake of a game person (new-actor --remake, its `// Mod: remakes ACTOR_X` line) remakes an actor of the game's
  own, and a REPLACE line puts it in that actor's place (where it stands in for it: ModPlace_Is); one that sets Tatl's
  hint on it (ModTatl_SetHint) never keeps the vanilla flag ACTOR_FLAG_LOCK_ON_DISABLED in its FLAGS: Player reads a
  hint only off the actor Link's locked on to, and refuses a lock-on on one with that flag (remake_hint_errors).
With the user's ROM extracted (decomp/extracted), every line in a scene of the game's is also checked against it, on
each layer it's asked on: its room is one of the scene's; what an ADD or REPLACE puts in stands on the scene's floor (not
an exit's, a void or water) unless the line is MODPLACE_OFF_GROUND; a DOOR stands on flat, dry ground with room before
it on a side (a wall or something near it a note); in a scene with a DOOR or an EXIT line no actor names an exit from
MODPLACE_EXIT_FIRST (by its type: scenekit.EXIT_PARAMS, which every actor reading setupExitList must have a line of,
checked without the ROM), an EXIT's layers have an exit list and its index is one the scene's floors or actors name; each SKIP,
REPLACE and TRANSITION names exactly one entry of its room (or scene), a SKIP's or REPLACE's half-days meet its
entry's, an ARRIVE's spot is in a room of the scene it leads into, on flat, dry floor that's no exit, with no wall within
30 (scenekit.arrive_errors), a GROTTO's room (or scene) has a grotto hole into the game's grottos
(scenekit.grotto_holes), and the objects the ADD and REPLACE lines bring into a room fit its object space and leave the boss kit a
slot; a switch flag an ADD or REPLACE gives its actor (a solid piece's, an enemy's MODENEMY_STAY_SWITCH) that the
scene's own actors name too is a note, never an error (scenekit.flags_used: shared on purpose?). Without it, it says it skipped that (scripts/build.sh runs it with the ROM there).

Usage: check_places.py <mod dir> <decomp dir>
"""

import re
import sys
from pathlib import Path

import scenekit
from check_kit_calls import strip_c
from modelkit import PIECE_EXIT

KINDS = ("MODPLACE_NONE", "MODPLACE_ADD", "MODPLACE_SKIP", "MODPLACE_REPLACE", "MODPLACE_DOOR", "MODPLACE_EXIT",
         "MODPLACE_TRANSITION", "MODPLACE_DROP", "MODPLACE_GROTTO")
FIELDS = ("what", "room", "flags", "exit", "actorId", "newId", "params", "objectId", "pos", "rot", "newPos",
          "entrance", "cond")
COND = ("sceneId", "flags", "halfDays", "timeFrom", "timeTo", "forms", "mask", "need", "unless", "room", "spawn",
        "item", "stageMin", "stageMax")
# The fields each kind reads, besides what, room and cond (the rest must be 0)
READS = {
    "MODPLACE_ADD": {"flags", "actorId", "params", "objectId", "pos", "rot"},
    "MODPLACE_SKIP": {"actorId", "pos"},
    "MODPLACE_REPLACE": {"flags", "actorId", "newId", "params", "objectId", "pos", "newPos"},
    "MODPLACE_DOOR": {"flags", "exit", "pos", "rot", "entrance"},
    "MODPLACE_EXIT": {"flags", "exit", "entrance"},
    "MODPLACE_TRANSITION": {"flags", "actorId", "params", "pos"},
    "MODPLACE_DROP": {"actorId", "newId", "params", "pos"},
    "MODPLACE_GROTTO": {"entrance"},
}
# What an EXIT with MODPLACE_ARRIVE reads besides: where Link lands, his facing and his room
ARRIVE_READS = {"pos", "rot", "params"}
# What an EXIT with MODPLACE_WAY_BACK (a threshold's) reads besides: the spot Link comes back to and his facing
WAY_BACK_READS = {"pos", "rot"}
# The scenes where Player takes no floor exit of a threshold's index (Player_HandleExitsAndVoids, z_player.c: none
# from 6 in Goron Village, none from 3 in the Goron race and the Deku King's chamber; the swamp's limit, 0x15, is past it)
NO_THRESHOLD = ("SCENE_11GORONNOSATO", "SCENE_GORONRACE", "SCENE_DEKU_KING")
# The flags each kind takes
KIND_FLAGS = {"MODPLACE_ADD": {"MODPLACE_ALL_ROOMS", "MODPLACE_NOT_ENEMY", "MODPLACE_OFF_GROUND"},
              "MODPLACE_REPLACE": {"MODPLACE_OFF_GROUND"}, "MODPLACE_DOOR": {"MODPLACE_WAY_BACK"},
              "MODPLACE_EXIT": {"MODPLACE_ARRIVE", "MODPLACE_NEW_EXIT", "MODPLACE_WAY_BACK"},
              "MODPLACE_TRANSITION": {"MODPLACE_LEAVE_OUT"}}
# What a place's condition can't ask
NOT_FOR_PLACES = ("MODCOND_ANY_SCENE", "MODCOND_ROOM", "MODBOSSCOND_STAGE", "MODBOSSCOND_NOT_BEATEN",
                  "MODBOSSCOND_NEVER_BEATEN")
FLAG_KINDS = ("MOD_FLAG_NONE", "MOD_FLAG_SWITCH", "MOD_FLAG_CLEARED", "MOD_FLAG_CHEST",
              "MOD_FLAG_COLLECTIBLE", "MOD_FLAG_WEEK", "MOD_FLAG_SAVED", "MOD_FLAG_BYTE",
              "MODBOSS_FLAG_STAGE", "MODBOSS_FLAG_STORY", "MOD_FLAG_QUEST", "MOD_FLAG_FOREIGN")
# A story's stage asked by a place (MODBOSS_FLAG_STAGE): its id the kit's macro on a boss of the actor table and a
# stage by name, never numbers
STAGE_FLAG = re.compile(r"MODBOSS_STAGE_FLAG\(\s*(ACTOR_\w+)\s*,\s*([A-Z_][A-Z0-9_]*)\s*\)")
# A quest's step (MOD_FLAG_QUEST): its id the quest log's macro on a quest by name (check_quests.py checks the quest
# and its step)
QUEST_FLAG = re.compile(r"MOD_QUEST_FLAG\(\s*MOD_QUEST_\w+\s*,\s*(\d+|MODQUEST_DONE)\s*\)")
# A boss's story flag (MODBOSS_FLAG_STORY): its id the kit's packing of the boss, the lifetime and the flag, by name
STORY_FLAG = re.compile(r"MODBOSS_STORY_FLAG\(\s*ACTOR_\w+\s*,\s*MODBOSS_KEEP_(SESSION|CYCLE|FOREVER)\s*,\s*"
                        r"(MODBOSS_SAVE_\w+|MOD_\w+)\s*\)")
# A piece of another game (MOD_FLAG_FOREIGN): its id a line's name of src/mod_foreign.def
FOREIGN_LINE = re.compile(r"^\s*DEFINE_FOREIGN\(\s*\w+\s*,\s*(MOD_FOREIGN_\w+)\s*,", re.M)
ROOMS_MAX = 64
# What a DROP line drops: the mod's pickup (ovl_En_Mod_Pickup), its params a row of its table by name
DROP_ACTOR = "ACTOR_EN_MOD_PICKUP"
PICKUP = "src/overlays/actors/ovl_En_Mod_Pickup"
# The kit's solid pieces (src/mod_solid.h): their actor, and the names of a variant
SOLID_ACTOR = "ACTOR_OBJ_MOD_SOLID"
SOLID_VARIANTS = {"MODSOLID_PLACE_FLAG", "MODSOLID_HOLD", "MODSOLID_INVERT", "MODSOLID_ON_FLAG"}
# An enemy's params (src/mod_enemy.h): what each piece of its `how` (between the |s) may be, the kit's names only (a
# number would hide a place flag by number, or both kinds at once; MODENEMY_OWN's argument is its two bits)
ENEMY_HOW = re.compile(r"MODENEMY_STAY_SWITCH|MODENEMY_STAY_PLACE|MODENEMY_OWN\(\s*[0-3]\s*\)|0")


def foreign_pieces():
    """The names of src/mod_foreign.def's lines (MOD_FOREIGN_*)"""
    path = Path(__file__).resolve().parent.parent / "src/mod_foreign.def"
    return set(FOREIGN_LINE.findall(path.read_text())) if path.exists() else set()


def split_top(text, base=0):
    """[(offset, piece)] of `text` split at its commas outside brackets and parentheses"""
    out, depth, start = [], 0, 0
    for i, c in enumerate(text):
        if c in "({[":
            depth += 1
        elif c in ")}]":
            depth -= 1
        elif c == "," and depth == 0:
            out.append((base + start, text[start:i]))
            start = i + 1
    if text[start:].strip():
        out.append((base + start, text[start:]))
    return out


def parse_value(text):
    """A field: its text, or the list of a { ... }'s fields"""
    text = text.strip()
    if text.startswith("{") and text.endswith("}"):
        return [parse_value(p) for _, p in split_top(text[1:-1])]
    return " ".join(text.split())


def boss_names(mod):
    """The boss kit's names for the kit's general ones (src/mod_boss_names.h's `#define BOSS GENERAL` lines)"""
    return dict(re.findall(r"^#define (\w+) (\w+)$", (mod / "src/mod_boss_names.h").read_text(), re.M))


def general_names(mod, text):
    """`text` with the boss kit's names for the general ones read as the general names (MODBOSSCOND_ANY_LAYER as
    MODCOND_ANY_LAYER, MODBOSS_FLAG_SAVED as MOD_FLAG_SAVED...): a table may name either, and is checked by the
    general names. What's only a boss's (MODBOSSCOND_STAGE, MODBOSS_FLAG_STORY...) keeps its name"""
    names = boss_names(mod)
    return re.sub(r"\b(?:MODBOSS|ModBoss|gModBoss)\w*\b", lambda m: names.get(m.group(0), m.group(0)), text)


def read_lines(mod, path=None):
    """[(line number, {field: value})] of every line of sPlaceLines before its end (in z_mod_place.c, or `path`), and
    the errors found reading them"""
    path = path or mod / "src/code/z_mod_place.c"
    text = general_names(mod, strip_c(path.read_text()))
    m = re.search(r"static const ModPlaceLine sPlaceLines\[\] = \{(.*?)\n\};", text, re.S)
    if not m:
        return None, [f"{path}: can't find sPlaceLines (static const ModPlaceLine sPlaceLines[] = {{ ... }};)"]
    lines, errors, ended = [], [], False
    for off, piece in split_top(m.group(1), m.start(1)):
        number = text.count("\n", 0, off + len(piece) - len(piece.lstrip())) + 1
        value = parse_value(piece)
        where = f"src/code/z_mod_place.c:{number}"
        if ended:
            errors.append(f"{where}: a line after the table's end (MODPLACE_NONE): new lines go above it")
            continue
        if not isinstance(value, list) or not value:
            errors.append(f"{where}: not a line ({{ ... }})")
            continue
        if value[0] == "MODPLACE_NONE":
            ended = True
            continue
        if len(value) != len(FIELDS):
            errors.append(f"{where}: {len(value)} fields, a line has {len(FIELDS)} ({', '.join(FIELDS)})")
            continue
        line = dict(zip(FIELDS, value))
        cond = line["cond"]
        if not isinstance(cond, list) or len(cond) != len(COND):
            errors.append(f"{where}: its condition has {len(cond) if isinstance(cond, list) else 0} fields, a "
                          f"ModCond has {len(COND)} ({', '.join(COND)})")
            continue
        line["cond"] = dict(zip(COND, cond))
        lines.append((number, line))
    if not ended:
        errors.append("src/code/z_mod_place.c: sPlaceLines has no end line ({ MODPLACE_NONE }) last")
    return lines, errors


def defines(*paths):
    """{name: python expression} of the simple defines and numbered enum values of some headers"""
    out = {}
    for p in paths:
        text = Path(p).read_text()
        for name, value in re.findall(r"^#define (\w+) +([^/\n]+?)\s*(?://.*)?$", text, re.M):
            out[name] = value
        for value, name in re.findall(r"/\*\s*(0x[0-9A-Fa-f]+|\d+)\s*\*/\s*(\w+)\s*[,}]", text):
            out.setdefault(name, value)
    return out


class Values:
    """Evaluates a field's integer expression with the headers' defines"""

    def __init__(self, mod, decomp):
        self.decomp = decomp
        # (A scene of the mod's spawn by its name: z_mod_place.c includes its names, mod_scene_names.h)
        self.env = defines(mod / "src/mod_place.h", mod / "src/mod_boss_spawn.h", decomp / "include/z64actor.h",
                           *[f for f in (mod / scenekit.MOD_SCENE_NAMES,) if f.exists()])

    def __call__(self, expr):
        def name(m):
            n = m.group(0)
            if n in self.env:
                return f"({self(self.env[n])})"
            if n == "CLOCK_TIME":
                return n
            raise ValueError(n)
        if re.fullmatch(r"-?\s*(0x[0-9A-Fa-f]+|\d+)", expr.strip()):
            return int(expr.replace(" ", ""), 0)
        py = re.sub(r"\b[A-Za-z_]\w*\b", name, expr)
        py = re.sub(r"\b0x([0-9A-Fa-f]+)\b", lambda m: str(int(m.group(1), 16)), py)
        return int(eval(py, {"__builtins__": {}}, {"CLOCK_TIME": lambda h, m: (h * 60 + m) * 0x10000 // (24 * 60)}))


def names_in(expr):
    return set(re.findall(r"\b[A-Z_][A-Z0-9_]*\b", expr))


def place_flag_names(mod):
    """The place flags (an event's saved state, the save-flag registry's rows: mod_flags.h)"""
    return set(re.findall(r"^#define (MOD_PLACE_FLAG_\w+) \d+$", (mod / "src/mod_flags.h").read_text(), re.M))


def whole_byte_names(mod):
    """The save-flag registry's bytes that are one thing's whole (MOD_*_BYTE, mod_flags.h, no other name on its byte):
    what a MOD_FLAG_BYTE asks is not 0"""
    found = re.findall(r"^#define (MOD_\w+_BYTE) (\d+)$", (mod / "src/mod_flags.h").read_text(), re.M)
    return {name for name, at in found if [b for _, b in found].count(at) == 1}


def enemy_params(params, value, place_flags):
    """The errors of an enemy's params, MODENEMY_PARAMS(drop, flag, how) (a place line's, or a Place's in a room of a
    scene of the mod's own: check_scenes.py asks this too): one of the game's drop tables, a switch flag or a place
    flag by its row, and only the kit's names for how it stays dead (the macro masks what doesn't fit, unseen)"""
    m = re.fullmatch(r"\s*MODENEMY_PARAMS\s*\((.*)\)\s*", params, re.S)
    parts = [p.strip() for _, p in split_top(m.group(1))] if m else []
    if len(parts) != 3:
        return [f"params {params!r}: an enemy's are MODENEMY_PARAMS(drop, flag, how)"]
    drop, flag, how = parts
    errors = []

    def num(field, expr):
        try:
            return value(expr)
        except Exception as e:  # noqa: BLE001 (any name the headers don't define)
            errors.append(f"its {field} {expr!r} isn't a number the headers define ({e})")
            return 0

    hows = set()
    for piece in split_top(how.replace("|", ",")):
        piece = piece[1].strip()
        if not ENEMY_HOW.fullmatch(piece):
            errors.append(f"its how's {piece!r} isn't MODENEMY_STAY_SWITCH, MODENEMY_STAY_PLACE, MODENEMY_OWN(0 to 3) "
                          "or 0: the kit's names, never a number")
        hows.add(piece)
    if drop != "MODENEMY_NO_DROP":
        table = num("drop", drop)
        if not (0 <= table <= 0x100 and table % 0x10 == 0):
            errors.append(f"its drop {drop!r}: one of the game's drop tables, 0x00 to 0x100 by 0x10, or "
                          "MODENEMY_NO_DROP")
    if {"MODENEMY_STAY_SWITCH", "MODENEMY_STAY_PLACE"} <= hows:
        errors.append("it stays dead by a switch flag or a place flag, not both")
    if "MODENEMY_STAY_PLACE" in hows:
        if flag not in place_flags:
            errors.append(f"its flag {flag!r} is a place flag (MODENEMY_STAY_PLACE): name its row (MOD_PLACE_FLAG_*, "
                          "tools/mod_flags.py)")
    elif not 0 <= num("flag", flag) <= 0x7F:
        errors.append(f"its flag {flag!r}: a switch flag, 0 to 0x7F")
    return errors


def switch_flag(line, value):
    """The room's switch flag an ADD's or a REPLACE's new actor takes from its params (a solid piece's without
    MODSOLID_PLACE_FLAG, an enemy's with MODENEMY_STAY_SWITCH), or None"""
    if line["what"] not in ("MODPLACE_ADD", "MODPLACE_REPLACE"):
        return None
    actor = line["newId"] if line["what"] == "MODPLACE_REPLACE" else line["actorId"]
    flag = None
    m = re.fullmatch(r"MODSOLID_PARAMS\((\w+), (.+), (.+)\)", line["params"])
    if actor == SOLID_ACTOR and m and "MODSOLID_PLACE_FLAG" not in names_in(m.group(3)):
        flag = m.group(2)
    m = re.fullmatch(r"\s*MODENEMY_PARAMS\s*\((.*)\)\s*", line["params"], re.S)
    parts = [p.strip() for _, p in split_top(m.group(1))] if m else []
    if len(parts) == 3 and "MODENEMY_STAY_SWITCH" in names_in(parts[2]):
        flag = parts[1]
    try:
        return value(flag) if flag is not None else None
    except Exception:  # noqa: BLE001 (check() has reported it)
        return None


def shared_flag_note(where, flag, scene, used, layers):
    """A note (never an error) when the scene's own actors name the switch flag a line's actor takes (scenekit's
    flags_used, from their params): it may be shared on purpose (a gate opened by the room's own switch)"""
    who = sorted({f"{actor} ({at})" for layer in layers
                  for actor, at in used.get(layer, {}).get("switch", {}).get(flag, [])})
    if not who:
        return []
    return [f"{where}: its switch flag 0x{flag:02X} is one {scene}'s own actors name too ({', '.join(who[:4])}"
            f"{', ...' if len(who) > 4 else ''}): shared on purpose? (tools/kit.py room {scene} --flags prints the "
            "free ones)"]


def unconditional(cond):
    """Whether a line's condition asks nothing but its scene (and its layers): no half-days, hours, form, mask, flag
    or item"""
    return all(cond[f] == "0" for f in ("halfDays", "timeFrom", "timeTo", "forms", "mask", "item")) and \
        all(isinstance(cond[f], list) and cond[f][0] == "MOD_FLAG_NONE" for f in ("need", "unless"))


REMAKE = re.compile(r"^// Mod: remakes (ACTOR_\w+)", re.M)


def pickup_rows(mod, texts=None):
    """{EN_MOD_PICKUP_* name: (its value, its row's item or None)} of the pickup's rows' names (its header's defines)
    and rows (its sRows, each after its name in a comment), and the errors where they disagree. `texts`: its header's
    and its source's text, for new-place's line checked before they're written"""
    header, source = texts or ((mod / PICKUP / "z_en_mod_pickup.h").read_text(),
                               (mod / PICKUP / "z_en_mod_pickup.c").read_text())  # (its rows' names are comments)
    names = {n: int(v, 0) for n, v in re.findall(r"^#define (EN_MOD_PICKUP_\w+) (\w+)$", header, re.M)}
    body = re.search(r"static const EnModPickupRow sRows\[\] = \{(.*?)\n\};", source, re.S)
    rows = re.findall(r"^\s*/\* (EN_MOD_PICKUP_\w+) \*/ \{ (ITEM_\w+),", body.group(1), re.M) if body else []
    errors = [] if body else [f"{PICKUP}/z_en_mod_pickup.c: can't find sRows"]
    out = {}
    for index, (name, item) in enumerate(rows):
        if names.get(name) != index:
            errors.append(f"{PICKUP}: row {index} of sRows is {name}'s, whose define in z_en_mod_pickup.h is "
                          f"{names.get(name)}: a row's name is its place (tools/kit.py new-place drop writes both)")
        out[name] = (index, item)
    for name, v in names.items():
        if name not in out:
            errors.append(f"{PICKUP}/z_en_mod_pickup.h: {name} names no row of sRows (its row's comment names it)")
            out[name] = (v, None)
    return out, errors


def remake_hint_errors(text, where):
    """A remake's source (`text`) that sets Tatl's hint on it (ModTatl_SetHint) with ACTOR_FLAG_LOCK_ON_DISABLED in its
    FLAGS: her hint could never be seen (z_player.c's Player_ActionHandler_Talk reads hintId only off the lock-on
    actor, and Player refuses a lock-on on an actor with that flag). The errors"""
    code = strip_c(text)
    flags = re.search(r"^#define FLAGS\s+(.*?)(?<!\\)$", code, re.M | re.S)
    if flags and "ACTOR_FLAG_LOCK_ON_DISABLED" in flags.group(1) and re.search(r"\bModTatl_SetHint\s*\(", code):
        return [f"{where}: sets Tatl's hint on it (ModTatl_SetHint) with ACTOR_FLAG_LOCK_ON_DISABLED in its FLAGS: "
                "Player reads a hint only off the actor Link's locked on to, and refuses a lock-on on one with that "
                "flag, so her hint is never seen (drop the flag: tools/kit.py new-actor --remake leaves it out)"]
    return []


def remakes(mod):
    """[(its actor, the game's it remakes, where)] of each overlay of the mod's with a `// Mod: remakes ACTOR_X` line
    (new-actor --remake), its actor its profile's first field"""
    out = []
    for f in sorted((Path(mod) / "src/overlays/actors").glob("ovl_*/z_*.c")):
        text = f.read_text(errors="replace")
        m = REMAKE.search(text)
        own = re.search(r"ActorProfile \w+_Profile = \{\s*/\*\*/\s*(ACTOR_\w+)", text)
        if m and own:
            out.append((own.group(1), m.group(1), str(f.relative_to(mod))))
    return out


def check(mod, decomp, path=None, rom=True, rom_from=None, pickup=None):
    """The table's errors, notes and lines' count; `rom_from`: another decomp whose extracted ROM the scenes are read
    from (check.sh's trial copy, a clone without one), the tables still `decomp`'s; `pickup`: the pickup's header and
    source texts (pickup_rows)"""
    lines, errors = read_lines(mod, path)
    if lines is None:
        return errors, [], 0
    value = Values(mod, decomp)
    scenes = scenekit.scenes(decomp, mod=True)
    actors = scenekit.actors(decomp)
    objects = scenekit.objects(decomp, mod=True)
    entr = scenekit.entrance_scenes(decomp)
    spawns = scenekit.entrance_spawns(decomp)
    place_c = (mod / "src/code/z_mod_place.c").read_text()
    scene_max = int(re.search(r"#define SCENE_LINES_MAX (\d+)", place_c).group(1))
    undo_max = int(re.search(r"#define UNDO_MAX (\d+)", place_c).group(1))
    edits = {}  # (scene, room): the SKIP and REPLACE lines of it
    keep_lines = []  # (number, line, actor, sub-keep) of each ADD or REPLACE of an actor whose profile names a sub-keep
    exit_first = value("MODPLACE_EXIT_FIRST")
    exit_end = exit_first + value("MODPLACE_EXIT_MAX")
    per_scene, exits, entries = {}, {}, []
    leads = {}  # (scene, entrance): the DOOR and EXIT lines of the scene that lead there
    # The place flags (an event's saved state, the save-flag registry's rows: mod_flags.h)
    place_flags = place_flag_names(mod)
    whole_bytes = whole_byte_names(mod)
    # The solid pieces (src/mod_solids.def's lines)
    pieces = set(re.findall(r"^MOD_SOLID\((MOD_SOLID_\w+),", (mod / "src/mod_solids.def").read_text(), re.M))
    thresholds, new_exits = [], []  # (number, scene, cond) of each threshold's ADD, and of each NEW_EXIT line
    drops = {}  # scene: the DROP lines of it
    rows, row_errors = pickup_rows(mod, pickup)
    errors += row_errors

    for number, line in lines:
        where = f"src/code/z_mod_place.c:{number}"
        kind = line["what"]
        cond = line["cond"]

        def err(text):
            errors.append(f"{where}: {text}")

        def num(field, expr):
            try:
                return value(expr)
            except Exception as e:  # noqa: BLE001 (any name the headers don't define)
                err(f"{field} {expr!r}: can't read it ({e})")
                return 0

        if kind not in KINDS[1:]:
            err(f"what is {kind!r}, not one of {', '.join(KINDS[1:])}")
            continue
        # The condition
        scene = cond["sceneId"]
        if scene not in scenes:
            err(f"its condition's scene {scene!r} isn't a scene of the game's (SCENE_*, include/tables/scene_table.h) "
                "or the mod's (src/mod_scenes.def)")
        per_scene.setdefault(scene, []).append(number)
        if "MODCOND_VARIANTS" in names_in(cond["flags"]) and scene in scenes and \
                len(scenekit.variants_of(decomp, scene)) == 1:
            err(f"{scene} has no variant (Play_GetOriginalSceneId, z_play.c): drop MODCOND_VARIANTS")
        for bad in NOT_FOR_PLACES:
            if bad in names_in(cond["flags"]):
                err(f"its condition asks {bad}, which a place can't: "
                    + ("the line's own room is asked" if bad == "MODCOND_ROOM" else
                       "a line is for one scene" if bad == "MODCOND_ANY_SCENE" else "that's a boss's story"))
        for field in ("room", "stageMin", "stageMax"):
            if num(f"cond.{field}", cond[field]) != 0:
                err(f"its condition's {field} isn't 0 (a place doesn't ask it)")
        half = num("cond.halfDays", cond["halfDays"])
        if not 0 <= half <= scenekit.HALFDAYBIT_ALL:
            err(f"its condition's halfDays 0x{half:X} aren't HALFDAYBIT_* bits")
        for field in ("need", "unless"):
            flag = cond[field]
            if not isinstance(flag, list) or len(flag) != 2 or flag[0] not in FLAG_KINDS:
                err(f"its condition's {field} isn't a ModFlag {{ MOD_FLAG_*, id }} (or MODBOSS_FLAG_STAGE / _STORY, "
                    "MOD_FLAG_QUEST, MOD_FLAG_FOREIGN)")
            elif flag[0] == "MOD_FLAG_NONE" and num(f"cond.{field}", flag[1]) != 0:
                err(f"its condition's {field} is MOD_FLAG_NONE with an id")
            elif flag[0] == "MOD_FLAG_SAVED" and flag[1] not in place_flags:
                err(f"its condition's {field} is a place flag, named by its row (MOD_PLACE_FLAG_*, tools/mod_flags.py)"
                    f", not {flag[1]!r}")
            elif flag[0] == "MODBOSS_FLAG_STAGE" and (not STAGE_FLAG.fullmatch(flag[1]) or
                                                      STAGE_FLAG.fullmatch(flag[1]).group(1) not in actors):
                err(f"its condition's {field} is a story's stage, MODBOSS_STAGE_FLAG(ACTOR_*, stage by name) of an "
                    f"actor of the table, not {flag[1]!r}")
            elif flag[0] == "MOD_FLAG_BYTE" and flag[1] not in whole_bytes:
                err(f"its condition's {field} is a registry byte, named by its row (MOD_*_BYTE, tools/mod_flags.py) "
                    f"and no other row's on its byte, not {flag[1]!r}")
            elif flag[0] == "MOD_FLAG_QUEST" and not QUEST_FLAG.fullmatch(flag[1]):
                err(f"its condition's {field} is a quest's step, named as MOD_QUEST_FLAG(MOD_QUEST_*, step), not "
                    f"{flag[1]!r}")
            elif flag[0] == "MOD_FLAG_FOREIGN" and flag[1] not in foreign_pieces():
                err(f"its condition's {field} is a piece of another game, named by its line of src/mod_foreign.def "
                    f"(MOD_FOREIGN_*), not {flag[1]!r}")
            elif flag[0] == "MODBOSS_FLAG_STORY" and not STORY_FLAG.fullmatch(flag[1]):
                err(f"its condition's {field} is a boss's story flag, named as MODBOSS_STORY_FLAG(ACTOR_*, "
                    f"MODBOSS_KEEP_*, its flag's name), not {flag[1]!r}")
        if kind == "MODPLACE_TRANSITION" and cond["mask"] != "0":
            err("a TRANSITION's condition asks what Link wears: it's asked as the scene starts, before he's spawned")
        arrive = kind == "MODPLACE_EXIT" and "MODPLACE_ARRIVE" in names_in(line["flags"])
        back = kind == "MODPLACE_EXIT" and "MODPLACE_WAY_BACK" in names_in(line["flags"])
        reads = READS[kind] | (ARRIVE_READS if arrive else set()) | (WAY_BACK_READS if back else set())
        if arrive and back:
            err("an EXIT lands Link at a spot (MODPLACE_ARRIVE) or marks his way back (MODPLACE_WAY_BACK), not both")
        if kind == "MODPLACE_EXIT" and "MODPLACE_NEW_EXIT" in names_in(line["flags"]):
            new_exits.append((number, cond["sceneId"], cond))
            if num("exit", line["exit"]) != PIECE_EXIT - 1:
                err(f"a NEW_EXIT's index is 0x{PIECE_EXIT - 1:02X}, the one a threshold's floor names "
                    f"(modelkit.PIECE_EXIT, {PIECE_EXIT}, less 1)")
        elif back:
            err("a WAY_BACK exit is a threshold's (MODPLACE_NEW_EXIT): a redirect of the scene's own exit has no spot "
                "Link took it from")
        if kind == "MODPLACE_ADD" and re.match(r"MODSOLID_PARAMS\(MOD_SOLID_THRESHOLD\b", line["params"]):
            thresholds.append((number, cond["sceneId"], cond))
            if cond["sceneId"] in NO_THRESHOLD:
                err(f"Player takes no floor exit of index 0x{PIECE_EXIT - 1:02X} in {cond['sceneId']}: no threshold "
                    "there")
        # Fields its kind doesn't read are 0
        for field in ("flags", "exit", "actorId", "newId", "params", "objectId", "pos", "rot", "newPos", "entrance"):
            if field in reads:
                continue
            v = line[field]
            if (isinstance(v, list) and any(x != "0" for x in v)) or (not isinstance(v, list) and v != "0"):
                err(f"a {kind[9:]} line doesn't read {field}: make it 0")
        # Flags
        flags = names_in(line["flags"]) - {"0"}
        for f in flags - KIND_FLAGS.get(kind, set()):
            err(f"{f} isn't one of the flags a {kind[9:]} line takes "
                f"({', '.join(sorted(KIND_FLAGS.get(kind, ()))) or 'none'})")
        if kind == "MODPLACE_TRANSITION":
            params = num("params", line["params"])
            if not 0 <= params <= 0x3FF:
                err(f"params 0x{params:X}: a TRANSITION changes the door's low 10 bits (0 to 0x3FF)")
            if "MODPLACE_LEAVE_OUT" in flags and params:
                err("a door left out (MODPLACE_LEAVE_OUT) gets no params: make them 0")
        # The room
        room = num("room", line["room"])
        if not -1 <= room < ROOMS_MAX:
            err(f"room {room}: -1 (every room) or a room's number")
        if kind == "MODPLACE_EXIT" and room != -1:
            err("an EXIT is the scene's: its room is -1")
        # Actors and objects
        for field in ("actorId", "newId"):
            if field in READS[kind] and line[field] not in actors:
                err(f"{field} {line[field]!r} isn't an actor in the actor table (ACTOR_*)")
        if "objectId" in READS[kind]:
            actor = line["newId"] if kind == "MODPLACE_REPLACE" else line["actorId"]
            want = scenekit.profile_object(decomp, actor) if actor in actors else None
            if line["objectId"] not in objects:
                err(f"objectId {line['objectId']!r} isn't an object (OBJECT_*, include/tables/object_table.h, or the "
                    "mod's own, src/mod_objects.def)")
            elif want is not None and line["objectId"] != want and not scenekit.picks_object(decomp, actor):
                err(f"objectId is {line['objectId']}, but {actor}'s profile names {want}: give it its own object (only "
                    "an actor whose profile names GAMEPLAY_KEEP and that picks its object by its params takes "
                    "another: scenekit.picks_object)")
            elif want is None and actor in actors:
                err(f"can't find {actor}'s profile (ActorProfile) to check its object against")
            if want in scenekit.SUB_KEEPS:
                keep_lines.append((number, line, actor, want))
        # A solid piece's params name its line, its flag and its variant
        actor = line["newId"] if kind == "MODPLACE_REPLACE" else line["actorId"]
        if kind in ("MODPLACE_ADD", "MODPLACE_REPLACE") and actor == SOLID_ACTOR:
            m = re.fullmatch(r"MODSOLID_PARAMS\((\w+), (.+), (.+)\)", line["params"])
            if not m:
                err(f"params {line['params']!r}: a solid piece's are MODSOLID_PARAMS(MOD_SOLID_*, flag, variant)")
            else:
                variant = names_in(m.group(3)) - {"0"}
                if m.group(1) not in pieces:
                    err(f"{m.group(1)} isn't a solid piece (a line of src/mod_solids.def)")
                for bad in variant - SOLID_VARIANTS:
                    err(f"its variant's {bad} isn't one of {', '.join(sorted(SOLID_VARIANTS))}")
                if "MODSOLID_PLACE_FLAG" in variant:
                    if m.group(2).strip() not in place_flags:
                        err(f"its flag {m.group(2).strip()!r} is a place flag (MODSOLID_PLACE_FLAG): name its row "
                            "(MOD_PLACE_FLAG_*, tools/mod_flags.py)")
                elif not 0 <= num("params' flag", m.group(2)) <= 0x7F:
                    err(f"its flag {m.group(2).strip()!r}: a switch flag, 0 to 0x7F")
        # An enemy's params name one of the game's drop tables, and its flag: a switch flag, or a place flag by its row
        if kind in ("MODPLACE_ADD", "MODPLACE_REPLACE") and "MODENEMY_PARAMS" in line["params"]:
            for text in enemy_params(line["params"], value, place_flags):
                err(text)
        # Places and rotations
        for field in ("pos", "rot", "newPos"):
            if field not in reads:
                continue
            v = line[field]
            if not isinstance(v, list) or len(v) != 3:
                err(f"{field} isn't {{ x, y, z }}")
                continue
            xyz = [num(field, x) for x in v]
            if field == "rot":
                if any(not -360 < a < 360 for a in xyz):
                    err(f"rot {xyz}: degrees, as the scene's own entries have them (-359 to 359)")
                if kind == "MODPLACE_DOOR" and (xyz[0] or xyz[2]):
                    err("a DOOR's rotation is only y (its x and z carry its exit)")
                if (arrive or back) and (xyz[0] or xyz[2]):
                    err(f"an {'ARRIVE' if arrive else 'EXIT with WAY_BACK'}'s rotation is only y (which way Link "
                        "faces)")
            elif any(not -32000 <= a <= 32000 for a in xyz):
                err(f"{field} {xyz} is outside any scene")
        # Where it leads
        if "entrance" in READS[kind]:
            m = re.fullmatch(r"ENTRANCE\((\w+), (\w+)\)", line["entrance"])
            if not m:
                err(f"entrance {line['entrance']!r}: write it ENTRANCE(scene, spawn)")
            elif m.group(1) not in entr:
                err(f"ENTRANCE({m.group(1)}, ...): no ENTR_SCENE_{m.group(1)} (include/z64scene.h)")
            else:
                spawn = num("entrance", m.group(2))
                have = spawns.get(entr[m.group(1)], (None, 0))[1]
                if not 0 <= spawn < have:
                    err(f"ENTRANCE({m.group(1)}, {spawn}): that scene has {have} spawns (src/code/z_scene_table.c)")
                leads.setdefault((scene, line["entrance"]), []).append((number, arrive))
                if kind == "MODPLACE_GROTTO" and entr[m.group(1)] < scenekit.FIRST_MOD_ENTRANCE_SCENE:
                    err(f"a GROTTO into {m.group(1)}, a scene of the game's: a grotto's holes lead into a scene of the "
                        "mod's own whose way out is the way back (tools/check_scenes.py asks that)")
                if arrive and entr[m.group(1)] >= scenekit.FIRST_MOD_ENTRANCE_SCENE:
                    err(f"an ARRIVE into {m.group(1)}, a scene of the mod's own: give that scene a spawn of its own "
                        "(its description's Spawn) and lead to it")
        if kind == "MODPLACE_GROTTO" and "MODCOND_ANY_LAYER" not in names_in(cond["flags"]):
            err("a GROTTO's condition holds on every layer (MODCOND_ANY_LAYER): the scene's holes are on its day and "
                "cutscene layers too, and a hole sent on one layer and not another would lead two ways")
        if kind == "MODPLACE_GROTTO" and scene in scenes and scenes[scene][0] >= scenekit.FIRST_MOD_SCENE:
            err(f"a GROTTO in {scene}, a scene of the mod's own: its holes are its description's to lead")
        if arrive and not 0 <= num("params", line["params"]) < ROOMS_MAX:
            err(f"params {line['params']}: an ARRIVE's is the room Link lands in (0 to {ROOMS_MAX - 1})")
        # Exits
        if kind in ("MODPLACE_EXIT", "MODPLACE_DOOR"):
            ex = num("exit", line["exit"])
            lo, hi = (0, exit_first) if kind == "MODPLACE_EXIT" else (exit_first, exit_end)
            if not lo <= ex < hi:
                err(f"exit 0x{ex:X}: a {kind[9:]} line's is from 0x{lo:X} to 0x{hi - 1:X}")
            if (scene, ex) in exits:
                err(f"exit 0x{ex:X} of {scene} is already line {exits[(scene, ex)]}'s: one line sends an exit")
            exits[(scene, ex)] = number
        if kind in ("MODPLACE_SKIP", "MODPLACE_REPLACE"):
            edits.setdefault((scene, room), []).append(number)
        # A drop: an enemy's (by its profile's category), the mod's pickup with a row of its table, never twice (the
        # row's item not owned), one a scene; its enemy an entry of the room's (rom_line) or an ADD line's
        if kind == "MODPLACE_DROP":
            drops.setdefault(scene, []).append(number)
            category = scenekit.profile_field(decomp, line["actorId"], 1) if line["actorId"] in actors else None
            if line["actorId"] in actors and category != "ACTORCAT_ENEMY":
                err(f"{line['actorId']}'s profile is {category}, not ACTORCAT_ENEMY: a DROP watches an enemy beaten")
            if line["newId"] != DROP_ACTOR:
                err(f"a DROP's newId is {DROP_ACTOR} (the mod's pickup), not {line['newId']}")
            row = rows.get(line["params"].strip())
            if row is None:
                err(f"params {line['params']!r}: a row of the pickup's table by its name (EN_MOD_PICKUP_*, "
                    f"{PICKUP}/z_en_mod_pickup.h)")
            elif row[1] is not None and ("MODCOND_NOT_ITEM" not in names_in(cond["flags"]) or
                                         cond["item"] != row[1]):
                err(f"its condition is MODCOND_NOT_ITEM with {row[1]}, its row's item: it never drops what Link "
                    "has")
            line["added"] = any(l["what"] == "MODPLACE_ADD" and l["actorId"] == line["actorId"] and
                                l["pos"] == line["pos"] and l["cond"]["sceneId"] == scene for _, l in lines)
        # What it changes
        if kind in ("MODPLACE_SKIP", "MODPLACE_REPLACE", "MODPLACE_TRANSITION"):
            pos = tuple(num("pos", x) for x in line["pos"]) if isinstance(line["pos"], list) else ()
            key = (scene, kind == "MODPLACE_TRANSITION", line["actorId"], pos)
            for other, (okey, oroom) in entries:
                if okey == key and (room == -1 or oroom == -1 or room == oroom):
                    err(f"changes the same entry as line {other} ({line['actorId']} at {pos}): one line changes an "
                        "entry")
            entries.append((number, (key, room)))
    # A threshold's floor names exit 0x12: its scene has a NEW_EXIT line, under its condition (or none), so the index
    # never holds what's past the scene's own list while the pad is there
    for number, scene, cond in thresholds:
        if not any(s == scene and (c == cond or unconditional(c)) for _, s, c in new_exits):
            errors.append(f"src/code/z_mod_place.c:{number}: a threshold (MOD_SOLID_THRESHOLD) in {scene} with no "
                          f"EXIT line of index 0x{PIECE_EXIT - 1:02X} (MODPLACE_NEW_EXIT) under its condition or none: "
                          "where does its floor take Link? (tools/kit.py new-place exit --new)")
    for number, scene, cond in new_exits:
        if not unconditional(cond) and not any(s == scene and c == cond for _, s, c in thresholds):
            errors.append(f"src/code/z_mod_place.c:{number}: a NEW_EXIT line asks a condition no threshold's ADD in "
                          f"{scene} asks the same: give it its threshold's, or none")
    # An ARRIVE is known by where Link goes: no other line of its scene leads there
    for (scene, entrance), its in leads.items():
        if len(its) > 1 and any(a for _, a in its):
            errors.append(f"src/code/z_mod_place.c:{','.join(str(n) for n, _ in its)}: {scene}'s lines lead to "
                          f"{entrance} more than once, one an ARRIVE (MODPLACE_ARRIVE): the module tells an ARRIVE's "
                          "exit by where it leads, so it's the scene's only line there")
    for scene, numbers in drops.items():
        if len(numbers) > 1:
            errors.append(f"src/code/z_mod_place.c:{','.join(map(str, numbers))}: {scene} has {len(numbers)} DROP "
                          "lines: one a scene (the module keeps one)")
    for scene, numbers in per_scene.items():
        if len(numbers) > scene_max:
            errors.append(f"src/code/z_mod_place.c: {scene} has {len(numbers)} lines, at most {scene_max} "
                          "(SCENE_LINES_MAX in z_mod_place.c)")
    # A room's list has at most UNDO_MAX entries changed at once: past that a line is passed by, unseen (a line of room
    # -1 counts in every room)
    for (scene, room), numbers in edits.items():
        count = len(numbers) + (len(edits.get((scene, -1), [])) if room != -1 else 0)
        if count > undo_max:
            errors.append(f"src/code/z_mod_place.c: {scene} has {count} SKIP and REPLACE lines for room {room} (room -1's "
                          f"count in each), at most {undo_max} (UNDO_MAX in z_mod_place.c: the rest would be passed by)")
    # Every actor that reads the scene's exit list by its params has a line of scenekit.EXIT_PARAMS (Player aside: it
    # reads a floor's), or the exit check can't see what it names
    overlays = {name: actor for actor, (_, name, _) in actors.items()}
    for f in sorted((decomp / "src/overlays/actors").glob("ovl_*/*.c")):
        if f.parent.name == "ovl_player_actor" or not re.search(r"setupExitList\s*\[", f.read_text(errors="replace")):
            continue
        actor = overlays.get(f.parent.name[len("ovl_"):])
        if actor not in scenekit.EXIT_PARAMS:
            errors.append(f"{f.relative_to(decomp)} reads the scene's exit list (setupExitList) but its actor "
                          f"({actor}) has no line of scenekit.EXIT_PARAMS: say which of its params name the exit")
    # A remake of a game person (new-actor --remake: its `// Mod: remakes ACTOR_X` line) stands in for that person only
    # where a REPLACE line puts it in its place: one at least, and its original one of the game's own
    table = (decomp / "include/tables/actor_table.h").read_text()
    mod_actors = set(re.findall(r"DEFINE_ACTOR\w*\(\s*\w+\s*,\s*(ACTOR_\w+)[^\n]*// Mod", table))
    for actor, original, where in remakes(mod):
        errors += remake_hint_errors((Path(mod) / where).read_text(errors="replace"), where)
        if original not in actors or original in mod_actors:
            errors.append(f"{where}: remakes {original}, not an actor of the game's own (the actor table's, no // Mod)")
        elif not any(l["what"] == "MODPLACE_REPLACE" and l["actorId"] == original and l["newId"] == actor
                     for _, l in lines):
            errors.append(f"{where}: remakes {original}, but no REPLACE line of the scene additions table puts "
                          f"{actor} in its place (tools/kit.py new-place replace SCENE_X --entry ROOM:INDEX "
                          f"--new-actor {actor})")
    rom_dir = Path(rom_from) if rom_from else decomp
    notes = keep_checks(keep_lines, mod, decomp, scenes, objects, errors, rom, rom_dir)
    notes += rom_checks(lines, decomp, value, scenes, actors, errors, mod, rom_dir) if rom else []
    notes += arrive_checks(lines, decomp, value, entr, spawns, errors, rom_dir) if rom else []
    return errors, notes, len(lines)


def arrive_checks(lines, decomp, value, entr, spawns, errors, rom_dir=None):
    """With the user's ROM extracted, each ARRIVE's spot in the scene its entrance leads into (scenekit.arrive_errors).
    The notes"""
    arrives = [(n, l) for n, l in lines if l["what"] == "MODPLACE_EXIT" and "MODPLACE_ARRIVE" in names_in(l["flags"])]
    if not arrives:
        return []
    base = scenekit.baserom(rom_dir or decomp)
    if base is None:
        return [f"{len(arrives)} ARRIVE lines' spots not checked against their scenes: no extracted ROM"]
    for number, line in arrives:
        m = re.fullmatch(r"ENTRANCE\((\w+), (\w+)\)", line["entrance"])
        try:
            file = spawns[entr[m.group(1)]][0]
            pos = tuple(value(x) for x in line["pos"])
            room = value(line["params"])
        except Exception:  # noqa: BLE001 (check() has reported it)
            continue
        if entr[m.group(1)] >= scenekit.FIRST_MOD_ENTRANCE_SCENE or not (base / file).exists():
            continue
        for text in scenekit.arrive_errors(scenekit.read_scene(base, file), pos, room):
            errors.append(f"src/code/z_mod_place.c:{number}: Link lands at {pos} in room {room} of {m.group(1)}: "
                          f"{text} (tools/kit.py room prints the scene)")
    return []


def keep_checks(keep_lines, mod, decomp, scenes, objects, errors, rom=True, rom_dir=None):
    """An actor whose profile names a sub-keep (GAMEPLAY_DANGEON_KEEP's or GAMEPLAY_FIELD_KEEP's data, segment 5) put
    in only where the scene loads that sub-keep, in each scene the line holds in (its variants too) and on each layer:
    a scene of the mod's by its description (no ROM needed), one of the game's by its file. The notes"""
    names = {i: n for n, i in objects.items()}
    cache, unchecked = {}, 0
    for number, line, actor, want in keep_lines:
        own = line["cond"]["sceneId"]
        cond_flags = names_in(line["cond"]["flags"])
        holds = scenekit.variants_of(decomp, own) if "MODCOND_VARIANTS" in cond_flags else [own]
        for scene in holds:
            if scene not in scenes:
                continue
            if scenes[scene][0] >= scenekit.FIRST_MOD_SCENE:
                description = mod / scenekit.DESCRIPTIONS / f"{scenes[scene][1]}.py"
                if not description.exists():
                    continue
                keeps = {0: scenekit.load_description(description).keep}
            else:
                base = scenekit.baserom(rom_dir or decomp)
                if base is None or not rom:
                    unchecked += 1
                    continue
                if scene not in cache:
                    cache[scene] = scenekit.read_scene(base, scenes[scene][1])
                data = cache[scene]
                layers = sorted(data["layers"]) if "MODCOND_ANY_LAYER" in cond_flags else [0]
                keeps = {layer: names.get(data["layers"][layer]["keep"], "none") if data["layers"][layer]["keep"]
                         else "none" for layer in layers}
            for layer, have in keeps.items():
                if have != want:
                    errors.append(f"src/code/z_mod_place.c:{number}: {actor}'s data is {want}'s, which {scene} doesn't "
                                  f"load as its sub-keep (it loads {have if have != 'OBJECT_INVALID' else 'none'}"
                                  f"{f' on layer {layer}' if layer else ''}; segment 5): there it's a solid piece "
                                  f"(tools/kit.py new-solid) or an actor of the mod's own (tools/kit.py room {scene} "
                                  "prints the scene's)")
    return [f"{unchecked} lines' sub-keep actors not checked against their scenes: no extracted ROM"] if unchecked \
        else []


def rom_checks(lines, decomp, value, scenes, actors, errors, mod=None, rom_dir=None):
    """With the user's ROM extracted, every line in a scene of the game's (and with MODCOND_VARIANTS in each of its
    variants), on each layer it holds on: its room is one of
    the scene's; an ADD (or a REPLACE's new place) stands on the scene's floor, not an exit's, a void or water, unless
    it's MODPLACE_OFF_GROUND; a DOOR stands on flat, dry ground with room before it on a side (notes for a wall or
    something near it); an EXIT's index is one the scene's floors or actors name; each SKIP, REPLACE and TRANSITION
    names exactly one entry, and a SKIP's or REPLACE's half-days meet its entry's; an ADD's or REPLACE's switch flag
    (a solid piece's, an enemy's that stays dead by it) the scene's own actors name is a note. The notes it returns
    are printed"""
    game = [(n, l) for n, l in lines if l["cond"]["sceneId"] in scenes and
            scenes[l["cond"]["sceneId"]][0] < scenekit.FIRST_MOD_SCENE]  # A scene of the mod's: its description's
    if not game:
        return []
    base = scenekit.baserom(rom_dir or decomp)
    if base is None:
        return [f"{len(game)} place lines not checked against the scenes: no extracted ROM ({scenekit.BASEROM} in the "
                "decomp)"]
    names = scenekit.actor_names(decomp)
    cache, notes = {}, []
    decoders, used = None, {}  # The actors' flag decoders, and each scene's flags in use (scenekit.flags_used)
    wants = {}  # (scene, room, layer): {object an ADD or REPLACE brings: [its lines]}
    exit_lines = {}  # scene: [(where, kind, exit, layers)] of its DOOR and EXIT lines
    for number, line in game:
        where = f"src/code/z_mod_place.c:{number}"
        try:
            room = value(line["room"])
            pos = tuple(value(x) for x in line["pos"])
            new_pos = tuple(value(x) for x in line["newPos"])
            yaw = value(line["rot"][1])
            half = value(line["cond"]["halfDays"])
        except Exception:  # noqa: BLE001 (check() has reported it)
            continue
        flags = names_in(line["flags"])
        any_layer = "MODCOND_ANY_LAYER" in names_in(line["cond"]["flags"])
        # The scenes it holds in: its own, and with MODCOND_VARIANTS every scene the game takes for the same one
        variants = "MODCOND_VARIANTS" in names_in(line["cond"]["flags"])
        own = line["cond"]["sceneId"]
        for scene in scenekit.variants_of(decomp, own) if variants else [own]:
            if scene not in scenes or not (base / scenes[scene][1]).exists():
                continue
            if scene not in cache:
                cache[scene] = scenekit.read_scene(base, scenes[scene][1])
            also = (f" (the line holds there too: MODCOND_VARIANTS; drop the flag, or write a line for "
                    f"{scene})" if scene != own else "")
            tail = f"(tools/kit.py room {scene} prints them)"
            flag = switch_flag(line, value)
            if flag is not None:
                if decoders is None:
                    decoders = scenekit.flag_decoders(decomp)
                if scene not in used:
                    used[scene] = scenekit.flags_used(cache[scene], decoders, names)
                notes += shared_flag_note(where, flag, scene, used[scene],
                                          sorted(used[scene]) if any_layer else [0])
            notes += rom_line(line, where, scene, cache[scene], room, pos, new_pos, yaw, half, flags, any_layer, also,
                              tail, names, actors, value, errors)
            if line["what"] in ("MODPLACE_DOOR", "MODPLACE_EXIT"):
                try:
                    ex = value(line["exit"])
                except Exception:  # noqa: BLE001 (check() has reported it)
                    ex = None
                layers = sorted(cache[scene]["layers"]) if any_layer else [0]
                new = "MODPLACE_NEW_EXIT" in flags  # (a threshold's: an index the scene doesn't name)
                if ex is not None:
                    exit_lines.setdefault(scene, []).append((where, line["what"] + ("_NEW" if new else ""), ex,
                                                             layers))
                if line["what"] == "MODPLACE_EXIT" and "MODPLACE_WAY_BACK" in flags:
                    # The spot beside the threshold Link comes back to (as an ARRIVE's: flat, dry, no wall near)
                    for text in scenekit.arrive_errors(cache[scene], pos, 0):
                        errors.append(f"{where}: Link comes back to {pos} in {scene}: {text} {tail}")
            if line["what"] in ("MODPLACE_ADD", "MODPLACE_REPLACE") and \
                    line["objectId"] not in ("GAMEPLAY_KEEP",) + scenekit.SUB_KEEPS:  # (keep_checks' to ask)
                data = cache[scene]
                for r in range(len(data["rooms"])) if room == -1 else [room] if 0 <= room < len(data["rooms"]) else []:
                    for layer in sorted(data["rooms"][r]) if any_layer else [0]:
                        wants.setdefault((scene, r, layer), {}).setdefault(line["objectId"], []).append(number)
    exit_first = value("MODPLACE_EXIT_FIRST")
    for scene, its in exit_lines.items():
        errors += [f"{e} (tools/kit.py room {scene} prints them)"
                   for e in scenekit.exit_errors(cache[scene], names, its, exit_first)]
    object_space_errors(wants, cache, decomp, mod, errors)
    return notes


def object_space_errors(wants, cache, decomp, mod, errors):
    """The objects the ADD and REPLACE lines bring into a room (on a layer of a scene), all together, fit what its
    scene's object space has left there (scenekit.object_space) and leave a slot ModObject_Request can take"""
    if not wants:
        return
    import mod_memory  # noqa: E402

    sizes = scenekit.object_sizes(decomp, mod)
    ids = scenekit.objects(decomp, mod=True)
    horse = scenekit.horse_scenes(decomp)
    for (scene, r, layer), objs in sorted(wants.items()):
        data = cache[scene]
        info = data["rooms"][r].get(layer) or data["rooms"][r].get(0) or {"objects": []}
        keep = (data["layers"].get(layer) or data["layers"][0])["keep"]
        more = sorted({ids[o] for o in objs if o in ids} - set(info["objects"]) - {keep})
        if not more:
            continue
        space = mod_memory.OBJECT_SPACES.get(scene, mod_memory.OBJECT_SPACE)
        have = scenekit.object_space(sizes, space, keep, info["objects"], scene in horse, ids)
        need = sum((sizes.get(o, 0) + 15) & ~15 for o in more)
        lines = sorted({n for numbers in objs.values() for n in numbers})
        what = ", ".join(o for o in sorted(objs) if o in ids and ids[o] in more)
        where = "src/code/z_mod_place.c:" + ",".join(map(str, lines))
        if need > have["free"]:
            errors.append(f"{where}: the objects its lines bring into {scene} room {r} layer {layer} ({what}) need "
                          f"{need:,} bytes, {need - have['free']:,} more than its object space has left there "
                          f"({have['free']:,}) (tools/kit.py room {scene} {r} prints it)")
        if have["slots"] + len(more) >= scenekit.OBJECT_SLOTS_ASKED:
            errors.append(f"{where}: the objects its lines bring into {scene} room {r} layer {layer} ({what}) take "
                          f"{have['slots'] + len(more)} of its {scenekit.OBJECT_SLOTS} object slots: the boss kit's "
                          f"ModObject_Request refuses from {scenekit.OBJECT_SLOTS_ASKED} (tools/kit.py room {scene} "
                          f"{r} prints it)")


def rom_line(line, where, scene, data, room, pos, new_pos, yaw, half, flags, any_layer, also, tail, names, actors,
             value, errors):
    """rom_checks' rules for one line in one scene (its own, or a variant's): its notes, its errors added to `errors`"""
    kind = line["what"]
    col = data["collision"]
    notes = []
    layers = sorted(data["layers"]) if any_layer else [0]

    def err(text):
        errors.append(f"{where}: {text}{also} {tail}")

    # (a) Its room
    if not (room == -1 or 0 <= room < len(data["rooms"])):
        err(f"room {room}: {scene} has rooms 0 to {len(data['rooms']) - 1}")
        return notes
    # (b) What it puts in stands on the floor
    if kind in ("MODPLACE_ADD", "MODPLACE_REPLACE") and col is not None and "MODPLACE_OFF_GROUND" not in flags:
        at = pos if kind == "MODPLACE_ADD" else new_pos
        for text in scenekit.spot_errors(col, at):
            err(f"{line['newId'] if kind == 'MODPLACE_REPLACE' else line['actorId']} at {at}: {text}. Give the "
                "line MODPLACE_OFF_GROUND if it doesn't stand on the scene's floor (a view, a flyer, something on a "
                "moving platform: only the scene's static collision is read)")
    # (c) A door out of the scene
    if kind == "MODPLACE_DOOR" and col is not None:
        others = [(s["pos"][0], s["pos"][2], f"spawn {s['index']}") for info in data["layers"].values()
                  for s in info["spawns"]]
        others += [(t["pos"][0], t["pos"][2], f"door {t['index']} between rooms") for info in
                   data["layers"].values() for t in info["transitions"]]
        others += [(a["pos"][0], a["pos"][2], f"{names[a['id']] if a['id'] < len(names) else hex(a['id'])} "
                    f"of room {r}") for r, rm in enumerate(data["rooms"]) if room in (-1, r)
                   for info in rm.values() for a in info["actors"]]
        bad, near = scenekit.door_errors(col, pos, yaw, others)
        for text in bad:
            err(f"the door at {pos}: {text}")
        notes += [f"{where}: the door at {pos}: {text}" for text in sorted(set(near))]
    # (d) A DOOR's or EXIT's exits: exit_errors, for the scene's lines together (rom_checks)
    # (e) A grotto's: its room (or the scene) has a hole into the game's grottos on a layer (scenekit.grotto_holes)
    if kind == "MODPLACE_GROTTO" and "ACTOR_DOOR_ANA" in actors:
        holes = [r for r, _, _ in scenekit.grotto_holes(data, actors["ACTOR_DOOR_ANA"][0]) if room in (-1, r)]
        if not holes:
            err(f"{scene} has no grotto hole into the game's grottos (a Door_Ana) "
                + ("in any room" if room == -1 else f"in room {room}") + ": nothing for the line to send")
    # The entry it changes (a DROP's enemy, unless an ADD line puts it there), on each of its layers, and (f) its
    # half-days
    if kind not in ("MODPLACE_SKIP", "MODPLACE_REPLACE", "MODPLACE_TRANSITION", "MODPLACE_DROP") or \
            line["actorId"] not in actors or line.get("added"):
        return notes
    actor_id = actors[line["actorId"]][0]
    for layer in layers:
        if kind == "MODPLACE_TRANSITION":
            info = data["layers"].get(layer) or data["layers"][0]
            found = [t for t in info["transitions"] if t["id"] == actor_id and t["pos"] == pos and
                     (room == -1 or room in t["rooms"])]
        else:
            found = [a for r, rm in enumerate(data["rooms"]) if room in (-1, r)
                     for a in (rm.get(layer) or rm.get(0) or {"actors": []})["actors"]
                     if a["id"] == actor_id and a["pos"] == pos]
        if len(found) != 1:
            err(f"{line['actorId']} at {pos} names {len(found)} entries of {scene} on layer {layer}")
        elif kind != "MODPLACE_TRANSITION" and half and not half & found[0]["half_days"]:
            err(f"its condition's half-days 0x{half:03X} never meet its entry's (0x{found[0]['half_days']:03X}) on "
                f"layer {layer}: the line would never hold")
    return notes


def main():
    """check_places.py MOD DECOMP [--rom-from DIR]: DIR a decomp whose extracted ROM the scenes are read from"""
    args = sys.argv[1:]
    rom_from = None
    if len(args) == 4 and args[2] == "--rom-from":
        rom_from = Path(args[3])
    elif len(args) != 2:
        sys.exit("usage: check_places.py MOD DECOMP [--rom-from DIR]")
    mod, decomp = Path(args[0]), Path(args[1])
    errors, notes, count = check(mod, decomp, rom_from=rom_from)
    for e in errors:
        print(f"error: places: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    for n in notes:
        print(f"== {n}")
    print(f"== {count} place lines")


if __name__ == "__main__":
    main()
