"""
The rooms sample's route, maker_rooms (maker/projects/rooms.json; maker/README.md, "Rooms on a grid"): a keep of six
rooms drawn on a grid, written by makerkit into the runtime as every project's scenes are (makerkit/rooms.py's
translation, the kit's binary backend). The project's door in South Clock Town and its first scene (the core's steps),
then every room and way: the gallery's stairs and slope climbed, the court's pit fallen into and come back from, its
cliff holding Link below it and its slope taking him up to its ledge; the hall into the pool, the door the small key
locks offering only its message, the small key taken from the pool's floor, a swim and out again; the key opening its
door (its switch flag set), the boss door locked, the vault's chest's boss key, the boss door opened with it, and the
lair's way out back to the door in South Clock Town; then the keep's second spawn by a warp, and the meter's step.
It took the place of the rooms lane's proof (the keep built as a scene of the kit's own); its spots are the
translation's as makerkit wrote it (maker_setup's ctx), each step waiting on the game's own state.

Part of tools/playtest/route.py (the runtime's copy only), after maker.py: its names are route.py's globals.
"""

MAKER_ROOMS_SQUARE_ON = 120     # Link squares on to a door this far in front of it first (the maker route's)
MAKER_ROOMS_POOL_SQUARE_ON = 70  # In the pool: its water comes within 100 of the door its small key opens
MAKER_ROOMS_AT_DOOR = 35        # A locked door pushed at from this far in front: in its reach (50 ahead, EnDoor_Idle)
MAKER_ROOMS_LOCKED_FRAMES = 40  # Link pushing at a locked door this long: it offers its message, never itself
MAKER_ROOMS_DOOR_NEAR = 30      # A way's actor within this of the translation's spot (xz)
MAKER_ROOMS_FLOOR_NEAR = 12     # Link on a floor: within this of the translation's height there
MAKER_ROOMS_FELL = 40           # Link fallen into the pit: this far under the court's floor
MAKER_ROOMS_CLIFF_FRAMES = 90   # Link walked at the court's cliff this long, at full speed
MAKER_ROOMS_SPAWN_NEAR = 160    # Link by a spawn: within this (a spawn's walk-in is 120)
# A way with no door walked through to this far past its plane (a dark hall's room ahead is the current one only 150
# past its middle: docs/adding-things.md, "A new room")
MAKER_ROOMS_THROUGH = {"hall": 170, "opening": 60}
MAKER_ROOMS_UPHILL = 20         # Up a slope or stairs, the stick full until this close (a slow walk stalls on a slope)
MAKER_ROOMS_CHEST_FRONT = 60    # How far in front of a chest Link stands to open it (the maker's puzzles route's)


def maker_rooms(r):
    """(translation, {room name: GridRoom}, {room name: its description}, scene id, entrance scene) of the keep: the
    project's first scene as makerkit wrote it (rooms.Translation)"""
    if getattr(r, "maker_rooms_t", None) is None:
        project, manifest, makerkit, ctx = maker_setup(r)
        desc = project["scenes"][0]
        t = ctx.scenes[desc["name"]]
        entr = manifest["values"][f"ENTR_SCENE_MOD_MAKER_{ctx.scene_numbers[desc['name']]}"]
        r.maker_rooms_t = (t, {room.name: room for room in t.rooms}, {d["name"]: d for d in desc["rooms"]},
                           maker_scene_id(r, desc["name"]), entr)
    return r.maker_rooms_t


def maker_rooms_middle(r, room, cell):
    """(x, z) of a cell's middle (a pit's too, which has no floor)"""
    d = maker_rooms(r)[2][room]
    return d["at"][0] + (cell[0] + 0.5) * d["cell"], d["at"][1] + (cell[1] + 0.5) * d["cell"]


def maker_rooms_way(r, kind, a, b):
    for w in maker_rooms(r)[0].ways:
        if w.kind == kind and {w.a.name, w.b.name} == {a, b}:
            return w
    raise Fail("place", f"the translation has no {kind} between {a} and {b}")


def maker_rooms_door_actor(r, way):
    """The game's actor of a way (En_Door, Door_Shutter, En_Holl): the door nearest the translation's spot"""
    g = r.g
    x, _, z = way.pos()
    near = sorted((math.hypot(g.pos(a)[0] - x, g.pos(a)[2] - z), a) for a, _, _, _ in g.actors(L["ACTORCAT_DOOR"]))
    if not near or near[0][0] > MAKER_ROOMS_DOOR_NEAR:
        raise Fail("place", f"no door within {MAKER_ROOMS_DOOR_NEAR} of the {way.kind} at ({x}, {z}) "
                            f"({len(near)} doors in play)")
    return near[0][1]


def maker_rooms_door_ahead(g, door, pos):
    """How far `pos` is ahead of a door (its facing)"""
    dx, _, dz = g.pos(door)
    yaw = radians(g.yaw(door))
    return (pos[0] - dx) * math.sin(yaw) + (pos[2] - dz) * math.cos(yaw)


def maker_rooms_door_front(r, door, out):
    """A spot `out` in front of a door on Link's side of it, square on"""
    g = r.g
    dx, _, dz = g.pos(door)
    yaw = radians(g.yaw(door))
    side = 1.0 if maker_rooms_door_ahead(g, door, g.link_pos()) >= 0 else -1.0
    return dx + math.sin(yaw) * side * out, dz + math.cos(yaw) * side * out


def maker_rooms_offered(r, door, kinds=("PLAYER_DOORTYPE_HANDLE", "PLAYER_DOORTYPE_SLIDING")):
    """Whether the game offers Link the door now (Player.doorType and doorActor, as the door's own update sets them)"""
    offer = r.g.door_offer()
    return bool(offer) and offer[1] == door and (offer[0] & 0xFF) in [L[k] & 0xFF for k in kinds]


def maker_rooms_open(r, door, label, scene, room=None, out=MAKER_ROOMS_SQUARE_ON):
    """Link squared on in front of a door, walked at it until the game offers it, A, until the scene behind it (and
    `room`): as the maker route's maker_open_door"""
    g = r.g
    dx, _, dz = g.pos(door)
    start_scene = g.scene()
    fx, fz = maker_rooms_door_front(r, door, out)
    yield from r.walk_to(fx, fz, 20, 900, f"in front of {label}")
    for attempt in range(6):
        try:
            yield from r.walk_to(dx, dz, 1, 300, f"to {label}, until the game offers it",
                                 until=lambda: maker_rooms_offered(r, door))
        except Fail as e:
            r.event(f"at {label}: {e.message}; the offer {g.door_offer()}")
        yield from r.idle(2)
        if not maker_rooms_offered(r, door):
            yield from r.walk_to(fx, fz, 20, 600, f"back in front of {label}")
            continue
        yield from r.press("A")
        opened = False
        for _ in range(150):
            if g.kind() != "play" or g.scene() != start_scene or g.transition()[0] != 0 or \
                    g.link_held() not in (None, 0) or (room is not None and g.room() == room):
                opened = True
                break
            yield
        if not opened:
            continue
        yield from r.wait(lambda: in_play(g, scene) and g.transition() == (0, L["TRANS_MODE_OFF"]) and
                          (room is None or g.room() == room) and g.link_held() in (None, 0), 1200,
                          f"{label}: the scene behind it (0x{scene:02X})" + ("" if room is None else f", room {room}"),
                          kind="place", seen=r.describe)
        r.note(f"maker rooms: {label}: tries", attempt + 1)
        return
    raise Fail("place", f"{label} didn't open in 6 tries ({r.describe()}; the offer {g.door_offer()})")


def maker_rooms_locked(r, door, label, out=MAKER_ROOMS_SQUARE_ON):
    """Link at a locked door, in its reach, pushing at it: the game offers its message instead (PLAYER_DOORTYPE_
    TALKING, the door's), never the door, and Link stays in his room"""
    g = r.g
    room = g.room()
    fx, fz = maker_rooms_door_front(r, door, out)
    yield from r.walk_to(fx, fz, 20, 900, f"in front of {label}")
    nx, nz = maker_rooms_door_front(r, door, MAKER_ROOMS_AT_DOOR)
    yield from r.walk_to(nx, nz, 6, 600, f"up to {label}")
    dx, _, dz = g.pos(door)
    offered = told = False
    for _ in range(MAKER_ROOMS_LOCKED_FRAMES):
        offered = offered or maker_rooms_offered(r, door)
        told = told or maker_rooms_offered(r, door, ("PLAYER_DOORTYPE_TALKING",))
        px, _, pz = g.link_pos()
        sx, sy = emulib.stick_toward(math.atan2(dx - px, dz - pz) - radians(g.camera_yaw()), WALK_SLOWEST)
        r.pad(x=sx, y=sy)
        yield
    r.pad()
    if offered or not told or g.room() != room:
        raise Fail("place", f"{label}: {'offered' if offered else 'its message never offered'}, Link in room "
                            f"{g.room()} (was {room}); the offer {g.door_offer()}")
    r.note(f"maker rooms: {label}", "locked: its message offered, never the door")
    yield from r.walk_to(fx, fz, 20, 600, f"back from {label}")


def maker_rooms_walk(r, room, cell, what, tol=12, slow=120):
    """Link walked to a cell's middle, then on its floor: in its room, within MAKER_ROOMS_FLOOR_NEAR of its height
    there"""
    g = r.g
    R = maker_rooms(r)[1]
    x, y, z = R[room].spot(list(cell), what)
    yield from r.walk_to(x, z, tol, 900, what, slow=slow)
    yield from r.wait(lambda: g.on_ground(g.player()), 60, f"{what}: Link on the ground")
    ly = g.link_pos()[1]
    r.note(f"maker rooms: {what}", f"y {ly:.0f}, the floor's {y}")
    if g.room() != R[room].index or abs(ly - y) > MAKER_ROOMS_FLOOR_NEAR:
        raise Fail("place", f"{what}: Link at y {ly:.0f} in room {g.room()}, not on the {room}'s floor at {y} (room "
                            f"{R[room].index})")


def maker_rooms_through(r, way, label, to):
    """Link walked square on through a way with no door to open (a hall, an opening: En_Holl), into room `to`"""
    g = r.g
    R = maker_rooms(r)[1]
    x, _, z = way.pos()
    yaw = math.radians(way.yaw)
    fx, fz = math.sin(yaw), math.cos(yaw)
    lx, _, lz = g.link_pos()
    side = 1.0 if (lx - x) * fx + (lz - z) * fz >= 0 else -1.0
    yield from r.walk_to(x + fx * side * 80, z + fz * side * 80, 12, 900, f"in front of {label}")
    past = MAKER_ROOMS_THROUGH[way.kind]
    yield from r.walk_to(x - fx * side * past, z - fz * side * past, 12, 900, f"through {label}")
    yield from r.wait(lambda: g.room() == R[to].index and g.transition() == (0, L["TRANS_MODE_OFF"]), 300,
                      f"{label}: Link in the {to} (room {R[to].index})", kind="place", seen=r.describe)


def maker_rooms_alive(r, actor):
    return any(a == actor for a, _, _, _ in r.g.actors())


def maker_rooms_actor(r, name, x, z):
    """The game's actor `name` (ACTOR_*) nearest (x, z), within MAKER_ROOMS_DOOR_NEAR"""
    g = r.g
    want = maker_setup(r)[1]["actors"][name]
    near = sorted((math.hypot(g.pos(a)[0] - x, g.pos(a)[2] - z), a) for a, i, _, _ in g.actors() if i == want)
    if not near or near[0][0] > MAKER_ROOMS_DOOR_NEAR:
        raise Fail("place", f"no {name} within {MAKER_ROOMS_DOOR_NEAR} of ({x:.0f}, {z:.0f})")
    return near[0][1]


def step_maker_rooms_gallery(r):
    """The door to the gallery; up its stairs onto the platform, across, down its slope, up it again and back"""
    _, R, _, scene, _ = maker_rooms(r)
    door = maker_rooms_door_actor(r, maker_rooms_way(r, "door", "entry", "gallery"))
    yield from maker_rooms_open(r, door, "the door to the gallery", scene, room=R["gallery"].index)
    yield from maker_rooms_walk(r, "gallery", (0, 4), "the gallery's floor by its stairs")
    yield from maker_rooms_walk(r, "gallery", (0, 1), "up the gallery's stairs onto its platform",
                                slow=MAKER_ROOMS_UPHILL)
    yield from maker_rooms_walk(r, "gallery", (4, 1), "across the gallery's platform")
    r.checkpoint("maker rooms: the gallery, from its platform")
    yield from maker_rooms_walk(r, "gallery", (4, 5), "down the gallery's slope")
    yield from maker_rooms_walk(r, "gallery", (4, 1), "up the gallery's slope", slow=MAKER_ROOMS_UPHILL)
    yield from maker_rooms_walk(r, "gallery", (4, 5), "down the gallery's slope again")
    yield from maker_rooms_walk(r, "gallery", (0, 4), "back to the gallery's door")


def step_maker_rooms_court(r):
    """Back through the door to the entry, and through the opening into the court"""
    _, R, _, scene, _ = maker_rooms(r)
    door = maker_rooms_door_actor(r, maker_rooms_way(r, "door", "entry", "gallery"))
    yield from maker_rooms_open(r, door, "the door back to the entry", scene, room=R["entry"].index)
    yield from maker_rooms_through(r, maker_rooms_way(r, "opening", "entry", "court"), "the opening to the court",
                                   "court")
    r.checkpoint("maker rooms: the court")


def step_maker_rooms_pit(r):
    """Into the court's pit: Link falls, the void floor under it voids him out (FLOOR_PROPERTY_12, the game's own),
    and he's back on a floor where he came in (the respawn's)"""
    g = r.g
    _, R, _, scene, _ = maker_rooms(r)
    hp = g.health()
    down = g.respawn("RESPAWN_MODE_DOWN")
    r.note("maker rooms: the void out's respawn before the pit", f"room {down['room']}, "
           f"({', '.join(f'{v:.0f}' for v in down['pos'])})")
    px, pz = maker_rooms_middle(r, "court", (1, 3))
    yield from r.walk_to(px, pz, 12, 600, "into the court's pit", until=lambda: g.link_pos()[1] < -MAKER_ROOMS_FELL)
    seen = {"transition": False, "low": 0.0}

    def back():
        trans = g.transition()
        if trans is not None and trans[0] != 0:
            seen["transition"] = True
        pos = g.link_pos()
        if pos is not None:
            seen["low"] = min(seen["low"], pos[1])
        return seen["transition"] and in_play(g, scene) and trans == (0, L["TRANS_MODE_OFF"]) and pos is not None \
            and abs(pos[1]) < MAKER_ROOMS_FLOOR_NEAR and g.on_ground(g.player())

    yield from r.wait(back, 1200, "the void out, and Link back on a floor", kind="place", seen=r.describe)
    yield from r.settle(600, "Link free after the void out")
    lx, ly, lz = g.link_pos()
    r.note("maker rooms: back from the pit", f"room {g.room()} at ({lx:.0f}, {ly:.0f}, {lz:.0f}), fell to "
           f"{seen['low']:.0f}, health {hp} then {g.health()}")
    if g.room() != R["court"].index:
        yield from maker_rooms_through(r, maker_rooms_way(r, "opening", "entry", "court"),
                                       "the opening to the court again", "court")


def step_maker_rooms_cliff(r):
    """The court's cliff holds Link below it, walked at at full speed; its slope takes him up onto the ledge"""
    g = r.g
    _, R, D, _, _ = maker_rooms(r)
    yield from maker_rooms_walk(r, "court", (3, 5), "the court's south side, clear of its pit")
    x, y, z = R["court"].spot([3, 3], "below the court's cliff")
    yield from r.walk_to(x, z, 12, 900, "below the court's cliff")
    foot = D["court"]["at"][1] + 2 * D["court"]["cell"]  # (the ledge's rows are 0 and 1)
    for _ in range(MAKER_ROOMS_CLIFF_FRAMES):
        px, _, pz = g.link_pos()
        sx, sy = emulib.stick_toward(math.atan2(0.0, (foot - 200) - pz) - radians(g.camera_yaw()),
                                     emulib.STICK_REL_MAX)
        r.pad(x=sx, y=sy)
        yield
    r.pad()
    px, py, pz = g.link_pos()
    r.note("maker rooms: the court's cliff", f"Link held at ({px:.0f}, {py:.0f}, {pz:.0f}), its foot at z {foot}")
    if py > y + MAKER_ROOMS_FLOOR_NEAR or pz < foot:
        raise Fail("place", f"the court's cliff let Link by: he's at ({px:.0f}, {py:.0f}, {pz:.0f}), its foot at z "
                            f"{foot}")
    yield from maker_rooms_walk(r, "court", (3, 4), "back from the court's cliff")
    yield from maker_rooms_walk(r, "court", (4, 4), "the foot of the court's slope")
    yield from maker_rooms_walk(r, "court", (4, 1), "up the court's slope onto its ledge", slow=MAKER_ROOMS_UPHILL)


def step_maker_rooms_pool(r):
    """Through the hall into the pool; the door to the vault locked; the small key from the pool's floor; a swim, and
    out again"""
    g = r.g
    _, R, _, _, _ = maker_rooms(r)
    yield from maker_rooms_through(r, maker_rooms_way(r, "hall", "court", "pool"), "the hall to the pool", "pool")
    r.checkpoint("maker rooms: the pool")
    yield from maker_rooms_walk(r, "pool", (1, 0), "the pool's north-west corner")
    door = maker_rooms_door_actor(r, maker_rooms_way(r, "door", "pool", "vault"))
    yield from maker_rooms_locked(r, door, "the door locked by the small key", out=MAKER_ROOMS_POOL_SQUARE_ON)
    kx, ky, kz = R["pool"].spot([0, 0], "the small key")
    key = maker_rooms_actor(r, "ACTOR_EN_ITEM00", kx, kz)
    yield from r.walk_to(kx, kz, 4, 900, "onto the small key", until=lambda: not maker_rooms_alive(r, key))
    yield from r.wait(lambda: not maker_rooms_alive(r, key), 120, "the small key taken (its En_Item00 gone)")
    yield from r.settle(900, "Link free with the small key")
    r.note("maker rooms: the small key", "taken")
    sx, sy, sz = R["pool"].spot([2, 1], "the pool's water")
    yield from r.walk_to(sx, sz, 12, 900, "into the pool", until=g.swimming)
    r.note("maker rooms: swimming", f"at y {g.link_pos()[1]:.0f}")
    r.checkpoint("maker rooms: swimming in the pool")
    ox, oy, oz = R["pool"].spot([3, 0], "the pool's north side")
    yield from r.walk_to(ox, oz, 12, 1200, "out of the pool onto its north side",
                         until=lambda: not g.swimming() and g.on_ground(g.player()) and
                         abs(g.link_pos()[1] - oy) < MAKER_ROOMS_FLOOR_NEAR)
    r.note("maker rooms: out of the pool", f"at y {g.link_pos()[1]:.0f}")


def step_maker_rooms_vault(r):
    """The small key opens the door into the vault (its switch flag set); the boss door locked; the chest's boss key"""
    g = r.g
    _, R, D, scene, _ = maker_rooms(r)
    way = maker_rooms_way(r, "door", "pool", "vault")
    door = maker_rooms_door_actor(r, way)
    yield from maker_rooms_open(r, door, "the door the small key opens", scene, room=R["vault"].index,
                                out=MAKER_ROOMS_POOL_SQUARE_ON)
    flag = way.lock["key"]
    yield from r.wait(lambda: g.switch_flag(flag), 60, f"the door's switch flag {flag}, set as it was unlocked")
    yield from r.settle(300, "Link free in the vault")
    r.checkpoint("maker rooms: the vault")
    yield from maker_rooms_walk(r, "vault", (0, 0), "the vault's north-west corner, round its arch")
    bdoor = maker_rooms_door_actor(r, maker_rooms_way(r, "boss", "lair", "vault"))
    yield from maker_rooms_locked(r, bdoor, "the boss door, with no boss key")
    # (the way its front faces: its place's yaw, as the maker's puzzles route reads a chest's)
    place = [p for p in R["vault"].places if p.actor == "ACTOR_EN_BOX"][0]
    chest_flag = [t for t in D["vault"]["put"] if t["kind"] == "chest"][0]["flag"]
    x, _, z = place.pos
    maker_rooms_actor(r, "ACTOR_EN_BOX", x, z)
    yaw = math.radians(place.rot[1])
    fx, fz = math.sin(yaw), math.cos(yaw)

    def ahead():
        lx, _, lz = g.link_pos()
        return (lx - x) * fx + (lz - z) * fz

    for attempt in range(5):
        yield from r.walk_to(x + fx * 100, z + fz * 100, 6, 900, "in front of the chest")
        for goal, tol, frames in ((MAKER_ROOMS_CHEST_FRONT, 4, 200), (0, 1, 40)):
            try:
                yield from r.walk_to(x + fx * goal, z + fz * goal, tol, frames, "up to the chest",
                                     until=lambda: ahead() < MAKER_ROOMS_CHEST_FRONT - 18)
            except Fail:
                pass
        yield from r.idle(3)
        yield from r.press("A")
        try:
            yield from r.wait(lambda: g.chest_flag(chest_flag), 60, f"the chest's flag {chest_flag}")
        except Fail:
            r.event(f"the chest: not opened (try {attempt + 1})")
            continue
        r.note("maker rooms: the chest: tries", attempt + 1)
        yield from r.settle(1500, "Link free with the boss key")
        return
    raise Fail("place", f"the vault's chest didn't open in 5 tries ({r.describe()})")


def step_maker_rooms_lair(r):
    """The boss key opens the boss door (its switch flag set); the lair; its way out, back to South Clock Town's door"""
    g = r.g
    _, R, _, scene, _ = maker_rooms(r)
    way = maker_rooms_way(r, "boss", "lair", "vault")
    bdoor = maker_rooms_door_actor(r, way)
    yield from maker_rooms_open(r, bdoor, "the boss door", scene, room=R["lair"].index)
    flag = way.lock["key"]
    yield from r.wait(lambda: g.switch_flag(flag), 60, f"the boss door's switch flag {flag}, set as it was unlocked")
    yield from r.settle(300, "Link free in the lair")
    r.checkpoint("maker rooms: the lair")
    x, _, z = R["lair"].spot([3, 0], "the lair's way out")
    yield from r.walk_to(x, z, 12, 900, "onto the lair's way out",
                         until=lambda: g.transition()[0] != 0 or g.scene() != scene)
    yield from r.wait(lambda: in_play(g, L["SCENE_CLOCKTOWER"]) and g.transition() == (0, L["TRANS_MODE_OFF"]), 1200,
                      "back in South Clock Town", kind="place", seen=r.describe)
    yield from r.settle(900, "Link free in South Clock Town")
    lx, ly, lz = g.link_pos()
    dx, _, dz = r.maker_door_pos
    r.note("maker rooms: back out", f"({lx:.0f}, {ly:.0f}, {lz:.0f}), {math.hypot(lx - dx, lz - dz):.0f} from the door")
    if math.hypot(lx - dx, lz - dz) > MAKER_ROOMS_SPAWN_NEAR:
        raise Fail("place", f"Link came back out at ({lx:.0f}, {lz:.0f}), not by the keep's door ({dx:.0f}, {dz:.0f})")


def step_maker_rooms_spawn(r):
    """The keep's second spawn (the project's POOL), by a warp to its entrance"""
    g = r.g
    t, R, _, scene, entr = maker_rooms(r)
    yield from r.warp(mm.entrance(entr, 1), scene, "the keep's second spawn")
    yield from r.settle(900, "Link free at the keep's second spawn")
    spawn = t.spawns[1]
    lx, ly, lz = g.link_pos()
    r.note("maker rooms: the second spawn", f"({lx:.0f}, {ly:.0f}, {lz:.0f}) in room {g.room()}, its {spawn.pos}")
    if g.room() != spawn.room or math.hypot(lx - spawn.pos[0], lz - spawn.pos[2]) > MAKER_ROOMS_SPAWN_NEAR or \
            abs(ly - spawn.pos[1]) > MAKER_ROOMS_FLOOR_NEAR:
        raise Fail("place", f"Link at ({lx:.0f}, {ly:.0f}, {lz:.0f}) in room {g.room()}, not by spawn 1 {spawn.pos}")
    r.checkpoint("maker rooms: the pool's spawn")


ROUTES["maker_rooms"] = START[:5] + [
    Step(MAKER_CORE_DOOR, step_maker_core_door, critical=True),
    Step(MAKER_CORE_SCENE, step_maker_core_scene, critical=True),
    Step("maker rooms: the gallery's stairs and slope", step_maker_rooms_gallery, critical=True),
    Step("maker rooms: the opening to the court", step_maker_rooms_court, critical=True),
    Step("maker rooms: the court's pit, and back", step_maker_rooms_pit, critical=True),
    Step("maker rooms: the court's cliff, and its slope to the ledge", step_maker_rooms_cliff, critical=True),
    Step("maker rooms: the hall, the locked door, the small key, a swim", step_maker_rooms_pool, critical=True),
    Step("maker rooms: the key's door, the boss door locked, the chest", step_maker_rooms_vault, critical=True),
    Step("maker rooms: the boss door, the lair and its way out", step_maker_rooms_lair, critical=True),
    Step("maker rooms: the keep's second spawn", step_maker_rooms_spawn),
    Step(MAKER_MEMORY, step_maker_memory),
]
