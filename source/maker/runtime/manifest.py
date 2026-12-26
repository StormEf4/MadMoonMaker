#!/usr/bin/env python3
"""
The runtime's manifest (maker/out/runtime.json): what makerkit and the maker's app need to know of one build of the
runtime, never a number by hand. The C expressions (each part's MANIFEST rows: record sizes, table ids, flag kinds, the
maker's scenes and their entrances, the place module's kinds) are compiled with IDO against the build's own decomp and
read back from the object, as the play test's layout is (tools/playtest/mm.py); the names (the actors, objects, scenes,
entrances and songs) are read from the decomp's tables by tools/scenekit.py, each actor's object from its profile; the
font's widths from the decomp's source (tools/textkit.py); the pool's place from the built ROM's runtime table. The
names a scene's C can use (scenekit.scene_names: what the scenes' binary backend, scenekit.scene_files, takes, so the
browser never reads a header) are read from the headers, each of their numbers checked against IDO's, and the
runtime's halls as the backend writes them with these names checked against the built ROM's files. The
memory meter's numbers (makerkit/meter.py) are the build's own: each actor's overlay (its size in RAM, from the build's
map) and instance (its profile's instanceSize, from the build's ELF), each object's size (the map's), and the room the
game has for a scene's own files and actors (the kit's memory model, tools/mod_memory.py, on the build's map, as
tools/check_memory.py reads it) and for its collision (z_bgcheck.c's sizes, read from the decomp's source). Where the
game's own scenes are in the plain ROM (game_scenes: each scene's file and its rooms' as rows of its file table, for
makerkit/gameroom.py, which reads the game's rooms from the maker's own ROM) is the decomp's own list of the ROM's files,
checked against the decomp's copy of your ROM: rows and names only, never a byte of it.

Usage: manifest.py SCRATCH ROM OUT.json   (SCRATCH: the runtime's copy, built; ROM: its out/*.z64)
"""

import importlib.util
import json
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

sys.path.insert(0, str(HERE / "parts"))
from core import SCENES  # noqa: E402 (the runtime's scenes: mod_maker.h's MOD_MAKER_SCENES)

INCLUDES = ["global.h", "libc64/os_malloc.h", "mod_maker.h", "mod_maker_id.h", "mod_place.h", "mod_boss.h",
            "mod_flags.h"]
# What the scene names' check includes besides (scenekit.SCENE_NAME_HEADERS' that global.h doesn't)
SCENE_NAME_INCLUDES = ["mod_solid.h", "mod_enemy.h"]

# The core's rows: (name, C expression)
CORE = [
    ("MOD_MAKER_MAGIC", "MOD_MAKER_MAGIC"), ("MOD_MAKER_FORMAT", "MOD_MAKER_FORMAT"),
    ("MOD_MAKER_BEGIN_GAME", "MOD_MAKER_BEGIN_GAME"), ("MOD_MAKER_BEGIN_HERE", "MOD_MAKER_BEGIN_HERE"),
    ("MOD_MAKER_BEGIN_TOWN", "MOD_MAKER_BEGIN_TOWN"),
    ("MOD_MAKER_RUNTIME_ID", "MOD_MAKER_RUNTIME_ID"), ("MOD_MAKER_SCENES", "MOD_MAKER_SCENES"),
    ("MOD_MAKER_SCENE_SLOTS", "MOD_MAKER_SCENE_SLOTS"), ("MOD_MAKER_SPAWNS", "MOD_MAKER_SPAWNS"), ("MOD_MAKER_TABLES", "MOD_MAKER_TABLES"),
    ("MOD_MAKER_SCENE_ON", "MOD_MAKER_SCENE_ON"),
    ("MOD_MAKER_ROOMS", "MOD_MAKER_ROOMS"), ("MOD_MAKER_FILE_ROWS", "MOD_MAKER_FILE_ROWS"),
    ("MOD_MAKER_TEXT_FIRST", "MOD_MAKER_TEXT_FIRST"), ("MOD_MAKER_TEXT_MAX", "MOD_MAKER_TEXT_MAX"),
    ("MOD_MAKER_FLAGS_KEEP", "MOD_MAKER_FLAGS_KEEP"), ("MOD_MAKER_FLAGS_CYCLE", "MOD_MAKER_FLAGS_CYCLE"),
    ("MOD_MAKER_SCENE_LINES", "MOD_MAKER_SCENE_LINES"), ("MOD_MAKER_OBJECTS", "MOD_MAKER_OBJECTS"),
    ("OBJECT_MAKER_0", "OBJECT_MAKER_0"), ("sizeof(ModMakerObjectRec)", "sizeof(ModMakerObjectRec)"),
    ("sizeof(ModMakerHeader)", "sizeof(ModMakerHeader)"), ("sizeof(ModMakerPlaceRec)", "sizeof(ModMakerPlaceRec)"),
    ("sizeof(ModMakerFlag)", "sizeof(ModMakerFlag)"),
] + [(f"MOD_MAKER_TABLE_{t}", f"MOD_MAKER_TABLE_{t}") for t in (
    "PLACES", "THINGS", "EVENTS", "DOORS", "PEOPLE", "TALKS", "HOURS", "SHOPS", "BOSSES", "CARDS", "BODIES", "CREATURES", "ITEMS", "BLOBS",
    "OBJECTS")] + \
    [(f"SCENE_MOD_MAKER_{n}", f"SCENE_MOD_MAKER_{n}") for n in range(SCENES)] + \
    [(f"ENTR_SCENE_MOD_MAKER_{n}", f"ENTR_SCENE_MOD_MAKER_{n}") for n in range(SCENES)] + \
    [(f"MOD_FLAG_{k}", f"MOD_FLAG_{k}") for k in ("NONE", "SWITCH", "CLEARED", "CHEST", "COLLECTIBLE", "SAVED")] + \
    [(f"MODPLACE_{k}", f"MODPLACE_{k}") for k in ("ADD", "SKIP", "REPLACE", "DOOR", "EXIT", "TRANSITION", "DROP",
                                                   "GROTTO", "EXIT_FIRST", "EXIT_MAX", "ALL_ROOMS", "WAY_BACK")] + \
    [(f"MODCOND_{k}", f"MODCOND_{k}") for k in ("VARIANTS", "ANY_LAYER")] + \
    [(k, k) for k in ("ROOM_TYPE_NORMAL", "ROOM_TYPE_DUNGEON", "ROOM_TYPE_INDOORS", "CAM_SET_NORMAL0",
                      "CAM_SET_DUNGEON0", "SCENE_DRAW_CFG_DEFAULT", "SCENE_DRAW_CFG_MAT_ANIM", "HALFDAYBIT_ALL")] + \
    [(k, k) for k in ("ACTOR_PLAYER", "ACTOR_EN_TEST4", "ACTOR_EN_DOOR", "ACTOR_DOOR_SHUTTER", "GAMEPLAY_KEEP",
                      "GAMEPLAY_FIELD_KEEP", "GAMEPLAY_DANGEON_KEEP")] + \
    [("offsetof(PlayState, msgCtx.font.msgBuf)", "offsetof(PlayState, msgCtx.font.msgBuf)"),
     ("offsetof(PlayState, msgCtx.decodedTextLen)", "offsetof(PlayState, msgCtx.decodedTextLen)"),
     ("sizeof(Actor)", "sizeof(Actor)"),
     ("PLAYER_DOORTYPE_SLIDING", "PLAYER_DOORTYPE_SLIDING"),
     ("sizeof(ArenaNode)", "sizeof(ArenaNode)"), ("offsetof(ActorProfile, instanceSize)",
                                                   "offsetof(ActorProfile, instanceSize)"),
     ("sizeof(StaticLookup)", "sizeof(StaticLookup)"), ("sizeof(SSNode)", "sizeof(SSNode)"),
     ("sizeof(CollisionPoly)", "sizeof(CollisionPoly)"), ("sizeof(Vec3s)", "sizeof(Vec3s)"),
     ("sizeof(CollisionContext)", "sizeof(CollisionContext)"), ("BGCHECK_SUBDIV_OVERLAP", "BGCHECK_SUBDIV_OVERLAP"),
     ("BGCHECK_SUBDIV_MIN", "BGCHECK_SUBDIV_MIN"),
     ("OBJECT_SLOTS", "sizeof(((ObjectContext*)0)->slots) / sizeof(ObjectEntry)"),
     ("gModMaker.on", "offsetof(ModMakerState, on)"),
     # The live block (mod_maker.h's ModMakerLive): its magic and size, and its place in gModMaker, from which
     # main() writes "&gModMaker.live", its address in RDRAM (the built ELF's gModMaker plus this)
     ("MOD_MAKER_LIVE_MAGIC", "MOD_MAKER_LIVE_MAGIC"), ("MOD_MAKER_LIVE_GAME_SCENE", "MOD_MAKER_LIVE_GAME_SCENE"),
     ("sizeof(ModMakerLive)", "sizeof(ModMakerLive)"), ("gModMaker.live", "offsetof(ModMakerState, live)"),
     # A test build's start in the pool's header (makerkit/pool.py writes it)
     ("offsetof(ModMakerHeader, testStart)", "offsetof(ModMakerHeader, testStart)")] + \
    [(f"ModMakerLive.{k}", f"offsetof(ModMakerLive, {k})") for k in (
        "magic", "frames", "sceneId", "room", "booted", "entrance", "makerScene", "health", "pos")] + \
    [  # What a test build's start gives (ModMaker_TestFile), for the play test's maker_start to read back
     ("EQUIP_VALUE_SHIELD_HERO", "EQUIP_VALUE_SHIELD_HERO"), ("CLOCK_TIME(8, 0)", "CLOCK_TIME(8, 0)"),
     # What a game that begins past the game's opening gives, and its progress kept (ModMaker_OnNewFile, _KeepProgress),
     # for maker_begin and maker_town
     ("offsetof(SaveContext, save.saveInfo.checksum)", "offsetof(SaveContext, save.saveInfo.checksum)"),
     ("SLOT_OCARINA", "SLOT_OCARINA"), ("SLOT_MASK_DEKU", "SLOT_MASK_DEKU"), ("ITEM_MASK_DEKU", "ITEM_MASK_DEKU"),
     ("QUEST_SONG_TIME", "QUEST_SONG_TIME"), ("QUEST_SONG_HEALING", "QUEST_SONG_HEALING")]

# check.sh's ido_cc (scripts/check.sh): the decomp's own flags
IDO_FLAGS = ["-c", "-G", "0", "-non_shared", "-Xcpluscomm", "-nostdinc", "-Wab,-r4300_mul", "-fullwarn", "-woff",
             "624,649,838,712,516,513,596,564,594,807,609,613", "-D_MIPS_SZLONG=32", "-DF3DEX_GBI_2", "-DF3DEX_GBI_PL",
             "-DGBI_DOWHILE", "-DMM_VERSION=N64_US", "-D_LANGUAGE_C", "-DNON_MATCHING", "-DAVOID_UB", "-mips2", "-EB",
             "-O2", "-Iinclude", "-Iinclude/libc", "-Isrc", "-Ibuild/n64-us", "-I.", "-Iextracted/n64-us",
             "-I.mod_stub_assets"]


def load_parts():
    sys.path.insert(0, str(HERE))
    import apply  # noqa: E402 (the parts' order)
    out = []
    for name in apply.PARTS:
        path = HERE / "parts" / f"{name}.py"
        if path.exists():
            spec = importlib.util.spec_from_file_location(f"maker_part_{name}", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            out.append((name, module))
    return out


def probe(scratch, rows, includes):
    """Each row's C expression's value, compiled with IDO against the copy's decomp (as u32s, in order)"""
    decomp = scratch / "decomp"
    src = decomp / "build/maker_manifest.c"
    obj = decomp / "build/maker_manifest.o"
    lines = ["/* Written by maker/runtime/manifest.py: the runtime's numbers, as its headers have them */"]
    lines += [f'#include "{h}"' for h in includes]
    lines += ["", "u32 gMakerManifest[] = {"] + [f"    (u32)({expr}), /* {name} */" for name, expr in rows] + ["};", ""]
    src.write_text("\n".join(lines))
    cc = decomp / "tools/ido_recomp/linux/7.1/cc"
    done = subprocess.run([str(cc)] + IDO_FLAGS + ["-o", str(obj), str(src)], cwd=decomp, capture_output=True,
                          text=True)
    if done.returncode != 0:
        sys.exit(f"manifest: the probe didn't compile:\n{done.stdout}\n{done.stderr}")
    sys.path.insert(0, str(scratch / "tools/playtest"))
    import mm  # noqa: E402 (its ELF reader)
    data = mm.Elf(str(obj)).section(".data")
    values = struct.unpack_from(f">{len(rows)}I", data, 0)
    return {name: v for (name, _), v in zip(rows, values)}


def memory(scratch, values):
    """The meter's numbers (makerkit/meter.py), from the build: {"actor_sizes": {ACTOR_X: [its overlay's bytes in RAM
    (0 for one in the code segment), its instance's]}, "object_sizes": {OBJECT_X: bytes}, "memory": {...}}"""
    import re
    decomp = scratch / "decomp"
    sys.path.insert(0, str(scratch / "tools"))
    import check_memory  # noqa: E402 (its map reader)
    import mod_memory  # noqa: E402 (the kit's memory model)
    import scenekit  # noqa: E402
    import mm  # noqa: E402 (its ELF reader)
    map_text = (decomp / "build/n64-us/mm-n64-us.map").read_text(errors="replace")
    symbols, _ = check_memory.read_map(map_text)

    def rom_size(segment):
        found = {m.group(2): int(m.group(1), 16)
                 for m in re.finditer(rf"0x([0-9a-fA-F]+)\s+_{segment}SegmentRom(Start|End) =", map_text)}
        if len(found) != 2:
            sys.exit(f"manifest: the build's map has no {segment}'s ROM start and end")
        return found["End"] - found["Start"]
    elf = mm.Elf(str(decomp / "build/n64-us/mm-n64-us.elf"))
    at = values["offsetof(ActorProfile, instanceSize)"]
    actors = {}
    for name, (_, file_name, overlay) in scenekit.actors(decomp).items():
        profile = elf.symbol_bytes(f"{file_name}_Profile", at + 4)
        instance = struct.unpack_from(">I", profile, at)[0] if profile else None
        actors[name] = [(check_memory.segment_size(symbols, f"ovl_{file_name}") or 0) if overlay else 0, instance]
    files = dict(scenekit.object_files(decomp))
    files.update({enum: "object_mod_" + enum[len("OBJECT_MOD_"):].lower()
                  for enum in scenekit.objects(decomp, mod=True) if enum.startswith("OBJECT_MOD_")})
    objects = {enum: check_memory.segment_size(symbols, name) for enum, name in files.items()
               if check_memory.segment_size(symbols, name) is not None}
    system_heap = mod_memory.FRAMEBUFFERS - symbols["_buffersSegmentEnd"]
    kaleido = max(check_memory.segment_size(symbols, "ovl_kaleido_scope") or 0,
                  check_memory.segment_size(symbols, "ovl_player_actor") or 0)
    # The collision's sizes for a scene of no special list (BgCheck_Allocate's else: the larger of each), read from
    # the decomp's source: its budget and the dynamic collision's lists, and the static lookup's subdivisions
    bg = (decomp / "src/code/z_bgcheck.c").read_text()

    def most(field):
        found = [int(v, 0) for v in re.findall(rf"colCtx->{field} = (0x[0-9A-Fa-f]+|\d+);", bg)]
        if not found:
            sys.exit(f"manifest: z_bgcheck.c sets no colCtx->{field} (has BgCheck_Allocate changed?)")
        return max(found)
    return {
        "actor_sizes": actors,
        "object_sizes": objects,
        "memory": {
            "system_heap": system_heap, "kaleido_area": kaleido,
            "left_for_scene": mod_memory.left_for_scene(system_heap, kaleido),
            "object_space": mod_memory.OBJECT_SPACE,
            # Interface_Init's parameterSegment (z_parameter.c), taken from play's arena in every scene
            "parameter_static": rom_size("parameter_static"),
            "collision_mem": most("memSize"), "dyna_nodes": most("dyna.polyNodesMax"),
            "dyna_polys": most("dyna.polyListMax"), "dyna_verts": most("dyna.vtxListMax"),
            "subdivisions": [most("subdivAmount.x"), most("subdivAmount.y"), most("subdivAmount.z")],
        },
    }


def game_scenes(decomp):
    """({SCENE_X: {"file": its scene file's row in the plain ROM's file table, "rooms": [each of its room files' rows],
    "entrances": [the entrance scenes that lead into it, ENTR_SCENE_ names without the prefix]}} of every scene of the
    game's, the number of rows the plain ROM's file table has): what makerkit/gameroom.py needs to read the game's rooms
    from the maker's own ROM. The rows are the decomp's own list of the ROM's files in their order
    (baseroms/n64-us/segments.csv), checked against the decomp's copy of your ROM (baseroms/n64-us/baserom.z64) by
    gameroom's own reader: its table's length, and every scene's room list (gameroom.check_rows). Rows and names only"""
    import scenekit  # noqa: E402
    sys.path.insert(0, str(decomp.parent / "maker"))
    from makerkit import gameroom  # noqa: E402

    lines = (decomp / "baseroms/n64-us/segments.csv").read_text().splitlines()[1:]
    names = [line.split(",")[0].strip() for line in lines if line.strip()]
    row = {name: i for i, name in enumerate(names)}
    values = scenekit.entrance_scenes(decomp)
    files = scenekit.entrance_spawns(decomp)
    entrances = {}
    for name, value in sorted(values.items(), key=lambda kv: kv[1]):
        if value in files:
            entrances.setdefault(files[value][0], []).append(name)
    out = {}
    for scene, (_, file) in scenekit.scenes(decomp).items():
        if file not in row:
            sys.exit(f"manifest: {scene}'s file {file} isn't in the decomp's list of the ROM's files (segments.csv)")
        rooms = []
        while f"{file}_room_{len(rooms):02}" in row:
            rooms.append(row[f"{file}_room_{len(rooms):02}"])
        out[scene] = {"file": row[file], "rooms": rooms, "entrances": entrances.get(file, [])}
    errors = gameroom.check_rows((decomp / "baseroms/n64-us/baserom.z64").read_bytes(), out, len(names))
    if errors:
        sys.exit("manifest: the game's scenes aren't where the decomp's list says in your ROM: " + "; ".join(errors))
    return out, len(names)


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    scratch, rom_path, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]), Path(sys.argv[3])
    decomp = scratch / "decomp"
    sys.path.insert(0, str(scratch / "tools"))
    import scenekit  # noqa: E402
    import textkit  # noqa: E402

    parts = load_parts()
    rows, includes = list(CORE), list(INCLUDES)
    for name, part in parts:
        includes += [h for h in getattr(part, "MANIFEST_INCLUDES", []) if h not in includes]
        rows += list(getattr(part, "MANIFEST", []))
    values = probe(scratch, rows, includes)
    # The live block's address in RDRAM, for a reader of the game's memory (the editor's emulator, the smoke test)
    sys.path.insert(0, str(scratch / "tools/playtest"))
    import mm  # noqa: E402 (its ELF reader)
    elf = mm.Elf(str(decomp / "build/n64-us/mm-n64-us.elf"))
    values["&gModMaker.live"] = elf.addr("gModMaker") + values["gModMaker.live"]
    rom = rom_path.read_bytes()
    at = rom.find(b"MKRUNTIM")
    if at < 0:
        sys.exit(f"manifest: {rom_path} has no runtime table (MKRUNTIM)")
    fmt, runtime, pool_vrom = struct.unpack_from(">III", rom, at + 8)
    if runtime != values["MOD_MAKER_RUNTIME_ID"]:
        sys.exit(f"manifest: the ROM is runtime 0x{runtime:08X}, the copy's headers 0x{values['MOD_MAKER_RUNTIME_ID']:08X}")
    actors = {name: i for name, (i, _, _) in scenekit.actors(decomp).items()}
    # (a project's creatures of Ocarina of Time's, empty rows past the kit's: parts/ocarina.py)
    actors.update({f"ACTOR_MAKER_OCARINA_{n}": values["ACTOR_MAKER_OCARINA_0"] + n
                   for n in range(values["MOD_MAKER_OCARINA_SLOTS"])})
    objects = scenekit.objects(decomp, mod=True)
    # (a project's own, empty lines past the kit's: parts/core.py)
    objects.update({f"OBJECT_MAKER_{n}": values["OBJECT_MAKER_0"] + n for n in range(values["MOD_MAKER_OBJECTS"])})
    actor_objects = {}
    for name, (i, file_name, overlay) in scenekit.actors(decomp).items():
        try:
            obj = scenekit.profile_object(decomp, name)
        except Exception:  # noqa: BLE001 (an actor whose profile can't be read: none named)
            obj = None
        if obj and obj in objects:
            actor_objects[name] = obj
    scenes = {name: i for name, (i, _) in scenekit.scenes(decomp, mod=True).items()}
    sequences = {name: i for i, name in scenekit.sequence_names(decomp).items()}
    # The scenes' binary backend's names, each number the headers' as IDO reads them (a macro is the headers' text)
    scene_names = scenekit.scene_names(decomp)
    scene_names.update({k: v for names in (actors, objects) for k, v in names.items()
                        if k.startswith(("OBJECT_MAKER_", "ACTOR_MAKER_OCARINA_"))})
    numbers = [(name, name) for name, v in scene_names.items() if isinstance(v, int)]
    read = probe(scratch, numbers, includes + [h for h in SCENE_NAME_INCLUDES if h not in includes])
    wrong = [f"{name} ({scene_names[name]}, IDO's {read[name]})" for name, _ in numbers
             if read[name] != scene_names[name] & 0xFFFFFFFF]
    if wrong:
        sys.exit(f"manifest: scenekit.scene_names' parse isn't the headers' for {', '.join(wrong)}")
    # ... and the runtime's halls as the backend writes them with these names (through JSON, as the browser has them)
    # are the build's own files (tools/check_scene_binary.py --build: "equal", never a byte of them printed)
    import check_scene_binary  # noqa: E402
    errors = check_scene_binary.build(decomp, scratch / "tools/scenes", json.loads(json.dumps(scene_names)))
    if errors:
        sys.exit("manifest: the scenes' binary backend: " + "; ".join(errors))
    manifest = {
        "format": 2,
        "id": f"0x{runtime:08X}",
        "parts": [name for name, _ in parts],
        "pool_vrom": pool_vrom,
        "values": values,
        "actors": actors,
        "objects": objects,
        "actor_objects": actor_objects,
        "scenes": scenes,
        "entrance_scenes": scenekit.entrance_scenes(decomp),
        "sequences": sequences,
        "font_widths": textkit.widths(decomp),
        "box_line_max": {str(k): v for k, v in textkit.BOX_LINE_MAX.items()},
        "scene_names": scene_names,
    }
    manifest["game_scenes"], manifest["game_files"] = game_scenes(decomp)
    manifest.update(memory(scratch, values))
    # A part's own sections (the cutscenes' animation library: its names, the build's addresses, the decomp's lengths)
    for name, part in parts:
        if hasattr(part, "manifest_sections"):
            manifest.update(part.manifest_sections(decomp, elf))
    # The tables' parse checked against the headers wherever a row names an actor, an object or a scene
    for name, v in values.items():
        for table in (actors, objects, scenes):
            if name in table and table[name] != v:
                sys.exit(f"manifest: {name}: the tables' parse {table[name]} isn't the headers' {v}")
    for n in range(values["MOD_MAKER_SCENES"]):
        if scenes.get(f"SCENE_MOD_MAKER_{n}") != values[f"SCENE_MOD_MAKER_{n}"]:
            sys.exit(f"manifest: SCENE_MOD_MAKER_{n}: the scene table's parse {scenes.get(f'SCENE_MOD_MAKER_{n}')} "
                     f"isn't the headers' {values[f'SCENE_MOD_MAKER_{n}']}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    print(f"manifest: runtime 0x{runtime:08X}, {len(values)} numbers, {len(actors)} actors, {len(objects)} objects, "
          f"{len(scenes)} scenes, {len(scene_names)} scene names ({len(numbers)} numbers IDO's): {out}")


if __name__ == "__main__":
    main()
