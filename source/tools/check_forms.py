#!/usr/bin/env python3
"""
The form check: no actor of the game's decides by Link's form with nothing for the Fierce Deity.

In this mod the Fierce Deity's Mask is worn anywhere, so the game's people meet a form they never met in the game: a
switch on Link's form with no case for him did nothing (Syateki_Man's: no text box, a talk that never ended), and a
table read by `form - 1` read before its start (En_Toto's audition rows). Whom the game's people take a form for is
its line in the ability registry (MOD_SEEN_AS_HUMAN: src/mod_ability.h), asked with ModAbility_SeenForm, so a form or
a disguise that should count as Human Link is one line there, never another case in each actor.

This check reads every C file of the game's (the decomp's own files, as the patch leaves them) and finds:
- every switch on Link's form (`player->transformation`, `GET_PLAYER_FORM`, `gSaveContext.save.playerForm`, a
  `((Player*)actor)->transformation`): it asks ModAbility_SeenForm, or has a case PLAYER_FORM_FIERCE_DEITY of its own
  (what's true of him alone: his size at the Bombers' hideout), or a default that does something (a `default: break;`
  is no answer: it's the bug);
- every subscript by Link's form less one (`table[playerForm - 1]`): its index asks ModAbility_SeenForm, or it's
  guarded by a test of PLAYER_FORM_FIERCE_DEITY in its statement or in the test of an if (or loop) whose block holds
  it.
Each other one is in REVIEWED, by file and function, with the reason the Fierce Deity is fine there (or why changing
it is a play change, the user's call), and that list may only shrink: a new one fails, and so does a reviewed one
that's gone (lower or remove its line, so the list stays exact).

Usage: check_forms.py <mod dir> <decomp dir>   (the decomp with the patches applied, as setup.sh leaves it)
"""

import re
import subprocess
import sys
from pathlib import Path

from check_kit_calls import strip_c

# Link's form, read
FORM = re.compile(r"\w+(?:->|\.)transformation\b|\(\s*\(\s*Player\s*\*\s*\)\s*[\w>.-]+\s*\)\s*->\s*transformation\b"
                  r"|\bGET_PLAYER_FORM\b|\b[\w.]*playerForm\b")
ASKS = re.compile(r"\bModAbility_SeenForm\s*\(")
FIERCE_DEITY = re.compile(r"\bPLAYER_FORM_FIERCE_DEITY\b")
SWITCH = re.compile(r"\bswitch\s*\(")

NOTHING_FOR_HIM = "the Fierce Deity gets nothing here, as in the game's own Termina"
HEAD_TILT = ("the head's tilt while they talk: the Fierce Deity keeps the last one set (Human Link's or the default "
             "straight head), a look")
# Reviewed sites with nothing for the Fierce Deity: (file, function, "switch" or "index"): (count, why)
REVIEWED = {
    ("src/overlays/actors/ovl_En_Dg/z_en_dg.c", "EnDg_ShouldReactToNonHumanPlayer", "switch"): (
        1, "false for him, as for Human Link: the dogs don't react to him"),
    ("src/overlays/actors/ovl_En_Dg/z_en_dg.c", "EnDg_ChooseActionForForm", "switch"): (
        1, "a dog goes on as it was (Human Link's behaviour when he put the mask on as Human Link); asking "
           "ModAbility_SeenForm would make it Human Link's always, a play change: the user's call"),
    ("src/overlays/actors/ovl_En_Bal/z_en_bal.c", "EnBal_SetRecognizedPlayerForm", "switch"): (
        1, "Tingle remembers no form for him (Zora Link's bits, none), so he's met as new each time; a play change "
           "to make it Human Link's: the user's call"),
    ("src/overlays/actors/ovl_En_Bombers/z_en_bombers.c", "EnBombers_UpdateTalk", "switch"): (1, HEAD_TILT),
    ("src/overlays/actors/ovl_En_Bombers2/z_en_bombers2.c", "EnBombers2_Talking", "switch"): (1, HEAD_TILT),
    ("src/overlays/actors/ovl_En_Bomjima/z_en_bomjima.c", "func_80C00284", "switch"): (1, HEAD_TILT),
    ("src/overlays/actors/ovl_En_Go/z_en_go.c", "EnGo_HandleOpenShrineCutscene", "switch"): (
        1, "the gatekeeper opens the shrine for him and keeps no flag of it (it's opened again each time he asks); "
           "a play change to make it Human Link's flag: the user's call"),
    ("src/overlays/actors/ovl_En_Mm3/z_en_mm3.c", "func_80A6FFAC", "switch"): (
        1, "the postman's counting game: a best time he never keeps for the Fierce Deity (none set below), so no "
           "heart piece for him; a play change to count him as Human Link: the user's call"),
    ("src/overlays/actors/ovl_En_Mm3/z_en_mm3.c", "func_80A70084", "switch"): (
        1, "the postman's counting game's played-as bits: none for him (above)"),
    ("src/overlays/actors/ovl_En_Ruppecrow/z_en_ruppecrow.c", "EnRuppecrow_CheckPlayedMatchingSong", "switch"): (
        1, NOTHING_FOR_HIM + ": the Guay's song match (no song of his own calls it)"),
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
    """(name, start, end) of every top-level brace block (a function's body, or a table's) and the name before it"""
    blocks, depth, start = [], 0, 0
    for i, c in enumerate(code):
        if c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                m = re.search(r"(\w+)\s*\([^;{}]*\)\s*$", code[max(code.rfind(";", 0, start), code.rfind("}", 0, start)) + 1:start])
                blocks.append((m.group(1) if m else "", start, i + 1))
    return blocks


def own_cases(body):
    """A switch's body without the bodies of the switches inside it (their cases and defaults are theirs)"""
    while True:
        inner = SWITCH.search(body)
        if not inner:
            return body
        brace = body.find("{", matching(body, inner.end() - 1))
        body = body[:inner.start()] + body[matching(body, brace):]


def block_guarded(body, pos):
    """Whether a block holding body[pos] is entered only past a test of the Fierce Deity: the test before one of its
    opening braces"""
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
        if FIERCE_DEITY.search(body[start:brace]):
            return True
    return False


def findings(code):
    """(function, "switch" or "index", position) of every switch or subscript by Link's form with nothing for him"""
    found = []
    for name, start, end in functions(code):
        body = code[start:end]
        for m in SWITCH.finditer(body):
            paren = m.end() - 1
            close = matching(body, paren)
            expr = body[paren + 1:close - 1]
            if not FORM.search(expr) or ASKS.search(expr):
                continue
            brace = body.find("{", close)
            cases = own_cases(body[brace + 1:matching(body, brace) - 1])
            if FIERCE_DEITY.search(cases):
                continue
            default = re.search(r"\bdefault\s*:(.*)$", cases, re.S)
            if default and re.sub(r"[\s;]|\bbreak\b", "", default.group(1)):
                continue
            found.append((name, "switch", start + m.start()))
        for m in re.finditer(r"\[([^\[\]]*)\]", body):
            index = m.group(1)
            if not FORM.search(index) or not re.search(r"-\s*1\s*$", index.strip()) or ASKS.search(index):
                continue
            first = max(body.rfind(c, 0, m.start()) for c in ";{}") + 1
            if FIERCE_DEITY.search(body[first:body.find(";", m.start())]) or block_guarded(body, m.start()):
                continue
            found.append((name, "index", start + m.start()))
    return found


def main():
    decomp = Path(sys.argv[2])
    files = subprocess.run(["git", "-C", str(decomp), "ls-files", "src"], check=True, capture_output=True,
                           text=True).stdout.split()
    counts, where = {}, {}
    for path in sorted(f for f in files if f.endswith(".c")):
        code = strip_c((decomp / path).read_text())
        for name, kind, pos in findings(code):
            key = (path, name, kind)
            counts[key] = counts.get(key, 0) + 1
            where.setdefault(key, []).append(code.count("\n", 0, pos) + 1)

    errors = []
    for key in sorted(set(counts) | set(REVIEWED)):
        path, name, kind = key
        have, allowed = counts.get(key, 0), REVIEWED.get(key, (0, ""))[0]
        if have > allowed:
            lines = ", ".join(str(n) for n in where[key])
            what = ("a switch on Link's form with no case for the Fierce Deity and no default that does something"
                    if kind == "switch" else "a table read by Link's form less one, which the Fierce Deity (0) reads "
                    "before its start")
            errors.append(f"{path}:{lines} ({name}): {what}. Ask whom the game's people take him for, "
                          "ModAbility_SeenForm (src/mod_ability.h), give him a case of his own, or show why nothing "
                          "for him is fine and add it to REVIEWED (tools/check_forms.py)")
        elif have < allowed:
            errors.append(f"{path} ({name}): {allowed} reviewed but {have} left: lower its line in REVIEWED "
                          "(tools/check_forms.py), so the list stays exact")
    for e in errors:
        print(f"error: forms: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== {sum(1 for f in files if f.endswith('.c'))} game C files read, {sum(counts.values())} reviewed "
          "switches and reads by Link's form with nothing for the Fierce Deity")


if __name__ == "__main__":
    main()
