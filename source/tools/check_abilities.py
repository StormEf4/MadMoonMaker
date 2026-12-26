#!/usr/bin/env python3
"""
Fails when something can give Link an ability without a line in the ability registry (src/code/z_mod_ability.c), so
the boss kit (and everything else that reasons over src/mod_ability.h's flags) always knows what it can do; and when a
line's fight rule isn't one on purpose, or is asked nowhere, so a new item is refused or allowed in a boss fight on
purpose, never by accident.

It finds the sources itself, so a new one can't be forgotten:
- every ITEM_MOD_* item named in src/*.h, and every line of the item registry (src/mod_items.def: the pouch's items,
  whose registry lines are their lines there, which z_mod_ability.c includes)
- every line of the songs' registry (src/mod_songs.def: the mod's own ocarina songs, MOD_ABILITY_SONG, whose registry
  lines are their lines there, which z_mod_ability.c includes too)
- every line of the blade registry (src/mod_blades.def: the blades Link swings on B, MOD_ABILITY_BLADE, whose registry
  lines are made from their fight and can columns, which z_mod_ability.c includes too)
- every line taking a song of the game's (src/mod_game_songs.def, MOD_ABILITY_GAME_SONG, whose registry lines are made
  from their fight column, a warp's travel, which z_mod_ability.c includes too)
- every ModPower (src/mod_ability.h), and every Player form (PlayerTransformation)

The fight rules (the boss kit's, src/mod_boss_rules.h):
- every line's rule is MOD_FIGHT_ALLOWED, _LIMITED or _REFUSED (MOD_FIGHT_DEFAULT is only for a boss's own rules), and
  a LIMITED line heals or restores magic (MOD_CAN_HEAL, MOD_CAN_RESTORE_MAGIC: the budget it draws on)
- every line's rule is asked somewhere: an item's by its press (ModItem_Press) and its C button
  (ModBoss_ItemBlocked, from the patched interface), a form's and a mask's by its mask's C button, a power's, a
  blade's and a transformation ability's by a ModBoss_Allows / _TryUse / _Spend call naming it (a call naming one by a
  variable, ability->type or a blade's line's id, asks them all; a vehicle's line, its line in the vehicle kit's sVehicles, is
  asked where ModVehicle_Line's is). NOT_ASKED has the lines nothing asks, each with why: it may
  only shrink
- no item's needs in src/mod_items.def say MOD_LINK_NO_FIGHT: whether a fight refuses it is its rule's, which a boss
  can change
- one mask at a time: every mask of the game's worn as itself (PlayerMask, the Mask of Truth to the Giant's) has a
  MOD_ABILITY_MASK line, and MOD_IS_MASK is on every MOD_ABILITY_MASK line and every form's line but the human's, and on
  no other line (a body's rules refuse them all by the flag)

And every weapon of the mod's has its hit source (weapon_source_errors), so a boss reads what hit it (hurt.source):
an actor of the mod's (src/overlays/actors/) whose sources strike for Link (AT_TYPE_PLAYER, in a collider's init or set
in its atFlags, in its own files or an overlay kit it includes: src/kit/*.inc.c, as an actor that takes Link's shots
from mod_link_shots.inc.c does) is a case of ModHit_Source (src/code/z_mod_boss_combat.c); none of the kit's own
actors strikes for Link. A code-segment file that strikes for Link is
one of CODE_STRIKERS, each with whose blow it is; an overlay kit whose collider strikes for Link only when its actor
asks (the hitbox kit's MOD_HITBOX_ENEMIES) is one of KIT_STRIKERS, and including it isn't striking for Link by itself

Usage: check_abilities.py <mod dir> <decomp dir>
"""

import re
import sys
from pathlib import Path

import check_blades
import check_songs

FIGHT_RULES = {"MOD_FIGHT_ALLOWED", "MOD_FIGHT_LIMITED", "MOD_FIGHT_REFUSED"}

# Registry lines whose fight rule nothing asks, and why. May only shrink
NOT_ASKED = {
    ("MOD_ABILITY_FORM", "PLAYER_FORM_HUMAN"): "his own form: there's no mask to grey",
}

ASKS = re.compile(r"\bModBoss_(?:Allows|TryUse|Spend)\(")

# Code-segment files with a collider that strikes for Link, and whose blow it is (ModHit_Source reads that actor)
CODE_STRIKERS = {
    "src/code/z_mod_link.c": "ModLink_Blow's cylinder, put up on Player (ACTOR_PLAYER: his form, the blade in hand)",
}
# Overlay kits with a collider that strikes for Link only when the actor asks it to, and whose blow it is then: an
# actor that includes one isn't taken to strike for Link by that alone
KIT_STRIKERS = {
    "kit/mod_boss_hitbox.inc.c": "ModHitbox_Init's: a boss's own blows that may strike enemies too "
                                 "(MOD_HITBOX_ENEMIES: a colossus's), never a weapon of Link's",
}
STRIKES = re.compile(r"\bAT_TYPE_PLAYER\b")
KIT_INCLUDE = re.compile(r'#include\s+"(kit/[\w.]+\.inc\.c)"')


def weapon_source_errors(mod):
    """Every actor of the mod's that strikes for Link (AT_TYPE_PLAYER in its sources or an overlay kit they include)
    is a case of ModHit_Source, and every code-segment file that does is one of CODE_STRIKERS: the errors"""
    errors = []
    combat = strip_comments((mod / "src/code/z_mod_boss_combat.c").read_text())
    body = function_body(combat, "ModHit_Source") or ""
    cases = set(re.findall(r"\bcase\s+(ACTOR_\w+)\s*:", body))
    for d in sorted((mod / "src/overlays/actors").iterdir()):
        files = sorted(d.glob("*.c"))
        if not files:
            continue
        texts = {f.name: strip_comments(f.read_text()) for f in files}
        kits = set()
        for text in texts.values():
            kits.update(KIT_INCLUDE.findall(text))
        for k in sorted(kits - set(KIT_STRIKERS)):
            path = mod / "src" / k
            if path.exists():
                texts[k] = strip_comments(path.read_text())
        where = [name for name, text in texts.items() if STRIKES.search(text)]
        if not where:
            continue
        profile = re.search(r"ActorProfile\s+\w+_Profile\s*=\s*\{\s*(?:/\*\*/)?\s*(ACTOR_\w+)",
                            "\n".join(texts.values()))
        actor = profile.group(1) if profile else d.name
        if actor not in cases:
            errors.append(f"{d.relative_to(mod)} strikes for Link (AT_TYPE_PLAYER in {', '.join(where)}) and {actor} "
                          "is no case of ModHit_Source (src/code/z_mod_boss_combat.c): a boss can't tell what hit it "
                          "(hurt.source); give it its MOD_SRC_* there")
    for path in sorted((mod / "src/code").glob("*.c")):
        rel = str(path.relative_to(mod))
        if rel == "src/code/z_mod_dev.c" or rel in CODE_STRIKERS:
            continue
        text = strip_comments(path.read_text())
        if re.search(r"\bAT_ON\s*\|\s*AT_TYPE_PLAYER\b|atFlags\s*[|]?=[^;]*AT_TYPE_PLAYER", text):
            errors.append(f"{rel} strikes for Link (AT_TYPE_PLAYER) and isn't one of check_abilities.py's "
                          "CODE_STRIKERS: name whose blow it is there, and that actor's case of ModHit_Source")
    for rel in CODE_STRIKERS:
        if not (mod / rel).exists() or not STRIKES.search(strip_comments((mod / rel).read_text())):
            errors.append(f"CODE_STRIKERS names {rel}, which strikes for Link no more: remove it")
    for k in KIT_STRIKERS:
        if not (mod / "src" / k).exists() or not STRIKES.search(strip_comments((mod / "src" / k).read_text())):
            errors.append(f"KIT_STRIKERS names src/{k}, which strikes for Link no more: remove it")
    return errors


def enum_members(text, name):
    """The members of `typedef enum <name> { ... } <name>;`, in order"""
    m = re.search(r"typedef enum " + name + r" \{(.*?)\}", text, re.S)
    if not m:
        sys.exit(f"error: enum {name} not found")
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", m.group(1), flags=re.S)
    return [p.split("=")[0].strip() for p in body.split(",") if p.strip()]


def strip_comments(text):
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)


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


def function_body(text, name):
    """The body of the function `name` defined in `text` (comments stripped), or ''"""
    m = re.search(r"^\w[^\n;]*\b" + name + r"\([^;{]*\)\s*\{", text, re.M)
    if not m:
        return ""
    depth, i = 0, m.end() - 1
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i:j]
    return text[i:]


def asked_lines(mod, decomp):
    """(kind, id) of every line whose rule something asks, and the kinds asked by a variable id (all their lines)"""
    asked, every = set(), set()
    for path in sorted((mod / "src").rglob("*.c")):
        text = strip_comments(path.read_text())
        for m in ASKS.finditer(text):
            args = [a.strip() for a in call_args(text, m.end() - 1).split(",", 2)]
            if len(args) < 3 or not args[1].startswith("MOD_ABILITY_"):
                continue
            ids = re.findall(r"\b(?:MOD_POWER|MOD_BLADE|ITEM_MOD|ITEM|PLAYER_FORM|PLAYER_MASK)_\w+",
                             args[2])
            if ids:
                asked.update((args[1], i) for i in ids)
            else:
                every.add(args[1])
    # The C buttons: every item (and through its mask, a form's line and a mask's), from the patched interface
    rules = strip_comments((mod / "src/code/z_mod_boss_rules.c").read_text())
    blocked = function_body(rules, "ModBoss_ItemBlocked")
    interface = strip_comments((decomp / "src/code/z_parameter.c").read_text())
    if blocked and "ModBoss_ItemBlocked(" in interface:
        every.add("MOD_ABILITY_ITEM")
        if "MOD_ABILITY_MASK" in blocked:
            every.add("MOD_ABILITY_MASK")
        asked.update(("MOD_ABILITY_FORM", f) for f in re.findall(r"\bPLAYER_FORM_\w+", blocked))
    # The vehicles: each line of the vehicle kit's registry (sVehicles, z_mod_link.c: its actor, its params, then its
    # kind and id) is asked by the fight rules for the vehicle Link's in (ModVehicle_Line's kind and id), wherever that's
    # asked
    link = strip_comments((mod / "src/code/z_mod_link.c").read_text())
    for path in sorted((mod / "src").rglob("*.c")):
        text = strip_comments(path.read_text())
        if re.search(r"\bModBoss_(?:Allows|TryUse)\(\s*play\s*,\s*ModVehicle_Line\(", text):
            asked.update(re.findall(r"\{\s*ACTOR_\w+\s*,\s*[-\w]+\s*,\s*(MOD_ABILITY_\w+)\s*,\s*(\w+)\s*,", link))
            break
    return asked, every


def main():
    mod = Path(sys.argv[1])
    decomp = Path(sys.argv[2])
    registry = (mod / "src/code/z_mod_ability.c").read_text()
    items = re.sub(r"/\*.*?\*/|//[^\n]*", "", (mod / "src/mod_items.def").read_text(), flags=re.S)
    # The item registry's lines: MOD_ITEM(item, id, owned, fight, can), the pouch items' lines in the ability registry
    item_lines = re.findall(r"MOD_ITEM\(\s*(ITEM_MOD_\w+),\s*\w+,\s*\w+,\s*(MOD_FIGHT_\w+)", items)
    if '#include "mod_items.def"' not in registry:
        sys.exit("error: src/code/z_mod_ability.c doesn't include mod_items.def, the pouch items' registry lines")
    entries = re.findall(r"\{\s*(MOD_ABILITY_\w+),\s*(\w+),\s*(MOD_FIGHT_\w+)", registry)
    entries += [("MOD_ABILITY_ITEM", item, fight) for item, fight in item_lines]
    # The songs' registry's lines: MOD_SONG(song, title, notes, instrument, learned, fight, can, ...), the mod's own
    # songs' lines in the ability registry
    songs = re.sub(r"/\*.*?\*/|//[^\n]*", "", (mod / "src/mod_songs.def").read_text(), flags=re.S)
    song_lines = re.findall(r'MOD_SONG\(\s*(MOD_SONG_\w+),\s*"[^"]*",\s*"[^"]*",\s*\w+,\s*\w+,\s*(MOD_FIGHT_\w+),'
                            r'\s*([^,]*),', songs)
    if '#include "mod_songs.def"' not in registry:
        sys.exit("error: src/code/z_mod_ability.c doesn't include mod_songs.def, the mod's songs' registry lines")
    if len(re.findall(r"\bMOD_SONG\(", songs)) != len(song_lines):
        sys.exit("error: a line of src/mod_songs.def isn't MOD_SONG(MOD_SONG_<name>, \"title\", \"notes\", instrument, "
                 "learned, MOD_FIGHT_*, can, ...): tools/check_songs.py says which")
    entries += [("MOD_ABILITY_SONG", song, fight) for song, fight, _ in song_lines]
    # The blade registry's lines (MOD_BLADE, its columns check_blades.COLUMNS, read by name), each blade's line in the
    # ability registry: its id, fight rule and MOD_CAN_* flags
    blades = re.sub(r"/\*.*?\*/|//[^\n]*", "", (mod / "src/mod_blades.def").read_text(), flags=re.S)
    blade_lines = []
    for m in re.finditer(r"\bMOD_BLADE\(", blades):
        args = [a.strip() for a in call_args(blades, m.end() - 1).split(",")]
        if len(args) != len(check_blades.COLUMNS):
            sys.exit(f"error: a line of src/mod_blades.def hasn't MOD_BLADE's {len(check_blades.COLUMNS)} columns: "
                     "tools/check_blades.py says which")
        cols = dict(zip(check_blades.COLUMNS, args))
        blade_lines.append((cols["blade"], cols["fight"], cols["can"]))
    if '#include "mod_blades.def"' not in registry:
        sys.exit("error: src/code/z_mod_ability.c doesn't include mod_blades.def, the blades' registry lines")
    entries += [("MOD_ABILITY_BLADE", blade, fight) for blade, fight, _ in blade_lines]
    # The game songs' lines: MOD_GAME_SONG(name, song, scene, when, does, text, entrance, onSong, fight), each a line in
    # the ability registry (a warp travels)
    if '#include "mod_game_songs.def"' not in registry:
        sys.exit("error: src/code/z_mod_ability.c doesn't include mod_game_songs.def, the game songs' registry lines")
    game_lines, game_errors = check_songs.song_lines(mod / "src/mod_game_songs.def", "MOD_GAME_SONG",
                                                     check_songs.GAME_FIELDS)
    if game_errors:
        sys.exit("error: " + "; ".join(game_errors) + " (tools/check_songs.py says more)")
    entries += [("MOD_ABILITY_GAME_SONG", line["name"], line["fight"]) for _, line in game_lines]
    have = {(kind, ident) for kind, ident, _ in entries}
    # Each line's flags too: the registry's own lines, and the pouch's (MOD_ITEM's fifth column)
    flags = {(k, i): f for k, i, f in re.findall(r"\{\s*(MOD_ABILITY_\w+),\s*(\w+),\s*MOD_FIGHT_\w+,\s*([^}]*)\}",
                                                    strip_comments(registry))}
    for item, f in re.findall(r"MOD_ITEM\(\s*(ITEM_MOD_\w+),\s*\w+,\s*\w+,\s*MOD_FIGHT_\w+,\s*([^,]*),", items):
        flags[("MOD_ABILITY_ITEM", item)] = f
    for song, _, f in song_lines:
        flags[("MOD_ABILITY_SONG", song)] = f
    for blade, _, f in blade_lines:
        flags[("MOD_ABILITY_BLADE", blade)] = f
    for _, line in game_lines:
        flags[("MOD_ABILITY_GAME_SONG", line["name"])] = "MOD_CAN_TRAVEL" if line["does"] == "MODSONG_WARP" else "0"
    missing = []

    def need(kind, ident, source):
        if (kind, ident) not in have:
            missing.append(f"{kind} {ident} ({source})")

    # An item named some other way than by a line in the item registry
    for header in sorted((mod / "src").glob("*.h")):
        for item in re.findall(r"#define (ITEM_MOD_\w+)", header.read_text()):
            need("MOD_ABILITY_ITEM", item, header.relative_to(mod))
    if len(re.findall(r"\bMOD_ITEM\(", items)) != len(item_lines):
        missing.append("a line of src/mod_items.def that isn't MOD_ITEM(ITEM_MOD_<name>, id, owned, MOD_FIGHT_*, ...)")

    for power in enum_members((mod / "src/mod_ability.h").read_text(), "ModPower"):
        if power != "MOD_POWER_COUNT":
            need("MOD_ABILITY_POWER", power, "ModPower")

    player = (decomp / "include/z64player.h").read_text()
    for form in enum_members(player, "PlayerTransformation"):
        if form != "PLAYER_FORM_MAX":
            need("MOD_ABILITY_FORM", form, "PlayerTransformation")

    seen = set()
    for kind, ident, _ in entries:
        if (kind, ident) in seen:
            missing.append(f"{kind} {ident} has two lines in the registry")
        seen.add((kind, ident))

    if missing:
        print("error: the ability registry (src/code/z_mod_ability.c) has no line for:", file=sys.stderr)
        for m in missing:
            print(f"  {m}", file=sys.stderr)
        print("Add one saying what it can do (MOD_CAN_*) and whether a boss fight refuses it: see src/mod_ability.h",
              file=sys.stderr)
        sys.exit(1)

    # The fight rules
    errors = []
    for kind, ident, fight in entries:
        if fight not in FIGHT_RULES:
            errors.append(f"{kind} {ident}: its fight rule is {fight}, not one of {', '.join(sorted(FIGHT_RULES))}")
        elif fight == "MOD_FIGHT_LIMITED" and not re.search(r"MOD_CAN_HEAL|MOD_CAN_RESTORE_MAGIC",
                                                            flags.get((kind, ident), "")):
            errors.append(f"{kind} {ident} is LIMITED but neither heals nor restores magic: no budget limits it")
    asked, every = asked_lines(mod, decomp)
    for key in sorted(have):
        if key[0] not in every and key not in asked and key not in NOT_ASKED:
            errors.append(f"{key[0]} {key[1]}: its fight rule is asked nowhere (ModBoss_Allows, _TryUse or _Spend "
                          "where it's used), so a boss can't refuse it")
    for key, why in NOT_ASKED.items():
        if key not in have:
            errors.append(f"NOT_ASKED names {key[0]} {key[1]}, which has no line: remove it")
        elif key in asked:
            errors.append(f"NOT_ASKED names {key[0]} {key[1]}, which a call names now: remove it")
    masks = enum_members(player, "PlayerMask")
    for mask in masks[masks.index("PLAYER_MASK_TRUTH"):masks.index("PLAYER_MASK_GIANT") + 1]:
        if ("MOD_ABILITY_MASK", mask) not in have:
            errors.append(f"MOD_ABILITY_MASK {mask}: no line (every mask worn as itself has one, MOD_IS_MASK on it)")
    for (kind, ident), f in sorted(flags.items()):
        should = kind == "MOD_ABILITY_MASK" or (kind == "MOD_ABILITY_FORM" and ident != "PLAYER_FORM_HUMAN")
        if should != bool(re.search(r"\bMOD_IS_MASK\b", f)):
            errors.append(f"{kind} {ident}: MOD_IS_MASK {'missing' if should else 'on a line that is no mask'} (it's "
                          "on every mask's line and every form's but the human's, nowhere else)")
    errors += weapon_source_errors(mod)
    if re.search(r"\bMOD_LINK_NO_FIGHT\b", items):
        errors.append("src/mod_items.def: an item's needs say MOD_LINK_NO_FIGHT; its fight rule decides that")
    if errors:
        print("error: the boss fight rules (src/mod_boss_rules.h):", file=sys.stderr)
        for e in errors:
            print(f"  {e}", file=sys.stderr)
        sys.exit(1)
    print(f"== {len(seen)} abilities, every item, power, form and transformation covered, each with a fight rule "
          f"asked where it's used ({len(NOT_ASKED)} never asked, on purpose)")


if __name__ == "__main__":
    main()
