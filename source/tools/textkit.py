#!/usr/bin/env python3
"""
The text box's measure: how wide a line of a message is drawn, in the game's own pixels, and how wide a box's line may
be. Shared by tools/kit.py (new-text's and new-quest's wrapping), tools/check_mod.py (every line of the mod's text
inside its box) and the measure of the game's own text below, so nothing of it is worked out twice. Plain Python: the
widths are decomp source, no ROM.

How the game draws a line (Message_DrawTextNES, decomp/src/code/z_message_nes.c): each glyph advances the pen by
(s32)(sNESFontWidths[c - ' '] * textCharScale), the scale 0.75 in a text box (z_message.c, Message_OpenText), a space
by 6 (its own case), SHIFT(n) by n spaces; the pen starts at x 65 (textPosXTarget 0x41) in a box drawn at x 34, 256
wide (sTextboxXPositions), so the box's own edge is 225 from where a line starts. A three-choice message starts its
lines 22 further right (Message_Decode), and a choice's line is indented again (16 for two choices, 10 for three:
z_message_nes.c's NEWLINE case; 16 is taken for both).

How wide a box's line may be is the widest line the game itself has in that box type (BOX_LINE_MAX), measured from the
user's ROM by `textkit.py --measure` (numbers only): what the game ships, the box drawn as it is.

Usage: textkit.py --selftest <decomp>
       textkit.py --measure <extracted text/message_data.h> <decomp> [--check]
"""

import ast
import re
import sys
from pathlib import Path

SCALE = 0.75           # textCharScale in a text box (z_message.c, Message_OpenText)
SPACE_PX = 6           # a space's advance (Message_DrawTextNES, case ' ')
TEXT_X = 65            # textPosXTarget, 0x41: where a line starts
BOX_X = 34             # sTextboxXPositions: where the box is drawn
BOX_W = 256            # its width
BOX_EDGE = BOX_X + BOX_W - TEXT_X  # 225: the box's own edge, from where a line starts
THREE_CHOICE_SHIFT = 22  # a three-choice message's lines start this much further right (Message_Decode)
CHOICE_INDENT = 16     # a choice's line, indented again (two choices 16, three 10: 16 for both)
BOX_LINES = 4          # no box of the game's has more

# The widest line the game itself has in each box type ((HEADER's first value >> 8) & 0xF), measured from the ROM's
# text by `textkit.py --measure` (which fails with --check when a row differs from what it measures): 0 plain, 1 its
# other plain box, 2 Tatl's, 6 the clock's prompts (the Song of Time's, Double Time's), 8 the one the game uses for
# signs, C the dawn and night cards over a scene. A line wider than its row's is wider than anything the
# game draws in that box; the box's own edge is BOX_EDGE (225). A box type with no row is refused by check_mod.py.
BOX_LINE_MAX = {0x0: 201, 0x1: 196, 0x2: 194, 0x6: 223, 0x8: 196, 0xC: 137}

# Codes that draw nothing or only move the pen as text does (their arguments too)
SILENT = {"COLOR_DEFAULT", "COLOR_RED", "COLOR_GREEN", "COLOR_BLUE", "COLOR_YELLOW", "COLOR_LIGHTBLUE", "COLOR_PINK",
          "COLOR_SILVER", "COLOR_ORANGE", "TEXT_SPEED", "CONTINUE", "QUICKTEXT_ENABLE", "QUICKTEXT_DISABLE", "EVENT",
          "EVENT2", "PERSISTENT", "SFX", "DELAY", "BACKGROUND", "END", "TWO_CHOICE", "THREE_CHOICE"}
NEW_BOX = {"BOX_BREAK", "BOX_BREAK2", "BOX_BREAK_DELAYED", "FADE", "FADE_SKIPPABLE"}
NEW_LINE = {"NEWLINE", "CARRIAGE_RETURN"}
GLYPHS = {"BTN_A": 0xB0, "BTN_B": 0xB1, "BTN_C": 0xB2, "BTN_L": 0xB3, "BTN_R": 0xB4, "BTN_Z": 0xB5, "BTN_CUP": 0xB6,
          "BTN_CDOWN": 0xB7, "BTN_CLEFT": 0xB8, "BTN_CRIGHT": 0xB9, "Z_TARGET": 0xBA, "CONTROL_PAD": 0xBB}
CHOICES = {"TWO_CHOICE": 2, "THREE_CHOICE": 3}
# Anything else (NAME, TOKENS, RUPEES_*, TIME*, the scores and codes...) is drawn as wide as the game's state makes
# it: variable. A line of the mod's with one is refused until someone measures it


def widths(decomp):
    """sNESFontWidths' 160 floats, from decomp/src/code/z_message_nes.c"""
    text = (Path(decomp) / "src/code/z_message_nes.c").read_text()
    body = re.search(r"sNESFontWidths\[160\]\s*=\s*\{(.*?)\};", text, re.S).group(1)
    values = [float(v.rstrip("f")) for v in re.findall(r"[0-9.]+f?", body)]
    if len(values) != 160:
        raise ValueError(f"sNESFontWidths has {len(values)} widths, not 160")
    return values


def charmap(decomp):
    """The charmap's sequences ('[A]', '\\n'...) and each one's byte in the NES encoding, longest first"""
    table = ast.literal_eval((Path(decomp) / "assets/text/charmap.txt").read_text())
    return sorted(((k, v[0]) for k, v in table.items()), key=lambda kv: -len(kv[0]))


class Measure:
    def __init__(self, decomp):
        self.widths = widths(decomp)
        self.charmap = charmap(decomp)

    def advance(self, byte):
        if byte == 0x20:
            return SPACE_PX
        if 0x20 < byte < 0x20 + len(self.widths):
            return int(self.widths[byte - 0x20] * SCALE)
        return 0

    def text_px(self, text):
        """A line's text as typed (no newlines: the charmap's sequences, plain ASCII), its width in px"""
        return sum(self.advance(b) for b in self.bytes_of(text))

    def bytes_of(self, s):
        """A C string's contents (escapes still written as in the source) as the NES encoding's bytes"""
        out, i = [], 0
        while i < len(s):
            seq = next(((k, v) for k, v in self.charmap if k != "\n" and s.startswith(k, i)), None)
            if seq:
                out.append(seq[1])
                i += len(seq[0])
            elif s[i] == "\\" and i + 1 < len(s):
                if s[i + 1] == "x":
                    out.append(int(s[i + 2:i + 4], 16))
                    i += 4
                else:
                    out.append({"n": 0x11, "t": 0x09}.get(s[i + 1], ord(s[i + 1])))
                    i += 2
            else:
                out.append(ord(s[i]) if ord(s[i]) < 0x100 else 0)
                i += 1
        return out


class Line:
    def __init__(self):
        self.px, self.chars, self.choice, self.variable = 0, 0, False, []


class Message:
    """A message's box type, icon and boxes of lines, each line's px and characters, its choice code"""

    def __init__(self, textId, first, icon, line, next_id=0xFFFF):
        self.id, self.type, self.icon, self.line = textId, (first >> 8) & 0xF, icon, line
        self.next = next_id  # Its header's next message (0xFFFF: none), which the game goes on to by itself
        self.boxes = [[Line()]]
        self.codes = []
        self.choice = None

    def shape(self):
        """Numbers only: box type, icon, boxes, lines a box, the choice kind, the last code and the next message its
        header names (0xFFFF: none)"""
        return {"type": self.type, "icon": self.icon, "boxes": len(self.boxes),
                "lines": [len(b) for b in self.boxes], "choice": self.choice,
                "last": self.codes[-1] if self.codes else None, "next": self.next}


TOKEN = re.compile(r'"((?:\\.|[^\\"\n])*)"|\b([A-Z_][A-Z0-9_]*)\b(\s*\([^()]*\))?')


def strip_comments(text):
    """Comments blanked (their newlines kept), strings kept"""
    return re.sub(r'//[^\n]*|/\*.*?\*/|("(?:\\.|[^\\"\n])*")',
                  lambda m: m.group(1) or re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)


def parse(path, measure):
    """{id: Message} of a message_data.h-form file (the mod's, or the game's extracted one)"""
    code = strip_comments(Path(path).read_text(errors="replace"))
    starts = list(re.finditer(r"\b(?:PEOPLE_)?DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)", code))
    messages = {}
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(code)
        # (A preprocessor line ends one too: the mod's people's section's, mod_message_data.h)
        directive = re.search(r"^\s*#", code[m.end():end], re.M)
        body = code[m.end():m.end() + directive.start()] if directive else code[m.end():end]
        h = re.search(r"HEADER\(\s*(0x[0-9A-Fa-f]+|\d+)\s*,\s*(0x[0-9A-Fa-f]+|\d+)(?:\s*,\s*(0x[0-9A-Fa-f]+|\d+))?",
                      body)
        msg = Message(int(m.group(1), 16), int(h.group(1), 0) if h else 0, int(h.group(2), 0) if h else 0,
                      code.count("\n", 0, m.start()) + 1, int(h.group(3), 0) if h and h.group(3) else 0xFFFF)
        afterChoice = False
        for t in TOKEN.finditer(body[h.end():] if h else body):
            line = msg.boxes[-1][-1]
            if t.group(1) is not None:
                for b in measure.bytes_of(t.group(1)):
                    if b == 0x11:
                        msg.boxes[-1].append(Line())
                        msg.boxes[-1][-1].choice = afterChoice
                        line = msg.boxes[-1][-1]
                    else:
                        line.px += measure.advance(b)
                        line.chars += 1
                continue
            name, args = t.group(2), t.group(3)
            if name in ("MSG", "HEADER"):
                continue
            msg.codes.append(name)
            if name in NEW_BOX:
                msg.boxes.append([Line()])
                afterChoice = False
            elif name in NEW_LINE:
                msg.boxes[-1].append(Line())
                msg.boxes[-1][-1].choice = afterChoice
            elif name == "SHIFT":
                n = int(re.search(r"\(\s*(\w+)", args).group(1), 0) if args else 0
                line.px += SPACE_PX * n
            elif name in GLYPHS:
                line.px += measure.advance(GLYPHS[name])
                line.chars += 1
            elif name in CHOICES:
                msg.choice = name
                afterChoice = True
                line.choice = True
            elif name not in SILENT:
                line.variable.append(name)
        messages[msg.id] = msg
    return messages


def limit(box_type, choice=None, choice_line=False):
    """How wide a line may be: its box type's row, less a three-choice message's shift (choice "THREE_CHOICE") and a
    choice's indent (choice_line). None for a box type with no row"""
    width = BOX_LINE_MAX.get(box_type)
    if width is None:
        return None
    if choice == "THREE_CHOICE":
        width -= THREE_CHOICE_SHIFT
    if choice_line:
        width -= CHOICE_INDENT
    return width


def line_max(msg, line):
    """How wide a line of a parsed message may be (limit's, for its box type and choice)"""
    return limit(msg.type, msg.choice, line.choice)


def too_wide(where, px, width):
    """The words check_mod.py and tools/kit.py say about a line past its box"""
    return (f"{where} is {px} px, {px - width} wider than its box's {width} (the game's widest in that box: "
            "tools/textkit.py): break it earlier")


def wrap(words, max_px, measure):
    """Greedy by words: the lines of a paragraph, none wider than max_px (a word wider alone gets its own line)"""
    lines, cur = [], ""
    for word in words.split():
        trial = f"{cur} {word}" if cur else word
        if cur and measure.text_px(trial) > max_px:
            lines.append(cur)
            cur = word
        else:
            cur = trial
    return lines + [cur] if cur or not lines else lines


GAME_TEXT = "extracted/n64-us/text/message_data.h"  # the game's own text, once a build has extracted it
GET_ITEM_TABLE = "src/overlays/actors/ovl_player_actor/z_player.c"


def get_item_texts(decomp):
    """{GI_*: the text id Player shows when Link holds it up} from the game's get-item table (z_player.c's
    sGetItemTable, each line under the comment naming its GI_*: decomp source, no ROM)"""
    text = (Path(decomp) / GET_ITEM_TABLE).read_text()
    table = {gi: int(textId, 0) for gi, textId in re.findall(
        r"^\s*//\s*(GI_\w+)\s*\n\s*GET_ITEM\(\s*\w+\s*,\s*\w+\s*,\s*\w+\s*,\s*(0x[0-9A-Fa-f]+|\d+)\s*,", text, re.M)}
    if len(table) < 100:
        raise ValueError(f"{GET_ITEM_TABLE}: read only {len(table)} lines of sGetItemTable")
    return table


def game_shapes(decomp):
    """{id: shape} of the game's own messages (numbers only), or None when the ROM's text isn't extracted"""
    path = Path(decomp) / GAME_TEXT
    if not path.exists():
        return None
    return {i: m.shape() for i, m in parse(path, Measure(decomp)).items()}


def measure_game(path, decomp):
    """Per box type: lines, widest, p99 (numbers only)"""
    measure = Measure(decomp)
    per = {}
    for msg in parse(path, measure).values():
        for box in msg.boxes:
            for line in box:
                if line.chars or line.px:
                    per.setdefault(msg.type, []).append(line.px)
    return {t: (len(v), max(v), sorted(v)[int(len(v) * 0.99) - 1]) for t, v in sorted(per.items())}


def selftest(decomp):
    measure = Measure(decomp)
    for text, px in (("SCREAMIN'. And they scream YOUR name.", 234), ("Hello there, traveller.", 116)):
        got = measure.text_px(text)
        if got != px:
            sys.exit(f"error: textkit measures {text!r} as {got} px, not {px}: the font's widths or the rule changed")
    lines = wrap("Hello there, traveller. " * 4, 120, measure)
    if any(measure.text_px(line) > 120 for line in lines) or " ".join(lines) != ("Hello there, traveller. " * 4).strip():
        sys.exit("error: textkit.wrap broke a paragraph wrongly")
    print("== textkit: the font's widths measure as the game draws them")


def main():
    if sys.argv[1] == "--selftest":
        selftest(sys.argv[2])
    elif sys.argv[1] == "--measure":
        rows = measure_game(sys.argv[2], sys.argv[3])
        bad = []
        for t, (count, widest, p99) in rows.items():
            print(f"== box type 0x{t:X}: {count} lines, widest {widest} px, p99 {p99}"
                  + (f" (BOX_LINE_MAX {BOX_LINE_MAX[t]})" if t in BOX_LINE_MAX else ""))
            if t in BOX_LINE_MAX and BOX_LINE_MAX[t] != widest:
                bad.append(f"box type 0x{t:X}: BOX_LINE_MAX says {BOX_LINE_MAX[t]}, the game's widest line is {widest}")
        for t in BOX_LINE_MAX:
            if t not in rows:
                bad.append(f"box type 0x{t:X}: BOX_LINE_MAX has a row, the game has no line in it")
        if "--check" in sys.argv and bad:
            for b in bad:
                print(f"error: {b} (tools/textkit.py)", file=sys.stderr)
            sys.exit(1)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
