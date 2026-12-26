"""
A project's messages (its text bank, mod_maker.h's): each one in the game's own message format (the NES encoding:
include/message_data_fmt_nes.h), found by its id, MOD_MAKER_TEXT_FIRST plus its place in the bank.

A message in a project is its text with a few marks in braces, and its box:
  {"text": "Hello, {red}traveller{/}!\\nTake this.", "box": "plain", "next": "another"}
- a new line is \\n, a new box {break} (a box has four lines at most);
- colours: {red} {green} {blue} {yellow} {lightblue} {pink} {silver} {orange}, back to white with {/};
- buttons: {A} {B} {C} {L} {R} {Z} {C-up} {C-down} {C-left} {C-right} {stick}; Link's name {name};
- {two-choice} or {three-choice} before the choices' lines (the box's last two or three);
- {fade:N} closes the box itself after N frames, {delay:N} waits, {quick} and {/quick} print at once,
  {break-delayed:N} a new box after N frames;
- {sfx:N} plays a sound (its number), {shift:N} moves the pen N pixels (as many of the
  game's spaces as come nearest: 6 pixels each);
- box: "plain" (the game's usual), "tatl" (Tatl's), "sign" (a signpost's wooden box, at the bottom as the game's signs are), "top" or "bottom" (plain, at
  the top or the bottom of the screen), "title" (a scene's title card, which a scene's title gets by itself);
- next: another message's name, shown after this one (none: the talk ends).
A line wider than the game's own widest in its box is refused (the font's widths, from the runtime's manifest): its
letters, its buttons and Link's name (at his widest) and its shifts.

The app's call (APP_CALLS): measure(S, message), a message as this check reads it (each line's width, the box's most,
the first problem), what the editor's own layout (maker/web/editor/src/text/layout.js) is tested against.
"""

import re
import struct

from . import base
from .base import MakerError, guard, need, warn

# The header's box: (textBoxProperties: its type << 8 | its place << 4). "title" is a scene's title card's, as the
# game's own are (HEADER(0x0C00, ...)): a scene's title message gets it when it names no box. "sign" is the game's
# signposts' own (HEADER(0x0120, ...), all 65 of them: TEXTBOX_TYPE_WOODEN at the bottom; type 8 is the blue box of
# its notices, "It won't budge!")
BOXES = {"plain": 0x0000, "tatl": 0x0200, "sign": 0x0120, "top": 0x0010, "bottom": 0x0020, "title": 0x0C00}
BOX_TYPE = {name: (v >> 8) & 0xF for name, v in BOXES.items()}
NO_ITEM = 0xFE
NO_NEXT = 0xFFFF
NO_PRICE = 0xFFFF

CTRL = {
    "/": 0x00, "white": 0x00, "red": 0x01, "green": 0x02, "blue": 0x03, "yellow": 0x04, "lightblue": 0x05,
    "pink": 0x06, "silver": 0x07, "orange": 0x08,
    "break": 0x10, "name": 0x16, "quick": 0x17, "/quick": 0x18, "persistent": 0x1A,
    "A": 0xB0, "B": 0xB1, "C": 0xB2, "L": 0xB3, "R": 0xB4, "Z": 0xB5, "C-up": 0xB6, "C-down": 0xB7,
    "C-left": 0xB8, "C-right": 0xB9, "target": 0xBA, "stick": 0xBB,
    "two-choice": 0xC2, "three-choice": 0xC3,
}
CTRL_ARG2 = {"fade": 0x1C, "fade-skippable": 0x1D, "sfx": 0x1E, "delay": 0x1F, "break-delayed": 0x1B}
CTRL_ARG1 = {"shift": 0x14}
NEWLINE = 0x11
END = 0xBF
GLYPH_PX = {0xB0: 12, 0xB1: 12, 0xB2: 12, 0xB3: 12, 0xB4: 12, 0xB5: 12, 0xB6: 12, 0xB7: 12, 0xB8: 12, 0xB9: 12,
            0xBA: 12, 0xBB: 12}
NAME_PX = 8 * 8  # Link's name: up to 8 letters, measured at its widest
LINES_MAX = 4
SCALE = 0.75  # textCharScale in a text box
SPACE_PX = 6

APP_CALLS = ("measure",)


class TextBank:
    """The project's messages, by name: each one's id (MOD_MAKER_TEXT_FIRST + its place) and its bytes"""

    def __init__(self, runtime):
        self.runtime = runtime
        self.first = runtime.value("MOD_MAKER_TEXT_FIRST")
        self.max = runtime.value("MOD_MAKER_TEXT_MAX")
        self.names = []
        self.messages = {}
        self.paths = {}   # each message's place in the project (where its problems are): the path it was added at
        self.widest = {}  # each message's widest line in pixels, and its box's most (the meter's)

    def add(self, name, message):
        """A message under a name (a project's text, or one a part makes): its id"""
        need(name not in self.messages, f"two messages are called {name!r}", code="message-twice")
        need(len(self.names) < self.max, f"more than {self.max} messages", code="too-many-messages")
        if isinstance(message, str):
            message = {"text": message}
        need(isinstance(message, dict), f"message {name!r} is its text, or {{\"text\": ..., \"box\": ...}}",
             code="message-form")
        self.messages[name] = message
        self.names.append(name)
        rep = base.report()
        self.paths[name] = rep.keys() if rep else ["text", name]
        return self.first + len(self.names) - 1

    def id(self, name, where="a message", key=None):
        """A message's id by its name (a number is taken as a game message's own id)"""
        if isinstance(name, int):
            return name
        need(isinstance(name, str) and name in self.messages,
             f"{where}: there's no message called {name!r} in the project's text", key, "message-unknown")
        return self.first + self.names.index(name)

    def bank(self):
        """The bank's bytes: the offsets (from its start) of every message and of the end, then the messages (one that
        can't be written is its error, and an empty box in its place)"""
        blobs = []
        for n in self.names:
            blob = bytes([END])
            with guard(path=self.paths.get(n), topic="text"):
                blob = encode(self.messages[n], self, n)
            blobs.append(blob)
        index = 4 * (len(blobs) + 1)
        at = index
        offsets = []
        for b in blobs:
            offsets.append(at)
            at += len(b)
            at = (at + 3) // 4 * 4
        offsets.append(at)
        out = bytearray(struct.pack(f">{len(offsets)}I", *offsets))
        for b in blobs:
            out += b
            while len(out) % 4:
                out.append(0)
        return bytes(out), len(blobs)


TOKEN = re.compile(r"\{([^{}]*)\}")


def encode(message, bank, name, lines=None):
    """A message's bytes: its header (the box, no item, its next message, no prices), its text, its end. `lines`, a
    list, gets [its box, its width] of each line as it ends (each box's lines one after another, its boxes from 0)"""
    box = message.get("box", "plain")
    need(box in BOXES, f"message {name!r}: box {box!r} is none of {', '.join(BOXES)}", "box")
    nxt = bank.id(message["next"], f"message {name!r}'s next", "next") if message.get("next") else NO_NEXT
    out = bytearray(struct.pack(">HBHHHH", BOXES[box], NO_ITEM, nxt, NO_PRICE, NO_PRICE, 0xFFFF))
    text = message.get("text", "")
    need(isinstance(text, str), f"message {name!r}: its text isn't words", "text")
    widths = bank.runtime.font_widths()
    line_max = bank.runtime.box_line_max(BOX_TYPE[box])
    lines_in_box = 1
    px = 0.0
    choice_lines = 0
    pos = 0
    widest = 0
    box_no = 0

    def pen(n, m):
        """The pen moved n pixels along the line: a line past its box's most is refused"""
        nonlocal px, widest
        px += n
        widest = max(widest, px)
        if line_max and px > line_max:
            raise MakerError(f"message {name!r}: the line \"{_line_of(text, m, pos)}\" is wider than the game's "
                             f"widest in a {box} box ({line_max} pixels): break it with \\n", "text", "text-width")

    def new_box():
        nonlocal lines_in_box, px, box_no
        if lines is not None:
            lines.append([box_no, px])
        lines_in_box, px, box_no = 1, 0, box_no + 1

    for m in list(TOKEN.finditer(text)) + [None]:
        chunk = text[pos:m.start() if m else len(text)]
        for ch in chunk:
            if ch == "\n":
                out.append(NEWLINE)
                if lines is not None:
                    lines.append([box_no, px])
                px = 0
                lines_in_box += 1
                need(lines_in_box <= LINES_MAX, f"message {name!r}: more than {LINES_MAX} lines in a box (start a "
                                                "new one with {break})", "text", "text-lines")
                continue
            code = ord(ch)
            need(0x20 <= code < 0x7F, f"message {name!r}: {ch!r} isn't a letter the game's font has (keep to "
                                      "plain ASCII)", "text", "text-letter")
            out.append(code)
            pen(SPACE_PX if code == 0x20 else int(widths[code - 0x20] * SCALE), m)
        if m is None:
            if lines is not None:
                lines.append([box_no, px])
            break
        pos = m.end()
        tok = m.group(1)
        key, _, arg = tok.partition(":")
        if key in CTRL and not arg:
            out.append(CTRL[key])
            if key == "break":
                new_box()
            elif key in ("two-choice", "three-choice"):
                choice_lines = 2 if key == "two-choice" else 3
            elif CTRL[key] in GLYPH_PX:
                pen(GLYPH_PX[CTRL[key]], m)
            elif key == "name":
                pen(NAME_PX, m)
        elif key in CTRL_ARG2:
            need(_number(arg) and int(arg) <= 0xFFFF, f"message {name!r}: {{{tok}}} needs a number", "text",
                 "text-mark")
            out += bytes([CTRL_ARG2[key]]) + struct.pack(">H", int(arg))
            if key == "break-delayed":  # (the game's box break after a wait: a new box, as {break})
                new_box()
        elif key in CTRL_ARG1:
            need(_number(arg) and int(arg) <= 0xFF, f"message {name!r}: {{{tok}}} needs a number up to 255", "text",
                 "text-mark")
            out += bytes([CTRL_ARG1[key], round(int(arg) / SPACE_PX)])  # (the game's is a number of spaces)
            pen(int(arg), m)
        else:
            raise MakerError(f"message {name!r}: {{{tok}}} isn't a mark makerkit knows", "text", "text-mark")
    out.append(END)
    if choice_lines:
        need(lines_in_box >= choice_lines, f"message {name!r}: a {choice_lines}-choice box needs its choices on its "
                                           f"last {choice_lines} lines", "text", "text-choices")
    need(len(out) <= 1280, f"message {name!r} is {len(out)} bytes, past the game's 1280", "text", "text-long")
    if hasattr(bank, "widest"):
        bank.widest[name] = (widest, line_max)
    return bytes(out)


def _number(arg):
    """A mark's number: its digits 0 to 9"""
    return arg.isascii() and arg.isdigit()


class _Measured:
    """A bank of one message, for measure()"""

    def __init__(self, runtime):
        self.runtime = runtime
        self.widest = {}


def measure(S, message, box=None, name="message"):
    """A message (its text, or {"text", "box"}; `box` instead of its own) as the check reads it: {"ok", "code" and
    "error" (its first problem, None when it has none), "lines": [box, width] of each line it read (each box's lines
    one after another: up to the problem, when there's one), "widest": its widest line in pixels, "line_max": its
    box's most, "size": its bytes}. Its next message isn't read (the layout's not about it)"""
    message = {"text": message} if isinstance(message, str) else dict(message)
    message.pop("next", None)
    if box is not None:
        message["box"] = box
    bank, lines = _Measured(S.manifest), []
    try:
        size = len(encode(message, bank, name, lines))
    except MakerError as e:
        return {"ok": False, "code": e.code, "error": str(e), "lines": lines, "widest": None, "line_max": None,
                "size": None}
    widest, line_max = bank.widest[name]
    return {"ok": True, "code": None, "error": None, "lines": lines, "widest": widest, "line_max": line_max,
            "size": size}


def _line_of(text, m, pos):
    end = m.start() if m else len(text)
    start = text.rfind("\n", 0, end) + 1
    return TOKEN.sub("", text[start:end])
