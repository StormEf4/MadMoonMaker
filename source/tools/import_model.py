#!/usr/bin/env python3
"""
The importer: a model made in Blender (or anything that writes OBJ or glTF 2.0), described by tools/models/<name>.py
(modelkit.Model: its file in assets/models/<name>/, its scale, materials and collision, where it goes), written as the
game draws it, on tools/modelio.py (the readers) and tools/modelkit.py (imported models: faces in batches of 32
vertices, each material's setup, its texture in an N64 format by tools/texkit.py, the collision).

What it writes, by the description's output:
- "overlay": src/overlays/actors/ovl_<actor>/<name>_model.inc.c, for the actor's overlay to include: its textures,
  vertices, s<Name>DL (the solid and cut-out faces) and s<Name>XluDL (the see-through ones: empty when there are none),
  its collision (s<Name>Col) when it has one, and <NAME>_SCALE (model units are world units x 10: the actor's scale);
- "object": an object of the mod's own, src/objects/object_mod_<name>/object_mod_<name>.c (its line in
  src/mod_objects.def, OBJECT_MOD_<NAME>): the same, global (gMod<Name>DL...), linked at segment 6 like the game's own
  objects, and with --header its .h (the names an actor uses, and its scale);
- with --spec: spec/mod_objects.inc, every object's segment, from src/mod_objects.def.
A solid piece's shape ("solid") is tools/gen_solid_pieces.py's (modelkit.imported_shape), and a scene's room ("room")
tools/scenekit.py's (modelkit.imported_room): they read the same descriptions.

A model with a skeleton (6.7: its description's skeleton=, tools/animkit.py's Skin, the file's armature, or Rig, built
in Python) is written as the game's own skeleton and animations instead (animkit): its .inc.c holds its data (s<Name>Skel,
s<Name><Anim>Anim, static) and --header writes ovl_<actor>/<name>_model.h beside it, its limbs' numbers
(<NAME>_LIMB_..., <NAME>_LIMB_MAX: the actor's joint tables), its head and <NAME>_SCALE; an object's file holds the
same, global (gMod<Name>Skel...), its header their externs and numbers (OBJECT_MOD_<NAME>_LIMB_...).
A skeleton's second build target (its description's TARGETS: {object: {"look", "animations", "without"}}) is the same
skeleton written again as an object of the mod's own, for another actor to stream, its own output unchanged: --target
<object> writes that object's file (and with --header its header).
A rig with looks (animkit's Rig(looks={look: object})) is an actor's: its .inc.c holds the limbs and animations every
look shares, and the looks' table (s<Name>LookDLs, <NAME>_LOOK_... in its header); each look's limbs' lists are in its
object of the mod's own, streamed while it's wanted (the look kit's ModLook_DrawLimbs swaps them in): --look <look>
writes that object's file (and with --header its header), or the object's generator puts them in it (animkit.look_c).

Each file is the path it's given (or its own place by default), checked by scripts/check.sh like every generated file;
tools/kit.py new-model writes the description, the files and their check lines.

Usage: tools/import_model.py <name> [output file]
       tools/import_model.py --header <name> [output file]   (an object's header, or an actor's skeleton's)
       tools/import_model.py [--header] --target <object> <name> [output file]   (a skeleton's second build target)
       tools/import_model.py [--header] --look <look> <name> [output file]   (a rig's look: its object's file)
       tools/import_model.py --spec [output file]            (spec/mod_objects.inc)
"""

import argparse
import re
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modelkit import MAX_POLYS, imported, imported_c, load_model  # noqa: E402

MOD = Path(__file__).resolve().parent.parent
OBJECTS = "src/mod_objects.def"
OBJECTS_END = "// (The end of the list: tools/kit.py new-model --object adds new lines above this one)"
SPEC = "spec/mod_objects.inc"
FIRST_MOD_OBJECT = 0x283  # The game's objects end at OBJECT_GI_MASK13, 0x282 (include/tables/object_table.h)
OBJECTS_MAX = 0x7FFF - FIRST_MOD_OBJECT  # An object's id is an s16 (ObjectEntry.id: negative while it loads)
LINE = re.compile(r"^DEFINE_MOD_OBJECT\((\w+),\s*(\w+)\)\s*$")


def pascal(name):
    return "".join(w[:1].upper() + w[1:] for w in name.split("_") if w)


def object_name(name):
    """A model's object's names: (its segment, object_mod_<name>; its id, OBJECT_MOD_<NAME>; its prefix, gMod<Name>)"""
    return f"object_mod_{name}", f"OBJECT_MOD_{name.upper()}", f"gMod{pascal(name)}"


# What an object's globals are named: its prefix and one of these (Tex<n> and Pal<n> for each texture). A new kind of
# global an object defines goes here, so object_clash sees it
# (A skeleton's, 6.7: its Skel and Limbs; its limbs' and animations' own names, <Limb>Limb, <Anim>Anim..., come from
# its file, so tools/check_objects.py --objects is what catches one of those defined twice)
OBJECT_SUFFIXES = ("DL", "XluDL", "Vtx", "Col", "ColVtx", "ColPolys", "ColSurfaces", "ColCameras", "Skel", "Limbs") + \
    tuple(f"{kind}{n}" for kind in ("Tex", "Pal") for n in range(16))


def object_globals(name):
    """The globals an object of the mod's own may define (object_name's prefix and each of OBJECT_SUFFIXES)"""
    prefix = object_name(name)[2]
    return {prefix + suffix for suffix in OBJECT_SUFFIXES}


def object_clash(name, others, defined=()):
    """What a new object `name` would define a global of too, linked into the ROM's one ELF: another object of
    `others` (pot_2 and pot2 are both gModPot2; door's gModDoorXluDL is door_xlu's main list, its gModDoorColVtx
    door_col's vertices), or a name of `defined` (the rest of the mod's gMod names: object_mod_lamp's gModLampDL is
    an object lamp's list). None when nothing"""
    mine = object_globals(name)
    for other in others:
        if other != name and mine & object_globals(other):
            return f"the object {other} (both define {sorted(mine & object_globals(other))[0]})"
    for d in sorted(set(defined) & mine):
        return f"the mod's {d}"
    return None


def object_lines(mod=MOD):
    """(segment, id, about) of every line of src/mod_objects.def, in order; ValueError on a bad one"""
    out, about, errors = [], "", []
    path = Path(mod) / OBJECTS
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if line.startswith("// ") and not line.startswith("// ("):
            about = line[3:].strip()
            continue
        if not line.startswith("DEFINE_MOD_OBJECT("):
            continue
        m = LINE.match(line)
        if not m:
            errors.append(f"{OBJECTS}:{number}: not DEFINE_MOD_OBJECT(object_mod_<name>, OBJECT_MOD_<NAME>)")
            continue
        out.append((m.group(1), m.group(2), about))
        about = ""
    if errors:
        raise ValueError("\n".join(errors))
    return out


def generated(model, what, notes=()):
    """A generated file's first lines: where it's from, what it is, and notes (wrapped comment paragraphs)"""
    out = [f"// Generated by tools/import_model.py from tools/models/{model.name}.py; edit that (or its model) instead of "
           "this file.", f"// {what}"]
    for note in notes:
        out += ["// " + line for line in textwrap.wrap(note, 116)]
    return out


def summary(model, imp):
    tex = sum(len(t.data) + len(t.palette or b"") for t in imp.textures)
    return (f"Its model, {model.source}: {imp.triangle_count()} triangles in {len(imp.sections)} material(s), "
            f"{len(imp.textures)} texture(s) ({tex} bytes)"
            + (f", collision of {sum(len(p[1]) for p in imp.collision)} faces" if imp.collision else "") + ".")


def skeleton(model):
    """A skeletal model's Skeleton (tools/animkit.py), its C prefix and its numbers' prefix, by where it goes"""
    import animkit  # noqa: E402

    skel = animkit.build(model)
    if model.output == "object":
        segment, oid, prefix = object_name(model.name)
        return skel, prefix, oid
    return skel, f"s{pascal(model.name)}", model.name.upper()


def limb_type(model):
    """The C type of a skeleton's limbs' enum"""
    return ("Mod" if model.output == "object" else "") + pascal(model.name) + "Limb"


def looks(model):
    """A rig's looks (animkit.looks_of) with each one's object's prefix: [(look, its object's prefix gMod<Object>, its
    Skeleton)], [] for a skeleton with one look"""
    import animkit  # noqa: E402

    return [(look, object_name(obj)[2], skel) for look, obj, skel in animkit.looks_of(model)]


def skeleton_inc(model):
    """An actor's skeleton: its data, static, for the actor's overlay to include after its header"""
    import animkit  # noqa: E402

    skel, prefix, pfx = skeleton(model)
    by_look = looks(model)
    body, names, sizes = animkit.skeleton_c(skel, prefix, "static ", by_look)
    anims = ", ".join(f"{prefix}{a.name}Anim" for a in skel.animations)
    notes = [animkit.summary(skel, sizes),
             f"The game's own formats (tools/animkit.py): {prefix}Skel (a flex skeleton: SkelAnime_InitFlex, "
             f"SkelAnime_DrawFlexOpa) and its animations {anims}; its limbs' numbers and {pfx}_SCALE are in "
             f"{model.name}_model.h, which the actor's header includes."]
    if by_look:
        notes.append(f"Its looks ({', '.join(look for look, _, _ in by_look)}) share these limbs and animations; each "
                     f"look's limbs' lists are in its object of the mod's own ({', '.join(f'object_mod_{o}' for o in model.skeleton.looks.values())}: "
                     f"tools/import_model.py --look, or the object's generator through animkit.look_c), named by "
                     f"{prefix}LookDLs[{pfx}_LOOK_...][limb], which the look kit's ModLook_DrawLimbs swaps in as it "
                     "draws; the skeleton's own lists draw nothing.")
    out = generated(model, f"The skeleton {model.name}, for {model.actor}'s overlay: {model.about or skel.source}", notes)
    return "\n".join(out + ["", body])


def look_object_c(model, look, segment=None, generator=None):
    """A rig's look as the C of its object of the mod's own (its limbs' lists, global): (the C, [(C type, name)],
    sizes). The object's whole file with --look, or what its generator puts in it (animkit.look_c)"""
    import animkit  # noqa: E402

    by_look = looks(model)
    match = [entry for entry in by_look if entry[0] == look]
    if not match:
        raise ValueError(f"tools/models/{model.name}.py has no look {look!r}" +
                         (f" (its looks: {', '.join(e[0] for e in by_look)})" if by_look else " (it has no looks)"))
    union = animkit.looks_layout([ls for _, _, ls in by_look])
    return animkit.look_c(match[0][2], match[0][1], union, "")


def look_object_name(model, look):
    """The object a rig's look is in (object_mod_<name>, its id, its prefix)"""
    if model.skeleton is None or getattr(model.skeleton, "looks", None) is None or look not in model.skeleton.looks:
        raise ValueError(f"tools/models/{model.name}.py has no look {look!r}")
    return object_name(model.skeleton.looks[look])


def skeleton_header(model, extern):
    """A skeleton's header lines: its limbs' numbers, its head, its scale, and with `extern` its data's names"""
    import animkit  # noqa: E402

    skel, prefix, pfx = skeleton(model)
    units = model.model_units()
    out = [f"// Model units are world units x {units:g}: the actor's scale", f"#define {pfx}_SCALE {1 / units:g}f", ""]
    out += animkit.limb_enum(skel, pfx, limb_type(model))
    by_look = getattr(model.skeleton, "looks", None)
    if by_look:
        out += ["", "// Its looks, as its looks' table numbers them (" + model.name + "_model.inc.c's "
                f"{prefix}LookDLs: each look's limbs' lists, in its object)", f"typedef enum {limb_type(model)[:-4]}Look {{"]
        out += [f"    /* {i} */ {pfx}_LOOK_{look.upper()}, // object_mod_{obj}" for i, (look, obj) in enumerate(by_look.items())]
        out += [f"    /* {len(by_look)} */ {pfx}_LOOK_MAX", f"}} {limb_type(model)[:-4]}Look;"]
    out += [""] + ["// " + line for line in textwrap.wrap("Its animations (frames at 20 a second): " + ", ".join(
        f"{prefix}{a.name}Anim, {len(a.frames)} frames{' (it loops)' if a.loop else ' (once)'}"
        for a in skel.animations), 116)]
    if extern:
        out += ["extern FlexSkeletonHeader " + f"{prefix}Skel;"]
        out += [f"extern AnimationHeader {prefix}{a.name}Anim;" for a in skel.animations]
    return out


def targets_of(model):
    """A description's second build targets: its module's TARGETS, {object name: {"look": a rig's look (or None),
    "animations": the animations it keeps, by name (all when None), "without": limbs drawn with nothing}}: the same
    skeleton written again as an object of the mod's own (src/objects/object_mod_<name>/), for another actor to
    stream (the summoning scroll's ally draws the first boss and the second boss so). Nothing of the description's
    own output changes. {} for none"""
    return dict(getattr(getattr(model, "module", None), "TARGETS", None) or {})


def target_owner(name, mod=MOD):
    """The description whose TARGETS names the object `name`: (its Model, the target), or None. Each description's text
    is looked at first, so only one that names it is loaded"""
    for path in sorted((Path(mod) / "tools/models").glob("*.py")):
        text = path.read_text()
        if not re.search(r"^TARGETS\s*=", text, re.M) or f'"{name}"' not in text:
            continue
        model = load_model(path.stem, mod)
        spec = targets_of(model).get(name)
        if spec is not None:
            return model, spec
    return None


def look_owner(name, mod=MOD):
    """The rig whose looks put one in the object `name` (Rig(looks={look: name}), --look): (its Model, the look), or
    None. Each description's text is looked at first, so only one that names it is loaded"""
    for path in sorted((Path(mod) / "tools/models").glob("*.py")):
        text = path.read_text()
        if "looks=" not in text or f'"{name}"' not in text:
            continue
        model = load_model(path.stem, mod)
        for look, obj in (getattr(model.skeleton, "looks", None) or {}).items():
            if obj == name:
                return model, look
    return None


def target_skeleton(model, name, spec):
    """A second build target's Skeleton: the description's (its look's, for a rig with looks), with only the target's
    animations, in its order, its `without` limbs' faces left out (each limb kept, its turns the same), and each
    material setting itself up"""
    import animkit  # noqa: E402

    if model.skeleton is None:
        raise ValueError(f"tools/models/{model.name}.py's target {name}: only a skeleton has a second build target")
    skel = animkit.build(model, look=spec.get("look"))
    by_name = {a.name: a for a in skel.animations}
    wanted = list(spec.get("animations") or by_name)
    missing = [a for a in wanted if a not in by_name]
    if missing:
        raise ValueError(f"tools/models/{model.name}.py's target {name}: no animation {', '.join(missing)} "
                         f"(its animations: {', '.join(by_name)})")
    skel.animations = [by_name[a] for a in wanted]
    # Its materials each set themselves up (an object another actor draws after the game's own setup), never only a
    # colour its own actor's setup lights (Rig(colours_only=True))
    skel.colours_only = False
    limbs = {limb.name: i for i, limb in enumerate(skel.limbs)}
    unknown = [n for n in spec.get("without", ()) if n not in limbs]
    if unknown:
        raise ValueError(f"tools/models/{model.name}.py's target {name}: no limb {', '.join(unknown)}")
    hidden = {limbs[n] for n in spec.get("without", ())}
    if hidden:
        skel.sections = [(s, [t for t in tris if not any(c[0] in hidden for c in t)]) for s, tris in skel.sections]
        if skel.runs is not None:
            skel.runs = {limb: runs for limb, runs in skel.runs.items() if limb not in hidden}
    return skel


def target_c(model, name, spec):
    """A second build target's object file: the skeleton, its display lists and its animations, global, at segment 6"""
    import animkit  # noqa: E402

    segment, oid, prefix = object_name(name)
    skel = target_skeleton(model, name, spec)
    body, _, sizes = animkit.skeleton_c(skel, prefix, "")
    out = generated(model, f"The object {oid} (src/mod_objects.def): the skeleton {model.name} again, its second build "
                           f"target {name} (its TARGETS)", [
        animkit.summary(skel, sizes),
        f"Linked at segment 6 (spec/mod_objects.inc), as the game's own objects; nothing in it but its own data, all of "
        f"it named after it. Nothing of how {model.actor or 'its actor'} draws {model.name} changes."])
    return "\n".join(out + ["", '#include "global.h"', f'#include "{segment}.h"', "", body])


def target_h(model, name, spec):
    """A second build target's header: its limbs' numbers, its scale, and its skeleton's and animations' names"""
    import animkit  # noqa: E402

    segment, oid, prefix = object_name(name)
    skel = target_skeleton(model, name, spec)
    guard = f"{segment.upper()}_H"
    out = generated(model, f"What an actor uses of the object {oid}: its skeleton, animations, limbs and scale", [
        "Its skeleton and animations are at segment 6, as the object's every address."])
    out += [f"#ifndef {guard}", f"#define {guard}", "", '#include "ultra64.h"', '#include "z64animation.h"', "",
            f"// Model units are world units x {model.model_units():g}: the actor's scale",
            f"#define {oid}_SCALE {1 / model.model_units():g}f", ""]
    out += animkit.limb_enum(skel, oid, f"Mod{pascal(name)}Limb")
    out += [""] + ["// " + line for line in textwrap.wrap("Its animations (frames at 20 a second): " + ", ".join(
        f"{prefix}{a.name}Anim, {len(a.frames)} frames{' (it loops)' if a.loop else ' (once)'}"
        for a in skel.animations), 116)]
    out += [f"extern FlexSkeletonHeader {prefix}Skel;"]
    out += [f"extern AnimationHeader {prefix}{a.name}Anim;" for a in skel.animations]
    out += ["", "#endif", ""]
    return "\n".join(out)


def overlay_h(model):
    """An actor's skeleton's header: what the actor's own header needs of it (its joint tables' length)"""
    guard = f"{model.name.upper()}_MODEL_H"
    out = generated(model, f"What {model.actor} uses of the skeleton {model.name}: its limbs, its head, its scale", [
        f"Its data is {model.name}_model.inc.c, which the actor's overlay includes after its header (this file)."])
    out += [f"#ifndef {guard}", f"#define {guard}", ""]
    out += skeleton_header(model, False)
    out += ["", "#endif", ""]
    return "\n".join(out)


def overlay_c(model):
    if model.skeleton is not None:
        return skeleton_inc(model)
    imp = imported(model)
    prefix = f"s{pascal(model.name)}"
    body, _ = imported_c(imp, prefix, "static ", max_polys=MAX_POLYS)
    upper = model.name.upper()
    out = generated(model, f"The model {model.name}, for {model.actor}'s overlay: {model.about or model.source}", [
        summary(model, imp),
        f"Model units are world units x 10, drawn at {upper}_SCALE (the actor's scale): its solid and cut-out faces "
        f"{prefix}DL (after Gfx_SetupDL25_Opa), its see-through ones {prefix}XluDL (after Gfx_SetupDL25_Xlu; empty "
        "when it has none)."])
    out += ["", f"#define {upper}_SCALE 0.1f", "", body]
    if f"{prefix}XluDL[]" not in body:
        out.append(f"// (No see-through faces)\nstatic Gfx {prefix}XluDL[] = {{\n    gsSPEndDisplayList(),\n}};\n")
    return "\n".join(out)


def object_c(model):
    segment, oid, prefix = object_name(model.name)
    if model.skeleton is not None:
        import animkit  # noqa: E402

        skel, _, _ = skeleton(model)
        body, _, sizes = animkit.skeleton_c(skel, prefix, "")
        out = generated(model, f"The object {oid} (src/mod_objects.def): {model.about or skel.source}", [
            animkit.summary(skel, sizes),
            "Linked at segment 6 (spec/mod_objects.inc), as the game's own objects: every address in it is 0x06xxxxxx "
            "(and its limbs' matrices 0x0Dxxxxxx, SkelAnime_DrawFlexOpa's), which the game points at the object for the "
            "actor that names it once it has loaded it into the object space. Nothing in it but its own data, all of it "
            "named after it."])
        return "\n".join(out + ["", '#include "global.h"', f'#include "{segment}.h"', "", body])
    imp = imported(model)
    body, _ = imported_c(imp, prefix, "", max_polys=MAX_POLYS)
    out = generated(model, f"The object {oid} (src/mod_objects.def): {model.about or model.source}", [
        summary(model, imp),
        "Linked at segment 6 (spec/mod_objects.inc), as the game's own objects: every address in it is 0x06xxxxxx, "
        "which the game points at the object for the actor that names it (its profile's object) once it has loaded "
        "it into the object space. Nothing in it but its own data, all of it named after it."])
    out += ["", '#include "global.h"', f'#include "{segment}.h"', "", body]
    if f"{prefix}XluDL[]" not in body:
        out.append(f"// (No see-through faces)\nGfx {prefix}XluDL[] = {{\n    gsSPEndDisplayList(),\n}};\n")
    return "\n".join(out)


def object_h(model):
    segment, oid, prefix = object_name(model.name)
    if model.skeleton is not None:
        guard = f"{segment.upper()}_H"
        out = generated(model, f"What an actor uses of the object {oid}: its skeleton, animations, limbs and scale", [
            "Its skeleton and animations are at segment 6, as the object's every address."])
        out += [f"#ifndef {guard}", f"#define {guard}", "", '#include "ultra64.h"', '#include "z64animation.h"', ""]
        out += skeleton_header(model, True)
        out += ["", "#endif", ""]
        return "\n".join(out)
    imp = imported(model)
    _, names = imported_c(imp, prefix, "", max_polys=MAX_POLYS)
    if ("Gfx", f"{prefix}XluDL") not in names:
        names.append(("Gfx", f"{prefix}XluDL"))
    guard = f"{segment.upper()}_H"
    out = generated(model, f"What an actor uses of the object {oid}: its display lists (at segment 6) and its scale")
    out += [f"#ifndef {guard}", f"#define {guard}", "", '#include "ultra64.h"']
    if imp.collision:
        out.append('#include "z64bgcheck.h"')
    out += ["",
            "// Model units are world units x 10: the actor's scale",
            f"#define {oid}_SCALE 0.1f", ""]
    out += [f"extern {kind} {name}[];" if kind != "CollisionHeader" else f"extern {kind} {name};"
            for kind, name in names if kind in ("Gfx", "CollisionHeader")]
    out += ["", "#endif", ""]
    return "\n".join(out)


def look_file_c(model, look):
    """A look's object's whole file (--look): its limbs' lists, linked at segment 6"""
    segment, oid, prefix = look_object_name(model, look)
    body, _, sizes = look_object_c(model, look)
    out = generated(model, f"The object {oid} (src/mod_objects.def): the look {look} of the skeleton {model.name}", [
        f"Its limbs' display lists ({sum(sizes.values())} bytes): the skeleton and its animations are "
        f"{model.actor}'s overlay's ({model.name}_model.inc.c), which names these by its looks' table and swaps them in "
        "as it draws (the look kit's ModLook_DrawLimbs), segment 6 at this object's buffer. Linked at segment 6, as the "
        "game's own objects: every address in it is 0x06xxxxxx. Nothing in it but its own data, all of it named after "
        "it."])
    return "\n".join(out + ["", '#include "global.h"', f'#include "{segment}.h"', "", body])


def look_file_h(model, look):
    """A look's object's header (--header --look): its limbs' lists' names"""
    segment, oid, prefix = look_object_name(model, look)
    _, names, _ = look_object_c(model, look)
    guard = f"{segment.upper()}_H"
    out = generated(model, f"What an actor uses of the object {oid}: the look {look} of the skeleton {model.name}, its "
                           "limbs' display lists (at segment 6)")
    out += [f"#ifndef {guard}", f"#define {guard}", "", '#include "ultra64.h"', ""]
    out += [f"extern {kind} {name}[];" for kind, name in names]
    out += ["", "#endif", ""]
    return "\n".join(out)


def foreign_objects(mod=MOD):
    """The objects that are holes for pieces of other games (src/mod_foreign.def's MOD_FOREIGN_OBJECT lines, read as a
    list: the fill's lines, tools/foreign.py's): {OBJECT_MOD_<NAME>}"""
    path = Path(mod) / "src/mod_foreign.def"
    if not path.exists():
        return set()
    return set(re.findall(r"^DEFINE_FOREIGN\(\s*\w+\s*,\s*\w+\s*,\s*MOD_FOREIGN_OBJECT\s*,\s*(\w+)\s*,", path.read_text(),
                          re.M))


def foreign_models(mod=MOD):
    """The holes' objects that hold the mod's own data after the hole (their piece's description names its MODEL, a
    modelkit generator writing <segment>_model.c beside the hole: tools/foreign.py's Line.model_file), read as text:
    {OBJECT_MOD_<NAME>}"""
    path = Path(mod) / "src/mod_foreign.def"
    if not path.exists():
        return set()
    out = set()
    for name, oid in re.findall(r"^DEFINE_FOREIGN\(\s*(\w+)\s*,\s*\w+\s*,\s*MOD_FOREIGN_OBJECT\s*,\s*(\w+)\s*,",
                                path.read_text(), re.M):
        desc = Path(mod) / "tools/fills" / f"{name}.py"
        if desc.exists() and re.search(r'^MODEL\s*=\s*"', desc.read_text(), re.M):
            out.add(oid)
    return out


def spec_inc(mod=MOD):
    lines = object_lines(mod)
    foreign = foreign_objects(mod)
    models = foreign_models(mod)
    out = ["// Generated by tools/import_model.py --spec from src/mod_objects.def; run it again instead of editing this "
           "file.",
           "// The mod's own objects in the ROM layout: each its file, linked at segment 6 as the game's objects are",
           "// (their display lists' addresses 0x06xxxxxx), compressed (the game loads an object whole), but for the",
           "// holes of other games' pieces (src/mod_foreign.def), uncompressed, which the patcher fills in place: the",
           "// hole first, at the object's offset 0, and after it the mod's own data its piece's MODEL writes, if any.",
           "// spec/spec includes this file at its very end, so no vanilla file moves; setup.sh copies it into the",
           "// decomp's spec/. The game's object table names each by its segment (gObjectTable, ROM_FILE)."]
    if not lines:
        out += ["", "// (No objects yet: tools/kit.py new-model --object adds one.)"]
    for segment, oid, _ in lines:
        out += ["", "beginseg", f'    name "{segment}"'] + (["    compress"] if oid not in foreign else []) + [
            "    number 6", f'    include "$(BUILD_DIR)/src/objects/{segment}/{segment}.o"'] + (
            [f'    include "$(BUILD_DIR)/src/objects/{segment}/{segment}_model.o"'] if oid in models else []) + [
            "endseg"]
    out += ["", "// The data pieces of other games, each a file of its own (tools/foreign.py spec)",
            '#include "spec/mod_foreign.inc"']
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--header", action="store_true", help="an object's header")
    parser.add_argument("--spec", action="store_true", help="spec/mod_objects.inc")
    parser.add_argument("--look", help="a rig's look: its object's file (with --header, its header)")
    parser.add_argument("--target", help="a skeleton's second build target (its TARGETS): that object's file (with "
                        "--header, its header)")
    parser.add_argument("words", nargs="*", help="<name> [output] (or [output] with --spec)")
    args = parser.parse_args()
    try:
        if args.spec:
            out = Path(args.words[0]) if args.words else MOD / SPEC
            out.write_text(spec_inc())
            print(f"wrote {out}")
            return
        if not args.words:
            parser.error("which model? tools/models/<name>.py")
        model = load_model(args.words[0])
        if args.target:
            spec = targets_of(model).get(args.target)
            if spec is None:
                sys.exit(f"error: tools/models/{model.name}.py's TARGETS has no {args.target}")
            seg = object_name(args.target)[0]
            default = MOD / f"src/objects/{seg}/{seg}.{'h' if args.header else 'c'}"
            text = (target_h if args.header else target_c)(model, args.target, spec)
            out = Path(args.words[1]) if len(args.words) > 1 else default
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text)
            print(f"wrote {out}")
            return
        if model.output not in ("overlay", "object"):
            sys.exit(f"error: tools/models/{model.name}.py's output is {model.output!r}: a solid piece's shape is "
                     "tools/gen_solid_pieces.py's, a room tools/gen_scenes.py's")
        if model.output == "overlay" and not model.actor:
            sys.exit(f"error: tools/models/{model.name}.py names no actor yet: tools/kit.py new-actor <Prefix_Name> "
                     f"--kind prop --model {model.name} makes one that draws it (or set its actor=)")
        if args.header and model.output != "object" and model.skeleton is None:
            sys.exit(f"error: tools/models/{model.name}.py isn't an object's or a skeleton's: only they have a header")
        if getattr(model.skeleton, "looks", None) and model.output != "overlay":
            sys.exit(f"error: tools/models/{model.name}.py is a rig with looks: its skeleton and animations go in its "
                     "actor's overlay (output \"overlay\"), each look's lists in its own object (--look)")
        segment = object_name(model.name)[0]
        if args.look:
            seg = look_object_name(model, args.look)[0]
            default = MOD / f"src/objects/{seg}/{seg}.{'h' if args.header else 'c'}"
            text = look_file_h(model, args.look) if args.header else look_file_c(model, args.look)
        elif args.header and model.output != "object":
            default, text = (MOD / f"src/overlays/actors/ovl_{model.actor}/{model.name}_model.h", overlay_h(model))
        elif args.header:
            default, text = MOD / f"src/objects/{segment}/{segment}.h", object_h(model)
        elif model.output == "object":
            default, text = MOD / f"src/objects/{segment}/{segment}.c", object_c(model)
        else:
            default, text = (MOD / f"src/overlays/actors/ovl_{model.actor}/{model.name}_model.inc.c",
                             overlay_c(model))
        out = Path(args.words[1]) if len(args.words) > 1 else default
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text)
        print(f"wrote {out}")
    except ValueError as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
