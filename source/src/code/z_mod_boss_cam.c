/*
 * File: z_mod_boss_cam.c
 * Description: Mod - the boss kit's cutscene camera (see mod_boss_cam.h)
 *
 * ModBossCam and the kit's quake. Everything here runs from a boss's own update, so a time stop freezes it with the
 * boss.
 */

#include "global.h"
#include "mod_boss.h"
#include "mod_hold.h"
#include "z64shrink_window.h"
#include "z64quake.h"
#include "z64rumble.h"

// The cutscene cameras stay this high above the ground under them, looking for it from this much higher (so they
// aren't lifted onto a roof they're under)
#define CAM_GROUND_CLEARANCE 30.0f
#define CAM_GROUND_PROBE 110.0f
// A sub-camera's own field of view (Camera_Init)
#define CAM_FOV MODBOSSCAM_FOV
// A kick springs back by this much of itself a frame, and is over under this many degrees
#define CAM_KICK_BACK 0.8f
#define CAM_KICK_DONE 0.1f
// A two-shot is never closer than this
#define CAM_TWO_SHOT_MIN 120.0f
// A camera for play lent to the game for Link's own view stays lent this many frames from the press (Player's look or
// aim has set the game's camera's mode by then), and then for as long as that mode lasts
#define CAM_LEND_FRAMES 3

// The camera for play driving the game's main camera (MODBOSSCAM_ID_MAIN: one at a time), and the frames it's still
// lent to the game for (ModBossCam_FrameInput)
static ModBossCam* sPlayCam;
static s16 sLent;

void ModBossCam_Init(ModBossCam* cam) {
    cam->id = SUB_CAM_ID_DONE;
    cam->keepInSight = true;
    cam->noHold = false;
    cam->holdAfloat = false;
    cam->holdWait = false;
    cam->haltActors = 0;
    cam->hideLink = 0;
    cam->blur = false;
    cam->linkAnim = NULL;
    cam->fov = 0.0f;
}

s32 ModBossCam_Free(PlayState* play) {
    s32 i;

    for (i = CAM_ID_SUB_FIRST; i < NUM_CAMS; i++) {
        if (play->cameraPtrs[i] == NULL) {
            return true;
        }
    }
    return false;
}

s32 ModBossCam_Start(ModBossCam* cam, PlayState* play, Actor* boss) {
    Camera* activeCam = GET_ACTIVE_CAM(play);
    s32 i;

    if (cam->id != SUB_CAM_ID_DONE) {
        return true;
    }
    // A sub-camera has to be free (the game has three, and its own cutscenes take one without asking), or nothing
    // starts: Link held with no camera of the kit's would watch the game's camera with his controls gone. A camera for
    // play takes none: it drives the main camera
    if ((cam->noHold != MODBOSSCAM_PLAY) && !ModBossCam_Free(play)) {
        return false;
    }
    // From where the camera is, so nothing jumps before the first shot is set
    cam->eye = cam->eyeTarget = activeCam->eye;
    cam->at = cam->atTarget = activeCam->at;
    cam->speed = 1.0f;
    // Plain, whatever the cutscene before did: no move, tilt, kick or shake (its fov is the boss's, as it's set)
    cam->frame = 0;
    cam->blendFrames = 0;
    cam->lens = false;
    cam->roll = cam->rollTarget = 0;
    cam->fovSpeed = cam->fovKick = cam->shake = 0.0f;
    // A camera for play begins no cutscene and holds no one: it drives the game's main camera (MODBOSSCAM_ID_MAIN),
    // taken from its first Update. Another camera for play still on (a boss gone without its End) is forgotten
    if (cam->noHold == MODBOSSCAM_PLAY) {
        cam->id = MODBOSSCAM_ID_MAIN;
        cam->uid = Play_GetCamera(play, CAM_ID_MAIN)->setting;
        sPlayCam = cam;
        sLent = 0;
        return true;
    }
    Cutscene_StartManual(play, &play->csCtx);
    // Link stays where he is: the hold action plays nothing, and while he drives he never even enters it, the truck
    // just stops. In the water (the gate saw him there), or for a boss that asks for it, the game's own wait, which
    // keeps him afloat and plays his waiting animation. Not if someone else holds him through ModHold (the cutscene
    // goes on, and leaves him to them)
    if (!cam->noHold) {
        if (cam->holdAfloat || cam->holdWait) {
            i = ModHold_BeginWait(play, boss, MOD_HOLD_CUTSCENE);
        } else {
            i = ModHold_Begin(play, boss, MOD_HOLD_CUTSCENE);
        }
        // Unseen while held (a flashback's), if he isn't hidden already (then that's someone else's, left alone)
        if (i && (cam->hideLink & MODBOSSCAM_HIDE) &&
            !(GET_PLAYER(play)->stateFlags2 & PLAYER_STATE2_20000000)) {
            GET_PLAYER(play)->stateFlags2 |= PLAYER_STATE2_20000000;
            cam->hideLink |= MODBOSSCAM_HIDDEN;
        }
        // The enemies stand still while he's held, as Player_SetCsActionWithHaltedActors has them (he only reads it
        // as his hold begins)
        if (i && (cam->haltActors & MODBOSSCAM_HALT)) {
            GET_PLAYER(play)->cv.haltActorsDuringCsAction = true;
            if (((boss->category == ACTORCAT_ENEMY) || (boss->category == ACTORCAT_MISC)) &&
                !(boss->flags & ACTOR_FLAG_FREEZE_EXCEPTION)) {
                boss->flags |= ACTOR_FLAG_FREEZE_EXCEPTION;
                cam->haltActors |= MODBOSSCAM_HALT_EXEMPT;
            }
        }
    }
    cam->id = Play_CreateSubCamera(play);
    cam->uid = (cam->id >= CAM_ID_SUB_FIRST) ? play->cameraPtrs[cam->id]->uid : -1;
    Play_ChangeCameraStatus(play, CAM_ID_MAIN, CAM_STATUS_WAIT);
    Play_ChangeCameraStatus(play, cam->id, CAM_STATUS_ACTIVE);
    return true;
}

/**
 * Whether the cutscene's camera is still there: something else (a vanilla cutscene ending) can clear every sub-camera,
 * and the slot can then be given to another camera
 */
static s32 ModBossCam_IsOurs(ModBossCam* cam, PlayState* play) {
    if (cam->id == MODBOSSCAM_ID_MAIN) {
        return play->cameraPtrs[CAM_ID_MAIN] != NULL;
    }
    return (cam->id >= CAM_ID_SUB_FIRST) && (cam->id < NUM_CAMS) && (play->cameraPtrs[cam->id] != NULL) &&
           (play->cameraPtrs[cam->id]->uid == cam->uid);
}

/**
 * The game's camera it shows through: its sub-camera, or the main camera for a camera for play
 */
static s16 ModBossCam_GameId(ModBossCam* cam) {
    return (cam->id == MODBOSSCAM_ID_MAIN) ? CAM_ID_MAIN : cam->id;
}

/**
 * A camera for play's main camera, taken for this frame: CAM_SET_FREE0 asked for, which leaves the eye and at where
 * they're put and outranks the room's camera data (its flags take a new one without changing the setting) for the
 * frame. Whatever setting the game had chosen meanwhile (Link walked under other camera data while it was lent) is the
 * one given back
 */
static void ModBossCam_TakeMain(ModBossCam* cam, Camera* mainCam) {
    if (mainCam->setting != CAM_SET_FREE0) {
        cam->uid = mainCam->setting;
    }
    Camera_ChangeSetting(mainCam, CAM_SET_FREE0);
}

/**
 * A camera for play's main camera given back to the game: its setting again (no ask for another setting earlier this
 * frame, the play camera's own, outranks it), its horizon level and its own field of view; it goes on from where the
 * shot left it
 */
static void ModBossCam_GiveBack(ModBossCam* cam, PlayState* play) {
    Camera* mainCam = play->cameraPtrs[CAM_ID_MAIN];

    if ((mainCam == NULL) || (mainCam->setting != CAM_SET_FREE0)) {
        return;
    }
    mainCam->behaviorFlags &= ~CAM_BEHAVIOR_SETTING_USE_PRIORITY;
    Camera_ChangeSetting(mainCam, cam->uid);
    if (cam->lens || (cam->fov > 0.0f)) {
        Play_SetCameraRoll(play, CAM_ID_MAIN, 0);
        Play_SetCameraFov(play, CAM_ID_MAIN, CAM_FOV);
    }
}

/**
 * Whether Link has the game's camera for his own view: he aims or looks through it (its mode one of his items', set as
 * he begins), or it follows someone else (the Soulstring's spirit: ModCam_Follow)
 */
static s32 ModBossCam_LinksView(PlayState* play, Camera* mainCam) {
    switch (mainCam->mode) {
        case CAM_MODE_DEKUSHOOT:
        case CAM_MODE_FIRSTPERSON:
        case CAM_MODE_FOLLOWBOOMERANG:
        case CAM_MODE_ZORAFIN:
        case CAM_MODE_SLINGSHOT:
        case CAM_MODE_BOWARROW:
        case CAM_MODE_DEKUHIDE:
        case CAM_MODE_HOOKSHOT:
            return true;
        default:
            break;
    }
    return mainCam->focalActor != &GET_PLAYER(play)->actor;
}

void ModBossCam_Set(ModBossCam* cam, Vec3f* eye, Vec3f* at, f32 speed) {
    cam->eyeTarget = *eye;
    cam->atTarget = *at;
    cam->speed = speed;
    // A cut, but not through a timed move: that only takes its new end
    if ((speed >= 1.0f) && (cam->blendFrames == 0)) {
        cam->eye = *eye;
        cam->at = *at;
    }
}

/**
 * The shots are placed from the actors, not from the ground under the camera: on a slope, or across uneven streets,
 * the eye could end up inside a hill. It's kept a little above whatever ground is under it.
 */
static void ModBossCam_KeepAboveGround(PlayState* play, Vec3f* eye) {
    f32 floorY = ModBoss_FloorBelow(play, eye, CAM_GROUND_PROBE);

    if ((floorY > BGCHECK_Y_MIN) && (eye->y < floorY + CAM_GROUND_CLEARANCE)) {
        eye->y = floorY + CAM_GROUND_CLEARANCE;
    }
}

/**
 * Nothing solid between what the camera looks at and the camera: if there is, the camera comes in to it. Only faces
 * turned towards the point looked at count, so looking at a point inside something still works.
 */
static void ModBossCam_KeepInSight(PlayState* play, Vec3f* eye, Vec3f* at) {
    CollisionPoly* poly;
    s32 bgId;
    Vec3f hit;

    if (BgCheck_CameraLineTest1(&play->colCtx, at, eye, &hit, &poly, true, true, true, true, &bgId)) {
        f32 dist = Math_Vec3f_DistXYZ(at, &hit);
        f32 keep = (dist > 20.0f) ? (dist - 15.0f) / dist : 0.25f;

        eye->x = at->x + (hit.x - at->x) * keep;
        eye->y = at->y + (hit.y - at->y) * keep;
        eye->z = at->z + (hit.z - at->z) * keep;
    }
}

/**
 * A timed move's next place: from where it started towards the targets as they are now (they can be moving), `t` of
 * the way along its ease
 */
static void ModBossCam_Blended(ModBossCam* cam) {
    f32 t = (f32)cam->blendTimer / cam->blendFrames;
    f32 s;

    if (t >= 1.0f) {
        t = 1.0f;
        cam->blendFrames = 0;
    }
    if (cam->blendEase == MODBOSSCAM_EASE_INOUT) {
        s = t * t * (3.0f - 2.0f * t);
    } else if (cam->blendEase == MODBOSSCAM_EASE_OUT) {
        s = 1.0f - (1.0f - t) * (1.0f - t);
    } else {
        s = t;
    }
    cam->eye.x = cam->eyeFrom.x + (cam->eyeTarget.x - cam->eyeFrom.x) * s;
    cam->eye.y = cam->eyeFrom.y + (cam->eyeTarget.y - cam->eyeFrom.y) * s;
    cam->eye.z = cam->eyeFrom.z + (cam->eyeTarget.z - cam->eyeFrom.z) * s;
    cam->at.x = cam->atFrom.x + (cam->atTarget.x - cam->atFrom.x) * s;
    cam->at.y = cam->atFrom.y + (cam->atTarget.y - cam->atFrom.y) * s;
    cam->at.z = cam->atFrom.z + (cam->atTarget.z - cam->atFrom.z) * s;
}

/**
 * The lens, on its own camera: the field of view (eased, with a kick springing back), the tilt, and the shake, added
 * to the view's copies of eye and at only
 */
static void ModBossCam_Lens(ModBossCam* cam, PlayState* play, Vec3f* eye, Vec3f* at) {
    f32 fov;
    f32 a;

    if (cam->fovSpeed > 0.0f) {
        Math_ApproachF(&cam->fov, cam->fovTarget, cam->fovSpeed, 5.0f);
    }
    fov = (cam->fov > 0.0f) ? cam->fov : CAM_FOV;
    if (cam->fovKick != 0.0f) {
        fov -= cam->fovKick;
        cam->fovKick *= CAM_KICK_BACK;
        if (fabsf(cam->fovKick) < CAM_KICK_DONE) {
            cam->fovKick = 0.0f;
        }
    }
    Play_SetCameraFov(play, ModBossCam_GameId(cam), fov);
    // No step is "at once": the target, never a huge step. Math_ScaledStepToS adds step * 1.5 at the game's 20 fps
    // and steps even when it's there already, so 0x7FFF overflowed to -0x4002 and the horizon flipped a quarter turn
    // every other frame (the first boss's cutscenes from Great Bay on); ModBossCam_Roll keeps a step at most 0x4000
    if (cam->rollStep == 0) {
        cam->roll = cam->rollTarget;
    } else {
        Math_ScaledStepToS(&cam->roll, cam->rollTarget, cam->rollStep);
    }
    Play_SetCameraRoll(play, ModBossCam_GameId(cam), cam->roll);
    if (cam->shake > 0.0f) {
        // Two frequencies a side, from its own clock: it reads as a hand turning the camera, not a slide
        a = cam->shake;
        at->x += Math_SinS(cam->frame * 0x1D00) * a + Math_SinS(cam->frame * 0x4700) * a * 0.3f;
        at->y += Math_SinS(cam->frame * 0x2B00 + 0x4000) * a * 0.6f;
        at->z += Math_SinS(cam->frame * 0x1700 + 0x2000) * a;
        eye->x += Math_SinS(cam->frame * 0x1D00) * a * 0.3f;
        eye->y += Math_SinS(cam->frame * 0x2B00 + 0x4000) * a * 0.2f;
        cam->shake *= 1.0f - cam->shakeDecay;
        if (cam->shake < 0.05f) {
            cam->shake = 0.0f;
        }
    }
}

void ModBossCam_Update(ModBossCam* cam, PlayState* play) {
    Vec3f eye;
    Vec3f at;

    if (cam->id == SUB_CAM_ID_DONE) {
        return;
    }
    cam->frame++;
    // Link's animation queued for the hold's first frame (ModBossCam_PlayerActOnHold)
    if ((cam->linkAnim != NULL) && ModBoss_PlayerAct(play, cam->linkAnim, cam->linkLoop)) {
        cam->linkAnim = NULL;
    }
    if (cam->blendFrames > 0) {
        cam->blendTimer++;
        ModBossCam_Blended(cam);
    } else {
        Math_ApproachF(&cam->eye.x, cam->eyeTarget.x, cam->speed, 200.0f);
        Math_ApproachF(&cam->eye.y, cam->eyeTarget.y, cam->speed, 200.0f);
        Math_ApproachF(&cam->eye.z, cam->eyeTarget.z, cam->speed, 200.0f);
        Math_ApproachF(&cam->at.x, cam->atTarget.x, cam->speed, 200.0f);
        Math_ApproachF(&cam->at.y, cam->atTarget.y, cam->speed, 200.0f);
        Math_ApproachF(&cam->at.z, cam->atTarget.z, cam->speed, 200.0f);
    }
    ModBossCam_KeepAboveGround(play, &cam->eye);
    if (cam->keepInSight) {
        ModBossCam_KeepInSight(play, &cam->eye, &cam->at);
    }
    if (cam->noHold != MODBOSSCAM_PLAY) {
        ShrinkWindow_Letterbox_SetSizeTarget(27);
    }
    if (!ModBossCam_IsOurs(cam, play)) {
        return;
    }
    if (cam->id == MODBOSSCAM_ID_MAIN) {
        Camera* mainCam = play->cameraPtrs[CAM_ID_MAIN];

        // Lent to the game while Link takes his own view: the shot comes back from where the game's camera is. Not
        // under a cutscene's camera (the ocarina's, a mask's): the main camera waits under it as the shot left it
        if (sLent > 0) {
            sLent--;
        }
        if ((play->activeCamId == CAM_ID_MAIN) && ((sLent > 0) || ModBossCam_LinksView(play, mainCam))) {
            ModBossCam_GiveBack(cam, play);
            cam->eye = mainCam->eye;
            cam->at = mainCam->at;
            return;
        }
        ModBossCam_TakeMain(cam, mainCam);
    }
    eye = cam->eye;
    at = cam->at;
    if (cam->lens) {
        ModBossCam_Lens(cam, play, &eye, &at);
    }
    Play_SetCameraAtEye(play, ModBossCam_GameId(cam), &at, &eye);
    if (!cam->lens && (cam->fov > 0.0f)) {
        Play_SetCameraFov(play, ModBossCam_GameId(cam), cam->fov);
    }
}

void ModBossCam_Kick(ModBossCam* cam, f32 deg) {
    cam->lens = true;
    cam->fovKick = deg;
}

void ModBossCam_Roll(ModBossCam* cam, s16 roll, s16 step) {
    cam->lens = true;
    cam->rollTarget = roll;
    // A step past MODBOSSCAM_ROLL_STEP_MAX (or none, or a backwards one) is at once: scaled by the frame rate, a
    // bigger one would overflow a binary angle
    cam->rollStep = ((step <= 0) || (step > MODBOSSCAM_ROLL_STEP_MAX)) ? 0 : step;
}

void ModBossCam_Shake(ModBossCam* cam, f32 amount, f32 decay) {
    cam->lens = true;
    cam->shake = amount;
    cam->shakeDecay = decay;
}

// ---------------------------------------------------------------------------------------------------------------------
// Rigs

void ModBossCam_Orbit(ModBossCam* cam, Vec3f* centre, s16 yaw, s16 yawStep, f32 dist, f32 height, f32 atHeight,
                      f32 speed) {
    Vec3f eye;
    Vec3f at = *centre;

    ModBoss_Offset(&eye, centre, yaw + cam->frame * yawStep, dist, 0.0f, height);
    at.y += atHeight;
    ModBossCam_Set(cam, &eye, &at, speed);
}

void ModBossCam_TwoShot(ModBossCam* cam, PlayState* play, Actor* a, Actor* b, s32 side, f32 margin, f32 height,
                        f32 speed) {
    CollisionPoly* poly;
    s32 bgId;
    Vec3f hit;
    Vec3f mid;
    Vec3f eye;
    Vec3f other;
    s16 lineYaw = Math_Vec3f_Yaw(&a->world.pos, &b->world.pos);
    f32 fov = (cam->fov > 0.0f) ? cam->fov : CAM_FOV;
    // The view's field of view is its height; across, it's wider by the screen's shape
    s16 half = DEG_TO_BINANG(fov * 0.5f);
    f32 tanHalf = Math_SinS(half) / Math_CosS(half) * ((f32)SCREEN_WIDTH / SCREEN_HEIGHT);
    f32 dist = (Math_Vec3f_DistXZ(&a->world.pos, &b->world.pos) * 0.5f + margin) / tanHalf;

    mid.x = (a->focus.pos.x + b->focus.pos.x) * 0.5f;
    mid.y = (a->focus.pos.y + b->focus.pos.y) * 0.5f;
    mid.z = (a->focus.pos.z + b->focus.pos.z) * 0.5f;
    if (dist < CAM_TWO_SHOT_MIN) {
        dist = CAM_TWO_SHOT_MIN;
    }
    ModBoss_Offset(&eye, &mid, lineYaw + ((side >= 0) ? 0x4000 : -0x4000), dist, 0.0f, height);
    // Either side: the left, unless something solid is between it and them and the right is clear
    if ((side == 0) && BgCheck_CameraLineTest1(&play->colCtx, &mid, &eye, &hit, &poly, true, true, true, true, &bgId)) {
        ModBoss_Offset(&other, &mid, lineYaw - 0x4000, dist, 0.0f, height);
        if (!BgCheck_CameraLineTest1(&play->colCtx, &mid, &other, &hit, &poly, true, true, true, true, &bgId)) {
            eye = other;
        }
    }
    ModBossCam_Set(cam, &eye, &mid, speed);
}

void ModBossCam_OverShoulder(ModBossCam* cam, Actor* from, Actor* to, f32 back, f32 side, f32 height, f32 speed) {
    Vec3f eye;

    ModBoss_Offset(&eye, &from->world.pos, Math_Vec3f_Yaw(&from->world.pos, &to->world.pos), -back, side, height);
    ModBossCam_Set(cam, &eye, &to->focus.pos, speed);
}

void ModBossCam_Follow(ModBossCam* cam, Actor* target, f32 dist, f32 side, f32 height, f32 atHeight, f32 speed) {
    Vec3f eye;
    Vec3f at = target->world.pos;

    ModBoss_Offset(&eye, &target->world.pos, target->shape.rot.y, dist, side, height);
    at.y += atHeight;
    ModBossCam_Set(cam, &eye, &at, speed);
}

void ModBossCam_End(ModBossCam* cam, PlayState* play, Actor* boss) {
    Player* player = GET_PLAYER(play);
    Camera* mainCam;

    // (Player is still there when the scene is being taken down: he's deleted last, after every other actor, so a
    // Destroy always finds him. The test is only a guard)
    if ((cam->id == SUB_CAM_ID_DONE) || (player == NULL)) {
        return;
    }
    mainCam = Play_GetCamera(play, CAM_ID_MAIN);
    if (cam->id == MODBOSSCAM_ID_MAIN) {
        // A camera for play: the main camera given back, going on from where the shot left it
        ModBossCam_GiveBack(cam, play);
        if (sPlayCam == cam) {
            sPlayCam = NULL;
        }
    } else if (ModBossCam_IsOurs(cam, play)) {
        s32 wasShowing = (play->activeCamId == cam->id);

        mainCam->eye = cam->eye;
        mainCam->eyeNext = cam->eye;
        mainCam->at = cam->at;
        // Only this camera: another cutscene's (a vanilla one, or another boss's) keeps running
        Play_ClearCamera(play, cam->id);
        if (wasShowing) {
            Play_ChangeCameraStatus(play, CAM_ID_MAIN, CAM_STATUS_ACTIVE);
            mainCam->childCamId = mainCam->doorTimer2 = 0;
        }
    }
    cam->id = SUB_CAM_ID_DONE;
    cam->linkAnim = NULL;
    if (cam->blur) {
        cam->blur = false;
        Play_DisableMotionBlur();
    }
    if (cam->noHold != MODBOSSCAM_PLAY) {
        Cutscene_StopManual(play, &play->csCtx);
    }
    // The freeze exception it gave its boss for the halt
    if (cam->haltActors & MODBOSSCAM_HALT_EXEMPT) {
        cam->haltActors &= ~MODBOSSCAM_HALT_EXEMPT;
        boss->flags &= ~ACTOR_FLAG_FREEZE_EXCEPTION;
    }
    // Seen again, if it hid him
    if (cam->hideLink & MODBOSSCAM_HIDDEN) {
        cam->hideLink &= ~MODBOSSCAM_HIDDEN;
        player->stateFlags2 &= ~PLAYER_STATE2_20000000;
    }
    // (Unless he was never held.) Only its own hold: if something else has had him since (a vanilla cutscene, another
    // hold), that's left as it is
    if (!cam->noHold) {
        ModHold_End(play, boss);
    }
}
// ---------------------------------------------------------------------------------------------------------------------
// The cutscene director

s32 ModBossCs_Begin(ModBossCs* cs, PlayState* play, Actor* boss, s32 phase) {
    Player* player = GET_PLAYER(play);

    if (!ModBoss_CanStartCutscene(play) || !ModBossCam_Start(&cs->cam, play, boss)) {
        return false;
    }
    cs->phase = phase;
    cs->timer = 0;
    cs->textWaiting = false;
    cs->talking = MODBOSSCS_TALK_NONE;
    cs->ocarina = false;
    cs->linkPos = player->actor.world.pos;
    cs->linkYaw = player->actor.shape.rot.y;
    return true;
}

s32 ModBoss_TextHolds(PlayState* play, u8* waiting) {
    if (*waiting) {
        if (play->msgCtx.msgMode == MSGMODE_NONE) {
            *waiting = false;
        } else {
            return true;
        }
    }
    return false;
}

s32 ModBossCs_Tick(ModBossCs* cs, PlayState* play) {
    if (ModBoss_TextHolds(play, &cs->textWaiting)) {
        return 0;
    }
    return ++cs->timer;
}

void ModBossCs_Phase(ModBossCs* cs, s32 phase) {
    cs->phase = phase;
    cs->timer = 0;
}

void ModBossCs_Say(ModBossCs* cs, PlayState* play, u16 textId, Actor* talker) {
    // The box's mode is set at once, so the next Tick sees it up
    Message_StartTextbox(play, textId, talker);
    cs->textWaiting = true;
    cs->talking = (talker != NULL) ? MODBOSSCS_TALK_ACTOR : MODBOSSCS_TALK_TATL;
    cs->beatTimer = 0;
}

void ModBossCs_Ocarina(ModBossCs* cs, u16 song) {
    cs->ocarina = (song != MODBOSSCUE_OCARINA_OFF);
    AudioOcarina_SetInstrument(cs->ocarina ? OCARINA_INSTRUMENT_DEFAULT : OCARINA_INSTRUMENT_OFF);
    if (cs->ocarina) {
        AudioOcarina_SetPlaybackSong(song + 1, 1);
    }
}

void ModBossCs_End(ModBossCs* cs, PlayState* play, Actor* boss) {
    // A box it waited for, still up, goes with it (never into the fight)
    if (cs->textWaiting && (play->msgCtx.msgMode != MSGMODE_NONE)) {
        Message_CloseTextbox(play);
    }
    cs->textWaiting = false;
    cs->talking = MODBOSSCS_TALK_NONE;
    if (cs->ocarina) {
        ModBossCs_Ocarina(cs, MODBOSSCUE_OCARINA_OFF);
    }
    ModBossCam_End(&cs->cam, play, boss);
}

s32 ModBossCs_Cues(ModBossCs* cs, PlayState* play, Actor* boss, const ModBossCue* cues, s32 count) {
    s32 event = 0;
    s32 i;

    for (i = 0; i < count; i++) {
        const ModBossCue* cue = &cues[i];

        if (cue->frame != cs->timer) {
            continue;
        }
        switch (cue->type) {
            case MODBOSSCUE_END:
                return MODBOSSCS_DONE;
            case MODBOSSCUE_EVENT:
                event = cue->a;
                break;
            case MODBOSSCUE_TEXT:
                ModBossCs_Say(cs, play, cue->a, boss);
                break;
            case MODBOSSCUE_TATL:
                ModBossCs_Say(cs, play, cue->a, NULL);
                break;
            case MODBOSSCUE_SAY:
                // Not ModBoss_Say, which waits for a cutscene to be over: in this one, only for no other box
                if (play->msgCtx.msgMode == MSGMODE_NONE) {
                    Message_StartTextbox(play, cue->a, NULL);
                }
                break;
            case MODBOSSCUE_SFX:
                Actor_PlaySfx(boss, cue->a);
                break;
            case MODBOSSCUE_QUAKE:
                ModBoss_Quake(boss, play, cue->a, cue->b);
                break;
            case MODBOSSCUE_KICK:
                ModBossCam_Kick(&cs->cam, cue->a);
                break;
            case MODBOSSCUE_SHAKE:
                ModBossCam_Shake(&cs->cam, cue->a, cue->b * 0.01f);
                break;
            case MODBOSSCUE_SFX_FAR:
                Audio_PlaySfx_AtPosWithFreq(&gSfxDefaultPos, cue->a, (cue->b != 0) ? cue->b * 0.01f : 1.0f);
                break;
            case MODBOSSCUE_OCARINA:
                ModBossCs_Ocarina(cs, cue->a);
                break;
        }
    }
    return event;
}

// ---------------------------------------------------------------------------------------------------------------------
// Quakes

// The kit's quakes, each kept at the game's own slot for it (the low two bits of a quake's index: the game has four
// slots for everyone, and takes the one with the least time left when they're full, a vanilla cutscene's own
// sometimes), so a new one only ever takes the place of one the game has already given away, never of one still on (a
// sway's, renewed rarely, among the shakes of every hit); sQuakesOn has a bit for each slot holding one. Stopped while
// time is. The last one's frame, camera (NULL: none to make bigger) and size: several in a frame are one
#define QUAKES 4
static s16 sQuakes[QUAKES];
static u8 sQuakesOn;
static s16 sQuakeLast;
static u32 sQuakeFrame;
static Camera* sQuakeCam;
static s16 sQuakeY;
static s16 sQuakeDuration;

void ModBoss_Quake(Actor* actor, PlayState* play, s16 y, s16 duration) {
    // On the camera showing: a cutscene's, or the main camera when none is on
    Camera* cam = GET_ACTIVE_CAM(play);
    s16 quake;

    // Nothing shakes while time stands still
    if (ModBoss_TimeStopped()) {
        return;
    }
    if ((sQuakeFrame == play->gameplayFrames) && (sQuakeCam == cam)) {
        // Another this frame on the same camera: one quake, the biggest, as long as the longest
        quake = sQuakeLast;
        if (y > sQuakeY) {
            sQuakeY = y;
            Quake_SetPerturbations(quake, y, 0, 0, 0);
        }
        if (duration > sQuakeDuration) {
            sQuakeDuration = duration;
            Quake_SetDuration(quake, duration);
        }
    } else {
        quake = Quake_Request(cam, QUAKE_TYPE_3);
        Quake_SetSpeed(quake, 20000);
        Quake_SetPerturbations(quake, y, 0, 0, 0);
        Quake_SetDuration(quake, duration);
        ModBossCam_Keep(quake, 0);
        sQuakeLast = quake;
        sQuakeFrame = play->gameplayFrames;
        sQuakeCam = cam;
        sQuakeY = y;
        sQuakeDuration = duration;
    }
    if (y >= 5) {
        Rumble_Request(actor->xyzDistToPlayerSq, 255, 20, 150);
    } else {
        Rumble_Request(actor->xyzDistToPlayerSq, 180, 20, 100);
    }
}

// The distortions actors of the kit's have asked for (ModBoss_Distort, the effects kit's: DISTORTION_TYPE_* bits; 0,
// none), the one showing among them taken off as a time stop begins (the game shows one, the highest asked for)
static s16 sDistorts;

void ModBossCam_Keep(s16 quake, s32 distortion) {
    if (distortion != 0) {
        sDistorts |= distortion;
    } else {
        sQuakes[quake & (QUAKES - 1)] = quake;
        sQuakesOn |= 1 << (quake & (QUAKES - 1));
        // Not one ModBoss_Quake may make bigger
        sQuakeCam = NULL;
    }
}

/**
 * No quake of the kit's on (a scene start's, or a time stop's)
 */
static void ModBossCam_ForgetQuakes(void) {
    sQuakesOn = 0;
    sQuakeCam = NULL;
}

void ModBossCam_UpdatePost(PlayState* play, Player* player) {
    s32 i;

    // A time stop: the kit's quakes stop with everything else (the game's quake runs from the camera, which no freeze
    // reaches), and the distortion an actor of the kit's asked for (ModBoss_Distort: its asker, frozen, can't). Taking
    // off one that's already over does nothing (a quake's index changes with each request)
    if (ModBoss_TimeStopped()) {
        for (i = 0; i < QUAKES; i++) {
            if (sQuakesOn & (1 << i)) {
                Quake_RemoveRequest(sQuakes[i]);
            }
        }
        ModBossCam_ForgetQuakes();
        if (Distortion_GetType() & sDistorts) {
            Distortion_RemoveRequest(Distortion_GetType());
        }
        sDistorts = 0;
    }
}

void ModBossCam_OnSceneStart(PlayState* play) {
    // The scene's quakes and distortion start afresh (Quake_Init, Distortion_Init), and no camera for play drives the
    // new scene's main camera
    ModBossCam_ForgetQuakes();
    sDistorts = 0;
    sPlayCam = NULL;
    sLent = 0;
}

/**
 * A camera for play lent back to the game, before Player reads the press that takes his own view (he asks the main
 * camera whether it has the mode, and CAM_SET_FREE0 has none): the C-Up look, and a C button's bow, hookshot or
 * Pictograph Box. It's taken back once his view's mode is over (ModBossCam_Update)
 */
void ModBossCam_FrameInput(PlayState* play, Player* player, void* input) {
    static const u16 sButtons[] = { BTN_CLEFT, BTN_CDOWN, BTN_CRIGHT };
    static const u8 sSlots[] = { EQUIP_SLOT_C_LEFT, EQUIP_SLOT_C_DOWN, EQUIP_SLOT_C_RIGHT };
    Input* in = (Input*)input;
    s32 lend = CHECK_BTN_ALL(in->press.button, BTN_CUP);
    s32 i;
    u8 item;

    if ((sPlayCam == NULL) || (sPlayCam->id != MODBOSSCAM_ID_MAIN)) {
        return;
    }
    for (i = 0; !lend && (i < ARRAY_COUNT(sButtons)); i++) {
        if (CHECK_BTN_ALL(in->press.button, sButtons[i])) {
            item = GET_CUR_FORM_BTN_ITEM(sSlots[i]);
            lend = (item == ITEM_BOW) || (item == ITEM_BOW_FIRE) || (item == ITEM_BOW_ICE) ||
                   (item == ITEM_BOW_LIGHT) || (item == ITEM_HOOKSHOT) || (item == ITEM_PICTOGRAPH_BOX);
        }
    }
    if (lend) {
        sLent = CAM_LEND_FRAMES;
        ModBossCam_GiveBack(sPlayCam, play);
    }
}
