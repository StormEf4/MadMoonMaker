#!/usr/bin/env python3
"""
The play test (docs/how-it-works.md, "The play test"; docs/github-build.md, "The play test"): the ROM the build just
made, booted in mupen64plus (emu.py) with no window and no sound, played along a route by a script that reads the
game's own state from its RAM (mm.py) and presses buttons, and its numbers and pass or fail written out.

Every step waits on the game itself, never on a count of frames: the file select's menus, the scene, the room, Link's
place, a flag, an actor, the text box. Each has a budget of frames (a frame is one the game drew: about 20 a second of
game time in play, 60 in the menus) after which it fails, saying what it waited for and what it saw instead. What ends
a run:
- a crash: the game's fault thread has a faulted thread (sFaultInstance->faultedThread): its PC, return address,
  cause and bad address, each named from the ELF (a function of the code segment, or of an overlay loaded then);
- a hang: no frame for HANG_SECONDS of wall time (and no crash), or the game's frame count standing still; with no
  frame while that count still goes up, the game runs but draws nothing ("no draw": a display list overflowed);
- a place not reached, a step's budget run out, or the whole run past its time limit;
- a corrupt heap, the actors' or the system's (a node without its magic, or a loop), and the memory under a floor (the
  memory budget's, tools/mod_memory.py FLOORS: the US build counts no failed allocation, so the actors' heap's largest
  free block is what warns of one);
- the harness stuck in its own frame callback (the watchdog can't get its lock for LOCK_WAIT seconds);
- in the rendered pass only (--render: Rice's video plugin under xvfb-run), a black screen while Link is free.

Routes (each a list of steps: tools/playtest/route_parts/routes.py; a mod adds its things' steps there):
- normal: the console logo, the title (Start), a new file (A on file 1, a letter, Start to End, A, A on the file, Yes:
  each on the file select's own state), the game's opening played through to South Clock Town, a walk (the stick
  reaches Link), then warps through Clock Town's other three parts and Termina Field, each settled and measured;
- trial (a trial build: tools/kit.py trial): the same start, then each of the trial's scenes (the Trial Hall, the
  Trial Dungeon and the Trial Field, their numbers read from the checkout's src/mod_scenes.def) warped into, settled
  and measured, and the solid budget refused on purpose (the Trial Field's nine heavy pieces in the final hours,
  sweep.py's);
- both end with the memory route (MEMORY; tools/mod_memory.py): a mod's heaviest moments, set up as the save keeps
  them, warped into and sampled, a scenario each in the report (none in the kit: a mod adds its own);
- sweep (opt-in, never in the other two: sweep-route): the start, then every scene of the game's warped into at noon
  on day 1 and at 22:00 on day 3 and sampled, a row each in the report (memory.sweep);
- selftest (no ROM: selftest/boot.s): the harness itself, the plugins, input, RAM by symbol, a crash, a hang, and the
  game running with nothing drawn, each seen and told apart.
The active camera is read every game frame in play: one flickering between two places, tilts or cameras frame after
frame fails the step (a camera failure, Runner.watch_camera).
The audio heap is read at every look at the memory (6.8: its misc pool's room past the sample DMA buffers, the permanent
pool's, the DMA buffers it got, the temporary sample cache, which must fit), and in the trial route the mod's own
soundfont is found loaded before the floor switch, and the event's chime (a sound of the mod's own, a voice on that
font) heard as its chest appears: its bank's entry playing, sequence 0's layer for it among the mod's channels, on the
font's instrument. What the game plays is measured, unheard (the audio plugin, audio.c): each checkpoint's sound level
since the one before (rms and peak), and a route that's silent from start to end fails (a sound failure); the chime's
level and its notes' energy are noted (Runner.heard).

A step that needs another game's pieces (Step's needs, the fill's: "oot", "sm64") or their absence (without) is read
against the ROM file played (its fill table) and is a named skip, saying which ROM and which secret the run lacked,
when the ROM doesn't fit it.

Only numbers and pass or fail come out (playtest.json, playtest.md); pictures of the game only with --frames, which the
CI build's play_test_frames input turns on (off by default): they are made from the user's ROM.

Usage: route.py --rom ROM --elf ELF --plugins DIR --out DIR [--route normal|trial|sweep] [--render] [--frames]
       route.py --selftest --plugins DIR --out DIR   (builds nothing: scripts/playtest.sh builds the plugins and ROM)
Exit: 0 pass, 1 failed, 2 couldn't run (the emulator, a file, a symbol missing), 3 the harness broke (in its setup,
or during the run: a step's own bug, a read outside RDRAM, the harness stuck; result "error", "THE HARNESS BROKE").
"""

import argparse
import contextlib
import functools
import hashlib
import inspect
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import emu as emulib  # noqa: E402
import mm  # noqa: E402
from mm import L  # noqa: E402

sys.path.insert(0, str(HERE.parent))
import mod_memory  # noqa: E402 - the memory budget (tools/mod_memory.py): the floors and the margin
import seqkit  # noqa: E402 - the mod's own instruments (its soundfont, which must load)
import scenekit  # noqa: E402 - the mod's own scenes' audio specs
import check_places  # noqa: E402 - the scene additions table's reader (the trial's ARRIVE line)

# The rest of route.py is in route_parts/, cut by feature: each part is this file's own code, moved there as it was and
# in its order, and run here, in this order, in this module's namespace, so its names are route.py's globals as they
# were (a part is not a module of its own: it sees the names of the parts before it, and a function looks a name up as
# it runs). A new step goes into its feature's part (docs/adding-things.md, "A step in the play test").
_PARTS = ("runner.py", "start.py", "routes.py", "sweep.py", "selftest.py", "output.py", "run.py")
_doc = __doc__  # (A part's own docstring would be this module's: put back after)
for _part in _PARTS:
    _path = HERE / "route_parts" / _part
    exec(compile(_path.read_bytes(), str(_path), "exec"), globals())
__doc__ = _doc
del _doc, _part, _path


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--rom")
    p.add_argument("--elf")
    p.add_argument("--plugins", help="where scripts/playtest.sh built the two plugins")
    p.add_argument("--out")
    p.add_argument("--route", default="normal", choices=sorted(ROUTES))
    p.add_argument("--mod", default=str(MOD), help="the mod's checkout (its lists: the trial's scenes, the flags)")
    p.add_argument("--render", action="store_true", help="the rendered pass (Rice's video plugin under xvfb-run)")
    p.add_argument("--frames", action="store_true", help="also save the pictures at each place (the user's ROM's)")
    p.add_argument("--minutes", type=float, default=20)
    p.add_argument("--hang-seconds", type=float, default=None)
    p.add_argument("--seed", type=int, default=None,
                   help="the core's interrupt jitter's seed: the same seed plays the same run frame for frame (default "
                        "a fresh one, recorded in the report)")
    p.add_argument("--no-jitter", action="store_true",
                   help="the core's interrupt timing not randomized at all (a fixed baseline, the seed unused)")
    p.add_argument("--cpu", choices=sorted(emulib.CPUS), default="dynarec",
                   help="the core's CPU: the recompiler (CI's), or the cached or pure interpreter, to tell a failure "
                        "only the recompiler has from the game's")
    p.add_argument("--list", action="store_true", help="print the route's step names and stop")
    p.add_argument("--only", help="only these steps (comma separated: a name or the start of one), with START, the "
                                  "steps they need run first and the memory route's story put back")
    p.add_argument("--repeat", type=int, default=0, help="the run N times, a fresh process per seed (1 to N), each "
                                                         "into OUT/run-<seed>/, then OUT/playtest-repeat.json and .md")
    p.add_argument("--seeds", help="with --repeat: the seeds A..B instead of 1 to N")
    p.add_argument("--trace", help="trace this step whole (its name or the start of one): the camera, the fill, the "
                                   "main music, the distortion and quake, Link's cutscene action, each game frame, "
                                   "into the report's traces (tools/playtest/compare.py compares two)")
    p.add_argument("--verbose", action="store_true")
    p.add_argument("--selftest", action="store_true", help="the harness's own test, on selftest/boot.s's ROM")
    p.add_argument("--selftest-rom")
    p.add_argument("--selftest-elf")
    p.add_argument("--case", choices=sorted(SELFTESTS), help=argparse.SUPPRESS)
    args = p.parse_args()
    args.live = True  # Each step's end printed as it comes (the CI log)
    if args.frames and not args.render:
        p.error("--frames needs --render (the headless pass draws nothing)")
    if args.list:
        for step in ROUTES[args.route]:
            print(step.name)
        sys.exit(0)
    if not args.plugins or not args.out:
        p.error("--plugins and --out are needed (scripts/playtest.sh gives them)")
    steps = ROUTES[args.route]
    if args.only:
        try:
            steps = select_steps(steps, args.only)
        except StepNames as e:
            print(f"play test: --only: {e}. The {args.route} route's steps:", file=sys.stderr)
            for step in ROUTES[args.route]:
                print(f"  {step.name}", file=sys.stderr)
            sys.exit(2)
    if args.trace:
        try:
            args.trace = find_step(steps, args.trace).name
        except StepNames as e:
            print(f"play test: --trace: {e} among the steps run", file=sys.stderr)
            sys.exit(2)
    if (args.repeat or args.seeds) and not args.selftest and not args.case:
        if args.seeds is None and args.repeat < 1:
            p.error("--repeat takes a number of runs, 1 or more")
        sys.exit(repeat(args))
    if args.seed is None:
        args.seed = new_seed()
    if args.selftest:
        sys.exit(selftest(args))
    if args.case:
        args.route = args.case
        sys.exit(run(args, SELFTESTS[args.case], SelftestGame, args.rom, args.elf))
    for what, path in (("ROM", args.rom), ("ELF", args.elf)):
        if not path or not Path(path).exists():
            print(f"play test: no {what} ({path})", file=sys.stderr)
            sys.exit(2)
    sys.exit(run(args, steps, mm.Game, args.rom, args.elf))


if __name__ == "__main__":
    main()
