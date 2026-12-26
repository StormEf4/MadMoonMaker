/*
 * File: mod_boss_parts.inc.c
 * Description: Mod - the boss kit's overlay kit for a body of many parts (ModBossParts, mod_boss_combat.h)
 *
 * A boss's body as up to 8 spheres placed every frame from its pose, each with its role (soft, weak, armour,
 * electrified, off), on two of the game's colliders. Compiled into the boss's own overlay (its C file includes
 * mod_boss.h, then this file: #include "kit/mod_boss_parts.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and
 * memory"), so it costs the code segment nothing, and two overlays that include it never define one symbol. UNUSED:
 * what a boss doesn't call costs it little (IDO keeps an 8-byte stub of a static function nothing calls). The parts'
 * state is the boss's own (ModBossParts, in its struct); a blow on them is read by the code segment's ModHurt_ReadCol,
 * ModHurt_Read's own reader.
 *
 * A time stop wins: everything here is called from the boss's own update, frozen with it, and the colliders
 * aren't put up again in stopped time.
 */

#ifndef MOD_BOSS_PARTS_INC_C
#define MOD_BOSS_PARTS_INC_C

#include "global.h"
#include "mod_boss.h"

static UNUSED ColliderJntSphElementInit sPartElemInit = {
    {
        ELEM_MATERIAL_UNK0,
        { 0x00000000, 0x00, 0x00 },
        { MOD_AC_DMGFLAGS, 0x00, 0x00 },
        ATELEM_NONE,
        ACELEM_ON,
        OCELEM_ON,
    },
    { 0, { { 0, 0, 0 }, 10 }, 100 },
};

/**
 * One of the body's two colliders: every element the same, set from `base`
 */
static UNUSED void ModBossParts_InitCollider(PlayState* play, ColliderJntSph* col, ColliderJntSphElement* elems,
                                             Actor* boss, ColliderInit* base, s32 count) {
    ColliderJntSphElementInit inits[MOD_PARTS_MAX];
    ColliderJntSphInit init;
    s32 i;

    for (i = 0; i < count; i++) {
        inits[i] = sPartElemInit;
    }
    init.base = *base;
    init.count = count;
    init.elements = inits;
    Collider_InitAndSetJntSph(play, col, boss, &init, elems);
}

static UNUSED void ModParts_Init(ModBossParts* parts, PlayState* play, Actor* boss, s32 count) {
    // Soft: blows land, and others bump into it. Hard: blows bounce off (hardness is the whole collider's)
    static ColliderInit sSoft = { COL_MATERIAL_HIT3, AT_NONE, AC_ON | AC_TYPE_PLAYER, OC1_ON | OC1_TYPE_ALL, OC2_TYPE_1,
                                  COLSHAPE_JNTSPH };
    static ColliderInit sHard = { COL_MATERIAL_METAL, AT_NONE, AC_ON | AC_HARD | AC_TYPE_PLAYER, OC1_NONE, OC2_NONE,
                                  COLSHAPE_JNTSPH };
    s32 i;

    count = CLAMP(count, 1, MOD_PARTS_MAX);
    parts->count = count;
    parts->solid = true;
    for (i = 0; i < MOD_PARTS_MAX; i++) {
        parts->role[i] = parts->next[i] = MOD_PART_OFF;
    }
    ModBossParts_InitCollider(play, &parts->soft, parts->softElems, boss, &sSoft, count);
    ModBossParts_InitCollider(play, &parts->hard, parts->hardElems, boss, &sHard, count);
    // Bumped into, it's never pushed about
    boss->colChkInfo.mass = MASS_IMMOVABLE;
}

static UNUSED void ModParts_Destroy(ModBossParts* parts, PlayState* play) {
    Collider_DestroyJntSph(play, &parts->soft);
    Collider_DestroyJntSph(play, &parts->hard);
}

// Part `i` at `pos`, `radius` across, as `role` (MODBOSS_PART_*): every frame, before ModParts_Update
static UNUSED void ModParts_Set(ModBossParts* parts, s32 i, Vec3f* pos, f32 radius, s32 role) {
    Sphere16* soft;
    Sphere16* hard;

    if ((i < 0) || (i >= parts->count)) {
        return;
    }
    soft = &parts->softElems[i].dim.worldSphere;
    hard = &parts->hardElems[i].dim.worldSphere;
    soft->center.x = hard->center.x = pos->x;
    soft->center.y = hard->center.y = pos->y;
    soft->center.z = hard->center.z = pos->z;
    soft->radius = hard->radius = radius;
    // Its role takes effect once last frame's blows are read (with the role they were hit in)
    parts->next[i] = role;
}

// Every frame from its update, after the parts are set: last frame's blow into `hurt` (ModHurt_Read; `hurt->part`
// says which), then the body put up again as set (`hittable` false: nothing hits it, it's only bumped into), and its
// focus on its first weak part. MODBOSS_HURT_*
static UNUSED s32 ModParts_Update(ModBossParts* parts, PlayState* play, Actor* boss, ModBossHurt* hurt,
                                  s32 hittable) {
    ModBossHurt soft;
    s32 result;
    s32 softOn = false;
    s32 hardOn = false;
    s32 weak = -1;
    s32 softWas = false;
    s32 i;

    for (i = 0; i < parts->count; i++) {
        if ((parts->role[i] != MOD_PART_OFF) && (parts->role[i] != MOD_PART_ARMOR)) {
            softWas = true;
        }
    }
    // Armour wins: a clang on it that frame takes a blow that crossed a soft part too (as Odolwa)
    // (The developer kit's boss blow asked of the soft collider alone, the read that's kept, and only with a part soft
    // last frame for a sword to have landed on and no clang: never spent on a read thrown away)
    result = ModHurt_ReadCol(hurt, play, boss, &parts->hard.base, false);
    ModHurt_ReadCol(&soft, play, boss, &parts->soft.base, softWas && (result != MOD_HURT_CLANG));
    if (result != MOD_HURT_CLANG) {
        *hurt = soft;
        result = soft.result;
    }
    // The roles set this frame
    for (i = 0; i < parts->count; i++) {
        ColliderElement* s = &parts->softElems[i].base;
        u8 role = parts->next[i];

        parts->role[i] = role;
        s->acElemFlags &= ~ACELEM_ON;
        s->ocElemFlags &= ~OCELEM_ON;
        parts->hardElems[i].base.acElemFlags &= ~ACELEM_ON;
        // An electrified part shocks a sword that strikes it (Player's own rule): only a soft one, since a bounced
        // sword recoils before it's tested
        s->acDmgInfo.effect = (role == MOD_PART_SHOCK) ? 1 : 0;
        if (role == MOD_PART_OFF) {
            continue;
        }
        s->ocElemFlags |= OCELEM_ON;
        if (role == MOD_PART_ARMOR) {
            parts->hardElems[i].base.acElemFlags |= ACELEM_ON;
            hardOn = true;
        } else {
            s->acElemFlags |= ACELEM_ON;
            softOn = true;
        }
        if ((role == MOD_PART_WEAK) && (weak < 0)) {
            weak = i;
        }
    }
    if (weak >= 0) {
        boss->focus.pos.x = parts->softElems[weak].dim.worldSphere.center.x;
        boss->focus.pos.y = parts->softElems[weak].dim.worldSphere.center.y;
        boss->focus.pos.z = parts->softElems[weak].dim.worldSphere.center.z;
    }
    // Put up again, but not in stopped time (a boss gets one update as a time stop begins)
    if (!ModBoss_TimeStopped()) {
        if (hittable && softOn) {
            CollisionCheck_SetAC(play, &play->colChkCtx, &parts->soft.base);
        }
        if (hittable && hardOn) {
            CollisionCheck_SetAC(play, &play->colChkCtx, &parts->hard.base);
        }
        if (parts->solid) {
            CollisionCheck_SetOC(play, &play->colChkCtx, &parts->soft.base);
        }
    }
    return result;
}

#endif
