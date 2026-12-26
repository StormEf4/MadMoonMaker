#ifndef MOD_BOSS_NAMES_H
#define MOD_BOSS_NAMES_H

/**
 * Mod: the boss kit's names for the kit's general pieces, one place. A trigger, a flag, a condition, a room, an
 * actor spawned, found or kept, a reward, what hit an actor, its health, stuns, parts, blows, attacks, tells, steering,
 * effects and Tatl's hint work for any actor, not only a boss: their functions and constants are defined under their
 * general names (ModTrigger_Circle, MOD_FLAG_SAVED, ModCond_Check, ModRoom_Seal, ModActor_Spawn, ModHurt_Read,
 * ModHealth_Init, ModStrike, ModSteer_Update, ModWarn_Place...: mod_boss_spawn.h, mod_boss_room.h, mod_boss_combat.h,
 * mod_boss_link.h, mod_boss_terrain.h, mod_boss_rules.h, mod_boss_show.h and the overlay kits in src/kit/), and
 * everything that isn't a boss uses those (an event mod_event.h, an enemy mod_enemy.h, a person mod_talk.h). A boss
 * reads as it always has: these are its names for the same things, macros only (no code, no symbol of their own: the
 * ROM is the same either way). What's truly a boss's (its fight, its theme, its encounter line, its cutscene gate,
 * ModBossTrigger_ForCutscene's boss gate, a condition's boss tests MODBOSSCOND_STAGE and _NOT_BEATEN,
 * ModBossCond_Check with a boss's id, ModBossRoom_Init without the side gate) keeps its ModBoss name and has no
 * general one.
 *
 * The types are the one exception: the structs keep their boss names (ModBossTrigger, ModBossHurt, ModBossSteer...)
 * and their general names are typedefs of them, in mod_event.h (ModTrigger, ModFlag, ModCond, ModRoom, ModSpawns) and
 * mod_enemy.h (ModHurt, ModHealth, ModStatus, ModParts, ModHitbox, ModHit, ModGrab, ModAttacks, ModAttack, ModStep,
 * ModMove, ModWarn, ModLobs, ModHazards, ModDeath, ModSteer, ModHome, ModTarget, ModTrail, ModWaterFx). IDO lays out
 * a file's static .bss by how many typedefs come before it: the 25 typedefs taken out of the files that include those
 * headers moved z_mod_place.c's statics (its .bss 0x230 to 0x240) and the code segment's, and the ROM wasn't the same.
 *
 * Every kit header includes this one. New code that isn't a boss's uses the general names; a new general piece is
 * defined under its general name, and a line here gives it its boss name. tools/kit.py templates reads the lines here
 * (each `#define BOSS GENERAL`, in its part) and the typedefs of mod_event.h and mod_enemy.h, and compiles every
 * general name once, so a line whose piece is gone fails check.sh: part 1's in a file that includes mod_event.h, part
 * 2's in one that includes mod_enemy.h, part 3's in one that includes mod_talk.h.
 */

// =====================================================================================================================
// Part 1: for puzzles and events (mod_event.h)

// ---------------------------------------------------------------------------------------------------------------------
// Triggers (ModTrigger: mod_boss_spawn.h)

#define MODBOSS_TRIGGER_CIRCLE MOD_TRIGGER_CIRCLE
#define MODBOSS_TRIGGER_BOX MOD_TRIGGER_BOX
#define MODBOSS_TRIGGER_LINE MOD_TRIGGER_LINE
#define MODBOSS_TRIGGER_FLAG MOD_TRIGGER_FLAG
#define MODBOSS_TRIGGER_ROOM MOD_TRIGGER_ROOM
#define MODBOSS_TRIGGER_MATERIAL MOD_TRIGGER_MATERIAL
#define MODBOSS_TRIGGER_SONG MOD_TRIGGER_SONG
#define MODBOSS_TRIGGER_TALKED MOD_TRIGGER_TALKED
#define MODBOSS_TRIGGER_CS_ENDED MOD_TRIGGER_CS_ENDED
#define MODBOSS_TRIGGER_TIMER MOD_TRIGGER_TIMER
#define ModBossTrigger_Circle ModTrigger_Circle
#define ModBossTrigger_Box ModTrigger_Box
#define ModBossTrigger_Line ModTrigger_Line
#define ModBossTrigger_Flag ModTrigger_Flag
#define ModBossTrigger_Set ModTrigger_Set
#define ModBossTrigger_Update ModTrigger_Update
#define ModBossTrigger_Reset ModTrigger_Reset

// ---------------------------------------------------------------------------------------------------------------------
// Flags (ModFlag: mod_boss_spawn.h)

#define MODBOSS_FLAG_NONE MOD_FLAG_NONE
#define MODBOSS_FLAG_SWITCH MOD_FLAG_SWITCH
#define MODBOSS_FLAG_CLEARED MOD_FLAG_CLEARED
#define MODBOSS_FLAG_CHEST MOD_FLAG_CHEST
#define MODBOSS_FLAG_COLLECTIBLE MOD_FLAG_COLLECTIBLE
#define MODBOSS_FLAG_WEEK MOD_FLAG_WEEK
#define MODBOSS_FLAG_SAVED MOD_FLAG_SAVED
#define MODBOSS_FLAG_BYTE MOD_FLAG_BYTE
#define ModBossFlag_Get ModFlag_Get
#define ModBossFlag_Set ModFlag_Set
#define ModBossFlag_Clear ModFlag_Clear

// ---------------------------------------------------------------------------------------------------------------------
// When and where (ModCond: mod_boss_spawn.h)

#define MODBOSSCOND_ANY_SCENE MODCOND_ANY_SCENE
#define MODBOSSCOND_VARIANTS MODCOND_VARIANTS
#define MODBOSSCOND_ANY_LAYER MODCOND_ANY_LAYER
#define MODBOSSCOND_FINAL_HOURS MODCOND_FINAL_HOURS
#define MODBOSSCOND_NOT_FINAL_HOURS MODCOND_NOT_FINAL_HOURS
#define MODBOSSCOND_ROOM MODCOND_ROOM
#define MODBOSSCOND_SPAWN MODCOND_SPAWN
#define MODBOSSCOND_ITEM MODCOND_ITEM
#define MODBOSSCOND_NOT_ITEM MODCOND_NOT_ITEM
#define MODBOSSCOND_ITEM_ON MODCOND_ITEM_ON
#define MODBOSSCOND_BLADE_FLAT MODCOND_BLADE_FLAT
#define MODBOSSCOND_BLADE_ANY MODCOND_BLADE_ANY
#define ModBoss_HalfDayBit ModCond_HalfDay

// ---------------------------------------------------------------------------------------------------------------------
// Rooms (ModRoom: mod_boss_room.h)

#define MODBOSS_SEAL_WAYS MOD_SEAL_WAYS
#define MODBOSS_SEAL_EXITS MOD_SEAL_EXITS
#define MODBOSS_SEAL_FIGHT MOD_SEAL_FIGHT
#define MODBOSS_SEAL_CLEAR MOD_SEAL_CLEAR
#define MODBOSS_SEAL_ALL MOD_SEAL_ALL
#define ModBossRoom_Update ModRoom_Update
#define ModBossRoom_Destroy ModRoom_Destroy
#define ModBossRoom_Seal ModRoom_Seal
#define ModBossRoom_Unseal ModRoom_Unseal
#define ModBossRoom_Draw ModRoom_Draw
#define ModBossRoom_ClipLine ModRoom_ClipLine
#define ModBossRoom_HoldClear ModRoom_HoldClear
#define ModBossRoom_Clear ModRoom_Clear
#define ModBoss_RoomsSettled ModRoom_Settled

// ---------------------------------------------------------------------------------------------------------------------
// Actors spawned, found and kept, a room's adds (ModSpawns), the game's objects (mod_boss_spawn.h, mod_boss_room.h)

#define MODBOSS_SPAWN_ALL_ROOMS MOD_SPAWN_ALL_ROOMS
#define MODBOSS_SPAWN_NO_CULL MOD_SPAWN_NO_CULL
#define MODBOSS_SPAWN_NOT_ENEMY MOD_SPAWN_NOT_ENEMY
#define ModBoss_Spawn ModActor_Spawn
#define ModBoss_SpawnInRoom ModActor_SpawnInRoom
#define ModBoss_Find ModActor_Find
#define ModBoss_FindParams ModActor_FindParams
#define MODBOSS_FIND_DRAWN MOD_FIND_DRAWN
#define ModBoss_ClaimUniqueParams ModActor_ClaimUniqueParams
#define ModBoss_ActorAlive ModActor_Alive
#define ModBoss_ClaimUnique ModActor_ClaimUnique
#define ModBoss_Persist ModActor_Persist
#define MODBOSS_MINIONS_MAX MOD_SPAWNS_MAX
#define ModBossMinions_Spawn ModSpawns_Spawn
#define ModBossMinions_Update ModSpawns_Update
#define ModBossMinions_KillAll ModSpawns_KillAll
#define ModBoss_RequestObject ModObject_Request
#define ModBoss_RequestObjectEx ModObject_RequestEx
#define ModBoss_ObjectReady ModObject_Ready

// ---------------------------------------------------------------------------------------------------------------------
// Rewards (ModReward: mod_boss_room.h)

#define ModBoss_SpawnChest ModReward_Chest
#define ModBoss_DropSpread ModReward_Drops
#define ModBoss_OfferItem ModReward_Offer

// ---------------------------------------------------------------------------------------------------------------------
// What a frozen actor can't see (ModNote: mod_boss_spawn.h)

#define ModBoss_TakeSong ModNote_Song
#define ModBoss_TakeTalk ModNote_Talk
#define ModBoss_TakeCutsceneEnd ModNote_CutsceneEnd

// ---------------------------------------------------------------------------------------------------------------------
// A cutscene that isn't a boss's (ModEvent: mod_boss_rules.h)

#define ModBoss_CanStartSideCutscene ModEvent_CanStartCutscene

// =====================================================================================================================
// Part 2: for fighting (mod_enemy.h)

// ---------------------------------------------------------------------------------------------------------------------
// What hit it (ModHurt: mod_boss_combat.h)

#define MODBOSS_HURT_NONE MOD_HURT_NONE
#define MODBOSS_HURT_HIT MOD_HURT_HIT
#define MODBOSS_HURT_CLANG MOD_HURT_CLANG
#define MODBOSS_SRC_OTHER MOD_SRC_OTHER
#define MODBOSS_SRC_SWORD MOD_SRC_SWORD
#define MODBOSS_SRC_GREAT_FAIRY MOD_SRC_GREAT_FAIRY
#define MODBOSS_SRC_KATANA MOD_SRC_KATANA
#define MODBOSS_SRC_SPIN MOD_SRC_SPIN
#define MODBOSS_SRC_FIERCE_DEITY MOD_SRC_FIERCE_DEITY
#define MODBOSS_SRC_BEAM MOD_SRC_BEAM
#define MODBOSS_SRC_ARROW MOD_SRC_ARROW
#define MODBOSS_SRC_FIRE_ARROW MOD_SRC_FIRE_ARROW
#define MODBOSS_SRC_ICE_ARROW MOD_SRC_ICE_ARROW
#define MODBOSS_SRC_LIGHT_ARROW MOD_SRC_LIGHT_ARROW
#define MODBOSS_SRC_NUT MOD_SRC_NUT
#define MODBOSS_SRC_EXPLOSION MOD_SRC_EXPLOSION
#define MODBOSS_SRC_KEG MOD_SRC_KEG
#define MODBOSS_SRC_GORON MOD_SRC_GORON
#define MODBOSS_SRC_ZORA MOD_SRC_ZORA
#define MODBOSS_SRC_BARRIER MOD_SRC_BARRIER
#define MODBOSS_SRC_DEKU MOD_SRC_DEKU
#define MODBOSS_SRC_HOOKSHOT MOD_SRC_HOOKSHOT
#define MODBOSS_SRC_MIRROR MOD_SRC_MIRROR
#define MODBOSS_SRC_MASTER MOD_SRC_MASTER
#define MODBOSS_SRC_MASTER_AWAKENED MOD_SRC_MASTER_AWAKENED
#define ModBossHurt_Read ModHurt_Read
#define ModBoss_HitSource ModHit_Source
#define ModBoss_SetHurtBody ModHurt_SetBody

// ---------------------------------------------------------------------------------------------------------------------
// The damage table (mod_boss_combat.h)

#define gModBossDamageTable gModDamageTable
#define MODBOSS_DMG_IMMUNE MOD_DMG_IMMUNE
#define MODBOSS_DMG_X1 MOD_DMG_X1
#define MODBOSS_DMG_X2 MOD_DMG_X2
#define MODBOSS_DMG_HALF MOD_DMG_HALF
#define MODBOSS_DMG_QUARTER MOD_DMG_QUARTER
#define MODBOSS_DMG_X3 MOD_DMG_X3
#define MODBOSS_DMG_X4 MOD_DMG_X4
#define MODBOSS_DMGEFF_NONE MOD_DMGEFF_NONE
#define MODBOSS_DMGEFF_STUN MOD_DMGEFF_STUN
#define MODBOSS_DMGEFF_FIRE MOD_DMGEFF_FIRE
#define MODBOSS_DMGEFF_FREEZE MOD_DMGEFF_FREEZE
#define MODBOSS_DMGEFF_LIGHT MOD_DMGEFF_LIGHT
#define MODBOSS_DMGEFF_SHOCK MOD_DMGEFF_SHOCK
#define MODBOSS_DMGEFF_CLANG MOD_DMGEFF_CLANG
#define MODBOSS_AC_DMGFLAGS MOD_AC_DMGFLAGS
#define MODBOSS_AC_DMGFLAGS_LIGHT MOD_AC_DMGFLAGS_LIGHT

// ---------------------------------------------------------------------------------------------------------------------
// Health (ModHealth: mod_boss_combat.h)

#define MODBOSS_PHASES_MAX MODHEALTH_PHASES_MAX
#define MODBOSSHEALTH_HIT MODHEALTH_HIT
#define MODBOSSHEALTH_STAGGER MODHEALTH_STAGGER
#define MODBOSSHEALTH_PHASE MODHEALTH_PHASE
#define MODBOSSHEALTH_DEFEAT MODHEALTH_DEFEAT
#define ModBossHealth_Init ModHealth_Init
#define ModBossHealth_TakeHit ModHealth_TakeHit
#define ModBossHealth_Hurt ModHealth_Hurt
#define ModBossHealth_Update ModHealth_Update
#define ModBossHealth_Fraction ModHealth_Fraction

// ---------------------------------------------------------------------------------------------------------------------
// Stuns, burns and ice (ModStatus: mod_boss_combat.h)

#define MODBOSSSTATUS_CANT_ACT MODSTATUS_CANT_ACT
#define ModBossStatus_Init ModStatus_Init
#define ModBossStatus_Apply ModStatus_Apply
#define ModBossStatus_Update ModStatus_Update
#define ModBossStatus_Draw ModStatus_Draw

// ---------------------------------------------------------------------------------------------------------------------
// A body of many parts (ModParts: mod_boss_combat.h)

#define MODBOSS_PARTS_MAX MOD_PARTS_MAX
#define MODBOSS_PART_OFF MOD_PART_OFF
#define MODBOSS_PART_BODY MOD_PART_BODY
#define MODBOSS_PART_WEAK MOD_PART_WEAK
#define MODBOSS_PART_ARMOR MOD_PART_ARMOR
#define MODBOSS_PART_SHOCK MOD_PART_SHOCK
#define ModBossParts_Init ModParts_Init
#define ModBossParts_Destroy ModParts_Destroy
#define ModBossParts_Set ModParts_Set
#define ModBossParts_Update ModParts_Update

// ---------------------------------------------------------------------------------------------------------------------
// Blows as colliders (ModHitbox: mod_boss_combat.h)

#define MODBOSS_HITBOX_MAX MOD_HITBOX_MAX
#define MODBOSS_HITBOX_LINK MOD_HITBOX_LINK
#define MODBOSS_HITBOX_ENEMIES MOD_HITBOX_ENEMIES
#define MODBOSS_HITBOX_THINGS MOD_HITBOX_THINGS
#define MODBOSS_ELEM_HURT MOD_ELEM_HURT
#define MODBOSS_ELEM_BURN MOD_ELEM_BURN
#define MODBOSS_ELEM_FREEZE MOD_ELEM_FREEZE
#define MODBOSS_ELEM_SHOCK MOD_ELEM_SHOCK
#define MODBOSS_ELEM_KNOCKDOWN MOD_ELEM_KNOCKDOWN
#define MODBOSS_ELEM_SHOCK_DOWN MOD_ELEM_SHOCK_DOWN
#define MODBOSS_ELEM_BURN_DOWN MOD_ELEM_BURN_DOWN
#define MODBOSS_HITBOX_UNBLOCKABLE MOD_HITBOX_UNBLOCKABLE
#define MODBOSS_HITBOX_LETHAL MOD_HITBOX_LETHAL
#define MODBOSS_HITBOX_STUN MOD_HITBOX_STUN
#define MODBOSS_HITBOX_FIRE MOD_HITBOX_FIRE
#define ModBossHitbox_Init ModHitbox_Init
#define ModBossHitbox_Destroy ModHitbox_Destroy
#define ModBossHitbox_Arm ModHitbox_Arm
#define ModBossHitbox_Update ModHitbox_Update

// ---------------------------------------------------------------------------------------------------------------------
// Blows without a collider, and a hold on Link (ModHit, ModStrike, ModGrab: mod_boss_link.h)

#define MODBOSS_REACT_KNOCKDOWN MOD_REACT_KNOCKDOWN
#define MODBOSS_REACT_FLINCH MOD_REACT_FLINCH
#define MODBOSS_REACT_HOP MOD_REACT_HOP
#define MODBOSS_REACT_SHOCK MOD_REACT_SHOCK
#define MODBOSS_HIT_UNBLOCKABLE MOD_HIT_UNBLOCKABLE
#define MODBOSS_HIT_MAGIC MOD_HIT_MAGIC
#define MODBOSS_HIT_BURNS MOD_HIT_BURNS
#define MODBOSS_HIT_SEEKS MOD_HIT_SEEKS
#define MODBOSS_GUARDFX_NONE MOD_GUARDFX_NONE
#define MODBOSS_GUARDFX_SPARKS MOD_GUARDFX_SPARKS
#define MODBOSS_GUARDFX_FLASH MOD_GUARDFX_FLASH
#define MODBOSS_STRUCK_NOTHING MOD_STRUCK_NOTHING
#define MODBOSS_STRUCK_HIT MOD_STRUCK_HIT
#define MODBOSS_STRUCK_GUARDED MOD_STRUCK_GUARDED
#define ModBoss_Strike ModStrike
#define ModBossGrab_Try ModGrab_Try
#define ModBossGrab_Hold ModGrab_Hold
#define ModBossGrab_Hurt ModGrab_Hurt
#define ModBossGrab_Throw ModGrab_Throw
#define ModBossGrab_Release ModGrab_Release

// ---------------------------------------------------------------------------------------------------------------------
// Attacks (ModAttacks, ModMove: mod_boss_combat.h)

#define MODBOSS_ATTACKS_MAX MOD_ATTACKS_MAX
#define MODBOSS_ATK_NO_REPEAT MOD_ATK_NO_REPEAT
#define MODBOSS_ATK_GROUNDED MOD_ATK_GROUNDED
#define MODBOSS_ATK_AIRBORNE MOD_ATK_AIRBORNE
#define MODBOSS_ATK_SIGHT MOD_ATK_SIGHT
#define MODBOSS_ATK_LEVEL MOD_ATK_LEVEL
#define ModBossAttacks_Init ModAttacks_Init
#define ModBossAttacks_Update ModAttacks_Update
#define ModBossAttacks_Choose ModAttacks_Choose
#define MODBOSS_LUNGE_THROUGH MOD_LUNGE_THROUGH
#define MODBOSS_STEP_TRACK MOD_STEP_TRACK
#define MODBOSS_STEP_OPEN MOD_STEP_OPEN
#define MODBOSS_STEP_STILL MOD_STEP_STILL
#define ModBossMove_Start ModMove_Start
#define ModBossMove_Update ModMove_Update

// ---------------------------------------------------------------------------------------------------------------------
// Tells (ModWarn, ModGlint: mod_boss_combat.h)

#define ModBossWarn_Place ModWarn_Place
#define ModBossWarn_Move ModWarn_Move
#define ModBossWarn_Update ModWarn_Update
#define ModBossWarn_Draw ModWarn_Draw
#define MODBOSSWARN_CLEAR MODWARN_CLEAR
#define ModBoss_Glint ModGlint

// ---------------------------------------------------------------------------------------------------------------------
// Lobs and hazards (ModLobs, ModHazards: mod_boss_combat.h)

#define MODBOSS_LOBS_MAX MOD_LOBS_MAX
#define MODBOSS_DEFLECT_SHIELD MOD_DEFLECT_SHIELD
#define MODBOSS_DEFLECT_MIRROR MOD_DEFLECT_MIRROR
#define MODBOSS_DEFLECT_SWORD MOD_DEFLECT_SWORD
#define ModBossLobs_Throw ModLobs_Throw
#define ModBossLobs_Update ModLobs_Update
#define ModBossLobs_Draw ModLobs_Draw
#define ModBossLobs_Clear ModLobs_Clear
#define MODBOSS_HAZARDS_MAX MOD_HAZARDS_MAX
#define MODBOSS_HAZARD_RING MOD_HAZARD_RING
#define MODBOSS_HAZARD_FIRE MOD_HAZARD_FIRE
#define MODBOSS_HAZARD_ROCK MOD_HAZARD_ROCK
#define ModBossHazards_Ring ModHazards_Ring
#define ModBossHazards_Fire ModHazards_Fire
#define ModBossHazards_Rock ModHazards_Rock
#define ModBossHazards_Update ModHazards_Update
#define ModBossHazards_Draw ModHazards_Draw
#define ModBossHazards_Clear ModHazards_Clear

// ---------------------------------------------------------------------------------------------------------------------
// A heavy blow's moment, a big one's death (ModHitStop, ModDeath: mod_boss_combat.h)

#define ModBoss_HitStop ModHitStop
#define MODBOSSDEATH_EV_BLAST MODDEATH_EV_BLAST
#define MODBOSSDEATH_EV_FINAL MODDEATH_EV_FINAL
#define MODBOSSDEATH_EV_DONE MODDEATH_EV_DONE
#define ModBossDeath_Start ModDeath_Start
#define ModBossDeath_Update ModDeath_Update

// ---------------------------------------------------------------------------------------------------------------------
// Moving and aiming (ModSteer, ModHome: mod_boss_terrain.h; ModTarget: mod_boss_rules.h)

#define MODBOSS_STEER_STAND MOD_STEER_STAND
#define MODBOSS_STEER_CHASE MOD_STEER_CHASE
#define MODBOSS_STEER_KEEP_RANGE MOD_STEER_KEEP_RANGE
#define MODBOSS_STEER_CIRCLE MOD_STEER_CIRCLE
#define MODBOSS_STEER_FLEE MOD_STEER_FLEE
#define MODBOSS_STEER_CHARGE MOD_STEER_CHARGE
#define MODBOSS_STEER_LEAP MOD_STEER_LEAP
#define MODBOSS_STEER_FLY MOD_STEER_FLY
#define MODBOSS_STEER_BURROW MOD_STEER_BURROW
#define MODBOSS_STEER_EV_WALL MOD_STEER_EV_WALL
#define MODBOSS_STEER_EV_LANDED MOD_STEER_EV_LANDED
#define MODBOSS_STEER_EV_SURFACED MOD_STEER_EV_SURFACED
#define ModBossSteer_Init ModSteer_Init
#define ModBossSteer_Set ModSteer_Set
#define ModBossSteer_Charge ModSteer_Charge
#define ModBossSteer_Leap ModSteer_Leap
#define ModBossSteer_Update ModSteer_Update
#define ModBoss_CanStandAt ModSteer_CanStandAt
#define ModBossSteer_ShoveOut ModSteer_ShoveOut
#define ModBossHome_Update ModHome_Update
#define MODBOSS_TARGET_DECOYS MOD_TARGET_DECOYS
#define MODBOSS_TARGET_STONE_BLIND MOD_TARGET_STONE_BLIND
#define MODBOSS_TARGET_NEEDS_SIGHT MOD_TARGET_NEEDS_SIGHT
#define ModBossTarget_Init ModTarget_Init
#define ModBossTarget_Update ModTarget_Update
#define ModBossTarget_BreakDecoy ModTarget_BreakDecoy

// ---------------------------------------------------------------------------------------------------------------------
// Effects (ModTrail, ModWaterFx, ModFx: mod_boss_combat.h, mod_boss_terrain.h, mod_boss_show.h)

#define ModBossTrail_Push ModTrail_Push
#define ModBossTrail_Fade ModTrail_Fade
#define ModBossTrail_Draw ModTrail_Draw
#define MODBOSSTRAIL_CLEAR MODTRAIL_CLEAR
#define ModBossWaterFx_Update ModWaterFx_Update
#define ModBoss_DustRing ModFx_DustRing
#define ModBoss_Explode ModFx_Explode
#define ModBoss_Splash ModFx_Splash
#define ModBoss_SmokePuff ModFx_Puff
#define MODBOSS_PUFF_RED MODFX_PUFF_RED
#define MODBOSS_PUFF_GREEN MODFX_PUFF_GREEN
#define MODBOSS_PUFF_BLUE MODFX_PUFF_BLUE
#define MODBOSS_PUFF_GREY MODFX_PUFF_GREY
#define ModBoss_Vanish ModFx_Vanish
#define ModBoss_DrawFlame ModFx_DrawFlame
#define ModBoss_SpawnFire ModFx_Fire
#define ModBoss_Smoke ModFx_Smoke

// =====================================================================================================================
// Part 3: Tatl, on anyone (mod_talk.h)

// ---------------------------------------------------------------------------------------------------------------------
// Tatl, on any actor (ModTatl: mod_boss_show.h)

#define ModBoss_SetTatlHint ModTatl_SetHint
#define ModBoss_TatlCallOut ModTatl_Say

#endif
