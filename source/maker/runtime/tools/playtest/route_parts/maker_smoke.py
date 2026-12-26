"""
The Zelda maker's smoke test (maker/README.md, "The smoke test"; maker/smoke.sh): every room of every scene of a
project, Link put there and the game let run a little. maker/smoke.sh has makerkit write the project's smoke builds
(`makerkit smoke`: testplay.smoke_plan, each room with a spawn, in as few test builds as the scenes' spawns allow) and
plays each on this route, maker_smoke: MAKER_SMOKE names the plan (its plan.json) and MAKER_SMOKE_BUILD the build, whose
project (MAKER_PROJECT, the project with the spawns it adds) and test (MAKER_TEST) maker_setup writes again and checks
against the ROM. The build boots straight into its first room (start here); each room after is the game's own scene
change to its spawn's entrance (Game.warp, a door's transition), never a new boot.

Each room is a step of its own, in the plan's order, named "smoke: SCENE/ROOM". It checks:
  - the room arrived: the live block (mod_maker.h's ModMakerLive) says the room's scene, room and entrance;
  - the frames go on: the live block counts SMOKE_RUN_FRAMES more with the game running (a crash or a hang stops them,
    and the harness's own watchdog says which);
  - Link stands on a floor, near the spawn he came in at, and hasn't fallen out of the room on the way there (the game
    puts one who does back at his spawn, where he stands as if nothing had been); where one of the games' own bosses
    waits he may stand anywhere, for its opening puts him where it's staged;
  - the actors' heap keeps the kit's margin (tools/mod_memory.py's MARGIN: its largest free block, the play test's
    memory numbers), looked at each SMOKE_LOOK_EVERY frames there.
and notes its line in words ("smoke"), which maker/smoke.sh prints.

With MAKER_SMOKE_FIGHTS set (maker/smoke.sh --fights), every boss and creature of the maker's in the room is tried too
(smoke_fights): its body in, its attacks dealt a while at Link, who's put before it over and over with his hearts full,
and then beaten by the harness (its health set to nothing).

Part of tools/playtest/route.py (the runtime's copy only: maker/runtime/parts/core.py's ROUTE_PARTS, after maker.py),
not a module of its own: its names are route.py's globals.
"""

SMOKE_ARRIVE_FRAMES = 1800  # A room's arrival: the warp's fade, its scene's load and Link put down
SMOKE_RUN_FRAMES = 60  # Game frames (3 seconds of the game's) each room is let run
SMOKE_LOOK_EVERY = 20  # The actors' heap looked at every this many game frames there
SMOKE_FIGHT_FRAMES = 1500  # Each fighter's attacks watched this long (the emulator's frames, 60 a second)
SMOKE_FIGHT_NEAR = (170, 80)  # Link put this far before it, by turns (some attacks are only for one near it),
SMOKE_FIGHT_PUT = 180  # every this many frames
SMOKE_FIGHT_LEAVES = 40
SMOKE_CLOCK = 0x4800  # (the first day, a little after dawn: CLOCK_TIME)
SMOKE_FIGHT_LEVEL = 60  # Link stands level with it within this
SMOKE_FIGHT_BEATEN = 1500  # Beaten within this of its health set to nothing
SMOKE_FLOOR_FRAMES = 300  # Link on a floor within this, once there
SMOKE_FELL = 60  # Link this far under the room's lowest floor has fallen out of it (or into a pit of it)


def smoke_plan():
    """(the plan, its build) MAKER_SMOKE and MAKER_SMOKE_BUILD name, or (None, None) without"""
    path = _os.environ.get("MAKER_SMOKE")
    if not path:
        return None, None
    plan = _json.load(open(path))
    k = int(_os.environ.get("MAKER_SMOKE_BUILD", "0"))
    return plan, plan["builds"][k]


def smoke_kb(n):
    return f"{n / 1024:.0f} KB"


def smoke_fighters(r):
    """[(its actor, its struct's name)] of the room's bosses and creatures of the maker's"""
    actors = maker_setup(r)[1]["actors"]
    ids = {actors["ACTOR_BOSS_MAKER"]: "BossMaker", actors["ACTOR_EN_MAKER_CREATURE"]: "EnMakerCreature"}
    return [(a[0], ids[a[1]]) for a in r.g.actors() if a[1] in ids]


def smoke_fight(r, actor, struct, label, spawn):
    """One boss or creature tried, Link put near it on the side of it he came in from (`spawn`): the kinds of card it
    dealt, in order. (In a dungeon's own room he may fall, or go through a wall: one he was hardly near is only beaten,
    and one whose room he left is left too)"""
    g = r.g
    room = g.room()

    def at(field):
        return actor + maker_value(r, f"offsetof({struct}, {field})")

    def alive():
        return actor in [a for a, _ in smoke_fighters(r)]

    def put_near(turn):
        """Link beside it, his hearts full (an actor far off him isn't run at all)"""
        x, y, z = g.pos(actor)
        away = max(1.0, math.hypot(spawn[0] - x, spawn[2] - z))
        far = min(SMOKE_FIGHT_NEAR[turn % 2], away)
        g.put_link((x + (spawn[0] - x) / away * far, y, z + (spawn[2] - z) / away * far))

    kinds = {v: k[len("MAKER_CARD_"):].lower() for k, v in maker_setup(r)[1]["values"].items()
             if k.startswith("MAKER_CARD_") and not k.endswith("KINDS")}
    if not alive() or g.room() != room:
        return ["nothing more (Link was put out of its room)"]
    put_near(0)
    yield from r.wait(lambda: g.room() != room or g.m.u8(at("f.body.ready")), 300, f"{label}: its body in",
                      kind="place")
    if g.room() != room:
        return ["nothing more (Link was put out of its room)"]
    dealt, seen, near = g.m.u16(at("f.dealt")), [], 0
    for i in range(SMOKE_FIGHT_FRAMES):
        if g.kind() == "play" and g.room() != room:
            return ["nothing more (Link was put out of its room)"]
        if not alive():
            # (Link put past a doorway: the room's things go some frames before the game says he's left it)
            for _ in range(SMOKE_FIGHT_LEAVES):
                yield
                if g.kind() != "play" or g.room() != room:
                    return ["nothing more (Link was put out of its room)"]
            raise Fail("place", f"{label}: the fighter is gone after {i} frames of its fight ({r.describe()})")
        if g.kind() == "play" and g.player():
            g.set_health(g.health_capacity())
            if i % SMOKE_FIGHT_PUT == 0 and g.free():
                put_near(i // SMOKE_FIGHT_PUT)
            (lx, ly, lz), (x, y, z) = g.link_pos(), g.pos(actor)
            near += abs(ly - y) < SMOKE_FIGHT_LEVEL and math.hypot(lx - x, lz - z) < 2 * SMOKE_FIGHT_NEAR[0]
            now = g.m.u16(at("f.dealt"))
            if now != dealt:
                dealt = now
                card = g.m.u8(at("f.card"))
                if card < 0x80:
                    seen.append(kinds.get(g.m.u8(at("cards") + card * maker_value(r, "sizeof(ModMakerCardRec)")), "?"))
        yield
    state = g.m.u8(at("state"))
    g.m.write_u16(at("hp.health"), 0)
    beaten = maker_value(r, "BOSS_MAKER_STATE_REWARD") if struct == "BossMaker" else None
    turns = [0]

    def done():
        if g.kind() == "play" and g.player():
            g.set_health(g.health_capacity())
            if g.room() == room and alive() and g.free():
                turns[0] += 1
                if turns[0] % SMOKE_FIGHT_PUT == 1:
                    put_near(turns[0] // SMOKE_FIGHT_PUT)
        return not alive() or g.room() != room or (beaten is not None and g.m.u8(at("state")) == beaten)
    yield from r.wait(done, SMOKE_FIGHT_BEATEN, f"{label}: beaten (its state {state} as its health was set to nothing)",
                      kind="place", seen=lambda: f"{r.describe()}; its state {g.m.u8(at('state'))}")
    if not seen and near > SMOKE_FIGHT_FRAMES / 2:
        raise Fail("place", f"{label}: it dealt no attack in {SMOKE_FIGHT_FRAMES} frames (its state {state})")
    return seen or ["nothing (Link hardly stood near it)"]


def smoke_room_step(entry, first):
    """The step for one room of the plan (`first`: the build's start, where the boot puts Link)"""
    label = f"{entry['scene']}/{entry['room']}"

    def run(r):
        g = r.g
        project, manifest, makerkit, ctx = maker_setup(r)
        scene = ctx.scenes[entry["scene"]]
        staged = any(t.get("kind") == "boss" and t.get("fight") for s in project["scenes"] if s["name"] == entry["scene"]
                     for t in s["rooms"][entry["room_index"]].get("put", []))
        room, (sx, sy, sz), yaw = maker_spawn(scene, entry["spawn"])
        if room != entry["room_index"]:
            raise Fail("harness", f"the plan's spawn {entry['spawn']} for {label} stands in room {room}, not "
                                  f"{entry['room_index']}")
        scene_id = maker_scene_id(r, entry["scene"])
        entrance = ctx.entrance({"scene": entry["scene"], "spawn": entry["spawn"]}, "the smoke test")
        if first:
            if ctx.test is None or ctx.test["entrance"] != entrance:
                raise Fail("harness", f"the build's test start isn't {label}'s spawn {entry['spawn']} (MAKER_TEST)")
        else:
            yield from r.wait(lambda: in_play(g), SMOKE_ARRIVE_FRAMES, f"{label}: the game in Play to warp from",
                              kind="place", seen=r.describe)
            # (his hearts filled first: he stands among each room's creatures a while, and it's the rooms that are tried)
            # (and the clock put back, or a build with many fights runs into the moon's fall)
            g.set_health(g.health_capacity())
            g.set_clock(1, SMOKE_CLOCK)
            yield from r.warp(entrance, scene_id, label, frames=SMOKE_ARRIVE_FRAMES, recovery=True)

        low, fell = scene.rooms[room].lowest() - SMOKE_FELL, []

        def fallen():
            if not fell and in_play(g, scene_id) and g.room() == room and g.link_pos()[1] < low:
                fell.append(tuple(round(v) for v in g.link_pos()))

        def there():
            live = maker_live(r)
            fallen()
            return (in_play(g, scene_id) and g.transition() == (0, L["TRANS_MODE_OFF"]) and live is not None and
                    live["entrance"] == entrance and live["scene"] == scene_id and live["room"] == room and
                    live["maker_scene"] == ctx.scene_numbers[entry["scene"]])

        yield from r.wait(there, SMOKE_ARRIVE_FRAMES, f"{label} arrived (the live block: scene 0x{scene_id:02X}, room "
                          f"{room}, entrance 0x{entrance:04X})", kind="place",
                          seen=lambda: f"{r.describe()}; the live block {maker_live(r)}")
        # Run a little: the frames go on, the heap's largest free block looked at as they do
        start = maker_live(r)["frames"]
        largest = []

        def ran():
            fallen()
            done = maker_live(r)["frames"] - start
            if g.kind() == "play" and done >= SMOKE_LOOK_EVERY * len(largest):
                largest.append(g.arena("sZeldaArena")["largest"])
            return done >= SMOKE_RUN_FRAMES

        yield from r.wait(ran, SMOKE_RUN_FRAMES * 8, f"{label}: {SMOKE_RUN_FRAMES} game frames run (the live block's "
                          "count)", kind="hang", seen=r.describe)
        yield from r.wait(lambda: g.player() is not None and (g.on_ground(g.player()) or g.swimming()),
                          SMOKE_FLOOR_FRAMES, f"{label}: Link on a floor, or swimming", kind="place", seen=r.describe)
        lx, ly, lz = g.link_pos()
        fought = []
        if _os.environ.get("MAKER_SMOKE_FIGHTS"):
            for actor, struct in smoke_fighters(r):
                seen = yield from smoke_fight(r, actor, struct, label, (lx, ly, lz))
                fought.append(f"dealt {', '.join(seen)}")
        least = min(largest + [g.arena("sZeldaArena")["largest"]])
        r.checkpoint(f"smoke: {label}")
        problems = []
        if fell:
            problems.append(f"Link fell out of the room as he came in by spawn {entry['spawn']} (at {fell[0]}), and the "
                            "game put him back")
        if not staged and math.hypot(lx - sx, lz - sz) > MAKER_SPAWN_NEAR:
            problems.append(f"Link is at ({lx:.0f}, {ly:.0f}, {lz:.0f}), {math.hypot(lx - sx, lz - sz):.0f} from the "
                            f"spawn he came in at ({sx}, {sy}, {sz})")
        if least < mod_memory.MARGIN:
            problems.append(f"the actors' heap's largest free block fell to {smoke_kb(least)}, under the kit's margin "
                            f"of {smoke_kb(mod_memory.MARGIN)}")
        line = (f"arrived (scene 0x{scene_id:02X}, room {room}), ran {SMOKE_RUN_FRAMES} frames, Link on the floor at "
                f"({round(lx)}, {round(ly)}, {round(lz)}), the actors' heap's largest free block at least "
                f"{smoke_kb(least)} "
                f"(the margin {smoke_kb(mod_memory.MARGIN)})")
        line += "".join(f"; {f}, beaten" for f in fought)
        r.note("smoke", line if not problems else "; ".join(problems))
        r.note("smoke: heap largest", least)
        if problems:
            # (the step fails, the route goes on to the next room: a memory failure raised would end the run)
            r.fail_later(Fail("place" if least >= mod_memory.MARGIN else "memory", f"{label}: " + "; ".join(problems)))

    return Step(f"smoke: {label}", run)


def step_smoke_no_plan(r):
    yield from ()
    raise Fail("harness", "maker_smoke plays a smoke build: MAKER_SMOKE names its plan (maker/smoke.sh sets it)")


def smoke_route():
    plan, build = smoke_plan()
    if build is None:
        return [Step("boot", step_boot), Step("smoke: the plan", step_smoke_no_plan)]
    return [Step("boot", step_boot)] + [smoke_room_step(e, i == 0) for i, e in enumerate(build["rooms"])]


ROUTES["maker_smoke"] = smoke_route()
