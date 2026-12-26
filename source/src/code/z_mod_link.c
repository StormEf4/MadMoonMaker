/*
 * File: z_mod_link.c
 * Description: Mod: whether Link can do something now, his seat and the vehicles' registry, and his colour filter
 * owned (see mod_link.h; his movement requests, contacts and dash are z_mod_link_move.c's)
 */

#include "global.h"
#include "mod_link.h"
#include "mod_boss.h"
#include "mod_input.h"
#include "mod_actor.h"
#include "mod_ability.h"
#include "mod_vehicle.h"

// Player's driving action's functions, handed over by Player_Init (ModHooks_PlayerInit): the seat's. Not static: the
// vehicle kit (src/kit/mod_vehicle.inc.c) seats him through it (ModLink_Seat)
void (*gModLinkSeat)(PlayState* play, Player* player, Actor* vehicle) = NULL;
static s32 (*sSeated)(Player* player) = NULL;

void ModLink_OnPlayerInit(void (*seat)(PlayState* play, Player* player, Actor* vehicle), s32 (*seated)(Player* player)) {
    gModLinkSeat = seat;
    sSeated = seated;
}

// Link seated (ModLink_Seat) is the vehicle kit's, src/kit/mod_vehicle.inc.c

s32 ModLink_Seated(Player* player) {
    return (sSeated != NULL) && sSeated(player);
}

// ---------------------------------------------------------------------------------------------------------------------
// The vehicle kit's registry (mod_vehicle.h): which vehicle has Link, and each vehicle's line

// Each vehicle's line. The first line is a seat's with no vehicle known
static const ModVehicleLine sVehicles[] = {
    // (Not a vehicle: C89 wants the table to hold one line, and no actor is ACTOR_ID_MAX)
    { ACTOR_ID_MAX, MODVEHICLE_ANY_PARAMS, MOD_ABILITY_POWER, MOD_POWER_DRIVING, ITEM_NONE, 0, 0 },
};

// Not static: the vehicle kit (src/kit/mod_vehicle.inc.c) puts him in and out (ModVehicle_Enter, _Leave) and takes an
// eject (ModVehicle_TakeEject)
Actor* gModVehicle = NULL; // The vehicle that has Link (ModVehicle_Enter), or NULL
u8 gModVehicleEject = false; // Someone wants him out of it (ModVehicle_Eject)

// The body taking Link's blows (mod_vehicle.h): its vehicle's while that vehicle has him (gone with him out of it). Not
// static: the play test writes a blow into it (route_parts/fallen_colossus.py), as ModVehicle_Strike would note one
ModVehicleBody gModVehicleBody;

void ModVehicle_OnSceneStart(PlayState* play) {
    gModVehicle = NULL;
    gModVehicleEject = false;
    gModVehicleBody.vehicle = NULL;
}

// Link in and out of a vehicle (ModVehicle_Enter, _Leave) and an eject taken (ModVehicle_TakeEject) are the vehicle
// kit's, src/kit/mod_vehicle.inc.c

s32 ModVehicle_Driving(void) {
    return gModVehicle != NULL;
}

Actor* ModVehicle_Current(PlayState* play) {
    return gModVehicle;
}

const ModVehicleLine* ModVehicle_LineOf(Actor* vehicle) {
    s32 i;

    for (i = 0; (vehicle != NULL) && (i < ARRAY_COUNT(sVehicles)); i++) {
        if ((sVehicles[i].actorId == vehicle->id) &&
            ((sVehicles[i].params == MODVEHICLE_ANY_PARAMS) || (sVehicles[i].params == vehicle->params))) {
            return &sVehicles[i];
        }
    }
    return &sVehicles[0];
}

const ModVehicleLine* ModVehicle_Line(Player* player) {
    return (gModVehicle != NULL) ? ModVehicle_LineOf(gModVehicle) : NULL;
}

void ModVehicle_Eject(void) {
    gModVehicleEject = true;
}

void ModVehicle_SetBody(PlayState* play, Actor* vehicle, f32 radius, f32 height, f32 chestUp, u32 flags) {
    ModVehicleBody* body = &gModVehicleBody;

    // Only the vehicle that has him: a new one starts with no blows on it
    if (vehicle != gModVehicle) {
        return;
    }
    if (body->vehicle != vehicle) {
        body->struck = 0;
    }
    body->vehicle = vehicle;
    body->frame = play->gameplayFrames;
    body->base = vehicle->world.pos;
    body->radius = radius;
    body->height = height;
    body->chestUp = chestUp;
    body->flags = flags;
}

ModVehicleBody* ModVehicle_Body(PlayState* play) {
    ModVehicleBody* body = &gModVehicleBody;

    if ((body->vehicle == NULL) || (body->vehicle != gModVehicle) || ((play->gameplayFrames - body->frame) > 1)) {
        return NULL;
    }
    return body;
}

s32 ModVehicle_Strike(PlayState* play, s32 damage, s32 react, f32 knockback, s16 yaw, u32 flags) {
    ModVehicleBody* body = ModVehicle_Body(play);

    if ((body == NULL) || (body->flags & MODVEHICLE_BODY_SAFE)) {
        return false;
    }
    // The hardest since it last took them
    if ((body->struck == 0) || (damage > body->blowDamage) ||
        ((damage == body->blowDamage) && (knockback > body->blowKnockback))) {
        body->blowYaw = yaw;
        body->blowDamage = damage;
        body->blowReact = react;
        body->blowKnockback = knockback;
        body->blowFlags = flags;
    }
    if (body->struck < 0xFF) {
        body->struck++;
    }
    return true;
}

s32 ModVehicle_TakeBlow(Actor* vehicle, ModVehicleBlow* out) {
    ModVehicleBody* body = &gModVehicleBody;

    if ((body->vehicle != vehicle) || (body->struck == 0)) {
        return false;
    }
    body->struck = 0;
    out->yaw = body->blowYaw;
    out->damage = body->blowDamage;
    out->react = body->blowReact;
    out->knockback = body->blowKnockback;
    out->flags = body->blowFlags;
    return true;
}

// A blow of Link's (ModLink_Blow): its cylinder, put up again for each blow, and the actor it was put round and when.
// Two cylinders in turn: the actor reads the element that struck it (acHitElem: its damage and bits) in its own update
// the frame after, which comes after Player's, where the next blow is put up; in one cylinder that next blow would be
// what it read (the squash's sword blow read as the nut that followed it: no red flash, no damage)
static ColliderCylinder sBlows[2];
static u8 sBlowNow; // sBlows[]: the last put up
static ColliderCylinderInit sBlowInit = {
    { COL_MATERIAL_NONE, AT_ON | AT_TYPE_PLAYER, AC_NONE, OC1_NONE, OC2_NONE, COLSHAPE_CYLINDER },
    { ELEM_MATERIAL_UNK2, { 0, 0, 0 }, { 0, 0, 0 }, ATELEM_ON | ATELEM_SFX_NORMAL, ACELEM_NONE, OCELEM_NONE },
    { 0, 0, 0, { 0, 0, 0 } },
};
static Actor* sBlowActor; // Compared, never read
static u32 sBlowFrame;

void ModLink_OnSceneStart(PlayState* play) {
    ModVehicle_OnSceneStart(play);
    sBlowActor = NULL;
}

s32 ModLink_Blow(PlayState* play, Actor* actor, u32 dmgFlags, s32 damage) {
    Player* player = GET_PLAYER(play);
    ColliderCylinder* blow;

    if ((player == NULL) || ModBoss_TimeStopped() || !ModActor_Alive(play, actor, -1) ||
        ((sBlowActor != NULL) && (sBlowFrame == play->gameplayFrames))) {
        return false;
    }
    // Set again for each blow (Link's actor this scene's), round the actor's body as its last update left it, in the
    // cylinder last frame's blow isn't in (one a frame: that one's still being read)
    sBlowNow ^= 1;
    blow = &sBlows[sBlowNow];
    Collider_InitAndSetCylinder(play, blow, &player->actor, &sBlowInit);
    blow->elem.atDmgInfo.dmgFlags = dmgFlags;
    blow->elem.atDmgInfo.damage = damage;
    blow->dim.radius = MAX(actor->colChkInfo.cylRadius, 20) + 10;
    blow->dim.height = MAX(actor->colChkInfo.cylHeight, 30) + 30;
    blow->dim.yShift = actor->colChkInfo.cylYShift - 10;
    Math_Vec3f_ToVec3s(&blow->dim.pos, &actor->world.pos);
    blow->base.atFlags &= ~AT_HIT;
    CollisionCheck_SetAT(play, &play->colChkCtx, &blow->base);
    sBlowActor = actor;
    sBlowFrame = play->gameplayFrames;
    return true;
}

s32 ModLink_BlowLanded(PlayState* play, Actor* actor) {
    ColliderCylinder* blow = &sBlows[sBlowNow];

    return (actor != NULL) && (sBlowActor == actor) && (blow->base.atFlags & AT_HIT) && (blow->base.at == actor);
}

void ModLink_Forget(PlayState* play, Actor* actor) {
    Player* player = GET_PLAYER(play);

    if ((player == NULL) || (actor == NULL)) {
        return;
    }
    if (player->focusActor == actor) {
        Player_ReleaseLockOn(player);
    }
    // A talk it offered this very frame: Player would start it next frame, and never finish
    if (player->talkActor == actor) {
        player->talkActor = NULL;
        player->talkActorDistance = FLT_MAX;
        player->exchangeItemAction = PLAYER_IA_NONE;
    }
    if (player->ocarinaInteractionActor == actor) {
        player->ocarinaInteractionActor = NULL;
    }
}

void ModLink_RefuseTalk(PlayState* play, Actor* actor) {
    Player* player = GET_PLAYER(play);

    if ((player != NULL) && (player->talkActor == actor) && !(player->actor.flags & ACTOR_FLAG_TALK)) {
        player->talkActor = NULL;
        player->talkActorDistance = FLT_MAX;
        player->exchangeItemAction = PLAYER_IA_NONE;
    }
}

void ModLink_PassFocus(PlayState* play, Actor* from, Actor* to) {
    Player* player = GET_PLAYER(play);

    if ((player == NULL) || (from == NULL) || (player->focusActor != from)) {
        return;
    }
    if (to == NULL) {
        Player_ReleaseLockOn(player);
    } else {
        player->focusActor = to;
    }
}

void ModLink_DropLockOn(PlayState* play) {
    Player* player = GET_PLAYER(play);

    if (player == NULL) {
        return;
    }
    Player_ClearZTargeting(player);
    player->zTargetActiveTimer = 0;
}

s32 ModLink_CanAct(PlayState* play, u32 needs) {
    Player* player = GET_PLAYER(play);

    if ((needs & MOD_LINK_NO_CUTSCENE) && (Play_InCsMode(play) || (player->csAction != PLAYER_CSACTION_NONE))) {
        return false;
    }
    if ((needs & MOD_LINK_NOT_IN_CS_MODE) && Player_InCsMode(play)) {
        return false;
    }
    if ((needs & MOD_LINK_NO_TEXT) && (Message_GetState(&play->msgCtx) != TEXT_STATE_NONE)) {
        return false;
    }
    if ((needs & MOD_LINK_NO_TEXT_BOX) && (Message_GetState(&play->msgCtx) != TEXT_STATE_NONE) &&
        ((play->msgCtx.msgMode < MSGMODE_SCENE_TITLE_CARD_FADE_IN_BACKGROUND) ||
         (play->msgCtx.msgMode > MSGMODE_SCENE_TITLE_CARD_FADE_OUT_BACKGROUND))) {
        return false;
    }
    if ((needs & MOD_LINK_NOT_TALKING) && (player->stateFlags1 & PLAYER_STATE1_TALKING)) {
        return false;
    }
    if ((needs & MOD_LINK_NOT_CARRYING) && (player->stateFlags1 & PLAYER_STATE1_CARRYING_ACTOR)) {
        return false;
    }
    if ((needs & MOD_LINK_ALIVE) && (player->stateFlags1 & PLAYER_STATE1_DEAD)) {
        return false;
    }
    if ((needs & MOD_LINK_NOT_SWIMMING) && (player->stateFlags1 & PLAYER_STATE1_8000000)) {
        return false;
    }
    if ((needs & MOD_LINK_NOT_EPONA) && (player->stateFlags1 & PLAYER_STATE1_800000)) {
        return false;
    }
    if ((needs & MOD_LINK_HAS_CONTROLS) && (player->stateFlags1 & PLAYER_STATE1_20)) {
        return false;
    }
    if ((needs & MOD_LINK_ON_GROUND) && !(player->actor.bgCheckFlags & BGCHECKFLAG_GROUND)) {
        return false;
    }
    if ((needs & MOD_LINK_HUMAN) && (player->transformation != PLAYER_FORM_HUMAN)) {
        return false;
    }
    if ((needs & MOD_LINK_HUMAN_OR_FIERCE_DEITY) && (player->transformation != PLAYER_FORM_HUMAN) &&
        (player->transformation != PLAYER_FORM_FIERCE_DEITY)) {
        return false;
    }
    if ((needs & MOD_LINK_A_FREE) && ModInput_TakenOver(BTN_A)) {
        return false;
    }
    if ((needs & MOD_LINK_NOT_DRIVING) && ModVehicle_Driving()) {
        return false;
    }
    if ((needs & MOD_LINK_NO_FIGHT) && ModBoss_FightOn()) {
        return false;
    }
    if ((needs & MOD_LINK_TIME_MOVES) && ModBoss_TimeStopped()) {
        return false;
    }
    if ((needs & MOD_LINK_NO_TRANSITION) &&
        ((play->transitionTrigger != TRANS_TRIGGER_OFF) || (play->transitionMode != TRANS_MODE_OFF))) {
        return false;
    }
    if ((needs & MOD_LINK_NOT_GRABBED) && (player->stateFlags2 & PLAYER_STATE2_80)) {
        return false;
    }
    if ((needs & MOD_LINK_NO_MASK) && (player->currentMask != PLAYER_MASK_NONE)) {
        return false;
    }
    if ((needs & MOD_LINK_CUTSCENE_CAN_START) && !ModBoss_CanStartCutscene(play)) {
        return false;
    }
    return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// Link's colour filter, owned

// Whose tint is on him (only compared: it can be gone)
static void* sTintBy;

void ModLink_Tint(PlayState* play, void* by, u16 colorFlag, u16 intensity, u16 frames) {
    sTintBy = by;
    ModActor_Tint(&GET_PLAYER(play)->actor, colorFlag, intensity, frames);
}

void ModLink_TintEnd(PlayState* play, void* by) {
    Player* player = GET_PLAYER(play);

    if ((by == sTintBy) && (player->actor.colorFilterTimer != 0)) {
        player->actor.colorFilterTimer = 0;
    }
    if (by == sTintBy) {
        sTintBy = NULL;
    }
}
