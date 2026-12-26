#ifndef Z_EN_MAKER_OCARINA_H
#define Z_EN_MAKER_OCARINA_H

#include "global.h"
#include "mod_maker_ocarina.h"

/**
 * Mod: the host of Ocarina of Time's creatures (mod_maker_ocarina.h): an unseen actor, in as long as the scene is once
 * one of them has come, whose overlay holds what their code calls that this game hasn't or does otherwise
 * (mod_maker_ocarina_calls.def), and their rules for a blow.
 */

#define EN_MAKER_OCARINA_BLOWS 16
// A switch flag that's always on: one whose code waits for a flag before it comes (makerkit's oot_actors.py)
#define EN_MAKER_OCARINA_SWITCH_ON 0x40

typedef struct EnMakerOcarina {
    /* 0x000 */ Actor actor;
    /* 0x144 */ PlayState* play;
    /* 0x148 */ ModMakerOcarinaData data; // That game's tables, from the player's ROM (8-byte aligned: a DMA's)
    // The last blows, as that game would have them (its creatures read what hit them by its weapon)
    /* 0x608 */ ColliderElement blows[EN_MAKER_OCARINA_BLOWS];
    /* 0x888 */ s32 blow; // The last of them written
    /* 0x88C */ u32 switches[2]; // Their switch flags, their own: a project's are its maker's to say (a room's long)
    /* 0x894 */ s8 room; // The room those are of
} EnMakerOcarina;

#endif
