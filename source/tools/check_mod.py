#!/usr/bin/env python3
"""
Cross-checks the mod's registries against each other, where nothing else would notice a mismatch (check.sh never
links, so a name that's only declared compiles fine and fails at the link, or in the game):

The actor table: every line marked `// Mod` (include/tables/actor_table.h in the decomp, through the patch)
- took a slot the game leaves unset (DEFINE_ACTOR_UNSET in the committed decomp);
- names one actor throughout: DEFINE_ACTOR(<Name>, ACTOR_<NAME>, ..., "<Name>");
- has its profile defined, not just declared: `ActorProfile <Name>_Profile = { ACTOR_<NAME>, ...` in a C file of
  src/overlays/actors/ovl_<Name>/. (The directory and the spec segment, ovl_<Name>, are checked by check.sh already:
  spec/mod_overlays.inc must be exactly what tools/gen_spec_overlays.py writes from the table, which fails on an actor
  without C files, and every C file must be in the ROM layout.)

The mod's text (assets/text/mod_message_data.h):
- no message id is defined twice;
- every text id the mod defines (`#define NAME 0x3Exx` in src/) is a message there, no two defines share an id, and
  every message has a define (one nothing names is dead, or named by number);
- no C file of the mod names a text id of its own range by number (0x3Exx) instead of by its define;
- the messages use only what the game's font has: the printable ASCII characters, escapes, and the charmap's
  sequences ([A], [C-Up], ...). msgenc encodes anything else without complaint (a curly quote becomes bytes the font
  draws as something else), so it fails here;
- a choice box (TWO_CHOICE, THREE_CHOICE: tools/kit.py new-text --choices) is its message's last box, one to a
  message, its choices its last lines (two or three, from the line the code starts, which holds none of the
  question's text), the question in the lines before them, four lines at most: the game draws the cursor on the box's last lines (Message_DrawTextNES, z_message_nes.c),
  and only A answers it (Message_ShouldAdvance), so a choice anywhere else is one the cursor never points at.
- every line is no wider than its box's (tools/textkit.py: drawn with the font's own widths, sNESFontWidths, and held
  to the widest line the game itself has in that box type, BOX_LINE_MAX, less a three-choice message's shift and a
  choice's indent); a box type with no row, or a code drawn as wide as the game's state makes it (NAME, TIME...), is
  refused until someone measures it.

Usage: check_mod.py <mod dir> <decomp dir>
"""

import ast
import re
import subprocess
import sys
from pathlib import Path

import textkit

ACTOR_LINE = re.compile(r"^/\* 0x([0-9A-F]+) \*/ (DEFINE_ACTOR\w*)\(([^)]*)\)(.*)$")
MOD_TEXT = range(0x3E00, 0x3F00)
# Tatl's hints on the mod's bosses: hint ids 0x65-0xFE (the game's end at 0x64), each the message 0x1900 plus it, and
# named by a define of the hint id, MOD_<FEATURE>_HINT_<NAME>
MOD_HINTS = range(0x65, 0xFF)
HINT_TEXT = 0x1900
# What to write instead of the characters people paste in by accident
CURLY = {"\u2018": "a straight quote, '", "\u2019": "a straight quote, '", "\u201C": 'a straight quote, \\"',
         "\u201D": 'a straight quote, \\"', "\u2026": "three dots", "\u2013": "-", "\u2014": "-"}


def actor_lines(text):
    """slot: (macro, args, rest of the line)"""
    lines = {}
    for line in text.splitlines():
        m = ACTOR_LINE.match(line.strip())
        if m:
            lines[int(m.group(1), 16)] = (m.group(2), [a.strip() for a in m.group(3).split(",")], m.group(4))
    return lines


def check_actors(mod, decomp):
    errors = []
    table = actor_lines((decomp / "include/tables/actor_table.h").read_text())
    vanilla = actor_lines(subprocess.run(["git", "-C", str(decomp), "show", "HEAD:include/tables/actor_table.h"],
                                         check=True, capture_output=True, text=True).stdout)
    count = 0
    for slot, (macro, args, rest) in sorted(table.items()):
        if "// Mod" not in rest:
            continue
        count += 1
        where = f"actor table slot 0x{slot:03X}"
        if vanilla.get(slot, ("",))[0] != "DEFINE_ACTOR_UNSET":
            errors.append(f"{where}: the game's own slot isn't unset there, so the mod's line replaced an actor of "
                          "the game's: take an unset slot")
        if macro != "DEFINE_ACTOR" or len(args) != 4:
            errors.append(f"{where}: expected DEFINE_ACTOR(<Name>, ACTOR_<NAME>, <alloc type>, \"<Name>\")")
            continue
        name, enum, _, debug = args
        if enum != "ACTOR_" + name.upper():
            errors.append(f"{where}: {name}'s id is {enum}, not ACTOR_{name.upper()}")
        if debug != f'"{name}"':
            errors.append(f"{where}: {name}'s debug name is {debug}, not \"{name}\"")
        ovl = mod / "src/overlays/actors" / ("ovl_" + name)
        profile = re.compile(r"^ActorProfile " + name + r"_Profile = \{\s*(?:/\*.*?\*/)?\s*(\w+)\s*,", re.M | re.S)
        found = [m.group(1) for f in sorted(ovl.glob("*.c")) if not generated(f)
                 for m in profile.finditer(f.read_text())]
        if len(found) != 1:
            errors.append(f"{where}: src/overlays/actors/ovl_{name}/ must define `ActorProfile {name}_Profile = "
                          f"{{ ... }}` once (found {len(found)}): the table's line links to it")
        elif found[0] != enum:
            errors.append(f"{where}: {name}_Profile's id is {found[0]}, not {enum}")
    return errors, count


def generated(f):
    """A file a generator writes (a *.inc.c headed "Generated by tools/", as check.sh's generated-file check reads it),
    checked against its generator instead: a hand-written *.inc.c (an overlay kit, src/kit/) is linted like any file"""
    if not f.name.endswith(".inc.c"):
        return False
    with open(f, errors="replace") as fh:
        return "Generated by tools/" in "".join(fh.readline() for _ in range(3))


def mod_c_files(mod):
    return [f for f in sorted(list((mod / "src").rglob("*.c")) + list((mod / "src").rglob("*.h")))
            if not generated(f)]


# A box's lines, and what ends a box
BOX_LINES = 4
BOX_BREAKS = ("BOX_BREAK", "BOX_BREAK2", "BOX_BREAK_DELAYED")
CHOICES = {"TWO_CHOICE": 2, "THREE_CHOICE": 3}


def choice_errors(body, where):
    """What's wrong with a message's choice box (its text as the C has it, comments blanked: strings and macros)"""
    boxes = [[""]]
    found = []
    for m in re.finditer(r'"((?:\\.|[^\\"\n])*)"|\b([A-Z_][A-Z0-9_]*)\b', body):
        if m.group(1) is not None:
            pieces = m.group(1).split("\\n")
            boxes[-1][-1] += pieces[0]
            boxes[-1] += pieces[1:]
        elif m.group(2) in BOX_BREAKS:
            boxes.append([""])
        elif m.group(2) == "NEWLINE":
            boxes[-1].append("")
        elif m.group(2) in CHOICES:
            # The line it starts holds no text yet (a colour code is none): the question ends with its \n first
            found.append((len(boxes) - 1, len(boxes[-1]) - 1, m.group(2), boxes[-1][-1].strip() != ""))
    errors = []
    if len(found) > 1:
        errors.append(f"{where}: {len(found)} choice codes: a message has one choice box at most")
    for box, line, code, shared in found[:1]:
        lines = boxes[box]
        if shared:
            errors.append(f"{where}: {code} must start its own line: end the question with \\n (the cursor is drawn "
                          f"on the box's last lines, so a question sharing a line with the first choice is pointed at)")
        if box != len(boxes) - 1:
            errors.append(f"{where}: its {code} box isn't its last: the game asks the question when the message ends")
        elif len(lines) - line != CHOICES[code]:
            errors.append(f"{where}: {code} needs its {CHOICES[code]} choices as the box's last lines, from the line "
                          f"the code starts (it has {len(lines) - line}): the cursor is drawn on the last lines")
        if len(lines) > BOX_LINES:
            errors.append(f"{where}: its choice box has {len(lines)} lines: the question and the choices share four")
    return errors


def check_text(mod, decomp):
    errors = []
    path = "assets/text/mod_message_data.h"
    text = (mod / path).read_text()
    # Comments out, strings kept
    code = re.sub(r'//[^\n]*|/\*.*?\*/|("(?:\\.|[^\\"\n])*")',
                  lambda m: m.group(1) or re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)

    messages = {}
    starts = list(re.finditer(r"\bDEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)", code))
    for i, m in enumerate(starts):
        textId = int(m.group(1), 16)
        line = code.count("\n", 0, m.start()) + 1
        if textId in messages:
            errors.append(f"{path}:{line}: message 0x{textId:04X} is defined twice (also line {messages[textId][0]})")
        end = starts[i + 1].start() if i + 1 < len(starts) else len(code)
        messages[textId] = (line, m.start(), end)
        errors += choice_errors(code[m.start():end], f"{path}:{line}: message 0x{textId:04X}")
        if textId not in MOD_TEXT and textId - HINT_TEXT not in MOD_HINTS:
            errors.append(f"{path}:{line}: message 0x{textId:04X} is outside the mod's range, 0x3E00-0x3EFF (or "
                          "0x1965-0x19FE for Tatl's hints)")

    # Widths: every line inside its box (textkit's measure, the game's own widest line in that box type)
    measure = textkit.Measure(decomp)
    for textId, msg in sorted(textkit.parse(mod / path, measure).items()):
        for b, box in enumerate(msg.boxes, 1):
            for n, line in enumerate(box, 1):
                where = f"{path}:{msg.line}: message 0x{textId:04X}, box {b}, line {n}"
                limit = textkit.line_max(msg, line)
                if line.variable:
                    errors.append(f"{where}: {', '.join(line.variable)} is drawn as wide as the game's state makes it: "
                                  "not measured yet (tools/textkit.py)")
                elif limit is None:
                    errors.append(f"{where}: box type 0x{msg.type:X} has no width in textkit.BOX_LINE_MAX: measure "
                                  "the game's own (tools/textkit.py --measure) before using it")
                elif line.px > limit:
                    errors.append(textkit.too_wide(where, line.px, limit))

    # Characters: printable ASCII, escapes, and the charmap's sequences
    charmap = sorted(ast.literal_eval((decomp / "assets/text/charmap.txt").read_text()), key=len, reverse=True)
    for m in re.finditer(r'"((?:\\.|[^\\"\n])*)"', code):
        s, i = m.group(1), 0
        line = code.count("\n", 0, m.start()) + 1
        while i < len(s):
            seq = next((k for k in charmap if s.startswith(k, i)), None)
            if seq:
                i += len(seq)
            elif s[i] == "\\":
                i += 4 if s[i + 1] == "x" else 2
            elif 0x20 <= ord(s[i]) <= 0x7E:
                i += 1
            else:
                hint = f": use {CURLY[s[i]]}" if s[i] in CURLY else ""
                errors.append(f"{path}:{line}: {s[i]!r} (U+{ord(s[i]):04X}) isn't in the game's font{hint}")
                i += 1

    # Defines: every one names a message, one each, and every message has one
    defines = {}
    for f in mod_c_files(mod):
        rel = f.relative_to(mod).as_posix()
        source = f.read_text()
        if source.startswith("// Generated by tools/foreign.py "):
            continue  # (A piece's header and hole: its numbers are places and sizes in the piece, never a text id)
        for m in re.finditer(r"^\s*#\s*define\s+(\w+)\s+\(?\s*(0x[0-9A-Fa-f]+)\b", source, re.M):
            value = int(m.group(2), 16)
            if re.fullmatch(r"MOD_\w+_HINT_\w+", m.group(1)) and value in MOD_HINTS:
                value += HINT_TEXT
            elif value not in MOD_TEXT:
                continue
            line = source.count("\n", 0, m.start()) + 1
            if value not in messages:
                errors.append(f"{rel}:{line}: {m.group(1)} is 0x{value:04X}, which {path} doesn't define")
            if value in defines:
                errors.append(f"{rel}:{line}: {m.group(1)} and {defines[value]} are the same message, 0x{value:04X}")
            defines[value] = m.group(1)
        # By number, outside a define (comments don't count)
        stripped = re.sub(r'//[^\n]*|/\*.*?\*/', lambda m: re.sub(r"[^\n]", " ", m.group(0)), source, flags=re.S)
        for m in re.finditer(r"\b0x3[Ee][0-9A-Fa-f]{2}\b", stripped):
            lineText = stripped[stripped.rfind("\n", 0, m.start()) + 1:stripped.find("\n", m.start())]
            if not re.match(r"\s*#\s*define\b", lineText):
                line = stripped.count("\n", 0, m.start()) + 1
                errors.append(f"{rel}:{line}: text id {m.group(0)} by number: use its define")
    for textId, (line, _, _) in sorted(messages.items()):
        if textId not in defines:
            errors.append(f"{path}:{line}: message 0x{textId:04X} has no define in src/ (MOD_<FEATURE>_TEXT_<NAME>)")
    return errors, len(messages)


def main():
    mod = Path(sys.argv[1])
    decomp = Path(sys.argv[2])
    errors, actors = check_actors(mod, decomp)
    textErrors, messages = check_text(mod, decomp)
    errors += textErrors
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== {actors} actors match their table lines and profiles, {messages} messages match their defines and the "
          "font, their lines their boxes' widths, and their choice boxes the cursor")


if __name__ == "__main__":
    main()
