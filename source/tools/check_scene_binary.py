#!/usr/bin/env python3
"""
The scenes' binary backend (tools/binkit.py, scenekit.scene_files) held to the build: every scene's files as the
backend writes them must be byte for byte what IDO 7.1 makes of the same C, linked at segment 2 and 3 as the spec
links them (the decomp's mkldscript and ld), the room list's ROM places the link's. scripts/check.sh runs it with no
ROM on the template's scenes (tools/kit.py templates), the trial's three (tools/kit.py trial: its hall, and
tools/trial/'s dungeon and field), the Zelda maker runtime's four stand-in halls (new-scene's template with
maker/runtime/parts/core.py's spawns) and the test scene that has every part (tools/test_binkit.py, lit by the day
outdoors and with its light baked in indoors). The maker's runtime build (maker/runtime/manifest.py) runs --build on
its halls with its manifest's names.

  --write OUT DECOMP        the halls' and the test scene's descriptions, C files and spec into OUT (their C files'
                            paths printed, for check.sh to compile with its ido_cc)
  --compare SPEC OBJ DECOMP DESCRIPTIONS [OBJ...] [--names NAMES]
                            the spec's scenes, their objects in OBJ (check.sh's; then the other folders given), linked
                            on their own by DECOMP's tools, against the backend's bytes from their descriptions with
                            DECOMP's names (scenekit.scene_names), or those of the decomp NAMES (the trial's clone,
                            which has the trial's names but no built tools)
  --gbi DECOMP              binkit.GBI's macros against the decomp's include/PR/gbi.h and mbi.h, as the build reads
                            them
  --build DECOMP DESCRIPTIONS
                            a built ROM's files (DECOMP/build/n64-us/mm-n64-us.z64, uncompressed, its places from the
                            ELF) against the backend's: "equal", or the first offset that isn't, for each (never a
                            byte of them printed)

Usage: check_scene_binary.py (--write OUT DECOMP | --compare SPEC OBJ DECOMP DESCRIPTIONS [OBJ...] [--names NAMES]
       | --gbi DECOMP |
       --build DECOMP DESCRIPTIONS)
"""

import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import binkit  # noqa: E402
import check_scenes  # noqa: E402 (its ELF reader and the spec's segments)
import scenekit  # noqa: E402

MOD = HERE.parent
HALLS = 4  # The Zelda maker runtime's (maker/runtime/parts/core.py's SCENES)
TEST = (("mod_bin_lit", "True"), ("mod_bin_baked", "False"))


def _maker_core():
    import importlib.util  # noqa: E402

    spec = importlib.util.spec_from_file_location("maker_core", MOD / "maker/runtime/parts/core.py")
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    return core


def write(out, decomp):
    """The halls' and the test scene's descriptions, files and spec into `out`; their C files' paths printed"""
    out = Path(out)
    (out / "descriptions").mkdir(parents=True, exist_ok=True)
    core = _maker_core()
    texts = {}
    template = (HERE / "templates/scene.py.in").read_text()
    for n in range(HALLS):
        # (as new-scene --rooms 1 --dungeon writes it, then core.py's edit: its spawns)
        name = f"mod_maker_{n}"
        text = template
        for key, value in (("NAME", name), ("ABOUT", "the Zelda maker's stand-in hall"), ("ROOMS", "1"),
                           ("KIND", "ROOM_TYPE_DUNGEON"), ("JOIN", "shutter"), ("OUTDOOR", "False"),
                           ("REGION", "None")):
            text = text.replace(f"@{key}@", value)
        if text.count(core.SPAWNS_OLD) != 1:
            sys.exit(f"check_scene_binary: the template's spawns aren't maker/runtime/parts/core.py's SPAWNS_OLD")
        texts[name] = text.replace(core.SPAWNS_OLD, core.SPAWNS_NEW)
    for name, outdoor in TEST:
        texts[name] = (f'"""tools/test_binkit.py\'s scene (outdoor={outdoor})"""\n\nimport test_binkit\n\n\n'
                       f"def scene():\n    return test_binkit.scene(outdoor={outdoor})\n")
    scenes, files = {}, []
    for name, text in texts.items():
        path = out / "descriptions" / f"{name}.py"
        path.write_text(text)
        scenes[name] = scene = scenekit.load_description(path)
        folder = out / "src/scenes" / name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.c").write_text(scenekit.scene_c(name, scene))
        files.append(folder / f"{name}.c")
        for i in range(len(scene.rooms)):
            (folder / f"{name}_room_{i:02}.c").write_text(scenekit.room_c(name, scene, i))
            files.append(folder / f"{name}_room_{i:02}.c")
    (out / "mod_scenes.inc").write_text(scenekit.spec_inc([{"name": name} for name in scenes], scenes))
    print("\n".join(str(f) for f in files))


def link(spec, segments, objects, decomp, tmp):
    """The spec's segments linked on their own as the build links them (check_scenes.link's way): the ELF"""
    text = Path(spec).read_text()
    for name, obj, _ in segments:
        text = text.replace(f'"$(BUILD_DIR)/{obj}"', f'"{objects[name]}"')
    (tmp / "spec.c").write_text(text)
    (tmp / "spec").write_text(subprocess.run(["gcc", "-E", "-P", "-xc", str(tmp / "spec.c")], check=True,
                                             capture_output=True, text=True).stdout)
    subprocess.run([str(Path(decomp) / "tools/buildtools/mkldscript"), str(tmp / "spec"), str(tmp / "ld")], check=True,
                   capture_output=True, text=True)
    subprocess.run(["mips-linux-gnu-ld", "-T", str(tmp / "ld"), "--no-check-sections", "--accept-unknown-input-arch",
                    "-o", str(tmp / "out.elf")], check=True, capture_output=True, text=True)
    return check_scenes.Elf(tmp / "out.elf")


def first_difference(a, b):
    """Where two byte strings first differ (None when they're equal)"""
    for i in range(min(len(a), len(b))):
        if a[i] != b[i]:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


def _symbol_at(obj, off):
    """The symbol of an object's .data that holds `off` (for an error)"""
    elf = check_scenes.Elf(obj)
    data = next((i for i, s in enumerate(elf.sections) if s["name"] == ".data"), None)
    best = None
    for s in elf.symbols:
        if s["shndx"] == data and s["name"] and s["value"] <= off and (best is None or s["value"] > best["value"]):
            best = s
    return f"{best['name']} + 0x{off - best['value']:X}" if best else "?"


def compare(spec, folder, decomp, descriptions, *others, names_from=None):
    if not Path(spec).exists():
        return []
    segments = check_scenes.spec_segments(spec)
    if not segments:
        return []
    objects = {name: next((p for p in (check_scenes.find_object(f, obj) for f in (folder, *others)) if p), None)
               for name, obj, _ in segments}
    missing = [obj for name, obj, _ in segments if objects[name] is None]
    if missing:
        return [f"not built: {', '.join(missing)}"]
    errors = []
    names = scenekit.scene_names(names_from or decomp)
    asm = binkit.Assembler(names)
    with tempfile.TemporaryDirectory() as tmp:
        elf = link(spec, segments, objects, decomp, Path(tmp))
        rom = {}
        for name, _, _ in segments:
            start, end = elf.symbol(f"_{name}SegmentRomStart"), elf.symbol(f"_{name}SegmentRomEnd")
            rom[name] = (start["value"], end["value"])
        for name, _, number in segments:
            if number != 2:
                continue
            path = Path(descriptions) / f"{name}.py"
            scene = scenekit.load_description(path)
            if getattr(scene, "foreign", False):
                print(f"== binary: {name}: a scene of another game's pieces (C only)")
                continue
            rooms = [f"{name}_room_{i:02}" for i in range(len(scene.rooms))]
            t = time.perf_counter()
            try:
                made, made_rooms = scenekit.scene_files(scene, asm, [rom[r] for r in rooms], name=name)
            except binkit.BinError as e:
                errors.append(f"{name}: the backend refuses its C: {e}")
                continue
            took = time.perf_counter() - t
            sizes = []
            for seg, mine in [(name, made)] + list(zip(rooms, made_rooms)):
                start, end = rom[seg]
                built = elf.section_bytes(f"..{seg}", (2 if seg == name else 3) << 24, end - start)
                at = first_difference(mine, built)
                if at is not None:
                    where = _symbol_at(objects[seg], at) if at < len(built) else "its end"
                    errors.append(f"{seg}: the backend's {len(mine)} bytes and IDO's {len(built)} differ first at "
                                  f"0x{at:X} ({where})")
                sizes.append(str(len(mine)))
            print(f"== binary: {name}: equal to IDO's, {' + '.join(sizes)} bytes ({took:.2f} s)")
    return errors


def gbi(decomp):
    """binkit.GBI's macros against the decomp's, as the build reads them (-D F3DEX_GBI_2 F3DEX_GBI_PL GBI_DOWHILE)"""
    macros = {}
    read = {}
    for header, defined in (("mbi.h", scenekit.SCENE_NAME_DEFINES), ("gbi.h", ())):
        got, _ = binkit.read_header((Path(decomp) / "include/PR" / header).read_text(errors="replace"), defined, macros)
        read.update(got)
    errors = []
    for name, (params, body) in binkit._gbi_macros().items():
        if read.get(name) != (params, body):
            errors.append(f"binkit.GBI's {name} isn't the decomp's include/PR/gbi.h's: "
                          f"{'none there' if name not in read else ' '.join(read[name][1])}")
    print(f"== binary: binkit.GBI's {len(binkit._gbi_macros())} macros are the decomp's")
    return errors


def build(decomp, descriptions, names=None):
    """A built ROM's scene files against the backend's (with `names`, or the decomp's): prints "equal" or the first
    offset that differs, each. The Zelda maker's runtime build runs it with its manifest's names"""
    decomp = Path(decomp)
    nm = subprocess.run(["mips-linux-gnu-nm", str(decomp / "build/n64-us/mm-n64-us.elf")], check=True,
                        capture_output=True, text=True).stdout
    rom_at = {m.group(2) + m.group(3): int(m.group(1), 16)
              for m in re.finditer(r"^([0-9a-f]+) \w _(\w+)SegmentRom(Start|End)$", nm, re.M)}
    errors = []
    asm = binkit.Assembler(names if names is not None else scenekit.scene_names(decomp))
    with open(decomp / "build/n64-us/mm-n64-us.z64", "rb") as f:
        rom = f.read()
    for path in sorted(Path(descriptions).glob("*.py")):
        name = path.stem
        if name + "Start" not in rom_at:
            continue
        scene = scenekit.load_description(path)
        if getattr(scene, "foreign", False):
            continue
        rooms = [f"{name}_room_{i:02}" for i in range(len(scene.rooms))]
        places = {seg: (rom_at[seg + "Start"], rom_at[seg + "End"]) for seg in [name] + rooms}
        made, made_rooms = scenekit.scene_files(scene, asm, [places[r] for r in rooms], name=name)
        for seg, mine in [(name, made)] + list(zip(rooms, made_rooms)):
            start, end = places[seg]
            at = first_difference(mine, rom[start:end])
            print(f"{seg}: " + ("equal" if at is None else f"differs first at 0x{at:X}"))
            if at is not None:
                errors.append(f"{seg}: the built ROM's file differs from the backend's")
    return errors


def main():
    args = sys.argv[1:]
    if args[:1] == ["--write"] and len(args) == 3:
        write(args[1], args[2])
        return
    names_from = None
    if args[:1] == ["--compare"] and args[-2:-1] == ["--names"]:
        names_from, args = args[-1], args[:-2]
    if args[:1] == ["--compare"] and len(args) >= 5:
        errors = compare(*args[1:], names_from=names_from)
    elif args[:1] == ["--gbi"] and len(args) == 2:
        errors = gbi(args[1])
    elif args[:1] == ["--build"] and len(args) == 3:
        errors = build(*args[1:])
    else:
        sys.exit(__doc__)
    if errors:
        print("\n".join(f"error: {e}" for e in errors), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
