"""
Imported models and objects of the mod's own (new-model, rigs and skeletons, list objects, list skeletons).

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# Imported models and objects of the mod's own: new-model, list objects (tools/models/, tools/import_model.py,
# src/mod_objects.def)


MODELS = MOD / "tools/models"
MODEL_FILES = MOD / "assets/models"
IMPORTER = MOD / "tools/import_model.py"
OBJECT_DEFS = MOD / "src/mod_objects.def"
OBJECT_SPEC = MOD / "spec/mod_objects.inc"


def model_tools():
    """tools/modelkit.py (descriptions, the import), tools/modelio.py (the readers) and tools/import_model.py (for its
    names and its reading of src/mod_objects.def: tools/kit.py isn't a generator, it only reads them)"""
    sys.path.insert(0, str(MOD / "tools"))
    import import_model  # noqa: E402
    import modelio  # noqa: E402
    import modelkit  # noqa: E402

    return modelkit, modelio, import_model


def model_contents(asset, modelio):
    """What a model's file has, as its description's docstring lists it"""
    return "\n".join("- " + line.strip() for line in modelio.describe(asset)[1:])


def skeleton_lines(animations):
    """A skinned file's description's skeleton= lines (6.7): its animations by their names, each looping"""
    lines = ["        # Its skeleton (tools/animkit.py): the file's armature, as the game's own skeleton and animations. Its",
             "        # animations by their names in the file, each looping (Anim(loop=True): its last moment is its first",
             "        # again) or played once (loop=False), the first the actor's own at the start; head= names the bone",
             "        # that turns toward Link (one called head otherwise)",
             "        skeleton=Skin(animations={"]
    lines += [f'            "{a}": Anim(loop=True),' for a in animations]
    lines += ["        }),"]
    return "\n".join(lines) + "\n"


def model_description(name, about, source, output, actor, materials, collision, contents, scale=10, animations=None):
    """tools/models/<name>.py from tools/templates/model.py.in (`animations`: a skinned file's, for its skeleton)"""
    reader = {"overlay": f"tools/import_model.py (an actor's .inc.c: {actor}'s)" if actor else
              "tools/import_model.py once an actor draws it (tools/kit.py new-actor ... --model " + name + ")",
              "object": f"tools/import_model.py (the object OBJECT_MOD_{name.upper()}'s file and header)",
              "solid": f"tools/gen_solid_pieces.py (the shape {pascal(name)}: modelkit.imported_shape)",
              "room": "a scene's description (modelkit.imported_room), then tools/gen_scenes.py"}[output]
    def quoted(text):
        # Inside its quotes, or the docstring: a name from the file may have a quote or a backslash
        return text.replace("\\", "\\\\").replace('"', '\\"')

    def comment(text):
        return " ".join(text.split())

    lines = "".join(f'            {json.dumps(m, ensure_ascii=False)}: ModelMaterial(),  # {comment(what)}\n'
                    for m, what in materials)
    intro = textwrap.fill(f"The model {name}: {about}. Its description (tools/kit.py new-model started it from "
                          f"tools/templates/model.py.in), read by {reader}. Its file is the user's own, {source}, made "
                          "in Blender or anything that writes OBJ or glTF 2.0 (never anything of the ROM's).", 116)
    skin = animations is not None
    return render("model.py.in", {"INTRO": quoted(intro), "SOURCE": quoted(source), "CONTENTS": quoted(contents),
                                  "SCALE": f"{scale:g}", "OUTPUT": output, "UPPER": name.upper(),
                                  "ACTOR": f'"{actor}"' if actor else "None", "MATERIALS": lines,
                                  "COLLISION": f'"{collision}"' if collision else "None", "ABOUT": quoted(about),
                                  "SKELETON": skeleton_lines(animations) if skin else "",
                                  "SKELETON_IMPORT": "from animkit import Anim, Skin  # noqa: F401\n" if skin else ""})


def rig_description(name, about, output, actor, scale=1):
    """tools/models/<name>.py from tools/templates/rig.py.in: a stand-in rig built in Python (a wooden puppet)"""
    intro = textwrap.fill(f"The skeleton {name}: {about}. A rig built in Python (tools/kit.py new-model --rig started "
                          "it from tools/templates/rig.py.in), read by tools/import_model.py into "
                          + (f"OBJECT_MOD_{name.upper()}'s file and header." if output == "object" else
                             f"{actor}'s overlay ({name}_model.inc.c and {name}_model.h)." if actor else
                             "an actor's overlay once one animates it (tools/kit.py new-actor ... --skeleton " + name
                             + ")."), 116)
    return render("rig.py.in", {"INTRO": intro, "OUTPUT": output, "UPPER": name.upper(), "SCALE": f"{scale:g}",
                                "ACTOR": f'"{actor}"' if actor else "None",
                                "ABOUT": about.replace("\\", "\\\\").replace('"', '\\"')})


def model_object_line(name, drawn=False):
    """OBJECT_MOD_<NAME>, which a line of src/mod_objects.def has, or die; with `drawn` (new-actor --object: the actor
    draws its display lists), die too when its model has a skeleton (its object has none: --skeleton animates it)"""
    modelkit, _, import_model = model_tools()
    segment, oid, _ = import_model.object_name(name)
    if oid not in [line[1] for line in import_model.object_lines(MOD)]:
        die(f"{oid} isn't a line of src/mod_objects.def: tools/kit.py new-model {name} --from ... --object makes it")
    if drawn and (MODELS / f"{name}.py").exists():
        try:
            model = modelkit.load_model(name)
        except ValueError as e:
            die(str(e))
        if model.skeleton is not None:
            die(f"tools/models/{name}.py has a skeleton: an actor animates it with --skeleton {name} (its object has "
                "a skeleton and animations, no display lists to draw)")
    return oid


def model_actor(changes, name, actor, skeleton=False):
    """An overlay's model (tools/models/<name>.py) given to the actor `actor` to draw: its description's actor set if
    it has none, and its file's check line (a skeleton's two: its data and its header; new-actor runs the importer
    once the actor's folder is there)"""
    modelkit, _, _ = model_tools()
    try:
        model = modelkit.load_model(name)
    except ValueError as e:
        die(str(e))
    if model.output != "overlay":
        die(f"tools/models/{name}.py's output is {model.output!r}: an actor's own model is \"overlay\" (an object of "
            f"the mod's own is drawn with --object {name})")
    if (model.skeleton is not None) != skeleton:
        die(f"tools/models/{name}.py " + ("has a skeleton: an actor animates it with --skeleton" if model.skeleton is not
                                          None else "has no skeleton: an actor draws it with --model"))
    if model.actor not in (None, actor):
        die(f"tools/models/{name}.py is {model.actor}'s model already")
    # What the importer will write, made now: a refusal (past an actor's 64 polygons) stops here, with nothing written
    _, _, import_model = model_tools()
    try:
        import_model.overlay_c(model)
    except ValueError as e:
        die(str(e))
    path = MODELS / f"{name}.py"
    text = changes.read(path)
    if model.actor is None:
        if not re.search(r"^        actor=None,$", text, re.M):
            die(f"can't find its actor=None in tools/models/{name}.py: set it to \"{actor}\" by hand")
        changes.write(path, re.sub(r"^        actor=None,$", f'        actor="{actor}",', text, count=1, flags=re.M))
    check_line(changes, f"import_model.py {name}",
               MOD / "src/overlays/actors" / f"ovl_{actor}" / f"{name}_model.inc.c")
    if skeleton:
        check_line(changes, f"import_model.py --header {name}",
                   MOD / "src/overlays/actors" / f"ovl_{actor}" / f"{name}_model.h")


def skeleton_values(name, mod=None):
    """(the Model, the template's values for an actor animating its skeleton) of tools/models/<name>.py, whose
    skeleton is built (tools/animkit.py) for its names: its C prefix, its animations, its numbers' prefix"""
    modelkit, _, import_model = model_tools()
    try:
        model = modelkit.load_model(name, mod)
    except ValueError as e:
        die(str(e))
    if model.skeleton is None:
        die(f"tools/models/{name}.py has no skeleton (an imported model is drawn with --model or --object)")
    if model.output not in ("overlay", "object"):
        die(f"tools/models/{name}.py's output is {model.output!r}: a skeleton is an actor's or an object's")
    try:
        skel, prefix, pfx = import_model.skeleton(model)
    except ValueError as e:
        die(str(e))
    anims = [f"{prefix}{a.name}Anim" for a in skel.animations]
    if model.output == "object":
        segment = import_model.object_name(name)[0]
        header, data = f"objects/{segment}/{segment}.h", ""
    else:
        header, data = f"{name}_model.h", f'#include "{name}_model.inc.c"\n'
    return model, {"SKEL_MODEL": name, "SKEL_OUTPUT": model.output, "SKEL": f"{prefix}Skel", "SKEL_ANIM": anims[0],
                   "SKEL_ANIM2": anims[1] if len(anims) > 1 else anims[0], "SKEL_ANIMS": ", ".join(anims),
                   "SKPFX": pfx, "SKEL_HEADER": header, "SKEL_DATA": data}


BODY_SETUP = re.compile(r"\bGfx_SetupDL(\d+)_Opa\s*\(")


def body_setup(decomp, scenekit, users):
    """(Gfx_SetupDLnn_Opa, where it was read) of the first of `users` (the actors whose profile names a body's object)
    whose Draw calls one, read from the decomp's source; Gfx_SetupDL25_Opa when none does"""
    for actor in users:
        entry = scenekit.actors(decomp).get(actor)
        if entry is None or not entry[2]:
            continue
        for f in sorted((Path(decomp) / "src/overlays/actors" / f"ovl_{entry[1]}").glob("*.c")):
            text = f.read_text(errors="replace")
            for m in re.finditer(r"\nvoid (\w+_Draw)\(Actor\* thisx, PlayState\* play\) \{(.*?)\n\}", text, re.S):
                setup = BODY_SETUP.search(m.group(2))
                if setup:
                    return f"Gfx_SetupDL{setup.group(1)}_Opa", f"{m.group(1)} in ovl_{entry[1]}"
    return "Gfx_SetupDL25_Opa", "no vanilla actor's Draw (none of its object's draws one): the kit's own"


def body_values(name, spec, scale, decomp, say=print):
    """The template's values for an actor animating a body of the game's own (new-actor --body
    OBJECT_X:gXSkel:gXAnim[:gXAnim2]): the same names skeleton_values gives, its numbers its header's (<UPPER>_BODY_...).
    Refused unless the skeleton is a Flex one of Standard limbs with a LimbMax in its object's XML and, with the ROM,
    self-contained (its lists read no segment its vanilla actor sets: tools/objkit.py)"""
    _, scenekit = place_tools()
    import objkit  # noqa: E402

    parts = spec.split(":")
    if len(parts) not in (3, 4):
        die(f"--body {spec}: OBJECT_X:gXSkel:gXAnim, or OBJECT_X:gXSkel:gXAnim:gXAnim2 (tools/kit.py object OBJECT_X "
            "names them)")
    obj, skel_name, anims = parts[0], parts[1], parts[2:]
    files = scenekit.object_files(decomp)
    if obj not in files or obj.startswith("OBJECT_MOD_"):
        die(f"--body {obj}: not an object of the game's with a file (OBJECT_*, object_table.h); the mod's own skeletons "
            "are --skeleton's")
    file = files[obj]
    xml = objkit.xml_files(decomp).get(file)
    if xml is None:
        die(f"--body {obj}: {file} has no asset XML ({objkit.XML_DIR})")
    skels = {s["name"]: s for s in objkit.skeletons(xml)}
    if skel_name not in skels:
        die(f"--body {skel_name} isn't a skeleton of {obj} ({xml.xml} has {', '.join(sorted(skels)) or 'none'})")
    s = skels[skel_name]
    if (s["type"], s["limb_type"]) != ("Flex", "Standard") or not s["limb_max"]:
        die(f"--body {skel_name} is a {s['type']} skeleton of {s['limb_type']} limbs"
            + ("" if s["limb_max"] else " with no LimbMax") + ": the skeleton kit draws a Flex one of Standard limbs "
            "whose XML names its LimbMax (SkelAnime_InitFlex, SkelAnime_DrawFlexOpa); draw another by hand, as the "
            "disguise does")
    have = {a["name"]: a for a in objkit.animations(xml)}
    for a in anims:
        if a not in have or have[a]["tag"] != "Animation":
            die(f"--body {a} isn't an animation of {obj} ({', '.join(sorted(have)) or 'it has none'})")
    names = scenekit.actor_names(decomp)
    users = [n for n in names if not n.startswith("0x") and scenekit.profile_object(decomp, n) == obj]
    d = objkit.data(decomp, file)
    if d is None:
        say(f"new-actor --body: no extracted ROM ({scenekit.BASEROM}): {skel_name}'s limbs and the segments its "
              "lists read aren't checked (build the decomp once with your ROM, then tools/kit.py object "
              f"{obj} {skel_name})")
    else:
        try:
            segs = objkit.skeleton_segments(d, xml.segment, s["offset"])
            box, _, limbs = objkit.pose(d, xml.segment, s["offset"], have[anims[0]]["offset"])
        except (ValueError, IndexError, struct.error) as e:
            die(f"--body {skel_name}: not read from your ROM ({e})")
        if segs:
            die(f"--body {skel_name}: its lists read segments {', '.join(f'0x{x:X}' for x in sorted(segs))}, which its "
                f"vanilla actor sets before drawing it ({', '.join(users) or 'none names its object'}: eyes, mouths, "
                "render modes): a body that isn't self-contained is drawn by hand, its Draw setting them as the "
                "vanilla one does (docs/how-it-works.md, \"Adding or changing a transformation\")")
        tall = (box[1][1] - box[0][1]) * scale if box else 0.0
        frames = {a["name"]: a["frames"] for a in objkit.animations(xml, d)}
        say(f"new-actor --body: {skel_name} of {obj}, {limbs} limbs, {len(d)} bytes of object, stands {tall:.1f} "
            f"world units at --scale {scale} in {anims[0]}'s first frame; "
            + ", ".join(f"{a} {frames[a]} frames" for a in anims) + " (from your ROM: never copied into the repo)")
    setup, where = body_setup(decomp, scenekit, users)
    return {"SKEL_MODEL": "", "SKEL_OUTPUT": "body", "SKEL": skel_name, "SKEL_ANIM": anims[0],
            "SKEL_ANIM2": anims[-1], "SKEL_ANIMS": ", ".join(anims), "SKPFX": f"{name.upper()}_BODY",
            "SKEL_HEADER": f"assets/objects/{file}/{file}.h", "SKEL_DATA": "", "BODY_OBJECT": obj,
            "BODY_LIMB_MAX": s["limb_max"], "BODY_SCALE": f"{scale:g}" + ("" if "." in f"{scale:g}" else ".0"),
            "BODY_SETUP": setup, "BODY_SETUP_FROM": where}


def new_model(args):
    modelkit, modelio, import_model = model_tools()
    require_saved(args.decomp)
    name = args.name.lower()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
        die(f"{args.name}: a model's name is lower case (crate: tools/models/crate.py)")
    if name.startswith("object_") or name.startswith("mod_"):
        die(f"{name}: leave out the prefix (its object is object_mod_<name>, OBJECT_MOD_<NAME>)")
    if (MODELS / f"{name}.py").exists():
        die(f"tools/models/{name}.py already exists")
    if args.modelkit:
        return new_modelkit(args, name)
    if args.rig:
        return new_rig(args, name)
    if not args.source:
        die("which file? --from assets/models/<name>/<file> (or --rig, a skeleton built in Python; or --object "
            "--modelkit, an object built in Python)")
    source = (MOD / args.source).resolve() if not Path(args.source).is_absolute() else Path(args.source).resolve()
    try:
        source_rel = source.relative_to(MODEL_FILES.resolve())
    except ValueError:
        die(f"{args.source}: a model's files are the user's own, in assets/models/<name>/ (never anything of the ROM's): "
            "put them there first")
    if not source.exists():
        die(f"{args.source} isn't there")
    source_name = f"assets/models/{source_rel.as_posix()}"
    output = "object" if args.object else "solid" if args.solid else "room" if args.room else "overlay"
    if args.actor and output != "overlay":
        die("--actor is for an actor's own model (no --object, --solid or --room)")
    about = args.about or name_words(name).capitalize()
    try:
        asset = modelio.load(source)
    except (OSError, ValueError) as e:
        die(str(e))
    # A file with an armature (its mesh bound to it, or parts parented to its bones): a skeleton and its animations
    # (6.7); animations with no armature refused rather than left out
    import animkit  # noqa: E402

    try:
        skinned = animkit.is_skeleton(asset, source_name)
    except ValueError as e:
        die(str(e))
    if args.actor and not (MOD / "src/overlays/actors" / f"ovl_{args.actor}").is_dir():
        die(f"no actor {args.actor} (src/overlays/actors/ovl_{args.actor}/): make it with tools/kit.py new-actor "
            f"{args.actor} --kind prop --{'skeleton' if skinned else 'model'} {name} after this, without --actor")
    tris = asset.triangles()
    has_collision = any(t.object.lower().startswith("collision") for t in tris)
    collision = "collision" if has_collision else ("model" if output in ("solid", "room") else None)
    animations = [a.name for a in asset.animations] if skinned else None
    if skinned and output not in ("overlay", "object"):
        die(f"{source_name} has an armature: a skeleton is an actor's or an object's (no --solid or --room)")
    if skinned:
        collision = None
    materials = []
    for i, m in enumerate(asset.materials):
        used = sum(1 for t in tris if t.material == i)
        what = (f"its texture {m.texture.name} {m.texture.width}x{m.texture.height}, " if m.texture else "") + \
            f"{m.alpha_mode.lower()}, {used} triangles"
        materials.append((m.name, what))
    if skinned:
        # A skeleton: tried first as animkit builds it (its refusals stop here, with nothing written)
        model = modelkit.Model(source_name, 10, output, args.actor, materials={}, collision=None, about=about)
        model.name, model.root = name, MOD
        model.skeleton = animkit.Skin()
        try:
            skel = animkit.build(model)
        except ValueError as e:
            die(str(e))
        return new_skeleton(args, name, model, skel, model_description(
            name, about, source_name, output, args.actor, materials, None, model_contents(asset, modelio),
            animations=animations))
    # The import tried first, as the description has it (the description itself loaded, and what the importer will
    # write made in full: its limits are refused there, past a piece's 64 polygons): a refusal stops here, with
    # nothing written
    description = model_description(name, about, source_name, output, args.actor, materials, collision,
                                    model_contents(asset, modelio))
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "tools/models").mkdir(parents=True)
        (Path(tmp) / "tools/models" / f"{name}.py").write_text(description)
        try:
            model = modelkit.load_model(name, tmp)
        except Exception as e:  # noqa: BLE001 - its own description, which should always load
            die(f"tools/models/{name}.py, as new-model would write it, doesn't load ({e}): please report it")
    model.root = MOD
    try:
        imp = modelkit.imported(model)
        if output == "overlay":
            import_model.overlay_c(model)
        elif output == "object":
            import_model.object_c(model)
            import_model.object_h(model)
        if output == "solid":
            # What the solid pieces' generator will refuse, refused now: no collision, see-through faces, too many
            # polygons for a piece
            if not imp.collision:
                raise ValueError(f"{source_name}: a solid piece needs collision (an object named collision)")
            if any(sec.alpha == "BLEND" for sec in imp.sections):
                raise ValueError(f"{source_name}: a solid piece is drawn with the solid faces: make its see-through "
                                 "materials opaque or cut-out")
            modelkit.collision(f"sSolid{pascal(name)}Col", imp.collision, "NULL", modelkit.MAX_POLYS)
    except ValueError as e:
        die(str(e))
    changes = Changes()
    changes.new(MODELS / f"{name}.py", description)
    runs = []
    segment, oid, prefix = import_model.object_name(name)
    if output == "overlay" and args.actor:
        model_file = MOD / "src/overlays/actors" / f"ovl_{args.actor}" / f"{name}_model.inc.c"
        check_line(changes, f"import_model.py {name}", model_file)
        runs.append((IMPORTER, name, model_file))
    elif output == "object":
        object_changes(changes, args, name, runs, import_model)
    elif output == "solid":
        gen = solid_tools()
        shape = pascal(name)
        if shape in gen.SHAPES:
            die(f"{shape} is already a shape of tools/gen_solid_pieces.py")
        text = changes.read(SOLID_GEN)
        end = text.find(SHAPES_END)
        if end < 0:
            die("can't find the end of SHAPES in tools/gen_solid_pieces.py")
        changes.write(SOLID_GEN, text[:end] + f'    "{shape}": imported_shape("{name}"),\n' + text[end:])
    print(f"new-model: {name}, from {source_name}, {output}"
          + (f" ({args.actor}'s)" if args.actor else "") + (f", {oid} 0x{import_model.FIRST_MOD_OBJECT + len(import_model.object_lines(MOD)):03X}" if output == "object" else "")
          + f": {imp.triangle_count()} triangles, {len(imp.sections)} material(s), {len(imp.textures)} texture(s)"
          + (f" ({', '.join(t.format for t in imp.textures)})" if imp.textures else "")
          + (f", collision of {sum(len(p[1]) for p in imp.collision)} faces" if imp.collision else ""))
    changes.apply()
    for run in runs:
        print("  " + run_tool(*run))
    steps = [f"Look at tools/models/{name}.py: its scale (world units a unit of the file), each material's format, "
             "alpha and surface, its collision; after a change there or to the file, run the importer again "
             + ({"overlay": f"(tools/import_model.py {name})", "object": f"(tools/import_model.py {name} and "
                 f"--header {name})", "solid": "(tools/gen_solid_pieces.py)", "room": "(tools/kit.py scene-files of "
                 "its scene)"}[output]) + "."]
    tall = (imp.bounds[1][1] - imp.bounds[0][1]) / imp.units
    steps.append(f"Its size: it stands {tall:.1f} world units (Link is about 44); beside one of the game's characters, "
                 "tools/kit.py object OBJECT_X [its skeleton] --anim <an animation> --scale <its actor's scale> prints "
                 "how tall that skeleton stands (numbers from your ROM, never copied into the repo): change the "
                 "description's scale to match.")
    if output == "overlay" and not args.actor:
        steps.append(f"An actor that draws it: tools/kit.py new-actor <Prefix_Name> --kind prop --model {name} (or npc, "
                     "enemy): its overlay includes the model's file, sets its scale and draws it.")
    elif output == "overlay":
        steps.append(f"Draw it from {args.actor}'s Draw: #include \"{name}_model.inc.c\", Actor_SetScale(&this->actor, "
                     f"{name.upper()}_SCALE) in Init, and Gfx_SetupDL25_Opa, MATRIX_FINALIZE_AND_LOAD and "
                     f"gSPDisplayList(POLY_OPA_DISP++, s{pascal(name)}DL), then the same in POLY_XLU_DISP for "
                     f"s{pascal(name)}XluDL (tools/templates/actor.c.in shows it).")
    elif output == "object":
        steps.append(f"An actor that draws it: tools/kit.py new-actor <Prefix_Name> --kind prop --object {name} (its "
                     f"profile names {oid}). It comes only once the object's asked for: a scene's room naming it in "
                     "its objects, a place line (its object is the profile's), or ModObject_Request before spawning it "
                     "(in a full scene, 35 objects or the object space's bytes, it never loads).")
        steps.append(f"Run scripts/check.sh, then set {segment}'s size budget (tools/check_sizes.py) about 10% above the "
                     "size it prints.")
    elif output == "solid":
        steps.append(f"A line of the solid pieces using it: tools/kit.py new-solid {name.upper()} --shape "
                     f"{pascal(name)} --does still (or move, rise...), then place it (docs/adding-things.md, "
                     "\"A solid piece\").")
    else:
        steps.append(f"Use it as a room of a scene of the mod's own: in tools/scenes/mod_<x>.py, model, collision = "
                     f"imported_room(\"{name}\") (from modelkit), Room(model=model, collision=collision + [its exit's "
                     "floor]), then tools/kit.py scene-files mod_<x>.")
    steps.append("Run scripts/check.sh, and play-test it (docs/adding-things.md, \"An imported model\").")
    next_steps(steps)


def new_skeleton(args, name, model, skel, description):
    """new-model's end for a skeleton (a skinned file, or a rig): its description, and its files where it goes"""
    _, _, import_model = model_tools()
    output = model.output
    changes = Changes()
    changes.new(MODELS / f"{name}.py", description)
    runs = []
    segment, oid, prefix = import_model.object_name(name)
    if output == "object":
        object_changes(changes, args, name, runs, import_model)
    elif args.actor:
        folder = MOD / "src/overlays/actors" / f"ovl_{args.actor}"
        check_line(changes, f"import_model.py {name}", folder / f"{name}_model.inc.c")
        check_line(changes, f"import_model.py --header {name}", folder / f"{name}_model.h")
        runs += [(IMPORTER, name, folder / f"{name}_model.inc.c"), (IMPORTER, "--header", name, folder / f"{name}_model.h")]
    print(f"new-model: {name}, a skeleton from {skel.source}, {output}" + (f" ({args.actor}'s)" if args.actor else "")
          + (f", {oid} 0x{import_model.FIRST_MOD_OBJECT + len(import_model.object_lines(MOD)):03X}"
             if output == "object" else "")
          + f": {len(skel.limbs)} limbs, {skel.triangle_count()} triangles, animations "
          + ", ".join(f"{a.name} ({len(a.frames)} frames)" for a in skel.animations))
    changes.apply()
    for run in runs:
        print("  " + run_tool(*run))
    steps = [f"Look at tools/models/{name}.py: " + ("its rig (its limbs, their pivots and parts, its animations' keys)"
                                                     if model.source is None else
                                                     "its scale, each material, its animations (looping or once) and "
                                                     "its head") +
             "; after a change there" + ("" if model.source is None else " or to the file") +
             ", run the importer again (" + (f"tools/import_model.py {name} and --header {name}") + ")."]
    if output == "overlay" and not args.actor:
        steps.append(f"An actor that animates it: tools/kit.py new-actor <Prefix_Name> --kind prop --skeleton {name} "
                     "(or npc, enemy): its overlay includes the skeleton's data, keeps its joint tables and plays its "
                     "animations on the skeleton kit (src/kit/mod_anim.inc.c).")
    elif output == "object":
        steps.append(f"An actor that animates it: tools/kit.py new-actor <Prefix_Name> --kind prop --skeleton {name} "
                     f"(its profile names {oid}). It comes only once the object's asked for: a scene's room naming it "
                     "in its objects, a place line (its object is the profile's), or ModObject_Request before spawning "
                     "it.")
    else:
        steps.append(f"Animate it from {args.actor}: docs/adding-things.md, \"A skeleton and its animations\" (the "
                     "template's blocks: tools/templates/actor.c.in's @if skeleton).")
    steps.append("Run scripts/check.sh, and play-test it (docs/adding-things.md, \"A skeleton and its animations\").")
    next_steps(steps)


def object_changes(changes, args, name, runs, import_model, generator=None):
    """An object of the mod's own for the model `name`: its line in src/mod_objects.def, its file's and header's
    check lines, and the runs that write them (its file, its header, the ROM layout): the importer's, or with
    `generator` (tools/gen_<name>_model.py, new-model --modelkit) that script's --object and --header"""
    segment, oid, prefix = import_model.object_name(name)
    if oid in scene_tools().objects(args.decomp):
        die(f"{oid} is an object of the game's")
    lines = import_model.object_lines(MOD)
    if oid in [line[1] for line in lines]:
        die(f"{oid} is already a line of src/mod_objects.def")
    # Its globals are linked into the ROM's one ELF with every other object's and the rest of the mod's: none may be
    # named twice (check.sh never links the ROM; tools/check_objects.py checks the built objects too)
    defined = {m for f in sorted((MOD / "src").rglob("*.[ch]")) if "objects" not in f.relative_to(MOD / "src").parts
               for m in re.findall(r"\bgMod\w+", f.read_text(errors="replace"))}
    clash = import_model.object_clash(name, [seg[len("object_mod_"):] for seg, _, _ in lines], defined)
    if clash:
        die(f"{name}: its object's globals ({prefix}DL, {prefix}XluDL...) would clash with {clash} in the ROM's one "
            "link: give it another name")
    if len(lines) >= import_model.OBJECTS_MAX:
        die("src/mod_objects.def is full")
    text = changes.read(OBJECT_DEFS)
    end = text.find(import_model.OBJECTS_END)
    if end < 0:
        die("can't find the end of src/mod_objects.def's lines")
    about = args.about or name_words(name).capitalize()
    changes.write(OBJECT_DEFS, text[:end].rstrip("\n") + f"\n\n// {about}\nDEFINE_MOD_OBJECT({segment}, {oid})\n\n"
                  + text[end:])
    folder = MOD / "src/objects" / segment
    if folder.exists():
        die(f"{rel(folder)} already exists")
    if generator:
        check_line(changes, f"{generator.name} --object {name}", folder / f"{segment}.c")
        check_line(changes, f"{generator.name} --header {name}", folder / f"{segment}.h")
        runs += [(generator, "--object", name, folder / f"{segment}.c"),
                 (generator, "--header", name, folder / f"{segment}.h")]
    else:
        check_line(changes, f"import_model.py {name}", folder / f"{segment}.c")
        check_line(changes, f"import_model.py --header {name}", folder / f"{segment}.h")
        runs += [(IMPORTER, name, folder / f"{segment}.c"), (IMPORTER, "--header", name, folder / f"{segment}.h")]
    # Its size budget (tools/check_sizes.py: an object's fails past it), a starting one until it's built
    sizes = MOD / "tools/check_sizes.py"
    changes.write(sizes, object_budget_line(changes.read(sizes), segment, START_OBJECT_BUDGET))
    runs.append((IMPORTER, "--spec", OBJECT_SPEC))


def new_modelkit(args, name):
    """new-model --object --modelkit: an object of the mod's own built in Python on tools/modelkit.py, its generator
    tools/gen_<name>_model.py from tools/templates/object_model.py.in (a stand-in shape), tried first (it must write
    its file and header), then its object's lines as an imported object's (object_changes), the generator writing them"""
    _, _, import_model = model_tools()
    if args.source or args.solid or args.room or args.rig or args.actor:
        die("--modelkit is an object of the mod's own built in Python: no --from (its file), --solid, --room, --rig or "
            "--actor")
    if not args.object:
        die("--modelkit writes an object of the mod's own: new-model <name> --object --modelkit")
    script = MOD / "tools" / f"gen_{name}_model.py"
    if script.exists():
        die(f"{rel(script)} already exists")
    segment, oid, prefix = import_model.object_name(name)
    about = args.about or name_words(name).capitalize()
    text = render("object_model.py.in", {"NAME": name, "ABOUT": about, "SEGMENT": segment, "OID": oid,
                                         "PREFIX": prefix})
    # Tried first, outside the mod's tree: its file and header written (its refusals stop here, with nothing written)
    with tempfile.TemporaryDirectory() as tmp:
        gen = Path(tmp) / script.name
        gen.write_text(text)
        for flag, out in (("--object", "o.c"), ("--header", "o.h")):
            ran = subprocess.run([sys.executable, str(gen), flag, name, str(Path(tmp) / out)], capture_output=True,
                                 text=True, cwd=MOD, env={**os.environ, "PYTHONPATH": str(MOD / "tools")})
            if ran.returncode != 0:
                die(f"tools/templates/object_model.py.in, filled in for {name}, doesn't run ({flag}):\n"
                    f"{ran.stdout}{ran.stderr}")
        count = len(re.findall(r"^    VTX\(", (Path(tmp) / "o.c").read_text(), re.M))
    changes = Changes()
    changes.new(script, text)
    runs = []
    object_changes(changes, args, name, runs, import_model, generator=script)
    print(f"new-model: {name}, an object built in Python, {oid} "
          f"0x{import_model.FIRST_MOD_OBJECT + len(import_model.object_lines(MOD)):03X}: its stand-in {count} vertices")
    changes.apply()
    for run in runs:
        print("  " + run_tool(*run))
    next_steps([
        f"Build it in {rel(script)} on tools/modelkit.py (its stand-in is a smooth egg with a band split from its own "
        "mesh): a detail on a surface painted in (modelkit.paint) or a band of its one loft (modelkit.split), never a "
        "layer a hair over it; a part glued on sunk into what it's on. Then run it again (--object and --header "
        f"{name}), and look at it with tools/preview_model.py {rel(MOD / 'src/objects' / segment / (segment + '.c'))} "
        f"<out.png> {prefix}DL.",
        f"What draws it streams it while it's drawn: a look on Link's limbs is a line of src/mod_wears.def naming "
        f"{oid} and {prefix}DL (docs/adding-things.md, \"Something on Link's limbs\"); an actor's, ModLook or "
        f"ModObjStream (docs/adding-things.md, \"A model\").",
        f"Run scripts/check.sh, then set {segment}'s size budget (tools/check_sizes.py) about 10% above the size it "
        "prints.",
    ])


def new_rig(args, name):
    """new-model --rig: a skeleton built in Python, from tools/templates/rig.py.in (a stand-in wooden puppet), tried
    first (animkit's refusals stop it)"""
    modelkit, _, _ = model_tools()
    if args.source or args.solid or args.room:
        die("--rig is a skeleton built in Python: no --from (its file), --solid or --room")
    output = "object" if args.object else "overlay"
    if args.actor and output != "overlay":
        die("--actor is for an actor's own skeleton (no --object)")
    if args.actor and not (MOD / "src/overlays/actors" / f"ovl_{args.actor}").is_dir():
        die(f"no actor {args.actor} (src/overlays/actors/ovl_{args.actor}/): make it with tools/kit.py new-actor "
            f"{args.actor} --kind prop --skeleton {name} after this, without --actor")
    about = args.about or name_words(name).capitalize()
    description = rig_description(name, about, output, args.actor)
    import animkit  # noqa: E402

    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "tools/models").mkdir(parents=True)
        (Path(d) / "tools/models" / f"{name}.py").write_text(description)
        try:
            model = modelkit.load_model(name, d)
            skel = animkit.build(model)
        except ValueError as e:
            die(str(e))
    model.root = MOD
    new_skeleton(args, name, model, skel, description)


def list_objects(args):
    modelkit, _, import_model = model_tools()
    try:
        lines = import_model.object_lines(MOD)
    except ValueError as e:
        die(f"src/mod_objects.def doesn't read: {e}")
    print(f"The mod's own objects, src/mod_objects.def ({len(lines)}; ids from "
          f"0x{import_model.FIRST_MOD_OBJECT:03X}, after the game's; tools/kit.py new-model --object adds one, an "
          "actor draws one with new-actor --object):")
    rows = []
    for i, (segment, oid, about) in enumerate(lines):
        c_file = MOD / "src/objects" / segment / f"{segment}.c"
        what = "(its file isn't written: tools/import_model.py)"
        if c_file.exists():
            head = " ".join(line[3:] for line in c_file.read_text().splitlines()[:8] if line.startswith("// "))
            m = re.search(r"Its model, ([^:]+): (\d+) triangles in (\d+) material\(s\), (\d+) texture\(s\) \((\d+) "
                          r"bytes\)", head)
            # A skeleton's (6.7: animkit.summary's line, its animations' list wrapped over the comment's lines)
            lines = c_file.read_text().splitlines()
            skel_head = " ".join(line[3:] for line in lines[:next((i for i, line in enumerate(lines)
                                                                   if not line.startswith("//")), len(lines))])
            sk = re.search(r"Its skeleton, from ([^:]+): (\d+) limbs, (\d+) triangles in (\d+) material\(s\), (\d+) "
                           r"texture\(s\); its animations (.*?), (\d+) bytes\.", skel_head)
            what = "(its file's summary doesn't read)"
            gen = re.match(r"// Generated by tools/(gen_\w+\.py)", lines[0] if lines else "")
            if gen:
                # An object a generator of the mod's writes (a model built in Python: the first boss's looks)
                what = f"written by tools/{gen.group(1)}"
            elif m:
                what = f"{m.group(2)} triangles, {m.group(3)} material(s), {m.group(4)} texture(s) ({m.group(5)} bytes)"
            elif sk:
                what = (f"a skeleton of {sk.group(2)} limbs, {sk.group(3)} triangles, {sk.group(4)} material(s), "
                        f"{sk.group(5)} texture(s) ({sk.group(7)} bytes; tools/kit.py list skeletons)")
        rows.append((f"0x{import_model.FIRST_MOD_OBJECT + i:03X}", oid, segment, f"{what}: {about}"))
    table(rows or [("(none)", "")])
    print("The models, tools/models/ (tools/kit.py new-model adds one; tools/import_model.py imports them):")
    rows = []
    for path in sorted(MODELS.glob("*.py")) if MODELS.is_dir() else []:
        try:
            model = modelkit.load_model(path.stem)
            where = {"overlay": f"{model.actor}'s overlay" if model.actor else "an actor's (none yet)",
                     "object": f"OBJECT_MOD_{path.stem.upper()}", "solid": f"the shape {pascal(path.stem)}",
                     "room": "a scene's room"}[model.output]
            # A rig has no file (6.7): its description builds it
            rows.append((path.stem, model.output, where, model.source or "(a rig, built in Python: tools/animkit.py)"))
        except Exception as e:  # noqa: BLE001
            rows.append((path.stem, "?", "", f"(its description doesn't load: {e})"))
    table(rows or [("(none)", "")])


LISTS["objects"] = list_objects


def stance_text(skel, model):
    """Its feet (a rig's Rig.feet) in each animation's first frame against standing straight, in world units at its
    scale: how many stand within a unit of it, and the rest by how far off (animkit's stance)"""
    stance = skel.stance()
    if not stance:
        return ""
    unit = 1.0 / model.model_units()
    off = [(name, y * unit, limb) for name, y, limb in stance if abs(y * unit) >= 1.0]
    text = f"; on its feet (Rig.feet) in {len(stance) - len(off)} of {len(stance)} first frames"
    if off:
        text += " (off by a world unit or more: " + ", ".join(
            f"{name} {abs(y):.1f} {'above' if y > 0 else 'below'} on {limb}" for name, y, limb in off) + ")"
    return text


def list_skeletons(args):
    """The models with a skeleton (tools/models/: a skinned file's, or a rig's), each built as the importer builds it:
    its limbs, its head, its animations and the C names an actor uses"""
    modelkit, _, import_model = model_tools()
    print("The skeletons, tools/models/ (tools/kit.py new-model of a file with an armature, or --rig; an actor animates "
          "one with new-actor --skeleton):")
    rows = []
    for path in sorted(MODELS.glob("*.py")) if MODELS.is_dir() else []:
        try:
            model = modelkit.load_model(path.stem)
        except Exception as e:  # noqa: BLE001
            rows.append((path.stem, "?", f"(its description doesn't load: {e})"))
            continue
        if model.skeleton is None:
            continue
        try:
            skel, prefix, pfx = import_model.skeleton(model)
        except ValueError as e:
            rows.append((path.stem, "?", f"(it doesn't build: {e})"))
            continue
        where = f"OBJECT_MOD_{path.stem.upper()}" if model.output == "object" else \
            (f"{model.actor}'s overlay" if model.actor else "an actor's (none yet)")
        anims = ", ".join(f"{prefix}{a.name}Anim ({len(a.frames)}{', loops' if a.loop else ', once'})"
                          for a in skel.animations)
        head = f", its head the limb {skel.limbs[skel.head].name}" if skel.head is not None else ""
        rows.append((path.stem, where, f"{prefix}Skel: {len(skel.limbs)} limbs ({pfx}_LIMB_MAX {len(skel.limbs) + 1})"
                     f"{head}; {anims}{stance_text(skel, model)}"))
    table(rows or [("(none)", "")])


LISTS["skeletons"] = list_skeletons
