/*
 * File: mod_boss_grapple.inc.c
 * Description: Mod - the boss kit's overlay kit for a boss on a line (ModBossGrapple, mod_boss_terrain.h)
 *
 * The third boss's line gear, a whip, a hook: the line fired, the boss swung, reeled in, let go and sent on an arc, and
 * drawn. Compiled into the boss's own overlay (its C file includes mod_boss.h, then this file: #include
 * "kit/mod_boss_grapple.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so it costs the code segment
 * nothing, and two overlays that include it never define one symbol. UNUSED: what a boss doesn't call costs it little
 * (IDO keeps an 8-byte stub of a static function nothing calls). The line's state is the boss's own (ModBossGrapple, in
 * its struct); its tests are the terrain kit's (ModBoss_LineBlocked, ModBoss_FloorBelow) and its arc the throws'
 * (ModBoss_LobVelocity, the lobs kit's, included here), the rest the code segment's.
 *
 * A time stop wins: everything here is called from the boss's own update and draw, frozen with it.
 */

#ifndef MOD_BOSS_GRAPPLE_INC_C
#define MOD_BOSS_GRAPPLE_INC_C

#include "global.h"
#include "libc/string.h"
#include "mod_boss.h"
#include "kit/mod_boss_lobs.inc.c" // ModBoss_LobVelocity

static UNUSED void ModBossGrapple_Init(ModBossGrapple* gr) {
    bzero(gr, sizeof(ModBossGrapple));
    gr->hookSpeed = 40.0f;
    gr->gravity = 1.5f;
    gr->maxLength = 1500.0f;
    gr->maxSpeed = 40.0f;
}

// Whether a line from `from` reaches `to` with nothing solid between (the projectiles' rules: ModBoss_LineBlocked)
static UNUSED s32 ModBossGrapple_CanHook(PlayState* play, Vec3f* from, Vec3f* to) {
    return !ModBoss_LineBlocked(play, from, to, NULL, NULL);
}

// The hook fired from `from` (the boss's hand) at `anchor`; it bites when it gets there (EV_HOOKED). `velocity`: the
// boss's speed to carry onto the line (NULL: none). Set reelTo and reelSpeed after it, for a line that pulls
static UNUSED void ModBossGrapple_Fire(ModBossGrapple* gr, Vec3f* from, Vec3f* anchor, Vec3f* velocity) {
    gr->anchor = *anchor;
    gr->hook = *from;
    if (velocity != NULL) {
        gr->velocity = *velocity;
    } else {
        gr->velocity.x = gr->velocity.y = gr->velocity.z = 0.0f;
    }
    gr->reelTo = 0.0f;
    gr->reelSpeed = 0.0f;
    gr->reeled = false;
    gr->state = MODBOSSGRAPPLE_FIRED;
    gr->timer = 0;
    gr->arc = 0;
}

// A push (gas from its canisters): `push` added to its speed, on the line or free
static UNUSED void ModBossGrapple_Boost(ModBossGrapple* gr, Vec3f* push) {
    gr->velocity.x += push->x;
    gr->velocity.y += push->y;
    gr->velocity.z += push->z;
}

// It lets go of the line: free, flying on as it was going (a hook still flying is drawn back)
static UNUSED void ModBossGrapple_Release(ModBossGrapple* gr) {
    if (gr->state == MODBOSSGRAPPLE_TAUT) {
        gr->state = MODBOSSGRAPPLE_FREE;
    } else if (gr->state == MODBOSSGRAPPLE_FIRED) {
        gr->state = MODBOSSGRAPPLE_OFF;
    }
    gr->timer = 0;
    gr->arc = 0;
}

// It lets go of the line (or, free already, is sent on afresh) on an arc that comes down on `to` in `frames` frames: a
// dive onto a spot, its speed the arc's (never held under maxSpeed while it's on it), landing there on its last frame
// (EV_LANDED), unless a wall (EV_HIT) or the ground comes first. A warning ring where it comes down (ModBossWarn,
// placed as it's sent) is shown as it lands for `frames` + 1: the ring counts down before the line moves the boss
static UNUSED void ModBossGrapple_Lob(ModBossGrapple* gr, Actor* boss, Vec3f* to, s16 frames) {
    Vec3f end = *to;

    // A hair under its spot, so its last frame comes down on the ground there, whatever the rounding (a spot in the
    // air: it falls on from there)
    end.y -= 1.0f;
    gr->arc = CLAMP_MIN(frames, 1);
    ModBoss_LobVelocity(&gr->velocity, &boss->world.pos, &end, gr->arc, gr->gravity);
    gr->state = MODBOSSGRAPPLE_FREE;
    gr->timer = 0;
}

// Off at once, with no speed kept (a stun, a phase change, its defeat)
static UNUSED void ModBossGrapple_Stop(ModBossGrapple* gr) {
    gr->state = MODBOSSGRAPPLE_OFF;
    gr->velocity.x = gr->velocity.y = gr->velocity.z = 0.0f;
    gr->timer = 0;
    gr->arc = 0;
}

// Every frame from the boss's update while it's on: the hook flies from `hand`, or the boss is moved (its world.pos;
// `height` its body's, walls felt at its middle) along the line or free, its speed and the actor's own velocity 0
// meanwhile. MODBOSSGRAPPLE_EV_*
static UNUSED s32 ModBossGrapple_Update(ModBossGrapple* gr, PlayState* play, Actor* boss, Vec3f* hand, f32 height) {
    Vec3f next;
    Vec3f d;
    Vec3f from;
    Vec3f to;
    f32 dist;
    f32 radial;
    f32 speed;
    f32 floorY;
    s32 ev = 0;
    s32 reeling = false;

    if (gr->state == MODBOSSGRAPPLE_OFF) {
        return 0;
    }
    gr->timer++;
    if (gr->state == MODBOSSGRAPPLE_FIRED) {
        // The hook flies at its anchor: stopped by anything solid (the projectiles' rules), or past its furthest
        Math_Vec3f_Diff(&gr->anchor, &gr->hook, &d);
        dist = sqrtf(SQ(d.x) + SQ(d.y) + SQ(d.z));
        if (dist <= gr->hookSpeed) {
            next = gr->anchor;
        } else {
            next.x = gr->hook.x + d.x * (gr->hookSpeed / dist);
            next.y = gr->hook.y + d.y * (gr->hookSpeed / dist);
            next.z = gr->hook.z + d.z * (gr->hookSpeed / dist);
        }
        if (ModBoss_LineBlocked(play, &gr->hook, &next, NULL, NULL) ||
            (Math_Vec3f_DistXYZ(hand, &next) > gr->maxLength)) {
            gr->state = MODBOSSGRAPPLE_OFF;
            return MODBOSSGRAPPLE_EV_MISSED;
        }
        gr->hook = next;
        if (dist <= gr->hookSpeed) {
            // It bites: taut at the boss's distance
            gr->state = MODBOSSGRAPPLE_TAUT;
            gr->timer = 0;
            gr->length = Math_Vec3f_DistXYZ(&boss->world.pos, &gr->anchor);
            ev |= MODBOSSGRAPPLE_EV_HOOKED;
        }
        return ev;
    }

    // On the line or free, the line moves the boss: its own speed and fall wait. On an arc to a spot its speed is the
    // arc's (ModBossGrapple_Lob), counted down a frame at a time
    boss->speed = 0.0f;
    boss->velocity.x = boss->velocity.y = boss->velocity.z = 0.0f;
    gr->velocity.y -= gr->gravity;
    speed = sqrtf(SQ(gr->velocity.x) + SQ(gr->velocity.y) + SQ(gr->velocity.z));
    if (gr->arc > 0) {
        gr->arc--;
    } else if (speed > gr->maxSpeed) {
        gr->velocity.x *= gr->maxSpeed / speed;
        gr->velocity.y *= gr->maxSpeed / speed;
        gr->velocity.z *= gr->maxSpeed / speed;
    }
    next.x = boss->world.pos.x + gr->velocity.x;
    next.y = boss->world.pos.y + gr->velocity.y;
    next.z = boss->world.pos.z + gr->velocity.z;
    if (gr->state == MODBOSSGRAPPLE_TAUT) {
        // Reeled in, and never further from the anchor than the line: the line takes what of its speed goes outward
        // (a pendulum's swing, and a pull along the line while it's reeled)
        if ((gr->reelTo > 0.0f) && (gr->length > gr->reelTo)) {
            gr->length = CLAMP_MIN(gr->length - gr->reelSpeed, gr->reelTo);
            reeling = true;
        }
        if ((gr->reelTo > 0.0f) && (gr->length <= gr->reelTo) && !gr->reeled) {
            gr->reeled = true;
            ev |= MODBOSSGRAPPLE_EV_REELED;
        }
        Math_Vec3f_Diff(&next, &gr->anchor, &d);
        dist = sqrtf(SQ(d.x) + SQ(d.y) + SQ(d.z));
        if ((dist > gr->length) && (dist > 1.0f)) {
            next.x = gr->anchor.x + d.x * (gr->length / dist);
            next.y = gr->anchor.y + d.y * (gr->length / dist);
            next.z = gr->anchor.z + d.z * (gr->length / dist);
            radial = (gr->velocity.x * d.x + gr->velocity.y * d.y + gr->velocity.z * d.z) / dist;
            if (radial > 0.0f) {
                gr->velocity.x -= d.x / dist * radial;
                gr->velocity.y -= d.y / dist * radial;
                gr->velocity.z -= d.z / dist * radial;
            }
        }
        if (reeling) {
            // Reeled in, the boss goes where the line takes it, and that's its speed: let go, it flies on along the line
            // (a dash through what was between it and the anchor), never dropped where the reel left it
            gr->velocity.x = next.x - boss->world.pos.x;
            gr->velocity.y = next.y - boss->world.pos.y;
            gr->velocity.z = next.z - boss->world.pos.z;
            speed = sqrtf(SQ(gr->velocity.x) + SQ(gr->velocity.y) + SQ(gr->velocity.z));
            if (speed > gr->maxSpeed) {
                gr->velocity.x *= gr->maxSpeed / speed;
                gr->velocity.y *= gr->maxSpeed / speed;
                gr->velocity.z *= gr->maxSpeed / speed;
            }
        }
        gr->hook = gr->anchor;
    }
    // Walls, felt at the body's middle on the way: it stops short and lets go there
    from = boss->world.pos;
    from.y += 0.5f * height;
    to = next;
    to.y += 0.5f * height;
    if (ModBoss_LineBlocked(play, &from, &to, NULL, NULL)) {
        next = boss->world.pos;
        gr->velocity.x = gr->velocity.z = 0.0f;
        if (gr->velocity.y > 0.0f) {
            gr->velocity.y = 0.0f;
        }
        gr->state = MODBOSSGRAPPLE_FREE;
        gr->arc = 0;
        ev |= MODBOSSGRAPPLE_EV_HIT;
    }
    // The ground: landing on it going down ends it, but for the line's first few frames, as it lifts the boss off it,
    // and while it's being reeled in (a line along the ground drags it there, over the ground, all the way: never a
    // landing a few frames in). Over the void it falls on: the fight's own catch has it
    floorY = ModBoss_FloorBelow(play, &next, 0.5f * height);
    if ((floorY > BGCHECK_Y_MIN) && (next.y <= floorY) && (gr->velocity.y <= 0.0f) &&
        ((gr->state == MODBOSSGRAPPLE_FREE) || ((gr->timer > 4) && !reeling))) {
        next.y = floorY;
        gr->state = MODBOSSGRAPPLE_OFF;
        gr->velocity.x = gr->velocity.y = gr->velocity.z = 0.0f;
        ev |= MODBOSSGRAPPLE_EV_LANDED;
    } else if ((floorY > BGCHECK_Y_MIN) && (next.y < floorY)) {
        // Going up through a slope: kept on top of it
        next.y = floorY;
    }
    boss->world.pos = next;
    boss->shape.rot.y = boss->world.rot.y;
    return ev;
}

// The line from `hand` to the hook, `width` across in `r` `g` `b` (nothing while it isn't out)
static UNUSED void ModBossGrapple_Draw(ModBossGrapple* gr, PlayState* play, Vec3f* hand, f32 width, u8 r, u8 g,
                                       u8 b) {
    if ((gr->state != MODBOSSGRAPPLE_FIRED) && (gr->state != MODBOSSGRAPPLE_TAUT)) {
        return;
    }
    ModBoss_StreakSetup(play);
    ModBoss_DrawStreak(play, hand, &gr->hook, width, r, g, b, 255);
}

#endif
