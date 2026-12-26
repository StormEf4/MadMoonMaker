/*
 * File: z_mod_actor.c
 * Description: Mod: the actor traits table (see mod_actor.h). One row per actor that one of the mod's features treats
 * specially, saying how. scripts/check.sh (tools/check_actor_traits.py) fails when one of the mod's own actors has no
 * row, or when the rows aren't in actor id order.
 *
 * And the owned holds on other actors (ModActor_Take, mod_actor.h): who has taken which actor over, its scale, tilt and
 * room kept to give back
 */

#include "global.h"
#include "libc/string.h"
#include "mod_actor.h"
#include "mod_boss.h"
#include "mod_place.h"
// The rows for some params: a bomb's body, not its blast (BOMB_TYPE_*); a small rock, not a boulder (ISHI_SIZE_*)
#include "overlays/actors/ovl_En_Bom/z_en_bom.h"
#include "overlays/actors/ovl_En_Ishi/z_en_ishi.h"

#define HOOK MOD_ACTOR_HOOK_PASSES
#define JOY MOD_ACTOR_GATHER_IMMUNE
#define NO_LIFT MOD_ACTOR_NO_LIFT
#define NO_FREEZE MOD_ACTOR_TIME_STOP_EXEMPT
#define NOT_PERSON MOD_ACTOR_NOT_PERSON
#define NO_FIRE MOD_ACTOR_SPARED_BY_FIRE
#define PROJECTILE MOD_ACTOR_PROJECTILE
#define REMAINS MOD_ACTOR_BOSS_REMAINS
#define BOSS_SIZED MOD_ACTOR_BOSS_SIZED
#define GAME_BOSS MOD_ACTOR_GAME_BOSS
#define NO_STOMP MOD_ACTOR_NO_STOMP
#define ONE_PERSON MOD_ACTOR_ONE_PERSON
#define MENDS_BLADES MOD_ACTOR_MENDS_BLADES
#define BREAKS MOD_ACTOR_BREAKABLE
#define BATS MOD_ACTOR_BATS
#define BATS_BACK MOD_ACTOR_BATS_BACK
#define POLE MOD_ACTOR_POLE
#define SPIRIT MOD_ACTOR_SPIRIT_PASSES

// How far an actor may have wandered from its spawn point and still be matched to its room's entry (ModActor_OriginOf)
#define MOD_ACTOR_ENTRY_MATCH_DIST_SQ SQ(400.0f)

// In actor id order (the number in the actor table's comment); an actor with rows for some params has them first, then
// its row for any params. The gathering also spares the whole boss list, and the NPC kills and the fire only take NPCs:
// those rules are theirs
// clang-format off
static const ModActorTraits sActorTraits[] = {
    /* 0x000 */ { ACTOR_PLAYER, 0, 0, HOOK },                                     // Link
    /* 0x007 */ { ACTOR_EN_PAMETFROG, 0, 0, JOY | GAME_BOSS | NO_STOMP },          // Gekko
    /* 0x008 */ { ACTOR_EN_OKUTA, 0, 0, PROJECTILE },                             // An Octorok's rock (in the props)
    /* 0x009 */ { ACTOR_EN_BOM, 0xFFFF, BOMB_TYPE_BODY, BATS },                   // A bomb (its body, not its blast): the paddle bats it
    /* 0x00C */ { ACTOR_EN_FIREFLY, 0, 0, BATS },                                 // Keese
    /* 0x010 */ { ACTOR_EN_ELF, 0, 0, HOOK | JOY | NO_LIFT | NO_FREEZE },         // Tatl
    /* 0x011 */ { ACTOR_EN_NIW, 0, 0, BATS_BACK },                                // Cuccos: batted, they come back down
    /* 0x012 */ { ACTOR_EN_TITE, 0, 0, BATS },                                    // Tektites
    /* 0x019 */ { ACTOR_EN_DINOFOS, 0, 0, NO_STOMP },                              // Dinolfos (Woodfall's and the well's mini-boss too)
    /* 0x038 */ { ACTOR_DOOR_WARP1, 0, 0, NO_LIFT },                              // The blue warp out of a lair
    /* 0x03B */ { ACTOR_EN_DEKUNUTS, 0, 0, BATS },                                // Mad Scrubs
    /* 0x03C */ { ACTOR_EN_BBFALL, 0, 0, BATS },                                  // Red Bubbles
    /* 0x03D */ { ACTOR_ARMS_HOOK, 0, 0, HOOK },                                  // The hookshot itself
    /* 0x03E */ { ACTOR_EN_BB, 0, 0, BATS },                                      // Blue Bubbles
    /* 0x040 */ { ACTOR_OBJ_MOD_SOLID, 0, 0, NO_LIFT },                           // The solid pieces: a line of mod_solids.def each
    /* 0x041 */ { ACTOR_EN_WOOD02, 0, 0, NO_LIFT },                               // Trees
    /* 0x043 */ { ACTOR_EN_DEATH, 0, 0, JOY | NO_STOMP },                          // Gomess
    /* 0x04B */ { ACTOR_EN_VOICE, 0, 0, NOT_PERSON | HOOK | JOY | NO_LIFT | NO_FIRE }, // A voice: an invisible person of the mod's that says its lines to Link for a game person (onTalk)
    /* 0x050 */ { ACTOR_EN_SW, 0, 0, NOT_PERSON },                                // Skulltulas (the hidden Gold ones)
    /* 0x052 */ { ACTOR_EN_MOD_PICKUP, 0, 0, NO_STOMP | NOT_PERSON | NO_LIFT },   // One of the mod's items lying where a game enemy fell, walked into to take it
    /* 0x05A */ { ACTOR_EN_MOD_BODY_ITEMS, 0, 0, 0 },                             // the body-items kit's code, kept while Link is drawn as another body
    /* 0x065 */ { ACTOR_EN_BIGSLIME, 0, 0, GAME_BOSS | NO_STOMP },                 // Gekko and Mad Jelly
    /* 0x07B */ { ACTOR_EFF_DUST, 0, 0, NOT_PERSON },                             // Dust
    /* 0x082 */ { ACTOR_OBJ_TSUBO, 0, 0, BREAKS | BATS },                         // Pots: a blow breaks one, the paddle bats it
    /* 0x084 */ { ACTOR_EN_IK, 0, 0, JOY | NO_STOMP },                             // Iron Knuckle
    /* 0x086 */ { ACTOR_OBJ_MOD_WATER, 0, 0, JOY | NO_LIFT },                     // the kit's water that rises and falls: one of the scene's water boxes moved between two levels on a switch flag, its surface drawn
    /* 0x088 */ { ACTOR_OBJ_MOD_ICE, 0, 0, NO_LIFT },                             // the kit's ice: a wall of it, or a block round something frozen inside, melted by fire (a Fire Arrow's blow) and gone, its switch flag set
    /* 0x090 */ { ACTOR_EN_KUSA, 0, 0, HOOK | BREAKS },                           // Bushes and grass: a blow cuts them
    /* 0x09E */ { ACTOR_ITEM_INBOX, 0, 0, NOT_PERSON },                           // An item in a box
    /* 0x0A4 */ { ACTOR_EN_GM, 0, 0, ONE_PERSON },                              // Gorman (the inn, the Milk Bar, East Clock Town)
    /* 0x0AB */ { ACTOR_OBJ_MOD_SHOCK, 0, 0, NO_LIFT },                           // the kit's things a shock wakes: a dead coil, an iron post that passes a burst on, a gear lift
    /* 0x0B0 */ { ACTOR_EN_ISHI, 1, ISHI_SIZE_SMALL_ROCK, BATS },                 // A small rock (not a boulder): the paddle bats it
    /* 0x0DA */ { ACTOR_EN_NUTSBALL, 0, 0, PROJECTILE },                          // A Deku Scrub's nut
    /* 0x0EF */ { ACTOR_EN_GS, 0, 0, MENDS_BLADES },                             // Gossip stones
    /* 0x109 */ { ACTOR_EN_GRASSHOPPER, 0, 0, BATS },                             // Dragonflies
    /* 0x10B */ { ACTOR_OBJ_GRASS, 0, 0, HOOK | BREAKS },                         // Grass (the fields' patches): a blow cuts it
    /* 0x10C */ { ACTOR_OBJ_GRASS_CARRY, 0, 0, HOOK },                            // Grass
    /* 0x115 */ { ACTOR_EN_KNIGHT, 0, 0, JOY | GAME_BOSS | NO_STOMP },             // Igos du Ikana
    /* 0x129 */ { ACTOR_BOSS_01, 0, 0, JOY | GAME_BOSS | NO_STOMP },               // Odolwa
    /* 0x12A */ { ACTOR_BOSS_02, 0, 0, JOY | GAME_BOSS | NO_STOMP },               // The Twinmold
    /* 0x12B */ { ACTOR_BOSS_03, 0, 0, JOY | GAME_BOSS | NO_STOMP },               // Gyorg
    /* 0x12C */ { ACTOR_BOSS_04, 0, 0, JOY | GAME_BOSS | NO_STOMP },               // Wart
    /* 0x12D */ { ACTOR_BOSS_05, 0, 0, JOY },                                     // Bio Deku Babas
    /* 0x12E */ { ACTOR_BOSS_06, 0, 0, JOY | NO_STOMP },                           // Igos du Ikana's curtain
    /* 0x12F */ { ACTOR_BOSS_07, 0, 0, JOY | GAME_BOSS | NO_STOMP },               // Majora
    /* 0x13E */ { ACTOR_OBJ_FLOWERPOT, 0, 0, BREAKS },                            // Flowerpots: a blow breaks one
    /* 0x144 */ { ACTOR_EN_BIGPAMET, 0, 0, JOY | GAME_BOSS | NO_STOMP },           // Gekko's snapper
    /* 0x155 */ { ACTOR_EN_BAGUO, 0, 0, BATS },                                   // Nejirons
    /* 0x159 */ { ACTOR_EN_TEST3, 0, 0, ONE_PERSON },                           // Kafei (the Laundry Pool, the Curiosity Shop, Ikana)
    /* 0x15D */ { ACTOR_EN_WIZ, 0, 0, JOY | NO_STOMP },                            // Wizzrobe
    /* 0x164 */ { ACTOR_EN_MKK, 0, 0, BATS },                                     // Boes
    /* 0x16F */ { ACTOR_EN_RAT, 0, 0, BATS },                                     // Real Bombchus
    /* 0x171 */ { ACTOR_EN_KUSA2, 0, 0, HOOK | BREAKS },                          // Keaton grass: a blow cuts it
    /* 0x17C */ { ACTOR_EN_FALL, 0, 0, JOY | NO_LIFT },                           // The Moon
    /* 0x182 */ { ACTOR_EN_JSO2, 0, 0, JOY | NO_STOMP },                           // The Garo Master
    /* 0x184 */ { ACTOR_EN_EGOL, 0, 0, JOY | NO_STOMP },                           // Eyegore
    /* 0x1B5 */ { ACTOR_EN_OSN, 0, 0, JOY | NO_FIRE | NO_STOMP },                  // The Happy Mask Salesman
    /* 0x1D4 */ { ACTOR_EN_SNOWWD, 0, 0, NO_LIFT },                               // Snowy trees
    /* 0x1D5 */ { ACTOR_EN_PM, 0, 0, ONE_PERSON },                              // The Postman (his rounds of Clock Town)
    /* 0x1DD */ { ACTOR_BOSS_HAKUGIN, 0, 0, JOY | GAME_BOSS | NO_STOMP },          // Goht
    /* 0x202 */ { ACTOR_EN_AN, 0, 0, ONE_PERSON },                              // Anju (the inn, the Laundry Pool, East Clock Town)
    /* 0x207 */ { ACTOR_OBJ_DORA, 0, 0, NOT_PERSON },                             // The Swordsman's School gong
    /* 0x208 */ { ACTOR_EN_BIGPO, 0, 0, NO_STOMP },                                // Big Poe (the well's mini-boss too)
    /* 0x209 */ { ACTOR_OBJ_KENDO_KANBAN, 0, 0, NOT_PERSON },                     // The Swordsman's School board
    /* 0x215 */ { ACTOR_OBJ_UM, 0, 0, NOT_PERSON },                               // Cremia's cart
    /* 0x216 */ { ACTOR_EN_NEO_REEBA, 0, 0, BATS },                               // Leevers
    /* 0x21D */ { ACTOR_EN_KAIZOKU, 0, 0, NO_STOMP },                              // The Pirates' Fortress fighters (mini-bosses)
    /* 0x220 */ { ACTOR_EN_MA_YTO, 0, 0, ONE_PERSON },                          // Cremia (the ranch, the Milk Bar)
    /* 0x223 */ { ACTOR_OBJ_WARPSTONE, 0, 0, MENDS_BLADES },                     // Owl statues
    /* 0x229 */ { ACTOR_OBJ_TREE, 0, 0, POLE },                                // A tree (both sizes): Mario climbs it as a pole
    /* 0x237 */ { ACTOR_EN_SUTTARI, 0, 0, ONE_PERSON },                         // Sakon (North and East Clock Town, Ikana)
    /* 0x23C */ { ACTOR_OBJ_YASI, 0, 0, POLE },                                // A palm tree: Mario climbs it as a pole
    /* 0x248 */ { ACTOR_EN_GURUGURU, 0, 0, ONE_PERSON },                        // Guru-Guru (the Laundry Pool, the inn)
    /* 0x25A */ { ACTOR_EN_SC_RUPPE, 0, 0, NOT_PERSON },                          // The Pirates' Fortress rupees
    /* 0x262 */ { ACTOR_EN_AL, 0, 0, ONE_PERSON },                              // Madame Aroma (her office, the Milk Bar)
    /* 0x28F */ { ACTOR_EN_BSB, 0, 0, JOY | NO_STOMP },                            // Captain Keeta
    /* 0x2AF */ { ACTOR_EN_INVISIBLE_RUPPE, 0, 0, NOT_PERSON },                   // Invisible rupees
};
// clang-format on

/**
 * The first row for `actor` whose params match, or NULL (not ModActor_Find: that's the kit's, mod_event.h)
 */
static const ModActorTraits* ModActor_Row(Actor* actor) {
    s32 lo = 0;
    s32 hi = ARRAY_COUNT(sActorTraits);
    s32 mid;

    // The first row for the actor's id: the rows are in id order
    while (lo < hi) {
        mid = (lo + hi) / 2;
        if (sActorTraits[mid].id < actor->id) {
            lo = mid + 1;
        } else {
            hi = mid;
        }
    }
    for (; (lo < ARRAY_COUNT(sActorTraits)) && (sActorTraits[lo].id == actor->id); lo++) {
        if ((actor->params & sActorTraits[lo].paramsMask) == sActorTraits[lo].params) {
            return &sActorTraits[lo];
        }
    }
    return NULL;
}

u32 ModActor_Traits(Actor* actor) {
    const ModActorTraits* row = ModActor_Row(actor);

    // And what a boss fight's claim on it gives it (nothing claimed: nothing)
    return ((row != NULL) ? row->traits : 0) | ModBoss_ActorFlags(actor);
}

s32 ModActor_Has(Actor* actor, u32 trait) {
    return (ModActor_Traits(actor) & trait) != 0;
}

s32 ModActor_Tint(Actor* actor, u16 colorFlag, u16 intensity, u16 frames) {
    // Only where the filter is no one's timer: Link's (ModLink_Tint owns it)
    if (actor->category != ACTORCAT_PLAYER) {
        return false;
    }
    Actor_SetColorFilter(actor, colorFlag, intensity, COLORFILTER_BUFFLAG_OPA, frames);
    return true;
}

// Whether a colour is on the opaque list's fog now (ModActor_ColourEnd puts the scene's back)
static u8 sColoured;

// Deeper than a hit flash (`depth` past 256): the fog's far end drawn in from the flash's deepest (MODACTOR_FLASH_FAR,
// func_800AE434's at 256) to MODACTOR_DEEPEST_FAR at MODACTOR_DEEPEST, so more of the colour lies over the actor's own
// (at the flash's deepest about three fifths of it, at MODACTOR_DEEPEST nearly all of it)
#define MODACTOR_FLASH_FAR 1700
#define MODACTOR_DEEPEST_FAR 1000
#define MODACTOR_DEEPEST 512

void ModActor_ColourBegin(PlayState* play, Actor* actor, u32 rgba, s16 depth) {
    Color_RGBA8_u32 colour;

    // Its own filter wins (Actor_Draw set it before the drawActor rows, and takes it off after)
    if (actor->colorFilterTimer != 0) {
        return;
    }
    // (Its bytes are r, g, b, a in that order: the N64's big-endian word)
    colour.rgba = rgba;
    if (depth <= 256) {
        // The hit flash's fog, as deep as a flash `depth` 256ths of the way through (256: its first frame's, the deepest)
        func_800AE434(play, (Color_RGBA8*)&colour, CLAMP_MIN(depth, 0), 256);
    } else {
        // Deeper: the same fog, its far end nearer
        depth = CLAMP_MAX(depth, MODACTOR_DEEPEST);
        OPEN_DISPS(play->state.gfxCtx);
        gDPPipeSync(POLY_OPA_DISP++);
        gDPSetFogColor(POLY_OPA_DISP++, colour.r, colour.g, colour.b, colour.a);
        gSPFogPosition(POLY_OPA_DISP++, 0,
                       MODACTOR_FLASH_FAR - ((depth - 256) * (MODACTOR_FLASH_FAR - MODACTOR_DEEPEST_FAR)) /
                                                (MODACTOR_DEEPEST - 256));
        CLOSE_DISPS(play->state.gfxCtx);
    }
    sColoured = true;
}

void ModActor_ColourEnd(PlayState* play) {
    if (!sColoured) {
        return;
    }
    sColoured = false;
    func_800AE5A0(play);
}

// ---------------------------------------------------------------------------------------------------------------------
// Where an actor came from (ModActorOrigin)

/**
 * A ONE_PERSON row's actor: `origin` himself anywhere (his id, and his params under the row's mask). False for any other
 */
static s32 ModActor_OnePerson(Actor* actor, ModActorOrigin* origin) {
    const ModActorTraits* row = ModActor_Row(actor);

    if ((row == NULL) || !(row->traits & MOD_ACTOR_ONE_PERSON)) {
        return false;
    }
    origin->sceneId = MOD_ACTOR_ORIGIN_ANYWHERE;
    origin->actorId = actor->id;
    origin->pos.x = actor->params & row->paramsMask;
    origin->pos.y = origin->pos.z = 0;
    return true;
}

/**
 * The room's entry `actor` was spawned from: its id, the closest place to its home
 */
static ActorEntry* ModActor_EntryOf(PlayState* play, Actor* actor) {
    ActorEntry* entry = play->setupActorList;
    ActorEntry* best = NULL;
    f32 bestDistSq = MOD_ACTOR_ENTRY_MATCH_DIST_SQ;
    // Negative once the room's actors have been spawned
    s32 count = ABS(play->numSetupActors);
    s32 i;
    f32 distSq;

    if (entry == NULL) {
        return NULL;
    }
    for (i = 0; i < count; i++, entry++) {
        if ((entry->id & 0x1FFF) == actor->id) {
            distSq = SQ(entry->pos.x - actor->home.pos.x) + SQ(entry->pos.y - actor->home.pos.y) +
                     SQ(entry->pos.z - actor->home.pos.z);
            if (distSq < bestDistSq) {
                bestDistSq = distSq;
                best = entry;
            }
        }
    }
    return best;
}

s32 ModActor_OriginOf(PlayState* play, Actor* actor, ModActorOrigin* origin) {
    ActorEntry* entry;

    origin->sceneId = play->sceneId;
    // A stand-in (a REPLACE line's) is the one it stands in for, at that one's entry's place
    origin->actorId = ModPlace_StandsFor(actor, &origin->pos);
    if ((origin->actorId != 0) || ModActor_OnePerson(actor, origin)) {
        return true;
    }
    origin->actorId = actor->id;
    entry = ModActor_EntryOf(play, actor);
    if (entry != NULL) {
        origin->pos = entry->pos;
        return true;
    }
    if (ModPlace_LineOf(play, actor, &origin->pos)) {
        return true;
    }
    origin->sceneId = MOD_ACTOR_ORIGIN_SPAWNED;
    origin->pos.x = actor->home.pos.x;
    origin->pos.y = actor->home.pos.y;
    origin->pos.z = actor->home.pos.z;
    return false;
}

void ModActor_EntryOrigin(PlayState* play, ActorEntry* entry, Actor* actor, ModActorOrigin* origin) {
    origin->sceneId = play->sceneId;
    origin->actorId = ModPlace_StandsFor(actor, &origin->pos);
    if ((origin->actorId != 0) || ModActor_OnePerson(actor, origin)) {
        return;
    }
    origin->actorId = entry->id & 0x1FFF;
    origin->pos = entry->pos;
}

s32 ModActor_SameOrigin(const ModActorOrigin* a, const ModActorOrigin* b) {
    return (a->sceneId != MOD_ACTOR_ORIGIN_SPAWNED) && (a->sceneId == b->sceneId) && (a->actorId == b->actorId) &&
           (a->pos.x == b->pos.x) && (a->pos.y == b->pos.y) && (a->pos.z == b->pos.z);
}

// ---------------------------------------------------------------------------------------------------------------------
// An actor drawn another shape (ModActor_ReshapeBegin)

// Whether a shape is on the view's projection now (End puts it back)
static u8 sReshaped;

void ModActor_ReshapeBegin(PlayState* play, Actor* actor, f32 width, f32 height) {
    MtxF mf;
    Mtx* mtx = GRAPH_ALLOC(play->state.gfxCtx, sizeof(Mtx));

    // Scaled about its feet, in world space: T(feet) S T(-feet), the translation row of a row-vector matrix. Multiplied
    // onto the projection (F3DEX2's MUL premultiplies: a vertex goes model, this, view, projection)
    SkinMatrix_SetScale(&mf, width, height, width);
    mf.xw = actor->world.pos.x * (1.0f - width);
    mf.yw = actor->world.pos.y * (1.0f - height);
    mf.zw = actor->world.pos.z * (1.0f - width);
    guMtxF2L(mf.mf, mtx);

    OPEN_DISPS(play->state.gfxCtx);
    gSPMatrix(POLY_OPA_DISP++, mtx, G_MTX_NOPUSH | G_MTX_MUL | G_MTX_PROJECTION);
    gSPMatrix(POLY_XLU_DISP++, mtx, G_MTX_NOPUSH | G_MTX_MUL | G_MTX_PROJECTION);
    CLOSE_DISPS(play->state.gfxCtx);
    sReshaped = true;
}

void ModActor_ReshapeEnd(PlayState* play) {
    if (!sReshaped) {
        return;
    }
    sReshaped = false;
    // The view's own, as View_ApplyPerspective put it on both lists this frame (the projection has no stack to pop)
    OPEN_DISPS(play->state.gfxCtx);
    gSPMatrix(POLY_OPA_DISP++, play->view.projectionPtr, G_MTX_NOPUSH | G_MTX_LOAD | G_MTX_PROJECTION);
    gSPMatrix(POLY_OPA_DISP++, play->view.viewingPtr, G_MTX_NOPUSH | G_MTX_MUL | G_MTX_PROJECTION);
    gSPMatrix(POLY_XLU_DISP++, play->view.projectionPtr, G_MTX_NOPUSH | G_MTX_LOAD | G_MTX_PROJECTION);
    gSPMatrix(POLY_XLU_DISP++, play->view.viewingPtr, G_MTX_NOPUSH | G_MTX_MUL | G_MTX_PROJECTION);
    CLOSE_DISPS(play->state.gfxCtx);
}

void ModActor_Freeze(Actor* actor, s16 frames) {
    if (actor->freezeTimer < frames) {
        actor->freezeTimer = frames;
    }
}

s8 ModActor_Keep(Actor* actor) {
    s8 room = actor->room;

    actor->room = -1;
    return room;
}

void ModActor_Return(PlayState* play, Actor* actor, s8 room) {
    // (Its own room loaded still: the room Link's in, or the one he came from, both loaded while he's between them)
    if ((room < 0) || (play == NULL) || (room == play->roomCtx.curRoom.num) || (room == play->roomCtx.prevRoom.num)) {
        actor->room = room;
    } else {
        actor->room = play->roomCtx.curRoom.num;
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Owned holds (ModActor_Take)

// (ModActorHold is mod_actor.h's.) Not static: the play test reads the table by name (tools/playtest/mm.py's holds),
// and IDO keeps no static's name; no feature reads it
ModActorHold gModActorHolds[MOD_ACTOR_HOLDS_MAX];

/**
 * `actor`'s hold, or NULL. One whose actor is gone (killed, or out of its list: a room change, a scene's end) is
 * forgotten, nothing given back (there's nothing to give it to)
 */
static ModActorHold* ModActor_HoldOf(PlayState* play, Actor* actor) {
    ModActorHold* hold;
    s32 i;

    if (actor == NULL) {
        return NULL;
    }
    for (i = 0; i < MOD_ACTOR_HOLDS_MAX; i++) {
        hold = &gModActorHolds[i];
        if ((hold->owner == MOD_ACTOR_HOLD_NONE) || (hold->actor != actor)) {
            continue;
        }
        if (!ModBoss_ActorListed(play, actor, hold->category) || (actor->update == NULL)) {
            hold->owner = MOD_ACTOR_HOLD_NONE;
            return NULL;
        }
        return hold;
    }
    return NULL;
}

s32 ModActor_Take(PlayState* play, Actor* actor, s32 owner, s32 flags) {
    ModActorHold* hold = ModActor_HoldOf(play, actor);
    s32 i;

    if (hold != NULL) {
        return hold->owner == owner;
    }
    if ((actor == NULL) || (actor->update == NULL)) {
        return false;
    }
    for (i = 0; i < MOD_ACTOR_HOLDS_MAX; i++) {
        hold = &gModActorHolds[i];
        if (hold->owner == MOD_ACTOR_HOLD_NONE) {
            hold->actor = actor;
            hold->scale = actor->scale;
            hold->rot = actor->shape.rot;
            hold->category = actor->category;
            hold->owner = owner;
            hold->flags = flags;
            hold->room = (flags & MOD_ACTOR_TAKE_ROOMS) ? ModActor_Keep(actor) : actor->room;
            if ((flags & MOD_ACTOR_TAKE_SEEN) && (actor->flags & ACTOR_FLAG_REACT_TO_LENS)) {
                actor->flags &= ~ACTOR_FLAG_REACT_TO_LENS;
                hold->flags |= MOD_ACTOR_TAKE_WAS_LENS;
            }
            ModActor_Freeze(actor, 2);
            return true;
        }
    }
    return false;
}

s32 ModActor_Held(PlayState* play, Actor* actor, s32 owner) {
    ModActorHold* hold = ModActor_HoldOf(play, actor);

    if ((hold == NULL) || (hold->owner != owner)) {
        return false;
    }
    ModActor_Freeze(actor, 2);
    return true;
}

// The game's (z_actor.c, in no header): Link's states that freeze each actor list (Actor_UpdateAll)
extern u32 sCategoryFreezeMasks[ACTORCAT_MAX];

s32 ModActor_Updates(PlayState* play, Actor* actor) {
    return (actor->freezeTimer <= 1) &&
           (actor->flags & (ACTOR_FLAG_INSIDE_CULLING_VOLUME | ACTOR_FLAG_UPDATE_CULLING_DISABLED)) &&
           ((actor->flags & ACTOR_FLAG_FREEZE_EXCEPTION) ||
            !(GET_PLAYER(play)->stateFlags1 & sCategoryFreezeMasks[actor->category]));
}

s32 ModActor_Holder(PlayState* play, Actor* actor) {
    ModActorHold* hold = ModActor_HoldOf(play, actor);

    return (hold != NULL) ? hold->owner : MOD_ACTOR_HOLD_NONE;
}

void ModActor_Release(PlayState* play, Actor* actor) {
    ModActorHold* hold = ModActor_HoldOf(play, actor);

    if (hold == NULL) {
        return;
    }
    actor->scale = hold->scale;
    actor->shape.rot.x = hold->rot.x;
    actor->shape.rot.z = hold->rot.z;
    if (hold->flags & MOD_ACTOR_TAKE_ROOMS) {
        ModActor_Return(play, actor, hold->room);
    }
    if (hold->flags & MOD_ACTOR_TAKE_WAS_LENS) {
        actor->flags |= ACTOR_FLAG_REACT_TO_LENS;
    }
    hold->owner = MOD_ACTOR_HOLD_NONE;
}

void ModActor_ReleaseAll(PlayState* play, s32 owner) {
    s32 i;

    for (i = 0; i < MOD_ACTOR_HOLDS_MAX; i++) {
        if (gModActorHolds[i].owner == owner) {
            // (One gone is forgotten by the release's look)
            ModActor_Release(play, gModActorHolds[i].actor);
        }
    }
}

void ModActor_OnSceneStart(PlayState* play) {
    bzero(gModActorHolds, sizeof(gModActorHolds));
}
