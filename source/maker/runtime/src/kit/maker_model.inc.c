/*
 * Mod: any of the game's models, drawn by an actor of the maker's: an overlay kit (src/mod_maker_model.h says what each
 * piece does), its functions static, included once by an actor after its own header.
 *
 * What a model needs that its own display lists don't say (a face's texture, a colour, an empty list, matrices its
 * actor makes) is in its record, as maker/runtime/parts/models.py read it from the game's own code and data; every
 * other segment from 8 to 13 is given an empty list, so a list that asks for one ends there instead of running into
 * whatever the actor before it left.
 *
 * One of Ocarina of Time's models is in an object of the project's own, which the player's Ocarina ROM fills in; in a
 * game without it a crystal stands in (ModMakerModel_StandIn), and nothing of the dungeon's is lost.
 */

#ifndef MAKER_MODEL_INC_C
#define MAKER_MODEL_INC_C

#include "mod_maker_model.h"
#include "mod_boss.h" // ModObject_Request
#include "z64skin.h"
#include "zelda_arena.h"
#include "assets/objects/gameplay_keep/gameplay_keep.h"

static_assert(sizeof(ModMakerModelRec) == 0xA8, "ModMakerModelRec's size is makerkit's");

#define MAKER_MODEL_SEGMENT(address) ((address) >> 24)
#define MAKER_MODEL_FIRST_SEGMENT 8

static Gfx sMakerModelEmptyDL[] = {
    gsSPEndDisplayList(),
};

// What stands in for a model of Ocarina of Time's in a game nobody gave that game's own ROM to: a violet crystal, 40
// across and 80 high, on its point where the model's feet would be (its units MAKER_MODEL_STAND_IN_SCALE of the
// world's), lit by its vertices' shades
#define MAKER_MODEL_STAND_IN_SCALE 0.01f
static Vtx sMakerModelStandInVtx[] = {
    VTX(0, 8000, 0, 0, 0, 226, 206, 255, 255),     VTX(0, 0, 0, 0, 0, 74, 48, 120, 255),
    VTX(2000, 4000, 0, 0, 0, 176, 140, 236, 255),  VTX(0, 4000, 2000, 0, 0, 128, 92, 196, 255),
    VTX(-2000, 4000, 0, 0, 0, 176, 140, 236, 255), VTX(0, 4000, -2000, 0, 0, 128, 92, 196, 255),
};

static Gfx sMakerModelStandInDL[] = {
    gsDPPipeSync(),
    gsSPLoadGeometryMode(G_ZBUFFER | G_SHADE | G_CULL_BACK | G_FOG | G_SHADING_SMOOTH),
    gsDPSetCombineLERP(0, 0, 0, SHADE, 0, 0, 0, 1, 0, 0, 0, COMBINED, 0, 0, 0, COMBINED),
    gsSPVertex(sMakerModelStandInVtx, 6, 0),
    gsSP2Triangles(0, 3, 2, 0, 0, 4, 3, 0),
    gsSP2Triangles(0, 5, 4, 0, 0, 2, 5, 0),
    gsSP2Triangles(1, 2, 3, 0, 1, 3, 4, 0),
    gsSP2Triangles(1, 4, 5, 0, 1, 5, 2, 0),
    gsSPEndDisplayList(),
};

// The combiners an actor of either game's sets by itself, after the usual setup and before its lists, which have none:
// a record's `setup` from MAKER_MODEL_COMBINERS on (makerkit/gfxread.py's SETUPS has them in the same order)
static Gfx sMakerModelCombiners[] = {
    // A Freezard's ice
    gsDPSetCombineLERP(TEXEL1, PRIMITIVE, PRIM_LOD_FRAC, TEXEL0, TEXEL1, TEXEL0, PRIMITIVE, TEXEL0, PRIMITIVE,
                       ENVIRONMENT, COMBINED, ENVIRONMENT, COMBINED, 0, ENVIRONMENT, 0),
    // The core in a Biri's hood
    gsDPSetCombineLERP(TEXEL0, 0, SHADE, 0, TEXEL0, 0, PRIMITIVE, 0, COMBINED, 0, PRIMITIVE, 0, TEXEL1, 0,
                       PRIM_LOD_FRAC, COMBINED),
};

// The model whose limbs are being drawn, for its limbs' callbacks, and what its segments were given
static ModMakerModel* sMakerModelDrawn;
static void* sMakerModelGiven[MAKER_MODEL_SEGMENTS];

// The segments its object can be at, as they were before its skeleton's code was run, put back after
static uintptr_t sMakerModelKept[3];
static f32 sMakerModelRoot;

/**
 * The segments its record's addresses are at pointed at an object's slot: its own (`slot` its slot), or its animations'
 * (its animSlot), until ModMakerModel_SegmentsBack
 */
static void ModMakerModel_Segments(ModMakerModel* model, PlayState* play, s32 slot) {
    s32 seg = MAKER_MODEL_SEGMENT(model->rec.at[0]);

    sMakerModelKept[0] = gSegments[5];
    sMakerModelKept[1] = gSegments[6];
    sMakerModelKept[2] = gSegments[10];
    if ((slot != model->slot) && (model->rec.anim[0] != 0)) {
        seg = MAKER_MODEL_SEGMENT(model->rec.anim[0]);
    }
    if ((seg == 5) || (seg == 6) || (seg == 10)) {
        gSegments[seg] = OS_K0_TO_PHYSICAL(play->objectCtx.slots[slot].segment);
    }
}

static void ModMakerModel_SegmentsBack(void) {
    gSegments[5] = sMakerModelKept[0];
    gSegments[6] = sMakerModelKept[1];
    gSegments[10] = sMakerModelKept[2];
}

/**
 * Whether an object is one of the project's own that this ROM hasn't got (mod_maker.h's MOD_MAKER_OBJECTS: nobody
 * filled it in from their Ocarina of Time)
 */
static s32 ModMakerModel_Hollow(s16 objectId) {
    return (objectId >= OBJECT_MAKER_0) && (objectId < OBJECT_MAKER_0 + MOD_MAKER_OBJECTS) &&
           (gObjectTable[objectId].vromEnd == 0);
}

/**
 * The crystal instead: whoever it is still stands there, talks and does all it did, at the same place and size of box
 */
static void ModMakerModel_StandIn(ModMakerModelRec* rec) {
    rec->objectId = GAMEPLAY_KEEP;
    rec->animObjectId = 0;
    rec->kind = MAKER_MODEL_LISTS;
    rec->count = 1;
    rec->see = 0;
    rec->setup = SETUPDL_25;
    rec->still = rec->matrices = 0;
    rec->moves = 0;
    rec->at[0] = (u32)sMakerModelStandInDL;
    rec->anim[0] = rec->anim[1] = 0;
    rec->scale = MAKER_MODEL_STAND_IN_SCALE;
    rec->tilt[0] = rec->tilt[1] = rec->tilt[2] = 0;
    bzero(rec->face, sizeof(rec->face));
    bzero(rec->paint, sizeof(rec->paint));
}

/**
 * Whether a record's setup is one there is
 */
static s32 ModMakerModel_HasSetup(s32 setup) {
    return (setup < SETUPDL_MAX) || ((setup >= MAKER_MODEL_COMBINERS) &&
                                     (setup < MAKER_MODEL_COMBINERS + ARRAY_COUNT(sMakerModelCombiners)));
}

static s32 ModMakerModel_Init(ModMakerModel* model, PlayState* play, s32 index) {
    bzero(model, sizeof(ModMakerModel));
    if (!ModMaker_Record(MOD_MAKER_TABLE_MODELS, index, &model->rec, sizeof(ModMakerModelRec)) ||
        (model->rec.at[0] == 0) || (model->rec.count > MAKER_MODEL_LISTS_MAX) ||
        !ModMakerModel_HasSetup(model->rec.setup)) {
        return false;
    }
    if (ModMakerModel_Hollow(model->rec.objectId)) {
        ModMakerModel_StandIn(&model->rec);
    }
    if (model->rec.moves != 0) {
        model->moves = ZeldaArena_Malloc(sizeof(ModMakerModelMoves));
        if ((model->moves != NULL) &&
            (!ModMaker_Read(model->moves, model->rec.moves, offsetof(ModMakerModelMoves, at)) ||
             (model->moves->count > MAKER_MODEL_MOVES) ||
             !ModMaker_Read(model->moves->at, model->rec.moves + offsetof(ModMakerModelMoves, at),
                            model->moves->count * sizeof(model->moves->at[0])))) {
            model->moves->count = 0;
        }
    }
    model->slot = model->animSlot = ModObject_Request(play, model->rec.objectId);
    if (model->rec.animObjectId != 0) {
        model->animSlot = ModObject_Request(play, model->rec.animObjectId);
    }
    return (model->slot > OBJECT_SLOT_NONE) && (model->animSlot > OBJECT_SLOT_NONE);
}

/**
 * A Link's animation in his own object (one of Ocarina of Time's the game hasn't got): a frame a row of turns, laid on
 * him here, as the game's own come from its file of them
 */
#define MAKER_MODEL_FRAME (PLAYER_LIMB_MAX * sizeof(Vec3s) + sizeof(u16))

static void ModMakerModel_OwnFrame(ModMakerModel* model) {
    SkelAnime* skelAnime = &model->skin.skelAnime;

    bcopy(model->frames + (s32)skelAnime->curFrame * MAKER_MODEL_FRAME, skelAnime->jointTable, MAKER_MODEL_FRAME);
}

static void ModMakerModel_OwnUpdate(ModMakerModel* model, PlayState* play) {
    SkelAnime* skelAnime = &model->skin.skelAnime;

    skelAnime->curFrame += skelAnime->playSpeed * ((s32)play->state.framerateDivisor * 0.5f);
    if (skelAnime->curFrame > skelAnime->endFrame) {
        skelAnime->curFrame = (skelAnime->mode == ANIMMODE_ONCE) ? skelAnime->endFrame : 0.0f;
    }
    ModMakerModel_OwnFrame(model);
}

// One of Link's animations on him, from `start` to `end`: the game's, or one in his own object
static void ModMakerModel_Link(ModMakerModel* model, PlayState* play, void* anim, f32 speed, f32 start, f32 end,
                               s32 once, f32 morph) {
    SkelAnime* skelAnime = &model->skin.skelAnime;

    model->frames = NULL;
    if (MAKER_MODEL_SEGMENT((u32)anim) == 6) {
        model->frames =
            Lib_SegmentedToVirtual(((PlayerAnimationHeader*)Lib_SegmentedToVirtual(anim))->linkAnimSegment);
        skelAnime->playSpeed = speed;
        skelAnime->curFrame = start;
        skelAnime->endFrame = end;
        skelAnime->mode = once ? ANIMMODE_ONCE : ANIMMODE_LOOP;
        ModMakerModel_OwnFrame(model);
        return;
    }
    PlayerAnimation_Change(play, skelAnime, anim, speed, start, end, once ? ANIMMODE_ONCE : ANIMMODE_LOOP, -morph);
}

/**
 * One of its animations from its start (`which`: 0 its own, 1 its second), blended in over `morph` frames
 */
static void ModMakerModel_Start(ModMakerModel* model, PlayState* play, s32 which, f32 morph) {
    SkelAnime* skelAnime = &model->skin.skelAnime;
    ModMakerModelRec* rec = &model->rec;
    void* anim = (void*)rec->anim[which];
    s32 once = (which == 0) && (rec->play == MAKER_MODEL_PLAY_ONCE);
    f32 speed = rec->animSpeed / 100.0f;
    f32 start;
    f32 end;

    model->playing = which;
    if (anim == NULL) {
        return;
    }
    end = Animation_GetLastFrame(anim);
    start = CLAMP(rec->frame, 0, end);
    if ((which == 0) && (rec->play == MAKER_MODEL_PLAY_HOLD)) {
        speed = 0.0f;
    }
    if (rec->kind == MAKER_MODEL_PLAYER) {
        ModMakerModel_Link(model, play, anim, speed, start, end, once, morph);
        return;
    }
    Animation_Change(skelAnime, anim, speed, start, end, once ? ANIMMODE_ONCE : ANIMMODE_LOOP, -morph);
}

static UNUSED void ModMakerModel_Play(ModMakerModel* model, PlayState* play, s32 which, f32 morph) {
    if (!model->ready || (model->rec.kind == MAKER_MODEL_LISTS) || (model->playing == which) ||
        (model->rec.anim[which] == 0)) {
        return;
    }
    ModMakerModel_Segments(model, play, model->animSlot);
    ModMakerModel_Start(model, play, which, morph);
    ModMakerModel_SegmentsBack();
}

/**
 * An animation of its own object's a cutscene gives it (segmented), from `start` to `end` (below 0: its last frame)
 */
static UNUSED void ModMakerModel_Act(ModMakerModel* model, PlayState* play, void* anim, f32 speed, f32 start, f32 end,
                                     s32 loop, f32 morph) {
    if (!model->ready || (model->rec.kind == MAKER_MODEL_LISTS)) {
        return;
    }
    ModMakerModel_Segments(model, play, model->animSlot);
    end = (end < 0.0f) ? Animation_GetLastFrame(anim) : end;
    if (model->rec.kind == MAKER_MODEL_PLAYER) {
        ModMakerModel_Link(model, play, anim, speed, start, end, !loop, morph);
    } else {
        Animation_Change(&model->skin.skelAnime, anim, speed, start, end, loop ? ANIMMODE_LOOP : ANIMMODE_ONCE, -morph);
    }
    ModMakerModel_SegmentsBack();
    model->playing = MAKER_MODEL_ACTING;
}

static s32 ModMakerModel_Ready(ModMakerModel* model, PlayState* play, Actor* actor) {
    ModMakerModelRec* rec = &model->rec;
    SkelAnime* skelAnime = &model->skin.skelAnime;
    void* skeleton = (void*)rec->at[0];
    void* first = (void*)rec->anim[0];

    if (model->ready) {
        return true;
    }
    if (!Object_IsLoaded(&play->objectCtx, model->slot) || !Object_IsLoaded(&play->objectCtx, model->animSlot)) {
        return false;
    }
    actor->objectSlot = model->slot;
    Actor_SetObjectDependency(play, actor);
    if (rec->kind != MAKER_MODEL_LISTS) {
        // The skeleton with none of its animations first (its joints as they're made), then its own begun: each reads
        // what it needs through the segments its record's addresses are at. Its joints' tables are the game's to give
        // (as many as it has limbs), and go back in ModMakerModel_Destroy
        ModMakerModel_Segments(model, play, model->slot);
        switch (rec->kind) {
            case MAKER_MODEL_FLEX:
                SkelAnime_InitFlex(play, skelAnime, skeleton, NULL, NULL, NULL, 0);
                break;

            case MAKER_MODEL_PLAYER:
                SkelAnime_InitPlayer(play, skelAnime, skeleton,
                                     (MAKER_MODEL_SEGMENT((u32)first) == 6) ? (void*)&gPlayerAnim_link_normal_wait_free
                                                                            : first,
                                     1 | 8, NULL, NULL, 0);
                break;

            case MAKER_MODEL_SKIN:
                Skin_Init(&play->state, &model->skin, skeleton, first);
                break;

            default:
                SkelAnime_Init(play, skelAnime, skeleton, NULL, NULL, NULL, 0);
                break;
        }
        if (skelAnime->jointTable == NULL) {
            // (no memory left for them: it's never drawn)
            ModMakerModel_SegmentsBack();
            return false;
        }
        if ((rec->kind != MAKER_MODEL_PLAYER) && (rec->kind != MAKER_MODEL_SKIN)) {
            bzero(skelAnime->jointTable, skelAnime->limbCount * sizeof(Vec3s));
            bzero(skelAnime->morphTable, skelAnime->limbCount * sizeof(Vec3s));
        }
        ModMakerModel_SegmentsBack();
        ModMakerModel_Segments(model, play, model->animSlot);
        ModMakerModel_Start(model, play, 0, 0.0f);
        ModMakerModel_SegmentsBack();
    }
    model->ready = true;
    return true;
}

static void ModMakerModel_Update(ModMakerModel* model, PlayState* play) {
    if (!model->ready || (model->rec.kind == MAKER_MODEL_LISTS) || ((model->playing != MAKER_MODEL_ACTING) && (model->rec.anim[model->playing] == 0))) {
        return;
    }
    ModMakerModel_Segments(model, play, model->animSlot);
    if (model->frames != NULL) {
        ModMakerModel_OwnUpdate(model, play);
    } else if (model->rec.kind == MAKER_MODEL_PLAYER) {
        PlayerAnimation_Update(play, &model->skin.skelAnime);
    } else {
        SkelAnime_Update(&model->skin.skelAnime);
    }
    ModMakerModel_SegmentsBack();
}

static void ModMakerModel_Destroy(ModMakerModel* model, PlayState* play) {
    if (model->moves != NULL) {
        ZeldaArena_Free(model->moves);
        model->moves = NULL;
    }
    if (!model->ready || (model->rec.kind == MAKER_MODEL_LISTS)) {
        return;
    }
    if (model->rec.kind == MAKER_MODEL_SKIN) {
        Skin_Free(&play->state, &model->skin);
    } else {
        SkelAnime_Free(&model->skin.skelAnime, play);
    }
    model->ready = false;
}

/**
 * Where a face's texture is: in its own object, or one of the game's kept ones
 */
static void* ModMakerModel_Face(ModMakerModel* model, PlayState* play, s32 i) {
    u32 face = model->rec.face[i];

    if (MAKER_MODEL_SEGMENT(face) != MAKER_MODEL_SEGMENT(model->rec.at[0])) {
        return Lib_SegmentedToVirtual((void*)face);
    }
    return (void*)((uintptr_t)play->objectCtx.slots[model->slot].segment + SEGMENT_OFFSET(face));
}

/**
 * What its lists begin from, put on `gfx`: the game's setup, or the usual one and the combiner that goes with it
 */
static Gfx* ModMakerModel_Begin(s32 setup, Gfx* gfx) {
    s32 combiner = setup - MAKER_MODEL_COMBINERS;

    gSPDisplayList(gfx++, gSetupDLs[(combiner < 0) ? setup : SETUPDL_25]);
    if (combiner >= 0) {
        *gfx++ = sMakerModelCombiners[combiner];
    }
    return gfx;
}

/**
 * One of its colours, put on `gfx` (`place`: which of `paint`): its light, its shade or both
 */
static Gfx* ModMakerModel_Paint(ModMakerModelRec* rec, s32 place, Gfx* gfx) {
    u8* paint = rec->paint[place];
    u8* shade = paint;
    s32 k = 0;

    if (paint[3] & MAKER_MODEL_PAINT_PRIM) {
        gDPSetPrimColor(gfx++, 0, 0x80, paint[0], paint[1], paint[2], 255);
    }
    if (paint[3] & MAKER_MODEL_PAINT_ENV) {
        if (rec->shade[3] & (1 << place)) {
            shade = rec->shade;
        } else if (paint[3] & MAKER_MODEL_PAINT_PRIM) {
            k = 1; // (both, and no shade of its own: half as bright)
        }
        gDPSetEnvColor(gfx++, shade[0] >> k, shade[1] >> k, shade[2] >> k, rec->alpha);
    }
    return gfx;
}

/**
 * What it's drawn with, put on `gfx`: its object, its colour, and each segment's texture, colour, matrices or empty
 * list
 */
static Gfx* ModMakerModel_Bind(ModMakerModel* model, PlayState* play, Gfx* gfx) {
    ModMakerModelRec* rec = &model->rec;
    s32 own = MAKER_MODEL_SEGMENT(rec->at[0]);
    void* given;
    Gfx* list;
    Mtx* mtx;
    s32 seg;
    s32 i;
    s32 k;

    gDPPipeSync(gfx++);
    gDPSetPrimColor(gfx++, 0, 0x80, 255, 255, 255, 255);
    gDPSetEnvColor(gfx++, 255, 255, 255, 255);
    gfx = ModMakerModel_Paint(rec, 0, gfx);
    if ((own == 5) || (own == 6) || (own == 10)) {
        // (6 too: the game points it at its actor's one object, and a body's parts and tail are each in their own)
        gSPSegment(gfx++, own, play->objectCtx.slots[model->slot].segment);
    }
    for (i = 0; i < MAKER_MODEL_SEGMENTS; i++) {
        seg = MAKER_MODEL_FIRST_SEGMENT + i;
        if (seg == own) {
            continue;
        }
        given = sMakerModelEmptyDL;
        if ((rec->face[i] != 0) && (rec->paint[1 + i][3] == 0)) {
            given = ModMakerModel_Face(model, play, i);
        } else if (rec->still & (1 << i)) {
            // (each stands where the model does: a list that loads one goes on from there)
            mtx = GRAPH_ALLOC(play->state.gfxCtx, rec->matrices * sizeof(Mtx));
            given = mtx;
            for (k = 0; k < rec->matrices; k++) {
                Matrix_ToMtx(&mtx[k]);
            }
        } else if (rec->paint[1 + i][3] != 0) {
            list = GRAPH_ALLOC(play->state.gfxCtx, 4 * sizeof(Gfx));
            given = list;
            gDPPipeSync(list++);
            list = ModMakerModel_Paint(rec, 1 + i, list);
            gSPEndDisplayList(list++);
        }
        sMakerModelGiven[i] = given;
        gSPSegment(gfx++, seg, given);
    }
    if (rec->tint != 0) {
        // Washed with a colour: the fog's colour, as much of it everywhere (what's far away or near alike)
        gDPSetFogColor(gfx++, rec->color[0], rec->color[1], rec->color[2], 255);
        gSPFogFactor(gfx++, 0, rec->tint);
    }
    return gfx;
}

static Gfx* ModMakerModel_Unbind(ModMakerModel* model, PlayState* play, Gfx* gfx) {
    if (MAKER_MODEL_SEGMENT(model->rec.at[0]) == 5) {
        gSPSegment(gfx++, 5, play->objectCtx.slots[play->objectCtx.subKeepSlot].segment);
    }
    if (model->rec.tint != 0) {
        gDPPipeSync(gfx++);
        gfx = Play_SetFog(play, gfx);
    }
    return gfx;
}

/**
 * The matrices its lists read that aren't its own place, made from the current one, put on `gfx` at their segment
 */
static Gfx* ModMakerModel_Moves(ModMakerModel* model, PlayState* play, Gfx* gfx) {
    ModMakerModelMoves* moves = model->moves;
    Mtx* mtx;
    s16* at;
    s32 i;

    if ((moves == NULL) || (moves->count == 0)) {
        return gfx;
    }
    mtx = GRAPH_ALLOC(play->state.gfxCtx, moves->count * sizeof(Mtx));
    gSPSegment(gfx++, moves->segment, mtx);
    for (i = 0; i < moves->count; i++) {
        at = moves->at[i];
        Matrix_Push();
        Matrix_Translate(at[0], at[1], at[2], moves->over ? MTXMODE_NEW : MTXMODE_APPLY);
        Matrix_RotateYS(at[4], MTXMODE_APPLY);
        Matrix_RotateXS(at[3], MTXMODE_APPLY);
        Matrix_RotateZS(at[5], MTXMODE_APPLY);
        Matrix_ToMtx(&mtx[i]);
        Matrix_Pop();
    }
    return gfx;
}

/**
 * The faces that are one limb's alone (their segments have a colour too, the other limbs' lists') given as it's about
 * to be drawn, and the colours again once it is
 */
static Gfx* ModMakerModel_LimbFaces(PlayState* play, Gfx* gfx, s32 on) {
    ModMakerModelRec* rec = &sMakerModelDrawn->rec;
    s32 i;

    for (i = 0; i < MAKER_MODEL_SEGMENTS; i++) {
        if ((rec->face[i] != 0) && (rec->paint[1 + i][3] != 0)) {
            gSPSegment(gfx++, MAKER_MODEL_FIRST_SEGMENT + i,
                       on ? ModMakerModel_Face(sMakerModelDrawn, play, i) : sMakerModelGiven[i]);
        }
    }
    return gfx;
}

/**
 * A skeleton one of whose limbs' lists reads moves, or has faces of its own: made from where that limb is about to be
 * drawn
 */
static s32 ModMakerModel_Limb(PlayState* play, s32 limbIndex, Gfx** dList, Vec3f* pos, Vec3s* rot, Actor* thisx,
                              Gfx** gfx) {
    if (limbIndex == sMakerModelDrawn->rec.limb) {
        Matrix_Push();
        Matrix_TranslateRotateZYX(pos, rot);
        *gfx = ModMakerModel_LimbFaces(play, ModMakerModel_Moves(sMakerModelDrawn, play, *gfx), true);
        Matrix_Pop();
    }
    return false;
}

static void ModMakerModel_LimbDrawn(PlayState* play, s32 limbIndex, Gfx** dList, Vec3s* rot, Actor* thisx, Gfx** gfx) {
    if (limbIndex == sMakerModelDrawn->rec.limb) {
        *gfx = ModMakerModel_LimbFaces(play, *gfx, false);
    }
}

/**
 * Link's bodies: his animations' heights are the grown one's (Player's ageProperties->unk_08)
 */
static s32 ModMakerModel_PlayerLimb(PlayState* play, s32 limbIndex, Gfx** dList, Vec3f* pos, Vec3s* rot,
                                    Actor* thisx) {
    if (limbIndex == 1) {
        pos->x *= sMakerModelRoot;
        pos->y *= sMakerModelRoot;
        pos->z *= sMakerModelRoot;
    }
    return false;
}

static void ModMakerModel_Draw(ModMakerModel* model, PlayState* play, Actor* actor) {
    ModMakerModelRec* rec = &model->rec;
    SkelAnime* skelAnime = &model->skin.skelAnime;
    f32 scale = rec->scale / MAKER_MODEL_UNIT;
    s32 see = rec->see;
    s32 lists = rec->kind == MAKER_MODEL_LISTS;
    s32 opa = lists ? ((see & ((1 << rec->count) - 1)) != ((1 << rec->count) - 1)) : !(see & 1);
    s32 xlu = lists ? (see != 0) : (see & 1);
    Vec3f kept;
    s32 i;

    if (!model->ready) {
        return;
    }
    OPEN_DISPS(play->state.gfxCtx);
    ModMakerModel_Segments(model, play, model->slot);
    Matrix_Scale(scale, scale, scale, MTXMODE_APPLY);
    Matrix_RotateYS(rec->tilt[1], MTXMODE_APPLY);
    Matrix_RotateXS(rec->tilt[0], MTXMODE_APPLY);
    Matrix_RotateZS(rec->tilt[2], MTXMODE_APPLY);
    // (the ones that only draw solid, always: a skinned one's, Link's, near and far limbs')
    if (!lists && (rec->kind >= MAKER_MODEL_LOD)) {
        opa = true;
        xlu = false;
    }
    if (opa) {
        POLY_OPA_DISP = ModMakerModel_Bind(model, play, ModMakerModel_Begin(rec->setup, POLY_OPA_DISP));
    }
    if (xlu) {
        POLY_XLU_DISP = ModMakerModel_Bind(model, play, ModMakerModel_Begin(rec->setup, POLY_XLU_DISP));
    }
    sMakerModelDrawn = model;
    switch (rec->kind) {
        case MAKER_MODEL_LISTS:
            if (opa) {
                POLY_OPA_DISP = ModMakerModel_Moves(model, play, POLY_OPA_DISP);
                MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
            }
            if (xlu) {
                POLY_XLU_DISP = ModMakerModel_Moves(model, play, POLY_XLU_DISP);
                MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
            }
            for (i = 0; i < rec->count; i++) {
                if (see & (1 << i)) {
                    gSPDisplayList(POLY_XLU_DISP++, rec->at[i]);
                } else {
                    gSPDisplayList(POLY_OPA_DISP++, rec->at[i]);
                }
            }
            break;

        case MAKER_MODEL_SKEL:
            if (opa) {
                POLY_OPA_DISP = SkelAnime_Draw(play, skelAnime->skeleton, skelAnime->jointTable, ModMakerModel_Limb,
                                               ModMakerModel_LimbDrawn, actor, POLY_OPA_DISP);
            } else {
                POLY_XLU_DISP = SkelAnime_Draw(play, skelAnime->skeleton, skelAnime->jointTable, ModMakerModel_Limb,
                                               ModMakerModel_LimbDrawn, actor, POLY_XLU_DISP);
            }
            break;

        case MAKER_MODEL_FLEX:
            if (opa) {
                POLY_OPA_DISP = SkelAnime_DrawFlex(play, skelAnime->skeleton, skelAnime->jointTable,
                                                   skelAnime->dListCount, ModMakerModel_Limb,
                                                   ModMakerModel_LimbDrawn, actor, POLY_OPA_DISP);
            } else {
                POLY_XLU_DISP = SkelAnime_DrawFlex(play, skelAnime->skeleton, skelAnime->jointTable,
                                                   skelAnime->dListCount, ModMakerModel_Limb,
                                                   ModMakerModel_LimbDrawn, actor, POLY_XLU_DISP);
            }
            break;

        case MAKER_MODEL_LOD:
            SkelAnime_DrawLod(play, skelAnime->skeleton, skelAnime->jointTable, NULL, NULL, actor, 0);
            break;

        case MAKER_MODEL_PLAYER:
            sMakerModelRoot = rec->root;
            SkelAnime_DrawFlexLod(play, skelAnime->skeleton, skelAnime->jointTable, skelAnime->dListCount,
                                  ModMakerModel_PlayerLimb, NULL, actor, 0);
            break;

        case MAKER_MODEL_SKIN:
            // (It makes its own matrices from the actor's place, turn and scale)
            kept = actor->scale;
            actor->scale.x *= scale;
            actor->scale.y *= scale;
            actor->scale.z *= scale;
            func_80138228(actor, play, &model->skin, NULL, true);
            actor->scale = kept;
            break;

        default:
            break;
    }
    if (opa) {
        POLY_OPA_DISP = ModMakerModel_Unbind(model, play, POLY_OPA_DISP);
    }
    if (xlu) {
        POLY_XLU_DISP = ModMakerModel_Unbind(model, play, POLY_XLU_DISP);
    }
    ModMakerModel_SegmentsBack();
    CLOSE_DISPS(play->state.gfxCtx);
}

#endif
