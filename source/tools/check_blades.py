#!/usr/bin/env python3
"""
The blade registry's check: src/mod_blades.def's lines (src/mod_blade.h) and the wears they name (src/mod_wears.def).

- every line has MOD_BLADE's columns (COLUMNS, 19), its id a MOD_BLADE_* of its own; line 0 is MOD_BLADE_OWN (a zeroed
  save chooses it), and there are at most MOD_BLADE_MAX lines (a bit each of modSave.bladeOwned and bladeFlat); every
  file that defines MOD_BLADE to read the lines (READERS) names COLUMNS as its parameters, in order, so a new column
  can't leave one reading the wrong one (tools/check_abilities.py and the play test read them by these names)
- append only: the lines git's HEAD has keep their places (a line's place is its id, kept in every file's save)
- a line's item is the game's (ITEM_*), Link's own sword (MOD_BLADE_ITEM_OWN), or ITEM_NONE for one of the mod's: the
  game's are owned as the game has them (MOD_BLADE_OWNED_GAME), the mod's by their bit (MOD_BLADE_OWNED_BIT)
- a mod blade's icon and name are gModBlade<Name>IconTex and NameTex, written by its blade module (tools/blade_<name>.py,
  a line of tools/gen_item_textures.py's BLADES); a game blade's are the game's (NULL)
- its flags make sense together: the Fierce Deity's own is never offered (FORM_FD, not CHOOSE); a blade that refuses a
  stomp neither flattens nor awakens; one that awakens names the line it awakens into (awakensTo, another line), and
  only one that awakens names one; one that takes a spin over has an effects actor (fx or fxFlat)
- its look and flat look are wears (MOD_WEAR_*, src/mod_wears.def) or MOD_WEAR_NONE, and a line that flattens
  (FLATTENS) names its flat look (a stomp never leaves the game's whole blade drawn); its size is above 0 and at most
  4000 (thousandths); its reach fits a u16; its damage, a strong blow's and a flat one's are 0 to 127
- its hit source is a blade's (MODBOSS_SRC_IS_BLADE, src/mod_boss_combat.h), and lines that share a source share their
  damage (dmg and dmgStrong; dmgFlat aside, a flat blade's own): a line that hits harder than another of its source has a
  source of its own (a MOD_SRC_*), so a boss can weigh it (hurt.source: the awakened Master Sword's
  MOD_SRC_MASTER_AWAKENED beside the Master Sword's MOD_SRC_MASTER)
- its effects' actors (fx while it's whole, fxFlat while it's flat: ModBlade_FxOf) are 0 or an ACTOR_*; fxFlat only on a
  line that flattens (FLATTENS), and never the same actor as its fx; no actor is the effects' actor of two lines (each
  ends itself by its own line, its params); each is one of the mod's own, started from the blade_fx template (tools/kit.py
  new-actor --kind blade_fx) and keeping its rules: its profile ACTORCAT_SWITCH, the going test in its Update (it ends
  itself when its line isn't in Link's hand or its effects aren't it any more), its traits row never TIME_STOP_EXEMPT;
  a line's that takes the spin over (TAKES_SPIN) keeps the takeover's two contracts: its overlay's sources (its .c and
  .inc.c files) say whether it would, writing gModBlade.spinReady (the one field of the registry's RAM an actor
  writes, and only such an actor), and its Destroy lets go of the hold the registry took for it
  (ModHold_End(play, &this->actor)), so Link is never left held by an actor that's gone
- the registry's RAM (gModBlade: the laid blade, the blade note, the struck notes, the effects' actor kept) is written
  only by z_mod_blade.c: the blade rest lays a blade with ModBlade_Lay and _Unlay, a stomp is ModBlade_Stomp, the
  note is taken with ModBlade_TakeStomped, never a field set by hand
- no file of the mod's but the registry's (z_mod_blade.c, mod_blade.h, mod_blades.def) names the game's swords
  (ITEM_SWORD_*, PLAYER_IA_SWORD_*, PLAYER_MELEEWEAPON_SWORD_*, EQUIP_VALUE_SWORD_*, nor their get-item models:
  GID_SWORD_*, OBJECT_GI_SWORD_*): a feature asks the registry (ModBlade_InHand, _Owned, _Chosen; a blade rest,
  ModBlade_LaidLook), and a boss reasons over its ability line (MOD_ABILITY_BLADE)

Its ability lines (fight, can) are tools/check_abilities.py's. tools/test_blade_checks.py plants a fault for each of
phase 3's rules (the readers, the effects' actors, the registry's RAM) and sees it refused.

Usage: check_blades.py <mod dir>
"""

import re
import subprocess
import sys
from pathlib import Path

COLUMNS = ("blade", "item", "owned", "flags", "look", "flat", "size", "reach", "dmg", "dmgStrong", "dmgFlat", "src",
           "fx", "fxFlat", "awakensTo", "fight", "can", "icon", "name")
# The files that define MOD_BLADE to read the lines: each names COLUMNS as its parameters
READERS = ("src/mod_blade.h", "src/code/z_mod_blade.c", "src/code/z_mod_ability.c")
# The registry's own files: the only ones that name the game's swords
OWN_FILES = {"src/code/z_mod_blade.c", "src/mod_blade.h", "src/mod_blades.def"}
GAME_SWORDS = re.compile(r"\b(?:ITEM_SWORD|PLAYER_IA_SWORD|PLAYER_MELEEWEAPON_SWORD|EQUIP_VALUE_SWORD|GID_SWORD|"
                         r"OBJECT_GI_SWORD)_\w+")
# A write to the registry's RAM (an assignment, a compound one, an increment or a decrement)
STATE_WRITE = re.compile(r"\bgModBlade\s*(?:(?:\.\w+|\[[^\]]*\])\s*)*(?:(?:<<|>>|[-+*/%|&^])?=(?!=)|\+\+|--)|"
                         r"(?:\+\+|--)\s*gModBlade\b")
STATE_OWNER = "src/code/z_mod_blade.c"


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


def blade_modules(mod):
    """{texture name: blade module} of every blade module tools/gen_item_textures.py's BLADES lists"""
    gen = (mod / "tools/gen_item_textures.py").read_text()
    m = re.search(r"^BLADES = \[(.*?)^\]", gen, re.S | re.M)
    listed = re.findall(r"\(\s*(blade_\w+)\s*,", m.group(1)) if m else []
    names = {}
    for module in listed:
        path = mod / "tools" / f"{module}.py"
        if path.exists():
            for tex in re.findall(r"\"(gModBlade\w+Tex)\"", path.read_text()):
                names[tex] = module
    return listed, names


# A write to the registry's spinReady: the one field an actor writes, a TAKES_SPIN line's effects' actor (its word that
# it would take the spin over this frame)
SPIN_READY_WRITE = re.compile(r"\bgModBlade\s*\.\s*spinReady\s*=(?!=)")


def actor_dir(mod, actor):
    """The overlay directory of `actor` (ACTOR_*), one of the mod's own, or None"""
    return next((d for d in sorted((mod / "src/overlays/actors").glob("ovl_*"))
                 if "ACTOR_" + d.name[len("ovl_"):].upper() == actor), None)


def function_body(code, name, params):
    """The body of `name`'s definition in `code` (its params a regex), whitespace taken out, or "" """
    head = re.search(r"\bvoid\s+" + name + r"\s*\(" + params + r"\)\s*\{", code)
    if not head:
        return ""
    depth, i = 0, head.end() - 1
    for j in range(i, len(code)):
        depth += {"{": 1, "}": -1}.get(code[j], 0)
        if depth == 0:
            break
    return re.sub(r"\s+", "", code[i:j + 1])


def spin_errors(mod, actor):
    """What's wrong with `actor` as a TAKES_SPIN line's effects' actor: its overlay's sources (.c and .inc.c) never
    write gModBlade.spinReady (its word, each update, that it would take the spin over), or its Destroy never lets go of
    the hold the registry took for it (ModHold_End(play, &this->actor))"""
    ovl = actor_dir(mod, actor)
    if ovl is None:
        return []
    name = ovl.name[len("ovl_"):]
    texts = [strip_comments(p.read_text()) for p in sorted(ovl.glob("*.c"))]
    errors = []
    if not any(SPIN_READY_WRITE.search(t) for t in texts):
        errors.append(f"it takes the spin over (TAKES_SPIN), and its sources ({ovl.relative_to(mod)}) never write "
                      "gModBlade.spinReady: the registry takes a spin over only while its actor says, each update, "
                      "that it would")
    main = ovl / f"z_{name.lower()}.c"
    destroy = function_body(strip_comments(main.read_text()) if main.exists() else "", name.replace("_", "") +
                            "_Destroy", r"\s*Actor\s*\*\s*thisx\s*,\s*PlayState\s*\*\s*play\s*")
    if "ModHold_End(play,&this->actor);" not in destroy:
        errors.append(f"it takes the spin over (TAKES_SPIN), and its Destroy ({main.relative_to(mod)}) doesn't let go "
                      "of the hold the registry took for it (ModHold_End(play, &this->actor)): Link would be left "
                      "held by an actor that's gone")
    return errors


def fx_actor_errors(mod, actor):
    """What's wrong with `actor` (ACTOR_*) as a blade's effects' actor: one of the mod's own, started from the blade_fx
    template (tools/kit.py new-actor --kind blade_fx) and keeping its rules: ACTORCAT_SWITCH (it updates after the
    collision pass and before Player), its going test first in its Update (it ends itself when its line isn't in
    Link's hand or its effects aren't this actor any more), and never TIME_STOP_EXEMPT in its traits row (a time stop
    freezes it)"""
    ovl = next((d for d in sorted((mod / "src/overlays/actors").glob("ovl_*"))
                if "ACTOR_" + d.name[len("ovl_"):].upper() == actor), None)
    if ovl is None:
        return ["isn't one of the mod's actors (src/overlays/actors/ovl_<Name>/): an effects' actor is a blade_fx "
                "actor, tools/kit.py new-actor <Name> --kind blade_fx --blade <line> [--flat]"]
    name = ovl.name[len("ovl_"):]
    source = ovl / f"z_{name.lower()}.c"
    if not source.exists():
        return [f"{source.relative_to(mod)} isn't there"]
    code = strip_comments(source.read_text())
    errors = []
    profile = re.search(r"ActorProfile\s+" + name + r"_Profile\s*=\s*\{([^}]*)\}", code)
    if not profile or [c.strip() for c in profile.group(1).split(",")][1:2] != ["ACTORCAT_SWITCH"]:
        errors.append(f"its profile ({source.relative_to(mod)}) isn't ACTORCAT_SWITCH: an effects' actor updates after "
                      "the frame's collision pass and before Player (tools/templates/blade_fx.c.in)")
    going = ("if((gModBlade.inHand!=this->line)||(ModBlade_FxOf(this->line)!=this->actor.id)){"
             "Actor_Kill(&this->actor);return;}")
    head = re.search(r"\bvoid\s+" + name.replace("_", "") + r"_Update\s*\(\s*Actor\s*\*\s*thisx\s*,\s*PlayState"
                     r"\s*\*\s*play\s*\)\s*\{", code)
    body = ""
    if head:
        depth, i = 0, head.end() - 1
        for j in range(i, len(code)):
            depth += {"{": 1, "}": -1}.get(code[j], 0)
            if depth == 0:
                break
        body = re.sub(r"\s+", "", code[i:j + 1])
    if going not in body:
        errors.append(f"its Update ({source.relative_to(mod)}) hasn't the going test (ends itself when "
                      "gModBlade.inHand isn't its line or ModBlade_FxOf(its line) isn't its id: "
                      "tools/templates/blade_fx.c.in), so it would outlive its blade")
    traits = strip_comments((mod / "src/code/z_mod_actor.c").read_text())
    aliases = {short for short, full in re.findall(r"^#define (\w+) (MOD_ACTOR_\w+)$", traits, re.M)
               if full == "MOD_ACTOR_TIME_STOP_EXEMPT"} | {"MOD_ACTOR_TIME_STOP_EXEMPT"}
    for row in re.findall(r"\{\s*" + actor + r"\s*,[^}]*\}", traits):
        if set(re.findall(r"\w+", row)) & aliases:
            errors.append("its traits row (src/code/z_mod_actor.c) is TIME_STOP_EXEMPT: a time stop freezes a blade's "
                          "effects with everything else")
    return errors


def reader_errors(mod):
    """Each file of READERS that defines no MOD_BLADE( or names other than COLUMNS, in order, as its parameters"""
    errors = []
    for rel in READERS:
        text = strip_comments((mod / rel).read_text()).replace("\\\n", " ")
        found = re.findall(r"#define MOD_BLADE\(([^)]*)\)", text)
        if not found:
            errors.append(f"{rel}: defines no MOD_BLADE( to read src/mod_blades.def's lines (READERS lists it)")
        for params in found:
            names = tuple(p.strip() for p in params.split(","))
            if names != COLUMNS:
                errors.append(f"{rel}: its MOD_BLADE( names ({', '.join(names)}), not the lines' columns "
                              f"({', '.join(COLUMNS)}): a column added to mod_blades.def is added to every reader")
    return errors


def state_write_errors(mod, spin_dirs=()):
    """Each write to gModBlade outside the registry (STATE_OWNER): the laid blade through ModBlade_Lay and _Unlay, the
    blade note through ModBlade_Stomp and _TakeStomped, the rest the registry's own rows'. One field is an actor's: a
    TAKES_SPIN line's effects' actor (its overlay among `spin_dirs`, relative paths) writes gModBlade.spinReady"""
    errors = []
    for path in sorted(list((mod / "src").rglob("*.c")) + list((mod / "src").rglob("*.h"))):
        rel = str(path.relative_to(mod))
        if rel == STATE_OWNER:
            continue
        for n, line in enumerate(strip_comments(path.read_text()).split("\n"), 1):
            found = STATE_WRITE.search(line)
            if found and SPIN_READY_WRITE.match(line, found.start()) and \
                    any(rel.startswith(d + "/") for d in spin_dirs):
                continue
            if found:
                errors.append(f"{rel}:{n}: writes the blade registry's RAM ({found.group(0).strip()}): only "
                              f"{STATE_OWNER} does; lay a blade with ModBlade_Lay and _Unlay, stomp one with "
                              "ModBlade_Stomp, take its note with ModBlade_TakeStomped")
    return errors


def main():
    mod = Path(sys.argv[1])
    errors = []
    lines = def_lines((mod / "src/mod_blades.def").read_text(), "MOD_BLADE")
    header = (mod / "src/mod_blade.h").read_text()
    most = int(re.search(r"#define MOD_BLADE_MAX (\d+)", header).group(1))
    wears = {cols[0] for cols in def_lines((mod / "src/mod_wears.def").read_text(), "MOD_WEAR")}
    combat = strip_comments((mod / "src/mod_boss_combat.h").read_text())
    m = re.search(r"#define MODBOSS_SRC_IS_BLADE\(src\)([^\n]*)", combat.replace("\\\n", " "))
    blade_srcs = set(re.findall(r"\bMOD_SRC_\w+", m.group(1))) if m else set()
    listed, tex_modules = blade_modules(mod)

    def err(i, what):
        name = lines[i][0] if i < len(lines) and lines[i] else f"line {i}"
        errors.append(f"src/mod_blades.def: {name} (line {i}): {what}")

    ids = [cols[0] for cols in lines]
    if not lines or ids[0] != "MOD_BLADE_OWN":
        errors.append("src/mod_blades.def: line 0 isn't MOD_BLADE_OWN (Link's own sword: a zeroed save chooses it)")
    if len(lines) > most:
        errors.append(f"src/mod_blades.def: {len(lines)} lines, past MOD_BLADE_MAX ({most}: a bit each of "
                      "modSave.bladeOwned and bladeFlat)")
    fx_of = {}
    spin_fx = set()
    damage_of = {}  # A hit source: (its first line, that line's dmg and dmgStrong)
    for i, cols in enumerate(lines):
        if len(cols) != len(COLUMNS):
            err(i, f"{len(cols)} columns, MOD_BLADE has {len(COLUMNS)} ({', '.join(COLUMNS)})")
            continue
        c = dict(zip(COLUMNS, cols))
        if not re.fullmatch(r"MOD_BLADE_[A-Z0-9_]+", c["blade"]) or ids.count(c["blade"]) > 1:
            err(i, "its id isn't a MOD_BLADE_* of its own")
        flags = set(re.findall(r"MOD_BLADE_[A-Z_]+", c["flags"])) if c["flags"] != "0" else set()
        game = c["item"] != "ITEM_NONE"
        if c["item"] not in ("ITEM_NONE", "MOD_BLADE_ITEM_OWN") and not re.fullmatch(r"ITEM_\w+", c["item"]):
            err(i, f"its item {c['item']} isn't ITEM_NONE, MOD_BLADE_ITEM_OWN or one of the game's items")
        if game and c["owned"] != "MOD_BLADE_OWNED_GAME":
            err(i, "the game's blade is owned as the game has it (MOD_BLADE_OWNED_GAME)")
        if not game and c["owned"] != "MOD_BLADE_OWNED_BIT":
            err(i, "a blade of the mod's is owned by its bit (MOD_BLADE_OWNED_BIT, ModBlade_Give)")
        if game:
            if c["icon"] != "NULL" or c["name"] != "NULL":
                err(i, "the game's blade has the game's icon and name: its icon and name columns are NULL")
        else:
            for col, kind in (("icon", "Icon"), ("name", "Name")):
                tex = c[col]
                if not re.fullmatch(r"gModBlade\w+" + kind + "Tex", tex):
                    err(i, f"its {col} {tex} isn't a gModBlade<Name>{kind}Tex")
                elif tex not in tex_modules:
                    err(i, f"its {col} {tex} isn't written by a blade module listed in tools/gen_item_textures.py's "
                        f"BLADES ({', '.join(listed)}): tools/kit.py new-blade starts one")
        if "MOD_BLADE_FORM_FD" in flags and "MOD_BLADE_CHOOSE" in flags:
            err(i, "the Fierce Deity's own (FORM_FD) is never offered in the blade slot (CHOOSE)")
        if "MOD_BLADE_REFUSES" in flags and flags & {"MOD_BLADE_FLATTENS", "MOD_BLADE_AWAKENS"}:
            err(i, "a blade that refuses a stomp neither flattens nor awakens")
        if "MOD_BLADE_FLATTENS" in flags and "MOD_BLADE_AWAKENS" in flags:
            err(i, "a stomp either flattens it or awakens it, not both")
        if ("MOD_BLADE_AWAKENS" in flags) != (c["awakensTo"] != "MOD_BLADE_NONE"):
            err(i, "a blade that awakens (AWAKENS) names the line it awakens into (awakensTo), and only it names one")
        if c["awakensTo"] != "MOD_BLADE_NONE" and (c["awakensTo"] not in ids or c["awakensTo"] == c["blade"]):
            err(i, f"it awakens into {c['awakensTo']}, which isn't another line")
        if "MOD_BLADE_TAKES_SPIN" in flags and c["fx"] == "0" and c["fxFlat"] == "0":
            err(i, "a blade that takes a spin over (TAKES_SPIN) has an effects actor (fx or fxFlat) to take it")
        for col in ("fx", "fxFlat"):
            if c[col] != "0" and not re.fullmatch(r"ACTOR_\w+", c[col]):
                err(i, f"its {col} {c[col]} isn't 0 or an ACTOR_*")
            elif c[col] != "0":
                fx_of.setdefault(c[col], []).append(c["blade"])
                if "MOD_BLADE_TAKES_SPIN" in flags:
                    spin_fx.add(c[col])
        if c["fxFlat"] != "0" and "MOD_BLADE_FLATTENS" not in flags:
            err(i, f"its fxFlat {c['fxFlat']} is an effect while it's flat, and it never flattens (FLATTENS)")
        if c["fxFlat"] != "0" and c["fxFlat"] == c["fx"]:
            err(i, f"its fx and fxFlat are both {c['fx']}: one actor ends itself by one of them (its going test, "
                "ModBlade_FxOf); an effect the same whole or flat is its fx with fxFlat 0 and no FLATTENS")
        for col in ("look", "flat"):
            if c[col] != "MOD_WEAR_NONE" and c[col] not in wears:
                err(i, f"its {col} {c[col]} isn't MOD_WEAR_NONE or a line of src/mod_wears.def")
        if "MOD_BLADE_FLATTENS" in flags and c["flat"] == "MOD_WEAR_NONE":
            err(i, "a blade that flattens (FLATTENS) names its flat look (flat: a wear, an object of the mod's own: "
                "tools/kit.py new-model <name> --object --modelkit and a line of src/mod_wears.def)")
        size, reach = number(c["size"]), number(c["reach"])
        if size is None or not 0 < size <= 4000:
            err(i, f"its size {c['size']} isn't 1 to 4000 thousandths")
        if reach is None or not 0 <= reach <= 0xFFFF:
            err(i, f"its reach {c['reach']} isn't 0 (the game's) to 65535")
        for col in ("dmg", "dmgStrong", "dmgFlat"):
            n = number(c[col])
            if n is None or not 0 <= n <= 127:
                err(i, f"its {col} {c[col]} isn't 0 (the game's) to 127")
        if c["src"] not in blade_srcs:
            err(i, f"its hit source {c['src']} isn't a blade's (MODBOSS_SRC_IS_BLADE, src/mod_boss_combat.h)")
        hits = (number(c["dmg"]), number(c["dmgStrong"]))
        first = damage_of.setdefault(c["src"], (c["blade"], hits))
        if first[1] != hits:
            err(i, f"its damage {hits[0]}/{hits[1]} isn't {first[0]}'s {first[1][0]}/{first[1][1]}, which shares its "
                f"hit source {c['src']}: a line that hits harder has a source of its own (a MOD_SRC_* in "
                "src/mod_boss_combat.h, a blade's: MODBOSS_SRC_IS_BLADE), so a boss can weigh it")
        if not re.fullmatch(r"MOD_FIGHT_\w+", c["fight"]):
            err(i, f"its fight rule {c['fight']} isn't a MOD_FIGHT_*")

    for actor, owners in sorted(fx_of.items()):
        if len(owners) > 1:
            errors.append(f"src/mod_blades.def: {actor} is the effects' actor of {', '.join(owners)}: one line each (it "
                          "ends itself by its line, its params)")
        errors += [f"src/mod_blades.def: {owners[0]}'s effects' actor {actor}: {e}" for e in fx_actor_errors(mod, actor)]
        if actor in spin_fx:
            errors += [f"src/mod_blades.def: {owners[0]}'s effects' actor {actor}: {e}" for e in spin_errors(mod, actor)]
    spin_dirs = [str(d.relative_to(mod)) for d in (actor_dir(mod, a) for a in sorted(spin_fx)) if d is not None]

    errors += reader_errors(mod)

    # Append only: the lines git's HEAD has keep their places
    head = subprocess.run(["git", "-C", str(mod), "show", "HEAD:./src/mod_blades.def"], capture_output=True, text=True)
    if head.returncode == 0:
        before = [cols[0] for cols in def_lines(head.stdout, "MOD_BLADE")]
        if ids[:len(before)] != before:
            errors.append("src/mod_blades.def: its lines are append only (a line's place is its id, kept in every "
                          f"file's save): HEAD has {', '.join(before)}, now {', '.join(ids[:len(before)])}")

    errors += state_write_errors(mod, spin_dirs)

    # The game's swords named only by the registry
    for path in sorted(list((mod / "src").rglob("*.c")) + list((mod / "src").rglob("*.h")) +
                       list((mod / "src").rglob("*.def"))):
        rel = str(path.relative_to(mod))
        if rel in OWN_FILES:
            continue
        for n, line in enumerate(strip_comments(path.read_text()).split("\n"), 1):
            found = GAME_SWORDS.search(line)
            if found:
                errors.append(f"{rel}:{n}: names the game's sword {found.group(0)}: only the blade registry does "
                              "(z_mod_blade.c); ask it (ModBlade_InHand, _Owned, _Chosen; ModBlade_LaidLook for a "
                              "blade's model) or its ability line")

    for e in errors:
        print(f"error: blades: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== {len(lines)} blades of {most} (src/mod_blades.def), {len(wears)} wears; the game's swords named and "
          "its RAM written only by the blade registry")


if __name__ == "__main__":
    main()
