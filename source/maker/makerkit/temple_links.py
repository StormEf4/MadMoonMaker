"""
What Link has as he comes to each of the games' dungeons, by temple.py's names of them: the "link" its project begins
with (parts/link.py), so that he fights and gets about there as in the game. It's what he has by then in the games'
usual order, with what the game wants of him to get in or to win, and never what the dungeon itself gives him (it's in
its chest there). Ocarina of Time's things are Majora's Mask's of the same use, as ootroom.py's chests give them: the
Hero's Bow for the Fairy Slingshot, the Hookshot for the Boomerang and the Longshot, the Goron Mask for the Megaton
Hammer, the Zora Mask for the Iron Boots, the Gilded Sword for the Master Sword.

  link_of(id) -> a project's "link", or None: a new file's Link
"""


def _more(had, *names, **new):
    """What he had, and more: `names` first in his menu's order, where they're likelier to be on his buttons"""
    return dict(had, has=list(names) + [n for n in had.get("has", []) if n not in names], **new)


# Majora's Mask's, one after another as the game goes
_SWAMP = {"hearts": 4, "magic": 1, "rupees": 50, "has": ["deku_mask", "ocarina", "nuts", "sticks"],
          "songs": ["healing", "time", "sonata"]}
_MOUNTAIN = _more(_SWAMP, "goron_mask", "bow", "bombs", hearts=6, rupees=99, songs=_SWAMP["songs"] + ["lullaby"])
_MOUNTAIN = dict(_MOUNTAIN, has=_MOUNTAIN["has"] + ["lens", "keg"])
_BAY = _more(_MOUNTAIN, "zora_mask", "fire_arrow", hearts=8, sword="razor", wallet=200, rupees=100)
_BAY_TEMPLE = _more(_BAY, "zora_mask", "hookshot", "fire_arrow", songs=_BAY["songs"] + ["bossa_nova"])
_CANYON = _more(_BAY_TEMPLE, "hookshot", "ice_arrow", "fire_arrow", hearts=10, arrows=40, bombs=30, sword="gilded",
                songs=_BAY_TEMPLE["songs"] + ["storms"], bottles=["fairy", "empty"])
_CANYON = dict(_CANYON, has=_CANYON["has"] + ["captains_hat", "garos_mask", "stone_mask", "bunny_hood"])
_WELL = dict(_CANYON, has=_CANYON["has"] + ["gibdo_mask", "beans"], bottles=["fairy", "empty", "empty"])
_CASTLE = dict(_WELL, shield="mirror")
_TOWER = dict(_CASTLE, hearts=11, songs=_CASTLE["songs"] + ["elegy"])
_LAST = dict(_more(_TOWER, "fierce_deity_mask", "light_arrow", "hookshot"), hearts=16, magic=2, defense=True, arrows=50,
             bombs=40, wallet=500, rupees=200, songs=_TOWER["songs"] + ["oath"], bottles=["fairy", "fairy", "chateau"])
_LAST["has"] = _LAST["has"] + ["bombchus", "great_fairy_sword", "giants_mask", "mask_of_truth"]

# Ocarina of Time's: as a child, then as an adult
_FOREST_CHILD = {"has": ["sticks", "nuts"]}
_CHILD = {"hearts": 4, "rupees": 50, "has": ["bow", "nuts", "sticks", "ocarina"]}
_CHILD_LATER = _more(_CHILD, "bow", "bombs", hearts=5, magic=1)
_ADULT = {"hearts": 8, "magic": 1, "rupees": 100, "wallet": 200, "sword": "gilded",
          "has": ["hookshot", "bombs", "nuts", "ocarina"], "bottles": ["fairy", "empty"]}
_ADULT_BOW = _more(_ADULT, "bow", "hookshot", "bombs", hearts=9, arrows=40)
_ADULT_LATER = _more(_ADULT_BOW, "bow", "hookshot", "goron_mask", hearts=11, bombs=30)
_SAGES = dict(_more(_ADULT_LATER, "fire_arrow", "hookshot", "zora_mask"), hearts=13)
_SAGES["has"] = _SAGES["has"] + ["lens", "bombchus"]
_HERO = dict(_more(_SAGES, "light_arrow", "hookshot", "goron_mask"), hearts=16, magic=2, defense=True, shield="mirror",
             arrows=50, bombs=40, wallet=500, bottles=["fairy", "fairy", "blue_potion"])

LINKS = {
    "opening": {"has": ["deku_mask"]},
    "dekupalace": dict(_SWAMP, hearts=3, songs=["healing", "time"]),
    "swampspiders": dict(_SWAMP, hearts=3, songs=["healing", "time"]),
    "woodfall": _SWAMP,
    "dekushrine": dict(_MOUNTAIN, hearts=5),
    "snowhead": _MOUNTAIN,
    "pirates": dict(_BAY, has=_BAY["has"] + ["stone_mask"]),
    "greatbay": _BAY_TEMPLE,
    "oceanspiders": dict(_BAY_TEMPLE, has=_BAY_TEMPLE["has"] + ["captains_hat"]),
    "graveyard": _CANYON,
    "well": _WELL,
    "ikanacastle": _CASTLE,
    "stonetower": _TOWER,
    "sakons": dict(_CANYON, has=_CANYON["has"] + ["kafeis_mask"]),
    "secretshrine": dict(_TOWER, hearts=16, has=["light_arrow"] + _TOWER["has"]),
    "moon": _LAST,
    "dekutree": _FOREST_CHILD,
    "dodongos": _CHILD,
    "royaltomb": _CHILD,
    "jabujabu": _CHILD_LATER,
    "bottomwell": dict(_CHILD_LATER, hearts=8, has=["hookshot"] + _CHILD_LATER["has"]),
    "dampesgrave": dict(_ADULT, has=["bombs", "nuts", "ocarina"]),
    "forest": _ADULT,
    "icecavern": _ADULT_BOW,
    "fire": _ADULT_BOW,
    "water": _more(_ADULT_LATER, "bow", "hookshot", "zora_mask"),
    "hideout": _ADULT_LATER,
    "shadow": _SAGES,
    "spirit": dict(_SAGES, shield="mirror"),
    "gerudotraining": _SAGES,
    "ganons": _HERO,
    "escape": _HERO,
}


def link_of(id):
    link = LINKS.get(id)
    return None if link is None else {k: list(v) if isinstance(v, list) else v for k, v in link.items()}
