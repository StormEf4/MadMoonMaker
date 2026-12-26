/*
 * File: mod_boss_poise.inc.c
 * Description: Mod - a poise, a break meter beside a boss's health, an overlay kit (see mod_boss_combat.h,
 * ModBossPoise)
 *
 * Blows on a part that don't hurt its health but bring it down (a colossus's legs, a guard that breaks): each adds its
 * weight, read from the boss's table of ModBossPoiseWeight lines by the part it landed on and what struck it, and at its
 * max it's broken. The developer kit's one hit kills is asked here, so no boss asks it by hand for a count of its own.
 * Compiled into each actor that uses it, its C file including mod_boss.h, then this file
 * (#include "kit/mod_boss_poise.inc.c"). Static, so two overlays that include it never define one symbol; UNUSED, so an
 * actor that calls only some of it gets no warning for the rest.
 *
 * All of it is called from its boss's own update, so frozen with it in stopped time.
 */

#include "mod_boss.h"
// Its slow motion and hit-stop (the trail kit)
#include "kit/mod_boss_trail.inc.c"
#include "mod_dev.h"
#include "overlays/effects/ovl_Effect_Ss_Hitmark/z_eff_ss_hitmark.h"

/**
 * Empty again, broken at `max`; its scale 1, 8 frames between blows that count, 2 frames' hit-stop, no grunt (the boss
 * sets `sfxId`, `scale`, `iframes` and `hitStop` after it as it likes)
 */
static UNUSED void ModBossPoise_Reset(ModBossPoise* poise, s16 max) {
    poise->value = 0;
    poise->max = max;
    poise->scale = 1.0f;
    poise->iframes = 8;
    poise->invincible = 0;
    poise->sfxId = 0;
    poise->hitStop = 2;
}

/**
 * Every frame from its update: the frames between blows count down
 */
static UNUSED void ModBossPoise_Update(ModBossPoise* poise) {
    DECR(poise->invincible);
}

/**
 * A blow the kit read (`hurt`, a HIT on one of its parts) counted: its weight the most of `weights`' lines (`count`)
 * that match its part and source (MODBOSS_POISE_ANY matches any, MODBOSS_POISE_BLADE a blade: MODBOSS_SRC_IS_BLADE),
 * 1 with none, times `scale`, at least 1; a blow of Link's as the developer kit's tools have it (one hit kills: the
 * rest of what breaks it). The blow shows: a red hitmark where it landed, the boss's grunt, its hit-stop, then
 * `iframes` frames when none counts. MODBOSSPOISE_HIT, with _BROKEN once it's at its max (it stays there until the boss
 * resets it); 0 for a blow that didn't count (not a HIT, in its iframes, or broken already)
 */
static UNUSED s32 ModBossPoise_TakeHit(ModBossPoise* poise, PlayState* play, Actor* boss, ModBossHurt* hurt,
                                       const ModBossPoiseWeight* weights, s32 count) {
    s32 weight = 0;
    s32 i;

    if ((hurt->result != MOD_HURT_HIT) || (poise->invincible > 0) || (poise->value >= poise->max)) {
        return 0;
    }
    for (i = 0; i < count; i++) {
        const ModBossPoiseWeight* w = &weights[i];

        if (((w->part == MODBOSS_POISE_ANY) || (w->part == hurt->part)) &&
            ((w->source == MODBOSS_POISE_ANY) || (w->source == hurt->source) ||
             ((w->source == MODBOSS_POISE_BLADE) && MODBOSS_SRC_IS_BLADE(hurt->source))) &&
            (w->weight > weight)) {
            weight = w->weight;
        }
    }
    if (weight == 0) {
        weight = 1;
    }
    weight = (s32)(weight * poise->scale + 0.5f);
    if (weight < 1) {
        weight = 1;
    }
    if (hurt->byLink) {
        weight = ModDev_LinksBlow(weight, poise->max - poise->value);
    }
    EffectSsHitmark_SpawnFixedScale(play, EFFECT_HITMARK_RED, &hurt->pos);
    if (poise->sfxId != 0) {
        Actor_PlaySfx(boss, poise->sfxId);
    }
    if (poise->hitStop > 0) {
        ModHitStop(boss, poise->hitStop);
    }
    poise->invincible = poise->iframes;
    poise->value = CLAMP_MAX(poise->value + weight, poise->max);
    return (poise->value >= poise->max) ? (MODBOSSPOISE_HIT | MODBOSSPOISE_BROKEN) : MODBOSSPOISE_HIT;
}
