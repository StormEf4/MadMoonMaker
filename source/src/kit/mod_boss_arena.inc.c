/*
 * File: mod_boss_arena.inc.c
 * Description: Mod - the boss kit's overlay kit for an arena: its wall placed, fitted to its ground, lit, risen, holding
 * Link and drawn (ModBossArena, mod_boss_terrain.h)
 *
 * ModBossArena_PlaceCircle, _PlaceBox, _PlacePolygon, _Fit, _Ignite, _SetStyle, _Update and _Draw, and the pieces they
 * build on (_SceneWall, _OpenAlong, _Begin, _LayFlames, ModBoss_PlayerMover), compiled into the boss's own overlay (its C
 * file includes mod_boss.h, then this file: #include "kit/mod_boss_arena.inc.c"): the overlay-kit rule (CLAUDE.md, "Code
 * and memory"), so they cost the code segment nothing, and two overlays that include them never define one symbol.
 * UNUSED: what a boss doesn't call costs it little (IDO keeps an 8-byte stub of a static function nothing calls). The
 * arena's state is the boss's own ModBossArena; what the fight and the modules ask of an arena that's up (how far a point
 * is inside it, a point kept inside it, ModBossArena_Nearest, _EdgeDist, _Contains, _KeepInside) and which arena held
 * Link this frame (gModBossArenaHolder: only one holds him in a frame, whichever boss's it is) stay the code segment's
 * (z_mod_boss_terrain.c). The room's own walls (ModBossArena_PlaceWalls) are the room kit's, src/kit/mod_boss_room.inc.c,
 * which includes this file first.
 *
 * A time stop wins: each is called from the boss's own update, Init or draw, frozen with it.
 */

#ifndef MOD_BOSS_ARENA_INC_C
#define MOD_BOSS_ARENA_INC_C

#include "global.h"
#include "mod_boss.h"
#include "mod_vehicle.h"
#include "mod_link.h"
#include "assets/objects/gameplay_keep/gameplay_keep.h"

// ---------------------------------------------------------------------------------------------------------------------
// The arena itself: placed, fitted to its ground, risen, burning, holding Link, drawn (its state the boss's ModBossArena;
// which arena held Link this frame the code segment's, gModBossArenaHolder)

// The wall of fire
#define ARENA_FLAME_SCALE 0.024f // 384 tall (MODBOSS_FLAME_HEIGHT x it), flickering 15% either way
#define ARENA_IGNITE_RISE 8 // Frames a flame takes to rise once it's caught (ModBossArena_Ignite)
#define ARENA_BURN_DAMAGE 0x08 // Half a heart
#define ARENA_THROW 14.0f

// Fitting an arena to its ground (ModBossArena_Fit): the ways out measured, the height they're measured at, how far the
// ground at its edge may be under its middle's, the moves it gets, and the least of its size it may shrink to
#define FIT_WAYS MODBOSS_ARENA_FIT_WAYS
// What it's fitted for: walls at its fighters' chest, ground within a step of its middle's height. Link's by default; a
// boss fought by something bigger defines MODBOSS_ARENA_FIT_CHEST and _STEP before it includes this file (the Moon's:
// Link's colossus, 640 tall, stepping over what would wall Link in)
#ifndef MODBOSS_ARENA_FIT_CHEST
#define MODBOSS_ARENA_FIT_CHEST 50.0f
#endif
#ifndef MODBOSS_ARENA_FIT_STEP
#define MODBOSS_ARENA_FIT_STEP 120.0f
#endif
#define FIT_CHEST MODBOSS_ARENA_FIT_CHEST
#define FIT_STEP MODBOSS_ARENA_FIT_STEP
#define FIT_MOVES 3
#define FIT_LEAST MODBOSS_ARENA_FIT_LEAST

// Not in a header: the game's line test, asked here of the scene's own collision only (no BGCHECK_CHECK_DYNA)
s32 BgCheck_CheckLineImpl(CollisionContext* colCtx, u16 xpFlags1, u16 xpFlags2, Vec3f* posA, Vec3f* posB,
                          Vec3f* posResult, CollisionPoly** outPoly, s32* outBgId, Actor* actor, f32 checkDist,
                          u32 bccFlags);

/**
 * The first wall of the scene's own between `from` and `to` (faces turned towards `from`), where it is in `hit`. An
 * actor's collision (a gate, a block, a vehicle) isn't the edge of anything, and never hides a wall behind it
 */
static UNUSED s32 ModBossArena_SceneWall(PlayState* play, Vec3f* from, Vec3f* to, Vec3f* hit) {
    CollisionPoly* poly;
    s32 bgId;

    return BgCheck_CheckLineImpl(&play->colCtx, COLPOLY_IGNORE_ENTITY, COLPOLY_IGNORE_NONE, from, to, hit, &poly, &bgId,
                                 NULL, 1.0f, BGCHECK_CHECK_WALL | BGCHECK_CHECK_ONE_FACE);
}

/**
 * How far out from `centre` along `yaw` (up to `radius`) the ground is open: as far as the first wall of the scene's own
 * at chest height, and only as far as there's ground near the middle's height (none, or a drop: the edge of the
 * playable area)
 */
static UNUSED f32 ModBossArena_OpenAlong(PlayState* play, Vec3f* centre, s16 yaw, f32 radius) {
    Vec3f from = *centre;
    Vec3f to;
    Vec3f hit;
    Vec3f probe;
    f32 open = radius;
    f32 floorY;
    f32 d;
    s32 k;

    from.y += FIT_CHEST;
    ModBoss_Offset(&to, &from, yaw, radius, 0.0f, 0.0f);
    if (ModBossArena_SceneWall(play, &from, &to, &hit)) {
        open = Math_Vec3f_DistXZ(&from, &hit);
    }
    // The ground a half, three quarters and all of the way out (as far as the wall)
    for (k = 2; k <= 4; k++) {
        d = radius * k / 4.0f;
        if (d > open) {
            break;
        }
        ModBoss_Offset(&probe, centre, yaw, d, 0.0f, 0.0f);
        floorY = ModBoss_FloorBelow(play, &probe, FIT_STEP);
        if ((floorY <= BGCHECK_Y_MIN) || (floorY < centre->y - FIT_STEP)) {
            open = radius * (k - 1) / 4.0f;
            break;
        }
    }
    return open;
}

/**
 * The arena about to be placed round `centre`, `radius` across, fitted to its ground (no arena is ever half outside the
 * playable area: past a wall, over a drop or off the world's edge): moved away from the sides it's short of ground on
 * (half as far as it's short each time, never through a wall of the scene's or over a gap), up to FIT_MOVES times, and
 * where it had the most room of all the places it tried, shrunk to the ground there is (not under FIT_LEAST of its
 * size). True if it fits, shrunk or not; false if it still doesn't at FIT_LEAST: as good as it gets
 */
static UNUSED s32 ModBossArena_Fit(PlayState* play, Vec3f* centre, f32* radius) {
    Vec3f best = *centre;
    Vec3f from;
    Vec3f to;
    Vec3f hit;
    Vec3f probe;
    f32 bestShortest = -1.0f;
    f32 shortest;
    f32 pushX;
    f32 pushZ;
    f32 len;
    f32 open;
    f32 step;
    f32 fit;
    f32 floorY = 0.0f;
    s32 fits;
    s32 moves;
    s32 gap;
    s32 i;
    s32 k;

    for (moves = 0; true; moves++) {
        shortest = *radius;
        pushX = pushZ = 0.0f;
        for (i = 0; i < FIT_WAYS; i++) {
            s16 yaw = (s16)(i * (0x10000 / FIT_WAYS));

            open = ModBossArena_OpenAlong(play, centre, yaw, *radius);
            if (open < *radius - 1.0f) {
                pushX -= Math_SinS(yaw) * (*radius - open);
                pushZ -= Math_CosS(yaw) * (*radius - open);
            }
            shortest = MIN(shortest, open);
        }
        if (shortest >= *radius - 1.0f) {
            return true;
        }
        if (shortest > bestShortest) {
            bestShortest = shortest;
            best = *centre;
        }
        len = sqrtf(SQ(pushX) + SQ(pushZ));
        if ((moves >= FIT_MOVES) || (len < 1.0f)) {
            break;
        }
        // Away from the short sides, half as far as it's short (a narrow strip would only throw it from side to side):
        // never through a wall, and only over ground near the middle's height, at the move's middle and its end
        step = (*radius - shortest) * 0.5f + 10.0f;
        from = *centre;
        from.y += FIT_CHEST;
        to.x = from.x + pushX / len * step;
        to.y = from.y;
        to.z = from.z + pushZ / len * step;
        if (ModBossArena_SceneWall(play, &from, &to, &hit)) {
            break;
        }
        gap = false;
        for (k = 1; k <= 2; k++) {
            probe.x = centre->x + pushX / len * step * k / 2.0f;
            probe.y = centre->y;
            probe.z = centre->z + pushZ / len * step * k / 2.0f;
            floorY = ModBoss_FloorBelow(play, &probe, FIT_STEP);
            if ((floorY <= BGCHECK_Y_MIN) || (fabsf(floorY - centre->y) > FIT_STEP)) {
                gap = true;
                break;
            }
        }
        if (gap) {
            break;
        }
        centre->x = probe.x;
        centre->y = floorY;
        centre->z = probe.z;
    }
    // Shrunk to the ground there is, where it had the most
    *centre = best;
    fit = bestShortest - 10.0f;
    fits = fit >= *radius * FIT_LEAST;
    *radius = MAX(fit, *radius * FIT_LEAST);
    return fits;
}

static UNUSED void ModBossArena_SetStyle(ModBossArena* arena, s32 style) {
    // Each style's colours (prim, then env), and whether touching it hurts
    static u8 sColours[][6] = {
        { 255, 220, 60, 255, 40, 0 },    // Fire
        { 230, 220, 255, 120, 60, 255 }, // Shock: the bolts'
        { 210, 150, 255, 70, 0, 140 },   // Dark: the orbs'
        { 200, 230, 255, 60, 120, 255 }, // Water
        { 0, 0, 0, 0, 0, 0 },            // Invisible
    };
    s32 i;

    arena->style = style;
    for (i = 0; i < 3; i++) {
        arena->prim[i] = sColours[style][i];
        arena->env[i] = sColours[style][3 + i];
    }
    arena->damage = ((style == MODBOSS_ARENA_FIRE) || (style == MODBOSS_ARENA_SHOCK)) ? ARENA_BURN_DAMAGE : 0;
}

/**
 * What every other shape starts from: fire's colours and burn, nothing risen, nothing over it
 */
static UNUSED void ModBossArena_Begin(ModBossArena* arena, Vec3f* centre, u8 shape) {
    arena->centre = *centre;
    arena->height = 0.0f;
    arena->on = false;
    arena->shape = shape;
    arena->igniteStep = 0;
    arena->ceiling = 0.0f;
    ModBossArena_SetStyle(arena, MODBOSS_ARENA_FIRE);
}

/**
 * The flames, spread evenly round the edge (MOD_BOSS_ARENA_SPACING apart on a big one, never fewer than the ring's
 * 28), each on the ground near the centre's height (not a roof or a valley: ModBoss_SnapToGround), and on the water's
 * surface where the ground's under water
 */
static UNUSED void ModBossArena_LayFlames(ModBossArena* arena, PlayState* play) {
    WaterBox* waterBox;
    f32 waterY;
    f32 perimeter = 0.0f;
    f32 along;
    f32 step;
    s32 i;
    s32 k;

    if (arena->shape == MODBOSS_ARENA_CIRCLE) {
        perimeter = 2.0f * M_PIf * arena->radius;
    } else {
        for (k = 0; k < arena->numPoints; k++) {
            Vec2f* a = &arena->point[k];
            Vec2f* b = &arena->point[(k + 1) % arena->numPoints];

            perimeter += sqrtf(SQ(b->x - a->x) + SQ(b->z - a->z));
        }
    }
    arena->numFlames = CLAMP((s32)(perimeter / MOD_BOSS_ARENA_SPACING), MOD_BOSS_ARENA_RING, MOD_BOSS_ARENA_FLAMES);
    step = perimeter / arena->numFlames;
    k = 0;
    along = 0.0f;
    for (i = 0; i < arena->numFlames; i++) {
        Vec3f* pos = &arena->flame[i];

        if (arena->shape == MODBOSS_ARENA_CIRCLE) {
            ModBoss_Offset(pos, &arena->centre, (s16)(i * 0x10000 / arena->numFlames), arena->radius, 0.0f, 0.0f);
        } else {
            // Walked along the edges: `along` is how far into edge k this flame is
            Vec2f* a;
            Vec2f* b;
            f32 len;

            while (true) {
                a = &arena->point[k];
                b = &arena->point[(k + 1) % arena->numPoints];
                len = sqrtf(SQ(b->x - a->x) + SQ(b->z - a->z));
                if ((along <= len) || (k >= arena->numPoints - 1)) {
                    break;
                }
                along -= len;
                k++;
            }
            pos->x = a->x + (b->x - a->x) * ((len > 0.0f) ? (along / len) : 0.0f);
            pos->z = a->z + (b->z - a->z) * ((len > 0.0f) ? (along / len) : 0.0f);
            along += step;
        }
        pos->y = arena->centre.y;
        if (!ModBoss_SnapToGround(play, pos, 200.0f, 300.0f)) {
            pos->y = arena->centre.y;
        }
        if (BgCheck_GetWaterSurfaceNoBgId(play, &play->colCtx, pos->x, pos->z, &waterY, &waterBox) &&
            (waterY > pos->y)) {
            pos->y = waterY;
        }
    }
}

static UNUSED void ModBossArena_PlaceCircle(ModBossArena* arena, PlayState* play, Vec3f* centre, f32 radius) {
    Vec3f fitted = *centre;

    ModBossArena_Fit(play, &fitted, &radius);
    ModBossArena_Begin(arena, &fitted, MODBOSS_ARENA_CIRCLE);
    arena->radius = radius;
    arena->numPoints = 0;
    ModBossArena_LayFlames(arena, play);
}


/**
 * A circle placed round a foe that already stands there (Link's colossus, where it taunted the Moon): fitted to its
 * ground as ModBossArena_PlaceCircle's, then its middle brought back toward `keep` as far as it takes for `keep` to
 * stand `inset` inside its wall (the fit moves it away from its short sides, which may be the foe's: a wall the foe
 * stands beside is the scene's own, and holds him there as well)
 */
static UNUSED void ModBossArena_PlaceCircleKeeping(ModBossArena* arena, PlayState* play, Vec3f* centre, f32 radius,
                                                   Vec3f* keep, f32 inset) {
    Vec3f fitted = *centre;
    f32 d;
    f32 over;

    ModBossArena_Fit(play, &fitted, &radius);
    d = Math_Vec3f_DistXZ(&fitted, keep);
    over = d - (radius - inset);
    if ((over > 0.0f) && (d > 1.0f)) {
        fitted.x += (keep->x - fitted.x) * over / d;
        fitted.z += (keep->z - fitted.z) * over / d;
        ModBoss_SnapToGround(play, &fitted, 300.0f, 600.0f);
    }
    ModBossArena_Begin(arena, &fitted, MODBOSS_ARENA_CIRCLE);
    arena->radius = radius;
    arena->numPoints = 0;
    ModBossArena_LayFlames(arena, play);
}

/**
 * What carries Link while he's carried (a vehicle's seat, Epona, the hookshot pulling him), held at the wall with him:
 * the room kit asks it too (it includes this file first)
 */
static UNUSED Actor* ModBoss_PlayerMover(PlayState* play) {
    Player* player = GET_PLAYER(play);

    if (ModLink_Seated(player)) {
        return ModVehicle_Current(play);
    }
    if (player->stateFlags1 & PLAYER_STATE1_800000) {
        return player->rideActor;
    }
    if ((player->stateFlags3 & PLAYER_STATE3_FLYING_WITH_HOOKSHOT) && (player->actor.parent != NULL) &&
        (player->actor.parent->id == ACTOR_ARMS_HOOK)) {
        return player->actor.parent;
    }
    return NULL;
}

/**
 * Where flame `i` stands round the centre
 */
static UNUSED s16 ModBossArena_FlameYaw(ModBossArena* arena, s32 i) {
    return Math_Vec3f_Yaw(&arena->centre, &arena->flame[i]);
}

static UNUSED s32 ModBossArena_FlameNearest(ModBossArena* arena, s16 yaw) {
    s32 best = 0;
    s32 bestOff = 0x10000;
    s32 i;

    for (i = 0; i < arena->numFlames; i++) {
        s32 off = ABS_ALT((s16)(ModBossArena_FlameYaw(arena, i) - yaw));

        if (off < bestOff) {
            bestOff = off;
            best = i;
        }
    }
    return best;
}

/**
 * How many flames round flame `i` is from the nearer front
 */
static UNUSED s32 ModBossArena_FlamesFromFront(ModBossArena* arena, s32 i) {
    s32 a = ABS_ALT(i - arena->frontA);
    s32 b = ABS_ALT(i - arena->frontB);

    a = MIN(a, arena->numFlames - a);
    b = MIN(b, arena->numFlames - b);
    return MIN(a, b);
}

/**
 * How high flame `i` has risen in an ignition (1: all the way, and always without one)
 */
static UNUSED f32 ModBossArena_FlameRise(ModBossArena* arena, s32 i) {
    f32 t;

    if (arena->igniteStep == 0) {
        return 1.0f;
    }
    t = (arena->igniteTimer - ModBossArena_FlamesFromFront(arena, i) * arena->igniteStep) * (1.0f / ARENA_IGNITE_RISE);
    return CLAMP(t, 0.0f, 1.0f);
}

static UNUSED void ModBossArena_Ignite(ModBossArena* arena, s16 yawA, s16 yawB, s16 framesPerFlame) {
    arena->on = true;
    arena->height = 1.0f;
    arena->frontA = ModBossArena_FlameNearest(arena, yawA);
    arena->frontB = ModBossArena_FlameNearest(arena, yawB);
    arena->igniteStep = CLAMP(framesPerFlame, 1, 255);
    arena->igniteTimer = 0;
}

/**
 * An ignition racing round: the flames catching every third with a whoosh, until the last has risen
 */
static UNUSED void ModBossArena_UpdateIgnition(ModBossArena* arena, PlayState* play) {
    s32 caught = arena->igniteTimer / arena->igniteStep;
    s32 i;

    if ((arena->igniteTimer % arena->igniteStep) == 0) {
        for (i = 0; (caught % 3) == 0 && (i < arena->numFlames); i++) {
            if (ModBossArena_FlamesFromFront(arena, i) == caught) {
                SoundSource_PlaySfxAtFixedWorldPos(play, &arena->flame[i], 20, NA_SE_EV_FLAME_IGNITION);
                break;
            }
        }
    }
    arena->igniteTimer++;
    if (arena->igniteTimer > (arena->numFlames / 2 + 1) * arena->igniteStep + ARENA_IGNITE_RISE) {
        arena->igniteStep = 0;
    }
}

static UNUSED void ModBossArena_Update(ModBossArena* arena, PlayState* play, Actor* boss) {
    Player* player = GET_PLAYER(play);
    Actor* mover;
    Actor* held;
    ModVehicleBody* body = NULL;
    Vec3f edge;
    f32 dist;
    f32 margin;
    s32 seated;
    s16 inward;

    // The fight's playable area: its boss may go only so far past it (ModBossFight_Update)
    ModBossFight_NoteArena(boss, arena);
    if (arena->igniteStep != 0) {
        ModBossArena_UpdateIgnition(arena, play);
    }
    arena->timer++;
    arena->fetched = false;
    Math_ApproachF(&arena->height, arena->on ? 1.0f : 0.0f, 0.1f, 0.05f);
    if ((arena->height <= 0.01f) || (player == NULL)) {
        return;
    }
    // What it holds: Link, or seated, what carries him, at its own feet and by its body's own radius (a vehicle's seat
    // may be high and well behind them: the colossus's). Link himself is then never moved, fetched or struck (a blow
    // there would throw him out of the seat: the Moon's first visual pass, finding 1); his seat follows what carries
    // him
    mover = ModBoss_PlayerMover(play);
    seated = ModLink_Seated(player) && (mover != NULL);
    held = &player->actor;
    margin = ModBoss_PlayerMargin(player);
    if (seated) {
        held = mover;
        body = ModVehicle_Body(play);
        if ((body != NULL) && (body->vehicle != mover)) {
            body = NULL;
        }
        margin = (body != NULL) ? MAX(15.0f, body->radius) : 15.0f;
    }
    dist = ModBossArena_Nearest(arena, &held->world.pos, &edge);
    if (((arena->timer % 8) == 0) && ((arena->style == MODBOSS_ARENA_FIRE) || (arena->style == MODBOSS_ARENA_DARK))) {
        // The roar of it, from the wall nearest Link (one sound source, kept up: the pool has only 16)
        SoundSource_PlaySfxEachFrameAtFixedWorldPos(play, &edge, 9, NA_SE_EV_BURNING - SFX_FLAG);
    }
    if ((arena->style == MODBOSS_ARENA_WATER) && ((arena->timer % 4) == 0)) {
        // Spray going up round it, one post at a time (frozen with the boss, as every effect is in stopped time)
        EffectSsGSplash_Spawn(play, &arena->flame[(arena->timer / 4) % arena->numFlames], NULL, NULL, 0, 300);
    }
    if (!arena->on) {
        return;
    }
    // Being voided out or put back by the game, or a scene change: moving him now can't stop it, and fights Player's
    // own placing of him. Seated with nothing known to carry him, nothing's held
    if ((play->transitionTrigger != TRANS_TRIGGER_OFF) ||
        (player->stateFlags1 & (PLAYER_STATE1_DEAD | PLAYER_STATE1_20000000)) ||
        (player->stateFlags3 & PLAYER_STATE3_10000000) || (ModLink_Seated(player) && !seated)) {
        return;
    }
    // One arena holds him in a frame
    if ((gModBossArenaHolderFrame == play->gameplayFrames) && (gModBossArenaHolder != arena)) {
        return;
    }
    gModBossArenaHolder = arena;
    gModBossArenaHolderFrame = play->gameplayFrames;
    // Its roof: no flying, gliding or hookshotting out over the top
    if ((arena->ceiling > 0.0f) && (held->world.pos.y > arena->centre.y + arena->ceiling)) {
        held->world.pos.y = held->prevPos.y = arena->centre.y + arena->ceiling;
        held->velocity.y = MIN(held->velocity.y, 0.0f);
        ModBoss_EndHookshot(play, NULL);
    }
    if (dist >= margin) {
        return;
    }
    // At the wall, however he's moving: the hookshot's pull ends; what carries him on foot (Epona) is held there with
    // him; a Deku flight or a Goron roll loses its speed
    ModBossArena_EdgeDist(arena, &held->world.pos, &inward);
    ModBoss_EndHookshot(play, NULL);
    if (!seated && (mover != NULL) && (mover->id != ACTOR_ARMS_HOOK)) {
        ModBossArena_KeepInside(arena, &mover->world.pos, 15.0f);
        mover->prevPos = mover->world.pos;
        mover->speed = 0.0f;
    }
    ModBossArena_KeepInside(arena, &held->world.pos, margin);
    if (player->stateFlags3 & (PLAYER_STATE3_1000000 | PLAYER_STATE3_1000 | PLAYER_STATE3_80000)) {
        player->speedXZ = 0.0f;
    }
    if (dist < -40.0f) {
        // Got well past it while it wasn't holding him (time stopped, say): on the ground at the wall
        Vec3f probe = held->world.pos;
        f32 floorY;

        arena->fetched = true;
        probe.y = MAX(held->world.pos.y, arena->centre.y);
        floorY = ModBoss_GroundBelow(play, &probe, 400.0f);
        if (floorY > BGCHECK_Y_MIN) {
            held->world.pos.y = floorY;
        }
        // Brought in, not tested again from out there (home.pos is where Player's next wall check starts)
        held->prevPos = held->world.pos;
        if (!seated) {
            player->actor.home.pos = player->actor.world.pos;
        }
    }
    if (seated) {
        held->prevPos = held->world.pos;
        held->speed = 0.0f;
        if (body == NULL) {
            // A vehicle that takes no blows is only held
            return;
        }
    }
    if ((arena->damage != 0) && ((arena->style == MODBOSS_ARENA_FIRE) || (arena->style == MODBOSS_ARENA_SHOCK))) {
        // Struck from the wall behind him, thrown back in: no guard stops it (seated, its body takes it its own way:
        // ModStrike's, his hearts and a shove back in)
        ModBossHit hit;

        hit.damage = arena->damage;
        hit.react = (arena->style == MODBOSS_ARENA_SHOCK) ? MOD_REACT_SHOCK : MOD_REACT_KNOCKDOWN;
        hit.flags = MOD_HIT_UNBLOCKABLE;
        hit.knockback = ARENA_THROW;
        hit.lift = 0.0f;
        hit.shove = 0.0f;
        hit.guardFx = MOD_GUARDFX_NONE;
        if ((ModStrike(play, boss, &hit, &edge, inward) == MOD_STRUCK_HIT) &&
            (arena->style == MODBOSS_ARENA_FIRE)) {
            Player_PlaySfx(player, NA_SE_EV_FLAME_IGNITION);
        }
    } else if (!seated) {
        // It only holds: a push back in, no hit
        ModBoss_ShovePlayer(play, inward, 12.0f);
    }
}

static UNUSED void ModBossArena_Draw(ModBossArena* arena, PlayState* play) {
    s16 camYaw = Camera_GetCamDirYaw(GET_ACTIVE_CAM(play));
    s32 i;

    if ((arena->height <= 0.01f) || (arena->style == MODBOSS_ARENA_INVISIBLE)) {
        return;
    }

    OPEN_DISPS(play->state.gfxCtx);

    if ((arena->style == MODBOSS_ARENA_FIRE) || (arena->style == MODBOSS_ARENA_DARK)) {
        Gfx_SetupDL25_Xlu(play->state.gfxCtx);
        gSPSegment(POLY_XLU_DISP++, 0x08,
                   Gfx_TwoTexScroll(play->state.gfxCtx, 0, 0, 0, 0x20, 0x40, 1, 0, (arena->timer * -20) & 0x1FF, 0x20,
                                    0x80));
        gDPSetPrimColor(POLY_XLU_DISP++, 0x80, 0x80, arena->prim[0], arena->prim[1], arena->prim[2], 255);
        gDPSetEnvColor(POLY_XLU_DISP++, arena->env[0], arena->env[1], arena->env[2], 0);
        for (i = 0; i < arena->numFlames; i++) {
            // Each flame flickers on its own
            f32 flicker = 1.0f + 0.15f * Math_SinS(arena->timer * 0x1300 + i * 0x2900);
            f32 scale = ARENA_FLAME_SCALE * arena->height * flicker * ModBossArena_FlameRise(arena, i);

            Matrix_Translate(arena->flame[i].x, arena->flame[i].y, arena->flame[i].z, MTXMODE_NEW);
            // Facing the camera, like a torch's flame
            Matrix_RotateYS(BINANG_ROT180(camYaw), MTXMODE_APPLY);
            Matrix_Scale(scale * 1.3f, scale, scale, MTXMODE_APPLY);
            MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
            gSPDisplayList(POLY_XLU_DISP++, gEffFire1DL);
        }
    } else {
        // Shock: two arcs a frame jumping between neighbouring posts, crackling at each post. Water: a column of spray
        // at each post
        ModBoss_StreakSetup(play);
        for (i = 0; i < arena->numFlames; i++) {
            Vec3f* post = &arena->flame[i];
            Vec3f top = *post;

            if (arena->style == MODBOSS_ARENA_WATER) {
                top.y += 140.0f * arena->height;
                ModBoss_DrawStreak(play, post, &top, 40.0f, arena->prim[0], arena->prim[1], arena->prim[2], 110);
            } else {
                top.y += 70.0f * arena->height;
                ModBoss_DrawStreak(play, post, &top, 8.0f, arena->prim[0], arena->prim[1], arena->prim[2], 200);
                if (((i + arena->timer) % (arena->numFlames / 2)) == 0) {
                    Vec3f* next = &arena->flame[(i + 1) % arena->numFlames];
                    Vec3f mid;

                    mid.x = (post->x + next->x) * 0.5f;
                    mid.y = (post->y + next->y) * 0.5f + 40.0f * arena->height +
                            25.0f * Math_SinS(arena->timer * 0x3100);
                    mid.z = (post->z + next->z) * 0.5f;
                    top = *next;
                    top.y += 40.0f * arena->height;
                    ModBoss_DrawStreak(play, post, &mid, 6.0f, arena->env[0], arena->env[1], arena->env[2], 255);
                    ModBoss_DrawStreak(play, &mid, &top, 6.0f, arena->env[0], arena->env[1], arena->env[2], 255);
                }
            }
        }
    }

    CLOSE_DISPS(play->state.gfxCtx);
}


/**
 * A polygon round `centre` fitted along its own shape: along each of the 16 ways, the ground measured as far as its edge
 * is that way, and the whole shrunk towards the centre by the smallest share of it there is (not under
 * MODBOSS_ARENA_FIT_LEAST). Never moved: a box or a polygon is drawn round its ground, and one that hugs it fits as it is
 */
static UNUSED f32 ModBossArena_FitPoints(PlayState* play, Vec3f* centre, Vec2f* points, s32 count) {
    f32 scale = 1.0f;
    f32 want;
    f32 dx;
    f32 dz;
    f32 ex;
    f32 ez;
    f32 apx;
    f32 apz;
    f32 denom;
    f32 t;
    f32 u;
    s32 i;
    s32 k;

    for (i = 0; i < MODBOSS_ARENA_FIT_WAYS; i++) {
        s16 yaw = (s16)(i * (0x10000 / MODBOSS_ARENA_FIT_WAYS));

        // How far its edge is that way: the nearest of its sides the way crosses
        dx = Math_SinS(yaw);
        dz = Math_CosS(yaw);
        want = 0.0f;
        for (k = 0; k < count; k++) {
            Vec2f* a = &points[k];
            Vec2f* b = &points[(k + 1) % count];

            ex = b->x - a->x;
            ez = b->z - a->z;
            denom = dx * ez - dz * ex;
            if (fabsf(denom) < 0.0001f) {
                continue;
            }
            apx = a->x - centre->x;
            apz = a->z - centre->z;
            t = (apx * ez - apz * ex) / denom;
            u = (apx * dz - apz * dx) / denom;
            if ((t > 0.0f) && (u >= 0.0f) && (u <= 1.0f) && ((want <= 0.0f) || (t < want))) {
                want = t;
            }
        }
        if (want >= 1.0f) {
            scale = MIN(scale, ModBossArena_OpenAlong(play, centre, yaw, want) / want);
        }
    }
    return MAX(scale, MODBOSS_ARENA_FIT_LEAST);
}

/**
 * A polygon round `centre`: fitted along its own shape (ModBossArena_FitPoints), unless it's the room's own walls (`fit`
 * false: measured from them, it fits)
 */
static UNUSED void ModBossArena_PlacePoints(ModBossArena* arena, PlayState* play, Vec3f* centre, Vec2f* points,
                                            s32 count, s32 fit) {
    f32 scale;
    s32 i;

    count = CLAMP(count, 3, MOD_BOSS_ARENA_POINTS);
    scale = fit ? ModBossArena_FitPoints(play, centre, points, count) : 1.0f;
    ModBossArena_Begin(arena, centre, MODBOSS_ARENA_POLYGON);
    arena->numPoints = count;
    arena->radius = 0.0f;
    for (i = 0; i < count; i++) {
        arena->point[i].x = centre->x + (points[i].x - centre->x) * scale;
        arena->point[i].z = centre->z + (points[i].z - centre->z) * scale;
        arena->radius = MAX(arena->radius, sqrtf(SQ(arena->point[i].x - centre->x) + SQ(arena->point[i].z - centre->z)));
    }
    ModBossArena_LayFlames(arena, play);
}

/**
 * A polygon of `count` corners round `centre` (x, z: 3 to MOD_BOSS_ARENA_POINTS, round it either way, convex or not), not
 * risen yet, in fire (ModBossArena_SetStyle changes it): fitted to its ground first, shrunk towards its centre along its
 * own shape (never moved), so it's never half outside the playable area; its flames spread round the edge, each on the
 * ground near the centre's height or on the water there. It holds Link as every Place's wall does (mod_boss_terrain.h)
 */
static UNUSED void ModBossArena_PlacePolygon(ModBossArena* arena, PlayState* play, Vec3f* centre, Vec2f* points,
                                             s32 count) {
    ModBossArena_PlacePoints(arena, play, centre, points, count, true);
}

/**
 * A box `halfX` by `halfZ` round `centre`, turned to `yaw` (its length along yaw): a polygon of four corners
 */
static UNUSED void ModBossArena_PlaceBox(ModBossArena* arena, PlayState* play, Vec3f* centre, f32 halfX, f32 halfZ,
                                         s16 yaw) {
    static s8 sCorners[4][2] = { { 1, 1 }, { -1, 1 }, { -1, -1 }, { 1, -1 } };
    Vec2f points[4];
    Vec3f corner;
    s32 i;

    for (i = 0; i < 4; i++) {
        ModBoss_Offset(&corner, centre, yaw, sCorners[i][1] * halfZ, sCorners[i][0] * halfX, 0.0f);
        points[i].x = corner.x;
        points[i].z = corner.z;
    }
    ModBossArena_PlacePolygon(arena, play, centre, points, 4);
}

#endif
