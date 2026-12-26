/*
 * File: mod_boss_say.inc.c
 * Description: Mod - the boss kit's overlay kit for a boss's say and show: a line that doesn't stop the fight, a phase's
 * theme changed and the music stopped for a cutscene, its defeat's end, its health bar asked for, whether a title card
 * is up, a title that's a message, and whether the frame has room for more effects (ModBoss_Say, _ChangeTheme,
 * _StopMusic, _EndDefeat, _ShowHealth, _TitleShowing, _ShowTitleText, _GfxRoom: mod_boss_show.h)
 *
 * Compiled into each actor that uses them (its C file includes mod_boss.h, then this file:
 * #include "kit/mod_boss_say.inc.c"; the mark kit, src/kit/mod_mark.inc.c, includes it too): the overlay-kit rule
 * (CLAUDE.md, "Code and memory"), so they cost the code segment nothing (memory E6: they were its before), and two
 * overlays that include them never define one symbol. UNUSED: what an actor doesn't call costs it little. What they work
 * on stays the code segment's (z_mod_boss_show.c): the theme, its fanfare and the music put back (ModBoss_PlayTheme,
 * _WinFanfare, _RestoreMusic), the music the kit stopped (gModBossMusicStopped), the health bars (ModBoss_ShowHealthEx)
 * and the cutscene's end (ModBossCs_End).
 *
 * A time stop wins: each is called from the boss's own update or draw, frozen with it (a line is never said in
 * stopped time).
 */

#ifndef MOD_BOSS_SAY_INC_C
#define MOD_BOSS_SAY_INC_C

#include "global.h"
#include "mod_boss.h"
#include "mod_music.h"

// The game's own stored music (audio/code_8019AF00.c)
extern u16 sPrevMainBgmSeqId;

static UNUSED s32 ModBoss_TitleShowing(PlayState* play) {
    return (play->actorCtx.titleCtx.durationTimer != 0) || (play->actorCtx.titleCtx.alpha != 0);
}

static UNUSED s32 ModBoss_ShowTitleText(PlayState* play, u16 textId) {
    // The game's own title card of a message, as it names a place and as its cutscenes show one (z_demo.c): it fades in
    // and out by itself, so nothing waits for it. Not in stopped time, nor over another message
    if (ModBoss_TimeStopped() || (textId == 0) || (play->msgCtx.msgMode != MSGMODE_NONE) ||
        IS_PAUSED(&play->pauseCtx)) {
        return false;
    }
    Message_DisplaySceneTitleCard(play, textId);
    return true;
}

static UNUSED void ModBoss_ShowHealth(Actor* boss, s32 health, s32 maxHealth) {
    ModBoss_ShowHealthEx(boss, health, maxHealth, NULL);
}

static UNUSED s32 ModBoss_Say(PlayState* play, u16 textId) {
    Player* player = GET_PLAYER(play);

    if (ModBoss_TimeStopped() || (play->msgCtx.msgMode != MSGMODE_NONE) || Play_InCsMode(play) ||
        (player->stateFlags1 & (PLAYER_STATE1_TALKING | PLAYER_STATE1_DEAD)) || IS_PAUSED(&play->pauseCtx)) {
        return false;
    }
    // No actor: it's only read for the box's place in its first frames, and a boss dying at once would leave it
    // pointing at freed memory. The header places it
    Message_StartTextbox(play, textId, NULL);
    return true;
}

static UNUSED void ModBoss_ChangeTheme(PlayState* play, u16 seqId) {
    // A theme the game doesn't flag to hand back would be stored as the music to come back to: the scene's is kept
    u16 keep = sPrevMainBgmSeqId;

    ModBoss_PlayTheme(play, seqId);
    sPrevMainBgmSeqId = keep;
}

static UNUSED void ModBoss_StopMusic(u8 frames) {
    ModMusic_FadeOut(NA_BGM_DISABLED, frames);
    gModBossMusicStopped = true;
}

static UNUSED void ModBoss_EndDefeat(ModBossCs* cs, PlayState* play, Actor* boss, u16 themeSeq, u16 fanfareSeq) {
    // (None: it had its fanfare at its moment in the cutscene, ModBoss_WinFanfare, before the end)
    if (fanfareSeq != NA_BGM_DISABLED) {
        ModBoss_WinFanfare(play, themeSeq, fanfareSeq);
    }
    ModBoss_RestoreMusic(play);
    ModBossCs_End(cs, play, boss);
}

static UNUSED s32 ModBoss_GfxRoom(PlayState* play, s32 n) {
    // A flame: about 7 translucent commands, and a matrix and a 5-command scroll from the opaque list's tail
    return (THGA_GetRemaining(&play->state.gfxCtx->polyXlu) > n * 64 + 0x800) &&
           (THGA_GetRemaining(&play->state.gfxCtx->polyOpa) > n * (s32)(sizeof(Mtx) + 5 * sizeof(Gfx)) + 0x2000);
}

#endif
