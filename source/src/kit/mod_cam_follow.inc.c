/*
 * File: mod_cam_follow.inc.c
 * Description: Mod - the main camera following an actor other than Link, an overlay kit
 *
 * The game's main camera follows its focal actor, Link, as he walks, swims and climbs; it follows any actor as well
 * (every one of its asks about Link is guarded by whether its focal actor is Player, and answers an ordinary actor's
 * plainly). ModCam_Follow puts an actor in his place, so the camera the player steers with the C Buttons and R follows
 * it instead (Link's spirit out of his body, say). ModCam_Follow(play, NULL) gives it
 * back to Link, which its user does as it ends and in its Destroy (only if it's still the one followed:
 * ModCam_Following), so the camera is never left on an actor that's gone. Not a cutscene: no letterbox, no hold, the
 * world goes on (a cutscene's own camera is ModBossCam's).
 *
 * An overlay kit (CLAUDE.md, "Code and memory"): its functions are static, compiled into each actor that includes it
 * (#include "kit/mod_cam_follow.inc.c", after global.h), so it costs the code segment nothing. Camera_SetFocalActor is
 * called only here (tools/check_kit_calls.py).
 */

#ifndef MOD_CAM_FOLLOW_INC_C
#define MOD_CAM_FOLLOW_INC_C

#include "global.h"

/**
 * The main camera follows `actor` from now on (NULL: Link again)
 */
static UNUSED void ModCam_Follow(PlayState* play, Actor* actor) {
    Camera* camera = Play_GetCamera(play, CAM_ID_MAIN);

    if (camera == NULL) {
        return;
    }
    if (actor == NULL) {
        actor = &GET_PLAYER(play)->actor;
    }
    if (camera->focalActor != actor) {
        Camera_SetFocalActor(camera, actor);
    }
}

/**
 * Whether the main camera follows `actor` now
 */
static UNUSED s32 ModCam_Following(PlayState* play, Actor* actor) {
    Camera* camera = Play_GetCamera(play, CAM_ID_MAIN);

    return (camera != NULL) && (actor != NULL) && (camera->focalActor == actor);
}

#endif
