/*
 * File: mod_pull.inc.c
 * Description: Mod - the pull kit, an overlay kit: drops drawn to a point (see mod_pull.h)
 *
 * The game's drops (EnItem00) within reach of a point, taken under the caller's holder (ModActor_Take), drawn to the
 * point faster and faster and let go there, where their own update collects them (the gold leaf's magnet).
 * Compiled into each actor that draws drops, its C file including global.h, then this file (#include
 * "kit/mod_pull.inc.c"). Static, so two overlays that include it never define one symbol; UNUSED, so an actor that
 * calls only some of them gets no warning for the rest.
 */

#ifndef MOD_PULL_INC_C
#define MOD_PULL_INC_C

#include "mod_pull.h"
#include "mod_actor.h"
#include "mod_boss.h"
#include "z_en_item00.h"

/**
 * Begins its state: nothing drawn, its holder `owner` (MOD_ACTOR_HOLD_*: its own, one a feature)
 */
static UNUSED void ModPull_Init(ModPull* pull, s32 owner) {
    bzero(pull, sizeof(ModPull));
    pull->owner = owner;
}

/**
 * Whether `actor` is a drop of `kinds` (MOD_PULL_*) that can be drawn now: the game's EnItem00 (its params its kind
 * once it's begun), not on its way up over Link's head (collected: unk14C, set as it's taken), not carried by his
 * hookshot or his boomerang (a parent), and held by no one (a hold of another feature's, or one already taken)
 */
static UNUSED s32 ModPull_Collectible(PlayState* play, Actor* actor, s32 kinds) {
    s32 kind;

    if ((actor->id != ACTOR_EN_ITEM00) || (actor->update == NULL) || (actor->parent != NULL) ||
        (((EnItem00*)actor)->unk14C > 0) || (ModActor_Holder(play, actor) != MOD_ACTOR_HOLD_NONE)) {
        return false;
    }
    switch (actor->params) {
        case ITEM00_RUPEE_GREEN:
        case ITEM00_RUPEE_BLUE:
        case ITEM00_RUPEE_RED:
        case ITEM00_RUPEE_PURPLE:
        case ITEM00_RUPEE_HUGE:
            kind = MOD_PULL_RUPEES;
            break;
        case ITEM00_RECOVERY_HEART:
        case ITEM00_3_HEARTS:
            kind = MOD_PULL_HEARTS;
            break;
        case ITEM00_MAGIC_JAR_SMALL:
        case ITEM00_MAGIC_JAR_BIG:
            kind = MOD_PULL_MAGIC;
            break;
        default:
            return false;
    }
    return (kinds & kind) != 0;
}

/**
 * Each update of its owner: the drops it's drawing moved on toward `to` (one let go of by the kit, killed or another's
 * dropped), each faster up to MOD_PULL_SPEED_MAX, let go at `to` once it's within MOD_PULL_ARRIVE (counted in
 * `pulled`) or where it is after MOD_PULL_FRAMES; then, while there's room, the drops of `kinds` within `reach` of `to`
 * with nothing solid between (ModBoss_LineSolid, MOD_PULL_LIFT over each) taken under its holder, but never one
 * within MOD_PULL_ARRIVE of it: it's there, for its own update to collect (one let go there this step taken again at
 * once never ran its update, and was drawn to the point every frame, never collected). The count drawn now
 */
static UNUSED s32 ModPull_Step(PlayState* play, ModPull* pull, Vec3f* to, f32 reach, s32 kinds) {
    ModPullOne* one;
    Actor* actor;
    Vec3f from;
    Vec3f at;
    f32 dist;
    s32 i;

    for (i = 0; i < pull->count;) {
        one = &pull->one[i];
        if (!ModActor_Held(play, one->item, pull->owner)) {
            *one = pull->one[--pull->count];
            continue;
        }
        one->frames++;
        one->speed = CLAMP_MAX(one->speed + MOD_PULL_ACCEL, MOD_PULL_SPEED_MAX);
        if (Math_Vec3f_StepTo(&one->item->world.pos, to, one->speed) <= MOD_PULL_ARRIVE) {
            Math_Vec3f_Copy(&one->item->world.pos, to);
            pull->pulled++;
        } else if (one->frames < MOD_PULL_FRAMES) {
            i++;
            continue;
        }
        // Let go at the point (its own next update collects it) or where it is
        ModActor_Release(play, one->item);
        *one = pull->one[--pull->count];
    }
    at = *to;
    at.y += MOD_PULL_LIFT;
    for (actor = play->actorCtx.actorLists[ACTORCAT_MISC].first; (actor != NULL) && (pull->count < MOD_PULL_MAX);
         actor = actor->next) {
        dist = Math_Vec3f_DistXYZ(&actor->world.pos, to);
        if ((dist > reach) || (dist <= MOD_PULL_ARRIVE) || !ModPull_Collectible(play, actor, kinds)) {
            continue;
        }
        from = actor->world.pos;
        from.y += MOD_PULL_LIFT;
        if (ModBoss_LineSolid(play, &from, &at, NULL) || !ModActor_Take(play, actor, pull->owner, 0)) {
            continue;
        }
        one = &pull->one[pull->count++];
        one->item = actor;
        one->speed = MOD_PULL_START;
        one->frames = 0;
    }
    return pull->count;
}

/**
 * Every drop it's drawing let go where it is (its owner's Destroy, or the magnet off: a fight that refuses it)
 */
static UNUSED void ModPull_LetGo(PlayState* play, ModPull* pull) {
    s32 i;

    for (i = 0; i < pull->count; i++) {
        if (ModActor_Held(play, pull->one[i].item, pull->owner)) {
            ModActor_Release(play, pull->one[i].item);
        }
    }
    pull->count = 0;
}

#endif
