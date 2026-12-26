/*
 * File: mod_vehicle.inc.c
 * Description: Mod - the vehicle kit's actor side, an overlay kit (see mod_vehicle.h)
 *
 * What every vehicle of the mod's does with Link: the A prompt at its door, getting him in and out, his seat every
 * frame (in a scene of several rooms under the rooms' loading planes), noticing he was knocked out of it, its controls
 * read through the input arbiter, his animation at the wheel, how high a flying one may go, and whether a bound keeps
 * to the rooms. Compiled into each vehicle's actor (the truck, the flyer; the third boss's colossus once
 * it moves onto it), its C file including mod_boss.h, then this file (#include "kit/mod_vehicle.inc.c"). Static, so two
 * overlays that include it never define one symbol; UNUSED, so a vehicle that calls only some of it gets no warning for
 * the rest. Which vehicle has Link, its line and an eject are the code segment's (z_mod_link.c); Link put in and out of
 * the seat (ModLink_Seat, ModVehicle_Enter, _Leave, _TakeEject) is this kit's.
 *
 * All of it is called from the vehicle's own update, so frozen with it in stopped time.
 */

#ifndef MOD_VEHICLE_INC_C
#define MOD_VEHICLE_INC_C

#include "mod_boss.h"
#include "mod_vehicle.h"
#include "mod_link.h"
#include "mod_input.h"

// ---------------------------------------------------------------------------------------------------------------------
// Link seated, in and out of the vehicle, and an eject taken (memory E6: the code segment's before; which vehicle has
// him, its line, an eject asked for and Player's seat function stay z_mod_link.c's: gModVehicle, gModVehicleEject,
// gModLinkSeat)

static UNUSED void ModLink_Seat(PlayState* play, Actor* vehicle) {
    if (gModLinkSeat != NULL) {
        gModLinkSeat(play, GET_PLAYER(play), vehicle);
    }
}

static UNUSED void ModVehicle_Enter(PlayState* play, Actor* vehicle) {
    ModLink_Seat(play, vehicle);
    gModVehicle = vehicle;
    // (A request from before he got in isn't for this ride)
    gModVehicleEject = false;
    // The camera reads his height (raised in the seat: ModAbility_SeatHeight) only as it sets itself up
    ModLink_ReloadCamera(play);
}

static UNUSED void ModVehicle_Leave(PlayState* play, Actor* vehicle, Vec3f* door) {
    Player* player;

    if ((gModVehicle != vehicle) || (vehicle == NULL)) {
        return;
    }
    gModVehicle = NULL;
    gModVehicleEject = false;
    if (play == NULL) {
        // (From its Destroy: Link and the camera may be gone already)
        return;
    }
    player = GET_PLAYER(play);
    ModLink_ReloadCamera(play);
    player->actor.parent = NULL;
    if (door != NULL) {
        Vec3f pos = *door;
        f32 floorY = ModBoss_FloorBelow(play, &pos, MODVEHICLE_DOOR_ABOVE);

        if (floorY > BGCHECK_Y_MIN) {
            pos.y = floorY;
        }
        // (Back on his feet only from the seat: one knocked out of it, or in a cutscene's action, keeps his own)
        if (ModLink_Seated(player)) {
            ModLink_Seat(play, NULL);
        }
        player->actor.world.pos = player->actor.prevPos = player->actor.home.pos = pos;
        player->actor.velocity.y = 0.0f;
        player->fallStartHeight = pos.y;
    }
}

static UNUSED s32 ModVehicle_TakeEject(Actor* vehicle) {
    if ((vehicle == NULL) || (vehicle != gModVehicle) || !gModVehicleEject) {
        return false;
    }
    gModVehicleEject = false;
    return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The vehicle's own side

// Link on his feet, in his own form, with nothing else going on (and the calling item's fight rule: in the middle of a
// fight, getting in is calling it)
#define MODVEHICLE_GET_IN_NEEDS                                                                                        \
    (MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT | MOD_LINK_NOT_TALKING | MOD_LINK_NOT_CARRYING | MOD_LINK_ALIVE |         \
     MOD_LINK_NOT_SWIMMING | MOD_LINK_NOT_EPONA | MOD_LINK_ON_GROUND | MOD_LINK_HUMAN | MOD_LINK_NOT_DRIVING |         \
     MOD_LINK_A_FREE)

// What its controls read this frame (ModVehicle_Controls)
typedef struct ModVehicleControls {
    u8 heldA;
    u8 heldB;
    u8 heldR;
    u8 heldZ;
    u8 pressA;
    u8 pressB;
    u8 pressR;
    u8 pressZ;
    s8 stickX; // -60 to 60, as the game reads it
    s8 stickY;
} ModVehicleControls;

/**
 * Its door: Link free (MODVEHICLE_GET_IN_NEEDS), the item that calls it allowed by the fight's rules (its line's
 * callItem), within `range` of `door` across the ground: A is `owner`'s, labelled Enter. True on the press
 */
static UNUSED s32 ModVehicle_Door(PlayState* play, Actor* vehicle, Vec3f* door, f32 range, s32 owner) {
    Player* player = GET_PLAYER(play);

    if (!ModLink_CanAct(play, MODVEHICLE_GET_IN_NEEDS) ||
        !ModBoss_Allows(play, MOD_ABILITY_ITEM, ModVehicle_LineOf(vehicle)->callItem) ||
        (Math_Vec3f_DistXZ(door, &player->actor.world.pos) >= range)) {
        return false;
    }
    ModInput_Claim(BTN_A, owner, DO_ACTION_ENTER);
    return ModInput_Pressed(owner, BTN_A);
}

/**
 * Link in (ModVehicle_Enter): its body (`body`, NULL for none) stops pushing him about, and its door shuts
 */
static UNUSED void ModVehicle_GetIn(PlayState* play, Actor* vehicle, ColliderCylinder* body) {
    ModVehicle_Enter(play, vehicle);
    if (body != NULL) {
        body->base.ocFlags1 = OC1_ON | OC1_TYPE_1 | OC1_TYPE_2;
    }
    Actor_PlaySfx(vehicle, NA_SE_EV_DOOR_CLOSE);
}

/**
 * Link out (ModVehicle_Leave): on his feet at `door` (its door opening), or with `door` NULL where he ended up (knocked
 * out of the seat). Its body pushes again
 */
static UNUSED void ModVehicle_GetOut(PlayState* play, Actor* vehicle, ColliderCylinder* body, Vec3f* door) {
    ModVehicle_Leave(play, vehicle, door);
    if (body != NULL) {
        body->base.ocFlags1 = OC1_ON | OC1_TYPE_ALL;
    }
    if (door != NULL) {
        Actor_PlaySfx(vehicle, NA_SE_EV_DOOR_OPEN);
    }
}

/**
 * In a scene of several rooms, `seat` brought down to no higher than MODVEHICLE_ROOMS_SEAT over the ground under it (or
 * over `vehicle`'s own feet, where there's none under it): the rooms' loading planes take Link only up to 200 over
 * their floor, so carried higher he'd cross into a room that never loads. In a scene of one room, left as it is.
 * ModVehicle_Seat asks it every frame, whatever carries him; a vehicle that carries him high (the colossus) asks it
 * first too, to check the way to the seat at the height he'll be at
 */
static UNUSED void ModVehicle_RoomsSeat(PlayState* play, Actor* vehicle, Vec3f* seat) {
    f32 ground;

    if (play->roomList.count <= 1) {
        return;
    }
    ground = ModBoss_FloorBelow(play, seat, 0.0f);
    if (ground <= BGCHECK_Y_MIN) {
        ground = vehicle->world.pos.y;
    }
    if (seat->y > ground + MODVEHICLE_ROOMS_SEAT) {
        seat->y = ground + MODVEHICLE_ROOMS_SEAT;
    }
}

/**
 * Whether the line from `from` to `to` crosses a way between two rooms (a door or a loading hall: the scene's
 * transition actors whose sides are two rooms), or comes within `margin` of its plane, within MODVEHICLE_WAY_REACH of
 * its middle, across or up and down. Its plane's the one its room change goes by (En_Holl's, a door's), whichever kind
 * it is. Never in a scene of one room
 */
static UNUSED s32 ModVehicle_NearWay(PlayState* play, Vec3f* from, Vec3f* to, f32 margin) {
    TransitionActorEntry* entry;
    f32 sinY;
    f32 cosY;
    f32 sideFrom;
    f32 sideTo;
    f32 t;
    Vec3f at;
    s32 i;

    if (play->roomList.count <= 1) {
        return false;
    }
    for (i = 0; i < play->transitionActors.count; i++) {
        entry = &play->transitionActors.list[i];
        if (entry->sides[0].room == entry->sides[1].room) {
            continue;
        }
        // Each end's side of the way's plane (along its facing: its rotY's high 9 bits, in degrees, as the game spawns it)
        sinY = Math_SinS(DEG_TO_BINANG((entry->rotY >> 7) & 0x1FF));
        cosY = Math_CosS(DEG_TO_BINANG((entry->rotY >> 7) & 0x1FF));
        sideFrom = (from->x - entry->pos.x) * sinY + (from->z - entry->pos.z) * cosY;
        sideTo = (to->x - entry->pos.x) * sinY + (to->z - entry->pos.z) * cosY;
        if ((sideFrom < 0.0f) != (sideTo < 0.0f)) {
            // Where the line meets the plane
            t = sideFrom / (sideFrom - sideTo);
        } else if (MIN(fabsf(sideFrom), fabsf(sideTo)) < margin) {
            // Its end nearer the plane
            t = (fabsf(sideFrom) < fabsf(sideTo)) ? 0.0f : 1.0f;
        } else {
            continue;
        }
        // Near enough the way's middle across, and up or down, it's through it (or by it)
        at.x = from->x + (to->x - from->x) * t - entry->pos.x;
        at.y = from->y + (to->y - from->y) * t - entry->pos.y;
        at.z = from->z + (to->z - from->z) * t - entry->pos.z;
        if ((fabsf(at.x * cosY - at.z * sinY) < MODVEHICLE_WAY_REACH) && (fabsf(at.y) < MODVEHICLE_WAY_REACH)) {
            return true;
        }
    }
    return false;
}

/**
 * Whether the line from `from` to `to` crosses a way between two rooms (ModVehicle_NearWay's, through its plane)
 */
static UNUSED s32 ModVehicle_CrossesWay(PlayState* play, Vec3f* from, Vec3f* to) {
    return ModVehicle_NearWay(play, from, to, 0.0f);
}

/**
 * Whether a bound from `from` to `to` (both on the ground: a leap) keeps to the rooms in a scene of several rooms:
 * nothing solid on the line between them `step` over their ground (a wall it would clear, as a wall between rooms
 * would be: higher than it steps), and no way between rooms crossed (ModVehicle_CrossesWay: borne over a loading
 * plane at a bound, Link could be past it before the room beyond has loaded, and the change would never finish).
 * Always true in a scene of one room
 */
static UNUSED s32 ModVehicle_BoundKeepsRooms(PlayState* play, Vec3f* from, Vec3f* to, f32 step) {
    Vec3f a;
    Vec3f b;

    if (play->roomList.count <= 1) {
        return true;
    }
    a = *from;
    a.y += step;
    b = *to;
    b.y += step;
    return !ModBoss_LineBlocked(play, &a, &b, NULL, NULL) && !ModVehicle_CrossesWay(play, from, to);
}

/**
 * Every frame it has him: Link at `seat` (in a scene of several rooms no higher than the rooms' loading planes take
 * him: ModVehicle_RoomsSeat, and never more than MODVEHICLE_WAY_GLIDE in a frame across a way between rooms), facing
 * `yaw`, still, not falling, its passenger
 */
static UNUSED void ModVehicle_Seat(PlayState* play, Actor* vehicle, Vec3f* seat, s16 yaw) {
    Player* player = GET_PLAYER(play);
    Vec3f at = *seat;
    f32 dist;

    ModVehicle_RoomsSeat(play, vehicle, &at);
    // A seat that jumps across a way between rooms, or by it (the colossus's, put back over its feet when the ground
    // behind it ends) would have him past the hall's planes before it saw him there, his side's room never loaded: by
    // a way he glides, a step a frame, which the hall sees as it sees him walk (ModVehicle_NearWay: never in a scene of
    // one room)
    if (ModVehicle_NearWay(play, &player->actor.world.pos, &at, MODVEHICLE_WAY_NEAR)) {
        dist = Math_Vec3f_DistXYZ(&player->actor.world.pos, &at);
        if (dist > MODVEHICLE_WAY_GLIDE) {
            at.x = player->actor.world.pos.x + (at.x - player->actor.world.pos.x) * (MODVEHICLE_WAY_GLIDE / dist);
            at.y = player->actor.world.pos.y + (at.y - player->actor.world.pos.y) * (MODVEHICLE_WAY_GLIDE / dist);
            at.z = player->actor.world.pos.z + (at.z - player->actor.world.pos.z) * (MODVEHICLE_WAY_GLIDE / dist);
            // And no higher than the planes take him where the step leaves him
            ModVehicle_RoomsSeat(play, vehicle, &at);
        }
    }
    player->actor.world.pos = at;
    player->actor.shape.rot.y = player->actor.world.rot.y = player->yaw = yaw;
    player->speedXZ = 0.0f;
    player->actor.velocity.x = player->actor.velocity.y = player->actor.velocity.z = 0.0f;
    player->fallStartHeight = at.y;
    player->actor.parent = vehicle;
}

/**
 * Whether Link was knocked out of the seat (hit, or something else took him over): out of the driving action, and no
 * cutscene has him
 */
static UNUSED s32 ModVehicle_KnockedOut(PlayState* play) {
    Player* player = GET_PLAYER(play);

    return !ModLink_Seated(player) && (player->csAction == PLAYER_CSACTION_NONE);
}

/**
 * Every frame Link's at its controls: A, B, R, Z and the stick are `owner`'s (claimed: an owner above it that wants one
 * has it instead, cleanly), and `controls` what it reads of them through the input arbiter. A is labelled `labelA` and
 * B `labelB`, or with Z held (its own), `labelZA` and `labelZB`: what they do then. False when it has none of them
 */
static UNUSED s32 ModVehicle_ControlsZ(PlayState* play, s32 owner, s32 labelA, s32 labelB, s32 labelZA, s32 labelZB,
                                       ModVehicleControls* controls) {
    s32 any = false;

    any |= ModInput_Claim(BTN_R, owner, MODINPUT_NO_LABEL);
    any |= ModInput_Claim(BTN_Z, owner, MODINPUT_NO_LABEL);
    any |= ModInput_Claim(MODINPUT_STICK, owner, MODINPUT_NO_LABEL);
    controls->heldZ = ModInput_Held(owner, BTN_Z);
    any |= ModInput_Claim(BTN_A, owner, controls->heldZ ? labelZA : labelA);
    any |= ModInput_Claim(BTN_B, owner, controls->heldZ ? labelZB : labelB);
    controls->heldA = ModInput_Held(owner, BTN_A);
    controls->heldB = ModInput_Held(owner, BTN_B);
    controls->heldR = ModInput_Held(owner, BTN_R);
    controls->pressA = ModInput_Pressed(owner, BTN_A);
    controls->pressB = ModInput_Pressed(owner, BTN_B);
    controls->pressR = ModInput_Pressed(owner, BTN_R);
    controls->pressZ = ModInput_Pressed(owner, BTN_Z);
    ModInput_Stick(owner, &controls->stickX, &controls->stickY);
    return any;
}

/**
 * The same, A labelled `labelA` and B `labelB` whether Z's held or not
 */
#define ModVehicle_Controls(play, owner, labelA, labelB, controls) \
    ModVehicle_ControlsZ(play, owner, labelA, labelB, labelA, labelB, controls)

/**
 * Link plays `anim` (gPlayerAnim_*) once in the seat, at `speed`, blending in over `morph` frames (the horn's lean):
 * only while he's in the driving action (ModBoss_PlayerAct plays only under the kit's hold, which isn't the seat)
 */
static UNUSED void ModVehicle_LinkAnim(PlayState* play, void* anim, f32 speed, f32 morph) {
    Player* player = GET_PLAYER(play);

    if (!ModLink_Seated(player)) {
        return;
    }
    PlayerAnimation_Change(play, &player->skelAnime, anim, speed, 0.0f, Animation_GetLastFrame(anim), ANIMMODE_ONCE,
                           morph);
}

/**
 * How high over `ground` a flying vehicle's skids may go: its top (`top` over its skids) kept under whatever's over it
 * (ModBoss_Headroom, up to `reach`), and in a scene of several rooms Link's seat (`seat` over its skids) no higher
 * than MODVEHICLE_ROOMS_SEAT, so he crosses the rooms' loading planes as on foot and never over a wall into a room
 * that isn't loaded. Below 0 where it doesn't fit at all
 */
static UNUSED f32 ModVehicle_FlyHeight(PlayState* play, Vec3f* ground, f32 reach, f32 top, f32 seat) {
    f32 clear = ModBoss_Headroom(play, ground, reach) - top;

    if ((play->roomList.count > 1) && (clear > MODVEHICLE_ROOMS_SEAT - seat)) {
        clear = MODVEHICLE_ROOMS_SEAT - seat;
    }
    return clear;
}

#endif
