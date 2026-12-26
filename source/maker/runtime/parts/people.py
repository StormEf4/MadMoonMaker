"""
The runtime's people (maker/README.md, "People"): En_Maker_Person, the general person and signpost whose look, talk,
hours and shop are its records (MOD_MAKER_TABLE_PEOPLE, _TALKS, _HOURS, _SHOPS), started by the kit's new-actor as a
person with hours and a shop on a body of the game's (its row in every list the kit has: the actor table, its traits,
its size budget, its texts and its place flag) and its code the runtime's own
(maker/runtime/src/overlays/actors/ovl_En_Maker_Person/). Its looks are a palette of the game's own people, each its
object, skeleton and idle animation named by symbol from the decomp's object headers (nothing of them in the repo).
"""

import re
import sys
from pathlib import Path

ACTOR = "En_Maker_Person"
DIR = "src/overlays/actors/ovl_En_Maker_Person"
HEADER = f"{DIR}/z_en_maker_person.h"
# The defines new-actor and new-text wrote into its header (its texts' and Tatl's hint's ids), kept in a header of
# their own before the runtime's sources go over the one new-actor started
TEXTS = f"{DIR}/z_en_maker_person_texts.h"

# The looks' names, as the actor's header has them (EN_MAKER_PERSON_LOOK_<NAME>, its object
# EN_MAKER_PERSON_OBJECT_<NAME>): makerkit's "look" is one of these, lower case
LOOKS = ["MAN", "WOMAN", "CHILD", "OLD_WOMAN", "GORON", "ZORA", "DEKU", "SCHOLAR", "SIGN"]

# Each look's limb for each joint of the pose layer's (sLooks' rigs, the last list of each: mod_pose.h's order), by the
# names its source has: the editor's 3D view lays a person's move over its model with them (makerkit/acts.py)
JOINTS = 15


def rigs():
    text = (Path(__file__).resolve().parents[1] / DIR / "z_en_maker_person.c").read_text()
    table = text[text.index("sLooks[EN_MAKER_PERSON_LOOKS] = {"):]
    table = table[:table.index("\n};")]
    found = re.findall(r"\{((?:\s*(?:\w+_LIMB_\w+|0)\s*,){%d}\s*(?:\w+_LIMB_\w+|0)\s*)\} \}" % (JOINTS - 1), table)
    if len(found) != len(LOOKS):
        raise SystemExit(f"people: {len(found)} rigs in sLooks for {len(LOOKS)} looks")
    return {look: [n.strip() for n in rig.split(",")] for look, rig in zip(LOOKS, found)}


# What a talk record does (EN_MAKER_PERSON_DO_*)
DOS = ["END", "SAY", "ASK", "IF", "GIVE", "PAY", "SET", "CLEAR", "RUPEES", "HEAL", "SHOP"]

# The game's items a person gives or sells, by their GI_ names (makerkit's "give" and a shop item's "item"): their ids
# read from the build's own headers, and each one's get-item model on a shop's counter (its object and draw id) from
# the game's get-item table (MODELS). The project's own items are the items part's (ITEM_MOD_MAKER_*)
GIVES = [
    "GI_RUPEE_GREEN", "GI_RUPEE_BLUE", "GI_RUPEE_10", "GI_RUPEE_RED", "GI_RUPEE_PURPLE", "GI_RUPEE_SILVER",
    "GI_RUPEE_HUGE", "GI_WALLET_ADULT", "GI_WALLET_GIANT", "GI_RECOVERY_HEART", "GI_HEART_PIECE",
    "GI_HEART_CONTAINER", "GI_MAGIC_JAR_SMALL", "GI_MAGIC_JAR_BIG", "GI_BOMBS_5", "GI_BOMBS_10", "GI_BOMBS_20",
    "GI_DEKU_STICKS_1", "GI_BOMBCHUS_10", "GI_BOMB_BAG_20", "GI_BOMB_BAG_30", "GI_ARROWS_10", "GI_ARROWS_30",
    "GI_ARROWS_50", "GI_QUIVER_30", "GI_QUIVER_40", "GI_DEKU_NUTS_5", "GI_DEKU_NUTS_10", "GI_SHIELD_HERO",
    "GI_SHIELD_MIRROR", "GI_POWDER_KEG", "GI_MAGIC_BEANS", "GI_SWORD_KOKIRI", "GI_SWORD_RAZOR", "GI_SWORD_GILDED",
    "GI_HOOKSHOT", "GI_LENS_OF_TRUTH", "GI_PICTOGRAPH_BOX", "GI_BOMBERS_NOTEBOOK", "GI_POTION_RED_BOTTLE",
    "GI_BOTTLE", "GI_POTION_RED", "GI_POTION_GREEN", "GI_POTION_BLUE", "GI_MILK_BOTTLE", "GI_MILK", "GI_CHATEAU",
    "GI_MASK_DEKU", "GI_MASK_GORON", "GI_MASK_ZORA", "GI_MASK_CAPTAIN", "GI_MASK_GIANT", "GI_MASK_ALL_NIGHT",
    "GI_MASK_BUNNY", "GI_MASK_KEATON", "GI_MASK_GARO", "GI_MASK_ROMANI", "GI_MASK_CIRCUS_LEADER",
    "GI_MASK_POSTMAN", "GI_MASK_COUPLE", "GI_MASK_GREAT_FAIRY", "GI_MASK_GIBDO", "GI_MASK_DON_GERO",
    "GI_MASK_KAMARO", "GI_MASK_TRUTH", "GI_MASK_STONE", "GI_MASK_BREMEN", "GI_MASK_BLAST", "GI_MASK_SCENTS",
    "GI_MOONS_TEAR",
]


# Its overlay's size budget (tools/check_sizes.py: new-actor's line is a starting budget), raised on purpose with any of
# the game's models as a person's look: 27,792 bytes, about 7 KB of it the model kit (maker_model.inc.c, as the thing's:
# parts/things.py), set about 10% above that. Looked at: loaded once however many people a room has
BUDGET = ("    \"ovl_En_Maker_Person\": 30720,          # 27792 (27.1 KB): a person, any of the game's models with it;\n"
          "                                            # set by the maker's people part\n")


def commands(kit):
    kit.kit("new-actor", ACTOR, "--kind", "npc", "--schedule", "--shop",
            "--body", "OBJECT_DAIKU:object_daiku_Skel_00A850:object_daiku_Anim_002FA0", "--scale", "0.01",
            "--manual-by-kit", "part", "--about",
            "the Zelda maker's general person and signpost: its look, talk, hours and shop read from its records in "
            "the maker's pool")
    # Tatl's hint on any of the maker's people (the shopkeeper's new-actor wrote is for a shop only)
    kit.kit("new-text", "MOD_EN_MAKER_PERSON_HINT_PERSON", "One of the people of these parts.\\nWhy not have a word?",
            "--tatl-hint", "--header", HEADER, "--about", "the Zelda maker's people: Tatl's hint on one")
    defines = re.findall(r"^#define MOD_EN_MAKER_PERSON_(?:TEXT|HINT)_\w+[^\n]*$", kit.read(HEADER), re.M)
    if not any("HINT_PERSON" in d for d in defines):
        raise SystemExit(f"people: no MOD_EN_MAKER_PERSON_HINT_PERSON among {HEADER}'s defines")
    kit.write(TEXTS, "// Written by maker/runtime/parts/people.py: the ids tools/kit.py new-actor and new-text gave\n"
                     "// En_Maker_Person's texts and Tatl's hint on it (their messages in assets/text/mod_message_data.h)\n"
                     "#ifndef Z_EN_MAKER_PERSON_TEXTS_H\n#define Z_EN_MAKER_PERSON_TEXTS_H\n\n" +
                     "\n".join(defines) + "\n\n#endif\n")


# The get-item models of GIVES, as the game's get-item table pairs them (z_player.c's sGetItemTable, read by the kit's
# tools/check_shops.py): defines the manifest reads (EN_MAKER_PERSON_GIVE_OBJECT_<GI>, _GID_<GI>), so makerkit writes
# each game item's model into a shop's record and the counter draws it (ModShop_Draw)
MODELS = f"{DIR}/z_en_maker_person_models.h"
# The game's swords have none there: their models are the blade registry's to name (tools/check_blades.py: its laid
# looks), so a sword stands on no counter (makerkit writes no model for an item the manifest has none for)
SWORDS = [g for g in GIVES if g.startswith("GI_SWORD_")]


def edits(kit):
    kit.sub("tools/check_sizes.py", r'^ *"ovl_En_Maker_Person": [^\n]*\n', lambda m: BUDGET)
    sys.path.insert(0, str(kit.path("tools")))
    from check_shops import get_item_table  # noqa: E402 (the kit's reading of the game's get-item table)

    table = get_item_table(kit.path("decomp"))
    missing = [g for g in GIVES if g not in table]
    if missing:
        raise SystemExit(f"people: {', '.join(missing)} not in the game's get-item table")
    lines = []
    for g in GIVES:
        if g in SWORDS:
            continue
        obj, gid = table[g]
        lines += [f"#define EN_MAKER_PERSON_GIVE_OBJECT_{g} {obj}", f"#define EN_MAKER_PERSON_GIVE_GID_{g} {gid}"]
    kit.write(MODELS, "// Written by maker/runtime/parts/people.py from the game's get-item table (z_player.c's sGetItemTable):\n"
                      "// the get-item model (its object and draw id) of each game item a maker's person gives or sells, for the\n"
                      "// manifest (makerkit writes them into a shop's records: its counter draws them)\n"
                      "#ifndef Z_EN_MAKER_PERSON_MODELS_H\n#define Z_EN_MAKER_PERSON_MODELS_H\n\n" +
                      "\n".join(lines) + "\n\n#endif\n")


# The manifest's rows (maker/runtime/manifest.py): its actor's id, its records' sizes, its looks and their objects,
# what a talk record does, its limits, the items by name, and where the play test reads it
MANIFEST_INCLUDES = ["overlays/actors/ovl_En_Maker_Person/z_en_maker_person.h",
                     "overlays/actors/ovl_En_Maker_Person/z_en_maker_person_models.h"] + [
                         f"assets/objects/object_{n}/object_{n}.h" for n in
                         ("daiku", "ah", "ma1", "bba", "oF1d_map", "zo", "dnt", "mk")]
MANIFEST = (
    [("ACTOR_EN_MAKER_PERSON", "ACTOR_EN_MAKER_PERSON")] +
    [(f"sizeof({s})", f"sizeof({s})") for s in ("ModMakerPersonRec", "ModMakerTalkRec", "ModMakerHoursRec",
                                                "ModMakerShopRec")] +
    [(f"EN_MAKER_PERSON_LOOK_{n}", f"EN_MAKER_PERSON_LOOK_{n}") for n in LOOKS] +
    [(f"EN_MAKER_PERSON_OBJECT_{n}", f"EN_MAKER_PERSON_OBJECT_{n}") for n in LOOKS] +
    [(f"EN_MAKER_PERSON_RIG_{look}_{j}", limb) for look, rig in rigs().items() for j, limb in enumerate(rig)] +
    [(f"EN_MAKER_PERSON_DO_{n}", f"EN_MAKER_PERSON_DO_{n}") for n in DOS] +
    [(k, k) for k in ("EN_MAKER_PERSON_LOOKS", "EN_MAKER_PERSON_LOOK_MODEL", "EN_MAKER_PERSON_TALK_MAX", "EN_MAKER_PERSON_CONDS",
                      "EN_MAKER_PERSON_FLAGS", "EN_MAKER_PERSON_HOURS_MAX", "EN_MAKER_PERSON_POINTS",
                      "EN_MAKER_PERSON_DONE", "EN_MAKER_PERSON_HEAL_MAX", "EN_MAKER_PERSON_RUPEES_MAX",
                      "MODSHOP_STOCK_MAX", "MODSCHEDULE_DAY_1", "MODSCHEDULE_DAY_2", "MODSCHEDULE_DAY_3", "GID_NONE",
                      "GI_MAX")] +
    [(g, g) for g in GIVES] +
    [(f"EN_MAKER_PERSON_GIVE_{k}_{g}", f"EN_MAKER_PERSON_GIVE_{k}_{g}") for g in GIVES if g not in SWORDS
     for k in ("OBJECT", "GID")] +
    [(f"offsetof(EnMakerPerson, {f})", f"offsetof(EnMakerPerson, {f})")
     for f in ("rec", "ready", "here", "steps", "start", "lineCount", "stockCount", "hourCount", "talk.state",
               "talk.line", "talk.text", "lines", "talking", "turns", "headRot", "shop.offered", "stock",
               "schedule.walking", "actFrame", "actPart", "act")] +
    [(f"sizeof({s})", f"sizeof({s})") for s in ("ModTalkLine", "ModShopItem")] +
    [(f"offsetof(ModShopItem, {f})", f"offsetof(ModShopItem, {f})") for f in ("item", "object", "drawId")]
)

# The play test's people route (tools/playtest/route_parts/maker_people.py: maker/projects/people.json's)
ROUTE_PARTS = ["maker_people.py"]
