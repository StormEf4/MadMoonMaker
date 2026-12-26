"""
Ocarina songs of the mod's own (new-song, list ocarina).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# Ocarina songs of the mod's own (src/mod_songs.def, src/mod_song.h, src/code/z_mod_song.c): new-song, list ocarina


SONGS = MOD / "src/mod_songs.def"
SONG_HEADER = MOD / "src/mod_song.h"
SONG_C = MOD / "src/code/z_mod_song.c"
SONG_FIRST, SONG_MAX = 0x40, 32  # MOD_SONG_FIRST and MOD_SONG_MAX (mod_song.h)
# A line's notes are the buttons' letters: each one's glyph in a text box (the font's, assets/text/charmap.txt) and its
# name in words
SONG_BUTTONS = {"A": ("[A]", "A"), "v": ("[C-Down]", "C-Down"), ">": ("[C-Right]", "C-Right"),
                "<": ("[C-Left]", "C-Left"), "^": ("[C-Up]", "C-Up")}
SONG_DOES = {"note": "MODSONG_NOTE", "warp": "MODSONG_WARP", "module": "MODSONG_MODULE"}
SONG_OCARINA = "MODSONG_OCARINA"  # A line's instrument: Link's own ocarina (any other is an OCARINA_INSTRUMENT_*)


def song_tools():
    """tools/check_songs.py and tools/scenekit.py, which read the songs, the game's songs and the scenes"""
    sys.path.insert(0, str(MOD / "tools"))
    import check_songs  # noqa: E402
    import scenekit  # noqa: E402

    return check_songs, scenekit


def song_notes(given):
    """--notes as a line writes them (A v > < ^): those letters, or the buttons' names, comma-separated"""
    if "," in given:
        names = {name.lower(): letter for letter, (_, name) in SONG_BUTTONS.items()}
        try:
            notes = "".join(names[word.strip().lower()] for word in given.split(","))
        except KeyError:
            die(f"--notes {given!r}: the buttons are {', '.join(n for _, n in SONG_BUTTONS.values())}")
    else:
        notes = given.replace(" ", "")
    if any(c not in SONG_BUTTONS for c in notes) or not 5 <= len(notes) <= 8:
        die(f"--notes {given!r}: 5 to 8 of A v > < ^ (A, C-Down, C-Right, C-Left, C-Up), or their names, "
            "comma-separated")
    return notes


def song_instrument(given, check_songs, decomp):
    """--instrument as a line writes it: MODSONG_OCARINA (none given, or "ocarina"), or an OCARINA_INSTRUMENT_* by its
    name with or without the prefix (deku_trumpet)"""
    if not given or given.lower() == "ocarina":
        return SONG_OCARINA
    name = given.upper()
    if not name.startswith("OCARINA_INSTRUMENT_"):
        name = "OCARINA_INSTRUMENT_" + name
    have = check_songs.instruments(decomp)
    if name not in have:
        die(f"--instrument {given}: ocarina, or one of the game's instruments (include/z64ocarina.h): "
            + ", ".join(sorted(n[len("OCARINA_INSTRUMENT_"):].lower() for n in have)))
    return name


def song_text(text_id, define, title, notes, about, instrument=SONG_OCARINA):
    """The song's teaching text, a message of the mod's: its name, and its notes in the buttons' glyphs"""
    glyphs = " ".join(SONG_BUTTONS[n][0] for n in notes)
    play_it = "Play it on your ocarina like this:" if instrument == SONG_OCARINA else "Play it like this:"
    return (f"\n// {about}: {define} (src/mod_song.h), the text its teacher shows as the melody plays\n"
            f"DEFINE_MESSAGE(0x{text_id:04X}, 0x00, 0x00,\n"
            f"MSG(\n"
            f"HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)\n"
            f"\"This is the \" COLOR_RED \"{title}\" COLOR_DEFAULT \".\\n{play_it}\\n\\n"
            f"{glyphs}\"\n"
            f")\n)\n")


def song_place_row(changes, flag, title, untaught=False):
    """The song's learned flag, a keep row of the save-flag registry's PLACES (the first free kept bit): set by its
    teacher's text (ModSong_Teach), or for an untaught song by the story that gives it (ModSong_Recall)"""
    sys.path.insert(0, str(MOD / "tools"))
    import mod_flags  # noqa: E402

    path = MOD / "tools/mod_flags.py"
    text = changes.read(path)
    if f'"{flag}"' in text:
        die(f"{flag} is already a row of tools/mod_flags.py")
    free = mod_flags.free_places(mod_flags.PLACES, mod_flags.KEEP)
    if not free:
        die("the save-flag registry has no kept place flag left (mod_save.h's placeFlags): a new field in modSave "
            "first, or --known")
    m = re.search(r"^PLACES = \[\n(.*?)^\]\n", text, re.S | re.M)
    if not m:
        die("can't find the place flags (PLACES = [ ... ]) in tools/mod_flags.py")
    how = "ModSong_Recall" if untaught else "ModSong_Teach"
    row = (f'    place("{flag}", {free[0]}, KEEP, "song",\n'
           f'          "{title}: learned ({how}), kept for good as the game keeps its own songs"),\n')
    at = m.end() - len("]\n")
    changes.write(path, text[:at] + row + text[at:])


def new_song(args):
    require_saved(args.decomp)
    check_songs, scenekit = song_tools()
    name = args.name.upper()
    if name.startswith("MOD_SONG_"):
        name = name[len("MOD_SONG_"):]
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
        die(f"{args.name}: a song's name is upper case (TRIAL_AIR)")
    song, does = f"MOD_SONG_{name}", args.does
    title = args.title or name.replace("_", " ").title()
    about = args.about or title
    notes = song_notes(args.notes)
    instrument = song_instrument(args.instrument, check_songs, args.decomp)
    sequences = charmap(args.decomp)
    if check_font(title, sequences):
        die(f"--title {title!r}: only the game's font's characters (straight quotes, three dots...)")
    lines, errors = check_songs.song_lines(SONGS)
    if errors:
        die("; ".join(errors))
    if any(line["song"] == song for _, line in lines):
        die(f"{song} already has a line in src/mod_songs.def")
    if len(lines) >= SONG_MAX:
        die(f"src/mod_songs.def has its {SONG_MAX} songs (MOD_SONG_MAX: the kit's note keeps a bit each)")
    song_id = SONG_FIRST + len(lines)
    if args.to and does != "warp":
        die("--to is a warp's (--does warp)")
    if args.module and does != "module":
        die("--module is a module song's (--does module)")
    teacher = args.teacher
    if args.untaught and (teacher or args.known):
        die(f"--untaught with --{'teacher' if teacher else 'known'}: an untaught song is learned from Link's own story "
            "(ModSong_Recall), never taught by a text nor known from the start")
    learning = "known" if args.known else "untaught" if args.untaught else "taught"
    if teacher:
        if not re.fullmatch(r"[A-Z][a-z0-9]*(_[A-Z][A-Za-z0-9]*)+", teacher):
            die(f"--teacher {teacher}: an actor's name is like the game's, Prefix_Name (En_Foo)")
        if (MOD / "src/overlays/actors" / f"ovl_{teacher}").exists() or \
                re.search(rf"\bACTOR_{teacher.upper()}\b", (args.decomp / ACTOR_TABLE).read_text()):
            die(f"--teacher {teacher} already exists")
        if not free_slots(args.decomp):
            die("the actor table has no free slot left for its teacher")
    flag = "MODSONG_KNOWN" if args.known else f"MOD_PLACE_FLAG_SONG_{name}"
    entrance, on_song, module = "0", "NULL", None
    if does == "warp":
        entrance = entrance_arg(args.to, scenekit, args.decomp, named=True)
    if does == "module":
        module = args.module or name.lower()
        if not re.fullmatch(r"[a-z][a-z0-9_]*", module):
            die(f"--module {module}: a module's name is lower case, like the others (joy, npc_kills)")
        on_song = f"Mod{pascal(module)}_OnSong{pascal(name)}"
    can = ability_flags(args.can)
    if does == "warp" and "MOD_CAN_TRAVEL" not in can:
        # A warp takes Link to another scene: what the boss kit reasons over (a fight's rules, Link leaving it)
        can = "MOD_CAN_TRAVEL" if can == "0" else f"{can} | MOD_CAN_TRAVEL"
    changes = Changes()

    # Its line, at the end (its place is its id), checked as tools/check_songs.py checks the registry
    define = f"MOD_SONG_TEXT_{name}"
    values = {"ABOUT": about, "TITLE": title, "NOTES": notes, "SONG": song, "LEARNED": flag,
              "NOTES_WORDS": ", ".join(SONG_BUTTONS[n][1] for n in notes), "FIGHT": fight_rule(args.fight),
              "CAN": can, "DOES": SONG_DOES[does], "ENTRANCE": entrance, "ON_SONG": on_song, "INSTRUMENT": instrument,
              "TEXT": define}
    text = changes.read(SONGS)
    if "\n// clang-format on" not in text:
        die("can't find the end of src/mod_songs.def's lines")
    at = text.rindex("\n// clang-format on")
    text = text[:at].rstrip("\n") + "\n\n" + render("song_line.def.in", values, does, (learning,)) + text[at:]
    song_c = changes.read(SONG_C)
    if module and f'#include "mod_{module}.h"' not in song_c:
        song_c = insert_after_last(song_c, r'^#include "mod_\w+\.h"', f'#include "mod_{module}.h"\n',
                                   "its module's include in z_mod_song.c")
        changes.write(SONG_C, song_c)
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / "mod_songs.def"
        scratch.write_text(text)
        taught = check_songs.taught_songs(SONG_HEADER.read_text()) | ({song} if learning == "taught" else set())
        errors, _ = check_songs.check(MOD, args.decomp, scratch, extra_places=[] if args.known else [flag],
                                      extra_modules={on_song: f"z_mod_{module}.c"} if module else None, song_c=song_c,
                                      taught=taught)
    if errors:
        die("the line doesn't pass tools/check_songs.py:\n  " + "\n  ".join(errors))
    changes.write(SONGS, text)
    if not args.known:
        song_place_row(changes, flag, title, untaught=args.untaught)

    # Its teaching text: its name and its notes in the buttons' glyphs, and its define with the songs' (an untaught
    # song has none: nothing in the game tells its notes, which is what tools/check_songs.py reads as untaught)
    if not args.untaught:
        data = MOD / "assets/text/mod_message_data.h"
        data_text = changes.read(data)
        used = {int(m, 16) for m in re.findall(r"DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)", data_text)}
        free = [i for i in TEXT_IDS if i not in used]
        if not free:
            die("the mod's text ids, 0x3E00-0x3EFF, are all taken")
        changes.write(data, add_message(data_text, song_text(free[0], define, title, notes, about, instrument)))
        header = changes.read(SONG_HEADER)
        line = f"#define {define} 0x{free[0]:04X} // {title}: its notes in the buttons' glyphs\n"
        if re.search(r"^#define MOD_SONG_TEXT_\w+ 0x3[Ee][0-9A-Fa-f]{2}\b", header, re.M):
            header = insert_after_last(header, r"^#define MOD_SONG_TEXT_\w+ 0x3[Ee][0-9A-Fa-f]{2}\b", line,
                                       "its define")
        else:
            at = header.rindex("#endif")
            header = (header[:at] + "// The songs' teaching texts (assets/text/mod_message_data.h), written by "
                      "tools/kit.py new-song\n" + line + "\n" + header[at:])
        changes.write(SONG_HEADER, header)

    # A module song's function, in its module (made if it's new)
    if module:
        if not (MOD / f"src/code/z_mod_{module}.c").exists():
            module_changes(changes, module, f"{about}, the song")
        c_path, h_path = MOD / f"src/code/z_mod_{module}.c", MOD / f"src/mod_{module}.h"
        stub = (f"\n/**\n * {title} was played (its line in mod_songs.def): once Link is free of the ocarina, and time "
                f"moves\n */\nvoid {on_song}(PlayState* play) {{\n}}\n")
        changes.write(c_path, changes.read(c_path) + stub)
        h_text = changes.read(h_path)
        proto = (f"// The songs' registry (z_mod_song.c): {title} was played, Link free and time moving (its line in\n"
                 f"// mod_songs.def)\nvoid {on_song}(struct PlayState* play);\n\n")
        at = h_text.rindex("#endif")
        changes.write(h_path, h_text[:at] + proto + h_text[at:])

    print(f"new-song: {song}, id 0x{song_id:02X} (place {song_id - SONG_FIRST}), notes {notes} "
          f"({values['NOTES_WORDS']}), {does}" + ("" if args.known else f", learned flag {flag}") +
          (", untaught (ModSong_Recall; no teaching text)" if args.untaught else "") +
          ("" if instrument == SONG_OCARINA else f", played on {instrument} (its free play: ModSong_OpenFreePlay)"))
    changes.apply()
    if not args.known:
        print("  " + run_tool(MOD / "tools/mod_flags.py", MOD / "src/mod_flags.h"))

    # Its teacher: an actor's every line as new-actor writes them for the plainest kind (its table line, traits row,
    # budget and spec), then its files from the teacher's own template, a person (ACTORCAT_NPC)
    if teacher:
        teacher_about = f"{title}'s teacher: talked to, it teaches the song"
        # (Its entry in the player's manual is the song's: the song's names it)
        out = run_tool(MOD / "tools/kit.py", "new-actor", teacher, "--kind", "prop", "--about", teacher_about,
                       "--manual-by-kit", "part", "--decomp", args.decomp)
        print(out.split("Left to do by hand:")[0].rstrip().replace(" (prop) in slot", " in slot"))
        values = actor_values(teacher, f"ACTOR_{teacher.upper()}", "npc", teacher_about, "MODINPUT_OWNER_NONE")
        values.update({"SONG": song, "SONG_TEXT": define, "SONG_TITLE": title})
        ovl = MOD / "src/overlays/actors" / f"ovl_{teacher}"
        (ovl / f"{values['FILE']}.c").write_text(render("song_teacher.c.in", values))
        (ovl / f"{values['FILE']}.h").write_text(render("song_teacher.h.in", values))
        print(f"  its files from tools/templates/song_teacher.c.in: a person who teaches {song}")

    steps = [f"Read its line in src/mod_songs.def: its fight rule ({fight_rule(args.fight)}: songs work in boss fights, "
             "the user's decision, unless one would break a fight) and its ability flags.",
             f"Teach it: talk to its teacher, or from an actor of your own call ModSong_Teach(play, {song}) as its "
             f"talk begins, its text {define} (the notes in the buttons' glyphs: look at it in the game)."]
    if args.untaught:
        steps[1] = (f"Let Link remember it: from the actor whose story gives it, ModSong_Recall(play, {song}) once "
                    "that story has played out (nothing shown, safe to call again). No text, README line or pause "
                    "screen tells its notes (tools/check_songs.py refuses a message or README line that spells them), "
                    f"so the player works them out by ear: the story may hum it (ModSong_Hum(play, {song})).")
    if teacher:
        steps[1] = (f"Place its teacher once scripts/check.sh (or scripts/setup.sh) has copied it into the decomp: "
                    f"tools/kit.py new-place add SCENE_X --room N --actor ACTOR_{teacher.upper()} --pos x,y,z --rot "
                    f"0,y,0; its model from a generator in tools/ (a stand-in flame until then).")
    if does == "note":
        steps.append(f"Listen for it: ModNote_Song({song}) from an event's update (taken once), a trigger's "
                     "MOD_TRIGGER_SONG, or a boss's MODBOSS_ENC_SONG line.")
    elif does == "warp":
        steps.append(f"It takes Link to {entrance} with the game's warp fade, wherever the Song of Soaring works. Into "
                     "a scene of another game's, the play test has its step without that game's ROM too "
                     "(Step(..., without=(...))).")
    else:
        steps.append(f"Write {on_song} (z_mod_{module}.c): it runs once, when Link is free of the ocarina and time "
                     "moves.")
    steps.append("Run scripts/check.sh (tools/check_songs.py: never a song of the game's or another's, inside or out), "
                 "and add it to the README" + (" (its name, never its notes)" if args.untaught else "") + " and "
                 "docs/how-it-works.md. Each line costs about 32 bytes of the code segment: read check.sh's \"code "
                 "segment\" line (the measured budget), and measure again only if its warning shows.")
    next_steps(steps)


def list_ocarina(args):
    check_songs, _ = song_tools()
    if "\n// clang-format on" not in SONGS.read_text():
        die("found no end of the lines in src/mod_songs.def: has its format changed? (tools/kit.py list reads it)")
    lines, errors = check_songs.song_lines(SONGS)
    if errors:
        die("; ".join(errors))
    print(f"The mod's songs, src/mod_songs.def ({len(lines)} of {SONG_MAX}; a line's place is its id from "
          f"0x{SONG_FIRST:02X}, what lastPlayedSong holds when it's played: append only):")
    rows = []
    for i, (_, line) in enumerate(lines):
        notes = line["notes"].strip('"')
        does = line["does"].replace("MODSONG_", "").lower()
        what = {"warp": line["entrance"], "module": line["onSong"]}.get(does, "a listener takes it")
        on = "ocarina" if line["instrument"] == SONG_OCARINA else \
            line["instrument"].replace("OCARINA_INSTRUMENT_", "").lower()
        rows.append((f"0x{SONG_FIRST + i:02X}", line["song"], notes, on, line["learned"],
                     line["fight"].replace("MOD_FIGHT_", "").lower(), f"{does}: {what}"))
    table(rows or [("(none)", "")])
    print(f"Next id: 0x{SONG_FIRST + len(lines):02X}; tools/kit.py new-song takes it. The game's 24 songs are its own "
          "(tools/check_songs.py reads their notes from the decomp)")


# ---------------------------------------------------------------------------------------------------------------------
# Songs of the game's taken in one place (src/mod_game_songs.def, mod_song.h): new-game-song, list game-songs

GAME_SONGS = MOD / "src/mod_game_songs.def"
GAME_SONG_DOES = {"note": "MODSONG_NOTE", "warp": "MODSONG_WARP", "module": "MODSONG_MODULE",
                  "refuse": "MODSONG_REFUSE"}


def game_song_arg(given, check_songs):
    """--song as a line writes it: an OCARINA_SONG_* Link plays in free play, by its name with or without the prefix"""
    name = given.upper()
    if not name.startswith("OCARINA_SONG_"):
        name = "OCARINA_SONG_" + name
    if name not in check_songs.FREE_PLAY:
        die(f"--song {given}: one of the songs Link plays in free play: "
            + ", ".join(n[len("OCARINA_SONG_"):].lower() for n in check_songs.FREE_PLAY))
    return name


def new_game_song(args):
    require_saved(args.decomp)
    check_songs, scenekit = song_tools()
    name = args.name.upper()
    if name.startswith("MOD_GAME_SONG_"):
        name = name[len("MOD_GAME_SONG_"):]
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
        die(f"{args.name}: a line's name is upper case (TRIAL_TIME)")
    ident, does = f"MOD_GAME_SONG_{name}", args.does
    song = game_song_arg(args.song, check_songs)
    scene = "MODSONG_ANY_SCENE" if args.scene.lower() == "any" else args.scene.upper()
    if scene != "MODSONG_ANY_SCENE":
        if not scene.startswith("SCENE_"):
            scene = "SCENE_" + scene
        if scene not in scenekit.scenes(args.decomp, mod=True):
            die(f"--scene {args.scene}: one of the game's scenes (SCENE_*), one of the mod's own (SCENE_MOD_*), or any")
    lines, errors = check_songs.song_lines(GAME_SONGS, "MOD_GAME_SONG", check_songs.GAME_FIELDS)
    if errors:
        die("; ".join(errors))
    if any(line["name"] == ident for _, line in lines):
        die(f"{ident} already has a line in src/mod_game_songs.def")
    if args.to and does != "warp":
        die("--to is a warp's (--does warp)")
    if args.module and does != "module":
        die("--module is a module song's (--does module)")
    if args.say and does != "refuse":
        die("--say is a refusal's (--does refuse): the box shown in the game's own's place")
    if (args.tatl or args.text_from or args.text_to) and not args.say:
        die("--tatl, --text-from and --text-to are --say's (its box Tatl's, its id in a part's band)")
    entrance, on_song, module, text = "0", "NULL", None, "0"
    if does == "warp":
        entrance = entrance_arg(args.to, scenekit, args.decomp, named=True)
    if does == "module":
        module = args.module or name.lower()
        if not re.fullmatch(r"[a-z][a-z0-9_]*", module):
            die(f"--module {module}: a module's name is lower case, like the others (joy, npc_kills)")
        on_song = f"Mod{pascal(module)}_OnGameSong{pascal(name)}"
    when = args.when or "NULL"
    about = args.about or name.replace("_", " ").capitalize()
    changes = Changes()
    if args.say:
        text = f"MOD_GAME_SONG_TEXT_{name}"
        band = None
        if args.text_from or args.text_to:
            band = text_band(int(args.text_from, 0) if args.text_from else None,
                             int(args.text_to, 0) if args.text_to else None)
        text_changes(changes, args.decomp, text, args.say, SONG_HEADER, tatl=args.tatl, wrap=0,
                     about=f"{about}, refused" + (" (Tatl)" if args.tatl else ""), band=band)
    # Its `when`: a module's query, its header (the src/mod_<module>.h declaring it) included by z_mod_song.c
    when_header = None
    if when != "NULL":
        for h in sorted((MOD / "src").glob("mod_*.h")):
            if re.search(rf"^s32 {re.escape(when)}\(struct PlayState\* play\);", changes.read(h), re.M):
                when_header = h.name
                break
        if when_header is None:
            die(f"--when {when}: no src/mod_*.h declares it as s32 {when}(struct PlayState* play): declare it in its "
                "module's header first")

    # Its line, at the end (the first that holds wins: one for a scene goes above an ANY_SCENE one of the same song,
    # by hand), checked as tools/check_songs.py checks them
    words = {"MODSONG_ANY_SCENE": "anywhere"}.get(scene, f"in {scene}")
    values = {"ABOUT": about, "NAME": ident, "SONG": song, "SCENE": scene, "WHERE": words,
              "WHEN_WORDS": "" if when == "NULL" else f" while {when} holds", "WHEN": when,
              "DOES": GAME_SONG_DOES[does], "TEXT": text, "ENTRANCE": entrance, "ON_SONG": on_song,
              "FIGHT": fight_rule(args.fight)}
    body = changes.read(GAME_SONGS)
    if "\n// clang-format on" not in body:
        die("can't find the end of src/mod_game_songs.def's lines")
    at = body.rindex("\n// clang-format on")
    body = body[:at].rstrip("\n") + "\n\n" + render("game_song_line.def.in", values, does) + body[at:]
    song_c = changes.read(SONG_C)
    for header in ([f"mod_{module}.h"] if module else []) + ([when_header] if when_header else []):
        if f'#include "{header}"' not in song_c and header != "mod_song.h":
            song_c = insert_after_last(song_c, r'^#include "mod_\w+\.h"', f'#include "{header}"\n',
                                       f"{header}'s include in z_mod_song.c")
            changes.write(SONG_C, song_c)
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / "mod_game_songs.def"
        scratch.write_text(body)
        errors, _ = check_songs.check_game(MOD, args.decomp, scratch,
                                           extra_modules={on_song: f"z_mod_{module}.c"} if module else None,
                                           extra_texts=[text] if args.say else [], song_c=song_c)
    if errors:
        die("the line doesn't pass tools/check_songs.py:\n  " + "\n  ".join(errors))
    changes.write(GAME_SONGS, body)

    # A module line's function, in its module (made if it's new)
    if module:
        if not (MOD / f"src/code/z_mod_{module}.c").exists():
            module_changes(changes, module, f"{about}, the song")
        c_path, h_path = MOD / f"src/code/z_mod_{module}.c", MOD / f"src/mod_{module}.h"
        stub = (f"\n/**\n * {song} was played where its line in mod_game_songs.def holds: once Link is free of the "
                f"ocarina, and time\n * moves\n */\nvoid {on_song}(PlayState* play) {{\n}}\n")
        changes.write(c_path, changes.read(c_path) + stub)
        h_text = changes.read(h_path)
        proto = (f"// The songs' registry (z_mod_song.c): {song} played where its line in mod_game_songs.def holds,\n"
                 f"// Link free and time moving\nvoid {on_song}(struct PlayState* play);\n\n")
        at = h_text.rindex("#endif")
        changes.write(h_path, h_text[:at] + proto + h_text[at:])

    print(f"new-game-song: {ident}, {song} {words}" + ("" if when == "NULL" else f" while {when} holds") +
          f", {does}" + (f" ({text})" if args.say else ""))
    changes.apply()
    steps = [f"Read its line in src/mod_game_songs.def: its fight rule ({fight_rule(args.fight)}: songs work in boss "
             "fights, the user's decision, unless one would break a fight). The first line that holds takes the song: "
             "a scene's line goes above an ANY_SCENE one for the same song (move it by hand; check_songs.py refuses a "
             "line hidden by one above)."]
    if does == "note":
        steps.append(f"Listen for it: ModNote_Song({song}) from an event's update (taken once), or a trigger's "
                     "MOD_TRIGGER_SONG: no actor of the game's hears it there any more.")
    elif does == "warp":
        steps.append(f"It takes Link to {entrance} with the game's warp fade, where neither the song's restriction "
                     "nor the Song of Soaring's is raised.")
    elif does == "module":
        steps.append(f"Write {on_song} (z_mod_{module}.c): it runs once, when Link is free of the ocarina and time "
                     "moves.")
    else:
        steps.append("Look at the refusal's box in the game" + (f" ({text}, its lines within the box)" if args.say
                                                                 else " (the game's own)") + ".")
    if when != "NULL":
        steps.append(f"{when} is declared in src/{when_header}, included by src/code/z_mod_song.c: keep it a pure "
                     "question, asked as the message system draws.")
    steps.append("Run scripts/check.sh (tools/check_songs.py, tools/check_abilities.py), and add it to the README and "
                 "docs/how-it-works.md. Each line costs 16 bytes of the code segment.")
    next_steps(steps)


def list_game_songs(args):
    check_songs, _ = song_tools()
    if "\n// clang-format on" not in GAME_SONGS.read_text():
        die("found no end of the lines in src/mod_game_songs.def: has its format changed? (tools/kit.py list reads it)")
    lines, errors = check_songs.song_lines(GAME_SONGS, "MOD_GAME_SONG", check_songs.GAME_FIELDS)
    if errors:
        die("; ".join(errors))
    print(f"Songs of the game's taken, src/mod_game_songs.def ({len(lines)}; the first that holds wins, the game's own "
          "where none does):")
    rows = []
    for _, line in lines:
        does = line["does"].replace("MODSONG_", "").lower()
        what = {"warp": line["entrance"], "module": line["onSong"], "refuse": line["text"]}.get(does, "a listener")
        rows.append((line["name"], line["song"].replace("OCARINA_SONG_", "").lower(),
                     "any scene" if line["scene"] == "MODSONG_ANY_SCENE" else line["scene"],
                     "-" if line["when"] == "NULL" else line["when"], line["fight"].replace("MOD_FIGHT_", "").lower(),
                     f"{does}: {what}"))
    table(rows or [("(none)", "")])
    print("tools/kit.py new-game-song adds one (src/mod_song.h, \"A song of the game's taken\")")


# A line of each kind as new-song writes it, for check.sh (tools/kit.py templates): (does, name, notes, entrance,
# how it's learned: taught by a text, or untaught, from Link's own story)
KIT_SONGS = (("note", "KIT_NOTE", "A^<A^<", "0", "taught"),
             ("warp", "KIT_WARP", "vAvAvA", "ENTRANCE(SOUTH_CLOCK_TOWN, 0)", "untaught"),
             ("module", "KIT_MODULE", "^v^v^v", "0", "taught"))
# A song of the game's taken, a line of each kind as new-game-song writes it: (does, song, scene, when, text, entrance)
KIT_GAME_SONGS = (("note", "OCARINA_SONG_TIME", "SCENE_TOWN", "NULL", "0", "0"),
                  ("warp", "OCARINA_SONG_SUNS", "MODSONG_ANY_SCENE", "ModKitSongs_When", "0",
                   "ENTRANCE(SOUTH_CLOCK_TOWN, 0)"),
                  ("module", "OCARINA_SONG_EPONAS", "SCENE_ICHIBA", "NULL", "0", "0"),
                  ("refuse", "OCARINA_SONG_TIME", "MODSONG_ANY_SCENE", "ModKitSongs_When", "MOD_KIT_SONGS_TEXT_REFUSED",
                   "0"))
# And one on another instrument (its own free play), its notes the note line's: heard only there, never a clash
KIT_SONG_ON = ("note", "KIT_HORN", "A^<A^<", "0", "taught", "OCARINA_INSTRUMENT_DEKU_TRUMPET")


def song_templates(out, decomp):
    """The songs' registry and the ability registry with a line of each kind (tools/templates/song_line.def.in, as
    new-song writes them) in a stand-in mod_songs.def, in out/songs/ beside copies of the files that read it (a file's
    own folder is searched first for what it includes), with stand-ins for what new-song would add (each line's place
    flag, a module song's function), checked as tools/check_songs.py checks the real registry; and a song's teacher
    (tools/templates/song_teacher.c.in). The C files to compile"""
    check_songs, _ = song_tools()
    folder = out / "songs"
    folder.mkdir(parents=True, exist_ok=True)
    lines, places, modules, decls, taught = [], [], {}, [], set()
    for i, (does, name, notes, entrance, learning, *on) in enumerate(KIT_SONGS + (KIT_SONG_ON,)):
        song, flag = f"MOD_SONG_{name}", f"MOD_PLACE_FLAG_SONG_{name}"
        on_song = f"ModKitSongs_OnSong{pascal(name)}" if does == "module" else "NULL"
        values = {"ABOUT": f"A stand-in {does} song", "TITLE": f"Kit {does.title()}", "NOTES": notes, "SONG": song,
                  "LEARNED": flag, "NOTES_WORDS": ", ".join(SONG_BUTTONS[n][1] for n in notes),
                  "FIGHT": "MOD_FIGHT_ALLOWED", "CAN": "MOD_CAN_TRAVEL" if does == "warp" else "0",
                  "DOES": SONG_DOES[does], "ENTRANCE": entrance, "ON_SONG": on_song,
                  "INSTRUMENT": on[0] if on else SONG_OCARINA, "TEXT": f"MOD_SONG_TEXT_{name}"}
        lines.append(render("song_line.def.in", values, does, (learning,)))
        places.append(flag)
        if learning == "taught":
            taught.add(song)
        decls.append(f"#define {flag} {i} // (check.sh's stand-in: new-song gives it a keep row of tools/mod_flags.py)")
        if does == "module":
            modules[on_song] = "z_mod_kit_songs.c"
            decls.append(f"void {on_song}(struct PlayState* play);")
    # Only the stand-in lines, under the registry's own header: never the mod's own songs, whose notes the stand-ins'
    # would clash with (a song's notes are never another's, inside or out) and whose count they'd add to
    text = SONGS.read_text()
    if "// clang-format off\n" not in text or "\n// clang-format on" not in text:
        die("found no lines' start and end in src/mod_songs.def: has its format changed?")
    head, tail = text[:text.index("// clang-format off\n")], text[text.rindex("\n// clang-format on"):]
    (folder / "mod_songs.def").write_text(head + "// clang-format off\n\n" + "\n".join(lines) + tail)
    (folder / "mod_kit_songs.h").write_text("// What tools/kit.py new-song adds for the stand-in lines (tools/kit.py "
                                            "templates, for scripts/check.sh)\nstruct PlayState;\n" +
                                            "\n".join(decls) + "\n")
    (folder / "mod_song.h").write_text(SONG_HEADER.read_text())
    song_c = insert_after_last(SONG_C.read_text(), r'^#include "mod_\w+\.h"', '#include "mod_kit_songs.h"\n',
                               "the stand-ins' include")
    (folder / "z_mod_song.c").write_text(song_c)
    (folder / "z_mod_ability.c").write_text((MOD / "src/code/z_mod_ability.c").read_text())
    errors, _ = check_songs.check(MOD, decomp, folder / "mod_songs.def", extra_places=places, extra_modules=modules,
                                  song_c=song_c, taught=taught)
    if errors:
        die("tools/templates/song_line.def.in's lines don't pass tools/check_songs.py:\n  " + "\n  ".join(errors))
    # A song of the game's taken, a line of each kind (tools/templates/game_song_line.def.in, as new-game-song writes
    # them), under the game songs' own header, checked as tools/check_songs.py checks them and compiled with the
    # registries that include them
    games = []
    for does, song, scene, when, text, entrance in KIT_GAME_SONGS:
        ident = f"MOD_GAME_SONG_KIT_{does.upper()}"
        on_song = f"ModKitSongs_OnGameSong{pascal(does)}" if does == "module" else "NULL"
        values = {"ABOUT": f"A stand-in {does} line", "NAME": ident, "SONG": song, "SCENE": scene,
                  "WHERE": "anywhere" if scene == "MODSONG_ANY_SCENE" else f"in {scene}", "WHEN": when,
                  "WHEN_WORDS": "" if when == "NULL" else f" while {when} holds", "DOES": GAME_SONG_DOES[does],
                  "TEXT": text, "ENTRANCE": entrance, "ON_SONG": on_song, "FIGHT": "MOD_FIGHT_ALLOWED"}
        games.append(render("game_song_line.def.in", values, does))
        if does == "module":
            modules[on_song] = "z_mod_kit_songs.c"
            decls.append(f"void {on_song}(struct PlayState* play);")
    decls.append("s32 ModKitSongs_When(struct PlayState* play);")
    decls.append("#define MOD_KIT_SONGS_TEXT_REFUSED 0x3E00 // (check.sh's stand-in: new-game-song --say's text)")
    text = GAME_SONGS.read_text()
    if "// clang-format off\n" not in text or "\n// clang-format on" not in text:
        die("found no lines' start and end in src/mod_game_songs.def: has its format changed?")
    head, tail = text[:text.index("// clang-format off\n")], text[text.rindex("\n// clang-format on"):]
    (folder / "mod_game_songs.def").write_text(head + "// clang-format off\n\n" + "\n".join(games) + tail)
    errors, _ = check_songs.check_game(MOD, decomp, folder / "mod_game_songs.def", extra_modules=modules,
                                       extra_queries=["ModKitSongs_When"], extra_texts=["MOD_KIT_SONGS_TEXT_REFUSED"],
                                       song_c=song_c)
    if errors:
        die("tools/templates/game_song_line.def.in's lines don't pass tools/check_songs.py:\n  " + "\n  ".join(errors))
    (folder / "mod_kit_songs.h").write_text("// What tools/kit.py new-song and new-game-song add for the stand-in lines "
                                            "(tools/kit.py templates, for scripts/check.sh)\nstruct PlayState;\n" +
                                            "\n".join(decls) + "\n")
    name = "Kit_Song_Teacher"
    values = actor_values(name, "ACTOR_PLAYER", "npc", "a stand-in song teacher", "MODINPUT_OWNER_NONE")
    values.update({"SONG": "MOD_SONG_FIRST", "SONG_TEXT": "0x3E00", "SONG_TITLE": "a stand-in song"})
    ovl = out / f"ovl_{name}"
    ovl.mkdir(parents=True, exist_ok=True)
    (ovl / f"{values['FILE']}.c").write_text(render("song_teacher.c.in", values))
    (ovl / f"{values['FILE']}.h").write_text(render("song_teacher.h.in", values))
    return [folder / "z_mod_song.c", folder / "z_mod_ability.c", ovl / f"{values['FILE']}.c"]


LISTS["ocarina"] = list_ocarina
LISTS["game-songs"] = list_game_songs
