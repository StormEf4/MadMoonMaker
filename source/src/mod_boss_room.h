#ifndef MOD_BOSS_ROOM_H
#define MOD_BOSS_ROOM_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_boss_names.h" // A boss's names for the general pieces

struct Actor;
struct PlayState;
struct Player;

/**
 * Mod: the boss kit's part about rooms, dungeons, seals and rewards: the fight's room (where Link is, the walk-in), its
 * doorways sealed and let go, its clear held off and given the game's way, actors brought into a room (minions,
 * tracked), the game's objects loaded where the scene lacks them, actors kept through room changes, and the rewards (the
 * heart container, the blue warp, a chest, drops, a get-item). Included at the end of mod_boss.h. What several rooms
 * share and what a module or the game's code calls is the code segment's (z_mod_boss_room.c, declared here); the rest
 * is the room kit, the overlay kit src/kit/mod_boss_room.inc.c (CLAUDE.md, "Code and memory"), which
 * an actor that uses it includes after mod_boss.h (or mod_event.h): its types are here, its functions described there.
 *
 * A time stop wins: everything here is called from a boss's own update or draw (frozen with it), and what a
 * seal holds still without it (the doors' freeze timers, the cleared exits, the room's clear) needs no frame of work,
 * so it holds in stopped time too. The kit's own row only forgets the scene before's.
 */

// ---------------------------------------------------------------------------------------------------------------------
// Rooms

// Whether the rooms are settled: no room loading, not two up at once (a loading hall half crossed). Only then does
// play->roomCtx.curRoom say which room Link is in (Player's own test, and Big Slime's before its intro)
s32 ModRoom_Settled(struct PlayState* play);

// The doorways of a room the kit keeps track of (its doors and halls, and its grotto holes). Measured on the game's
// 299 rooms over every layer: one room has more (Snowhead Temple's room 4, 22), the next are Termina Field's (12: a
// door and eleven grotto holes), Woodfall Temple's room 1 (11) and the Great Bay Temple's room 0 (8); tools/kit.py
// room SCENE_X prints each room's count against this
#define MODBOSS_ROOM_WAYS 16

typedef enum ModBossWayKind {
    /* 0 */ MODBOSS_WAY_DOOR,  // A door Link opens (Door_Shutter, En_Door, Door_Spiral...): solid while it's held
    /* 1 */ MODBOSS_WAY_HALL,  // A loading hall (En_Holl), no door: walking through changes the room, or the scene
    /* 2 */ MODBOSS_WAY_HOLE,  // A loading hole (En_Holl, vertical): dropping or climbing through changes the room
    /* 3 */ MODBOSS_WAY_GROTTO // A grotto hole (Door_Ana): dropping in leaves the scene
} ModBossWayKind;

typedef struct ModBossWay {
    Vec3f pos;
    s16 yaw;   // Its facing (its transition actor's)
    s16 index; // Its line in play->transitionActors (-1: a grotto hole). Its actor is found again by this each
               // frame, never kept: room actors are spawned and killed behind the boss's back
    s16 actorId;
    s8 side;       // Where the room is: at its local z < 0 (-1; a hole: above it), z > 0 (1; below), both sides (0)
    u8 kind;       // ModBossWayKind
    u8 held;       // The seal holds its actor still
    u8 bgCover;    // A hole that blacks the screen out as Link drops through (never held while it has)
    f32 halfWidth; // Its keep-out zone: this wide either side of it (a hole's: its radius),
    f32 depth;     // this deep into the room,
    f32 bottom;    // and from this far below it to this far above
    f32 top;
} ModBossWay;

// What ModRoom_Seal holds (flags)
#define MOD_SEAL_WAYS (1 << 0)  // Its doors held shut, its halls and holes kept clear of Link (and their actors held
                                // still: they can't take him even if he gets in, in stopped time say), its grotto
                                // holes held. Never a door or hall spawned: only the room's own are sealed
#define MOD_SEAL_EXITS (1 << 1) // The scene's loading zones (exits in its floors) do nothing, and Link is kept off them
                                // (an exit floor often runs off the edge of the collision)
#define MOD_SEAL_FIGHT (1 << 2) // An indoors room fights like a dungeon's: Link runs, jumps, rolls and has his A and B
                                // buttons (a house's rules lifted)
#define MOD_SEAL_CLEAR (1 << 3) // The room's clear held off (ModRoom_HoldClear)
#define MOD_SEAL_ALL 0xF
// The warp songs aren't sealed: a boss fight leaves the songs working (the user's decision, CLAUDE.md); a story room
// that must refuse them has ModBossFight's MODBOSSFIGHT_NO_SONGS

typedef struct ModBossRoom {
    s8 num; // The room the fight is in (-1: rooms don't come into it)
    u8 numWays;
    u8 overflow;     // More doorways than MODBOSS_ROOM_WAYS: it can't be sealed (ModRoom_Seal says so)
    u8 grottosFound; // Its grotto holes looked for (once the rooms are settled: they're spawned after the boss)
    u8 inside;       // Link is in the room (kept as it was while a room change is half done: curRoom lies then)
    u8 entered;      // True the one frame Link is first well inside (past every doorway) and a boss cutscene can start
                     // (an event's room, `side`: a cutscene that isn't a boss's): the walk-in trigger. Again only
                     // after he's been out
    u8 wasInside;
    u8 cutDoorCamera; // Set by the boss: the door's camera is stopped once Link is in (Big Slime's way: the intro
                      // takes over from the door at once)
    u8 sealed;        // The MODBOSS_SEAL_* on
    u8 holding;       // The room's clear is held off
    u8 clearPending;  // ModRoom_Clear waiting for a cutscene to end
    u8 clearKeep;
    u8 savedType;         // FIGHT: the room's own type (0xFF: not changed)
    u8 wroteRestrictions; // FIGHT: which of A, B and all it lifted (bits), and what they were
    u8 savedRestrictions[3];
    u8 hasLastInside;
    u8 timer;         // Frames, for its flames' flicker (frozen with the boss), counted round 256: the flames' scroll
                      // repeats every 128 frames (ModFx_DrawFlame), so they flicker as they did when it was an s16
    u8 side;          // The walk-in waits on ModEvent_CanStartCutscene (no boss fight on either): an event's room
                      // (ModRoom_Init, mod_event.h); 0 for a boss's. The struct's size is the same (z_mod_boss_room.c)
    f32 enterDepth;   // How far past every doorway is well inside (ModBossRoom_Init: 120)
    Vec3f lastInside; // Where Link last stood on the room's own floor, inside: where he's brought back to
    ModBossWay way[MODBOSS_ROOM_WAYS];
} ModBossRoom;

// Its functions are the room kit's, the overlay kit src/kit/mod_boss_room.inc.c (the actor's C file includes it after
// mod_boss.h or mod_event.h), where each is described: ModBossRoom_Init(room, play, roomNum) from Init, _Update(room,
// play, boss) every frame from the update, _Destroy(room, play) from Destroy

// The seal (the room kit's): ModRoom_Seal(room, play, what), _Unseal(room, play), _Draw(room, play, prim, env),
// ModBoss_ConfinePlayer(play, pos), ModRoom_ClipLine(room, from, to). What several rooms share is the code
// segment's state, kept by the kit's own pieces (the room kit's too, not an actor's to call: ModBoss_SealExits(play),
// _UnsealExits(play), _OnSealedExit(player)): the scene's exits cleared (all or none; false when there are more than
// the seal keeps) and put back by the last room to let go, and whether Link stands on one

// The scene's exits the seal can clear at once (surface types of its floors). The game's most are 19 (the Goron
// Racetrack), then 17 (the grottos' scene), 16 (Ikana Canyon), 13 (East Clock Town), 12 (the purified swamp); a scene
// of the maker's can have a floor of its own for each way out (Ocarina of Time's Fire Temple as a template: 27):
// tools/check_scenes.py checks the game's (with the ROM extracted) and the mod's own scenes against it
#define MODBOSS_SEAL_EXITS_MAX 64

typedef struct ModBossSealedExit {
    u16 type; // The surface type
    u16 bits; // Its exit bits as they were
} ModBossSealedExit;
// (z_mod_boss_room.c's: forgotten with the scene)
extern ModBossSealedExit gModBossSealedExits[MODBOSS_SEAL_EXITS_MAX];
extern u8 gModBossSealedCount;
extern u8 gModBossExitSeals; // Rooms holding the exits cleared: the last to let go puts them back

// The room's clear (the room kit's): ModRoom_HoldClear(room, play, hold), ModRoom_Clear(room, play, keep)

// The kit's own hold on a room's clear: one enemy more counted while it's on (ModRoom_HoldClear, and ModBossFight's
// MODBOSSFIGHT_HOLD_ROOM), each call with `hold` false giving back one call's. Forgotten with the scene
void ModBoss_HoldRoomClear(struct PlayState* play, s32 hold);

// ---------------------------------------------------------------------------------------------------------------------
// Actors in rooms

// The room kit's: ModActor_SpawnInRoom(play, id, pos, yaw, params, room), ModBoss_SpawnMinion(play, boss, id, pos, yaw,
// params)

#define MOD_SPAWNS_MAX 8

// A boss's adds, tracked: each by its pointer and id, never read once it's gone
typedef struct ModBossMinions {
    struct Actor* actor[MOD_SPAWNS_MAX];
    s16 id[MOD_SPAWNS_MAX];
    u8 count; // Alive, as of the last update
} ModBossMinions;

// The room kit's: ModSpawns_Spawn(minions, play, boss, id, pos, yaw, params), _Update(minions, play),
// _KillAll(minions, play, puff)

// An object (OBJECT_*) loaded into the scene's object space where it isn't (a blue warp, a chest, a heart container,
// the game's enemies as minions): its slot, or -1 when there's no room. Loaded in the background (ModObject_Ready);
// a room change throws it out again, and the actors using it, so it's asked again after one. An object that's the hole
// of a piece of another game the player's ROM hasn't got (mod_foreign.h) is refused: -1, and its actor never comes
s32 ModObject_Request(struct PlayState* play, s16 objectId);
// The same with `flags` (MODOBJECT_*): MODOBJECT_PERSIST keeps it for the scene, asked again with each room's objects
// as Link goes from room to room (at most MODOBJECT_PERSIST_MAX: a further one is only asked once), never
// Object_SpawnPersistent at run time (a room's objects load over it)
#define MODOBJECT_PERSIST (1 << 0)
#define MODOBJECT_PERSIST_MAX 4
s32 ModObject_RequestEx(struct PlayState* play, s16 objectId, s32 flags);
// The dispatcher's row (boss_room): the scene's kept objects asked again as a room's actors come
void ModBossRoom_OnRoomActors(struct PlayState* play, s32 prevHalfDay, s32 halfDay);
// Whether it's in, and actors using it can be spawned
s32 ModObject_Ready(struct PlayState* play, s16 objectId);

// From Init: it updates and draws wherever the camera looks, and isn't unloaded when Link goes into another room (an
// actor belongs to the room it was spawned in): for a boss that follows him, and what it keeps for the fight
void ModActor_Persist(struct Actor* actor);
// A pillar of light marking a spot from afar: ModBoss_DrawBeacon(play, pos, height, width, r, g, b, a), the effects'
// overlay kit's (src/kit/mod_boss_fx.inc.c)

// ---------------------------------------------------------------------------------------------------------------------
// Rewards

// What ModBossReward_Update says (bits)
#define MODBOSS_REWARD_HEART_TAKEN (1 << 0) // The frame Link takes the heart container: set the boss's flag
#define MODBOSS_REWARD_WARPING (1 << 1)     // He's going through the blue warp

// The blue warp takes Link back to where he came into the scene (exitIndex)
#define MODBOSS_WARP_BACK 0xFF

typedef struct ModBossReward {
    Vec3f heartPos;
    Vec3f warpPos;
    f32 heartScale; // Grows in, as the game's does
    s16 heartSpin;
    u8 heartOut;      // The heart container's waiting for Link
    u8 warpOut;       // 1: waiting for its object, 2: out. Found again each frame, never kept
    u8 warpExit;      // Its exit (play->setupExitList's), or MODBOSS_WARP_BACK
    s8 warpRoom;      // The boss's room: it's spawned in it
    u16 warpEntrance; // Where it takes him instead (ENTRANCE()), 0: its exit
} ModBossReward;

// The room kit's: ModBoss_InLair(play), ModBossReward_Heart(reward, play, boss, pos), _Warp(reward, play, boss, pos,
// exitIndex, entrance), _Update(reward, play, boss), _Draw(reward, play, boss), ModReward_Chest(play, room, pos, yaw,
// type, getItemId, chestFlag)

// `count` drops of `item00` (ITEM00_*, by the game's own rules: a heart is a rupee at full health) spread round `pos`
// within `radius`, each on dry land (pulled in towards Link, or at his feet, over water or a pit)
void ModReward_Drops(struct PlayState* play, Vec3f* pos, s32 item00, s32 count, f32 radius);
// The claim kit's, src/kit/mod_boss_claim.inc.c (the room kit and the minigame kit include it):
// ModReward_Offer(play, boss, getItemId) offers Link a get-item (GI_*) from `boss`, held up with its fanfare, wherever he
// is: every frame until it's true (he has it). Only while he's free (no cutscene or text, not on Epona or at the
// wheel); keep the boss alive until then. A mod item is ModItem_Give (mod_item.h)

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's row: the scene before's sealed exits and holds on a room's clear forgotten at a scene start
void ModBossRoom_OnSceneStart(struct PlayState* play);

#endif
