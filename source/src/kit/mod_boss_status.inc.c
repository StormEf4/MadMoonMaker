/*
 * File: mod_boss_status.inc.c
 * Description: Mod - the boss kit's overlay kit for stuns, burns and ice (ModBossStatus, mod_boss_combat.h)
 *
 * ModStatus_Init, _Apply, _Update and _Draw, compiled into each actor that uses them (its C file includes mod_boss.h or
 * mod_enemy.h, then this file: #include "kit/mod_boss_status.inc.c"; the fight kit, src/kit/mod_boss_fight.inc.c,
 * includes it too): the overlay-kit rule (CLAUDE.md, "Code and memory"), so they cost the code segment nothing (memory
 * E6: they were its before), and two overlays that include them never define one symbol. UNUSED: what an actor doesn't
 * call costs it little. The state is the actor's own ModBossStatus; a burn's points go into its health through the code
 * segment's ModHealth_Hurt.
 *
 * A time stop wins: each is called from the actor's own update or draw, frozen with it (and its draw is
 * silent in stopped time).
 */

#ifndef MOD_BOSS_STATUS_INC_C
#define MOD_BOSS_STATUS_INC_C

#include "global.h"
#include "libc/string.h"
#include "mod_boss.h"
#include "overlays/actors/ovl_En_Clear_Tag/z_en_clear_tag.h"

// Burning: a point of damage every so many frames
#define BURN_TICK 20

static UNUSED void ModStatus_Init(ModBossStatus* st) {
    bzero(st, sizeof(ModBossStatus));
    st->stunFrames = 40;
    st->freezeFrames = 80;
    st->burnFrames = 60;
    st->resistFrames = 120;
    st->size = 0.6f;
}

/**
 * The ice breaks (its time's up, or a blunt blow)
 */
static UNUSED void ModBossStatus_Thaw(ModBossStatus* st, PlayState* play, Actor* boss) {
    st->frozen = false;
    st->stun = 0;
    st->drawType = ACTOR_DRAW_DMGEFF_FIRE;
    st->alpha = 0.0f;
    Actor_SpawnIceEffects(play, boss, &boss->focus.pos, 1, 6, st->size * 0.5f, 0.2f);
    Actor_PlaySfx(boss, NA_SE_EV_ICE_BROKEN);
}

static UNUSED s32 ModStatus_Apply(ModBossStatus* st, PlayState* play, Actor* boss, ModBossHurt* hurt) {
    if (hurt->result != MOD_HURT_HIT) {
        return MODSTATUS_CANT_ACT(st);
    }
    // Ice breaks under any blow but the ones the game's ice holds against (arrows, nuts, magic: EnKame's 0xDB0B3)
    if (st->frozen && !(hurt->dmgFlags & 0xDB0B3)) {
        ModBossStatus_Thaw(st, play, boss);
    }
    switch (hurt->effect) {
        case MOD_DMGEFF_STUN:
        case MOD_DMGEFF_SHOCK:
            if ((st->resist == 0) && (st->stunFrames > 0)) {
                st->stun = st->stunFrames;
                st->resist = st->stunFrames + st->resistFrames;
                Actor_SetColorFilter(boss, COLORFILTER_COLORFLAG_BLUE, 255, COLORFILTER_BUFFLAG_OPA, st->stun);
                Actor_PlaySfx(boss, NA_SE_EN_COMMON_FREEZE);
                if (hurt->effect == MOD_DMGEFF_SHOCK) {
                    st->drawType = ACTOR_DRAW_DMGEFF_ELECTRIC_SPARKS_SMALL;
                    st->alpha = 2.0f;
                }
            }
            break;
        case MOD_DMGEFF_FIRE:
            if (st->burnFrames > 0) {
                st->burn = st->burnFrames;
                st->drawType = ACTOR_DRAW_DMGEFF_FIRE;
                st->alpha = 4.0f;
            }
            break;
        case MOD_DMGEFF_FREEZE:
            if ((st->resist == 0) && (st->freezeFrames > 0)) {
                st->frozen = true;
                st->stun = st->freezeFrames;
                st->resist = st->freezeFrames + st->resistFrames;
                st->burn = 0;
                st->drawType = ACTOR_DRAW_DMGEFF_FROZEN_NO_SFX;
                st->alpha = 1.0f;
                st->steam = 0.9f;
            }
            break;
        case MOD_DMGEFF_LIGHT:
            st->drawType = ACTOR_DRAW_DMGEFF_LIGHT_ORBS;
            st->alpha = 4.0f;
            Actor_Spawn(&play->actorCtx, play, ACTOR_EN_CLEAR_TAG, hurt->pos.x, hurt->pos.y, hurt->pos.z, 0, 0, 0,
                        CLEAR_TAG_PARAMS(CLEAR_TAG_LARGE_LIGHT_RAYS));
            break;
    }
    return MODSTATUS_CANT_ACT(st);
}

static UNUSED s32 ModStatus_Update(ModBossStatus* st, PlayState* play, Actor* boss, ModBossHealth* hp) {
    s32 flags = 0;

    DECR(st->resist);
    if (st->stun > 0) {
        st->stun--;
        if ((st->stun == 0) && st->frozen) {
            ModBossStatus_Thaw(st, play, boss);
        }
    }
    if (st->burn > 0) {
        st->burn--;
        // Kept alight while it burns
        if (st->alpha < 1.0f) {
            st->alpha = 1.0f;
        }
        // A point a tick, but for health that counts blows (countHits): the blow that lit it was its one, whatever
        // else it did
        if (((st->burn % BURN_TICK) == 0) && (hp != NULL) && !hp->countHits) {
            s16 invincible = hp->invincible;

            flags = ModHealth_Hurt(hp, play, boss, 1, NULL);
            if (hp->burnSteady) {
                hp->invincible = invincible;
            }
        }
    }
    if (st->drawType == ACTOR_DRAW_DMGEFF_FROZEN_NO_SFX) {
        Math_StepToF(&st->steam, 0.6f, 0.015f);
    } else {
        Math_StepToF(&st->alpha, 0.0f, 0.05f);
    }
    return flags;
}

static UNUSED void ModStatus_Draw(ModBossStatus* st, PlayState* play, Actor* boss, Vec3f* parts, s32 count) {
    f32 scale = st->size;

    if ((st->alpha <= 0.001f) || (count <= 0)) {
        return;
    }
    // Fading as it dies down, as the game's enemies (EnKame)
    if (st->drawType != ACTOR_DRAW_DMGEFF_FROZEN_NO_SFX) {
        scale *= CLAMP_MAX((st->alpha + 1.0f) * 0.5f, 1.0f);
    }
    // Its looping sound comes through the actor: none in stopped time
    Actor_DrawDamageEffects(play, ModBoss_TimeStopped() ? NULL : boss, parts, count, scale, st->steam, st->alpha,
                            st->drawType);
}

#endif
