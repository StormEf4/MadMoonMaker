/*
 * File: mod_boss_steer.inc.c
 * Description: Mod - a boss that picks its own heading on the kit's feelers, an overlay kit (see mod_boss_terrain.h,
 * ModBossSteer)
 *
 * ModSteer_Update picks a boss's heading for it from its mode (chase, keep range, circle...). A boss whose own script
 * picks its heading every frame (the first boss's strafe round Link, his backing off, his lurch at him) moves along it
 * with ModBossSteer_Along instead: the way it asks for while that's open, and while it's shut the nearest open way the
 * kit's feelers find (ModBoss_Steer: walls, ledges, steps past maxStep, deep water, the ground it avoids, its arena),
 * and the boss told it was shut so it can change its mind. Its `steer` is set up as any (ModSteer_Init, then its
 * `wade`, `arena`, `margin`); its `mode` says only whether it flies (MOD_STEER_FLY: only the void shuts a way) or walks
 * (any other), and ModBossHome reads it the same. Compiled into each actor that uses it, its C file including
 * mod_boss.h, then this file (#include "kit/mod_boss_steer.inc.c"). Static, so two overlays that include it never
 * define one symbol; UNUSED, so an actor that doesn't call it gets no warning. Called from the boss's own update before
 * it moves, so it holds still with it in stopped time.
 */

#ifndef MOD_BOSS_STEER_INC_C
#define MOD_BOSS_STEER_INC_C

#include "global.h"
#include "libc/string.h"
#include "mod_boss.h"
#include "mod_vehicle.h"
#include "mod_link.h"

/**
 * `boss` turned to go along `yaw` at `speed` (eased there, `step` a frame at most): `yaw` itself while the way is
 * open, else the nearest open way. The way is felt for every 4 frames, at once on a wall, and as soon as `yaw` turns
 * away from the way last felt for; between, an open way follows `yaw` exactly. Standing (`speed` 0 and the boss still),
 * nothing is felt for. False while `yaw` is shut: the boss's turn (a strafe the other way round)
 */
static UNUSED s32 ModBossSteer_Along(ModBossSteer* steer, PlayState* play, Actor* boss, s16 yaw, f32 speed, f32 step) {
    s32 open = (steer->heading == steer->asked);

    if ((speed > 0.0f) || (boss->speed > 0.5f)) {
        if ((boss->bgCheckFlags & BGCHECKFLAG_WALL) || ((play->gameplayFrames % 4) == 0) ||
            (ABS((s16)(yaw - steer->asked)) > 0x800)) {
            steer->asked = yaw;
            open = ModBoss_Steer(play, boss, steer, yaw, &steer->heading);
            if (open) {
                steer->heading = yaw;
            }
        } else if (open) {
            steer->asked = steer->heading = yaw;
        }
    } else {
        // Standing: whatever way it's asked for next is felt for afresh
        steer->asked = steer->heading = yaw;
        open = true;
    }
    boss->world.rot.y = steer->heading;
    Math_ApproachF(&boss->speed, speed, 0.4f, step);
    return open;
}

// ---------------------------------------------------------------------------------------------------------------------
// A charge, a leap, whether it could stand somewhere and its home (memory E6: the code segment's before).
// ModSteer_Init, _Set, _Update and ModBoss_Steer stay the code segment's (the second boss steers on them), and so do
// the pieces these build on (ModBossSteer_GroundOk, _MoveScale)

static UNUSED void ModSteer_Charge(ModBossSteer* steer, s16 yaw, f32 speed, s16 frames) {
    steer->mode = MOD_STEER_CHARGE;
    steer->heading = yaw;
    steer->speed = speed;
    steer->timer = frames;
}

static UNUSED void ModSteer_Leap(ModBossSteer* steer, Actor* boss, Vec3f* to, s16 frames, f32 gravity) {
    f32 n = MAX(frames, 1);
    f32 m = ModBossSteer_MoveScale();

    steer->mode = MOD_STEER_LEAP;
    steer->timer = MAX(frames, 1);
    steer->target = *to;
    steer->heading = Math_Vec3f_Yaw(&boss->world.pos, to);
    steer->speed = Math_Vec3f_DistXZ(&boss->world.pos, to) / (n * m);
    // The game moves it by its velocity times the movement scale m after adding gravity each frame: after n frames it
    // has risen m (n vy + gravity n (n + 1) / 2), which lands it on `to` exactly (gravity is negative). Its way along
    // the ground is ModSteer_Update's, frame by frame
    boss->gravity = gravity;
    boss->velocity.y = ((to->y - boss->world.pos.y) / m - gravity * n * (n + 1.0f) * 0.5f) / n;
    // Its fall isn't cut short by the most it may fall a frame
    boss->terminalVelocity = MIN(boss->terminalVelocity, boss->velocity.y + gravity * n - 1.0f);
    boss->bgCheckFlags &= ~BGCHECKFLAG_GROUND;
}

static UNUSED s32 ModSteer_CanStandAt(PlayState* play, ModBossSteer* steer, Vec3f* pos) {
    ModBossGround ground;
    Vec3f middle;

    if (!ModBoss_SnapToGround(play, pos, steer->maxStep, steer->maxStep)) {
        return false;
    }
    ModBoss_ProbeGround(play, NULL, pos, 5.0f, steer->wade, &ground);
    middle = *pos;
    middle.y += steer->radius + 5.0f;
    return ModBossSteer_GroundOk(steer, &ground) && !BgCheck_SphVsFirstWall(&play->colCtx, &middle, steer->radius) &&
           ((steer->arena == NULL) || !steer->arena->on || ModBossArena_Contains(steer->arena, pos, steer->margin));
}

/**
 * The boss's body (a column `radius` round `feet`, `height` up from them) shoving what carries Link (a vehicle with a
 * body: the colossus) out of it, to the boss's radius plus the vehicle's, `step` a frame at most: two bodies of that
 * size never overlap, and a camera can show them both. Only while the boss's body is down within the vehicle's height
 * (up in the air it shoves nothing), and only to where the vehicle could stand (ModSteer_CanStandAt with its own body:
 * ground, no wall, none of what `steer`'s boss avoids, `arena` if it's up) with no wall on the way there
 * (ModBoss_LineBlocked from its chest): the way it already lies from the boss, or, come down right on it, the way the
 * boss faces (`faceYaw`: before its face), then a little either side; none open, it stays. Every frame from the boss's
 * update, after it moved and its body's point is where it's drawn: frozen with it in a time stop. A blow that lands as
 * it comes down lands first. True when it shoved
 */
static UNUSED s32 ModSteer_ShoveOut(ModBossSteer* steer, PlayState* play, ModBossArena* arena, Vec3f* feet,
                                    f32 radius, f32 height, s16 faceYaw, f32 step) {
    Player* player = GET_PLAYER(play);
    Actor* vehicle = ModVehicle_Current(play);
    ModVehicleBody* body = ModVehicle_Body(play);
    ModBossSteer feel;
    Vec3f to;
    Vec3f from;
    Vec3f chest;
    f32 reach;
    f32 dist;
    f32 left;
    s16 yaw;
    s32 i;

    if ((player == NULL) || !ModLink_Seated(player) || (vehicle == NULL) || (body == NULL) ||
        (body->vehicle != vehicle) || (play->transitionTrigger != TRANS_TRIGGER_OFF) ||
        (player->stateFlags1 & (PLAYER_STATE1_DEAD | PLAYER_STATE1_20000000))) {
        return false;
    }
    if ((feet->y >= vehicle->world.pos.y + body->height) || (feet->y + height <= vehicle->world.pos.y)) {
        return false;
    }
    reach = radius + body->radius;
    dist = Math_Vec3f_DistXZ(feet, &vehicle->world.pos);
    if (dist >= reach) {
        return false;
    }
    yaw = (dist > 0.5f * reach) ? Math_Vec3f_Yaw(feet, &vehicle->world.pos) : faceYaw;
    feel = *steer;
    feel.radius = body->radius;
    feel.height = body->height;
    feel.maxStep = MIN(steer->maxStep, 0.5f * body->height);
    feel.margin = body->radius;
    if (arena != NULL) {
        feel.arena = arena;
    }
    from = vehicle->world.pos;
    from.y += body->chestUp * body->height;
    // The way out, then a little more either side each try (an eighth of a turn, then a quarter...)
    for (i = 0; i < 7; i++) {
        s16 way = yaw + (s16)(((i + 1) / 2) * ((i & 1) ? 0x1800 : -0x1800));

        to.x = feet->x + Math_SinS(way) * (reach + 1.0f);
        to.y = vehicle->world.pos.y;
        to.z = feet->z + Math_CosS(way) * (reach + 1.0f);
        if (!ModSteer_CanStandAt(play, &feel, &to)) {
            continue;
        }
        chest = to;
        chest.y += body->chestUp * body->height;
        if (!ModBoss_LineBlocked(play, &from, &chest, NULL, NULL)) {
            break;
        }
    }
    if (i == 7) {
        return false;
    }
    // Towards it, `step` a frame at most (thrown clear over a few frames, never a pop), its ground taken on the way
    left = Math_Vec3f_DistXZ(&vehicle->world.pos, &to);
    if (left > step) {
        f32 p = step / left;

        to.x = vehicle->world.pos.x + (to.x - vehicle->world.pos.x) * p;
        to.y = vehicle->world.pos.y + (to.y - vehicle->world.pos.y) * p;
        to.z = vehicle->world.pos.z + (to.z - vehicle->world.pos.z) * p;
    }
    vehicle->world.pos = to;
    // Brought there, not tested again from inside the boss (the way was checked)
    vehicle->prevPos = to;
    return true;
}

static UNUSED s32 ModHome_Update(ModBossHome* home, PlayState* play, Actor* boss, ModBossSteer* steer, s16 grace) {
    ModBossGround ground;
    s32 lost;
    s32 flies = (steer->mode == MOD_STEER_FLY);

    ModBoss_ProbeGround(play, boss, &boss->world.pos, 20.0f, steer->wade, &ground);
    if ((flies || (boss->bgCheckFlags & BGCHECKFLAG_GROUND)) && ModBossSteer_GroundOk(steer, &ground) &&
        ((steer->arena == NULL) || !steer->arena->on || ModBossArena_Contains(steer->arena, &boss->world.pos, 0.0f))) {
        if (!flies) {
            home->safePos = boss->world.pos;
            home->valid = true;
        }
        home->lost = 0;
        return false;
    }
    // Somewhere it can't come back from: over the void or out of the scene, fallen far under its ground, in deep
    // water (a walker), well out of its arena
    lost = (ground.kind == MODBOSS_GROUND_NONE) || (ground.kind >= MODBOSS_GROUND_VOID) ||
           (home->valid && (boss->world.pos.y < home->safePos.y - 400.0f)) ||
           (!flies && (ground.kind == MODBOSS_GROUND_DEEP) && (ground.waterY > ground.floorY + steer->wade)) ||
           ((steer->arena != NULL) && steer->arena->on &&
            (ModBossArena_EdgeDist(steer->arena, &boss->world.pos, NULL) < -100.0f));
    home->lost = lost ? (home->lost + 1) : 0;
    if (!home->valid || (home->lost <= grace)) {
        return false;
    }
    // Back where it last stood, in a puff of smoke
    ModFx_Vanish(play, &boss->world.pos, 0.0f, false);
    boss->world.pos = boss->prevPos = home->safePos;
    boss->velocity.y = 0.0f;
    boss->speed = 0.0f;
    // Not carried on by a platform it was on (its floor is found again next frame)
    boss->floorBgId = BGCHECK_SCENE;
    boss->bgCheckFlags &= ~BGCHECKFLAG_GROUND;
    ModFx_Vanish(play, &boss->world.pos, 0.0f, true);
    home->lost = 0;
    return true;
}

// ModBoss_RoomForBody of something that rises over walls (flags 0: a scene of one room)
static UNUSED s32 ModBoss_RoomToStand(PlayState* play, Vec3f* pos, f32 height, f32 room) {
    return ModBoss_RoomForBody(play, pos, height, room, 0);
}

// ---------------------------------------------------------------------------------------------------------------------
// The fight spots: the Map survey's (tools/survey_scenes.py), named by mod_boss_terrain.h's MODBOSS_SPOT_*, one table
// for every boss (checked by tools/check_encounters.py)

static ModBossArenaSpot sArenaSpots[] = {
    { SCENE_30GYOSON, -1,
      { MODBOSS_SPOT_GREAT_BAY_BEACH_X, MODBOSS_SPOT_GREAT_BAY_BEACH_Y, MODBOSS_SPOT_GREAT_BAY_BEACH_Z }, 420.0f },
    { SCENE_00KEIKOKU, -1,
      { MODBOSS_SPOT_FIELD_SOUTH_EAST_X, MODBOSS_SPOT_FIELD_SOUTH_EAST_Y, MODBOSS_SPOT_FIELD_SOUTH_EAST_Z }, 620.0f },
};

static UNUSED s32 ModBoss_DesignatedSpot(PlayState* play, Vec3f* near, f32 reach, f32 radius, Vec3f* centre) {
    ModBossArenaSpot* spot;
    f32 best = reach;
    f32 dist;
    s32 found = false;
    s32 i;

    for (i = 0; i < ARRAY_COUNT(sArenaSpots); i++) {
        spot = &sArenaSpots[i];
        if ((spot->sceneId != play->sceneId) || ((spot->room >= 0) && (spot->room != play->roomCtx.curRoom.num)) ||
            (spot->radius < radius)) {
            continue;
        }
        dist = Math_Vec3f_DistXZ(&spot->centre, near);
        if (dist <= best) {
            best = dist;
            *centre = spot->centre;
            found = true;
        }
    }
    return found;
}

#endif
