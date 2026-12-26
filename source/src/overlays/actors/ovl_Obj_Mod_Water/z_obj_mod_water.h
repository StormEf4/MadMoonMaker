#ifndef Z_OBJ_MOD_WATER_H
#define Z_OBJ_MOD_WATER_H

#include "global.h"

struct ObjModWater;

typedef void (*ObjModWaterActionFunc)(struct ObjModWater*, PlayState*);

/*
 * Its params (a place line's, or a scene description's: OBJ_MOD_WATER_PARAMS):
 * - flag (bits 0-6): the switch flag it follows: set, its high level; clear, its low (or the other way, LOW_ON_FLAG);
 * - rise (bits 7-12): how far its high level is over its low, in OBJ_MOD_WATER_RISE_UNIT world units;
 * - BELL (bit 13): a bell's toll turns its flag over (an actor of the mod's that tolls it);
 * - LOW_ON_FLAG (bit 14): its flag set is its low level, clear its high (two waters on one flag, one filling as the
 *   other drains).
 * It's put over its water box (the scene's, its x and z inside it), at its low level (its y).
 *
 * Another actor turns a water's flag over with OBJ_MOD_WATER_TURN (the Drowned Bell's toll): the water sets or clears
 * it in its own update, never the asker. Every water on one flag asked in one frame turns it the same way (to the
 * other of what it read last), so it turns once, however many waters share it.
 */
#define OBJ_MOD_WATER_RISE_UNIT 20
#define OBJ_MOD_WATER_BELL (1 << 13)
#define OBJ_MOD_WATER_LOW_ON_FLAG (1 << 14)
#define OBJ_MOD_WATER_PARAMS(flag, rise, more) \
    (((flag) & 0x7F) | ((((rise) / OBJ_MOD_WATER_RISE_UNIT) & 0x3F) << 7) | (more))
#define OBJ_MOD_WATER_GET_SWITCH_FLAG(thisx) ((thisx)->params & 0x7F)
#define OBJ_MOD_WATER_GET_RISE(thisx) (((((thisx)->params) >> 7) & 0x3F) * OBJ_MOD_WATER_RISE_UNIT)

typedef struct ObjModWater {
    /* 0x000 */ Actor actor;
    /* 0x144 */ ObjModWaterActionFunc actionFunc;
    /* 0x148 */ WaterBox* box; // The scene's water box it moves (none: it's gone)
    /* 0x14C */ f32 level;     // Its surface now
    /* 0x150 */ f32 low;       // Its two levels: where it's put, and that and its rise
    /* 0x154 */ f32 high;
    /* 0x158 */ s16 timer;     // Frames since it was spawned (its ripples' scroll)
    /* 0x15A */ s16 stateTimer;
    /* 0x15C */ u8 flagSet;    // Its flag, as its last update read it
    /* 0x15D */ u8 turnTo;     // Asked to turn it over: OBJ_MOD_WATER_TURN_SET or _CLEAR, done in its next update
} ObjModWater; // size = 0x160

#define OBJ_MOD_WATER_TURN_SET 1
#define OBJ_MOD_WATER_TURN_CLEAR 2
#define OBJ_MOD_WATER_TURN(water) \
    ((water)->turnTo = (water)->flagSet ? OBJ_MOD_WATER_TURN_CLEAR : OBJ_MOD_WATER_TURN_SET)

#endif
