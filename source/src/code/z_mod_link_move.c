/*
 * File: z_mod_link_move.c
 * Description: Mod: Link's movement requests, what he lands on and bumps into (his contacts), his falls and his dash
 * (see mod_link.h). A file of its own, so tools/test_link_moves.py builds it on the host against stubs
 */

#include "global.h"
#include "mod_link.h"
#include "mod_input.h"
#include "mod_actor.h"
#include "mod_boss.h"
#include "mod_hold.h"
#include "mod_vehicle.h"

// The game's (z_actor.c, in no header): the bgId of the ceiling Actor_UpdateBgCheckInfo last found over an actor, which
// Player's own check sets as he hits one
extern s32 D_801ED8B4;

ModLinkMove gModLinkMove = { 0.0f, 0.0f, 1.0f, 0,    false, 0, 0.0f, 0.0f, 0.0f,
                             0.0f, 1.0f, 0.0f, 0.0f, NULL, 0.0f, 0, 0,    false,
                             { 0.0f, 0.0f, 0.0f, 0.0f, 0, 0, 0 }, 0,
                             MODLINK_NO_WATER, { 0.0f, 0.0f, 0.0f }, 0, false, 0, NULL, 0.0f, NULL };
ModLinkContacts gModLinkContacts;
ModLinkDashState gModLinkDash;

// The last frame the actors updated in, and the last frame the dispatcher's frameWorld ran (only while time moves). The
// World's end freezes the actors one frame more (the time stop's freezeTimer, set in its last frame too), so
// they update only in a frame whose frame before ran frameWorld as well
static u32 sMovedFrame;
static u32 sWorldFrame;

// A held jump's cut, while he rises from it and A hasn't been let go (0: none)
static f32 sRiseCut;
// His fall: where it began, whatever scale was asked (his last ground, or Player's own start where he set it again),
// and the start last written into Player (one that differs is Player's own: he began the fall again)
static f32 sFallFrom;
static s16 sFallWritten;
// His fall's peak, what ModLink_Landed measures from: the highest he's been since he left the ground, or since Player
// began his fall again in the air (his own start rewritten: a bounce, a glide's or a flight's every frame, a climb)
static f32 sPeak;
// His body (his OC cylinder) as his last update left it and as the one before did (MoveEnd): its bottom and top; his
// speed up as it ended and as it began (MoveStart); whether he was off the ground after it and before it, and landed in
// it; and how many of his updates this scene has seen (2: the one before is known, and bodies can count)
static f32 sBottom;
static f32 sTop;
static f32 sBottomBefore;
static f32 sTopBefore;
static f32 sVy;
static f32 sVyStart;
// His speed as his last update ended (ModLink_Motion)
static f32 sSpeed;
static u8 sAir;
static u8 sAirBefore;
static u8 sLanded;
static u8 sSeen;
// Whether this frame's collision pass saw him come down on a body that counts (a bounce is off that alone, never again
// off one that waits through stopped time to be published)
static u8 sStompNow;
// ModLink_StompBounce's bounce went off the bodies the window has waiting (published with it: gModLinkContacts.bounced)
static u8 sBouncePending;

// ---------------------------------------------------------------------------------------------------------------------
// The movement requests

// The GROUND drive asked last frame: a jump asked locked on before this frame's drive (a body's moves ask the jump,
// then drive) is his while it was (ModLink_RequestJumpEx); his move start asks this frame's
static u8 sDroveGround;

// ModLink_Settle asked this frame
static u8 sSettle;

// The frame's requests ended (what Player said of Link, and the last jump's rise, are kept)
static void ModLink_MoveClear(void) {
    sSettle = false;
    sDroveGround = (gModLinkMove.drive.flags & MODLINK_DRIVE_GROUND) != 0;
    gModLinkMove.jump = 0.0f;
    gModLinkMove.speedFloor = 0.0f;
    gModLinkMove.speedScale = 1.0f;
    gModLinkMove.run = false;
    gModLinkMove.jumpFlags = 0;
    gModLinkMove.air = false;
    gModLinkMove.fallLimit = 0.0f;
    gModLinkMove.fallScale = 1.0f;
    gModLinkMove.bounce = 0.0f;
    gModLinkMove.bounceOff = 0.0f;
    gModLinkMove.bounceActor = NULL;
    gModLinkMove.drive.flags = 0;
    gModLinkMove.put = false;
}

s32 ModLink_OnFeet(PlayState* play) {
    return (gModLinkMove.state & MODLINK_MOVE_ON_FEET) != 0;
}

s32 ModLink_Airborne(PlayState* play) {
    return (gModLinkMove.state & MODLINK_MOVE_AIRBORNE) != 0;
}

/**
 * On his feet for a jump and the GROUND drive: on them, or locked on with the GROUND drive asked (a body with physics of
 * its own that moves him locked on: the lock-on's stand and walk are Player's, so nothing else jumps from them)
 */
static s32 ModLink_Footed(PlayState* play) {
    return ModLink_OnFeet(play) ||
           ((gModLinkMove.state & MODLINK_MOVE_LOCKED) && (gModLinkMove.drive.flags & MODLINK_DRIVE_GROUND));
}

s32 ModLink_DrivesGround(PlayState* play) {
    return (gModLinkMove.drive.flags & MODLINK_DRIVE_GROUND) != 0;
}

void ModLink_Settle(PlayState* play) {
    sSettle = true;
}

s32 ModLink_Settles(PlayState* play) {
    return sSettle;
}

s32 ModLink_Swimming(PlayState* play) {
    return (gModLinkMove.state & MODLINK_MOVE_SWIMMING) != 0;
}

f32 ModLink_WaterDepth(PlayState* play) {
    return gModLinkMove.depth;
}

s32 ModLink_WallKind(PlayState* play) {
    return (gModLinkMove.state & MODLINK_MOVE_WALL) ? gModLinkMove.wallKind : 0;
}

s32 ModLink_WallKindOf(PlayState* play, CollisionPoly* poly, s32 bgId) {
    s32 wallFlags = SurfaceType_GetWallFlags(&play->colCtx, poly, bgId);

    // (Player's own climb's test: func_8083D860)
    if ((wallFlags & (WALL_FLAG_1 | WALL_FLAG_3)) || SurfaceType_CheckWallFlag2(&play->colCtx, poly, bgId)) {
        return MODLINK_WALL_CLIMBABLE;
    }
    return (wallFlags & WALL_FLAG_0) ? MODLINK_WALL_NO_GRAB : 0;
}

Actor* ModLink_Touching(PlayState* play, f32* top) {
    if (top != NULL) {
        *top = gModLinkMove.touchTop;
    }
    return gModLinkMove.touch;
}

Actor* ModLink_LockedOn(PlayState* play) {
    return (gModLinkMove.state & MODLINK_MOVE_LOCKED) ? gModLinkMove.target : NULL;
}

void ModLink_Put(PlayState* play, Vec3f* pos, s16 yaw) {
    gModLinkMove.putPos = *pos;
    gModLinkMove.putYaw = yaw;
    gModLinkMove.put = true;
}

/**
 * The gravity Player's jump falls by (Player's boots' register, REG(68), as he sets it), as a speed lost each frame
 */
static f32 ModLink_Gravity(void) {
    f32 g = -REG(68) / 100.0f;

    return (g > 0.0f) ? g : 1.0f;
}

/**
 * How far the game moves Link a frame for each unit of his velocity: Actor_UpdatePos's movement scale, the frame rate's
 * divisor halved (Actor_SetMovementScale: 1.5 at the game's 20 frames a second), while his gravity is taken from his
 * velocity once a frame as it is (ModSteer_Leap's the same)
 */
static f32 ModLink_FrameScale(void) {
    return MAX(R_UPDATE_RATE, 1) * 0.5f;
}

/**
 * The rise Player gives a jump at `velocity`: n frames up rise m*(n*v - g*n*(n+1)/2) at the movement scale m (his
 * gravity taken before each move), at most about m*(v*v/(2g) - v/2)
 */
static f32 ModLink_RiseOf(f32 velocity) {
    f32 g = ModLink_Gravity();

    return ModLink_FrameScale() * (((velocity * velocity) / (2.0f * g)) - (velocity / 2.0f));
}

f32 ModLink_JumpFor(PlayState* play, f32 heights) {
    f32 g = ModLink_Gravity();
    f32 h = heights * Player_GetHeight(GET_PLAYER(play)) / ModLink_FrameScale();

    // ModLink_RiseOf solved for the velocity: a rise of m*h is g/2 + sqrt(g*g/4 + 2*g*h)
    return (h > 0.0f) ? ((g / 2.0f) + sqrtf((g * g / 4.0f) + (2.0f * g * h))) : 0.0f;
}

s32 ModLink_RequestJumpEx(PlayState* play, const ModLinkJump* jump) {
    Player* player = GET_PLAYER(play);
    s32 grounded = (player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) != 0;

    if ((jump->velocity <= 0.0f) ||
        !(((ModLink_Footed(play) || ((gModLinkMove.state & MODLINK_MOVE_LOCKED) && sDroveGround)) && grounded) ||
          ((jump->flags & MODLINK_JUMP_IN_AIR) && ModLink_Airborne(play)))) {
        return false;
    }
    gModLinkMove.jump = jump->velocity;
    gModLinkMove.jumpSpeed = jump->speed;
    gModLinkMove.jumpCut = jump->cut;
    gModLinkMove.jumpYaw = jump->yaw;
    gModLinkMove.jumpFlags = jump->flags;
    return true;
}

s32 ModLink_RequestJump(PlayState* play, f32 velocity) {
    ModLinkJump jump;

    jump.velocity = velocity;
    jump.speed = 0.0f;
    jump.cut = 1.0f;
    jump.yaw = 0;
    jump.flags = 0;
    return ModLink_RequestJumpEx(play, &jump);
}

s32 ModLink_JumpOnA(PlayState* play, s32 owner, const ModLinkJump* jump) {
    Player* player = GET_PLAYER(play);
    ModLinkJump held;
    u32 takes = MODINPUT_IDLE_TAKES_ROLL;

    // In his own form, on his feet, with nothing at hand A would talk to, pick up or open (asked live: Player's label
    // is a frame old as A comes)
    if ((player->transformation != PLAYER_FORM_HUMAN) || !ModLink_OnFeet(play) || (player->talkActor != NULL) ||
        (player->interactRangeActor != NULL) || (player->doorType != PLAYER_DOORTYPE_NONE)) {
        return false;
    }
    // Z-targeting, his ATTACK is the lock-on's jump attack, which stays his
    if (Player_CheckHostileLockOn(player) || Player_FriendlyLockOnOrParallel(player)) {
        takes |= MODINPUT_IDLE_Z_TARGETING;
    }
    if (!ModInput_ClaimIdleEx(BTN_A, owner, DO_ACTION_JUMP, takes) || !ModInput_IdlePressed(owner, BTN_A)) {
        return false;
    }
    held = *jump;
    held.flags |= MODLINK_JUMP_HELD;
    return ModLink_RequestJumpEx(play, &held);
}

void ModLink_ForceRun(PlayState* play, s16 yaw) {
    gModLinkMove.run = true;
    gModLinkMove.runYaw = yaw;
}

void ModLink_SpeedFloor(PlayState* play, f32 speed) {
    gModLinkMove.speedFloor = speed;
}

void ModLink_SpeedScale(PlayState* play, f32 scale) {
    gModLinkMove.speedScale = scale;
}

void ModLink_AirVelocity(PlayState* play, f32 velocityY) {
    gModLinkMove.airVelocity = velocityY;
    gModLinkMove.air = true;
}

void ModLink_FallLimit(PlayState* play, f32 speed) {
    // The gentlest asked
    if ((speed > 0.0f) && ((gModLinkMove.fallLimit <= 0.0f) || (speed < gModLinkMove.fallLimit))) {
        gModLinkMove.fallLimit = speed;
    }
}

void ModLink_FallScale(PlayState* play, f32 scale) {
    // The gentlest asked
    if (scale < gModLinkMove.fallScale) {
        gModLinkMove.fallScale = (scale > 0.0f) ? scale : 0.0f;
    }
}

s32 ModLink_FallHeight(PlayState* play) {
    return (s32)(sFallFrom - GET_PLAYER(play)->actor.world.pos.y);
}

void ModLink_StompBounce(PlayState* play, f32 velocity) {
    gModLinkMove.bounce = velocity;
}

void ModLink_Drive(PlayState* play, const ModLinkDrive* drive) {
    gModLinkMove.drive = *drive;
}

void ModLink_Motion(PlayState* play, f32* speed, f32* velocityY) {
    *speed = sSpeed;
    *velocityY = sVy;
}

void ModLink_StompBounceOff(PlayState* play, Actor* off, f32 velocity) {
    gModLinkMove.bounceOff = velocity;
    gModLinkMove.bounceActor = off;
}

f32 ModLink_MoveScale(void) {
    return gModLinkMove.speedScale;
}

// ---------------------------------------------------------------------------------------------------------------------
// What Link lands on and bumps into

/**
 * Whether Link's contact with `actor` counts: never a boss's (the game's bosses and mini-bosses, the mod's), one with
 * MOD_ACTOR_NO_STOMP (a row, or a fight's claim), nor what he rides, holds, drives or is in a cutscene with (while he
 * is: Player keeps his last cutscene's csActor after it ends, so a holder he's let go of, a blade rest, counts again)
 */
static s32 ModLink_Counts(PlayState* play, Player* player, Actor* actor) {
    return (actor != NULL) && (actor != &player->actor) && (actor->category != ACTORCAT_BOSS) &&
           (actor->category != ACTORCAT_PLAYER) && !ModActor_Has(actor, MOD_ACTOR_NO_STOMP) &&
           (actor != player->rideActor) &&
           ((player->csAction == PLAYER_CSACTION_NONE) || (actor != player->csActor)) &&
           (actor != player->heldActor) && (actor != ModVehicle_Current(play));
}

/**
 * A contact noted for the next window: one of each kind per actor (a body of several spheres touches once), past
 * MODLINK_CONTACTS_MAX counted and dropped
 */
static void ModLink_Note(Actor* actor, s32 kind, f32 speedY, s32 solid) {
    ModLinkContacts* c = &gModLinkContacts;
    ModLinkContact* n;
    s32 i;

    for (i = 0; i < c->pendingCount; i++) {
        if ((c->pending[i].actor == actor) && (c->pending[i].kind == kind)) {
            return;
        }
    }
    if (c->pendingCount >= MODLINK_CONTACTS_MAX) {
        if (c->dropped < 0xFF) {
            c->dropped++;
        }
        return;
    }
    n = &c->pending[c->pendingCount++];
    n->actor = actor;
    n->speedY = speedY;
    n->id = actor->id;
    n->kind = kind;
    n->solid = solid;
}

void ModLink_OnBonk(PlayState* play, Actor* actor) {
    if (actor != NULL) {
        ModLink_Note(actor, MODLINK_CONTACT_ROLL, GET_PLAYER(play)->actor.velocity.y, false);
    }
}

void ModLink_OnBodies(PlayState* play, void* leftColArg, void* leftElem, void* rightColArg, void* rightElem) {
    Player* player = GET_PLAYER(play);
    Collider* leftCol = (Collider*)leftColArg;
    Collider* rightCol = (Collider*)rightColArg;
    Collider* col;
    void* elem;
    f32 bottom;
    f32 top;
    f32 margin;
    s32 kind = 0;

    // Link's own body against another's, once two of his updates have been seen this scene (what he was before)
    if ((player == NULL) || (sSeen < 2)) {
        return;
    }
    if (leftCol == &player->cylinder.base) {
        col = rightCol;
        elem = rightElem;
    } else if (rightCol == &player->cylinder.base) {
        col = leftCol;
        elem = leftElem;
    } else {
        return;
    }
    // (A collider with no actor: the pass is called for those too)
    if (col->actor == NULL) {
        return;
    }
    // The other body's bottom and top, as its last update left it
    if (col->shape == COLSHAPE_CYLINDER) {
        ColliderCylinder* cyl = (ColliderCylinder*)col;

        bottom = cyl->dim.pos.y + cyl->dim.yShift;
        top = bottom + cyl->dim.height;
    } else if (col->shape == COLSHAPE_JNTSPH) {
        ColliderJntSphElement* sph = (ColliderJntSphElement*)elem;

        bottom = sph->dim.worldSphere.center.y - sph->dim.worldSphere.radius;
        top = sph->dim.worldSphere.center.y + sph->dim.worldSphere.radius;
    } else if (col->shape == COLSHAPE_SPHERE) {
        ColliderSphere* sph = (ColliderSphere*)col;

        bottom = sph->dim.worldSphere.center.y - sph->dim.worldSphere.radius;
        top = sph->dim.worldSphere.center.y + sph->dim.worldSphere.radius;
    } else {
        return;
    }
    // What he touches (ModLink_Touching): the first, or one Mario climbs before anything else
    if ((gModLinkMove.touch == NULL) || ModActor_Has(col->actor, MOD_ACTOR_POLE)) {
        gModLinkMove.touch = col->actor;
        gModLinkMove.touchTop = top;
    }
    // Came down on it: in the air before his last update, or landed in it, going down, and his body's bottom before it
    // no lower than its top, give or take a frame's fall. Hit it from below: in the air, going up, his body's top before
    // no higher than its bottom
    margin = MAX(4.0f, fabsf(sVy));
    if ((sAirBefore || sLanded) && ((sVy < 0.0f) || sLanded) && (sBottomBefore >= top - margin)) {
        kind = MODLINK_CONTACT_STOMP;
    } else if (sAir && (sVy > 0.0f) && (sTopBefore <= bottom + margin)) {
        kind = MODLINK_CONTACT_BUMP;
    }
    if ((kind != 0) && ModLink_Counts(play, player, col->actor)) {
        ModLink_Note(col->actor, kind, sVy, false);
        if (kind == MODLINK_CONTACT_STOMP) {
            sStompNow = true;
        }
    }
}

/**
 * The window's contacts: published at a moving frame's MoveEnd, and good until the frame after it (a solid, which
 * updates before Player, reads it then); none once a frame has gone by without Player's update
 */
static s32 ModLink_WindowOpen(PlayState* play) {
    return (play->gameplayFrames - gModLinkContacts.outFrame) <= 1;
}

ModLinkContact* ModLink_Contact(PlayState* play, u32 kinds, Actor* actor) {
    ModLinkContacts* c = &gModLinkContacts;
    s32 i;

    if (!ModLink_WindowOpen(play)) {
        return NULL;
    }
    for (i = 0; i < c->outCount; i++) {
        if ((c->out[i].kind & kinds) && ((actor == NULL) || (c->out[i].actor == actor))) {
            return &c->out[i];
        }
    }
    return NULL;
}

s32 ModLink_ContactCount(PlayState* play) {
    return ModLink_WindowOpen(play) ? gModLinkContacts.outCount : 0;
}

ModLinkContact* ModLink_ContactAt(PlayState* play, s32 i) {
    return ((i >= 0) && (i < ModLink_ContactCount(play))) ? &gModLinkContacts.out[i] : NULL;
}

s32 ModLink_Landed(PlayState* play) {
    return ModLink_WindowOpen(play) ? gModLinkContacts.landed : -1;
}

Actor* ModLink_Bonked(PlayState* play) {
    ModLinkContact* contact = ModLink_Contact(play, MODLINK_CONTACT_ROLL, NULL);

    return (contact != NULL) ? contact->actor : NULL;
}

/**
 * Whether the window has a body stomp (not a solid's top) on `actor`
 */
static s32 ModLink_BodyStomp(ModLinkContacts* c, Actor* actor) {
    s32 i;

    for (i = 0; i < c->outCount; i++) {
        if ((c->out[i].kind == MODLINK_CONTACT_STOMP) && !c->out[i].solid && (c->out[i].actor == actor)) {
            return true;
        }
    }
    return false;
}

s32 ModLink_StompBounced(PlayState* play, Actor* actor) {
    return ModLink_WindowOpen(play) && gModLinkContacts.bounced && ModLink_BodyStomp(&gModLinkContacts, actor);
}

// ---------------------------------------------------------------------------------------------------------------------
// Link's dash

s32 ModLink_Dash(PlayState* play, Actor* by, Vec3f* to, s16 yaw, u8 frames, u8 flags) {
    Player* player = GET_PLAYER(play);
    ModLinkDashState* dash = &gModLinkDash;
    s32 result = MODLINK_DASH_GO;

    if (player->stateFlags1 & PLAYER_STATE1_800000) {
        result = MODLINK_DASH_ROOM;
    } else if (by == NULL) {
        // A blink with no hold, wherever he's free
        if (!(flags & MODLINK_DASH_ON_FOOT) || (frames != 0) ||
            !ModLink_CanAct(play, MOD_LINK_NOT_EPONA | MOD_LINK_NOT_IN_CS_MODE | MOD_LINK_NOT_GRABBED)) {
            result = MODLINK_DASH_NOT_HELD;
        }
    } else if ((gModHold.by != by) || (gModHold.kind != MOD_HOLD_ANIMATION)) {
        result = MODLINK_DASH_NOT_HELD;
    } else if ((ModHold_Kind(player) != MOD_HOLD_ANIMATION) || !ModBoss_PlayerIsHeld(play)) {
        // Its hold taken, and not yet begun (in mid-air he lands first)
        result = MODLINK_DASH_WAIT;
    }
    dash->result = result;
    if (result != MODLINK_DASH_GO) {
        return result;
    }
    if (frames == 0) {
        ModBoss_MovePlayer(play, to, yaw);
        dash->left = 0;
        dash->result = MODLINK_DASH_DONE;
        return MODLINK_DASH_GO;
    }
    // A new dash starts from where he is; one asked again as it runs is aimed again
    if ((dash->left == 0) || (dash->by != by)) {
        dash->from = player->actor.world.pos;
        dash->frames = frames;
        dash->left = frames;
    }
    dash->by = by;
    dash->to = *to;
    dash->yaw = yaw;
    return MODLINK_DASH_GO;
}

s32 ModLink_Dashing(PlayState* play, Actor* by) {
    return ((gModLinkDash.left != 0) && (gModLinkDash.by == by)) ? gModLinkDash.left : 0;
}

void ModLink_DashEnd(PlayState* play, Actor* by) {
    if (gModLinkDash.by == by) {
        gModLinkDash.left = 0;
    }
}

/**
 * A dash's frame, before Player acts: his feet put the next part of the way there (his fall begun again, his speed
 * stopped), or the dash stopped where he is the frame its holder's ANIMATION hold isn't on him any more
 */
static void ModLink_DashStep(PlayState* play, Player* player) {
    ModLinkDashState* dash = &gModLinkDash;
    Vec3f pos;
    f32 part;

    if (dash->left == 0) {
        return;
    }
    if ((dash->by == NULL) || (gModHold.by != dash->by) || (ModHold_Kind(player) != MOD_HOLD_ANIMATION)) {
        dash->left = 0;
        dash->result = MODLINK_DASH_NOT_HELD;
        return;
    }
    part = (f32)(dash->frames - dash->left + 1) / dash->frames;
    pos.x = dash->from.x + (dash->to.x - dash->from.x) * part;
    pos.y = dash->from.y + (dash->to.y - dash->from.y) * part;
    pos.z = dash->from.z + (dash->to.z - dash->from.z) * part;
    ModBoss_MovePlayer(play, &pos, dash->yaw);
    dash->left--;
    if (dash->left == 0) {
        dash->result = MODLINK_DASH_DONE;
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Player's

// An actor's speed up on the ground (Actor_UpdateBgCheckInfo's floor, z_actor.c: -4 from its second frame there)
#define MODLINK_GROUND_VY -4.0f

f32 ModLink_MoveStart(PlayState* play, Player* player, void* inputArg) {
    Input* input = (Input*)inputArg;
    ModLinkMove* move = &gModLinkMove;
    ModLinkContacts* c = &gModLinkContacts;
    s32 onFeet = ModLink_OnFeet(play);
    s32 footed = ModLink_Footed(play);
    s32 airborne = ModLink_Airborne(play);
    s32 grounded;
    f32 y;
    f32 jump = 0.0f;
    u8 flags = move->jumpFlags;

    // Put first: where he is from here on (still, no fall counted)
    if (move->put) {
        ModBoss_MovePlayer(play, &move->putPos, move->putYaw);
    }
    grounded = (player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) != 0;
    y = player->actor.world.pos.y;

    ModLink_DashStep(play, player);

    // A forced run: with the stick idle, it's pushed fully along the run's way, in the camera-relative terms Player
    // reads it in (Lib_GetControlStickData)
    if (move->run && onFeet) {
        f32 x = input->rel.stick_x;
        f32 z = input->rel.stick_y;

        if (sqrtf(SQ(x) + SQ(z)) < 8.0f) {
            s16 stickAngle = move->runYaw - Camera_GetInputDirYaw(GET_ACTIVE_CAM(play));

            input->cur.stick_x = input->rel.stick_x = -Math_SinS(stickAngle) * 60.0f;
            input->cur.stick_y = input->rel.stick_y = Math_CosS(stickAngle) * 60.0f;
        }
    }
    // A speed floor, along the way he faces
    if ((move->speedFloor > 0.0f) && onFeet && grounded && (player->speedXZ < move->speedFloor)) {
        player->speedXZ = move->speedFloor;
        player->yaw = player->actor.shape.rot.y;
    }

    // His fall: where it began, kept whatever's asked; with a scale asked, the start Player reads written that much as
    // far above him (the Giant's Mask's, and a glide's 0), begun again whenever Player sets his own (before his update
    // reads it: Player_UpdateCommon's fallDistance)
    if (grounded) {
        sFallFrom = y;
        sFallWritten = player->fallStartHeight;
        sPeak = y;
    } else {
        if (player->fallStartHeight != sFallWritten) {
            sFallFrom = player->fallStartHeight;
            // (Its peak from there: where he is now came after it)
            sPeak = MAX(sFallFrom, y);
        }
        if (move->fallScale < 1.0f) {
            player->fallStartHeight = (s16)(y + (sFallFrom - y) * move->fallScale);
        }
        sFallWritten = player->fallStartHeight;
    }

    // A body's own physics (the drive): on his feet on the ground (or locked on there) his speed, way and facing; in his
    // jump off the ground those, his speed up, gravity and fall's cap too, so his move this frame is the drive's; and
    // swimming, all of it as given
    if ((move->drive.flags & MODLINK_DRIVE_GROUND) && footed && grounded) {
        player->speedXZ = move->drive.speed;
        player->yaw = move->drive.moveYaw;
        player->actor.shape.rot.y = move->drive.faceYaw;
        // The frame after a touchdown his fall's speed is still his (the game sets the ground's -4 only from his second
        // frame there): dropped that far, his wall check's line runs under the floor and puts him back where he stood,
        // a frame without moving. On the ground the drive's speed up is the ground's
        if (player->actor.velocity.y < MODLINK_GROUND_VY) {
            player->actor.velocity.y = MODLINK_GROUND_VY;
        }
    } else if (((move->drive.flags & MODLINK_DRIVE_AIR) && airborne && !grounded) ||
               ((move->drive.flags & MODLINK_DRIVE_WATER) && ModLink_Swimming(play) &&
                (player->stateFlags1 & PLAYER_STATE1_8000000))) {
        player->speedXZ = move->drive.speed;
        player->yaw = move->drive.moveYaw;
        player->actor.shape.rot.y = move->drive.faceYaw;
        player->actor.velocity.y = move->drive.velocityY;
        player->actor.gravity = move->drive.gravity;
        player->actor.terminalVelocity = move->drive.terminal;
    }

    // The air's: a speed up held, a fall slowed
    if (airborne && !grounded) {
        if (move->air) {
            player->actor.velocity.y = move->airVelocity;
        }
        if ((move->fallLimit > 0.0f) && (player->actor.velocity.y < -move->fallLimit)) {
            player->actor.velocity.y = -move->fallLimit;
        }
    }

    // A held jump's rise: cut once, the first frame A is up while he still rises (Player's own copy of the pad: an
    // owner that took A from him cuts it too)
    if (sRiseCut > 0.0f) {
        if (!airborne || grounded || (player->actor.velocity.y <= 0.0f)) {
            sRiseCut = 0.0f;
        } else if (!(input->cur.button & BTN_A)) {
            player->actor.velocity.y *= sRiseCut;
            sRiseCut = 0.0f;
        }
    }

    // A jump, for Player to start (his own action): a bounce off a body he came down on (this frame's collision
    // pass), one asked after the stomp off that one, or one asked
    if ((move->bounce > 0.0f) && (airborne || (onFeet && grounded)) && sStompNow) {
        jump = move->bounce;
        flags = MODLINK_JUMP_IN_AIR;
        // Off the bodies of this frame's pass: the window they're published in says so
        sBouncePending = true;
    } else if ((move->bounceOff > 0.0f) && (airborne || (onFeet && grounded)) && ModLink_WindowOpen(play) &&
               ModLink_BodyStomp(c, move->bounceActor)) {
        jump = move->bounceOff;
        flags = MODLINK_JUMP_IN_AIR;
    } else if ((move->jump > 0.0f) && ((footed && grounded) || ((flags & MODLINK_JUMP_IN_AIR) && airborne))) {
        jump = move->jump;
    }
    sVyStart = player->actor.velocity.y;
    if (jump > 0.0f) {
        if (flags & MODLINK_JUMP_TURN) {
            player->yaw = player->actor.shape.rot.y = move->jumpYaw;
            player->speedXZ = move->jumpSpeed;
        }
        // (A bounce is never cut)
        sRiseCut = ((flags & MODLINK_JUMP_HELD) && (move->jumpCut < 1.0f)) ? move->jumpCut : 0.0f;
        sVyStart = jump;
        move->jumpRise = ModLink_RiseOf(jump);
    }
    return jump;
}

void ModLink_MoveEnd(PlayState* play, Player* player, u32 state) {
    ModLinkContacts* c = &gModLinkContacts;
    u16 bg = player->actor.bgCheckFlags;
    f32 y = player->actor.world.pos.y;
    Actor* solid;

    // What else his update left: a steep wall against him (a step's edge isn't one) and its kind, and what it belongs
    // to (a dyna-poly's actor: a tree, a palm), a ceiling hit, the ground touched, a floor under him in any action
    gModLinkMove.touch = NULL;
    gModLinkMove.wallKind = 0;
    if ((bg & BGCHECKFLAG_WALL) && (player->actor.wallPoly != NULL) &&
        (fabsf(COLPOLY_GET_NORMAL(player->actor.wallPoly->normal.y)) < 0.5f)) {
        state |= MODLINK_MOVE_WALL;
        gModLinkMove.wallYaw = player->actor.wallYaw;
        gModLinkMove.wallKind = ModLink_WallKindOf(play, player->actor.wallPoly, player->actor.wallBgId);
        if (player->actor.wallBgId != BGCHECK_SCENE) {
            gModLinkMove.touch = (Actor*)DynaPoly_GetActor(&play->colCtx, player->actor.wallBgId);
            gModLinkMove.touchTop = play->colCtx.dyna.bgActors[player->actor.wallBgId].maxY;
        }
    }
    if (bg & BGCHECKFLAG_GROUND) {
        state |= MODLINK_MOVE_FLOOR;
    }
    // His feet in water (the game's depthInWater: BGCHECK_Y_MIN over none, MODLINK_NO_WATER), and his lock-on's target
    gModLinkMove.depth = player->actor.depthInWater;
    gModLinkMove.target = (state & MODLINK_MOVE_LOCKED) ? player->focusActor : NULL;
    if (bg & BGCHECKFLAG_CEILING) {
        state |= MODLINK_MOVE_CEILING;
    }
    if (bg & BGCHECKFLAG_GROUND_TOUCH) {
        state |= MODLINK_MOVE_LANDED;
    }
    gModLinkMove.state = state;
    sSpeed = player->speedXZ;
    // His body as this update left it (Player sets his cylinder as it ends), and as the one before did
    sBottomBefore = sBottom;
    sTopBefore = sTop;
    sAirBefore = sAir;
    sBottom = player->cylinder.dim.pos.y + player->cylinder.dim.yShift;
    sTop = sBottom + player->cylinder.dim.height;
    sAir = !(bg & BGCHECKFLAG_GROUND);
    sLanded = (bg & BGCHECKFLAG_GROUND_TOUCH) != 0;
    sVy = player->actor.velocity.y;
    if (sSeen < 2) {
        sSeen++;
    }
    // His fall's peak, as this update left him (where he stands, on the ground)
    if (sAir || sLanded) {
        sPeak = MAX(sPeak, y);
    } else {
        sPeak = y;
    }

    // A solid's top landed on, and the fall he landed from: from its peak
    if (sLanded) {
        c->pendingLanded = (s32)(sPeak - y);
        if (player->actor.floorBgId != BGCHECK_SCENE) {
            solid = (Actor*)DynaPoly_GetActor(&play->colCtx, player->actor.floorBgId);
            if (ModLink_Counts(play, player, solid)) {
                ModLink_Note(solid, MODLINK_CONTACT_STOMP, sVy, true);
            }
        }
    }
    // A solid's underside hit as he rose (the ceiling Player's check just found)
    if ((bg & BGCHECKFLAG_CEILING) && (sVyStart > 0.0f) && (D_801ED8B4 != BGCHECK_SCENE)) {
        solid = (Actor*)DynaPoly_GetActor(&play->colCtx, D_801ED8B4);
        if (ModLink_Counts(play, player, solid)) {
            ModLink_Note(solid, MODLINK_CONTACT_BUMP, sVyStart, true);
        }
    }

    // The window: published in a frame the actors move in (each sees it once: those after Player now, a solid next
    // frame); in stopped time it's empty, and what came waits for the first frame they move again
    if (sMovedFrame == play->gameplayFrames) {
        bcopy(c->pending, c->out, sizeof(c->out));
        c->outCount = c->pendingCount;
        c->landed = c->pendingLanded;
        c->bounced = sBouncePending;
        c->pendingCount = 0;
        c->pendingLanded = -1;
        sBouncePending = false;
    } else {
        c->outCount = 0;
        c->landed = -1;
        c->bounced = false;
    }
    c->outFrame = play->gameplayFrames;
    sStompNow = false;
    ModLink_MoveClear();
}

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's

void ModLink_MoveSceneStart(PlayState* play) {
    // A new scene's Player has said nothing of Link yet, nothing's asked of him, and nothing of the last scene's is
    // known: no contact (its actors are gone), no body before (the first collision pass can't count one), no dash
    gModLinkMove.state = 0;
    gModLinkMove.depth = MODLINK_NO_WATER;
    gModLinkMove.touch = NULL;
    gModLinkMove.target = NULL;
    gModLinkMove.wallKind = 0;
    ModLink_MoveClear();
    bzero(&gModLinkContacts, sizeof(gModLinkContacts));
    gModLinkContacts.landed = gModLinkContacts.pendingLanded = -1;
    bzero(&gModLinkDash, sizeof(gModLinkDash));
    sRiseCut = 0.0f;
    sSeen = 0;
    sStompNow = false;
    sBouncePending = false;
    sAir = sAirBefore = sLanded = false;
    sFallFrom = 0.0f;
    // (Lower than anywhere: his first update in the air raises it to where he is)
    sPeak = -32000.0f;
    sFallWritten = -0x8000;
}

void ModLink_FrameWorld(PlayState* play, Player* player) {
    if (sWorldFrame + 1 == play->gameplayFrames) {
        sMovedFrame = play->gameplayFrames;
    }
    sWorldFrame = play->gameplayFrames;
}
