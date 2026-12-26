#!/usr/bin/env python3
"""
The item id check: no table of the game's is read by an item id that can be one of the mod's without a guard.

The mod's items have ids of their own, 0xD0 to 0xEF (src/mod_item.h), past the end of every table the game keeps by
item id (gItemIcons, gItemSlots, gItemPrices, sItemItemActions, the icon and name archives...). Such an id is on the
C buttons, in the pause menu's cursor and equipping (cursorItem, namedItem, equipTargetItem) and in the pouch's slot
(ModItem_PouchShown), so a table read by one of those reads past its end (the borrowed ids did, 772ebaa). This check
reads every C file of the game's (the decomp's own files, as the patch leaves them) and finds each subscript, and each
table macro (SLOT, AMMO, INV_CONTENT), whose index comes from one of those places: directly, or through a variable
of the same function given one. Each must be guarded in its statement or in the test of an if (or loop) whose block
holds it (a branch to the item registry, ModItem_*, or MOD_ITEM_IS_OWN_ID: `if (!MOD_ITEM_IS_OWN_ID(i) && ...) {`
guards every read in its block), or be in REVIEWED with the reason a mod item's id never gets there; a new one fails, and so does
a reviewed one that's gone (remove its line, so the list stays exact).

What it can't see: an id carried further (through a struct, another function's argument). Those places were audited
by hand: docs/how-it-works.md, "The item registry".

The blade slot's pause ids (MOD_BLADE_PAUSE_ID, 0x100 and up: src/mod_blade.h) are past every item id, in the item
page's cursorItem and namedItem only. They're held to the blade registry's own reads (blade_pause_ids below): every
read of cursorItem or namedItem in the patch's kaleido lines sits under MOD_BLADE_IS_PAUSE_ID or a ModBlade_* call, the
item name loader asks ModBlade_LoadName before the game's archive, the only pause id set is the blade slot's
(ModBlade_SlotCursorItem, in its own function), and the item cursor's blade branch returns before the game's item
description and C equip read cursorItem.

Usage: check_item_ids.py <mod dir> <decomp dir>   (the decomp with the patches applied, as setup.sh leaves it)
"""

import re
import subprocess
import sys
from pathlib import Path

from check_hooks import added_lines
from check_kit_calls import strip_c

# Where an item id that can be a mod item's comes from
SOURCES = re.compile(r"\b(GET_CUR_FORM_BTN_ITEM|BUTTON_ITEM_EQUIP|CUR_FORM_EQUIP|C_BTN_ITEM|buttonItems|"
                     r"equipTargetItem|cursorItem|namedItem|heldItemId|Player_GetItemOnButton|ModItem_PouchShown)\b")
# A guard: the statement asks the item registry, or tests the mod's id range (the registry's pouch API isn't one: its
# ModItem_PouchShown is a source)
GUARD = re.compile(r"\bModItem_(?!Pouch)\w+|\bMOD_ITEM_IS_OWN_ID\b")
# The game's tables read through a macro
TABLE_MACROS = re.compile(r"\b(SLOT|AMMO|INV_CONTENT)\s*\(")

# Reviewed reads with no guard: (file, table): (count, why a mod item's id never gets there)
MAGIC_ARROWS = ("drawn only in the magic arrows' equip states (sEquipState EQUIP_STATE_MAGIC_ARROW_*, with "
                "equipTargetItem 0xB5-0xB7), which a mod item's equip never enters: the pouch's starts at "
                "EQUIP_STATE_MOVE_TO_C_BTN (KaleidoScope_UpdatePouchCursor)")
ARROW_HUD = ("the equip animation's magic arrow branch (z_parameter.c): its test sends a mod item's id to the normal "
             "icon (ModItem_IsModItem), so only 0xB5-0xB7 get here")
REVIEWED = {
    ("src/code/z_parameter.c", "sMagicArrowEffectsR"): (1, ARROW_HUD),
    ("src/code/z_parameter.c", "sMagicArrowEffectsG"): (1, ARROW_HUD),
    ("src/code/z_parameter.c", "sMagicArrowEffectsB"): (1, ARROW_HUD),
    ("src/overlays/kaleido_scope/ovl_kaleido_scope/z_kaleido_item.c", "sMagicArrowEffectsR"): (1, MAGIC_ARROWS),
    ("src/overlays/kaleido_scope/ovl_kaleido_scope/z_kaleido_item.c", "sMagicArrowEffectsG"): (1, MAGIC_ARROWS),
    ("src/overlays/kaleido_scope/ovl_kaleido_scope/z_kaleido_item.c", "sMagicArrowEffectsB"): (1, MAGIC_ARROWS),
    ("src/overlays/kaleido_scope/ovl_kaleido_scope/z_kaleido_mask.c", "sMaskMagicArrowEffectsR"): (1, MAGIC_ARROWS),
    ("src/overlays/kaleido_scope/ovl_kaleido_scope/z_kaleido_mask.c", "sMaskMagicArrowEffectsG"): (1, MAGIC_ARROWS),
    ("src/overlays/kaleido_scope/ovl_kaleido_scope/z_kaleido_mask.c", "sMaskMagicArrowEffectsB"): (1, MAGIC_ARROWS),
}


def matching(code, start):
    """The index just past the bracket closing the one at code[start]"""
    depth = 0
    for i in range(start, len(code)):
        if code[i] in "([{":
            depth += 1
        elif code[i] in ")]}":
            depth -= 1
            if depth == 0:
                return i + 1
    return len(code)


def functions(code):
    """(start, end) of every top-level brace block: function bodies, and tables (which have no reads to find)"""
    blocks, depth, start = [], 0, 0
    for i, c in enumerate(code):
        if c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                blocks.append((start, i + 1))
    return blocks


def statement(code, pos):
    """The statement around code[pos]: from the last ';', '{' or '}' before it to the next ';'"""
    start = max(code.rfind(c, 0, pos) for c in ";{}") + 1
    end = code.find(";", pos)
    return code[start:end if end >= 0 else len(code)]


def block_guarded(body, pos):
    """Whether a block holding body[pos] is entered only through a guard: the test before one of its opening braces
    (`if (!MOD_ITEM_IS_OWN_ID(i) && ...) {`, the text back to the statement before it) asks the registry"""
    depth, opens = 0, []
    for i in range(pos - 1, -1, -1):
        if body[i] == "}":
            depth += 1
        elif body[i] == "{":
            if depth == 0:
                opens.append(i)
            else:
                depth -= 1
    for brace in opens:
        start = max(body.rfind(c, 0, brace) for c in ";{}") + 1
        if GUARD.search(body[start:brace]):
            return True
    return False


def reads(code):
    """(table, position) of every subscript or table macro indexed by an id from SOURCES, unguarded"""
    found = []
    for start, end in functions(code):
        body = code[start:end]
        # The function's variables given such an id
        tainted = {m.group(1) for m in re.finditer(r"\b(\w+)\s*=(?!=)[^;]*?" + SOURCES.pattern, body)}
        tainted -= {"pauseCtx", "play"}
        sources = SOURCES.pattern if not tainted else SOURCES.pattern + r"|\b(?:" + "|".join(sorted(tainted)) + r")\b"
        sources = re.compile(sources)
        for m in re.finditer(r"(\w+)\s*\[|" + TABLE_MACROS.pattern, body):
            bracket = m.end() - 1
            index = body[bracket + 1:matching(body, bracket) - 1]
            if not sources.search(index):
                continue
            table = m.group(1) or m.group(2)
            if table in ("cursorItem",):  # the pause menu's own array of cursor items, by page
                continue
            if GUARD.search(statement(body, m.start())) or block_guarded(body, m.start()):
                continue
            found.append((table, start + m.start()))
    return found


# The blade slot's pause ids: the kaleido files they're in, what reads one, and a blade guard
KALEIDO = "src/overlays/kaleido_scope/ovl_kaleido_scope/"
PAUSE_ID_READ = re.compile(r"\b(?:cursorItem|namedItem|texIndex)\b(?!\s*(?:\[[^\]]*\]\s*)?=(?!=))")
BLADE_GUARD = re.compile(r"\bMOD_BLADE_IS_PAUSE_ID\b|\bModBlade_\w+")


def function_text(code, name):
    """The (stripped) body of `name`'s definition, or None"""
    m = re.search(r"^[A-Za-z_][\w \*]*?\b" + name + r"\([^;{]*\)\s*\{", code, re.M)
    return None if not m else code[m.end():matching(code, m.end() - 1) - 1]


def blade_pause_ids(decomp, patch):
    """Errors where a blade slot's pause id could reach a table or text of the game's"""
    errors = []
    added = added_lines(patch)
    for path, lines in sorted(added.items()):
        if not path.startswith(KALEIDO):
            continue
        text = strip_c((decomp / path).read_text())
        code = text.split("\n")
        starts = [0]
        for line in code:
            starts.append(starts[-1] + len(line) + 1)
        for n in lines:
            line = code[n - 1]
            if not PAUSE_ID_READ.search(line):
                continue
            pos = starts[n - 1] + PAUSE_ID_READ.search(line).start()
            body_start = max(start for start, end in functions(text) if start <= pos) if functions(text) else 0
            body = text[body_start:]
            at = pos - body_start
            if BLADE_GUARD.search(statement(body, at)) or blade_block(body, at):
                continue
            errors.append(f"{path}:{n}: the patch reads a pause item id (cursorItem or namedItem) with no blade guard: "
                          "a blade slot's pause id (MOD_BLADE_PAUSE_ID, past every item id) can be there, so test "
                          "MOD_BLADE_IS_PAUSE_ID or ask the blade registry (ModBlade_*) first")
    nes = strip_c((decomp / (KALEIDO + "z_kaleido_scope_NES.c")).read_text())
    loader = function_text(nes, "Kaleido_LoadItemNameStatic")
    if loader is None or "ModBlade_LoadName" not in loader.split(";")[0]:
        errors.append(KALEIDO + "z_kaleido_scope_NES.c: Kaleido_LoadItemNameStatic doesn't ask ModBlade_LoadName "
                      "first: a blade slot's pause id would be read in the game's name archive")
    item = strip_c((decomp / (KALEIDO + "z_kaleido_item.c")).read_text())
    for name, body in ((m.group(1), function_text(item, m.group(1))) for m in
                       re.finditer(r"^[A-Za-z_][\w \*]*?\b(\w+)\([^;{]*\)\s*\{", item, re.M)):
        if body and "ModBlade_SlotCursorItem" in body and name != "KaleidoScope_UpdateBladeSlot":
            errors.append(f"{KALEIDO}z_kaleido_item.c: {name} sets a blade's pause id: only the blade slot's own "
                          "function (KaleidoScope_UpdateBladeSlot) does")
    cursor = function_text(item, "KaleidoScope_UpdateItemCursor") or ""
    branch = re.search(r"ModBlade_SlotShown\(\)\)\s*\{\s*KaleidoScope_UpdateBladeSlot\(play\);(?:[^{}]|\{[^{}]*\})*?"
                       r"return;", cursor)
    for read in ("Message_PauseMenu_ShowDescription", "equipTargetItem = cursorItem"):
        at = cursor.find(read)
        if at >= 0 and (branch is None or branch.start() > at):
            errors.append(f"{KALEIDO}z_kaleido_item.c: KaleidoScope_UpdateItemCursor reads cursorItem ({read}) "
                          "before the blade slot's branch returns: a blade's pause id would reach it")
    return errors


def blade_block(body, pos):
    """Whether a block holding body[pos] is entered only through a blade guard"""
    depth = 0
    for i in range(pos - 1, -1, -1):
        if body[i] == "}":
            depth += 1
        elif body[i] == "{":
            if depth == 0:
                start = max(body.rfind(c, 0, i) for c in ";{}") + 1
                if BLADE_GUARD.search(body[start:i]):
                    return True
            else:
                depth -= 1
    return False


POOL_NAME_MAX = 27  # mod_item.h's MOD_POOL_NAME_MAX


def pool_errors(mod):
    """The item pool (src/mod_pool.def) against the item registry (src/mod_items.def): every item line in exactly one
    entry, each entry's items the registry's (the second ITEM_NONE or another), its name a tick box's (ASCII, at most
    POOL_NAME_MAX characters, no comma: mm-mod-patcher.py --pool-off takes a list of them), unique, at most 32 entries
    (the mask's bits). The errors and the entries' count"""
    strip = lambda t: re.sub(r"//[^\n]*|/\*.*?\*/", "", t, flags=re.S)  # noqa: E731
    items = re.findall(r"^MOD_ITEM\((ITEM_MOD_\w+),", strip((mod / "src/mod_items.def").read_text()), re.M)
    text = strip((mod / "src/mod_pool.def").read_text())
    entries = re.findall(r'^MOD_POOL\("([^"]*)", (\w+), (\w+)\)', text, re.M)
    errors = []
    if len(entries) != len(re.findall(r"^\s*MOD_POOL\(", text, re.M)):
        errors.append("src/mod_pool.def: a line isn't MOD_POOL(\"name\", ITEM_MOD_X, ITEM_MOD_Y or ITEM_NONE)")
    if len(entries) > 32:
        errors.append(f"src/mod_pool.def: {len(entries)} entries, past the mask's 32 bits")
    seen, names = {}, {}
    for name, first, second in entries:
        if not name or len(name) > POOL_NAME_MAX or "," in name or not all(32 <= ord(c) < 127 for c in name):
            errors.append(f"src/mod_pool.def: {name!r}: a tick box's name is 1 to {POOL_NAME_MAX} ASCII characters, "
                          "no comma")
        if name.lower() in names:
            errors.append(f"src/mod_pool.def: {name!r} names two entries")
        names[name.lower()] = True
        for item in (first,) + ((second,) if second != "ITEM_NONE" else ()):
            if item not in items:
                errors.append(f"src/mod_pool.def: {name!r}: {item} isn't a line of src/mod_items.def")
            elif item in seen:
                errors.append(f"src/mod_pool.def: {item} is in two entries ({seen[item]!r} and {name!r})")
            seen.setdefault(item, name)
    for item in items:
        if item not in seen:
            errors.append(f"{item} is in no entry of the item pool, src/mod_pool.def (tools/kit.py new-item writes "
                          "its line: an entry of its own, or --pool-with another's)")
    return errors, len(entries)


def main():
    mod = Path(sys.argv[1])
    decomp = Path(sys.argv[2])
    files = subprocess.run(["git", "-C", str(decomp), "ls-files", "src"], check=True, capture_output=True,
                           text=True).stdout.split()
    counts, where = {}, {}
    for path in sorted(f for f in files if f.endswith(".c")):
        code = strip_c((decomp / path).read_text())
        for table, pos in reads(code):
            key = (path, table)
            counts[key] = counts.get(key, 0) + 1
            where.setdefault(key, []).append(code.count("\n", 0, pos) + 1)

    patch = "".join(p.read_text() for p in sorted((mod / "patches").glob("*.patch")))
    errors = blade_pause_ids(decomp, patch)
    pool, pool_count = pool_errors(mod)
    errors += pool
    for key in sorted(set(counts) | set(REVIEWED)):
        path, table = key
        have, allowed = counts.get(key, 0), REVIEWED.get(key, (0, ""))[0]
        if have > allowed:
            lines = ", ".join(str(n) for n in where[key])
            errors.append(f"{path}:{lines}: {table} is read by an item id that can be a mod item's (0xD0 and up, past "
                          "its end): branch to the item registry first (ModItem_*, or MOD_ITEM_IS_OWN_ID), or show "
                          "that no mod item gets there and add it to REVIEWED (tools/check_item_ids.py)")
        elif have < allowed:
            errors.append(f"{path}: {table}: {allowed} reviewed but {have} left: lower its line in REVIEWED "
                          "(tools/check_item_ids.py), so the list stays exact")
    for e in errors:
        print(f"error: item ids: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== {sum(1 for f in files if f.endswith('.c'))} game C files read, {sum(counts.values())} reviewed reads by an item id with no guard; "
          f"the blade slot's pause ids read only by the blade registry; every item in one of the pool's "
          f"{pool_count} entries")


if __name__ == "__main__":
    main()
