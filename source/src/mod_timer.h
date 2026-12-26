#ifndef MOD_TIMER_H
#define MOD_TIMER_H

#include "ultra64.h"

struct PlayState;
struct Player;

/**
 * Mod: the HUD's timer, owned (z_mod_timer.c), and the day's clock held (ModClock, below). The game's own minigame
 * timer (TIMER_ID_MINIGAME_2, drawn and counted by the interface: the clock and its digits under the hearts, red and
 * beeping in its last ten seconds), lent to one owner at a time: a minigame of the mod's (ModGame, mod_game.h), or
 * anything that counts down or up where Link can see it.
 *
 * - ModTimer_Start(owner, seconds, countUp): `owner` (its actor, or a static of its module) has the timer: counting
 *   down from `seconds` (at least 1), or with countUp from 0 up to `seconds` (0: up to the most the HUD shows), at
 *   most MODTIMER_SECONDS_MAX (5:59.99) either way. False, with nothing
 *   changed, while another owner has it, or while the game's own minigame timer is running (one of its minigames: the
 *   HUD has room for one). The owner starting it again starts it afresh.
 * - ModTimer_Stop(owner): off the HUD, if it's the owner's (safe to call when it isn't: from Destroy, say).
 * - ModTimer_Left(owner) and ModTimer_Elapsed(owner): hundredths of a second, as the HUD showed it last: what's left
 *   (a count-down's; a count-up's to its end) and what's gone. 0 for anyone but the owner.
 * - ModTimer_Done(owner): it ran out (a count-down at 0, a count-up at its end). It stays the owner's until it's
 *   stopped or started again; a count-up is held at its end on the HUD.
 * - ModTimer_Add(owner, seconds): time given (or, less than 0, taken off) as it counts: what a count-down has left (a
 *   hundredth at least, 5:59.99 at most), or where a count-up ends. Nothing once it's done, or for anyone but the owner.
 * - When the timer may be someone else's and the owner counts all the same (a colossus's steam): the count kit,
 *   ModTimerCount (the overlay kit src/kit/mod_timer.inc.c, its owner's C file including it): ModTimer_StartOrCount
 *   takes the HUD's timer if it's free, else runs a count of its own (frames, from the owner's update, held still in
 *   stopped time) that ModTimer_DrawCount puts on the HUD as a number (ModHud_Number) from the owner's
 *   Draw; _CountLeft, _CountDone, _CountAdd and _StopCount ask and change whichever it is. Never a count of the
 *   owner's own beside the timer.
 *
 * The game's timers count real time (osGetTime), not frames, so on their own they would go on through the companion's
 * time stop (z_parameter.c, Interface_DrawTimers). A time stop wins: the row's frameInput holds the owned timer still
 * on the HUD while time is stopped (the game's own stopped state, TIMER_STATE_7, which still shows it) and gives the
 * stopped time back to it after (timerPausedOsTimes), so it counts on from where it stood. The game's own pauses (a
 * text box, the pause menu, a cutscene, a scene change) hold it as they hold the game's timers.
 *
 * It ends with the scene (a scene change, a void-out: the next scene starts with no timer) and with a game over.
 */

// The most seconds it counts from or to: 5:59.99. The HUD's first digit counts whole 6-minute blocks, not tens of
// minutes (z_parameter.c, Interface_GetTimerDigits: the game's own timers never start above 5 minutes), so from 6:00 it
// would show the wrong time (6:00 as 10:00), and from an hour on glyphs that aren't digits
#define MODTIMER_SECONDS_MAX 359

// ModTimer_Start, _Stop, _Left, _Elapsed, _Done and _Add are the timer kit's, the overlay kit src/kit/mod_timer.inc.c (an
// owner's C file includes it; the minigame kit does), compiled into the owner. What they work on stays the code
// segment's (z_mod_timer.c): the game's timer the mod's is (one of its two minigame timers: only the first timer that's
// on is drawn and counted, Interface_DrawTimers, and the mail's, the minigames' first and the moon's crash come before
// it), its owner and count, and the timer turned off and no one's
#define MODTIMER_ID TIMER_ID_MINIGAME_2
typedef struct ModTimerState {
    void* owner;     // Whose it is: NULL when it's no one's
    s16 seconds;     // A count-down's start, a count-up's end
    u8 countUp;
    u8 done;         // It ran out (ModTimer_Done)
    u8 frozen;       // A time stop holds it (TIMER_STATE_7) since frozenAt
    OSTime frozenAt;
    s32 added;       // Hundredths ModTimer_Add gave a count-down (taken off: less than 0), so what's gone stays right
} ModTimerState;
extern ModTimerState gModTimer;
void ModTimer_Off(void);

// The count kit's (src/kit/mod_timer.inc.c): the HUD's timer if it was free, else a count of the kit's own
typedef struct ModTimerCount {
    s32 frames;   // Its own count: frames left (a count-down's) or gone (a count-up's), 20 a second
    s16 seconds;  // A count-down's start, a count-up's end
    s16 x;        // Where its number goes on the HUD (ModHud_Number) while it's its own
    s16 y;
    u8 owned;     // The HUD's timer is the owner's (ModTimer_*), not the kit's own count
    u8 countUp;
    u8 on;
} ModTimerCount;

// ---------------------------------------------------------------------------------------------------------------------
// The day's clock, held (ModClock: z_mod_timer.c)
//
// The game's clock has one switch and no owner (Environment_StopTime / _StartTime): a feature that stopped it and
// started it again by itself started a clock someone else had stopped, and two that each kept their own "was it
// stopped" copy had to poke each other's. So the mod's holds go through here: the clock is stopped while any owner
// holds it, and runs again only when the last one lets go, and only if it was running before the first hold (a clock
// the game had stopped, a vanilla cutscene's, stays stopped). Each owner is a bit, MODCLOCK_BY_*: a new owner takes
// the next.
//
// - ModClock_Hold(by): `by` holds the clock (again: no change). Called again every frame it's wanted, it stops the
//   clock once more where one of the game's actors started it in the meantime (the swamp tour's boat, the Spirit
//   House's owner, Kafei and the Skull Kid start it when they're done with it);
// - ModClock_Release(by): `by` lets go (safe when it doesn't hold it: from Destroy);
// - ModClock_Held(): whether anyone holds it;
// - ModClock_Run(): the clock moves on this frame as the game moves it, where the game holds it still on its own (the
//   telescope's text box, whose clock the Skull Kid keeps going from his update in the game: the mod's stand-in where a
//   place line left him out). Once a frame at most.
//
// A new scene's clock runs (Environment_Init), so the holds are forgotten with the scene: each owner's own scene start
// forgets its own, as a time stop and a fight end with theirs.
#define MODCLOCK_BY_WORLD (1 << 0) // A time stop (a time stop)
#define MODCLOCK_BY_FIGHT (1 << 1) // A boss fight's MODBOSSFIGHT_HOLD_CLOCK
#define MODCLOCK_BY_GATHER (1 << 2)   // The gathering's fall (its beam)

void ModClock_Hold(u32 by);
void ModClock_Release(u32 by);
// ModClock_Held(): the timer kit's, src/kit/mod_timer.inc.c, on who holds the clock (MODCLOCK_BY_*)
extern u8 gModClockHeld;
void ModClock_Run(void);

// A day of the cycle's clock, in its minutes
#define MODCLOCK_DAY_MINUTES (24 * 60)
// Minutes since 6:00 of the first day (0 to 3 days and on, the fourth day's dawn too): the cycle's own clock, never
// wrapping at midnight. What lasts a day or more counts with it (a march across the days, say)
s32 ModClock_CycleMinutes(void);

// The dispatcher's row: no timer carried into a new scene or past a game over; a time stop's stop held off it
void ModTimer_OnSceneStart(struct PlayState* play);
void ModTimer_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModTimer_OnDied(struct PlayState* play);

#endif
