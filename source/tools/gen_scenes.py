#!/usr/bin/env python3
"""
Generates the files of the mod's own scenes (docs/how-it-works.md, "Scenes of the mod's own"), each from its line in
src/mod_scenes.def and its description, tools/scenes/<name>.py (a Scene: rooms as modelkit faces in colours and
collision parts with surface presets, Link's spawns, the exits, the light, the music, the camera; tools/scenekit.py):

  --scene NAME OUT      the scene's file, src/scenes/<name>/<name>.c (its header, spawns, entrances, rooms, collision,
                        light, exits)
  --room NAME N OUT     room N's file, src/scenes/<name>/<name>_room_NN.c (its header, shape, actors, objects, model)
  --entrances OUT       every scene's spawns as entrances, src/code/mod_scene_entrances.inc.c (the game's entrance
                        table includes it)
  --spec OUT            every scene's segments in the ROM layout, spec/mod_scenes.inc
  --regions OUT         every scene's world map region, src/mod_scene_regions.h (the game's region rows include it)
  --names OUT           every scene's named spawns and landmarks, src/mod_scene_names.h (their defines: the code's and
                        the play test's names for them)

A scene of another game's pieces (a ForeignScene: its collision, light and rooms' lists the pieces of
src/mod_foreign.def the patcher fills) has its own parts written the same way, each piece's hole last in its file
(its size the line's, its roots' offsets its header's, src/foreign/<piece>.h), its files uncompressed in the spec.

Each writes only the file it's given. tools/kit.py new-scene writes a scene's line and description and runs this for
each of its files; scripts/check.sh checks every one (a check_generated line each) and tools/check_scenes.py the rest.

Usage: tools/gen_scenes.py (--scene NAME | --room NAME N | --entrances | --spec | --regions | --names) OUT
       [--def PATH]
       [--scenes DIR]
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scenekit  # noqa: E402

MOD = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("--scene", metavar="NAME")
    what.add_argument("--room", nargs=2, metavar=("NAME", "N"))
    what.add_argument("--entrances", action="store_true")
    what.add_argument("--spec", action="store_true")
    what.add_argument("--regions", action="store_true")
    what.add_argument("--names", action="store_true")
    parser.add_argument("out", type=Path)
    parser.add_argument("--def", dest="defs", type=Path, default=MOD / scenekit.MOD_SCENES,
                        help="the list of scenes (src/mod_scenes.def)")
    parser.add_argument("--scenes", type=Path, default=MOD / scenekit.DESCRIPTIONS,
                        help="the scenes' descriptions (tools/scenes/)")
    args = parser.parse_args()
    try:
        lines = scenekit.mod_scene_lines(args.defs)
        names = [line["name"] for line in lines]
        wanted = names if (args.entrances or args.spec or args.regions or args.names) else [args.scene or args.room[0]]
        for name in wanted:
            if name not in names:
                raise ValueError(f"{name} isn't a line of {args.defs.name}")
            if not (args.scenes / f"{name}.py").exists():
                raise ValueError(f"{name} has no description, {args.scenes / (name + '.py')}")
        scenes = {name: scenekit.load_description(args.scenes / f"{name}.py") for name in wanted}
        if args.entrances:
            text = scenekit.entrances_c(lines, scenes)
        elif args.spec:
            text = scenekit.spec_inc(lines, scenes)
        elif args.regions:
            text = scenekit.regions_h(lines, scenes)
        elif args.names:
            text = scenekit.names_h(lines, scenes)
        elif args.scene:
            line = next(line for line in lines if line["name"] == args.scene)
            want = scenes[args.scene].draw_config(line["draw"])
            if line["draw"] != want:
                raise ValueError(f"{args.scene}'s line in {args.defs.name} has the draw config {line['draw']}, its "
                                 f"description wants {want} (tools/kit.py scene-files sets it)")
            text = scenekit.scene_c(args.scene, scenes[args.scene])
        else:
            index = int(args.room[1])
            if not 0 <= index < len(scenes[args.room[0]].rooms):
                raise ValueError(f"{args.room[0]} has no room {index}")
            text = scenekit.room_c(args.room[0], scenes[args.room[0]], index)
    except ValueError as e:
        sys.exit(f"error: {e}")
    args.out.write_text(text)


if __name__ == "__main__":
    main()
