/*
 * File: mod_boss_hitbox.inc.c
 * Description: Mod - the boss kit's overlay kit for a boss's blows as colliders (ModBossHitbox, mod_boss_combat.h)
 *
 * ModHitbox_Init, _Destroy, _Arm and _Update, compiled into the actor that strikes with them (its C file includes
 * mod_boss.h or mod_enemy.h, then this file: #include "kit/mod_boss_hitbox.inc.c"; the lobs and hazards kits include
 * it): the overlay-kit rule (CLAUDE.md, "Code and memory"), so they cost the code segment nothing, and two overlays that
 * include them never define one symbol. UNUSED: what an actor doesn't call costs it little (IDO keeps an 8-byte stub of a
 * static function nothing calls). Its state is the actor's own ModBossHitbox.
 *
 * A time stop wins: each is called from its actor's own update, frozen with it, and _Update puts up no
 * collider while time's stopped.
 */

#ifndef MOD_BOSS_HITBOX_INC_C
#define MOD_BOSS_HITBOX_INC_C

#include "global.h"
#include "mod_boss.h"


static ColliderJntSphElementInit sModHitboxElemInit = {
    {
        ELEM_MATERIAL_UNK2,
        { MOD_AC_DMGFLAGS, 0x00, 0x10 },
        { 0x00000000, 0x00, 0x00 },
        ATELEM_NONE | ATELEM_SFX_NORMAL,
        ACELEM_NONE,
        OCELEM_NONE,
    },
    { 0, { { 0, 0, 0 }, 10 }, 100 },
};

static UNUSED void ModHitbox_Init(ModBossHitbox* hb, PlayState* play, Actor* boss, s32 targets) {
    ColliderJntSphElementInit inits[MOD_HITBOX_MAX];
    ColliderJntSphInit init;
    s32 i;

    for (i = 0; i < MOD_HITBOX_MAX; i++) {
        inits[i] = sModHitboxElemInit;
    }
    init.base.colMaterial = COL_MATERIAL_NONE;
    // Who it strikes is a mask of alignments
    init.base.atFlags = AT_ON | ((targets & MOD_HITBOX_LINK) ? AT_TYPE_ENEMY : 0) |
                        ((targets & MOD_HITBOX_ENEMIES) ? AT_TYPE_PLAYER : 0) |
                        ((targets & MOD_HITBOX_THINGS) ? AT_TYPE_OTHER : 0);
    init.base.acFlags = AC_NONE;
    init.base.ocFlags1 = OC1_NONE;
    init.base.ocFlags2 = OC2_NONE;
    init.base.shape = COLSHAPE_JNTSPH;
    init.count = MOD_HITBOX_MAX;
    init.elements = inits;
    Collider_InitAndSetJntSph(play, &hb->col, boss, &init, hb->elems);
    // Others' tables are read by the highest of a blow's bits: one bit, which Link's body and shield take too
    hb->dmgFlags = (targets & ~MOD_HITBOX_LINK) ? DMG_EXPLOSIVES : MOD_AC_DMGFLAGS;
    hb->armed = 0;
    hb->lethal = 0;
    hb->frame = 0;
}

static UNUSED void ModHitbox_Destroy(ModBossHitbox* hb, PlayState* play) {
    Collider_DestroyJntSph(play, &hb->col);
}

static UNUSED void ModHitbox_Arm(ModBossHitbox* hb, s32 i, Vec3f* pos, f32 radius, s32 damage, s32 elem, s32 flags) {
    ColliderJntSphElement* e;

    if ((i < 0) || (i >= MOD_HITBOX_MAX)) {
        return;
    }
    e = &hb->elems[i];
    e->dim.worldSphere.center.x = pos->x;
    e->dim.worldSphere.center.y = pos->y;
    e->dim.worldSphere.center.z = pos->z;
    e->dim.worldSphere.radius = radius;
    e->base.atDmgInfo.damage = damage;
    e->base.atDmgInfo.effect = elem;
    e->base.atDmgInfo.dmgFlags = (flags & MOD_HITBOX_UNBLOCKABLE) ? DMG_UNBLOCKABLE
                                 : (flags & MOD_HITBOX_STUN)          ? DMG_DEKU_NUT
                                 : (flags & MOD_HITBOX_FIRE)          ? DMG_FIRE_ARROW
                                                                      : hb->dmgFlags;
    hb->armed |= 1 << i;
    if (flags & MOD_HITBOX_LETHAL) {
        hb->lethal |= 1 << i;
    } else {
        hb->lethal &= ~(1 << i);
    }
}

static UNUSED s32 ModHitbox_Update(ModBossHitbox* hb, PlayState* play) {
    Player* player = GET_PLAYER(play);
    s32 result = MOD_STRUCK_NOTHING;
    s32 i;

    // Last frame's, read before the collider is put up again (which clears it), and only if the boss wasn't frozen in
    // between: compared with Link by pointer, never followed
    if ((hb->col.base.atFlags & AT_HIT) && (play->gameplayFrames == hb->frame + 1) &&
        (hb->col.base.at == &player->actor)) {
        result = (hb->col.base.atFlags & AT_BOUNCED) ? MOD_STRUCK_GUARDED : MOD_STRUCK_HIT;
    }
    hb->col.base.atFlags &= ~(AT_HIT | AT_BOUNCED);
    for (i = 0; i < MOD_HITBOX_MAX; i++) {
        ColliderElement* e = &hb->elems[i].base;
        u8 elem = e->atDmgInfo.effect;

        e->atElemFlags = ATELEM_NONE | ATELEM_SFX_NORMAL;
        if (!(hb->armed & (1 << i))) {
            continue;
        }
        e->atElemFlags |= ATELEM_ON;
        // Fire would kill a Deku or Zora Link and ice a Zora (Player's own death and respawn), unless that's meant
        if (!(hb->lethal & (1 << i))) {
            if ((player->transformation == PLAYER_FORM_DEKU) || (player->transformation == PLAYER_FORM_ZORA)) {
                if (elem == MOD_ELEM_BURN) {
                    elem = MOD_ELEM_HURT;
                } else if (elem == MOD_ELEM_BURN_DOWN) {
                    elem = MOD_ELEM_KNOCKDOWN;
                }
            }
            if ((player->transformation == PLAYER_FORM_ZORA) && (elem == MOD_ELEM_FREEZE)) {
                elem = MOD_ELEM_SHOCK;
            }
            e->atDmgInfo.effect = elem;
        }
    }
    if ((hb->armed != 0) && !ModBoss_TimeStopped()) {
        CollisionCheck_SetAT(play, &play->colChkCtx, &hb->col.base);
        hb->frame = play->gameplayFrames;
    }
    hb->armed = 0;
    return result;
}

#endif
