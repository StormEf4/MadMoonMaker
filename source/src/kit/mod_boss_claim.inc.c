/*
 * File: mod_boss_claim.inc.c
 * Description: Mod - the boss kit's overlay kit for a fight's claims, a minigame's rules and a get-item offered
 *
 * ModBoss_ClaimActor and _ReleaseActor (a fight's own actors, mod_boss_rules.h), ModBossRules_GameBegin and _GameEnd (a
 * minigame's rules, mod_boss_rules.h, ModGame) and ModReward_Offer (a get-item held up from the boss or the minigame's
 * actor, mod_boss_room.h), compiled into the actor that uses them: the overlay-kit rule (CLAUDE.md, "Code and memory"),
 * so they cost the code segment nothing. The room kit (src/kit/mod_boss_room.inc.c) and the minigame kit
 * (src/kit/mod_game.inc.c) include it, and so does a boss that claims its own adds (tools/templates/boss.c.in).
 * UNUSED: what an actor doesn't call costs it little (IDO keeps an 8-byte stub of a static function nothing calls).
 *
 * Their state stays the code segment's (z_mod_boss_rules.c), where the rules read it and a fight's end and a scene's
 * start forget it: the claims (gModBossClaims, gModBossClaimCount) and the minigame that's on (gModBossGame). The
 * companion's time stop wins: each is called from its actor's own update, frozen with it.
 */

#ifndef MOD_BOSS_CLAIM_INC_C
#define MOD_BOSS_CLAIM_INC_C

#include "global.h"
#include "attributes.h"
#include "libc/string.h"
#include "mod_boss.h"
#include "mod_actor.h"
#include "mod_link.h"

// ---------------------------------------------------------------------------------------------------------------------
// A fight's own actors

static UNUSED void ModBoss_ReleaseActor(Actor* actor) {
    s32 i;

    // By its pointer alone: it may be gone
    for (i = 0; i < MODBOSS_CLAIMS_MAX; i++) {
        if ((actor != NULL) && (gModBossClaims[i].actor == actor)) {
            bzero(&gModBossClaims[i], sizeof(gModBossClaims[i]));
            gModBossClaimCount--;
        }
    }
}

static UNUSED void ModBoss_ClaimActor(PlayState* play, Actor* actor, u32 traits) {
    ModBossClaim* slot = NULL;
    s32 i;

    if ((actor == NULL) || (actor->update == NULL)) {
        return;
    }
    // Claims on actors that are gone go first (a boss needn't release each one)
    for (i = 0; i < MODBOSS_CLAIMS_MAX; i++) {
        if ((gModBossClaims[i].actor != NULL) &&
            !ModActor_Alive(play, gModBossClaims[i].actor, gModBossClaims[i].id)) {
            ModBoss_ReleaseActor(gModBossClaims[i].actor);
        }
    }
    for (i = 0; i < MODBOSS_CLAIMS_MAX; i++) {
        if ((gModBossClaims[i].actor == actor) && (gModBossClaims[i].id == actor->id)) {
            slot = &gModBossClaims[i];
            break;
        }
        if ((gModBossClaims[i].actor == NULL) && (slot == NULL)) {
            slot = &gModBossClaims[i];
        }
    }
    if (slot == NULL) {
        return;
    }
    if (slot->actor == NULL) {
        slot->actor = actor;
        slot->id = actor->id;
        slot->traits = 0;
        gModBossClaimCount++;
    }
    slot->traits |= traits;
    // The fight's own now: a feature that had taken it over (the gathering, telekinesis) lets go of it (the owned
    // hold's, mod_actor.h: its scale and tilt given back)
    ModActor_Release(play, actor);
}

// ---------------------------------------------------------------------------------------------------------------------
// A minigame's rules

static UNUSED s32 ModBossRules_GameBegin(PlayState* play, Actor* owner, ModBossRules* rules, u32 refuse) {
    // One at a time: another's, unless its actor is gone
    if ((gModBossGame.owner != NULL) && (gModBossGame.owner != owner) && ModActor_Alive(play, gModBossGame.owner, gModBossGame.ownerId)) {
        return false;
    }
    gModBossGame.owner = owner;
    gModBossGame.ownerId = owner->id;
    gModBossGame.refuse = refuse;
    gModBossGame.rules = *rules;
    return true;
}

static UNUSED void ModBossRules_GameEnd(Actor* owner) {
    if ((owner != NULL) && (gModBossGame.owner == owner)) {
        bzero(&gModBossGame, sizeof(gModBossGame));
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// A get-item offered

static UNUSED s32 ModReward_Offer(PlayState* play, Actor* boss, s32 getItemId) {
    if (Actor_HasParent(boss, play)) {
        // He has it (Player made the boss its giver's parent, which a time stop would then leave unfrozen)
        boss->parent = NULL;
        return true;
    }
    if (ModLink_CanAct(play, MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT | MOD_LINK_NOT_EPONA | MOD_LINK_NOT_DRIVING)) {
        Actor_OfferGetItemFar(boss, play, getItemId);
    }
    return false;
}

#endif
