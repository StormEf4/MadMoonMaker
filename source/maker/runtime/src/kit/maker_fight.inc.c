/*
 * File: maker_fight.inc.c
 * Description: Mod - the Zelda maker's fighting kit (mod_maker_fight.h; maker/README.md, "Bodies and attack cards"): a
 * body drawn from any model of either game's, and its attack cards, shared by the maker's boss (Boss_Maker) and its
 * creatures (En_Maker_Creature). An overlay kit: static functions, compiled into each actor that fights.
 *
 * Include it after the boss kit's own (the room kit for its adds; the lobs kit for ModBoss_PlayerTouches). Everything
 * here runs from the actor's own update, so frozen with it in stopped time.
 */

#ifndef MAKER_FIGHT_INC_C
#define MAKER_FIGHT_INC_C

#include "mod_maker_fight.h"
#include "kit/maker_model.inc.c"
#include "kit/mod_boss_room.inc.c"
#include "kit/mod_boss_lobs.inc.c"
#include "kit/mod_boss_steer.inc.c"
#include "kit/mod_boss_hazards.inc.c"
#include "kit/mod_boss_shots.inc.c"
#include "kit/mod_boss_warn.inc.c"
#include "kit/mod_boss_target.inc.c"
#include "kit/mod_boss_grab.inc.c"
#include "kit/mod_boss_beam.inc.c"
#include "kit/mod_boss_orbs.inc.c"
#include "kit/mod_boss_bolts.inc.c"

// The records' sizes, as makerkit writes them (maker/makerkit/parts/fight.py)
typedef char sMakerBodyRecSize[(sizeof(ModMakerBodyRec) == 0x60) ? 1 : -1];
typedef char sMakerCardRecSize[(sizeof(ModMakerCardRec) == 0x28) ? 1 : -1];

#define MAKER_SHOT_EVERY 6    // A volley's shots, this many frames apart
#define MAKER_ORB_EVERY 14    // Balls
#define MAKER_ROCK_EVERY 9    // Rocks from above
#define MAKER_ROCK_FALLS 28   // A rock's fall, its mark under it
#define MAKER_LEAP_FRAMES 24  // A slam's leap
#define MAKER_LEAP_GRAVITY -3.0f
#define MAKER_SUMMON_FRAMES 20
#define MAKER_ADDS_MAX 6      // Its adds at once (the kit tracks MOD_SPAWNS_MAX)
#define MAKER_THROW_SPEED 12.0f
#define MAKER_THROW_LIFT 8.0f
#define MAKER_DOWN_FRAMES 90  // Knocked down
#define MAKER_DOWN_AGAIN 40   // Then this long before it can be again
#define MAKER_BODY_GIVE_UP 200 // Frames it waits for its model before it's the stand-in flame
#define MAKER_FIGHT_WIDE 0x2400 // A swipe or a breath reaches this far either side of where it faces

#define MAKER_WINDUP_MIN 10 // Every card has a readable tell (docs/boss-kit.md, "The rules every boss keeps")...
#define MAKER_WINDUP_MAX 120
#define MAKER_OPEN_MIN 10 // ...and an opening
#define MAKER_OPEN_MAX 120
#define MAKER_DAMAGE_MAX 0x50 // Five hearts a blow at most

// A card's timeline's events (ModBossStep.event)
#define MAKER_EV_TELL 1 // Its tell's first frame
#define MAKER_EV_BLOW 2 // The blow's: each frame of its step is the card's (ModMakerFight_Blow)
#define MAKER_EV_OPEN 3 // Its opening

// A card's numbers: each kind's least and most (speed in tenths of a unit a frame), clamped at Init
typedef struct MakerLimit {
    s16 speed[2];
    s16 range[2];
    s16 hold[2];
    u8 count[2];
} MakerLimit;

static MakerLimit sMakerLimits[MAKER_CARD_KINDS] = {
    { { 40, 300 }, { 100, 2000 }, { 0, 0 }, { 1, 1 } },              // CHARGE
    { { 20, 200 }, { 100, 1500 }, { 0, 0 }, { 1, 1 } },              // SLAM
    { { 50, 400 }, { 200, 3000 }, { 0, 0 }, { 1, 16 } },             // VOLLEY
    { { 0, 0 }, { 60, 600 }, { 0, 0 }, { 1, MAKER_ADDS_MAX } },      // SUMMON
    { { 60, 300 }, { 100, 600 }, { 20, 150 }, { 1, 1 } },            // GRAB
    { { 0, 300 }, { 30, 400 }, { 6, 60 }, { 1, 1 } },                // SWIPE
    { { 0, 200 }, { 10, 300 }, { 20, 200 }, { 1, 1 } },              // SPIN
    { { 0, 0 }, { 8, 80 }, { 15, 120 }, { 1, 1 } },                  // BEAM
    { { 0, 0 }, { 80, 500 }, { 15, 120 }, { 1, 1 } },                // BREATH
    { { 0, 0 }, { 0, 600 }, { 0, 0 }, { 1, 20 } },                   // RAIN
    { { 20, 250 }, { 30, 300 }, { 20, 200 }, { 1, 1 } },             // BURROW
    { { 40, 200 }, { 0, 0 }, { 0, 0 }, { 1, 5 } },                   // ORBS
    { { 0, 0 }, { 60, 800 }, { 8, 60 }, { 1, 4 } },                  // VANISH
    { { 0, 0 }, { 0, 0 }, { 10, 200 }, { 1, 1 } },                   // REST
};

// What each element looks like: its light, and its edge
static u8 sMakerPrim[MAKER_ELEMENTS][3] = {
    { 255, 200, 120 }, { 255, 170, 60 }, { 210, 240, 255 }, { 255, 255, 170 },
    { 255, 255, 230 }, { 210, 150, 255 }, { 190, 255, 130 }, { 160, 210, 255 },
};
static u8 sMakerEnv[MAKER_ELEMENTS][3] = {
    { 200, 70, 0 }, { 255, 30, 0 }, { 60, 140, 255 }, { 120, 120, 255 },
    { 255, 220, 90 }, { 70, 0, 140 }, { 30, 130, 20 }, { 20, 60, 220 },
};

static s32 ModMakerFight_Clamp(s32 v, s32 lo, s32 hi) {
    return (v < lo) ? lo : ((v > hi) ? hi : v);
}

/**
 * A card read and made safe: its numbers within its kind's. False when there's no such card, or it calls something that
 * isn't one of the game's actors
 */
static s32 ModMakerFight_ReadCard(ModMakerCardRec* card, s32 index) {
    MakerLimit* lim;

    if (!ModMaker_Record(MOD_MAKER_TABLE_CARDS, index, card, sizeof(ModMakerCardRec)) ||
        (card->kind >= MAKER_CARD_KINDS)) {
        return false;
    }
    if ((card->kind == MAKER_CARD_SUMMON) &&
        ((card->actorId <= ACTOR_PLAYER) || (card->actorId >= ACTOR_ID_MAX) || (card->objectId < 0) ||
         (card->objectId >= OBJECT_ID_MAX))) {
        return false;
    }
    lim = &sMakerLimits[card->kind];
    card->speed = ModMakerFight_Clamp(card->speed, lim->speed[0], lim->speed[1]);
    card->range = ModMakerFight_Clamp(card->range, lim->range[0], lim->range[1]);
    card->hold = ModMakerFight_Clamp(card->hold, lim->hold[0], lim->hold[1]);
    card->count = ModMakerFight_Clamp(card->count, lim->count[0], lim->count[1]);
    card->damage = ModMakerFight_Clamp(card->damage, 0, MAKER_DAMAGE_MAX);
    card->windup = ModMakerFight_Clamp(card->windup, MAKER_WINDUP_MIN, MAKER_WINDUP_MAX);
    card->recovery = ModMakerFight_Clamp(card->recovery, MAKER_OPEN_MIN, MAKER_OPEN_MAX);
    card->weight = ModMakerFight_Clamp(card->weight, 1, MOD_ATTACKS_MAX);
    card->grip = (card->kind == MAKER_CARD_GRAB) ? ModMakerFight_Clamp(card->grip, 1, 4) : CLAMP_MAX(card->grip, 5);
    card->finish = CLAMP_MAX(card->finish, MAKER_SPREAD_RING);
    card->element = (card->element < MAKER_ELEMENTS) ? card->element : MAKER_ELEMENT_PLAIN;
    card->near = CLAMP_MIN(card->near, 0);
    card->far = CLAMP_MIN(card->far, 0);
    return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The body

static ModMakerModel* ModMakerBody_More(PlayState* play, s32 index) {
    ModMakerModel* model;

    if (index == MAKER_BODY_NONE) {
        return NULL;
    }
    model = ZeldaArena_Malloc(sizeof(ModMakerModel));
    if (model != NULL) {
        bzero(model, sizeof(ModMakerModel));
        if (!ModMakerModel_Init(model, play, index)) {
            ZeldaArena_Free(model);
            model = NULL;
        }
    }
    return model;
}

/**
 * Its body from its record, `size` times its own: no such record, and it's the kit's stand-in flame, a body 30 round
 * and 70 high
 */
static void ModMakerBody_Init(ModMakerBody* body, PlayState* play, s32 index, f32 size) {
    s32 i;

    bzero(body, sizeof(ModMakerBody));
    body->size = size;
    body->on = (index != MAKER_BODY_NONE) &&
               ModMaker_Record(MOD_MAKER_TABLE_BODIES, index, &body->rec, sizeof(ModMakerBodyRec)) &&
               ModMakerModel_Init(&body->model, play, body->rec.model);
    if (!body->on) {
        bzero(&body->rec, sizeof(ModMakerBodyRec));
        body->rec.radius = 30;
        body->rec.height = 70;
        return;
    }
    body->rec.radius = ModMakerFight_Clamp(body->rec.radius, 5, 300);
    body->rec.height = ModMakerFight_Clamp(body->rec.height, 10, 600);
    body->rec.lift = ModMakerFight_Clamp(body->rec.lift, 0, 400);
    body->raise = body->rec.lift;
    for (i = 0; i < MAKER_BODY_PARTS; i++) {
        body->part[i] = ModMakerBody_More(play, body->rec.part[i]);
    }
    if (body->rec.tail != 0) {
        body->rec.tail = CLAMP_MAX(body->rec.tail, MAKER_BODY_TAIL_MAX);
        body->rec.tailGap = ModMakerFight_Clamp(body->rec.tailGap, 5, 400);
        body->path = ZeldaArena_Malloc(MAKER_BODY_PATH * sizeof(Vec3f));
        if (body->path != NULL) {
            body->tail = ModMakerBody_More(play, body->rec.tailModel);
        }
    }
}

static void ModMakerBody_Drop(ModMakerModel** model, PlayState* play) {
    if (*model != NULL) {
        ModMakerModel_Destroy(*model, play);
        ZeldaArena_Free(*model);
        *model = NULL;
    }
}

static void ModMakerBody_Destroy(ModMakerBody* body, PlayState* play) {
    s32 i;

    if (!body->on) {
        return;
    }
    for (i = 0; i < MAKER_BODY_PARTS; i++) {
        ModMakerBody_Drop(&body->part[i], play);
    }
    ModMakerBody_Drop(&body->tail, play);
    if (body->path != NULL) {
        ZeldaArena_Free(body->path);
        body->path = NULL;
    }
    ModMakerModel_Destroy(&body->model, play);
    body->on = false;
}

// Its models are in, or they never will be: it may begin
static s32 ModMakerBody_Settled(ModMakerBody* body) {
    return !body->on || body->ready || (body->wait > MAKER_BODY_GIVE_UP);
}

/**
 * In `pose` from now on (`anim`: the card's own animation instead, or 0). The same one again goes on as it is
 */
static void ModMakerBody_Pose(ModMakerBody* body, PlayState* play, s32 pose, u32 anim, s32 loop) {
    s32 acts = (pose == MAKER_POSE_WINDUP) || (pose == MAKER_POSE_ATTACK) || (pose == MAKER_POSE_JUMP);
    u32 other;
    s32 i;

    if (anim == 0) {
        if (body->pose == pose) {
            return;
        }
        body->pose = pose;
        anim = (body->rec.pose[pose] != 0) ? body->rec.pose[pose] : body->rec.pose[MAKER_POSE_STAND];
    } else {
        body->pose = MAKER_POSES;
    }
    if (!body->ready) {
        return;
    }
    if (anim != 0) {
        ModMakerModel_Act(&body->model, play, (void*)anim, 1.0f, 0.0f, -1.0f, loop, 5.0f);
    }
    if (acts != body->partsActing) {
        body->partsActing = acts;
        for (i = 0; i < MAKER_BODY_PARTS; i++) {
            other = body->rec.partPose[i][acts ? 0 : 1];
            if ((body->part[i] != NULL) && (other != 0)) {
                ModMakerModel_Act(body->part[i], play, (void*)other, 1.0f, 0.0f, -1.0f, true, 5.0f);
            }
        }
    }
}

/**
 * Its models taken as they come in, their animations a frame on, how high it floats, and the path its tail follows.
 * From its actor's update, once it's moved
 */
static void ModMakerBody_Update(ModMakerBody* body, PlayState* play, Actor* actor, s32 low) {
    Vec3f* last;
    f32 want;
    s32 pose;
    s32 i;

    body->timer++;
    if (!body->on) {
        return;
    }
    if (!body->ready) {
        body->wait++;
        if (!ModMakerModel_Ready(&body->model, play, actor)) {
            return;
        }
        body->ready = true;
        pose = body->pose;
        body->pose = MAKER_POSES;
        ModMakerBody_Pose(body, play, (pose < MAKER_POSES) ? pose : MAKER_POSE_STAND, 0, true);
    }
    ModMakerModel_Update(&body->model, play);
    for (i = 0; i < MAKER_BODY_PARTS; i++) {
        if ((body->part[i] != NULL) && ModMakerModel_Ready(body->part[i], play, actor)) {
            ModMakerModel_Update(body->part[i], play);
        }
    }
    if (body->tail != NULL) {
        if (ModMakerModel_Ready(body->tail, play, actor)) {
            ModMakerModel_Update(body->tail, play);
        }
    }
    // (Each made the actor its own object's: its body's is the one the game draws it with)
    actor->objectSlot = body->model.slot;
    want = (low && (body->rec.flags & MAKER_BODY_DIPS)) ? 0.0f : body->rec.lift;
    if (body->rec.lift != 0) {
        if ((body->rec.flags & MAKER_BODY_BOBS) && (want > 0.0f)) {
            want += 8.0f * Math_SinS(body->timer * 0x500);
        }
        Math_ApproachF(&body->raise, want, 0.2f, 12.0f);
    }
    if (body->path != NULL) {
        Vec3f at = actor->world.pos;

        at.y += body->raise * body->size;
        last = &body->path[body->pathAt];
        if (body->wait >= 0) {
            for (i = 0; i < MAKER_BODY_PATH; i++) {
                body->path[i] = at;
            }
            body->wait = -1;
        } else if (Math_Vec3f_DistXYZ(last, &at) >
                   (f32)(body->rec.tailGap * body->rec.tail) * body->size / (MAKER_BODY_PATH - 4)) {
            body->pathAt = (body->pathAt + 1) % MAKER_BODY_PATH;
            body->path[body->pathAt] = at;
        }
    }
}

// Drawn at `pos`, turned `yaw`, `size` big, `faint` times that as it dies
static void ModMakerBody_DrawAt(ModMakerModel* model, PlayState* play, Actor* actor, Vec3f* pos, s16 yaw, f32 size) {
    Vec3f scale = actor->scale;
    PosRot world = actor->world;
    s16 turn = actor->shape.rot.y;

    if ((model == NULL) || !model->ready) {
        return;
    }
    // (A skinned one makes its matrices from the actor's own place, turn and size)
    actor->world.pos = *pos;
    actor->shape.rot.y = yaw;
    actor->scale.x = actor->scale.y = actor->scale.z = MAKER_MODEL_UNIT * size;
    Matrix_Translate(pos->x, pos->y, pos->z, MTXMODE_NEW);
    Matrix_RotateYS(yaw, MTXMODE_APPLY);
    Matrix_Scale(actor->scale.x, actor->scale.y, actor->scale.z, MTXMODE_APPLY);
    ModMakerModel_Draw(model, play, actor);
    actor->scale = scale;
    actor->world = world;
    actor->shape.rot.y = turn;
}

static void ModMakerBody_Draw(ModMakerBody* body, PlayState* play, Actor* actor, f32 fade) {
    f32 size = body->size * fade;
    s16 yaw = actor->shape.rot.y + body->turn;
    Vec3f pos = actor->world.pos;
    Vec3f at;
    Vec3f* a;
    Vec3f* b;
    f32 gone;
    f32 step;
    s32 i;
    s32 k;

    if (body->hidden) {
        return;
    }
    pos.y += (body->raise + body->rec.base) * body->size;
    if (!body->ready) {
        pos.y += body->rec.height * 0.5f * body->size;
        ModFx_DrawFlame(play, &pos, 0.04f * size, sMakerPrim[0], sMakerEnv[0], body->timer);
        return;
    }
    ModMakerBody_DrawAt(&body->model, play, actor, &pos, yaw, size);
    for (i = 0; i < MAKER_BODY_PARTS; i++) {
        if (body->part[i] != NULL) {
            ModBoss_Offset(&at, &actor->world.pos, yaw, body->rec.partAt[i][2] * body->size,
                           body->rec.partAt[i][0] * body->size,
                           (body->raise + body->rec.partAt[i][1]) * body->size);
            ModMakerBody_DrawAt(body->part[i], play, actor, &at, yaw, size);
        }
    }
    if ((body->tail == NULL) || (body->path == NULL)) {
        return;
    }
    // Along the way it came, each `tailGap` behind the last (its path's places, the newest first)
    k = 0;
    gone = 0.0f;
    a = b = &body->path[body->pathAt];
    for (i = 0; i < body->rec.tail; i++) {
        step = (i + 1) * body->rec.tailGap * body->size;
        while ((gone < step) && (k < MAKER_BODY_PATH - 1)) {
            k++;
            b = a;
            a = &body->path[(body->pathAt + MAKER_BODY_PATH - k) % MAKER_BODY_PATH];
            gone += Math_Vec3f_DistXYZ(a, b);
        }
        at = *a;
        at.y += body->rec.base * body->size;
        ModMakerBody_DrawAt(body->tail, play, actor, &at, Math_Vec3f_Yaw(a, b), size * (1.0f - 0.04f * i));
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// The fight

static void ModMakerFight_Init(ModMakerFight* fight, PlayState* play, Actor* actor, s32 body, f32 size,
                               ModMakerCardRec* cards) {
    bzero(fight, sizeof(ModMakerFight));
    ModMakerBody_Init(&fight->body, play, body, size);
    fight->cards = cards;
    fight->card = -1;
    fight->radius = fight->body.rec.radius * size;
    fight->height = fight->body.rec.height * size;
    fight->middle = actor->world.pos;
    ModSteer_Init(&fight->steer, actor, CLAMP_MAX(fight->radius, 80.0f), fight->height);
}

/**
 * Its fight begins: whom it aims at, and the objects of what it'll call in (the kit's: they come once they're in)
 */
static void ModMakerFight_Start(ModMakerFight* fight, PlayState* play, s32 cards) {
    s32 i;

    ModTarget_Init(&fight->target, play, MOD_TARGET_DECOYS | MOD_TARGET_STONE_BLIND);
    for (i = 0; i < cards; i++) {
        if ((fight->cards[i].kind == MAKER_CARD_SUMMON) && (fight->cards[i].objectId > GAMEPLAY_DANGEON_KEEP)) {
            ModBoss_RequestObject(play, fight->cards[i].objectId);
        }
    }
}

// The card it's in called off: Link let go, its marks gone, itself back if it was out of sight
static void ModMakerFight_Stop(ModMakerFight* fight, PlayState* play, Actor* actor) {
    ModGrab_Release(&fight->grab, play, actor);
    ModBossBeam_Stop(&fight->beam);
    MODWARN_CLEAR(&fight->warn);
    fight->move.steps = NULL;
    fight->card = -1;
    fight->open = false;
    fight->body.turn = 0;
    fight->body.hidden = false;
    ModSteer_Set(&fight->steer, MOD_STEER_STAND, 0.0f);
}

// All of what it's put out taken back too (its fight lost or won)
static void ModMakerFight_CallOff(ModMakerFight* fight, PlayState* play, Actor* actor) {
    ModMakerFight_Stop(fight, play, actor);
    ModHazards_Clear(&fight->hazards);
    ModBossShots_Clear(&fight->shots);
    ModBossOrbs_Clear(&fight->orbs);
    ModBossBolts_Clear(&fight->bolts);
    fight->ball.timer = 0;
    fight->down = 0;
}

static void ModMakerFight_Destroy(ModMakerFight* fight, PlayState* play, Actor* actor) {
    // Its hold on Link let go, always (the game never clears his parent when an actor goes)
    ModGrab_Release(&fight->grab, play, actor);
    ModBossMinions_KillAll(&fight->minions, play, false);
    ModMakerBody_Destroy(&fight->body, play);
}

/**
 * A card played: its timeline (the kit's ModBossMove), each step from its numbers: its tell (turning to Link, its
 * windup's pose), its blow, its opening, then nothing
 */
static void ModMakerFight_Play(ModMakerFight* fight, PlayState* play, Actor* actor, s32 id) {
    ModMakerCardRec* card = &fight->cards[id];
    ModBossStep* s = fight->steps;
    s32 blow;

    switch (card->kind) {
        case MAKER_CARD_CHARGE:
            blow = card->range * 10 / card->speed;
            break;
        case MAKER_CARD_SLAM:
            blow = MAKER_LEAP_FRAMES + MODBOSS_LEAP_LATE;
            break;
        case MAKER_CARD_VOLLEY:
            blow = (card->finish == MAKER_SPREAD_STREAM) ? card->count * MAKER_SHOT_EVERY : 12;
            break;
        case MAKER_CARD_GRAB:
            // Its lunge, then its hold (it ends sooner: a miss, or he struggles free)
            blow = card->range * 10 / card->speed + card->hold;
            break;
        case MAKER_CARD_SUMMON:
            blow = MAKER_SUMMON_FRAMES;
            break;
        case MAKER_CARD_RAIN:
            blow = card->count * MAKER_ROCK_EVERY + MAKER_ROCK_FALLS;
            break;
        case MAKER_CARD_ORBS:
            blow = card->count * MAKER_ORB_EVERY;
            break;
        case MAKER_CARD_VANISH:
            blow = card->count * (card->hold + 12);
            break;
        case MAKER_CARD_BURROW:
            blow = card->hold + 12;
            break;
        default:
            blow = card->hold;
            break;
    }
    bzero(fight->steps, sizeof(fight->steps));
    s[0].frames = card->windup;
    s[0].pose = MAKER_POSE_WINDUP;
    s[0].event = MAKER_EV_TELL;
    s[0].flags = MOD_STEP_TRACK;
    s[1].frames = ModMakerFight_Clamp(blow, 4, 255);
    s[1].pose = ((card->kind == MAKER_CARD_SLAM) || (card->kind == MAKER_CARD_BURROW)) ? MAKER_POSE_JUMP
                : (card->kind == MAKER_CARD_SUMMON)                                     ? MAKER_POSE_ROAR
                : (card->kind == MAKER_CARD_CHARGE)                                     ? MAKER_POSE_WALK
                                                                                        : MAKER_POSE_ATTACK;
    s[1].event = MAKER_EV_BLOW;
    s[1].flags = ((card->kind == MAKER_CARD_VOLLEY) || (card->kind == MAKER_CARD_ORBS)) ? MOD_STEP_TRACK
                 : (card->kind == MAKER_CARD_REST)                                       ? MOD_STEP_OPEN
                                                                                         : 0;
    s[2].frames = card->recovery;
    s[2].pose = MAKER_POSE_REST;
    s[2].event = MAKER_EV_OPEN;
    s[2].flags = MOD_STEP_OPEN;
    // (s[3]: 0 frames, the end)
    // (A grab's grip, the kit's: how much of his struggling it undoes each frame)
    fight->grab.hardness = card->grip;
    fight->card = id;
    fight->element = card->element;
    fight->actTimer = 0;
    fight->open = false;
    fight->dealt++;
    fight->hit.damage = card->damage;
    fight->hit.react = (card->element == MAKER_ELEMENT_SHOCK) ? MOD_REACT_SHOCK : MOD_REACT_KNOCKDOWN;
    fight->hit.flags = (card->element == MAKER_ELEMENT_FIRE) ? MOD_HIT_BURNS : 0;
    fight->hit.knockback = 10.0f;
    fight->hit.lift = 0.0f;
    fight->hit.shove = 0.0f;
    fight->hit.guardFx = MOD_GUARDFX_NONE;
    ModSteer_Set(&fight->steer, MOD_STEER_STAND, 0.0f);
    ModMove_Start(&fight->move, fight->steps, 1.0f);
}

// Where its blow goes: whom it aims at (the kit's target: the Elegy's shells, the Stone Mask), on the ground
static void ModMakerFight_Aim(ModMakerFight* fight, PlayState* play, Vec3f* out) {
    f32 y;

    *out = fight->target.pos;
    y = ModBoss_GroundBelow(play, out, 60.0f);
    if (y > BGCHECK_Y_MIN) {
        out->y = y;
    }
}

// Its mouth, hands or blade: in front of its middle
static void ModMakerFight_Mouth(ModMakerFight* fight, Actor* actor, Vec3f* out) {
    ModBoss_Offset(out, &fight->middle, actor->shape.rot.y, fight->radius * 0.8f, 0.0f, 0.0f);
}

/**
 * Link within `range` of its body, `wide` either side of where it faces, and about its height
 */
static s32 ModMakerFight_InFront(ModMakerFight* fight, PlayState* play, Actor* actor, f32 range, s16 wide) {
    Vec3f feet;
    Vec3f chest;
    f32 body = ModBoss_PlayerMark(play, &feet, &chest);
    s16 off = Math_Vec3f_Yaw(&actor->world.pos, &feet) - actor->shape.rot.y;

    return (Math_Vec3f_DistXZ(&actor->world.pos, &feet) < fight->radius + range + body) && (ABS(off) < wide) &&
           (feet.y < actor->world.pos.y + fight->body.raise * fight->body.size + fight->height + 20.0f) &&
           (chest.y > actor->world.pos.y - 30.0f);
}

static void ModMakerFight_Strike(ModMakerFight* fight, PlayState* play, Actor* actor) {
    ModStrike(play, actor, &fight->hit, &actor->world.pos,
              Math_Vec3f_Yaw(&actor->world.pos, &GET_PLAYER(play)->actor.world.pos));
}

static void ModMakerFight_Cry(Actor* actor, u16 own, u16 other) {
    Actor_PlaySfx(actor, (own != 0) ? own : other);
}

// A step's first frame: its tell (a sound and a glint, or the mark where it lands) or its blow's start
static void ModMakerFight_Event(ModMakerFight* fight, PlayState* play, Actor* actor, ModMakerCardRec* card, s32 event) {
    s32 kind = card->kind;
    Vec3f at;

    ModMakerBody_Pose(&fight->body, play, fight->steps[fight->move.step].pose,
                      (event == MAKER_EV_TELL)   ? card->windupAnim
                      : (event == MAKER_EV_BLOW) ? card->blowAnim
                                                 : 0,
                      (event != MAKER_EV_BLOW) || (kind == MAKER_CARD_CHARGE) || (kind == MAKER_CARD_GRAB) ||
                          (kind == MAKER_CARD_SPIN) || (kind == MAKER_CARD_BREATH) || (kind == MAKER_CARD_BEAM) ||
                          (kind == MAKER_CARD_REST) || (kind == MAKER_CARD_RAIN));
    fight->open = (event == MAKER_EV_OPEN) || ((event == MAKER_EV_BLOW) && (kind == MAKER_CARD_REST));
    if (event == MAKER_EV_TELL) {
        ModMakerFight_Cry(actor, fight->body.rec.cryAttack, NA_SE_EN_LAST1_DEMO_BREAK);
        if (kind == MAKER_CARD_SLAM) {
            ModMakerFight_Aim(fight, play, &at);
            ModWarn_Place(&fight->warn, play, &at, CLAMP(fight->radius * 1.5f, 40.0f, 120.0f),
                          card->windup + MAKER_LEAP_FRAMES);
        } else if ((kind != MAKER_CARD_SUMMON) && (kind != MAKER_CARD_REST)) {
            ModGlint(play, actor, &actor->focus.pos);
        }
        return;
    }
    if (event != MAKER_EV_BLOW) {
        return;
    }
    switch (kind) {
        case MAKER_CARD_CHARGE:
        case MAKER_CARD_GRAB:
            // A run at Link along where it faces, for its range: a wall stops it (its opening comes at once)
            ModSteer_Charge(&fight->steer, actor->yawTowardsPlayer, card->speed / 10.0f,
                            CLAMP_MIN(card->range * 10 / card->speed, 1));
            Actor_PlaySfx(actor, NA_SE_EN_STALTU_ROLL);
            break;

        case MAKER_CARD_SWIPE:
            if (card->speed > 0) {
                ModSteer_Charge(&fight->steer, actor->shape.rot.y, card->speed / 10.0f, CLAMP_MIN(card->hold / 2, 2));
            }
            Actor_PlaySfx(actor, NA_SE_EN_IRONNACK_SWING_AXE);
            break;

        case MAKER_CARD_SPIN:
            ModSteer_Set(&fight->steer, MOD_STEER_CHASE, card->speed / 10.0f);
            fight->steer.nearDist = 5.0f;
            break;

        case MAKER_CARD_SLAM:
            // A leap onto where Link stands (somewhere it can stand: else where it is)
            at = fight->warn.centre;
            if (!ModSteer_CanStandAt(play, &fight->steer, &at)) {
                at = actor->world.pos;
            }
            ModSteer_Leap(&fight->steer, actor, &at, MAKER_LEAP_FRAMES, MAKER_LEAP_GRAVITY);
            Actor_PlaySfx(actor, NA_SE_EN_IRONNACK_SWING_AXE);
            break;

        case MAKER_CARD_BEAM:
            ModMakerFight_Mouth(fight, actor, &at);
            ModBossBeam_Fire(&fight->beam, &at, actor->shape.rot.y, Math_Vec3f_Pitch(&at, &fight->target.pos),
                             card->hold, card->range, card->damage);
            break;

        case MAKER_CARD_BURROW:
            ModSteer_Set(&fight->steer, MOD_STEER_BURROW, card->speed / 10.0f);
            fight->steer.nearDist = 10.0f;
            fight->body.hidden = true;
            ModFx_DustRing(play, &actor->world.pos, 10, fight->radius, 3.0f);
            Actor_PlaySfx(actor, NA_SE_EV_EXPLOSION);
            break;

        default:
            break;
    }
}

/**
 * A grab card's blow, each frame: its lunge until it touches Link and takes hold of him (the kit's grab, by Player's
 * own rules for being held), then its hold, his struggling undone by its grip, until it throws or crushes him at the
 * card's hold's end. True when it's over: a miss, he struggled free (counted), or its finish
 */
static s32 ModMakerFight_Grab(ModMakerFight* fight, PlayState* play, Actor* actor, ModMakerCardRec* card) {
    Vec3f hands;
    s32 ev;

    if (fight->grab.holding) {
        // At its hands, in front of it and up off the ground a little
        ModBoss_Offset(&hands, &actor->world.pos, actor->shape.rot.y, fight->steer.radius + 20.0f, 0.0f,
                       fight->height * 0.2f);
        if (!ModGrab_Hold(&fight->grab, play, actor, &hands, actor->shape.rot.y + 0x8000)) {
            // Gone from its hands: struggled free (or freed another way), and it staggers into its opening
            fight->grabsFreed++;
            Actor_PlaySfx(actor, NA_SE_EN_LAST1_DEMO_BREAK);
            return true;
        }
        if (fight->grab.timer < card->hold) {
            return false;
        }
        fight->grabsEnded++;
        if (card->finish == MAKER_FINISH_CRUSH) {
            // A squeeze for its damage, then dropped at its feet
            ModGrab_Hurt(&fight->grab, play, actor, card->damage);
            ModGrab_Throw(&fight->grab, play, actor, actor->shape.rot.y, 0.0f, 0.0f, 0);
            ModBoss_Quake(actor, play, 3, 8);
        } else {
            // Thrown along where it faces, the damage as he lands
            ModGrab_Throw(&fight->grab, play, actor, actor->shape.rot.y, MAKER_THROW_SPEED, MAKER_THROW_LIFT,
                          card->damage);
        }
        Actor_PlaySfx(actor, NA_SE_EN_IRONNACK_SWING_AXE);
        return true;
    }
    ev = ModSteer_Update(&fight->steer, play, actor, &fight->target.pos);
    if (ModBoss_PlayerTouches(play, &fight->middle, fight->steer.radius + 20.0f) &&
        ModGrab_Try(&fight->grab, play, actor)) {
        // Taken: it stands and holds him for the card's hold
        fight->grabs++;
        actor->speed = 0.0f;
        ModSteer_Set(&fight->steer, MOD_STEER_STAND, 0.0f);
        Actor_PlaySfx(actor, NA_SE_EN_DEKU_ATTACK);
        return false;
    }
    return (ev & MOD_STEER_EV_WALL) || (fight->steer.mode != MOD_STEER_CHARGE);
}

// Its shots: one after another at whom it aims, or all at once, side by side or all the way round it
static s32 ModMakerFight_Volley(ModMakerFight* fight, PlayState* play, Actor* actor, ModMakerCardRec* card) {
    s32 stream = card->finish == MAKER_SPREAD_STREAM;
    Vec3f from;
    Vec3f at;
    s16 yaw;
    s16 pitch;
    s32 i;

    if ((stream && ((fight->actTimer % MAKER_SHOT_EVERY) != 1)) || (!stream && (fight->actTimer != 1))) {
        return false;
    }
    from = fight->middle;
    ModMakerFight_Aim(fight, play, &at);
    at.y += 30.0f;
    yaw = Math_Vec3f_Yaw(&from, &at);
    pitch = Math_Vec3f_Pitch(&from, &at);
    for (i = 0; i < (stream ? 1 : card->count); i++) {
        s16 turn = stream ? (((fight->actTimer / MAKER_SHOT_EVERY) % 3) - 1) * 0x500
                   : (card->finish == MAKER_SPREAD_FAN)
                       ? (i * 0xA00) - (card->count - 1) * 0x500
                       : (s16)((0x10000 / card->count) * i);

        ModBossShots_Fire(&fight->shots, &from, yaw + turn, pitch, card->speed / 10.0f, card->range * 10 / card->speed,
                          card->damage, 6.0f);
    }
    Actor_PlaySfx(actor, NA_SE_EN_DEKU_ATTACK);
    return false;
}

// Its adds round it, as many as fit (its most at once, the kit's tracking), once their object's in
static void ModMakerFight_Summon(ModMakerFight* fight, PlayState* play, Actor* actor, ModMakerCardRec* card) {
    Vec3f pos;
    s16 yaw;
    s32 i;

    if (!ModBoss_ObjectReady(play, card->objectId) && (card->objectId > GAMEPLAY_DANGEON_KEEP)) {
        ModBoss_RequestObject(play, card->objectId);
        return;
    }
    for (i = 0; i < card->count; i++) {
        if (ModBossMinions_Update(&fight->minions, play) >= MAKER_ADDS_MAX) {
            break;
        }
        yaw = actor->shape.rot.y + (0x10000 / card->count) * i + 0x2000;
        pos.x = actor->world.pos.x + Math_SinS(yaw) * card->range;
        pos.y = actor->world.pos.y + 40.0f;
        pos.z = actor->world.pos.z + Math_CosS(yaw) * card->range;
        if (!ModSteer_CanStandAt(play, &fight->steer, &pos)) {
            pos = actor->world.pos;
            pos.y += 40.0f;
        }
        ModBossMinions_Spawn(&fight->minions, play, actor, card->actorId, &pos, yaw, card->params);
    }
    Actor_PlaySfx(actor, NA_SE_EN_ANSATSUSYA_LAUGH);
}

/**
 * Gone in a puff and back somewhere it can stand, about `range` from Link, facing him
 */
static void ModMakerFight_Vanish(ModMakerFight* fight, PlayState* play, Actor* actor, ModMakerCardRec* card) {
    s32 t = (fight->actTimer - 1) % (card->hold + 12);
    Vec3f pos;
    s16 yaw;
    s32 i;

    if (t == 0) {
        ModFx_Vanish(play, &fight->middle, 0.0f, true);
        fight->body.hidden = true;
        return;
    }
    if (t != card->hold) {
        return;
    }
    yaw = Rand_ZeroOne() * 0x10000;
    for (i = 0; i < 12; i++) {
        pos.x = fight->target.pos.x + Math_SinS(yaw) * card->range;
        pos.y = fight->target.pos.y + 20.0f;
        pos.z = fight->target.pos.z + Math_CosS(yaw) * card->range;
        if (ModSteer_CanStandAt(play, &fight->steer, &pos)) {
            actor->world.pos = actor->prevPos = pos;
            break;
        }
        yaw += 0x10000 / 12;
    }
    actor->shape.rot.y = actor->world.rot.y = Math_Vec3f_Yaw(&actor->world.pos, &fight->target.pos);
    fight->body.hidden = false;
    pos = actor->world.pos;
    pos.y += fight->height * 0.5f;
    ModFx_Vanish(play, &pos, 0.0f, false);
}

/**
 * Each frame of a card's blow. True when it's over before its time (a charge into a wall, a leap landed, a grab ended)
 */
static s32 ModMakerFight_Blow(ModMakerFight* fight, PlayState* play, Actor* actor, ModMakerCardRec* card) {
    Vec3f at;
    s32 ev;

    fight->actTimer++;
    switch (card->kind) {
        case MAKER_CARD_CHARGE:
            ev = ModSteer_Update(&fight->steer, play, actor, &fight->target.pos);
            if (ModBoss_PlayerTouches(play, &fight->middle, fight->steer.radius + 10.0f)) {
                ModStrike(play, actor, &fight->hit, &actor->world.pos, actor->world.rot.y);
            }
            return (ev & MOD_STEER_EV_WALL) || (fight->steer.mode != MOD_STEER_CHARGE);

        case MAKER_CARD_SWIPE:
            ModSteer_Update(&fight->steer, play, actor, &fight->target.pos);
            if ((fight->actTimer * 3 >= card->hold) && (fight->actTimer * 3 <= card->hold * 2) &&
                ModMakerFight_InFront(fight, play, actor, card->range, MAKER_FIGHT_WIDE)) {
                ModMakerFight_Strike(fight, play, actor);
            }
            return false;

        case MAKER_CARD_SPIN:
            ModSteer_Update(&fight->steer, play, actor, &fight->target.pos);
            fight->body.turn += 0x1C00;
            if ((fight->actTimer % 8) == 1) {
                Actor_PlaySfx(actor, NA_SE_EN_IRONNACK_SWING_AXE);
            }
            if (ModMakerFight_InFront(fight, play, actor, card->range, 0x7FFF)) {
                ModMakerFight_Strike(fight, play, actor);
            }
            return false;

        case MAKER_CARD_BEAM:
            // Turned after him slower than he runs
            Math_StepToS(&actor->shape.rot.y, Math_Vec3f_Yaw(&actor->world.pos, &fight->target.pos), 0x50);
            actor->world.rot.y = actor->shape.rot.y;
            ModMakerFight_Mouth(fight, actor, &at);
            ModBossBeam_Aim(&fight->beam, &at, actor->shape.rot.y, fight->beam.pitch);
            return false;

        case MAKER_CARD_BREATH:
            Math_StepToS(&actor->shape.rot.y, Math_Vec3f_Yaw(&actor->world.pos, &fight->target.pos), 0x90);
            actor->world.rot.y = actor->shape.rot.y;
            if ((fight->actTimer % 6) == 1) {
                Actor_PlaySfx(actor, NA_SE_EV_FIRE_PILLAR - SFX_FLAG);
            }
            // (It reaches its whole length in its first frames)
            if (ModMakerFight_InFront(fight, play, actor, MIN(card->range, fight->actTimer * 30), 0x1400)) {
                ModMakerFight_Strike(fight, play, actor);
            }
            if ((card->element == MAKER_ELEMENT_FIRE) && ((fight->actTimer % 12) == 11)) {
                ModBoss_Offset(&at, &actor->world.pos, actor->shape.rot.y,
                               fight->radius + card->range * (0.4f + 0.5f * Rand_ZeroOne()), 0.0f, 0.0f);
                ModHazards_Fire(&fight->hazards, &at, 35.0f, 50, card->damage / 2);
            }
            return false;

        case MAKER_CARD_RAIN:
            if ((fight->actTimer % MAKER_ROCK_EVERY) != 1 ||
                (fight->actTimer / MAKER_ROCK_EVERY >= card->count)) {
                return false;
            }
            ModMakerFight_Aim(fight, play, &at);
            // The first where he stands, the rest about him
            if (fight->actTimer > 1) {
                s16 yaw = Rand_ZeroOne() * 0x10000;
                f32 far = Rand_ZeroOne() * card->range;

                at.x += Math_SinS(yaw) * far;
                at.z += Math_CosS(yaw) * far;
            }
            if (card->element == MAKER_ELEMENT_SHOCK) {
                ModBossBolts_Call(&fight->bolts, play, &at, MAKER_ROCK_FALLS, card->damage);
            } else {
                ModHazards_Rock(&fight->hazards, &at, 40.0f, MAKER_ROCK_FALLS, card->damage);
            }
            if (fight->actTimer == 1) {
                ModBoss_Quake(actor, play, 3, 20);
            }
            return false;

        case MAKER_CARD_ORBS:
            if ((fight->actTimer % MAKER_ORB_EVERY) != 1) {
                return false;
            }
            ModMakerFight_Mouth(fight, actor, &at);
            {
                Vec3f velocity;
                s16 yaw = Math_Vec3f_Yaw(&at, &fight->target.pos);

                velocity.x = Math_SinS(yaw) * card->speed / 10.0f;
                velocity.y = 0.0f;
                velocity.z = Math_CosS(yaw) * card->speed / 10.0f;
                ModBossOrbs_Fire(&fight->orbs, &at, &velocity, 1500 / card->speed + 60, card->damage);
            }
            fight->ball.rally = card->grip;
            Actor_PlaySfx(actor, NA_SE_EN_DEKU_ATTACK);
            return false;

        case MAKER_CARD_BURROW:
            if (fight->actTimer > card->hold) {
                return true;
            }
            ModSteer_Update(&fight->steer, play, actor, &fight->target.pos);
            if (((fight->actTimer > 15) &&
                 (Math_Vec3f_DistXZ(&actor->world.pos, &fight->target.pos) < 30.0f)) ||
                (fight->actTimer == card->hold)) {
                // Up out of the ground
                ModSteer_Set(&fight->steer, MOD_STEER_STAND, 0.0f);
                ModSteer_Update(&fight->steer, play, actor, &fight->target.pos);
                actor->speed = 0.0f;
                fight->body.hidden = false;
                ModFx_DustRing(play, &actor->world.pos, 14, fight->radius + 10.0f, 6.0f);
                ModBoss_Quake(actor, play, 5, 10);
                Actor_PlaySfx(actor, NA_SE_EV_EXPLOSION);
                if (ModMakerFight_InFront(fight, play, actor, card->range - fight->radius, 0x7FFF)) {
                    ModMakerFight_Strike(fight, play, actor);
                }
                fight->actTimer = card->hold;
            }
            return false;

        case MAKER_CARD_SLAM:
            ev = ModSteer_Update(&fight->steer, play, actor, &fight->warn.centre);
            if (!(ev & MOD_STEER_EV_LANDED)) {
                return false;
            }
            // Down: its shockwave along the ground from where it landed (jump it), and the ground shakes
            MODWARN_CLEAR(&fight->warn);
            ModHazards_Ring(&fight->hazards, &actor->world.pos, card->speed / 10.0f, card->range, card->damage);
            ModBoss_Quake(actor, play, 6, 12);
            Actor_PlaySfx(actor, NA_SE_EV_EXPLOSION);
            return true;

        case MAKER_CARD_GRAB:
            return ModMakerFight_Grab(fight, play, actor, card);

        case MAKER_CARD_VOLLEY:
            return ModMakerFight_Volley(fight, play, actor, card);

        case MAKER_CARD_VANISH:
            ModMakerFight_Vanish(fight, play, actor, card);
            return false;

        case MAKER_CARD_SUMMON:
            if (fight->actTimer == 1) {
                ModMakerFight_Summon(fight, play, actor, card);
            }
            return false;

        default:
            return false;
    }
}

/**
 * The card in play, a frame on. False once it's over
 */
static s32 ModMakerFight_Card(ModMakerFight* fight, PlayState* play, Actor* actor) {
    ModMakerCardRec* card = &fight->cards[fight->card];
    const ModBossStep* step = ModMove_Update(&fight->move, actor);
    Vec3f from;

    if (fight->grab.holding && ((step == NULL) || (step->event != MAKER_EV_BLOW))) {
        // (A grab's hold never outlasts its blow)
        ModGrab_Release(&fight->grab, play, actor);
    }
    if (step == NULL) {
        ModMakerFight_Stop(fight, play, actor);
        return false;
    }
    if (fight->move.event != 0) {
        ModMakerFight_Event(fight, play, actor, card, fight->move.event);
    }
    if ((step->event == MAKER_EV_TELL) && (card->kind == MAKER_CARD_BEAM)) {
        // Its sight: where the beam will go
        ModMakerFight_Mouth(fight, actor, &from);
        ModBossBeam_Sight(&fight->beam, &from, actor->shape.rot.y, Math_Vec3f_Pitch(&from, &fight->target.pos));
    }
    if ((step->event == MAKER_EV_BLOW) &&
        (ModMakerFight_Blow(fight, play, actor, card) || (fight->move.timer <= 0))) {
        // Over (or before its time): its opening at once
        fight->move.timer = 0;
        actor->speed = 0.0f;
        fight->body.turn = 0;
        if (fight->body.hidden) {
            fight->body.hidden = false;
        }
        ModSteer_Set(&fight->steer, MOD_STEER_STAND, 0.0f);
    }
    return true;
}

// Knocked down: whatever it was doing dropped, open to every blow for a while
static void ModMakerFight_Down(ModMakerFight* fight, PlayState* play, Actor* actor) {
    ModMakerFight_Stop(fight, play, actor);
    fight->down = MAKER_DOWN_FRAMES;
    fight->downs++;
    actor->speed = 0.0f;
    ModMakerBody_Pose(&fight->body, play, MAKER_POSE_DOWN, 0, false);
    ModMakerFight_Cry(actor, fight->body.rec.cryHurt, NA_SE_EN_LAST1_DEMO_BREAK);
}

/**
 * Its balls: one Link strikes with his blade or the Mirror Shield flies back at it; it strikes it back in turn (his to
 * strike again, faster), until it lands and knocks it down
 */
static void ModMakerFight_Balls(ModMakerFight* fight, PlayState* play, Actor* actor) {
    ModMakerBall* ball = &fight->ball;
    Vec3f velocity;
    Vec3f chest;
    f32 dist;
    f32 speed;
    s32 i;

    for (i = 0; (i < MOD_BOSS_ORBS_MAX) && (ball->timer == 0); i++) {
        ModBossOrb* orb = &fight->orbs.orb[i];

        if ((orb->timer > 0) &&
            ModBoss_PlayerDeflects(play, &orb->pos, 55.0f, MOD_DEFLECT_SWORD | MOD_DEFLECT_MIRROR)) {
            ball->pos = orb->pos;
            ball->speed = CLAMP_MAX(1.3f * sqrtf(SQ(orb->velocity.x) + SQ(orb->velocity.y) + SQ(orb->velocity.z)), 28.0f);
            ball->timer = 100;
            orb->timer = 0;
            Actor_PlaySfx(&GET_PLAYER(play)->actor, NA_SE_IT_SHIELD_REFLECT_MG);
        }
    }
    ModBossOrbs_Update(&fight->orbs, play, actor, 0.12f);
    if (ball->timer == 0) {
        return;
    }
    ball->timer--;
    dist = Math_Vec3f_DistXYZ(&ball->pos, &fight->middle);
    if (dist > fight->radius + ball->speed) {
        ball->pos.x += (fight->middle.x - ball->pos.x) / dist * ball->speed;
        ball->pos.y += (fight->middle.y - ball->pos.y) / dist * ball->speed;
        ball->pos.z += (fight->middle.z - ball->pos.z) / dist * ball->speed;
        return;
    }
    ball->timer = 0;
    if ((ball->rally > 0) && (fight->down == 0)) {
        ball->rally--;
        chest = GET_PLAYER(play)->actor.world.pos;
        chest.y += 30.0f;
        dist = CLAMP_MIN(Math_Vec3f_DistXYZ(&ball->pos, &chest), 1.0f);
        speed = CLAMP_MAX(ball->speed * 1.1f, 26.0f);
        velocity.x = (chest.x - ball->pos.x) / dist * speed;
        velocity.y = (chest.y - ball->pos.y) / dist * speed;
        velocity.z = (chest.z - ball->pos.z) / dist * speed;
        i = ModBossOrbs_Fire(&fight->orbs, &ball->pos, &velocity, 120, fight->hit.damage);
        fight->body.pose = MAKER_POSES;
        ModMakerBody_Pose(&fight->body, play, MAKER_POSE_ATTACK, 0, false);
        Actor_PlaySfx(actor, NA_SE_EN_IRONNACK_SWING_AXE);
        return;
    }
    fight->returned++;
    ModBossOrbs_Burst(play, &ball->pos);
    ModMakerFight_Down(fight, play, actor);
}

/**
 * Every frame of its fight: whom it aims at, its adds, what it's put out, and its time knocked down. True while it's
 * down (it does nothing else)
 */
static s32 ModMakerFight_Update(ModMakerFight* fight, PlayState* play, Actor* actor, f32 sight) {
    ModTarget_Update(&fight->target, play, actor, sight);
    ModBossMinions_Update(&fight->minions, play);
    ModBossShots_Update(&fight->shots, play, actor);
    ModHazards_Update(&fight->hazards, play, actor);
    ModWarn_Update(&fight->warn);
    ModBossBeam_Update(&fight->beam, play, actor);
    ModBossBolts_Update(&fight->bolts, play, actor);
    ModMakerFight_Balls(fight, play, actor);
    DECR(fight->downWait);
    if (fight->down == 0) {
        return false;
    }
    fight->down--;
    if (fight->down == 0) {
        fight->downWait = MAKER_DOWN_AGAIN;
        return false;
    }
    actor->speed = 0.0f;
    return true;
}

/**
 * The weapon group a blow came from (MAKER_WEAPON_*)
 */
static s32 ModMakerFight_Weapon(ModBossHurt* hurt) {
    if (MODBOSS_SRC_IS_BLADE(hurt->source) || (hurt->source == MOD_SRC_BEAM)) {
        return MAKER_WEAPON_BLADE;
    }
    switch (hurt->source) {
        case MOD_SRC_ARROW:
            return MAKER_WEAPON_ARROW;
        case MOD_SRC_FIRE_ARROW:
            return MAKER_WEAPON_ARROW | MAKER_WEAPON_FIRE;
        case MOD_SRC_ICE_ARROW:
            return MAKER_WEAPON_ARROW | MAKER_WEAPON_ICE;
        case MOD_SRC_LIGHT_ARROW:
            return MAKER_WEAPON_ARROW | MAKER_WEAPON_LIGHT;
        case MOD_SRC_MIRROR:
            return MAKER_WEAPON_LIGHT;
        case MOD_SRC_NUT:
            return MAKER_WEAPON_NUT;
        case MOD_SRC_EXPLOSION:
        case MOD_SRC_KEG:
            return MAKER_WEAPON_BOMB;
        case MOD_SRC_GORON:
            return MAKER_WEAPON_GORON;
        case MOD_SRC_ZORA:
        case MOD_SRC_BARRIER:
            return MAKER_WEAPON_ZORA;
        case MOD_SRC_DEKU:
            return MAKER_WEAPON_DEKU;
        case MOD_SRC_HOOKSHOT:
            return MAKER_WEAPON_HOOKSHOT;
        default:
            return MAKER_WEAPON_OTHER;
    }
}

/**
 * Whether a blow that landed hurts it: by what may, and its armour (a clang and sparks if not); and knocks it down if
 * it's one that does, whatever its armour
 */
static s32 ModMakerFight_Takes(ModMakerFight* fight, PlayState* play, Actor* actor, ModBossHurt* hurt) {
    ModMakerTough* tough = &fight->tough;
    s32 weapon = ModMakerFight_Weapon(hurt);
    s32 open = fight->open || (fight->down > 0);
    s32 takes = (tough->hurts == 0) || (tough->hurts & weapon);
    s16 off = actor->yawTowardsPlayer - actor->shape.rot.y;

    if ((tough->stuns & weapon) && (fight->down == 0) && (fight->downWait == 0)) {
        ModMakerFight_Down(fight, play, actor);
        // (What knocks it down doesn't hurt an armoured one too)
        if (tough->armour != MAKER_ARMOUR_NONE) {
            return false;
        }
    }
    switch (tough->armour) {
        case MAKER_ARMOUR_OPENING:
            takes = takes && open;
            break;
        case MAKER_ARMOUR_DOWN:
            takes = takes && (fight->down > 0);
            break;
        case MAKER_ARMOUR_FRONT:
            takes = takes && (open || (ABS(off) > 0x4000));
            break;
        default:
            break;
    }
    if (!takes) {
        fight->clangs++;
        CollisionCheck_SpawnShieldParticles(play, &hurt->pos);
        Actor_PlaySfx(actor, NA_SE_IT_SHIELD_BOUND);
    }
    return takes;
}

/**
 * Once an update, after its actor's moved: its body's middle and its lock-on's place, and its poses' frames
 */
static void ModMakerFight_Move(ModMakerFight* fight, PlayState* play, Actor* actor) {
    ModMakerBody_Update(&fight->body, play, actor, fight->open || (fight->down > 0));
    fight->middle = actor->world.pos;
    fight->middle.y += fight->body.raise * fight->body.size + fight->height * 0.5f;
    actor->focus.pos = fight->middle;
    actor->focus.pos.y += fight->height * 0.3f;
}

// The breath's flames, out from its mouth, each bigger the further it's gone
static void ModMakerFight_DrawBreath(ModMakerFight* fight, PlayState* play, Actor* actor, ModMakerCardRec* card) {
    Vec3f mouth;
    Vec3f pos;
    f32 far;
    s32 i;

    ModMakerFight_Mouth(fight, actor, &mouth);
    for (i = 0; i < 9; i++) {
        far = ((fight->actTimer * 14 + i * card->range / 9) % card->range);
        if (far > fight->actTimer * 30) {
            continue;
        }
        pos.x = mouth.x + Math_SinS(actor->shape.rot.y + Math_SinS(i * 0x3300 + fight->actTimer * 0x700) * 0x700) * far;
        pos.y = mouth.y + (actor->world.pos.y + 15.0f - mouth.y) * (far / card->range);
        pos.z = mouth.z + Math_CosS(actor->shape.rot.y + Math_SinS(i * 0x3300 + fight->actTimer * 0x700) * 0x700) * far;
        ModFx_DrawFlame(play, &pos, 0.01f + 0.03f * far / card->range, sMakerPrim[card->element],
                        sMakerEnv[card->element], fight->actTimer + i * 7);
    }
}

static void ModMakerFight_Draw(ModMakerFight* fight, PlayState* play, Actor* actor, f32 fade) {
    u8* prim = sMakerPrim[fight->element];
    u8* env = sMakerEnv[fight->element];
    s32 i;

    ModMakerBody_Draw(&fight->body, play, actor, fade);
    // What it's put out, in its element's colours (the kits' own colours are this overlay's to set)
    for (i = 0; i < 3; i++) {
        sModHazardPrim[i] = sOrbPrim[i] = prim[i];
        sModHazardEnv[i] = sOrbEnv[i] = env[i];
    }
    ModWarn_Draw(&fight->warn, play);
    ModHazards_Draw(&fight->hazards, play);
    ModBossShots_Draw(&fight->shots, play, prim[0], prim[1], prim[2]);
    ModBossBeam_Draw(&fight->beam, play, prim[0], prim[1], prim[2]);
    ModBossOrbs_Draw(&fight->orbs, play);
    ModBossBolts_Draw(&fight->bolts, play);
    if (fight->ball.timer > 0) {
        ModFx_DrawFlame(play, &fight->ball.pos, 0.02f, prim, env, fight->ball.timer);
    }
    if ((fight->card >= 0) && (fight->move.step == 1) && (fight->cards[fight->card].kind == MAKER_CARD_BREATH)) {
        ModMakerFight_DrawBreath(fight, play, actor, &fight->cards[fight->card]);
    }
}

#endif
