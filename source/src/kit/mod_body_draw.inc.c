/*
 * File: mod_body_draw.inc.c
 * Description: Mod - the body kit's code, an overlay kit (see mod_body.h)
 *
 * What the body kit does only while a body is Link's (the memory rule: docs/how-it-works.md, "Memory"): the body made
 * his (ModBody_Become's last refusals, his age row worked out and re-pointed), and his draw as it (segment
 * MODBODY_SEGMENT lent to its piece around Player's skeleton draw, its eyes and mouth, his tunic, Player's override
 * wrapped). The code segment's thin names (z_mod_body.c: ModBody_Become, _DrawBegin and _DrawEnd) answer through
 * gModBodyItem.kit while it's in. Compiled into En_Mod_Body_Items alone, the body-items kit's actor, which is alive
 * exactly while he's to be drawn as a body (and spawned by ModBody_Become itself): its C file includes mod_body.h,
 * then this file. Static, so no symbol is defined twice. The only file besides z_mod_body.c that writes his age row or
 * lends segment 0x0E (tools/check_kit_calls.py's two body rules).
 *
 * Every function here is called from the code segment through the kit's pointers, never from its actor's update: the
 * draw is Player's (Link's things never freeze in a time stop), and the Become its caller's.
 */

#ifndef MOD_BODY_DRAW_INC_C
#define MOD_BODY_DRAW_INC_C

#include "mod_body.h"
#include "mod_boss_spawn.h"
#include "mod_objstream.h"

// The list map (its actor's own, defined before this file is included)
static Gfx* EnModBodyItems_List(PlayState* play, Player* player, s32 limb, Gfx* dl, Gfx* own);

/**
 * The shown body's drawing actor (an OWN line's `actor`, whose passive Init gives the kit its draw, step and moves)
 * spawned where Link is, in every room: kept only if the actors' heap still has MODOBJSTREAM_MARGIN in one free block
 * with its overlay and instance in (its look's object streams in after it, ModObjStream_StartIfRoom), else killed at
 * once and its pointers taken back. Whether it's in
 */
static s32 ModBodyDraw_SpawnOwn(PlayState* play, Player* player) {
    Actor* actor = ModActor_Spawn(play, NULL, ModBody_Line(gModBody.shown)->actor, &player->actor.world.pos, 0, 0,
                                  MOD_SPAWN_ALL_ROOMS);

    if ((actor != NULL) && !ModObjStream_MarginKept()) {
        Actor_Kill(actor);
        gModBody.own = gModBody.step = gModBody.move = NULL;
        actor = NULL;
    }
    return (actor != NULL) && (gModBody.own != NULL);
}

/**
 * ModBodyItem_FrameInput's (gModBodyItem.kit->own), each frame an OWN body is shown with no actor in (its actor gone,
 * or a scene begun with no room for it, its Init's one try refused): tried again, only when the actors' heap could
 * hold its overlay, MODBODY_OWN_INSTANCE and the margin (ModBoss_RoomForActor: a cheap ask before any spawn, agreeing
 * with ModBodyDraw_SpawnOwn's own test). Whether it's in: not, and the caller ends the body at once
 */
static s32 ModBodyDraw_Own(PlayState* play, Player* player) {
    if (gModBody.own != NULL) {
        return true;
    }
    return ModBoss_RoomForActor(play, ModBody_Line(gModBody.shown)->actor, MODBODY_OWN_INSTANCE, 0) &&
           ModBodyDraw_SpawnOwn(play, player);
}

/**
 * ModBody_Become's last refusals (MODBODY_REFUSED_GIANT, _FORM: the code segment asked the piece, the home and a
 * flashback) and the body made his: `body` and `shown`, the shown body's age row worked out (its skeleton form's with
 * every length (the floats ceilingCheckHeight to unk_40, but shadowScale, unk_08 and unk_34: bits 1, 2 and 13; then
 * unk_98 and unk_9C) times its size, and unk_08 1.0: the root drawn and moved at the animations' own size; the rest,
 * its animations, voice and footsteps, the skeleton form's own) and re-pointed at once as Player_Init would. A body
 * of no form's skeleton (skeletonForm -1: an OWN body, Mario) has its form's own row unscaled (every height Link's, so
 * he goes wherever Link goes), its voice its line's block (voiceSfxIdOffset) when it has one
 */
static s32 ModBodyDraw_Become(PlayState* play, Player* player, s32 body) {
    const ModBodyLine* line;
    f32* f;
    f32 size;
    s32 i;
    s32 refused = MODBODY_REFUSED_NONE;
    s8 wasBody;
    s8 wasShown;

    if (body != MODBODY_LINK) {
        line = ModBody_Line(body);
        if (player->transformation != line->form) {
            refused = MODBODY_REFUSED_FORM;
        }
    }
    if ((refused == MODBODY_REFUSED_NONE) && (body != MODBODY_LINK) && (line->kind == MODBODY_KIND_OWN) &&
        (gModBody.own == NULL)) {
        // Its drawing actor, which asks the shown body as it's made: spawned now, or refused with nothing changed
        wasBody = gModBody.body;
        wasShown = gModBody.shown;
        gModBody.body = gModBody.shown = body;
        if (!ModBodyDraw_SpawnOwn(play, player)) {
            gModBody.body = wasBody;
            gModBody.shown = wasShown;
            refused = MODBODY_REFUSED_ROOM;
        }
    }
    gModBody.refused = refused;
    if (refused != MODBODY_REFUSED_NONE) {
        return false;
    }
    if ((body != MODBODY_LINK) && (line->skeletonForm < 0)) {
        gModBody.ended = MODBODY_ENDED_NONE;
        gModBody.age = gModBody.table[line->form];
        // Its own water depths (its actor's Init wrote them: spawned above), 0 its form's own
        f = &gModBody.age.unk_24;
        for (i = 0; i < ARRAY_COUNT(gModBody.ownWater); i++) {
            if (gModBody.ownWater[i] != 0.0f) {
                f[i] = gModBody.ownWater[i];
            }
        }
        if (line->voice != 0) {
            gModBody.age.voiceSfxIdOffset = line->voice - NA_SE_VO_LI_SWORD_N;
        }
    } else if (body != MODBODY_LINK) {
        gModBody.ended = MODBODY_ENDED_NONE;
        f = (f32*)&gModBody.age;
        size = (f32)line->sizeNum / line->sizeDen;
        gModBody.age = gModBody.table[line->skeletonForm];
        for (i = 0; i < 17; i++) {
            if (!((1 << 1 | 1 << 2 | 1 << 13) & (1 << i))) {
                f[i] *= size;
            }
        }
        gModBody.age.unk_98 *= size;
        gModBody.age.unk_9C *= size;
        gModBody.age.unk_08 = 1.0f;
    }
    gModBody.body = gModBody.shown = body;
    // At once: his age row (and his shadow's size) re-pointed as Player_Init would; drawn as it once its look is in
    player->ageProperties = ModBody_Age(play, player, gModBody.table);
    player->actor.shape.shadowScale = player->ageProperties->shadowScale;
    return true;
}

/**
 * The override put in Player's place: the limb's own list (the body's, from its skeleton) kept, Player's override
 * called, then a list Player picked for the human (a hand, the waist, the sheath) handed to the map, which answers the
 * body's list for it (its own by default). A NULL list (a limb hidden) is left NULL. The tunic's colour is set again
 * before each limb's list (a mask's draw on the head changes it)
 */
static s32 ModBodyDraw_OverrideLimb(PlayState* play, s32 limb, Gfx** dList, Vec3f* pos, Vec3s* rot, Actor* actor) {
    Gfx* own = *dList;
    s32 ret = false;
    const ModBodyLine* line;

    if (gModBody.gameOverride != NULL) {
        ret = gModBody.gameOverride(play, limb, dList, pos, rot, actor);
    }
    // A limb hidden (first person) stays hidden: never a list made out of NULL
    if (*dList != NULL) {
        if (*dList != own) {
            *dList = EnModBodyItems_List(play, (Player*)actor, limb, *dList, own);
        }
        line = ModBody_Line(gModBody.drawn);

        OPEN_DISPS(play->state.gfxCtx);

        // His tunic, again before each limb: a mask drawn on his head sets the environment colour
        gDPSetEnvColor(POLY_OPA_DISP++, line->tunic[0], line->tunic[1], line->tunic[2], 0);

        CLOSE_DISPS(play->state.gfxCtx);
    }
    return ret;
}

/**
 * ModBody_DrawBegin's, for the real Link in the shown body's form: with its look in, segment MODBODY_SEGMENT taken (the
 * RSP's and gSegments), 8 and 9 its eyes and mouth, the tunic, *override wrapped and its skeleton answered; `skeleton`
 * while a LIMBS body's look streams (his own body). An OWN body (MODBODY_KIND_OWN): the segment lent (not 8 or 9: its
 * eyes are its own draw's), its actor's draw called, and NULL: the body drew itself; while its actor or its look isn't
 * in, nothing drawn (NULL, gModBody.hidden counted): never Link's own body in its place, under the puff of its press
 * or the scene's fade: its look's MODBODY_LOOK_WAIT draws at most, its actor's none past the frame (ModBodyItem_FrameInput
 * ends it then)
 */
static void** ModBodyDraw_Begin(PlayState* play, Player* player, void** skeleton, s32 eyeIndex, s32 mouthIndex,
                                OverrideLimbDrawFlex* override) {
    const ModBodyLine* line = ModBody_Line(gModBody.shown);
    const ModBodyPlaces* places = line->places();
    // (Its look kept streamed while he's to be drawn as it)
    u8* buf = ModWear_LookBuf(line->look);

    if ((places == NULL) || (buf == NULL) || ((line->kind == MODBODY_KIND_OWN) && (gModBody.own == NULL))) {
        if (line->kind != MODBODY_KIND_OWN) {
            gModBody.hidden = 0;
            return skeleton;
        }
        if (gModBody.hidden < 0xFF) {
            gModBody.hidden++;
        }
        return NULL;
    }
    gModBody.hidden = 0;

    OPEN_DISPS(play->state.gfxCtx);

    gSPSegment(POLY_OPA_DISP++, MODBODY_SEGMENT, buf);
    gSPSegment(POLY_XLU_DISP++, MODBODY_SEGMENT, buf);
    if (line->kind != MODBODY_KIND_OWN) {
        gSPSegment(POLY_OPA_DISP++, 0x08, buf + places->eyes + eyeIndex * places->eyeStride);
        gSPSegment(POLY_OPA_DISP++, 0x09, buf + places->mouths + mouthIndex * places->mouthStride);
    }

    CLOSE_DISPS(play->state.gfxCtx);

    // The CPU's side too: SkelAnime_DrawFlexLod reads the body's limbs through it
    gModBody.savedSeg = gSegments[MODBODY_SEGMENT];
    gSegments[MODBODY_SEGMENT] = OS_K0_TO_PHYSICAL(buf);
    gModBody.drawing = true;
    gModBody.drawn = gModBody.shown;
    if (line->kind == MODBODY_KIND_OWN) {
        // Its own draw, then nothing more for Player to draw
        gModBody.own(play, player);
        return NULL;
    }
    gModBody.gameOverride = *override;
    *override = ModBodyDraw_OverrideLimb;
    return Lib_SegmentedToVirtual(((FlexSkeletonHeader*)(buf + places->skel))->sh.segment);
}

// ModBody_DrawEnd's, once DrawBegin took the segment: given back as graph.c set it for the frame
static void ModBodyDraw_End(PlayState* play) {
    gModBody.drawing = false;

    OPEN_DISPS(play->state.gfxCtx);

    gSPSegment(POLY_OPA_DISP++, MODBODY_SEGMENT, gGfxMasterDL);
    gSPSegment(POLY_XLU_DISP++, MODBODY_SEGMENT, gGfxMasterDL);

    CLOSE_DISPS(play->state.gfxCtx);

    gSegments[MODBODY_SEGMENT] = gModBody.savedSeg;
}

#endif
