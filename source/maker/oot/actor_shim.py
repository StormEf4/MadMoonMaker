"""
Ocarina of Time's creatures compiled for Majora's Mask (make_actors.py): the public decomp's headers of Ocarina's with
their structures laid out as Majora's Mask has them, and its constants with Majora's Mask's values, so that the
compiler the games were built with writes each creature's code as it is in the ROM but for its numbers.

Everything here is made in a work folder, from the two decomps, and thrown away: nothing of theirs is kept.
"""

import pathlib
import re
import shutil
import struct
import subprocess

import actor_names

# What gcc is told so that it lays structures out as the N64's compiler does (IDO's: a 64-bit number on 8 bytes)
GCC = ["gcc", "-m32", "-malign-double", "-nostdinc", "-fno-builtin", "-funsigned-char", "-std=gnu90", "-D_LANGUAGE_C",
       "-w", "-D_MIPS_ISA_MIPS2=2", "-D_MIPS_ISA=_MIPS_ISA_MIPS2", "-D_ABIO32=1", "-D_MIPS_SIM=_ABIO32",
       "-D_MIPS_SZINT=32", "-D_MIPS_SZLONG=32", "-D_MIPS_SZPTR=32"]
OOT_DEFINES = ["-DPLATFORM_N64=1", "-DPLATFORM_GC=0", "-DPLATFORM_IQUE=0", "-DOOT_VERSION=NTSC_1_0", "-DOOT_REVISION=0",
               "-DOOT_REGION=REGION_JP", "-DLIBULTRA_VERSION=LIBULTRA_VERSION_I", "-DLIBULTRA_PATCH=1",
               "-DDEBUG_FEATURES=0", "-DNDEBUG", "-DF3DEX_GBI_2"]
MM_DEFINES = ["-DMM_VERSION=N64_US", "-DN64_US=1", "-DNON_MATCHING", "-DF3DEX_GBI_2", "-DF3DEX_GBI_PL",
              "-DGBI_DOWHILE"]
OOT_NOT_HEADERS = {"ultra64.h", "stackcheck.h", "versions.h", "global.h", "elf_message.h", "n64dd.h", "line_numbers.h",
                   "attributes.h", "assert.h", "assembler_macros.h"}
MM_HEADERS = ["global.h", "sfx.h", "sequence.h", "z64shrink_window.h", "z64quake.h", "z64view.h",
              "z_en_item00.h"]
IDO_FLAGS = ["-G", "0", "-non_shared", "-fullwarn", "-verbose", "-Xcpluscomm"]
IDO_LAST = ["-Wab,-r4300_mul", "-woff", "516,609,649,838,712,807", "-mips2", "-O2", "-g3"]

# Majora's Mask's PlayState goes past 0x18000, where a `lui 1` and a load's half reach no further: what's there is
# compiled at FAR and on, and made its own place after (make_actors.py's near), known by compiling it FURTHER on too
FAR = 0x25000
FAR_FROM = 0x18000
FURTHER = 0x800

# What only a few functions read past there in a way that doesn't fit: copies the host keeps in the last bytes of
# PlayState's EnvironmentContext, which nothing of the game's uses (ovl_En_Maker_Ocarina's Update). A function is
# compiled with each of these until it fits (make_actors.py's fitted), bit n of `ways` the nth
MIRRORS = [(r"(play2?)->gameplayFrames", r"\1->ocarinaFrames"), (r"(play2?)->specialEffects", r"\1->ocarinaEffects"),
           (r"(play2?)->roomCtx\.curRoom\.num", r"\1->envCtx.ocarinaRoom")]
MIRROR_ROOM, MIRROR_EFFECTS, MIRROR_FRAMES = 0x170FB, 0x170FC, 0x17100

# What Ocarina's save has and Majora's Mask's hasn't (mod_maker_ocarina.h's ModMakerOcarinaSave), after its end
SAVED = [("s32 ocarinaLinkAge;", 4), ("u16 ocarinaEventChkInf[14];", 28), ("u16 ocarinaItemGetInf[4];", 8),
         ("u16 ocarinaInfTable[30];", 60), ("s32 ocarinaGsFlags[6];", 24), ("s16 ocarinaSubTimerState;", 2),
         ("s16 ocarinaSubTimerSeconds;", 2), ("Inventory ocarinaInventory;", 0x60), ("ItemEquips ocarinaEquips;", 0xA),
         ("u8 ocarinaPad[2];", 2)]

# The structures laid out: (Ocarina's name, its header, {its field: Majora's Mask's of another name, a number, or None:
# it hasn't got it, and code that asks for it doesn't compile}). A field of one name in both needs no line; one of
# neither (unk_...) is left out
LAYOUT = [
    ("Actor", "actor.h", {
        "sfx": "sfxId", "minVelocityY": "terminalVelocity", "yDistToPlayer": "playerHeightRel",
        "attentionPriority": "targetPriority", "naviEnemyId": "hintId", "dbgPad": None}),
    ("DynaPolyActor", "actor.h", {
        "unk_150": "pushForce", "unk_154": "unk14C", "unk_158": "yRotation", "unk_162": None}),
    ("ActorListEntry", "actor.h", {"head": "first"}),
    ("ActorContextSceneFlags", "actor.h", {}),
    ("ActorContext", "actor.h", {
        "unk_01": None, "unk_02": "unk2", "unk_04": None, "total": "totalLoadedActors", "flags": "sceneFlags",
        "unk_138": None}),
    ("View", "view.h", {"normal": "perspNorm", "unk_124": "unk164"}),
    ("Camera", "camera.h", {
        "playerPosRot": "focalActorPosRot", "playerToAtOffset": "focalActorAtOffset", "player": "focalActor"}),
    ("RoomContext", "room.h", {"drawParams": "unk7A"}),
    ("EnvironmentContext", "environment.h", {
        "adjAmbientColor": "adjLightSettings.ambientColor", "adjLight1Color": "adjLightSettings.light1Color",
        "adjFogColor": "adjLightSettings.fogColor", "adjFogNear": "adjLightSettings.fogNear",
        "adjZFar": "adjLightSettings.zFar", "sunMoonDisabled": "sunDisabled"}),
    ("MessageContext", "message.h", {
        "textId": "currentTextId", "textBoxProperties": None, "lastPlayedSong": "songPlayed",
        "unk_E3F2": "lastPlayedSong", "disableWarpSongs": None, "disableSunsSong": "blockSunsSong", "view": None,
        "font": None}),
    ("CutsceneContext", "cutscene.h", {"unk_12": None, "camAtReady": None}),
    ("ObjectContext", "object.h", {}),
    ("GraphicsContext", "gfx.h", {
        "schedMsgQueue": None, "viFeatures": None, "fbIdx": None, "callbackParam": None, "task": None}),
    ("CollisionContext", "bgcheck.h", {}),
    ("CollisionCheckContext", "collision_check.h", {}),
    ("SavePlayerData", "save.h", {"ocarinaGameRoundNum": "unk_1F", "childEquips": None, "adultEquips": None}),
    ("SaveInfo", "save.h", {
        "equips": None, "inventory": None, "sceneFlags": None, "horseData": None, "checksum": None}),
    ("Save", "save.h", {
        "linkAge": None, "info": "saveInfo", "entranceIndex": "entrance", "nightFlag": "isNight", "dayTime": "time",
        "totalDays": "day"}),
    ("SaveContext", "save.h", {"respawn": None, "timerX": None, "timerY": None, "eventInf": None}),
    ("Player", "player.h", {
        "unk_6A8": "ocarinaInteractionActor", "unk_844": "unk_ADC", "unk_845": "unk_ADD", "unk_A73": "unk_D57",
        "unk_860": "unk_B28", "mf_9E0": "leftHandMf", "unk_3C8": None, "unk_3C4": "rightHandActor", "jointTable": None,
        "morphTable": None, "blendTable": None, "meleeWeaponEffectIndex": None, "upperSkelAnime": "skelAnimeUpper",
        "unk_3BC": None, "naviActor": "tatlActor", "doorTimer": None, "getItemId": None, "cv": None,
        "stateFlags3": 0xA77}),
    ("PlayState", "play_state.h", {
        "sceneDrawConfig": "sceneConfig", "nextCamId": "nextCamera", "sfxSources": "soundSources",
        "func_11D54": "func_18780", "spawn": "curSpawn", "playerEntry": "linkActorEntry",
        "actorEntryList": "setupActorList", "spawnList": "setupEntranceList", "exitList": "setupExitList",
        "pathList": "setupPathList", "nextEntranceIndex": "nextEntrance", "unk_11E16": "worldCoverAlpha",
        "sramCtx": None, "skyboxCtx": None, "interfaceCtx": None, "pauseCtx": None, "gameOverCtx": None,
        "pauseBgPreRender": None, "transitionCtx": None, "unk_11DFC": None, "subCameras": None,
        "linkAgeOnLoad": "unk_18B49"}),
]

# Constants whose names both games have for different things: Ocarina's keep their own values (a creature that asks one is
# looked at by hand)
OWN = re.compile(r"DMG_|PLAYER_STATE|UPDBGCHECK|PLAYER_CSACTION|CAM_|GI_|ITEM_|EQUIP_VALUE|QUEST_")
HINT = "NAVI_ENEMY_"  # What Navi says of a creature: its number is told by its name (actor_names.HINTS)
MUST = ("NA_SE_", "ENTR_", "SCENE_")  # What Majora's Mask has no number for by the same name, a list of ours has
# What only the project knows, an actor's and an object's number, and a message's of the maker's words: numbers of our own
# in its code, each its name's (make_actors.py finds them again by them)
NAMED = {"ACTOR": 0x7A00, "OBJECT": 0x7B00, "OCARINA_TEXT": 0x7C00}
NAMED_SIZE = 0x100


class Fails(Exception):
    pass


def probe(args, headers, expressions):
    """{key: value} of those of {key: a C expression} that compile with these headers"""
    keys = list(expressions)
    text = "".join(f'#include "{h}"\n' for h in headers)
    first = text.count("\n") + 1
    while keys:
        body = "".join(f"int probe_{i} = (int)({expressions[k]});\n" for i, k in enumerate(keys))
        done = subprocess.run(GCC + args + ["-S", "-o", "-", "-x", "c", "-"], input=text + body, text=True,
                              capture_output=True)
        if done.returncode == 0:
            break
        wrong = {int(n) - first for n in re.findall(r"<stdin>:(\d+):\d+: (?:error|note: in expansion)", done.stderr)}
        wrong = {i for i in wrong if 0 <= i < len(keys)}
        if not wrong:
            raise Fails(done.stderr[:2000])
        keys = [k for i, k in enumerate(keys) if i not in wrong]
    else:
        return {}
    found = re.findall(r"^probe_(\d+):\s+\.(long|zero)\s+(-?\d+)", done.stdout, re.M)
    return {keys[int(i)]: int(v) if kind == "long" else 0 for i, kind, v in found}


def constants(args, headers, names):
    """{name: value} of those of `names` these headers have as numbers"""
    text = "".join(f'#include "{h}"\n' for h in headers)
    done = subprocess.run(GCC + args + ["-E", "-dD", "-x", "c", "-"], input=text, text=True, capture_output=True)
    if done.returncode:
        raise Fails(done.stderr[:2000])
    have = set(re.findall(r"\b[A-Z_]\w{2,}\b", done.stdout)) - set(re.findall(r"#define (\w+)\(", done.stdout))
    return probe(args, headers, {n: n for n in sorted(names) if n in have})


def _structure(text, name):
    found = re.search(r"typedef struct(?: \w+)? \{(?:(?!typedef struct).)*?\n\} " + name + r";[^\n]*", text, re.S)
    if not found:
        raise Fails(f"no structure {name}")
    return found


def _fields(source):
    """[(a field's name, its declaration)] of a structure's source (US 1.0's)"""
    source = re.sub(r"/\*.*?\*/", "", source, flags=re.S)
    source = re.sub(r"//[^\n]*", "", source)
    source = re.sub(r"#if[^\n]*DEBUG_FEATURES.*?#endif", "", source, flags=re.S)
    source = re.sub(r"#if OOT_VERSION >= PAL_1_0.*?#endif", "", source, flags=re.S)
    if "#if" in source:
        raise Fails(f"a structure with a choice in it: {source[:200]}")
    out, depth, one = [], 0, ""
    for c in source[source.index("{") + 1:source.rindex("}")]:
        one += c
        depth += (c == "{") - (c == "}")
        if c == ";" and depth == 0:
            name = re.search(r"\(\*\s*(\w+)\)\(", one) or re.search(r"(\w+)\s*(?:\[[^;]*\])*;$", one)
            if name and not (one.strip().startswith("union") and one.rstrip().endswith("};")):
                out.append((name[1], one.strip()))
            one = ""
    return out


def _saved(text):
    """What a source asks of Ocarina's save that Majora's Mask's hasn't, asked of our own (SAVED)"""
    text = re.sub(r"gSaveContext\.save\.linkAge", "gSaveContext.ocarinaLinkAge", text)
    text = re.sub(r"gSaveContext\.save\.info\.(eventChkInf|itemGetInf|infTable|gsFlags|inventory|equips)\b",
                  lambda m: "gSaveContext.ocarina" + m[1][0].upper() + m[1][1:], text)
    return re.sub(r"gSaveContext\.subTimer(\w+)", r"gSaveContext.ocarinaSubTimer\1", text)


class Elf:
    """A compiled object's sections, symbols and relocations"""

    def __init__(self, data):
        self.bytes = data
        at, = struct.unpack_from(">I", data, 32)
        count, names = struct.unpack_from(">HH", data, 48)
        self.sections = [list(struct.unpack_from(">10I", data, at + 40 * i)) for i in range(count)]
        base = self.sections[names][4]
        for s in self.sections:
            s.append(self._text(base + s[0]))
        self.symbols = []  # [(name, value, section (0: not its own), type)]
        for s in self.sections:
            if s[1] == 2:
                strings = self.sections[s[6]][4]
                for o in range(s[4], s[4] + s[5], 16):
                    name, value, _size, info, _other, section = struct.unpack_from(">IIIBBH", data, o)
                    self.symbols.append((self._text(strings + name), value, section, info & 15))

    def _text(self, at):
        return self.bytes[at:self.bytes.index(b"\0", at)].decode(errors="replace")

    def data(self, name):
        for s in self.sections:
            if s[10] == name:
                return bytes(s[5]) if s[1] == 8 else self.bytes[s[4]:s[4] + s[5]]
        return b""

    def relocations(self, name):
        """[(where in the section, its symbol's index, its kind)]"""
        for s in self.sections:
            if s[10] == ".rel" + name and s[1] == 9:
                return [(at, info >> 8, info & 0xFF) for at, info in struct.iter_unpack(">II", self.bytes[s[4]:s[4] + s[5]])]
        return []

    def addresses(self):
        return {name: value for name, value, _section, _kind in self.symbols if name}

    def functions(self):
        """{a function's name: (its start, its code)}, up to the next one"""
        starts = sorted({value: name for name, value, section, kind in self.symbols if kind == 2 and section}.items())
        code = self.data(".text")
        return {name: (at, code[at:(starts[i + 1][0] if i + 1 < len(starts) else len(code))])
                for i, (at, name) in enumerate(starts)}


class Shim:
    """The two decomps (`oot`: Ocarina's, built for US 1.0; `mm`: the runtime's own copy of Majora's Mask's, built), and
    the headers made of them in `work`"""

    def __init__(self, oot, mm, work, actors):
        self.oot, self.mm, self.work = (pathlib.Path(p).resolve() for p in (oot, mm, work))
        self.include = self.work / "include"
        self.oot_args = OOT_DEFINES + [f"-I{self.oot}/{p}" for p in ("include", "include/libc", "build/ntsc-1.0", ".",
                                                                     "extracted/ntsc-1.0")]
        self.mm_args = MM_DEFINES + [f"-I{self.mm}/{p}" for p in ("include", "include/libc", "src", "build/n64-us",
                                                                  "extracted/n64-us", ".", "assets")]
        # (the runtime's own sources, which the copy's headers name)
        self.mm_args.append(f"-I{self.mm.parent}/src")
        self.oot_headers = ["ultra64.h"] + sorted(
            p.name for p in (self.oot / "include").glob("*.h")
            if p.name not in OOT_NOT_HEADERS and "message_data" not in p.name)
        self.args = [a.replace(f"-I{self.oot}/include", f"-I{self.include}") for a in self.oot_args]
        self.probed = self.args + ["-DOCARINA_FURTHER=0"]
        self.named = {}  # {a number of our own in the code: (what it is, its name)}
        if self.include.exists():
            shutil.rmtree(self.include)
        shutil.copytree(self.oot / "include", self.include)
        self._lay_out()
        self._constants(actors)

    def source(self, actor):
        return next(p for p in (self.oot / f"src/overlays/actors/ovl_{actor}").glob("z_*.c") if ".inc." not in p.name)

    def _lay_out(self):
        parsed, wanted = {}, {}
        for name, header, renamed in LAYOUT:
            parsed[name] = _fields(_structure((self.include / header).read_text(), name)[0])
            for field, _ in parsed[name]:
                to = renamed.get(field, field)
                if isinstance(to, str) and (field in renamed or not field.startswith(("unk_", "pad"))):
                    wanted[(name, field)] = f"__builtin_offsetof({name},{to})"
            # (the maker's own field of the save is where ours begin, not a part of what's before them)
            wanted[(name, None)] = "__builtin_offsetof(SaveContext,ocarina)" if name == "SaveContext" else f"sizeof({name})"
        places = probe(self.mm_args, MM_HEADERS, wanted)
        for name, header, renamed in LAYOUT:
            self._lay_out_one(name, header, renamed, parsed[name], places)
        for path in self.include.rglob("*.h"):
            text = path.read_text()
            if _saved(text) != text:
                path.write_text(_saved(text))

    def _lay_out_one(self, name, header, renamed, fields, places):
        sizes = probe(self.probed, self.oot_headers, {f: f"sizeof((({name}*)0)->{f})" for f, _ in fields})
        size = places[(name, None)]
        placed = []
        for field, declared in fields:
            to = renamed.get(field, field)
            at = to if isinstance(to, int) else places.get((name, field))
            if at is not None:
                if name == "PlayState" and at >= FAR_FROM:
                    at += FAR - FAR_FROM
                placed.append((at, sizes[field], declared))
        if name == "PlayState":
            size += FAR - FAR_FROM
            placed += [(MIRROR_EFFECTS, 4, "void* ocarinaEffects;"), (MIRROR_FRAMES, 4, "u32 ocarinaFrames;")]
        if name == "EnvironmentContext":
            size = MIRROR_EFFECTS - places[("PlayState", "envCtx")]
            placed.append((size - 1, 1, "s8 ocarinaRoom;"))
        if name == "SaveContext":
            for declared, length in SAVED:
                placed.append((size, length, declared))
                size += length
        lines, at = [], 0
        for start, length, declared in sorted(placed):
            if start < at:
                raise Fails(f"{name}: {declared} at {start:#x} is on another field's place")
            if start > at:
                further = " + OCARINA_FURTHER" if name == "PlayState" and at < FAR <= start else ""
                lines.append(f"    u8 pad_{at:X}[{start - at:#x}{further}];")
            lines.append(f"    {declared}")
            at = start + length
        if size > at:
            lines.append(f"    u8 pad_{at:X}[{size - at:#x}];")
        path = self.include / header
        text = path.read_text()
        old = _structure(text, name)
        path.write_text(text[:old.start()] + old[0][:old[0].index("{") + 1] + "\n" + "\n".join(lines) + "\n} " + name + ";" +
                        text[old.end():])
        names = {re.search(r"(\w+)\)\(|(\w+)\s*(?:\[[^;]*\])*;$", d): (s, d) for s, _, d in placed}
        checks = {(m[1] or m[2]): s for m, (s, _d) in names.items()}
        got = probe(self.probed, self.oot_headers, {**{f: f"__builtin_offsetof({name},{f})" for f in checks},
                                                  None: f"sizeof({name})"})
        wrong = [f for f, s in checks.items() if got.get(f) != s] + ([name] if got.get(None) != size else [])
        if wrong:
            raise Fails(f"{name}: {', '.join(wrong)} came out elsewhere")

    def _constants(self, actors):
        """as_mm.h, included by each creature's source after its headers: what a name both games have is in Majora's
        Mask, what our lists say of the others, and a number of our own for each actor and object of Ocarina's"""
        used = set()
        for actor in actors:
            for path in (self.oot / f"src/overlays/actors/ovl_{actor}").glob("*.[ch]"):
                used |= set(re.findall(r"\b[A-Z_]\w{2,}\b", path.read_text()))
        theirs = constants(self.oot_args, self.oot_headers, used)
        by_hand = {**actor_names.NUMBERS, **{f"NA_SE_{k}": f"NA_SE_{v}" for k, v in actor_names.SOUNDS.items()}}
        by_hand.update((n, "TATL_HINT_ID_" + actor_names.HINTS.get(n[len(HINT):], n[len(HINT):]))
                       for n in theirs if n.startswith(HINT))
        ours = constants(self.mm_args, MM_HEADERS, set(theirs) | {n for n in by_hand.values() if isinstance(n, str)})
        # (three of its enemies' sounds have a number and nothing to play: the sound program runs off into the dark)
        unheard = {n for path in (self.mm / "include/tables/sfx").glob("*.h")
                   for n in re.findall(r"DEFINE_SFX\(__X, (\w+)", path.read_text())}
        values = {}
        self.missing = {}  # {a name: what it is in Ocarina} that Majora's Mask hasn't, and no list of ours has
        # (an actor's or an object's is told by its name to makerkit, which has its number: the maker's own one of
        # Ocarina's where our list has it, else Majora's Mask's. A number of our own is never one the code has for
        # something else too, which the compiler would keep in one register for both)
        for kind, first in NAMED.items():
            names = sorted(n for n in theirs if n.startswith(kind + "_") and not n.startswith("ACTOR_FLAG") and
                           n not in by_hand)
            if kind == "OCARINA_TEXT":
                names = sorted({f"{kind}_{n}" for a in actors for n in actor_names.TEXTS.get(a, {}).values()
                                if isinstance(n, str)})
            if len(names) > NAMED_SIZE:
                raise Fails(f"more than {NAMED_SIZE} {kind}_* names")
            values.update({n: first + i for i, n in enumerate(names)})
            self.named.update({first + i: (kind, n) for i, n in enumerate(names)})
        for name, value in theirs.items():
            if name in values:
                continue
            if by_hand.get(name, name) in unheard:
                self.missing[name] = value
            elif name in by_hand:
                said = by_hand[name]
                values[name] = said if isinstance(said, int) else actor_names.NO_HINT + theirs[name] if (
                    name.startswith(HINT) and said not in ours) else ours[said]
            elif name in ours:
                if ours[name] != value and not OWN.match(name):
                    values[name] = ours[name]
            else:
                self.missing[name] = value
        text = "".join(f"#undef {n}\n#define {n} ({v})\n" for n, v in sorted(values.items()))
        (self.include / "as_mm.h").write_text(text)

    def as_mm(self, actor):
        """as_mm.h for one creature: its own numbers that are compiled as Ocarina's (actor_names.KEPT) put back, and what
        it reads in a maker's room instead (INSTEAD)"""
        own = {n: theirs for n, (theirs, _where) in actor_names.KEPT.get(actor, {}).items()}
        own.update(actor_names.INSTEAD.get(actor, {}))
        return "".join(f"#undef {n}\n#define {n} {v}\n" for n, v in own.items() if n.isidentifier())

    def compiled(self, actor, ways=0, further=0):
        """An actor compiled as Majora's Mask would have it (Elf); `ways`: MIRRORS' bits; `further`: how far past FAR
        what's in PlayState past FAR_FROM is"""
        source = self.source(actor)
        text = source.read_text()
        lost = [n for n in self.missing if n.startswith(MUST) and re.search(rf"\b{n}\b", text)]
        if lost:
            raise Fails(f"{actor} asks for {', '.join(lost)}, which Majora's Mask hasn't (actor_names.py)")
        for line, instead in actor_names.INSTEAD.get(actor, {}).items():
            if not line.isidentifier():
                if text.count(line) != 1:
                    raise Fails(f"{actor}: {line} isn't once in its source (actor_names.py's INSTEAD)")
                text = text.replace(line, instead)
        for number, said in actor_names.TEXTS.get(actor, {}).items():
            text = re.sub(rf"\b0x{number:04X}\b", f"OCARINA_TEXT_{said}" if isinstance(said, str) else f"{said:#x}", text)
        after = max(m.end() for m in re.finditer(r'^#include[^\n]*\.h"\n', text, re.M))
        text = _saved(text[:after] + '#include "as_mm.h"\n' + self.as_mm(actor) + text[after:])
        for i, (theirs, mirror) in enumerate(MIRRORS):
            if ways >> i & 1:
                text = re.sub(theirs, mirror, text)
        place = self.work / f"{actor}_{ways}_{further}"
        place.mkdir(parents=True, exist_ok=True)
        (place / source.name).write_text(text)
        out = place / "actor.o"
        out.unlink(missing_ok=True)
        command = ["./tools/preprocess.sh", "-v", "ntsc-1.0", "-i", "iconv", "--", "tools/ido_recomp/linux/7.1/cc", "-c",
                   *[a for a in self.args if a.startswith("-D")], f"-DOCARINA_FURTHER={further}", *IDO_FLAGS,
                   *[a for a in self.args if a.startswith("-I")], f"-I{source.parent}", *IDO_LAST, "-o", str(out),
                   str(place / source.name)]
        done = subprocess.run(command, cwd=self.oot, capture_output=True, text=True)
        if done.returncode or not out.exists():
            wrong = [line for line in (done.stdout + done.stderr).splitlines() if "rror" in line]
            raise Fails(f"{actor}: {wrong[:4]}")
        return Elf(out.read_bytes())

    def original(self, actor):
        """The actor as the decomp's own build of the ROM has it (Elf)"""
        built = self.oot / f"build/ntsc-1.0/src/overlays/actors/ovl_{actor}"
        return Elf(next(built.glob("z_*.o")).read_bytes())
