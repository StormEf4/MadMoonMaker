#!/usr/bin/env python3
"""
The RAM a build leaves (docs/how-it-works.md, "Memory"): read from the linked build's map
(decomp/build/n64-us/mm-n64-us.map, which only a build with the user's ROM has: the CI build runs this after linking),
against the vanilla game's (tools/mod_memory.py): the code segment with its .bss (the mod's modules in it, as linked),
dmadata, the buffers, the system heap, the kaleido area, and every actor overlay of the mod's. Then what that leaves
the actors in every scene: the play state's arena and, by object space, what a scene has for its own files and its
actors. It fails when the system heap is under its floor (tools/mod_memory.py: set from the play test's measurement;
none until then). Numbers only: nothing of the ROM's.

check.sh's per-object sums (tools/check_sizes.py) see the mod's own objects; the map is the full account: the patch's
lines in the game's own files, their .bss and dmadata's growth (16 bytes a file the ROM gains) count too.

Usage: check_memory.py MAP [--mod DIR] [--summary FILE] [--json FILE] [--run TEXT]
         --summary appends the table in Markdown (the CI run's summary), --json writes the numbers (an artifact's),
         --run names the run in them (the MEASURED block's "run")
       check_memory.py --static DECOMP [--mod DIR] [--block]
         without a ROM: every C file of the code segment compiled with IDO in a vanilla copy of the decomp and in the
         patched one, against the stub asset headers only in both (so it reads the same with a ROM extracted or
         without), and their sections compared as the linker lays them out; Player's overlay and instance too. A file
         that compiles in only one tree is left out and named. --block prints tools/mod_memory.py's STATIC block from
         it, to paste there
       check_memory.py --selftest   (scripts/check.sh) the map's reading, on a map written in GNU ld's own format
       check_memory.py --unused [BUILD_DIR]
         the mod's code-segment functions nothing reaches (default decomp/build/n64-us; a "skipped" line without a
         build): each unreached global and static gap with its bytes and file, tagged with who mentions it (a boss
         template, a trial template, a kit include, or nothing). Read-only, from the build's own objects; not in
         check.sh (it needs a build, and a function going unused isn't an error)
       check_memory.py --unused-selftest CC TMPDIR   (scripts/check.sh) --unused's reading, on objects IDO compiles
       check_memory.py --code-ido-opt C_FILE   (scripts/check.sh) the flags --static adds for that file beyond its own
         IDO_FLAGS (the code segment's MOD_CODE_IDO_OPT, from src/mod_build.mk), for check.sh to hold against the
         Makefile's and its own
Exit: 1 under the floor, or a map that isn't a build's
"""

import argparse
import concurrent.futures
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import mod_memory as mem  # noqa: E402 - (which puts tools/playtest/ on the path, for mm)
from check_sizes import overlay_table, relocations, sizes  # noqa: E402
from mm import Elf  # noqa: E402 - the play test's ELF reader

MOD = HERE.parent

# ---------------------------------------------------------------------------------------------------------------------
# The map (GNU ld's -Map, of the linker script tools/buildtools/mkldscript writes from the spec: each segment is an
# output section `..name` and its .bss `..name.bss`, with _nameSegmentStart, _nameSegmentEnd and the rest assigned)

SYMBOL = re.compile(r"^\s+0x([0-9a-fA-F]+)\s+(_\w+)\s+=")
OUTPUT = re.compile(r"^(\.\.[\w.]+)(?:\s+0x([0-9a-fA-F]+)\s+0x([0-9a-fA-F]+))?")
INPUT = re.compile(r"^ (\.\w[\w.]*|COMMON)(?:\s+0x([0-9a-fA-F]+)\s+0x([0-9a-fA-F]+)\s+(\S+))?\s*$")
WRAPPED = re.compile(r"^\s+0x([0-9a-fA-F]+)\s+0x([0-9a-fA-F]+)\s+(\S+)\s*$")


def read_map(text):
    """{symbol: value} of the linker script's assignments, and [(segment, section, size, object)] of every input
    section placed in a segment (`segment` is the output section without its dots, ".bss" kept)"""
    symbols = {}
    placed = []
    segment = None
    pending = None
    for line in text.splitlines():
        m = SYMBOL.match(line)
        if m:
            symbols[m.group(2)] = int(m.group(1), 16)
            pending = None
            continue
        m = OUTPUT.match(line)
        if m:
            segment = m.group(1)[2:]
            pending = None
            continue
        if not line.startswith(" ") or line.startswith("  "):
            if pending is not None:
                m = WRAPPED.match(line)
                if m and segment is not None:
                    placed.append((segment, pending, int(m.group(2), 16), m.group(3)))
            pending = None
            if not line.startswith(" "):
                segment = None if line.strip() and not line.startswith("..") else segment
            continue
        m = INPUT.match(line)
        if m:
            if m.group(2) is None:
                pending = m.group(1)
            elif segment is not None:
                placed.append((segment, m.group(1), int(m.group(3), 16), m.group(4)))
                pending = None
    return symbols, placed


def kind(segment, section):
    """text, data, rodata or bss, as check_sizes.py sums an object's"""
    if segment.endswith(".bss") or section in (".bss", ".sbss", ".scommon", "COMMON"):
        return "bss"
    if section.startswith(".text"):
        return "text"
    if section.startswith(".rodata"):
        return "rodata"
    return "data"


def segment_size(symbols, name):
    start, end = symbols.get(f"_{name}SegmentStart"), symbols.get(f"_{name}SegmentEnd")
    return None if start is None or end is None else end - start


def mod_overlays(mod):
    return sorted(p.name for p in (Path(mod) / "src/overlays/actors").glob("ovl_*") if p.is_dir())


def mod_scene_files(mod):
    spec = Path(mod) / "spec/mod_scenes.inc"
    return re.findall(r'name\s+"(\w+)"', spec.read_text()) if spec.exists() else []


def account(symbols, placed, mod, trial=False):
    """The build's RAM, as numbers (memory.json); `trial`: a trial build's map (MOD_TRIAL=1), whose floor is the
    normal one less the trial's own room (mod_memory.TRIAL_ROOM), as the trial route's floors are (TRIAL_FLOORS)"""
    need = ["_bootSegmentEnd", "_dmadataSegmentStart", "_codeSegmentStart", "_codeSegmentEnd", "_buffersSegmentStart",
            "_buffersSegmentEnd", "_framebuffer_hiSegmentStart"]
    missing = [s for s in need if s not in symbols]
    if missing:
        raise SystemExit(f"error: the map has no {', '.join(missing)}: not a build's map")
    if symbols["_framebuffer_hiSegmentStart"] != mem.FRAMEBUFFERS:
        raise SystemExit(f"error: the framebuffers are at 0x{symbols['_framebuffer_hiSegmentStart']:08X}, not "
                         f"0x{mem.FRAMEBUFFERS:08X}: the system heap's end isn't where the game puts it")
    out = {
        "dmadata": symbols["_codeSegmentStart"] - symbols["_bootSegmentEnd"],
        "code": symbols["_codeSegmentEnd"] - symbols["_codeSegmentStart"],
        "code_start": symbols["_codeSegmentStart"],
        "buffers": symbols["_buffersSegmentEnd"] - symbols["_buffersSegmentStart"],
        "buffers_end": symbols["_buffersSegmentEnd"],
        "system_heap": mem.FRAMEBUFFERS - symbols["_buffersSegmentEnd"],
    }
    parts = {"text": 0, "data": 0, "rodata": 0, "bss": 0}
    for segment, section, size, obj in placed:
        if segment in ("code", "code.bss") and re.search(r"(^|/)src/code/z_mod_\w+\.o$", obj):
            parts[kind(segment, section)] += size
    out["mod_code_parts"] = parts
    out["mod_code"] = sum(parts.values())
    kal = segment_size(symbols, "ovl_kaleido_scope")
    player = segment_size(symbols, "ovl_player_actor")
    out["kaleido_scope"], out["player_actor"] = kal, player
    out["kaleido_area"] = max(kal or 0, player or 0)
    out["overlays"] = {}
    for ovl in mod_overlays(mod):
        size = segment_size(symbols, ovl)
        if size is not None:
            out["overlays"][ovl] = size
    out["scene_files"] = {}
    for name in mod_scene_files(mod):
        rom_start, rom_end = symbols.get(f"_{name}SegmentRomStart"), symbols.get(f"_{name}SegmentRomEnd")
        if rom_start is not None and rom_end is not None:
            out["scene_files"][name] = rom_end - rom_start
    # What it leaves every scene's actors: the play state's arena, and by object space what a scene has for its own
    # files and its actors
    out["play_arena"] = mem.play_arena(out["system_heap"])
    out["left_by_object_space"] = {name or "elsewhere": mem.left_for_scene(out["system_heap"], out["kaleido_area"],
                                                                           name)
                                   for name in ("SCENE_00KEIKOKU", "SCENE_CLOCKTOWER", "SCENE_MILK_BAR", None)}
    out["vanilla"] = {"dmadata": mem.VANILLA_DMADATA, "code": mem.VANILLA_CODE, "buffers": mem.VANILLA_BUFFERS,
                      "system_heap": mem.VANILLA_SYSTEM_HEAP, "kaleido_area": mem.VANILLA_KALEIDO_AREA}
    # Every scene's actors' heap is smaller by what the system heap lost and the kaleido area gained (Player's own
    # instance is 16 bytes more, tools/mod_memory.py's STATIC)
    out["cost"] = (mem.VANILLA_SYSTEM_HEAP - out["system_heap"]) + (out["kaleido_area"] - mem.VANILLA_KALEIDO_AREA)
    # ... and larger by what the system heap keeps less than the game's (the lo-res work buffer moved into the high
    # framebuffer's spare, src/code/graph.c): given back in every scene, apart from the code's cost
    out["work_buffer_back"] = mem.WORK_BUFFER_BACK
    out["floor"] = mem.system_heap_floor()
    out["margin"] = mem.MARGIN
    if mem.MEASURED is not None and mem.MEASURED.get("system_heap") is not None:
        # The kaleido area takes from the same heap: what it's grown since the measurement raises the floor as much
        grown = out["kaleido_area"] - (mem.MEASURED.get("kaleido_area") or out["kaleido_area"])
        out["floor"] += grown
        out["headroom_now"] = mem.headroom() - (mem.MEASURED["system_heap"] - out["system_heap"]) - grown
    if trial and out["floor"] is not None:
        # The trial's scenes, door, event and pieces are built in on purpose: they may take their measured room
        # below the normal floor, never more (the normal build keeps the floor whole)
        out["floor"] -= mem.TRIAL_ROOM
        out["trial_room"] = mem.TRIAL_ROOM
    return out


SCENE_NAMES = {"SCENE_00KEIKOKU": "Termina Field", "SCENE_CLOCKTOWER": "Clock Town (each of its four)",
               "SCENE_MILK_BAR": "the Milk Bar", "elsewhere": "any other scene"}


def report(out):
    """(text, markdown, failure or None)"""
    v = out["vanilla"]

    def row(what, vanilla, now):
        diff = now - vanilla
        return what, vanilla, now, diff

    rows = [row("dmadata (16 bytes a file)", v["dmadata"], out["dmadata"]),
            row("code, with its .bss", v["code"], out["code"]),
            row("buffers (graphics, RSP, audio)", v["buffers"], out["buffers"]),
            row("system heap", v["system_heap"], out["system_heap"]),
            row("kaleido area (Player's overlay)", v["kaleido_area"], out["kaleido_area"])]
    floor = out["floor"]
    failure = None
    if floor is not None and out["system_heap"] < floor:
        failure = (f"the system heap is {out['system_heap']} bytes, {floor - out['system_heap']} under its floor of "
                   f"{floor} (tools/mod_memory.py, from the play test's measurement): the code segment grew past "
                   "the room the measurement left above the margin. Make room (docs/how-it-works.md, \"Memory\": "
                   "move what isn't needed every frame out of the code segment) or measure again")
    parts = out["mod_code_parts"]
    lines = ["The build's RAM against the vanilla game's (tools/mod_memory.py):",
             f"  {'':34} {'vanilla':>10} {'this build':>11} {'change':>9}"]
    lines += [f"  {what:34} {a:10} {b:11} {d:+9}" for what, a, b, d in rows]
    lines.append(f"  the mod's modules in the code segment, as linked: {out['mod_code']} (text {parts['text']}, data "
                 f"{parts['data']}, rodata {parts['rodata']}, .bss {parts['bss']})")
    every = {ovl: out["overlays"][ovl] for ovl in mem.EVERY_SCENE_ACTORS if ovl in out["overlays"]}
    lines.append(f"  every scene's actors' heap: {out['cost']} bytes less than the vanilla game's (the system heap's "
                 "loss and the kaleido area's growth)" +
                 "".join(f" + {size} ({ovl}, in every scene: mod_memory.py's EVERY_SCENE_ACTORS)"
                         for ovl, size in every.items()) +
                 f"; and {out['work_buffer_back']} bytes more, the work buffer's move (the system heap keeps the depth "
                 f"buffer alone: net {out['work_buffer_back'] - out['cost']:+} against the vanilla game's)")
    lines.append("  " + static_against_map(out["cost"]))
    lines.append(f"  the play state's arena: {out['play_arena']}; left for a scene's own files (scene, rooms, "
                 "collision, sky, the interface's textures) and its actors, by its object space:")
    for name, left in out["left_by_object_space"].items():
        lines.append(f"    {SCENE_NAMES[name]:30} {left}")
    if out["overlays"]:
        lines.append("  the mod's actor overlays in RAM (each loaded whole while one of its actors lives, in one free "
                     "block of the actors' heap):")
        for ovl, size in sorted(out["overlays"].items(), key=lambda kv: -kv[1]):
            lines.append(f"    {ovl:30} {size}")
    if out["scene_files"]:
        lines.append("  the mod's own scenes' files (each loaded into its scene's share, not the actors' heap):")
        for name, size in out["scene_files"].items():
            lines.append(f"    {name:30} {size}")
    if floor is None:
        lines.append(f"  the system heap's floor: none yet (set from the play test's measurement: MEASURED in "
                     f"tools/mod_memory.py); the play test keeps {out['margin']} bytes free in the actors' heap")
    else:
        trial = (f" (a trial build's: the normal floor less its own room, TRIAL_ROOM {out['trial_room']})"
                 if "trial_room" in out else "")
        lines.append(f"  the system heap's floor{trial}: {floor}: {'UNDER IT' if failure else 'kept'}")
    if "headroom_now" in out:
        lines.append(f"  the room above the margin the measurement left, now: {out['headroom_now']}")
    text = "\n".join(lines)

    vs = static_against_map(out["cost"])
    md = ["## Memory: the RAM this build leaves", ""]
    if failure:
        md += [f"**Under the floor:** {failure}", ""]
    md += ["| | Vanilla | This build | Change |", "|---|---|---|---|"]
    md += [f"| {what} | {a:,} | {b:,} | {d:+,} |" for what, a, b, d in rows]
    md += ["", f"Every scene's actors' heap is **{out['cost']:,} bytes** smaller than the vanilla game's. The mod's "
               f"modules in the code segment: {out['mod_code']:,} bytes as linked. "
               f"{vs[:1].upper()}{vs[1:]}. Left for a scene's own files and "
               "its actors, by its object space: " +
           ", ".join(f"{SCENE_NAMES[n]} {left:,}" for n, left in out["left_by_object_space"].items()) + "."]
    if out["overlays"]:
        md += ["", "The mod's actor overlays in RAM: " +
               ", ".join(f"{o} {s:,}" for o, s in sorted(out["overlays"].items(), key=lambda kv: -kv[1])) + "."]
    md += ["", "The system heap's floor: " + (f"{floor:,} ({'under it' if failure else 'kept'})." if floor is not None
                                              else "none yet (it's set from the play test's measurement).")]
    return text, "\n".join(md) + "\n", failure


# ---------------------------------------------------------------------------------------------------------------------
# --static: the same without a ROM, from IDO's objects (scripts/check.sh's flags, but for the include path: the stub
# asset headers come first and no ROM's or build's headers are read, since the vanilla copy has none of its own and the
# build's are the patched build's, the mod's songs and soundfont rows in them; so both trees see the same headers, a
# ROM extracted or not)

IDO_FLAGS = ["-c", "-G", "0", "-non_shared", "-Xcpluscomm", "-nostdinc", "-Wab,-r4300_mul", "-fullwarn",
             "-woff", "624,649,838,712,516,513,596,564,594,807,609,613", "-D_MIPS_SZLONG=32", "-DF3DEX_GBI_2",
             "-DF3DEX_GBI_PL", "-DGBI_DOWHILE", "-DMM_VERSION=N64_US", "-D_LANGUAGE_C", "-DNON_MATCHING", "-DAVOID_UB",
             "-mips2", "-EB", "-O2", "-g3", "-Iinclude", "-Iinclude/libc", "-Isrc", "-I.mod_stub_assets", "-I."]


def code_ido_opt(c, mod=MOD):
    """The IDO flags the build adds for C file `c` (a path in the decomp): the code segment's own files'
    (src/code/z_mod_*.c) MOD_CODE_IDO_OPT, read from its one home, src/mod_build.mk (the decomp's Makefile includes it;
    check.sh's ido_cc reads it too, and fails when the three disagree); none for any other file"""
    if "src/code/z_mod_" in str(c):
        name = "MOD_CODE_IDO_OPT"
    else:
        return []
    found = re.search(rf"^{name}\s*:=(.*)$", (Path(mod) / "src/mod_build.mk").read_text(), re.M)
    if not found:
        raise SystemExit(f"error: src/mod_build.mk has no {name} line")
    return found.group(1).split()


def static_against_map(cost):
    """The static account (mod_memory.py's STATIC) beside a map's cost to every scene (plus Player's instance, which
    the map's account leaves out), so drift shows without anyone pasting the block on every commit"""
    static = mem.static_cost()
    total = cost + mem.STATIC["player"]
    return (f"the static account (STATIC, of {mem.STATIC['date']}): {static}; this map: {total} "
            f"({cost} + {mem.STATIC['player']} for Player's instance); apart {total - static:+}")


def spec_segments(tree):
    """[(name, flags, [object])] of a decomp tree's spec, preprocessed as the Makefile does"""
    out = subprocess.run(["gcc", "-E", "-P", "-xc", "-fno-dollars-in-identifiers", "-DMM_VERSION=N64_US", "-I.",
                          "spec/spec"], cwd=tree, capture_output=True, text=True, check=True).stdout
    segs = []
    for block in out.split("beginseg")[1:]:
        name = re.search(r'name\s+"(\w+)"', block)
        flags = re.search(r"flags\s+([\w ]+)", block)
        objs = [o.replace("$(BUILD_DIR)/", "") for o in re.findall(r'include\s+"([^"]+)"', block)]
        segs.append((name.group(1) if name else "?", flags.group(1).split() if flags else [], objs))
    return segs


def linked(obj):
    return [mem.align16(n) for n in sizes(obj)]


def fado_agrees(pairs):
    """The static account counts an overlay's relocations as tools/fado does: each object's count against the table
    fado wrote for it (scripts/check.sh's overlays)"""
    bad = 0
    for pair in pairs:
        obj, table = pair.split("=", 1)
        words = re.findall(r"^\.word\s+(\S+)", Path(table).read_text(), re.M)
        count = int(re.search(r"^\.word (\d+) # relocCount$", Path(table).read_text(), re.M).group(1))
        if (relocations(obj), overlay_table(obj)) != (count, 4 * len(words)):
            print(f"error: check_memory.py: {obj}: {relocations(obj)} relocations and a table of {overlay_table(obj)} "
                  f"bytes, but tools/fado keeps {count} in {4 * len(words)}", file=sys.stderr)
            bad = 1
    if not bad:
        print(f"== the static account counts the relocations of {len(pairs)} overlays as tools/fado does")
    return bad


def static_block(result, mods, game, failed, mod):
    """tools/mod_memory.py's STATIC block, from a --static account"""
    commit = subprocess.run(["git", "-C", str(mod), "rev-parse", "--short", "HEAD"], capture_output=True,
                            text=True).stdout.strip() or "?"
    date = subprocess.run(["date", "-u", "+%Y-%m-%d"], capture_output=True, text=True).stdout.strip()
    files = result["dmadata"] // 16
    lines = [
        "STATIC = {",
        f'    "date": "{date}, commit {commit}",',
        f'    "mod_modules": {result["mod_modules"]},  # src/code/z_mod_*.c (text {mods[0]}, data {mods[1]}, rodata '
        f'{mods[2]}, .bss {mods[3]})',
        f'    "game_files": {result["game_files"]},  # the patch\'s lines in the game\'s own code files and the tables '
        f'they size (text {game[0]}, data {game[1]}, rodata {game[2]}, .bss {game[3]}); {len(failed)} files left out',
        f'    "dmadata": {files} * 16,  # {files} files the ROM gains: a dmadata line each',
        f'    "player_actor": {result["player_actor"]},  # z_player.c\'s patch lines and its relocation table\'s growth',
        f'    "player": {result["player"]},  # Player\'s instance, 16-aligned in the heap',
        "}",
    ]
    return "\n".join(lines)


def static_main(decomp, mod, block=False):
    result, mods, game, failed = static_account(decomp)
    if block:
        print(static_block(result, mods, game, failed, mod))
        return 0
    print("The mod's cost to every scene's actors' heap, worked out without a ROM (each C file of the code segment "
          "compiled with IDO in a vanilla copy of the decomp and in the patched one, their sections laid out 16-byte "
          "aligned as the linker does):")
    print(f"  the mod's modules        {result['mod_modules']:8}  (text {mods[0]}, data {mods[1]}, rodata {mods[2]}, "
          f".bss {mods[3]})")
    print(f"  the game's code files    {result['game_files']:8}  (text {game[0]}, data {game[1]}, rodata {game[2]}, "
          f".bss {game[3]}: the patch's lines and the tables they size)")
    print(f"  dmadata                  {result['dmadata']:8}  ({result['dmadata'] // 16} more files)")
    print(f"  Player's overlay         {result['player_actor']:8}  (the kaleido area: z_player.c's lines and their "
          "relocations)")
    print(f"  Player's instance        {result['player']:8}")
    total = sum(result.values())
    print(f"  in all                   {total:8}  (tools/mod_memory.py's STATIC: {mem.static_cost()}, of "
          f"{mem.STATIC['date']})")
    if failed:
        patched = set()
        for patch in sorted((Path(mod) / "patches").glob("*.patch")):
            patched |= set(re.findall(r"^\+\+\+ b/(\S+)$", patch.read_text(), re.M))
        touched = sorted(set(failed) & patched)
        print(f"  left out: {len(failed)} of the code segment's C files don't compile against the stub headers in "
              "both trees, so neither tree's is counted (" + ", ".join(failed) + "): " +
              (f"the patch changes {', '.join(touched)}, so this account is short of its lines there"
               if touched else "the patch changes none of them") + "; the map is the full account")
    build_map = Path(decomp) / "build/n64-us/mm-n64-us.map"
    if build_map.exists():
        symbols, placed = read_map(build_map.read_text(errors="replace"))
        cost = account(symbols, placed, mod)["cost"]
        print(f"  against the build's map ({build_map}): " + static_against_map(cost).replace(
            f"{mem.static_cost()};", f"{mem.static_cost()}; this account: {total};", 1))
    return 0


def static_account(decomp):
    """(the account, the mod's modules' [text, data, rodata, bss], the game's files', the C files that couldn't be
    compiled, in either tree)"""
    decomp = Path(decomp).resolve()
    cc = decomp / "tools/ido_recomp/linux/7.1/cc"
    if not cc.exists() or not (decomp / ".mod_stub_assets").is_dir():
        raise SystemExit(f"error: {decomp} has no IDO or no stub asset headers: run scripts/check.sh first")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        vanilla = tmp / "decomp"
        vanilla.mkdir()
        archive = subprocess.run(["git", "-C", str(decomp), "archive", "HEAD", "include", "src", "assets", "spec"],
                                 capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", str(vanilla)], input=archive, check=True)
        subprocess.run(["cp", "-R", str(decomp / ".mod_stub_assets"), str(vanilla)], check=True)
        # Player's instance: its size in each tree's headers
        probe = tmp / "probe.c"
        probe.write_text('#include "global.h"\nu32 gPlayerSize = sizeof(Player);\n')
        jobs = []
        segments = {}
        for label, tree in (("vanilla", vanilla), ("patched", decomp)):
            (tmp / label).mkdir()
            segments[label] = spec_segments(tree)
            code = next(objs for name, _, objs in segments[label] if name == "code")
            for o in code:
                c = o[:-2] + ".c"
                if (tree / c).exists():
                    jobs.append((label, tree, c, tmp / label / o.replace("/", "_")))
            jobs.append((label, tree, "src/overlays/actors/ovl_player_actor/z_player.c", tmp / label / "player.o"))
            jobs.append((label, tree, str(probe), tmp / label / "probe.o"))

        def compile_one(job):
            _, tree, c, out = job
            run = subprocess.run([str(cc)] + IDO_FLAGS + code_ido_opt(c) + ["-o", str(out), c], cwd=tree,
                                 capture_output=True)
            return out if run.returncode == 0 and out.exists() else None

        with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as pool:
            done = list(pool.map(compile_one, jobs))
        objects = {"vanilla": {}, "patched": {}}
        missing = set()
        names = {}
        for (label, _, c, _), out in zip(jobs, done):
            if out is None:
                missing.add(c)
            else:
                objects[label][out.name] = out
                names[out.name] = c
        # A game file is counted only when it compiled in both trees: one that compiled in a single tree would be
        # counted whole (the stub headers are the same in both, so that's a file the patch changes past what they
        # stand in for); it's named as left out instead. The mod's modules are only in the patched tree
        for name in sorted(set(objects["vanilla"]) ^ set(objects["patched"])):
            if "z_mod_" not in name and name not in ("player.o", "probe.o"):
                missing.add(names[name])
                objects["vanilla"].pop(name, None)
                objects["patched"].pop(name, None)
        for special in ("player.o", "probe.o"):
            for label in ("vanilla", "patched"):
                if special not in objects[label]:
                    raise SystemExit(f"error: the {label} tree's {special} didn't compile")
        game, mods = [0, 0, 0, 0], [0, 0, 0, 0]
        for name in sorted((set(objects["vanilla"]) | set(objects["patched"])) - {"player.o", "probe.o"}):
            v = linked(objects["vanilla"][name]) if name in objects["vanilla"] else [0, 0, 0, 0]
            p = linked(objects["patched"][name]) if name in objects["patched"] else [0, 0, 0, 0]
            target = mods if "z_mod_" in name else game
            for i in range(4):
                target[i] += p[i] - v[i]
        player = [sum(linked(objects[t]["player.o"])) for t in ("vanilla", "patched")]
        relocs = [overlay_table(objects[t]["player.o"]) for t in ("vanilla", "patched")]
        instance = [mem.align16(struct.unpack_from(">I", Elf(objects[t]["probe.o"]).section(".data"), 0)[0])
                    for t in ("vanilla", "patched")]
        dma = [sum(1 for _, flags, _ in segments[t] if "NOLOAD" not in flags) for t in ("vanilla", "patched")]
    result = {
        "mod_modules": sum(mods),
        "game_files": sum(game),
        "dmadata": (dma[1] - dma[0]) * 16,
        "player_actor": (player[1] - player[0]) + (relocs[1] - relocs[0]),
        "player": instance[1] - instance[0],
    }
    return result, mods, game, sorted(missing)


# ---------------------------------------------------------------------------------------------------------------------
# --unused: the mod's code-segment functions nothing reaches (docs/how-it-works.md, "Memory")

R_MIPS_32, R_MIPS_26, R_MIPS_HI16, R_MIPS_LO16 = 2, 4, 5, 6


def elf_object(path):
    """An IDO object's .text (its bytes and section index), its defined global functions {name: (value, size)}, and its
    relocations [(section name, offset, type, symbol name or None, symbol's section name, addend in place)]"""
    data = Path(path).read_bytes()
    shoff, = struct.unpack_from(">I", data, 0x20)
    shentsize, shnum, shstrndx = struct.unpack_from(">HHH", data, 0x2E)
    heads = [struct.unpack_from(">IIIIIIIIII", data, shoff + i * shentsize) for i in range(shnum)]

    def cstr(table, at):
        start = heads[table][4] + at
        return data[start:data.index(b"\0", start)].decode(errors="replace")

    names = [cstr(shstrndx, h[0]) for h in heads]
    text = names.index(".text") if ".text" in names else None
    code = data[heads[text][4]:heads[text][4] + heads[text][5]] if text is not None else b""
    funcs, relocs = {}, []
    symtab = next((i for i, h in enumerate(heads) if h[1] == 2), None)
    if symtab is None:
        return code, funcs, relocs
    sym_off, sym_size, strtab = heads[symtab][4], heads[symtab][5], heads[symtab][6]

    def symbol(i):
        name, value, size, info, _, shndx = struct.unpack_from(">IIIBBH", data, sym_off + 16 * i)
        return name, value, size, info, shndx

    for i in range(sym_size // 16):
        name, value, size, info, shndx = symbol(i)
        if info >> 4 == 1 and info & 0xF == 2 and shndx == text:  # GLOBAL FUNC, defined in .text
            funcs[cstr(strtab, name)] = (value, size)
    for h in heads:
        if h[1] != 9 or names[h[7]] not in (".text", ".data", ".rodata"):
            continue
        target = names[h[7]]
        tdata = data[heads[h[7]][4]:heads[h[7]][4] + heads[h[7]][5]]
        for at in range(h[4], h[4] + h[5], 8):
            offset, info = struct.unpack_from(">II", data, at)
            name, _, _, sinfo, shndx = symbol(info >> 8)
            kind = info & 0xFF
            sym = cstr(strtab, name) if sinfo & 0xF != 3 else None  # (STT_SECTION: the section's own, no name)
            sec = names[shndx] if 0 < shndx < len(names) else None
            word = struct.unpack_from(">I", tdata, offset)[0] if offset + 4 <= len(tdata) else 0
            relocs.append((target, offset, kind, sym, sec, word))
    return code, funcs, relocs


def unused(mod_objs, other_objs):
    """(unreached globals [(name, bytes, object)], unreached static pieces [(object, offset, bytes)], how many
    globals): what nothing reaches of the mod's code segment. Roots are every relocation outside the mod's .text (the
    game's code, the overlays, the mod's own data: tables of function pointers); a call into a static (IDO gives a
    static no symbol) is a R_MIPS_26 against .text, its target in the instruction"""
    nodes = {}  # (object, start) -> [end, name or None]
    by_name = {}
    edges = {}
    roots = set()
    parsed = {}
    for obj in mod_objs:
        code, funcs, relocs = parsed[obj] = elf_object(obj)
        starts = {v: (v, v + size, name) for name, (v, size) in funcs.items()}
        # The static pieces: the .text no global covers, split where a call or an address lands in it
        targets = {(w & 0x3FFFFFF) << 2 for sec, _, kind, sym, ssec, w in relocs
                   if sec == ".text" and kind == R_MIPS_26 and sym is None and ssec == ".text"}
        targets |= {w for sec, _, kind, sym, ssec, w in relocs if sec != ".text" and kind == R_MIPS_32 and sym is None
                    and ssec == ".text"}
        cuts = sorted(set([0, len(code)]) | {v for v, _, _ in starts.values()} |
                      {e for _, e, _ in starts.values()} | {t for t in targets if t < len(code)})
        for a, b in zip(cuts, cuts[1:]):
            name = starts[a][2] if a in starts else None
            nodes[(obj, a)] = [b, name]
            if name:
                by_name[name] = (obj, a)
    ranges = {}
    for (obj, a), (b, _) in nodes.items():
        ranges.setdefault(obj, []).append((a, b))

    def node_at(obj, off):
        for a, b in ranges.get(obj, []):
            if a <= off < b:
                return (obj, a)
        return None

    for obj in mod_objs:
        _, _, relocs = parsed[obj]
        pending_hi = {}
        for sec, offset, kind, sym, ssec, word in relocs:
            if sym is not None:
                dest = by_name.get(sym)
            elif ssec == ".text":
                if kind == R_MIPS_26:
                    dest = node_at(obj, (word & 0x3FFFFFF) << 2)
                elif kind == R_MIPS_HI16:
                    pending_hi[ssec] = (word & 0xFFFF) << 16
                    continue
                elif kind == R_MIPS_LO16:
                    lo = word & 0xFFFF
                    dest = node_at(obj, pending_hi.get(ssec, 0) + (lo - 0x10000 if lo & 0x8000 else lo))
                elif kind == R_MIPS_32:
                    dest = node_at(obj, word)
                else:
                    dest = None
            else:
                dest = None
            if dest is None:
                continue
            src = node_at(obj, offset) if sec == ".text" else None
            if src is None:
                roots.add(dest)
            else:
                edges.setdefault(src, set()).add(dest)
    for obj in other_objs:
        try:
            _, _, relocs = elf_object(obj)
        except (struct.error, ValueError, IndexError):
            continue
        for _, _, _, sym, _, _ in relocs:
            if sym in by_name:
                roots.add(by_name[sym])
    seen, todo = set(), list(roots)
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.add(n)
        todo += edges.get(n, ())
    globals_out = sorted(((name, nodes[n][0] - n[1], n[0]) for name, n in by_name.items() if n not in seen),
                         key=lambda g: (str(g[2]), g[0]))
    statics_out = [(obj, a, b - a) for (obj, a), (b, name) in sorted(nodes.items(), key=lambda kv: (str(kv[0][0]),
                                                                                                    kv[0][1]))
                   if name is None and (obj, a) not in seen]
    return globals_out, statics_out, len(by_name)


# Who mentions a function in the source text: the boss templates, the trial's (the other actor templates), a kit
# include, or nothing
TEMPLATE_TAGS = {"boss.c.in": "boss template", "boss_room.c.in": "boss template"}
TRIAL_TEMPLATES = ("event", "enemy", "npc", "minigame", "song_teacher", "solid", "actor")


def mention_tags(names, sources, aliases):
    """{name: [tags]}: `sources` [(tag, text)], `aliases` {alias: name} (a boss's names for the general ones,
    mod_boss_names.h, and the #define names of mod_event.h and mod_enemy.h), each word of a text read through them"""
    words = {}
    for tag, text in sources:
        for w in set(re.findall(r"\b[A-Za-z_]\w*\b", text)):
            words.setdefault(aliases.get(w, w), set()).add(tag)
    return {name: sorted(words.get(name, ())) or ["nothing"] for name in names}


def mod_sources(mod):
    mod = Path(mod)
    sources = []
    for path in sorted((mod / "tools/templates").glob("*.c.in")):
        tag = TEMPLATE_TAGS.get(path.name)
        if tag is None and path.name[:-len(".c.in")] in TRIAL_TEMPLATES:
            tag = "trial template"
        if tag:
            sources.append((tag, path.read_text()))
    sources += [("kit include", p.read_text()) for p in sorted((mod / "src/kit").glob("*.inc.c"))]
    aliases = {}
    for header in ("src/mod_boss_names.h", "src/mod_event.h", "src/mod_enemy.h"):
        if (mod / header).exists():
            aliases.update(dict(re.findall(r"^#define (\w+) (g?Mod\w+)\b", (mod / header).read_text(), re.M)))
    return sources, aliases


def unused_main(build, mod):
    build = Path(build)
    mod_objs = sorted((build / "src/code").glob("z_mod_*.o")) if build.is_dir() else []
    if not mod_objs:
        print(f"== check_memory.py --unused: skipped: no build ({build}: scripts/build.sh with the user's ROM)")
        return 0
    others = [o for o in sorted(build.rglob("*.o")) if o not in set(mod_objs) and "assets" not in o.parts]
    globals_out, statics_out, total = unused(mod_objs, others)
    sources, aliases = mod_sources(mod)
    tags = mention_tags([g[0] for g in globals_out], sources, aliases)
    print(f"The mod's code segment ({len(mod_objs)} objects, {total} global functions): what nothing reaches")
    for name, size, obj in globals_out:
        print(f"  {name:40} {size:6}  {obj.name:28} {', '.join(tags[name])}")
    pieces = [p for p in statics_out if p[2] > 16]
    for obj, off, size in pieces:
        print(f"  (a static at 0x{off:X}){'':21} {size:6}  {obj.name}")
    g, st = sum(g[1] for g in globals_out), sum(p[2] for p in statics_out)
    nothing = [g for g in globals_out if tags[g[0]] == ["nothing"]]
    print(f"  in all: {len(globals_out)} globals, {g} bytes; {len(statics_out)} static pieces, {st} bytes "
          f"({len(pieces)} over 16 bytes, {sum(p[2] for p in pieces)}); {len(nothing)} named by nothing, "
          f"{sum(n[1] for n in nothing)} bytes")
    return 0


UNUSED_SELFTEST = {
    "kit.c": """
static int Helper(int x) { return x * 3 + 1; }
static int Shared(int x) { return x - 7; }
int Kit_Used(int x) { return Shared(x) + 2; }
int Kit_Unused(int x) { return Helper(x) + Helper(x + 1); }
int Kit_Table(int x) { return x + 5; }
int Kit_Templated(int x) { return Shared(x) * 2; }
int (*sKitTable[])(int) = { Kit_Table };
""",
    "game.c": """
extern int Kit_Used(int x);
int Game_Main(int x) { return Kit_Used(x); }
""",
}


def unused_selftest(cc, tmp):
    tmp = Path(tmp)
    objs = {}
    for name, text in UNUSED_SELFTEST.items():
        (tmp / name).write_text(text)
        out = tmp / (name[:-2] + ".o")
        subprocess.run([cc, "-c", "-G", "0", "-non_shared", "-Xcpluscomm", "-mips2", "-EB", "-O2", "-o", str(out),
                        str(tmp / name)], check=True, cwd=tmp)
        objs[name] = out
    globals_out, statics_out, total = unused([objs["kit.c"]], [objs["game.c"]])
    names = [g[0] for g in globals_out]
    errors = []
    if total != 4 or sorted(names) != ["Kit_Templated", "Kit_Unused"]:
        errors.append(f"unreached globals {names} of {total}, not Kit_Templated and Kit_Unused of 4")
    if len([p for p in statics_out if p[2] > 8]) != 1:
        errors.append(f"unreached static pieces {statics_out}: not the one helper only Kit_Unused calls")
    tags = mention_tags(names, [("boss template", "ModAlias_Templated(x);")], {"ModAlias_Templated": "Kit_Templated"})
    if tags != {"Kit_Templated": ["boss template"], "Kit_Unused": ["nothing"]}:
        errors.append(f"the mentions {tags}: an alias's use isn't read as its function's")
    for e in errors:
        print(f"error: check_memory.py --unused-selftest: {e}", file=sys.stderr)
    if errors:
        return 1
    print("== check_memory.py --unused reads IDO's objects: a static only an unused global calls, an address in a "
          "table, an alias's mention")
    return 0


# ---------------------------------------------------------------------------------------------------------------------
# --selftest: the map's reading, on a map in GNU ld's own format (what binutils' ld -Map writes for mkldscript's
# script: segments' output sections, wrapped long names, symbol assignments, objects' sections, fill)

SELFTEST_MAP = """\
Linker script and memory map

                0x00000000                        _RomSize = 0x0
..boot          0x80080060    0x194a0 load address 0x00001060
                0x80080060                        _bootSegmentStart = .
..boot.bss      0x80099500     0x63b0 load address 0x0001a500
                0x8009f8b0                        _bootSegmentBssEnd = .
                0x8009f8b0                        _bootSegmentEnd = .
..dmadata       0x8009f8b0     0x6300 load address 0x0001a500
                0x8009f8b0                        _dmadataSegmentStart = .
 build/n64-us/src/dmadata/dmadata.o(.data)
 .data          0x8009f8b0     0x62f0 build/n64-us/src/dmadata/dmadata.o
..dmadata.bss   0x800a5bb0       0x10 load address 0x00020800
                0x800a5bc0                        _dmadataSegmentEnd = .
..code          0x800a5bc0   0x13e6f0 load address 0x00a68400
                0x800a5bc0                        _codeSegmentStart = .
                0x800a5bc0                        . = ALIGN (0x10)
                0x800a5bc0                        _codeSegmentTextStart = .
 build/n64-us/src/code/z_mod_npc_kills.o(.text)
 .text          0x800a5bc0      0x9a0 build/n64-us/src/code/z_mod_npc_kills.o
                0x800a5bc0                ModNpcKills_OnSceneStart
                0x800a6560                        . = ALIGN (0x10)
 build/n64-us/src/code/z_actor.o(.text)
 .text          0x800a6560    0x10000 build/n64-us/src/code/z_actor.o
 build/n64-us/src/code/z_mod_npc_kills.o(.data)
 .data          0x800b6560       0x40 build/n64-us/src/code/z_mod_npc_kills.o
 build/n64-us/src/code/z_mod_npc_kills.o(.rodata)
 .rodata        0x800b65a0       0x20 build/n64-us/src/code/z_mod_npc_kills.o
 build/n64-us/src/code/z_mod_npc_kills.o(.rodata.cst4)
 .rodata.cst4   0x800b65c0        0x4 build/n64-us/src/code/z_mod_npc_kills.o
 *fill*         0x800b65c4        0xc
                0x0000000000013e6f0                _codeSegmentTextSize = ABSOLUTE ((_codeSegmentTextEnd - _codeSegmentTextStart))
..code.bss      0x801e42b0    0x24c10 load address 0x00ba6af0
                0x801e42b0                        _codeSegmentBssStart = .
 build/n64-us/src/code/z_mod_npc_kills.o(.bss)
 .bss           0x801e42b0       0x30 build/n64-us/src/code/z_mod_npc_kills.o
 build/n64-us/src/code/z_mod_story.o(.bss)
 .bss           0x801e42e0       0x10 build/n64-us/src/code/z_mod_story.o
                0x80208ec0                        _codeSegmentBssEnd = .
                0x80208ec0                        _codeSegmentEnd = .
..buffers       0x80208ec0        0x0 load address 0x00ba6af0
                0x80208ec0                        _buffersSegmentStart = .
..buffers.bss   0x80208ec0   0x179620 load address 0x00ba6af0
                0x803824e0                        _buffersSegmentEnd = .
..framebuffer_hi
                0x80780000    0x80000 load address 0x00ba6af0
                0x80780000                        _framebuffer_hiSegmentStart = .
..ovl_kaleido_scope
                0x808160a0    0x179b0 load address 0x00b32e30
                0x808160a0                        _ovl_kaleido_scopeSegmentStart = .
..ovl_kaleido_scope.bss
                0x8082da50       0x40 load address 0x00b4a7e0
                0x8082da90                        _ovl_kaleido_scopeSegmentEnd = .
..ovl_player_actor
                0x8082da90    0x35060 load address 0x00b4a7e0
                0x8082da90                        _ovl_player_actorSegmentStart = .
                0x80862bf0                        _ovl_player_actorSegmentEnd = .
..ovl_Boss_First
                0x80a00000    0x59000 load address 0x01000000
                0x80a00000                        _ovl_Boss_FirstSegmentStart = .
                0x80a59200                        _ovl_Boss_FirstSegmentEnd = .
"""


def selftest():
    symbols, placed = read_map(SELFTEST_MAP)
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "src/overlays/actors/ovl_Boss_First").mkdir(parents=True)
        (Path(d) / "src/overlays/actors/ovl_En_Gone").mkdir(parents=True)
        out = account(symbols, placed, d)
    errors = []

    def expect(what, got, want):
        if got != want:
            errors.append(f"{what}: {got}, not {want}")

    expect("dmadata", out["dmadata"], 0x800A5BC0 - 0x8009F8B0)
    expect("code", out["code"], 0x80208EC0 - 0x800A5BC0)
    expect("system heap", out["system_heap"], 0x80780000 - 0x803824E0)
    expect("the mod's modules' parts", out["mod_code_parts"], {"text": 0x9A0, "data": 0x40, "rodata": 0x24,
                                                               "bss": 0x40})
    expect("the kaleido area (Player's, the larger)", out["kaleido_area"], 0x80862BF0 - 0x8082DA90)
    expect("the mod's overlays (one in the map, one not)", out["overlays"], {"ovl_Boss_First": 0x59200})
    expect("the cost", out["cost"], (mem.VANILLA_SYSTEM_HEAP - out["system_heap"]) +
           (out["kaleido_area"] - mem.VANILLA_KALEIDO_AREA))
    expect("a symbol after a wrapped name", symbols.get("_ovl_kaleido_scopeSegmentEnd"), 0x8082DA90)
    expect("an ABSOLUTE symbol", symbols.get("_codeSegmentTextSize"), 0x13E6F0)
    # The floor: none unmeasured; one under it fails, saying by how much
    _, _, failure = report(out)
    expect("no floor unmeasured", failure, None)
    saved = mem.MEASURED
    try:
        mem.MEASURED = {"run": "test", "arena_largest_min": 100 * 1024, "at": "test", "system_heap": out["system_heap"],
                        "kaleido_area": out["kaleido_area"], "code": out["mod_code"]}
        kept = account(symbols, placed, d)
        expect("the floor kept at the measurement", report(kept)[2], None)
        expect("the headroom", (mem.headroom(), kept["headroom_now"]), (36 * 1024, 36 * 1024))
        expect("the code budget", mem.code_budget(0), (out["mod_code"] + 36 * 1024) & ~0xF)
        lower = dict(kept, system_heap=kept["system_heap"] - 40 * 1024)
        failure = report(lower)[2]
        expect("under the floor", bool(failure and "under its floor" in failure), True)
        # Player's overlay grown since raises the floor by as much
        mem.MEASURED["kaleido_area"] -= 32 * 1024
        expect("the kaleido area's growth raises the floor", account(symbols, placed, d)["floor"],
               out["system_heap"] - 36 * 1024 + 32 * 1024)
        mem.MEASURED["kaleido_area"] += 32 * 1024
        # A trial build's floor is the normal one less TRIAL_ROOM: a trial build that much bigger keeps it, one more
        # than that under it fails, and the normal build's floor is whole
        trial = account(symbols, placed, d, trial=True)
        expect("a trial build's floor", trial["floor"], kept["floor"] - mem.TRIAL_ROOM)
        expect("a trial build TRIAL_ROOM bigger keeps it",
               report(dict(trial, system_heap=kept["system_heap"] - 36 * 1024 - mem.TRIAL_ROOM))[2], None)
        expect("a trial build bigger still is under it",
               bool(report(dict(trial, system_heap=kept["system_heap"] - 36 * 1024 - mem.TRIAL_ROOM - 16))[2]), True)
    finally:
        mem.MEASURED = saved
    try:
        account({}, [], MOD)
        errors.append("a map with nothing in it read as a build's")
    except SystemExit:
        pass
    for e in errors:
        print(f"error: check_memory.py --selftest: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print("== check_memory.py reads a build's map (GNU ld's format): segments, wrapped names, the mod's modules, "
          "the floor")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("map", nargs="?")
    p.add_argument("--mod", default=str(MOD))
    p.add_argument("--summary")
    p.add_argument("--json")
    p.add_argument("--run", default="")
    p.add_argument("--trial", action="store_true", help="the map is a trial build's (MOD_TRIAL=1): its floor is the "
                   "normal one less the trial's own room (tools/mod_memory.py's TRIAL_ROOM)")
    p.add_argument("--static", metavar="DECOMP")
    p.add_argument("--block", action="store_true", help="with --static: print tools/mod_memory.py's STATIC block")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--unused", nargs="?", const=str(MOD / "decomp/build/n64-us"), metavar="BUILD_DIR")
    p.add_argument("--unused-selftest", nargs=2, metavar=("CC", "TMPDIR"))
    p.add_argument("--code-ido-opt", metavar="C_FILE", help="(scripts/check.sh) the IDO flags --static adds for a C "
                   "file of the decomp's beyond IDO_FLAGS, on one line (its own build's, src/mod_build.mk's)")
    p.add_argument("--fado", nargs="+", metavar="OBJ=RELOC_S",
                   help="(scripts/check.sh) the static account's count of an overlay's relocations against tools/fado's"
                        " own, for each object and the table fado wrote for it")
    args = p.parse_args()
    if args.selftest:
        selftest()
        return
    if args.code_ido_opt:
        print(" ".join(code_ido_opt(args.code_ido_opt, args.mod)))
        return
    if args.fado:
        sys.exit(fado_agrees(args.fado))
    if args.unused:
        sys.exit(unused_main(args.unused, args.mod))
    if args.unused_selftest:
        sys.exit(unused_selftest(*args.unused_selftest))
    if args.static:
        sys.exit(static_main(args.static, args.mod, args.block))
    if not args.map or not Path(args.map).exists():
        p.error(f"no map ({args.map}): build the ROM first (scripts/build.sh), which leaves "
                "decomp/build/n64-us/mm-n64-us.map")
    symbols, placed = read_map(Path(args.map).read_text(errors="replace"))
    out = account(symbols, placed, args.mod, args.trial)
    out["run"] = args.run
    text, md, failure = report(out)
    print(text)
    if args.summary:
        with open(args.summary, "a") as f:
            f.write(md)
    if args.json:
        out["result"] = "under the floor" if failure else "ok"
        Path(args.json).write_text(json.dumps(out, indent=1) + "\n")
    if failure:
        print(f"error: memory: {failure}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
