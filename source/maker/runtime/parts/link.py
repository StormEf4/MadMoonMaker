"""
What Link begins with (maker/README.md, "What Link begins with"): the start record, MOD_MAKER_TABLE_START
(mod_maker.h's ModMakerStartRec), laid over a new file's own by the maker's module (z_mod_maker.c's ModMaker_BeginWith)
where the project's game begins in the project or in Clock Town, and in a test build. No code or line of its own: this
part is the manifest's rows makerkit writes the record with (maker/makerkit/parts/link.py).
"""


def commands(kit):
    pass


def edits(kit):
    pass


# The game's things he can have by slot of the inventory: SLOT_X, and ITEM_X for each (the ocarina's item has a longer
# name; the masks after them)
SLOTS = ["BOW", "ARROW_FIRE", "ARROW_ICE", "ARROW_LIGHT", "BOMB", "BOMBCHU", "DEKU_STICK", "DEKU_NUT", "MAGIC_BEANS",
         "POWDER_KEG", "PICTOGRAPH_BOX", "LENS_OF_TRUTH", "HOOKSHOT", "SWORD_GREAT_FAIRY"] + \
    [f"MASK_{m}" for m in (
        "POSTMAN", "ALL_NIGHT", "BLAST", "STONE", "GREAT_FAIRY", "DEKU", "KEATON", "BREMEN", "BUNNY", "DON_GERO",
        "SCENTS", "GORON", "ROMANI", "CIRCUS_LEADER", "KAFEIS_MASK", "COUPLE", "TRUTH", "ZORA", "KAMARO", "GIBDO",
        "GARO", "CAPTAIN", "GIANT", "FIERCE_DEITY")]

# The manifest's rows (maker/runtime/manifest.py): the table and its record's size, and the numbers of all it can say
MANIFEST_INCLUDES = ["mod_maker.h", "z64item.h", "z64save.h"]
MANIFEST = [(k, k) for k in (
    "MOD_MAKER_TABLE_START", "sizeof(ModMakerStartRec)", "MOD_MAKER_START_ITEMS", "MOD_MAKER_START_AMMO",
    "MOD_MAKER_START_UPGRADES", "MOD_MAKER_START_EQUIPS", "ITEM_NONE", "SLOT_NONE", "ITEM_OCARINA_OF_TIME", "SLOT_OCARINA",
    *(f"{kind}_{s}" for s in SLOTS for kind in ("ITEM", "SLOT")), *(f"SLOT_BOTTLE_{n}" for n in range(1, 7)),
    *(f"ITEM_BOW_{s}" for s in ("FIRE", "ICE", "LIGHT")), *(f"ITEM_SWORD_{s}" for s in ("KOKIRI", "RAZOR", "GILDED")),
    *(f"EQUIP_VALUE_SWORD_{s}" for s in ("KOKIRI", "RAZOR", "GILDED")),
    *(f"{kind}_SHIELD_{s}" for s in ("HERO", "MIRROR") for kind in ("ITEM", "EQUIP_VALUE")),
    *(f"UPG_{u}" for u in ("QUIVER", "BOMB_BAG", "WALLET", "DEKU_STICKS", "DEKU_NUTS")),
    *(f"QUEST_SONG_{s}" for s in ("SONATA", "LULLABY", "BOSSA_NOVA", "ELEGY", "OATH", "TIME", "HEALING", "EPONA",
                                  "SOARING", "STORMS")), "QUEST_BOMBERS_NOTEBOOK",
    *(f"QUEST_REMAINS_{b}" for b in ("ODOLWA", "GOHT", "GYORG", "TWINMOLD")))]
