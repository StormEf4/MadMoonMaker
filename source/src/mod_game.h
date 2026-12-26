#ifndef MOD_GAME_H
#define MOD_GAME_H

#include "mod_event.h"
#include "mod_timer.h"
#include "mod_quest.h"
#include "mod_hud.h"
#include "mod_item.h"

/**
 * Mod: minigames. A minigame is an actor of the mod's (tools/kit.py new-actor En_<Name> --kind minigame: a person who
 * starts one when Link talks to it) running a ModGame: what's refused while it's on, its timer on the HUD (ModTimer,
 * mod_timer.h), its score, how it ends (the time up, its goal, Link leaving its area), its reward by score, and its best
 * score kept in the save, in its line of mod_games.def (append only: its place is the save's slot).
 *
 * Its code is an overlay kit, src/kit/mod_game.inc.c: static functions the minigame's actor includes (#include
 * "kit/mod_game.inc.c"), so they're in its overlay and in RAM only while it lives, not in the code segment every scene
 * pays for. What has to be the code segment's is: its rules, asked as a fight's are (ModBossRules_GameBegin,
 * mod_boss_rules.h: every use of an ability already asks ModBoss_Allows, ModBoss_TryUse or ModBoss_Spend), the timer
 * (ModTimer) and the score's digits (ModHud_Number, mod_hud.h).
 *
 * - ModGame_Begin(game, play, actor): on, with the ModGame's settings (fill them first): its timer started, its rules
 *   in force, the songs refused if it says so. False, with nothing begun, during a boss fight, while another minigame
 *   is on, or while the HUD's timer is someone else's (one of the game's own minigames). From its update.
 * - ModGame_Update(game, play, actor): every frame from its update while it's on: it ends the game when its timer runs
 *   out (MODGAME_TIME_UP), when Link leaves its area (MODGAME_LEFT) and when a boss fight begins (MODGAME_QUIT); its
 *   answer is how it ended this frame, or MODGAME_NOT_OVER. `time` follows the timer.
 * - ModGame_Score(game, points): points added to its score (taken off for a negative).
 * - ModGame_End(game, play, actor, end): over (the actor's own ends: MODGAME_GOAL, or MODGAME_QUIT; in Destroy too, a
 *   no-op unless it's on): the timer off, the rules lifted, the songs given back. At the goal or the time up its score
 *   counts: the best kept if it's better (`newBest`), and the reward its score reached chosen (`reward`). Leaving its
 *   area or quitting forfeits them.
 * - ModGame_Reward(game, play, actor): every frame from its update once it's over, until it's true: the reward given
 *   (a get-item held up needs Link free, and the actor alive until he has it). True at once with none.
 * - ModGame_Draw(game, play): from its Draw while it's on: its score under the timer (MODGAME_SHOW_SCORE).
 * - ModGame_Best(line): the best kept for a line of mod_games.def (0: none yet).
 *
 * A person starting one from a conversation: today the actor's own talk (the template's: its offer's box, and the game
 * begins as it closes); with ModTalk (6.3), a line of its table hands the actor an event, and its step begins the game.
 *
 * A time stop wins: everything here runs from the minigame's update, frozen with it, and its timer is held
 * still on the HUD while time is stopped (ModTimer). What it refuses is asked from Link's side, as a fight's rules are,
 * and a time stop is never refused.
 */

// Which score is a line's best (its line's `best`)
#define MODGAME_BEST_NONE 0 // None kept
#define MODGAME_BEST_HIGH 1 // The most points
#define MODGAME_BEST_LOW 2  // The least (a time): 0 never counts

// The minigames' names, MOD_GAME_*, from their lines
typedef enum ModGameId {
#define MOD_GAME(game, best) game,
#include "mod_games.def"
#undef MOD_GAME
    MOD_GAME_COUNT
} ModGameId;

// Lines: the save keeps a best score for each (modSave.gameBest); the last is kept for the trial build's (tools/kit.py
// trial), so the mod has one fewer
#define MOD_GAME_MAX 4

// Its settings (ModGame.flags)
#define MODGAME_COUNT_UP (1 << 0)   // Its timer counts up from 0 to `seconds` (its time up there); else down from them
#define MODGAME_NO_SONGS (1 << 1)   // The Song of Time, Double Time, Inverted Time and Soaring refused, with the game's
                                    // own text (the scene's song restrictions), while it's on
#define MODGAME_AREA (1 << 2)       // Link must stay inside `area` (a CIRCLE, BOX or ROOM trigger): out of it, it ends
#define MODGAME_SHOW_SCORE (1 << 3) // Its score on the HUD, under the timer, at MODGAME_SCORE_X
#define MODGAME_SCORE_X 42          // (The score's left and top on the screen, under one row of hearts or two:
#define MODGAME_SCORE_Y 64          // the play test reads them)
#define MODGAME_SCORE_Y_LOW 72

// How it ended (ModGame_Update's answer and ModGame.end)
typedef enum ModGameEnd {
    /* 0 */ MODGAME_NOT_OVER,
    /* 1 */ MODGAME_TIME_UP, // Its timer ran out: its score counts
    /* 2 */ MODGAME_GOAL,    // The actor's goal, reached: its score counts
    /* 3 */ MODGAME_LEFT,    // Link left its area: forfeited
    /* 4 */ MODGAME_QUIT     // Anything else (a boss fight began, the actor went): forfeited
} ModGameEnd;

// Where it is (ModGame.state)
#define MODGAME_STATE_OFF 0
#define MODGAME_STATE_ON 1
#define MODGAME_STATE_OVER 2

// What a reward is (ModGameReward.kind)
#define MODGAME_REWARD_ITEM 0     // A get-item of the game's (GI_*), held up with its fanfare (ModReward_Offer)
#define MODGAME_REWARD_MOD_ITEM 1 // One of the mod's items (ITEM_MOD_*, ModItem_Give; held up by the give kit when
                                  // the actor has one: ModGame.give, src/mod_give.h)
#define MODGAME_REWARD_RUPEES 2   // Rupees, counted out on the HUD

// A reward by score: the first of its list whose score its score reaches is given (the list best first)
typedef struct ModGameReward {
    s32 score;     // Reached at this score or more (a MODGAME_BEST_LOW line's: at this or less, and more than 0)
    u8 kind;       // MODGAME_REWARD_*
    s16 what;      // GI_*, ITEM_MOD_* or rupees
    ModFlag* once; // Only while this flag isn't set, and then it's set (a heart piece the first time); NULL: every time
} ModGameReward;

typedef struct ModGame {
    // Its settings, filled in before ModGame_Begin
    u8 line;                      // Its line of mod_games.def (MOD_GAME_*)
    u8 flags;                     // MODGAME_*
    s16 seconds;                  // Its timer's (ModTimer_Start, at most MODTIMER_SECONDS_MAX); 0: no timer
    u32 refuse;                   // Refused while it's on: every ability registry line with one of these (MOD_CAN_*,
                                  // MOD_IS_*, MOD_HOLDS_LINK)
    ModBossRules rules;           // And lines of its own (ModBossRules_Set: MOD_FIGHT_REFUSED or _ALLOWED)
    ModTrigger area;              // MODGAME_AREA: where Link must stay (ModTrigger_Circle, _Box, _Set ROOM)
    const ModGameReward* rewards; // Its rewards, best first (NULL: none)
    u8 rewardCount;
    // Its run (the kit's)
    u8 state;        // MODGAME_STATE_*
    u8 end;          // ModGameEnd
    u8 newBest;      // Its score is the new best kept
    s8 reward;       // The reward its score reached, until it's given (-1: none)
    u8 songsRaised;  // MODGAME_NO_SONGS: the song restrictions it raised (bits), given back at the end
    s32 score;
    s32 time;        // Hundredths of a second its timer has counted (all of it once it ran out)
    struct ModGive* give; // The actor's hold-up for a mod item it gives (src/mod_give.h; the kit included first), set
                          // after ModGame_Init's settings; NULL: given at once
} ModGame;

#endif
