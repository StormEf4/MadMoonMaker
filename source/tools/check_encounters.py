#!/usr/bin/env python3
"""
The boss kit's tables of where bosses are (docs/how-it-works.md, "Boss encounters"): sEncounters and sBossSaves
(src/code/z_mod_boss_spawn.c) and the arena spots, sArenaSpots (src/kit/mod_boss_steer.inc.c) with their
MODBOSS_SPOT_* defines (src/mod_boss_terrain.h). The game takes a mistake in them silently (an ALWAYS line its
condition never ends is skipped, a spot on no ground keeps its typed height), so it shows only as a boss that never
comes or stands in the air: this says so first.

    check_encounters.py <mod dir> <decomp dir>

Without a ROM (check.sh, CI's Check):
- every line has its fields; its actor and its story's (0: its own) are the actor table's; its scene one of the game's
  or the mod's (but MODCOND_ANY_SCENE); its when, place and flags the kit's names;
- an ALWAYS line's condition ends it (MODBOSSCOND_STAGE or _NOT_BEATEN), a NEAR or ACROSS line has a radius, a SONG
  line's song is an OCARINA_SONG_* or a MOD_SONG_* of src/mod_songs.def, an AFTER_STORY line has a story, and a line
  asking its story's stage or flags (STAGE, NOT_BEATEN, NEVER_BEATEN) or its spot (AT_SPOT) has that boss's sBossSaves
  line, and an AT_SPOT line has a place of its own (pos not 0, 0, 0), whatever its story's stage's keep: its story's
  spot (ModBossSave_SetSpot) lasts only the session, so a visit without one (a CYCLE stage read in from a file, a stage
  set without its spot) puts it at the line's pos, and there it would stand in the scene's middle. An OFF line (a new boss's, not yet placed) is held to none of the place rules;
- sBossSaves' lines are numbered 0, 1, ... in order (`/* n */`: a line's place is its bytes in every save), each boss
  once, at most MODBOSS_SAVE_MAX;
- every MODBOSS_SPOT_<NAME> has its _X, _Y and _Z and a row of sArenaSpots naming them, each row's room -1 or a room
  number and its radius more than 0.

With your ROM extracted (decomp/extracted; otherwise one note), on the game's scenes (a scene of the mod's is its
description's, checked by check_scenes.py):
- each spot: a floor at its centre within 10 of its height, the centre and 16 points round its rim on ground the kit
  takes (scenekit's ground_at and ground_safe, ModBoss_IsSafeGround's rule), and no wall in it (from 10 to 150 over its
  ground). How far the open space round it goes (the survey's, a flyer's stricter rule) is a note;
- each placed line (AT_FIXED, AT_GROUND, and AT_SPOT's fallback when it has one): a floor under it as
  ModBoss_FloorBelow finds one (the top floor at most 300 over it), on ground the kit takes, within 50 of its height;
  an ACROSS line's circle has a floor that isn't an exit all round; a VARIANTS line in each of its scene's variants.
"""

import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import scenekit  # noqa: E402
from check_kit_calls import strip_c  # noqa: E402
from check_places import COND, defines, general_names, parse_value, split_top  # noqa: E402

ENC_FIELDS = ("actorId", "params", "when", "place", "song", "flags", "pos", "yaw", "radius", "cond", "story")
SPOT_FIELDS = ("scene", "room", "centre", "radius")
ROOMS_MAX = 32  # A room number (s8, the game's rooms: at most 32 in a scene)
SPOT_FLOOR = 10.0  # How far a spot's floor may be from its height
PLACE_FLOOR = 50.0  # How far a placed line's floor may be from its height
FLOOR_BELOW = 300.0  # ModBoss_FloorBelow's reach over a line's place (z_mod_boss_spawn.c's MODBOSS_AT_GROUND)
RIM = 16  # Points round a spot's rim
ACROSS = 32  # Points round an ACROSS line's circle
WALL_LO, WALL_HI = 10.0, 150.0  # A wall in a spot: from this over its ground to this

SPAWN_C = "src/code/z_mod_boss_spawn.c"
TERRAIN_C = "src/kit/mod_boss_steer.inc.c"
TERRAIN_H = "src/mod_boss_terrain.h"
PLACE_HEADERS = ("src/mod_boss_terrain.h", "src/mod_scene_names.h")


class FloatValues:
    """A place's float expression with the headers' defines (820.0f, (-90.0f), MODBOSS_SPOT_<NAME>_X...)"""

    def __init__(self, mod):
        # check_places.defines, but a value may divide: it ends at a // comment
        self.env = defines(*[mod / p for p in PLACE_HEADERS if (mod / p).exists()])
        for p in PLACE_HEADERS:
            if (mod / p).exists():
                for name, v in re.findall(r"^#define (\w+) +((?:[^/\n]|/(?!/))+?)\s*(?://.*)?$",
                                          (mod / p).read_text(), re.M):
                    self.env[name] = v

    def __call__(self, expr, depth=0):
        if depth > 20:
            raise ValueError(expr)

        def name(m):
            n = m.group(0)
            if n in self.env:
                return f"({self(self.env[n], depth + 1)})"
            raise ValueError(n)
        py = re.sub(r"\(\s*s16\s*\)|\(\s*f32\s*\)", "", expr)
        py = re.sub(r"\b(\d+\.\d*|\.\d+|\d+)f\b", r"\1", py)
        py = re.sub(r"\b0x[0-9A-Fa-f]+\b", lambda m: str(int(m.group(0), 16)), py)
        py = re.sub(r"\b[A-Za-z_]\w*\b", name, py)
        return float(eval(py, {"__builtins__": {}}, {}))


def table(text, decl, path):
    """[(line number, value)] of a C table's lines `static const <decl>[] = { ... };`, or an error"""
    m = re.search(rf"static (?:const )?{decl}\[\] = \{{(.*?)\n\}};", text, re.S)
    if not m:
        return None, f"{path}: can't find {decl}[]"
    out = []
    for off, piece in split_top(m.group(1), m.start(1)):
        number = text.count("\n", 0, off + len(piece) - len(piece.lstrip())) + 1
        out.append((number, parse_value(piece)))
    return out, None


def flag_names(expr):
    return [] if expr.strip() == "0" else [f.strip() for f in expr.split("|")]


def read(mod):
    """The three tables and the spots' defines, as read from the mod's files: (encounters, saves, spots, spot defines,
    errors)"""
    errors = []
    spawn = (mod / SPAWN_C).read_text()
    encs, e = table(general_names(mod, strip_c(spawn)), "ModBossEncounter sEncounters", SPAWN_C)
    errors += [e] if e else []
    lines = []
    for number, value in encs or []:
        where = f"{SPAWN_C}:{number}"
        if value == ["0"]:
            break
        if not isinstance(value, list) or len(value) != len(ENC_FIELDS):
            errors.append(f"{where}: a line has {len(ENC_FIELDS)} fields ({', '.join(ENC_FIELDS)})")
            continue
        line = dict(zip(ENC_FIELDS, value))
        if not isinstance(line["cond"], list) or len(line["cond"]) != len(COND):
            errors.append(f"{where}: its condition has {len(COND)} fields ({', '.join(COND)})")
            continue
        if not isinstance(line["pos"], list) or len(line["pos"]) != 3:
            errors.append(f"{where}: its pos is {{ x, y, z }}")
            continue
        line["cond"] = dict(zip(COND, line["cond"]))
        lines.append((where, line))
    else:
        if encs is not None:
            errors.append(f"{SPAWN_C}: sEncounters has no end line ({{ 0 }}) last")
    # sBossSaves, its numbers read from the comments the C keeps for them
    m = re.search(r"static const ModBossSaveLine sBossSaves\[\] = \{(.*?)\n\};", spawn, re.S)
    saves = []
    if not m:
        errors.append(f"{SPAWN_C}: can't find sBossSaves[]")
    else:
        body = re.sub(r"//[^\n]*", "", m.group(1))
        for sm in re.finditer(r"(?:/\*\s*(\d+)\s*\*/\s*)?\{\s*(-1|ACTOR_\w+)\s*,\s*(\w+)\s*\}", body):
            if sm.group(2) == "-1":
                break
            saves.append((None if sm.group(1) is None else int(sm.group(1)), sm.group(2), sm.group(3)))
    rows, e = table(strip_c((mod / TERRAIN_C).read_text()), "ModBossArenaSpot sArenaSpots", TERRAIN_C)
    errors += [e] if e else []
    spots = []
    for number, value in rows or []:
        where = f"{TERRAIN_C}:{number}"
        if not isinstance(value, list) or len(value) != len(SPOT_FIELDS) or not isinstance(value[2], list) \
                or len(value[2]) != 3:
            errors.append(f"{where}: a row is {{ scene, room, {{ x, y, z }}, radius }}")
            continue
        spots.append((where, dict(zip(SPOT_FIELDS, value))))
    spot_defs = sorted(set(re.findall(r"^#define (MODBOSS_SPOT_\w+)_[XYZ]\b", (mod / TERRAIN_H).read_text(), re.M)))
    return lines, saves, spots, spot_defs, errors


def enum_values(text, enum):
    m = re.search(rf"typedef enum {enum} \{{(.*?)\}} {enum};", text, re.S)
    return re.findall(r"\b(MODBOSS_\w+)\b", re.sub(r"//[^\n]*", "", m.group(1))) if m else []


def check(mod, decomp, rom=True):
    """(errors, notes) of the tables"""
    lines, saves, spots, spot_defs, errors = read(mod)
    notes = []
    value = FloatValues(mod)
    header = (mod / "src/mod_boss_spawn.h").read_text()
    whens, places = enum_values(header, "ModBossEncWhen"), enum_values(header, "ModBossEncPlace")
    enc_flags = set(re.findall(r"^#define (MODBOSS_ENC_\w+) \(1 << \d+\)", header, re.M))
    # (The general ones, MODCOND_*, and a boss's own, MODBOSSCOND_STAGE and the like)
    cond_flags = set(re.findall(r"^#define (MOD(?:BOSS)?COND_\w+) \(1 << \d+\)", header, re.M))
    save_max = int(re.search(r"^#define MODBOSS_SAVE_MAX (\d+)", header, re.M).group(1))
    actors = scenekit.actors(decomp)
    scenes = scenekit.scenes(decomp, mod=True)
    songs = set(re.findall(r"\b(OCARINA_SONG_\w+)\b", (Path(decomp) / "include/z64ocarina.h").read_text()))
    songs |= set(re.findall(r"^\s*MOD_SONG\(\s*(MOD_SONG_\w+)", (mod / "src/mod_songs.def").read_text(), re.M))
    saved = {actor for _, actor, _ in saves}
    keeps = {actor: keep for _, actor, keep in saves}

    # sBossSaves
    seen = set()
    for i, (n, actor, keep) in enumerate(saves):
        what = f"{SPAWN_C}: sBossSaves' line {i} ({actor})"
        if n != i:
            errors.append(f"{what} is numbered {n}: its lines are /* 0 */, /* 1 */... in order (a line's place is its "
                          "bytes in every save: append only)")
        if actor in seen:
            errors.append(f"{what}: that boss has a line already")
        seen.add(actor)
        if actor not in actors:
            errors.append(f"{what}: no such actor")
        if keep not in ("MODBOSS_KEEP_SESSION", "MODBOSS_KEEP_CYCLE"):
            errors.append(f"{what}: its stage is kept MODBOSS_KEEP_SESSION or _CYCLE, not {keep}")
    if len(saves) > save_max:
        errors.append(f"{SPAWN_C}: {len(saves)} sBossSaves lines, past MODBOSS_SAVE_MAX ({save_max})")

    # sEncounters, without the ROM
    placed = []
    for where, line in lines:
        cond, actor, story = line["cond"], line["actorId"], line["story"]
        cflags = flag_names(cond["flags"])
        err = lambda text: errors.append(f"{where}: {actor}: {text}")  # noqa: E731
        if actor not in actors:
            err("no such actor (the actor table's ACTOR_*)")
        if story != "0" and story not in actors:
            err(f"its story, {story}, isn't an actor")
        if "MODCOND_ANY_SCENE" not in cflags and cond["sceneId"] not in scenes:
            err(f"its scene, {cond['sceneId']}, isn't one of the game's or the mod's")
        if line["when"] not in whens:
            err(f"its when, {line['when']}, isn't one of {', '.join(whens)}")
        if line["place"] not in places:
            err(f"its place, {line['place']}, isn't one of {', '.join(places)}")
        for f in flag_names(line["flags"]):
            if f not in enc_flags:
                err(f"its flag {f} isn't one of MODBOSS_ENC_*")
        for f in cflags:
            if f not in cond_flags:
                err(f"its condition's flag {f} isn't one of MODCOND_* or MODBOSSCOND_*")
        if line["when"] == "MODBOSS_ENC_OFF":
            continue
        try:
            pos = [value(p) for p in line["pos"]]
            radius = value(line["radius"])
        except (ValueError, SyntaxError) as e:
            err(f"its place doesn't read ({e})")
            continue
        if line["when"] == "MODBOSS_ENC_ALWAYS" and not {"MODBOSSCOND_STAGE", "MODBOSSCOND_NOT_BEATEN"} & set(cflags):
            err("an ALWAYS line's condition must end it (MODBOSSCOND_STAGE or _NOT_BEATEN): the kit skips it otherwise "
                "(z_mod_boss_spawn.c), and the boss never comes")
        if (line["when"] == "MODBOSS_ENC_NEAR" or line["place"] == "MODBOSS_AT_ACROSS") and not radius > 0:
            err("a NEAR line or an ACROSS place needs a radius over 0")
        if line["when"] == "MODBOSS_ENC_SONG" and line["song"] not in songs:
            err(f"its song, {line['song']}, isn't an OCARINA_SONG_* or a MOD_SONG_* of src/mod_songs.def")
        if line["when"] == "MODBOSS_ENC_REMATCH" and line["song"] != "0":
            err("a REMATCH line hears no song: its song is 0 (a song's summon is a SONG line, which takes rematches too)")
        if "MODBOSS_ENC_AFTER_STORY" in flag_names(line["flags"]) and story == "0":
            err("MODBOSS_ENC_AFTER_STORY needs its story's boss (story)")
        boss = actor if story == "0" else story
        asks = {"MODBOSSCOND_STAGE", "MODBOSSCOND_NOT_BEATEN", "MODBOSSCOND_NEVER_BEATEN"} & set(cflags)
        if (asks or line["place"] == "MODBOSS_AT_SPOT") and boss not in saved:
            err(f"it asks {boss}'s story ({', '.join(sorted(asks)) or 'MODBOSS_AT_SPOT'}), which has no sBossSaves "
                "line")
        if line["place"] == "MODBOSS_AT_SPOT" and not any(pos):
            err(f"a MODBOSS_AT_SPOT line needs a place of its own (pos, and its yaw), where its story most likely "
                f"leaves it: {boss}'s spot (ModBossSave_SetSpot) lasts only the session, whatever its stage's keep "
                f"({keeps.get(boss, 'no sBossSaves line')}), and a visit without one (a CYCLE stage read in from a "
                "file, a stage set without its spot) puts it at the line's pos: at 0, 0, 0, the scene's middle")
        placed.append((where, line, pos, radius, cflags))

    # The spots
    spot_values = {}
    for where, row in spots:
        names = [re.fullmatch(r"(MODBOSS_SPOT_\w+)_[XYZ]", c.strip()) for c in row["centre"]]
        try:
            centre = [value(c) for c in row["centre"]]
            radius, room = value(row["radius"]), int(row["room"])
        except (ValueError, SyntaxError) as e:
            errors.append(f"{where}: its centre or radius doesn't read ({e})")
            continue
        if not (-1 <= room < ROOMS_MAX):
            errors.append(f"{where}: its room is -1 (any) or 0 to {ROOMS_MAX - 1}, not {room}")
        if not radius > 0:
            errors.append(f"{where}: its radius is over 0")
        if row["scene"] not in scenes:
            errors.append(f"{where}: its scene, {row['scene']}, isn't one of the game's or the mod's")
        if all(names) and len({n.group(1) for n in names}) == 1:
            spot_values[names[0].group(1)] = (where, row["scene"], centre, radius)
    for name in spot_defs:
        missing = [k for k in "XYZ" if f"{name}_{k}" not in value.env]
        if missing:
            errors.append(f"{TERRAIN_H}: {name} has no {', '.join(f'_{k}' for k in missing)}")
        elif name not in spot_values:
            errors.append(f"{TERRAIN_H}: {name} has no row of sArenaSpots ({TERRAIN_C}) naming its _X, _Y and _Z: "
                          "ModBoss_DesignatedSpot never finds it")

    # With the ROM
    base = scenekit.baserom(decomp) if rom else None
    if base is None:
        notes.append(f"{len(spots)} arena spots and {len(placed)} encounter lines not checked against the scenes: no "
                     "extracted ROM")
        return errors, notes
    cache = {}

    def collision(scene):
        if scene not in cache:
            i, file = scenes[scene]
            data = scenekit.read_scene(base, file) if i < scenekit.FIRST_MOD_SCENE and (base / file).exists() else None
            cache[scene] = data and data["collision"], data
        return cache[scene]

    def top(col, x, z, y=None, up=FLOOR_BELOW):
        """The floor as ModBoss_FloorBelow finds it from y + up (the top one with no y), or None"""
        for g in col.ground_at(x, z):
            if y is None or g["y"] <= y + up:
                return g
        return None

    def placed_errors(col, where, what, x, y, z, near=PLACE_FLOOR, up=FLOOR_BELOW):
        g = top(col, x, z, y, up)
        if g is None:
            return [f"{where}: {what} at ({x:g}, {y:g}, {z:g}): no floor under it (the kit keeps the typed height)"]
        out = []
        if not g["safe"]:
            out.append(f"{where}: {what} at ({x:g}, {y:g}, {z:g}): its floor is {g['kind']} "
                       f"{' '.join(g['flags'])}, not ground the kit takes (ModBoss_IsSafeGround)")
        if near is not None and abs(g["y"] - y) > near:
            out.append(f"{where}: {what} at ({x:g}, {y:g}, {z:g}): its floor is at {g['y']:.0f}, {abs(g['y'] - y):.0f} "
                       f"from its height (at most {near:g})")
        return out

    from survey_scenes import OpenSpace  # noqa: E402
    for name, (where, scene, (x, y, z), radius) in sorted(spot_values.items()):
        col, _ = collision(scene)
        if col is None:
            continue
        errors += placed_errors(col, where, name, x, y, z, near=SPOT_FLOOR, up=SPOT_FLOOR)
        for k in range(RIM):
            a = 2 * math.pi * k / RIM
            px, pz = x + math.cos(a) * radius, z + math.sin(a) * radius
            g = top(col, px, pz)
            if g is None or not g["safe"]:
                errors.append(f"{where}: {name}'s rim at ({px:.0f}, {pz:.0f}), {radius:g} out: "
                              f"{'no floor' if g is None else g['kind'] + ' ' + ' '.join(g['flags'])}, not ground the "
                              "kit takes")
                break
        walls = col.walls_near(x, z, radius, y + WALL_LO, y + WALL_HI)
        if walls:
            errors.append(f"{where}: {name}: {walls} walls in its {radius:g} ({WALL_LO:g} to {WALL_HI:g} over it)")
        clear, _ = OpenSpace(col).at(x, z)
        notes.append(f"{name}: open space {clear:.0f} round it (the survey's, a flyer's rule), its row's radius "
                     f"{radius:g}")
    for where, line, pos, radius, cflags in placed:
        if "MODCOND_ANY_SCENE" in cflags:
            continue
        x, y, z = pos
        what = f"{line['actorId']}'s {line['place'][len('MODBOSS_'):]}"
        others = scenekit.variants_of(decomp, line["cond"]["sceneId"]) if "MODCOND_VARIANTS" in cflags else \
            [line["cond"]["sceneId"]]
        for scene in others:
            col, _ = collision(scene)
            if col is None:
                continue
            here = what if scene == line["cond"]["sceneId"] else f"{what} in {scene}"
            if line["place"] in ("MODBOSS_AT_FIXED", "MODBOSS_AT_GROUND") or \
                    (line["place"] == "MODBOSS_AT_SPOT" and any(pos)):
                errors += placed_errors(col, where, here, x, y, z)
            if line["place"] == "MODBOSS_AT_ACROSS":
                for k in range(ACROSS):
                    a = 2 * math.pi * k / ACROSS
                    px, pz = x + math.cos(a) * radius, z + math.sin(a) * radius
                    g = top(col, px, pz)
                    if g is None or "EXIT" in g["flags"]:
                        errors.append(f"{where}: {here}: its circle at ({px:.0f}, {pz:.0f}) has "
                                      f"{'no floor' if g is None else 'an exit floor'}")
                        break
    return errors, notes


def main():
    mod, decomp = Path(sys.argv[1]), Path(sys.argv[2])
    errors, notes = check(mod, decomp)
    for n in notes:
        print(f"encounters: note: {n}")
    for e in errors:
        print(f"error: encounters: {e}")
    if errors:
        sys.exit(1)
    print("encounters: ok")


if __name__ == "__main__":
    main()
