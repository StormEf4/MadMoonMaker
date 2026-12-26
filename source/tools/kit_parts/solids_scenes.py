"""
Solid pieces (new-solid, list solids) and scenes of the mod's own (new-scene, scene-files, list scenes).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# list: what's in each of the mod's lists, read from the lists themselves (docs/adding-things.md points here rather
# than copying them, so nothing it says goes stale)


# ---------------------------------------------------------------------------------------------------------------------
# Solid pieces: new-solid, and a solid actor's shape


SOLIDS = MOD / "src/mod_solids.def"
SOLID_GEN = MOD / "tools/gen_solid_pieces.py"
SOLID_OUT = MOD / "src/overlays/actors/ovl_Obj_Mod_Solid/solid_pieces.inc.c"
SOLIDS_END = "// (The end of the list: tools/kit.py new-solid adds new lines above this one)\n"
SHAPES_END = ("    # (The end of the shapes: tools/kit.py new-solid and new-actor --kind solid add new ones above this "
              "line)\n")
MAX_SOLID_POLYS = 64  # modelkit.MAX_POLYS, MODSOLID_POLYS
SOLID_LINES_MAX = 64  # A piece's number is 6 bits of its params
# What a piece does: its speed and travel when not given (mod_solids.def says what they mean)
SOLID_DOES = {"still": (0.0, "0,0,0"), "move": (2.0, "0,0,200"), "turn": (1.0, "0,0,0"), "rise": (3.0, "0,130,0"),
              "floor_switch": (1.0, "0,-4,0"), "heavy_switch": (1.0, "0,-4,0"), "crystal": (0.0, "0,0,0"),
              "fall": (12.0, "0,-600,0")}


def solid_tools():
    """tools/gen_solid_pieces.py, for its shapes and its reading of src/mod_solids.def (tools/kit.py isn't a
    generator: it only reads them)"""
    sys.path.insert(0, str(MOD / "tools"))
    import gen_solid_pieces  # noqa: E402

    return gen_solid_pieces


def shape_row(changes, shape, about):
    """A stand-in shape (a stone block) in tools/gen_solid_pieces.py's SHAPES, a function of its own to make into what
    it is"""
    if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", shape):
        die(f"{shape}: a shape's name is PascalCase, like the others (Block, FloorSwitch)")
    text = changes.read(SOLID_GEN)
    if re.search(rf'^    "{shape}": ', text, re.M):
        die(f"{shape} is already a shape of tools/gen_solid_pieces.py")
    func = re.sub(r"(?<!^)(?=[A-Z])", "_", shape).lower()
    if re.search(rf"^def {func}\(", text, re.M):
        die(f"tools/gen_solid_pieces.py already has a function {func}()")
    at = text.find("\nSHAPES = {\n")
    end = text.find(SHAPES_END)
    if at < 0 or end < 0:
        die("can't find SHAPES and its end in tools/gen_solid_pieces.py")
    doc = textwrap.fill(f'"""{about}: a stand-in, a stone block 40 a side (its bottom\'s middle at the origin). Make '
                        "it what it is: its model's parts in colours, its collision's with surface presets (at most "
                        f'{MAX_SOLID_POLYS} polygons)"""', 116, initial_indent="    ", subsequent_indent="    ")
    stub = (f"def {func}():\n{doc}\n"
            '    return solid(box(-200, 200, 0, 400, -200, 200), STONE, "stone")\n\n\n')
    text = text[:end] + f'    "{shape}": {func},\n' + text[end:]
    text = text[:at + 1] + stub + text[at + 1:]
    changes.write(SOLID_GEN, text)


def check_line(changes, script, path):
    """A generated file's check_generated line in scripts/check.sh, after the last one"""
    check = MOD / "scripts/check.sh"
    text = changes.read(check)
    line = f'check_generated "{script}" {rel(path)}\n'
    if line in text:
        die(f"scripts/check.sh already checks {rel(path)}")
    changes.write(check, insert_after_last(text, r"^check_generated ", line, "a check_generated line"))


def new_solid(args):
    gen = solid_tools()
    name = args.name.upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
        die(f"{args.name}: a piece's name is upper case: MOD_SOLID_<NAME>")
    piece = f"MOD_SOLID_{name}"
    shape = args.shape or pascal(name)
    does = f"MODSOLID_{args.does.upper()}"
    about = args.about or name_words(name.lower()).capitalize()
    speed = args.speed if args.speed is not None else SOLID_DOES[args.does][0]
    travel = xyz(args.travel or SOLID_DOES[args.does][1], "travel")
    try:
        lines = gen.read_lines(SOLIDS)
    except ValueError as e:
        die(f"src/mod_solids.def doesn't read: {e}")
    if piece in [line[0] for line in lines]:
        die(f"{piece} is already a line of src/mod_solids.def")
    if len(lines) >= SOLID_LINES_MAX:
        die(f"src/mod_solids.def has {len(lines)} lines, all a piece's 6 bits of params can name")
    changes = Changes()
    if shape not in gen.SHAPES:
        shape_row(changes, shape, about)
    text = changes.read(SOLIDS)
    end = text.find(SOLIDS_END)
    if end < 0:
        die("can't find the end of src/mod_solids.def's lines")
    line = f"// {about}\nMOD_SOLID({piece}, {shape}, {does}, {speed:.1f}f, {travel})\n"
    changes.write(SOLIDS, text[:end].rstrip("\n") + "\n" + line + "\n" + text[end:])
    print(f"new-solid: {piece} ({shape}, {args.does}), number {len(lines)}")
    changes.apply()
    print("  " + run_tool(SOLID_GEN, SOLID_OUT))
    next_steps([
        (f"Make its shape {shape} what it is in tools/gen_solid_pieces.py (a stand-in stone block), then run it again: "
         if shape not in gen.SHAPES else f"Its shape is {shape}, as it was. ")
        + "a shape's model is its parts in colours, its collision the same faces (or a simpler hull) with surface "
        f"presets (modelkit.SURFACES), at most {MAX_SOLID_POLYS} polygons.",
        f"Check its line in src/mod_solids.def: {does}, speed {speed:.1f}, travel {travel} (what each means is at the "
        "top of the file).",
        f"Place it with a line of the scene additions table: tools/kit.py new-place add SCENE_X --room N --actor "
        f"ACTOR_OBJ_MOD_SOLID --params \"MODSOLID_PARAMS({piece}, flag, 0)\" --pos x,y,z --rot 0,y,0 (its flag a "
        "switch flag the scene's actors don't name, tools/kit.py room SCENE_X --flags; a gate and its switch share "
        "one; new-place says if its actors name it).",
        "Run scripts/check.sh, and play-test it (docs/adding-things.md, \"A solid piece\").",
    ])


def list_solids(args):
    gen = solid_tools()
    try:
        lines = gen.read_lines(SOLIDS)
    except ValueError as e:
        die(f"src/mod_solids.def doesn't read: {e}")
    print(f"The solid pieces, src/mod_solids.def ({len(lines)} of {SOLID_LINES_MAX}; the kit's overlay "
          "ovl_Obj_Mod_Solid runs them, placed by ADD lines of ACTOR_OBJ_MOD_SOLID; tools/kit.py new-solid adds one):")
    table([(f"{i}", piece, shape, does.replace("MODSOLID_", "").lower(),
            f"{speed:g} a frame, ({', '.join(str(v) for v in travel)})" if speed else "", about)
           for i, (piece, shape, does, speed, travel, about) in enumerate(lines)])
    print(f"Shapes, tools/gen_solid_pieces.py (collision polygons and vertices; a piece at most {MAX_SOLID_POLYS}, the "
          "scene's solid actors 544 and 512 together):")
    used = {shape for _, shape, _, _, _, _ in lines}
    rows = []
    for shape in gen.SHAPES:
        _, col = gen.build(shape)
        rows.append((shape, f"{col.polys}", f"{col.vertices}", "" if shape in used else "(no line: an actor's own)"))
    table(rows)


# ---------------------------------------------------------------------------------------------------------------------
# Scenes of the mod's own (src/mod_scenes.def, tools/scenes/, tools/gen_scenes.py)


SCENES = MOD / "src/mod_scenes.def"
SCENE_GEN = MOD / "tools/gen_scenes.py"


def scene_tools():
    """tools/scenekit.py, which reads the list and the descriptions and writes a scene's files"""
    sys.path.insert(0, str(MOD / "tools"))
    import scenekit  # noqa: E402

    return scenekit


def scene_line(name, title):
    return (f"DEFINE_MOD_SCENE({name}, SCENE_{name.upper()}, {title}, SCENE_DRAW_CFG_DEFAULT, RESTRICTIONS_NONE, "
            "PERSISTENT_CYCLE_FLAGS_NONE)\n")


def scene_description(name, about, rooms=1, dungeon=False, outdoor=False, region=None):
    return render("scene.py.in", {"NAME": name, "ABOUT": about, "ROOMS": str(rooms),
                                  "KIND": "ROOM_TYPE_DUNGEON" if dungeon else "ROOM_TYPE_NORMAL",
                                  "JOIN": "shutter" if dungeon else "door", "OUTDOOR": str(bool(outdoor)),
                                  "REGION": repr(region)})


def region_arg(given, scenekit):
    """--region's REGION_* name (with or without its prefix), or None"""
    if given is None:
        return None
    region = given.upper() if given.upper().startswith("REGION_") else "REGION_" + given.upper()
    if region not in scenekit.REGIONS:
        die(f"--region {given}: one of {', '.join(r[len('REGION_'):] for r in scenekit.REGIONS)}")
    return region


def set_draw_config(changes, scenekit, name, scene):
    """A scene's line given the draw config its description wants (SCENE_DRAW_CFG_MAT_ANIM with animated materials)"""
    text = changes.read(SCENES)
    line = next(line for line in scenekit.mod_scene_lines(SCENES) if line["name"] == name)
    want = scene.draw_config(line["draw"])
    if want == line["draw"]:
        return
    m = re.search(rf"^DEFINE_MOD_SCENE\(({name}, .*)\)[ \t]*$", text, re.M)
    args = scenekit.split_args(m.group(1))
    args[3] = want
    changes.write(SCENES, text[:m.start(1)] + ", ".join(args) + text[m.end(1):])
    print(f"  its line's draw config: {want} (its animated materials {'want' if want == scenekit.MAT_ANIM else 'gone'})")


def scene_files(changes, scenekit, name, rooms):
    """A scene's files as the generator writes them, each with its check_generated line in scripts/check.sh: the
    scene's, one a room (the lines of rooms it no longer has taken out), the entrances and the spec. Returns the
    commands to run once the changes are written (the generator reads the description and the list from the files)"""
    check = MOD / "scripts/check.sh"
    folder = MOD / "src/scenes" / name
    scene_file = folder / f"{name}.c"
    text = changes.read(check)
    for m in list(re.finditer(rf'^check_generated "gen_scenes\.py --room {name} (\d+)" [^\n]*\n', text, re.M)):
        if int(m.group(1)) >= rooms:
            text = text.replace(m.group(0), "")
    changes.write(check, text)
    runs = [("--scene", name, scene_file)]
    if f'"gen_scenes.py --scene {name}"' not in text:
        check_line(changes, f"gen_scenes.py --scene {name}", scene_file)
    for i in range(rooms):
        room_file = folder / f"{name}_room_{i:02}.c"
        if f'"gen_scenes.py --room {name} {i}"' not in changes.read(check):
            check_line(changes, f"gen_scenes.py --room {name} {i}", room_file)
        runs.append(("--room", name, str(i), room_file))
    runs += [("--entrances", MOD / scenekit.MOD_SCENE_ENTRANCES), ("--spec", MOD / scenekit.MOD_SCENE_SPEC),
             ("--regions", MOD / scenekit.MOD_SCENE_REGIONS), ("--names", MOD / scenekit.MOD_SCENE_NAMES)]
    return runs


def run_scene_files(name, rooms, runs):
    """Writes a scene's files (scene_files' commands), and takes away the files of rooms it no longer has"""
    folder = MOD / "src/scenes" / name
    folder.mkdir(parents=True, exist_ok=True)
    for f in sorted(folder.glob(f"{name}_room_*.c")):
        if int(f.stem.rsplit("_", 1)[1]) >= rooms:
            f.unlink()
            print(f"  removed {rel(f)}")
    for run in runs:
        print("  " + run_tool(SCENE_GEN, *run))


def scene_name(given, scenekit, decomp):
    """A new scene's name (mod_<name>), checked: lower case, not the stand-in's, not a line already, not the game's,
    and room for it in the save's flags"""
    name = given.lower()
    name = name if name.startswith("mod_") else f"mod_{name}"
    if not re.fullmatch(r"mod_[a-z][a-z0-9_]*", name):
        die(f"{given}: a scene's name is lower case (chamber: mod_chamber, SCENE_MOD_CHAMBER)")
    if name in (KIT_SCENE, KIT_DUNGEON, KIT_FIELD):
        die(f"{name} is check.sh's stand-in's name (tools/kit.py templates)")
    try:
        lines = scenekit.mod_scene_lines(SCENES)
    except ValueError as e:
        die(f"src/mod_scenes.def doesn't read: {e}")
    if name in [line["name"] for line in lines]:
        die(f"{name} is already a line of src/mod_scenes.def")
    if f"SCENE_{name.upper()}" in scenekit.scenes(decomp):
        die(f"SCENE_{name.upper()} is a scene of the game's")
    count = scenekit.SCENE_FLAGS_MAX - scenekit.FIRST_MOD_SCENE
    if len(lines) >= count:
        die(f"src/mod_scenes.def has {len(lines)} scenes, all the save has flags for ({count})")
    if (MOD / "src/scenes" / name).exists():
        die(f"{rel(MOD / 'src/scenes' / name)} already exists")
    return name, len(lines)


def start_scene(changes, scenekit, name, about, title, description, rooms, draw="SCENE_DRAW_CFG_DEFAULT"):
    """A new scene's line (src/mod_scenes.def) and description (tools/scenes/<name>.py) into `changes`, and the runs
    that write its files (scene_files)"""
    text = changes.read(SCENES)
    end = text.find(scenekit.MOD_SCENES_END)
    if end < 0:
        die("can't find the end of src/mod_scenes.def's lines")
    line = scene_line(name, title).replace("SCENE_DRAW_CFG_DEFAULT", draw)
    changes.write(SCENES, text[:end].rstrip("\n") + f"\n\n// {about}\n" + line + "\n" + text[end:])
    changes.new(MOD / scenekit.DESCRIPTIONS / f"{name}.py", description)
    return scene_files(changes, scenekit, name, rooms)


def scene_title(args, name, title, about):
    """Its title card's message and define (src/mod_scene_titles.h), as new-text writes them (in --text-from/--to's
    band when it's given)"""
    band = (["--from", args.text_from] + (["--to", args.text_to] if args.text_to else [])) if args.text_from else []
    done = run_tool(MOD / "tools/kit.py", "new-text", title, args.title, "--header", "src/mod_scene_titles.h",
                    "--about", f"{about}'s title card", *band, "--decomp", str(args.decomp))
    print("  " + done.split("Left to do by hand:")[0].strip().replace("\n", "\n  "))


def new_scene(args):
    scenekit = scene_tools()
    require_saved(args.decomp)
    name, count = scene_name(args.name, scenekit, args.decomp)
    about = args.about or name_words(name[4:]).capitalize()
    title = f"MOD_SCENE_TEXT_{name[4:].upper()}_TITLE" if args.title else "0"
    if not 1 <= args.rooms <= scenekit.ROOMS_MAX:
        die(f"--rooms {args.rooms}: one to {scenekit.ROOMS_MAX}")
    region = region_arg(args.region, scenekit)
    changes = Changes()
    description = MOD / scenekit.DESCRIPTIONS / f"{name}.py"
    runs = start_scene(changes, scenekit, name, about, title,
                       scene_description(name, about, args.rooms, args.dungeon, args.outdoor, region), args.rooms)
    if args.title:
        scene_title(args, name, title, about)
    print(f"new-scene: {name}, SCENE_{name.upper()} 0x{scenekit.FIRST_MOD_SCENE + count:02X}, "
          f"ENTR_SCENE_{name.upper()} 0x{scenekit.FIRST_MOD_ENTRANCE_SCENE + count:02X}, {args.rooms} room(s)"
          + (", a dungeon's" if args.dungeon else "") + (", outdoors" if args.outdoor else "")
          + (f", in {region}" if region else "") + (f", its title {title}" if args.title else ", no title card"))
    changes.apply()
    run_scene_files(name, args.rooms, runs)
    next_steps([
        f"Make its rooms in {rel(description)} (stand-in stone halls in a row, the first with a passage out, "
        f"{'shutters' if args.dungeon else 'doors'} between them): each room's model's faces in colours, its "
        "collision's with surface presets (the exit's floor {\"exit\": 1}), its actors (Place) and camera; Link's "
        "spawn, the ways between rooms (Door: a door, a shutter, a dark hall, an opening, a hole), light, music. Then "
        f"tools/kit.py scene-files {name} writes its files again (and a room's check_generated line when it has "
        "one more).",
        f"Put its way in: a door in a quiet room of the game's, tools/kit.py new-place door SCENE_X --room N --pos "
        f"x,y,z --rot 0,y,0 --to {name.upper()},0 (MODPLACE_WAY_BACK is put on by itself: its "
        "exit is the way back), and run scripts/setup.sh first (the decomp needs its entrance scene).",
        "Run scripts/check.sh (tools/check_scenes.py: its ids, files, exits and way in; its files compile, their headers "
        "first, and link on their own), and play-test it (docs/adding-things.md, \"A new room\"): in and out, a "
        "void-out, a game over, the Song of Time and a dawn inside.",
    ])


def scene_files_command(args):
    scenekit = scene_tools()
    require_saved(args.decomp)
    name = args.name if args.name.startswith("mod_") else f"mod_{args.name}"
    try:
        lines = scenekit.mod_scene_lines(SCENES)
        if name not in [line["name"] for line in lines]:
            die(f"{name} isn't a line of src/mod_scenes.def (tools/kit.py list scenes)")
        scene = scenekit.load_description(MOD / scenekit.DESCRIPTIONS / f"{name}.py")
        scene.check(name)
    except ValueError as e:
        die(str(e))
    changes = Changes()
    print(f"scene-files: {name}, {len(scene.rooms)} room(s)")
    set_draw_config(changes, scenekit, name, scene)
    runs = scene_files(changes, scenekit, name, len(scene.rooms))
    changes.apply()
    run_scene_files(name, len(scene.rooms), runs)


def list_scenes(args):
    scenekit = scene_tools()
    try:
        lines = scenekit.mod_scene_lines(SCENES)
    except ValueError as e:
        die(f"src/mod_scenes.def doesn't read: {e}")
    count = scenekit.SCENE_FLAGS_MAX - scenekit.FIRST_MOD_SCENE
    print(f"The mod's own scenes, src/mod_scenes.def ({len(lines)} of {count}; tools/kit.py new-scene adds one, "
          "tools/scenes/<name>.py describes it):")
    rows = []
    for i, line in enumerate(lines):
        description = MOD / scenekit.DESCRIPTIONS / f"{line['name']}.py"
        try:
            scene = scenekit.load_description(description)
            what = (f"{len(scene.rooms)} room(s), {len(scene.doors)} way(s) between them, {len(scene.spawns)} "
                    "spawn(s), exits "
                    + ", ".join("the way back" if e == scenekit.WAY_BACK else e for e in scene.exits)
                    + (f", outdoors (sky {scene.sky})" if scene.outdoor else "")
                    + (f", in {scene.region}" if scene.region else "")
                    + (f", {len(scene.materials())} animated material(s)" if scene.materials() else "")
                    + f": {scene.about}")
        except Exception as e:  # noqa: BLE001
            what = f"(its description doesn't load: {e})"
        rows.append((f"0x{scenekit.FIRST_MOD_SCENE + i:02X}", line["scene"],
                     f"entrance 0x{scenekit.FIRST_MOD_ENTRANCE_SCENE + i:02X}",
                     "no title" if line["title"] == "0" else line["title"], what))
    table(rows or [("(none)", "")])
