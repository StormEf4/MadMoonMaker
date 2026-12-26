/*
 * File: mod_boss_blasts.inc.c
 * Description: Mod - the boss kit's overlay kit for blasts (ModBossBlasts, mod_boss.h)
 *
 * Balls of energy fired straight (ki blasts), blowing up wherever they hit (the first boss's barrage). Compiled into
 * the boss's own overlay (its C file includes mod_boss.h, then this file: #include "kit/mod_boss_blasts.inc.c"): the
 * overlay-kit rule (CLAUDE.md, "Code and memory"), so it costs the code segment nothing, and two overlays that include
 * it never define one symbol. UNUSED: what a boss doesn't call costs it little (IDO keeps an 8-byte stub of a static
 * function nothing calls). Their state is the boss's own (ModBossBlasts, in its struct); their blow on Link is the
 * kit's own pieces' (ModBoss_StrikeWith), and what they test and draw with the code segment's (ModBoss_LineSolid,
 * ModFx_Explode, ModFx_DrawFlame, the streaks).
 *
 * A time stop wins: everything here is called from the boss's own update and draw, frozen with it.
 */

#ifndef MOD_BOSS_BLASTS_INC_C
#define MOD_BOSS_BLASTS_INC_C

#include "global.h"
#include "mod_boss.h"

#define BLAST_HIT_RANGE 30.0f // From Link's chest: a direct hit
#define BLAST_TRAIL 2.5f      // Frames of its flight its streak covers
#define BLAST_FLAME_SCALE 0.0002f // A flame's scale for each unit of the explosion's radius

static UNUSED void ModBossBlasts_Clear(ModBossBlasts* blasts) {
    s32 i;

    for (i = 0; i < MOD_BOSS_BLASTS_MAX; i++) {
        blasts->blast[i].timer = 0;
    }
}

// One from `from` along `velocity`, for `frames`, blowing up `radius` round where it hits. It takes a free slot, or
// the oldest one
static UNUSED void ModBossBlasts_Fire(ModBossBlasts* blasts, Vec3f* from, Vec3f* velocity, s16 frames, s32 damage,
                                      f32 radius) {
    ModBossBlast* blast = &blasts->blast[0];
    s32 i;

    for (i = 0; i < MOD_BOSS_BLASTS_MAX; i++) {
        if (blasts->blast[i].timer <= 0) {
            blast = &blasts->blast[i];
            break;
        }
        if (blasts->blast[i].timer < blast->timer) {
            blast = &blasts->blast[i];
        }
    }
    blast->pos = *from;
    blast->velocity = *velocity;
    blast->timer = frames;
    blast->damage = damage;
    blast->radius = radius;
}

// Every frame, from the boss's update: they fly, and blow up on Link, the ground, walls, or when their time's up
static UNUSED void ModBossBlasts_Update(ModBossBlasts* blasts, PlayState* play, Actor* boss) {
    Vec3f feet;
    Vec3f chest;
    f32 wide;
    s32 i;

    // (Where the kit's pieces find him: his chest, or a body's that takes his blows, its width counted)
    wide = ModBoss_PlayerMark(play, &feet, &chest);
    blasts->frame++;
    for (i = 0; i < MOD_BOSS_BLASTS_MAX; i++) {
        ModBossBlast* blast = &blasts->blast[i];
        Vec3f next;
        Vec3f hit;

        if (blast->timer <= 0) {
            continue;
        }
        blast->timer--;
        next.x = blast->pos.x + blast->velocity.x;
        next.y = blast->pos.y + blast->velocity.y;
        next.z = blast->pos.z + blast->velocity.z;
        if (Math_Vec3f_DistXYZ(&blast->pos, &chest) < BLAST_HIT_RANGE + wide) {
            // Straight into him: his guard up towards it takes the hurt out of it, not the blast
            ModBoss_StrikeWith(play, boss, &blast->pos, Math_Vec3f_Yaw(&blast->pos, &chest), blast->damage,
                               MOD_REACT_KNOCKDOWN, 0, CLAMP_MAX(8.0f + blast->radius * 0.04f, 16.0f), 18.0f);
            ModFx_Explode(play, boss, &blast->pos, blast->radius, 0, 0);
            blast->timer = 0;
            continue;
        }
        if (ModBoss_LineSolid(play, &blast->pos, &next, &hit)) {
            blast->pos = hit;
            ModFx_Explode(play, boss, &blast->pos, blast->radius, blast->damage, (blast->radius >= 100.0f) ? 3 : 0);
            blast->timer = 0;
            continue;
        }
        blast->pos = next;
        if (blast->timer == 0) {
            ModFx_Explode(play, boss, &blast->pos, blast->radius, blast->damage, 0);
        }
    }
}

// Each a fireball in `prim` (its core) and `env` (its edge), with a streak behind it
static UNUSED void ModBossBlasts_Draw(ModBossBlasts* blasts, PlayState* play, u8* prim, u8* env) {
    s32 i;

    // The streaks first (the flames set up their own drawing)
    ModBoss_StreakSetup(play);
    for (i = 0; i < MOD_BOSS_BLASTS_MAX; i++) {
        ModBossBlast* blast = &blasts->blast[i];
        Vec3f tail;

        if (blast->timer <= 0) {
            continue;
        }
        tail.x = blast->pos.x - blast->velocity.x * BLAST_TRAIL;
        tail.y = blast->pos.y - blast->velocity.y * BLAST_TRAIL;
        tail.z = blast->pos.z - blast->velocity.z * BLAST_TRAIL;
        ModBoss_DrawStreak(play, &tail, &blast->pos, 6.0f + blast->radius * 0.1f, env[0], env[1], env[2], 150);
    }
    for (i = 0; i < MOD_BOSS_BLASTS_MAX; i++) {
        ModBossBlast* blast = &blasts->blast[i];
        Vec3f base;

        if (blast->timer <= 0) {
            continue;
        }
        // The flame stands on its base: lower it to centre it on the blast
        base = blast->pos;
        base.y -= 8.0f + blast->radius * 0.12f;
        ModFx_DrawFlame(play, &base,
                        blast->radius * BLAST_FLAME_SCALE * (1.0f + 0.15f * Math_SinS((blasts->frame + i * 5) * 0x3000)),
                        prim, env, blasts->frame + i * 9);
    }
}

#endif
