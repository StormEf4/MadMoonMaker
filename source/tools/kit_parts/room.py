"""
A room of the user's own ROM and the game's things: game-text, font, room (its flags, finds, ways in, boss room,
header, surfaces, ground) and object.

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


HALF_DAYS = ("day 0", "night 0", "day 1", "night 1", "day 2", "night 2", "day 3", "night 3", "day 4", "night 4")


def half_days(bits):
    if bits == 0x3FF:
        return "always"
    return " ".join(name for i, name in enumerate(HALF_DAYS) if bits & (0x200 >> i))


def game_text(args):
    """A message of the game's: its shape, numbers only (how many boxes a route reads through, its box type...)"""
    gi = textkit.get_item_texts(args.decomp)
    what = args.text
    if what.startswith("GI_"):
        if what not in gi:
            die(f"{what} isn't a line of the game's get-item table ({textkit.GET_ITEM_TABLE})")
        text_id = gi[what]
    else:
        try:
            text_id = int(what, 16)
        except ValueError:
            die(f"{what}: a text id (0x5B) or a get-item name (GI_POTION_RED)")
    shapes = textkit.game_shapes(args.decomp)
    if shapes is None:
        print(f"game-text: no extracted ROM ({rel(args.decomp / textkit.GAME_TEXT)}): build the decomp once with your "
              "ROM (scripts/build.sh), which extracts it")
        return
    if text_id not in shapes:
        die(f"0x{text_id:04X} isn't a message of the game's")
    shape = shapes[text_id]
    print(f"0x{text_id:04X}{f' ({what})' if what.startswith('GI_') else ''}: box type 0x{shape['type']:X}, icon "
          f"0x{shape['icon']:02X}, {shape['boxes']} box(es) of {', '.join(map(str, shape['lines']))} line(s), "
          f"{shape['choice'] or 'no choice'}, last code {shape['last'] or 'none'}, next message "
          f"{'none' if shape['next'] == 0xFFFF else '0x%04X' % shape['next']}")


def font(args):
    """The game's soundfonts, read from your extracted ROM: what each has (numbers and the decomp's names only)"""
    seqkit = sound_tools()
    indices = seqkit.game_fonts(args.decomp)
    if not indices:
        die(f"no extracted ROM ({rel(args.decomp / seqkit.GAME_FONTS)}): build the decomp once with your ROM "
            "(scripts/build.sh), which extracts it")
    if args.index is None:
        print(f"{'font':>4}  {'instruments':>11}  {'drums':>5}  {'effects':>7}  {'sample bank':<13} cache policy")
        for index in indices:
            f = seqkit.game_font(args.decomp, index)
            print(f"{index:>4}  {len(f['instruments']):>11}  {len(f['drums']):>5}  {len(f['effects']):>7}  "
                  f"{f['bank']:<13} {f['cache']}")
        print("tools/kit.py font N: one font's instruments, drums and effects")
        return
    if args.index not in indices:
        die(f"no Soundfont_{args.index} (the game's are {indices[0]} to {indices[-1]})")
    f = seqkit.game_font(args.decomp, args.index)

    def sample(name, rate=None):
        s = f["samples"].get(name)
        if s is None:
            return f"{name} (not extracted)"
        loop = f"looped {s['loop'][0]}-{s['loop'][1]}" if s["loop"] else "one-shot"
        return (f"{name}, {rate or s['rate']} Hz{' (its own ' + str(s['rate']) + ')' if rate else ''}, "
                f"{s['frames'] * 1000 // s['rate']} ms, {loop}")

    def envelope(name):
        points, release = f["envelopes"].get(name, ([], 0))
        return f"{name} ({' '.join(f'{d}/{a}' for d, a in points)}, release {release})"

    print(f"Soundfont_{args.index}{'' if f['name'] == f'Soundfont_{args.index}' else ' (' + f['name'] + ')'}: {f['bank']}, {f['cache']}; {len(f['instruments'])} instruments, "
          f"{len(f['drums'])} drums, {len(f['effects'])} effects")
    if f["instruments"]:
        print("instruments (program, define, envelope: delay/level points; its samples by note):")
    for inst in f["instruments"]:
        print(f"  {inst['program']:>3}  {inst['define']}  {envelope(inst['envelope'])}")
        for name, notes, rate in inst["samples"]:
            print(f"         {notes:<11} {sample(name, rate)}")
    if f["drums"]:
        print("drums (note indices, A0 = 0; a song's FONTANY_INSTR_DRUM plays them by note):")
    for d in f["drums"]:
        span = f"{d['lo']}" if d["lo"] == d["hi"] else f"{d['lo']}-{d['hi']}"
        print(f"  {span:>7}  pan {d['pan']:>3}  {sample(d['sample'], d['rate'])}")
    if f["effects"]:
        print("effects (number, define):")
    for e in f["effects"]:
        print(f"  {e['number']:>3}  {e['define']}  {sample(e['sample'])}")
    seq0 = args.decomp / "assets/audio/sequences/seq_0.prg.seq"
    if args.index in (0, 1) and seq0.exists():
        uses, channel = {}, None
        for line in seq0.read_text().splitlines():
            m = re.match(r"\.channel\s+(CHAN_\w+)", line)
            if m:
                channel = m.group(1)
            m = re.search(rf"\binstr\s+SF{args.index}_INST_(\d+)\b", line)
            if m:
                uses.setdefault(int(m.group(1)), []).append(channel)
        print(f"sequence 0's sound effects on it (instr SF{args.index}_INST_k lines, and channels that use each):")
        for inst in sorted(f["instruments"], key=lambda i: i["program"]):
            chans = list(dict.fromkeys(c for c in uses.get(inst["program"], []) if c))
            print(f"  {inst['program']:>3}  {len(uses.get(inst['program'], [])):>3} lines  "
                  f"{' '.join(chans[:3])}{' ...' if len(chans) > 3 else ''}")


def room(args):
    _, scenekit = place_tools()
    base = scenekit.baserom(args.decomp)
    if base is None:
        die(f"no extracted ROM ({rel(args.decomp / scenekit.BASEROM)}): build the decomp once with your ROM "
            "(scripts/build.sh), which extracts it")
    scenes = scenekit.scenes(args.decomp)
    names = scenekit.actor_names(args.decomp)
    objects = {i: n for n, i in scenekit.objects(args.decomp).items()}
    entr = {v: n for n, v in scenekit.entrance_scenes(args.decomp).items()}

    def actor(i):
        return names[i] if i < len(names) else hex(i)

    def entrance(e):
        return f"0x{e:04X} ({entr.get(e >> 9, hex(e >> 9))}, spawn {(e >> 4) & 0x1F}, layer {e & 0xF})"

    if args.all:
        worst = []
        for name, (_, file) in sorted(scenes.items()):
            if not (base / file).exists():
                continue
            data = scenekit.read_scene(base, file)
            for ex, who, params, where, layer in scenekit.exits_named(data, names):
                if ex >= 0x40:
                    worst.append(f"{name} {where} layer {layer}: {who} params 0x{params:04X} names exit 0x{ex:X}")
        if worst:
            print("\n".join(worst))
            sys.exit(1)
        print("No actor of any scene names an exit from 0x40 (MODPLACE_EXIT_FIRST), by its type: the exit copy is safe")
        return
    if args.find:
        room_find(args, base, scenes, names, objects, scenekit)
        return
    if args.scene not in scenes:
        die(f"{args.scene} isn't a scene of the game's (SCENE_*, include/tables/scene_table.h)")
    if args.into:
        room_into(args, base, scenes, names, scenekit, entrance)
        return
    file = scenes[args.scene][1]
    if not (base / file).exists():
        die(f"{file} isn't in {rel(base)}")
    data = scenekit.read_scene(base, file)
    keep = data["layers"][0]["keep"]
    print(f"{args.scene} ({file}): {len(data['rooms'])} rooms, layers {sorted(data['layers'])}, "
          + (f"sub-keep {objects.get(keep, hex(keep))}" if keep else "no sub-keep")
          + ". Numbers only, from your ROM: never copy them into the repo but as a line's fields")
    for other in scenekit.variants_of(args.decomp, args.scene)[1:]:
        print(f"Variants: {other} (a line with MODCOND_VARIANTS holds there too: tools/kit.py room {other})")
    col = data["collision"]
    if args.at is not None:
        room_at(args, data, scenekit, entrance)
        return
    if args.surfaces:
        room_surfaces(args, data, scenekit)
        return
    if args.flags:
        room_flags(args, data, names, scenekit)
        return
    if args.header:
        room_header(args, data, scenekit, objects)
        return
    if args.boss_room:
        room_boss_host(args, data, scenekit, names)
        return
    if col is not None:
        print(f"Collision: ({', '.join(map(str, col.min))}) to ({', '.join(map(str, col.max))}), {len(col.polys)} "
              f"polygons, {len(col.water)} water boxes (the scene's own: --at x,z for the ground at a point)")
        boxes = [w for w in col.water if args.room is None or w["room"] in (args.room, scenekit.WATERBOX_ROOM_ALL)]
        if boxes:
            table([(f"{w['index']}", "every room" if w["room"] == scenekit.WATERBOX_ROOM_ALL else f"room {w['room']}",
                    f"x {w['x']} to {w['x'] + w['xlen']}", f"z {w['z']} to {w['z'] + w['zlen']}",
                    f"surface y {w['y']}" + (" (off)" if w["disabled"] else "")) for w in boxes], "    ")
    for layer, info in sorted(data["layers"].items()):
        print(f"Layer {layer}:")
        print("  Link's spawns: " + "; ".join(f"{s['index']}: ({', '.join(map(str, s['pos']))}) facing "
                                               f"{s['rot'][1]}" for s in info["spawns"]))
        if info["transitions"]:
            print("  Doors between rooms (transition actors: a TRANSITION line names one by its actor and place):")
            table([(f"{t['index']}", f"rooms {t['rooms'][0]}/{t['rooms'][1]}", actor(t["id"]),
                    f"({', '.join(map(str, t['pos']))})", f"facing {t['rot']}", f"params 0x{t['params'] & 0x3FF:03X}")
                   for t in info["transitions"]], "    ")
        if info.get("paths"):
            print("  Paths (a person's hours walk path n with MODPATH_SCENE(n), src/mod_schedule.h; as far as the file "
                  "shows them, a path list having no length):")
            table([(f"{p['index']}", f"{p['count']} points", " ".join(f"({x}, {y}, {z})" for x, y, z in p["points"]))
                   for p in info["paths"]], "    ")
    ways = scenekit.room_ways(data, names)
    ways_max = scenekit.room_ways_max(MOD)
    import mod_memory  # noqa: E402

    sizes = scenekit.object_sizes(args.decomp, MOD)
    ids = scenekit.objects(args.decomp)
    space = mod_memory.OBJECT_SPACES.get(args.scene, mod_memory.OBJECT_SPACE)
    horse = args.scene in scenekit.horse_scenes(args.decomp)
    rewards = (("a heart container and the blue warp", ("OBJECT_GI_HEARTS", "OBJECT_WARP1")),
               ("a chest", ("OBJECT_BOX",)))
    # The solid actors' budget: each actor's headers' counts, read from the ROM's files
    by_actor = {n: i for i, n in enumerate(names)}
    counts = {by_actor[a]: [scenekit.header_counts(base, f, o) for f, o in hs]
              for a, hs in scenekit.dyna_headers(args.decomp).items() if a in by_actor}
    dyna_polys, dyna_verts = scenekit.dyna_limits(args.decomp, args.scene)
    margin = int(re.search(r"#define MODSOLID_MARGIN_POLYS (\d+)", (MOD / "src/mod_solid.h").read_text()).group(1))
    for r, rm in enumerate(data["rooms"]):
        if args.room is not None and r != args.room:
            continue
        for layer, info in sorted(rm.items()):
            trans, grottos = ways.get(layer, ways[0])[r]
            count = len(trans) + len(grottos)
            keep = (data["layers"].get(layer) or data["layers"][0])["keep"]
            room_space = scenekit.object_space(sizes, space, keep, info["objects"], horse, ids)
            print(f"Room {r}, layer {layer}: {count} ways out ({len(trans)} doors and halls, {len(grottos)} grotto holes) "
                  f"of MODBOSS_ROOM_WAYS {ways_max}"
                  + (": more than the boss kit can seal (ModRoom_Seal)" if count > ways_max else "")
                  + f"; objects: {room_space['used']:,} of {space:,} bytes, {room_space['slots']} of "
                  f"{scenekit.OBJECT_SLOTS} slots, {room_space['free']:,} left"
                  + (" (Epona's counted: she can be ridden here)" if horse else ""))
            fits = []
            for what, need in rewards:
                more = [ids[n] for n in need if ids[n] not in info["objects"]]
                extra = sum((sizes.get(o, 0) + 15) & ~15 for o in more)
                fits.append(f"{what} {'fits' if extra <= room_space['free'] else 'does not fit'}"
                            + (f" ({extra:,} bytes)" if more else " (in the list already)"))
            print(f"  The boss kit's rewards (ModObject_Request): {'; '.join(fits)}")
            est = scenekit.dyna_estimate(data, r, layer, counts)
            (plo, phi), (vlo, vhi) = est["polys"], est["verts"]
            print(f"  Solid actors in its list: {est['slots']} of {scenekit.DYNA_SLOTS} slots, {plo} to {phi} of "
                  f"{dyna_polys} polygons, {vlo} to {vhi} of {dyna_verts} vertices (an estimate from the list on its "
                  f"fullest half-day, {HALF_DAYS[9 - est['half_day']]}: what the game spawns by itself isn't counted, "
                  "and a listed actor may not attach; a piece is refused, not crashed, where it doesn't fit: play-test "
                  "it there)" + ("; room to spare" if phi + margin + MAX_SOLID_POLYS < dyna_polys else ""))
            print(f"  objects {', '.join(objects.get(o, hex(o)) for o in info['objects'])}")
            table([(f"{a['index']}", actor(a["id"]), f"({', '.join(map(str, a['pos']))})",
                    "rot (" + ", ".join(f"{v}" + ("r" if raw else "") for v, raw in zip(a["rot"], a["raw_rot"])) + ")",
                    f"params 0x{a['params']:04X}", "cs none" if a["cs"] == 0x7F else f"cs {a['cs']}",
                    half_days(a["half_days"]))
                   for a in info["actors"]] or [("(no actors)", "")], "    ")
    named = scenekit.named_exits(data, names)
    count = max(named) + 1 if named else 0
    print("Exits (an EXIT line's index; rot r: in binary angles, not degrees; params of an actor may name an exit "
          "only in some of its types):")
    for i, e in enumerate(scenekit.exit_list(data, 0, count)):
        if i in named:
            print(f"    0x{i:02X}: {entrance(e)}, named by {', '.join(sorted(named[i]))}")
    from modelkit import PIECE_EXIT  # noqa: E402 (scene_tools() put tools/ on the path)
    free = [i for i in range(0x1F) if i not in named]
    print("Free exit indices (no floor or actor of the scene names them): "
          + (", ".join(f"0x{i:02X}" for i in free) or "none")
          + (f"; a threshold's new exit, 0x{PIECE_EXIT - 1:02X}, is free here (tools/kit.py new-place exit --new)"
             if PIECE_EXIT - 1 in free else f"; 0x{PIECE_EXIT - 1:02X}, a threshold's, is taken: no threshold here"))
    room_flags(args, data, names, scenekit)


def flag_ranges(flags, lo, hi):
    """Runs of the numbers from lo to hi not in `flags`, as text ("0x05-0x07, 0x1A")"""
    free, start = [], None
    for f in list(range(lo, hi + 1)) + [None]:
        if f is not None and f not in flags:
            start = f if start is None else start
            continue
        if start is not None:
            end = (f if f is not None else hi + 1) - 1
            free.append(f"0x{start:02X}" if start == end else f"0x{start:02X}-0x{end:02X}")
            start = None
    return ", ".join(free) or "none"


def room_flags(args, data, names, scenekit):
    """kit.py room SCENE [--flags]: the switch, chest and collectible flags the scene's actors name by their params (the
    decomp's own macros: scenekit.flag_decoders), used and free, per layer; and the actors whose flags it can't read"""
    decoders = scenekit.flag_decoders(args.decomp)
    used = scenekit.flags_used(data, decoders, names)
    print("Flags the scene's actors name (their params, by the decomp's own macros; an actor names one only in some of "
          "its types, so this may say more, never fewer but for those not decoded):")
    for layer, info in sorted(used.items()):
        if len(used) > 1:
            print(f"  Layer {layer}:")
        for kind in scenekit.FLAG_KINDS:
            got = info[kind]
            if got:
                def who(pairs):
                    by = {}
                    for a, w in pairs:
                        by.setdefault(a, set()).add(w)
                    return ", ".join(f"{a} ({', '.join(sorted(ws))})" for a, ws in sorted(by.items()))
                print(f"    {kind}: " + "; ".join(f"0x{f:02X} {who(got[f])}" for f in sorted(got)))
        sw = info["switch"]
        print("    switch flags free: " + "; ".join(f"{what} {flag_ranges(sw, lo, hi)}"
                                                    for what, lo, hi in scenekit.SWITCH_RANGES))
        print(f"    chest flags free: {flag_ranges(info['chest'], 0, scenekit.CHEST_MAX)}")
        if info["undecoded"]:
            print("    not decoded: " + ", ".join(f"{a} x{n}" for a, n in sorted(info["undecoded"].items())))

def game_object(args):
    """kit.py object OBJECT_X [NAME] [--anim A] [--scale S] [--scene SCENE_X]: what one of the game's objects has, read
    from the decomp's asset XML and the user's extracted ROM (tools/objkit.py; numbers only, printed)"""
    _, scenekit = place_tools()
    import objkit  # noqa: E402

    base = scenekit.baserom(args.decomp)
    if base is None:
        die(f"no extracted ROM ({rel(args.decomp / scenekit.BASEROM)}): build the decomp once with your ROM "
            "(scripts/build.sh), which extracts it")
    files = scenekit.object_files(args.decomp)
    if args.object not in files:
        die(f"{args.object} isn't an object of the game's with a file (OBJECT_* or GAMEPLAY_*, object_table.h)")
    name = files[args.object]
    xml = objkit.xml_files(args.decomp).get(name)
    d = objkit.data(args.decomp, name)
    if xml is None or d is None:
        die(f"{name}: no asset XML ({objkit.XML_DIR}) or no file in {rel(base)}")
    seg = xml.segment
    print(f"{args.object} ({name}, {xml.xml}): {len(d)} bytes, segment {seg}. Numbers only, from your ROM: never copy "
          "them into the repo but as a line's fields")
    anims = {a["name"]: a for a in objkit.animations(xml, d)}
    if args.anim is not None and args.anim not in anims:
        die(f"--anim {args.anim}: not an animation of {name} ({', '.join(sorted(anims)) or 'it has none'})")
    skels = objkit.skeletons(xml, d)
    if args.name is not None:
        found_ = xml.named(args.name)
        if found_ is None:
            die(f"{args.name} isn't named in {xml.xml}")
        tag, attrs = found_
        if tag == "DList":
            pts, foreign, ended = objkit.dlist_points(d, objkit.offset(attrs), seg)
            box = objkit.bounds([p for p, _ in pts])
            print(f"{args.name}: {len(pts)} vertices" + (", its list didn't end where read: a bound to doubt"
                                                         if not ended else "")
                  + (f", reads segments {', '.join(f'0x{x:X}' for x in sorted(foreign))}" if foreign else ""))
            if box:
                lo, hi = box
                print(f"  bounds x {lo[0]} to {hi[0]}, y {lo[1]} to {hi[1]}, z {lo[2]} to {hi[2]} (model units; "
                      f"at --scale {args.scale}: {(hi[1] - lo[1]) * args.scale:.1f} tall)")
            return
        if tag not in ("Skeleton", "Animation", "PlayerAnimation"):
            die(f"{args.name} is a {tag}: name a skeleton, an animation or a display list")
        skels = [s for s in skels if s["name"] == args.name]
        if tag != "Skeleton":
            a = anims[args.name]
            print(f"{args.name}: {a['frames']} frames")
            return
    rows = []
    for s in skels:
        cells = [s["name"], f"{s['type']} {s['limb_type']}", f"{s['limbs']} limbs ({s['limb_max']} {s['limbs'] + 1})"]
        cells.append(f"{s['dlists']} dlists" if s["dlists"] is not None else "")
        try:
            segs = objkit.skeleton_segments(d, seg, s["offset"], s["limb_type"])
            box, unended, _ = objkit.pose(d, seg, s["offset"], anims[args.anim]["offset"] if args.anim else None, 0,
                                          s["limb_type"])
        except (ValueError, KeyError, IndexError, struct.error) as e:
            rows.append(tuple(cells + [f"not posed ({e})"]))
            continue
        need = ("needs segments " + ", ".join(f"0x{x:X}" for x in sorted(segs))) if segs else "self-contained"
        tall = (f"stands {box[1][1] - box[0][1]:.0f} units ({(box[1][1] - box[0][1]) * args.scale:.1f} at "
                f"{args.scale}" + (f", {len(unended)} limbs' lists not ended" if unended else "") + ")") if box else ""
        rows.append(tuple(cells + [need, tall]))
    if rows:
        print(f"Skeletons (standing heights {'in ' + args.anim + ' frame 0' if args.anim else 'in the bind pose'}; "
              "the segments its vanilla actor sets before drawing it):")
        table(rows)
    if args.name is None:
        if anims:
            print("Animations: " + ", ".join(f"{a['name']} {a['frames']}" for a in anims.values()))
        ids = scenekit.objects(args.decomp)
        names = scenekit.actor_names(args.decomp)
        users = [n for n in names if not n.startswith("0x") and scenekit.profile_object(args.decomp, n) == args.object]
        print("Actors whose profile names it: " + (", ".join(users) or "none"))
        scenes = scenekit.scenes(args.decomp)
        held = 0
        for _, (_, file) in sorted(scenes.items()):
            if (base / file).exists():
                held += sum(1 for rm in scenekit.read_scene(base, file)["rooms"] for info in rm.values()
                            if ids[args.object] in info["objects"])
        print(f"Rooms' object lists holding it (a layer each): {held} (room --find {args.object}: which)")
    if args.scene is not None:
        import mod_memory  # noqa: E402

        space = mod_memory.OBJECT_SPACES.get(args.scene, mod_memory.OBJECT_SPACE)
        print(f"In {args.scene}'s object space of {space} bytes: {len(d)} bytes, {100.0 * len(d) / space:.1f}% "
              f"(room {args.scene}: what its rooms leave)")


def room_find(args, base, scenes, names, objects, scenekit):
    """kit.py room --find ACTOR_X|OBJECT_X ...: every placement of the actors over the game's scenes, or the rooms whose
    object lists hold the objects (numbers only, from the user's ROM)"""
    import collections  # noqa: E402

    by_name = {n: i for i, n in enumerate(names)}
    by_object = {n: i for i, n in objects.items()}
    actor_ids = {by_name[n] for n in args.find if n in by_name}
    object_ids = {by_object[n] for n in args.find if n in by_object}
    for n in args.find:
        if n not in by_name and n not in by_object:
            die(f"--find {n}: not an actor (ACTOR_*, actor_table.h) or an object (OBJECT_*, object_table.h)")
    want = {i: scenekit.profile_object(args.decomp, names[i]) for i in actor_ids}
    rows, per_scene, params = [], collections.Counter(), collections.Counter()
    holders = []
    print("Numbers only, from your ROM: never copy them into the repo but as a line's fields")
    for scene, (_, file) in sorted(scenes.items()):
        if not (base / file).exists():
            continue
        data = scenekit.read_scene(base, file)
        for r, layer, e in scenekit.find_entries(data, actor_ids):
            if e.get("transition"):
                where = f"transition {e['index']} (rooms {e['rooms'][0]}/{e['rooms'][1]})"
                rot, obj = f"facing {e['rot']}", ""
            else:
                where = f"room {r}"
                rot = "rot (" + ", ".join(f"{v}" + ("r" if raw else "") for v, raw in zip(e["rot"], e["raw_rot"])) + ")"
                o = want[e["id"]]
                held = data["rooms"][r][layer]["objects"]
                obj = ("object: keep" if o in (None, "GAMEPLAY_KEEP") else
                       f"{o} in the room's list: " + ("yes" if by_object.get(o) in held else "no"))
            rows.append((scene, where, f"layer {layer}", f"{e['index']}", names[e["id"]],
                         f"({', '.join(map(str, e['pos']))})", rot, f"params 0x{e['params']:04X}",
                         half_days(e.get("half_days", 0x3FF)), obj))
            per_scene[scene] += 1
            params[(names[e["id"]], e["params"])] += 1
        for r, rm in enumerate(data["rooms"]):
            for layer, info in sorted(rm.items()):
                held = [objects[o] for o in info["objects"] if o in object_ids]
                if held:
                    holders.append((scene, f"room {r}", f"layer {layer}", ", ".join(held)))
    if actor_ids:
        print(f"{', '.join(n for n in args.find if n in by_name)}: {len(rows)} placements in {len(per_scene)} scenes "
              "(rot r: binary angles, not degrees)")
        table(rows or [("(none)", "")])
        print("Per scene: " + ", ".join(f"{s} {n}" for s, n in per_scene.most_common()))
        print("Commonest params (working values to start from: read each against the actor's source):")
        table([(a, f"params 0x{v:04X}", f"x{n}") for (a, v), n in params.most_common(10)] or [("(none)", "")])
    if object_ids:
        print(f"{', '.join(n for n in args.find if n in by_object)}: in {len(holders)} rooms' object lists")
        table(holders or [("(none)", "")])


def room_into(args, base, scenes, names, scenekit, entrance):
    """kit.py room SCENE_X --into: the exits of every scene that lead into SCENE_X, by its spawns"""
    entr = scenekit.entrance_scenes(args.decomp)
    files = {file: name for name, (_, file) in scenes.items()}
    spawns = scenekit.entrance_spawns(args.decomp)
    mine = [v for v, (file, _) in spawns.items() if files.get(file) == args.scene]
    if not mine:
        die(f"{args.scene} has no entrance scene (ENTR_SCENE_*, src/code/z_scene_table.c)")
    print(f"The exits leading into {args.scene}: an exit list has no length, so only the exits a floor or an actor's "
          "params name are seen, and an entrance the game's code writes itself is not. Numbers only, from your ROM")
    rows = []
    for scene, (_, file) in sorted(scenes.items()):
        if not (base / file).exists():
            continue
        data = scenekit.read_scene(base, file)
        named = scenekit.named_exits(data, names)
        if not named:
            continue
        for layer in sorted(data["layers"]):
            for i, e in enumerate(scenekit.exit_list(data, layer, max(named) + 1)):
                if i in named and (e >> 9) in mine:
                    rows.append((f"spawn {(e >> 4) & 0x1F}", scene, f"layer {layer}", f"exit 0x{i:02X}", entrance(e),
                                 "named by " + ", ".join(sorted(named[i]))))
    rows.sort(key=lambda r: (int(r[0].split()[1]), r[1]))
    table(rows or [("(none seen)", "")])


def room_boss_host(args, data, scenekit, names):
    """kit.py room SCENE_X N --boss-room: whether a boss's fight can be sealed in room N (ModRoom_Seal): its ways
    out as the kit classes them, their count, the room's type and the scene's exits"""
    if args.room is None:
        die("--boss-room: give the room (tools/kit.py room SCENE_X N --boss-room)")
    if not 0 <= args.room < len(data["rooms"]):
        die(f"{args.scene} has rooms 0 to {len(data['rooms']) - 1}")
    ways_max = scenekit.room_ways_max(MOD)
    rooms = scenekit.enum_names(args.decomp / "include/z64scene.h", "ROOM_TYPE_")
    ways = scenekit.room_ways(data, names)
    exits = scenekit.exit_types(data["collision"])
    for layer in sorted(ways):
        trans, grottos = ways[layer][args.room]
        print(f"Room {args.room}, layer {layer}, as a boss's room (ModRoom: docs/boss-kit.md, \"A fight in a room\"):")
        rows = [(f"transition {t['index']}", names[t["id"]] if t["id"] < len(names) else hex(t["id"]),
                 scenekit.way_kind(names[t["id"]] if t["id"] < len(names) else "", t["params"]),
                 {0: "both sides (out of the scene)", -1: "side -1", 1: "side 1"}[scenekit.way_side(t, args.room)],
                 f"({', '.join(map(str, t['pos']))})") for t in trans]
        rows += [(f"entry {a['index']}", "ACTOR_DOOR_ANA", "grotto", "-", f"({', '.join(map(str, a['pos']))})")
                 for a in grottos]
        table(rows or [("(no ways out)", "")], "    ")
        cant = scenekit.seal_refusals(trans, grottos, names, ways_max)
        print(f"  {len(trans) + len(grottos)} ways out of MODBOSS_ROOM_WAYS {ways_max}")
        kind = (data["rooms"][args.room].get(layer) or data["rooms"][args.room].get(0) or {}).get("settings", {})
        if kind.get("type") is not None:
            print(f"  {rooms.get(kind['type'], kind['type'])}" + (": the fight needs MOD_SEAL_FIGHT (an indoors "
                                                                  "room stops Link jumping and caps his run)"
                                                                  if rooms.get(kind["type"]) == "ROOM_TYPE_INDOORS"
                                                                  else ""))
        print(f"  The scene's exit surface types: {exits} (MOD_SEAL_EXITS clears each)")
        print("  It can be sealed" if not cant else "  It can't be sealed: " + "; ".join(cant))


def room_header(args, data, scenekit, objects):
    """kit.py room SCENE_X [room] --header: the scene's settings by layer and each room's, ids named from the decomp's
    enums (numbers only, from the user's ROM)"""
    inc = args.decomp / "include"
    seqs = scenekit.sequence_names(args.decomp)
    ambience = scenekit.enum_names(inc / "sequence.h", "AMBIENCE_ID_")
    rooms = scenekit.enum_names(inc / "z64scene.h", "ROOM_TYPE_")
    cams = scenekit.enum_names(inc / "z64camera.h", "CAM_SET_")
    modes = scenekit.enum_names(inc / "z64environment.h", "LIGHT_MODE_")

    def name(table, v):
        return table.get(v, f"0x{v:X}")

    for layer, info in sorted(data["layers"].items()):
        s = info["settings"]
        print(f"Layer {layer}:")
        print(f"  sub-keep: {objects.get(s['keep'], hex(s['keep'])) if s['keep'] else 'none'}")
        if s["sky"]:
            sky, config, mode = s["sky"]
            print(f"  sky: skybox {sky}, sky config {config}, {name(modes, mode)}")
        if s["lights"] is not None:
            near = [n for n, _ in s["lights"]]
            far = [f for _, f in s["lights"]]
            print(f"  light settings: {s['light_count']}" + (f" (fog near {min(near)} to {max(near)}, far {min(far)} to "
                                                            f"{max(far)})" if near else ""))
        if s["sound"]:
            spec, amb, seq = s["sound"]
            print(f"  sound: spec {spec}, {name(ambience, amb)}, {name(seqs, seq)}")
        print(f"  cutscene cameras {s['cs_cams']}, cutscene scripts {s['scripts']}"
              + "".join(f", {w}" for w, on in (("animated materials", s["mat_anim"]), ("a region", s["region"]),
                                               ("a map", s["map"])) if on))
        if s["cutscenes"]:
            print("  Actor cutscenes (an actor entry's cs names one; customValue 255 none):")
            table([(f"{i}", f"priority {c['priority']}", f"length {c['length']}", f"cs cam {c['cs_cam']}",
                    f"script {c['script']}", f"next {c['additional']}", f"custom {c['custom']}", f"hud {c['hud']}")
                   for i, c in enumerate(s["cutscenes"])], "    ")
    col = data["collision"]
    if col is not None and col.cameras:
        print("Background cameras (a floor's camera index): " + "; ".join(f"{i}: {name(cams, c)}"
                                                                          for i, c in enumerate(col.cameras)))
    for r, rm in enumerate(data["rooms"]):
        if args.room is not None and r != args.room:
            continue
        for layer, info in sorted(rm.items()):
            s = info["settings"]
            bits = [f"{name(rooms, s['type'])}" if s["type"] is not None else "no behaviour command"]
            if s["environment"] is not None:
                bits.append(f"environment 0x{s['environment']:X}")
            for what, v in (("time speed", s["time_speed"]), ("echo", s["echo"]), ("shape type", s["shape"])):
                if v is not None:
                    bits.append(f"{what} {v}")
            if s["sky_disables"]:
                bits.append(f"sky off {s['sky_disables'][0]}, sun and moon off {s['sky_disables'][1]}")
            if s["wind"]:
                bits.append(f"wind {s['wind']}")
            print(f"Room {r}, layer {layer}: " + ", ".join(bits))


def room_surfaces(args, data, scenekit):
    """kit.py room SCENE_X --surfaces: the scene's distinct surfaces with their polygons, each named by the surface
    preset (modelkit.SURFACES) whose fields it has"""
    import modelkit  # noqa: E402

    col = data["collision"]
    if col is None:
        die(f"{args.scene} has no collision header")
    counts = {}
    for p in col.polys:
        ny = p["n"][1]
        face = "floor" if ny > 0.5 else "ceiling" if ny < -0.8 else "wall"
        key = (face, p["floor_type"], p["wall_type"], p["floor_prop"], p["material"], p["hookshot"],
               p["horse_blocked"], p["conveyor_speed"], p["soft"])
        counts.setdefault(key, [0, p])[0] += 1
    print(f"Surfaces of {args.scene}'s collision ({len(col.polys)} polygons), each with the preset that matches it "
          "(modelkit.SURFACES: a scene or a piece of the mod's names one):")
    rows = []
    for key, (n, p) in sorted(counts.items(), key=lambda kv: -kv[1][0]):
        face, ftype, wtype, prop, material, hook, horse, conveyor, soft = key
        name = scenekit.MATERIALS[material] if material < len(scenekit.MATERIALS) else str(material)
        extras = [w for w, on in (("hookshot", hook), ("horse-blocked", horse), (f"conveyor {conveyor}", conveyor),
                                  ("soft", soft)) if on]
        rows.append((f"{n}", face, name, f"floor type {ftype}", f"wall type {wtype}", f"property {prop}",
                     " ".join(extras) or "-", modelkit.preset_of(p, args.decomp) or "(no preset)"))
    table(rows, "    ")


def room_at(args, data, scenekit, entrance):
    """kit.py room SCENE_X [room] --at x,z[,y]: the ground there, as the boss kit reads it (Collision.ground_at)"""
    col = data["collision"]
    if col is None:
        die(f"{args.scene} has no collision header")
    x, y, z = at_arg(args.at)
    print(f"The ground at ({x:g}, {z:g}): the scene's own collision only (no actor's platform: never MOVING), its water "
          "boxes as the file has them (an actor may move or turn one off)")
    if not col.in_bounds(x, z):
        print(f"  Outside the collision's box ({', '.join(map(str, col.min))}) to ({', '.join(map(str, col.max))}): "
              "the kit reads no ground there (kind none)")
    boxes = col.water_boxes_at(x, z)
    if boxes and args.room is None:
        print("  Water boxes over it (the game asks only those on in Link's room: give the room to ask as it does): "
              + "; ".join(f"{w['index']}: y {w['y']}, "
                          + ("every room" if w["room"] == scenekit.WATERBOX_ROOM_ALL else f"room {w['room']}")
                          + (", off" if w["disabled"] else "") for w in boxes))
    ground = col.ground_at(x, z, args.room)
    if not ground:
        print("  No floor over it")
        return
    count = 1 + max(g["poly"]["exit"] for g in ground)
    exits = scenekit.exit_list(data, 0, count)
    # The floor the game's raycast finds from y + 80 (ModBoss_IsDryLand's reach)
    marked = None
    if y is not None:
        marked = next((g for g in ground if g["y"] <= y + 80), None)
    rows = []
    for g in ground:
        p = g["poly"]
        ex = p["exit"]
        leads = ""
        if ex:
            leads = f"exit 0x{ex - 1:02X}" + (f" -> {entrance(exits[ex - 1])}" if ex - 1 < len(exits) else "")
        water = ""
        if g["water"] is not None:
            w = g["water"]
            water = (f"water {w['y']} (box {w['index']}, "
                     + ("every room" if w["room"] == scenekit.WATERBOX_ROOM_ALL else f"room {w['room']}") + ")")
        material = scenekit.MATERIALS[p["material"]] if p["material"] < len(scenekit.MATERIALS) else p["material"]
        rows.append(("*" if g is marked else "", f"y {round(g['y'], 1) + 0.0:.1f}", g["kind"], " ".join(g["flags"]) or "-",
                     "safe" if g["safe"] else "not safe", f"normal y {p['n'][1]:.2f}",
                     f"type {p['floor_type']} prop {p['floor_prop']}", material, leads, water, f"poly {p['index']}"))
    print("  Floors, top first (kind and flags as ModBoss_ClassifyGround's; safe as ModBoss_IsSafeGround's"
          + ("; * the one found from y + 80, as ModBoss_IsDryLand looks" if y is not None else "") + "):")
    table(rows, "    ")
    print("  Over each floor:")
    for g in ground:
        c = col.ceiling_at(x, z, g["y"])
        print(f"    y {round(g['y'], 1) + 0.0:.1f}: " + (f"ceiling at {c[0]:.1f} ({c[0] - g['y']:.0f} over it)" if c else "open (none "
                                         "within 2000)"))
    if y is not None:
        if marked is None:
            print(f"  No floor at or under y {y:g} + 80")
            return
        walls = col.walls_at(x, z, args.radius, marked["y"] + 10, marked["y"] + 140)
        print(f"  Walls within {args.radius:g} between y + 10 and y + 140 (the game's classes): "
              + ("none" if not walls else "; ".join(
                  f"{d:.0f} away (poly {p['index']}, wall type {p['wall_type']}"
                  + (", hookshot" if p["hookshot"] else "") + (", damages" if p["wall_damage"] else "") + ")"
                  for d, p in walls[:12]) + (f"; and {len(walls) - 12} more" if len(walls) > 12 else "")))
        print(f"  --pos {x:.0f},{marked['y']:.0f},{z:.0f}")
