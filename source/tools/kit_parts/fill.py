"""
new-foreign: a piece of another game, filled by the patcher from the player's own ROM (src/mod_foreign.def; tools/foreign.py).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""
FOREIGN_DEFS = MOD / "src/mod_foreign.def"
FOREIGN_END = "// (The end of the list: tools/kit.py new-foreign adds new lines above this one)"
FOREIGN_KINDS = {"object": "MOD_FOREIGN_OBJECT", "data": "MOD_FOREIGN_DATA", "sample": "MOD_FOREIGN_SAMPLE",
                 "book": "MOD_FOREIGN_BOOK"}


def new_foreign(args):
    require_saved(args.decomp)
    name = args.name
    if not re.fullmatch(r"(oot|sm64)_[a-z0-9_]+", name):
        die(f"{name}: a piece's name is lower case, after its game: oot_<what> or sm64_<what>")
    if not name.startswith(args.source + "_"):
        die(f"{name}: a piece of {args.source}'s is named {args.source}_<what>")
    if args.source == "sm64" and (args.kind == "scene" or args.reads or args.draw or args.model):
        die("--from sm64: an object (a body: sm64.BodyPiece), a data piece (Mario's animations: sm64.AnimPiece) or a "
            "voice (sm64.VoicePiece), with no --reads, --draw or --model")
    if (args.kind == "voice") != bool(args.samples):
        die("--kind voice takes --samples SHORT=SAMPLE,... (and --bank N), and only it does")
    sys.path.insert(0, str(MOD / "tools"))
    import foreign  # noqa: E402
    from romio import oot  # noqa: E402

    if args.kind == "scene":
        return new_foreign_scene(args, name, foreign, oot)
    if args.kind == "voice":
        return new_foreign_voice(args, name, foreign)
    if not args.object:
        die(f"--kind {args.kind}: --object OBJECT_X, the other game's object it's made from")
    model = None
    if args.model:
        model = MOD / args.model
        if args.kind != "object" or not re.fullmatch(r"tools/gen_[a-z0-9_]+_model\.py", args.model):
            die("--model tools/gen_<what>_model.py: the modelkit generator of the mod's own data beside an object's "
                "hole (--kind object)")
        if model.exists():
            die(f"{args.model} already exists")
    if args.source == "sm64":
        if args.object != "MODEL_MARIO":
            die(f"--object {args.object}: Super Mario 64's pieces are read from MODEL_MARIO (his body and animations)")
    else:
        try:
            oot.lookup(oot.OBJECT_NAMES, args.object, "object")
        except oot.OotError as e:
            die(str(e))
    lines = foreign.lines(MOD)
    if any(ln.name == name for ln in lines):
        die(f"{name} is already a line of src/mod_foreign.def")
    about = args.about or (f"Ocarina of Time's {args.object.lower()}" if args.source == "oot" else
                           f"Super Mario 64's {args.object.lower()}")
    upper = name.upper()
    changes = Changes()
    text = changes.read(FOREIGN_DEFS)
    end = text.find(FOREIGN_END)
    if end < 0:
        die("can't find the end of src/mod_foreign.def's lines")
    target = f"OBJECT_MOD_{upper}" if args.kind == "object" else "0"
    if args.part_of:
        part = [ln for ln in lines if ln.name == args.part_of]
        if args.kind != "data" or not part or part[0].kind != "object":
            die(f"--part-of {args.part_of}: a data piece is part of an object piece of src/mod_foreign.def")
        target = part[0].target
    # Its size a stand-in until tools/foreign.py write sets the program's
    line = f"DEFINE_FOREIGN({name}, MOD_FOREIGN_{upper}, {FOREIGN_KINDS[args.kind]}, {target}, 0x10)"
    changes.write(FOREIGN_DEFS, text[:end].rstrip("\n") + f"\n\n// {about}\n{line}\n\n" + text[end:])
    reads = ", ".join(f"{int(s, 0)}: \"{o}\"" for s, o in (r.split("=") for r in args.reads or []))
    segs = [str(int(s, 0)) for s in (args.draw.split(",") if args.draw else [])]
    draw = segs[0] + "," if len(segs) == 1 else ", ".join(segs)
    model_line = (f"# The mod's own data beside its hole, linked after it in its object (its generator)\n"
                  f"MODEL = \"{args.model}\"\n") if model else ""
    if args.source == "sm64":
        changes.new(MOD / "tools/fills" / f"{name}.py",
                    render("foreign_sm64.py.in", {"NAME": name, "UPPER": upper, "ABOUT": about}, kind=args.kind))
    else:
        changes.new(MOD / "tools/fills" / f"{name}.py",
                    render("foreign.py.in", {"NAME": name, "UPPER": upper, "OBJECT": args.object, "ABOUT": about,
                                             "READS": reads, "DRAW": draw, "MODEL_LINE": model_line}))
    runs = [("hole", name), ("hole-header", name)] if args.kind == "object" else [("hole", name), ("spec",)]
    model_runs = []
    if model:
        folder = MOD / "src/objects" / f"object_mod_{name}"
        changes.new(model, render("foreign_model.py.in", {
            "PIECE": name, "ABOUT": about, "SEGMENT": f"object_mod_{name}", "OID": f"OBJECT_MOD_{upper}",
            "PREFIX": f"gMod{pascal(name)}", "SCRIPT": model.name}))
        for flag, suffix in (("--object", ".c"), ("--header", ".h")):
            out = folder / f"object_mod_{name}_model{suffix}"
            check_line(changes, f"{model.name} {flag} {name}", out)
            model_runs.append((model, flag, name, out))
    if args.kind == "object":
        import import_model  # noqa: E402

        segment, oid = f"object_mod_{name}", f"OBJECT_MOD_{upper}"
        if oid in [l[1] for l in import_model.object_lines(MOD)]:
            die(f"{oid} is already a line of src/mod_objects.def")
        objects = changes.read(OBJECT_DEFS)
        oend = objects.find(import_model.OBJECTS_END)
        changes.write(OBJECT_DEFS, objects[:oend].rstrip("\n") + f"\n\n// {about}: a piece of another game's hole "
                      f"(src/mod_foreign.def's {name})\nDEFINE_MOD_OBJECT({segment}, {oid})\n\n" + objects[oend:])
        sizes = MOD / "tools/check_sizes.py"
        changes.write(sizes, object_budget_line(changes.read(sizes), segment, START_OBJECT_BUDGET))
    print(f"new-foreign: {name}")
    changes.apply()
    for run in runs:
        out = foreign_path(foreign.line(name, MOD), run[0])
        print("  " + run_tool("tools/foreign.py", *run, *( [out] if out else [])))
    for run in model_runs:
        print("  " + run_tool(*run))
    if args.kind == "object":
        print("  " + run_tool("tools/import_model.py", "--spec", OBJECT_SPEC))
    next_steps(([
        f"Build the mod's own data beside the hole in {args.model} on tools/modelkit.py (anything laid over the piece "
        "standing off it at least a twentieth of its size), then run it again (--object and --header)."] if model
        else []) + [
        (f"List its roots in tools/fills/{name}.py (the display lists, collision, skeletons and ranges the code names: "
         f"tools/kit.py oot object {args.object} and oot dl show them), and the other objects its lists read through a "
         "segment (reads) and the segments its drawing actor sets (draw)." if args.source == "oot" else
         f"Fill in tools/fills/{name}.py: its cases and lists (tools/kit.py sm64 geo shows them), or its animations' "
         "def."),
        f"With your {'OoT' if args.source == 'oot' else 'SM64'} ROM: tools/foreign.py write {name} (its program, tools/fills/{name}.fill, its size in "
        f"src/mod_foreign.def, its header src/foreign/{name}.h), then tools/foreign.py table.",
        f"Use it only where the code has asked ModForeign_Has(MOD_FOREIGN_{upper}) (mod_foreign.h): an actor that "
        f"asks for its object (ModObject_Request) never comes without it, and a quest's step asks before it sets any "
        "flag.",
        f"A step in the trial route (tools/playtest/route.py) with needs=(\"{args.source}\",), and its absent case.",
        "Run scripts/check.sh (tools/check_foreign.py), and a build with MOD_OOT_ROM set (it fills and checks it).",
    ])


def new_foreign_voice(args, name, foreign):
    """new-foreign NAME --from sm64 --kind voice --bank N --samples SHORT=SAMPLE,...: a sample line and a book line for
    each sample, their holes the placeholders tools/gen_soundfont.py writes for the instruments that name them"""
    if args.source != "sm64" or args.bank is None:
        die("--kind voice: --from sm64 --bank N (a voice's samples are read from Mario 64's sound banks)")
    samples = []
    for item in args.samples.split(","):
        short, _, sample = item.partition("=")
        # A sample of another bank than --bank: BANK:SAMPLE (Mario's other voice lines, bank 10: waaa=10:waaaooow)
        bank, _, sample = sample.rpartition(":")
        if (not re.fullmatch(r"[a-z0-9]+", short) or not re.fullmatch(r"[a-z0-9_]+", sample)
                or not re.fullmatch(r"(\d+)?", bank)):
            die(f"--samples {item!r}: SHORT=SAMPLE or SHORT=BANK:SAMPLE, SHORT lower case letters and digits "
                "(hoo=jump_hoo, waaa=10:waaaooow)")
        samples.append((short, sample, int(bank) if bank and int(bank) != args.bank else None))
    if len({s for s, _n, _b in samples}) != len(samples):
        die("--samples: each short name once")
    lines = foreign.lines(MOD)
    names = [n for s, _n, _b in samples for n in (f"{name}_{s}", f"{name}_{s}_book")]
    taken = [n for n in names if any(ln.name == n for ln in lines)]
    if taken:
        die(f"{', '.join(taken)}: already lines of src/mod_foreign.def")
    target = "0"
    if args.part_of:
        part = [ln for ln in lines if ln.name == args.part_of]
        if not part or part[0].kind != "object":
            die(f"--part-of {args.part_of}: a voice is part of an object piece of src/mod_foreign.def")
        target = part[0].target
    about = args.about or "Super Mario 64's voice"
    changes = Changes()
    text = changes.read(FOREIGN_DEFS)
    end = text.find(FOREIGN_END)
    if end < 0:
        die("can't find the end of src/mod_foreign.def's lines")
    # Each size a stand-in until tools/foreign.py write sets the program's
    block = [f"// {about}: each sample's frames (in the mod's sample bank), then its book (in the mod's soundfont)"]
    for short, _sample, _bank in samples:
        upper = f"{name}_{short}".upper()
        block.append(f"DEFINE_FOREIGN({name}_{short}, MOD_FOREIGN_{upper}, MOD_FOREIGN_SAMPLE, {target}, 0x10)")
        block.append(f"DEFINE_FOREIGN({name}_{short}_book, MOD_FOREIGN_{upper}_BOOK, MOD_FOREIGN_BOOK, {target}, "
                     "0x40)")
    changes.write(FOREIGN_DEFS, text[:end].rstrip("\n") + "\n\n" + "\n".join(block) + "\n\n" + text[end:])
    # (Wrapped as the description's other lines are: under 120 columns, each line of them under the first's bracket)
    pairs, line = [], ""
    for item in (f'("{s}", "{n}")' if b is None else f'("{s}", "{n}", {b})' for s, n, b in samples):
        if line and len(line) + len(item) + 2 > 84:
            pairs.append(line + ",")
            line = ""
        line = f"{line}, {item}" if line else item
    pairs = "\n                            ".join(pairs + [line])
    changes.new(MOD / "tools/fills" / f"{name}.py",
                render("foreign_sm64.py.in", {"NAME": name, "UPPER": name.upper(), "ABOUT": about,
                                              "BANK": str(args.bank), "SAMPLES": pairs}, kind="voice"))
    print(f"new-foreign: {name} ({len(samples)} samples, {2 * len(samples)} lines)")
    changes.apply()
    next_steps([
        f"With your SM64 ROM: tools/foreign.py write {name} (the programs tools/fills/{name}_<short>.fill and "
        f"_book.fill, their sizes in src/mod_foreign.def, their headers), then tools/foreign.py table.",
        f"The instruments that play them (tools/kit.py new-instrument): each sample named in its SAMPLES "
        f"({', '.join(repr(n) for n in names[::2])}), then tools/gen_soundfont.py: their placeholders, zeros, are the "
        "holes.",
        f"Play them only where the code has asked ModForeign_Has(MOD_FOREIGN_{name.upper()}_<SHORT>) (mod_foreign.h).",
        "Run scripts/check.sh (tools/check_foreign.py, tools/check_sfx.py: the font within its room), and a build.",
    ])


def foreign_path(ln, what):
    """Where tools/foreign.py writes `what` of a line"""
    if what == "hole":
        return MOD / ln.hole_file
    if what == "hole-header":
        return MOD / (ln.hole_file[:-2] + ".h")
    if what == "spec":
        return MOD / "spec/mod_foreign.inc"
    return None


def foreign_draw_values(name, root=None):
    """new-actor --foreign's values (actor.c.in's @if foreign blocks): the piece (an object's, with its program and
    header written: tools/foreign.py write), the display list it draws (a dl root of its header: --root, else its
    first) and the segments its lists call into that its own game's actor set as it drew (its program's segment map
    but 6), each set to an empty list (gEmptyDL) before the list is drawn"""
    sys.path.insert(0, str(MOD / "tools"))
    import foreign  # noqa: E402

    try:
        ln = foreign.line(name, MOD)
        piece, _sources = foreign.program(ln, MOD)
    except foreign.ForeignError as e:
        die(f"--foreign {name}: {e}")
    if ln.kind != "object":
        die(f"--foreign {name}: a {ln.kind} piece; an actor draws a piece whose hole is an object (new-foreign ... "
            "--kind object)")
    dls = [r[0] for r in piece.roots if r[2] == "dl"]
    if not dls:
        die(f"--foreign {name}: its program has no display list among its roots")
    if root and root not in dls:
        die(f"--root {root}: not a display list of {name}'s ({', '.join(dls)})")
    draw = [s for s in range(16) if piece.segments >> s & 1 and s != 6]
    lines = ""
    if draw:
        names = " and ".join(str(s) for s in draw)
        lines = (f"    // Segment{'s' if len(draw) > 1 else ''} {names}: what its own game's actor set there as it drew "
                 "(its program's segment\n    // map): an empty list until this one sets what it needs\n" +
                 "".join(f"    gSPSegment(POLY_OPA_DISP++, 0x{s:02X}, gEmptyDL);\n" for s in draw))
    return {"FOREIGN": name, "OUPPER": name.upper(), "FROOT": root or dls[0], "FDRAW_SEGMENTS": lines}



def new_foreign_scene(args, name, foreign, oot):
    """new-foreign --kind scene: a scene of the mod's own made of the other game's scene (docs/adding-things.md, "A
    scene of another game's"): its scene line, its pieces' lines (the scene file's, then each room's), their
    description and the scene's, its title; with the ROM, the other game's spawns, halls and exits written into the
    description as a start, then its programs, headers and files"""
    scenekit = scene_tools()
    if not args.scene or not args.rooms:
        die("--kind scene: --scene SCENE_X (the other game's scene) and --rooms N,... (its rooms the mod keeps)")
    try:
        row = oot.lookup(oot.SCENE_NAMES, args.scene, "scene")
    except oot.OotError as e:
        die(str(e))
    try:
        rooms = [int(r, 0) for r in args.rooms.split(",")]
    except ValueError:
        die(f"--rooms {args.rooms}: the other game's room numbers, comma-separated (0,1)")
    if len(set(rooms)) != len(rooms) or not 1 <= len(rooms) <= scenekit.ROOMS_MAX:
        die(f"--rooms {args.rooms}: one to {scenekit.ROOMS_MAX} rooms, each once")
    mod_scene, count = scene_name("mod_" + name.split("_", 1)[1], scenekit, args.decomp)
    upper = name.upper()
    if any(ln.name == name or ln.target == f"SCENE_{mod_scene.upper()}" for ln in foreign.lines(MOD)):
        die(f"{name} (or a piece of SCENE_{mod_scene.upper()}) is already a line of src/mod_foreign.def")
    about = args.about or f"Ocarina of Time's {args.scene.lower()}"
    title = f"MOD_SCENE_TEXT_{mod_scene[4:].upper()}_TITLE" if args.title else "0"
    pieces = [name] + [f"{name}_room_{r}" for r in rooms]
    # With the ROM: the other game's spawns (standing, each named SPAWN_<n> until it's given its own), its ways between
    # the rooms kept (a hall each) and its floors' exits (each out to South Clock Town until it leads elsewhere), and
    # each room's echo: a start, every number a place or a count (derived), checked again by oot scene --check
    reader = foreign.Reader(foreign.rom_paths(args))
    spawn_lines, door_lines, exits, echoes = [], [], 1, {}
    if reader.has("oot"):
        found = reader.get("oot").scene(args.scene)
        for s in found.spawns():
            if s.index < len(found.spawns()):
                room = next((e[1] for e in found.entrances() if e[0] == s.index), None) if hasattr(found, "entrances") \
                    else None
                if room in rooms:
                    yaw = round((s.rot[1] & 0xFFFF) * 360 / 0x10000) % 360
                    spawn_lines.append(f"            Spawn({s.pos}, yaw={yaw}, room={rooms.index(room)}, "
                                       f"mode=\"PLAYER_START_MODE_B\", title_card={not spawn_lines}, "
                                       f"name=\"SPAWN_{s.index}\"),")
        for d in found.transition_places():
            if d.front in rooms and d.back in rooms:
                yaw = round((d.yaw & 0xFFFF) * 360 / 0x10000) % 360
                door_lines.append(f"Door(\"hall\", {d.pos}, {yaw}, ({rooms.index(d.front)}, {rooms.index(d.back)}))")
        col = found.collision()
        exits = max([1] + [e for e in col.exits()]) if col else 1
        for r in rooms:
            echo = [c for c in oot.commands(found.room(r).data, 0, oot.ROOM_SEGMENT) if c.code == 0x16]
            echoes[r] = echo[0].d2 & 0xFF if echo else 0
    if not spawn_lines:
        spawn_lines = ["            Spawn((0, 0, 0), yaw=0, room=0, mode=\"PLAYER_START_MODE_B\", name=\"ENTRY\"),"]
    room_lines = [f"            ForeignRoom(\"{p}\", echo={echoes.get(r, 0)}),  # its room {r}"
                  for p, r in zip(pieces[1:], rooms)]
    values = {"NAME": name, "SCENE": args.scene, "ABOUT": about, "MOD_SCENE": mod_scene,
              "MOD_UPPER": mod_scene[4:].upper(), "ROOM_NAMES": ", ".join(pieces[1:]),
              "ROOMS": ", ".join(str(r) for r in rooms) + ("," if len(rooms) == 1 else ""),
              "ROOM_LINES": "\n".join(room_lines), "SPAWN_LINES": "\n".join(spawn_lines),
              "EXIT_LINES": ", ".join(["entrance(\"SOUTH_CLOCK_TOWN\", 0)"] * exits),
              "DOOR_LINES": ", ".join(door_lines),
              "TINT_LINES": ", ".join(f"ForeignTint(0x{s:X}, (255, 255, 255, 255))" for s in oot.SCENE_DRAW)}
    changes = Changes()
    runs = start_scene(changes, scenekit, mod_scene, about, title, render("foreign_scene.py.in", values), len(rooms),
                       draw=scenekit.MAT_ANIM)
    text = changes.read(FOREIGN_DEFS)
    end = text.find(FOREIGN_END)
    if end < 0:
        die("can't find the end of src/mod_foreign.def's lines")
    # Its sizes stand-ins until tools/foreign.py write sets the programs'
    block = "".join(f"// {about}: {'its scene file (the collision, the light settings, the textures)' if p == name else f'its room {r}'}\n"
                    f"DEFINE_FOREIGN({p}, MOD_FOREIGN_{p.upper()}, MOD_FOREIGN_SCENE, SCENE_{mod_scene.upper()}, 0x10)\n\n"
                    for p, r in zip(pieces, [None] + rooms))
    changes.write(FOREIGN_DEFS, text[:end].rstrip("\n") + "\n\n" + block + text[end:])
    changes.new(MOD / "tools/fills" / f"{name}.py", render("foreign_scene_fill.py.in", values))
    if args.title:
        scene_title(args, mod_scene, title, about)
    print(f"new-foreign: {name} ({len(pieces)} pieces: {', '.join(pieces)}), the scene {mod_scene}, "
          f"SCENE_{mod_scene.upper()} 0x{scenekit.FIRST_MOD_SCENE + count:02X}"
          + (f", its title {title}" if args.title else ", no title card"))
    changes.apply()
    written = False
    if reader.has("oot"):
        print("  " + run_tool("tools/foreign.py", "write", name).replace("\n", "\n  "))
        print("  " + run_tool("tools/foreign.py", "table", str(MOD / foreign.TABLE_C)))
        run_scene_files(mod_scene, len(rooms), runs)
        written = True
    next_steps([step for step in [
        f"Make its parts in tools/scenes/{mod_scene}.py: its spawns' names and modes, its exits' targets, its "
        "materials (the other game's draw config's colours on 8 to 0xD), its landmarks and exit floors, the mod's "
        f"actors in its rooms (Place); check it with your ROM: tools/kit.py oot scene {args.scene} --check "
        f"tools/scenes/{mod_scene}.py; then tools/kit.py scene-files {mod_scene}.",
        ("" if written else f"With your OoT ROM: tools/foreign.py write {name} (its pieces' programs, sizes and headers), "
         f"tools/foreign.py table, then tools/kit.py scene-files {mod_scene}."),
        "Play-test it: a step that needs \"oot\" in the trial route, and its absent case (without=(\"oot\",)): its "
        "entrance lands at MOD_FOREIGN_WAY_OUT on a ROM without the piece. A MEMORY scenario for it.",
        "Run scripts/check.sh (tools/check_foreign.py, tools/check_scenes.py), and a build with MOD_OOT_ROM set.",
    ] if step])
