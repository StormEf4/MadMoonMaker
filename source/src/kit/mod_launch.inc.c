/*
 * File: mod_launch.inc.c
 * Description: Mod - the launch kit, an overlay kit: an actor sent flying (see mod_launch.h)
 *
 * What a feature bats is taken under its holder (ModActor_Take), flown up into the sky, back at its sender or down to
 * the ground, and let go or ended as its owner decides (the paddle's). Compiled into each actor that sends things
 * flying, its C file including global.h, then this file (#include "kit/mod_launch.inc.c"). Static, so two overlays
 * that include it never define one symbol; UNUSED, so an actor that calls only some of them gets no warning for the
 * rest.
 */
#ifndef MOD_LAUNCH_INC_C
#define MOD_LAUNCH_INC_C

#include "mod_launch.h"
#include "mod_actor.h"
#include "mod_boss.h"

/**
 * Whether a launcher leaves `actor` alone: anything but a live actor of the explosives, enemies or props; a boss (the
 * boss list: the game's bosses and mini-bosses, the mod's), a game boss or a beaten boss's remains wherever it's
 * listed, a boss's weight (Link's colossus), the fight's boss, anything a fight claimed or keeps; one Link's stomps
 * never count on (the mod's big ones); Link's own things (never frozen by a time stop); and anything another feature
 * holds (or the launcher itself: it never takes one twice). A person is never one: the NPC list isn't the launchers'
 */
static UNUSED s32 ModLaunch_Refuses(PlayState* play, Actor* actor) {
    if ((actor == NULL) || (actor->update == NULL)) {
        return true;
    }
    if ((actor->category != ACTORCAT_EXPLOSIVES) && (actor->category != ACTORCAT_ENEMY) &&
        (actor->category != ACTORCAT_PROP)) {
        return true;
    }
    return ModActor_Has(actor, MOD_ACTOR_GAME_BOSS | MOD_ACTOR_BOSS_REMAINS | MOD_ACTOR_BOSS_SIZED |
                                   MOD_ACTOR_FIGHT_KEEPS | MOD_ACTOR_NO_STOMP | MOD_ACTOR_TIME_STOP_EXEMPT) ||
           ModBoss_IsFightBoss(actor) || (ModBoss_ActorFlags(actor) != 0) ||
           (ModActor_Holder(play, actor) != MOD_ACTOR_HOLD_NONE);
}

/**
 * Takes `actor` for a flight of `kind` at `vel` under `owner`'s hold (through the scene's rooms): false, nothing
 * begun, when it can't be taken (another feature holds it, the table's full, it's gone)
 */
static UNUSED s32 ModLaunch_Begin(PlayState* play, ModLaunch* launch, Actor* actor, s32 owner, s32 kind,
                                  Vec3f* vel) {
    if (!ModActor_Take(play, actor, owner, MOD_ACTOR_TAKE_ROOMS)) {
        return false;
    }
    launch->actor = actor;
    launch->hit = NULL;
    launch->vel = *vel;
    launch->id = actor->id;
    launch->frame = 0;
    launch->kind = kind;
    launch->owner = owner;
    return true;
}

/**
 * Up into the sky along `yaw` (MODLAUNCH_SKY: MODLAUNCH_SKY_SPEED at MODLAUNCH_SKY_PITCH above level)
 */
static UNUSED s32 ModLaunch_Sky(PlayState* play, ModLaunch* launch, Actor* actor, s32 owner, s16 yaw) {
    Vec3f vel;
    f32 along = Math_CosS(MODLAUNCH_SKY_PITCH) * MODLAUNCH_SKY_SPEED;

    vel.x = Math_SinS(yaw) * along;
    vel.y = Math_SinS(MODLAUNCH_SKY_PITCH) * MODLAUNCH_SKY_SPEED;
    vel.z = Math_CosS(yaw) * along;
    return ModLaunch_Begin(play, launch, actor, owner, MODLAUNCH_SKY, &vel);
}

/**
 * Straight back at its sender (MODLAUNCH_BACK): at its parent's middle while that's alive, else back along the way it
 * came (its yaw turned round, level); half as fast again as it came, never slower than MODLAUNCH_BACK_SPEED
 */
static UNUSED s32 ModLaunch_Back(PlayState* play, ModLaunch* launch, Actor* actor, s32 owner) {
    Vec3f vel;
    Vec3f to;
    f32 speed = MAX(actor->speed * 1.5f, MODLAUNCH_BACK_SPEED);
    f32 dist;

    if ((actor->parent != NULL) && ModActor_Alive(play, actor->parent, -1)) {
        to = actor->parent->world.pos;
        to.y += actor->parent->colChkInfo.cylHeight * 0.5f;
        vel.x = to.x - actor->world.pos.x;
        vel.y = to.y - actor->world.pos.y;
        vel.z = to.z - actor->world.pos.z;
        dist = sqrtf(SQ(vel.x) + SQ(vel.y) + SQ(vel.z));
        if (dist < 1.0f) {
            dist = 1.0f;
        }
        vel.x *= speed / dist;
        vel.y *= speed / dist;
        vel.z *= speed / dist;
    } else {
        vel.x = Math_SinS(actor->world.rot.y + 0x8000) * speed;
        vel.y = 0.0f;
        vel.z = Math_CosS(actor->world.rot.y + 0x8000) * speed;
    }
    return ModLaunch_Begin(play, launch, actor, owner, MODLAUNCH_BACK, &vel);
}

/**
 * Carried down to the ground where it is (MODLAUNCH_FALL), taken again if it was let go: one that won't fall by
 * itself (a pot that has rested on the scene's floor has no gravity of its own)
 */
static UNUSED s32 ModLaunch_Fall(PlayState* play, ModLaunch* launch, Actor* actor, s32 owner) {
    Vec3f vel;

    vel.x = vel.y = vel.z = 0.0f;
    return ModLaunch_Begin(play, launch, actor, owner, MODLAUNCH_FALL, &vel);
}

/**
 * The body a BACK flight at `at` meets: an enemy within reach of its cylinder (up to its middle and head) that the
 * launcher may strike, never the flier itself
 */
static UNUSED Actor* ModLaunch_Meets(PlayState* play, ModLaunch* launch, Vec3f* at) {
    Actor* other;
    f32 radius;
    f32 height;
    f32 dy;

    for (other = play->actorCtx.actorLists[ACTORCAT_ENEMY].first; other != NULL; other = other->next) {
        if ((other == launch->actor) || ModLaunch_Refuses(play, other)) {
            continue;
        }
        radius = MAX(other->colChkInfo.cylRadius, 15) + MODLAUNCH_BACK_REACH;
        height = MAX(other->focus.pos.y - other->world.pos.y, other->colChkInfo.cylHeight);
        dy = at->y - other->world.pos.y;
        if ((dy > -MODLAUNCH_BACK_REACH) && (dy < height + MODLAUNCH_BACK_REACH) &&
            (Math_Vec3f_DistXZ(at, &other->world.pos) < radius)) {
            return other;
        }
    }
    return NULL;
}

/**
 * One frame of the flight (mod_launch.h: its answers). From its owner's update, every frame
 */
static UNUSED s32 ModLaunch_Fly(PlayState* play, ModLaunch* launch) {
    Actor* actor = launch->actor;
    Vec3f from;
    Vec3f to;
    Vec3f wallFrom;
    Vec3f wallTo;
    f32 floorY;
    s32 top = false;

    if (launch->kind == MODLAUNCH_NONE) {
        return MODLAUNCH_GONE;
    }
    if (!ModActor_Held(play, actor, launch->owner)) {
        launch->kind = MODLAUNCH_NONE;
        return MODLAUNCH_GONE;
    }
    launch->frame++;
    if (launch->kind == MODLAUNCH_SKY) {
        launch->vel.y -= MODLAUNCH_SKY_DRAG;
        launch->vel.x *= MODLAUNCH_SKY_SLOW;
        launch->vel.z *= MODLAUNCH_SKY_SLOW;
    } else if (launch->kind == MODLAUNCH_FALL) {
        launch->vel.y = CLAMP_MIN(launch->vel.y - MODLAUNCH_FALL_GRAVITY, -MODLAUNCH_FALL_MAX);
    }
    from = actor->world.pos;
    to.x = from.x + launch->vel.x;
    to.y = from.y + launch->vel.y;
    to.z = from.z + launch->vel.z;
    // Walls stop it (the terrain kit's): a sending back ends there, anything else goes on up or down
    wallFrom = from;
    wallFrom.y += 20.0f;
    wallTo = to;
    wallTo.y += 20.0f;
    if (ModBoss_WallBetween(play, &wallFrom, &wallTo, NULL)) {
        if (launch->kind == MODLAUNCH_BACK) {
            launch->hit = NULL;
            return MODLAUNCH_HIT;
        }
        to.x = from.x;
        to.z = from.z;
        launch->vel.x = launch->vel.z = 0.0f;
    }
    if (launch->kind == MODLAUNCH_SKY) {
        // Tumbling as it goes (its tilt, which the hold gives back); at its top once its rise is spent, under a
        // ceiling, or after MODLAUNCH_SKY_FRAMES
        actor->shape.rot.x += 0x1800;
        actor->shape.rot.z += 0xA00;
        if (ModBoss_CeilingAbove(play, &to, 40.0f) < BGCHECK_Y_MAX) {
            to.y = from.y;
            top = true;
        }
        if ((launch->vel.y <= 0.0f) || (launch->frame >= MODLAUNCH_SKY_FRAMES)) {
            top = true;
        }
    } else if (launch->kind == MODLAUNCH_FALL) {
        floorY = ModBoss_FloorBelow(play, &to, 40.0f);
        if (((floorY > BGCHECK_Y_MIN) && (to.y <= floorY)) || (launch->frame > MODLAUNCH_FALL_FRAMES)) {
            if ((floorY > BGCHECK_Y_MIN) && (to.y <= floorY)) {
                to.y = floorY;
            }
            actor->world.pos = to;
            actor->prevPos = to;
            actor->velocity.x = actor->velocity.y = actor->velocity.z = 0.0f;
            actor->speed = 0.0f;
            ModActor_Release(play, actor);
            launch->kind = MODLAUNCH_NONE;
            return MODLAUNCH_DOWN;
        }
    }
    actor->world.pos = to;
    actor->prevPos = to;
    if (launch->kind == MODLAUNCH_BACK) {
        actor->world.rot.y = actor->shape.rot.y = Math_Atan2S_XY(launch->vel.z, launch->vel.x);
        launch->hit = ModLaunch_Meets(play, launch, &to);
        if ((launch->hit != NULL) || (launch->frame >= MODLAUNCH_BACK_FRAMES)) {
            return MODLAUNCH_HIT;
        }
    }
    return top ? MODLAUNCH_TOP : MODLAUNCH_FLYING;
}

/**
 * Let go where it is: released (its scale and tilt back, its room) and its freeze cut (the owner's own hold, topped
 * up every frame), so its own update runs again this very frame; it flies no more. Nothing to a flier that's gone
 */
static UNUSED void ModLaunch_Let(PlayState* play, ModLaunch* launch) {
    if ((launch->kind != MODLAUNCH_NONE) && (ModActor_Holder(play, launch->actor) == launch->owner)) {
        ModActor_Release(play, launch->actor);
        ModActor_Unfreeze(launch->actor);
    }
    launch->kind = MODLAUNCH_NONE;
}

/**
 * Its end: let go first (a hold is never left on a dead actor: the table would keep its slot, and match whatever's
 * spawned in its memory next), then killed. Nothing to a flier that's gone
 */
static UNUSED void ModLaunch_End(PlayState* play, ModLaunch* launch) {
    if ((launch->kind != MODLAUNCH_NONE) && (ModActor_Holder(play, launch->actor) == launch->owner)) {
        ModActor_Release(play, launch->actor);
        Actor_Kill(launch->actor);
    }
    launch->kind = MODLAUNCH_NONE;
}

#endif
