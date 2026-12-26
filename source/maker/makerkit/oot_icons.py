"""
Ocarina of Time's item icons (maker/README.md, "Items"): an item's "icon": "oot:boomerang". The list is their names and
their places in the ROM's file of them, nothing of what they look like. The maker's own screens read a picture from the
maker's own ROM; the built game has a hole for each in a file of the project's (ootpack.py), which whoever has both games
fills in as it fills Ocarina's models, and the item keeps the runtime's stand-in icon until then.
"""

from .base import need

PREFIX = "oot:"
SIZE = 32
BYTES = SIZE * SIZE * 4  # RGBA32, as this game's own item icons are: a copy as it stands
ROW = 8  # The file of them, icon_item_static's row of Ocarina's file table
APP_CALLS = ("icons", "picture")
# In the file's order: [name, what it's called]
LIST = [
    ("deku_stick", "Deku Stick"), ("deku_nut", "Deku Nut"), ("bomb", "Bomb"), ("bow", "Bow"),
    ("fire_arrow", "Fire Arrow"), ("dins_fire", "Din's Fire"), ("slingshot", "Slingshot"),
    ("fairy_ocarina", "Fairy Ocarina"), ("ocarina_of_time", "Ocarina of Time"), ("bombchu", "Bombchu"),
    ("hookshot", "Hookshot"), ("longshot", "Longshot"), ("ice_arrow", "Ice Arrow"), ("farores_wind", "Farore's Wind"),
    ("boomerang", "Boomerang"), ("lens_of_truth", "Lens of Truth"), ("magic_beans", "Magic Beans"),
    ("megaton_hammer", "Megaton Hammer"), ("light_arrow", "Light Arrow"), ("nayrus_love", "Nayru's Love"),
    ("bottle", "Bottle"), ("red_potion", "Red Potion"), ("green_potion", "Green Potion"),
    ("blue_potion", "Blue Potion"), ("bottled_fairy", "Bottled Fairy"), ("bottled_fish", "Bottled Fish"),
    ("milk", "Lon Lon Milk"), ("rutos_letter", "Ruto's Letter"), ("blue_fire", "Blue Fire"), ("bottled_bug", "Bug"),
    ("big_poe", "Big Poe"), ("half_milk", "Half Milk"), ("poe", "Poe"), ("weird_egg", "Weird Egg"),
    ("chicken", "Chicken"), ("zeldas_letter", "Zelda's Letter"), ("keaton_mask", "Keaton Mask"),
    ("skull_mask", "Skull Mask"), ("spooky_mask", "Spooky Mask"), ("bunny_hood", "Bunny Hood"),
    ("goron_mask", "Goron Mask"), ("zora_mask", "Zora Mask"), ("gerudo_mask", "Gerudo Mask"),
    ("mask_of_truth", "Mask of Truth"), ("sold_out", "Sold Out"), ("pocket_egg", "Pocket Egg"),
    ("pocket_cucco", "Pocket Cucco"), ("cojiro", "Cojiro"), ("odd_mushroom", "Odd Mushroom"),
    ("odd_potion", "Odd Potion"), ("poachers_saw", "Poacher's Saw"), ("broken_sword", "Broken Goron's Sword"),
    ("prescription", "Prescription"), ("eyeball_frog", "Eyeball Frog"), ("eye_drops", "Eye Drops"),
    ("claim_check", "Claim Check"), ("bow_fire", "Bow with Fire"), ("bow_ice", "Bow with Ice"),
    ("bow_light", "Bow with Light"), ("kokiri_sword", "Kokiri Sword"), ("master_sword", "Master Sword"),
    ("biggoron_sword", "Biggoron's Sword"), ("deku_shield", "Deku Shield"), ("hylian_shield", "Hylian Shield"),
    ("mirror_shield", "Mirror Shield"), ("kokiri_tunic", "Kokiri Tunic"), ("goron_tunic", "Goron Tunic"),
    ("zora_tunic", "Zora Tunic"), ("kokiri_boots", "Kokiri Boots"), ("iron_boots", "Iron Boots"),
    ("hover_boots", "Hover Boots"), ("bullet_bag", "Bullet Bag"), ("bullet_bag_2", "Bigger Bullet Bag"),
    ("bullet_bag_3", "Biggest Bullet Bag"), ("quiver", "Quiver"), ("quiver_2", "Big Quiver"),
    ("quiver_3", "Biggest Quiver"), ("bomb_bag", "Bomb Bag"), ("bomb_bag_2", "Bigger Bomb Bag"),
    ("bomb_bag_3", "Biggest Bomb Bag"), ("goron_bracelet", "Goron's Bracelet"), ("silver_gauntlets", "Silver Gauntlets"),
    ("golden_gauntlets", "Golden Gauntlets"), ("silver_scale", "Silver Scale"), ("golden_scale", "Golden Scale"),
    ("giants_knife", "Broken Giant's Knife"), ("adults_wallet", "Adult's Wallet"), ("giants_wallet", "Giant's Wallet"),
    ("deku_seeds", "Deku Seeds"), ("fishing_pole", "Fishing Pole"),
]
NUMBERS = {name: n for n, (name, _) in enumerate(LIST)}


def is_one(ref):
    return isinstance(ref, str) and ref.startswith(PREFIX)


def number(ref, where, key=None):
    """Its number in the file, its name one of the list's"""
    n = NUMBERS.get(ref[len(PREFIX):])
    need(n is not None, f"{where}: Ocarina of Time has no item icon called {ref!r}", key, "icon-unknown")
    return n


def pixels(S, n):
    """Icon n's bytes out of the maker's ROM: RGBA, 32x32"""
    from . import oot
    out = oot.files(S)(ROW)[n * BYTES:(n + 1) * BYTES]
    need(len(out) == BYTES, "Ocarina of Time's file of item icons ends early", code="rom-file")
    return out


def icons(S):
    """The list, for the editor's picker (whether or not there's a ROM yet)"""
    return [{"id": PREFIX + name, "name": title} for name, title in LIST]


def picture(S, ref):
    """{"width", "height", "rgba"} of one, for the maker's own screen"""
    return {"width": SIZE, "height": SIZE, "rgba": pixels(S, number(ref, "the icon"))}
