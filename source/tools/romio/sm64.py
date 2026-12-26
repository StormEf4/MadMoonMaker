"""
Super Mario 64 (US), read: its level scripts (the segments they load and the models they name), geo layouts (Mario's
20 animated parts, each one's parent, joint and lists), its Fast3D display lists (gbi.Fast3D, run in the order the game
draws them with one RSP state), Mario's animation table, and the sound banks' index (each sample's frames, book and
loop, and where each is in the ROM).

Numbers only: an Sm64 reads the user's own ROM in memory; what leaves it is counts, offsets, names, sha1s. Mario 64 has
no file table: its pieces are ranges of the ROM, located by the level scripts that load them (LOAD_MIO0, LOAD_RAW), and
the places this reader starts from (US) are derived numbers, checked by their structure (the entry script's commands,
the animation table's and the sound files' headers) before anything is read from them, so another version is refused
by name rather than misread.
"""

import re
import struct
from collections import Counter, namedtuple
from pathlib import Path

from . import gbi, pack
from .rom import Rom, RomError, fillkit, rom_path, s16, sha1, u16, u32  # fillkit: the mod's one MIO0 decoder
from .sm64_names import ANIM_NAMES, VOICE_BANKS

# Super Mario 64 US's places: the level script the boot loads into segment 0x10 and runs; MODEL_MARIO and what the
# level scripts load for him (group0: segment 4, MIO0, his lists, vertices, lights and textures; segment 0x17, raw, his
# geo layout), the animation table (a count, then (offset, size) rows from the table's start), and the sound files
# (sound_data.ctl's banks and sound_data.tbl's sample files: a revision and a count, then (offset, size) rows)
US = dict(entry=(0x108A10, 0x108A40), mario_model=1, mario_geo=0x17002DD4,
          mario_segments={4: ("mio0", 0x114750, 0x1279B0), 0x17: ("raw", 0x1279B0, 0x12A7E0)},
          anim_table=0x4EC000, anims=209, ctl=0x57B720, tbl=0x593560, banks=38)
ENTRY_SEGMENT = 0x10
# The RSP state the game sets at each frame's start (its init_rsp: shade, smooth shading, back faces culled, lighting,
# one light), which Mario's lists assume
F3D_SHADE, F3D_SHADING_SMOOTH, F3D_CULL_BACK = 0x4, 0x200, 0x2000
INIT_GEOMETRY, INIT_LIGHTS = F3D_SHADE | F3D_SHADING_SMOOTH | F3D_CULL_BACK | gbi.G_LIGHTING, 1

# --- level scripts (sm64's level_commands.h): each command a type and its length, then its fields
LEVEL = {
    0x00: "EXECUTE", 0x01: "EXIT_AND_EXECUTE", 0x02: "EXIT", 0x03: "SLEEP", 0x04: "SLEEP_BEFORE_EXIT", 0x05: "JUMP",
    0x06: "JUMP_LINK", 0x07: "RETURN", 0x08: "JUMP_LINK_PUSH_ARG", 0x09: "JUMP_N_TIMES", 0x0A: "LOOP_BEGIN",
    0x0B: "LOOP_UNTIL", 0x0C: "JUMP_IF", 0x0D: "JUMP_LINK_IF", 0x0E: "SKIP_IF", 0x0F: "SKIP", 0x10: "SKIP_NOP",
    0x11: "CALL", 0x12: "CALL_LOOP", 0x13: "SET_REG", 0x14: "PUSH_POOL", 0x15: "POP_POOL", 0x16: "FIXED_LOAD",
    0x17: "LOAD_RAW", 0x18: "LOAD_MIO0", 0x19: "LOAD_MARIO_HEAD", 0x1A: "LOAD_MIO0_TEXTURE", 0x1B: "INIT_LEVEL",
    0x1C: "CLEAR_LEVEL", 0x1D: "ALLOC_LEVEL_POOL", 0x1E: "FREE_LEVEL_POOL", 0x1F: "AREA", 0x20: "END_AREA",
    0x21: "LOAD_MODEL_FROM_DL", 0x22: "LOAD_MODEL_FROM_GEO", 0x23: "CMD23", 0x24: "OBJECT", 0x25: "MARIO",
    0x26: "WARP_NODE", 0x27: "PAINTING_WARP_NODE", 0x28: "INSTANT_WARP", 0x29: "LOAD_AREA", 0x2A: "UNLOAD_AREA",
    0x2B: "MARIO_POS", 0x2C: "UNLOAD_MARIO_AREA", 0x2D: "UPDATE_OBJECTS", 0x2E: "TERRAIN", 0x2F: "ROOMS",
    0x30: "SHOW_DIALOG", 0x31: "TERRAIN_TYPE", 0x32: "NOP", 0x33: "TRANSITION", 0x34: "BLACKOUT", 0x35: "GAMMA",
    0x36: "SET_BACKGROUND_MUSIC", 0x37: "SET_MENU_MUSIC", 0x38: "STOP_MUSIC", 0x39: "MACRO_OBJECTS",
    0x3A: "CMD3A", 0x3B: "WHIRLPOOL", 0x3C: "GET_OR_SET",
}
# The lengths of the commands the walk reads fields of (a command of another length is refused)
LEVEL_LENGTH = {0x00: 0x10, 0x01: 0x10, 0x05: 8, 0x06: 8, 0x0C: 0x0C, 0x0D: 0x0C, 0x16: 0x10, 0x17: 0x0C,
                0x18: 0x0C, 0x1A: 0x0C, 0x21: 8, 0x22: 8}
LOAD_KIND = {0x17: "raw", 0x18: "mio0", 0x1A: "mio0"}   # LOAD_MIO0_TEXTURE is MIO0 too
MAX_SCRIPT_STEPS = 1 << 20

# --- geo layouts (sm64's geo_commands.h): every command's size; those marked None have a size their fields give
GEO = {
    0x00: ("BRANCH_AND_LINK", 8), 0x01: ("END", 4), 0x02: ("BRANCH", 8), 0x03: ("RETURN", 4), 0x04: ("OPEN_NODE", 4),
    0x05: ("CLOSE_NODE", 4), 0x06: ("ASSIGN_AS_VIEW", 4), 0x07: ("UPDATE_NODE_FLAGS", 4), 0x08: ("SCREEN_AREA", 12),
    0x09: ("ORTHO", 4), 0x0A: ("CAMERA_FRUSTUM", None), 0x0B: ("NODE_START", 4), 0x0C: ("ZBUFFER", 4),
    0x0D: ("RENDER_RANGE", 8), 0x0E: ("SWITCH_CASE", 8), 0x0F: ("CAMERA", 0x14), 0x10: ("TRANSLATE_ROTATE", None),
    0x11: ("TRANSLATE", None), 0x12: ("ROTATE", None), 0x13: ("ANIMATED_PART", 12), 0x14: ("BILLBOARD", None),
    0x15: ("DISPLAY_LIST", 8), 0x16: ("SHADOW", 8), 0x17: ("RENDER_OBJ", 4), 0x18: ("ASM", 8),
    0x19: ("BACKGROUND", 8), 0x1A: ("NOP_1A", 8), 0x1B: ("COPY_VIEW", 4), 0x1C: ("HELD_OBJECT", 12),
    0x1D: ("SCALE", None), 0x1E: ("NOP_1E", 8), 0x1F: ("NOP_1F", 16), 0x20: ("CULLING_RADIUS", 4),
}
# The commands that aren't nodes of the tree (flow, nesting, and those that change the node before them)
GEO_FLOW = {0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x1A, 0x1E, 0x1F}
GEO_STACK = 16          # gGeoLayoutStack's words (a call takes two, a branch one)
GEO_DEPTH = 32          # gCurGraphNodeList's levels
GEO_MAX_COMMANDS = 1 << 16
LAYERS = 8              # the master list's layers, drawn in order (opaque 1, alpha 4, transparent 5...)

# Mario's geo functions (US addresses, the public decomp's names) and what each does to the drawing: an "asm" moves or
# scales a node the game owns (drawn as at rest here), a "switch" picks one of its children (its cases, named), a
# "held" draws what he holds (nothing here). The cap switch also hides its TRANSLATE_ROTATE siblings (the wing cap's
# wings) unless the cap has wings. A function not here is refused: the reader can't tell what it draws.
GEO_FUNCTIONS = {
    0x80277D6C: ("geo_mirror_mario_backface_culling", "asm", (), None),
    0x802770A4: ("geo_mirror_mario_set_alpha", "asm", (), None),
    0x80277150: ("geo_switch_mario_stand_run", "switch", ("standing", "moving"), None),
    0x802776D8: ("geo_switch_mario_cap_effect", "switch", ("normal", "vanish", "metal", "metal and vanish"), None),
    0x802B1BB0: ("geo_move_mario_part_from_parent", "asm", (), None),
    0x80277294: ("geo_mario_tilt_torso", "asm", (), None),
    0x802773A4: ("geo_mario_head_rotation", "asm", (), None),
    0x80277740: ("geo_switch_mario_cap_on_off", "switch", ("cap on", "cap off"), "TRANSLATE_ROTATE"),
    0x802771BC: ("geo_switch_mario_eyes", "switch", ("open", "half closed", "closed", "look left", "look right",
                                                     "look up", "look down", "dead"), None),
    0x80277824: ("geo_mario_rotate_wing_cap_wings", "asm", (), None),
    0x802774F4: ("geo_switch_mario_hand", "switch", ("fist", "open", "peace sign", "cap in hand", "wing cap"), None),
    0x802775CC: ("geo_mario_hand_foot_scaler", "asm", (), None),
    0x8027795C: ("geo_switch_mario_hand_grab_pos", "held", (), None),
}
FUNCTION_NAMES = {v[0]: v for v in GEO_FUNCTIONS.values()}
# Mario's levels of detail: the stand/run switch's case and a distance inside one of the moving case's render ranges
# (-2048..600 high, 600..1600 medium, 1600..32767 low: his geo's)
LODS = {"high": ({"geo_switch_mario_stand_run": 0}, 0), "medium": ({"geo_switch_mario_stand_run": 1}, 1000),
        "low": ({"geo_switch_mario_stand_run": 1}, 2000)}

# --- animations (sm64's struct Animation): the header's flags, and the channels (root translation x, y, z, then each
# part's rotation x, y, z) as (count, start) pairs into the values
ANIM_HEADER = struct.Struct(">hhhhhhIII")
ANIM_FLAGS = {0x01: "once", 0x02: "forward", 0x04: "flag 0x04", 0x08: "no horizontal translation",
              0x10: "no vertical translation", 0x20: "flag 0x20", 0x40: "no translation", 0x80: "flag 0x80"}

# --- sound (sm64's .ctl and .tbl): a bank's header, its instruments and drums, a sample, a book, a loop
BANK_HEADER = 16
INSTRUMENT_SIZE, SOUNDS = 0x20, ("low", "normal", "high")
SAMPLE_SIZE, LOOP_SIZE, LOOP_STATE = 0x14, 16, 32
OUTPUT_RATE = 32000     # the audio's output rate: a tuning of 0.5 is a 16 kHz sample
FRAME_BYTES, FRAME_SAMPLES = 9, 16

Load = namedtuple("Load", "kind seg start end")                 # a segment loaded: raw | mio0 (and EXECUTE's raw)
ModelLoad = namedtuple("ModelLoad", "model kind address layer segments")  # segments: ((seg, kind, start, end), ...)
# an ANIMATED_PART: joint = (x, y, z) from its parent; at, its command's address
Part = namedtuple("Part", "index parent joint layer dl at", defaults=(None,))
# a list drawn on a part, through `via` nodes (their names; `nodes`, the nodes themselves)
ListUse = namedtuple("ListUse", "part layer address via nodes", defaults=((),))
Choice = namedtuple("Choice", "function param case cases part")    # a switch's case taken
Sample = namedtuple("Sample", "bank number at frames_at size book_at book_size order predictors loop_at loop_size "
                              "loop_start loop_end loop_count state_at")
Sound = namedtuple("Sound", "kind slot which sample tuning")       # an instrument's or drum's sound: tuning's f32 bits


class Sm64Error(ValueError):
    pass


def f32(bits):
    return struct.unpack(">f", struct.pack(">I", bits))[0]


def rate(tuning_bits):
    """A sound's sample rate in Hz, from its tuning (the f32's bits)"""
    return int(round(f32(tuning_bits) * OUTPUT_RATE))


def flag_names(flags, names=ANIM_FLAGS):
    return [n for bit, n in sorted(names.items()) if flags & bit]


# --- level scripts

class Segments:
    """Segments read lazily from a ROM: {seg: (kind, start, end)} -> bytes (MIO0 decoded once and kept)"""

    def __init__(self, rom_data, cache=None):
        self.rom = rom_data
        self.cache = {} if cache is None else cache

    def data(self, kind, start, end):
        key = (kind, start, end)
        if key not in self.cache:
            if not 0 <= start < end <= len(self.rom):
                raise Sm64Error("a %s segment at ROM 0x%X-0x%X outside the ROM" % (kind, start, end))
            raw = self.rom[start:end]
            if kind == "mio0":
                try:
                    raw = fillkit.mio0(raw)
                except fillkit.FillError as e:
                    raise Sm64Error("the MIO0 segment at ROM 0x%X: %s" % (start, e)) from None
            self.cache[key] = raw
        return self.cache[key]


class Scripts:
    """The level scripts walked from the entry, every path (both sides of a JUMP_IF, every EXECUTE and JUMP_LINK),
    with the segments each path has loaded: `loads` (every distinct segment load), `models` ({model: [ModelLoad]}),
    `fixed` (FIXED_LOAD's ROM ranges), `commands` (by name) and `unreadable` (paths into a segment none of their loads
    set, counted: a path the game takes only with a segment loaded elsewhere)"""

    def __init__(self, rom_data, entry, cache=None, max_steps=MAX_SCRIPT_STEPS):
        self.segs = Segments(rom_data, cache)
        self.loads, self.fixed = set(), set()
        self.models = {}
        self.commands = Counter()
        self.unreadable = 0
        self.steps = 0
        start = ((ENTRY_SEGMENT, "raw", entry[0], entry[1]),)
        work, seen = [(ENTRY_SEGMENT << 24, start)], set()
        while work:
            addr, state = work.pop()
            self._path(addr, state, work, seen, max_steps)

    def _path(self, addr, state, work, seen, max_steps):
        table = {s: (k, a, b) for s, k, a, b in state}
        while True:
            if (addr, state) in seen:
                return
            seen.add((addr, state))
            self.steps += 1
            if self.steps > max_steps:
                raise Sm64Error("the level scripts run past %d commands" % max_steps)
            seg, off = addr >> 24, addr & 0xFFFFFF
            if seg not in table:
                self.unreadable += 1
                return
            data = self.segs.data(*table[seg])
            if off + 2 > len(data):
                raise Sm64Error("a level script at 0x%08X runs off its segment" % addr)
            cmd, length = data[off], data[off + 1]
            if cmd not in LEVEL:
                raise Sm64Error("a level-script command the reader doesn't know, 0x%02X, at 0x%08X" % (cmd, addr))
            if length < 4 or length % 4 or off + length > len(data):
                raise Sm64Error("a %s of length %d at 0x%08X" % (LEVEL[cmd], length, addr))
            if cmd in LEVEL_LENGTH and length != LEVEL_LENGTH[cmd]:
                raise Sm64Error("a %s of length %d at 0x%08X, not %d" % (LEVEL[cmd], length, addr, LEVEL_LENGTH[cmd]))
            self.commands[LEVEL[cmd]] += 1
            nxt = addr + length
            if cmd in (0x00, 0x01):       # EXECUTE (a call), EXIT_AND_EXECUTE: a raw segment of scripts, its entry
                s, a, b, entry = u16(data, off + 2), u32(data, off + 4), u32(data, off + 8), u32(data, off + 12)
                self.loads.add(Load("raw", s, a, b))
                work.append((entry, self._set(state, s, "raw", a, b)))
                if cmd == 0x01:
                    return
            elif cmd in (0x02, 0x07):     # EXIT, RETURN
                return
            elif cmd == 0x05:             # JUMP
                addr = u32(data, off + 4)
                continue
            elif cmd == 0x06:             # JUMP_LINK: the callee, then on
                work.append((u32(data, off + 4), state))
            elif cmd in (0x0C, 0x0D):     # JUMP_IF, JUMP_LINK_IF: both ways
                work.append((u32(data, off + 8), state))
            elif cmd in LOAD_KIND:
                s, a, b = u16(data, off + 2), u32(data, off + 4), u32(data, off + 8)
                self.loads.add(Load(LOAD_KIND[cmd], s, a, b))
                state = self._set(state, s, LOAD_KIND[cmd], a, b)
                table = {s_: (k, a_, b_) for s_, k, a_, b_ in state}
            elif cmd == 0x16:             # FIXED_LOAD: a ROM range to a fixed place in RAM
                self.fixed.add((u32(data, off + 8), u32(data, off + 12)))
            elif cmd in (0x21, 0x22):     # LOAD_MODEL_FROM_DL (a layer in its top nibble), LOAD_MODEL_FROM_GEO
                v, target = u16(data, off + 2), u32(data, off + 4)
                model, layer = (v & 0xFFF, v >> 12) if cmd == 0x21 else (v, None)
                load = ModelLoad(model, "dl" if cmd == 0x21 else "geo", target, layer, state)
                got = self.models.setdefault(model, [])
                if load not in got:
                    got.append(load)
            addr = nxt

    @staticmethod
    def _set(state, seg, kind, start, end):
        return tuple(sorted([e for e in state if e[0] != seg] + [(seg, kind, start, end)]))


# --- geo layouts

class GeoNode:
    """A node of a geo layout's tree: its command, place, the fields it has (layer, translation, rotation, dl, func,
    param, and `extra` for the rest: a render range's distances, a scale's 16.16 word, a shadow's...), its children"""

    __slots__ = ("cmd", "name", "at", "layer", "translation", "rotation", "dl", "func", "param", "extra", "children")

    def __init__(self, cmd, at):
        self.cmd, self.name, self.at = cmd, GEO[cmd][0], at
        self.layer = self.translation = self.rotation = self.func = self.param = None
        self.dl = 0
        self.extra = {}
        self.children = []

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()


class Geo:
    """A geo layout parsed as the game's geo_layout.c runs it (its call and branch stack, the node levels OPEN and
    CLOSE move through): `roots` (the nodes at the top level), `counts` (commands by name), `sites` (every pointer word:
    (address of the word, what it points to: 'dl' or 'geo', the address)), `functions` (each function's uses)"""

    def __init__(self, segments, addr, max_commands=GEO_MAX_COMMANDS):
        self.segments = segments
        self.addr = addr
        self.roots, self.counts, self.sites, self.functions = [], Counter(), [], Counter()
        self._parse(addr, max_commands)

    def _bytes(self, addr, n):
        seg, off = addr >> 24, addr & 0xFFFFFF
        if seg not in self.segments:
            raise Sm64Error("a geo layout at 0x%08X, in segment 0x%X, which isn't given" % (addr, seg))
        data = self.segments[seg]
        if off + n > len(data):
            raise Sm64Error("a geo command at 0x%08X runs off its segment" % addr)
        return data, off

    def _parse(self, addr, max_commands):
        stack = []                       # ("call", return, level) | ("branch", return)
        level, current = 0, [None] * (GEO_DEPTH + 1)
        steps = 0
        while True:
            steps += 1
            if steps > max_commands:
                raise Sm64Error("the geo layout at 0x%08X runs past %d commands" % (self.addr, max_commands))
            data, off = self._bytes(addr, 4)
            cmd, p = data[off], data[off + 1]
            if cmd not in GEO:
                raise Sm64Error("a geo command the reader doesn't know, 0x%02X, at 0x%08X" % (cmd, addr))
            size = self._size(cmd, p)
            data, off = self._bytes(addr, size)
            self.counts[GEO[cmd][0]] += 1
            if cmd == 0x00:              # BRANCH_AND_LINK: a call, END comes back
                if 2 * len(stack) + 2 > GEO_STACK:
                    raise Sm64Error("geo calls nested past the layout stack at 0x%08X" % addr)
                stack.append(("call", addr + 8, level))
                addr = self._target(data, off + 4, addr + 4)
                continue
            if cmd == 0x01:              # END: back from the last call (the branches since are dropped), or done
                while stack and stack[-1][0] != "call":
                    stack.pop()
                if not stack:
                    if level:
                        raise Sm64Error("the geo layout ends %d levels deep" % level)
                    return
                _, addr, level = stack.pop()
                continue
            if cmd == 0x02:              # BRANCH: a jump, or (1) a jump RETURN comes back from
                if p == 1:
                    if 2 * len(stack) + 1 > GEO_STACK:
                        raise Sm64Error("geo branches nested past the layout stack at 0x%08X" % addr)
                    stack.append(("branch", addr + 8))
                addr = self._target(data, off + 4, addr + 4)
                continue
            if cmd == 0x03:              # RETURN
                if not stack or stack[-1][0] != "branch":
                    raise Sm64Error("a geo RETURN at 0x%08X with no branch to return to" % addr)
                addr = stack.pop()[1]
                continue
            if cmd == 0x04:
                if level >= GEO_DEPTH - 1:
                    raise Sm64Error("geo nodes nested past %d levels at 0x%08X" % (GEO_DEPTH, addr))
                current[level + 1] = current[level]
                level += 1
            elif cmd == 0x05:
                if level == 0:
                    raise Sm64Error("a geo CLOSE_NODE at 0x%08X with no node open" % addr)
                level -= 1
            elif cmd not in GEO_FLOW:
                node = self._node(cmd, p, data, off, addr)
                current[level] = node
                if level == 0:
                    self.roots.append(node)
                else:
                    current[level - 1].children.append(node)
            addr += size

    @staticmethod
    def _size(cmd, p):
        size = GEO[cmd][1]
        if size is not None:
            return size
        if cmd == 0x0A:
            return 12 if p else 8
        if cmd == 0x10:
            size = (16, 8, 8, 4)[(p & 0x70) >> 4]
        elif cmd == 0x1D:
            size = 8
        else:
            size = 8
        return size + (4 if p & 0x80 else 0)

    def _target(self, data, off, at):
        target = u32(data, off)
        self.sites.append((at, "geo", target))
        return target

    def _dl(self, node, data, off, at):
        node.dl = u32(data, off)
        if node.dl:
            self.sites.append((at, "dl", node.dl))

    def _func(self, node, data, off):
        node.func = u32(data, off)
        if node.func:
            self.functions[node.func] += 1

    def _node(self, cmd, p, data, off, addr):
        n = GeoNode(cmd, addr)
        v = lambda i: s16(data, off + i)  # noqa: E731
        if cmd == 0x10:
            kind = (p & 0x70) >> 4
            at = off + (4, 2, 2, 4)[kind]
            if kind == 0:
                n.translation, n.rotation = (v(4), v(6), v(8)), (v(10), v(12), v(14))
            elif kind == 1:
                n.translation, n.rotation = (v(2), v(4), v(6)), (0, 0, 0)
            elif kind == 2:
                n.translation, n.rotation = (0, 0, 0), (v(2), v(4), v(6))
            else:
                n.translation, n.rotation, at = (0, 0, 0), (0, v(2), 0), off + 4
            end = at + (12 if kind == 0 else 6 if kind in (1, 2) else 0)
            n.layer = p & 0xF
            if p & 0x80:
                self._dl(n, data, end, addr + (end - off))
        elif cmd in (0x11, 0x12, 0x14):
            vals = (v(2), v(4), v(6))
            if cmd == 0x12:
                n.rotation = vals
            else:
                n.translation = vals
            n.layer = p & 0xF
            if p & 0x80:
                self._dl(n, data, off + 8, addr + 8)
        elif cmd == 0x13:
            n.layer, n.translation = p, (v(2), v(4), v(6))
            self._dl(n, data, off + 8, addr + 8)
        elif cmd == 0x15:
            n.layer = p
            self._dl(n, data, off + 4, addr + 4)
        elif cmd == 0x1D:
            n.layer = p & 0xF
            n.extra["scale"] = u32(data, off + 4)  # 16.16: 0x10000 is 1
            if p & 0x80:
                self._dl(n, data, off + 8, addr + 8)
        elif cmd == 0x0D:
            n.extra.update(min=v(4), max=v(6))
        elif cmd == 0x0E:
            n.param = v(2)
            self._func(n, data, off + 4)
        elif cmd == 0x16:
            n.extra.update(type=v(2), solidity=v(4), scale=v(6))
        elif cmd in (0x18, 0x19):
            n.param = v(2)
            self._func(n, data, off + 4)
        elif cmd == 0x1C:
            n.param, n.translation = p, (v(2), v(4), v(6))
            self._func(n, data, off + 8)
        elif cmd == 0x0A:
            n.extra.update(fov=v(2), near=v(4), far=v(6))
            if p:
                self._func(n, data, off + 8)
        elif cmd == 0x0F:
            n.param = v(2)
            self._func(n, data, off + 16)
        elif cmd == 0x08:
            n.extra.update(entries=v(2))
        elif cmd in (0x09, 0x0C, 0x1B, 0x20):
            n.param = v(2) if cmd != 0x0C else p
        return n

    def nodes(self):
        for r in self.roots:
            yield from r.walk()


class Body:
    """A model's body as the geo draws it, one case taken at each switch and one level of detail: its `parts` (the
    ANIMATED_PARTs in the order the geo draws them, each with its parent and joint), its `lists` (each list drawn, on
    which part, in which layer, through which nodes) in traversal order, the switches' `choices`, the `asms` and the
    `held` functions on each part. `draw_order()` is the order the game draws the lists: by layer, then traversal."""

    def __init__(self, geo, cases=None, distance=0, wings=False, functions=GEO_FUNCTIONS, strict=True):
        self.geo, self.cases, self.distance, self.wings = geo, dict(cases or {}), distance, wings
        self.functions, self.strict = functions, strict
        self.parts, self.lists, self.choices, self.asms, self.held = [], [], [], [], []
        self.unknown = Counter()
        for r in geo.roots:
            self._visit(r, None, ())

    def _function(self, node, part):
        f = self.functions.get(node.func)
        if f is None:
            if self.strict:
                raise Sm64Error("a geo %s at 0x%08X calls 0x%08X, a function the reader doesn't know" %
                                (node.name, node.at, node.func))
            self.unknown[node.func] += 1
        return f

    def _visit(self, node, part, via, hidden=False, nodes=()):
        name = node.name
        if name == "RENDER_RANGE" and not node.extra["min"] <= self.distance < node.extra["max"]:
            return
        if name == "SWITCH_CASE":
            f = self._function(node, part)
            fname = f[0] if f else "0x%08X" % node.func
            case = self.cases.get((fname, node.param), self.cases.get(fname, 0))
            if not 0 <= case < len(node.children):
                raise Sm64Error("%s at 0x%08X has %d cases, not case %d" % (fname, node.at, len(node.children), case))
            self.choices.append(Choice(fname, node.param, case, len(node.children), part))
            self._visit(node.children[case], part, via, nodes=nodes)
            return
        if name in ("ASM", "HELD_OBJECT"):
            f = self._function(node, part)
            (self.held if name == "HELD_OBJECT" else self.asms).append((part, f[0] if f else node.func, node.param))
        if name == "ANIMATED_PART":
            part_index = len(self.parts)
            self.parts.append(Part(part_index, part, node.translation, node.layer, node.dl, node.at))
            part, via, nodes = part_index, (), ()
            if node.dl:
                self._use(part, node.layer, node.dl, via, nodes)
        elif name in ("TRANSLATE_ROTATE", "TRANSLATE", "ROTATE", "BILLBOARD", "SCALE"):
            via, nodes = via + (name,), nodes + (node,)
            if node.dl:
                self._use(part, node.layer, node.dl, via, nodes)
        elif name == "DISPLAY_LIST" and node.dl:
            self._use(part, node.layer, node.dl, via, nodes)
        # A switch whose function hides some of its siblings (the cap's wings): hidden unless asked for
        hides = set()
        for c in node.children:
            f = self.functions.get(c.func) if c.name == "SWITCH_CASE" else None
            if f and f[3] and not self.wings:
                hides.add(f[3])
        for c in node.children:
            if c.name in hides:
                continue
            self._visit(c, part, via, nodes=nodes)

    def _use(self, part, layer, address, via, nodes=()):
        if part is None:
            raise Sm64Error("a list at 0x%08X drawn before any animated part" % address)
        if not 0 <= layer < LAYERS:
            raise Sm64Error("a list at 0x%08X in layer %d" % (address, layer))
        self.lists.append(ListUse(part, layer, address, via, nodes))

    def draw_order(self):
        return sorted(self.lists, key=lambda u: u.layer)

    def segments(self):
        """The segments the body's lists are in"""
        return sorted({u.address >> 24 for u in self.lists})


def draw_body(body, segments, strict=True):
    """The body's lists run in the order the game draws them, with one Fast3D state over them all: (the walk, each
    part's triangles, each list's (start, end) in walk.tris)"""
    w = gbi.Fast3D(segments, strict=strict, geometry=INIT_GEOMETRY, numlights=INIT_LIGHTS)
    per_part = [0] * len(body.parts)
    spans = []
    for use in body.draw_order():
        start = len(w.tris)
        w.run(use.address)
        per_part[use.part] += len(w.tris) - start
        spans.append((use, start, len(w.tris)))
    return w, per_part, spans


# --- a body as a piece of the fill (tools/fills/<name>.py's description)

def check_at_rest(body, what):
    """Every ROTATE on the way to a list is at rest (0, 0, 0) and every SCALE 1.0: the game's geo functions move them
    at run time, the draw in the mod does it its own way, so the piece needs no other geo number"""
    for use in body.lists:
        for n in use.nodes:
            if n.name == "ROTATE" and tuple(n.rotation) != (0, 0, 0):
                raise Sm64Error("%s: the ROTATE at 0x%08X on the way to the list 0x%08X isn't at rest" % (
                    what, n.at, use.address))
            if n.name == "SCALE" and n.extra.get("scale") != 0x10000:
                raise Sm64Error("%s: the SCALE at 0x%08X on the way to the list 0x%08X isn't 1.0" % (
                    what, n.at, use.address))
            if n.name not in ("ROTATE", "SCALE"):
                raise Sm64Error("%s: a %s at 0x%08X on the way to the list 0x%08X" % (what, n.name, n.at, use.address))


class LitWalk(gbi.Walk):
    """F3DEX2's walk, also keeping the lights loaded (G_MOVEMEM G_MV_LIGHT, by slot: offset 48 + 24k is slot k) and
    the combiner in force at each triangle (`materials`: (lights, combiner)): the audit of a body converted from
    Fast3D"""

    def __init__(self, segments, draw=(), strict=True):
        super().__init__(segments, draw=draw, strict=strict)
        self.lights, self.materials, self._combine = {}, [], None

    def _command(self, seg, off, op, w0, w1, data, depth):
        if op == gbi.G_MOVEMEM and w0 & 0xFF == 0x0A:
            self.lights[(((w0 >> 8) & 0xFF) * 8 - 48) // 24] = w1
        elif op == gbi.G_SETCOMBINE:
            self._combine = ((w0 & 0xFFFFFF) << 32) | w1
        return gbi.Walk._command(self, seg, off, op, w0, w1, data, depth)

    def _tri(self, a, b, c):
        if not gbi.Walk._tri(self, a, b, c):
            return False
        self.materials.append((dict(self.lights), self._combine))
        return True


def _turned(tri):
    """A triangle's corners from the least, so one turned by its flat-shading flag compares equal"""
    return min(tri[i:] + tri[:i] for i in range(3))


# The bits of a G_SETCOMBINE's 56 that are cycle 2's (the conversion may make it G_CC_PASS2)
CC_CYCLE2 = (fillkit.CC_CYCLE2_W0 << 32) | fillkit.CC_CYCLE2_W1


class BodyPiece:
    """A model's body as a piece of the fill (MODEL_MARIO by default), drawn through `out_seg`: its lists converted
    from Fast3D to F3DEX2 as they're filled (fillkit's f3d_to_f3dex2, `pass2` its param: cycle 2 made G_CC_PASS2), its
    joints read from its geo layout as they're filled (geo_joints: the root JOINTS, (x, y, z) s16 a part), and the
    numbers the draw needs (PARTS, each part's PARENT_<n>, GEO_SCALE: the geo's own scale above the root, 16.16).

    `cases` ({case name: {switch function (or (function, param)): case}}, the first the body's own: its parts and
    joints) are the variants the piece keeps, each taken on the high level of detail, standing; `lists` ([(root name,
    part, case name)]) the lists the code names, each the one list its part draws in that case, found by the reader.
    Each case's lists are walked in the game's draw order with one state (as the console draws them); the audit after
    packing walks the converted lists with F3DEX2's walk in the same order, and they must draw the same triangles
    (positions, texture coordinates, normals, textures and cycle 1 of each combiner), lit by the same lights in the
    same slots, as the source's Fast3D walk.

    `lod` is the level of detail it's taken on (LODS: "high", the near body; "medium", SM64's own far body), and
    `exclude` the parts whose lists it leaves out (a far piece's head, which the near piece holds and draws): their
    lists are still walked in their place in the draw order (the state they leave is the game's), but nothing they
    read is kept, and the audit proves the kept parts draw the same triangles with them left out as after them. A body
    taken off the high level must have the high body's parts and joints, and keeps no JOINTS of its own (the near
    piece's serve it)."""

    def __init__(self, name, cases, lists, model=None, out_seg=0x0E, parts=None, pass2=1, about="", lod="high",
                 exclude=()):
        self.name, self.model, self.out_seg, self.pass2, self.about = name, model, out_seg, pass2, about
        self.cases, self.lists, self.parts = dict(cases), list(lists), parts
        self.lod, self.exclude = lod, frozenset(exclude)
        if not self.cases or not self.lists:
            raise Sm64Error("%s: a body piece keeps one case or more, and names its lists" % name)
        if lod not in LODS:
            raise Sm64Error("%s: its level of detail %r isn't one of %s" % (name, lod, ", ".join(LODS)))
        unknown = [c for _n, _p, c in self.lists if c not in self.cases]
        if unknown:
            raise Sm64Error("%s: its lists name cases it doesn't keep: %s" % (name, unknown))
        left = [r for r, part, _c in self.lists if part in self.exclude]
        if left:
            raise Sm64Error("%s: its lists %s are of parts it leaves out" % (name, left))

    def bodies(self, sm):
        """{case name: (Body, its lists in draw order)}, each case checked: its parts the first case's, at rest; off
        the high level, its parts and joints the high body's"""
        geo = sm.geo(self.model)
        base = LODS[self.lod][0]
        out, first = {}, None
        for cname, cases in self.cases.items():
            choose = dict(base)
            choose.update(cases)
            b = Body(geo, choose, LODS[self.lod][1])
            check_at_rest(b, "%s (%s)" % (self.name, cname))
            shape = [(pt.parent, pt.joint) for pt in b.parts]
            if first is None:
                first = shape
                if self.parts is not None and len(b.parts) != self.parts:
                    raise Sm64Error("%s: its body has %d parts, its description says %d" % (
                        self.name, len(b.parts), self.parts))
                if self.lod != "high":
                    high = Body(geo, LODS["high"][0], LODS["high"][1])
                    if [(pt.parent, pt.joint) for pt in high.parts] != shape:
                        raise Sm64Error("%s: its %s body's parts and joints aren't the high body's" % (
                            self.name, self.lod))
            elif shape != first:
                raise Sm64Error("%s: the case %s moves its parts" % (self.name, cname))
            out[cname] = (b, b.draw_order())
        return out

    def walk(self, sm, uses, segments=None, skip=False):
        """A case's lists run in the game's draw order with one Fast3D state (the game's init_rsp's); with `skip`, the
        lists of the parts it leaves out not run at all. Its `kept`: what the kept parts' lists read and point at
        (reads, sites), and `spans`: each list's triangles, (use, start, end) in its tris"""
        w = gbi.Fast3D(segments or sm.segments(self.model), strict=True, geometry=INIT_GEOMETRY,
                       numlights=INIT_LIGHTS)
        reads, sites, spans = [], [], []
        for u in uses:
            if skip and u.part in self.exclude:
                continue
            r0, s0, t0 = len(w.reads), len(w.sites), len(w.tris)
            w.run(u.address)
            spans.append((u, t0, len(w.tris)))
            if u.part not in self.exclude:
                reads += w.reads[r0:]
                sites += w.sites[s0:]
        w.kept = _Kept(reads, sites)
        w.spans = spans
        return w

    def packer(self, sm):
        sources = sm.sources(self.model)
        bodies = self.bodies(sm)
        segs = {u.address >> 24 for _b, uses in bodies.values() for u in uses}
        if len(segs) != 1:
            raise Sm64Error("%s: its lists are in segments %s, not one" % (self.name, sorted(segs)))
        seg = segs.pop()
        p = _BodyPacker(self, sm, bodies, self.name, sources, seg=seg, out_seg=self.out_seg, walker=gbi.Fast3D,
                        walker_args=dict(geometry=INIT_GEOMETRY, numlights=INIT_LIGHTS))
        data = {s: src.data for s, src in sources.items()}
        walks = {}
        for cname, (_b, uses) in bodies.items():
            walks[cname] = self.walk(sm, uses, data)
            p.adopt(walks[cname].kept)
        for rname, part, cname in self.lists:
            uses = [u for u in bodies[cname][1] if u.part == part]
            if len(uses) != 1:
                raise Sm64Error("%s: part %d draws %d lists in the case %s, not one" % (self.name, part, len(uses),
                                                                                        cname))
            p.dl_root(rname, uses[0].address)
        # The lists' runs, each converted in place as it's filled (every list each case reads, merged where they meet)
        runs = []
        for r in sorted({(r.seg, r.start, r.end) for w in walks.values() for r in w.kept.reads if r.kind == "dl"}):
            if runs and runs[-1][0] == r[0] and r[1] <= runs[-1][2]:
                runs[-1][2] = max(runs[-1][2], r[2])
            else:
                runs.append(list(r))
        for s, a, e in runs:
            p.xform("f3d_to_f3dex2", s << 24 | a, e - a, (self.pass2,))
        body = next(iter(bodies.values()))[0]
        if self.lod != "high":
            return p  # (Its parts and joints the high body's, bodies() checked: the near piece's JOINTS and numbers)
        # The joints: the run of the geo layout that holds the first case's animated parts, read whole
        ats = [pt.at for pt in body.parts]
        gseg = {a >> 24 for a in ats}
        if len(gseg) != 1:
            raise Sm64Error("%s: its animated parts are in segments %s, not one" % (self.name, sorted(gseg)))
        lo, hi = min(ats), max(ats) + GEO[0x13][1]
        p.derive("JOINTS", lo, hi - lo, "geo_joints", (len(ats),) + tuple(a - lo for a in ats))
        p.number("PARTS", len(body.parts))
        for pt in body.parts[1:]:
            p.number("PARENT_%d" % pt.index, pt.parent)
        # The geo's own scale above the root (16.16), when a SCALE node holds the first part
        first = next(n for n in body.geo.nodes() if n.name == "ANIMATED_PART")
        above = [n for n in body.geo.nodes() if n.name == "SCALE" and any(c is first for c in n.walk())]
        if len(above) == 1:
            p.number("GEO_SCALE", above[0].extra["scale"])
        return p

    def pack(self, sm):
        return self.packer(sm).pack()

    def audit(self, sm, packer, piece):
        """The converted lists against the source's, case by case (the class's docstring): what was compared"""
        src = {s: s_.data for s, s_ in packer.sources.items()}
        tris = 0
        for cname, (_b, uses) in packer.bodies.items():
            a = self.walk(sm, uses, src, skip=True)
            if self.exclude:
                # The kept parts draw the same triangles with the left-out parts' lists not run as after them: their
                # corners, the lights and combiner in force, and the texture where the combiner reads one
                full = self.walk(sm, uses, src)
                whole = _drawn(full)
                kept = [t for u, s0, e0 in full.spans if u.part not in self.exclude for t in whole[s0:e0]]
                if kept != _drawn(a):
                    raise Sm64Error("%s (%s): its parts draw otherwise without the parts it leaves out %s (the "
                                    "state those lists leave)" % (self.name, cname, sorted(self.exclude)))
            b = LitWalk({piece.seg: piece.image})
            for u in uses:
                if u.part in self.exclude:
                    continue
                at = piece.map(u.address >> 24, u.address & 0xFFFFFF)
                if at is None:
                    raise Sm64Error("%s: the list 0x%08X isn't in the piece" % (self.name, u.address))
                b.run(piece.seg << 24 | at)
            sa, sb = a.signature(), b.signature()
            if len(sa) != len(sb) or [(_turned(t[0]),) + t[1:] for t in sa] != [(_turned(t[0]),) + t[1:] for t in sb]:
                raise Sm64Error("%s (%s): its converted lists don't draw the source's triangles (%d and %d)" % (
                    self.name, cname, len(sa), len(sb)))
            for i, ((lights, cmb, _tex), (blights, bcmb)) in enumerate(zip(a.materials, b.materials)):
                if (cmb or 0) & ~CC_CYCLE2 != (bcmb or 0) & ~CC_CYCLE2:
                    raise Sm64Error("%s (%s): triangle %d's combiner's cycle 1 changed" % (self.name, cname, i))
                for slot, addr in enumerate(lights):
                    if addr is None:
                        continue
                    have = blights.get(slot)
                    mapped = piece.map(addr >> 24, addr & 0xFFFFFF)
                    if have is None or mapped is None or have != (piece.seg << 24 | mapped):
                        raise Sm64Error("%s (%s): triangle %d's light %d isn't the source's" % (
                            self.name, cname, i, slot))
            tris += len(sa)
        return tris


TEXELS = ("TEXEL0", "TEXEL1", "TEXEL0_ALPHA", "TEXEL1_ALPHA")


def _drawn(walk):
    """Each triangle of a Fast3D walk as it looks: its corners, the lights and combiner in force, and its texture (the
    signature's) only where the combiner's first cycle reads a texel (a texture left loaded by an earlier list and
    never sampled changes nothing drawn)"""
    out = []
    for (corners, tex, fmt), (lights, cmb, _key) in zip(walk.signature(), walk.materials):
        reads = gbi.combine_reads(cmb or 0, "1CYCLE")
        used = any(t in reads for t in TEXELS)
        out.append((corners, tex if used else None, fmt if used else None, lights, cmb))
    return out


class _Kept:
    """What a walk's kept lists read and point at, for a packer to adopt (pack.Packer.adopt)"""

    def __init__(self, reads, sites):
        self.reads, self.sites = reads, sites


class _BodyPacker(pack.Packer):
    """A body's packer: its piece audited against the source as it's packed (BodyPiece.audit)"""

    def __init__(self, desc, sm, bodies, *a, **k):
        super().__init__(*a, **k)
        self.desc, self.sm, self.bodies = desc, sm, bodies

    def pack(self):
        piece = super().pack()
        self.audited = self.desc.audit(self.sm, self, piece)
        return piece


# --- animations as a piece of the fill

ANIM_LINE = re.compile(r"^MOD_MARIO_ANIM\(\s*([A-Z][A-Z0-9_]*)\s*,\s*(\d+)\s*,\s*(FIST|OPEN)\s*\)")
ANIM_PARTS = 20


def anim_lines(path):
    """[(NAME, SM64 id, hands)] of a def's MOD_MARIO_ANIM(NAME, sm64Id, FIST|OPEN) lines, in order"""
    out = []
    for raw in Path(path).read_text().splitlines():
        m = ANIM_LINE.match(raw)
        if m:
            out.append((m.group(1), int(m.group(2)), m.group(3)))
        elif raw.startswith("MOD_MARIO_ANIM("):
            raise Sm64Error("%s: not MOD_MARIO_ANIM(NAME, sm64Id, FIST|OPEN): %s" % (path, raw))
    names = [n for n, _i, _h in out]
    if len(set(names)) != len(names):
        raise Sm64Error("%s: a name twice" % path)
    return out


class AnimPiece:
    """Mario's animations as a data piece of the fill: each line of `def_path` (its name and SM64 id) read as one row a
    frame as it's filled (fillkit's sm64_anim_rows: a 16-byte head, then 128 bytes a frame), one after another in the
    def's order, each a data root named after its line (its head's offset in the file, and its size). Its source is
    the animation table's range of the ROM, each animation's own bytes (its table row's) read whole."""

    def __init__(self, name, def_path, parts=ANIM_PARTS, about=""):
        self.name, self.def_path, self.parts, self.about = name, def_path, parts, about
        self.seg = 0

    def lines(self):
        here = Path(__file__).resolve().parent.parent.parent
        return anim_lines(here / self.def_path)

    def packer(self, sm):
        t = sm.anims()
        src = pack.Source("sm64:anims_%X" % t.at, "sm64", ("raw", t.at, t.end), sm.data[t.at:t.end])
        p = pack.Packer(self.name, {self.seg: src}, seg=self.seg)
        for name, index, _hands in self.lines():
            if not 0 <= index < len(t):
                raise Sm64Error("%s: animation %d isn't one of the table's %d" % (self.name, index, len(t)))
            a = t.anim(index)
            if a.bones != self.parts:
                raise Sm64Error("%s: animation %d has %d parts, not %d" % (self.name, index, a.bones, self.parts))
            off, size = t.rows[index]
            p.derive(name, self.seg << 24 | off, size, "sm64_anim_rows", (self.parts,))
        return p

    def pack(self, sm):
        return self.packer(sm).pack()


BOOK_PREDICTORS = 64     # a voice sample's book past its header: order 2, two predictors (the mod's sfc writes the header)


class VoicePiece:
    """Samples of sound banks as pieces of the fill (Mario's voice: banks 8 and 10), each a sample line and a book
    line (tools/foreign.py's MOD_FOREIGN_SAMPLE and _BOOK): `samples` [(short name, the bank's sample name:
    VOICE_NAMES), or (short name, sample name, its bank) for one of another bank than `bank` (VOICE_NAMES_10's)];
    its pieces are named <name>_<short> (the sample's frames whole, zeros after to 16 as sbc pads its hole; a number
    root BYTES, the frames' length, the size tools/gen_soundfont.py gives its placeholder) and <name>_<short>_book (the
    book's 64 bytes of predictors, a root PREDICTORS; order 2 with two predictors, the header the mod's own). Each
    piece's source is its own range of the ROM (the frames, the predictors), where SoundIndex finds them, so the
    piece starts at its hole's first byte."""

    def __init__(self, name, bank, samples, about=""):
        self.name, self.bank, self.about = name, bank, about
        self.samples = [(s[0], s[1], s[2] if len(s) > 2 else bank) for s in samples]
        if not self.samples or len({s for s, _n, _b in self.samples}) != len(self.samples):
            raise Sm64Error("%s: a voice piece names its samples, each once" % name)
        self.names = [n for s, _sn, _b in self.samples for n in ("%s_%s" % (name, s), "%s_%s_book" % (name, s))]
        self._packed = {}

    def _found(self, sm):
        snd = sm.sound()
        by_name = {}
        for bank in sorted({b for _s, _n, b in self.samples}):
            by_name.update({(bank, sample_name(bank, s.number)): s for s in snd.samples(bank)})
        out = []
        for short, sname, bank in self.samples:
            s = by_name.get((bank, sname))
            if s is None:
                raise Sm64Error("%s: bank %d has no sample %s" % (self.name, bank, sname))
            if (s.order, s.predictors, s.book_size) != (2, 2, 8 + BOOK_PREDICTORS):
                raise Sm64Error("%s: %s's book is order %d with %d predictors, not 2 and 2" % (
                    self.name, sname, s.order, s.predictors))
            out.append((short, s))
        return snd, out

    def pack_all(self, sm):
        """[(name, packer, packed piece)] in names' order (packed once per ROM)"""
        key = id(sm)
        if key not in self._packed:
            _snd, found = self._found(sm)
            out = []
            for short, s in found:
                # Each its own range of the ROM, so the piece starts with it (its hole's first byte)
                at, end = s.frames_at, s.frames_at + s.size
                frames = pack.Source("sm64:frames_%X" % at, "sm64", ("raw", at, end), sm.data[at:end])
                p = pack.Packer("%s_%s" % (self.name, short), {0: frames}, seg=0)
                p.data("FRAMES", 0, s.size)
                p.number("BYTES", s.size)
                out.append((p.name, p, p.pack()))
                at, end = s.book_at + 8, s.book_at + 8 + BOOK_PREDICTORS
                book = pack.Source("sm64:book_%X" % at, "sm64", ("raw", at, end), sm.data[at:end])
                q = pack.Packer("%s_%s_book" % (self.name, short), {0: book}, seg=0)
                q.data("PREDICTORS", 0, BOOK_PREDICTORS)
                out.append((q.name, q, q.pack()))
            self._packed = {key: out}
        return self._packed[key]

    def piece(self, sm, name):
        """(packer, packed piece, {}) of one of its pieces"""
        for n, pk, p in self.pack_all(sm):
            if n == name:
                return pk, p, {}
        raise Sm64Error("%s: no piece %s (its pieces: %s)" % (self.name, name, ", ".join(self.names)))


# --- animations

class Anim:
    """One animation of a table (its bytes in memory): the header's fields, its channels ((count, start) pairs: the
    root's translation x, y, z, then each part's rotation x, y, z), its values, and a frame's pose"""

    def __init__(self, index, at, data):
        self.index, self.at, self.size = index, at, len(data)
        if len(data) < ANIM_HEADER.size:
            raise Sm64Error("animation %d is 0x%X bytes, shorter than its header" % (index, len(data)))
        (self.flags, self.divisor, self.start, self.loop_start, self.loop_end, self.bones, self.values_at,
         self.index_at, self.length) = ANIM_HEADER.unpack_from(data, 0)
        if self.bones <= 0:
            raise Sm64Error("animation %d has %d parts" % (index, self.bones))
        n = 3 + 3 * self.bones
        if self.index_at + 4 * n > len(data):
            raise Sm64Error("animation %d's index runs past its 0x%X bytes" % (index, len(data)))
        self.channels = [struct.unpack_from(">HH", data, self.index_at + 4 * i) for i in range(n)]
        if any(count == 0 for count, _ in self.channels):
            raise Sm64Error("animation %d has a channel with no values" % index)
        self.n_values = max(start + count for count, start in self.channels)
        if self.values_at + 2 * self.n_values > len(data):
            raise Sm64Error("animation %d's index reads past its values (0x%X bytes)" % (index, len(data)))
        self.values = struct.unpack_from(">%dh" % self.n_values, data, self.values_at)
        self.sha1 = sha1(data)

    @property
    def name(self):
        return ANIM_NAMES.get(self.index)

    @property
    def frames(self):
        """The frames the game plays: loopEnd (from startFrame, once; from loopStart, looping)"""
        return self.loop_end

    @property
    def moving(self):
        """Channels with more than one value"""
        return sum(1 for count, _ in self.channels if count > 1)

    def value(self, channel, frame):
        """A channel at a frame: its last value past its count (sm64's retrieve_animation_index)"""
        count, start = self.channels[channel]
        return self.values[start + min(max(frame, 0), count - 1)]

    def translation(self, frame):
        """The root's translation the game draws at a frame: the flags drop the horizontal (0x08: Mario's code moves
        him), else the vertical (0x10), else all of it (0x40), as geo_set_animation_globals reads them"""
        x, y, z = (self.value(c, frame) for c in range(3))
        if self.flags & 0x08:
            return (0, y, 0)
        if self.flags & 0x10:
            return (x, 0, z)
        if self.flags & 0x40:
            return (0, 0, 0)
        return (x, y, z)

    def pose(self, frame):
        """(the root's translation, each part's (x, y, z) rotation) at a frame"""
        rot = [tuple(self.value(3 + 3 * b + k, frame) for k in range(3)) for b in range(self.bones)]
        return self.translation(frame), rot


class AnimTable:
    """Mario's animation table: a count, a word the game sets, then (offset, size) rows from the table's start"""

    def __init__(self, rom_data, at, count=None):
        if at + 8 > len(rom_data):
            raise Sm64Error("an animation table at 0x%X outside the ROM" % at)
        self.rom, self.at = rom_data, at
        self.count, self.word = u32(rom_data, at), u32(rom_data, at + 4)
        if count is not None and self.count != count:
            raise Sm64Error("the animation table at 0x%X has %d rows, not %d" % (at, self.count, count))
        if not 0 < self.count < 0x1000 or at + 8 + 8 * self.count > len(rom_data):
            raise Sm64Error("no animation table at 0x%X (%d rows)" % (at, self.count))
        self.rows = [struct.unpack_from(">II", rom_data, at + 8 + 8 * i) for i in range(self.count)]
        for i, (off, size) in enumerate(self.rows):
            if off < 8 + 8 * self.count or at + off + size > len(rom_data):
                raise Sm64Error("animation %d's row (0x%X, 0x%X) isn't in the ROM after the table" % (i, off, size))
        self._anims = {}

    def __len__(self):
        return self.count

    @property
    def end(self):
        return max(self.at + off + size for off, size in self.rows)

    def anim(self, i):
        if i not in self._anims:
            off, size = self.rows[i]
            self._anims[i] = Anim(i, self.at + off, self.rom[self.at + off:self.at + off + size])
        return self._anims[i]

    def all(self):
        return [self.anim(i) for i in range(self.count)]


# --- sound banks

class SoundIndex:
    """The sound banks (.ctl) and their sample files (.tbl): each a revision and a count, then (offset, size) rows from
    the file's start. Bank i plays samples of sample file i. `bank(i)` reads a bank's instruments and drums;
    `samples(i)` each distinct sample with where its frames, book, loop and loop state are in the ROM."""

    def __init__(self, rom_data, ctl, tbl, banks=None):
        self.rom, self.ctl, self.tbl = rom_data, ctl, tbl
        self.ctl_revision, self.ctl_rows = self._index(ctl, "sound bank (.ctl)")
        self.tbl_revision, self.tbl_rows = self._index(tbl, "sample (.tbl)")
        if banks is not None and (len(self.ctl_rows), len(self.tbl_rows)) != (banks, banks):
            raise Sm64Error("the sound files have %d banks and %d sample files, not %d" %
                            (len(self.ctl_rows), len(self.tbl_rows), banks))
        if len(self.tbl_rows) < len(self.ctl_rows):
            raise Sm64Error("%d sound banks and only %d sample files" % (len(self.ctl_rows), len(self.tbl_rows)))
        self._banks = {}

    def _index(self, at, what):
        if at + 4 > len(self.rom):
            raise Sm64Error("the %s index at 0x%X is outside the ROM" % (what, at))
        revision, count = struct.unpack_from(">hh", self.rom, at)
        if not 0 < count < 0x100 or at + 4 + 8 * count > len(self.rom):
            raise Sm64Error("no %s index at 0x%X" % (what, at))
        rows = [struct.unpack_from(">II", self.rom, at + 4 + 8 * i) for i in range(count)]
        for i, (off, size) in enumerate(rows):
            if at + off + size > len(self.rom):
                raise Sm64Error("%s %d runs past the ROM" % (what, i))
        return revision, rows

    def __len__(self):
        return len(self.ctl_rows)

    def bank(self, i):
        """{instruments: [[Sound low, normal, high] or None], drums: [Sound or None], samples: {at: Sample}}"""
        if i in self._banks:
            return self._banks[i]
        off, size = self.ctl_rows[i]
        base = self.ctl + off
        if size < BANK_HEADER + 4:
            raise Sm64Error("sound bank %d is 0x%X bytes" % (i, size))
        n_inst, n_drums, _shared, _date = struct.unpack_from(">IIII", self.rom, base)
        body, body_size = base + BANK_HEADER, size - BANK_HEADER
        tbl_off, tbl_size = self.tbl_rows[i]

        def ptr(at, what):
            p = u32(self.rom, body + at)
            if p and not 0 < p < body_size:
                raise Sm64Error("sound bank %d: %s at 0x%X points past the bank" % (i, what, p))
            return p

        if 4 + 4 * n_inst > body_size:
            raise Sm64Error("sound bank %d: %d instruments past its 0x%X bytes" % (i, n_inst, size))
        samples = {}

        def sample(p, what):
            if p + SAMPLE_SIZE > body_size:
                raise Sm64Error("sound bank %d: %s's sample at 0x%X runs past the bank" % (i, what, p))
            if p not in samples:
                _zero, addr, loop, book, length = struct.unpack_from(">IIIII", self.rom, body + p)
                loop, book = ptr(p + 8, what + "'s loop"), ptr(p + 12, what + "'s book")
                if not loop or not book or book + 8 > body_size or loop + LOOP_SIZE > body_size:
                    raise Sm64Error("sound bank %d: %s's sample at 0x%X has no loop or book in the bank" % (i, what, p))
                order, npred = struct.unpack_from(">ii", self.rom, body + book)
                book_size = 8 + 16 * order * npred
                if order <= 0 or npred <= 0 or book + book_size > body_size:
                    raise Sm64Error("sound bank %d: %s's book (order %d, %d predictors) runs past the bank" %
                                    (i, what, order, npred))
                ls, le, lc = struct.unpack_from(">IIi", self.rom, body + loop)
                loop_size = LOOP_SIZE + (LOOP_STATE if lc else 0)
                if loop + loop_size > body_size:
                    raise Sm64Error("sound bank %d: %s's loop state runs past the bank" % (i, what))
                if addr + length > tbl_size:
                    raise Sm64Error("sound bank %d: %s's frames (0x%X, 0x%X bytes) run past its sample file" %
                                    (i, what, addr, length))
                samples[p] = Sample(i, None, body + p, self.tbl + tbl_off + addr, length, body + book, book_size,
                                    order, npred, body + loop, loop_size, ls, le, lc,
                                    body + loop + LOOP_SIZE if lc else None)
            return samples[p]

        instruments = []
        for k in range(n_inst):
            p = ptr(4 + 4 * k, "instrument %d" % k)
            if not p:
                instruments.append(None)
                continue
            if p + INSTRUMENT_SIZE > body_size:
                raise Sm64Error("sound bank %d: instrument %d runs past the bank" % (i, k))
            sounds = []
            for j, which in enumerate(SOUNDS):
                sp, tuning = struct.unpack_from(">II", self.rom, body + p + 8 + 8 * j)
                sounds.append(Sound("instrument", k, which, sample(sp, "instrument %d" % k), tuning) if sp else None)
            instruments.append(sounds)
        drums = []
        drum_table = ptr(0, "the drums")
        if n_drums and drum_table:
            if drum_table + 4 * n_drums > body_size:
                raise Sm64Error("sound bank %d: %d drums past its 0x%X bytes" % (i, n_drums, size))
            for k in range(n_drums):
                p = ptr(drum_table + 4 * k, "drum %d" % k)
                if not p:
                    drums.append(None)
                    continue
                if p + 16 > body_size:
                    raise Sm64Error("sound bank %d: drum %d runs past the bank" % (i, k))
                sp, tuning = struct.unpack_from(">II", self.rom, body + p + 4)
                drums.append(Sound("drum", k, "normal", sample(sp, "drum %d" % k), tuning) if sp else None)
        # Each sample's number: its place in the sample file (instrument k of Mario's voice plays the k-th)
        ordered = sorted(samples.values(), key=lambda s: s.frames_at)
        numbered = {s.at: s._replace(number=n) for n, s in enumerate(ordered)}
        renumber = lambda snd: snd._replace(sample=numbered[snd.sample.at]) if snd else None  # noqa: E731
        out = dict(instruments=[[renumber(s) for s in inst] if inst else None for inst in instruments],
                   drums=[renumber(d) for d in drums], samples=[numbered[s.at] for s in ordered],
                   tbl=(self.tbl + tbl_off, tbl_size), n_instruments=n_inst, n_drums=n_drums)
        self._banks[i] = out
        return out

    def samples(self, i):
        return self.bank(i)["samples"]


def sample_name(bank, number):
    names = VOICE_BANKS.get(bank, ())
    return names[number] if number < len(names) else None


# --- the ROM

class Sm64:
    """The user's Super Mario 64 ROM (US's places, checked by their structure)"""

    def __init__(self, source=None, table=US):
        path = source if source is not None else rom_path("sm64")
        if path is None:
            raise RomError("no Super Mario 64 ROM: give its path or set MOD_SM64_ROM")
        self.rom = Rom(path)
        if self.rom.identity["game"] != "sm64":
            raise RomError(self.rom.identity["message"])
        self.t = table
        self.data = self.rom.data
        self._cache = {}
        self._scripts = self._anims = self._sound = None
        self._check()

    def _check(self):
        name = self.rom.identity["name"]
        a, b = self.t["entry"]
        if not 0 < a < b <= len(self.data) or self.data[a] != 0x1B or self.data[a + 1] != 4:
            raise RomError("%s: the entry level script isn't where US has it (an INIT_LEVEL at 0x%X)" % (name, a))
        try:
            AnimTable(self.data, self.t["anim_table"], self.t["anims"])
            SoundIndex(self.data, self.t["ctl"], self.t["tbl"], self.t["banks"])
        except Sm64Error as e:
            raise RomError("%s: %s (US's place)" % (name, e)) from None

    def segment(self, kind, start, end):
        return Segments(self.data, self._cache).data(kind, start, end)

    def scripts(self):
        if self._scripts is None:
            self._scripts = Scripts(self.data, self.t["entry"], self._cache)
        return self._scripts

    def model(self, model=None):
        """The one ModelLoad of a model (MODEL_MARIO by default): refused if the scripts load it in several ways"""
        model = self.t["mario_model"] if model is None else model
        got = self.scripts().models.get(model, [])
        if not got:
            raise Sm64Error("no level script loads model %d" % model)
        if len({(g.kind, g.address) for g in got}) > 1:
            raise Sm64Error("model %d is loaded %d ways" % (model, len(got)))
        return got[0]

    def model_segments(self, model=None, needed=None):
        """{seg: (kind, start, end)} of the segments a model's geo or lists are in, as its load had them"""
        load = self.model(model)
        table = {s: (k, a, b) for s, k, a, b in load.segments}
        if needed is None:
            needed = {load.address >> 24}
            geo = Geo(self._segment_data(table, needed | set(table)), load.address) if load.kind == "geo" else None
            needed |= {t >> 24 for _, kind, t in (geo.sites if geo else ()) if kind == "dl"}
        missing = [s for s in needed if s not in table]
        if missing:
            raise Sm64Error("model %d reads segment 0x%X, which its load hasn't set" % (load.model, missing[0]))
        return {s: table[s] for s in sorted(needed)}

    def _segment_data(self, table, segs):
        return _LazySegments(self, {s: table[s] for s in segs if s in table})

    def segments(self, model=None):
        """{seg: bytes} of a model's segments"""
        return {s: self.segment(*v) for s, v in self.model_segments(model).items()}

    def sources(self, model=None):
        """{seg: pack.Source} of a model's segments, for a packer (their locators the fill's: mio0 or raw)"""
        out = {}
        for s, (kind, a, b) in self.model_segments(model).items():
            out[s] = pack.Source("sm64:seg%02X_%X" % (s, a), "sm64", (kind, a, b), self.segment(kind, a, b))
        return out

    def geo(self, model=None):
        load = self.model(model)
        if load.kind != "geo":
            raise Sm64Error("model %d is a display list, not a geo layout" % load.model)
        return Geo(self.segments(model), load.address)

    def body(self, model=None, lod="high", cases=None, wings=False, strict=True):
        """(Body, walk, triangles per part, spans): a model's body at a level of detail (LODS) or with `cases`, its
        lists run in draw order with one state"""
        base, distance = LODS[lod] if lod else ({}, 0)
        choose = dict(base)
        choose.update(cases or {})
        b = Body(self.geo(model), choose, distance, wings, strict=strict)
        w, per_part, spans = draw_body(b, self.segments(model), strict=strict)
        return b, w, per_part, spans

    def anims(self):
        if self._anims is None:
            self._anims = AnimTable(self.data, self.t["anim_table"], self.t["anims"])
        return self._anims

    def sound(self):
        if self._sound is None:
            self._sound = SoundIndex(self.data, self.t["ctl"], self.t["tbl"], self.t["banks"])
        return self._sound


class _LazySegments(dict):
    """{seg: bytes} decoded on first use (a model's geo walked before its lists' segments are known)"""

    def __init__(self, sm, table):
        super().__init__()
        self._sm, self._table = sm, table

    def __contains__(self, seg):
        return seg in self._table

    def __getitem__(self, seg):
        if not dict.__contains__(self, seg):
            dict.__setitem__(self, seg, self._sm.segment(*self._table[seg]))
        return dict.__getitem__(self, seg)
