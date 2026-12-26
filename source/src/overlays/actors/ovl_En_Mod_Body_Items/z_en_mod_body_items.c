/*
 * File: z_en_mod_body_items.c
 * Overlay: ovl_En_Mod_Body_Items
 * Description: Mod - the body-items kit's code, kept while Link is drawn as another body
 *
 * Made by tools/kit.py new-actor (--kind prop) from tools/templates/actor.c.in. The rules it starts from are each
 * commented with the commit that paid for them: keep them as the actor grows.
 *
 * The body-items kit (src/mod_body_item.h): its lines (src/mod_body_items.def) and the code behind the names Player's
 * draw asks (the list map, ModBodyItem_Frame, _Vec, _BladeLook and the drawLink row), with the body kit's own code
 * (src/kit/mod_body_draw.inc.c: ModBody_Become, _DrawBegin and _DrawEnd's), which the code segment's z_mod_body_item.c
 * and z_mod_body.c answer through gModBodyItem.kit while this actor is. Its module's frameInput row spawns it while
 * Link is to be drawn as another body (gModBody.shown: the adult, in the Temple of Time alone), ModBody_Become spawns
 * it to make him one, and it kills itself once he isn't: the code costs the actors' memory nothing in every other scene
 * (docs/how-it-works.md, "Memory").
 * It's nothing to see or touch: no model, no collider, no shadow.
 *
 * Every line is asked by the wear body Link is drawn as (ModLink_Body): no line is ever Link's own form's, so for his
 * own body (or Kafei's, a test's Player: ModBody_Shown says LINK for them) every call finds none and answers as if the
 * kit weren't there.
 */

#include "z_en_mod_body_items.h"
#include "mod_body_item.h"
#include "mod_body.h"
#include "mod_blade.h"
#include "mod_link.h"
#include "mod_wear.h"
#include "mod_boss.h"
#include "assets/objects/object_link_child/object_link_child.h"

// Both culling flags, always: without them an actor outside its culling volume doesn't update at all (not just isn't
// drawn), so it freezes mid-move as soon as the camera turns away (z_actor.c:2734-2741). Every actor of the mod's has
// had both since its first boss (230e826)
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((EnModBodyItems*)thisx)

void EnModBodyItems_Init(Actor* thisx, PlayState* play);
void EnModBodyItems_Destroy(Actor* thisx, PlayState* play);
void EnModBodyItems_Update(Actor* thisx, PlayState* play);

// Its object is GAMEPLAY_KEEP, which is always loaded: an actor whose object isn't loaded in the scene is killed every
// frame (z_actor.c:2645-2646), so every actor of the mod's is GAMEPLAY_KEEP (230e826). It draws nothing
ActorProfile En_Mod_Body_Items_Profile = {
    /**/ ACTOR_EN_MOD_BODY_ITEMS,
    /**/ ACTORCAT_PROP,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnModBodyItems),
    /**/ EnModBodyItems_Init,
    /**/ EnModBodyItems_Destroy,
    /**/ EnModBodyItems_Update,
    /**/ NULL,
};

// The game's own tables of Player's lists (z_player_lib.c's) that the lines are keyed by: no header has them
extern Gfx* gPlayerLeftHandClosedDLs[];
extern Gfx* gPlayerRightHandClosedDLs[];
extern Gfx* gPlayerRightHandBowDLs[];
extern Gfx* gPlayerRightHandInstrumentDLs[];
extern Gfx* gPlayerRightHandHookshotDLs[];
extern Gfx* gPlayerLeftHandBottleDLs[];
extern Gfx* gPlayerHandHoldingShields[];
extern Gfx* D_801C018C[];

// A list line: the game's table and its index (a list's own symbol for index < 0, MODBODY_KEY_LIST)
typedef struct ModBodyListLine {
    Gfx** table;
    s8 index;
    u8 cond; // MODBODY_IF_*
    u8 root; // MODBODY_ROOT_*
    u8 body; // MODWEAR_BODY_*
} ModBodyListLine;

// A sheath line: its state (back * 3 + sheathed) and root
typedef struct ModBodySheathLine {
    u8 body;
    u8 state;
    u8 root;
} ModBodySheathLine;

// A frame's or a vector's line: `a` its place (a vector's scale in a.x), `s` a frame's sizes
// (floats: no conversion in the code)
typedef struct ModBodySiteLine {
    u8 body;
    u8 site; // MODBODY_SITE_*
    u8 mode; // A frame's rsp (MODBODY_FRAME_RSP), a vector's MODBODY_VEC_*
    Vec3f a;
    Vec3f s;
} ModBodySiteLine;

// A blade line: its whole look on the body
typedef struct ModBodyBladeLine {
    u8 body;
    s8 blade;
    s8 wear;
} ModBodyBladeLine;

#define MODBODY_SHEATH_STATE(back, sheathed) ((back)*3 + (sheathed))

// clang-format off
#define MOD_BODY_ROOT(body, root)
#define MOD_BODY_LIST(body, table, index, cond, root) \
    { (Gfx**)(table), ((index) == MODBODY_KEY_FORM) ? 2 * PLAYER_FORM_HUMAN : (index), cond, MODBODY_ROOT_##root, body },
#define MOD_BODY_SHEATH(body, back, sheathed, root)
#define MOD_BODY_FRAME(body, site, rsp, sx, sy, sz, x, y, z)
#define MOD_BODY_VEC(body, site, mode, x, y, z)
#define MOD_BODY_BLADE(body, blade, wear)
static const ModBodyListLine sLists[] = {
#include "mod_body_items.def"
    { NULL, 0, 0, 0, MODWEAR_BODY_MAX }, // (Not a line: C89 wants the table to hold one; no body is MODWEAR_BODY_MAX)
};
#undef MOD_BODY_LIST
#undef MOD_BODY_SHEATH
#define MOD_BODY_LIST(body, table, index, cond, root)
#define MOD_BODY_SHEATH(body, back, sheathed, root) { body, MODBODY_SHEATH_STATE(back, sheathed), MODBODY_ROOT_##root },
static const ModBodySheathLine sSheaths[] = {
#include "mod_body_items.def"
    { MODWEAR_BODY_MAX, 0, 0 }, // (Not a line)
};
#undef MOD_BODY_SHEATH
#undef MOD_BODY_FRAME
#undef MOD_BODY_VEC
#define MOD_BODY_SHEATH(body, back, sheathed, root)
#define MOD_BODY_FRAME(body, site, rsp, sx, sy, sz, x, y, z) \
    { body, site, rsp, { x, y, z }, { (sx) / 1000.0f, (sy) / 1000.0f, (sz) / 1000.0f } },
#define MOD_BODY_VEC(body, site, mode, x, y, z) \
    { body, site, mode, { ((mode) == MODBODY_VEC_SCALE) ? (x) / 1000.0f : (x), y, z }, { 0, 0, 0 } },
static const ModBodySiteLine sSites[] = {
#include "mod_body_items.def"
    { MODWEAR_BODY_MAX, 0, 0, { 0, 0, 0 }, { 0, 0, 0 } }, // (Not a line)
};
#undef MOD_BODY_FRAME
#undef MOD_BODY_VEC
#undef MOD_BODY_BLADE
#define MOD_BODY_FRAME(body, site, rsp, sx, sy, sz, x, y, z)
#define MOD_BODY_VEC(body, site, mode, x, y, z)
#define MOD_BODY_BLADE(body, blade, wear) { body, blade, wear },
static const ModBodyBladeLine sBlades[] = {
#include "mod_body_items.def"
    { MODWEAR_BODY_MAX, MOD_BLADE_NONE, MOD_WEAR_NONE }, // (Not a line)
};
#undef MOD_BODY_ROOT
#undef MOD_BODY_LIST
#undef MOD_BODY_SHEATH
#undef MOD_BODY_FRAME
#undef MOD_BODY_VEC
#undef MOD_BODY_BLADE
// clang-format on

static Gfx* EnModBodyItems_List(PlayState* play, Player* player, s32 limb, Gfx* dl, Gfx* own) {
    s32 body = ModLink_Body(player);
    // Whether the blade on B is a Master Sword's line (the Master Sword, or awakened: their sources')
    const ModBlade* blade = ModBlade_Line(ModBlade_OnB(player));
    s32 master = (blade != NULL) && MOD_SRC_IS_MASTER(blade->src);
    s32 root = -1;
    s32 state;
    s32 back;
    s32 i;
    const ModBodyListLine* line;

    if (limb == PLAYER_LIMB_SHEATH) {
        // The sheath's state from the list Player picked (a sword in it: his sheath without one is the empty one) and
        // his shield on his back as Player's own draw of it has it (PLAYER_SHIELD_* is MODBODY_BACK_*)
        back = (player->sheathType == PLAYER_MODELTYPE_SHEATH_14);
        state = MODBODY_SHEATHED_NONE;
        if ((back || (player->sheathType == PLAYER_MODELTYPE_SHEATH_12)) && (dl != gLinkHumanSheathEmptyDL)) {
            state = master ? MODBODY_SHEATHED_MASTER : MODBODY_SHEATHED_OTHER;
        }
        if (back || (player->sheathType == PLAYER_MODELTYPE_SHEATH_15)) {
            state += 3 * player->currentShield;
        }
        for (i = 0; i < ARRAY_COUNT(sSheaths); i++) {
            if ((sSheaths[i].body == body) && (sSheaths[i].state == state)) {
                root = sSheaths[i].root;
            }
        }
    } else {
        for (line = sLists; line < sLists + ARRAY_COUNT(sLists); line++) {
            if ((line->body == body) && (dl == ((line->index < 0) ? (Gfx*)line->table : line->table[line->index])) &&
                ((line->cond == MODBODY_IF_ANY) || ((line->cond == MODBODY_IF_MASTER) == master))) {
                root = line->root;
                break;
            }
        }
    }
    // The root used on a hand or the sheath (the play test's)
    if (limb >= PLAYER_LIMB_LEFT_HAND) {
        gModBodyItem.roots[limb - PLAYER_LIMB_LEFT_HAND] = root;
    }
    // (A root found: a line of the body he's shown as, never MODBODY_LINK)
    if ((root < 0) || !ModForeign_Has(ModBody_Line(gModBody.shown)->piece)) {
        return own;
    }
    {
        // The roots' places in the body's piece, in eighths (every list starts on a Gfx), by MODBODY_ROOT_*
#define MOD_BODY_ROOT(body, root) FOREIGN_##root >> 3,
#define MOD_BODY_LIST(body, table, index, cond, root)
#define MOD_BODY_SHEATH(body, back, sheathed, root)
#define MOD_BODY_FRAME(body, site, rsp, sx, sy, sz, x, y, z)
#define MOD_BODY_VEC(body, site, mode, x, y, z)
#define MOD_BODY_BLADE(body, blade, wear)
        static const u16 sRoots[] = {
#include "mod_body_items.def"
            0, // (Not a root)
        };
#undef MOD_BODY_ROOT
#undef MOD_BODY_LIST
#undef MOD_BODY_SHEATH
#undef MOD_BODY_FRAME
#undef MOD_BODY_VEC
#undef MOD_BODY_BLADE

        gModBodyItem.mapped++;
        return (Gfx*)((MODBODY_SEGMENT << 24) | (sRoots[root] << 3));
    }
}

// The line of the body this Player is drawn as for `site`, or NULL
static const ModBodySiteLine* EnModBodyItems_Site(Player* player, s32 site) {
    s32 body = ModLink_Body(player);
    const ModBodySiteLine* line;

    for (line = sSites; line < sSites + ARRAY_COUNT(sSites); line++) {
        if ((line->body == body) && (line->site == site)) {
            return line;
        }
    }
    return NULL;
}

static void EnModBodyItems_Frame(PlayState* play, Player* player, s32 site, s32 begin) {
    const ModBodySiteLine* line = EnModBodyItems_Site(player, site);
    Mtx* mtx;

    if (line == NULL) {
        return;
    }
    if (begin) {
        Matrix_Push();
        Matrix_Translate(line->a.x, line->a.y, line->a.z, MTXMODE_APPLY);
        Matrix_Scale(line->s.x, line->s.y, line->s.z, MTXMODE_APPLY);
        gModBodyItem.framesNow |= 1 << site;
    }
    if (line->mode == MODBODY_FRAME_RSP) {
        // The game's draw there uses the limb's matrix as the RSP has it: the frame pushed onto both lists, and off
        OPEN_DISPS(play->state.gfxCtx);

        if (begin) {
            mtx = Matrix_Finalize(play->state.gfxCtx);
            gSPMatrix(POLY_OPA_DISP++, mtx, G_MTX_PUSH | G_MTX_LOAD | G_MTX_MODELVIEW);
            gSPMatrix(POLY_XLU_DISP++, mtx, G_MTX_PUSH | G_MTX_LOAD | G_MTX_MODELVIEW);
        } else {
            gSPPopMatrix(POLY_OPA_DISP++, G_MTX_MODELVIEW);
            gSPPopMatrix(POLY_XLU_DISP++, G_MTX_MODELVIEW);
        }

        CLOSE_DISPS(play->state.gfxCtx);
    }
    if (!begin) {
        Matrix_Pop();
    }
}

static Vec3f* EnModBodyItems_Vec(Player* player, s32 site, Vec3f* v) {
    // One place scaled at a time: the game reads each before it asks the next
    static Vec3f sPlace;
    const ModBodySiteLine* line = EnModBodyItems_Site(player, site);

    if (line == NULL) {
        return v;
    }
    if (line->mode != MODBODY_VEC_SCALE) {
        return (Vec3f*)&line->a;
    }
    sPlace.x = v->x * line->a.x;
    sPlace.y = v->y * line->a.x;
    sPlace.z = v->z * line->a.x;
    return &sPlace;
}

static s32 EnModBodyItems_BladeLook(Player* player, s32 blade, s32 look) {
    s32 body = ModLink_Body(player);
    const ModBodyBladeLine* line;
    s32 own;

    // Its whole look only (a line's, never MOD_BLADE_NONE here): a flat blade keeps its flat look, placed on the body
    // (mod_wears.def)
    if (look != ModBlade_Line(blade)->look) {
        return look;
    }
    for (line = sBlades; line < sBlades + ARRAY_COUNT(sBlades); line++) {
        if ((line->body == body) && (line->blade == blade)) {
            look = line->wear;
            // His own sword: the line's first look of three, by the sword that's his (none: nothing in his hand)
            if ((blade == MOD_BLADE_OWN) && (look != MOD_WEAR_NONE)) {
                own = ModBlade_OwnSword();
                look = (own != 0) ? look + own - 1 : MOD_WEAR_NONE;
            }
            break;
        }
    }
    return look;
}

static void EnModBodyItems_DrawLink(PlayState* play, Player* player) {
    s32 i;

    // The last whole draw's map and frames kept for the play test; this draw's gathered afresh
    gModBodyItem.frames = gModBodyItem.framesNow;
    gModBodyItem.framesNow = 0;
    for (i = 0; i < ARRAY_COUNT(gModBodyItem.roots); i++) {
        gModBodyItem.roots[i] = -1;
    }
}

// The body kit's code (ModBody_Become, _DrawBegin and _DrawEnd's), an overlay kit compiled in here alone
#include "kit/mod_body_draw.inc.c"

static const ModBodyItemKit sKit = {
    ModBodyDraw_Become,       ModBodyDraw_Begin,       ModBodyDraw_End, EnModBodyItems_Frame, EnModBodyItems_Vec,
    EnModBodyItems_BladeLook, EnModBodyItems_DrawLink, ModBodyDraw_Own,
};

void EnModBodyItems_Init(Actor* thisx, PlayState* play) {
    // A passive Init: it runs inside Actor_Spawn, even in stopped time and in the middle of another
    // actor's update, and Destroy runs after an Init that kills itself. So Init only sets this instance up: nothing
    // starts here (no cutscene, music, hold, claim or fight) and nothing global is taken but a pointer to itself,
    // which Destroy clears (03abc77: a duplicate killed in Init must never have begun anything; 7d534bc). Here the
    // pointer is its kit's too: one at a time
    if (gModBodyItem.actor != NULL) {
        Actor_Kill(thisx);
        return;
    }
    gModBodyItem.actor = thisx;
    gModBodyItem.kit = &sKit;
    // A scene begun as an OWN body (its kit's code comes in with the scene): its drawing actor too, if there's room
    // for it (drawn as nothing meanwhile; tried again each frame from ModBodyItem_FrameInput, the body ended if it
    // never comes)
    if ((gModBody.shown != MODBODY_LINK) && (ModBody_Line(gModBody.shown)->kind == MODBODY_KIND_OWN) &&
        (gModBody.own == NULL) && (GET_PLAYER(play) != NULL)) {
        ModBodyDraw_SpawnOwn(play, GET_PLAYER(play));
    }
}

void EnModBodyItems_Destroy(Actor* thisx, PlayState* play) {
    s32 i;

    // A pointer to it kept in the code segment (gModX.thing = &this->actor) is cleared here, if it's still this one:
    // one left behind is read after the memory has gone to another actor (353de84: the telekinesis cursor's; 5e1cd8d:
    // a follower a room change had deleted). Its kit's code goes with its overlay: the names answer as for Link again,
    // and the map's readings with them
    if (gModBodyItem.actor == thisx) {
        gModBodyItem.actor = NULL;
        gModBodyItem.kit = NULL;
        for (i = 0; i < ARRAY_COUNT(gModBodyItem.roots); i++) {
            gModBodyItem.roots[i] = -1;
        }
        gModBodyItem.frames = gModBodyItem.framesNow = 0;
    }
}

void EnModBodyItems_Update(Actor* thisx, PlayState* play) {
    // Everything it does runs from here, never from Draw or anywhere else: a time stop freezes
    // an actor by holding its freeze timer, which stops this update, so all of it freezes with it (7d534bc; da47a91:
    // what ran from a draw kept moving). Its kit is asked from Player's draw meanwhile, as it should be: Link's things
    // don't freeze. Gone once he's drawn as his own body to the scene's end
    if (gModBody.shown == MODBODY_LINK) {
        Actor_Kill(thisx);
    }
}
