"""
The sweep (sweep-route), and the solid budget refused on purpose (the trial's heavy pieces).

Part of tools/playtest/route.py, not a module of its own: route.py runs its parts in order (its _PARTS) in its own
namespace, so the names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# The sweep (sweep-route): every scene of the game's warped into from its entrance scene's first spawn, at noon on day
# 1 and at 22:00 on day 3, and sampled a little while: real numbers in place of the static estimate (tools/
# mod_memory.py --scenes), and a smoke test (a crash, a hang, the object space) of the mod's dispatcher, place lines and
# always-loaded actors in the scenes no other route enters. An opt-in route (scripts/playtest.sh --route sweep, CI's
# play_test_sweep input), never part of the normal or trial route, nor of a patch's verdict. Its scenes are the
# decomp's own tables (scenekit's readers): nothing of the ROM is stored

SWEEP_CLOCKS = ((1, "CLOCK_TIME(12, 0)"), (3, "CLOCK_TIME(22, 0)"))
SWEEP_ARRIVE = 600  # Frames a scene has from its warp to be in play with Link
SWEEP_FRAMES = 60  # Frames each arrival is sampled (every MEMORY_WINDOW_EVERY)
SWEEP_TIGHTEST = 20  # Rows of the sweep playtest.md prints, the tightest by largest free block (playtest.json: all)
# Entrance scenes the sweep doesn't play ({ENTR_SCENE_*: "why, where seen"}): each a named skip, the table only ever
# shrinking
SWEEP_NOT_PLAYED = {}
# What fails the sweep at its end: only the object space run over. A scene's own cutscene may take the actors' heap
# under the margin, and its own crowds fill the engine's lists: the game's, not the mod's, and its numbers are the
# report (a heap corrupt, a crash or a hang ends it as on every route)
# The trial route's: the margin less the trial build's own room (mod_memory.TRIAL_ROOM), as it plays the normal
# route's moments in a bigger build
ROUTE_FLOORS = {"sweep": {"objects_free": 0}, "trial": dict(mod_memory.TRIAL_FLOORS)}
ROUTE_CEILINGS = {"sweep": {}}


def entrance_scene_names(decomp):
    """{value: ENTR_SCENE_*} of include/z64scene.h's enum"""
    text = (Path(decomp) / "include/z64scene.h").read_text()
    return {int(v, 16): name for v, name in re.findall(r"/\*\s*(0x[0-9A-Fa-f]+)\s*\*/\s*(ENTR_SCENE_\w+)", text)
            if name != "ENTR_SCENE_MAX"}


def sweep_scenes(decomp):
    """[(entrance scene value, its ENTR_SCENE_* name, scene id, its SCENE_* name)] of every entrance scene of the
    game's (the mod's own come after them), joined to its scene by its file's name (scenekit's readers of the decomp's
    tables)"""
    by_file = {file: (name, i) for name, (i, file) in scenekit.scenes(decomp).items()}
    names = entrance_scene_names(decomp)
    out = []
    for value, (file, _) in sorted(scenekit.entrance_spawns(decomp).items()):
        if value < L["first mod entrance scene"] and file in by_file:
            name, scene = by_file[file]
            out.append((value, names.get(value, f"0x{value:02X}"), scene, name))
    return out


def sweep_window(r, row, frames=SWEEP_FRAMES):
    """An arrival sampled: like memory_window, but neither text boxes closed nor Link waited for, and nothing of the
    route's lows or floors but the object space's (ROUTE_FLOORS): its lowest and highest into the sweep's `row`"""
    g = r.g
    row.update(layer=g.scene_layer(), room=g.room(), arena_largest_min=None, arena_free_min=None,
               objects_free_min=None, object_slots=None, actors_max=0)
    r.limits_into = row  # (The engine's lists at their fullest here too: Runner.high)
    end = r.frame + frames
    while r.frame < end:
        if g.kind() != "play" or g.scene() != row["scene_id"]:
            row["left"] = {"frame": r.frame, "scene": g.scene() if g.kind() == "play" else None, "kind": g.kind()}
            r.event(f"{row['scene']}: sampling stopped, out of the scene")
            break
        if (end - r.frame) % MEMORY_WINDOW_EVERY == 0:
            mem = r.memory_now()
            a = mem.get("arena")
            if a:
                if a.get("problem"):
                    raise Fail("memory", f"the actors' heap: {a['problem']} ({r.describe()})")
                for key, value in (("arena_free_min", a["free"]), ("objects_free_min", mem["objects"]["free"])):
                    if row[key] is None or value < row[key]:
                        row[key] = value
                row["object_slots"] = mem["objects"]["slots"]
                row["actors_max"] = max(row["actors_max"], mem["actors"] or 0)
                if row["arena_largest_min"] is None or a["largest"] < row["arena_largest_min"]:
                    row["arena_largest_min"] = a["largest"]
                    loaded = sorted(g.loaded_overlays(), key=lambda o: -o[1])
                    row["overlays_loaded"] = len(loaded)
                    row["largest_overlays"] = [[g.actor_name(i), size] for i, size in loaded[:4]]
                if mem["objects"]["free"] < 0:
                    r.fail_later(Fail("memory", f"{row['scene']}: the object space ran over its end by "
                                                f"{-mem['objects']['free']} bytes ({r.describe()})"))
            dyna = r.sample_limits()
            if dyna is not None:
                row["dyna_polys_list"], row["dyna_verts_list"] = dyna["polys_max"], dyna["verts_max"]
                # (The solid budget at the window's first look: what it grows by after is a margin's worth,
                # solid-budget-measured)
                row.setdefault("dyna_first", [dyna["slots"], dyna["polys"], dyna["verts"]])
        yield
    r.limits_into = None


def sweep_visit(r, entr, entr_name, scene, scene_name, day, time):
    """One arrival of the sweep: warped in with the clock set, sampled; a scene not reached is a row saying where the
    game went instead, and the step's failure (at its end: its other time is still tried)"""
    g = r.g
    label = f"{scene_name} ({entr_name}), day {day}, {time}"
    row = {"scene": scene_name, "scene_id": scene, "entrance_scene": entr_name, "clock": f"day {day}, {time}"}
    r.memory.setdefault("sweep", []).append(row)
    if not in_play(g):
        row.update(reached=False, why=f"not in play before its warp ({r.describe()})")
        r.fail_later(Fail("place", f"{label}: not reached: {row['why']}"))
        return
    try:
        yield from r.warp(mm.entrance(entr), scene, label, frames=SWEEP_ARRIVE, recovery=True,
                          setup=lambda: g.set_clock(day, L[time]))
    except Fail as e:
        went = (f"went to scene 0x{g.scene():02X}" if g.kind() == "play" and g.scene() is not None and
                g.scene() != scene else "left play" if g.kind() != "play" else "no Link, or still in its transition")
        row.update(reached=False, why=f"{went} ({r.describe()})")
        r.fail_later(Fail("place", f"{label}: not reached ({went}): {e.message}"))
        return
    row["reached"] = True
    yield from sweep_window(r, row)


def sweep_step(entr, entr_name, scene, scene_name, skip=None):
    def run(r):
        for day, time in SWEEP_CLOCKS:
            yield from sweep_visit(r, entr, entr_name, scene, scene_name, day, time)
    return Step(f"sweep: {scene_name} ({entr_name})", run, skip=skip)


SWEEP_DONE = "the sweep: back to South Clock Town, noon on day 1"


def step_sweep_done(r):
    """The clock put back (and Link back where every route starts) for whatever comes next"""
    g = r.g
    yield from r.warp(mm.entrance(L["ENTR_SCENE_SOUTH_CLOCK_TOWN"]), L["SCENE_CLOCKTOWER"], "South Clock Town",
                      recovery=True, setup=lambda: g.set_clock(1, L["CLOCK_TIME(12, 0)"]))


def sweep_steps(decomp=MOD / "decomp", not_played=None):
    """START, a step per entrance scene of the game's (SWEEP_NOT_PLAYED's named skips), and the clock put back"""
    not_played = SWEEP_NOT_PLAYED if not_played is None else not_played
    try:
        scenes = sweep_scenes(decomp)
    except OSError:
        scenes = []  # (No decomp beside the harness: the route has its start only, and says so when run)
    return START + [sweep_step(*scene, skip=not_played.get(scene[1])) for scene in scenes] + \
        [Step(SWEEP_DONE, step_sweep_done)]


ROUTES["sweep"] = sweep_steps()


# ---------------------------------------------------------------------------------------------------------------------
# The solid budget refused on purpose (solid-budget-measured; the trial build's only: tools/kit.py trial's trial_heavy):
# nine pieces of 64 polygons in the Trial Field in the final hours, more than the scene's budget holds less the kit's
# margins, so ModSolid_Attach refuses the pieces past it (the kit's ovl_Obj_Mod_Solid kills each one refused): the first
# run of the refusal path

HEAVY = "the solid budget: the Trial Field's nine heavy pieces in the final hours, those past it refused"
HEAVY_CLOCK = (3, "CLOCK_TIME(1, 0)")  # The final hours (MODCOND_FINAL_HOURS: day 3, 0:00 to 5:59)
HEAVY_WATCH = 300  # Frames after the field has settled that the pieces have to be attached or gone (their set the same
HEAVY_STILL = 20  # for HEAVY_STILL game frames: each attached or refused)


def step_trial_heavy(r):
    """Into the Trial Field in the final hours: of its nine heavy pieces, at least one refused and gone, the rest
    attached (a slot each), the budget's polygons under its end, Link free; then the clock put back as it was"""
    g = r.g
    want = mm.trial_heavy_lines(r.args.mod)
    if not want:
        raise Fail("place", f"the trial's heavy pieces have no place lines ({mm.TRIAL_HEAVY}: tools/kit.py trial)")
    field, entr = trial_numbers(r)["mod_trial_field"]
    day, time_ = g.day(), g.time()
    yield from r.warp(mm.entrance(entr), field, "the Trial Field in the final hours",
                      setup=lambda: g.set_clock(HEAVY_CLOCK[0], L[HEAVY_CLOCK[1]]))
    yield from r.settle(600, "Link free in the Trial Field in the final hours")
    yield from r.steady(lambda: tuple(sorted(g.solid_pieces())), HEAVY_STILL, HEAVY_WATCH,
                        "the heavy pieces attached or refused (their set the same)", kind="place",
                        seen=lambda: f"pieces {g.solid_pieces()}")
    pieces = g.solid_pieces()
    attached = [a for a, bg in pieces if bg != mm.s32(L["BGACTOR_NEG_ONE"])]
    dyna = g.dyna()
    numbers = {"placed": want, "seen": len(pieces), "attached": len(attached), "refused": want - len(pieces),
               "refused_at": len(attached) + 1, "budget": dyna}
    r.memory["solid_refusal"] = numbers
    for key in ("placed", "attached", "refused", "refused_at"):
        r.note(f"heavy pieces {key}", numbers[key])
    r.note("the solid budget then", dyna)
    r.event(f"heavy pieces: {numbers}")
    wrong = None
    if len(pieces) >= want:
        wrong = f"all {want} heavy pieces are still there: none refused, though 64 polygons each is past the budget"
    elif len(attached) != len(pieces):
        wrong = (f"{len(pieces) - len(attached)} of the heavy pieces left are waiting with no slot (bgId -1), neither "
                 "attached nor refused")
    elif dyna is not None and (dyna["polys"] > dyna["polys_max"] or dyna["verts"] > dyna["verts_max"]):
        wrong = "the solid budget is past its end with the pieces in"
    elif not g.free():
        wrong = f"Link isn't free beside the heavy pieces ({r.describe()})"
    if wrong:
        r.fail_later(Fail("place", f"{wrong} ({dyna})", numbers))
    # The clock put back (the pieces go with the final hours), for the rest of the route
    yield from r.warp(mm.entrance(entr), field, "the Trial Field, the clock put back", recovery=True,
                      setup=lambda: g.set_clock(day, time_))


# (Before the steps that close the cycle, the Song of Time's (cycle_end), which the trial's later steps need played
# after the rest of this cycle: on a route that has a trial)
if "trial" in ROUTES:
    ROUTES["trial"].insert(cycle_end(ROUTES["trial"]), Step(HEAVY, step_trial_heavy))
