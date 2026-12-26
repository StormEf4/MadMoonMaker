"""
The steps (each a generator over frames; r is the runner), from the start: the console logo, the title, the file
select's Options page, a new file, the prologue, South Clock Town, Tatl, the walk, the warps; and the pouch in the pause
menu.

Part of tools/playtest/route.py, not a module of its own: route.py runs its parts in order (its _PARTS) in its own
namespace, so the names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# The steps (each a generator over frames; r is the runner)


def camera_moved(a, b, scale):
    """Whether the active camera went from `a` to `b` (Game.camera's) by more than `scale` of a jump (CAMERA_JUMP,
    CAMERA_TILT)"""
    tilt = abs(((a["roll"] - b["roll"] + 0x8000) & 0xFFFF) - 0x8000)
    return (a["id"] != b["id"] or math.dist(a["eye"], b["eye"]) > CAMERA_JUMP * scale or
            math.dist(a["at"], b["at"]) > CAMERA_JUMP * scale or tilt > CAMERA_TILT * scale)


def in_play(g, scene=None):
    return g.kind() == "play" and g.player() is not None and (scene is None or g.scene() == scene)


def step_boot(r):
    """The game's first frames, and a game state of its own (the console logo)"""
    yield from r.wait(lambda: r.g.kind() is not None, 3600, "a game state of the game's own (the console logo)",
                      seen=r.describe)
    r.note("first state", r.g.kind())


def step_title(r):
    """Start, now and then, until the file select is the game state (the title screen takes Start, A or B)"""
    g = r.g
    for presses in range(600):
        if g.kind() == "file select":
            r.note("title presses", presses)
            return
        yield from r.press("START")
        for _ in range(8):
            if g.kind() == "file select":
                break
            yield
    raise Fail("timeout", f"the file select, after Start 600 times on the title screen ({r.describe()})")


# The title screen's Options page: the developer kit's row there (src/code/z_mod_dev.c: above the page's window, the
# page's cursor 2 after the game's Sound and Z-Targeting), and the first of its tools, whose bit its stick turns
def fs_stick(r, x=0, y=0):
    """One move of a file select menu's cursor: the stick past 30 for a few frames (FileSelect_Main moves on the first,
    then waits 10 before it repeats), then let go"""
    r.pad(x=x, y=y)
    for _ in range(4):
        yield
    r.pad()
    for _ in range(6):
        yield


def options_dev_row(r, tool):
    """The main menu's cursor up from file 1, round to Options (FileSelect_UpdateMainMenu), A, and on the page the stick
    up from Sound to the kit's row: the stick right there turns the tool it shows (the first) on or off, read in the
    game's own word for it, gModDev.on; looked at then; and the stick right again turns it back"""
    g = r.g
    fs = g.fs
    for _ in range(8):
        if fs("buttonIndex") == L["FS_BTN_MAIN_OPTIONS"]:
            break
        yield from fs_stick(r, y=60)
    if fs("buttonIndex") != L["FS_BTN_MAIN_OPTIONS"]:
        raise Fail("place", f"the main menu's cursor is on {fs('buttonIndex')}, not Options ({r.describe()})")
    yield from r.press_until("A", lambda: fs("configMode") != L["CM_MAIN_MENU"], "Options chosen", seen=r.describe)
    yield from r.wait(lambda: fs("configMode") == L["CM_OPTIONS_MENU"], 300, "the Options page", seen=r.describe)
    before = g.dev_tools()
    yield from fs_stick(r, y=60)
    yield from fs_stick(r, x=60)
    turned = g.dev_tools()
    r.note("the stick turned it", bool((turned ^ before) & tool))
    if not (turned ^ before) & tool:
        raise Fail("place", f"up from Sound and the stick right: the developer kit's row didn't turn its tool "
                            f"{'off' if before & tool else 'on'} (gModDev.on 0x{before:X} then 0x{turned:X}, "
                            f"{r.describe()})")
    # The page with it showing, its state pulsing (the rendered pass: its numbers, and the frame with --frames)
    for _ in range(30):
        yield
    shot = r.screen("the Options page: the developer kit's row")
    if shot is not None:
        r.note("the Options page", shot)
    yield from fs_stick(r, x=60)
    back = g.dev_tools()
    r.note("turned back", not (back ^ before) & tool)
    if (back ^ before) & tool:
        raise Fail("place", f"the stick right again didn't turn the developer kit's tool back (gModDev.on "
                            f"0x{back:X}, 0x{before:X} before)")


def options_back(r):
    """Out of the Options page (B: the game's options and the kit's kept in the flash) to the main menu, its cursor down
    round to file 1, as the new file's step wants it"""
    fs = r.g.fs
    for _ in range(900):
        cm = fs("configMode")
        if cm == L["CM_MAIN_MENU"]:
            break
        if cm == L["CM_OPTIONS_MENU"]:
            yield from r.press("B")
        else:
            yield
    for _ in range(8):
        if fs("configMode") != L["CM_MAIN_MENU"] or fs("buttonIndex") == L["FS_BTN_MAIN_FILE_1"]:
            break
        yield from fs_stick(r, y=-60)
    r.note("back on file 1", fs("configMode") == L["CM_MAIN_MENU"] and fs("buttonIndex") == L["FS_BTN_MAIN_FILE_1"])


def step_options_dev_kit(r):
    """The developer kit's row on the title screen's Options page (src/mod_dev.h), before the trial's file is made:
    Options chosen from the main menu, the page's cursor up from Sound to the kit's row (above the page's window), and
    the stick right there turns its first tool (one hit kills) on, as gModDev.on says; the page is looked at with it
    showing (a frame of it with --frames), the stick right again turns it off, and B keeps the options. Whatever
    happens on the way, the step leaves the main menu with its cursor on file 1 again, for the new file's step"""
    g = r.g
    fs = g.fs
    yield from r.wait(lambda: fs("menuMode") == L["FS_MENU_MODE_CONFIG"] and fs("configMode") == L["CM_MAIN_MENU"],
                      1200, "the file select's main menu", seen=r.describe)
    failed = None
    try:
        yield from options_dev_row(r, 1 << L["MOD_DEV_ONE_HIT_KILL"])
    except Fail as e:
        failed = e
    yield from options_back(r)
    if failed is not None:
        raise failed
    if fs("configMode") != L["CM_MAIN_MENU"] or fs("buttonIndex") != L["FS_BTN_MAIN_FILE_1"]:
        raise Fail("place", f"back from the Options page: config 0x{fs('configMode'):02X}, the cursor on "
                            f"{fs('buttonIndex')}, not the main menu's file 1 ({r.describe()})")


def step_new_file(r):
    """File 1, named and saved, then opened: each press waits on the file select's own menus"""
    g = r.g
    fs = g.fs
    yield from r.wait(lambda: fs("menuMode") == L["FS_MENU_MODE_CONFIG"] and fs("configMode") == L["CM_MAIN_MENU"],
                      1200, "the file select's main menu", seen=r.describe)
    if fs("buttonIndex") != 0:
        raise Fail("place", f"the file select's cursor is on {fs('buttonIndex')}, not file 1", seen=r.describe())
    r.note("file 1 was", "saved" if g.fs_occupied(0) else "empty")
    made = False
    if not g.fs_occupied(0):
        yield from r.press_until("A", lambda: fs("configMode") in (L["CM_ROTATE_TO_NAME_ENTRY"],
                                                                  L["CM_START_NAME_ENTRY"], L["CM_NAME_ENTRY"]),
                                 "file 1 chosen: the name entry", seen=r.describe)
        yield from r.wait(lambda: fs("configMode") == L["CM_NAME_ENTRY"], 600, "the name entry's keyboard",
                          seen=r.describe)
        yield from r.press_until("A", lambda: (fs("newFileNameCharCount") or 0) >= 1, "a letter of the name",
                                 seen=r.describe)
        yield from r.press_until("START", lambda: fs("kbdY") == 5 and fs("kbdX") == L["FS_KBD_BTN_END"],
                                 "the cursor on End (Start)", seen=r.describe)
        yield from r.press_until("A", lambda: fs("configMode") != L["CM_NAME_ENTRY"], "End: the file made",
                                 seen=r.describe)
        yield from r.wait(lambda: fs("configMode") == L["CM_MAIN_MENU"] and g.fs_occupied(0), 1800,
                          "the new file saved to Flash RAM, back at the main menu", seen=r.describe)
        r.note("file made")
        made = True
    yield from r.press_until("A", lambda: fs("menuMode") == L["FS_MENU_MODE_SELECT"], "file 1 opened",
                             seen=r.describe)
    yield from r.wait(lambda: fs("selectMode") == L["SM_CONFIRM_FILE"], 600, "the file's Yes / Quit",
                      seen=r.describe)
    if fs("confirmButtonIndex") != L["FS_BTN_CONFIRM_YES"]:
        raise Fail("place", f"the cursor is on {fs('confirmButtonIndex')}, not Yes ({r.describe()})")
    yield from r.press_until("A", lambda: g.kind() != "file select" or (fs("selectMode") or 0) >= L["SM_FADE_OUT"],
                             "Yes: the game starts", seen=r.describe)
    yield from r.wait(lambda: g.kind() == "play", 900, "the game (play) after the file select", seen=r.describe)
    r.note("game mode", g.game_mode())


def step_opening(r):
    """A new file's first load: the game's own opening (Link on Epona in the Lost Woods, a cutscene of the cutscene
    map's, SCENE_SPOT00), as the plain game has it: the kit changes nothing of a new file's start. The route doesn't
    play the opening through: the next step warps to South Clock Town"""
    g = r.g
    yield from r.wait(lambda: in_play(g), 900, "Link in the game's first scene", seen=r.describe)
    first = g.scene()
    r.note("first scene", hexs(first))
    if first != L["SCENE_SPOT00"]:
        raise Fail("place", f"a new file started in scene 0x{first:02X}, not the game's opening on the cutscene map "
                            f"(0x{L['SCENE_SPOT00']:02X})")
    r.checkpoint("the game's opening")
    # A few seconds of it, then on
    for _ in range(120):
        yield


def to_south_clock_town(r, why):
    """Into South Clock Town, by a warp if Link is somewhere else (an earlier step failed): noted"""
    g = r.g
    if in_play(g, L["SCENE_CLOCKTOWER"]):
        return
    yield from r.wait(lambda: in_play(g), 2400, f"Link in play ({why})", seen=r.describe)
    if not in_play(g, L["SCENE_CLOCKTOWER"]):
        r.note("warped in", why)
        yield from r.warp(mm.entrance(L["ENTR_SCENE_SOUTH_CLOCK_TOWN"]), L["SCENE_CLOCKTOWER"], "South Clock Town",
                          recovery=True)


MUSIC_START_FRAMES = 600  # Frames a scene's music has to start in once Link's in it


def music_playing(music):
    """The main music playing (mm.Game.main_music's): a sequence started, its player enabled, with channels that have
    an instrument or a wave and each one's font loaded. (The player's own sequence may be another than the one started:
    Clock Town's main sequence, NA_BGM_CLOCK_TOWN_MAIN_SEQUENCE, runs its day's on the player, as a run saw at noon)"""
    return (music["id"] != L["NA_BGM_DISABLED"] and music["enabled"] and music["channels"] > 0 and
            music["fonts_loaded"] == music["channels"])


def step_south_clock_town(r):
    """South Clock Town on the first day, by a warp from the opening"""
    g = r.g
    yield from to_south_clock_town(r, "the route skips the opening")
    yield from r.wait(lambda: in_play(g, L["SCENE_CLOCKTOWER"]) and g.transition() == (0, L["TRANS_MODE_OFF"]),
                      2400, "South Clock Town, the transition over", kind="place", seen=r.describe)
    r.note("day", g.day())
    # The main music's reader proven on every route: the town's own music playing, its channels' fonts loaded
    yield from r.wait(lambda: music_playing(g.main_music()), MUSIC_START_FRAMES,
                      "South Clock Town's own music playing (its player enabled, channels with their fonts loaded)",
                      kind="music", seen=lambda: g.main_music())
    music = g.main_music()
    r.note("music", {"id": mm.music_name(music["id"]), "channels": music["channels"], "tempo": music["tempo"]})
    r.checkpoint("South Clock Town")


def step_walk(r):
    """The stick reaches Link: a walk ahead and back to where he stood (where later steps start from), and how far"""
    g = r.g
    yield from r.settle(900, "Link free before the walk")
    x0, y0, z0 = g.link_pos()
    yaw = radians(g.yaw(g.player()))
    tx, tz = x0 + 160 * math.sin(yaw), z0 + 160 * math.cos(yaw)
    try:
        yield from r.walk_to(tx, tz, 30, 300, "a walk ahead")
    except Fail as e:
        r.note("walk stopped", e.message)
    x1, y1, z1 = g.link_pos()
    moved = math.hypot(x1 - x0, z1 - z0)
    r.note("moved", round(moved))
    if moved < 80:
        raise Fail("place", f"the stick moved Link only {moved:.0f} units (from ({x0:.0f}, {z0:.0f}) to "
                            f"({x1:.0f}, {z1:.0f}))")
    yield from r.walk_to(x0, z0, 25, 400, "the walk back")
    r.note("back", True)


def warp_step(label, entrance_scene, scene, skip=None):
    def run(r):
        yield from r.warp(mm.entrance(L[entrance_scene]), L[scene], label)
        yield from r.arrive(label)
    return Step(label, run, skip=skip)


# The pouch in the pause menu (2.5b): every line of src/mod_items.def turned through, its name and icon the ones the
# item registry read from the ROM (ModItem_LoadName, ModItem_Icon), and equipped to each C button
POUCH_MENU = "the pouch in the pause menu"
POUCH_STICK = 60  # A push of the stick past the pause menu's 30 (its stickAdjX), held a few frames and let go


def pause_idle(g):
    p = g.pause()
    return bool(p) and p["state"] == L["PAUSE_STATE_MAIN"] and p["main"] == L["PAUSE_MAIN_STATE_IDLE"]


def pouch_cursor_in(g):
    """The item page's cursor on the pouch's slot: on no special place, its slot a pouch item's (MOD_POUCH_SLOT_FIRST
    and up: the item page's slots stop at 23 and the mask page's at 47)"""
    p = g.pause()
    return (bool(p) and p["page"] == L["PAUSE_ITEM"] and p["special"] == 0 and
            p["slot"] >= L["MOD_POUCH_SLOT_FIRST"])


def pouch_textures(r, items):
    """{id: (name bytes, icon bytes)} of the pouch's lines, from the ELF's own copy of mod_item_static (the build's data,
    never the ROM's): a symbol it hasn't is the harness's failure"""
    out = {}
    for it in items:
        name = r.g.elf.symbol_bytes(it["name"], L["MOD_ITEM_NAME_TEX_SIZE"])
        icon = r.g.elf.symbol_bytes(it["icon"], L["ICON_ITEM_TEX_SIZE"])
        if name is None or icon is None:
            raise Fail("harness", f"{it['item']}'s textures ({it['name']}, {it['icon']}) aren't data in the ELF")
        out[it["id"]] = (name, icon)
    return out


def pouch_into_slot(r):
    """The stick pushed along the item page's grid until the cursor's on the pouch's slot: right through the grid's
    row into it, or left from the page's right arrow (where a page turned with Z leaves it)"""
    g = r.g
    start = r.frame
    for _ in range(40):
        if pouch_cursor_in(g):
            r.budget("the cursor onto the pouch's slot", r.frame - start, 300)
            return
        p = g.pause()
        r.pad(x=-POUCH_STICK if p["special"] == L["PAUSE_CURSOR_PAGE_RIGHT"] else POUCH_STICK)
        for _ in range(3):
            yield
        r.pad()
        for _ in range(4):
            yield
        if r.frame - start > 300:
            break
    p = g.pause()
    raise Fail("place", f"the cursor never on the pouch's slot (page {p['page']}, special {p['special']}, slot "
                        f"{p['slot']}, item 0x{p['item']:X})")


def pouch_shown(r, it, tex, what):
    """The pouch's slot showing `it`: the cursor's item and slot its line's, the name panel its name texture and one of
    the registry's icons its icon (within 30 frames)"""
    g = r.g
    name, icon = tex[it["id"]]

    def seen():
        p = g.pause()
        return (f"item 0x{p['item']:X} slot {p['slot']}, name {'right' if g.pause_name() == name else 'wrong'}, "
                f"icon {'cached' if icon in g.item_icon_cache() else 'not cached'}")
    yield from r.wait(lambda: g.pause()["item"] == it["id"] and g.pause()["slot"] == it["slot"] and
                      g.pause_name() == name and icon in g.item_icon_cache(), 30,
                      f"{what}: {it['item']} shown, its name and icon", kind="place", seen=seen)


@waits
def pouch_equip(r, button, btn, it, tex):
    """`button` on the pouch's slot showing `it`: the pause menu's equipping (PAUSE_MAIN_STATE_EQUIP_ITEM, then idle),
    the C button's item and slot its line's and the interface's icon for it its icon"""
    g = r.g
    yield from r.press_until(button, lambda: g.pause()["main"] == L["PAUSE_MAIN_STATE_EQUIP_ITEM"],
                             f"{it['item']} being equipped ({button})", tries=3, wait=20)
    start = r.frame
    yield from r.wait(lambda: pause_idle(g), 200, f"{it['item']} equipped to {button}", kind="place")
    r.note(f"{button}: equip frames", r.frame - start)
    yield from r.wait(lambda: g.c_item(btn) == (it["id"], it["slot"]) and g.c_icon(btn) == tex[it["id"]][1], 30,
                      f"{button}: {it['item']} and its icon", kind="place",
                      seen=lambda: f"{button} has {g.c_item(btn)}, its icon "
                                   f"{'right' if g.c_icon(btn) == tex[it['id']][1] else 'wrong'}")


# The item registry's icons' space (gModItemIcons, z_mod_item.c): a block of the actors' heap an icon, taken only while
# one of its icons is drawn (the pause menu's pouch and blade slots, the equip, a give, a shop's counter), given back
# by its row's frameInput two frames after the last draw, so once the pause menu's closed it's gone within a few
# frames. In the pause menu it's taken whenever it fits, the margin never asked (nothing else can load then), so the
# pouch's icon is drawn even at the route's tightest moment (pause_icons, from the memory route's STORM_COMPANION_NIGHT)
ICONS_GIVEN_BACK = "the item icons' space taken in the pause menu and given back after"
ICONS_BACK_FRAMES = 30  # Frames after the pause menu's closed the space has to be given back in
ICONS_IN_FRAMES = 60  # Frames on the pouch's slot its icon has to be drawn in (the registry's space taken)


@waits
def pause_icons(r, label, settle=400):
    """The pause menu opened on its item page with the cursor on the pouch's slot (an icon given first: the first
    line's flag set, put back as it was after, whatever came of it), its icon drawn there (the icons' space taken, item_icon_space, and the item's icon in it within
    ICONS_IN_FRAMES, failing as memory: an icon refused for room), the heap's largest block while it's up noted, then
    closed and the space given back within ICONS_BACK_FRAMES (failing as memory: held after the pause menu)"""
    g = r.g
    items = mm.mod_items(r.args.mod)
    had = g.flag(items[0]["flag"])
    try:
        g.set_flag(items[0]["flag"])
        yield from _pause_icons(r, label, items, settle)
    finally:
        r.pad()
        g.set_flag(items[0]["flag"], had)


def _pause_icons(r, label, items, settle):
    g = r.g
    tex = pouch_textures(r, items)
    by_id = {it["id"]: it for it in items}
    yield from r.settle(settle, f"Link free before the pause menu ({label})")
    yield from r.press_until("START", lambda: pause_idle(g), f"the pause menu up (START, {label})", tries=5, wait=140)
    yield from r.press_until("Z", lambda: pause_idle(g) and g.pause()["page"] == L["PAUSE_ITEM"],
                             f"the pause menu's item page (Z, {label})", tries=5, wait=40)
    yield from pouch_into_slot(r)
    it = by_id.get(g.pause()["item"])
    if it is None:
        raise Fail("place", f"{label}: the pouch's slot shows 0x{g.pause()['item']:X}, no line's item")
    icon = tex[it["id"]][1]
    start = r.frame
    yield from r.wait(lambda: g.item_icon_space() != 0 and icon in g.item_icon_cache(), ICONS_IN_FRAMES,
                      f"{label}: the icons' space taken in the pause menu, {it['item']}'s icon in it", kind="memory",
                      seen=lambda: f"space 0x{g.item_icon_space():08X}, icon "
                                   f"{'cached' if icon in g.item_icon_cache() else 'not cached'}")
    r.note(f"{label}: the pouch's icon drawn (frames)", r.frame - start)
    heap = g.arena("sZeldaArena")
    r.note(f"{label}: the largest free block with the icons' space taken (KB)", round(heap["largest"] / 1024, 1))
    yield from r.press_until("START", lambda: not g.paused(), f"the pause menu closed (START, {label})", tries=3,
                             wait=120)
    start = r.frame
    yield from r.wait(lambda: g.item_icon_space() == 0, ICONS_BACK_FRAMES,
                      f"{label}: the icons' space given back once the pause menu's closed", kind="memory",
                      seen=lambda: f"space 0x{g.item_icon_space():08X}")
    r.note(f"{label}: the icons' space given back (frames after closing)", r.frame - start)


def step_icons_given_back(r):
    """One of the mod's items given, the pause menu opened on the pouch's slot: its icon drawn from the registry's
    space, taken then, and the space given back once the pause menu's closed (pause_icons)"""
    yield from pause_icons(r, ICONS_GIVEN_BACK)


def step_pouch_menu(r):
    """Every pouch item given (its flag, by its registry name), the pause menu opened on its item page and the cursor
    onto the pouch's slot; A once per line and once more turns it through every line in the registry's order and back
    to the first (each line's item seen once, at its own slot, its name and icon the registry's: the bytes the game
    read from the built ROM against the ELF's), then one each equipped to C-Left, C-Down and C-Right, kept after the
    pause menu's closed. The pouch's flags and the C buttons put back as they were, whatever came of it"""
    g = r.g
    items = mm.mod_items(r.args.mod)
    tex = pouch_textures(r, items)
    buttons = (("CLEFT", L["EQUIP_SLOT_C_LEFT"]), ("CDOWN", L["EQUIP_SLOT_C_DOWN"]),
               ("CRIGHT", L["EQUIP_SLOT_C_RIGHT"]))
    owned = {it["flag"]: g.flag(it["flag"]) for it in items}
    cs = {btn: g.c_item(btn) for _, btn in buttons}
    by_id = {it["id"]: it for it in items}
    try:
        for it in items:
            g.set_flag(it["flag"])
        yield from r.settle(400, "Link free before the pause menu")
        yield from r.press_until("START", lambda: pause_idle(g), "the pause menu up (START)", tries=3, wait=140)
        yield from r.press_until("Z", lambda: pause_idle(g) and g.pause()["page"] == L["PAUSE_ITEM"],
                                 "the pause menu's item page (Z)", tries=5, wait=40)
        yield from pouch_into_slot(r)
        first = by_id.get(g.pause()["item"])
        if first is None:
            raise Fail("place", f"the pouch's slot shows 0x{g.pause()['item']:X}, no line's item")
        yield from pouch_shown(r, first, tex, "the pouch's slot")
        seen = [first["id"]]
        for i in range(len(items)):
            before = g.pause()["item"]
            yield from r.press("A")
            yield from r.wait(lambda: g.pause()["item"] != before, 30, f"A {i + 1}: the pouch's slot turned",
                              kind="place")
            it = by_id.get(g.pause()["item"])
            if it is None:
                raise Fail("place", f"A {i + 1}: the pouch's slot shows 0x{g.pause()['item']:X}, no line's item")
            yield from pouch_shown(r, it, tex, f"A {i + 1}")
            seen.append(it["id"])
        order = [it["id"] for it in items]
        k = order.index(first["id"])
        want = order[k:] + order[:k + 1]
        r.note("items turned", len(seen) - 1)
        r.note("names and icons matched", len(seen))
        if seen != want:
            raise Fail("place", "the pouch turned through " + ", ".join(f"0x{v:X}" for v in seen) +
                       ", not every line once in its order and back: " + ", ".join(f"0x{v:X}" for v in want))
        equipped = {}
        for n, (button, btn) in enumerate(buttons):
            if n:
                before = g.pause()["item"]
                yield from r.press("A")
                yield from r.wait(lambda: g.pause()["item"] != before, 30, f"the slot turned before {button}",
                                  kind="place")
            it = by_id[g.pause()["item"]]
            yield from pouch_shown(r, it, tex, f"before {button}")
            yield from pouch_equip(r, button, btn, it, tex)
            equipped[btn] = it
        r.note("equipped", {button: f"0x{equipped[btn]['id']:X}" for button, btn in buttons})
        yield from r.press_until("START", lambda: not g.paused(), "the pause menu closed (START)", tries=3, wait=120)
        yield from r.settle(200, "Link free after the pause menu")
        for button, btn in buttons:
            it = equipped[btn]
            if g.c_item(btn) != (it["id"], it["slot"]) or g.c_icon(btn) != tex[it["id"]][1]:
                raise Fail("place", f"{button} after the pause menu: {g.c_item(btn)}, not {it['item']} and its icon")
        heap = g.arena("sZeldaArena")
        if not heap["ok"]:
            raise Fail("memory", f"the actors' heap after the pause menu: {heap['why']}")
    finally:
        r.pad()
        for flag, was in owned.items():
            g.set_flag(flag, was)
        for btn, (item, slot) in cs.items():
            g.equip_c(btn, item, slot)
