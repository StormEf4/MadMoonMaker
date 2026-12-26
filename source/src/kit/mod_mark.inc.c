/*
 * File: mod_mark.inc.c
 * Description: Mod - the overlay kit for a warning's mark on the ground (see ModBossWarn in mod_boss_combat.h)
 *
 * A disc on the ground under a warning ring (ModBossWarn, ModWarn), filling in as its moment nears (ModMark_Draw), or
 * the shadow of something falling on it from high above (ModMark_DrawShadow): an opt-in piece a boss or an enemy draws
 * beside its ring, compiled into its own overlay (its C file includes mod_boss.h or mod_enemy.h, then this file:
 * #include "kit/mod_mark.inc.c"). The code segment has no room to spare (every byte of it is a byte less for the
 * actors' heap in every scene: docs/how-it-works.md, "Memory"), so it's a static function in the actor's own overlay,
 * and two overlays that include it never define one symbol. UNUSED: an actor that doesn't call it gets no warning for
 * it. The bosses that had their rings before it (the first boss, the third boss) don't draw it; the Moon does.
 *
 * The disc is the game's own shadow (gCircleShadowDL, gameplay_keep: always loaded, so no data of its own), drawn as
 * ActorShadow_Draw draws it: a decal on the floor polygon under the ring's centre, so on uneven ground a big one shows
 * holes where the floor leaves its plane (a small one, about 100 across, reads whole).
 *
 * Only drawing: it reads the ring and the ground and writes nothing, so a frozen actor's draw (a time stop) is safe.
 */

#ifndef MOD_MARK_INC_C
#define MOD_MARK_INC_C

#include "assets/objects/gameplay_keep/gameplay_keep.h"
// The frame's room for it (the say kit: ModBoss_GfxRoom)
#include "kit/mod_boss_say.inc.c"

#define MOD_MARK_OUTER_ALPHA 110 // The faint disc as wide as the ring (its env colour)
#define MOD_MARK_INNER_ALPHA 220 // The disc filling in (its prim colour)

/**
 * The ring's mark from the actor's Draw, before the ring itself (ModWarn_Draw): a faint disc of the ring's outer
 * colour as wide as the ring, and a stronger one of its inner colour growing from its middle as the moment nears,
 * full at the moment. Nothing while the ring's off, while the frame's display lists are short (ModBoss_GfxRoom), or
 * with no floor under its centre (the flames still show).
 */
static UNUSED void ModMark_Draw(ModBossWarn* warn, PlayState* play) {
    ModBossGround ground;
    MtxF mtx;
    f32 scale;
    f32 fill;

    if ((warn->timer <= 0) || !ModBoss_GfxRoom(play, 2)) {
        return;
    }
    if ((ModBoss_ProbeGround(play, NULL, &warn->centre, 50.0f, 0.0f, &ground) == MODBOSS_GROUND_NONE) ||
        (ground.poly == NULL)) {
        return;
    }
    scale = warn->radius / MOD_MARK_UNIT;
    fill = 1.0f - (f32)warn->timer / warn->frames;

    OPEN_DISPS(play->state.gfxCtx);

    POLY_OPA_DISP = Gfx_SetupDL(POLY_OPA_DISP, SETUPDL_44);
    gDPSetCombineLERP(POLY_OPA_DISP++, 0, 0, 0, PRIMITIVE, TEXEL0, 0, PRIMITIVE, 0, 0, 0, 0, COMBINED, 0, 0, 0,
                      COMBINED);
    Matrix_Push();
    func_800C0094(ground.poly, warn->centre.x, ground.floorY, warn->centre.z, &mtx);
    Matrix_Put(&mtx);
    // As wide as the ring, faint
    Matrix_Push();
    Matrix_Scale(scale, 1.0f, scale, MTXMODE_APPLY);
    gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, warn->env[0], warn->env[1], warn->env[2], MOD_MARK_OUTER_ALPHA);
    MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_OPA_DISP++, gCircleShadowDL);
    Matrix_Pop();
    // Filling in from its middle
    if (fill > 0.0f) {
        Matrix_Scale(scale * fill, 1.0f, scale * fill, MTXMODE_APPLY);
        gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, warn->prim[0], warn->prim[1], warn->prim[2], MOD_MARK_INNER_ALPHA);
        MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
        gSPDisplayList(POLY_OPA_DISP++, gCircleShadowDL);
    }
    Matrix_Pop();

    CLOSE_DISPS(play->state.gfxCtx);
}

#define MOD_MARK_SHADOW_ALPHA 200 // A falling body's shadow at its darkest, at the moment
#define MOD_MARK_SHADOW_WIDE 1.8f // And how much wider than the ring it starts, faint

/**
 * In place of ModMark_Draw under something coming down from high above (a boss's body falling on its ring): its
 * shadow, dark, as wide as the ring and more while it's high and faint, tightening onto the ring and darkening as the
 * moment nears. From the actor's Draw, before the ring; the same rules as ModMark_Draw
 */
static UNUSED void ModMark_DrawShadow(ModBossWarn* warn, PlayState* play) {
    ModBossGround ground;
    MtxF mtx;
    f32 scale;
    f32 left;

    if ((warn->timer <= 0) || !ModBoss_GfxRoom(play, 2)) {
        return;
    }
    if ((ModBoss_ProbeGround(play, NULL, &warn->centre, 50.0f, 0.0f, &ground) == MODBOSS_GROUND_NONE) ||
        (ground.poly == NULL)) {
        return;
    }
    left = (f32)warn->timer / warn->frames;
    scale = warn->radius / MOD_MARK_UNIT * (1.0f + (MOD_MARK_SHADOW_WIDE - 1.0f) * left);

    OPEN_DISPS(play->state.gfxCtx);

    POLY_OPA_DISP = Gfx_SetupDL(POLY_OPA_DISP, SETUPDL_44);
    gDPSetCombineLERP(POLY_OPA_DISP++, 0, 0, 0, PRIMITIVE, TEXEL0, 0, PRIMITIVE, 0, 0, 0, 0, COMBINED, 0, 0, 0,
                      COMBINED);
    Matrix_Push();
    func_800C0094(ground.poly, warn->centre.x, ground.floorY, warn->centre.z, &mtx);
    Matrix_Put(&mtx);
    Matrix_Scale(scale, 1.0f, scale, MTXMODE_APPLY);
    gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, 0, 0, 0, (u8)(MOD_MARK_SHADOW_ALPHA * (1.0f - 0.7f * left)));
    MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_OPA_DISP++, gCircleShadowDL);
    Matrix_Pop();

    CLOSE_DISPS(play->state.gfxCtx);
}

#endif
