/*
 * File: mod_boss_warp.inc.c
 * Description: Mod - the boss kit's overlay kit for the world's warp (ModBossWarp, mod_boss_show.h)
 *
 * A boss's spell on what Link sees, as the second boss's second phase has it: the world swimming round him, a lurch now
 * and then, and the camera swaying. Compiled into the boss's own overlay (its C file includes mod_boss.h, then this
 * file: #include "kit/mod_boss_warp.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so it costs the code
 * segment nothing, and two overlays that include it never define one symbol. UNUSED: what a boss doesn't call costs it
 * nothing but its bytes.
 *
 * It owns three things of the game's, and gives each back:
 * - the view's distortion (View_SetDistortion*: the projection turned and stretched a little each frame), written only
 *   while the game has no distortion of its own on (Distortion_GetType: swimming, a mask's transformation, the Song of
 *   Time take it, and clear it when they're done), cleared when the warp ends. The game's heat haze
 *   (DISTORTION_TYPE_HOT_ROOM) can't do this: the main camera takes it off every frame in a room that isn't hot
 *   (Camera_UpdateHotRoom), and no room of the game's is (299 rooms read: docs/handoff/kit-rom-improvements, the
 *   world-warp-kit verdict). So the swim is its own numbers, the game's Zora swimming's (Distortion_Update) a little
 *   slower;
 * - the Song of Time's lurch (DISTORTION_TYPE_SONG_OF_TIME, which holds until it's removed), for so many frames;
 * - a slow sway of the game's camera (a QUAKE_TYPE_5 on the main camera, which widens and rolls the view; a boss's
 *   cutscene tilts its own with ModBossCam_Roll), asked again as it runs out.
 *
 * A time stop wins: _Update runs from the boss's update, so it's frozen with it and the swim holds still (its
 * last frame's distortion stays on the view). The lurch and the sway run on the game's own clocks, so _Hold (from the
 * boss's Draw, which goes on in stopped time) takes them off while time stands still; _Update asks them again once
 * it moves.
 */

#include "global.h"
#include "mod_boss.h" // ModBossWarp (mod_boss_show.h)
#include "z64quake.h" // The sway and the lurch (Quake_*, Distortion_*)

#define MODBOSSWARP_PLANE_STEP (-0x190) // The swim's turn a frame (about 9 degrees: a cycle in 40 frames)
#define MODBOSSWARP_DEPTH_STEP (-0x92)  // And its slow drift in depth (the Zora's 359.2 degrees a frame)
#define MODBOSSWARP_SPEED 0.23f         // How fast the view follows it (the Zora's)

/**
 * The swim's strength, 0 (none) to 1, eased to over about a second from its update
 */
static UNUSED void ModBossWarp_Ripple(ModBossWarp* warp, f32 amount) {
    warp->rippleTarget = CLAMP(amount, 0.0f, 1.0f);
}

/**
 * The Song of Time's lurch for `frames` (0 ends one that's on)
 */
static UNUSED void ModBossWarp_Lurch(ModBossWarp* warp, s16 frames) {
    warp->lurch = frames;
}

/**
 * The camera's slow sway: the view widened by up to `fov` and rolled by up to `roll` (Quake_SetPerturbations' units),
 * 0 and 0 for none
 */
static UNUSED void ModBossWarp_Sway(ModBossWarp* warp, s16 fov, s16 roll) {
    warp->swayFov = fov;
    warp->swayRoll = roll;
}

/**
 * The lurch and the sway off now (asked again by _Update while they're wanted)
 */
static void ModBossWarp_Release(ModBossWarp* warp) {
    if (warp->lurching) {
        Distortion_RemoveRequest(DISTORTION_TYPE_SONG_OF_TIME);
        warp->lurching = false;
    }
    if (warp->swaying) {
        Quake_RemoveRequest(warp->quake);
        warp->swaying = false;
    }
}

/**
 * Every frame from the boss's update
 */
static UNUSED void ModBossWarp_Update(ModBossWarp* warp, PlayState* play) {
    View* view = &play->view;
    f32 a;

    // The swim, while the game has no distortion of its own on (it writes the view itself then, and clears it after)
    Math_StepToF(&warp->ripple, warp->rippleTarget, 0.03f);
    a = warp->ripple;
    if ((a > 0.0f) && (Distortion_GetType() == 0)) {
        warp->planePhase += MODBOSSWARP_PLANE_STEP;
        warp->depthPhase += MODBOSSWARP_DEPTH_STEP;
        View_SetDistortionOrientation(view, 0.0f, 0.0f, Math_SinS(warp->planePhase) * DEG_TO_RAD(0.3f) * a);
        View_SetDistortionScale(view, 1.0f - 0.06f * a * Math_SinS(warp->planePhase),
                                1.0f + 0.1f * a * Math_CosS(warp->planePhase),
                                1.0f + 0.03f * a * Math_CosS(warp->depthPhase));
        View_SetDistortionSpeed(view, MODBOSSWARP_SPEED);
        warp->rippleOn = true;
    } else if (warp->rippleOn && (a <= 0.0f)) {
        if (Distortion_GetType() == 0) {
            View_ClearDistortion(view);
        }
        warp->rippleOn = false;
    }

    // The lurch, its frames counted here (frozen with the boss)
    if (warp->lurch > 0) {
        warp->lurch--;
        if (!warp->lurching) {
            Distortion_Request(DISTORTION_TYPE_SONG_OF_TIME);
            warp->lurching = true;
        }
    } else if (warp->lurching) {
        Distortion_RemoveRequest(DISTORTION_TYPE_SONG_OF_TIME);
        warp->lurching = false;
    }

    // The sway, asked again as it runs out (or when its strength changed)
    if ((warp->swayFov == 0) && (warp->swayRoll == 0)) {
        if (warp->swaying) {
            Quake_RemoveRequest(warp->quake);
            warp->swaying = false;
        }
    } else if (!warp->swaying || (Quake_GetTimeLeft(warp->quake) <= 0)) {
        warp->quake = Quake_Request(Play_GetCamera(play, CAM_ID_MAIN), QUAKE_TYPE_5);
        warp->swaying = true;
        Quake_SetSpeed(warp->quake, 220);
        Quake_SetPerturbations(warp->quake, 1, 1, warp->swayFov, warp->swayRoll);
        Quake_SetDuration(warp->quake, 200);
    }
}

/**
 * Every frame from the boss's Draw: in stopped time, the lurch and the sway (the game's clocks) are taken off
 */
static UNUSED void ModBossWarp_Hold(ModBossWarp* warp, PlayState* play) {
    if (ModBoss_TimeStopped()) {
        ModBossWarp_Release(warp);
    }
}

/**
 * All of it ended now: from Destroy (safe when it never began, and while the scene is taken down), and when the spell
 * is over
 */
static UNUSED void ModBossWarp_End(ModBossWarp* warp, PlayState* play) {
    ModBossWarp_Release(warp);
    warp->lurch = 0;
    warp->swayFov = warp->swayRoll = 0;
    warp->ripple = warp->rippleTarget = 0.0f;
    if (warp->rippleOn) {
        if (Distortion_GetType() == 0) {
            View_ClearDistortion(&play->view);
        }
        warp->rippleOn = false;
    }
}
