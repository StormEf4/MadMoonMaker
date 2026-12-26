"""
The runtime's creatures (maker/README.md, "Creatures"): En_Maker_Creature, an enemy drawn as any model of either game's,
whose health, moves, armour and attacks are its record (MOD_MAKER_TABLE_CREATURES), its body's and its cards'
(MOD_MAKER_TABLE_BODIES and _CARDS: the maker's fighting kit's, shared with the boss's). Started by the kit's new-actor
(--kind enemy: its row in every list the kit has) and its code the runtime's own
(maker/runtime/src/overlays/actors/ovl_En_Maker_Creature/).
"""


def commands(kit):
    kit.kit("new-actor", "En_Maker_Creature", "--kind", "enemy", "--plain", "--manual-by-kit", "part", "--about",
            "the Zelda maker's creature: an enemy drawn as any of the games' models, its health, moves, armour and "
            "attacks read from its records in the maker's pool")


# Its overlay's size budget, set about 5% above its size as it was built: one overlay for every kind of creature a
# project has, in a room of a maker scene that has one, and the meter counts it. About 35 KB of it is the maker's
# fighting kit (the model kit, and the boss kit's pieces its cards play), the rest the enemy template's
BUDGET = "".join(line + "\n" for line in (
    "    \"ovl_En_Maker_Creature\": 52736,       # 50160 (49 KB): the maker's creature: the enemy template's kits and the",
    "                                            # maker's fighting kit (its body, any model; its cards and the boss",
    "                                            # kit's pieces they play); set by the maker's creatures part"))


def edits(kit):
    kit.sub("tools/check_sizes.py", r'^ *"ovl_En_Maker_Creature": [^\n]*\n', lambda m: BUDGET)


MANIFEST_INCLUDES = ["overlays/actors/ovl_En_Maker_Creature/z_en_maker_creature.h"]
MANIFEST = [(e, e) for e in (
    "ACTOR_EN_MAKER_CREATURE", "sizeof(ModMakerCreatureRec)", "sizeof(EnMakerCreature)", "CREATURE_CARDS",
    "CREATURE_IDLE_STAND", "CREATURE_IDLE_WANDER", "CREATURE_IDLE_BURIED", "CREATURE_IDLE_PATROL",
    "CREATURE_CATCHES", "CREATURE_NO_PATH", "CREATURE_STATE_CAUGHT",
    "CREATURE_LENS", "CREATURE_HOPS", "CREATURE_STEADY", "CREATURE_BURSTS",
    "CREATURE_STATE_IDLE", "CREATURE_STATE_HUNT", "CREATURE_STATE_FLINCH", "CREATURE_STATE_RETURN",
    "CREATURE_STATE_DYING",
    "offsetof(EnMakerCreature, rec)", "offsetof(EnMakerCreature, cards)", "offsetof(EnMakerCreature, state)", "offsetof(EnMakerCreature, blows)",
    "offsetof(EnMakerCreature, hp.health)", "offsetof(EnMakerCreature, f.card)", "offsetof(EnMakerCreature, f.dealt)",
    "offsetof(EnMakerCreature, f.down)", "offsetof(EnMakerCreature, f.downs)",
    "offsetof(EnMakerCreature, f.body.ready)", "offsetof(EnMakerCreature, f.body.pose)",
    "offsetof(EnMakerCreature, f.body.hidden)", "offsetof(EnMakerCreature, f.clangs)")]
