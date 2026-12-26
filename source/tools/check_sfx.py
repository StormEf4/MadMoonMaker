#!/usr/bin/env python3
"""
The mod's own sound effects and soundfont, checked without a ROM (docs/how-it-works.md, "Sound effects and the mod's
soundfont"):
- src/mod_sfx.def's lines: each id NA_SE_MOD_<NAME> once, a bank the mod adds to, its sound in tools/sfx/<name>.py, and
  no sound without a line; each bank within the size sequence 0 can reach (include/sfx.h's limits);
- sequence 0, assembled as the Makefile does (the font headers stand-ins made from the decomp's own lists of the two
  fonts' instruments and effects, and the mod's own from tools/instruments/): with no lines of the mod's (and no
  instruments) it's the game's own byte for byte, its fonts too, so the patch's lines change nothing until the mod uses
  them; with the mod's, it assembles with no name undefined, fits its 16-bit offsets, and every NA_SE_MOD_* id is the
  same number in sequence 0 as in C (the gap in the enemy and voice banks: src/mod_sfx_bank.h);
- no C of the mod's (src/, tools/templates/) plays an id of that gap, which sequence 0 has no sound for;
- the mod's instruments: every sample a mono 16-bit WAV, short enough, and every file in assets/audio/samples/Mod/ one
  an instrument has (another game's samples' placeholders, AIFCs, are tools/gen_soundfont.py's);
- a block's lines (tools/kit.py new-sfx-block, its map tools/sfx/<name>.py): its size's lines in a row of its bank,
  NA_SE_MOD_<NAME> then _01 on, each line what its map makes it (a sound's first slot DEFINE_MOD_SFX, each later slot
  of it DEFINE_MOD_SFX_AS that line: the same channel; a silent one DEFINE_MOD_SFX_AS MOD_SFX_SILENT), its slots the
  game's lines from its LIKE in order, every sound of its SOUNDS some slot's, and a line of its family named for one of
  them (NA_SE_MOD_BODY_UH beside the block NA_SE_MOD_BODY_VOICE) DEFINE_MOD_SFX_AS that sound's line; and every
  DEFINE_MOD_SFX_AS anywhere plays a line of its own bank with a sound of its own, or MOD_SFX_SILENT.
The font itself, built by the decomp's own tools and held to the room it has (seqkit.MOD_FONT_MAX), is scripts/check.sh's
(it needs IDO).

Usage: check_sfx.py <mod dir> <decomp dir>   (the decomp with the patches applied and the mod copied in: setup.sh)
       check_sfx.py --fonts <decomp dir> <out dir>   the stand-in headers for sequence 0's fonts, into <out dir>
"""

import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import seqkit  # noqa: E402

# A bank: (its table, its first id, the most sequence 0 can reach: include/sfx.h's static_asserts)
BANKS = {
    "PLAYER": ("playerbank_table.h", 0x0800, 512),
    "ITEM": ("itembank_table.h", 0x1800, 128),
    "ENVIRONMENT": ("environmentbank_table.h", 0x2800, 512),
    "ENEMY": ("enemybank_table.h", 0x3800, 768),
    "SYSTEM": ("systembank_table.h", 0x4800, 128),
    "VOICE": ("voicebank_table.h", 0x6800, 512),
}
TABLES = [table for table, _, _ in BANKS.values()] + ["ocarinabank_table.h"]
SEQ0 = "assets/audio/sequences/seq_0.prg.seq"
MAX_SAMPLE_SECONDS = 10
SAMPLE_RATES = range(8000, 48001)


def run(*args, cwd=None):
    out = subprocess.run([str(a) for a in args], cwd=cwd, capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"{' '.join(str(a) for a in args)}:\n{out.stdout}{out.stderr}")
    return out.stdout


def font_headers(decomp, out, instruments):
    """Stand-ins for every game font's header, Soundfont_N.h (sfc's headers, made from the ROM in a real build), from
    the decomp's lists of their instruments and effects (assets/xml/audio/soundfonts, no ROM), and the mod's own from
    its instruments: a song naming a program its font hasn't got fails to assemble, as in the build"""
    out.mkdir(parents=True, exist_ok=True)
    for xml in sorted((decomp / "assets/xml/audio/soundfonts").glob("Soundfont_*.xml")):
        root = ET.parse(xml).getroot()
        index = int(root.get("Index"))
        lines = ["#ifdef _LANGUAGE_ASEQ", '.pushsection .note.fonts, "", @note', f"    .byte {index}", ".popsection",
                 "#endif", f"#define Soundfont_{index}_ID {index}"]
        for inst in root.iter("Instrument"):
            lines.append(f"#define SF{index}_{inst.get('Name')} {inst.get('ProgramNumber')}")
        for i, effect in enumerate(root.iter("Effect")):
            lines.append(f"#define SF{index}_{effect.get('Name')} {i}")
        (out / f"Soundfont_{index}.h").write_text("\n".join(lines) + "\n")
    # Each of the mod's fonts (its own, a body's voice font): its programs as gen_soundfont.py numbers them
    for font, (index, sfc_name, header, _in_seq0, _first) in seqkit.MOD_FONTS.items():
        lines = ["#ifdef _LANGUAGE_ASEQ", '.pushsection .note.fonts, "", @note', f"    .byte {index}",
                 ".popsection", "#endif", f"#define {sfc_name}_ID {index}"]
        lines += [f"#define {seqkit.mod_instrument_define(name)} {program}"
                  for name, program in seqkit.font_instruments(font, instruments)]
        (out / header).write_text("\n".join(lines) + "\n")


def assemble(decomp, tree, fonts, work):
    """Sequence 0 of `tree` (its assets/audio/sequences/seq_0.prg.seq, beside its includes, and its
    include/tables/sfx/, found first) assembled as the Makefile does: (its .data, its font list, its symbols)"""
    seq = tree / SEQ0
    pre, obj = work / "seq_0.s", work / "seq_0.o"
    run("gcc", "-E", "-x", "assembler-with-cpp", "-fno-dollars-in-identifiers", "-D_LANGUAGE_ASEQ",
        "-DMML_VERSION=MML_VERSION_MM", "-I", tree / "include/tables/sfx", "-I", decomp / "include", "-I",
        decomp / "include/audio", "-I", decomp / "include/tables/sfx", "-I", fonts, seq, "-o", pre)
    run("mips-linux-gnu-as", "-march=vr4300", "-32", "-G0", "-no-pad-sections", "-I", fonts, "-I",
        decomp / "include/audio", "-I", seq.parent, pre, "-o", obj)
    sections = {}
    run("mips-linux-gnu-objcopy", "-O", "binary", "-j", ".data", obj, work / "seq_0.data.bin")
    sections[".data"] = (work / "seq_0.data.bin").read_bytes()
    # (A note section isn't loaded, so -O binary leaves it out: dumped as it is)
    run("mips-linux-gnu-objcopy", "--dump-section", f".note.fonts={work / 'seq_0.fonts.bin'}", obj,
        work / "seq_0.dumped.o")
    sections[".note.fonts"] = (work / "seq_0.fonts.bin").read_bytes()
    symbols, undefined = {}, []
    for line in run("mips-linux-gnu-nm", obj).splitlines():
        parts = line.split()
        if len(parts) == 3:
            symbols[parts[2]] = int(parts[0], 16)
        elif len(parts) == 2 and parts[0] == "U":
            undefined.append(parts[1])
    return sections[".data"], sections[".note.fonts"], symbols, undefined


LINE = re.compile(r"^/\* 0x([0-9A-F]+) \[[^]]*\] \*/\s+(\w+)\s*(.*)$")
LABEL = re.compile(r"^(?:\.(?:channel|layer)\s+(\w+)|(\w+):)\s*$")
JUMPS = ("jump", "rjump")


def looping_sfx(decomp):
    """{NA_SE_*: CHAN_*} of the game's sound effects whose channel loads a layer that loops forever (in sequence 0, a
    layer's first end, jump or rjump being a jump back into itself): such a sound plays until it's stopped, so the game
    plays it with `- SFX_FLAG` every frame it wants it (the entry then ends a frame after its last refresh). Approximate:
    channels and layers that call shared routines aren't followed. No ROM: the decomp's own sequence 0 and bank tables"""
    lines, labels = [], {}
    pending = []
    for text in (decomp / SEQ0).read_text().splitlines():
        text = text.strip()
        m = LABEL.match(text)
        if m:
            pending.append(m.group(1) or m.group(2))
            continue
        m = LINE.match(text)
        if m:
            for name in pending:
                labels[name] = len(lines)
            pending = []
            lines.append((int(m.group(1), 16), m.group(2), m.group(3).strip()))

    def layer_loops(start):
        for i in range(start, len(lines)):
            _, op, arg = lines[i]
            if op == "end":
                return False
            if op in JUMPS:
                return arg in labels and start <= labels[arg] <= i
        return False

    def channel_layers(start):
        found, i, seen = [], start, set()
        while 0 <= i < len(lines) and i not in seen:
            seen.add(i)
            _, op, arg = lines[i]
            if op == "end":
                break
            if op == "ldlayer":
                found.append(arg.split(",")[-1].strip())
            if op in JUMPS:
                i = labels.get(arg, -1)
                continue
            i += 1
        return found

    looping = {}
    for table in TABLES:
        text = (decomp / "include/tables/sfx" / table).read_text()
        for chan, sfx in re.findall(r"DEFINE_SFX\(\s*(\w+)\s*,\s*(\w+)", text):
            if chan in labels and any(layer in labels and layer_loops(labels[layer])
                                      for layer in channel_layers(labels[chan])):
                looping[sfx] = chan
    if "NA_SE_EV_BELL_ANGER" not in looping or not 300 <= len(looping) <= 340:
        raise SystemExit(f"error: check_sfx.looping_sfx found {len(looping)} looping sounds (300 to 340 expected, "
                         "NA_SE_EV_BELL_ANGER among them): sequence 0's text format changed")
    return looping


def c_ids(decomp, table):
    """The ids of a bank's table in C, in order (the mod's lines among them, as sfx.h's enum has them)"""
    src = f'#define DEFINE_SFX(a, b, c, d, e, f, g) @b\n#include "{table}"\n'
    out = subprocess.run(["gcc", "-E", "-P", "-x", "c", "-I", str(decomp / "include/tables/sfx"), "-"], input=src,
                         capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(out.stderr)
    return re.findall(r"@(\w+)", out.stdout)


def tree_of(decomp, root, vanilla, mod_files):
    """A small tree for assemble(): sequence 0 and the bank tables, the game's own (`vanilla`, from the decomp's git)
    or the patched ones, and the mod's files given ({relative path: text})"""
    for table in TABLES:
        path = root / "include/tables/sfx" / table
        path.parent.mkdir(parents=True, exist_ok=True)
        if vanilla:
            path.write_text(run("git", "-C", decomp, "show", f"HEAD:include/tables/sfx/{table}"))
        else:
            shutil.copy(decomp / "include/tables/sfx" / table, path)
    seq = root / SEQ0
    seq.parent.mkdir(parents=True, exist_ok=True)
    seq.write_text(run("git", "-C", decomp, "show", f"HEAD:{SEQ0}") if vanilla else (decomp / SEQ0).read_text())
    for rel, text in mod_files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    return root


def check_samples(mod, errors):
    """The instruments' samples: mono 16-bit WAVs, not too long, and no WAV left that no instrument has"""
    used = set()
    for name in seqkit.mod_instruments():
        module = seqkit.instrument(name)
        foreign = seqkit.foreign_samples(module)
        if foreign:
            # Another game's samples: placeholders gen_soundfont.py writes (zeros, the fill's holes: check_foreign.py
            # holds them to the pieces), never a WAV of the mod's
            used.update(f"{seqkit.MOD_SAMPLES}/{s}.aifc" for s in foreign)
            continue
        # (A recording's copy with LOOP's loop, when its own isn't, is gen_soundfont.py's: the generated files' check)
        used.add(seqkit.instrument_sample(name, module, mod))
        rel = module.SAMPLE if module.SAMPLE is not None else seqkit.instrument_sample(name, module, mod)
        used.add(rel)
        path = mod / rel
        if module.SAMPLE is not None and not path.is_file():
            errors.append(f"tools/instruments/{name}.py: its SAMPLE, {rel}, isn't there")
            continue
        if module.SAMPLE is None:
            data = seqkit.wav(module.sample(), module.RATE, module.LOOP)
        else:
            data = path.read_bytes()
        try:
            channels, bits, rate, frames = seqkit.wav_info(data)
        except ValueError as e:
            errors.append(f"{rel}: {e}")
            continue
        if channels != 1 or bits != 16:
            errors.append(f"{rel}: {channels} channels of {bits} bits: an instrument's sample is mono, 16-bit")
        if rate not in SAMPLE_RATES or (module.SAMPLE is not None and rate != module.RATE):
            errors.append(f"{rel}: {rate} samples a second (its RATE {module.RATE}: they're the same, 8000 to 48000)")
        if frames > MAX_SAMPLE_SECONDS * rate:
            errors.append(f"{rel}: {frames / rate:.1f} seconds, past {MAX_SAMPLE_SECONDS}: a long sound is a song")
        if module.LOOP is not None and not 0 <= module.LOOP[0] < module.LOOP[1] <= frames:
            errors.append(f"tools/instruments/{name}.py: LOOP {module.LOOP} isn't inside its {frames} samples")
    folder = mod / seqkit.MOD_SAMPLES
    for wav in sorted(folder.glob("*")) if folder.is_dir() else []:
        rel = f"{seqkit.MOD_SAMPLES}/{wav.name}"
        if rel not in used:
            errors.append(f"{rel}: no instrument has it (tools/instruments/: give it to one, or take it out)")


def game_lines(decomp, table):
    """The game's ids of a bank, in order (its table at the decomp's HEAD, without the mod's)"""
    text = run("git", "-C", decomp, "show", f"HEAD:include/tables/sfx/{table}")
    return re.findall(r"^/\* 0x[0-9A-F]+ \*/ DEFINE_SFX\(\s*\w+\s*,\s*(\w+)", text, re.M)


def check_blocks(mod, decomp, lines, errors):
    """A block's lines are its map's, and every alias plays a line with a sound of its own (the docstring). Returns
    {id: its block's name} of the blocks' lines"""
    by_id = {line["id"]: line for line in lines}
    in_block = {}
    for name, block in seqkit.sfx_blocks(mod / "tools/sfx").items():
        where = f"tools/sfx/{name}.py"
        slots, like = getattr(block, "SLOTS", None), getattr(block, "LIKE", None)
        if not isinstance(slots, list) or not slots or not all(isinstance(x, tuple) and len(x) == 2 for x in slots):
            errors.append(f"{where}: a block's SLOTS is [(the game's line, a sound of SOUNDS or None)...]")
            continue
        plan = seqkit.sfx_block_plan(name, slots)
        first = by_id.get(plan[0][0])
        if first is None:
            errors.append(f"{where}: a block's map, but src/mod_sfx.def has no {plan[0][0]} (tools/kit.py new-sfx-block "
                          f"{name} --map {where} writes its lines)")
            continue
        bank = first["bank"]
        size = seqkit.SFX_BLOCK_SIZES.get(bank)
        if size is not None and len(slots) != size:
            errors.append(f"{where}: {len(slots)} slots, and a block of the {bank.lower()} bank is exactly {size} "
                          "(seqkit.SFX_BLOCK_SIZES: what an offset of the game's reaches)")
        game = game_lines(decomp, BANKS[bank][0]) if bank in BANKS else []
        if like not in game or game[game.index(like):game.index(like) + len(slots)] != [g for g, _s in slots]:
            errors.append(f"{where}: its SLOTS aren't the game's {bank.lower()} bank lines from its LIKE ({like}) in "
                          "order")
        for _g, sound in slots:
            if sound is not None and sound not in getattr(block, "SOUNDS", {}):
                errors.append(f"{where}: a slot plays {sound}, which isn't in SOUNDS")
        # Its lines: in a row of its bank, each what the map makes it
        bank_ids = [line["id"] for line in lines if line["bank"] == bank]
        at = bank_ids.index(first["id"])
        if bank_ids[at:at + len(plan)] != [sfx_id for sfx_id, _a, _s in plan]:
            errors.append(f"src/mod_sfx.def: the block {name}'s {len(plan)} lines aren't in a row of the "
                          f"{bank.lower()} bank, {plan[0][0]} then _01 on (tools/kit.py new-sfx-block)")
            continue
        for sfx_id, as_id, sound in plan:
            in_block[sfx_id] = name
            got = by_id[sfx_id]["as"]
            if got != as_id:
                want = (f"DEFINE_MOD_SFX({bank}, {sfx_id}, ...): {sound}'s first slot, its channel" if as_id is None
                        else f"DEFINE_MOD_SFX_AS({bank}, {sfx_id}, {as_id}, ...): "
                        + ("silent" if sound is None else f"{sound}, {as_id}'s channel"))
                errors.append(f"src/mod_sfx.def: {sfx_id} isn't its slot in {where}: it's {want}")
        # Its sounds against the table: each one some slot's, and a line of its family named for one of them
        # (NA_SE_MOD_BODY_UH beside the block NA_SE_MOD_BODY_VOICE) that sound's line, never another's
        sounds = getattr(block, "SOUNDS", {})
        firsts = {sound: sfx_id for sfx_id, as_id, sound in plan if as_id is None}
        for sound in sounds:
            if sound not in firsts:
                errors.append(f"{where}: {sound} is in SOUNDS and no slot plays it")
        family = plan[0][0].rsplit("_", 1)[0] + "_"
        planned = {sfx_id for sfx_id, _a, _s in plan}
        for line in lines:
            sound = line["id"][len(family):].lower()
            if line["id"] in planned or not line["id"].startswith(family) or sound not in firsts:
                continue
            if line["as"] != firsts[sound]:
                errors.append(f"src/mod_sfx.def: {line['id']} is named for {where}'s {sound}, whose line is "
                              f"{firsts[sound]}: DEFINE_MOD_SFX_AS({line['bank']}, {line['id']}, {firsts[sound]}, ...)")
    for line in lines:
        target = line["as"]
        if target is None or target == seqkit.SFX_SILENT:
            continue
        if target not in by_id or by_id[target]["as"] is not None or by_id[target]["bank"] != line["bank"]:
            errors.append(f"src/mod_sfx.def: {line['id']} plays {target}'s channel, which isn't a line of the "
                          f"{line['bank'].lower()} bank with a sound of its own (or {seqkit.SFX_SILENT})")
    return in_block


def gap_ids(decomp):
    """The ids the game's C side has and sequence 0 hasn't: the bank tables' "#ifndef _LANGUAGE_ASEQ" blocks (the
    decomp's own @bug: played, one indexes past the end of its bank's table in sequence 0 and runs whatever bytes are
    there as the channel's commands). Read from the game's own tables"""
    out = []
    for table in TABLES:
        text = run("git", "-C", decomp, "show", f"HEAD:include/tables/sfx/{table}")
        for block in re.findall(r"^#ifndef _LANGUAGE_ASEQ\n(.*?)^#endif", text, re.M | re.S):
            out += re.findall(r"DEFINE_SFX\(\s*\w+\s*,\s*(\w+)", block)
    return out


def check_gap_ids(mod, decomp, errors):
    """No C of the mod's plays an id of the gap (comments aside): it has no sound, and what it does instead depends
    on the bytes past its bank's table, the mod's own lines among them (src/mod_sfx_bank.h)"""
    ids = gap_ids(decomp)
    if not ids:
        errors.append("found no ids in the game's bank tables' \"#ifndef _LANGUAGE_ASEQ\" blocks: has their format "
                      "changed? (tools/check_sfx.py reads them)")
        return
    named = re.compile(r"\b(" + "|".join(ids) + r")\b")
    comment = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
    files = [p for p in (mod / "src").rglob("*") if p.suffix in (".c", ".h", ".def")]
    files += sorted((mod / "tools/templates").glob("*.in"))
    for path in sorted(files):
        text = comment.sub(lambda c: "\n" * c.group(0).count("\n"), path.read_text(errors="replace"))
        for m in named.finditer(text):
            errors.append(f"{path.relative_to(mod)}:{text.count(chr(10), 0, m.start()) + 1}: {m.group(1)} is an id "
                          "sequence 0 has no sound for (its bank's table ends before it: played, its channel runs "
                          "stray bytes as commands): play another of the game's, or one of the mod's own (tools/kit.py "
                          "new-sfx)")


def check_font3(mod, decomp, errors):
    """With the ROM extracted: seqkit's names for Soundfont_3 are the programs and drums they say (seqkit.FONT3,
    FONT3_DRUMS)"""
    font = seqkit.game_font(decomp, seqkit.FONT)
    if font is None:
        print("== seqkit's Soundfont_3 names not checked: no ROM extracted (decomp/extracted)")
        return
    programs = {i["program"]: i["sample"] for i in font["instruments"]}
    drums = [(d["lo"], d["hi"], d["sample"]) for d in font["drums"]]
    for name, (program, sample) in seqkit.FONT3.items():
        if programs.get(program) != sample:
            errors.append(f"tools/seqkit.py: {name} is program {program}, {programs.get(program) or 'none'} in the "
                          f"game's Soundfont_3, not {sample}")
    for name, (index, sample) in seqkit.FONT3_DRUMS.items():
        found = next((s for lo, hi, s in drums if lo <= index <= hi), None)
        if found != sample:
            errors.append(f"tools/seqkit.py: drum {name} ({index}) is {found or 'no drum'} in the game's Soundfont_3, "
                          f"not {sample}")
    for name, (span, sample) in seqkit.FONT3_DRUM_RANGES.items():
        if (span[0], span[1], sample) not in drums:
            errors.append(f"tools/seqkit.py: {name} {span[0]}-{span[1]} isn't a drum of {sample} in the game's "
                          "Soundfont_3")
    print(f"== seqkit's Soundfont_3 names: {len(seqkit.FONT3)} programs, {len(seqkit.FONT3_DRUMS)} drum notes and "
          f"{len(seqkit.FONT3_DRUM_RANGES)} drums' ranges, as the game's font has them")


def check(mod, decomp):
    errors = []
    check_gap_ids(mod, decomp, errors)
    check_font3(mod, decomp, errors)
    lines = seqkit.sfx_lines(mod / "src/mod_sfx.def")
    instruments = seqkit.mod_instruments()
    in_block = check_blocks(mod, decomp, lines, errors)
    seen = set()
    for line in lines:
        if line["bank"] not in BANKS:
            errors.append(f"src/mod_sfx.def: {line['id']}: bank {line['bank']} isn't one the mod adds to "
                          f"({', '.join(BANKS)})")
        if line["id"] in seen:
            errors.append(f"src/mod_sfx.def: {line['id']} is there twice")
        seen.add(line["id"])
        if line["as"] is None and line["id"] not in in_block and not (mod / "tools/sfx" / f"{line['name']}.py").is_file():
            errors.append(f"src/mod_sfx.def: {line['id']} has no sound, tools/sfx/{line['name']}.py")
        if line["name"].startswith("trial_") and seqkit.TRIAL_SFX.get(line["name"]) != line["bank"]:
            errors.append(f"src/mod_sfx.def: {line['id']}: a sound of the trial build's (tools/kit.py trial) not in "
                          "seqkit.TRIAL_SFX, by its bank: the room kept for the trial's sounds is counted from it")
    named = {line["name"] for line in lines}
    for path in sorted((mod / "tools/sfx").glob("*.py")) if (mod / "tools/sfx").is_dir() else []:
        if path.stem not in named:
            errors.append(f"tools/sfx/{path.name}: no line of src/mod_sfx.def is {seqkit.SFX_PREFIX}{path.stem.upper()}")
    check_samples(mod, errors)
    if errors:
        return errors

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        fonts = tmp / "fonts"
        font_headers(decomp, fonts, instruments)

        # The patch's lines with nothing of the mod's: the game's own sequence 0
        game = assemble(decomp, tree_of(decomp, tmp / "game", True, {}), fonts, (tmp / "game").resolve())
        empty_inc = "// (no sounds)\n"
        bare = tree_of(decomp, tmp / "bare", False, {
            "src/mod_sfx_bank.h": (decomp / "src/mod_sfx_bank.h").read_text(), "src/mod_sfx.def": "",
            "assets/audio/sequences/mod_sfx.inc": empty_inc, "assets/audio/sequences/mod_seq0_fonts.inc": empty_inc})
        bare_out = assemble(decomp, bare, fonts, bare.resolve())
        if bare_out[0] != game[0] or bare_out[1] != game[1]:
            errors.append("sequence 0 with the patch's lines and no sound of the mod's isn't the game's own "
                          f"({len(bare_out[0])} bytes against {len(game[0])}, fonts {list(bare_out[1])} against "
                          f"{list(game[1])}): src/mod_sfx_bank.h or the patch's lines in seq_0.prg.seq add something")
        print(f"== sequence 0 without the mod's sounds: the game's own, {len(game[0])} bytes, fonts {list(game[1])}")

        # The mod's: as the build has it (the decomp's patched files and the mod's copied in by setup.sh)
        data, font_list, symbols, undefined = assemble(decomp, tree_of(decomp, tmp / "mod", False, {
            rel: (decomp / rel).read_text() for rel in ("src/mod_sfx_bank.h", "src/mod_sfx.def",
                                                        "assets/audio/sequences/mod_sfx.inc",
                                                        "assets/audio/sequences/mod_seq0_fonts.inc")}),
            fonts, (tmp / "mod").resolve())
    if undefined:
        errors.append(f"sequence 0 with the mod's sounds names what nothing defines: {', '.join(sorted(undefined))} "
                      "(an instrument or effect its bank's font hasn't, or a sound with no channel: tools/gen_sfx.py)")
    if len(data) > 0xFFFF:
        errors.append(f"sequence 0 is {len(data)} bytes with the mod's sounds: past its 16-bit offsets (0xFFFF)")
    # The mod's fonts first (a body's voice font before its own, each named from the list's end), then the game's
    mine = sorted((f for f in seqkit.MOD_FONTS if seqkit.font_instruments(f, instruments)),
                  key=lambda f: -seqkit.MOD_FONTS[f][3])
    want = [seqkit.MOD_FONTS[f][0] for f in mine]
    if instruments and list(font_list) != want + list(game[1]):
        errors.append(f"sequence 0's fonts are {list(font_list)}: the mod's own ({', '.join(map(str, want))}) go "
                      f"first, before the game's {list(game[1])} (assets/audio/sequences/mod_seq0_fonts.inc)")
    for f in mine:
        if len(font_list) - 1 - list(font_list).index(seqkit.MOD_FONTS[f][0]) != seqkit.MOD_FONTS[f][3]:
            errors.append(f"sequence 0's font {seqkit.MOD_FONTS[f][0]} isn't {seqkit.MOD_FONTS[f][3]} from its "
                          "list's end, what its voices' font command names (seqkit.MOD_FONTS)")
    # Each bank's table in sequence 0: the label its table pass starts (".table X" before the bank's #include)
    seq_text = (decomp / SEQ0).read_text()
    labels = {m.group(2): m.group(1) for m in re.finditer(r"\.table(?:_unaligned)? (\w+)\s*\n\s*#include \"([\w.]+)\"",
                                                         seq_text)}
    trial = [line for line in lines if line["name"] in seqkit.TRIAL_SFX]
    for bank, (table, first, most) in BANKS.items():
        ids = c_ids(decomp, table)
        # The trial build's lines (kept room: the mod's own may use all the rest, and the trial's copy still fits)
        kept = sum(1 for b in seqkit.TRIAL_SFX.values() if b == bank)
        own = len(ids) - sum(1 for line in trial if line["bank"] == bank)
        if own + kept > most:
            errors.append(f"the {bank.lower()} bank has {own} sounds with the mod's, past the {most - kept} it may have "
                          f"(the {most} sequence 0 can reach, include/sfx.h, less {kept} kept for the trial build's)")
        for line in lines:
            if line["bank"] != bank:
                continue
            if line["id"] not in ids:
                errors.append(f"{line['id']}: not in the {bank.lower()} bank's ids in C (src/mod_sfx_bank.h)")
                continue
            c_id = first + ids.index(line["id"])
            seq_id = symbols.get(line["id"])
            if seq_id != c_id:
                errors.append(f"{line['id']}: 0x{c_id:04X} in C but {'none' if seq_id is None else hex(seq_id)} in "
                              "sequence 0: its bank's gap (src/mod_sfx_bank.h's MOD_SFX_GAP) isn't the game's")
                continue
            # Its entry in the bank's table is its channel: what sequence 0 calls when the game plays the id
            if table not in labels or labels[table] not in symbols:
                errors.append(f"sequence 0 has no table for the {bank.lower()} bank (.table before #include \"{table}\")")
                continue
            at = symbols[labels[table]] + 2 * (c_id - first)
            entry = int.from_bytes(data[at:at + 2], "big") if 0 <= at < len(data) - 1 else None
            chan = f"CHAN_{line['id'] if line['as'] is None else line['as']}"
            if entry != symbols.get(chan):
                errors.append(f"{line['id']}: its entry in sequence 0's {bank.lower()} table is "
                              f"{'missing' if entry is None else hex(entry)}, not its channel, {chan}")
    # What the mod's sounds add to sequence 0 (its size comes off the audio heap's misc pool, its sample DMA buffers):
    # each sound's channel, layers and envelopes (gen_sfx.py writes them a sound at a time, so a sound's bytes run from
    # its channel to the next one's, the last's to the sequence's end, SEQ_0_END, before its padding) and its table
    # entry; the trial build's apart, held to the room kept for them
    growth = len(data) - len(game[0])
    end = symbols.get("SEQ_0_END", len(data))
    starts = sorted(addr for name, addr in symbols.items()
                    if name == "CHAN_MOD_SFX_SILENT" or name.startswith(f"CHAN_{seqkit.SFX_PREFIX}"))
    trial_bytes = 0
    for line in trial:
        at = symbols.get(f"CHAN_{line['id']}")
        if at is not None:
            later = [a for a in starts if a > at]
            trial_bytes += (later[0] if later else end) - at + 2
    own_max = seqkit.MOD_SFX_MAX - seqkit.TRIAL_SFX_ROOM
    if growth - trial_bytes > own_max:
        errors.append(f"the mod's sounds add {growth - trial_bytes} bytes to sequence 0, past the {own_max} they may "
                      f"(seqkit.MOD_SFX_MAX, {seqkit.MOD_SFX_MAX}, less {seqkit.TRIAL_SFX_ROOM} kept for the trial "
                      "build's): each byte comes off the audio heap's sample DMA buffers (docs/how-it-works.md), so "
                      "fewer or shorter sounds, or the budget raised on purpose")
    if trial_bytes > seqkit.TRIAL_SFX_ROOM:
        errors.append(f"the trial build's sounds add {trial_bytes} bytes to sequence 0, past the "
                      f"{seqkit.TRIAL_SFX_ROOM} kept for them (seqkit.TRIAL_SFX_ROOM)")
    if not errors:
        print(f"== {len(lines)} sounds of the mod's, the same ids in C and in sequence 0 ({len(data)} bytes, "
              f"{growth:+d}: the mod's own {growth - trial_bytes} of {own_max}"
              + (f", the trial's {trial_bytes} of {seqkit.TRIAL_SFX_ROOM}" if trial else "")
              + f"), {len(instruments)} instruments of its own")
    return errors


def main():
    if sys.argv[1] == "--fonts":
        font_headers(Path(sys.argv[2]), Path(sys.argv[3]), seqkit.mod_instruments())
        return
    errors = check(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
