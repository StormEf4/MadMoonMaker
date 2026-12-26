#ifndef MOD_POSE_H
#define MOD_POSE_H

#include "ultra64.h"
#include "z64math.h"
#include "z64animation.h"

struct PlayState;
struct Actor;

/**
 * Mod: poses, the pose layer (z_mod_pose.c; docs/how-it-works.md, "Poses: bends layered over an animation"). A pose
 * bends a body's fifteen joints (MODPOSE_*: the hips, chest and head, each arm's shoulder, elbow and wrist, each leg's
 * hip, knee and ankle), each joint by three angles about the character's own axes, not its limb's: so one pose means
 * the same on any skeleton (Link's in every form, every person's), however its limbs' axes lie, and a mannequin drawn
 * in the maker's editor shows what the game will. Each bend turns the joint's limb (and all it carries) about its own
 * pivot, laid over whatever the animation puts it in, as the limb's drawn:
 * - x, about the character's right-hand axis: a part that hangs down swings forward for x > 0 (an arm raised in front,
 *   a forearm bent up at the elbow), a part that points up leans back (the head looks up, the chest leans back);
 * - y, about the character's forward axis: a part that hangs down swings outward, away from the body, for y > 0 on
 *   either side (the right side's mirrored); a part on the middle (the hips, chest, head) leans to the character's
 *   right;
 * - z, about the character's up axis: a part on the middle turns to the character's left for z > 0, a limb on either
 *   side twists outward (the right side's mirrored).
 * Applied as up, then forward, then right: z, then y, then x. Binary angles (0x4000 a quarter turn).
 *
 * A pose with `straight` at MODPOSE_STRAIGHT is the whole stance, not a bend laid over the animation's: its arms and
 * legs hang straight down before their bends whatever the animation does with them (its feet flat, its hands in line
 * with its forearms), so a pose with no bends stands like a doll, and a pose reads the same whoever wears it; its hips,
 * chest and head keep the animation's (a hunched body stays its own). Between 0 and that, they're brought part of the
 * way: a move eases into it from the animation and out again. For a move that has to be exact, and a stop motion film
 * (over one held frame of a standing animation). Every pose's `lift` moves the whole body up from where its actor stands (game units;
 * below 0: down, sat or crouched), the actor itself (its shadow, its collision) left on the ground.
 *
 * - ModPose_Limb(pose, limbs, limbIndex, pos, rot, actor): from a limb callback, before the limb's matrix is built (an
 *   OverrideLimbDrawFlex's `pos` and `rot`, the matrix stack's top its parent's): `limbs` the skeleton's limb for each joint
 *   (MODPOSE_JOINTS of them, from 1, 0 for a joint it hasn't). An actor of the mod's asks it through the anim kit
 *   (ModSkel_Pose, MODSKEL_POSE), never a callback of its own.
 * - ModPose_Link(play, pose): Link posed this frame, asked every frame it's wanted from the asker's update (a
 *   cutscene's, holding him), `pose` the asker's own (read as he's drawn this frame); never his joint table or a limb
 *   callback of his by hand. The body kit's draw (ModBody_DrawBegin) lays it over him, in any form or body drawn on
 *   his skeleton (an own body draws itself, unposed).
 */

#define MODPOSE_HIPS 0           // The whole body, at the hips
#define MODPOSE_CHEST 1          // The upper body, at the waist
#define MODPOSE_HEAD 2
#define MODPOSE_LEFT_SHOULDER 3  // The upper arm, at the shoulder
#define MODPOSE_LEFT_ELBOW 4     // The forearm, at the elbow
#define MODPOSE_LEFT_WRIST 5     // The hand, at the wrist
#define MODPOSE_RIGHT_SHOULDER 6
#define MODPOSE_RIGHT_ELBOW 7
#define MODPOSE_RIGHT_WRIST 8
#define MODPOSE_LEFT_HIP 9       // The thigh, at the hip
#define MODPOSE_LEFT_KNEE 10     // The shin, at the knee
#define MODPOSE_LEFT_ANKLE 11    // The foot, at the ankle
#define MODPOSE_RIGHT_HIP 12
#define MODPOSE_RIGHT_KNEE 13
#define MODPOSE_RIGHT_ANKLE 14
#define MODPOSE_JOINTS 15

// Whether joint `j` is on the character's right (its outward bends mirrored)
#define MODPOSE_RIGHT_SIDE(j)                                                         \
    ((((j) >= MODPOSE_RIGHT_SHOULDER) && ((j) <= MODPOSE_RIGHT_WRIST)) ||             \
     ((j) >= MODPOSE_RIGHT_HIP))

// A pose's `straight`: its arms and legs all the way straight before their bends, whatever the animation's (above)
#define MODPOSE_STRAIGHT 255

// A pose: each joint's bend (x, y, z as above), the asker's own
typedef struct ModPose {
    /* 0x00 */ Vec3s bend[MODPOSE_JOINTS];
    /* 0x5A */ s16 lift; // The body moved up from its actor's place (game units), 0: as the animation has it
    /* 0x5C */ u8 straight; // How far its arms and legs are straightened first (0 not at all to MODPOSE_STRAIGHT)
    /* 0x5D */ u8 pad;
} ModPose; // size = 0x5E

// What it keeps in RAM: Link's pose asked this frame (until the scene changes: reset in OnSceneStart), and the arm or leg
// being straightened as it's drawn (each of its joints is drawn straight after the one it hangs from)
typedef struct ModPoseState {
    /* 0x00 */ const ModPose* link;          // The pose asked for Link, NULL for none
    /* 0x04 */ u32 linkFrame;                // The frame it was asked (play->state.frames): drawn only that frame
    /* 0x08 */ OverrideLimbDrawFlex linkGame; // Player's own limb callback for the draw it's laid over
    /* 0x0C */ s32 straightJoint;            // The arm's or leg's joint last drawn (MODPOSE_*)
    /* 0x10 */ f32 straightTurn[3][3];       // How far it was turned in the world from what the animation had
} ModPoseState; // size = 0x34

extern ModPoseState gModPose;

void ModPose_Limb(const ModPose* pose, const u8* limbs, s32 limbIndex, Vec3f* pos, Vec3s* rot, struct Actor* actor);
void ModPose_Link(struct PlayState* play, const ModPose* pose);

// The body kit's (ModBody_DrawBegin, z_mod_body.c): Player's limb callback `*override` wrapped by the pose layer's
// while a pose was asked for him this frame
void ModPose_LinkDraw(struct PlayState* play, struct Actor* actor, OverrideLimbDrawFlex* override);

// The dispatcher's (z_mod_hooks.c)
void ModPose_OnSceneStart(struct PlayState* play);

#endif
