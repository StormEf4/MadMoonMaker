/*
 * File: z_mod_boss_rules.c
 * Description: Mod - the boss kit's fight rules (see mod_boss_rules.h)
 *
 * What Link may use while a boss fight is on: the ability registry's line for each thing is the kit's rule, and the
 * fight's boss changes a few for its own fight. Everything Link uses asks here as it's used. Only the fight's
 * beginning and end (from its boss's update) change what's answered.
 */

#include "global.h"
#include "libc/string.h"
#include "mod_vehicle.h"
#include "mod_link.h"
#include "mod_boss.h"
#include "mod_ability.h"
#include "mod_item.h"
#include "mod_song.h"
#include "mod_body.h"
#include "mod_blade.h"

// The fight that's on (its type mod_boss_rules.h's). Not static: the rules kit (src/kit/mod_boss_rules.inc.c) changes
// its rules for a later phase (ModBossRules_Change)
ModBossRulesState gModBossRulesNow;

// A minigame that's on (ModGame, mod_game.h; its type mod_boss_rules.h's): all zero with none on. Not static: the
// claim kit (src/kit/mod_boss_claim.inc.c) begins and ends it
ModBossGameRules gModBossGame;

// The fight's claims (ModBoss_ClaimActor, its slot's type mod_boss_rules.h's). Not static: the play test reads its
// slots by name (tools/playtest/mm.py's boss_claims), and IDO keeps no static's name
ModBossClaim gModBossClaims[MODBOSS_CLAIMS_MAX];
// Slots in use (none: ModBoss_ActorFlags answers at once, as it's asked of every actor). Not static: the claim kit
// (src/kit/mod_boss_claim.inc.c) takes and gives them
u8 gModBossClaimCount;

// ---------------------------------------------------------------------------------------------------------------------
// The fight's rules

void ModBossRules_OnSceneStart(PlayState* play) {
    // The old scene's fights ended with their bosses, and their actors are gone (and its minigame with its actor)
    bzero(&gModBossRulesNow, sizeof(gModBossRulesNow));
    bzero(gModBossClaims, sizeof(gModBossClaims));
    gModBossClaimCount = 0;
    bzero(&gModBossGame, sizeof(gModBossGame));
}

void ModBossRules_OnBegin(ModBossRules* rules) {
    gModBossRulesNow.rules = *rules;
    if (gModBossRulesNow.rules.healBudget <= 0) {
        gModBossRulesNow.rules.healBudget = MODBOSS_HEAL_BUDGET;
    }
    if (gModBossRulesNow.rules.magicBudget <= 0) {
        gModBossRulesNow.rules.magicBudget = MODBOSS_MAGIC_BUDGET;
    }
    if (gModBossRulesNow.rules.psiHoldMax <= 0) {
        gModBossRulesNow.rules.psiHoldMax = MODBOSS_PSI_HOLD_MAX;
    }
    gModBossRulesNow.healLeft = gModBossRulesNow.rules.healBudget;
    gModBossRulesNow.magicLeft = gModBossRulesNow.rules.magicBudget;
}

void ModBossRules_OnEnd(void) {
    bzero(&gModBossRulesNow, sizeof(gModBossRulesNow));
    bzero(gModBossClaims, sizeof(gModBossClaims));
    gModBossClaimCount = 0;
}

// A rule set and changed (ModBossRules_Set, _Change) are the rules kit's, src/kit/mod_boss_rules.inc.c

// A minigame's beginning and end (ModBossRules_GameBegin, _GameEnd) are the claim kit's, src/kit/mod_boss_claim.inc.c

/**
 * Standing rules' rule for the line (`kind`, `id`), a minigame's or a body's: their own line if they have one, refused
 * if the line can do what they refuse (`refuse`, or their rules' own), else allowed; never the time stop
 */
static u8 ModBossRules_Standing(const ModBossRules* rules, u32 refuse, u8 kind, u8 id) {
    u32 flags;
    s32 i;

    for (i = 0; i < MODBOSS_RULES_MAX; i++) {
        const ModBossRule* rule = &rules->rule[i];

        if ((rule->inFight != MOD_FIGHT_DEFAULT) && (rule->kind == kind) && (rule->id == id)) {
            return rule->inFight;
        }
    }
    flags = ModAbility_Flags(kind, id);
    return ((flags & (refuse | rules->refuse)) && !(flags & MOD_CAN_STOP_TIME)) ? MOD_FIGHT_REFUSED : MOD_FIGHT_ALLOWED;
}

s32 ModBoss_GameFightOn(PlayState* play) {
    Actor* actor;

    for (actor = play->actorCtx.actorLists[ACTORCAT_BOSS].first; actor != NULL; actor = actor->next) {
        if ((actor->update != NULL) && ModActor_Has(actor, MOD_ACTOR_GAME_BOSS)) {
            return true;
        }
    }
    return false;
}

/**
 * The fight's rule for the line (`kind`, `id`): always allowed for a time stop; refused where the body Link is refuses
 * it (its standing rules, ModBody_Rules: on top of everything below); with no fight of the mod's on, a minigame's while
 * one is on, else in a fight of the game's own (ModBoss_GameFightOn) the line's own, where nothing's limited (no
 * budget: the game's bosses set none), and allowed with neither; the fight's boss's own rule if it has one; refused if
 * the line can do what the fight refuses (its rules' `refuse`); else the line's (allowed for a thing with no line)
 */
static u8 ModBossRules_Of(PlayState* play, u8 kind, u8 id) {
    const ModBossBodyRules* body = ModBody_Rules();
    const ModAbility* line;
    u32 flags;
    s32 i;

    if ((body != NULL) && (ModBossRules_Standing(&body->rules, body->refuse, kind, id) == MOD_FIGHT_REFUSED)) {
        return MOD_FIGHT_REFUSED;
    }
    if (!ModBoss_FightOn()) {
        if (gModBossGame.owner != NULL) {
            return ModBossRules_Standing(&gModBossGame.rules, gModBossGame.refuse, kind, id);
        }
        if (ModBoss_GameFightOn(play)) {
            line = ModAbility_Find(kind, id);
            return ((line != NULL) && (line->inFight == MOD_FIGHT_REFUSED)) ? MOD_FIGHT_REFUSED : MOD_FIGHT_ALLOWED;
        }
        return MOD_FIGHT_ALLOWED;
    }
    for (i = 0; i < MODBOSS_RULES_MAX; i++) {
        ModBossRule* rule = &gModBossRulesNow.rules.rule[i];

        if ((rule->inFight != MOD_FIGHT_DEFAULT) && (rule->kind == kind) && (rule->id == id)) {
            return rule->inFight;
        }
    }
    // What the fight refuses by what a line can do (its rules' `refuse`), never the time stop
    line = ModAbility_Find(kind, id);
    flags = (line != NULL) ? line->flags : 0;
    if ((flags & gModBossRulesNow.rules.refuse) && !(flags & MOD_CAN_STOP_TIME)) {
        return MOD_FIGHT_REFUSED;
    }
    return (line != NULL) ? line->inFight : MOD_FIGHT_ALLOWED;
}

/**
 * What a limited line draws on: the health budget for one that heals, the magic budget for one that restores magic
 * (one that does both, the health budget); NULL for one that does neither, which nothing limits
 */
static s16* ModBossRules_Budget(u8 kind, u8 id) {
    u32 flags = ModAbility_Flags(kind, id);

    if (flags & MOD_CAN_HEAL) {
        return &gModBossRulesNow.healLeft;
    }
    if (flags & MOD_CAN_RESTORE_MAGIC) {
        return &gModBossRulesNow.magicLeft;
    }
    return NULL;
}

s32 ModBoss_Allows(PlayState* play, u8 kind, u8 id) {
    s16* budget;

    switch (ModBossRules_Of(play, kind, id)) {
        case MOD_FIGHT_REFUSED:
            return false;

        case MOD_FIGHT_LIMITED:
            budget = ModBossRules_Budget(kind, id);
            return (budget == NULL) || (*budget > 0);

        default:
            return true;
    }
}

s32 ModBoss_TryUse(PlayState* play, u8 kind, u8 id) {
    if (!ModBoss_Allows(play, kind, id)) {
        Audio_PlaySfx(NA_SE_SY_ERROR);
        return false;
    }
    return true;
}

s32 ModBoss_Spend(PlayState* play, u8 kind, u8 id, s32 amount) {
    s16* budget;
    s32 given;

    switch (ModBossRules_Of(play, kind, id)) {
        case MOD_FIGHT_REFUSED:
            return 0;

        case MOD_FIGHT_LIMITED:
            budget = ModBossRules_Budget(kind, id);
            if (budget == NULL) {
                return amount;
            }
            given = CLAMP(amount, 0, *budget);
            *budget -= given;
            return given;

        default:
            return amount;
    }
}

s32 ModBoss_ItemBlocked(PlayState* play, u8 item) {
    Player* player = GET_PLAYER(play);
    u8 kind = MOD_ABILITY_ITEM;
    u8 id = item;

    if (!ModBoss_FightOn() && (gModBossGame.owner == NULL) && (ModBody_Rules() == NULL) && !ModBoss_GameFightOn(play)) {
        return false;
    }
    switch (item) {
        // A transformation mask is its form's line, and never greyed in that form (its button turns him back)
        case ITEM_MASK_FIERCE_DEITY:
            kind = MOD_ABILITY_FORM;
            id = PLAYER_FORM_FIERCE_DEITY;
            break;

        case ITEM_MASK_GORON:
            kind = MOD_ABILITY_FORM;
            id = PLAYER_FORM_GORON;
            break;

        case ITEM_MASK_ZORA:
            kind = MOD_ABILITY_FORM;
            id = PLAYER_FORM_ZORA;
            break;

        case ITEM_MASK_DEKU:
            kind = MOD_ABILITY_FORM;
            id = PLAYER_FORM_DEKU;
            break;

        default:
            if ((item >= ITEM_MASK_TRUTH) && (item <= ITEM_MASK_GIANT)) {
                // A mask worn as itself is its mask's line (in PlayerMask's order), and never greyed while he wears
                // it (its button takes it off)
                kind = MOD_ABILITY_MASK;
                id = PLAYER_MASK_TRUTH + (item - ITEM_MASK_TRUTH);
                if (player->currentMask == id) {
                    return false;
                }
            } else if (ModItem_IsOn(item)) {
                // On: its button turns it off
                return false;
            } else if (ModBlade_IsBlade(item)) {
                // A blade on a C button (the Great Fairy's Sword) is a blade in his hands
                kind = MOD_ABILITY_POWER;
                id = MOD_POWER_BLADE;
            }
            break;
    }
    if ((kind == MOD_ABILITY_FORM) && (player->transformation == id)) {
        return false;
    }
    return !ModBoss_Allows(play, kind, id);
}

// ---------------------------------------------------------------------------------------------------------------------
// The fight's own actors

// Claiming and letting go (ModBoss_ClaimActor, _ReleaseActor) are the claim kit's, src/kit/mod_boss_claim.inc.c: what
// stays here is the claims' state and what reads it

u32 ModBoss_ActorFlags(Actor* actor) {
    s32 i;

    if (gModBossClaimCount == 0) {
        return 0;
    }
    // A live actor (the caller has it): its pointer and its id
    for (i = 0; i < MODBOSS_CLAIMS_MAX; i++) {
        if ((gModBossClaims[i].actor == actor) && (gModBossClaims[i].id == actor->id)) {
            return gModBossClaims[i].traits;
        }
    }
    return 0;
}

// ---------------------------------------------------------------------------------------------------------------------
// Telekinesis and the fight's boss

s32 ModBoss_PsiMayHold(PlayState* play, Actor* actor, s32 heldFrames) {
    if (ModBoss_IsFightBoss(actor)) {
        return ModBoss_Allows(play, MOD_ABILITY_POWER, MOD_POWER_PSI_LIFT_BOSS) &&
               (heldFrames < gModBossRulesNow.rules.psiHoldMax);
    }
    return !ModActor_Has(actor, MOD_ACTOR_NO_LIFT);
}

// A boss kept placed after a frame it didn't update (ModBoss_KeepPlaced) and Link leaving the fight (ModBoss_PlayerLeft)
// are the rules kit's, src/kit/mod_boss_rules.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Cutscenes mid-fight

s32 ModBoss_CanStartBossCutscene(PlayState* play, Actor* boss) {
    return ModBoss_CanStartCutscene(play) && !ModBoss_FightOnBesides(boss->id);
}

s32 ModEvent_CanStartCutscene(PlayState* play) {
    return ModBoss_CanStartCutscene(play) && !ModBoss_FightOn();
}

s32 ModEvent_CanStartFightCutscene(PlayState* play) {
    return (ModBoss_FightOn() || ModBoss_GameFightOn(play)) && ModBoss_CanStartCutscene(play);
}

// ---------------------------------------------------------------------------------------------------------------------
// Whom to aim at: ModTarget_Init, _Update and _BreakDecoy are the target kit's, src/kit/mod_boss_target.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Its body

void ModHurt_SetBody(Actor* boss, s16 radius, s16 height, s16 yShift) {
    boss->colChkInfo.cylRadius = radius;
    boss->colChkInfo.cylHeight = height;
    boss->colChkInfo.cylYShift = yShift;
}

// ---------------------------------------------------------------------------------------------------------------------
// The kit's row

void ModBossRules_UpdateWorld(PlayState* play, Player* player) {
    if (!ModBoss_FightOn() && (gModBossGame.owner == NULL) && (ModBody_Rules() == NULL)) {
        return;
    }
    // What the fight (or a minigame, or the body Link is) refuses that's on, which nothing asked as it came on (it was on before it began)
    // A vehicle the rules refuse (its line's, the vehicle kit's: mod_vehicle.h): he's put out of it
    if (ModLink_Seated(player) && (ModVehicle_Line(player) != NULL) &&
        !ModBoss_Allows(play, ModVehicle_Line(player)->kind, ModVehicle_Line(player)->id)) {
        ModBoss_FreePlayer(play, MOD_BOSS_FREE_VEHICLE);
    }
}
