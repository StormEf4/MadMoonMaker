"""
The link part (the runtime's start record, maker/runtime/parts/link.py): what Link begins with, where the project's game
begins in the project or in Clock Town (project.py's "begin"), and in every test build. A game that begins as the game
does gives him nothing of it (he comes with what he has found), but a test of one has it, so a room can be tried with
what he's meant to have by then.

  "link": {"hearts": 8, "magic": 1, "defense": true, "rupees": 50, "wallet": 200,
           "sword": "razor", "shield": "mirror",
           "has": ["bow", "hookshot", "goron_mask", "Windblade"], "arrows": 40, "bombs": 30,
           "bottles": ["empty", "fairy"], "songs": ["sonata"], "buttons": ["bow", "goron_mask", null]}

- hearts: 1 to 20 (3, a new file's); defense: each blow half as hard (the white-edged hearts);
- magic: 0 (none), 1 (a meter) or 2 (one twice as long). The fire, ice and light arrows, the Lens of Truth and the
  project's own items with a cost do nothing without it, and nothing in a project gives a meter but this: a warning
  where he may come to have one of them and has none (NEEDS_MAGIC);
- rupees: 0 to what his wallet holds; wallet: 99, 200 or 500;
- sword: "kokiri" (the default), "razor", "gilded" or "none"; shield: "hero" (the default), "mirror" or "none";
- has: what's in his menu: the game's things by name (THINGS), and the project's own items by id or name. The fire, ice
  and light arrows are no use without the bow;
- arrows: 30, 40 or 50, and bombs: 20, 30 or 40: how many his quiver and his bomb bag hold, each full;
- bottles: up to 6, each with what's in it (BOTTLES: "empty", "red_potion", "fairy"...);
- songs: those he knows (SONGS): the ocarina comes with them;
- buttons: what's on C-left, C-down and C-right, three of what he has (null: nothing): without it, the first three.

What a part asks of him (a fight of the game's needs fire arrows): gives(ctx), the names of all he may come to have in
the project, from this and from its chests, its people and its shops.
"""

import struct

from ..base import at, guard, need, warn
from . import items as items_part

# The game's things by name: (its name, what the editor calls it, its row, its item: ITEM_ and SLOT_ this, how many of
# it he begins with, None: it isn't counted; the get-items that give it, GI_ each)
THINGS = [
    ("ocarina", "Ocarina of Time", "items", "OCARINA_OF_TIME", None, ["OCARINA_OF_TIME"]),
    ("bow", "Hero's Bow", "items", "BOW", 30, ["QUIVER_30", "QUIVER_40", "QUIVER_50"]),
    ("fire_arrow", "Fire Arrows", "items", "ARROW_FIRE", None, ["ARROW_FIRE"]),
    ("ice_arrow", "Ice Arrows", "items", "ARROW_ICE", None, ["ARROW_ICE"]),
    ("light_arrow", "Light Arrows", "items", "ARROW_LIGHT", None, ["ARROW_LIGHT"]),
    ("bombs", "Bombs", "items", "BOMB", 20, ["BOMB_BAG_20", "BOMB_BAG_30", "BOMB_BAG_40"]),
    ("bombchus", "Bombchus", "items", "BOMBCHU", 10, ["BOMBCHUS_1", "BOMBCHUS_5", "BOMBCHUS_10", "BOMBCHUS_20"]),
    ("sticks", "Deku Sticks", "items", "DEKU_STICK", 10, ["DEKU_STICKS_1"]),
    ("nuts", "Deku Nuts", "items", "DEKU_NUT", 20, ["DEKU_NUTS_1", "DEKU_NUTS_5", "DEKU_NUTS_10"]),
    ("beans", "Magic Beans", "items", "MAGIC_BEANS", 10, ["MAGIC_BEANS"]),
    ("keg", "Powder Keg", "items", "POWDER_KEG", 1, ["POWDER_KEG"]),
    ("pictograph", "Pictograph Box", "items", "PICTOGRAPH_BOX", None, ["PICTOGRAPH_BOX"]),
    ("lens", "Lens of Truth", "items", "LENS_OF_TRUTH", None, ["LENS_OF_TRUTH"]),
    ("hookshot", "Hookshot", "items", "HOOKSHOT", None, ["HOOKSHOT"]),
    ("great_fairy_sword", "Great Fairy's Sword", "items", "SWORD_GREAT_FAIRY", None, ["SWORD_GREAT_FAIRY"]),
] + [(name, label, "masks", f"MASK_{mask}", None, [f"MASK_{mask}"]) for name, label, mask in (
    ("deku_mask", "Deku Mask", "DEKU"), ("goron_mask", "Goron Mask", "GORON"), ("zora_mask", "Zora Mask", "ZORA"),
    ("fierce_deity_mask", "Fierce Deity's Mask", "FIERCE_DEITY"), ("giants_mask", "Giant's Mask", "GIANT"),
    ("bunny_hood", "Bunny Hood", "BUNNY"), ("stone_mask", "Stone Mask", "STONE"), ("blast_mask", "Blast Mask", "BLAST"),
    ("great_fairys_mask", "Great Fairy's Mask", "GREAT_FAIRY"), ("captains_hat", "Captain's Hat", "CAPTAIN"),
    ("garos_mask", "Garo's Mask", "GARO"), ("gibdo_mask", "Gibdo Mask", "GIBDO"),
    ("mask_of_truth", "Mask of Truth", "TRUTH"), ("mask_of_scents", "Mask of Scents", "SCENTS"),
    ("don_geros_mask", "Don Gero's Mask", "DON_GERO"), ("bremen_mask", "Bremen Mask", "BREMEN"),
    ("keaton_mask", "Keaton Mask", "KEATON"), ("romanis_mask", "Romani's Mask", "ROMANI"),
    ("circus_leaders_mask", "Circus Leader's Mask", "CIRCUS_LEADER"), ("postmans_hat", "Postman's Hat", "POSTMAN"),
    ("couples_mask", "Couple's Mask", "COUPLE"), ("kafeis_mask", "Kafei's Mask", "KAFEIS_MASK"),
    ("kamaros_mask", "Kamaro's Mask", "KAMARO"), ("all_night_mask", "All-Night Mask", "ALL_NIGHT"))]
THING = {t[0]: t for t in THINGS}
# The arrows of an element, and what's on a button for the bow with one
ARROWS = {"fire_arrow": "ITEM_BOW_FIRE", "ice_arrow": "ITEM_BOW_ICE", "light_arrow": "ITEM_BOW_LIGHT"}
NEEDS_MAGIC = [*ARROWS, "lens"]
# (its name, what the editor calls it, the game's: ITEM_SWORD_ and EQUIP_VALUE_SWORD_ this; none: "")
SWORDS = [("kokiri", "Kokiri Sword", "KOKIRI"), ("razor", "Razor Sword", "RAZOR"), ("gilded", "Gilded Sword", "GILDED"),
          ("none", "No sword", "")]
SHIELDS = [("hero", "Hero's Shield", "HERO"), ("mirror", "Mirror Shield", "MIRROR"), ("none", "No shield", "")]
SONGS = [("sonata", "Sonata of Awakening", "SONATA"), ("lullaby", "Goron Lullaby", "LULLABY"),
         ("bossa_nova", "New Wave Bossa Nova", "BOSSA_NOVA"), ("elegy", "Elegy of Emptiness", "ELEGY"),
         ("oath", "Oath to Order", "OATH"), ("time", "Song of Time", "TIME"), ("healing", "Song of Healing", "HEALING"),
         ("epona", "Epona's Song", "EPONA"), ("soaring", "Song of Soaring", "SOARING"),
         ("storms", "Song of Storms", "STORMS")]
BOTTLES = [("empty", "An empty bottle", "BOTTLE"), ("red_potion", "Red Potion", "POTION_RED"),
           ("green_potion", "Green Potion", "POTION_GREEN"), ("blue_potion", "Blue Potion", "POTION_BLUE"),
           ("fairy", "A fairy", "FAIRY"), ("milk", "Milk", "MILK_BOTTLE"), ("chateau", "Chateau Romani", "CHATEAU"),
           ("spring_water", "Spring Water", "SPRING_WATER"),
           ("hot_spring_water", "Hot Spring Water", "HOT_SPRING_WATER"), ("fish", "A fish", "FISH"),
           ("bugs", "Bugs", "BUG"), ("poe", "A Poe", "POE"), ("big_poe", "A Big Poe", "BIG_POE"),
           ("mushroom", "Magic Mushroom", "MUSHROOM"), ("deku_princess", "The Deku Princess", "DEKU_PRINCESS")]
BOTTLES_MAX = 6
# How much what holds them holds, by its size from 1 on (the wallet's from 0: a new file's)
QUIVERS, BAGS, WALLETS = (30, 40, 50), (20, 30, 40), (99, 200, 500)
HEARTS = (3, 1, 20)  # (a new file's, least, most)
BUTTONS = 3
APP_CALLS = ("tables",)


def tables(S):
    """The editor's view of it (what Link begins with): the menus, each [name, what it's called, the get-item it's drawn
    as (GI_, None for one that's no get-item)], a thing's with all the get-items that give it instead, its row and how
    many of it; a song's name and words only; and the numbers' ranges"""
    def menu(rows, icon, none=()):
        return [[name, label, icon + item if item and item not in none else None] for name, label, item in rows]
    return dict(things=[[name, label, ["GI_" + gi for gi in by], row, count]
                        for name, label, row, _, count, by in THINGS],
                swords=menu(SWORDS, "GI_SWORD_"), shields=menu(SHIELDS, "GI_SHIELD_"),
                bottles=menu(BOTTLES, "GI_", ("DEKU_PRINCESS",)), songs=[[name, label] for name, label, _ in SONGS],
                bottles_max=BOTTLES_MAX, hearts=list(HEARTS), quivers=list(QUIVERS), bags=list(BAGS),
                wallets=list(WALLETS), buttons=BUTTONS, bow=list(ARROWS), magic=list(NEEDS_MAGIC))


def one_of(rows, value, what, key):
    """The row of `rows` a project names by its first word"""
    row = next((r for r in rows if r[0] == value), None) if isinstance(value, str) else None
    need(row is not None, f"Link's {what} is one of {', '.join(r[0] for r in rows)}, not {value!r}", key,
         "link-unknown")
    return row


def whole(value, least, most, what, key):
    need(isinstance(value, int) and not isinstance(value, bool) and least <= value <= most,
         f"{what}: {least} to {most}", key, "link-number")
    return value


def size_of(sizes, value, what, key):
    """Which of the sizes a project names, from 0"""
    need(value in sizes and not isinstance(value, bool), f"{what}: one of {', '.join(str(n) for n in sizes)}", key,
         "link-number")
    return sizes.index(value)


def listed(link, key):
    names = link.get(key) or []
    need(isinstance(names, list), f"Link's \"{key}\" are a list", key, "link-form")
    return names


def prepare(ctx):
    link = ctx.project.get("link")
    with guard("link", topic="link"):
        for_magic(ctx, link)
    if not link:
        return
    with guard("link", topic="link"):
        need(isinstance(link, dict), "what Link begins with is {\"hearts\": 3, \"has\": [...], ...}", code="link-form")
        need(ctx.runtime.has("MOD_MAKER_TABLE_START"), "what Link begins with needs a newer runtime (build it again)",
             code="runtime-old")
        ctx.declare("MOD_MAKER_TABLE_START", "ModMakerStartRec")
        ctx.record("MOD_MAKER_TABLE_START", record(ctx, link))


def for_magic(ctx, link):
    """What he may come to have that uses magic, said when he has none for it: a warning. (A game that begins as the
    game does brings him in with what he has found there)"""
    if ctx.project.get("begin", "game") == "game" or (isinstance(link, dict) and link.get("magic")):
        return
    has, own = gives(ctx), ctx.project.get("items")
    names = [THING[name][1] for name in NEEDS_MAGIC if name in has]
    names += [str(it.get("name") or it.get("id")) for it in (own if isinstance(own, list) else ())
              if isinstance(it, dict) and it.get("cost")]
    if names:
        listed_ = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
        warn(f"what uses magic does nothing here: Link may come to have {listed_}, and he has no magic: have him begin "
             "with some (\"magic\": 1)", "magic", "link-magic")


def record(ctx, link):
    """The start record (mod_maker.h's ModMakerStartRec) of a project's "link\""""
    rt = ctx.runtime
    none = rt.value("ITEM_NONE")
    inventory, ammo = [none] * rt.value("MOD_MAKER_START_ITEMS"), [0] * rt.value("MOD_MAKER_START_AMMO")
    upgrades, own, songs = [0] * rt.value("MOD_MAKER_START_UPGRADES"), 0, 0
    quiver = size_of(QUIVERS, link.get("arrows", QUIVERS[0]), "how many arrows his quiver holds", "arrows")
    bag = size_of(BAGS, link.get("bombs", BAGS[0]), "how many bombs his bag holds", "bombs")
    wallet = size_of(WALLETS, link.get("wallet", WALLETS[0]), "how many rupees his wallet holds", "wallet")
    upgrades[rt.value("UPG_WALLET")] = wallet
    buttons = {}  # what's on a button: (its item, its slot), by its name
    for k, name in enumerate(listed(link, "songs")):
        with at("songs", k):
            songs |= 1 << rt.value(f"QUEST_SONG_{one_of(SONGS, name, 'song', None)[2]}")
    names = list(dict.fromkeys(["ocarina"] * bool(songs) + listed(link, "has")))
    for name in names:
        with at("has", None if name not in listed(link, "has") else link["has"].index(name)):
            if not (isinstance(name, str) and name in THING):
                n = items_part.slots(ctx).get(name) if isinstance(name, str) else None
                need(n is not None, f"Link begins with one of the game's things ({', '.join(THING)}) or one of the "
                                    f"project's own items: there's none called {name!r}", code="link-unknown")
                own |= 1 << n
                item = rt.value("ITEM_MOD_MAKER_0") + n
                buttons[name] = (item, rt.value("MOD_POUCH_SLOT_FIRST") + item - rt.value("MOD_ITEM_ID_FIRST"))
                continue
            _, _, _, item, count, _ = THING[name]
            slot = rt.value("SLOT_OCARINA" if name == "ocarina" else f"SLOT_{item}")
            inventory[slot] = rt.value(f"ITEM_{item}")
            if count is not None:
                ammo[slot] = count
            buttons[name] = (rt.value(ARROWS.get(name, f"ITEM_{item}")), slot)
            if name in ARROWS:
                need("bow" in names, f"Link's {THING[name][1]} are no use without the bow: give him that too",
                     code="link-bow")
            if name == "bow":
                upgrades[rt.value("UPG_QUIVER")], ammo[slot] = quiver + 1, QUIVERS[quiver]
            if name in ("bombs", "bombchus"):  # (the game counts both by the bag)
                upgrades[rt.value("UPG_BOMB_BAG")] = bag + 1
            if name == "bombs":
                ammo[slot] = BAGS[bag]
    bottles = listed(link, "bottles")
    need(len(bottles) <= BOTTLES_MAX, f"Link has {BOTTLES_MAX} bottles at most", "bottles", "link-bottles")
    for k, name in enumerate(bottles):
        with at("bottles", k):
            inventory[rt.value(f"SLOT_BOTTLE_{k + 1}")] = rt.value(f"ITEM_{one_of(BOTTLES, name, 'bottle', None)[2]}")
    sword = one_of(SWORDS, link.get("sword", "kokiri"), "sword", "sword")[2]
    shield = one_of(SHIELDS, link.get("shield", "hero"), "shield", "shield")[2]
    equips = rt.value("MOD_MAKER_START_EQUIPS") | (rt.value(f"EQUIP_VALUE_SWORD_{sword}") if sword else 0) | \
        ((rt.value(f"EQUIP_VALUE_SHIELD_{shield}") if shield else 0) << 4)
    on = [(rt.value(f"ITEM_SWORD_{sword}") if sword else none, rt.value("SLOT_NONE"))]
    on += [buttons[name] if name is not None else (none, rt.value("SLOT_NONE")) for name in on_buttons(link, names)]
    hearts = whole(link.get("hearts", HEARTS[0]), HEARTS[1], HEARTS[2], "Link's hearts", "hearts")
    rupees = whole(link.get("rupees", 0), 0, WALLETS[wallet], "Link's rupees, as many as his wallet holds", "rupees")
    magic = whole(link.get("magic", 0), 0, 2, "Link's magic (none, a meter, a longer one)", "magic")
    defense = link.get("defense", False)
    need(isinstance(defense, bool), "Link's defense is true or false", "defense", "link-form")
    return struct.pack(f">{len(inventory)}B{len(ammo)}b{len(upgrades)}BIIHHHBB4B4B", *inventory, *ammo, *upgrades,
                       songs, own, equips, hearts * 0x10, rupees, magic, defense, *(i for i, _ in on),
                       *(s for _, s in on))


def on_buttons(link, names):
    """What's on C-left, C-down and C-right: three names of what he has, None where there's nothing"""
    buttons = link.get("buttons")
    if buttons is None:
        buttons = [name for name in names if not (name == "bow" and any(a in names for a in ARROWS))][:BUTTONS]
    need(isinstance(buttons, list) and len(buttons) <= BUTTONS, f"what's on Link's buttons are {BUTTONS} of what he "
                                                                "has, or null for nothing", "buttons", "link-buttons")
    for k, name in enumerate(buttons):
        need(name is None or name in names, f"{name!r} is on one of Link's buttons, and he hasn't it (his \"has\")",
             ["buttons", k], "link-buttons")
    return buttons + [None] * (BUTTONS - len(buttons))


def gives(ctx):
    """The names (THINGS', and "mirror_shield") of all Link may come to have in the project: what he begins with, what
    its chests, people, shops and rooms give (any GI_ name in it), and what its own items are made of ("fire", "ice",
    "light": a shot of fire does what a fire arrow does)"""
    found = getattr(ctx, "link_gives", None)
    if found is None:
        link = ctx.project.get("link") or {}
        link = link if isinstance(link, dict) else {}
        found = {name for name in link.get("has") or [] if isinstance(name, str)}
        found |= {"mirror_shield"} if link.get("shield") == "mirror" else set()
        seen, left = set(), [ctx.project]
        while left:
            v = left.pop()
            if isinstance(v, dict):
                left += v.values()
            elif isinstance(v, (list, tuple)):
                left += v
            elif isinstance(v, str) and v.startswith("GI_"):
                seen.add(v[3:])
        found |= {name for name, *_, by in THINGS if seen.intersection(by)}
        found |= {"mirror_shield"} if "SHIELD_MIRROR" in seen else set()
        own = ctx.project.get("items")
        found |= {it["element"] for it in (own if isinstance(own, list) else ()) if isinstance(it, dict) and
                  isinstance(it.get("element"), str)}
        ctx.link_gives = found
    return found
