/*
 * File: mod_boss_hazards.inc.c
 * Description: Mod - what only some hazards need, and fires for show, an overlay kit (see mod_boss_combat.h,
 * "Hazards")
 *
 * ModBossHazards spreads its rings, burns its ground and drops its rocks on Link: ModHazards_Ring, _Fire, _Rock, _Update,
 * _Draw and _Clear, here since memory E (the code segment's before; the ring of flames they draw is the warn kit's).
 * Then the rest: a ring that eases out or strikes across its whole width, a ring's look as a row of explosions along it, Link's
 * side's hazards striking what they reach, and fires that only show (ModBossFires). Compiled into each actor that uses them, its C file including mod_boss.h, then this file
 * (#include "kit/mod_boss_hazards.inc.c"). Static, so two overlays that include it never define one symbol; UNUSED, so
 * an actor that calls only some of them gets no warning for the rest.
 *
 * All of it is called from its boss's own update, so frozen with it in stopped time.
 */

#ifndef MOD_BOSS_HAZARDS_INC_C
#define MOD_BOSS_HAZARDS_INC_C

#include "global.h"
#include "mod_boss.h"
#include "kit/mod_boss_warn.inc.c"
#include "kit/mod_boss_hitbox.inc.c"

// ---------------------------------------------------------------------------------------------------------------------
// The hazards themselves: rings, burning ground, rocks (ModBossHazards, the actor's own)

#define RING_BAND 25.0f
#define RING_HEIGHT 40.0f
#define RING_FLAMES 16
#define ROCK_DROP 600.0f // Where a rock falls from, over where it lands
#define ROCK_SCALE_MAX 0.02f

static u8 sModHazardPrim[3] = { 255, 200, 120 };
static u8 sModHazardEnv[3] = { 255, 40, 0 };
static u8 sModHazardRockPrim[3] = { 200, 150, 110 };
static u8 sModHazardRockEnv[3] = { 90, 40, 10 };

static UNUSED void ModHazards_Clear(ModBossHazards* hz) {
    s32 i;

    for (i = 0; i < MOD_HAZARDS_MAX; i++) {
        hz->hazard[i].timer = 0;
    }
}

/**
 * A free hazard of `kind` at `pos`, or NULL (all are in use)
 */
static UNUSED ModBossHazard* ModBossHazards_Add(ModBossHazards* hz, s32 kind, Vec3f* pos, f32 radius, s16 frames,
                                          s32 damage) {
    ModBossHazard* h;
    s32 i;

    for (i = 0; i < MOD_HAZARDS_MAX; i++) {
        h = &hz->hazard[i];
        if (h->timer <= 0) {
            h->kind = kind;
            h->pos = *pos;
            h->radius = radius;
            h->timer = h->frames = CLAMP_MIN(frames, 1);
            h->damage = damage;
            h->struck = false;
            h->how = 0;
            return h;
        }
    }
    return NULL;
}

static UNUSED s32 ModHazards_Ring(ModBossHazards* hz, Vec3f* pos, f32 speed, f32 reach, s32 damage) {
    ModBossHazard* h = ModBossHazards_Add(hz, MOD_HAZARD_RING, pos, 0.0f, (s16)(reach / CLAMP_MIN(speed, 1.0f)) + 1,
                                          damage);

    if (h == NULL) {
        return -1;
    }
    h->speed = speed;
    h->reach = reach;
    return h - hz->hazard;
}

static UNUSED s32 ModHazards_Fire(ModBossHazards* hz, Vec3f* pos, f32 radius, s16 frames, s32 damage) {
    return ModBossHazards_Add(hz, MOD_HAZARD_FIRE, pos, radius, frames, damage) != NULL;
}

static UNUSED s32 ModHazards_Rock(ModBossHazards* hz, Vec3f* pos, f32 radius, s16 frames, s32 damage) {
    return ModBossHazards_Add(hz, MOD_HAZARD_ROCK, pos, radius, frames, damage) != NULL;
}

static UNUSED void ModHazards_Update(ModBossHazards* hz, PlayState* play, Actor* boss) {
    Vec3f feet;
    Vec3f chest;
    Vec3f* link = &feet;
    s32 footing = ModBoss_PlayerFooting(play);
    ModBossHit hit;
    f32 dist;
    f32 wide;
    s32 i;

    // (Where the kit's pieces find him: his feet, or a body's that takes his blows, its width counted)
    wide = ModBoss_PlayerMark(play, &feet, &chest);
    hz->frame++;
    hz->landed = 0;
    hz->live = 0;
    // (Link's side's: never Link, a footing no hazard reaches)
    if (!MODBOSS_TARGETS_LINK(hz->targets)) {
        footing = MODBOSS_FOOT_GONE;
    }
    hit.guardFx = MOD_GUARDFX_NONE;
    hit.lift = 0.0f;
    hit.shove = 0.0f;
    for (i = 0; i < MOD_HAZARDS_MAX; i++) {
        ModBossHazard* h = &hz->hazard[i];

        if (h->timer <= 0) {
            continue;
        }
        h->timer--;
        hz->live |= 1 << i;
        dist = Math_Vec3f_DistXZ(link, &h->pos);
        hit.damage = h->damage;
        hit.flags = 0;
        hit.react = MOD_REACT_KNOCKDOWN;
        hit.knockback = 8.0f;
        hit.shove = 0.0f;
        switch (h->kind) {
            case MOD_HAZARD_RING:
                if (h->how & MODBOSS_RING_EASE) {
                    h->radius += (h->reach - h->radius) * h->speed;
                } else {
                    h->radius = CLAMP_MAX(h->radius + h->speed, h->reach);
                }
                // (A boss's own heavier wave: its throw and shove)
                if (hz->ringThrow != 0) {
                    hit.knockback = hz->ringThrow;
                }
                hit.shove = hz->ringShove;
                // Its edge passing under his feet, on the ground near its height: once
                if (!h->struck && (footing == MODBOSS_FOOT_GROUND) && (fabsf(dist - h->radius) < RING_BAND + wide) &&
                    (fabsf(link->y - h->pos.y) < RING_HEIGHT)) {
                    h->struck = true;
                    ModStrike(play, boss, &hit, &h->pos, Math_Vec3f_Yaw(&h->pos, link));
                }
                break;
            case MOD_HAZARD_FIRE:
                // Walking in it sets him alight (his iframes space the hurt)
                if ((footing == MODBOSS_FOOT_GROUND) && (dist < h->radius + wide) &&
                    (fabsf(link->y - h->pos.y) < RING_HEIGHT)) {
                    hit.react = MOD_REACT_HOP;
                    hit.flags = MOD_HIT_BURNS;
                    hit.knockback = 4.0f;
                    ModStrike(play, boss, &hit, &h->pos, Math_Vec3f_Yaw(&h->pos, link));
                }
                break;
            case MOD_HAZARD_ROCK:
                if (h->timer == 0) {
                    // It lands: whatever's under it is struck
                    ModFx_Explode(play, boss, &h->pos, h->radius, 0, 3);
                    hz->landed |= 1 << i;
                    if (MODBOSS_TARGETS_LINK(hz->targets) && (dist < h->radius + wide) &&
                        (link->y < h->pos.y + h->radius * 2.0f)) {
                        ModStrike(play, boss, &hit, &h->pos, Math_Vec3f_Yaw(&h->pos, link));
                    }
                }
                break;
        }
    }
}

static UNUSED void ModHazards_Draw(ModBossHazards* hz, PlayState* play) {
    Vec3f pos;
    s32 i;

    for (i = 0; i < MOD_HAZARDS_MAX; i++) {
        ModBossHazard* h = &hz->hazard[i];
        f32 left = (f32)h->timer / h->frames;

        if ((h->timer <= 0) || (hz->ownLook & (1 << h->kind))) {
            continue;
        }
        switch (h->kind) {
            case MOD_HAZARD_RING:
                // Flames along its edge, dying down as it spreads
                ModBoss_FlameRing(play, &h->pos, h->radius, RING_FLAMES, NULL, 0.006f + 0.01f * left, sModHazardPrim,
                                  sModHazardEnv, hz->frame);
                break;
            case MOD_HAZARD_FIRE:
                // Flames over it, going out at the end
                ModBoss_FlameRing(play, &h->pos, h->radius * 0.6f, 5, NULL,
                                  CLAMP_MAX(left * 4.0f, 1.0f) * h->radius * 0.0003f, sModHazardPrim, sModHazardEnv,
                                  hz->frame);
                break;
            case MOD_HAZARD_ROCK:
                // Its mark on the ground, growing as it nears, and the rock coming down on it (a ball of fire no
                // bigger than ROCK_SCALE_MAX: one falling on Link's spot filled the screen in front of the camera
                // with it, and hid every mark)
                ModBoss_FlameRing(play, &h->pos, h->radius, 8, NULL, 0.012f - 0.006f * left, sModHazardPrim,
                                  sModHazardEnv, h->timer);
                pos = h->pos;
                pos.y += ROCK_DROP * left;
                ModFx_DrawFlame(play, &pos, CLAMP_MAX(h->radius * 0.0004f, ROCK_SCALE_MAX), sModHazardRockPrim,
                                sModHazardRockEnv, hz->frame);
                break;
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// What only some hazards need

// A ring's edge, as the kit's own reaches Link (z_mod_boss_combat.c's RING_BAND, RING_HEIGHT)
#define MODBOSS_HAZARDS_RING_BAND 25.0f
#define MODBOSS_HAZARDS_RING_HEIGHT 40.0f

/**
 * ModHazards_Ring, starting `from` across (0 by Ring) and lasting `frames` (0: until it's spread `reach` at `speed`
 * a frame, as Ring's), spreading and striking as `how` says (MODBOSS_RING_*: a stomp's dust thrown out fast and slowing,
 * EASE, `speed` then the share of the way left it goes a frame; on Link's side across its whole width, WHOLE). Its
 * slot, or -1 (all in use)
 */
static UNUSED s32 ModBossHazards_RingEx(ModBossHazards* hz, Vec3f* pos, f32 from, f32 speed, f32 reach, s16 frames,
                                        s32 damage, s32 how) {
    s32 i = ModHazards_Ring(hz, pos, speed, reach, damage);
    ModBossHazard* h = &hz->hazard[i];

    if (i >= 0) {
        h->radius = from;
        h->how = how;
        if (frames > 0) {
            h->timer = h->frames = frames;
        }
    }
    return i;
}

/**
 * Every frame from its update: each ring's look as a row of `count` explosions along its edge (on the ground under
 * each), every `every` frames, turning as it spreads, the first with a small quake (a hellish wave). Its kind set in
 * `ownLook` (1 << MOD_HAZARD_RING), so ModHazards_Draw draws no flames for it
 */
static UNUSED void ModBossHazards_Blasts(ModBossHazards* hz, PlayState* play, Actor* boss, s32 count, s32 every) {
    Vec3f spot;
    f32 floorY;
    s32 i;
    s32 k;

    if ((every <= 0) || ((hz->frame % every) != 0)) {
        return;
    }
    for (i = 0; i < MOD_HAZARDS_MAX; i++) {
        ModBossHazard* h = &hz->hazard[i];

        if ((h->timer <= 0) || (h->kind != MOD_HAZARD_RING) || (h->radius <= 0.0f)) {
            continue;
        }
        for (k = 0; k < count; k++) {
            ModBoss_Offset(&spot, &h->pos, (s16)(k * (0x10000 / CLAMP_MIN(count, 1)) + hz->frame * 0x700), h->radius,
                           0.0f, 0.0f);
            floorY = ModBoss_FloorBelow(play, &spot, 150.0f);
            if (floorY > BGCHECK_Y_MIN) {
                spot.y = floorY;
            }
            ModFx_Explode(play, boss, &spot, 50.0f, 0, (k == 0) ? 2 : 0);
        }
    }
}

/**
 * Every frame from its update, after ModHazards_Update, for hazards on Link's side (`targets` ENEMIES or THINGS):
 * what they reach struck through `hb` (a ModBossHitbox of the boss's, inited with those targets, `flags`
 * MOD_HITBOX_*: a burning ground's MOD_HITBOX_FIRE), its spheres from `first` on (the boss's own blows keep
 * those before it), then the boss puts it up with ModHitbox_Update as for any blow of its: each that ran this
 * update (its last frame too), burning ground and a rock landing this frame a sphere each; a ring across its whole
 * width one as wide as it's spread (MODBOSS_RING_WHOLE), else each enemy its edge is passing under (on the ground near
 * its height). MOD_HITBOX_MAX spheres a frame at most. The next sphere free
 */
static UNUSED s32 ModBossHazards_StrikeOthers(ModBossHazards* hz, ModBossHitbox* hb, PlayState* play, s32 first,
                                              s32 flags) {
    Actor* actor;
    s32 n = first;
    s32 i;

    for (i = 0; (i < MOD_HAZARDS_MAX) && (n < MOD_HITBOX_MAX); i++) {
        ModBossHazard* h = &hz->hazard[i];

        if (!(hz->live & (1 << i)) || ((h->kind == MOD_HAZARD_ROCK) && !(hz->landed & (1 << i)))) {
            continue;
        }
        if ((h->kind == MOD_HAZARD_RING) && !(h->how & MODBOSS_RING_WHOLE)) {
            // Its edge: each enemy it's passing under
            for (actor = play->actorCtx.actorLists[ACTORCAT_ENEMY].first; (actor != NULL) && (n < MOD_HITBOX_MAX);
                 actor = actor->next) {
                if ((actor->update != NULL) &&
                    (fabsf(Math_Vec3f_DistXZ(&actor->world.pos, &h->pos) - h->radius) < MODBOSS_HAZARDS_RING_BAND) &&
                    (fabsf(actor->world.pos.y - h->pos.y) < MODBOSS_HAZARDS_RING_HEIGHT)) {
                    ModHitbox_Arm(hb, n++, &actor->world.pos, 30.0f, h->damage, MOD_ELEM_HURT, flags);
                }
            }
            continue;
        }
        // Burning ground, a rock as it lands, a ring across its whole width: a sphere as wide as it is
        ModHitbox_Arm(hb, n++, &h->pos, h->radius, h->damage,
                      (h->kind == MOD_HAZARD_FIRE) ? MOD_ELEM_BURN : MOD_ELEM_HURT, flags);
    }
    return n;
}

// ---------------------------------------------------------------------------------------------------------------------
// Fires for show

static UNUSED void ModBossFires_Clear(ModBossFires* fires) {
    fires->count = 0;
    fires->next = 0;
    // (Its givesWay is the boss's, kept)
}

/**
 * A fire at `pos`, `scale` its flames' size: burning from now (`delay` 0), catching in `delay` frames, or (-1) only
 * fuel for now (ModBossFires_Catch lights it). Once all 16 are in use, a lit one takes the place of a lit one of the
 * size `givesWay` names if there is one (the first), else of the oldest in turn; an unlit one then isn't added. Its
 * place, or -1
 */
static UNUSED s32 ModBossFires_Add(ModBossFires* fires, Vec3f* pos, s16 scale, s16 delay) {
    s32 i = fires->count;

    if (i < MODBOSS_FIRES_MAX) {
        fires->count++;
    } else if (delay < 0) {
        return -1;
    } else {
        for (i = 0; i < MODBOSS_FIRES_MAX; i++) {
            if ((fires->givesWay != 0) && (fires->scale[i] == fires->givesWay) && (fires->delay[i] == 0)) {
                break;
            }
        }
        if (i >= MODBOSS_FIRES_MAX) {
            i = fires->next;
            fires->next = (fires->next + 1) % MODBOSS_FIRES_MAX;
        }
    }
    fires->pos[i] = *pos;
    fires->scale[i] = scale;
    fires->delay[i] = delay;
    return i;
}

/**
 * Fire `i`, if it's only fuel, catches in `delay` frames (0: now)
 */
static UNUSED void ModBossFires_Catch(ModBossFires* fires, s32 i, s16 delay) {
    if ((i >= 0) && (i < fires->count) && (fires->delay[i] < 0)) {
        fires->delay[i] = CLAMP_MIN(delay, 1);
    }
}

/**
 * Every frame from its update: each catches with a whoosh when its delay's done, then burns (the kit's flames every 10
 * frames, a big one's smoke every 16)
 */
static UNUSED void ModBossFires_Update(ModBossFires* fires, PlayState* play) {
    static Color_RGBA8 sCatchPrim = { 255, 230, 110, 255 };
    static Color_RGBA8 sCatchEnv = { 255, 70, 0, 255 };
    Vec3f smoke;
    s32 i;

    fires->frame++;
    for (i = 0; i < fires->count; i++) {
        Vec3f* pos = &fires->pos[i];

        if (fires->delay[i] < 0) {
            continue;
        }
        if (fires->delay[i] > 0) {
            if (--fires->delay[i] != 0) {
                continue;
            }
            EffectSsDeadDb_Spawn(play, pos, &gZeroVec3f, &gZeroVec3f, &sCatchPrim, &sCatchEnv, 120, 25, 10);
            SoundSource_PlaySfxAtFixedWorldPos(play, pos, 30, NA_SE_EV_FLAME_IGNITION);
        }
        if (((fires->frame + i * 3) % 10) == 0) {
            ModFx_Fire(play, pos, fires->scale[i]);
        }
        if ((fires->scale[i] >= 80) && (((fires->frame + i * 5) % 16) == 0)) {
            smoke = *pos;
            smoke.y += 70.0f;
            ModFx_Smoke(play, &smoke);
        }
    }
}

#endif
