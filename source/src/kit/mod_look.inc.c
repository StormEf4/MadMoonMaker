/*
 * File: mod_look.inc.c
 * Description: Mod - an actor's looks streamed in while they're wanted, each skeleton set up on its own, an overlay kit
 * (see mod_look.h)
 *
 * Compiled into each actor that uses it, its C file including this file (#include "kit/mod_look.inc.c"), which brings
 * the skeleton kit with it (kit/mod_anim.inc.c, guarded: the actor may include it too). Static, so two overlays that include it never define one symbol;
 * UNUSED, so an actor that calls only some of it gets no warning for the rest. All of it runs from the actor's update
 * and draw: a time stop freezes it with the actor.
 */

#include "mod_look.h"
#include "kit/mod_anim.inc.c"

static UNUSED void ModLook_Init(ModLook* look, s16 objectId, ModSkel* skel, FlexSkeletonHeader* skeleton,
                                AnimationHeader* anim, Vec3s* joints, Vec3s* morphs, s32 limbs) {
    look->objectId = objectId;
    look->skel = skel;
    look->skeleton = skeleton;
    look->anim = anim;
    look->joints = joints;
    look->morphs = morphs;
    look->limbs = limbs;
}

/**
 * Its buffer as segment 6 (the CPU's table), for what the update reads of its object. False while it isn't in
 */
static UNUSED s32 ModLook_Segment(ModLook* look) {
    if (!look->ready) {
        return false;
    }
    gSegments[6] = OS_K0_TO_PHYSICAL(look->stream.buf);
    return true;
}

static UNUSED void ModLook_Update(ModLook* looks, s32 n, u32 want) {
    s32 freeing = false;
    s32 i;

    for (i = 0; i < n; i++) {
        ModLook* look = &looks[i];

        ModObjStream_Update(&look->stream);
        if (!(want & (1 << i))) {
            look->wait = 0;
            if (look->stream.buf != NULL) {
                look->ready = look->skelReady = false;
                ModObjStream_Release(&look->stream, look->drawn);
            }
        }
        if (look->stream.pendingFree != NULL) {
            freeing = true;
        }
    }
    for (i = 0; i < n; i++) {
        ModLook* look = &looks[i];

        if (!(want & (1 << i)) || (look->objectId <= 0)) {
            continue;
        }
        if (look->stream.buf == NULL) {
            if (!freeing) {
                ModObjStream_Start(&look->stream, look->objectId);
            }
        } else if (!look->ready && ModObjStream_Ready(&look->stream)) {
            look->ready = true;
        }
        if (!look->ready && (look->wait < 0x7FFF)) {
            look->wait++;
        }
    }
    for (i = 0; i < n; i++) {
        looks[i].drawn = false;
    }
}

static UNUSED u32 ModLook_Animate(ModLook* looks, s32 n, PlayState* play, Actor* actor) {
    u32 fresh = 0;
    s32 i;

    for (i = 0; i < n; i++) {
        ModLook* look = &looks[i];

        if (!look->ready) {
            look->skelReady = false;
            continue;
        }
        if (look->skel == NULL) {
            continue;
        }
        gSegments[6] = OS_K0_TO_PHYSICAL(look->stream.buf);
        if (!look->skelReady) {
            ModSkel_Init(look->skel, play, look->skeleton, look->anim, look->joints, look->morphs, look->limbs,
                         look->skel->headLimb);
            look->skelReady = true;
            fresh |= 1 << i;
        }
        ModSkel_Update(look->skel, actor, play);
    }
    return fresh;
}

static UNUSED s32 ModLook_In(ModLook* looks, u32 want) {
    s32 i;

    for (i = 0; i < MODLOOK_MAX; i++) {
        if ((want & (1 << i)) && (!looks[i].ready || ((looks[i].skel != NULL) && !looks[i].skelReady))) {
            return false;
        }
    }
    return true;
}

static UNUSED s32 ModLook_Waited(ModLook* looks, u32 want, s32 limit) {
    s32 i;

    if (ModLook_In(looks, want)) {
        return true;
    }
    for (i = 0; i < MODLOOK_MAX; i++) {
        if (!(want & (1 << i))) {
            continue;
        }
        // Not in yet, and not waited on for long enough; or in, its skeleton set up by this frame's ModLook_Animate
        // (never given up on the frame before it's set up)
        if ((!looks[i].ready && (looks[i].wait < limit)) ||
            (looks[i].ready && (looks[i].skel != NULL) && !looks[i].skelReady)) {
            return false;
        }
    }
    return true;
}

static UNUSED void ModLook_Anim(ModLook* look, AnimationHeader* anim, s32 mode, f32 speed, f32 from, f32 morph) {
    SkelAnime* skelAnime;

    if ((look->skel == NULL) || !look->skelReady) {
        return;
    }
    skelAnime = &look->skel->skelAnime;
    if ((skelAnime->animation == anim) && (mode == ANIMMODE_LOOP) && (skelAnime->mode == ANIMMODE_LOOP)) {
        skelAnime->playSpeed = speed;
        return;
    }
    gSegments[6] = OS_K0_TO_PHYSICAL(look->stream.buf);
    Animation_Change(skelAnime, anim, speed, from, Animation_GetLastFrame(anim), mode, -morph);
}

// Segment 6 at its buffer in the CPU's table and the display list's, and the look marked drawn (its buffer freed only
// after the RCP is done with this frame)
static UNUSED void ModLook_SetSegment(ModLook* look, PlayState* play) {
    look->drawn = true;
    gSegments[6] = OS_K0_TO_PHYSICAL(look->stream.buf);

    OPEN_DISPS(play->state.gfxCtx);

    gSPSegment(POLY_OPA_DISP++, 0x06, look->stream.buf);
    gSPSegment(POLY_XLU_DISP++, 0x06, look->stream.buf);

    CLOSE_DISPS(play->state.gfxCtx);
}

static UNUSED s32 ModLook_DrawSkel(ModLook* look, PlayState* play, Actor* actor, Vec3f* pos, s16 yaw, f32 scale,
                                   PostLimbDrawOpa postLimb) {
    if (!look->ready || (look->skel == NULL) || !look->skelReady) {
        return false;
    }
    ModLook_SetSegment(look, play);
    ModSkel_DrawEx(look->skel, actor, play, pos, yaw, scale, postLimb);
    return true;
}

#ifdef MODSKEL_LOOKS
static UNUSED s32 ModLook_DrawLimbs(ModLook* look, PlayState* play, Actor* actor, ModSkel* skel, Gfx** dls, Vec3f* pos,
                                    s16 yaw, f32 scale, PostLimbDrawOpa postLimb) {
    s32 in = look->ready;

    if (in) {
        ModLook_SetSegment(look, play);
        sModSkelLimbDLs = dls;
    }
    ModSkel_DrawExSetup(skel, actor, play, pos, yaw, scale, Gfx_SetupDL25_Opa, postLimb);
    sModSkelLimbDLs = NULL;
    return in;
}
#endif

#ifdef MODSKEL_FADE
static UNUSED s32 ModLook_DrawFade(ModLook* look, PlayState* play, Actor* actor, Vec3f* pos, s16 yaw, f32 scale,
                                   u8 alpha, PostLimbDraw postLimb) {
    if (!look->ready || (look->skel == NULL) || !look->skelReady) {
        return false;
    }
    ModLook_SetSegment(look, play);
    ModSkel_DrawFadeEx(look->skel, actor, play, pos, yaw, scale, alpha, postLimb);
    return true;
}
#endif

static UNUSED s32 ModLook_DrawDL(ModLook* look, PlayState* play, Gfx* dl) {
    if (!look->ready) {
        return false;
    }
    ModLook_SetSegment(look, play);

    OPEN_DISPS(play->state.gfxCtx);

    MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_OPA_DISP++, dl);

    CLOSE_DISPS(play->state.gfxCtx);
    return true;
}

static UNUSED void ModLook_Destroy(ModLook* looks, s32 n) {
    s32 i;

    for (i = 0; i < n; i++) {
        ModObjStream_Destroy(&looks[i].stream);
        looks[i].ready = looks[i].skelReady = false;
    }
}
