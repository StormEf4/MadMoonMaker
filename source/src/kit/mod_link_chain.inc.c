/*
 * File: mod_link_chain.inc.c
 * Description: Mod - the enemy chain, an overlay kit (see src/mod_link_chain.h)
 *
 * Which enemies in Link's room a move that strikes one after another may take, and where he'd stand beside the next:
 * ModLinkChain_Begin, _Takes and _Any always; with MODLINK_CHAIN_RAYS #defined before the include, _Reaches and _Any's
 * ray test (which bring the dash kit's checks); with MODLINK_CHAIN_NEXT, _Next as well (and the dash kit's blink,
 * ModLinkDash_Try, which carries him there). Compiled into each actor that uses it, its C file including mod_boss.h,
 * then this file (#include "kit/mod_link_chain.inc.c"). Static, so two overlays that include it never define one
 * symbol; UNUSED, so an actor that calls only some of them gets no warning for the rest. IDO keeps every static
 * compiled in, called or not, so what a file doesn't ask for is never compiled: a chain's readiness (an actor loaded
 * whenever its blade is drawn) may have the rays but not the blink, and the chain itself (an actor loaded only while a
 * chain runs) everything.
 *
 * All of it is called from its actor's own update, so frozen with it in stopped time.
 */

#ifndef MOD_LINK_CHAIN_INC_C
#define MOD_LINK_CHAIN_INC_C

#include "mod_link_chain.h"
#include "mod_boss.h"
#include "mod_actor.h"

#ifdef MODLINK_CHAIN_NEXT
#ifndef MODLINK_CHAIN_RAYS
#define MODLINK_CHAIN_RAYS
#endif
#endif

#ifdef MODLINK_CHAIN_RAYS
#ifndef MODLINK_CHAIN_NEXT
// The dash kit's checks only: its blink is the chain's own overlay's
#define MODLINK_DASH_CHECKS_ONLY
#endif
#include "kit/mod_link_dash.inc.c"
#endif

// Never a link: a boss (the game's, a beaten one's remains, one of a boss's weight) or what a time stop can't hold
#define MODLINK_CHAIN_NEVER (MOD_ACTOR_GAME_BOSS | MOD_ACTOR_BOSS_REMAINS | MOD_ACTOR_BOSS_SIZED | MOD_ACTOR_TIME_STOP_EXEMPT)

/**
 * A chain begun where Link stands: nothing struck, his Z target as it is now kept (read once)
 */
static UNUSED void ModLinkChain_Begin(PlayState* play, ModLinkChain* chain) {
    Player* player = GET_PLAYER(play);

    bzero(chain, sizeof(ModLinkChain));
    chain->start = player->actor.world.pos;
    chain->focus = player->focusActor;
}

/**
 * Whether `actor` may be a link: the cheap test (no rays), mod_link_chain.h's
 */
static UNUSED s32 ModLinkChain_Takes(PlayState* play, ModLinkChain* chain, Actor* actor) {
    s32 i;

    if ((actor->category != ACTORCAT_ENEMY) || (actor->update == NULL) ||
        !(actor->flags & ACTOR_FLAG_ATTENTION_ENABLED) || (actor->colChkInfo.health == 0) ||
        ((actor->room != play->roomCtx.curRoom.num) && (actor->room != -1)) ||
        ((actor->world.pos.y - actor->floorHeight) > MODLINK_CHAIN_LIFT) ||
        (Math_Vec3f_DistXZ(&chain->start, &actor->world.pos) > MODLINK_CHAIN_AREA) ||
        ModActor_Has(actor, MODLINK_CHAIN_NEVER) || ModBoss_IsFightBoss(actor) || !ModActor_Updates(play, actor) ||
        (ModActor_Holder(play, actor) != MOD_ACTOR_HOLD_NONE)) {
        return false;
    }
    for (i = 0; i < chain->count; i++) {
        if (chain->done[i] == actor) {
            return false;
        }
    }
    return true;
}

/**
 * The enemies Takes passes within MODLINK_CHAIN_HOP of Link, his Z target (as the chain began) first and then the
 * nearest: the first MODLINK_CHAIN_TESTS of them in `near`, how many there are in all returned
 */
static UNUSED s32 ModLinkChain_Nearest(PlayState* play, ModLinkChain* chain, Actor** near, s32* found) {
    Player* player = GET_PLAYER(play);
    f32 dist[MODLINK_CHAIN_TESTS];
    Actor* actor;
    f32 d;
    s32 n = 0;
    s32 all = 0;
    s32 i;

    for (actor = play->actorCtx.actorLists[ACTORCAT_ENEMY].first; actor != NULL; actor = actor->next) {
        if (!ModLinkChain_Takes(play, chain, actor)) {
            continue;
        }
        d = Math_Vec3f_DistXZ(&player->actor.world.pos, &actor->world.pos);
        if (d > MODLINK_CHAIN_HOP) {
            continue;
        }
        if (actor == chain->focus) {
            d = -1.0f;
        }
        all++;
        // Into its place among the nearest (the farthest of a full list falls off the end)
        for (i = n; (i > 0) && (dist[i - 1] > d); i--) {
            if (i < MODLINK_CHAIN_TESTS) {
                dist[i] = dist[i - 1];
                near[i] = near[i - 1];
            }
        }
        if (i < MODLINK_CHAIN_TESTS) {
            dist[i] = d;
            near[i] = actor;
            if (n < MODLINK_CHAIN_TESTS) {
                n++;
            }
        }
    }
    *found = n;
    return all;
}

#ifdef MODLINK_CHAIN_RAYS
/**
 * Whether Link may blink beside `actor` (mod_link_chain.h's rays): `dash` filled for it when he may
 */
static UNUSED s32 ModLinkChain_Reaches(PlayState* play, Actor* actor, ModLinkDash* dash) {
    Player* player = GET_PLAYER(play);
    Vec3f chest = player->actor.world.pos;
    Vec3f to;
    f32 dist;
    s16 yaw;

    chest.y += MODLINK_CHAIN_CHEST;
    if (ModBoss_LineSolid(play, &chest, &actor->focus.pos, NULL)) {
        return false;
    }
    yaw = Math_Vec3f_Yaw(&player->actor.world.pos, &actor->world.pos);
    dist = Math_Vec3f_DistXZ(&player->actor.world.pos, &actor->world.pos) -
           (actor->colChkInfo.cylRadius + MODLINK_CHAIN_REACH);
    if (dist < 0.0f) {
        dist = 0.0f;
    }
    to.x = player->actor.world.pos.x + Math_SinS(yaw) * dist;
    to.y = actor->floorHeight;
    to.z = player->actor.world.pos.z + Math_CosS(yaw) * dist;
    if (ModLinkDash_MayStand(play, &player->actor.world.pos, &to, 0) != MODLINK_DASH_GO) {
        return false;
    }
    dash->to = to;
    dash->toward = NULL;
    dash->reach = 0.0f;
    dash->yaw = yaw;
    dash->frames = 0;
    dash->flags = 0;
    return true;
}
#endif

/**
 * Whether any enemy Takes within MODLINK_CHAIN_HOP of Link; with `rays`, whether a blink reaches one of the nearest
 * MODLINK_CHAIN_TESTS (only where MODLINK_CHAIN_RAYS is compiled in: without it, `rays` is the cheap test alone)
 */
static UNUSED s32 ModLinkChain_Any(PlayState* play, ModLinkChain* chain, s32 rays) {
    Actor* near[MODLINK_CHAIN_TESTS];
    s32 n;
#ifdef MODLINK_CHAIN_RAYS
    ModLinkDash dash;
    s32 i;
#endif

    if (ModLinkChain_Nearest(play, chain, near, &n) == 0) {
        return false;
    }
#ifdef MODLINK_CHAIN_RAYS
    if (rays) {
        for (i = 0; i < n; i++) {
            if (ModLinkChain_Reaches(play, near[i], &dash)) {
                return true;
            }
        }
        return false;
    }
#endif
    return true;
}

#ifdef MODLINK_CHAIN_NEXT
/**
 * The next link (mod_link_chain.h): `dash` filled for a blink beside it, it marked struck; NULL when none (`later` set
 * when more were left untested)
 */
static UNUSED Actor* ModLinkChain_Next(PlayState* play, ModLinkChain* chain, ModLinkDash* dash) {
    Actor* near[MODLINK_CHAIN_TESTS];
    s32 n;
    s32 all;
    s32 i;

    chain->later = false;
    if ((chain->struck >= MODLINK_CHAIN_MAX) || (chain->count >= ARRAY_COUNT(chain->done))) {
        return NULL;
    }
    all = ModLinkChain_Nearest(play, chain, near, &n);
    for (i = 0; i < n; i++) {
        if (chain->count >= ARRAY_COUNT(chain->done)) {
            return NULL;
        }
        // Struck or passed over, it's never asked again
        chain->done[chain->count++] = near[i];
        if (ModLinkChain_Reaches(play, near[i], dash)) {
            chain->struck++;
            return near[i];
        }
    }
    chain->later = (all > n);
    return NULL;
}
#endif

#endif
