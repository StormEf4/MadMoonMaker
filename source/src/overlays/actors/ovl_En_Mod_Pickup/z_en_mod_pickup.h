#ifndef Z_EN_MOD_PICKUP_H
#define Z_EN_MOD_PICKUP_H

#include "global.h"
#include "mod_give.h"

/**
 * Mod: one of the mod's items lying where an enemy of the game's fell (a DROP line of the scene additions table,
 * src/mod_place.h: the place module spawns it where the enemy was last). Its params are a row of its table (its .c,
 * sRows): the item, its "got it" box, and the quest step it moves on once Link has it. Link walks into it and holds
 * it up (the give kit, src/mod_give.h). tools/kit.py new-place drop writes a row and its name here, the line's params.
 */

// Its rows' names, its params (tools/kit.py new-place drop adds one above the end, its number its row's place)
// (The end of the rows' names: tools/kit.py new-place drop adds new ones above this line)

typedef struct EnModPickup {
    /* 0x000 */ Actor actor;
    /* 0x144 */ ModGive give; // The hold-up as Link takes it
    /* 0x154 */ u8 giving;    // Link's walked into it: held up, until he's let go
    /* 0x156 */ s16 timer;    // Frames since it was spawned
    /* 0x158 */ s16 lost;     // Frames with no floor under it (it fell where none is: lost, dropped again next time)
} EnModPickup;

#endif
