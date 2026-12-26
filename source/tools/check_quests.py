#!/usr/bin/env python3
"""
The quest log's quests and the minigames (src/mod_quests.def, src/mod_games.def), against the save and the text. A
line past the save's room, or a step with no message, compiles and links: it fails here instead.

- No more lines than the save keeps (mod_quest.h's MOD_QUEST_MAX nibbles of modSave.questSteps, mod_game.h's
  MOD_GAME_MAX best scores of modSave.gameBest), less the last of each, kept for the trial build's (tools/kit.py trial
  adds a quest and a minigame to the mod's own: --trial, on the trial's copy, allows all of them); each name once,
  MOD_QUEST_* and MOD_GAME_*, and a quest's none of mod_quest.h's own (NONE, MAX, COUNT, TEXT_...: its enum would
  break).
- A quest's line: MODQUEST_KEEP or MODQUEST_CYCLE; 1 to MODQUEST_STEPS_MAX steps; its first step's message a define of
  src/mod_quest.h, and each of its steps' messages (that many ids in a row from it, as tools/kit.py new-quest writes
  them) a message of assets/text/mod_message_data.h with a define of its own (check_mod.py checks the text's font and
  its defines otherwise).
- A minigame's line: MODGAME_BEST_HIGH, _LOW or _NONE.
- Every MOD_QUEST_FLAG(quest, step) in src/ (a ModFlag of kind MOD_FLAG_QUEST: a place line's condition, a talk's IF
  or FLAG) names a quest of src/mod_quests.def and a step it has, 1 to its steps or MODQUEST_DONE, by number or
  MODQUEST_DONE (a quest's step asked or moved on by a table, never a place flag of its own).

Lines are append only (a line's place is its slot in every file's save): that git keeps, not this.

Usage: check_quests.py <mod dir> [decomp dir] [--trial]
"""

import re
import sys
from pathlib import Path


def def_lines(path, macro):
    """[args] of each MACRO(...) line, in order (comments out)"""
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", path.read_text(), flags=re.S)
    return [[a.strip() for a in m.group(1).split(",")] for m in re.finditer(rf"^\s*{macro}\(([^)]*)\)", text, re.M)]


def constant(path, name):
    m = re.search(rf"^#define {name} (\d+)\b", path.read_text(), re.M)
    if not m:
        raise SystemExit(f"error: {path} has no #define {name} (check_quests.py reads it)")
    return int(m.group(1))


def main():
    args = [a for a in sys.argv[1:] if a != "--trial"]
    trial = "--trial" in sys.argv[1:]
    mod = Path(args[0])
    errors = []
    quest_h = mod / "src/mod_quest.h"
    game_h = mod / "src/mod_game.h"
    quest_max = constant(quest_h, "MOD_QUEST_MAX")
    steps_max = constant(quest_h, "MODQUEST_STEPS_MAX")
    game_max = constant(game_h, "MOD_GAME_MAX")
    # The mod's own: the last of each kept for the trial build's
    kept = "" if trial else " (the save's last of each kept for the trial build's)"
    quest_room = quest_max if trial else quest_max - 1
    game_room = game_max if trial else game_max - 1
    # mod_quest.h's own names: a quest named one would break its enum (MOD_QUEST_NONE's line would be -1,)
    reserved = set(re.findall(r"^#define (MOD_QUEST_\w+)", quest_h.read_text(), re.M)) | {"MOD_QUEST_COUNT"}

    data = (mod / "assets/text/mod_message_data.h").read_text()
    messages = {int(m, 16) for m in re.findall(r"DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)", data)}
    defines = {}
    for f in sorted(list((mod / "src").rglob("*.h")) + list((mod / "src").rglob("*.c"))):
        for name, value in re.findall(r"^#define (\w+) +(0x3[Ee][0-9A-Fa-f]{2})\b", f.read_text(), re.M):
            defines.setdefault(int(value, 16), []).append(name)
    quest_defines = dict(re.findall(r"^#define (MOD_QUEST_TEXT_\w+) +(0x[0-9A-Fa-f]+)\b", quest_h.read_text(), re.M))
    # Its steps' names (new-quest --step-names): MOD_QUEST_<NAME>_STEP_<X> n, beside the texts
    step_names = {name: int(n) for name, n in
                  re.findall(r"^#define (MOD_QUEST_\w+_STEP_\w+) +(\d+)\b", quest_h.read_text(), re.M)}

    quests = def_lines(mod / "src/mod_quests.def", "MOD_QUEST")
    where = "src/mod_quests.def"
    if len(quests) > quest_room:
        errors.append(f"{where}: {len(quests)} lines, past the {quest_room} it has room for: the save keeps "
                      f"{quest_max} (modSave.questSteps){kept}")
    seen = set()
    for i, line in enumerate(quests):
        if len(line) != 4:
            errors.append(f"{where}: line {i} ({', '.join(line)}): a quest's line is MOD_QUEST(quest, keep, text, steps)")
            continue
        quest, keep, text, steps = line
        if not re.fullmatch(r"MOD_QUEST_\w+", quest) or quest in seen:
            errors.append(f"{where}: {quest}: a quest's name is MOD_QUEST_<NAME>, once")
        elif quest in reserved or quest.startswith("MOD_QUEST_TEXT_"):
            errors.append(f"{where}: {quest} is one of src/mod_quest.h's own names (NONE, MAX, COUNT, TEXT_...): its "
                          "enum would break")
        seen.add(quest)
        if keep not in ("MODQUEST_KEEP", "MODQUEST_CYCLE"):
            errors.append(f"{where}: {quest}: kept is MODQUEST_KEEP or MODQUEST_CYCLE, not {keep}")
        if not steps.isdigit() or not 1 <= int(steps) <= steps_max:
            errors.append(f"{where}: {quest}: 1 to {steps_max} steps (MODQUEST_STEPS_MAX), not {steps}")
            continue
        if text not in quest_defines:
            errors.append(f"{where}: {quest}: its first step's message {text} isn't a define of src/mod_quest.h")
            continue
        first = int(quest_defines[text], 16)
        for n in range(int(steps)):
            text_id = first + n
            if text_id not in messages:
                errors.append(f"{where}: {quest}: step {n + 1}'s message, 0x{text_id:04X} ({text} + {n}), isn't a "
                              "message of assets/text/mod_message_data.h: its steps' messages are in a row")
            elif text_id not in defines:
                errors.append(f"{where}: {quest}: step {n + 1}'s message, 0x{text_id:04X}, has no define")

    # The quests' steps asked or moved on by a table (MOD_FLAG_QUEST's ids)
    steps_of = {line[0]: int(line[3]) for line in quests if len(line) == 4 and line[3].isdigit()}
    flags = 0
    for f in sorted(list((mod / "src").rglob("*.h")) + list((mod / "src").rglob("*.c"))):
        if f == quest_h:
            continue
        code = re.sub(r"//[^\n]*|/\*.*?\*/", "", f.read_text(errors="replace"), flags=re.S)
        for m in re.finditer(r"\bMOD_QUEST_FLAG\(([^()]*)\)", code):
            flags += 1
            where = f"{f.relative_to(mod)}: MOD_QUEST_FLAG({m.group(1).strip()})"
            parts = [a.strip() for a in m.group(1).split(",")]
            if len(parts) != 2:
                errors.append(f"{where}: MOD_QUEST_FLAG(MOD_QUEST_<NAME>, step)")
                continue
            quest, step = parts
            if step in step_names:
                if not step.startswith(quest + "_STEP_"):
                    errors.append(f"{where}: {step} is another quest's step, not {quest}'s")
                    continue
                step = str(step_names[step])
            if quest not in steps_of:
                errors.append(f"{where}: {quest} isn't a quest of src/mod_quests.def")
            elif step != "MODQUEST_DONE" and not (step.isdigit() and 1 <= int(step) <= steps_of[quest]):
                errors.append(f"{where}: its step is 1 to {quest}'s {steps_of[quest]} (or its step's name), or "
                              f"MODQUEST_DONE, not {step}")

    games = def_lines(mod / "src/mod_games.def", "MOD_GAME")
    where = "src/mod_games.def"
    if len(games) > game_room:
        errors.append(f"{where}: {len(games)} lines, past the {game_room} it has room for: the save keeps {game_max} "
                      f"best scores (modSave.gameBest){kept}")
    seen = set()
    for i, line in enumerate(games):
        if len(line) != 2:
            errors.append(f"{where}: line {i} ({', '.join(line)}): a minigame's line is MOD_GAME(game, best)")
            continue
        game, best = line
        if not re.fullmatch(r"MOD_GAME_\w+", game) or game in seen:
            errors.append(f"{where}: {game}: a minigame's name is MOD_GAME_<NAME>, once")
        seen.add(game)
        if best not in ("MODGAME_BEST_HIGH", "MODGAME_BEST_LOW", "MODGAME_BEST_NONE"):
            errors.append(f"{where}: {game}: its best is MODGAME_BEST_HIGH, _LOW or _NONE, not {best}")

    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== {len(quests)} of {quest_room} quests and {len(games)} of {game_room} minigames{kept}: their slots, "
          f"steps and messages; {flags} quest steps asked or moved on by tables (MOD_QUEST_FLAG)")


if __name__ == "__main__":
    main()
