/*
 * File: mod_boss_shots.inc.c
 * Description: Mod - the boss kit's overlay kit for shots (ModBossShots, mod_boss.h)
 *
 * Bullets, pellets and the like, flying as streaks, stopped by Link's shield and by walls (the first boss's shotgun,
 * his flyer's guns and his minigun; Link's own gun through the Link shots kit, kit/mod_link_shots.inc.c, which includes
 * this one). Compiled into each overlay that fires them (its C file includes mod_boss.h, then this file: #include
 * "kit/mod_boss_shots.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"; no overlay loaded at the measured
 * tightest moment calls it), so it costs the code segment nothing, and two overlays that include it never define one
 * symbol. UNUSED: what an actor doesn't call costs it little (IDO keeps an 8-byte stub of a static function nothing
 * calls). Their state is the caller's own (ModBossShots, in its struct); their blow on Link is the kit's own pieces'
 * (ModBoss_StrikeWith), and what they test and draw with the code segment's (ModBoss_LineSolid, ModBoss_PlayerGuard,
 * the streaks: ModBoss_StreakSetup and gModBossStreakDL).
 *
 * A time stop wins: everything here is called from its actor's own update and draw, frozen with it.
 */

#ifndef MOD_BOSS_SHOTS_INC_C
#define MOD_BOSS_SHOTS_INC_C

#include "global.h"
#include "mod_boss.h"
#include "overlays/effects/ovl_Effect_Ss_Hitmark/z_eff_ss_hitmark.h"

// A shot off Link's shield glances away for this many frames, fading
#define SHOT_RICOCHET_FRAMES 5

// A shot's streak (the code segment's gModBossStreakDL: two crossed strips, trailing back from where it is) is drawn
// at this scale
#define SHOT_SCALE 0.06f

static UNUSED void ModBossShots_Clear(ModBossShots* shots) {
    s32 i;

    for (i = 0; i < MOD_BOSS_SHOTS_MAX; i++) {
        shots->shot[i].timer = 0;
    }
}

// One shot from `from`, along `yaw` and `pitch` (positive pitch is down), `speed` units a frame for `frames`.
// It takes a free slot, or the oldest one
static UNUSED void ModBossShots_Fire(ModBossShots* shots, Vec3f* from, s16 yaw, s16 pitch, f32 speed, s16 frames,
                                     s32 damage, f32 knockback) {
    ModBossShot* shot = &shots->shot[0];
    s32 i;

    // A free one, or else the one with the least time left
    for (i = 0; i < MOD_BOSS_SHOTS_MAX; i++) {
        if (shots->shot[i].timer < shot->timer) {
            shot = &shots->shot[i];
        }
        if (shot->timer == 0) {
            break;
        }
    }
    shot->pos = *from;
    shot->yaw = yaw;
    shot->pitch = pitch;
    shot->velocity.x = Math_SinS(yaw) * Math_CosS(pitch) * speed;
    shot->velocity.y = -Math_SinS(pitch) * speed;
    shot->velocity.z = Math_CosS(yaw) * Math_CosS(pitch) * speed;
    shot->timer = frames;
    shot->damage = damage;
    shot->knockback = knockback;
}

/**
 * A shot off Link's guard: sparks, and it glances away back the way it came, up, slow and harmless for a few frames.
 * The first each frame is ModStrike's (the clang, and a shove if it hit hard); the rest that frame only glance (the
 * minigun's two a frame would clang twice)
 */
static UNUSED void ModBossShots_Ricochet(ModBossShots* shots, ModBossShot* shot, PlayState* play, Actor* boss,
                                         Vec3f* p) {
    static Color_RGBA8 sSparkPrim = { 255, 255, 200, 255 };
    static Color_RGBA8 sSparkEnv = { 255, 160, 0, 0 };
    static Vec3f sSparkAccel = { 0.0f, -0.6f, 0.0f };
    Player* player = GET_PLAYER(play);
    Vec3f vel;
    f32 speed = sqrtf(SQ(shot->velocity.x) + SQ(shot->velocity.y) + SQ(shot->velocity.z)) * 0.3f;

    vel.x = Rand_CenteredFloat(4.0f);
    vel.y = Rand_ZeroFloat(3.0f) + 1.0f;
    vel.z = Rand_CenteredFloat(4.0f);
    EffectSsGSpk_SpawnAccel(play, boss, p, &vel, &sSparkAccel, &sSparkPrim, &sSparkEnv, 150, 20);
    shot->pos = *p;
    shot->yaw += 0x8000 + (s16)Rand_CenteredFloat(0x5000);
    shot->pitch = -(0x800 + (s16)Rand_ZeroFloat(0x1400));
    shot->velocity.x = Math_SinS(shot->yaw) * Math_CosS(shot->pitch) * speed;
    shot->velocity.y = -Math_SinS(shot->pitch) * speed;
    shot->velocity.z = Math_CosS(shot->yaw) * Math_CosS(shot->pitch) * speed;
    shot->timer = SHOT_RICOCHET_FRAMES;
    shot->damage = 0;
}

// Every frame, from the boss's update: the shots fly, and hit Link (ModStrike), the ground or walls. One his guard
// takes (up towards `boss`) sparks and glances off, back and up, slow and harmless, fading out; the first each frame
// is the strike's guarded (its clang, and a shove, barely one if its knockback is 4 or less: ModBoss_TakeBlocked
// says so)
static UNUSED void ModBossShots_Update(ModBossShots* shots, PlayState* play, Actor* boss) {
    Vec3f feet;
    Vec3f chest;
    f32 wide;
    f32 tall;
    s32 i;

    // (Where the kit's pieces find him: his feet, 55 tall; or a body's that takes his blows, its width and height)
    wide = ModBoss_PlayerMark(play, &feet, &chest);
    tall = (wide > 0.0f) ? 2.0f * (chest.y - feet.y) : 55.0f;
    shots->impactSfx = true;
    shots->blockSfx = true;
    for (i = 0; i < MOD_BOSS_SHOTS_MAX; i++) {
        ModBossShot* shot = &shots->shot[i];
        Vec3f next;
        Vec3f hit;
        s32 step;
        s32 blocked;

        if (shot->timer <= 0) {
            continue;
        }
        shot->timer--;
        next.x = shot->pos.x + shot->velocity.x;
        next.y = shot->pos.y + shot->velocity.y;
        next.z = shot->pos.z + shot->velocity.z;

        // A wall or the ground in the way first: it goes no further than that this frame, and Link behind it is safe
        blocked = ModBoss_LineSolid(play, &shot->pos, &next, &hit);
        if (blocked) {
            next = hit;
        }

        // Link, checked along the way (a shot moves far in a frame): not by a ricochet, which does no harm
        for (step = (shot->damage == 0) ? 5 : 1; step <= 4; step++) {
            Vec3f p;

            p.x = shot->pos.x + (next.x - shot->pos.x) * step * 0.25f;
            p.y = shot->pos.y + (next.y - shot->pos.y) * step * 0.25f;
            p.z = shot->pos.z + (next.z - shot->pos.z) * step * 0.25f;
            if ((Math_Vec3f_DistXZ(&p, &feet) < 22.0f + wide) && (p.y > feet.y - 5.0f) && (p.y < feet.y + tall)) {
                s32 guard = ModBoss_PlayerGuard(play, &boss->world.pos);
                s32 struck;

                // Another off his guard this frame only glances off it
                if (!shots->blockSfx && (guard != MODBOSS_GUARD_NONE)) {
                    ModBossShots_Ricochet(shots, shot, play, boss, &p);
                    break;
                }
                // A hard shot shoves his guard back (a light one barely)
                struck = ModBoss_StrikeWith(play, boss, &boss->world.pos, shot->yaw, shot->damage,
                                            MOD_REACT_KNOCKDOWN, 0, shot->knockback,
                                            (shot->knockback > 4) ? (shot->knockback - 3) * 0.6f : 0.1f);
                if ((struck == MOD_STRUCK_GUARDED) ||
                    ((struck == MOD_STRUCK_NOTHING) && (guard != MODBOSS_GUARD_NONE))) {
                    shots->blockSfx = false;
                    ModBossShots_Ricochet(shots, shot, play, boss, &p);
                    break;
                }
                if (struck == MOD_STRUCK_HIT) {
                    EffectSsHitmark_SpawnFixedScale(play, EFFECT_HITMARK_RED, &p);
                }
                shot->timer = 0;
                break;
            }
        }
        // (Gone into him or off his shield: it's done for this frame)
        if ((step <= 4) || (shot->timer <= 0)) {
            continue;
        }

        // The ground or a wall: a puff of dirt
        if (blocked) {
            EffectSsHitmark_SpawnFixedScale(play, EFFECT_HITMARK_DUST, &hit);
            if (shots->impactSfx) {
                shots->impactSfx = false;
                SoundSource_PlaySfxAtFixedWorldPos(play, &hit, 10, NA_SE_IT_ARROW_STICK_OBJ);
            }
            shot->timer = 0;
            continue;
        }
        shot->pos = next;
    }
}

// The streaks, `r`, `g`, `b`, each fading out over its last frames
static UNUSED void ModBossShots_Draw(ModBossShots* shots, PlayState* play, u8 r, u8 g, u8 b) {
    s32 i;

    ModBoss_StreakSetup(play);

    OPEN_DISPS(play->state.gfxCtx);

    for (i = 0; i < MOD_BOSS_SHOTS_MAX; i++) {
        ModBossShot* shot = &shots->shot[i];

        if (shot->timer <= 0) {
            continue;
        }
        // Fading out in its last few frames (a ricochet's all are)
        gDPSetPrimColor(POLY_XLU_DISP++, 0, 0, r, g, b, CLAMP_MAX(shot->timer * 40, 210));
        Matrix_Translate(shot->pos.x, shot->pos.y, shot->pos.z, MTXMODE_NEW);
        Matrix_RotateYS(shot->yaw, MTXMODE_APPLY);
        Matrix_RotateXS(shot->pitch, MTXMODE_APPLY);
        Matrix_Scale(SHOT_SCALE, SHOT_SCALE, SHOT_SCALE, MTXMODE_APPLY);
        MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
        gSPDisplayList(POLY_XLU_DISP++, gModBossStreakDL);
    }

    CLOSE_DISPS(play->state.gfxCtx);
}

#endif
