/*
 * File: mod_boss_death.inc.c
 * Description: Mod - the boss kit's overlay kit for a big one's death (ModBossDeath, mod_boss_combat.h)
 *
 * Its death as a sequence, in its own cutscene: the finishing blow's freeze, slow motion, explosions over its body,
 * fading, and a last great blast that whites the screen out. Compiled into the boss's own overlay (its C file includes
 * mod_boss.h, then this file: #include "kit/mod_boss_death.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and
 * memory"), so it costs the code segment nothing, and two overlays that include it never define one symbol. UNUSED:
 * what a boss doesn't call costs it little (IDO keeps an 8-byte stub of a static function nothing calls). Its state is
 * the boss's own (ModBossDeath, in its struct); the slow motion, the blasts and the white are the code segment's
 * (ModBoss_SlowMotion, ModFx_Explode, the kit's owned ModBossFlash).
 *
 * A time stop wins: everything here is called from the boss's own update, frozen with it.
 */

#ifndef MOD_BOSS_DEATH_INC_C
#define MOD_BOSS_DEATH_INC_C

#include "global.h"
#include "mod_boss.h"
// Its slow motion and hit-stop (the trail kit)
#include "kit/mod_boss_trail.inc.c"

// The finishing blow (the game's own freeze and sound): it can't be targeted or hurt Link again. Its music is its own
static UNUSED void ModDeath_Start(ModBossDeath* death, PlayState* play, Actor* boss) {
    death->timer = 0;
    death->fade = 1.0f;
    Enemy_StartFinishingBlow(play, boss);
    boss->flags &= ~(ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_HOSTILE);
}

// Every frame from its update, over its `count` `parts`: MODBOSSDEATH_EV_* (0: nothing this frame). DONE waits for the
// last blast's white to be gone
static UNUSED s32 ModDeath_Update(ModBossDeath* death, PlayState* play, Actor* boss, Vec3f* parts, s32 count) {
    s32 event = 0;
    s16 t = ++death->timer;

    // After the finishing blow's own freeze (a frame, then four held)
    if ((t > 6) && (t <= 6 + death->slowFrames)) {
        ModBoss_SlowMotion(play);
    }
    if ((death->blastEvery > 0) && (count > 0) && (t <= death->blastsEnd) && ((t % death->blastEvery) == 0)) {
        s32 i = (s32)Rand_ZeroFloat(count);

        ModFx_Explode(play, boss, &parts[CLAMP_MAX(i, count - 1)], death->blastRadius, 0,
                      ((t % (death->blastEvery * 3)) == 0) ? 2 : 0);
        // Flashing red and grey (grey silently, with the intensity's flag: its sound is the light arrow's)
        Actor_SetColorFilter(boss, ((t / death->blastEvery) & 1) ? COLORFILTER_COLORFLAG_RED : COLORFILTER_COLORFLAG_GRAY,
                             COLORFILTER_INTENSITY_FLAG | 255, COLORFILTER_BUFFLAG_OPA, death->blastEvery);
        event = MODDEATH_EV_BLAST;
    }
    if ((t > death->blastsEnd) && (death->frames > death->blastsEnd)) {
        death->fade = CLAMP(1.0f - (f32)(t - death->blastsEnd) / (death->frames - death->blastsEnd), 0.0f, 1.0f);
    }
    if (t == death->frames - 1) {
        ModFx_Explode(play, boss, &boss->focus.pos, death->blastRadius * 2.0f, 0, 6);
        // The screen white, through the kit's owned fill (never Player's respawn fade's register by hand)
        ModBossFlash_Cover(&death->flash, 255, 255, 255, 255, 2, 3, 15);
        event = MODDEATH_EV_FINAL;
    } else if ((t >= death->frames) && !death->flash.on) {
        event = MODDEATH_EV_DONE;
    }
    ModBossFlash_Update(&death->flash, play);
    return event;
}

#endif
