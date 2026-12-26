#!/usr/bin/env python3
"""
The mod's own objects and imported models (src/mod_objects.def, tools/models/; docs/how-it-works.md, "Imported models,
and objects of the mod's own"): what the compiler can't see (check.sh never links the ROM).

Lists (check_objects.py <mod dir> <decomp dir>):
- each line is DEFINE_MOD_OBJECT(object_mod_<x>, OBJECT_MOD_<X>), its names agreeing, once, not an object of the
  game's, and every id fits an object's s16;
- its model's description, tools/models/<x>.py, is there and an object's (output "object"), or it's another
  description's second build target (its TARGETS, tools/import_model.py --target), or a rig's look (its Rig(looks=...)
  naming it, tools/import_model.py --look), or its file is a generator's (its first line names tools/gen_*.py, which
  check.sh's check_generated lines run: the first boss's looks), or tools/foreign.py's exactly when a line of
  src/mod_foreign.def makes it a piece of another game's hole; its files are there, src/objects/object_mod_<x>/ with its
  .c and .h and nothing else (their content is check.sh's check_generated lines' business: tools/import_model.py writes
  them), and nothing in src/objects/ that no line names;
- the ROM layout (spec/mod_objects.inc) has the lines' segments, in order, each linked at segment 6;
- every description in tools/models/ loads, its file is in assets/models/ (the user's own) and there and reads (a rig
  built in Python, 6.7, has none), every file it names (MTL, textures, buffers) inside its own folder (modelio refuses
  ../ and absolute paths), and what it goes into is there: an actor's overlay (its .inc.c, and a skeleton's header),
  an object's line (and each of its second build targets'), a solid piece's shape (tools/gen_solid_pieces.py's SHAPES naming it), or a room (a scene's
  description naming it);
- a look lifted from the game's (its texture included from the decomp's build, never its bytes here) is only in an
  object of the mod's own, each include a texture of the game's the XMLs name, alone in a u64 array of its own name;
  no texture's built file (*.ci8.inc.c...) is checked in under src/ (--selftest tries the rule, and the ROM-less
  check's zero-filled stand-in, tools/gen_stub_asset_headers.py, on files it makes up).

Objects (check_objects.py --objects <spec> <object dir> [--table <object_table.o> <mod_objects.def>] [--foreign <mod
dir>]), the IDO objects check.sh built:
- each object's file is only data (no code: it starts nothing), names nothing but its own symbols (no undefined
  symbol: it reads nothing of the game's or another file's), and every global it defines is named after it (gMod<X>),
  and defined by no other object nor any other file built beside them in <object dir> (linked into the one ELF, a
  name defined twice fails the ROM's link: pot_2 and pot2 are both gModPot2, door's gModDoorXluDL is door_xlu's
  list; the lines are checked for those too, import_model.object_clash);
- what an actor draws of it is there: a model's gMod<X>DL, a skeleton's gMod<X>Skel or a display list of its own
  (gMod<X>...DL); only a hole for a piece of another game (--foreign: the mod's src/mod_foreign.def names it) has
  nothing but its one symbol, gMod<X>;
- it links on its own at segment 6 (a linker script putting it at 0x06000000, as the spec's `number 6` does): each of
  its globals lands inside it, at 0x06xxxxxx;
- with --table, the game's object table (src/code/object_table.c, compiled with those lines) holds each at its id:
  gObjectTable is as long as the game's objects and the lines (and src/mod_object_table.h's DEFINE_OBJECT_UNSET ones
  after them, each entry empty), and entry 0x283 + n names line n's segment.

Usage: check_objects.py <mod dir> <decomp dir>
       check_objects.py --selftest
       check_objects.py --objects <spec> <object dir> [--table <object_table.o> <def>] [--foreign <mod dir>]
"""

import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import import_model  # noqa: E402
import modelio  # noqa: E402
import scenekit  # noqa: E402

FIRST_MOD_OBJECT = scenekit.FIRST_MOD_OBJECT
LINE = re.compile(r"^DEFINE_MOD_OBJECT\((\w+),\s*(\w+)\)\s*$")
SHF_ALLOC, SHF_EXECINSTR = 2, 4
SHT_SYMTAB, SHT_REL, SHT_LOPROC = 2, 9, 0x70000000
STB_GLOBAL = 1
ROMFILE = 8  # sizeof(RomFile): vromStart, vromEnd


def pascal(name):
    return "".join(w[:1].upper() + w[1:] for w in name.split("_") if w)


def read_lines(path):
    """[(segment, id)] of a mod_objects.def, and the errors of its lines"""
    out, errors = [], []
    for number, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.startswith("DEFINE_MOD_OBJECT("):
            continue
        m = LINE.match(line)
        if not m:
            errors.append(f"src/mod_objects.def:{number}: not DEFINE_MOD_OBJECT(object_mod_<name>, OBJECT_MOD_<NAME>)")
            continue
        out.append((m.group(1), m.group(2)))
    return out, errors


def spec_segments(spec, every=False):
    """[(name, its object's path below the build dir, its segment number)]; every=True: one row for each file the
    segment includes, in order (a piece's hole first, then the mod's own data its piece's MODEL writes)"""
    out = []
    for m in re.finditer(r"beginseg(.*?)endseg", Path(spec).read_text(), re.S):
        body = m.group(1)
        number = re.search(r"number (\d+)", body)
        files = re.findall(r'include "\$\(BUILD_DIR\)/([^"]+)"', body)
        for f in files if every else files[:1]:
            out.append((re.search(r'name "(\w+)"', body).group(1), f, int(number.group(1)) if number else None))
    return out


def load_model(mod, name):
    """tools/models/<name>.py's Model, through modelkit (beside this file), or the reason it doesn't load"""
    import modelkit  # noqa: E402

    try:
        return modelkit.load_model(name, mod), None
    except Exception as e:  # noqa: BLE001 - a description is the user's Python
        return None, str(e)


def generated_by(c_file):
    """The generator of the mod's (tools/gen_*.py) an object's file says it's from, or None (an imported model's, by
    tools/import_model.py, or no file yet)"""
    if not c_file.exists():
        return None
    m = re.match(r"// Generated by tools/(gen_\w+\.py|foreign\.py)\b", c_file.read_text().split("\n", 1)[0])
    return m.group(1) if m else None


def check(mod, decomp):
    notes = []
    mod, decomp = Path(mod), Path(decomp)
    lines, errors = read_lines(mod / "src/mod_objects.def")
    foreign = import_model.foreign_objects(mod)
    models = import_model.foreign_models(mod)
    game = scenekit.objects(decomp)
    seen = set()
    for i, (segment, oid) in enumerate(lines):
        what = f"src/mod_objects.def: {oid}"
        m = re.fullmatch(r"object_mod_([a-z][a-z0-9_]*)", segment)
        if not m or oid != f"OBJECT_MOD_{m.group(1).upper()}":
            errors.append(f"{what}: its names are object_mod_<name> and OBJECT_MOD_<NAME> (it has {segment})")
            continue
        name = m.group(1)
        if oid in game or segment in seen or oid in seen:
            errors.append(f"{what}: an object of the game's, or a line already")
        clash = import_model.object_clash(name, [s[len("object_mod_"):] for s in seen if s.startswith("object_mod_")])
        if clash:
            errors.append(f"{what}: its globals would clash with {clash} in the ROM's one link: another name")
        seen |= {segment, oid}
        if FIRST_MOD_OBJECT + i > 0x7FFF:
            errors.append(f"{what}: its id 0x{FIRST_MOD_OBJECT + i:X} is past an object's s16")
        folder = mod / "src/objects" / segment
        # An object a generator of the mod's writes (its file says which in its first line, and check.sh's
        # check_generated lines check it: an object of a model built in Python, as the first boss's looks), or an
        # imported model's (its description, tools/models/<x>.py)
        generator = generated_by(folder / f"{segment}.c")
        model, why = (None, None) if generator else load_model(mod, name)
        # Or another description's second build target (its TARGETS: the same skeleton written again as an object,
        # tools/import_model.py --target)
        if model is None and not generator and not (mod / "tools/models" / f"{name}.py").exists():
            owner = import_model.target_owner(name, mod)
            if owner is not None:
                model, why = owner[0], None
                model.output = "object"
            # Or a rig's look (its Rig(looks=...) naming it: the look's limbs' lists, tools/import_model.py --look;
            # its skeleton and animations are its actor's overlay's)
            owner = None if model is not None else import_model.look_owner(name, mod)
            if owner is not None:
                model, why = owner[0], None
                model.output = "object"
        # Or a piece of another game's hole (src/mod_foreign.def's MOD_FOREIGN_OBJECT line naming it: tools/foreign.py
        # writes its file, uncompressed in the ROM layout; tools/check_foreign.py checks the rest)
        if (generator == "foreign.py") != (oid in foreign):
            errors.append(f"{what}: its file is tools/foreign.py's only when a line of src/mod_foreign.def makes it a "
                          f"piece of another game's hole (tools/kit.py new-foreign)")
        if generator:
            if not (mod / "tools" / generator).exists():
                errors.append(f"{what}: its file says it's tools/{generator}'s, which isn't there")
        elif model is None:
            errors.append(f"{what}: {why}")
        elif model.output != "object":
            errors.append(f"{what}: tools/models/{name}.py's output is {model.output!r}, not an object's")
        have = sorted(f.name for f in folder.iterdir()) if folder.is_dir() else []
        # A piece's hole may have the mod's own data beside it (its description's MODEL, a modelkit generator's:
        # <segment>_model.c and .h, linked after the hole; tools/check_foreign.py checks the rest)
        want = [f"{segment}.c", f"{segment}.h"] + ([f"{segment}_model.c", f"{segment}_model.h"] if oid in models
                                                   else [])
        if have != sorted(want):
            errors.append(f"{what}: src/objects/{segment}/ has {', '.join(have) or 'nothing'}, not "
                          f"{', '.join(want)} (tools/import_model.py {name}, and --header; a piece's: tools/kit.py "
                          "new-foreign)")
    for folder in sorted((mod / "src/objects").iterdir()) if (mod / "src/objects").is_dir() else []:
        if folder.name not in seen:
            errors.append(f"src/objects/{folder.name}: no line of src/mod_objects.def names it")
    spec = spec_segments(mod / "spec/mod_objects.inc")
    if [s[0] for s in spec] != [segment for segment, _ in lines] or any(s[2] != 6 for s in spec):
        errors.append("spec/mod_objects.inc doesn't have the lines' segments in order, each at segment 6: run "
                      "tools/import_model.py --spec")
    # Every model: its file the user's own and there, and what it goes into there
    gen_solid = (mod / "tools/gen_solid_pieces.py").read_text()
    scenes = "".join(f.read_text() for f in sorted((mod / "tools/scenes").glob("*.py"))) \
        if (mod / "tools/scenes").is_dir() else ""
    models = sorted((mod / "tools/models").glob("*.py")) if (mod / "tools/models").is_dir() else []
    for path in models:
        name = path.stem
        what = f"tools/models/{name}.py"
        model, why = load_model(mod, name)
        if model is None:
            errors.append(f"{what}: {why}")
            continue
        if model.source is None and model.skeleton is not None:
            pass  # A rig, built in Python (tools/animkit.py): no file of its own
        elif not model.source.startswith("assets/models/"):
            errors.append(f"{what}: its file {model.source} isn't in assets/models/ (the user's own files)")
        elif not (mod / model.source).exists():
            errors.append(f"{what}: its file {model.source} isn't there")
        else:
            # Every file it names (its MTL, textures, a glTF's buffers) is inside its own folder: the reader refuses
            # one through ../ or an absolute path, so an edited MTL or glTF can't reach outside the user's own files
            try:
                modelio.load(mod / model.source)
            except (ValueError, OSError) as e:
                errors.append(f"{what}: {e}")
        if model.output == "overlay" and model.actor:
            inc = mod / "src/overlays/actors" / f"ovl_{model.actor}" / f"{name}_model.inc.c"
            if not inc.exists():
                errors.append(f"{what}: {model.actor}'s model, but its file isn't there ({inc.relative_to(mod)}: "
                              f"tools/import_model.py {name})")
            header = inc.with_name(f"{name}_model.h")
            if model.skeleton is not None and not header.exists():
                errors.append(f"{what}: {model.actor}'s skeleton, but its header isn't there "
                              f"({header.relative_to(mod)}: tools/import_model.py --header {name})")
        for target in import_model.targets_of(model):
            if f"OBJECT_MOD_{target.upper()}" not in seen:
                errors.append(f"{what}: its second build target {target}, but no line of src/mod_objects.def is "
                              f"OBJECT_MOD_{target.upper()}")
        if model.output == "object" and f"OBJECT_MOD_{name.upper()}" not in seen:
            errors.append(f"{what}: an object's, but no line of src/mod_objects.def is OBJECT_MOD_{name.upper()}")
        elif model.output == "solid" and f'imported_shape("{name}")' not in gen_solid:
            errors.append(f"{what}: a solid piece's shape, but tools/gen_solid_pieces.py's SHAPES doesn't name it "
                          f"(\"{pascal(name)}\": imported_shape(\"{name}\"))")
        elif model.output == "room" and f'imported_room("{name}"' not in scenes:
            notes.append(f"{what}: a room's, but no scene's description uses it yet (imported_room(\"{name}\"))")
        elif model.output == "overlay" and not model.actor:
            notes.append(f"{what}: an actor's own model, but no actor draws it yet (tools/kit.py new-actor ... "
                         f"--{'skeleton' if model.skeleton is not None else 'model'} {name})")
    errors += lifted(mod, game_textures(decomp))
    return errors, notes, len(lines), len(models)


# A look lifted from the game's own (docs/adding-things.md, "A model"): a texture of an object of the game's, included
# into an array of the mod object's own from the decomp's build of the user's ROM, as the game's own object file
# includes it; never its bytes in the repository
LIFT = re.compile(r'#\s*include\s+"(assets/objects/[^"]+\.inc\.c)"')
LIFT_ARRAY = re.compile(r'^u64 (gMod\w+)\[\] = \{\n#include "(assets/objects/[^"]+\.inc\.c)"\n\};$', re.M)


def game_textures(decomp):
    """Every texture of the game's objects, by the path the build writes it at (assets/objects/<object>/<out
    name>.<format>.inc.c), from the decomp's XMLs"""
    import xml.etree.ElementTree as ET

    out = set()
    for xml in sorted((Path(decomp) / "assets/xml/objects").glob("*.xml")):
        try:
            root = ET.fromstring(xml.read_text(encoding="utf-8-sig"))
        except ET.ParseError:
            continue
        for f in root.iter("File"):
            folder = f.get("OutName") or f.get("Name")
            for tex in f.iter("Texture"):
                out.add(f"assets/objects/{folder}/{tex.get('OutName') or tex.get('Name')}."
                        f"{tex.get('Format', '').lower()}.inc.c")
    return out


def lifted_errors(where, text, textures, in_object):
    """A file's lifted includes: only in an object of the mod's own, each a texture of the game's the XMLs name, alone
    in a u64 array of the object's own name (gMod...)"""
    errors = []
    includes = LIFT.findall(text)
    if includes and not in_object:
        return [f"{where}: includes {includes[0]}: a texture of the game's is lifted only into an object of the mod's "
                "own (src/objects/), never an actor's or the code's file"]
    arrays = dict((inc, name) for name, inc in LIFT_ARRAY.findall(text))
    for inc in includes:
        if inc not in textures:
            errors.append(f"{where}: includes {inc}, which no object's XML (decomp/assets/xml/objects/) names as a "
                          "texture: only a texture or look-up table of the game's is lifted")
        elif inc not in arrays:
            errors.append(f"{where}: includes {inc} outside an array of its own, `u64 gMod<Name>...[] = {{` with the "
                          "include alone in it")
    return errors


def lifted(mod, textures):
    errors = []
    for f in sorted((mod / "src").rglob("*")):
        if not f.is_file():
            continue
        rel = f.relative_to(mod)
        if re.search(r"\.(ci4|ci8|i4|i8|ia4|ia8|ia16|rgba16|rgba32)\.inc\.c$", f.name):
            errors.append(f"{rel}: a texture's built file checked in: a look of the game's is included from the "
                          "decomp's build, never its bytes in the repository")
        elif f.suffix in (".c", ".h"):
            errors += lifted_errors(rel, f.read_text(errors="replace"), textures, rel.parts[:2] == ("src", "objects"))
    return errors


def selftest():
    """lifted_errors on files it makes up, and the stand-in the ROM-less check compiles (gen_stub_asset_headers.py)"""
    tex = "assets/objects/object_x/x_face.ci8.inc.c"
    good = f'u64 gModFaceTex[] = {{\n#include "{tex}"\n}};\n'
    cases = [
        (good, True, 0),
        (good, False, 1),                                                      # not in an object
        (good.replace("x_face", "x_nose"), True, 1),                           # no XML names it
        (f'u8 gModFaceTex[] = {{\n#include "{tex}"\n}};\n', True, 1),           # not a u64 array
        (f'u64 sFaceTex[] = {{\n#include "{tex}"\n}};\n', True, 1),             # not the object's own name
        (f'u64 gModFaceTex[] = {{\n0,\n#include "{tex}"\n}};\n', True, 1),     # not alone in it
        ('#include "assets/objects/object_x/object_x.h"\n', False, 0),        # a header: no lift
    ]
    failed = 0
    for i, (text, in_object, want) in enumerate(cases):
        got = lifted_errors("case", text, {tex}, in_object)
        if len(got) != want:
            print(f"selftest case {i}: {len(got)} error(s), not {want}: {got}", file=sys.stderr)
            failed += 1
    import gen_stub_asset_headers as stub  # noqa: E402

    with tempfile.TemporaryDirectory() as tmp:
        mod, out = Path(tmp) / "mod", Path(tmp) / "out"
        (mod / "src/objects/object_mod_x").mkdir(parents=True)
        (mod / "src/objects/object_mod_x/object_mod_x.c").write_text(good)
        import xml.etree.ElementTree as ET
        tex_elem = ET.fromstring('<Texture Name="gX" OutName="x_face" Format="ci8" Width="16" Height="32"/>')
        stub.lifted_textures({tex: tex_elem}, out, mod)
        words = (out / tex).read_text().count("0x0000000000000000")
        if words != 16 * 32 // 8:
            print(f"selftest: the stand-in has {words} words, not {16 * 32 // 8}", file=sys.stderr)
            failed += 1
    if failed:
        sys.exit(f"check_objects.py --selftest: {failed} case(s) failed")
    print(f"== the lifted-texture rule: {len(cases)} cases and the stand-in, as they should be")


# ---------------------------------------------------------------------------------------------------------------------
# The objects


class Elf:
    """An ELF32 big-endian file's sections, symbols and relocations, as much as these checks read"""

    def __init__(self, path):
        self.data = data = Path(path).read_bytes()
        shoff, = struct.unpack_from(">I", data, 0x20)
        shentsize, shnum, shstrndx = struct.unpack_from(">HHH", data, 0x2E)
        self.sections = []
        for i in range(shnum):
            name, kind, flags, addr, off, size, link, info, _, entsize = struct.unpack_from(
                ">IIIIIIIIII", data, shoff + i * shentsize)
            self.sections.append({"name": name, "type": kind, "flags": flags, "addr": addr, "off": off, "size": size,
                                  "link": link, "info": info})
        names = self.sections[shstrndx]
        for s in self.sections:
            s["name"] = self._string(names, s["name"])
        self.symbols = []
        for s in self.sections:
            if s["type"] == SHT_SYMTAB:
                strings = self.sections[s["link"]]
                for o in range(s["off"], s["off"] + s["size"], 16):
                    name, value, size, info, _, shndx = struct.unpack_from(">IIIBBH", data, o)
                    self.symbols.append({"name": self._string(strings, name), "value": value, "size": size,
                                         "bind": info >> 4, "shndx": shndx})

    def _string(self, section, offset):
        start = section["off"] + offset
        return self.data[start:self.data.index(b"\0", start)].decode()

    def loaded(self):
        return [s for s in self.sections if s["flags"] & SHF_ALLOC and s["type"] < SHT_LOPROC and s["size"]]

    def relocations(self, section_name):
        """[(offset, symbol name)] of the relocations of a section"""
        index = next((i for i, s in enumerate(self.sections) if s["name"] == section_name), None)
        out = []
        for s in self.sections:
            if s["type"] == SHT_REL and s["info"] == index:
                for o in range(s["off"], s["off"] + s["size"], 8):
                    offset, info = struct.unpack_from(">II", self.data, o)
                    out.append((offset, self.symbols[info >> 8]["name"]))
        return out

    def symbol(self, name):
        return next((s for s in self.symbols if s["name"] == name and s["shndx"]), None)


def find_object(folder, obj):
    path = Path(folder) / obj
    if path.exists():
        return path
    found = sorted(Path(folder).rglob(Path(obj).name))
    return found[0] if found else None


def foreign_segments(mod):
    """The segments of the objects that are holes for pieces of other games (src/mod_foreign.def's MOD_FOREIGN_OBJECT
    lines, through import_model.foreign_objects): {object_mod_<name>}"""
    return {"object_mod_" + oid[len("OBJECT_MOD_"):].lower() for oid in import_model.foreign_objects(mod)}


def check_objects(spec, folder, foreign=frozenset()):
    """foreign: the segments that are holes for pieces of other games (foreign_segments): only they may have nothing
    but their one symbol, the hole"""
    errors, defined, paths = [], {}, []
    for name, obj, number in spec_segments(spec, every=True):
        path = find_object(folder, obj)
        if path is None:
            errors.append(f"{obj}: not built")
            continue
        paths.append(path.resolve())
        prefix = "gMod" + pascal(name[len("object_mod_"):])
        elf = Elf(path)
        code = [s["name"] for s in elf.loaded() if s["flags"] & SHF_EXECINSTR and s["size"]]
        if code:
            errors.append(f"{obj}: has code ({', '.join(code)}): an object is data only, it starts nothing")
        # (The game's headers declare much it never names: only what its relocations name counts)
        undefined = sorted({name for section in elf.loaded() for _, name in elf.relocations(section["name"])
                            if (elf.symbol(name) is None and name)})
        if undefined:
            errors.append(f"{obj}: names what isn't its own ({', '.join(undefined[:6])}): an object reads nothing of the "
                          "game's or another file's")
        globals_ = [s["name"] for s in elf.symbols if s["bind"] == STB_GLOBAL and s["shndx"]]
        for g in globals_:
            if g in defined:
                errors.append(f"{obj}: defines {g}, which {defined[g]} defines too: the ROM's one link would fail "
                              "(another name for one of them)")
            defined[g] = obj
        strangers = [g for g in globals_ if not g.startswith(prefix)]
        if strangers:
            errors.append(f"{obj}: defines {', '.join(strangers[:6])}, not named after it ({prefix}...): two objects "
                          "would clash in the one ELF")
        if number != 6:
            errors.append(f"spec: {name} isn't linked at segment 6")
        # What an actor draws of it: a model's display list, or a skeleton's header (6.7); a generator's object (one of
        # The first boss's looks) has display lists of its own names, each after it
        entry = f"{prefix}DL" if f"{prefix}DL" in globals_ else f"{prefix}Skel"
        if entry not in globals_:
            entry = next((g for g in sorted(globals_) if g.endswith("DL")), entry)
        if entry not in globals_ and name in foreign and globals_ == [prefix] and not obj.endswith("_model.o"):
            # A piece of another game's hole (a MOD_FOREIGN_OBJECT line of src/mod_foreign.def names it; tools/foreign.py
            # writes its file, its one symbol the hole the patcher fills: what an actor draws of it is an offset of its
            # header, src/foreign/<name>.h; check() holds the file to its line)
            entry = prefix
        if entry not in globals_:
            errors.append(f"{obj}: has no {prefix}DL (a model's) or {prefix}Skel (a skeleton's), nor a display list "
                          f"of its own ({prefix}...DL)")
        if not errors:
            errors += link_alone(path, entry, globals_)
    # Nor with the rest of what's built beside them (object_mod_lamp's gModLampDL is an object lamp's list)
    for other in sorted(Path(folder).glob("*.o")):
        if other.resolve() in paths:
            continue
        for s in Elf(other).symbols:
            # (A common symbol, an uninitialised one, gives way to a definition: no clash)
            if s["bind"] == STB_GLOBAL and 0 < s["shndx"] < 0xFF00 and s["name"] in defined:
                errors.append(f"{defined[s['name']]}: defines {s['name']}, which {other.name} defines too: the ROM's "
                              "one link would fail (another name for the object)")
    return errors


def link_alone(path, entry, globals_):
    """The object linked on its own at 0x06000000: each of its globals inside it"""
    script = ("SECTIONS {\n    . = 0x06000000;\n    .data : { *(.data) *(.rodata) *(.rodata.*) *(.sdata) *(.bss) *(.sbss)"
              " *(COMMON) }\n    /DISCARD/ : { *(*) }\n}\n")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "object.ld").write_text(script)
        try:
            subprocess.run(["mips-linux-gnu-ld", "-T", str(tmp / "object.ld"), "--no-check-sections",
                            "--accept-unknown-input-arch", "-o", str(tmp / "out.elf"), str(path)],
                           check=True, capture_output=True, text=True)
        except FileNotFoundError as e:
            return [f"can't link {path.name} on its own: {e}"]
        except subprocess.CalledProcessError as e:
            return [f"{path.name} doesn't link on its own at segment 6:\n{e.stdout}{e.stderr}"]
        elf = Elf(tmp / "out.elf")
        data = next((s for s in elf.sections if s["name"] == ".data"), None)
        if data is None:
            return [f"{path.name}: linked, it has no data"]
        errors = []
        for name in globals_:
            sym = elf.symbol(name)
            if sym is None or not 0x06000000 <= sym["value"] < 0x06000000 + data["size"]:
                errors.append(f"{path.name}: {name} isn't inside the object at segment 6 once linked")
        if not errors:
            print(f"== {path.stem}: {data['size']} bytes, linked on its own at segment 6 ({entry} at "
                  f"0x{elf.symbol(entry)['value']:08X})")
        return errors


def empty_lines():
    """The ids of the object table's empty lines (src/mod_object_table.h's DEFINE_OBJECT_UNSET, after the mod's own
    objects): given their files as the game runs, such as the Zelda maker's for a project's own objects"""
    text = (Path(__file__).resolve().parent.parent / "src" / "mod_object_table.h").read_text()
    return re.findall(r"^DEFINE_OBJECT_UNSET\((\w+)\)", text, re.M)


def check_table(obj, defs):
    """The game's object table with the lines in it: each at its id, naming its segment"""
    lines, errors = read_lines(defs)
    elf = Elf(obj)
    table = elf.symbol("gObjectTable")
    if table is None:
        return [f"{obj}: no gObjectTable"]
    count = table["size"] // ROMFILE
    empty = empty_lines()
    if count != FIRST_MOD_OBJECT + len(lines) + len(empty):
        errors.append(f"gObjectTable has {count} entries, not the game's {FIRST_MOD_OBJECT} and the "
                      f"{len(lines)} line(s) of {defs}" + (f" and {len(empty)} empty one(s)" if empty else ""))
    names = dict(elf.relocations(".data"))
    for i, oid in enumerate(empty):
        at = table["value"] + (FIRST_MOD_OBJECT + len(lines) + i) * ROMFILE
        if at in names or at + 4 in names:
            errors.append(f"gObjectTable's entry of {oid} isn't empty (it names {names.get(at) or names.get(at + 4)})")
    for i, (segment, oid) in enumerate(lines):
        at = table["value"] + (FIRST_MOD_OBJECT + i) * ROMFILE
        if names.get(at) != f"_{segment}SegmentRomStart" or names.get(at + 4) != f"_{segment}SegmentRomEnd":
            errors.append(f"gObjectTable's entry 0x{FIRST_MOD_OBJECT + i:03X} isn't {segment}'s segment (it names "
                          f"{names.get(at)})")
    if not errors:
        print(f"== the game's object table: {count} entries, the mod's {len(lines)} at their ids from "
              f"0x{FIRST_MOD_OBJECT:03X}" + (f", and {len(empty)} empty after them" if empty else ""))
    return errors


def main():
    args = sys.argv[1:]
    if args[:1] == ["--selftest"]:
        selftest()
        return
    if args[:1] == ["--objects"]:
        foreign = foreign_segments(Path(args[args.index("--foreign") + 1])) if "--foreign" in args else frozenset()
        errors = check_objects(Path(args[1]), Path(args[2]), foreign)
        if "--table" in args:
            at = args.index("--table")
            errors += check_table(Path(args[at + 1]), Path(args[at + 2]))
        label = "the objects"
    elif len(args) == 2:
        errors, notes, count, models = check(Path(args[0]), Path(args[1]))
        label = "the objects' lists"
        for note in notes:
            print(f"note: {note}")
        if not errors:
            print(f"== {count} object(s) of the mod's own, {models} imported model(s)")
    else:
        sys.exit(__doc__)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        sys.exit(f"{len(errors)} error(s) in {label}")


if __name__ == "__main__":
    main()
