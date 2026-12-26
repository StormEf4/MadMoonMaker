#!/usr/bin/env python3
"""
The mod's own ocarina songs (src/mod_songs.def; src/mod_song.h): every line can be heard, and only as itself.

- Each line is MOD_SONG(MOD_SONG_<NAME>, "title", "notes", instrument, learned, MOD_FIGHT_*, can, MODSONG_*, entrance,
  onSong) with all its fields, and no two lines share a name (append only: a line's place is its id);
- its instrument is MODSONG_OCARINA (Link's own ocarina, in free play beside the game's songs) or one of the game's
  OCARINA_INSTRUMENT_* but OFF (include/z64ocarina.h: heard only in that instrument's free play, ModSong_OpenFreePlay);
- its notes are 5 to 8 of the ocarina's buttons, A v > < ^ (A, C-Down, C-Right, C-Left, C-Up): free play keeps the last
  eight, and fewer than five are played by chance;
- its notes are never a song of the game's, one inside it, or it inside one, nor another line's of the same instrument
  either way: the game checks every learned song at each note, and so does the mod, so the shorter would always be
  heard first (a line on another instrument is heard only in its own free play, where neither the game's songs nor
  the ocarina's lines are; it's kept off the game's all the same, a tune the player knows meaning one thing). The game's
  are read from its own table (gOcarinaSongButtons, src/audio/code_8019AF00.c: decomp source, the buttons free play
  checks each song by), all 24 but two it writes as it runs, the scarecrow's (Link's own eight notes) and the Termina
  Field wall's, and with them the nine of Ocarina of Time's the wall may show (sOoTOcarinaSongNotes, the same file).
  The scarecrow's, and the wall's eight random notes, can't be known here: a song of the game's heard on the same note
  as a mod's is the game's, and a mod song heard inside one of those two, which a further note could still finish, is
  held while Link plays on (z_mod_song.c);
- but a line may be one of the wall's nine (the same notes, never one inside the other) as that song itself: titled as
  OOT_WALL_TITLES names it (the Prelude of Light...), played on MODSONG_OCARINA. The same tune means the same thing; at
  the wall, while it shows that song, the game's own check comes first on the note and the wall answers, as in the
  game; anywhere else the wall's songs aren't listened for, and the line is heard. A wall song the table has no title
  for is an error (a comment renamed in the decomp fails loudly). Every other clash with a song of the game's stays one;
- its learned flag is a keep row of tools/mod_flags.py's PLACES (the game keeps its own songs through the Song of
  Time), or MODSONG_KNOWN;
- a learned line is taught (its teaching text MOD_SONG_TEXT_<NAME> defined in src/mod_song.h: new-song's, shown by
  ModSong_Teach or a talk's MODTALK_TEACH line) or untaught (none: new-song --untaught, a song Link knows from his own
  story, learned with ModSong_Recall by the actor whose story gives it). An untaught line is never named in a
  ModSong_Teach call or a MODTALK_TEACH line in src/: it has no text to show;
- an untaught line's notes are never told: no message of the mod's (assets/text/mod_message_data.h, every text the mod
  shows: a person's, Tatl's, the journal's, a menu's) spells them in the buttons' glyphs ([C-Up], BTN_CUP) or names,
  and README.md doesn't spell them by the buttons' names, glyphs, arrows or a line's letters, in order, with anything
  between them that only separates (spaces, commas, arrows, "then", a colour). The player works them out by ear (a
  story may hum them: ModSong_Hum). Developer files may name them (the line's comment, docs/, kit.py list ocarina),
  and the quest page shows only the game's own songs;
- its fight rule is a line's (MOD_FIGHT_ALLOWED, _LIMITED or _REFUSED: tools/check_abilities.py checks that it's asked);
- a WARP has an ENTRANCE(scene, spawn) its scene has (as tools/check_places.py checks a place line's; a scene of the
  mod's spawn by its name, MOD_<SCENE>_SPAWN_<NAME> of src/mod_scene_names.h) and no onSong,
  never into a scene of the mod's whose way out is the way back (WAY_BACK: the respawn data only a door marking it
  writes, tools/check_scenes.py); a MODULE has an onSong its module defines (src/code/z_mod_<module>.c, its header included by z_mod_song.c) and no
  entrance; a NOTE has neither.

The songs of the game's taken in one place (src/mod_game_songs.def; mod_song.h, "A song of the game's taken"): every
line can hold, and does what it says.

- Each line is MOD_GAME_SONG(MOD_GAME_SONG_<NAME>, song, scene, when, does, text, entrance, onSong, fight) with all its
  fields, and no two lines share a name;
- its song is one of the game's that Link plays in free play (FREE_PLAY: never the scarecrow's or the Termina Field
  wall's, which the game writes as it runs, nor the Ballad of the Wind Fish, Evan's parts, Saria's Song or Zelda's
  Lullaby, which free play never hears);
- its scene is one of the game's (SCENE_*), one of the mod's own (SCENE_MOD_*), or MODSONG_ANY_SCENE;
- its `when` is NULL or a query of a module's, s32 Fn(struct PlayState* play) declared in a src/mod_<module>.h that
  z_mod_song.c includes;
- what it does is MODSONG_NOTE, _WARP, _MODULE or _REFUSE (only a line here refuses: a song of the mod's own never
  does); a REFUSE's text is 0 (the game's own box) or a text of the mod's (a MOD_*_TEXT_* define of new-text's), and
  no other line has one; a WARP's entrance and a MODULE's onSong are as the mod's own songs' (above);
- its fight rule is a line's (tools/check_abilities.py checks that it's asked: ModSong_OnGameSong asks them all);
- no line is hidden by one above it: an earlier line for the same song, in the same scene or any scene, whose `when`
  is NULL always wins first.

Usage: check_songs.py <mod dir> <decomp dir> [mod_songs.def [mod_game_songs.def]]   (stand-in files, as tools/kit.py
       templates writes the templates' lines)
"""

import re
import sys
from pathlib import Path

import scenekit
import textkit
from check_places import split_top

FIELDS = ("song", "title", "notes", "instrument", "learned", "fight", "can", "does", "entrance", "onSong")
OCARINA = "MODSONG_OCARINA"  # Link's own ocarina (a line's instrument); any other is an OCARINA_INSTRUMENT_*
FIGHT_RULES = ("MOD_FIGHT_ALLOWED", "MOD_FIGHT_LIMITED", "MOD_FIGHT_REFUSED")
DOES = ("MODSONG_NOTE", "MODSONG_WARP", "MODSONG_MODULE")
# The buttons' letters in a line's notes, and the game's names for them (z64ocarina.h)
BUTTONS = {"A": "OCARINA_BTN_A", "v": "OCARINA_BTN_C_DOWN", ">": "OCARINA_BTN_C_RIGHT", "<": "OCARINA_BTN_C_LEFT",
           "^": "OCARINA_BTN_C_UP"}
NOTES_MIN, NOTES_MAX = 5, 8
SONGS_MAX = 32  # MOD_SONG_MAX (mod_song.h): the kit's note keeps a bit for each
# Written by the game as it runs, so not known here: the scarecrow's spawn song (Link's own) and the wall's
RUNTIME_SONGS = ("OCARINA_SONG_SCARECROW_SPAWN", "OCARINA_SONG_TERMINA_WALL")
# A song of the game's taken (src/mod_game_songs.def): the columns, what a line may do, and the songs Link plays in
# free play that the message system hears as his (the Goron Lullaby's intro too, before he knows the rest)
GAME_FIELDS = ("name", "song", "scene", "when", "does", "text", "entrance", "onSong", "fight")
GAME_DOES = DOES + ("MODSONG_REFUSE",)
ANY_SCENE = "MODSONG_ANY_SCENE"
FREE_PLAY = ("OCARINA_SONG_SONATA", "OCARINA_SONG_GORON_LULLABY", "OCARINA_SONG_NEW_WAVE", "OCARINA_SONG_ELEGY",
             "OCARINA_SONG_OATH", "OCARINA_SONG_TIME", "OCARINA_SONG_HEALING", "OCARINA_SONG_EPONAS",
             "OCARINA_SONG_SOARING", "OCARINA_SONG_STORMS", "OCARINA_SONG_SUNS", "OCARINA_SONG_INVERTED_TIME",
             "OCARINA_SONG_DOUBLE_TIME", "OCARINA_SONG_GORON_LULLABY_INTRO")


def strip_comments(text):
    """The text without its comments (a "..." string's insides kept as they are: a title may have // in it)"""
    def keep(m):
        return m.group(0) if m.group(0).startswith('"') else "\n" * m.group(0).count("\n")

    return re.sub(r'"(?:[^"\\\n]|\\.)*"|/\*.*?\*/|//[^\n]*', keep, text, flags=re.S)


def blank_strings(text):
    """The text with every "..." string's insides as spaces, the same length: commas and parentheses in a title are
    neither a field's end nor the call's"""
    return re.sub(r'"(?:[^"\\\n]|\\.)*"', lambda m: '"' + " " * (len(m.group(0)) - 2) + '"', text)


def song_lines(path, macro="MOD_SONG", fields=FIELDS):
    """[(line number, {field: text})] of a mod_songs.def's MOD_SONG lines (or another .def's `macro` lines with its
    `fields`), and the errors of reading them"""
    text = strip_comments(Path(path).read_text())
    blank = blank_strings(text)
    out, errors = [], []
    for m in re.finditer(rf"\b{macro}\(", blank):
        depth, i = 0, m.end() - 1
        for j in range(i, len(blank)):
            depth += {"(": 1, ")": -1}.get(blank[j], 0)
            if depth == 0:
                break
        number = text.count("\n", 0, m.start()) + 1
        args = [text[i + 1 + at:i + 1 + at + len(a)].strip() for at, a in split_top(blank[i + 1:j])]
        if len(args) != len(fields):
            errors.append(f"{Path(path).name}:{number}: not {macro}({', '.join(fields)}): {len(args)} fields")
            continue
        out.append((number, dict(zip(fields, args))))
    return out, errors


def game_songs(decomp):
    """{OCARINA_SONG_*: its notes as a line's letters} of the game's table, but the two it writes as it runs"""
    text = (Path(decomp) / "src/audio/code_8019AF00.c").read_text()
    m = re.search(r"OcarinaSongButtons gOcarinaSongButtons\[OCARINA_SONG_MAX\] = \{(.*?)\n\};", text, re.S)
    if not m:
        sys.exit("error: gOcarinaSongButtons not found in the decomp's src/audio/code_8019AF00.c")
    letters = {name: letter for letter, name in BUTTONS.items()}
    out = {}
    for s in re.finditer(r"// (OCARINA_SONG_\w+)\s*\{\s*(\d+),\s*\{([^}]*)\}", m.group(1)):
        buttons = [b.strip() for b in s.group(3).split(",") if b.strip()]
        if len(buttons) != int(s.group(2)) or any(b not in letters for b in buttons):
            sys.exit(f"error: gOcarinaSongButtons' {s.group(1)} isn't its count and OCARINA_BTN_* buttons")
        if s.group(1) not in RUNTIME_SONGS:
            out[s.group(1)] = "".join(letters[b] for b in buttons)
    if len(out) != 24 - len(RUNTIME_SONGS):
        sys.exit(f"error: read {len(out)} of the game's songs from gOcarinaSongButtons, not "
                 f"{24 - len(RUNTIME_SONGS)}: has its format changed?")
    out.update(wall_songs(text))
    return out


# The pitches of the buttons (sButtonToPitchMap), by the letters a line's notes are
PITCHES = {"OCARINA_PITCH_D4": "A", "OCARINA_PITCH_F4": "v", "OCARINA_PITCH_A4": ">", "OCARINA_PITCH_B4": "<",
           "OCARINA_PITCH_D5": "^"}
# The nine songs of Ocarina of Time's the Termina Field wall may show, by the name sOoTOcarinaSongNotes' comments give
# each, and the title a line of the mod's that is that song has: only as itself may a line be one of them
WALL = "the Termina Field wall's "
OOT_WALL_TITLES = {"Minuet": "Minuet of Forest", "Bolero": "Bolero of Fire", "Serenade": "Serenade of Water",
                   "Requiem": "Requiem of Spirit", "Nocturne": "Nocturne of Shadow", "Prelude": "Prelude of Light",
                   "Sarias": "Saria's Song", "Zeldas Lullaby": "Zelda's Lullaby", "Suns Song": "Sun's Song"}


def wall_songs(text):
    """{the Termina Field wall's <name>: its notes} of the nine songs of Ocarina of Time's the wall may show
    (sOoTOcarinaSongNotes: their notes, a rest between them, as the game plays them; sOoTOcarinaSongsNumNotes)"""
    m = re.search(r"OcarinaNote sOoTOcarinaSongNotes\[9\]\[20\] = \{(.*?)\n\};", text, re.S)
    counts = re.search(r"sOoTOcarinaSongsNumNotes\[\] = \{(.*?)\};", text, re.S)
    if not m or not counts:
        sys.exit("error: sOoTOcarinaSongNotes or sOoTOcarinaSongsNumNotes not found in the decomp's "
                 "src/audio/code_8019AF00.c")
    out = {}
    for s in re.finditer(r"// ([\w ]+?)\s*\{(.*?)\n    \}", m.group(1), re.S):
        pitches = re.findall(r"\{\s*(OCARINA_PITCH_\w+),", s.group(2))
        if s.group(1) not in OOT_WALL_TITLES:
            sys.exit(f"error: check_songs.OOT_WALL_TITLES has no title for the Termina Field wall's {s.group(1)} "
                     "(sOoTOcarinaSongNotes' comment): which song of Ocarina of Time's is it?")
        out[f"{WALL}{s.group(1)}"] = "".join(PITCHES[p] for p in pitches if p in PITCHES)
    numbers = [int(n) for n in re.findall(r"(\d+),", counts.group(1))]
    if len(out) != 9 or [len(n) for n in out.values()] != numbers:
        sys.exit(f"error: read {len(out)} of the Termina Field wall's songs of Ocarina of Time's from "
                 "sOoTOcarinaSongNotes, not 9 with sOoTOcarinaSongsNumNotes' notes: has its format changed?")
    return out


def instruments(decomp):
    """The game's instruments a line may be played on (OcarinaInstrumentId, include/z64ocarina.h), but OFF"""
    text = (Path(decomp) / "include/z64ocarina.h").read_text()
    m = re.search(r"typedef enum (?:OcarinaInstrumentId\s*)?\{(.*?)\}\s*OcarinaInstrumentId;", text, re.S)
    if not m:
        sys.exit("error: OcarinaInstrumentId not found in the decomp's include/z64ocarina.h")
    names = re.findall(r"\b(OCARINA_INSTRUMENT_\w+)", m.group(1))
    return {n for n in names if n not in ("OCARINA_INSTRUMENT_OFF", "OCARINA_INSTRUMENT_MAX")}


def clashes(notes, others):
    """Why `notes` can't be a line's against {name: notes} (the game's songs, or other lines): the same notes, or one
    inside the other (the shorter would always be heard first). [(name, its notes, how)], how "same", "inside" (these
    inside that one) or "has" (that one inside these)"""
    out = []
    for other, theirs in others.items():
        if notes == theirs:
            out.append((other, theirs, "same"))
        elif notes in theirs:
            out.append((other, theirs, "inside"))
        elif theirs in notes:
            out.append((other, theirs, "has"))
    return out


# How a text may name each button, by the letter a line writes it with: its glyph in a message ([C-Up]: the font's,
# a code like BTN_CUP is read as its glyph), the letter itself, an arrow, or its name in words (C-Up, C up, Up; A, the
# A button). A word is matched whatever its case, but A only as itself (never the article)
BUTTON_TOLD = {
    "A": (r"\[A\]", r"(?<![\w'])A(?![\w'])(?:\s+(?i:button))?", r"(?i:\bthe\s+a\s+button\b)"),
    "v": (r"\[C-Down\]", r"(?i:\bc[\s-]?down\b)", r"(?i:\bdown\b)", r"(?<![A-Za-z])v(?![A-Za-z])",
          r"(?:C[\s-]?)?[▼↓]"),
    ">": (r"\[C-Right\]", r"(?i:\bc[\s-]?right\b)", r"(?i:\bright\b)", r"(?:C[\s-]?)?[►▶→>]"),
    "<": (r"\[C-Left\]", r"(?i:\bc[\s-]?left\b)", r"(?i:\bleft\b)", r"(?:C[\s-]?)?[◄◀←<]"),
    "^": (r"\[C-Up\]", r"(?i:\bc[\s-]?up\b)", r"(?i:\bup\b)", r"(?:C[\s-]?)?[▲↑^]"),
}
# What may stand between two buttons named in a row and still only separate them: spaces, punctuation, Markdown's
# marks, arrows and dashes, "then" and "and" (a message's codes that draw nothing are spaces by now)
TOLD_BETWEEN = r"(?:[\s,;:/|+*.·•()\[\]\"'`_~=–—-]|->|=>|→|⇒|(?i:\bthen\b)|(?i:\band\b))*?"
# A message's codes that draw a button's glyph (tools/textkit.py's GLYPHS), as the glyph's charmap sequence
GLYPH_CODES = {"BTN_A": "[A]", "BTN_CUP": "[C-Up]", "BTN_CDOWN": "[C-Down]", "BTN_CLEFT": "[C-Left]",
               "BTN_CRIGHT": "[C-Right]"}


def told(notes):
    """A pattern for `notes` named in a text, a button after another with only TOLD_BETWEEN between them"""
    return re.compile(TOLD_BETWEEN.join("(?:" + "|".join(BUTTON_TOLD[n]) + ")" for n in notes))


def message_texts(path):
    """[(line number, id, what the message shows)] of a message_data.h-form file: its strings with each glyph's code
    as its charmap sequence, a code that draws nothing or breaks a line or box as a space, any other (a name, a number:
    drawn from the game's state) as a mark nothing separates"""
    code = textkit.strip_comments(Path(path).read_text(errors="replace"))
    starts = list(re.finditer(r"\b(?:PEOPLE_)?DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)", code))
    out = []
    for i, m in enumerate(starts):
        body = code[m.end():starts[i + 1].start() if i + 1 < len(starts) else len(code)]
        shown = []
        for tok in textkit.TOKEN.finditer(body):
            if tok.group(1) is not None:
                shown.append(re.sub(r"\\n", " ", tok.group(1)))
                continue
            name = tok.group(2)
            if name in ("MSG", "HEADER"):
                continue
            if name in GLYPH_CODES:
                shown.append(GLYPH_CODES[name])
            elif name in textkit.SILENT or name in textkit.NEW_BOX or name in textkit.NEW_LINE or name == "SHIFT":
                shown.append(" ")
            else:
                shown.append("\0")
        out.append((code.count("\n", 0, m.start()) + 1, int(m.group(1), 16), "".join(shown)))
    return out


def taught_songs(header):
    """The songs with a teaching text: MOD_SONG_<NAME> for each MOD_SONG_TEXT_<NAME> new-song defines in mod_song.h"""
    return {f"MOD_SONG_{n}" for n in re.findall(r"^#define MOD_SONG_TEXT_(\w+) 0x3[Ee][0-9A-Fa-f]{2}\b", header, re.M)}


def teach_sites(sources):
    """[(file, song)] of each song named to be taught in `sources` ({file: its text}): a ModSong_Teach call's, or a
    talk table's MODTALK_TEACH line's"""
    out = []
    for name, text in sorted(sources.items()):
        code = strip_comments(text)
        for m in re.finditer(r"\bModSong_Teach\s*\(\s*[^,()]+,\s*(MOD_SONG_\w+)\s*\)", code):
            out.append((name, m.group(1)))
        for m in re.finditer(r"\{\s*MODTALK_TEACH\s*,", code):
            depth, j = 1, m.end()
            while j < len(code) and depth:
                depth += {"{": 1, "}": -1}.get(code[j], 0)
                j += 1
            out.extend((name, s) for s in re.findall(r"\b(MOD_SONG_(?!TEXT_|FIRST\b|MAX\b)\w+)", code[m.end():j]))
    return out


def src_sources(mod):
    """{file: its text} of the C files and headers in src/, where a song is taught"""
    src = Path(mod) / "src"
    return {str(f.relative_to(mod)): f.read_text(errors="replace") for f in sorted(src.rglob("*"))
            if f.is_file() and f.suffix in (".c", ".h")}


def never_told_errors(song, notes, messages, readme):
    """Where an untaught song's notes are told: [error] for each message of the mod's ([(line, id, shown)]) and each
    line of the README (its text) that spells them"""
    out, pattern = [], told(notes)
    for number, text_id, shown in messages:
        if pattern.search(shown):
            out.append(f"{song} is untaught, and the mod's message 0x{text_id:04X} (assets/text/mod_message_data.h:"
                       f"{number}) spells its notes: no text tells them (the player works them out by ear)")
    if readme is not None:
        for m in pattern.finditer(readme):
            out.append(f"{song} is untaught, and README.md:{readme.count(chr(10), 0, m.start()) + 1} spells its notes: "
                       "no line of the README tells them (the player works them out by ear)")
    return out


def way_back_scenes(mod):
    """The mod's own scenes whose way out is the way back (WAY_BACK in their description's exits), by the name an
    ENTRANCE() gives them (MOD_<NAME>)"""
    out = set()
    for line in scenekit.mod_scene_lines(Path(mod) / scenekit.MOD_SCENES):
        description = Path(mod) / scenekit.DESCRIPTIONS / f"{line['name']}.py"
        try:
            back = description.exists() and scenekit.WAY_BACK in scenekit.load_description(description).exits
        except Exception:  # noqa: BLE001 (tools/check_scenes.py says what's wrong with a description)
            continue
        if back:
            out.add(line["entrance"][len("ENTR_SCENE_"):])
    return out


def keep_places(mod):
    """The save-flag registry's place flags that outlive the Song of Time (its keep rows), and all of them"""
    sys.path.insert(0, str(Path(mod) / "tools"))
    try:
        import mod_flags  # noqa: E402
    finally:
        sys.path.pop(0)
    return ({p.name for p in mod_flags.PLACES if p.lifetime == mod_flags.KEEP},
            {p.name: p.lifetime for p in mod_flags.PLACES})


def module_functions(mod, extra_modules=None):
    """{void Mod*(PlayState* play) function: its module's file} of src/code/z_mod_*.c, with `extra_modules`"""
    modules = dict(extra_modules or {})
    for c in sorted((Path(mod) / "src/code").glob("z_mod_*.c")):
        modules.update({f: c.name for f in re.findall(r"^void (Mod\w+)\(PlayState\* play\) \{", c.read_text(), re.M)})
    return modules


def spawn_names(mod):
    """{MOD_<SCENE>_SPAWN_<NAME>: its number} of src/mod_scene_names.h (the mod's scenes' named spawns)"""
    path = Path(mod) / scenekit.MOD_SCENE_NAMES
    if not path.exists():
        return {}
    return {n: int(v) for n, v in re.findall(r"^#define (MOD_\w+_SPAWN_\w+) (\d+)", path.read_text(), re.M)}


def warp_errors(entrance, entr, spawns, way_back, names=None):
    """What's wrong with a warp's ENTRANCE(scene, spawn): its spawn a number, or a scene of the mod's named spawn
    (MOD_<SCENE>_SPAWN_<NAME>, `names`: src/mod_scene_names.h, which z_mod_song.c includes)"""
    m = re.fullmatch(r"ENTRANCE\((\w+), (\d+|MOD_\w+)\)", entrance)
    if not m:
        return [f"a warp's entrance {entrance!r}: write it ENTRANCE(scene, spawn)"]
    if m.group(1) not in entr:
        return [f"ENTRANCE({m.group(1)}, ...): no ENTR_SCENE_{m.group(1)} (include/z64scene.h, src/mod_scenes.def)"]
    out = []
    spawn = m.group(2)
    if not spawn.isdigit():
        number = (names or {}).get(spawn)
        if number is None or not spawn.startswith(f"{m.group(1)}_SPAWN_"):
            return [f"ENTRANCE({m.group(1)}, {spawn}): not one of {m.group(1)}'s named spawns "
                    f"({scenekit.MOD_SCENE_NAMES}: {m.group(1)}_SPAWN_<NAME>)"]
        spawn = number
    have = spawns.get(entr[m.group(1)], (None, 0))[1]
    if not 0 <= int(spawn) < have:
        out.append(f"ENTRANCE({m.group(1)}, {m.group(2)}): that scene has {have} spawns")
    if m.group(1) in way_back:
        out.append(f"ENTRANCE({m.group(1)}, ...): that scene's way out is the way back (WAY_BACK), the respawn data "
                   "only a door marking it writes (tools/check_scenes.py): a song can't lead into it")
    return out


def module_errors(fn, modules, song_c):
    """What's wrong with a module song's onSong"""
    if fn not in modules:
        return [f"its onSong {fn} isn't a function of a module (void {fn}(PlayState* play), src/code/z_mod_*.c)"]
    header = "mod_" + modules[fn][len("z_mod_"):-len(".c")] + ".h"
    if modules[fn] != "z_mod_song.c" and f'#include "{header}"' not in song_c:
        return [f"its onSong {fn} is {modules[fn]}'s: src/code/z_mod_song.c includes {header} for it"]
    return []


def check(mod, decomp, path=None, extra_places=(), extra_modules=None, song_c=None, taught=None, messages=None,
          readme=None, sources=None):
    """The errors of src/mod_songs.def (or `path`), and its lines. tools/kit.py checks a line before it's written: the
    place flags and module functions it's about to add (keep rows; {function: its module's file}), and the songs'
    registry as it will be. `taught` (the songs with a teaching text, else read from src/mod_song.h), `messages` (the
    mod's message file), `readme` (its text) and `sources` ({file: text} where a song may be taught, else src/'s) stand
    in for the mod's own"""
    mod, decomp = Path(mod), Path(decomp)
    path = Path(path) if path else mod / "src/mod_songs.def"
    lines, errors = song_lines(path)
    name = path.name
    games = game_songs(decomp)
    played_on = instruments(decomp)
    keep, places = keep_places(mod)
    keep |= set(extra_places)
    places.update({p: "keep" for p in extra_places})
    entr = scenekit.entrance_scenes(decomp)
    spawns = scenekit.entrance_spawns(decomp)
    way_back = way_back_scenes(mod)
    names = spawn_names(mod)
    modules = module_functions(mod, extra_modules)
    song_c = song_c if song_c is not None else (mod / "src/code/z_mod_song.c").read_text()
    seen = {}
    if len(lines) > SONGS_MAX:
        errors.append(f"{name}: {len(lines)} songs, past the {SONGS_MAX} the kit's note keeps (MOD_SONG_MAX)")
    for number, line in lines:
        where = f"{name}:{number}"

        def err(text):
            errors.append(f"{where}: {text}")

        song = line["song"]
        if not re.fullmatch(r"MOD_SONG_[A-Z0-9_]+", song):
            err(f"{song}: a song's name is MOD_SONG_<NAME>")
        if song in seen:
            err(f"{song} is line {seen[song]}'s name too: one line each")
        seen.setdefault(song, number)
        if not re.fullmatch(r'"[^"\\]*"', line["title"]):
            err(f"its title {line['title']} isn't a string")
        if line["instrument"] != OCARINA and line["instrument"] not in played_on:
            err(f"its instrument {line['instrument']} isn't {OCARINA} (Link's own ocarina) or one of the game's "
                "OCARINA_INSTRUMENT_* but OFF (include/z64ocarina.h)")
        m = re.fullmatch(r'"([^"]*)"', line["notes"])
        notes = m.group(1) if m else None
        if notes is None:
            err(f"its notes {line['notes']} aren't a string of the buttons (A v > < ^)")
        elif any(c not in BUTTONS for c in notes):
            err(f"its notes \"{notes}\": only A v > < ^ (A, C-Down, C-Right, C-Left, C-Up)")
        elif not NOTES_MIN <= len(notes) <= NOTES_MAX:
            err(f"its notes \"{notes}\" are {len(notes)}: {NOTES_MIN} to {NOTES_MAX} (free play keeps the last eight)")
        else:
            for game, theirs, how in clashes(notes, games):
                if how == "same" and game.startswith(WALL):
                    title = OOT_WALL_TITLES[game[len(WALL):]]
                    if line["title"] == f'"{title}"' and line["instrument"] == OCARINA:
                        continue  # That song of Ocarina of Time's itself: the same tune, meaning the same thing
                    err(f"its notes \"{notes}\" are {game}'s: only a line titled \"{title}\" played on {OCARINA} may "
                        "be that song (the same tune meaning the same thing)")
                elif how == "same":
                    err(f"its notes \"{notes}\" are {game}'s")
                elif how == "inside":
                    err(f"its notes \"{notes}\" are inside {game}'s, \"{theirs}\": it would be heard first, and the "
                        "game's never")
                else:
                    err(f"its notes \"{notes}\" have {game}'s, \"{theirs}\", inside them: the game's would be heard "
                        "first, and this never")
            line["letters"] = notes
        learned = line["learned"]
        if learned != "MODSONG_KNOWN":
            if learned not in places:
                err(f"its learned flag {learned} isn't a place flag of tools/mod_flags.py (or MODSONG_KNOWN)")
            elif learned not in keep:
                err(f"its learned flag {learned} is a {places[learned]} row: a song stays learned (a keep row)")
        if line["fight"] not in FIGHT_RULES:
            err(f"its fight rule {line['fight']} isn't one of {', '.join(FIGHT_RULES)}")
        does = line["does"]
        if does not in DOES:
            err(f"what it does, {does}, isn't one of {', '.join(DOES)}")
        if does == "MODSONG_WARP":
            for e in warp_errors(line["entrance"], entr, spawns, way_back, names):
                err(e)
        elif line["entrance"] != "0":
            err(f"only a warp has an entrance: 0, not {line['entrance']}")
        if does == "MODSONG_MODULE":
            for e in module_errors(line["onSong"], modules, song_c):
                err(e)
        elif line["onSong"] != "NULL":
            err(f"only a module song has an onSong: NULL, not {line['onSong']}")
    # Untaught lines (no teaching text): never taught by a call or a talk's line, and their notes never told
    if taught is None:
        taught = taught_songs((mod / "src/mod_song.h").read_text())
    untaught = [(n, line) for n, line in lines if line["learned"] != "MODSONG_KNOWN" and line["song"] not in taught]
    if untaught:
        sites = teach_sites(sources if sources is not None else src_sources(mod))
        shown = message_texts(messages if messages is not None else mod / "assets/text/mod_message_data.h")
        if readme is None and (mod / "README.md").exists():
            readme = (mod / "README.md").read_text()
        for number, line in untaught:
            for where, song in sites:
                if song == line["song"]:
                    errors.append(f"{name}:{number}: {song} is untaught (no MOD_SONG_TEXT_ in mod_song.h: new-song "
                                  f"--untaught), but {where} teaches it: it has no text to show (ModSong_Recall learns "
                                  "it, from the story that gives it)")
            if "letters" in line:
                errors.extend(f"{name}:{number}: {e}" for e in never_told_errors(line["song"], line["letters"], shown,
                                                                                  readme))
    # Against each other: no line's notes inside another's of the same instrument (the shorter is heard first; a line
    # on another instrument is heard only in its own free play)
    checked = [(n, line) for n, line in lines if "letters" in line]
    for i, (n1, a) in enumerate(checked):
        for n2, b in checked[i + 1:]:
            if a["instrument"] != b["instrument"]:
                continue
            if a["letters"] == b["letters"]:
                errors.append(f"{name}:{n2}: {b['song']}'s notes are {a['song']}'s (line {n1})")
            elif a["letters"] in b["letters"] or b["letters"] in a["letters"]:
                short, long_ = (a, b) if len(a["letters"]) < len(b["letters"]) else (b, a)
                errors.append(f"{name}:{n2}: {short['song']}'s notes \"{short['letters']}\" are inside "
                              f"{long_['song']}'s \"{long_['letters']}\": the shorter would always be heard first")
    return errors, lines


def queries(mod, song_c):
    """{s32 query(struct PlayState* play): its header} declared in a src/mod_*.h that z_mod_song.c (`song_c`) includes:
    what a game song's line may ask as its `when`"""
    out = {}
    for h in sorted(Path(mod).glob("src/mod_*.h")):
        if f'#include "{h.name}"' in song_c or h.name == "mod_song.h":
            for fn in re.findall(r"^s32 (Mod\w+)\(struct PlayState\* play\);", h.read_text(), re.M):
                out[fn] = h.name
    return out


def mod_texts(mod):
    """The mod's text defines (new-text's MOD_<FEATURE>_TEXT_<NAME>, a message of the mod's range) in src/"""
    out = set()
    for h in Path(mod).rglob("src/**/*.h"):
        out.update(re.findall(r"^#define (MOD_\w+_TEXT_\w+) 0x3[Ee][0-9A-Fa-f]{2}\b", h.read_text(), re.M))
    return out


def check_game(mod, decomp, path=None, extra_modules=None, extra_queries=(), extra_texts=(), song_c=None):
    """The errors of src/mod_game_songs.def (or `path`), and its lines. tools/kit.py checks a line before it's written:
    the module functions, queries and texts it's about to add, and the songs' registry as it will be"""
    mod, decomp = Path(mod), Path(decomp)
    path = Path(path) if path else mod / "src/mod_game_songs.def"
    lines, errors = song_lines(path, "MOD_GAME_SONG", GAME_FIELDS)
    name = path.name
    games = set(game_songs(decomp))
    scenes = scenekit.scenes(decomp, mod=True)
    entr = scenekit.entrance_scenes(decomp)
    spawns = scenekit.entrance_spawns(decomp)
    way_back = way_back_scenes(mod)
    names = spawn_names(mod)
    modules = module_functions(mod, extra_modules)
    song_c = song_c if song_c is not None else (mod / "src/code/z_mod_song.c").read_text()
    asks = queries(mod, song_c)
    asks.update({q: "(new)" for q in extra_queries})
    texts = mod_texts(mod) | set(extra_texts)
    seen, before = {}, []
    for number, line in lines:
        where = f"{name}:{number}"

        def err(text):
            errors.append(f"{where}: {text}")

        ident = line["name"]
        if not re.fullmatch(r"MOD_GAME_SONG_[A-Z0-9_]+", ident):
            err(f"{ident}: a line's name is MOD_GAME_SONG_<NAME>")
        if ident in seen:
            err(f"{ident} is line {seen[ident]}'s name too: one line each")
        seen.setdefault(ident, number)
        song = line["song"]
        if song not in FREE_PLAY:
            err(f"its song {song} isn't one Link plays in free play ({', '.join(s[len('OCARINA_SONG_'):] for s in FREE_PLAY)}"
                "): the scarecrow's and the wall's the game writes as it runs, and free play never hears the rest")
        elif song not in games:
            err(f"its song {song} isn't in the game's table (gOcarinaSongButtons)")
        scene = line["scene"]
        if scene != ANY_SCENE and scene not in scenes:
            err(f"its scene {scene} isn't one of the game's (SCENE_*), the mod's own (SCENE_MOD_*) or {ANY_SCENE}")
        when = line["when"]
        if when != "NULL" and when not in asks:
            err(f"its when {when} isn't NULL or a query, s32 {when}(struct PlayState* play), declared in a "
                "src/mod_<module>.h that src/code/z_mod_song.c includes")
        does = line["does"]
        if does not in GAME_DOES:
            err(f"what it does, {does}, isn't one of {', '.join(GAME_DOES)}")
        if does == "MODSONG_REFUSE":
            if line["text"] != "0" and line["text"] not in texts:
                err(f"its text {line['text']} isn't 0 (the game's own box) or a text of the mod's (MOD_*_TEXT_*, "
                    "tools/kit.py new-text)")
        elif line["text"] != "0":
            err(f"only a refusal has a text: 0, not {line['text']}")
        if does == "MODSONG_WARP":
            for e in warp_errors(line["entrance"], entr, spawns, way_back, names):
                err(e)
        elif line["entrance"] != "0":
            err(f"only a warp has an entrance: 0, not {line['entrance']}")
        if does == "MODSONG_MODULE":
            for e in module_errors(line["onSong"], modules, song_c):
                err(e)
        elif line["onSong"] != "NULL":
            err(f"only a module song has an onSong: NULL, not {line['onSong']}")
        if line["fight"] not in FIGHT_RULES:
            err(f"its fight rule {line['fight']} isn't one of {', '.join(FIGHT_RULES)}")
        # Hidden: an earlier line for the same song, here or anywhere, that always holds (no `when`)
        for n, other in before:
            if other["song"] == song and other["when"] == "NULL" and other["scene"] in (scene, ANY_SCENE):
                err(f"{other['name']} (line {n}) always takes {song} {'everywhere' if other['scene'] == ANY_SCENE else 'there'} "
                    "first: this line is never asked (put it above, or give that one a `when`)")
                break
        before.append((number, line))
    return errors, lines


def main():
    if len(sys.argv) not in (3, 4, 5):
        sys.exit(__doc__)
    errors, lines = check(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) >= 4 else None)
    for e in errors:
        print(f"error: the ocarina songs: {e}", file=sys.stderr)
    game_errors, game_lines = check_game(sys.argv[1], sys.argv[2], sys.argv[4] if len(sys.argv) == 5 else None)
    for e in game_errors:
        print(f"error: the songs of the game's taken: {e}", file=sys.stderr)
    if errors or game_errors:
        sys.exit(1)
    print(f"== {len(lines)} song(s) of the mod's, each heard only as itself (none a game's song or another's, inside "
          f"or out, but a wall song of Ocarina of Time's as itself), its flag kept, its warp or module real, an "
          f"untaught one never taught nor its notes told; {len(game_lines)} line(s) taking a song of the game's, "
          "each a free-play song, its scene, query, text, warp or module real, none hidden")


if __name__ == "__main__":
    main()
