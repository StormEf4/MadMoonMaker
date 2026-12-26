#!/usr/bin/env python3
"""
The body-items kit's check: src/mod_body_items.def's lines (src/mod_body_item.h; the code behind its names is
En_Mod_Body_Items', src/overlays/actors/ovl_En_Mod_Body_Items/z_en_mod_body_items.c).

- every reader (READERS: mod_body_item.h for the roots; the kit's actor for the lines) defines all six
  macros with their columns (COLUMNS), in order, and no other file includes the lines
- every line's body is a MODWEAR_BODY_* that a body of src/mod_bodies.def wears (its `wearBody`)
- MOD_BODY_ROOT: a root of that body's piece, by the piece header's name (FOREIGN_<PIECE>_<root> in
  src/foreign/<piece>.h), each root once (its id MODBODY_ROOT_<root>)
- MOD_BODY_LIST: one of the game's tables of Player's lists (a global `Gfx* name[]` of z_player_lib.c, declared extern
  by the kit's actor: no header has them) with its index MODBODY_KEY_FORM or an even equip index inside it, or one
  list of Link's own object (object_link_child.h's) with MODBODY_KEY_LIST; its condition MODBODY_IF_*, its root one
  of the body's own
- MOD_BODY_SHEATH: MODBODY_BACK_* and MODBODY_SHEATHED_*, its root one of the body's own, each state once, and a body
  with any covers every state (three backs by three sheathed)
- MOD_BODY_FRAME: a frame site (MODBODY_SITE_HELD, _FACE, _BOWSTRING), rsp 0 or MODBODY_FRAME_RSP, sizes 1 to 4000
  thousandths, a place of whole numbers; each site once a body
- MOD_BODY_VEC: a vector site (MODBODY_SITE_ARROW, _HOOKSHOT), MODBODY_VEC_SET or _SCALE, whole numbers; each once
- MOD_BODY_BLADE: a blade of src/mod_blades.def, its look MOD_WEAR_NONE or a wear placed on the body (a MOD_WEAR_AT
  line for it), never a blade's flat look; each blade once a body. Every blade line whose whole look has no place on
  a body with lines has its MOD_BODY_BLADE line there (no blade silently drawn as the human's list on the body), and
  every flat look a place there (but a form's own blade's: MOD_BLADE_FORM_*); MOD_BLADE_OWN's look is the first of three wears in a row, each placed on the body
  (ModBlade_OwnSword's order)
- every wear placed on a body's form (MODWEAR_BODY_HUMAN for the adult) has a place on the body too, or is the whole
  look of a blade with a MOD_BODY_BLADE line there, or is named in NOT_ON_BODY with why
- every root's offset is a whole number of eighths (the kit keeps them so)

A line is file scope: it never names a place in a piece (tools/check_foreign.py), only a root by name.

Usage: check_body_items.py <mod dir> [<decomp dir>] (without the decomp, a table's name and size aren't read)
"""

import re
import sys
from pathlib import Path

COLUMNS = {
    "MOD_BODY_ROOT": ("body", "root"),
    "MOD_BODY_LIST": ("body", "table", "index", "cond", "root"),
    "MOD_BODY_SHEATH": ("body", "back", "sheathed", "root"),
    "MOD_BODY_FRAME": ("body", "site", "rsp", "sx", "sy", "sz", "x", "y", "z"),
    "MOD_BODY_VEC": ("body", "site", "mode", "x", "y", "z"),
    "MOD_BODY_BLADE": ("body", "blade", "wear"),
}
READERS = ("src/mod_body_item.h", "src/overlays/actors/ovl_En_Mod_Body_Items/z_en_mod_body_items.c")
DEF = "src/mod_body_items.def"
FRAME_SITES = ("MODBODY_SITE_HELD", "MODBODY_SITE_FACE", "MODBODY_SITE_BOWSTRING")
VEC_SITES = ("MODBODY_SITE_ARROW", "MODBODY_SITE_HOOKSHOT")
BACKS = ("MODBODY_BACK_NONE", "MODBODY_BACK_HERO", "MODBODY_BACK_MIRROR")
SHEATHED = ("MODBODY_SHEATHED_NONE", "MODBODY_SHEATHED_MASTER", "MODBODY_SHEATHED_OTHER")
# Wears placed on a body's form that the body never wears, and why: (wear, body)
NOT_ON_BODY = {

}
# A body's form (mod_bodies.def's `form`) -> the wear body of that form
FORM_BODY = {"PLAYER_FORM_FIERCE_DEITY": "MODWEAR_BODY_FIERCE_DEITY", "PLAYER_FORM_GORON": "MODWEAR_BODY_GORON",
             "PLAYER_FORM_ZORA": "MODWEAR_BODY_ZORA", "PLAYER_FORM_DEKU": "MODWEAR_BODY_DEKU",
             "PLAYER_FORM_HUMAN": "MODWEAR_BODY_HUMAN"}
ITEM_C = "src/overlays/actors/ovl_En_Mod_Body_Items/z_en_mod_body_items.c"


def game_tables(decomp):
    """z_player_lib.c's global tables of lists: name -> entries (None without the decomp)"""
    if decomp is None:
        return None
    lib = decomp / "src/code/z_player_lib.c"
    if not lib.exists():
        return None
    text = strip_comments(lib.read_text())
    tables = {}
    for m in re.finditer(r"^Gfx\*\s+(\w+)\[[^\]]*\]\s*=\s*\{(.*?)\};", text, re.M | re.S):
        tables[m.group(1)] = len([e for e in m.group(2).split(",") if e.strip()])
    return tables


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
        return int(text.strip("()"), 0)
    except ValueError:
        return None


def reader_errors(mod):
    errors = []
    for rel in READERS:
        code = strip_comments((mod / rel).read_text())
        includes = re.search(r'#\s*include\s+"mod_body_items\.def"', code)
        if rel == READERS[0] and not includes:
            errors.append(f"{rel}: doesn't read {DEF} (the roots' ids)")
        if not includes:
            continue
        for macro, cols in COLUMNS.items():
            defs = list(re.finditer(r"#\s*define\s+" + macro + r"\s*\(([^)]*)\)", code))
            if not defs:
                errors.append(f"{rel}: reads {DEF} but defines no {macro}( (every reader defines all six)")
            for m in defs:
                params = tuple(p.strip(" \\\n\t") for p in m.group(1).split(","))
                if params != cols:
                    errors.append(f"{rel}: {macro}'s parameters are ({', '.join(params)}), not its columns "
                                  f"({', '.join(cols)})")
    for f in sorted(list((mod / "src").rglob("*.c")) + list((mod / "src").rglob("*.h"))):
        rel = f.relative_to(mod).as_posix()
        if rel not in READERS and re.search(r'#\s*include\s+"mod_body_items\.def"', strip_comments(f.read_text())):
            errors.append(f"{rel}: includes {DEF}: only {', '.join(READERS)} read its lines; ask the kit "
                          "(mod_body_item.h) instead")
    return errors


def main():
    mod = Path(sys.argv[1])
    decomp = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    tables = game_tables(decomp)
    item_c = strip_comments((mod / ITEM_C).read_text())
    link_child = (mod / "decomp/assets/objects/object_link_child/object_link_child.h") if decomp is None else \
        (decomp / "assets/objects/object_link_child/object_link_child.h")
    link_lists = set(re.findall(r"extern Gfx (\w+)\[\]", link_child.read_text())) if link_child.exists() else None
    errors = reader_errors(mod)
    text = (mod / DEF).read_text()

    # Each body's wear body -> its piece's header name (FOREIGN_<PIECE>_)
    foreign = {cols[1]: cols[0] for cols in def_lines((mod / "src/mod_foreign.def").read_text(), "DEFINE_FOREIGN")
               if len(cols) >= 2}
    bodies = {}
    forms = {}
    for cols in def_lines((mod / "src/mod_bodies.def").read_text(), "MOD_BODY"):
        if len(cols) == 18 and cols[2] in foreign:
            bodies[cols[13]] = foreign[cols[2]]
            forms[cols[13]] = FORM_BODY.get(cols[4])
    wears_text = (mod / "src/mod_wears.def").read_text()
    wears = {cols[0] for cols in def_lines(wears_text, "MOD_WEAR")}
    placed = {(cols[0], cols[1]) for cols in def_lines(wears_text, "MOD_WEAR_AT") if len(cols) > 1}
    wear_order = [cols[0] for cols in def_lines(wears_text, "MOD_WEAR")]
    blades = def_lines((mod / "src/mod_blades.def").read_text(), "MOD_BLADE")
    blade_ids = {cols[0] for cols in blades}
    blade_rows = {}
    flat_looks = {cols[5] for cols in blades if len(cols) > 5} - {"MOD_WEAR_NONE"}

    roots, count = {}, 0
    once = set()
    for macro, cols_names in COLUMNS.items():
        for cols in def_lines(text, macro):
            count += 1
            where = f"{DEF}: {macro}({', '.join(cols)})"

            def err(what):
                errors.append(f"{where}: {what}")

            if len(cols) != len(cols_names):
                err(f"{len(cols)} columns, not {len(cols_names)} ({', '.join(cols_names)})")
                continue
            c = dict(zip(cols_names, cols))
            piece = bodies.get(c["body"])
            if piece is None:
                err(f"its body {c['body']} isn't the wear body of a line of src/mod_bodies.def")
                continue
            if macro == "MOD_BODY_ROOT":
                header = mod / "src/foreign" / f"{piece}.h"
                name = f"FOREIGN_{piece.upper()}_{c['root']}"
                found = re.search(r"#\s*define\s+" + name + r"\s+(\w+)", header.read_text()) if header.exists() else None
                if not found:
                    err(f"its root {c['root']} isn't a place of the piece {piece} ({name} in src/foreign/{piece}.h)")
                elif (number(found.group(1)) or 0) % 8:
                    err(f"its root's offset {found.group(1)} isn't a whole number of eighths (the kit keeps them so)")
                if c["root"] in roots:
                    err(f"its root {c['root']} is a root already (MODBODY_ROOT_{c['root']})")
                roots.setdefault(c["root"], c["body"])
                continue
            if "root" in c and roots.get(c["root"]) != c["body"]:
                err(f"its root {c['root']} isn't a MOD_BODY_ROOT of {c['body']} above it")
            key = None
            if macro == "MOD_BODY_LIST":
                idx = number(c["index"])
                if c["index"] not in ("MODBODY_KEY_FORM", "MODBODY_KEY_LIST") and (idx is None or idx < 0 or idx % 2):
                    err(f"its index {c['index']} isn't MODBODY_KEY_FORM, _LIST or an even equip index")
                elif c["index"] == "MODBODY_KEY_LIST":
                    if link_lists is not None and c["table"] not in link_lists:
                        err(f"its list {c['table']} isn't a list of Link's own object (object_link_child.h)")
                else:
                    if tables is not None:
                        size = tables.get(c["table"])
                        need = 2 * 4 + 1 if c["index"] == "MODBODY_KEY_FORM" else idx + 1
                        if size is None:
                            err(f"its table {c['table']} isn't a global table of Player's lists (Gfx* {c['table']}[] "
                                "in z_player_lib.c)")
                        elif size < need:
                            err(f"its index {c['index']} is past the end of {c['table']} ({size} lists)")
                    if not re.search(r"extern\s+Gfx\s*\*\s*" + c["table"] + r"\s*\[\s*\]", item_c):
                        err(f"its table {c['table']} isn't declared extern in {ITEM_C} (no header has the game's "
                            "tables)")
                if c["cond"] not in ("MODBODY_IF_ANY", "MODBODY_IF_MASTER", "MODBODY_IF_NOT_MASTER"):
                    err(f"its condition {c['cond']} isn't a MODBODY_IF_*")
            elif macro == "MOD_BODY_SHEATH":
                if not re.fullmatch(r"MODBODY_BACK_\w+", c["back"]):
                    err(f"its back {c['back']} isn't a MODBODY_BACK_*")
                if not re.fullmatch(r"MODBODY_SHEATHED_\w+", c["sheathed"]):
                    err(f"its sheathed {c['sheathed']} isn't a MODBODY_SHEATHED_*")
                key = (macro, c["body"], c["back"], c["sheathed"])
            elif macro == "MOD_BODY_FRAME":
                if c["site"] not in FRAME_SITES:
                    err(f"its site {c['site']} isn't a frame site ({', '.join(FRAME_SITES)})")
                if c["rsp"] not in ("0", "MODBODY_FRAME_RSP"):
                    err(f"its rsp {c['rsp']} isn't 0 or MODBODY_FRAME_RSP")
                for col in ("sx", "sy", "sz"):
                    v = number(c[col])
                    if v is None or not 1 <= v <= 4000:
                        err(f"its {col} ({c[col]}) isn't 1 to 4000 thousandths")
                for col in ("x", "y", "z"):
                    if number(c[col]) is None:
                        err(f"its {col} ({c[col]}) isn't a whole number")
                key = (macro, c["body"], c["site"])
            elif macro == "MOD_BODY_VEC":
                if c["site"] not in VEC_SITES:
                    err(f"its site {c['site']} isn't a vector site ({', '.join(VEC_SITES)})")
                if c["mode"] not in ("MODBODY_VEC_SET", "MODBODY_VEC_SCALE"):
                    err(f"its mode {c['mode']} isn't MODBODY_VEC_SET or _SCALE")
                for col in ("x", "y", "z"):
                    if number(c[col]) is None:
                        err(f"its {col} ({c[col]}) isn't a whole number")
                key = (macro, c["body"], c["site"])
            elif macro == "MOD_BODY_BLADE":
                if c["blade"] not in blade_ids:
                    err(f"its blade {c['blade']} isn't a line of src/mod_blades.def")
                if c["wear"] != "MOD_WEAR_NONE":
                    if c["wear"] not in wears:
                        err(f"its look {c['wear']} isn't a line of src/mod_wears.def")
                    elif (c["wear"], c["body"]) not in placed:
                        err(f"its look {c['wear']} has no place on {c['body']} (a MOD_WEAR_AT line)")
                    if c["wear"] in flat_looks:
                        err(f"its look {c['wear']} is a blade's flat look: a body's blade line is its whole look")
                key = (macro, c["body"], c["blade"])
                blade_rows[(c["body"], c["blade"])] = c["wear"]
            if key is not None:
                if key in once:
                    err("a second line for the same thing: the first would win")
                once.add(key)

    sheaths = {(c[0], c[1], c[2]) for c in def_lines(text, "MOD_BODY_SHEATH") if len(c) == 4}
    lined = {c[0] for macro in COLUMNS for c in def_lines(text, macro) if c}
    for body in sorted(lined & set(bodies)):
        if any(b == body for b, _, _ in sheaths):
            for back in BACKS:
                for sheathed in SHEATHED:
                    if (body, back, sheathed) not in sheaths:
                        errors.append(f"{DEF}: {body} has sheath lines but none for ({back}, {sheathed})")
        for cols in blades:
            if len(cols) < 6:
                continue
            blade, look, flat = cols[0], cols[4], cols[5]
            if (body, blade) not in blade_rows and (look == "MOD_WEAR_NONE" or (look, body) not in placed):
                errors.append(f"{DEF}: {blade}'s look ({look}) has no place on {body} and no MOD_BODY_BLADE line "
                              "says what it is there (no blade drawn as the human's list on a body)")
            # (A form's own blade, the Fierce Deity's, is never in a body's hand: its body's form isn't his)
            if flat != "MOD_WEAR_NONE" and (flat, body) not in placed and "MOD_BLADE_FORM_" not in cols[3]:
                errors.append(f"{DEF}: {blade}'s flat look {flat} has no place on {body} (a MOD_WEAR_AT line)")
        own = blade_rows.get((body, "MOD_BLADE_OWN"))
        if own not in (None, "MOD_WEAR_NONE"):
            i = wear_order.index(own) if own in wear_order else -1
            three = wear_order[i:i + 3] if i >= 0 else []
            if len(three) < 3 or any((w, body) not in placed for w in three):
                errors.append(f"{DEF}: MOD_BLADE_OWN's look {own} on {body} isn't the first of three wears in a row "
                              "(the Kokiri, Razor and Gilded Swords: ModBlade_OwnSword's order), each placed there")
        whole = {cols[4] for cols in blades if len(cols) > 4 and (body, cols[0]) in blade_rows}
        form = forms.get(body)
        for wear, on in sorted(placed):
            if on == form and (wear, body) not in placed and wear not in whole and (wear, body) not in NOT_ON_BODY:
                errors.append(f"{DEF}: {wear} is placed on {form} but not on {body}, which is drawn on that form: a "
                              f"MOD_WEAR_AT line for {body}, or NOT_ON_BODY in {Path(__file__).name} with why")

    if errors:
        for e in errors:
            print(f"ERROR: {e}")
        sys.exit(1)
    print(f"== {count} body-item lines on {len(bodies)} bodies, {len(roots)} roots")


if __name__ == "__main__":
    main()
