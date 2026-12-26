#ifndef Z_OBJ_MOD_SOLID_H
#define Z_OBJ_MOD_SOLID_H

#include "global.h"
#include "mod_solid.h"
#include "mod_event.h"

// Its params are MODSOLID_PARAMS(piece, flag, variant) (mod_solid.h): a line of mod_solids.def, its flag, its variant

typedef struct ObjModSolid {
    DynaPolyActor dyna;        // Its collision (dyna.bgId, on once it fits: ModSolid_Attach)
    ColliderCylinder collider; // A crystal's: what hits it (round the whole piece)
    const ModSolidLine* line;  // Its line of mod_solids.def
    ModFlag flag;              // Its flag: the room's switch flag, or a place flag (MODSOLID_PLACE_FLAG)
    Vec3f far;                 // Its far end from home, in the world (its travel turned by its yaw)
    f32 length;                // How far that is
    f32 along;                 // How far it is along the way there (0 at home, 1 at its far end)
    f32 fallSpeed;             // FALL: how fast it's falling
    f32 reach;                 // How far its collision reaches from its middle, across (its bounds)
    s16 timer;                 // Frames since it was spawned
    s16 stateTimer;            // Frames left of what it's doing (a rest at the end of a move, a shake, gone)
    u8 state;                  // OBJMODSOLID_*: a move's way, a fall's stage
    u8 moving;                 // It moved last frame (its sound stops when it stops)
    u8 hitCooldown;            // A crystal's frames before another hit counts
    s8 shake;                  // A fall's shake before it drops, drawn only
} ObjModSolid;

#endif
