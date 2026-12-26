"""
The Zelda maker's boss route, maker_boss (maker/projects/boss.json's; maker/README.md, "The boss"): the project's door in
South Clock Town (the core's step), its keep with its own title card, through the shutter locked to the arena's clear,
the walk-in that seals the arena and begins its intro (its title the project's message on the game's title card, its
theme the project's song, the clock held, its continue point where Link stood), the boss hurt by Link's sword (the first
phase's cards dealt in turn, as the project lists them), its grab card twice (Link held and thrown; then held and
struggling free by mashing), a red potion refused in its fight (the record's refused heals), a game over mid-fight and
the continue back into it (Link on its continue point, the fight begun again with the clock held and no song refused),
its second phase from half its health dealing a weighted deck (two decks: each card as often as its weight; a summon
card's adds out, claimed), its defeat (its flag set: the thing the project shows on it appears; its adds gone; its heart
container out, then taken), the red potion working once the fight's over, its blue warp taking Link where its record
says (the keep's hall), and the shutter into the arena open again (the clear the game's).

Every number is the project's as makerkit writes it (maker.py's maker_setup) or the runtime's manifest's (the boss's
fields by their offsetof rows), never one of the route's. Link's health is topped up while he fights (the harness: the
route's own, counted in its notes) so the boss's blows never end the route; every blow on the boss is Link's own sword,
unless one step runs out of its budget, when the harness sets the boss's health to the line the step waits for (the
kit's settle counts it as a blow's) and says so in its note.

Part of tools/playtest/route.py (the runtime's copy only, after maker.py): its names are route.py's globals.
"""

import struct as _struct

MAKER_BOSS_REACH = 75        # Link swings when the boss's middle is this near (his sword's reach and its body)
MAKER_BOSS_LOW_HEALTH = 48   # Link's health topped up under this (three hearts)
MAKER_BOSS_FLOOR_NEAR = 3.0
MAKER_BOSS_CLOCK_FRAMES = 60
MAKER_BOSS_KINDS = ("charge", "slam", "volley", "summon", "grab")  # Its cards' kinds (MAKER_CARD_*)
MAKER_BOSS_CONTINUE_NEAR = 30  # Link back on the fight's continue point, within this
MAKER_BOSS_SPAWN_NEAR = 30     # Link at the spawn the blue warp takes him to, within this
MAKER_BOSS_WARP_CLEAR = 80     # Link's way to the heart container keeps its blue warp this far off


def maker_boss_actor(r):
    """The boss's actor, or None"""
    g = r.g
    bid = maker_setup(r)[1]["actors"]["ACTOR_BOSS_MAKER"]
    for a in g.actors():
        if a[1] == bid:
            return a[0]
    return None


def maker_boss_get(r, boss, field, size=1, signed=False):
    """A field of the boss (BossMaker's, at its manifest's offsetof row)"""
    m = r.g.m
    at = boss + maker_value(r, f"offsetof(BossMaker, {field})")
    v = {1: m.u8, 2: m.u16, 4: m.u32}[size](at)
    if signed and v >= 1 << (8 * size - 1):
        v -= 1 << (8 * size)
    return v


def maker_boss_put(r, boss, field, value, size=2):
    at = boss + maker_value(r, f"offsetof(BossMaker, {field})")
    {1: r.g.m.write_u8, 2: r.g.m.write_u16}[size](at, value & ((1 << (8 * size)) - 1))


def maker_boss_state(r, boss):
    return maker_boss_get(r, boss, "state")


def maker_boss_health(r, boss):
    return maker_boss_get(r, boss, "hp.health", 2, True)


def maker_boss_desc(r):
    """The project's boss: (its room's index, its `put`)"""
    project, manifest, makerkit, ctx = maker_setup(r)
    for scene in project["scenes"]:
        for k, room in enumerate(scene["rooms"]):
            for p in room.get("put") or []:
                if p.get("kind") == "boss":
                    return k, p
    raise Fail("harness", "the project has no boss")


def maker_boss_kinds(r, phase):
    """The card kinds of the boss's phase `phase` (0 on), in the project's order"""
    project = maker_setup(r)[0]
    _, desc = maker_boss_desc(r)
    named = project.get("cards") or {}
    cards = [c["card"] if isinstance(c, dict) and "card" in c else c for c in desc["phases"][phase]["cards"]]
    return [(named[c] if isinstance(c, str) else c)["kind"] for c in cards]


def maker_boss_watch(r, boss):
    """Each frame of the fight: the cards dealt (their phase and kind, as the boss reads them from its cards), and Link's
    health topped up (the harness's)"""
    g = r.g
    dealt = maker_boss_get(r, boss, "f.dealt", 2)
    if dealt != getattr(r, "maker_boss_dealt", 0):
        r.maker_boss_dealt = dealt
        card = maker_boss_get(r, boss, "f.card", 1, True)
        if card >= 0:
            kind = g.m.u8(boss + maker_value(r, "offsetof(BossMaker, cards)") + card * maker_value(r, "sizeof(ModMakerCardRec)"))
            names = {maker_value(r, f"MAKER_CARD_{k.upper()}"): k for k in MAKER_BOSS_KINDS}
            r.maker_boss_cards.append((maker_boss_get(r, boss, "phaseSeen"), names.get(kind, str(kind))))
    r.maker_boss_adds = max(getattr(r, "maker_boss_adds", 0), maker_boss_get(r, boss, "f.minions.count"))
    if getattr(r, "maker_boss_measuring", False):
        return  # (A step measuring Link's health: no top-up)
    if g.player() and 0 < g.health() < MAKER_BOSS_LOW_HEALTH:
        g.set_health(g.health_capacity())
        r.maker_boss_heals = getattr(r, "maker_boss_heals", 0) + 1


def maker_boss_fight(r, boss, until, frames, what):
    """Link at the boss, locked on to it (Z held), swinging his sword (B) whenever it's within his reach, until
    `until()`: the boss's own state. False when the budget ran out first"""
    g = r.g
    swings = 0
    for i in range(frames):
        if until():
            r.pad()
            r.note(f"maker boss: {what}: swings", swings)
            return True
        if i % 30 == 0 and maker_boss_actor(r) != boss:
            raise Fail("place", f"{what}: the boss is gone ({r.describe()})")
        maker_boss_watch(r, boss)
        if g.kind() != "play" or not g.player() or not g.free():
            r.pad()
            yield
            continue
        bx, by, bz = g.pos(boss)
        lx, ly, lz = g.link_pos()
        d = math.hypot(bx - lx, bz - lz)
        rel = math.atan2(bx - lx, bz - lz) - radians(g.camera_yaw())
        if d > MAKER_BOSS_REACH:
            sx, sy = emulib.stick_toward(rel, emulib.STICK_REL_MAX)
            r.pad("Z", x=sx, y=sy)
            yield
            continue
        sx, sy = emulib.stick_toward(rel, WALK_SLOWEST)
        swings += 1
        for button in (("Z", "B"), ("Z",)):
            for _ in range(PRESS_FRAMES):
                r.pad(*button, x=sx, y=sy)
                maker_boss_watch(r, boss)
                yield
    r.pad()
    r.note(f"maker boss: {what}: swings", swings)
    return False


def maker_boss_deal(r, boss, n, frames, what):
    """Link standing back (his health topped up) while the boss deals `n` more cards: their kinds, as it read them"""
    start = len(r.maker_boss_cards)
    fight = maker_value(r, "BOSS_MAKER_STATE_FIGHT")
    r.pad()
    for i in range(frames):
        maker_boss_watch(r, boss)
        if len(r.maker_boss_cards) >= start + n or maker_boss_state(r, boss) != fight:
            break
        yield
    got = [k for _, k in r.maker_boss_cards[start:]]
    r.note(f"maker boss: {what}", ", ".join(got))
    if len(got) < n:
        raise Fail("place", f"{what}: it dealt {len(got)} cards in {frames} frames, not {n}")
    return got

def maker_boss_card_named(r, boss):
    """The kind of the card the boss is playing ("grab"...), or None"""
    card = maker_boss_get(r, boss, "f.card", 1, True)
    if card < 0:
        return None
    kind = r.g.m.u8(boss + maker_value(r, "offsetof(BossMaker, cards)") + card * maker_value(r, "sizeof(ModMakerCardRec)"))
    names = {maker_value(r, f"MAKER_CARD_{k.upper()}"): k for k in MAKER_BOSS_KINDS}
    return names.get(kind)


def maker_boss_card_desc(r, kind):
    """The project's first card of `kind` (its dict)"""
    project = maker_setup(r)[0]
    for card in (project.get("cards") or {}).values():
        if card.get("kind") == kind:
            return card
    raise Fail("harness", f"the project has no {kind} card")


def maker_boss_grabbed(r, boss, frames, what):
    """Link standing back (his health topped up) until the boss's grab card takes hold of him: the frame it did"""
    grabs = maker_boss_get(r, boss, "f.grabs")
    fight = maker_value(r, "BOSS_MAKER_STATE_FIGHT")
    r.pad()
    for i in range(frames):
        maker_boss_watch(r, boss)
        if maker_boss_get(r, boss, "f.grabs") > grabs and maker_boss_get(r, boss, "f.grab.holding"):
            r.note(f"maker boss: {what}: held after", f"{i} frames")
            return i
        if maker_boss_state(r, boss) != fight:
            raise Fail("place", f"{what}: the fight ended before its grab card took hold of Link")
        yield
    raise Fail("place", f"{what}: its grab card didn't take hold of Link in {frames} frames "
                        f"({maker_boss_get(r, boss, 'grabs')} grabs; {r.describe()})")


def maker_boss_finish(r, boss, line, what):
    """The harness's blow, when Link's own ran out of their budget: the boss's health set to `line` (the kit's settle
    counts it as a blow's), named in the step's note"""
    maker_boss_put(r, boss, "hp.health", line)
    r.note(f"maker boss: {what}: the harness set its health", line)


# ------------------------------------------------------------------------------------------------------------------

MAKER_BOSS_DOOR = "maker boss: the project's door in South Clock Town"
MAKER_BOSS_SCENE = "maker boss: the keep, its title its own message"
MAKER_BOSS_ARENA = "maker boss: through the shutter into its arena"
MAKER_BOSS_START = "maker boss: the walk-in seals the arena, its title and theme, the clock held"
MAKER_BOSS_HURT = "maker boss: the boss hurt by Link's sword"
MAKER_BOSS_THROWN = "maker boss: its grab card holds Link, then throws him"
MAKER_BOSS_FREED = "maker boss: its grab card again, and Link struggles free by mashing"
MAKER_BOSS_REFUSED = "maker boss: a red potion refused in its fight (its record refuses heals)"
MAKER_BOSS_CONTINUE = "maker boss: a game over mid-fight, and the continue back into it"
MAKER_BOSS_PHASE = "maker boss: its second phase from half its health, dealing its weighted deck"
MAKER_BOSS_BEATEN = "maker boss: beaten, its flag set and its reward out"
MAKER_BOSS_HEART = "maker boss: its heart container taken"
MAKER_BOSS_POTION = "maker boss: the red potion works once its fight is over"
MAKER_BOSS_OPEN = "maker boss: the shutter open again, the arena cleared the game's way"
MAKER_BOSS_WARP = "maker boss: its blue warp, taking Link where its record says"


def step_maker_boss_arena(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    scene = ctx.scenes[project["scenes"][0]["name"]]
    arena, desc = maker_boss_desc(r)
    door = maker_core_transition(r, scene, 0, arena)
    r.maker_boss_door = door
    r.maker_boss_cards = []
    if [a for a in g.actors(L["ACTORCAT_DOOR"]) if a[0] == door][0][1] != maker_value(r, "ACTOR_DOOR_SHUTTER"):
        raise Fail("place", "the arena's door isn't a shutter (Door_Shutter)")
    yield from maker_open_door(r, door, maker_scene_id(r, scene.name), "the arena's shutter", room=arena)
    boss = maker_boss_actor(r)
    if boss is None:
        raise Fail("place", "the boss isn't in its arena (Boss_Maker isn't among the actors)")
    # Its record in play is the pool's, as makerkit wrote it (read once at Init: the sample's numbers are in range, so
    # clamping changed nothing)
    size = maker_value(r, "sizeof(ModMakerBossRec)")
    rows = ctx.tables[maker_value(r, "MOD_MAKER_TABLE_BOSSES")][1]
    rec = bytes(g.m.u8(boss + maker_value(r, "offsetof(BossMaker, rec)") + i) for i in range(size))
    if rec != rows[g.m.u16(boss + L["Actor.params"])]:
        raise Fail("place", f"the boss's record in play is {rec.hex()}, the pool's {rows[0].hex()}")
    yield from r.wait(lambda: maker_boss_get(r, boss, "f.body.ready"), 300, f"its look ({desc['look']}) taken from its "
                      "object in the room's list", kind="place")
    r.note("maker boss: its look", desc["look"])
    if maker_boss_state(r, boss) != maker_value(r, "BOSS_MAKER_STATE_WAIT"):
        raise Fail("place", f"the boss is in state {maker_boss_state(r, boss)} before Link walks in, not waiting")


def step_maker_boss_start(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    arena, desc = maker_boss_desc(r)
    boss = maker_boss_actor(r)
    wait_state = maker_value(r, "BOSS_MAKER_STATE_WAIT")
    fight = maker_value(r, "BOSS_MAKER_STATE_FIGHT")
    bx, by, bz = g.pos(boss)
    lx, ly, lz = g.link_pos()
    # The songs' restriction before its fight (the scene's own): its fight raises none (no MODBOSSFIGHT_NO_SONGS)
    r.maker_boss_songs = g.soaring_refused()
    # Into the arena toward it, until its walk-in (the kit's: well past the doorway) begins its intro
    yield from r.walk_to(bx + (lx - bx) * 0.5, bz + (lz - bz) * 0.5, 20, 900, "Link walking into the arena",
                         until=lambda: maker_boss_state(r, boss) != wait_state)
    r.pad()
    yield from r.wait(lambda: maker_boss_state(r, boss) != wait_state, 300, "its walk-in (its intro begun)",
                      kind="place", seen=r.describe)
    sealed = maker_boss_get(r, boss, "room.sealed")
    r.note("maker boss: sealed (MODBOSS_SEAL_*)", sealed)
    if not sealed or not maker_boss_get(r, boss, "room.holding"):
        raise Fail("place", f"the walk-in didn't seal the arena (sealed {sealed}, the clear held "
                            f"{maker_boss_get(r, boss, 'room.holding')})")
    # Its title: the project's message, on the game's title card (the say kit's ModBoss_ShowTitleText)
    want = ctx.text.id(desc["title"])
    yield from r.wait(lambda: g.title_card() and g.text_id() == want, 300, f"its title card (message 0x{want:04X})",
                      kind="place", seen=r.describe)
    blob = makerkit.text.encode(ctx.text.messages[desc["title"]], ctx.text, desc["title"])
    buf = g.play() + maker_value(r, "offsetof(PlayState, msgCtx.font.msgBuf)")
    got = bytes(g.m.u8(buf + i) for i in range(len(blob)))
    if got != blob:
        raise Fail("place", f"the title card's message buffer is {got.hex()}, the project's message {blob.hex()}")
    r.note("maker boss: its title card", f"0x{want:04X}, {len(blob)} bytes")
    yield from r.wait(lambda: maker_boss_state(r, boss) == fight, 900, "its intro over, its fight begun",
                      kind="place", seen=r.describe)
    # Its theme, the project's song
    seq = manifest["sequences"][desc.get("music", "NA_BGM_MINI_BOSS")]
    yield from r.wait(lambda: g.main_music_id() == seq, 300, f"its theme ({desc.get('music', 'NA_BGM_MINI_BOSS')})",
                      kind="music", seen=lambda: g.main_music_id())
    # The clock held (MODBOSSFIGHT_HOLD_CLOCK)
    t0 = g.time()
    for _ in range(MAKER_BOSS_CLOCK_FRAMES):
        maker_boss_watch(r, boss)
        yield
    r.note("maker boss: the clock", f"0x{t0:04X} -> 0x{g.time():04X} over {MAKER_BOSS_CLOCK_FRAMES} frames")
    if g.time() != t0:
        raise Fail("place", f"the clock ran in the fight: 0x{t0:04X} -> 0x{g.time():04X}")
    # Its continue point: where Link stood as it began, on the arena's floor (dry land)
    at = boss + maker_value(r, "offsetof(BossMaker, fight.continuePos)")
    cx, cy, cz = (_struct.unpack(">f", _struct.pack(">I", g.m.u32(at + 4 * i)))[0] for i in range(3))
    room = ctx.scenes[project["scenes"][0]["name"]].rooms[arena]
    r.note("maker boss: its continue point", f"({cx:.0f}, {cy:.0f}, {cz:.0f})")
    if abs(cy - room.y) > MAKER_BOSS_FLOOR_NEAR or not room.inside(cx, cz):
        raise Fail("place", f"its continue point ({cx:.0f}, {cy:.0f}, {cz:.0f}) isn't on the arena's floor")
    r.maker_boss_continue = (cx, cy, cz)
    maker_boss_songs_working(r)
    r.checkpoint("the boss's fight")


def step_maker_boss_hurt(r):
    boss = maker_boss_actor(r)
    full = maker_boss_health(r, boss)
    r.note("maker boss: its health", f"{full} of {maker_boss_get(r, boss, 'hp.max', 2)}")
    hurt = yield from maker_boss_fight(r, boss, lambda: maker_boss_health(r, boss) < full, 4000, "a first blow")
    if not hurt:
        raise Fail("place", f"Link's sword didn't hurt the boss in 4000 frames ({r.describe()})")
    r.note("maker boss: hurt", f"{full} -> {maker_boss_health(r, boss)}")
    # Its first phase's cards, dealt in turn as the project lists them: Link stands back while it deals three
    got = yield from maker_boss_deal(r, boss, 3, 2400, "phase 1's cards dealt, Link standing back")
    want = maker_boss_kinds(r, 0)
    first = [k for p, k in r.maker_boss_cards if p == 0]
    if first != [want[i % len(want)] for i in range(len(first))]:
        raise Fail("place", f"its first phase dealt {first}, not its cards {want} in turn")


def maker_boss_songs_working(r):
    """The songs working in its fight: the game's own restriction on them as it was before the fight (the fight raised
    none: no MODBOSSFIGHT_NO_SONGS)"""
    now = r.g.soaring_refused()
    r.note("maker boss: the songs' restriction in its fight (before it)", f"{now} ({r.maker_boss_songs})")
    if now != r.maker_boss_songs:
        raise Fail("place", f"its fight refused the songs (the restriction {r.maker_boss_songs} -> {now})")


def step_maker_boss_thrown(r):
    g = r.g
    boss = maker_boss_actor(r)
    card = maker_boss_card_desc(r, "grab")
    if "grab" not in maker_boss_kinds(r, 0):
        raise Fail("harness", "the project's first phase deals no grab card")
    # Link standing, at full health, while its turn comes round to the grab card
    g.set_health(g.health_capacity())
    yield from maker_boss_grabbed(r, boss, 3000, "its grab card")
    if g.parent(g.player()) != boss:
        raise Fail("place", f"its grab holds Link but his parent is {g.parent(g.player())}, not the boss")
    # Held, nothing pressed: it holds him its card's hold, then throws him, the damage as he lands
    r.maker_boss_measuring = True
    before = g.health()
    ended = maker_boss_get(r, boss, "f.grabsEnded")
    held = 0
    try:
        while maker_boss_get(r, boss, "f.grabsEnded") == ended:
            if not maker_boss_get(r, boss, "f.grab.holding"):
                raise Fail("place", f"it let Link go after {held} frames, before its hold's end "
                                    f"({maker_boss_get(r, boss, 'grabsFreed')} struggled free)")
            if held > card["hold"] * PRESS_FRAMES + 120:
                raise Fail("place", f"it held Link {held} frames without throwing him")
            r.pad()
            held += 1
            yield
        timer = maker_boss_get(r, boss, "f.grab.timer", 2, True)
        r.note("maker boss: held (its grab's frames)", f"{timer} of its hold's {card['hold']}")
        if timer < card["hold"]:
            raise Fail("place", f"it threw Link after {timer} of its hold's {card['hold']} frames")
        yield from r.wait(lambda: g.health() <= before - card["damage"], 300, "Link thrown, hurt as he lands",
                          kind="place", seen=lambda: f"health {before} -> {g.health()}")
        r.note("maker boss: thrown", f"health {before} -> {g.health()} (its damage {card['damage']})")
    finally:
        r.maker_boss_measuring = False
    if g.parent(g.player()):
        raise Fail("place", "thrown, Link still has a parent (the grab never let him go)")


def step_maker_boss_freed(r):
    g = r.g
    boss = maker_boss_actor(r)
    card = maker_boss_card_desc(r, "grab")
    g.set_health(g.health_capacity())
    yield from maker_boss_grabbed(r, boss, 3000, "its grab card again")
    # Held: the harness mashes A and B in turn and turns the stick round, as a player struggles, until he's free
    r.maker_boss_measuring = True
    before = g.health()
    freed, ended = maker_boss_get(r, boss, "f.grabsFreed"), maker_boss_get(r, boss, "f.grabsEnded")
    presses = 0
    frames = 0
    try:
        while maker_boss_get(r, boss, "f.grabsFreed") == freed:
            if maker_boss_get(r, boss, "f.grabsEnded") != ended:
                raise Fail("place", f"it finished its grab ({presses} presses in {frames} frames): mashing didn't "
                                    "free Link")
            if frames > card["hold"] * PRESS_FRAMES + 120:
                raise Fail("place", f"Link mashed {frames} frames and wasn't freed")
            sx, sy = emulib.stick_toward(frames * 0.7, emulib.STICK_REL_MAX)
            button = ("A",) if (frames // PRESS_FRAMES) % 2 == 0 else ("B",)
            if frames % PRESS_FRAMES == 0:
                presses += 1
            r.pad(*button, x=sx, y=sy)
            frames += 1
            yield
        r.pad()
        timer = maker_boss_get(r, boss, "f.grab.timer", 2, True)
        r.note("maker boss: struggled free", f"{presses} presses, {frames} frames, held {timer} of its hold's "
                                             f"{card['hold']}")
        if timer >= card["hold"]:
            raise Fail("place", f"Link was held its whole hold ({timer} frames)")
        yield from r.idle(60)
        if g.health() < before:
            r.note("maker boss: hurt after he was free (another card's)", f"{before} -> {g.health()}")
    finally:
        r.maker_boss_measuring = False
    if g.parent(g.player()):
        raise Fail("place", "struggled free, Link still has a parent")
    if maker_boss_get(r, boss, "f.grabsEnded") != ended:
        raise Fail("place", "struggled free, but its grab's finish came anyway")


def step_maker_boss_refused(r):
    g = r.g
    boss = maker_boss_actor(r)
    _, desc = maker_boss_desc(r)
    if "heal" not in (desc.get("refuse") or []):
        raise Fail("harness", "the project's boss refuses no heals")
    refuse = maker_boss_get(r, boss, "fight.rules.refuse", 4)
    r.note("maker boss: its fight's rules refuse (MOD_CAN_*)", f"0x{refuse:X}")
    if not refuse & maker_value(r, "MOD_CAN_HEAL"):
        raise Fail("place", f"its fight's rules refuse 0x{refuse:X}, not its record's heals")
    # The harness gives Link a red potion in a bottle on C-Left (the game's own heal: its ability line heals) and takes
    # a heart off him
    slot, button = L["SLOT_BOTTLE_1"], L["EQUIP_SLOT_C_LEFT"]
    g.give_item(slot, L["ITEM_POTION_RED"])
    g.equip_c(button, L["ITEM_POTION_RED"], slot)
    r.maker_boss_measuring = True
    try:
        g.set_health(g.health_capacity() - 16)
        before = g.health()
        # Greyed on its C button (the interface asks the fight's rules), and pressing it does nothing
        yield from r.wait(lambda: g.button_status(button) == L["BUTTON_GREYED"], 60, "the potion greyed on C-Left",
                          kind="place", seen=lambda: f"C-Left's status {g.button_status(button)}")
        for _ in range(4):
            yield from r.press("CLEFT")
            yield from r.idle(10)
        yield from r.idle(40)
        r.note("maker boss: the red potion pressed in its fight", f"health {before} -> {g.health()}, "
                                                                   f"bottles {g.bottles(L['ITEM_POTION_RED'])}")
        if g.health() > before or g.bottles(L["ITEM_POTION_RED"]) != 1:
            raise Fail("place", f"the red potion worked in a fight that refuses heals (health {before} -> "
                                f"{g.health()}, its bottles {g.bottles(L['ITEM_POTION_RED'])})")
    finally:
        r.maker_boss_measuring = False


def step_maker_boss_continue(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    boss = maker_boss_actor(r)
    _, desc = maker_boss_desc(r)
    scene = maker_scene_id(r, project["scenes"][0]["name"])
    wait_state, fight = maker_value(r, "BOSS_MAKER_STATE_WAIT"), maker_value(r, "BOSS_MAKER_STATE_FIGHT")
    # Link on his feet and free (no grab, no hit) mid-fight; the harness takes his health away
    yield from r.wait(lambda: maker_boss_watch(r, boss) or (g.free() and not maker_boss_get(r, boss, "f.grab.holding")),
                      600, "Link free mid-fight", seen=r.describe)
    g.set_health(0)
    r.note("maker boss: the harness set Link's health", 0)
    yield from r.wait(lambda: g.game_over_state() not in (None, L["GAMEOVER_INACTIVE"]), 300, "the game over begun",
                      kind="place", seen=r.describe)
    # The game over's own way back: the scene again, Link at the fight's continue point (its respawn), asked
    yield from r.wait(lambda: g.kind() != "play" or g.transition()[0] != 0, 1500, "the game over's fade",
                      seen=r.describe)
    yield from r.wait(lambda: in_play(g, scene) and g.transition() == (0, L["TRANS_MODE_OFF"]), 1500,
                      "the keep again, after the game over", kind="place", seen=r.describe)
    r.note("maker boss: how Link came in (MODBOSS_ENTRY_*)", g.scene_entry())
    want = L["MOD_BOSS_TEXT_CONTINUE"]
    yield from r.wait(lambda: g.text_box() and g.text_id() == want, 600, f"the continue choice (0x{want:04X})",
                      kind="place", seen=r.describe)
    lx, ly, lz = g.link_pos()
    cx, cy, cz = r.maker_boss_continue
    r.note("maker boss: Link after the game over", f"({lx:.0f}, {ly:.0f}, {lz:.0f}), its continue point "
                                                   f"({cx:.0f}, {cy:.0f}, {cz:.0f})")
    if math.hypot(lx - cx, lz - cz) > MAKER_BOSS_CONTINUE_NEAR or abs(ly - cy) > MAKER_BOSS_FLOOR_NEAR:
        raise Fail("place", f"after the game over Link is at ({lx:.0f}, {ly:.0f}, {lz:.0f}), not on its continue "
                            f"point ({cx:.0f}, {cy:.0f}, {cz:.0f})")
    # Back into the fight: the first choice
    yield from r.idle(20)
    yield from r.press_until("A", lambda: not g.text_box(), "back into the fight (the first choice)", seen=r.describe)
    # The fight begun again by its waiting state, as the kit's rules say: its intro, the clock held, no song refused
    boss = maker_boss_actor(r)
    if boss is None:
        raise Fail("place", "after the continue the boss isn't in its arena")
    r.maker_boss_dealt = 0
    r.maker_boss_cards = []
    yield from r.wait(lambda: maker_boss_state(r, boss) != wait_state, 900, "its walk-in again", kind="place",
                      seen=r.describe)
    yield from r.wait(lambda: maker_boss_state(r, boss) == fight, 900, "its fight begun again", kind="place",
                      seen=r.describe)
    r.note("maker boss: its health again", f"{maker_boss_health(r, boss)} of {maker_boss_get(r, boss, 'hp.max', 2)}")
    t0 = g.time()
    for _ in range(MAKER_BOSS_CLOCK_FRAMES):
        maker_boss_watch(r, boss)
        yield
    r.note("maker boss: the clock after the continue", f"0x{t0:04X} -> 0x{g.time():04X}")
    if g.time() != t0:
        raise Fail("place", f"the clock ran in the fight begun again: 0x{t0:04X} -> 0x{g.time():04X}")
    seq = manifest["sequences"][desc.get("music", "NA_BGM_MINI_BOSS")]
    yield from r.wait(lambda: g.main_music_id() == seq, 300, "its theme again", kind="music",
                      seen=lambda: g.main_music_id())
    maker_boss_songs_working(r)
    r.checkpoint("the boss's fight begun again")


def step_maker_boss_phase(r):
    g = r.g
    boss = maker_boss_actor(r)
    _, desc = maker_boss_desc(r)
    line = desc["health"] * round(desc["phases"][1]["from"] * 100) // 100
    done = yield from maker_boss_fight(r, boss, lambda: maker_boss_get(r, boss, "hp.phase") >= 1, 5000,
                                       "to its second phase")
    if not done:
        maker_boss_finish(r, boss, line, "to its second phase")
        yield from r.wait(lambda: maker_boss_get(r, boss, "hp.phase") >= 1, 30, "its second phase (the harness's)")
    if maker_boss_get(r, boss, "phaseSeen") != 1 or maker_boss_get(r, boss, "phaseChanges", 2) != 1:
        raise Fail("place", f"its phase is {maker_boss_get(r, boss, 'hp.phase')} but its cards are dealt from phase "
                            f"{maker_boss_get(r, boss, 'phaseSeen')}")
    r.note("maker boss: its second phase at", f"{maker_boss_health(r, boss)} of {desc['health']}")
    # Its second phase's cards from a fresh shuffled deck of that phase's, each card in it as often as its weight: two
    # whole decks dealt, each card its weight's times in each
    project = maker_setup(r)[0]
    named = project.get("cards") or {}
    deck = []
    for c in desc["phases"][1]["cards"]:
        name, weight = (c["card"], c.get("weight")) if isinstance(c, dict) and "card" in c else (c, None)
        card = named[name] if isinstance(name, str) else name
        deck += [card["kind"]] * (weight or card.get("weight", 1))
    r.note("maker boss: its weighted deck", ", ".join(deck))
    if maker_boss_get(r, boss, "deckCount") != len(deck):
        raise Fail("place", f"its deck has {maker_boss_get(r, boss, 'deckCount')} lines, its weights {len(deck)}")
    start = len(r.maker_boss_cards)
    got = yield from maker_boss_deal(r, boss, 2 * len(deck), 6000, "phase 2's two decks dealt, Link standing back")
    dealt = [k for p, k in r.maker_boss_cards[start:] if p == 1][:2 * len(deck)]
    for n, part in enumerate((dealt[:len(deck)], dealt[len(deck):])):
        if sorted(part) != sorted(deck):
            raise Fail("place", f"its deck {n + 1} dealt {part}, not each card as often as its weight ({deck})")
    want = maker_boss_kinds(r, 1)
    # A summon card's adds: out round it once their object's in (the boss asked for it as its fight began), claimed
    if "summon" in want:
        yield from r.wait(lambda: maker_boss_watch(r, boss) or r.maker_boss_adds > 0, 600,
                          "its summon card's adds out", kind="place", seen=r.describe)
        r.note("maker boss: its adds out at most", r.maker_boss_adds)


def step_maker_boss_beaten(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    boss = maker_boss_actor(r)
    # Link's hearts before its heart container can come out: he takes it as soon as he stands within its reach, which
    # where the fight ends can put him (the Lantern Keep's lair, one timing: 28 units off it)
    r.maker_boss_capacity = g.health_capacity()
    beaten_states = (maker_value(r, "BOSS_MAKER_STATE_BEATEN"), maker_value(r, "BOSS_MAKER_STATE_REWARD"))
    done = yield from maker_boss_fight(r, boss, lambda: maker_boss_state(r, boss) in beaten_states, 5000,
                                       "to its defeat")
    if not done:
        maker_boss_finish(r, boss, 0, "to its defeat")
    yield from r.wait(lambda: maker_boss_state(r, boss) == maker_value(r, "BOSS_MAKER_STATE_REWARD"), 1500,
                      "its defeat's cutscene over, its reward out", kind="place", seen=r.describe)
    r.note("maker boss: cards dealt in all", maker_boss_get(r, boss, "f.dealt", 2))
    # Its adds gone with it (the kit's, as a boss's claimed adds go when its fight's won)
    named = project.get("cards") or {}
    ids = {manifest["actors"][c["actor"]] for c in named.values() if c.get("kind") == "summon"}
    left = [a for a in g.actors() if a[1] in ids]
    r.note("maker boss: its adds left after its defeat", len(left))
    if left:
        raise Fail("place", f"{len(left)} of its adds outlived its defeat")
    r.note("maker boss: Link's health topped up (the harness)", getattr(r, "maker_boss_heals", 0))
    yield from r.settle(900, "Link free after its defeat")
    # Its flag set: the thing the project shows on it is there now
    _, desc = maker_boss_desc(r)
    flag = desc["reward"]["flag"]
    shown = [t for t in maker_things(r) if not t[2]]
    want = [p for room in project["scenes"][0]["rooms"] for p in room.get("put") or []
            if p.get("kind") == "thing" and p.get("need") == flag]
    r.note("maker boss: things shown on its flag", f"{len(shown)} of {len(want)}")
    if len(shown) < len(want):
        raise Fail("place", f"its flag {flag!r} set, but the thing the project shows on it isn't there")
    # Its heart container (its record's heart flag not yet set)
    out = maker_boss_get(r, boss, "reward.heartOut")
    r.note("maker boss: its heart container out (the kit's)", out)
    if desc["reward"].get("heart") and not out:
        if g.health_capacity() != r.maker_boss_capacity + 16:
            raise Fail("place", "its heart container isn't out")
        r.note("maker boss: its heart container taken already (Link stood within its reach as it came out)",
               f"{r.maker_boss_capacity // 16} -> {g.health_capacity() // 16} hearts")


def maker_boss_round(lx, lz, hx, hz, wx, wz, clear=MAKER_BOSS_WARP_CLEAR):
    """The points to walk by from Link (lx, lz) to the heart (hx, hz) that keep the warp (wx, wz) at least `clear` off
    his way: none if the straight way does; else two, beside the line from the warp to the heart, on Link's side"""
    vx, vz = hx - lx, hz - lz
    n = vx * vx + vz * vz
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((wx - lx) * vx + (wz - lz) * vz) / n))
    if math.hypot(lx + t * vx - wx, lz + t * vz - wz) >= clear:
        return []
    ax, az = hx - wx, hz - wz
    d = math.hypot(ax, az) or 1.0
    px, pz = -az / d, ax / d
    if (lx - wx) * px + (lz - wz) * pz < 0:
        px, pz = -px, -pz
    side = clear * 1.6
    return [(lx + px * side, lz + pz * side), (hx + px * side, hz + pz * side)]


def step_maker_boss_heart(r):
    g = r.g
    boss = maker_boss_actor(r)
    _, desc = maker_boss_desc(r)
    if not desc["reward"].get("heart"):
        return
    before = getattr(r, "maker_boss_capacity", g.health_capacity())
    if not maker_boss_get(r, boss, "reward.heartOut") and g.health_capacity() == before + 16:
        r.note("maker boss: Link's hearts (its heart container taken as it came out)",
               f"{before // 16} -> {g.health_capacity() // 16}")
        return
    hx, _, hz = g.pos(boss)
    # Round its blue warp, if it's in the way (it would take him: where the fight ended can put the warp between them)
    manifest = maker_setup(r)[1]
    warps = [a for a in g.actors() if a[1] == manifest["actors"]["ACTOR_DOOR_WARP1"]]
    if warps:
        lx, _, lz = g.link_pos()
        wx, _, wz = g.pos(warps[0][0])
        for x, z in maker_boss_round(lx, lz, hx, hz, wx, wz):
            yield from r.walk_to(x, z, 20, 600, "Link round its blue warp")
        r.note("maker boss: round its blue warp to its heart container", bool(maker_boss_round(lx, lz, hx, hz, wx, wz)))
    yield from r.walk_to(hx, hz, 15, 900, "Link at its heart container",
                         until=lambda: not maker_boss_get(r, boss, "reward.heartOut"))
    # Taken as Player takes it (the boss its giver's parent): the item's given once his get-item's lift is done, its
    # text box closed on the way
    yield from r.settle(1500, "the heart container given", until=lambda: g.health_capacity() != before)
    r.note("maker boss: Link's hearts", f"{before // 16} -> {g.health_capacity() // 16}")
    if g.health_capacity() != before + 16:
        raise Fail("place", f"taking the heart container left Link's hearts at {g.health_capacity() // 16}")


def step_maker_boss_open(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    arena, _ = maker_boss_desc(r)
    scene = ctx.scenes[project["scenes"][0]["name"]]
    cleared = g.cleared(arena)
    r.note("maker boss: the arena's clear (for the scene, for now)", cleared)
    if not any(cleared):
        raise Fail("place", "the arena isn't cleared: its shutter stays locked")
    # From the side Link is on (the hall, after the blue warp; the arena, without one) to the other
    other = arena if g.room() != arena else 0
    door = maker_core_transition(r, scene, 0, arena)
    yield from maker_open_door(r, door, maker_scene_id(r, scene.name), "the shutter, unlocked by the clear",
                               room=other)
    yield from r.settle(300, "Link free through the shutter")


def step_maker_boss_potion(r):
    g = r.g
    slot, button = L["SLOT_BOTTLE_1"], L["EQUIP_SLOT_C_LEFT"]
    if g.c_item(button)[0] != L["ITEM_POTION_RED"]:
        raise Fail("harness", f"the red potion isn't on C-Left ({g.c_item(button)})")
    # Its fight over, its rules gone with it: the potion that was refused heals
    yield from r.settle(300, "Link free, its fight over")
    g.set_health(16)
    yield from r.wait(lambda: g.button_status(button) != L["BUTTON_GREYED"], 60, "the potion no longer greyed",
                      kind="place", seen=lambda: f"C-Left's status {g.button_status(button)}")
    yield from r.press_until("CLEFT", lambda: g.bottles(L["ITEM_POTION_RED"]) == 0, "the red potion drunk",
                             seen=lambda: f"health {g.health()}")
    yield from r.wait(lambda: g.health() >= g.health_capacity(), 600, "Link healed by it", kind="place",
                      seen=lambda: f"health {g.health()} of {g.health_capacity()}")
    yield from r.settle(300, "Link free after drinking")
    r.note("maker boss: the red potion after its fight", f"health 16 -> {g.health()}")


def step_maker_boss_warp(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    arena, desc = maker_boss_desc(r)
    sc = project["scenes"][0]
    scene = ctx.scenes[sc["name"]]
    warp = desc["reward"].get("warp")
    if not warp:
        return
    # Its warp out in the arena, where Link is
    warp_id = manifest["actors"]["ACTOR_DOOR_WARP1"]
    yield from r.wait(lambda: [a for a in g.actors() if a[1] == warp_id], 600, "its blue warp out", kind="place",
                      seen=r.describe)
    wx, wy, wz = g.pos([a for a in g.actors() if a[1] == warp_id][0][0])
    want = ctx.entrance(warp, "the play test") if warp != "back" and warp is not True else None
    r.note("maker boss: its warp", f"at ({wx:.0f}, {wz:.0f}), to 0x{want or 0:04X}")
    here = g.scene()
    yield from r.walk_to(wx, wz, 10, 900, "Link onto its blue warp",
                         until=lambda: g.link_held() not in (None, 0) or g.transition()[0] != 0)
    r.pad()
    yield from r.wait(lambda: g.kind() != "play" or g.transition()[0] != 0, 1200, "the blue warp taking Link",
                      kind="place", seen=r.describe)
    target = want if want is not None else None
    if isinstance(warp, dict) and "scene" in warp:
        to_scene, spawn = maker_scene_id(r, warp["scene"]), int(warp.get("spawn", 0))
    else:
        to_scene, spawn = here, None
    yield from r.wait(lambda: in_play(g, to_scene) and g.transition() == (0, L["TRANS_MODE_OFF"]), 1500,
                      f"where its warp leads (scene 0x{to_scene:02X})", kind="place", seen=r.describe)
    yield from r.settle(900, "Link free where its warp took him")
    r.note("maker boss: the save's entrance after the warp", f"0x{g.save_entrance():04X}")
    if target is not None and g.save_entrance() != target:
        raise Fail("place", f"its warp took Link to entrance 0x{g.save_entrance():04X}, its record's is 0x{target:04X}")
    if spawn is not None:
        room, (sx, sy, sz), yaw = maker_spawn(ctx.scenes[warp["scene"]], spawn)
        lx, ly, lz = g.link_pos()
        r.note("maker boss: Link after its warp", f"({lx:.0f}, {ly:.0f}, {lz:.0f}), spawn {spawn} at ({sx}, {sy}, {sz})")
        if math.hypot(lx - sx, lz - sz) > MAKER_BOSS_SPAWN_NEAR or g.room() != room:
            raise Fail("place", f"after its warp Link is at ({lx:.0f}, {lz:.0f}) in room {g.room()}, not at spawn "
                                f"{spawn} ({sx}, {sz}) in room {room}")


ROUTES["maker_boss"] = START[:5] + [
    Step(MAKER_BOSS_DOOR, step_maker_core_door, critical=True),
    Step(MAKER_BOSS_SCENE, step_maker_core_scene, critical=True),
    Step(MAKER_BOSS_ARENA, step_maker_boss_arena, critical=True),
    Step(MAKER_BOSS_START, step_maker_boss_start, critical=True),
    Step(MAKER_BOSS_HURT, step_maker_boss_hurt, critical=True),
    Step(MAKER_BOSS_THROWN, step_maker_boss_thrown, critical=True),
    Step(MAKER_BOSS_FREED, step_maker_boss_freed, critical=True),
    Step(MAKER_BOSS_REFUSED, step_maker_boss_refused, critical=True),
    Step(MAKER_BOSS_CONTINUE, step_maker_boss_continue, critical=True),
    Step(MAKER_BOSS_PHASE, step_maker_boss_phase, critical=True),
    Step(MAKER_BOSS_BEATEN, step_maker_boss_beaten, critical=True),
    Step(MAKER_BOSS_HEART, step_maker_boss_heart, critical=True),
    Step(MAKER_BOSS_POTION, step_maker_boss_potion),
    Step(MAKER_BOSS_WARP, step_maker_boss_warp),
    Step(MAKER_BOSS_OPEN, step_maker_boss_open),
    Step(MAKER_MEMORY, step_maker_memory),
]
