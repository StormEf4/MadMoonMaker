"""
The play test's emulator: mupen64plus's core (libmupen64plus.so.2, from Ubuntu 24.04's own packages) driven through its
C front-end API with ctypes, with no window and no sound played (docs/how-it-works.md, "The play test").

What it sets up, each run from nothing (a fresh config and save directory, so the Flash save starts empty):
- the ROM opened, and its save type set to Flash RAM: a modded ROM is unknown to the core's database, which would give it
  a 4 KB EEPROM (the core's rom.c), and Majora's Mask saves to Flash RAM;
- the plugins: the mod's own headless video (video.c: the RDP's interrupt at the end of every display list, without
  which the game waits for its first frame forever) or, for the rendered pass, a real one (Rice's, under xvfb-run);
  the mod's own audio (audio.c: each buffer the game hands the audio interface measured, its level and a ring of the
  last ~2 s of samples in memory, nothing played or written: measured, unheard); the mod's own input (input.c:
  controller 1, set by the harness); the core's high-level RSP;
- the core's interrupt jitter ("Randomize PI/SI Interrupt Timing", on) seeded with the run's own seed through the input
  plugin (harness_seed), so a seed plays the same run frame for frame whatever the machine's speed; or the jitter off
  (jitter=False) for a fixed baseline;
- the dynamic recompiler (CI's; or an interpreter, cpu: emulator-only failures told apart), no speed limit, and the frame callback: once a display list (a frame the game drew; about 20
  a second of game time in play, 60 in the menus), synchronously on the emulation thread, where the harness reads the
  game's RAM and sets the next input, frame by frame;
- a watchdog on the main thread: frames that stop coming for HANG_SECONDS, or the run past its time limit, end it.

Usage (a library): Emulator(rom, plugins, work).run(on_frame, ...); see route.py.
"""

import ctypes
import math
import os
import struct
import threading
import time
from ctypes import CFUNCTYPE, POINTER, Structure, c_char, c_char_p, c_int, c_ubyte, c_uint, c_void_p

CORE_LIB = "libmupen64plus.so.2"
# Ubuntu's (Debian's) place for the core's own plugins and data
PLUGIN_DIRS = ("/usr/lib/x86_64-linux-gnu/mupen64plus", "/usr/lib/mupen64plus", "/usr/local/lib/mupen64plus")
DATA_DIRS = ("/usr/share/games/mupen64plus", "/usr/share/mupen64plus", "/usr/local/share/mupen64plus")
RSP_HLE = "mupen64plus-rsp-hle.so"
# The rendered pass's video plugin: Rice's (mupen64plus-video-rice) runs the self-test's frames under xvfb-run with
# Mesa's software OpenGL; Glide64mk2 waited forever on the self-test's first frame (its microcode unknown to it)
RENDERER = "mupen64plus-video-rice.so"

# m64p_types.h (count the enum: PIF_OPEN is 26, ROM_SET_SETTINGS 27)
CMD_ROM_OPEN, CMD_ROM_CLOSE, CMD_ROM_GET_SETTINGS, CMD_EXECUTE, CMD_STOP = 1, 2, 4, 5, 6
CMD_SET_FRAME_CALLBACK, CMD_CORE_STATE_SET, CMD_READ_SCREEN, CMD_RESET, CMD_ROM_SET_SETTINGS = 15, 17, 18, 19, 27
CORE_SPEED_LIMITER = 5
PLUGIN_RSP, PLUGIN_GFX, PLUGIN_AUDIO, PLUGIN_INPUT = 1, 2, 3, 4
TYPE_INT, TYPE_FLOAT, TYPE_BOOL, TYPE_STRING = 1, 2, 3, 4
DBG_PTR_RDRAM = 1
CORE_API_VERSION = 0x020001
SAVETYPE_FLASH_RAM = 3
R4300_PURE, R4300_CACHED, R4300_DYNAREC = 0, 1, 2  # Core/R4300Emulator: the interpreter, the cached one, the recompiler
CPUS = {"pure": R4300_PURE, "cached": R4300_CACHED, "dynarec": R4300_DYNAREC}
MSG_ERROR, MSG_WARNING, MSG_INFO, MSG_STATUS, MSG_VERBOSE = 1, 2, 3, 4, 5

RDRAM_SIZE = 0x800000  # With the Expansion Pak, which the game needs
# What the screen's buffer holds before it's read (read_screen): magenta and green stripes, which no read leaves whole
SCREEN_UNREAD = bytes((0xFF, 0x00, 0xFF, 0x00, 0xFF, 0x00, 0x00, 0xFF, 0x00))

# The game's own button bits (libultra's BTN_*), and the raw stick's reach the play test sends: a real pad's, 80. The
# game's rel stick (PadMgr_AdjustInput, src/code/padmgr.c) is the raw less a dead zone of 7 over a calibrated full
# reach of 61 on x and 63 on y, its length capped at 1 then times 60.5: a full push is past 68 on x and 70 on y, and
# its length normalised, so a full push on a diagonal is as full as one along an axis (at 67, the old reach, an axis
# read about 57: SM64's intendedMag 29, not its 32)
BTN = {"A": 0x8000, "B": 0x4000, "Z": 0x2000, "START": 0x1000, "DUP": 0x0800, "DDOWN": 0x0400, "DLEFT": 0x0200,
       "DRIGHT": 0x0100, "L": 0x0020, "R": 0x0010, "CUP": 0x0008, "CDOWN": 0x0004, "CLEFT": 0x0002, "CRIGHT": 0x0001}
STICK_MAX = 80

DEBUG_FN = CFUNCTYPE(None, c_void_p, c_int, c_char_p)
STATE_FN = CFUNCTYPE(None, c_void_p, c_int, c_int)
FRAME_FN = CFUNCTYPE(None, c_uint)


class RomSettings(Structure):
    """m64p_rom_settings (m64p_types.h)"""
    _fields_ = [("goodname", c_char * 256), ("MD5", c_char * 33), ("savetype", c_ubyte), ("status", c_ubyte),
                ("players", c_ubyte), ("rumble", c_ubyte), ("transferpak", c_ubyte), ("mempak", c_ubyte),
                ("biopak", c_ubyte), ("disableextramem", c_ubyte), ("countperop", c_uint),
                ("sidmaduration", c_uint), ("aidmamodifier", c_uint)]


class EmulatorError(Exception):
    """The emulator couldn't be started (the play test couldn't run: not a failure of the game)"""


class MemError(Exception):
    """An address outside RDRAM: a pointer the harness followed was garbage"""


def pad_value(buttons=0, x=0, y=0):
    """The input plugin's BUTTONS word for the game's button bits and a stick: the plugin API keeps the two button
    bytes the other way round from the game's word (the core swaps them back as the PIF answers)"""
    x = max(-STICK_MAX, min(STICK_MAX, int(round(x))))
    y = max(-STICK_MAX, min(STICK_MAX, int(round(y))))
    return ((buttons >> 8) & 0xFF) | ((buttons & 0xFF) << 8) | ((x & 0xFF) << 16) | ((y & 0xFF) << 24)


# How the game reads the stick: each axis loses a dead zone of 7 (PadUtils_UpdateRelXY, src/boot/libu64/pad.c: the
# "rel" stick), the magnitude is the rel stick's length capped at 60 and the angle the raw stick's
# (Lib_GetControlStickData, src/code/z_lib.c), a magnitude under 8 is none, and on the ground Link doesn't move at all
# under 20: the curved speed mode takes 20 off and stops at zero (Player_CalcSpeedAndYawFromControlStick, z_player.c),
# though between 8 and 20 he still turns to the stick
STICK_DEAD_ZONE = 7
STICK_REL_MAX = 60
STICK_NONE_UNDER = 8
WALK_NONE_UNDER = 20


def stick_rel(x, y):
    """The game's rel magnitude (what Link's speed is worked out from) for a raw stick (x, y), as pad_value sends it"""
    def axis(v):
        v = abs(int(round(max(-STICK_MAX, min(STICK_MAX, v)))))
        return v - STICK_DEAD_ZONE if v > STICK_DEAD_ZONE else 0
    return min(float(STICK_REL_MAX), math.hypot(axis(x), axis(y)))


def stick_toward(angle, rel):
    """The raw stick pointing exactly at `angle` (radians, as the route works them out: x = -sin, y = cos) with a rel
    magnitude of at least `rel`. The dead zone is per axis, so a diagonal needs a longer raw stick than a straight one
    for the same rel magnitude: the shortest raw stick that reaches it is used (the full stick if none does)"""
    sx, sy = -math.sin(angle), math.cos(angle)
    for m in range(STICK_DEAD_ZONE + 1, STICK_MAX + 1):
        if stick_rel(sx * m, sy * m) >= rel:
            return sx * m, sy * m
    return sx * STICK_MAX, sy * STICK_MAX


def find_file(name, dirs):
    for d in dirs:
        path = os.path.join(d, name)
        if os.path.exists(path):
            return path
    return None


class Emulator:
    HANG_SECONDS = 30.0  # No frame for this long: the game has hung (or crashed: the fault is looked at first)

    def __init__(self, rom, plugin_dir, work, render=False, cpu=R4300_DYNAREC, log=print, seed=None, jitter=True):
        self.rom = rom
        self.seed = seed  # The interrupt jitter's seed (None: the core's own, from the time)
        self.jitter = jitter  # False: the core's interrupt timing not randomized at all
        self.plugin_dir = plugin_dir
        self.work = work
        self.render = render
        self.cpu = cpu
        self.log = log
        self.messages = []  # The core's errors and warnings: (level, text)
        self.core = None
        self.rdram = None
        self.frames = 0  # Frame callbacks so far
        self.last_frame_time = None
        self.started_at = None
        self.done = threading.Event()
        self.thread = None
        self.libs = {}
        self.input = None
        self.video = None
        self.audio = None
        self._keep = []  # ctypes callbacks and buffers that must outlive the run

    # -------------------------------------------------------------------------------------------------------------
    # Setting up

    def _debug(self, ctx, level, msg):
        text = msg.decode(errors="replace") if msg else ""
        if level <= MSG_WARNING:
            self.messages.append((level, text))

    def start_core(self):
        try:
            self.core = ctypes.CDLL(CORE_LIB, mode=ctypes.RTLD_GLOBAL)
        except OSError as e:
            raise EmulatorError(f"mupen64plus's core isn't installed ({CORE_LIB}: {e}): apt-get install libmupen64plus2")
        core = self.core
        core.CoreStartup.argtypes = [c_int, c_char_p, c_char_p, c_void_p, DEBUG_FN, c_void_p, STATE_FN]
        core.CoreDoCommand.argtypes = [c_int, c_int, c_void_p]
        core.CoreAttachPlugin.argtypes = [c_int, c_void_p]
        core.ConfigOpenSection.argtypes = [c_char_p, POINTER(c_void_p)]
        core.ConfigSetParameter.argtypes = [c_void_p, c_char_p, c_int, c_void_p]
        core.DebugMemGetPointer.restype = c_void_p
        core.DebugMemGetPointer.argtypes = [c_int]
        debug = DEBUG_FN(self._debug)
        state = STATE_FN(lambda ctx, param, value: None)
        self._keep += [debug, state]
        config = os.path.join(self.work, "config")
        os.makedirs(config, exist_ok=True)
        data = next((d for d in DATA_DIRS if os.path.isdir(d)), DATA_DIRS[0])
        rc = core.CoreStartup(CORE_API_VERSION, config.encode(), data.encode(), None, debug, None, state)
        if rc != 0:
            raise EmulatorError(f"the core didn't start (CoreStartup: error {rc})")
        saves = os.path.join(self.work, "save")
        os.makedirs(saves, exist_ok=True)
        self._set("Core", "R4300Emulator", TYPE_INT, self.cpu)
        self._set("Core", "RandomizeInterrupt", TYPE_BOOL, 1 if self.jitter else 0)
        self._set("Core", "OnScreenDisplay", TYPE_BOOL, 0)
        self._set("Core", "DisableExtraMem", TYPE_BOOL, 0)
        self._set("Core", "SaveSRAMPath", TYPE_STRING, saves + "/")
        self._set("Core", "SaveStatePath", TYPE_STRING, saves + "/")
        if self.render:
            self._set("Video-General", "Fullscreen", TYPE_BOOL, 0)
            self._set("Video-General", "ScreenWidth", TYPE_INT, 320)
            self._set("Video-General", "ScreenHeight", TYPE_INT, 240)

    def _set(self, section, name, kind, value):
        core = self.core
        handle = c_void_p()
        if core.ConfigOpenSection(section.encode(), ctypes.byref(handle)) != 0:
            raise EmulatorError(f"the core's config section {section} couldn't be opened")
        if kind == TYPE_STRING:
            buf = ctypes.create_string_buffer(value.encode())
            self._keep.append(buf)
            ptr = ctypes.cast(buf, c_void_p)
        else:
            val = c_int(value)
            self._keep.append(val)
            ptr = ctypes.cast(ctypes.byref(val), c_void_p)
        core.ConfigSetParameter(handle, name.encode(), kind, ptr)

    def open_rom(self):
        data = open(self.rom, "rb").read()
        buf = ctypes.create_string_buffer(data, len(data))
        self._keep.append(buf)
        rc = self.core.CoreDoCommand(CMD_ROM_OPEN, len(data), buf)
        if rc != 0:
            raise EmulatorError(f"the core couldn't open the ROM (error {rc})")
        settings = RomSettings()
        if self.core.CoreDoCommand(CMD_ROM_GET_SETTINGS, ctypes.sizeof(settings), ctypes.byref(settings)) != 0:
            raise EmulatorError("the ROM's settings couldn't be read")
        settings.savetype = SAVETYPE_FLASH_RAM
        settings.disableextramem = 0
        if self.core.CoreDoCommand(CMD_ROM_SET_SETTINGS, ctypes.sizeof(settings), ctypes.byref(settings)) != 0:
            raise EmulatorError("the ROM's save type couldn't be set to Flash RAM")
        check = RomSettings()
        self.core.CoreDoCommand(CMD_ROM_GET_SETTINGS, ctypes.sizeof(check), ctypes.byref(check))
        if check.savetype != SAVETYPE_FLASH_RAM:
            raise EmulatorError(f"the ROM's save type is {check.savetype}, not Flash RAM")

    def _attach(self, kind, path, what):
        if path is None or not os.path.exists(path):
            raise EmulatorError(f"the {what} plugin isn't there ({path})")
        try:
            lib = ctypes.CDLL(path, mode=ctypes.RTLD_GLOBAL)
        except OSError as e:
            raise EmulatorError(f"the {what} plugin couldn't be loaded ({path}: {e})")
        lib.PluginStartup.argtypes = [c_void_p, c_void_p, DEBUG_FN]
        debug = DEBUG_FN(self._debug)
        self._keep.append(debug)
        if lib.PluginStartup(self.core._handle, None, debug) != 0:
            raise EmulatorError(f"the {what} plugin didn't start ({path})")
        rc = self.core.CoreAttachPlugin(kind, lib._handle)
        if rc != 0:
            raise EmulatorError(f"the core refused the {what} plugin ({path}: error {rc})")
        self.libs[kind] = lib
        return lib

    def attach_plugins(self):
        if self.render:
            self.video = self._attach(PLUGIN_GFX, find_file(RENDERER, PLUGIN_DIRS), "video (Rice's, rendered pass)")
            self.video.ReadScreen2.argtypes = [c_void_p, POINTER(c_int), POINTER(c_int), c_int]
        else:
            self.video = self._attach(PLUGIN_GFX, os.path.join(self.plugin_dir, "harness_video.so"), "headless video")
        # The core's order: video, audio, input, RSP
        audio = os.path.join(self.plugin_dir, "harness_audio.so")
        self.audio = self._attach(PLUGIN_AUDIO, audio, "audio") if os.path.exists(audio) else None
        if self.audio is not None:
            self.audio.harness_audio_stats.argtypes = [POINTER(ctypes.c_double)]
            self.audio.harness_audio_copy.argtypes = [POINTER(ctypes.c_short), c_int]
            self.audio.harness_audio_copy.restype = c_int
            self.audio.harness_audio_rate.restype = c_int
        self.input = self._attach(PLUGIN_INPUT, os.path.join(self.plugin_dir, "harness_input.so"), "input")
        self.input.harness_set.argtypes = [c_int, c_uint]
        self.input.harness_reads.restype = c_uint
        self.input.harness_seed.argtypes = [c_uint]
        if self.seed is not None:
            self.input.harness_seed(self.seed & 0xFFFFFFFF)
        self._attach(PLUGIN_RSP, find_file(RSP_HLE, PLUGIN_DIRS), "RSP (high-level)")

    # -------------------------------------------------------------------------------------------------------------
    # Running

    def run(self, on_frame, on_tick, time_limit):
        """Runs the game until `done` is set (by the frame callback, through finish()), the frames stop, or
        `time_limit` seconds pass. on_frame(n) runs on the emulation thread once a frame; on_tick(why) on this thread
        every quarter second, with why None, "hang" (no frame for HANG_SECONDS) or "time" (past the limit): it returns
        True to end the run. Returns why it ended: "done", "hang", "time" or "exited" (the core stopped by itself)"""
        def frame(n):
            self.frames += 1
            self.last_frame_time = time.monotonic()
            if self.done.is_set():
                return
            try:
                on_frame(n)
            except Exception as e:  # noqa: BLE001 - reported, never lost in the core's thread
                self.error = e
                self.done.set()

        self.error = None
        callback = FRAME_FN(frame)
        self._keep.append(callback)
        self.core.CoreDoCommand(CMD_SET_FRAME_CALLBACK, 0, ctypes.cast(callback, c_void_p))
        off = c_int(0)
        self.core.CoreDoCommand(CMD_CORE_STATE_SET, CORE_SPEED_LIMITER, ctypes.byref(off))
        self.started_at = self.last_frame_time = time.monotonic()
        self.exec_rc = None

        def execute():
            self.exec_rc = self.core.CoreDoCommand(CMD_EXECUTE, 0, None)

        self.thread = threading.Thread(target=execute, daemon=True)
        self.thread.start()
        why = None
        while why is None:
            if self.done.wait(0.25):
                why = "done"
                break
            if not self.thread.is_alive():
                why = "exited"
                break
            now = time.monotonic()
            if now - self.started_at > time_limit:
                if on_tick("time"):
                    why = "time"
            elif now - self.last_frame_time > self.HANG_SECONDS:
                if on_tick("hang"):
                    why = "hang"
            elif on_tick(None):
                why = "done"
        return why

    def power_cycle(self):
        """The console turned off and on, as the core does it after the frame that's on: the game starts from nothing
        but what's in the flash"""
        self.core.CoreDoCommand(CMD_RESET, 1, None)

    def stop(self):
        """Stops the emulation and waits for it; False if it wouldn't stop"""
        if self.thread is None:
            return True
        self.done.set()
        self.core.CoreDoCommand(CMD_STOP, 0, None)
        self.thread.join(15)
        return not self.thread.is_alive()

    def shutdown(self):
        if self.core is None:
            return
        try:
            self.core.CoreDoCommand(CMD_ROM_CLOSE, 0, None)
            for kind in (PLUGIN_RSP, PLUGIN_INPUT, PLUGIN_AUDIO, PLUGIN_GFX):
                if kind in self.libs:
                    self.core.CoreDetachPlugin(kind)
            self.core.CoreShutdown()
        except Exception:  # noqa: BLE001 - the run's results are already written
            pass

    # -------------------------------------------------------------------------------------------------------------
    # The game's RAM: RDRAM, kept by the core as 32-bit words in the host's order

    def _base(self):
        if self.rdram is None:
            ptr = self.core.DebugMemGetPointer(DBG_PTR_RDRAM)
            if not ptr:
                raise MemError("the core gives no pointer to RDRAM yet")
            self.rdram = ptr
        return self.rdram

    @staticmethod
    def phys(addr):
        phys = addr & 0x1FFFFFFF
        if phys >= RDRAM_SIZE or not (0x80000000 <= addr < 0xC0000000 or addr < RDRAM_SIZE):
            raise MemError(f"0x{addr:08X} isn't in RDRAM")
        return phys

    def read(self, addr, n):
        """n bytes from addr, in the game's (big-endian) order"""
        if n <= 0:
            return b""
        start = self.phys(addr) & ~3
        end = (self.phys(addr + n - 1) & ~3) + 4
        words = (end - start) // 4
        arr = (ctypes.c_uint32 * words).from_address(self._base() + start)
        data = struct.pack(f">{words}I", *arr)
        off = (addr & 0x1FFFFFFF) - start
        return data[off:off + n]

    def u32(self, addr):
        if addr & 3:
            return struct.unpack(">I", self.read(addr, 4))[0]
        return ctypes.c_uint32.from_address(self._base() + self.phys(addr)).value

    def u16(self, addr):
        word = self.u32(addr & ~3)
        return (word >> (16 if (addr & 2) == 0 else 0)) & 0xFFFF

    def u8(self, addr):
        word = self.u32(addr & ~3)
        return (word >> (24 - 8 * (addr & 3))) & 0xFF

    def write_u32(self, addr, value):
        ctypes.c_uint32.from_address(self._base() + self.phys(addr & ~3)).value = value & 0xFFFFFFFF

    def write_u16(self, addr, value):
        word = self.u32(addr & ~3)
        shift = 16 if (addr & 2) == 0 else 0
        self.write_u32(addr & ~3, (word & ~(0xFFFF << shift)) | ((value & 0xFFFF) << shift))

    def write_u8(self, addr, value):
        word = self.u32(addr & ~3)
        shift = 24 - 8 * (addr & 3)
        self.write_u32(addr & ~3, (word & ~(0xFF << shift)) | ((value & 0xFF) << shift))

    # -------------------------------------------------------------------------------------------------------------
    # Input and pictures

    def set_pad(self, buttons=0, x=0, y=0):
        self.input.harness_set(0, pad_value(buttons, x, y))

    def pad_reads(self):
        return self.input.harness_reads()

    def audio_stats(self):
        """What the game has played since the last call: {"samples", "rms", "peak", "crossings", "buffers", "rate"}
        (rms and peak of 16-bit samples, 0 to 32768), or None with no audio plugin attached"""
        if self.audio is None:
            return None
        out = (ctypes.c_double * 6)()
        self.audio.harness_audio_stats(out)
        n = out[0]
        return {"samples": int(n), "rms": math.sqrt(out[1] / n) if n else 0.0, "peak": int(out[2]),
                "crossings": int(out[3]), "buffers": int(out[4]), "rate": int(out[5])}

    def audio_samples(self, n):
        """(rate, the last n mono samples played, oldest first) (at most ~2 s' worth), or None with no audio plugin"""
        if self.audio is None:
            return None
        buf = (ctypes.c_short * max(n, 0))()
        got = self.audio.harness_audio_copy(buf, n)
        return self.audio.harness_audio_rate(), list(buf[:got])

    def read_screen(self):
        """(width, height, RGB bytes, bottom row first) of what the rendered pass shows now, or None (headless). Only
        on the emulation thread (the frame callback): the picture is the GL context's"""
        if not self.render:
            return None
        w, h = c_int(0), c_int(0)
        self.video.ReadScreen2(None, ctypes.byref(w), ctypes.byref(h), 0)
        if w.value <= 0 or h.value <= 0 or w.value > 4096 or h.value > 4096:
            return None
        n = w.value * h.value * 3
        # Filled first with a pattern no screen has (not black): a read that says it worked but wrote nothing (Rice's
        # glReadPixels outside its GL context's thread does that) is no picture, never a black one
        unread = (SCREEN_UNREAD * ((n + 64) // len(SCREEN_UNREAD) + 1))[:n + 64]
        buf = ctypes.create_string_buffer(unread, n + 64)
        if self.core.CoreDoCommand(CMD_READ_SCREEN, 0, buf) != 0:
            return None
        rgb = buf.raw[:n]
        if rgb == unread[:n]:
            return None
        return w.value, h.value, rgb
