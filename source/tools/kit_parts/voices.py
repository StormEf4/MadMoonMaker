"""
A game person's talk (src/mod_voice.h): new-voice, list voices, and the templates' voice tables; list remakes (the
game's people remade: new-actor --remake, new_actor.py's).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# The voices (src/mod_voices.def, ovl_En_Voice/voices.inc.c, src/mod_voice.h)

VOICES = MOD / "src/mod_voices.def"
VOICE_TABLES = MOD / "src/overlays/actors/ovl_En_Voice/voices.inc.c"
VOICE_HEADER = MOD / "src/mod_voice.h"
VOICE_C = MOD / "src/code/z_mod_voice.c"
VOICE_MARKER = "// (tools/kit.py new-voice: a new table goes above this line)"


def voice_tools():
    """tools/check_voices.py"""
    sys.path.insert(0, str(MOD / "tools"))
    import check_voices  # noqa: E402

    return check_voices


def voice_when(given, changes):
    """--when as a line writes it: NULL, or a query of a module's, s32 Fn(struct PlayState* play), its header included
    by z_mod_voice.c (added if it isn't)"""
    if not given:
        return "NULL"
    for h in sorted((MOD / "src").glob("mod_*.h")):
        if re.search(rf"^s32 {re.escape(given)}\(struct PlayState\* play\);", h.read_text(), re.M):
            text = changes.read(VOICE_C)
            if f'#include "{h.name}"' not in text:
                changes.write(VOICE_C, insert_after_last(text, r'^#include "mod_\w+\.h"', f'#include "{h.name}"\n',
                                                         "its query's include in z_mod_voice.c"))
            return given
    die(f"--when {given}: a query of a module's, s32 {given}(struct PlayState* play), declared in a src/mod_<module>.h")


def voice_table(values, theirs):
    """A voice's table, tools/templates/voice_table.c.in as new-voice writes it"""
    return render("voice_table.c.in", values, "theirs" if theirs else "ends")


def new_voice(args):
    require_saved(args.decomp)
    check_voices = voice_tools()
    name = args.name.upper()
    if name.startswith("MODVOICE_"):
        name = name[len("MODVOICE_"):]
    if not re.fullmatch(r"[A-Z][A-Z0-9]*(_[A-Z0-9]+)*", name) or name in ("NONE", "SPEAKS", "STANDS", "MAX"):
        die(f"{args.name}: a voice's name is upper case (TRIAL_MS), and not one of mod_voice.h's own (NONE, MAX...)")
    lines, errors = check_voices.def_lines(VOICES, "MOD_VOICE", check_voices.VOICE_FIELDS)
    if errors:
        die("; ".join(errors))
    if any(line["name"] == name for _, line in lines):
        die(f"MODVOICE_{name} already has a line in src/mod_voices.def")
    person = args.person.upper()
    if not person.startswith("ACTOR_"):
        person = "ACTOR_" + person
    persons, not_person = check_voices.people(args.decomp, MOD)
    if person not in persons:
        die(f"--for {args.person}: a person of the game's (an ACTOR_* of its actor table, not one of the mod's own, "
            "which talk through ModTalk themselves" + (", and not NOT_PERSON" if person in not_person else "") + ")")
    about = args.about or f"What {person} says"
    changes = Changes()
    when = voice_when(args.when, changes)

    # Its text (new-text's, a plain box), its "said" flag (a cycle place flag)
    text = f"MOD_VOICE_TEXT_{name}_1"
    say = args.say or [f"({about}: its words go here.)"]
    text_changes(changes, args.decomp, text, say, VOICE_HEADER, wrap=0, about=about)
    flag = place_row(changes, f"voice_{name.lower()}", about, "SAID", "said this cycle (its voice's table)")

    # Its table, above the marker in voices.inc.c, and its line at the end of mod_voices.def
    values = {"ABOUT": about, "NAME": name, "PERSON": person, "FLAG": flag, "TEXT": text}
    tables = changes.read(VOICE_TABLES)
    if VOICE_MARKER not in tables:
        die(f"can't find where a new table goes in {rel(VOICE_TABLES)} ({VOICE_MARKER})")
    tables = tables.replace(VOICE_MARKER, voice_table(values, args.then_theirs) + VOICE_MARKER)
    changes.write(VOICE_TABLES, tables)
    defs = changes.read(VOICES)
    line = f"// {about}" + (" (then his own)" if args.then_theirs else "") + f"\nMOD_VOICE({name}, {person}, {when})\n"
    changes.write(VOICES, insert_def_line(defs, line, "its line in src/mod_voices.def"))
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "mod_voices.def").write_text(changes.read(VOICES))
        (Path(tmp) / "voices.inc.c").write_text(changes.read(VOICE_TABLES))
        errors, _, _ = check_voices.check(MOD, args.decomp, Path(tmp) / "mod_voices.def", Path(tmp) / "voices.inc.c")
    if errors:
        die("the voice doesn't pass tools/check_voices.py:\n  " + "\n  ".join(errors))
    print(f"new-voice: MODVOICE_{name}, for {person}" + ("" if when == "NULL" else f" while {when} holds") +
          f", its text {text}, said once a cycle ({flag})" + (", then his own" if args.then_theirs else ""))
    changes.apply()
    print("  " + run_tool(MOD / "tools/mod_flags.py", MOD / "src/mod_flags.h"))
    next_steps([f"Write its words: {text}'s box in assets/text/mod_message_data.h (or new-text more boxes and SAY "
                f"lines), and its table (sVoice{name}Lines in {rel(VOICE_TABLES)}): any of the conversation kit's lines "
                "(src/mod_talk.h), its EVENT only MODVOICE_STEP_THEIRS (Link handed back to him after it).",
                f"It's asked as Link takes {person}'s offer, after the squash's and the reactions' rows (src/mod_voice.h): "
                "a person that offers only a cutscene (textId 0xFFFF) or an item exchange is never taken.",
                "Put it in the trial build with a step in ROUTES[\"trial\"] (tools/playtest/route.py), and run "
                "scripts/check.sh (tools/check_voices.py). Each line costs 8 bytes of the code segment; its table is "
                "ovl_En_Voice's, loaded only while a voice speaks."])


def list_voices(args):
    check_voices = voice_tools()
    if "\n// clang-format on" not in VOICES.read_text():
        die("found no end of the lines in src/mod_voices.def: has its format changed? (tools/kit.py list reads it)")
    lines, errors = check_voices.def_lines(VOICES, "MOD_VOICE", check_voices.VOICE_FIELDS)
    if errors:
        die("; ".join(errors))
    reactions, errors = check_voices.def_lines(MOD / "src/mod_reactions.def", "MOD_REACTION",
                                               check_voices.REACTION_FIELDS)
    if errors:
        die("; ".join(errors))
    print(f"A game person's talk (src/mod_voice.h), asked in order as Link takes a person's offer: the reactions, "
          f"src/mod_reactions.def ({len(reactions)}), then the voices, src/mod_voices.def ({len(lines)}; a line's "
          "place is its MODVOICE_<NAME>: append only):")
    rows = [("reaction", r["person"], r["item"], r["how"].replace("MODSAY_", "").lower(), r["text"])
            for _, r in reactions]
    rows += [("voice", v["person"], f"MODVOICE_{v['name']}", "-" if v["when"] == "NULL" else v["when"],
              f"sVoice{v['name']}Lines") for _, v in lines]
    table(rows or [("(none)", "")])
    print("tools/kit.py new-voice adds a voice; a reaction is new-item's or a line by hand")


# A voice of each kind as new-voice writes it, for check.sh (tools/kit.py templates): (name, person, then theirs)
KIT_VOICES = (("KIT_ENDS", "ACTOR_EN_MS", False), ("KIT_THEIRS", "ACTOR_EN_OSN", True))


def voice_templates(out, decomp):
    """The voice (ovl_En_Voice) with a table of each kind (tools/templates/voice_table.c.in, as new-voice writes them)
    in a stand-in voices.inc.c and mod_voices.def, in out/voices/ beside copies of the files that read them (a file's
    own folder is searched first for what it includes), with stand-ins for what new-voice adds (each one's text and
    place flag), checked as tools/check_voices.py checks the real ones. The C files to compile"""
    check_voices = voice_tools()
    folder = out / "voices"
    folder.mkdir(parents=True, exist_ok=True)
    tables, lines, decls = VOICE_TABLES.read_text(), [], []
    if VOICE_MARKER not in tables:
        die(f"can't find where a new table goes in {rel(VOICE_TABLES)} ({VOICE_MARKER})")
    head, tail = tables[:tables.index(VOICE_MARKER)], tables[tables.index(VOICE_MARKER):]
    # Only the stand-ins' tables (the mod's own are compiled in the real overlay)
    head = re.sub(r"\n// [^\n]*\(mod_voices\.def's MODVOICE_\w+\).*", "\n", head, flags=re.S)
    body = []
    for i, (name, person, theirs) in enumerate(KIT_VOICES):
        flag, text = f"MOD_PLACE_FLAG_VOICE_{name}_SAID", f"MOD_VOICE_TEXT_{name}_1"
        values = {"ABOUT": f"A stand-in voice ({'then theirs' if theirs else 'ends'})", "NAME": name,
                  "PERSON": person, "FLAG": flag, "TEXT": text}
        body.append(voice_table(values, theirs))
        lines.append(f"MOD_VOICE({name}, {person}, NULL)")
        decls.append(f"#define {flag} {i} // (check.sh's stand-in: new-voice gives it a cycle row of tools/mod_flags.py)")
        decls.append(f"#define {text} 0x3E0{i} // (check.sh's stand-in: new-voice's text)")
    (folder / "voices.inc.c").write_text(head + "".join(body) + tail)
    defs = VOICES.read_text()
    if "// clang-format off\n" not in defs or "\n// clang-format on" not in defs:
        die("found no lines' start and end in src/mod_voices.def: has its format changed?")
    start, end = defs[:defs.index("// clang-format off\n")], defs[defs.rindex("\n// clang-format on"):]
    (folder / "mod_voices.def").write_text(start + "// clang-format off\n\n" + "\n".join(lines) + "\n" + end)
    header = VOICE_HEADER.read_text()
    at = header.rindex("#endif")
    (folder / "mod_voice.h").write_text(header[:at] + "// (tools/kit.py templates: what new-voice adds for the "
                                        "stand-ins)\n" + "\n".join(decls) + "\n\n" + header[at:])
    ovl = MOD / "src/overlays/actors/ovl_En_Voice"
    (folder / "z_en_voice.h").write_text((ovl / "z_en_voice.h").read_text())
    (folder / "z_en_voice.c").write_text((ovl / "z_en_voice.c").read_text())
    errors, _, _ = check_voices.check(MOD, decomp, folder / "mod_voices.def", folder / "voices.inc.c")
    if errors:
        die("tools/templates/voice_table.c.in's tables don't pass tools/check_voices.py:\n  " + "\n  ".join(errors))
    return [folder / "z_en_voice.c"]


def list_remakes(args):
    check_places, _ = place_tools()
    lines, errors = check_places.read_lines(MOD)
    if errors:
        die("; ".join(errors))
    rows = []
    for actor, original, where in check_places.remakes(MOD):
        places = [f"{line['cond']['sceneId']} room {line['room']}" for _, line in lines
                  if line["what"] == "MODPLACE_REPLACE" and line["actorId"] == original and line["newId"] == actor]
        rows.append((actor, f"remakes {original}", ", ".join(places) or "(no REPLACE line yet)", where))
    print(f"The game's people remade (new-actor --remake: a `// Mod: remakes ACTOR_X` line), each standing in for its "
          f"original where a REPLACE line of the scene additions table puts it ({len(rows)}):")
    table(rows or [("(none)", "")])
    print("tools/kit.py new-actor <Name> --kind npc --remake ACTOR_X starts one; new-place replace puts it in its place")


LISTS["voices"] = list_voices
LISTS["remakes"] = list_remakes
