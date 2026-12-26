"""
The Zelda maker's puzzles route, maker_puzzles (maker/projects/puzzles.json's; maker/README.md, "Puzzles and
dungeons"): a small dungeon of the project's, each of its mechanisms played and read back from the game's own state
(its switch, chest, collectible and clear flags through mm.Game at LAYOUT's offsets, the maker's flags as the place
flags they are, the event's own fields at the manifest's offsets), every place and flag read from the project as
makerkit writes it, never a number of the route's.

Into the project's scene by its door in South Clock Town (the core's steps), its hall's pieces in play as makerkit wrote
them (a torch lit, one not), a pickup taken (its collectible flag), a pot and a crate broken by Link's sword and their
drops taken (their collectible flags), the arena's shutter shut while its enemies stand and open once they're beaten
(killed by the harness: the step's point is the shutter, the chest and the event that wait for the clear, not the
fight), two floor switches that an event needs both of to set the switch flag a chest appears on and a torch lights by
(with its look at the chest), the chest opened, a floor switch that opens a switch-locked shutter, a spot that sets a
maker flag once Link has stood in it a second (and the thing that flag shows), the big chest, and out by the exit pad.

Part of tools/playtest/route.py (the runtime's copy only, after maker.py: its helpers are this part's too), not a
module of its own: its names are route.py's globals.
"""

import struct as _struct

PUZ_NEAR = 15            # An actor of a piece within this of its spot (xz): it stands where makerkit put it
PUZ_STILL = ("ACTOR_OBJ_SWITCH", "ACTOR_EN_BOX", "ACTOR_OBJ_SYOKUDAI", "ACTOR_OBJ_KIBAKO", "ACTOR_OBJ_KIBAKO2",
             "ACTOR_OBJ_TSUBO", "ACTOR_OBJ_OSHIHIKI", "ACTOR_EN_MAKER_EVENT", "ACTOR_EN_MAKER_THING")
PUZ_LOCKED_FRAMES = 40   # Link in front of a locked shutter this long, never offered it
PUZ_FRONT = 60           # How far in front of a chest Link stands to open it
PUZ_CHEST_TRIES = 5
PUZ_PRESS_FRAMES = 300   # A floor switch pressed, once Link is on it
PUZ_BREAK_FROM = 110     # Link walks at a pot or crate from this far off, so he faces it,
PUZ_BREAK_REACH = 40     # and stops this far from it to slash it (Obj_Tsubo and Obj_Kibako break on the sword's hit)
PUZ_BREAK_TRIES = 3
PUZ_DROP_NEAR = 150      # A broken piece's drop lies within this of it
PUZ_PUSH = 60            # One push of a block (ObjOshihiki_Push steps pushDist to 60, whatever the block's size)
PUZ_BLOCK_HALF = {"small": 30, "medium": 60, "large": 120}  # Half a block's side (its scale times 300: ObjOshihiki's)
PUZ_BLOCK_PUSHES = 2     # The vault's block pushed this many times, west
PUZ_REST_FRAMES = 15     # A block or a chest at rest: it stands still this long
PUZ_HUD_FRAMES = 2       # The key counter asked for within this many frames of now (it's asked for as the HUD draws)
PUZ_STICK_REACH = (40, 34, 28, 22)  # How far from a torch Link stands to reach its flame with a Deku Stick
PUZ_STICK_SWINGS = 3     # Swings at each of those
PUZ_GIVE_TEXT = 300      # A chest's item's text box comes within this of its flag (a big chest's lid takes a while)
PUZ_STICKS = 10          # Deku Sticks the harness gives Link for the torch


def _puz_s16(v):
    return v - 0x10000 if v & 0x8000 else v


def puz_scene(r):
    project, manifest, makerkit, ctx = maker_setup(r)
    return ctx.scenes[project["scenes"][0]["name"]]


def puz_entries(r, room):
    """The room's actor entries as makerkit wrote them: [(actor id, (x, y, z), params, plain z rotation or None)]"""
    out = []
    for e in puz_scene(r).rooms[room].actors:
        i, x, y, z, rx, ry, rz, params = _struct.unpack(">hhhhHHHH", e)
        out.append((i & 0x1FFF, (x, y, z), params, (rz >> 7) if i & 0x2000 else None))
    return out


def puz_put(r, room, kind, k=0):
    """The `k`th put of `kind` in the room (its JSON), and its index among the room's entries"""
    puts = [(n, p) for n, p in enumerate(puz_scene(r).rooms[room].desc.get("put") or []) if p.get("kind") == kind]
    if len(puts) <= k:
        raise Fail("harness", f"room {room} of the project has no {kind} {k}")
    return puts[k]


def puz_actor_at(r, actor_id, pos, near=PUZ_NEAR):
    g = r.g
    for addr, aid, cat, params in g.actors():
        p = g.pos(addr)
        if aid == actor_id and math.hypot(p[0] - pos[0], p[2] - pos[2]) < near:
            return addr
    return None


def puz_event(r, room, k=0):
    """The `k`th event of the room in play: (actor, its record's index)"""
    n, put = puz_put(r, room, "event", k)
    aid, pos, params, _ = puz_entries(r, room)[n]
    actor = puz_actor_at(r, aid, pos)
    if actor is None:
        raise Fail("place", f"the room's event {k} isn't in play at ({pos[0]}, {pos[2]})")
    return actor, params


def puz_event_field(r, actor, name, size=1):
    off = maker_value(r, f"offsetof(EnMakerEvent, {name})")
    return r.g.m.u8(actor + off) if size == 1 else r.g.m.u32(actor + off)


def puz_maker_flag(r, ref):
    """Whether a project flag (by its name) is set: its maker flag's place flag row"""
    _, manifest, _, ctx = maker_setup(r)
    n = ctx.flags[ref]
    keep = manifest["values"]["MOD_MAKER_FLAGS_KEEP"]
    return r.g.flag(f"MOD_PLACE_FLAG_MAKER_KEEP_{n:02}" if n < keep else f"MOD_PLACE_FLAG_MAKER_CYCLE_{n - keep:02}")


def puz_collectible(r, flag):
    g = r.g
    at = g.play() + maker_value(r, "offsetof(PlayState, actorCtx.sceneFlags.collectible)") + 4 * (flag >> 5)
    return bool(g.m.u32(at) & (1 << (flag & 31)))


def puz_check_room(r, room):
    """Every piece makerkit put in the room is in play: an actor of its id for each entry, the still ones at their spots
    with their params as written (an enemy moves: counted)"""
    g = r.g
    _, manifest, _, _ = maker_setup(r)
    names = {v: k for k, v in manifest["actors"].items()}
    entries = puz_entries(r, room)
    want, still = {}, 0
    for aid, pos, params, raw_z in entries:
        want[aid] = want.get(aid, 0) + 1
        if names.get(aid) not in PUZ_STILL:
            continue
        actor = puz_actor_at(r, aid, pos)
        if actor is None:
            raise Fail("place", f"{names.get(aid)} isn't in play at its spot ({pos[0]}, {pos[2]}) in room {room}")
        got = g.m.u16(actor + L["Actor.params"])
        if got != params:
            raise Fail("place", f"{names.get(aid)} at ({pos[0]}, {pos[2]}): its params in play are 0x{got:04X}, "
                                f"makerkit wrote 0x{params:04X}")
        # A chest's switch flag, its entry's plain z rotation: En_Box keeps it (switchFlag) and zeroes its rotation
        if raw_z is not None and names.get(aid) == "ACTOR_EN_BOX" and \
                g.m.u8(actor + maker_value(r, "offsetof(EnBox, switchFlag)")) != raw_z:
            raise Fail("place", f"the chest at ({pos[0]}, {pos[2]}): its switch flag in play is "
                                f"{g.m.u8(actor + maker_value(r, 'offsetof(EnBox, switchFlag)'))}, makerkit wrote "
                                f"{raw_z}")
        still += 1
    for aid, n in want.items():
        got = len([a for a in g.actors() if a[1] == aid and g.actor_room(a[0]) == room])
        if got != n:
            raise Fail("place", f"{n} {names.get(aid)} in room {room} as makerkit wrote it, {got} in play")
    r.note(f"maker: room {room}'s pieces in play", f"{len(entries)} ({still} at their spots, params as written)")


def puz_torch_lit(r, room, k):
    """Whether the room's `k`th torch burns: Obj_Syokudai's snuff timer isn't its out"""
    pos = puz_put(r, room, "torch", k)[1]["pos"]
    actor = puz_actor_at(r, manifest_actor(r, "ACTOR_OBJ_SYOKUDAI"), pos)
    if actor is None:
        raise Fail("place", f"the torch at ({pos[0]}, {pos[2]}) isn't in play")
    timer = _puz_s16(r.g.m.u16(actor + maker_value(r, "offsetof(ObjSyokudai, snuffTimer)")))
    return timer != maker_value(r, "OBJ_SYOKUDAI_SNUFF_OUT")


def puz_chest_alpha(r, room, k=0):
    """The room's `k`th chest's alpha (En_Box's: 0 while it waits to appear, 255 once it has)"""
    pos = puz_put(r, room, "chest", k)[1]["pos"]
    chest = puz_actor_at(r, manifest_actor(r, "ACTOR_EN_BOX"), pos)
    if chest is None:
        raise Fail("place", f"the chest at ({pos[0]}, {pos[2]}) isn't in play")
    return r.g.m.u8(chest + maker_value(r, "offsetof(EnBox, alpha)"))


def puz_door(r, a, b):
    return maker_core_transition(r, puz_scene(r), a, b)


def puz_locked(r, door, label):
    """Link walked up to a door on his side and kept pushing at it: never offered it (the game's own: a shutter that's
    locked doesn't offer itself) and still in his room"""
    g = r.g
    room = g.room()
    fx, fz = maker_door_front(r, door, maker_door_side(r, door))
    yield from r.walk_to(fx, fz, 20, 900, f"in front of {label}")
    dx, _, dz = g.pos(door)
    offered = False
    for _ in range(PUZ_LOCKED_FRAMES):
        if maker_door_offered(r, door):
            offered = True
        px, _, pz = g.link_pos()
        rel = math.atan2(dx - px, dz - pz) - radians(g.camera_yaw())
        sx, sy = emulib.stick_toward(rel, WALK_SLOWEST)
        r.pad(x=sx, y=sy)
        yield
    r.pad()
    if offered or g.room() != room:
        raise Fail("place", f"{label} let Link through while it should be locked ({'offered' if offered else 'room'} "
                            f"{g.room()})")
    yield from r.walk_to(fx, fz, 20, 600, f"back from {label}")


def puz_press_switch(r, room, k, label):
    """Link onto a floor switch until its switch flag is set (the game's own Obj_Switch, pressed under his feet)"""
    g = r.g
    n, put = puz_put(r, room, "switch", k)
    flag = put["flag"] if isinstance(put["flag"], int) else put["flag"]["switch"]
    x, _, z = put["pos"]
    if g.switch_flag(flag):
        raise Fail("place", f"{label}: its switch flag {flag} is set before Link is on it")
    yield from r.walk_to(x, z, 6, 900, f"Link onto {label}", until=lambda: g.switch_flag(flag))
    yield from r.wait(lambda: g.switch_flag(flag), PUZ_PRESS_FRAMES, f"{label}: its switch flag {flag} set")
    r.note(f"maker: {label}", f"switch flag {flag} set")
    return flag


def puz_open_chest(r, room, k, label):
    """A chest of the room opened as a player does: Link in front of it (its yaw is the way its front faces), walked at
    it until its body stops him, facing it (EnBox_WaitOpen offers it within 50 in front, 20 across), A, until the chest
    flag is set (its own); then its item's text closed and Link free"""
    g = r.g
    n, put = puz_put(r, room, "chest", k)
    flag = put["flag"]
    x, _, z = put["pos"]
    yaw = math.radians(put.get("yaw", 0))
    fx, fz = math.sin(yaw), math.cos(yaw)

    def ahead():
        lx, _, lz = g.link_pos()
        return (lx - x) * fx + (lz - z) * fz

    for attempt in range(PUZ_CHEST_TRIES):
        yield from r.walk_to(x + fx * 100, z + fz * 100, 6, 900, f"in front of {label}")
        for goal, tol, frames in ((PUZ_FRONT, 4, 200), (0, 1, 40)):
            try:
                yield from r.walk_to(x + fx * goal, z + fz * goal, tol, frames, f"up to {label}",
                                     until=lambda: ahead() < PUZ_FRONT - 18)
            except Fail:
                pass
        yield from r.idle(3)
        player = g.player()
        r.event(f"{label}: Link {ahead():.0f} in front of it, facing 0x{g.yaw(player) & 0xFFFF:04X}, offered "
                f"{_puz_s16(g.m.u16(player + maker_value(r, 'offsetof(Player, getItemId)')))} by "
                f"0x{g.m.u32(player + maker_value(r, 'offsetof(Player, interactRangeActor)')):08X}")
        yield from r.press("A")
        try:
            yield from r.wait(lambda: g.chest_flag(flag), 60, f"{label}: its chest flag {flag}")
        except Fail:
            r.event(f"{label}: not opened (try {attempt + 1})")
            continue
        r.note(f"maker: {label}: tries", attempt + 1)
        # Its item's text box, then Link free (a big chest's lid opens a while before its item rises)
        for _ in range(PUZ_GIVE_TEXT):
            if g.text_box():
                break
            yield
        yield from r.settle(1500, f"Link free after {label}")
        return
    raise Fail("place", f"{label} didn't open in {PUZ_CHEST_TRIES} tries ({r.describe()})")


def puz_keys(r):
    """The scene's small keys as the game keeps them: (the count on its dungeon index, its index, mapIndex, the boss key
    there, whether the scene has a door locked by a key, the HUD counter's count or None when it isn't asked for now).
    The maker scene's index and locks are maker_keys's (gModMakerKeys, mod_maker_keys.h), its count and boss key the
    save's (DUNGEON_KEY_COUNT, CHECK_DUNGEON_ITEM)"""
    g = r.g
    state = g.sym("gModMakerKeys")
    index = g.m.u8(state + maker_value(r, "offsetof(ModMakerKeysState, index)"))
    index = index - 0x100 if index & 0x80 else index
    base = g.save_base()
    map_index = g.m.u16(base + maker_value(r, "offsetof(SaveContext, mapIndex)"))
    count = boss = None
    if index >= 0:
        count = g.m.u8(base + maker_value(r, "offsetof(SaveContext, save.saveInfo.inventory.dungeonKeys)") + index)
        count = count - 0x100 if count & 0x80 else count
        items = g.m.u8(base + maker_value(r, "offsetof(SaveContext, save.saveInfo.inventory.dungeonItems)") + index)
        boss = bool(items & (1 << maker_value(r, "DUNGEON_BOSS_KEY")))
    locks = bool(g.m.u8(state + maker_value(r, "offsetof(ModMakerKeysState, locks)")))
    frame = g.m.u32(state + maker_value(r, "offsetof(ModMakerKeysState, frame)"))
    shown = g.m.u8(state + maker_value(r, "offsetof(ModMakerKeysState, shown)"))
    shown = shown - 0x100 if shown & 0x80 else shown
    hud = shown if abs(g.frames() - frame) <= PUZ_HUD_FRAMES else None
    return count, index, map_index, boss, locks, hud


def puz_check_keys(r, count, label, boss=None):
    """The scene's keys are `count` (the game's own count on the maker scene's dungeon index, mapIndex pointed at it),
    and the HUD's counter shows it, the scene having doors locked by a key (hidden while the count is -1, none had yet:
    the game's rule)"""
    def now():
        got, index, map_index, has_boss, locks, hud = puz_keys(r)
        return got == count and map_index == index and index == maker_value(r, "MOD_MAKER_KEYS_FIRST") and locks and \
            (hud == (None if count < 0 else count)) and (boss is None or has_boss == boss)
    yield from r.wait(now, 60, f"{label}: {count} small keys, the counter showing {'none' if count < 0 else count}" +
                      ("" if boss is None else f", the boss key {'had' if boss else 'not had'}"),
                      seen=lambda: "(count, index, mapIndex, boss key, locks, counter) = " + repr(puz_keys(r)))
    r.note(f"maker: {label}", "(count, index, mapIndex, boss key, locks, counter) = " + repr(puz_keys(r)))


def puz_steer(r, x, z):
    """The stick held toward (x, z) this frame, from Link's place and the camera's yaw (puz_locked's)"""
    g = r.g
    px, _, pz = g.link_pos()
    rel = math.atan2(x - px, z - pz) - radians(g.camera_yaw())
    sx, sy = emulib.stick_toward(rel, emulib.STICK_REL_MAX)
    r.pad(x=sx, y=sy)


def puz_still(r, actor, frames=PUZ_REST_FRAMES, budget=300, label="it"):
    """Waits until `actor` has stood still `frames` frames in a row: its place then"""
    g = r.g
    last, still = None, 0
    for _ in range(budget):
        p = tuple(round(c, 1) for c in g.pos(actor))
        still = still + 1 if p == last else 0
        last = p
        if still >= frames:
            return p
        yield
    raise Fail("place", f"{label} never came to rest (at {last})")


def puz_stick(r):
    """(what Link holds, his Deku Stick's flame timer, its tip)"""
    g = r.g
    player = g.player()
    held = g.m.u8(player + maker_value(r, "offsetof(Player, heldItemAction)"))
    held = held - 0x100 if held & 0x80 else held
    flame = g.m.u16(player + maker_value(r, "offsetof(Player, unk_B28)"))
    return held, flame, g.vec3f(player + maker_value(r, "offsetof(Player, meleeWeaponInfo[0].tip)"))


def puz_stick_to(r, room, k, done, label):
    """Link's Deku Stick put to the flame of the room's `k`th torch, as a player does: walked at it from its east, ever
    closer, and at each stop a vertical slash (Z held, then B: the tip sweeps down from over his head through the
    flame's height, OBJ_SYOKUDAI_STICK_IGNITION_HEIGHT over the torch, which must come within its radius:
    ObjSyokudai_Update), until `done()`. Whether it was done; the closest the tip came, noted"""
    g = r.g
    put = puz_put(r, room, "torch", k)[1]
    x, y, z = put["pos"]
    fy = y + maker_value(r, "OBJ_SYOKUDAI_STICK_IGNITION_HEIGHT")
    stick = maker_value(r, "PLAYER_IA_DEKU_STICK")
    best = None
    for reach in PUZ_STICK_REACH:
        if done():
            break
        yield from r.walk_to(x + reach + 50, z, 6, 600, f"Link east of {label}", until=done)
        yield from r.walk_to(x + reach, z, 3, 200, f"Link {reach} from {label}, facing it", until=done)
        yield from r.idle(8)
        tip = puz_stick(r)[2]
        r.event(f"{label}: Link {reach} from it, the stick's tip at ({tip[0] - x:.0f}, {tip[1] - fy:.0f}, "
                f"{tip[2] - z:.0f}) from its flame, held {puz_stick(r)[0]}")
        # Held still and walked into it (a swing's blow on the flame's collider is taken as a blow, not the stick)
        for _ in range(40):
            if done():
                break
            px, _, pz = g.link_pos()
            rel = math.atan2(x - px, z - pz) - radians(g.camera_yaw())
            sx, sy = emulib.stick_toward(rel, WALK_SLOWEST)
            r.pad(x=sx, y=sy)
            tip = puz_stick(r)[2]
            d = math.sqrt((tip[0] - x) ** 2 + (tip[1] - fy) ** 2 + (tip[2] - z) ** 2)
            best = d if best is None else min(best, d)
            yield
        r.pad()
        tip = puz_stick(r)[2]
        r.event(f"{label}: walked into it, the tip at ({tip[0] - x:.0f}, {tip[1] - fy:.0f}, {tip[2] - z:.0f}), Link "
                f"{math.hypot(g.link_pos()[0] - x, g.link_pos()[2] - z):.0f} from it")
        for _ in range(PUZ_STICK_SWINGS):
            if done():
                break
            if puz_stick(r)[0] != stick:
                # (A stick breaks on what's hard: another one out)
                yield from r.press_until("CLEFT", lambda: puz_stick(r)[0] == stick, "Link holds a Deku Stick")
            for buttons, frames in ((("Z",), 4), (("Z", "B"), 4), (("Z",), 18), ((), 6)):
                r.pad(*buttons)
                for _ in range(frames):
                    tip = puz_stick(r)[2]
                    d = math.sqrt((tip[0] - x) ** 2 + (tip[1] - fy) ** 2 + (tip[2] - z) ** 2)
                    best = d if best is None else min(best, d)
                    yield
    r.pad()
    r.note(f"maker: the stick at {label}", f"{'reached' if done() else 'missed'} its flame" +
           ("" if best is None else f" (the tip {best:.0f} from it at the closest)"))
    return done()


# ------------------------------------------------------------------------------------------------------------------
# The steps

MAKER_PUZ_HALL = "maker puzzles: the hall's pieces in play as makerkit wrote them"
MAKER_PUZ_PICKUP = "maker puzzles: a pickup taken, its collectible flag set"
MAKER_PUZ_BREAK = "maker puzzles: a pot and a crate broken by Link's sword, their drops taken (collectible flags)"
MAKER_PUZ_ARENA = "maker puzzles: into the arena, its pieces in play"
MAKER_PUZ_SHUT = "maker puzzles: the arena's shutter shut while its enemies stand"
# (Its enemies are killed by the harness, as Actor_Kill does it: the step's point is the shutter and the event that
# wait for the room's clear, not the fight)
MAKER_PUZ_CLEAR = "maker puzzles: the arena cleared (its enemies killed by the harness), its shutter and event answer"
MAKER_PUZ_SWITCHES = "maker puzzles: two floor switches and an event make a chest appear, with a look"
MAKER_PUZ_CHEST = "maker puzzles: the chest opened"
MAKER_PUZ_LOCK = "maker puzzles: a floor switch opens a switch-locked shutter"
MAKER_PUZ_INSIDE = "maker puzzles: a second in a spot sets a maker flag, and its thing shows"
MAKER_PUZ_BIG = "maker puzzles: the big chest opened"
MAKER_PUZ_BLOCK = "maker puzzles: a push block pushed, landing where its record and the pushes put it"
MAKER_PUZ_KEY = "maker puzzles: a shutter locked by a key, and a small key taken (the counter shows it)"
MAKER_PUZ_UNLOCK = "maker puzzles: the key opens the locked shutter, which stays open"
# (The harness gives Link Deku Sticks on C-Left: the step's point is the torch that sets its flag, not finding sticks)
MAKER_PUZ_FIRE = "maker puzzles: a burning Deku Stick lights a torch that sets its switch flag"
MAKER_PUZ_FALL = "maker puzzles: a chest falls in on that flag, holding the next small key"
MAKER_PUZ_DOOR = "maker puzzles: a knob door locked by a key takes it"
MAKER_PUZ_EVENTS = "maker puzzles: an event of either of two switches, every time, and one that clears its flag"
MAKER_PUZ_BOSS = "maker puzzles: the boss key's chest, and the boss door it opens"
MAKER_PUZ_OUT = "maker puzzles: out by the exit pad to South Clock Town"


def step_maker_puz_hall(r):
    yield from r.idle(2)
    puz_check_room(r, 0)
    torches = [p for p in puz_scene(r).rooms[0].desc["put"] if p.get("kind") == "torch"]
    for k, put in enumerate(torches):
        want = put.get("lit", "lit") == "lit"
        if puz_torch_lit(r, 0, k) != want:
            raise Fail("place", f"the hall's torch {k} ({put.get('lit', 'lit')}) is "
                                f"{'unlit' if want else 'lit'} in play")
    r.note("maker: the hall's torches", ", ".join(p.get("lit", "lit") for p in torches))


def step_maker_puz_pickup(r):
    g = r.g
    n, put = puz_put(r, 0, "pickup")
    flag = put["flag"]
    x, _, z = put["pos"]
    if puz_collectible(r, flag):
        raise Fail("place", f"the pickup's collectible flag {flag} is set before it's taken")
    before = g.rupees()
    yield from r.walk_to(x, z, 6, 900, "Link at the pickup", until=lambda: puz_collectible(r, flag))
    yield from r.wait(lambda: puz_collectible(r, flag), 120, f"the pickup's collectible flag {flag}")
    want = {"rupee_green": 1, "rupee_blue": 5, "rupee_red": 20, "rupee_purple": 50}.get(put.get("item"))
    if want is not None:
        yield from r.wait(lambda: g.rupees() - before == want, 120, f"rupees up {want} ({before} before)",
                          seen=lambda: f"{g.rupees()}")
    r.note("maker: the pickup", f"collectible flag {flag}, rupees {before} -> {g.rupees()}")


def puz_break(r, room, kind, actor_name, side, label):
    """A pot or crate of the room broken as a player does (Link's sword, B, standing at its `side`, +1 or -1 in x, and
    facing it), its drop dropped with its collectible flag and taken"""
    g = r.g
    n, put = puz_put(r, room, kind)
    flag = put["flag"]
    x, _, z = put["pos"]
    piece = manifest_actor(r, actor_name)
    if puz_collectible(r, flag):
        raise Fail("place", f"{label}'s collectible flag {flag} is set before it's broken")
    if puz_actor_at(r, piece, put["pos"]) is None:
        raise Fail("place", f"{label} at ({x}, {z}) isn't in play")
    # Walked at from further out, Link faces it as he stops
    yield from r.walk_to(x + side * PUZ_BREAK_FROM, z, 6, 900, f"Link beside {label}")
    for attempt in range(PUZ_BREAK_TRIES):
        yield from r.walk_to(x + side * (PUZ_BREAK_REACH - 5 * attempt), z, 3, 120, f"Link at {label}, facing it")
        yield from r.idle(3)
        yield from r.press("B")
        try:
            yield from r.wait(lambda: puz_actor_at(r, piece, put["pos"]) is None, 40, f"{label} broken")
        except Fail:
            r.event(f"{label}: not broken (try {attempt + 1}, Link at {g.link_pos()[0]:.0f}, "
                    f"facing 0x{g.yaw(g.player()) & 0xFFFF:04X})")
            continue
        break
    else:
        raise Fail("place", f"{label} didn't break in {PUZ_BREAK_TRIES} slashes ({r.describe()})")
    before = g.rupees()
    yield from r.settle(120, "Link free after the slash")
    # Its drop bounces off where it likes: Link walked to where it lies, as a player does
    item = manifest_actor(r, "ACTOR_EN_ITEM00")
    for _ in range(PUZ_BREAK_TRIES):
        drops = sorted((math.hypot(g.pos(a)[0] - x, g.pos(a)[2] - z), a) for a, aid, cat, params in g.actors()
                       if aid == item)
        if puz_collectible(r, flag) or not drops or drops[0][0] > PUZ_DROP_NEAR:
            break
        dx, _, dz = g.pos(drops[0][1])
        try:
            yield from r.walk_to(dx, dz, 6, 200, f"Link onto {label}'s drop", until=lambda: puz_collectible(r, flag))
        except Fail:
            pass
    yield from r.wait(lambda: puz_collectible(r, flag), 60, f"{label}'s drop taken (its collectible flag {flag})",
                      seen=lambda: puz_drops(r))
    want = {"rupee_green": 1, "rupee_blue": 5, "rupee_red": 20, "rupee_purple": 50}.get(put.get("drop"))
    if want is not None:
        yield from r.wait(lambda: g.rupees() - before == want, 120, f"rupees up {want} ({before} before)",
                          seen=lambda: f"{g.rupees()}")
    r.note(f"maker: {label}", f"{attempt + 1} slashes; {put.get('drop')}, collectible flag {flag}, rupees {before} -> "
                              f"{g.rupees()}")


def puz_drops(r):
    """The drops (En_Item00) in play, and Link, for a failure's words"""
    g = r.g
    item = manifest_actor(r, "ACTOR_EN_ITEM00")
    drops = [f"0x{params:04X} at ({g.pos(a)[0]:.0f}, {g.pos(a)[1]:.0f}, {g.pos(a)[2]:.0f})"
             for a, aid, cat, params in g.actors() if aid == item]
    lx, ly, lz = g.link_pos()
    return f"Link at ({lx:.0f}, {ly:.0f}, {lz:.0f}); drops: {', '.join(drops) or 'none'}"


def step_maker_puz_break(r):
    yield from puz_break(r, 0, "pot", "ACTOR_OBJ_TSUBO", 1, "the pot")
    yield from puz_break(r, 0, "crate", "ACTOR_OBJ_KIBAKO", -1, "the crate")


def step_maker_puz_arena(r):
    g = r.g
    door = puz_door(r, 0, 1)
    yield from maker_open_door(r, door, g.scene(), "the hall's door into the arena", room=1)
    yield from r.settle(300, "Link free in the arena")
    puz_check_room(r, 1)
    r.checkpoint("the arena")


def step_maker_puz_shut(r):
    g = r.g
    if any(g.cleared(1)):
        raise Fail("place", f"the arena reads cleared {g.cleared(1)} with its enemies standing")
    actor, index = puz_event(r, 1)
    if puz_event_field(r, actor, "times", 4) != 0:
        raise Fail("place", "the arena's event has happened before the arena is cleared")
    yield from puz_locked(r, puz_door(r, 1, 2), "the arena's shutter")
    r.note("maker: the arena's shutter", "locked while its enemies stand")


def step_maker_puz_clear(r):
    g = r.g
    actor, index = puz_event(r, 1)
    put = puz_put(r, 1, "event")[1]
    flag = put["then"]["set"]
    enemies = [a for a in g.actors(L["ACTORCAT_ENEMY"]) if g.actor_room(a[0]) == 1]
    r.note("maker: the arena's enemies, killed by the harness", len(enemies))
    if not enemies:
        raise Fail("place", "the arena has no enemies in play")
    if puz_chest_alpha(r, 1) != 0:
        raise Fail("place", "the arena's chest is seen before the arena is cleared")
    for a in enemies:
        g.kill_actor(a[0])
    yield from r.wait(lambda: g.cleared(1)[1], 60, "the arena's clear (the game's, as its last enemy goes)")
    yield from r.wait(lambda: puz_chest_alpha(r, 1) == 255, 200, "the arena's chest appeared at its clear",
                      seen=lambda: f"alpha {puz_chest_alpha(r, 1)}")
    yield from r.wait(lambda: g.cleared(1)[0], 200, "the shutter open (it keeps the clear for the scene as it opens)")
    yield from r.wait(lambda: puz_maker_flag(r, flag), 60, f"the event's flag {flag!r}")
    if puz_event_field(r, actor, "times", 4) != 1:
        raise Fail("place", f"the arena's event happened {puz_event_field(r, actor, 'times', 4)} times, not once")
    yield from r.settle(300, "Link free once the shutter's open")
    yield from maker_open_door(r, puz_door(r, 1, 2), g.scene(), "the arena's shutter", room=2)
    yield from r.settle(300, "Link free in the switches' room")
    r.checkpoint("the switches' room")


def step_maker_puz_switches(r):
    g = r.g
    puz_check_room(r, 2)
    actor, index = puz_event(r, 2)
    put = puz_put(r, 2, "event")[1]
    target = put["then"]["set"]["switch"]
    cs = actor + maker_value(r, "offsetof(EnMakerEvent, cs)")
    if g.switch_flag(target):
        raise Fail("place", f"the event's switch flag {target} is set before its switches are")
    chest = puz_actor_at(r, manifest_actor(r, "ACTOR_EN_BOX"), puz_put(r, 2, "chest")[1]["pos"])
    if chest is None or g.m.u8(chest + maker_value(r, "offsetof(EnBox, alpha)")) != 0:
        raise Fail("place", "the chest is there (or seen) before its switch flag is set")
    if puz_torch_lit(r, 2, 0):
        raise Fail("place", f"the torch lit by switch flag {target} burns before the flag is set")
    yield from puz_press_switch(r, 2, 0, "the first floor switch")
    yield from r.idle(30)
    if g.switch_flag(target) or puz_event_field(r, actor, "times", 4) != 0:
        raise Fail("place", "the event happened with one of its two switches")
    yield from puz_press_switch(r, 2, 1, "the second floor switch")
    looked = []
    yield from r.wait(lambda: g.boss_cs_on(cs) and not looked.append(g.frames()), 200,
                      "the event's look begins (its cutscene on the side gate)", seen=r.describe)
    yield from r.wait(lambda: g.switch_flag(target), 200, f"the event sets switch flag {target}", seen=r.describe)
    if not g.boss_cs_on(cs):
        raise Fail("place", "the event's flag was set outside its look")
    done = maker_value(r, "EN_MAKER_EVENT_STATE_DONE")
    yield from r.wait(lambda: puz_event_field(r, actor, "state") == done and not g.boss_cs_on(cs), 600,
                      "the look over and the event done", seen=r.describe)
    r.note("maker: the event's look", f"{put['look']['seconds']} s at {put['look']['at']}")
    yield from r.settle(300, "Link free after the look")
    chest = puz_actor_at(r, manifest_actor(r, "ACTOR_EN_BOX"), puz_put(r, 2, "chest")[1]["pos"])
    if chest is None:
        raise Fail("place", "the chest isn't in play once its switch flag is set")
    # Seen: En_Box fades in once its switch flag is set (its alpha, 0 while it waits)
    alpha = maker_value(r, "offsetof(EnBox, alpha)")
    yield from r.wait(lambda: g.m.u8(chest + alpha) == 255, 200, "the chest appeared (its alpha 255)",
                      seen=lambda: f"alpha {g.m.u8(chest + alpha)}")
    yield from r.wait(lambda: puz_torch_lit(r, 2, 0), 100, f"the torch its switch flag {target} lights")


def manifest_actor(r, name):
    return maker_setup(r)[1]["actors"][name]


def step_maker_puz_chest(r):
    g = r.g
    put = puz_put(r, 2, "chest")[1]
    before = g.rupees()
    yield from puz_open_chest(r, 2, 0, "the chest the switches made appear")
    want = {"GI_RUPEE_RED": 20, "GI_RUPEE_PURPLE": 50, "GI_RUPEE_BLUE": 5}.get(put["item"])
    if want is not None:
        yield from r.wait(lambda: g.rupees() - before == want, 200, f"rupees up {want} ({before} before)",
                          seen=lambda: f"{g.rupees()}")
    r.note("maker: the chest", f"{put['item']}, rupees {before} -> {g.rupees()}")


def step_maker_puz_lock(r):
    g = r.g
    door = puz_door(r, 2, 3)
    flag = [d for d in puz_scene(r).desc["doors"] if d.get("kind") == "shutter" and
            isinstance(d.get("lock"), dict)][0]["lock"]["switch"]
    yield from puz_locked(r, door, "the switch-locked shutter")
    pressed = None
    for k in range(len([p for p in puz_scene(r).rooms[2].desc["put"] if p.get("kind") == "switch"])):
        put = puz_put(r, 2, "switch", k)[1]
        if put["flag"] == flag:
            pressed = k
    if pressed is None:
        raise Fail("harness", f"no floor switch of the room has the shutter's flag {flag}")
    yield from puz_press_switch(r, 2, pressed, "the shutter's floor switch")
    yield from r.settle(300, "Link free on the switch")
    yield from maker_open_door(r, door, g.scene(), "the switch-locked shutter", room=3)
    yield from r.settle(300, "Link free in the vault")
    puz_check_room(r, 3)
    r.checkpoint("the vault")


def step_maker_puz_inside(r):
    g = r.g
    actor, index = puz_event(r, 3)
    put = puz_put(r, 3, "event")[1]
    flag = put["then"]["set"]
    x0, z0, x1, z1 = put["when"]["inside"]
    after = int(round(put["when"].get("after", 0) * 20))
    thing = [t for t in maker_things(r)]
    if puz_maker_flag(r, flag) or not thing or not thing[0][2]:
        raise Fail("place", f"the flag {flag!r} is set, or its thing shows, before Link is in the spot")
    seen = {}

    def watch():
        lx, _, lz = g.link_pos()
        if "in" not in seen and x0 <= lx <= x1 and z0 <= lz <= z1:
            seen["in"] = g.frames()
        if "fired" not in seen and puz_event_field(r, actor, "times", 4) > 0:
            seen["fired"] = g.frames()
        return False

    yield from r.walk_to((x0 + x1) / 2, (z0 + z1) / 2, 10, 900, "Link into the spot", until=watch)
    yield from r.wait(lambda: watch() or "fired" in seen, after + 200, "the spot's event")
    if "in" not in seen:
        raise Fail("place", "the spot's event happened with Link never in its box")
    took = seen["fired"] - seen["in"]
    r.note("maker: the spot's event", f"after {took} frames in it (it asks {after})")
    if took < after:
        raise Fail("place", f"the spot's event happened {took} frames after Link came in, before its {after}")
    yield from r.wait(lambda: puz_maker_flag(r, flag), 30, f"the maker flag {flag!r}")
    yield from r.wait(lambda: not maker_things(r)[0][2], 30, "the thing its flag shows appears")


def step_maker_puz_big(r):
    yield from puz_open_chest(r, 3, 0, "the big chest")


def step_maker_puz_block(r):
    g = r.g
    yield from r.settle(600, "Link free")
    n, put = puz_put(r, 3, "block")
    x, y, z = put["pos"]
    half = PUZ_BLOCK_HALF[put.get("size", "medium")]
    block = puz_actor_at(r, manifest_actor(r, "ACTOR_OBJ_OSHIHIKI"), put["pos"])
    if block is None:
        raise Fail("place", f"the block isn't in play at its record's spot ({x}, {z})")
    goal = x - PUZ_PUSH * PUZ_BLOCK_PUSHES
    # Link at its east face, square on, then A held (he grabs it: Player_ActionHandler_5) and the stick held west (he
    # pushes it), until it's on its way to the last push's end
    yield from r.walk_to(x + half + 60, z, 4, 900, "Link east of the block")
    try:
        # (His body stops him at the face, short of the spot)
        yield from r.walk_to(x + half + 4, z, 2, 120, "Link at the block's face")
    except Fail:
        pass
    # Still at its face first (A while he runs at it climbs it), then A alone (the grab), then A and the stick
    r.pad()
    yield from r.idle(10)
    grabbed = None
    for frame in range(900):
        bx = g.pos(block)[0]
        if bx <= goal + PUZ_PUSH / 2:
            break
        if frame < 8:
            r.pad("A")
        else:
            rel = math.atan2(-1000, 0) - radians(g.camera_yaw())
            sx, sy = emulib.stick_toward(rel, emulib.STICK_REL_MAX)
            r.pad("A", x=sx, y=sy)
        if grabbed is None and g.link_pos()[0] < x + half - 2:
            grabbed = frame
        yield
    else:
        raise Fail("place", f"the block didn't go {PUZ_BLOCK_PUSHES} pushes west (at {g.pos(block)}; Link past its face "
                            f"from frame {grabbed}; {r.describe()})")
    r.pad()
    yield from r.walk_to(g.link_pos()[0] + 60, z, 10, 200, "Link back from the block")
    rest = yield from puz_still(r, block, label="the block")
    r.note("maker: the block", f"from ({x}, {z}) to ({rest[0]}, {rest[2]}), {PUZ_BLOCK_PUSHES} pushes of {PUZ_PUSH}")
    if abs(rest[0] - goal) > 0.5 or abs(rest[2] - z) > 0.5 or abs(rest[1] - y) > 0.5:
        raise Fail("place", f"the block came to rest at {rest}, not at ({goal}, {y}, {z}): its record's spot and "
                            f"{PUZ_BLOCK_PUSHES} pushes west")


def step_maker_puz_key(r):
    g = r.g
    door = puz_door(r, 3, 4)
    yield from puz_check_keys(r, -1, "in the vault, no key had yet")
    yield from puz_locked(r, door, "the vault's shutter locked by a key")
    n, put = puz_put(r, 3, "pickup")
    flag = put["flag"]
    x, _, z = put["pos"]
    if puz_collectible(r, flag):
        raise Fail("place", f"the key's collectible flag {flag} is set before it's taken")
    yield from r.walk_to(x, z, 6, 900, "Link at the small key", until=lambda: puz_collectible(r, flag))
    yield from r.wait(lambda: puz_collectible(r, flag), 120, f"the key's collectible flag {flag}")
    yield from r.settle(300, "Link free after the key")
    yield from puz_check_keys(r, 1, "the small key taken")


def step_maker_puz_unlock(r):
    g = r.g
    door = puz_door(r, 3, 4)
    flag = [d for d in puz_scene(r).desc["doors"] if d.get("rooms") == ["vault", "keyhall"]][0]["lock"]["key"]
    if g.switch_flag(flag):
        raise Fail("place", f"the locked shutter's switch flag {flag} is set before it's unlocked")
    yield from maker_open_door(r, door, g.scene(), "the shutter locked by a key", room=4)
    yield from r.settle(300, "Link free in the key hall")
    yield from r.wait(lambda: g.switch_flag(flag), 30, f"the shutter's switch flag {flag} (unlocked)")
    yield from puz_check_keys(r, 0, "the key spent on the shutter")
    # It stays open: with no key left, the game offers it again (a locked one it never would)
    door = puz_door(r, 3, 4)
    fx, fz = maker_door_front(r, door, maker_door_side(r, door))
    yield from r.walk_to(fx, fz, 20, 900, "in front of the unlocked shutter")
    dx, _, dz = g.pos(door)
    yield from r.walk_to(dx, dz, 1, 300, "at the unlocked shutter, until the game offers it",
                         until=lambda: maker_door_offered(r, door))
    r.pad()
    yield from r.walk_to(fx, fz, 20, 600, "back from the unlocked shutter")
    puz_check_room(r, 4)
    r.checkpoint("the key hall")


def step_maker_puz_fire(r):
    g = r.g
    put = puz_put(r, 4, "torch", 1)[1]
    flag = put["flag"]
    if g.switch_flag(flag) or puz_torch_lit(r, 4, 1) or not puz_torch_lit(r, 4, 0):
        raise Fail("place", f"the torches aren't as written (the lit one burning, the other out and its switch flag "
                            f"{flag} clear)")
    # (The knob door on: locked, with no key, before the chest that holds one)
    yield from puz_locked(r, puz_door(r, 4, 5), "the knob door locked by a key")
    item, slot = maker_value(r, "ITEM_DEKU_STICK"), maker_value(r, "SLOT_DEKU_STICK")
    g.give_ammo(item, slot, PUZ_STICKS)
    g.equip_c(L["EQUIP_SLOT_C_LEFT"], item, slot)
    r.note("maker: the harness gives Link", f"{PUZ_STICKS} Deku Sticks, on C-Left")
    stick = maker_value(r, "PLAYER_IA_DEKU_STICK")
    yield from r.press_until("CLEFT", lambda: puz_stick(r)[0] == stick, "Link holds a Deku Stick")
    for attempt in range(3):
        # Lit at the lit torch (its flame's timer on Link's stick), then put to the other before it burns down
        lit = yield from puz_stick_to(r, 4, 0, lambda: puz_stick(r)[1] != 0, "the lit torch")
        if not lit:
            raise Fail("place", f"the stick never caught fire at the lit torch ({r.describe()})")
        r.note("maker: the stick", f"burning ({puz_stick(r)[1]} frames left)")
        yield from puz_stick_to(r, 4, 1, lambda: g.switch_flag(flag) or puz_stick(r)[1] == 0, "the unlit torch")
        if g.switch_flag(flag):
            break
        r.event(f"the stick burnt out before the unlit torch caught (try {attempt + 1})")
    else:
        raise Fail("place", f"the unlit torch never caught from the burning stick ({r.describe()})")
    yield from r.wait(lambda: puz_torch_lit(r, 4, 1), 60, "the torch burns")
    r.note("maker: the torch lit by fire", f"switch flag {flag} set")


def step_maker_puz_fall(r):
    g = r.g
    n, put = puz_put(r, 4, "chest")
    x, y, z = put["pos"]
    chest = puz_actor_at(r, manifest_actor(r, "ACTOR_EN_BOX"), put["pos"])
    if chest is None:
        raise Fail("place", f"the falling chest isn't in play at ({x}, {z})")
    floor = puz_scene(r).rooms[4].y
    alpha = maker_value(r, "offsetof(EnBox, alpha)")
    high = []
    yield from r.wait(lambda: g.m.u8(chest + alpha) == 255 and not high.append(g.pos(chest)[1]), 200,
                      "the chest seen (its alpha 255) as it falls", seen=lambda: f"alpha {g.m.u8(chest + alpha)}")
    rest = yield from puz_still(r, chest, label="the falling chest")
    r.note("maker: the falling chest", f"from {high[0]:.0f} up to {rest[1]:.0f}, the floor's {floor}")
    if high[0] < floor + 40 or abs(rest[1] - floor) > 1:
        raise Fail("place", f"the chest didn't fall from up in the air to the floor ({high[0]} to {rest[1]})")
    yield from puz_open_chest(r, 4, 0, "the falling chest")
    yield from puz_check_keys(r, 1, "the falling chest's small key")


def step_maker_puz_door(r):
    g = r.g
    flag = [d for d in puz_scene(r).desc["doors"] if d.get("rooms") == ["keyhall", "events"]][0]["lock"]["key"]
    yield from maker_open_door(r, puz_door(r, 4, 5), g.scene(), "the knob door locked by a key", room=5)
    yield from r.settle(300, "Link free in the events room")
    yield from r.wait(lambda: g.switch_flag(flag), 30, f"the knob door's switch flag {flag} (unlocked)")
    yield from puz_check_keys(r, 0, "the key spent on the knob door")
    puz_check_room(r, 5)
    r.checkpoint("the events room")


def step_maker_puz_events(r):
    g = r.g
    either, put_either = puz_event(r, 5, 0), puz_put(r, 5, "event", 0)[1]
    spot, put_spot = puz_event(r, 5, 1), puz_put(r, 5, "event", 1)[1]
    lamp = put_either["then"]["set"]
    if put_spot["then"]["clear"] != lamp:
        raise Fail("harness", "the spot's event doesn't clear the flag the switches' event sets")
    times = lambda e: puz_event_field(r, e[0], "times", 4)  # noqa: E731
    lamps = [t[0] for t in maker_things(r) if g.actor_room(t[0]) == 5]
    if len(lamps) != 1:
        raise Fail("place", f"the events room has {len(lamps)} things in play, not its lamp alone")
    thing = lambda: not [t for t in maker_things(r) if t[0] == lamps[0]][0][2]  # noqa: E731  (shown while it's set)
    if puz_maker_flag(r, lamp) or thing():
        raise Fail("place", f"the flag {lamp!r} is set, or its lamp shows, before a switch is pressed")
    x0, z0, x1, z1 = put_spot["when"]["inside"]
    for k, want in ((0, 1), (1, 2)):
        # A switch held down ("hold": its flag set only while Link is on it): either one will do ("any")
        flag = yield from puz_press_switch(r, 5, k, f"held switch {k}")
        yield from r.wait(lambda: puz_maker_flag(r, lamp) and thing(), 60, f"the flag {lamp!r} set, the lamp lit")
        if times(either) != want:
            raise Fail("place", f"the switches' event happened {times(either)} times, not {want}")
        # Off the switch: it rises and its flag goes ("every" waits for the condition to stop holding)
        sx, _, sz = puz_put(r, 5, "switch", k)[1]["pos"]
        yield from r.walk_to(sx, sz + 90, 6, 300, f"Link off held switch {k}", until=lambda: not g.switch_flag(flag))
        yield from r.wait(lambda: not g.switch_flag(flag), 60, f"held switch {k}'s flag {flag} gone as it rises")
        if want == 2:
            break
        # Into the spot: its event clears the flag, every time
        yield from r.walk_to((x0 + x1) / 2, (z0 + z1) / 2, 10, 900, "Link into the spot",
                             until=lambda: not puz_maker_flag(r, lamp))
        yield from r.wait(lambda: not puz_maker_flag(r, lamp) and not thing(), 60, f"the flag {lamp!r} cleared")
        if times(spot) != 1:
            raise Fail("place", f"the spot's event happened {times(spot)} times, not once")
        yield from r.walk_to((x0 + x1) / 2, z1 + 120, 10, 300, "Link out of the spot")
    r.note("maker: the events", f"the switches' {times(either)} times (any, every), the spot's {times(spot)} (clear)")


def step_maker_puz_boss(r):
    g = r.g
    door = puz_door(r, 5, 6)
    flag = [d for d in puz_scene(r).desc["doors"] if d.get("kind") == "boss"][0]["lock"]["key"]
    yield from puz_locked(r, door, "the boss door, with no boss key")
    yield from puz_open_chest(r, 5, 0, "the boss key's chest")
    yield from puz_check_keys(r, 0, "the boss key had", boss=True)
    yield from maker_open_door(r, door, g.scene(), "the boss door", room=6)
    yield from r.settle(300, "Link free in the last room")
    yield from r.wait(lambda: g.switch_flag(flag), 30, f"the boss door's switch flag {flag} (unlocked)")
    yield from puz_check_keys(r, 0, "the boss key kept (a boss door doesn't take it)", boss=True)


def step_maker_puz_out(r):
    g = r.g
    sc = puz_scene(r)
    room = sc.rooms[g.room()]
    x0, z0, x1, z1, n = room.exits[0]
    town = L["SCENE_CLOCKTOWER"] if "SCENE_CLOCKTOWER" in L else maker_setup(r)[1]["scenes"]["SCENE_CLOCKTOWER"]
    yield from r.walk_to((x0 + x1) / 2, (z0 + z1) / 2, 15, 900, "Link onto the exit pad",
                         until=lambda: g.transition()[0] != 0 or g.scene() != maker_scene_id(r, sc.name))
    yield from r.wait(lambda: in_play(g, town) and g.transition() == (0, L["TRANS_MODE_OFF"]), 1200,
                      "South Clock Town", kind="place", seen=r.describe)
    yield from r.settle(600, "Link free in South Clock Town")
    lx, _, lz = g.link_pos()
    dx, _, dz = r.maker_door_pos
    if math.hypot(lx - dx, lz - dz) > MAKER_WAY_BACK_NEAR:
        raise Fail("place", f"Link is back at ({lx:.0f}, {lz:.0f}), not by the door ({dx:.0f}, {dz:.0f})")


ROUTES["maker_puzzles"] = START[:5] + [
    Step(MAKER_CORE_DOOR, step_maker_core_door, critical=True),
    Step(MAKER_CORE_SCENE, step_maker_core_scene, critical=True),
    Step(MAKER_PUZ_HALL, step_maker_puz_hall),
    Step(MAKER_PUZ_PICKUP, step_maker_puz_pickup),
    Step(MAKER_PUZ_BREAK, step_maker_puz_break),
    Step(MAKER_PUZ_ARENA, step_maker_puz_arena, critical=True),
    Step(MAKER_PUZ_SHUT, step_maker_puz_shut),
    Step(MAKER_PUZ_CLEAR, step_maker_puz_clear, critical=True),
    Step(MAKER_PUZ_SWITCHES, step_maker_puz_switches, critical=True),
    Step(MAKER_PUZ_CHEST, step_maker_puz_chest),
    Step(MAKER_PUZ_LOCK, step_maker_puz_lock, critical=True),
    Step(MAKER_PUZ_INSIDE, step_maker_puz_inside),
    Step(MAKER_PUZ_BIG, step_maker_puz_big),
    Step(MAKER_PUZ_BLOCK, step_maker_puz_block),
    Step(MAKER_PUZ_KEY, step_maker_puz_key, critical=True),
    Step(MAKER_PUZ_UNLOCK, step_maker_puz_unlock, critical=True),
    Step(MAKER_PUZ_FIRE, step_maker_puz_fire, critical=True),
    Step(MAKER_PUZ_FALL, step_maker_puz_fall, critical=True),
    Step(MAKER_PUZ_DOOR, step_maker_puz_door, critical=True),
    Step(MAKER_PUZ_EVENTS, step_maker_puz_events),
    Step(MAKER_PUZ_BOSS, step_maker_puz_boss, critical=True),
    Step(MAKER_PUZ_OUT, step_maker_puz_out),
    Step(MAKER_MEMORY, step_maker_memory),
]
