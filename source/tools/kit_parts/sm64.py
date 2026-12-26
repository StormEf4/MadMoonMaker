"""
Super Mario 64, read from the user's own ROM: kit.py sm64 geo, dl, anims and sounds (the readers'
tools/romio/sm64.py). Names, counts, offsets and hashes only, printed: never a position, an angle, a colour or a byte.

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""

SM64_WHAT = ("geo", "dl", "anims", "sounds", "render")
SM64_NOTE = ("Names, counts, offsets and hashes only, from your Super Mario 64 ROM: never copy them into the repo but "
             "as a description's numbers")


def sm64_reader(args):
    """The user's SM64 ROM, read (--rom, else MOD_SM64_ROM, else one in rom/)"""
    from romio import rom as romio_rom, sm64  # noqa: E402

    path = romio_rom.rom_path("sm64", args.rom)
    if path is None or not path.is_file():
        die("no Super Mario 64 ROM: give --rom PATH or set MOD_SM64_ROM")
    try:
        return sm64.Sm64(path)
    except (romio_rom.RomError, sm64.Sm64Error) as e:
        die(str(e))


def sm64_cases(texts):
    """--case FUNCTION=N or FUNCTION:PARAM=N: a switch's case"""
    out = {}
    for t in texts or ():
        key, _, n = t.partition("=")
        name, _, param = key.partition(":")
        if not n:
            die(f"--case {t!r}: FUNCTION=N (geo_switch_mario_hand=1) or FUNCTION:PARAM=N")
        out[(name, oot_number(param, "--case")) if param else name] = oot_number(n, "--case")
    return out


def sm64_segment_line(sm, seg, kind, start, end):
    from romio.rom import sha1  # noqa: E402

    data = sm.segment(kind, start, end)
    return (f"segment 0x{seg:02X}: {kind} at ROM 0x{start:X}-0x{end:X} (0x{end - start:X} bytes"
            + (f", 0x{len(data):X} decompressed" if kind == "mio0" else "") + f"), sha1 {sha1(data)}")


def sm64_walk_line(w):
    from romio import gbi  # noqa: E402

    s = gbi.summary(w)
    return (f"{s['commands']} commands, {s['calls']} calls, {s['triangles']} triangles, {s['vertices']} distinct "
            f"vertices ({s['vtx_loads']} loads), {s['textures']} textures, {s['lights']} lights loaded, "
            f"{s['materials']} materials (lights, combiner, texture), {s['combiners']} combiners, {s['lit_tris']} "
            f"triangles lit, {s['unlit_by_light']} drawn lit before any light was loaded, {s['sites']} pointer words")


def sm64_geo(sm, args):
    from romio import gbi, sm64  # noqa: E402

    model = oot_number(args.args[0], "model") if args.args else None
    try:
        sc = sm.scripts()
        load = sm.model(model)
        segs = sm.model_segments(model)
    except sm64.Sm64Error as e:
        die(str(e))
    print(f"{sm.rom.identity['name']}: the level scripts from the entry at 0x{sm.t['entry'][0]:X}: {sc.steps} "
          f"commands walked, {len(sc.loads)} distinct segment loads, {len(sc.models)} models"
          + (f", {sc.unreadable} paths into a segment they hadn't loaded" if sc.unreadable else "") + f". {SM64_NOTE}")
    print(f"  model {load.model}: {load.kind} at 0x{load.address:08X}")
    for seg, (kind, a, b) in segs.items():
        print("    " + sm64_segment_line(sm, seg, kind, a, b))
    try:
        geo = sm.geo(model)
    except sm64.Sm64Error as e:
        die(str(e))
    print("  its geo layout: " + ", ".join(f"{k} {v}" for k, v in sorted(geo.counts.items())))
    for f, n in sorted(geo.functions.items()):
        known = sm64.GEO_FUNCTIONS.get(f)
        print(f"    0x{f:08X} x{n}: " + (f"{known[0]} ({known[1]}" + (f": {', '.join(known[2])}" if known[2] else "")
                                         + ")" if known else "a function the reader doesn't know"))
    ranges = [(n.extra["min"], n.extra["max"]) for n in geo.nodes() if n.name == "RENDER_RANGE"]
    if ranges:
        print("    render ranges: " + ", ".join(f"{a}..{b}" for a, b in ranges))
    try:
        body, w, per_part, spans = sm.body(model, lod=args.lod, cases=sm64_cases(args.case), wings=args.wings)
    except (sm64.Sm64Error, gbi.GbiError) as e:
        die(str(e))
    print(f"  its body ({args.lod}{', with the wings' if args.wings else ''}): {len(body.parts)} animated parts, "
          f"{len(body.lists)} lists, drawn in the game's order with one state: " + sm64_walk_line(w))
    for c in body.choices:
        known = sm64.FUNCTION_NAMES.get(c.function)
        case = known[2][c.case] if known and c.case < len(known[2]) else f"case {c.case}"
        where = "" if c.part is None else f" on part {c.part}"
        print(f"    {c.function} (param {c.param}){where}: {case}, of {c.cases}")
    for p in body.parts:
        lists = [u for u in body.lists if u.part == p.index]
        parent = "-" if p.parent is None else p.parent
        asm = [str(a[1]) for a in body.asms if a[0] == p.index] + [f"holds ({h[1]})" for h in body.held
                                                                   if h[0] == p.index]
        print(f"    part {p.index:2}: parent {parent}, layer {p.layer}, {per_part[p.index]} triangles; lists " +
              (", ".join(f"0x{u.address:08X}" + (f" (via {'/'.join(u.via)})" if u.via else "") +
                         (f" layer {u.layer}" if u.layer != p.layer else "") for u in lists) or "none") +
              (f"; {', '.join(asm)}" if asm else ""))


def sm64_dl(sm, args):
    from romio import gbi, sm64  # noqa: E402

    if not args.args:
        die("kit.py sm64 dl ADDRESS... (0x040119A0: in the model's segments, run one after another with one state)")
    try:
        segs = sm.segments(oot_number(args.model, "--model") if args.model else None)
    except sm64.Sm64Error as e:
        die(str(e))
    w = gbi.Fast3D(segs, strict=False, geometry=sm64.INIT_GEOMETRY, numlights=sm64.INIT_LIGHTS)
    print(f"{len(args.args)} lists in segments " + ", ".join(f"0x{s:02X}" for s in segs) + f". {SM64_NOTE}")
    for a in args.args:
        addr = oot_number(a, "address")
        start = len(w.tris)
        try:
            w.run(addr)
        except gbi.GbiError as e:
            die(f"0x{addr:08X}: {e}")
        print(f"  0x{addr:08X}: {len(w.tris) - start} triangles")
    print("  together: " + sm64_walk_line(w))
    if w.unknown_refs:
        print("  pointers into segments the model's load hasn't set: " +
              ", ".join(f"0x{k:X} {v}" for k, v in sorted(w.unknown_refs.items())))


def sm64_anims(sm, args):
    from collections import Counter  # noqa: E402

    from romio import sm64  # noqa: E402

    try:
        t = sm.anims()
        picked = [oot_number(a, "animation") for a in args.args] or list(range(len(t)))
        anims = [t.anim(i) for i in picked if 0 <= i < len(t)]
    except sm64.Sm64Error as e:
        die(str(e))
    if len(anims) != len(picked):
        die(f"the table has {len(t)} animations")
    every = t.all()
    flags = Counter(", ".join(sm64.flag_names(a.flags)) or "loops" for a in every)
    print(f"Mario's animation table at ROM 0x{t.at:X}: {len(t)} animations, to 0x{t.end:X} "
          f"(0x{t.end - t.at:X} bytes); {sum(a.frames for a in every)} frames at 30 a second, parts "
          f"{sorted({a.bones for a in every})}; " + ", ".join(f"{k} {v}" for k, v in sorted(flags.items())) +
          f". {SM64_NOTE}")
    for a in anims:
        name = f" {a.name}" if a.name else ""
        print(f"  {a.index:3}{name}: at 0x{a.at:X}, 0x{a.size:X} bytes, sha1 {a.sha1[:12]}; frames {a.start}.."
              f"{a.loop_end} (loop from {a.loop_start}), {', '.join(sm64.flag_names(a.flags)) or 'loops'}; "
              f"{a.bones} parts, {a.moving} of {len(a.channels)} channels moving, {a.n_values} values")


def sm64_sounds(sm, args):
    from romio import sm64  # noqa: E402

    try:
        snd = sm.sound()
        banks = [oot_number(a, "bank") for a in args.args]
        for b in banks:
            if not 0 <= b < len(snd):
                die(f"there are {len(snd)} banks")
        print(f"The sound banks (.ctl, revision {snd.ctl_revision}) at ROM 0x{snd.ctl:X}: {len(snd)}; their sample "
              f"files (.tbl, revision {snd.tbl_revision}) at 0x{snd.tbl:X}: {len(snd.tbl_rows)}. {SM64_NOTE}")
        if not banks:
            for i in range(len(snd)):
                bk = snd.bank(i)
                empty = sum(1 for x in bk["instruments"] if x is None)
                looped = sum(1 for s in bk["samples"] if s.loop_count)
                print(f"  bank {i:2}: {bk['n_instruments']} instruments ({empty} empty), {bk['n_drums']} drums, "
                      f"{len(bk['samples'])} samples ({looped} looped), {sum(s.size for s in bk['samples'])} bytes of "
                      f"frames; its sample file at ROM 0x{bk['tbl'][0]:X}, 0x{bk['tbl'][1]:X} bytes")
            print("  (kit.py sm64 sounds BANK: each instrument's sample, with where its frames, book and loop are)")
            return
        for i in banks:
            bk = snd.bank(i)
            print(f"  bank {i}: {bk['n_instruments']} instruments, {bk['n_drums']} drums, {len(bk['samples'])} "
                  f"samples; its sample file at ROM 0x{bk['tbl'][0]:X}, 0x{bk['tbl'][1]:X} bytes")
            for k, inst in enumerate(bk["instruments"]):
                if inst is None:
                    print(f"    instrument {k}: empty")
                    continue
                print(f"    instrument {k}: " + "; ".join(f"{s.which} sample {s.sample.number} at "
                                                         f"{sm64.rate(s.tuning)} Hz" for s in inst if s))
            for k, d in enumerate(bk["drums"]):
                if d:
                    print(f"    drum {k}: sample {d.sample.number} at {sm64.rate(d.tuning)} Hz")
            rates = {}
            for inst in bk["instruments"] + [[d] for d in bk["drums"]]:
                for s in inst or ():
                    if s:
                        rates.setdefault(s.sample.number, sm64.rate(s.tuning))
            for s in bk["samples"]:
                name = sm64.sample_name(i, s.number)
                hz = rates.get(s.number)
                length = f", {s.size // sm64.FRAME_BYTES * sm64.FRAME_SAMPLES * 1000 // hz} ms" if hz else ""
                state = f", its state at 0x{s.state_at:X}" if s.state_at else ""
                print(f"    sample {s.number}{' ' + name if name else ''}: frames at ROM 0x{s.frames_at:X}, "
                      f"0x{s.size:X} bytes{length}; book at 0x{s.book_at:X} (0x{s.book_size:X} bytes, order {s.order}, "
                      f"{s.predictors} predictors); loop at 0x{s.loop_at:X} (0x{s.loop_size:X} bytes, "
                      + (f"{'forever' if s.loop_count == -1 else f'{s.loop_count} times'}{state})"
                         if s.loop_count else "not looped)"))
    except sm64.Sm64Error as e:
        die(str(e))



SM64_BODY_PIECE, SM64_ANIMS_PIECE = "sm64_mario", "sm64_mario_anims"
SM64_FAR_PIECE = "sm64_mario_far"  # His far body (--lod medium): SM64's medium model, its head the near piece's
SM64_ANIMS_DEF = "src/mod_mario_anims.def"


def sm64_filled(sm, name):
    """A piece's bytes as the patcher fills them: its committed program (tools/fills/NAME.fill) applied to the user's
    ROM, and its roots {name: (offset, kind, size)}"""
    import fillkit  # noqa: E402

    path = MOD / "tools" / "fills" / f"{name}.fill"
    if not path.exists():
        die(f"{name} has no program ({path.relative_to(MOD)}): tools/foreign.py write {name} first")
    try:
        piece, sources = fillkit.parse_program(path.read_text(), str(path.relative_to(MOD)))
        rom = fillkit.to_z64(sm.data)
        cache = {}
        files = {s.name: fillkit.find_source(s, rom, "Super Mario 64 ROM", cache)[0] for s in sources}
        image = fillkit.build_piece(piece, {s.name: s for s in sources}, files)
    except fillkit.FillError as e:
        die(f"{name}: {e}")
    return image, {r[0]: (r[1], r[2], r[3] if len(r) > 3 else None) for r in piece.roots}


def sm64_render_anim(sm, text):
    """--anim: an SM64 animation id, or a line of the anims def by name: (id, the line's name or None, its hands)"""
    from romio import sm64  # noqa: E402

    lines = sm64.anim_lines(MOD / SM64_ANIMS_DEF)
    for name, index, hands in lines:
        if text.upper() in (name, "MOD_MARIO_ANIM_" + name):
            return index, name, hands
    n = oot_number(text, "--anim")
    if not 0 <= n < len(sm.anims()):
        die(f"--anim {text}: an animation of the table (0 to {len(sm.anims()) - 1}) or a line of {SM64_ANIMS_DEF}")
    for name, index, hands in lines:
        if index == n:
            return n, name, hands
    return n, None, "FIST"


def sm64_render_body(sm, size, cases, anim, frame, swell, piece_parts=None, lod="high"):
    """One frame of Mario drawn into a picture: from the reader (Fast3D, his geo's parts at the level of detail `lod`,
    the animation table), or with piece_parts from the filled pieces (F3DEX2 lists, the joints, parents and rows the
    program made; a list's part drawn from the far piece's image, the far draw's segment 0x0E swapped, where
    piece_parts names it)"""
    from romio import gbi, render, sm64  # noqa: E402

    pic = render.Picture(size=size)
    if piece_parts is None:
        choose = dict(sm64.LODS[lod][0])
        choose.update(cases)
        b = sm64.Body(sm.geo(), choose, sm64.LODS[lod][1])
        sm64.check_at_rest(b, "the body")
        parents = [p.parent for p in b.parts]
        joints = [p.joint for p in b.parts]
        if anim is None:
            translation, rotations = (0, 0, 0), [(0, 0, 0)] * len(parents)
        else:
            translation, rotations = sm.anims().anim(anim).pose(frame)
        mats = render.sm64_pose(parents, joints, translation, rotations)
        w = render.Fast3DLook(sm.segments(), strict=True, geometry=sm64.INIT_GEOMETRY, numlights=sm64.INIT_LIGHTS)
        cache = {}
        for use in b.draw_order():
            start = len(w.tris)
            w.run(use.address)
            m = mats[use.part]
            render.add_looks(pic, w, start, len(w.tris), render.scaled(m, swell.get(use.part, 1.0)), cache)
        return pic
    image, roots, lists, anims, anim_roots = piece_parts[:5]
    far, far_roots = piece_parts[5] if len(piece_parts) > 5 else (None, {})
    count = roots["PARTS"][0]
    parents = [None] + [roots["PARENT_%d" % i][0] for i in range(1, count)]
    jo = roots["JOINTS"][0]
    joints = [struct.unpack_from(">3h", image, jo + 6 * i) for i in range(count)]
    if anim is None:
        translation, rotations = (0, 0, 0), [(0, 0, 0)] * count
    else:
        at = anim_roots[anim][0]
        rows, _start, _loop, flags, row_size, first = struct.unpack_from(">6H", anims, at)
        row = struct.unpack_from(">%dh" % (3 + 3 * count), anims,
                                 at + 16 + row_size * max(0, min(frame - first, rows - 1)))
        x, y, z = row[:3]
        translation = (0, y, 0) if flags & 0x08 else (x, 0, z) if flags & 0x10 else (0, 0, 0) if flags & 0x40 \
            else (x, y, z)
        rotations = [tuple(row[3 + 3 * i:6 + 3 * i]) for i in range(count)]
    mats = render.sm64_pose(parents, joints, translation, rotations)
    w = render.F3dex2Look({0x0E: image}, strict=True, numlights=1, geometry=gbi.G_LIGHTING)
    cache = {}
    for part, root, is_far in lists:
        start = len(w.tris)
        w.segments[0x0E] = far if is_far else image
        w.run(0x0E000000 | (far_roots if is_far else roots)[root][0])
        render.add_looks(pic, w, start, len(w.tris), render.scaled(mats[part], swell.get(part, 1.0)), cache)
    return pic


def sm64_piece_lists(cases, far=False):
    """The filled pieces' list for each part, in the order drawn, (part, root, from the far piece): each part's own
    case, or the most specific of the description's cases that the asked cases take; with `far`, the far piece's list
    for every part it has one for (the head the near piece's, as the far draw picks them)"""
    import foreign  # noqa: E402

    def best_of(name):
        d = foreign.load_description(name).PIECE

        def takes(case):
            for key, n in d.cases[case].items():
                func = key[0] if isinstance(key, tuple) else key
                if cases.get(key, cases.get(func)) != n:
                    return False
            return True

        best = {}
        for root, part, case in d.lists:
            if takes(case) and (part not in best or len(d.cases[case]) > best[part][1]):
                best[part] = (root, len(d.cases[case]))
        return best

    near = best_of(SM64_BODY_PIECE)
    far_lists = best_of(SM64_FAR_PIECE) if far else {}
    return [(part, far_lists[part][0], True) if part in far_lists else (part, near[part][0], False)
            for part in sorted(set(near) | set(far_lists))]


def sm64_render(sm, args):
    """kit.py sm64 render OUT.png: Mario posed (an animation's frames, else his bind pose) and drawn for the eye check
    outside the repo; --piece from the filled pieces, with the count of pixels that differ from the reader's"""
    from romio import gbi, render, sm64  # noqa: E402

    if len(args.args) != 1:
        die("kit.py sm64 render OUT.png [--anim ID|NAME --frame F[,F...]] [--yaw D] [--pitch D] [--case FUNC=N] "
            "[--swell PART=S] [--piece] [--size N]")
    out = Path(args.args[0]).resolve()
    if out == MOD or MOD in out.parents:
        die(f"{out}: a picture of your ROM's is written outside the repo (a scratch folder), never in it")
    cases = sm64_cases(args.case)
    anim, line, hands = (None, None, "FIST") if args.anim is None else sm64_render_anim(sm, args.anim)
    hand = "geo_switch_mario_hand"
    if hands == "OPEN" and not any((k[0] if isinstance(k, tuple) else k) == hand for k in cases):
        cases[hand] = 1
    frames = [oot_number(f, "--frame") for f in (args.frame or "").split(",") if f] or [None]
    if anim is not None:
        # The frames the game plays: from startFrame (played once), else from the lesser of it and loopStart
        a = sm.anims().anim(anim)
        first = a.start if a.flags & 1 else min(a.start, a.loop_start)
        frames = [first if f is None else f for f in frames]
        bad = [f for f in frames if not first <= f < a.loop_end]
        if bad:
            die(f"--frame {','.join(map(str, bad))}: not a frame animation {args.anim} plays ({first} to "
                f"{a.loop_end - 1})")
    swell = {}
    for s in args.swell or ():
        part, _, k = s.partition("=")
        try:
            swell[oot_number(part, "--swell")] = float(k)
        except ValueError:
            die(f"--swell {s!r}: PART=SCALE (11=1.8: his right fist at 1.8)")
    size = args.size or 384
    piece_parts = None
    if args.piece and args.lod == "low":
        die("--piece --lod low: the mod keeps no low body (the far piece is SM64's medium one: --lod medium)")
    if args.piece:
        image, roots = sm64_filled(sm, SM64_BODY_PIECE)
        anims, anim_roots = (b"", {})
        if anim is not None:
            if line is None:
                die(f"--piece --anim {args.anim}: not a line of {SM64_ANIMS_DEF} (the anims piece holds only those)")
            anims, anim_roots = sm64_filled(sm, SM64_ANIMS_PIECE)
        piece_parts = (image, roots, sm64_piece_lists(cases, far=args.lod != "high"), anims, anim_roots)
        if args.lod == "medium":
            piece_parts += (sm64_filled(sm, SM64_FAR_PIECE),)
    yaw, pitch = args.yaw or 0, args.pitch if args.pitch is not None else 10
    pictures, differ = [], []
    try:
        for f in frames:
            pic = sm64_render_body(sm, size, cases, line if args.piece else anim, f, swell, piece_parts, lod=args.lod)
            img = pic.draw(yaw=yaw, pitch=pitch)
            if args.piece:
                ref = sm64_render_body(sm, size, cases, anim, f, swell, lod=args.lod).draw(yaw=yaw, pitch=pitch)
                differ.append(sum(1 for ra, rb in zip(img, ref) for a, b in zip(ra, rb) if a != b))
            pictures.append((img, len(pic.tris)))
    except (gbi.GbiError, sm64.Sm64Error, ValueError) as e:
        die(str(e))
    # Frames side by side: a move's sheet
    sheet = [[px for img, _n in pictures for px in img[y]] for y in range(size)]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(render.png(sheet))
    what = ("bind pose" if anim is None else
            f"animation {args.anim} frame{'s' if len(frames) > 1 else ''} {','.join(map(str, frames))}")
    print(f"Mario ({'the filled pieces' if args.piece else 'the reader'}), {what}: "
          + ", ".join(str(n) for _img, n in pictures) + f" triangles drawn, written to {out}. Never commit it.")
    if args.piece:
        print("  pixels that differ from the reader's: " + ", ".join(str(d) for d in differ))
        if any(differ):
            raise SystemExit(1)


def sm64_command(args):
    """kit.py sm64 WHAT ...: Super Mario 64, read from the user's own ROM (names, counts, offsets and hashes)"""
    sm = sm64_reader(args)
    {"geo": sm64_geo, "dl": sm64_dl, "anims": sm64_anims, "sounds": sm64_sounds,
     "render": sm64_render}[args.what](sm, args)
