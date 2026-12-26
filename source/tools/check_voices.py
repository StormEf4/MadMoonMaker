#!/usr/bin/env python3
"""
A game person's talk (src/mod_voice.h): what the mod says for a person of the game's is a line of one of its lists,
said by a voice (ovl_En_Voice) as Player takes the person's offer, never a line of the person's own.

- The dispatcher's onTalk rows (src/code/z_mod_hooks.c) are asked in their order: the item registry's (ModItem_OnTalk:
  the reactions), then the voice module's (ModVoice_OnTalk: the voices' tables) last, and no others;
- each line of src/mod_voices.def is MOD_VOICE(NAME, person, when), its name upper case and its own (append only: its
  place is its MODVOICE_<NAME>); its person a person of the game's (an ACTOR_* of the game's actor table, never one of
  the mod's own, which talk through ModTalk themselves, nor one whose traits row says NOT_PERSON), or the original a
  REPLACE line's remake stands in for (the same ACTOR_*); its `when` NULL or a query, s32 Fn(struct PlayState* play),
  declared in a src/mod_<module>.h that z_mod_voice.c includes;
- each line has its table in ovl_En_Voice/voices.inc.c (sVoice<NAME>Lines, _Conds and _Flags, tools/kit.py
  new-voice's), and no table is left without its line; a table's EVENT lines step only MODVOICE_STEP_THEIRS (the one
  step a voice has: Link handed back to the person once it's over);
- each line of src/mod_reactions.def is MOD_REACTION(person, item, flag, text, how): its person a person of the
  game's as above, its item one of the mod's (ITEM_MOD_*), its flag a save-flag row's (WEEKEVENTREG_MOD_*), its text a
  text of the mod's, its how MODSAY_ENDS or MODSAY_THEN_THEIRS, with | MODREACTION_WORN or not;
- nothing names ModItem_NpcReaction or MODREACTION_ENDS, the reactions' old hook (a line in the person's own actor).

Usage: check_voices.py <mod dir> <decomp dir>
"""

import re
import sys
from pathlib import Path

VOICE_FIELDS = ("name", "person", "when")
REACTION_FIELDS = ("person", "item", "flag", "text", "how")
HOWS = ("MODSAY_ENDS", "MODSAY_THEN_THEIRS")
STEP = "MODVOICE_STEP_THEIRS"
TABLES = "src/overlays/actors/ovl_En_Voice/voices.inc.c"


def strip_comments(text):
    return re.sub(r"/\*.*?\*/|//[^\n]*", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)


def def_lines(path, macro, fields):
    """[(line number, {field: text})] of a .def's `macro` lines, and the errors of reading them"""
    text = strip_comments(Path(path).read_text())
    out, errors = [], []
    for m in re.finditer(rf"^\s*{macro}\(([^()]*)\)", text, re.M):
        number = text.count("\n", 0, m.start()) + 1
        args = [a.strip() for a in m.group(1).split(",")]
        if len(args) != len(fields):
            errors.append(f"{Path(path).name}:{number}: not {macro}({', '.join(fields)}): {len(args)} fields")
            continue
        out.append((number, dict(zip(fields, args))))
    if len(re.findall(rf"\b{macro}\(", text)) - (1 if re.search(rf"#define {macro}\(", text) else 0) != \
            len(out) + len(errors):
        errors.append(f"{Path(path).name}: a {macro} line this check can't read (one line each, no parentheses in it)")
    return out, errors


def people(decomp, mod):
    """{ACTOR_*} of the game's own actors that may be a person here: in its actor table, not one of the mod's (a
    `// Mod` line), and not NOT_PERSON in the traits table"""
    table = (Path(decomp) / "include/tables/actor_table.h").read_text()
    game = set()
    for line in table.splitlines():
        m = re.match(r"^/\*\s*0x[0-9A-Fa-f]+\s*\*/\s*DEFINE_ACTOR\w*\(\s*\w+,\s*(ACTOR_\w+)", line)
        if m and "// Mod" not in line:
            game.add(m.group(1))
    traits = (Path(mod) / "src/code/z_mod_actor.c").read_text()
    not_person = set()
    for m in re.finditer(r"\{\s*(ACTOR_\w+),\s*0,\s*\w+,\s*([^}]+)\}", traits):
        if re.search(r"\b(?:NOT_PERSON|MOD_ACTOR_NOT_PERSON)\b", m.group(2)):
            not_person.add(m.group(1))
    return game - not_person, not_person


def queries(mod, source):
    """{s32 query(struct PlayState* play)} declared in a src/mod_*.h that `source` includes"""
    out = set()
    for h in sorted(Path(mod).glob("src/mod_*.h")):
        if f'#include "{h.name}"' in source:
            out.update(re.findall(r"^s32 (Mod\w+)\(struct PlayState\* play\);", h.read_text(), re.M))
    return out


def tables(text):
    """{NAME: its lines' text} of voices.inc.c's sVoice<NAME>Lines tables, and the {NAME} with Conds and Flags"""
    lines = {m.group(1): m.group(2) for m in
             re.finditer(r"static const ModTalkLine sVoice(\w+?)Lines\[\] = \{(.*?)\n\};", text, re.S)}
    conds = set(re.findall(r"\bModCond sVoice(\w+?)Conds\[", text))
    flags = set(re.findall(r"\bModFlag sVoice(\w+?)Flags\[", text))
    return lines, conds, flags


def hook_rows(mod):
    """The onTalk rows of the dispatcher, in order"""
    hooks = strip_comments((Path(mod) / "src/code/z_mod_hooks.c").read_text())
    return re.findall(r"MODHOOK_AT\(\s*onTalk\s*,\s*(\w+)\s*\)", hooks)


def check(mod, decomp, voices=None, inc=None):
    mod, decomp = Path(mod), Path(decomp)
    voices = Path(voices) if voices else mod / "src/mod_voices.def"
    inc = Path(inc) if inc else mod / TABLES
    errors = []
    rows = hook_rows(mod)
    want = ["ModItem_OnTalk", "ModVoice_OnTalk"]
    if any(r not in rows for r in want):
        errors.append("src/code/z_mod_hooks.c: the item registry's and the voice module's onTalk rows "
                      "(ModItem_OnTalk, ModVoice_OnTalk) are the reactions' and the voices' only way in")
    elif rows != want:
        errors.append(f"src/code/z_mod_hooks.c: the onTalk rows are {', '.join(rows)}: they're asked the item "
                      "registry's, then the voice module's (the first claim wins: a reaction, then a person's table), "
                      "and no others")
    persons, not_person = people(decomp, mod)
    voice_c = (mod / "src/code/z_mod_voice.c").read_text()
    asks = queries(mod, voice_c)
    lines, errs = def_lines(voices, "MOD_VOICE", VOICE_FIELDS)
    errors += errs
    text = strip_comments(inc.read_text())
    have, conds, flags = tables(text)
    seen = {}
    for number, line in lines:
        where = f"{voices.name}:{number}"
        name, person, when = line["name"], line["person"], line["when"]
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
            errors.append(f"{where}: {name}: a voice's name is upper case (MODVOICE_<NAME>)")
        if name in seen:
            errors.append(f"{where}: {name} is line {seen[name]}'s name too: one line each")
        seen.setdefault(name, number)
        if person in not_person:
            errors.append(f"{where}: its person {person} is NOT_PERSON in the traits table: no one to talk to")
        elif person not in persons:
            errors.append(f"{where}: its person {person} isn't a person of the game's (an ACTOR_* of its actor table, "
                          "never one of the mod's own, which talk through ModTalk themselves)")
        if when != "NULL" and when not in asks:
            errors.append(f"{where}: its when {when} isn't NULL or a query, s32 {when}(struct PlayState* play), "
                          "declared in a src/mod_<module>.h that src/code/z_mod_voice.c includes")
        if name not in have:
            errors.append(f"{where}: {name} has no table in {TABLES} (static const ModTalkLine sVoice{name}Lines[]: "
                          "tools/kit.py new-voice writes it)")
        for kind, names in (("Conds", conds), ("Flags", flags)):
            if name not in names:
                errors.append(f"{where}: {name} has no sVoice{name}{kind} in {TABLES} (an empty one has a line: "
                              "C89 wants one)")
    for name, body in have.items():
        if name not in seen:
            errors.append(f"{TABLES}: sVoice{name}Lines has no line in {voices.name} (MOD_VOICE({name}, ...))")
        for m in re.finditer(r"\{\s*MODTALK_EVENT\s*,\s*\{[^}]*\}\s*,\s*([^,]+),\s*([^,]+),", body):
            if m.group(2).strip() != STEP:
                errors.append(f"{TABLES}: sVoice{name}Lines has an EVENT line stepping {m.group(2).strip()}: a voice's "
                              f"only step is {STEP} (Link handed back to the person once it's over)")
    # The reactions
    reactions, errs = def_lines(mod / "src/mod_reactions.def", "MOD_REACTION", REACTION_FIELDS)
    errors += errs
    items = set()
    for h in (mod / "src").glob("*.h"):
        items.update(re.findall(r"#define (ITEM_MOD_\w+)", h.read_text()))
    items.update(re.findall(r"MOD_ITEM\(\s*(ITEM_MOD_\w+)", (mod / "src/mod_items.def").read_text()))
    texts = set()
    for h in (mod / "src").rglob("*.h"):
        texts.update(re.findall(r"^#define (MOD_\w+_TEXT_\w+) 0x3[Ee][0-9A-Fa-f]{2}\b", h.read_text(), re.M))
    for number, line in reactions:
        where = f"mod_reactions.def:{number}"
        if line["person"] not in persons:
            errors.append(f"{where}: its person {line['person']} isn't a person of the game's (an ACTOR_* of its "
                          "actor table, not the mod's, not NOT_PERSON)")
        if line["item"] not in items:
            errors.append(f"{where}: its item {line['item']} isn't one of the mod's (ITEM_MOD_*)")
        if not re.fullmatch(r"WEEKEVENTREG_MOD_\w+", line["flag"]):
            errors.append(f"{where}: its flag {line['flag']} isn't a save-flag row's (WEEKEVENTREG_MOD_*, "
                          "tools/mod_flags.py)")
        if line["text"] not in texts:
            errors.append(f"{where}: its text {line['text']} isn't a text of the mod's (tools/kit.py new-text)")
        how = [h.strip() for h in line["how"].split("|")]
        if not (how[0] in HOWS and (how[1:] == [] or how[1:] == ["MODREACTION_WORN"])):
            errors.append(f"{where}: its how {line['how']} isn't MODSAY_ENDS or MODSAY_THEN_THEIRS (| MODREACTION_WORN "
                          "for a line said only while the item is on)")
    # The old hook
    for path in sorted(list((mod / "src").rglob("*.[ch]")) + list((mod / "patches").glob("*.patch"))):
        body = path.read_text()
        for old in ("ModItem_NpcReaction", "MODREACTION_ENDS"):
            if re.search(rf"\b{old}\b", body):
                errors.append(f"{path.relative_to(mod)}: names {old}, the reactions' old hook: a reaction is a line of "
                              "src/mod_reactions.def, said through the onTalk rows (ModItem_OnTalk)")
    return errors, lines, reactions


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    errors, lines, reactions = check(sys.argv[1], sys.argv[2])
    for e in errors:
        print(f"error: a game person's talk: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== {len(lines)} voice(s) and {len(reactions)} reaction(s), each for a person of the game's, said through "
          "the onTalk rows in their order; every voice's table there, stepping only MODVOICE_STEP_THEIRS")


if __name__ == "__main__":
    main()
