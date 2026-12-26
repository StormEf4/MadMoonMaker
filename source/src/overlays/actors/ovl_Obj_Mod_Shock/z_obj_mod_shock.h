#ifndef Z_OBJ_MOD_SHOCK_H
#define Z_OBJ_MOD_SHOCK_H

#include "global.h"
#include "mod_solid.h"
#include "mod_event.h"

/**
 * The kit's things a shock wakes (mod_shock.h): its kind, its switch flag and one more number in its params,
 * OBJ_MOD_SHOCK_PARAMS(kind, flag, more):
 * - COIL: a dead coil on an iron post. A shock sets its flag, for good; `more` is a flag it needs set as it's struck
 *   (OBJ_MOD_SHOCK_NO_FLAG: none): a switch held down elsewhere, so the two are worked at once;
 * - POST: an iron post, one of a row sharing a flag, `more` its place in the row (0 first). A burst at one runs on to
 *   the next, and from the last sets the flag. A jolt only sparks;
 * - LIFT: a gear lift, `more` how far it rises (tens of units). A shock starts its engine: up if it's down, down if
 *   it's up, carrying whatever stands on it; its flag is set while it's up.
 */
#define OBJ_MOD_SHOCK_GET_SWITCH_FLAG(thisx) ((thisx)->params & 0x7F)
#define OBJ_MOD_SHOCK_GET_KIND(thisx) (((thisx)->params >> 7) & 3)
#define OBJ_MOD_SHOCK_GET_MORE(thisx) (((thisx)->params >> 9) & 0x7F)
#define OBJ_MOD_SHOCK_PARAMS(kind, flag, more) (((flag) & 0x7F) | (((kind) & 3) << 7) | (((more) & 0x7F) << 9))
#define OBJ_MOD_SHOCK_NO_FLAG 0x7F

typedef enum ObjModShockKind {
    /* 0 */ OBJ_MOD_SHOCK_COIL,
    /* 1 */ OBJ_MOD_SHOCK_POST,
    /* 2 */ OBJ_MOD_SHOCK_LIFT,
    /* 3 */ OBJ_MOD_SHOCK_KINDS
} ObjModShockKind;

typedef struct ObjModShock {
    DynaPolyActor dyna;   // Its collision (dyna.bgId, on once it fits: ModSolid_Attach)
    ColliderCylinder collider; // What a shock strikes
    ModFlag flag;
    f32 rise;             // A lift's: how far it rises
    f32 at;               // ... and how far up it is
    s16 timer;            // Frames since it was spawned
    s16 live;             // Frames a post holds a burst before passing it on, a coil's glow
    u8 kind;
    u8 more;
    u8 up;                // A lift's way: 1 up, 0 down
    u8 on;                // A coil woken, a lift moving
    u8 charged;           // A post given a burst by the one before it, to take next frame
} ObjModShock;

#endif
