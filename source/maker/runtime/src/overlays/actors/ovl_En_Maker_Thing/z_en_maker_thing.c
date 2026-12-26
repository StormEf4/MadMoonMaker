/*
 * File: z_en_maker_thing.c
 * Overlay: ovl_En_Maker_Thing
 * Description: Mod - the Zelda maker's general thing: everything it is and does is its record in the maker's pool
 * (src/mod_maker.h, MOD_MAKER_TABLE_THINGS), written by makerkit from a project, so a new thing needs no compiler. Its
 * params are its record's index. Its shape is a diamond, or any of the game's models (src/mod_maker_model.h), which may
 * be solid (a cylinder Link's kept off, or its whole box, stood on and riding with it) and may be struck and broken.
 * A flag may move it (a gate that rises as a switch is pressed, a bridge, a floor that sinks), take it away or start it.
 */

#include "z_en_maker_thing.h"
#include "mod_solid.h"
#include "z_en_item00.h"
#include "overlays/effects/ovl_Effect_Ss_Hahen/z_eff_ss_hahen.h"
#include "kit/maker_model.inc.c"

// Both culling flags, always: without them an actor outside its culling volume doesn't update at all (the kit's rule,
// tools/templates/actor.c.in)
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((EnMakerThing*)thisx)

// How near Link has to be (xz, world units at scale 100) to touch it, how far to let go of the touch, and how far up
#define EN_MAKER_THING_TOUCH_XZ 35.0f
#define EN_MAKER_THING_LET_GO 90.0f
#define EN_MAKER_THING_TOUCH_Y 70.0f
// A model's: this far past its box
#define EN_MAKER_THING_REACH 22.0f
#define EN_MAKER_THING_REACH_UP 12.0f
#define EN_MAKER_THING_LET_GO_PAST 20.0f

#define EN_MAKER_THING_DIAMOND_SCALE 0.01f // The diamond's units
#define EN_MAKER_THING_HIT_WAIT 12         // Frames between one hit and the next
#define EN_MAKER_THING_BITS 12             // The bits it breaks into
#define EN_MAKER_THING_OPEN_SPEED 15.0f    // Its `on` flag moves it as fast as the game's own bars rise...
#define EN_MAKER_THING_OPEN_STEP 1.5f
#define EN_MAKER_THING_SHUT_SPEED 30.0f    // ...and fall

void EnMakerThing_Init(Actor* thisx, PlayState* play);
void EnMakerThing_Destroy(Actor* thisx, PlayState* play);
void EnMakerThing_Update(Actor* thisx, PlayState* play);
void EnMakerThing_Draw(Actor* thisx, PlayState* play);

ActorProfile En_Maker_Thing_Profile = {
    /**/ ACTOR_EN_MAKER_THING,
    /**/ ACTORCAT_PROP,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnMakerThing),
    /**/ EnMakerThing_Init,
    /**/ EnMakerThing_Destroy,
    /**/ EnMakerThing_Update,
    /**/ EnMakerThing_Draw,
};

// A diamond 40 across and 80 high at scale 100 (its units world units x 100), lit by its vertices' shades
static Vtx sDiamondVtx[] = {
    VTX(0, 4000, 0, 0, 0, 255, 255, 255, 255),  VTX(0, -4000, 0, 0, 0, 90, 90, 90, 255),
    VTX(2000, 0, 0, 0, 0, 210, 210, 210, 255),  VTX(0, 0, 2000, 0, 0, 160, 160, 160, 255),
    VTX(-2000, 0, 0, 0, 0, 210, 210, 210, 255), VTX(0, 0, -2000, 0, 0, 160, 160, 160, 255),
};

static Gfx sDiamondDL[] = {
    gsSPVertex(sDiamondVtx, 6, 0),
    gsSP2Triangles(0, 3, 2, 0, 0, 4, 3, 0),
    gsSP2Triangles(0, 5, 4, 0, 0, 2, 5, 0),
    gsSP2Triangles(1, 2, 3, 0, 1, 3, 4, 0),
    gsSP2Triangles(1, 4, 5, 0, 1, 5, 2, 0),
    gsSPEndDisplayList(),
};

static ColliderCylinderInit sCylinderInit = {
    {
        COL_MATERIAL_NONE,
        AT_NONE,
        AC_ON | AC_TYPE_PLAYER,
        OC1_ON | OC1_TYPE_ALL,
        OC2_TYPE_1,
        COLSHAPE_CYLINDER,
    },
    {
        ELEM_MATERIAL_UNK0,
        { 0x00000000, 0x00, 0x00 },
        { 0xF7CFFFFF, 0x00, 0x00 },
        ATELEM_NONE,
        ACELEM_ON,
        OCELEM_ON,
    },
    { 20, 40, 0, { 0, 0, 0 } },
};

// Plain ground, as the kit's solid pieces' is
static SurfaceType sBoxSurface[] = { { { 0, 0 } } };
static BgCamInfo sBoxCamera[] = { { 0, 0, NULL } };

// The box's corners by their bits (1: x, 2: y, 4: z, set: the far one), its faces' two triangles each, counterclockwise
// from outside, and their normals
static u8 sBoxFaces[6][4] = {
    { 1, 3, 7, 5 }, { 0, 4, 6, 2 }, { 2, 6, 7, 3 }, { 0, 1, 5, 4 }, { 4, 5, 7, 6 }, { 0, 2, 3, 1 },
};
static s8 sBoxNormals[6][3] = {
    { 1, 0, 0 }, { -1, 0, 0 }, { 0, 1, 0 }, { 0, -1, 0 }, { 0, 0, 1 }, { 0, 0, -1 },
};

/**
 * Its model's box made into the game's collision, in its own units (the actor's scale puts it at its size: mod_solid.h)
 */
static void EnMakerThing_MakeBox(EnMakerThing* this) {
    s16* box = this->model.rec.box;
    s32 i;
    s32 k;

    for (i = 0; i < 8; i++) {
        s32 x = box[(i & 1) ? 3 : 0] * 10;
        s32 y = box[(i & 2) ? 4 : 1] * 10;
        s32 z = box[(i & 4) ? 5 : 2] * 10;

        this->vertices[i].x = CLAMP(x, -0x7FFF, 0x7FFF);
        this->vertices[i].y = CLAMP(y, -0x7FFF, 0x7FFF);
        this->vertices[i].z = CLAMP(z, -0x7FFF, 0x7FFF);
    }
    for (i = 0; i < 6; i++) {
        for (k = 0; k < 2; k++) {
            CollisionPoly* poly = &this->polys[i * 2 + k];

            poly->type = 0;
            poly->vtxData[0] = sBoxFaces[i][0];
            poly->vtxData[1] = sBoxFaces[i][1 + k];
            poly->vtxData[2] = sBoxFaces[i][2 + k];
            poly->normal.x = sBoxNormals[i][0] * 0x7FFF;
            poly->normal.y = sBoxNormals[i][1] * 0x7FFF;
            poly->normal.z = sBoxNormals[i][2] * 0x7FFF;
            poly->dist = -(sBoxNormals[i][0] * this->vertices[sBoxFaces[i][0]].x +
                           sBoxNormals[i][1] * this->vertices[sBoxFaces[i][0]].y +
                           sBoxNormals[i][2] * this->vertices[sBoxFaces[i][0]].z);
        }
    }
    this->header.minBounds = this->vertices[0];
    this->header.maxBounds = this->vertices[7];
    this->header.numVertices = ARRAY_COUNT(this->vertices);
    this->header.vtxList = this->vertices;
    this->header.numPolygons = ARRAY_COUNT(this->polys);
    this->header.polyList = this->polys;
    this->header.surfaceTypeList = sBoxSurface;
    this->header.bgCamList = sBoxCamera;
}

void EnMakerThing_Init(Actor* thisx, PlayState* play) {
    EnMakerThing* this = THIS;
    Actor* actor = &this->dyna.actor;
    ModMakerThingRec* rec = &this->rec;
    s16* box = this->model.rec.box;
    f32 unit;
    f32 across;

    DynaPolyActor_Init(&this->dyna, DYNA_TRANSFORM_POS | DYNA_TRANSFORM_ROT_Y);
    Collider_InitCylinder(play, &this->collider);
    // No project, or no such record: it isn't there. A pickup already taken isn't either
    if (!ModMaker_Record(MOD_MAKER_TABLE_THINGS, actor->params, rec, sizeof(ModMakerThingRec)) ||
        (rec->once && ModMaker_FlagGet(play, &rec->flag))) {
        Actor_Kill(actor);
        return;
    }
    // Its model's object asked for: none to be had, it isn't there
    if ((rec->shape != 0) && !ModMakerModel_Init(&this->model, play, rec->model)) {
        Actor_Kill(actor);
        return;
    }
    if (rec->scale <= 0) {
        rec->scale = 100;
    }
    if (rec->onDoes >= EN_MAKER_THING_ON_MAX) {
        rec->onDoes = EN_MAKER_THING_ON_NOTHING;
    }
    unit = ((rec->shape != 0) ? MAKER_MODEL_UNIT : EN_MAKER_THING_DIAMOND_SCALE) * rec->scale / 100.0f;
    actor->scale.x = unit * rec->stretch[0] / 100.0f;
    actor->scale.y = unit * rec->stretch[1] / 100.0f;
    actor->scale.z = unit * rec->stretch[2] / 100.0f;
    actor->shape.rot.x = rec->lean[0];
    actor->shape.rot.z = rec->lean[1];
    this->angle = rec->start << 8;
    this->base = actor->home.pos;
    this->step = 1;
    if ((rec->on.kind != MOD_FLAG_NONE) && ModMaker_FlagGet(play, &rec->on)) {
        // Set before Link came in: it's where that took it already
        this->lit = true;
        this->gone = rec->far;
    }
    // (the game draws the shadow at its scale times this: 20 keeps it the diamond's size at every scale)
    across = 20.0f;
    if (rec->shape != 0) {
        across = 0.25f * ((box[3] - box[0]) + (box[5] - box[2])) * 0.01f / MAKER_MODEL_UNIT;
    }
    ActorShape_Init(&actor->shape, 0.0f, rec->noShadow ? NULL : ActorShadow_DrawCircle, across);
    if ((rec->shape != 0) && ((rec->solid == EN_MAKER_THING_SOLID_ROUND) || (rec->hit != EN_MAKER_THING_HIT_NONE))) {
        Collider_SetCylinder(play, &this->collider, actor, &sCylinderInit);
        this->collider.dim.radius =
            CLAMP(0.0025f * ((box[3] - box[0]) * rec->stretch[0] + (box[5] - box[2]) * rec->stretch[2]) * rec->scale /
                      100.0f, 5.0f, 2000.0f);
        this->collider.dim.height = CLAMP((box[4] - box[1]) * (rec->scale / 100.0f) * rec->stretch[1] / 100.0f, 8.0f, 4000.0f);
        this->collider.dim.yShift = box[1] * (rec->scale / 100.0f) * rec->stretch[1] / 100.0f;
    }
    if ((rec->shape != 0) && (rec->solid == EN_MAKER_THING_SOLID_BOX)) {
        EnMakerThing_MakeBox(this);
    }
}

void EnMakerThing_Destroy(Actor* thisx, PlayState* play) {
    EnMakerThing* this = THIS;

    ModSolid_Detach(&this->dyna, play);
    Collider_DestroyCylinder(play, &this->collider);
    ModMakerModel_Destroy(&this->model, play);
}

/**
 * The middle of its model's box in the world, at its foot
 */
static void EnMakerThing_Middle(EnMakerThing* this, Vec3f* out) {
    Actor* actor = &this->dyna.actor;
    s16* box = this->model.rec.box;
    f32 x = 0.5f * (box[0] + box[3]) * actor->scale.x / MAKER_MODEL_UNIT;
    f32 z = 0.5f * (box[2] + box[5]) * actor->scale.z / MAKER_MODEL_UNIT;
    f32 sin = Math_SinS(actor->shape.rot.y);
    f32 cos = Math_CosS(actor->shape.rot.y);

    out->x = actor->world.pos.x + x * cos + z * sin;
    out->y = actor->world.pos.y;
    out->z = actor->world.pos.z + z * cos - x * sin;
}

/**
 * Whether Link is at its box, `past` world units out from its sides
 */
static s32 EnMakerThing_AtBox(EnMakerThing* this, Vec3f* pos, f32 past) {
    Actor* actor = &this->dyna.actor;
    s16* box = this->model.rec.box;
    f32 dx = pos->x - actor->world.pos.x;
    f32 dy = pos->y - actor->world.pos.y;
    f32 dz = pos->z - actor->world.pos.z;
    f32 sin = Math_SinS(actor->shape.rot.y);
    f32 cos = Math_CosS(actor->shape.rot.y);
    f32 x = dx * cos - dz * sin;
    f32 z = dx * sin + dz * cos;
    f32 sx = actor->scale.x / MAKER_MODEL_UNIT;
    f32 sy = actor->scale.y / MAKER_MODEL_UNIT;
    f32 sz = actor->scale.z / MAKER_MODEL_UNIT;

    // (his feet under its top, his head, 45 up, over its foot)
    return (x > box[0] * sx - past) && (x < box[3] * sx + past) && (z > box[2] * sz - past) &&
           (z < box[5] * sz + past) && (dy < box[4] * sy + EN_MAKER_THING_REACH_UP) && (dy > box[1] * sy - 45.0f);
}

/**
 * Broken: its bits, its drop, and its flag set
 */
static void EnMakerThing_Break(EnMakerThing* this, PlayState* play) {
    ModMakerThingRec* rec = &this->rec;
    Vec3f pos;
    s16 size = CLAMP(this->collider.dim.radius / 3, 6, 40);

    EnMakerThing_Middle(this, &pos);
    pos.y += 0.5f * this->collider.dim.height;
    EffectSsHahen_SpawnBurst(play, &pos, 6.0f + 0.04f * this->collider.dim.radius, 0, size, size / 2,
                             EN_MAKER_THING_BITS, HAHEN_OBJECT_DEFAULT, 14, NULL);
    SoundSource_PlaySfxAtFixedWorldPos(play, &pos, 40, NA_SE_EV_WOODBOX_BREAK);
    if (rec->drop != EN_MAKER_THING_DROP_NONE) {
        Item_DropCollectible(play, &pos, rec->drop);
    }
    ModMaker_FlagPut(play, &rec->flag, true);
    Actor_Kill(&this->dyna.actor);
}

/**
 * Struck: broken or its flag set once it's taken as many as its record says (true: it's gone)
 */
static s32 EnMakerThing_Struck(EnMakerThing* this, PlayState* play) {
    ModMakerThingRec* rec = &this->rec;

    if (DECR(this->hitWait) != 0) {
        this->collider.base.acFlags &= ~AC_HIT;
        return false;
    }
    if (!(this->collider.base.acFlags & AC_HIT)) {
        return false;
    }
    this->collider.base.acFlags &= ~AC_HIT;
    this->hitWait = EN_MAKER_THING_HIT_WAIT;
    this->flash = EN_MAKER_THING_HIT_WAIT;
    this->struck++;
    if (this->struck < rec->hits) {
        Actor_PlaySfx(&this->dyna.actor, NA_SE_EV_WOOD_BOUND);
        return false;
    }
    if (rec->hit == EN_MAKER_THING_HIT_BREAK) {
        EnMakerThing_Break(this, play);
        return true;
    }
    this->struck = 0;
    if (!ModMaker_FlagGet(play, &rec->flag)) {
        Audio_PlaySfx(NA_SE_SY_CORRECT_CHIME);
        ModMaker_FlagPut(play, &rec->flag, true);
    }
    return false;
}

// Touched: what its record says, once a touch
static void EnMakerThing_Touched(EnMakerThing* this, PlayState* play) {
    ModMakerThingRec* rec = &this->rec;

    this->touches++;
    switch (rec->touch) {
        case EN_MAKER_THING_TOUCH_HEAL:
            Health_ChangeBy(play, rec->amount);
            Audio_PlaySfx(NA_SE_SY_HP_RECOVER);
            break;

        case EN_MAKER_THING_TOUCH_HURT:
            Health_ChangeBy(play, -rec->amount);
            break;

        case EN_MAKER_THING_TOUCH_RUPEES:
            Rupees_ChangeBy(rec->amount);
            Audio_PlaySfx(NA_SE_SY_GET_RUPY);
            break;

        case EN_MAKER_THING_TOUCH_FLAG:
            if (!ModMaker_FlagGet(play, &rec->flag)) {
                Audio_PlaySfx(NA_SE_SY_CORRECT_CHIME);
            }
            break;

        default:
            break;
    }
    if ((rec->touch == EN_MAKER_THING_TOUCH_FLAG) || rec->once) {
        ModMaker_FlagPut(play, &rec->flag, true);
    }
    if (rec->once) {
        Actor_Kill(&this->dyna.actor);
    }
}

/**
 * Where its `on` flag has it: a frame of the way there or back, with the sound of the game's bars. Its home goes with it
 * (its motion's round it)
 */
static void EnMakerThing_Opened(EnMakerThing* this, PlayState* play, s32 on) {
    Actor* actor = &this->dyna.actor;
    ModMakerThingRec* rec = &this->rec;
    f32 to = on ? rec->far : 0.0f;
    s16 yaw = actor->home.rot.y;

    if (on != this->lit) {
        this->lit = on;
        this->going = 0.0f;
        if (this->gone != to) {
            Actor_PlaySfx(actor, NA_SE_EV_SLIDE_DOOR_OPEN);
        }
    }
    if (this->gone != to) {
        Math_StepToF(&this->going, on ? EN_MAKER_THING_OPEN_SPEED : EN_MAKER_THING_SHUT_SPEED,
                     on ? EN_MAKER_THING_OPEN_STEP : EN_MAKER_THING_OPEN_STEP * 2.0f);
        if (Math_StepToF(&this->gone, to, this->going)) {
            Actor_PlaySfx(actor, NA_SE_EV_SLIDE_DOOR_CLOSE);
        }
    }
    actor->home.pos = this->base;
    if (rec->onDoes == EN_MAKER_THING_ON_ASIDE) {
        yaw += 0x4000;
    }
    switch (rec->onDoes) {
        case EN_MAKER_THING_ON_UP:
            actor->home.pos.y += this->gone;
            break;

        case EN_MAKER_THING_ON_DOWN:
            actor->home.pos.y -= this->gone;
            break;

        default:
            actor->home.pos.x += this->gone * Math_SinS(yaw);
            actor->home.pos.z += this->gone * Math_CosS(yaw);
            break;
    }
    actor->world.pos = actor->home.pos;
}

/**
 * Along its scene's path a frame on: point to point, and round again or back the way it came
 */
static void EnMakerThing_Path(EnMakerThing* this, PlayState* play) {
    Actor* actor = &this->dyna.actor;
    ModMakerThingRec* rec = &this->rec;
    Path* path;
    Vec3f to;

    if (play->setupPathList == NULL) {
        return;
    }
    path = &play->setupPathList[rec->path];
    this->point = CLAMP(this->point, 0, path->count - 1);
    Math_Vec3s_ToVec3f(&to, (Vec3s*)Lib_SegmentedToVirtual(path->points) + this->point);
    // (its points are where it stands on the floor there: over them as it was put over its first)
    to.y += this->base.y - ((Vec3s*)Lib_SegmentedToVirtual(path->points))[0].y;
    if (Math_Vec3f_StepTo(&actor->world.pos, &to, ABS(rec->speed) / 10.0f) >= 1.0f) {
        return;
    }
    if (rec->round) {
        this->point = (this->point + 1) % path->count;
        return;
    }
    if ((this->point + this->step < 0) || (this->point + this->step >= path->count)) {
        this->step = -this->step;
    }
    this->point += this->step;
}

/**
 * Its motion a frame on
 */
static void EnMakerThing_Move(EnMakerThing* this, PlayState* play) {
    Actor* actor = &this->dyna.actor;
    ModMakerThingRec* rec = &this->rec;
    s32 on = (rec->on.kind != MOD_FLAG_NONE) && ModMaker_FlagGet(play, &rec->on);
    f32 far;

    if ((rec->onDoes >= EN_MAKER_THING_ON_UP) && (rec->onDoes <= EN_MAKER_THING_ON_AHEAD)) {
        EnMakerThing_Opened(this, play, on);
    } else if ((rec->onDoes == EN_MAKER_THING_ON_START) && !on) {
        return;
    }
    switch (rec->motion) {
        case EN_MAKER_THING_MOTION_PATH:
            EnMakerThing_Path(this, play);
            break;

        case EN_MAKER_THING_MOTION_SPIN:
            actor->shape.rot.y += rec->speed;
            break;

        case EN_MAKER_THING_MOTION_FLOAT:
            actor->shape.rot.y += 0x300;
            // fallthrough
        case EN_MAKER_THING_MOTION_BOB:
            this->angle += rec->speed;
            actor->world.pos.y = actor->home.pos.y + rec->radius * Math_SinS(this->angle);
            break;

        case EN_MAKER_THING_MOTION_CIRCLE:
            this->angle += rec->speed;
            actor->world.pos.x = actor->home.pos.x + rec->radius * Math_SinS(this->angle);
            actor->world.pos.z = actor->home.pos.z + rec->radius * Math_CosS(this->angle);
            if (rec->solid != EN_MAKER_THING_SOLID_BOX) { // (one that's stood on doesn't turn who's on it)
                actor->shape.rot.y += 0x400;
            }
            break;

        case EN_MAKER_THING_MOTION_SLIDE:
            this->angle += rec->speed;
            far = rec->radius * Math_SinS(this->angle);
            actor->world.pos.x = actor->home.pos.x + far * Math_SinS(actor->home.rot.y);
            actor->world.pos.z = actor->home.pos.z + far * Math_CosS(actor->home.rot.y);
            break;

        case EN_MAKER_THING_MOTION_LIFT:
            this->angle += rec->speed;
            actor->world.pos.y = actor->home.pos.y + 0.5f * rec->radius * (1.0f - Math_CosS(this->angle));
            break;

        case EN_MAKER_THING_MOTION_ROCK:
            this->angle += rec->speed;
            actor->shape.rot.z = rec->lean[1] + (s16)(DEG_TO_BINANG(rec->radius) * Math_SinS(this->angle));
            break;

        case EN_MAKER_THING_MOTION_FACE:
            Math_ScaledStepToS(&actor->shape.rot.y, actor->yawTowardsPlayer, ABS(rec->speed));
            break;

        default:
            break;
    }
}

/**
 * Whether Link's at it: true (or, once he's let go of it, false), -1 between the two
 */
static s32 EnMakerThing_Near(EnMakerThing* this, PlayState* play) {
    Actor* actor = &this->dyna.actor;
    Vec3f* link = &GET_PLAYER(play)->actor.world.pos;
    f32 size = this->rec.scale / 100.0f;
    f32 dx;
    f32 dz;
    f32 dist;
    f32 dy;

    if (this->rec.shape != 0) {
        return EnMakerThing_AtBox(this, link, EN_MAKER_THING_REACH)                                    ? true
               : EnMakerThing_AtBox(this, link, EN_MAKER_THING_REACH + EN_MAKER_THING_LET_GO_PAST) ? -1
                                                                                                       : false;
    }
    dx = link->x - actor->world.pos.x;
    dz = link->z - actor->world.pos.z;
    dist = sqrtf(SQ(dx) + SQ(dz));
    dy = link->y - actor->world.pos.y;
    if ((dist < EN_MAKER_THING_TOUCH_XZ * size) && (dy > -EN_MAKER_THING_TOUCH_Y * size) &&
        (dy < EN_MAKER_THING_TOUCH_Y * size)) {
        return true;
    }
    return (dist > EN_MAKER_THING_LET_GO * size) ? false : -1;
}

void EnMakerThing_Update(Actor* thisx, PlayState* play) {
    EnMakerThing* this = THIS;
    Actor* actor = &this->dyna.actor;
    ModMakerThingRec* rec = &this->rec;
    Vec3f middle;
    s32 near;
    s32 was = this->hidden;

    if ((rec->shape != 0) && !ModMakerModel_Ready(&this->model, play, actor)) {
        return;
    }
    // Only there while its `need` flag is set, and not once its `on` flag has taken it away
    this->hidden = ((rec->need.kind != MOD_FLAG_NONE) && !ModMaker_FlagGet(play, &rec->need)) ||
                   ((rec->onDoes == EN_MAKER_THING_ON_GONE) && ModMaker_FlagGet(play, &rec->on));
    if (this->solidOn == MODSOLID_ATTACHED && (this->hidden != was)) {
        ModSolid_Enable(&this->dyna, play, !this->hidden);
    }
    if (this->hidden) {
        this->touching = false;
        return;
    }
    if ((rec->shape != 0) && (rec->solid == EN_MAKER_THING_SOLID_BOX) && (this->solidOn == MODSOLID_WAIT)) {
        // (no room left for its collision in this scene: it's there, and Link walks through it)
        this->solidOn = ModSolid_Attach(&this->dyna, play, &this->header);
        if (this->solidOn == MODSOLID_ATTACHED) {
            // (moved before Link is, as the game's own platforms are)
            Actor_ChangeCategory(play, &play->actorCtx, actor, ACTORCAT_BG);
        }
    }
    EnMakerThing_Move(this, play);
    ModMakerModel_Update(&this->model, play);
    actor->focus.pos = actor->world.pos;

    if ((rec->shape != 0) && ((rec->solid == EN_MAKER_THING_SOLID_ROUND) || (rec->hit != EN_MAKER_THING_HIT_NONE))) {
        if ((rec->hit != EN_MAKER_THING_HIT_NONE) && EnMakerThing_Struck(this, play)) {
            return;
        }
        DECR(this->flash);
        EnMakerThing_Middle(this, &middle);
        this->collider.dim.pos.x = middle.x;
        this->collider.dim.pos.y = middle.y;
        this->collider.dim.pos.z = middle.z;
        if (rec->solid == EN_MAKER_THING_SOLID_ROUND) {
            CollisionCheck_SetOC(play, &play->colChkCtx, &this->collider.base);
        }
        if (rec->hit != EN_MAKER_THING_HIT_NONE) {
            CollisionCheck_SetAC(play, &play->colChkCtx, &this->collider.base);
        }
    }
    if (rec->touch != EN_MAKER_THING_TOUCH_NONE || rec->once || (rec->shape == 0)) {
        near = EnMakerThing_Near(this, play);
        if (!this->touching && (near == true)) {
            this->touching = true;
            EnMakerThing_Touched(this, play);
        } else if (this->touching && (near == false)) {
            this->touching = false;
        }
    }
}

void EnMakerThing_Draw(Actor* thisx, PlayState* play) {
    EnMakerThing* this = THIS;

    if (this->hidden) {
        return;
    }
    if (this->rec.shape != 0) {
        if (this->flash != 0) {
            // (hit, and still whole: it shakes)
            Matrix_RotateZS(0x180 * this->flash * ((this->flash & 1) ? 1 : -1), MTXMODE_APPLY);
        }
        ModMakerModel_Draw(&this->model, play, &this->dyna.actor);
        return;
    }
    OPEN_DISPS(play->state.gfxCtx);
    Gfx_SetupDL25_Opa(play->state.gfxCtx);
    gSPLoadGeometryMode(POLY_OPA_DISP++, G_ZBUFFER | G_SHADE | G_CULL_BACK | G_FOG | G_SHADING_SMOOTH);
    gDPSetCombineLERP(POLY_OPA_DISP++, PRIMITIVE, 0, SHADE, 0, 0, 0, 0, PRIMITIVE, 0, 0, 0, COMBINED, 0, 0, 0,
                      COMBINED);
    gDPSetPrimColor(POLY_OPA_DISP++, 0, 0xFF, this->rec.color[0], this->rec.color[1], this->rec.color[2], 255);
    MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_OPA_DISP++, sDiamondDL);
    CLOSE_DISPS(play->state.gfxCtx);
}
