/*
 * File: mod_boss_bolts.inc.c
 * Description: Mod - the boss kit's overlay kit for bolts (ModBossBolts, mod_boss.h)
 *
 * Lightning, marked on the ground a moment before it strikes there (the first boss's; the prologue's in En_Story, for
 * show). Compiled into each overlay that calls it down (its C file includes mod_boss.h, then this file: #include
 * "kit/mod_boss_bolts.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"; no overlay loaded at the measured
 * tightest moment calls it), so it costs the code segment nothing, and two overlays that include it never define one
 * symbol. UNUSED: what an actor doesn't call costs it little (IDO keeps an 8-byte stub of a static function nothing
 * calls). Their state is the caller's own (ModBossBolts, in its struct); their blow on Link is the kit's own pieces'
 * (ModBoss_StrikeWith), and what they test and draw with the code segment's (ModBoss_FloorBelow,
 * ModBoss_FlashLightning, ModFx_DrawFlame, the streaks).
 *
 * A time stop wins: everything here is called from its actor's own update and draw, frozen with it.
 */

#ifndef MOD_BOSS_BOLTS_INC_C
#define MOD_BOSS_BOLTS_INC_C

#include "global.h"
#include "mod_boss.h"

#define BOLT_STRIKE_FRAMES 8
#define BOLT_HEIGHT 900.0f
#define BOLT_REACH 75.0f
#define BOLT_SEGMENTS 7

static UNUSED u8 sBoltPrim[3] = { 230, 220, 255 };
static UNUSED u8 sBoltEnv[3] = { 120, 60, 255 };

static UNUSED void ModBossBolts_Clear(ModBossBolts* bolts) {
    s32 i;

    for (i = 0; i < MOD_BOSS_BOLTS_MAX; i++) {
        bolts->bolt[i].warn = 0;
        bolts->bolt[i].strike = 0;
    }
}

// Lightning on the ground under `pos`, after `warn` frames. Link within reach when it strikes is electrocuted
static UNUSED void ModBossBolts_Call(ModBossBolts* bolts, PlayState* play, Vec3f* pos, s16 warn, s32 damage) {
    s32 i;

    for (i = 0; i < MOD_BOSS_BOLTS_MAX; i++) {
        ModBossBolt* bolt = &bolts->bolt[i];

        if ((bolt->warn <= 0) && (bolt->strike <= 0)) {
            f32 floorY = ModBoss_FloorBelow(play, pos, 200.0f);

            bolt->pos = *pos;
            if (floorY > BGCHECK_Y_MIN) {
                bolt->pos.y = floorY;
            }
            bolt->warn = warn;
            bolt->damage = damage;
            return;
        }
    }
}

static UNUSED void ModBossBolts_Update(ModBossBolts* bolts, PlayState* play, Actor* boss) {
    Vec3f feet;
    Vec3f chest;
    f32 wide;
    s32 i;

    bolts->frame++;
    for (i = 0; i < MOD_BOSS_BOLTS_MAX; i++) {
        ModBossBolt* bolt = &bolts->bolt[i];

        if (bolt->strike > 0) {
            bolt->strike--;
            continue;
        }
        if (bolt->warn <= 0) {
            continue;
        }
        bolt->warn--;
        if ((bolt->warn % 10) == 0) {
            SoundSource_PlaySfxAtFixedWorldPos(play, &bolt->pos, 8, NA_SE_EN_BIRI_SPARK);
        }
        if (bolt->warn > 0) {
            continue;
        }
        // It strikes
        bolt->strike = BOLT_STRIKE_FRAMES;
        ModBoss_FlashLightning(play);
        Environment_AddLightningBolts(play, 1);
        SoundSource_PlaySfxAtFixedWorldPos(play, &bolt->pos, 30, NA_SE_EV_LIGHTNING_HARD);
        EffectSsBlast_SpawnWhiteShockwave(play, &bolt->pos, &gZeroVec3f, &gZeroVec3f);
        // (Lightning for show, in a cutscene, does no damage)
        // (Where the kit's pieces find him: his feet, or a body's that takes his blows, its width counted)
        wide = ModBoss_PlayerMark(play, &feet, &chest);
        if ((bolt->damage > 0) && (Math_Vec3f_DistXZ(&bolt->pos, &feet) < BOLT_REACH + wide) &&
            (fabsf(feet.y - bolt->pos.y) < 100.0f)) {
            // (From the sky: no guard stops it, as it always was)
            ModBoss_StrikeWith(play, boss, &bolt->pos, Math_Vec3f_Yaw(&bolt->pos, &feet),
                               bolt->damage, MOD_REACT_SHOCK, MOD_HIT_UNBLOCKABLE, 8.0f, 0.0f);
        }
    }
}

static UNUSED void ModBossBolts_Draw(ModBossBolts* bolts, PlayState* play) {
    s32 i;
    s32 k;

    // The spots about to be struck: a crackling flame, growing
    for (i = 0; i < MOD_BOSS_BOLTS_MAX; i++) {
        ModBossBolt* bolt = &bolts->bolt[i];

        if (bolt->warn > 0) {
            ModFx_DrawFlame(play, &bolt->pos, 0.012f + 0.01f / (1.0f + bolt->warn * 0.1f), sBoltPrim, sBoltEnv,
                            bolts->frame + i * 13);
        }
    }
    // The bolts: jagged, from the sky to the spot, flickering
    ModBoss_StreakSetup(play);
    for (i = 0; i < MOD_BOSS_BOLTS_MAX; i++) {
        ModBossBolt* bolt = &bolts->bolt[i];
        Vec3f a;
        Vec3f b;

        if (bolt->strike <= 0) {
            continue;
        }
        a = bolt->pos;
        a.y += BOLT_HEIGHT;
        for (k = 1; k <= BOLT_SEGMENTS; k++) {
            f32 t = (f32)k / BOLT_SEGMENTS;
            f32 jag = (k == BOLT_SEGMENTS) ? 0.0f : 45.0f;
            s16 seed = (s16)((bolts->frame / 2) * 0x3F1 + k * 0x2B7 + i * 0x515);

            b.x = bolt->pos.x + jag * Math_SinS(seed * 7);
            b.y = bolt->pos.y + BOLT_HEIGHT * (1.0f - t);
            b.z = bolt->pos.z + jag * Math_CosS(seed * 11);
            ModBoss_DrawStreak(play, &a, &b, 14.0f, sBoltEnv[0], sBoltEnv[1], sBoltEnv[2], 120);
            ModBoss_DrawStreak(play, &a, &b, 5.0f, 255, 255, 255, 255);
            a = b;
        }
    }
}

#endif
