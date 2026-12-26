/*
 * File: mod_timer.inc.c
 * Description: Mod - the count kit: the HUD's timer if it's free, else a count of the kit's own, an overlay kit (see
 * mod_timer.h, ModTimerCount)
 *
 * For an owner that counts whether or not the HUD's one timer is free (a colossus's steam while a minigame has the
 * timer): the game's timer through ModTimer when it can have it, else frames counted here from the owner's update and
 * shown as a number (ModHud_Number) from its Draw. Either way the owner asks the same calls, never a count of its own
 * beside the timer. Compiled into each actor that uses it, its C file including mod_boss.h, then this file
 * (#include "kit/mod_timer.inc.c"). Static, so two overlays that include it never define one symbol; UNUSED, so an
 * actor that calls only some of it gets no warning for the rest.
 *
 * Its own count goes on from the owner's update only, and not while time is stopped (ModBoss_TimeStopped:
 * an owner a time stop doesn't freeze is held still all the same), as ModTimer holds the HUD's.
 *
 * The timer itself, lent (ModTimer_Start, _Stop, _Left, _Elapsed, _Done, _Add), and ModClock_Held are here too, static
 * and UNUSED as the rest: an owner of the HUD's timer includes this file, the code segment keeping only the timer's state
 * and its row (z_mod_timer.c).
 */

#ifndef MOD_TIMER_INC_C
#define MOD_TIMER_INC_C

#include "global.h"
#include "libc/string.h"
#include "mod_boss.h"
#include "mod_hud.h"
#include "mod_timer.h"

// ---------------------------------------------------------------------------------------------------------------------
// The HUD's timer, lent to its owner (memory E6: the code segment's before; its state, gModTimer, and holding it in The
// World and ending it with the scene stay z_mod_timer.c's), and whether anyone holds the day's clock

static UNUSED s32 ModTimer_Start(void* owner, s32 seconds, s32 countUp) {
    if ((owner == NULL) || ((gModTimer.owner != NULL) && (gModTimer.owner != owner))) {
        return false;
    }
    // One of the game's own minigames has it
    if ((gModTimer.owner == NULL) && (gSaveContext.timerStates[MODTIMER_ID] != TIMER_STATE_OFF)) {
        return false;
    }
    bzero(&gModTimer, sizeof(gModTimer));
    gModTimer.owner = owner;
    gModTimer.countUp = (countUp != 0);
    // (A count-up given no end ends at the most the HUD shows: past it, its digits would be wrong)
    if (gModTimer.countUp && (seconds <= 0)) {
        seconds = MODTIMER_SECONDS_MAX;
    }
    gModTimer.seconds = CLAMP(seconds, 1, MODTIMER_SECONDS_MAX);
    // The game's own: from the screen's middle to its place under the hearts, then counting (given 0 seconds, it
    // counts up)
    Interface_StartTimer(MODTIMER_ID, gModTimer.countUp ? 0 : gModTimer.seconds);
    return true;
}

static UNUSED void ModTimer_Stop(void* owner) {
    if ((owner != NULL) && (gModTimer.owner == owner)) {
        ModTimer_Off();
    }
}

static UNUSED s32 ModTimer_Left(void* owner) {
    s32 shown = gSaveContext.timerCurTimes[MODTIMER_ID];

    if ((owner == NULL) || (gModTimer.owner != owner) || gModTimer.done) {
        return 0;
    }
    if (!gModTimer.countUp) {
        return shown;
    }
    return MAX(SECONDS_TO_TIMER(gModTimer.seconds) - shown, 0);
}

static UNUSED s32 ModTimer_Elapsed(void* owner) {
    s32 shown = gSaveContext.timerCurTimes[MODTIMER_ID];

    if ((owner == NULL) || (gModTimer.owner != owner)) {
        return 0;
    }
    if (gModTimer.countUp) {
        return shown;
    }
    // (A count-down that ran out shows 0: all of it gone)
    return SECONDS_TO_TIMER(gModTimer.seconds) + gModTimer.added - (gModTimer.done ? 0 : shown);
}

static UNUSED void ModTimer_Add(void* owner, s32 seconds) {
    s32 limit;
    s32 shown;

    if ((owner == NULL) || (gModTimer.owner != owner) || gModTimer.done || (seconds == 0)) {
        return;
    }
    if (gModTimer.countUp) {
        // Its end moved: never before what it shows (it ends there), never past what the HUD shows
        shown = gSaveContext.timerCurTimes[MODTIMER_ID] / 100 + 1;
        gModTimer.seconds = CLAMP(gModTimer.seconds + seconds, shown, MODTIMER_SECONDS_MAX);
        return;
    }
    // A count-down shows its limit less the time gone (z_parameter.c, Interface_DrawTimers, counting or held): the
    // limit moved, never below a hundredth left, nor past the most the HUD shows
    shown = gSaveContext.timerCurTimes[MODTIMER_ID];
    limit = gSaveContext.timerTimeLimits[MODTIMER_ID];
    seconds = CLAMP(SECONDS_TO_TIMER(seconds), 1 - shown, SECONDS_TO_TIMER(MODTIMER_SECONDS_MAX) + 99 - shown);
    gSaveContext.timerTimeLimits[MODTIMER_ID] = limit + seconds;
    gModTimer.added += seconds;
}

static UNUSED s32 ModTimer_Done(void* owner) {
    return (owner != NULL) && (gModTimer.owner == owner) && gModTimer.done;
}

static UNUSED s32 ModClock_Held(void) {
    return gModClockHeld != 0;
}

// ---------------------------------------------------------------------------------------------------------------------
// The count kit: the HUD's timer if it's free, else a count of the kit's own

#define MODTIMERCOUNT_FPS 20 // The game's frames a second

/**
 * Started (again: afresh): the HUD's timer for `owner` if it's free (ModTimer_Start), else the kit's own count, drawn
 * at (`x`, `y`) on the HUD. `seconds` and `countUp` as ModTimer_Start's. Whether the HUD's timer is the owner's
 */
static UNUSED s32 ModTimer_StartOrCount(ModTimerCount* count, void* owner, s32 seconds, s32 countUp, s16 x, s16 y) {
    if (countUp && (seconds <= 0)) {
        seconds = MODTIMER_SECONDS_MAX;
    }
    count->seconds = CLAMP(seconds, 1, MODTIMER_SECONDS_MAX);
    count->countUp = (countUp != 0);
    count->x = x;
    count->y = y;
    count->on = true;
    count->owned = ModTimer_Start(owner, count->seconds, count->countUp);
    count->frames = count->countUp ? 0 : count->seconds * MODTIMERCOUNT_FPS;
    return count->owned;
}

/**
 * Every frame from the owner's update: its own count goes on (not in stopped time)
 */
static UNUSED void ModTimer_UpdateCount(ModTimerCount* count) {
    if (!count->on || count->owned || ModBoss_TimeStopped()) {
        return;
    }
    if (count->countUp) {
        if (count->frames < count->seconds * MODTIMERCOUNT_FPS) {
            count->frames++;
        }
    } else if (count->frames > 0) {
        count->frames--;
    }
}

/**
 * Hundredths of a second left (a count-down's; a count-up's to its end), as ModTimer_Left. 0 once it's stopped
 */
static UNUSED s32 ModTimer_CountLeft(ModTimerCount* count, void* owner) {
    if (!count->on) {
        return 0;
    }
    if (count->owned) {
        return ModTimer_Left(owner);
    }
    return (count->countUp ? (count->seconds * MODTIMERCOUNT_FPS - count->frames) : count->frames) *
           (100 / MODTIMERCOUNT_FPS);
}

/**
 * Whether it ran out (a count-down at 0, a count-up at its end), as ModTimer_Done
 */
static UNUSED s32 ModTimer_CountDone(ModTimerCount* count, void* owner) {
    if (!count->on) {
        return false;
    }
    if (count->owned) {
        return ModTimer_Done(owner);
    }
    return count->countUp ? (count->frames >= count->seconds * MODTIMERCOUNT_FPS) : (count->frames <= 0);
}

/**
 * Time given (or, less than 0, taken off), as ModTimer_Add: a count-down's left a frame at least, a count-up's end
 * never before what it's counted. Nothing once it's done
 */
static UNUSED void ModTimer_CountAdd(ModTimerCount* count, void* owner, s32 seconds) {
    if (!count->on || ModTimer_CountDone(count, owner)) {
        return;
    }
    if (count->owned) {
        ModTimer_Add(owner, seconds);
    } else if (count->countUp) {
        count->seconds = CLAMP(count->seconds + seconds, count->frames / MODTIMERCOUNT_FPS + 1, MODTIMER_SECONDS_MAX);
    } else {
        count->frames = CLAMP(count->frames + seconds * MODTIMERCOUNT_FPS, 1, MODTIMER_SECONDS_MAX * MODTIMERCOUNT_FPS);
    }
}

/**
 * From the owner's Draw (never its update: a frozen actor's would vanish): its own count on the HUD, whole seconds
 * (left on a count-down, gone on a count-up) in `r`, `g`, `b`. Nothing while the HUD's timer is the owner's (the game
 * draws that) or once it's stopped
 */
static UNUSED void ModTimer_DrawCount(ModTimerCount* count, PlayState* play, u8 r, u8 g, u8 b) {
    s32 shown;

    if (!count->on || count->owned) {
        return;
    }
    shown = count->countUp ? (count->frames / MODTIMERCOUNT_FPS)
                           : ((count->frames + MODTIMERCOUNT_FPS - 1) / MODTIMERCOUNT_FPS);
    ModHud_Number(play, shown, (count->seconds >= 100) ? 3 : 2, count->x, count->y, r, g, b, 255);
}

/**
 * Off: the HUD's timer let go if it was the owner's (ModTimer_Stop), the kit's count stopped. Safe twice (Destroy)
 */
static UNUSED void ModTimer_StopCount(ModTimerCount* count, void* owner) {
    if (count->owned) {
        ModTimer_Stop(owner);
    }
    count->owned = false;
    count->on = false;
}

#endif
