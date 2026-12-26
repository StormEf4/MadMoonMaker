/*
 * File: mod_hook.inc.c
 * Description: Mod - the hookshot's own state, the overlay kit of ovl_Arms_Hook (the hookshot holding onto anything)
 *
 * What the mod's hookshot keeps from one frame to the next (the ability registry's MOD_POWER_HOOKSHOT_ANY: see
 * ModAbility_HookHolds, z_mod_ability.c): its tip's path last frame, to look along for what it went into without
 * hitting; whether it's stuck in a surface that isn't a target (Link's pulled to it next frame, unless the tip grabs
 * something first); and how much further Link drops at the end (off a ceiling: below it, not on top of it). The mod's
 * own state, kept here and asked through these queries, never fields of the game's ArmsHook (tools/check_hooks.py).
 *
 * One hookshot at a time (Player's), so one state: the hookshot's overlay's own, zeroed as it's loaded, and started
 * afresh each time it's fired (ModHookshot_Fired). Included once, by ovl_Arms_Hook through the patch
 * (#include "kit/mod_hook.inc.c"); its functions static, so it costs the code segment nothing (CLAUDE.md, "Code
 * and memory"). What a line goes into is the line kit's (kit/mod_line.inc.c, ModActor_LineHits), which
 * this includes.
 */

#include "global.h"
#include "mod_ability.h"
#include "mod_actor.h"
#include "kit/mod_line.inc.c"

typedef struct ModHookshot {
    /* 0x00 */ Vec3f pathFrom; // Its tip's place as last frame's move began...
    /* 0x0C */ Vec3f pathTo;   // ...and as it ended
    /* 0x18 */ u8 hasPath;     // Both are set: looked along this frame (ModHookshot_WentInto)
    /* 0x19 */ u8 stuck;       // Stuck in a surface that isn't a target
    /* 0x1C */ f32 drop;       // How much further Link drops at the end
} ModHookshot; // size = 0x20

static ModHookshot sModHookshot;

// Fired: nothing kept from its last shot
static void ModHookshot_Fired(void) {
    sModHookshot.hasPath = false;
    sModHookshot.stuck = false;
    sModHookshot.drop = 0.0f;
}

// It's taken hold of an actor (its tip's own hit): not stuck in the surface behind it any more (a Gold Skulltula's
// token on a wall), nor dropping Link below a ceiling
static void ModHookshot_Held(void) {
    sModHookshot.stuck = false;
    sModHookshot.drop = 0.0f;
}

// Whether it was stuck in a surface, and no longer: its time up (Link's pulled to it now) or its shot cancelled
static s32 ModHookshot_Unstick(void) {
    s32 was = sModHookshot.stuck;

    sModHookshot.stuck = false;
    return was;
}

// Stuck in a surface that isn't a target, facing `normalY` (under 0: a ceiling, which Link drops further from)
static void ModHookshot_Stick(f32 normalY) {
    sModHookshot.stuck = true;
    if (normalY < 0.0f) {
        sModHookshot.drop = 30.0f;
    }
}

// How much further Link drops as he's pulled to it (0, or more off a ceiling)
static f32 ModHookshot_Drop(void) {
    return sModHookshot.drop;
}

// Its tip's move this frame begins at `pos`...
static void ModHookshot_MoveFrom(Vec3f* pos) {
    Math_Vec3f_Copy(&sModHookshot.pathFrom, pos);
}

// ...and ends at `pos`: looked along next frame
static void ModHookshot_MoveTo(Vec3f* pos) {
    Math_Vec3f_Copy(&sModHookshot.pathTo, pos);
    sModHookshot.hasPath = true;
}

/**
 * What its tip's path last frame went into without hitting it (people, signs...: ModActor_LineHits, whatever
 * ModAbility_HookHolds takes), looked along once, or NULL (nothing, or no path yet). `hitPos` gets where. One found
 * holds it (ModHookshot_Held)
 */
static Actor* ModHookshot_WentInto(PlayState* play, Vec3f* hitPos) {
    Actor* actor;

    if (!sModHookshot.hasPath) {
        return NULL;
    }
    actor = ModActor_LineHits(play, &sModHookshot.pathFrom, &sModHookshot.pathTo, hitPos, MOD_ACTOR_HOOK_PASSES,
                              ModAbility_HookHolds);
    sModHookshot.hasPath = false;
    if (actor != NULL) {
        ModHookshot_Held();
    }
    return actor;
}
