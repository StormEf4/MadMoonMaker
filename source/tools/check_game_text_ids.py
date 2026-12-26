#!/usr/bin/env python3
"""
Fails when one of the mod's messages has the id of one of the game's own: the game's text table then has the id
twice, and the message the game finds first wins. The game's text only exists once a build has extracted it from the
ROM (extracted/n64-us/text/message_data.h): scripts/build.sh runs this, and scripts/check.sh does on the mod's text
and the trial copy's (it prints 'skipped' and passes without the game's text, as on CI's Check). Only ids are
compared: no game text is printed.

With the game's text, it also fails when a game message is in one of the mod's ranges (0x3E00-0x3EFF and Tatl's
hints 0x1965-0x19FE: tools/check_mod.py's MOD_TEXT, MOD_HINTS and HINT_TEXT, the one place they're kept), so no id a
picker of tools/kit.py hands out can be the game's, and when the one game message the mod names by number
(MODTALK_TEXT_ITEM_PROMPT, src/mod_talk.h) isn't one of the game's.

The game's own lines the mod names (src/mod_game_texts.def, src/mod_game_text.h: a game person's own line by day,
form or mask, shown by a talk's MODTALK_TEXT_PICKED line) are checked too. Without the ROM: each line's actor is one of
the game's, its first id is named by that actor's vanilla source (decomp/src/overlays/actors/ovl_<X>/, which proves
it's that person's own), its name is once; and no C file of the mod's names a game message by number
(Message_StartTextbox, Message_ContinueTextbox or a textId set to a number outside the mod's own ranges: the game's
lines are named, never numbered). With the game's text: every id of every line is a game message, each one box run that
ends there (its header names no next message, which the game would go on to by itself past where the talk kit reads
it, and it ends in no choice, which nobody would answer), and MODTALK_TEXT_PICKED (src/mod_talk.h) isn't one.

Usage: check_game_text_ids.py <mod's assets/text/mod_message_data.h> <the game's extracted text/message_data.h>
"""

import re
import sys
from pathlib import Path

from check_mod import HINT_TEXT, MOD_HINTS, MOD_TEXT

ID = re.compile(r"DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)")
# The decomp's own two last messages (message_data.h: Font_LoadOrderedFont's), not the ROM's
DECOMP_OWN = {0xFFFC, 0xFFFD}
# A line of src/mod_game_texts.def
GAME_TEXT_LINE = re.compile(r"^\s*MOD_GAME_TEXT\(([^)]*)\)", re.M)
# A game message named by number in the mod's C: a box opened or continued with one, or a textId set to one
BY_NUMBER = re.compile(r"\bMessage_(?:StartTextbox|ContinueTextbox)\s*\(\s*[^,()]+(?:\([^()]*\))?\s*,\s*"
                       r"(0x[0-9A-Fa-f]+|\d+)\b|\btextId\s*=\s*(0x[0-9A-Fa-f]+|\d+)\b")


def ids(path):
    return {int(m.group(1), 16) for m in ID.finditer(Path(path).read_text(errors="replace"))}


def strip_comments(text):
    return re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)


def game_text_lines(mod):
    """[(name, actor, first id, count, line number)] of src/mod_game_texts.def, in order, and the errors reading it"""
    path = Path(mod) / "src/mod_game_texts.def"
    if not path.exists():
        return [], [f"{path}: no such file (the game's own lines by name)"]
    text = path.read_text()
    code = re.sub(r"//[^\n]*|/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
    lines, errors = [], []
    for m in GAME_TEXT_LINE.finditer(code):
        number = code.count("\n", 0, m.start()) + 1
        args = [a.strip() for a in m.group(1).split(",")]
        if len(args) != 4 or not re.fullmatch(r"[A-Z][A-Z0-9_]*", args[0]) or not args[1].startswith("ACTOR_") or \
                not re.fullmatch(r"0x[0-9A-Fa-f]{1,4}", args[2]) or not re.fullmatch(r"\d+", args[3]):
            errors.append(f"src/mod_game_texts.def:{number}: MOD_GAME_TEXT(NAME, ACTOR_X, 0xNNNN, count)")
            continue
        lines.append((args[0], args[1], int(args[2], 16), int(args[3]), number))
    return lines, errors


def actor_source(decomp, actor):
    """The game's actor's overlay directory (decomp/src/overlays/actors/ovl_<X>), or None for one that isn't the
    game's (not in the actor table, or a // Mod line)"""
    table = (Path(decomp) / "include/tables/actor_table.h").read_text()
    m = re.search(rf"DEFINE_ACTOR\w*\(\s*(\w+)\s*,\s*{re.escape(actor)}\s*,[^\n]*", table)
    if not m or "// Mod" in m.group(0):
        return None
    return Path(decomp) / "src/overlays/actors" / f"ovl_{m.group(1)}"


def source_error(decomp, actor, first):
    """Why a line's actor and first id aren't a game person's own line (None when they are): the actor is the game's
    and its vanilla source names the id as a number"""
    ovl = actor_source(decomp, actor)
    if ovl is None:
        return f"{actor} isn't an actor of the game's (the actor table, not a // Mod line)"
    names = set()
    for c in sorted(ovl.glob("*.c")):
        names |= {int(n, 16) for n in re.findall(r"\b0x[0-9A-Fa-f]+\b", strip_comments(c.read_text(errors="replace")))}
    if first not in names:
        return (f"0x{first:04X} isn't named by {actor}'s source ({ovl.name}/*.c): a game person's own line is one his "
                "actor shows")
    return None


def shape_errors(text_id, shapes):
    """Why a game message isn't one box run a PICKED line can show (None when it is), from its shape (numbers only)"""
    if text_id not in shapes:
        return f"0x{text_id:04X} isn't a message of the game's"
    shape = shapes[text_id]
    if shape["next"] != 0xFFFF:
        return (f"0x{text_id:04X}'s header names a next message (0x{shape['next']:04X}): the game would go on to it by "
                "itself, past where the talk kit reads the box")
    if shape["choice"]:
        return f"0x{text_id:04X} ends in a choice ({shape['choice']}): nobody would answer it"
    return None


def number_errors(mod):
    """The mod's C files that name a game message by number"""
    errors = []
    mine = list(MOD_TEXT) + list(range(HINT_TEXT + MOD_HINTS.start, HINT_TEXT + MOD_HINTS.stop))
    src = Path(mod) / "src"
    for f in sorted(list(src.rglob("*.c")) + list(src.rglob("*.h"))):
        code = strip_comments(f.read_text(errors="replace"))
        for m in BY_NUMBER.finditer(code):
            value = int(m.group(1) or m.group(2), 0)
            if value != 0 and value not in mine:
                errors.append(f"{f.relative_to(mod)}:{code.count(chr(10), 0, m.start()) + 1}: names a game message by "
                              f"number (0x{value:04X}): name it, a line of src/mod_game_texts.def "
                              "(tools/kit.py new-game-text) shown by MODTALK_TEXT_PICKED")
    return errors


def main():
    mod, game = sys.argv[1], sys.argv[2]
    mod_dir = Path(mod).resolve().parents[2]
    decomp = Path(game).resolve().parents[3]
    # Without the ROM: the lines' actors and first ids (their vanilla sources), and no game message by number
    lines, errors = game_text_lines(mod_dir)
    seen = set()
    for name, actor, first, count, number in lines:
        where = f"src/mod_game_texts.def:{number}: {name}"
        if name in seen or name == "ENUM_END":
            errors.append(f"{where}: a line's name is once (and not ENUM_END, the enum's end)")
        seen.add(name)
        if count < 1:
            errors.append(f"{where}: its count is 1 or more")
        why = source_error(decomp, actor, first)
        if why:
            errors.append(f"{where}: {why}")
    errors += number_errors(mod_dir)
    if not Path(game).exists():
        for e in errors:
            print(f"error: {e}", file=sys.stderr)
        if errors:
            sys.exit(1)
        print(f"== {len(lines)} lines of the game's own by name (their actors' sources), no game message by number; "
              f"the rest skipped: the game's text isn't extracted ({game}: no ROM)")
        return
    modIds, gameIds = ids(mod), ids(game) - DECOMP_OWN
    clash = sorted(modIds & gameIds)
    if clash:
        errors.append("these mod messages have the id of one of the game's own (the game's would be shown): " +
                      " ".join(f"0x{i:04X}" for i in clash))
    hints = range(HINT_TEXT + MOD_HINTS.start, HINT_TEXT + MOD_HINTS.stop)
    for what, ids_range in (("the mod's text", MOD_TEXT), ("Tatl's hints of the mod's", hints)):
        inside = sorted(i for i in gameIds if i in ids_range)
        if inside:
            errors.append(f"the game has messages in {what}, 0x{ids_range.start:04X}-0x{ids_range.stop - 1:04X}: " +
                          " ".join(f"0x{i:04X}" for i in inside))
    talk = Path(mod).resolve().parents[2] / "src/mod_talk.h"
    m = re.search(r"^#define MODTALK_TEXT_ITEM_PROMPT\s+(0x[0-9A-Fa-f]+)", talk.read_text(), re.M)
    if not m:
        errors.append(f"{talk}: no MODTALK_TEXT_ITEM_PROMPT define to check")
    elif int(m.group(1), 16) not in gameIds:
        errors.append(f"MODTALK_TEXT_ITEM_PROMPT ({m.group(1)}, src/mod_talk.h) isn't one of the game's messages")
    m = re.search(r"^#define MODTALK_TEXT_PICKED\s+(0x[0-9A-Fa-f]+)", talk.read_text(), re.M)
    if not m:
        errors.append(f"{talk}: no MODTALK_TEXT_PICKED define to check")
    elif int(m.group(1), 16) in gameIds | modIds:
        errors.append(f"MODTALK_TEXT_PICKED ({m.group(1)}, src/mod_talk.h) is a message's id: a line naming it would "
                      "show that message")
    # Every id of every line of the game's own by name: a game message, one box run that ends there
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import textkit  # noqa: E402

    shapes = textkit.game_shapes(decomp)
    named = 0
    for name, actor, first, count, number in lines:
        for text_id in range(first, first + count):
            named += 1
            why = shape_errors(text_id, shapes)
            if why:
                errors.append(f"src/mod_game_texts.def:{number}: {name} + {text_id - first}: {why}")
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    last19 = max((i for i in gameIds if i >> 8 == 0x19), default=None)
    high = {i >> 8 for i in gameIds}
    free, h = [], 0
    while h < 0x100:
        if h in high:
            h += 1
            continue
        end = h
        while end + 1 < 0x100 and end + 1 not in high:
            end += 1
        free.append(f"0x{h:02X}" if end == h else f"0x{h:02X}-0x{end:02X}")
        h = end + 1
    print(f"== {len(modIds)} mod messages, no id shared with the game's {len(gameIds)} (its 0x19xx end at "
          f"0x{last19:04X}; high bytes it has none of: {', '.join(free)}); {len(lines)} lines of the game's own by "
          f"name, {named} messages, each one box run")


if __name__ == "__main__":
    main()
