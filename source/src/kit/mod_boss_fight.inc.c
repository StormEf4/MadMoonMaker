/*
 * File: mod_boss_fight.inc.c
 * Description: Mod - a fight's blows and its end, an overlay kit (see mod_boss_combat.h, "Health", and mod_boss.h,
 * ModBossFight)
 *
 * What every boss on ModBossHealth and ModBossStatus writes the same way: a blow taken in the kit's order (its health,
 * then its stun), its health's lines met another way than a blow the kit read, and the fight lost when Link walks out
 * of it. Compiled into each actor that uses them, its C file including mod_boss.h (or mod_event.h), then this file
 * (#include "kit/mod_boss_fight.inc.c"). Static, so two overlays that include it never define one symbol; UNUSED, so an
 * actor that calls only some of them gets no warning for the rest. The boss and room-boss templates use all three.
 *
 * All of it is called from its boss's own update, so frozen with it in stopped time.
 */

#include "mod_boss.h"
// A blow's stun, burn or ice (the status kit: ModStatus_Apply)
#include "kit/mod_boss_status.inc.c"

/**
 * A blow the kit read (ModParts_Update's or ModHurt_Read's HIT) taken in the kit's order: its health first
 * (ModHealth_TakeHit: the red flash, blood, its iframes, a phase or its defeat), then its element
 * (ModStatus_Apply: a stun's blue, ice, a burn), so the stun's colour is what shows, never the blow's red over it;
 * and no stun into a defeat (a beaten boss is never frozen into its death). `st` may be NULL (a boss with no status).
 * MODBOSSHEALTH_* as TakeHit gives them, and MODBOSSHEALTH_CANT_ACT when it can't act now (stunned, frozen,
 * electrocuted: it drops what it was doing)
 */
static UNUSED s32 ModBossHurt_Take(ModBossHealth* hp, ModBossStatus* st, PlayState* play, Actor* boss,
                                   ModBossHurt* hurt) {
    s32 result = ModHealth_TakeHit(hp, play, boss, hurt);

    if ((st == NULL) || (result & MODHEALTH_DEFEAT)) {
        return result;
    }
    if (ModStatus_Apply(st, play, boss, hurt)) {
        result |= MODBOSSHEALTH_CANT_ACT;
        // Ice shows as ice: the blow's red flash taken off it (a stun's blue has replaced it already)
        if (st->frozen) {
            boss->colorFilterTimer = 0;
        }
    }
    return result;
}

/**
 * Every frame of its fight, from its update: its health's lines met another way than a blow the kit read (a blow while
 * it couldn't see, the play test setting its health): what that means, as a blow's result (MODHEALTH_HIT with
 * _PHASE, its health put on the line and its phase on by one, one a frame as TakeHit goes one a blow; or _DEFEAT, its
 * health 0), for the boss to act on as it would on a blow's. 0 when its health is above its next line. Only while its
 * fight goes on: a boss acts on a DEFEAT once (its action changes, and this isn't asked again)
 */
static UNUSED s32 ModBossHealth_Settle(ModBossHealth* hp) {
    s32 line = (hp->phase < MODHEALTH_PHASES_MAX) ? hp->phaseAt[hp->phase] : 0;

    if (hp->health <= 0) {
        hp->health = 0;
        return MODHEALTH_HIT | MODHEALTH_DEFEAT;
    }
    if ((line > 0) && (hp->health <= line)) {
        hp->health = line;
        hp->phase++;
        return MODHEALTH_HIT | MODHEALTH_PHASE;
    }
    return 0;
}

/**
 * Its fight lost (ModBossFight_Update said MODBOSSFIGHT_LINK_LEFT: Link walked out of it): the fight ended, its theme
 * `theme` ended and the scene's music put back (`*musicStarted` cleared), its arena's wall down (`arena` may be NULL),
 * it no longer a target (its fight's start makes it one again), its health bar gone. What's its own to undo (an attack
 * under way, a hold on Link, its adds, its doors, its weather, the hostility a room's boss took on at its walk-in) it
 * does first; then it sets its own wait
 */
static UNUSED void ModBoss_FightLost(ModBossFight* fight, PlayState* play, Actor* boss, ModBossArena* arena, u16 theme,
                                     u8* musicStarted) {
    ModBossFight_End(fight, play, boss, false);
    ModBoss_EndThemeAuto(play, theme);
    ModBoss_RestoreMusic(play);
    *musicStarted = false;
    if (arena != NULL) {
        arena->on = false;
    }
    boss->flags &= ~ACTOR_FLAG_ATTENTION_ENABLED;
    ModBoss_HideHealth(boss);
}
