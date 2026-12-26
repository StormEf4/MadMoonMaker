"""
makerkit: a Zelda maker project written into the maker's runtime, with no compiler (maker/README.md). Pure Python,
standard library only, so the same package runs in a browser under Pyodide.

  rom, info = makerkit.fill(runtime_rom_bytes, project_dict, runtime_json_dict)
  result = makerkit.api.build(plain_rom_bytes, runtime_bps_bytes, project_dict, runtime_json_dict)  (the app's calls)
  result = makerkit.check(project_dict, runtime_json_dict)   # {"ok", "diagnostics", "measures"}: every problem, and
                                                             # the meter (base.py, meter.py)

The runtime (maker/runtime/) is built once with the decomp's toolchain (maker/build-runtime.sh), which writes its ROM
and its manifest (runtime.json); a project is its JSON (project.py's format, "maker-2").
"""

import time

from . import ootpack
from . import rom as romkit
from .base import MakerError, WARNINGS, warn
from .project import FORMAT, build, check, load
from .runtime import Runtime

__all__ = ["MakerError", "Runtime", "fill", "filled", "build", "check", "load", "FORMAT", "WARNINGS"]


def fill(rom_bytes, project, runtime, compress=True, test=None, oot=None, plain=None):
    """The project into a copy of the runtime's ROM: (the new ROM, {"ranges": the ROM's changed ranges, "pool": its
    size, "pool_at": where, "files": [(vromStart, vromEnd, romStart, romEnd)] of its scene and room files, "files_size":
    their size, "files_packed": their size in the ROM (Yaz0 where that's smaller), "ms": how long, "times": each step's
    ms, "context": the project as written, "test": a test build's start (testplay.py: `test`), None in a shared
    build}). A project with Ocarina of Time's models needs that ROM too (`oot`, .z64 bytes), and one whose rooms have the
    game's own floors and walls the plain game's (`plain`): the new ROM has a hole for each, which filled() fills
    (ootpack.py)"""
    t0 = time.perf_counter()
    if not isinstance(runtime, Runtime):
        runtime = Runtime(runtime)
    table = romkit.find_table(rom_bytes)
    runtime.check_rom(table)
    pool, ctx = build(project, runtime, table["pool_vrom"], test, oot, plain)
    if ctx.objects.unread:
        warn(f"{ctx.objects.unread} of the rooms' textures are Majora's Mask's own, and it wasn't given: they're the "
             "maker's own stone", code="rom-none")
    t1 = time.perf_counter()
    packed = ctx.files.packed(compress)
    t2 = time.perf_counter()
    more = []
    if ctx.objects.holes:
        rom_bytes, more = ootpack.without_kits_table(rom_bytes)
    out, placed = romkit.place(rom_bytes, pool, packed)
    t3 = time.perf_counter()
    return out, {"ranges": sorted(placed["ranges"] + more), "pool": len(pool), "pool_at": placed["pool_at"],
                 "files": placed["files"], "files_size": ctx.files.size(),
                 "files_packed": sum(len(p[2]) for p in packed), "ms": (t3 - t0) * 1000,
                 "times": {"write": (t1 - t0) * 1000, "compress": (t2 - t1) * 1000, "place": (t3 - t2) * 1000},
                 "context": ctx, "test": ctx.test}


def filled(rom_bytes, info):
    """fill()'s ROM with Ocarina of Time's models in it, for the maker's own play: never what's shared"""
    holes = info["context"].objects
    return ootpack.filled(rom_bytes, holes, info["files"], info["pool_at"]) if holes.holes else rom_bytes


def patch(source_rom, target_rom, ranges):
    """The BPS patch from one ROM to the other"""
    return romkit.bps_create(source_rom, target_rom, ranges)
