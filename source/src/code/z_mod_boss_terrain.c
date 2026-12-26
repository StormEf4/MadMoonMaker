/*
 * File: z_mod_boss_terrain.c
 * Description: Mod - the boss kit's part about the ground, the arena and the sky (see mod_boss_terrain.h)
 *
 * The kit's pieces about the ground, the wall round a fight and the light, in the order the header gives them.
 * Everything here is a query or runs from a boss's own update, so a time stop freezes it with the boss.
 */

#include "global.h"
#include "libc/assert.h"
#include "libc/string.h"
#include "mod_vehicle.h"
#include "mod_boss.h"
#include "mod_link.h"
#include "mod_ability.h"
#include "assets/objects/gameplay_keep/gameplay_keep.h"
#include "overlays/actors/ovl_Arms_Hook/z_arms_hook.h"

// ---------------------------------------------------------------------------------------------------------------------
// The ground

f32 ModBoss_FloorBelow(PlayState* play, Vec3f* pos, f32 above) {
    CollisionPoly* poly;
    s32 bgId;
    Vec3f probe = *pos;

    probe.y += above;
    return BgCheck_EntityRaycastFloor3(&play->colCtx, &poly, &bgId, &probe);
}

s32 ModBoss_IsDryLand(PlayState* play, Vec3f* pos) {
    WaterBox* waterBox;
    f32 waterY;
    f32 floorY = ModBoss_FloorBelow(play, pos, 80.0f);

    if (floorY <= BGCHECK_Y_MIN) {
        return false;
    }
    // A puddle is fine, the sea isn't
    return !(BgCheck_GetWaterSurfaceNoBgId(play, &play->colCtx, pos->x, pos->z, &waterY, &waterBox) &&
             (waterY > floorY + 20.0f));
}

s32 ModBoss_OpenGround(PlayState* play, Vec3f* from, Vec3f* to, f32 maxStep) {
    CollisionPoly* poly;
    s32 bgId;
    Vec3f ground;
    Vec3f chestFrom;
    Vec3f chestTo;
    Vec3f hit;

    // The ground there, looked for from as high as he could climb to
    ground.x = to->x;
    ground.y = from->y + maxStep;
    ground.z = to->z;
    ground.y = BgCheck_EntityRaycastFloor3(&play->colCtx, &poly, &bgId, &ground);
    if ((ground.y <= BGCHECK_Y_MIN) || (fabsf(ground.y - from->y) > maxStep) || !ModBoss_IsDryLand(play, &ground)) {
        return false;
    }
    // Nothing in the way: a wall, a cliff, a rise in the ground (only faces turned towards `from` count, so it can
    // start inside something)
    chestFrom = *from;
    chestFrom.y += 50.0f;
    chestTo = ground;
    chestTo.y += 50.0f;
    if (BgCheck_EntityLineTest1(&play->colCtx, &chestFrom, &chestTo, &hit, &poly, true, true, true, true, &bgId)) {
        return false;
    }
    *to = ground;
    return true;
}

// Not in a header: whether a point is inside the box round the scene's own collision
s32 BgCheck_PosInStaticBoundingBox(CollisionContext* colCtx, Vec3f* pos);

/**
 * What the floor `out->poly` (of `out->bgId`, at `out->floorY`, under `pos`) is: ModBoss_ProbeGround once it's found
 * one, and ModBossSafety for the floor Player stands on
 */
static s32 ModBoss_ClassifyGround(PlayState* play, Vec3f* pos, f32 wade, ModBossGround* out) {
    CollisionContext* colCtx = &play->colCtx;
    WaterBox* waterBox;
    s32 type;
    s32 property;

    out->normal.x = COLPOLY_GET_NORMAL(out->poly->normal.x);
    out->normal.y = COLPOLY_GET_NORMAL(out->poly->normal.y);
    out->normal.z = COLPOLY_GET_NORMAL(out->poly->normal.z);
    type = SurfaceType_GetFloorType(colCtx, out->poly, out->bgId);
    property = SurfaceType_GetFloorProperty(colCtx, out->poly, out->bgId);
    out->floorType = type;
    out->material = SurfaceType_GetMaterial(colCtx, out->poly, out->bgId);
    if ((type == FLOOR_TYPE_2) || (type == FLOOR_TYPE_3)) {
        out->flags |= MODBOSS_GROUND_HURTS;
    }
    if (type == FLOOR_TYPE_5) {
        out->flags |= MODBOSS_GROUND_ICE;
    }
    if ((type == FLOOR_TYPE_4) || (type == FLOOR_TYPE_7) || (type >= FLOOR_TYPE_12)) {
        out->flags |= MODBOSS_GROUND_SINKS;
    }
    if ((SurfaceType_GetFloorEffect(colCtx, out->poly, out->bgId) == FLOOR_EFFECT_1) || (out->normal.y < 0.7f)) {
        out->flags |= MODBOSS_GROUND_STEEP;
    }
    if (SurfaceType_IsFloorConveyor(colCtx, out->poly, out->bgId) &&
        (SurfaceType_GetConveyorSpeed(colCtx, out->poly, out->bgId) != CONVEYOR_SPEED_DISABLED)) {
        out->flags |= MODBOSS_GROUND_CONVEYOR;
    }
    if (DynaPoly_IsBgIdBgActor(out->bgId)) {
        out->flags |= MODBOSS_GROUND_MOVING;
    }
    if (SurfaceType_GetSceneExitIndex(colCtx, out->poly, out->bgId) != 0) {
        out->flags |= MODBOSS_GROUND_EXIT;
    }
    // Water over it (only water that's on in Link's room: the game's water lookup asks no other)
    if (BgCheck_GetWaterSurfaceNoBgId(play, colCtx, pos->x, pos->z, &out->waterY, &waterBox) &&
        (out->waterY > out->floorY)) {
        out->waterBox = waterBox;
        out->kind = (out->waterY > out->floorY + wade) ? MODBOSS_GROUND_DEEP : MODBOSS_GROUND_SHALLOW;
    } else {
        out->waterY = BGCHECK_Y_MIN;
        out->kind = MODBOSS_GROUND_LAND;
    }
    // Outside the scene's collision a floor found is only a platform's, or nothing real
    if (!BgCheck_PosInStaticBoundingBox(colCtx, pos)) {
        out->kind = MODBOSS_GROUND_NONE;
    }
    // The floors that void Link out (Player's own tests): the pits' floors once he falls near them, quicksand's floor
    // that's an exit with nowhere to go, and one that voids him the moment he stands on it
    if ((property == FLOOR_PROPERTY_5) || (property == FLOOR_PROPERTY_12) || (property == FLOOR_PROPERTY_13)) {
        out->kind = MODBOSS_GROUND_VOID;
    }
    if (type == FLOOR_TYPE_9) {
        out->kind = MODBOSS_GROUND_VOID_TOUCH;
    }
    return out->kind;
}

s32 ModBoss_ProbeGround(PlayState* play, Actor* forActor, Vec3f* pos, f32 above, f32 wade, ModBossGround* out) {
    Vec3f probe = *pos;

    bzero(out, sizeof(ModBossGround));
    out->normal.y = 1.0f;
    out->waterY = BGCHECK_Y_MIN;
    out->bgId = BGCHECK_SCENE;
    probe.y += above;
    // With an actor: its own platform isn't its ground, and Link's floors that only he stands on are his
    out->floorY = BgCheck_EntityRaycastFloor5(&play->colCtx, &out->poly, &out->bgId, forActor, &probe);
    if ((out->floorY <= BGCHECK_Y_MIN) || (out->poly == NULL)) {
        out->floorY = BGCHECK_Y_MIN;
        out->poly = NULL;
        return out->kind; // MODBOSS_GROUND_NONE
    }
    return ModBoss_ClassifyGround(play, pos, wade, out);
}

s32 ModBoss_IsSafeGround(ModBossGround* ground) {
    return ((ground->kind == MODBOSS_GROUND_LAND) || (ground->kind == MODBOSS_GROUND_SHALLOW)) &&
           !(ground->flags & (MODBOSS_GROUND_HURTS | MODBOSS_GROUND_STEEP | MODBOSS_GROUND_EXIT)) &&
           (ground->floorType != FLOOR_TYPE_7) && (ground->floorType != FLOOR_TYPE_12);
}

s32 ModBoss_SnapToGround(PlayState* play, Vec3f* pos, f32 up, f32 down) {
    // The floor right under it, if it's near enough: not a roof, a bridge or a balcony it's under
    f32 floorY = ModBoss_FloorBelow(play, pos, 5.0f);

    if (floorY > pos->y - down) {
        pos->y = floorY;
        return true;
    }
    // None that near: it's inside a rise, so the top of that, within reach
    floorY = ModBoss_FloorBelow(play, pos, up);
    if ((floorY > pos->y - down) && (floorY <= pos->y + up)) {
        pos->y = floorY;
        return true;
    }
    return false;
}

f32 ModBoss_CeilingAbove(PlayState* play, Vec3f* pos, f32 reach) {
    CollisionPoly* poly;
    s32 bgId;
    Vec3f from = *pos;
    Vec3f to = *pos;
    Vec3f hit;

    from.y += 1.0f;
    to.y += reach;
    // Ceilings, and floors seen from under them (a bridge, the storey above), from either side
    if (BgCheck_EntityLineTest1(&play->colCtx, &from, &to, &hit, &poly, false, true, true, false, &bgId)) {
        return hit.y;
    }
    return BGCHECK_Y_MAX;
}

f32 ModBoss_GroundBelow(PlayState* play, Vec3f* pos, f32 above) {
    f32 ceilingY = ModBoss_CeilingAbove(play, pos, above);

    if (ceilingY < BGCHECK_Y_MAX) {
        above = ceilingY - 1.0f - pos->y;
    }
    return ModBoss_FloorBelow(play, pos, above);
}

s32 ModBoss_UnderSky(PlayState* play, Vec3f* pos, f32 reach) {
    return (play->skyboxId != SKYBOX_NONE) && !play->envCtx.skyboxDisabled &&
           (ModBoss_CeilingAbove(play, pos, reach) >= BGCHECK_Y_MAX);
}

f32 ModBoss_Headroom(PlayState* play, Vec3f* pos, f32 reach) {
    f32 clear = ModBoss_CeilingAbove(play, pos, reach);
    f32 top;

    clear = (clear >= BGCHECK_Y_MAX) ? reach : clear - pos->y;
    // No sky: indoors, where a room's ceiling is often only drawn, never solid over its open floor; its walls reach it,
    // so the top of the scene's own collision (its header's box, never the lookup's, which is rounded up) is as high as
    // it goes
    if ((play->skyboxId == SKYBOX_NONE) || play->envCtx.skyboxDisabled) {
        top = play->colCtx.colHeader->maxBounds.y - pos->y;
        if (top < clear) {
            clear = top;
        }
    }
    return CLAMP(clear, 0.0f, reach);
}

s32 ModBoss_RoomForBody(PlayState* play, Vec3f* pos, f32 height, f32 room, s32 flags) {
    Vec3f to;
    s32 open = 0;
    s32 i;

    // Something that can rise over a room's walls (it flies, it's taller than them) needs a scene of one room: one
    // that goes into another room from over its loading plane never loads it (the planes are a few hundred units over
    // the ground). Something on its wheels crosses them as Link does, and so does a vehicle that flies no higher than
    // they take him (LOW), and a body that keeps to the rooms' ways there (KEEPS_ROOMS: the giant, the colossus)
    if (!(flags & (MODBOSS_BODY_GROUNDED | MODBOSS_BODY_LOW | MODBOSS_BODY_KEEPS_ROOMS)) &&
        (play->roomList.count > 1)) {
        return false;
    }
    if (ModBoss_Headroom(play, pos, height) < height) {
        return false;
    }
    for (i = 0; i < 8; i++) {
        to.x = pos->x + Math_SinS(i * 0x2000) * room;
        to.y = pos->y;
        to.z = pos->z + Math_CosS(i * 0x2000) * room;
        if (ModBoss_OpenGround(play, pos, &to, room * 0.5f)) {
            open++;
        }
    }
    return open >= 6;
}

// ---------------------------------------------------------------------------------------------------------------------
// Lines and sight

s32 ModBoss_LineBlocked(PlayState* play, Vec3f* from, Vec3f* to, Vec3f* hit, Vec3f* normal) {
    CollisionPoly* poly = NULL;
    s32 bgId;
    Vec3f at;

    // The projectiles' rules, as the game's arrows and hookshot: what they pass through (fences, grates), it does
    if (!BgCheck_ProjectileLineTest(&play->colCtx, from, to, &at, &poly, true, true, true, true, &bgId)) {
        return false;
    }
    if (hit != NULL) {
        *hit = at;
    }
    if ((normal != NULL) && (poly != NULL)) {
        normal->x = COLPOLY_GET_NORMAL(poly->normal.x);
        normal->y = COLPOLY_GET_NORMAL(poly->normal.y);
        normal->z = COLPOLY_GET_NORMAL(poly->normal.z);
    }
    return true;
}

s32 ModBoss_WallBetween(PlayState* play, Vec3f* from, Vec3f* to, Vec3f* hit) {
    return ModBoss_WallMet(play, from, to, hit, NULL, NULL);
}

s32 ModBoss_WallMet(PlayState* play, Vec3f* from, Vec3f* to, Vec3f* hit, Vec3f* normal, s32* kind) {
    CollisionPoly* poly = NULL;
    s32 bgId = BGCHECK_SCENE;
    Vec3f at;

    if (!BgCheck_EntityLineTest1(&play->colCtx, from, to, (hit != NULL) ? hit : &at, &poly, true, false, false, true,
                                 &bgId) ||
        (poly == NULL)) {
        return false;
    }
    if (normal != NULL) {
        normal->x = COLPOLY_GET_NORMAL(poly->normal.x);
        normal->y = COLPOLY_GET_NORMAL(poly->normal.y);
        normal->z = COLPOLY_GET_NORMAL(poly->normal.z);
    }
    if (kind != NULL) {
        *kind = ModLink_WallKindOf(play, poly, bgId);
    }
    return true;
}

s32 ModBoss_SceneFaceBetween(PlayState* play, Vec3f* from, Vec3f* to) {
    CollisionPoly* poly;
    s32 bgId;
    Vec3f at;

    return BgCheck_EntityLineTest1(&play->colCtx, from, to, &at, &poly, true, false, true, true, &bgId) &&
           (bgId == BGCHECK_SCENE);
}

s32 ModBoss_LineSolid(PlayState* play, Vec3f* from, Vec3f* to, Vec3f* hit) {
    CollisionPoly* poly;
    s32 bgId;
    Vec3f at;

    return BgCheck_EntityLineTest1(&play->colCtx, from, to, (hit != NULL) ? hit : &at, &poly, true, true, true, true,
                                   &bgId);
}

s32 ModBoss_CanSeePlayer(PlayState* play, Actor* boss, f32 eyeHeight, f32 range, u16 halfAngle) {
    ModBossBody body;
    Vec3f eye;

    if (boss->xyzDistToPlayerSq > SQ(range)) {
        return false;
    }
    if ((halfAngle != 0) && (halfAngle < 0x8000) &&
        ((u16)ABS_ALT((s16)(boss->yawTowardsPlayer - boss->shape.rot.y)) > halfAngle)) {
        return false;
    }
    eye = boss->world.pos;
    eye.y += eyeHeight;
    ModBoss_PlayerBody(play, &body);
    return !ModBoss_LineBlocked(play, &eye, &body.chest, NULL, NULL);
}

// Whether a line crosses the water (ModBoss_LineHitsWater) is the boss effects kit's, src/kit/mod_boss_fx.inc.c

s32 ModBoss_PlayerFooting(PlayState* play) {
    Player* player = GET_PLAYER(play);
    u32 situation;

    // Voiding out, or being put back by the game: Player takes no hits then (a knockback waits until he's back)
    if ((player->stateFlags1 & (PLAYER_STATE1_DEAD | PLAYER_STATE1_20000000)) ||
        (player->stateFlags3 & PLAYER_STATE3_10000000)) {
        return MODBOSS_FOOT_GONE;
    }
    situation = ModBoss_PlayerSituation(play);
    // Inside a body that takes his blows (the disguise mask's colossus): its feet's
    if (situation & MODBOSS_LINK_COLOSSUS) {
        return (ModVehicle_Body(play)->flags & MODVEHICLE_BODY_GROUND) ? MODBOSS_FOOT_GROUND : MODBOSS_FOOT_AIR;
    }
    if (situation & MODBOSS_LINK_DRIVING) {
        return MODBOSS_FOOT_DRIVING;
    }
    if (situation & MODBOSS_LINK_ON_EPONA) {
        return MODBOSS_FOOT_RIDING;
    }
    if (situation & MODBOSS_LINK_DIVING) {
        return MODBOSS_FOOT_DIVING;
    }
    if (situation & MODBOSS_LINK_SWIMMING) {
        return MODBOSS_FOOT_SWIMMING;
    }
    if (situation & (MODBOSS_LINK_CLIMBING | MODBOSS_LINK_HANGING)) {
        return MODBOSS_FOOT_CLIMBING;
    }
    if (situation & (MODBOSS_LINK_HOOKSHOT | MODBOSS_LINK_GLIDING)) {
        return MODBOSS_FOOT_FLYING;
    }
    if (situation & (MODBOSS_LINK_AIRBORNE | MODBOSS_LINK_GRABBED)) {
        return MODBOSS_FOOT_AIR;
    }
    return MODBOSS_FOOT_GROUND;
}

// ---------------------------------------------------------------------------------------------------------------------
// Water: a splash (ModFx_Splash) is the boss effects kit's, src/kit/mod_boss_fx.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// The arena's wall

// The arena that held Link last, and on which frame: only one holds him in a frame (two would throw him to and fro).
// Only compared, never read. Not static: the arena kit's update (src/kit/mod_boss_arena.inc.c) holds him
ModBossArena* gModBossArenaHolder;
u32 gModBossArenaHolderFrame;


// Placing, fitting, raising, updating and drawing an arena (ModBossArena_SceneWall, _OpenAlong, _Fit, _Begin,
// _LayFlames, _PlaceCircle, _SetStyle, _Ignite, _Update, _Draw, ModBoss_PlayerMover) are the arena kit's,
// src/kit/mod_boss_arena.inc.c, compiled into the boss that has one: here only what a fight or a module asks of an
// arena that's up (how far a point is inside its wall, a point kept inside it) and which arena held Link

/**
 * How far `pos` is inside the wall (negative: outside), and the nearest point of the wall to it (`edge`, at pos's
 * height)
 */
f32 ModBossArena_Nearest(ModBossArena* arena, Vec3f* pos, Vec3f* edge) {
    f32 best = SQ(BGCHECK_Y_MAX);
    s32 inside = false;
    f32 dist;
    s32 i;

    edge->y = pos->y;
    if (arena->shape == MODBOSS_ARENA_CIRCLE) {
        f32 dx = pos->x - arena->centre.x;
        f32 dz = pos->z - arena->centre.z;

        dist = sqrtf(SQ(dx) + SQ(dz));
        if (dist < 1.0f) {
            dx = 0.0f;
            dz = dist = 1.0f;
        }
        edge->x = arena->centre.x + dx * (arena->radius / dist);
        edge->z = arena->centre.z + dz * (arena->radius / dist);
        return arena->radius - dist;
    }
    for (i = 0; i < arena->numPoints; i++) {
        Vec2f* a = &arena->point[i];
        Vec2f* b = &arena->point[(i + 1) % arena->numPoints];
        f32 ex = b->x - a->x;
        f32 ez = b->z - a->z;
        f32 len2 = SQ(ex) + SQ(ez);
        f32 t = (len2 > 0.0f) ? (((pos->x - a->x) * ex + (pos->z - a->z) * ez) / len2) : 0.0f;
        f32 cx;
        f32 cz;

        // Inside: an odd number of edges crossed going one way from it (any shape, either way round)
        if (((a->z > pos->z) != (b->z > pos->z)) && (pos->x < a->x + ex * (pos->z - a->z) / ez)) {
            inside = !inside;
        }
        t = CLAMP(t, 0.0f, 1.0f);
        cx = a->x + ex * t;
        cz = a->z + ez * t;
        dist = SQ(pos->x - cx) + SQ(pos->z - cz);
        if (dist < best) {
            best = dist;
            edge->x = cx;
            edge->z = cz;
        }
    }
    dist = sqrtf(best);
    return inside ? dist : -dist;
}

f32 ModBossArena_EdgeDist(ModBossArena* arena, Vec3f* pos, s16* inwardYaw) {
    Vec3f edge;
    f32 dist = ModBossArena_Nearest(arena, pos, &edge);

    if (inwardYaw != NULL) {
        if (fabsf(dist) < 1.0f) {
            // On the wall: towards the middle
            *inwardYaw = Math_Vec3f_Yaw(pos, &arena->centre);
        } else if (dist > 0.0f) {
            *inwardYaw = Math_Vec3f_Yaw(&edge, pos);
        } else {
            *inwardYaw = Math_Vec3f_Yaw(pos, &edge);
        }
    }
    return dist;
}

s32 ModBossArena_Contains(ModBossArena* arena, Vec3f* pos, f32 margin) {
    return ModBossArena_EdgeDist(arena, pos, NULL) >= margin;
}

void ModBossArena_KeepInside(ModBossArena* arena, Vec3f* pos, f32 margin) {
    f32 dx = pos->x - arena->centre.x;
    f32 dz = pos->z - arena->centre.z;
    f32 dist = sqrtf(SQ(dx) + SQ(dz));
    f32 limit = arena->radius - margin;
    s16 inward;
    s32 i;

    if (arena->shape == MODBOSS_ARENA_CIRCLE) {
        if ((dist > limit) && (dist > 1.0f)) {
            pos->x = arena->centre.x + dx * (limit / dist);
            pos->z = arena->centre.z + dz * (limit / dist);
        }
        return;
    }
    // Back in along the way in from the nearest wall, twice (a concave corner can put it by another wall)
    for (i = 0; i < 2; i++) {
        dist = ModBossArena_EdgeDist(arena, pos, &inward);
        if (dist >= margin) {
            break;
        }
        pos->x += Math_SinS(inward) * (margin - dist);
        pos->z += Math_CosS(inward) * (margin - dist);
    }
}

f32 ModBoss_PlayerMargin(Player* player) {
    return (player->actor.scale.y > 0.015f) ? MAX(15.0f, player->actor.scale.y * 1200.0f) : 15.0f;
}

// ---------------------------------------------------------------------------------------------------------------------
// Fight spots: ModBoss_DesignatedSpot and its table (sArenaSpots) are the steer kit's, src/kit/mod_boss_steer.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Moving: steering, standing, flying, being put back

void ModSteer_Init(ModBossSteer* steer, Actor* boss, f32 radius, f32 height) {
    bzero(steer, sizeof(ModBossSteer));
    steer->radius = radius;
    steer->height = height;
    steer->maxStep = 40.0f;
    steer->avoid = MODBOSS_GROUND_HURTS | MODBOSS_GROUND_SINKS | MODBOSS_GROUND_STEEP | MODBOSS_GROUND_EXIT;
    steer->turn = 0x600;
    steer->side = 1;
    steer->gravity = boss->gravity;
    steer->heading = boss->world.rot.y;
    steer->lastGroundY = boss->world.pos.y;
}

/**
 * Whether ground `ground` is somewhere `steer`'s boss may be: safe ground (in water no deeper than its `wade`), none of
 * what it avoids. A flier only keeps off the void
 */
s32 ModBossSteer_GroundOk(ModBossSteer* steer, ModBossGround* ground) {
    if (steer->mode == MOD_STEER_FLY) {
        return (ground->kind != MODBOSS_GROUND_NONE) && (ground->kind < MODBOSS_GROUND_VOID);
    }
    return ((ground->kind == MODBOSS_GROUND_LAND) || (ground->kind == MODBOSS_GROUND_SHALLOW)) &&
           (ground->waterY <= ground->floorY + steer->wade) && !(ground->flags & steer->avoid);
}

s32 ModBoss_Steer(PlayState* play, Actor* boss, ModBossSteer* steer, s16 yaw, s16* out) {
    // The way it wants, then further and further either way (the way it last turned first, so it doesn't dither)
    static s16 sTurns[] = { 0, 0x1000, 0x2000, 0x3000, 0x4000, 0x5000, 0x6000, -0x8000 };
    CollisionPoly* poly;
    s32 bgId;
    ModBossGround ground;
    Vec3f from = boss->world.pos;
    Vec3f to;
    Vec3f ahead;
    Vec3f hit;
    f32 lookAhead = steer->radius + MAX(boss->speed * 4.0f, 30.0f);
    s32 i;
    s32 j;

    from.y += steer->height * 0.5f;
    for (i = 0; i < ARRAY_COUNT(sTurns); i++) {
        for (j = 0; j < (((sTurns[i] == 0) || (sTurns[i] == -0x8000)) ? 1 : 2); j++) {
            s16 way = yaw + ((j == 0) ? steer->side : -steer->side) * sTurns[i];

            // A wall, a cliff or a rise in the way, at its middle
            ModBoss_Offset(&to, &from, way, lookAhead + steer->radius, 0.0f, 0.0f);
            if (BgCheck_EntityLineTest1(&play->colCtx, &from, &to, &hit, &poly, true, true, false, true, &bgId)) {
                continue;
            }
            // The ground there: no drop or step too big, nothing it keeps off
            ModBoss_Offset(&ahead, &boss->world.pos, way, lookAhead, 0.0f, 0.0f);
            ModBoss_ProbeGround(play, boss, &ahead, steer->maxStep, steer->wade, &ground);
            if (!ModBossSteer_GroundOk(steer, &ground) ||
                ((steer->mode != MOD_STEER_FLY) && (fabsf(ground.floorY - boss->world.pos.y) > steer->maxStep))) {
                continue;
            }
            if ((steer->arena != NULL) && steer->arena->on &&
                !ModBossArena_Contains(steer->arena, &ahead, steer->margin)) {
                continue;
            }
            if (sTurns[i] != 0) {
                steer->side = (j == 0) ? steer->side : -steer->side;
            }
            *out = way;
            return sTurns[i] == 0;
        }
    }
    *out = yaw + 0x8000;
    return false;
}

f32 ModBoss_FlyHeight(PlayState* play, Vec3f* pos, f32 altitude, f32 clearance, f32* lastGroundY) {
    ModBossGround ground;
    Vec3f base = *pos;
    f32 target;
    f32 roof;

    // Over the ground or the water's surface (not the sea bed); over the void, the last ground it flew over
    ModBoss_ProbeGround(play, NULL, pos, altitude + clearance, 0.0f, &ground);
    if ((ground.kind == MODBOSS_GROUND_NONE) || (ground.kind >= MODBOSS_GROUND_VOID)) {
        base.y = *lastGroundY;
    } else {
        base.y = *lastGroundY = MAX(ground.floorY, ground.waterY);
    }
    target = base.y + altitude;
    // Kept under a roof
    roof = ModBoss_CeilingAbove(play, &base, altitude + clearance + 200.0f);
    if (roof < BGCHECK_Y_MAX) {
        target = MIN(target, roof - clearance);
    }
    return MAX(target, base.y + 10.0f);
}

void ModSteer_Set(ModBossSteer* steer, s32 mode, f32 speed) {
    steer->mode = mode;
    steer->speed = speed;
}

/**
 * How far the game moves an actor a frame for each unit of its velocity: Actor_UpdatePos's movement scale, the frame
 * rate's divisor halved (Actor_SetMovementScale: 1.5 at the game's 20 frames a second). Gravity is added to the
 * velocity once a frame as it is
 */
f32 ModBossSteer_MoveScale(void) {
    return MAX(R_UPDATE_RATE, 1) * 0.5f;
}

s32 ModSteer_Update(ModBossSteer* steer, PlayState* play, Actor* boss, Vec3f* target) {
    f32 dist = Math_Vec3f_DistXZ(&boss->world.pos, target);
    s16 toward = Math_Vec3f_Yaw(&boss->world.pos, target);
    s16 want = toward;
    f32 speed = steer->speed;
    s32 events = 0;

    // Out of its burrow when it's told anything else: seen and aimed at again
    if (steer->underground && (steer->mode != MOD_STEER_BURROW)) {
        steer->underground = false;
        boss->flags |= ACTOR_FLAG_ATTENTION_ENABLED;
        events |= MOD_STEER_EV_SURFACED;
    }
    if (steer->mode != MOD_STEER_LEAP) {
        boss->gravity = (steer->mode == MOD_STEER_FLY) ? 0.0f : steer->gravity;
    }
    switch (steer->mode) {
        case MOD_STEER_STAND:
            speed = 0.0f;
            break;

        case MOD_STEER_CHASE:
        case MOD_STEER_BURROW:
        case MOD_STEER_FLY:
            if (dist < steer->nearDist) {
                speed = 0.0f;
            }
            break;

        case MOD_STEER_FLEE:
            want = toward + 0x8000;
            break;

        case MOD_STEER_KEEP_RANGE:
        case MOD_STEER_CIRCLE:
            // Too far: in; too near: out; between, round it (and a little in or out, keeping to the middle of the band)
            if ((dist > steer->farDist) && (steer->mode == MOD_STEER_KEEP_RANGE)) {
                want = toward;
            } else if ((dist < steer->nearDist) && (steer->mode == MOD_STEER_KEEP_RANGE)) {
                want = toward + 0x8000;
            } else {
                want = toward + steer->side * ((dist > (steer->nearDist + steer->farDist) * 0.5f) ? 0x3000 : 0x5000);
            }
            break;

        case MOD_STEER_CHARGE:
            want = steer->heading;
            if ((boss->bgCheckFlags & BGCHECKFLAG_WALL) || (steer->timer <= 0)) {
                // Into a wall (its opening) or run out
                events |= (steer->timer > 0) ? MOD_STEER_EV_WALL : 0;
                steer->mode = MOD_STEER_STAND;
                speed = 0.0f;
            }
            break;

        case MOD_STEER_LEAP:
            // In the air on its arc until it lands. Its frames left, it goes the rest of the way to its spot along the
            // ground evenly (however it began: the frame it was told to leap, or the next), so its last frame of them
            // ends over the spot; past them it comes straight down there, never on past it at the leap's speed
            if (steer->timer > 0) {
                f32 left = Math_Vec3f_DistXZ(&boss->world.pos, &steer->target);

                // (Its heading kept once it's over the spot: no way to it to face then)
                if (left > 1.0f) {
                    steer->heading = Math_Vec3f_Yaw(&boss->world.pos, &steer->target);
                }
                boss->world.rot.y = boss->shape.rot.y = steer->heading;
                boss->speed = left / (steer->timer * ModBossSteer_MoveScale());
            } else {
                boss->speed = 0.0f;
            }
            steer->timer--;
            if (!(boss->bgCheckFlags & BGCHECKFLAG_GROUND) && (steer->timer <= -MODBOSS_LEAP_LATE)) {
                // No ground came under it in time (a hole, a ledge it missed): set down on its spot's ground, where it
                // was sent (ModSteer_CanStandAt's)
                Vec3f spot = steer->target;

                if (ModBoss_SnapToGround(play, &spot, 200.0f, 400.0f)) {
                    boss->world.pos = boss->prevPos = spot;
                }
                boss->velocity.y = 0.0f;
            }
            if ((boss->bgCheckFlags & BGCHECKFLAG_GROUND) || (steer->timer <= -MODBOSS_LEAP_LATE)) {
                events |= MOD_STEER_EV_LANDED;
                steer->mode = MOD_STEER_STAND;
                boss->speed = 0.0f;
                boss->gravity = steer->gravity;
            }
            return events;
    }
    DECR(steer->timer);
    if (steer->mode == MOD_STEER_BURROW) {
        if (!steer->underground) {
            // Under the ground: nothing locks on to it or aims at it
            steer->underground = true;
            boss->flags &= ~ACTOR_FLAG_ATTENTION_ENABLED;
        }
        if ((play->gameplayFrames % 4) == 0) {
            Actor_SpawnFloorDustRing(play, boss, &boss->world.pos, steer->radius, 2, 4.0f, 100, 10, false);
        }
    }
    if (steer->mode == MOD_STEER_FLY) {
        f32 y = ModBoss_FlyHeight(play, &boss->world.pos, steer->altitude, steer->height, &steer->lastGroundY);

        boss->velocity.y = CLAMP((y - boss->world.pos.y) * 0.1f, -8.0f, 8.0f);
    }
    // The way it can go: felt for every 4 frames, and at once on a wall
    if (speed > 0.0f) {
        if ((boss->bgCheckFlags & BGCHECKFLAG_WALL) || ((play->gameplayFrames % 4) == 0)) {
            if (!ModBoss_Steer(play, boss, steer, want, &steer->heading) && (steer->mode == MOD_STEER_CHARGE)) {
                events |= MOD_STEER_EV_WALL;
                steer->mode = MOD_STEER_STAND;
                speed = 0.0f;
            } else if ((steer->mode == MOD_STEER_KEEP_RANGE) || (steer->mode == MOD_STEER_CIRCLE)) {
                // Turned off its way round: the other way round next time
                if (steer->heading != want) {
                    steer->side = -steer->side;
                }
            }
        }
        Math_ApproachS(&boss->world.rot.y, steer->heading, 3, steer->turn);
    }
    Math_ApproachF(&boss->speed, speed, 0.4f, MAX(speed * 0.2f, 0.5f));
    return events;
}

// ModSteer_CanStandAt, _Charge, _Leap and ModHome_Update are the steer kit's, src/kit/mod_boss_steer.inc.c, and so is
// ModBoss_RoomToStand

// ---------------------------------------------------------------------------------------------------------------------
// Link's safety: pits and the void

// Where a void-out brings Link back while a fight wants it (ModBoss_SetRespawn): the point as it was before, and the
// fight's own as it was written
static u8 sRespawnOn;
static RespawnData sRespawnBefore;
static RespawnData sRespawnOurs;

void ModBossSafety_Init(ModBossSafety* safety) {
    bzero(safety, sizeof(ModBossSafety));
    safety->damage = 0x08;
}

/**
 * Whether Link, as he is, goes under in deep water and is lost (a Goron sinks, the fire power's curse): the game
 * voids him out at once there, so the only help is to keep him from walking in. A Deku skims it, or is put back on his
 * last ground by the game itself
 */
static s32 ModBossSafety_Sinks(PlayState* play) {
    return !ModBoss_LinkCanSwim(play) && (GET_PLAYER(play)->transformation != PLAYER_FORM_DEKU);
}

// How far ahead a thrown Link's own way is looked at, in frames of the way he went this frame
#define SAFETY_THROWN_FRAMES 3

/**
 * A blow throwing Link (Player's own knockback: a collider's hit, a guard's recoil, the kit's strikes too) never carries
 * him onto a loading zone mid-fight: the game takes an exit the frame he's over one, on the ground or low in the air,
 * which no catch can undo. Player has already moved and made his exit test this frame, so it looks where this frame's
 * way takes him on, frame by frame, and stops him short (his own walking is left alone: walking out is his to choose)
 */
static void ModBossSafety_KeepOffExits(PlayState* play, Player* player) {
    Vec3f* pos = &player->actor.world.pos;
    Vec3f ahead;
    ModBossGround ground;
    f32 dx = pos->x - player->actor.prevPos.x;
    f32 dz = pos->z - player->actor.prevPos.z;
    s32 i;

    // Thrown: every knockback of Player's sets 4000000 (knocked down 3_2 too), and a guard's recoil moves him backwards
    if (!((player->stateFlags1 & PLAYER_STATE1_4000000) || (player->stateFlags3 & PLAYER_STATE3_2) ||
          (player->speedXZ < 0.0f)) ||
        ((SQ(dx) + SQ(dz)) < SQ(1.0f))) {
        return;
    }
    for (i = 1; i <= SAFETY_THROWN_FRAMES; i++) {
        ahead.x = pos->x + dx * i;
        ahead.y = pos->y;
        ahead.z = pos->z + dz * i;
        ModBoss_ProbeGround(play, &player->actor, &ahead, 40.0f, player->ageProperties->unk_2C, &ground);
        if (ground.flags & MODBOSS_GROUND_EXIT) {
            pos->x = player->actor.prevPos.x;
            pos->z = player->actor.prevPos.z;
            player->speedXZ = 0.0f;
            player->actor.speed = 0.0f;
            return;
        }
    }
}

s32 ModBossSafety_Update(ModBossSafety* safety, PlayState* play, Actor* boss, ModBossArena* arena) {
    Player* player = GET_PLAYER(play);
    Vec3f* pos = &player->actor.world.pos;
    ModBossGround ground;
    f32 margin;
    s32 property = player->floorProperty;
    s32 voidBelow;
    s32 sinks = ModBossSafety_Sinks(play);

    // Nothing while a scene change is on, a cutscene has him, he's dead, being voided out or put back by the game
    // (moving him then can't stop it: Player's void-out has begun), on Epona or at the wheel
    if ((play->transitionTrigger != TRANS_TRIGGER_OFF) || (play->transitionMode != TRANS_MODE_OFF) ||
        (player->csAction != PLAYER_CSACTION_NONE) ||
        (player->stateFlags1 & (PLAYER_STATE1_DEAD | PLAYER_STATE1_20000000 | PLAYER_STATE1_80000000 |
                                PLAYER_STATE1_800000)) ||
        (player->stateFlags3 & PLAYER_STATE3_10000000) || ModLink_Seated(player)) {
        return false;
    }
    ModBossSafety_KeepOffExits(play, player);
    if (player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) {
        // Where he stands, from Player's own floor (his own floors too): kept as his safe spot if it's the scene's own
        // ground (no platform that can move off), safe, still and not under water, inside the arena
        bzero(&ground, sizeof(ModBossGround));
        ground.poly = player->actor.floorPoly;
        ground.bgId = player->actor.floorBgId;
        ground.floorY = player->actor.floorHeight;
        if ((ground.poly != NULL) && (ground.bgId == BGCHECK_SCENE) &&
            (ModBoss_ClassifyGround(play, pos, 24.0f, &ground) == MODBOSS_GROUND_LAND) &&
            ModBoss_IsSafeGround(&ground) && !(ground.flags & MODBOSS_GROUND_CONVEYOR) && (ground.normal.y > 0.5f) &&
            ((arena == NULL) || !arena->on || ModBossArena_Contains(arena, pos, 30.0f))) {
            safety->safePos = *pos;
            safety->safeYaw = player->actor.shape.rot.y;
            safety->valid = true;
        }
        // The edge guard: Player has already moved and made his own void and exit tests this frame, so it looks where
        // he's going, three frames on. Deep water for a Link who sinks in it always; a pit, the void or an exit only
        // when the boss asks
        if (sinks || safety->edgeGuard) {
            Vec3f ahead;

            ahead.x = pos->x + Math_SinS(player->actor.world.rot.y) * player->speedXZ * 3.0f;
            ahead.y = pos->y;
            ahead.z = pos->z + Math_CosS(player->actor.world.rot.y) * player->speedXZ * 3.0f;
            ModBoss_ProbeGround(play, &player->actor, &ahead, 40.0f, player->ageProperties->unk_2C, &ground);
            if ((sinks && (ground.kind == MODBOSS_GROUND_DEEP)) ||
                (safety->edgeGuard && ((ground.kind == MODBOSS_GROUND_NONE) || (ground.kind >= MODBOSS_GROUND_VOID) ||
                                       (ground.flags & MODBOSS_GROUND_EXIT)))) {
                pos->x = player->actor.prevPos.x;
                pos->z = player->actor.prevPos.z;
                player->speedXZ = 0.0f;
            }
        }
        return false;
    }
    if (!safety->valid || (player->actor.velocity.y >= 0.0f) ||
        (player->stateFlags3 & (PLAYER_STATE3_FLYING_WITH_HOOKSHOT | PLAYER_STATE3_1000000))) {
        return false;
    }
    // Falling. Player voids him out once he's under 100 over a pit's floor or has fallen 400, or under -4000, and
    // that can't be undone, so he's caught a few frames before (bosses update after Player: one frame late at most)
    margin = 2.0f * fabsf(player->actor.velocity.y) + 20.0f;
    voidBelow = (player->actor.floorHeight <= BGCHECK_Y_MIN + 1.0f) || (property == FLOOR_PROPERTY_5) ||
                (property == FLOOR_PROPERTY_12) || (property == FLOOR_PROPERTY_13);
    ModBoss_ProbeGround(play, &player->actor, pos, 0.0f, player->ageProperties->unk_2C, &ground);
    if (!(voidBelow && (((pos->y - player->actor.floorHeight) < 100.0f + margin) ||
                        (player->fallDistance > 400.0f - margin) || (pos->y < -4000.0f + margin))) &&
        !((ground.flags & MODBOSS_GROUND_EXIT) && ((pos->y - ground.floorY) < 100.0f + margin)) &&
        !(sinks && (ground.kind == MODBOSS_GROUND_DEEP) && ((pos->y - ground.waterY) < margin))) {
        return false;
    }
    // Caught: back on his last safe ground (no fall from there), hurt a little, with the void's own sound
    ModBoss_EndHookshot(play, NULL);
    ModBoss_MovePlayer(play, &safety->safePos, safety->safeYaw);
    ModBoss_DamagePlayer(play, safety->damage);
    Audio_PlaySfx(NA_SE_OC_ABYSS);
    return true;
}

void ModBoss_SetRespawn(PlayState* play, Vec3f* pos, s16 yaw) {
    if (!sRespawnOn) {
        sRespawnBefore = gSaveContext.respawn[RESPAWN_MODE_DOWN];
        sRespawnOn = true;
    }
    Play_SetRespawnData(play, RESPAWN_MODE_DOWN, gSaveContext.save.entrance, play->roomCtx.curRoom.num,
                        PLAYER_PARAMS(0xFF, PLAYER_START_MODE_B), pos, yaw);
    sRespawnOurs = gSaveContext.respawn[RESPAWN_MODE_DOWN];
}

void ModBoss_ClearRespawn(PlayState* play) {
    RespawnData* down = &gSaveContext.respawn[RESPAWN_MODE_DOWN];

    // While the scene is being taken down it stays: a void-out on the way out brings Link back to the fight
    if (!sRespawnOn || !play->state.running) {
        return;
    }
    // Only if it's still the fight's (a door or a room since writes its own)
    if ((down->entrance == sRespawnOurs.entrance) && (down->roomIndex == sRespawnOurs.roomIndex) &&
        (down->pos.x == sRespawnOurs.pos.x) && (down->pos.y == sRespawnOurs.pos.y) &&
        (down->pos.z == sRespawnOurs.pos.z)) {
        *down = sRespawnBefore;
    }
    sRespawnOn = false;
}

// ---------------------------------------------------------------------------------------------------------------------
// The sky

void ModBoss_TintSkyEx(PlayState* play, ModBossSkyTint* tint, f32 amount) {
    s32 i;

    for (i = 0; i < 3; i++) {
        play->envCtx.adjLightSettings.ambientColor[i] = (s16)(tint->ambient[i] * amount);
        play->envCtx.adjLightSettings.light1Color[i] = (s16)(tint->light[i] * amount);
        play->envCtx.adjLightSettings.fogColor[i] = (s16)(tint->fog[i] * amount);
    }
    play->envCtx.adjLightSettings.fogNear = (s16)(tint->fogNear * amount);
}

void ModBoss_TintSky(PlayState* play, s16 r, s16 g, s16 b, f32 amount) {
    ModBossSkyTint tint;

    tint.ambient[0] = tint.light[0] = tint.fog[0] = r;
    tint.ambient[1] = tint.light[1] = tint.fog[1] = g;
    tint.ambient[2] = tint.light[2] = tint.fog[2] = b;
    tint.fogNear = -80;
    ModBoss_TintSkyEx(play, &tint, amount);
}

void ModBoss_ClearSky(PlayState* play) {
    ModBoss_TintSky(play, 0, 0, 0, 0.0f);
}

// The weather (ModBossWeather): how fast it comes in, and the Song of Storms' rain held under 60 (60 waters soft soil,
// and the beans sprout) and even (the rain steps towards it by 2)
#define WEATHER_BLEND 0.03f
#define WEATHER_RAIN_MAX 58
// The snow maker (Object_Kankyo) in its snow kind
#define WEATHER_SNOW_PARAMS 1

static_assert(sizeof(AdjLightSettings) == sizeof(((ModBossWeather*)0)->savedLight), "the light's offsets are 14 s16");
static_assert(PRECIP_MAX == ARRAY_COUNT(((ModBossWeather*)0)->savedPrecip), "five kinds of precipitation");

void ModBoss_SeeFar(PlayState* play, s16 zFar) {
    s16 need = zFar - play->envCtx.lightSettings.zFar;

    // Never past the furthest the game draws, and never nearer than it is (another feature may want it further)
    need = MIN(need, ENV_ZFAR_MAX - play->envCtx.lightSettings.zFar);
    if (zFar == 0) {
        play->envCtx.adjLightSettings.zFar = 0;
    } else if (play->envCtx.adjLightSettings.zFar < need) {
        play->envCtx.adjLightSettings.zFar = need;
    }
}

/**
 * Whether `actor` (a pointer kept, perhaps gone) is still in the scene's list as a snow maker
 */
static s32 ModBossWeather_SnowMakerHere(PlayState* play, Actor* actor) {
    Actor* it = play->actorCtx.actorLists[ACTORCAT_ITEMACTION].first;

    for (; it != NULL; it = it->next) {
        if ((it == actor) && (it->id == ACTOR_OBJECT_KANKYO) && (it->update != NULL)) {
            return true;
        }
    }
    return false;
}

/**
 * The Song of Storms' own storm (EnOkarinaEffect: the song sets its rain to 60 and counts it down, every 4 frames, to
 * none, where it ends) ended as the kit's rain takes its place: under the kit's rain held every frame it would never
 * reach its end, staying loaded (about 9 KB) the whole fight, and its 60 waters soft soil. Its storm's sounds stop with
 * it unless the kit's storm has its own
 */
static void ModBossWeather_TakeSongStorm(ModBossWeather* weather, PlayState* play) {
    Actor* it = play->actorCtx.actorLists[ACTORCAT_ITEMACTION].first;

    for (; it != NULL; it = it->next) {
        if ((it->id == ACTOR_EN_OKARINA_EFFECT) && (it->update != NULL)) {
            Actor_Kill(it);
            if (!weather->storm && (play->envCtx.precipitation[PRECIP_SOS_MAX] > 8)) {
                Environment_StopStormNatureAmbience(play);
            }
        }
    }
}

void ModBossWeather_Start(ModBossWeather* weather, PlayState* play) {
    if (weather->on) {
        return;
    }
    weather->on = true;
    weather->blend = 0.0f;
    weather->timer = weather->lightningEvery;
    memcpy(weather->savedPrecip, play->envCtx.precipitation, sizeof(weather->savedPrecip));
    weather->savedSandstorm = play->envCtx.sandstormState;
    memcpy(weather->savedLight, &play->envCtx.adjLightSettings, sizeof(weather->savedLight));
    // In the middle of a flash, the light it found has the flash in it
    if (gLightningStrike.state != LIGHTNING_STRIKE_WAIT) {
        weather->savedLight[0] = weather->savedLight[1] = weather->savedLight[2] = 0;
    }
}

/**
 * One of the light's offsets: `saved` (the scene's own), and on top of it the tint's (`tint`, by the weather's
 * tintAmount) and the channel's own (`own`), blended in over the kit's second, or (`ease`) eased towards from where it
 * is, that much of the way a frame and at least a step
 */
static void ModBossWeather_Light(ModBossWeather* weather, s16* value, s16 saved, s16 tint, s32 own) {
    s32 target;
    s32 step;

    if (weather->ease <= 0.0f) {
        *value = saved + (s16)(tint * (weather->blend * weather->tintAmount)) + (s16)(own * weather->blend);
        return;
    }
    target = saved + (s32)(tint * weather->tintAmount) + own;
    step = (s32)((target - *value) * weather->ease);
    if ((step == 0) && (target != *value)) {
        step = (target > *value) ? 1 : -1;
    }
    *value += step;
}

void ModBossWeather_Update(ModBossWeather* weather, PlayState* play) {
    AdjLightSettings* adj = &play->envCtx.adjLightSettings;
    AdjLightSettings* saved = (AdjLightSettings*)weather->savedLight;
    s32 i;

    if (!weather->on) {
        return;
    }
    Math_StepToF(&weather->blend, 1.0f, WEATHER_BLEND);
    // Rain, the Song of Storms' kind (drawn under any sky), held every frame, and the storm's sounds with it. The
    // song's own storm (a boss it brought: the second boss) is taken over as the rain comes in: never at least 2 while
    // it's on, so it never stops being drawn as the blend begins (the drops on screen step on towards it by 2 every 8
    // frames)
    if (weather->rain != 0) {
        if (!weather->rainOn) {
            weather->rainOn = true;
            ModBossWeather_TakeSongStorm(weather, play);
        }
        play->envCtx.precipitation[PRECIP_SOS_MAX] =
            MAX((u8)(MIN(weather->rain, WEATHER_RAIN_MAX) * weather->blend) & ~1, 2);
    }
    if ((weather->rain != 0) && weather->storm && !weather->stormOn) {
        Environment_PlayStormNatureAmbience(play);
        weather->stormOn = true;
    }
    // Snow, drawn by a snow maker: the scene's own if it has one, else one brought in (and taken away at the end)
    if (weather->snow != 0) {
        if ((weather->snowMaker == NULL) && (Actor_FindNearby(play, &GET_PLAYER(play)->actor, ACTOR_OBJECT_KANKYO,
                                                              ACTORCAT_ITEMACTION, BGCHECK_Y_MAX) == NULL)) {
            weather->snowMaker = Actor_Spawn(&play->actorCtx, play, ACTOR_OBJECT_KANKYO, 0.0f, 0.0f, 0.0f, 0, 0, 0,
                                             WEATHER_SNOW_PARAMS);
        }
        play->envCtx.precipitation[PRECIP_SNOW_MAX] = weather->snow * weather->blend;
    }
    if (weather->sandstorm && (play->envCtx.sandstormState != SANDSTORM_ACTIVE)) {
        play->envCtx.sandstormState = SANDSTORM_ACTIVE;
    }
    // The light: the boss's offsets on top of what the scene had (Tatl's fog in a dark room is overridden meanwhile).
    // Blended in (a boss's), or eased towards from where it is (a module's, `ease`)
    for (i = 0; i < 3; i++) {
        ModBossWeather_Light(weather, &adj->ambientColor[i], saved->ambientColor[i], weather->tint[i],
                             weather->ambient[i]);
        ModBossWeather_Light(weather, &adj->light1Color[i], saved->light1Color[i], weather->tint[i],
                             weather->light1[i]);
        if (weather->fogSet) {
            // The fog's colour itself, whatever the scene's is now
            ModBossWeather_Light(weather, &adj->fogColor[i], saved->fogColor[i], 0,
                                 weather->fog[i] - play->envCtx.lightSettings.fogColor[i] - saved->fogColor[i]);
        } else {
            ModBossWeather_Light(weather, &adj->fogColor[i], saved->fogColor[i], weather->tint[i], weather->fog[i]);
        }
    }
    ModBossWeather_Light(weather, &adj->fogNear, saved->fogNear, 0, weather->fogNear);
    if (weather->zFar != 0) {
        ModBoss_SeeFar(play, weather->zFar);
    }
    // Lightning on its own clock, which freezes with the boss: the sky's own flash, once a strike, never the game's
    // storm (its strikes would go on in stopped time). Not under a roof
    if ((weather->lightningEvery > 0) && (--weather->timer <= 0)) {
        weather->timer = weather->lightningEvery + (s16)Rand_S16Offset(0, weather->lightningEvery / 2);
        if (ModBoss_UnderSky(play, &GET_PLAYER(play)->actor.world.pos, 1000.0f)) {
            ModBoss_FlashLightning(play);
        }
    }
}

void ModBossWeather_End(ModBossWeather* weather, PlayState* play) {
    if (!weather->on) {
        return;
    }
    weather->on = false;
    // While the scene is being taken down the next one sets up its own (its environment, its actors)
    if (!play->state.running) {
        return;
    }
    // (The Song of Storms' rain is never the scene's own: none once the boss's is over, the song's taken over with it)
    if (weather->rainOn) {
        play->envCtx.precipitation[PRECIP_SOS_MAX] = 0;
        weather->rainOn = false;
    }
    play->envCtx.precipitation[PRECIP_SNOW_MAX] = weather->savedPrecip[PRECIP_SNOW_MAX];
    if (weather->stormOn) {
        Environment_StopStormNatureAmbience(play);
        weather->stormOn = false;
    }
    if (weather->snowMaker != NULL) {
        if (ModBossWeather_SnowMakerHere(play, weather->snowMaker)) {
            Actor_Kill(weather->snowMaker);
        }
        play->envCtx.precipitation[PRECIP_SNOW_CUR] = weather->savedPrecip[PRECIP_SNOW_CUR];
        weather->snowMaker = NULL;
    }
    if (weather->sandstorm) {
        play->envCtx.sandstormState =
            (weather->savedSandstorm == SANDSTORM_OFF) ? SANDSTORM_DISSIPATE : weather->savedSandstorm;
    }
    memcpy(&play->envCtx.adjLightSettings, weather->savedLight, sizeof(weather->savedLight));
}

void ModBossWeather_Forget(ModBossWeather* weather) {
    weather->on = false;
    weather->rainOn = false;
    weather->stormOn = false;
    weather->snowMaker = NULL;
}

// ---------------------------------------------------------------------------------------------------------------------

void ModBossTerrain_OnSceneStart(PlayState* play) {
    gModBossArenaHolder = NULL;
    gModBossArenaHolderFrame = 0;
    // A void-out's point the fight set is left as it is (Link came back to it, perhaps): the game writes its own at the
    // next door or room
    sRespawnOn = false;
}
