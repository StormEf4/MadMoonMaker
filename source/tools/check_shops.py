#!/usr/bin/env python3
"""
The shops' check: every shopkeeper's stock (a `static const ModShopItem` table, src/mod_shop.h) says what the shop kit
and the game need of it, which the compilers can't see:

- an item of the game's (a GI_*) has the get-item model the game gives it: its `object` and `drawId` are the OBJECT_GI_*
  and GID_* of its line in the game's get-item table (z_player.c's sGetItemTable, read from the decomp), or 0 and
  GID_NONE for no model on the counter. The counter draws the GID_*'s display list from the object at segment 6, so a
  pair that doesn't match (two objects that both exist, OBJECT_GI_BOMB_1 and _2) draws another object's data: garbage
  or the RDP stopped, every frame the counter is in view;
- one of the mod's (ITEM_MOD_*) has 0 and GID_NONE (its icon is drawn, the item registry's);
- anything else isn't an item a shop can sell (a GI_* or one of the mod's);
- its `text`, its box, is a three-choice box (tools/kit.py new-text --choices "I'll buy it" "Something else" "No
  thanks"): the shop sends its three answers to buying it, the next item and the end, and a box with none would take A
  as "I'll buy it" (the conversation kit goes on to a question's first line), paying for it without asking. Its define
  is read from the shopkeeper's own files, its message from assets/text/mod_message_data.h. (Whether the box's
  choices are in their lines, one each, is tools/check_mod.py's.)

Usage: check_shops.py <mod dir> <decomp dir>              every shopkeeper under the mod's src/overlays
       check_shops.py --models <dir> <decomp dir>        the models only, of every shopkeeper under <dir> (the
                                                         templates check.sh renders, whose texts are stand-ins)
"""

import re
import sys
from pathlib import Path

from check_kit_calls import strip_c

GET_ITEM_TABLE = "src/overlays/actors/ovl_player_actor/z_player.c"
MESSAGES = "assets/text/mod_message_data.h"
FIELDS = ("item", "price", "text", "once", "cond", "object", "drawId")


def get_item_table(decomp):
    """{GI_*: (OBJECT_*, GID_*)} from the game's get-item table, each line under the comment naming its GI_*"""
    text = (decomp / GET_ITEM_TABLE).read_text()
    table = {gi: (obj, gid) for gi, obj, gid in
             re.findall(r"^\s*//\s*(GI_\w+)\s*\n\s*GET_ITEM\(\s*\w+\s*,\s*(\w+)\s*,\s*(\w+)\s*,", text, re.M)}
    if len(table) < 100:
        raise SystemExit(f"error: {decomp / GET_ITEM_TABLE}: read only {len(table)} lines of sGetItemTable (its "
                         "'// GI_X' then GET_ITEM(item, object, draw id, ...) lines)")
    return table


def stocks(path):
    """[(table name, line, {field: text})] of the ModShopItem tables in a C file"""
    code = strip_c(path.read_text())
    out = []
    for m in re.finditer(r"\bModShopItem\s+(\w+)\s*\[\s*\w*\s*\]\s*=\s*\{(.*?)\};", code, re.S):
        for entry in re.finditer(r"\{([^{}]*)\}", m.group(2)):
            values = [v.strip() for v in entry.group(1).split(",") if v.strip()]
            line = code.count("\n", 0, m.start(2) + entry.start()) + 1
            out.append((m.group(1), line, dict(zip(FIELDS, values)) if len(values) == len(FIELDS) else None))
    return out


def messages(mod):
    """{text id: its message's C, comments and strings blanked (its codes kept)} of the mod's messages"""
    code = strip_c((mod / MESSAGES).read_text())
    starts = list(re.finditer(r"\b(?:PEOPLE_)?DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)", code))
    return {int(m.group(1), 16): code[m.start():starts[i + 1].start() if i + 1 < len(starts) else len(code)]
            for i, m in enumerate(starts)}


def defines(directory):
    """{name: value} of the hex defines in an actor's own files (its texts', new-text's)"""
    out = {}
    for f in sorted(directory.glob("*.[ch]")):
        for name, value in re.findall(r"^\s*#\s*define\s+(\w+)\s+\(?\s*(0x[0-9A-Fa-f]+)\b", f.read_text(), re.M):
            out[name] = int(value, 16)
    return out


def check(root, decomp, mod=None):
    """Errors and the number of stock lines of every shopkeeper's C file under `root`; the texts too with `mod`"""
    table = get_item_table(decomp)
    texts = messages(mod) if mod else None
    errors, count = [], 0
    for path in sorted(root.rglob("*.c")):
        if path.name.endswith(".inc.c") or "ModShopItem" not in path.read_text():
            continue
        shown = path.relative_to(root.parent if mod is None else mod).as_posix()
        for name, line, fields in stocks(path):
            where = f"{shown}:{line}: {name}"
            if fields is None:
                errors.append(f"{where}: a line isn't {{ {', '.join(FIELDS)} }}")
                continue
            count += 1
            item, obj, gid = fields["item"], fields["object"], fields["drawId"]
            if item.startswith("GI_"):
                if item not in table:
                    errors.append(f"{where}: {item} isn't a line of the game's get-item table ({GET_ITEM_TABLE})")
                elif (obj, gid) != table[item] and not (obj == "0" and gid == "GID_NONE"):
                    errors.append(f"{where}: {item}'s model is {table[item][0]}, {table[item][1]} (the game's "
                                  f"get-item table), not {obj}, {gid} (or 0, GID_NONE for none on the counter)")
            elif item.startswith("ITEM_MOD_"):
                if (obj, gid) != ("0", "GID_NONE"):
                    errors.append(f"{where}: {item} is one of the mod's (its icon on the counter): its object and "
                                  f"model are 0, GID_NONE, not {obj}, {gid}")
            else:
                errors.append(f"{where}: {item} isn't an item a shop sells: a GI_* of the game's or an ITEM_MOD_* of "
                              "the mod's (src/mod_shop.h)")
            if texts is None:
                continue
            text = fields["text"]
            value = int(text, 16) if re.fullmatch(r"0x[0-9A-Fa-f]+", text) else defines(path.parent).get(text)
            if value is None:
                errors.append(f"{where}: its box, {text}, isn't a define in its own files (new-text's)")
            elif value not in texts:
                errors.append(f"{where}: its box, {text} (0x{value:04X}), isn't a message of {MESSAGES}")
            elif not re.search(r"\bTHREE_CHOICE\b", texts[value]):
                errors.append(f"{where}: its box, {text} (0x{value:04X}), isn't a three-choice box: write it with "
                              "tools/kit.py new-text --choices \"I'll buy it\" \"Something else\" \"No thanks\" (else "
                              "A on it buys the item without asking)")
    return errors, count


def main():
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == "--models":
        errors, count = check(Path(args[1]), Path(args[2]))
        what = "models"
    elif len(args) == 2:
        mod = Path(args[0])
        errors, count = check(mod / "src/overlays", Path(args[1]), mod)
        what = "models and boxes"
    else:
        raise SystemExit(__doc__)
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    if errors:
        raise SystemExit(1)
    print(f"== the shops' stock: {count} lines, their {what} as the game and the shop kit need them")


if __name__ == "__main__":
    main()
