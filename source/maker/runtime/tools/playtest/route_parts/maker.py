"""
The Zelda maker's play test (maker/README.md, "Testing"): a ROM makerkit wrote a project into, played as a
player meets it. MAKER_PROJECT names the project's JSON and MAKER_RUNTIME the runtime's manifest (maker/out/
runtime.json); makerkit is the copy's own (maker/makerkit/, or MAKER_KIT's). The project is written again here as
makerkit writes it (its rooms, doors, things and messages, by name) and its pool checked against the ROM's, so every
step reads where things are from the project, never a number of the route's.

The core's route, maker_core (maker/projects/core.json's): out of South Clock Town by the project's door (a place line
of the pool's), into its first scene (Link at its spawn, its title card the project's own message, read from the pool's
text bank), its things as their records say, through the door between its rooms, a thing touched (rupees), a pad that
sets a maker flag (the project's 33rd kept flag: its place flag row past the 32 the runtime once had) and the thing it
shows, the exit pad into its second scene (at the spawn it names, its 17th: the entrance past the 16 a scene once had),
and that one's way back out to the door Link came in by.

A test build (maker/README.md, "Test-play: start here") is played with MAKER_TEST its test as JSON
({"scene": ..., "room": ...} or {"start": true}, makerkit's api.build's `test`): the project's written again as that
test build, its added spawn and its start (ctx.test) the ROM's own. The live block (mod_maker.h's ModMakerLive) is read by
maker_live, at the manifest's "&gModMaker.live".

Part of tools/playtest/route.py (the runtime's copy only: maker/runtime/apply.py puts it in _PARTS after routes.py),
not a module of its own: its names are route.py's globals.
"""

import json as _json
import os as _os

MAKER_SPAWN_NEAR = 160  # Link within this of the spawn he came in by (a walking spawn walks him 120 in)
MAKER_FLOOR_NEAR = 3.0
MAKER_DOOR_SQUARE_ON = 120  # Where Link squares on to a door first: this far out in front of it, on his side
MAKER_THING_REC = 0x30  # En_Maker_Thing's record (ModMakerThingRec)
MAKER_TOUCH_FRAMES = 600
MAKER_TITLE_FRAMES = 200
MAKER_WAY_BACK_NEAR = 160  # Link back at most this far from the door he came in by


def maker_setup(r):
    """(project, manifest, makerkit, ctx): the project as makerkit writes it for this ROM's runtime, its pool checked
    against the ROM's (once a run)"""
    if getattr(r, "_maker", None):
        return r._maker
    path, manifest_path = _os.environ.get("MAKER_PROJECT"), _os.environ.get("MAKER_RUNTIME")
    if not path or not manifest_path:
        raise Fail("harness", "MAKER_PROJECT and MAKER_RUNTIME name the project's JSON and the runtime's manifest "
                              "(maker/test.sh sets them)")
    kit = _os.environ.get("MAKER_KIT", str(MOD / "maker"))
    if kit not in sys.path:
        sys.path.insert(0, kit)
    import makerkit  # noqa: E402 (maker/makerkit/)
    from makerkit import rom as makerrom  # noqa: E402
    from makerkit import yaz0 as makeryaz0  # noqa: E402
    from romio import oot as romio_oot, rom as romio_rom  # noqa: E402 (tools/romio/, on makerkit's path)

    project = _json.load(open(path))
    manifest = _json.load(open(manifest_path))
    runtime = makerkit.Runtime(manifest)
    rom = open(r.args.rom, "rb").read()
    table = makerrom.find_table(rom)
    runtime.check_rom(table)
    test = _json.loads(_os.environ["MAKER_TEST"]) if _os.environ.get("MAKER_TEST") else None
    # (your ROM of Ocarina of Time, for a project with models of it, from the kit's own reader)
    ocarina = romio_oot.Oot().rom.data if romio_rom.rom_path("oot") else None
    # (and the plain game, for one whose rooms have its own floors and walls: the scripts fill it with the same)
    plain = open(_os.environ["MAKER_ROM"], "rb").read() if _os.environ.get("MAKER_ROM") else None
    pool, ctx = makerkit.build(project, runtime, table["pool_vrom"], test, ocarina, plain)
    # The ROM's pool is this project's: its row of the file table, its bytes
    rows = [row for row in makerrom.dma_rows(rom) if row[1] == table["pool_vrom"]]
    # (with the games' own models and textures filled in, or not: a shared game nobody gave that ROM to)
    holes = ctx.objects.filled_in(rom[rows[0][3]:rows[0][3] + len(pool)]) if len(rows) == 1 else {}
    pool = ctx.objects.marked(pool, holes)
    if len(rows) != 1 or rows[0][2] - rows[0][1] != len(pool) or rom[rows[0][3]:rows[0][3] + len(pool)] != pool:
        raise Fail("harness", f"the ROM's pool isn't the project's as makerkit writes it ({path})")
    # And its scene and room files are the project's: each a row of the file table, compressed or not
    rows = {row[1]: row for row in makerrom.dma_rows(rom)}
    for vs, ve, data, what in ctx.files.files:
        row, data = rows.get(vs), ctx.objects.file_of(vs, data, holes)
        held = None if row is None or row[2] != ve else (
            makeryaz0.decompress(rom[row[3]:row[4]]) if row[4] else rom[row[3]:row[3] + ve - vs])
        if held != data:
            raise Fail("harness", f"the ROM's file for {what} isn't the project's as makerkit writes it ({path})")
    r.note("maker: the project", project.get("name", path))
    r.note("maker: its pool", f"{len(pool)} bytes")
    r.note("maker: its files", f"{len(ctx.files.files)} scene and room files, {ctx.files.size()} bytes")
    if ctx.objects.holes:
        r.note("maker: Ocarina of Time's models and textures", f"{len(holes)} of {len(ctx.objects.holes)} filled in")
    if ctx.test is not None:
        r.note("maker: a test build", {k: ctx.test[k] for k in ("scene", "room", "spawn", "entrance")})
    r._maker = (project, manifest, makerkit, ctx)
    return r._maker


def maker_value(r, name):
    return maker_setup(r)[1]["values"][name]


def maker_live(r):
    """The live block (mod_maker.h's ModMakerLive) as the runtime last wrote it, at the manifest's "&gModMaker.live"
    and its fields' offsets: {frames, scene, room, booted, entrance, maker_scene (None: a scene of the game's), health
    (whole hearts), pos}, or None before its magic (no frame of Play yet)"""
    at = maker_value(r, "&gModMaker.live")
    m = r.g.m

    def field(name):
        return at + maker_value(r, f"ModMakerLive.{name}")
    if m.u32(field("magic")) != maker_value(r, "MOD_MAKER_LIVE_MAGIC"):
        return None
    scene = m.u8(field("makerScene"))
    return {"frames": m.u32(field("frames")), "scene": mm.s16(m.u16(field("sceneId"))),
            "room": mm.s8(m.u8(field("room"))), "booted": m.u8(field("booted")),
            "entrance": m.u16(field("entrance")),
            "maker_scene": None if scene == maker_value(r, "MOD_MAKER_LIVE_GAME_SCENE") else scene,
            "health": m.u8(field("health")),
            "pos": tuple(mm.s16(m.u16(field("pos") + k * maker_value(r, "sizeof(Vec3s)") // 3)) for k in range(3))}


def maker_scene_id(r, name):
    """The game's scene id of the project's scene `name`"""
    _, manifest, _, ctx = maker_setup(r)
    return manifest["values"][f"SCENE_MOD_MAKER_{ctx.scene_numbers[name]}"]


def maker_things(r):
    """[(actor, record bytes, hidden, touches)] of the maker things in play, in their records' order"""
    g = r.g
    thing_id = maker_setup(r)[1]["actors"]["ACTOR_EN_MAKER_THING"]
    out = []
    for a in sorted((a for a in g.actors() if a[1] == thing_id), key=lambda a: a[3]):
        base = a[0] + maker_value(r, "offsetof(EnMakerThing, rec)")
        rec = bytes(g.m.u8(base + i) for i in range(MAKER_THING_REC))
        hidden = g.m.u8(a[0] + maker_value(r, "offsetof(EnMakerThing, hidden)"))
        touches = g.m.u32(a[0] + maker_value(r, "offsetof(EnMakerThing, touches)"))
        out.append((a[0], rec, hidden, touches))
    return out


def maker_thing_record(r, index):
    """Record `index` of the project's things, as makerkit wrote it"""
    _, manifest, _, ctx = maker_setup(r)
    size, rows = ctx.tables[manifest["values"]["MOD_MAKER_TABLE_THINGS"]]
    return rows[index]


def maker_find_thing(r, index):
    for t in maker_things(r):
        if t[1] == maker_thing_record(r, index)[:MAKER_THING_REC] and (r.g.m.u16(t[0] + L["Actor.params"]) == index):
            return t
    return None


def maker_door_coords(g, door, pos):
    """(across, ahead) of `pos` in the door's own terms: ahead is its facing"""
    dx, _, dz = g.pos(door)
    yaw = radians(g.yaw(door))
    rx, rz = pos[0] - dx, pos[2] - dz
    return rx * math.cos(yaw) - rz * math.sin(yaw), rx * math.sin(yaw) + rz * math.cos(yaw)


def maker_door_offered(r, door):
    """Whether the game offers Link the door `door` now, so that A opens it: a knob door (En_Door) or a sliding one (a
    shutter, Door_Shutter). Player's doorType (PLAYER_DOORTYPE_HANDLE or _SLIDING) and doorActor the door, as the door's
    own update sets them each frame Link is in front of it facing it (EnDoor_Idle, z_en_door.c; Door_Shutter's idle,
    never while it's locked), after Player's update has cleared them (Player_UpdateCommon)"""
    offer = r.g.door_offer()
    return bool(offer) and offer[1] == door and offer[0] in (L["PLAYER_DOORTYPE_HANDLE"],
                                                             maker_value(r, "PLAYER_DOORTYPE_SLIDING"))


def maker_door_front(r, door, side):
    """A spot `side` (1 or -1: ahead of the door or behind it) MAKER_DOOR_SQUARE_ON out from a door, square on"""
    dx, _, dz = r.g.pos(door)
    yaw = radians(r.g.yaw(door))
    return dx + math.sin(yaw) * side * MAKER_DOOR_SQUARE_ON, dz + math.cos(yaw) * side * MAKER_DOOR_SQUARE_ON


def maker_door_side(r, door):
    """Which side of a door Link is on: 1 ahead of it (its facing), -1 behind"""
    _, ahead = maker_door_coords(r.g, door, r.g.link_pos())
    return 1.0 if ahead >= 0 else -1.0


def maker_open_door(r, door, scene, label, room=None):
    """Link walked up to a door (a knob door or a shutter) on his side of it, square on, until the game offers it to him
    (maker_door_offered), then A, until the scene behind it (and `room`, a door between two rooms of one scene)"""
    g = r.g
    dx, _, dz = g.pos(door)
    start_scene, start_room = g.scene(), g.room()
    fx, fz = maker_door_front(r, door, maker_door_side(r, door))
    yield from r.walk_to(fx, fz, 20, 900, f"in front of {label}")
    for attempt in range(6):
        try:
            yield from r.walk_to(dx, dz, 1, 300, f"to {label}, until the game offers it",
                                 until=lambda: maker_door_offered(r, door))
        except Fail as e:
            r.event(f"at {label}: {e.message}; the offer {g.door_offer()}")
        yield from r.idle(2)
        across, ahead = maker_door_coords(g, door, g.link_pos())
        offered = maker_door_offered(r, door)
        r.event(f"at {label}: {across:.0f} across, {ahead:.0f} ahead, {'offered' if offered else 'not offered'}")
        if not offered:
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
        r.note(f"maker: {label}: tries", attempt + 1)
        return
    raise Fail("place", f"{label} didn't open in 6 tries (from room {start_room}: {r.describe()}; the offer "
               f"{g.door_offer()})")


def maker_spot(scene, room_name, at):
    """A point of a room of the project's scene (x, z), `at` "middle" (a box room's box's, a grid room's grid's) or
    (x, z)"""
    room = scene.room(room_name, "the play test")
    if at == "middle":
        x0, z0, x1, z1 = room.desc["box"] if room.boxed else (room.grid.xs[0], room.grid.zs[0], room.grid.xs[-1],
                                                               room.grid.zs[-1])
        return (x0 + x1) / 2, (z0 + z1) / 2
    return at


def maker_spawn(scene, k=0):
    """Spawn k of a scene as makerkit wrote it (rooms.Translation's: scenekit's Spawn): (its room, (x, y, z), yaw)"""
    s = scene.spawns[k]
    return s.room, s.pos, s.yaw


def maker_doors(scene):
    """The ways between a scene's rooms as makerkit wrote them (rooms.Translation's, and the meter's actors):
    [(kind, (room behind, room it faces), its place (x, y, z), its actor's id)]"""
    return [(w.kind, rooms, w.pos(), actor) for w, (rooms, actor) in zip(scene.ways, scene.door_ids)]


# ------------------------------------------------------------------------------------------------------------------
# The core's steps (maker/projects/core.json)

MAKER_CORE_DOOR = "maker: the project's door in South Clock Town"
MAKER_CORE_SCENE = "maker: the project's first scene, its title its own message"
MAKER_CORE_THINGS = "maker: its things as their records say"
MAKER_CORE_ROOMS = "maker: through the door between its rooms"
MAKER_CORE_TOUCH = "maker: a thing touched (rupees)"
MAKER_CORE_FLAG = "maker: a pad sets a maker flag (past the old 32 kept), and the thing it shows appears"
MAKER_CORE_EXIT = "maker: an exit pad into its second scene, at the spawn it names (past the old 16)"
MAKER_CORE_BACK = "maker: the way back out to the door Link came in by"


def step_maker_core_door(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    yield from r.settle(900, "Link free in South Clock Town")
    first = maker_scene_id(r, project["scenes"][0]["name"])
    doors = []
    for addr, actor_id, cat, params in g.actors(L["ACTORCAT_DOOR"]):
        if actor_id == L["ACTOR_EN_DOOR"] and (params & 0xFFFF) == L["ENDOOR_PARAMS_FRAMED(ENDOOR_FRAMED_FRAME)"] and \
                g.home_rot_z(addr) >= L["MODPLACE_EXIT_FIRST"]:
            doors.append(addr)
    r.note("maker: place-line doors here", len(doors))
    if not doors:
        raise Fail("place", "the project's door (its place line, a framed ACTOR_EN_DOOR) isn't among South Clock "
                            f"Town's actors ({len(g.actors(L['ACTORCAT_DOOR']))} doors there)")
    r.maker_door_pos = g.pos(doors[0])
    yield from maker_open_door(r, doors[0], first, "the project's door")


def step_maker_core_scene(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    desc = project["scenes"][0]
    scene = ctx.scenes[desc["name"]]
    if g.scene() != maker_scene_id(r, desc["name"]):
        raise Fail("place", f"in scene 0x{g.scene():02X}, not the project's first (0x{maker_scene_id(r, desc['name']):02X})")
    room, (sx, sy, sz), yaw = maker_spawn(scene, 0)
    # Its title card: the project's own message (the text bank's), its bytes in the message buffer as the pool has them
    want = ctx.text.id(desc["title"])
    yield from r.wait(lambda: g.title_card() and g.text_id() == want, MAKER_TITLE_FRAMES,
                      f"the scene's title card (message 0x{want:04X})", kind="place", seen=r.describe)
    blob = makerkit.text.encode(ctx.text.messages[desc["title"]], ctx.text, desc["title"])
    buf = g.play() + maker_value(r, "offsetof(PlayState, msgCtx.font.msgBuf)")
    got = bytes(g.m.u8(buf + i) for i in range(len(blob)))
    r.note("maker: the title card's message", f"0x{want:04X}, {len(blob)} bytes")
    if got != blob:
        raise Fail("place", f"the title card's message buffer is {got.hex()}, the project's message {blob.hex()}")
    yield from r.settle(600, "Link free in the project's scene")
    lx, ly, lz = g.link_pos()
    r.note("maker: Link's spawn", f"({lx:.0f}, {ly:.0f}, {lz:.0f}), the scene's ({sx}, {sy}, {sz})")
    if math.hypot(lx - sx, lz - sz) > MAKER_SPAWN_NEAR or abs(ly - sy) > MAKER_FLOOR_NEAR:
        raise Fail("place", f"Link is at ({lx:.0f}, {ly:.0f}, {lz:.0f}), not by spawn 0 ({sx}, {sy}, {sz})")
    if not g.on_ground(g.player()):
        raise Fail("place", "Link isn't standing on the room's floor")
    if g.room() != room:
        raise Fail("place", f"in room {g.room()}, the spawn's is {room}")
    r.checkpoint("the project's first scene")


def step_maker_core_things(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    yield from r.idle(2)
    scene = ctx.scenes[project["scenes"][0]["name"]]
    room = scene.rooms[g.room()]
    want = [p for p in (room.desc.get("put") or []) if p.get("kind") == "thing"]
    things = maker_things(r)
    r.note("maker: things in the room", len(things))
    if len(things) != len(want):
        raise Fail("place", f"{len(things)} maker things in play, room {room.name!r} has {len(want)}")
    for actor, rec, hidden, touches in things:
        index = g.m.u16(actor + L["Actor.params"])
        if rec != maker_thing_record(r, index)[:MAKER_THING_REC]:
            raise Fail("place", f"thing {index}'s record in play is {rec.hex()}, the pool's "
                                f"{maker_thing_record(r, index).hex()}")


def maker_core_transition(r, scene, a, b):
    """The door between rooms a and b of the project's scene, among the actors"""
    g = r.g
    for kind, sides, pos, actor in maker_doors(scene):
        if set(sides) == {a, b}:
            for addr, actor_id, cat, _ in g.actors(L["ACTORCAT_DOOR"]):
                p = g.pos(addr)
                if actor_id == actor and math.hypot(p[0] - pos[0], p[2] - pos[2]) < 2:
                    return addr
            raise Fail("place", f"the door between rooms {a} and {b} isn't among the actors")
    raise Fail("harness", f"the project has no door between rooms {a} and {b}")


def step_maker_core_rooms(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    scene = ctx.scenes[project["scenes"][0]["name"]]
    door = maker_core_transition(r, scene, 0, 1)
    yield from maker_open_door(r, door, maker_scene_id(r, scene.name), "the door between the rooms", room=1)
    yield from r.settle(300, "Link free in the second room")
    r.checkpoint("the second room")


def step_maker_core_touch(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    scene = ctx.scenes[project["scenes"][0]["name"]]
    room = scene.rooms[1]
    puts = room.desc.get("put") or []
    rupee = [p for p in puts if p.get("kind") == "thing" and p.get("touch") == "rupees"][0]
    thing = [t for t in maker_things(r) if math.hypot(r.g.pos(t[0])[0] - rupee["pos"][0],
                                                      r.g.pos(t[0])[2] - rupee["pos"][2]) < 5]
    if not thing:
        raise Fail("place", "the rupee thing isn't at its spot")
    actor = thing[0][0]
    before = g.rupees()
    yield from r.walk_to(rupee["pos"][0], rupee["pos"][2], 10, 900, "Link at the rupee thing",
                         until=lambda: g.m.u32(actor + maker_value(r, "offsetof(EnMakerThing, touches)")) > 0)
    yield from r.wait(lambda: g.m.u32(actor + maker_value(r, "offsetof(EnMakerThing, touches)")) > 0, MAKER_TOUCH_FRAMES,
                      "the rupee thing touched")
    yield from r.idle(60)
    after = g.rupees()
    r.note("maker: rupees", f"{before} -> {after}")
    if after - before != rupee["amount"]:
        raise Fail("place", f"touched, rupees went {before} -> {after}, not up {rupee['amount']}")


def step_maker_core_flag(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    scene = ctx.scenes[project["scenes"][0]["name"]]
    puts = scene.rooms[1].desc.get("put") or []
    pad = [p for p in puts if p.get("kind") == "thing" and p.get("touch") == "flag"][0]
    shown = [p for p in puts if p.get("kind") == "thing" and p.get("need") == pad["flag"]][0]

    def at(spot):
        for t in maker_things(r):
            p = g.pos(t[0])
            if math.hypot(p[0] - spot["pos"][0], p[2] - spot["pos"][2]) < 5:
                return t
        return None

    # Its flag, by its place flag's row (the runtime's: a maker flag's number its row, MOD_PLACE_FLAG_MAKER_KEEP_n or
    # _CYCLE_n), unset until the pad's touched
    n = ctx.flags[pad["flag"]]
    keep = manifest["values"]["MOD_MAKER_FLAGS_KEEP"]
    row = f"MOD_PLACE_FLAG_MAKER_KEEP_{n:02}" if n < keep else f"MOD_PLACE_FLAG_MAKER_CYCLE_{n - keep:02}"
    if at(shown) is None or not at(shown)[2]:
        raise Fail("place", "the thing the pad shows is there before the pad is touched")
    if g.flag(row):
        raise Fail("place", f"the pad's flag ({row}) is set before the pad is touched")
    yield from r.walk_to(pad["pos"][0], pad["pos"][2], 10, 900, "Link on the pad", until=lambda: at(pad)[3] > 0)
    yield from r.wait(lambda: at(pad)[3] > 0, MAKER_TOUCH_FRAMES, "the pad touched")
    yield from r.wait(lambda: not at(shown)[2], 30, "the thing the pad shows appears")
    r.note("maker: the pad's flag", f"{pad['flag']}: maker flag {n}, {row}")
    if not g.flag(row):
        raise Fail("place", f"the pad was touched and the thing it shows appeared, and its flag's row {row} (maker "
                            f"flag {n}) isn't set")


def step_maker_core_exit(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    scene = ctx.scenes[project["scenes"][0]["name"]]
    room = scene.rooms[g.room()]
    x0, z0, x1, z1, n = room.exits[0]
    second = project["scenes"][1]["name"]
    yield from r.walk_to((x0 + x1) / 2, (z0 + z1) / 2, 15, 900, "Link onto the exit pad",
                         until=lambda: g.transition()[0] != 0 or g.scene() != maker_scene_id(r, scene.name))
    yield from r.wait(lambda: in_play(g, maker_scene_id(r, second)) and g.transition() == (0, L["TRANS_MODE_OFF"]),
                      1200, f"the second scene (0x{maker_scene_id(r, second):02X})", kind="place", seen=r.describe)
    yield from r.settle(600, "Link free in the second scene")
    # At the spawn the exit pad names (its entrance the save's), wherever in the scene's spawns it is
    to = [e for e in room.desc["exits"] if isinstance(e.get("to"), dict)][0]["to"]
    k = to.get("spawn", 0)
    sc = ctx.scenes[second]
    room, (sx, sy, sz), yaw = maker_spawn(sc, k)
    lx, ly, lz = g.link_pos()
    want = ctx.entrance(to, "the play test")
    r.note("maker: Link in the second scene", f"({lx:.0f}, {ly:.0f}, {lz:.0f}), spawn {k} of {len(sc.spawns)}, "
                                              f"entrance 0x{g.save_entrance():04X}")
    if g.save_entrance() != want:
        raise Fail("place", f"came in by entrance 0x{g.save_entrance():04X}, not the exit's (0x{want:04X}: spawn {k})")
    if math.hypot(lx - sx, lz - sz) > MAKER_SPAWN_NEAR:
        raise Fail("place", f"Link is at ({lx:.0f}, {lz:.0f}), not by its spawn {k} ({sx}, {sz})")
    r.checkpoint("the second scene")


def step_maker_core_back(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    sc = ctx.scenes[project["scenes"][1]["name"]]
    room = sc.rooms[g.room()]
    x0, z0, x1, z1, n = room.exits[0]
    town = L["SCENE_CLOCKTOWER"] if "SCENE_CLOCKTOWER" in L else manifest["scenes"]["SCENE_CLOCKTOWER"]
    yield from r.walk_to((x0 + x1) / 2, (z0 + z1) / 2, 15, 900, "Link onto the way back",
                         until=lambda: g.transition()[0] != 0 or g.scene() != maker_scene_id(r, sc.name))
    yield from r.wait(lambda: in_play(g, town) and g.transition() == (0, L["TRANS_MODE_OFF"]), 1200,
                      "South Clock Town", kind="place", seen=r.describe)
    yield from r.settle(600, "Link free in South Clock Town")
    lx, ly, lz = g.link_pos()
    dx, dy, dz = r.maker_door_pos
    r.note("maker: back out", f"({lx:.0f}, {lz:.0f}), the door at ({dx:.0f}, {dz:.0f})")
    if math.hypot(lx - dx, lz - dz) > MAKER_WAY_BACK_NEAR:
        raise Fail("place", f"Link is back at ({lx:.0f}, {lz:.0f}), not by the door ({dx:.0f}, {dz:.0f})")


MAKER_MEMORY = "maker: each room's memory, against the meter"


def maker_memory_sample(r, mem):
    """A look at the heaps in a maker scene (Runner.sample_memory's, every MEMORY_EVERY frames): the actors' heap's
    whole (its blocks and their nodes), its lowest free and the object space's most, kept by scene and room for
    step_maker_memory"""
    project, manifest, makerkit, ctx = r._maker
    g = r.g
    if not hasattr(r, "_maker_scene_ids"):
        r._maker_scene_ids = {manifest["values"][f"SCENE_MOD_MAKER_{n}"]: name for name, n in ctx.scene_numbers.items()}
        r._maker_memory = {}
    name, room = r._maker_scene_ids.get(g.scene()), g.room()
    if name is None or room is None or room < 0:
        return
    a, o = mem["arena"], mem["objects"]
    total = a["free"] + a["used"] + a["nodes"] * manifest["values"]["sizeof(ArenaNode)"]
    s = r._maker_memory.setdefault((name, room), {"total": total, "free_min": a["free"], "largest_min": a["largest"],
                                                  "objects_max": 0, "objects_space": o["used"] + o["free"],
                                                  "looks": 0})
    s["total"] = min(s["total"], total)
    s["free_min"] = min(s["free_min"], a["free"])
    s["largest_min"] = min(s["largest_min"], a["largest"])
    # While a room loads, the room context names the new room but the object space is still the last room's (its
    # list is read once the room's file is in: Room_ProcessRoomRequest), so a look then isn't the new room's
    if (g.rooms_loaded() or {}).get("status"):
        s["looks_loading"] = s.get("looks_loading", 0) + 1
        return
    if o["used"] >= s["objects_max"]:
        objects = g.play() + L["PlayState.objectCtx"]
        n = min(g.m.u8(objects + L["ObjectContext.numEntries"]), L["ObjectContext.slots.count"])
        ids = [g.m.u16(objects + L["ObjectContext.slots"] + k * L["sizeof(ObjectEntry)"] + L["ObjectEntry.id"])
               for k in range(n)]
        s["object_ids"] = [abs(i - 0x10000 if i & 0x8000 else i) for i in ids]
    s["objects_max"] = max(s["objects_max"], o["used"])
    s["looks"] += 1


_maker_sample_memory = Runner.sample_memory


def _maker_sample(self):
    mem = _maker_sample_memory(self)
    if getattr(self, "_maker", None) and "arena" in mem and not self.heap_hidden:
        maker_memory_sample(self, mem)
    return mem


Runner.sample_memory = _maker_sample


def step_maker_memory(r):
    """Each maker room the route went through, its memory as the game had it (maker_memory_sample's looks) against
    the meter's (makerkit check's "measures", maker/makerkit/meter.py): the meter must read at least what the game
    used. Its actors' heap: the meter's free (what it leaves of its limit through the room's worst door) at most the
    lowest free the game had there; its object space: the meter's use at least the most the game had, its limit the
    game's space. Each room's numbers are noted (maker/README.md, "Checks and the meter")"""
    yield from ()
    project, manifest, makerkit, ctx = maker_setup(r)
    seen = getattr(r, "_maker_memory", None)
    if not seen:
        raise Fail("harness", "no look at the heaps in a maker scene")
    measures = makerkit.check(project, makerkit.Runtime(manifest), oot=ctx.objects.rom)["measures"]
    if not measures.get("scenes"):
        raise Fail("harness", "the meter has no readings (the runtime's manifest has no memory numbers)")
    scenes = {s["name"]: s for s in measures["scenes"]}
    low = []
    for (name, room), s in sorted(seen.items()):
        rooms = {int(m["path"].rsplit("/", 1)[1]): m for m in scenes[name]["rooms"]}
        m = rooms[room]
        heap, objects = m["heap_door"], m["objects"]
        out = {"meter_use": heap["used"], "meter_left": heap["limit"], "meter_free": heap["limit"] - heap["used"],
               "game_total": s["total"], "game_use": s["total"] - s["free_min"], "game_free": s["free_min"],
               "game_largest": s["largest_min"], "meter_objects": objects["used"], "meter_space": objects["limit"],
               "game_objects": s["objects_max"], "game_space": s["objects_space"], "looks": s["looks"],
               "looks_loading": s.get("looks_loading", 0)}
        names = {v: k for k, v in manifest["objects"].items()}
        listed = set(ctx.scenes[name].room(room, "the play test").object_ids)
        out["game_objects_past_the_room"] = [names.get(i, i) for i in s.get("object_ids", []) if i not in listed]
        r.note(f"maker: memory, {name} room {room}", out)
        if out["meter_free"] > out["game_free"]:
            low.append(f"{name} room {room}: the heap's free {out['meter_free']} by the meter, {out['game_free']} "
                       "in the game")
        if out["meter_objects"] < out["game_objects"] or out["meter_space"] > out["game_space"]:
            low.append(f"{name} room {room}: objects {out['meter_objects']} of {out['meter_space']} by the meter, "
                       f"{out['game_objects']} of {out['game_space']} in the game")
    if low:
        raise Fail("memory", "the meter reads less than the game used: " + "; ".join(low))


ROUTES["maker_core"] = START[:5] + [
    Step(MAKER_CORE_DOOR, step_maker_core_door, critical=True),
    Step(MAKER_CORE_SCENE, step_maker_core_scene, critical=True),
    Step(MAKER_CORE_THINGS, step_maker_core_things),
    Step(MAKER_CORE_ROOMS, step_maker_core_rooms, critical=True),
    Step(MAKER_CORE_TOUCH, step_maker_core_touch),
    Step(MAKER_CORE_FLAG, step_maker_core_flag),
    Step(MAKER_CORE_EXIT, step_maker_core_exit, critical=True),
    Step(MAKER_CORE_BACK, step_maker_core_back),
    Step(MAKER_MEMORY, step_maker_memory),
]
