/*
 * Mod: the skeleton kit (6.7), an overlay kit: static functions an actor includes once, after its own header
 * (`#include "kit/mod_anim.inc.c"`), so they're compiled into its overlay and IDO drops the ones it doesn't call.
 * What each does is src/mod_anim.h's. Everything here runs from the actor's update or its draw: a time stop freezes the
 * animation and the head's turn with the actor's update, and the draw only draws.
 */

#ifndef MOD_ANIM_INC_C
#define MOD_ANIM_INC_C
// (Guarded: the look kit includes it too, so an actor may include both)

#include "mod_anim.h"

// The skeleton being drawn, for its limb callback (one draw at a time, set and cleared around SkelAnime_DrawFlexOpa:
// the game's callbacks are given the actor, not the skeleton)
static ModSkel* sModSkelDrawn;

static UNUSED void ModSkel_Init(ModSkel* skel, PlayState* play, FlexSkeletonHeader* skeleton,
                                AnimationHeader* animation, Vec3s* jointTable, Vec3s* morphTable, s32 limbMax,
                                s32 headLimb) {
    SkelAnime_InitFlex(play, &skel->skelAnime, skeleton, animation, jointTable, morphTable, limbMax);
    skel->headRot.x = skel->headRot.y = skel->headRot.z = 0;
    skel->headLimb = headLimb;
}

/**
 * Plays an animation, looping or once, blended over `morph` frames from the pose it's in (the new one already
 * playing: Animation_Change's negative morph, as the game's actors mostly blend). One already playing carries on, but
 * a once one that has ended starts again
 */
static UNUSED void ModAnim_Play(SkelAnime* skelAnime, AnimationHeader* animation, s32 loop, f32 morph) {
    if ((skelAnime->animation == animation) &&
        ((skelAnime->mode <= ANIMMODE_LOOP_INTERP) || (skelAnime->curFrame != skelAnime->endFrame))) {
        return;
    }
    Animation_Change(skelAnime, animation, 1.0f, 0.0f, Animation_GetLastFrame(animation),
                     loop ? ANIMMODE_LOOP : ANIMMODE_ONCE, -morph);
}

/**
 * That animation is playing and its frame `frame` came this update (Animation_OnFrame: the frame passed since the
 * last), asked after ModSkel_Update (a macro: nothing of it in an actor that never asks)
 */
#define ModAnim_At(sk, anim, frame) (((sk)->animation == (anim)) && Animation_OnFrame((sk), (frame)))

#ifdef MODSKEL_LOOKS
// A look's limbs' display lists swapped in as the skeleton's drawn (the look kit's ModLook_DrawLimbs: a row of its
// skeleton's looks' table, by limb as a limb callback numbers them), NULL for the skeleton's own
static Gfx** sModSkelLimbDLs;
#endif

#ifdef MODSKEL_HIDE
// The limbs drawn with nothing (ModSkel_Hide: MODSKEL_LIMB bits; ModSkel_HideEx: the limbs past 31 too, MODSKEL_LIMB_HIGH
// bits), their matrices still taken
static u32 sModSkelHidden;
static u32 sModSkelHiddenHigh;

/**
 * From Draw, before the skeleton's draws: the limbs (MODSKEL_LIMB(<PFX>_LIMB_<NAME>) bits) drawn with nothing in this
 * overlay's draws from now until it's changed (0: every limb drawn), their matrices still taken (never a limb skipped):
 * a thing held or worn only some of the time (a sword drawn, a bandana on the head or round the arm). The overlay's
 * own, not the skeleton's: an actor sets it every Draw. Compiled only into an actor that #defines MODSKEL_HIDE
 */
static UNUSED void ModSkel_Hide(u32 limbs) {
    sModSkelHidden = limbs;
    sModSkelHiddenHigh = 0;
}

/**
 * The same for a skeleton of more than 31 limbs: `limbs` the first 31 (MODSKEL_LIMB bits), `high` limbs 32 to 63
 * (MODSKEL_LIMB_HIGH bits)
 */
static UNUSED void ModSkel_HideEx(u32 limbs, u32 high) {
    sModSkelHidden = limbs;
    sModSkelHiddenHigh = high;
}
#endif

#ifdef MODSKEL_POSE
#include "mod_pose.h"

/**
 * A pose laid over the animation as it's drawn (mod_pose.h), `limbs` the skeleton's limb for each joint: from the
 * update, every frame it changes (NULL: none). Compiled only into an actor that asks for it (#define MODSKEL_POSE)
 */
static UNUSED void ModSkel_Pose(ModSkel* skel, const ModPose* pose, const u8* limbs) {
    skel->pose = pose;
    skel->poseLimbs = limbs;
}
#endif

#ifdef MODSKEL_TURNS
/**
 * The actor's own turns from code (its struct's table, each its limb), added as each limb's drawn: set once from Init.
 * Compiled only into an actor that asks for it (#define MODSKEL_TURNS before it includes this kit: every byte of an
 * overlay comes off the actors' memory while it's loaded)
 */
static UNUSED void ModSkel_Turns(ModSkel* skel, ModSkelTurn* turns, s32 count) {
    skel->turns = turns;
    skel->turnCount = count;
}

/**
 * The actor's own move of the root's place (its struct's Vec3f, model units), added as it's drawn: set once from Init
 */
static UNUSED void ModSkel_Move(ModSkel* skel, Vec3f* move) {
    skel->move = move;
}
#endif

#ifdef MODSKEL_SMOOTH
/**
 * The eased blend's start: where it is now, at once (from Init, after ModSkel_Init; the morph table keeps where it's
 * drawn)
 */
static UNUSED void ModSkel_SmoothSnap(ModSkel* skel) {
    SkelAnime* skelAnime = &skel->skelAnime;
    s32 i;

    for (i = 0; i < skelAnime->limbCount; i++) {
        skelAnime->morphTable[i] = skelAnime->jointTable[i];
    }
}

/**
 * Every frame from the update, after ModSkel_Update: each turn and the root's place `rate` of the way from where it was
 * drawn (the morph table) to the animation's (the joint table), the short way round, written into both. The game's own
 * morph isn't used (ModAnim_Play's morph 0), so its morphWeight stays 0: a blend under way is the joint table off the
 * animation's own frame, and it ends on it exactly. Compiled only into an actor that #defines MODSKEL_SMOOTH
 */
static UNUSED void ModSkel_Smooth(ModSkel* skel, f32 rate) {
    SkelAnime* skelAnime = &skel->skelAnime;
    s16* cur = &skelAnime->morphTable[0].x;
    s16* next = &skelAnime->jointTable[0].x;
    s32 i;

    for (i = 0; i < skelAnime->limbCount * 3; i++) {
        s16 diff = next[i] - cur[i];
        s16 step = (s16)(diff * rate);

        // A step too small to move it: there (the ease ends on the animation's own pose, not a few units short)
        cur[i] = (step == 0) ? next[i] : (s16)(cur[i] + step);
        next[i] = cur[i];
    }
}
#endif

#ifdef MODSKEL_SPRING
/**
 * The springs on the pose the joint table holds now, still, with no kick (from Init after ModSkel_Init, or after the
 * ModAnim_Play that snaps to a pose)
 */
static UNUSED void ModSkel_SpringSnap(ModSkel* skel, ModSkelSpring* springs) {
    Vec3s* joints = skel->skelAnime.jointTable;
    s32 i;

    for (i = 1; i < skel->skelAnime.limbCount; i++) {
        ModSkelSpring* s = &springs[i - 1];

        bzero(s, sizeof(ModSkelSpring));
        s->angle[0] = joints[i].x;
        s->angle[1] = joints[i].y;
        s->angle[2] = joints[i].z;
    }
}

// One axis a frame of a damped spring: `w` how stiff, `z` how damped (stable while 2 z w <= 1: the callers keep it so)
static void ModSkel_SpringAxis(f32* angle, f32* vel, f32 target, f32 w, f32 z) {
    f32 err = target - *angle;

    *vel += w * w * err - 2.0f * z * w * *vel;
    *vel = CLAMP(*vel, -MODSKEL_SPRING_MAX_VEL, MODSKEL_SPRING_MAX_VEL);
    *angle += *vel;
}

/**
 * Every frame from the update, after ModSkel_Update: each limb's turn springs toward the animation's (the joint table),
 * written back into it with its kick on top; `rate` how quick (1 or more: at once, ModSkel_SpringSnap), `lag` and
 * `damping` each limb's (0 to 100; NULL: 100 each). Compiled only into an actor that #defines MODSKEL_SPRING
 */
static UNUSED void ModSkel_Spring(ModSkel* skel, ModSkelSpring* springs, f32 rate, u8* lag, u8* damping) {
    Vec3s* joints = skel->skelAnime.jointTable;
    s32 i;
    s32 k;

    if (rate >= 1.0f) {
        ModSkel_SpringSnap(skel, springs);
        return;
    }
    for (i = 1; i < skel->skelAnime.limbCount; i++) {
        ModSkelSpring* s = &springs[i - 1];
        f32 z = (damping != NULL) ? MAX(damping[i - 1], 1) * 0.01f : 1.0f;
        f32 w = rate * 1.4f * ((lag != NULL) ? lag[i - 1] * 0.01f : 1.0f);
        f32 to[3];
        s16* o = &joints[i].x;

        to[0] = joints[i].x;
        to[1] = joints[i].y;
        to[2] = joints[i].z;
        // Stable (a spring past 0.5 / damping diverges)
        if (w > 0.5f / z) {
            w = 0.5f / z;
        }
        for (k = 0; k < 3; k++) {
            if ((fabsf(to[k] - s->angle[k]) < MODSKEL_SPRING_SETTLE) && (fabsf(s->vel[k]) < MODSKEL_SPRING_SETTLE)) {
                s->angle[k] = to[k];
                s->vel[k] = 0.0f;
            } else {
                ModSkel_SpringAxis(&s->angle[k], &s->vel[k], to[k], w, z);
            }
            ModSkel_SpringAxis(&s->kick[k], &s->kickVel[k], 0.0f, MODSKEL_KICK_W, MODSKEL_KICK_Z);
            o[k] = (s16)(s->angle[k] + s->kick[k]);
        }
    }
}

/**
 * A jolt to one limb (<PFX>_LIMB_<NAME>, from 1; binary angles), springing back by itself whatever its pose
 */
static UNUSED void ModSkel_Kick(ModSkelSpring* springs, s32 limb, s16 x, s16 y, s16 z) {
    ModSkelSpring* s = &springs[limb - 1];

    s->kickVel[0] += x;
    s->kickVel[1] += y;
    s->kickVel[2] += z;
}
#endif

#ifdef MODSKEL_FEET
static void ModSkel_LowestLimb(ModSkel* skel, void** limbs, s32 index, ModSkelPoint* points, s32 n, Vec3s* add,
                               f32* lowest) {
    StandardLimb* limb = Lib_SegmentedToVirtual(limbs[index]);
    Vec3s* joints = skel->skelAnime.jointTable;
    Vec3f pos;
    Vec3f at;
    Vec3s rot;
    s32 i;

    Matrix_Push();
    if (index == 0) {
        pos.x = joints[0].x;
        pos.y = joints[0].y;
        pos.z = joints[0].z;
    } else {
        pos.x = limb->jointPos.x;
        pos.y = limb->jointPos.y;
        pos.z = limb->jointPos.z;
    }
    rot = joints[index + 1];
    if (add != NULL) {
        rot.x += add[index + 1].x;
        rot.y += add[index + 1].y;
        rot.z += add[index + 1].z;
    }
    Matrix_TranslateRotateZYX(&pos, &rot);
    for (i = 0; i < n; i++) {
        if (points[i].limb == index + 1) {
            at.x = points[i].pos.x;
            at.y = points[i].pos.y;
            at.z = points[i].pos.z;
            Matrix_MultVec3f(&at, &at);
            if (at.y < *lowest) {
                *lowest = at.y;
            }
        }
    }
    if (limb->child != LIMB_DONE) {
        ModSkel_LowestLimb(skel, limbs, limb->child, points, n, add, lowest);
    }
    Matrix_Pop();
    if (limb->sibling != LIMB_DONE) {
        ModSkel_LowestLimb(skel, limbs, limb->sibling, points, n, add, lowest);
    }
}

/**
 * From the update: the lowest of `points` (each a limb's own point) under the pose this frame (the joint table, plus
 * `add`'s turns by limb, NULL none), as the skeleton's own height (model units, its root's place included). The root's
 * move (ModSkel_Move) and the actor's own matrix aren't in it. Compiled only into an actor that #defines MODSKEL_FEET
 */
static UNUSED f32 ModSkel_Lowest(ModSkel* skel, ModSkelPoint* points, s32 n, Vec3s* add) {
    f32 lowest = 32767.0f;

    Matrix_Push();
    Matrix_Translate(0.0f, 0.0f, 0.0f, MTXMODE_NEW);
    ModSkel_LowestLimb(skel, skel->skelAnime.skeleton, 0, points, n, add, &lowest);
    Matrix_Pop();
    return lowest;
}
#endif

#ifdef MODSKEL_POINTS
/**
 * From a limb callback of the actor's (ModSkel_DrawEx's postLimb): each of `points` on limb `limbIndex` as it's drawn,
 * into `out` (world units), the rest left as they are. This and ModSkel_DrawOnLimb are compiled only into an actor that
 * #defines MODSKEL_POINTS
 */
static UNUSED void ModSkel_Points(s32 limbIndex, ModSkelPoint* points, s32 n, Vec3f* out) {
    Vec3f at;
    s32 i;

    for (i = 0; i < n; i++) {
        if (points[i].limb == limbIndex) {
            at.x = points[i].pos.x;
            at.y = points[i].pos.y;
            at.z = points[i].pos.z;
            Matrix_MultVec3f(&at, &out[i]);
        }
    }
}

/**
 * From a limb callback of the actor's: a display list of its own (a held thing) drawn at the limb's matrix as it
 * stands (pushed and turned by the actor first if it's held at a turn of its own)
 */
static UNUSED void ModSkel_DrawOnLimb(PlayState* play, Gfx* dl) {
    OPEN_DISPS(play->state.gfxCtx);

    MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_OPA_DISP++, dl);

    CLOSE_DISPS(play->state.gfxCtx);
}
#endif

/**
 * An animation played once has reached its last frame
 */
static UNUSED s32 ModAnim_Done(SkelAnime* skelAnime) {
    return ((skelAnime->mode == ANIMMODE_ONCE) || (skelAnime->mode == ANIMMODE_ONCE_INTERP)) &&
           (skelAnime->curFrame == skelAnime->endFrame);
}

/**
 * Every frame, from the actor's update: its animation a frame on, and its head (if it has one) turned a little further
 * toward Link while he's in front of it (within MODSKEL_HEAD_SEES of where its body faces), back to the front when he
 * isn't. Its yaw is from its shape's (what's drawn), its pitch from its focus to Link's
 */
static UNUSED void ModSkel_Update(ModSkel* skel, Actor* actor, PlayState* play) {
    Player* player = GET_PLAYER(play);
    s16 yaw;
    s16 pitch;

    SkelAnime_Update(&skel->skelAnime);
    if (skel->headLimb == 0) {
        return;
    }
    yaw = BINANG_SUB(actor->yawTowardsPlayer, actor->shape.rot.y);
    if (ABS_ALT(yaw) < MODSKEL_HEAD_SEES) {
        pitch = Math_Vec3f_Pitch(&actor->focus.pos, &player->actor.focus.pos);
        yaw = CLAMP(yaw, -MODSKEL_HEAD_YAW, MODSKEL_HEAD_YAW);
        pitch = CLAMP(pitch, -MODSKEL_HEAD_PITCH, MODSKEL_HEAD_PITCH);
    } else {
        yaw = pitch = 0;
    }
    Math_SmoothStepToS(&skel->headRot.y, yaw, 6, 0x7D0, 1);
    Math_SmoothStepToS(&skel->headRot.x, pitch, 6, 0x7D0, 1);
}

/**
 * The limb callback: the head turned toward Link (its limb's axes are the model's, whatever the bone's in Blender, so
 * x is down and y to its left). Never skips a limb: a limb skipped here would take no matrix, and every limb after it
 * would load the wrong one
 */
static UNUSED s32 ModSkel_OverrideLimb(PlayState* play, s32 limbIndex, Gfx** dList, Vec3f* pos, Vec3s* rot,
                                       Actor* thisx) {
    ModSkel* skel = sModSkelDrawn;
#ifdef MODSKEL_TURNS
    s32 i;
#endif

    if ((skel != NULL) && (skel->headLimb != 0) && (limbIndex == skel->headLimb)) {
        rot->x += skel->headRot.x;
        rot->y += skel->headRot.y;
    }
#ifdef MODSKEL_TURNS
    // The actor's own turns from code (ModSkel_Turns), each on its limb, and its move of the root's place
    for (i = 0; (skel != NULL) && (i < skel->turnCount); i++) {
        if (skel->turns[i].limb == limbIndex) {
            rot->x += skel->turns[i].rot.x;
            rot->y += skel->turns[i].rot.y;
            rot->z += skel->turns[i].rot.z;
        }
    }
    if ((skel != NULL) && (skel->move != NULL) && (limbIndex == 1)) {
        pos->x += skel->move->x;
        pos->y += skel->move->y;
        pos->z += skel->move->z;
    }
#endif
#ifdef MODSKEL_POSE
    // The pose laid over it (ModSkel_Pose), about the character's own axes: after every turn of the limb's own
    if ((skel != NULL) && (skel->pose != NULL)) {
        ModPose_Limb(skel->pose, skel->poseLimbs, limbIndex, pos, rot, thisx);
    }
#endif
#ifdef MODSKEL_LOOKS
    // A look's own list for the limb (ModLook_DrawLimbs), where the skeleton has one: a limb a look has nothing on draws
    // nothing, its matrix still taken
    if ((sModSkelLimbDLs != NULL) && (*dList != NULL)) {
        *dList = sModSkelLimbDLs[limbIndex];
    }
#endif
#ifdef MODSKEL_HIDE
    // A limb hidden (ModSkel_Hide) draws nothing, its matrix still taken
    if ((limbIndex < 32) ? (sModSkelHidden & MODSKEL_LIMB(limbIndex))
                         : (sModSkelHiddenHigh & MODSKEL_LIMB_HIGH(limbIndex))) {
        *dList = NULL;
    }
#endif
    return false;
}

#if defined(MODSKEL_FADE) || defined(MODSKEL_KEPT)
/**
 * The same for the see-through faces' draw (SkelAnime_DrawFlex's callbacks are given the display list being written).
 * This and the fade's draws are compiled only into an actor that asks for them (#define MODSKEL_FADE before it
 * includes this kit, or MODSKEL_KEPT)
 */
static UNUSED s32 ModSkel_OverrideLimbGfx(PlayState* play, s32 limbIndex, Gfx** dList, Vec3f* pos, Vec3s* rot,
                                          Actor* thisx, Gfx** gfx) {
    return ModSkel_OverrideLimb(play, limbIndex, dList, pos, rot, thisx);
}
#endif

#ifdef MODSKEL_POINTS
static void ModSkel_PointsLimb(ModSkel* skel, void** limbs, s32 index, ModSkelPoint* points, s32 n, Vec3f* out) {
    StandardLimb* limb = Lib_SegmentedToVirtual(limbs[index]);
    Vec3s* joints = skel->skelAnime.jointTable;
    Gfx* dList = limb->dList;
    Vec3f pos;
    Vec3s rot;

    Matrix_Push();
    if (index == 0) {
        pos.x = joints[0].x;
        pos.y = joints[0].y;
        pos.z = joints[0].z;
    } else {
        pos.x = limb->jointPos.x;
        pos.y = limb->jointPos.y;
        pos.z = limb->jointPos.z;
    }
    rot = joints[index + 1];
    // (As it'll be drawn: the head's turn, the turns from code and the root's move, the draw's own callback's)
    ModSkel_OverrideLimb(NULL, index + 1, &dList, &pos, &rot, NULL);
    Matrix_TranslateRotateZYX(&pos, &rot);
    ModSkel_Points(index + 1, points, n, out);
    if (limb->child != LIMB_DONE) {
        ModSkel_PointsLimb(skel, limbs, limb->child, points, n, out);
    }
    Matrix_Pop();
    if (limb->sibling != LIMB_DONE) {
        ModSkel_PointsLimb(skel, limbs, limb->sibling, points, n, out);
    }
}

/**
 * From the update, after the pose and its turns from code are set for this frame: every point of `points` where it
 * will be drawn (the joint table, the head's turn, the turns from code and the root's move, at a place, turn and scale
 * of its own: ModSkel_DrawEx's), into `out` (world units), before it's drawn: a blade's edge for its collider this
 * frame, a head for the actor's focus (the second boss's). The same table ModSkel_Points reads from a limb callback
 */
static UNUSED void ModSkel_PointsNow(ModSkel* skel, Vec3f* pos, s16 yaw, f32 scale, ModSkelPoint* points, s32 n,
                                     Vec3f* out) {
    Vec3s rot;

    rot.x = rot.z = 0;
    rot.y = yaw;
    Matrix_Push();
    Matrix_SetTranslateRotateYXZ(pos->x, pos->y, pos->z, &rot);
    Matrix_Scale(scale, scale, scale, MTXMODE_APPLY);
    sModSkelDrawn = skel;
    ModSkel_PointsLimb(skel, skel->skelAnime.skeleton, 0, points, n, out);
    sModSkelDrawn = NULL;
    Matrix_Pop();
}
#endif

/**
 * From Draw: the skeleton drawn as ModSkel_Draw draws it, after a setup display list of the caller's (`setup`: a body
 * of the game's own, new-actor --body, draws after the one its vanilla actor's Draw sets up, Gfx_SetupDL37_Opa for a
 * cow; the mod's own skeletons' materials set themselves up after 25's)
 */
static UNUSED void ModSkel_DrawSetup(ModSkel* skel, Actor* actor, PlayState* play, void (*setup)(GraphicsContext*)) {
    setup(play->state.gfxCtx);
    sModSkelDrawn = skel;
    SkelAnime_DrawFlexOpa(play, skel->skelAnime.skeleton, skel->skelAnime.jointTable, skel->skelAnime.dListCount,
                          ModSkel_OverrideLimb, NULL, actor);
    sModSkelDrawn = NULL;
}

/**
 * From Draw: the skeleton drawn with the solid faces (each limb's materials set themselves up after the game's setup
 * display list 25), the actor's matrix (its place, turn and scale) under it
 */
static UNUSED void ModSkel_Draw(ModSkel* skel, Actor* actor, PlayState* play) {
    ModSkel_DrawSetup(skel, actor, play, Gfx_SetupDL25_Opa);
}

/**
 * From Draw: ModSkel_DrawEx after a setup display list of the caller's (`setup`; NULL: none, the caller's own put on
 * already: a game's body drawn many times over, the Giants), the rest as ModSkel_DrawEx
 */
static UNUSED void ModSkel_DrawExSetup(ModSkel* skel, Actor* actor, PlayState* play, Vec3f* pos, s16 yaw, f32 scale,
                                       void (*setup)(GraphicsContext*), PostLimbDrawOpa postLimb) {
    Vec3s rot;

    // (No place of its own: under the matrix as it stands)
    if (pos != NULL) {
        rot.x = rot.z = 0;
        rot.y = yaw;
        Matrix_SetTranslateRotateYXZ(pos->x, pos->y, pos->z, &rot);
        Matrix_Scale(scale, scale, scale, MTXMODE_APPLY);
    }
    if (setup != NULL) {
        setup(play->state.gfxCtx);
    }
    sModSkelDrawn = skel;
    SkelAnime_DrawFlexOpa(play, skel->skelAnime.skeleton, skel->skelAnime.jointTable, skel->skelAnime.dListCount,
                          ModSkel_OverrideLimb, postLimb, actor);
    sModSkelDrawn = NULL;
}

/**
 * From Draw: the skeleton drawn as ModSkel_Draw draws it (the solid faces, its head turned, never a limb skipped), but
 * at a place, turn and scale of its own (a body left where it fell, a look bigger than its actor), and `postLimb`
 * after each limb (NULL: none): where an actor notes its limbs' points as they're drawn (a boss's weak spots, a hand;
 * the matrix is the limb's then: Matrix_MultVec3f, Matrix_MultZero), and may draw something of its own on the limb as
 * the game's own actors do (a beard, a held thing: its display list with Matrix_Finalize's matrix, on POLY_OPA_DISP),
 * never moving or changing the actor's state
 */
static UNUSED void ModSkel_DrawEx(ModSkel* skel, Actor* actor, PlayState* play, Vec3f* pos, s16 yaw, f32 scale,
                                  PostLimbDrawOpa postLimb) {
    ModSkel_DrawExSetup(skel, actor, play, pos, yaw, scale, Gfx_SetupDL25_Opa, postLimb);
}

#ifdef MODSKEL_FADE
/**
 * From Draw: a skeleton that fades as a whole (its rig's fade=True: every material see-through, its alpha the
 * environment colour's) drawn with the see-through faces at a place, turn and scale of its own, `alpha` (0-255) its
 * alpha, `postLimb` after each limb (the game's PostLimbDraw, NULL: none) as ModSkel_DrawEx's. Its head turned and its
 * turns from code added, never a limb skipped
 */
static UNUSED void ModSkel_DrawFadeEx(ModSkel* skel, Actor* actor, PlayState* play, Vec3f* pos, s16 yaw, f32 scale,
                                      u8 alpha, PostLimbDraw postLimb) {
    Vec3s rot;

    OPEN_DISPS(play->state.gfxCtx);

    rot.x = rot.z = 0;
    rot.y = yaw;
    Matrix_SetTranslateRotateYXZ(pos->x, pos->y, pos->z, &rot);
    Matrix_Scale(scale, scale, scale, MTXMODE_APPLY);
    Gfx_SetupDL25_Xlu(play->state.gfxCtx);
    gDPSetEnvColor(POLY_XLU_DISP++, 255, 255, 255, alpha);
    sModSkelDrawn = skel;
    POLY_XLU_DISP = SkelAnime_DrawFlex(play, skel->skelAnime.skeleton, skel->skelAnime.jointTable,
                                       skel->skelAnime.dListCount, ModSkel_OverrideLimbGfx, postLimb, actor,
                                       POLY_XLU_DISP);
    sModSkelDrawn = NULL;

    CLOSE_DISPS(play->state.gfxCtx);
}

/**
 * From Draw: a skeleton that fades as a whole, under the actor's matrix (its place, turn and scale), `alpha` its alpha
 */
static UNUSED void ModSkel_DrawFade(ModSkel* skel, Actor* actor, PlayState* play, u8 alpha) {
    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL25_Xlu(play->state.gfxCtx);
    gDPSetEnvColor(POLY_XLU_DISP++, 255, 255, 255, alpha);
    sModSkelDrawn = skel;
    POLY_XLU_DISP = SkelAnime_DrawFlex(play, skel->skelAnime.skeleton, skel->skelAnime.jointTable,
                                       skel->skelAnime.dListCount, ModSkel_OverrideLimbGfx, NULL, actor,
                                       POLY_XLU_DISP);
    sModSkelDrawn = NULL;

    CLOSE_DISPS(play->state.gfxCtx);
}
#endif

#ifdef MODSKEL_KEPT
/**
 * From Draw: a pose the actor kept from an earlier frame (an afterimage: its own copy of the joint table, whatever it
 * wanted of its turns from code and its root's move already in it) drawn as it was with the see-through faces
 * (SkelAnime_DrawFlex on POLY_XLU_DISP), after the caller's own setup (its surface, colour and alpha: a silhouette of
 * one colour, the rig's materials only colours: Rig(colours_only=True)), at a place, turn and scale of its own. No turn
 * from code or of the head is added (the kept pose has what it keeps); hidden limbs (ModSkel_Hide) stay hidden, and no
 * limb is skipped. Compiled only into an actor that #defines MODSKEL_KEPT
 */
static UNUSED void ModSkel_DrawKept(ModSkel* skel, Actor* actor, PlayState* play, Vec3s* joints, Vec3f* pos, s16 yaw,
                                    f32 scale) {
    Vec3s rot;

    OPEN_DISPS(play->state.gfxCtx);

    rot.x = rot.z = 0;
    rot.y = yaw;
    Matrix_SetTranslateRotateYXZ(pos->x, pos->y, pos->z, &rot);
    Matrix_Scale(scale, scale, scale, MTXMODE_APPLY);
    sModSkelDrawn = NULL;
    POLY_XLU_DISP = SkelAnime_DrawFlex(play, skel->skelAnime.skeleton, joints, skel->skelAnime.dListCount,
                                       ModSkel_OverrideLimbGfx, NULL, actor, POLY_XLU_DISP);

    CLOSE_DISPS(play->state.gfxCtx);
}
#endif

#endif
