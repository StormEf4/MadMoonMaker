/*
 * File: z_obj_mod_water.c
 * Overlay: ovl_Obj_Mod_Water
 * Description: Mod - the kit's water that rises and falls: one of the scene's water boxes moved between two levels on
 * a switch flag, its surface drawn
 *
 * Made by tools/kit.py new-actor (--kind prop) from tools/templates/actor.c.in. The rules it starts from are each
 * commented with the commit that paid for them: keep them as the actor grows.
 *
 * Put over one of the scene's water boxes (a scene description's scenekit.Water, its x and z inside it) at its low
 * level, it moves that box's surface (its minPos.y, which the game reads wherever it asks for water: swimming, diving,
 * wading, an enemy's) between its low level and its high one, toward the one its switch flag names, a little each
 * frame, and draws the surface there. The scene's own model draws no surface over that box: this is it. Whatever sets
 * the flag (a switch, the Drowned Bell's toll, an event) moves the water; its level isn't saved, its flag is, so it's
 * at the flag's level again the next time the room's loaded (docs/adding-things.md, "Water that rises and falls").
 */

#include "z_obj_mod_water.h"
#include "mod_boss.h"
#include "mod_actor.h"

// Both culling flags, always: without them an actor outside its culling volume doesn't update at all (not just isn't
// drawn), so it freezes mid-move as soon as the camera turns away (z_actor.c:2734-2741). Every actor of the mod's has
// had both since its first boss (230e826)
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((ObjModWater*)thisx)

#define OBJ_MOD_WATER_SPEED 6.0f // World units a frame its surface moves
#define OBJ_MOD_WATER_TILE 100   // World units one tile of its ripples covers

void ObjModWater_Init(Actor* thisx, PlayState* play);
void ObjModWater_Destroy(Actor* thisx, PlayState* play);
void ObjModWater_Update(Actor* thisx, PlayState* play);
void ObjModWater_Draw(Actor* thisx, PlayState* play);

void ObjModWater_Still(ObjModWater* this, PlayState* play);
void ObjModWater_Moving(ObjModWater* this, PlayState* play);

// Its ripples (tools/gen_mod_water_texture.py): an I8 texture in this overlay
#include "mod_water_tex.inc.c"

// Its object is GAMEPLAY_KEEP, which is always loaded, and its model is its own (a generator's .inc.c in this
// overlay): an actor whose object isn't loaded in the scene is killed every frame (z_actor.c:2645-2646), so every
// actor of the mod's is GAMEPLAY_KEEP (230e826), but one whose model is an object of the mod's own
ActorProfile Obj_Mod_Water_Profile = {
    /**/ ACTOR_OBJ_MOD_WATER,
    /**/ ACTORCAT_PROP,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(ObjModWater),
    /**/ ObjModWater_Init,
    /**/ ObjModWater_Destroy,
    /**/ ObjModWater_Update,
    /**/ ObjModWater_Draw,
};

/**
 * Where its flag says it should be
 */
static f32 ObjModWater_Target(ObjModWater* this, PlayState* play) {
    s32 on = Flags_GetSwitch(play, OBJ_MOD_WATER_GET_SWITCH_FLAG(&this->actor));

    if (this->actor.params & OBJ_MOD_WATER_LOW_ON_FLAG) {
        on = !on;
    }
    return on ? this->high : this->low;
}

/**
 * The scene's water box over (x, z) of its own, the first the scene lists (as the game finds water there: the first
 * box of the list whose x and z it's inside, z_bgcheck.c BgCheck_GetWaterSurface)
 */
static WaterBox* ObjModWater_FindBox(PlayState* play, f32 x, f32 z) {
    CollisionHeader* col = play->colCtx.colHeader;
    s32 i;

    if ((col == NULL) || (col->waterBoxes == NULL)) {
        return NULL;
    }
    for (i = 0; i < col->numWaterBoxes; i++) {
        WaterBox* box = &col->waterBoxes[i];

        if ((x >= box->minPos.x) && (x <= box->minPos.x + box->xLength) && (z >= box->minPos.z) &&
            (z <= box->minPos.z + box->zLength)) {
            return box;
        }
    }
    return NULL;
}

void ObjModWater_Init(Actor* thisx, PlayState* play) {
    ObjModWater* this = THIS;

    // A passive Init: it runs inside Actor_Spawn, even in stopped time and in the middle of another
    // actor's update, and Destroy runs after an Init that kills itself. So Init only sets this instance up: nothing
    // starts here (no cutscene, music, hold, claim or fight) and nothing global is taken but a pointer to itself,
    // which Destroy clears (03abc77: a duplicate killed in Init must never have begun anything; 7d534bc)
    this->box = ObjModWater_FindBox(play, this->actor.world.pos.x, this->actor.world.pos.z);
    if (this->box == NULL) {
        // Nothing to move: put over no water box of the scene's
        Actor_Kill(&this->actor);
        return;
    }
    this->low = this->actor.home.pos.y;
    this->high = this->low + OBJ_MOD_WATER_GET_RISE(&this->actor);
    // At its flag's level from the first frame (the room loaded again after the water moved: no rise to watch again)
    this->level = ObjModWater_Target(this, play);
    this->box->minPos.y = this->level;
    this->flagSet = Flags_GetSwitch(play, OBJ_MOD_WATER_GET_SWITCH_FLAG(&this->actor)) ? true : false;
    this->actionFunc = ObjModWater_Still;
}

void ObjModWater_Destroy(Actor* thisx, PlayState* play) {
    // Nothing it started outlives it: its box is the scene's, reloaded with the scene (at the level the scene's file
    // gives it, which the next Init puts right)
}

/**
 * At its level, until its flag names the other
 */
void ObjModWater_Still(ObjModWater* this, PlayState* play) {
    this->stateTimer++;
    if (ObjModWater_Target(this, play) != this->level) {
        this->stateTimer = 0;
        this->actionFunc = ObjModWater_Moving;
    }
}

/**
 * Rising or falling to the level its flag names (turned back at once if the flag's turned over again), the water's
 * rush heard where it stands
 */
void ObjModWater_Moving(ObjModWater* this, PlayState* play) {
    this->stateTimer++;
    if (Math_StepToF(&this->level, ObjModWater_Target(this, play), OBJ_MOD_WATER_SPEED)) {
        // Its settling, once: the loop's own frames below are each asked (- SFX_FLAG), so nothing of it plays on
        Actor_PlaySfx_Flagged(&this->actor, NA_SE_EV_WATER_WALL_BIG_SILENT - SFX_FLAG);
        this->stateTimer = 0;
        this->actionFunc = ObjModWater_Still;
    } else {
        Actor_PlaySfx_Flagged(&this->actor, NA_SE_EV_WATER_LEVEL_DOWN - SFX_FLAG);
    }
    this->box->minPos.y = this->level;
}

void ObjModWater_Update(Actor* thisx, PlayState* play) {
    ObjModWater* this = THIS;

    // Everything it does runs from here, never from Draw or anywhere else: a time stop freezes
    // an actor by holding its freeze timer, which stops this update, so all of it freezes with it (7d534bc; da47a91:
    // what ran from a draw kept moving)
    this->timer++;
    // Its flag turned over if it was asked to (OBJ_MOD_WATER_TURN), here and not by the asker
    if (this->turnTo == OBJ_MOD_WATER_TURN_SET) {
        Flags_SetSwitch(play, OBJ_MOD_WATER_GET_SWITCH_FLAG(&this->actor));
    } else if (this->turnTo == OBJ_MOD_WATER_TURN_CLEAR) {
        Flags_UnsetSwitch(play, OBJ_MOD_WATER_GET_SWITCH_FLAG(&this->actor));
    }
    this->turnTo = 0;
    this->flagSet = Flags_GetSwitch(play, OBJ_MOD_WATER_GET_SWITCH_FLAG(&this->actor)) ? true : false;
    this->actionFunc(this, play);
    this->actor.world.pos.y = this->level;
}

/**
 * Its surface over its box, at its level: its ripples tiled every OBJ_MOD_WATER_TILE units and scrolling, see-through,
 * seen from above and below (Link under it)
 */
void ObjModWater_Draw(Actor* thisx, PlayState* play) {
    ObjModWater* this = THIS;
    WaterBox* box = this->box;
    Vtx* vtx;
    s16 halfX = box->xLength / 2;
    s16 halfZ = box->zLength / 2;
    // Texels in 10.5 fixed point: 32 a tile
    s16 s = (box->xLength * 32 / OBJ_MOD_WATER_TILE) << 5;
    s16 t = (box->zLength * 32 / OBJ_MOD_WATER_TILE) << 5;
    s32 i;

    // Only drawing here: nothing that moves, counts or changes state (da47a91)
    vtx = GRAPH_ALLOC(play->state.gfxCtx, 4 * sizeof(Vtx));
    for (i = 0; i < 4; i++) {
        Vtx* v = &vtx[i];

        v->v.ob[0] = ((i == 0) || (i == 3)) ? -halfX : halfX;
        v->v.ob[1] = 0;
        v->v.ob[2] = (i < 2) ? -halfZ : halfZ;
        v->v.flag = 0;
        v->v.tc[0] = ((i == 0) || (i == 3)) ? 0 : s;
        v->v.tc[1] = (i < 2) ? 0 : t;
        v->v.cn[0] = v->v.cn[1] = v->v.cn[2] = 210;
        v->v.cn[3] = 255;
    }

    OPEN_DISPS(play->state.gfxCtx);

    Matrix_Translate(box->minPos.x + halfX, this->level, box->minPos.z + halfZ, MTXMODE_NEW);
    MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
    gDPPipeSync(POLY_XLU_DISP++);
    gSPTexture(POLY_XLU_DISP++, 0xFFFF, 0xFFFF, 0, G_TX_RENDERTILE, G_ON);
    gDPSetCycleType(POLY_XLU_DISP++, G_CYC_2CYCLE);
    gDPSetRenderMode(POLY_XLU_DISP++, G_RM_FOG_SHADE_A, G_RM_AA_ZB_XLU_SURF2);
    gDPSetCombineLERP(POLY_XLU_DISP++, TEXEL0, 0, PRIMITIVE, 0, 0, 0, 0, PRIMITIVE, COMBINED, 0, SHADE, 0, 0, 0, 0,
                      COMBINED);
    gSPLoadGeometryMode(POLY_XLU_DISP++, G_ZBUFFER | G_SHADE | G_FOG | G_SHADING_SMOOTH);
    gDPLoadTextureBlock(POLY_XLU_DISP++, sModWaterTex, G_IM_FMT_I, G_IM_SIZ_8b, 32, 32, 0,
                        G_TX_NOMIRROR | G_TX_WRAP, G_TX_NOMIRROR | G_TX_WRAP, 5, 5, G_TX_NOLOD, G_TX_NOLOD);
    gSPDisplayList(POLY_XLU_DISP++, Gfx_TexScroll(play->state.gfxCtx, this->timer, this->timer / 2, 32, 32));
    gDPSetPrimColor(POLY_XLU_DISP++, 0, 0, 36, 92, 112, 160);
    gSPVertex(POLY_XLU_DISP++, vtx, 4, 0);
    gSP2Triangles(POLY_XLU_DISP++, 0, 2, 1, 0, 0, 3, 2, 0);

    CLOSE_DISPS(play->state.gfxCtx);
}
