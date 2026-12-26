#!/usr/bin/env python3
"""
The mod's own scenes (src/mod_scenes.def; docs/how-it-works.md, "Scenes of the mod's own"): every line makes sense,
where the compiler can't see it (check.sh never links the ROM).

Lists (check_scenes.py <mod dir> <decomp dir>):
- each line is DEFINE_MOD_SCENE(mod_<x>, SCENE_MOD_<X>, title, draw config, restrictions, cycle flags), its name and
  its ids not the game's, and the lines fit: seven scenes at most (the save keeps flags for 120 scene ids; the game's
  end at 0x70) and their entrance scenes within an entrance's 7 bits;
- its title is 0 or a MOD_SCENE_TEXT_*_TITLE of src/mod_scene_titles.h (tools/check_mod.py checks that it names a
  message);
- its description, tools/scenes/<name>.py, is there and the generator takes it (Scene.check: rooms, spawns, exits,
  every polygon's exit, camera and light within the scene's, no spawn on an exit's floor, its collision within what
  the game's static collision has room for), and its files are there, src/scenes/<name>/ with its scene file and one
  per room and nothing else, with the clock (En_Test4) in every room's actor list, a dungeon's too, so none is empty
  (scenekit.room_actors; each file's content is scripts/check.sh's check_generated line's: tools/gen_scenes.py writes
  it);
- nothing in src/scenes/ or tools/scenes/ that no line names;
- every exit is WAY_BACK (0xFFFF) or an ENTRANCE(scene, spawn) of a spawn its scene has (the game's or the mod's);
- a GROTTO line leads only into a scene whose exit is the way back (Link comes back out of the hole by it);
- a scene whose exit is the way back is entered only through a door that marks it: every place line leading into it
  (sPlaceLines, src/code/z_mod_place.c) is a DOOR with MODPLACE_WAY_BACK, or a threshold's EXIT with it (a new exit,
  MODPLACE_NEW_EXIT: check_places.py) or a GROTTO (its hole marks it), never another EXIT (the respawn data the way back reads would be another's), and another scene of the mod's leading into it has the way back as a way out too (the
  respawn data holds through the mod's own scenes: only those doors and a grotto write it), and neither a room of it
  nor a place line puts a grotto (Door_Ana, but its scene-exit kind) or an owl statue in it (scenekit.RESPAWN_WRITERS:
  the grotto writes the respawn data, an owl save keeps none);
- its rooms and the ways between them (Scene.check): each way's kind one the kit has, its rooms two of the scene's, the
  floor either side of it its own room's and not an exit (but beyond a door out of the scene), at most the game's 48,
  every room reached from a spawn's through them, every polygon's camera one of the rooms' (a camera a room), its
  water boxes' rooms the scene's; a door's and a shutter's doorway cut in its rooms' walls on its plane at its model's
  size (scenekit.DOORWAYS: no face of theirs inside it, and one 4 units beyond each side and above it);
- no walls back to back in its collision (every room's and the ways' in one mesh, as the generator writes it): two
  wall polygons facing opposite ways, overlapping on their plane and each behind the other closer than Link's push
  (scenekit.LINK_PUSH: the largest wall radius of his forms, the Fierce Deity's 27, and his fastest run's cap, 10 a
  frame; or within 2 of one plane facing each other) fail with their rooms and where: the game pushes him off a wall
  within his radius from either side, so he'd be pushed through (walls_back_to_back). A way's own plane is the
  generator's to stand apart (scenekit.Scene.stood, WAY_WALL); two rooms' walls with no way between them are the
  description's; and no wall it stood off a way's plane left open at an end, where the room's own faces don't close it
  (a slot into the hollow wall: scenekit.Scene.way_wall_errors);
- an enemy's params in a room's actors (a Place's MODENEMY_PARAMS) checked as a place line's are
  (check_places.enemy_params: one of the game's drop tables, a switch flag or a place flag by its row, the kit's
  names for how it stays dead): the macro masks what doesn't fit, unseen;
- each room's actors' objects in its list, but the keeps' (an actor whose object isn't loaded never appears), and its
  objects within the scene's object space and its slots, one left for the boss kit (room_object_errors);
- its region one of the game's (scenekit.REGIONS, the decomp's RegionId), its sky a sky config, its animated materials
  (Scroll, Pulse) at most the six segments they set, each one's texture, colours and speed what the game takes, and
  its line's draw config SCENE_DRAW_CFG_MAT_ANIM when it has any (the game runs them only then); its still textures
  (Tiled) each one of texkit's, its colour plain, its faces' texture coordinates within what the game draws.

The game's tables with scenes of the mod's in them (check_scenes.py --tables <z_scene_table.c preprocessed> <list>:
check.sh's stand-in list, tools/kit.py templates): each scene's line is in SceneId, gSceneTable (naming its segment),
EntranceSceneId and sSceneEntranceTable (naming its spawns) at its id, the list's place after the game's; and with
z_inventory.c preprocessed and the descriptions' folder, each scene with a region in that region's row of
gSceneIdsPerRegion (before its end, 0xFFFF) and in no other, every row as long as the most of them in one region needs.

Objects (check_scenes.py --objects <spec> <object dir> <decomp dir>), the IDO objects check.sh built:
- each scene and room file's only loaded section is .data, its header (<name>Header) at its offset 0 (the game runs it
  from the file's first byte);
- each scene's header, linked, read as the game runs it: its collision has a camera list, its spawns are in its rooms,
  its ways between rooms (the transition actor list) join two of its rooms, and every room is joined to a spawn's; its
  sky is none or the game's one, its light through the day has the game's 20 settings, and its animated materials'
  list ends (a negative segment) within its file, each entry's segment 8 to 0xD, its kind a scroll or a colour's; its
  path list, read as tools/kit.py room reads a scene's (scenekit.path_list: the list has no length), has every path it
  was written with, each pointing at its points and as long as they are, and a scene with paths has the list;
- each room's header, linked, read as the game runs it: an actor list, inside its file, with an entry, the clock
  (ACTOR_EN_TEST4) first (the list's command zeroes the half-day, and only the game's pass over a list with an entry
  gives it back: in a room with an empty one a loading hall kills itself and a wooden door reads shut);
- every segment a file names (its rooms' ROM_FILE) is a segment of the spec's, by the same name;
- and they link: the spec's segments, made into a linker script as the build makes it (the decomp's mkldscript) and
  linked on their own, put each header at its segment's start (0x02000000, 0x03000000) and each scene's room list on
  its rooms' ROM addresses.

Usage: check_scenes.py <mod dir> <decomp dir> | --tables <file.i> <list> [<z_inventory.i> <descriptions dir>]
       | --objects <spec> <object dir> <decomp dir> [<another object dir>...]
"""

import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import scenekit

# The ELF sections a file of the game's loads (check_sizes.py's)
SHF_WRITE, SHF_ALLOC, SHF_EXECINSTR = 1, 2, 4
SHT_SYMTAB, SHT_REL, SHT_NOBITS, SHT_LOPROC = 2, 9, 8, 0x70000000
SEGMENT_SYMBOL = re.compile(r"_(\w+)SegmentRom(Start|End)")
# The scene commands these checks read besides scenekit's (include/z64scene.h's SceneCommandTypeID)
CMD_ENV_LIGHT_SETTINGS, CMD_SKYBOX_SETTINGS, CMD_ANIMATED_MATERIAL_LIST = 0x0F, 0x11, 0x1A


def check(mod, decomp):
    errors, notes = [], []
    try:
        lines = scenekit.mod_scene_lines(mod / scenekit.MOD_SCENES)
    except ValueError as e:
        return [str(e)], notes, 0
    vanilla_scenes = scenekit.scenes(decomp)
    vanilla_files = {f for _, f in vanilla_scenes.values()}
    vanilla_entr = {k for k, v in scenekit.entrance_scenes(decomp).items() if v < scenekit.FIRST_MOD_ENTRANCE_SCENE}
    entr = scenekit.entrance_scenes(decomp)
    titles = set(re.findall(r"^#define (MOD_SCENE_TEXT_\w+_TITLE) 0x3[Ee][0-9A-Fa-f]{2}\b",
                            (mod / "src/mod_scene_titles.h").read_text(), re.M))
    regions = re.findall(r"/\*\s*0x[0-9A-Fa-f]+\s*\*/\s*(REGION_\w+),", (decomp / "include/z64scene.h").read_text())
    if [r for r in regions if r != "REGION_MAX"] != list(scenekit.REGIONS):
        errors.append("scenekit.REGIONS isn't the decomp's RegionId (include/z64scene.h): "
                      f"{', '.join(r for r in regions if r != 'REGION_MAX')}")
    # The game's scenes' exit surface types, with the user's ROM extracted: the seal's EXITS_MAX holds the most of them
    seal_exits = scenekit.seal_exits_max(mod)
    base = scenekit.baserom(decomp)
    if base is None:
        notes.append("the boss kit's seal (EXITS_MAX) not checked against the game's scenes' exits: no extracted ROM")
    else:
        most = max(((scenekit.exit_types(scenekit.read_scene(base, f)["collision"]), s)
                    for s, (_, f) in vanilla_scenes.items() if (base / f).exists()), default=(0, None))
        if most[0] > seal_exits:
            errors.append(f"{most[1]}'s floors' exits are {most[0]} surface types, more than the boss kit's seal can "
                          f"clear (MODBOSS_SEAL_EXITS_MAX {seal_exits}, src/mod_boss_room.h)")
    count = scenekit.SCENE_FLAGS_MAX - scenekit.FIRST_MOD_SCENE
    if len(lines) > count:
        errors.append(f"src/mod_scenes.def: {len(lines)} scenes, at most {count} (the save keeps flags for "
                      f"{scenekit.SCENE_FLAGS_MAX} scene ids, the game's end at 0x{scenekit.FIRST_MOD_SCENE - 1:02X})")
    if scenekit.FIRST_MOD_ENTRANCE_SCENE + len(lines) > scenekit.ENTRANCE_SCENES_MAX:
        errors.append("src/mod_scenes.def: past an entrance's 7 bits of scene")

    # The place lines that lead into a scene of the mod's
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check_places  # noqa: E402

    place_lines, place_errors = check_places.read_lines(mod)
    place_value, place_flags = check_places.Values(mod, decomp), check_places.place_flag_names(mod)
    into = {}
    for number, line in place_lines or []:
        m = re.fullmatch(r"ENTRANCE\((\w+), \w+\)", line["entrance"])
        if m:
            into.setdefault(m.group(1), []).append((number, line))

    # Every scene's spawns, for exits into one another (a description that doesn't load is its own line's error)
    vanilla_spawns = scenekit.entrance_spawns(decomp)
    spawn_counts = {}
    for line in lines:
        try:
            spawn_counts[line["name"]] = len(scenekit.load_description(
                mod / scenekit.DESCRIPTIONS / f"{line['name']}.py").spawns)
        except Exception:  # noqa: BLE001
            pass
    # Every scene's exits into the mod's own scenes, for ways in that aren't place lines
    exits_into = {}
    for line in lines:
        try:
            for e in scenekit.load_description(mod / scenekit.DESCRIPTIONS / f"{line['name']}.py").exits:
                m = re.fullmatch(r"ENTRANCE\((\w+), \d+\)", e)
                if m:
                    exits_into.setdefault(m.group(1), []).append(line["name"])
        except Exception:  # noqa: BLE001
            pass
    names, scenes = set(), {}
    for line in lines:
        name = line["name"]
        where = f"src/mod_scenes.def:{line['number']}"

        def err(text):
            errors.append(f"{where}: {name}: {text}")

        if not re.fullmatch(r"mod_[a-z0-9_]+", name):
            err("a scene's name is mod_<name>, lower case (its files' and segments')")
        if line["scene"] != f"SCENE_{name.upper()}":
            err(f"its scene id is SCENE_{name.upper()} (named after it), not {line['scene']}")
        if name in names:
            err("is already a line")
        names.add(name)
        if name in vanilla_files or line["scene"] in vanilla_scenes:
            err("is a scene of the game's")
        if line["entrance"][len("ENTR_SCENE_"):] in vanilla_entr:
            err(f"{line['entrance']} is an entrance scene of the game's")
        if line["title"] != "0" and line["title"] not in titles:
            err(f"its title {line['title']!r} is 0 or a MOD_SCENE_TEXT_*_TITLE of src/mod_scene_titles.h "
                "(tools/kit.py new-scene --title writes one)")
        description = mod / scenekit.DESCRIPTIONS / f"{name}.py"
        if not description.exists():
            err(f"has no description, {scenekit.DESCRIPTIONS}/{name}.py")
            continue
        try:
            scene = scenekit.load_description(description)
            col = scene.check(name)
        except Exception as e:  # noqa: BLE001 (a description is Python: anything it raises is its error)
            err(f"its description doesn't make a scene: {e}")
            continue
        scenes[name] = scene
        foreign = getattr(scene, "foreign", False)
        if foreign:
            # A scene of another game's pieces: its collision is the piece's, zeros until the patcher fills it, so
            # its walls, spawns, exit floors and ways are checked against it by the reader with the ROM (tools/kit.py
            # oot scene SCENE_X --check, and tools/foreign.py verify's), not here; and it's entered by a warp
            notes.append(f"{name}: a scene of another game's pieces ({', '.join(scene.foreign_pieces)}): its collision "
                         "is the piece's, its spawns, landmarks and exit floors checked against it with the ROM "
                         "(tools/kit.py oot scene --check)")
        # No two walls of its collision back to back (the game would push Link through them)
        for text in back_to_back_errors(col) if not foreign else []:
            err(text)
        # Nor a way's wall the generator stood off its plane left open at an end (a slot into the hollow wall)
        for text in scene.way_wall_errors():
            err(text)
        # Its doors' and shutters' doorways cut to their models' size on their planes
        for text in scene.doorway_errors():
            err(text)
        # Its exit floors' surface types, each of which a boss's seal clears (MOD_SEAL_EXITS); a scene of another
        # game's pieces names its exit floors as boxes, one surface type each at most
        exit_types = scenekit.description_exit_types(scene) if not foreign else len(scene.exit_floors)
        if exit_types > seal_exits:
            err(f"its floors' exits are {exit_types} surface types (each preset and extras with an exit), more than the "
                f"boss kit's seal can clear (MODBOSS_SEAL_EXITS_MAX {seal_exits}, mod_boss_room.h): a seal could not clear its "
                "exits")
        # Its enemies' params, as a place line's are; an actor whose data is a sub-keep's only where the scene loads it
        for i, room in enumerate(scene.rooms):
            for place in room.places:
                need = scenekit.profile_object(decomp, place.actor)
                if need in scenekit.SUB_KEEPS and need != scene.keep:
                    err(f"room {i}'s {place.actor} needs {need} as the scene's sub-keep (Scene(keep=...)), it has "
                        f"{scene.keep}")
                if isinstance(place.params, str) and "MODENEMY_PARAMS" in place.params:
                    for text in check_places.enemy_params(place.params, place_value, place_flags):
                        err(f"room {i}'s {place.actor}: {text}")
        for text in room_object_errors(scene, decomp, mod):
            err(text)
        want_draw = scene.draw_config(line["draw"])
        if line["draw"] != want_draw:
            err(f"its draw config is {line['draw']}, its description wants {want_draw} (the game runs a scene's "
                "animated materials only with SCENE_DRAW_CFG_MAT_ANIM): tools/kit.py scene-files sets it")
        # Its files
        folder = mod / "src/scenes" / name
        want = {f"{name}.c"} | {f"{name}_room_{i:02}.c" for i in range(len(scene.rooms))}
        have = {f.name for f in folder.iterdir()} if folder.is_dir() else set()
        for f in sorted(want - have):
            err(f"src/scenes/{name}/{f} isn't there: run tools/gen_scenes.py for it (tools/kit.py new-scene does)")
        for f in sorted(have - want):
            err(f"src/scenes/{name}/{f} isn't one of its files (its scene file and one per room)")
        header = folder / f"{name}.c"
        m = re.search(r"SCENE_CMD_SOUND_SETTINGS\((\w+),", header.read_text()) if header.exists() else None
        if header.exists() and (m is None or not m.group(1).isdigit() or
                                not 0 <= int(m.group(1)) <= scenekit.AUDIO_SPEC_MAX):
            err(f"src/scenes/{name}/{name}.c: its audio spec (SCENE_CMD_SOUND_SETTINGS' first) is "
                f"{m.group(1) if m else 'not there'}, not 0 to {scenekit.AUDIO_SPEC_MAX}")
        for i, room in enumerate(scene.rooms):
            path = folder / f"{name}_room_{i:02}.c"
            if path.exists() and "{ ACTOR_EN_TEST4," not in path.read_text():
                err(f"room {i} has no clock (En_Test4) in its actor list: the day wouldn't turn in it, and an empty "
                    "list leaves the half-day at 0 (scenekit.room_actors)")
        # Its exits
        for i, e in enumerate(scene.exits, 1):
            m = re.fullmatch(r"ENTRANCE\((\w+), (\d+)\)", e)
            if not m:
                continue
            if m.group(1) not in entr:
                err(f"exit {i}, {e}: no ENTR_SCENE_{m.group(1)}")
                continue
            value = entr[m.group(1)]
            if value >= scenekit.FIRST_MOD_ENTRANCE_SCENE:
                spawns = spawn_counts.get(lines[value - scenekit.FIRST_MOD_ENTRANCE_SCENE]["name"])
            else:
                spawns = vanilla_spawns.get(value, (None, 0))[1]
            if spawns is not None and not int(m.group(2)) < spawns:
                err(f"exit {i}, {e}: that scene has {spawns} spawns")
        # The way in
        mine = line["entrance"][len("ENTR_SCENE_"):]
        ways = into.get(mine, [])
        if scenekit.WAY_BACK in scene.exits:
            for number, pl in ways:
                # (a DOOR with WAY_BACK, or a threshold's EXIT with it: MODPLACE_NEW_EXIT, its spot beside the pad; or
                # a GROTTO, whose hole marks it as the game's grottos are marked)
                if pl["what"] != "MODPLACE_GROTTO" and \
                        (pl["what"] not in ("MODPLACE_DOOR", "MODPLACE_EXIT") or "MODPLACE_WAY_BACK" not in pl["flags"]):
                    errors.append(f"src/code/z_mod_place.c:{number}: leads into {name}, whose way out is the way back "
                                  "(0xFFFF): only a DOOR or a threshold's EXIT with MODPLACE_WAY_BACK, or a GROTTO, may "
                                  "(the way back is the respawn data they write)")
            # Nothing in it may write the respawn data the way back reads, or keep a save that has none
            for number, pl in place_lines or []:
                if pl["cond"]["sceneId"] != line["scene"] or pl["what"] not in ("MODPLACE_ADD", "MODPLACE_REPLACE"):
                    continue
                actor = pl["newId"] if pl["what"] == "MODPLACE_REPLACE" else pl["actorId"]
                try:
                    params = place_value(pl["params"])
                except Exception:  # noqa: BLE001 (a name the defines don't have: counted as matching)
                    params = pl["params"]
                if scenekit.respawn_writer(actor, params):
                    errors.append(f"src/code/z_mod_place.c:{number}: puts {actor} into {name}, whose way out is the "
                                  f"way back: {scenekit.RESPAWN_WRITER_WHY}")
            # The way back holds through the mod's own scenes (only a door of the place lines' and a grotto write it):
            # another scene of the mod's may lead in if its own way out is the way back too
            for other in exits_into.get(mine, []):
                description = mod / scenekit.DESCRIPTIONS / f"{other}.py"
                try:
                    back = scenekit.WAY_BACK in scenekit.load_description(description).exits
                except Exception:  # noqa: BLE001
                    continue
                # ...or if it's reached only from this scene: no place line leads into it, and no other scene's exit
                # (The caverns' ruins, under its gates): Link was here, the way back marked, before he went in
                other_key = next((o["entrance"][len("ENTR_SCENE_"):] for o in lines if o["name"] == other), None)
                only_from_here = (other_key is not None and not into.get(other_key) and
                                  set(exits_into.get(other_key, [])) <= {line["name"]})
                if not back and not only_from_here:
                    err(f"{other} leads into it, but {other}'s own way out isn't the way back: the way back it reads "
                        "would be whatever the last door marking it left (unless it's reached only from here)")
        else:
            for number, pl in ways:
                if pl["what"] == "MODPLACE_GROTTO":
                    errors.append(f"src/code/z_mod_place.c:{number}: a GROTTO leads into {name}, whose way out isn't "
                                  "the way back (0xFFFF): Link comes back out of the hole he fell through by it")
        if not ways and not exits_into.get(mine):
            notes.append(f"{name}: no place line leads into it yet (a DOOR line, tools/kit.py new-place door ... "
                         f"--to {mine},0)")
    for folder in sorted((mod / "src/scenes").iterdir()) if (mod / "src/scenes").is_dir() else []:
        if folder.name not in names:
            errors.append(f"src/scenes/{folder.name}: no line of src/mod_scenes.def names it")
    for f in sorted((mod / scenekit.DESCRIPTIONS).glob("*.py")) if (mod / scenekit.DESCRIPTIONS).is_dir() else []:
        if f.stem not in names:
            errors.append(f"{scenekit.DESCRIPTIONS}/{f.name}: no line of src/mod_scenes.def names it")
    if place_lines is None:
        errors += place_errors
    return errors, notes, len(lines)


def room_object_errors(scene, decomp, mod):
    """Each room's actors' objects in its list (an actor whose object isn't loaded waits for it and never appears: the
    game's keeps and the scene's sub-keep are always in), and its list within the scene's object space with a slot
    left for the boss kit's ModObject_Request (scenekit.object_space, as tools/kit.py room counts a room of the game's;
    a scene of the mod's has the game's usual space, mod_memory.OBJECT_SPACE)"""
    import mod_memory  # noqa: E402

    errors = []
    sizes = scenekit.object_sizes(decomp, mod)
    ids = scenekit.objects(decomp, mod=True)
    keep = ids.get(scene.keep, 0) if scene.keep not in (None, "OBJECT_INVALID") else 0
    always = {"GAMEPLAY_KEEP", scene.keep}
    for i, room in enumerate(scene.rooms):
        objects = scene.room_objects(i)  # (as the generator writes them: a boss door's object at their heads)
        listed = set(objects)
        for name in sorted(listed - set(ids)):
            errors.append(f"room {i}'s objects name {name}, which isn't an object (the game's or the mod's)")
        for place in room.places:
            need = scenekit.profile_object(decomp, place.actor)
            if need and need not in always and need not in listed and need not in scenekit.SUB_KEEPS:
                errors.append(f"room {i}'s {place.actor} needs {need} in the room's objects (Room(objects=...)): "
                              "without it the actor waits for its object and never appears")
        have = scenekit.object_space(sizes, mod_memory.OBJECT_SPACE, keep, [ids[o] for o in objects if o in ids],
                                     False, ids)
        if have["free"] < 0:
            errors.append(f"room {i}'s objects take {have['used']:,} bytes of the {have['space']:,} its scene's object "
                          f"space has ({-have['free']:,} over): fewer, or smaller")
        if have["slots"] >= scenekit.OBJECT_SLOTS_ASKED:
            errors.append(f"room {i}'s objects take {have['slots']} of the scene's {scenekit.OBJECT_SLOTS} object slots: "
                          f"the boss kit's ModObject_Request refuses from {scenekit.OBJECT_SLOTS_ASKED}")
    return errors


# ---------------------------------------------------------------------------------------------------------------------
# Walls back to back

WALL_NORMAL_Y = 0.5  # A polygon is a wall unless its normal points up past 0.5 or down past 0.8 (z_bgcheck.c:528-531)
CEILING_NORMAL_Y = -0.8
OPPOSITE = -0.98  # Two walls face opposite ways: their normals' dot product (about 11 degrees off)
ON_ONE_PLANE = 2.0  # Two walls facing each other (in front of each other) count only this near one plane
OVERLAP_MIN = 1.0  # Two walls overlap: their outlines on the plane share more than this every way


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _overlap(p, q, axes):
    """Whether two convex (u, v) outlines share more than OVERLAP_MIN on every axis that might part them"""
    for ax in axes:
        a = [_dot2(pt, ax) for pt in p]
        b = [_dot2(pt, ax) for pt in q]
        if min(max(a), max(b)) - max(min(a), min(b)) <= OVERLAP_MIN:
            return False
    return True


def _dot2(p, ax):
    return p[0] * ax[0] + p[1] * ax[1]


def _edge_axes(poly):
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = (dx * dx + dy * dy) ** 0.5
        if length > 1e-9:
            out.append((-dy / length, dx / length))
    return out


def walls_back_to_back(triangles, push=scenekit.LINK_PUSH):
    """The pairs of a collision's wall triangles (modelkit.collision's: ((a, b, c), unit normal, extras)) that face
    opposite ways, overlap on their plane and stand back to back (each behind the other) closer than `push`, or on one
    plane (within ON_ONE_PLANE facing each other): [(i, j, how far apart)]. Link within his radius of the one is pushed
    off the other too, through it (scenekit.LINK_PUSH)"""
    walls = []
    for i, ((a, b, c), n, _) in enumerate(triangles):
        if CEILING_NORMAL_Y <= n[1] <= WALL_NORMAL_Y:
            pts = (a, b, c)
            lo = tuple(min(p[k] for p in pts) for k in range(3))
            hi = tuple(max(p[k] for p in pts) for k in range(3))
            walls.append((i, pts, n, -_dot(n, a), lo, hi))
    walls.sort(key=lambda w: w[4][0])
    out = []
    for k, (i, pa, na, da, lo_a, hi_a) in enumerate(walls):
        for j, pb, nb, db, lo_b, hi_b in walls[k + 1:]:
            if lo_b[0] > hi_a[0] + push:
                break
            if _dot(na, nb) > OPPOSITE or any(lo_b[m] > hi_a[m] + push or lo_a[m] > hi_b[m] + push for m in (1, 2)):
                continue
            # How far behind each the other's middle is (both behind: back to back; both in front: facing each other)
            mid_a = [sum(p[m] for p in pa) / 3 for m in range(3)]
            mid_b = [sum(p[m] for p in pb) / 3 for m in range(3)]
            apart = (-(_dot(na, mid_b) + da) - (_dot(nb, mid_a) + db)) / 2
            if not -ON_ONE_PLANE <= apart < push:
                continue
            # Their outlines on a's plane: across it (level, along the wall) and up it
            u = (na[2], 0.0, -na[0])
            length = (u[0] ** 2 + u[2] ** 2) ** 0.5
            if length < 1e-6:
                continue
            u = (u[0] / length, 0.0, u[2] / length)
            v = (na[1] * u[2] - na[2] * u[1], na[2] * u[0] - na[0] * u[2], na[0] * u[1] - na[1] * u[0])
            fa = [(_dot(p, u), _dot(p, v)) for p in pa]
            fb = [(_dot(p, u), _dot(p, v)) for p in pb]
            if _overlap(fa, fb, _edge_axes(fa) + _edge_axes(fb)):
                out.append((i, j, apart))
    return sorted(out)


def back_to_back_errors(col):
    """walls_back_to_back on a scene's collision (Scene.check's: every room's and the ways' in one mesh), each plane's
    pairs told once: the rooms (each polygon's camera is its room's), where, how far apart, and what to do"""
    tris = col.triangles
    found = {}
    for i, j, apart in walls_back_to_back(tris):
        (pa, na, ea), (pb, _, eb) = tris[i], tris[j]
        ra, rb = ea.get("camera", 0), eb.get("camera", 0)
        if (ra, tuple(round(v, 2) for v in na)) > (rb, tuple(round(v, 2) for v in tris[j][1])):
            (pa, na, ea), (pb, _, eb), ra, rb = (pb, tris[j][1], eb), (pa, na, ea), rb, ra
        key = (ra, rb, tuple(round(v, 2) for v in na), round(-_dot(na, pa[0])), round(apart))
        # Where they're back to back: what the two polygons' boxes share (across the gap, its two sides)
        box = found.setdefault(key, [[1e9] * 3, [-1e9] * 3])
        for m in range(3):
            a, b = sorted((max(min(p[m] for p in pa), min(p[m] for p in pb)),
                           min(max(p[m] for p in pa), max(p[m] for p in pb))))
            box[0][m], box[1][m] = min(box[0][m], a), max(box[1][m], b)
    out = []
    for (ra, rb, n, _, apart), (lo, hi) in sorted(found.items()):
        rooms_ = f"room {ra}'s and room {rb}'s walls" if ra != rb else f"room {ra}'s walls"
        out.append(f"{rooms_} stand back to back {apart} units apart between ({lo[0]:.0f}, {lo[1]:.0f}, {lo[2]:.0f}) "
                   f"and ({hi[0]:.0f}, {hi[1]:.0f}, {hi[2]:.0f}), one facing ({n[0]:.2f}, {n[2]:.2f}): Link within his "
                   f"radius of one is pushed through the other (BgCheck_SphVsStaticWall), so they stand at least "
                   f"scenekit.LINK_PUSH ({scenekit.LINK_PUSH:.0f}: the Fierce Deity's wall radius and a frame of his run) "
                   "apart, or one wall stands where the two are (a way's plane: the generator stands its rooms' walls "
                   "apart itself, scenekit.WAY_WALL)")
    return out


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
                                  "link": link, "info": info, "entsize": entsize})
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
                                         "shndx": shndx})

    def _string(self, section, offset):
        start = section["off"] + offset
        return self.data[start:self.data.index(b"\0", start)].decode()

    def loaded(self):
        """[(name, size)] of the sections the game loads"""
        return [(s["name"], s["size"]) for s in self.sections
                if s["flags"] & SHF_ALLOC and s["type"] < SHT_LOPROC and s["size"]]

    def referenced(self):
        """The names of the symbols its relocations name"""
        out = set()
        for s in self.sections:
            if s["type"] == SHT_REL:
                for o in range(s["off"], s["off"] + s["size"], 8):
                    _, info = struct.unpack_from(">II", self.data, o)
                    out.add(self.symbols[info >> 8]["name"])
        return out

    def symbol(self, name):
        return next((s for s in self.symbols if s["name"] == name), None)

    def section_bytes(self, name, addr, size):
        s = next(s for s in self.sections if s["name"] == name)
        return self.data[s["off"] + addr - s["addr"]:s["off"] + addr - s["addr"] + size]


def spec_segments(spec):
    """[(name, its object's path below the build dir, its segment number)] of a spec's segments"""
    out = []
    for m in re.finditer(r"beginseg(.*?)endseg", Path(spec).read_text(), re.S):
        body = m.group(1)
        name = re.search(r'name "(\w+)"', body).group(1)
        obj = re.search(r'include "\$\(BUILD_DIR\)/([^"]+)"', body).group(1)
        number = re.search(r"number (\d+)", body)
        out.append((name, obj, int(number.group(1)) if number else None))
    return out


def find_object(folder, obj):
    """A segment's object among those check.sh built: by its path below the folder, or by its file's name"""
    path = Path(folder) / obj
    if path.exists():
        return path
    found = sorted(Path(folder).rglob(Path(obj).name))
    return found[0] if found else None


def check_objects(spec, folder, decomp, others=()):
    """`others`: more folders an object is looked for in, after `folder` (the trial's copy carries the mod's own scenes,
    built by the main checks)"""
    errors = []
    segments = spec_segments(spec)
    names = {name for name, _, _ in segments}
    objects = {}
    for name, obj, number in segments:
        path = next((p for p in (find_object(f, obj) for f in (folder, *others)) if p is not None), None)
        if path is None:
            errors.append(f"{obj}: not built")
            continue
        objects[name] = path
        elf = Elf(path)
        loaded = elf.loaded()
        if [n for n, _ in loaded] != [".data"]:
            errors.append(f"{obj}: loads {', '.join(n for n, _ in loaded) or 'nothing'}, not only .data (its header "
                          "must be its first byte: nothing const, nothing zero, no code)")
        header = elf.symbol(f"{name}Header")
        data = next((i for i, s in enumerate(elf.sections) if s["name"] == ".data"), None)
        if header is None or header["shndx"] != data or header["value"] != 0:
            errors.append(f"{obj}: {name}Header isn't at the start of its .data (the game runs a scene's and a room's "
                          "header from the file's first byte)")
        if number not in (2, 3):
            errors.append(f"spec: {name} isn't linked at segment 2 (a scene) or 3 (a room)")
        for symbol in elf.referenced():
            m = SEGMENT_SYMBOL.fullmatch(symbol)
            if m and m.group(1) not in names:
                errors.append(f"{obj}: names the segment {m.group(1)}, which the spec hasn't got")
    if errors or not segments:
        return errors
    return errors + link(spec, segments, objects, decomp)


def link(spec, segments, objects, decomp):
    """The spec's segments linked on their own, as the build links them (mkldscript's script), and what they say"""
    errors = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        text = Path(spec).read_text()
        for name, obj, _ in segments:
            text = text.replace(f'"$(BUILD_DIR)/{obj}"', f'"{objects[name]}"')
        (tmp / "spec.c").write_text(text)
        try:
            # Preprocessed as the Makefile does the spec (its comments out)
            (tmp / "spec").write_text(subprocess.run(["gcc", "-E", "-P", "-xc", str(tmp / "spec.c")], check=True,
                                                     capture_output=True, text=True).stdout)
            subprocess.run([str(Path(decomp) / "tools/buildtools/mkldscript"), str(tmp / "spec"), str(tmp / "ld")],
                           check=True, capture_output=True, text=True)
            subprocess.run(["mips-linux-gnu-ld", "-T", str(tmp / "ld"), "--no-check-sections",
                            "--accept-unknown-input-arch", "-o", str(tmp / "out.elf")],
                           check=True, capture_output=True, text=True)
        except FileNotFoundError as e:
            return [f"can't link the scenes on their own: {e} (the decomp's tools/buildtools are built by its setup)"]
        except subprocess.CalledProcessError as e:
            return [f"the scenes don't link on their own ({' '.join(e.cmd[:1])}):\n{e.stdout}{e.stderr}"]
        elf = Elf(tmp / "out.elf")
        rom = {}
        for name, _, number in segments:
            start, end = elf.symbol(f"_{name}SegmentRomStart"), elf.symbol(f"_{name}SegmentRomEnd")
            header = elf.symbol(f"{name}Header")
            if start is None or end is None or header is None:
                errors.append(f"linked: {name}'s segment or header has no symbol")
                continue
            rom[name] = (start["value"], end["value"])
            if header["value"] != number << 24:
                errors.append(f"linked: {name}Header is at 0x{header['value']:08X}, not its segment's start "
                              f"(0x{number << 24:08X})")
        clock = scenekit.actors(decomp).get("ACTOR_EN_TEST4", (None,))[0]
        for name, _, number in segments:
            if number == 3 and name in rom:
                errors += linked_room_header(elf, name, rom[name][1] - rom[name][0], clock)
        for name, _, number in segments:
            if number != 2 or name not in rom:
                continue
            errors += linked_header(elf, name, rom[name][1] - rom[name][0])
            rooms = sorted(n for n in rom if re.fullmatch(rf"{re.escape(name)}_room_\d\d", n))
            room_list = elf.symbol(f"{name}Rooms")
            if room_list is None:
                errors.append(f"linked: {name} has no room list ({name}Rooms)")
                continue
            words = struct.unpack(f">{2 * len(rooms)}I",
                                  elf.section_bytes(f"..{name}", room_list["value"], 8 * len(rooms)))
            for i, room in enumerate(rooms):
                if words[2 * i:2 * i + 2] != rom[room]:
                    errors.append(f"linked: {name}'s room {i} is at 0x{words[2 * i]:X}-0x{words[2 * i + 1]:X} in its "
                                  f"room list, its segment at 0x{rom[room][0]:X}-0x{rom[room][1]:X}")
        if not errors:
            print(f"== linked on their own: {', '.join(f'{n} ({rom[n][1] - rom[n][0]} bytes)' for n in rom)}")
    return errors


def linked_room_header(elf, name, size, clock):
    """What the game reads of a room file's actors once it's linked, from its header (as Room_ProcessRoomRequest runs
    it): an actor list (without one the room before's would be read again at the next dawn), with an entry, the clock
    (En_Test4, `clock` its id) first. The list's command zeroes the half-day (Scene_CommandActorList,
    z_scene.c:185-189) and only the game's pass over a list with an entry gives it back (Actor_SpawnSetupActors,
    z_actor.c:2557-2591): with an empty one every half-day test in the room fails, a loading hall killing itself
    (z_en_holl.c:151-159) and a wooden door reading shut (z_en_door.c:511-536). The Trial Dungeon's entry had one (CI
    run 96: its hall never loaded the room past it)"""
    errors = []
    data = elf.section_bytes(f"..{name}", 0x03000000, size)
    actors = None
    for i in range(0, len(data) - 7, 8):
        code, count, addr = data[i], data[i + 1], struct.unpack_from(">I", data, i + 4)[0]
        if code == scenekit.CMD_END:
            break
        if code == scenekit.CMD_ACTOR_LIST:
            actors = (count, addr)
    if actors is None:
        return [f"linked: {name}'s header has no actor list: the room before's would be read again at the next dawn"]
    count, addr = actors
    off = addr - 0x03000000
    if count < 1:
        errors.append(f"linked: {name}'s actor list is empty: its command zeroes the half-day and the game passes over "
                      "no list without an entry to give it back, so every half-day test in the room fails (a loading "
                      "hall kills itself, a wooden door reads shut): the clock is its first (scenekit.room_actors)")
    elif not (0 <= off and off + 16 * count <= len(data)):
        errors.append(f"linked: {name}'s actor list (0x{addr:08X}, {count}) isn't inside its file")
    elif clock is not None and (struct.unpack_from(">h", data, off)[0] & 0x1FFF) != clock:
        errors.append(f"linked: {name}'s actor list doesn't start with the clock (ACTOR_EN_TEST4, 0x{clock:X}), as "
                      "the generator writes it (scenekit.room_actors)")
    return errors


def in_hole(elf, name, addr):
    """Whether addr is inside a piece's hole in the segment name (a gMod<Piece> array, zeros until the patcher fills it
    from the player's ROM: a scene of another game's collision is read there, so its camera list is checked by the
    fill's description, scenekit.ForeignScene.check, not here)"""
    index = next((i for i, s in enumerate(elf.sections) if s["name"] == f"..{name}"), None)
    return any(s["shndx"] == index and s["name"].startswith("gMod") and s["value"] <= addr < s["value"] + s["size"]
               for s in elf.symbols) if index is not None and addr else False


def linked_header(elf, name, size):
    """What the game reads of a scene file once it's linked, from its header (as Scene_ExecuteCommands runs it): its
    rooms, its spawns' rooms (the entrance list), the ways between rooms (the transition actor list: each side's room
    one of the scene's, every room reached from a spawn's), and its collision's camera list (one for each room: the
    camera reads it unchecked)"""
    errors = []
    data = elf.section_bytes(f"..{name}", 0x02000000, size)

    def at(addr, length):
        off = addr - 0x02000000
        if not (0 <= off and off + length <= len(data)):
            errors.append(f"linked: {name}'s header points at 0x{addr:08X}, outside its file")
            return None
        return data[off:off + length]

    commands, rooms, spawns, doors, cameras = {}, 0, [], [], 0
    for i in range(0, len(data) - 7, 8):
        code, count, addr = data[i], data[i + 1], struct.unpack_from(">I", data, i + 4)[0]
        if code == scenekit.CMD_END:
            break
        commands[code] = (count, addr)
    rooms = commands.get(scenekit.CMD_ROOM_LIST, (0, 0))[0]
    if scenekit.CMD_SPAWN_LIST in commands and scenekit.CMD_ENTRANCE_LIST in commands:
        entries = at(commands[scenekit.CMD_ENTRANCE_LIST][1], 2 * commands[scenekit.CMD_SPAWN_LIST][0])
        spawns = [entries[2 * i + 1] for i in range(len(entries) // 2)] if entries else []
    if scenekit.CMD_TRANSI_ACTOR_LIST in commands:
        count, addr = commands[scenekit.CMD_TRANSI_ACTOR_LIST]
        listed = at(addr, 16 * count) or b""
        doors = [struct.unpack_from(">bbbb", listed, 16 * i) for i in range(len(listed) // 16)]
    if scenekit.CMD_COL_HEADER in commands:
        header = at(commands[scenekit.CMD_COL_HEADER][1], 0x2C)
        cameras = struct.unpack_from(">I", header, 0x20)[0] if header else 0
    if not cameras and not in_hole(elf, name, commands.get(scenekit.CMD_COL_HEADER, (0, 0))[1]):
        errors.append(f"linked: {name}'s collision has no camera list")
    # Its sky and light: none or the game's one sky; a light through the day has the 20 settings the game reads
    sky = commands.get(CMD_SKYBOX_SETTINGS)
    lights = commands.get(CMD_ENV_LIGHT_SETTINGS, (0, 0))[0]
    if sky is None:
        errors.append(f"linked: {name} has no sky settings (the game keeps the scene before's)")
    else:
        skybox, config, mode = (sky[1] >> 24) & 0xFF, (sky[1] >> 16) & 0xFF, (sky[1] >> 8) & 0xFF
        if skybox not in (0, 1) or config not in scenekit.SKY_CONFIGS:
            errors.append(f"linked: {name}'s sky is skybox {skybox}, config {config}: none or the game's one sky "
                          f"(SKYBOX_NORMAL_SKY), config 0-{scenekit.SKY_CONFIGS[-1]}")
        if not (lights >= 1 and (mode != 0 or lights >= scenekit.DAY_LIGHT_SETTINGS)):
            errors.append(f"linked: {name} has {lights} light settings, its light mode {mode}: a light through the day "
                          f"(LIGHT_MODE_TIME) reads {scenekit.DAY_LIGHT_SETTINGS}")
    # Its animated materials: the list ends (a negative segment) inside the file, each entry setting a segment of
    # 8 to 0xD with a kind the game has (a scroll, 0; a colour, 3), its params in the file
    if CMD_ANIMATED_MATERIAL_LIST in commands:
        addr = commands[CMD_ANIMATED_MATERIAL_LIST][1]
        for i in range(scenekit.MATERIAL_SEGMENTS + 1):
            entry = at(addr + 8 * i, 8)
            if entry is None:
                break
            segment, kind, params = struct.unpack(">bxhI", entry)
            if i == scenekit.MATERIAL_SEGMENTS or segment == 0 or abs(segment) > scenekit.MATERIAL_SEGMENTS or \
                    kind not in (0, scenekit.MAT_COLOR, 3) or at(params, 4) is None:
                errors.append(f"linked: {name}'s animated material {i} is segment {segment}, kind {kind} (segments 1-"
                              f"{scenekit.MATERIAL_SEGMENTS}, the last negative; a scroll, 0, a colour, 3, or a "
                              f"colour of one key, {scenekit.MAT_COLOR})")
                break
            if segment < 0:
                break
    # Its paths (6.4): the list read as tools/kit.py room reads a scene's (scenekit.path_list: the list has no length),
    # every path the generator wrote found there with its points in the file, each its points' count; and a scene
    # with paths has the list in its header (without it, play->setupPathList stays NULL and every MODPATH_SCENE person
    # stays home)
    written = 0
    while elf.symbol(f"{name}PathPoints{written}") is not None:
        written += 1
    if scenekit.CMD_PATH_LIST in commands:
        listed = scenekit.path_list(data, commands[scenekit.CMD_PATH_LIST][1] - 0x02000000)
        if len(listed) != written:
            errors.append(f"linked: {name}'s path list reads as {len(listed)} paths, not the {written} it has")
        for path in listed:
            points = elf.symbol(f"{name}PathPoints{path['index']}")
            entry = commands[scenekit.CMD_PATH_LIST][1] - 0x02000000 + 8 * path["index"]
            if points is not None and struct.unpack_from(">I", data, entry + 4)[0] != points["value"]:
                errors.append(f"linked: {name}'s path {path['index']} doesn't point at its points")
            elif points is not None and points["size"] and points["size"] != 6 * path["count"]:
                errors.append(f"linked: {name}'s path {path['index']} reads as {path['count']} points, not the "
                              f"{points['size'] // 6} it has")
    elif written:
        errors.append(f"linked: {name} has {written} paths but no SCENE_CMD_PATH_LIST in its header")
    for room in spawns:
        if not room < rooms:
            errors.append(f"linked: a spawn of {name}'s is in room {room}, of its {rooms}")
    for i, (front, _, back, _) in enumerate(doors):
        if not (0 <= front < rooms and 0 <= back < rooms):
            errors.append(f"linked: {name}'s way between rooms {i} joins rooms {front} and {back}, of its {rooms}")
    seen, todo = set(spawns), list(spawns)
    while todo:
        r = todo.pop()
        for front, _, back, _ in doors:
            for a, b in ((front, back), (back, front)):
                if a == r and b not in seen:
                    seen.add(b)
                    todo.append(b)
    for r in range(rooms):
        if r not in seen:
            errors.append(f"linked: {name}'s room {r} is joined to no spawn's room by its ways between rooms")
    return errors


def initializer(text, start):
    """The top-level entries of the braced initializer or enum body starting at text[start] ('{')"""
    out, depth, cur = [], 0, ""
    for c in text[start:]:
        if c == "{":
            depth += 1
            if depth == 1:
                continue
        elif c == "}":
            depth -= 1
            if depth == 0:
                break
        if c == "," and depth == 1:
            out.append(cur.strip())
            cur = ""
            continue
        cur += c
    if cur.strip():
        out.append(cur.strip())
    return out


def check_tables(preprocessed, defs):
    """Each scene of the list at its id in the four tables, in z_scene_table.c as the preprocessor leaves it"""
    errors = []
    text = Path(preprocessed).read_text()
    lines = scenekit.mod_scene_lines(defs)
    tables = {}
    for what, pattern in (("SceneId", r"typedef enum SceneId \{"), ("EntranceSceneId", r"typedef enum \{(?=[^}]*ENTR_SCENE_)"),
                          ("gSceneTable", r"SceneTableEntry gSceneTable\[[^\]]*\] = \{"),
                          ("sSceneEntranceTable", r"SceneEntranceTableEntry sSceneEntranceTable\[\] = \{")):
        m = re.search(pattern, text)
        if not m:
            errors.append(f"{preprocessed}: no {what}")
            continue
        tables[what] = initializer(text, m.end() - 1)
    if errors:
        return errors
    want = {"SceneId": scenekit.FIRST_MOD_SCENE + len(lines) + 1,  # and SCENE_MAX
            "EntranceSceneId": scenekit.FIRST_MOD_ENTRANCE_SCENE + len(lines) + 1,  # and ENTR_SCENE_MAX
            "gSceneTable": scenekit.FIRST_MOD_SCENE + len(lines),
            "sSceneEntranceTable": scenekit.FIRST_MOD_ENTRANCE_SCENE + len(lines)}
    for what, rows in tables.items():
        if len(rows) != want[what]:
            errors.append(f"{what} has {len(rows)} entries, not {want[what]}: the game's and the list's")
    for i, line in enumerate(lines):
        name, scene, entr = line["name"], line["scene"], line["entrance"]
        checks = (("SceneId", scenekit.FIRST_MOD_SCENE + i, rf"{scene}"),
                  ("gSceneTable", scenekit.FIRST_MOD_SCENE + i, rf"_{name}SegmentRomStart\b"),
                  ("EntranceSceneId", scenekit.FIRST_MOD_ENTRANCE_SCENE + i, rf"{entr}"),
                  ("sSceneEntranceTable", scenekit.FIRST_MOD_ENTRANCE_SCENE + i, rf"\b{name}EntranceTable\b"))
        for what, index, pattern in checks:
            rows = tables[what]
            if index >= len(rows) or not re.search(pattern, rows[index]):
                errors.append(f"{what}[0x{index:02X}] isn't {name}'s ({rows[index] if index < len(rows) else 'none'})")
    if not errors:
        print(f"== {len(lines)} scene(s) of the mod's at their ids in SceneId, gSceneTable, EntranceSceneId and "
              "sSceneEntranceTable")
    return errors


def check_regions(preprocessed, defs, descriptions):
    """Each scene of the list with a region in that region's row of gSceneIdsPerRegion, before its end, and in no
    other, in z_inventory.c as the preprocessor leaves it; every row as long as the most of them in a region needs"""
    errors = []
    text = Path(preprocessed).read_text()
    lines = scenekit.mod_scene_lines(defs)
    m = re.search(r"u16 gSceneIdsPerRegion\[[^\]]*\]\[([^\]]*)\] = \{", text)
    if not m:
        return [f"{preprocessed}: no gSceneIdsPerRegion"]
    rows = [initializer(row, 0) for row in initializer(text, m.end() - 1)]
    if len(rows) != len(scenekit.REGIONS):
        return [f"gSceneIdsPerRegion has {len(rows)} rows, not the game's {len(scenekit.REGIONS)}"]
    want = {}
    for line in lines:
        region = scenekit.load_description(Path(descriptions) / f"{line['name']}.py").region
        if region is not None:
            want.setdefault(region, []).append(line["scene"])
    columns = 27 + max((len(v) for v in want.values()), default=0)
    try:
        have_columns = eval(m.group(1), {})  # noqa: S307 (the preprocessed dimension: a sum of numbers)
    except Exception:  # noqa: BLE001
        have_columns = m.group(1)
    if have_columns != columns:
        errors.append(f"gSceneIdsPerRegion's rows are {have_columns} long, not {columns} (the game's 27 and the most "
                      "of the mod's scenes in one region)")
    names = {line["scene"] for line in lines}
    for region, row in zip(scenekit.REGIONS, rows):
        end = row.index("0xFFFF") if "0xFFFF" in row else None
        if end is None:
            errors.append(f"gSceneIdsPerRegion's {region} row has no end (0xFFFF)")
            continue
        mine = [s for s in row[:end] if s in names]
        if mine != want.get(region, []):
            errors.append(f"gSceneIdsPerRegion's {region} row has {mine or 'none'} of the mod's scenes, not "
                          f"{want.get(region) or 'none'}")
    if not errors:
        print(f"== {sum(len(v) for v in want.values())} scene(s) of the mod's in their regions' rows of "
              f"gSceneIdsPerRegion, {columns} long")
    return errors


def main():
    if sys.argv[1] == "--tables":
        errors = check_tables(Path(sys.argv[2]), Path(sys.argv[3]))
        if len(sys.argv) > 5:
            errors += check_regions(Path(sys.argv[4]), Path(sys.argv[3]), Path(sys.argv[5]))
        for e in errors:
            print(f"error: scenes: {e}", file=sys.stderr)
        if errors:
            sys.exit(1)
        return
    if sys.argv[1] == "--objects":
        errors = check_objects(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), [Path(a) for a in sys.argv[5:]])
        for e in errors:
            print(f"error: scenes: {e}", file=sys.stderr)
        if errors:
            sys.exit(1)
        print(f"== {len(spec_segments(Path(sys.argv[2])))} scene and room files: their headers first, their segments "
              "the spec's")
        return
    mod, decomp = Path(sys.argv[1]), Path(sys.argv[2])
    errors, notes, count = check(mod, decomp)
    for e in errors:
        print(f"error: scenes: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    for n in notes:
        print(f"== {n}")
    print(f"== {count} scenes of the mod's own")


if __name__ == "__main__":
    main()
