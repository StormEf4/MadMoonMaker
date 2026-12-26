/*
 * File: z_mod_pose.c
 * Description: Mod: poses, the pose layer: bends of a body's joints about the character's own axes, laid over its
 * animation as it's drawn (see mod_pose.h)
 *
 * Made by tools/kit.py new-module. The code segment's because Player's draw asks it in every scene (the body kit's
 * ModBody_DrawBegin, the patch's call there: no vanilla line of its own) and because the state between the asker's
 * update and his draw is kept between actors; the bend itself (ModPose_Limb) is shared by his draw and by the mod's
 * actors' (the anim kit's limb callback, MODSKEL_POSE). Its row in the lifecycle dispatcher forgets Link's pose with
 * the scene.
 *
 * Every byte of it, .bss too, comes off the actors' memory in every scene (docs/how-it-works.md, "Memory").
 */

#include "global.h"
#include "mod_pose.h"

ModPoseState gModPose;

// Link's limb for each joint (MODPOSE_*): his skeleton's in every form. The hips are its root (his waist limb carries
// only his legs)
static const u8 sLinkLimbs[MODPOSE_JOINTS] = {
    PLAYER_LIMB_ROOT,           PLAYER_LIMB_UPPER_ROOT,    PLAYER_LIMB_HEAD,          PLAYER_LIMB_LEFT_SHOULDER,
    PLAYER_LIMB_LEFT_FOREARM,   PLAYER_LIMB_LEFT_HAND,     PLAYER_LIMB_RIGHT_SHOULDER, PLAYER_LIMB_RIGHT_FOREARM,
    PLAYER_LIMB_RIGHT_HAND,     PLAYER_LIMB_LEFT_THIGH,    PLAYER_LIMB_LEFT_SHIN,     PLAYER_LIMB_LEFT_FOOT,
    PLAYER_LIMB_RIGHT_THIGH,    PLAYER_LIMB_RIGHT_SHIN,    PLAYER_LIMB_RIGHT_FOOT,
};

// Each joint's own, the one it hangs from (-1: none)
static const s8 sParents[MODPOSE_JOINTS] = {
    -1,
    MODPOSE_HIPS,
    MODPOSE_CHEST,
    MODPOSE_CHEST,
    MODPOSE_LEFT_SHOULDER,
    MODPOSE_LEFT_ELBOW,
    MODPOSE_CHEST,
    MODPOSE_RIGHT_SHOULDER,
    MODPOSE_RIGHT_ELBOW,
    MODPOSE_HIPS,
    MODPOSE_LEFT_HIP,
    MODPOSE_LEFT_KNEE,
    MODPOSE_HIPS,
    MODPOSE_RIGHT_HIP,
    MODPOSE_RIGHT_KNEE,
};

// The skeleton's root limb: the whole body's place
#define MODPOSE_ROOT_LIMB 1
// A limb nearer straight up than this isn't straightened (there's no one way down)
#define MODPOSE_UP 0.999f

// A matrix's element at row r, column c (MtxF keeps its columns together: mf[column][row])
#define MODPOSE_AT(m, r, c) ((m).mf[c][r])

/**
 * out = a * b (rows by columns), or a's transpose * b: a turn undone. `out` neither of them
 */
static void ModPose_Mul(f32 out[3][3], f32 a[3][3], f32 b[3][3], s32 undo) {
    s32 r;
    s32 c;

    for (r = 0; r < 3; r++) {
        for (c = 0; c < 3; c++) {
            if (undo) {
                out[r][c] = a[0][r] * b[0][c] + a[1][r] * b[1][c] + a[2][r] * b[2][c];
            } else {
                out[r][c] = a[r][0] * b[0][c] + a[r][1] * b[1][c] + a[r][2] * b[2][c];
            }
        }
    }
}

/**
 * The stack's top's turn, its scale (`scale`) taken out
 */
static void ModPose_Get(f32 out[3][3], f32 scale) {
    MtxF m;
    s32 r;
    s32 c;

    Matrix_Get(&m);
    for (r = 0; r < 3; r++) {
        for (c = 0; c < 3; c++) {
            out[r][c] = MODPOSE_AT(m, r, c) / scale;
        }
    }
}

/**
 * Joint `j`'s bend in the world: about the character's axes, turned by its yaw (up, then forward, then its right-hand
 * axis)
 */
static void ModPose_Bend(f32 out[3][3], const ModPose* pose, s32 j, s16 yaw) {
    const Vec3s* bend = &pose->bend[j];

    Matrix_Push();
    Matrix_RotateYS(yaw, MTXMODE_NEW);
    Matrix_RotateYS(MODPOSE_RIGHT_SIDE(j) ? -bend->z : bend->z, MTXMODE_APPLY);
    Matrix_RotateZS(MODPOSE_RIGHT_SIDE(j) ? -bend->y : bend->y, MTXMODE_APPLY);
    Matrix_RotateXS(-bend->x, MTXMODE_APPLY);
    Matrix_RotateYS(-yaw, MTXMODE_APPLY);
    ModPose_Get(out, 1.0f);
    Matrix_Pop();
}

/**
 * Joint `j`'s bend after those of every joint it hangs from: how far the pose turns it from standing straight
 */
static void ModPose_Bends(f32 out[3][3], const ModPose* pose, const u8* limbs, s32 j, s16 yaw) {
    f32 bend[3][3];
    f32 sum[3][3];

    ModPose_Bend(out, pose, j, yaw);
    for (j = sParents[j]; j >= 0; j = sParents[j]) {
        if (limbs[j] != 0) {
            ModPose_Bend(bend, pose, j, yaw);
            ModPose_Mul(sum, out, bend, false);
            bcopy(sum, out, sizeof(sum));
        }
    }
}

/**
 * A straightened pose's limb (`straight`): `world`, its turn in the world as it'd be drawn (its parents' poses in it), made what
 * the pose says. What the animation had is what's left once its parents' turn is undone; an arm's or a leg's bone
 * (every skeleton's runs along its limb's x axis) is brought straight down (or part of the way) the shortest way, then
 * bent
 */
static void ModPose_Straight(f32 world[3][3], const ModPose* pose, const u8* limbs, s32 j, s16 yaw) {
    ModPoseState* state = &gModPose;
    f32 parent[3][3];
    f32 anim[3][3];
    f32 straight[3][3];
    f32 turn[3][3];
    Vec3f bone;
    Vec3f to;
    Vec3f axis;
    f32 part = pose->straight / (f32)MODPOSE_STRAIGHT;
    f32 k;
    s32 limb = (j >= MODPOSE_LEFT_SHOULDER);
    s32 up = sParents[j];

    if (limb && (up >= MODPOSE_LEFT_SHOULDER) && (state->straightJoint == up)) {
        bcopy(state->straightTurn, parent, sizeof(parent));
    } else if (up >= 0) {
        ModPose_Bends(parent, pose, limbs, up, yaw);
    } else {
        bzero(parent, sizeof(parent));
        parent[0][0] = parent[1][1] = parent[2][2] = 1.0f;
    }
    ModPose_Mul(anim, parent, world, true);
    if ((j == MODPOSE_LEFT_WRIST) || (j == MODPOSE_RIGHT_WRIST)) {
        // A hand goes on in line with its forearm, straightened with it
        ModPose_Bend(straight, pose, j, yaw);
        ModPose_Mul(turn, straight, parent, false);
    } else {
        ModPose_Bends(turn, pose, limbs, j, yaw);
        bone.x = anim[0][0];
        bone.y = anim[1][0];
        bone.z = anim[2][0];
        if (limb && (j != MODPOSE_LEFT_ANKLE) && (j != MODPOSE_RIGHT_ANKLE) && (bone.y < MODPOSE_UP)) {
            // The shortest turn from the bone's way to straight down, or as far toward it as it's straightened
            to.x = bone.x * (1.0f - part);
            to.y = bone.y * (1.0f - part) - part;
            to.z = bone.z * (1.0f - part);
            k = 1.0f / sqrtf(SQ(to.x) + SQ(to.y) + SQ(to.z) + 1e-9f);
            to.x *= k;
            to.y *= k;
            to.z *= k;
            axis.x = bone.y * to.z - bone.z * to.y;
            axis.y = bone.z * to.x - bone.x * to.z;
            axis.z = bone.x * to.y - bone.y * to.x;
            k = bone.x * to.x + bone.y * to.y + bone.z * to.z;
            straight[0][0] = straight[1][1] = straight[2][2] = k;
            k = 1.0f / (1.0f + k + 1e-6f);
            straight[0][0] += SQ(axis.x) * k;
            straight[1][1] += SQ(axis.y) * k;
            straight[2][2] += SQ(axis.z) * k;
            straight[0][1] = axis.x * axis.y * k - axis.z;
            straight[1][0] = axis.x * axis.y * k + axis.z;
            straight[0][2] = axis.x * axis.z * k + axis.y;
            straight[2][0] = axis.x * axis.z * k - axis.y;
            straight[1][2] = axis.y * axis.z * k - axis.x;
            straight[2][1] = axis.y * axis.z * k + axis.x;
            bcopy(turn, parent, sizeof(parent));
            ModPose_Mul(turn, parent, straight, false);
        }
    }
    ModPose_Mul(world, turn, anim, false);
    if (limb) {
        state->straightJoint = j;
        bcopy(turn, state->straightTurn, sizeof(turn));
    }
}

/**
 * Joint `limbs`'s bend laid on limb `limbIndex`'s turn `rot`, before its matrix is built (the stack's top its
 * parent's): the bend made about the character's axes in the world (its actor's yaw), carried into the limb's own
 * frame through its parent's, so the limb turns about its own pivot and everything it carries with it. The root limb's
 * place `pos` moved up by the pose's lift
 */
void ModPose_Limb(const ModPose* pose, const u8* limbs, s32 limbIndex, Vec3f* pos, Vec3s* rot, Actor* actor) {
    const Vec3s* bend;
    MtxF turned;
    f32 parent[3][3];
    f32 world[3][3];
    f32 own[3][3];
    f32 anim[3][3];
    s32 j;
    s32 r;
    s32 c;
    f32 scale;

    if ((pose == NULL) || (actor == NULL)) {
        return;
    }
    Matrix_Get(&turned);
    // (its parent's scale: every way the same)
    scale = sqrtf(SQ(MODPOSE_AT(turned, 0, 0)) + SQ(MODPOSE_AT(turned, 1, 0)) + SQ(MODPOSE_AT(turned, 2, 0)));
    if (scale < 1e-6f) {
        return;
    }
    if ((limbIndex == MODPOSE_ROOT_LIMB) && (pose->lift != 0)) {
        pos->x += MODPOSE_AT(turned, 1, 0) * pose->lift / SQ(scale);
        pos->y += MODPOSE_AT(turned, 1, 1) * pose->lift / SQ(scale);
        pos->z += MODPOSE_AT(turned, 1, 2) * pose->lift / SQ(scale);
    }
    for (j = 0; j < MODPOSE_JOINTS; j++) {
        if (limbs[j] == limbIndex) {
            break;
        }
    }
    if (j == MODPOSE_JOINTS) {
        return;
    }
    bend = &pose->bend[j];
    if ((pose->straight == 0) && (bend->x == 0) && (bend->y == 0) && (bend->z == 0)) {
        return;
    }
    ModPose_Get(parent, scale);
    Matrix_Push();
    Matrix_RotateZYX(rot->x, rot->y, rot->z, MTXMODE_APPLY);
    ModPose_Get(world, scale);
    if (pose->straight != 0) {
        ModPose_Straight(world, pose, limbs, j, actor->shape.rot.y);
    } else {
        ModPose_Bend(own, pose, j, actor->shape.rot.y);
        bcopy(world, anim, sizeof(anim));
        ModPose_Mul(world, own, anim, false);
    }
    // ... carried into the parent's frame (its turn undone), and read back as the draw builds it (z, then y, then x)
    ModPose_Mul(own, parent, world, true);
    Matrix_Translate(0.0f, 0.0f, 0.0f, MTXMODE_NEW);
    Matrix_Get(&turned);
    for (r = 0; r < 3; r++) {
        for (c = 0; c < 3; c++) {
            MODPOSE_AT(turned, r, c) = own[r][c];
        }
    }
    Matrix_MtxFToZYXRot(&turned, rot, false);
    Matrix_Pop();
}

void ModPose_Link(PlayState* play, const ModPose* pose) {
    gModPose.link = pose;
    gModPose.linkFrame = play->state.frames;
}

static s32 ModPose_LinkOverride(PlayState* play, s32 limbIndex, Gfx** dList, Vec3f* pos, Vec3s* rot, Actor* thisx) {
    if ((gModPose.linkGame != NULL) && gModPose.linkGame(play, limbIndex, dList, pos, rot, thisx)) {
        // (Player drew it himself: nothing of the pose's)
        return true;
    }
    ModPose_Limb(gModPose.link, sLinkLimbs, limbIndex, pos, rot, thisx);
    return false;
}

void ModPose_LinkDraw(PlayState* play, Actor* actor, OverrideLimbDrawFlex* override) {
    if ((gModPose.link == NULL) || (gModPose.linkFrame != play->state.frames) ||
        (actor != &GET_PLAYER(play)->actor)) {
        return;
    }
    gModPose.linkGame = *override;
    *override = ModPose_LinkOverride;
}

/**
 * A new scene, before its actors are spawned: the pose asked was its asker's, gone with the old scene
 */
void ModPose_OnSceneStart(PlayState* play) {
    gModPose.link = NULL;
}
