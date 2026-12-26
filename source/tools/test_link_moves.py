#!/usr/bin/env python3
"""
Link's movement requests, contacts, falls and dash (src/code/z_mod_link_move.c, src/mod_link.h), run on the host with
no ROM: the file itself compiled by the host's GCC against stub headers that hold only what it reads (the game's
numbers from the decomp's own headers: the ground and ceiling flags, the actor categories, the collider shapes, Link's
forms; a Player of the fields it reads), then frames played through it as the game plays them: the collision pass
(ModHooks_OnBodies, Link's body against each other one as their last updates left them), the dispatcher's frameWorld
(only while time moves), the frame's asks (frameInput's rows), ModLink_MoveStart, Player's update (a jump started,
his gravity before the move, the move his velocity times the movement scale of 20 frames a second, the ground and the
ceiling, his fall's start and distance, his cylinder), ModLink_MoveEnd:

- ModLink_JumpFor: a jump of 3 heights rises 3 heights (132 units at his height of 44, within 2); a held jump cut at
  0.5 rises about 1 height for a 1-frame tap and more for 2 (both printed: the play test's bounds come from
  gModLinkMove.jumpRise, never from these); jumpRise is the rise Player gives the jump;
- JumpOnA: only in his own form, on his feet, with nothing A would talk to; the lock-on's takes kept Player's (the
  Z-targeting state passed); a press asks a held jump;
- a stomp: a body he comes down on (his collider's bottom before his last update no lower than its top, give or take a
  frame's fall), never one that rose into his feet; a bump from below; a body 5 units high landed on; his feet tucked
  (his collider's bottom, not his feet's place); a body of three spheres touched once; two bodies in one window; never
  a boss's nor one with MOD_ACTOR_NO_STOMP; a solid's top landed on and its underside hit (the game's ceiling bgId);
  what he's in a cutscene with never while he is, and again after it (Player keeps his last csActor);
  a roll into a tree (ModHooks_OnBonk);
- the bounce off a body in the frame he comes down on it (never off a solid, stopped time or not), and
  StompBounceOff asked after it, off that actor alone; ModLink_StompBounced: the window's body bounced off, never
  another, one unasked, a solid's, nor the window after; published with the stomp after stopped time;
- the window: published once in a frame the actors move in, read the frame after by a solid, empty in stopped time
  and published the first frame the actors move again; a scene start forgets it;
- falls: the gentlest scale and limit asked win; a fall scaled counts for that much of its height in Player's
  fallDistance while ModLink_Landed gives its whole height; Player beginning his fall again mid-way is followed;
  ModLink_Landed from the fall's peak: a high jump that lands where it began reads its rise (Player's fallDistance
  0), one bounced off a body the bounce's peak (Player's jump begins his fall again where he leaves);
- the drive (ModLink_Drive): GROUND writes his speed, way and facing only on his feet on the ground, AIR those and his
  speed up, gravity and fall's cap only while he's airborne off it; the newest asked wins; a jump asked the same frame
  still starts; it ends with MoveEnd; MoveEnd's bits (a steep wall and its yaw, never a shallow one; a ceiling; the
  ground touched) and ModLink_Motion (his speed and speed up as his update ended);
- phase 9's: WATER writes all six only while he swims in the water; GROUND acts locked on (MODLINK_MOVE_LOCKED), a jump
  asked with it starts there (one asked before the frame's drive too, the drive asked the frame before) and none
  without it; ModLink_DrivesGround with the frame; the lock-on's target only while
  locked; the put moves him first thing, once; MoveEnd's floor in any action, his depth in water, the wall's kind
  (climbable by its flags or flag 2, no grab by WALL_FLAG_0, a dyna-poly's actor and top touched, none off the wall);
  the bodies' pass: the first body touched and its top, a pole before it;
- the dash: a blink with no hold where he's free, refused where he isn't; a dash refused without its holder's
  ANIMATION hold, waiting while it hasn't begun, carried frame by frame, stopped where he is when the hold ends.

Run by scripts/check.sh.

Usage: test_link_moves.py <mod dir> <decomp dir>
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

failures = []


def check(what, ok):
    print(f"  {'ok  ' if ok else 'FAIL'} {what}")
    if not ok:
        failures.append(what)


def defines(text, names):
    """The #define lines of `names` in a header's text, as they are"""
    out = []
    for name in names:
        m = re.search(rf"^#define {name}\b.*$", text, re.M)
        if not m:
            raise SystemExit(f"test_link_moves: no #define {name} where it was looked for")
        out.append(m.group(0))
    return "\n".join(out)


def enum_block(text, name):
    """The typedef enum block that ends `} name;` in a header's text, as it is"""
    m = re.search(r"typedef enum\s*(?:\w+\s*)?\{[^{}]*\}\s*" + name + r"\s*;", text)
    if not m:
        raise SystemExit(f"test_link_moves: no enum {name} where it was looked for")
    return m.group(0)


STUB_GLOBAL = r"""
#ifndef GLOBAL_H
#define GLOBAL_H
#include "ultra64.h"
#include "z64math.h"
#define true 1
#define false 0
#define NULL ((void*)0)
#define MAX(a, b) ((a) > (b) ? (a) : (b))
#define SQ(x) ((x) * (x))
#define bzero(begin, length) memset((begin), 0, (length))
#define bcopy(src, dest, n) memmove((dest), (src), (n))
#define SHRT_MAX 32767
extern s16 gTestRegs[100];
#define REG(r) gTestRegs[r]
extern s16 gTestUpdateRate;
#define R_UPDATE_RATE gTestUpdateRate
@DEFINES@
@ENUMS@
typedef struct OSContPad { u16 button; s8 stick_x; s8 stick_y; u8 errno; } OSContPad;
typedef struct Input { OSContPad cur; OSContPad prev; OSContPad press; OSContPad rel; } Input;
typedef struct PosRot { Vec3f pos; Vec3s rot; } PosRot;
typedef struct ActorShape { Vec3s rot; } ActorShape;
typedef struct CollisionPoly { Vec3s normal; } CollisionPoly;
typedef struct Actor {
    s16 id;
    u8 category;
    PosRot world;
    Vec3f velocity;
    f32 gravity;
    f32 terminalVelocity;
    CollisionPoly* wallPoly;
    s16 wallYaw;
    u16 bgCheckFlags;
    ActorShape shape;
    s32 floorBgId;
    u8 wallBgId;
    f32 depthInWater;
} Actor;
typedef struct Collider { Actor* actor; u8 shape; } Collider;
typedef struct Cylinder16 { s16 radius; s16 height; s16 yShift; Vec3s pos; } Cylinder16;
typedef struct ColliderCylinder { Collider base; Cylinder16 dim; } ColliderCylinder;
typedef struct Sphere16 { Vec3s center; s16 radius; } Sphere16;
typedef struct ColliderJntSphElementDim { Sphere16 worldSphere; } ColliderJntSphElementDim;
typedef struct ColliderJntSphElement { ColliderJntSphElementDim dim; } ColliderJntSphElement;
typedef struct ColliderJntSph { Collider base; s32 count; ColliderJntSphElement* elements; } ColliderJntSph;
typedef struct ColliderSphereDim { Sphere16 worldSphere; } ColliderSphereDim;
typedef struct ColliderSphere { Collider base; ColliderSphereDim dim; } ColliderSphere;
typedef struct Player {
    Actor actor;
    ColliderCylinder cylinder;
    f32 speedXZ;
    s16 yaw;
    s16 fallStartHeight;
    s32 fallDistance;
    u8 transformation;
    s8 doorType;
    Actor* talkActor;
    Actor* interactRangeActor;
    Actor* rideActor;
    Actor* csActor;
    Actor* heldActor;
    u32 stateFlags1;
    u8 csAction;
    Actor* focusActor;
} Player;
typedef struct BgActor { f32 maxY; } BgActor;
typedef struct DynaCollisionContext { BgActor bgActors[BG_ACTOR_MAX]; } DynaCollisionContext;
typedef struct CollisionContext { s32 unused; DynaCollisionContext dyna; } CollisionContext;
typedef struct PlayState { u32 gameplayFrames; CollisionContext colCtx; Player* player; } PlayState;
#define GET_PLAYER(play) ((Player*)(play)->player)
#define GET_ACTIVE_CAM(play) NULL
f32 Math_SinS(s16 angle);
f32 Math_CosS(s16 angle);
s16 Camera_GetInputDirYaw(void* camera);
f32 Player_GetHeight(Player* player);
s32 Player_CheckHostileLockOn(Player* player);
s32 Player_FriendlyLockOnOrParallel(Player* player);
Actor* DynaPoly_GetActor(CollisionContext* colCtx, s32 bgId);
s32 SurfaceType_GetWallFlags(CollisionContext* colCtx, CollisionPoly* poly, s32 bgId);
s32 SurfaceType_CheckWallFlag2(CollisionContext* colCtx, CollisionPoly* poly, s32 bgId);
#endif
"""

# The boss kit's two calls the dash makes (its own header holds the whole kit)
STUB_BOSS = r"""
#ifndef MOD_BOSS_H
#define MOD_BOSS_H
void ModBoss_MovePlayer(struct PlayState* play, Vec3f* pos, s16 yaw);
s32 ModBoss_PlayerIsHeld(struct PlayState* play);
#endif
"""

DRIVER = r"""
#include <stdio.h>
#include <stdlib.h>
#include "global.h"
#include "mod_link.h"
#include "mod_input.h"
#include "mod_actor.h"
#include "mod_boss.h"
#include "mod_hold.h"

#define HEIGHT 44.0f
#define TERMINAL -20.0f
// Actor_UpdatePos's movement scale at the game's 20 frames a second (R_UPDATE_RATE 3, halved)
#define MOVE_SCALE 1.5f

s16 gTestRegs[100];
s16 gTestUpdateRate = 3;
s32 D_801ED8B4 = BGCHECK_SCENE;
ModHoldState gModHold;

static PlayState sPlay;
static Player sPlayer;
static Actor* sDyna[4];
static Actor* sImmune;
static Actor* sPole;
static s32 sWallFlags;
static s32 sWallFlag2;
static s32 sHoldKind = MOD_HOLD_NONE;
static s32 sHeld;
static s32 sCanAct = true;
static s32 sLockOn;
static s32 sPressed;
static u32 sTakes;
static s32 sClaims;
static s32 sMoves;

f32 Math_SinS(s16 angle) { return sinf(angle * (3.14159265f / 0x8000)); }
f32 Math_CosS(s16 angle) { return cosf(angle * (3.14159265f / 0x8000)); }
s16 Camera_GetInputDirYaw(void* camera) { return 0; }
f32 Player_GetHeight(Player* player) { return HEIGHT; }
s32 Player_CheckHostileLockOn(Player* player) { return sLockOn; }
s32 Player_FriendlyLockOnOrParallel(Player* player) { return false; }
Actor* DynaPoly_GetActor(CollisionContext* colCtx, s32 bgId) { return ((bgId >= 0) && (bgId < 4)) ? sDyna[bgId] : NULL; }
s32 ModLink_CanAct(PlayState* play, u32 needs) { return sCanAct; }
s32 ModActor_Has(Actor* actor, u32 trait) {
    return ((trait & MOD_ACTOR_NO_STOMP) && (actor == sImmune)) || ((trait & MOD_ACTOR_POLE) && (actor == sPole));
}
s32 SurfaceType_GetWallFlags(CollisionContext* colCtx, CollisionPoly* poly, s32 bgId) { return sWallFlags; }
s32 SurfaceType_CheckWallFlag2(CollisionContext* colCtx, CollisionPoly* poly, s32 bgId) { return sWallFlag2; }
Actor* ModVehicle_Current(PlayState* play) { return NULL; }
s32 ModHold_Kind(Player* player) { return sHoldKind; }
s32 ModBoss_PlayerIsHeld(PlayState* play) { return sHeld; }
void ModBoss_MovePlayer(PlayState* play, Vec3f* pos, s16 yaw) {
    sPlayer.actor.world.pos = *pos;
    sPlayer.actor.shape.rot.y = yaw;
    sPlayer.speedXZ = 0.0f;
    sMoves++;
}
s32 ModInput_ClaimIdleEx(u32 button, s32 owner, s32 label, u32 takes) {
    sTakes = takes;
    sClaims++;
    return true;
}
s32 ModInput_IdlePressed(s32 owner, u32 button) { return sPressed; }

// ---------------------------------------------------------------------------------------------------------------------
// The world: a floor (and the solid it belongs to), a ceiling, bodies, and whether time moves

typedef struct Body {
    Actor actor;
    ColliderCylinder cyl;
    ColliderJntSph jnt;
    ColliderJntSphElement elems[3];
    s32 on;
} Body;

static Body sBodies[3];
static f32 sFloor;
static s32 sFloorBg = BGCHECK_SCENE;
static f32 sCeiling = 100000.0f;
static s32 sCeilingBg = BGCHECK_SCENE;
static s32 sTime = true;
static u16 sPad;
static s32 sTuck;
static s32 sLandedFall = -1;
static s32 sJumped;
static f32 sTop;
static void (*sAsk)(void);
static s32 sReadBefore = -1;

static void Cyl(Body* b, s16 id, u8 cat, f32 x, f32 bottom, s16 height, s16 radius) {
    bzero(b, sizeof(*b));
    b->actor.id = id;
    b->actor.category = cat;
    b->cyl.base.actor = &b->actor;
    b->cyl.base.shape = COLSHAPE_CYLINDER;
    b->cyl.dim.pos.x = x;
    b->cyl.dim.pos.y = bottom;
    b->cyl.dim.height = height;
    b->cyl.dim.radius = radius;
    b->on = true;
}

static void Spheres(Body* b, s16 id, f32 y, s16 radius) {
    s32 i;

    bzero(b, sizeof(*b));
    b->actor.id = id;
    b->actor.category = ACTORCAT_ENEMY;
    b->jnt.base.actor = &b->actor;
    b->jnt.base.shape = COLSHAPE_JNTSPH;
    b->jnt.count = 3;
    b->jnt.elements = b->elems;
    for (i = 0; i < 3; i++) {
        b->elems[i].dim.worldSphere.center.x = (i - 1) * 15;
        b->elems[i].dim.worldSphere.center.y = y;
        b->elems[i].dim.worldSphere.radius = radius;
    }
    b->on = true;
}

static s32 Overlap(f32 x, f32 r, f32 bottom, f32 top) {
    Player* p = &sPlayer;
    f32 pb = p->cylinder.dim.pos.y + p->cylinder.dim.yShift;
    f32 pt = pb + p->cylinder.dim.height;

    return (fabsf(x - p->cylinder.dim.pos.x) < (r + p->cylinder.dim.radius)) && (pb < top) && (bottom < pt);
}

// The game's collision pass: his body against each other one as their last updates left them (Link on either side)
static void Collide(void) {
    s32 i;
    s32 j;

    for (i = 0; i < 3; i++) {
        Body* b = &sBodies[i];

        if (!b->on) {
            continue;
        }
        if (b->cyl.base.actor != NULL) {
            if (Overlap(b->cyl.dim.pos.x, b->cyl.dim.radius, b->cyl.dim.pos.y + b->cyl.dim.yShift,
                        b->cyl.dim.pos.y + b->cyl.dim.yShift + b->cyl.dim.height)) {
                if (i & 1) {
                    ModLink_OnBodies(&sPlay, &b->cyl.base, NULL, &sPlayer.cylinder.base, NULL);
                } else {
                    ModLink_OnBodies(&sPlay, &sPlayer.cylinder.base, NULL, &b->cyl.base, NULL);
                }
            }
        } else {
            for (j = 0; j < b->jnt.count; j++) {
                Sphere16* s = &b->elems[j].dim.worldSphere;

                if (Overlap(s->center.x, s->radius, s->center.y - s->radius, s->center.y + s->radius)) {
                    ModLink_OnBodies(&sPlay, &sPlayer.cylinder.base, NULL, &b->jnt.base, &b->elems[j]);
                }
            }
        }
    }
}

// One frame of the game's, as it plays Link's part
static void Frame(void) {
    PlayState* play = &sPlay;
    Player* p = &sPlayer;
    Input input;
    f32 v;
    u32 state;
    s32 grounded;

    play->gameplayFrames++;
    Collide();
    if (sReadBefore >= 0) {
        // A solid's update (before Player's): the window as it stands
        sReadBefore = ModLink_ContactCount(play);
    }
    if (sTime) {
        ModLink_FrameWorld(play, p);
    }
    if (sAsk != NULL) {
        sAsk();
    }
    bzero(&input, sizeof(input));
    input.cur.button = sPad;
    v = ModLink_MoveStart(play, p, &input);
    p->actor.bgCheckFlags &= ~(BGCHECKFLAG_GROUND_TOUCH | BGCHECKFLAG_CEILING);
    if (v > 0.0f) {
        // Player's jump (func_80834D50): his speed up, off the ground, his fall begun again where he leaves
        // (func_80834CD0)
        p->actor.velocity.y = v;
        p->fallStartHeight = p->actor.world.pos.y;
        p->actor.bgCheckFlags &= ~BGCHECKFLAG_GROUND;
        sJumped++;
    }
    if (p->actor.world.pos.y > sFloor) {
        p->actor.bgCheckFlags &= ~BGCHECKFLAG_GROUND;
    }
    grounded = (p->actor.bgCheckFlags & BGCHECKFLAG_GROUND) != 0;
    if (!grounded) {
        // His gravity before the move, then the ceiling and the ground
        p->actor.velocity.y += REG(68) / 100.0f;
        if (p->actor.velocity.y < TERMINAL) {
            p->actor.velocity.y = TERMINAL;
        }
        p->actor.world.pos.y += p->actor.velocity.y * MOVE_SCALE;
        if ((p->actor.velocity.y > 0.0f) && (p->actor.world.pos.y + HEIGHT >= sCeiling)) {
            p->actor.world.pos.y = sCeiling - HEIGHT;
            p->actor.velocity.y = 0.0f;
            p->actor.bgCheckFlags |= BGCHECKFLAG_CEILING;
            D_801ED8B4 = sCeilingBg;
        }
        if (p->actor.world.pos.y <= sFloor) {
            p->actor.world.pos.y = sFloor;
            p->actor.velocity.y = 0.0f;
            p->actor.bgCheckFlags |= BGCHECKFLAG_GROUND | BGCHECKFLAG_GROUND_TOUCH;
            p->actor.floorBgId = sFloorBg;
        }
    }
    grounded = (p->actor.bgCheckFlags & BGCHECKFLAG_GROUND) != 0;
    if (p->actor.world.pos.y > sTop) {
        sTop = p->actor.world.pos.y;
    }
    // His fall, as Player keeps it
    p->fallDistance = p->fallStartHeight - (s32)p->actor.world.pos.y;
    if (p->actor.bgCheckFlags & BGCHECKFLAG_GROUND_TOUCH) {
        sLandedFall = p->fallDistance;
    }
    if (grounded) {
        p->fallStartHeight = p->actor.world.pos.y;
    }
    // His cylinder (his feet tucked in the air: its bottom above them)
    p->cylinder.dim.pos.x = p->actor.world.pos.x;
    p->cylinder.dim.pos.y = p->actor.world.pos.y;
    p->cylinder.dim.yShift = (!grounded && sTuck) ? sTuck : 0;
    p->cylinder.dim.height = HEIGHT - p->cylinder.dim.yShift;
    state = grounded ? MODLINK_MOVE_ON_FEET : MODLINK_MOVE_AIRBORNE;
    ModLink_MoveEnd(play, p, state);
}

static void Frames(s32 n) {
    while (n-- > 0) {
        Frame();
    }
}

// A new scene with Link standing at `y` (or falling from it), two updates seen
static void Scene(f32 y, f32 floor) {
    Player* p = &sPlayer;

    bzero(sBodies, sizeof(sBodies));
    bzero(sDyna, sizeof(sDyna));
    sImmune = NULL;
    sPole = NULL;
    sWallFlags = 0;
    sWallFlag2 = 0;
    sFloor = floor;
    sFloorBg = BGCHECK_SCENE;
    sCeiling = 100000.0f;
    sCeilingBg = BGCHECK_SCENE;
    sTime = true;
    sPad = 0;
    sTuck = 0;
    sAsk = NULL;
    sPressed = false;
    sReadBefore = -1;
    bzero(p, sizeof(*p));
    p->actor.category = ACTORCAT_PLAYER;
    p->actor.world.pos.y = y;
    p->actor.floorBgId = BGCHECK_SCENE;
    p->actor.bgCheckFlags = (y <= floor) ? BGCHECKFLAG_GROUND : 0;
    p->fallStartHeight = y;
    p->transformation = PLAYER_FORM_HUMAN;
    p->doorType = PLAYER_DOORTYPE_NONE;
    p->cylinder.base.actor = &p->actor;
    p->cylinder.base.shape = COLSHAPE_CYLINDER;
    p->cylinder.dim.radius = 12;
    p->cylinder.dim.height = HEIGHT;
    p->cylinder.dim.pos.y = y;
    sPlay.player = p;
    ModLink_MoveSceneStart(&sPlay);
    Frames(2);
    sTop = p->actor.world.pos.y;
    sJumped = 0;
    sLandedFall = -1;
}

#define SAY(name, value) printf("%s %d\n", name, (int)(value))
#define SHOW(name, value) printf("= %s %.3f\n", name, (double)(value))

// ---------------------------------------------------------------------------------------------------------------------
// The asks each test's frames make (frameInput's rows, or an actor's update the frame before)

static ModLinkJump sJump;
static f32 sBounce;
static f32 sScales[2];
static f32 sLimit;

static void AskJumpOnA(void) {
    ModLink_JumpOnA(&sPlay, MODINPUT_OWNER_DEV_KIT, &sJump);
}

static void AskBounce(void) {
    ModLink_StompBounce(&sPlay, sBounce);
}

static void AskFall(void) {
    ModLink_FallScale(&sPlay, sScales[0]);
    ModLink_FallScale(&sPlay, sScales[1]);
    if (sLimit > 0.0f) {
        ModLink_FallLimit(&sPlay, sLimit);
        ModLink_FallLimit(&sPlay, sLimit * 2.0f);
    }
}

static void AskHover(void) {
    ModLink_AirVelocity(&sPlay, 0.0f);
}

// The drive (ModLink_Drive): Link put in a state as Player's last update ended (on his feet on the ground, or
// airborne off it), the drive asked, and MoveStart's writes read straight after it
static ModLinkDrive sDrive;

static void DriveState(s32 air) {
    Player* p = &sPlayer;

    Scene(air ? 50.0f : 0.0f, 0.0f);
    gModLinkMove.state = air ? MODLINK_MOVE_AIRBORNE : MODLINK_MOVE_ON_FEET;
    p->actor.bgCheckFlags = air ? 0 : BGCHECKFLAG_GROUND;
    p->speedXZ = 1.0f;
    p->yaw = 0x100;
    p->actor.shape.rot.y = 0x100;
    p->actor.velocity.y = -3.0f;
    p->actor.gravity = -1.0f;
    p->actor.terminalVelocity = -20.0f;
    sDrive.speed = -6.5f;
    sDrive.velocityY = 9.0f;
    sDrive.gravity = -2.5f;
    sDrive.terminal = -37.5f;
    sDrive.moveYaw = 0x4000;
    sDrive.faceYaw = 0x2000;
}

static f32 DriveStart(void) {
    Input input;

    bzero(&input, sizeof(input));
    return ModLink_MoveStart(&sPlay, &sPlayer, &input);
}

// What the ground's drive wrote: speed, way and facing, and nothing of the air
static s32 DroveGround(void) {
    Player* p = &sPlayer;

    return (p->speedXZ == sDrive.speed) && (p->yaw == sDrive.moveYaw) && (p->actor.shape.rot.y == sDrive.faceYaw) &&
           (p->actor.velocity.y == -3.0f) && (p->actor.gravity == -1.0f) && (p->actor.terminalVelocity == -20.0f);
}

static s32 DroveAir(void) {
    Player* p = &sPlayer;

    return (p->speedXZ == sDrive.speed) && (p->yaw == sDrive.moveYaw) && (p->actor.shape.rot.y == sDrive.faceYaw) &&
           (p->actor.velocity.y == sDrive.velocityY) && (p->actor.gravity == sDrive.gravity) &&
           (p->actor.terminalVelocity == sDrive.terminal);
}

static s32 Untouched(void) {
    Player* p = &sPlayer;

    return (p->speedXZ == 1.0f) && (p->yaw == 0x100) && (p->actor.shape.rot.y == 0x100) &&
           (p->actor.velocity.y == -3.0f) && (p->actor.gravity == -1.0f) && (p->actor.terminalVelocity == -20.0f);
}

static void DriveTests(void) {
    Player* p = &sPlayer;
    CollisionPoly wall;
    f32 speed;
    f32 vy;
    f32 v;

    // GROUND: on his feet on the ground only
    DriveState(false);
    sDrive.flags = MODLINK_DRIVE_GROUND;
    ModLink_Drive(&sPlay, &sDrive);
    DriveStart();
    SAY("drive_ground_on_his_feet", DroveGround());
    DriveState(true);
    sDrive.flags = MODLINK_DRIVE_GROUND;
    ModLink_Drive(&sPlay, &sDrive);
    DriveStart();
    SAY("drive_ground_not_in_the_air", Untouched());
    DriveState(false);
    gModLinkMove.state = 0;
    sDrive.flags = MODLINK_DRIVE_GROUND;
    ModLink_Drive(&sPlay, &sDrive);
    DriveStart();
    SAY("drive_ground_not_off_his_feet", Untouched());
    // AIR: airborne off the ground only, all six
    DriveState(true);
    sDrive.flags = MODLINK_DRIVE_AIR;
    ModLink_Drive(&sPlay, &sDrive);
    DriveStart();
    SAY("drive_air_all_six", DroveAir());
    DriveState(false);
    sDrive.flags = MODLINK_DRIVE_AIR;
    ModLink_Drive(&sPlay, &sDrive);
    DriveStart();
    SAY("drive_air_not_on_the_ground", Untouched());
    DriveState(true);
    p->actor.bgCheckFlags = BGCHECKFLAG_GROUND;
    sDrive.flags = MODLINK_DRIVE_AIR;
    ModLink_Drive(&sPlay, &sDrive);
    DriveStart();
    SAY("drive_air_not_grounded", Untouched());
    // The newest asked wins
    DriveState(false);
    sDrive.flags = MODLINK_DRIVE_GROUND;
    ModLink_Drive(&sPlay, &sDrive);
    sDrive.speed = 3.0f;
    ModLink_Drive(&sPlay, &sDrive);
    DriveStart();
    SAY("drive_newest_wins", p->speedXZ == 3.0f);
    // A jump the same frame still returns its velocity
    DriveState(false);
    sDrive.flags = MODLINK_DRIVE_GROUND;
    ModLink_Drive(&sPlay, &sDrive);
    ModLink_RequestJump(&sPlay, 12.0f);
    v = DriveStart();
    SAY("drive_jump_still_starts", (v == 12.0f) && DroveGround());
    // Cleared with the frame's requests
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_ON_FEET);
    SAY("drive_cleared_after_move_end", gModLinkMove.drive.flags == 0);
    DriveState(false);
    DriveStart();
    SAY("drive_none_unasked", Untouched());

    // MoveEnd's bits: a steep wall (and its yaw), a ceiling, the ground touched; a shallow wall isn't one
    DriveState(true);
    wall.normal.x = 0;
    wall.normal.y = 0;
    wall.normal.z = 0x7FFF;
    p->actor.wallPoly = &wall;
    p->actor.wallYaw = 0x1234;
    p->actor.bgCheckFlags = BGCHECKFLAG_WALL | BGCHECKFLAG_CEILING;
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_AIRBORNE);
    SAY("move_end_wall_and_ceiling", (gModLinkMove.state == (MODLINK_MOVE_AIRBORNE | MODLINK_MOVE_WALL |
                                                             MODLINK_MOVE_CEILING)) && (gModLinkMove.wallYaw == 0x1234));
    wall.normal.y = (s16)(0.7f * 0x7FFF);
    p->actor.wallYaw = 0x4321;
    p->actor.bgCheckFlags = BGCHECKFLAG_WALL | BGCHECKFLAG_GROUND | BGCHECKFLAG_GROUND_TOUCH;
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_ON_FEET);
    SAY("move_end_shallow_wall_isnt_landed_is",
        (gModLinkMove.state == (MODLINK_MOVE_ON_FEET | MODLINK_MOVE_LANDED | MODLINK_MOVE_FLOOR)) &&
            (gModLinkMove.wallYaw == 0x1234));
    // ModLink_Motion: his speed and speed up as his update ended
    p->speedXZ = 4.5f;
    p->actor.velocity.y = -7.0f;
    p->actor.bgCheckFlags = 0;
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_AIRBORNE);
    ModLink_Motion(&sPlay, &speed, &vy);
    SAY("motion_as_his_update_ended", (speed == 4.5f) && (vy == -7.0f) && (gModLinkMove.state == MODLINK_MOVE_AIRBORNE));
}

// Phase 9's: the water's drive, the lock-on's, the put, and what MoveEnd and the bodies' pass say of where he is
static void Phase9Tests(void) {
    Player* p = &sPlayer;
    CollisionPoly wall;
    Actor tree;
    Actor rock;
    Body body;
    Vec3f to;
    f32 top;
    f32 v;

    // WATER: swimming (Player's free swim, said as his update ended) and in the water only, all six as given
    DriveState(true);
    gModLinkMove.state = MODLINK_MOVE_SWIMMING;
    p->stateFlags1 = PLAYER_STATE1_8000000;
    sDrive.flags = MODLINK_DRIVE_WATER;
    ModLink_Drive(&sPlay, &sDrive);
    DriveStart();
    SAY("drive_water_all_six_swimming", DroveAir());
    DriveState(true);
    gModLinkMove.state = MODLINK_MOVE_SWIMMING;
    p->stateFlags1 = 0;
    sDrive.flags = MODLINK_DRIVE_WATER;
    ModLink_Drive(&sPlay, &sDrive);
    DriveStart();
    SAY("drive_water_not_out_of_the_water", Untouched());
    DriveState(true);
    p->stateFlags1 = PLAYER_STATE1_8000000;
    sDrive.flags = MODLINK_DRIVE_WATER;
    ModLink_Drive(&sPlay, &sDrive);
    DriveStart();
    SAY("drive_water_not_in_the_air", Untouched());
    p->stateFlags1 = 0;
    // LOCKED: the ground's drive acts there, and a jump asked with it starts; without the drive, no jump
    DriveState(false);
    gModLinkMove.state = MODLINK_MOVE_LOCKED;
    sDrive.flags = MODLINK_DRIVE_GROUND;
    ModLink_Drive(&sPlay, &sDrive);
    SAY("drives_ground_asked", ModLink_DrivesGround(&sPlay));
    SAY("locked_jump_with_the_drive", ModLink_RequestJump(&sPlay, 12.0f));
    v = DriveStart();
    SAY("drive_ground_locked_on", DroveGround() && (v == 12.0f));
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_LOCKED);
    SAY("drives_ground_ended_with_the_frame", !ModLink_DrivesGround(&sPlay));
    // A jump asked before this frame's drive (a body's moves ask the jump, then drive), the drive asked last frame:
    // his, and started once this frame's drive is asked
    gModLinkMove.state = MODLINK_MOVE_LOCKED;
    SAY("locked_jump_before_the_drive", ModLink_RequestJump(&sPlay, 12.0f));
    ModLink_Drive(&sPlay, &sDrive);
    v = DriveStart();
    SAY("locked_jump_before_the_drive_starts", DroveGround() && (v == 12.0f));
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_LOCKED);
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_LOCKED);
    DriveState(false);
    gModLinkMove.state = MODLINK_MOVE_LOCKED;
    SAY("locked_no_jump_without_the_drive", !ModLink_RequestJump(&sPlay, 12.0f));
    // The lock-on's target, only while locked
    p->focusActor = &tree;
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_LOCKED);
    SAY("locked_on_its_target", ModLink_LockedOn(&sPlay) == &tree);
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_ON_FEET);
    SAY("locked_on_none_unlocked", ModLink_LockedOn(&sPlay) == NULL);
    p->focusActor = NULL;
    // The put: first thing as his update begins (ModBoss_MovePlayer), once, ended with the frame
    DriveState(false);
    to.x = 30.0f;
    to.y = 77.0f;
    to.z = -5.0f;
    sMoves = 0;
    ModLink_Put(&sPlay, &to, 0x3000);
    DriveStart();
    SAY("put_moves_him", (sMoves == 1) && (p->actor.world.pos.y == 77.0f) && (p->actor.shape.rot.y == 0x3000));
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_ON_FEET);
    DriveStart();
    SAY("put_once", sMoves == 1);
    // MoveEnd: a floor in any action, his depth, the wall's kind and its dyna-poly's actor and top
    DriveState(true);
    p->actor.bgCheckFlags = BGCHECKFLAG_GROUND;
    p->actor.depthInWater = 31.5f;
    ModLink_MoveEnd(&sPlay, p, 0);
    SAY("move_end_floor_any_action", gModLinkMove.state == MODLINK_MOVE_FLOOR);
    SAY("water_depth", ModLink_WaterDepth(&sPlay) == 31.5f);
    p->stateFlags1 = 0;
    wall.normal.x = 0;
    wall.normal.y = 0;
    wall.normal.z = 0x7FFF;
    p->actor.wallPoly = &wall;
    p->actor.wallBgId = BGCHECK_SCENE;
    p->actor.bgCheckFlags = BGCHECKFLAG_WALL;
    sWallFlags = WALL_FLAG_1;
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_AIRBORNE);
    SAY("wall_climbable", ModLink_WallKind(&sPlay) == MODLINK_WALL_CLIMBABLE);
    sWallFlags = 0;
    sWallFlag2 = true;
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_AIRBORNE);
    SAY("wall_climbable_flag2", ModLink_WallKind(&sPlay) == MODLINK_WALL_CLIMBABLE);
    sWallFlag2 = false;
    sWallFlags = WALL_FLAG_0;
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_AIRBORNE);
    SAY("wall_no_grab", ModLink_WallKind(&sPlay) == MODLINK_WALL_NO_GRAB);
    SAY("wall_scene_touches_nothing", ModLink_Touching(&sPlay, &top) == NULL);
    sWallFlags = 0;
    bzero(&tree, sizeof(tree));
    sDyna[1] = &tree;
    sPlay.colCtx.dyna.bgActors[1].maxY = 140.0f;
    p->actor.wallBgId = 1;
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_AIRBORNE);
    SAY("wall_plain", ModLink_WallKind(&sPlay) == 0);
    SAY("touching_a_dyna_wall", (ModLink_Touching(&sPlay, &top) == &tree) && (top == 140.0f));
    p->actor.bgCheckFlags = 0;
    ModLink_MoveEnd(&sPlay, p, MODLINK_MOVE_AIRBORNE);
    SAY("touching_none_off_the_wall", (ModLink_Touching(&sPlay, NULL) == NULL) && (ModLink_WallKind(&sPlay) == 0));
    sDyna[1] = NULL;
    // The bodies' pass: the first body he overlaps, or a pole before it, with its top
    Scene(0.0f, 0.0f);
    bzero(&rock, sizeof(rock));
    Cyl(&body, 0x50, ACTORCAT_PROP, 0.0f, 0.0f, 30, 20);
    ModLink_OnBodies(&sPlay, &sPlayer.cylinder.base, NULL, &body.cyl.base, NULL);
    SAY("touching_a_body", (ModLink_Touching(&sPlay, &top) == &body.actor) && (top == 30.0f));
    sPole = &body.actor;
    Cyl((Body*)&body, 0x229, ACTORCAT_PROP, 0.0f, 10.0f, 200, 20);
    ModLink_OnBodies(&sPlay, &sPlayer.cylinder.base, NULL, &body.cyl.base, NULL);
    SAY("touching_a_pole_first", (ModLink_Touching(&sPlay, &top) == &body.actor) && (top == 210.0f));
}

// A held jump: A pressed and held for `held` frames (0: held all the way)
static f32 HeldJump(s32 held) {
    s32 i;

    Scene(0.0f, 0.0f);
    sJump.velocity = ModLink_JumpFor(&sPlay, 3.0f);
    sJump.speed = 0.0f;
    sJump.cut = 0.5f;
    sJump.yaw = 0;
    sJump.flags = 0;
    sAsk = AskJumpOnA;
    sPad = BTN_A;
    sPressed = true;
    Frame();
    sPressed = false;
    for (i = 1; i < 80; i++) {
        if ((held != 0) && (i >= held)) {
            sPad = 0;
        }
        Frame();
    }
    return sTop / HEIGHT;
}

int main(void) {
    Player* p = &sPlayer;
    ModLinkContact* c;
    ModLinkContact* d;
    f32 v;
    f32 rise;
    s32 i;
    s32 n;
    s32 first;
    Vec3f to;

    REG(68) = -100;

    // ModLink_JumpFor: 3 heights rise 3 heights; jumpRise is the rise Player gives it
    v = ModLink_JumpFor(&sPlay, 3.0f);
    SHOW("jump_for_3_heights_velocity", v);
    rise = HeldJump(0) * HEIGHT;
    SHOW("held_jump_rise", rise);
    SAY("held_jump_rises_3_heights", (rise > 3 * HEIGHT - 2.0f) && (rise < 3 * HEIGHT + 2.0f));
    SAY("held_jump_once", sJumped == 1);
    SAY("jump_rise_kept", fabsf(gModLinkMove.jumpRise - rise) < 1.0f);
    SAY("held_jump_landed_no_fall", sLandedFall == 0);
    // The cut: a tap rises about 1 height, 2 frames more, held 3
    rise = HeldJump(1);
    SHOW("tap_1_frame_heights", rise);
    SAY("tap_1_frame_about_1_height", (rise > 0.8f) && (rise < 1.2f));
    v = HeldJump(2);
    SHOW("tap_2_frames_heights", v);
    SAY("tap_2_frames_higher", (v > rise) && (v < 2.0f));
    SAY("held_jump_held_3_heights", HeldJump(60) > 2.9f);

    // ModLink_Landed from the fall's peak: a high jump that lands where it began fell its whole rise (Player's own
    // fallDistance none)
    Scene(0.0f, 0.0f);
    ModLink_RequestJump(&sPlay, ModLink_JumpFor(&sPlay, 3.0f));
    for (n = 0; (n < 80) && (sLandedFall < 0); n++) {
        Frame();
    }
    SHOW("landed_jump_3_heights", ModLink_Landed(&sPlay));
    SAY("landed_from_the_peak", (sLandedFall == 0) && (ModLink_Landed(&sPlay) > 3 * HEIGHT - 3) &&
                                     (abs(ModLink_Landed(&sPlay) - (s32)sTop) <= 1));
    // ...and from the bounce's peak once a bounce off a body began his fall again (lower than where he fell from)
    Scene(120.0f, 0.0f);
    Cyl(&sBodies[0], 0x20, ACTORCAT_ENEMY, 0.0f, 0.0f, 40, 20);
    sBounce = ModLink_JumpFor(&sPlay, 1.0f);
    sAsk = AskBounce;
    for (n = 0; (n < 60) && (sJumped == 0); n++) {
        Frame();
    }
    sAsk = NULL;
    sBodies[0].on = false;
    sTop = p->actor.world.pos.y;
    for (n = 0; (n < 80) && (sLandedFall < 0); n++) {
        Frame();
    }
    SHOW("landed_after_a_bounce", ModLink_Landed(&sPlay));
    SAY("landed_from_the_bounce_peak", (sJumped == 1) && (ModLink_Landed(&sPlay) < 110) &&
                                            (abs(ModLink_Landed(&sPlay) - (s32)sTop) <= 1));

    // JumpOnA: his own form, on his feet, nothing at hand; the lock-on's jump attack stays his
    Scene(0.0f, 0.0f);
    sJump.velocity = ModLink_JumpFor(&sPlay, 3.0f);
    sJump.cut = 0.5f;
    sPressed = true;
    sClaims = 0;
    p->transformation = PLAYER_FORM_GORON;
    SAY("jump_on_a_human_only", !ModLink_JumpOnA(&sPlay, MODINPUT_OWNER_DEV_KIT, &sJump) && (sClaims == 0));
    p->transformation = PLAYER_FORM_HUMAN;
    p->talkActor = &sBodies[0].actor;
    SAY("jump_on_a_not_while_talk", !ModLink_JumpOnA(&sPlay, MODINPUT_OWNER_DEV_KIT, &sJump) && (sClaims == 0));
    p->talkActor = NULL;
    p->doorType = PLAYER_DOORTYPE_HANDLE;
    SAY("jump_on_a_not_at_door", !ModLink_JumpOnA(&sPlay, MODINPUT_OWNER_DEV_KIT, &sJump) && (sClaims == 0));
    p->doorType = PLAYER_DOORTYPE_NONE;
    sPressed = false;
    SAY("jump_on_a_claims_unpressed", !ModLink_JumpOnA(&sPlay, MODINPUT_OWNER_DEV_KIT, &sJump) && (sClaims == 1) &&
                                          (sTakes == MODINPUT_IDLE_TAKES_ROLL));
    sLockOn = true;
    ModLink_JumpOnA(&sPlay, MODINPUT_OWNER_DEV_KIT, &sJump);
    SAY("jump_on_a_z_targeting", sTakes == (MODINPUT_IDLE_TAKES_ROLL | MODINPUT_IDLE_Z_TARGETING));
    sLockOn = false;
    sPressed = true;
    SAY("jump_on_a_pressed_held", ModLink_JumpOnA(&sPlay, MODINPUT_OWNER_DEV_KIT, &sJump) &&
                                      (gModLinkMove.jumpFlags & MODLINK_JUMP_HELD) && (gModLinkMove.jumpCut == 0.5f));
    sPressed = false;
    Frame();
    SAY("jump_on_a_jumped", sJumped == 1);
    SAY("request_jump_not_in_air", !ModLink_RequestJump(&sPlay, 10.0f));
    Frames(40);

    // A stomp from above, the bounce off it at once, and the window: published once, read by a solid the frame after
    Scene(120.0f, 0.0f);
    Cyl(&sBodies[0], 0x10, ACTORCAT_ENEMY, 0.0f, 0.0f, 40, 20);
    sBounce = ModLink_JumpFor(&sPlay, 1.5f);
    sAsk = AskBounce;
    for (n = 0; (n < 60) && !ModLink_Stomped(&sPlay, &sBodies[0].actor); n++) {
        Frame();
    }
    c = ModLink_Contact(&sPlay, MODLINK_CONTACT_STOMP, &sBodies[0].actor);
    SAY("stomp_from_above", (c != NULL) && !c->solid && (c->id == 0x10) && (c->speedY < 0.0f));
    SAY("stomp_bounced_at_once", (sJumped == 1) && (fabsf(p->actor.velocity.y - (sBounce - 1.0f)) < 0.01f));
    SAY("stomp_bounced_asked", ModLink_StompBounced(&sPlay, &sBodies[0].actor) &&
                                    !ModLink_StompBounced(&sPlay, &sBodies[1].actor));
    SAY("stomp_one_contact", ModLink_ContactCount(&sPlay) == 1);
    sReadBefore = 0;
    Frame();
    SAY("window_read_by_a_solid_the_frame_after", sReadBefore == 1);
    SAY("window_once", !ModLink_Stomped(&sPlay, &sBodies[0].actor));
    SAY("stomp_bounced_once", !ModLink_StompBounced(&sPlay, &sBodies[0].actor));
    sReadBefore = -1;
    Frames(3);
    SAY("bounce_only_as_he_comes_down", sJumped == 1);

    // StompBounceOff: asked after the stomp was seen (an actor after Player), off that actor alone
    Scene(120.0f, 0.0f);
    Cyl(&sBodies[0], 0x11, ACTORCAT_ENEMY, 0.0f, 0.0f, 40, 20);
    for (n = 0; (n < 60) && !ModLink_Stomped(&sPlay, &sBodies[0].actor); n++) {
        Frame();
    }
    SAY("bounce_off_none_unasked", sJumped == 0);
    SAY("stomp_not_bounced_unasked", ModLink_Stomped(&sPlay, &sBodies[0].actor) &&
                                          !ModLink_StompBounced(&sPlay, &sBodies[0].actor));
    ModLink_StompBounceOff(&sPlay, &sBodies[1].actor, 9.0f);
    Frame();
    SAY("bounce_off_another_actor_not", sJumped == 0);
    Scene(120.0f, 0.0f);
    Cyl(&sBodies[0], 0x11, ACTORCAT_ENEMY, 0.0f, 0.0f, 40, 20);
    for (n = 0; (n < 60) && !ModLink_Stomped(&sPlay, &sBodies[0].actor); n++) {
        Frame();
    }
    ModLink_StompBounceOff(&sPlay, &sBodies[0].actor, 9.0f);
    Frame();
    SAY("bounce_off_asked_after", (sJumped == 1) && (fabsf(p->actor.velocity.y - 8.0f) < 0.01f));

    // Never one that rose into his feet: he hovers (sinking 1 a frame) and the body's top comes up past them
    Scene(50.0f, 0.0f);
    sAsk = AskHover;
    Frames(2);
    Cyl(&sBodies[0], 0x12, ACTORCAT_ENEMY, 0.0f, 0.0f, 25, 20);
    Frame();
    sBodies[0].cyl.dim.height = 70;
    Frames(2);
    SAY("no_stomp_body_rose_into_feet", (gModLinkContacts.outCount == 0) && (gModLinkContacts.pendingCount == 0));

    // A bump from below: he jumps into a body over him
    Scene(0.0f, 0.0f);
    Cyl(&sBodies[1], 0x13, ACTORCAT_ENEMY, 0.0f, 60.0f, 40, 20);
    for (n = 0; (n < 30) && !ModLink_Bumped(&sPlay, &sBodies[1].actor); n++) {
        if (n == 0) {
            ModLink_RequestJump(&sPlay, ModLink_JumpFor(&sPlay, 3.0f));
        }
        Frame();
    }
    c = ModLink_Contact(&sPlay, MODLINK_CONTACT_BUMP, NULL);
    SAY("bump_from_below", (c != NULL) && (c->actor == &sBodies[1].actor) && (c->speedY > 0.0f));
    SAY("bump_not_stomp", !ModLink_Stomped(&sPlay, NULL));

    // A body 5 units high, landed on from a fall at his fastest
    Scene(300.0f, 0.0f);
    Cyl(&sBodies[0], 0x14, ACTORCAT_ENEMY, 0.0f, 0.0f, 5, 20);
    first = -1;
    for (n = 0; n < 40; n++) {
        Frame();
        if ((first < 0) && ModLink_Stomped(&sPlay, &sBodies[0].actor)) {
            first = n;
        }
    }
    SAY("stomp_body_5_high", first >= 0);

    // His feet tucked: his collider's bottom, not his feet, comes down on it (slowly: the margin is 4)
    Scene(80.0f, 0.0f);
    sTuck = 30;
    sLimit = 2.0f;
    sScales[0] = sScales[1] = 1.0f;
    sAsk = AskFall;
    Frame();
    Cyl(&sBodies[0], 0x15, ACTORCAT_ENEMY, 0.0f, 0.0f, 40, 20);
    for (n = 0; (n < 60) && !ModLink_Stomped(&sPlay, &sBodies[0].actor); n++) {
        Frame();
    }
    SAY("stomp_feet_tucked",
        ModLink_Stomped(&sPlay, &sBodies[0].actor) && (p->actor.world.pos.y < 40.0f - 30.0f + 4.0f));
    // (The limit as his update begins, then his gravity)
    SAY("fall_limit_gentlest", fabsf(p->actor.velocity.y + 2.0f + 1.0f) < 0.01f);
    sLimit = 0.0f;

    // A body of three spheres, all three touched in one pass: one contact
    Scene(200.0f, 0.0f);
    Spheres(&sBodies[0], 0x16, 20.0f, 10);
    for (n = 0; (n < 40) && (ModLink_ContactCount(&sPlay) == 0); n++) {
        Frame();
    }
    SAY("spheres_one_contact", (ModLink_ContactCount(&sPlay) == 1) &&
                                   ModLink_Stomped(&sPlay, &sBodies[0].actor));

    // Two bodies in one window: both listed
    Scene(200.0f, 0.0f);
    Cyl(&sBodies[0], 0x17, ACTORCAT_ENEMY, -10.0f, 0.0f, 40, 10);
    Cyl(&sBodies[1], 0x18, ACTORCAT_NPC, 10.0f, 0.0f, 40, 10);
    for (n = 0; (n < 40) && (ModLink_ContactCount(&sPlay) == 0); n++) {
        Frame();
    }
    c = ModLink_ContactAt(&sPlay, 0);
    d = ModLink_ContactAt(&sPlay, 1);
    SAY("two_stomps_one_window", (ModLink_ContactCount(&sPlay) == 2) && (c != NULL) && (d != NULL) &&
                                     (c->actor != d->actor) && (c->kind == MODLINK_CONTACT_STOMP) &&
                                     (d->kind == MODLINK_CONTACT_STOMP) && (ModLink_ContactAt(&sPlay, 2) == NULL));

    // Never a boss's, nor one with MOD_ACTOR_NO_STOMP
    Scene(200.0f, 0.0f);
    Cyl(&sBodies[0], 0x19, ACTORCAT_BOSS, -10.0f, 0.0f, 40, 10);
    Cyl(&sBodies[1], 0x1A, ACTORCAT_ENEMY, 10.0f, 0.0f, 40, 10);
    sImmune = &sBodies[1].actor;
    n = 0;
    for (i = 0; i < 40; i++) {
        Frame();
        n += ModLink_ContactCount(&sPlay);
    }
    SAY("boss_and_no_stomp_never", (n == 0) && (gModLinkContacts.dropped == 0));

    // A solid's top landed on: a stomp, never bounced off; its underside hit as he rises: a bump
    Scene(100.0f, 0.0f);
    Cyl(&sBodies[2], 0x1B, ACTORCAT_BG, 500.0f, 0.0f, 0, 0);
    sBodies[2].on = false;
    sDyna[1] = &sBodies[2].actor;
    sFloorBg = 1;
    sBounce = 12.0f;
    sAsk = AskBounce;
    for (n = 0; (n < 40) && (ModLink_ContactCount(&sPlay) == 0); n++) {
        Frame();
    }
    c = ModLink_Contact(&sPlay, MODLINK_CONTACT_STOMP, &sBodies[2].actor);
    SAY("solid_top_stomp", (c != NULL) && c->solid);
    SAY("solid_landed_fall", ModLink_Landed(&sPlay) == 100);
    SAY("solid_never_bounced_off", sJumped == 0);
    SAY("solid_never_stomp_bounced", !ModLink_StompBounced(&sPlay, &sBodies[2].actor));
    // What he's in a cutscene with never counts, but Player keeps his last cutscene's csActor after it: a holder that
    // let him go (a blade rest after its put-down) counts again
    for (i = 0; i < 2; i++) {
        Scene(100.0f, 0.0f);
        Cyl(&sBodies[2], 0x1D, ACTORCAT_BG, 500.0f, 0.0f, 0, 0);
        sBodies[2].on = false;
        sDyna[1] = &sBodies[2].actor;
        sFloorBg = 1;
        p->csActor = &sBodies[2].actor;
        p->csAction = (i == 0) ? PLAYER_CSACTION_NONE : PLAYER_CSACTION_1;
        first = false;
        for (n = 0; n < 40; n++) {
            Frame();
            first = first || (ModLink_Contact(&sPlay, MODLINK_CONTACT_STOMP, &sBodies[2].actor) != NULL);
        }
        if (i == 0) {
            SAY("solid_last_cutscene_actor_counts_after_it", first);
        } else {
            SAY("solid_cutscene_actor_never_during_it", !first && (p->actor.bgCheckFlags & BGCHECKFLAG_GROUND));
        }
    }
    Scene(0.0f, 0.0f);
    Cyl(&sBodies[2], 0x1C, ACTORCAT_BG, 500.0f, 0.0f, 0, 0);
    sBodies[2].on = false;
    sDyna[2] = &sBodies[2].actor;
    sCeiling = 100.0f;
    sCeilingBg = 2;
    ModLink_RequestJump(&sPlay, ModLink_JumpFor(&sPlay, 3.0f));
    for (n = 0; (n < 30) && (ModLink_ContactCount(&sPlay) == 0); n++) {
        Frame();
    }
    c = ModLink_Contact(&sPlay, MODLINK_CONTACT_BUMP, &sBodies[2].actor);
    SAY("solid_underside_bump", (c != NULL) && c->solid && (c->speedY > 0.0f));
    sCeilingBg = BGCHECK_SCENE;
    D_801ED8B4 = BGCHECK_SCENE;

    // A roll into a tree
    Scene(0.0f, 0.0f);
    ModLink_OnBonk(&sPlay, &sBodies[0].actor);
    Frame();
    SAY("roll_bonked", (ModLink_Bonked(&sPlay) == &sBodies[0].actor) &&
                           ModLink_Contact(&sPlay, MODLINK_CONTACT_ROLL, NULL) != NULL);
    Frame();
    SAY("roll_once", ModLink_Bonked(&sPlay) == NULL);

    // Stopped time: the window empty while the actors are frozen, no bounce twice, the stomp published the first frame
    // they move again (the frame after time moves), and read by a solid the frame after that
    Scene(120.0f, 0.0f);
    Cyl(&sBodies[0], 0x1D, ACTORCAT_ENEMY, 0.0f, 0.0f, 40, 20);
    sTime = false;
    sBounce = 6.0f;
    sAsk = AskBounce;
    n = 0;
    for (i = 0; i < 40; i++) {
        Frame();
        n += ModLink_ContactCount(&sPlay);
    }
    SAY("world_window_empty", (n == 0) && (gModLinkContacts.pendingCount == 1));
    SAY("world_bounced", sJumped >= 1);
    sAsk = NULL;
    sBodies[0].on = false;
    sTime = true;
    Frame();
    SAY("world_first_frame_not_yet", ModLink_ContactCount(&sPlay) == 0);
    Frame();
    SAY("world_published_when_they_move", ModLink_Stomped(&sPlay, &sBodies[0].actor));
    SAY("world_bounce_published", ModLink_StompBounced(&sPlay, &sBodies[0].actor));
    sReadBefore = 0;
    Frame();
    SAY("world_read_by_a_solid_after", sReadBefore == 1);
    SAY("world_once", ModLink_ContactCount(&sPlay) == 0);
    sReadBefore = -1;

    // A scene start forgets it all
    Scene(120.0f, 0.0f);
    Cyl(&sBodies[0], 0x1E, ACTORCAT_ENEMY, 0.0f, 0.0f, 40, 20);
    sBounce = 6.0f;
    sAsk = AskBounce;
    for (n = 0; (n < 60) && !ModLink_Stomped(&sPlay, &sBodies[0].actor); n++) {
        Frame();
    }
    i = gModLinkContacts.bounced;
    ModLink_MoveSceneStart(&sPlay);
    SAY("scene_start_forgets_bounce", i && !gModLinkContacts.bounced);
    SAY("scene_start_forgets", (ModLink_ContactCount(&sPlay) == 0) && (ModLink_Landed(&sPlay) == -1) &&
                                   (gModLinkContacts.pendingCount == 0) && (gModLinkDash.left == 0));
    // ...and the first collision pass after it counts nothing (no body before is known)
    ModLink_OnBodies(&sPlay, &p->cylinder.base, NULL, &sBodies[0].cyl.base, NULL);
    ModLink_OnBodies(&sPlay, &p->cylinder.base, NULL, NULL, NULL);
    SAY("scene_start_first_pass_none", gModLinkContacts.pendingCount == 0);

    // Falls: the gentlest scale wins; Player's fallDistance counts that much, ModLink_Landed the whole fall
    Scene(1000.0f, 1000.0f);
    sScales[0] = 0.5f;
    sScales[1] = 0.1f;
    sAsk = AskFall;
    sFloor = 0.0f;
    for (n = 0; (n < 200) && (sLandedFall < 0); n++) {
        Frame();
    }
    // (Written as his update begins: up to a frame's fall more, his speed at the movement scale)
    SHOW("fall_1000_scaled_0_1", sLandedFall);
    SAY("fall_scaled", (sLandedFall >= 99) && (sLandedFall <= 100 - TERMINAL * MOVE_SCALE));
    SAY("fall_landed_whole", (ModLink_Landed(&sPlay) >= 999) && (ModLink_Landed(&sPlay) <= 1001));
    // Player begins his fall again mid-way (a ledge, the water): followed
    Scene(1000.0f, 1000.0f);
    sScales[0] = sScales[1] = 0.1f;
    sAsk = AskFall;
    sFloor = 0.0f;
    for (n = 0; (n < 200) && (sLandedFall < 0); n++) {
        if ((p->actor.world.pos.y < 520.0f) && (p->actor.world.pos.y > 490.0f)) {
            p->fallStartHeight = p->actor.world.pos.y;
        }
        Frame();
    }
    SHOW("fall_begun_again_at_500_scaled_0_1", sLandedFall);
    SAY("fall_begun_again", (sLandedFall >= 45) && (sLandedFall <= 55 - TERMINAL * MOVE_SCALE) &&
                                (ModLink_Landed(&sPlay) < 520) && (ModLink_Landed(&sPlay) > 470));
    // Unscaled, Player's own
    Scene(400.0f, 400.0f);
    sFloor = 0.0f;
    for (n = 0; (n < 200) && (sLandedFall < 0); n++) {
        Frame();
    }
    SAY("fall_unscaled", (sLandedFall >= 399) && (sLandedFall <= 401) && (ModLink_Landed(&sPlay) == sLandedFall));
    Frame();
    SAY("fall_height_none_on_the_ground", ModLink_FallHeight(&sPlay) == 0);

    // The dash: a blink with no hold, where he's free
    Scene(0.0f, 0.0f);
    to.x = 100.0f;
    to.y = 0.0f;
    to.z = 50.0f;
    sMoves = 0;
    SAY("blink_go", (ModLink_Dash(&sPlay, NULL, &to, 0x4000, 0, MODLINK_DASH_ON_FOOT) == MODLINK_DASH_GO) &&
                        (sMoves == 1) && (gModLinkDash.result == MODLINK_DASH_DONE) && (p->actor.world.pos.x == 100.0f));
    SAY("blink_needs_on_foot", ModLink_Dash(&sPlay, NULL, &to, 0, 0, 0) == MODLINK_DASH_NOT_HELD);
    SAY("blink_no_frames", ModLink_Dash(&sPlay, NULL, &to, 0, 4, MODLINK_DASH_ON_FOOT) == MODLINK_DASH_NOT_HELD);
    sCanAct = false;
    SAY("blink_not_while_held", ModLink_Dash(&sPlay, NULL, &to, 0, 0, MODLINK_DASH_ON_FOOT) == MODLINK_DASH_NOT_HELD);
    sCanAct = true;
    p->stateFlags1 = PLAYER_STATE1_800000;
    SAY("dash_not_on_epona", ModLink_Dash(&sPlay, NULL, &to, 0, 0, MODLINK_DASH_ON_FOOT) == MODLINK_DASH_ROOM);
    p->stateFlags1 = 0;
    // A dash: its holder's ANIMATION hold, begun
    SAY("dash_not_held", ModLink_Dash(&sPlay, &sBodies[0].actor, &to, 0, 4, 0) == MODLINK_DASH_NOT_HELD);
    gModHold.by = &sBodies[0].actor;
    gModHold.kind = MOD_HOLD_ANIMATION;
    sHoldKind = MOD_HOLD_PENDING;
    SAY("dash_waits_for_the_hold", ModLink_Dash(&sPlay, &sBodies[0].actor, &to, 0, 4, 0) == MODLINK_DASH_WAIT);
    sHoldKind = MOD_HOLD_ANIMATION;
    sHeld = true;
    to.x = 200.0f;
    sMoves = 0;
    SAY("dash_go", ModLink_Dash(&sPlay, &sBodies[0].actor, &to, 0, 4, 0) == MODLINK_DASH_GO);
    SAY("dash_dashing", ModLink_Dashing(&sPlay, &sBodies[0].actor) == 4);
    SAY("dash_not_anothers", ModLink_Dashing(&sPlay, &sBodies[1].actor) == 0);
    Frame();
    SAY("dash_a_quarter", fabsf(p->actor.world.pos.x - 125.0f) < 0.01f);
    Frames(3);
    SAY("dash_arrived", (fabsf(p->actor.world.pos.x - 200.0f) < 0.01f) && (sMoves == 4) &&
                            (gModLinkDash.result == MODLINK_DASH_DONE) && (gModLinkDash.left == 0));
    // ...stopped where he is when the hold ends
    to.x = 400.0f;
    ModLink_Dash(&sPlay, &sBodies[0].actor, &to, 0, 4, 0);
    Frame();
    sHoldKind = MOD_HOLD_NONE;
    Frame();
    SAY("dash_stopped_hold_ended", (fabsf(p->actor.world.pos.x - 250.0f) < 0.01f) &&
                                       (gModLinkDash.result == MODLINK_DASH_NOT_HELD) && (gModLinkDash.left == 0));
    DriveTests();
    Phase9Tests();
    return 0;
}
"""


def main():
    mod = Path(sys.argv[1]).resolve()
    decomp = Path(sys.argv[2]).resolve()
    inc = decomp / "include"
    os_cont = (inc / "PR/os_cont.h").read_text()
    controller = (inc / "controller.h").read_text()
    interface = (inc / "z64interface.h").read_text()
    actor = (inc / "z64actor.h").read_text()
    bgcheck = (inc / "z64bgcheck.h").read_text()
    colcheck = (inc / "z64collision_check.h").read_text()
    player = (inc / "z64player.h").read_text()
    stub_global = STUB_GLOBAL.replace("@DEFINES@", "\n".join([
        defines(os_cont, ["A_BUTTON"]),
        defines(controller, ["BTN_A"]),
        defines(actor, ["BGCHECKFLAG_GROUND", "BGCHECKFLAG_GROUND_TOUCH", "BGCHECKFLAG_WALL", "BGCHECKFLAG_CEILING"]),
        defines(bgcheck, ["BG_ACTOR_MAX", "BGCHECK_SCENE", "COLPOLY_GET_NORMAL", "WALL_FLAG_0", "WALL_FLAG_1",
                          "WALL_FLAG_3"]),
        defines(player, ["PLAYER_STATE1_800000", "PLAYER_STATE1_8000000"]),
    ])).replace("@ENUMS@", "\n".join([
        enum_block(interface, "DoAction"),
        enum_block(actor, "ActorType"),
        enum_block(colcheck, "ColliderShape"),
        enum_block(player, "PlayerTransformation"),
        enum_block(player, "PlayerDoorType"),
        enum_block(player, "PlayerCsAction"),
    ]))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "ultra64.h").write_text(
            "#ifndef ULTRA64_H\n#define ULTRA64_H\n#include <string.h>\n#include <math.h>\n"
            "typedef signed char s8;\ntypedef unsigned char u8;\ntypedef short s16;\ntypedef unsigned short u16;\n"
            "typedef int s32;\ntypedef unsigned int u32;\ntypedef float f32;\n#endif\n")
        (tmp / "z64math.h").write_text(
            "#ifndef Z64MATH_H\n#define Z64MATH_H\n#include \"ultra64.h\"\n"
            "typedef struct Vec3f { f32 x, y, z; } Vec3f;\ntypedef struct Vec3s { s16 x, y, z; } Vec3s;\n#endif\n")
        (tmp / "global.h").write_text(stub_global)
        (tmp / "mod_boss.h").write_text(STUB_BOSS)
        (tmp / "driver.c").write_text(DRIVER)
        exe = tmp / "test_link_moves"
        cmd = ["gcc", "-std=gnu89", "-w", "-I", str(tmp), "-I", str(mod / "src"), "-o", str(exe),
               str(tmp / "driver.c"), str(mod / "src/code/z_mod_link_move.c"), "-lm"]
        built = subprocess.run(cmd, capture_output=True, text=True)
        if built.returncode != 0:
            print(built.stdout + built.stderr)
            raise SystemExit("test_link_moves: z_mod_link_move.c didn't build on the host against the stubs")
        run = subprocess.run([str(exe)], capture_output=True, text=True)
        if run.returncode != 0:
            print(run.stdout + run.stderr)
            raise SystemExit(f"test_link_moves: the driver stopped ({run.returncode})")
    count = 0
    for line in run.stdout.splitlines():
        if line.startswith("= "):
            _, name, value = line.split()
            print(f"  {name.replace('_', ' ')}: {value}")
            continue
        name, value = line.split()
        check(name.replace("_", " "), value == "1")
        count += 1
    print(f"== Link's moves on the host: {count} checks, {len(failures)} failed")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
