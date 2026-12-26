"""
The music composers' shared pieces (tools/gen_*_theme.py): note names, Soundfont_3's instruments, layers, channels,
envelopes, and the looping sequence around them, written for the game's sequence assembler (the decomp's aseq.h).

A song is channels (an instrument each) of layers (a line of notes each), every layer exactly one loop long. A song's
Layer is a subclass of seqkit.Layer with `length` set to its loop, and its own `note` when its notes need more (an
envelope per note, say).

A song may also name the mod's own soundfont (tools/gen_soundfont.py, its instruments in tools/instruments/) beside
Soundfont_3: sequence(..., fonts=(3, "Mod")), and every channel given the same fonts= (channel(..., fonts=(3, "Mod")),
with font="Mod" for one on the mod's own, its program an instrument's name): a channel plays the list's last font
unless it says, so sequence() refuses one that doesn't. The sound effects of the mod's own (tools/gen_sfx.py) are built here too (Sound, below), and the
mod's instruments' samples (wav(), and the synthesisers that write one: tone, bell, pluck, noise).
"""

import math
import re
import struct
from pathlib import Path

# Every song is on Soundfont_3, the boss battle instruments: it loads like the game's boss theme
FONT = 3
Q = 48  # Ticks per quarter note

# Soundfont_3 program numbers (9 is none). Some change sample with the note: HARP above E4 (to a pizzicato violin),
# PIANO below A2 (a harpsichord) and above F4 (a softer piano), HARP2 above AF4, MARIMBA above B4, and STRINGS below
# EF3 and above DF4; STRINGS and STRINGS2 are the same instrument. tools/kit.py font 3 lists them from your ROM.
FLUTE, OBOE, CLARINET, BASSOON, HORN, TRUMPET, TROMBONE, TUBA, GLOCKENSPIEL = 0, 1, 2, 3, 4, 5, 6, 7, 8
STRINGS, STRINGS2, HARP, PIANO, HARP2, MARIMBA = 10, 11, 12, 13, 14, 15
DRUMS = 127  # The drum kit

# Soundfont_3 drum kit note indices
KICK, SNARE, SNARE2, CRASH = 8, 16, 19, 26
TAIKO_LO, TAIKO_HI = 36, 41  # low timpani
# The kit's five drums, each a range of notes (first, last) on one sample, played at the note's pitch
BASS_DRUM_NOTES, SNARE_NOTES, SNARE2_NOTES, CYMBAL_NOTES, TIMPANI_NOTES = (0, 15), (16, 17), (18, 20), (21, 32), (33, 63)

# What each name is in the game's Soundfont_3 (its program and sample; a drum's index and the sample whose note range
# holds it): tools/check_sfx.py checks them against the font extracted from the ROM when there is one
FONT3 = {"FLUTE": (FLUTE, "Flute"), "HORN": (HORN, "Horn"), "TRUMPET": (TRUMPET, "Trumpet"),
         "TROMBONE": (TROMBONE, "Trombone"), "TUBA": (TUBA, "Tuba"), "GLOCKENSPIEL": (GLOCKENSPIEL, "Glockenspiel"),
         "STRINGS": (STRINGS, "Strings1"), "STRINGS2": (STRINGS2, "Strings1"), "HARP": (HARP, "Harp3"),
         "PIANO": (PIANO, "Piano"), "OBOE": (OBOE, "Oboe"), "CLARINET": (CLARINET, "Clarinet"),
         "BASSOON": (BASSOON, "Bassoon"), "HARP2": (HARP2, "Harp2"), "MARIMBA": (MARIMBA, "Marimba1")}
FONT3_DRUMS = {"KICK": (KICK, "BassDrum1"), "SNARE": (SNARE, "SnareDrum1"), "SNARE2": (SNARE2, "SnareDrum2"),
               "CRASH": (CRASH, "Cymbal"), "TAIKO_LO": (TAIKO_LO, "Timpani"), "TAIKO_HI": (TAIKO_HI, "Timpani")}
FONT3_DRUM_RANGES = {"BASS_DRUM_NOTES": (BASS_DRUM_NOTES, "BassDrum1"), "SNARE_NOTES": (SNARE_NOTES, "SnareDrum1"),
                     "SNARE2_NOTES": (SNARE2_NOTES, "SnareDrum2"), "CYMBAL_NOTES": (CYMBAL_NOTES, "Cymbal"),
                     "TIMPANI_NOTES": (TIMPANI_NOTES, "Timpani")}
GAME_FONTS = "extracted/n64-us/assets/audio/soundfonts"  # the game's fonts, once a build has extracted the ROM


def game_font_xml(decomp, index):
    """The game's soundfont `index` as extracted from the ROM (its XML's root: samples, envelopes, note ranges), or
    None without an extracted ROM"""
    import xml.etree.ElementTree as ET
    path = Path(decomp) / GAME_FONTS / f"Soundfont_{index}.xml"
    return ET.parse(path).getroot() if path.exists() else None


def _extracted(decomp, path):
    """A path the extracted XMLs name ($(BUILD_DIR)/assets/...) -> the extracted file (decomp/extracted/n64-us/...)"""
    return Path(decomp) / "extracted/n64-us" / path.replace("$(BUILD_DIR)/", "")


def game_fonts(decomp):
    """The indices of the game's soundfonts extracted from the ROM ([] without one)"""
    folder = Path(decomp) / GAME_FONTS
    return sorted(int(p.stem.split("_")[1]) for p in folder.glob("Soundfont_*.xml")) if folder.exists() else []


def game_font(decomp, index):
    """The game's soundfont `index` as extracted from the ROM, or None without an extracted ROM: a dict of its
    "name", "cache" (policy), "bank" (its sample bank's name), "envelopes" ({name: (points [(delay, arg)], release)}),
    "instruments" ([{program, name, define, envelope, sample (its main one), samples: [(sample, notes it plays, rate
    or None)]}]), "drums" ([{name, lo, hi (note indices, A0 = 0), sample, pan, envelope, rate}]), "effects"
    ([{number, name, define, sample}]) and "samples" ({name: {rate, frames, loop (start, end) or None}}, read from the extracted WAVs). Numbers
    and the decomp's names only."""
    root = game_font_xml(decomp, index)
    if root is None:
        return None
    bank_xml = _extracted(decomp, root.get("SampleBank"))
    import xml.etree.ElementTree as ET
    bank = ET.parse(bank_xml).getroot()
    paths = {s.get("Name"): _extracted(decomp, s.get("Path")).with_suffix(".wav") for s in bank.iter("Sample")}
    font = {"name": root.get("Name"), "index": index, "cache": root.get("CachePolicy"), "bank": bank.get("Name"),
            "envelopes": {}, "instruments": [], "drums": [], "effects": [], "samples": {}}
    for env in root.iter("Envelope"):
        font["envelopes"][env.get("Name")] = ([(int(p.get("Delay")), int(p.get("Arg"))) for p in env.iter("Point")],
                                              int(env.get("Release", 0)))
    used = []
    for inst in root.iter("Instrument"):
        lo, hi = inst.get("RangeLo"), inst.get("RangeHi")
        samples = []
        if lo:
            samples.append((inst.get("SampleLo"), f"below {lo}", inst.get("SampleRateLo")))
        notes = f"{lo}-{hi}" if lo and hi else f"{lo} up" if lo else f"up to {hi}" if hi else "all"
        samples.append((inst.get("Sample"), notes, inst.get("SampleRate")))
        if hi:
            samples.append((inst.get("SampleHi"), f"above {hi}", inst.get("SampleRateHi")))
        samples = [(s, notes, int(rate) if rate else None) for s, notes, rate in samples]
        used += [s for s, _, _ in samples]
        font["instruments"].append({"program": int(inst.get("ProgramNumber")), "name": inst.get("Name"),
                                    "define": f"SF{index}_{inst.get('Name')}", "envelope": inst.get("Envelope"),
                                    "sample": inst.get("Sample"), "samples": samples})
    for drum in root.iter("Drum"):
        if drum.get("Sample") is None:  # an empty slot
            continue
        lo = pitch(drum.get("NoteStart") or drum.get("Note"))
        hi = pitch(drum.get("NoteEnd") or drum.get("Note"))
        font["drums"].append({"name": drum.get("Name"), "lo": lo, "hi": hi, "sample": drum.get("Sample"),
                              "pan": int(drum.get("Pan", 64)), "envelope": drum.get("Envelope"),
                              "rate": int(drum.get("SampleRate")) if drum.get("SampleRate") else None})
        used.append(drum.get("Sample"))
    for number, effect in enumerate(root.iter("Effect")):
        if effect.get("Sample") is None:  # an empty slot, still numbered
            continue
        font["effects"].append({"number": number, "name": effect.get("Name"), "define": f"SF{index}_{effect.get('Name')}",
                                "sample": effect.get("Sample")})
        used.append(effect.get("Sample"))
    for name in dict.fromkeys(used):
        path = paths.get(name)
        if path is None or not path.exists():
            font["samples"][name] = None
            continue
        data = path.read_bytes()
        _, _, rate, frames = wav_info(data)
        font["samples"][name] = {"rate": rate, "frames": frames, "loop": wav_loop(data)}
    return font

NAMES = ["C", "DF", "D", "EF", "E", "F", "GF", "G", "AF", "A", "BF", "B"]


def pitch(name):
    """'D4', 'EF4', 'CS5' (sharp) -> the sequence's note number (A0 = 0, C1 = 3)"""
    octave = int(name[-1])
    note = name[:-1]
    if note.endswith("S"):
        idx = (NAMES.index(note[:-1]) + 1) % 12
        if note[:-1] == "B":
            octave += 1
    else:
        idx = NAMES.index(note)
    value = (octave - 1) * 12 + idx + 3
    if not 0 <= value <= 63:
        raise ValueError(f"{name} out of range")
    return value


def pitch_name(value):
    """A note number -> the sequence's PITCH_ name"""
    return f"PITCH_{NAMES[(value - 3) % 12]}{(value - 3) // 12 + 1}"


def pitch_value(name):
    """A PITCH_ name ('PITCH_DF4', as pitch_name writes it and the decomp's disassembler does) -> its note number"""
    m = re.fullmatch(r"PITCH_([A-Z]+)(\d)", name)
    return (int(m.group(2)) - 1) * 12 + NAMES.index(m.group(1)) + 3


def pname(name):
    """'D4' -> the sequence's PITCH_ name"""
    return pitch_name(pitch(name))


def transpose(name, semis):
    v = pitch(name) + semis
    return f"{NAMES[(v - 3) % 12]}{(v - 3) // 12 + 1}"


def up(name, octaves):
    return transpose(name, 12 * octaves)


def triad(root, minor, octave):
    """A triad on `root` ('E', 'DF') in `octave`: its root, its third (minor or major) and its fifth, as names"""
    r = f"{root}{octave}"
    return r, transpose(r, 3 if minor else 4), transpose(r, 7)


def units_per_tick(tempo):
    """Envelope points count in quarter frames of the audio thread's 60 a second: the envelope is stepped each of the
    frame's audio updates, with each point's delay scaled by the number of updates over 4"""
    return 4 * 3600 / (tempo * Q)


class Layer:
    """A line of notes, `length` ticks long (each song's subclass sets it to its loop)."""
    length = None

    def __init__(self, name):
        self.name = name
        self.lines = []
        self.ticks = 0

    def note(self, p, dur, vel, gate=0):
        """A note: a name ('D4') or a note number as it's written"""
        self.lines.append(f"    notedvg {pname(p) if isinstance(p, str) else p}, {dur}, {vel}, {gate}")
        self.ticks += dur

    def drum(self, idx, dur, vel, gate=0):
        self.lines.append(f"    notedvg {idx}, {dur}, {vel}, {gate}")
        self.ticks += dur

    def rest(self, dur):
        self.lines.append(f"    ldelay {dur}")
        self.ticks += dur

    def loop(self, n, body):
        start = self.ticks
        self.lines.append(f"    loop {n}")
        body(self)
        self.lines.append("    loopend")
        self.ticks = start + (self.ticks - start) * n

    def text(self):
        if self.ticks != self.length:
            raise ValueError(f"{self.name}: {self.ticks} ticks, expected {self.length}")
        return f".layer {self.name}\n" + "\n".join(self.lines) + "\n    end\n"


def song_layer(length):
    """The Layer class of a song whose loop is `length` ticks: each of its layers is checked to fill it (a song's
    Layer = seqkit.song_layer(BAR * BARS), or a class of its own on it for notes it plays its own way)"""
    return type("Layer", (Layer,), {"length": length})


def swell(envelopes, ticks, units_per_tick, shape, reach=0.9):
    """The envelope of a note played as a recording run backwards sounds, `ticks` long: up from silence through
    `shape` ([(fraction of the note, level)...], the fractions adding up to 1), at full by `reach` of the note (by its
    end whatever the audio thread's timing), then held. Added to `envelopes` (as envelopes() takes them) once for each
    length, as ENV_SWELL_<ticks>; its name is returned for the layer's env command"""
    name = f"ENV_SWELL_{ticks}"
    if name not in envelopes:
        units = ticks * units_per_tick * reach
        envelopes[name] = [(max(1, round(units * fraction)), level) for fraction, level in shape]
    return name


def voice(name, program, vol, pan, reverb, layers, vibrato=None, bend=0, extra=(), font=FONT, fonts=(FONT,)):
    """A channel as sequence() takes it, (name, its channel() text, its layers): `vibrato` (freq, depth) a wobble in
    the pitch, `bend` the whole channel a little flat (negative) or sharp, `extra` any other lines of its own"""
    lines = []
    if vibrato:
        lines += [f"    vibfreq {vibrato[0]}", f"    vibdepth {vibrato[1]}"]
    if bend:
        lines.append(f"    bend {bend}")
    lines += list(extra)
    return name, channel(name, program, vol, pan, reverb, layers, lines, font, fonts), layers


def channel(name, program, vol, pan, reverb, layers, extra=(), font=FONT, fonts=(FONT,)):
    """A channel playing `layers` on `program` (DRUMS for the drum kit) for the whole loop; `extra` are its own lines
    (vibrato, bend). In a song of more than one font, every channel is given the song's `fonts` (as sequence() is
    given them: sequence() refuses a channel that wasn't) and its own `font`: FONT's programs are numbers, the mod's
    own ("Mod") its instruments' names."""
    if font not in fonts:
        raise ValueError(f"{name}: font {font} isn't one of its song's, {tuple(fonts)}: a channel of a song of more "
                         "than one font is given the song's fonts= and its own font=")
    if program == DRUMS:
        instr = "FONTANY_INSTR_DRUM"
    elif font == "Mod":
        instr = mod_instrument_define(program)
    else:
        instr = f"SF{font}_INST_{program}"
    lines = [f".channel {name}", "    noshort"]
    if len(fonts) > 1:
        # A song's channels play its last font unless told: the font command counts from the end of its list
        lines.append(f"    font {len(fonts) - 1 - list(fonts).index(font)}")
    lines += [f"    instr {instr}", f"    vol {vol}", f"    pan {pan}", f"    reverb {reverb}"]
    lines += list(extra)
    for i, lay in enumerate(layers):
        lines.append(f"    ldlayer {i}, {lay.name}")
    lines += ["    delay LOOP_LEN", "    end", ""]
    return "\n".join(lines)


def envelopes(envs):
    """The .envelope blocks for {name: [(delay, level)...]}: the swells (ENV_SWELL_<ticks>) by length, then the rest"""
    def key(item):
        name = item[0]
        return (0, int(name.split("_")[-1])) if name.startswith("ENV_SWELL_") else (1, 0)

    return "".join(f".envelope {name}\n" + "".join(f"    point {d}, {v}\n" for d, v in points) + "    hang\n\n"
                   for name, points in sorted(envs.items(), key=key))


def font_header(font):
    """A font's header for a sequence (its instruments' names, and its number in the sequence's list of fonts)"""
    return MOD_FONT_HEADER if font == "Mod" else f"Soundfont_{font}.h"


def sequence(script, about, name, vol, tempo, loop_len, channels, envs="", fonts=(FONT,)):
    """The whole sequence: `channels` (each (name, its channel() text, its layers)) started together, looping every
    `loop_len` ticks, then their layers and the envelopes' text (envelopes()). `script` writes it, `about` says what
    it is. `fonts`: the soundfonts it loads, in order (FONT alone, or with the mod's own, "Mod")."""
    if len(fonts) > 1:
        # Every channel names its font: one that doesn't plays the list's last, whose program numbers aren't its own
        for c in channels:
            if not re.search(r"^\s*font ", c[1], re.M):
                raise ValueError(f"{name}: {c[0]} names no font, and {name} has {len(fonts)}: give each channel the "
                                 f"song's fonts (channel(..., fonts={tuple(fonts)}), font=\"Mod\" for one on the "
                                 "mod's own)")
    mask = (1 << len(channels)) - 1
    includes = "".join(f'#include "{font_header(f)}"\n' for f in fonts)
    header = f"""// Generated by tools/{script}; edit that script instead of this file.
// {about}

#include "aseq.h"
{includes}
#define LOOP_LEN {loop_len}

.startseq {name}

.sequence SEQ_START
    mutebhv 0x20
    mutescale 50
    initchan 0b{mask:016b}
    vol {vol}
    tempo {tempo}
SEQ_LOOP:
"""
    body = "".join(f"    ldchan {i}, {c[0]}\n" for i, c in enumerate(channels))
    body += "    delay LOOP_LEN\n    jump SEQ_LOOP\n\n"
    chans = "\n".join(c[1] for c in channels)
    layers = "\n".join(lay.text() for c in channels for lay in c[2])
    return header + body + chans + "\n" + layers + "\n" + envs + f".endseq {name}\n"


# ---------------------------------------------------------------------------------------------------------------------
# The mod's own soundfont (tools/gen_soundfont.py; docs/how-it-works.md, "Sound effects and the mod's soundfont")

MOD_FONT = 0x29  # Its index: the game's are 0 to 0x28, and the soundfont table can't have a gap
MOD_SAMPLE_BANK = 3  # Its samples' bank: the game's are 0 to 2 (1 is another name for 0)
MOD_FONT_HEADER = "Soundfont_Mod.h"  # sfc's header for it: SF41_<NAME> for each instrument's program number
# Sequence 0 loads the mod's font first, before its own two (the patch, seq_0.prg.seq): the font command counts from
# the end of a sequence's list, so the game's two stay 1 and 0 and the mod's is 2
MOD_FONT_IN_SEQ0 = 2
# The most the font may be, in bytes: what the audio heap's permanent pool has free once sequence 0 and 1 and the
# game's three fonts are in it (PERMANENT_POOL_SIZE's 0x430 to spare, src/audio/session_init.c), less a little. Past it
# the font wouldn't load (the play test reads the pool), and the pool can't grow but from the room the audio heap keeps
# for the samples' DMA buffers, which the game already uses to the last byte (docs/how-it-works.md). The play test
# reads the pool: 1072 bytes free (0x430, as worked out) with no font of the mod's, 832 with the trial's 240-byte bell
MOD_FONT_MAX = 0x400
# Of it, what the trial build's bell takes (tools/kit.py trial adds it to the mod's own: 240 bytes measured, alone or
# beside others), kept for it: the mod's own instruments have MOD_FONT_MAX less this (scripts/check.sh holds both)
TRIAL_FONT_ROOM = 0x100
INSTRUMENTS_DIR = Path(__file__).resolve().parent / "instruments"

# A body's voice font, the mod's second (an instrument's FONT = "body"; tools/kit.py new-instrument --font body): a
# body's fuller voice, more than the permanent pool's room holds. It's CACHE_LOAD_PERSISTENT, put in sequence 0's font
# list before the mod's own font (so sequence 0 loads it after every audio heap reset, as it loads its other fonts, and
# its voices name it `font 3`: the list counts from its end), and its room in the persistent font cache is moved there
# from the temporary sample cache by the patch's lines in AudioHeap_Init (src/mod_audio_room.h, which
# tools/gen_soundfont.py writes from these: no room taken while the font has no instrument). The misc pool, the audio
# heap's total and so the sample DMA buffers stay as they were.
MOD_BODY_FONT = 0x2A  # Its index, after the mod's own (the soundfont table can't have a gap)
MOD_BODY_FONT_HEADER = "Soundfont_ModBody.h"  # sfc's header for it: SF42_<NAME> for each instrument's program number
MOD_BODY_FONT_IN_SEQ0 = 3  # What its voices' font command names: before the mod's own font in sequence 0's list
# Its first program: 0 to 3 left empty, so a stray `font 3` with one of the mod's own font's low programs is silent
MOD_BODY_FONT_FIRST_PROGRAM = 4
# The most it may be, in bytes (the persistent font cache grows by this, scripts/check.sh holds the font to it): 16
# samples at 0x70 each (header, book and loop), six instruments, an envelope and the programs' table
MOD_BODY_FONT_MAX = 0x800
# What the temporary sample cache gives up for it (0xDC800 in most specs: 1.4%): the font's room, the kilobyte
# MOD_SFX_MAX was raised by for the same voice (sequence 0 grows the permanent pool, which comes off the misc pool) and
# 0x40 for the caches' own headers. So the misc pool has as much room past the temporary sample cache as it had, and
# the sample DMA buffers, allocated last from it, stay as many (the play test's floor, tools/mod_memory.py's FLOORS)
MOD_BODY_FONT_ROOM = MOD_BODY_FONT_MAX + 0x400 + 0x40
# The mod's fonts by an instrument's FONT: its index, its sfc name, its header, its place in sequence 0's font list
# counted from the end (what a voice on it names: `font N`) and its first program number
MOD_FONTS = {
    "mod": (MOD_FONT, "Soundfont_Mod", MOD_FONT_HEADER, MOD_FONT_IN_SEQ0, 0),
    "body": (MOD_BODY_FONT, "Soundfont_ModBody", MOD_BODY_FONT_HEADER, MOD_BODY_FONT_IN_SEQ0,
             MOD_BODY_FONT_FIRST_PROGRAM),
}


def mod_instruments():
    """The mod's instruments, by name: tools/instruments/<name>.py each, their program numbers in this order"""
    return sorted(p.stem for p in INSTRUMENTS_DIR.glob("*.py")) if INSTRUMENTS_DIR.is_dir() else []


INSTRUMENT_FIELDS = ("RATE", "BASE_NOTE", "LOOP", "ENVELOPE", "RELEASE", "SAMPLE")
MOD_SAMPLES = "assets/audio/samples/Mod"  # The mod's instruments' samples (relative to the mod), its own or written


_INSTRUMENTS = {}


def instrument(name):
    """An instrument's description, tools/instruments/<name>.py (tools/templates/instrument.py.in), read once"""
    import importlib.util  # noqa: E402

    path = INSTRUMENTS_DIR / f"{name}.py"
    key = (name, path.stat().st_mtime_ns if path.is_file() else None)
    if key in _INSTRUMENTS:
        return _INSTRUMENTS[key]
    spec = importlib.util.spec_from_file_location(f"instrument_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for field in INSTRUMENT_FIELDS:
        if not hasattr(module, field):
            raise SystemExit(f"error: tools/instruments/{name}.py has no {field} (tools/templates/instrument.py.in)")
    if getattr(module, "FONT", "mod") not in MOD_FONTS:
        raise SystemExit(f"error: tools/instruments/{name}.py: FONT {module.FONT!r} is none of the mod's fonts "
                         f"({', '.join(MOD_FONTS)})")
    if hasattr(module, "SAMPLES"):
        # Another game's samples (pieces of the fill, tools/foreign.py's MOD_FOREIGN_SAMPLE lines): (low, normal,
        # high), key-ranged by RANGES (the low one's last note, the high one's first), or one alone (normal: no
        # RANGES), none of the mod's own
        if (module.SAMPLE is not None or hasattr(module, "sample") or module.LOOP is not None or
                len(module.SAMPLES) not in (1, 3) or
                len(getattr(module, "RANGES", ())) != (2 if len(module.SAMPLES) == 3 else 0)):
            raise SystemExit(f"error: tools/instruments/{name}.py: an instrument of another game's samples has SAMPLES "
                             "(low, normal, high: their pieces' names) and RANGES (low's last note, high's first), or "
                             "one sample and no RANGES; SAMPLE None, no sample() and LOOP None (they play once)")
        _INSTRUMENTS[key] = module
        return module
    if (module.SAMPLE is None) == (not hasattr(module, "sample")):
        raise SystemExit(f"error: tools/instruments/{name}.py: an instrument's sound is SAMPLE (a WAV file of yours) "
                         "or sample() (made by tools/gen_soundfont.py), one of them")
    _INSTRUMENTS[key] = module
    return module


instrument_module = instrument  # (Sound.layer's own argument is named `instrument`)


def foreign_sample_notes(name):
    """{sample piece: the note it sounds on at its own pitch} of an instrument of another game's samples: low on RANGES'
    first, normal on BASE_NOTE, high on RANGES' second (one alone on BASE_NOTE)"""
    module = instrument(name)
    samples = foreign_samples(module)
    notes = (module.RANGES[0], module.BASE_NOTE, module.RANGES[1]) if len(samples) == 3 else (module.BASE_NOTE,)
    return {s: pitch(n) for s, n in zip(samples, notes)}


def foreign_note(name, piece):
    """The note an instrument of another game's samples plays `piece` on, at its own pitch ('C5'): a voice's sound
    names the sample it means, never a note by hand"""
    module = instrument(name.lower())
    samples = foreign_samples(module)
    notes = (module.RANGES[0], module.BASE_NOTE, module.RANGES[1]) if len(samples) == 3 else (module.BASE_NOTE,)
    if piece not in samples:
        raise ValueError(f"{name.upper()} has no sample {piece} (its: {', '.join(samples) or 'none'})")
    return notes[samples.index(piece)]


def foreign_said(s, name, piece, rate, velocity=110):
    """A layer of `s` playing one of another game's samples whole, at its own pitch (a voice's line)"""
    lay = s.layer(instrument=name)
    lay.note(foreign_note(name, piece), foreign_sample_ticks(piece, rate), velocity)
    return lay


def instrument_font(name):
    """Which of the mod's fonts an instrument is in: its FONT, "mod" (the mod's own) unless it says"""
    return getattr(instrument(name), "FONT", "mod")


def font_instruments(font, names=None):
    """[(name, program number)...] of a font of the mod's (MOD_FONTS' key), in tools/instruments/' order"""
    first = MOD_FONTS[font][4]
    mine = [n for n in (mod_instruments() if names is None else names) if instrument_font(n) == font]
    return [(n, first + i) for i, n in enumerate(mine)]


def has_body_font():
    """Whether the mod has a body's voice font (an instrument whose FONT is "body"): the play test then finds it
    loaded (an instrument list it can't read, a test's stand-in, counts as none)"""
    try:
        return bool(font_instruments("body"))
    except (OSError, SystemExit, ImportError):
        return False


def sample_font(sample):
    """The font of the instrument that plays a sample of another game's (its book is in that font), or None"""
    for name in mod_instruments():
        if sample in foreign_samples(instrument(name)):
            return instrument_font(name)
    return None


def foreign_samples(module):
    """An instrument's samples of another game's (its SAMPLES: low, normal, high), or ()"""
    return tuple(getattr(module, "SAMPLES", ()))


def foreign_sample_bytes(piece, fills=None):
    """A foreign sample's frames' length in bytes: its program's number root BYTES (tools/fills/<piece>.fill, which
    tools/foreign.py write makes from the player's ROM: a derived number), what its placeholder and its hole hold"""
    import fillkit  # noqa: E402 - the program's reader

    path = Path(fills or Path(__file__).resolve().parent / "fills") / f"{piece}.fill"
    if not path.is_file():
        raise SystemExit(f"error: {piece}: no program (tools/fills/{piece}.fill: tools/foreign.py write, with your "
                         "ROM), so no length for its sample")
    found, _sources = fillkit.parse_program(path.read_text(), str(path))
    got = [r for r in found.roots if r[0] == "BYTES" and r[2] == "number"]
    if not got:
        raise SystemExit(f"error: tools/fills/{piece}.fill has no number root BYTES (a voice's sample piece's)")
    return got[0][1]


def foreign_sample_ticks(piece, rate):
    """How long a foreign sample plays at its own note, in sequence 0's ticks (SFX_TICKS a second), rounded up: a
    note on it that long plays it whole (VADPCM: 16 frames in 9 bytes)"""
    frames = foreign_sample_bytes(piece) * 16 // 9
    return -(-frames * SFX_TICKS // rate)


def foreign_placeholder(frames_bytes, rate):
    """A foreign sample's stand-in, an AIFC the decomp's sbc and sfc read as a VADPCM sample: `frames_bytes` zero
    bytes of frames (its hole in the sample bank; the patcher fills them), a book of order 2 with two predictors all
    zeros (its hole in the soundfont: sfc keeps each zero book its own), no loop, `rate` a second. The mod's own bytes:
    the chunks' headers and lengths only"""
    def chunk(kind, body):
        return kind + struct.pack(">I", len(body)) + body + (b"\0" if len(body) & 1 else b"")

    def pstring(text):
        raw = bytes([len(text)]) + text.encode()
        return raw + (b"\0" if len(raw) & 1 else b"")

    if frames_bytes <= 0 or frames_bytes & 1:
        raise ValueError("a foreign sample's frames are an even count of bytes, more than none")
    # The rate as an 80-bit float: sign and exponent (biased 16383), then a 64-bit mantissa with its 1 explicit
    exp = int(rate).bit_length() - 1
    f80 = struct.pack(">HQ", 16383 + exp, int(rate) << (63 - exp))
    comm = chunk(b"COMM", struct.pack(">hHHh", 1, (frames_bytes * 16 // 9) >> 16, (frames_bytes * 16 // 9) & 0xFFFF,
                                      16) + f80 + b"ADP9" + pstring("Nintendo/SGI VADPCM 9-bytes/frame"))
    codes = chunk(b"APPL", b"stoc" + pstring("VADPCMCODES") + struct.pack(">hHH", 1, 2, 2) + bytes(64))
    ssnd = chunk(b"SSND", struct.pack(">ii", 0, 0) + bytes(frames_bytes))
    body = b"AIFC" + comm + codes + ssnd
    return b"FORM" + struct.pack(">I", len(body)) + body


def instrument_sample(name, module, mod=None):
    """The WAV file the build plays for an instrument, relative to the mod: the one written from its sample(); or its
    recording (SAMPLE) when the recording's own loop (its smpl chunk, which sampleconv reads) is LOOP, and otherwise
    the recording's copy with LOOP's (recording_copy(), written by tools/gen_soundfont.py)"""
    if module.SAMPLE is None:
        return f"{MOD_SAMPLES}/{name}.wav"
    path = Path(mod or Path(__file__).resolve().parent.parent) / module.SAMPLE
    if not path.is_file() or wav_loop(path.read_bytes()) == (tuple(module.LOOP) if module.LOOP else None):
        return module.SAMPLE
    return f"{MOD_SAMPLES}/{name}.build.wav"


def recording_copy(data, loop):
    """A recording's WAV with `loop` (start, end) as its own (or none): its smpl chunk replaced, the rest as it was"""
    channels, bits, rate, frames = wav_info(data)
    chunks, pos = b"", 12
    while pos + 8 <= len(data):
        kind, size = data[pos:pos + 4], int.from_bytes(data[pos + 4:pos + 8], "little")
        if kind != b"smpl":
            chunks += data[pos:pos + 8 + size] + (b"\0" if size & 1 else b"")
        pos += 8 + size + (size & 1)
    if loop is not None:
        chunks += _smpl(rate, loop)
    return b"RIFF" + (4 + len(chunks)).to_bytes(4, "little") + b"WAVE" + chunks


SFX_PREFIX = "NA_SE_MOD_"
# The most the mod's sound effects may add to sequence 0, in bytes: its channels, layers and envelopes, its table
# entries and a bank's gap filled. Sequence 0's size is in the audio heap's permanent pool, so every byte comes off the
# misc pool, whose last allocation, the sample DMA buffers, is already short in most scenes (docs/how-it-works.md, "Sound
# effects and the mod's soundfont", its audio heap measured: the play test reads 82 of 96 at the least, specs 0 to 9
# being one row). 0x800 costs at most four of the small (0x200) buffers, about thirty sounds of the size new-sfx starts
# with, and the play test's floor
# is 78 (tools/mod_memory.py FLOORS); raised only on purpose, with what it costs. Raised to 0xC00 for a body's fuller
# voice (a body's): the kilobyte more is paid for by the temporary sample cache (MOD_BODY_FONT_ROOM), so the DMA
# buffers' floor holds
MOD_SFX_MAX = 0xC00
# Of it, and of the banks' room, what the trial build's sounds take (tools/kit.py trial adds them to the mod's own):
# their bytes, measured by tools/check_sfx.py in the trial's copy, and their lines by bank
TRIAL_SFX_ROOM = 0x80
TRIAL_SFX = {"trial_chime": "SYSTEM", "trial_growl": "ENEMY"}
_SFX_LINE = re.compile(r"^DEFINE_MOD_SFX(_AS)?\(\s*(\w+)\s*,\s*(\w+)\s*,(?(1)\s*(\w+)\s*,)\s*([^,]+?)\s*,\s*([^,]+?)\s*,"
                       r"\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*([^)]+?)\s*\)", re.M)
# An alias's sound: nothing (sequence 0's silent channel, which a bank's gap plays too)
SFX_SILENT = "MOD_SFX_SILENT"


def sfx_lines(path):
    """src/mod_sfx.def's lines, in order: [{bank, id, name (the id's NAME in lower case: its sound's file), as (an
    alias's: the id whose channel it plays, or SFX_SILENT; None for a line with a sound of its own), importance,
    distance, random, flags2, flags}...]"""
    out = []
    for m in _SFX_LINE.finditer(Path(path).read_text()):
        alias, bank, sfx_id, as_id = m.group(1), m.group(2), m.group(3), m.group(4)
        if not sfx_id.startswith(SFX_PREFIX):
            raise SystemExit(f"error: src/mod_sfx.def: {sfx_id}: a sound effect of the mod's is {SFX_PREFIX}<NAME>")
        if bool(alias) != (as_id is not None):
            raise SystemExit(f"error: src/mod_sfx.def: {sfx_id}: DEFINE_MOD_SFX_AS(bank, id, as, ...) names the line "
                             "whose sound it plays (or MOD_SFX_SILENT); DEFINE_MOD_SFX has none")
        out.append({"bank": bank, "id": sfx_id, "name": sfx_id[len(SFX_PREFIX):].lower(), "as": as_id,
                    "importance": m.group(5), "distance": m.group(6), "random": m.group(7), "flags2": m.group(8),
                    "flags": m.group(9)})
    return out


# A block of lines (tools/kit.py new-sfx-block): lines that mirror as many of the game's own in order, so that one
# offset turns each of the game's into the block's (a body's voice: Player's voice calls through the age row's
# voiceSfxIdOffset reach Link's 32 slots, NA_SE_VO_LI_SWORD_N on). Its map is tools/sfx/<name>.py (its first line's
# sound file): LIKE (the game's first line), SLOTS [(the game's line, a sound of its own or None: silent)...] in order
# and SOUNDS {sound: its builder, as a description's sound(s)}. Its lines are NA_SE_MOD_<NAME>, then _01.._<COUNT-1>
# (hex); the first slot of each sound is its line (its channel), each later one DEFINE_MOD_SFX_AS that line, and a
# silent one DEFINE_MOD_SFX_AS SFX_SILENT
SFX_BLOCK_SIZES = {"VOICE": 32}  # A block of a bank: how many lines it is (a voice: Link's 32 slots, 0x6800-0x681F)


def sfx_module(path):
    """A sound's description or a block's map, tools/sfx/<name>.py, loaded"""
    import importlib.util  # noqa: E402

    path = Path(path)
    spec = importlib.util.spec_from_file_location(f"sfx_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sfx_block_ids(name, count):
    """A block's line ids: NA_SE_MOD_<NAME>, then NA_SE_MOD_<NAME>_01 on (its slots, in hex)"""
    first = SFX_PREFIX + name.upper()
    return [first] + [f"{first}_{k:02X}" for k in range(1, count)]


def sfx_block_plan(name, slots):
    """A block's lines as its map makes them: [(id, as: None for a sound's own line, the line whose sound it plays, or
    SFX_SILENT; its sound or None)...], one a slot"""
    ids = sfx_block_ids(name, len(slots))
    owner, out = {}, []
    for sfx_id, (_game, sound) in zip(ids, slots):
        if sound is None:
            out.append((sfx_id, SFX_SILENT, None))
        elif sound in owner:
            out.append((sfx_id, owner[sound], sound))
        else:
            owner[sound] = sfx_id
            out.append((sfx_id, None, sound))
    return out


def sfx_blocks(sounds_dir):
    """{name: its map} of tools/sfx/: the descriptions that are a block's map (they have SLOTS)"""
    out = {}
    for path in sorted(Path(sounds_dir).glob("*.py")) if Path(sounds_dir).is_dir() else []:
        if "SLOTS =" in path.read_text():
            out[path.stem] = sfx_module(path)
    return out


def mod_instrument_define(name):
    """An instrument's program number's name in sequences (sfc's header): SF41_<NAME>, or SF42_<NAME> for one of the
    body's voice font"""
    return f"SF{MOD_FONTS[instrument_font(name.lower())][0]}_{name.upper()}"


# ---------------------------------------------------------------------------------------------------------------------
# Sound effects of the mod's own (tools/gen_sfx.py): a channel each in sequence 0, which its bank's channels call when
# the sound is played

SFX_TICKS = 96  # Sequence 0's ticks a second (its tempo is 120, 48 ticks a beat)
# Sequence 0's own flat envelope (full at once, then held), which its enemy bank's channels set before each sound
SFX_FLAT_ENVELOPE = "ENVELOPE_C454"
SFX_MAX_TICKS = 20 * SFX_TICKS  # The longest a sound may be: one that lasts while it's asked for loops, never longer
# A bank: (its number, SfxBankType's; its font in sequence 0, as its channels set it; the layers its channels clear
# when a sound ends, so the most a sound of it may have), read from seq_0.prg.seq's bank handlers
SFX_BANKS = {
    "PLAYER": (0, 0, 3),
    "ITEM": (1, 0, 3),
    "ENVIRONMENT": (2, 0, 3),
    "ENEMY": (3, 1, 4),
    "SYSTEM": (4, 0, 3),
    "VOICE": (6, 0, 2),
}


class SoundLayer(Layer):
    """One line of a sound's notes, on one instrument (Sound.layer gives one)"""

    def __init__(self, name, head):
        super().__init__(name)
        self.head = head  # Its instrument and settings, before its notes
        self.slide = None  # A slide_from() waiting for its note
        self.foreign = None  # An instrument of another game's samples it plays (its name), whose notes are checked
        self.transpose = 0
        self.played = []  # (note, ticks) of each note, as given

    def slide_from(self, p, ticks):
        """The next note slides into its own pitch from `p` over its first `ticks` (portamento: the game's sounds'
        rise or fall). The engine counts a slide's length in 256ths of its note (seqplayer.c: its speed is worked out
        from the note's length times the slide's byte), so it's written once the note is: never longer than it"""
        if self.slide is not None:
            raise ValueError(f"{self.name}: a slide_from() with no note after it")
        if ticks < 1:
            raise ValueError(f"{self.name}: a slide is 1 tick or more, not {ticks}")
        self.slide = (pname(p) if isinstance(p, str) else p, ticks)

    def note(self, p, dur, vel, gate=0):
        if self.slide is not None:
            start, ticks = self.slide
            self.slide = None
            if ticks > dur:
                raise ValueError(f"{self.name}: a slide of {ticks} ticks into a note of {dur}: a slide is never longer "
                                 "than its note")
            # (0x81: the special portamento, its time a byte: 256ths of the note, 255 the whole of it)
            self.lines.append(f"    portamento 0x81, {start}, {max(1, min(255, round(256 * ticks / dur)))}")
        self.played.append((p, dur))
        super().note(p, dur, vel, gate)

    def rest(self, dur):
        if self.slide is not None:
            raise ValueError(f"{self.name}: a slide_from() before a rest: it slides into a note")
        super().rest(dur)

    def repeat(self, times, body):
        """`body(layer)`'s notes `times` times over (a hum that lasts while it's asked for)"""
        self.loop(times, body)

    def text(self):
        if not self.ticks:
            raise ValueError(f"{self.name}: no notes")
        if self.slide is not None:
            raise ValueError(f"{self.name}: a slide_from() with no note after it")
        return f".layer {self.name}\n" + "\n".join(self.head + self.lines) + "\n    end\n"


class Sound:
    """A sound effect of the mod's own: its layers (two to four at once, by its bank), each an instrument of its
    bank's font (a number: the program numbers sequence 0's own sounds use), one of that font's effects (a sample
    played as it is: effect=N), or an instrument of the mod's own (by name: a voice). Its description's sound(s) adds
    them with s.layer(...), then each layer's notes. The sound lasts as long as its longest layer."""

    def __init__(self, sfx_id, bank, instruments=()):
        if bank not in SFX_BANKS:
            raise ValueError(f"{sfx_id}: no bank {bank} ({', '.join(SFX_BANKS)})")
        self.id = sfx_id
        self.bank = bank
        self.font = SFX_BANKS[bank][1]
        self.instruments = list(instruments)
        self.layers = []
        self.envs = {}
        self.voice = None  # Whether its instruments are the mod's own (all of them) or its bank font's
        self.voice_font = None  # A voice's font of the mod's (MOD_FONTS' key)

    def layer(self, instrument=None, effect=None, transpose=0, pan=None, envelope=None, release=251):
        """A layer: `instrument` (a program number of its bank's font, or the name of one of the mod's own) or
        `effect` (an effect of its bank's font: the note's pitch is the effect, so its notes' names don't matter);
        `transpose` in semitones; `pan` 0-127 (64 the middle) against the sound's own place; `envelope` its volume's
        points [(delay, level)...] (levels 0-32700; delays count about 240 a second) and its release rate"""
        if (instrument is None) == (effect is None):
            raise ValueError(f"{self.id}: a layer is an instrument or an effect")
        n = len(self.layers)
        name = f"LAYER_{self.id}_{n}"
        voice = isinstance(instrument, str)
        if self.voice is not None and voice != self.voice:
            raise ValueError(f"{self.id}: a sound's layers are all the mod's own instruments (a voice) or all its "
                             "bank's font's")
        self.voice = voice
        head = []
        if voice:
            if instrument.lower() not in self.instruments:
                raise ValueError(f"{self.id}: no instrument {instrument} of the mod's own (tools/instruments/: "
                                 f"{', '.join(self.instruments) or 'none'})")
            # All its layers on one of the mod's fonts: the channel switches to that one for a tick
            font = instrument_font(instrument.lower())
            if self.layers and self.voice_font != font:
                raise ValueError(f"{self.id}: a voice's layers are all on one font of the mod's ({self.voice_font}'s, "
                                 f"not {instrument}'s {font})")
            self.voice_font = font
            head.append(f"    instr {mod_instrument_define(instrument)}")
        elif instrument is not None:
            head.append(f"    instr SF{self.font}_INST_{int(instrument)}")
        else:
            # An effect's number is the note's pitch (0-63) and 64 times the layer's transposition (seqplayer.c)
            if transpose or not 0 <= effect < 64 * 128:
                raise ValueError(f"{self.id}: effect {effect}: an effect's layer has no transposition of its own, "
                                 "and its number is 0 or more")
            head.append("    instr FONTANY_INSTR_SFX")
            transpose = effect // 64
        if envelope:
            env = f"ENV_{self.id}_{n}"
            self.envs[env] = envelope
            head.append(f"    env {env}, {release}")
        elif effect is not None:
            # An effect's layer takes the channel's envelope unless it has its own (an instrument's comes with it), and
            # only the enemy and voice banks' channels set theirs before each sound: the rest keep the last game sound's
            # (a hover boots' pulse). So it has its own, flat, as the enemy bank's channels give the game's effects
            head.append(f"    env {SFX_FLAT_ENVELOPE}, {release}")
        if transpose:
            head.append(f"    transpose {transpose}")
        if pan is not None:
            head.append(f"    notepan {pan}")
        lay = SoundLayer(name, head)
        lay.effect = effect
        lay.transpose = transpose
        if voice and foreign_samples(instrument_module(instrument.lower())):
            lay.foreign = instrument.lower()
        self.layers.append(lay)
        return lay

    def text(self, about):
        """Its channel, layers and envelopes, for sequence 0"""
        most = SFX_BANKS[self.bank][2]
        if not self.layers:
            raise ValueError(f"{self.id}: no layers")
        if len(self.layers) > most:
            raise ValueError(f"{self.id}: {len(self.layers)} layers, and the {self.bank.lower()} bank's channels "
                             f"clear {most}")
        for lay in self.layers:
            if lay.foreign is not None:
                # Another game's samples play only on their own notes (a note between two is the middle one's, at
                # another pitch): each note one of them, after the layer's transposition
                own = foreign_sample_notes(lay.foreign)
                for p, _dur in lay.played:
                    at = (pitch(p) if isinstance(p, str) else p) + lay.transpose
                    if at not in own.values():
                        raise ValueError(f"{self.id}: {lay.name} plays {p} on {lay.foreign.upper()}, whose samples sound "
                                         "only on their own notes (" + ", ".join(f"{s} {pitch_name(n)}" for s, n in
                                                                                   own.items()) + ")")
            if lay.effect is not None:
                # An effect's notes are the effect: every note of the layer plays it, at the pitch it was made at
                eff = f"(SF{self.font}_EFFECT_{lay.effect}-{lay.effect // 64 * 64})" if lay.effect >= 64 else \
                    f"SF{self.font}_EFFECT_{lay.effect}"
                lay.lines = [re.sub(r"(notedvg) [^,]+,", rf"\1 {eff},", ln) for ln in lay.lines]
            lay.length = lay.ticks
            if lay.ticks > SFX_MAX_TICKS:
                raise ValueError(f"{self.id}: {lay.name} is {lay.ticks} ticks, past {SFX_MAX_TICKS} (20 seconds)")
        # It ends when its first layer does (sequence 0's channels watch layer 0): the longest first
        order = sorted(self.layers, key=lambda lay: -lay.ticks)
        lines = [f"// {self.id} ({self.bank.lower()} bank): {about}", f".channel CHAN_{self.id}"]
        if self.voice:
            # The mod's font for a tick, while the layers take their instruments from it, then the bank's own back: the
            # next of the game's sounds on this channel finds it as it was
            lines.append(f"    font {MOD_FONTS[self.voice_font][3]}")
        lines += [f"    ldlayer {i}, {lay.name}" for i, lay in enumerate(order)]
        if self.voice:
            lines += ["    delay1", f"    font Soundfont_{self.font}_ID"]
        lines += ["    end", ""]
        envs = "".join(f".envelope {name}\n" + "".join(f"    point {d}, {v}\n" for d, v in points) + "    hang\n\n"
                       for name, points in self.envs.items())
        return "\n".join(lines) + "\n" + "\n".join(lay.text() for lay in order) + "\n" + envs


# ---------------------------------------------------------------------------------------------------------------------
# Samples of the mod's own instruments: mono 16-bit WAV files (assets/audio/samples/Mod/), a recording of the user's or
# written by tools/gen_soundfont.py from an instrument's sample() with these


def note_hz(name):
    """'A4' -> 440.0 (a note's frequency)"""
    return 440.0 * 2 ** ((pitch(name) - pitch("A4")) / 12)


def wav(frames, rate, loop=None):
    """A mono 16-bit WAV file's bytes: `frames` (-1.0 to 1.0, clipped), `rate` a second, `loop` (start, end) in
    frames for one that loops (a smpl chunk, which the decomp's sampleconv reads)"""
    data = bytearray()
    for v in frames:
        s = max(-32768, min(32767, int(round(v * 32767))))
        data += s.to_bytes(2, "little", signed=True)
    fmt = (1).to_bytes(2, "little") + (1).to_bytes(2, "little") + rate.to_bytes(4, "little") + \
        (rate * 2).to_bytes(4, "little") + (2).to_bytes(2, "little") + (16).to_bytes(2, "little")
    chunks = b"fmt " + len(fmt).to_bytes(4, "little") + fmt + b"data" + len(data).to_bytes(4, "little") + bytes(data)
    if loop is not None:
        chunks += _smpl(rate, loop)
    return b"RIFF" + (4 + len(chunks)).to_bytes(4, "little") + b"WAVE" + chunks


def _smpl(rate, loop):
    """A smpl chunk with one loop, (start, end) in frames"""
    start, end = loop
    # manufacturer, product, sample period (ns), unity note, pitch fraction, SMPTE format and offset, loops, sampler
    # data; then the loop: its cue, forward, start, end, fraction, forever
    smpl = b"".join(v.to_bytes(4, "little") for v in (0, 0, 1000000000 // rate, 60, 0, 0, 0, 1, 0))
    smpl += b"".join(v.to_bytes(4, "little") for v in (0, 0, start, end, 0, 0))
    return b"smpl" + len(smpl).to_bytes(4, "little") + smpl


def wav_loop(data):
    """A WAV file's own loop, (start, end) in frames, as sampleconv reads it (its smpl chunk's first), or None"""
    pos = 12
    while pos + 8 <= len(data):
        kind, size = data[pos:pos + 4], int.from_bytes(data[pos + 4:pos + 8], "little")
        body = data[pos + 8:pos + 8 + size]
        if kind == b"smpl" and len(body) >= 36 + 24 and int.from_bytes(body[28:32], "little"):
            return (int.from_bytes(body[44:48], "little"), int.from_bytes(body[48:52], "little"))
        pos += 8 + size + (size & 1)
    return None


def wav_info(data):
    """(channels, bits, rate, frames) of a WAV file's bytes, or raises ValueError"""
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError("not a WAV file")
    pos, fmt, frames = 12, None, None
    while pos + 8 <= len(data):
        kind, size = data[pos:pos + 4], int.from_bytes(data[pos + 4:pos + 8], "little")
        body = data[pos + 8:pos + 8 + size]
        if kind == b"fmt ":
            fmt = (int.from_bytes(body[2:4], "little"), int.from_bytes(body[14:16], "little"),
                   int.from_bytes(body[4:8], "little"), int.from_bytes(body[0:2], "little"))
        elif kind == b"data":
            frames = size
        pos += 8 + size + (size & 1)
    if fmt is None or frames is None:
        raise ValueError("no fmt or data chunk")
    channels, bits, rate, kind = fmt
    if kind != 1:
        raise ValueError(f"not plain PCM (format {kind})")
    return channels, bits, rate, frames // max(1, channels * bits // 8)


def _shape(n, rate, attack, decay):
    """A volume over `n` frames: up in `attack` seconds, then falling by `decay` (e-folds a second; 0: held)"""
    a = max(1, int(attack * rate))
    return [(i / a if i < a else 1.0) * math.exp(-decay * max(0, i - a) / rate) for i in range(n)]


def tone(hz, seconds, rate, wave="sine", attack=0.01, decay=0.0, volume=0.8):
    """A plain tone: a sine, square, saw or triangle wave"""
    n = int(seconds * rate)
    out = []
    for i, amp in enumerate(_shape(n, rate, attack, decay)):
        ph = (i * hz / rate) % 1.0
        v = {"sine": math.sin(2 * math.pi * ph), "square": 1.0 if ph < 0.5 else -1.0, "saw": 2 * ph - 1,
             "triangle": 4 * abs(ph - 0.5) - 1}[wave]
        out.append(v * amp * volume)
    return out


def bell(hz, seconds, rate, volume=0.8):
    """A struck bell: a few out-of-tune partials, the high ones dying first"""
    n = int(seconds * rate)
    partials = ((1.0, 1.0, 3.0), (2.76, 0.5, 5.0), (5.4, 0.25, 8.0), (8.93, 0.12, 12.0))
    out = []
    for i in range(n):
        t = i / rate
        v = sum(level * math.exp(-fall * t) * math.sin(2 * math.pi * hz * ratio * t) for ratio, level, fall in partials)
        out.append(v * volume / 1.9 * min(1.0, i / (0.002 * rate)))
    return out


class _Random:
    """A small repeatable random source (the same samples every run, on every machine)"""

    def __init__(self, seed):
        self.state = seed & 0xFFFFFFFF

    def next(self):
        self.state = (self.state * 1664525 + 1013904223) & 0xFFFFFFFF
        return self.state / 0x80000000 - 1.0


def pluck(hz, seconds, rate, volume=0.8, seed=1):
    """A plucked string (Karplus-Strong: a burst of noise round a short delay line, softened each time)"""
    rnd = _Random(seed)
    period = max(2, int(round(rate / hz)))
    line = [rnd.next() for _ in range(period)]
    out = []
    for i in range(int(seconds * rate)):
        v = line[i % period]
        line[i % period] = 0.996 * 0.5 * (v + line[(i + 1) % period])
        out.append(v * volume)
    return out


def noise(seconds, rate, attack=0.005, decay=6.0, volume=0.6, seed=1, smooth=0.0):
    """A burst of noise (a hiss, a gust), `smooth` 0-1 taking the top off it"""
    rnd = _Random(seed)
    out, last = [], 0.0
    for amp in _shape(int(seconds * rate), rate, attack, decay):
        last = last * smooth + rnd.next() * (1 - smooth)
        out.append(last * amp * volume)
    return out
