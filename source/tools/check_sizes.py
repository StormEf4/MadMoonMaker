#!/usr/bin/env python3
"""
The size budget: prints the size of each of the mod's actor overlays, of the mod's part of the code segment, of each of
the mod's own objects (src/objects/object_mod_*/) and of each of the mod's own scenes (its scene file and its rooms'
together, a scene of another game's holes counted apart: zeros the patcher fills, each its piece's size), from the IDO objects scripts/check.sh builds, and fails past BUDGET (a scene past SCENE_BUDGET, unless it has
a line of its own); the code segment past its budget warns instead (below).

An overlay is loaded whole (code, data, read-only data and zeroed data) into the actor overlay space while any of its
actors is alive, and again on every spawn when none is; the code segment's part is in RAM all the time; an object of the
mod's own is loaded whole into the object space, or streamed whole into its actor's own buffer in the actors' heap while
it's drawn (ModObjStream: the first boss's and the third boss's looks), beside that actor's overlay at its heaviest
moment. None of it shows up in check.sh otherwise: a model or a texture that grows the ROM by a few hundred KB still
compiles, and a look regenerated with more detail comes straight off the memory route's tightest moments.

Each budget is about 10% above the size when it was set. Raising one is a decision: raise it on purpose, in its own
line, saying why (what grew, and that it was looked at), never just to make check.sh pass. The code segment's is the
memory budget's once the play test has measured the room the game has (tools/mod_memory.py's MEASURED): its line
here holds until then.

The code segment's budget warns, never fails (the user's decision, "no main code limit": an emulator gives the game
the same 8 MB as the console with the Expansion Pak, so the budget is that RAM speaking, not a rule of the build's).
Past it, every byte over comes off the actors' heap in every scene, below what the measurement left above the margin:
the WARNING says by how much, the headroom measured and where it was tightest (what's at risk first). The real test is
CI's memory route (the play test's floors fail a run that's short), and a CI run or scripts/measure.sh measures again
(mod_memory.py --measured). Overlay and scene budgets fail as before.

A list that ships empty can compile its code out: a loop to a count of 0 and a test against it are dropped, so its
file is measured as the trial compiles it, with the trial's line in its table (an object given after the object dir
is measured in place of the dir's of the same name: check.sh gives the trial's z_mod_quest.o, the quest log with a
quest).

Usage: check_sizes.py <mod dir> <object dir> [<object>...]   (objects named like check.sh names them: <C file's name>.o)
"""

import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mod_memory  # noqa: E402 - the memory budget: the code segment's budget comes from there once it's measured

SHF_WRITE, SHF_ALLOC, SHF_EXECINSTR = 1, 2, 4
SHT_NOBITS, SHT_LOPROC = 8, 0x70000000

# Bytes, about 10% above the sizes of 2026-11-08 (see the docstring before raising one)
BUDGET = {
    "code": 210 * 1024 + 1600 + 5120 + 176 + 496 + 64 + 2064 + 1040 + 4800 + 208,  # 212944 (208.0 KB): 157 KB after the terrain (3D), then the boss
                                            # kit's combat (3F), 15.5 KB, its presentation (3G), its spawning (3A), 7
                                            # KB, and its rooms, seals and rewards (3C), 12.3 KB, on purpose; raised 1
                                            # KB for the first boss's phase three (4.3d: the beam's sight, the orbs held
                                            # and launched one at a time), on purpose, with 160 bytes left before it;
                                            # raised 368 bytes for Wave 4.4a, on purpose: ModObjStream (512 bytes with
                                            # its dispatcher row: the disguise's and the Giants' streaming, shared, 464
                                            # off those overlays) and ModBoss_ActorListed / _HasCollision (384:
                                            # telekinesis' and the gathering's copies, 768 off theirs); then 1232 more
                                            # for the music arbiter (ModMusic, 1360 with its row and owners; the kit's
                                            # theme and the march wanting the music, 112; the Statue's song's upkeep,
                                            # 240, out of the truck's), on purpose, with nothing left before it; then
                                            # 5120 more for places (5.1: ModPlace, the scene additions table, 5056 with
                                            # its undo list and exit copy, and the dispatcher's onRoomActors, 480 with
                                            # the column's NULL in every row; 416 were left), on purpose, with nothing
                                            # left before it; then 176 more for the general names (5.2: mod_event.h's
                                            # aliases are 0 bytes; the side gate in a trigger's wait and a room's
                                            # walk-in, 60, the SAVED flag kind's get and set, 100, the cycle's place
                                            # flags cleared, 16), on purpose, with nothing left before it; then 496 more
                                            # for solid pieces (5.3: ModSolid, 432, the scene's solid budget asked and a
                                            # piece's collision put on, for the kit's overlay and every solid actor of
                                            # its own; its dispatcher row, 64; its traits row fits the table's padding),
                                            # on purpose, with nothing left before it: the pieces themselves are in
                                            # their overlay; then 64 more for scenes of the mod's own (5.4a), on
                                            # purpose: they add nothing to the code segment's mod part (their rows are
                                            # in the game's own tables, about 64 bytes each), but each needs its way in,
                                            # one place line (a DOOR with MODPLACE_WAY_BACK, 64 bytes of sPlaceLines),
                                            # which the table ships without: room for the first, nothing else; then 2064
                                            # more for ocarina songs of the mod's own (6.9: ModSong, 1616 with no song,
                                            # its listener, what a song does and its teaching melody, 144 of it the
                                            # melody's notes; the dispatcher's onOcarina point, 320 with its NULL in
                                            # every row, its row and ModHooks_Ocarina; the kit's song note's word for
                                            # the mod's songs, 128), on purpose: the songs' registry ships empty (the
                                            # first line cost 496 more, measured, each after it 32), and the 64 bytes
                                            # left before it are still left; then 1040 more for 6.9's fixes, on purpose:
                                            # 368 with no song (a song inside the scarecrow's or the wall's held while
                                            # it could be finished, the ocarina's pad off and its sound off once the box
                                            # has gone, the teaching staff's state), and room for the first song, 672
                                            # measured (new-song's line: the listener live, its ability line and text),
                                            # as 5.4a left room for the first scene's way in: each song after it costs
                                            # about 32, raised on purpose; then 4800 more for timers, minigames and the
                                            # quest log (6.10), on purpose, while 6.2 measures the real headroom:
                                            # ModTimer (1600: the game's timer owned, held still in a time stop), the
                                            # quest log (1376: its steps, the notice, the journal; its notice's texture
                                            # is a ROM file), ModHud_Number (1056: the game's counter digits), a
                                            # minigame's rules in the fight rules (624), two dispatcher rows (128) and
                                            # the journal's input owner (16), exactly what they measured, the 64 left
                                            # before them still left; a minigame's own code is an overlay kit
                                            # (src/kit/mod_game.inc.c), in its overlay's budget; then 208 more for the
                                            # quest log once it has quests (6.10's own code: with mod_quests.def empty,
                                            # as it ships, IDO drops what's behind MOD_QUEST_COUNT, so the 1376 above
                                            # was the quest log with none; one quest is 1488, the sixteen the save keeps
                                            # 1568, so 192) and a minigame's traits row (16), on purpose, so the first
                                            # new-quest and the minigame recipe pass with the 64 for the first place
                                            # line still left; it's measured with the trial's quest (check.sh)
    "ovl_En_Mod_Body_Items": 4608,          # 4224 (4.1 KB): the body-items kit (adult Link's hands) and the body
                                            # kit's own code (src/kit/mod_body_draw.inc.c, moved out of the code
                                            # segment on purpose), kept while he's drawn as another body; raised on
                                            # purpose in phase 8 for an OWN body (its actor spawned, its draw called)
    "ovl_En_Mod_Pickup": 3712,              # 3328 (3.3 KB): an item lying where a game enemy fell, the give kit
    "ovl_En_Voice": 8 * 1024,               # new: a starting budget; once it's built, set it about 10% above its size
    "ovl_Obj_Mod_Ice": 12736,               # 11552 (11.3 KB): the kit's ice that melts (three shapes' models and
                                            # collision: a wall, a block holding an actor, a frozen waterfall)
    "ovl_Obj_Mod_Shock": 17920,             # 16288 (15.9 KB): the kit's things a shock wakes (a coil, an iron post,
                                            # a gear lift: their models and collision)
    "ovl_Obj_Mod_Solid": 21 * 1024,         # 20512 (20.0 KB): 14 pieces' lines and 11 shapes' models and collision
                                            # (16 KB of data); raised from 20 KB on purpose (2026-12-02) for the
                                            # school's screen, a collision-only piece
    "ovl_Obj_Mod_Water": 3648,              # 3296 (3.2 KB): the kit's water that rises and falls (a scene's water
                                            # box moved on a switch flag, its surface drawn, its ripples' texture)
}
# The code segment's is the memory budget's (tools/mod_memory.py, 6.2): every byte of it, .bss too, comes off the
# actors' heap in every scene, so once the play test has measured the room there is (MEASURED), it's what that room
# allows above the margin; until then, the line above. Past it, a WARNING, not an error (code_warning): the RAM speaking,
# which CI's memory route measures. Code added since, on purpose, against that room: 384 bytes for an exit landing
# Link at a spot of its own and the way back's respawn points (place-arrive-new-spawn: z_mod_place.c's .text, its
# .bss in its padding)
BUDGET["code"] = mod_memory.code_budget(BUDGET["code"])


# A scene of the mod's own (src/scenes/<name>/), its scene file and its rooms' files together: the scene file and the
# room buffer (as big as its largest room) come off the game state's heap with the objects and the collision, and the
# actors get what's left (Play_Init, z_play.c), so a scene stays well under one of the game's small towns
SCENE_BUDGET = 96 * 1024


def scene_holes(folder, mod):
    """[(piece, its hole's bytes, the piece's size)] of a scene of another game's files (src/scenes/<name>/): each
    hole is the last line of its file, zeros the patcher fills from the player's ROM, so it's counted apart from the
    scene's own bytes against SCENE_BUDGET and checked against its piece's size in src/mod_foreign.def"""
    pieces = {m.group(1): int(m.group(2), 16) for m in re.finditer(
        r"DEFINE_FOREIGN\((\w+),\s*\w+,\s*MOD_FOREIGN_SCENE,\s*\w+,\s*(0x[0-9A-Fa-f]+)\)",
        (mod / "src/mod_foreign.def").read_text())} if (mod / "src/mod_foreign.def").exists() else {}
    out = []
    for c in sorted(folder.glob("*.c")):
        for m in re.finditer(r"^u64 gMod(\w+)\[0x([0-9A-Fa-f]+) / 8\] = \{ 0 \};$", c.read_text(), re.M):
            piece = next((p for p in pieces if "".join(w.capitalize() for w in p.split("_")) == m.group(1)), m.group(1))
            out.append((piece, int(m.group(2), 16), pieces.get(piece, -1)))
    return out


def sizes(obj):
    """[text, data, rodata, bss] of an ELF32 big-endian object, from its allocated sections"""
    elf = obj.read_bytes()
    shoff, = struct.unpack_from(">I", elf, 0x20)
    shentsize, shnum = struct.unpack_from(">HH", elf, 0x2E)
    out = [0, 0, 0, 0]
    for i in range(shnum):
        _, kind, flags, _, _, size = struct.unpack_from(">IIIIII", elf, shoff + i * shentsize)
        if not (flags & SHF_ALLOC) or kind >= SHT_LOPROC:  # .reginfo and the like aren't loaded
            continue
        if kind == SHT_NOBITS:
            out[3] += size
        elif flags & SHF_EXECINSTR:
            out[0] += size
        elif flags & SHF_WRITE:
            out[1] += size
        else:
            out[2] += size
    return out


def relocations(obj):
    """The relocations an overlay of this one object keeps, as tools/fado (the build's) counts them: those of its .text,
    .data and .rodata against a symbol it defines. One against a symbol it doesn't define (a call into the code
    segment, gSaveContext) is resolved as the ELF is linked and costs the overlay nothing"""
    data = Path(obj).read_bytes()
    shoff, = struct.unpack_from(">I", data, 0x20)
    shentsize, shnum, shstrndx = struct.unpack_from(">HHH", data, 0x2E)
    headers = [struct.unpack_from(">IIIIIIIIII", data, shoff + i * shentsize) for i in range(shnum)]
    names = headers[shstrndx][4]

    def name(h):
        start = names + h[0]
        return data[start:data.index(b"\0", start)].decode()

    total = 0
    for h in headers:
        if h[1] != 9 or name(headers[h[7]]) not in (".text", ".data", ".rodata"):  # SHT_REL, of fado's three sections
            continue
        symtab = headers[h[6]]
        for at in range(h[4], h[4] + h[5], 8):
            info, = struct.unpack_from(">I", data, at + 4)
            shndx, = struct.unpack_from(">H", data, symtab[4] + (info >> 8) * 16 + 14)
            if shndx != 0:  # SHN_UNDEF: not the object's own
                total += 1
    return total


def overlay_table(obj):
    """The bytes of the table fado writes for an overlay of this object (its .ovl section): the four sections' sizes,
    the count, a word a relocation, padded so that with the table's own offset after it the words come in fours"""
    return 4 * ((relocations(obj) + 6 + 3) // 4 * 4)


def linked_size(objs):
    """An overlay's bytes in RAM as the linker and tools/fado lay it out: each object's sections 16-byte aligned, and
    the relocation table fado writes for it (the map's segment size, exactly)"""
    return sum(sum(mod_memory.align16(n) for n in sizes(obj)) + overlay_table(obj) for obj in objs)


def scenario_warnings(now_code, now_overlays):
    """The room each measured scenario has now (mod_memory.scenario_room), printed, and a WARNING for each gone below
    the margin, naming what grew (never an error: the code segment's growth is in it, and the user's "no main code
    limit" makes that a warning; CI's memory route is the test that fails)"""
    rooms = mod_memory.scenario_room(now_code, now_overlays)
    if not rooms:
        print("== no per-scenario measurement yet (mod_memory.py --measured): each scenario's room isn't checked")
        return []
    name, room, _ = rooms[0]
    # (The route's own lowest, read at any frame, can be below every scenario's: the tightest is the lower of the two)
    route = mod_memory.route_room(now_code)
    if route is not None and route[1] < room:
        name, room = route
    print(f"== the tightest measured moment now: {name}, {room} bytes above the margin (its largest free block then, "
          "less the code segment's growth and its own overlays' since the measurement)")
    out = []
    for name, room, grown in rooms:
        if room < 0:
            parts = ", ".join(f"{what} {size:+}" for what, size in grown.items() if size)
            out.append(f"{name}: {-room} bytes into the margin by the measurement ({parts or 'nothing grew'}). That's "
                       "the RAM speaking (streamed looks and Player's overlay aren't in this sum; check_memory.py's "
                       "floor sees Player's with the map); CI's memory route is the real test. Make room, or measure "
                       "again (a CI run, tools/mod_memory.py --measured)")
    return out


def code_warning(size, budget):
    """The code segment against its budget: a note of the room left, or past it a WARNING (never an error: the budget is
    the RAM an emulator has as much of as the console, and CI's memory route is the real test)"""
    measured = mod_memory.MEASURED
    if measured is None:
        if size <= budget:
            return []
        return [f"code is {size} bytes, {size - budget} past its line in tools/check_sizes.py ({budget}), and the "
                "room the game has isn't measured yet: every byte of it comes off the actors' heap in every scene. "
                "The play test's memory route (CI) is the real test; tools/mod_memory.py --measured reads a run in"]
    room = mod_memory.headroom()
    over = size - budget
    if over <= 0:
        print(f"== the code segment: {-over} bytes under its memory budget ({budget}: the code measured by "
              f"{measured['run'].split(',')[0]}, {measured['code']}, and the {room} bytes above the margin then)")
        return []
    # (Past the budget, the measured room above the margin is gone: the largest free block at the measurement's worst
    # moment would be `over` bytes into the margin)
    return [f"code is {size} bytes, {over} past its memory budget of {budget} (tools/mod_memory.py: {measured['code']} "
            f"measured by {measured['run']}, plus the {room} bytes the actors' heap had above the {mod_memory.MARGIN}-"
            "byte margin then). Every byte comes off the actors' heap in every scene, so by that measurement the "
            f"largest free block at the worst moment is now about {over} bytes into the margin. At risk first is where "
            f"it was tightest ({measured['at'] or 'not named by the run'}), then the rest of the memory route. "
            "check.sh passes (no main code limit: an emulator has the same 8 MB as the console with the Expansion "
            "Pak); CI's memory route is the real test, its floor failing a run that's short. Make room, or measure "
            "again (a CI run or scripts/measure.sh, tools/mod_memory.py --measured)"]


def main():
    mod = Path(sys.argv[1])
    objs = Path(sys.argv[2])
    # Objects measured in place of the dir's (a list's file as the trial compiles it, with a line in its table)
    instead = {Path(o).name: Path(o) for o in sys.argv[3:]}
    parts = {}
    for c in sorted((mod / "src/code").glob("*.c")):
        if not c.name.endswith(".inc.c"):
            parts.setdefault("code", []).append(objs / (c.stem + ".o"))
    for ovl in sorted((mod / "src/overlays/actors").glob("ovl_*")):
        for c in sorted(ovl.glob("*.c")):
            if not c.name.endswith(".inc.c"):
                parts.setdefault(ovl.name, []).append(objs / (c.stem + ".o"))

    # The mod's own objects, each its own file (its folder's .c, linked alone at segment 6)
    for folder in sorted((mod / "src/objects").glob("object_mod_*")) if (mod / "src/objects").is_dir() else []:
        parts[folder.name] = [objs / (c.stem + ".o") for c in sorted(folder.glob("*.c"))]

    holes = {}
    for folder in sorted((mod / "src/scenes").glob("*")) if (mod / "src/scenes").is_dir() else []:
        parts[f"scene {folder.name}"] = [objs / (c.stem + ".o") for c in sorted(folder.glob("*.c"))]
        holes[f"scene {folder.name}"] = scene_holes(folder, mod)

    errors = []
    warnings = []
    now_code, now_overlays = None, {}
    print(f"   {'':24} {'text':>8} {'data':>8} {'rodata':>8} {'bss':>8} {'total':>8} {'budget':>8}")
    for name, files in parts.items():
        total = [0, 0, 0, 0]
        for f in files:
            total = [a + b for a, b in zip(total, sizes(instead.get(f.name, f)))]
        size = sum(total)
        hole = sum(n for _, n, _ in holes.get(name, []))
        for piece, n, want in holes.get(name, []):
            print(f"   {'':24} the hole of {piece}: {n} bytes, filled from the player's ROM")
            if n != want:
                errors.append(f"{name}'s hole for {piece} is {n} bytes, its piece {want} (src/mod_foreign.def): "
                              "run tools/kit.py scene-files again")
        size -= hole
        if name == "code":
            now_code = size
        elif name.startswith("ovl_") and all(f.exists() for f in files):
            now_overlays[name] = linked_size(files)
        budget = BUDGET.get(name, SCENE_BUDGET if name.startswith("scene ") else None)
        print(f"== {name:24} " + " ".join(f"{n:8}" for n in total) + f" {size:8} {budget or '-':>8}")
        if budget is None:
            errors.append(f"{name} has no budget: give it one in BUDGET, about 10% above its size")
        elif name == "code":
            warnings += code_warning(size, budget)
        elif size > budget:
            errors.append(f"{name} is {size} bytes, past its budget of {budget}: make it smaller, or raise its "
                          "budget on purpose (tools/check_sizes.py)")
    for name in BUDGET:
        if name not in parts:
            errors.append(f"{name} has a budget but no longer exists: remove its line")
    if now_code is not None:
        warnings += scenario_warnings(now_code, now_overlays)
    for w in warnings:
        print(f"WARNING: size budget: {w}", file=sys.stderr)
    for e in errors:
        print(f"error: size budget: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
