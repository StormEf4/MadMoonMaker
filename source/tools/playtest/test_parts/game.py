"""
The trial's descriptions, the checks (check, FAILS), a RAM and an ELF of the test's own, and mm.Game on them: the game,
the heaps, the watchdog.

Part of tools/playtest/test_playtest.py, not a module of its own: test_playtest.py runs its parts in order (its _PARTS)
in its own namespace, so the names here are its globals, and the parts before this one's are seen here.
"""

TRIAL_DUNGEON = HERE.parent / "trial/mod_trial_dungeon.py"
TRIAL_FIELD = HERE.parent / "trial/mod_trial_field.py"


def place_xyz(text):
    """"x,y,z" -> (x, y, z), as tools/kit.py trial's place lines name a place"""
    return tuple(int(v) for v in text.split(","))


def exit_floors(description):
    """[(room, x0, x1, z0, z1, exit)] of a scene description's exit floors (its collision parts with {"exit": n}),
    and its exits"""
    scene = scenekit.load_description(description)
    out = []
    for room, desc in enumerate(scene.rooms):
        for part in desc.collision:
            if len(part) > 2 and part[2].get("exit"):
                pts = [v for face in part[1] for v in face]
                out.append((room, min(p[0] for p in pts), max(p[0] for p in pts), min(p[2] for p in pts),
                            max(p[2] for p in pts), part[2]["exit"]))
    return out, scene.exits

FAILS = []


def check(cond, what):
    if not cond:
        FAILS.append(what)
        print(f"FAILED: {what}")


# ---------------------------------------------------------------------------------------------------------------------
# A RAM and an ELF of the test's own


class FakeMem:
    def __init__(self):
        self.ram = bytearray(emulib.RDRAM_SIZE)

    def _p(self, addr):
        return emulib.Emulator.phys(addr)

    def read(self, addr, n):
        p = self._p(addr)
        return bytes(self.ram[p:p + n])

    def u32(self, addr):
        return struct.unpack_from(">I", self.ram, self._p(addr))[0]

    def u16(self, addr):
        return struct.unpack_from(">H", self.ram, self._p(addr))[0]

    def u8(self, addr):
        return self.ram[self._p(addr)]

    def write_u32(self, addr, v):
        struct.pack_into(">I", self.ram, self._p(addr), v & 0xFFFFFFFF)

    def write_u16(self, addr, v):
        struct.pack_into(">H", self.ram, self._p(addr), v & 0xFFFF)

    def write_u8(self, addr, v):
        self.ram[self._p(addr)] = v & 0xFF

    def f32(self, addr, v):
        struct.pack_into(">f", self.ram, self._p(addr), v)


class FakeElf:
    def __init__(self, symbols, funcs):
        self.symbols = symbols  # name -> (addr, size)
        self.funcs = sorted(funcs)  # (addr, size, name)

    def find(self, name):
        return self.symbols.get(name)

    def addr(self, name):
        return self.symbols[name][0]

    def func_at(self, addr):
        for start, size, name in self.funcs:
            if start <= addr < start + size:
                return f"{name}+0x{addr - start:X}"
        return None

    @staticmethod
    def symbol_bytes(name, n):
        """A data symbol's bytes: its name's, over and over (each of the pouch's textures its own)"""
        seed = name.encode()
        return (seed * (n // len(seed) + 1))[:n]


class Args:
    """What the runner reads of the play test's command line, for a runner over a RAM of the test's own"""
    verbose = False
    frames = False
    minutes = 1
    out = "/nonexistent"
    elf = "/nonexistent/mm-n64-us.elf"  # (no sequence 0 beside it: the chime's place in it isn't read)


def node(mem, at, size, free, nxt):
    mem.write_u16(at + L["ArenaNode.magic"], 0x7373)
    mem.write_u16(at + L["ArenaNode.isFree"], 1 if free else 0)
    mem.write_u32(at + L["ArenaNode.size"], size)
    mem.write_u32(at + L["ArenaNode.next"], nxt)


def test_game():
    mem = FakeMem()
    play_main, fs_main_vram, actor_func = 0x800A0000, 0x80900100, 0x80A00010
    syms = {
        "malloc_arena": (0x80100000, 0x24), "sZeldaArena": (0x80100100, 0x24), "sFaultInstance": (0x80100200, 4),
        "gSaveContext": (0x80110000, 0x4000), "gGameStateOverlayTable": (0x80120000, 7 * 0x30),
        "gActorOverlayTable": (0x80121000, 4 * 0x20), "Play_Main": (play_main, 0x100),
        "FileSelect_Main": (fs_main_vram, 0x100),
    }
    elf = FakeElf(syms, [(play_main, 0x100, "Play_Main"), (actor_func, 0x40, "EnTest_Update"),
                         (fs_main_vram, 0x100, "FileSelect_Main")])
    g = mm.Game(mem, elf)
    # The system heap: a free block, then the game state's block (play)
    heap = syms["malloc_arena"][0]
    mem.write_u8(heap + L["Arena.isInit"], 1)
    mem.write_u32(heap + L["Arena.head"], 0x80200000)
    node(mem, 0x80200000, 0x100, True, 0x80200110)
    node(mem, 0x80200110, 0x20000, False, 0)
    play = 0x80200120
    mem.write_u32(play + L["GameState.main"], play_main)
    check(g.state() == ("play", play), f"the play state found on the system heap ({g.state()})")
    # A game state overlay's main, relocated: the file select loaded at 0x80800000 (its vram at 0x80900000)
    ovl = syms["gGameStateOverlayTable"][0] + L["GAMESTATE_FILE_SELECT"] * L["sizeof(GameStateOverlay)"]
    mem.write_u32(ovl + L["GameStateOverlay.loadedRamAddr"], 0x80800000)
    mem.write_u32(ovl + L["GameStateOverlay.vramStart"], 0x80900000)
    mem.write_u32(play + L["GameState.main"], 0x80800100)
    check(g.state() == ("file select", play), f"the file select's relocated main ({g.state()})")
    mem.write_u32(play + L["GameState.main"], play_main)
    check(g.kind() == "play", "back to play")
    # The heap's numbers
    a = g.arena("malloc_arena")
    check((a["free"], a["used"], a["largest"], a["nodes"], a["ok"]) == (0x100, 0x20000, 0x100, 2, True),
          f"the system heap walked ({a})")
    # The next largest free block beside the largest (what the disguise's band is chosen by)
    node(mem, 0x80200110, 0x20000, False, 0x80220120)
    node(mem, 0x80220120, 0x200, True, 0)
    a = g.arena("malloc_arena")
    check((a["largest"], a["second"], a["free"]) == (0x200, 0x100, 0x300), f"the next largest free block ({a})")
    node(mem, 0x80200110, 0x20000, False, 0)
    mem.write_u16(0x80200110 + L["ArenaNode.magic"], 0x1234)
    check(not g.arena("malloc_arena")["ok"], "a corrupt node seen")
    mem.write_u16(0x80200110 + L["ArenaNode.magic"], 0x7373)
    # Actors: Link and a door
    lists = play + L["PlayState.actorCtx"] + L["ActorContext.actorLists"]
    link, door = 0x80300000, 0x80300200
    mem.write_u32(lists + L["ACTORCAT_PLAYER"] * 0xC + 4, link)
    mem.write_u32(lists + L["ACTORCAT_DOOR"] * 0xC + 4, door)
    mem.write_u16(door + L["Actor.id"], L["ACTOR_EN_DOOR"])
    mem.write_u8(door + L["Actor.category"], L["ACTORCAT_DOOR"])
    mem.write_u16(door + L["Actor.params"], L["ENDOOR_PARAMS_FRAMED(ENDOOR_FRAMED_FRAME)"])
    mem.f32(link + L["Actor.world.pos"], 12.5)
    mem.f32(link + L["Actor.world.pos"] + 8, -40.0)
    check(g.player() == link and g.link_pos() == (12.5, 0.0, -40.0), f"Link found ({g.link_pos()})")
    check([a[0] for a in g.find_actors(L["ACTOR_EN_DOOR"])] == [door], "the door found by its id")
    # The Giant's Mask: Link's mask, size and change, the meter and the C buttons' statuses read where the game keeps
    # them; magic given (learned, and what it holds); C-Left's item and slot
    save = syms["gSaveContext"][0]
    mem.write_u8(link + L["Player.currentMask"], L["PLAYER_MASK_GIANT"])
    mem.f32(link + L["Actor.scale"] + 4, 0.1)
    mem.write_u32(link + L["Player.stateFlags1"], L["PLAYER_STATE1_100"])
    mem.write_u16(save + L["SaveContext.magicState"], L["MAGIC_STATE_CONSUME_GIANTS_MASK"])
    mem.write_u8(save + L["SaveContext.buttonStatus"] + L["EQUIP_SLOT_C_DOWN"], L["BUTTON_GREYED"])
    g.set_magic(30)
    g.equip_c(L["EQUIP_SLOT_C_LEFT"], L["ITEM_MASK_GIANT"], L["SLOT_MASK_GIANT"])
    s = g.giant()
    check(s["mask"] == L["PLAYER_MASK_GIANT"] and abs(s["scale"] - 0.1) < 1e-6 and s["changing"] and
          s["magic_state"] == L["MAGIC_STATE_CONSUME_GIANTS_MASK"] and s["magic"] == 30 and
          s["c_down"] == L["BUTTON_GREYED"] and s["c_left"] == 0 and
          mem.u8(save + L["SaveContext.save.saveInfo.playerData.isMagicAcquired"]) == 1 and
          g.c_item(L["EQUIP_SLOT_C_LEFT"]) == (L["ITEM_MASK_GIANT"], L["SLOT_MASK_GIANT"]),
          f"the Giant's Mask's state read, magic given, C-Left's item ({s})")
    mem.write_u32(link + L["Player.stateFlags1"], 0)
    # The active camera (its pointer by activeCamId): its eye, where it looks, its tilt
    cam = 0x80300800
    mem.write_u16(play + L["PlayState.activeCamId"], 2)
    mem.write_u32(play + L["PlayState.cameraPtrs"] + 8, cam)
    mem.f32(cam + L["Camera.eye"] + 4, 90.0)
    mem.f32(cam + L["Camera.at"], -5.0)
    mem.write_u16(cam + L["Camera.roll"], -0x4002)
    mem.f32(cam + L["Camera.fov"], 60.0)
    c = g.camera()
    check(c == {"id": 2, "eye": (0.0, 90.0, 0.0), "at": (-5.0, 0.0, 0.0), "roll": -0x4002, "fov": 60.0},
          f"the active camera read ({c})")
    # Link put down as the game's respawn does (world.pos, prevPos, home.pos)
    g.put_link((1.0, 2.0, 3.0))
    check(all(g.vec3f(link + L[f]) == (1.0, 2.0, 3.0) for f in ("Actor.world.pos", "Actor.prevPos", "Actor.home.pos")),
          "Link put down: world.pos, prevPos and home.pos")
    g.put_link((12.5, 0.0, -40.0))
    mem.write_u16(syms["gSaveContext"][0] + L["SaveContext.save.saveInfo.playerData.health"], 0x30)
    check(g.health() == 0x30, f"Link's health read ({g.health()})")
    # The door the game offers Link (A opens it): Player's doorType a knob door's and doorActor the door
    check(not g.door_offered(door), "no door offered yet")
    mem.write_u8(link + L["Player.doorType"], L["PLAYER_DOORTYPE_HANDLE"])
    mem.write_u32(link + L["Player.doorActor"], door)
    check(g.door_offered(door) and not g.door_offered(door + 0x10), "the door offered (doorType and doorActor)")
    mem.write_u8(link + L["Player.doorType"], 0xFF)  # PLAYER_DOORTYPE_TALKING (-1): a door that only talks
    check(not g.door_offered(door), "a door that talks isn't one offered to open")
    # The scene's title card isn't a text box (nothing to close: it ends by itself, and Link can act under it)
    msg = play + L["PlayState.msgCtx.msgMode"]
    for mode, box, card in ((0, False, False), (0x47, False, True), (0x45, False, True), (0x49, False, True),
                            (0x04, True, False), (0x4A, True, False)):
        mem.write_u8(msg, mode)
        check((g.text_box(), g.title_card()) == (box, card), f"msgMode 0x{mode:02X}: text box {box}, title card {card}")
    mem.write_u8(msg, 0)
    # Objects: two slots used out of the space
    objs = play + L["PlayState.objectCtx"]
    mem.write_u32(objs + L["ObjectContext.spaceStart"], 0x80400000)
    mem.write_u32(objs + L["ObjectContext.spaceEnd"], 0x80500000)
    mem.write_u8(objs + L["ObjectContext.numEntries"], 2)
    mem.write_u32(objs + L["ObjectContext.slots"] + 2 * L["sizeof(ObjectEntry)"] + L["ObjectEntry.segment"],
                  0x80430000)
    check(g.objects() == {"used": 0x30000, "free": 0xD0000, "slots": 2}, f"the object space ({g.objects()})")
    # An object's slot: loaded (its id), and one still loading (its id negative)
    mem.write_u16(objs + L["ObjectContext.slots"] + 0 * L["sizeof(ObjectEntry)"] + L["ObjectEntry.id"], 1)
    mem.write_u16(objs + L["ObjectContext.slots"] + 1 * L["sizeof(ObjectEntry)"] + L["ObjectEntry.id"], -0x283)
    check(g.object_slot(1) == (0, True) and g.object_slot(0x283) == (1, False) and g.object_slot(5) is None,
          f"an object's slot ({g.object_slot(1)}, {g.object_slot(0x283)}, {g.object_slot(5)})")
    # A skeleton's SkelAnime, right after its actor's Actor (6.7)
    skel = door + L["sizeof(Actor)"] + L["ModSkel.skelAnime"]
    mem.write_u8(skel + L["SkelAnime.limbCount"], 7)
    mem.write_u8(skel + L["SkelAnime.mode"], L["ANIMMODE_ONCE"])
    mem.write_u32(skel + L["SkelAnime.animation"], 0x06001230)
    mem.f32(skel + L["SkelAnime.curFrame"], 12.0)
    mem.f32(skel + L["SkelAnime.animLength"], 31.0)
    s = g.skel(door)
    check((s["limbs"], s["mode"], s["animation"], s["frame"], s["length"]) == (7, 2, 0x06001230, 12.0, 31.0),
          f"a skeleton's SkelAnime read ({s})")
    # A switch flag
    mem.write_u32(play + L["PlayState.actorCtx"] + L["ActorContext.sceneFlags.switches"], 1 << 1)
    check(g.switch_flag(1) and not g.switch_flag(2), "switch flag 1")
    # The save's flags by their registry names
    check(g.flag("WEEKEVENTREG_MOD_POUCH_DEV_KIT") is False, "a flag clear")
    g.set_flag("WEEKEVENTREG_MOD_POUCH_DEV_KIT")
    off, mask = mm.save_flag("WEEKEVENTREG_MOD_POUCH_DEV_KIT")
    check(g.flag("WEEKEVENTREG_MOD_POUCH_DEV_KIT") and mem.u8(syms["gSaveContext"][0] + off) == mask, "a flag set")
    # A warp written as the game's transition
    g.warp(0xD800)
    check(mem.u16(play + L["PlayState.nextEntrance"]) == 0xD800 and
          mm.s8(mem.u8(play + L["PlayState.transitionTrigger"])) == L["TRANS_TRIGGER_START"], "a warp written")
    # A crash in an actor's overlay: named by its function
    check(g.fault() is None, "no crash yet")
    mgr, thread = 0x80600000, 0x80601000
    mem.write_u32(syms["sFaultInstance"][0], mgr)
    actor_ovl = syms["gActorOverlayTable"][0] + 3 * L["sizeof(ActorOverlay)"]
    mem.write_u32(actor_ovl + L["ActorOverlay.loadedRamAddr"], 0x80700000)
    mem.write_u32(actor_ovl + L["ActorOverlay.vramStart"], 0x80A00000)
    mem.write_u32(actor_ovl + L["ActorOverlay.vramEnd"], 0x80A01000)
    mem.write_u32(thread + L["OSThread.context.pc"], 0x80700018)
    mem.write_u32(thread + L["OSThread.context.cause"], 2 << 2)
    mem.write_u32(thread + L["OSThread.context.badvaddr"], 0x0000000C)
    mem.write_u32(thread + L["OSThread.context.ra"], play_main + 0x20)
    mem.write_u32(mgr + L["FaultMgr.faultedThread"], thread)
    f = g.fault()
    check(f is not None and f["where"].startswith("EnTest_Update+0x8 (actor overlay 3") and
          f["ra_where"] == "Play_Main+0x20" and f["cause_code"] == 2, f"a crash named ({f})")
    # The mod's scenes, and an entrance
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "src").mkdir()
        (Path(d) / "src/mod_scenes.def").write_text(
            "// DEFINE_MOD_SCENE(comment, SCENE_MOD_NOT)\n"
            "DEFINE_MOD_SCENE(mod_trial_hall, SCENE_MOD_TRIAL_HALL, 0, 0, 0, 0)\n"
            "DEFINE_MOD_SCENE(mod_trial_dungeon, SCENE_MOD_TRIAL_DUNGEON, 0, 0, 0, 0)\n")
        scenes = mm.mod_scenes(d)
        check(scenes == {"mod_trial_hall": (0x71, 0x6E), "mod_trial_dungeon": (0x72, 0x6F)}, f"the scenes ({scenes})")
    check(mm.entrance(L["ENTR_SCENE_SOUTH_CLOCK_TOWN"]) == L["ENTRANCE(SOUTH_CLOCK_TOWN, 0)"], "ENTRANCE()")
    # A mod actor's id, from its actor table line in the patch (the trial's enemy)
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "patches").mkdir()
        (Path(d) / "patches/0001-mod-hooks.patch").write_text(
            "-/* 0x042 */ DEFINE_ACTOR_UNSET(ACTOR_UNSET_42)\n"
            f"+/* 0x042 */ DEFINE_ACTOR({mm.TRIAL_ENEMY}, ACTOR_EN_TRIAL_ENEMY, ALLOCTYPE_NORMAL, \"x\") // Mod\n")
        check(mm.mod_actor_id(mm.TRIAL_ENEMY, d) == 0x42 and mm.mod_actor_id("En_Nothing", d) is None,
              "a mod actor's id from the patch")
    # An actor's colour filter (a blow's red flash)
    mem.write_u16(door + L["Actor.colorFilterParams"], L["COLORFILTER_COLORFLAG_RED"] | 0xFF)
    mem.write_u8(door + L["Actor.colorFilterTimer"], 7)
    check(g.color_filter(door) == (L["COLORFILTER_COLORFLAG_RED"] | 0xFF, 7), f"a colour filter ({g.color_filter(door)})")
    # An actor killed (no update) though still listed
    mem.write_u32(door + L["Actor.update"], 0x80812345)
    check(g.updating(door), "an actor with an update")
    mem.write_u32(door + L["Actor.update"], 0)
    check(not g.updating(door), "a killed actor (no update)")
    # The pad's word
    check(emulib.pad_value(0x8000 | 0x1000) == 0x90 and emulib.pad_value(0x0001) == 0x100, "the buttons' bytes")
    check(emulib.pad_value(0, 40, -40) == (40 << 16) | (0xD8 << 24), "the stick's bytes")
    # The stick a walk steers with: past the game's dead zone (7 off each axis) with enough left to move Link (a rel
    # magnitude of 20 or more), pointing where it was asked, in every direction (the first CI runs stopped Link 50
    # units short: the old floor, 26 raw, was 19 rel straight on and 16 on a diagonal, no speed at all)
    for deg in range(0, 360, 3):
        a = math.radians(deg)
        sx, sy = emulib.stick_toward(a, 28)
        rx, ry = int(round(sx)), int(round(sy))
        check(emulib.stick_rel(sx, sy) >= 28, f"stick_toward({deg}°, 28): rel {emulib.stick_rel(sx, sy):.1f}")
        off = (math.degrees(math.atan2(-rx, ry)) - deg + 180) % 360 - 180
        check(abs(off) < 3.0, f"stick_toward({deg}°): points {off:.1f}° off")
    check(emulib.stick_rel(26 * math.sin(math.pi / 4), 26 * math.cos(math.pi / 4)) < emulib.WALK_NONE_UNDER,
          "the old floor (26 raw on a diagonal) was under what moves Link")
    # The fill's registry (Game.foreign): its loaded byte and its present bits by id, over more than one word; and None
    # in a build without it
    mem = FakeMem()
    g = mm.Game(mem, FakeElf({"gModForeignPresent": (0x80130000, 8), "gModForeignLoaded": (0x80130008, 1)}, []))
    check(g.foreign() == {"loaded": False, "present": []}, f"the fill's registry before its marks are read ({g.foreign()})")
    mem.write_u8(0x80130008, 1)
    mem.write_u32(0x80130000, 0x80000005)
    mem.write_u32(0x80130004, 0x00000002)
    check(g.foreign() == {"loaded": True, "present": [0, 2, 31, 33]},
          f"the fill's registry: the pieces found filled, by id, over two words ({g.foreign()})")
    check(mm.Game(FakeMem(), FakeElf({}, [])).foreign() is None, "no fill's registry in a build without it")


def test_heaps():
    """A corrupt system heap fails the run (as the actors' heap's does), and no loop in it hangs the harness: a loop of
    free nodes was walked forever by heap_blocks (it counted only the blocks in use), from the frame callback, with
    the runner's lock held, so the watchdog waited on the lock too and no verdict ever came"""
    mem = FakeMem()
    play_main = 0x800A0000
    syms = {"malloc_arena": (0x80100000, 0x24), "sZeldaArena": (0x80100100, 0x24), "sFaultInstance": (0x80100200, 4),
            "gGameStateOverlayTable": (0x80120000, 7 * 0x30), "Play_Main": (play_main, 0x100)}
    elf = FakeElf(syms, [(play_main, 0x100, "Play_Main")])
    g = mm.Game(mem, elf)
    heap, zelda = syms["malloc_arena"][0], syms["sZeldaArena"][0]
    for arena, head in ((heap, 0x80200000), (zelda, 0x80600000)):
        mem.write_u8(arena + L["Arena.isInit"], 1)
        mem.write_u32(arena + L["Arena.head"], head)
    # The system heap: the play state's block, then two free nodes; the actors' heap: one free node
    node(mem, 0x80200000, 0x20000, False, 0x80220010)
    node(mem, 0x80220010, 0x100, True, 0x80220120)
    node(mem, 0x80220120, 0x100, True, 0)
    node(mem, 0x80600000, 0x1000, True, 0)
    mem.write_u32(0x80200000 + L["sizeof(ArenaNode)"] + L["GameState.main"], play_main)
    runner = route.Runner(FakeEmu(), g, [], "normal", Args())
    check(runner.sample_memory()["system_heap"]["free"] == 0x200, "the system heap measured")
    # A loop of free nodes: every walk ends, and the look at the heaps fails the run
    mem.write_u32(0x80220120 + L["ArenaNode.next"], 0x80220010)
    result = {}
    walker = threading.Thread(target=lambda: result.update(blocks=g.heap_blocks("malloc_arena"),
                                                            arena=g.arena("malloc_arena")), daemon=True)
    walker.start()
    walker.join(10)
    check(not walker.is_alive() and len(result.get("blocks", [])) == 1 and not result["arena"]["ok"] and
          result["arena"]["set_up"], f"a loop of free nodes: the walks end ({result.get('arena')})")
    g.state_addr = None  # (a game state looked for again, as after a change)
    check(g.state() == ("play", 0x80200000 + L["sizeof(ArenaNode)"]), "the game state found ahead of the loop")
    try:
        runner.sample_memory()
        check(False, "a loop in the system heap fails the run")
    except route.Fail as e:
        check(e.kind == "memory" and "system heap" in e.message and "loop" in e.message, f"the loop reported ({e})")
    # A node without its magic: the same
    mem.write_u32(0x80220120 + L["ArenaNode.next"], 0)
    mem.write_u16(0x80220010 + L["ArenaNode.magic"], 0)
    try:
        runner.sample_memory()
        check(False, "a bad magic in the system heap fails the run")
    except route.Fail as e:
        check(e.kind == "memory" and "system heap" in e.message and "bad magic" in e.message,
              f"the bad magic reported ({e})")
    # A system heap not set up yet is no failure
    mem.write_u16(0x80220010 + L["ArenaNode.magic"], 0x7373)
    mem.write_u8(heap + L["Arena.isInit"], 0)
    check("problem" not in runner.sample_memory()["system_heap"], "a heap not set up yet isn't a corrupt one")
    # The watchdog never waits forever on a frame callback stuck holding the lock: it ends the run itself
    runner.lock_wait = 0.2
    runner.lock.acquire()
    try:
        ended = runner.on_tick(None)
    finally:
        runner.lock.release()
    check(ended and runner.result == "error" and runner.failure["kind"] == "harness" and
          "stuck in its frame callback" in runner.failure["message"], f"a stuck frame callback ended ({runner.failure})")


def test_watchdog():
    """No frame for HANG_SECONDS: a hang while the game's own frame count stands still, and "no draw" while it goes on
    (the graph thread skipping its task on a display list overflow), told apart by two reads a quarter second apart"""
    class Counting:
        def __init__(self, step):
            self.n, self.step = 100, step

        def frames(self):
            self.n += self.step
            return self.n

        def fault(self):
            return None

        def state(self):
            return "play", 0x80200000

        def kind(self):
            return "play"

    for step, kind in ((0, "hang"), (3, "no draw")):
        fake = FakeEmu()
        fake.last_frame_time = 0.0
        runner = route.Runner(fake, Counting(step), [], "normal", Args())
        runner.frame = 50
        runner.describe = lambda: "(described)"
        check(runner.on_tick("hang") and runner.failure and runner.failure["kind"] == kind,
              f"no frame, the frame count going up by {step}: {kind} ({runner.failure})")
