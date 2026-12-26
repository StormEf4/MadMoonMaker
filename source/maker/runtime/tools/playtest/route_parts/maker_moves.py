"""
The Zelda maker's things that move, and the switches that aren't a floor's (maker/README.md, "Things that move";
projects/moves.json, route maker_moves), each played in the game: a crystal struck by the sword raises a gate Link then
walks under, and struck again shuts it; an eye switch shot with the bow starts a platform, which carries him over the
pit; a gate sinks once the foes of its corner of the yard are beaten, with another still about; a mask past the game's
seven bits out of a chest, and an ice trap; a guard on his beat sees him, and he's back where he came into the scene.
Played on a test build (MAKER_TEST: maker/test.sh's), the harness putting Link where each is tried.

Part of tools/playtest/route.py (the runtime's copy only: maker/runtime/parts/things.py's ROUTE_PARTS, after
maker_puzzles.py and maker_items.py, whose helpers it uses), not a module of its own: its names are route.py's globals.
"""

MOVES_ARRIVE = "maker moves: Link in the hall"
MOVES_CRYSTAL = "maker moves: a crystal struck raises a gate, and struck again shuts it"
MOVES_EYE = "maker moves: an arrow in the eye switch starts the platform"
MOVES_RIDE = "maker moves: the platform carries Link over the pit"
MOVES_ICE = "maker moves: the ice trap in a chest"
MOVES_FOES = "maker moves: a gate sinks once the foes of its corner are beaten"
MOVES_MASK = "maker moves: a mask past seven bits, out of a chest"
MOVES_BEAT = "maker moves: a guard walks his beat"
MOVES_CAUGHT = "maker moves: the guard sees Link, and he's back where he came in"

MOVES_CELL = 100
MOVES_GATE_FRAMES = 200  # A gate's way up or down, at the most
MOVES_GATE_TALL = 160    # As far as the hall's goes up: its own height
MOVES_RIDE_FRAMES = 400  # The platform's way over the pit
MOVES_ARROWS = 30
MOVES_SLOT_BOW = 1       # SLOT_BOW (z64item.h)


def moves_put(room, kind, k=0, **want):
    """The `k`th put of `kind` in a room's JSON with these values: (its index among the room's things, it)"""
    puts = [p for p in room["put"] if p["kind"] == kind and all(p.get(n) == v for n, v in want.items())]
    return puts[k]


def moves_rooms(r):
    return maker_setup(r)[0]["scenes"][0]["rooms"]


def moves_thing(r, put):
    """The thing of a put, in play: the one nearest its spot when the scene came in (its home)"""
    g = r.g
    x, _, z = put["pos"]
    home = lambda a: g.vec3f(a + L["Actor.home.pos"])  # noqa: E731
    found = sorted((math.hypot(home(t[0])[0] - x, home(t[0])[2] - z), t[0]) for t in maker_things(r))
    if not found or found[0][0] > 5:
        raise Fail("place", f"no thing in play at ({x}, {z})")
    return found[0][1]


def moves_go(r, x, z, to, label, y=5.0):
    """Link put at (x, z), facing `to`"""
    r.g.put_link((x, y, z))
    yield from r.settle(120, f"{label}: Link free")
    yield from maker_items_face(r, to[0], to[1], label)


def moves_to(r, thing, height, label):
    """Waits until a thing's at `height` (its home goes with it, so it's where it was that says how far), and answers how
    many frames it took"""
    g = r.g
    at = g.frames()
    yield from r.wait(lambda: abs(g.pos(thing)[1] - height) < 2, MOVES_GATE_FRAMES, f"{label}: at {height:.0f}",
                      kind="place", seen=lambda: round(g.pos(thing)[1], 1))
    return g.frames() - at


def step_moves_arrive(r):
    g = r.g
    want = maker_scene_id(r, "works")
    yield from r.wait(lambda: in_play(g, want) and g.transition() == (0, L["TRANS_MODE_OFF"]), 1200, "the works",
                      kind="place", seen=r.describe)
    yield from r.settle(900, "Link free in the hall")
    r.note("maker moves: what's in play", {n: len([a for a in g.actors() if a[1] == i]) for n, i in (
        ("things", manifest_actor(r, "ACTOR_EN_MAKER_THING")), ("switches", manifest_actor(r, "ACTOR_OBJ_SWITCH")),
        ("chests", manifest_actor(r, "ACTOR_EN_BOX")))})


def step_moves_crystal(r):
    g, hall = r.g, moves_rooms(r)[0]
    gate = moves_thing(r, moves_put(hall, "thing", moves="up"))
    crystal = moves_put(hall, "switch", type="crystal")
    x, z = ((c + 0.5) * MOVES_CELL for c in crystal["cell"])
    shut = g.pos(gate)[1]
    # Shut: Link walked at it stays on his side
    yield from moves_go(r, 430, 300, (900, 300), MOVES_CRYSTAL)
    try:
        yield from r.walk_to(700, 300, 20, 80, "Link at the shut gate")
        raise Fail("place", "Link walked through the shut gate")
    except Fail as e:
        if "walked through" in str(e):
            raise
    if g.link_pos()[0] > 560:
        raise Fail("place", f"the shut gate let Link by: he's at {g.link_pos()}")
    # Struck, it's up, and he's through; struck again, it's down
    for way in ("up", "down"):
        yield from moves_go(r, x, z + 90, (x, z), MOVES_CRYSTAL)
        was = g.switch_flag(crystal["flag"])
        for reach in (62, 54, 46):
            yield from r.walk_to(x, z + reach, 3, 90, "Link at the crystal", until=lambda: False)
            yield from r.press("B")
            yield from r.idle(24)
            if g.switch_flag(crystal["flag"]) != was:
                break
        else:
            raise Fail("place", f"the crystal's flag didn't change: Link at {g.link_pos()}")
        took = yield from moves_to(r, gate, shut + (MOVES_GATE_TALL if way == "up" else 0), f"the gate {way}")
        r.note(f"maker moves: the gate {way}", f"in {took} frames")
        if way == "up":
            yield from moves_go(r, 430, 300, (900, 300), MOVES_CRYSTAL)
            yield from r.walk_to(700, 300, 20, 300, "Link through the open gate")


def step_moves_eye(r):
    g, hall = r.g, moves_rooms(r)[0]
    ride, eye = moves_thing(r, moves_put(hall, "thing", moves="starts")), moves_put(hall, "switch", type="eye")
    at = g.pos(ride)
    yield from r.idle(40)
    if g.pos(ride) != at:
        raise Fail("place", f"the platform moves before it's set off: {at} to {g.pos(ride)}")
    item = maker_value(r, "ITEM_BOW")
    g.give_ammo(item, MOVES_SLOT_BOW, MOVES_ARROWS)
    g.equip_c(L["EQUIP_SLOT_C_LEFT"], item, MOVES_SLOT_BOW)
    x, z = ((c + 0.5) * MOVES_CELL for c in eye["cell"])
    # (hung in the project as high as an arrow loosed level flies)
    yield from moves_go(r, x + 180, z, (x - 50, z), MOVES_EYE)
    for attempt in range(3):
        g.turn_link(0xC000)
        yield from r.fire_bow("CLEFT", "the eye")
        yield from r.idle(30)
        if g.switch_flag(eye["flag"]):
            break
    else:
        raise Fail("place", "three arrows and the eye's flag isn't set")
    yield from r.lower_bow("the eye")
    r.note("maker moves: the eye", f"shut by arrow {attempt + 1}")
    yield from r.wait(lambda: abs(g.pos(ride)[0] - at[0]) > 20, 120, "the platform under way", kind="place",
                      seen=lambda: g.pos(ride))


def step_moves_ride(r):
    g, hall = r.g, moves_rooms(r)[0]
    put = moves_put(hall, "thing", moves="starts")
    ride, far = moves_thing(r, put), put["path"][0]
    near = put["pos"]
    yield from r.wait(lambda: abs(g.pos(ride)[0] - near[0]) < 4, MOVES_RIDE_FRAMES, "the platform at its near end",
                      kind="place", seen=lambda: g.pos(ride))
    g.put_link((near[0], 30.0, near[2]))
    seen = {"low": 1000.0, "off": 0.0}

    def across():
        x, y, z = g.link_pos()
        px, _, pz = g.pos(ride)
        seen["low"] = min(seen["low"], y)
        if y < 25:
            seen["off"] = max(seen["off"], math.hypot(x - px, z - pz))
        return abs(px - far[0]) < 4
    yield from r.wait(across, MOVES_RIDE_FRAMES, "the platform over the pit", kind="place", seen=lambda: g.pos(ride))
    x, y, z = g.link_pos()
    r.note("maker moves: the ride", f"Link at ({x:.0f}, {y:.0f}, {z:.0f}), never lower than {seen['low']:.0f}, at most "
                                    f"{seen['off']:.0f} from its middle")
    if abs(x - far[0]) > 45 or seen["low"] < -30:
        raise Fail("place", f"the platform didn't carry him: he's at ({x:.0f}, {y:.0f}, {z:.0f}), it's at {g.pos(ride)}")
    yield from r.walk_to(1290, far[2], 20, 200, "Link off the platform, over the pit")


def moves_chest(r, room, k, label):
    """The room's `k`th chest opened by Link, put in front of it (puz_open_chest's walk to it and its A)"""
    put = puz_put(r, room, "chest", k)[1]
    yaw = math.radians(put.get("yaw", 0))
    x, _, z = put["pos"]
    yield from moves_go(r, x + math.sin(yaw) * 90, z + math.cos(yaw) * 90, (x, z), label)
    return put


def step_moves_ice(r):
    g = r.g
    put = yield from moves_chest(r, 0, 0, MOVES_ICE)
    g.set_health(0x30)
    # (opened as any chest is; then what's in it takes hold of him: no item held up, no text)
    x, _, z = put["pos"]
    for _ in range(4):
        yield from r.walk_to(x + 45, z, 3, 90, "Link at the chest", until=lambda: g.link_pos()[0] < x + 46)
        yield from r.idle(3)
        yield from r.press("A")
        try:
            yield from r.wait(lambda: g.chest_flag(put["flag"]), 60, "the chest open")
            break
        except Fail:
            pass
    else:
        raise Fail("place", f"the ice trap's chest didn't open ({r.describe()})")
    health = [g.health()]

    def frozen():
        health.append(g.health())
        return health[-1] < health[0]
    yield from r.wait(frozen, 400, "the ice trap's hold on Link (his health down)", kind="place",
                      seen=lambda: (g.health(), r.describe()))
    yield from r.settle(900, "Link out of the ice")
    r.note("maker moves: the ice trap", f"health {health[0]} -> {g.health()}")


def step_moves_foes(r):
    g, yard = r.g, moves_rooms(r)[1]
    ctx = maker_setup(r)[3]
    want = maker_scene_id(r, "works")
    yield from r.warp(ctx.entrance({"scene": "works", "spawn": 1}, "the moves test"), want, "the yard")
    yield from r.settle(600, "Link free in the yard")
    if g.room() != 1:
        raise Fail("place", f"the warp's room is {g.room()}, not the yard's 1")
    put, rule = moves_put(yard, "thing", moves="down"), moves_put(yard, "event")
    gate = moves_thing(r, put)
    stood = g.pos(gate)[1]
    box, flag = rule["when"]["beaten"], rule["then"]["set"]["switch"]
    foes = maker_items_enemies(r, "ACTOR_EN_SLIME")
    inside = [f for f in foes if box[0] <= g.vec3f(f[0] + L["Actor.home.pos"])[0] <= box[2] and
              box[1] <= g.vec3f(f[0] + L["Actor.home.pos"])[2] <= box[3]]
    if len(foes) != 2 or len(inside) != 1:
        raise Fail("place", f"the yard has {len(foes)} foes, {len(inside)} in the corner")
    outside = [f for f in foes if f not in inside][0]
    yield from r.idle(60)
    if g.switch_flag(flag):
        raise Fail("place", "the rule's flag is set with its foe still there")
    g.kill_actor(inside[0][0])
    yield from r.wait(lambda: g.switch_flag(flag), 200, "the corner's foes beaten", kind="place")
    left = maker_items_enemies(r, "ACTOR_EN_SLIME")
    if outside[0] not in [f[0] for f in left]:
        raise Fail("place", f"the foe out of the corner is gone too ({len(left)} left)")
    took = yield from moves_to(r, gate, stood - put["moves_by"], "the sinking gate")
    r.note("maker moves: the gate sunk", f"in {took} frames, the foe out of the corner still about")


def step_moves_mask(r):
    g = r.g
    for a in maker_items_enemies(r, "ACTOR_EN_SLIME"):
        g.kill_actor(a[0])
    put = puz_put(r, 1, "chest", 0)[1]
    yield from moves_go(r, 1700, 560, (1700, 760), MOVES_MASK)
    yield from puz_open_chest(r, 1, 0, "the mask's chest")
    items = g.save_base() + L["SaveContext.save.saveInfo.inventory.items"]
    want = maker_value(r, "ITEM_MASK_KEATON")
    if want not in [g.m.u8(items + i) for i in range(48)]:
        raise Fail("place", f"no Keaton Mask among Link's items after {put['item']}'s chest")
    r.note("maker moves: the chest past seven bits", f"{put['item']} given")


def moves_guard(r):
    g = r.g
    found = [a[0] for a in g.actors() if a[1] == manifest_actor(r, "ACTOR_EN_MAKER_CREATURE")]
    if len(found) != 1:
        raise Fail("place", f"{len(found)} creatures in play, not the guard alone")
    return found[0]


def step_moves_beat(r):
    g, beat = r.g, moves_rooms(r)[2]
    ctx = maker_setup(r)[3]
    want = maker_scene_id(r, "works")
    yield from r.warp(ctx.entrance({"scene": "works", "spawn": 2}, "the moves test"), want, "the beat")
    yield from r.settle(600, "Link free in the guard's room")
    guard = moves_guard(r)
    put = moves_put(beat, "creature")
    ends = [beat["at"][0] + (c[0] + 0.5) * MOVES_CELL for c in (put["cell"], put["path"][0])]
    seen = [g.pos(guard)[0]]

    def walked():
        seen.append(g.pos(guard)[0])
        return min(seen) < ends[0] + 40 and max(seen) > ends[1] - 40
    yield from r.wait(walked, 1500, "the guard at both ends of his beat", kind="place",
                      seen=lambda: (round(min(seen)), round(max(seen))))
    r.note("maker moves: the guard's beat", f"from {min(seen):.0f} to {max(seen):.0f}, his ends {ends}")
    if g.scene() != want or g.transition()[0]:
        raise Fail("place", "the guard caught Link behind the wall")


def step_moves_caught(r):
    g = r.g
    want = maker_scene_id(r, "works")
    spawn = g.link_pos()
    guard = moves_guard(r)
    # In the guard's way, before him: on his row, on the side he's facing
    x, _, z = g.pos(guard)
    side = 1 if math.sin(g.yaw(guard) * math.pi / 0x8000) > 0 else -1
    g.put_link((max(2240, min(2850, x + side * 160)), 5.0, z))
    at = g.frames()
    yield from r.wait(lambda: g.transition()[0] != 0 or g.scene() != want, 900, "the guard's caught him",
                      kind="place", seen=lambda: (g.pos(guard), g.link_pos()))
    r.note("maker moves: the guard", f"saw Link in {g.frames() - at} frames")
    yield from r.wait(lambda: in_play(g, want) and g.transition() == (0, L["TRANS_MODE_OFF"]), 900, "the scene again",
                      kind="place", seen=r.describe)
    yield from r.settle(600, "Link free again")
    x, _, z = g.link_pos()
    if g.room() != 2 or math.hypot(x - spawn[0], z - spawn[2]) > 60:
        raise Fail("place", f"Link's at ({x:.0f}, {z:.0f}) in room {g.room()}, not where he came in "
                            f"({spawn[0]:.0f}, {spawn[2]:.0f})")
    # And left alone there: he isn't seen again behind the wall
    yield from r.idle(200)
    if g.scene() != want or g.transition()[0]:
        raise Fail("place", "the guard caught him again behind the wall")


ROUTES["maker_moves"] = [
    Step("boot", step_boot),
    Step(MOVES_ARRIVE, step_moves_arrive, critical=True),
    Step(MOVES_CRYSTAL, step_moves_crystal),
    Step(MOVES_EYE, step_moves_eye),
    Step(MOVES_RIDE, step_moves_ride),
    Step(MOVES_ICE, step_moves_ice),
    Step(MOVES_FOES, step_moves_foes),
    Step(MOVES_MASK, step_moves_mask),
    Step(MOVES_BEAT, step_moves_beat),
    Step(MOVES_CAUGHT, step_moves_caught),
    Step(MAKER_MEMORY, step_maker_memory),
]
