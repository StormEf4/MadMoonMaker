/*
 * File: mod_boss_warn.inc.c
 * Description: Mod - the boss kit's overlay kit for a warning ring on the ground (ModBossWarn, mod_boss_combat.h)
 *
 * ModWarn_Place, _Move, _Update and _Draw, and the ring of flames they draw (ModBoss_FlameRing, the hazards' look too),
 * compiled into the actor that warns (its C file includes mod_boss.h or mod_enemy.h, then this file:
 * #include "kit/mod_boss_warn.inc.c"; the lobs, hazards and mark kits include it): the overlay-kit rule (CLAUDE.md,
 * "Code and memory"), so they cost the code segment nothing, and two overlays that include them never define one
 * symbol. UNUSED: what an actor doesn't call costs it little (IDO keeps an 8-byte stub of a static function nothing
 * calls). Its state is the actor's own ModBossWarn.
 *
 * A time stop wins: each is called from its actor's own update or draw, frozen with it.
 */

#ifndef MOD_BOSS_WARN_INC_C
#define MOD_BOSS_WARN_INC_C

#include "global.h"
#include "mod_boss.h"
#include "assets/objects/gameplay_keep/gameplay_keep.h"


static u8 sModWarnPrim[3] = { 255, 200, 120 };
static u8 sModWarnEnv[3] = { 255, 40, 0 };

/**
 * `count` flames in a ring round `centre`, `radius` across, each at `heights[i]` (NULL: the centre's height): the
 * warnings' and the hazards' look. Each flame as ModFx_DrawFlame draws one (its own scroll, facing the camera), the
 * setup and colours once for the ring: half the translucent list a flame at a time took (a crash's rings and rocks ran
 * the frame's polyXlu short in the Moon's fight, the play test's)
 */
static UNUSED void ModBoss_FlameRing(PlayState* play, Vec3f* centre, f32 radius, s32 count, f32* heights, f32 scale, u8* prim,
                              u8* env, s16 frame) {
    s16 camYaw;
    s16 scroll;
    s32 i;

    if (count <= 0) {
        return;
    }
    camYaw = Camera_GetCamDirYaw(GET_ACTIVE_CAM(play));

    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL25_Xlu(play->state.gfxCtx);
    gDPSetPrimColor(POLY_XLU_DISP++, 0x80, 0x80, prim[0], prim[1], prim[2], 255);
    gDPSetEnvColor(POLY_XLU_DISP++, env[0], env[1], env[2], 0);
    for (i = 0; i < count; i++) {
        s16 angle = i * (0x10000 / count);

        scroll = frame + i * 7;
        gSPSegment(POLY_XLU_DISP++, 0x08,
                   Gfx_TwoTexScroll(play->state.gfxCtx, 0, 0, 0, 0x20, 0x40, 1, 0, (scroll * -20) & 0x1FF, 0x20, 0x80));
        Matrix_Translate(centre->x + radius * Math_SinS(angle), (heights != NULL) ? heights[i] : centre->y,
                         centre->z + radius * Math_CosS(angle), MTXMODE_NEW);
        Matrix_RotateYS(BINANG_ROT180(camYaw), MTXMODE_APPLY);
        Matrix_Scale(scale * 1.3f, scale, scale, MTXMODE_APPLY);
        MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
        gSPDisplayList(POLY_XLU_DISP++, gEffFire1DL);
    }

    CLOSE_DISPS(play->state.gfxCtx);
}

/**
 * The ground under `pos`, or `pos`'s own height where there's none near
 */
static UNUSED f32 ModBossWarn_Ground(PlayState* play, Vec3f* pos) {
    f32 y = ModBoss_GroundBelow(play, pos, 100.0f);

    return ((y > BGCHECK_Y_MIN) && (y > pos->y - 300.0f)) ? y : pos->y;
}

static UNUSED void ModWarn_Place(ModBossWarn* warn, PlayState* play, Vec3f* centre, f32 radius, s16 frames) {
    Vec3f pos;
    s32 i;

    warn->centre = *centre;
    warn->centre.y = ModBossWarn_Ground(play, centre);
    warn->radius = radius;
    warn->timer = warn->frames = CLAMP_MIN(frames, 1);
    for (i = 0; i < 3; i++) {
        warn->prim[i] = sModWarnPrim[i];
        warn->env[i] = sModWarnEnv[i];
    }
    // Each flame on the ground under it
    for (i = 0; i < MODBOSS_WARN_FLAMES; i++) {
        s16 angle = i * (0x10000 / MODBOSS_WARN_FLAMES);

        pos.x = centre->x + radius * Math_SinS(angle);
        pos.y = warn->centre.y;
        pos.z = centre->z + radius * Math_CosS(angle);
        warn->flameY[i] = ModBossWarn_Ground(play, &pos);
    }
}

static UNUSED void ModWarn_Move(ModBossWarn* warn, PlayState* play, Vec3f* centre) {
    f32 y = ModBossWarn_Ground(play, centre);
    f32 dy = y - warn->centre.y;
    s32 i;

    warn->centre = *centre;
    warn->centre.y = y;
    for (i = 0; i < MODBOSS_WARN_FLAMES; i++) {
        warn->flameY[i] += dy;
    }
}

static UNUSED void ModWarn_Update(ModBossWarn* warn) {
    DECR(warn->timer);
}

static UNUSED void ModWarn_Draw(ModBossWarn* warn, PlayState* play) {
    f32 left;

    if (warn->timer <= 0) {
        return;
    }
    // Closing in from a little wider, growing, and beating faster in its last frames
    left = (f32)warn->timer / warn->frames;
    ModBoss_FlameRing(play, &warn->centre, warn->radius * (1.0f + 0.15f * left), MODBOSS_WARN_FLAMES, warn->flameY,
                      (0.008f + 0.006f * (1.0f - left)) *
                          (1.0f + 0.25f * Math_SinS(warn->timer * ((warn->timer < 10) ? 0x3000 : 0x1400))),
                      warn->prim, warn->env, warn->timer);
}

#endif
