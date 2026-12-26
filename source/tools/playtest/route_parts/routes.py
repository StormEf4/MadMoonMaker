"""
START and the routes (ROUTES), the kit's: the plain game's start, then the kit's own steps.

Part of tools/playtest/route.py, not a module of its own: route.py runs its parts in order (its _PARTS) in its own
namespace, so the names here are its globals, and the parts before this one's are seen here.

A mod adds its steps to a route here, or in a part of its own after this one (ROUTES["normal"] += [...]), each waiting
on the game's own state (docs/adding-things.md, "A step in the play test").
"""

# The memory route (MEMORY: a mod's heaviest moments, measured on every route) has no moments in the kit: a mod adds
# its own (docs/how-it-works.md, "Memory"). Its first and last steps' names are the self-test's (route_parts/selftest.py)
MEMORY_DONE = "memory route: the story put back"
MEMORY_SETUP = "memory route: the first moment's set-up"
MEMORY = []


def memory_moments():
    """The memory route's moments (none in the kit)"""
    return [s for s in MEMORY if s.name not in (MEMORY_DONE, MEMORY_SETUP)]


# The main music each step expects heard (runner.py's check): a step's name and the songs, in order, NA_BGM_* (or
# "!NA_BGM_*": not heard after the one before). None in the kit's own routes
MUSIC_EXPECTED = {}


START = [
    Step("boot", step_boot, critical=True),
    Step("title screen", step_title, critical=True),
    Step("new file", step_new_file, critical=True),
    Step("the game's opening", step_opening),
    Step("South Clock Town", step_south_clock_town, critical=True),
    Step("walk", step_walk),
]

ROUTES = {
    # The plain game, with the kit in: it boots, makes a file, starts as the game starts, and Link walks Clock Town's
    # four parts and Termina Field
    "normal": START + [
        warp_step("North Clock Town", "ENTR_SCENE_NORTH_CLOCK_TOWN", "SCENE_BACKTOWN"),
        warp_step("East Clock Town", "ENTR_SCENE_EAST_CLOCK_TOWN", "SCENE_TOWN"),
        warp_step("West Clock Town", "ENTR_SCENE_WEST_CLOCK_TOWN", "SCENE_ICHIBA"),
        warp_step("Termina Field", "ENTR_SCENE_TERMINA_FIELD", "SCENE_00KEIKOKU"),
    ],
}


# The trial build's route (a checkout tools/kit.py trial wrote into: MOD_TRIAL=1 scripts/build.sh, scripts/trial.sh,
# CI's trial build): the plain game's start, then each of the trial's scenes (mm.TRIAL_SCENES) warped into by its first
# spawn and settled there, measured as every place is. Their numbers are read from the checkout's src/mod_scenes.def
# (mm.mod_scenes), as the layout's check reads them (scripts/check.sh); a checkout without them isn't a trial's. A mod
# that tries a thing in the trial adds its step here (ROUTES["trial"] += [...]: docs/adding-things.md, "A step in the
# play test")
TRIAL_PLACES = (("mod_trial_hall", "the Trial Hall"), ("mod_trial_dungeon", "the Trial Dungeon"),
                ("mod_trial_field", "the Trial Field"))


def trial_numbers(r):
    """{line name: (scene id, entrance scene)} of the checkout's src/mod_scenes.def (the trial's among them)"""
    return mm.mod_scenes(r.args.mod)


def trial_warp_step(name, label):
    def run(r):
        scenes = trial_numbers(r)
        if name not in scenes:
            raise Fail("place", f"{label}: no line {name} in src/mod_scenes.def (not a trial checkout)")
        scene, entrance_scene = scenes[name]
        yield from r.warp(mm.entrance(entrance_scene), scene, label)
        yield from r.arrive(label)
    return Step(label, run)


ROUTES["trial"] = START + [trial_warp_step(name, label) for name, label in TRIAL_PLACES]


def cycle_end(steps):
    """Where a route's steps that close the cycle (the Song of Time's) begin: a step that needs the rest of this cycle
    goes before them (sweep.py's heavy pieces). The kit's trial route has none: its end"""
    return len(steps)
