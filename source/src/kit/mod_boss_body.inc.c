/*
 * File: mod_boss_body.inc.c
 * Description: Mod - the boss kit's overlay kit for a body of posed rigid parts without a skeleton: its pose eased,
 * its joints springing after it, and its stride (ModBossPose_Blend, ModBossJoint, ModBossWalk, mod_boss_show.h)
 *
 * Compiled into the boss's own overlay (its C file includes mod_boss.h, then this file:
 * #include "kit/mod_boss_body.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so it costs
 * the code segment nothing, and two overlays that include it never define one symbol. UNUSED: what a boss doesn't call
 * costs it little (IDO keeps an 8-byte stub of a static function nothing calls). A skeleton's limbs spring on the
 * skeleton kit instead (ModSkel_Spring, src/kit/mod_anim.inc.c: the first boss's), the same spring on its joint table.
 *
 * A time stop wins: pure arithmetic from the boss's own update, so a frozen boss holds its pose.
 */

#ifndef MOD_BOSS_BODY_INC_C
#define MOD_BOSS_BODY_INC_C

// Each of `count` joints' rotations `rate` of the way to `target`, the short way round (a joint never spins the long
// way past half a turn: the first boss's blend can, the second boss's can't)
static UNUSED void ModBossPose_Blend(Vec3s* pose, Vec3s* target, s32 count, f32 rate) {
    s32 i;
    s16 diff;

    for (i = 0; i < count; i++) {
        // The difference as a binary angle: never more than half a turn either way
        diff = target[i].x - pose[i].x;
        pose[i].x += (s16)(diff * rate);
        diff = target[i].y - pose[i].y;
        pose[i].y += (s16)(diff * rate);
        diff = target[i].z - pose[i].z;
        pose[i].z += (s16)(diff * rate);
    }
}

// Every frame from the boss's update: the stride follows `speed` (full at `fullSpeed`), going round `cycle` (binary
// angle) a unit walked. True on a footfall (twice a stride)
static UNUSED s32 ModBossWalk_Update(ModBossWalk* walk, f32 speed, f32 fullSpeed, f32 cycle) {
    s32 step = (s32)(walk->phase / 0x8000);

    Math_ApproachF(&walk->amount, (fullSpeed > 0.0f) ? CLAMP(fabsf(speed) / fullSpeed, 0.0f, 1.0f) : 0.0f, 0.25f,
                   0.15f);
    walk->phase += fabsf(speed) * cycle;
    if (walk->phase >= 0x10000) {
        walk->phase -= 0x10000;
    }
    return (s32)(walk->phase / 0x8000) != step;
}

// Its legs' and arms' swing (-amount to amount)
static UNUSED f32 ModBossWalk_Swing(ModBossWalk* walk) {
    return Math_SinS((s16)(s32)walk->phase) * walk->amount;
}

// A leg's lift (0 to amount: `left` for the other leg)
static UNUSED f32 ModBossWalk_Lift(ModBossWalk* walk, s32 left) {
    f32 s = Math_SinS((s16)((s32)walk->phase + (left ? 0x8000 : 0)));

    return (s > 0.0f) ? s * walk->amount : 0.0f;
}

// The body's bob (0 to amount, twice a stride)
static UNUSED f32 ModBossWalk_Bob(ModBossWalk* walk) {
    return fabsf(Math_SinS((s16)(s32)walk->phase)) * walk->amount;
}


// A joint's spring: its speed (binary angle a frame) at most, and how near it has to be to settle; its kick's own
// spring, quick and loose enough to bounce once, whatever the pose's rate
#define MODBOSS_JOINT_MAX_VEL 0x1800
#define MODBOSS_JOINT_SETTLE 8.0f
#define MODBOSS_JOINT_KICK_W 0.45f
#define MODBOSS_JOINT_KICK_Z 0.45f

static UNUSED void ModBoss_SnapJoints(ModBossJoint* joints, Vec3s* target, Vec3s* out, s32 count) {
    s32 i;

    for (i = 0; i < count; i++) {
        bzero(&joints[i], sizeof(ModBossJoint));
        joints[i].angle[0] = target[i].x;
        joints[i].angle[1] = target[i].y;
        joints[i].angle[2] = target[i].z;
        out[i] = target[i];
    }
}

/**
 * One axis a frame of a damped spring: `w` how stiff, `z` how damped. Stable without a frame-to-frame flip while
 * 2 z w <= 1 (the callers keep it so)
 */
static UNUSED void ModBoss_JointSpring(f32* angle, f32* vel, f32 target, f32 w, f32 z) {
    f32 err = target - *angle;

    *vel += w * w * err - 2.0f * z * w * *vel;
    *vel = CLAMP(*vel, -MODBOSS_JOINT_MAX_VEL, MODBOSS_JOINT_MAX_VEL);
    *angle += *vel;
}

static UNUSED void ModBoss_SpringJoints(ModBossJoint* joints, Vec3s* target, Vec3s* out, s32 count, f32 rate, u8* lag,
                                        u8* damping) {
    s32 i;
    s32 k;

    if (rate >= 1.0f) {
        ModBoss_SnapJoints(joints, target, out, count);
        return;
    }
    for (i = 0; i < count; i++) {
        ModBossJoint* j = &joints[i];
        f32 z = (damping != NULL) ? MAX(damping[i], 1) * 0.01f : 1.0f;
        f32 w = rate * 1.4f * ((lag != NULL) ? lag[i] * 0.01f : 1.0f);
        f32 to[3];
        s16* o = &out[i].x;

        to[0] = target[i].x;
        to[1] = target[i].y;
        to[2] = target[i].z;
        // Stable (the plan's Correction: capping at 0.85 diverges at full damping)
        if (w > 0.5f / z) {
            w = 0.5f / z;
        }
        for (k = 0; k < 3; k++) {
            if ((fabsf(to[k] - j->angle[k]) < MODBOSS_JOINT_SETTLE) && (fabsf(j->vel[k]) < MODBOSS_JOINT_SETTLE)) {
                j->angle[k] = to[k];
                j->vel[k] = 0.0f;
            } else {
                ModBoss_JointSpring(&j->angle[k], &j->vel[k], to[k], w, z);
            }
            ModBoss_JointSpring(&j->kick[k], &j->kickVel[k], 0.0f, MODBOSS_JOINT_KICK_W, MODBOSS_JOINT_KICK_Z);
            o[k] = (s16)(j->angle[k] + j->kick[k]);
        }
    }
}

static UNUSED void ModBoss_KickJoint(ModBossJoint* joint, s16 x, s16 y, s16 z) {
    joint->kickVel[0] += x;
    joint->kickVel[1] += y;
    joint->kickVel[2] += z;
}

#endif
