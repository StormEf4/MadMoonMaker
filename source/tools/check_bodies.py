#!/usr/bin/env python3
"""
The body kit's check: src/mod_bodies.def's lines (src/mod_body.h, src/code/z_mod_body.c) and what they name.

- every line has MOD_BODY's columns (COLUMNS, 16), its id a MODBODY_* of its own (never MODBODY_LINK nor _COUNT, which
  the kit keeps); every file that defines MOD_BODY to read the lines (READERS: mod_body.h for the ids and the numbers
  the play test reads, z_mod_body.c for the table, the only one that expands a line into data) names COLUMNS as its
  parameters, in order, and no other file includes the lines
- append only: the lines git's HEAD has keep their places (a body's id is its place)
- its kind is MODBODY_KIND_LIMBS or _OWN; its piece a MOD_FOREIGN_* line of src/mod_foreign.def of kind
  MOD_FOREIGN_OBJECT, its description (tools/fills/<name>.py) packed for MODBODY_SEGMENT (out_seg=0x0E: segment 6 stays
  the form's object), and for a LIMBS body a skeleton of Player's (limbs=21, flex=18)
- its look a MOD_WEAR_* line of src/mod_wears.def streaming the piece's object, MODWEAR_STORY | MODWEAR_BODY, with no
  places (MOD_WEAR_AT) and no list or draw of its own: it only streams the piece while he's drawn as it
- its form PLAYER_FORM_HUMAN (the form the kit's three hunks draw a body on: every item, mask and blade the human's);
  its skeletonForm a PLAYER_FORM_* (a LIMBS body's legs and age row are a form's), or -1 for an OWN body; its size a
  fraction of two whole numbers above 0; how much taller 0 to 200; its tunic three 0 to 255
- its home a SCENE_* (a scene of the mod's own one of src/mod_scenes.def's) or MODBODY_ANYWHERE; its wear body a
  MODWEAR_BODY_* of mod_wear.h past the forms' own (a form's body would wear the form's things at the form's places),
  that no other line names
- its places a function of z_mod_body.c (never NULL: ModBody_DrawBegin asks it), declared in mod_body.h, that asks ModForeign_Has
  of the line's piece before anything else; a LIMBS body's names its piece header's SKEL, EYES and MOUTHS (the defines
  of src/foreign/<piece>.h, which z_mod_body.c includes)
- its actor MODBODY_NO_ACTOR for a LIMBS body (Player's own draw), an ACTOR_* for an OWN body (its draw); its voice 0
  (the form's own) or an NA_SE_MOD_* of src/mod_sfx.def's voice bank with at least VOICE_BLOCK voice lines from it on
  (the block his voice calls reach through the age row's voiceSfxIdOffset)
- its rules NULL or the address of a const ModBossBodyRules of src/code/z_mod_boss_rules.c (declared in
  mod_boss_rules.h), whose rule lines are MOD_FIGHT_ALLOWED or _REFUSED only, which never refuses a time stop
  (no line refusing MOD_POWER_TIME_STOP, no MOD_CAN_STOP_TIME in its refuse mask: CLAUDE.md's standing decision) nor
  the Song of Time (no line refusing ITEM_OCARINA_OF_TIME, and when its refuse mask covers any of the ocarina's flags,
  a line allowing it back)

Usage: check_bodies.py <mod dir> [--def FILE] [--body-c FILE] [--header FILE] [--wears FILE]
  (the lines, the table's file, the header and the wear lines read from those files instead of the mod's: tools/kit.py
  new-body's line and the kit's template checked before they're written)
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

COLUMNS = ("body", "kind", "piece", "look", "form", "skeletonForm", "sizeNum", "sizeDen", "taller", "tunicR", "tunicG",
           "tunicB", "home", "wearBody", "places", "rules", "actor", "voice")
# A voice block: the lines an age row's voiceSfxIdOffset reaches (SFX_VOICE_BANK_SIZE, Link's 0x6800-0x681F)
VOICE_BLOCK = 32
READERS = ("src/mod_body.h", "src/code/z_mod_body.c")
TABLE_READER = "src/code/z_mod_body.c"
DEF = "src/mod_bodies.def"


def strip_comments(text):
    """The text with its comments blanked, its lines kept"""
    return re.sub(r"/\*.*?\*/|//[^\n]*", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)


def call_args(text, start):
    """The text between the parenthesis at `start` and its match"""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    return text[start + 1:]


def def_lines(text, macro):
    """Each `macro(...)` line of a def file's text: its columns, stripped"""
    text = strip_comments(text)
    return [[a.strip() for a in call_args(text, m.end() - 1).split(",")]
            for m in re.finditer(r"^\s*" + macro + r"\(", text, re.M)]


def number(text):
    try:
        return int(text, 0)
    except ValueError:
        return None


def function_body(code, name):
    """The text of `name`'s definition in a file (comments stripped), or None"""
    m = re.search(r"^[A-Za-z_][\w \*]*?\b" + re.escape(name) + r"\s*\([^;{]*\)\s*\{", code, re.M)
    if not m:
        return None
    depth, i = 1, m.end()
    while depth and i < len(code):
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    return code[m.end():i]


def reader_errors(mod):
    """Each READERS file that defines no MOD_BODY( or names other than COLUMNS, and any other file including the def"""
    errors = []
    for rel in READERS:
        code = strip_comments((mod / rel).read_text())
        defs = list(re.finditer(r"#\s*define\s+MOD_BODY\s*\(([^)]*)\)", code))
        if not defs:
            errors.append(f"{rel}: defines no MOD_BODY( to read {DEF}'s lines (READERS lists it)")
        for m in defs:
            params = tuple(p.strip(" \\\n\t") for p in m.group(1).split(","))
            if params != COLUMNS:
                errors.append(f"{rel}: MOD_BODY's parameters are ({', '.join(params)}), not MOD_BODY's columns "
                              f"({', '.join(COLUMNS)}): a column added to mod_bodies.def is added to every reader")
    for f in sorted(list((mod / "src").rglob("*.c")) + list((mod / "src").rglob("*.h"))):
        rel = f.relative_to(mod).as_posix()
        if rel not in READERS and re.search(r'#\s*include\s+"mod_bodies\.def"', strip_comments(f.read_text())):
            errors.append(f"{rel}: includes {DEF}: only {', '.join(READERS)} read its lines ({TABLE_READER} the "
                          "only table); ask the kit (mod_body.h) instead")
    # mod_body.h's expansions are ids and numbers only: an initializer's brace in one is a table
    header = strip_comments((mod / "src/mod_body.h").read_text())
    for m in re.finditer(r"#\s*define\s+MOD_BODY\s*\([^)]*\)((?:[^\n]*\\\n)*[^\n]*)", header):
        if "{" in m.group(1):
            errors.append(f"src/mod_body.h: a MOD_BODY expansion makes a table: only {TABLE_READER} expands the "
                          "lines into data")
    return errors


def head_ids(mod):
    """The body ids of the def as git's HEAD has it, in order ([] when HEAD has none)"""
    try:
        text = subprocess.run(["git", "-C", str(mod), "show", f"HEAD:./{DEF}"], capture_output=True, text=True,
                              check=True).stdout
    except (subprocess.CalledProcessError, FileNotFoundError):
        return []
    return [cols[0] for cols in def_lines(text, "MOD_BODY")]


def foreign_lines(mod):
    """{MOD_FOREIGN_*: (name, kind, target)} of src/mod_foreign.def"""
    out = {}
    for cols in def_lines((mod / "src/mod_foreign.def").read_text(), "DEFINE_FOREIGN"):
        if len(cols) >= 4:
            out[cols[1]] = (cols[0], cols[2], cols[3])
    return out


def wear_lines(mod, path=None):
    """({MOD_WEAR_*: columns}, {MOD_WEAR_*: number of MOD_WEAR_AT lines}) of src/mod_wears.def (or `path`)"""
    text = Path(path or mod / "src/mod_wears.def").read_text()
    wears = {cols[0]: cols for cols in def_lines(text, "MOD_WEAR")}
    places = {}
    for cols in def_lines(text, "MOD_WEAR_AT"):
        places[cols[0]] = places.get(cols[0], 0) + 1
    return wears, places


def description(mod, name):
    """The piece's description's text (tools/fills/<name>.py), or ''"""
    path = mod / "tools/fills" / f"{name}.py"
    return path.read_text() if path.exists() else ""


def rules_errors(mod, name, where):
    """Errors for a body's rules: a const ModBossBodyRules of z_mod_boss_rules.c, declared in mod_boss_rules.h, that
    never refuses the time stop or the Song of Time"""
    errors = []
    code = strip_comments((mod / "src/code/z_mod_boss_rules.c").read_text())
    header = strip_comments((mod / "src/mod_boss_rules.h").read_text())
    if not re.search(r"\bextern\s+const\s+ModBossBodyRules\s+" + name + r"\s*;", header):
        errors.append(f"{where}: its rules {name} aren't declared in src/mod_boss_rules.h (extern const "
                      "ModBossBodyRules)")
    m = re.search(r"\bconst\s+ModBossBodyRules\s+" + name + r"\s*=\s*\{", code)
    if not m:
        errors.append(f"{where}: its rules {name} aren't a const ModBossBodyRules of src/code/z_mod_boss_rules.c")
        return errors
    body = call_args(code.replace("{", "(").replace("}", ")"), m.end() - 1)
    lines = re.findall(r"\(\s*(MOD_ABILITY_\w+)\s*,\s*(\w+)\s*,\s*(MOD_FIGHT_\w+)\s*\)", body)
    for kind, ability, fight in lines:
        if fight not in ("MOD_FIGHT_ALLOWED", "MOD_FIGHT_REFUSED"):
            errors.append(f"{where}: its rules {name} make {ability} {fight}: a body's rules allow or refuse only "
                          "(no budget outside a fight)")
        if fight != "MOD_FIGHT_ALLOWED" and ability in ("MOD_POWER_TIME_STOP", "ITEM_OCARINA_OF_TIME"):
            errors.append(f"{where}: its rules {name} refuse {ability}: no body refuses the time stop or the Song of "
                          "Time (CLAUDE.md)")
    # The refuse mask: what's left of the initializer after the rules' own braces
    tail = code[m.end():code.find(";", m.end())]
    refuse = set(re.findall(r"\bMOD_(?:CAN|IS|HOLDS)_\w+", re.sub(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", "", tail)))
    if "MOD_CAN_STOP_TIME" in refuse:
        errors.append(f"{where}: its rules {name} refuse MOD_CAN_STOP_TIME: a time stop wins (CLAUDE.md)")
    ability = strip_comments((mod / "src/code/z_mod_ability.c").read_text())
    oc = re.search(r"\{\s*MOD_ABILITY_ITEM\s*,\s*ITEM_OCARINA_OF_TIME\s*,\s*\w+\s*,([^}]*)\}", ability)
    ocarina = set(re.findall(r"\bMOD_(?:CAN|IS|HOLDS)_\w+", oc.group(1))) if oc else set()
    allowed_back = any(a == "ITEM_OCARINA_OF_TIME" and f == "MOD_FIGHT_ALLOWED" for _, a, f in lines)
    if refuse & ocarina and not allowed_back:
        errors.append(f"{where}: its rules {name} refuse {', '.join(sorted(refuse & ocarina))}, which the ocarina can "
                      "do, with no line allowing ITEM_OCARINA_OF_TIME back: no body refuses the Song of Time")
    return errors


def voice_lines(mod):
    """The ids of src/mod_sfx.def's voice bank lines, in order (any DEFINE_MOD_SFX* macro: its bank, then its id)"""
    path = mod / "src/mod_sfx.def"
    if not path.exists():
        return []
    return [m.group(2) for m in re.finditer(r"^\s*DEFINE_MOD_SFX\w*\(\s*(\w+)\s*,\s*(\w+)",
                                            strip_comments(path.read_text()), re.M) if m.group(1) == "VOICE"]


def check(mod, def_path=None, body_c_path=None, header_path=None, wears_path=None, wear_h_path=None):
    """(errors, number of lines) of the body kit's lines, each file read from its path if given, else the mod's"""
    errors = reader_errors(mod)
    lines = def_lines(Path(def_path or mod / DEF).read_text(), "MOD_BODY")
    foreign = foreign_lines(mod)
    wears, places = wear_lines(mod, wears_path)
    wear_h = strip_comments(Path(wear_h_path or mod / "src/mod_wear.h").read_text())
    wear_bodies = re.findall(r"\b(MODWEAR_BODY_\w+)\s*,", wear_h)
    form_bodies = set(wear_bodies[:wear_bodies.index("MODWEAR_BODY_HUMAN") + 1]) if "MODWEAR_BODY_HUMAN" in \
        wear_bodies else set()
    wear_bodies = set(wear_bodies) - {"MODWEAR_BODY_MAX"}
    body_c = strip_comments(Path(body_c_path or mod / TABLE_READER).read_text())
    header = strip_comments(Path(header_path or mod / "src/mod_body.h").read_text())
    scenes = set(re.findall(r"\bDEFINE_MOD_SCENE\(\s*\w+\s*,\s*(SCENE_MOD_\w+)", (mod / "src/mod_scenes.def").read_text()))
    seen_ids, seen_bodies = set(), {}

    head = head_ids(mod)
    ids = [cols[0] for cols in lines]
    if ids[:len(head)] != head:
        errors.append(f"{DEF}: its lines moved or went ({', '.join(head)} in HEAD, now {', '.join(ids)}): append only, "
                      "a body's id is its place")

    for i, cols in enumerate(lines):
        where = f"{DEF}: line {i} ({cols[0] if cols else '?'})"

        def err(what):
            errors.append(f"{where}: {what}")

        if len(cols) != len(COLUMNS):
            err(f"{len(cols)} columns, not MOD_BODY's {len(COLUMNS)} ({', '.join(COLUMNS)})")
            continue
        c = dict(zip(COLUMNS, cols))
        if not re.fullmatch(r"MODBODY_\w+", c["body"]) or c["body"] in ("MODBODY_LINK", "MODBODY_COUNT"):
            err(f"its id {c['body']} isn't a MODBODY_* of its own")
        if c["body"] in seen_ids:
            err(f"its id {c['body']} is another line's")
        seen_ids.add(c["body"])
        if c["kind"] not in ("MODBODY_KIND_LIMBS", "MODBODY_KIND_OWN"):
            err(f"its kind {c['kind']} isn't MODBODY_KIND_LIMBS or _OWN")
        limbs = c["kind"] == "MODBODY_KIND_LIMBS"

        piece = foreign.get(c["piece"])
        if piece is None:
            err(f"its piece {c['piece']} isn't a line of src/mod_foreign.def")
        else:
            name, kind, target = piece
            if kind != "MOD_FOREIGN_OBJECT":
                err(f"its piece {name} is a {kind}, not a MOD_FOREIGN_OBJECT (its object is streamed by its look)")
            desc = strip_comments(description(mod, name).replace("#", "//"))
            if not re.search(r"\bout_seg\s*=\s*(?:0x0*[eE]|14)\b", desc):
                err(f"its piece {name} isn't packed for MODBODY_SEGMENT (tools/fills/{name}.py: out_seg=0x0E)")
            if limbs and not (re.search(r"\blimbs\s*=\s*21\b", desc) and re.search(r"\bflex\s*=\s*18\b", desc)):
                err(f"its piece {name} doesn't say a skeleton of Player's (tools/fills/{name}.py: limbs=21, flex=18), "
                    "which a MODBODY_KIND_LIMBS body is drawn on")
            look = wears.get(c["look"])
            if look is None:
                err(f"its look {c['look']} isn't a line of src/mod_wears.def")
            else:
                flags = set(re.findall(r"\bMODWEAR_\w+", look[2])) if len(look) > 2 else set()
                if look[1] != target:
                    err(f"its look {c['look']} streams {look[1]}, not its piece's object {target}")
                if not {"MODWEAR_STORY", "MODWEAR_BODY"} <= flags:
                    err(f"its look {c['look']} isn't MODWEAR_STORY | MODWEAR_BODY (a body's look, kept in the wear "
                        "kit's last slot)")
                if places.get(c["look"]):
                    err(f"its look {c['look']} has places (MOD_WEAR_AT): a body's look only streams its piece")
                if len(look) > 4 and (look[3] != "NULL" or look[4] != "NULL"):
                    err(f"its look {c['look']} has a list or a draw: the body kit draws the piece")
        for w, line in wears.items():
            if w != c["look"] and len(line) > 2 and "MODWEAR_BODY" in re.findall(r"\bMODWEAR_\w+", line[2]):
                if not any(w == other[3] for other in lines if len(other) > 3):
                    errors.append(f"src/mod_wears.def: {w} is MODWEAR_BODY but no body's look")

        if c["form"] != "PLAYER_FORM_HUMAN":
            err(f"its form {c['form']} isn't PLAYER_FORM_HUMAN: a body is drawn on Link's human form (the kit's three "
                "hunks, every item and blade the human's)")
        if limbs and not re.fullmatch(r"PLAYER_FORM_\w+", c["skeletonForm"]):
            err(f"its skeletonForm {c['skeletonForm']} isn't a PLAYER_FORM_*: a MODBODY_KIND_LIMBS body's legs and "
                "age row are a form's")
        if not limbs and c["skeletonForm"] not in ("-1", "(-1)") and \
                not re.fullmatch(r"PLAYER_FORM_\w+", c["skeletonForm"]):
            err(f"its skeletonForm {c['skeletonForm']} isn't a PLAYER_FORM_* or -1")
        num, den = number(c["sizeNum"]), number(c["sizeDen"])
        if not num or not den or num < 0 or den < 0:
            err(f"its size {c['sizeNum']} / {c['sizeDen']} isn't two whole numbers above 0")
        taller = number(c["taller"])
        if taller is None or not 0 <= taller <= 200:
            err(f"how much taller it is ({c['taller']}) isn't 0 to 200")
        for col in ("tunicR", "tunicG", "tunicB"):
            v = number(c[col])
            if v is None or not 0 <= v <= 255:
                err(f"its {col} ({c[col]}) isn't 0 to 255")
        if c["home"] != "MODBODY_ANYWHERE" and not re.fullmatch(r"SCENE_\w+", c["home"]):
            err(f"its home {c['home']} isn't a SCENE_* or MODBODY_ANYWHERE")
        elif c["home"].startswith("SCENE_MOD_") and c["home"] not in scenes:
            err(f"its home {c['home']} isn't a scene of the mod's own (src/mod_scenes.def)")
        if c["wearBody"] not in wear_bodies:
            err(f"its wear body {c['wearBody']} isn't a MODWEAR_BODY_* of src/mod_wear.h")
        elif c["wearBody"] in form_bodies:
            err(f"its wear body {c['wearBody']} is a form's own: a body's things are placed on a wear body of its own "
                "(past MODWEAR_BODY_HUMAN in src/mod_wear.h)")
        elif c["wearBody"] in seen_bodies:
            err(f"its wear body {c['wearBody']} is {seen_bodies[c['wearBody']]}'s too: each is one body's")
        seen_bodies.setdefault(c["wearBody"], c["body"])

        if c["places"] == "NULL":
            err("its places are NULL: ModBody_DrawBegin asks every body's (its answer, after ModForeign_Has, the piece's "
                "skeleton, eyes and mouths)")
        else:
            fn = function_body(body_c, c["places"])
            if fn is None:
                err(f"its places {c['places']} isn't a function of {TABLE_READER}")
            else:
                first = re.search(r"\bModForeign_Has\s*\(\s*(\w+)\s*\)|\bFOREIGN_\w+", fn)
                if not first or first.group(0).startswith("FOREIGN_") or first.group(1) != c["piece"]:
                    err(f"its places {c['places']} doesn't ask ModForeign_Has({c['piece']}) before it names a place "
                        "in the piece")
                if piece is not None and limbs:
                    prefix = f"FOREIGN_{piece[0].upper()}_"
                    defines = set(re.findall(r"^#define (FOREIGN_\w+)", (mod / "src/foreign" /
                                                                         f"{piece[0]}.h").read_text(), re.M)) \
                        if (mod / "src/foreign" / f"{piece[0]}.h").exists() else set()
                    for place in ("SKEL", "EYES", "MOUTHS"):
                        if not re.search(rf"\b{prefix}{place}\b", fn) or prefix + place not in defines:
                            err(f"its places {c['places']} don't name {prefix}{place} of src/foreign/{piece[0]}.h (a "
                                f"MODBODY_KIND_LIMBS body's skeleton, eyes and mouths: its description's roots)")
                    if not re.search(rf'#\s*include\s+"foreign/{piece[0]}\.h"', body_c):
                        err(f"{TABLE_READER} doesn't include foreign/{piece[0]}.h, its places' header")
            if not re.search(rf"\bconst\s+ModBodyPlaces\s*\*\s*{c['places']}\s*\(\s*void\s*\)\s*;", header):
                err(f"its places {c['places']} aren't declared in src/mod_body.h (const ModBodyPlaces* "
                    f"{c['places']}(void);)")
        if limbs and c["actor"] != "MODBODY_NO_ACTOR":
            err(f"its actor {c['actor']} isn't MODBODY_NO_ACTOR: a MODBODY_KIND_LIMBS body is drawn by Player's own "
                "draw")
        if not limbs and (not re.fullmatch(r"ACTOR_\w+", c["actor"]) or c["actor"] == "MODBODY_NO_ACTOR"):
            err(f"its actor {c['actor']} isn't an ACTOR_*: a MODBODY_KIND_OWN body's draw is its actor's")
        if c["voice"] != "0":
            voices = voice_lines(mod)
            if c["voice"] not in voices:
                err(f"its voice {c['voice']} isn't 0 or a line of src/mod_sfx.def's VOICE bank")
            elif len(voices) - voices.index(c["voice"]) < VOICE_BLOCK:
                err(f"its voice {c['voice']} has {len(voices) - voices.index(c['voice'])} voice lines from it on, not "
                    f"a block of {VOICE_BLOCK} (every voice call of his reaches one through voiceSfxIdOffset)")
        if c["rules"] != "NULL":
            m = re.fullmatch(r"&\s*(\w+)", c["rules"])
            if not m:
                err(f"its rules {c['rules']} aren't NULL or the address of a const ModBossBodyRules")
            else:
                errors += rules_errors(mod, m.group(1), where)

    return errors, len(lines)


def main():
    args = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    args.add_argument("mod", type=Path)
    args.add_argument("--def", dest="def_path", type=Path)
    args.add_argument("--body-c", type=Path)
    args.add_argument("--header", type=Path)
    args.add_argument("--wears", type=Path)
    a = args.parse_args()
    errors, count = check(a.mod, a.def_path, a.body_c, a.header, a.wears)
    if errors:
        for e in errors:
            print(f"ERROR: {e}")
        sys.exit(1)
    print(f"== {count} bodies on Link, each line's piece, look, wear body, places and rules checked")


if __name__ == "__main__":
    main()
