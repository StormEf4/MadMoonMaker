"""
The runtime's things (maker/README.md, "What the core gives every part"): En_Maker_Thing, the general thing whose
shape, motion and touch are its record (MOD_MAKER_TABLE_THINGS), started by the kit's new-actor (its row in every list
the kit has) and its code the runtime's own (maker/runtime/src/overlays/actors/ovl_En_Maker_Thing/).
"""


def commands(kit):
    kit.kit("new-actor", "En_Maker_Thing", "--kind", "prop", "--plain", "--manual-by-kit", "part", "--about",
            "the Zelda maker's general thing: its shape, motion and touch read from its record in the maker's pool")


# Its overlay's size budget (tools/check_sizes.py: new-actor's line is a starting budget), raised on purpose with the
# game's models: 11,600 bytes, about 8 KB of it the model kit (maker/runtime/src/kit/maker_model.inc.c: a model's record
# read, its animation, its faces and colours, lists, skeletons, the matrices an actor gives (grown Zelda's hair), Link's
# body and Epona's skin drawn, and the crystal in place of one of Ocarina's that isn't filled in) and its motions, set
# about 10% above that. Looked at: loaded once however many things stand in a room, and the smoke test's rooms of
# models leave the actors' heap over 1,500 KB
BUDGET = ("    \"ovl_En_Maker_Thing\": 14336,           # 13136 (12.8 KB): the general thing, any of the game's models,\n"
          "                                            # with what it does, its way along a path and what moves on a flag;\n"
          "                                            # set by the maker's things part\n")


def edits(kit):
    kit.sub("tools/check_sizes.py", r'^ *"ovl_En_Maker_Thing": [^\n]*\n', lambda m: BUDGET)


# The manifest's rows (maker/runtime/manifest.py): its actor's id and its record's size
MANIFEST_INCLUDES = ["overlays/actors/ovl_En_Maker_Thing/z_en_maker_thing.h"]
MANIFEST = [(k, k) for k in (
    "ACTOR_EN_MAKER_THING", "sizeof(ModMakerThingRec)", "offsetof(EnMakerThing, rec)", "offsetof(EnMakerThing, hidden)",
    "offsetof(EnMakerThing, touches)", "offsetof(EnMakerThing, struck)", "offsetof(EnMakerThing, solidOn)",
    "offsetof(EnMakerThing, model.ready)", "offsetof(EnMakerThing, model.skin.skelAnime.curFrame)",
    "offsetof(EnMakerThing, gone)", "offsetof(EnMakerThing, point)", "EN_MAKER_THING_MOTION_MAX",
    "EN_MAKER_THING_ON_MAX",
    "sizeof(ModMakerModelRec)", "MOD_MAKER_TABLE_MODELS", "MAKER_MODEL_LISTS_MAX", "MAKER_MODEL_SEGMENTS")]

# Its play test (maker/projects/moves.json): what moves, with the switches and rules that move it
ROUTE_PARTS = ["maker_moves.py"]
