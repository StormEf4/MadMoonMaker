#ifndef MOD_ANIM_H
#define MOD_ANIM_H

#include "ultra64.h"
#include "z64animation.h"

/**
 * Mod: an actor that animates a skeleton of the mod's own (6.7) on the game's SkelAnime: a model made in Blender with
 * its armature, or a rig built in Python (tools/animkit.py), written by tools/import_model.py into the actor's
 * <model>_model.inc.c (and its <model>_model.h: its limbs' numbers) or into an object of the mod's own. The kit's
 * pieces are static functions in an overlay kit, src/kit/mod_anim.inc.c, which the actor includes once, after its own
 * header (`#include "kit/mod_anim.inc.c"`): an overlay pays only for what it calls, and nothing is in the code segment.
 * tools/kit.py new-actor ... --skeleton <model> writes an actor that uses them.
 *
 * - ModSkel_Init(skel, play, &<Skel>, &<first Anim>, this->jointTable, this->morphTable, <PFX>_LIMB_MAX, head): from
 *   Init: SkelAnime_InitFlex with the actor's own joint and morph tables (its struct's, <PFX>_LIMB_MAX long), its
 *   first animation looping; `head` the limb that turns toward Link (<PFX>_HEAD) or 0 for none.
 * - ModSkel_Update(skel, actor, play): from the actor's update, every frame: its animation a frame on, and its head
 *   turned a little further toward Link (only from its update: a time stop freezes both with it).
 * - ModSkel_Draw(skel, actor, play): from Draw: the skeleton drawn (SkelAnime_DrawFlexOpa), its head turned.
 * - ModSkel_DrawSetup(skel, actor, play, setup): the same after a setup display list of the caller's (Gfx_SetupDL37_Opa
 *   ...): a body of the game's own (tools/kit.py new-actor --body: a self-contained Flex skeleton named by symbol,
 *   nothing of it in the repo) draws after the one its vanilla actor's Draw sets up; Draw is this with
 *   Gfx_SetupDL25_Opa, the mod's own skeletons' materials setting themselves up after it.
 * - ModSkel_DrawEx(skel, actor, play, &pos, yaw, scale, postLimb): from Draw: the same at a place, turn and scale of its
 *   own (not the actor's: a body left where it fell, a look bigger than its actor), with `postLimb` (the game's
 *   PostLimbDrawOpa, NULL for none) after each limb, where the actor notes its limbs' points as drawn (a boss's weak
 *   spots) and may draw on the limb as the game's own actors do (a beard: its display list with the limb's matrix),
 *   never moving anything. The kit's own limb callback still turns the head and never skips a limb.
 * - ModSkel_DrawExSetup(skel, actor, play, &pos, yaw, scale, setup, postLimb): the same after a setup display list of
 *   the caller's (`setup`; NULL: none, the caller's own already on: one body drawn many times over, the Giants); `pos`
 *   NULL: under the matrix as it stands (`yaw` and `scale` not used: a body in a seat, drawn from its vehicle's).
 * - ModSkel_DrawFade(skel, actor, play, alpha) and ModSkel_DrawFadeEx(skel, actor, play, &pos, yaw, scale, alpha,
 *   postLimb): a skeleton whose rig fades as a whole (animkit's Rig(fade=True) or Skin(fade=True): a ghost, a spirit,
 *   a body fading out) drawn with the see-through faces (SkelAnime_DrawFlex on POLY_XLU_DISP, after
 *   Gfx_SetupDL25_Xlu), `alpha` (0-255) its environment colour's alpha, which its materials take; the Ex one at a place,
 *   turn and scale of its own, `postLimb` the game's PostLimbDraw (NULL for none), as ModSkel_DrawEx's. Never a
 *   skeleton's limbs drawn by hand to fade them. Compiled only into an actor that #defines MODSKEL_FADE before it
 *   includes the kit (every byte of an overlay comes off the actors' memory while it's loaded).
 * - ModAnim_Play(skelAnime, &<Anim>, loop, morph): plays an animation, looping or once, blended over `morph` frames
 *   from the pose it's in (0: at once); one already playing carries on (a once one that has ended starts again). A
 *   character that changes poses (a pose a move: the companion's guard, its punches) asks for one a frame, from its
 *   update, once it's decided: two plays in one frame start the blend again, so a pose changed several times in a frame
 *   never blends.
 * - ModAnim_Done(skelAnime): an animation played once has reached its last frame.
 * - ModAnim_At(skelAnime, &<Anim>, frame): that animation is playing and its frame `frame` came this update (a blow
 *   landing on its frame, a footstep's sound): asked from the update after ModSkel_Update (Animation_OnFrame).
 * - ModSkel_Turns(skel, turns, count): from Init, once (after ModSkel_Init, or ModLook_Init for a streamed look): the
 *   actor's own table of turns (ModSkelTurn turns[N] in its struct, each its limb set), each added to its limb's turn
 *   from the animation as it's drawn (the head's turn is the kit's own besides): a limb aimed or turned from code (a
 *   clock's hands, a gun aimed at Link, a tail that springs after its body), or a whole layer laid over the animation,
 *   a turn for every limb (a body's breathing, twitches and stride over its poses: the first boss's). The actor writes
 *   each one's `rot` from its update, never from Draw (a time stop freezes them with it); the limb callback still never
 *   skips a limb. Compiled only into an actor that #defines MODSKEL_TURNS before it includes the kit (the callback's
 *   loop with it).
 * - ModSkel_Move(skel, &move): from Init, once, with ModSkel_Turns (MODSKEL_TURNS): the actor's own Vec3f, the root's
 *   place moved by it as it's drawn (model units, the root's own frame as its parent's: a body put down on its feet, a
 *   bob, a seat lower than its rest). Written from the update with the turns, never from Draw.
 * - ModSkel_Pose(skel, pose, limbs) (MODSKEL_POSE): from the update, a pose (mod_pose.h: the pose layer's bends of
 *   fifteen joints about the character's own axes) laid over the animation as it's drawn, `limbs` the skeleton's limb
 *   for each joint (MODPOSE_JOINTS, 0 for a joint it hasn't), `pose` the actor's own (NULL: none). The kit's limb
 *   callback lays each bend on its limb after the head's turn and the turns from code (ModPose_Limb); a pose's never
 *   written into the joint table or a callback of the actor's own. Compiled only into an actor that #defines
 *   MODSKEL_POSE before it includes the kit.
 * - ModSkel_Lowest(skel, points, n, add): from the update (after ModSkel_Update and any blend), the lowest of `points`
 *   (each a ModSkelPoint: a limb's own point, model units) under the pose this frame, the root's place and every limb's
 *   turn (plus `add`'s, a table of turns by limb as the joint table numbers them, NULL for none), as the skeleton's own
 *   height in model units: what a character's feet are put back on the ground by (its heels, its toes, the fronts of
 *   its knees for a kneel), through ModSkel_Move, never a pose's legs worked out by hand. Compiled only into an actor
 *   that #defines MODSKEL_FEET.
 * - ModSkel_Points(limbIndex, points, n, out): from a limb callback the actor gives ModSkel_DrawEx (its postLimb),
 *   every point of `points` on that limb noted as it's drawn into `out` (world units: a head's eyes, a claw's tip),
 *   the same table ModSkel_Lowest reads. What's held on a limb (a gun, a can) is drawn there by the actor's postLimb
 *   with ModSkel_DrawOnLimb(play, dl) (its display list at the limb's matrix, the matrix pushed and popped round any
 *   turn of its own), and a point of the held thing noted with the game's Matrix_MultVec3f. Both compiled only into an
 *   actor that #defines MODSKEL_POINTS.
 * - ModSkel_PointsNow(skel, &pos, yaw, scale, points, n, out) (MODSKEL_POINTS): from the update, once this frame's pose
 *   and turns are set, every point of `points` where it will be drawn at that place, turn and scale (ModSkel_DrawEx's)
 *   into `out` (world units), before it's drawn: a blade's edge for its collider this frame, the head for the focus
 *   (The second boss's), never a frame late from the draw's.
 * - ModSkel_Hide(limbs) (MODSKEL_HIDE): from Draw, before the skeleton's draws, the limbs (MODSKEL_LIMB(<PFX>_LIMB_...)
 *   bits) drawn with nothing until it's changed, their matrices still taken: a thing held or worn some of the time (a
 *   sword drawn or not, a bandana on the head or round the arm: limbs of their own at the limb that holds them). The
 *   overlay's own, set every Draw (0: all drawn); never a limb skipped or scaled to nothing to hide it.
 *   ModSkel_HideEx(limbs, high): the same for a skeleton of more than 31 limbs, `high` the limbs from 32 on
 *   (MODSKEL_LIMB_HIGH bits).
 * - ModSkel_DrawKept(skel, actor, play, joints, &pos, yaw, scale) (MODSKEL_KEPT): from Draw, a pose the actor kept
 *   from an earlier frame (an afterimage: its own copy of the joint table, which it wrote from its update with whatever
 *   of its turns it keeps) drawn with the see-through faces after the caller's own setup (POLY_XLU_DISP: its surface,
 *   colour and alpha, a silhouette of one colour; the rig's materials only colours, Rig(colours_only=True)), at a
 *   place, turn and scale of its own, no turn from code added, hidden limbs hidden.
 *
 * Eased blends (a pose eased into rather than the game's linear morph, which jars where an old hand-posed character's
 * blend didn't: the companion's merge was up to 13.2 degrees off mid-change on linear morphs). An actor that eases
 * plays its animations with no morph of the game's (ModAnim_Play(..., 0)): the ease reads the animation's pose every
 * frame from the joint table after ModSkel_Update, and writes the eased pose back into it, from the update (a time stop
 * holds it).
 * - ModSkel_Smooth(skel, rate) (MODSKEL_SMOOTH): each turn and the root's place `rate` of the way (0 to 1) from where
 *   it was drawn to the animation's, the short way round, a binary angle at a time (an old pose table's
 *   `cur += (s16)(diff * rate)`, there once a step would round to nothing, so it ends on the animation's pose): the
 *   morph table keeps where it was (free while the game's morph isn't used: ModAnim_Play's morph 0, its morphWeight 0;
 *   a blend under way is the joint table off its animation's frame, what the play test reads).
 *   ModSkel_SmoothSnap(skel) from Init (after ModSkel_Init): where it is now, at once.
 * - ModSkel_Spring(skel, springs, rate, lag, damping) (MODSKEL_SPRING): each limb's turn springs to the animation's
 *   (`rate` how quick, 1 or more at once; `lag` and `damping` 0 to 100 a limb, NULL 100 each: how far behind it
 *   follows, how little it swings past), with a kick layer on top that springs back by itself: a body with
 *   follow-through, the arms trailing and swinging past (the first boss's). `springs` the actor's own ModSkelSpring
 *   table, one a limb (as the joint table numbers them less one: springs[0] the first limb's), `lag` and `damping` the
 *   same. Kept stable at any rate; an angle isn't wrapped (a change past half a turn goes the way the numbers go). The
 *   root's place isn't sprung. ModSkel_SpringSnap(skel, springs): at once, still, no kick (spawning, a pose snapped to:
 *   after the ModAnim_Play that puts it there). ModSkel_Kick(springs, limb, x, y, z): a jolt to a limb (binary angles),
 *   springing back by itself whatever its pose.
 *
 * The game's own calls do the rest (Animation_Change for a start frame or a speed, Animation_OnFrame for a moment in
 * an animation, a limb callback of the actor's own for more than a head). ModSkel sits right after the actor's Actor
 * in its struct, as the game's own actors keep their SkelAnime there: the play test reads its frame there.
 */
typedef struct ModSkelTurn {
    /* 0x00 */ s16 limb; // <PFX>_LIMB_<NAME> (from 1)
    /* 0x02 */ Vec3s rot; // Added to its turn as it's drawn: x down, y to its left, z rolling it (the limb's own axes)
} ModSkelTurn; // size = 0x8

typedef struct ModSkel {
    /* 0x00 */ SkelAnime skelAnime; // The game's own: its joint and morph tables are the actor's
    /* 0x44 */ Vec3s headRot;       // The head's turn toward Link, x down and y to its left, added as it's drawn
    /* 0x4A */ s16 headLimb;        // The limb that turns toward Link (<PFX>_LIMB_<NAME>, from 1), 0 for none
    /* 0x4C */ ModSkelTurn* turns;  // The actor's own turns from code (ModSkel_Turns), NULL for none
    /* 0x50 */ s16 turnCount;
    /* 0x54 */ Vec3f* move;         // The actor's own move of the root's place (ModSkel_Move), NULL for none
    /* 0x58 */ const struct ModPose* pose; // The pose laid over its animation (ModSkel_Pose), NULL for none
    /* 0x5C */ const u8* poseLimbs;        // Its limb for each of the pose's joints (MODPOSE_JOINTS, 0 for none)
} ModSkel; // size = 0x60

// A point on a limb (ModSkel_Lowest, ModSkel_Points): the limb (<PFX>_LIMB_<NAME>, from 1) and the point in its own
// frame (model units)
typedef struct ModSkelPoint {
    /* 0x00 */ s16 limb;
    /* 0x02 */ Vec3s pos;
} ModSkelPoint; // size = 0x8

// A limb's bit for ModSkel_Hide (<PFX>_LIMB_<NAME>, from 1: up to 31 limbs), and for a limb past them ModSkel_HideEx's
// second word (32 to 63: the Ossuary King's forty)
#define MODSKEL_LIMB(limb) (1u << (limb))
#define MODSKEL_LIMB_HIGH(limb) (1u << ((limb) - 32))

// A limb's spring (ModSkel_Spring): its turn's three angles as they move, and its kick's
typedef struct ModSkelSpring {
    /* 0x00 */ f32 angle[3];
    /* 0x0C */ f32 vel[3];
    /* 0x18 */ f32 kick[3];
    /* 0x24 */ f32 kickVel[3];
} ModSkelSpring; // size = 0x30

// A spring's speed (binary angle a frame) at most, how near it has to be to settle, and its kick's own spring, quick and
// loose enough to bounce once, whatever the pose's rate
#define MODSKEL_SPRING_MAX_VEL 0x1800
#define MODSKEL_SPRING_SETTLE 8.0f
#define MODSKEL_KICK_W 0.45f
#define MODSKEL_KICK_Z 0.45f

// How far a head turns toward Link (Actor_TrackPoint's limits: 45 degrees aside, 33 up or down), and from how far
// round: past it the head comes back to the front
#define MODSKEL_HEAD_YAW 0x1F40
#define MODSKEL_HEAD_PITCH 0x1770
#define MODSKEL_HEAD_SEES 0x4300

#endif
