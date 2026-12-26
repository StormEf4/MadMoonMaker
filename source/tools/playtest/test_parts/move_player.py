"""
ModBoss_MovePlayer compiled on the host and played against Player's frame; the music, the game's texts, the PNG, the
scenes' loads and the place moments, the simulation --against real runs, and the screen's rect.

Part of tools/playtest/test_playtest.py, not a module of its own: test_playtest.py runs its parts in order (its _PARTS)
in its own namespace, so the names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# ModBoss_MovePlayer (src/code/z_mod_boss.c), compiled on the host from its own text and played against Player's frame
# as z_player.c has it: Actor_UpdateAll's prevPos <- world.pos (z_actor.c), Player_UpdateCommon's prevPos <- home.pos
# first, the wall check from prevPos to world.pos (stopped at the first wall on the way), home.pos <- world.pos last.
# The first boss's drag to the lower arena (BossFirst_DragToLower, from the crash) is the long move it was wrong for,
# and the play test's The lower arena step can't reach it (it puts Link down in the ring itself and starts the rise as
# after a game over), so this is what pins it: on the old code (no home.pos written) the same frames leave Link at the
# wall on the way

MOVE_PLAYER_STUBS = """
typedef signed short s16;
typedef int s32;
typedef unsigned int u32;
typedef float f32;
typedef struct { f32 x, y, z; } Vec3f;
typedef struct { s16 x, y, z; } Vec3s;
typedef struct { Vec3f pos; Vec3s rot; } PosRot;
typedef struct { Vec3s rot; } ActorShape;
typedef struct Actor { PosRot world; PosRot home; Vec3f prevPos; ActorShape shape; f32 speed; Vec3f velocity; } Actor;
typedef struct { Actor actor; u32 stateFlags1; Actor* rideActor; s16 yaw; s16 fallStartHeight; s32 fallDistance;
    f32 speedXZ; } Player;
typedef struct { Player* player; } PlayState;
#define GET_PLAYER(play) ((play)->player)
#define PLAYER_STATE1_800000 (1 << 23)
#define NULL ((void*)0)
"""

MOVE_PLAYER_FRAME = """
static Player sPlayer;
static PlayState sPlay = { &sPlayer };

void stand(f32 x, f32 z) { Vec3f p; p.x = x; p.y = 0.0f; p.z = z;
    sPlayer.actor.world.pos = sPlayer.actor.prevPos = sPlayer.actor.home.pos = p; }
void move(f32 x, f32 z) { Vec3f p; p.x = x; p.y = 0.0f; p.z = z; ModBoss_MovePlayer(&sPlay, &p, 0); }
/* A game frame of Player's, a wall across the field at x = wall */
void frame(f32 wall) {
    Actor* a = &sPlayer.actor;
    a->prevPos = a->world.pos;     /* Actor_UpdateAll (z_actor.c) */
    a->prevPos = a->home.pos;      /* Player_UpdateCommon, first (z_player.c) */
    if ((a->prevPos.x - wall) * (a->world.pos.x - wall) < 0.0f) {
        f32 f = (wall - a->prevPos.x) / (a->world.pos.x - a->prevPos.x);
        a->world.pos.z = a->prevPos.z + (a->world.pos.z - a->prevPos.z) * f;
        a->world.pos.x = wall + ((a->prevPos.x < wall) ? -1.0f : 1.0f);
    }
    a->home.pos = a->world.pos;    /* Player_UpdateCommon, last (z_player.c) */
}
f32 x(void) { return sPlayer.actor.world.pos.x; }
f32 z(void) { return sPlayer.actor.world.pos.z; }
"""


def move_player_lib(d, name, body):
    import ctypes
    import subprocess
    d = Path(d)
    (d / f"{name}.c").write_text(MOVE_PLAYER_STUBS + body + MOVE_PLAYER_FRAME)
    subprocess.run(["gcc", "-shared", "-fPIC", "-O1", "-std=gnu89", "-Wall", "-Werror", "-o", str(d / f"{name}.so"),
                    str(d / f"{name}.c")], check=True)
    lib = ctypes.CDLL(str(d / f"{name}.so"))
    lib.stand.argtypes = lib.move.argtypes = [ctypes.c_float, ctypes.c_float]
    lib.frame.argtypes = [ctypes.c_float]
    lib.x.restype = lib.z.restype = ctypes.c_float
    return lib


def drag(lib, wall):
    """Link at the crash site, a frame of his; the drag (the first boss's update, after Player's); then his next
    frames: where he ends"""
    lib.stand(-2000.0, 300.0)
    lib.frame(wall)
    lib.move(1108.0, 1450.0)
    for _ in range(3):
        lib.frame(wall)
    return lib.x(), lib.z()


def test_music():
    """The main music: mm.Game's reader on a RAM of its own (AudioSeq_GetActiveSeqId's id, the player and its
    channels), and music ids by their names"""
    mem = FakeMem()
    ctx, active = 0x80200000, 0x80280000
    g = mm.Game(mem, FakeElf({"gAudioCtx": (ctx, 0x8000), "gActiveSeqs": (active, 5 * L["sizeof(ActiveSequence)"])},
                             []))
    player = ctx + L["AudioContext.seqPlayers"]
    mem.write_u16(active + L["ActiveSequence.seqId"], L["NA_BGM_BOSS"])
    mem.write_u8(player, mm.SEQ_ENABLED)
    mem.write_u8(player + L["SequencePlayer.seqId"], L["NA_BGM_BOSS"])
    mem.write_u16(player + L["SequencePlayer.tempo"], 4800)
    for i, (inst, wave, font, loaded) in enumerate(((0x80500000, 0, 3, True), (0, 0x81, 4, False), (0, 0, 3, True))):
        channel = 0x80300000 + i * 0x100
        mem.write_u32(player + L["SequencePlayer.channels"] + 4 * i, channel)
        mem.write_u8(channel, mm.SEQ_ENABLED)
        mem.write_u32(channel + L["SequenceChannel.instrument"], inst)
        mem.write_u16(channel + L["SequenceChannel.instOrWave"], wave)
        mem.write_u8(channel + L["SequenceChannel.fontId"], font)
        mem.write_u8(ctx + L["AudioContext.fontLoadStatus"] + font, L["LOAD_STATUS_PERMANENT"] if loaded else 0)
    music = g.main_music()
    check(music == {"id": L["NA_BGM_BOSS"], "seq": L["NA_BGM_BOSS"], "enabled": True, "tempo": 4800,
                    "channels": 2, "fonts_loaded": 1} and not route.music_playing(music),
          f"the main music read, a channel with no instrument or wave not counted, one font not loaded ({music})")
    mem.write_u8(ctx + L["AudioContext.fontLoadStatus"] + 4, L["LOAD_STATUS_COMPLETE"])
    check(route.music_playing(g.main_music()), "the main music playing once every channel's font is loaded")
    # A sequence waiting on its fonts is the one its SEQCMD asked for (AudioSeq_GetActiveSeqId)
    mem.write_u8(active + L["ActiveSequence.isWaitingForFonts"], 1)
    mem.write_u32(active + L["ActiveSequence.startAsyncSeqCmd"], 0x10000000 | L["NA_BGM_MINI_BOSS"])
    check(g.main_music_id() == L["NA_BGM_MINI_BOSS"], f"the id waited on fonts for read ({g.main_music_id():X})")
    check(mm.music_name(L["NA_BGM_MINI_BOSS"]) == "NA_BGM_MINI_BOSS" and mm.music_name(0x7E) == "0x7E",
          "music ids named")


def test_move_player():
    source = (mm.MOD / "src/code/z_mod_boss.c").read_text()
    m = re.search(r"^void ModBoss_MovePlayer\(PlayState\* play, Vec3f\* pos, s16 yaw\) \{\n.*?^\}\n", source,
                  re.M | re.S)
    check(m is not None, "ModBoss_MovePlayer read from z_mod_boss.c")
    if m is None:
        return
    body = m.group(0)
    player = mm.MOD / "decomp/src/overlays/actors/ovl_player_actor/z_player.c"
    if player.exists():
        # The frame modelled is Player's own: prevPos from home.pos first in his update, home.pos from world.pos last
        text = player.read_text()
        start = text.find("void Player_UpdateCommon(Player* this, PlayState* play, Input* input) {")
        end = text.find("\n}\n", start)
        common = text[start:end]
        first = common.find("Math_Vec3f_Copy(&this->actor.prevPos, &this->actor.home.pos);")
        last = common.find("Math_Vec3f_Copy(&this->actor.home.pos, &this->actor.world.pos);")
        check(start >= 0 and 0 <= first < last, "Player_UpdateCommon: prevPos <- home.pos, then home.pos <- world.pos")
    old = re.sub(r"\n\s*player->actor\.home\.pos = \*pos;", "", body)
    check(old != body, "ModBoss_MovePlayer writes home.pos (the drag's whole fix)")
    with tempfile.TemporaryDirectory() as d:
        new_lib, old_lib = move_player_lib(d, "now", body), move_player_lib(d, "old", old)
        for wall in (-500.0, 0.0, 800.0):
            x, z = drag(new_lib, wall)
            check(abs(x - 1108.0) < 0.5 and abs(z - 1450.0) < 0.5,
                  f"the drag to the lower arena across a wall at x {wall:.0f}: Link where it put him ({x:.0f}, {z:.0f})")
            x, z = drag(old_lib, wall)
            check(abs(x - wall) < 2.0, f"the old code (no home.pos) left at the wall at x {wall:.0f} ({x:.0f}, "
                                       f"{z:.0f}): this test fails it")
        # (The model's own check: with no wall between, the old code's got there too, so it's the wall that held him)
        x, z = drag(old_lib, 5000.0)
        check(abs(x - 1108.0) < 0.5, f"with no wall on the way, the old code's drag got there too ({x:.0f})")


def test_png():
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "x.png"
        route.write_png(path, 4, 2, bytes(range(24)))
        data = path.read_bytes()
        check(data[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", data[16:24]) == (4, 2), "a PNG written")


def test_scene_loads():
    """tools/mod_memory.py --scenes' rules: the half-day bits (every day 0x2AA, every night 0x155) and the room buffer
    (Room_SetupFirstRoom: the largest room, or the largest pair a transition actor joins), on a two-room scene of its
    own"""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import mod_memory  # noqa: PLC0415

    days = [mod_memory.half_day_bit(d, False) for d in (1, 2, 3)]
    nights = [mod_memory.half_day_bit(d, True) for d in (1, 2, 3)]
    check(all(b & 0x2AA and not b & 0x155 for b in days) and all(b & 0x155 and not b & 0x2AA for b in nights) and
          len(set(days + nights)) == 6 and all(b & 0x3FF for b in days + nights),
          f"the half-days' bits: days {days} in 0x2AA, nights {nights} in 0x155")
    check([label for label, _, _ in mod_memory.HALF_DAYS] == ["day 1", "night 1", "day 2", "night 2", "day 3",
                                                              "night 3"], "the six half-days in the clock's order")
    rooms = [0x9000, 0x6000]
    check(mod_memory.room_buffer(rooms, []) == 0x9000, "the room buffer with no door: the largest room")
    check(mod_memory.room_buffer(rooms, [(0, 1)]) == 0xF000, "the room buffer with a door between: both rooms")
    check(mod_memory.room_buffer(rooms, [(1, 1), (-1, 0)]) == 0x9000,
          "the room buffer with a door in one room and one to none: the largest room")


def place_moments_missing(steps):
    """[(line number, scene, actor)] of the place lines that bring one of the mod's own actors into a scene of the
    game's (an ADD's actorId, a REPLACE's or a DROP's newId) with no memory moment in `steps` in that scene waiting for
    it"""
    sys.path.insert(0, str(mm.MOD / "tools"))
    import check_places  # noqa: PLC0415

    lines, errors = check_places.read_lines(mm.MOD)
    check(lines is not None and not errors, f"the place lines read ({errors})")
    mods = {p.name[len("ovl_"):].upper() for p in (mm.MOD / "src/overlays/actors").glob("ovl_*") if p.is_dir()}
    have = {(s.scene, a) for s in steps for a in s.actors}
    missing = []
    for number, line in lines or []:
        actor = {"MODPLACE_ADD": line["actorId"], "MODPLACE_REPLACE": line["newId"],
                 "MODPLACE_DROP": line["newId"]}.get(line["what"])
        scene = line["cond"]["sceneId"]
        if actor and actor[len("ACTOR_"):] in mods and not scene.startswith("SCENE_MOD_") and \
                (scene, actor) not in have:
            missing.append((number, scene, actor))
    return missing


def test_place_moments():
    """Every place line that brings one of the mod's own actors into a scene of the game's has a memory moment there
    that waits for it (route.MEMORY's step.scene and step.actors: memory_scenario's), and one taken out is caught"""
    missing = place_moments_missing(route.MEMORY)
    check(not missing, "a place line brings one of the mod's actors into a scene of the game's with no memory moment "
                       "there: " + "; ".join(f"src/code/z_mod_place.c:{n}: {actor} in {scene} (add a memory_scenario "
                                             f"row in tools/playtest/route.py's MEMORY for {scene} waiting for {actor}, "
                                             "giants_view for the Giants' view)" for n, scene, actor in missing))
    fewer = [s for s in route.MEMORY if s.name != "Laundry Pool, the Giants walking"]
    check([m[1:] for m in place_moments_missing(fewer)] == [("SCENE_ALLEY", "ACTOR_EN_MARCH")],
          f"a moment taken out is caught ({place_moments_missing(fewer)})")


# Notes the simulation doesn't model (memory: the heaps, the object space, the actors' count), left out of --against
AGAINST_SKIP_NOTES = ("largest block", "KB", "free", "actors")
AGAINST_FRAMES = (0.5, 2.0)  # A step's simulated frames outside this share of the real ones' range: a WARNING
AGAINST_NOTE_OFF = 0.10  # A numeric note this far off the real ones' range: a WARNING
AGAINST_FEW_FRAMES = 10  # Steps this short on both sides aren't compared


def numbers_of(value):
    """A note's numbers (a number, or a list of them), or None"""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return [float(value)]
    if isinstance(value, list) and value and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                 for v in value):
        return [float(v) for v in value]
    return None


def note_off(sim, reals):
    """How far a simulated note's numbers are off the real ones' range, at most, as a share of the real value (0 within
    it), or None if they can't be compared"""
    s = numbers_of(sim)
    rs = [numbers_of(r) for r in reals]
    if s is None or any(r is None or len(r) != len(s) for r in rs):
        return None
    worst = 0.0
    for i, v in enumerate(s):
        lo, hi = min(r[i] for r in rs), max(r[i] for r in rs)
        if v < lo:
            worst = max(worst, (lo - v) / max(abs(lo), 1.0))
        elif v > hi:
            worst = max(worst, (v - hi) / max(abs(hi), 1.0))
    return worst


def against(paths):
    """The simulation's route (the reports' route, their --only steps) beside real runs of it: each step's frames, and
    each note both have that differs (the memory's left out: AGAINST_SKIP_NOTES). A WARNING is a reason to look at the
    simulation's numbers, never a failure: always exit 0"""
    import json
    reports = []
    for path in paths:
        try:
            reports.append(json.loads(Path(path).read_text()))
        except (OSError, ValueError) as e:
            print(f"--against: {path} can't be read ({e})")
            return 0
    routes = {r.get("route") for r in reports}
    if len(routes) != 1 or next(iter(routes)) not in route.ROUTES:
        print(f"--against: the reports are of routes {sorted(map(str, routes))}, not one of {sorted(route.ROUTES)}")
        return 0
    name = next(iter(routes))
    only = {r.get("only") for r in reports}
    if len(only) != 1:
        print(f"--against: the reports ran different steps (--only {sorted(map(str, only))})")
        return 0
    only = next(iter(only))
    steps = route.select_steps(route.ROUTES[name], only) if only else None
    runner = simulate(name, name == "trial", steps=steps)
    seeds = [str((r.get("emulator") or {}).get("seed")) for r in reports]
    print(f"The simulation against {len(reports)} real run(s) of the {name} route (seeds {', '.join(seeds)})"
          + (f", only {only}" if only else "") + f": the simulation {runner.result}")
    real = {}
    for r in reports:
        for st in r.get("steps", []):
            real.setdefault(st["name"], []).append(st)
    warnings = 0
    print(f"{'step':60s} {'sim':>6s} {'real':>13s} {'ratio':>6s}")
    for st in runner.step_results:
        rs = [x for x in real.get(st["name"], []) if x["result"] == "pass"]
        if not rs:
            print(f"{st['name'][:60]:60s} {st['frames']:6d} {'(not passed)':>13s}")
            continue
        lo, hi = min(x["frames"] for x in rs), max(x["frames"] for x in rs)
        mid = sorted(x["frames"] for x in rs)[len(rs) // 2]
        ratio = st["frames"] / mid if mid else None
        span = f"{lo}" if lo == hi else f"{lo}-{hi}"
        print(f"{st['name'][:60]:60s} {st['frames']:6d} {span:>13s} " + (f"{ratio:6.2f}" if ratio else "     -"))
        if max(st["frames"], hi) >= AGAINST_FEW_FRAMES and \
                (st["frames"] < AGAINST_FRAMES[0] * lo or st["frames"] > AGAINST_FRAMES[1] * hi):
            warnings += 1
            print(f"WARNING: {st['name']}: simulated {st['frames']} frames, real {span}")
        sim_notes = st.get("notes") or {}
        for key, value in sim_notes.items():
            if any(word in key for word in AGAINST_SKIP_NOTES):
                continue
            reals = [x["notes"][key] for x in rs if key in (x.get("notes") or {})]
            if len(reals) != len(rs) or all(v == value for v in reals):
                continue
            shown = reals[0] if all(v == reals[0] for v in reals) else reals
            print(f"    note {key}: simulated {value}, real {shown}")
            off = note_off(value, reals)
            if off is not None and off > AGAINST_NOTE_OFF:
                warnings += 1
                print(f"WARNING: {st['name']}: note {key} {off:.0%} off the real")
    print(f"{warnings} warning(s): a reason to look at the simulation's numbers, never a failure")
    return 0


# A quest's notice's colour (z_mod_quest.c's ModHud_Hint)
NOTICE_COLOUR = (255, 230, 140)


def test_screen_rect():
    """Runner.screen_rect's numbers (route.rect_numbers) on a made-up picture, bottom row first as the rendered pass's:
    a warm block where the quest's notice is, at the window's own size and at twice it"""
    for scale in (1, 2):
        w, h = 320 * scale, 240 * scale
        rgb = bytearray(w * h * 3)
        x0, y0, rw, rh = route.L["MODQUEST_NOTICE_X"], route.L["MODQUEST_NOTICE_Y"], 128, 16
        for py in range(y0 * scale, (y0 + rh // 2) * scale):  # Its top half warm, in the N64's rows
            row = h - 1 - py
            for px in range(x0 * scale, (x0 + rw) * scale):
                rgb[3 * (row * w + px):3 * (row * w + px) + 3] = bytes(NOTICE_COLOUR)
        first, pixels = route.rect_numbers(w, h, bytes(rgb), x0, y0, rw, rh, NOTICE_COLOUR)
        check(first == {"lit": 0.5, "warm": 0.5, "changed": None},
              f"a region half lit in the notice's colour, at {scale}x ({first})")
        dark = bytes(w * h * 3)
        again, _ = route.rect_numbers(w, h, dark, x0, y0, rw, rh, NOTICE_COLOUR, pixels)
        check(again == {"lit": 0.0, "warm": 0.0, "changed": 0.5}, f"the notice gone: half its region changed ({again})")
        above, _ = route.rect_numbers(w, h, bytes(rgb), x0, y0 - rh, rw, rh, None)
        check(above["lit"] == 0.0 and above["warm"] is None, f"the region above it dark, its rows not flipped ({above})")
