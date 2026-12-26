/*
 * File: mod_boss_leash.inc.c
 * Description: Mod - a boss's leash: never further than a radius from a spot across the ground, an overlay kit (see
 * mod_boss_terrain.h, ModBossHome)
 *
 * ModBossHome puts a boss back where it last stood once it's been somewhere it can't come back from; the playable area
 * (ModBossFight_Update) puts it back inside its fight. A leash is for a boss that keeps to its own ground before any
 * fight too (the first boss's flyer over his spot in Termina Field, patrolling, in its fight and its crash): it's held
 * to the circle's edge as it moves, its speed out of the circle lost, so it slides round the edge. Compiled into each
 * actor that uses it, its C file including mod_boss.h, then this file (#include "kit/mod_boss_leash.inc.c"). Static, so
 * two overlays that include it never define one symbol; UNUSED, so an actor that doesn't call it gets no warning.
 * Called from the boss's own update after it moves, so it holds still with it in stopped time.
 */

#ifndef MOD_BOSS_LEASH_INC_C
#define MOD_BOSS_LEASH_INC_C

#include "mod_boss.h"

/**
 * `pos` held within `radius` of `centre` across the ground (its height untouched): put back on the edge when it's past
 * it, and `vel`'s part out of the circle taken off (NULL: no speed of its own). True when it was held
 */
static UNUSED s32 ModBoss_Leash(Vec3f* pos, Vec3f* vel, Vec3f* centre, f32 radius) {
    f32 dx = pos->x - centre->x;
    f32 dz = pos->z - centre->z;
    f32 dist = sqrtf(SQ(dx) + SQ(dz));
    f32 out;

    if (dist <= radius) {
        return false;
    }
    pos->x = centre->x + dx * (radius / dist);
    pos->z = centre->z + dz * (radius / dist);
    if (vel != NULL) {
        out = (vel->x * dx + vel->z * dz) / dist;
        if (out > 0.0f) {
            vel->x -= out * dx / dist;
            vel->z -= out * dz / dist;
        }
    }
    return true;
}

#endif
