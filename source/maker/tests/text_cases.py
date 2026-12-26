#!/usr/bin/env python3
"""
The editor's text cases (maker/README.md, "Text and icons in the editor"): messages, and makerkit's own answer for
each (makerkit/text.py's measure: each line's width, its box's most, its widest line, its bytes, its first problem in
makerkit's words), written as JSON for the editor's layout (maker/web/editor/src/text/layout.js) to be checked
against in the browser (maker/web/editor/dev/test-text.js), so the editor never disagrees with the build.

The cases: every message of every sample, as the check writes them (a scene's title in its "title" box, the parts'
own messages too: an item's name, its box); made-up ones at the edges, in every box (a line exactly as wide as the
box takes and one letter more, a word too long for a line, a button, Link's name or a shift that goes past, every
mark with good and bad numbers, unknown marks, letters the font hasn't, four lines and five, new boxes, choices, the
bytes' limit, an unknown box); and random ones (seeded: the same cases each time).

    python3 maker/tests/text_cases.py [--runtime maker/out/runtime.json] [-o FILE] [--random N]

The cases hold the font's widths only as makerkit's answers (numbers): nothing of the ROM. Write them outside the
repository (the test writes them into its own work folder).
"""

import argparse
import json
import random
import sys
import types
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

from makerkit import project, text  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402


def width(rt, s):
    widths = rt.font_widths()
    return sum(text.SPACE_PX if c == " " else int(widths[ord(c) - 0x20] * text.SCALE) for c in s)


def exactly(rt, px):
    """Letters exactly px wide (two kinds of letter, as many of each as it takes), or None"""
    letters = [chr(c) for c in range(0x21, 0x7F) if chr(c) not in "{}" and width(rt, chr(c)) > 0]
    for a in letters:
        for b in letters:
            wa, wb = width(rt, a), width(rt, b)
            for n in range(px // wa + 1):
                if (px - n * wa) % wb == 0:
                    return a * n + b * ((px - n * wa) // wb)
    return None


def edges(rt):
    """The made-up cases: (a name, its text, its box)"""
    out = []
    narrow = min((chr(c) for c in range(0x21, 0x7F) if chr(c) not in "{}" and width(rt, chr(c)) > 0),
                 key=lambda c: width(rt, c))
    for box in text.BOXES:
        most = rt.box_line_max(text.BOX_TYPE[box])
        full = exactly(rt, most)
        out += [
            (f"{box}: a line exactly its most", full, box),
            (f"{box}: one letter more", full + narrow, box),
            (f"{box}: one letter more, then more lines", "Hi\n" + full + narrow + "\nthere", box),
            (f"{box}: a word too long", "A " + "W" * (most // width(rt, "W") + 2), box),
            (f"{box}: words past the line", " ".join(["Hello"] * 40), box),
            (f"{box}: a button past", exactly(rt, most - 11) + "{A}", box),
            (f"{box}: a button exactly", exactly(rt, most - 12) + "{B}", box),
            (f"{box}: Link's name exactly", exactly(rt, most - 64) + "{name}", box),
            (f"{box}: Link's name past", exactly(rt, most - 63) + "{name}", box),
            (f"{box}: a shift past", exactly(rt, most - 10) + "{shift:11}", box),
            (f"{box}: a shift exactly", exactly(rt, most - 10) + "{shift:10}", box),
            (f"{box}: colours between", "{red}" + exactly(rt, most - 20) + "{/}" + exactly(rt, 20), box),
            (f"{box}: past in a second box", "Short.{break}" + full + narrow, box),
            (f"{box}: four lines", "One\nTwo\nThree\nFour", box),
            (f"{box}: five lines", "One\nTwo\nThree\nFour\nFive", box),
        ]
    marks = list(text.CTRL) + list(text.CTRL_ARG2) + list(text.CTRL_ARG1)
    for k in text.CTRL:
        out.append((f"the mark {{{k}}}", f"Press {{{k}}} now.", "plain"))
        out.append((f"the mark {{{k}:}}", f"Press {{{k}:}} now.", "plain"))
        out.append((f"the mark {{{k}:1}}", f"Press {{{k}:1}} now.", "plain"))
    for k in list(text.CTRL_ARG2) + list(text.CTRL_ARG1):
        for arg in ("0", "1", "20", "255", "256", "65535", "65536", "", "x", "-1", "+1", " 5", "5 ", "\u0663", "\u00b2",
                    "007", "1.5", "99999999999999999999"):
            out.append((f"the mark {{{k}:{arg}}}", f"Wait{{{k}:{arg}}} here.", "plain"))
        out.append((f"the mark {{{k}}} bare", f"Wait{{{k}}} here.", "plain"))
    for t in ("{foo}", "{}", "{RED}", "{Red}", "{ red}", "{{red}}", "{red", "red}", "}{", "{a{b}c}", "{\n}",
              "{red\n}", "{:5}", "{constructor}", "{__proto__}", "{toString}", "{hasOwnProperty}", "{break:}",
              "{/}{white}{/quick}{quick}{persistent}", "{" + ":".join(marks) + "}"):
        out.append((f"marks: {t!r}", f"A {t} B", "plain"))
    for t in ("caf\u00e9", "tab\there", "line\r\nend", "~ tilde", "del\x7f", "emoji \U0001F600", "nbsp\u00a0x",
              "sep\u2028x", "zero\u200bwidth", "quote ' and \"", "back\\slash", "ctrl\x01", "high\x80"):
        out.append((f"letters: {t!r}", t, "plain"))
    out += [
        ("empty", "", "plain"),
        ("only a new line", "\n", "plain"),
        ("only a break", "{break}", "plain"),
        ("a new line after a break", "Hi{break}\nthere", "plain"),
        ("four, a box, four", "a\nb\nc\nd{break}e\nf\ng\nh", "plain"),
        ("four, a box, five", "a\nb\nc\nd{break}e\nf\ng\nh\ni", "plain"),
        ("a delayed box", "a\nb\nc\nd{break-delayed:30}e\nf", "plain"),
        ("a delayed box, past", "a\nb\nc\nd{break-delayed:30}e\nf\ng\nh\ni", "plain"),
        ("a delayed box's width", exactly(rt, 150) + "{break-delayed:5}" + exactly(rt, 150), "plain"),
        ("a fade, then more", "Bye!{fade:40}\nmore", "plain"),
        ("two choices", "{two-choice}Yes\nNo", "plain"),
        ("a question, two choices", "Well?\n{two-choice}Yes\nNo", "plain"),
        ("two choices on one line", "{two-choice}Yes", "plain"),
        ("three choices", "Pick one{three-choice}\nA\nB\nC", "plain"),
        ("three choices on two lines", "{three-choice}A\nB", "plain"),
        ("choices, then a box", "{two-choice}A\nB{break}C", "plain"),
        ("a box, then choices", "Q{break}{three-choice}A\nB\nC", "plain"),
        ("two choice marks", "{three-choice}{two-choice}A\nB", "plain"),
        ("an unknown box", "Hello", "wooden"),
        ("a box that isn't words", "Hello", None),
        ("the bytes' limit", "ab\nab\nab\nab{break}" * 105 + "abcdefgh", "plain"),
        ("a byte past", "ab\nab\nab\nab{break}" * 105 + "abcdefghi", "plain"),
        ("long and too many lines", "ab\nab\nab\nab\n" * 120, "plain"),
        ("a name and buttons", "{name}, press {A} then {C-up}, {C-down}, {C-left}, {C-right}, {stick}.", "tatl"),
        ("every colour", "".join(f"{{{c}}}{c} " for c in ("red", "green", "blue", "yellow", "lightblue", "pink",
                                                             "silver", "orange")) + "{/}", "plain"),
    ]
    return out


def randoms(rt, n, seed=64):
    """n random messages: words, spaces, new lines, new boxes, marks good and bad, now and then a letter the font
    hasn't, in a random box"""
    r = random.Random(seed)
    marks = (["{%s}" % k for k in text.CTRL] + ["{%s:%d}" % (k, r.randrange(0, 70000)) for k in text.CTRL_ARG2] +
             ["{shift:%d}" % r.randrange(0, 300), "{bogus}", "{delay:}", "{red:3}"])
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,!?'-:;()\"#$%&*+/<=>@[]^_`|~\\"
    out = []
    for i in range(n):
        parts = []
        for _ in range(r.randrange(1, 40)):
            x = r.random()
            if x < 0.50:
                parts.append("".join(r.choice(letters) for _ in range(r.randrange(1, 9))))
                parts.append(" ")
            elif x < 0.68:
                parts.append("\n")
            elif x < 0.76:
                parts.append("{break}")
            elif x < 0.985:
                parts.append(r.choice(marks))
            else:
                parts.append(r.choice(["\u00e9", "\t", "\x7f", "{", "}"]))
        out.append((f"random {i}", "".join(parts), r.choice(list(text.BOXES))))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--runtime", default=str(MAKER / "out" / "runtime.json"), help="the runtime's manifest")
    p.add_argument("-o", "--out", help="the cases' file (default: printed)")
    p.add_argument("--random", type=int, default=400, help="how many random messages")
    a = p.parse_args()
    rt = Runtime(a.runtime)
    S = types.SimpleNamespace(manifest=rt)
    cases = []
    for f in sorted((MAKER / "projects").glob("*.json")):
        ctx = project.check(json.loads(f.read_text()), rt)["context"]
        for name in ctx.text.names:
            m = ctx.text.messages[name]
            m = {"text": m} if isinstance(m, str) else m
            cases.append({"id": f"{f.stem}: {name}", "name": name, "text": m.get("text", ""),
                          "box": m.get("box", "plain"), "sample": f.stem})
    for cid, t, box in edges(rt) + randoms(rt, a.random):
        cases.append({"id": cid, "name": "message", "text": t, "box": box})
    for c in cases:
        c["answer"] = text.measure(S, {"text": c["text"]}, c["box"], c["name"])
    doc = json.dumps({"runtime": rt.m["id"], "cases": cases}, indent=0, ensure_ascii=True)
    if a.out:
        Path(a.out).write_text(doc + "\n")
        bad = sum(not c["answer"]["ok"] for c in cases)
        print(f"text_cases: {len(cases)} cases ({sum('sample' in c for c in cases)} from the samples, {bad} that "
              f"makerkit refuses) in {a.out}")
    else:
        print(doc)


if __name__ == "__main__":
    main()
