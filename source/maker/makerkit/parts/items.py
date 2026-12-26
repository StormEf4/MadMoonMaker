"""
The items part (the runtime's maker items, maker/runtime/parts/items.py): the project's own pouch items, each one of the
runtime's slots (ITEM_MOD_MAKER_0 on, in the item registry), its name, icon and use a record of MOD_MAKER_TABLE_ITEMS
(ModMakerItemRec: slot n's is record n).

  "items": [{"id": "berry", "name": "Heart Berry", "about": "berry_got",
             "icon": ICON, "use": "heal", "amount": 32, "consumed": true}, ...]

- id: what the project calls it (the other parts, a place's "when"); its name by default;
- name: what the pause menu shows, ' ' to '~', drawn in the game's own font, at most 128 pixels wide (the name panel);
  it's also a message of the project's, "<id>: name", for the other parts' talks and shops;
- about: its box as it's held up, given (a message of the project's text by name, or the text itself);
- icon: one of the game's item icons by name ("ITEM_ROOM_KEY": its C button items and masks), or a picture of its own,
  32x32, made into the game's icon format (RGBA32) in the pool's blob table:
    {"rgba": "rrggbbaa..."} (8192 hex digits, row by row from the top left: what the app makes of a PNG),
    {"rgba": [[r, g, b, a], ...]} (1024 pixels; [r, g, b] is opaque) or a list of 4096 numbers,
    {"rows": ["..rr..", ...], "palette": {"r": [220, 40, 40], ...}} (32 rows of 32 characters, "." and " " clear);
  or one of Ocarina of Time's ("oot:boomerang": oot_icons.py), filled in from the player's own ROM of it; none: the runtime's stand-in;
- use: what its C button does: "none" (a key item, to have and show), "heal" (amount: health, 16 a heart), "magic"
  (amount: magic), "rupees" (amount: rupees), "flag" (sets "flag": a project flag's name, or {"switch": n}...),
  "shot" (a shot along the way Link faces: "damage" 1 to 16, default 1, "speed" 4 to 60 units a frame, default 20,
  "reach" 40 to 2000, how far it flies, default 600, and "color" [r, g, b], its streak's; it strikes what Link's
  blows strike, as an arrow), "fire" (the same, a fire shot: it lights torches and burns what fire burns), "swing"
  (shots out all round Link, "reach" from him, default 100: a blow round him, as a spin's), "throw" (out the way he
  faces and back to his hand, a boomerang's: it strikes both ways and brings back the drops it touches; the same
  numbers), "smash" (a heavy blow on the ground before him, a hammer's: it breaks what a bomb does; "damage", and
  "reach" how wide, default 80), "guard" (for "seconds", 1 to 60, default 10, nothing hurts him), "return" (its first
  press marks the spot he stands on, its next takes him back there from any room or scene, once), or "mask" (worn on
  his face as a mask, one at a time, until its button's pressed again: "power" "run" (faster on his feet), "jump" (A
  held jumps high), "safe_fall" (no fall damage), "hover" (a while on the air off a ledge or a jump's top) or "glide"
  (he falls slowly, unhurt)); refused when it would change nothing (full health, a full wallet,
  the flag set already) or can't be (three shots out, a mask of the game's on his face, another form);
- element: what a shot, a swing, a throw or a smash is made of ("fire": lights torches and burns; "ice": freezes;
  "light"; "stun": stuns, as a Deku Nut), "none" by default: what it does to whatever it strikes is that one's own;
- model, model_look: any of the games' models as what flies (a shot, a fire shot, a throw), or the hammer of a smash
  (makerkit/parts/models.py), in place of a streak of its colour; model_size: over its usual size, which is what suits
  what it does (a hammer about as tall as Link, what flies no wider than him);
- cost: the magic each use takes, 0 (none) to 96: refused without as much;
- fight: its fight rule, what a boss fight's rules say of it ("allowed", "limited": within the fight's budget, a heal
  or magic only, or "refused"; default allowed). Its line in the ability registry has its use's flags (a heal heals,
  a shot damages and reaches far, a fire shot burns, a mask is a mask and its power's: run, move far; jump, jump high),
  so a boss's rules (and a body's or a minigame's) see what it truly does; a boss can still change it for its fight;
- consumed: taken back once used (a potion); kept by default (a key). Its pickup is there again the next time its room
  is entered, as it's there to get again, unless it's a once pickup (below).

Link gets one from a room's {"kind": "item", "item": "berry", "pos": [x, y, z]} (En_Maker_Item: held up over his head,
its "about" its box; "once": a flag, set as it's taken, and it's never there again while it's set: a project flag
kept, gone for good; one of the cycle's, or {"switch": n} or {"collectible": n}, gone for the cycle), or from anything of another part's that gives it: such a part asks item_id(ctx, ref, where) (this
module's, whenever; or ctx.item_id(ref, where) once this part's prepare has run: from a part's put or finish) for the
game's id of the item a project names (its id or its name), and gives it with ModItem_Give before Link is let go, or
holds it up with the give kit (ModGive_Begin), its box ctx.item_text(ref) (the item's "about", 0 for none).
A place can need one: "when": {"item": "key"} (there only while Link has it) or {"not_item": "key"} (only while it's
there for him to get). Owning one is the item registry's saved state (its pouch flag), kept through the Song of Time.
"""

import math
import struct

from ..base import at, guard, need
from .. import oot_icons
from ..blobs import blob
from . import models

USES = ("none", "heal", "magic", "rupees", "flag", "shot", "fire", "swing", "mask", "throw", "smash", "guard", "return")
AMOUNT_USES = ("heal", "magic", "rupees")
SHOT_USES = ("shot", "fire", "swing", "throw", "smash")  # What strikes: a damage, a speed, a reach and a colour
ELEMENT_USES = ("shot", "swing", "throw", "smash")
ELEMENTS = ("none", "fire", "ice", "light", "stun")
MODEL_USES = ("shot", "fire", "throw", "smash")
POWERS = {"run": "MOD_MAKER_ITEM_POWER_RUN", "jump": "MOD_MAKER_ITEM_POWER_JUMP",
          "safe_fall": "MOD_MAKER_ITEM_POWER_FALL", "hover": "MOD_MAKER_ITEM_POWER_HOVER",
          "glide": "MOD_MAKER_ITEM_POWER_GLIDE"}
FIGHTS = ("allowed", "limited", "refused")
MODEL_SIZE = (1.0, 0.1, 8.0)  # What's thrown or swung, over its usual size: that, the least, the most
SMASH_TALL, FLIES_WIDE = 42.0, 40.0
# The models with a handle or a point: which way that goes in the model (a get-item model lies across its box), the way
# its edge or a hammer's head faces, its handle's end, its length (measured, in the world's units)
HELD = {
    "oot:gi_hammer/hammer": ((0.535, 0.654, -0.534), (0.457, -0.756, -0.469), (-5.3, -6.0, 5.3), 16.7),
    "oot:gi_longsword/sword_biggoron": ((0.579, 0.574, -0.579), (-0.406, 0.819, 0.406), (-6.2, -6.1, 6.2), 21.8),
    "gi_longsword/sword_bgs": ((0.579, 0.574, -0.579), (-0.406, 0.819, 0.406), (-6.2, -6.1, 6.2), 21.8),
    "gi_sword_3/sword_gilded": ((-0.499, 0.706, 0.502), (-0.552, -0.706, 0.443), (3.5, -5.7, -3.3), 16.6),
    "gi_sword_4/sword_great_fairy": ((-0.5, 0.707, 0.5), (0.5, 0.708, -0.5), (4.3, -6.1, -4.3), 18.3),
    "gi_sword_2/sword_razor": ((-0.504, 0.708, 0.495), (-0.46, -0.704, 0.541), (1.4, -4.2, -2.4), 13.7),
    "gi_stick/deku_stick": ((0.53, 0.561, -0.636), (0.108, 0.7, 0.706), (-5.1, -5.9, 6.3), 19.9),
    "oot:gi_stick/deku_stick": ((0.53, 0.561, -0.636), (0.108, 0.7, 0.706), (-5.1, -5.9, 6.3), 19.9),
    "gameplay_keep/gDekuStickDL": ((0.004, 1.0, -0.01), (-0.188, 0.01, 0.982), (-0.3, -1.0, 0.1), 85.0),
    "gameplay_keep/gKokiriSwordDL": ((1.0, 0.0, -0.002), (-0.001, 0.998, -0.069), (-5.7, 3.4, 0.4), 31.6),
    "gameplay_keep/gRazorSwordDL": ((1.0, -0.002, -0.006), (0.002, 0.999, -0.04), (-9.2, 3.5, 0.5), 37.7),
    "gi_arrow/arrows_small": ((0.565, 0.602, -0.565), (-0.707, 0.0, -0.707), (-4.6, -5.2, 4.6), 18.2),
    "oot:gi_arrow/arrows_5": ((0.565, 0.602, -0.565), (-0.707, 0.0, -0.707), (-4.6, -5.2, 4.6), 18.2),
}
FLAT = {"oot:gi_boomerang/boomerang": ((0.707, 0.0, 0.707), (0.0, 1.0, 0.0))}  # Thrown flat: its flat side, its point
COLORS = {"shot": [255, 250, 200], "fire": [255, 120, 30], "swing": [200, 230, 255], "throw": [255, 220, 120],
          "smash": [255, 230, 180]}
SPEED, REACH, SWING_REACH = 20, 600, 100
REACHES = {"swing": SWING_REACH, "throw": 400, "smash": 80}  # (the rest: REACH)
SECONDS, SECONDS_MOST, COST_MOST = 10, 60, 96
APP_CALLS = ("tables",)


def tables(S):
    """The editor's item view (web/editor/src/boss/items.js): the menus, each number's default and range (the
    runtime's), and the game's icons a project item can show (its C button items and masks)"""
    rt = S.manifest
    v = lambda name: rt.value(name)  # noqa: E731
    top = v("ITEM_MASK_GIANT")
    icons = sorted((k for k, n in rt.m.get("values", {}).items() if k.startswith("ITEM_") and isinstance(n, int) and
                    0 <= n <= top and not k.startswith("ITEM_MOD_")), key=lambda k: rt.value(k))
    return {"uses": list(USES), "amount_uses": list(AMOUNT_USES), "shot_uses": list(SHOT_USES),
            "powers": list(POWERS), "fights": list(FIGHTS), "colors": COLORS,
            "damage": [1, 1, v("MOD_MAKER_ITEM_DAMAGE_MAX")],
            "speed": [SPEED, v("MOD_MAKER_ITEM_SPEED_MIN"), v("MOD_MAKER_ITEM_SPEED_MAX")],
            "reach": [REACH, v("MOD_MAKER_ITEM_REACH_MIN"), v("MOD_MAKER_ITEM_REACH_MAX")], "swing_reach": SWING_REACH,
            "reaches": {use: REACHES.get(use, REACH) for use in SHOT_USES}, "elements": list(ELEMENTS),
            "element_uses": list(ELEMENT_USES), "model_uses": list(MODEL_USES), "seconds": [SECONDS, 1, SECONDS_MOST],
            "model_size": list(MODEL_SIZE), "cost": [0, 0, COST_MOST],
            "name_width": v("MOD_MAKER_ITEM_NAME_WIDTH"), "name_max": v("MOD_MAKER_ITEM_NAME_MAX"),
            "slots": v("MOD_MAKER_ITEM_SLOTS"), "icons": icons}


SIZE = 32  # An icon is 32x32
CLEAR = (".", " ")


def prepare(ctx):
    ctx.declare("MOD_MAKER_TABLE_ITEMS", "ModMakerItemRec")
    ctx.item_id = lambda ref, where="an item", key=None: item_id(ctx, ref, where, key)
    ctx.item_slot = lambda ref, where="an item", key=None: item_slot(ctx, ref, where, key)
    ctx.item_text = lambda ref, where="an item", key=None: ctx.item_about.get(item_slot(ctx, ref, where, key), 0)
    ctx.kinds["item"] = put_item
    ctx.item_about = {}
    ctx.item_objects = set()  # The objects of what the items are drawn as in use: any room may have to hold them
    slots(ctx)
    items = ctx.project.get("items") or []
    for slot, it in enumerate(items[:ctx.runtime.value("MOD_MAKER_ITEM_SLOTS")]):
        with guard("items", slot, topic="item"):
            key, name = names(it, slot)
            ctx.record("MOD_MAKER_TABLE_ITEMS", record(ctx, it, slot, key, name, f"item {key!r}"))


def names(it, slot):
    """(its id, its name) of item `slot`"""
    where = f"item {slot}"
    need(isinstance(it, dict), f"{where}: an item is {{\"name\": ..., \"use\": ...}}", code="item-form")
    name = it.get("name")
    need(isinstance(name, str) and name, f"{where}: an item has a name", "name")
    key = it.get("id", name)
    need(isinstance(key, str) and key, f"{where}: an item's id is a name", "id")
    return key, name


def slots(ctx):
    """{an item's id or name: its slot} of the project's items (read from the project: any part may ask, whenever)"""
    if getattr(ctx, "item_slots", None) is None:
        # (read once, from the project's top: its problems are where the items are, whoever asks first)
        ctx.item_slots = found = {}
        with at(path=[]):
            items = ctx.project.get("items") or []
            need(isinstance(items, list), "the project's items are a list", "items", "items-form")
            most = ctx.runtime.value("MOD_MAKER_ITEM_SLOTS")
            with guard("items", topic="item"):
                need(len(items) <= most, f"the project has {len(items)} items: the runtime has room for {most}",
                     code="too-many-items")
            for slot, it in enumerate(items[:most]):
                with guard("items", slot, topic="item"):
                    key, name = names(it, slot)
                    for ref, field in ((key, "id" if "id" in it else "name"), (name, "name")):
                        need(ref not in found or found[ref] == slot, f"two items are called {ref!r}", field,
                             "item-twice")
                        found[ref] = slot
    return ctx.item_slots


def item_slot(ctx, ref, where="an item", key=None):
    """The slot of the item a project names (its id or its name); `key` where it's named (its problems' path)"""
    found = slots(ctx)
    need(isinstance(ref, str) and ref in found, f"{where}: there's no item called {ref!r} in the project's items", key,
         "item-unknown")
    return found[ref]


def item_id(ctx, ref, where="an item", key=None):
    """The game's id of the item a project names (its id or its name), what ModItem_Give gives: any part may ask it
    (from makerkit.parts.items, or ctx.item_id once this part's prepare has run)"""
    return ctx.runtime.value("ITEM_MOD_MAKER_0") + item_slot(ctx, ref, where, key)


def record(ctx, it, slot, key, name, where):
    rt = ctx.runtime
    use = it.get("use", "none")
    need(use in USES, f"{where}: an item's use is one of {', '.join(USES)}", "use")
    need(rt.has(f"MOD_MAKER_ITEM_USE_{use.upper()}"), f"{where}: this runtime has no {use} items (build it again)", "use",
         "runtime-old")
    amount = it.get("amount", 0)
    need(isinstance(amount, int) and -0x8000 <= amount <= 0x7FFF, f"{where}: its amount is a whole number", "amount")
    if use in AMOUNT_USES:
        need(amount > 0, f"{where}: a {use} item gives an amount (more than 0)", "amount")
    flag = it.get("flag")
    if use == "flag":
        need(flag is not None, f"{where}: a flag item names the flag it sets (\"flag\")", "flag")
    with at("icon"):
        kind, game, off = icon(ctx, it.get("icon"), where)
    with at("name"):
        chars = name_chars(rt, name, where)
    name_text = ctx.text.add(f"{key}: name", {"text": name})
    about = it.get("about")
    if about is None:
        about_text = 0
    elif isinstance(about, str) and about in ctx.text.messages:
        about_text = ctx.text.id(about, where, "about")
    else:
        with at("about"):
            about_text = ctx.text.add(f"{key}: about", about if isinstance(about, dict) else {"text": str(about)})
    ctx.item_about[slot] = about_text
    fight, power, speed, color, reach = shot_and_rules(rt, it, use, where)
    if use in SHOT_USES:
        amount = whole(it, "damage", 1, 1, rt.value("MOD_MAKER_ITEM_DAMAGE_MAX"), where)
    rec = struct.pack(">BBBBIHHh2x", rt.value(f"MOD_MAKER_ITEM_USE_{use.upper()}"), kind, game,
                      1 if it.get("consumed") else 0, off, name_text, about_text, amount)
    rec += ctx.flag_bytes(flag, where, "flag")
    rec += chars + bytes(rt.value("MOD_MAKER_ITEM_NAME_MAX") + 1 - len(chars))
    rec += struct.pack(">BBBx3BxH", fight, power, speed, *color, reach)
    return rec + lasting(ctx, it, use, where)


def lasting(ctx, it, use, where):
    """The record's end: its blows' element, its cost, its model and how long it lasts"""
    rt = ctx.runtime
    element = it.get("element", "none")
    need(element in ELEMENTS, f"{where}: an element is one of {', '.join(ELEMENTS)}", "element")
    need(element == "none" or use in ELEMENT_USES, f"{where}: only a shot, a swing, a throw or a smash has an element (a "
                                                   "fire shot is fire)", "element")
    cost = whole(it, "cost", 0, 0, COST_MOST, where)
    need(not cost or use not in ("none", "mask"), f"{where}: a {use} item is never used up a use at a time: it costs no "
                                                  "magic", "cost")
    seconds = 0
    if use == "guard":
        seconds = whole(it, "seconds", SECONDS, 1, SECONDS_MOST, where)
    else:
        need("seconds" not in it, f"{where}: only a guard lasts for seconds", "seconds")
    model = 0
    if it.get("model") is not None:
        need(use in MODEL_USES, f"{where}: only what flies, or a smash's hammer, is drawn as a model", "model")
        model, entry, obj, _ = models.put_model(ctx, it, where)
        model += 1
        ctx.item_objects.update([obj] + ([rt.object(entry["from"])] if entry.get("from") else []))  # (the meter's)
    return struct.pack(">BBhBx", rt.value(f"MOD_MAKER_ITEM_ELEMENT_{element.upper()}") if element != "none" else 0, cost,
                       model, seconds) + how_held(rt, it, use, where)


def how_held(rt, it, use, where):
    """The record's model: its size, its turn and its shift (ModMakerItemRec's). What's long flies point first (thrown,
    it turns flat about its middle) or stands on its handle's end in his hands; anything else as it is"""
    size = it.get("model_size", 1.0)
    need("model_size" not in it or "model" in it, f"{where}: only an item with a model has its size", "model_size")
    need(isinstance(size, (int, float)) and not isinstance(size, bool) and MODEL_SIZE[1] <= size <= MODEL_SIZE[2],
         f"{where}: its model's size is {MODEL_SIZE[1]} to {MODEL_SIZE[2]}", "model_size")
    if it.get("model") is None:
        return struct.pack(">8h", 0x100, *[0] * 7)
    box = rt.model(it["model"])["box"]
    middle = [(box[k] + box[k + 3]) / 2 for k in range(3)]
    up, side, spot, length = (0, 1, 0), (0, 0, 1), middle, max(box[k + 3] - box[k] for k in range(3))
    if it["model"] in HELD:
        up, side, spot, length = HELD[it["model"]]
        if use != "smash":
            spot = [s + u * length / 2 for s, u in zip(spot, up)]
            up, side = (cross(up, side), up)  # (its flat side up, its point ahead)
    elif use == "smash":
        spot, length = [middle[0], box[1], middle[2]], box[4] - box[1]
    if it["model"] in FLAT and use != "smash":
        up, side = FLAT[it["model"]]
    # Its usual size: a smash's as tall as Link's own height, what flies no wider than him
    size *= SMASH_TALL / max(length, 1) if use == "smash" else min(1, FLIES_WIDE / max(length, 1))
    turn = turn_of(up, side)
    return struct.pack(">8h", min(0x7FFF, max(1, round(size * 0x100))), *turn,
                       *(max(-0x7FFF, min(0x7FFF, round(-v * 10))) for v in spot), 0)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def turn_of(up, side):
    """(x, y, z), 0x10000 a turn, that bring a model's `up` to the world's up and its `side` ahead (z), as the runtime
    applies them: about y, then x, then z"""
    right = cross(up, side)
    # (the matrix's rows are where right, up and ahead are in the model's own axes)
    x = -math.asin(max(-1.0, min(1.0, up[2])))
    if abs(up[2]) > 0.999:
        y, z = math.atan2(-side[0], right[0]), 0.0
    else:
        y, z = math.atan2(right[2], side[2]), math.atan2(up[0], up[1])
    return [((round(a * 0x8000 / math.pi) + 0x8000) & 0xFFFF) - 0x8000 for a in (x, y, z)]


def whole(it, key, default, low, high, where):
    v = it.get(key, default)
    need(isinstance(v, int) and not isinstance(v, bool) and low <= v <= high,
         f"{where}: its {key} is a whole number, {low} to {high}", key)
    return v


def shot_and_rules(rt, it, use, where):
    """(its fight rule, a mask's power, a shot's speed, colour and reach) as its record keeps them"""
    fight = it.get("fight", "allowed")
    need(fight in FIGHTS, f"{where}: its fight rule is one of {', '.join(FIGHTS)}", "fight")
    need(fight != "limited" or use in ("heal", "magic"),
         f"{where}: only a heal or magic item is limited in a fight (by its budget): it's allowed or refused", "fight")
    power = 0
    if use == "mask":
        need(it.get("power") in POWERS, f"{where}: a mask's power is one of {', '.join(POWERS)}", "power")
        power = rt.value(POWERS[it["power"]])
    else:
        need("power" not in it, f"{where}: only a mask has a power", "power")
    speed = reach = 0
    color = [0, 0, 0]
    if use in SHOT_USES:
        speed = whole(it, "speed", SPEED, rt.value("MOD_MAKER_ITEM_SPEED_MIN"), rt.value("MOD_MAKER_ITEM_SPEED_MAX"),
                      where)
        reach = whole(it, "reach", REACHES.get(use, REACH), rt.value("MOD_MAKER_ITEM_REACH_MIN"),
                      rt.value("MOD_MAKER_ITEM_REACH_MAX"), where)
        color = it.get("color", COLORS[use])
        need(isinstance(color, list) and len(color) == 3 and all(isinstance(n, int) and 0 <= n <= 255 for n in color),
             f"{where}: its color is [red, green, blue], 0 to 255", "color")
    else:
        for key in ("speed", "reach", "color", "damage"):
            need(key not in it, f"{where}: only a blow (a shot, a fire shot, a swing, a throw or a smash) has a {key}", key)
    return rt.value(f"MOD_FIGHT_{fight.upper()}"), power, speed, color, reach


def name_chars(rt, name, where):
    """The pause menu's name: its characters, within the name panel's width in the game's font"""
    need(all(" " <= c <= "~" for c in name), f"{where}: an item's name is plain letters, numbers and marks (' ' to '~')")
    most = rt.value("MOD_MAKER_ITEM_NAME_MAX")
    need(len(name) <= most, f"{where}: an item's name is {most} characters at most")
    widths = rt.font_widths()
    width = sum(widths[ord(c) - 0x20] for c in name)
    need(width <= rt.value("MOD_MAKER_ITEM_NAME_WIDTH"),
         f"{where}: {name!r} is {width:.0f} pixels wide in the game's font: the pause menu's name is "
         f"{rt.value('MOD_MAKER_ITEM_NAME_WIDTH')} at most")
    return name.encode("ascii")


def icon(ctx, ref, where):
    """(its MOD_MAKER_ITEM_ICON_*, the game's item, its blob's offset or its place in the ROM)"""
    rt = ctx.runtime
    if ref is None:
        return rt.value("MOD_MAKER_ITEM_ICON_STANDIN"), 0, 0
    if oot_icons.is_one(ref):
        rom = ctx.objects.icon(ref, where)
        return rt.value("MOD_MAKER_ITEM_ICON_" + ("STANDIN" if rom is None else "FILLED")), 0, rom or 0
    if isinstance(ref, str):
        game = ref if ref.startswith("ITEM_") else "ITEM_" + ref.upper()
        need(rt.has(game) and rt.value(game) <= rt.value("ITEM_MASK_GIANT"),
             f"{where}: {ref!r} isn't one of the game's item icons a maker item can have (an ITEM_ name of a C button "
             "item or a mask: ITEM_ROOM_KEY, ITEM_MAGIC_BEANS...)", code="icon-unknown")
        return rt.value("MOD_MAKER_ITEM_ICON_GAME"), rt.value(game), 0
    need(isinstance(ref, dict), f"{where}: an icon is a game item's name, {{\"rgba\": ...}} or {{\"rows\": ...}}")
    if "rgba" in ref:
        with at("rgba"):
            data = rgba(ref["rgba"], where)
    elif "rows" in ref:
        with at("rows"):
            data = rows(ref["rows"], ref.get("palette") or {}, where)
    else:
        raise_need(where)
    need(len(data) == rt.value("ICON_ITEM_TEX_SIZE"), f"internal: an icon is {len(data)} bytes")
    return rt.value("MOD_MAKER_ITEM_ICON_BLOB"), 0, blob(ctx, data)


def raise_need(where):
    need(False, f"{where}: an icon is a game item's name, {{\"rgba\": ...}} or {{\"rows\": ..., \"palette\": ...}}")


def rgba(v, where):
    """32x32 RGBA32 from hex digits, a list of pixels or a list of numbers"""
    count = SIZE * SIZE
    if isinstance(v, str):
        digits = "".join(v.split())
        need(len(digits) == count * 8, f"{where}: an icon's \"rgba\" is {count * 8} hex digits (32x32, 8 a pixel), "
                                       f"not {len(digits)}")
        try:
            return bytes.fromhex(digits)
        except ValueError:
            raise_need(where)
    need(isinstance(v, list), f"{where}: an icon's \"rgba\" is hex digits or a list")
    if len(v) == count * 4 and all(isinstance(n, int) for n in v):
        need(all(0 <= n <= 255 for n in v), f"{where}: an icon's numbers are 0 to 255")
        return bytes(v)
    need(len(v) == count, f"{where}: an icon's \"rgba\" is {count} pixels or {count * 4} numbers, not {len(v)}")
    return b"".join(pixel(p, where) for p in v)


def pixel(p, where):
    need(isinstance(p, (list, tuple)) and len(p) in (3, 4) and all(isinstance(n, int) and 0 <= n <= 255 for n in p),
         f"{where}: a pixel is [red, green, blue] or [red, green, blue, alpha], 0 to 255")
    return bytes(list(p) + ([255] if len(p) == 3 else []))


def rows(lines, palette, where):
    """32 rows of 32 characters, each a colour of the palette ("." and " " clear)"""
    need(isinstance(lines, list) and len(lines) == SIZE and all(isinstance(s, str) and len(s) == SIZE for s in lines),
         f"{where}: an icon's \"rows\" are 32 rows of 32 characters")
    need(isinstance(palette, dict), f"{where}: an icon's \"palette\" names each character's colour")
    colours = {c: pixel(p, where) for c, p in palette.items()}
    out = bytearray()
    for line in lines:
        for c in line:
            if c in colours:
                out += colours[c]
            else:
                need(c in CLEAR, f"{where}: the icon's {c!r} has no colour in its palette")
                out += bytes(4)
    return bytes(out)


# A once pickup's flag, in its params (z_en_maker_item.h: its kind and id past its slot, where the manifest says): the
# kinds a ModMakerFlag has
ONCE_KINDS = ("MOD_FLAG_SAVED", "MOD_FLAG_SWITCH", "MOD_FLAG_COLLECTIBLE")


def put_item(ctx, item, where):
    """{"kind": "item", "item": its id or name, "pos": [x, y, z], "once": a flag}: the item lying there, until Link has
    it (and, a once pickup, never again while its flag's set)"""
    rt = ctx.runtime
    slot = item_slot(ctx, item.get("item"), where, "item")
    params = slot
    if item.get("once") is not None:
        kind, n = ctx.flag(item["once"], where, "once")
        need(kind in (rt.value(k) for k in ONCE_KINDS) and 0 <= n <= 0x7F,
             f"{where}: a once pickup's flag is a project flag, {{\"switch\": n}} or {{\"collectible\": n}}", "once")
        params |= (kind << rt.value("EN_MAKER_ITEM_ONCE_KIND_AT")) | (n << rt.value("EN_MAKER_ITEM_ONCE_ID_AT"))
    return rt.actor("ACTOR_EN_MAKER_ITEM"), params, 0
