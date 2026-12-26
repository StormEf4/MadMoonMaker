#ifndef Z_OBJ_MOD_ICE_H
#define Z_OBJ_MOD_ICE_H

#include "global.h"
#include "mod_solid.h"
#include "mod_event.h"

// Its params: the room's switch flag it sets as it's melted away (0x00-0x7E; 0x7F: none, back whenever the room is),
// and which ice it is. Already set: it's gone from the start. tools/scenes/mod_depths_ruins.py places them
#define OBJ_MOD_ICE_GET_SWITCH_FLAG(thisx) ((thisx)->params & 0x7F)
#define OBJ_MOD_ICE_GET_KIND(thisx) (((thisx)->params >> 7) & 3)
#define OBJ_MOD_ICE_PARAMS(kind, flag) ((((kind) & 3) << 7) | ((flag) & 0x7F))
#define OBJ_MOD_ICE_NO_FLAG 0x7F

// Which ice (its shape, tools/gen_solid_pieces.py)
typedef enum ObjModIceKind {
    /* 0 */ OBJ_MOD_ICE_WALL,   // A slab choking a way (ObjModIce)
    /* 1 */ OBJ_MOD_ICE_ENCASE, // A block round something frozen in it, held still until it's melted (ObjModIceEncase)
    /* 2 */ OBJ_MOD_ICE_FALLS,  // A frozen fall, a pit's floor to the ceiling (ObjModIceFalls): its flag is what the
                                // water it held does (the kit's rising water, Obj_Mod_Water, on the same flag)
    /* 3 */ OBJ_MOD_ICE_KINDS
} ObjModIceKind;

#define OBJ_MOD_ICE_MELT 40 // Frames it takes to melt away

typedef struct ObjModIce {
    /* 0x000 */ DynaPolyActor dyna;        // Its collision (dyna.bgId, on once it fits: ModSolid_Attach)
    /* 0x15C */ ColliderCylinder collider; // What fire strikes: a Fire Arrow's blow (DMG_FIRE_ARROW) and nothing else
    /* 0x1A8 */ Actor* held;               // What's frozen in it (ENCASE): the kit's hold (MOD_ACTOR_HOLD_ICE)
    /* 0x1AC */ ModFlag flag;              // Its switch flag (OBJ_MOD_ICE_NO_FLAG: none)
    /* 0x1B0 */ s16 timer;                 // Frames since it was spawned
    /* 0x1B2 */ s16 melt;                  // Frames into its melting (0: whole)
    /* 0x1B4 */ u8 kind;                   // ObjModIceKind
    /* 0x1B5 */ u8 looked;                 // It has looked for what's frozen in it (ENCASE: once, as it's first solid)
} ObjModIce; // size = 0x1B8

#endif
