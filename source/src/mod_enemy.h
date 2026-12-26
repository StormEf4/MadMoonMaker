#ifndef MOD_ENEMY_H
#define MOD_ENEMY_H

#include "mod_boss.h"
#include "mod_event.h"

/**
 * Mod: the kit for enemies. A Keese of the mod's own, a knight that guards a door, a swarm in a fight room, a lurker
 * only the Lens of Truth shows: an actor of the mod's that fights Link but isn't a boss uses the kit's general names
 * for fighting, which this header brings in (mod_boss.h and its headers, mod_event.h's too) and adds the little an
 * ordinary enemy needs besides.
 *
 * The fighting pieces are the kit's own under those names, code-segment functions that take an actor, not a boss (or
 * an overlay kit's): a boss reads the same things under its own names, ModBossHurt_Read, ModBossHealth_Init,
 * ModBoss_Strike..., the macros of mod_boss_names.h (no code of their own). The types are the other way round: the
 * kit's structs keep their boss names (ModBossHurt, ModBossHealth...) and the general names are typedefs of them,
 * below (mod_boss_names.h says why). Three things are an enemy's own, and the names below give them:
 * - its health counts damage, not blows, and a killing blow never waits for a boss's cutscene gate:
 *   ModHealth_InitEnemy (the kit's ModHealth_Init holds a blow that would end a phase while a boss's cutscene can't
 *   start);
 * - it dies the game's way, at once: ModEnemy_Die (the finishing blow's flash and freeze, a puff, a drop from the
 *   game's tables bent by what killed it, its flag set, and the room's clear counting it);
 * - it stays dead if its params say so: a switch flag of the room's or a place flag (MODENEMY_PARAMS), set as it dies
 *   and asked in its Init. Otherwise it's back whenever its room loads, unless the room was cleared this cycle (the
 *   game's rule for ACTORCAT_ENEMY).
 * Its flags make it the game's enemy (ACTORCAT_ENEMY with ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_HOSTILE): lock-on
 * and the red arrow, the battle music within 500 units, Tatl's hint (its hintId: ModTatl_SetHint), the room's clear;
 * and a boss's ModBoss_ClearEnemies kills it and the gathering freezes it as they do the game's enemies, unless a
 * fight claims it (ModBoss_ClaimActor, MODBOSS_CLAIM_ADD; ModSpawns).
 *
 * Where each is (tools/kit.py templates writes a file that names every one):
 * - what hit it, read once a frame from its update before its collider is set again: ModHurt, MOD_HURT_*, MOD_SRC_*
 *   (told by the attacker first: the mod's weapons borrow the game's damage bits, so never the bits), ModHurt_Read,
 *   ModHit_Source, ModHurt_SetBody (mod_boss_combat.h, mod_boss_rules.h);
 * - its damage table: gModDamageTable (a copy kept in its own, or colChkInfo.damageTable pointed at the kit's, never
 *   written to), its lines' MOD_DMG_* (a multiplier of the weapon's own damage) and MOD_DMGEFF_*, its colliders'
 *   MOD_AC_DMGFLAGS and _LIGHT (mod_boss_combat.h);
 * - its health: ModHealth, MODHEALTH_*, ModHealth_Init, _TakeHit, _Hurt, _Update, _Fraction, and ModHealth_InitEnemy
 *   below; stuns, burns and ice (never its freezeTimer, which a time stop holds up): ModStatus, MODSTATUS_CANT_ACT,
 *   ModStatus_Init, _Apply, _Update, _Draw (mod_boss_combat.h);
 * - a body of many parts: ModParts, MOD_PART_*, ModParts_Init, _Destroy, _Set, _Update (the parts' overlay kit,
 *   kit/mod_boss_parts.inc.c; two of the game's colliders, so a pack of them fills the frame's collider slots fast: a
 *   small enemy's body is one cylinder of its own); its blows as colliders: ModHitbox, MOD_HITBOX_*, MOD_ELEM_*,
 *   ModHitbox_Init, _Destroy, _Arm, _Update (mod_boss_combat.h);
 * - its blows without a collider: ModHit, MOD_REACT_*, MOD_HIT_*, MOD_GUARDFX_* (_SPARKS and _FLASH the guard effects'
 *   overlay kit's, kit/mod_guard_fx.inc.c), MOD_STRUCK_*, ModStrike; taking hold of Link: ModGrab, ModGrab_Try, _Hold,
 *   _Hurt, _Throw, _Release (the grab's overlay kit, kit/mod_boss_grab.inc.c: released in Destroy too)
 *   (mod_boss_link.h);
 * - its attacks: ModAttacks, ModAttack, MOD_ATK_*, ModAttacks_Init, _Update, _Choose; as timelines: ModMove, ModStep,
 *   MOD_STEP_*, MOD_LUNGE_THROUGH, ModMove_Start, _Update; its tells: ModWarn, ModWarn_Place, _Move, _Update, _Draw,
 *   MODWARN_CLEAR (its mark on the ground, ModMark_Draw, the overlay kit src/kit/mod_mark.inc.c), ModGlint
 *   (mod_boss_combat.h);
 * - what it throws and leaves: ModLobs, MOD_LOBS_MAX, MOD_DEFLECT_*, ModLobs_Throw, _Update, _Draw, _Clear; ModHazards,
 *   MOD_HAZARD_*, ModHazards_Ring, _Fire, _Rock, _Update, _Draw, _Clear (the lobs' and hazards' overlay kits);
 * - a heavy blow's moment, ModHitStop; a big one's death, ModDeath, MODDEATH_EV_*, ModDeath_Start, _Update (the death's
 *   overlay kit, kit/mod_boss_death.inc.c), in a cutscene of its own begun on the side gate (ModEvent_CanStartCutscene:
 *   its slow motion would drop Link's presses in play). An ordinary enemy dies at once, with ModEnemy_Die
 *   (mod_boss_combat.h);
 * - moving: ModSteer, MOD_STEER_*, ModSteer_Init, _Set, _Charge, _Leap, _Update, _CanStandAt; its ground kept, ModHome,
 *   ModHome_Update (mod_boss_terrain.h); whom it aims at, ModTarget, MOD_TARGET_*, ModTarget_Init, _Update,
 *   _BreakDecoy (mod_boss_rules.h);
 * - effects, beside the game's soft sprites (EffectSs*): ModTrail, ModTrail_Push, _Fade, _Draw, MODTRAIL_CLEAR;
 *   ModWaterFx, ModWaterFx_Update (the effects' overlay kit, kit/mod_boss_fx.inc.c); ModFx_DustRing, _Explode, _Splash,
 *   _Puff, _Vanish, _DrawFlame, _Fire, _Smoke (mod_boss_combat.h, mod_boss_terrain.h, mod_boss_show.h).
 *
 * An enemy starts from tools/kit.py new-actor --kind enemy (tools/templates/enemy.c.in), and is placed by a line of the
 * scene additions table (an ADD, tools/kit.py new-place; MODPLACE_NOT_ENEMY for one whose death doesn't count for the
 * room's clear) or in a room of a scene of the mod's own. ModEnemy's few functions are an overlay kit (the code segment
 * has no room to spare: docs/how-it-works.md, "Memory"): src/kit/mod_enemy.inc.c, included by the enemy's own C file
 * after this header, its functions static, compiled into its overlay and loaded only while one of it lives (one it
 * never calls isn't in it at all: IDO leaves an unused static function out).
 *
 * A time stop wins: all of it is asked from the enemy's own update (or only draws, from its draw), frozen
 * with it, and nothing that reaches Link or puts up a collider does anything while ModBoss_TimeStopped().
 */

// ---------------------------------------------------------------------------------------------------------------------
// The types' general names: the kit's structs under their boss names (mod_boss_combat.h, mod_boss_link.h,
// mod_boss_terrain.h, mod_boss_rules.h)

typedef ModBossHurt ModHurt;
typedef ModBossHealth ModHealth;
typedef ModBossStatus ModStatus;
typedef ModBossParts ModParts;
typedef ModBossHitbox ModHitbox;
typedef ModBossHit ModHit;
typedef ModBossGrab ModGrab;
typedef ModBossAttacks ModAttacks;
typedef ModBossAttack ModAttack;
typedef ModBossStep ModStep;
typedef ModBossMove ModMove;
typedef ModBossWarn ModWarn;
typedef ModBossLobs ModLobs;
typedef ModBossHazards ModHazards;
typedef ModBossDeath ModDeath;
typedef ModBossSteer ModSteer;
typedef ModBossHome ModHome;
typedef ModBossTarget ModTarget;
typedef ModBossTrail ModTrail;
typedef ModBossWaterFx ModWaterFx;

// ---------------------------------------------------------------------------------------------------------------------
// Its health

// An enemy's health: the kit's, but counting damage (not blows: the second boss's rule), and a killing blow is never
// held back while a boss's cutscene can't start (the first boss's rule, holdBlow: an enemy's death isn't a cutscene).
// Always this for an enemy; ModHealth_Init itself is for one whose phases change in a cutscene of its own
#define ModHealth_InitEnemy(hp, max) (ModHealth_Init((hp), (max)), (hp)->holdBlow = false, (hp)->countHits = false)

// ---------------------------------------------------------------------------------------------------------------------
// Its params: what it drops and the flag that keeps it dead, the template's and every enemy's made from it, given as
// MODENEMY_PARAMS(drop, flag, how) by its place line (z_mod_place.c includes this header; tools/check_places.py checks
// a place flag is named by its row) or its Place in a room of a scene of the mod's own (the room's file includes it)
// - drop: the game's drop table, 0x00 to 0x100 by 0x10 (sDropTable, z_en_item00.c: 0x90 always rupees, 0x70 hearts,
//   0x00 a little of anything), or MODENEMY_NO_DROP;
// - flag: the room's switch flag (0x00-0x3F kept for the cycle, 0x40-0x5F for the visit, 0x60-0x7F the room), or with
//   MODENEMY_STAY_PLACE a place flag, by its row's name (MOD_PLACE_FLAG_*: a cycle row, or a keep row for ever);
// - how: MODENEMY_STAY_SWITCH or MODENEMY_STAY_PLACE (or 0: it comes back), and its own two bits (MODENEMY_OWN)
#define MODENEMY_PARAMS(drop, flag, how) ((((drop) >> 4) & 0x1F) | (((flag) & 0x7F) << 5) | ((how) & 0xF000))
#define MODENEMY_GET_DROP(thisx) (((thisx)->params & 0x1F) << 4) // As Item_DropCollectibleRandom takes it
#define MODENEMY_GET_FLAG(thisx) (((thisx)->params >> 5) & 0x7F)
#define MODENEMY_GET_OWN(thisx) (((thisx)->params >> 14) & 3)

#define MODENEMY_NO_DROP 0x1F0         // Past the game's tables: Item_DropCollectibleRandom drops nothing
#define MODENEMY_STAY_SWITCH (1 << 12) // Killed, it sets the room's switch flag `flag`, and isn't there while it's set
#define MODENEMY_STAY_PLACE (1 << 13)  // The same with the place flag `flag`
#define MODENEMY_OWN(n) (((n) & 3) << 14) // Two bits of its own (a variant)

// The kind of flag that keeps it dead, as a ModFlag's (MOD_FLAG_NONE: none)
#define MODENEMY_STAY_KIND(thisx)                                                                  \
    (((thisx)->params & MODENEMY_STAY_PLACE)    ? MOD_FLAG_SAVED                                   \
     : ((thisx)->params & MODENEMY_STAY_SWITCH) ? MOD_FLAG_SWITCH                                  \
                                                : MOD_FLAG_NONE)

// ---------------------------------------------------------------------------------------------------------------------
// ModEnemy's own

// Hidden but to the Lens of Truth: drawn only in the Lens' pass (ACTOR_FLAG_REACT_TO_LENS: in a room whose lens mode
// is LENS_MODE_HIDE_ACTORS the other way round, seen until the Lens is on), still hurt and hurting. Lock-on still finds
// it: one that can't be targeted while hidden clears ACTOR_FLAG_ATTENTION_ENABLED too
#define ModEnemy_SetHidden(actor, hidden) \
    ((hidden) ? ((actor)->flags |= ACTOR_FLAG_REACT_TO_LENS) : ((actor)->flags &= ~ACTOR_FLAG_REACT_TO_LENS))

// The rest are the overlay kit's (src/kit/mod_enemy.inc.c, included by the enemy's C file after this header):
// - void ModEnemy_Die(Actor* actor, PlayState* play, ModHurt* hurt, s16 dropTable, const ModFlag* stayDead): its death,
//   the game's way, on the frame its health runs out;
// - s32 ModEnemy_Notices(Actor* actor, PlayState* play, f32 range, u16 fov): whether it notices Link.

#endif
