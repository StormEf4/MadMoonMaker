/*
 * File: mod_boss_orbs.inc.c
 * Description: Mod - the boss kit's overlay kit for orbs (ModBossOrbs, mod_boss.h)
 *
 * Balls of dark energy that home in on Link, fired, held round the boss's hands and launched (the first boss's).
 * Compiled into the boss's own overlay (its C file includes mod_boss.h, then this file: #include
 * "kit/mod_boss_orbs.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so it costs the code segment
 * nothing, and two overlays that include it never define one symbol. UNUSED: what a boss doesn't call costs it little
 * (IDO keeps an 8-byte stub of a static function nothing calls). Their state is the boss's own (ModBossOrbs, in its
 * struct); their blow on Link is the kit's own pieces' (ModBoss_StrikeWith), and what they test and draw with the code
 * segment's (ModBoss_LineSolid, ModFx_DrawFlame).
 *
 * A time stop wins: everything here is called from the boss's own update and draw, frozen with it.
 */

#ifndef MOD_BOSS_ORBS_INC_C
#define MOD_BOSS_ORBS_INC_C

#include "global.h"
#include "mod_boss.h"

static UNUSED u8 sOrbPrim[3] = { 210, 150, 255 };
static UNUSED u8 sOrbEnv[3] = { 70, 0, 140 };
static UNUSED Color_RGBA8 sOrbBurstPrim = { 220, 170, 255, 255 };
static UNUSED Color_RGBA8 sOrbBurstEnv = { 80, 0, 160, 255 };

static UNUSED void ModBossOrbs_Clear(ModBossOrbs* orbs) {
    s32 i;

    for (i = 0; i < MOD_BOSS_ORBS_MAX; i++) {
        orbs->orb[i].timer = 0;
    }
}

// One from `from`, starting along `velocity`, for `frames`: its slot (-1 with all of them out)
static UNUSED s32 ModBossOrbs_Fire(ModBossOrbs* orbs, Vec3f* from, Vec3f* velocity, s16 frames, s32 damage) {
    s32 i;

    for (i = 0; i < MOD_BOSS_ORBS_MAX; i++) {
        if (orbs->orb[i].timer <= 0) {
            orbs->orb[i].pos = *from;
            orbs->orb[i].velocity = *velocity;
            orbs->orb[i].timer = frames;
            orbs->orb[i].damage = damage;
            return i;
        }
    }
    return -1;
}

// One fired with no speed is held where the boss puts it each frame (still, it doesn't home), until it's launched
// along `velocity`. A slot of -1, or of an orb gone since, is let be
static UNUSED void ModBossOrbs_Hold(ModBossOrbs* orbs, s32 slot, Vec3f* pos) {
    if ((slot >= 0) && (orbs->orb[slot].timer > 0)) {
        orbs->orb[slot].pos = *pos;
        orbs->orb[slot].velocity = gZeroVec3f;
    }
}

static UNUSED void ModBossOrbs_Launch(ModBossOrbs* orbs, s32 slot, Vec3f* velocity) {
    if ((slot >= 0) && (orbs->orb[slot].timer > 0)) {
        orbs->orb[slot].velocity = *velocity;
    }
}

static UNUSED void ModBossOrbs_Burst(PlayState* play, Vec3f* pos) {
    s32 i;

    for (i = 0; i < 4; i++) {
        Vec3f vel;

        vel.x = Rand_CenteredFloat(4.0f);
        vel.y = Rand_ZeroFloat(3.0f);
        vel.z = Rand_CenteredFloat(4.0f);
        EffectSsDeadDb_Spawn(play, pos, &vel, &gZeroVec3f, &sOrbBurstPrim, &sOrbBurstEnv, 90, 10, 9);
    }
    SoundSource_PlaySfxAtFixedWorldPos(play, pos, 20, NA_SE_EN_EXTINCT);
}

// Every frame, from the boss's update: they turn towards Link (by `homing` of their speed each frame, 0 to 1), and
// burst on him (or his shield, up towards `boss`), on the ground, on walls, or when their time's up
static UNUSED void ModBossOrbs_Update(ModBossOrbs* orbs, PlayState* play, Actor* boss, f32 homing) {
    Vec3f feet;
    Vec3f chest;
    f32 wide;
    s32 i;

    // (Where the kit's pieces find him: his chest, or a body's that takes his blows, its width counted)
    wide = ModBoss_PlayerMark(play, &feet, &chest);
    orbs->frame++;
    for (i = 0; i < MOD_BOSS_ORBS_MAX; i++) {
        ModBossOrb* orb = &orbs->orb[i];
        Vec3f next;
        Vec3f hit;
        f32 speed;
        f32 dist;

        if (orb->timer <= 0) {
            continue;
        }
        orb->timer--;
        // Turning towards him, at the same speed
        speed = sqrtf(SQ(orb->velocity.x) + SQ(orb->velocity.y) + SQ(orb->velocity.z));
        dist = Math_Vec3f_DistXYZ(&orb->pos, &chest);
        if ((dist > 1.0f) && (speed > 0.1f)) {
            orb->velocity.x += ((chest.x - orb->pos.x) / dist * speed - orb->velocity.x) * homing;
            orb->velocity.y += ((chest.y - orb->pos.y) / dist * speed - orb->velocity.y) * homing;
            orb->velocity.z += ((chest.z - orb->pos.z) / dist * speed - orb->velocity.z) * homing;
        }
        next.x = orb->pos.x + orb->velocity.x;
        next.y = orb->pos.y + orb->velocity.y;
        next.z = orb->pos.z + orb->velocity.z;

        if (dist < 32.0f + wide) {
            // (His guard towards the boss takes it, pushed back)
            ModBoss_StrikeWith(play, boss, &boss->world.pos, Math_Vec3f_Yaw(&orb->pos, &chest), orb->damage,
                               MOD_REACT_KNOCKDOWN, 0, 10.0f, 12.0f);
            ModBossOrbs_Burst(play, &orb->pos);
            orb->timer = 0;
            continue;
        }
        if (ModBoss_LineSolid(play, &orb->pos, &next, &hit) ||
            (orb->timer == 0)) {
            ModBossOrbs_Burst(play, &orb->pos);
            orb->timer = 0;
            continue;
        }
        orb->pos = next;
    }
}

static UNUSED void ModBossOrbs_Draw(ModBossOrbs* orbs, PlayState* play) {
    s32 i;

    for (i = 0; i < MOD_BOSS_ORBS_MAX; i++) {
        ModBossOrb* orb = &orbs->orb[i];

        if (orb->timer > 0) {
            Vec3f base = orb->pos;

            // The flame stands on its base: lower it to centre it on the orb
            base.y -= 18.0f;
            ModFx_DrawFlame(play, &base, 0.012f + 0.002f * Math_SinS((orbs->frame + i * 7) * 0x2000), sOrbPrim,
                            sOrbEnv, orbs->frame + i * 11);
        }
    }
}

#endif
