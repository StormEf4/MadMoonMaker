/*
 * File: mod_boss_gas.inc.c
 * Description: Mod - the boss kit's overlay kit for gas (ModBossGas, mod_boss.h)
 *
 * Clouds of poison a boss lets out (the Moon's miasma and the gas leaking from its vents): each rolls out from where
 * it's let go, slows, drifts and lingers on the ground, then thins away; standing in one wears Link's hearts down, a
 * sting at a time with no throw (ModBoss_DamagePlayer, by Player's own rules), the screen tinged sick while he's in it.
 * Compiled into each overlay that lets gas out (its C file includes mod_boss.h, then this file:
 * #include "kit/mod_boss_gas.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so it costs the code
 * segment nothing. UNUSED: what an actor doesn't call costs it little. Its state is the caller's own (ModBossGas, in
 * its struct). Its puffs are the effects kit's (ModFx_SteamEx): the actor includes kit/mod_fx.inc.c before this file.
 *
 * A time stop wins: everything here is called from its actor's own update, frozen with it (its puffs of
 * steam are the effects kit's, ModFx_SteamEx, spawned only from that update: none comes while time's stopped).
 */

#ifndef MOD_BOSS_GAS_INC_C
#define MOD_BOSS_GAS_INC_C

#include "global.h"
#include "mod_boss.h"
#include "kit/mod_fx.inc.c" // Its puffs (ModFx_SteamEx)

#define GAS_GROW 20         // Frames a cloud takes to grow to its size
#define GAS_FADE 30         // And to thin away at its end
#define GAS_DRAG 0.98f      // Its drift kept a frame
#define GAS_GROUND_EVERY 8  // Frames between its ground being found again as it drifts
#define GAS_PUFF_EVERY 6    // Frames between the puffs that show each cloud (each a translucent effect for 34 frames:
                            // 4 ran the Moon's Moonfall in its gas past polyXlu's ceiling, the play test's)
#define GAS_HIGH 0.8f       // How high it reaches over the ground, a share of its radius

/**
 * Empty, with its defaults: a sting of a quarter heart every 30 frames, a sickly green over violet (never fire's
 * orange: under a boss's red sky its clouds must still read as gas, not smoke off the flames)
 */
static UNUSED void ModBossGas_Init(ModBossGas* gas) {
    bzero(gas, sizeof(ModBossGas));
    gas->every = 30;
    gas->damage = 4;
    gas->prim[0] = 150;
    gas->prim[1] = 235;
    gas->prim[2] = 80;
    gas->env[0] = 70;
    gas->env[1] = 30;
    gas->env[2] = 100;
}

/**
 * All gone at once (the boss beaten, its phase's cutscene)
 */
static UNUSED void ModBossGas_Clear(ModBossGas* gas) {
    s32 i;

    for (i = 0; i < MODBOSS_GAS_MAX; i++) {
        gas->cloud[i].timer = 0;
    }
    gas->inside = false;
}

/**
 * A cloud let out at `pos` (on the ground), rolling out at `velocity` a frame (it slows), `size` across, lasting
 * `frames`. With every cloud in use, the one with least time left gives way. Its slot
 */
static UNUSED s32 ModBossGas_Puff(ModBossGas* gas, Vec3f* pos, Vec3f* velocity, f32 size, s16 frames) {
    ModBossGasCloud* c;
    s32 slot = 0;
    s32 i;

    for (i = 0; i < MODBOSS_GAS_MAX; i++) {
        if (gas->cloud[i].timer <= 0) {
            slot = i;
            break;
        }
        if (gas->cloud[i].timer < gas->cloud[slot].timer) {
            slot = i;
        }
    }
    c = &gas->cloud[slot];
    c->pos = *pos;
    c->velocity = *velocity;
    c->velocity.y = 0.0f;
    c->size = size;
    c->radius = 0.0f;
    c->timer = CLAMP_MIN(frames, GAS_GROW + GAS_FADE);
    return slot;
}

/**
 * Whether `pos` is in cloud `c`: within its radius across the ground, and no higher over it than it reaches
 */
static UNUSED s32 ModBossGas_In(ModBossGasCloud* c, Vec3f* pos, f32 radius) {
    f32 up = pos->y - c->pos.y;

    return (c->timer > 0) && (Math_Vec3f_DistXZ(&c->pos, pos) < c->radius + radius) && (up > -radius) &&
           (up < c->radius * GAS_HIGH + radius);
}

/**
 * Every frame, from its boss's update: each cloud drifts along the ground, grows and thins; its puffs (the game's dust
 * in its colours, a few a cloud); and whoever breathes it stung. `who` is where (and `whoRadius` how big) the one it
 * stings is: NULL for Link's chest. A sting is Link's hearts, by Player's own rules (ModBoss_DamagePlayer: nothing
 * while he can't be hurt), the screen tinged as it lands. True while he's in it
 */
static UNUSED s32 ModBossGas_Update(ModBossGas* gas, PlayState* play, Actor* boss, Vec3f* who, f32 whoRadius) {
    Player* player = GET_PLAYER(play);
    Vec3f chest;
    Vec3f at;
    Vec3f vel;
    Color_RGBA8 prim;
    Color_RGBA8 env;
    ModBossGasCloud* c;
    f32 floorY;
    f32 grown;
    s32 inside = false;
    s32 i;

    if (who == NULL) {
        chest = player->actor.world.pos;
        chest.y += 25.0f;
        who = &chest;
        whoRadius = 15.0f;
    }
    gas->frame++;
    prim.r = gas->prim[0];
    prim.g = gas->prim[1];
    prim.b = gas->prim[2];
    prim.a = 255;
    env.r = gas->env[0];
    env.g = gas->env[1];
    env.b = gas->env[2];
    env.a = 255;
    for (i = 0; i < MODBOSS_GAS_MAX; i++) {
        c = &gas->cloud[i];
        if (c->timer <= 0) {
            continue;
        }
        c->timer--;
        c->pos.x += c->velocity.x;
        c->pos.z += c->velocity.z;
        c->velocity.x *= GAS_DRAG;
        c->velocity.z *= GAS_DRAG;
        if (((gas->frame + i) % GAS_GROUND_EVERY) == 0) {
            floorY = ModBoss_FloorBelow(play, &c->pos, 200.0f);
            if (floorY > BGCHECK_Y_MIN) {
                c->pos.y = floorY;
            }
        }
        grown = CLAMP_MAX(c->radius + c->size / GAS_GROW, c->size);
        c->radius = (c->timer < GAS_FADE) ? (c->size * c->timer / GAS_FADE) : grown;
        if (((gas->frame + i) % GAS_PUFF_EVERY) == 0) {
            // A puff somewhere in it, rolling slowly and rising a little (larger as they're fewer: as thick a cloud)
            at = c->pos;
            at.x += Rand_CenteredFloat(c->radius * 1.2f);
            at.z += Rand_CenteredFloat(c->radius * 1.2f);
            at.y += Rand_ZeroFloat(c->radius * 0.3f);
            vel.x = c->velocity.x + Rand_CenteredFloat(2.0f);
            vel.y = 0.6f;
            vel.z = c->velocity.z + Rand_CenteredFloat(2.0f);
            ModFx_SteamEx(play, &at, &vel, &prim, &env, (s16)(c->radius * 1.8f), (s16)(c->radius * 0.04f), 34);
        }
        if (ModBossGas_In(c, who, whoRadius)) {
            inside = true;
        }
    }
    gas->inside = inside;
    if (!inside) {
        gas->sting = CLAMP_MIN(gas->sting, 6);
        return false;
    }
    // Sick while he's in it
    ModScreen_Tint(gas->env[0], gas->env[1], gas->env[2], 70, 6);
    if (--gas->sting <= 0) {
        gas->sting = gas->every;
        if (ModBoss_DamagePlayer(play, gas->damage)) {
            Actor_PlaySfx(boss, NA_SE_EN_STALKIDS_GASAGOSO);
        }
    }
    return true;
}

#endif
