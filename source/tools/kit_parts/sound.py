"""
new-seq, and the sound effects and the mod's own soundfont (new-sfx, new-instrument, their lists).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# new-seq


def sequence_line(seq, na, restore):
    flag = "SEQ_FLAG_RESTORE" if restore else "0"
    return f"DEFINE_SEQUENCE    ({seq + ',':<30}{na + ',':<36}MEDIUM_CART, CACHE_LOAD_TEMPORARY,  {flag:<33})"


def sequence_table_text(decomp):
    """The sequence table as the game reads it: the game's lines (the decomp's include/tables/sequence_table.h), then
    the mod's (src/mod_sequence_table.h, which it includes at its end)"""
    return (decomp / SEQUENCE_TABLE).read_text() + MOD_SEQUENCE_TABLE.read_text()


def new_seq(args):
    decomp = args.decomp
    require_saved(decomp)
    name = args.name
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        die(f"{name}: a song's name is lower case (march, field_night)")
    seq_path = f"assets/audio/sequences/seq_{name}.seq"
    script = f"gen_{name}_theme.py" if not name.endswith("theme") else f"gen_{name}.py"
    seq, na = "Sequence_" + pascal(name), "NA_BGM_" + name.upper()
    title = args.title or name_words(name).title()
    table = sequence_table_text(decomp)
    if re.search(rf"\b({seq}|{na})\b", table):
        die(f"{na} is already in the sequence table")
    count = len(re.findall(r"^DEFINE_SEQUENCE(?:_PTR)?\s*\(", table, re.M))
    if count + 1 > SEQUENCE_SLOTS:
        die(f"the sequence table is full ({SEQUENCE_SLOTS}, seqLoadStatus in z64audio.h)")
    changes = Changes()
    changes.write(MOD_SEQUENCE_TABLE, changes.read(MOD_SEQUENCE_TABLE).rstrip("\n")
                  + f"\n// Mod: {title} ({seq_path})\n" + sequence_line(seq, na, args.restore) + "\n")
    changes.new(MOD / "tools" / script, render("theme.py.in", {"TITLE": title, "SEQ_PATH": seq_path,
                                                                 "SCRIPT": script, "SEQ_NAME": seq}))
    if (MOD / seq_path).exists():
        die(f"{seq_path} already exists")
    spec = MOD / "spec/mod_sequences.inc"
    changes.write(spec, changes.read(spec) + f'    include "$(BUILD_DIR)/assets/audio/sequences/seq_{name}.o"\n')
    check = MOD / "scripts/check.sh"
    changes.write(check, insert_after_last(changes.read(check), r"^check_generated \S+ assets/audio/sequences/",
                                           f"check_generated {script} {seq_path}\n", "its check_generated line"))
    print(f"new-seq: {na} (sequence 0x{count:02X}, {'SEQ_FLAG_RESTORE' if args.restore else 'no restore'})")
    changes.apply()
    (MOD / "tools" / script).chmod(0o755)
    print("  " + run_tool(MOD / "tools" / script, MOD / seq_path))
    end = ("ModBoss_EndTheme(play) when it's over and in Destroy" if args.restore else
           f"ModBoss_EndThemeSeq(play, {na}) when it's over and in Destroy (it isn't SEQ_FLAG_RESTORE)")
    next_steps([
        f"Compose it in tools/{script} (on tools/seqkit.py) and run it again.",
        f"A boss's theme: ModBoss_PlayTheme(play, {na}) when its fight starts, {end}.",
        "Run scripts/check.sh (it assembles every song), and describe it in docs/how-it-works.md.",
    ])


# ---------------------------------------------------------------------------------------------------------------------
# Sound effects and the mod's own soundfont (src/mod_sfx.def, tools/sfx/, tools/instruments/; docs/how-it-works.md,
# "Sound effects and the mod's soundfont")


SFX_DEF = MOD / "src/mod_sfx.def"
SFX_END = "// (The end of the list: tools/kit.py new-sfx adds new lines above this one)\n"
SFX_BANK_NAMES = {"player": "PLAYER", "item": "ITEM", "environment": "ENVIRONMENT", "enemy": "ENEMY",
                  "system": "SYSTEM", "voice": "VOICE"}
SYNTHS = {
    "bell": ("bell(seqkit.note_hz(BASE_NOTE), 0.8, RATE)", "a struck bell, a stand-in"),
    "pluck": ("pluck(seqkit.note_hz(BASE_NOTE), 0.8, RATE)", "a plucked string, a stand-in"),
    "tone": ("tone(seqkit.note_hz(BASE_NOTE), 0.6, RATE, wave=\"triangle\", decay=3.0)", "a plain tone, a stand-in"),
    "noise": ("noise(0.5, RATE, decay=8.0, smooth=0.5)", "a burst of noise, a stand-in"),
}


def sound_tools():
    sys.path.insert(0, str(MOD / "tools"))
    import seqkit  # noqa: E402

    return seqkit


def new_sfx(args):
    seqkit = sound_tools()
    name = args.name.lower()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        die(f"{args.name}: a sound effect's name is lower case, its id NA_SE_MOD_<NAME> (trial_chime)")
    if name.startswith(seqkit.SFX_PREFIX.lower()) or name.startswith("na_se_"):
        die(f"{args.name}: give the name alone, without NA_SE_MOD_ ({name[len(seqkit.SFX_PREFIX):] or 'thud'}): its id "
            f"is NA_SE_MOD_ and the name")
    sfx_id = seqkit.SFX_PREFIX + name.upper()
    bank = SFX_BANK_NAMES[args.bank]
    about = (args.about or name_words(name).capitalize()).rstrip(".") + "."
    lines = seqkit.sfx_lines(SFX_DEF)
    if sfx_id in [line["id"] for line in lines]:
        die(f"{sfx_id} is already a line of src/mod_sfx.def")
    importance = args.importance
    if not 0 <= int(importance, 0) <= 0xFF:
        die(f"--importance {importance}: 0x00 to 0xFF (the game's most are 0x30)")
    number, font, most = seqkit.SFX_BANKS[bank]
    changes = Changes()
    text = changes.read(SFX_DEF)
    end = text.find(SFX_END)
    if end < 0:
        die("can't find the end of src/mod_sfx.def's lines")
    line = f"// {about}\nDEFINE_MOD_SFX({bank}, {sfx_id}, {importance}, 0, 0, 0, 0)\n"
    changes.write(SFX_DEF, text[:end].rstrip("\n") + "\n" + line + "\n" + text[end:])
    sound = MOD / "tools/sfx" / f"{name}.py"
    changes.new(sound, render("sfx.py.in", {"ABOUT": about, "ID": sfx_id, "LOWER": args.bank, "MOST": str(most),
                                            "FONT": str(font)}))
    print(f"new-sfx: {sfx_id}, the {args.bank} bank's sound {1 + sum(1 for x in lines if x['bank'] == bank)} of the "
          "mod's")
    changes.apply()
    print("  " + run_tool(MOD / "tools/gen_sfx.py"))
    play = ("Audio_PlaySfx(" + sfx_id + ")" if bank == "SYSTEM" else
            "Actor_PlaySfx(&this->actor, " + sfx_id + ")")
    next_steps([
        f"Make its sound in tools/sfx/{name}.py (a stand-in: two notes on its bank's font's first instrument), then "
        "run tools/gen_sfx.py: what each layer can be is at the top of the file.",
        f"Play it as any of the game's: {play}, or Actor_PlaySfx_Flagged(&this->actor, {sfx_id} - SFX_FLAG) every "
        "frame for one that lasts while it's asked for (its sound then repeats).",
        f"Its importance ({importance}) against the {args.bank} bank's other sounds, its distance, random pitch and "
        "flags are its line's, in src/mod_sfx.def (what each means is at the top of the file).",
        "Run scripts/check.sh (it checks sequence 0 has it under the same id as C), and play-test it "
        "(docs/adding-things.md, \"A sound effect\"): the play test measures what it plays (the audio plugin: a "
        "step's yield from r.heard(frames, freqs=(...)) gives the level and each note's energy, numbers to note).",
    ])


def new_instrument(args):
    seqkit = sound_tools()
    name = args.name.lower()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        die(f"{args.name}: an instrument's name is lower case (trial_bell): SF41_<NAME> in a sequence")
    if name in seqkit.mod_instruments():
        die(f"tools/instruments/{name}.py already exists")
    about = (args.about or name_words(name).capitalize()).rstrip(".") + "."
    rate, base = args.rate, args.base_note
    try:
        seqkit.pitch(base)
    except ValueError:
        die(f"--base-note {base}: a note from A0 to C6, as 'C4', 'EF4' or 'FS3'")
    changes = Changes()
    index = seqkit.MOD_FONTS[args.font][0]
    values = {"UPPER": name.upper(), "ABOUT": about, "BASE_NOTE": base, "SAMPLE_PATH": f"{seqkit.MOD_SAMPLES}/{name}.wav",
              "DEFINE": f"SF{index}_{name.upper()}"}
    if args.font == "mod":
        values.update({
            "FONT_WHAT": "the mod's own soundfont", "FONT": "",
            "FONT_USE": "a voice (a sound effect on it, tools/sfx/) or a song's (seqkit's fonts)",
            "FONT_ABOUT": "# The font is loaded with sequence 0 as the game starts and stays in the audio heap's permanent "
                          "pool, which has about a\n# kilobyte for it (seqkit.MOD_FONT_MAX less the trial build's bell's "
                          "room, held by scripts/check.sh): an instrument\n# takes about 240 bytes of it, its sample none "
                          "(samples are read from the ROM as they play, as the game's are)."})
    else:
        values.update({
            "FONT_WHAT": "a body's voice font",
            "FONT": "\nFONT = \"body\"  # The body's voice font (seqkit.MOD_FONTS), not the mod's own",
            "FONT_USE": "a voice (a sound effect on it, tools/sfx/), never a song's",
            "FONT_ABOUT": "# The font is loaded with sequence 0 into the persistent font cache, again after every audio "
                          "heap reset, and has\n# seqkit.MOD_BODY_FONT_MAX there (held by scripts/check.sh): an "
                          "instrument of three samples takes about 0x170 bytes of it,\n# its samples none (they're read "
                          "from the ROM as they play, as the game's are)."})
    if args.foreign and (len(args.foreign.split(",")) == 3) != bool(args.ranges):
        die("--foreign LOW,NORMAL,HIGH takes --ranges LO,HI, and --foreign NORMAL (one sample) none")
    if args.ranges and not args.foreign:
        die("--ranges is --foreign's")
    if args.font != "mod" and not args.foreign:
        die(f"--font {args.font}: a body's voice font holds another game's samples only (--foreign)")
    if args.foreign:
        sys.path.insert(0, str(MOD / "tools"))
        import foreign  # noqa: E402

        samples = args.foreign.split(",")
        ranges = args.ranges.split(",") if args.ranges else []
        kinds = {ln.name: ln.kind for ln in foreign.lines(MOD)}
        bad = [s for s in samples if kinds.get(s) != "sample"]
        if len(samples) not in (1, 3) or bad:
            die(f"--foreign {args.foreign}: three sample lines of src/mod_foreign.def (low, normal, high), or one"
                + (f"; not one: {', '.join(bad)}" if bad else ""))
        if ranges:
            try:
                lo, hi = (seqkit.pitch(n) for n in ranges)
            except ValueError:
                die(f"--ranges {args.ranges}: two notes, as C3,C5")
            if len(ranges) != 2 or not lo < seqkit.pitch(base) < hi:
                die(f"--ranges {args.ranges}: the low sample's last note, then the high one's first, --base-note "
                    "between")
        values.update({"SAMPLE": "SAMPLE = None  # Another game's samples (SAMPLES), none of your own",
                       "SAMPLE_WHAT": "a placeholder for each of its samples (its holes)", "IMPORT": "",
                       "STANDIN": "", "RATE": str(rate), "LOOP": "None",
                       "SAMPLES": ", ".join(f'"{s}"' for s in samples) + ("," if len(samples) == 1 else ""),
                       "RANGES": ", ".join(f'"{n}"' for n in ranges)})
        kind = "foreign"
    elif args.wav:
        wav = Path(args.wav).resolve()
        try:
            channels, bits, rate, frames = seqkit.wav_info(wav.read_bytes())
        except (OSError, ValueError) as e:
            die(f"{args.wav}: {e}")
        if channels != 1 or bits != 16:
            die(f"{args.wav}: {channels} channels of {bits} bits: an instrument's sample is mono, 16-bit")
        target = MOD / seqkit.MOD_SAMPLES / f"{name}.wav"
        if wav != target and target.exists():
            die(f"{rel(target)} already exists")
        # Its loop starts as the recording's own (its smpl chunk), so it plays as it was made until LOOP is changed
        loop = seqkit.wav_loop(wav.read_bytes())
        values.update({"SAMPLE": f"SAMPLE = \"{seqkit.MOD_SAMPLES}/{name}.wav\"  # Your own recording (mono, 16-bit)",
                       "SAMPLE_WHAT": "a copy of its sample only if LOOP isn't the recording's own loop",
                       "IMPORT": "", "STANDIN": "", "RATE": str(rate), "LOOP": str(loop)})
        kind = "wav"
    else:
        call, what = SYNTHS[args.synth]
        values.update({"SAMPLE": "# A recording of your own instead: its WAV file in assets/audio/samples/Mod/ (mono, "
                                 "16-bit) here,\n# and no sample()\nSAMPLE = None",
                       "SAMPLE_WHAT": "its sample", "IMPORT": "import seqkit\n", "RATE": str(rate),
                       "STANDIN": f" Its sound is a stand-in, {what.split(',')[0]}: seqkit has others.", "LOOP": "None",
                       "SYNTH_CALL": call, "SYNTH_WHAT": what})
        kind = "synth"
    changes.new(seqkit.INSTRUMENTS_DIR / f"{name}.py", render("instrument.py.in", values, kind))
    mine = [n for n in seqkit.mod_instruments() if seqkit.instrument_font(n) == args.font]
    where = "the font's first: the font is written" if not mine else "one more in the font"
    print(f"new-instrument: {name.upper()}, SF{index}_{name.upper()} ({where})")
    if args.wav and wav != MOD / seqkit.MOD_SAMPLES / f"{name}.wav":
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(wav.read_bytes())
        print(f"  created {rel(target)} (a copy of {args.wav})")
    changes.apply()
    print("  " + run_tool(MOD / "tools/gen_soundfont.py"))
    print("  " + run_tool(MOD / "tools/gen_sfx.py"))
    next_steps([
        (f"Make its sound in tools/instruments/{name}.py (sample(), on seqkit's tone, bell, pluck and noise), or a "
         "recording of your own: its WAV file in assets/audio/samples/Mod/ (mono, 16-bit) as SAMPLE; "
         if kind == "synth" else f"Its sample is your recording, {seqkit.MOD_SAMPLES}/{name}.wav: ")
        + "set BASE_NOTE to the note it sounds at its own rate, LOOP for one that's held (a recording's too: "
        "gen_soundfont.py plays a copy of it with LOOP's loop when its WAV's own isn't), then run "
        "tools/gen_soundfont.py.",
        f"Play it: a voice is a sound effect on it (tools/kit.py new-sfx, then s.layer(instrument=\"{name.upper()}\") "
        "in its sound); a song names the font (seqkit's sequence(..., fonts=(3, \"Mod\")), every channel given the same fonts= and "
        "one on it font=\"Mod\").",
        "Run scripts/check.sh: it builds the font with the decomp's tools and holds it to the permanent pool's room "
        f"(seqkit.MOD_FONT_MAX, {seqkit.MOD_FONT_MAX} bytes, less {seqkit.TRIAL_FONT_ROOM} kept for the trial build's "
        "bell: about three instruments).",
        "Play-test it (docs/adding-things.md, \"An instrument of the mod's own\").",
    ])


GAME_SFX_LINE = re.compile(r"^/\* 0x([0-9A-F]+) \*/ DEFINE_SFX\(\s*\w+\s*,\s*(\w+)\s*,\s*([^,]+?)\s*,\s*([^,]+?)\s*,"
                           r"\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*([^)]+?)\s*\)", re.M)


def game_sfx_lines(decomp, bank):
    """The game's lines of a bank, in order: [(id, its number, importance, distance, random, flags2, flags)...]"""
    path = decomp / f"include/tables/sfx/{bank.lower()}bank_table.h"
    return [(m.group(2), int(m.group(1), 16), *m.group(3, 4, 5, 6, 7))
            for m in GAME_SFX_LINE.finditer(path.read_text())]


def new_sfx_block(args):
    seqkit = sound_tools()
    name = args.name.lower()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name) or name.startswith("na_se_"):
        die(f"{args.name}: a block's name is lower case, without NA_SE_MOD_ (body_voice): its lines NA_SE_MOD_<NAME> "
            "on, its map tools/sfx/<name>.py")
    bank = SFX_BANK_NAMES[args.bank]
    count = args.count
    if bank in seqkit.SFX_BLOCK_SIZES and count != seqkit.SFX_BLOCK_SIZES[bank]:
        die(f"--count {count}: a block of the {args.bank} bank is {seqkit.SFX_BLOCK_SIZES[bank]} lines (what an "
            "offset of the game's reaches: seqkit.SFX_BLOCK_SIZES)")
    if not 2 <= count <= 64:
        die(f"--count {count}: a block is 2 to 64 lines")
    game = game_sfx_lines(args.decomp, args.bank)
    names = [g[0] for g in game]
    if args.like not in names:
        die(f"--like {args.like}: not a line of the game's {args.bank} bank (include/tables/sfx/{args.bank}bank_table.h)")
    at = names.index(args.like)
    like = game[at:at + count]
    if len(like) < count or like[-1][1] - like[0][1] != count - 1:
        die(f"--like {args.like}: the game's {args.bank} bank hasn't {count} lines in a row from it")
    ids = seqkit.sfx_block_ids(name, count)
    lines = seqkit.sfx_lines(SFX_DEF)
    taken = sorted(set(ids) & {line["id"] for line in lines})
    if taken:
        die(f"{', '.join(taken)}: already lines of src/mod_sfx.def")
    path = MOD / "tools/sfx" / f"{name}.py"
    changes = Changes()
    if args.map:
        given = Path(args.map).resolve()
        if given != path.resolve():
            die(f"--map {args.map}: a block's map is its first line's sound file, tools/sfx/{name}.py")
        if not path.is_file():
            die(f"--map {args.map}: no such map (without --map this writes a stand-in one)")
        block = seqkit.sfx_module(path)
        slots = getattr(block, "SLOTS", None)
        if getattr(block, "LIKE", None) != args.like or not isinstance(slots, list) or len(slots) != count:
            die(f"tools/sfx/{name}.py: its LIKE is --like ({args.like}) and its SLOTS {count} (the game's line, a "
                "sound of SOUNDS or None)")
        for (game_id, sound), g in zip(slots, like):
            if game_id != g[0]:
                die(f"tools/sfx/{name}.py: its slot {game_id} is the game's {g[0]} there (in order from {args.like})")
            if sound is not None and sound not in getattr(block, "SOUNDS", {}):
                die(f"tools/sfx/{name}.py: its slot {game_id} plays {sound}, which isn't in SOUNDS")
    else:
        if path.exists():
            die(f"tools/sfx/{name}.py is already there: give it as --map to write the block's lines from it")
        slots = [(g[0], "blip" if i == 0 else None) for i, g in enumerate(like)]
        number, font, most = seqkit.SFX_BANKS[bank]
        about = (args.about or name_words(name).capitalize()).rstrip(".") + "."
        changes.new(path, render("sfx_block.py.in", {
            "ABOUT": about, "FIRST": ids[0], "COUNT": str(count), "LOWER": args.bank, "LIKE": args.like,
            "LAST": f"{count - 1:02X}", "FONT": str(font), "MOST": str(most),
            "SLOTS": "\n".join(f'    ("{g}", {repr(snd)}),' for g, snd in slots)}))
    about = (args.about or (seqkit.sfx_module(path).__doc__ if path.is_file() else "") or
             name_words(name).capitalize()).strip().split("\n")[0].rstrip(".") + "."
    text = changes.read(SFX_DEF)
    end = text.find(SFX_END)
    if end < 0:
        die("can't find the end of src/mod_sfx.def's lines")
    out = [f"// {about}", f"// A block (tools/kit.py new-sfx-block), {ids[0]} to _{count - 1:02X}: the game's {args.like} "
           "on, in order", f"// (one offset turns each into the block's), each line's sound its slot's in "
           f"tools/sfx/{name}.py."]
    for (sfx_id, as_id, sound), g in zip(seqkit.sfx_block_plan(name, slots), like):
        params = ", ".join(g[2:])
        if as_id is None:
            out.append(f"DEFINE_MOD_SFX({bank}, {sfx_id}, {params})")
        else:
            out.append(f"DEFINE_MOD_SFX_AS({bank}, {sfx_id}, {as_id}, {params})")
    changes.write(SFX_DEF, text[:end].rstrip("\n") + "\n" + "\n".join(out) + "\n\n" + text[end:])
    print(f"new-sfx-block: {ids[0]} to {ids[-1]}, the {args.bank} bank's, mirroring {like[0][0]} to {like[-1][0]}")
    changes.apply()
    print("  " + run_tool(MOD / "tools/gen_sfx.py"))
    first = like[0][0]
    next_steps([
        f"Make each slot's sound in tools/sfx/{name}.py (SLOTS and SOUNDS), then run tools/gen_sfx.py; a change of a "
        "slot's sound that moves a sound's first slot changes those lines' macros in src/mod_sfx.def "
        "(tools/check_sfx.py says which).",
        f"Reach it by an offset: {ids[0]} - {first} turns each of the game's {first} on into the block's (a body's "
        f"voice: the body line's voice column, tools/kit.py new-body --voice {ids[0]}).",
        "Run scripts/check.sh (it checks the block's lines are its map's, and sequence 0 has each under the same id "
        "as C).",
    ])


def list_sfx(args):
    seqkit = sound_tools()
    lines = seqkit.sfx_lines(SFX_DEF)
    print("The mod's own sound effects, src/mod_sfx.def (their sounds in tools/sfx/; append only within a bank):")
    blocks = {sfx_id: name for name, block in seqkit.sfx_blocks(MOD / "tools/sfx").items()
              for sfx_id, _a, _s in seqkit.sfx_block_plan(name, block.SLOTS)}
    table([(line["id"], line["bank"].lower(), f"importance {line['importance']}",
            (f"tools/sfx/{blocks[line['id']]}.py's block" if line["id"] in blocks else
             f"tools/sfx/{line['name']}.py") + ("" if line["as"] is None else f", as {line['as']}"))
           for line in lines] if lines else [("(none)", "")])
    rooms = []
    for name, bank in SFX_BANK_NAMES.items():
        bank_table = args.decomp / f"include/tables/sfx/{name}bank_table.h"
        game = len(found(f"sound effects of the game's {name} bank (/* 0x.... */ DEFINE_SFX lines)", re.findall(
            r"^/\* 0x[0-9A-F]+ \*/ DEFINE_SFX\(", bank_table.read_text(), re.M), str(bank_table)))
        most = {"PLAYER": 512, "ITEM": 128, "ENVIRONMENT": 512, "ENEMY": 768, "SYSTEM": 128, "VOICE": 512}[bank]
        # (The trial build's sounds have their room kept: tools/check_sfx.py holds the mod's own to the rest)
        kept = sum(1 for b in seqkit.TRIAL_SFX.values() if b == bank)
        mine = sum(1 for line in lines if line["bank"] == bank and line["name"] not in seqkit.TRIAL_SFX)
        rooms.append(f"{name} {most - game - kept - mine}")
    print(f"Room left in each bank (sequence 0 reaches {', '.join(rooms)} more, the trial build's sounds' kept)")
    print(f"Sequence 0: the mod's sounds may add {seqkit.MOD_SFX_MAX - seqkit.TRIAL_SFX_ROOM} bytes to it "
          f"(seqkit.MOD_SFX_MAX less the trial's {seqkit.TRIAL_SFX_ROOM}; scripts/check.sh measures them)")


def list_instruments(args):
    seqkit = sound_tools()
    names = seqkit.mod_instruments()
    print(f"The mod's own soundfont's instruments, tools/instruments/ (SF{seqkit.MOD_FONT}_<NAME>; the font is about "
          f"240 bytes an instrument, {seqkit.MOD_FONT_MAX - seqkit.TRIAL_FONT_ROOM} at most: {seqkit.MOD_FONT_MAX} less "
          f"{seqkit.TRIAL_FONT_ROOM} kept for the trial build's bell; scripts/check.sh builds it), then the body's voice "
          f"font's (FONT \"body\": SF{seqkit.MOD_BODY_FONT}_<NAME>, {seqkit.MOD_BODY_FONT_MAX} bytes at most in the "
          "persistent font cache):")
    rows = []
    for font in seqkit.MOD_FONTS:
        for name, program in seqkit.font_instruments(font, names):
            module = seqkit.instrument(name)
            foreign = seqkit.foreign_samples(module)
            sample = seqkit.instrument_sample(name, module)
            rows.append((f"{seqkit.MOD_FONTS[font][1]} {program}", name.upper(), f"{module.RATE} Hz, {module.BASE_NOTE}",
                         f"loops {module.LOOP[0]}-{module.LOOP[1]}" if module.LOOP else "once",
                         ", ".join(foreign) + " (another game's: placeholders the patcher fills)" if foreign else sample
                         + (" (written from its sample())" if module.SAMPLE is None else
                            "" if sample == module.SAMPLE else f" (a copy of {module.SAMPLE} with its LOOP)")))
    table(rows if rows else [("(none: no soundfont of the mod's)", "")])


def add_sound_commands(commands, common):
    p = commands.add_parser("new-sfx", parents=[common], help="a sound effect of the mod's own, NA_SE_MOD_<NAME>")
    p.add_argument("name", help="lower case, without NA_SE_MOD_ (thud): its id NA_SE_MOD_<NAME>, its sound "
                   "tools/sfx/<name>.py")
    p.add_argument("--bank", required=True, choices=list(SFX_BANK_NAMES))
    p.add_argument("--importance", default="0x30", help="0x00-0xFF against its bank's other sounds (0x30)")
    p.add_argument("--about", help="what it is, in a sentence")
    p.set_defaults(run=new_sfx)

    p = commands.add_parser("new-sfx-block", parents=[common], help="a block of sound effects mirroring the game's "
                            "(a body's voice), NA_SE_MOD_<NAME> on")
    p.add_argument("name", help="lower case, without NA_SE_MOD_ (body_voice): its lines NA_SE_MOD_<NAME>, _01 on")
    p.add_argument("--bank", required=True, choices=list(SFX_BANK_NAMES))
    p.add_argument("--like", required=True, help="the game's first line it mirrors (NA_SE_VO_LI_SWORD_N); each line's "
                   "importance, distance, random pitch and flags are its game line's")
    p.add_argument("--count", type=int, default=32, help="how many lines (32: a voice block)")
    p.add_argument("--map", help="its map, tools/sfx/<name>.py, written beforehand (SLOTS and SOUNDS); without it a "
                   "stand-in map is written, every slot silent but the first")
    p.add_argument("--about", help="what it is, in a sentence")
    p.set_defaults(run=new_sfx_block)

    p = commands.add_parser("new-instrument", parents=[common], help="an instrument of the mod's own soundfont")
    p.add_argument("name", help="lower case: SF41_<NAME> in a sequence, tools/instruments/<name>.py")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--wav", help="your own recording (mono, 16-bit), copied into assets/audio/samples/Mod/")
    src.add_argument("--synth", choices=list(SYNTHS), default="bell", help="a stand-in sound written by seqkit (bell)")
    src.add_argument("--foreign", metavar="LOW,NORMAL,HIGH", help="another game's samples: three sample lines of "
                     "src/mod_foreign.def (tools/kit.py new-foreign --kind voice), key-ranged by --ranges, or one "
                     "alone (NORMAL, on every note)")
    p.add_argument("--font", choices=("mod", "body"), default="mod", help="its font: the mod's own (mod), or the "
                   "body's voice font (body: SF42_<NAME>, another game's samples only; a voice on it is `font 3`)")
    p.add_argument("--ranges", metavar="LO,HI", help="--foreign: the low sample's last note and the high one's first "
                   "(C3,C5); each sounds at its rate on its own note: LO, --base-note, HI")
    p.add_argument("--base-note", default="C4", help="the note it sounds at its own rate (C4)")
    p.add_argument("--rate", type=int, default=16000, help="its samples a second, a stand-in's (16000)")
    p.add_argument("--about", help="what it is, in a sentence")
    p.set_defaults(run=new_instrument)
