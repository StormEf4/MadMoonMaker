/*
 * File: z_mod_boss_show.c
 * Description: Mod - the boss kit's presentation (see mod_boss_show.h)
 *
 * The title card, the health bar along the bottom of the screen (drawn from the interface's drawing) and the music.
 * Everything a boss calls here runs from its own update, so a time stop freezes it with the boss; the health bar, drawn
 * from the interface, checks ModBoss_TimeStopped() itself.
 */

#include "global.h"
#include "libc/assert.h"
#include "libc/string.h"
#include "mod_boss.h"
#include "mod_music.h"

// The game's own sequence flags and stored music (audio/code_8019AF00.c)
extern u8 sSeqFlags[];
extern u16 sPrevMainBgmSeqId;
extern u16 sPrevAmbienceSeqId;
#define MOD_SEQ_FLAG_RESTORE (1 << 3)

// The health bar: centred at the bottom of the screen, under the boss's name if there were one
#define BAR_X MODBOSS_BAR_X // (mod_boss_show.h: the play test reads them)
#define BAR_Y MODBOSS_BAR_Y
#define BAR_W MODBOSS_BAR_W
#define BAR_H MODBOSS_BAR_H
#define BAR_LINGER 30 // Frames it stays after the boss stops asking for it
#define BAR_STACK 26  // A second bar this far above the first (room for a name between)
#define BAR_NAME_X ((SCREEN_WIDTH - MOD_BOSS_BAR_NAME_WIDTH) / 2)

// (Globals, not statics, and ModBossHud in mod_boss_show.h: the play test reads them)
ModBossHud gModBossHud[MOD_BOSS_BARS];
// The name over a bar (one at a time): its copy, whose bar it's over, and what it was copied from
u64 gModBossBarName[MOD_BOSS_BAR_NAME_WIDTH * MOD_BOSS_BAR_NAME_HEIGHT / 8];
struct Actor* gModBossBarNameKey;
static void* sBarNameFrom;
u8 gModBossBarNameHeight;

// A boss theme holds the scene's time-of-day music off (see ModBoss_PlayTheme), and what it was
static u8 sFieldMusicHeld;
static u8 sFieldMusicState;
// The theme hands the music back to the scene's own for the hour at its end (ModBoss_HandBackScene)
static u8 sHandBackScene;
// The kit hushed the main music (ModBoss_HushMusic), or changed the theme's tempo (ModBoss_ThemeTempo)
static u8 sMusicHushed;
static u8 sTempoChanged;
// The kit stopped the scene's music for a cutscene (ModBoss_StopMusic): put back if nothing has the music by the end.
// Not static: the say kit's ModBoss_StopMusic (src/kit/mod_boss_say.inc.c) sets it
u8 gModBossMusicStopped;

// The flash that has the screen's fill (only compared, never read: its boss can be gone), and the last frame it may
// stay up unwritten: the frame a per-frame fill (ModBossFlash_Set) was written, FILL_ORPHANED frames past a flash's
static ModBossFlash* sFillOwner;
static u32 sFillFrame;
// A flash whose owner hasn't written it for longer than this is taken off (past a finishing blow's four held frames)
#define FILL_ORPHANED 6

static Color_RGBA8 sDustPrim = { 170, 150, 110, 255 };
static Color_RGBA8 sDustEnv = { 120, 100, 70, 255 };

void ModBossShow_OnSceneStart(PlayState* play) {
    bzero(gModBossHud, sizeof(gModBossHud));
    gModBossBarNameKey = NULL;
    // A new scene sets up its own time-of-day music, and a hush the kit left on is lifted
    sFieldMusicHeld = false;
    sHandBackScene = false;
    gModBossMusicStopped = false;
    ModBoss_RestoreMusic(play);
    // Player_Init clears the fill
    sFillOwner = NULL;
}

void ModBossShow_FrameInput(PlayState* play, Player* player, void* input) {
    // A boss's theme has the main music while it plays: no song of the mod's is put back over it (the kit's own calls
    // start it, end it and hand the music back)
    if (ModBoss_ThemePlaying()) {
        ModMusic_Want(MODMUSIC_OWNER_BOSS_THEME, AudioSeq_GetActiveSeqId(SEQ_PLAYER_BGM_MAIN) & 0xFF);
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// The title card

// The title card on screen, copied here so that it outlives the actor that showed it and its overlay (8-byte
// aligned, as the game's texture loads want). TitleCard_Draw loads at most two 4 KB halves (asserted at the end of the
// file: IDO's static_assert is named by its line, and the game's headers take the lines near the top)
static u64 sTitleTex[MOD_BOSS_TITLE_BYTES / 8];

// The title cards' ROM file (src/static/mod_title_static.c, spec/mod_static.inc): only its addresses are taken, for
// where a card is in it. It's linked after every overlay, past the RAM's end, so a card in RAM is never in its range
// (tools/mod_memory.py checks it on the map)
DECLARE_SEGMENT(mod_title_static)
DECLARE_ROM_SEGMENT(mod_title_static)

s32 ModBoss_TitleInRom(void* tex) {
    return ((uintptr_t)tex >= (uintptr_t)SEGMENT_START(mod_title_static)) &&
           ((uintptr_t)tex < (uintptr_t)SEGMENT_END(mod_title_static));
}

void ModBoss_ReadCard(void* dest, void* tex, size_t size) {
    if (ModBoss_TitleInRom(tex)) {
        DmaMgr_RequestSync(dest,
                           SEGMENT_ROM_START(mod_title_static) +
                               ((uintptr_t)tex - (uintptr_t)SEGMENT_START(mod_title_static)),
                           size);
    } else {
        memcpy(dest, tex, size);
    }
}

void ModBoss_ShowTitleEx(PlayState* play, void* tex, u8 width, u8 height, s16 x, s16 y, s32 silent) {
    s32 rows;

    // Only a size TitleCard_Draw can draw (texkit.check_card_size): its first load is rows of 4096 / width, and the
    // rest is read from 4 KB into the texture, so a taller card must reach exactly 4 KB in whole rows. Every such card
    // fits the copy, laid out as it was (width * height bytes, at most twice 4096)
    if ((width == 0) || ((width % 8) != 0) || (height == 0)) {
        return;
    }
    rows = TMEM_SIZE / width;
    if ((height > 2 * rows) || ((height > rows) && ((TMEM_SIZE % width) != 0))) {
        return;
    }
    ModBoss_ReadCard(sTitleTex, tex, width * height);
    TitleCard_InitBossName(&play->state, &play->actorCtx.titleCtx, sTitleTex, x, y, width, height);
    if (!silent) {
        Audio_PlaySfx(NA_SE_OC_TELOP_IMPACT);
    }
}

void ModBoss_ShowTitle(PlayState* play, void* tex) {
    ModBoss_ShowTitleEx(play, tex, 128, 40, 160, 180, false);
}

// ---------------------------------------------------------------------------------------------------------------------
// The health bar

void ModBoss_ShowHealthEx(Actor* key, s32 health, s32 maxHealth, const ModBossBar* bar) {
    ModBossHud* hud = NULL;
    s32 i;

    // Its own bar, else a free one, else the one closest to going
    for (i = 0; i < MOD_BOSS_BARS; i++) {
        if (gModBossHud[i].boss == key) {
            hud = &gModBossHud[i];
            break;
        }
    }
    for (i = 0; (hud == NULL) && (i < MOD_BOSS_BARS); i++) {
        if (gModBossHud[i].boss == NULL) {
            hud = &gModBossHud[i];
        }
    }
    if (hud == NULL) {
        hud = &gModBossHud[(gModBossHud[1].linger < gModBossHud[0].linger) ? 1 : 0];
    }
    if (hud->boss != key) {
        // A new boss: the bar fills up from empty
        hud->boss = key;
        hud->shown = 0.0f;
        hud->lag = 0.0f;
    }
    hud->health = CLAMP(health, 0, maxHealth);
    hud->maxHealth = maxHealth;
    hud->linger = BAR_LINGER;
    bzero(hud->notchAt, sizeof(hud->notchAt));
    hud->shielded = false;
    if (bar != NULL) {
        for (i = 0; (bar->phaseAt != NULL) && (i < MOD_BOSS_BAR_NOTCHES) && (bar->phaseAt[i] > 0); i++) {
            if (bar->phaseAt[i] < maxHealth) {
                hud->notchAt[i] = BAR_W * bar->phaseAt[i] / maxHealth;
            }
        }
        hud->shielded = bar->shielded;
        // Its name, copied once (the boss's overlay can go while the bar fades), unless another bar still shows the one
        // copy (one name at a time: the second waits for it, rather than the two taking it from each other every
        // frame). A size it can't hold shows none
        for (i = 0; i < MOD_BOSS_BARS; i++) {
            if ((gModBossBarNameKey != NULL) && (gModBossHud[i].boss == gModBossBarNameKey) &&
                (gModBossBarNameKey != key)) {
                break;
            }
        }
        if ((bar->name != NULL) && (i == MOD_BOSS_BARS) &&
            ((gModBossBarNameKey != key) || (sBarNameFrom != bar->name)) &&
            (bar->nameHeight <= MOD_BOSS_BAR_NAME_HEIGHT)) {
            ModBoss_ReadCard(gModBossBarName, bar->name, MOD_BOSS_BAR_NAME_WIDTH * bar->nameHeight);
            gModBossBarNameKey = key;
            sBarNameFrom = bar->name;
            gModBossBarNameHeight = bar->nameHeight;
        }
    }
}

void ModBoss_HideHealth(Actor* key) {
    s32 i;

    for (i = 0; i < MOD_BOSS_BARS; i++) {
        if (gModBossHud[i].boss == key) {
            gModBossHud[i].linger = 0;
        }
    }
}

static void ModBoss_DrawRect(Gfx** gfx, s32 x0, s32 y0, s32 x1, s32 y1, u8 r, u8 g, u8 b, u8 a) {
    if (x1 <= x0) {
        return;
    }
    gDPPipeSync((*gfx)++);
    gDPSetPrimColor((*gfx)++, 0, 0, r, g, b, a);
    gDPFillRectangle((*gfx)++, x0, y0, x1, y1);
}

/**
 * One bar, at `y`: it fades in and out with the hearts, catches up with its health, and pulses in its last quarter
 */
static void ModBoss_DrawBar(PlayState* play, ModBossHud* hud, s32 y) {
    f32 target;
    s32 fill;
    s32 lag;
    s32 a;
    s32 pulse;
    s32 i;

    if ((hud->linger > 0) && !ModBoss_TimeStopped()) {
        hud->linger--;
    }
    // Shown while the boss asks and the hearts are (not in cutscenes)
    if ((hud->linger > 0) && (play->interfaceCtx.healthAlpha > 0)) {
        Math_StepToS(&hud->alpha, play->interfaceCtx.healthAlpha, 20);
    } else {
        Math_StepToS(&hud->alpha, 0, 20);
        if ((hud->alpha == 0) && (hud->linger == 0)) {
            hud->boss = NULL;
            return;
        }
    }
    if (hud->maxHealth <= 0) {
        return;
    }

    target = (f32)hud->health / hud->maxHealth;
    // Frozen with everything else while time is stopped
    if (!ModBoss_TimeStopped()) {
        Math_ApproachF(&hud->shown, target, 0.3f, 0.04f);
        if (hud->lag < hud->shown) {
            hud->lag = hud->shown;
        } else {
            Math_ApproachF(&hud->lag, hud->shown, 0.08f, 0.01f);
        }
    }
    fill = (s32)(hud->shown * BAR_W);
    lag = (s32)(hud->lag * BAR_W);
    a = hud->alpha;
    // The last quarter pulses
    pulse = ((target < 0.25f) && !ModBoss_TimeStopped())
                ? (s32)(40.0f * (Math_SinS(play->gameplayFrames * 0x1800) + 1.0f))
                : 0;

    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL39_Overlay(play->state.gfxCtx);
    gDPSetCombineMode(OVERLAY_DISP++, G_CC_PRIMITIVE, G_CC_PRIMITIVE);
    gDPSetRenderMode(OVERLAY_DISP++, G_RM_XLU_SURF, G_RM_XLU_SURF2);
    // Frame, and the empty bar
    ModBoss_DrawRect(&OVERLAY_DISP, BAR_X - 2, y - 2, BAR_X + BAR_W + 2, y + BAR_H + 2, 0, 0, 0, a * 3 / 4);
    ModBoss_DrawRect(&OVERLAY_DISP, BAR_X, y, BAR_X + BAR_W, y + BAR_H, 60, 20, 20, a * 3 / 4);
    // What was just lost, then what's left: red, with a brighter top edge (grey while it can't be hurt)
    ModBoss_DrawRect(&OVERLAY_DISP, BAR_X, y, BAR_X + lag, y + BAR_H, 255, 220, 150, a);
    if (hud->shielded) {
        ModBoss_DrawRect(&OVERLAY_DISP, BAR_X, y, BAR_X + fill, y + BAR_H, 110, 110, 120, a);
    } else {
        ModBoss_DrawRect(&OVERLAY_DISP, BAR_X, y, BAR_X + fill, y + BAR_H, 200 + pulse / 2, 30 + pulse, 20, a);
        ModBoss_DrawRect(&OVERLAY_DISP, BAR_X, y, BAR_X + fill, y + 2, 255, 110 + pulse, 70, a);
    }
    // Its phases: a dark notch where each begins
    for (i = 0; i < MOD_BOSS_BAR_NOTCHES; i++) {
        if (hud->notchAt[i] != 0) {
            ModBoss_DrawRect(&OVERLAY_DISP, BAR_X + hud->notchAt[i], y, BAR_X + hud->notchAt[i] + 1, y + BAR_H, 0, 0,
                             0, a);
        }
    }
    // Its name, centred over it
    if ((gModBossBarNameKey == hud->boss) && (gModBossBarNameHeight != 0)) {
        s32 top = y - 3 - gModBossBarNameHeight;

        OVERLAY_DISP = Gfx_SetupDL52_NoCD(OVERLAY_DISP);
        gDPSetPrimColor(OVERLAY_DISP++, 0, 0, 255, 255, 255, a);
        gDPLoadTextureBlock(OVERLAY_DISP++, gModBossBarName, G_IM_FMT_IA, G_IM_SIZ_8b, MOD_BOSS_BAR_NAME_WIDTH,
                            gModBossBarNameHeight, 0, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMIRROR | G_TX_CLAMP,
                            G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD, G_TX_NOLOD);
        gSPTextureRectangle(OVERLAY_DISP++, BAR_NAME_X << 2, top << 2, (BAR_NAME_X + MOD_BOSS_BAR_NAME_WIDTH) << 2,
                            (top + gModBossBarNameHeight) << 2, G_TX_RENDERTILE, 0, 0, 1 << 10, 1 << 10);
    }

    CLOSE_DISPS(play->state.gfxCtx);
}

void ModBoss_DrawHud(PlayState* play) {
    s32 i;
    s32 y = BAR_Y;

    // The bosses are frozen too, not asking for them: the bars stay (and while the game is paused)
    if (IS_PAUSED(&play->pauseCtx)) {
        return;
    }
    for (i = 0; i < MOD_BOSS_BARS; i++) {
        if (gModBossHud[i].boss != NULL) {
            ModBoss_DrawBar(play, &gModBossHud[i], y);
        }
        y -= BAR_STACK;
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Text in a fight (ModBoss_Say is the say kit's, src/kit/mod_boss_say.inc.c)

void ModBoss_CloseText(PlayState* play, u16 textId) {
    if ((play->msgCtx.currentTextId == textId) && (play->msgCtx.msgLength != 0)) {
        Message_CloseTextbox(play);
    }
}

s32 ModTatl_Say(PlayState* play, u16 textId) {
    Player* player = GET_PLAYER(play);

    if (player->tatlActor == NULL) {
        return false;
    }
    if ((play->msgCtx.currentTextId == textId) && (play->msgCtx.msgMode != MSGMODE_NONE)) {
        return true;
    }
    // Negative: Tatl talks without being asked. Player clears it after his update each frame, and a boss updates after
    // him, so it's read the next frame: asked for again every frame until she's speaking
    player->tatlTextId = -(s16)textId;
    return false;
}

// ---------------------------------------------------------------------------------------------------------------------
// Flashes and fades

/**
 * Whether the kit may write the screen's fill: it's off, or the kit's own (on as 1, which only the kit writes, and with
 * an owner). Player's fades run on it as a speed (20, -20 and the like), and his respawn fade starts from 0 by itself:
 * while it runs (PLAYER_STATE3_10000000) the kit lets go, putting it off once if it had it, so his fade starts clean
 */
static s32 ModBossFlash_MayFill(PlayState* play) {
    Player* player = GET_PLAYER(play);

    if ((player != NULL) && (player->stateFlags3 & PLAYER_STATE3_10000000)) {
        if ((sFillOwner != NULL) && (R_PLAY_FILL_SCREEN_ON == 1)) {
            Play_FillScreen(play, false, 0, 0, 0, 0);
        }
        sFillOwner = NULL;
        return false;
    }
    return (R_PLAY_FILL_SCREEN_ON == 0) || ((sFillOwner != NULL) && (R_PLAY_FILL_SCREEN_ON == 1));
}

static void ModBossFlash_Begin(ModBossFlash* flash, u8 r, u8 g, u8 b, s32 alpha, s32 in, s32 hold, s32 out) {
    flash->rgb[0] = r;
    flash->rgb[1] = g;
    flash->rgb[2] = b;
    flash->peak = CLAMP(alpha, 0, 255);
    flash->in = in;
    flash->hold = hold;
    flash->out = out;
    flash->timer = 0;
    flash->alpha = 0;
    flash->on = true;
}

void ModBossFlash_Start(ModBossFlash* flash, u8 r, u8 g, u8 b, s32 alpha, s32 out) {
    ModBossFlash_Begin(flash, r, g, b, alpha, 0, 0, out);
}

void ModBossFlash_Cover(ModBossFlash* flash, u8 r, u8 g, u8 b, s32 alpha, s32 in, s32 hold, s32 out) {
    ModBossFlash_Begin(flash, r, g, b, alpha, in, hold, out);
}

void ModBossFlash_Stop(ModBossFlash* flash, PlayState* play) {
    if (sFillOwner == flash) {
        if (R_PLAY_FILL_SCREEN_ON == 1) {
            Play_FillScreen(play, false, 0, 0, 0, 0);
        }
        sFillOwner = NULL;
    }
    flash->on = false;
    flash->alpha = 0;
}

void ModBossFlash_Update(ModBossFlash* flash, PlayState* play) {
    s32 t;

    if (!flash->on) {
        return;
    }
    t = flash->timer++;
    if (t < flash->in) {
        flash->alpha = flash->peak * (t + 1) / flash->in;
    } else if (t < flash->in + flash->hold) {
        flash->alpha = flash->peak;
    } else if (t < flash->in + flash->hold + flash->out) {
        flash->alpha = flash->peak * (flash->in + flash->hold + flash->out - t) / flash->out;
    } else {
        ModBossFlash_Stop(flash, play);
        return;
    }
    // Someone else's fill (Player's fades, another boss's flash): this one gives way, and is over
    if (!ModBossFlash_MayFill(play) || ((sFillOwner != NULL) && (sFillOwner != flash))) {
        flash->on = false;
        flash->alpha = 0;
        return;
    }
    // On is always 1 for the kit's (never a speed Player's fades would read)
    Play_FillScreen(play, true, flash->rgb[0], flash->rgb[1], flash->rgb[2], flash->alpha);
    sFillOwner = flash;
    sFillFrame = play->gameplayFrames + FILL_ORPHANED;
}

void ModBossFlash_Set(ModBossFlash* flash, PlayState* play, u8 r, u8 g, u8 b, s32 alpha) {
    // An alpha of 0 ends it. Otherwise a one-frame cover at `alpha`, written (or refused, as Update's) at once
    if (alpha <= 0) {
        ModBossFlash_Stop(flash, play);
        return;
    }
    ModBossFlash_Begin(flash, r, g, b, alpha, 0, 1, 0);
    ModBossFlash_Update(flash, play);
    if (flash->on) {
        sFillFrame = play->gameplayFrames;
    }
}

s32 ModBossFlash_Covered(ModBossFlash* flash) {
    return flash->on && (flash->alpha >= 255);
}

// The screen's tint (ModScreen_Tint): its colour and the alpha asked for since the last look, its step, and the kit's
// alpha on gPlayVisMonoColor (0: the kit doesn't have it)
static Color_RGBA8_u32 sTint;
static u8 sTintStep;
static s16 sTintNow;

void ModScreen_Tint(u8 r, u8 g, u8 b, u8 alpha, u8 step) {
    sTint.r = r;
    sTint.g = g;
    sTint.b = b;
    sTint.a = alpha;
    sTintStep = step;
}

/**
 * Every frame: the tint asked for this frame faded towards, or away when none was (and the screen's colour let go once
 * it's gone). Only the kit's own: a vanilla cutscene's sepia, while the kit doesn't have it, is left alone
 */
static void ModScreen_UpdateTint(void) {
    s16 target = sTint.a;

    sTint.a = 0;
    if ((target != 0) || (sTintNow != 0)) {
        Math_StepToS(&sTintNow, target, sTintStep);
        gPlayVisMonoColor.rgba = sTint.rgba;
        gPlayVisMonoColor.a = sTintNow;
    }
}

void ModBossShow_UpdatePost(PlayState* play, Player* player) {
    ModScreen_UpdateTint();
    // A boss gone, or frozen while Link dies, with its flash up: taken off (not in stopped time, where its frozen boss
    // keeps it as it was, nor while the game holds frames for a finishing blow). A per-frame fill is taken off here every
    // frame after the one it was written, and written again by its owner after this (this runs from Player's update,
    // before the actors that write one): one its owner didn't write is gone that frame, as a write of off was
    if ((sFillOwner != NULL) && !ModBoss_TimeStopped() && (play->actorCtx.freezeFlashTimer == 0) &&
        ((s32)(play->gameplayFrames - sFillFrame) > 0)) {
        if (R_PLAY_FILL_SCREEN_ON == 1) {
            Play_FillScreen(play, false, 0, 0, 0, 0);
        }
        sFillOwner = NULL;
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// The music

s32 ModBoss_ThemePlaying(void) {
    u16 seqId = AudioSeq_GetActiveSeqId(SEQ_PLAYER_BGM_MAIN);

    if (seqId == NA_BGM_DISABLED) {
        return false;
    }
    seqId &= 0xFF;
    return (seqId < NA_BGM_MAX) && (sSeqFlags[seqId] & MOD_SEQ_FLAG_RESTORE);
}

// The field's own music changes with the time of day (the day's music fading out at 17:10, the Final Hours taking over
// on the last night: z_kankyo.c's Environment_UpdateTimeBasedSequence) and would cut a boss's theme mid-fight. While a
// theme plays, the scene's time-based music is held off as the game's own Goron race does (TIMESEQ_REQUEST, which only
// a new scene changes), and put back when the theme hands the music back: the game then catches up by itself

static void ModBoss_HoldFieldMusic(PlayState* play) {
    if (!sFieldMusicHeld) {
        sFieldMusicHeld = true;
        sFieldMusicState = play->envCtx.timeSeqState;
    }
    play->envCtx.timeSeqState = TIMESEQ_REQUEST;
}

static void ModBoss_ReleaseFieldMusic(PlayState* play) {
    if (sFieldMusicHeld) {
        sFieldMusicHeld = false;
        if (play->state.running && (play->envCtx.timeSeqState == TIMESEQ_REQUEST)) {
            play->envCtx.timeSeqState = sFieldMusicState;
        }
    }
}

/**
 * The theme ended into the scene's own music for the hour (ModBoss_HandBackScene), chosen as the game chooses it when a
 * scene starts (Environment_PlaySceneSequence): its day's song, its night's sounds, the Final Hours. The time of day's
 * music is the game's again from here, never left where a song forced on the scene had it (TIMESEQ_REQUEST: the day's
 * song whatever the hour, no dusk, no Final Hours)
 */
static void ModBoss_PlaySceneForTheHour(PlayState* play) {
    sHandBackScene = false;
    sPrevMainBgmSeqId = NA_BGM_DISABLED;
    SEQCMD_STOP_SEQUENCE(SEQ_PLAYER_BGM_MAIN, 0);
    // Nothing of the scene's playing, as a scene start without its music going on finds it (Play_Init's order)
    gSaveContext.seqId = (u8)NA_BGM_DISABLED;
    gSaveContext.ambienceId = AMBIENCE_ID_DISABLED;
    play->envCtx.timeSeqState = TIMESEQ_DISABLED;
    Environment_PlaySceneSequence(play);
    gSaveContext.seqId = play->sceneSequences.seqId;
    gSaveContext.ambienceId = play->sceneSequences.ambienceId;
}

void ModBoss_PlayTheme(PlayState* play, u16 seqId) {
    gModBossMusicStopped = false;
    Audio_SetMainBgmVolume(0x7F, 0);
    Audio_PlayBgm_StorePrevBgm(seqId);
    ModBoss_HoldFieldMusic(play);
}

void ModBoss_EndTheme(PlayState* play) {
    Audio_SetMainBgmVolume(0x7F, 0);
    ModBoss_ReleaseFieldMusic(play);
    if (play->state.running) {
        if (sHandBackScene && ModBoss_ThemePlaying()) {
            ModBoss_PlaySceneForTheHour(play);
        } else {
            Audio_RestorePrevBgm();
        }
    } else if (ModBoss_ThemePlaying()) {
        // As an exit that doesn't keep the music stops it: the next scene starts its own, even the one the theme
        // replaced
        SEQCMD_STOP_SEQUENCE(SEQ_PLAYER_BGM_MAIN, 0);
        gSaveContext.seqId = (u8)NA_BGM_DISABLED;
        sPrevMainBgmSeqId = NA_BGM_DISABLED;
    }
    sHandBackScene = false;
}

/**
 * What Audio_RestorePrevBgm does, without needing the playing sequence to be flagged SEQ_FLAG_RESTORE
 */
static void ModBoss_HandBackBgm(void) {
    if ((sPrevMainBgmSeqId == NA_BGM_DISABLED) || (sPrevMainBgmSeqId == NA_BGM_GENERAL_SFX)) {
        SEQCMD_STOP_SEQUENCE(SEQ_PLAYER_BGM_MAIN, 0);
    } else {
        if (sPrevMainBgmSeqId == NA_BGM_AMBIENCE) {
            sPrevMainBgmSeqId = sPrevAmbienceSeqId;
        }
        SEQCMD_PLAY_SEQUENCE(SEQ_PLAYER_BGM_MAIN, 0, sPrevMainBgmSeqId + SEQ_FLAG_ASYNC);
    }
    sPrevMainBgmSeqId = NA_BGM_DISABLED;
}

void ModBoss_EndThemeSeq(PlayState* play, u16 seqId) {
    u16 active = AudioSeq_GetActiveSeqId(SEQ_PLAYER_BGM_MAIN);

    Audio_SetMainBgmVolume(0x7F, 0);
    ModBoss_ReleaseFieldMusic(play);
    if ((active == NA_BGM_DISABLED) || ((active & 0xFF) != (seqId & 0xFF))) {
        // Something else has the music already
        sHandBackScene = false;
        return;
    }
    if (play->state.running && sHandBackScene) {
        ModBoss_PlaySceneForTheHour(play);
    } else if (play->state.running) {
        ModBoss_HandBackBgm();
    } else {
        SEQCMD_STOP_SEQUENCE(SEQ_PLAYER_BGM_MAIN, 0);
        gSaveContext.seqId = (u8)NA_BGM_DISABLED;
        sPrevMainBgmSeqId = NA_BGM_DISABLED;
        sHandBackScene = false;
    }
}

void ModBoss_EndThemeAuto(PlayState* play, u16 seqId) {
    if (((seqId & 0xFF) < NA_BGM_MAX) && (sSeqFlags[seqId & 0xFF] & MOD_SEQ_FLAG_RESTORE)) {
        ModBoss_EndTheme(play);
    } else {
        ModBoss_EndThemeSeq(play, seqId);
    }
}

void ModBoss_HushMusic(u8 volume, u8 frames) {
    Audio_SetMainBgmVolume(volume, frames);
    sMusicHushed = (volume != 0x7F);
}

void ModBoss_ThemeTempo(f32 scale, u8 frames) {
    // The tempo alone (Audio_SetSeqTempoAndFreq would change the pitch too)
    if ((scale > 0.99f) && (scale < 1.01f)) {
        SEQCMD_RESET_TEMPO(SEQ_PLAYER_BGM_MAIN, frames);
        sTempoChanged = false;
    } else {
        SEQCMD_SCALE_TEMPO(SEQ_PLAYER_BGM_MAIN, frames, (u16)(scale * 100.0f));
        sTempoChanged = true;
    }
}

void ModBoss_WinFanfare(PlayState* play, u16 themeSeq, u16 fanfareSeq) {
    if (play->state.running &&
        ((sPrevMainBgmSeqId == NA_BGM_DISABLED) || (sPrevMainBgmSeqId == NA_BGM_GENERAL_SFX))) {
        // No scene music to come back (a boss room): the fanfare in the theme's place, as the game's bosses play it,
        // and the theme gone
        Audio_SetMainBgmVolume(0x7F, 0);
        ModBoss_ReleaseFieldMusic(play);
        SEQCMD_PLAY_SEQUENCE(SEQ_PLAYER_BGM_MAIN, 0, fanfareSeq | SEQ_FLAG_ASYNC);
        sPrevMainBgmSeqId = NA_BGM_DISABLED;
    } else {
        ModBoss_EndThemeAuto(play, themeSeq);
        if (play->state.running) {
            Audio_PlayFanfare(fanfareSeq);
        }
    }
    sMusicHushed = sTempoChanged = sHandBackScene = gModBossMusicStopped = false;
}

void ModBoss_HandBackScene(PlayState* play) {
    // (The scene's own as what's handed back, so the win fanfare knows there's music to come back to)
    sPrevMainBgmSeqId =
        (play->sceneSequences.seqId == NA_BGM_NO_MUSIC) ? (u16)NA_BGM_DISABLED : (u16)play->sceneSequences.seqId;
    sHandBackScene = true;
}

void ModBoss_RestoreMusic(PlayState* play) {
    if (sMusicHushed) {
        Audio_SetMainBgmVolume(0x7F, 0);
        sMusicHushed = false;
    }
    if (sTempoChanged) {
        SEQCMD_RESET_TEMPO(SEQ_PLAYER_BGM_MAIN, 0);
        sTempoChanged = false;
    }
    ModBoss_ReleaseFieldMusic(play);
    if (gModBossMusicStopped) {
        // The scene's music stopped for a cutscene that's over (or its boss gone mid-way), with nothing played since:
        // the scene's own for the hour again (not while the scene's being taken down: the next scene starts its own)
        gModBossMusicStopped = false;
        if (play->state.running && (AudioSeq_GetActiveSeqId(SEQ_PLAYER_BGM_MAIN) == NA_BGM_DISABLED)) {
            ModBoss_PlaySceneForTheHour(play);
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Fight beats

s32 ModBoss_BeginIntro(ModBossCs* cs, PlayState* play, Actor* boss) {
    cs->cam.haltActors |= MODBOSSCAM_HALT;
    if (!ModBossCs_Begin(cs, play, boss, 0)) {
        return false;
    }
    ModBoss_HushMusic(0, 20);
    return true;
}

void ModBoss_Reveal(PlayState* play, void* titleTex, u16 themeSeq) {
    if (titleTex != NULL) {
        ModBoss_ShowTitle(play, titleTex);
    }
    ModBoss_PlayTheme(play, themeSeq);
}

s32 ModBoss_BeginDefeat(ModBossCs* cs, ModBossCsGate* gate, PlayState* play, Actor* boss, u16 tauntTextId) {
    if (boss->flags & ACTOR_FLAG_HOSTILE) {
        // The finishing blow's frame: its line cut off, its theme hushed, and nothing more of it to fight
        if (tauntTextId != 0) {
            ModBoss_CloseText(play, tauntTextId);
        }
        ModBoss_HushMusic(0, 20);
        boss->flags &= ~(ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_HOSTILE);
    }
    cs->cam.haltActors |= MODBOSSCAM_HALT;
    return ModBossCsGate_Update(gate, play, &cs->cam) && ModBossCs_Begin(cs, play, boss, 0);
}

// ---------------------------------------------------------------------------------------------------------------------
// The frame's display lists: ModBoss_GfxRoom is the say kit's, src/kit/mod_boss_say.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Effects

void ModFx_DustRing(PlayState* play, Vec3f* centre, s32 count, f32 radius, f32 speed) {
    Vec3f pos;
    Vec3f vel;
    Vec3f accel;
    s32 i;

    for (i = 0; i < count; i++) {
        s16 angle = (s16)(i * 0x10000 / count) + (s16)Rand_ZeroFloat(0x1000);

        ModBoss_Offset(&pos, centre, angle, radius, 0.0f, 5.0f);
        vel.x = Math_SinS(angle) * speed;
        vel.y = 1.0f;
        vel.z = Math_CosS(angle) * speed;
        accel.x = vel.x * -0.05f;
        accel.y = 0.05f;
        accel.z = vel.z * -0.05f;
        func_800B0F18(play, &pos, &vel, &accel, &sDustPrim, &sDustEnv, 250, 30, 16);
    }
}

void ModFx_Fire(PlayState* play, Vec3f* pos, s16 scale) {
    static Vec3f sFlameAccel = { 0.0f, 0.15f, 0.0f };
    Vec3f flame;

    flame.x = pos->x + Rand_CenteredFloat(scale * 0.4f);
    flame.y = pos->y;
    flame.z = pos->z + Rand_CenteredFloat(scale * 0.4f);
    // Types from 100 up are drawn yellow and red; below that, white and cyan
    EffectSsKFire_Spawn(play, &flame, &gZeroVec3f, &sFlameAccel, scale, 100);
}

void ModFx_Smoke(PlayState* play, Vec3f* pos) {
    static Color_RGBA8 sSmokePrim = { 45, 40, 40, 170 };
    static Color_RGBA8 sSmokeEnv = { 15, 12, 12, 0 };
    static Vec3f sSmokeAccel = { 0.0f, 0.05f, 0.0f };
    Vec3f velocity;

    velocity.x = Rand_CenteredFloat(1.0f);
    velocity.y = 2.0f + Rand_ZeroFloat(1.5f);
    velocity.z = Rand_CenteredFloat(1.0f);
    func_800B0EB0(play, pos, &velocity, &sSmokeAccel, &sSmokePrim, &sSmokeEnv, 300, 30, 45);
}

void ModFx_Puff(PlayState* play, Vec3f* pos, s16 scale, s32 color) {
    func_800B3030(play, pos, &gZeroVec3f, &gZeroVec3f, scale, 0, color);
}

void ModFx_Vanish(PlayState* play, Vec3f* pos, f32 rise, s32 sound) {
    Vec3f puff = *pos;

    puff.y += rise;
    ModFx_Puff(play, &puff, 100, MODFX_PUFF_RED);
    if (sound) {
        SoundSource_PlaySfxAtFixedWorldPos(play, &puff, 11, NA_SE_EN_EXTINCT);
    }
}

static_assert(MOD_BOSS_TITLE_BYTES == 2 * TMEM_SIZE, "a title card is at most two TMEM loads");
