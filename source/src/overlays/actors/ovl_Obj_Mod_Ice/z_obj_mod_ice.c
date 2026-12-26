/*
 * File: z_obj_mod_ice.c
 * Overlay: ovl_Obj_Mod_Ice
 * Description: Mod - the kit's ice: a wall of it, a block round something frozen inside, or a frozen fall, melted by
 * fire (a Fire Arrow's blow) and gone, its switch flag set
 *
 * Made by tools/kit.py new-actor (--kind solid) from tools/templates/solid.c.in: a solid piece with a behaviour of its
 * own (docs/adding-things.md, "A solid piece"; "Ice that melts"), on the kit's helpers (mod_solid.h). Its models and
 * collision are its shapes, ObjModIce, ObjModIceEncase and ObjModIceFalls, in tools/gen_solid_pieces.py (written to
 * z_obj_mod_ice_piece.inc.c), drawn see-through. Each rule it keeps is commented with the commit that paid for it:
 * keep them as it grows.
 *
 * What melts it is anything with a Fire Arrow's blow (DMG_FIRE_ARROW): a Fire Arrow, or a flame of the mod's that
 * strikes as one. Struck, it melts away over OBJ_MOD_ICE_MELT frames, steaming and sinking, then sets its flag
 * (what that opens is whatever answers the flag: a portcullis, a gate, the kit's water rising), lets go of what was
 * frozen in it and is gone. The block (OBJ_MOD_ICE_ENCASE) takes whatever stands inside it as it's first solid (a person,
 * an enemy, a torch, a push block: the nearest) with the kit's hold (ModActor_Take, MOD_ACTOR_HOLD_ICE), so it's held
 * still, its update stopped, until the ice is gone: a frozen torch takes no flame until it's thawed.
 */

#include "z_obj_mod_ice.h"
#include "mod_solid.h"
#include "mod_actor.h"
#include "mod_boss.h"
#include "kit/mod_fx.inc.c"

// Both culling flags, always: an actor outside its culling volume doesn't update at all, so a platform would stop
// with Link on it when the camera turns away (z_actor.c:2734-2741; 230e826). A solid that asks for Tatl's line
// (ModTatl_Say) or waits on a text box adds ACTOR_FLAG_FREEZE_EXCEPTION: ACTORCAT_BG is frozen while Link talks
// (sCategoryFreezeMasks), so it never sees the line up and asks again once she's done, for ever (Obj_Tot_Barrier,
// Obj_Mystery_Block). A time stop still freezes it (its freeze timer)
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((ObjModIce*)thisx)

void ObjModIce_Init(Actor* thisx, PlayState* play);
void ObjModIce_Destroy(Actor* thisx, PlayState* play);
void ObjModIce_Update(Actor* thisx, PlayState* play);
void ObjModIce_Draw(Actor* thisx, PlayState* play);

// Its models and collision (sSolidObjModIce*DL, sSolidObjModIce*Col), the material every piece draws after
// (sSolidSetupDL: see-through, its alpha the environment colour's) and the camera list its collision names:
// generated, never edited here
#include "z_obj_mod_ice_piece.inc.c"

// ACTORCAT_BG: solid actors update before Player, so Link stands on where it is this frame, and the game moves its
// collision once they all have (DynaPoly_UpdateContext, z_actor.c). Its object is GAMEPLAY_KEEP, always loaded
// (230e826): its model and collision are in this overlay
ActorProfile Obj_Mod_Ice_Profile = {
    /**/ ACTOR_OBJ_MOD_ICE,
    /**/ ACTORCAT_BG,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(ObjModIce),
    /**/ ObjModIce_Init,
    /**/ ObjModIce_Destroy,
    /**/ ObjModIce_Update,
    /**/ ObjModIce_Draw,
};

#define OBJ_MOD_ICE_ALPHA 168   // How see-through it is whole (its environment colour's alpha)
#define OBJ_MOD_ICE_SUNK 0.15f  // How tall it's drawn as it's melted away (of its height: it sinks as it goes)

// Each ice's look, collision, and the cylinder fire strikes (its radius and height: round its middle, a little past
// its faces, so the fire's heat reaches it before the flame)
static Gfx* sIceDLs[OBJ_MOD_ICE_KINDS] = { sSolidObjModIceDL, sSolidObjModIceEncaseDL, sSolidObjModIceFallsDL };
static CollisionHeader* sIceCols[OBJ_MOD_ICE_KINDS] = { &sSolidObjModIceCol, &sSolidObjModIceEncaseCol,
                                                        &sSolidObjModIceFallsCol };
static s16 sIceCylinders[OBJ_MOD_ICE_KINDS][2] = { { 130, 220 }, { 64, 160 }, { 96, 860 } };
// How far round its middle (x, along it; z, through it) and up something stands in it to be frozen in it (ENCASE)
#define OBJ_MOD_ICE_INSIDE_X 50.0f
#define OBJ_MOD_ICE_INSIDE_Z 50.0f
#define OBJ_MOD_ICE_INSIDE_Y 160.0f

// Struck only by a Fire Arrow's blow: a sword, a nut, the hookshot go through its cylinder as if it weren't there
// (the ice's own collision stops them)
static ColliderCylinderInit sCylinderInit = {
    {
        COL_MATERIAL_NONE,
        AT_NONE,
        AC_ON | AC_TYPE_PLAYER,
        OC1_NONE,
        OC2_NONE,
        COLSHAPE_CYLINDER,
    },
    {
        ELEM_MATERIAL_UNK0,
        { 0x00000000, 0x00, 0x00 },
        { DMG_FIRE_ARROW, 0x00, 0x00 },
        ATELEM_NONE | ATELEM_SFX_NONE,
        ACELEM_ON,
        OCELEM_NONE,
    },
    { 64, 160, 0, { 0, 0, 0 } },
};

void ObjModIce_Init(Actor* thisx, PlayState* play) {
    ObjModIce* this = THIS;

    // A passive Init: it runs inside Actor_Spawn, in stopped time too, and before the room's own actors when a place
    // line put it in, so its collision isn't put on here (Update asks the kit, counting theirs: ModSolid_Attach), and
    // nothing is taken here (what's frozen in it may not be spawned yet). Its scale is its model's and its
    // collision's (MODSOLID_SCALE: the game scales a solid actor's collision with it)
    Actor_SetScale(&this->dyna.actor, MODSOLID_SCALE);
    DynaPolyActor_Init(&this->dyna, 0);
    this->kind = OBJ_MOD_ICE_GET_KIND(&this->dyna.actor);
    if (this->kind >= OBJ_MOD_ICE_KINDS) {
        this->kind = OBJ_MOD_ICE_WALL;
    }
    this->flag.kind = MOD_FLAG_SWITCH;
    this->flag.id = OBJ_MOD_ICE_GET_SWITCH_FLAG(&this->dyna.actor);
    Collider_InitAndSetCylinder(play, &this->collider, &this->dyna.actor, &sCylinderInit);
    this->collider.dim.radius = sIceCylinders[this->kind][0];
    this->collider.dim.height = sIceCylinders[this->kind][1];
    // Melted already (its flag kept for the cycle): gone from the start
    if ((this->flag.id != OBJ_MOD_ICE_NO_FLAG) && ModFlag_Get(play, &this->flag)) {
        Actor_Kill(&this->dyna.actor);
    }
}

void ObjModIce_Destroy(Actor* thisx, PlayState* play) {
    ObjModIce* this = THIS;

    // Its collision off as it goes (a room change, killed because it didn't fit, melted): nothing if it was never on.
    // What was frozen in it let go, if it's still the ice's (only its own: never every ice's, ModActor_ReleaseAll)
    ModSolid_Detach(&this->dyna, play);
    Collider_DestroyCylinder(play, &this->collider);
    if ((this->held != NULL) && ModActor_Held(play, this->held, MOD_ACTOR_HOLD_ICE)) {
        ModActor_Release(play, this->held);
    }
    this->held = NULL;
}

/**
 * Whatever stands inside the block as it's first solid (the nearest to its middle, of any actor list but Link's and
 * his items': a person, an enemy, a torch, a push block; never another ice), taken with the kit's hold
 */
static void ObjModIce_Freeze(ObjModIce* this, PlayState* play) {
    Actor* best = NULL;
    f32 bestDist = 0.0f;
    s32 c;

    for (c = 0; c < ACTORCAT_MAX; c++) {
        Actor* actor;

        if ((c == ACTORCAT_PLAYER) || (c == ACTORCAT_ITEMACTION)) {
            continue;
        }
        for (actor = play->actorCtx.actorLists[c].first; actor != NULL; actor = actor->next) {
            Vec3f local;
            f32 dist;

            if ((actor == &this->dyna.actor) || (actor->id == ACTOR_OBJ_MOD_ICE) || (actor->update == NULL)) {
                continue;
            }
            Actor_WorldToActorCoords(&this->dyna.actor, &local, &actor->world.pos);
            if ((fabsf(local.x) > OBJ_MOD_ICE_INSIDE_X) || (fabsf(local.z) > OBJ_MOD_ICE_INSIDE_Z) ||
                (local.y < -10.0f) || (local.y > OBJ_MOD_ICE_INSIDE_Y)) {
                continue;
            }
            dist = SQ(local.x) + SQ(local.z);
            if ((best == NULL) || (dist < bestDist)) {
                best = actor;
                bestDist = dist;
            }
        }
    }
    if ((best != NULL) && ModActor_Take(play, best, MOD_ACTOR_HOLD_ICE, 0)) {
        this->held = best;
    }
}

/**
 * Melting: steam off it as it sinks and clears; once it's gone, its flag set, what was frozen in it let go, and it's
 * killed (Destroy takes its collision off)
 */
static void ObjModIce_Melt(ObjModIce* this, PlayState* play) {
    static Color_RGBA8 sSteamPrim = { 236, 246, 252, 255 };
    static Color_RGBA8 sSteamEnv = { 170, 200, 220, 255 };
    s16 height = this->collider.dim.height;

    if (this->melt == 1) {
        Actor_PlaySfx(&this->dyna.actor, NA_SE_EV_ICE_MELT);
    }
    if ((this->melt % 2) == 0) {
        Vec3f pos;

        pos.x = this->dyna.actor.world.pos.x + Rand_CenteredFloat(this->collider.dim.radius);
        pos.y = this->dyna.actor.world.pos.y +
                Rand_ZeroFloat(height * (1.0f - (f32)this->melt / OBJ_MOD_ICE_MELT) + 10.0f);
        pos.z = this->dyna.actor.world.pos.z + Rand_CenteredFloat(this->collider.dim.radius);
        ModFx_Steam(play, &pos, 1.0f, 3.0f, &sSteamPrim, &sSteamEnv, 120, 24);
    }
    if (this->melt >= OBJ_MOD_ICE_MELT) {
        if (this->flag.id != OBJ_MOD_ICE_NO_FLAG) {
            ModFlag_Set(play, &this->flag);
        }
        if ((this->held != NULL) && ModActor_Held(play, this->held, MOD_ACTOR_HOLD_ICE)) {
            ModActor_Release(play, this->held);
        }
        this->held = NULL;
        Actor_Kill(&this->dyna.actor);
        return;
    }
    this->melt++;
}

void ObjModIce_Update(Actor* thisx, PlayState* play) {
    ObjModIce* this = THIS;

    // Everything it does runs from here, so a time stop freezes it (7d534bc; da47a91): it stops melting with time
    this->timer++;
    // Its collision on, if the scene's solid budget has room for it (ModSolid_Fits): otherwise it goes, rather than
    // the game stopping when the room's own solid actors come in ("MoveBG OSUGI"). It waits while two rooms are up
    if (!ModSolid_IsAttached(&this->dyna)) {
        s32 attach = ModSolid_Attach(&this->dyna, play, sIceCols[this->kind]);

        if (attach == MODSOLID_REFUSED) {
            Actor_Kill(&this->dyna.actor);
            return;
        }
        if (attach == MODSOLID_WAIT) {
            return;
        }
    }
    // What's frozen in it: found once, as it's first solid (every actor of the room is spawned by then), then held
    // still each frame it's the ice's (ModActor_Held: gone, or let go by the kit, it's forgotten)
    if (!this->looked) {
        this->looked = true;
        if (this->kind == OBJ_MOD_ICE_ENCASE) {
            ObjModIce_Freeze(this, play);
        }
    }
    if ((this->held != NULL) && !ModActor_Held(play, this->held, MOD_ACTOR_HOLD_ICE)) {
        this->held = NULL;
    }
    if (this->melt > 0) {
        ObjModIce_Melt(this, play);
        return;
    }
    // Struck by fire: it starts to melt (only a Fire Arrow's blow gets through its cylinder)
    if (this->collider.base.acFlags & AC_HIT) {
        this->collider.base.acFlags &= ~AC_HIT;
        this->melt = 1;
        ObjModIce_Melt(this, play);
        return;
    }
    Collider_UpdateCylinder(&this->dyna.actor, &this->collider);
    CollisionCheck_SetAC(play, &play->colChkCtx, &this->collider.base);
}

void ObjModIce_Draw(Actor* thisx, PlayState* play) {
    ObjModIce* this = THIS;
    f32 left;

    // Drawn only once it's solid: never something Link sees but walks through. Only drawing here: nothing that moves,
    // counts or changes state (da47a91). The game has set the matrix from its place, rotation and scale, as its
    // collision is laid; melting, it's drawn sinking into the floor and clearing
    if (!ModSolid_IsAttached(&this->dyna)) {
        return;
    }
    left = 1.0f - (f32)this->melt / OBJ_MOD_ICE_MELT;
    OPEN_DISPS(play->state.gfxCtx);
    Gfx_SetupDL25_Xlu(play->state.gfxCtx);
    gSPDisplayList(POLY_XLU_DISP++, sSolidSetupDL);
    gDPSetEnvColor(POLY_XLU_DISP++, 0, 0, 0, (u8)(OBJ_MOD_ICE_ALPHA * left));
    if (this->melt > 0) {
        Matrix_Scale(1.0f, OBJ_MOD_ICE_SUNK + (1.0f - OBJ_MOD_ICE_SUNK) * left, 1.0f, MTXMODE_APPLY);
    }
    MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_XLU_DISP++, sIceDLs[this->kind]);
    CLOSE_DISPS(play->state.gfxCtx);
}
