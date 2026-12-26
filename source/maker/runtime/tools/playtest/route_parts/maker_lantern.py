"""
The finished sample's route, maker_lantern (maker/projects/lantern.json; maker/README.md, "The Lantern Keep"): a whole
little dungeon made only of what the editor's simple mode offers, played from Termina's door through every beat to the
boss's defeat and back out, as a player meets it. The keep's door in South Clock Town and its title card (the core's
steps); Wick at the gate, who sets the quest; the hall's sign, and the works' door locked by a key; the crypt's bars
shutting behind Link while its enemies stand, its clear (the harness kills them, as the puzzles route does) opening
them and showing the chest with the small key; the key opening the works; a floor switch, the push block shoved up
against the ledge and climbed, the second switch on the ledge, and the event that opens the bars to the treasury; the
Ember Rod taken there (the harness puts it on C-Left) and the treasury's chest; the boss door locked; the lantern
hall, both far lanterns lit across the pit with the rod, the big chest appearing and the boss key in it; the boss door
opened with it (which it keeps), shutting behind Link and so finishing the room change (its object kept through it at
the head of both rooms' lists: the kit's WAY_OBJECTS); Cinderjaw's fight in two phases (the boss route's steps: its
title card, its theme, its cards, Link's own blows, his health topped up as that route does, the harness's blows only
where his run out of their budget), its heart, its blue warp back to the gate; Wick's thanks and his piece of heart;
out by the gate's way back to the door in South Clock Town; and the meter's step. Every spot is the translation's
(makerkit/rooms.py's, as maker_rooms reads it), every step waiting on the game's own state.

Part of tools/playtest/route.py (the runtime's copy only), after the other maker parts: its names are route.py's
globals, and it leans on theirs (maker.py's, maker_rooms.py's, maker_puzzles.py's, maker_people.py's, maker_boss.py's
and maker_items.py's).
"""

LAN_LOW_HEALTH = 32          # Link's health topped up under this (two hearts) by the harness, outside the boss's fight
LAN_FACE_RUN = 120           # How far Link walks at a block or a ledge to face it square on
LAN_CLIMB_STILL = 12         # Link pushing at a face this many frames (stopped against it) before A
LAN_CLIMB_TRIES = 4
LAN_SHOT_RUN = 180           # Link walks this far west along a torch's line before its shot, so he faces it
LAN_SHOT_EDGE = 60           # He stops this far east of the pit's edge
LAN_SHOT_TRIES = 6
LAN_SHOT_AIM = math.radians(2)  # Link facing the torch this nearly (a shot's sphere and its flame's: about 25 across)
LAN_TREASURY_SQUARE_ON = 70  # In the treasury: its steps come within 100 of its bars (a slow walk stalls on a slope)
LAN_SHOT_WAIT = 90           # A shot's flight to the torch (its reach over its speed, and the torch's catching)


def lan(r):
    """(translation, {room: GridRoom}, {room: its description}, scene id, entrance): maker_rooms's"""
    return maker_rooms(r)


def lan_put(r, room, kind, k=0):
    """The `k`th put of `kind` in a room of the project (its JSON)"""
    puts = [p for p in lan(r)[2][room].get("put") or [] if p.get("kind") == kind]
    if len(puts) <= k:
        raise Fail("harness", f"the project's {room} has no {kind} {k}")
    return puts[k]


def lan_place(r, room, actor, k=0):
    """The `k`th place of `actor` (ACTOR_*) makerkit wrote in a room: its pos, rot and params"""
    places = [p for p in lan(r)[1][room].places if p.actor == actor]
    if len(places) <= k:
        raise Fail("harness", f"the translation's {room} has no {actor} {k}")
    return places[k]


def lan_door(r, kind, a, b):
    return maker_rooms_door_actor(r, maker_rooms_way(r, kind, a, b))


def lan_topup(r):
    g = r.g
    if g.player() and 0 < g.health() < LAN_LOW_HEALTH:
        g.set_health(g.health_capacity())
        r.lan_heals = getattr(r, "lan_heals", 0) + 1


def lan_chest_alpha(r, room, k=0):
    """A chest's alpha (En_Box's: 0 while it waits to appear, 255 once it has)"""
    x, _, z = lan_place(r, room, "ACTOR_EN_BOX", k).pos
    return r.g.m.u8(maker_rooms_actor(r, "ACTOR_EN_BOX", x, z) + maker_value(r, "offsetof(EnBox, alpha)"))


def lan_chest(r, room, k, label):
    """A chest of a room opened as a player does (the rooms route's vault chest): Link in front of it (its place's yaw
    is the way its front faces), walked at it until it stops him, A, until its chest flag (the project's) is set; then
    its item's box closed and Link free"""
    g = r.g
    place = lan_place(r, room, "ACTOR_EN_BOX", k)
    flag = lan_put(r, room, "chest", k)["flag"]
    x, _, z = place.pos
    maker_rooms_actor(r, "ACTOR_EN_BOX", x, z)
    if g.chest_flag(flag):
        raise Fail("place", f"{label}: its chest flag {flag} is set before it's opened")
    yaw = math.radians(place.rot[1])
    fx, fz = math.sin(yaw), math.cos(yaw)

    def ahead():
        lx, _, lz = g.link_pos()
        return (lx - x) * fx + (lz - z) * fz

    for attempt in range(PUZ_CHEST_TRIES):
        yield from r.walk_to(x + fx * 100, z + fz * 100, 6, 900, f"in front of {label}")
        for goal, tol, frames in ((MAKER_ROOMS_CHEST_FRONT, 4, 200), (0, 1, 40)):
            try:
                yield from r.walk_to(x + fx * goal, z + fz * goal, tol, frames, f"up to {label}",
                                     until=lambda: ahead() < MAKER_ROOMS_CHEST_FRONT - 18)
            except Fail:
                pass
        yield from r.idle(3)
        yield from r.press("A")
        try:
            yield from r.wait(lambda: g.chest_flag(flag), 60, f"{label}: its chest flag {flag}")
        except Fail:
            r.event(f"{label}: not opened (try {attempt + 1})")
            continue
        r.note(f"maker lantern: {label}: tries", attempt + 1)
        for _ in range(PUZ_GIVE_TEXT):
            if g.text_box():
                break
            yield
        yield from r.settle(1500, f"Link free after {label}")
        return
    raise Fail("place", f"{label} didn't open in {PUZ_CHEST_TRIES} tries ({r.describe()})")


def lan_switch(r, room, k, label):
    """Link onto a floor switch of a room until its switch flag is set (the game's own Obj_Switch)"""
    g = r.g
    flag = lan_put(r, room, "switch", k)["flag"]
    x, _, z = lan_place(r, room, "ACTOR_OBJ_SWITCH", k).pos
    if g.switch_flag(flag):
        raise Fail("place", f"{label}: its switch flag {flag} is set before Link is on it")
    yield from r.walk_to(x, z, 6, 900, f"Link onto {label}", until=lambda: g.switch_flag(flag))
    yield from r.wait(lambda: g.switch_flag(flag), PUZ_PRESS_FRAMES, f"{label}: its switch flag {flag} set")
    r.note(f"maker lantern: {label}", f"switch flag {flag} set")


def lan_event_look(r, room, label):
    """A room's event: its look (its cutscene on the side gate) over, its switch flag set"""
    g = r.g
    put = lan_put(r, room, "event")
    flag = put["then"]["set"]["switch"]
    x, _, z = lan_place(r, room, "ACTOR_EN_MAKER_EVENT").pos
    actor = puz_actor_at(r, manifest_actor(r, "ACTOR_EN_MAKER_EVENT"), (x, 0, z))
    if actor is None:
        raise Fail("place", f"{label}: the room's event isn't in play at ({x}, {z})")
    cs = actor + maker_value(r, "offsetof(EnMakerEvent, cs)")
    yield from r.wait(lambda: g.switch_flag(flag), 300, f"{label}: the event sets switch flag {flag}",
                      seen=r.describe)
    done = maker_value(r, "EN_MAKER_EVENT_STATE_DONE")
    yield from r.wait(lambda: puz_event_field(r, actor, "state") == done and not g.boss_cs_on(cs), 600,
                      f"{label}: its look over and the event done", seen=r.describe)
    yield from r.settle(300, f"Link free after {label}'s look")
    r.note(f"maker lantern: {label}", f"switch flag {flag}, a look of {put['look']['seconds']} s")
    return flag


def lan_climb(r, x, z, top, label):
    """Link up a face east of him, onto the floor `top` high at (x, z), as a player climbs: run at it until he's
    stopped against it, then A with the stick still held (a block's face climbs on A; a wall of the room's own takes
    him up by itself once he has pushed at it a moment: Player_ActionHandler_12). His height on the ground after is
    the floor's"""
    g = r.g
    for attempt in range(LAN_CLIMB_TRIES):
        still, last = 0, None
        pressed = False
        for i in range(300):
            lx, ly, lz = g.link_pos()
            if g.on_ground(g.player()) and abs(ly - top) < MAKER_ROOMS_FLOOR_NEAR and g.free():
                r.pad()
                r.note(f"maker lantern: {label}", f"y {ly:.0f}, try {attempt + 1}")
                return
            if g.link_held() not in (None, 0) or not g.free():
                r.pad()
                yield
                continue
            rel = math.atan2(x - lx, z - lz) - radians(g.camera_yaw())
            sx, sy = emulib.stick_toward(rel, emulib.STICK_REL_MAX)
            moved = last is not None and math.hypot(lx - last[0], lz - last[1]) > 0.5
            still = 0 if moved or last is None else still + 1
            last = (lx, lz)
            if still >= LAN_CLIMB_STILL and not pressed:
                pressed = True
                r.pad("A", x=sx, y=sy)
            else:
                r.pad(x=sx, y=sy)
            yield
        r.pad()
        r.event(f"{label}: not up (try {attempt + 1}): {r.describe()}")
        lx, _, lz = g.link_pos()
        yield from r.settle(300, f"Link free after {label}'s try")
        yield from r.walk_to(lx - LAN_FACE_RUN / 2, lz, 10, 200, f"back from {label}")
    raise Fail("place", f"{label}: Link not up in {LAN_CLIMB_TRIES} tries ({r.describe()})")


def lan_shoot(r, room, k, label):
    """A torch across the pit lit by the Ember Rod (on C-Left), as a player does: Link walked west along the torch's
    line from the room's east side until he faces it (within LAN_SHOT_AIM: still turning from the way he came, he's
    walked at it again), stopped short of the pit, the rod's shot fired, until its switch flag is set (Obj_Syokudai's
    own, lit by the shot's fire)"""
    g = r.g
    flag = lan_put(r, room, "torch", k)["flag"]
    x, _, z = lan_place(r, room, "ACTOR_OBJ_SYOKUDAI", k).pos
    d = lan(r)[2][room]
    edge = d["at"][0] + d["cell"] * max(i for row in d["cells"] for i, c in enumerate(row) if c == "p") + d["cell"]
    stand = edge + LAN_SHOT_EDGE
    if g.switch_flag(flag):
        raise Fail("place", f"{label}: its switch flag {flag} is set before it's lit")
    shots = 0
    for attempt in range(LAN_SHOT_TRIES):
        yield from r.walk_to(stand + LAN_SHOT_RUN, z, 4, 900, f"east of {label}, on its line")
        yield from r.walk_to(stand, z, 6, 300, f"{label}: Link walked west at it, short of the pit")
        yield from r.idle(4)
        lx, _, lz = g.link_pos()
        off = math.atan2(x - lx, z - lz) - g.yaw(g.player()) * math.pi / 0x8000
        off = (off + math.pi) % (2 * math.pi) - math.pi
        r.event(f"{label}: Link {math.hypot(x - lx, z - lz):.0f} from it, {math.degrees(off):.1f} degrees off")
        if abs(off) > LAN_SHOT_AIM:
            continue
        lan_topup(r)
        shots += 1
        yield from r.press("CLEFT")
        try:
            yield from r.wait(lambda: g.switch_flag(flag), LAN_SHOT_WAIT, f"{label}: its switch flag {flag}")
        except Fail:
            r.event(f"{label}: not lit by shot {shots} ({len(maker_items_shots(r))} shots out)")
            continue
        r.note(f"maker lantern: {label}", f"lit from {math.hypot(x - lx, z - lz):.0f} away by shot {shots}, "
                                          f"{attempt + 1} walks at it")
        return
    raise Fail("place", f"{label}: the rod's shots ({shots}) didn't light it in {LAN_SHOT_TRIES} walks at it "
                        f"({r.describe()})")


# ------------------------------------------------------------------------------------------------------------------
# The steps

MAKER_LAN_WICK = "maker lantern: Wick at the gate sets the quest"
MAKER_LAN_HALL = "maker lantern: the hall, its sign, and the works' door locked by a key"
MAKER_LAN_CRYPT = "maker lantern: the crypt's bars shut behind Link while its enemies stand"
MAKER_LAN_CLEAR = "maker lantern: the crypt cleared (its enemies killed by the harness): its bars open, its chest shows"
MAKER_LAN_KEY = "maker lantern: the crypt's chest, the small key"
MAKER_LAN_WORKS = "maker lantern: the key opens the works' door"
MAKER_LAN_BLOCK = "maker lantern: a floor switch, and the block pushed up against the ledge"
MAKER_LAN_LEDGE = "maker lantern: up the block onto the ledge, the second switch: the treasury's bars open"
MAKER_LAN_ROD = "maker lantern: the Ember Rod taken in the treasury, put on C-Left, and its chest"
MAKER_LAN_GALLERY = "maker lantern: up to the gallery, the boss door locked, the door to the lantern hall"
MAKER_LAN_LANTERNS = "maker lantern: the far lanterns lit across the pit by the rod, the big chest shows"
MAKER_LAN_BOSS_KEY = "maker lantern: the big chest's boss key"
MAKER_LAN_BOSS_DOOR = "maker lantern: back to the gallery, the boss door opened by the boss key, shut behind Link"
MAKER_LAN_WARP = "maker lantern: its blue warp back to the gate"
MAKER_LAN_THANKS = "maker lantern: Wick's thanks, and his piece of heart"
MAKER_LAN_OUT = "maker lantern: out by the gate's way back to South Clock Town's door"


def step_maker_lan_wick(r):
    put, _ = people_put(r, "Wick")
    yield from people_talk(r, put, "wick_hello", "Wick")
    yield from people_next(r, "Wick's hello", "wick_hello2")
    yield from people_next(r, "Wick's story", "wick_hello3")
    r.screen("maker lantern: Wick sets the quest")
    yield from people_next(r, "Wick's quest")
    yield from r.settle(300, "Link free after Wick's talk")
    if puz_maker_flag(r, "wick_paid"):
        raise Fail("place", "Wick's flag wick_paid is set before the boss is beaten")


def step_maker_lan_hall(r):
    _, R, _, scene, _ = lan(r)
    yield from maker_rooms_open(r, lan_door(r, "door", "gate", "hall"), "the door to the hall", scene,
                                room=R["hall"].index)
    yield from r.settle(300, "Link free in the hall")
    r.checkpoint("maker lantern: the hall")
    put, _ = people_put(r, "sign")
    yield from people_talk(r, put, "hall_sign", "the hall's sign")
    yield from people_next(r, "the hall's sign")
    yield from r.settle(300, "Link free after the sign")
    yield from puz_check_keys(r, -1, "in the hall, no key had yet")
    yield from maker_rooms_locked(r, lan_door(r, "door", "hall", "works"), "the works' door, with no small key")


def step_maker_lan_crypt(r):
    g = r.g
    _, R, _, scene, _ = lan(r)
    door = lan_door(r, "shutter", "hall", "crypt")
    yield from maker_rooms_open(r, door, "the crypt's bars", scene, room=R["crypt"].index)
    lan_topup(r)
    yield from r.settle(300, "Link free in the crypt, its bars shut behind him")
    crypt = R["crypt"].index
    enemies = [a for a in g.actors(L["ACTORCAT_ENEMY"]) if g.actor_room(a[0]) == crypt]
    r.note("maker lantern: the crypt's enemies", len(enemies))
    if len(enemies) != len([p for p in lan(r)[2]["crypt"]["put"] if p["kind"] == "enemy"]):
        raise Fail("place", f"{len(enemies)} enemies in the crypt, the project puts "
                            f"{len([p for p in lan(r)[2]['crypt']['put'] if p['kind'] == 'enemy'])}")
    if any(g.cleared(crypt)):
        raise Fail("place", f"the crypt reads cleared {g.cleared(crypt)} with its enemies standing")
    if lan_chest_alpha(r, "crypt") != 0:
        raise Fail("place", "the crypt's chest is seen before the crypt is cleared")
    yield from puz_locked(r, door, "the crypt's bars, its enemies standing")
    lan_topup(r)
    r.note("maker lantern: the crypt's bars", "shut while its enemies stand")


def step_maker_lan_clear(r):
    g = r.g
    _, R, _, _, _ = lan(r)
    crypt = R["crypt"].index
    enemies = [a for a in g.actors(L["ACTORCAT_ENEMY"]) if g.actor_room(a[0]) == crypt]
    r.note("maker lantern: the crypt's enemies, killed by the harness", len(enemies))
    for a in enemies:
        g.kill_actor(a[0])
    yield from r.wait(lambda: g.cleared(crypt)[1], 60, "the crypt's clear (the game's, as its last enemy goes)")
    yield from r.wait(lambda: lan_chest_alpha(r, "crypt") == 255, 200, "the crypt's chest appeared at its clear",
                      seen=lambda: f"alpha {lan_chest_alpha(r, 'crypt')}")
    yield from r.wait(lambda: g.cleared(crypt)[0], 200, "the bars open (they keep the clear for the scene)")
    yield from r.settle(300, "Link free once the crypt's clear")
    r.checkpoint("maker lantern: the crypt cleared")


def step_maker_lan_key(r):
    yield from maker_rooms_walk(r, "crypt", (3, 2), "down the crypt's steps", slow=MAKER_ROOMS_UPHILL)
    yield from lan_chest(r, "crypt", 0, "the crypt's chest")
    yield from puz_check_keys(r, 1, "the small key taken")


def step_maker_lan_works(r):
    g = r.g
    _, R, _, scene, _ = lan(r)
    yield from maker_rooms_walk(r, "crypt", (6, 2), "up the crypt's steps", slow=MAKER_ROOMS_UPHILL)
    yield from maker_rooms_open(r, lan_door(r, "shutter", "hall", "crypt"), "the crypt's bars, open", scene,
                                room=R["hall"].index)
    yield from r.settle(300, "Link free in the hall again")
    way = maker_rooms_way(r, "door", "hall", "works")
    flag = way.lock["key"]
    if g.switch_flag(flag):
        raise Fail("place", f"the works' door's switch flag {flag} is set before it's unlocked")
    yield from maker_rooms_open(r, maker_rooms_door_actor(r, way), "the works' door, with the small key", scene,
                                room=R["works"].index)
    yield from r.wait(lambda: g.switch_flag(flag), 60, f"the door's switch flag {flag}, set as it was unlocked")
    yield from r.settle(300, "Link free in the works")
    yield from puz_check_keys(r, 0, "the key spent on the works' door")
    r.checkpoint("maker lantern: the works")


def step_maker_lan_block(r):
    g = r.g
    _, R, D, _, _ = lan(r)
    yield from lan_switch(r, "works", 0, "the works' first switch")
    put = lan_put(r, "works", "block")
    x, y, z = lan_place(r, "works", "ACTOR_OBJ_OSHIHIKI").pos
    half = PUZ_BLOCK_HALF[put.get("size", "medium")]
    block = puz_actor_at(r, manifest_actor(r, "ACTOR_OBJ_OSHIHIKI"), (x, y, z))
    if block is None:
        raise Fail("place", f"the block isn't in play at its spot ({x}, {z})")
    # The ledge's face: the first of the row's cells that's the ledge's brush (the room's own floor's higher)
    d = D["works"]
    row = d["cells"][(z - d["at"][1]) // d["cell"]]
    face = d["at"][0] + d["cell"] * min(i for i, c in enumerate(row) if c != row[0])
    goal = face - half
    pushes = round((goal - x) / PUZ_PUSH)
    if goal - x != pushes * PUZ_PUSH:
        raise Fail("harness", f"the block at {x} isn't a whole number of pushes from the ledge's face at {face}")
    # Link at its west face, square on, then A (the grab) still, then A and the stick east (the push), as the puzzles
    # route pushes its block west
    yield from r.walk_to(x - half - 60, z, 4, 900, "Link west of the block")
    try:
        yield from r.walk_to(x - half - 4, z, 2, 120, "Link at the block's face")
    except Fail:
        pass
    r.pad()
    yield from r.idle(10)
    for frame in range(900):
        if g.pos(block)[0] >= goal - PUZ_PUSH / 2:
            break
        if frame < 8:
            r.pad("A")
        else:
            rel = math.atan2(1000, 0) - radians(g.camera_yaw())
            sx, sy = emulib.stick_toward(rel, emulib.STICK_REL_MAX)
            r.pad("A", x=sx, y=sy)
        yield
    else:
        raise Fail("place", f"the block didn't go {pushes} pushes east (at {g.pos(block)}; {r.describe()})")
    r.pad()
    rest = yield from puz_still(r, block, label="the block")
    yield from r.walk_to(g.link_pos()[0] - 60, z, 10, 200, "Link back from the block")
    r.note("maker lantern: the block", f"from ({x}, {z}) to ({rest[0]}, {rest[2]}), {pushes} pushes, the ledge's "
                                       f"face at {face}")
    if abs(rest[0] - goal) > 0.5 or abs(rest[2] - z) > 0.5:
        raise Fail("place", f"the block came to rest at {rest}, not against the ledge at ({goal}, {z})")


def step_maker_lan_ledge(r):
    g = r.g
    _, R, D, scene, _ = lan(r)
    bx, by, bz = lan_place(r, "works", "ACTOR_OBJ_OSHIHIKI").pos
    block = puz_actor_at(r, manifest_actor(r, "ACTOR_OBJ_OSHIHIKI"), (bx, by, bz), near=200)
    x, _, z = g.pos(block)
    half = PUZ_BLOCK_HALF[lan_put(r, "works", "block").get("size", "medium")]
    yield from r.walk_to(x - half - LAN_FACE_RUN, z, 4, 600, "Link west of the block, square on")
    yield from lan_climb(r, x, z, 2 * half, "up onto the block")
    sx, sy, sz = R["works"].spot(list(lan_put(r, "works", "switch", 1)["cell"]), "the ledge's switch")
    yield from lan_climb(r, sx, sz, sy, "up onto the ledge")
    r.checkpoint("maker lantern: on the works' ledge")
    yield from lan_switch(r, "works", 1, "the switch on the ledge")
    flag = yield from lan_event_look(r, "works", "the works' event")
    way = maker_rooms_way(r, "shutter", "treasury", "works")
    if way.lock != flag:  # (a switch lock's flag, as the translation keeps it)
        raise Fail("harness", f"the treasury's bars are locked by switch {way.lock}, the event sets {flag}")
    # Down off the ledge, and through the bars its flag opened
    yield from maker_rooms_walk(r, "works", (3, 1), "down off the ledge")
    yield from maker_rooms_open(r, maker_rooms_door_actor(r, way), "the treasury's bars, open", scene,
                                room=R["treasury"].index)
    yield from r.settle(300, "Link free in the treasury")
    r.checkpoint("maker lantern: the treasury")


def step_maker_lan_rod(r):
    g = r.g
    yield from maker_rooms_walk(r, "treasury", (1, 1), "up the treasury's steps onto its dais",
                                slow=MAKER_ROOMS_UPHILL)
    lan_topup(r)
    yield from maker_items_take(r, "rod")
    maker_items_equip(r, "rod", L["EQUIP_SLOT_C_LEFT"])
    before = g.rupees()
    yield from lan_chest(r, "treasury", 0, "the treasury's chest")
    want = {"GI_RUPEE_RED": 20, "GI_RUPEE_PURPLE": 50, "GI_RUPEE_BLUE": 5}[lan_put(r, "treasury", "chest")["item"]]
    yield from r.wait(lambda: g.rupees() - before == want, 200, f"rupees up {want} ({before} before)",
                      seen=lambda: f"{g.rupees()}")
    r.note("maker lantern: rupees", f"{before} -> {g.rupees()}")


def step_maker_lan_gallery(r):
    g = r.g
    _, R, _, scene, _ = lan(r)
    yield from maker_rooms_walk(r, "treasury", (2, 3), "down the treasury's steps")
    yield from maker_rooms_open(r, lan_door(r, "shutter", "treasury", "works"), "the treasury's bars, back", scene,
                                room=R["works"].index, out=LAN_TREASURY_SQUARE_ON)
    yield from maker_rooms_open(r, lan_door(r, "door", "hall", "works"), "the works' door, back", scene,
                                room=R["hall"].index)
    yield from r.settle(300, "Link free in the hall")
    yield from maker_rooms_walk(r, "hall", (7, 4), "the foot of the hall's east stairs")
    yield from maker_rooms_walk(r, "hall", (7, 1), "up the east stairs onto the gallery", slow=MAKER_ROOMS_UPHILL)
    yield from puz_check_keys(r, 0, "on the gallery, no boss key had yet", boss=False)
    yield from maker_rooms_locked(r, lan_door(r, "boss", "lair", "hall"), "the boss door, with no boss key")
    yield from maker_rooms_open(r, lan_door(r, "shutter", "hall", "lantern"), "the door to the lantern hall", scene,
                                room=R["lantern"].index)
    yield from r.settle(300, "Link free in the lantern hall")
    r.checkpoint("maker lantern: the lantern hall")


def step_maker_lan_lanterns(r):
    g = r.g
    if lan_chest_alpha(r, "lantern") != 0:
        raise Fail("place", "the big chest is seen before the lanterns are lit")
    yield from lan_shoot(r, "lantern", 0, "the far north lantern")
    if g.switch_flag(lan_put(r, "lantern", "event")["then"]["set"]["switch"]):
        raise Fail("place", "the lantern hall's event happened with one lantern lit")
    yield from lan_shoot(r, "lantern", 1, "the far south lantern")
    yield from lan_event_look(r, "lantern", "the lantern hall's event")
    yield from r.wait(lambda: lan_chest_alpha(r, "lantern") == 255, 300, "the big chest appeared on its flag",
                      seen=lambda: f"alpha {lan_chest_alpha(r, 'lantern')}")
    r.screen("maker lantern: the big chest")


def step_maker_lan_boss_key(r):
    yield from lan_chest(r, "lantern", 0, "the big chest")
    yield from puz_check_keys(r, 0, "the boss key taken", boss=True)


def step_maker_lan_boss_door(r):
    g = r.g
    _, R, _, scene, _ = lan(r)
    yield from maker_rooms_open(r, lan_door(r, "shutter", "hall", "lantern"), "the door back to the hall", scene,
                                room=R["hall"].index)
    yield from r.settle(300, "Link free in the hall")
    way = maker_rooms_way(r, "boss", "lair", "hall")
    flag = way.lock["key"]
    door = maker_rooms_door_actor(r, way)
    yield from maker_rooms_open(r, door, "the boss door", scene, room=R["lair"].index)
    yield from r.wait(lambda: g.switch_flag(flag), 60, f"the boss door's switch flag {flag}, set as it was unlocked")
    # The boss door lives through the room change (its object at the head of both rooms' lists) and shuts behind Link,
    # which finishes it: the hall let go (prevRoom -1), as the boss's seal waits for
    yield from r.wait(lambda: (g.rooms_loaded() or {}).get("prev") == -1 and maker_rooms_alive(r, door), 600,
                      "the boss door shut behind Link, the room change finished (the hall let go)", kind="place",
                      seen=lambda: f"{g.rooms_loaded()}, the door in play: {maker_rooms_alive(r, door)}")
    r.note("maker lantern: the boss door", f"shut behind Link, the rooms {g.rooms_loaded()}")
    yield from r.settle(300, "Link free in the lair")
    yield from puz_check_keys(r, 0, "the boss key kept (the boss door takes none)", boss=True)
    # The boss route's steps from here: their state (its arena step's)
    r.maker_boss_cards = []
    r.maker_boss_door = door
    boss = maker_boss_actor(r)
    if boss is None:
        raise Fail("place", "the boss isn't in the lair (Boss_Maker isn't among the actors)")
    yield from r.wait(lambda: maker_boss_get(r, boss, "f.body.ready"), 300, "the boss's look taken from its object",
                      kind="place")
    if maker_boss_state(r, boss) != maker_value(r, "BOSS_MAKER_STATE_WAIT"):
        raise Fail("place", f"the boss is in state {maker_boss_state(r, boss)} before Link walks in, not waiting")
    lan_topup(r)


def step_maker_lan_warp(r):
    g = r.g
    t, R, _, _, _ = lan(r)
    yield from step_maker_boss_warp(r)
    spawn = t.spawns[0]
    lx, ly, lz = g.link_pos()
    r.note("maker lantern: after the blue warp", f"({lx:.0f}, {ly:.0f}, {lz:.0f}) in room {g.room()}, spawn 0 at "
                                                 f"{spawn.pos} in room {spawn.room}")
    if g.room() != spawn.room or math.hypot(lx - spawn.pos[0], lz - spawn.pos[2]) > MAKER_ROOMS_SPAWN_NEAR:
        raise Fail("place", f"the blue warp \"back\" left Link at ({lx:.0f}, {lz:.0f}) in room {g.room()}, not by "
                            f"the keep's entrance (spawn 0, room {spawn.room})")
    r.checkpoint("maker lantern: back at the gate")


def step_maker_lan_thanks(r):
    g = r.g
    put, _ = people_put(r, "Wick")
    pieces = g.heart_pieces()
    yield from people_talk(r, put, "wick_thanks", "Wick, the boss beaten")
    yield from people_next(r, "Wick's thanks", "wick_gift")
    yield from people_printed(r, "Wick's gift")
    yield from r.press("A")
    # The game's piece of heart held up, its words gone through (its count up as they show), the talk over
    yield from r.settle(PEOPLE_GIFT_FRAMES, "Link free after Wick's piece of heart",
                        until=lambda: g.heart_pieces() != pieces)
    r.note("maker lantern: Wick's gift", f"pieces of heart {pieces} -> {g.heart_pieces()}, wick_paid "
                                         f"{puz_maker_flag(r, 'wick_paid')}")
    if g.heart_pieces() != (pieces + 1) % 4 or not puz_maker_flag(r, "wick_paid"):
        raise Fail("place", f"Wick's gift: pieces of heart {pieces} -> {g.heart_pieces()}, wick_paid "
                            f"{puz_maker_flag(r, 'wick_paid')}")
    yield from people_talk(r, put, "wick_after", "Wick, again")
    yield from people_next(r, "Wick, again")
    yield from r.settle(300, "Link free after Wick's last word")


def step_maker_lan_out(r):
    g = r.g
    _, R, _, scene, _ = lan(r)
    # The gate's way back: its cell of the exit brush (a brush's exit pads aren't a room's boxed exits)
    d = lan(r)[2]["gate"]
    cell = [(i, j) for j, row in enumerate(d["cells"]) for i, c in enumerate(row)
            if isinstance(d["legend"].get(c), dict) and "exit" in d["legend"][c]][0]
    x, z = maker_rooms_middle(r, "gate", cell)
    yield from r.walk_to(x, z, 15, 900, "Link onto the gate's way back",
                         until=lambda: g.transition()[0] != 0 or g.scene() != scene)
    yield from r.wait(lambda: in_play(g, L["SCENE_CLOCKTOWER"]) and g.transition() == (0, L["TRANS_MODE_OFF"]), 1200,
                      "back in South Clock Town", kind="place", seen=r.describe)
    yield from r.settle(900, "Link free in South Clock Town")
    lx, ly, lz = g.link_pos()
    dx, _, dz = r.maker_door_pos
    r.note("maker lantern: back out", f"({lx:.0f}, {ly:.0f}, {lz:.0f}), {math.hypot(lx - dx, lz - dz):.0f} from the "
                                      "door")
    r.note("maker lantern: Link's health topped up by the harness (outside the fight)", getattr(r, "lan_heals", 0))
    if math.hypot(lx - dx, lz - dz) > MAKER_WAY_BACK_NEAR:
        raise Fail("place", f"Link came back out at ({lx:.0f}, {lz:.0f}), not by the keep's door ({dx:.0f}, {dz:.0f})")


ROUTES["maker_lantern"] = START[:5] + [
    Step(MAKER_CORE_DOOR, step_maker_core_door, critical=True),
    Step(MAKER_CORE_SCENE, step_maker_core_scene, critical=True),
    Step(MAKER_LAN_WICK, step_maker_lan_wick, critical=True),
    Step(MAKER_LAN_HALL, step_maker_lan_hall, critical=True),
    Step(MAKER_LAN_CRYPT, step_maker_lan_crypt, critical=True),
    Step(MAKER_LAN_CLEAR, step_maker_lan_clear, critical=True),
    Step(MAKER_LAN_KEY, step_maker_lan_key, critical=True),
    Step(MAKER_LAN_WORKS, step_maker_lan_works, critical=True),
    Step(MAKER_LAN_BLOCK, step_maker_lan_block, critical=True),
    Step(MAKER_LAN_LEDGE, step_maker_lan_ledge, critical=True),
    Step(MAKER_LAN_ROD, step_maker_lan_rod, critical=True),
    Step(MAKER_LAN_GALLERY, step_maker_lan_gallery, critical=True),
    Step(MAKER_LAN_LANTERNS, step_maker_lan_lanterns, critical=True),
    Step(MAKER_LAN_BOSS_KEY, step_maker_lan_boss_key, critical=True),
    Step(MAKER_LAN_BOSS_DOOR, step_maker_lan_boss_door, critical=True),
    Step(MAKER_BOSS_START, step_maker_boss_start, critical=True),
    Step(MAKER_BOSS_HURT, step_maker_boss_hurt, critical=True),
    Step(MAKER_BOSS_PHASE, step_maker_boss_phase, critical=True),
    Step(MAKER_BOSS_BEATEN, step_maker_boss_beaten, critical=True),
    Step(MAKER_BOSS_HEART, step_maker_boss_heart, critical=True),
    Step(MAKER_LAN_WARP, step_maker_lan_warp, critical=True),
    Step(MAKER_LAN_THANKS, step_maker_lan_thanks, critical=True),
    Step(MAKER_LAN_OUT, step_maker_lan_out),
    Step(MAKER_MEMORY, step_maker_memory),
]
