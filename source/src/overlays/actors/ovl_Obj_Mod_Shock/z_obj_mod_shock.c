/*
 * File: z_obj_mod_shock.c
 * Overlay: ovl_Obj_Mod_Shock
 * Description: Mod - the kit's things a shock wakes: a dead coil, an iron post that passes a burst on, a gear lift
 *
 * Made by tools/kit.py new-actor (--kind solid) from tools/templates/actor.c.in. A solid actor of the kit's
 * (docs/adding-things.md, "Things a shock wakes"): its collision is put on through ModSolid_Attach, and a shock
 * (mod_shock.h: the Soulstring's spirit's jolts and bursts, the Zora's barrier) is taken on its cylinder, its strength
 * read with MOD_SHOCK_OF. Its kind and numbers are its params (z_obj_mod_shock.h): a coil sets its flag for good
 * (with another flag set, if it needs one); a row of posts passes a burst from one to the next, the last setting the
 * flag; a lift rises and sinks on its engine, carrying what stands on it, its flag set while it's up.
 * tools/scenes/mod_depths_ruins.py places them (the Sanctum's trial hall). Its models are tools/gen_solid_pieces.py's.
 */

#include "z_obj_mod_shock.h"
#include "mod_solid.h"
#include "mod_actor.h"
#include "mod_boss.h"
#include "mod_shock.h"
#define MODFX_SPARKLE
#include "kit/mod_fx.inc.c"

// Both culling flags, always: an actor outside its culling volume doesn't update at all, so a platform would stop
// with Link on it when the camera turns away (z_actor.c:2734-2741; 230e826)
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((ObjModShock*)thisx)

void ObjModShock_Init(Actor* thisx, PlayState* play);
void ObjModShock_Destroy(Actor* thisx, PlayState* play);
void ObjModShock_Update(Actor* thisx, PlayState* play);
void ObjModShock_Draw(Actor* thisx, PlayState* play);

// Its models and collision (sSolidObjModShock*DL, sSolidObjModShock*Col), the material every piece draws after
// (sSolidSetupDL) and the camera list its collision names: generated, never edited here
#include "z_obj_mod_shock_piece.inc.c"

// ACTORCAT_BG: solid actors update before Player, so Link stands on where it is this frame (DynaPoly_UpdateContext,
// z_actor.c). Its object is GAMEPLAY_KEEP, always loaded (230e826): its models and collision are in this overlay
ActorProfile Obj_Mod_Shock_Profile = {
    /**/ ACTOR_OBJ_MOD_SHOCK,
    /**/ ACTORCAT_BG,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(ObjModShock),
    /**/ ObjModShock_Init,
    /**/ ObjModShock_Destroy,
    /**/ ObjModShock_Update,
    /**/ ObjModShock_Draw,
};

#define OBJ_MOD_SHOCK_PASS 10        // Frames a post holds a burst before it runs on to the next
#define OBJ_MOD_SHOCK_LIFT_SPEED 3.0f // How fast a lift rises and sinks

static Gfx* sShockDLs[OBJ_MOD_SHOCK_KINDS] = { sSolidObjModShockCoilDL, sSolidObjModShockPostDL,
                                               sSolidObjModShockLiftDL };
static CollisionHeader* sShockCols[OBJ_MOD_SHOCK_KINDS] = { &sSolidObjModShockCoilCol, &sSolidObjModShockPostCol,
                                                            &sSolidObjModShockLiftCol };
// What a shock strikes, round each (its radius, height and how far its bottom is off its place): a coil's knob, a
// post's whole height, a lift's engine under its deck
static s16 sShockCylinders[OBJ_MOD_SHOCK_KINDS][3] = { { 40, 70, 120 }, { 30, 250, 0 }, { 90, 70, -60 } };

// Its sparks: pale blue-white
static ModFxSparkle sSparks = { { 230, 246, 255, 255 }, { 90, 160, 255, 0 }, 1400, 10 };

// Struck only by a shock (mod_shock.h): a sword, an arrow, the hookshot hit its collision instead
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
        { MOD_SHOCK_DMG, 0x00, 0x00 },
        ATELEM_NONE | ATELEM_SFX_NONE,
        ACELEM_ON,
        OCELEM_NONE,
    },
    { 40, 70, 0, { 0, 0, 0 } },
};

void ObjModShock_Init(Actor* thisx, PlayState* play) {
    ObjModShock* this = THIS;

    // A passive Init: it runs inside Actor_Spawn, in stopped time too; its collision is put on from Update
    // (ModSolid_Attach). Its scale is its model's and its collision's (MODSOLID_SCALE)
    Actor_SetScale(&this->dyna.actor, MODSOLID_SCALE);
    DynaPolyActor_Init(&this->dyna, 0);
    this->kind = OBJ_MOD_SHOCK_GET_KIND(&this->dyna.actor);
    if (this->kind >= OBJ_MOD_SHOCK_KINDS) {
        this->kind = OBJ_MOD_SHOCK_COIL;
    }
    this->more = OBJ_MOD_SHOCK_GET_MORE(&this->dyna.actor);
    this->flag.kind = MOD_FLAG_SWITCH;
    this->flag.id = OBJ_MOD_SHOCK_GET_SWITCH_FLAG(&this->dyna.actor);
    Collider_InitAndSetCylinder(play, &this->collider, &this->dyna.actor, &sCylinderInit);
    this->collider.dim.radius = sShockCylinders[this->kind][0];
    this->collider.dim.height = sShockCylinders[this->kind][1];
    this->collider.dim.yShift = sShockCylinders[this->kind][2];
    if (this->kind == OBJ_MOD_SHOCK_LIFT) {
        // Up already (its flag kept for the cycle): it starts up
        this->rise = this->more * 10.0f;
        if (ModFlag_Get(play, &this->flag)) {
            this->up = true;
            this->at = this->rise;
            this->dyna.actor.world.pos.y = this->dyna.actor.home.pos.y + this->at;
        }
    } else if ((this->kind == OBJ_MOD_SHOCK_COIL) && ModFlag_Get(play, &this->flag)) {
        this->on = true;
    }
}

void ObjModShock_Destroy(Actor* thisx, PlayState* play) {
    ObjModShock* this = THIS;

    ModSolid_Detach(&this->dyna, play);
    Collider_DestroyCylinder(play, &this->collider);
}

/**
 * The next post along this one's row (its flag, its place plus one), or NULL: this one is the last
 */
static ObjModShock* ObjModShock_NextPost(ObjModShock* this, PlayState* play) {
    Actor* actor;

    for (actor = play->actorCtx.actorLists[ACTORCAT_BG].first; actor != NULL; actor = actor->next) {
        ObjModShock* other = (ObjModShock*)actor;

        if ((actor->id == ACTOR_OBJ_MOD_SHOCK) && (actor->update != NULL) && (other->kind == OBJ_MOD_SHOCK_POST) &&
            (other->flag.id == this->flag.id) && (other->more == this->more + 1)) {
            return other;
        }
    }
    return NULL;
}

/**
 * The top of it, where its sparks fly from
 */
static void ObjModShock_Top(ObjModShock* this, Vec3f* top) {
    *top = this->dyna.actor.world.pos;
    top->y += (this->kind == OBJ_MOD_SHOCK_POST) ? 240.0f : ((this->kind == OBJ_MOD_SHOCK_COIL) ? 165.0f : 0.0f);
}

/**
 * Struck by a shock of strength `shock` (MOD_SHOCK_JOLT or _BURST)
 */
static void ObjModShock_Struck(ObjModShock* this, PlayState* play, s32 shock) {
    ModFlag needs;
    Vec3f top;

    ObjModShock_Top(this, &top);
    ModFx_Burst(play, &top, 6, 5.0f, &sSparks);
    switch (this->kind) {
        case OBJ_MOD_SHOCK_COIL:
            if (this->on) {
                break;
            }
            needs.kind = MOD_FLAG_SWITCH;
            needs.id = this->more;
            if ((this->more != OBJ_MOD_SHOCK_NO_FLAG) && !ModFlag_Get(play, &needs)) {
                // What it needs isn't held: it sparks and dies again
                SoundSource_PlaySfxAtFixedWorldPos(play, &this->dyna.actor.world.pos, 10, NA_SE_EN_BIRI_SPARK);
                break;
            }
            this->on = true;
            this->live = 30;
            ModFlag_Set(play, &this->flag);
            Actor_PlaySfx(&this->dyna.actor, NA_SE_EV_ELECTRIC_EXPLOSION);
            Audio_PlaySfx(NA_SE_SY_CORRECT_CHIME);
            break;

        case OBJ_MOD_SHOCK_POST:
            // Iron takes a burst on; a jolt only sparks on it
            if (shock == MOD_SHOCK_BURST) {
                this->charged = true;
            }
            SoundSource_PlaySfxAtFixedWorldPos(play, &this->dyna.actor.world.pos, 10, NA_SE_EN_BIRI_SPARK);
            break;

        case OBJ_MOD_SHOCK_LIFT:
            this->up = !this->up;
            this->on = true;
            Actor_PlaySfx(&this->dyna.actor, NA_SE_EV_ELECTRIC_EXPLOSION);
            break;
    }
}

/**
 * A post holding a burst: sparks on it, then the burst runs to the next post along the row (sparks all the way), or
 * from the last sets the row's flag
 */
static void ObjModShock_Pass(ObjModShock* this, PlayState* play) {
    Vec3f top;

    ObjModShock_Top(this, &top);
    if ((this->live % 2) == 0) {
        ModFx_Sparkle(play, &top, 30.0f, &sSparks);
    }
    if (--this->live > 0) {
        return;
    }
    {
        ObjModShock* next = ObjModShock_NextPost(this, play);

        if (next == NULL) {
            if (!ModFlag_Get(play, &this->flag)) {
                ModFlag_Set(play, &this->flag);
                Audio_PlaySfx(NA_SE_SY_CORRECT_CHIME);
            }
            Actor_PlaySfx(&this->dyna.actor, NA_SE_EV_ELECTRIC_EXPLOSION);
            return;
        }
        {
            Vec3f to;
            Vec3f at;
            s32 i;

            ObjModShock_Top(next, &to);
            for (i = 1; i < 6; i++) {
                f32 t = i / 6.0f;

                at.x = top.x + (to.x - top.x) * t;
                at.y = top.y + (to.y - top.y) * t + 10.0f * Math_SinS((s16)(t * 0x8000));
                at.z = top.z + (to.z - top.z) * t;
                ModFx_Burst(play, &at, 2, 3.0f, &sSparks);
            }
            next->charged = true;
            SoundSource_PlaySfxAtFixedWorldPos(play, &next->dyna.actor.world.pos, 10, NA_SE_EN_BIRI_SPARK);
        }
    }
}

/**
 * A lift whose engine runs: up or down at its speed, stopping at its top (its flag set) or its bottom (cleared)
 */
static void ObjModShock_Lift(ObjModShock* this, PlayState* play) {
    f32 to = this->up ? this->rise : 0.0f;

    if (Math_StepToF(&this->at, to, OBJ_MOD_SHOCK_LIFT_SPEED)) {
        this->on = false;
        ModFlag_Put(play, &this->flag, this->up);
        Actor_PlaySfx(&this->dyna.actor, NA_SE_EV_BLOCK_BOUND);
    } else {
        Actor_PlaySfx(&this->dyna.actor, NA_SE_EV_ELEVATOR_MOVE - SFX_FLAG);
    }
    this->dyna.actor.world.pos.y = this->dyna.actor.home.pos.y + this->at;
}

void ObjModShock_Update(Actor* thisx, PlayState* play) {
    ObjModShock* this = THIS;

    // Everything it does runs from here, so a time stop freezes it (7d534bc; da47a91)
    this->timer++;
    // Its collision on, if the scene's solid budget has room for it (ModSolid_Fits): otherwise it goes, rather than
    // the game stopping when the room's own solid actors come in. It waits while two rooms are up
    if (!ModSolid_IsAttached(&this->dyna)) {
        s32 attach = ModSolid_Attach(&this->dyna, play, sShockCols[this->kind]);

        if (attach == MODSOLID_REFUSED) {
            Actor_Kill(&this->dyna.actor);
            return;
        }
        if (attach == MODSOLID_WAIT) {
            return;
        }
    }
    if (this->collider.base.acFlags & AC_HIT) {
        s32 shock = MOD_SHOCK_OF(&this->collider.elem);

        this->collider.base.acFlags &= ~AC_HIT;
        if (shock != 0) {
            ObjModShock_Struck(this, play, shock);
        }
    }
    if (this->charged) {
        this->charged = false;
        if (this->live <= 0) {
            this->live = OBJ_MOD_SHOCK_PASS;
        }
    }
    if ((this->kind == OBJ_MOD_SHOCK_POST) && (this->live > 0)) {
        ObjModShock_Pass(this, play);
    } else if (this->kind == OBJ_MOD_SHOCK_LIFT) {
        if (this->on) {
            ObjModShock_Lift(this, play);
        }
    } else if (this->on && ((this->timer % 10) == 0)) {
        // A woken coil hums with sparks round its knob
        Vec3f top;

        ObjModShock_Top(this, &top);
        ModFx_Sparkle(play, &top, 24.0f, &sSparks);
    }
    Collider_UpdateCylinder(&this->dyna.actor, &this->collider);
    CollisionCheck_SetAC(play, &play->colChkCtx, &this->collider.base);
}

void ObjModShock_Draw(Actor* thisx, PlayState* play) {
    ObjModShock* this = THIS;

    // Drawn only once it's solid: never something Link sees but walks through. Only drawing here (da47a91)
    if (!ModSolid_IsAttached(&this->dyna)) {
        return;
    }
    OPEN_DISPS(play->state.gfxCtx);
    Gfx_SetupDL25_Opa(play->state.gfxCtx);
    gSPDisplayList(POLY_OPA_DISP++, sSolidSetupDL);
    MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_OPA_DISP++, sShockDLs[this->kind]);
    CLOSE_DISPS(play->state.gfxCtx);
}
