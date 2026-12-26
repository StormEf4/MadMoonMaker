#ifndef Z_EN_MAKER_SHOT_H
#define Z_EN_MAKER_SHOT_H

#include "global.h"
#include "mod_boss.h"
#include "mod_maker_item.h"
#include "mod_maker_model.h"

// A press's blows of one of the project's items (maker/README.md, "Items"): a shot, a fire shot, a swing's shots round
// Link, a throw out and back, or a smash on the ground before him (its record's use: MOD_MAKER_ITEM_USE_SHOT, _FIRE,
// _SWING, _THROW, _SMASH). Its params are its slot (record n of MOD_MAKER_TABLE_ITEMS is the item ITEM_MOD_MAKER_n);
// spawned by the item's press at Link's feet, turned the way he faces (ModMakerItem_Use, the code segment's), it goes
// once its blows are done
#define EN_MAKER_SHOT_SLOT(params) ((params) & ((1 << MOD_MAKER_ITEM_SLOT_BITS) - 1))

#define EN_MAKER_SHOT_CARRY 3 // The drops a throw brings back at once, at most

typedef enum EnMakerShotPhase {
    /* 0 */ EN_MAKER_SHOT_OUT,  // Its shots fly (a throw: away from him)
    /* 1 */ EN_MAKER_SHOT_BACK, // A throw: back to his hand
    /* 2 */ EN_MAKER_SHOT_RAISE, // A smash: it comes down
    /* 3 */ EN_MAKER_SHOT_LAND  // A smash: its blow's on the ground
} EnMakerShotPhase;

typedef struct EnMakerShot {
    /* 0x000 */ Actor actor;
    /* 0x144 */ ModLinkShots shots; // Its shots: Link's side's (the overlay kit src/kit/mod_link_shots.inc.c)
    /* ..... */ u8 use;      // Its record's (MOD_MAKER_ITEM_USE_*)
    /* ..... */ u8 color[3]; // Its streaks'
    /* ..... */ u8 on;       // Its shots set up (its collider made: Destroy takes it down)
    /* ..... */ u8 strikes;  // How many blows its spheres landed (read by the play test)
    /* ..... */ s16 struckId; // The actor its last blow landed on (-1: none yet; read by the play test)
    /* ..... */ u8 phase;    // EnMakerShotPhase
    /* ..... */ u8 hasModel; // Drawn as `model` (its record's), once that's in
    /* ..... */ s16 timer;   // Frames in its phase
    /* ..... */ u8 swung;    // (A smash) he's playing his swing
    /* ..... */ s16 size;    // Its model's size, turn and shift (ModMakerItemRec's)
    /* ..... */ Vec3s turn;
    /* ..... */ Vec3s shift;
    /* ..... */ s16 reach;   // Its record's
    /* ..... */ u8 speed;
    /* ..... */ u8 carried;  // Drops brought back, counted (read by the play test)
    /* ..... */ Actor* carry[EN_MAKER_SHOT_CARRY]; // The drops it's bringing back (its own hold: ModActor_Take)
    /* ..... */ ModMakerModel model;
} EnMakerShot;

#endif
