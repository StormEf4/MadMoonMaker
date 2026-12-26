"""
The Zelda maker's people (maker/README.md, "People"), played: maker/projects/people.json written into the runtime, its
people as their records say. The route, maker_people: out of South Clock Town by the project's door (the core's
steps), its people there as their records say (their looks' objects in, their skeletons up, the one there by day here
and the one there by night away), a person walking the points of its hours (where the clock puts it on its way, and
on along it as the clock goes), a person doing a move over and over (the pose layer's bends, round again), a talk whose
choice gives rupees and sets a flag (both read in RAM), the same person
talked to again saying the line its flag picks, a talk's animation (the skeleton's animation its look's talking one
while the box is up, its idle after), the signpost read, one of the project's own items given in a talk (held up, its
box the item's, his: the item registry's pouch flag), the shop's counter showing its stock (the game item's get-item
model's object in, the project's item's icon among the registry's), a piece of heart bought at the shop (rupees down,
its sold-once flag set), one of the project's items bought there (his afterward), and the square at night (the clock
set as the game is taken there again: the day person away, the night one here).

Every number is the project's, as makerkit writes it (maker_setup, the core's), or the runtime's manifest's (its
records' and its actor's offsets): never one of the route's. Part of tools/playtest/route.py (the runtime's copy only),
after maker.py: its names are route.py's globals, the core's helpers among them.
"""

PEOPLE_TALK_NEAR = 45      # Link walked up to this near a person before A
PEOPLE_READY_FRAMES = 120  # Its look's object in and its skeleton up
PEOPLE_BOX_FRAMES = 400    # A box printed in full
PEOPLE_NEXT_FRAMES = 120   # The next box after A
PEOPLE_GIFT_FRAMES = 1200  # A game item held up and its words gone through, to the talk taken up again
PEOPLE_STICK = 80          # The stick pushed down to move a choice's cursor
PEOPLE_WALK_NEAR = 20      # A walker's actor within this of where its hours put it (xz)
PEOPLE_WALK_ON = 30        # How far along its way the clock takes a walker while the route watches
PEOPLE_WALK_FRAMES = 1500  # The clock taking it that far (about 0.15 a frame at the clock's pace on its walk)
PEOPLE_MOVE_FRAMES = 200   # A person's move fully on, and once more round
PEOPLE_ANIM_FRAMES = 30    # A talk's animation on (or off) once its box is up (or gone)
PEOPLE_COUNTER_FRAMES = 120  # The counter's game item's object in, the project's item's icon drawn
PEOPLE_HEADER = "src/overlays/actors/ovl_En_Maker_Person/z_en_maker_person.h"  # The actor's header, in the runtime's copy


def people_off(r, field):
    return maker_value(r, f"offsetof(EnMakerPerson, {field})")


def people_find(r, put):
    """The En_Maker_Person actor of a put (its params its record's index, wherever its hours have it), or None"""
    g = r.g
    pid = maker_setup(r)[1]["actors"]["ACTOR_EN_MAKER_PERSON"]
    index = [i for p, i in people_puts(r) if p is put]
    for addr, actor_id, cat, params in g.actors():
        if actor_id == pid and index and params == index[0]:
            return addr
    return None


def people_puts(r):
    """[(put, its record's index)] of the people and signs of the project's first scene's rooms, in the order makerkit
    writes their records"""
    project, manifest, makerkit, ctx = maker_setup(r)
    out = []
    for room in project["scenes"][0]["rooms"]:
        for p in room.get("put") or []:
            if p.get("kind") in ("person", "sign"):
                out.append((p, len(out)))
    return out


def people_put(r, name):
    for p, index in people_puts(r):
        if p.get("name") == name:
            return p, index
    raise Fail("harness", f"the project has no person called {name!r}")


def people_text(r, name):
    return maker_setup(r)[3].text.id(name)


def people_flag(r, name):
    """(its place flag's row name, set) of a project flag"""
    project, manifest, makerkit, ctx = maker_setup(r)
    n = ctx.flags[name]
    keep = manifest["values"]["MOD_MAKER_FLAGS_KEEP"]
    row = f"MOD_PLACE_FLAG_MAKER_KEEP_{n:02}" if n < keep else f"MOD_PLACE_FLAG_MAKER_CYCLE_{n - keep:02}"
    return row, r.g.flag(row)


def people_talk(r, put, first, label):
    """Link walked up to a person until A opens its talk on its first box (message `first`, the project's)"""
    g = r.g
    addr = people_find(r, put)
    if addr is None:
        raise Fail("place", f"{label} isn't at its place ({put['pos']})")
    px, _, pz = g.pos(addr)
    yield from r.walk_to(px, pz, PEOPLE_TALK_NEAR, 900, f"Link up to {label}")
    want = people_text(r, first)
    yield from r.press_until("A", lambda: g.text_box() and g.text_id() == want, f"{label}'s first box (0x{want:04X})",
                             tries=6, wait=40, seen=r.describe)
    r.event(f"{label}: talking, box 0x{want:04X}")
    return addr


def people_printed(r, label):
    g = r.g
    yield from r.wait(lambda: g.msg_mode() == L["MSGMODE_TEXT_DONE"], PEOPLE_BOX_FRAMES, f"{label}: its box printed",
                      seen=r.describe)


def people_next(r, label, then=None):
    """The box up printed, then A: on to message `then` (the project's), or, with none, the talk over"""
    g = r.g
    yield from people_printed(r, label)
    yield from r.press("A")
    if then is None:
        yield from r.wait(lambda: not g.text_box(), PEOPLE_NEXT_FRAMES, f"{label}: the talk over", seen=r.describe)
    else:
        want = people_text(r, then)
        yield from r.wait(lambda: g.text_box() and g.text_id() == want, PEOPLE_NEXT_FRAMES,
                          f"{label}: on to its box 0x{want:04X}", seen=r.describe)


def people_choose(r, choice, label):
    """A choice box's cursor moved to `choice` (the game's own: the stick down a moment at a time), then A"""
    g = r.g
    ends = (L["TEXTBOX_ENDTYPE_TWO_CHOICE"], L["TEXTBOX_ENDTYPE_THREE_CHOICE"])
    yield from r.wait(lambda: g.msg_mode() == L["MSGMODE_TEXT_DONE"] and g.text_end() in ends, PEOPLE_BOX_FRAMES,
                      f"{label}: its choices up", seen=r.describe)
    for _ in range(6):
        if g.choice() == choice:
            break
        was = g.choice()
        r.pad(y=-PEOPLE_STICK)
        yield from r.wait(lambda: g.choice() != was, 30, f"{label}: the cursor moved", seen=r.describe)
        yield from r.idle(12)
    if g.choice() != choice:
        raise Fail("place", f"{label}: the cursor is on choice {g.choice()}, not {choice}")
    yield from r.press("A")


# ------------------------------------------------------------------------------------------------------------------
# The steps (maker/projects/people.json)

PEOPLE_THERE = "people: there as their records say, by their hours"
PEOPLE_GIFT = "people: a choice gives rupees and sets a flag"
PEOPLE_AGAIN = "people: talked to again, the line its flag picks"
PEOPLE_SIGN = "people: the signpost read"
PEOPLE_SHOP = "people: a piece of heart bought at the shop"
PEOPLE_NIGHT = "people: the square at night"
PEOPLE_WALK = "people: a person walking the points of its hours"
PEOPLE_MOVE = "people: a move done over and over"
PEOPLE_ANIM = "people: a talk's animation while its box is up"
PEOPLE_CHARM = "people: one of the project's items given in a talk"
PEOPLE_COUNTER = "people: the shop's counter showing its stock"
PEOPLE_SHOP_ITEM = "people: one of the project's items bought at the shop"


def people_define(r, name):
    """A define of the actor's header (the runtime's copy), by name: what the C reads (a symbol's name)"""
    m = re.search(rf"^#define {name}\s+(\w+)", (MOD / PEOPLE_HEADER).read_text(), re.M)
    if not m:
        raise Fail("harness", f"{PEOPLE_HEADER} has no #define {name}")
    return m.group(1)


def people_talking(r, put, label):
    """While its box is up: the person's skeleton playing its look's talking animation (EN_MAKER_PERSON_TALK_<LOOK>,
    the actor's header's name for it, found in the build's ELF) and its `talking` set. (its address, the animation's)"""
    g = r.g
    addr = people_find(r, put)
    name = people_define(r, f"EN_MAKER_PERSON_TALK_{put.get('look', 'man').upper()}")
    talk = g.sym(name)
    yield from r.wait(lambda: g.skel(addr)["animation"] == talk and g.m.u8(addr + people_off(r, "talking")) != 0,
                      PEOPLE_ANIM_FRAMES, f"{label}'s talking animation ({name}) while its box is up",
                      seen=lambda: f"animation 0x{g.skel(addr)['animation']:08X}, {name} 0x{talk:08X}")
    r.note(f"maker: {label} talking", f"{name} (0x{talk:08X}) at frame {g.skel(addr)['frame']:.0f}")
    return addr, talk


def people_own(r, ref):
    """{id, flag, item} of one of the project's items (its id or name): the game's id makerkit gives it and its line of
    src/mod_items.def (its pouch flag: owning it is the item registry's saved state)"""
    project, manifest, makerkit, ctx = maker_setup(r)
    item = ctx.item_id(ref, "the play test")
    line = [it for it in mm.mod_items(r.args.mod) if it["id"] == item]
    if not line:
        raise Fail("harness", f"no line of src/mod_items.def has the item 0x{item:02X} (the project's {ref!r})")
    return {"id": item, "flag": line[0]["flag"], "item": line[0]["item"]}


def people_along(points, progress):
    """(x, z, how far along) of a walk at `progress` (0 to 1) of its hours, as the schedule kit walks it
    (ModSchedule_Along: an even pace, straight from point to point, in xz)"""
    legs = [(a, b, math.hypot(b[0] - a[0], b[2] - a[2])) for a, b in zip(points, points[1:])]
    length = sum(d for _, _, d in legs) * progress
    done = 0.0
    for i, (a, b, d) in enumerate(legs):
        if length <= d or i == len(legs) - 1:
            f = min(max(length / d, 0.0), 1.0) if d > 0 else 1.0
            return a[0] + (b[0] - a[0]) * f, a[2] + (b[2] - a[2]) * f, done + d * f
        length -= d
        done += d
    return points[-1][0], points[-1][2], done


def people_walk_spot(r, stretch):
    """(x, z, how far along) where a walking stretch of hours puts its person now (the clock's own units, as makerkit
    writes them)"""
    from makerkit.parts import people as makerpeople  # noqa: E402 (maker_setup put makerkit on the path)

    start, end = makerpeople.clock(stretch["from"], "the play test"), makerpeople.clock(stretch["to"], "the play test")
    total = 0x10000 if start == end else (end - start) & 0xFFFF
    return people_along(stretch["walk"], ((r.g.time() - start) & 0xFFFF) / total)


def people_holds(r, stretch):
    """Whether a stretch of a person's hours holds now (its times as makerkit writes them: the game's CLOCK_TIME)"""
    from makerkit.parts import people as makerpeople  # noqa: E402 (maker_setup put makerkit on the path)

    now = r.g.time()
    start, end = makerpeople.clock(stretch["from"], "the play test"), makerpeople.clock(stretch["to"], "the play test")
    return (start <= now < end) if start <= end else (now >= start or now < end)


def people_check_hours(r, label):
    """Each person's `here` as its hours have it now: the one there by day ("day"), the one by night ("night")"""
    g = r.g
    day = people_holds(r, people_put(r, "day")[0]["hours"][0])
    for name, there in (("day", day), ("night", not day)):
        put, index = people_put(r, name)
        addr = people_find(r, put)
        if addr is None:
            raise Fail("place", f"{label}: the {name} person's actor isn't at its place (away or not, it stays there)")
        here = g.m.u8(addr + people_off(r, "here"))
        r.note(f"maker: {label}: the {name} person here", bool(here))
        if bool(here) != there:
            raise Fail("place", f"{label}: at 0x{g.time():04X} the {name} person is {'here' if here else 'away'}, its "
                                f"hours have it {'here' if there else 'away'}")


def step_people_there(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    size, rows = ctx.tables[manifest["values"]["MOD_MAKER_TABLE_PEOPLE"]]
    rec_at = people_off(r, "rec")
    for put, index in people_puts(r):
        label = put.get("name", f"person {index}")
        addr = people_find(r, put)
        if addr is None:
            raise Fail("place", f"{label} isn't among the actors at its place ({put['pos']})")
        yield from r.wait(lambda: g.m.u8(addr + people_off(r, "ready")) != 0, PEOPLE_READY_FRAMES,
                          f"{label}: its look's object in, its skeleton up")
        rec = bytes(g.m.u8(addr + rec_at + i) for i in range(size))
        if g.m.u16(addr + L["Actor.params"]) != index or rec != rows[index]:
            raise Fail("place", f"{label}'s record in play is {rec.hex()}, the pool's {rows[index].hex()}")
    r.note("maker: people in the square", len(people_puts(r)))
    people_check_hours(r, "the morning")


def step_people_walk(r):
    g = r.g
    put, index = people_put(r, "wren")
    stretch = put["hours"][0]
    addr = people_find(r, put)
    if addr is None:
        raise Fail("place", "the walker isn't among the actors")
    if not people_holds(r, stretch):
        raise Fail("place", f"at 0x{g.time():04X} the walker's hours ({stretch['from']} to {stretch['to']}) don't hold")
    walking = people_off(r, "schedule.walking")

    def off_way():
        x, z, _ = people_walk_spot(r, stretch)
        p = g.pos(addr)
        return math.hypot(p[0] - x, p[2] - z)

    yield from r.wait(lambda: g.m.u8(addr + walking) != 0 and off_way() < PEOPLE_WALK_NEAR, PEOPLE_READY_FRAMES,
                      "the walker on its way where the clock puts it",
                      seen=lambda: f"walking {g.m.u8(addr + walking)}, {off_way():.0f} off where the clock puts it")
    x0, z0, along0 = people_walk_spot(r, stretch)
    first = g.pos(addr)
    r.note("maker: the walker at", f"0x{g.time():04X}: {along0:.0f} along its way, ({first[0]:.0f}, {first[2]:.0f})")
    yield from r.wait(lambda: people_walk_spot(r, stretch)[2] - along0 >= PEOPLE_WALK_ON, PEOPLE_WALK_FRAMES,
                      f"the clock taking the walker {PEOPLE_WALK_ON} on along its way",
                      seen=lambda: f"0x{g.time():04X}, {people_walk_spot(r, stretch)[2]:.0f} along")
    x1, z1, along1 = people_walk_spot(r, stretch)
    now = g.pos(addr)
    moved = math.hypot(now[0] - first[0], now[2] - first[2])
    r.note("maker: the walker then", f"0x{g.time():04X}: {along1:.0f} along, ({now[0]:.0f}, {now[2]:.0f}), moved "
                                     f"{moved:.0f}, {off_way():.0f} off its spot")
    if off_way() >= PEOPLE_WALK_NEAR or moved < PEOPLE_WALK_ON - PEOPLE_WALK_NEAR:
        raise Fail("place", f"the walker is at ({now[0]:.0f}, {now[2]:.0f}), {off_way():.0f} off where its hours put "
                            f"it ({x1:.0f}, {z1:.0f}), moved {moved:.0f} since ({first[0]:.0f}, {first[2]:.0f})")


def step_people_move(r):
    """Pip's move (his "act"): fully on, round and round, his right arm up as its keys have it; it's off in his talk
    (step_people_charm's)"""
    g = r.g
    put, index = people_put(r, "pip")
    addr = people_find(r, put)
    if addr is None:
        raise Fail("place", "Pip isn't among the actors")
    part = lambda: mm.f32(g.m.u32(addr + people_off(r, "actPart")))  # noqa: E731
    frame = lambda: g.m.u16(addr + people_off(r, "actFrame"))  # noqa: E731
    arm = lambda: mm.s16(g.m.u16(addr + people_off(r, "act") + 6 * 6 + 2)) * 360 / 0x10000  # noqa: E731
    seen = lambda: f"{part():.2f} on, frame {frame()}, his right arm {arm():.0f} degrees out"  # noqa: E731
    key = max(put["act"]["keys"], key=lambda k: (k["bends"].get("right_shoulder") or [0, 0])[1])
    want = key["bends"]["right_shoulder"][1]
    yield from r.wait(lambda: part() > 0.99 and abs(arm() - want) < 2, PEOPLE_MOVE_FRAMES,
                      f"Pip's arm up {want} degrees", seen=seen)
    r.screen("people: Pip's move")
    top = frame()
    r.note("maker: Pip's move", seen())
    yield from r.wait(lambda: frame() < top, PEOPLE_MOVE_FRAMES, "Pip's move round again", seen=seen)


def step_people_gift(r):
    g = r.g
    put, index = people_put(r, "mira")
    row, was = people_flag(r, "mira_gift")
    if was:
        raise Fail("place", f"the flag mira_gift ({row}) is set before Mira's gift")
    before = g.rupees()
    yield from people_talk(r, put, "mira_hello", "Mira")
    yield from people_talking(r, put, "Mira")
    r.screen("people: Mira asking")
    yield from people_choose(r, 0, "Mira's question")
    want = people_text(r, "mira_gift")
    yield from r.wait(lambda: g.text_box() and g.text_id() == want, PEOPLE_NEXT_FRAMES,
                      f"Mira's gift's box (0x{want:04X})", seen=r.describe)
    row, now = people_flag(r, "mira_gift")
    r.note("maker: rupees", f"{before} -> {g.rupees()}")
    r.note("maker: mira_gift's flag", f"{row}: {now}")
    if g.rupees() - before != 20:
        raise Fail("place", f"Mira's gift: rupees went {before} -> {g.rupees()}, not up 20")
    if not now:
        raise Fail("place", f"Mira's gift: the flag mira_gift ({row}) isn't set")
    yield from people_next(r, "Mira's gift")
    yield from r.settle(300, "Link free after Mira's talk")


def step_people_again(r):
    put, index = people_put(r, "mira")
    yield from people_talk(r, put, "mira_after", "Mira, again")
    r.note("maker: Mira again", f"0x{people_text(r, 'mira_after'):04X}")
    yield from people_next(r, "Mira, again")
    yield from r.settle(300, "Link free after Mira's second talk")


def step_people_anim(r):
    g = r.g
    put, index = people_put(r, "day")
    addr = people_find(r, put)
    if addr is None:
        raise Fail("place", "the day person isn't among the actors")
    name = people_define(r, f"EN_MAKER_PERSON_TALK_{put['look'].upper()}")
    talking = people_off(r, "talking")
    idle = g.skel(addr)["animation"]
    if idle == g.sym(name) or g.m.u8(addr + talking):
        raise Fail("place", f"the day person plays its talking animation ({name}) before any talk")
    yield from people_talk(r, put, put["talk"][0]["say"], "the day person")
    yield from people_talking(r, put, "the day person")
    turn = [mm.s16(g.m.u16(addr + people_off(r, "headRot") + 2 * k)) for k in range(3)]
    r.note("maker: the day person's head", f"turned {turn[0]}, {turn[1]} (pitch, yaw) toward Link")
    r.screen("people: the day person talking")
    yield from people_next(r, "the day person's box")
    yield from r.wait(lambda: g.skel(addr)["animation"] == idle and not g.m.u8(addr + talking), PEOPLE_ANIM_FRAMES,
                      "the day person's idle again after the talk",
                      seen=lambda: f"animation 0x{g.skel(addr)['animation']:08X}, its idle 0x{idle:08X}")
    yield from r.settle(300, "Link free after the day person's talk")


def step_people_charm(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    put, index = people_put(r, "pip")
    ref = [n["give"] for n in project["talks"][put["talk"]] if "give" in n][0]
    own = people_own(r, ref)
    if g.flag(own["flag"]):
        raise Fail("place", f"the {ref} ({own['item']}) is Link's before it's given")
    about = ctx.item_text(ref, "the play test")
    addr = yield from people_talk(r, put, "pip_hello", "Pip")
    yield from people_talking(r, put, "Pip")
    yield from people_printed(r, "Pip's hello")
    if g.m.u32(addr + people_off(r, "actPart")):
        raise Fail("place", "Pip still does his move while he talks")
    r.screen("people: Pip's hello")
    yield from r.press("A")
    yield from r.wait(lambda: g.text_box() and g.text_id() == about, PEOPLE_GIFT_FRAMES,
                      f"the {ref} held up, its box the item's (0x{about:04X})", seen=r.describe)
    held = g.link_held()
    r.note("maker: the project's item given", f"{ref} ({own['item']}): Link's {g.flag(own['flag'])}, held {held}")
    if not g.flag(own["flag"]):
        raise Fail("place", f"the {ref}'s box is up, but it isn't Link's ({own['flag']})")
    yield from people_next(r, f"the {ref}'s box")
    yield from r.settle(300, "Link free after Pip's gift")
    if not g.flag(own["flag"]):
        raise Fail("place", f"the {ref} isn't Link's once Pip's talk is over")


def step_people_counter(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    v = manifest["values"]
    put, index = people_put(r, "gor")
    addr = people_find(r, put)
    if addr is None:
        raise Fail("place", "the shopkeeper isn't among the actors")
    items = put["shop"]["items"]
    yield from r.wait(lambda: g.m.u8(addr + people_off(r, "shop.offered")) == (1 << len(items)) - 1,
                      PEOPLE_READY_FRAMES, f"all {len(items)} of the shop's items on offer")
    stock = addr + people_off(r, "stock")
    for i, it in enumerate(items):
        at = stock + i * v["sizeof(ModShopItem)"]
        item = mm.s16(g.m.u16(at + v["offsetof(ModShopItem, item)"]))
        obj = mm.s16(g.m.u16(at + v["offsetof(ModShopItem, object)"]))
        draw = mm.s8(g.m.u8(at + v["offsetof(ModShopItem, drawId)"]))
        if it["item"].startswith("GI_"):
            want = (v[it["item"]], v[f"EN_MAKER_PERSON_GIVE_OBJECT_{it['item']}"],
                    mm.s32(v[f"EN_MAKER_PERSON_GIVE_GID_{it['item']}"]))
            if (item, obj, draw) != want or obj <= 0:
                raise Fail("place", f"the counter's {it['item']} is item {item}, object {obj}, model {draw}: the "
                                    f"game's get-item table has {want}")
            yield from r.wait(lambda: (g.object_slot(obj) or (0, False))[1], PEOPLE_COUNTER_FRAMES,
                              f"the {it['item']}'s get-item model's object (0x{obj:X}) in for the counter")
            r.note(f"maker: on the counter: {it['item']}", f"object 0x{obj:X}, model {draw}")
        else:
            got = maker_item(r, it["item"])
            icon = maker_item_pool_icon(r, got)
            if (item, obj) != (got["id"], 0) or icon is None:
                raise Fail("place", f"the counter's {it['item']} is item {item}, object {obj}: the project's is "
                                    f"0x{got['id']:02X}, its icon the pool's")
            yield from r.wait(lambda: icon in g.item_icon_cache(), PEOPLE_COUNTER_FRAMES,
                              f"the {it['item']}'s icon (the pool's) drawn on the counter, among the registry's")
            r.note(f"maker: on the counter: {it['item']}", f"its icon, the pool's ({got['item']})")


def step_people_sign(r):
    project, manifest, makerkit, ctx = maker_setup(r)
    put, index = people_put(r, "sign")
    yield from people_talk(r, put, put["text"], "the signpost")
    yield from people_next(r, "the signpost")
    yield from r.settle(300, "Link free after the signpost")


def step_people_shop(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    put, index = people_put(r, "gor")
    item = put["shop"]["items"][0]
    row, was = people_flag(r, item["once"])
    if was:
        raise Fail("place", f"{item['once']} ({row}) is set before anything's bought")
    before = g.rupees()
    yield from people_talk(r, put, "people.shop.welcome", "Gor")
    yield from people_talking(r, put, "Gor")
    yield from people_next(r, "Gor's welcome", item["text"])
    r.screen("people: Gor offering the piece of heart")
    yield from people_choose(r, 0, "Gor's piece of heart")
    # Paid, the box closed and the piece of heart held up with its fanfare and its words, then the talk taken up again
    thanks = people_text(r, "people.shop.thanks")
    yield from r.wait(lambda: g.rupees() == before - item["price"], PEOPLE_NEXT_FRAMES, "Gor paid", seen=r.describe)
    yield from r.press_until("A", lambda: g.text_box() and g.text_id() == thanks, "Gor's thanks after the piece of heart",
                             tries=12, wait=PEOPLE_GIFT_FRAMES // 12, seen=r.describe)
    row, now = people_flag(r, item["once"])
    r.note("maker: bought", f"rupees {before} -> {g.rupees()}, {row}: {now}")
    if not now:
        raise Fail("place", f"the piece of heart sold, but its flag {item['once']} ({row}) isn't set")
    yield from people_next(r, "Gor's thanks")
    yield from r.settle(300, "Link free after the shop")


def step_people_shop_item(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    put, index = people_put(r, "gor")
    item = [it for it in put["shop"]["items"] if not it["item"].startswith("GI_")][0]
    own = people_own(r, item["item"])
    if g.flag(own["flag"]):
        raise Fail("place", f"the {item['item']} ({own['item']}) is Link's before it's bought")
    about = ctx.item_text(item["item"], "the play test")
    before = g.rupees()
    yield from people_talk(r, put, "people.shop.welcome", "Gor")
    # The piece of heart sold (its flag): the project's item is the first on offer
    yield from people_next(r, "Gor's welcome", item["text"])
    yield from people_choose(r, 0, f"Gor's {item['item']}")
    yield from r.wait(lambda: g.rupees() == before - item["price"], PEOPLE_NEXT_FRAMES, "Gor paid", seen=r.describe)
    yield from r.wait(lambda: g.text_box() and g.text_id() == about, PEOPLE_GIFT_FRAMES,
                      f"the {item['item']} held up, its box the item's (0x{about:04X})", seen=r.describe)
    r.note("maker: bought the project's item", f"{item['item']} ({own['item']}): rupees {before} -> {g.rupees()}, "
                                               f"Link's {g.flag(own['flag'])}")
    if not g.flag(own["flag"]):
        raise Fail("place", f"the {item['item']} is held up, but it isn't Link's ({own['flag']})")
    thanks = people_text(r, "people.shop.thanks")
    yield from r.press_until("A", lambda: g.text_box() and g.text_id() == thanks,
                             f"Gor's thanks after the {item['item']}", tries=6, wait=60, seen=r.describe)
    yield from people_next(r, "Gor's thanks")
    yield from r.settle(300, "Link free after the shop")
    if not g.flag(own["flag"]):
        raise Fail("place", f"the {item['item']} isn't Link's once he's left the shop")


def step_people_night(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    scene = maker_scene_id(r, project["scenes"][0]["name"])
    entrance = ctx.entrance({"scene": project["scenes"][0]["name"], "spawn": 0}, "the play test")
    yield from r.warp(entrance, scene, "the square at night",
                      setup=lambda: g.set_clock(1, L["CLOCK_TIME(20, 0)"]))
    yield from r.settle(600, "Link free in the square at night")
    for put, index in people_puts(r):
        addr = people_find(r, put)
        if addr is not None:
            yield from r.wait(lambda: g.m.u8(addr + people_off(r, "ready")) != 0, PEOPLE_READY_FRAMES,
                              f"{put.get('name')}: ready at night")
    r.note("maker: the clock at night", f"0x{g.time():04X}")
    people_check_hours(r, "the night")


ROUTES["maker_people"] = START[:5] + [
    Step(MAKER_CORE_DOOR, step_maker_core_door, critical=True),
    Step(MAKER_CORE_SCENE, step_maker_core_scene, critical=True),
    Step(PEOPLE_THERE, step_people_there),
    Step(PEOPLE_WALK, step_people_walk),
    Step(PEOPLE_MOVE, step_people_move),
    Step(PEOPLE_GIFT, step_people_gift),
    Step(PEOPLE_AGAIN, step_people_again),
    Step(PEOPLE_ANIM, step_people_anim),
    Step(PEOPLE_SIGN, step_people_sign),
    Step(PEOPLE_CHARM, step_people_charm),
    Step(PEOPLE_COUNTER, step_people_counter),
    Step(PEOPLE_SHOP, step_people_shop),
    Step(PEOPLE_SHOP_ITEM, step_people_shop_item),
    Step(PEOPLE_NIGHT, step_people_night),
    Step(MAKER_MEMORY, step_maker_memory),
]
