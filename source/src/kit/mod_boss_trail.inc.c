/*
 * File: mod_boss_trail.inc.c
 * Description: Mod - the boss kit's overlay kit for trails and timing: a swing's streak, a heavy blow's hit-stop, slow
 * motion, a move's frames and the health left (ModBossTrail, ModHitStop, ModBoss_SlowMotion, ModBossMove_Frames,
 * ModHealth_Fraction: mod_boss_combat.h)
 *
 * Compiled into each actor that uses them (its C file includes mod_boss.h or mod_enemy.h, then this file:
 * #include "kit/mod_boss_trail.inc.c"; the death and poise kits include it too): the overlay-kit rule (CLAUDE.md, "Code
 * and memory"), so they cost the code segment nothing (memory E6: they were its before), and two overlays that include
 * them never define one symbol. UNUSED: what an actor doesn't call costs it little. A move's step's frames as it counts
 * them (ModBossMove_StepFrames) stay the code segment's, which ModMove_Update reads too.
 *
 * A time stop wins: each is called from the actor's own update or draw, frozen with it.
 */

#ifndef MOD_BOSS_TRAIL_INC_C
#define MOD_BOSS_TRAIL_INC_C

#include "global.h"
#include "mod_boss.h"

static UNUSED f32 ModHealth_Fraction(ModBossHealth* hp) {
    return (hp->max > 0) ? (f32)hp->health / hp->max : 0.0f;
}

static UNUSED s32 ModBossMove_Frames(ModBossMove* move, s32 from, s32 to) {
    s32 frames = 0;
    s32 i;

    for (i = from; (i < to) && (move->steps != NULL) && (move->steps[i].frames != 0); i++) {
        frames += ModBossMove_StepFrames(move, &move->steps[i]);
    }
    return frames;
}

static UNUSED void ModHitStop(Actor* boss, s16 frames) {
    // A freeze timer of n holds n - 1 updates. A time stop only ever tops it up, so this can't cut a stop short
    frames = CLAMP(frames, 0, 4) + 1;
    if (boss->freezeTimer < frames) {
        boss->freezeTimer = frames;
    }
}

static UNUSED void ModBoss_SlowMotion(PlayState* play) {
    // The game's own hold (Player's sword hits, the finishing blow): the next frame is held, then one runs
    if (play->actorCtx.freezeFlashTimer == 0) {
        play->actorCtx.freezeFlashTimer = 1;
    }
}

static UNUSED void ModTrail_Push(ModBossTrail* trail, Vec3f* pos) {
    s32 i;

    for (i = MODBOSS_TRAIL_POINTS - 1; i > 0; i--) {
        trail->point[i] = trail->point[i - 1];
    }
    trail->point[0] = *pos;
    if (trail->count < MODBOSS_TRAIL_POINTS) {
        trail->count++;
    }
}

static UNUSED void ModTrail_Fade(ModBossTrail* trail) {
    if (trail->count > 0) {
        trail->count--;
    }
}

static UNUSED void ModTrail_Draw(ModBossTrail* trail, PlayState* play, f32 width, u8 r, u8 g, u8 b) {
    s32 i;

    if (trail->count < 2) {
        return;
    }
    ModBoss_StreakSetup(play);
    for (i = 0; i < trail->count - 1; i++) {
        f32 age = 1.0f - (f32)i / MODBOSS_TRAIL_POINTS;

        ModBoss_DrawStreak(play, &trail->point[i], &trail->point[i + 1], width * age, r, g, b, (u8)(200.0f * age));
    }
}

#endif
