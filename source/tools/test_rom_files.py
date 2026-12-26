#!/usr/bin/env python3
"""
tools/check_rom_files.py's rules on two tiny ROM images the test makes (no ROM): a three-file dmadata, an object, a
scene whose room list names its room, and a file the mod adds. A scene whose room moved passes; a room list naming
another room, an added file no spec include names, a changed object byte and a stray overlay's new size fail.

Usage: test_rom_files.py
"""

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_rom_files as crf  # noqa: E402


def scene(rooms):
    """A scene file: a room list command, the end command, then the list (ROM start, end per room)"""
    header = struct.pack(">BBHI", crf.CMD_ROOM_LIST, len(rooms), 0, 0x02000010)
    header += struct.pack(">BBHI", crf.CMD_END, 0, 0, 0)
    return header + b"".join(struct.pack(">II", s, e) for s, e in rooms)


def rom(files, room_pad=0, room_name="SC_room_00"):
    """A ROM image: files in order, the dmadata second; the scene's room list filled in from where its room landed.
    room_pad moves everything from the scene on (as the mod's files before the scenes do)"""
    names = ["makerom", "dmadata"] + [n for n, _ in files]
    dmaSize = 16 * (len(names) + 1)
    offsets, at = {}, 0
    sizes = {"makerom": 0x10, "dmadata": dmaSize, **{n: len(d) for n, d in files}}
    for n in names:
        if n == "SC":
            at += room_pad
        offsets[n] = at
        at += (sizes[n] + 15) & ~15
    data = bytearray(at)
    for n, d in files:
        if n == "SC":
            target = offsets[room_name]
            d = scene([(target, target + sizes[room_name])])
        data[offsets[n]:offsets[n] + len(d)] = d
    for i, n in enumerate(names):
        data[0x10 + 16 * i:0x20 + 16 * i] = struct.pack(">IIII", offsets[n], offsets[n] + sizes[n], offsets[n], 0)
    return crf.Rom(bytes(data), names, 0x10)


def run(base, built, added=(), patched=()):
    return crf.compare(base, built, set(added), set(patched))


def main():
    room = b"ROOM" * 8
    other = b"ROOO" * 8
    files = [("obj_a", b"\x01\x02\x03\x04" * 4), ("ovl_X", b"\0" * 32), ("SC", scene([(0, 0)])),
             ("SC_room_00", room), ("SC_room_01", other)]
    base = rom(files)
    failures = []

    def expect(what, result, ok, needle=None):
        counts, fails = result
        if ok and fails:
            failures.append(f"{what}: expected a pass, got {fails}")
        if not ok and not any(needle in f for f in fails):
            failures.append(f"{what}: expected a failure naming {needle!r}, got {fails or 'a pass'}")

    expect("the same ROM", run(base, rom(files)), True)
    moved = rom(files + [("mod_thing", b"MOD!" * 4)], room_pad=0x40)
    expect("a room moved, a file added that a spec include names", run(base, moved, added=["mod_thing"]), True)
    counts, _ = run(base, moved, added=["mod_thing"])
    if counts["scenes by room"] != 1 or counts["room entries"] != 1 or counts["added"] != 1:
        failures.append(f"a room moved: counted {counts}")
    expect("a room list naming another room", run(base, rom(files, room_name="SC_room_01")), False, "SC: (b)")
    expect("an added file no spec include names", run(base, moved), False, "mod_thing: (g)")
    changed = [(n, b"\x01\x02\x03\x05" + d[4:] if n == "obj_a" else d) for n, d in files]
    expect("a changed object byte", run(base, rom(changed)), False, "obj_a: (a)")
    ram = [(n, struct.pack(">I", 0x80123456) + d[4:] if n == "obj_a" else d) for n, d in files]
    ramBuilt = [(n, struct.pack(">I", 0x80123466) + d[4:] if n == "obj_a" else d) for n, d in files]
    expect("a RAM address word", run(rom(ram), rom(ramBuilt)), True)
    grown = [(n, d + b"\0" * 16 if n == "ovl_X" else d) for n, d in files]
    expect("an overlay the patch doesn't touch changes size", run(base, rom(grown)), False, "ovl_X: (f)")
    expect("an overlay the patch touches changes size", run(base, rom(grown), patched=["ovl_X"]), True)
    expect("a file of the game's gone", run(base, rom(files[:-1])), False, "SC_room_01: (g)")
    for f in failures:
        print(f"error: {f}", file=sys.stderr)
    if failures:
        sys.exit(1)
    print("== the built-ROM check passes a moved room, a RAM word and a named added file, and fails the rest")


if __name__ == "__main__":
    main()
