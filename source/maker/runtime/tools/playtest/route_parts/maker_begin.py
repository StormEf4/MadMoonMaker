"""
How a project's game begins (maker/README.md, "How its game begins"; the project's "begin"), each played from the title
screen with a new file, as a player has it from the ROM they saved.

The route maker_begin, a game that begins in the project ("dungeon"; maker/test.sh's core-begin: the core sample with it,
its start as it is): the new file opens at the project's start, the game's own opening never entered; a thing touched
and a flag set in its second room are kept in the flash as Link goes on, with no save asked for; the console turned off
and on, the file is at the project's start again with both; the moon let fall, so is the new cycle; and an exit back
out, which Link came in by no door for, leads to the project's own door in Termina. The route maker_town, one that
begins in Clock Town ("town"; core-town): the new file opens in South Clock Town at the first day's dawn, past the
game's opening, with what Link has by then, the project's door there.

Part of tools/playtest/route.py (the runtime's copy only: maker/runtime/parts/core.py's ROUTE_PARTS, after maker.py),
not a module of its own: its names are route.py's globals.
"""

BEGIN_START = "maker: a new file opens at the project's start"
BEGIN_KEPT = "maker: what's done is kept in the flash as Link goes on"
BEGIN_AGAIN = "maker: off and on again, the file has it, at the project's start"
BEGIN_MOON = "maker: the moon falls, and the new cycle begins at the project's start"
BEGIN_OUT = "maker: the way back out leads to the project's own door in Termina"
BEGIN_TOWN = "maker: a new file opens in Clock Town, past the game's opening"

BEGIN_FRAMES = 1200      # From the file select to Link in the project's room: one scene's load
BEGIN_KEEP_FRAMES = 900  # Until his progress is written, once he's free (the runtime's: every 100 of the game's at most)
BEGIN_WRITE_FRAMES = 60  # The write to the flash over, once it's begun
BEGIN_NIGHT_FRAMES = 2400  # The last midnight's cutscene in Clock Town, Link back from it, and the last dawn
BEGIN_MOON_FRAMES = 9000  # The moon's fall and the new cycle's first scene: the game's cutscenes, played out


def begin_arrive(r, label, frames, ignore=()):
    """Waits until Link's in the project's start, free, and checks him there; a scene of the game's entered on the way is
    an error, but for `ignore`'s kind (a set of them, or None: any, each box said in them pressed away)"""
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    start = project["start"]
    want, scene = maker_scene_id(r, start["scene"]), ctx.scenes[start["scene"]]
    room, (sx, sy, sz), _ = maker_spawn(scene, start.get("spawn", 0))
    seen = []

    def look():
        if g.kind() == "play" and (not seen or seen[-1] != g.scene()):
            seen.append(g.scene())
        return in_play(g, want) and g.room() == room and g.transition() == (0, L["TRANS_MODE_OFF"])

    what = f"{label}: Link in the project's first room (scene 0x{want:02X}, room {room})"
    if ignore is None:
        end = r.frame + frames
        while not look() and r.frame < end:
            if g.kind() == "play" and g.text_box():
                yield from r.press("A")
            else:
                yield from r.idle(5)
    yield from r.wait(look, frames, what, kind="place", seen=r.describe)
    r.note(f"{label}: scenes entered", [hexs(s) for s in seen])
    if ignore is not None and [s for s in seen if s not in (want, *ignore)]:
        raise Fail("place", f"{label}: the game went through {[hexs(s) for s in seen]} before the project's start")
    yield from r.settle(600, f"{label}: Link free")
    lx, ly, lz = g.link_pos()
    if math.hypot(lx - sx, lz - sz) > MAKER_SPAWN_NEAR or abs(ly - sy) > MAKER_FLOOR_NEAR:
        raise Fail("place", f"{label}: Link is at ({lx:.0f}, {ly:.0f}, {lz:.0f}), not by the start ({sx}, {sy}, {sz})")
    morning = maker_value(r, "CLOCK_TIME(8, 0)")
    got = {"day": g.day(), "time": g.time(), "form": g.player_form(), "health": g.health(),
           "fileNum": mm.s32(g.m.u32(g.save_base() + L["SaveContext.fileNum"]))}
    r.note(f"{label}: the file", got)
    if (got["day"], got["form"], got["fileNum"]) != (1, L["PLAYER_FORM_HUMAN"], 0) or \
            not morning <= got["time"] < morning + 0x1000 or got["health"] < 0x30:
        raise Fail("place", f"{label}: not the first day's morning, a human Link of three hearts in file 1: {got}")


def begin_done(r):
    """(the rupees Link has, the core's pad's flag set)"""
    project, manifest, _, ctx = maker_setup(r)
    pad = next(p for room in project["scenes"][0]["rooms"] for p in room.get("put") or () if p.get("touch") == "flag")
    n = ctx.flags[pad["flag"]]
    return r.g.rupees(), r.g.flag(f"MOD_PLACE_FLAG_MAKER_KEEP_{n:02}")


def step_begin_start(r):
    yield from begin_arrive(r, "a new file", BEGIN_FRAMES)
    if begin_done(r) != (0, False):
        raise Fail("place", f"the new file has something done already: {begin_done(r)}")
    r.checkpoint("the project's start")


def step_begin_kept(r):
    g = r.g
    save = g.save_base() + maker_value(r, "offsetof(SaveContext, save.saveInfo.checksum)")
    yield from step_maker_core_rooms(r)
    yield from step_maker_core_touch(r)
    yield from step_maker_core_flag(r)
    r.begin_done = begin_done(r)
    # Kept: the save's checksum made (the runtime's, as it writes the file) with this done, and written since
    was = g.m.u16(save)
    yield from r.wait(lambda: g.m.u16(save) != was, BEGIN_KEEP_FRAMES, "Link's progress kept", kind="place",
                      seen=r.describe)
    at = g.frames()
    yield from r.wait(lambda: g.frames() - at >= BEGIN_WRITE_FRAMES, BEGIN_WRITE_FRAMES * 6, "the flash written")
    r.note("kept", dict(zip(("rupees", "the pad's flag"), r.begin_done)))


def step_begin_again(r):
    r.emu.power_cycle()
    yield from r.wait(lambda: r.g.kind() != "play", 600, "the console turned off and on", seen=r.describe)
    yield from step_boot(r)
    yield from step_title(r)
    yield from step_new_file(r)
    if not r.g.fs_occupied(0) and r.g.kind() == "file select":
        raise Fail("place", "file 1 isn't in the flash")
    yield from begin_arrive(r, "the file again", BEGIN_FRAMES)
    if begin_done(r) != r.begin_done:
        raise Fail("place", f"the file has {begin_done(r)}, not what was kept, {r.begin_done}")


def step_begin_moon(r):
    """The clock put on to the last evening (its actor turning the day to night as it passes), then to before the last
    dawn: past midnight, so the game shows the clock tower opening, in Clock Town, and brings Link back first"""
    g = r.g
    g.set_clock(3, 0xBF80)
    yield from r.wait(lambda: 0xC000 <= g.time() < 0xD000, 600, "the final night", seen=lambda: hexs(g.time()))
    yield from r.idle(20)
    g.set_clock(3, 0x3F80)
    yield from r.wait(lambda: g.day() == 4, BEGIN_NIGHT_FRAMES, "the moon falling",
                      seen=lambda: f"day {g.day()}, {hexs(g.time())}, {r.describe()}")
    yield from begin_arrive(r, "the new cycle", BEGIN_MOON_FRAMES, ignore=None)
    if begin_done(r) != r.begin_done:
        raise Fail("place", f"the new cycle has {begin_done(r)}, not what was kept, {r.begin_done}")


def step_begin_out(r):
    project = r._maker[0]
    r.maker_door_pos = next(p for p in project["places"] if p["what"] == "door")["pos"]
    yield from step_maker_core_rooms(r)
    yield from step_maker_core_exit(r)
    yield from step_maker_core_back(r)


def step_begin_town(r):
    g = r.g
    town = L["SCENE_CLOCKTOWER"]
    seen = []

    def look():
        if g.kind() == "play" and (not seen or seen[-1] != g.scene()):
            seen.append(g.scene())
        return in_play(g, town) and g.transition() == (0, L["TRANS_MODE_OFF"]) and g.day() == 1

    yield from r.wait(look, BEGIN_FRAMES * 2, "South Clock Town, the first day", kind="place", seen=r.describe)
    r.note("scenes entered", [hexs(s) for s in seen])
    if [s for s in seen if s != town]:
        raise Fail("place", f"the game went through {[hexs(s) for s in seen]} before South Clock Town")
    yield from r.settle(900, "Link free in South Clock Town")
    items = [g.item(maker_value(r, slot)) for slot in ("SLOT_OCARINA", "SLOT_MASK_DEKU")]
    want = [maker_value(r, "ITEM_OCARINA_OF_TIME"), maker_value(r, "ITEM_MASK_DEKU")]
    songs = [g.has_quest(maker_value(r, n)) for n in ("QUEST_SONG_TIME", "QUEST_SONG_HEALING")]
    r.note("the file", {"items": items, "songs": songs, "first cycle over": g.first_cycle(), "form": g.player_form()})
    if items != want or not all(songs) or not g.first_cycle() or g.player_form() != L["PLAYER_FORM_HUMAN"]:
        raise Fail("place", f"not a file past the game's opening: items {items} (not {want}), songs {songs}, first cycle "
                            f"{g.first_cycle()}, form {g.player_form()}")
    r.checkpoint("Clock Town")


ROUTES["maker_begin"] = START[:3] + [
    Step(BEGIN_START, step_begin_start, critical=True),
    Step(BEGIN_KEPT, step_begin_kept, critical=True),
    Step(BEGIN_AGAIN, step_begin_again, critical=True),
    Step(BEGIN_MOON, step_begin_moon, critical=True),
    Step(BEGIN_OUT, step_begin_out),
]
ROUTES["maker_town"] = START[:3] + [
    Step(BEGIN_TOWN, step_begin_town, critical=True),
    Step(MAKER_CORE_DOOR, step_maker_core_door, critical=True),
    Step(MAKER_CORE_SCENE, step_maker_core_scene),
]
