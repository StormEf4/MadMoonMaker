#ifndef MOD_PLACE_H
#define MOD_PLACE_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_boss_spawn.h"

struct Actor;
struct Player;
struct PlayState;

/**
 * Mod: places, the scene additions table (z_mod_place.c, sPlaceLines). One line each changes a room of the game's at
 * run time, in the RAM copies the game makes of its scene and room files (nothing of the ROM's is shipped): an actor
 * added to a room, an entry of the room's own list left out or replaced, a door out of the scene put into a room, one
 * of the scene's exits sent to another entrance, a door between rooms changed or left out, the room's grotto holes sent
 * to another entrance (the caverns' way in). Each under a condition (the
 * boss kit's ModBossCond: the scene, its layer, half-days and time, flags, what Link owns and is).
 *
 * When each is asked:
 * - ADD, SKIP, REPLACE and DOOR when the game spawns the room's own actors: as a room loads, and at each dawn and dusk
 *   while Link is in it (a pass: the dispatcher's onRoomActors). What a line changes at a half-day comes on with it;
 *   what's already up stays up (as the game's own entries do). What should appear when a switch is hit mid-visit is an
 *   event's actor, not a line;
 * - TRANSITION once a visit, as the scene starts (before its first room's doors are spawned);
 * - EXIT every frame (before Player's update, where Link takes an exit; in stopped time too);
 * - DROP every frame too: its enemy watched once the condition holds and its health is 0, where it was last kept while
 *   it falls, and once it's gone what it drops spawned there as soon as the actors' heap has room for it
 *   (ModBoss_RoomForActor; a frame at a time until then, while the condition still holds).
 * - GROTTO the frame Link's fall into one of the room's grotto holes begins its scene change (after Player's update).
 *
 * A line names one of the room's own entries by its actor and its exact place (never its index, which differs between
 * layers): tools/kit.py room <SCENE> prints both from the user's own ROM. tools/check_places.py checks every line
 * (scripts/check.sh). A scene without lines costs a comparison a frame, and is spawned exactly as before.
 *
 * A time stop wins: the game spawns a room's actors in stopped time too (a door opened in a time stop), and
 * what a line puts in is an actor frozen with the rest.
 */

typedef enum ModPlaceWhat {
    /* 0 */ MODPLACE_NONE,      // No line: the table's end
    /* 1 */ MODPLACE_ADD,       // An actor put into the room, spawned with its list
    /* 2 */ MODPLACE_SKIP,      // An entry of the room's list left out
    /* 3 */ MODPLACE_REPLACE,   // An entry's actor, params and place changed (its rotation and half-days kept)
    /* 4 */ MODPLACE_DOOR,      // A door out of the scene (the game's framed door) put into the room, with its own exit
    /* 5 */ MODPLACE_EXIT,      // One of the scene's exits sent to another entrance
    /* 6 */ MODPLACE_TRANSITION, // A door between rooms: its params (lock, switch flag, shutter kind) changed, or it's
                                 // left out (MODPLACE_LEAVE_OUT)
    /* 7 */ MODPLACE_DROP,       // An enemy of the room's beaten while the condition holds (its health 0, then gone):
                                 // newId with params spawned where it fell. The enemy is the actorId whose home is the
                                 // line's pos exactly (its room entry's or ADD line's place, as a stand-in is matched by
                                 // its new place): of several of one kind, only that one drops. One line a scene
    /* 8 */ MODPLACE_GROTTO      // The room's grotto holes (Door_Ana, every kind) that lead into the game's grottos
                                 // (SCENE_KAKUSIANA) lead to `entrance` instead: as Link drops into one (the frame his
                                 // fall's scene change begins) the change is sent there with its own fade, and his way
                                 // back is marked at the hole as a grotto marks it (respawn[RESPAWN_MODE_UNK_3], his
                                 // grotto start), which an exit 0xFFFF of the scene it leads to takes him to: he springs
                                 // back out of the hole he fell through. Never a hole to anywhere else (the Deku
                                 // Playground's), nor the grottos' scene's rooms walked into by a floor (the Lens of
                                 // Truth's cave, Deku Palace's tunnels)
} ModPlaceWhat;

// The scene's exits are copied up to this one: a DOOR's own exits are from here (no scene of the game's names one this
// high: floors can't, tools/check_places.py checks the actors of a scene with a DOOR or EXIT line by their type with
// the user's ROM extracted, and tools/kit.py room --all every scene's)
#define MODPLACE_EXIT_FIRST 0x40
// A scene's own exits for its DOOR lines, from MODPLACE_EXIT_FIRST
#define MODPLACE_EXIT_MAX 16

#define MODPLACE_ALL_ROOMS (1 << 0) // ADD: spawned into room -1, kept through the scene's rooms (ModActor_Spawn's
                                    // MOD_SPAWN_ALL_ROOMS); it isn't spawned again while it's there
#define MODPLACE_NOT_ENEMY (1 << 1) // ADD: an enemy moved to ACTORCAT_MISC (its death doesn't clear the room), and
                                    // with it into room -1 as ALL_ROOMS (MOD_SPAWN_NOT_ENEMY)
#define MODPLACE_WAY_BACK (1 << 2)  // DOOR: going through it marks where Link comes back to, which an exit 0xFFFF of
                                    // the scene it leads to takes him to (as a grotto's does, with a black fade);
                                    // EXIT (a NEW_EXIT's threshold): taking it marks pos, facing rot.y, the spot
                                    // beside the threshold he comes back to
#define MODPLACE_LEAVE_OUT (1 << 3) // TRANSITION: the door isn't spawned this visit (its rooms stay joined: never
                                    // the only way between two rooms)
#define MODPLACE_OFF_GROUND (1 << 4) // ADD, REPLACE: not standing on the scene's floor (a view, a flyer, a platform):
                                     // only tools/check_places.py reads it (with the user's ROM it checks the rest
                                     // stand on a floor that's no exit, void or water)
#define MODPLACE_ARRIVE (1 << 5)     // EXIT: Link lands at pos, facing rot.y (degrees), in room params of the scene its
                                     // entrance leads to (through the game's respawn data, as the way back does: no
                                     // spawn of the scene's own), and a void-out or game over there brings him back
                                     // to that spot. Never into a scene of the mod's own (it has spawns of its own)
#define MODPLACE_NEW_EXIT (1 << 6)   // EXIT: an index the scene's floors and actors don't name (a redirect's do), named
                                     // by a solid piece's floor: a MOD_SOLID_THRESHOLD's, 0x12 (modelkit.PIECE_EXIT,
                                     // 19, less 1), ADDed under the same condition. Only tools/check_places.py reads it
                                     // (with the user's ROM it proves the index free in the scene)

/**
 * A line of sPlaceLines (z_mod_place.c). What each kind reads; the rest is 0. Positions and rotations are the scene's
 * own units, rotations in degrees as the scene's entries have them (tools/kit.py room prints both)
 */
typedef struct ModPlaceLine {
    u8 what;          // ModPlaceWhat
    s8 room;          // The room whose list it's in (-1: every room of the scene). TRANSITION: one of the door's rooms,
                      // or -1; GROTTO: the room whose holes it sends, or -1
    u8 flags;         // MODPLACE_*
    u8 exit;          // EXIT: the scene's exit index (below MODPLACE_EXIT_FIRST); DOOR: its own, from
                      // MODPLACE_EXIT_FIRST, one per door of the scene
    s16 actorId;      // ADD: what is put in (ACTOR_*); SKIP, REPLACE, TRANSITION, DROP: the entry it matches
    s16 newId;        // REPLACE: what is put in instead (ACTOR_*); DROP: what it drops
    s16 params;       // ADD, REPLACE, DROP: what's put in's params; TRANSITION: the door's new params (its low 10 bits);
                      // EXIT with MODPLACE_ARRIVE: the room Link lands in
    s16 objectId;     // ADD, REPLACE: what's put in's object (OBJECT_*, as its profile names it), loaded into the room
                      // when the room doesn't load it itself
    Vec3s pos;        // ADD, DOOR: where; SKIP, REPLACE, TRANSITION, DROP: the matched entry's place, exactly; EXIT with
                      // MODPLACE_ARRIVE: where Link lands, in the scene its entrance leads to; with MODPLACE_WAY_BACK:
                      // where he comes back to, beside the threshold
    Vec3s rot;        // ADD: its rotation; DOOR, EXIT with MODPLACE_ARRIVE or _WAY_BACK: only y, which way it (Link)
                      // faces
    Vec3s newPos;     // REPLACE: where it goes instead (the matched place, for it to stay)
    u16 entrance;     // DOOR, EXIT, GROTTO: where it leads, ENTRANCE(scene, spawn)
    ModBossCond cond; // The scene (MODCOND_VARIANTS for its variants too), its layer (MODCOND_ANY_LAYER),
                      // halfDays (an ADD's or a DOOR's actor's own too: the next half-day's pass takes it away as it
                      // would one of the room's), time, need/unless flags (a place flag too: { MOD_FLAG_SAVED,
                      // MOD_PLACE_FLAG_* }, an event's saved state), item, forms, mask, spawn. Never ANY_SCENE, ROOM
                      // (the line's room is asked), STAGE, NOT_BEATEN or NEVER_BEATEN (a boss's)
} ModPlaceLine;

// The scene's DROP line as ModPlace_Drop watches it, every frame (the play test reads it: tools/playtest/mm.py's
// LAYOUT, mm.Game.drop_watch)
typedef struct ModPlaceDrop {
    /* 0x00 */ const ModPlaceLine* line; // The scene's DROP line (NULL: none)
    /* 0x04 */ struct Actor* of;         // Its enemy once it's beaten, while it falls (NULL before, and once it's gone)
    /* 0x08 */ Vec3f at;                 // Where that was last
    /* 0x14 */ u8 due;                   // It's gone, and what it drops waits for the actors' heap's room
} ModPlaceDrop; // size = 0x18

extern ModPlaceDrop gModPlaceDrop;

// Whether `actor` was put into this scene by an ADD line (of its actor, at its place: what the line spawned), and that
// line's place in `pos`: what happens to it there can be remembered by it, as by one of the room's own entries
s32 ModPlace_LineOf(struct PlayState* play, struct Actor* actor, Vec3s* pos);
// A stand-in: an actor a REPLACE line put in for one of the room's own (the line's new actor at its new place) is that
// one to every feature that asks who it is (the NPC kills, the revolver's shard, the truck's mark, the reactions
// table). Which actor it stands in for (the line's ACTOR_*), and that entry's place in `pos` (NULL: not wanted); 0
// when it stands in for none
s16 ModPlace_StandsFor(struct Actor* actor, Vec3s* pos);
// Whether `actor` is `actorId` (ACTOR_*): that actor, or its stand-in
#define ModPlace_Is(actor, actorId) (((actor)->id == (actorId)) || (ModPlace_StandsFor((actor), NULL) == (actorId)))
// The actor that is `id` in this scene: one of its own (ModActor_Find's, any params), or the stand-in a REPLACE line
// put in for it; NULL with neither
struct Actor* ModPlace_Find(struct PlayState* play, s16 id);
// A stand-in whose story is over while Link is in its room (the burned town's Salesman, once the town has cooled)
// gives its place back: the room's own entry put back in its list and spawned as the room has it, the stand-in
// killed. False (nothing changed) for an actor that stands in for none, or whose entry isn't this room load's
s32 ModPlace_GiveBack(struct PlayState* play, struct Actor* actor);
// The dispatcher's (z_mod_hooks.c): the scene's lines found, its exits taken and its doors between rooms changed, at
// its start; a room's pass; the exits sent elsewhere and a DROP's enemy watched every frame; a door's way back marked
// as Link goes through it
void ModPlace_OnSceneStart(struct PlayState* play);
// A round trip to another scene and back to Link's own spot (a flashback: docs/adding-things.md, "A flashback"). Mark
// is called in the scene he leaves, before its ModScene_Go: his spot, facing and room are kept as the way back keeps a
// door's (respawn[RESPAWN_MODE_UNK_3], standing: PLAYER_START_MODE_B), and a way back pending there is dropped, so
// it's called only where none is (never in a scene whose way out is the way back: scenekit.RESPAWN_WRITERS, which
// check_scenes reads). Go is called in the other scene, by the actor that sends him home: ModScene_Go to the marked
// entrance (transIn, transOut and musicFade as ModScene_Go's), landing at the marked spot as the way back's exit 0xFFFF
// lands him (respawnFlag 4), where a void-out or a game over then brings him back (ModPlace_OnSceneStart). False while
// a scene change is already on (nothing changed): call it every frame until it's true. A file that calls Go asks
// ModScene_Arrived of a MOD_CARRY bit that the file calling Mark carries with ModScene_Carry (check_kit_calls.py)
void ModPlace_MarkReturn(struct PlayState* play);
s32 ModPlace_GoReturn(struct PlayState* play, u8 transIn, u8 transOut, s16 musicFade);
// The way back marked for a game that begins in a scene whose way out is the way back, Link come into it by no door (the
// Zelda maker's projects): as a MODPLACE_WAY_BACK door at `pos` of the scene `entrance` leads into, in its `room`, facing
// `facing` (degrees), marks it for whoever goes through it from its front. Called before that scene is entered, from an
// onSceneEnter row (it reads no scene)
void ModPlace_MarkWayOut(u16 entrance, s32 room, const Vec3s* pos, s16 facing);
void ModPlace_OnRoomActors(struct PlayState* play, s32 prevHalfDay, s32 halfDay);
void ModPlace_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModPlace_Post(struct PlayState* play, struct Player* player);
// More lines, read after sPlaceLines' from the next scene's start on: a table like it, its end a MODPLACE_NONE line,
// kept in RAM while it's registered (NULL: none). For lines that come from data rather than the code (the Zelda
// maker's runtime reads a project's from the ROM: maker/README.md); tools/check_places.py checks only sPlaceLines'
void ModPlace_AddLines(const ModPlaceLine* lines);

#endif
