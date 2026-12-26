#ifndef MOD_SCHEDULE_H
#define MOD_SCHEDULE_H

#include "ultra64.h"
#include "z64path.h"
#include "mod_event.h"

struct Actor;
struct PlayState;

/**
 * Mod: days and hours (6.4). Where a person of the mod's is at each hour of the three days is a table in its own data,
 * ModScheduleLine, one line for each stretch of time it's somewhere: the days and hours the line holds, the scene (and
 * room) it's in then, what it's doing (a state number of the actor's own: standing, walking, selling...), the path it
 * walks or the spot it stands at, and a test (a ModCond: a flag, an item Link has, a form). The first line that holds
 * is where it is; when none does, it's away.
 *
 *     static Vec3s sWalk[] = { { 0, 0, 0 }, { 170, 0, 0 }, { 170, 0, 330 } }; // From its home: x to its left, z ahead
 *     static Vec3s sEvening[] = { { 170, 0, 330 } };                         // A path of one point: a spot
 *     static ModPath sPaths[] = { MODPATH_FROM_HOME(sWalk), MODPATH_FROM_HOME(sEvening) };
 *     static const ModScheduleLine sHours[] = {
 *         // days, from, to, scene, room, doing, path, cond
 *         { MODSCHEDULE_EVERY_DAY, CLOCK_TIME(6, 0), CLOCK_TIME(12, 0), MODSCHEDULE_ANY_SCENE, MODSCHEDULE_ANY_ROOM,
 *           X_STAND, MODSCHEDULE_HOME, MODSCHEDULE_ALWAYS },  // The morning at home
 *         { MODSCHEDULE_EVERY_DAY, CLOCK_TIME(12, 0), CLOCK_TIME(18, 0), MODSCHEDULE_ANY_SCENE, MODSCHEDULE_ANY_ROOM,
 *           X_WALK, 0, MODSCHEDULE_ALWAYS },                  // The afternoon walking its path, from 12:00 to 18:00
 *         { MODSCHEDULE_EVERY_DAY, CLOCK_TIME(18, 0), CLOCK_TIME(0, 0), MODSCHEDULE_ANY_SCENE, MODSCHEDULE_ANY_ROOM,
 *           X_STAND, 1, MODSCHEDULE_ALWAYS },                 // The evening at the walk's end; after midnight, away
 *     };
 *
 * The actor reads it from its update, every frame: ModSchedule_Place puts it where the clock says, on its line's path
 * (its place a function of the clock: walked from the path's start at the line's `from` to its end at its `to`, at an
 * even pace, straight from point to point), at the line's spot or at its home, and hides it while no line holds (no
 * draw, no lock-on, nothing of the mod's aims at it: every feature passes over an actor with no draw) until one does.
 * Nothing is saved: a place is the clock's, so a person is where the clock says whenever it's looked at. The clock
 * stops in a time stop, in a boss fight (MODBOSSFIGHT_HOLD_CLOCK), while a text box is up and in a cutscene, and jumps
 * with the Song of Double Time: the person stands still with it, and is where the clock says when it moves again, as
 * the game's people are.
 *
 * A place line (5.1) spawns the person for its half-days; its schedule says the hours. A person who's in two scenes in
 * a day is an actor placed in each (two place lines), both reading the same table: each instance holds only the lines
 * of its own scene (and room). It's an overlay kit (docs/how-it-works.md, "Memory"): src/kit/mod_schedule.inc.c, static
 * functions the actor includes once, after its own header. A person with hours starts from tools/kit.py new-actor
 * --kind npc --schedule (docs/adding-things.md, "A person with hours").
 *
 * A time stop wins: it all runs from the actor's update, which a time stop freezes, and the clock stops with
 * it.
 *
 * The functions (src/kit/mod_schedule.inc.c):
 * - void ModSchedule_Init(ModSchedule* sch, const ModScheduleLine* lines, s32 count, const ModCond* conds,
 *   const ModPath* paths, struct PlayState* play, struct Actor* actor): from Init, after the actor is set up. Its tests
 *   and paths are the actor's own lists (a line's `cond` and `path` are places in them; NULL with none). It places it
 *   at once (hidden if no line holds), so it's never seen a frame where it shouldn't be.
 * - void ModSchedule_Place(ModSchedule* sch, struct PlayState* play, struct Actor* actor): every frame from its update,
 *   before it moves (Actor_MoveWithGravity: its height is the floor's, by its gravity). It sets its x and z (and its
 *   height too, when it comes back or jumps), hides or shows it, and says which line holds (ModSchedule_Line) and the
 *   way it faces (ModSchedule_Yaw). An actor that's hidden does nothing but wait: no talk (ModTalk_End first if one
 *   was on), no collision.
 * - s32 ModSchedule_Now(lines, count, play, conds): the line that holds now, MODSCHEDULE_AWAY if none (a pure query:
 *   any actor may ask where a person is), whatever room; ModSchedule_NowIn(..., room) for an instance in `room`.
 */

// A line's `days`: the game's day, which turns at 6:00 (the night after a day is that day's until dawn, as the game's
// people have it); MODSCHEDULE_EVERY_DAY (0) for all three
#define MODSCHEDULE_DAY_1 (1 << 1)
#define MODSCHEDULE_DAY_2 (1 << 2)
#define MODSCHEDULE_DAY_3 (1 << 3)
#define MODSCHEDULE_EVERY_DAY 0
// A line's `scene`: any (a person placed in one scene only)
#define MODSCHEDULE_ANY_SCENE -1
// A line's `room`: an instance placed in any room
#define MODSCHEDULE_ANY_ROOM -1
// A line's `path`: at its home (where its place line puts it, facing that way)
#define MODSCHEDULE_HOME -1
// A line's `cond`: none, it always holds (its days and hours, its scene and room, still asked)
#define MODSCHEDULE_ALWAYS 0xFF
// ModSchedule_Now's answer when no line holds: the person is away (hidden)
#define MODSCHEDULE_AWAY -1

typedef struct ModScheduleLine {
    /* 0x0 */ u8 days;   // MODSCHEDULE_DAY_* together, or MODSCHEDULE_EVERY_DAY
    /* 0x2 */ u16 from;  // CLOCK_TIME(hr, min): the line holds from `from` up to `to` (to < from: across midnight;
    /* 0x4 */ u16 to;    // the same: all day), as a ModCond's hours do
    /* 0x6 */ s16 scene; // Where (SCENE_*): in any other scene the line doesn't hold. MODSCHEDULE_ANY_SCENE: any
    /* 0x8 */ s8 room;   // Only for the instance placed in this room. MODSCHEDULE_ANY_ROOM: any
    /* 0x9 */ u8 doing;  // The actor's own state number while it holds (stand, walk, sell, sleep...)
    /* 0xA */ s8 path;   // A place in its ModPath list: walked from its start at `from` to its end at `to` (a path of
                         // one point: a spot it stands at). MODSCHEDULE_HOME: at its home
    /* 0xB */ u8 cond;   // A place in its ModCond list: the line holds only while it does. MODSCHEDULE_ALWAYS: none
} ModScheduleLine; // size = 0xC

// ---------------------------------------------------------------------------------------------------------------------
// Paths: a Path of the game's (z64path.h: a count and its points, read through Lib_SegmentedToVirtual, which leaves an
// address in RAM as it is), so the scene's own and the actor's own are one kind of thing

typedef Path ModPath;

// A path's `customValue` (the actor's own): its points are from the actor's home, turned with it (x to its left, y
// up, z ahead): it walks the same wherever its place line puts it
#define MODPATH_HOME 1

// A path of the actor's own, its points (Vec3s, world units) in the world
#define MODPATH(points) { ARRAY_COUNT(points), ADDITIONAL_PATH_INDEX_NONE, 0, points }
// A path of the actor's own, its points from its home (MODPATH_HOME)
#define MODPATH_FROM_HOME(points) { ARRAY_COUNT(points), ADDITIONAL_PATH_INDEX_NONE, MODPATH_HOME, points }
// The scene's own path `n` (its SCENE_CMD_PATH_LIST: tools/kit.py room prints a scene's, numbers only; a scene of the
// mod's own has its description's, scenekit.ScenePath, in order), read where the game keeps it (play->setupPathList) as
// the game's people read theirs. The list has no length: `n` must be one of the scene's (a scene with no list: home)
#define MODPATH_SCENE(n) { 0, (n), 0, NULL }

typedef struct ModSchedule {
    /* 0x00 */ const ModScheduleLine* lines;
    /* 0x04 */ const ModCond* conds;
    /* 0x08 */ const ModPath* paths;
    /* 0x0C */ void (*draw)(struct Actor*, struct PlayState*); // Its draw: none while it's away, given back after
    /* 0x10 */ u32 attention;  // ACTOR_FLAG_ATTENTION_ENABLED if it had it: off while it's away (no lock-on)
    /* 0x14 */ s16 yaw;        // The way it faces: walking, the way it goes; standing, its home's
    /* 0x16 */ u8 count;       // Its lines
    /* 0x17 */ s8 line;        // The line that holds, MODSCHEDULE_AWAY while none does
    /* 0x18 */ u8 walking;     // On a walk's way (not yet at its end)
    /* 0x19 */ u8 placed;      // Placed once (what moves less than MODSCHEDULE_JUMP a frame is walked, not jumped)
} ModSchedule; // size = 0x1C

// The line that holds, MODSCHEDULE_AWAY while none does (it's hidden)
#define ModSchedule_Line(sch) ((sch)->line)
// Whether it's here (a line holds)
#define ModSchedule_Here(sch) ((sch)->line >= 0)
// What it's doing: the line's `doing`, -1 while it's away
#define ModSchedule_Doing(sch) (((sch)->line >= 0) ? (sch)->lines[(sch)->line].doing : -1)
// Whether it's walking a path (its line's, not yet at its end)
#define ModSchedule_Walking(sch) ((sch)->walking)
// The way it faces as its schedule has it: the way it walks, or its home's (or a spot's) standing
#define ModSchedule_Yaw(sch) ((sch)->yaw)
// The line that holds now, for any instance (whatever room): MODSCHEDULE_AWAY if none
#define ModSchedule_Now(lines, count, play, conds) \
    ModSchedule_NowIn((lines), (count), (play), (conds), MODSCHEDULE_ANY_ROOM)

#endif
