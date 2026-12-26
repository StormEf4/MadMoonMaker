/*
 * File: mod_fx.inc.c
 * Description: Mod - the effects kit, an overlay kit (see mod_boss_show.h, "Effects")
 *
 * The effects an actor makes that no code of the code segment needs, and its own sway and ripple of the screen:
 * compiled into each actor that uses them, its C file including mod_boss.h (or mod_event.h or mod_enemy.h), then this
 * file (#include "kit/mod_fx.inc.c"). Static, so two overlays that include it never define one symbol; UNUSED, so an
 * actor that calls only some of them gets no warning for the rest. The effects the code segment's own kit makes (a flame, black smoke, the vanishing puff, a ring
 * of dust) are mod_boss_show.h's.
 *
 * Every one of them is called from its actor's own update, so frozen with it in stopped time; the effects
 * themselves are the game's soft sprites, which hold still while time does.
 */

#ifndef MOD_FX_INC_C
#define MOD_FX_INC_C

#include "mod_boss.h"
#include "mod_actor.h"
#include "z64quake.h"

/**
 * A puff of dust or steam at `pos`, in the colours `prim` and `env` (the game's dust, EffectSsDust's lit kind), blown
 * at `vel` and slowing as it goes (losing a twentieth of its sideways speed a frame, rising faster by 0.1), `scale` big
 * and growing by `scaleStep` a frame, for `life` frames. A cloud of them (a poof) is one at a time with velocities at
 * random; smoke off a muzzle rises straight up
 */
static UNUSED void ModFx_SteamEx(PlayState* play, Vec3f* pos, Vec3f* vel, Color_RGBA8* prim, Color_RGBA8* env,
                                 s16 scale, s16 scaleStep, s16 life) {
    Vec3f accel;

    accel.x = vel->x * -0.05f;
    accel.y = 0.1f;
    accel.z = vel->z * -0.05f;
    func_800B0F18(play, pos, vel, &accel, prim, env, scale, scaleStep, life);
}

/**
 * A puff of dust or steam at `pos`, in the colours `prim` and `env` (ModFx_SteamEx): blown out `spread` a frame in a
 * direction at random and rising `rise` a frame, slowing as it goes, `scale` big (growing a tenth of that a frame) for
 * `life` frames. Steam off a body (`spread` small, `rise` 3), dust kicked up (`rise` 1)
 */
static UNUSED void ModFx_Steam(PlayState* play, Vec3f* pos, f32 spread, f32 rise, Color_RGBA8* prim, Color_RGBA8* env,
                               s16 scale, s16 life) {
    Vec3f vel;
    Vec3f accel;
    s16 angle = (s16)Rand_ZeroFloat(0x10000);

    // ModFx_SteamEx's own steps, kept here rather than called: an overlay that includes this kit for this puff alone
    // then keeps only an 8-byte stub of PuffEx (the colossus's and the third boss's head's budgets are that tight)
    vel.x = Math_SinS(angle) * spread;
    vel.y = rise;
    vel.z = Math_CosS(angle) * spread;
    accel.x = vel.x * -0.05f;
    accel.y = 0.1f;
    accel.z = vel.z * -0.05f;
    func_800B0F18(play, pos, &vel, &accel, prim, env, scale, scale / 10, life);
}

/**
 * A burst of dark motes: `count` of them within `radius` of `centre` (round it, and up to `radius` above), flying out
 * at up to `speed` and rising, in the colours `prim` and `env` (the game's defeated-enemy wisps, EffectSsDeadDb).
 * Energy boiling off someone, a curse lifting
 */
static UNUSED void ModFx_Motes(PlayState* play, Vec3f* centre, s32 count, f32 radius, f32 speed, Color_RGBA8* prim,
                               Color_RGBA8* env) {
    Vec3f pos;
    Vec3f vel;
    s32 i;

    for (i = 0; i < count; i++) {
        pos.x = centre->x + Rand_CenteredFloat(radius);
        pos.y = centre->y + Rand_ZeroFloat(radius);
        pos.z = centre->z + Rand_CenteredFloat(radius);
        vel.x = Rand_CenteredFloat(speed);
        vel.y = Rand_ZeroFloat(speed) + 1.0f;
        vel.z = Rand_CenteredFloat(speed);
        EffectSsDeadDb_Spawn(play, &pos, &vel, &gZeroVec3f, prim, env, 70 + (s16)Rand_ZeroFloat(50.0f), 8, 12);
    }
}

#ifdef MODFX_SPARKLE
// A sparkle's look (ModFx_Sparkle): its colours, how big and how long. One static of the actor's own, so each call
// passes one pointer (an overlay keeps its own copy of the kit: what the calls cost is its bytes)
typedef struct ModFxSparkle {
    /* 0x0 */ Color_RGBA8 prim;
    /* 0x4 */ Color_RGBA8 env;
    /* 0x8 */ s16 scale;
    /* 0xA */ s16 life;
} ModFxSparkle; // size = 0xC

/**
 * A twinkle somewhere within `spread` of `centre` (half of it either way along each axis, at random), still and
 * fading where it's put: the game's dispersed sparkle (EffectSsKirakira) in `look`'s colours, size and life. The
 * gathering's gold round those it takes, the march's green round the children. Compiled only into an actor that
 * #defines MODFX_SPARKLE before the kit's include
 */
static UNUSED void ModFx_Sparkle(PlayState* play, Vec3f* centre, f32 spread, ModFxSparkle* look) {
    Vec3f pos = *centre;

    pos.x += Rand_CenteredFloat(spread);
    pos.y += Rand_CenteredFloat(spread);
    pos.z += Rand_CenteredFloat(spread);
    EffectSsKirakira_SpawnDispersed(play, &pos, &gZeroVec3f, &gZeroVec3f, &look->prim, &look->env, look->scale,
                                    look->life);
}

/**
 * A burst of falling sparkles: `count` flecks from about `centre`, flung out at up to `speed` and up, then fluttering
 * down (the game's dispersed sparkle, EffectSsKirakira, pulled down a quarter of a unit a frame), in `look`'s colours,
 * size and life. The gold leaf's confetti off what Link's blade breaks
 */
static UNUSED void ModFx_Burst(PlayState* play, Vec3f* centre, s32 count, f32 speed, ModFxSparkle* look) {
    static Vec3f sFall = { 0.0f, -0.25f, 0.0f };
    Vec3f pos;
    Vec3f vel;
    s32 i;

    for (i = 0; i < count; i++) {
        pos.x = centre->x + Rand_CenteredFloat(10.0f);
        pos.y = centre->y + Rand_CenteredFloat(10.0f);
        pos.z = centre->z + Rand_CenteredFloat(10.0f);
        vel.x = Rand_CenteredFloat(speed);
        vel.y = (speed * 0.5f) + Rand_ZeroFloat(speed * 0.5f);
        vel.z = Rand_CenteredFloat(speed);
        EffectSsKirakira_SpawnDispersed(play, &pos, &vel, &sFall, &look->prim, &look->env, look->scale, look->life);
    }
}

/**
 * A sheet of light breaking: ModFx_Burst's falling sparkles from `count` points at random across a flat rectangle,
 * `width` wide and `height` tall, its bottom's middle at `base`, facing `yaw` (a wall of light, a pane of ice), each
 * flung out at up to `speed`. A barrier shattering (Obj_Tot_Barrier)
 */
static UNUSED void ModFx_BurstSheet(PlayState* play, Vec3f* base, s16 yaw, f32 width, f32 height, s32 count, f32 speed,
                                    ModFxSparkle* look) {
    Vec3f at;
    f32 across;
    s32 i;

    for (i = 0; i < count; i++) {
        across = Rand_CenteredFloat(width);
        at.x = base->x + Math_CosS(yaw) * across;
        at.y = base->y + Rand_ZeroFloat(height);
        at.z = base->z - Math_SinS(yaw) * across;
        ModFx_Burst(play, &at, 1, speed, look);
    }
}
#endif

#ifdef MODFX_GLOW
// A glow's look (ModFx_DrawGlow): its material and its quad, display lists of the actor's own model
typedef struct ModFxGlow {
    /* 0x0 */ Gfx* setupDL;
    /* 0x4 */ Gfx* dl;
} ModFxGlow; // size = 0x8

/**
 * A glow turned to the camera at `pos`, `scale` times its model's size: `look`'s translucent quad (additive) after its
 * material, its white shaded to `alpha`. The gathering's mouth and beam, the fire power's aura and its tree's crown.
 * Compiled only into an actor that #defines MODFX_GLOW before the kit's include
 */
static UNUSED void ModFx_DrawGlow(PlayState* play, ModFxGlow* look, Vec3f* pos, f32 scale, u8 alpha) {
    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL25_Xlu(play->state.gfxCtx);
    gSPDisplayList(POLY_XLU_DISP++, look->setupDL);
    gDPSetPrimColor(POLY_XLU_DISP++, 0, 0, 255, 255, 255, alpha);
    Matrix_Translate(pos->x, pos->y, pos->z, MTXMODE_NEW);
    Matrix_ReplaceRotation(&play->billboardMtxF);
    Matrix_Scale(scale, scale, scale, MTXMODE_APPLY);
    MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_XLU_DISP++, look->dl);

    CLOSE_DISPS(play->state.gfxCtx);
}
#endif

// A burning actor's colour filter is kept this short: flames on an actor with a longer one left never burn out
// (EffectSsEnFire lives on while the filter has 22 frames or more), and would fill the effect table
#define MODFX_BURN_FILTER 21

/**
 * Someone burning, every frame they burn (`t` frames since they caught fire, from 0; `height` how tall they are, the
 * flames' reach up them): red in the flames, or charred black once `charred`, kept under the flames' limit, and
 * flames on them every third frame (the game's, which follow them: EffectSsEnFire) and a flame at their feet every
 * eighth (ModFx_Fire). Only on someone whose colour filter isn't a timer (ModActor_Tint: Link, or an NPC the
 * mod froze first): false, nothing done, on anyone else
 */
static UNUSED s32 ModActor_Burn(PlayState* play, Actor* actor, s32 t, f32 height, s32 charred) {
    Vec3f flame;

    if (!ModActor_Tint(actor, charred ? COLORFILTER_COLORFLAG_NONE : COLORFILTER_COLORFLAG_RED, 255,
                       MODFX_BURN_FILTER)) {
        return false;
    }
    if ((t % 3) == 0) {
        flame.x = actor->world.pos.x + Rand_CenteredFloat(24.0f);
        flame.y = actor->world.pos.y + Rand_ZeroFloat(height);
        flame.z = actor->world.pos.z + Rand_CenteredFloat(24.0f);
        EffectSsEnFire_SpawnVec3f(play, actor, &flame, 100 + (s16)Rand_ZeroFloat(50.0f), 0, 0, -1);
    }
    if ((t % 8) == 0) {
        ModFx_Fire(play, &actor->world.pos, 45);
    }
    return true;
}

/**
 * A quake of the game's kind `type` (QUAKE_TYPE_*: a slow sway is QUAKE_TYPE_5) at `speed`, its perturbations `perturb`
 * (Quake_SetPerturbations' four: up and down, side to side, the field of view and the roll) for `duration` frames, held
 * on `sway` every frame it's wanted: renewed as its duration runs out and moved onto the camera showing when that
 * changes (a boss's cutscene's as well as the main one), taken off as a time stop begins (ModBossCam_Keep: the kit
 * keeps it at the game's slot for it, so the shakes of ModBoss_Quake between its renewals never push it out) and
 * renewed as time moves again. ModBoss_SwayEnd ends it (and in Destroy). Not while time stands still
 */
static UNUSED void ModBoss_QuakeEx(ModBossSway* sway, PlayState* play, s16 type, s16 speed, const s16* perturb,
                                   s16 duration) {
    Camera* cam = GET_ACTIVE_CAM(play);

    if (ModBoss_TimeStopped()) {
        return;
    }
    if ((sway->cam != cam) || (Quake_GetTimeLeft(sway->quake) <= 0)) {
        if (sway->cam != NULL) {
            Quake_RemoveRequest(sway->quake);
        }
        sway->quake = Quake_Request(cam, type);
        Quake_SetSpeed(sway->quake, speed);
        Quake_SetPerturbations(sway->quake, perturb[0], perturb[1], perturb[2], perturb[3]);
        Quake_SetDuration(sway->quake, duration);
        sway->cam = cam;
        ModBossCam_Keep(sway->quake, 0);
    }
}

/**
 * The screen rippled with the game's distortion `type` (DISTORTION_TYPE_*: the Song of Time's, a boss warp's), held on
 * `sway` every frame it's wanted, never Distortion_Request by hand (tools/check_kit_calls.py): taken off as a time stop
 * begins and asked for again as time moves; ModBoss_DistortEnd ends it alone (a pulse: the ripple off, the sway kept),
 * ModBoss_SwayEnd with the sway (and in Destroy), and the scene's start does. The game shows one distortion, the
 * highest asked for: two actors' (or one's two sways') each ask for theirs every frame, and the lower shows once the
 * higher's ends. A HOT_ROOM one never shows in a room that isn't hot
 */
static UNUSED void ModBoss_Distort(ModBossSway* sway, s32 type) {
    if (!ModBoss_TimeStopped()) {
        Distortion_Request(type);
        sway->distortion = type;
        ModBossCam_Keep(0, type);
    }
}

/**
 * The sway's distortion ended, its quake left on (ModBoss_SwayEnd ends both)
 */
static UNUSED void ModBoss_DistortEnd(ModBossSway* sway) {
    if (sway->distortion != 0) {
        Distortion_RemoveRequest(sway->distortion);
        sway->distortion = 0;
    }
}

/**
 * The sway's quake and distortion ended (when it's over, and in Destroy)
 */
static UNUSED void ModBoss_SwayEnd(ModBossSway* sway) {
    if (sway->cam != NULL) {
        Quake_RemoveRequest(sway->quake);
        sway->cam = NULL;
    }
    ModBoss_DistortEnd(sway);
}

#endif
