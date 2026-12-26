#!/usr/bin/env python3
"""
Ocarina of Time's creatures and bosses as Majora's Mask can run them (maker/README.md, "Ocarina of Time's creatures"):
writes maker/makerkit/oot_actors.json, for each of them the places in its own code (its overlay, a file of the player's
Ocarina ROM) that hold a number Majora's Mask has another of, and what goes there: where a structure's field is, a
constant, and by name, the function a call goes to, an asset, an actor or an object. Places, numbers and names only,
nothing of the ROM's: makerkit (oot_actors.py) makes the program that changes a player's own copy out of it.

    python3 -I maker/oot/make_actors.py --decomp OOT_DECOMP [--mm MM_DECOMP] [--work DIR] [--only NAME,...] [--check]

OOT_DECOMP is a checkout of the public decomp (zeldaret/oot), built for its version ntsc-1.0 (`make VERSION=ntsc-1.0`,
from your own ROM: "OK"); MM_DECOMP the runtime's own copy of Majora's Mask's, built (maker/build-runtime.sh's: the one
maker/out/scratch.txt names, by default). Run by hand when a name or a structure changes (actor_names.py,
actor_shim.py, mod_maker_ocarina.h), and the list is committed, so no build needs the decomps. --only makes those and
leaves the others' lines as they are; --check writes nothing, and fails if the list would change.

How: the creature's source is compiled with the compiler the games were built with, once more, against headers whose
structures and constants are Majora's Mask's (actor_shim.py). What comes out is the ROM's code word for word but for
numbers, and it's refused if anything else differs. So the list says all of the difference: the ROM's own copy with
these numbers is what the compiler would have made for Majora's Mask.
"""

import argparse
import json
import os
import re
import struct
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAKER = HERE.parent
sys.path[:0] = [str(HERE), str(MAKER.parent / "tools")]

import actor_names  # noqa: E402
import actor_shim  # noqa: E402

OUT = MAKER / "makerkit/oot_actors.json"
CALLS = MAKER / "runtime/src/mod_maker_ocarina_calls.def"
J, HI, LO, WORD = 4, 5, 6, 2  # A relocation's kinds (R_MIPS_26, _HI16, _LO16, _32)
JUMPS = (2, 3)
ORI, LUI = 0x0D, 0x0F
ADDIU_FROM_ZERO = 0x09 << 5  # `li` of a small number: the instruction and its register that's always 0
BRANCHES, COP1 = (1, 4, 5, 6, 7, 20, 21, 22, 23), 17
# An instruction's kinds whose low half is no number to change: registers', a branch's
NO_NUMBER = (0, 1, 4, 5, 6, 7, 16, 17, 18, 20, 21, 22, 23)
OBJECT_SEGMENT = 6
DMADATA = 0x7430  # Ocarina's file table, in its ROM (US 1.0)
PROFILE_INSTANCE = 0xC  # Where in an actor's profile its size in memory is
SHARED = KEEP, _ = 4, 5  # gameplay_keep, always there; gameplay_dangeon_keep
SECTIONS = (".text", ".data", ".rodata")


class Fails(Exception):
    pass


def fits(old, new):
    """Whether two pieces of code are one but for their numbers (the empty instructions they're padded with aside)"""
    old, new = (re.sub(rb"(?:\0{4})+$", b"", c + bytes(-len(c) % 4)) for c in (old, new))
    if len(old) != len(new):
        return False
    for (a,), (b,) in zip(struct.iter_unpack(">I", old), struct.iter_unpack(">I", new)):
        kind = a >> 26
        if a != b and (kind != b >> 26 or kind not in JUMPS and (a >> 16 != b >> 16 or kind in NO_NUMBER)):
            return False
    return True


def fitted(shim, actor):
    """(the actor as its ROM has it, {ways: the actor compiled, and compiled once more with the far part of PlayState
    FURTHER on}, {a function's name: the ways it fits})"""
    original = shim.original(actor)
    wanted, compiled, ways = original.functions(), {}, {}
    for way in range(1 << len(actor_shim.MIRRORS)):
        compiled[way] = shim.compiled(actor, way), shim.compiled(actor, way, actor_shim.FURTHER)
        for name, (_at, code) in compiled[way][0].functions().items():
            if name in wanted and name not in ways and fits(wanted[name][1], code):
                ways[name] = way
        if len(ways) == len(wanted):
            break
    else:
        raise Fails(f"{actor}: {', '.join(n for n in wanted if n not in ways)} can't be Majora's Mask's by its numbers alone")
    for section in SECTIONS + (".bss",):
        if section != ".text" and len(original.data(section)) != len(compiled[0][0].data(section)):
            raise Fails(f"{actor}: its {section} is another size")
    return original, compiled, ways


def named_words(elf, section):
    """{a word's place in the section: (its relocation's kind, the symbol's name, what's added to it, whether it's the
    file's own: then the name is where it is, the function or the section and the place in it)}"""
    data, out, high = elf.data(section), {}, {}
    functions = sorted((at, name) for name, (at, _code) in elf.functions().items())
    relocations = elf.relocations(section)
    for i, (at, symbol, kind) in enumerate(relocations):
        name, value, own, _type = elf.symbols[symbol]
        word, = struct.unpack_from(">I", data, at)
        if kind == J:
            add = (word & 0x03FFFFFF) << 2
        elif kind == WORD:
            add = word
        elif kind == HI:  # (what's added is its own half and the half of the first low one after it of its symbol)
            low = next(a for a, s, k in relocations[i:] if k == LO and s == symbol)
            high[symbol] = word << 16
            add = high[symbol] + struct.unpack_from(">h", data, low + 2)[0] & 0xFFFFFFFF
        else:
            add = high[symbol] + struct.unpack_from(">h", data, at + 2)[0] & 0xFFFFFFFF
        if own:
            name, add = elf.sections[own][10], value + add
            if name == ".text":  # (a function's own places are its code's: only which one it is)
                name, add = max(f for f in functions if f[0] <= add)[1], 0
        out[at] = (kind, name, add, bool(own))
    return out


class Actors:
    def __init__(self, shim, rom_files):
        self.shim = shim
        self.symbols = actor_shim.Elf((shim.oot / "build/ntsc-1.0/oot-ntsc-1.0.elf").read_bytes()).addresses()
        self.mm_symbols = actor_shim.Elf((shim.mm / "build/n64-us/mm-n64-us.elf").read_bytes()).addresses()
        self.rows = rom_files  # {a file's name: its row of Ocarina's file table}
        self.native = set(re.findall(r"DEFINE_ACTOR\w*\(.*?(ACTOR_\w+)", (
            shim.mm / "include/tables/actor_table.h").read_text()))
        self.listed = {f"ACTOR_{a.upper()}" for a in actor_names.ACTORS}
        self.host = set(re.findall(r"^OCARINA_CALL\((\w+)\)", CALLS.read_text(), re.M))
        self.odd = self._odd_calls()

    def _odd_calls(self):
        """The functions of one name in both games whose arguments the two say otherwise"""
        def declared(root):
            out = {}
            for path in sorted((root / "include").rglob("*.h")):
                text = re.sub(r"/\*.*?\*/|//[^\n]*", "", path.read_text(errors="replace"), flags=re.S)
                for m in re.finditer(r"^(?!#|typedef|static|extern)(\w[\w \*]*?[\s\*])(\w+)"
                                     r"\(([^;{}()]*(?:\([^()]*\)\([^()]*\)[^;{}()]*)*)\);", text, re.M):
                    given = [re.sub(r"\s+", " ", re.sub(r"\b(struct|const|volatile|enum)\b ?", "", a)).strip()
                             for a in m[3].split(",")]
                    kinds = [re.sub(r"^(.*?[\*\s])\w+(\[\w*\])?$", lambda k: k[1] + ("*" if k[2] else ""), a)
                             if " " in a else a for a in given]
                    out.setdefault(m[2], [k.replace(" ", "").replace("LinkAnimation", "PlayerAnimation") for k in kinds])
            return out
        theirs, ours = declared(self.shim.oot), declared(self.shim.mm)
        return {n for n in theirs if n in ours and theirs[n] != ours[n]} - set(actor_names.SAME)

    def name_of(self, actor, name, address, called):
        """What goes where the actor's code names one of Ocarina's own things: a name of the manifest's "ocarina" list,
        or None (it stays: its object's, whose addresses are the same)"""
        if name in actor_names.FOR_ONE.get(actor, {}):
            return f"host:{actor_names.FOR_ONE[actor][name]}"
        if name in self.host:
            return f"host:{name}"
        if name in actor_names.NOTHING:
            return "host:Nothing"
        if address >> 24 == OBJECT_SEGMENT:
            return None
        known = actor_names.FUNCTIONS.get(name) or actor_names.ASSETS.get(name) or name
        if isinstance(known, int):
            return known
        if known not in self.mm_symbols:
            raise Fails(f"{actor} asks for {name}, which Majora's Mask hasn't")
        if called and known == name and name in self.odd:
            raise Fails(f"{actor} calls {name}, which takes other things in Majora's Mask")
        if address >> 24 in SHARED and self.mm_symbols[known] >> 24 not in (KEEP, address >> 24):
            raise Fails(f"{actor} asks for {name}, which is in another of Majora's Mask's files")
        return known

    def one(self, actor):
        """An actor's entry of the list"""
        original, compiled, ways = fitted(self.shim, actor)
        rom = (self.shim.oot / f"extracted/ntsc-1.0/baserom/ovl_{actor}").read_bytes()
        relocations_at = len(rom) - struct.unpack_from(">I", rom, len(rom) - 4)[0]
        text, data, rodata, bss, _count = struct.unpack_from(">5I", rom, relocations_at)
        starts = {".text": 0, ".data": text, ".rodata": text + data}
        vram = self.symbols[f"_ovl_{actor}SegmentStart"]
        edits = []  # [(the word's place, its kind, what goes there)]
        for section in SECTIONS:
            pieces = [(0, len(original.data(section)), compiled[0], 0)]
            if section == ".text":
                functions = original.functions()
                pieces = [(at, at + len(code), compiled[ways[name]], compiled[ways[name]][0].functions()[name][0])
                          for name, (at, code) in functions.items()]
            was = named_words(original, section)
            named = {id(both): named_words(both[0], section) for both in compiled.values()}
            for start, end, both, there in pieces:
                now = {k - there: v for k, v in named[id(both)].items()}
                body, far = (elf.data(section)[there:there + end - start].ljust(end - start, b"\0") for elf in both)
                body = near(body, far, set(now), f"{actor}'s {section} at {start:#x}")
                for k in range(0, len(body), 4):
                    where = starts[section] + start + k
                    old, new = struct.unpack_from(">I", rom, where)[0], struct.unpack_from(">I", body, k)[0]
                    if k in now:
                        edits += self.named(actor, where, old, was[start + k], now[k])
                    elif section == ".text":
                        edits += [(where, "half", self.number(actor, new & 0xFFFF))] if old != new else []
                    else:
                        edits += [(where + at, "data", self.number(actor, new >> shift & 0xFFFF)) for at, shift in ((0, 16), (2, 0))
                                  if old >> shift & 0xFFFF != new >> shift & 0xFFFF]
        for name, (theirs, where) in actor_names.KEPT.get(actor, {}).items():
            word, = struct.unpack_from(">I", rom, where)
            if word >> 21 != ADDIU_FROM_ZERO or word & 0xFFFF != theirs:
                raise Fails(f"{actor}: {name} isn't loaded at {where:#x} (actor_names.py's KEPT)")
            edits.append((where, "half", ("ACTOR", name)))
        profile = self.symbols[f"{actor}_Profile"] - vram
        kept, = struct.unpack_from(">I", compiled[0][0].data(".data"), profile - text + PROFILE_INSTANCE)
        return {"row": self.rows[f"ovl_{actor}"], "size": len(rom), "vram": vram, "bss": bss, "profile": profile,
                "instance": kept}, edits

    def whole(self, name):
        """An object file's entry of the list: its row, and the edits of what it borrows from the files the games share"""
        name = next(row for row in self.rows if row.lower() == name.lower())  # (object_Bb is one)
        rom = (self.shim.oot / f"extracted/ntsc-1.0/baserom/{name}").read_bytes()
        place = self.shim.oot / f"build/ntsc-1.0/assets/objects/{name}"
        if not (place / f"{name}.o").exists():  # An object in many pieces is animations alone: nobody else's names
            if any(not own for piece in place.glob("*.o")
                   for *_, own in named_words(actor_shim.Elf(piece.read_bytes()), ".data").values()):
                raise Fails(f"{name} is in pieces that borrow")
            return {"row": self.rows[name]}, []
        built, edits = actor_shim.Elf((place / f"{name}.o").read_bytes()), []
        for at, (kind, asked, add, own) in named_words(built, ".data").items():
            old, = struct.unpack_from(">I", rom, at)
            if not own and old >> 24 in SHARED:
                if kind != WORD:
                    raise Fails(f"{name} names {asked} with no whole word")
                edits += self.named(name, at, old, (kind, asked, add, own), (kind, asked, add, own))
        return {"row": self.rows[name]}, edits

    def number(self, actor, half):
        """A half of a word: its number, or (what it is, its name) for one only a project knows"""
        named = self.shim.named.get(half, half)
        if named != half and named[0] == "ACTOR":
            named = "ACTOR", actor_names.OTHERS.get(named[1], named[1])
        if named != half and named[0] == "ACTOR" and named[1] not in self.native | self.listed:
            raise Fails(f"{actor} asks for {named[1]}, which neither Majora's Mask nor the list has")
        return named

    def named(self, actor, where, old, was, now):
        """The edit of a word that names a thing (named_words': `was` in Ocarina's, `now` for Majora's Mask): none where
        the ROM's own stays (its own code's and data's, its object's)"""
        kind, name, add, own = was
        if (kind, name, own) != (now[0], now[1], now[3]):
            raise Fails(f"{actor}: {name} at {where:#x} is {now[1]} for Majora's Mask")
        if own:
            if add != now[2]:
                raise Fails(f"{actor}: a place of its own at {where:#x} is another for Majora's Mask")
            return []
        address = self.symbols[name] + add & 0xFFFFFFFF
        said = {J: old & 0xFC000000 | address >> 2 & 0x03FFFFFF, HI: old & 0xFFFF0000 | address + 0x8000 >> 16 & 0xFFFF,
                LO: old & 0xFFFF0000 | address & 0xFFFF, WORD: address}[kind]
        if said != old:
            raise Fails(f"{actor}: {name} at {where:#x} isn't where the ROM has it")
        to = self.name_of(actor, name, address, kind == J)
        if isinstance(to, int):
            to += add
            halves = {HI: [(where, "half", to + 0x8000 >> 16)], LO: [(where, "half", to & 0xFFFF)],
                      WORD: [(where, "data", to >> 16), (where + 2, "data", to & 0xFFFF)]}
            return halves[kind]
        return [(where, {J: "call", HI: "high", LO: "low", WORD: "word"}[kind], (to, now[2]))] if to else []


def _signed(word):
    """The low half of an instruction, signed"""
    return (word & 0xFFFF ^ 0x8000) - 0x8000


def _branches(word):
    """Whether an instruction is a branch (by a comparison, its likely kind, or by the float unit's mark)"""
    kind = word >> 26
    return kind in BRANCHES or kind == COP1 and word >> 21 & 31 == 8


def near(code, far, named, what):
    """A piece of code (or of its data) with what it reads of PlayState past FAR_FROM, compiled at FAR, where it is: the
    halves that aren't the same compiled FURTHER on (`far`). `named`: the places of the words that name something (their
    halves are no numbers)"""
    words, others = ([w for w, in struct.iter_unpack(">I", c)] for c in (code, far))
    away = actor_shim.FAR - actor_shim.FAR_FROM & 0xFFFF
    for i, (w, other) in enumerate(zip(words, others)):
        if w == other or 4 * i in named:
            continue
        if w >> 16 != other >> 16 or other - w != actor_shim.FURTHER or w >> 26 < 8:
            raise Fails(f"{what}: {w:#010x} at {4 * i:#x} is another of PlayState's far part than a half of an address")
        words[i] = w & 0xFFFF0000 | w - away & 0xFFFF
        if w >> 26 == ORI:  # (its half isn't added as a signed one: its `lui` is one less)
            upper = next((k for k in range(i - 1, -1, -1) if words[k] == LUI << 26 | (w >> 21 & 31) << 16 |
                          actor_shim.FAR >> 16), None)
            if upper is None:
                raise Fails(f"{what}: no upper half of the address at {4 * i:#x}")
            for k in [upper] + [j + 1 for j in range(len(words) - 1) if words[j + 1] == words[upper] and
                                _branches(words[j]) and upper < j + 1 + _signed(words[j]) <= i]:
                words[k] -= 1  # (the slot of a branch to just past it has one too)
    return struct.pack(f">{len(words)}I", *words)


def packed(edits, names):
    """The edits as the list keeps them: {what goes there: the places of it, each from the one before, in words but for
    a "d"'s, in halves}. What goes there is a letter and what it's given: "n" a number for the word's low half and "d"
    one for a half of the data; "c" a call, "h" and "l" the two halves of an address and "w" the whole of one, of a name
    by its place in the list's "names", and what's added. `names`: {a name: its place}, grown as they're asked for"""
    groups = {}
    for where, kind, what in edits:
        if kind in ("half", "data"):
            unit, key = (4, "n") if kind == "half" else (2, "d")
            key += str(what) if isinstance(what, int) else f"{what[0].lower()}:{what[1]}"
        else:
            unit, (name, add) = 4, what
            key = f"{kind[0]}{names.setdefault(name, len(names))}" + (f"+{add}" if add else "")
        groups.setdefault(key, []).append(where // unit)
    out = {}
    for key, places in sorted(groups.items()):
        places.sort()
        out[key] = [places[0]] + [b - a for a, b in zip(places, places[1:])]
    return out


def files(decomp):
    """{a file's name: its row of the ROM's file table}, each checked against the ROM's own sizes"""
    names = [line.split(",")[0] for line in (decomp / "baseroms/ntsc-1.0/segments.csv").read_text().splitlines()[1:]]
    rom = (decomp / "baseroms/ntsc-1.0/baserom-decompressed.z64").read_bytes()
    for row, name in enumerate(names):
        start, end = struct.unpack_from(">2I", rom, DMADATA + 16 * row)
        path = decomp / "extracted/ntsc-1.0/baserom" / name
        if path.exists() and path.stat().st_size != end - start:
            raise SystemExit(f"make_actors: {name} isn't row {row} of the ROM's file table")
    return {name: row for row, name in enumerate(names)}


def tables(decomp, rows):
    """Where in Ocarina's code the tables its creatures ask for by number are: what each weapon does to each kind of
    creature (sDamageTablePresets), and what a beaten one leaves (sItemDropIds, sDropQuantities)"""
    code = (decomp / "extracted/ntsc-1.0/baserom/code").read_bytes()

    def found(data, what):
        at = code.find(data)
        if at < 0 or code.find(data, at + 1) >= 0:
            raise SystemExit(f"make_actors: {what} isn't once in Ocarina's code")
        return [at, len(data)]

    def said(name):
        return re.search(rf"static u8 {name}\[\] = \{{(.*?)\}};", re.sub(r"//[^\n]*", "", (
            decomp / "src/code/z_en_item00.c").read_text()), re.S)[1]
    section = actor_shim.Elf((decomp / "build/ntsc-1.0/src/code/z_collision_btltbls.o").read_bytes()).data(".data")
    kinds = len(re.findall(r"^    \{ \{$", (decomp / "src/code/z_collision_btltbls.c").read_text(), re.M))
    counts = found(bytes(int(n) for n in re.findall(r"\d+", said("sDropQuantities"))), "the table of how many are left")
    ids = len(re.findall(r"ITEM00_\w+", said("sItemDropIds")))
    if ids != counts[1] or ids % 16:
        raise SystemExit("make_actors: the tables of what's left aren't as they were")
    return {"row": rows["code"], "damage": found(section[:32 * kinds], "the table of what weapons do"),
            "drop_ids": [counts[0] - ids, ids], "drop_counts": counts}


def layout(shim):
    """What the list was made for, to be the runtime's: the sizes and places a kit's change could move"""
    asked = {"sizeof(PlayState)": "sizeof(PlayState)", "sizeof(Player)": "sizeof(Player)",
             "offsetof(SaveContext, ocarina)": "__builtin_offsetof(SaveContext,ocarina)"}
    return actor_shim.probe(shim.mm_args, actor_shim.MM_HEADERS, asked)


def written(made):
    """The list as its file has it: an actor's places a line each"""
    text = json.dumps({**made, "actors": {}}, separators=(",", ":"))
    actors = []
    for name, entry in made["actors"].items():
        edits = ",\n".join(f"   {json.dumps(k)}:{json.dumps(v, separators=(',', ':'))}" for k, v in entry["edits"].items())
        head = json.dumps({**entry, "edits": {}}, separators=(",", ":"))
        actors.append(f"  {json.dumps(name)}:{head[:-2]}\n{edits}}}}}")
    return text[:-2] + "\n" + ",\n".join(actors) + "\n}}\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--decomp", required=True, type=Path)
    parser.add_argument("--mm", type=Path)
    parser.add_argument("--work", type=Path, default=Path(tempfile.gettempdir()) / "maker-ocarina-actors")
    parser.add_argument("--only")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    mm = args.mm or Path((MAKER / "out/scratch.txt").read_text().strip()) / "decomp"
    actors = actor_names.ACTORS
    shim = actor_shim.Shim(args.decomp, mm, args.work, actors)
    rows = files(args.decomp)
    made = Actors(shim, rows)
    old = json.loads(OUT.read_text()) if OUT.exists() else {"actors": {}}
    names, out, left = {}, {}, []
    def one(actor):
        try:
            return made.one(actor)
        except (Fails, actor_shim.Fails) as e:
            return None, e
    with ThreadPoolExecutor(os.cpu_count()) as pool:  # (its time is the compiler's: processes of their own)
        for actor, (entry, edits) in zip(actors, pool.map(one, actors)):
            if entry is None:
                left.append(actor)
                print(f"{actor}: left out: {edits}")
                continue
            entry["edits"] = packed(edits, names)
            out[actor] = entry
            print(f"{actor}: {len(edits)} places")
    wanted = {what[1] for entry in out.values() for what in (key[1:].split(":") for key in entry["edits"])
              if what[0] == "object"}
    objects = {}
    for name in sorted(wanted):
        objects[name], edits = made.whole(name)
        objects[name]["edits"] = packed(edits, names)
    text = written({"format": 1, "names": list(names), "tables": tables(args.decomp, rows),
                    "layout": layout(shim), "objects": objects, "actors": out})
    if args.check:
        sys.exit(0 if text == OUT.read_text() else "make_actors: the list would change")
    OUT.write_text(text)
    print(f"make_actors: {len(out)} of {len(actors)} in {OUT} ({len(text)} bytes)")
    if left:
        sys.exit(1)


if __name__ == "__main__":
    main()
