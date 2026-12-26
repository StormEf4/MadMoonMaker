"""
The Zelda maker's start here (maker/README.md, "Test-play: start here"): a test build, its pool's header naming where
the game starts (testStart), played from power-on with no button pressed. The route, maker_start: the core sample's test
build into its second room (maker/test.sh's core-start: makerkit fill --test hall/inner, MAKER_TEST its test), where
the runtime sends the first scene (the title demo's) with a new file made in RAM. Link arrives in the test's room at its
spawn (one added for the test: the room has none of its own) with the title never shown and the file select never run;
the file is the game's new one (human Link, the Kokiri Sword on B and as his gear with the Hero's Shield, three hearts,
the first day's morning with the clock running, gameMode normal) and no file's (fileNum 0xFF: nothing is written to the
flash); and the live block (mod_maker.h's ModMakerLive) says where he is, frame by frame.

Part of tools/playtest/route.py (the runtime's copy only: maker/runtime/parts/core.py's ROUTE_PARTS, after maker.py),
not a module of its own: its names are route.py's globals.
"""

MAKER_START_FRAMES = 3600  # From the console logo to Link in the test's room: the boot and one scene's load
MAKER_START_HEARTS = 3
MAKER_START_CLOCK_FRAMES = 300  # The clock seen moving on within this (the game's 3 a frame: a few frames)
MAKER_START_LIVE_FRAMES = 40  # The live block's frames counted on this many game frames, as GameState's are

MAKER_START_ARRIVE = "maker: start here: Link in the test's room, no button pressed, the title never shown"
MAKER_START_FILE = "maker: start here: the game's new file, in RAM only"
MAKER_START_LIVE = "maker: start here: the live block follows the game"


def maker_start_test(r):
    """(project, ctx, its test: ctx.test, the scene's Translation, (room, pos, yaw) of the test's spawn)"""
    project, manifest, makerkit, ctx = maker_setup(r)
    if ctx.test is None:
        raise Fail("harness", "maker_start plays a test build: MAKER_TEST names its test (maker/test.sh's core-start)")
    scene = ctx.scenes[ctx.test["scene"]]
    return project, ctx, ctx.test, scene, maker_spawn(scene, ctx.test["spawn"])


def step_maker_start_arrive(r):
    g = r.g
    project, ctx, test, scene, (room, (sx, sy, sz), yaw) = maker_start_test(r)
    want = maker_scene_id(r, test["scene"])
    seen = {"states": [], "title": None, "pressed": None}

    def look():
        # Every frame until he's there: what the game ran (the title demo is Play on the cutscene map, the file select
        # a game state of its own), and the pad, which nothing of the route has touched
        kind = g.kind()
        if kind is not None and (not seen["states"] or seen["states"][-1] != kind):
            seen["states"].append(kind)
        if kind == "file select" and seen["title"] is None:
            seen["title"] = "the file select ran"
        if kind == "play" and g.scene() == L["SCENE_SPOT00"] and seen["title"] is None:
            seen["title"] = f"the title demo's scene (0x{L['SCENE_SPOT00']:02X}) was entered"
        if (r.buttons or r.stick != (0, 0)) and seen["pressed"] is None:
            seen["pressed"] = (r.buttons, r.stick)
        live = maker_live(r)
        return (in_play(g, want) and g.room() == room and g.transition() == (0, L["TRANS_MODE_OFF"]) and
                live is not None and live["booted"] == 1)

    yield from r.wait(look, MAKER_START_FRAMES, f"Link in the test's room ({test['scene']}/{test['room']}: scene "
                      f"0x{want:02X}, room {room})", kind="place", seen=r.describe)
    r.note("maker: game states seen", seen["states"])
    if seen["pressed"] is not None:
        raise Fail("harness", f"the route touched the pad before Link arrived ({seen['pressed']})")
    if seen["title"] is not None:
        raise Fail("place", f"a test build boots straight into its start, but {seen['title']}")
    # He stands at the test's spawn (one added for it: makerkit's testplay.room_spawn), on its floor, and is his own
    yield from r.wait(lambda: g.player() is not None and g.on_ground(g.player()), 120, "Link on the room's floor",
                      kind="place", seen=r.describe)
    lx, ly, lz = g.link_pos()
    r.note("maker: Link's start", f"({lx:.0f}, {ly:.0f}, {lz:.0f}), the spawn's ({sx}, {sy}, {sz}), spawn "
                                  f"{test['spawn']}" + (" (added for the test)" if test.get("added") else ""))
    if math.hypot(lx - sx, lz - sz) > MAKER_SPAWN_NEAR or abs(ly - sy) > MAKER_FLOOR_NEAR:
        raise Fail("place", f"Link is at ({lx:.0f}, {ly:.0f}, {lz:.0f}), not by the test's spawn ({sx}, {sy}, {sz})")
    yield from r.wait(lambda: g.free(), 600, "Link free to move, nothing pressed", kind="place", seen=r.describe)
    r.checkpoint("the test's start")


def step_maker_start_file(r):
    g = r.g
    project, ctx, test, scene, spawn = maker_start_test(r)
    base = g.save_base()
    shield_kind = L["EQUIP_TYPE_SHIELD"]
    shield = (g.m.u16(base + L["SaveContext.save.saveInfo.equips.equipment"]) &
              g.m.u16(g.sym("gEquipMasks") + 2 * shield_kind)) >> g.m.u8(g.sym("gEquipShifts") + shield_kind)
    got = {"gameMode": g.game_mode(), "form": g.player_form(), "health": g.health(),
           "capacity": g.health_capacity(), "B": g.c_item(L["EQUIP_SLOT_B"])[0], "sword": g.own_sword(),
           "shield": shield, "day": g.day(), "time": g.time(),
           "fileNum": mm.s32(g.m.u32(base + L["SaveContext.fileNum"]))}
    r.note("maker: the new file", got)
    hearts = MAKER_START_HEARTS * 0x10  # (16 a heart: Game.health's)
    want = {"gameMode": L["GAMEMODE_NORMAL"], "form": L["PLAYER_FORM_HUMAN"], "health": hearts, "capacity": hearts,
            "B": L["ITEM_SWORD_KOKIRI"], "sword": L["EQUIP_VALUE_SWORD_KOKIRI"],
            "shield": maker_value(r, "EQUIP_VALUE_SHIELD_HERO"), "day": 1, "fileNum": 0xFF}
    wrong = [f"{k} {got[k]} (the new file's {v})" for k, v in want.items() if got[k] != v]
    # The first day's morning: from 8:00 (the runtime's), never back past 6:00 nor on to the evening
    morning = maker_value(r, "CLOCK_TIME(8, 0)")
    if not morning <= got["time"] < morning + 0x1000:
        wrong.append(f"the time 0x{got['time']:04X} (the first morning's from 0x{morning:04X})")
    if wrong:
        raise Fail("place", "a test build's file isn't the game's new one: " + ", ".join(wrong))
    # The clock runs
    t0 = g.time()
    yield from r.wait(lambda: g.time() != t0, MAKER_START_CLOCK_FRAMES, "the clock moving on", kind="place",
                      seen=lambda: f"the time 0x{g.time():04X}")
    r.note("maker: the clock", f"0x{t0:04X} -> 0x{g.time():04X}")


def step_maker_start_live(r):
    g = r.g
    project, ctx, test, scene, (room, spawn_pos, yaw) = maker_start_test(r)
    live = maker_live(r)
    if live is None:
        raise Fail("place", "no live block (its magic isn't at the manifest's &gModMaker.live)")
    r.note("maker: the live block", live)
    want = {"scene": maker_scene_id(r, test["scene"]), "room": room, "booted": 1, "entrance": test["entrance"],
            "maker_scene": ctx.scene_numbers[test["scene"]], "health": MAKER_START_HEARTS}
    wrong = [f"{k} {live[k]} (the game's {v})" for k, v in want.items() if live[k] != v]
    lx, ly, lz = g.link_pos()
    if math.dist(live["pos"], (lx, ly, lz)) > 2:
        wrong.append(f"pos {live['pos']} (Link's ({lx:.0f}, {ly:.0f}, {lz:.0f}))")
    if wrong:
        raise Fail("place", "the live block doesn't say what the game has: " + ", ".join(wrong))
    # Its frames go on as the game's (one a game frame)
    f0, l0 = g.frames(), live["frames"]
    yield from r.wait(lambda: g.frames() - f0 >= MAKER_START_LIVE_FRAMES, MAKER_START_LIVE_FRAMES * 6,
                      f"{MAKER_START_LIVE_FRAMES} game frames", seen=r.describe)
    f1, l1 = g.frames(), maker_live(r)["frames"]
    r.note("maker: the live block's frames", f"{l1 - l0} in {f1 - f0} game frames")
    if abs((l1 - l0) - (f1 - f0)) > 1:
        raise Fail("place", f"the live block counted {l1 - l0} frames while the game ran {f1 - f0}")


ROUTES["maker_start"] = [
    Step("boot", step_boot),
    Step(MAKER_START_ARRIVE, step_maker_start_arrive, critical=True),
    Step(MAKER_START_FILE, step_maker_start_file),
    Step(MAKER_START_LIVE, step_maker_start_live),
]
