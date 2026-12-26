/*
 * File: z_mod_wear.c
 * Description: Mod: the wear kit, things on Link's limbs (a blade in his hand, a charm, a marker on his head),
 * asked every frame they're worn, their looks streamed (see mod_wear.h)
 *
 * A registry (src/mod_wears.def) and the state between the asks and Player's draw: what's worn, each limb's matrix as
 * it's drawn, and the looks streamed into the actors' heap. Its row in the lifecycle dispatcher (sModules,
 * z_mod_hooks.c) forgets the scene's looks at its start and polls them in frameInput (Link's own things don't freeze
 * with the world); Player's draw (z_player_lib.c's patch) calls ModWear_Fist, ModWear_Limb and ModWear_DrawLink, and
 * the dispatcher's ModHooks_DrawLink brackets the drawLink rows with ModWear_RowsAsking.
 *
 * Nothing here is ever an actor's: a wear is kept by its id, its look and draw the code segment's or an object's, so an
 * actor that asked from its Draw and was killed before Link's next draw leaves nothing behind but its id.
 */

#include "global.h"
#include "mod_wear.h"
#include "mod_link.h"
#include "mod_body_item.h"
#include "mod_foreign.h"
// The display lists its lines name (src/mod_wears.def): Link's own object's, and the mod's own objects'
#include "assets/objects/object_link_child/object_link_child.h"
#include "assets/objects/gameplay_keep/gameplay_keep.h"

ModWearState gModWear;

// A wear's line (MOD_WEAR): its look and how it's drawn
typedef struct ModWearLine {
    s16 objectId; // OBJECT_MOD_*, MODWEAR_NO_OBJECT or MODWEAR_HOLDER_OBJECT
    u8 flags;     // MODWEAR_STORY, MODWEAR_XLU
    Gfx* dl;
    void (*draw)(struct PlayState* play, struct Actor* holder);
} ModWearLine;

// Where a wear goes on a body (MOD_WEAR_AT)
typedef struct ModWearPlace {
    s8 wear;      // MOD_WEAR_*
    s8 body;      // MODWEAR_BODY_*
    s8 limb;      // PLAYER_LIMB_*
    u8 flags;     // MODWEAR_FIST, MODWEAR_ON_SWORD_HAND
    s16 size[3];  // Thousandths of its made size, along each of the limb's axes
    s16 pos[3];   // On the limb, in its units
    s16 rot[3];   // Z, Y, X (binary angles)
} ModWearPlace;

// clang-format off
static const ModWearLine sWears[] = {
#define MOD_WEAR(wear, object, flags, dl, draw) { object, flags, dl, draw },
#define MOD_WEAR_AT(wear, body, limb, flags, sx, sy, sz, x, y, z, rz, ry, rx)
#include "mod_wears.def"
#undef MOD_WEAR
#undef MOD_WEAR_AT
};

static const ModWearPlace sPlaces[] = {
#define MOD_WEAR(wear, object, flags, dl, draw)
#define MOD_WEAR_AT(wear, body, limb, flags, sx, sy, sz, x, y, z, rz, ry, rx) \
    { wear, body, limb, flags, { sx, sy, sz }, { x, y, z }, { rz, ry, rx } },
#include "mod_wears.def"
#undef MOD_WEAR
#undef MOD_WEAR_AT
    { MOD_WEAR_NONE, MODWEAR_BODY_MAX, 0, 0, { 0, 0, 0 }, { 0, 0, 0 }, { 0, 0, 0 } }, // (Not a place)
};
// clang-format on

// The place of `wear` on `body`, or NULL: that body doesn't wear it
static const ModWearPlace* ModWear_Place(s32 wear, s32 body) {
    s32 i;

    for (i = 0; i < ARRAY_COUNT(sPlaces); i++) {
        if ((sPlaces[i].wear == wear) && (sPlaces[i].body == body)) {
            return &sPlaces[i];
        }
    }
    return NULL;
}

// The look streamed for `wear` (taken when `take` and it has none yet), or NULL: a wear with no object of the mod's,
// or no slot free. A body's look (MODWEAR_BODY) takes only the last slot, and no other look ever does: a body is never
// starved of its look by the things he wears
static ModWearLook* ModWear_Look(s32 wear, s32 take) {
    s16 objectId = sWears[wear].objectId;
    s32 body = (sWears[wear].flags & MODWEAR_BODY) != 0;
    ModWearLook* free = NULL;
    ModWearLook* look;

    if (objectId <= 0) {
        return NULL;
    }
    for (look = gModWear.looks; look < gModWear.looks + MODWEAR_LOOKS; look++) {
        if (look->objectId == objectId) {
            return look;
        }
        // (A slot let go of while it was drawn is free once its buffer is: a poll later)
        if ((free == NULL) && (look->objectId == 0) && (look->stream.pendingFree == NULL) &&
            ((look == gModWear.looks + MODWEAR_LOOKS - 1) == body)) {
            free = look;
        }
    }
    if (take && (free != NULL)) {
        free->objectId = objectId;
        free->started = false;
        free->noRoom = false;
        free->keep = MODWEAR_KEEP_FRAMES;
    }
    return take ? free : NULL;
}

s32 ModWear_Ready(s32 wear) {
    ModWearLook* look;

    if ((wear < 0) || (wear >= MOD_WEAR_COUNT)) {
        return false;
    }
    if (sWears[wear].objectId <= 0) {
        return true;
    }
    look = ModWear_Look(wear, false);
    return (look != NULL) && look->started && (look->stream.buf != NULL) && !look->stream.loading;
}

// Its look asked for this frame (kept MODWEAR_KEEP_FRAMES from the next poll): MODWEAR_DRAWN when it's in,
// MODWEAR_WAITING while it streams, MODWEAR_NO_ROOM when it was refused for room
static s32 ModWear_AskLook(s32 wear) {
    ModWearLook* look;

    if (sWears[wear].objectId <= 0) {
        return MODWEAR_DRAWN;
    }
    look = ModWear_Look(wear, true);
    if (look == NULL) {
        return MODWEAR_WAITING;
    }
    look->asked = true;
    if (look->noRoom) {
        return MODWEAR_NO_ROOM;
    }
    return ModWear_Ready(wear) ? MODWEAR_DRAWN : MODWEAR_WAITING;
}

// The asks no longer good at the game's frame `frames`: a row's after its own frame, an actor's after Link's next draw
static void ModWear_Drop(u32 frames) {
    ModWearAsk* ask;

    for (ask = gModWear.asks; ask < gModWear.asks + MODWEAR_ASKS; ask++) {
        if ((ask->wear != MOD_WEAR_NONE) && (ask->frame + ask->grace < frames)) {
            ask->wear = MOD_WEAR_NONE;
        }
    }
}

s32 ModWear_On(PlayState* play, s32 wear, f32 scale) {
    ModWearAsk* ask;
    ModWearAsk* free = NULL;
    u8 grace = !gModWear.rowsAsking;
    u32 frames = play->state.frames;

    if ((wear < 0) || (wear >= MOD_WEAR_COUNT)) {
        return MODWEAR_WAITING;
    }
    for (ask = gModWear.asks; ask < gModWear.asks + MODWEAR_ASKS; ask++) {
        if (ask->wear == wear) {
            break;
        }
        if ((free == NULL) && (ask->wear == MOD_WEAR_NONE)) {
            free = ask;
        }
    }
    if (ask == gModWear.asks + MODWEAR_ASKS) {
        if (free == NULL) {
            // As many things worn as there's room for: it waits for one to go
            return MODWEAR_WAITING;
        }
        ask = free;
        ask->wear = wear;
        ask->fist = false;
        ask->limb = 0;
    } else if (ask->frame == frames) {
        // An actor's ask (good for Link's next draw too) stays one through a row's ask in the same frame
        grace |= ask->grace;
    }
    ask->grace = grace;
    ask->frame = frames;
    ask->scale = scale;
    if (ModWear_AskLook(wear) == MODWEAR_NO_ROOM) {
        return MODWEAR_NO_ROOM;
    }
    if (!ModWear_Ready(wear) || (ModWear_Place(wear, ModLink_Body(GET_PLAYER(play))) == NULL)) {
        return MODWEAR_WAITING;
    }
    return MODWEAR_DRAWN;
}

s32 ModWear_Start(PlayState* play, s32 wear) {
    ModWearLook* look;

    if ((wear < 0) || (wear >= MOD_WEAR_COUNT)) {
        return false;
    }
    if (sWears[wear].objectId <= 0) {
        return true;
    }
    look = ModWear_Look(wear, true);
    if ((look == NULL) || look->noRoom) {
        return false;
    }
    if (!look->started) {
        // A look the story gave Link, begun wherever a block holds it; one he puts on himself only with the margin
        // kept beside it (refused at the press otherwise: the caller's error sound, nothing switched on)
        look->started = (sWears[wear].flags & MODWEAR_STORY) ? ModObjStream_Start(&look->stream, look->objectId)
                                                             : ModObjStream_StartIfRoom(&look->stream, look->objectId);
        if (!look->started) {
            look->objectId = 0;
            return false;
        }
    }
    look->keep = MODWEAR_KEEP_FRAMES;
    look->asked = true;
    return true;
}

void ModWear_Keep(s32 wear) {
    if ((wear >= 0) && (wear < MOD_WEAR_COUNT)) {
        ModWear_AskLook(wear);
    }
}

void* ModWear_LookBuf(s32 wear) {
    ModWearLook* look;

    if ((ModWear_AskLook(wear) != MODWEAR_DRAWN) || ((look = ModWear_Look(wear, false)) == NULL)) {
        return NULL;
    }
    look->drawn = true;
    return look->stream.buf;
}

s32 ModWear_Absent(s32 wear) {
    return (wear >= 0) && (wear < MOD_WEAR_COUNT) && (sWears[wear].objectId > 0) &&
           ModForeign_ObjectAbsent(sWears[wear].objectId);
}

s32 ModWear_Worn(s32 wear) {
    return (wear >= 0) && (wear < MOD_WEAR_COUNT) && ((gModWear.worn >> wear) & 1);
}

/**
 * `wear` drawn at the current matrix, scaled by `size` (thousandths, each axis) times `scale`, its look's object at
 * segment 6 (put back at `holder`'s after); its look marked drawn
 */
static void ModWear_DrawNow(PlayState* play, Actor* holder, s32 wear, const s16* size, f32 scale) {
    const ModWearLine* line = &sWears[wear];
    ModWearLook* look = ModWear_Look(wear, false);
    void* holderSegment = play->objectCtx.slots[holder->objectSlot].segment;

    OPEN_DISPS(play->state.gfxCtx);

    Matrix_Scale(size[0] * scale * 0.001f, size[1] * scale * 0.001f, size[2] * scale * 0.001f, MTXMODE_APPLY);
    if (look != NULL) {
        gSPSegment(POLY_OPA_DISP++, 0x06, look->stream.buf);
        gSPSegment(POLY_XLU_DISP++, 0x06, look->stream.buf);
        look->drawn = true;
    }
    if (line->dl != NULL) {
        if (line->flags & MODWEAR_XLU) {
            MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
            gSPDisplayList(POLY_XLU_DISP++, line->dl);
        } else {
            MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
            gSPDisplayList(POLY_OPA_DISP++, line->dl);
        }
    } else if (line->draw != NULL) {
        line->draw(play, holder);
    }
    if (look != NULL) {
        gSPSegment(POLY_OPA_DISP++, 0x06, holderSegment);
        gSPSegment(POLY_XLU_DISP++, 0x06, holderSegment);
    }

    CLOSE_DISPS(play->state.gfxCtx);
}

s32 ModWear_DrawHere(PlayState* play, Actor* holder, s32 wear, f32 scale) {
    static const s16 sWhole[3] = { 1000, 1000, 1000 };
    const ModWearPlace* place;

    if ((wear < 0) || (wear >= MOD_WEAR_COUNT) || (ModWear_AskLook(wear) != MODWEAR_DRAWN)) {
        return false;
    }
    Matrix_Push();
    // As it sits in human Link's hand (its place there, a hand limb's units): a look made turned or offset in its place
    // (the Master Sword's) lies as it's held; one with no place there, its whole self as it's made
    place = ModWear_Place(wear, MODWEAR_BODY_HUMAN);
    if (place != NULL) {
        Matrix_Translate(place->pos[0], place->pos[1], place->pos[2], MTXMODE_APPLY);
        Matrix_RotateZYX(place->rot[2], place->rot[1], place->rot[0], MTXMODE_APPLY);
        ModWear_DrawNow(play, holder, wear, place->size, scale);
    } else {
        ModWear_DrawNow(play, holder, wear, sWhole, scale);
    }
    Matrix_Pop();
    gModWear.drawnHere++;
    return true;
}

void ModWear_AuraPasses(PlayState* play, Gfx* dl, f32 pivotY, u32 prim1, u32 prim2) {
    u32 frames = play->gameplayFrames;
    f32 flicker = 1.0f + 0.12f * Math_SinS(frames * 0x1C00) + 0.06f * Math_SinS(frames * 0x3100);
    u32 prim = prim1;
    s32 pass;

    OPEN_DISPS(play->state.gfxCtx);

    // Two layers, scaled and rolled about the blade's axis (x, at height pivotY) at different rates: the flicker
    for (pass = 0; pass < 2; pass++) {
        Matrix_Push();
        Matrix_Translate(0.0f, pivotY, 0.0f, MTXMODE_APPLY);
        if (pass == 0) {
            Matrix_RotateXS(frames * 0x900, MTXMODE_APPLY);
            Matrix_Scale(1.0f, flicker, flicker, MTXMODE_APPLY);
        } else {
            Matrix_RotateXS(-(s16)(frames * 0x600) + 0x2000, MTXMODE_APPLY);
            Matrix_Scale(1.02f, 1.4f - 0.3f * flicker, 1.4f - 0.3f * flicker, MTXMODE_APPLY);
        }
        Matrix_Translate(0.0f, -pivotY, 0.0f, MTXMODE_APPLY);
        MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
        gDPSetPrimColor(POLY_XLU_DISP++, 0, 0, prim >> 24, prim >> 16, prim >> 8, prim);
        gSPDisplayList(POLY_XLU_DISP++, dl);
        Matrix_Pop();
        prim = prim2;
    }

    CLOSE_DISPS(play->state.gfxCtx);
}

void ModWear_RowsAsking(PlayState* play, s32 on) {
    if (on) {
        ModWear_Drop(play->state.frames);
    }
    gModWear.rowsAsking = on;
}

/**
 * Whether `ask` is drawn on `limb` of `body` at this draw: its look in, a place there, and a hand that holds a sword
 * for a place worn only then (the fist granted: ModWear_Fist)
 */
static const ModWearPlace* ModWear_AskOn(ModWearAsk* ask, s32 body, s32 limb) {
    const ModWearPlace* place;

    if ((ask->wear == MOD_WEAR_NONE) || !ModWear_Ready(ask->wear)) {
        return NULL;
    }
    place = ModWear_Place(ask->wear, body);
    if ((place == NULL) || (place->limb != limb)) {
        return NULL;
    }
    return place;
}

s32 ModWear_Fist(Player* player, s32 limb) {
    s32 body = ModLink_Body(player);
    s32 swordHand = (player->leftHandType == PLAYER_MODELTYPE_LH_ONE_HAND_SWORD) ||
                    (player->leftHandType == PLAYER_MODELTYPE_LH_TWO_HAND_SWORD);
    const ModWearPlace* place;
    ModWearAsk* ask;
    s32 fist = false;

    if (player->actor.id != ACTOR_PLAYER) {
        return false;
    }
    for (ask = gModWear.asks; ask < gModWear.asks + MODWEAR_ASKS; ask++) {
        place = ModWear_AskOn(ask, body, limb);
        if (place == NULL) {
            continue;
        }
        if ((place->flags & MODWEAR_FIST) || ((place->flags & MODWEAR_ON_SWORD_HAND) && swordHand)) {
            ask->fist = true;
            fist = true;
        }
    }
    return fist;
}

// `limb` of `body` drawn now, its matrix the current one: taken for each ask placed on it
static void ModWear_Take(s32 body, s32 limb) {
    const ModWearPlace* place;
    ModWearAsk* ask;

    for (ask = gModWear.asks; ask < gModWear.asks + MODWEAR_ASKS; ask++) {
        place = ModWear_AskOn(ask, body, limb);
        // A place worn only on a sword hand only with the fist granted round it
        if ((place != NULL) && (!(place->flags & MODWEAR_ON_SWORD_HAND) || ask->fist)) {
            Matrix_Get(&gModWear.mtx[ask - gModWear.asks]);
            ask->limb = limb;
        }
    }
}

void ModWear_Limb(PlayState* play, Actor* actor, s32 limb, Gfx* dl) {
    // Only Link's own drawn limbs (the head in first person isn't: what's on it isn't either)
    if ((actor->id == ACTOR_PLAYER) && (dl != NULL)) {
        ModWear_Take(ModLink_Body((Player*)actor), limb);
    }
}

// The body another skeleton's actor took limbs of (ModWear_LimbOf), for its ModWear_DrawCaptured
static s8 sTakenBody;

void ModWear_LimbOf(s32 body, s32 limb) {
    sTakenBody = body;
    ModWear_Take(body, limb);
}

/**
 * Every ask taken at a limb drawn: each at its place on it (`body`'s), drawn after the whole skeleton; the takes
 * cleared for the next draw. Counted in `drawn`, its limb and wear noted for Link's (`link`)
 */
static void ModWear_DrawTaken(PlayState* play, Actor* holder, s32 body, s32 link) {
    const ModWearPlace* place;
    ModWearAsk* ask;
    s32 i;

    if (link) {
        gModWear.limbs = 0;
        gModWear.worn = 0;
    }
    for (i = 0; i < MODWEAR_ASKS; i++) {
        ask = &gModWear.asks[i];
        if ((ask->wear != MOD_WEAR_NONE) && (ask->limb != 0) &&
            ((place = ModWear_Place(ask->wear, body)) != NULL)) {
            Matrix_Push();
            Matrix_Put(&gModWear.mtx[i]);
            Matrix_Translate(place->pos[0], place->pos[1], place->pos[2], MTXMODE_APPLY);
            Matrix_RotateZYX(place->rot[2], place->rot[1], place->rot[0], MTXMODE_APPLY);
            ModWear_DrawNow(play, holder, ask->wear, place->size, ask->scale);
            Matrix_Pop();
            if (link) {
                gModWear.limbs |= 1 << ask->limb;
                gModWear.worn |= 1 << ask->wear;
                gModWear.drawn++;
            }
        }
        ask->limb = 0;
        ask->fist = false;
    }
}

void ModWear_DrawLink(PlayState* play, Actor* actor) {
    if (actor->id == ACTOR_PLAYER) {
        ModWear_DrawTaken(play, actor, ModLink_Body((Player*)actor), true);
    }
}

void ModWear_DrawCaptured(PlayState* play, Actor* holder) {
    ModWear_DrawTaken(play, holder, sTakenBody, false);
}

void ModWear_OnSceneStart(PlayState* play) {
    s32 i;

    // The looks' buffers went with the scene before's arena; no ask carries over
    for (i = 0; i < MODWEAR_LOOKS; i++) {
        ModObjStream_Forget(&gModWear.looks[i].stream);
        gModWear.looks[i].objectId = 0;
        gModWear.looks[i].started = false;
        gModWear.looks[i].keep = 0;
        gModWear.looks[i].asked = false;
        gModWear.looks[i].noRoom = false;
        gModWear.looks[i].drawn = false;
    }
    for (i = 0; i < MODWEAR_ASKS; i++) {
        gModWear.asks[i].wear = MOD_WEAR_NONE;
        gModWear.asks[i].limb = 0;
    }
    gModWear.limbs = 0;
    gModWear.worn = 0;
    gModWear.rowsAsking = false;
}

void ModWear_FrameInput(PlayState* play, Player* player, void* input) {
    ModWearLook* look;
    s32 story;
    s32 i;

    ModWear_Drop(play->state.frames);
    for (look = gModWear.looks; look < gModWear.looks + MODWEAR_LOOKS; look++) {
        // A buffer let go of while it was drawn is freed now (the frame that drew it is done)
        ModObjStream_Update(&look->stream);
        if (look->objectId == 0) {
            continue;
        }
        if (look->asked) {
            look->keep = MODWEAR_KEEP_FRAMES;
        } else if (look->keep > 0) {
            look->keep--;
        }
        look->asked = false;
        if (look->keep == 0) {
            // Let go of: drawn up to last frame, its buffer is freed at the next poll; the slot free again
            if (look->started) {
                ModObjStream_Release(&look->stream, look->drawn);
            }
            look->objectId = 0;
            look->started = false;
            look->noRoom = false;
        } else if (!look->started && !look->noRoom) {
            story = false;
            for (i = 0; i < MOD_WEAR_COUNT; i++) {
                if ((sWears[i].objectId == look->objectId) && (sWears[i].flags & MODWEAR_STORY)) {
                    story = true;
                }
            }
            // A look the story gave Link: begun wherever a block holds it (tried again next frame if none does). One
            // he puts on himself is begun at the press (ModWear_Start): asked here, only with the margin kept. An
            // absent piece's object is never streamed (MODOBJSTREAM_NO_PIECE): refused, story or not, until let go
            look->started = story ? ModObjStream_Start(&look->stream, look->objectId)
                                  : ModObjStream_StartIfRoom(&look->stream, look->objectId);
            look->noRoom = !look->started && (!story || (look->stream.noRoom == MODOBJSTREAM_NO_PIECE));
        }
        if (look->started) {
            ModObjStream_Ready(&look->stream);
        }
        look->drawn = false;
    }
}
