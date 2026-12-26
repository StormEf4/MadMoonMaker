"""
list: the mod's lists, read from the lists themselves (LISTS, list_things).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


def table(rows, indent="  "):
    """Rows of cells, in columns (the last cell as it is)"""
    if not rows:
        return
    widths = [max(len(r[i]) for r in rows) for i in range(len(rows[0]) - 1)]
    for r in rows:
        print(indent + "  ".join(c.ljust(w) for c, w in zip(r, widths)) + "  " + r[-1])


def found(what, rows, where):
    if not rows:
        die(f"found no {what} in {where}: has its format changed? (tools/kit.py list reads it)")
    return rows


def item_lines():
    """(item, id, owned flag, fight rule, flags, module) of every line of src/mod_items.def, in order"""
    text = (MOD / "src/mod_items.def").read_text()
    out = []
    for m in re.finditer(r"^// [^\n]*?\((z_mod_\w+)\.c[^\n]*\n(?://[^\n]*\n)*MOD_ITEM\((ITEM_MOD_\w+), (0x[0-9A-Fa-f]+), "
                         r"(\w+),\s*(MOD_FIGHT_\w+), ([^,]+),", text, re.M):
        out.append((m.group(2), m.group(3), m.group(4), m.group(5), " ".join(m.group(6).split()), m.group(1)))
    return found("item lines", out, "src/mod_items.def")


def list_items(args):
    lines = item_lines()
    print(f"The pouch's items, src/mod_items.def ({len(lines)}; a line's place is its pouch slot and id, append only):")
    table([(i, d, f"{m}.c", owned, f"{fight.replace('MOD_FIGHT_', '').lower()}: {can}")
           for i, d, owned, fight, can, m in lines])
    nxt = ITEM_ID_FIRST + len(lines)
    print(f"Next id: 0x{nxt:02X} ({ITEM_ID_LAST - nxt + 1} left to 0x{ITEM_ID_LAST:02X}); tools/kit.py new-item takes it")


def list_abilities(args):
    text = (MOD / "src/code/z_mod_ability.c").read_text()
    rows = [(i, "MOD_ABILITY_ITEM", fight, can) for i, _, _, fight, can, _ in item_lines()]
    for m in re.finditer(r"^    \{ (MOD_ABILITY_\w+), (\w+), (MOD_FIGHT_\w+), ([^}]+)\},", text, re.M):
        rows.append((m.group(2), m.group(1), m.group(3), " ".join(m.group(4).split())))
    # The blades, from their lines in src/mod_blades.def (blade.py's blade_lines, a later part: looked up as it runs)
    rows += [(b["blade"], "MOD_ABILITY_BLADE", b["fight"], b["can"]) for b in blade_lines()]
    # The mod's ocarina songs, from their lines in src/mod_songs.def
    rows += [(line["song"], "MOD_ABILITY_SONG", line["fight"], " ".join(line["can"].split()))
             for _, line in song_tools()[0].song_lines(SONGS)[0]]
    # The songs of the game's taken, from their lines in src/mod_game_songs.def (a warp travels)
    check_songs = song_tools()[0]
    rows += [(line["name"], "MOD_ABILITY_GAME_SONG", line["fight"],
              "MOD_CAN_TRAVEL" if line["does"] == "MODSONG_WARP" else "0")
             for _, line in check_songs.song_lines(MOD / "src/mod_game_songs.def", "MOD_GAME_SONG",
                                                   check_songs.GAME_FIELDS)[0]]
    found("ability lines", rows, "src/code/z_mod_ability.c")
    print(f"The ability registry ({len(rows)} lines: z_mod_ability.c, the pouch's from src/mod_items.def, the blades' "
          "from src/mod_blades.def, the songs' from src/mod_songs.def, the game songs' from src/mod_game_songs.def):")
    table([(kind.replace("MOD_ABILITY_", "").lower(), ident, fight.replace("MOD_FIGHT_", "").lower(), can)
           for ident, kind, fight, can in rows])
    flags = re.findall(r"^#define (MOD_(?:(?:CAN|IS|HOLDS)_\w+|SINKS)) \(1 << (\d+)\)", (MOD / "src/mod_ability.h").read_text(),
                       re.M)
    print(f"Flags (src/mod_ability.h): {', '.join(n for n, _ in flags)}")


def list_flags(args):
    sys.path.insert(0, str(MOD / "tools"))
    import mod_flags  # noqa: E402

    rows = found("rows", mod_flags.ROWS, "tools/mod_flags.py")
    print(f"The save-flag registry, tools/mod_flags.py ({len(rows)} rows, week event bytes "
          f"{mod_flags.FIRST_BYTE}-{mod_flags.LAST_BYTE}):")

    def where(row):
        if row.kind == "field":
            return f"{row.byte}" if row.count == 1 else f"{row.byte}-{row.byte + row.count - 1}"
        return f"{row.byte}_{row.mask:02X}"

    table([(where(r), r.lifetime, r.owner, r.label(), r.what) for r in sorted(rows, key=lambda r: (r.byte, r.mask))])
    taken = mod_flags.taken_bits(rows)
    free = [f"{byte}_{1 << bit:02X}" for byte in range(mod_flags.FIRST_BYTE, mod_flags.LAST_BYTE + 1)
            for bit in range(8) if (byte, bit) not in taken and not (mod_flags.GAME_USES.get(byte, 0) & (1 << bit))]
    print(f"Free week event bits ({len(free)}): {', '.join(free) or 'none'}")
    places = mod_flags.PLACES
    print(f"Place flags, modSave.placeFlags ({len(places)} rows; a ModFlag of kind MOD_FLAG_SAVED, mod_event.h):")
    if places:
        table([(f"{r.bit}", r.lifetime, r.owner, r.name, r.what) for r in sorted(places, key=lambda r: r.bit)])
    free = [f"{lifetime} {mod_flags.runs(mod_flags.free_places(places, lifetime)) or 'none'}"
            for lifetime in mod_flags.PLACE_LIFETIMES]
    print("Free place flags: " + "; ".join(free))
    save = (MOD / "src/mod_save.h").read_text()
    m = re.search(r"typedef struct ModSave \{\n(.*?)\n\} ModSave;", save, re.S)
    fields = re.findall(r"/\* (0x[0-9A-Fa-f]+) \*/ \w+ (\w+)(?:\[(0x[0-9A-Fa-f]+|\d+)\])?;", m.group(1) if m else "")
    found("fields", fields, "src/mod_save.h's ModSave")
    version = re.search(r"#define MOD_SAVE_VERSION (\d+)", save)
    print(f"SaveInfo.modSave (src/mod_save.h, MOD_SAVE_VERSION {version.group(1) if version else '?'}): "
          + ", ".join(f"{off} {name}" + (f"[{count}]" if count else "") for off, name, count in fields)
          + " (new saved state takes bytes from the end of unused)")


def list_text(args):
    data = (MOD / "assets/text/mod_message_data.h").read_text()
    ids = [int(m, 16) for m in re.findall(r"DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)", data)]
    found("messages", ids, "assets/text/mod_message_data.h")
    names = {}
    for f in sorted((MOD / "src").rglob("*.[ch]")):
        for name, value in re.findall(r"^#define (\w+) +(0x3[Ee][0-9A-Fa-f]{2})\b", f.read_text(), re.M):
            names.setdefault(int(value, 16), []).append(f"{name} ({rel(f)})")
    print(f"The mod's messages, assets/text/mod_message_data.h ({len(ids)} of 0x{TEXT_IDS.start:04X}-"
          f"0x{TEXT_IDS.stop - 1:04X}):")
    table([(f"0x{i:04X}", ", ".join(names.get(i, ["(no define)"]))) for i in sorted(ids)])
    free = [i for i in TEXT_IDS if i not in ids]
    print(f"Free ids: {len(free)}" + (f", from 0x{free[0]:04X} (tools/kit.py new-text takes the first)" if free else ""))
    # Tatl's hints on bosses: a hint id names the message 0x1900 plus it (ModTatl_SetHint; a boss's ModBoss_SetTatlHint)
    hints = {}
    for f in sorted((MOD / "src").rglob("*.[ch]")):
        for name, value in re.findall(r"^#define (MOD_\w+_HINT_\w+) +(0x[0-9A-Fa-f]{2})\b", f.read_text(), re.M):
            hints.setdefault(int(value, 16), []).append(f"{name} ({rel(f)})")
    print("Tatl's hints (hint ids 0x65-0xFE, each the message 0x1900 plus it: tools/kit.py new-text --tatl-hint):")
    table([(f"0x{i:02X}", ", ".join(hints[i]) + ("" if 0x1900 + i in ids else ": no message!")) for i in sorted(hints)])
    print(f"Free hint ids: from 0x{next(i for i in range(0x65, 0xFF) if i not in hints):02X}")


def list_owners(args):
    text = (MOD / "src/code/z_mod_input.c").read_text()
    rows = re.findall(r"^    /\* (MODINPUT_OWNER_\w+) \*/ MODINPUT_OWNER_LINE\((\d+), (\w+), \"([^\"]*)\"\),", text,
                      re.M)
    found("owners", rows, "sOwners (src/code/z_mod_input.c)")
    print("The input arbiter's owners, sOwners in src/code/z_mod_input.c (a higher priority wins a button; 0 only "
          "takes, with no claim; \"takes over\": it takes Link's controls over, ModInput_TakenOver):")
    table([(p, o, what + (" (takes over)" if "TAKES_OVER" in flags else ""))
           for o, p, flags, what in sorted(rows, key=lambda r: -int(r[1])) if o != "MODINPUT_OWNER_NONE"])


def list_modules(args):
    text = (MOD / "src/code/z_mod_hooks.c").read_text()
    points = re.findall(r"MODHOOK_(\w+),", re.search(r"typedef enum ModHookPoint \{\n(.*?)\n\} ModHookPoint;",
                                                  (MOD / "src/mod_hooks.h").read_text(), re.S).group(1))
    body = re.search(r"static const ModHook sModules\[\] = \{\n(.*?)\n\};", text, re.S)
    body = re.sub(r"/\*.*?\*/|//[^\n]*", "", body.group(1) if body else "", flags=re.S)
    rows = re.findall(r"MOD_MODULE\(\"(\w+)\"\)((?:(?!MOD_MODULE).)*)", body, re.S)
    found("modules", rows, "sModules (src/code/z_mod_hooks.c)")
    print(f"The lifecycle dispatcher's modules, sModules in src/code/z_mod_hooks.c ({len(rows)}, run in this order at "
          "each point):")
    out = []
    for name, cells in rows:
        at = re.findall(r"MODHOOK_AT\((\w+), *\w+\)", cells)
        if re.sub(r"MODHOOK_AT\(\w+, *\w+\)|[\s,]", "", cells):
            die(f"sModules' row {name}: only MODHOOK_AT(point, function) entries follow its MOD_MODULE line")
        for p in at:
            if p not in points:
                die(f"sModules' row {name}: {p} isn't a point of mod_hooks.h's (ModHookPoint)")
        if [points.index(p) for p in at] != sorted(set(points.index(p) for p in at)):
            die(f"sModules' row {name}: its points out of the points' order, or one twice ({', '.join(at)}): "
                f"ModHooks_Frame runs a row's onSceneSettled, frameInput and onDied as its entries come")
        out.append((name, ", ".join(at) or "(none: called by others)"))
    table(out)


def list_traits(args):
    names = re.findall(r"^#define (MOD_ACTOR_\w+) \(1 << \d+\) *// *(.*)$", (MOD / "src/mod_actor.h").read_text(), re.M)
    text = (MOD / "src/code/z_mod_actor.c").read_text()
    aliases = dict(re.findall(r"^#define (\w+) (MOD_ACTOR_\w+)$", text, re.M))
    rows = re.findall(r"^    /\* (0x[0-9A-F]+) \*/ \{ (ACTOR_\w+), (\w+), (\w+), ([^}]+?) \},\s*(?://\s*(.*))?$", text,
                      re.M)
    found("rows", rows, "sActorTraits (src/code/z_mod_actor.c)")
    print(f"The actor traits, src/mod_actor.h (asked with ModActor_Has; {len(rows)} rows in src/code/z_mod_actor.c):")
    for trait, what in names:
        short = [s for s, full in aliases.items() if full == trait]
        who = [f"{actor}" + (f" ({params})" if mask != "0" else "") for _, actor, mask, params, traits, _ in rows
               if set(short + [trait]) & set(t.strip() for t in traits.split("|"))]
        print(f"  {trait}{' (' + short[0] + ')' if short else ''}: {what}")
        print(textwrap.fill(", ".join(who) or "none", 116, initial_indent="      ", subsequent_indent="      "))


def list_songs(args):
    table_text = sequence_table_text(args.decomp)
    lines = re.findall(r"^DEFINE_SEQUENCE(?:_PTR)?\s*\(([^)]*)\)", table_text, re.M)
    found("sequences", lines, f"{args.decomp / SEQUENCE_TABLE} and {MOD_SEQUENCE_TABLE}")
    mod = [(f"0x{i:02X}", [c.strip() for c in line.split(",")]) for i, line in enumerate(lines)
           if i >= VANILLA_SEQUENCES]
    print(f"The mod's songs, in the sequence table from 0x{VANILLA_SEQUENCES:02X} (src/mod_sequence_table.h; "
          "spec/mod_sequences.inc lists their files):")
    table([(i, c[1], c[-1] if c[-1] != "0" else "no restore") for i, c in mod] if mod else [("(none)", "")])
    print(f"Free sequence slots: {SEQUENCE_SLOTS - len(lines)} (seqLoadStatus in z64audio.h)")


def list_music(args):
    text = (MOD / "src/code/z_mod_music.c").read_text()
    rows = re.findall(r"^    /\* (MODMUSIC_OWNER_\w+) \*/ \{ (\d+), ([^\"]+?)\s+MODMUSIC_WHAT\(\"([^\"]*)\"\) \},", text,
                      re.M)
    found("owners", rows, "sOwners (src/code/z_mod_music.c)")
    print("The music arbiter's owners, sOwners in src/code/z_mod_music.c (of those that want the main music, the "
          "highest priority has it):")
    table([(p, o, " ".join(flags.replace("MODMUSIC_", "").lower().split()) if flags.strip() != "0" else "-", what)
           for o, p, flags, what in sorted(rows, key=lambda r: -int(r[1])) if o != "MODMUSIC_OWNER_NONE"])


LISTS = {"items": list_items, "abilities": list_abilities, "flags": list_flags, "text": list_text,
         "owners": list_owners, "modules": list_modules, "traits": list_traits, "songs": list_songs,
         "music": list_music, "places": list_places, "solids": list_solids, "scenes": list_scenes}
# The quest log's quests and the minigames (6.10)
LISTS.update({"quests": list_quests, "games": list_games})
LISTS.update({"sfx": list_sfx, "instruments": list_instruments})  # The mod's own sounds (6.8)
LISTS.update({"game-texts": list_game_texts})  # The game's own lines by name
LISTS.update({"pool": list_pool})  # The item pool


def list_things(args):
    for name in (LISTS if args.what == "all" else [args.what]):
        LISTS[name](args)
        if args.what == "all":
            print()
