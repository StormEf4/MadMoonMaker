"""
new-text (the font, the boxes), and the quests and minigames (new-quest, a minigame's lines, their lists).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# new-text


def charmap(decomp):
    return sorted(ast.literal_eval((decomp / "assets/text/charmap.txt").read_text()), key=len, reverse=True)


def check_font(text, sequences):
    """The characters the game's font hasn't got (check_mod.py's rule)"""
    bad, i = [], 0
    while i < len(text):
        seq = next((k for k in sequences if text.startswith(k, i)), None)
        if seq:
            i += len(seq)
        elif text[i] == "\\" and text[i + 1:i + 2] == "n":
            i += 2
        elif 0x20 <= ord(text[i]) <= 0x7E:
            i += 1
        else:
            bad.append(text[i])
            i += 1
    return bad


def wrap_boxes(boxes, width, measure):
    """Each box's words in lines of at most `width` px (the font's own widths, tools/textkit.py), and four lines to a
    box"""
    out = []
    for box in boxes:
        lines = []
        for para in box.split("\\n"):
            lines += textkit.wrap(para, width, measure) or [""]
        out += ["\\n".join(lines[i:i + 4]) for i in range(0, len(lines), 4)]
    return out


def wide_lines(boxes, box_type, measure, choices=None):
    """What's wrong with a message's lines that are wider than its box (textkit's measure), as check_mod.py says it"""
    choice = CHOICE_CODES.get(len(choices)) if choices else None
    errors = []
    for b, box in enumerate(boxes, 1):
        for n, line in enumerate(box.split("\\n"), 1):
            width = textkit.limit(box_type, choice)
            px = measure.text_px(line)
            if px > width:
                errors.append(textkit.too_wide(f"box {b}, line {n}", px, width))
    for n, line in enumerate(choices or [], 1):
        width = textkit.limit(box_type, choice, choice_line=True)
        px = measure.text_px(line)
        if px > width:
            errors.append(textkit.too_wide(f"choice {n} ({line!r})", px, width))
    return errors


# Tatl's hints of the mod's (ModTatl_SetHint, ModBoss_SetTatlHint): hint ids from 0x65 (the game's end at 0x64) to
# 0xFE, each the message 0x1900 plus it, named MOD_<FEATURE>_HINT_<NAME> (tools/check_mod.py checks each has its message)
HINT_IDS = range(0x65, 0xFF)
HINT_TEXT = 0x1900
# A choice box's choices: its last lines (two or three, Message_HandleChoiceSelection), in a box of four
CHOICE_CODES = {2: "TWO_CHOICE", 3: "THREE_CHOICE"}
BOX_LINES = 4


def defines_in(changes, pattern):
    """The values of every #define matching `pattern` (a name, then a value) in the mod's src/, with what `changes` is
    about to write: {value: name}"""
    out = {}
    files = {f: None for f in (MOD / "src").rglob("*.[ch]")}
    files.update({f: None for f in changes.files if f.suffix in (".c", ".h")})
    for f in files:
        for name, value in re.findall(rf"^#define ({pattern}) +(0x[0-9A-Fa-f]+)\b", changes.read(f), re.M):
            out[int(value, 16)] = name
    return out


def text_band(start, end, ids=TEXT_IDS):
    """The mod's text ids (or Tatl's hint ids: `ids` HINT_IDS) from `start` to `end` (None: the range's own ends),
    refused outside the range: a part's band (new-text --from/--to), so parts written at once never take the same id"""
    first = ids.start if start is None else start
    last = ids.stop - 1 if end is None else end
    if not (ids.start <= first <= last <= ids.stop - 1):
        die(f"--from/--to 0x{first:04X}-0x{last:04X}: the ids are 0x{ids.start:04X}-0x{ids.stop - 1:04X}")
    return range(first, last + 1)


def text_changes(changes, decomp, define, boxes, header, tatl=False, wrap=None, about=None, choices=None,
                 event=False, hint=False, band=None):
    """A message of the mod's and its define in `header` (one of the mod's, perhaps one `changes` is writing), into
    `changes`: new-text's work, and new-actor's for a person's texts. The message's id (a hint's: the hint id): the
    first free one of `band` (text_band; None: of the whole range)"""
    hint_name = r"MOD_[A-Z0-9]+(?:_[A-Z0-9]+)*_HINT_[A-Z0-9_]+"
    if hint and not re.fullmatch(hint_name, define):
        die(f"{define}: Tatl's hint's define is MOD_<FEATURE>_HINT_<NAME>")
    if not hint and not re.fullmatch(r"MOD_[A-Z0-9]+(_[A-Z0-9]+)*_TEXT_[A-Z0-9_]+", define):
        die(f"{define}: a text id's define is MOD_<FEATURE>_TEXT_<NAME>")
    if (header.suffix != ".h") or (MOD / "src" not in header.parents) or not (header.exists() or
                                                                              header in changes.files):
        die(f"{rel(header)}: the define goes in one of the mod's headers in src/")
    for f in list((MOD / "src").rglob("*.[ch]")) + [f for f in changes.files if f.suffix in (".c", ".h")]:
        if re.search(rf"^\s*#\s*define\s+{define}\b", changes.read(f), re.M):
            die(f"{define} is already defined ({rel(f)})")
    if choices is not None and len(choices) not in CHOICE_CODES:
        die(f"a choice box has two or three choices, not {len(choices)}")
    for choice in choices or []:
        # One line each: the cursor is drawn on the box's last lines, one a choice (check_mod.py counts them)
        if not choice.strip() or "\\n" in choice or "\n" in choice:
            die(f"{choice!r}: a choice is one line of text (no \\n, not empty)")
    if sum(1 for x in (choices is not None, event, hint) if x) > 1:
        die("a box ends one way: with choices, with EVENT, or as Tatl's hint")
    data = MOD / "assets/text/mod_message_data.h"
    text = changes.read(data)
    used = {int(m, 16) for m in re.findall(r"DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)", text)}
    if hint:
        taken = set(defines_in(changes, hint_name))
        ids = HINT_IDS if band is None else band
        free = [i for i in ids if i not in taken and HINT_TEXT + i not in used]
        if not free:
            die(f"Tatl's hint ids, 0x{ids.start:02X}-0x{ids.stop - 1:02X}, are all taken")
        value, text_id = free[0], HINT_TEXT + free[0]
    else:
        ids = TEXT_IDS if band is None else band
        free = [i for i in ids if i not in used]
        if not free:
            die(f"the mod's text ids, 0x{ids.start:04X}-0x{ids.stop - 1:04X}, are all taken")
        value = text_id = free[0]
    boxes = list(boxes)
    measure = textkit.Measure(decomp)
    box_type = 2 if (tatl or hint) else 0
    if wrap is not None:
        # --wrap alone: the box's width (a three-choice question's, less its shift); --wrap N: N px
        width = wrap or textkit.limit(box_type, CHOICE_CODES.get(len(choices)) if choices else None)
        boxes = wrap_boxes(boxes, width, measure)
    if choices is not None:
        # The question is the last box's lines, the choices the lines after them (the box's last)
        allowed = BOX_LINES - len(choices)
        last = boxes[-1].split("\\n")
        if len(last) > allowed:
            if wrap is None:
                die(f"the question has {len(last)} lines: a box of {len(choices)} choices has {allowed} for it")
            boxes[-1:] = ["\\n".join(last[:-allowed]), "\\n".join(last[-allowed:])]
    sequences = charmap(decomp)
    for box in boxes + list(choices or []):
        bad = check_font(box, sequences)
        if bad:
            die(f"{''.join(sorted(set(bad)))!r} isn't in the game's font (straight quotes, three dots...)")
        lines = box.split("\\n")
        if len(lines) > BOX_LINES:
            print(f"note: a box has {len(lines)} lines: the game's box shows four (--wrap breaks it into boxes)")
    wide = wide_lines(boxes, box_type, measure, choices)
    if wide:
        die("; ".join(wide) + (" (or --wrap)" if wrap is None else ""))
    tatl = tatl or hint
    strings = ['"' + box.replace('"', '\\"') + '"' for box in boxes]
    if choices is not None:
        # As the game's own: the question's lines, then the choice code and the choices in green, one a line (the
        # box's last lines: Message_DrawTextNES places the cursor on them, z_message_nes.c)
        strings[-1] = (strings[-1][:-1] + '\\n"\n' + CHOICE_CODES[len(choices)] + ' COLOR_GREEN "' +
                       "\\n".join(c.replace('"', '\\"') for c in choices) + '" COLOR_DEFAULT')
    body = "\nBOX_BREAK\n".join(strings)
    if event:
        # It waits for its actor at its end (TEXT_STATE_EVENT): the game doesn't close it on A or B
        body += "\nEVENT"
    kind = " (Tatl's hint: the message 0x1900 plus its hint id)" if hint else ""
    block = (f"\n// {about + ': ' if about else ''}{define} ({rel(header)}){kind}\n"
             f"DEFINE_MESSAGE(0x{text_id:04X}, {'0x02' if tatl else '0x00'}, 0x00,\n"
             f"MSG(\n"
             f"HEADER({'0x0200' if tatl else '0x0000'}, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)\n"
             f"{body}\n)\n)\n")
    changes.write(data, add_message(text, block))
    htext = changes.read(header)
    line = f"#define {define} 0x{value:0{2 if hint else 4}X}" + (f" // {about}" if about else "") + "\n"
    pattern = rf"^#define {hint_name} 0x[0-9A-Fa-f]{{2}}\b" if hint else r"^#define \w+ 0x3[Ee][0-9A-Fa-f]{2}\b"
    if re.search(pattern, htext, re.M):
        htext = insert_after_last(htext, pattern, line, "the define")
    else:
        at = htext.rindex("#endif")
        comment = ("// Tatl's hint on it (assets/text/mod_message_data.h: the message 0x1900 plus its id)" if hint
                   else "// Its text (assets/text/mod_message_data.h)")
        htext = htext[:at] + comment + "\n" + line + "\n" + htext[at:]
    changes.write(header, htext)
    return value


def new_text(args):
    require_saved(args.decomp)
    changes = Changes()
    header = (MOD / args.header).resolve()
    # --from/--to: a band of text ids, or with --tatl-hint of hint ids (parts written at once each take their own)
    band = text_band(args.text_from, args.text_to, HINT_IDS if args.tatl_hint else TEXT_IDS)
    value = text_changes(changes, args.decomp, args.define, args.boxes, header, tatl=args.tatl, wrap=args.wrap,
                         about=args.about, choices=args.choices, event=args.event, hint=args.tatl_hint, band=band)
    what = (", a choice box" if args.choices else ", ending in EVENT" if args.event else
            ", Tatl's hint" if args.tatl_hint else ", Tatl's" if args.tatl else "")
    if args.tatl_hint:
        print(f"new-text: {args.define} = 0x{value:02X} (the message 0x{HINT_TEXT + value:04X}){what}")
    else:
        print(f"new-text: {args.define} = 0x{value:04X}{what}")
    changes.apply()
    if args.tatl_hint:
        steps = [f"Give it to its actor: ModTatl_SetHint(&this->actor, {args.define}) (mod_talk.h; the actor needs "
                 "ACTOR_FLAG_ATTENTION_ENABLED), and run scripts/check.sh (its message, the font)."]
    elif args.choices:
        steps = ["Show it from a conversation's ASK line (src/mod_talk.h): the answer is the line's next[choice], the "
                 "first choice 0. Only A answers a choice box. Run scripts/check.sh (tools/check_mod.py checks the "
                 "box: its choices last, four lines at most)."]
    else:
        steps = ["Show it from a conversation's SAY line (src/mod_talk.h), or with Message_StartTextbox(play, "
                 f"{args.define}, NULL) (a cutscene waits for it: textWaiting), and run scripts/check.sh (the font's "
                 "characters, the define)."]
    if args.wrap is not None:
        steps.insert(0, f"Lines were broken at {args.wrap or 'the box'}'s width in px, by the font's own widths "
                        "(tools/textkit.py), four to a box.")
    else:
        steps.insert(0, "Its lines are as given (no wrapping), each inside its box's width (tools/textkit.py), four to "
                        "a box.")
    next_steps(steps)


# ---------------------------------------------------------------------------------------------------------------------
# Quests and minigames (6.10): new-quest, a minigame's lines (new-actor --kind minigame), and their lists


def def_lines(path, macro):
    """[args] of each MACRO(...) line of a .def file, in order (comments out)"""
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", path.read_text(), flags=re.S)
    return [[a.strip() for a in m.group(1).split(",")] for m in re.finditer(rf"^\s*{macro}\(([^)]*)\)", text, re.M)]


def free_text_ids(text, count, consecutive=False, band=None):
    """`count` free ids of the mod's text range, or of `band` (text_band): the first free, or the first run of `count`
    in a row"""
    used = {int(m, 16) for m in re.findall(r"DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)", text)}
    ids = TEXT_IDS if band is None else band
    free = [i for i in ids if i not in used]
    if not consecutive:
        if len(free) < count:
            die(f"the mod's text ids, 0x{ids.start:04X}-0x{ids.stop - 1:04X}, have {len(free)} free, not "
                f"{count}")
        return free[:count]
    for i in range(len(free) - count + 1):
        if free[i + count - 1] - free[i] == count - 1:
            return free[i:i + count]
    die(f"the mod's text ids, 0x{ids.start:04X}-0x{ids.stop - 1:04X}, have no {count} free in a row")


def c_lines(lines):
    """One C string of a box's lines, each after the first on a line of its own (the text's \\n escape between them)"""
    return '"' + "\\n".join(line.replace("\\", "\\\\").replace('"', '\\"') for line in lines) + '"'


def message_block(text_id, define, about, header, boxes):
    """A message of the mod's (assets/text/mod_message_data.h), as new-text writes one: `boxes` already C strings"""
    return (f"\n// {about}: {define} ({rel(header)})\n"
            f"DEFINE_MESSAGE(0x{text_id:04X}, 0x00, 0x00,\nMSG(\nHEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)\n"
            + "\nBOX_BREAK\n".join(boxes) + "\n)\n)\n")


def defined_anywhere(define):
    for f in (MOD / "src").rglob("*.[ch]"):
        if re.search(rf"\b{define}\b", f.read_text()):
            return rel(f)
    return None


def insert_def_line(text, line, what):
    """`line` at the end of a .def file's lines (before its closing clang-format on)"""
    end = text.rfind("// clang-format on")
    if end < 0:
        die(f"can't find where {what} goes (its closing // clang-format on)")
    return text[:end] + line + "\n" + text[end:]


def quest_name(given):
    name = given.upper()
    name = name[len("MOD_QUEST_"):] if name.startswith("MOD_QUEST_") else name
    if not re.fullmatch(r"[A-Z][A-Z0-9]*(_[A-Z0-9]+)*", name):
        die(f"{given}: a quest's name is upper case (TRIAL_RUN: MOD_QUEST_TRIAL_RUN)")
    return name


def quest_reserved():
    """src/mod_quest.h's own MOD_QUEST_ names (NONE, MAX, COUNT, its guard, its texts): a quest named one would break
    its enum (MOD_QUEST_NONE's line would be -1,)"""
    header = (MOD / "src/mod_quest.h").read_text()
    return set(re.findall(r"^#define (MOD_QUEST_\w+)", header, re.M)) | {"MOD_QUEST_COUNT"}


def quest_step_names(given, count, name):
    """--step-names A,B,...: one upper-case name a step, for MOD_QUEST_<NAME>_STEP_<STEP> (None without it)"""
    if given is None:
        return None
    names = [n.strip().upper() for n in given.split(",")]
    if len(names) != count:
        die(f"--step-names names {len(names)} steps, and the quest has {count} (--steps)")
    for n in names:
        if not re.fullmatch(r"[A-Z][A-Z0-9]*(_[A-Z0-9]+)*", n):
            die(f"{n!r}: a step's name is upper case (ASKED: MOD_QUEST_{name}_STEP_ASKED)")
        where = defined_anywhere(f"MOD_QUEST_{name}_STEP_{n}")
        if where:
            die(f"MOD_QUEST_{name}_STEP_{n} is already defined ({where})")
    if len(set(names)) != len(names):
        die("--step-names: two steps have one name")
    return names


def new_quest(args):
    require_saved(args.decomp)
    name = quest_name(args.name)
    quest = f"MOD_QUEST_{name}"
    lines = def_lines(QUESTS, "MOD_QUEST")
    if any(line[0] == quest for line in lines):
        die(f"{quest} is already a line of src/mod_quests.def")
    if quest in quest_reserved() or name.startswith("TEXT_"):
        die(f"{quest} is one of src/mod_quest.h's own names (NONE, MAX, COUNT, TEXT_...): give the quest another")
    room = QUEST_MAX if args.trial_slot else QUEST_MOD_MAX
    if len(lines) >= room:
        die(f"src/mod_quests.def is full ({room} lines: the save has a nibble for each of {QUEST_MAX}, "
            "modSave.questSteps, and the last is kept for the trial build's)")
    steps = list(args.steps)
    if not 1 <= len(steps) <= QUEST_STEPS_MAX:
        die(f"a quest has 1 to {QUEST_STEPS_MAX} steps (--steps \"...\" \"...\"), not {len(steps)}")
    step_names = quest_step_names(args.step_names, len(steps), name)
    about = args.about or name.replace("_", " ").capitalize()
    sequences = charmap(args.decomp)
    for given in steps + ([args.title] if args.title else []):
        bad = check_font(given, sequences)
        if bad:
            die(f"{''.join(sorted(set(bad)))!r} isn't in the game's font (straight quotes, three dots...)")
    # The plain box's width (its messages' header is 0x0000), by the font's own widths
    measure = textkit.Measure(args.decomp)
    width = textkit.limit(0)
    if args.title and measure.text_px(args.title) > width:
        die(textkit.too_wide("its title", measure.text_px(args.title), width))
    changes = Changes()
    data = MOD / "assets/text/mod_message_data.h"
    text = changes.read(data)
    header = MOD / "src/mod_quest.h"
    ids = free_text_ids(text, len(steps), consecutive=True, band=text_band(args.text_from, args.text_to))
    blocks, defines = [], []
    for n, (step, text_id) in enumerate(zip(steps, ids), 1):
        define = f"MOD_QUEST_TEXT_{name}_{n}"
        where = defined_anywhere(define)
        if where:
            die(f"{define} is already defined ({where})")
        # Its title (red) on the first line, the step under it, broken at the plain box's width in px (the font's own
        # widths, tools/textkit.py; \n in a step breaks it there too); four lines to a box
        rows = [line for para in step.split("\\n") for line in (textkit.wrap(para, width, measure) or [""])]
        boxes = []
        if args.title:
            boxes.append(f"COLOR_RED {c_lines([args.title])} COLOR_DEFAULT {c_lines([''] + rows[:3])}")
            rows = rows[3:]
        boxes += [c_lines(rows[i:i + 4]) for i in range(0, len(rows), 4)]
        blocks.append(message_block(text_id, define, f"{about}, step {n}", header, boxes))
        defines.append(f"#define {define} 0x{text_id:04X} // {about}: step {n}\n")
    changes.write(data, add_message(text, "".join(blocks)))
    htext = changes.read(header)
    htext = insert_after_last(htext, r"^#define \w+ 0x3[Ee][0-9A-Fa-f]{2}\b", "".join(defines), "its texts' defines")
    if step_names:
        # Its steps by name, beside its texts: what a quest's code and its tables (MOD_QUEST_FLAG(quest, step)) say
        # instead of a step's number
        named = "".join(f"#define {quest}_STEP_{step} {n} // {about}: step {n}\n"
                        for n, step in enumerate(step_names, 1))
        htext = insert_after_last(htext, r"^#define \w+ 0x3[Ee][0-9A-Fa-f]{2}\b", named, "its steps' names")
    changes.write(header, htext)
    keep = "MODQUEST_CYCLE" if args.cycle else "MODQUEST_KEEP"
    changes.write(QUESTS, insert_def_line(changes.read(QUESTS), f"// {about}\n"
                                          f"MOD_QUEST({quest}, {keep}, MOD_QUEST_TEXT_{name}_1, {len(steps)})",
                                          "a quest's line"))
    print(f"new-quest: {quest}, slot {len(lines)} of the save, {len(steps)} step(s) "
          f"(0x{ids[0]:04X}-0x{ids[-1]:04X}), {'for the cycle' if args.cycle else 'kept'}")
    changes.apply()
    next_steps([
        f"Move it on from what advances it: ModQuest_Advance(play, {quest}, n) for its step n (1 when it's begun), "
        f"ModQuest_Advance(play, {quest}, MODQUEST_DONE) when it's done (mod_quest.h); a minigame of the template's "
        f"does both with new-actor --kind minigame --quest {name}.",
        "Its steps' messages are its title and the step, broken at the box's width by the font's own widths "
        "(tools/textkit.py); read them in the journal (a pouch item whose press calls ModQuest_ShowJournal).",
        "Run scripts/check.sh (tools/check_quests.py: its texts, its slot).",
    ])


def minigame_changes(changes, name, about, quest_given, decomp, trial_slot=False):
    """A minigame's line in src/mod_games.def, its three texts and the template's values for them"""
    game = f"MOD_GAME_{name.upper()}"
    lines = def_lines(GAMES, "MOD_GAME")
    if any(line[0] == game for line in lines):
        die(f"{game} is already a line of src/mod_games.def")
    room = GAME_MAX if trial_slot else GAME_MOD_MAX
    if len(lines) >= room:
        die(f"src/mod_games.def is full ({room} lines: the save keeps a best score for each of {GAME_MAX}, "
            "modSave.gameBest, and the last is kept for the trial build's)")
    quest = "MOD_QUEST_NONE"
    if quest_given:
        quest = f"MOD_QUEST_{quest_name(quest_given)}"
        if not any(line[0] == quest for line in def_lines(QUESTS, "MOD_QUEST")):
            die(f"{quest} isn't a line of src/mod_quests.def: tools/kit.py new-quest it first")
    feature = name.split("_", 1)[1].upper()
    prefix = f"MOD_{feature}_TEXT"
    data = MOD / "assets/text/mod_message_data.h"
    text = changes.read(data)
    header = MOD / "src/overlays/actors" / f"ovl_{name}" / f"z_{name.lower()}.h"
    # Its offer a question, yes or no (minigame.c.in's ASK line: a two-choice box, as new-text --choices writes one,
    # its choices its last lines), then its say, won or lost
    says = [("OFFER", ["Reach the mark ahead of me", "before the time runs out! Ready?"], "its offer, yes or no",
             ["Yes", "No"]),
            ("WON", ["You made it! Here's your prize."], "reached in time", None),
            ("LOST", ["Too slow! Talk to me to try again."], "not", None)]
    ids = free_text_ids(text, len(says))
    blocks = []
    for (suffix, said, what, choices), text_id in zip(says, ids):
        define = f"{prefix}_{suffix}"
        where = defined_anywhere(define)
        if where:
            die(f"{define} is already defined ({where})")
        box = c_lines(said)
        if choices:
            box = (box[:-1] + '\\n"\n' + CHOICE_CODES[len(choices)] + ' COLOR_GREEN ' + c_lines(choices) +
                   ' COLOR_DEFAULT')
        blocks.append(message_block(text_id, define, f"{about}: {what}", header, [box]))
    changes.write(data, add_message(text, "".join(blocks)))
    changes.write(GAMES, insert_def_line(changes.read(GAMES), f"// {about} (ovl_{name})\n"
                                         f"MOD_GAME({game}, MODGAME_BEST_HIGH)", "a minigame's line"))
    return {"GAME": game, "QUEST": quest, "TEXT": prefix, "TEXT_OFFER_ID": f"0x{ids[0]:04X}",
            "TEXT_WON_ID": f"0x{ids[1]:04X}", "TEXT_LOST_ID": f"0x{ids[2]:04X}"}


def def_format(path, signature):
    """Dies unless the .def file still says its lines' format (they ship empty, so an empty list can't tell)"""
    if signature not in path.read_text():
        die(f"{rel(path)} doesn't say its lines are {signature}: has its format changed? (tools/kit.py list reads it)")


def list_quests(args):
    def_format(QUESTS, "MOD_QUEST(quest, keep, text, steps)")
    lines = def_lines(QUESTS, "MOD_QUEST")
    print(f"The quest log's quests, src/mod_quests.def ({len(lines)} of {QUEST_MOD_MAX}: the save's {QUEST_MAX} less "
          "the trial build's; a line's place is its nibble of modSave.questSteps, append only):")
    table([(f"{i}", quest, keep.replace("MODQUEST_", "").lower(), f"{steps} step(s)", text)
           for i, (quest, keep, text, steps) in enumerate(lines)] or [("(none)", "")])
    print(f"Free: {max(QUEST_MOD_MAX - len(lines), 0)}; tools/kit.py new-quest takes the next")


def list_games(args):
    def_format(GAMES, "MOD_GAME(game, best)")
    lines = def_lines(GAMES, "MOD_GAME")
    print(f"The minigames, src/mod_games.def ({len(lines)} of {GAME_MOD_MAX}: the save's {GAME_MAX} less the trial "
          "build's; a line's place is its best score's slot, modSave.gameBest, append only):")
    table([(f"{i}", game, best.replace("MODGAME_BEST_", "best: ").lower()) for i, (game, best) in enumerate(lines)]
          or [("(none)", "")])
    print(f"Free: {max(GAME_MOD_MAX - len(lines), 0)}; tools/kit.py new-actor --kind minigame takes the next")


# ---------------------------------------------------------------------------------------------------------------------
# The game's own lines by name (src/mod_game_texts.def, src/mod_game_text.h): new-game-text and its list

GAME_TEXTS = MOD / "src/mod_game_texts.def"


def game_text_tools():
    """tools/check_game_text_ids.py (the lines' reader and rules) and tools/textkit.py (the game's text's shapes)"""
    sys.path.insert(0, str(MOD / "tools"))
    import check_game_text_ids  # noqa: E402
    import textkit  # noqa: E402

    return check_game_text_ids, textkit


def new_game_text(args):
    require_saved(args.decomp)
    check, textkit = game_text_tools()
    name = args.name.upper()
    name = name[len("MOD_GAME_TEXT_"):] if name.startswith("MOD_GAME_TEXT_") else name
    if not re.fullmatch(r"[A-Z][A-Z0-9]*(_[A-Z0-9]+)*", name) or name == "ENUM_END":
        die(f"{args.name}: a line's name is upper case (KENDO_HELLO: MOD_GAME_TEXT_KENDO_HELLO), not ENUM_END")
    actor = args.actor if args.actor.startswith("ACTOR_") else f"ACTOR_{args.actor.upper()}"
    if not re.fullmatch(r"0x[0-9A-Fa-f]{1,4}", args.id):
        die(f"--id {args.id}: the first message's id in hex (0x2710), as its actor's source names it")
    first, count = int(args.id, 16), args.count
    if count < 1:
        die("--count: 1 or more")
    lines, errors = check.game_text_lines(MOD)
    if errors:
        die("; ".join(errors))
    if any(line[0] == name for line in lines):
        die(f"MOD_GAME_TEXT_{name} already has a line in src/mod_game_texts.def")
    why = check.source_error(args.decomp, actor, first)
    if why:
        die(why)
    # With the ROM's text: every id of it a game message, one box run ending there (numbers only, never a word)
    shapes = textkit.game_shapes(args.decomp)
    if shapes is None:
        print(f"new-game-text: no extracted ROM ({rel(args.decomp / textkit.GAME_TEXT)}): its messages are checked "
              "once a build has extracted it (scripts/build.sh runs tools/check_game_text_ids.py)")
    else:
        bad = [why for why in (check.shape_errors(i, shapes) for i in range(first, first + count)) if why]
        if bad:
            die(f"MOD_GAME_TEXT_{name} can't be shown by a PICKED line:\n  " + "\n  ".join(bad))
        for i in range(first, first + count):
            s = shapes[i]
            print(f"  0x{i:04X} (+{i - first}): box type 0x{s['type']:X}, {s['boxes']} box(es) of "
                  f"{', '.join(map(str, s['lines']))} line(s), last code {s['last'] or 'none'}")
    about = args.about or f"{actor}'s own lines"
    changes = Changes()
    line = f"// {about}\nMOD_GAME_TEXT({name}, {actor}, 0x{first:04X}, {count})"
    changes.write(GAME_TEXTS, insert_def_line(changes.read(GAME_TEXTS), line + "\n", "a game text's line"))
    print(f"new-game-text: MOD_GAME_TEXT_{name} = 0x{first:04X}, {count} of {actor}'s own messages")
    changes.apply()
    next_steps([
        "Say what picks one of them in its comment line in src/mod_game_texts.def (MOD_GAME_TEXT_" + name +
        " + 2 x the day...), never what it says.",
        "Show it from a remake's talk: a SAY or ASK line whose text is MODTALK_TEXT_PICKED, after "
        f"ModTalk_Pick(&this->talk, MOD_GAME_TEXT_{name} + ...) each frame while no conversation is on "
        "(#include \"mod_game_text.h\"; src/mod_talk.h).",
        "Run scripts/check.sh (tools/check_game_text_ids.py: its actor's source, and with the ROM each message one box "
        "run).",
    ])


def list_game_texts(args):
    check, _ = game_text_tools()
    lines, errors = check.game_text_lines(MOD)
    if errors:
        die("; ".join(errors))
    print("The game's own lines by name, src/mod_game_texts.def (MOD_GAME_TEXT_*, shown by a talk's "
          "MODTALK_TEXT_PICKED line; tools/kit.py new-game-text adds one):")
    table([(f"MOD_GAME_TEXT_{n}", a, f"0x{f:04X}" + (f"-0x{f + c - 1:04X}" if c > 1 else ""), f"{c} message(s)")
           for n, a, f, c, _ in lines] or [("(none)", "")])
