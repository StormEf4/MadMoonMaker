#!/usr/bin/env python3
"""
The fill's build side: the pieces of other games the mod uses (src/mod_foreign.def), from their descriptions to the
files the game is built with, the ROM's fill table, and the checks with the user's own ROMs (docs/how-it-works.md,
"Pieces of other games: the fill"). Never shipped: players run tools/fillkit.py (the patcher), which reads what this
writes into the ROM.

A piece is a hole in the mod's ROM (zeros in the patch, of the size its def line commits), a program of derived numbers
(tools/fills/<name>.fill: where its sources are in the other game's ROM, their sizes and sha1s, and copy, zero, reloc
and put32 ops, never a byte of theirs), and a header of #defines (src/foreign/<name>.h: the places in it the code names,
offsets inside it). The build never needs the other games' ROMs: a build with them is byte for byte one without them;
with them, it checks the programs are still what the ROMs give, fills its own ROM as the patcher would, and checks that.

Without the ROMs (each writes the file given, or prints it; scripts/check.sh's check_generated lines run them all):
  foreign.py list-generated       each generated file and the option that writes it ("file option", for check.sh)
  foreign.py table [OUT]          src/static/mod_foreign_static.c: the fill table (tools/fillkit.py's format 2), every
                                  piece's sources, ops and sha1s, its hole's place 0 until the build fixes it up, and
                                  the marks
  foreign.py hole NAME [OUT]      the hole's file: an object's (src/objects/object_mod_<name>/object_mod_<name>.c) or a
                                  data piece's (src/foreign/<name>.c), only `u64 gMod...[size / 8] = { 0 };` (a scene
                                  piece's hole is the last thing in its scene's file or room's, which
                                  tools/gen_scenes.py writes: refused here)
  foreign.py hole-header NAME [OUT]
                                  an object's header (its .h beside it: the hole's declaration)
  foreign.py header NAME [OUT]    src/foreign/<name>.h from its program: the piece's size and roots as #defines
  foreign.py spec [OUT]           spec/mod_foreign.inc: each data piece's file, uncompressed
  foreign.py list                 the pieces, with their sizes, kinds and programs' sources

With the ROMs (--oot, --sm64; else MOD_OOT_ROM, MOD_SM64_ROM; else one in rom/ whose header names the game):
  foreign.py write [NAME...]      runs each piece's description (tools/fills/<name>.py) through its reader
                                  (tools/romio/) and writes its program (and its def line's size, when it changed),
                                  then its header; a scene's pieces (one description, its scene file's line's) all
                                  together. Prints names, counts, offsets and hashes only
  foreign.py verify               the same into memory, compared with the committed programs and headers (a build with
                                  the ROMs fails on a stale one: "re-run tools/foreign.py write"), and each packed
                                  piece's segment audit
  foreign.py fill ROM OUT [--record JSON]
                                  a copy of the built ROM filled (fillkit's fill: the pieces the ROMs given allow), each
                                  filled piece's segment audit, and what was filled and the result's sha1 recorded
  foreign.py audit ROM            the segment audit of a filled ROM: every display list of each filled piece walked
                                  (F3DEX2) from its roots, any reference to a segment outside its declared map refused

The build's (scripts/build.sh):
  foreign.py fixup ROM MAP        after linking and compressing: each hole's place (its file's VROM start and its
                                  offset in it, from the linker's map) written into the built ROM's table, its CRC and
                                  the ROM's header checksum recomputed (fillkit.write_holes)
  foreign.py zero-holes ROM       the hollow ROM's every hole is zeros and every mark 0 (what the patch is made from)
  foreign.py leakscan --filled ROM FILE... [--literals]
                                  no file to be published holds a run of a filled piece: a stride-1 scan of each file
                                  against every 32-byte window of each filled piece with at least 8 distinct byte
                                  values; --literals also the literals of the repo's tracked text files, read as byte
                                  streams: the integers (a C suffix allowed, a unary minus as two's complement) as u8,
                                  s16, u32 and u64, both byte orders, and the strings' bytes and escapes (\x12, \345).
                                  Reports a piece, an offset and a hash, never data
  foreign.py leakscan --selftest  the literal scan on a made-up piece planted each way C and Python write bytes (no
                                  ROM: scripts/check.sh)
  foreign.py patcher OUT_DIR [--bps BPS]
                                  the player's patcher: mm-mod-patcher.py (tools/fillkit.py as it is), mm-mod-patcher.html
                                  (its page, the .py's text built in), Patch-Windows.bat and HOW-TO-PATCH.txt, and the
                                  .bps beside them (the folder a player puts the ROMs in)
  foreign.py roms                 the other games' ROMs the build reads (found as --oot/--sm64 are), a line each
  foreign.py pick-mm FILE...      of the files in rom/, the one that's Majora's Mask (not a ROM of the mod's): its path
  foreign.py player-path BASE BPS PATCHER
                                  the player's path from scratch: PATCHER (the shipped mm-mod-patcher.py) run on BASE,
                                  the .bps and the ROMs found, its game compared with the build's (the record's)
  foreign.py check-rom ROM        the play test's: ROM is the build's filled ROM or its hollow one, by the record's sha1
                                  (another file is only noted)

The record (fill's --record; the build's is decomp/build/n64-us/mm-mod-fill.json, beside the filled ROM, never in out/):
the hollow ROM's path and sha1, the filled ROM's (none when nothing was filled: it isn't written then), what was filled
and what was left hollow.

Everything it prints is names, counts, offsets and hashes; nothing it writes holds a byte of another game's ROM.
"""

import argparse
import base64
import hashlib
import importlib.util
import json
import re
import struct
import subprocess
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
sys.path.insert(0, str(HERE))
import fillkit  # noqa: E402
import scenekit  # noqa: E402 - the mod's scenes' list (a scene piece's file is its scene's or a room's)
import seqkit  # noqa: E402 - the mod's soundfont's index (a sample's book is in it)
from romio import gbi  # noqa: E402
from romio import rom as romio_rom  # noqa: E402

DEF = "src/mod_foreign.def"
FILLS = "tools/fills"
FOREIGN_DIR = "src/foreign"
TABLE_C = "src/static/mod_foreign_static.c"
TABLE_SEGMENT = "mod_foreign_static"
SPEC = "spec/mod_foreign.inc"
PATCHER_TEMPLATES = "tools/templates/patcher"
PAGE_MARK = "@@MMWTF_PATCHER_PY_BASE64@@"
LINE = re.compile(r"^DEFINE_FOREIGN\(\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(0x[0-9A-Fa-f]+|\d+)\s*\)\s*$")
KINDS = {"MOD_FOREIGN_OBJECT": "object", "MOD_FOREIGN_SCENE": "scene", "MOD_FOREIGN_DATA": "data",
         "MOD_FOREIGN_SAMPLE": "sample", "MOD_FOREIGN_BOOK": "book"}
# A sound's pieces: a sample's frames in the mod's sample bank and its book in the mod's soundfont, their holes the
# placeholders tools/gen_soundfont.py writes for an instrument's foreign sample (sbc's and sfc's symbols for them)
SOUND_KINDS = ("sample", "book")
SOUND_SEGMENTS = {"sample": "Audiotable", "book": "Audiobank"}
GAME_ENV = {"oot": "MOD_OOT_ROM", "sm64": "MOD_SM64_ROM"}
# The leak scan's window, and how many distinct byte values a window of a piece needs to count (a run of zeros or of
# one colour is in every file)
LEAK_WINDOW, LEAK_DISTINCT = 32, 8
# The text files the literals' scan reads (tracked by git)
LITERAL_SUFFIXES = (".c", ".h", ".def", ".inc", ".py", ".fill", ".md", ".txt", ".json", ".yml", ".sh", ".seq", ".s")
# The build's record of its fill (scripts/build.sh writes it, the play test reads it): beside the filled ROM, never in out/
RECORD = MOD / "decomp/build/n64-us/mm-mod-fill.json"


class ForeignError(Exception):
    pass


def pascal(name):
    return "".join(w[:1].upper() + w[1:] for w in name.split("_") if w)


# ---------------------------------------------------------------------------------------------------------------------
# The def's lines

class Line:
    """A line of src/mod_foreign.def: name, id (MOD_FOREIGN_<NAME>), index (its place: the piece's id in the table),
    kind (object, scene, data, sample, book), target (OBJECT_MOD_<NAME>, SCENE_MOD_<X> or 0), size, and the comment
    above it. A scene's pieces are lines of one target, its scene file's first (`group`, the name its description is
    under), then each room's (`<group>_room_N`, `room` its place among the scene's rooms); `scene` is the name of the
    scene of the mod's own the target is (src/mod_scenes.def), None until it has a line there. A sound's pieces are a
    sample's line, <group>_<sample>, then its book's, <group>_<sample>_book, the group their description's"""

    def __init__(self, index, name, enum, kind, target, size, about, lineno, group=None, room=None, scene=None):
        self.index, self.name, self.enum, self.kind, self.target = index, name, enum, kind, target
        self.size, self.about, self.lineno = size, about, lineno
        self.group = group or name
        self.room, self.scene = room, scene

    @property
    def segment(self):
        """The ROM layout's segment that holds the hole (a scene piece's: its scene's file or its room's)"""
        if self.kind == "scene":
            if self.scene is None:
                return None
            return self.scene if self.room is None else "%s_room_%02d" % (self.scene, self.room)
        if self.kind in SOUND_KINDS:
            return SOUND_SEGMENTS[self.kind]
        return {"object": "object_mod_%s" % self.name, "data": "foreign_%s" % self.name}.get(self.kind)

    @property
    def symbol(self):
        """The hole's symbol (an object's globals are named after it: gMod<Name>; a scene piece's gMod<Name>, last in
        its scene's file or room's)"""
        if self.kind == "sample":
            return sample_symbol(self.name)
        if self.kind == "book":
            return book_symbol(self.name[:-len("_book")])
        return {"object": "gMod%s" % pascal(self.name), "data": "gModForeign%s" % pascal(self.name),
                "scene": "gMod%s" % pascal(self.name)}.get(self.kind)

    @property
    def hole_file(self):
        if self.kind == "object":
            return "src/objects/%s/%s.c" % (self.segment, self.segment)
        if self.kind == "data":
            return "%s/%s.c" % (FOREIGN_DIR, self.name)
        if self.kind == "scene" and self.segment:
            return "src/scenes/%s/%s.c" % (self.scene, self.segment)
        return None

    @property
    def model_file(self):
        """An object's file of the mod's own data beside its hole (its description's MODEL: a modelkit generator's),
        linked after the hole in the same segment, so the hole stays at the object's offset 0"""
        if self.kind == "object":
            return "src/objects/%s/%s_model.c" % (self.segment, self.segment)
        return None

    @property
    def program_file(self):
        return "%s/%s.fill" % (FILLS, self.name)

    @property
    def description_file(self):
        """Its description: a scene's pieces share their scene file's line's"""
        return "%s/%s.py" % (FILLS, self.group)

    @property
    def header_file(self):
        return "%s/%s.h" % (FOREIGN_DIR, self.name)

    @property
    def prefix(self):
        """The header's defines' prefix"""
        return "FOREIGN_%s" % self.name.upper()


def sample_symbol(sample):
    """A foreign sample's frames in the mod's sample bank: sbc's symbol (its sample's name, the piece's in upper case)"""
    return "SampleBank_Mod_%s_Abs" % sample.upper()


def book_font(sample):
    """The font of the mod's that holds a foreign sample's book (its instrument's: seqkit.MOD_FONTS' key)"""
    return seqkit.sample_font(sample) or "mod"


def book_symbol(sample):
    """A foreign sample's book's predictors in its instrument's soundfont: sfc's symbol (a zero book is never shared)"""
    return "SF%d_%s_BOOK_DATA" % (seqkit.MOD_FONTS[book_font(sample)][0], sample.upper())


def mod_scene_names(mod=MOD):
    """{SCENE_MOD_X: name} of src/mod_scenes.def's lines (scenekit's reading)"""
    try:
        return {ln["scene"]: ln["name"] for ln in scenekit.mod_scene_lines(Path(mod) / "src/mod_scenes.def")}
    except ValueError:
        return {}


def read_lines(mod=MOD):
    """(lines, errors) of src/mod_foreign.def"""
    out, errors, about = [], [], []
    scenes = mod_scene_names(mod)
    path = Path(mod) / DEF
    for n, raw in enumerate(path.read_text().splitlines(), 1):
        if raw.startswith("// ") and not raw.startswith("// ("):
            about.append(raw[3:].strip())
            continue
        if not raw.startswith("DEFINE_FOREIGN("):
            if not raw.strip():
                about = []
            continue
        m = LINE.match(raw)
        if not m:
            errors.append("%s:%d: not DEFINE_FOREIGN(name, MOD_FOREIGN_<NAME>, kind, target, size)" % (DEF, n))
            continue
        name, enum, kind, target, size = m.groups()
        where = "%s:%d (%s)" % (DEF, n, name)
        if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or enum != "MOD_FOREIGN_%s" % name.upper():
            errors.append("%s: its names are name and MOD_FOREIGN_<NAME>" % where)
        if kind not in KINDS:
            errors.append("%s: its kind is one of %s" % (where, ", ".join(KINDS)))
            continue
        k = KINDS[kind]
        group = room = None
        if k == "scene":
            # A scene's pieces: its scene file's line first, then a line for each room, all of one target
            if not re.fullmatch(r"SCENE_MOD_[A-Z0-9_]+", target):
                errors.append("%s: a scene piece's target is the SCENE_MOD_X of the scene of the mod's own it's in "
                              "(src/mod_scenes.def)" % where)
            first = [l for l in out if l.kind == "scene" and l.target == target]
            if first:
                group, room = first[0].name, len(first) - 1
                if not re.fullmatch(r"%s_room_\d+" % re.escape(group), name):
                    errors.append("%s: a scene's pieces after its scene file's (%s) are its rooms', named %s_room_N"
                                  % (where, group, group))
            elif re.search(r"_room_\d+$", name):
                errors.append("%s: a scene's first piece is its scene file's (no _room_N), then its rooms'" % where)
        elif k in SOUND_KINDS:
            # A sound's pieces: its sample's line, then its book's right after it, one group (their description's)
            prev = out[-1] if out else None
            if k == "sample":
                if not re.fullmatch(r"[a-z][a-z0-9_]*_[a-z0-9]+", name) or name.endswith("_book"):
                    errors.append("%s: a sample's piece is named <group>_<sample> (its description's group)" % where)
                group = name.rsplit("_", 1)[0]
            elif prev is None or prev.kind != "sample" or name != prev.name + "_book":
                errors.append("%s: a book's line comes right after its sample's, named <sample>_book" % where)
            else:
                group = prev.group
            if target != "0" and not any(l.kind == "object" and l.target == target for l in out):
                errors.append("%s: a sound's piece's target is 0, or the OBJECT_MOD_X of an object piece above it "
                              "that it's part of (a voice's body)" % where)
        elif k == "data" and target != "0":
            # A data piece that's part of an object piece (Mario's animations, his body's): its target that object's,
            # so ModForeign_Usable of either asks of both
            if not any(l.kind == "object" and l.target == target for l in out):
                errors.append("%s: a data piece's target is 0, or the OBJECT_MOD_X of an object piece above it that "
                              "it's part of" % where)
        else:
            want = {"object": "OBJECT_MOD_%s" % name.upper(), "data": "0"}[k]
            if target != want:
                errors.append("%s: a %s piece's target is %s" % (where, k, want))
        size = int(size, 0)
        if size <= 0 or size % 16:
            errors.append("%s: its size 0x%X isn't a positive multiple of 16" % (where, size))
        if any(l.name == name for l in out):
            errors.append("%s: a line of that name already" % where)
        out.append(Line(len(out), name, enum, k, target, size, " ".join(about), n, group, room,
                        scenes.get(target) if k == "scene" else None))
        about = []
    if len(out) > fillkit.MAX_PIECES:
        errors.append("%s: more than %d pieces" % (DEF, fillkit.MAX_PIECES))
    return out, errors


def lines(mod=MOD):
    out, errors = read_lines(mod)
    if errors:
        raise ForeignError("\n".join(errors))
    return out


def line(name, mod=MOD):
    for ln in lines(mod):
        if ln.name == name:
            return ln
    raise ForeignError("no piece %s in %s" % (name, DEF))


def program(ln, mod=MOD):
    """(fillkit.Piece, [fillkit.Source]) of a line's committed program, its id and size the line's"""
    path = Path(mod) / ln.program_file
    if not path.exists():
        raise ForeignError("%s has no program (%s): run tools/foreign.py write %s with your ROM" %
                           (ln.name, ln.program_file, ln.name))
    try:
        piece, sources = fillkit.parse_program(path.read_text(), ln.program_file)
    except fillkit.FillError as e:
        raise ForeignError(str(e))
    if piece.name != ln.name:
        raise ForeignError("%s: its program is of the piece %s" % (ln.program_file, piece.name))
    piece.id = ln.index
    return piece, sources


def table(mod=MOD):
    """The fill table (fillkit.Table) of every line's program: the sources of all of them, one record each (a source
    two programs share must be the same file, its ranges the union of theirs)"""
    sources, pieces = {}, []
    for ln in lines(mod):
        piece, srcs = program(ln, mod)
        if piece.size != ln.size:
            raise ForeignError("%s: its program's piece is 0x%X bytes, its line says 0x%X: run tools/foreign.py "
                               "write %s" % (ln.name, piece.size, ln.size, ln.name))
        for s in srcs:
            have = sources.get(s.name)
            if have is None:
                sources[s.name] = fillkit.Source(s.name, s.game, s.locator, s.a, s.b, s.codec, s.size, s.sha1,
                                                 s.ranges)
                continue
            if have.key()[:-1] != s.key()[:-1]:
                raise ForeignError("%s: its source %s isn't the one another piece names so" % (ln.name, s.name))
            have.ranges = sorted(set(have.ranges) | set(s.ranges))
        pieces.append(piece)
    return fillkit.Table(sorted(sources.values(), key=lambda s: s.name), pieces)


# ---------------------------------------------------------------------------------------------------------------------
# The generated files (no ROM)

def _block(*paragraphs):
    """A C comment block of paragraphs, wrapped to the repo's 120 columns"""
    out = ["/*"]
    for i, para in enumerate(paragraphs):
        if i:
            out.append(" *")
        out += [" * " + l for l in textwrap.wrap(para, 116)]
    return out + [" */"]


def _generated(what, option):
    return "// Generated by tools/foreign.py %s; run it again instead of editing this file." % option


def table_c(mod=MOD):
    t = table(mod)
    data = fillkit.encode_table(t)
    count = len(t.pieces)
    body, marks_at = data[:len(data) - 4 * count], len(data) - 4 * count
    out = [_generated("the fill table", "table"),
           "/*",
           " * File: mod_foreign_static.c",
           " * Description: Mod - the fill table (tools/fillkit.py's format 1): how the patcher rebuilds each piece of",
           " * Ocarina of Time and Super Mario 64 the mod uses (src/mod_foreign.def) from the player's own ROMs, a ROM",
           " * file of its own (mod_foreign_static, spec/mod_static.inc: uncompressed, where the patcher finds it).",
           " *",
           " * Numbers only: each source's place in its game's ROM, its size and sha1 and its ranges' sha1s, each",
           " * piece's size, sha1 and ops (copy, zero, reloc, put32), from the committed programs in tools/fills/.",
           " * Each piece's hole is 0 here: the build writes its place into the built ROM after linking",
           " * (tools/foreign.py fixup). The marks follow the table, a word each, 0 until the patcher fills the piece",
           " * and writes 0x57544600 + its id; the fill's registry reads them at the first scene (z_mod_foreign.c).",
           " */",
           "",
           '#include "ultra64.h"',
           "",
           "// The table to its marks (0x%X bytes, %d piece%s, %d source%s)" % (
               marks_at, count, "" if count == 1 else "s", len(t.sources), "" if len(t.sources) == 1 else "s"),
           "u8 gModForeignTable[0x%X] = {" % marks_at]
    for i in range(0, len(body), 16):
        out.append("    " + " ".join("0x%02X," % b for b in body[i:i + 16]))
    out += ["};", "",
            "// The marks, right after it (tools/foreign.py fixup checks they are): one for each piece",
            "u32 gModForeignMarks[%d] = { 0 };" % max(count, 1), ""]
    return "\n".join(out)


def hole_c(ln):
    if ln.kind == "scene":
        raise ForeignError("%s: a scene piece's hole is the last thing in its scene's file or room's (%s), which "
                           "tools/gen_scenes.py writes from its ForeignScene" % (ln.name, ln.hole_file or "its scene "
                                                                                 "has no line in src/mod_scenes.def"))
    if ln.kind not in ("object", "data"):
        raise ForeignError("%s: a %s piece's hole isn't written yet" % (ln.name, ln.kind))
    what = ("the object %s (OBJECT_MOD_%s, src/mod_objects.def), linked at segment 6 and uncompressed" %
            (ln.segment, ln.name.upper()) if ln.kind == "object" else
            "the data file %s (spec/mod_foreign.inc), uncompressed" % ln.segment)
    out = [_generated("the hole of " + ln.name, "hole %s" % ln.name)]
    out += _block("The hole for the piece %s (src/mod_foreign.def): %s. 0x%X zero bytes, %s." % (
        ln.name, ln.about or "a piece of another game", ln.size, what),
        "Zeros in the patch: the patcher (tools/fillkit.py) fills it from the player's own ROM by its program (%s) "
        "and marks it in the fill table. Initialised, so it's in the ROM at its full size. What's in it is named by "
        "%s, each use asking ModForeign_Has(%s) (mod_foreign.h)." % (ln.program_file, ln.header_file, ln.enum))
    out += ["",
           '#include "ultra64.h"',
           "",
           "u64 %s[0x%X / 8] = { 0 };" % (ln.symbol, ln.size), ""]
    return "\n".join(out)


def hole_h(ln):
    if ln.kind != "object":
        raise ForeignError("%s: only an object's hole has a header beside it" % ln.name)
    guard = "%s_H" % ln.segment.upper()
    return "\n".join([_generated("the hole's header of " + ln.name, "hole-header %s" % ln.name),
                      "// The file of the object %s: the hole for the piece %s (src/mod_foreign.def)." % (
                          ln.segment, ln.name),
                      "// What's in it is named by %s, never here." % ln.header_file,
                      "#ifndef %s" % guard, "#define %s" % guard, "", '#include "ultra64.h"', "",
                      "extern u64 %s[];" % ln.symbol, "", "#endif", ""])


def header_h(ln, mod=MOD):
    piece, sources = program(ln, mod)
    games = sorted({s.game for s in sources})
    guard = "FOREIGN_%s_H" % ln.name.upper()
    out = [_generated("the header of " + ln.name, "header %s" % ln.name),
           "/*",
           " * The piece %s of %s (src/mod_foreign.def): the places in it the code names, as offsets" % (
               ln.name, " and ".join(fillkit.GAME_NAMES[g] for g in games)),
           " * inside it, and its size, from its program (%s)." % ln.program_file,
           " *",
           " * It's filled only when the player gave the patcher that ROM: every use of these sits in a function that",
           " * asks ModForeign_Has(%s) before it (tools/check_foreign.py)." % ln.enum,
           " */",
           "#ifndef %s" % guard, "#define %s" % guard, "",
           "#define %s_SIZE 0x%X" % (ln.prefix, piece.size)]
    for root in piece.roots:
        name, off, kind = root[:3]
        out.append("#define %s_%s 0x%X // %s" % (ln.prefix, name, off, kind))
        if len(root) > 3:
            out.append("#define %s_%s_SIZE 0x%X // its size in bytes" % (ln.prefix, name, root[3]))
    out += ["", "#endif", ""]
    return "\n".join(out)


def spec_inc(mod=MOD):
    out = ["// Generated by tools/foreign.py spec from src/mod_foreign.def; run it again instead of editing this file.",
           "// The data pieces of other games (src/mod_foreign.def's MOD_FOREIGN_DATA lines) in the ROM layout: each a",
           "// file of its own, its hole, uncompressed (the patcher writes it in place: tools/fillkit.py). Included at",
           "// the end of spec/mod_objects.inc, so no vanilla file moves; an object's hole is its object's file there."]
    data = [ln for ln in lines(mod) if ln.kind == "data"]
    if not data:
        out += ["", "// (No data pieces yet.)"]
    for ln in data:
        out += ["", "beginseg", '    name "%s"' % ln.segment,
                '    include "$(BUILD_DIR)/%s/%s.o"' % (FOREIGN_DIR, ln.name), "endseg"]
    return "\n".join(out) + "\n"


def generated_files(mod=MOD):
    """[(file, option)] of every file this writes, for check.sh's check_generated lines (a scene piece's hole is
    tools/gen_scenes.py's)"""
    out = [(TABLE_C, "table"), (SPEC, "spec")]
    for ln in lines(mod):
        if ln.kind in ("object", "data"):
            out.append((ln.hole_file, "hole %s" % ln.name))
        if ln.kind == "object":
            out.append((ln.hole_file[:-2] + ".h", "hole-header %s" % ln.name))
        if (Path(mod) / ln.program_file).exists():
            out.append((ln.header_file, "header %s" % ln.name))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# The readers: a piece's description, run on the user's ROM

def load_description(name, mod=MOD):
    """tools/fills/<name>.py: a module with GAME ("oot" or "sm64") and PIECE (a reader's description of it: an
    ObjectPiece, or a ScenePiece whose `names` are a scene's pieces, its own name the first)"""
    path = Path(mod) / FILLS / ("%s.py" % name)
    if not path.exists():
        raise ForeignError("%s has no description (%s/%s.py)" % (name, FILLS, name))
    spec = importlib.util.spec_from_file_location("mod_fill_%s" % name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if getattr(module, "GAME", None) not in GAME_ENV or not hasattr(module, "PIECE"):
        raise ForeignError("%s: a description sets GAME (oot or sm64) and PIECE" % path)
    if getattr(module.PIECE, "name", name) != name:
        raise ForeignError("%s: its PIECE is named %s" % (path, module.PIECE.name))
    return module


DESCRIPTION_NAME = re.compile(r'^(MODEL|SAME_ROOTS_AS)\s*=\s*"([\w./]+)"\s*$', re.M)


def description_names(name, mod=MOD):
    """A description's MODEL (an object's own data beside its hole: the modelkit generator that writes it,
    tools/gen_<x>_model.py) and SAME_ROOTS_AS (another piece whose roots and size its own must equal: a reshaped
    twin drawn by the same code), read from its text with no ROM and no import: {name: value}"""
    path = Path(mod) / FILLS / ("%s.py" % name)
    return dict(DESCRIPTION_NAME.findall(path.read_text())) if path.exists() else {}


def descriptions(mod=MOD):
    """{name: module} of every description in tools/fills/"""
    return {p.stem: load_description(p.stem, mod) for p in sorted((Path(mod) / FILLS).glob("*.py"))}


def rom_paths(args):
    """{game: path} of the ROMs given or found (romio.rom.rom_path)"""
    out = {}
    for game in GAME_ENV:
        p = romio_rom.rom_path(game, getattr(args, game, None))
        if p is not None and Path(p).is_file():
            out[game] = Path(p)
    return out


class Reader:
    """The other games' ROMs, each opened once by its reader"""

    def __init__(self, paths):
        self.paths = paths
        self._open = {}

    def has(self, game):
        return game in self.paths

    def get(self, game):
        if game not in self._open:
            if game not in self.paths:
                raise ForeignError("no %s ROM: give --%s, or set %s" % (fillkit.GAME_NAMES[game], game, GAME_ENV[game]))
            if game == "oot":
                from romio import oot  # noqa: PLC0415
                self._open[game] = oot.Oot(self.paths[game])
            elif game == "sm64":
                from romio import sm64  # noqa: PLC0415
                self._open[game] = sm64.Sm64(self.paths[game])
            else:
                raise ForeignError("no reader for %s yet" % fillkit.GAME_NAMES[game])
        return self._open[game]


def pack_line(ln, reader, mod=MOD):
    """A line's piece packed by its description's reader: (description, packer, packed piece, {segment: another
    packed piece its lists read}: a room's scene file piece)"""
    d = load_description(ln.group, mod)
    game = reader.get(d.GAME)
    if hasattr(d.PIECE, "pack_all"):
        packer, packed, others = d.PIECE.piece(game, ln.name)
    else:
        packer = d.PIECE.packer(game)
        packed, others = packer.pack(), {}
    return d, packer, packed, others


def convert(name, reader, mod=MOD):
    """A piece made from its description and its game's ROM: (fillkit.Piece, [fillkit.Source], the reader's packed
    piece (its image, in memory only, and its lists' roots), {segment: another piece's packed image its lists read})"""
    _d, packer, packed, others = pack_line(line(name, mod), reader, mod)
    game = reader.get(_d.GAME)
    prog = packed.program
    bad = prog.check()
    if bad:
        raise ForeignError("%s: %s" % (name, "; ".join(bad)))
    sources = []
    for f in prog.files:
        ranges = [(r.start, r.length, r.sha1) for r in prog.ranges if r.file == f.name]
        if f.locator[0] == "dma":
            e = game.rom.entries[f.locator[1]]
            sources.append(fillkit.Source(f.name, f.game, "file", e.vrom_start, 0, game.rom.codec(f.locator[1]),
                                          f.size, f.sha1, ranges))
        else:
            kind, start, end = f.locator
            sources.append(fillkit.Source(f.name, f.game, "range", start, end, kind, f.size, f.sha1, ranges))
    ops = []
    for o in prog.ops:
        if o[0] == "put32":
            ops.append(("put32", o[1]) + tuple(o[2]))
        elif o[0] == "xform":
            ops.append(tuple(o[:7]) + tuple(o[7]))
        else:
            ops.append(tuple(o))
    segments = 0
    for s in prog.segments:
        segments |= 1 << s
    piece = fillkit.Piece(name, prog.size, prog.sha1, ops, segments=segments,
                          roots=[(r.name, r.offset, r.kind) + ((r.size,) if r.size is not None else ())
                                 for r in prog.roots])
    smap = {s.name: s for s in sources}
    fillkit.check_piece(piece, smap)
    have = {src.name: src.data for src in packer.sources.values()}
    missing = [f.name for f in prog.files if f.name not in have]
    if missing:
        raise ForeignError("%s: the reader's packer doesn't hold its sources %s" % (name, missing))
    files = {f.name: bytes(have[f.name]) for f in prog.files}
    built = fillkit.build_piece(piece, smap, files)
    if hashlib.sha1(built).hexdigest() != prog.sha1 or built != bytes(packed.image):
        raise ForeignError("%s: the patcher's run of its program doesn't give the reader's piece" % name)
    return piece, sources, packed, {s: p.image for s, p in others.items()}


def program_text(name, piece, sources, game_label):
    header = ["Generated by tools/foreign.py write from %s/%s.py and your %s ROM; run it again instead of editing "
              "this file." % (FILLS, name, game_label),
              "Derived numbers only: where each source is in that ROM, its size and sha1 and the sha1 of each range "
              "the ops read; the piece's size, sha1 and segment map; its ops (copy, zero, reloc, put32, base) and roots. "
              "Never a byte of the ROM."]
    return fillkit.format_program(piece, sources, header)


def segment_audit(name, image, packed, segments, others=None):
    """Every display list of a piece's image (as built: unbased) walked from its reader's roots, through its own
    segment, the other pieces' its lists read (others, {segment: their images}: a room's scene file piece) and the
    draw-time ones of its map: a reference outside them refused (gbi.GbiError, as a ForeignError)"""
    own = packed.seg
    others = dict(others or {})
    draw = sorted(s for s in range(16) if segments >> s & 1 and s != own and s not in others)
    if not segments >> own & 1:
        raise ForeignError("%s: its segment map doesn't hold its own segment %d" % (name, own))
    stray = sorted(s for s in others if not segments >> s & 1)
    if stray:
        raise ForeignError("%s: it reads another piece through segments %s, outside its map" % (name, stray))
    segs = {own: bytes(image)}
    segs.update({s: bytes(d) for s, d in others.items()})
    walk = gbi.Walk(segs, draw=draw, strict=True)
    try:
        for _root, addr in packed.dl_roots:
            walk.run(addr)
    except gbi.GbiError as e:
        raise ForeignError("%s: the segment audit refuses it: %s" % (name, e))
    stray = sorted(s for s in walk.refs if s != own and s not in draw and s not in others)
    if stray:
        raise ForeignError("%s: its lists refer to segments %s, outside its map" % (name, stray))
    return walk


def _game_label(reader, game):
    ident = reader.get(game).rom.identity
    return ident["name"]


# ---------------------------------------------------------------------------------------------------------------------
# Commands

def cmd_write(args):
    reader = Reader(rom_paths(args))
    every = lines()
    # A line's name, or a description's (a voice's pieces have no line of its name)
    named = {n if any(ln.group == n for ln in every) else line(n).group for n in args.names}
    todo = [ln for ln in every if not args.names or ln.group in named]
    def_path = MOD / DEF
    for ln in todo:
        d = load_description(ln.group)
        if not reader.has(d.GAME):
            raise ForeignError("%s needs your %s ROM (--%s, or %s)" % (ln.name, fillkit.GAME_NAMES[d.GAME], d.GAME,
                                                                       GAME_ENV[d.GAME]))
        piece, sources, packed, others = convert(ln.name, reader)
        segment_audit(ln.name, packed.image, packed, piece.segments, others)
        text = program_text(ln.name, piece, sources, _game_label(reader, d.GAME))
        (MOD / ln.program_file).write_text(text)
        if piece.size != ln.size:
            src = def_path.read_text().splitlines(keepends=True)
            old = src[ln.lineno - 1]
            src[ln.lineno - 1] = re.sub(r",\s*(0x[0-9A-Fa-f]+|\d+)\s*\)", ", 0x%X)" % piece.size, old)
            def_path.write_text("".join(src))
            print("%s: its size 0x%X (was 0x%X) written into %s" % (ln.name, piece.size, ln.size, DEF))
        (MOD / ln.header_file).parent.mkdir(parents=True, exist_ok=True)
        (MOD / ln.header_file).write_text(header_h(line(ln.name)))
        print("%s: 0x%X bytes, sha1 %s; %s; %s and %s written" % (
            ln.name, piece.size, piece.sha1, _op_counts(piece), ln.program_file, ln.header_file))
    print("Now run tools/foreign.py table (and scripts/check.sh)")


def _op_counts(piece):
    counts = {}
    for op in piece.ops:
        counts[op[0]] = counts.get(op[0], 0) + 1
    return ", ".join("%d %s" % (n, k) for k, n in sorted(counts.items()))


def cmd_verify(args):
    reader = Reader(rom_paths(args))
    problems, checked, skipped = [], [], []
    for ln in lines():
        d = load_description(ln.group)
        if not reader.has(d.GAME):
            skipped.append("%s (no %s ROM)" % (ln.name, fillkit.GAME_NAMES[d.GAME]))
            continue
        try:
            piece, sources, packed, others = convert(ln.name, reader)
            segment_audit(ln.name, packed.image, packed, piece.segments, others)
        except (ForeignError, ValueError) as e:
            problems.append(str(e))
            continue
        text = program_text(ln.name, piece, sources, _game_label(reader, d.GAME))
        path = MOD / ln.program_file
        if not path.exists() or path.read_text() != text:
            problems.append("%s: its program (%s) isn't what your %s ROM gives: re-run tools/foreign.py write %s" %
                            (ln.name, ln.program_file, fillkit.GAME_NAMES[d.GAME], ln.name))
            continue
        if piece.size != ln.size:
            problems.append("%s: its line's size isn't its piece's: re-run tools/foreign.py write %s" %
                            (ln.name, ln.name))
        hpath = MOD / ln.header_file
        if not hpath.exists() or hpath.read_text() != header_h(ln):
            problems.append("%s: its header (%s) is stale: re-run tools/foreign.py write %s" %
                            (ln.name, ln.header_file, ln.name))
        checked.append("%s (0x%X, sha1 %s)" % (ln.name, piece.size, piece.sha1[:12]))
    for p in problems:
        print("error: " + p, file=sys.stderr)
    print("== the pieces' programs against your ROMs: %d checked%s%s" % (
        len(checked), (": " + ", ".join(checked)) if checked else "",
        ("; skipped: " + ", ".join(skipped)) if skipped else ""))
    return 1 if problems else 0


def read_map(path):
    """{symbol: value} of a linker map's assignments and symbols"""
    out = {}
    pat = re.compile(r"^\s+0x([0-9a-fA-F]{8,16})\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s*=.*)?$")
    for raw in Path(path).read_text().splitlines():
        m = pat.match(raw)
        if m:
            out[m.group(2)] = int(m.group(1), 16)
    return out


# A book's hole: sfc's symbols are made absolute in the font's own object (the Makefile's sfpatch: offsets in the
# font), so the map names none of them, only the font's start: the book's place is that plus its offset, read from the
# built object beside the map (each font of the mod's its own: seqkit.MOD_FONTS' sfc name)
def font_start(font):
    return "%s_Start" % seqkit.MOD_FONTS[font][1]


def font_object(font):
    return "assets/audio/soundfonts/%s.o" % seqkit.MOD_FONTS[font][1]


def elf_symbols(path):
    """{name: value} of a big-endian ELF32 object's symbol table (a built soundfont's absolute symbols)"""
    data = Path(path).read_bytes()
    if data[:4] != b"\x7fELF" or data[4] != 1 or data[5] != 2:
        raise ForeignError("%s: not a big-endian ELF32 object" % path)
    shoff, = struct.unpack_from(">I", data, 0x20)
    shentsize, shnum = struct.unpack_from(">HH", data, 0x2E)
    sections = [struct.unpack_from(">IIIIIIIIII", data, shoff + i * shentsize) for i in range(shnum)]
    out = {}
    for sh in sections:
        if sh[1] != 2:  # SHT_SYMTAB
            continue
        strtab = sections[sh[6]]
        for at in range(sh[4], sh[4] + sh[5], 16):
            name_off, value = struct.unpack_from(">II", data, at)
            end = data.index(b"\0", strtab[4] + name_off)
            name = data[strtab[4] + name_off:end].decode("ascii", "replace")
            if name:
                out[name] = value
    return out


def holes_from_map(symbols, mod=MOD, build=None):
    """{piece name: (its file's VROM start, the hole's offset in it)} from the linker's map (and a book's from the
    built font beside it, `build` the map's folder)"""
    out = {}
    built = {}
    for ln in lines(mod):
        if ln.kind == "book":
            which = book_font(ln.name[:-len("_book")])
            if which not in built:
                path = Path(build or ".") / font_object(which)
                if not path.is_file():
                    raise ForeignError("%s: no built font beside the map (%s)" % (ln.name, path))
                built[which] = elf_symbols(path)
            font = built[which]
            try:
                vrom = symbols["_%sSegmentRomStart" % ln.segment]
                start = symbols["_%sSegmentStart" % ln.segment]
                at = symbols[font_start(which)] + font[ln.symbol]
            except KeyError as e:
                raise ForeignError("%s: the map or the built font has no %s" % (ln.name, e))
            out[ln.name] = (vrom, at - start)
            continue
        if ln.segment is None:
            raise ForeignError("%s: its scene %s has no line in src/mod_scenes.def, so no file holds its hole" % (
                ln.name, ln.target))
        try:
            vrom = symbols["_%sSegmentRomStart" % ln.segment]
            start = symbols["_%sSegmentStart" % ln.segment]
            at = symbols[ln.symbol]
        except KeyError as e:
            raise ForeignError("%s: the map has no %s (is the build's map this ROM's?)" % (ln.name, e))
        out[ln.name] = (vrom, at - start)
    return out


def cmd_fixup(args):
    rom = bytearray(Path(args.rom).read_bytes())
    symbols = read_map(args.map)
    holes = holes_from_map(symbols, build=Path(args.map).parent)
    try:
        at, t = fillkit.find_table(rom)
    except fillkit.FillError as e:
        raise ForeignError("the built ROM's fill table: %s" % e)
    # The marks lie right after the table's bytes in the file (fillkit reads them at its marks' offset, the game at
    # gModForeignMarks): two symbols that must be one table
    try:
        tstart = symbols["gModForeignTable"]
        mstart = symbols["gModForeignMarks"]
    except KeyError as e:
        raise ForeignError("the map has no %s" % e)
    if mstart - tstart != t.marks_at - at:
        raise ForeignError("gModForeignMarks isn't right after gModForeignTable (0x%X apart, the table's marks are at "
                           "0x%X)" % (mstart - tstart, t.marks_at - at))
    if t.marks_at % 8:
        raise ForeignError("the marks (ROM 0x%X) aren't at an 8-byte boundary, which the game's DMA needs" % t.marks_at)
    try:
        fillkit.write_holes(rom, holes)
    except fillkit.FillError as e:
        raise ForeignError("the holes: %s" % e)
    Path(args.rom).write_bytes(bytes(rom))
    at, t = fillkit.find_table(rom)
    spans = fillkit.table_holes(rom, t)
    print("the fill table at ROM 0x%X (0x%X bytes, marks at 0x%X): %s" % (
        at, t.size, t.marks_at, ", ".join("%s at 0x%X (0x%X)" % (p.name, h, p.size) for p, h in zip(t.pieces, spans))
        or "no pieces"))
    return 0


def cmd_zero_holes(args):
    rom = Path(args.rom).read_bytes()
    at, t = fillkit.find_table(rom)
    holes = fillkit.table_holes(rom, t)
    bad = []
    for p, h, mark in zip(t.pieces, holes, t.marks):
        if any(rom[h:h + p.size]) or mark:
            bad.append("%s (at 0x%X, 0x%X bytes, sha1 %s)" % (p.name, h, p.size,
                                                            hashlib.sha1(rom[h:h + p.size]).hexdigest()[:12]))
    if bad:
        print("error: holes that aren't empty in the ROM the patch is made from: " + ", ".join(bad), file=sys.stderr)
        return 1
    print("== every hole of the hollow ROM is zeros, every mark 0 (%d piece%s, 0x%X bytes)" % (
        len(t.pieces), "" if len(t.pieces) == 1 else "s", sum(p.size for p in t.pieces)))
    return 0


def cmd_fill(args):
    paths = rom_paths(args)
    hollow = Path(args.rom).read_bytes()
    rom = bytearray(hollow)
    roms = {g: fillkit.to_z64(Path(p).read_bytes()) for g, p in paths.items()}
    try:
        report = fillkit.fill(rom, roms, partial=True, log=print)
    except fillkit.FillError as e:
        raise ForeignError("the fill: %s" % e)
    audited = audit_rom(rom, Reader(paths))
    filled = report.filled + report.present
    out = Path(args.out)
    # Nothing filled: no filled ROM (the play test then plays the hollow one), never a stale one from a build before
    if filled:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(bytes(rom))
    elif out.exists():
        out.unlink()
    at, t = fillkit.find_table(rom)
    record = {"hollow_rom": str(Path(args.rom).resolve()), "hollow_sha1": hashlib.sha1(hollow).hexdigest(),
              "rom": str(out.resolve()) if filled else None,
              "sha1": hashlib.sha1(rom).hexdigest() if filled else None,
              "filled": filled, "hollow": [n for n, _g in report.missing],
              "games": sorted(paths), "table": at, "marks": t.marks_at, "count": len(t.pieces),
              "present": [i for i, p in enumerate(t.pieces) if t.marks[i] == fillkit.MARK_BASE + p.id]}
    if args.record:
        Path(args.record).parent.mkdir(parents=True, exist_ok=True)
        Path(args.record).write_text(json.dumps(record, indent=1) + "\n")
    print("== filled: %s; left hollow: %s; segment audit: %s; %s" % (
        ", ".join(filled) or "nothing", ", ".join("%s (needs %s)" % (n, "+".join(g))
                                                  for n, g in report.missing) or "nothing",
        ", ".join(audited) or "nothing to walk",
        ("the filled ROM's sha1 %s" % record["sha1"]) if filled else "no filled ROM written"))
    return 0


def read_record(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        raise ForeignError("the build's record (%s): %s" % (path, e))


def cmd_roms(args):
    paths = rom_paths(args)
    for game, env in GAME_ENV.items():
        p = paths.get(game)
        if p is None:
            print("%s: none (give --%s, set %s, or put it in rom/): its pieces stay hollow" % (
                fillkit.GAME_NAMES[game], game, env))
            continue
        info = fillkit.identify(p)
        print("%s: %s" % (fillkit.GAME_NAMES[game], info.describe()))
    return 0


def cmd_pick_mm(args):
    infos = [(f, fillkit.identify(f)) for f in args.files]
    mm = [f for f, i in infos if i.game == "mm" and not i.mod]
    if len(mm) == 1:
        print(mm[0])
        return 0
    for _f, i in infos:
        print("  " + i.describe(), file=sys.stderr)
    raise ForeignError("%s in the rom folder: keep one Majora's Mask (US) ROM there, beside your Ocarina of Time and "
                       "Super Mario 64 ones" % ("no Majora's Mask ROM" if not mm else "several Majora's Mask ROMs"))


def cmd_player_path(args):
    record = read_record(args.record)
    want_path = record["rom"] or record["hollow_rom"]
    want = record["sha1"] or record["hollow_sha1"]
    paths = rom_paths(args)
    tmp = Path(want_path).with_name("mm-mod-player-path.z64")
    cmd = [sys.executable, "-I", str(args.patcher), "--mm", str(args.base), "--bps", str(args.bps), "--partial",
           "--out", str(tmp)]
    for game in sorted(paths):
        cmd += ["--" + game, str(paths[game])]
    try:
        run = subprocess.run(cmd, capture_output=True, text=True)
        if run.returncode != 0:
            raise ForeignError("the patcher (%s) failed: %s" % (Path(args.patcher).name,
                                                                 (run.stderr or run.stdout).strip()[-400:]))
        got = hashlib.sha1(tmp.read_bytes()).hexdigest()
    finally:
        if tmp.exists():
            tmp.unlink()
    what = "filled with %s" % ", ".join(record["filled"]) if record["rom"] else "hollow"
    if got != want:
        raise ForeignError("the player's path (the .bps on your Majora's Mask ROM, then the patcher with your ROMs) "
                           "gives sha1 %s, not the build's %s ROM's %s" % (got, what, want))
    print("== the player's path: the .bps on the base ROM, then %s with %s, gives the build's ROM (%s), sha1 %s" % (
        Path(args.patcher).name, " and ".join(fillkit.GAME_NAMES[g] for g in sorted(paths)) or "no other ROM", what,
        got))
    return 0


def cmd_check_rom(args):
    rom = Path(args.rom).resolve()
    if not Path(args.record).is_file():
        print("the play test's ROM: %s (no build record at %s: its sha1 isn't checked)" % (rom.name, args.record))
        return 0
    record = read_record(args.record)
    digest = hashlib.sha1(rom.read_bytes()).hexdigest()
    for key, path, what in (("sha1", record["rom"], "the build's filled ROM (%s)" % ", ".join(record["filled"])),
                            ("hollow_sha1", record["hollow_rom"], "the build's hollow ROM (nothing filled)")):
        if path and Path(path).resolve() == rom:
            if digest != record[key]:
                raise ForeignError("%s isn't what the build made (sha1 %s, the build's %s): build again" % (
                    rom.name, digest, record[key]))
            print("the play test's ROM: %s, sha1 %s" % (what, digest))
            return 0
    print("the play test's ROM: %s, not one the build made (sha1 %s, not checked)" % (rom.name, digest))
    return 0


def audit_rom(rom, reader):
    """The segment audit of every filled piece of a ROM whose game's ROM the reader has: [what was walked]"""
    at, t = fillkit.find_table(rom)
    holes = fillkit.table_holes(rom, t)
    pmap = {p.name: p for p in t.pieces}
    done = []
    for p, h, mark in zip(t.pieces, holes, t.marks):
        if mark != fillkit.MARK_BASE + p.id:
            continue
        ln = line(p.name)
        d = load_description(ln.group)
        if not reader.has(d.GAME):
            continue
        _d, _packer, packed, others = pack_line(ln, reader)
        # The hole as built (its bases undone), and the other pieces its lists read as built too, from the ROM's holes
        image = fillkit.unbased(p, rom[h:h + p.size], pmap)
        theirs = {}
        for seg, name in fillkit.piece_bases(p).items():
            if name != p.name:
                i = t.pieces.index(pmap[name])
                theirs[seg] = fillkit.unbased(pmap[name], rom[holes[i]:holes[i] + pmap[name].size], pmap)
        if set(theirs) != set(others):
            raise ForeignError("%s: its bases name segments %s, its reader's pieces %s" % (p.name, sorted(theirs),
                                                                                         sorted(others)))
        walk = segment_audit(p.name, image, packed, p.segments, theirs)
        done.append("%s (%d lists, %d triangles, segments %s)" % (
            p.name, len(packed.dl_roots), len(walk.tris), ",".join("0x%X" % s for s in sorted(walk.refs))))
    return done


def cmd_audit(args):
    rom = fillkit.to_z64(Path(args.rom).read_bytes())
    done = audit_rom(rom, Reader(rom_paths(args)))
    print("== the segment audit: " + ("; ".join(done) or "no filled piece whose ROM was given"))
    return 0


def _windows(data, size=LEAK_WINDOW, distinct=LEAK_DISTINCT):
    """{window bytes: offset} of every window of `data` with at least `distinct` byte values (the first offset)"""
    out = {}
    mv = bytes(data)
    for i in range(0, len(mv) - size + 1):
        w = mv[i:i + size]
        if w in out:
            continue
        if len(set(w)) >= distinct:
            out[w] = i
    return out


# A tracked text file's literals the leak scan reads as bytes (literal_streams): integers (decimal or hex, a C suffix
# U, L, UL, LL, ULL allowed, a unary minus as its two's complement) and the escapes and characters of string and bytes
# literals ("\x12\345", b'...'). The words before a minus that make it unary all the same (`return -5`)
LITERAL_NUMBER = re.compile(r"(?<![\w.])(-?)(0[xX][0-9a-fA-F]+|\d+)"
                            r"(?:[uU](?:ll|LL|[lL])?|(?:ll|LL|[lL])[uU]?)?(?![\w.])")
LITERAL_STRING = re.compile(r"""(["'])((?:\\.|(?!\1)[^\\\n])*)\1""")
LITERAL_ESCAPE = re.compile(r"\\(x[0-9a-fA-F]{1,2}|[0-7]{1,3}|.)|([^\\]+)", re.S)
LITERAL_KEYWORDS = {"return", "case", "yield", "in", "else", "and", "or", "not", "is", "lambda", "assert", "print"}
ESCAPES = {"n": 10, "t": 9, "r": 13, "a": 7, "b": 8, "f": 12, "v": 11, "e": 27}
# Each stream: (name, bytes per value, the values it takes as (lowest, past the highest))
LITERAL_WIDTHS = (("u8", 1, (-0x80, 0x100)), ("s16", 2, (-0x8000, 0x10000)), ("u32", 4, (-0x80000000, 0x100000000)),
                  ("u64", 8, (-0x8000000000000000, 1 << 64)))


def _unary(text, at):
    """Whether the minus at text[at] is a number's sign: nothing before it (spaces skipped) ends an operand, or a
    keyword does"""
    j = at - 1
    while j >= 0 and text[j] in " \t":
        j -= 1
    if j < 0 or not (text[j].isalnum() or text[j] in "_)]}\"'"):
        return True
    word = re.search(r"(\w+)$", text[max(0, j - 15):j + 1])
    return bool(word) and word.group(1) in LITERAL_KEYWORDS


def literal_values(text):
    """The integer literals of a text, in order, a unary minus taken (two's complement is the streams')"""
    out = []
    for m in LITERAL_NUMBER.finditer(text):
        v = int(m.group(2), 16) if m.group(2)[:2] in ("0x", "0X") else int(m.group(2), 10)
        out.append(-v if m.group(1) and _unary(text, m.start()) else v)
    return out


def literal_string_bytes(text):
    r"""The bytes of a text's string and bytes literals, in order: each escape's (\x12, an octal \345, \n...) and each
    other character's (UTF-8)"""
    out = bytearray()
    for m in LITERAL_STRING.finditer(text):
        for e in LITERAL_ESCAPE.finditer(m.group(2)):
            if e.group(2) is not None:
                out += e.group(2).encode("utf-8", "replace")
            elif e.group(1)[0] in "xX":
                out.append(int(e.group(1)[1:], 16))
            elif e.group(1)[0] in "01234567":
                out.append(int(e.group(1), 8) & 0xFF)
            else:
                out.append(ESCAPES.get(e.group(1), ord(e.group(1)) & 0xFF))
    return bytes(out)


def text_streams(name, text):
    """[(label, stream)] of one text file's literals as byte streams: its integers as u8, s16, u32 and u64 (both byte
    orders; a negative one as its two's complement, a value only in the widths it fits), and its strings' bytes"""
    out = []
    values = literal_values(text)
    if len(values) >= LEAK_WINDOW // 8:
        for kind, width, (low, high) in LITERAL_WIDTHS:
            mask = (1 << (8 * width)) - 1
            words = [(v & mask).to_bytes(width, "big") for v in values if low <= v < high]
            orders = (("", words),) if width == 1 else (
                (" big-endian", words), (" little-endian", [w[::-1] for w in words]))
            for order, ws in orders:
                stream = b"".join(ws)
                if len(stream) >= LEAK_WINDOW:
                    out.append(("%s (its literals as %s%s)" % (name, kind, order), stream))
    strings = literal_string_bytes(text)
    if len(strings) >= LEAK_WINDOW:
        out.append(("%s (its strings' bytes and escapes)" % name, strings))
    return out


def literal_streams(mod=MOD):
    """[(file, stream)] of the literals of the repo's tracked text files, as byte streams (text_streams); None outside a
    git checkout (a trial's copy: no file is tracked there)"""
    try:
        names = subprocess.run(["git", "-C", str(mod), "ls-files"], check=True, capture_output=True,
                               text=True).stdout.split()
    except (OSError, subprocess.CalledProcessError):
        return None
    out = []
    for name in names:
        if not name.endswith(LITERAL_SUFFIXES):
            continue
        try:
            text = (Path(mod) / name).read_text(errors="replace")
        except OSError:
            continue
        out += text_streams(name, text)
    return out


def leak_index(pieces):
    """{32-byte window: (piece, offset)} of pieces [(name, bytes)]: what the scan looks for"""
    index = {}
    for name, data in pieces:
        for w, off in _windows(data).items():
            index.setdefault(w, (name, off))
    return index


def leak_hits(index, targets):
    """A line for each target (label, bytes) holding a window of the index: where, which piece's, the window's sha1
    and how many in all (never the bytes)"""
    hits = []
    for name, data in targets:
        first, count = None, 0
        for i in range(0, len(data) - LEAK_WINDOW + 1):
            w = data[i:i + LEAK_WINDOW]
            hit = index.get(w)
            if hit is not None:
                count += 1
                if first is None:
                    first = (i, hit, hashlib.sha1(w).hexdigest()[:12])
        if first is not None:
            i, hit, digest = first
            hits.append("%s at 0x%X: %s's bytes at 0x%X (sha1 of the window %s), %d window%s in all" % (
                name, i, hit[0], hit[1], digest, count, "" if count == 1 else "s"))
    return hits


def cmd_leakscan(args):
    if args.selftest:
        return leakscan_selftest()
    if not args.filled:
        raise ForeignError("leakscan needs --filled ROM (or --selftest)")
    rom = fillkit.to_z64(Path(args.filled).read_bytes())
    at, t = fillkit.find_table(rom)
    holes = fillkit.table_holes(rom, t)
    pmap = {p.name: p for p in t.pieces}
    filled = [(p, rom[h:h + p.size]) for p, h, mark in zip(t.pieces, holes, t.marks) if mark == fillkit.MARK_BASE + p.id]
    # Each piece as it is in the ROM and, a based one, as built too (the other game's own pointers)
    index = leak_index([(p.name, data) for p, data in filled] +
                       [(p.name + " (unbased)", fillkit.unbased(p, data, pmap)) for p, data in filled
                        if fillkit.piece_bases(p)])
    if not index:
        print("== leak scan: no filled piece in %s (nothing to look for)" % Path(args.filled).name)
        return 0
    targets = [(f, Path(f).read_bytes()) for f in args.files if Path(f).is_file()]
    literals = literal_streams() if args.literals else []
    targets += literals or []
    hits = leak_hits(index, targets)
    if hits:
        print("error: a file to be published holds bytes of a filled piece:", file=sys.stderr)
        for h in hits[:20]:
            print("  " + h, file=sys.stderr)
        return 1
    nfiles = sum(1 for f in args.files if Path(f).is_file())
    npieces = sum(1 for p, m in zip(t.pieces, t.marks) if m == fillkit.MARK_BASE + p.id)
    print("== leak scan: %d windows of %d filled piece%s against %d file%s%s: no run found" % (
        len(index), npieces, "" if npieces == 1 else "s", nfiles, "" if nfiles == 1 else "s",
        "" if not args.literals else " (no git checkout: no tracked file's literals to read)" if literals is None else
        " and the tracked files' literals (%d streams)" % len(literals)))
    return 0


def _selftest_piece(n=96, seed=0x5EED):
    """A made-up piece: n bytes of a small PRNG, its every window with more than 8 values (no ROM)"""
    out, x = bytearray(), seed
    for _ in range(n):
        x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        out.append(x >> 16 & 0xFF)
    return bytes(out)


def _c_ints(values, fmt="%d", suffix=""):
    return ", ".join((fmt % v) + suffix for v in values)


def leakscan_selftest():
    """The literal scan on a made-up piece planted in text each way C and Python write bytes, each found; and text
    that only looks like it (a binary minus, floats, other bytes) not"""
    piece = _selftest_piece()
    index = leak_index([("made-up", piece)])
    s16 = [int.from_bytes(piece[i:i + 2], "big", signed=True) for i in range(0, len(piece), 2)]
    s16le = [int.from_bytes(piece[i:i + 2], "little", signed=True) for i in range(0, len(piece), 2)]
    u32 = [int.from_bytes(piece[i:i + 4], "big") for i in range(0, len(piece), 4)]
    s32 = [int.from_bytes(piece[i:i + 4], "big", signed=True) for i in range(0, len(piece), 4)]
    u64 = [int.from_bytes(piece[i:i + 8], "big") for i in range(0, len(piece), 8)]
    s8 = [int.from_bytes(piece[i:i + 1], "big", signed=True) for i in range(len(piece))]
    planted = {
        "u8 decimal": "u8 sTest[] = { %s };\n" % _c_ints(piece),
        "s8 negative decimal": "s8 sTest[] = { %s };\n" % _c_ints(s8),
        "s16 negative decimal (C)": "static s16 sTest[] = {\n    %s\n};\n" % _c_ints(s16),
        "s16 negative decimal, little-endian": "static s16 sTest[] = { %s };\n" % _c_ints(s16le),
        "s16 as a Python list": "VERTS = [%s]\n" % _c_ints(s16),
        "u16 hex with a U suffix": "u16 sTest[] = { %s };\n" % _c_ints([v & 0xFFFF for v in s16], "0x%04X", "U"),
        "u32 hex with UL": "u32 sTest[] = { %s };\n" % _c_ints(u32, "0x%08X", "UL"),
        "s32 negative decimal with L": "s32 sTest[] = { %s };\n" % _c_ints(s32, "%d", "L"),
        "u64 hex with ULL": "u64 sTest[] = { %s };\n" % _c_ints(u64, "0x%016X", "ULL"),
        "a C string's \\x escapes": 'static const char s[] = "%s";\n' % "".join("\\x%02x" % b for b in piece),
        "a C string's octal escapes, split": 'const char s[] =\n    "%s"\n    "%s";\n' % (
            "".join("\\%03o" % b for b in piece[:48]), "".join("\\%03o" % b for b in piece[48:])),
        "a Python bytes literal": "DATA = b'%s'\n" % "".join("\\x%02X" % b for b in piece),
        "values after a return and a case": "\n".join(
            "    %s -%d;" % ("return" if i % 2 else "case", -v) if v < 0 else "    x = %d;" % v
            for i, v in enumerate(s16)),
    }
    failed = []
    for what, text in planted.items():
        if not leak_hits(index, text_streams("planted.c", text)):
            failed.append("not found: the piece written as %s" % what)
    other = _selftest_piece(seed=0xBEEF)
    clean = {
        "another piece's bytes": "u8 sTest[] = { %s };\n" % _c_ints(other),
        "the piece's s16 as binary minuses": "\n".join("x%d = a -%d;" % (i, -v) if v < 0 else "x%d = %d;" % (i, v)
                                                        for i, v in enumerate(s16)),
        "the piece's bytes as floats": "f32 sTest[] = { %s };\n" % ", ".join("%d.0f" % b for b in piece),
    }
    for what, text in clean.items():
        hits = leak_hits(index, text_streams("clean.c", text))
        if hits:
            failed.append("found in %s, which doesn't hold it: %s" % (what, hits[0]))
    for f in failed:
        print("error: the leak scan's literals: %s" % f, file=sys.stderr)
    if failed:
        return 1
    print("== the leak scan's literals: a made-up piece found written %d ways (u8, s8, s16 both orders, U/UL/L/ULL "
          "suffixes, C and Python strings' escapes), and not in %d texts that only look like it" % (
              len(planted), len(clean)))
    return 0


def build_page(template, py_text):
    """The patcher's page: its template with the patcher's text in it, base64 (what tools/test_fill.py tests)"""
    if template.count(PAGE_MARK) != 1:
        raise ForeignError("%s/mm-mod-patcher.html must hold %s once" % (PATCHER_TEMPLATES, PAGE_MARK))
    return template.replace(PAGE_MARK, base64.b64encode(py_text.encode("utf-8")).decode("ascii"))


def cmd_patcher(args):
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    py_text = (HERE / "fillkit.py").read_text()
    (out / "mm-mod-patcher.py").write_text(py_text)
    templates = MOD / PATCHER_TEMPLATES
    (out / "mm-mod-patcher.html").write_text(build_page((templates / "mm-mod-patcher.html").read_text(), py_text))
    names = ["mm-mod-patcher.py", "mm-mod-patcher.html", "Patch-Windows.bat", "HOW-TO-PATCH.txt"]
    for name in names[2:]:
        (out / name).write_bytes((templates / name).read_bytes())
    # The .bps beside them (HOW-TO-PATCH.txt says so): the folder is all a player needs but the ROMs, and the
    # patcher's folder mode (the .bat, or the .py run there) finds it
    if args.bps:
        bps = Path(args.bps)
        if bps.read_bytes()[:4] != b"BPS1":
            raise ForeignError("%s isn't a .bps patch" % bps.name)
        (out / bps.name).write_bytes(bps.read_bytes())
        names.append(bps.name)
    print("the patcher: %s/ (%s)" % (out, ", ".join(names)))
    return 0


def cmd_list(_args):
    for ln in lines():
        try:
            piece, sources = program(ln)
            what = "%s; %s" % (", ".join("%s %s 0x%X" % (s.name, s.locator, s.a) for s in sources), _op_counts(piece))
        except ForeignError as e:
            what = str(e)
        print("%2d %s (%s, %s, 0x%X bytes): %s" % (ln.index, ln.name, ln.kind, ln.target, ln.size, what))
    return 0


def _emit(text, out):
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text)
    else:
        sys.stdout.write(text)
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawTextHelpFormatter)
    p.add_argument("--oot", help="your Ocarina of Time (US 1.0) ROM (else MOD_OOT_ROM, else one in rom/)")
    p.add_argument("--sm64", help="your Super Mario 64 (US) ROM (else MOD_SM64_ROM, else one in rom/)")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list-generated")
    sub.add_parser("list")
    for name in ("table", "spec"):
        sub.add_parser(name).add_argument("out", nargs="?")
    for name in ("hole", "hole-header", "header"):
        s = sub.add_parser(name)
        s.add_argument("name")
        s.add_argument("out", nargs="?")
    s = sub.add_parser("write")
    s.add_argument("names", nargs="*")
    sub.add_parser("verify")
    s = sub.add_parser("fill")
    s.add_argument("rom")
    s.add_argument("out")
    s.add_argument("--record")
    sub.add_parser("audit").add_argument("rom")
    s = sub.add_parser("fixup")
    s.add_argument("rom")
    s.add_argument("map")
    sub.add_parser("zero-holes").add_argument("rom")
    s = sub.add_parser("leakscan")
    s.add_argument("--filled")
    s.add_argument("--literals", action="store_true")
    s.add_argument("--selftest", action="store_true")
    s.add_argument("files", nargs="*")
    s = sub.add_parser("patcher")
    s.add_argument("out_dir")
    s.add_argument("--bps")
    sub.add_parser("roms")
    sub.add_parser("pick-mm").add_argument("files", nargs="+")
    s = sub.add_parser("player-path")
    s.add_argument("base")
    s.add_argument("bps")
    s.add_argument("patcher")
    s.add_argument("--record", default=str(RECORD))
    s = sub.add_parser("check-rom")
    s.add_argument("rom")
    s.add_argument("--record", default=str(RECORD))
    args = p.parse_args(argv)
    try:
        if args.command == "list-generated":
            for f, option in generated_files():
                print(f, option)
            return 0
        if args.command == "table":
            return _emit(table_c(), args.out)
        if args.command == "spec":
            return _emit(spec_inc(), args.out)
        if args.command == "hole":
            return _emit(hole_c(line(args.name)), args.out)
        if args.command == "hole-header":
            return _emit(hole_h(line(args.name)), args.out)
        if args.command == "header":
            return _emit(header_h(line(args.name)), args.out)
        return {"write": cmd_write, "verify": cmd_verify, "fill": cmd_fill, "audit": cmd_audit, "fixup": cmd_fixup,
                "zero-holes": cmd_zero_holes, "leakscan": cmd_leakscan, "patcher": cmd_patcher,
                "list": cmd_list, "roms": cmd_roms, "pick-mm": cmd_pick_mm, "player-path": cmd_player_path,
                "check-rom": cmd_check_rom}[args.command](args) or 0
    except (ForeignError, fillkit.FillError, romio_rom.RomError) as e:
        print("error: %s" % e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
