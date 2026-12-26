"""
The maker's items with a use of their own beyond a shot (maker/README.md, "Items"; projects/gear.json, route
maker_gear): a throw that strikes, comes back and brings a rupee with it, a smash that breaks a boulder, a stunning
shot, a ring of fire that takes magic and lights a torch, a guard no blow gets through, a spot marked and gone back to
from another room, and the two masks for the air. Played on a test build (MAKER_TEST: maker/test.sh's), the harness
putting the items on the C buttons and Link where each is tried.

Part of tools/playtest/route.py (the runtime's copy only: maker/runtime/parts/core.py's ROUTE_PARTS, after
maker_items.py), not a module of its own: its names are route.py's globals.
"""

GEAR_ARRIVE = "maker gear: Link in the court"
GEAR_THROW = "maker gear: the blade thrown: it strikes, comes back, and brings the rupee"
GEAR_SMASH = "maker gear: the mallet breaks a boulder"
GEAR_STUN = "maker gear: the seeds strike a chuchu"
GEAR_RING = "maker gear: the ring of fire lights the torch, for magic"
GEAR_GUARD = "maker gear: the guard: no blow gets through, then one does"
GEAR_WAY = "maker gear: a spot marked, and gone back to from the other room"
GEAR_AIR = "maker gear: the masks for the air: a hover, a slow fall"
GEAR_BUTTON = "CLEFT"
GEAR_HELD, GEAR_STUN_FRAMES = 4, 54  # Frames the button's held, and a seed's watched for, from its press


def gear_equip(r, ref):
    """The item Link's (its pouch flag, the harness's) and on C-Left"""
    it = maker_item(r, ref)
    r.g.set_flag(it["line"]["flag"])
    r.g.equip_c(L["EQUIP_SLOT_C_LEFT"], it["id"], it["line"]["slot"])
    r.note(f"maker gear: the harness gives the {ref}", f"on C-Left, item 0x{it['id']:02X}")
    return it


def gear_put(r, x, z, yaw_to, label):
    """Link put at (x, z) on the court's floor, facing `yaw_to` (x, z)"""
    g = r.g
    y = g.link_pos()[1]
    g.put_link((x, 5.0, z))
    yield from r.settle(120, f"{label}: Link free")
    # (a chuchu's blow over: he takes no press while he reels)
    yield from r.wait(lambda: gear_guarded(r) <= 0, 120, f"{label}: Link past a blow", kind="place", seen=r.describe)
    yield from maker_items_face(r, yaw_to[0], yaw_to[1], label)
    r.note(f"{label}: Link put", f"({x}, {z}), from {round(y)} high")


def gear_shot(r):
    """(its address, its phase, the drops it's carried, its model in) of the maker's shot out, or None"""
    g, v = r.g, maker_setup(r)[1]["values"]
    out = maker_items_shots(r)
    if not out:
        return None
    a = out[0][0]
    return (a, g.m.u8(a + v["offsetof(EnMakerShot, phase)"]), g.m.u8(a + v["offsetof(EnMakerShot, carried)"]),
            g.m.u8(a + v["offsetof(EnMakerShot, model.ready)"]))


def gear_guarded(r):
    """Link's invincibility (Player's: below 0, no blow counts)"""
    n = r.g.m.u8(r.g.player() + maker_value(r, "offsetof(Player, invincibilityTimer)"))
    return n - 0x100 if n & 0x80 else n


def step_gear_arrive(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    if ctx.test is None:
        raise Fail("harness", "maker_gear plays a test build (MAKER_TEST)")
    want = maker_scene_id(r, "yard")
    yield from r.wait(lambda: in_play(g, want) and g.transition() == (0, L["TRANS_MODE_OFF"]), 1200, "the court",
                      kind="place", seen=r.describe)
    yield from r.settle(600, "Link free in the court")
    g.set_magic(0x30)


def step_gear_throw(r):
    g = r.g
    gear_equip(r, "blade")
    drop = [p for p in maker_setup(r)[0]["scenes"][0]["rooms"][0]["put"] if p.get("actor") == "ACTOR_EN_ITEM00"][0]
    x, z = (drop["cell"][0] + 0.5) * 120, (drop["cell"][1] + 0.5) * 120
    yield from gear_put(r, x, z + 240, (x, z), GEAR_THROW)
    rupees = g.rupees()
    seen = {"phases": set(), "carried": 0, "model": 0, "far": 0.0}
    yield from r.press(GEAR_BUTTON)
    for _ in range(200):
        shot = gear_shot(r)
        if shot:
            seen["phases"].add(shot[1])
            seen["carried"] = max(seen["carried"], shot[2])
            seen["model"] |= shot[3]
            seen["far"] = max(seen["far"], abs(g.pos(shot[0])[2] - (z + 240)))
        elif seen["phases"]:
            break
        yield
    yield from r.idle(30)
    r.note("maker gear: the throw", f"{seen}, rupees {rupees} -> {g.rupees()}")
    if seen["phases"] != {0, 1} or not seen["carried"] or not seen["model"] or g.rupees() <= rupees:
        raise Fail("place", f"the throw didn't go out, come back and bring the rupee: {seen}, rupees {rupees} -> "
                            f"{g.rupees()}")
    yield from maker_items_strike(r, "blade", L["EQUIP_SLOT_C_LEFT"], "ACTOR_EN_SLIME", 200, GEAR_THROW)


def step_gear_smash(r):
    g = r.g
    gear_equip(r, "mallet")
    actors = maker_setup(r)[1]["actors"]

    def rocks():
        return [a for a, i, *_ in g.actors() if i == actors["ACTOR_OBJ_BOMBIWA"]]
    if not rocks():
        raise Fail("place", "no boulder in the court")
    x, _, z = g.pos(rocks()[0])
    yield from gear_put(r, x, z + 110, (x, z), GEAR_SMASH)
    yield from r.press_until(GEAR_BUTTON, lambda: not rocks() or not g.drawn(rocks()[0]), "the boulder broken",
                             tries=3, wait=60)
    yield from r.settle(120, "Link let go after the smash")


def step_gear_stun(r):
    gear_equip(r, "seeds")
    yield from gear_put(r, 600, 500, (600, 0), GEAR_STUN)
    g, v = r.g, maker_setup(r)[1]
    for attempt in range(6):
        maker_items_topup(r)
        foes = maker_items_enemies(r, "ACTOR_EN_SLIME")
        if not foes:
            raise Fail("place", "no chuchu left to stun")
        x, _, z = g.pos(foes[0][0])
        yield from maker_items_face(r, x, z, GEAR_STUN)
        # (watched from the press on: one that has hopped up to him is struck before the button's let go)
        r.pad(GEAR_BUTTON)
        for n in range(GEAR_STUN_FRAMES):
            if n == GEAR_HELD:
                r.pad()
            yield
            for _a, strikes, struck in maker_items_shots(r):
                if strikes and struck == v["actors"]["ACTOR_EN_SLIME"]:
                    r.pad()
                    r.note("maker gear: the seeds", f"struck a chuchu (attempt {attempt + 1})")
                    return
    raise Fail("place", "six presses and no seed struck a chuchu")


def step_gear_ring(r):
    g = r.g
    torch = [p for p in maker_setup(r)[0]["scenes"][0]["rooms"][0]["put"] if p.get("kind") == "torch"][0]
    gear_equip(r, "ring")
    g.set_magic(0x30)
    x, z = (torch["cell"][0] + 0.5) * 120, (torch["cell"][1] + 0.5) * 120
    yield from gear_put(r, x - 70, z, (x, z), GEAR_RING)
    magic = g.magic()
    yield from r.press_until(GEAR_BUTTON, lambda: g.switch_flag(torch["flag"]), "the ring lights the torch", tries=3,
                             wait=60)
    yield from r.wait(lambda: g.magic() <= magic - 12, 60, "the ring's magic taken", kind="place", seen=g.magic)
    r.note("maker gear: the ring's magic", f"{magic} -> {g.magic()}")
    yield from r.idle(20)
    # And with too little, nothing
    g.set_magic(4)
    yield from r.idle(5)
    yield from r.press(GEAR_BUTTON)
    yield from r.idle(5)
    if maker_items_shots(r):
        raise Fail("place", "the ring burned with no magic for it")
    g.set_magic(0x30)


def step_gear_guard(r):
    g = r.g
    gear_equip(r, "guard")
    foes = maker_items_enemies(r, "ACTOR_EN_SLIME")
    if not foes:
        raise Fail("place", "no chuchu left to be struck by")
    g.set_health(0x30)
    yield from r.settle(200, "Link free before the guard")
    # (pressed again while a blow still has him)
    yield from r.press_until(GEAR_BUTTON, lambda: gear_guarded(r) < 0, "the guard on", tries=4, wait=30,
                             seen=lambda: f"his invincibility {gear_guarded(r)}, magic {g.magic()}")
    g.set_health(0x30)
    for i in range(70):
        if i % 8 == 0 and maker_items_enemies(r, "ACTOR_EN_SLIME"):
            x, _, z = g.pos(maker_items_enemies(r, "ACTOR_EN_SLIME")[0][0])
            g.put_link((x, 5.0, z))
        if g.health() != 0x30:
            raise Fail("place", f"a blow got through the guard {i} frames in: health {g.health()}")
        yield
    r.note("maker gear: the guard", "70 frames in a chuchu, nothing taken")
    yield from r.wait(lambda: gear_guarded(r) >= 0, 120, "the guard over", kind="place", seen=lambda: gear_guarded(r))


def step_gear_way(r):
    g = r.g
    gear_equip(r, "way")
    g.set_magic(0x30)
    for addr, _health in maker_items_enemies(r, "ACTOR_EN_SLIME"):
        g.set_freeze_timer(addr, 240)  # (no blow as he marks the spot)
    yield from gear_put(r, 300, 420, (300, 0), GEAR_WAY)
    yield from r.press(GEAR_BUTTON)
    yield from r.idle(20)
    mark = g.link_pos()
    ctx = maker_setup(r)[3]
    want = maker_scene_id(r, "yard")
    yield from r.warp(ctx.entrance({"scene": "yard", "spawn": 1}, "the gear test"), want, "the cell")
    yield from r.settle(600, "Link free in the cell")
    if g.room() != 1:
        raise Fail("place", f"the warp's room is {g.room()}, not the cell's 1")
    yield from r.press(GEAR_BUTTON)
    yield from r.wait(lambda: in_play(g, want) and g.room() == 0 and g.transition() == (0, L["TRANS_MODE_OFF"]), 900,
                      "the court again", kind="place", seen=r.describe)
    yield from r.settle(600, "Link free in the court again")
    x, _, z = g.link_pos()
    r.note("maker gear: gone back", f"marked ({mark[0]:.0f}, {mark[2]:.0f}), back at ({x:.0f}, {z:.0f})")
    if math.hypot(x - mark[0], z - mark[2]) > 40:
        raise Fail("place", f"back at ({x:.0f}, {z:.0f}), not where he marked ({mark[0]:.0f}, {mark[2]:.0f})")
    r.screen("maker gear: back at the mark")


def step_gear_air(r):
    g = r.g

    def fall(label):
        # Off the ledge (cells b, 240 high), walked off toward +x
        g.put_link((300, 245.0, 720))
        yield from r.settle(120, f"{label}: Link on the ledge")
        yield from maker_items_face(r, 700, 720, label)
        air = [0, False]

        def down():
            y = g.link_pos()[1]
            air[1] = air[1] or g.link_pos()[0] > 372
            air[0] += air[1] and y > 5
            return air[1] and y <= 5
        yield from r.walk_to(700, 720, 20, 600, f"{label}: off the ledge", until=lambda: down() or g.link_pos()[0] > 560)
        yield from r.wait(down, 300, f"{label}: down", kind="place", seen=g.link_pos)
        yield from r.settle(200, f"{label}: Link on his feet")
        return air[0]
    bare = yield from fall("no mask")
    times = {}
    for ref in ("cloud", "leaf"):
        gear_equip(r, ref)
        yield from r.press(GEAR_BUTTON)
        yield from r.idle(5)
        times[ref] = yield from fall(ref)
        yield from r.press(GEAR_BUTTON)
        yield from r.idle(5)
    r.note("maker gear: frames in the air off the ledge", f"{bare} bare, {times}")
    if times["cloud"] < bare + 25 or times["leaf"] < bare + 25:
        raise Fail("place", f"the masks don't keep him up: {bare} frames bare, {times}")


ROUTES["maker_gear"] = [
    Step("boot", step_boot),
    Step(GEAR_ARRIVE, step_gear_arrive, critical=True),
    Step(GEAR_THROW, step_gear_throw),
    Step(GEAR_SMASH, step_gear_smash),
    Step(GEAR_STUN, step_gear_stun),
    Step(GEAR_RING, step_gear_ring),
    Step(GEAR_GUARD, step_gear_guard),
    Step(GEAR_WAY, step_gear_way),
    Step(GEAR_AIR, step_gear_air),
    Step(MAKER_MEMORY, step_maker_memory),
]
