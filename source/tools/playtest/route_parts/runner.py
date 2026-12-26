"""
The play test's runner: its numbers (the budgets, the floors, the watches'), a step's failure (Fail), Step, the sound's
measures, and the Runner itself (the frame callback, the waits, the watches, the warps, the walks, the notes and the
looks at the memory).

Part of tools/playtest/route.py, not a module of its own: route.py runs its parts in order (its _PARTS) in its own
namespace, so the names here are its globals, and the parts before this one's are seen here.
"""

MOD = HERE.parents[1]
PRESS_FRAMES = 3  # A button held this many frames and let go as many: one press the game sees once
WALK_SLOWEST = 28  # The least rel stick magnitude a walk uses: about a unit a frame (walk_to)
MEMORY_EVERY = 20  # Frames between two looks at the heaps
# The stuck-sound watch (Runner.watch_stuck_sounds: the banks read at each look at the heaps, the entries it follows
# every frame): a sound effect played without `- SFX_FLAG` (its id keeps SFX_FLAG_MASK's bits) whose bank entry has
# been playing this many frames (about 30 s of game time, 20 frames a second) without a break (one played again goes
# back to SFX_STATE_QUEUED, though the frame callback may not see it) or a scene change, and whose sound loops forever
# (tools/check_sfx.py's looping_sfx, read from the decomp's sequence 0: a sound that ends can only be played again, as
# a flyer's rotor is every few frames), was left on: a looping sound played once
STUCK_SOUND_FRAMES = 600
# The game's own sounds that a route sees playing that long and are meant to (none yet): their names, each with where
# it was seen. Any other fails its step ("sound")
STUCK_SOUND_EXCEPTIONS = {}
TIMELINE_MAX = 600
# The longest the watchdog waits for the frame callback to let go of the runner's lock: a frame's work takes
# milliseconds, so past this the harness is stuck in it and the watchdog ends the run
LOCK_WAIT = 10.0
# The play test reads the game only once a frame's update is finished (Runner.on_frame, mm.Game.frame_phase): a frame
# callback that comes while the game is inside its frame's update is deferred, never evaluated. This many in a row (the
# game never seen out of its update, 10 s of play) fail the run as the harness's: nothing could be read
DEFER_MAX = 200
# The lowest the memory may go anywhere on the route (the memory budget's, tools/mod_memory.py: the actors' heap keeps
# its margin in one free block, and the object space never runs over)
FLOORS = dict(mod_memory.FLOORS)
# The camera watch (Runner.watch_camera, every game frame in play): a jump is the active camera changed, its eye or the
# point it looks at moved more than CAMERA_JUMP units in a frame, or its horizon turned more than CAMERA_TILT; a jump
# straight back (the frame after, it's where it was the frame before) is a flicker, and CAMERA_FLICKERS of them in a row
# fail the step: a cut is one jump, and stays where it went (CI's run 105: the first boss's cutscenes from Great Bay on,
# the horizon a quarter turn over every other frame)
CAMERA_JUMP = 60.0
CAMERA_TILT = 0x1000
CAMERA_FLICKERS = 4
# The rendered pass's lag (Runner.watch_screen_lag): frames of a warp's fade it's read over at most, and how many kept
SCREEN_LAG_WINDOW = 40
SCREEN_LAG_KEPT = 4


class Fail(Exception):
    """A step that didn't do what it waited for: kind is crash, hang, no draw (the game runs, but draws no frame),
    place, timeout, memory, black, music (the main music not what the step expects) or harness"""

    def __init__(self, kind, message, numbers=None, **more):
        super().__init__(message)
        self.kind = kind
        self.message = message
        self.numbers = dict(numbers or {}, **more)


class Step:
    def __init__(self, name, run, critical=False, skip=None, moment=None, scene=None, actors=(), after=None,
                 skip_render=None, needs=(), without=()):
        self.name = name
        # A memory moment's scene and the actors it waits for (SCENE_* and ACTOR_* names: memory_scenario's), which
        # test_playtest.py's test_place_moments asks of every place line that brings one of the mod's actors
        self.scene = scene
        self.actors = tuple(actors)
        # The steps it needs run first (a name, or a tuple of names, of the same route: the trial's dungeon before its
        # floor switch), which --only runs with it (select_steps); most steps set themselves up and need none
        self.after = (after,) if isinstance(after, str) else tuple(after or ())
        # A step of the memory route (MEMORY) that measures a moment it isn't named after (memory_window's label): the
        # moment tools/mod_memory.py --measured looks for in the run (None: the step's own name)
        self.moment = moment
        self.run = run  # A generator function (runner) -> each yield is one frame
        self.critical = critical  # Its failure ends the run (nothing after it can work)
        # A known issue of the emulator's, not the game's (its high-level RSP, say): the step isn't run, and the report
        # lists it as skipped with this reason, which says what the issue is and where it was seen. Never a step taken
        # out or a failure caught in silence
        self.skip = skip
        # The same, for an issue of the rendered pass's video plugin alone (Rice's): skipped only with --render, its
        # reason saying what and where it was seen; headless the step runs
        self.skip_render = skip_render
        # The other games whose pieces it needs filled in the ROM played ("oot", "sm64": docs/how-it-works.md, "Pieces
        # of other games: the fill"), or needs absent (`without`: the hollow ROM's case). Read from the ROM file itself
        # (Runner.fill): without them the step is a named skip saying which ROM, and which secret, the run lacked
        self.needs = tuple(needs)
        self.without = tuple(without)


# The other games a step may need the pieces of (Step's needs and without): each one's name, and the secret whose ROM
# CI fills them from (docs/github-build.md, "The secrets")
FILL_GAMES = {"oot": ("Ocarina of Time", "OOT_ROM_URL"), "sm64": ("Super Mario 64", "SM64_ROM_URL")}


def binang(radians):
    return int(round(radians * 0x8000 / math.pi)) & 0xFFFF


def radians(ang):
    return (ang & 0xFFFF) * math.pi / 0x8000


def hexs(v):
    return None if v is None else f"0x{v:X}"


# ---------------------------------------------------------------------------------------------------------------------
# The runner


def waits(helper):
    """A runner's helper that waits (a generator: a step runs it with `yield from`). Each one made is kept until it has
    started: a step that calls one without `yield from` only makes it, and would pass without doing or checking
    anything, so the runner fails it as the harness's own mistake"""
    @functools.wraps(helper)
    def made(self, *args, **kwargs):
        gen = helper(self, *args, **kwargs)
        self.made.append(gen)
        return gen
    return made


SOUND_FRAMES_MIN = 600  # A route shorter than this (a run cut short) isn't failed for its silence
# The most frames in play a body's voice font may be out of the audio heap in a row (sequence 0 loads it again within a
# few frames of a heap reset; out longer, the body's lines are silent: a fanfare's pop took it until phase 9's join)
BODY_FONT_OUT_MAX = 300
SOUND_BAND_SAMPLES = 65536  # The most samples a band reading takes (the plugin keeps that many: about 2 s)
SOUND_HEARD_FRAMES = 36  # A watched sound's window from its start (listen_from): under the ring's 2 s at 20 a second


def sound_level():
    """An empty tally of the audio plugin's numbers (pull_sound adds to it)"""
    return {"samples": 0, "squares": 0.0, "peak": 0, "crossings": 0, "rate": 0}


def add_sound(level, stats):
    level["samples"] += stats["samples"]
    level["squares"] += stats["rms"] ** 2 * stats["samples"]
    level["crossings"] += stats["crossings"]
    level["peak"] = max(level["peak"], stats["peak"])
    level["rate"] = stats["rate"] or level["rate"]


def sound_numbers(level):
    """A tally's rms and peak (16-bit samples: 0 to 32768)"""
    n = level["samples"]
    return {"rms": round(math.sqrt(level["squares"] / n), 1) if n else 0.0, "peak": level["peak"]}


def goertzel(samples, rate, freq):
    """The energy of one frequency in a run of samples (Goertzel's filter), as an rms in the samples' own units"""
    n = len(samples)
    if not n or not rate:
        return 0.0
    w = 2 * math.pi * freq / rate
    c = 2 * math.cos(w)
    s1 = s2 = 0.0
    for x in samples:
        s1, s2 = x + c * s1 - s2, s1
    power = s1 * s1 + s2 * s2 - c * s1 * s2
    return math.sqrt(max(power, 0.0)) * math.sqrt(2) / n


class Runner:
    def __init__(self, emu, game, steps, route, args):
        self.emu = emu
        self.g = game
        self.steps = steps
        self.route = route
        self.args = args
        self.frame = 0
        self.lock = threading.Lock()
        self.lock_wait = LOCK_WAIT
        self.result = None
        self.failure = None
        self.step_results = []
        self.checkpoints = []
        self.timeline = []
        self.notes = {}
        self.memory = {"arena_free_min": None, "arena_largest_min": None, "arena_nodes_max": 0, "objects_free_min": None,
                       "actors_max": 0, "system_heap_free_min": None}
        self.watch_last = {}
        self.kept = {}  # What a step keeps up every frame, by name (keep)
        self.sounds_on = {}  # (bank, slot, sfxId): the frame it was first seen playing (watch_stuck_sounds)
        self.sounds_left_on = {}  # NA_SE_* name: (frames playing, where it was found left on)
        self.sound_scene = None
        self.music_heard = []  # The main music's ids the step has heard, each change in order (watch_music)
        self.music_last = None
        self.sound_since = sound_level()  # What the game played since the last checkpoint (pull_sound)
        self.sound_route = sound_level()  # And over the whole route: never silent (finish)
        self.sound_windows = []  # The windows a step listens over (heard)
        self.listening = {}  # A watched sound's name: (its window, the frame it began) (listen_from)
        self.sounds_heard = {}  # A watched sound's name: what was heard from its start (follow_listening)
        self.buttons, self.stick = 0, (0, 0)
        self.released = (None, 0)  # (The frame buttons were last let go in, and those buttons: press)
        self.step_index = -1
        self.gen = None
        self.made = []  # The helpers' generators made since the step last ran (waits)
        self.tightest = None  # The step's wait that used the most of its budget (budget)
        self.later = None  # The step's failure kept for its end (fail_later)
        self.step_start = None
        self.frames_still = 0
        self.last_state = (None, None, None)
        # The frame callbacks deferred (frame_phase "update": the game inside its frame's update), over the route, in
        # the step that's on, and in a row (the longest kept); and those read while its picture was still being drawn
        # (frame_phase "draw": its update done)
        self.deferred = self.deferred_step = self.deferred_run = self.deferred_run_max = 0
        self.read_mid_draw = 0
        # The reads deferred right before this one (0 but after a deferral): a game frame went by unread, so a step that
        # must answer the game in its very next frame (the tree's World raised as the roll meets it) knows it missed it
        self.after_deferred = 0
        self.dark_run = 0
        self.screens = 0
        self.camera_seen = []  # The active camera at the last game frames (watch_camera)
        self.camera_frame = None
        self.camera_flickers = 0
        self.camera_failed = None  # The step the camera's flicker last failed (once a step)
        self.started = time.monotonic()
        self.frames_dir = Path(args.out) / "frames" if getattr(args, "frames", False) else None
        self.view = None  # A look's view held: (eye, at) (hold_view: --frames only), or None
        self.view_kept = False  # The view written last frame (keep_view gives it back to the camera after)
        self.screen_lags = []  # The rendered pass's picture against the game's frame (watch_screen_lag)
        self.lag_window = None
        self.traces = {}  # label -> [[first key, last key, values], ...]: a trace, run-length (tracing)
        self.traces_on = {}  # label -> (key, values): the traces being taken now
        self.trace_step = getattr(args, "trace", None)  # --trace: the step traced whole
        # What the ROM file played holds of the fill (mm.fill_state: its pieces, filled or hollow, and its marks), for
        # the steps that need a game's pieces or their absence (Step's needs and without)
        self.fill = mm.fill_state(getattr(args, "rom", None))
        self.limits_into = None  # The memory route's moment being sampled: the engine's limits kept for it too
        self.floors = ROUTE_FLOORS.get(route, FLOORS)  # (What fails the run at its end: the sweep's are its own)
        # A step that hides the actors' heap's free blocks on purpose (mm.Game.arena_hide: a moment with no room in it)
        # sets this while they're hidden, and the heap's lows aren't taken then (its walk still is, for a corrupt heap):
        # the route's floors are the game's own lows, never the step's
        self.heap_hidden = False
        self.body_font_out_since = None  # (frame, place) the body's voice font went out of the audio heap, in play
        self.ceilings = ROUTE_CEILINGS.get(route, mod_memory.CEILINGS)

    # -------------------------------------------------------------------------------------------------------------
    # Input: the helpers steps use (generators: each yield is a frame)

    def pad(self, *buttons, x=0, y=0):
        value = 0
        for b in buttons:
            value |= emulib.BTN[b]
        if (value, (x, y)) != (self.buttons, self.stick):
            if self.buttons & ~value:
                self.released = (self.frame, self.buttons & ~value)
            self.buttons, self.stick = value, (x, y)
            self.emu.set_pad(value, x, y)

    @waits
    def press(self, *buttons, hold=PRESS_FRAMES, gap=PRESS_FRAMES):
        value = 0
        for b in buttons:
            value |= emulib.BTN[b]
        if self.released[0] == self.frame and self.released[1] & value:
            # (Let go in this same frame by the press before, with no gap: held again now, the game would never see it
            # let go, and the two presses would be one. A frame let go first: a press whose wait was over at the first
            # frame after it, as one that came in a deferred read's game frame can be)
            yield
        self.pad(*buttons)
        for _ in range(hold):
            yield
        self.pad()
        for _ in range(gap):
            yield

    @waits
    def fire_bow(self, button, what):
        """The bow on C `button` fired as a player does: held until the game's arrow is nocked (Game.nocked_arrow) and
        the string drawn (it's held there ten game frames), then let go (the bow fires when its button is let go:
        z_player.c), and its flight waited for (the arrow off the string). Returns the arrow's params (its ARROW_TYPE_*:
        a light arrow needs its magic, or it's a plain one). The only way a step fires the bow: never its C button held
        by hand (route_checks' test_bow_fired)"""
        g = self.g
        self.pad(button)
        yield from self.wait(lambda: g.nocked_arrow() is not None, 60, f"{what}: an arrow nocked",
                             seen=self.describe)
        yield from self.steady(lambda: g.nocked_arrow() is not None, 10, 60, f"{what}: the string drawn")
        arrow = g.nocked_arrow()
        params = arrow[1] if arrow else None
        self.pad()
        yield from self.wait(lambda: g.nocked_arrow() is None, 20, f"{what}: the arrow loosed")
        self.event(f"{what}: loosed (ARROW_TYPE {params})")
        return params

    @waits
    def lower_bow(self, what):
        """After fire_bow: the bow lowered (B) until Link aims nothing (Game.aiming), so a walk after isn't eaten by his
        aim"""
        g = self.g
        yield from self.press_until("B", lambda: not g.aiming(), f"{what}: the bow lowered", tries=4, wait=20,
                                    seen=self.describe)

    @waits
    def idle(self, frames):
        self.pad()
        for _ in range(frames):
            yield

    def budget(self, what, used, allowed):
        """A wait's budget, used: the step's tightest (the most of its frames any of its waits used) is kept for its
        report ('tightest'), so a step that passes with little to spare shows before it fails"""
        if allowed <= 0:
            return
        if self.tightest is None or used * self.tightest["allowed"] > self.tightest["used"] * allowed:
            self.tightest = {"what": what, "used": used, "allowed": allowed}

    @waits
    def wait(self, cond, frames, what, kind="timeout", seen=None):
        for i in range(frames):
            if cond():
                self.budget(what, i, frames)
                return
            yield
        self.budget(what, frames, frames)
        raise Fail(kind, f"{what}: not in {frames} frames" + (f" (instead: {seen()})" if seen else ""))

    @waits
    def steady(self, read, still, frames, what, kind="timeout", seen=None):
        """Waits for `read()` (a reading of the game's own state) to give the same value `still` game frames running
        (the game state's frame count moving on: emulator callbacks in one game frame are one), within `frames`
        callbacks, its budget reported; returns the value it settled on. For a read that's ready when it stops
        changing (the light once its blend is done, the solid pieces once each is attached or refused), never a count
        of frames alone"""
        g = self.g
        last, value, held = g.frames(), read(), 0
        for i in range(frames):
            now = g.frames()
            if now != last:
                last = now
                got = read()
                held = held + 1 if got == value else 0
                value = got
                if held >= still:
                    self.budget(what, i, frames)
                    return value
            yield
        self.budget(what, frames, frames)
        raise Fail(kind, f"{what}: not steady for {still} game frames in {frames} frames" +
                   (f" (instead: {seen()})" if seen else ""))

    @waits
    def press_until(self, button, cond, what, tries=8, wait=60, seen=None):
        """Presses `button` until `cond` holds, waiting `wait` frames after each press"""
        start, allowed = self.frame, tries * (2 * PRESS_FRAMES + wait)
        for _ in range(tries):
            if cond():
                self.budget(what, self.frame - start, allowed)
                return
            yield from self.press(button)
            for _ in range(wait):
                if cond():
                    self.budget(what, self.frame - start, allowed)
                    return
                yield
        self.budget(what, allowed, allowed)
        raise Fail("timeout", f"{what}: {button} pressed {tries} times, and it didn't happen" +
                   (f" (instead: {seen()})" if seen else ""))

    @waits
    def expect_music(self, name, frames, what=None):
        """Waits for the main music to be `name` (an NA_BGM_ name of mm.MUSIC: mm.Game.main_music_id's), failing as
        'music'"""
        want = L[name]
        yield from self.wait(lambda: self.g.main_music_id() == want, frames, what or f"the main music {name}",
                             kind="music", seen=lambda: mm.music_name(self.g.main_music_id()))

    @waits
    def settle(self, frames, what, until=None, need=20):
        """Waits until Link is free for `need` frames in a row (and `until` holds), closing text boxes (B, now and then
        A for a choice) and the pause menu on the way. The scene's title card isn't one: it's waited out with nothing
        pressed (Link can act while it's up, so a press would go into play)"""
        free = 0
        presses = 0
        g = self.g
        for i in range(frames):
            if g.kind() == "play" and g.player():
                if g.paused():
                    yield from self.press("B")
                    free = 0
                    continue
                if g.text_box():
                    presses += 1
                    yield from self.press("A" if presses % 5 == 0 else "B")
                    free = 0
                    continue
            free = free + 1 if g.free() else 0
            if free >= need and (until is None or until()):
                self.pad()
                self.budget(what, i, frames)
                return presses
            yield
        self.pad()
        self.budget(what, frames, frames)
        raise Fail("timeout", f"{what}: not in {frames} frames (instead: {self.describe()})")

    @waits
    def walk_to(self, x, z, tol, frames, what, slow=120, until=None):
        """Steers the stick from Link's place and the camera's yaw (Player's own sum: the camera's input yaw plus the
        stick's angle, atan2(-x, y)) until he's within `tol` of (x, z), or `until()` holds first: the game's own
        condition for what the walk is for (a door offered: Game.door_offered), never a distance of the route's own
        where the game has one"""
        g = self.g
        best, stall = None, 0
        for i in range(frames):
            if g.kind() != "play" or not g.player():
                self.pad()
                yield
                continue
            if g.text_box():  # (not the title card: Link walks on under it)
                self.pad()
                yield from self.press("B")
                continue
            px, py, pz = g.link_pos()
            dx, dz = x - px, z - pz
            d = math.hypot(dx, dz)
            if d <= tol or (until is not None and until()):
                self.pad()
                self.budget(what, i, frames)
                return d
            rel = math.atan2(dx, dz) - radians(g.camera_yaw())
            # The full stick far off, less up close, but never so little that Link stops: under a rel magnitude of
            # 20 the game gives him no speed at all (emu.stick_toward, emu.WALK_NONE_UNDER), and 28 is about a
            # unit a frame: (1 - cos(8 * 450))^2 * 30 + 7, times 0.14
            want = emulib.STICK_REL_MAX if d > slow else max(WALK_SLOWEST, emulib.STICK_REL_MAX * d / slow)
            sx, sy = emulib.stick_toward(rel, want)
            self.pad(x=sx, y=sy)
            if best is None or d < best - 0.5:
                best, stall = d, 0
            else:
                stall += 1
            if stall > 80:
                self.pad()
                raise Fail("place", f"{what}: Link stopped getting closer to ({x:.0f}, {z:.0f}), {d:.0f} units away "
                           f"at ({px:.0f}, {py:.0f}, {pz:.0f})" + (" before what the walk waits for" if until else ""))
            yield
        self.pad()
        self.budget(what, frames, frames)
        raise Fail("timeout", f"{what}: Link not within {tol} of ({x:.0f}, {z:.0f}) in {frames} frames "
                   f"(at {self.describe()})")

    @waits
    def warp(self, entrance, scene, label, frames=1200, recovery=False, setup=None):
        """The game's own transition to an entrance (written as a door would), then the scene waited for. Link not
        free before it (held, a cutscene, a text box that won't close) fails the step once it's over, unless the warp
        is a `recovery` from an earlier failure (out of where that left him: only noted). `setup()`, if given, writes
        what the scene coming should read as it starts (the clock, a story's stage, a flag): once the transition is
        under way, so the scene going can't act on it (its clock's actor, the kit's encounters and its side cutscenes
        all wait for no transition, and the march's Giants for no scene being left), and before the scene coming
        begins"""
        g = self.g
        try:
            yield from self.settle(400, f"Link free before the warp to {label}")
        except Fail as e:
            self.note(f"{label}: warped without Link settled first")
            if not recovery:
                self.fail_later(Fail("place", f"Link wasn't free before the warp to {label}: {e.message}"))
        yield from self.wait(lambda: g.kind() == "play" and g.transition() == (0, L["TRANS_MODE_OFF"]), 600,
                             f"no transition under way before the warp to {label}", seen=self.describe)
        g.warp(entrance)
        self.event(f"warp to {label} (entrance 0x{entrance:04X})")
        if setup is not None:
            started = g.frames()
            for _ in range(120):
                yield
                trans = g.transition()
                if trans is None or (g.frames() or 0) < started:
                    self.note(f"{label}: set up only as the scene began")  # (the transition was never seen under way)
                    break
                if trans[1] != L["TRANS_MODE_OFF"]:
                    break
            setup()
        yield from self.wait(lambda: g.kind() == "play" and g.scene() == scene and g.player() is not None and
                             g.transition() == (0, L["TRANS_MODE_OFF"]), frames,
                             f"{label} (scene 0x{scene:02X}) after a warp to entrance 0x{entrance:04X}", kind="place",
                             seen=self.describe)

    @waits
    def arrive(self, label, settle_frames=900):
        """A place reached: settled, then measured. Link never free there (held, a cutscene that doesn't end: the game
        still draws, so no watchdog sees it) fails the step once it's over, the place measured all the same"""
        try:
            presses = yield from self.settle(settle_frames, f"Link free in {label}")
            self.note(f"{label}: settled", True)
            if presses:
                self.note(f"{label}: text boxes closed", presses)
        except Fail as e:
            self.note(f"{label}: settled", False)
            self.event(f"{label}: didn't settle ({e.message})")
            self.fail_later(Fail("place", f"Link never free in {label}: {e.message}"))
        self.checkpoint(label)
        self.pieces_attached(label)

    def pieces_attached(self, label):
        """(solid-budget-measured) Every solid piece of the kit's in the scene, once it's settled, has its slot in the
        scene's solid budget: one without (bgId -1) waits for room that never came, and fails the step as place with
        the budget's numbers (a piece refused is gone: the refusal's own step counts those)"""
        g = self.g
        if g.kind() != "play" or not hasattr(g, "solid_pieces"):
            return
        pieces = g.solid_pieces()
        if not pieces:
            return
        loose = [a for a, bg in pieces if bg == mm.s32(L["BGACTOR_NEG_ONE"])]
        self.note(f"{label}: solid pieces attached", f"{len(pieces) - len(loose)} of {len(pieces)}")
        if loose:
            self.fail_later(Fail("place", f"{label}: {len(loose)} of the {len(pieces)} solid pieces here have no slot in "
                                          f"the scene's solid budget once it's settled (bgId -1 at "
                                          f"{', '.join(f'0x{a:08X}' for a in loose)}); the budget: {g.dyna()}"))

    def fail_later(self, e):
        """The step fails with `e` when it ends (the first such), but goes on: what it measures after is still kept"""
        if self.later is None:
            self.later = e

    # -------------------------------------------------------------------------------------------------------------
    # What's seen

    def note(self, key, value=True):
        self.notes.setdefault(self.current_step(), {})[key] = value

    def current_step(self):
        return self.steps[self.step_index].name if 0 <= self.step_index < len(self.steps) else "(none)"

    def event(self, text):
        if len(self.timeline) < TIMELINE_MAX:
            self.timeline.append([self.frame, text])
        if self.args.verbose:
            print(f"[{self.frame:6d}] {text}", flush=True)

    def describe(self):
        """What the game is doing now, in numbers"""
        g = self.g
        try:
            kind, addr = g.state()
            if kind is None:
                return "between game states"
            if kind == "file select":
                return (f"file select: menu {g.fs('menuMode')}, config {hexs(g.fs('configMode'))}, select "
                        f"{g.fs('selectMode')}, button {g.fs('buttonIndex')}, keyboard ({g.fs('kbdX')}, "
                        f"{g.fs('kbdY')}), letters {g.fs('newFileNameCharCount')}, file 1 "
                        f"{'saved' if g.fs_occupied(0) else 'empty'}")
            if kind != "play":
                return f"{kind} (frame {g.frames()})"
            pos = g.link_pos()
            where = f"({pos[0]:.0f}, {pos[1]:.0f}, {pos[2]:.0f})" if pos else "no Link"
            trig, mode = g.transition()
            return (f"play: scene 0x{g.scene():02X}, room {g.room()}, Link {where}, held {g.link_held()}, text "
                    f"{g.msg_mode()} (0x{g.text_id():04X}), transition {trig}/{mode}, cutscene {g.cutscene()}, "
                    f"paused {int(g.paused())}, game mode {g.game_mode()}")
        except Exception as e:  # noqa: BLE001
            return f"(unreadable: {e})"

    def watch(self):
        """The timeline: each change of game state, scene, room, file select menu, text box and transition"""
        g = self.g
        kind, addr = g.state()
        now = {"state": kind}
        if kind == "play":
            trans = g.transition()
            now.update(scene=g.scene(), room=g.room(), text=g.text_box(), card=g.title_card(),
                       transition=bool(trans and trans[0]), held=g.link_held() not in (None, 0))
        elif kind == "file select":
            now.update(menu=(g.fs("menuMode"), g.fs("configMode"), g.fs("selectMode")))
        for key, value in now.items():
            if self.watch_last.get(key, "unset") != value:
                if key == "scene" and value is not None:
                    self.event(f"scene 0x{value:02X}")
                elif key == "text" and value:
                    self.event(f"text box 0x{g.text_id():04X}")
                elif key == "card" and value:
                    self.event(f"title card 0x{g.text_id():04X}")
                elif key == "menu":
                    self.event(f"file select menu {value[0]}, config 0x{value[1]:02X}, select {value[2]}")
                elif key in ("state", "room", "transition", "held"):
                    self.event(f"{key}: {value}")
                self.watch_last[key] = value
        for key in [k for k in self.watch_last if k not in now]:
            del self.watch_last[key]
        self.watch_frame_count()

    def watch_frame_count(self):
        """The game's own frame count standing still while frames are still drawn: a hang of its own (every frame
        callback, a deferred read's too: a game stuck inside a frame it never finishes is caught here)"""
        g = self.g
        kind, addr = g.state()
        frames = g.frames() if kind else None
        if kind and (kind, addr) == self.last_state[:2] and frames == self.last_state[2]:
            self.frames_still += 1
            if self.frames_still > 1200:
                raise Fail("hang", f"the game's frame count stood at {frames} for {self.frames_still} frames drawn "
                           f"({self.describe()})")
        else:
            self.frames_still = 0
        self.last_state = (kind, addr, frames)

    def watch_camera(self):
        """The active camera, once a game frame (its own frame count: the emulator's frames come faster): flickering
        between two places (or two tilts, or two cameras) frame after frame fails the step, with the numbers"""
        g = self.g
        if g.kind() != "play":
            self.camera_seen, self.camera_flickers = [], 0
            return
        frame = g.frames()
        if frame == self.camera_frame:
            return
        self.camera_frame = frame
        cam = g.camera()
        if cam is None:
            self.camera_seen, self.camera_flickers = [], 0
            return
        seen = self.camera_seen = (self.camera_seen + [cam])[-3:]
        if len(seen) < 3:
            return
        a, b, c = seen
        if camera_moved(a, b, 1.0) and camera_moved(b, c, 1.0) and not camera_moved(a, c, 0.5):
            self.camera_flickers += 1
        else:
            self.camera_flickers = 0
        if self.camera_flickers >= CAMERA_FLICKERS and self.camera_failed != self.step_index and self.gen is not None:
            self.camera_failed = self.step_index
            numbers = {"flickers": self.camera_flickers, "cameras": [a["id"], b["id"]],
                       "eyes": [[round(v) for v in a["eye"]], [round(v) for v in b["eye"]]],
                       "ats": [[round(v) for v in a["at"]], [round(v) for v in b["at"]]],
                       "rolls_deg": [round(a["roll"] * 180 / 0x8000, 1), round(b["roll"] * 180 / 0x8000, 1)]}
            self.event(f"the camera flickers: {numbers}")
            self.fail_later(Fail("camera", f"the camera jumped back and forth {self.camera_flickers} game frames in a "
                                           f"row: camera {a['id']} / {b['id']}, eye {numbers['eyes'][0]} / "
                                           f"{numbers['eyes'][1]}, looking at {numbers['ats'][0]} / "
                                           f"{numbers['ats'][1]}, tilted {numbers['rolls_deg'][0]} / "
                                           f"{numbers['rolls_deg'][1]} degrees ({self.describe()})", numbers))

    def keep(self, name, fn=None):
        """`fn()` called every frame from now, before the step moves on, until it's kept no longer (`fn` None) or the
        next step starts: a write of the game's state a step keeps up where the game would otherwise run it out before
        the step can act (a placed bomb's fuse, through a warp and the settle after it: set_bomb_fuse). Never a wait:
        what the step waits on is still the game's own state"""
        if fn is None:
            self.kept.pop(name, None)
        else:
            self.kept[name] = fn

    def keep_up(self):
        for fn in list(self.kept.values()):
            fn()

    def watch_sounds(self):
        """Sound effects a step listens for (self.sound_watch: {id: name}), each seen playing kept with where sequence 0
        plays it (self.sounds_seen): a sound is over in a second or two, so it's looked for every frame"""
        for sfx_id, name in getattr(self, "sound_watch", {}).items():
            if name not in self.sounds_seen:
                seen = self.g.sfx_playing(sfx_id)
                if seen is not None and seen["pc"] is not None:
                    self.sounds_seen[name] = dict(seen, frame=self.frame)
                    self.event(f"sound {name} playing, sequence 0's channel {seen['channel']}")
                    self.listen_from(name)

    def listen_from(self, name):
        """A watched sound seen starting: what the game plays from now, over SOUND_HEARD_FRAMES (follow_listening),
        kept in self.sounds_heard[name] (its level, and its notes' energy, SOUND_NOTES); nothing with no audio plugin"""
        if self.pull_sound() is None:
            return
        level = sound_level()
        self.sound_windows.append(level)
        self.listening[name] = (level, self.frame)

    def follow_listening(self):
        """Every frame: each window listen_from opened, closed once it's SOUND_HEARD_FRAMES long"""
        if not self.listening:
            return
        self.pull_sound()
        for name, (level, start) in list(self.listening.items()):
            if self.frame - start >= SOUND_HEARD_FRAMES:
                self.sound_windows.remove(level)
                del self.listening[name]
                out = dict(sound_numbers(level), samples=level["samples"], frames=self.frame - start)
                if SOUND_NOTES.get(name):
                    out.update(self.bands(level["samples"], SOUND_NOTES[name]))
                self.sounds_heard[name] = out

    def watch_music(self):
        """Every frame: the main music's id (mm.Game.main_music_id), each change kept in order for the step (its
        "music heard" note: the music it began with, the last step's, isn't one), checked at its end against
        MUSIC_EXPECTED"""
        try:
            seq = self.g.main_music_id()
        except KeyError:  # (a build without gActiveSeqs: never the game's)
            return
        if seq != self.music_last:
            self.music_heard.append(seq)
            self.music_last = seq

    def check_music(self, step):
        """The music a step's line of MUSIC_EXPECTED wants heard, in order (a name, or "!name": not heard after the one
        before it), against what the step heard: the first missing one, or None"""
        want = MUSIC_EXPECTED.get(step.name)
        heard = [mm.music_name(seq) for seq in self.music_heard]
        self.note("music heard", heard)
        if not want:
            return None
        at = 0
        for name in want:
            if name.startswith("!"):
                if name[1:] in heard[at:]:
                    return f"{name[1:]} heard after {heard[at - 1] if at else 'the step began'} (heard: {heard})"
                continue
            if name not in heard[at:]:
                return f"{name} not heard" + (f" after {heard[at - 1]}" if at else "") + f" (heard: {heard})"
            at = heard.index(name, at) + 1
        return None

    def follow_sounds(self):
        """Every frame: each flagged sound the watch follows still playing in its entry, unbroken, or forgotten"""
        if self.sounds_on:
            self.sounds_on = {key: first for key, first in self.sounds_on.items()
                              if self.g.sfx_entry_playing(key[0], key[1]) == key[2]}

    def watch_stuck_sounds(self):
        """Sound effects left on (STUCK_SOUND_FRAMES): each a note and an event, once a name (a baseline: which of the
        mod's sites play a looping sound once; tools/check_kit_calls.py's static rule names the suspects)"""
        g = self.g
        if g.elf.find("gSfxBanks") is None or g.kind() != "play":
            self.sounds_on = {}
            return
        scene = g.scene()
        if scene != self.sound_scene:
            self.sounds_on, self.sound_scene = {}, scene
        now = {}
        if not hasattr(self, "sfx_name_of"):
            sys.path.insert(1, str(mm.MOD / "tools"))
            import check_sfx  # (the decomp's sequence 0, read once: which sounds loop forever)
            self.sfx_name_of = mm.sfx_names()
            looping = check_sfx.looping_sfx(mm.MOD / "decomp")
            self.sfx_looping = {i for i, name in self.sfx_name_of.items() if name in looping}
        for bank, slot, sfx, pos, channel in g.sfx_entries():
            if not sfx & L["SFX_FLAG_MASK"] or sfx not in self.sfx_looping:
                continue
            key = (bank, slot, sfx)
            now[key] = self.sounds_on.get(key, self.frame)
            if self.frame - now[key] > STUCK_SOUND_FRAMES:
                name = self.sfx_name_of.get(sfx, f"0x{sfx:04X}")
                if name not in self.sounds_left_on:
                    default = g.elf.find("gSfxDefaultPos")
                    at = "gSfxDefaultPos" if default is not None and pos == default[0] else f"0x{pos:08X}"
                    self.sounds_left_on[name] = {"frames": self.frame - now[key], "at": self.place(), "pos": at}
                    self.note(f"sound left on: {name}", f"{self.frame - now[key]} frames, its position {at}")
                    self.event(f"sound {name} left on: playing {self.frame - now[key]} frames (its position {at})")
                    if name not in STUCK_SOUND_EXCEPTIONS:
                        self.fail_later(Fail("sound", f"{name} left on: it loops until it's stopped and has played "
                                                      f"{self.frame - now[key]} frames unbroken (its position {at}, "
                                                      f"{self.place()}): play it with - SFX_FLAG every frame it's "
                                                      "wanted, or AudioSfx_StopById it at its cue's end"))
        self.sounds_on = now

    def high(self, key, value, low=False):
        """The engine's limits (engine-limits-high-water): the most of `key` (the least, `low`) kept over the route,
        with where it was (`key`_at), and for the memory route's moment being sampled (limits_into)"""
        if value is None:
            return
        for into in (self.memory, self.limits_into):
            if into is not None and (into.get(key) is None or (value < into[key] if low else value > into[key])):
                into[key] = value
                if into is self.memory:
                    into[key + "_at"] = self.place()

    def watch_limits(self):
        """Every frame in play: the five display lists' fill at the frame's end (Game.gfx: a frame whose picture is
        still being drawn is skipped and counted; one inside its update never comes here, deferred by on_frame) and the
        colliders set this frame, their highs kept (the soft sprites and the solid budget are read at each look at the
        heaps: sample_memory)"""
        g = self.g
        if g.kind() != "play" or not hasattr(g, "gfx"):
            return
        lists = g.gfx()
        mem = self.memory
        mem["gfx_reads"] = mem.get("gfx_reads", 0) + 1
        if lists is None:
            mem["gfx_reads_skipped"] = mem.get("gfx_reads_skipped", 0) + 1
        else:
            for name, (size, used) in lists.items():
                mem[f"gfx_{name}_size"] = size
                self.high(f"gfx_{name}_used_max", used)
                self.high(f"gfx_{name}_free_min", size - used, low=True)
        cols = g.colliders()
        if cols is not None:
            for key, value in zip(("colliders_at_max", "colliders_ac_max", "colliders_oc_max"), cols):
                self.high(key, value)

    def sample_limits(self):
        """At each look at the heaps in play: the soft sprites in use and the scene's solid budget (Game.dyna), their
        highs kept"""
        g = self.g
        if g.kind() != "play" or not hasattr(g, "effects"):
            return None
        effects, dyna = g.effects(), g.dyna()
        if effects is not None:
            self.memory["effects_size"] = effects[1]
            self.high("effects_max", effects[0])
        if dyna is not None:
            for key in ("slots", "polys", "verts"):
                self.high(f"dyna_{key}_max", dyna[key])
            self.memory["dyna_polys_list"], self.memory["dyna_verts_list"] = dyna["polys_max"], dyna["verts_max"]
        return dyna

    def memory_now(self):
        g = self.g
        out = {}
        if g.elf.find("sZeldaArena") is None:  # (the self-test's program has no heaps)
            return out
        if g.kind() == "play":
            arena = g.arena("sZeldaArena")
            out["arena"] = {k: arena[k] for k in ("free", "largest", "used", "nodes")}
            if not arena["ok"]:
                out["arena"]["problem"] = arena["why"]
            out["objects"] = g.objects()
            out["actors"] = g.actor_count()
        heap = g.arena("malloc_arena")
        out["system_heap"] = {k: heap[k] for k in ("free", "largest", "used", "nodes")}
        if not heap["ok"] and heap["set_up"]:  # (a node without its magic, or a loop; not a heap not set up yet)
            out["system_heap"]["problem"] = heap["why"]
        if g.elf.find("gAudioCtx") is not None:
            out["audio"] = g.audio()
        return out

    def sample_memory(self):
        mem = self.memory_now()
        lo = self.memory

        def low(key, value):
            if value is not None and (lo[key] is None or value < lo[key]):
                lo[key] = value
                lo[key + "_at"] = self.place()

        if "arena" in mem:
            a = mem["arena"]
            if a.get("problem"):
                raise Fail("memory", f"the actors' heap: {a['problem']} ({self.describe()})")
            if not self.heap_hidden:
                low("arena_free_min", a["free"])
                low("arena_largest_min", a["largest"])
            lo["arena_nodes_max"] = max(lo["arena_nodes_max"], a["nodes"])
            low("objects_free_min", mem["objects"]["free"])
            lo["actors_max"] = max(lo["actors_max"], mem["actors"] or 0)
        if "system_heap" in mem:
            h = mem["system_heap"]
            if h.get("problem"):
                raise Fail("memory", f"the system heap (malloc_arena: the game state, its arena, the game state "
                                     f"overlays): {h['problem']} ({self.describe()})")
            low("system_heap_free_min", h["free"])
        if "audio" in mem:
            self.sample_audio(mem["audio"])
        dyna = self.sample_limits()
        if dyna is not None:
            mem["dyna"] = dyna
        return mem

    def sample_audio(self, audio):
        """The audio heap's lowest numbers on the route (6.8): its misc pool's room past the sample DMA buffers, the
        permanent pool's (the mod's soundfont's), the DMA buffers it got; and the temporary sample cache, which must
        have fitted once the game is in play (it's set up before the DMA buffers, which take what's left). Not while
        the heap is being reset (a door into a scene of another audio spec): its numbers are then half made"""
        if audio.get("resetting"):
            return
        lo = self.memory
        for key, value in (("audio_misc_free_min", audio["misc_free"]),
                           ("audio_permanent_free_min", audio["permanent_free"]),
                           ("audio_sample_dmas_min", audio["sample_dmas"])):
            if audio["notes"] and (lo.get(key) is None or value < lo[key]):
                lo[key] = value
                lo[key + "_at"] = self.place()
        lo["audio_permanent_used"] = max(lo.get("audio_permanent_used", 0), audio.get("permanent_used", 1))
        lo["audio_mod_font"] = audio["mod_font"]
        lo["audio_body_font"] = audio.get("body_font")
        # Its longest stretch out in play (BODY_FONT_OUT_MAX), and where it began
        if audio["notes"] and audio.get("body_font") is False and self.g.kind() == "play":
            if self.body_font_out_since is None:
                self.body_font_out_since = (self.frame, self.place())
            out = self.frame - self.body_font_out_since[0]
            if out > lo.get("audio_body_font_out_most", 0):
                lo["audio_body_font_out_most"] = out
                lo["audio_body_font_out_most_at"] = self.body_font_out_since[1]
        else:
            self.body_font_out_since = None
        lo["audio_notes"] = audio["notes"]
        # And by audio spec (the heap's split: a scene's row of gAudioSpecs, 0xA in file select and the pause menu)
        if audio["notes"] and audio.get("spec") is not None:
            row = lo.setdefault("audio_by_spec", {}).setdefault(str(audio["spec"]), {})
            for key, value in (("misc_free_min", audio["misc_free"]), ("sample_dmas_min", audio["sample_dmas"])):
                if row.get(key) is None or value < row[key]:
                    row[key] = value
            row["notes"] = audio["notes"]
        if self.g.kind() == "play" and audio["notes"] and not audio["temp_sample_cache"]:
            raise Fail("memory", "the audio heap's temporary sample cache didn't fit (its pool is 0 bytes): the "
                                 f"audio heap is short ({self.describe()})")

    def place(self):
        """Where a number was read: the step, and in play the scene and room; "being left" while the scene's own
        transition out is under way (its trigger TRANS_TRIGGER_START: it keeps updating its actors through its fade-out,
        z_play.c's Play_Update, so a step's warp is still the scene before's for a moment)"""
        g = self.g
        if g.kind() == "play":
            trans = g.transition()
            going = " (being left)" if trans and trans[0] == L["TRANS_TRIGGER_START"] else ""
            return f"{self.current_step()}, scene 0x{g.scene():02X} room {g.room()}{going}, frame {self.frame}"
        return f"{self.current_step()}, {g.kind()}, frame {self.frame}"

    def checkpoint(self, name):
        g = self.g
        mem = self.sample_memory()
        pos = g.link_pos()
        cp = {"name": name, "frame": self.frame, "seconds": round(time.monotonic() - self.started, 1),
              "scene": g.scene(), "room": g.room(), "link": [round(v) for v in pos] if pos else None}
        cp.update(mem)
        shot = self.screen(name)
        if shot is not None:
            cp["screen"] = shot
        if self.pull_sound() is not None:
            cp["sound"] = sound_numbers(self.sound_since)
            self.sound_since = sound_level()
        self.checkpoints.append(cp)
        self.event(f"checkpoint {name}")

    def pull_sound(self):
        """What the game has played since the last pull (the audio plugin's numbers: emu.audio_stats), added to the
        checkpoint's, the route's and each listening window's; None with no audio plugin (the simulation)"""
        read = getattr(self.emu, "audio_stats", None)
        stats = read() if read is not None else None
        if stats is None:
            return None
        for level in [self.sound_since, self.sound_route] + self.sound_windows:
            add_sound(level, stats)
        return stats

    @waits
    def heard(self, frames, freqs=(), samples=None):
        """Listens for `frames` frames (or, with `samples`, until that many have been played, `frames` its budget):
        {"rms", "peak", "samples", "crossings", "rate"} of what the game played over them, and with
        `freqs` (Hz) each one's energy over the window's samples (Goertzel's, of the last ~2 s the plugin keeps), and
        in quarters of the window ("by_quarter": a tune's notes rising in turn); None with no audio plugin. Numbers to
        note: what's in the mix (the scene's music too) decides them"""
        if self.pull_sound() is None:
            for _ in range(frames):
                yield
            return None
        level = sound_level()
        self.sound_windows.append(level)
        try:
            for _ in range(frames):
                yield
                if samples is not None:
                    self.pull_sound()
                    if level["samples"] >= samples:
                        break
            self.pull_sound()
        finally:
            self.sound_windows.remove(level)
        out = dict(sound_numbers(level), samples=level["samples"], crossings=level["crossings"], rate=level["rate"])
        if freqs and level["samples"]:
            out.update(self.bands(min(level["samples"], SOUND_BAND_SAMPLES), freqs))
        return out

    def bands(self, n, freqs):
        """The last n samples the game played (at most SOUND_BAND_SAMPLES): each of `freqs`' energy over them
        ("bands") and over each quarter of them ("by_quarter"), and their rms; {} with no audio plugin"""
        read = getattr(self.emu, "audio_samples", None)
        got = read(min(n, SOUND_BAND_SAMPLES)) if read is not None else None
        if not got or not got[0] or not got[1]:
            return {}
        rate, samples = got
        q = max(len(samples) // 4, 1)
        return {"bands": {f"{f:g}": round(goertzel(samples, rate, f), 1) for f in freqs},
                "by_quarter": [{f"{f:g}": round(goertzel(samples[i * q:(i + 1) * q], rate, f), 1) for f in freqs}
                               for i in range(4)],
                "window_rms": round(math.sqrt(sum(x * x for x in samples) / len(samples)), 1)}

    # -------------------------------------------------------------------------------------------------------------
    # Traces (tools/playtest/compare.py): numbers frame by frame, for a before and after of a move onto the kit

    def trace_values(self):
        """A trace's numbers this frame: the active camera (its id, eye and the point it looks at to 0.1, its fov, its
        tilt), the screen's fill (on, RGBA), the main music (sequence, tempo), the distortion's request (type, timer),
        the quake's first (type, timer, y, x, fov, roll), Link's cutscene action, the text box's message and Link's
        place"""
        g = self.g
        cam = g.camera()
        out = {"camera": None if cam is None else
               [cam["id"]] + [round(v, 1) for v in tuple(cam["eye"]) + tuple(cam["at"])] +
               [round(cam.get("fov", 0.0), 1), cam["roll"]]}
        for name in ("fill", "main_seq", "distortion", "quake"):
            read = getattr(g, name, None)
            try:
                value = read() if read is not None else None
            except KeyError:  # (a symbol the build hasn't)
                value = None
            out[name] = None if value is None else list(value)
        out["cs"] = g.link_held() if g.kind() == "play" else None
        # The text box up (its message, none while it's closed) and where Link is (to a unit)
        out["text"] = g.text_id() if g.kind() == "play" and g.player() and g.text_box() else None
        pos = g.link_pos() if g.kind() == "play" else None
        out["link"] = None if pos is None else [round(v) for v in pos]
        return out

    def game_frames(self):
        """A trace's default key: the game frames since the trace began, counted by the game state's own frame count
        (each new value of it one more: a frame the emulator calls back twice is one, and a new game state's count,
        which starts again, goes on counting), so a change that moves the emulator's frames a little keys alike"""
        seen = {"raw": None, "n": 0}

        def key():
            raw = self.g.frames()
            if raw is None:
                return None
            if raw != seen["raw"]:
                seen["raw"], seen["n"] = raw, seen["n"] + 1
            return seen["n"]
        return key

    @contextlib.contextmanager
    def tracing(self, label, key=None, values=None):
        """Within it, `values()` (trace_values) is kept each game frame under `key()` (game_frames: the game's own
        frames since it began) in report['traces'][label], a value equal to the one before stored once with its first
        and last key: `with r.tracing("prologue"): yield from ...`"""
        self.traces_on[label] = (key or self.game_frames(), values or self.trace_values)
        try:
            yield
        finally:
            self.traces_on.pop(label, None)

    def sample_traces(self):
        for label, (key, values) in list(self.traces_on.items()):
            k = key()
            if k is None:
                continue
            value = json.loads(json.dumps(values()))  # (as the report keeps it: lists, never tuples)
            runs = self.traces.setdefault(label, [])
            if runs and runs[-1][2] == value and k >= runs[-1][1]:
                runs[-1][1] = k
            elif not (runs and runs[-1][1] == k and runs[-1][2] == value):
                runs.append([k, k, value])

    # -------------------------------------------------------------------------------------------------------------
    # The rendered pass: numbers of what's on screen (and the picture itself only with --frames)

    def screen(self, name=None):
        if not self.emu.render:
            return None
        got = self.emu.read_screen()
        if got is None:
            return {"error": "no picture"}
        w, h, rgb = got
        n = w * h
        lum = [(rgb[i] * 299 + rgb[i + 1] * 587 + rgb[i + 2] * 114) // 1000 for i in range(0, n * 3, 3 * 7)]
        mean = sum(lum) / max(1, len(lum))
        dark = sum(1 for v in lum if v < 16) / max(1, len(lum))
        out = {"width": w, "height": h, "mean": round(mean, 1), "dark": round(dark, 3)}
        if name is not None and self.frames_dir is not None:
            self.frames_dir.mkdir(parents=True, exist_ok=True)
            self.screens += 1
            safe = "".join(c if c.isalnum() else "-" for c in name.lower()).strip("-")
            write_png(self.frames_dir / f"{self.screens:02d}-{safe}.png", w, h, rgb)
        return out

    def screen_rect(self, x, y, w, h, colour=None):
        """A region of the rendered pass in the N64's screen (x, y from its top left, 320 by 240, scaled to the
        window's size): {lit: the share at least luminance 64, warm: the share near `colour` (r, g, b), changed: the
        share more than 24 off the last read of the same region}, or None headless (rect_numbers)"""
        if not self.emu.render:
            return None
        got = self.emu.read_screen()
        if got is None:
            return None
        key = (x, y, w, h)
        rects = self.__dict__.setdefault("rects", {})
        out, rects[key] = rect_numbers(*got, x, y, w, h, colour, rects.get(key))
        return out

    def look(self, name):
        """A look at something, for the eye (docs/adding-things.md, "A step in the play test"): with --render the
        screen's numbers noted under "look: <name>", and with --frames its picture written; nothing headless. The
        picture read back is the frame before (watch_screen_lag), so a look goes where its thing has held a frame"""
        if not self.emu.render:
            return None
        shot = self.screen(f"look {name}")
        self.note(f"look: {name}", shot)
        return shot

    def hold_view(self, eye, at):
        """With --frames only, for the looks that follow: the picture seen from `eye` (x, y, z) toward `at`, held every
        frame until the step ends (mm.Game.set_view: the game's camera still runs, kept from the view), for a thing the
        camera behind Link can't see (above him, or past a wall). Nothing otherwise, so a headless run, and a rendered
        one of numbers only, play exactly as without it"""
        if self.frames_dir is not None:
            self.view = (tuple(eye), tuple(at))

    @waits
    def settle_view(self, frames=10):
        """With a view held (hold_view) only: `frames` frames for the picture to be drawn from it"""
        if self.view is None:
            return
        for _ in range(frames):
            yield

    def keep_view(self):
        """(Each frame) hold_view's view written while it's held, and the camera given the view back once it isn't"""
        if self.g.kind() != "play":
            self.view_kept = False
            return
        if self.view is not None:
            self.g.set_view(*self.view)
            self.view_kept = True
        elif self.view_kept:
            self.g.set_view(None, None)
            self.view_kept = False

    @waits
    def face(self, x, z, frames=20):
        """With --frames only, before a look: Link turned toward (x, z) by a short push of the stick, then Z tapped, so
        the game's own camera swings behind him looking at it. Nothing otherwise (and not while he isn't free), so a
        headless run, and a rendered one of numbers only, play exactly as without it"""
        g = self.g
        if self.frames_dir is None or g.kind() != "play" or not g.player() or not g.free():
            return
        px, _, pz = g.link_pos()
        sx, sy = emulib.stick_toward(math.atan2(x - px, z - pz) - radians(g.camera_yaw()), WALK_SLOWEST)
        for _ in range(3):
            self.pad(x=sx, y=sy)
            yield
        self.pad()
        yield from self.press("Z")
        for _ in range(frames):
            yield

    def watch_screen_lag(self):
        """(The rendered pass) how many frames the picture read back is behind the game: through a warp's fade to black
        (the transition's fade, FBDEMO_FADE: its strength each frame, mm.Game.fade), the screen's brightness is read
        each frame. Two numbers: `lag`, the shift of the fade's strength that best explains the brightness on the way
        down (the fade's first frame's brightness, darkened by the strength `lag` frames before), and `dark_after`, how
        many frames after the one whose fade is whole the screen first reads black (0: that frame's own picture). The
        first few are kept (report screen_lag)"""
        if not self.emu.render or len(self.screen_lags) >= SCREEN_LAG_KEPT:
            return
        read = getattr(self.g, "fade", None)
        alpha = read() if read is not None else None
        w = self.lag_window
        if w is None:
            # (A fade out: from nothing, in a scene's transition; never the next scene's fade in)
            if alpha == 0 and self.g.transition() not in (None, (0, L["TRANS_MODE_OFF"])):
                shot = self.screen() or {}
                self.lag_window = {"frame": self.frame, "alpha": [alpha], "means": [shot.get("mean")]}
            return
        if "whole" in w:
            # (The fade is whole: the frames until the picture is black too)
            shot = self.screen() or {}
            if shot.get("mean") is not None and shot["mean"] < 1.0:
                w["dark_after"] = self.frame - w.pop("whole")
                self.keep_screen_lag(w)
            elif self.frame - w["whole"] >= 4 or alpha is None or alpha < 255:
                w.pop("whole")
                w["dark_after"] = None
                self.keep_screen_lag(w)
            return
        rising = alpha is not None and alpha >= w["alpha"][-1]
        if rising:
            shot = self.screen() or {}
            w["alpha"].append(alpha)
            w["means"].append(shot.get("mean"))
            if alpha >= 255:
                w["whole"] = self.frame
                if shot.get("mean") is not None and shot["mean"] < 1.0:
                    w["dark_after"] = 0
                    w.pop("whole")
                    self.keep_screen_lag(w)
                return
        if not rising or len(w["alpha"]) >= SCREEN_LAG_WINDOW:
            self.keep_screen_lag(w)

    def keep_screen_lag(self, w):
        """watch_screen_lag's window over: its lag fitted, and kept if it's a whole fade read"""
        self.lag_window = None
        means, alphas = w["means"], w["alpha"]
        if None in means or len(means) < 6 or not means[0] or max(alphas) < 200:
            return
        best = None
        for lag in range(0, 5):
            err = sum(abs(means[k] - means[0] * (1 - alphas[max(0, k - lag)] / 255.0))
                      for k in range(lag, len(means)))
            err /= max(1, len(means) - lag)
            if best is None or err < best[1]:
                best = (lag, err)
        w["lag"], w["error"] = best[0], round(best[1], 1)
        self.screen_lags.append(w)

    def check_black(self):
        """A screen that stays black (the rendered pass) while Link is free in play: a second's worth of looks"""
        g = self.g
        if not self.emu.render or self.frame % 10:
            return
        if not g.free():
            self.dark_run = 0
            return
        shot = self.screen()
        if shot and shot.get("mean", 255) < 6 and shot.get("dark", 0) > 0.98:
            self.dark_run += 1
            if self.dark_run >= 3:
                raise Fail("black", f"the screen stayed black with Link free ({self.describe()})")
        else:
            self.dark_run = 0

    # -------------------------------------------------------------------------------------------------------------
    # The frame callback (the emulation thread) and the watchdog's tick (the main thread)

    def frame_phase(self):
        """Where the game is in its frame as this callback reads it (mm.Game.frame_phase: "end", "update", "draw" or
        None; the callback fires as the RSP starts a frame's display list, and when frames run late the game is already
        inside its next one). A stand-in game without the read is always at a frame's end"""
        read = getattr(self.g, "frame_phase", None)
        return read() if read is not None else "end"

    def defer(self):
        """A read deferred (frame_phase "update": the game's world half moved): nothing is evaluated, no step moves on
        and the pad stays as it is, so the next callback out of the update is read instead; only the crash and the frame
        count's hang watch run. DEFER_MAX in a row (the game never seen out of its update) fails the run, as nothing
        could be read"""
        self.deferred += 1
        self.deferred_run += 1
        self.deferred_run_max = max(self.deferred_run_max, self.deferred_run)
        if self.gen is not None and 0 <= self.step_index < len(self.steps):
            self.deferred_step += 1
        self.watch_frame_count()
        if self.deferred_run >= DEFER_MAX:
            raise Fail("harness", f"{self.deferred_run} frame callbacks in a row came while the game was inside its "
                                  f"frame's update (mm.Game.frame_phase): the play test reads the game only once a "
                                  f"frame's update is finished, and saw none after frame {self.frame} "
                                  f"({self.describe()})")

    def on_frame(self, n):
        with self.lock:
            if self.result is not None:
                return
            try:
                fault = self.g.fault()
                if fault:
                    self.frame += 1
                    self.crash(fault)
                    return
                phase = self.frame_phase()
                if phase == "update":
                    self.defer()
                    return
                if phase == "draw":
                    self.read_mid_draw += 1
                self.after_deferred, self.deferred_run = self.deferred_run, 0
                self.frame += 1
                self.watch()
                self.watch_limits()
                self.watch_camera()
                self.watch_sounds()
                self.watch_music()
                self.keep_up()
                self.follow_listening()
                self.follow_sounds()
                self.sample_traces()
                self.watch_screen_lag()
                self.keep_view()
                if self.frame % MEMORY_EVERY == 0:
                    self.sample_memory()
                    self.watch_stuck_sounds()
                self.check_black()
                self.advance()
            except Fail as e:
                self.fail(e)
            except emulib.MemError as e:
                self.fail(Fail("harness", f"a read outside RDRAM ({e}): {self.describe()}"))
            except Exception as e:  # noqa: BLE001 - the harness's own bug, reported as one
                self.fail(Fail("harness", f"{type(e).__name__}: {e}", trace=traceback.format_exc()))

    def advance(self):
        while True:
            if self.gen is None:
                self.step_index += 1
                if self.step_index >= len(self.steps):
                    self.finish()
                    return
                step = self.steps[self.step_index]
                self.step_start = (self.frame, time.monotonic())
                self.deferred_step = 0
                why = step.skip or (step.skip_render if self.emu.render else None)
                # (A known emulator issue, or a step that isn't for the ROM played: its needs or without)
                kind = "emulator" if why else "rom"
                why = why or self.fill_skip(step)
                if why:
                    self.event(f"step skipped: {step.name} ({why})")
                    self.gen = iter(())
                    self.end_step("skip", reason=why, kind=kind)
                    continue
                self.event(f"step: {step.name}")
                self.made, self.later, self.tightest = [], None, None
                self.music_heard = []
                self.kept = {}
                if step.name == self.trace_step:
                    self.traces_on[step.name] = (self.game_frames(), self.trace_values)
                self.gen = step.run(self)
                if not inspect.isgenerator(self.gen):
                    e = Fail("harness", f"step {step.name} isn't a generator (its function never yields): it did "
                                        f"nothing; call the runner's helpers that wait with `yield from` "
                                        f"(`yield from r.walk_to(...)`, `yield from r.press(\"A\")`...)")
                    self.gen = iter(())
                    self.end_step("fail", e)
                    raise e
            try:
                next(self.gen)
                self.started_all()
                return
            except StopIteration:
                self.started_all()
                music = self.check_music(self.steps[self.step_index])
                if music is not None:
                    self.fail_later(Fail("music", f"the main music: {music}"))
                if self.later is None:
                    self.end_step("pass")
                else:
                    self.end_step("fail", self.later)
                    if self.steps[self.step_index].critical:
                        self.finish(self.later)
                        return
            except Fail as e:
                if e.kind in ("crash", "hang", "harness", "memory", "black", "no draw"):
                    raise
                self.started_all()
                self.check_music(self.steps[self.step_index])  # (its note: the step's own failure comes first)
                self.end_step("fail", e)
                if self.steps[self.step_index].critical:
                    self.finish(e)
                    return
            # (The next step starts in this same frame)

    def fill_skip(self, step):
        """Why `step` can't run on the ROM played (its needs or without against Runner.fill), or None"""
        if not step.needs and not step.without:
            return None
        fill = self.fill or {}
        filled = {game for p in fill.get("pieces", []) if p.get("state") == "filled" for game in p.get("games", ())}
        for game in step.needs:
            if game not in filled:
                name, secret = FILL_GAMES[game]
                return (f"needs {name}'s pieces, which this ROM hasn't filled ({fill.get('error') or 'none is'}): no "
                        f"{secret} secret in CI, or no {name} ROM given to the build")
        for game in step.without:
            if fill.get("error"):
                return f"needs a ROM of the mod's without {FILL_GAMES[game][0]}'s pieces: {fill['error']}"
            if game in filled:
                name, secret = FILL_GAMES[game]
                return (f"needs a ROM without {name}'s pieces, which this one has filled: the hollow one (a build "
                        f"without {secret}, or scripts/playtest.sh --rom decomp/build/n64-us/mm-n64-us-compressed.z64)")
        return None

    def started_all(self):
        """Fails the step as the harness's mistake if it made a helper's generator and never ran it: a helper that
        waits called without `yield from`"""
        left = [gen.__name__ for gen in self.made if inspect.getgeneratorstate(gen) == inspect.GEN_CREATED]
        self.made = []
        if left:
            raise Fail("harness", f"step {self.current_step()} called r.{', r.'.join(left)} without `yield from`, so it "
                                  f"never ran: a helper that waits is run with `yield from r.{left[0]}(...)`")

    def end_step(self, result, failure=None, reason=None, kind="emulator"):
        step = self.steps[self.step_index]
        self.view = None  # (A held view is its step's own: hold_view)
        f0, t0 = self.step_start
        entry = {"name": step.name, "result": result, "frames": self.frame - f0,
                 "seconds": round(time.monotonic() - t0, 2)}
        if reason is not None:
            # (skip_kind: "emulator", a known emulator issue (skip=, skip_render=); "rom", not for the ROM played
            # (needs=, without=: the fill's pieces it has))
            entry["skipped"] = reason
            entry["skip_kind"] = kind
        else:
            entry["tightest"] = self.tightest
            if self.deferred_step:
                # (Reads deferred in the step, the game inside its frame's update: its frames and its waits' budgets
                # count the frames read, each one game frame, so the step ran this many game frames more)
                entry["deferred"] = self.deferred_step
        if step.name in self.notes:
            entry["notes"] = self.notes[step.name]
        if failure is not None:
            entry["failure"] = {"kind": failure.kind, "message": failure.message}
            if failure.numbers:
                entry["failure"]["numbers"] = failure.numbers
            self.event(f"FAILED {step.name}: {failure.message}")
            if self.failure is None:
                self.failure = {"kind": failure.kind, "step": step.name, "message": failure.message}
        self.step_results.append(entry)
        self.limits_into = None  # (A moment's window cut short by a failure: memory_window)
        if step.name == self.trace_step:
            self.traces_on.pop(step.name, None)
        self.gen = None
        self.pad()
        if getattr(self.args, "live", False):
            print(f"play test: [{self.frame:6d}] {step.name}: {result} ({entry['frames']} frames, {entry['seconds']} s)"
                  + (f": {failure.message}" if failure is not None else "") +
                  (f": {reason}" if reason is not None else ""), flush=True)

    def crash(self, fault):
        where = fault["where"] or "an address the ELF has no function for"
        message = (f"the game crashed: {fault['kind']}, {fault['what']} (cause {fault['cause']}), at PC {fault['pc']} "
                   f"in {where}, bad address {fault['badvaddr']}, called from {fault['ra']} "
                   f"({fault['ra_where'] or '?'}), thread {fault['thread']}")
        if fault["hungup"]:
            message += f"; the game's own hang-up: {fault['hungup']}"
        self.fail(Fail("crash", message, fault))

    def fail(self, e):
        if self.result is not None:
            return
        if self.gen is not None and 0 <= self.step_index < len(self.steps):
            self.end_step("fail", e)
        if self.failure is None or e.kind in ("crash", "hang", "harness"):
            self.failure = {"kind": e.kind, "step": self.current_step(), "message": e.message}
            if e.numbers:
                self.failure["numbers"] = e.numbers
        self.finish(e)

    def finish(self, failure=None):
        if self.result is not None:
            return
        self.pad()
        mem = self.memory
        for key, floor in self.floors.items():
            low = mem.get(key + "_min")
            if floor is not None and low is not None and low < floor and self.failure is None:
                unit = "buffers" if key == "audio_sample_dmas" else "bytes"
                self.failure = {"kind": "memory", "step": "(the route)",
                                "message": f"{key} went down to {low} {unit} at {mem.get(key + '_min_at')}, under its "
                                           f"floor of {floor} (FLOORS, tools/mod_memory.py)"}
        # The engine's fixed lists (mod_memory.CEILINGS): a frame that left too little of a display list, or a
        # collider list full
        past = mod_memory.ceiling_failure(mem, self.ceilings)
        if past is not None and self.failure is None:
            key, seen, ceiling = past
            if key.endswith("_free"):
                what = (f"{key[4:-5]}'s display list had {seen} bytes left at a frame's end "
                        f"({mem.get(key + '_min_at')}), under its ceiling's {ceiling}")
            else:
                what = (f"the {key[10:].upper()} colliders reached {seen} ({mem.get(key + '_max_at')}), their list's "
                        f"end of {ceiling}: past it the game drops a collider with no word")
            self.failure = {"kind": "memory", "step": "(the route)",
                            "message": f"{what} (CEILINGS, tools/mod_memory.py)"}
        # The game's own sound effects: sequence 0 and its soundfonts, in the permanent pool, which isn't there at all when
        # the init pool is short of it (session_init.c's sizes: more soundfonts in the table than they count)
        if mem.get("audio_notes") and mem.get("audio_permanent_used") == 0 and self.failure is None:
            self.failure = {"kind": "sound", "step": "(the route)",
                            "message": "the audio heap has nothing in its permanent pool: no sound effect plays, only "
                                       "music (the init pool's size, src/audio/session_init.c, doesn't hold it)"}
        # The mod's soundfont, once it has an instrument, must have loaded with sequence 0 (its permanent pool's room)
        if (mem.get("audio_notes") and seqkit.mod_instruments() and not mem.get("audio_mod_font") and
                self.failure is None):
            self.failure = {"kind": "memory", "step": "(the route)",
                            "message": "the mod's soundfont isn't in the audio heap, and the mod has instruments "
                                       f"({', '.join(seqkit.mod_instruments())}): the permanent pool is short of it "
                                       f"({mem.get('audio_permanent_free_min')} bytes free at least)"}
        # And a body's voice font, once there's one: in the persistent font cache, put back by sequence 0 after the
        # last heap reset the route saw (seqkit.MOD_BODY_FONT_MAX, the patch's AudioHeap_Init lines give its room)
        if (mem.get("audio_notes") and seqkit.has_body_font() and not mem.get("audio_body_font") and
                self.failure is None):
            self.failure = {"kind": "memory", "step": "(the route)",
                            "message": "the body's voice font (Soundfont_ModBody) isn't in the audio heap at the "
                                       "route's end: the persistent font cache is short of it, or sequence 0 didn't "
                                       "load it again after a heap reset"}
        if (seqkit.has_body_font() and mem.get("audio_body_font_out_most", 0) > BODY_FONT_OUT_MAX and
                self.failure is None):
            self.failure = {"kind": "sound", "step": "(the route)",
                            "message": f"the body's voice font (Soundfont_ModBody) was out of the audio heap for "
                                       f"{mem['audio_body_font_out_most']} frames in play from "
                                       f"{mem.get('audio_body_font_out_most_at')} (BODY_FONT_OUT_MAX "
                                       f"{BODY_FONT_OUT_MAX}): the body's lines were silent there"}
        # Never silent over a whole route (the audio plugin's numbers: the title screen's music and every scene's play)
        if self.pull_sound() is not None and self.failure is None and self.frame >= SOUND_FRAMES_MIN and \
                not getattr(self.args, "case", None) and self.sound_route["peak"] == 0:
            self.failure = {"kind": "sound", "step": "(the route)",
                            "message": f"the game was silent over the whole route ({self.sound_route['samples']} "
                                       f"samples handed to the audio interface in {self.frame} frames, none above "
                                       "0): the audio heap or a sound of the mod's may have broken it",
                            "numbers": sound_numbers(self.sound_route)}
        # (A skipped step is neither: the report lists it with its reason)
        failed = self.failure is not None or any(s["result"] == "fail" for s in self.step_results)
        self.result = "fail" if failed else "pass"
        if failed and self.failure is None:
            first = next(s for s in self.step_results if s["result"] == "fail")
            self.failure = {"kind": first["failure"]["kind"], "step": first["name"],
                            "message": first["failure"]["message"]}
        if self.failure is not None and self.failure["kind"] == "harness":
            self.result = "error"  # The harness's own bug (a step's, the frame callback's), not the game: exit 3
        # (The pad's reads at the run's end: the core runs on a little while it's stopped, which no seed fixes)
        self.pad_reads = self.emu.pad_reads()
        self.emu.done.set()

    def frames_rising(self):
        """(before, after) of the game state's own frame count read a quarter second apart (the watchdog's thread,
        while no frame comes), if it went up; else None"""
        try:
            before = self.g.frames()
            time.sleep(0.25)
            after = self.g.frames()
        except Exception:  # noqa: BLE001
            return None
        if before is None or after is None or after == before:
            return None
        return before, after

    def on_tick(self, why):
        """The watchdog (main thread): a crash seen while no frame comes, a hang, or the time limit"""
        fault = None
        try:
            fault = self.g.fault()
        except Exception:  # noqa: BLE001
            pass
        if not self.lock.acquire(timeout=self.lock_wait):
            # The frame callback has held the lock this long: the harness itself is stuck inside it (a walk of the
            # game's RAM that never ends), and only this thread can still end the run
            if self.result is None:
                self.fail(Fail("harness", f"the harness is stuck in its frame callback at frame {self.frame} (step "
                                          f"{self.current_step()}): it has held its lock for {self.lock_wait:.0f} s"))
            return True
        try:
            if self.result is not None:
                return True
            if fault:
                self.crash(fault)
                return True
            if why == "hang":
                last = f"{time.monotonic() - self.emu.last_frame_time:.0f} s"
                running = self.frames_rising()
                if running:
                    # The game's own frame count still goes up with no frame drawn: its graph thread runs but hands
                    # the RSP no graphics task, which Graph_ExecuteAndDraw skips when a display list has overflowed
                    # its buffer (graph.c, THGA_IsCrash), so no frame callback comes: not a hang
                    self.fail(Fail("no draw", f"no frame for {last} after frame {self.frame}, but the game still runs "
                                              f"(its frame count {running[0]} -> {running[1]} in a quarter second): it "
                                              f"hands the RSP no graphics task, as graph.c does when a display list "
                                              f"has overflowed its buffer (THGA_IsCrash: POLY_OPA, POLY_XLU, OVERLAY, "
                                              f"WORK or DEBUG), so nothing is drawn ({self.describe()})",
                                   frames_before=running[0], frames_after=running[1]))
                elif self.frame == 0:
                    self.fail(Fail("hang", f"the game never drew a frame in {last} (it didn't boot)"))
                else:
                    self.fail(Fail("hang", f"no frame for {last} after frame {self.frame}, and no crash on the "
                                           f"fault thread: the game hung ({self.describe()})"))
                return True
            if why == "time":
                self.fail(Fail("timeout", f"the run passed its time limit of {self.args.minutes} minutes at frame "
                                          f"{self.frame} ({self.describe()})"))
                return True
        finally:
            self.lock.release()
        return False
