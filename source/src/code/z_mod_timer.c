/*
 * File: z_mod_timer.c
 * Description: Mod - the HUD's timer, owned, and the day's clock held (see mod_timer.h)
 *
 * The game's minigame timer does the counting and the drawing (Interface_StartTimer, Interface_DrawTimers in
 * z_parameter.c): it's started here for one owner at a time, held still while a time stop has time stopped, and turned
 * off with the scene and at a game over. Nothing of the game's changes: its own minigames start the same timer
 * themselves, and while one of them has it the mod's can't start.
 */

#include "global.h"
#include "mod_timer.h"
#include "mod_boss.h"

// The timer's owner and count (its type mod_timer.h's). Not static: the timer kit (src/kit/mod_timer.inc.c) starts,
// reads and stops it for its owner; this row holds it still in a time stop and ends it with the scene
ModTimerState gModTimer;

/**
 * Whether the game holds its timers itself this frame: Interface_DrawTimers' own test (paused, a game over, a text
 * box but those it counts through, Link in PLAYER_STATE1_200, a scene change, a cutscene). It counts that time off
 * the timers when it lets them go again, so a time stop's stop is taken off only while the game isn't holding them:
 * never the same time twice
 */
static s32 ModTimer_GameHolds(PlayState* play) {
    MessageContext* msgCtx = &play->msgCtx;
    Player* player = GET_PLAYER(play);

    return IS_PAUSED(&play->pauseCtx) || (play->gameOverCtx.state != GAMEOVER_INACTIVE) ||
           ((msgCtx->msgMode != MSGMODE_NONE) && ((msgCtx->currentTextId < 0x1BB2) || (msgCtx->currentTextId > 0x1BB6))) ||
           ((player != NULL) && (player->stateFlags1 & PLAYER_STATE1_200)) ||
           (play->transitionTrigger != TRANS_TRIGGER_OFF) || (play->transitionMode != TRANS_MODE_OFF) ||
           Play_InCsMode(play);
}

// Off the HUD and no one's (the timer kit's ModTimer_Stop too)
void ModTimer_Off(void) {
    if (gModTimer.owner != NULL) {
        gSaveContext.timerStates[MODTIMER_ID] = TIMER_STATE_OFF;
    }
    bzero(&gModTimer, sizeof(gModTimer));
}

// Started, stopped, read and given time (ModTimer_Start, _Stop, _Left, _Elapsed, _Done, _Add) for its owner: the timer
// kit's, src/kit/mod_timer.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// The day's clock, held (ModClock)

// Who holds it (MODCLOCK_BY_*: not static, the timer kit's ModClock_Held reads it), and whether it was stopped already
// when the first of them took hold
u8 gModClockHeld;
static u8 sClockWasStopped;

void ModClock_Hold(u32 by) {
    if (gModClockHeld == 0) {
        sClockWasStopped = Environment_IsTimeStopped();
    }
    gModClockHeld |= by;
    Environment_StopTime();
}

void ModClock_Release(u32 by) {
    if (!(gModClockHeld & by)) {
        return;
    }
    gModClockHeld &= ~by;
    if ((gModClockHeld == 0) && !sClockWasStopped) {
        Environment_StartTime();
    }
}

void ModClock_Run(void) {
    // As the Skull Kid moves it (DmStk's update): the time's speed, and the day's own offset on top of it
    gSaveContext.save.time = CURRENT_TIME + (u16)R_TIME_SPEED;
    if (R_TIME_SPEED != 0) {
        gSaveContext.save.time = CURRENT_TIME + (u16)((void)0, gSaveContext.save.timeSpeedOffset);
    }
}

s32 ModClock_CycleMinutes(void) {
    s32 minutes = (s32)CURRENT_TIME * (24 * 60) / 0x10000;

    return (CLAMP(CURRENT_DAY, 1, 4) - 1) * 24 * 60 + ((minutes - 6 * 60 + 24 * 60) % (24 * 60));
}

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's row

void ModTimer_OnSceneStart(PlayState* play) {
    // The game's timers outlive a scene: the mod's doesn't (its owner went with the scene). The new scene's clock runs
    // (Environment_Init), and no hold on the old one's carries over
    ModTimer_Off();
    gModClockHeld = 0;
}

void ModTimer_OnDied(PlayState* play) {
    // (Every frame of a game over: the same done once or many times)
    ModTimer_Off();
}

void ModTimer_FrameInput(PlayState* play, Player* player, void* input) {
    u8* state = &gSaveContext.timerStates[MODTIMER_ID];

    if ((gModTimer.owner == NULL) || gModTimer.done) {
        return;
    }
    // Ran out: a count-down the game stopped at 0 (and turns off the frame after), a count-up at its end, held there
    // in the game's stopped state, which still shows it
    if (!gModTimer.countUp) {
        if ((*state == TIMER_STATE_STOP) || (*state == TIMER_STATE_OFF)) {
            gModTimer.done = true;
            gModTimer.frozen = false;
            return;
        }
    } else if (gSaveContext.timerCurTimes[MODTIMER_ID] >= SECONDS_TO_TIMER(gModTimer.seconds)) {
        gSaveContext.timerStopTimes[MODTIMER_ID] = SECONDS_TO_TIMER(gModTimer.seconds);
        *state = TIMER_STATE_7;
        gModTimer.done = true;
        gModTimer.frozen = false;
        return;
    }
    if (ModTimer_GameHolds(play)) {
        return;
    }
    if (ModBoss_TimeStopped()) {
        // a time stop: held where it stands (only once it's counting: the game's start, from the screen's middle, sets
        // its start time when it gets there)
        if (!gModTimer.frozen && (*state == TIMER_STATE_COUNTING)) {
            // At the time it last showed (the frame before's: a twentieth of a second at most, which it then gains)
            gSaveContext.timerStopTimes[MODTIMER_ID] =
                gModTimer.countUp ? gSaveContext.timerCurTimes[MODTIMER_ID]
                               : gSaveContext.timerTimeLimits[MODTIMER_ID] - gSaveContext.timerCurTimes[MODTIMER_ID];
            *state = TIMER_STATE_7;
            gModTimer.frozenAt = osGetTime();
            gModTimer.frozen = true;
        }
    } else if (gModTimer.frozen) {
        // Time moves again: the stopped time given back, and counting on from where it stood
        if (*state == TIMER_STATE_7) {
            gSaveContext.timerPausedOsTimes[MODTIMER_ID] += osGetTime() - gModTimer.frozenAt;
            *state = TIMER_STATE_COUNTING;
        }
        gModTimer.frozen = false;
    }
}
