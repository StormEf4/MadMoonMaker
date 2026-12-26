"""
Steps picked by name (--only, --trace), and the self-test (selftest/boot.s): the harness without a ROM.

Part of tools/playtest/route.py, not a module of its own: route.py runs its parts in order (its _PARTS) in its own
namespace, so the names here are its globals, and the parts before this one's are seen here.
"""


class StepNames(Exception):
    """--only named a step the route hasn't (or a prefix of several)"""


def find_step(route_steps, name):
    """The step `name` names: the step of that name (any case), or the one step whose name starts with it"""
    want = name.strip().lower()
    exact = [s for s in route_steps if s.name.lower() == want]
    if exact:
        return exact[0]
    starts = [s for s in route_steps if s.name.lower().startswith(want)] if want else []
    if len(starts) == 1:
        return starts[0]
    if starts:
        raise StepNames(f"'{name}' starts {len(starts)} steps' names: " + "; ".join(s.name for s in starts))
    raise StepNames(f"no step is called '{name}'")


def parse_only(route_steps, only):
    """The steps --only names, comma separated: a name with a comma of its own ("the giant in the third boss's fight,
    Termina Field") is read whole, the longest run of pieces that names a step taken first"""
    pieces = only.split(",")
    named, i = [], 0
    while i < len(pieces):
        for j in range(len(pieces), i, -1):
            text = ",".join(pieces[i:j])
            if not text.strip():
                continue
            try:
                named.append(find_step(route_steps, text))
            except StepNames:
                if j == i + 1:
                    raise
                continue
            i = j
            break
        else:
            i += 1
    return named


def select_steps(route_steps, only):
    """The steps --only runs, in the route's order: START whole (the boot to South Clock Town: about 1,570 frames, and
    every later step starts from it), each named step with the steps its `after` names (theirs too), the memory route's
    first step (its set-up: MEMORY_SETUP) before any of its moments, so each is measured as the whole
    route measures it, then the memory route's story put back"""
    by_name = {s.name: s for s in route_steps}
    keep = {id(s) for s in route_steps if s in START or s.name == MEMORY_DONE}
    todo = list(parse_only(route_steps, only))
    while todo:
        step = todo.pop()
        if id(step) in keep and step not in START and step.name != MEMORY_DONE:
            continue
        keep.add(id(step))
        for name in step.after:
            if name not in by_name:
                raise StepNames(f"step '{step.name}' runs after '{name}', which the route hasn't")
            todo.append(by_name[name])
    moments = {s.name for s in memory_moments()}
    if any(id(s) in keep and s.name in moments for s in route_steps) and MEMORY_SETUP in by_name:
        keep.add(id(by_name[MEMORY_SETUP]))
    return [s for s in route_steps if id(s) in keep]


# ---------------------------------------------------------------------------------------------------------------------
# The self-test (selftest/boot.s): the harness without a ROM


class SelftestGame:
    """The test program's few names, and mm.Game's crash reading (on its stand-in fault manager)"""

    def __init__(self, mem, elf):
        self.m = mem
        self.elf = elf
        self.game = mm.Game(mem, elf)

    def fault(self):
        return self.game.fault()

    def kind(self):
        return "selftest" if self.m.u32(self.elf.addr("gSelftestMagic")) == 0x4D4D5754 else None

    def state(self):
        return self.kind(), None

    def frames(self):
        return self.m.u32(self.elf.addr("gSelftestFrames"))

    def free(self):
        return True

    def main_music_id(self):
        """The test program plays no music: told as a build without gActiveSeqs, which the runner's every-frame
        watch of the main music (Runner.watch_music) passes over"""
        raise KeyError("gActiveSeqs")


def step_selftest_boot(r):
    g = r.g
    yield from r.wait(lambda: g.kind() == "selftest" and g.frames() > 10, 600, "the test program running")
    r.note("frames", g.frames())


def step_selftest_input(r):
    """Every button and both stick axes, read back by the program through the PIF exactly as set"""
    g = r.g
    pad = g.elf.addr("gSelftestPad")
    combos = [((name,), 0, 0) for name in emulib.BTN] + [((), 40, -40), ((), -67, 67), (("A", "Z"), 12, 30)]
    for buttons, x, y in combos:
        r.pad(*buttons, x=x, y=y)
        want = (sum(emulib.BTN[b] for b in buttons) << 16) | ((x & 0xFF) << 8) | (y & 0xFF)
        for _ in range(12):
            yield
            if g.m.u32(pad) == want:
                break
        else:
            raise Fail("place", f"pad {buttons} stick ({x}, {y}): the program read 0x{g.m.u32(pad):08X}, not "
                                f"0x{want:08X}")
    r.pad()
    r.note("combinations", len(combos))
    r.note("pad reads", r.emu.pad_reads())


def step_selftest_crash(r):
    r.pad("A", "START")
    for _ in range(600):
        yield
    raise Fail("place", "the test program didn't crash with A and Start held")


def step_selftest_render(r):
    """The rendered pass's screen read: the program draws nothing, so the screen is black (a 'black' failure)"""
    for _ in range(600):
        yield
    raise Fail("place", "the rendered pass's screen was never read as black")


def step_selftest_hang(r):
    r.pad("B", "START")
    for _ in range(600):
        yield
    raise Fail("place", "the test program didn't stop drawing with B and Start held")


def step_selftest_nodraw(r):
    r.pad("Z", "START")
    for _ in range(600):
        yield
    raise Fail("place", "the test program didn't stop handing the RSP tasks with Z and Start held")


SELFTEST_RATE = round(48681812 / 1521)  # boot.s's AI_DACRATE (1520): the video clock over it plus one
SELFTEST_WAVE = (0x4000, 32, 500.0, 700.0)  # Its square wave: its level, its half period, its pitch, one it hasn't
SELFTEST_AUDIO_FRAMES = 60000  # The test program's frames the plugin has to measure 8,192 samples in


def step_selftest_audio(r):
    """The audio plugin (audio.c): the program plays its square wave through the audio interface (R and Start), and
    the plugin reads its rate, its level and its crossings as the program wrote them, and its pitch (Goertzel's) where
    it is and not elsewhere"""
    level, half, pitch, other = SELFTEST_WAVE
    r.pad("R", "START")
    for _ in range(10):
        yield
    r.pad()
    # (Its frames are short: a buffer of 1,024 is handed over as the one before has played, some hundreds of them)
    got = yield from r.heard(SELFTEST_AUDIO_FRAMES, freqs=(pitch, other), samples=8192)
    if got is None:
        raise Fail("sound", "no audio plugin attached (harness_audio.so)")
    for key in ("rate", "samples", "peak", "rms", "crossings"):
        r.note(key, got[key])
    r.note("bands", got.get("bands"))
    if got["samples"] < 4096:
        raise Fail("sound", f"the plugin measured {got['samples']} samples: the program's buffers never reached it")
    if abs(got["rate"] - SELFTEST_RATE) > 2:
        raise Fail("sound", f"the plugin's rate is {got['rate']} Hz, not {SELFTEST_RATE} (AI_DACRATE 1520)")
    if got["peak"] != level or abs(got["rms"] - level) > 1:
        raise Fail("sound", f"the plugin's peak {got['peak']} and rms {got['rms']}, not {level}: the samples are read "
                            "in the wrong order or place")
    each = got["samples"] / max(got["crossings"], 1)
    if abs(each - half) > half * 0.05:
        raise Fail("sound", f"a zero crossing every {each:.1f} samples, not {half}")
    bands = got.get("bands") or {}
    if not bands or bands[f"{pitch:g}"] < 10 * max(bands[f"{other:g}"], 1.0):
        raise Fail("sound", f"the band energies {bands}: {pitch:g} Hz should stand far above {other:g} Hz")


SELFTESTS = {
    "selftest": [Step("boot", step_selftest_boot, critical=True), Step("input", step_selftest_input, critical=True)],
    "selftest-audio": [Step("boot", step_selftest_boot, critical=True), Step("audio", step_selftest_audio)],
    "selftest-crash": [Step("boot", step_selftest_boot, critical=True), Step("crash", step_selftest_crash)],
    "selftest-hang": [Step("boot", step_selftest_boot, critical=True), Step("hang", step_selftest_hang)],
    "selftest-nodraw": [Step("boot", step_selftest_boot, critical=True), Step("no draw", step_selftest_nodraw)],
    "selftest-render": [Step("boot", step_selftest_boot, critical=True), Step("screen", step_selftest_render)],
}
