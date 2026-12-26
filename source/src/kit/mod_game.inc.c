/*
 * File: mod_game.inc.c
 * Description: Mod - minigames, the overlay kit (see mod_game.h)
 *
 * Included by the actor that runs a minigame (#include "kit/mod_game.inc.c", after its own includes): every function
 * here is static, so it's that overlay's own copy (two overlays never define one symbol: every overlay is linked into
 * the same ELF), in RAM only while the actor lives. What the whole game needs is the code segment's: the rules' state
 * (begun and ended by ModBossRules_GameBegin and _GameEnd, the claim kit's: src/kit/mod_boss_claim.inc.c, included
 * here with ModReward_Offer), the timer (ModTimer), the score's digits (ModHud_Number) and the rewards' givers.
 */

#include "global.h"
#include "attributes.h"
#include "libc/assert.h"
#include "mod_game.h"
#include "kit/mod_boss_claim.inc.c"
// Its timer (the timer kit: ModTimer)
#include "kit/mod_timer.inc.c"
// Its triggers (the trigger kit: ModTrigger)
#include "kit/mod_boss_trigger.inc.c"

// Each line's best (MODGAME_BEST_*), from mod_games.def: a slot for each of the save's (the rest none)
static const u8 sModGameBest[MOD_GAME_MAX + 1] = {
#define MOD_GAME(game, best) best,
#include "mod_games.def"
#undef MOD_GAME
    MODGAME_BEST_NONE, // (The end: C89 wants a table to have something in it)
};

// The save keeps a best score for each line, and a line's slot is its place masked (MOD_GAME_MAX a power of two)
static_assert(MOD_GAME_COUNT <= MOD_GAME_MAX, "mod_games.def has more lines than modSave.gameBest has slots");
static_assert(ARRAY_COUNT(gSaveContext.save.saveInfo.modSave.gameBest) == MOD_GAME_MAX,
              "modSave.gameBest has a slot for each of MOD_GAME_MAX lines");
static_assert((MOD_GAME_MAX & (MOD_GAME_MAX - 1)) == 0, "MOD_GAME_MAX is a power of two");
#define MODGAME_SLOT(line) ((line) & (MOD_GAME_MAX - 1))

// The song restrictions MODGAME_NO_SONGS raises, as a boss fight's NO_SONGS does: any non-zero value refuses the song
// with the game's own text (z_message.c)
static u8* ModGame_Song(PlayState* play, s32 i) {
    switch (i) {
        case 0:
            return &play->interfaceCtx.restrictions.songOfTime;
        case 1:
            return &play->interfaceCtx.restrictions.songOfDoubleTime;
        case 2:
            return &play->interfaceCtx.restrictions.invSongOfTime;
        default:
            return &play->interfaceCtx.restrictions.songOfSoaring;
    }
}

/**
 * The best kept for the line `line` of mod_games.def: 0 none yet
 */
UNUSED static s32 ModGame_Best(s32 line) {
    if ((line < 0) || (line >= MOD_GAME_MAX)) {
        return 0;
    }
    return gSaveContext.save.saveInfo.modSave.gameBest[line];
}

/**
 * On: its timer started, its rules in force (asked as a fight's are), the songs refused if it says so. False, with
 * nothing begun, during a boss fight, while another minigame is on, or while the HUD's timer is someone else's
 */
UNUSED static s32 ModGame_Begin(ModGame* game, PlayState* play, Actor* actor) {
    u8* restriction;
    s32 i;

    if (game->state == MODGAME_STATE_ON) {
        return true;
    }
    if (ModBoss_FightOn() || !ModBossRules_GameBegin(play, actor, &game->rules, game->refuse)) {
        return false;
    }
    if ((game->seconds > 0) && !ModTimer_Start(actor, game->seconds, game->flags & MODGAME_COUNT_UP)) {
        ModBossRules_GameEnd(actor);
        return false;
    }
    game->songsRaised = 0;
    if (game->flags & MODGAME_NO_SONGS) {
        // Only those the scene doesn't refuse already: those are left as they are at the end
        for (i = 0; i < 4; i++) {
            restriction = ModGame_Song(play, i);
            if (*restriction == 0) {
                *restriction = 1;
                game->songsRaised |= 1 << i;
            }
        }
    }
    game->state = MODGAME_STATE_ON;
    game->end = MODGAME_NOT_OVER;
    game->newBest = false;
    game->reward = -1;
    game->score = 0;
    game->time = 0;
    return true;
}

UNUSED static void ModGame_Score(ModGame* game, s32 points) {
    if (game->state == MODGAME_STATE_ON) {
        game->score = CLAMP(game->score + points, 0, 0xFFFF);
    }
}

/**
 * Over: the timer off, the rules lifted, the songs given back. At its goal or its time's end its score counts: the
 * best kept if it's better, and the reward it reached chosen (only once its `once` flag would let it be given)
 */
UNUSED static void ModGame_End(ModGame* game, PlayState* play, Actor* actor, s32 end) {
    const ModGameReward* row;
    s32 low;
    s32 best;
    s32 i;

    if (game->state != MODGAME_STATE_ON) {
        return;
    }
    if (game->seconds > 0) {
        game->time = ModTimer_Elapsed(actor);
        ModTimer_Stop(actor);
    }
    ModBossRules_GameEnd(actor);
    for (i = 0; i < 4; i++) {
        if (game->songsRaised & (1 << i)) {
            *ModGame_Song(play, i) = 0;
        }
    }
    game->songsRaised = 0;
    game->state = MODGAME_STATE_OVER;
    game->end = end;
    if ((end != MODGAME_GOAL) && (end != MODGAME_TIME_UP)) {
        return;
    }
    low = (sModGameBest[MODGAME_SLOT(game->line)] == MODGAME_BEST_LOW);
    if (sModGameBest[MODGAME_SLOT(game->line)] != MODGAME_BEST_NONE) {
        best = ModGame_Best(MODGAME_SLOT(game->line));
        if (low ? ((game->score > 0) && ((best == 0) || (game->score < best))) : (game->score > best)) {
            gSaveContext.save.saveInfo.modSave.gameBest[MODGAME_SLOT(game->line)] = CLAMP(game->score, 0, 0xFFFF);
            game->newBest = true;
        }
    }
    for (i = 0; i < game->rewardCount; i++) {
        row = &game->rewards[i];
        if ((low ? ((game->score > 0) && (game->score <= row->score)) : (game->score >= row->score)) &&
            ((row->once == NULL) || !ModFlag_Get(play, row->once))) {
            game->reward = i;
            break;
        }
    }
}

/**
 * Every frame from its update while it's on: ends it at its timer's end, when Link leaves its area, and when a boss
 * fight begins. How it ended this frame, or MODGAME_NOT_OVER
 */
UNUSED static s32 ModGame_Update(ModGame* game, PlayState* play, Actor* actor) {
    s32 end = MODGAME_NOT_OVER;

    if (game->state != MODGAME_STATE_ON) {
        return MODGAME_NOT_OVER;
    }
    if (game->seconds > 0) {
        game->time = ModTimer_Elapsed(actor);
    }
    if ((game->seconds > 0) && ModTimer_Done(actor)) {
        end = MODGAME_TIME_UP;
    } else if (game->flags & MODGAME_AREA) {
        // Inside it this frame (asked afresh each frame: a trigger fires once)
        ModTrigger_Reset(&game->area);
        if (!ModTrigger_Update(&game->area, play)) {
            end = MODGAME_LEFT;
        }
    }
    if ((end == MODGAME_NOT_OVER) && ModBoss_FightOn()) {
        // A boss came: the fight's rules are the ones asked, and the minigame gives way
        end = MODGAME_QUIT;
    }
    if (end != MODGAME_NOT_OVER) {
        ModGame_End(game, play, actor, end);
    }
    return end;
}

/**
 * Every frame from its update once it's over, until it's true: the reward its score reached, given (a get-item held up
 * needs Link free and the actor alive until he has it). True at once with none
 */
UNUSED static s32 ModGame_Reward(ModGame* game, PlayState* play, Actor* actor) {
    const ModGameReward* row;

    if ((game->reward < 0) || (game->rewards == NULL)) {
        return true;
    }
    row = &game->rewards[game->reward];
    switch (row->kind) {
        case MODGAME_REWARD_ITEM:
            if (!ModReward_Offer(play, actor, row->what)) {
                return false;
            }
            break;

        case MODGAME_REWARD_MOD_ITEM:
#ifdef MODGIVE_KIT
            if (game->give != NULL) {
                // Held up (src/mod_give.h): begun once, then until Link's let go (given at once where he can't be)
                if (game->give->stage == MODGIVE_STAGE_NONE) {
                    if (ModGive_Begin(game->give, play, actor, row->what, 0)) {
                        return false;
                    }
                } else if (!ModGive_Update(game->give, play, actor)) {
                    return false;
                }
                break;
            }
#endif
            ModItem_Give(play, row->what);
            break;

        default:
            Rupees_ChangeBy(row->what);
            break;
    }
    if (row->once != NULL) {
        ModFlag_Set(play, row->once);
    }
    game->reward = -1;
    return true;
}

/**
 * From its Draw while it's on: its score under the timer, in the game's counter digits (MODGAME_SHOW_SCORE)
 */
UNUSED static void ModGame_Draw(ModGame* game, PlayState* play) {
    s16 y;

    if ((game->state != MODGAME_STATE_ON) || !(game->flags & MODGAME_SHOW_SCORE)) {
        return;
    }
    // Under the game's timer, which sits under the hearts (one row of them or two)
    y = (gSaveContext.save.saveInfo.playerData.healthCapacity > 0xA0) ? MODGAME_SCORE_Y_LOW : MODGAME_SCORE_Y;
    ModHud_Number(play, game->score, 3, MODGAME_SCORE_X, y, 255, 255, 255, 255);
}
