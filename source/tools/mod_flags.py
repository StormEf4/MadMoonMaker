#!/usr/bin/env python3
"""
The save-flag registry: every bit of the save the mod uses, in one list, and src/mod_flags.h generated from it.

The mod keeps its saved state in week event bytes 93 to 99 (gSaveContext.save.saveInfo.weekEventReg), in bits the
game itself never reads or writes. Each row here says which bits a name stands for, how long they last, which part of
the mod owns them and what they are. The header it writes has the same names the mod has always used (the
WEEKEVENTREG_MOD_* flags, and the MOD_*_BYTE bytes with their bit masks), so the code reads them as before.

Only a few of those bits are left, so a puzzle's or an event's saved state is a place flag instead: a bit of the mod's
own save area (SaveInfo.modSave.placeFlags, mod_save.h: 128 of them), a row of PLACES, named MOD_PLACE_FLAG_* and read
and set as a ModFlag of kind MOD_FLAG_SAVED (mod_event.h; a boss's MODBOSS_FLAG_SAVED). Its lifetime is keep or
cycle (cleared by the Song of Time, from the boss kit's onCycleReset); a moon crash takes back what the cycle set, as
it does the game's own flags (the file is read in again). A row's bit is its place in every file: a row that's done
with stays (its bit isn't handed to another), and moving one is a migration (mod_save.h).

How long a row lasts (its lifetime):
- keep: kept in the save and through the Song of Time;
- cycle: kept in the save, but the Song of Time (and a moon crash) clears it;
- keep+crash: kept through the Song of Time, and put back after a moon crash reloads the file from its last save (it
  was set since, and must outlive the reload: the prologue seen, say);
- retired: an old place of a flag that moved, read only by the migration that moves it (a step of ModSave_OnSaveRead,
  z_mod_save.c, or ModItem_OnSaveRead), its `to` the row it moved to (a week event flag's or a place flag's name), or
  the field of the save area it moved into (modSave.<field>: the katana's ownership, a bit of the blades' bladeOwned).
  Cleared by the Song of Time like a cycle bit. The game may read it too (that's usually why it moved). It stays a
  row, so its bit is never handed to another: an older file still has it set until its migration runs.

A row is one of:
- flag(name, byte, mask, ...): one bit, a week event flag, read with CHECK_/SET_/CLEAR_WEEKEVENTREG(name);
- bits(name, byte name, byte, mask, ...): bits of a byte, read through the byte's name and the mask's;
- field(byte name, byte, count, ...): whole bytes (a number), read through the first byte's name;
- place(name, bit, ...), in PLACES: a place flag of modSave.placeFlags, keep (bits 0-63) or cycle (64-127).

With --check, it checks the registry against the code (scripts/check.sh runs it):
- no two rows take the same bit, every row is in bytes 93-99, and a retired row says where it went (`to`, a row's
  name or a field of ModSave) and is read by a migration (z_mod_save.c or z_mod_item.c);
- every bit the mod uses is in the registry: the mod's files (src/, and the lines the patch adds) name no week event
  bit or byte by number (WEEKEVENTREG_95_04, PACK_WEEKEVENTREG_FLAG, weekEventReg[95], WEEKEVENTREG(95)) unless the
  game uses it too (the mod reading the game's own flags), and no WEEKEVENTREG_MOD_* name that isn't a row;
- every place flag the mod names is a row (MOD_PLACE_FLAG_*), a ModFlag of kind MOD_FLAG_SAVED (a boss's
  MODBOSS_FLAG_SAVED) names its bit by a row's name, never a number, and only the kit's flags (z_mod_boss_spawn.c)
  touch placeFlags; so does an enemy's params that keep it dead by a place flag (MODENEMY_PARAMS(drop, flag, ...
  MODENEMY_STAY_PLACE ...), mod_enemy.h: in a place line or a room's actors), whose how is the kit's names, never a
  number (which could be MODENEMY_STAY_PLACE unseen);
- the game never reads or writes a bit of the mod's, except a retired row's: the decomp's own files, as committed
  (git grep HEAD, so without the patch), .c, .h and .schl, by name (WEEKEVENTREG_*, z64save.h's names for every bit)
  or by number (WEEKEVENTREG_n_m, WEEKEVENTREG(n), GET_WEEKEVENTREG(n), weekEventReg[n]). flg_set.c (the debug flag
  editor, which lists every byte) is left out. And the bits of bytes 93-99 it does use are exactly GAME_USES, so the
  free list is right. An index the code computes (weekEventReg[i]) can't be checked.

Usage: tools/mod_flags.py [output file]   (default: src/mod_flags.h)
       tools/mod_flags.py --check <mod dir> <decomp dir>
"""

import re
import subprocess
import sys
from pathlib import Path

MOD = Path(__file__).resolve().parent.parent
OUT = MOD / "src/mod_flags.h"

KEEP = "keep"
CYCLE = "cycle"
KEEP_CRASH = "keep+crash"
RETIRED = "retired"
LIFETIMES = (KEEP, CYCLE, KEEP_CRASH, RETIRED)

# The week event bytes the mod may use: the game never reads or writes their spare bits (tools/mod_flags.py --check
# proves it of every row)
FIRST_BYTE = 93
LAST_BYTE = 99
# The bits of those bytes the game does use (checked against the decomp's own files by --check)
GAME_USES = {93: 0x0F, 99: 0x80}
# The place flags: bits of modSave.placeFlags (mod_save.h), u8[16]. A kept row has a bit below PLACE_CYCLE_FIRST, a
# cycle row one from it (mod_save.h's MOD_PLACE_FLAGS_CYCLE_FIRST: the Song of Time clears those whole bytes)
PLACE_BITS = 16 * 8
PLACE_CYCLE_FIRST = 64
PLACE_LIFETIMES = (KEEP, CYCLE)
# The files that may name placeFlags: the save area's layout, and the kit's flags (ModFlag_Get/_Set and the
# Song of Time's clear), which every place flag goes through
PLACE_FILES = ("src/mod_save.h", "src/code/z_mod_boss_spawn.c")
# The migrations, which alone read a retired row: the save area's steps (ModSave_OnSaveRead) and the pouch's
MIGRATION_FILES = ("src/code/z_mod_save.c", "src/code/z_mod_item.c")


class Row:
    def __init__(self, kind, name, byteName, byte, mask, count, lifetime, owner, what, to=None):
        self.kind = kind
        self.name = name  # The mask's name (flag, bits), or None (field)
        self.byteName = byteName  # The byte's name (bits, field), or None (flag)
        self.byte = byte
        self.mask = mask  # The bits of each byte it takes
        self.count = count  # How many bytes, from byte on
        self.lifetime = lifetime
        self.owner = owner
        self.what = what
        self.to = to  # A retired row's: the name of the row it moved to (a week event flag or a place flag)

    def cells(self):
        """Every (byte, mask) the row takes"""
        return [(self.byte + i, self.mask) for i in range(self.count)]

    def label(self):
        return self.name or self.byteName


def flag(name, byte, mask, lifetime, owner, what, to=None):
    return Row("flag", name, None, byte, mask, 1, lifetime, owner, what, to)


def bits(name, byteName, byte, mask, lifetime, owner, what):
    return Row("bits", name, byteName, byte, mask, 1, lifetime, owner, what)


def field(byteName, byte, count, lifetime, owner, what):
    return Row("field", None, byteName, byte, 0xFF, count, lifetime, owner, what)


class Place:
    def __init__(self, name, bit, lifetime, owner, what):
        self.name = name
        self.bit = bit  # Its bit of modSave.placeFlags: placeFlags[bit >> 3], (1 << (bit & 7))
        self.lifetime = lifetime
        self.owner = owner
        self.what = what


def place(name, bit, lifetime, owner, what):
    return Place(name, bit, lifetime, owner, what)


class Pouch:
    def __init__(self, name, bit, owner, what):
        self.name = name
        self.bit = bit  # Its bit of modSave.pouchFlags: pouchFlags[bit >> 3], (1 << (bit & 7))
        self.owner = owner
        self.what = what


def pouch(name, bit, owner, what):
    return Pouch(name, bit, owner, what)


# The pouch flags past the week event bytes (their bits ran out with the scrolls'): bits of modSave.pouchFlags, kept
# through the Song of Time as the week event pouch flags are, an item line's `owned` as MOD_POUCH_SAVE_FLAG(bit)
POUCH_BITS = 2 * 8


# fmt: off
ROWS = [
    flag("WEEKEVENTREG_MOD_POUCH_DEV_KIT", 93, 0x80, KEEP, "pouch",
         "The Developer Kit is in the pouch"),

    flag("WEEKEVENTREG_MOD_POUCH_JOURNAL", 95, 0x08, KEEP, "pouch",
         "The journal is in the pouch"),
]

# The place flags, bits of modSave.placeFlags (tools/kit.py new-actor --kind event adds its actor's): a row's bit is
# its place in every file, so a row is never moved or its bit handed to another
PLACES = [
]

# The pouch flags past the week event bytes (tools/kit.py new-item takes the first free one once the week event bytes
# have none): a row's bit is its place in every file, so a row is never moved or its bit handed to another
POUCHES = [
]
# fmt: on


def validate(rows):
    """The registry's own rules: every error found, as text"""
    errors = []
    taken = {}
    names = {}
    byteNames = {}
    for row in rows:
        if row.lifetime not in LIFETIMES:
            errors.append(f"{row.label()}: lifetime {row.lifetime!r} isn't one of {', '.join(LIFETIMES)}")
        if not row.owner or not row.what:
            errors.append(f"{row.label()}: every row says who owns it and what it is")
        if (row.lifetime == RETIRED) != (row.to is not None):
            errors.append(f"{row.label()}: a retired row, and only one, says where it moved (to=, a row's name)")
        if row.kind == "flag" and (row.mask & (row.mask - 1)):
            errors.append(f"{row.label()}: a flag is one bit (0x{row.mask:02X} isn't)")
        if not (0 < row.mask <= 0xFF):
            errors.append(f"{row.label()}: mask 0x{row.mask:X} isn't bits of a byte")
        for byte, mask in row.cells():
            if not (FIRST_BYTE <= byte <= LAST_BYTE):
                errors.append(f"{row.label()}: byte {byte} is outside the mod's bytes ({FIRST_BYTE}-{LAST_BYTE})")
            for bit in range(8):
                if mask & (1 << bit):
                    other = taken.get((byte, bit))
                    if other is not None:
                        errors.append(f"{row.label()} overlaps {other.label()} (byte {byte}, bit 0x{1 << bit:02X})")
                    else:
                        taken[(byte, bit)] = row
        if row.name is not None:
            if row.name in names:
                errors.append(f"{row.name} is named twice")
            names[row.name] = row
        if row.byteName is not None:
            if byteNames.setdefault(row.byteName, row.byte) != row.byte:
                errors.append(f"{row.byteName} stands for two bytes ({byteNames[row.byteName]} and {row.byte})")
    return errors


def validate_places(places):
    """The place flags' own rules: every error found, as text"""
    errors = []
    bits, names = {}, set()
    for row in places:
        if not row.name.startswith("MOD_PLACE_FLAG_"):
            errors.append(f"{row.name}: a place flag's name is MOD_PLACE_FLAG_*")
        if row.name in names:
            errors.append(f"{row.name} is named twice")
        names.add(row.name)
        if row.lifetime not in PLACE_LIFETIMES:
            errors.append(f"{row.name}: a place flag's lifetime is {' or '.join(PLACE_LIFETIMES)}, "
                          f"not {row.lifetime!r}")
        if not row.owner or not row.what:
            errors.append(f"{row.name}: every row says who owns it and what it is")
        if not (isinstance(row.bit, int) and 0 <= row.bit < PLACE_BITS):
            errors.append(f"{row.name}: bit {row.bit} isn't one of placeFlags' (0-{PLACE_BITS - 1})")
        elif (row.lifetime == CYCLE) != (row.bit >= PLACE_CYCLE_FIRST):
            first, last = place_range(row.lifetime)
            errors.append(f"{row.name}: a {row.lifetime} place flag's bit is from {first} to {last}, not {row.bit}")
        elif row.bit in bits:
            errors.append(f"{row.name} overlaps {bits[row.bit]} (place flag {row.bit})")
        else:
            bits[row.bit] = row.name
    return errors


def validate_pouches(pouches):
    """The saved pouch flags' own rules: every error found, as text"""
    errors = []
    bits, names = {}, set()
    for row in pouches:
        if not row.name.startswith("MOD_POUCH_FLAG_"):
            errors.append(f"{row.name}: a saved pouch flag's name is MOD_POUCH_FLAG_*")
        if row.name in names:
            errors.append(f"{row.name} is named twice")
        names.add(row.name)
        if not row.owner or not row.what:
            errors.append(f"{row.name}: every row says who owns it and what it is")
        if not (isinstance(row.bit, int) and 0 <= row.bit < POUCH_BITS):
            errors.append(f"{row.name}: bit {row.bit} isn't one of pouchFlags' (0-{POUCH_BITS - 1})")
        elif row.bit in bits:
            errors.append(f"{row.name} overlaps {bits[row.bit]} (pouch flag {row.bit})")
        else:
            bits[row.bit] = row.name
    return errors


def free_pouches(pouches):
    """The saved pouch flags no row has"""
    taken = {row.bit for row in pouches}
    return [bit for bit in range(POUCH_BITS) if bit not in taken]


def place_range(lifetime):
    """The first and last bit of a place flag of `lifetime`"""
    return (PLACE_CYCLE_FIRST, PLACE_BITS - 1) if lifetime == CYCLE else (0, PLACE_CYCLE_FIRST - 1)


def free_places(places, lifetime):
    """The place flags of `lifetime` no row has"""
    taken = {row.bit for row in places}
    first, last = place_range(lifetime)
    return [bit for bit in range(first, last + 1) if bit not in taken]


def runs(numbers):
    """"0-3, 7" of a sorted list of numbers"""
    out, start = [], None
    for i, n in enumerate(numbers):
        if start is None:
            start = n
        if i + 1 == len(numbers) or numbers[i + 1] != n + 1:
            out.append(f"{start}" if start == n else f"{start}-{n}")
            start = None
    return ", ".join(out)


def taken_bits(rows):
    """{(byte, bit): row} for every bit a row takes"""
    taken = {}
    for row in rows:
        for byte, mask in row.cells():
            for bit in range(8):
                if mask & (1 << bit):
                    taken[(byte, bit)] = row
    return taken


def comment(text, width=118):
    """A // comment, wrapped"""
    lines, line = [], "//"
    for word in text.split():
        if len(line) + 1 + len(word) > width:
            lines.append(line)
            line = "//"
        line += " " + word
    lines.append(line)
    return lines


def generate(rows, places=None, pouches=None):
    out = [
        "// Generated by tools/mod_flags.py, the save-flag registry; edit the registry and run it again instead of",
        "// editing this file.",
        "#ifndef MOD_FLAGS_H",
        "#define MOD_FLAGS_H",
        "",
        "/**",
        " * Mod: every bit of the save the mod uses: in week event bytes 93 to 99, in bits the game never uses,",
        " * and the place flags, in the mod's own save area (SaveInfo.modSave.placeFlags). Lifetimes: keep (in the",
        " * save and through the Song of Time), cycle (in the save; the Song of Time clears it), keep+crash (kept,",
        " * and put back after a moon crash's reload), retired (an old place, read only by a migration). See",
        " * tools/mod_flags.py.",
        " */",
    ]
    byteDone = set()
    lastByte = None
    for row in rows:
        if row.byte != lastByte:
            out.append("")
            lastByte = row.byte
        if row.kind == "bits" and row.byteName not in byteDone:
            out.append(f"#define {row.byteName} {row.byte}")
            byteDone.add(row.byteName)
        out += comment(f"{row.what} [{row.lifetime}, {row.owner}]")
        if row.kind == "field":
            out.append(f"#define {row.byteName} {row.byte}")
        if row.kind == "flag":
            out.append(f"#define {row.name} WEEKEVENTREG_{row.byte}_{row.mask:02X}")
        elif row.kind == "bits":
            out.append(f"#define {row.name} 0x{row.mask:02X}")

    # What the Song of Time keeps: z_sram_NES.c ORs these into its sPersistentCycleWeekEventRegs rows, which give two
    # bits per flag (PERSISTENT_WEEKEVENTREG)
    out += [""]
    out += comment("What the Song of Time keeps of each of the mod's bytes (its keep and keep+crash rows), in the form "
                   "of z_sram_NES.c's sPersistentCycleWeekEventRegs, which ORs them in")
    for byte in range(FIRST_BYTE, LAST_BYTE + 1):
        terms = []
        for row in rows:
            if row.lifetime not in (KEEP, KEEP_CRASH):
                continue
            for b, mask in row.cells():
                if b == byte:
                    terms += [f"PERSISTENT_WEEKEVENTREG(WEEKEVENTREG_{byte}_{1 << bit:02X})"
                              for bit in range(8) if mask & (1 << bit)]
        if not terms:
            out.append(f"#define MOD_FLAGS_PERSISTENT_{byte} 0")
        else:
            out.append(f"#define MOD_FLAGS_PERSISTENT_{byte} \\")
            for i, term in enumerate(terms):
                out.append(("    (" if i == 0 else "     ") + term + (")" if i == len(terms) - 1 else " | \\"))

    # What a moon crash's reload puts back: one { byte, mask } per byte with keep+crash rows (z_mod_flags.c)
    keep = {}
    for row in rows:
        if row.lifetime == KEEP_CRASH:
            for byte, mask in row.cells():
                keep[byte] = keep.get(byte, 0) | mask
    out += [""]
    out += comment("The keep+crash rows, as { byte, mask }: what z_mod_flags.c puts back after a moon crash reloads the "
                   "file (a mask of 0 when there are none)")
    cells = ", ".join(f"{{ {byte}, 0x{mask:02X} }}" for byte, mask in sorted(keep.items())) or "{ 0, 0x00 }"
    out.append(f"#define MOD_FLAGS_CRASH_KEEP {{ {cells} }}")
    out += [
        "",
        "// Copy them out before the reload, and put them back after (z_mod_flags.c, from the lifecycle dispatcher)",
        "void ModFlags_OnMoonCrashBefore(void);",
        "void ModFlags_OnMoonCrashAfter(void);",
    ]

    taken = taken_bits(rows)
    free = []
    for byte in range(FIRST_BYTE, LAST_BYTE + 1):
        for bit in range(8):
            if (byte, bit) not in taken and not (GAME_USES.get(byte, 0) & (1 << bit)):
                free.append(f"{byte}_{1 << bit:02X}")
    out += [""]
    out += comment("Free for the mod (bits the game doesn't use either): " + (", ".join(free) if free else "none") +
                   ". New saved state goes in the mod's save area instead, SaveInfo.modSave (mod_save.h)")

    # The place flags: their bits, and what the Song of Time clears of them
    places = PLACES if places is None else places
    out += [""]
    out += comment("The place flags: bits of the mod's save area, SaveInfo.modSave.placeFlags (mod_save.h), each read"
                   " and set as a ModFlag of kind MOD_FLAG_SAVED (mod_event.h; a boss's MODBOSS_FLAG_SAVED), its"
                   " id the name here: a puzzle's or an event's saved state. Lifetimes: keep (bits 0-63), or cycle"
                   " (64-127, cleared by the Song of Time)")
    for row in sorted(places, key=lambda r: r.bit):
        out += comment(f"{row.what} [{row.lifetime}, {row.owner}]")
        out.append(f"#define {row.name} {row.bit}")
    left = [f"{lifetime} {runs(free_places(places, lifetime)) or 'none'}" for lifetime in PLACE_LIFETIMES]
    out += comment("Free place flags: " + "; ".join(left))

    # The pouch flags past the week event bytes
    pouches = POUCHES if pouches is None else pouches
    out += [""]
    out += comment("The pouch flags past the week event bytes: bits of the mod's save area, SaveInfo.modSave.pouchFlags "
                   "(mod_save.h), kept through the Song of Time, an item line's `owned` (z_mod_item.c tells one from a "
                   "week event flag by its high byte: no week event byte is 0xFF)")
    out.append("#define MOD_POUCH_SAVE_FLAG(bit) (0xFF00 | (bit))")
    out.append("#define MOD_POUCH_IS_SAVE_FLAG(flag) (((flag) & 0xFF00) == 0xFF00)")
    for row in sorted(pouches, key=lambda r: r.bit):
        out += comment(f"{row.what} [{row.owner}]")
        out.append(f"#define {row.name} MOD_POUCH_SAVE_FLAG({row.bit})")
    out += comment("Free pouch flags: " + (runs(free_pouches(pouches)) or "none"))
    out += ["", "#endif", ""]
    return "\n".join(out)


FLAG_DEF = re.compile(r"^#define (WEEKEVENTREG_\w+) PACK_WEEKEVENTREG_FLAG\((\d+), (0x[0-9A-Fa-f]+)\)", re.M)
# Every way of naming a bit or a byte: a name, a number, or a byte by number
USE = re.compile(r"\b(WEEKEVENTREG_\w+)|\bPACK_WEEKEVENTREG_FLAG\(\s*(\d+)\s*,\s*(0x[0-9A-Fa-f]+|\d+)\s*\)|"
                 r"\b(?:GET_)?WEEKEVENTREG\(\s*([^()]*?)\s*\)|\bweekEventReg\[\s*([^\]]*?)\s*\]")


def uses(text, names):
    """Every (what was written, byte, mask or None) the text names: mask None is a byte by number. byte None is an index
    the code computes (or a name that isn't a week event flag)"""
    found = []
    for m in USE.finditer(text):
        if m.group(1):
            name = m.group(1)
            n = re.fullmatch(r"WEEKEVENTREG_(\d+)_([0-9A-F]{2})", name)
            if n:
                found.append((name, int(n.group(1)), int(n.group(2), 16)))
            elif name in names:
                found.append((name, *names[name]))
        elif m.group(2):
            found.append((m.group(0), int(m.group(2)), int(m.group(3), 0)))
        else:
            index = m.group(4) if m.group(4) is not None else m.group(5)
            found.append((m.group(0), int(index) if index.isdigit() else None, None))
    return found


def enemy_how(rest):
    """MODENEMY_PARAMS's last argument, `how`, from the text after its second comma (to its closing parenthesis), or
    None if the line doesn't close it"""
    depth = 0
    for i, c in enumerate(rest):
        if c == "(":
            depth += 1
        elif c == ")":
            if depth == 0:
                return rest[:i]
            depth -= 1
    return None


def generated(f):
    """A file a generator writes (a *.inc.c headed "Generated by tools/", as check.sh's generated-file check reads it),
    checked against its generator instead: a hand-written *.inc.c (an overlay kit, src/kit/) is scanned like any file"""
    if not f.name.endswith(".inc.c"):
        return False
    with open(f, errors="replace") as fh:
        return "Generated by tools/" in "".join(fh.readline() for _ in range(3))


def check(mod, decomp, rows, places=None):
    places = PLACES if places is None else places
    errors = validate(rows) + validate_places(places) + validate_pouches(POUCHES)
    placeNames = {row.name for row in places}
    # A retired row: moved to a row of the registry, and read by a migration (the save area's steps, or the pouch's)
    migrations = "".join((mod / p).read_text() for p in MIGRATION_FILES if (mod / p).exists())
    for row in rows:
        if row.lifetime != RETIRED:
            continue
        if row.to.startswith("modSave."):
            # Moved into a field of the save area (a registry's bits: the blades owned)
            if not re.search(rf"\b{re.escape(row.to[len('modSave.'):])}(\[\w+\])?;", (mod / "src/mod_save.h").read_text()):
                errors.append(f"{row.label()}: moved to {row.to}, which isn't a field of ModSave (src/mod_save.h)")
        elif row.to not in placeNames and row.to not in {r.name for r in rows if r.lifetime != RETIRED}:
            errors.append(f"{row.label()}: moved to {row.to}, which isn't a row of the registry (a flag or a place), "
                          f"or a field of the save area (modSave.<field>)")
        if not re.search(rf"\b{row.name}\b", migrations):
            errors.append(f"{row.label()}: a retired row is read by the migration that moves it "
                          f"({' or '.join(MIGRATION_FILES)}), and this one is read by neither")
    # The save area's layout agrees with the registry's place flags
    save = (mod / "src/mod_save.h").read_text()
    if not re.search(rf"\bu8 placeFlags\[{PLACE_BITS // 8}\];", save):
        errors.append(f"src/mod_save.h: ModSave has no u8 placeFlags[{PLACE_BITS // 8}] (PLACE_BITS)")
    if not re.search(rf"\bu8 pouchFlags\[{POUCH_BITS // 8}\];", save):
        errors.append(f"src/mod_save.h: ModSave has no u8 pouchFlags[{POUCH_BITS // 8}] (POUCH_BITS)")
    if not re.search(rf"^#define MOD_PLACE_FLAGS_CYCLE_FIRST {PLACE_CYCLE_FIRST}\b", save, re.M):
        errors.append(f"src/mod_save.h: MOD_PLACE_FLAGS_CYCLE_FIRST isn't {PLACE_CYCLE_FIRST} (PLACE_CYCLE_FIRST)")
    taken = taken_bits(rows)
    registryNames = {row.name for row in rows if row.name} | {row.byteName for row in rows if row.byteName}

    def overlaps(byte, mask):
        """The rows a use of the byte (mask None: all of it) touches"""
        hit = []
        for bit in range(8):
            if mask is None or mask & (1 << bit):
                row = taken.get((byte, bit))
                if row is not None and row not in hit:
                    hit.append(row)
        return hit

    # The game's own files, as committed (the patch is only in the working tree)
    def git(*args):
        return subprocess.run(["git", "-C", str(decomp), *args], check=True, capture_output=True, text=True).stdout

    header = git("show", "HEAD:include/z64save.h")
    names = {name: (int(byte), int(mask, 16)) for name, byte, mask in FLAG_DEF.findall(header)}
    if len(names) < 600:
        errors.append(f"only {len(names)} week event flag names found in the decomp's z64save.h")
    grep = git("grep", "-I", "-n", "-E", "-e", "WEEKEVENTREG|weekEventReg", "HEAD", "--",
               "*.c", "*.h", "*.schl", ":!src/code/flg_set.c")
    gameUses = {}
    # Every bit the game uses, any byte: a use of one by the mod is the mod reading the game's own flag
    gameAll = {}
    for line in grep.splitlines():
        _, path, number, text = line.split(":", 3)
        if path == "include/z64save.h" and FLAG_DEF.match(text):
            continue
        for what, byte, mask in uses(text, names):
            if byte is None:
                continue
            gameAll[byte] = gameAll.get(byte, 0) | (0xFF if mask is None else mask)
            if FIRST_BYTE <= byte <= LAST_BYTE:
                gameUses[byte] = gameUses.get(byte, 0) | (0xFF if mask is None else mask)
            for row in overlaps(byte, mask):
                if row.lifetime != RETIRED:
                    errors.append(f"{row.label()} (byte {byte}, 0x{row.mask:02X}) is used by the game: {path}:{number}"
                                  f" ({what}). Move it to a free bit")
    for byte in range(FIRST_BYTE, LAST_BYTE + 1):
        if gameUses.get(byte, 0) != GAME_USES.get(byte, 0):
            errors.append(f"the game uses 0x{gameUses.get(byte, 0):02X} of byte {byte}, but GAME_USES says "
                          f"0x{GAME_USES.get(byte, 0):02X}")

    def gameBit(byte, mask):
        return byte in gameAll and not (mask & ~gameAll[byte])

    # The mod's own files, and the lines the patch adds
    sources = []
    for path in sorted((mod / "src").rglob("*")):
        if path.suffix in (".c", ".h", ".def") and path.resolve() != (mod / "src/mod_flags.h").resolve() and \
                not generated(path):
            sources.append((str(path.relative_to(mod)), path.read_text(errors="replace").splitlines()))
    for path in sorted((mod / "patches").glob("*.patch")):
        lines = path.read_text(errors="replace").splitlines()
        sources.append((str(path.relative_to(mod)), [l[1:] if l.startswith("+") and not l.startswith("+++") else ""
                                                      for l in lines]))
    count = 0
    for path, lines in sources:
        for number, text in enumerate(lines, 1):
            for m in re.finditer(r"\bWEEKEVENTREG_MOD_\w+", text):
                if m.group(0) not in registryNames and not m.group(0).endswith("_"):  # (a prefix, in prose)
                    errors.append(f"{path}:{number}: {m.group(0)} isn't in the registry: add a row for it")
            # Place flags: by a row's name, and only through the kit's flags (in code: prose may name them loosely)
            code = "" if text.lstrip().startswith(("*", "/*")) else text.split("//")[0]
            for m in re.finditer(r"\bMOD_PLACE_FLAG_\w+", code):
                if m.group(0) not in placeNames and not m.group(0).endswith("_"):
                    errors.append(f"{path}:{number}: {m.group(0)} isn't a place flag of the registry: add a row for it "
                                  "to PLACES")
            for m in re.finditer(r"\b(?:MOD|MODBOSS)_FLAG_SAVED\s*,\s*([^\s,})]+)", code):
                count += 1
                if m.group(1) not in placeNames:
                    errors.append(f"{path}:{number}: a saved flag's id is a place flag's name (MOD_PLACE_FLAG_*, a row "
                                  f"of PLACES), not {m.group(1)}")
            # An enemy kept dead by a place flag (MODENEMY_PARAMS's flag, with MODENEMY_STAY_PLACE): by its row's name
            for m in re.finditer(r"\bMODENEMY_PARAMS\s*\(\s*[^,]+,\s*([^,]+?)\s*,", code):
                if "MODENEMY_STAY_PLACE" in code[m.end():] and m.group(1) not in placeNames:
                    errors.append(f"{path}:{number}: an enemy kept dead by a place flag (MODENEMY_STAY_PLACE) names it "
                                  f"by its row (MOD_PLACE_FLAG_*, a row of PLACES), not {m.group(1)}")
                # How it stays dead by the kit's names only: a number there could be MODENEMY_STAY_PLACE unseen
                how = enemy_how(code[m.end():])
                if how is not None and re.search(r"\b(?:0[xX][0-9A-Fa-f]+|[1-9]\d*)\b",
                                                 re.sub(r"\bMODENEMY_OWN\s*\(\s*[0-3]\s*\)", "", how)):
                    errors.append(f"{path}:{number}: an enemy's how ({how.strip()!r}) is the kit's names "
                                  "(MODENEMY_STAY_SWITCH, MODENEMY_STAY_PLACE, MODENEMY_OWN(0 to 3)), never a number: "
                                  "a place flag by number would get past")
            if re.search(r"\bplaceFlags\b", code) and path not in PLACE_FILES:
                errors.append(f"{path}:{number}: placeFlags is read and set only as a ModFlag of kind MOD_FLAG_SAVED "
                              "(the kit's flags), by a place flag's name")
            for what, byte, mask in uses(text, names):
                count += 1
                index = re.search(r"[\[(]\s*([A-Z][A-Z0-9_]*)\s*[\])]$", what)
                if index and index.group(1) not in registryNames:
                    errors.append(f"{path}:{number}: {index.group(1)} isn't a byte in the registry ({what})")
                if byte is None:
                    continue
                if mask is None:
                    errors.append(f"{path}:{number}: byte {byte} by number ({what}): name it with a row in the registry")
                elif not gameBit(byte, mask):
                    errors.append(f"{path}:{number}: {what} isn't one of the game's flags: use its name in the registry"
                                  ", or add a row for it")
    return errors, count


def main():
    args = sys.argv[1:]
    if args[:1] == ["--check"]:
        errors, count = check(Path(args[1]), Path(args[2]), ROWS)
        for e in errors:
            print(f"error: save-flag registry (tools/mod_flags.py): {e}", file=sys.stderr)
        if errors:
            sys.exit(1)
        print(f"{len(ROWS)} rows, {len(PLACES)} place flags and {len(POUCHES)} saved pouch flags, {count} week event "
              "and saved flag uses in the mod checked, none of the game's on the mod's bits")
        return
    errors = validate(ROWS) + validate_places(PLACES) + validate_pouches(POUCHES)
    for e in errors:
        print(f"error: save-flag registry (tools/mod_flags.py): {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    out = Path(args[0]) if args else OUT
    out.write_text(generate(ROWS))


if __name__ == "__main__":
    main()
