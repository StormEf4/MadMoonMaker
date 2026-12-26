"""
The Zelda maker's route of the game's own fights, maker_fights (maker/projects/fights.json's; maker/README.md, "The
boss"), and of what Link begins with ("What Link begins with"): a test build's Link with all his project says he begins
with, and no more; the shutter into a hall that seals behind him, the Wizrobe's fight begun by its keeper
(Boss_Maker_Game) with the clock held and the scene's own music going on, a game over in it and the choice to go back
into it, then he's beaten: his flag set, the hall cleared the game's way (its chest there, its shutters open); then,
down a way out, Odolwa's own ring: his lair's lights, his entrance, a game over and straight back into it (Link came in
where the fight began), his defeat, his heart container taken, and his blue warp, which leads where the project says.

It's the keeper that's tried, not the game's bosses: Link's health is topped up as he fights, Odolwa's is set to the
last blow's by the harness and the blow is Link's sword's, and the Wizrobe's blows are put on him as the collision
check leaves them (he's gone from a stand as soon as Link comes near). Every number is the project's as makerkit writes
it (maker.py's maker_setup) or the runtime's manifest's.

Part of tools/playtest/route.py (the runtime's copy only, after maker_boss.py): its names are route.py's globals.
"""

import struct as _struct

FIGHTS_LINK = "maker fights: Link begins with what the project says"
FIGHTS_HALL = "maker fights: into the Wizrobe's hall: it seals, and his fight begins"
FIGHTS_WON = "maker fights: he's beaten: his flag, the hall cleared the game's way"
FIGHTS_RING = "maker fights: Odolwa's ring: his entrance, then his fight"
FIGHTS_CONTINUE = "maker fights: a game over in it, and the choice to go back into it"
FIGHTS_AGAIN = "maker fights: a game over in it, and straight back into it"
FIGHTS_BEATEN = "maker fights: Odolwa beaten, his heart container and his blue warp out"
FIGHTS_HEART = "maker fights: his heart container taken"
FIGHTS_WARP = "maker fights: his blue warp, to where the project says"

FIGHTS_CLOCK_FRAMES = 60   # The clock's watched for this long in a fight
FIGHTS_BLOW_EVERY = 45     # A blow of the harness's comes this often
FIGHTS_REACH = 150         # Link swings when the middle of Odolwa is this near
FIGHTS_LOW_HEALTH = 48
FIGHTS_BUDGET = 6000       # Frames a fight's given, its cutscenes with it


def fights_keeper(r):
    """The room's fight's keeper, or None"""
    want = maker_value(r, "ACTOR_BOSS_MAKER_GAME")
    return next((a[0] for a in r.g.actors() if a[1] == want), None)


def fights_get(r, keeper, field):
    return r.g.m.u8(keeper + maker_value(r, f"offsetof(BossMakerGame, {field})"))


def fights_state(r):
    """What its keeper says of the fight: its BOSS_MAKER_GAME_STATE_*'s last word, or None with no keeper in play"""
    keeper = fights_keeper(r) if r.g.kind() == "play" and r.g.player() else None
    if keeper is None:
        return None
    at = fights_get(r, keeper, "state")
    return next(k for k in ("WAIT", "THERE", "FIGHT", "WON", "REWARD")
                if maker_value(r, f"BOSS_MAKER_GAME_STATE_{k}") == at)


def fights_foe(r, actor):
    """An actor of the game's by its name, or None"""
    want = maker_setup(r)[1]["actors"][actor]
    return next((a[0] for a in r.g.actors() if a[1] == want), None)


def fights_topup(r):
    if r.g.player() and 0 < r.g.health() < FIGHTS_LOW_HEALTH:
        r.g.set_health(r.g.health_capacity())


def fights_clock_held(r, label):
    g = r.g
    t0 = g.time()
    for _ in range(FIGHTS_CLOCK_FRAMES):
        fights_topup(r)
        yield
    r.note(f"{label}: the clock", f"0x{t0:04X} -> 0x{g.time():04X} over {FIGHTS_CLOCK_FRAMES} frames")
    if g.time() != t0:
        raise Fail("place", f"{label}: the clock ran in the fight: 0x{t0:04X} -> 0x{g.time():04X}")


def fights_flag(r, name):
    """A flag of the project's, as the save has it"""
    ctx = maker_setup(r)[3]
    return r.g.flag(f"MOD_PLACE_FLAG_MAKER_KEEP_{ctx.flags[name]:02}")


def fights_here(r, name):
    """The project's scene `name`, Link in play in it"""
    return in_play(r.g, maker_scene_id(r, name)) and r.g.transition() == (0, L["TRANS_MODE_OFF"])


def step_fights_link(r):
    """The start record laid over a new file's Link: each thing of it as the save has it"""
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    if ctx.test is None:
        raise Fail("harness", "maker_fights plays a test build (MAKER_TEST)")
    yield from r.wait(lambda: fights_here(r, "hall"), 1200, "the hall's porch", kind="place", seen=r.describe)
    yield from r.settle(600, "Link free in the porch")
    want = project["link"]
    rec, = ctx.tables[maker_value(r, "MOD_MAKER_TABLE_START")][1]
    slots, counts = (maker_value(r, f"MOD_MAKER_START_{k}") for k in ("ITEMS", "AMMO"))
    ammo = _struct.unpack_from(f">{counts}b", rec, slots)
    got = {"hearts": g.health_capacity() // 16, "health": g.health(), "rupees": g.rupees(),
           "items": bytes(g.item(k) for k in range(slots)).hex(),
           "ammo": [g.ammo(k) if n else 0 for k, n in enumerate(ammo)],
           "songs": [s for s in ("SONATA", "LULLABY", "BOSSA_NOVA", "ELEGY", "OATH")
                     if g.has_quest(maker_value(r, f"QUEST_SONG_{s}"))],
           "buttons": [g.c_item(b)[0] for b in (L["EQUIP_SLOT_C_LEFT"], L["EQUIP_SLOT_C_LEFT"] + 1,
                                                L["EQUIP_SLOT_C_LEFT"] + 2)]}
    said = {"hearts": want["hearts"], "health": want["hearts"] * 16, "rupees": want["rupees"],
            "items": rec[:slots].hex(), "ammo": [max(n, 0) for n in ammo], "songs": [s.upper() for s in want["songs"]],
            "buttons": [maker_value(r, f"ITEM_{k}") for k in ("BOW_FIRE", "NONE", "BOMB")]}
    r.note("maker fights: Link", got)
    if got != said:
        raise Fail("place", f"Link begins with {got}, not {said}")
    r.fights_day = g.day()


def step_fights_hall(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    scene = ctx.scenes["hall"]
    door = maker_core_transition(r, scene, 0, 1)
    yield from maker_open_door(r, door, maker_scene_id(r, "hall"), "the hall's shutter", room=1)
    if fights_state(r) not in ("WAIT", "THERE"):
        raise Fail("place", f"the fight is at {fights_state(r)} before Link's well inside")
    song = g.main_music_id()
    x, z = maker_spot(scene, "court", "middle")
    yield from r.walk_to(x, z + 350, 40, 900, "Link into the hall", until=lambda: fights_state(r) == "FIGHT")
    r.pad()
    yield from r.wait(lambda: fights_state(r) == "FIGHT", 600, "the fight begun", kind="place", seen=r.describe)
    sealed = fights_get(r, fights_keeper(r), "room.sealed")
    r.note("maker fights: the hall sealed (MODBOSS_SEAL_*)", sealed)
    if not sealed:
        raise Fail("place", "the hall isn't sealed as its fight begins")
    yield from r.wait(lambda: fights_foe(r, "ACTOR_EN_WIZ"), 300, "the Wizrobe in his hall", kind="place", seen=r.describe)
    yield from fights_clock_held(r, "maker fights: the Wizrobe")
    r.note("maker fights: the hall's music", f"0x{song:02X} -> 0x{g.main_music_id():02X}")
    if g.main_music_id() != song:
        raise Fail("music", f"a quiet Wizrobe's fight changed the scene's music (0x{song:02X} -> "
                            f"0x{g.main_music_id():02X})")


def fights_blow(r, wizrobe):
    """A blow of Link's on the Wizrobe as the collision check leaves one, his last"""
    m, v = r.g.m, lambda e: maker_value(r, f"offsetof(EnWiz, {e})")
    r.g.set_actor_health(wizrobe, 1)
    m.write_u8(wizrobe + L["Actor.colChkInfo.damage"], 1)
    m.write_u8(wizrobe + v("actor.colChkInfo.damageEffect"), 15)
    at = wizrobe + v("collider.base.acFlags")
    m.write_u8(at, m.u8(at) | maker_value(r, "AC_HIT"))


def step_fights_won(r):
    g = r.g
    done = 0
    for i in range(FIGHTS_BUDGET):
        if fights_state(r) in ("WON", "REWARD"):
            break
        fights_topup(r)
        foe = fights_foe(r, "ACTOR_EN_WIZ")
        if foe and g.actor_health(foe) and g.free() and i % FIGHTS_BLOW_EVERY < 4:
            done += i % FIGHTS_BLOW_EVERY == 0
            fights_blow(r, foe)
        yield
    r.note("maker fights: the harness's blows on the Wizrobe", done)
    yield from r.wait(lambda: fights_state(r) == "REWARD", 900, "his defeat", kind="place", seen=r.describe)
    yield from r.settle(600, "Link free after it")
    if not fights_flag(r, "wizard_beaten"):
        raise Fail("place", "the Wizrobe's beaten and his flag isn't set")
    if fights_get(r, fights_keeper(r), "room.sealed"):
        raise Fail("place", "the Wizrobe's beaten and the hall is still sealed")
    # Cleared, the game's way: the chest it brings, and the shutter on through
    box = maker_setup(r)[1]["actors"]["ACTOR_EN_BOX"]
    yield from r.wait(lambda: any(a[1] == box and g.drawn(a[0]) for a in g.actors()), 600, "the hall's chest come",
                      kind="place", seen=r.describe)
    scene = maker_setup(r)[3].scenes["hall"]
    yield from r.settle(600, "Link free as it comes")
    door = maker_core_transition(r, scene, 1, 2)
    yield from maker_open_door(r, door, maker_scene_id(r, "hall"), "the shutter past him", room=2)


def step_fights_ring(r):
    g = r.g
    x, z = maker_spot(maker_setup(r)[3].scenes["hall"], "stair", "middle")
    yield from r.walk_to(x, z - 260, 10, 900, "Link to the way down", until=lambda: not fights_here(r, "hall"))
    r.pad()
    yield from r.wait(lambda: fights_here(r, "ring"), 1200, "Odolwa's ring", kind="place", seen=r.describe)
    yield from r.wait(lambda: fights_state(r) == "FIGHT", 1200, "Odolwa's fight begun", kind="place", seen=r.describe)
    keeper = fights_keeper(r)
    if not fights_get(r, keeper, "lightsIn"):
        raise Fail("place", "Odolwa's ring hasn't his lair's lights")
    # He comes down as Link nears the middle of it, in the game's own cutscene
    x, _, z = g.pos(keeper)
    yield from r.walk_to(x, z, 100, 900, "Link to the middle of the ring", until=lambda: not g.free())
    r.pad()
    yield from r.wait(lambda: not g.free(), 300, "his entrance", kind="place", seen=r.describe)
    yield from r.settle(1500, "his entrance over")
    yield from fights_clock_held(r, "maker fights: Odolwa")
    if fights_foe(r, "ACTOR_BOSS_01") is None:
        raise Fail("place", "Odolwa isn't in his ring")


def fights_game_over(r, scene, asks, label):
    """A game over in the fight that's on, and back into it: by the continue choice where Link came in somewhere else
    than the fight begins (`asks`), else at once"""
    g = r.g
    yield from r.wait(lambda: g.free() and g.on_ground(g.player()), 600, "Link on his feet in the fight", seen=r.describe)
    # (the fairy he began with would bring him round)
    g.give_item(L["SLOT_BOTTLE_1"], maker_value(r, "ITEM_NONE"))
    g.set_health(0)
    r.note(f"{label}: the harness took Link's fairy, and set his health", 0)
    yield from r.wait(lambda: g.game_over_state() not in (None, L["GAMEOVER_INACTIVE"]), 300, "the game over begun",
                      kind="place", seen=r.describe)
    yield from r.wait(lambda: g.kind() != "play" or g.transition()[0] != 0, 1500, "the game over's fade", seen=r.describe)
    yield from r.wait(lambda: fights_here(r, scene), 1500, "its room again, after the game over", kind="place",
                      seen=r.describe)
    want, seen = L["MOD_BOSS_TEXT_CONTINUE"], False
    for _ in range(900):
        if g.text_box() and g.text_id() == want:
            seen = True
            yield from r.idle(20)
            yield from r.press_until("A", lambda: not g.text_box(), "back into the fight (the first choice)",
                                     seen=r.describe)
        if fights_state(r) == "FIGHT" and g.free():
            break
        yield
    r.note(f"{label}: asked whether to go back into it", seen)
    if fights_state(r) != "FIGHT":
        raise Fail("place", f"its fight didn't begin again ({fights_state(r)}; {r.describe()})")
    if seen != asks:
        raise Fail("place", f"the continue choice was {'' if seen else 'not '}asked")
    if not fights_get(r, fights_keeper(r), "room.sealed"):
        raise Fail("place", "its room isn't sealed as its fight begins again")


def step_fights_continue(r):
    yield from fights_game_over(r, "hall", True, "maker fights: the Wizrobe")
    yield from fights_clock_held(r, "maker fights: the Wizrobe again")


def step_fights_again(r):
    yield from fights_game_over(r, "ring", False, "maker fights: Odolwa")
    yield from fights_clock_held(r, "maker fights: Odolwa again")
    if fights_foe(r, "ACTOR_BOSS_01") is None:
        raise Fail("place", "Odolwa isn't in his ring after the game over")


def step_fights_beaten(r):
    """Odolwa at his last health (the harness's), and Link at him with his sword till it's done"""
    g = r.g
    r.fights_hearts = g.health_capacity()
    swings = 0
    for i in range(FIGHTS_BUDGET):
        if fights_state(r) in ("WON", "REWARD"):
            break
        fights_topup(r)
        foe = fights_foe(r, "ACTOR_BOSS_01")
        if not foe or not g.free():
            r.pad()
            yield
            continue
        if g.actor_health(foe) > 1:
            g.set_actor_health(foe, 1)
        (bx, _, bz), (lx, _, lz) = g.pos(foe), g.link_pos()
        rel = math.atan2(bx - lx, bz - lz) - radians(g.camera_yaw())
        if math.hypot(bx - lx, bz - lz) > FIGHTS_REACH:
            sx, sy = emulib.stick_toward(rel, emulib.STICK_REL_MAX)
            r.pad(x=sx, y=sy)
        else:
            sx, sy = emulib.stick_toward(rel, WALK_SLOWEST)
            swings += i % 12 == 0
            r.pad(*(("B",) if i % 12 < 4 else ()), x=sx, y=sy)
        yield
    r.pad()
    r.note("maker fights: Link's swings at Odolwa", swings)
    yield from r.wait(lambda: fights_state(r) == "REWARD", 2400, "his last cutscene over, his reward out", kind="place",
                      seen=r.describe)
    yield from r.settle(900, "Link free after it")
    keeper = fights_keeper(r)
    r.note("maker fights: his reward", {k: fights_get(r, keeper, f"reward.{k}Out") for k in ("heart", "warp")})
    if not fights_flag(r, "odolwa_beaten"):
        raise Fail("place", "Odolwa's beaten and his flag isn't set")


def step_fights_heart(r):
    g = r.g
    keeper = fights_keeper(r)
    if fights_get(r, keeper, "reward.heartOut"):
        x, _, z = g.pos(keeper)
        warp = fights_foe(r, "ACTOR_DOOR_WARP1")
        if warp:
            (wx, _, wz), (lx, _, lz) = g.pos(warp), g.link_pos()
            for px, pz in maker_boss_round(lx, lz, x, z, wx, wz):
                yield from r.walk_to(px, pz, 20, 600, "Link round his blue warp")
        yield from r.walk_to(x, z, 15, 900, "Link at his heart container",
                             until=lambda: not fights_get(r, keeper, "reward.heartOut"))
    yield from r.settle(1500, "the heart container given", until=lambda: g.health_capacity() != r.fights_hearts)
    r.note("maker fights: Link's hearts", f"{r.fights_hearts // 16} -> {g.health_capacity() // 16}")
    if g.health_capacity() != r.fights_hearts + 16 or not fights_flag(r, "odolwa_heart"):
        raise Fail("place", f"his heart container left Link at {g.health_capacity() // 16} hearts, its flag "
                            f"{fights_flag(r, 'odolwa_heart')}")


def step_fights_warp(r):
    g = r.g
    project, _, _, ctx = maker_setup(r)
    yield from r.settle(900, "Link free")
    warp = fights_foe(r, "ACTOR_DOOR_WARP1")
    if warp is None:
        raise Fail("place", "his blue warp isn't out")
    x, _, z = g.pos(warp)
    yield from r.walk_to(x, z, 5, 900, "Link into his blue warp", until=lambda: not g.free())
    r.pad()
    yield from r.wait(lambda: fights_here(r, "hall"), 2400, "where his warp leads", kind="place", seen=r.describe)
    yield from r.settle(900, "Link free where it took him")
    room, (sx, sy, sz), _ = maker_spawn(ctx.scenes["hall"], 1)
    lx, ly, lz = g.link_pos()
    r.note("maker fights: Link after the warp", f"({lx:.0f}, {ly:.0f}, {lz:.0f}) in room {g.room()}")
    if g.room() != room or math.hypot(lx - sx, lz - sz) > MAKER_BOSS_SPAWN_NEAR:
        raise Fail("place", f"after the warp Link is at ({lx:.0f}, {lz:.0f}) in room {g.room()}, not at the spawn ({sx}, "
                            f"{sz}) in room {room}")
    if g.day() != r.fights_day:
        raise Fail("place", f"the day went from {r.fights_day} to {g.day()} over the two fights")


ROUTES["maker_fights"] = [
    Step("boot", step_boot),
    Step(FIGHTS_LINK, step_fights_link, critical=True),
    Step(FIGHTS_HALL, step_fights_hall, critical=True),
    Step(FIGHTS_CONTINUE, step_fights_continue, critical=True),
    Step(FIGHTS_WON, step_fights_won, critical=True),
    Step(FIGHTS_RING, step_fights_ring, critical=True),
    Step(FIGHTS_AGAIN, step_fights_again, critical=True),
    Step(FIGHTS_BEATEN, step_fights_beaten, critical=True),
    Step(FIGHTS_HEART, step_fights_heart),
    Step(FIGHTS_WARP, step_fights_warp),
    Step(MAKER_MEMORY, step_maker_memory),
]
