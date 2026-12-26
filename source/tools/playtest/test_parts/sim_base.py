"""
The routes against a simulation: the audio's and the stuck sounds' tests, the emulator's stand-in, Player's maths, the
trial skeletons' fake animations, and the Trial Dungeon's half-days and halls.

Part of tools/playtest/test_playtest.py, not a module of its own: test_playtest.py runs its parts in order (its _PARTS)
in its own namespace, so the names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# The routes against a simulation


def test_audio():
    """mm.Game's reading of the audio heap and of a sound playing (6.8), on a RAM of the test's own"""
    mem = FakeMem()
    ctx, banks, sizes = 0x80300000, 0x80310000, 0x80310100
    elf = FakeElf({"gAudioCtx": (ctx, 0x8278), "gSfxBanks": (banks, 7 * 4), "sSfxBankSizes": (sizes, 7)}, [])
    g = mm.Game(mem, elf)
    pool = ctx + L["AudioContext.miscPool"]
    mem.write_u32(pool + L["AudioAllocPool.startAddr"], 0x80400000)
    mem.write_u32(pool + L["AudioAllocPool.curAddr"], 0x80400000 + 0x1000)
    mem.write_u32(pool + L["AudioAllocPool.size"], 0x1200)
    perm = ctx + L["AudioContext.permanentPool"]
    mem.write_u32(perm + L["AudioAllocPool.startAddr"], 0x80500000)
    mem.write_u32(perm + L["AudioAllocPool.curAddr"], 0x80500000 + 0x19800)
    mem.write_u32(perm + L["AudioAllocPool.size"], 0x19BD0)
    mem.write_u32(perm + L["AudioAllocPool.count"], 2)
    for i, (addr, size, kind, ident) in enumerate(((0x80500000, 0xC6A0, 0, 0), (0x805196A0, 0xF0, 1, mm.MOD_FONT))):
        entry = ctx + L["AudioContext.permanentEntries"] + i * L["sizeof(AudioCacheEntry)"]
        mem.write_u32(entry + L["AudioCacheEntry.addr"], addr)
        mem.write_u32(entry + L["AudioCacheEntry.size"], size)
        mem.write_u16(entry + L["AudioCacheEntry.tableType"], kind)
        mem.write_u16(entry + L["AudioCacheEntry.id"], ident)
    mem.write_u32(ctx + L["AudioContext.sampleDmaCount"], 85)
    mem.write_u32(ctx + L["AudioContext.numNotes"], 24)
    mem.write_u32(ctx + L["AudioContext.temporarySampleCache.pool.size"], 0xDC800)
    mem.write_u8(ctx + L["AudioContext.fontLoadStatus"] + mm.MOD_FONT, L["LOAD_STATUS_PERMANENT"])
    mem.write_u8(ctx + L["AudioContext.specId"], 5)
    a = g.audio()
    check(a["misc_free"] == 0x200 and a["permanent_free"] == 0x3D0 and a["sample_dmas"] == 85 and a["mod_font"] and
          a["spec"] == 5 and not a["resetting"], f"the audio heap read ({a})")
    mem.write_u8(ctx + L["AudioContext.resetStatus"], 1)
    check(g.audio()["resetting"], "the audio heap read as being reset")
    mem.write_u8(ctx + L["AudioContext.resetStatus"], 0)
    check(g.permanent_font(mm.MOD_FONT) == (0x805196A0, 0xF0), "the mod's soundfont found in the permanent pool")
    # The system bank (4): entry 2 plays 0x4860 on sequence 0's channel 11, its first layer at 0xC6C0 in it
    system, seq0, channel, layer = 0x80320000, 0x80500000, 0x80330000, 0x80340000
    mem.write_u32(banks + 4 * 4, system)
    mem.write_u8(sizes + 4, 8)
    entry = system + 2 * L["sizeof(SfxBankEntry)"]
    mem.write_u16(entry + L["SfxBankEntry.sfxId"], 0x4860)
    mem.write_u8(entry + L["SfxBankEntry.state"], 4)
    mem.write_u8(entry + L["SfxBankEntry.channelIndex"], 11)
    player = ctx + L["AudioContext.seqPlayers"] + L["SEQ_PLAYER_SFX"] * L["sizeof(SequencePlayer)"]
    mem.write_u32(player + L["SequencePlayer.seqData"], seq0)
    mem.write_u32(player + L["SequencePlayer.channels"] + 4 * 11, channel)
    mem.write_u32(channel + L["SequenceChannel.layers"], layer)
    mem.write_u32(layer + L["SequenceLayer.scriptState.pc"], seq0 + 0xC6C0)
    mem.write_u32(layer + L["SequenceLayer.instrument"], 0x805196A0 + 0x80)
    seen = g.sfx_playing(0x4860)
    check(seen == {"channel": 11, "pc": 0xC6C0, "instrument": 0x805196A0 + 0x80}, f"a sound playing read ({seen})")
    check(g.sfx_playing(0x4861) is None, "a sound not playing isn't")
    mem.write_u32(entry + L["SfxBankEntry.posX"], 0x80211EB4)
    entries = g.sfx_entries()
    check(entries == [(4, 2, 0x4860, 0x80211EB4, 11)], f"the sounds playing read ({entries})")
    check(g.sfx_entry_playing(4, 2) == 0x4860 and g.sfx_entry_playing(4, 3) is None, "an entry followed")
    test_stuck_sounds()
    # The ids of the mod's sounds, from its list: each bank's first after the game's, in its lines' order
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "src").mkdir()
        (Path(d) / "src/mod_sfx.def").write_text(TRIAL_SFX_DEF)
        ids = mm.mod_sfx(d)
    check(ids == {"NA_SE_MOD_TRIAL_CHIME": 0x4860, "NA_SE_MOD_TRIAL_GROWL": 0x3AE0, "NA_SE_MOD_TRIAL_TOO": 0x4861,
                  "NA_SE_MOD_GIGGLE": L["first mod sfx ENVIRONMENT"],
                  "NA_SE_MOD_STAR_TWINKLE": L["first mod sfx ITEM"]},
          f"the mod's sounds' ids ({ids})")


def test_stuck_sounds():
    """The stuck-sound watch (route.Runner.watch_stuck_sounds, follow_sounds) on a game of its own: a looping sound
    played once is found left on past STUCK_SOUND_FRAMES and fails its step; one refreshed with - SFX_FLAG, one that
    doesn't loop, and one broken off (played again) aren't"""
    names = mm.sfx_names()
    ids = {n: i for i, n in names.items()}
    sign, hammer = ids["NA_SE_EV_KYOJIN_SIGN"], ids["NA_SE_IT_HAMMER_SWING"]

    class G:
        elf = FakeElf({"gSfxBanks": (0x80310000, 28), "gSfxDefaultPos": (0x80211EB4, 12)}, [])
        playing = {}

        def kind(self):
            return "play"

        def scene(self):
            return 0x2D

        def sfx_entries(self):
            return [(k[0], k[1], v, 0x80211EB4, 0) for k, v in self.playing.items()]

        def sfx_entry_playing(self, bank, slot):
            return self.playing.get((bank, slot))

    class R:
        pass
    r = R()
    r.g, r.frame, r.sounds_on, r.sound_scene, r.sounds_left_on, r.fails, r.notes = G(), 0, {}, None, {}, [], {}
    r.place = lambda: "here"
    r.note = lambda k, v: r.notes.__setitem__(k, v)
    r.event = lambda text: None
    r.fail_later = r.fails.append
    r.g.playing = {(2, 1): sign, (2, 2): sign & ~L["SFX_FLAG_MASK"], (1, 1): hammer, (2, 3): sign}
    for frame in range(1, route.STUCK_SOUND_FRAMES + 3 * route.MEMORY_EVERY):
        r.frame = frame
        if frame == 100:
            del r.g.playing[(2, 3)]  # broken off (played again: SFX_STATE_QUEUED for a frame)
        if frame == 101:
            r.g.playing[(2, 3)] = sign
        route.Runner.follow_sounds(r)
        if frame % route.MEMORY_EVERY == 0:
            route.Runner.watch_stuck_sounds(r)
    check(list(r.sounds_left_on) == ["NA_SE_EV_KYOJIN_SIGN"] and r.sounds_left_on["NA_SE_EV_KYOJIN_SIGN"]["pos"] ==
          "gSfxDefaultPos", f"the looping sound played once found left on, and only it ({r.sounds_left_on})")
    check(len(r.fails) == 1 and r.fails[0].kind == "sound", f"a sound left on fails its step ({r.fails})")


# The trial's sound effects' lines (tools/kit.py trial's), and one more of the system bank's
TRIAL_SFX_DEF = ("DEFINE_MOD_SFX(SYSTEM, NA_SE_MOD_TRIAL_CHIME, 0x40, 0, 0, 0, 0)\n"
                 "DEFINE_MOD_SFX(ENEMY, NA_SE_MOD_TRIAL_GROWL, 0x30, 0, 0, 0, 0)\n"
                 "DEFINE_MOD_SFX(SYSTEM, NA_SE_MOD_TRIAL_TOO, 0x30, 0, 0, 0, 0)\n"
                 # (The flat blades' sounds the trial listens for: the bubble's giggle, the paddle's star)
                 "DEFINE_MOD_SFX(ENVIRONMENT, NA_SE_MOD_GIGGLE, 0x30, 0, 1, 0, 0)\n"
                 "DEFINE_MOD_SFX(ITEM, NA_SE_MOD_STAR_TWINKLE, 0x30, 0, 0, 0, 0)\n")


TRIAL_MOD_FLAGS = f"""
KEEP, CYCLE, KEEP_CRASH = "keep", "cycle", "keep+crash"


class Place:
    def __init__(self, name, bit, lifetime):
        self.name, self.bit, self.lifetime = name, bit, lifetime


PLACES = [Place("{mm.TRIAL_EVENT_DONE}", 65, CYCLE), Place("{mm.TRIAL_PERSON_GIVEN}", 66, CYCLE),
          Place("{mm.TRIAL_ENEMY_KILLED}", 67, CYCLE),
          Place("MOD_PLACE_FLAG_EN_TRIAL_SHOP_SOLD", 0, KEEP), Place("MOD_PLACE_FLAG_SONG_TRIAL_AIR", 1, KEEP),
          # (and the mod's own the trial's Song of Time keeps besides: routes.py's SONG_KEPT, phase 5's parts')
          Place("MOD_PLACE_FLAG_OBJ_TOT_BARRIER_DONE", 5, KEEP), Place("MOD_PLACE_FLAG_SONG_PRELUDE", 6, KEEP),
          # (phase 6's pull's: the pedestal drawn, the sword master's seen-it mark)
          Place("MOD_PLACE_FLAG_OBJ_MASTER_SWORD_DRAWN", 7, KEEP),
          Place("MOD_PLACE_FLAG_SWORDMASTER_BLADE_SEEN", 8, KEEP)]
"""


TRIAL_PLACE_NAMES = {mm.TRIAL_EVENT_DONE, mm.TRIAL_PERSON_GIVEN, mm.TRIAL_ENEMY_KILLED,
                     "MOD_PLACE_FLAG_EN_TRIAL_SHOP_SOLD", "MOD_PLACE_FLAG_SONG_TRIAL_AIR",
                     mm.TRIAL_JOURNAL_FLAG}  # (and the journal's pouch flag, which the route sets)


class FakeEmu:
    render = False

    def __init__(self):
        self.pad = (0, 0, 0)
        self.done = threading.Event()

    def set_pad(self, buttons=0, x=0, y=0):
        self.pad = (buttons, x, y)

    def pad_reads(self):
        return 0


def atan2s(y, x):
    """Math_Atan2S(y, x): the angle of (x, y), 0x10000 a turn"""
    return int(round(math.atan2(y, x) * 0x8000 / math.pi)) & 0xFFFF


def s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def binang_to(a, b):
    """The binary angle from point `a` to `b` (x, y, z) as the game's Math_Vec3f_Yaw has it: 0 along +z, 0x4000 along +x"""
    return s16(round(math.atan2(b[0] - a[0], b[2] - a[2]) * 0x8000 / math.pi))


def smooth_step_s(cur, target, scale, step, min_step):
    """Math_SmoothStepToS (z_lib.c): `cur` a step on toward `target`, a `scale`th of the way, at most `step`, at least
    `min_step` (landing on it)"""
    diff = s16(target - cur)
    if diff == 0:
        return s16(cur)
    move = int(diff / scale)
    move = max(-step, min(step, move))
    if abs(move) >= min_step:
        return s16(cur + move)
    if diff > 0:
        cur += min_step
        return s16(target) if s16(target - cur) <= 0 else s16(cur)
    cur -= min_step
    return s16(target) if s16(target - cur) >= 0 else s16(cur)


def fake_anim_table(skel, length, frame, count):
    """The simulation's stand-in for a trial skeleton's animation of `length` frames: its joint table (`count` entries,
    the root's place first) at `frame`, as the C write_fake_anims writes and tools/animread.py reads it back"""
    return [tuple(((skel * 7 + c * 13 + k * 5) * 97 + frame * (c + k + 1) * 11) % 4000 - 2000 for k in range(3))
            for c in range(count)]


def write_fake_anims(path, skel, lengths, count):
    """A trial skeleton's C as far as the play test reads it (tools/animread.py's parse_c): each animation its header,
    its joint indices (every channel animated: staticIndexMax 0) and its frame data, fake_anim_table's numbers"""
    out = []
    for a, n in enumerate(lengths):
        data = [0] * (count * 3 * n)
        for f in range(n):
            for c, joint in enumerate(fake_anim_table(skel, n, f, count)):
                for k, v in enumerate(joint):
                    data[(c * 3 + k) * n + f] = v
        name = f"sFake{skel}Anim{a}"
        out.append(f"s16 {name}FrameData[] = {{\n    " + ", ".join(str(v) for v in data) + ",\n};\n")
        out.append(f"JointIndex {name}JointIndices[] = {{\n" + "".join(
            f"    {{ {(c * 3) * n}, {(c * 3 + 1) * n}, {(c * 3 + 2) * n} }},\n" for c in range(count)) + "};\n")
        out.append(f"AnimationHeader {name} = {{ {{ {n} }}, {name}FrameData, {name}JointIndices, 0 }};\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(out))


def actor_coords(pos, yaw, at):
    """Actor_WorldToActorCoords: (across, up, ahead) of the point `at` from an actor at `pos` facing `yaw` (binang)"""
    s, c = math.sin(yaw * math.pi / 0x8000), math.cos(yaw * math.pi / 0x8000)
    rx, rz = at[0] - pos[0], at[2] - pos[2]
    return rx * c - rz * s, at[1] - pos[1], rx * s + rz * c


def from_actor_coords(pos, yaw, across, ahead):
    """(x, z) of a point `across` and `ahead` of an actor at `pos` facing `yaw` (the inverse of actor_coords)"""
    s, c = math.sin(yaw * math.pi / 0x8000), math.cos(yaw * math.pi / 0x8000)
    return pos[0] + across * c + ahead * s, pos[2] - across * s + ahead * c


# The half-days (HALFDAYBIT_*, include/z64actor.h: a bit each, day 0's dawn the highest) and the nights a door's or a
# hall's half-day index keeps it open on (D_801AED48, z_actor.c:2014: each holds days 0 and 4's, index 7 every night)
HALFDAYBIT_DAWNS, HALFDAYBIT_NIGHTS = 0x2AA, 0x155
D_801AED48 = [0x101 | (0x40 if i & 1 else 0) | (0x10 if i & 2 else 0) | (0x04 if i & 4 else 0) for i in range(8)]


def half_day_bit(day, night=False):
    """Actor_InitHalfDaysBit (z_actor.c:2499): the bit of the half-day it is"""
    return 0x200 >> (day * 2 + (1 if night else 0))


def half_day_open(half_days_bit, index):
    """En_Holl's and EnDoor's test (z_en_holl.c:152-156, z_en_door.c:513-520): each dawn read as the night after it"""
    return bool((((half_days_bit & HALFDAYBIT_DAWNS) >> 1) | (half_days_bit & HALFDAYBIT_NIGHTS)) & D_801AED48[index])


class SimDungeon:
    """The Trial Dungeon as the game runs it, from what the generator writes for it (scenekit on
    tools/trial/mod_trial_dungeon.py): each room's actor list (scenekit.room_actors) and its loading halls (the
    transition actor list's En_Holl entries of the default kind: their sides' rooms, place, facing and params). Its
    rooms are loaded and swapped as z_room.c does (Room_RequestNewRoom, Room_ProcessRoomRequest,
    Room_FinishRoomChange), the half-day kept as z_scene.c and z_actor.c keep it (a room's list command zeroes it,
    Scene_CommandActorList, z_scene.c:185-189; the pass over a list with an entry gives it back,
    Actor_SpawnSetupActors, z_actor.c:2557-2591), and each hall runs EnHoll_VisibleIdle (z_en_holl.c:146-217): killed
    when its half-day test fails, the room ahead loaded within 150 of its middle, the room behind current again past
    its middle, the change finished 150 beyond it"""

    BOTTOM, TOP, HALF_WIDTH = -50.0, 200.0, 150.0  # EN_HOLL_BOTTOM_DEFAULT, EN_HOLL_TOP_DEFAULT, _HALFWIDTH_DEFAULT
    REACH, LOADING = 200.0, 150.0  # sActivationPlaneDistance, sLoadingPlaneDistance

    def __init__(self, description=TRIAL_DUNGEON, empty_lists=()):
        scene = scenekit.load_description(description)
        self.lists = [scenekit.room_actors(scene, i) for i in range(len(scene.rooms))]
        for i in empty_lists:  # (a room's list as the generator wrote it before CI run 96: the dungeon's had none)
            self.lists[i] = []
        self.halls = [{"pos": d.pos, "yaw": (d.yaw * 0x10000 // 360) & 0xFFFF, "sides": d.rooms,
                       "index": d.params() & 7, "up": False} for d in scene.doors if d.kind == "hall"]
        self.spawn_room = scene.spawns[0].room
        self.cur = self.prev = -1
        self.status = 0
        self.half = half_day_bit(1)  # (Actor_InitContext's: the first day's dawn)
        self.setup = 0  # play->numSetupActors
        self.passed = set()  # Rooms whose list the game has passed over since they loaded (their actors up)

    def enter(self):
        """Play_Init: the spawn's room requested and run (Room_SetupFirstRoom, the busy loop), its halls spawned"""
        self.request(self.spawn_room)
        self.process()

    def request(self, room):
        """Room_RequestNewRoom (z_room.c:576): the room the current one at once, its file on its way"""
        if self.status != 0:
            return False
        self.prev, self.cur, self.status = self.cur, room, 1
        self.passed.discard(room)
        return True

    def process(self):
        """Room_ProcessRoomRequest (z_room.c:606): the room's header run (its list's command: the half-day zeroed),
        the halls touching it spawned"""
        if self.status != 1:
            return
        self.status = 0
        self.setup, self.half = len(self.lists[self.cur]), 0
        self.spawn_halls()

    def spawn_halls(self):
        """Actor_SpawnTransitionActors (z_actor.c:3614): each hall not up whose rooms are the current or the last"""
        for h in self.halls:
            if not h["up"] and any(r >= 0 and r in (self.cur, self.prev) for r in h["sides"]):
                h["up"] = True

    def finish(self):
        """Room_FinishRoomChange (z_room.c:655): the last room gone with its actors, the halls spawned again"""
        self.passed.discard(self.prev)
        self.prev = -1
        self.spawn_halls()

    def swap(self):
        """EnHoll_ChangeRooms (z_en_holl.c:138)"""
        self.cur, self.prev = self.prev, self.cur

    def actors_pass(self, half_day):
        """Actor_SpawnSetupActors at the top of Actor_UpdateAll: only for a list with an entry"""
        if self.setup > 0:
            self.half = half_day
            self.passed.add(self.cur)
            self.setup = -self.setup

    def halls_update(self, link):
        """Each hall's update, after Player's (its category's later): EnHoll_VisibleIdle"""
        for h in self.halls:
            if not h["up"]:
                continue
            if not half_day_open(self.half, h["index"]):
                h["up"] = False  # Actor_Kill (its Destroy gives its id back: the next spawn of halls brings it again)
                continue
            x, y, z = actor_coords(h["pos"], h["yaw"], link)
            side = 0 if z < 0 else 1  # EnHoll_SetPlayerSide: sides[0] on its -z
            if not (self.BOTTOM < y < self.TOP and abs(x) < self.HALF_WIDTH and abs(z) < self.REACH):
                continue
            if abs(z) > self.LOADING:
                if self.prev >= 0 and self.status == 0:
                    if self.prev == h["sides"][side]:
                        self.swap()
                    self.finish()
            elif self.prev < 0:
                self.request(h["sides"][side ^ 1])
            elif self.cur != h["sides"][side ^ 1]:
                self.swap()

    def up(self, room):
        """Whether a room's own actors are up: its list passed over and the room still loaded"""
        return room in self.passed and room in (self.cur, self.prev)

    def room_places(self, room):
        return [p for p in self.lists[room] if p.actor != "ACTOR_EN_TEST4"] if self.up(room) else []


def entry_kinds():
    """The kit's map of respawnFlag to how Link came in (z_mod_boss_spawn.c's ModBoss_EntryFrom), read from its C: each
    case's MODBOSS_ENTRY_* number, with -6's two (as from an owl: SOAR_ENTRANCE, else GAME_OVER), and the default's"""
    text = (mm.MOD / "src/code/z_mod_boss_spawn.c").read_text()
    body = re.search(r"static s32 ModBoss_EntryFrom\(s32 respawnFlag\) \{(.*?)\n\}", text, re.S).group(1)
    kinds, cases = {}, []
    for line in body.split("\n"):
        case = re.match(r"\s*case (-?\d+):", line)
        if case:
            cases.append(int(case.group(1)))
        elif re.match(r"\s*default:", line):
            cases.append("default")
        names = re.findall(r"MODBOSS_ENTRY_[A-Z_]+", line)
        if names and cases:
            for c in cases:
                kinds.setdefault(c, []).extend(L[n] for n in names)
            if "return" in line or ";" in line:
                cases = []
    return kinds


ENTRY_KINDS = None


def entry_from(flag, top):
    """ModBoss_EntryFrom: how Link came in by the respawnFlag the scene was begun with (and, for -6, the scene's own
    point: Soaring to a dungeon's entrance comes in as from an owl)"""
    global ENTRY_KINDS
    if ENTRY_KINDS is None:
        ENTRY_KINDS = entry_kinds()
    kinds = ENTRY_KINDS.get(flag, ENTRY_KINDS["default"])
    if len(kinds) == 2:
        owl = top is not None and (top["params"] >> 8) & 0xF == L["PLAYER_START_MODE_OWL"]
        return kinds[0] if owl else kinds[1]
    return kinds[0]
