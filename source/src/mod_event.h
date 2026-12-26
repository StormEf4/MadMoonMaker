#ifndef MOD_EVENT_H
#define MOD_EVENT_H

#include "mod_boss.h"
#include "mod_flags.h"

/**
 * Mod: the kit for puzzles and events. A switch that opens a way, a line Link crosses that starts a short cutscene, a
 * song played at a spot, a room whose enemies must all be beaten, a chest that appears once: an actor of the mod's
 * that isn't a boss uses the kit's general names, which this header brings in (mod_boss.h and its headers) and adds
 * the little an event needs besides.
 *
 * The pieces are the kit's own under those names, code-segment functions that take an actor, not a boss (or the room
 * kit's, an overlay kit): a boss reads the same things under its own names, ModBossTrigger_Circle,
 * MODBOSS_FLAG_SAVED, ModBoss_Spawn..., the macros of mod_boss_names.h (no code of their own). The types are the other
 * way round: the kit's structs keep their boss names (ModBossTrigger, ModBossFlag...) and the general names are
 * typedefs of them, below (mod_boss_names.h says why). Three things are an event's own, and the names below give
 * them:
 * - its cutscene isn't a boss's, so what waits for one waits on the side gate (ModEvent_CanStartCutscene: no boss
 *   fight on either), never the bare one: a trigger set up with ModTrigger_ForCutscene, a room with ModRoom_Init, and
 *   ModEvent_CanStartCutscene before its ModBossCs begins. An event's cutscene mid-fight would hold Link while a boss
 *   goes on attacking, and two cameras at once break each other;
 * - its saved state is a place flag (MOD_FLAG_SAVED, its id a MOD_PLACE_FLAG_* name: a row of the save-flag registry,
 *   tools/mod_flags.py, kept or for the cycle), never a week event bit or a module's own;
 * - its condition is asked for no boss (ModCond_Check): its boss tests (BEATEN, STAGE) aren't here.
 * The cutscene director is the boss kit's (ModBossCs, ModBossCsGate, ModBossCam: mod_boss_cam.h, mod_boss_link.h).
 * An event actor starts from tools/kit.py new-actor --kind event, and is placed by a line of the scene additions table
 * (an ADD, tools/kit.py new-place; mod_place.h).
 *
 * Where each is (and the kit's list of them: tools/kit.py templates writes a file that names every one):
 * - triggers, what an event waits for: ModTrigger, MOD_TRIGGER_*, ModTrigger_Circle, _Box, _Line, _Flag, _Set,
 *   _Update, _Reset (mod_boss_spawn.h), and ModTrigger_ForCutscene, _ForReadyLink below;
 * - flags, the game's and the place flags as one thing: ModFlag, MOD_FLAG_*, ModFlag_Get, _Set, _Clear
 *   (mod_boss_spawn.h);
 * - when and where: ModCond, MODCOND_*, ModCond_HalfDay (mod_boss_spawn.h), and ModCond_Check below;
 * - rooms, where Link is, the walk-in, a room sealed and cleared: ModRoom, MOD_SEAL_*, ModRoom_Update, _Destroy, _Seal,
 *   _Unseal, _Draw, _ClipLine, _HoldClear, _Clear, _Settled (mod_boss_room.h: the room kit's, an overlay kit the actor
 *   includes after this header, #include "kit/mod_boss_room.inc.c", as its adds' and its chest's are), and
 *   ModRoom_Init below;
 * - actors spawned, found and kept: ModActor_Spawn, _SpawnInRoom, _Find, _FindParams, _ClaimUnique, _ClaimUniqueParams,
 *   _Alive, _Persist, MOD_SPAWN_*, MOD_FIND_DRAWN (mod_boss_spawn.h, mod_boss_room.h); the adds of a "beat them all",
 *   ModSpawns (each spawned in the actor's room and claimed, MODBOSS_CLAIM_ADD, so the gathering, telekinesis and
 *   ModBoss_ClearEnemies leave them alone: a claim lasts until the scene ends or a boss fight does, so with a fight on
 *   keep it short); the game's objects where the scene lacks them, ModObject_Request, _RequestEx, _Ready;
 * - rewards: ModReward_Chest (the room kit's), _Drops, _Offer (a GI_* of the game's; mod_boss_room.h). A mod item is
 *   ModItem_Give (mod_item.h), or held up as it's given by the give kit (src/mod_give.h's ModGive_Begin, an overlay
 *   kit the event includes, src/kit/mod_give.inc.c; its Update from the event's update, its Draw and End from its own);
 * - what a frozen actor can't see, each taken once by the first to ask: ModNote_Song, _Talk, _CutsceneEnd
 *   (mod_boss_spawn.h). An event and a boss waiting for the same song race for it: give them different ones;
 * - its cutscene: ModEvent_CanStartCutscene (mod_boss_rules.h), and ModEvent_ReadyLink and
 *   ModEvent_CanStartTelescopeCutscene below.
 *
 * A time stop wins: all of it is asked from the event actor's own update, frozen with it.
 */

// ---------------------------------------------------------------------------------------------------------------------
// The types' general names: the kit's structs under their boss names (mod_boss_spawn.h, mod_boss_room.h)

typedef ModBossTrigger ModTrigger;
typedef ModBossFlag ModFlag;
typedef ModBossCond ModCond;
typedef ModBossRoom ModRoom;
typedef ModBossMinions ModSpawns;

// ---------------------------------------------------------------------------------------------------------------------
// Triggers on the side gate

// After the kind's setter (which clears it): it's asked only once a cutscene that isn't a boss's could have started
// (the side gate) `frames` frames in a row (at least 1). For an event whose trigger starts a cutscene
#define ModTrigger_ForCutscene(trig, frames) \
    ((trig)->gate |= MODBOSS_GATE_SIDE, ModBossTrigger_ForCutscene((trig), (frames)))
// The same, with Link ready for a hold all those frames (on his feet on the ground; at the wheel too, with `allow`
// MODBOSS_LINK_DRIVING): an event whose trigger is Link walking up starts its cutscene on the frame it fires
#define ModTrigger_ForReadyLink(trig, frames, allow) \
    ((trig)->gate |= MODBOSS_GATE_SIDE, ModBossTrigger_ForReadyLink((trig), (frames), (allow)))

// ---------------------------------------------------------------------------------------------------------------------
// When and where, asked for no boss

// Whether it's the time and place (what Link is and wears always asked: no boss's stage to pass). A pure query
#define ModCond_Check(cond, play) ModBossCond_Check((cond), (play), -1)

// ---------------------------------------------------------------------------------------------------------------------
// A room on the side gate

// ModBossRoom_Init, and its walk-in (`entered`) waits on the side gate (`side`, set after Init clears the room). Its
// answer is Init's: false when the room has more doorways than the kit can seal
#define ModRoom_Init(room, play, roomNum) \
    (ModBossRoom_Init((room), (play), (roomNum)) ? ((room)->side = true) : ((room)->side = true, false))

// ---------------------------------------------------------------------------------------------------------------------
// Its cutscene: the boss kit's director (ModBossCs), begun only when ModEvent_CanStartCutscene (or one of these) says
// so, on that frame

// Link ready for a hold too (on his feet on the ground; at the wheel too, with `allow` MODBOSS_LINK_DRIVING): an
// event's cutscene started when Link walks up
#define ModEvent_ReadyLink(play, allow) (ModBoss_ReadyLinkAllow((play), (allow)) && !ModBoss_FightOn())
// A cutscene started from the telescope (Link looking through it, its own text up: ModBoss_CanStartCutscene says no
// there): no boss fight, no other cutscene, a sub-camera free, time moving, no scene change on, and Link at a
// telescope. Its ModBossCs has cam.noHold set (he stays at the telescope); begin it on the frame this says so
#define ModEvent_CanStartTelescopeCutscene(play)                                                                    \
    (((play)->actorCtx.flags & ACTORCTX_FLAG_TELESCOPE_ON) && !ModBoss_FightOn() && !ModBoss_TimeStopped() &&      \
     !Play_InCsMode(play) && (CutsceneManager_GetCurrentCsId() == CS_ID_NONE) &&                                   \
     ((play)->transitionTrigger == TRANS_TRIGGER_OFF) && ((play)->transitionMode == TRANS_MODE_OFF) &&             \
     ModBossCam_Free(play))

#endif
