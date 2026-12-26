# The player's manual (docs/guide/): the flag every command that makes a thing the player meets takes, so the thing's
# entry is filed where it belongs in the booklet's flow, and the `manual` command (docs/adding-things.md, "The
# player's manual"; tools/manualkit.py has the chapters, slots and markers, tools/check_manual.py checks them).
#
#   --side pre|post|both    which part of the adventure it belongs to: first part (before the Moon falls), Post
#                           Changed (the changed day) or both. Required.
#   --manual PLACE          where its entry goes: items, blades, songs, masks, main, missions, bosses, secrets or
#                           appendix (each command has its own default), or none for a piece the player never meets
#                           by itself (an actor of kind prop, itemaction, solid or blade_fx only)
#   --manual-after HEADING  its entry right after that entry of the place's chapter, where it reads best, instead of
#                           at the end of the place
#   --walkthrough yes|no    a step of the walkthrough too (yes for main, missions and bosses), at the end of its side's
#                           part or --walkthrough-after HEADING
#
# Every entry starts as a stub with a todo marker, which tools/check_manual.py refuses until it's written in the
# booklet's voice: the kit files it, the writer writes it.

import manualkit  # noqa: E402

# The commands that make a thing the player meets: (its marker's kind and key, its default place) from its arguments
NO_MANUAL_KINDS = ("prop", "itemaction", "solid", "blade_fx")


def _actor_manual(args):
    if args.kind in ("boss", "room_boss"):
        return "boss", args.name, "bosses"
    place = {"enemy": "bosses", "npc": "missions", "event": "missions", "minigame": "missions"}.get(args.kind)
    return "actor", args.name, place


def _prefixed(prefix, name):
    """A line's name with its prefix, given with it or without (new-item takes ITEM_MOD_X or X alike)"""
    name = name.upper()
    return name if name.startswith(prefix) else prefix + name


MANUAL_COMMANDS = {
    "new-actor": _actor_manual,
    "new-item": lambda a: ("item", _prefixed("ITEM_MOD_", a.name), "items"),
    "new-quest": lambda a: ("quest", f"MOD_QUEST_{a.name}", "missions"),
    "new-song": lambda a: ("song", f"MOD_SONG_{a.name}", "songs"),
    "new-blade": lambda a: ("blade", f"MOD_BLADE_{a.name}", "blades"),
    "new-devtool": lambda a: ("devtool", f"MOD_DEV_{a.name}", "appendix"),
    # (its line's name, mod_<name>, as scene_name makes it)
    "new-scene": lambda a: ("scene", a.name.lower() if a.name.lower().startswith("mod_") else f"mod_{a.name.lower()}",
                            "missions"),
}


def add_manual_arguments(commands):
    """The manual flag, on each command of MANUAL_COMMANDS and on `manual` (its --add)"""
    for name, parser in commands.choices.items():
        if name not in MANUAL_COMMANDS and name != "manual":
            continue
        g = parser.add_argument_group("the player's manual (docs/guide/; docs/adding-things.md, \"The player's "
                                      "manual\")")
        g.add_argument("--side", choices=manualkit.SIDES, help="which part of the adventure it belongs to: pre "
                       "(first part, before the Moon falls), post (second part, the changed day) or both")
        g.add_argument("--manual", metavar="PLACE", help="where its entry goes: " + ", ".join(manualkit.PLACES)
                       + " (this command's own by default), or none for an actor the player never meets by itself")
        g.add_argument("--manual-after", metavar="HEADING", help="its entry right after this one of the place's "
                       "chapter, where it reads best")
        g.add_argument("--manual-title", metavar="TITLE", help="its entry's heading (from its name by default)")
        g.add_argument("--walkthrough", choices=("yes", "no"), help="a step of the walkthrough too (yes for main, "
                       "missions and bosses)")
        g.add_argument("--walkthrough-after", metavar="HEADING", help="its walkthrough step after this heading")
        # The kit's own runs: the trial's (a checkout thrown away) and a part of another command's thing (a song's
        # teacher, whose entry is the song's)
        g.add_argument("--manual-by-kit", choices=("trial", "part"), help=argparse.SUPPRESS)


def manual_plan(args):
    """Before the command writes anything: what its entry will be, or None; dies on a flag that can't be followed"""
    make = MANUAL_COMMANDS.get(args.command)
    if not make or getattr(args, "manual_by_kit", None):
        return None
    # A mod with no manual (no docs/guide/) files no entry
    if not manualkit.GUIDE.is_dir():
        return None
    kind, key, default = make(args)
    place = args.manual or default
    if place == "none":
        if args.command != "new-actor" or args.kind not in NO_MANUAL_KINDS:
            die(f"--manual none: {args.command} makes something the player meets, so it has an entry in the manual "
                "(--manual " + "|".join(manualkit.PLACES) + ")")
        return None
    if place is None:
        die(f"{args.command} --kind {args.kind}: say whether the player meets it, with --manual PLACE (its entry: "
            + ", ".join(manualkit.PLACES) + ") or --manual none (a piece of something else)")
    if place not in manualkit.PLACES:
        die(f"--manual {place}: one of " + ", ".join(manualkit.PLACES) + ", or none")
    if not args.side:
        die(f"{args.command}: --side pre|post|both, the part of the adventure it belongs to (first part: before the "
            "march and the Moon are beaten; second part: the changed day after), for its entry in the manual")
    file, slot = manualkit.place_of(place, args.side)
    title = args.manual_title or manualkit.heading_title(kind, key)
    if re.search(r"[\n\r]|-->", title):
        die(f"--manual-title {title!r}: one line of plain words")
    extra = []
    if args.command == "new-song" and getattr(args, "teacher", None):
        extra.append(f"<!-- manual: actor {args.teacher} side={args.side} -->")
    stub = manualkit.entry_stub(kind, key, args.side, title, extra)
    text = (manualkit.GUIDE / file).read_text(encoding="utf-8")
    for name, line, k, rest in manualkit.markers():
        if k == kind and rest and rest[0] == key:
            die(f"{kind} {key} already has an entry in the manual, docs/guide/{name}:{line}")
    try:
        new = (manualkit.insert_after(text, args.manual_after, stub) if args.manual_after
               else manualkit.insert_at_slot(text, slot, stub))
    except ValueError as e:
        die(f"the manual, docs/guide/{file}: {e}")
    writes = {file: new}
    walk = args.walkthrough == "yes" or (args.walkthrough is None and place in manualkit.WALKED)
    if walk:
        wfile, wslot = manualkit.WALKTHROUGH["post" if args.side == "post" else "pre"]
        wtext = writes.get(wfile) or (manualkit.GUIDE / wfile).read_text(encoding="utf-8")
        wstub = manualkit.walk_stub(kind, key, title)
        try:
            writes[wfile] = (manualkit.insert_after(wtext, args.walkthrough_after, wstub) if args.walkthrough_after
                             else manualkit.insert_at_slot(wtext, wslot, wstub))
        except ValueError as e:
            die(f"the walkthrough, docs/guide/{wfile}: {e}")
    return {"writes": writes, "title": title, "file": file, "walk": walk, "kind": kind, "key": key}


def manual_write(plan):
    """After the command has written its thing: its entry (and walkthrough step) in the manual"""
    if not plan:
        return
    for file, text in plan["writes"].items():
        (manualkit.GUIDE / file).write_text(text, encoding="utf-8")
    print(f"The manual: {plan['kind']} {plan['key']}'s entry \"{plan['title']}\" in docs/guide/{plan['file']}"
          + (", and its walkthrough step in docs/guide/06-walkthrough.md" if plan["walk"] else "")
          + ". Write them in the booklet's voice and take out their todo markers (tools/check_manual.py refuses them "
            "until then).")


def manual(args):
    """tools/kit.py manual: the manual's outline (its chapters' entries, their sides, what's still a stub), --stamp to
    sum README.md's sections into their readme markers, --add for an entry of something made without a command
    (a feature)"""
    if args.stamp:
        sections = manualkit.readme_sections()
        changed = 0
        for name in ["README.md"] + manualkit.CHAPTER_FILES:
            path = manualkit.GUIDE / name
            text = path.read_text(encoding="utf-8")

            def stamp(m):
                nonlocal changed
                ws = manualkit.words(m.group(1))
                if ws[0] != "readme" or len(ws) < 2 or ws[1] not in sections:
                    return m.group(0)
                new = f'<!-- manual: readme "{ws[1]}" sum={manualkit.section_sum(sections[ws[1]])} -->'
                changed += new != m.group(0)
                return new

            new = re.sub(r"<!--\s*manual:\s*(readme .*?)\s*-->", stamp, text)
            if new != text:
                path.write_text(new, encoding="utf-8")
        print(f"manual --stamp: {changed} readme marker(s) stamped with their README section's sum")
        return
    if args.add:
        kind, key = args.add
        if kind not in manualkit.ENTRY_KINDS:
            die(f"--add {kind}: one of " + ", ".join(manualkit.ENTRY_KINDS))
        args.command, args.manual_by_kit = "manual", None
        MANUAL_COMMANDS["manual"] = lambda a: (kind, key, None)
        args.manual = args.manual or die("--add: --manual PLACE, where its entry goes")
        manual_write(manual_plan(args))
        return
    by_file = {}
    for name, line, kind, rest in manualkit.markers():
        by_file.setdefault(name, []).append((line, kind, rest))
    todo = 0
    for name in ["README.md"] + manualkit.CHAPTER_FILES:
        entries = [(n, k, r) for n, k, r in by_file.get(name, []) if k in manualkit.ENTRY_KINDS + ("todo", "slot")]
        print(f"docs/guide/{name}")
        for line, kind, rest in entries:
            if kind == "todo":
                todo += 1
                print(f"  {line:4}  (a stub: still to write)")
            elif kind == "slot":
                print(f"  {line:4}  -- slot: {' '.join(rest)} --")
            else:
                print(f"  {line:4}  {kind} {rest[0]}  {manualkit.attrs(rest).get('side', '?')}")
    print(f"{todo} stub(s) still to write" if todo else "Every entry is written.")
