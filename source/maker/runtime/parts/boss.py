"""
The runtime's boss (maker/README.md, "The boss"): Boss_Maker, a boss fought in a room of a project's scene, on the boss
kit (docs/boss-kit.md, "A fight in a room"), whose body, health, phases, title, music, reward and attacks are its record
(MOD_MAKER_TABLE_BOSSES), its body's and its cards' (MOD_MAKER_TABLE_BODIES and _CARDS: the maker's fighting kit's,
maker/runtime/src/kit/maker_fight.inc.c, shared with the creatures'). Started by the kit's new-actor (--kind room_boss: its row in every list the kit has, its seal
line, its encounter-free traits) and its code the runtime's own (maker/runtime/src/overlays/actors/ovl_Boss_Maker/).
"""


def commands(kit):
    kit.kit("new-actor", "Boss_Maker", "--kind", "room_boss", "--plain", "--manual-by-kit", "part", "--about",
            "the Zelda maker's boss: its look, health, phases, title, music, reward and its attacks (a deck of cards) "
            "read from its record in the maker's pool")


# Its overlay's size budget, raised on purpose with the maker's fighting kit (Dec 22, 2026: any model as its body, and
# fourteen kinds of card where it had five): 64,952 bytes, of which the boss kit's room boss is about 30 KB, the pieces
# the cards play (the steer, hazards, shots, warn, target, grab, beam, orbs and bolts kits) and the model kit the rest.
# An overlay of a boss's, in a maker scene's room only, and the meter counts it
BUDGET = "".join(line + "\n" for line in (
    "    \"ovl_Boss_Maker\": 70656,                # 67456 (65.9 KB): the maker's boss: the room boss's kits,",
    "                                            # and the maker's fighting kit (its body, any model; its cards and",
    "                                            # the boss kit's pieces they play); set by the maker's boss part"))


def edits(kit):
    kit.sub("tools/check_sizes.py", r'^ *"ovl_Boss_Maker": [^\n]*\n', lambda m: BUDGET)


# The manifest's rows (maker/runtime/manifest.py): its actor's id, its records' sizes, its looks', orders' and cards'
# numbers, and where in it the play test reads its state (never an offset by hand)
MANIFEST_INCLUDES = ["overlays/actors/ovl_Boss_Maker/z_boss_maker.h"]
# What its bodies' voices say (makerkit/fighters.py's VOICES: a test holds the two together)
VOICES = (
    "AMOS_VOICE AMOS_WALK AMOS_WAVE ANSATSUSYA_DAMAGE ANSATSUSYA_DEAD ANSATSUSYA_LAUGH ANSATSUSYA_SKIP BIMOS_AIM "
    "BOSU_ATTACK BOSU_DAMAGE BOSU_DEAD_VOICE BOSU_LAUGH_DEMO BUBLE_BITE BUBLE_DAMAGE BUBLE_DEAD BUBLE_LAUGH "
    "DAIOCTA_DAMAGE DAIOCTA_DEAD2 DAIOCTA_LAND DAIOCTA_REVERSE DEKU_DAMAGE DEKU_DEAD DEKU_MOUTH DEKU_WAKEUP "
    "DODO_J_CRY DODO_J_DAMAGE DODO_J_DEAD DODO_J_TAIL EYEGOLE_ATTACK EYEGOLE_DAMAGE EYEGOLE_DEAD EYEGOLE_STAND "
    "FALL_AIM FALL_CATCH FALL_DAMAGE FFLY_ATTACK FFLY_DEAD FLOORMASTER_SM_DEAD INBOSS_DAMAGE_OLD INBOSS_DEAD_OLD "
    "INBOSS_ROAR_OLD IRONNACK_ARMOR_HIT IRONNACK_DAMAGE IRONNACK_DEAD IRONNACK_PULLOUT IRONNACK_SWING_AXE "
    "KAICHO_ATTACK KAICHO_CRY KAICHO_DEAD KOUME_DAMAGE KOUME_DAMAGE2 KOUME_LAUGH NUTS_DAMAGE NUTS_DEAD "
    "NUTS_THROW NUTS_UP OCTAROCK_DEAD1 OCTAROCK_DEAD2 OCTAROCK_JUMP PIRATE_ATTACK PIRATE_DAMAGE PIRATE_DEAD "
    "PIRATE_SHOUT PO_DAMAGE PO_DEAD PO_LAUGH PO_LAUGH2 REDEAD_AIM REDEAD_CRY REDEAD_DAMAGE REDEAD_DEAD "
    "RIVA_DAMAGE RIVA_DEAD RIVA_MOVE RIZA_ATTACK RIZA_CRY RIZA_DAMAGE RIZA_DEAD SLIME_DAMAGE SLIME_DEAD "
    "SLIME_JUMP1 SLIME_SURFACE STALKIDS_SURPRISED STALKID_APPEAR STALKID_ATTACK STALKID_DAMAGE STALKID_DEAD "
    "STALTU_DAMAGE STALTU_DEAD STALTU_LAUGH STALTU_UP TEKU_DAMAGE TEKU_DEAD TEKU_JUMP TWINROBA_SHOOT_VOICE "
    "WIZ_DAMAGE WIZ_DEAD WIZ_LAUGH WIZ_VOICE WOLFOS_ATTACK WOLFOS_CRY WOLFOS_DAMAGE WOLFOS_DEAD YASE_ATTACK_W "
    "YASE_DAMAGE YASE_DEAD_VOICE YASE_LAUGH_K").split()
MANIFEST = [(e, e) for e in (
    "ACTOR_BOSS_MAKER", "sizeof(ModMakerBossRec)", "sizeof(ModMakerCardRec)", "sizeof(BossMaker)",
    "BOSS_MAKER_PHASES", "BOSS_MAKER_PHASE_CARDS", "sizeof(ModMakerBodyRec)",
    "BOSS_MAKER_ORDER_TURN", "BOSS_MAKER_ORDER_RANDOM", "BOSS_MAKER_DECK_MAX",
    *(f"MAKER_CARD_{k}" for k in ("CHARGE", "SLAM", "VOLLEY", "SUMMON", "GRAB", "SWIPE", "SPIN", "BEAM", "BREATH",
                                  "RAIN", "BURROW", "ORBS", "VANISH", "REST")),
    "MAKER_FINISH_THROW", "MAKER_FINISH_CRUSH", "MAKER_SPREAD_STREAM", "MAKER_SPREAD_FAN", "MAKER_SPREAD_RING",
    *(f"MAKER_ELEMENT_{k}" for k in ("PLAIN", "FIRE", "ICE", "SHOCK", "LIGHT", "DARK", "POISON", "WATER")),
    *(f"MAKER_WEAPON_{k}" for k in ("BLADE", "ARROW", "FIRE", "ICE", "LIGHT", "BOMB", "NUT", "HOOKSHOT", "GORON",
                                    "ZORA", "DEKU", "OTHER")),
    *(f"MAKER_ARMOUR_{k}" for k in ("NONE", "OPENING", "DOWN", "FRONT")),
    *(f"MAKER_POSE_{k}" for k in ("STAND", "WALK", "WINDUP", "ATTACK", "JUMP", "ROAR", "HURT", "DOWN", "DIE", "REST")),
    "MAKER_BODY_DIPS", "MAKER_BODY_BOBS", "MAKER_BODY_TAIL_MAX",
    "MOD_STEER_STAND", "MOD_STEER_CHASE", "MOD_STEER_KEEP_RANGE", "MOD_STEER_CIRCLE", "MOD_STEER_FLEE",
    "MOD_CAN_HEAL", "MOD_CAN_RESTORE_MAGIC", "MOD_IS_MASK", "MOD_CAN_EXPLODE",
    "BOSS_MAKER_STATE_WAIT", "BOSS_MAKER_STATE_INTRO", "BOSS_MAKER_STATE_FIGHT", "BOSS_MAKER_STATE_BEATEN",
    "BOSS_MAKER_STATE_REWARD", "NA_BGM_DISABLED", "MODBOSS_SEAL_EXITS_MAX",
    "offsetof(BossMaker, rec)", "offsetof(BossMaker, cards)", "offsetof(BossMaker, state)",
    "offsetof(BossMaker, f.body.ready)", "offsetof(BossMaker, titleShown)", "offsetof(BossMaker, musicStarted)",
    "offsetof(BossMaker, phaseSeen)", "offsetof(BossMaker, f.card)", "offsetof(BossMaker, f.dealt)",
    "offsetof(BossMaker, phaseChanges)", "offsetof(BossMaker, hp.health)", "offsetof(BossMaker, hp.max)",
    "offsetof(BossMaker, hp.phase)", "offsetof(BossMaker, hp.invincible)", "offsetof(BossMaker, f.minions.count)",
    "offsetof(BossMaker, fight.continuePos)", "offsetof(BossMaker, f.move.step)", "offsetof(BossMaker, rewardsOut)",
    "offsetof(BossMaker, room.sealed)", "offsetof(BossMaker, room.holding)",
    "offsetof(BossMaker, reward.heartOut)", "offsetof(BossMaker, reward.warpOut)", "offsetof(BossMaker, deckCount)",
    "offsetof(BossMaker, f.grabs)", "offsetof(BossMaker, f.grabsFreed)", "offsetof(BossMaker, f.grabsEnded)",
    "offsetof(BossMaker, f.grab.holding)", "offsetof(BossMaker, f.grab.timer)", "offsetof(BossMaker, fight.rules.refuse)",
    "offsetof(BossMaker, f.actTimer)", "offsetof(BossMaker, f.down)", "offsetof(BossMaker, f.downs)",
    "offsetof(BossMaker, f.open)", "offsetof(BossMaker, f.returned)", "offsetof(BossMaker, f.clangs)",
    "offsetof(BossMaker, f.body.pose)", "offsetof(BossMaker, f.body.hidden)", "offsetof(BossMaker, f.body.raise)")]

# The play test's boss route (tools/playtest/route_parts/maker_boss.py: maker_boss, projects/boss.json's)
ROUTE_PARTS = ["maker_boss.py"]
MANIFEST += [(f"NA_SE_EN_{v}", f"NA_SE_EN_{v}") for v in VOICES]
