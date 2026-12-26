/*
 * File: mod_cs.inc.c
 * Description: Mod - the cutscene director's extras, an overlay kit (see mod_boss_cam.h, "The cutscene director")
 *
 * What only some cutscenes need of the director (ModBossCs, the code segment's): a talker who keeps time with the box
 * it waits for, a skip on Start, the game's motion blur, and a box cut off by what happens next. Compiled into each
 * actor that uses them, its C file including mod_boss.h (or mod_event.h), then this file (#include
 * "kit/mod_cs.inc.c"). Static, so two overlays that include it never define one symbol; UNUSED, so an actor that calls
 * only some of them gets no warning for the rest.
 * What has to be undone however the cutscene ends (the blur, the ocarina, the box) is undone by ModBossCs_End.
 *
 * All of it is called from its actor's own update, so frozen with it in stopped time.
 */

#include "mod_boss.h"
#include "mod_input.h"

// What ModBossCs_Beat says (bits)
#define MODBOSSCS_BEAT 1      // A beat: the talker's words are coming up (its head, a hand), or Tatl's every 40 frames
#define MODBOSSCS_BEAT_SIDE 2 // On the other side from the last one (it goes from side to side)
#define MODBOSSCS_BEAT_END 4  // The box has all its words: the talker settles

/**
 * Every frame of the cutscene, from its actor's update: whether its talker keeps time now with the box the director
 * waits for (ModBossCs_Say, a TEXT or TATL cue). While its talker's words come up, a beat every 9 to 20 frames from side
 * to side, and its end once each box is all shown; while Tatl talks (no talker), a beat every 40 frames, as the talker
 * fidgets. 0 with no box, or between beats. What a beat moves is the talker's own (a pose's kick, a sound)
 */
static UNUSED s32 ModBossCs_Beat(ModBossCs* cs, PlayState* play) {
    s32 state;

    if (!cs->textWaiting) {
        cs->talking = MODBOSSCS_TALK_NONE;
        return 0;
    }
    if (cs->talking == MODBOSSCS_TALK_ACTOR) {
        if (play->msgCtx.msgMode == MSGMODE_TEXT_DISPLAYING) {
            cs->boxEnded = false;
            if (--cs->beatTimer <= 0) {
                cs->beatTimer = Rand_S16Offset(9, 12);
                cs->beatSide ^= 1;
                return MODBOSSCS_BEAT | (cs->beatSide ? MODBOSSCS_BEAT_SIDE : 0);
            }
            return 0;
        }
        state = Message_GetState(&play->msgCtx);
        if (!cs->boxEnded && ((state == TEXT_STATE_NEXT) || (state == TEXT_STATE_DONE))) {
            cs->boxEnded = true;
            return MODBOSSCS_BEAT_END;
        }
    } else if ((cs->talking == MODBOSSCS_TALK_TATL) && ((++cs->beatTimer % 40) == 20)) {
        cs->beatSide ^= 1;
        return MODBOSSCS_BEAT | (cs->beatSide ? MODBOSSCS_BEAT_SIDE : 0);
    }
    return 0;
}

/**
 * Every frame of a cutscene that may be skipped, once it's `afterFrames` frames in (its camera's own clock): Start is
 * the skip's (MODINPUT_OWNER_CS_SKIP, above everyone: the pause menu doesn't open), and this is true on the frame it's
 * pressed. The cutscene then goes to its end at once (its actor's own)
 */
static UNUSED s32 ModBossCs_Skip(ModBossCs* cs, PlayState* play, s32 afterFrames) {
    if (!MODBOSSCS_IS_ON(cs) || (cs->cam.frame < afterFrames)) {
        return false;
    }
    ModInput_Claim(BTN_START, MODINPUT_OWNER_CS_SKIP, MODINPUT_NO_LABEL);
    return ModInput_Pressed(MODINPUT_OWNER_CS_SKIP, BTN_START);
}

/**
 * The game's motion blur at `amount` (0 to 255: how much of the last frame stays; 0 turns it off) while `cam`'s
 * cutscene is on: ModBossCam_End turns it off, however the cutscene ends
 */
static UNUSED void ModBossCam_Blur(ModBossCam* cam, s32 amount) {
    if (amount > 0) {
        Play_EnableMotionBlur(amount);
        cam->blur = true;
    } else {
        Play_DisableMotionBlur();
        cam->blur = false;
    }
}

/**
 * The box the director waits for (ModBossCs_Say, a TEXT or TATL cue) cut off where it is by what happens next (an
 * explosion over its last words: the first boss's crash): closed at once, and the clock runs on. False with no such box
 * up
 */
static UNUSED s32 ModBossCs_CutOff(ModBossCs* cs, PlayState* play) {
    if (!cs->textWaiting) {
        return false;
    }
    Message_CloseTextbox(play);
    cs->textWaiting = false;
    return true;
}
