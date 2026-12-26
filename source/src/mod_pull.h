#ifndef MOD_PULL_H
#define MOD_PULL_H

#include "ultra64.h"

/**
 * Mod: the pull kit, drops drawn to a point (the gold leaf's magnet: the rupees, hearts and magic jars near Link drawn
 * to his feet, where the game's own rule collects them). Its functions are the overlay kit src/kit/mod_pull.inc.c's,
 * compiled into each actor that includes it (static: two overlays never define one symbol); its state, ModPull, is the
 * caller's own, kept in its instance (this header, so an actor's struct and the play test's layout can hold it).
 *
 * A drop (the game's EnItem00: its kind by its params, MOD_PULL_*) is taken with ModActor_Take under its owner's
 * holder (mod_actor.h's ModActorHolder: one owner moves an actor at a time, so telekinesis never lifts a drop the leaf
 * draws), held still while it's drawn (its update doesn't run: it neither collects itself nor runs out on the way) and
 * let go at the point, where its own next update collects it (within EnItem00's 30 of Link), or where it is once it's
 * been drawn MOD_PULL_FRAMES. One within MOD_PULL_ARRIVE of the point is never taken: it's there, and its update must
 * run to collect it. Only what can be reached in a line: nothing solid between it and the point (walls,
 * floors and ceilings, fences and grates: ModBoss_LineSolid), so a drop never comes through a floor. Its owner lets
 * everything go in its Destroy (ModPull_LetGo, or ModActor_ReleaseAll of its holder); a new scene starts with no holds.
 *
 * Everything is called from its owner's update, so frozen with it in stopped time.
 */

#define MOD_PULL_MAX 4           // Drops drawn at once
#define MOD_PULL_FRAMES 60       // A drop's drawn at most this long (3 s), then let go where it is
#define MOD_PULL_START 2.0f      // Its first speed (units a frame)...
#define MOD_PULL_ACCEL 1.0f      // ...up this much a frame...
#define MOD_PULL_SPEED_MAX 14.0f // ...to this (faster than Link runs)
#define MOD_PULL_ARRIVE 15.0f    // Let go at the point within this: its own update collects it (EnItem00's 30)
#define MOD_PULL_LIFT 15.0f      // The line's height over the drop and the point (ModBoss_LineSolid)

// What it draws (its `kinds`): the game's drops by their params (Item00Type)
#define MOD_PULL_RUPEES (1 << 0) // Green, blue, red, purple, huge
#define MOD_PULL_HEARTS (1 << 1) // A recovery heart, three hearts
#define MOD_PULL_MAGIC (1 << 2)  // A small or big magic jar

typedef struct ModPullOne { // A drop drawn now
    /* 0x0 */ struct Actor* item; // Compared, never read until ModActor_Held says it's still the owner's
    /* 0x4 */ f32 speed;          // Units a frame
    /* 0x8 */ u8 frames;          // Frames it's been drawn
} ModPullOne;                     // size = 0xC

typedef struct ModPull {
    /* 0x00 */ ModPullOne one[MOD_PULL_MAX];
    /* 0x30 */ u8 owner;   // Its holder (MOD_ACTOR_HOLD_*), ModPull_Init's
    /* 0x31 */ u8 count;   // Drops drawn now (one[0..count))
    /* 0x32 */ u16 pulled; // Drops brought to the point, counted (the play test's)
} ModPull;                 // size = 0x34

#endif
