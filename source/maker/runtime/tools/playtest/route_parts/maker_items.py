"""
The Zelda maker's items' play test (maker/README.md, "Items"): maker/projects/items.json's route, maker_items. Its
helpers are the core's (maker.py: maker_setup, maker_things, maker_open_door...), in route.py's one namespace.

Out of South Clock Town by the project's door (the key's door, a place that needs the key, not there yet), into its item
hall: a thing that hurts, then the berry's pickup held up over Link's head (its icon the pool's, its box the project's
message, the item his: the registry's pouch flag in the save), the pause menu's pouch showing it (its icon read from
the pool's blob table, its name drawn from its record in the game's font) and put on C-Left (the C button's icon the
pool's), used there (health up by its amount, and eaten: taken back, off the button); the key's pickup (a game icon,
the room key's: the pause menu's own copy of it), put on C-Down and used (its flag set: the lamp the flag shows lit);
four pickups in view at once, each its icon drawn (the registry's blocks), each taken; the fight's rules reading the
items' true flags and fight rule (the ability registry's asked lines: a minigame's rules put on by the harness refuse
what reaches far, the wand greyed and refused, the mask's answer its record's); then back out to the town, where the
door that needs the key now stands, and through it into the vault: the wand's shot and the charm's swing hurting a
chuchu, the fire rod lighting a torch, the mask making Link run faster, the gem (a once pickup) taken and used, a
chest of the project's (the berry in it: En_Maker_Item's chest kind) opened with A, the berry held up out of it and
his, its chest flag set; and the vault again without the gem, the chest standing open and empty (its chest flag, the
berry eaten meanwhile: there to get, and A at it gives nothing).

The harness puts the new items on C buttons itself (the pause menu's equipping is the berry's and the key's steps),
puts a minigame's rules on (gModBossGame) for the fight rule's step and takes them off after, tops up Link's health
in the vault (the chuchus) and lowers it for the berry from the chest to be eaten: each said in its step's notes.

Part of tools/playtest/route.py (the runtime's copy only: maker/runtime/apply.py puts it in _PARTS after maker.py).
"""

import struct as _struct

MAKER_ITEMS_TOUCH_FRAMES = 600
MAKER_ITEMS_BOX_FRAMES = 300  # Touched, the item's box (its hold-up: the raise, then the box)
MAKER_ITEMS_USE_FRAMES = 90
MAKER_ITEMS_REC_ICON = 4  # ModMakerItemRec: its icon's blob offset, its about's message, its name
MAKER_ITEMS_REC_ABOUT = 0xA
MAKER_ITEMS_REC_AMOUNT = 0xC
MAKER_ITEMS_REC_NAME = 0x14


def maker_item(r, ref):
    """{slot, id, rec, line, about, amount, name} of the project's item `ref` (its id or name): its record as makerkit
    wrote it, its line of src/mod_items.def (mm.mod_items: its pouch flag, its slot) and its numbers"""
    project, manifest, makerkit, ctx = maker_setup(r)
    slot = ctx.item_slot(ref, "the play test")
    size, rows = ctx.tables[manifest["values"]["MOD_MAKER_TABLE_ITEMS"]]
    rec = rows[slot]
    item = manifest["values"]["ITEM_MOD_MAKER_0"] + slot
    line = [it for it in mm.mod_items(r.args.mod) if it["id"] == item]
    if not line:
        raise Fail("harness", f"no line of src/mod_items.def has the item 0x{item:02X} (ITEM_MOD_MAKER_{slot})")
    name = rec[MAKER_ITEMS_REC_NAME:MAKER_ITEMS_REC_NAME + manifest["values"]["MOD_MAKER_ITEM_NAME_MAX"] + 1]
    return {"slot": slot, "id": item, "rec": rec, "line": line[0], "item": line[0]["item"],
            "about": _struct.unpack_from(">H", rec, MAKER_ITEMS_REC_ABOUT)[0],
            "amount": _struct.unpack_from(">h", rec, MAKER_ITEMS_REC_AMOUNT)[0],
            "name": name.split(b"\0")[0].decode("ascii")}


def maker_item_pool_icon(r, it):
    """The icon bytes the pool's blob table has for the item (its record's blob), or None for one of another kind"""
    project, manifest, makerkit, ctx = maker_setup(r)
    v = manifest["values"]
    if it["rec"][1] != v["MOD_MAKER_ITEM_ICON_BLOB"]:
        return None
    off = _struct.unpack_from(">I", it["rec"], MAKER_ITEMS_REC_ICON)[0]
    size, rows = ctx.tables[v["MOD_MAKER_TABLE_BLOBS"]]
    return b"".join(rows)[off:off + v["ICON_ITEM_TEX_SIZE"]]


def maker_item_name_tex(r, name):
    """The pause menu's name panel as the runtime draws a maker item's name (ModMakerItem_DrawName): the game's font
    read from the ROM's nes_font_static (where the ELF says it is) and its widths from the ELF, the same steps"""
    g = r.g
    from makerkit import rom as makerrom  # noqa: E402 (maker_setup put makerkit on the path)

    widths = _struct.unpack(">160f", g.elf.symbol_bytes("sNESFontWidths", 160 * 4))
    vrom = g.sym("_nes_font_staticSegmentRomStart")
    if not hasattr(r, "_maker_rom"):
        r._maker_rom = open(r.args.rom, "rb").read()
    rom = r._maker_rom
    rows = [row for row in makerrom.dma_rows(rom) if row[1] <= vrom < row[2] and row[4] == 0]
    if not rows:
        raise Fail("harness", "nes_font_static isn't an uncompressed file of the ROM")
    base = rows[0][3] + vrom - rows[0][1]
    most = maker_value(r, "MOD_MAKER_ITEM_NAME_WIDTH")
    out = bytearray(maker_value(r, "MOD_ITEM_NAME_TEX_SIZE"))
    width = sum(widths[ord(c) - 0x20] for c in name)
    pen = (most - width) / 2 if width < most else 0.0
    for c in name:
        x = int(pen)
        pen += widths[ord(c) - 0x20]
        if c == " ":
            continue
        if pen > most + 2:
            break
        glyph = rom[base + (ord(c) - 0x20) * 0x80:base + (ord(c) - 0x1F) * 0x80]
        for y in range(16):
            for px in range(16):
                if x + px >= most:
                    break
                v = (glyph[y * 8 + (px >> 1)] >> (0 if px & 1 else 4)) & 0xF
                if v < 4:
                    continue
                v = (v & 0xE) | 1
                at = y * (most // 2) + ((x + px) >> 1)
                if (x + px) & 1:
                    if v > (out[at] & 0xF):
                        out[at] = (out[at] & 0xF0) | v
                elif v > (out[at] >> 4):
                    out[at] = (out[at] & 0x0F) | (v << 4)
    return bytes(out)


def maker_item_pickup(r, it):
    """The pickup (En_Maker_Item) of the item in play, or None (a chest of it, the actor's chest kind, isn't one)"""
    actor = maker_setup(r)[1]["actors"]["ACTOR_EN_MAKER_ITEM"]
    chest = maker_value(r, "EN_MAKER_ITEM_CHEST")
    slot_mask = (1 << maker_value(r, "MOD_MAKER_ITEM_SLOT_BITS")) - 1
    for addr, actor_id, cat, params in r.g.actors():
        if params & chest:
            continue
        if actor_id == actor and (params & slot_mask) == it["slot"]:
            return addr
    return None


def maker_place_doors(r):
    """[(exit, address)] of the place lines' doors here: framed ACTOR_EN_DOOR whose home z rotation is a place exit's,
    plus one (the place module's ModPlace_Add spawns a door line's door so)"""
    g = r.g
    out = []
    for addr, actor_id, cat, params in g.actors(L["ACTORCAT_DOOR"]):
        if actor_id == L["ACTOR_EN_DOOR"] and (params & 0xFFFF) == L["ENDOOR_PARAMS_FRAMED(ENDOOR_FRAMED_FRAME)"] and \
                g.home_rot_z(addr) > L["MODPLACE_EXIT_FIRST"]:
            out.append((g.home_rot_z(addr) - 1, addr))
    return sorted(out)


def maker_items_icons_seen(r, it, icon):
    """What the item registry's two icons hold, against the item's icon and its line's stand-in"""
    g = r.g
    stand_in = g.elf.symbol_bytes(it["line"]["icon"], len(icon))
    out = []
    for i, held in enumerate(g.item_icon_cache()):
        out.append(f"icon {i}: " + ("the item's" if held == icon else "its stand-in" if held == stand_in else
                                    "zeros" if not any(held) else f"other ({held[:8].hex()}...)"))
    return f"the icons' space 0x{g.item_icon_space():08X}" + (": " + ", ".join(out) if out else "")


def maker_items_take(r, ref):
    """Link walked onto the item's pickup: given at the touch (the registry's pouch flag), held up over his head, its box
    the item's about message; the registry's icons hold `icon` (the pool's) while it's up, if one's given. Then the box
    closed, Link free, the pickup gone"""
    g = r.g
    it = maker_item(r, ref)
    actor = maker_item_pickup(r, it)
    if actor is None:
        raise Fail("place", f"the {ref}'s pickup (En_Maker_Item, params {it['slot']}) isn't in the room")
    if g.flag(it["line"]["flag"]):
        raise Fail("place", f"the {ref} ({it['item']}) is Link's before he took it")
    x, _, z = g.pos(actor)
    yield from r.walk_to(x, z, 6, 900, f"Link onto the {ref}", until=lambda: g.flag(it["line"]["flag"]))
    yield from r.wait(lambda: g.flag(it["line"]["flag"]), MAKER_ITEMS_TOUCH_FRAMES, f"the {ref} given at the touch",
                      kind="place", seen=r.describe)
    yield from r.wait(lambda: g.text_box() and g.text_id() == it["about"], MAKER_ITEMS_BOX_FRAMES,
                      f"the {ref} held up, its box (message 0x{it['about']:04X})", kind="place", seen=r.describe)
    held = g.link_held()
    r.note(f"maker items: the {ref} held up", f"Link's cutscene action {held}, its box 0x{it['about']:04X}")
    if not held:
        raise Fail("place", f"the {ref}'s box is up, but Link isn't held for its hold-up")
    icon = maker_item_pool_icon(r, it)
    if icon is not None:
        yield from r.wait(lambda: icon in g.item_icon_cache(), 30, f"the {ref}'s icon over Link's head, the pool's",
                          kind="place", seen=lambda: maker_items_icons_seen(r, it, icon))
        r.note(f"maker items: the {ref}'s icon over Link's head", "the pool's blob")
    r.screen(f"maker items: the {ref} held up")
    yield from r.settle(600, f"Link free after the {ref}'s box")
    if maker_item_pickup(r, it) is not None:
        raise Fail("place", f"the {ref}'s pickup is still there once it's given")
    return it


def maker_items_pouch(r, it, icon, label):
    """The pause menu up on its item page, the cursor on the pouch's slot, showing `it`: its name the runtime's drawing
    of its record's, and `icon` (or, None, the pause menu's own copy of the game's icon it has) among the registry's
    icons. Returns (name bytes, icon bytes)"""
    g = r.g
    yield from r.settle(400, f"Link free before the pause menu ({label})")
    yield from r.press_until("START", lambda: pause_idle(g), f"the pause menu up (START, {label})", tries=5, wait=140)
    yield from r.press_until("Z", lambda: pause_idle(g) and g.pause()["page"] == L["PAUSE_ITEM"],
                             f"the pause menu's item page (Z, {label})", tries=5, wait=40)
    yield from pouch_into_slot(r)
    if icon is None:
        # The game's own icon of the item it names: the pause menu has its item archive in RAM (gItemIcons' segment
        # addresses are their places in it)
        game = it["rec"][2]
        seg = g.m.u32(g.play() + maker_value(r, "offsetof(PlayState, pauseCtx.iconItemSegment)"))
        place = _struct.unpack(">I", g.elf.symbol_bytes("gItemIcons", 4 * (game + 1))[4 * game:])[0] & 0xFFFFFF
        icon = g.m.read(seg + place, maker_value(r, "ICON_ITEM_TEX_SIZE"))
        r.note(f"maker items: {label}: the game's icon", f"item 0x{game:02X}, the pause menu's archive +0x{place:X}")
    name = maker_item_name_tex(r, it["name"])

    def seen():
        p = g.pause()
        return (f"item 0x{p['item']:X} slot {p['slot']}, name {'right' if g.pause_name() == name else 'wrong'}, "
                f"icon {'cached' if icon in g.item_icon_cache() else 'not cached'}")
    yield from r.wait(lambda: g.pause()["item"] == it["id"] and g.pause()["slot"] == it["line"]["slot"] and
                      g.pause_name() == name and icon in g.item_icon_cache(), 60,
                      f"{label}: the pouch shows {it['item']}, its name and icon from the project", kind="place",
                      seen=seen)
    r.screen(f"maker items: {label} in the pause menu")
    ink = sum(1 for b in name for n in (b >> 4, b & 0xF) if n & 1)
    r.note(f"maker items: {label}: its name", f"{it['name']!r}, {ink} pixels of the game's font")
    if not ink:
        raise Fail("place", f"{label}: the name panel the runtime drew for {it['name']!r} is empty")
    return name, icon


MAKER_ITEMS_DOOR = "maker items: the project's door in South Clock Town (not yet the key's)"
MAKER_ITEMS_SCENE = "maker items: the item hall"
MAKER_ITEMS_HURT = "maker items: a thing that hurts"
MAKER_ITEMS_BERRY = "maker items: the berry's pickup, held up, its icon the pool's"
MAKER_ITEMS_PAUSE = "maker items: the berry in the pause menu, its name and icon the project's, on C-Left"
MAKER_ITEMS_USE = "maker items: the berry used: health up, and it's eaten"
MAKER_ITEMS_KEY = "maker items: the key, a game icon, held up and put on C-Down"
MAKER_ITEMS_FLAG = "maker items: the key used: its flag set, the lamp lit"
MAKER_ITEMS_OUT = "maker items: back out, the key's door, into the vault"


def step_maker_items_door(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    yield from r.settle(900, "Link free in South Clock Town")
    key = maker_item(r, "key")
    r.note("maker items: the key's pouch flag", f"{key['line']['flag']}: "
                                                 f"{'set' if g.flag(key['line']['flag']) else 'clear'}")
    for it in mm.mod_items(r.args.mod):
        if g.flag(it["flag"]):
            r.note(f"maker items: Link has {it['item']} already", it["flag"])
    doors = maker_place_doors(r)
    r.note("maker items: place doors here", ", ".join(f"exit {e}" for e, _ in doors))
    first = L["MODPLACE_EXIT_FIRST"]
    if [e for e, _ in doors] != [first]:
        raise Fail("place", f"South Clock Town has the place doors {[e for e, _ in doors]}, not only the first "
                            f"({first}): the key's (its second) needs the key, which Link hasn't")
    r.maker_door_pos = g.pos(doors[0][1])
    yield from maker_open_door(r, doors[0][1], maker_scene_id(r, project["scenes"][0]["name"]), "the project's door")


def step_maker_items_hurt(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    scene = ctx.scenes[project["scenes"][0]["name"]]
    puts = scene.rooms[g.room()].desc.get("put") or []
    hurt = [p for p in puts if p.get("kind") == "thing" and p.get("touch") == "hurt"][0]
    thing = [t for t in maker_things(r) if math.hypot(g.pos(t[0])[0] - hurt["pos"][0],
                                                      g.pos(t[0])[2] - hurt["pos"][2]) < 5]
    if not thing:
        raise Fail("place", "the thing that hurts isn't at its spot")
    actor = thing[0][0]
    before = g.health()
    touches = lambda: g.m.u32(actor + maker_value(r, "offsetof(EnMakerThing, touches)"))
    yield from r.walk_to(hurt["pos"][0], hurt["pos"][2], 10, 900, "Link onto the thing that hurts",
                         until=lambda: touches() > 0)
    yield from r.wait(lambda: g.health() <= before - hurt["amount"], 60, "Link hurt", kind="place",
                      seen=lambda: f"health {g.health()}")
    r.note("maker items: health", f"{before} -> {g.health()}")
    # Off it again, toward the berry, so it hurts him no more
    berry = [p for p in puts if p.get("kind") == "item"][0]
    yield from r.walk_to(berry["pos"][0], berry["pos"][2] + 80, 20, 600, "Link off the thing that hurts")


def step_maker_items_berry(r):
    r.maker_berry = yield from maker_items_take(r, "berry")
    r.note("maker items: the berry", f"{r.maker_berry['item']}, Link's (its pouch flag)")


def step_maker_items_pause(r):
    g = r.g
    it = r.maker_berry
    icon = maker_item_pool_icon(r, it)
    name, icon = yield from maker_items_pouch(r, it, icon, "the berry")
    yield from pouch_equip(r, "CLEFT", L["EQUIP_SLOT_C_LEFT"], {"id": it["id"], "slot": it["line"]["slot"],
                                                               "item": it["item"]}, {it["id"]: (name, icon)})
    yield from r.press_until("START", lambda: not g.paused(), "the pause menu closed (START)", tries=3, wait=120)
    yield from r.settle(300, "Link free after the pause menu")
    r.screen("maker items: the berry on C-Left")
    if g.c_item(L["EQUIP_SLOT_C_LEFT"])[0] != it["id"] or g.c_icon(L["EQUIP_SLOT_C_LEFT"]) != icon:
        raise Fail("place", "C-Left lost the berry or its icon once the pause menu closed")


def step_maker_items_use(r):
    g = r.g
    it = r.maker_berry
    before, most = g.health(), g.health_capacity()
    want = min(before + it["amount"], most)
    if before >= most:
        raise Fail("harness", f"Link's health is full ({before}): the berry would be refused")
    yield from r.press_until("CLEFT", lambda: g.health() >= want, "the berry used from C-Left (health up)",
                             tries=3, wait=MAKER_ITEMS_USE_FRAMES)
    r.note("maker items: health", f"{before} -> {g.health()} (the berry's {it['amount']})")
    if g.health() != want:
        raise Fail("place", f"the berry took health {before} -> {g.health()}, not {want}")
    yield from r.wait(lambda: not g.flag(it["line"]["flag"]) and g.c_item(L["EQUIP_SLOT_C_LEFT"])[0] == 0xFF, 30,
                      "the berry eaten: taken back, off C-Left", kind="place",
                      seen=lambda: f"owned {g.flag(it['line']['flag'])}, C-Left {g.c_item(L['EQUIP_SLOT_C_LEFT'])}")


def step_maker_items_key(r):
    g = r.g
    it = yield from maker_items_take(r, "key")
    r.maker_key = it
    name, icon = yield from maker_items_pouch(r, it, None, "the key")
    yield from pouch_equip(r, "CDOWN", L["EQUIP_SLOT_C_DOWN"], {"id": it["id"], "slot": it["line"]["slot"],
                                                               "item": it["item"]}, {it["id"]: (name, icon)})
    yield from r.press_until("START", lambda: not g.paused(), "the pause menu closed (START)", tries=3, wait=120)
    yield from r.settle(300, "Link free after the pause menu")


def step_maker_items_flag(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    it = r.maker_key
    flag = project["items"][it["slot"]]["flag"]
    puts = ctx.scenes[project["scenes"][0]["name"]].rooms[g.room()].desc.get("put") or []
    lamp = [p for p in puts if p.get("kind") == "thing" and p.get("need") == flag][0]

    def lamp_hidden():
        for t in maker_things(r):
            p = g.pos(t[0])
            if math.hypot(p[0] - lamp["pos"][0], p[2] - lamp["pos"][2]) < 5:
                return t[2]
        raise Fail("place", "the lamp isn't among the things")
    if not lamp_hidden():
        raise Fail("place", "the lamp is lit before the key's used")
    yield from r.press_until("CDOWN", lambda: not lamp_hidden(), "the key used from C-Down: the lamp lit", tries=3,
                             wait=MAKER_ITEMS_USE_FRAMES)
    r.note("maker items: the key's flag", flag)
    yield from r.idle(10)
    r.screen("maker items: the lamp lit")
    if not g.flag(it["line"]["flag"]):
        raise Fail("place", "the key (not consumed) went once used")


def step_maker_items_out(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    hall = ctx.scenes[project["scenes"][0]["name"]]
    x0, z0, x1, z1, n = hall.rooms[g.room()].exits[0]
    town = L["SCENE_CLOCKTOWER"] if "SCENE_CLOCKTOWER" in L else manifest["scenes"]["SCENE_CLOCKTOWER"]
    yield from r.walk_to((x0 + x1) / 2, (z0 + z1) / 2, 15, 900, "Link onto the way back",
                         until=lambda: g.transition()[0] != 0 or g.scene() != maker_scene_id(r, hall.name))
    yield from r.wait(lambda: in_play(g, town) and g.transition() == (0, L["TRANS_MODE_OFF"]), 1200,
                      "South Clock Town", kind="place", seen=r.describe)
    yield from r.settle(600, "Link free in South Clock Town")
    doors = maker_place_doors(r)
    r.note("maker items: place doors here with the key", ", ".join(f"exit {e}" for e, _ in doors))
    second = L["MODPLACE_EXIT_FIRST"] + 1
    if [e for e, _ in doors] != [second]:
        raise Fail("place", f"South Clock Town has the place doors {[e for e, _ in doors]}, not only the key's "
                            f"({second})")
    vault = project["scenes"][1]
    yield from maker_open_door(r, doors[0][1], maker_scene_id(r, vault["name"]), "the key's door")
    want = ctx.text.id(vault["title"])
    yield from r.wait(lambda: g.title_card() and g.text_id() == want, MAKER_TITLE_FRAMES,
                      f"the vault's title card (message 0x{want:04X})", kind="place", seen=r.describe)
    yield from r.settle(600, "Link free in the vault")
    r.screen("maker items: the vault")


MAKER_ITEMS_VIEW = "maker items: five pickups in view at once, each its icon drawn"
MAKER_ITEMS_TAKE = "maker items: the wand, the fire rod, the spin charm and the two masks taken"
MAKER_ITEMS_RULES = "maker items: the fight's rules read the items' true flags (the wand refused, the mask's rule)"
MAKER_ITEMS_SHOT = "maker items: the wand's shot hurts a chuchu"
MAKER_ITEMS_SWING = "maker items: the charm's swing hurts a chuchu"
MAKER_ITEMS_FIRE = "maker items: the fire rod lights a torch"
MAKER_ITEMS_MASK = "maker items: the mask worn, Link runs faster; off again"
MAKER_ITEMS_GEM = "maker items: the gem, a once pickup, taken and used"
MAKER_ITEMS_CHEST = "maker items: a chest of the project's berry opened, the berry given and held up"
MAKER_ITEMS_ONCE = "maker items: the vault again, the gem's pickup gone for good"
MAKER_ITEMS_CHEST_AGAIN = "maker items: the vault's chest again, open and empty, nothing given twice"
MAKER_ITEMS_HEALTH = 0x30  # The harness tops Link's health up to at least this in the vault (the chuchus)
MAKER_ITEMS_LOW = 0x10  # The harness lowers Link's health to this for the berry from the chest to be eaten
MAKER_ITEMS_CHEST_TRIES = 4
MAKER_ITEMS_CHEST_FRAMES = 200  # Opened, the item given (the kit's chest holds it up 62 frames into its opening)


def maker_items_equip(r, ref, btn):
    """The harness puts the item on C button `btn` (EQUIP_SLOT_C_*) of Link's own form, noted (the pause menu's own
    equipping is the berry's and the key's steps)"""
    it = maker_item(r, ref)
    r.g.equip_c(btn, it["id"], it["line"]["slot"])
    r.note(f"maker items: the harness puts the {ref} on a C button", f"button {btn}, item 0x{it['id']:02X}")
    return it


def maker_items_asked(r):
    """The ability registry's last asked line's answer (gModAbilityAsked): (kind, id, fight rule, flags)"""
    g = r.g
    base = g.sym("gModAbilityAsked")
    v = maker_setup(r)[1]["values"]
    return (g.m.u8(base), g.m.u8(base + 1), g.m.u8(base + v["offsetof(ModAbility, inFight)"]),
            g.m.u32(base + v["offsetof(ModAbility, flags)"]))


def maker_items_want_flags(r, it):
    """The flags an item's line should answer with: its use's (and a mask's power's)"""
    project = maker_setup(r)[0]
    v = maker_setup(r)[1]["values"]
    desc = project["items"][it["slot"]]
    use = desc.get("use", "none")
    want = {"heal": ["MOD_CAN_HEAL"], "magic": ["MOD_CAN_RESTORE_MAGIC"],
            "shot": ["MOD_CAN_DAMAGE", "MOD_CAN_REACH_FAR"], "fire": ["MOD_CAN_DAMAGE", "MOD_CAN_REACH_FAR", "MOD_CAN_BURN"],
            "swing": ["MOD_CAN_DAMAGE"], "mask": ["MOD_IS_MASK"]}.get(use, [])
    want += {"run": ["MOD_CAN_MOVE_FAR"], "jump": ["MOD_CAN_JUMP_HIGH"]}.get(desc.get("power"), [])
    flags = 0
    for f in want:
        flags |= v[f]
    return flags, v["MOD_FIGHT_" + desc.get("fight", "allowed").upper()]


def maker_items_shots(r):
    """The maker's shots out (En_Maker_Shot): [(address, strikes, the actor its last blow landed on)]"""
    g = r.g
    v = maker_setup(r)[1]["values"]
    out = []
    for addr, actor_id, cat, params in g.actors():
        if actor_id == v["ACTOR_EN_MAKER_SHOT"]:
            out.append((addr, g.m.u8(addr + v["offsetof(EnMakerShot, strikes)"]),
                        _struct.unpack(">h", g.m.read(addr + v["offsetof(EnMakerShot, struckId)"], 2))[0]))
    return out


def maker_items_enemies(r, name):
    """[(address, health)] of the game's actor `name` (an ACTOR_ name) here"""
    want = maker_setup(r)[1]["actors"][name]
    return [(addr, r.g.actor_health(addr)) for addr, actor_id, cat, params in r.g.actors() if actor_id == want]


def maker_items_topup(r):
    g = r.g
    if g.health() < MAKER_ITEMS_HEALTH:
        g.set_health(MAKER_ITEMS_HEALTH)
        r.note("maker items: the harness tops up Link's health", MAKER_ITEMS_HEALTH)


def maker_items_face(r, x, z, label):
    """Link turned to (x, z): a few steps at it until he faces it (his shape's yaw within about 7 degrees), still"""
    g = r.g

    def facing():
        lx, _, lz = g.link_pos()
        off = math.atan2(x - lx, z - lz) - g.yaw(g.player()) * math.pi / 0x8000
        return abs((off + math.pi) % (2 * math.pi) - math.pi) < 0.12
    if not facing():
        yield from r.walk_to(x, z, 30, 90, f"{label}: Link turned", until=facing)
    yield from r.idle(2)


def maker_items_strike(r, ref, btn, enemy, near, label):
    """Link turned to the nearest of `enemy` (an ACTOR_ name) from within `near`, the item fired from `btn` until a
    blow of its shots lands on one (the shot's struckId) and its health drops or it's gone"""
    g = r.g
    button = {L["EQUIP_SLOT_C_LEFT"]: "CLEFT", L["EQUIP_SLOT_C_DOWN"]: "CDOWN", L["EQUIP_SLOT_C_RIGHT"]: "CRIGHT"}[btn]
    v = maker_setup(r)[1]
    want = v["actors"][enemy]
    seen = {"strikes": 0, "id": -1}
    for attempt in range(12):  # (a chuchu hops out of the way of some)
        maker_items_topup(r)
        foes = maker_items_enemies(r, enemy)
        if not foes:
            raise Fail("place", f"{label}: no {enemy} here to strike")
        lx, _, lz = g.link_pos()
        addr, health = min(foes, key=lambda f: math.hypot(g.pos(f[0])[0] - lx, g.pos(f[0])[2] - lz))
        x, _, z = g.pos(addr)
        if math.hypot(x - lx, z - lz) > near:
            yield from r.walk_to(x, z, near * 0.8, 600, f"{label}: Link toward the {enemy}")
        # Turned to it
        x, _, z = g.pos(addr)
        yield from maker_items_face(r, x, z, f"{label}: the {enemy}")

        def landed():
            for _, strikes, struck in maker_items_shots(r):
                if strikes:
                    seen["strikes"], seen["id"] = strikes, struck
            gone = all(a != addr for a, _ in maker_items_enemies(r, enemy))
            return seen["strikes"] > 0 and (gone or g.actor_health(addr) < health)
        yield from r.press(button)
        for _ in range(60):
            if landed():
                r.note(f"{label}: struck", f"the {enemy}'s health {health} -> "
                       f"{'gone' if all(a != addr for a, _ in maker_items_enemies(r, enemy)) else g.actor_health(addr)}"
                       f", the shot's blow on actor 0x{seen['id'] & 0xFFFF:04X} (attempt {attempt + 1})")
                if seen["id"] != want:
                    raise Fail("place", f"{label}: the shot's blow landed on 0x{seen['id'] & 0xFFFF:04X}, not the {enemy}")
                return
            yield
    raise Fail("place", f"{label}: twelve presses and no blow of the {ref}'s landed on a {enemy} "
                        f"(strikes {seen['strikes']})")


def step_maker_items_view(r):
    g = r.g
    project = maker_setup(r)[0]
    refs = ["wand", "rod", "charm", "mask", "feather"]
    items = [maker_item(r, ref) for ref in refs]
    icons = [maker_item_pool_icon(r, it) for it in items]
    if any(i is None for i in icons) or len(set(icons)) != len(icons):
        raise Fail("harness", "the items' icons aren't each a picture of the pool's")
    for it in items:
        if maker_item_pickup(r, it) is None:
            raise Fail("place", f"the {it['item']}'s pickup isn't in the hall")
    yield from r.wait(lambda: all(icon in g.item_icon_cache() for icon in icons), 60,
                      "every one of the pickups' icons in the registry's blocks at once", kind="memory",
                      seen=lambda: f"{len(g.item_icon_blocks())} blocks, "
                                   f"{sum(1 for icon in icons if icon in g.item_icon_cache())} of the icons")
    heap = g.arena("sZeldaArena")
    r.note("maker items: pickups in view", f"{len(items)}, their icons in {len(g.item_icon_blocks())} blocks of the "
           f"registry's {L['MOD_ITEM_ICONS']} ({g.item_icon_space() // 1024} KB of the actors' heap)")
    r.note("maker items: the actors' heap with them drawn (KB)",
           f"free {round(heap['free'] / 1024, 1)}, largest {round(heap['largest'] / 1024, 1)}")
    r.screen("maker items: five pickups in view")


def step_maker_items_take(r):
    r.maker_new = {}
    for ref in ("wand", "rod", "charm", "mask", "feather"):
        r.maker_new[ref] = yield from maker_items_take(r, ref)


def step_maker_items_rules(r):
    g = r.g
    v = maker_setup(r)[1]["values"]
    game = g.sym("gModBossGame")
    size = v["offsetof(ModBossGameRules, refuse)"] + 4
    buttons = [L["EQUIP_SLOT_C_LEFT"], L["EQUIP_SLOT_C_DOWN"], L["EQUIP_SLOT_C_RIGHT"]]
    had = [g.c_item(b) for b in buttons]
    try:
        # Only C-Left holds one of the maker's: the interface asks each C button's line every frame, the last its
        # answer (gModAbilityAsked)
        for b in buttons[1:]:
            g.equip_c(b, 0xFF, 0xFF)
        r.note("maker items: the harness empties C-Down and C-Right", "only C-Left's line asked")
        wand = maker_items_equip(r, "wand", L["EQUIP_SLOT_C_LEFT"])
        # A minigame's rules on, the harness's: Link its owner (only compared), what reaches far refused
        g.m.write_u32(game, g.player())
        g.m.write_u16(game + v["offsetof(ModBossGameRules, ownerId)"], v["ACTOR_PLAYER"])
        g.m.write_u32(game + v["offsetof(ModBossGameRules, refuse)"], v["MOD_CAN_REACH_FAR"])
        r.note("maker items: the harness puts a minigame's rules on", "gModBossGame: refusing MOD_CAN_REACH_FAR")
        flags, fight = maker_items_want_flags(r, wand)
        yield from r.wait(lambda: maker_items_asked(r) == (v["MOD_ABILITY_ITEM"], wand["id"], fight, flags), 30,
                          "the wand's line asked: its use's flags, its fight rule", kind="place",
                          seen=lambda: f"gModAbilityAsked {maker_items_asked(r)}, want {(wand['id'], fight, flags)}")
        r.note("maker items: the wand's asked line", f"flags 0x{flags:X}, fight rule {fight}")
        yield from r.wait(lambda: g.button_status(L["EQUIP_SLOT_C_LEFT"]) == L["BUTTON_GREYED"], 30,
                          "the wand greyed on C-Left (it reaches far)", kind="place",
                          seen=lambda: f"C-Left's status {g.button_status(L['EQUIP_SLOT_C_LEFT'])}")
        yield from r.press("CLEFT")
        yield from r.idle(20)
        if maker_items_shots(r):
            raise Fail("place", "the wand fired while the rules refuse what reaches far")
        mask = maker_items_equip(r, "mask", L["EQUIP_SLOT_C_LEFT"])
        flags, fight = maker_items_want_flags(r, mask)
        yield from r.wait(lambda: maker_items_asked(r) == (v["MOD_ABILITY_ITEM"], mask["id"], fight, flags), 30,
                          "the mask's line asked: a mask, running far, its record's fight rule (refused)", kind="place",
                          seen=lambda: f"gModAbilityAsked {maker_items_asked(r)}, want {(mask['id'], fight, flags)}")
        r.note("maker items: the mask's asked line", f"flags 0x{flags:X}, fight rule {fight}")
        if g.button_status(L["EQUIP_SLOT_C_LEFT"]) == L["BUTTON_GREYED"]:
            raise Fail("place", "the mask greyed by rules that refuse only what reaches far")
    finally:
        for off in range(0, size, 4):
            g.m.write_u32(game + off, 0)
        for b, (item, slot) in zip(buttons, had):
            g.equip_c(b, item, slot)
    r.note("maker items: the harness takes the minigame's rules off", "gModBossGame cleared")
    yield from r.wait(lambda: g.button_status(L["EQUIP_SLOT_C_LEFT"]) != L["BUTTON_GREYED"], 30,
                      "C-Left enabled again with the rules off", kind="place")


def step_maker_items_shot(r):
    maker_items_equip(r, "wand", L["EQUIP_SLOT_C_LEFT"])
    yield from r.settle(300, "Link free in the vault")
    yield from maker_items_strike(r, "wand", L["EQUIP_SLOT_C_LEFT"], "ACTOR_EN_SLIME", 260, MAKER_ITEMS_SHOT)


def step_maker_items_swing(r):
    maker_items_equip(r, "charm", L["EQUIP_SLOT_C_RIGHT"])
    yield from maker_items_strike(r, "charm", L["EQUIP_SLOT_C_RIGHT"], "ACTOR_EN_SLIME", 70, MAKER_ITEMS_SWING)


def step_maker_items_fire(r):
    g = r.g
    project = maker_setup(r)[0]
    torch = [p for p in project["scenes"][1]["rooms"][0]["put"] if p.get("kind") == "torch"][0]
    maker_items_equip(r, "rod", L["EQUIP_SLOT_C_DOWN"])
    if g.switch_flag(torch["flag"]):
        raise Fail("place", "the torch's switch flag is set before it's lit")
    x, _, z = torch["pos"]
    yield from r.walk_to(x, z + 220, 15, 600, "Link before the torch")
    yield from maker_items_face(r, x, z, "the torch")
    maker_items_topup(r)
    yield from r.press_until("CDOWN", lambda: g.switch_flag(torch["flag"]), "the fire rod's shot lights the torch "
                             f"(its switch flag {torch['flag']})", tries=4, wait=90)
    r.note("maker items: the torch lit", f"switch flag {torch['flag']}")
    r.screen("maker items: the torch lit")


def step_maker_items_mask(r):
    g = r.g
    it = maker_items_equip(r, "mask", L["EQUIP_SLOT_C_LEFT"])
    maker_items_topup(r)

    def run(label, to):
        top = [0.0]

        def faster():
            top[0] = max(top[0], g.link_speed() or 0.0)
            return False
        yield from r.walk_to(to[0], to[1], 20, 400, label, until=faster)
        return top[0]
    yield from r.walk_to(-150, 0, 15, 600, "Link to the run's start")
    yield from r.settle(200, "Link free before the mask")
    bare = yield from run("a run without the mask", (150, 0))
    yield from r.press("CLEFT")
    yield from r.idle(10)
    worn = yield from run("a run with the mask on", (-150, 0))
    r.note("maker items: Link's top speed", f"{bare:.2f} bare, {worn:.2f} with the mask")
    if worn < bare * 1.3:
        raise Fail("place", f"the mask's run: his top speed {worn:.2f}, not past 1.3 times his own ({bare:.2f})")
    yield from r.press("CLEFT")
    yield from r.idle(10)
    again = yield from run("a run with the mask off again", (150, 0))
    r.note("maker items: Link's top speed with the mask off again", f"{again:.2f}")
    if again > bare * 1.15:
        raise Fail("place", f"the mask still runs him fast once it's off ({again:.2f})")


def step_maker_items_gem(r):
    g = r.g
    project = maker_setup(r)[0]
    flag = [p for p in project["scenes"][1]["rooms"][0]["put"] if p.get("item") == "gem"][0]["once"]
    maker_items_topup(r)
    it = yield from maker_items_take(r, "gem")
    kind, n = maker_setup(r)[3].flag(flag, "the play test")
    if not g.flag(f"MOD_PLACE_FLAG_MAKER_KEEP_{n:02}"):
        raise Fail("place", f"the gem's once flag ({flag}) isn't set once it's taken")
    maker_items_equip(r, "gem", L["EQUIP_SLOT_C_LEFT"])
    before = g.rupees()
    yield from r.press_until("CLEFT", lambda: g.rupees() > before, "the gem used from C-Left (rupees)", tries=3,
                             wait=MAKER_ITEMS_USE_FRAMES)
    yield from r.wait(lambda: not g.flag(it["line"]["flag"]), 60, "the gem eaten: there to get again", kind="place")
    r.note("maker items: the gem", f"rupees {before} -> {g.rupees()}, its once flag {flag} set, the gem not Link's")


def maker_items_chest_put(r):
    """The vault's chest as the project puts it"""
    project = maker_setup(r)[0]
    return [p for p in project["scenes"][1]["rooms"][0]["put"] if p.get("kind") == "chest"][0]


def maker_items_chest(r):
    """The chest of the project's item in play (En_Maker_Item's chest kind): {addr, phase, state, lid} (its phase, and
    its ModChestMod's state and lid, at the manifest's offsets; its lid's turn as 16 bits, as maker_items_lid_open's),
    or None"""
    g = r.g
    v = maker_setup(r)[1]
    for addr, actor_id, cat, params in g.actors():
        if actor_id == v["actors"]["ACTOR_EN_MAKER_ITEM"] and params & v["values"]["EN_MAKER_ITEM_CHEST"]:
            return {"addr": addr, "phase": g.m.u8(addr + v["values"]["offsetof(EnMakerItem, phase)"]),
                    "state": g.m.u8(addr + v["values"]["offsetof(EnMakerItem, chest.state)"]),
                    "lid": g.m.u16(addr + v["values"]["offsetof(EnMakerItem, chest.lid)"])}
    return None


def maker_items_lid_open(r):
    """MODCHEST_LID_OPEN, the kit's open lid's turn, as 16 bits (the manifest has it as a plain number)"""
    return maker_value(r, "MODCHEST_LID_OPEN") & 0xFFFF


def maker_items_chest_front(r, put, label):
    """Link walked up to the chest's front (its yaw the way its front faces: the kit's chest offers its A within 75 of
    it, in front), turned to it"""
    x, _, z = put["pos"]
    yaw = math.radians(put.get("yaw", 0))
    fx, fz = math.sin(yaw), math.cos(yaw)
    yield from r.walk_to(x + fx * 110, z + fz * 110, 10, 900, f"{label}: Link in front of the chest")
    yield from r.walk_to(x + fx * 50, z + fz * 50, 10, 400, f"{label}: Link up to the chest")
    yield from maker_items_face(r, x, z, f"{label}: the chest")


def step_maker_items_chest(r):
    g = r.g
    v = maker_setup(r)[1]["values"]
    put = maker_items_chest_put(r)
    it = maker_item(r, put["item"])
    chest = maker_items_chest(r)
    if chest is None:
        raise Fail("place", "the vault's chest (En_Maker_Item's chest kind) isn't in the room")
    if g.flag(it["line"]["flag"]):
        raise Fail("harness", f"the {put['item']} is Link's already: the chest would stand open and empty")
    if g.chest_flag(put["flag"]):
        raise Fail("place", f"the chest's flag {put['flag']} is set before it's opened")
    if (chest["phase"], chest["state"], chest["lid"]) != (v["EN_MAKER_ITEM_PHASE_THERE"], v["MODCHEST_SHUT"], 0):
        raise Fail("place", f"the chest isn't there and shut: {chest}")
    maker_items_topup(r)
    for attempt in range(MAKER_ITEMS_CHEST_TRIES):
        yield from maker_items_chest_front(r, put, MAKER_ITEMS_CHEST)
        yield from r.press("A")
        try:
            yield from r.wait(lambda: maker_items_chest(r)["state"] != v["MODCHEST_SHUT"], 30, "the chest opening (A)")
        except Fail:
            r.event(f"the chest not opened (try {attempt + 1}): {r.describe()}")
            continue
        break
    else:
        raise Fail("place", f"the chest didn't open in {MAKER_ITEMS_CHEST_TRIES} tries ({r.describe()})")
    r.note("maker items: the chest opened", f"try {attempt + 1}, Link's cutscene action {g.link_held()}")
    yield from r.wait(lambda: g.flag(it["line"]["flag"]), MAKER_ITEMS_CHEST_FRAMES,
                      f"the {put['item']} given from the chest", kind="place", seen=r.describe)
    yield from r.wait(lambda: g.text_box() and g.text_id() == it["about"], MAKER_ITEMS_BOX_FRAMES,
                      f"the {put['item']} held up, its box (message 0x{it['about']:04X})", kind="place",
                      seen=r.describe)
    if not g.link_held():
        raise Fail("place", f"the {put['item']}'s box is up, but Link isn't held for its hold-up")
    if not g.chest_flag(put["flag"]):
        raise Fail("place", f"the chest's flag {put['flag']} isn't set as its item is given")
    r.note("maker items: the chest's lid as the berry's held up",
           f"0x{maker_items_chest(r)['lid']:04X} (open: 0x{maker_items_lid_open(r):04X})")
    r.screen("maker items: the berry held up from the chest")
    yield from r.settle(600, "Link free after the chest's box")
    chest = maker_items_chest(r)
    if chest is None or (chest["state"], chest["lid"]) != (v["MODCHEST_EMPTY"], maker_items_lid_open(r)):
        raise Fail("place", f"the chest isn't open and empty once its item's given: {chest}")
    # Eaten again, so that only the chest's flag keeps it empty when Link comes back (the berry there to get again)
    maker_items_equip(r, put["item"], L["EQUIP_SLOT_C_LEFT"])
    g.set_health(MAKER_ITEMS_LOW)
    r.note("maker items: the harness lowers Link's health for the berry", MAKER_ITEMS_LOW)
    yield from r.press_until("CLEFT", lambda: not g.flag(it["line"]["flag"]), "the berry from the chest eaten "
                             "(C-Left)", tries=3, wait=MAKER_ITEMS_USE_FRAMES)
    maker_items_topup(r)
    r.note("maker items: the chest", f"opened, the {put['item']} given (its pouch flag) and held up with its box, "
                                     f"its chest flag {put['flag']} set, then eaten")


def step_maker_items_chest_again(r):
    g = r.g
    v = maker_setup(r)[1]["values"]
    put = maker_items_chest_put(r)
    it = maker_item(r, put["item"])
    if g.flag(it["line"]["flag"]):
        raise Fail("harness", f"the {put['item']} is Link's: the chest would stand empty without its flag")
    yield from r.wait(lambda: (maker_items_chest(r) or {}).get("phase") == v["EN_MAKER_ITEM_PHASE_THERE"], 60,
                      "the chest there again", kind="place", seen=lambda: f"{maker_items_chest(r)}")
    chest = maker_items_chest(r)
    if not g.chest_flag(put["flag"]):
        raise Fail("place", f"the chest's flag {put['flag']} wasn't kept through the town")
    if (chest["state"], chest["lid"]) != (v["MODCHEST_EMPTY"], maker_items_lid_open(r)):
        raise Fail("place", f"the chest isn't open and empty again: {chest}")
    yield from maker_items_chest_front(r, put, MAKER_ITEMS_CHEST_AGAIN)
    for _ in range(3):
        yield from r.press("A")
        for _ in range(40):
            if g.flag(it["line"]["flag"]) or g.link_held() or g.text_box():
                given = "given" if g.flag(it["line"]["flag"]) else "not given"
                raise Fail("place", f"A at the opened chest: the {put['item']} {given}, Link's cutscene action "
                                    f"{g.link_held()}, a box {'up' if g.text_box() else 'not up'}")
            yield
    r.note("maker items: the chest again", f"open and empty (its chest flag {put['flag']}, the {put['item']} not "
                                           "Link's), A at it three times: nothing")
    r.screen("maker items: the chest open and empty")


def step_maker_items_once(r):
    g = r.g
    project, manifest, makerkit, ctx = maker_setup(r)
    vault = ctx.scenes[project["scenes"][1]["name"]]
    x0, z0, x1, z1, n = vault.rooms[g.room()].exits[0]
    town = L["SCENE_CLOCKTOWER"] if "SCENE_CLOCKTOWER" in L else manifest["scenes"]["SCENE_CLOCKTOWER"]
    yield from r.walk_to((x0 + x1) / 2, (z0 + z1) / 2, 15, 900, "Link onto the vault's way back",
                         until=lambda: g.transition()[0] != 0 or g.scene() != maker_scene_id(r, vault.name))
    yield from r.wait(lambda: in_play(g, town) and g.transition() == (0, L["TRANS_MODE_OFF"]), 1200,
                      "South Clock Town", kind="place", seen=r.describe)
    yield from r.settle(600, "Link free in South Clock Town")
    doors = maker_place_doors(r)
    yield from maker_open_door(r, doors[0][1], maker_scene_id(r, vault.name), "the key's door again")
    yield from r.settle(600, "Link free in the vault again")
    gem = maker_item(r, "gem")
    if g.flag(gem["line"]["flag"]):
        raise Fail("harness", "the gem is Link's: its pickup would be gone without its once flag")
    yield from r.idle(30)
    if maker_item_pickup(r, gem) is not None:
        raise Fail("place", "the gem's pickup is there again: its once flag is set")
    r.note("maker items: the vault again", "the gem's pickup gone (its once flag), though the gem is there to get")
    r.screen("maker items: the vault without the gem")


ROUTES["maker_items"] = START[:5] + [
    Step(MAKER_ITEMS_DOOR, step_maker_items_door, critical=True),
    Step(MAKER_ITEMS_SCENE, step_maker_core_scene, critical=True),
    Step(MAKER_ITEMS_HURT, step_maker_items_hurt, critical=True),
    Step(MAKER_ITEMS_BERRY, step_maker_items_berry, critical=True),
    Step(MAKER_ITEMS_PAUSE, step_maker_items_pause, critical=True),
    Step(MAKER_ITEMS_USE, step_maker_items_use),
    Step(MAKER_ITEMS_KEY, step_maker_items_key, critical=True),
    Step(MAKER_ITEMS_FLAG, step_maker_items_flag),
    Step(MAKER_ITEMS_VIEW, step_maker_items_view),
    Step(MAKER_ITEMS_TAKE, step_maker_items_take, critical=True),
    Step(MAKER_ITEMS_RULES, step_maker_items_rules),
    Step(MAKER_ITEMS_OUT, step_maker_items_out, critical=True),
    Step(MAKER_ITEMS_SHOT, step_maker_items_shot),
    Step(MAKER_ITEMS_SWING, step_maker_items_swing),
    Step(MAKER_ITEMS_FIRE, step_maker_items_fire),
    Step(MAKER_ITEMS_MASK, step_maker_items_mask),
    Step(MAKER_ITEMS_GEM, step_maker_items_gem, critical=True),
    Step(MAKER_ITEMS_CHEST, step_maker_items_chest, critical=True),
    Step(MAKER_ITEMS_ONCE, step_maker_items_once),
    Step(MAKER_ITEMS_CHEST_AGAIN, step_maker_items_chest_again),
    Step(MAKER_MEMORY, step_maker_memory),
]
