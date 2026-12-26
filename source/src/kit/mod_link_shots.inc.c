/*
 * File: mod_link_shots.inc.c
 * Description: Mod - Link's side's shots, an overlay kit (see mod_boss.h, ModLinkShots)
 *
 * A gun of Link's (the flyer's): shots that fly and draw as the kit's ModBossShots do (their storage and streaks
 * are ModBossShots', the shots kit's, kit/mod_boss_shots.inc.c, which this one includes: an overlay that includes this
 * kit pays only for the shots kit's functions it calls), but strike what Link's blows strike: each of the first
 * MOD_LINK_SHOTS_SPHERES in the air is a sphere of an AT collider of the player's, with the damage bits it was given
 * (the enemies' and bosses' own tables decide; the kit's ModHit_Source tells the source by the firing actor), stopped
 * by what it strikes (a hitmark) and by walls and the ground (ModBoss_LineBlocked: what arrows pass, it passes). Never
 * Link. Compiled into each actor that uses it, its C file including mod_boss.h, then this file (#include
 * "kit/mod_link_shots.inc.c"). Static, so two overlays that include it never define one symbol; UNUSED, so an actor
 * that calls only some of it gets no warning for the rest.
 *
 * Updated from its actor's own update, so frozen with it in stopped time (nothing is put up in it).
 */

#include "mod_boss.h"
// Their flight and streaks: the shots kit's (ModBossShots)
#include "kit/mod_boss_shots.inc.c"
#include "overlays/effects/ovl_Effect_Ss_Hitmark/z_eff_ss_hitmark.h"

static ColliderJntSphElementInit sModLinkShotElemInit = {
    {
        ELEM_MATERIAL_UNK0,
        { 0x00000000, 0x00, 0x00 },
        { 0x00000000, 0x00, 0x00 },
        ATELEM_NONE | ATELEM_SFX_NORMAL,
        ACELEM_NONE,
        OCELEM_NONE,
    },
    { 0, { { 0, 0, 0 }, 12 }, 100 },
};

/**
 * From its Init: its spheres, of `actor`, `radius` across each shot (0: the kit's 12), striking with `dmgFlags` (DMG_*:
 * what the targets' tables read, a bullet's DMG_NORMAL_ARROW) for `damage` each, its shots none
 */
static UNUSED void ModLinkShots_Init(ModLinkShots* ls, PlayState* play, Actor* actor, u32 dmgFlags, s32 damage,
                                     s16 radius) {
    ColliderJntSphElementInit inits[MOD_LINK_SHOTS_SPHERES];
    ColliderJntSphInit init;
    s32 i;

    for (i = 0; i < MOD_LINK_SHOTS_SPHERES; i++) {
        inits[i] = sModLinkShotElemInit;
        inits[i].base.atDmgInfo.dmgFlags = dmgFlags;
        inits[i].base.atDmgInfo.damage = damage;
        if (radius > 0) {
            inits[i].dim.modelSphere.radius = radius;
        }
        ls->on[i] = -1;
    }
    init.base.colMaterial = COL_MATERIAL_NONE;
    init.base.atFlags = AT_ON | AT_TYPE_PLAYER;
    init.base.acFlags = AC_NONE;
    init.base.ocFlags1 = OC1_NONE;
    init.base.ocFlags2 = OC2_NONE;
    init.base.shape = COLSHAPE_JNTSPH;
    init.count = MOD_LINK_SHOTS_SPHERES;
    init.elements = inits;
    Collider_InitAndSetJntSph(play, &ls->col, actor, &init, ls->elems);
    // Their size in the world: the game sets it only from a skeleton's limbs (Collider_UpdateSpheres), which these
    // have none of, so without it each would be a point
    for (i = 0; i < MOD_LINK_SHOTS_SPHERES; i++) {
        ls->elems[i].dim.worldSphere.radius = ls->elems[i].dim.modelSphere.radius * ls->elems[i].dim.scale;
    }
    ModBossShots_Clear(&ls->shots);
    ls->frame = 0;
    ls->damage = damage;
}

static UNUSED void ModLinkShots_Destroy(ModLinkShots* ls, PlayState* play) {
    Collider_DestroyJntSph(play, &ls->col);
}

/**
 * One shot from `from`, along `yaw` and `pitch` (positive pitch is down), `speed` units a frame for `frames`
 */
static UNUSED void ModLinkShots_Fire(ModLinkShots* ls, Vec3f* from, s16 yaw, s16 pitch, f32 speed, s16 frames) {
    ModBossShots_Fire(&ls->shots, from, yaw, pitch, speed, frames, ls->damage, 0.0f);
}

/**
 * Every frame from its update: what last frame's spheres struck stops there (a hitmark), the shots fly (a wall or the
 * ground stops one, a puff of dust), and a sphere is put up on each of the first 8 in the air
 */
static UNUSED void ModLinkShots_Update(ModLinkShots* ls, PlayState* play) {
    ColliderJntSphElement* e;
    ModBossShot* shot;
    Vec3f next;
    Vec3f hit;
    Vec3f normal;
    s32 n = 0;
    s32 i;

    // Last frame's, read before the collider is put up again, and only if it wasn't frozen in between
    for (i = 0; i < MOD_LINK_SHOTS_SPHERES; i++) {
        e = &ls->elems[i];
        if ((e->base.atElemFlags & ATELEM_HIT) && (ls->on[i] >= 0) && (play->gameplayFrames == ls->frame + 1)) {
            shot = &ls->shots.shot[ls->on[i]];
            EffectSsHitmark_SpawnFixedScale(play, EFFECT_HITMARK_WHITE, &shot->pos);
            shot->timer = 0;
        }
        e->base.atElemFlags = ATELEM_NONE | ATELEM_SFX_NORMAL;
        ls->on[i] = -1;
    }
    ls->col.base.atFlags &= ~(AT_HIT | AT_BOUNCED);
    if (ModBoss_TimeStopped()) {
        return;
    }
    for (i = 0; i < MOD_BOSS_SHOTS_MAX; i++) {
        shot = &ls->shots.shot[i];
        if (shot->timer <= 0) {
            continue;
        }
        shot->timer--;
        Math_Vec3f_Sum(&shot->pos, &shot->velocity, &next);
        if (ModBoss_LineBlocked(play, &shot->pos, &next, &hit, &normal)) {
            EffectSsHitmark_SpawnFixedScale(play, EFFECT_HITMARK_DUST, &hit);
            shot->timer = 0;
            continue;
        }
        shot->pos = next;
        if (n < MOD_LINK_SHOTS_SPHERES) {
            e = &ls->elems[n];
            e->dim.worldSphere.center.x = next.x;
            e->dim.worldSphere.center.y = next.y;
            e->dim.worldSphere.center.z = next.z;
            e->base.atElemFlags |= ATELEM_ON;
            ls->on[n++] = i;
        }
    }
    if (n > 0) {
        CollisionCheck_SetAT(play, &play->colChkCtx, &ls->col.base);
        ls->frame = play->gameplayFrames;
    }
}

/**
 * From its draw: the streaks, `r`, `g`, `b` (ModBossShots_Draw)
 */
static UNUSED void ModLinkShots_Draw(ModLinkShots* ls, PlayState* play, u8 r, u8 g, u8 b) {
    ModBossShots_Draw(&ls->shots, play, r, g, b);
}
