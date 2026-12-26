"""
Places: the scene additions table (new-place, list places).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# Places: the scene additions table (sPlaceLines, src/code/z_mod_place.c), and a room of the user's own ROM


PLACE = MOD / "src/code/z_mod_place.c"
PLACE_KINDS = ("add", "skip", "replace", "door", "exit", "transition", "drop", "grotto")
# A drop's pickup (ovl_En_Mod_Pickup): its rows (sRows, in its .c) and their names (its header), each above its end
# marker
PICKUP_DIR = MOD / "src/overlays/actors/ovl_En_Mod_Pickup"
PICKUP_ROWS_END = "    // (The end of the rows: tools/kit.py new-place drop adds new ones above this line)"
PICKUP_NAMES_END = "// (The end of the rows' names: tools/kit.py new-place drop adds new ones above this line)"
PICKUP_HEADERS = "// Its rows' items' headers (their \"got it\" boxes: tools/kit.py new-place drop adds each item's)"


def place_tools():
    """tools/check_places.py and tools/scenekit.py, which read the table and the scenes"""
    sys.path.insert(0, str(MOD / "tools"))
    import check_places  # noqa: E402
    import scenekit  # noqa: E402

    return check_places, scenekit


def xyz(text, what):
    """"x,y,z" -> "x, y, z" (whole numbers)"""
    parts = [p.strip() for p in (text or "0,0,0").split(",")]
    if len(parts) != 3 or not all(re.fullmatch(r"-?\d+", p) for p in parts):
        die(f"--{what} {text!r}: three whole numbers, x,y,z (as tools/kit.py room prints them)")
    return ", ".join(parts)


def at_arg(text):
    """--at "x,z" or "x,y,z" -> (x, y or None, z)"""
    parts = [p.strip() for p in text.split(",")]
    if len(parts) not in (2, 3) or not all(re.fullmatch(r"-?\d+(\.\d+)?", p) for p in parts):
        die(f"--at {text!r}: x,z or x,y,z (numbers, as tools/kit.py room prints them)")
    v = [float(p) for p in parts]
    return (v[0], None, v[1]) if len(v) == 2 else tuple(v)


def place_text(text, line):
    """sPlaceLines (src/code/z_mod_place.c) with `line` above its end"""
    start = text.find("static const ModPlaceLine sPlaceLines[] = {")
    end = text.find(TABLE_END, start)
    if start < 0 or end < 0:
        die("can't find the end of sPlaceLines (src/code/z_mod_place.c)")
    return text[:end] + line + text[end:]


def entrance_arg(given, scenekit, decomp, named=False):
    """--to SCENE,spawn (an ENTR_SCENE_* name without its prefix) -> ENTRANCE(SCENE, spawn). With `named` (a line whose
    file includes src/mod_scene_names.h: a song's, a place's), a scene of the mod's spawn may be its name, NAME or
    MOD_<SCENE>_SPAWN_<NAME> (its description's), written by that define: never a number where a name is"""
    m = re.fullmatch(r"(?:ENTR_SCENE_)?(\w+?)\s*,\s*(\d+|\w+)", given or "")
    if not m:
        die("--to: the entrance as SCENE,spawn, its ENTR_SCENE_* name without the prefix (SOUTH_CLOCK_TOWN,0)")
    if m.group(1) not in scenekit.entrance_scenes(decomp):
        die(f"--to: no ENTR_SCENE_{m.group(1)} (include/z64scene.h)")
    spawn = m.group(2)
    if not spawn.isdigit():
        prefix = f"{m.group(1)}_SPAWN_"
        define = spawn if spawn.startswith(prefix) else prefix + spawn
        names = MOD / scenekit.MOD_SCENE_NAMES
        known = re.findall(rf"^#define ({prefix}\w+) \d+", names.read_text(), re.M) if names.exists() else []
        if not named or define not in known:
            die(f"--to {given}: {'no ' + define + ' in ' + scenekit.MOD_SCENE_NAMES if named else 'a spawn by number'}"
                + (f" (its named spawns: {', '.join(known) or 'none'})" if named else ""))
        spawn = define
    return f"ENTRANCE({m.group(1)}, {spawn})"


def way_back_into(given, scenekit, decomp):
    """Whether ENTRANCE(X, n) leads into a scene of the mod's whose way out is the way back (WAY_BACK)"""
    m = re.fullmatch(r"ENTRANCE\((\w+), \w+\)", given)
    lines = scenekit.mod_scene_lines(MOD / scenekit.MOD_SCENES)
    for line in lines:
        if m and line["entrance"] == f"ENTR_SCENE_{m.group(1)}":
            description = MOD / scenekit.DESCRIPTIONS / f"{line['name']}.py"
            return description.exists() and scenekit.WAY_BACK in scenekit.load_description(description).exits
    return False


def entry_arg(text, what):
    """--entry ROOM:INDEX[@LAYER] or --door INDEX[@LAYER] -> (room or None, index, layer)"""
    m = re.fullmatch(r"(?:(\d+):)?(\d+)(?:@(\d+))?", (text or "").strip())
    if not m or (what == "entry") != (m.group(1) is not None):
        die(f"--{what} {text!r}: " + ("ROOM:INDEX[@LAYER]" if what == "entry" else "INDEX[@LAYER]")
            + " (as tools/kit.py room prints them)")
    return (None if m.group(1) is None else int(m.group(1))), int(m.group(2)), int(m.group(3) or 0)


def place_from_rom(args, scenekit):
    """new-place's forms read from the user's ROM: --entry and --door fill the actor, its place and the room;
    --on-floor puts an add or a door on the floor under --pos; --near-spawn and --near find a door's place and facing
    (scenekit.door_spot). Each dies without the extracted ROM; the hand-typed forms need none"""
    import math  # noqa: E402

    asked = [o for o, v in (("entry", args.entry), ("door", args.door), ("on-floor", args.on_floor),
                            ("near-spawn", args.near_spawn), ("near", args.near)) if v is not None and v is not False]
    if not asked:
        return
    allowed = {"entry": ("skip", "replace", "drop"), "door": ("transition",), "on-floor": ("add", "door"),
               "near-spawn": ("door",), "near": ("door",)}
    for o in asked:
        if args.kind not in allowed[o]:
            die(f"--{o}: a {' or '.join(allowed[o])} line's")
    base = scenekit.baserom(args.decomp)
    if base is None:
        die(f"--{asked[0]}: no extracted ROM ({rel(args.decomp / scenekit.BASEROM)}): build the decomp once with your "
            "ROM (scripts/build.sh), which extracts it; or type the line's fields by hand")
    scenes = scenekit.scenes(args.decomp)
    if args.scene not in scenes or not (base / scenes[args.scene][1]).exists():
        die(f"--{asked[0]}: {args.scene} isn't a scene of the game's in your ROM (a scene of the mod's has its places "
            "in its description)")
    data = scenekit.read_scene(base, scenes[args.scene][1])
    names = scenekit.actor_names(args.decomp)
    col = data["collision"]
    if args.entry:
        room, index, layer = entry_arg(args.entry, "entry")
        rooms = data["rooms"]
        actors = rooms[room].get(layer, {}).get("actors", []) if room < len(rooms) else []
        if index >= len(actors):
            die(f"--entry {args.entry}: room {room}, layer {layer} has {len(actors)} actors (tools/kit.py room "
                f"{args.scene} {room})")
        a = actors[index]
        args.actor, args.pos, args.room = names[a["id"]], ",".join(str(v) for v in a["pos"]), room
        print(f"new-place: --entry {args.entry} is {args.actor} at ({args.pos}) in room {room}")
    if args.door:
        _, index, layer = entry_arg(args.door, "door")
        doors = (data["layers"].get(layer) or {}).get("transitions", [])
        if index >= len(doors):
            die(f"--door {args.door}: layer {layer} has {len(doors)} doors between rooms (tools/kit.py room "
                f"{args.scene})")
        t = doors[index]
        args.actor, args.pos = names[t["id"]], ",".join(str(v) for v in t["pos"])
        args.room = -1 if args.room is None else args.room
        print(f"new-place: --door {args.door} is {args.actor} at ({args.pos}), between rooms {t['rooms']}")
    if args.near_spawn is not None or args.near:
        if args.near:
            m = re.fullmatch(r"\s*(-?\d+)\s*,\s*(-?\d+)\s*", args.near)
            if not m:
                die(f"--near {args.near!r}: x,z (whole numbers)")
            x, z = int(m.group(1)), int(m.group(2))
            got = scenekit.floor_at(col, x, z)
            if isinstance(got, str):
                die(f"--near {args.near}: {got} there")
            # Facing the scene's middle from there, as a spawn faces into its scene
            mx, mz = (col.min[0] + col.max[0]) / 2, (col.min[2] + col.max[2]) / 2
            near, what = (x, got[0], z, math.degrees(math.atan2(mx - x, mz - z))), f"({x}, {z})"
            room = args.room
        else:
            spawn, room = scenekit.spawn_of(data, 0, args.near_spawn)
            if spawn is None:
                die(f"--near-spawn {args.near_spawn}: {args.scene} has no such spawn on its first layer")
            near, what = spawn, f"spawn {args.near_spawn}"
        found = scenekit.door_spot(data, near)
        if found is None:
            die(f"--near{'-spawn' if args.near_spawn is not None else ''}: no open, flat ground near {what} for a "
                "door: give --pos and --rot by hand (tools/kit.py room --at)")
        (x, y, z), yaw, dist, side = found
        args.pos, args.rot = f"{x},{y},{z}", f"0,{yaw},0"
        if args.room is None:
            args.room = room if room is not None else 0
        print(f"new-place: the door about {dist} units ahead of {what}, {abs(side)} to the "
              f"{'right' if side > 0 else 'left'}, facing it (at {x}, {y}, {z}, yaw {yaw})")
    if args.on_floor:
        parts = [p.strip() for p in (args.pos or "").split(",")]
        if len(parts) != 3 or not re.fullmatch(r"-?\d+", parts[0]) or not re.fullmatch(r"-?\d+", parts[2]) or \
                not re.fullmatch(r"-?\d+|\?", parts[1]):
            die("--on-floor: --pos x,?,z (or x,y,z, its y a hint of which floor)")
        x, z = int(parts[0]), int(parts[2])
        got = scenekit.floor_at(col, x, z, None if parts[1] == "?" else int(parts[1]))
        if isinstance(got, str):
            die(f"--on-floor: {got} at ({x}, {z}): pick another place (tools/kit.py room {args.scene} --at {x},{z})")
        y = round(got[0])
        args.pos = f"{x},{y},{z}"
        print(f"new-place: on the floor at ({x}, {y}, {z})")
        walls = col.walls_at(x, z, 100.0, y + 10, y + 140)
        if walls:
            print(f"  {len(walls)} walls within 100 of it")
        near = [(f"spawn {s['index']}", s["pos"]) for info in data["layers"].values() for s in info["spawns"]]
        near += [(f"{names[a['id']]} (room {r})", a["pos"]) for r, layers in enumerate(data["rooms"])
                 for info in layers.values() for a in info["actors"]]
        for what, p in sorted({(w, tuple(p)) for w, p in near if math.hypot(p[0] - x, p[2] - z) <= 100}):
            print(f"  {what} at {p}, {math.hypot(p[0] - x, p[2] - z):.0f} away")


# new-place --flags: what each kind's line takes besides its own options' (mod_place.h; tools/check_places.py's
# KIND_FLAGS checks them)
PLACE_FLAGS = {"NOT_ENEMY": ("add",), "ALL_ROOMS": ("add",), "LEAVE_OUT": ("transition",)}
# new-place --half-days by a word: the cond's HALFDAYBIT_* (include/z64actor.h)
PLACE_HALF_DAYS = {"day": "HALFDAYBIT_DAWNS", "night": "HALFDAYBIT_NIGHTS"}


def place_flags_arg(text, kind):
    """--flags NOT_ENEMY,ALL_ROOMS,LEAVE_OUT -> [MODPLACE_*], each one this kind of line takes"""
    out = []
    for word in (w.strip().upper().removeprefix("MODPLACE_") for w in text.split(",") if w.strip()):
        if word not in PLACE_FLAGS:
            die(f"--flags {word}: one of {', '.join(PLACE_FLAGS)} (the other flags have options of their own)")
        if kind not in PLACE_FLAGS[word]:
            die(f"--flags {word}: a {' or '.join(PLACE_FLAGS[word])} line's")
        out.append(f"MODPLACE_{word}")
    return out


def half_days_arg(text):
    """--half-days day|night|HALFDAYBIT_* expression -> the condition's halfDays (0: any)"""
    if not text:
        return "0"
    return PLACE_HALF_DAYS.get(text.strip().lower(), text.strip())


def quest_step_arg(text, what):
    """--quest / --need-quest NAME:n -> (MOD_QUEST_NAME, n), a quest of src/mod_quests.def and a step it has"""
    m = re.fullmatch(r"(?:MOD_QUEST_)?(\w+):(\d+)", (text or "").strip())
    if not m:
        die(f"--{what} {text!r}: NAME:step (a quest of src/mod_quests.def, tools/kit.py list quests)")
    quest, step = f"MOD_QUEST_{m.group(1).upper()}", int(m.group(2))
    line = next((l for l in def_lines(QUESTS, "MOD_QUEST") if l[0] == quest), None)
    if line is None:
        die(f"--{what}: {quest} isn't a line of src/mod_quests.def (tools/kit.py new-quest it first)")
    if not 1 <= step <= int(line[3], 0):
        die(f"--{what}: {quest} has steps 1 to {line[3]}, not {step}")
    return quest, step


def pickup_row(args, changes):
    """A drop's row of the pickup's table (sRows), its name in the pickup's header and its item's header included,
    written into `changes`: the row's name (EN_MOD_PICKUP_<ITEM>), the line's params"""
    item = args.item or ""
    items = [l[0] for l in def_lines(MOD / "src/mod_items.def", "MOD_ITEM")]
    if item not in items:
        die(f"--item {item!r}: one of the mod's items (src/mod_items.def: {', '.join(items)})")
    name = "EN_MOD_PICKUP_" + item.removeprefix("ITEM_MOD_")
    header_path, source_path = PICKUP_DIR / "z_en_mod_pickup.h", PICKUP_DIR / "z_en_mod_pickup.c"
    header, source = changes.read(header_path), changes.read(source_path)
    if re.search(rf"^#define {name} ", header, re.M):
        die(f"{item} has a row of the pickup's already ({name}): one row an item")
    for marker, text, path in ((PICKUP_ROWS_END, source, source_path), (PICKUP_NAMES_END, header, header_path),
                               (PICKUP_HEADERS, source, source_path)):
        if marker not in text:
            die(f"can't find {marker.strip()!r} in {rel(path)}")
    index = len(re.findall(r"^\s*/\* EN_MOD_PICKUP_\w+ \*/ \{", source, re.M))
    quest, step = quest_step_arg(args.quest, "quest") if args.quest else ("0", 0)
    text_name = args.text or "0"
    include = None
    if args.text:
        owner = [h for h in sorted((MOD / "src").glob("*.h"))
                 if re.search(rf"^#define {re.escape(args.text)} ", h.read_text(), re.M)]
        if not owner:
            die(f"--text {args.text}: no header of src/ defines it (its item's \"got it\" box, new-item's "
                "MOD_<NAME>_TEXT_GOT)")
        include = f'#include "{owner[0].name}"'
    about = args.about or f"{item} where the enemy fell"
    row = f"    /* {name} */ {{ {item}, {quest}, {step}, {text_name} }},"
    if len(row) > 120:
        # Its box on a line of its own, under the row's first field (as clang-format wraps it)
        head = f"    /* {name} */ {{ "
        row = f"{head}{item}, {quest}, {step},\n{' ' * len(head)}{text_name} }},"
    row = f"    // {about}\n{row}\n"
    source = source.replace(PICKUP_ROWS_END, row + PICKUP_ROWS_END)
    if include and include not in source:
        source = source.replace(PICKUP_HEADERS, PICKUP_HEADERS + "\n" + include)
    header = header.replace(PICKUP_NAMES_END, f"// {about}\n#define {name} {index}\n" + PICKUP_NAMES_END)
    changes.write(header_path, header)
    changes.write(source_path, source)
    return name


def new_place(args):
    check_places, scenekit = place_tools()
    kind = args.kind
    if args.scene not in scenekit.scenes(args.decomp, mod=True):
        die(f"{args.scene} isn't a scene of the game's (SCENE_*, include/tables/scene_table.h) or the mod's "
            "(src/mod_scenes.def)")
    place_from_rom(args, scenekit)
    needs = {"add": ("actor", "pos"), "skip": ("actor", "pos"), "replace": ("actor", "pos", "new_actor"),
             "door": ("pos", "to"), "exit": ("exit", "to"), "transition": ("actor", "pos"),
             "drop": ("actor", "pos", "new_actor", "item"), "grotto": ("to",)}
    if kind == "exit" and args.new:
        # A threshold's new exit: the index its floor names (modelkit.PIECE_EXIT, less 1)
        from modelkit import PIECE_EXIT  # noqa: E402 (place_tools() put tools/ on the path)
        if args.exit is not None and int(args.exit, 0) != PIECE_EXIT - 1:
            die(f"--new: a new exit's index is 0x{PIECE_EXIT - 1:02X}, the one a threshold's floor names")
        args.exit = str(PIECE_EXIT - 1)
    elif args.new:
        die("--new: an exit line's (a threshold's new exit)")
    for need in needs[kind]:
        if getattr(args, need) is None:
            die(f"a {kind} line needs --{need.replace('_', '-')}")
    room = -1 if kind == "exit" else -1 if (kind == "grotto" and args.room is None) else args.room
    if room is None:
        die(f"a {kind} line needs --room (-1: every room of the scene)")
    values = {"ABOUT": args.about or f"A {kind}", "SCENE": args.scene, "ROOM": str(room), "ACTOR": args.actor or "0",
              "NEW_ACTOR": args.new_actor or "0", "PARAMS": args.params or "0", "OBJECT": "0",
              "POS": xyz(args.pos, "pos"), "ROT": xyz(args.rot, "rot"),
              "NEW_POS": xyz(args.new_pos or args.pos, "new-pos"), "ROT_Y": xyz(args.rot, "rot").split(", ")[1], "EXIT": "0", "ENTRANCE": "0",
              "FLAGS": "0",
              # A grotto's holes are in the scene's every layer (its days, its cutscenes): its line holds on all of them
              "COND_FLAGS": " | ".join([f for f, on in (("MODCOND_VARIANTS", args.variants),
                                                        ("MODCOND_ANY_LAYER", args.any_layer or kind == "grotto"))
                                        if on] or ["0"]),
              "HALF_DAYS": half_days_arg(args.half_days), "NEED": "{ MOD_FLAG_NONE, 0 }", "ITEM": "0"}
    for given, option in ((args.item, "item"), (args.text, "text"), (args.quest, "quest"),
                          (args.need_quest, "need-quest")):
        if given and kind != "drop":
            die(f"--{option}: a drop line's")
    changes = Changes()
    if kind == "drop":
        if args.new_actor != check_places.DROP_ACTOR:
            die(f"--new-actor: a drop's is {check_places.DROP_ACTOR}, the mod's pickup")
        values["PARAMS"] = pickup_row(args, changes)
        values["ITEM"] = args.item
        values["COND_FLAGS"] = " | ".join(f for f in ("MODCOND_NOT_ITEM", values["COND_FLAGS"]) if f != "0")
        if args.need_quest:
            quest, step = quest_step_arg(args.need_quest, "need-quest")
            values["NEED"] = f"{{ MOD_FLAG_QUEST, MOD_QUEST_FLAG({quest}, {step}) }}"
    if kind in ("add", "replace"):
        actor = args.new_actor if kind == "replace" else args.actor
        obj = scenekit.profile_object(args.decomp, actor)
        if obj is None:
            die(f"can't find {actor}'s profile (ActorProfile) for its object: is it in the actor table?")
        picks = scenekit.picks_object(args.decomp, actor)
        if args.object:
            if not picks:
                die(f"--object: {actor}'s object is its profile's, {obj} (only an actor whose profile names "
                    "GAMEPLAY_KEEP and that picks its object by its params takes one)")
            obj = args.object
        elif picks:
            print(f"new-place: warning: {actor}'s profile names GAMEPLAY_KEEP, but it picks the object it draws by "
                  "its params (Object_GetSlot in its source) and kills itself when that isn't loaded: read its "
                  "source and give --object OBJECT_X, unless the room's object list has it")
        values["OBJECT"] = obj
    lines, errors = check_places.read_lines(MOD)
    if errors:
        die("; ".join(errors))
    if kind == "door":
        taken = {check_places.Values(MOD, args.decomp)(l["exit"]) for _, l in lines
                 if l["what"] == "MODPLACE_DOOR" and l["cond"]["sceneId"] == args.scene}
        free = [e for e in range(0x40, 0x50) if e not in taken]
        if not free:
            die(f"{args.scene} has no door exit left (MODPLACE_EXIT_MAX)")
        values["EXIT"] = f"0x{free[0]:02X}"
    elif kind == "exit":
        values["EXIT"] = f"0x{int(args.exit, 0):02X}"
    if args.object and kind not in ("add", "replace"):
        die("--object: an add or a replace line's")
    if kind in ("door", "exit", "grotto"):
        values["ENTRANCE"] = entrance_arg(args.to, scenekit, args.decomp, named=True)
    if kind == "grotto" and not way_back_into(values["ENTRANCE"], scenekit, args.decomp):
        die(f"--to {args.to}: a grotto's way leads into a scene of the mod's whose way out is the way back (WAY_BACK, "
            "its exit 0xFFFF): the hole Link fell through is where he comes back out")
    if args.arrive:
        if kind != "exit":
            die("--arrive: an exit line's")
        values.update(FLAGS="MODPLACE_ARRIVE", POS=xyz(args.arrive, "arrive"), ROT_Y=str(args.arrive_yaw),
                      PARAMS=str(args.arrive_room))
    if args.off_ground:
        if kind not in ("add", "replace"):
            die("--off-ground: an add or a replace line's")
        values["FLAGS"] = "MODPLACE_OFF_GROUND"
    if kind == "door" and (args.way_back or way_back_into(values["ENTRANCE"], scenekit, args.decomp)):
        # Into a scene of the mod's whose way out is the way back (tools/check_scenes.py wants it), or asked for
        values["FLAGS"] = "MODPLACE_WAY_BACK"
    if kind == "exit" and args.new:
        values["FLAGS"] = "MODPLACE_NEW_EXIT"
        if args.way_back or way_back_into(values["ENTRANCE"], scenekit, args.decomp):
            # Its way back: the spot beside the threshold Link comes back to (--pos), facing --rot's y
            if args.pos is None:
                die("--new into a scene that leads back (or --way-back): give --pos, the spot beside the threshold "
                    "Link comes back to, and --rot 0,y,0 his facing")
            values["FLAGS"] = "MODPLACE_NEW_EXIT | MODPLACE_WAY_BACK"
    elif kind == "exit" and args.way_back:
        die("--way-back on an exit: a threshold's new exit's (--new)")
    if args.flags:
        flags = place_flags_arg(args.flags, kind)
        values["FLAGS"] = " | ".join(([] if values["FLAGS"] == "0" else [values["FLAGS"]]) + flags)
    text = place_text(PLACE.read_text(), render("place_line.c.in", values, kind))
    # Checked as tools/check_places.py checks the table, before anything is written (a drop's with its new row)
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp) / "z_mod_place.c"
        scratch.write_text(text)
        pickup = (changes.read(PICKUP_DIR / "z_en_mod_pickup.h"), changes.read(PICKUP_DIR / "z_en_mod_pickup.c"))
        errors, notes, _ = check_places.check(MOD, args.decomp, scratch, pickup=pickup)
    if errors:
        die("the line doesn't pass tools/check_places.py:\n  " + "\n  ".join(errors))
    changes.write(PLACE, text)
    print(f"new-place: {'an' if kind[0] in 'ae' else 'a'} {kind} line for {args.scene}")
    # Its switch flag (a solid piece's, an enemy's that stays dead by it) against the flags the scene's own actors name
    # (with the ROM there: check_places.rom_checks' note)
    old = PLACE.read_text().splitlines()
    first = next((i for i, (a, b) in enumerate(zip(old, text.splitlines())) if a != b), len(old)) + 1
    mine = range(first, first + len(text.splitlines()) - len(old))
    flag = check_places.switch_flag({"what": f"MODPLACE_{kind.upper()}", "actorId": values.get("ACTOR", ""),
                                     "newId": values.get("NEW_ACTOR", ""), "params": values.get("PARAMS", "")},
                                    check_places.Values(MOD, args.decomp))
    for note in notes:
        number = re.match(r"src/code/z_mod_place\.c:(\d+)", note)
        if number and int(number.group(1)) in mine and "switch flag" in note:
            print(f"  {note}")
            break
    else:
        if flag is not None and scenekit.baserom(args.decomp) is None:
            print(f"  its switch flag 0x{flag:02X}: not checked against {args.scene}'s own actors' (no extracted ROM)")
        elif flag is not None:
            print(f"  its switch flag 0x{flag:02X}: none of {args.scene}'s own actors name it (tools/kit.py room "
                  f"{args.scene} --flags)")
    changes.apply()
    if kind == "grotto":
        next_steps([
            "Read the line in sPlaceLines (src/code/z_mod_place.c): it holds on every layer (MODCOND_ANY_LAYER); give "
            "it a condition (a flag, the half-days) if its holes lead there only sometimes, the first line that "
            "holds sending them.",
            "Run scripts/check.sh (tools/check_places.py: with your ROM extracted, that the room has a hole into the "
            "game's grottos), and play-test a fall into one of its holes and the way back out (tools/playtest/route.py).",
            "What the game's grottos there held is gone while the line holds: say so in the player's manual entry.",
        ])
        return
    next_steps([
        "Read the line in sPlaceLines (src/code/z_mod_place.c) and give it its condition: the half-days, a flag "
        "needed or one not, an item, MODCOND_ANY_LAYER to also hold on the scene's cutscene layers "
        "(ModCond, mod_event.h).",
        "An added actor brings its own assumptions (a parent, a path, a cutscene, a switch flag another actor uses): "
        "check its params against its source.",
        "Run scripts/check.sh (tools/check_places.py checks the line; with your ROM extracted, that it names one "
        "entry), and play-test it at every half-day, after a void-out and after the Song of Time.",
        "An ADD (or a REPLACE's new actor) of one of the mod's own actors into a scene of the game's needs a memory "
        "moment there waiting for it: a memory_scenario row in MEMORY, tools/playtest/route.py (check.sh's "
        "test_place_moments asks for it).",
    ])


def list_places(args):
    check_places, _ = place_tools()
    lines, errors = check_places.read_lines(MOD)
    if lines is None:
        die("; ".join(errors))
    print(f"The scene additions table, sPlaceLines in src/code/z_mod_place.c ({len(lines)} lines; tools/kit.py "
          "new-place adds one):")
    rows = []
    for number, l in lines:
        kind = l["what"].replace("MODPLACE_", "").lower()
        what = {"add": l["actorId"], "skip": l["actorId"], "replace": f"{l['actorId']} -> {l['newId']}",
                "door": f"exit {l['exit']} -> {l['entrance']}", "exit": f"{l['exit']} -> {l['entrance']}",
                "transition": l["actorId"], "drop": f"{l['actorId']} drops {l['params']}",
                "grotto": f"its grotto holes -> {l['entrance']}"}.get(kind, "?")
        at = "" if kind in ("exit", "grotto") else " at (" + ", ".join(l["pos"]) + ")"
        cond = [c for c in (l["cond"]["flags"], l["cond"]["halfDays"]) if c != "0"]
        rows.append((f"{number}", kind, l["cond"]["sceneId"], f"room {l['room']}", what + at
                     + (f" [{', '.join(cond)}]" if cond else "")))
    table(rows or [("(none)", "")])
