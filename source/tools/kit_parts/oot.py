"""
Ocarina of Time, read from the user's own ROM: kit.py oot scene, room, object, collision, skel, dl and piece (the
readers' tools/romio/oot.py; a room's calls into the draw-time segments, with what draws after each, and a scene's
pieces too). Names, counts, offsets and hashes only, printed: never a position, a colour or a byte.

kit.py oot render draws a piece for the eye check (tools/romio/render.py) into a picture written outside the repo,
never committed and never made in CI: what it shows is the user's own ROM's.

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""

OOT_WHAT = ("scene", "room", "object", "collision", "skel", "dl", "piece", "render")
OOT_NOTE = ("Names, counts, offsets and hashes only, from your Ocarina of Time ROM: never copy them into the repo but "
            "as a description's numbers")


def oot_reader(args):
    """The user's OoT ROM, read (--rom, else MOD_OOT_ROM, else one in rom/)"""
    from romio import oot, rom as romio_rom  # noqa: E402

    path = romio_rom.rom_path("oot", args.rom)
    if path is None or not path.is_file():
        die("no Ocarina of Time ROM: give --rom PATH or set MOD_OOT_ROM")
    try:
        return oot.Oot(path)
    except (romio_rom.RomError, oot.OotError) as e:
        die(str(e))


def oot_number(text, what):
    try:
        return int(text, 0)
    except ValueError:
        die(f"{what} {text!r}: a number (0x7440)")


def oot_segments_list(text):
    return tuple(oot_number(t, "--draw") for t in text.split(",") if t) if text else ()


def oot_summary(s):
    """A walk's counts on one line (gbi.summary's)"""
    fmts = ", ".join(f"{k} {v}" for k, v in sorted(s["formats"].items()))
    by_seg = ", ".join(f"segment 0x{k:X} {v}" for k, v in sorted(s["textures_by_segment"].items()))
    refs = ", ".join(f"0x{k:X} {v}" for k, v in sorted(s["refs"].items()))
    draw = ", ".join(f"0x{k:X} x{v}" for k, v in sorted(s["draw_calls"].items())) or "none"
    out = (f"{s['commands']} commands, {s['calls']} calls, {s['triangles']} triangles, {s['vertices']} distinct "
           f"vertices ({s['vtx_loads']} loads), {s['textures']} textures ({by_seg or 'none'}; {fmts or '-'}), "
           f"{s['sites']} pointer words (by segment: {refs or 'none'}), calls into draw-time segments: {draw}, "
           f"{s['combiners']} combiners, {s['lit_tris']} triangles lit (the rest unlit, their colours baked in)")
    if s["unloaded_images"]:
        out += f", {s['unloaded_images']} images set and never loaded"
    if s["segment_sets"]:
        out += f", {s['segment_sets']} segments set by the lists themselves"
    return out


def oot_object_name(oid):
    from romio.oot_names import OBJECT_NAMES  # noqa: E402

    return OBJECT_NAMES[oid] if 0 <= oid < len(OBJECT_NAMES) else f"0x{oid:X}"


def oot_file(o, spec, reads):
    """A file of the ROM to read lists in: OBJECT_X (segment 6), SCENE_X (its scene file, 2), SCENE_X:N (room N, 3,
    with its scene file at 2) or file:N (a file of the file table, 6); `reads` other objects at other segments.
    (label, {segment: bytes}, its own segment, {segment: packer source})"""
    from romio import oot  # noqa: E402

    try:
        if ":" in spec and not spec.startswith("file:"):
            sname, n = spec.rsplit(":", 1)
            scene = o.scene(sname)
            room = scene.room(oot_number(n, "room"))
            label = f"{scene.name} room {room.n} (file {room.index})"
            segs, own = room.segments(), oot.ROOM_SEGMENT
            sources = {oot.ROOM_SEGMENT: o.room_source(room)}
        elif spec.upper().startswith("SCENE_"):
            scene = o.scene(spec)
            label = f"{scene.name} (file {scene.index})"
            segs, own = {oot.SCENE_SEGMENT: scene.data}, oot.SCENE_SEGMENT
            sources = {oot.SCENE_SEGMENT: o.scene_source(scene)}
        elif spec.startswith("file:"):
            index = oot_number(spec[5:], "file")
            from romio import pack  # noqa: E402

            data = o.file(index)
            label = f"file {index}"
            segs, own = {oot.OBJECT_SEGMENT: data}, oot.OBJECT_SEGMENT
            sources = {own: pack.Source(f"oot:file_{index}", "oot", ("dma", index), data)}
        else:
            row = o.object(spec)
            label = f"{row.name} (0x{row.id:X}, file {row.index})"
            src = o.object_source(spec)
            segs, own, sources = {oot.OBJECT_SEGMENT: src.data}, oot.OBJECT_SEGMENT, {oot.OBJECT_SEGMENT: src}
        for r in reads or ():
            seg, _, obj = r.partition("=")
            src = o.object_source(obj)
            segs[oot_number(seg, "--reads")] = src.data
            sources[oot_number(seg, "--reads")] = src
    except (oot.OotError, IndexError) as e:
        die(f"{spec}: {e}")
    return label, segs, own, sources


def oot_scene(o, args):
    from romio import oot  # noqa: E402

    if not args.args:
        die("kit.py oot scene SCENE_X (or its id, 0x43)")
    try:
        s = o.scene(args.args[0])
    except oot.OotError as e:
        die(str(e))
    r = s.row
    print(f"{s.name} (0x{s.id:X}, {r.file}): file {s.index}, 0x{len(s.data):X} bytes, {o.rom.codec(s.index)}, sha1 "
          f"{o.rom.file_sha1(s.index)}, draw config 0x{r.draw_config:X}, title card file {r.title_index}. {OOT_NOTE}")
    print("  header: " + ", ".join(oot.COMMANDS[c.code] for c in s.header))
    alts = s.alternate_headers()
    print(f"  alternate headers: {len(alts)} slots, {sum(1 for a in alts if a is not None)} set")
    rooms = s.rooms()
    print(f"  rooms: {len(rooms)}")
    for rr in rooms:
        print(f"    room {rr.n}: file {rr.index}, 0x{rr.vrom_end - rr.vrom_start:X} bytes")
    for code, what in ((0x00, "spawns"), (0x0E, "transition actors"), (0x0F, "light settings")):
        got = s.at(code)
        if got:
            print(f"  {what}: {got[0]} at 0x{got[1]:X}")
        if code == 0x0E:
            for front, back, actor, _params in s.transitions():
                print(f"    rooms {front} and {back}: actor 0x{actor:03X}")
    for code, what in ((0x06, "entrance list"), (0x13, "exit list"), (0x0D, "path list"), (0x17, "cutscene")):
        c = s.cmd.get(code)
        if c:
            print(f"  {what} at 0x{c.d2 & 0xFFFFFF:X}")
    keep = s.keep_object()
    if keep is not None:
        print(f"  keep object: {oot_object_name(keep)}")
    col = s.collision()
    if col:
        oot_print_collision(col)
        oot_print_landmarks(s, col)
    if getattr(args, "check", None):
        if not col:
            die(f"{s.name} has no collision to check {args.check} against")
        errors = oot_check_description(col, args.check)
        for e in errors:
            print(f"error: {args.check}: {e}", file=sys.stderr)
        if errors:
            sys.exit(1)
        print(f"  {args.check}: every spawn and landmark on a floor at its height (not an exit's), every exit floor "
              "its exit's, every way's sides and every path's legs on floors")


# How far up a path's next step may be (a stair's riser: Link steps up it), and down before it's a drop off a ledge,
# and how far apart the checked points along a leg are
CHECK_STEP_UP = 30
CHECK_DROP = 60
CHECK_STRIDE = 10
CHECK_WAY_SIDE = 60  # How far each side of a way between rooms its floor is looked for


def oot_check_description(col, path):
    """A scene of another game's description (tools/scenes/<name>.py, its ForeignScene) checked against its piece's
    collision, read from the user's own ROM: each spawn and landmark over a floor within a unit of its height and not
    an exit's floor; each exit floor's polygons (the exit's, every one) inside its box at its height; each way's sides
    on floors; each path's legs walked in strides on floors (no step up past a riser, no drop off a ledge, no exit
    floor). Errors as text, numbers of the description's only (never the ROM's bytes)"""
    import math  # noqa: PLC0415

    import scenekit  # noqa: PLC0415

    scene = scenekit.load_description(path)
    exits = {i for i, surf in enumerate(col.surfaces) if surf["exit"]}
    errors = []

    def on_floor(what, pos):
        found = col.floor_at(*pos)
        if found is None:
            errors.append(f"{what} at {pos}: over no floor")
        elif abs(found[1] - pos[1]) > 1:
            errors.append(f"{what} at {pos}: its floor is at y {found[1]:.0f}")
        elif found[0].type in exits:
            errors.append(f"{what} at {pos}: on an exit's floor")

    for sp in scene.spawns:
        on_floor(f"spawn {getattr(sp, 'name', '?')}", sp.pos)
    for m in scene.landmarks:
        on_floor(f"landmark {m.name}", m.pos)
    for f in scene.exit_floors:
        polys = col.exit_polygons(f.exit)
        if not polys:
            errors.append(f"exit floor {f.exit}: the collision has no polygon of that exit")
        for poly in polys:
            corners = [col.vertices[i] for i in poly.corners]
            if not all(f.lo[0] <= x <= f.hi[0] and f.lo[1] <= z <= f.hi[1] and abs(y - f.y) <= 1
                       for x, y, z in corners):
                errors.append(f"exit floor {f.exit}: its polygon {poly.index} lies outside its box "
                              f"({f.lo}-{f.hi}, y {f.y})")
    for d in scene.doors:
        fx, fz = d.facing()
        for side, room in ((-1, d.rooms[0]), (1, d.rooms[1])):
            x, z = d.pos[0] + side * fx * CHECK_WAY_SIDE, d.pos[2] + side * fz * CHECK_WAY_SIDE
            if col.floor_at(x, d.pos[1], z) is None:
                errors.append(f"the {d.kind} at {d.pos}: no floor on room {room}'s side ({x:.0f}, {z:.0f})")
    for n, p in enumerate(scene.paths):
        for a, b in zip(p.points, p.points[1:]):
            y = a[1]
            steps = max(1, int(math.dist((a[0], a[2]), (b[0], b[2])) // CHECK_STRIDE))
            for i in range(1, steps + 1):
                x, z = a[0] + (b[0] - a[0]) * i / steps, a[2] + (b[2] - a[2]) * i / steps
                found = col.floor_at(x, y, z, reach=CHECK_STEP_UP)
                if found is None or found[1] < y - CHECK_DROP or found[0].type in exits:
                    what = "no floor" if found is None else ("an exit's floor" if found[0].type in exits else
                                                             f"a drop to y {found[1]:.0f}")
                    errors.append(f"path {n}: the leg {a} to {b} meets {what} at ({x:.0f}, {z:.0f}) from y {y:.0f}")
                    break
                y = found[1]
            else:
                if abs(y - b[1]) > 1:
                    errors.append(f"path {n}: the leg {a} to {b} ends on a floor at y {y:.0f}")
    return errors


def oot_print_landmarks(s, col):
    """Each spawn's room and the floor under it, and each exit's floor polygons (a description's landmarks are
    checked against these): indices only, never a position"""
    from romio import oot  # noqa: E402

    try:
        spawns, entrances = s.spawns(), s.entrances()
    except oot.OotError as e:
        die(str(e))
    rooms = dict(entrances)
    for sp in spawns:
        f = col.floor_at(*sp.pos)
        under = (f"over polygon {f[0].index} (surface type {f[0].type}"
                 f"{', exit ' + str(col.surface_of(f[0])['exit']) if col.surface_of(f[0])['exit'] else ''})"
                 if f else "over no floor of the scene's collision")
        print(f"    spawn {sp.index}: room {rooms.get(sp.index, '?')}, {under}")
    for n in col.exits():
        print(f"    exit {n}'s floor: polygons " + ", ".join(str(p.index) for p in col.exit_polygons(n)))


def oot_print_collision(col):
    o = col.offsets
    at = lambda k: f" at 0x{o[k]:X}" if o[k] is not None else ""  # noqa: E731
    print(f"  collision at 0x{col.offset:X}: {col.n_vertices} vertices{at('vertices')}, {col.n_polygons} polygons"
          f"{at('polygons')}, {len(col.surfaces)} surface types{at('surfaces')}, {len(col.bgcams)} cameras"
          f"{at('bgcams')}, {col.n_waterboxes} water boxes{at('waterboxes')}")
    from romio import oot  # noqa: E402

    for i, s in enumerate(col.surfaces):
        fields = []
        for f in ("bgcam", "exit", "floor_type", "wall_type", "floor_property", "floor_effect", "light", "echo",
                  "hookshot", "conveyor_speed", "conveyor_direction", "soft", "horse_blocked", "unk18", "unk27"):
            if s[f] or f in ("bgcam", "light"):
                fields.append(f"{f} {s[f]}")
        material = oot.MATERIALS[s["material"]] if s["material"] < len(oot.MATERIALS) else s["material"]
        extra = ""
        if col.conveyors[i]:
            extra = f"; a conveyor floor ({col.conveyors[i]} polygons with vIB's conveyor bit)"
            if s["exit"]:
                extra += f": it carries Link into exit {s['exit']}"
        print(f"    surface type {i} ({col.uses[i]} polygons): material {material}, " + ", ".join(fields) + extra)
    for setting, count, data in col.bgcams:
        print(f"    camera: setting 0x{setting:X}, {count} points{'' if data else ', no data'}")
    flags = ", ".join(f"{oot.POLY_FLAG_NAMES[k]} {n}" for k, n in sorted(col.flags.items())) or "none"
    print(f"    polygons' flag bits: {flags}")
    bad = col.problems()
    print("    in Majora's Mask: " + ("every value means the same" if not bad else
                                      "means something else: " + "; ".join(bad) + " (a description maps it, or it "
                                      "is refused)"))


def oot_room(o, args):
    from romio import gbi, oot  # noqa: E402

    if len(args.args) < 2:
        die("kit.py oot room SCENE_X N")
    try:
        s = o.scene(args.args[0])
        r = s.room(oot_number(args.args[1], "room"))
    except (oot.OotError, IndexError) as e:
        die(str(e))
    print(f"{s.name} room {r.n}: file {r.index}, 0x{len(r.data):X} bytes, sha1 {o.rom.file_sha1(r.index)}. "
          f"{OOT_NOTE}")
    print("  header: " + ", ".join(oot.COMMANDS[c.code] for c in r.header))
    try:
        shape = r.shape()
    except oot.OotError as e:
        die(str(e))
    print(f"  shape: type {shape.type}, {shape.count} entries at 0x{shape.entries_at:X}: " +
          ", ".join(f"opa {'0x%X' % (a & 0xFFFFFF) if a else 'none'} xlu {'0x%X' % (b & 0xFFFFFF) if b else 'none'}"
                    for a, b in shape.entries))
    objs = r.objects()
    print(f"  objects: {len(objs)}: " + (", ".join(oot_object_name(x) for x in objs) or "none"))
    actors = r.actors()
    print(f"  actors: {len(actors)}: " + (", ".join(f"0x{a:03X}" for a in actors) or "none"))
    draw = oot_segments_list(args.draw) or oot.SCENE_DRAW
    try:
        w = r.walk(draw=draw, strict=False)
    except gbi.GbiError as e:
        die(f"its lists: {e}")
    print("  lists: " + oot_summary(gbi.summary(w)))
    if w.unknown_refs:
        print("  pointers into segments neither the scene's, the room's nor --draw's: " +
              ", ".join(f"0x{k:X} {v}" for k, v in sorted(w.unknown_refs.items())))
    oot_print_calls(r, draw)


def oot_print_calls(r, draw):
    """Each call of a room's lists into a draw-time segment, and what draws after it (the scene's materials are
    chosen from these): names and offsets only, never a colour"""
    from romio import gbi  # noqa: E402

    try:
        sites = r.walk(draw=draw, strict=False, calls=True).call_sites
    except gbi.GbiError as e:
        die(f"its lists: {e}")
    print(f"  calls into draw-time segments: {len(sites)}")
    for cs in sites:
        reads = ", ".join(cs.reads) or "no triangle after it"
        uses = [what for what, on in (("the primitive colour", cs.prim), ("the environment colour", cs.env)) if on]
        before = [what for what, on in (("primitive", cs.prim_set), ("environment", cs.env_set)) if on]
        tiles = f"; tiles set before its triangle: {', '.join(str(t) for t in cs.tiles)}" if cs.tiles else ""
        cycle = cs.cycle or "the game's (no list of the room's sets it)"
        print(f"    segment 0x{cs.target:X} called at 0x{cs.seg:X}:0x{cs.at - 4:X}; cycle {cycle}; its combiner reads "
              f"{reads}"
              f"{' (' + ' and '.join(uses) + ')' if uses else ''}; the room's lists set "
              f"{' and '.join(before) or 'neither colour'} before it{tiles}")


def oot_object(o, args):
    from romio import oot  # noqa: E402

    if not args.args:
        die("kit.py oot object OBJECT_X (or its id, 0x5E)")
    try:
        row = o.object(args.args[0])
    except oot.OotError as e:
        die(str(e))
    print(f"{row.name} (0x{row.id:X}): file {row.index}, 0x{row.vrom_end - row.vrom_start:X} bytes, "
          f"{o.rom.codec(row.index)}, sha1 {o.rom.file_sha1(row.index)}. {OOT_NOTE}")
    import foreign  # noqa: E402 - the fill's build side: the pieces' descriptions (tools/fills/)

    # A scene's description (a ScenePiece) has no object: only an object's pieces are asked
    piece = [d.PIECE for d in foreign.descriptions().values()
             if d.GAME == "oot" and getattr(d.PIECE, "obj", None)
             and oot.lookup(oot.OBJECT_NAMES, d.PIECE.obj, "object") == row.id]
    for p in piece:
        print(f"  the quest's piece {p.name} is made from it (kit.py oot piece {p.name})")


def oot_collision(o, args):
    from romio import oot  # noqa: E402

    if not args.args:
        die("kit.py oot collision SCENE_X | OBJECT_X OFFSET")
    spec = args.args[0]
    try:
        if spec.upper().startswith("SCENE_"):
            col = o.scene(spec).collision()
            if col is None:
                die(f"{spec} has no collision header")
            print(f"{spec}'s collision. {OOT_NOTE}")
        else:
            if len(args.args) < 2:
                die("kit.py oot collision OBJECT_X OFFSET (its CollisionHeader's offset in the object)")
            src = o.object_source(spec)
            col = oot.Collision(src.data, oot_number(args.args[1], "offset"), oot.OBJECT_SEGMENT)
            print(f"{spec}'s collision at {args.args[1]}. {OOT_NOTE}")
    except oot.OotError as e:
        die(str(e))
    oot_print_collision(col)


def oot_skel(o, args):
    from romio import gbi, oot  # noqa: E402

    if len(args.args) < 2:
        die("kit.py oot skel OBJECT_X OFFSET [--limb lod|standard]")
    label, segs, own, _ = oot_file(o, args.args[0], args.reads)
    off = oot_number(args.args[1], "offset")
    try:
        limb, flex, limbs = oot.skeleton(segs[own], off, own, args.limb)
    except oot.OotError as e:
        die(str(e))
    flex_text = "" if flex is None else f", flex, {flex} with lists"
    print(f"{label}: skeleton at 0x{off:X}, {len(limbs)} {limb} limbs{flex_text}. {OOT_NOTE}")
    draw = oot_segments_list(args.draw) or oot.SKELETON_DRAW
    totals = {}
    for lb in limbs:
        parts = []
        for which, dl in zip(("near", "far"), lb.dls):
            if not dl:
                continue
            w = gbi.Walk(segs, draw=draw, strict=False)
            try:
                w.run(dl)
            except gbi.GbiError as e:
                die(f"limb {lb.index}'s {which} list: {e}")
            t = totals.setdefault(which, [0, 0])
            t[0] += len(w.tris)
            t[1] += len(w.vertices())
            parts.append(f"{which} 0x{dl & 0xFFFFFF:X} ({len(w.tris)} triangles)")
        child = "-" if lb.child == 0xFF else lb.child
        sibling = "-" if lb.sibling == 0xFF else lb.sibling
        print(f"  limb {lb.index:2} at 0x{lb.offset:X}: child {child}, sibling {sibling}; " +
              (", ".join(parts) or "no list"))
    for which, (t, v) in totals.items():
        print(f"  {which} lists: {t} triangles, {v} vertices (each limb's distinct, summed)")


def oot_dl(o, args):
    from romio import gbi, pack  # noqa: E402

    if len(args.args) < 2:
        die("kit.py oot dl FILE OFFSET... [--draw 8,9] [--reads 4=OBJECT_GAMEPLAY_KEEP] [--pack]")
    label, segs, own, sources = oot_file(o, args.args[0], args.reads)
    roots = [(own << 24) | oot_number(a, "offset") for a in args.args[1:]]
    draw = oot_segments_list(args.draw)
    print(f"{label}: {len(roots)} lists. {OOT_NOTE}")
    w = gbi.Walk(segs, draw=draw, strict=False)
    try:
        for r in roots:
            w.run(r)
    except gbi.GbiError as e:
        die(str(e))
    print("  " + oot_summary(gbi.summary(w)))
    if w.unknown_refs:
        print("  pointers into segments neither given (--reads) nor set at draw time (--draw): " +
              ", ".join(f"0x{k:X} {v}" for k, v in sorted(w.unknown_refs.items())))
    if args.pack:
        try:
            p = pack.Packer("dl", sources, seg=own, draw=draw)
            for r in roots:
                p.dl(f"DL_{r & 0xFFFFFF:X}", r)
            oot_print_piece(p.pack(), w)
        except (pack.PackError, gbi.GbiError) as e:
            die(f"packed: {e}")


def oot_print_piece(piece, source_walk):
    pr = piece.program
    a = piece.audit()
    same = a.signature() == source_walk.signature()
    refs = ", ".join(f"0x{k:X} {v}" for k, v in sorted(a.refs.items()))
    print(f"  packed: 0x{piece.size:X} bytes, segment 0x{piece.seg:X}, sha1 {pr.sha1}; {pr.count('copy')} copies, "
          f"{pr.count('zero')} zeros, {pr.count('reloc')} relocations, {pr.count('put32')} words of the mod's own")
    for f in pr.files:
        kept = sum(o[4] for o in pr.ops if o[0] == "copy" and o[1] == f.name)
        print(f"    from {f.name} (file {f.locator[1]}, 0x{f.size:X} bytes): 0x{kept:X} kept")
    print(f"    its lists walked again in the packed copy: segment references {refs or 'none'}; the same "
          f"triangles, texture bytes and modes as the source's: {'yes' if same else 'NO'}")


def oot_piece(o, args):
    from romio import gbi, oot, pack  # noqa: E402

    import foreign  # noqa: E402 - the fill's build side: the pieces' descriptions (tools/fills/)

    pieces = {}
    for m in foreign.descriptions().values():
        if m.GAME == "oot":
            for n in getattr(m.PIECE, "names", [m.PIECE.name]):
                pieces[n] = m.PIECE
    if not args.args or args.args[0] not in pieces:
        die("kit.py oot piece NAME, one of: " + ", ".join(pieces))
    name = args.args[0]
    d = pieces[name]
    print(f"{name}: {d.about}. {OOT_NOTE}")
    try:
        if hasattr(d, "pack_all"):  # a scene's piece (romio's ScenePiece): its pieces packed together
            p, piece, _others = d.piece(o, name)
        else:
            p = d.packer(o)
            piece = p.pack()
    except (pack.PackError, gbi.GbiError, oot.OotError) as e:
        die(str(e))
    src = ", ".join(f"0x{k:X} {v}" for k, v in sorted(p.walk.refs.items()))
    print(f"  its lists in the source: segment references {src}")
    oot_print_piece(piece, p.walk)
    for r in piece.program.roots:
        size = f", 0x{r.size:X} bytes" if getattr(r, "size", None) else ""
        print(f"    root {r.name} at 0x{r.offset:X} ({r.kind}{size})")
    for seg, holder in sorted(piece.program.bases.items()):
        print(f"    based: its relocations into segment 0x{seg:X} count from {holder}'s hole")


# Link's skeleton's limbs by name (PLAYER_LIMB_X is the skeleton's limb X - 1: adult Link's limbs are in Player's
# order, decomp/include/z64player.h)
OOT_PLAYER_LIMBS = ("ROOT", "WAIST", "LOWER_ROOT", "RIGHT_THIGH", "RIGHT_SHIN", "RIGHT_FOOT", "LEFT_THIGH", "LEFT_SHIN",
                    "LEFT_FOOT", "UPPER_ROOT", "HEAD", "HAT", "COLLAR", "LEFT_SHOULDER", "LEFT_FOREARM", "LEFT_HAND",
                    "RIGHT_SHOULDER", "RIGHT_FOREARM", "RIGHT_HAND", "SHEATH", "TORSO")
# The pose a skeleton is drawn in: Link's standing frame (Majora's Mask's own animation, read from the decomp's
# extracted assets, the user's MM ROM's), or every rotation zero
OOT_POSE_ANIM = ("decomp/extracted/n64-us/assets/misc/link_animetion/link_animetion.c",
                 "gPlayerAnim_link_normal_wait_Data")


# The environment colour a piece's lists are drawn with when --env doesn't give one, as its drawing actor sets it:
# adult Link's tunic is the Kokiri tunic's green (OoT's Player_DrawImpl, sTunicColors[PLAYER_TUNIC_KOKIRI]); any other
# piece's, white
OOT_RENDER_ENV = {"oot_link_boy": (30, 105, 27)}


def oot_pose(kind, count):
    from romio import render  # noqa: E402

    if kind == "zero":
        return render.zero_pose(count)
    path = MOD / OOT_POSE_ANIM[0]
    if not path.is_file():
        die(f"{OOT_POSE_ANIM[0]} isn't there (scripts/setup.sh extracts it): use --pose zero")
    text = path.read_text()
    m = re.search(r"s16 %s\[\] = \{(.*?)\};" % OOT_POSE_ANIM[1], text, re.S)
    if not m:
        die(f"{OOT_POSE_ANIM[1]} isn't in {OOT_POSE_ANIM[0]}")
    vals = [int(v, 16) if "x" in v else int(v) for v in re.findall(r"-?0x[0-9A-Fa-f]+|-?\d+", m.group(1))]
    vals = [int(v) for v in vals[:render.FRAME_S16]]
    joints = render.player_pose(vals)
    return joints[:count + 1]


def oot_limb(text, count):
    name = text.upper().removeprefix("PLAYER_LIMB_")
    if name in OOT_PLAYER_LIMBS:
        return OOT_PLAYER_LIMBS.index(name)
    n = oot_number(text, "--on")
    if not 0 <= n < count:
        die(f"--on {text}: a limb of the skeleton (0 to {count - 1}) or one of {', '.join(OOT_PLAYER_LIMBS)}")
    return n


def oot_render(o, args):
    """kit.py oot render PIECE ROOT OUT.png: a piece's skeleton posed, or one list alone, or a skeleton with a limb's
    list swapped for ROOT (--on LIMB --skel SKEL), drawn for the eye check outside the repo"""
    from romio import gbi, oot, pack, render  # noqa: E402

    import foreign  # noqa: E402

    if len(args.args) != 3:
        die("kit.py oot render PIECE ROOT OUT.png [--yaw D] [--pitch D] [--on LIMB --skel SKEL] [--pose wait|zero] "
            "[--env R,G,B] [--size N]")
    name, root, out = args.args
    out = Path(out).resolve()
    if out == MOD or MOD in out.parents:
        die(f"{out}: a picture of your ROM's is written outside the repo (a scratch folder), never in it")
    descs = {}
    for m in foreign.descriptions().values():
        if m.GAME == "oot":
            for n in getattr(m.PIECE, "names", [m.PIECE.name]):
                descs[n] = m.PIECE
    if name not in descs:
        die("kit.py oot render PIECE: one of " + ", ".join(descs))
    d = descs[name]
    try:
        piece = d.piece(o, name)[1] if hasattr(d, "pack_all") else d.pack(o)
    except (pack.PackError, gbi.GbiError, oot.OotError) as e:
        die(str(e))
    roots = {r.name: r for r in piece.program.roots}
    if root not in roots:
        die(f"{name} has no root {root} (its roots: {', '.join(roots)})")
    img, seg = piece.image, piece.seg
    segs = {seg: img}
    # A face's textures through the segments its lists set them by (8 eyes, 9 mouths): the first of each
    for s, rname in ((8, "EYES"), (9, "MOUTHS")):
        if rname in roots:
            segs[s] = img[roots[rname].offset:]
    draw = tuple(s for s in range(16) if s not in segs and s in set(piece.draw) | {0xC, 0xD})
    env = tuple(oot_number(v, "--env") for v in args.env.split(",")) if args.env else OOT_RENDER_ENV.get(name)
    pic = render.Picture(size=args.size or 512)
    skel = args.skel or (root if roots[root].kind.startswith("skeleton") else None)
    drawn = []
    try:
        if skel:
            if not roots.get(skel) or not roots[skel].kind.startswith("skeleton"):
                die(f"--skel {skel}: not a skeleton root of {name}")
            limbs, flex = render.read_skeleton(img, seg, roots[skel].offset)
            on = oot_limb(args.on, len(limbs)) if args.on else None
            mats, flexes = render.pose_matrices(limbs, oot_pose(args.pose, len(limbs)))
            flex_mats = [m for _, m in flexes]
            for i, (_joint, _c, _s, dl) in enumerate(limbs):
                if i == on and root != skel:
                    dl = (seg << 24) | roots[root].offset
                if dl:
                    n = render.add_list(pic, segs, draw, dl, mats[i], flex_mats, env)
                    drawn.append(f"limb {i} ({OOT_PLAYER_LIMBS[i] if len(limbs) == 21 else i}) {n}")
        else:
            n = render.add_list(pic, segs, draw, (seg << 24) | roots[root].offset, render.identity(), [], env)
            drawn.append(f"{root} {n}")
        image = pic.draw(yaw=args.yaw or 0, pitch=args.pitch if args.pitch is not None else 10)
    except (gbi.GbiError, ValueError) as e:
        die(f"{name} {root}: {e}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(render.png(image))
    print(f"{name} {root}" + (f" on limb {args.on} of {skel}" if args.on else "") +
          f": {len(pic.tris)} triangles drawn (" + ", ".join(drawn) + f"), written to {out}. Never commit it.")


def oot_command(args):
    """kit.py oot WHAT ...: Ocarina of Time, read from the user's own ROM (names, counts, offsets and hashes)"""
    o = oot_reader(args)
    {"scene": oot_scene, "room": oot_room, "object": oot_object, "collision": oot_collision, "skel": oot_skel,
     "dl": oot_dl, "piece": oot_piece, "render": oot_render}[args.what](o, args)
