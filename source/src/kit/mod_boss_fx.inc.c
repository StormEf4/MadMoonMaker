/*
 * File: mod_boss_fx.inc.c
 * Description: Mod - the boss kit's overlay kit for a boss's own effects: the big explosion, its splashes in the water,
 * a beacon over it (ModBoss_ExplodeBig, ModBossWaterFx, ModBoss_DrawBeacon: mod_boss_show.h, mod_boss_terrain.h,
 * mod_boss_room.h)
 *
 * Compiled into the boss's own overlay (its C file includes mod_boss.h, then this file:
 * #include "kit/mod_boss_fx.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so it costs
 * the code segment nothing, and two overlays that include it never define one symbol. UNUSED: what a boss doesn't call
 * costs it little (IDO keeps an 8-byte stub of a static function nothing calls; the beacon's few vertices are its data, 160
 * bytes). They build on the code segment's own effects (ModFx_Explode, ModBoss_Quake), and hold a splash in the water
 * and whether a line crosses it (ModFx_Splash, ModBoss_LineHitsWater: the lobs kit includes this file for them).
 *
 * A time stop wins: each is called from the boss's own update or draw, frozen with it, and what they spawn
 * (the game's explosion, particles) is frozen by a time stop like everything else.
 */

#ifndef MOD_BOSS_FX_INC_C
#define MOD_BOSS_FX_INC_C

#include "overlays/actors/ovl_En_Clear_Tag/z_en_clear_tag.h"

static UNUSED void ModFx_Splash(PlayState* play, Vec3f* pos, f32 size) {
    EffectSsGSplash_Spawn(play, pos, NULL, NULL, (size > 60.0f) ? 1 : 0, (s16)(size * 20.0f));
    // (The game's rings for an actor going in are 100 growing to 500: about a body 30 across)
    EffectSsGRipple_Spawn(play, pos, (s16)(size * 3.0f), (s16)(size * 15.0f), 0);
    EffectSsGRipple_Spawn(play, pos, (s16)(size * 3.0f), (s16)(size * 15.0f), 6);
    SoundSource_PlaySfxAtFixedWorldPos(play, pos, 20, NA_SE_EV_BOMB_DROP_WATER);
}

static UNUSED s32 ModBoss_LineHitsWater(PlayState* play, Vec3f* from, Vec3f* to, Vec3f* surface) {
    WaterBox* waterBox;
    f32 waterY;
    f32 t;

    if (!BgCheck_GetWaterSurfaceNoBgId(play, &play->colCtx, to->x, to->z, &waterY, &waterBox) &&
        !BgCheck_GetWaterSurfaceNoBgId(play, &play->colCtx, from->x, from->z, &waterY, &waterBox)) {
        return false;
    }
    if ((from->y >= waterY) == (to->y >= waterY)) {
        return false;
    }
    if (surface != NULL) {
        t = (from->y - waterY) / (from->y - to->y);
        surface->x = from->x + (to->x - from->x) * t;
        surface->y = waterY;
        surface->z = from->z + (to->z - from->z) * t;
    }
    return true;
}

// The big one: the game's large explosion (EnClearTag's, which any scene can spawn), fire layered round it, a
// shockwave, the bang, one quake, and ModFx_Explode's harm within `radius` (`damage` 0: no one)
static UNUSED void ModBoss_ExplodeBig(PlayState* play, Actor* boss, Vec3f* pos, f32 radius, s32 damage, s16 quake) {
    Vec3f p;
    s32 i;

    // The game's large explosion, which every scene can spawn (gameplay_keep's), frozen by a time stop like any actor
    Actor_Spawn(&play->actorCtx, play, ACTOR_EN_CLEAR_TAG, pos->x, pos->y + 30.0f, pos->z, 0, 0, 0,
                CLEAR_TAG_PARAMS(CLEAR_TAG_LARGE_EXPLOSION));
    for (i = 0; i < 4; i++) {
        p.x = pos->x + Rand_CenteredFloat(120.0f);
        p.y = pos->y + Rand_ZeroFloat(60.0f);
        p.z = pos->z + Rand_CenteredFloat(120.0f);
        EffectSsBomb2_SpawnLayered(play, &p, &gZeroVec3f, &gZeroVec3f, 200, 40);
    }
    SoundSource_PlaySfxAtFixedWorldPos(play, pos, 50, NA_SE_EV_EXPLOSION);
    if (quake > 0) {
        ModBoss_Quake(boss, play, quake, 30);
    }
    // Its shockwave, bang and harm: the kit's explosion's
    ModFx_Explode(play, boss, pos, radius, damage, 0);
}

// Every frame from the boss's update, after Actor_UpdateBgCheckInfo with UPDBGCHECKINFO_FLAG_4 (which finds its
// depth) and _FLAG_40 (which keeps the game's own small rings out): a splash as it goes in or comes out, rings round it
// while it wades or swims, bubbles while it's under. `size` scales them (about its radius). Only Link's room's water
// is known. Its effects freeze with everything else's in a time stop
static UNUSED void ModWaterFx_Update(ModBossWaterFx* fx, PlayState* play, Actor* boss, f32 size) {
    f32 depth = (boss->depthInWater > BGCHECK_Y_MIN) ? boss->depthInWater : 0.0f;
    Vec3f surface = boss->world.pos;

    surface.y += depth;
    fx->timer++;
    // In or out: a splash where it crosses the surface
    if ((depth > 0.0f) != (fx->prevDepth > 0.0f)) {
        ModFx_Splash(play, &surface, size);
    } else if ((depth > 0.0f) && (depth < size * 1.5f) && (boss->speed > 1.0f) && ((fx->timer % 6) == 0)) {
        // Wading or swimming: rings round it as it goes
        EffectSsGRipple_Spawn(play, &surface, (s16)(size * 2.0f), (s16)(size * 8.0f), 0);
    } else if ((depth > size) && ((fx->timer % 4) == 0)) {
        // Under: bubbles going up from it
        EffectSsBubble_Spawn(play, &boss->world.pos, size, size, size * 0.5f, 0.02f);
    }
    fx->prevDepth = depth;
}

// The beacon: two crossed upright quads, 100 across and 100 high, fading to nothing at the top (their shade's alpha)
static Vtx sBeaconVtx[] = {
    VTX(-50, 0, 0, 0, 0, 255, 255, 255, 255), VTX(50, 0, 0, 0, 0, 255, 255, 255, 255),
    VTX(50, 100, 0, 0, 0, 255, 255, 255, 0),  VTX(-50, 100, 0, 0, 0, 255, 255, 255, 0),
    VTX(0, 0, -50, 0, 0, 255, 255, 255, 255), VTX(0, 0, 50, 0, 0, 255, 255, 255, 255),
    VTX(0, 100, 50, 0, 0, 255, 255, 255, 0),  VTX(0, 100, -50, 0, 0, 255, 255, 255, 0),
};

static Gfx sBeaconDL[] = {
    gsSPVertex(sBeaconVtx, 8, 0),
    gsSP2Triangles(0, 1, 2, 0, 0, 2, 3, 0),
    gsSP2Triangles(4, 5, 6, 0, 4, 6, 7, 0),
    gsSPEndDisplayList(),
};

// From Draw: a pillar of light from `pos` up `height`, `width` across, fading towards its top, seen from afar (no fog
// washes it into the sky). Its colours and any pulse are the boss's, from its update. ModBoss_SeeFar makes it reach
static UNUSED void ModBoss_DrawBeacon(PlayState* play, Vec3f* pos, f32 height, f32 width, u8 r, u8 g, u8 b, u8 a) {
    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL25_Xlu(play->state.gfxCtx);
    // Its colour, its alpha faded by the vertices', and no fog: far off, fog would wash it into the sky
    gDPSetCombineLERP(POLY_XLU_DISP++, 0, 0, 0, PRIMITIVE, PRIMITIVE, 0, SHADE, 0, 0, 0, 0, COMBINED, 0, 0, 0,
                      COMBINED);
    gDPSetRenderMode(POLY_XLU_DISP++, G_RM_PASS, G_RM_AA_ZB_XLU_SURF2);
    gSPClearGeometryMode(POLY_XLU_DISP++, G_FOG | G_CULL_BACK | G_LIGHTING);
    gDPSetPrimColor(POLY_XLU_DISP++, 0, 0, r, g, b, a);
    Matrix_Translate(pos->x, pos->y, pos->z, MTXMODE_NEW);
    Matrix_Scale(width / 100.0f, height / 100.0f, width / 100.0f, MTXMODE_APPLY);
    MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_XLU_DISP++, sBeaconDL);

    CLOSE_DISPS(play->state.gfxCtx);
}

#endif
