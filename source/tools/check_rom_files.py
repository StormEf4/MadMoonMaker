#!/usr/bin/env python3
"""
The built ROM's files against the base ROM's, by name: nothing of the shipped game changes but what the mod means to
change. Run by scripts/build.sh after the game is compiled, and by scripts/check.sh when a built ROM is there (CI's
Check has none and skips it). Prints names and numbers only, never a byte of the game.

Base: baseroms/n64-us/baserom-decompressed.z64, its files named by baseroms/n64-us/segments.csv (one per dmadata
entry, in order). Built: build/n64-us/mm-n64-us.z64, named by the preprocessed build/n64-us/spec's segments that
aren't NOLOAD. Each dmadata is read where the game reads it (the built map's _dmadataSegmentRomStart; the base's
config.yml dmadata_start). The rules, for each name:

(a) a file of the game's is byte for byte the base's, unless a rule below says otherwise;
(b) a scene file (one with a <name>_room_00 beside it): each entry of each room list (command 0x04, in the main header and the alternate headers
    of 0x18) names the same room, with the same size, from its own ROM's dmadata (the mod's files come before the
    scenes in the ROM, so every room's address moved); the rest byte for byte;
(c) a word that's a RAM address (0x80000000-0x807FFFFF) in both files is passed, and counted (a pointer into the code
    segment, which grew);
(d) Audioseq: each of the game's sequences but 0 (the mod's sound effects: check_sfx.py's job) by its
    Sequence_N_Start/_End in build/n64-us/mm-n64-us.map, against the base at the offset the same contiguous order gives;
    Audiobank and Audiotable may be longer only past their base (the mod's soundfont and samples come last);
(e) message_data_static: each of the game's messages by its _message_0xNNNN symbol (build/.../message_data_static.o),
    at the same offset before the mod's block (assets/text/mod_message_data.h's ids) and shifted by it after;
(f) code, boot, makerom, dmadata and every ovl_* aren't compared byte for byte: they're the patch's and the relinker's,
    which the compile checks cover. An overlay the patch doesn't touch (patches/*.patch's '+++ b/src/overlays/.../ovl_X/')
    keeps its size, which catches a stray edit;
(g) every file added is named by a line of the decomp's spec/mod_*.inc, and none of the game's is gone.

Usage: check_rom_files.py <decomp dir> [mod dir]   ('skipped' and exit 0 without a built ROM or the base)
"""

import re
import struct
import subprocess
import sys
from pathlib import Path

NOT_COMPARED = ("code", "boot", "makerom", "dmadata")
RAM = (0x80000000, 0x80800000)
# Scene header commands (z64scene.h): the room list, the alternate headers' list and the header's end
CMD_ROOM_LIST, CMD_ALTERNATE_HEADERS, CMD_END = 0x04, 0x18, 0x14


class Rom:
    """A ROM's files by name: data, and the name of the file at a (start, end)"""

    def __init__(self, data, names, dma_offset):
        self.data, self.names, self.entries = data, names, []
        offset = dma_offset
        while offset + 16 <= len(data):
            start, end = struct.unpack(">II", data[offset:offset + 8])
            if end == 0:
                break
            self.entries.append((start, end))
            offset += 16
        if len(self.entries) != len(names):
            raise ValueError(f"{len(self.entries)} dmadata entries but {len(names)} names")
        self.byName = dict(zip(names, self.entries))
        self.byRange = {e: n for n, e in zip(names, self.entries)}

    def file(self, name):
        start, end = self.byName[name]
        return self.data[start:end]


def scene_room_lists(data):
    """The offsets of every room list entry (8 bytes: ROM start, end) in a scene file, from its headers"""
    def header(offset, seen):
        if offset in seen:
            return []
        seen.add(offset)
        entries, alternates = [], []
        for _ in range(64):
            if offset + 8 > len(data) or data[offset] > 0x1F:
                return []  # not a header: the alternate list was read too far
            cmd, arg = data[offset], data[offset + 1]
            addr = struct.unpack(">I", data[offset + 4:offset + 8])[0]
            if cmd == CMD_END:
                break
            if cmd == CMD_ROOM_LIST and addr >> 24 == 2:
                entries += [(addr & 0xFFFFFF) + 8 * i for i in range(arg)]
            if cmd == CMD_ALTERNATE_HEADERS and addr >> 24 == 2:
                alternates.append(addr & 0xFFFFFF)
            offset += 8
        for listAt in alternates:
            for i in range(32):
                at = listAt + 4 * i
                if at + 4 > len(data):
                    break
                ptr = struct.unpack(">I", data[at:at + 4])[0]
                if ptr == 0:
                    continue
                if ptr >> 24 != 2 or (ptr & 0xFFFFFF) >= len(data) or ptr & 3:
                    break
                entries += header(ptr & 0xFFFFFF, seen)
        return entries
    return sorted(set(e for e in header(0, set()) if e + 8 <= len(data)))


def ram_words(a, b):
    """Differing words of two files of one size: (RAM-address words in both, other differences)"""
    ram = other = 0
    for i in range(0, len(a) - len(a) % 4, 4):
        if a[i:i + 4] != b[i:i + 4]:
            wa, wb = struct.unpack(">II", a[i:i + 4] + b[i:i + 4])
            if RAM[0] <= wa < RAM[1] and RAM[0] <= wb < RAM[1]:
                ram += 1
            else:
                other += 1
    if len(a) % 4 and a[-(len(a) % 4):] != b[-(len(a) % 4):]:
        other += 1
    return ram, other


def compare(base, built, added_ok, patched_overlays, sequences=None, messages=None):
    """counts, failures (each 'name: rule: what'). sequences: [(number, start, end)] of the built Audioseq in order (the
    mod's own unnumbered ones left out); messages: ([(offset, id)] of the built message_data_static in order, the mod's
    ids)"""
    counts = {"identical": 0, "scenes by room": 0, "room entries": 0, "RAM words": 0, "sequences": 0, "messages": 0,
              "overlays": 0, "added": 0, "not compared": 0}
    fails = []
    for name in base.names:
        if name not in built.byName:
            fails.append(f"{name}: (g) a file of the game's is gone from the built ROM")
    for name in built.names:
        if name not in base.byName:
            if name in added_ok:
                counts["added"] += 1
            else:
                fails.append(f"{name}: (g) added, but no line of spec/mod_*.inc names it")
    for name in base.names:
        if name not in built.byName:
            continue
        a, b = base.file(name), built.file(name)
        sizes = f"{len(a)} bytes in the base, {len(b)} built"
        if name in NOT_COMPARED:
            counts["not compared"] += 1
            continue
        if name.startswith("ovl_"):
            counts["overlays"] += 1
            if name not in patched_overlays and len(a) != len(b):
                fails.append(f"{name}: (f) an overlay the patch doesn't touch changed size ({sizes})")
            continue
        if a == b:
            counts["identical"] += 1
            continue
        if name == "Audioseq" and sequences is not None:
            fails += [f"Audioseq: (d) {f}" for f in compare_sequences(a, b, sequences, counts)]
            continue
        if name in ("Audiobank", "Audiotable") and len(b) > len(a):
            if b[:len(a.rstrip(b"\0"))] != a.rstrip(b"\0"):
                fails.append(f"{name}: (d) the game's part differs (the mod's soundfont and samples go after it: "
                             f"{sizes})")
            else:
                counts["identical"] += 1
            continue
        if name == "message_data_static" and messages is not None:
            fails += [f"message_data_static: (e) {f}" for f in compare_messages(a, b, *messages, counts)]
            continue
        if len(a) != len(b):
            fails.append(f"{name}: (a) its size changed ({sizes})")
            continue
        rule = "(a)"
        if name + "_room_00" in base.byName:
            a, b = bytearray(a), bytearray(b)
            entriesA, entriesB = scene_room_lists(a), scene_room_lists(b)
            if entriesA != entriesB:
                fails.append(f"{name}: (b) its room lists aren't where the base's are")
                continue
            bad = 0
            for at in entriesA:
                ra, rb = struct.unpack(">II", a[at:at + 8]), struct.unpack(">II", b[at:at + 8])
                na, nb = base.byRange.get(ra), built.byRange.get(rb)
                if na is None or na != nb or ra[1] - ra[0] != rb[1] - rb[0]:
                    bad += 1
                a[at:at + 8] = b[at:at + 8] = bytes(8)
            if bad:
                fails.append(f"{name}: (b) {bad} of its {len(entriesA)} room list entries name another room")
                continue
            counts["scenes by room"] += 1
            counts["room entries"] += len(entriesA)
            rule = "(b)"
            if a == b:
                continue
        ram, other = ram_words(a, b)
        if other:
            fails.append(f"{name}: {rule} {other} words differ from the base's ({sizes})")
        else:
            counts["RAM words"] += ram
    return counts, fails


def compare_sequences(a, b, sequences, counts):
    """The game's sequences but 0, each against the base where the same contiguous order puts it"""
    fails = []
    game = [(n, s, e) for n, s, e in sequences if n != 0]
    offset = len(a) - sum(e - s for _, s, e in game)
    if offset < 0:
        return [f"the game's sequences are {-offset} bytes longer than the base's whole Audioseq"]
    for n, s, e in game:
        if b[s:e] != a[offset:offset + e - s]:
            fails.append(f"sequence {n} differs from the base's ({e - s} bytes)")
        else:
            counts["sequences"] += 1
        offset += e - s
    return fails


def compare_messages(a, b, symbols, mod_ids, counts):
    """The game's messages, each by its symbol: at its offset before the mod's block, shifted by the block after it"""
    order = [i for _, i in symbols]
    mod = [k for k, i in enumerate(order) if i in mod_ids]
    if mod and mod != list(range(mod[0], mod[-1] + 1)):
        return ["the mod's messages aren't one block"]
    shift = (symbols[mod[-1] + 1][0] if mod and mod[-1] + 1 < len(symbols) else len(b)) - symbols[mod[0]][0] \
        if mod else 0
    fails = []
    for k, (offset, textId) in enumerate(symbols):
        if textId in mod_ids:
            continue
        end = symbols[k + 1][0] if k + 1 < len(symbols) else len(b)
        at = offset if not mod or k < mod[0] else offset - shift
        if b[offset:end] != a[at:at + end - offset]:
            fails.append(f"message 0x{textId:04X} differs from the base's ({end - offset} bytes)")
        else:
            counts["messages"] += 1
    return fails


def spec_names(spec):
    """The segments' names in a spec, NOLOAD ones left out"""
    names, name, noload = [], None, False
    for line in spec.splitlines():
        line = line.strip()
        if line == "beginseg":
            name, noload = None, False
        elif line.startswith("name "):
            name = line.split('"')[1]
        elif line.startswith("flags") and "NOLOAD" in line:
            noload = True
        elif line == "endseg" and not noload:
            names.append(name)
    return names


def main():
    decomp = Path(sys.argv[1])
    mod = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent
    baseRom = decomp / "baseroms/n64-us/baserom-decompressed.z64"
    builtRom = decomp / "build/n64-us/mm-n64-us.z64"
    for path in (baseRom, builtRom):
        if not path.exists():
            print(f"(skipped: no {'built ROM' if path == builtRom else 'decompressed base ROM'}, {path})")
            return
    mapText = (decomp / "build/n64-us/mm-n64-us.map").read_text()
    dmaBuilt = int(re.search(r"^\s+0x([0-9a-f]+)\s+_dmadataSegmentRomStart\b", mapText, re.M).group(1), 16)
    config = (decomp / "baseroms/n64-us/config.yml").read_text()
    m = re.search(r"^dmadata_start:\s*(0x[0-9A-Fa-f]+)", config, re.M)
    dmaBase = int(m.group(1), 16) if m else dmaBuilt
    baseNames = [line.split(",")[0] for line in
                 (decomp / "baseroms/n64-us/segments.csv").read_text().splitlines()[1:] if line.strip()]
    base = Rom(baseRom.read_bytes(), baseNames, dmaBase)
    built = Rom(builtRom.read_bytes(), spec_names((decomp / "build/n64-us/spec").read_text()), dmaBuilt)

    addedOk = set()
    for inc in (decomp / "spec").glob("mod_*.inc"):
        addedOk |= set(re.findall(r'^\s*name\s+"([^"]+)"', inc.read_text(), re.M))
    patched = set()
    for patch in (mod / "patches").glob("*.patch"):
        patched |= set(re.findall(r"^\+\+\+ b/src/overlays/(?:[^\n]*/)?(ovl_[^/\n]+)/", patch.read_text(), re.M))

    ends = {}
    for value, number, kind in re.findall(r"^\s+0x([0-9a-f]+)\s+Sequence_(\d+)_(Start|End)$", mapText, re.M):
        ends.setdefault(int(number), {})[kind] = int(value, 16)
    sequences = sorted(((n, v["Start"], v["End"]) for n, v in ends.items()), key=lambda s: s[1])

    nm = subprocess.run(["mips-linux-gnu-nm", "-n", str(decomp / "build/n64-us/assets/text/message_data_static.o")],
                        capture_output=True, text=True, check=True).stdout
    symbols = [(int(o, 16), int(i, 16)) for o, i in re.findall(r"^([0-9a-f]+) \w _message_(0x[0-9A-Fa-f]+)$", nm,
                                                                  re.M)]
    modIds = {int(i, 16) for i in re.findall(r"DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)",
                                              (decomp / "assets/text/mod_message_data.h").read_text())}

    counts, fails = compare(base, built, addedOk, patched, sequences, (symbols, modIds))
    for f in fails:
        print(f"error: {f}", file=sys.stderr)
    if fails:
        print(f"error: {len(fails)} of the built ROM's files differ from the base's where nothing explains it "
              "(tools/check_rom_files.py; a ROM built before the mod's last change: scripts/build.sh again)", file=sys.stderr)
        sys.exit(1)
    print(f"== {len(base.names)} files of the game's, {len(built.names)} built: {counts['identical']} identical, "
          f"{counts['scenes by room']} scenes by room ({counts['room entries']} entries), {counts['RAM words']} RAM "
          f"word(s), {counts['sequences']} sequences, {counts['messages']} messages; {counts['overlays']} overlays by "
          f"size, {counts['not compared']} not compared (code, boot, makerom, dmadata); {counts['added']} added")


if __name__ == "__main__":
    main()
