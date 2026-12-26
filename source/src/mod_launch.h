#ifndef MOD_LAUNCH_H
#define MOD_LAUNCH_H

#include "ultra64.h"
#include "z64math.h"

/**
 * Mod: the launch kit, an actor sent flying by something of the mod's (the paddle, the flat Fierce Deity's Sword's:
 * what it bats goes up into the sky, a projectile back at its sender). Its functions are the overlay kit
 * src/kit/mod_launch.inc.c's, compiled into each actor that includes it (static: two overlays never define one
 * symbol); its state, ModLaunch, is the caller's own, kept in its instance (this header, so an actor's struct and the
 * play test's layout can hold it).
 *
 * The flier is taken with ModActor_Take under its owner's holder (mod_actor.h's ModActorHolder: one owner moves an
 * actor at a time, so telekinesis never lifts what's flying) through the scene's rooms, held still while it flies (its
 * update doesn't run: the kit moves it, and tumbles it by its tilt, which the hold gives back) and let go by its
 * owner when the flight says so. Each frame its owner asks ModLaunch_Fly, from its update, which answers:
 * - MODLAUNCH_FLYING: still on its way;
 * - MODLAUNCH_TOP: a SKY flight at its top (its rise spent, a ceiling over it, or MODLAUNCH_SKY_FRAMES): still held,
 *   high over where it was struck but never out of the camera's sight (its own update must run once it's let go:
 *   an actor out of view with no UPDATE_CULLING_DISABLED doesn't update);
 * - MODLAUNCH_HIT: a BACK flight met something: an actor the owner may strike (`hit`, a body within its reach: the
 *   kit's refusals are the owner's, ModLaunch_Refuses), a wall (`hit` NULL), or ran MODLAUNCH_BACK_FRAMES; still held;
 * - MODLAUNCH_DOWN: a FALL flight on the ground (ModBoss_FloorBelow), let go there;
 * - MODLAUNCH_GONE: the flier's gone (killed, out of its list, or let go by the kit: a claim, a kill), forgotten.
 * What's let go flies no more: ModLaunch_Let (released, its freeze cut: the owner's own hold, topped up every frame,
 * so its update runs again this frame), ModLaunch_End (released, then killed: a hold is never left on a dead actor)
 * and ModLaunch_Fall (taken again and carried down to the ground: one that hovers once let go, a pot whose floor was
 * its rest). Walls stop it (ModBoss_WallBetween, the terrain kit's: never BgCheck_* by hand). Its owner lets
 * everything go in its Destroy (ModActor_ReleaseAll of its holder, and nothing more while the scene ends:
 * ModBoss_SceneEnding); a new scene starts with no holds.
 *
 * Everything is called from its owner's update, so frozen with it in stopped time: a flight holds still
 * there, and nothing is batted.
 */

// A flight's kind
#define MODLAUNCH_NONE 0 // A free slot
#define MODLAUNCH_SKY 1  // Up into the sky along a yaw, its rise slowing to its top
#define MODLAUNCH_BACK 2 // Straight back at its sender (a projectile batted)
#define MODLAUNCH_FALL 3 // Down to the ground where it is

// ModLaunch_Fly's answers
#define MODLAUNCH_GONE 0
#define MODLAUNCH_FLYING 1
#define MODLAUNCH_TOP 2
#define MODLAUNCH_HIT 3
#define MODLAUNCH_DOWN 4

#define MODLAUNCH_SKY_SPEED 26.0f   // A SKY flight leaves at this (units a frame)...
#define MODLAUNCH_SKY_PITCH 0x2400  // ...this far above level (about 50 degrees)...
#define MODLAUNCH_SKY_DRAG 1.6f     // ...its rise slowing by this a frame (to its top: about 120 up)...
#define MODLAUNCH_SKY_SLOW 0.85f    // ...and its way along slowing so (about 110 on: still in sight)
#define MODLAUNCH_SKY_FRAMES 14     // At its top by then, whatever's left of its rise
#define MODLAUNCH_BACK_SPEED 16.0f  // A BACK flight's least speed (half as fast again as it came, if faster)
#define MODLAUNCH_BACK_FRAMES 40    // ...and its longest
#define MODLAUNCH_BACK_REACH 20.0f  // It meets a body within this past the body's radius
#define MODLAUNCH_FALL_GRAVITY 1.5f // A FALL flight's gravity...
#define MODLAUNCH_FALL_MAX 20.0f    // ...and its fastest
#define MODLAUNCH_FALL_FRAMES 60    // Let go where it is by then (no ground under it)

typedef struct ModLaunch {
    /* 0x00 */ struct Actor* actor; // The flier: compared, never read until ModActor_Held says it's still the owner's
    /* 0x04 */ struct Actor* hit;   // MODLAUNCH_HIT's body met (compared, and alive as it was answered)
    /* 0x08 */ Vec3f vel;           // Units a frame
    /* 0x14 */ s16 id;              // The flier's actor id (ModActor_Alive asks it: memory given to another isn't it)
    /* 0x16 */ s16 frame;           // Frames into its flight
    /* 0x18 */ u8 kind;             // MODLAUNCH_* (NONE: free)
    /* 0x19 */ u8 owner;            // Its holder (MOD_ACTOR_HOLD_*)
} ModLaunch;                        // size = 0x1C

#endif
