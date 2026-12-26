/*
 * File: mod_guard_fx.inc.c
 * Description: Mod - what Link's guard shows when it takes a strike, an overlay kit (see mod_boss_link.h, ModBossHit)
 *
 * A hit's guardFx (ModBossHit's last field) is one of these, or MOD_GUARDFX_NONE: ModStrike (the code
 * segment's) calls it at his chest when his guard takes the hit, besides the clang and the metal hitmark it always
 * makes. Compiled into each actor whose hits name one, its C file including mod_boss.h (or mod_event.h), then this file
 * (#include "kit/mod_guard_fx.inc.c"), before its hits: `static ModBossHit sButtHit = { ..., MOD_GUARDFX_SPARKS };`.
 * Static, so two overlays that include it never define one symbol; UNUSED, so an actor that names only one of them gets
 * no warning for the other. Called from the striking actor's own update (ModStrike), while its overlay is loaded,
 * and frozen with it in stopped time.
 */

#include "mod_boss.h"

/**
 * A spray of four yellow sparks off the guard, falling (a head-butt, a blade on metal)
 */
static UNUSED void ModBoss_GuardSparks(PlayState* play, Vec3f* at) {
    static Color_RGBA8 sSparkPrim = { 255, 255, 150, 255 };
    static Color_RGBA8 sSparkEnv = { 255, 190, 0, 0 };
    static Vec3f sSparkAccel = { 0.0f, -0.6f, 0.0f };
    Player* player = GET_PLAYER(play);
    Vec3f vel;
    s32 i;

    for (i = 0; i < 4; i++) {
        vel.x = Rand_CenteredFloat(5.0f);
        vel.y = Rand_ZeroFloat(4.0f) + 1.0f;
        vel.z = Rand_CenteredFloat(5.0f);
        EffectSsGSpk_SpawnAccel(play, &player->actor, at, &vel, &sSparkAccel, &sSparkPrim, &sSparkEnv, 150, 20);
    }
}

/**
 * A small white blast on the guard (a claw, a burst of force)
 */
static UNUSED void ModBoss_GuardFlash(PlayState* play, Vec3f* at) {
    EffectSsBlast_SpawnWhiteCustomScale(play, at, &gZeroVec3f, &gZeroVec3f, 30, 20, 5);
}

#define MOD_GUARDFX_SPARKS ModBoss_GuardSparks
#define MOD_GUARDFX_FLASH ModBoss_GuardFlash
