#!/usr/bin/env python3
"""
The input arbiter (src/code/z_mod_input.c, src/mod_input.h), run on the host with no ROM: the file itself compiled by the
host's GCC against stub headers that hold only what it reads (the buttons' bits and the do-action labels from the
decomp's own headers, a pad and a play state with its controllers), then frames played through it as the dispatcher
plays them (claims, Player's filtered copy, the `post` row's end of the frame):

- a claim is refused under a higher owner's, and Player's copy loses what's claimed or taken;
- a held button and the stick are read only by the owner that has them (ModInput_Held, ModInput_Stick, _StickDir):
  claimed this frame, or in the last finished frame and by no one since, never once another owner has claimed it or used it up;
- the game's own use of a button (ModInput_GameMay) waits while any owner claims it, this frame or the last, but not
  for a take (it hides a button from Player only: at a wheel the minimap's L works as it always did);
- an owner that takes Link's controls over (MODINPUT_TAKES_OVER: a take-over) holds what it claims for ModInput_TakenOver
  (an actor's A prompt gives way), this frame or the last, until an owner that doesn't take over claims it;
- an idle claim of A (ModInput_ClaimIdleEx) shows its label only where Player's own A is one it takes (ModInput_ClaimIdle:
  would roll, attack or put away; MODINPUT_IDLE_TAKES_ROLL: nothing or a roll, the running roll outdoors too, never the
  lock-on's jump attack), gives way to any claim of A and to an idle claim of a higher owner, and ModInput_IdleOwner
  answers it; ModInput_IdlePressed is its owner's press, never while another owner claims or takes A (nor took it
  the frame before);
- a press used up by one owner is no one else's;
- a label of the mod's own (ModInput_LabelTex) is known as one, nothing below MOD_DO_ACTION_FIRST is, and its texture
  is spelled from the game's labels' ink alone (a stand-in do_action_static here, every label inked in rows 3 to 12 and
  dark around), its letters one column apart, centred, each a block of ink, the outline every pixel next to the ink and
  nothing else.

Run by scripts/check.sh.

Usage: test_input.py <mod dir> <decomp dir>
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
            raise SystemExit(f"test_input: no #define {name} where it was looked for")
        out.append(m.group(0))
    return "\n".join(out)


def enum_block(text, name):
    """The typedef enum block that ends `} name;` in a header's text, as it is"""
    m = re.search(r"typedef enum\s*(?:\w+\s*)?\{[^{}]*\}\s*" + name + r"\s*;", text)
    if not m:
        raise SystemExit(f"test_input: no enum {name} where it was looked for")
    return m.group(0)


DRIVER = r"""
#include <stdio.h>
#include "global.h"
#include "mod_input.h"

static PlayState sPlay;
static Input sPlayers;

static void Pad(u16 cur, u16 press, s8 x, s8 y) {
    Input* pad = CONTROLLER1(&sPlay.state);

    pad->cur.button = cur;
    pad->press.button = press;
    pad->rel.stick_x = x;
    pad->rel.stick_y = y;
}

// The dispatcher's frame: frameInput's claims already made, then Player's filtered copy
static u16 Filter(void) {
    sPlayers = *CONTROLLER1(&sPlay.state);
    ModInput_Filter(&sPlayers);
    return sPlayers.cur.button;
}

#define SAY(name, value) printf("%s %d\n", name, (int)(value))

u8 gTestRom[DO_ACTION_MAX * DO_ACTION_TEX_SIZE];

static int LabelPixel(u8* tex, int x, int y) {
    u8 b = tex[y * (DO_ACTION_TEX_WIDTH / 2) + (x >> 1)];

    return (x & 1) ? (b & 0xF) : (b >> 4);
}

// The stand-in do_action_static: every label's every column inked in rows 3 to 12, dark (0x1) in the rest
static void FakeLabels(void) {
    int i;
    int y;

    for (i = 0; i < DO_ACTION_MAX; i++) {
        for (y = 0; y < DO_ACTION_TEX_HEIGHT; y++) {
            memset(&gTestRom[i * DO_ACTION_TEX_SIZE + y * (DO_ACTION_TEX_WIDTH / 2)], ((y >= 3) && (y <= 12)) ? 0xFF : 0x11,
                   DO_ACTION_TEX_WIDTH / 2);
        }
    }
}

// The label spelled: its ink in rows 3 to 12 only, in blocks one column apart and centred, its outline exactly the
// pixels next to the ink (diagonals too), nothing else
static void CheckLabel(u8* tex) {
    int x;
    int y;
    int dx;
    int dy;
    int near;
    int v;
    int left = -1;
    int right = -1;
    int blocks = 0;
    int gapsOne = 1;
    int inkRows = 1;
    int outline = 1;
    int lastInk = -1;
    int colInk;

    for (x = 0; x < DO_ACTION_TEX_WIDTH; x++) {
        colInk = 0;
        for (y = 0; y < DO_ACTION_TEX_HEIGHT; y++) {
            v = LabelPixel(tex, x, y);
            if (v == 0xF) {
                colInk = 1;
                if ((y < 3) || (y > 12)) {
                    inkRows = 0;
                }
                continue;
            }
            near = 0;
            for (dy = -1; dy <= 1; dy++) {
                for (dx = -1; dx <= 1; dx++) {
                    if ((x + dx >= 0) && (x + dx < DO_ACTION_TEX_WIDTH) && (y + dy >= 0) &&
                        (y + dy < DO_ACTION_TEX_HEIGHT) && (LabelPixel(tex, x + dx, y + dy) == 0xF)) {
                        near = 1;
                    }
                }
            }
            if (v != (near ? 0x1 : 0x0)) {
                outline = 0;
            }
        }
        if (colInk) {
            if (left < 0) {
                left = x;
            }
            if (lastInk != x - 1) {
                blocks++;
                if ((lastInk >= 0) && (lastInk != x - 2)) {
                    gapsOne = 0;
                }
            }
            lastInk = x;
            right = x;
        }
    }
    SAY("label_ink_rows", inkRows && (left >= 0));
    SAY("label_centred", (left - (DO_ACTION_TEX_WIDTH - 1 - right) >= -1) && (left - (DO_ACTION_TEX_WIDTH - 1 - right) <= 1));
    SAY("label_letters_one_apart", gapsOne && (blocks == 5));
    SAY("label_outline", outline);
}

int main(void) {
    s8 x, y;
    f32 mag;
    s16 angle;

    ModInput_OnSceneStart(&sPlay);

    // Claims and priorities: a take-over (8) over a fire (7), and Player loses what's claimed
    Pad(BTN_L | BTN_A, BTN_L, 0, 0);
    SAY("claim_takeover_L", ModInput_Claim(BTN_L, MODINPUT_OWNER_TEST_TAKEOVER, MODINPUT_NO_LABEL));
    SAY("claim_fire_L_refused", !ModInput_Claim(BTN_L, MODINPUT_OWNER_TEST_FIRE, MODINPUT_NO_LABEL));
    SAY("player_no_L", !(Filter() & BTN_L));
    SAY("held_takeover_L", ModInput_Held(MODINPUT_OWNER_TEST_TAKEOVER, BTN_L));
    SAY("held_fire_L_not", !ModInput_Held(MODINPUT_OWNER_FIRE_STANDIN, BTN_L));
    SAY("held_takeover_A_not_claimed", !ModInput_Held(MODINPUT_OWNER_TEST_TAKEOVER, BTN_A));
    SAY("game_may_L_not", !ModInput_GameMay(BTN_L));
    SAY("game_may_A", ModInput_GameMay(BTN_A));
    SAY("taken_over_L", ModInput_TakenOver(BTN_L));
    SAY("taken_over_A_not", !ModInput_TakenOver(BTN_A));
    ModInput_UpdatePost(&sPlay, NULL);

    // The frame after: the claim ended, but the last finished frame's is still the owner's
    SAY("held_takeover_L_last_frame", ModInput_Held(MODINPUT_OWNER_TEST_TAKEOVER, BTN_L));
    SAY("game_may_L_not_last_frame", !ModInput_GameMay(BTN_L));
    SAY("taken_over_L_last_frame", ModInput_TakenOver(BTN_L));
    // ...until another owner claims it
    SAY("claim_vehicle_L_now", ModInput_Claim(BTN_L, MODINPUT_OWNER_TEST_VEHICLE, MODINPUT_NO_LABEL));
    SAY("held_takeover_L_taken", !ModInput_Held(MODINPUT_OWNER_TEST_TAKEOVER, BTN_L));
    SAY("held_vehicle_L", ModInput_Held(MODINPUT_OWNER_TEST_VEHICLE, BTN_L));
    ModInput_UpdatePost(&sPlay, NULL);
    SAY("taken_over_L_not_after_vehicle", !ModInput_TakenOver(BTN_L));
    ModInput_UpdatePost(&sPlay, NULL);
    SAY("game_may_L_two_frames_on", ModInput_GameMay(BTN_L));
    SAY("held_vehicle_L_gone", !ModInput_Held(MODINPUT_OWNER_TEST_VEHICLE, BTN_L));

    // Held needs the pad held, every bit of it
    Pad(BTN_Z, 0, 0, 0);
    ModInput_Claim(BTN_Z | BTN_R, MODINPUT_OWNER_TEST_VEHICLE, MODINPUT_NO_LABEL);
    SAY("held_Z", ModInput_Held(MODINPUT_OWNER_TEST_VEHICLE, BTN_Z));
    SAY("held_Z_R_not", !ModInput_Held(MODINPUT_OWNER_TEST_VEHICLE, BTN_Z | BTN_R));
    // A take hides it from Player, but the game's own use goes ahead (the minimap's L at a wheel), and no one has it
    Pad(BTN_Z | BTN_DUP, 0, 0, 0);
    ModInput_Take(BTN_DUP, MODINPUT_OWNER_DRIVING);
    SAY("take_player_no_DUP", !(Filter() & BTN_DUP));
    SAY("take_game_may", ModInput_GameMay(BTN_DUP));
    SAY("take_held_by_no_one", !ModInput_Held(MODINPUT_OWNER_DRIVING, BTN_DUP));
    ModInput_UpdatePost(&sPlay, NULL);

    // The stick: only to its owner
    Pad(0, 0, 40, -25);
    ModInput_Claim(MODINPUT_STICK, MODINPUT_OWNER_TEST_VEHICLE2, MODINPUT_NO_LABEL);
    SAY("stick_given", ModInput_Stick(MODINPUT_OWNER_TEST_VEHICLE2, &x, &y) && (x == 40) && (y == -25));
    SAY("stick_other", !ModInput_Stick(MODINPUT_OWNER_TEST_VEHICLE, &x, &y) && (x == 0) && (y == 0));
    SAY("stick_dir_given", ModInput_StickDir(MODINPUT_OWNER_TEST_VEHICLE2, &mag, &angle) && (mag == 40.0f) && (angle == -25));
    SAY("stick_dir_other", !ModInput_StickDir(MODINPUT_OWNER_TEST_VEHICLE, &mag, &angle) && (mag == 0.0f) && (angle == 0));
    Filter();
    SAY("player_stick_zero", (sPlayers.rel.stick_x == 0) && (sPlayers.rel.stick_y == 0));
    ModInput_UpdatePost(&sPlay, NULL);

    // A press used up by one owner is no one else's, and no longer held for another
    Pad(BTN_B, BTN_B, 0, 0);
    ModInput_Claim(BTN_B, MODINPUT_OWNER_TEST_IDLE, 0);
    ModInput_Consume(BTN_B, MODINPUT_OWNER_TEST_CURSOR);
    SAY("consumed_pressed_by_it", ModInput_Pressed(MODINPUT_OWNER_TEST_CURSOR, BTN_B));
    SAY("consumed_not_pressed_other", !ModInput_Pressed(MODINPUT_OWNER_TEST_IDLE, BTN_B));
    SAY("consumed_not_held_other", !ModInput_Held(MODINPUT_OWNER_TEST_IDLE, BTN_B));
    ModInput_UpdatePost(&sPlay, NULL);

    // The idle claim of A
    Pad(0, 0, 0, 0);
    SAY("idle_only_A", !ModInput_ClaimIdle(BTN_B, MODINPUT_OWNER_TEST_IDLE, DO_ACTION_MARCH));
    SAY("idle_claim", ModInput_ClaimIdle(BTN_A, MODINPUT_OWNER_TEST_IDLE, DO_ACTION_MARCH));
    SAY("idle_owner", ModInput_IdleOwner(BTN_A) == MODINPUT_OWNER_TEST_IDLE);
    SAY("idle_label_roll", ModInput_LabelFor(BTN_A, DO_ACTION_NONE) == DO_ACTION_MARCH);
    SAY("idle_label_attack", ModInput_LabelFor(BTN_A, DO_ACTION_ATTACK) == DO_ACTION_MARCH);
    SAY("idle_label_putaway", ModInput_LabelFor(BTN_A, DO_ACTION_PUTAWAY) == DO_ACTION_MARCH);
    SAY("idle_label_talk_wins", ModInput_LabelFor(BTN_A, DO_ACTION_SPEAK) == DO_ACTION_SPEAK);
    SAY("idle_label_open_wins", ModInput_LabelFor(BTN_A, DO_ACTION_OPEN) == DO_ACTION_OPEN);
    SAY("idle_player_keeps_A", (Pad(BTN_A, BTN_A, 0, 0), Filter() & BTN_A) != 0);
    SAY("idle_game_may_A", ModInput_GameMay(BTN_A));
    SAY("idle_B_label_own", ModInput_LabelFor(BTN_B, DO_ACTION_ATTACK) == DO_ACTION_ATTACK);
    // A claim of A wins over it
    ModInput_Claim(BTN_A, MODINPUT_OWNER_TEST_PROMPT, DO_ACTION_SPEAK);
    SAY("idle_owner_under_claim", ModInput_IdleOwner(BTN_A) == MODINPUT_OWNER_NONE);
    SAY("idle_label_under_claim", ModInput_LabelFor(BTN_A, DO_ACTION_NONE) == DO_ACTION_SPEAK);
    ModInput_UpdatePost(&sPlay, NULL);
    SAY("idle_ends_with_frame", ModInput_IdleOwner(BTN_A) == MODINPUT_OWNER_NONE);
    SAY("label_own_after", ModInput_LabelFor(BTN_A, DO_ACTION_NONE) == DO_ACTION_NONE);

    // An idle claim of A has A held while no one claims it (the wind-up's A held), from the last finished frame too, and
    // not once another owner claims A (a frame on from the prompt's claim above, which held it last frame)
    ModInput_UpdatePost(&sPlay, NULL);
    Pad(BTN_A, 0, 0, 0);
    ModInput_ClaimIdle(BTN_A, MODINPUT_OWNER_TEST_IDLE, DO_ACTION_MARCH);
    SAY("idle_held_A", ModInput_Held(MODINPUT_OWNER_TEST_IDLE, BTN_A));
    SAY("idle_held_A_other_not", !ModInput_Held(MODINPUT_OWNER_TEST_STAND, BTN_A));
    ModInput_UpdatePost(&sPlay, NULL);
    SAY("idle_held_A_last_frame", ModInput_Held(MODINPUT_OWNER_TEST_IDLE, BTN_A));
    ModInput_Claim(BTN_A, MODINPUT_OWNER_TEST_PROMPT, DO_ACTION_SPEAK);
    SAY("idle_held_A_claimed_not", !ModInput_Held(MODINPUT_OWNER_TEST_IDLE, BTN_A));
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_ClaimIdle(BTN_A, MODINPUT_OWNER_TEST_IDLE, DO_ACTION_MARCH);
    SAY("idle_held_A_claimed_last_frame_not", !ModInput_Held(MODINPUT_OWNER_TEST_IDLE, BTN_A));
    ModInput_UpdatePost(&sPlay, NULL);

    // Idle claims by priority: the transformation's (2) keeps A from the developer kit's (0) made after it; the same owner
    // again has it
    ModInput_UpdatePost(&sPlay, NULL);
    Pad(0, 0, 0, 0);
    ModInput_ClaimIdle(BTN_A, MODINPUT_OWNER_TEST_IDLE, DO_ACTION_MARCH);
    SAY("idle_lower_priority_refused",
        !ModInput_ClaimIdleEx(BTN_A, MODINPUT_OWNER_DEV_KIT, DO_ACTION_JUMP, MODINPUT_IDLE_TAKES_ROLL));
    SAY("idle_higher_keeps_label", ModInput_LabelFor(BTN_A, DO_ACTION_NONE) == DO_ACTION_MARCH);
    SAY("idle_same_priority_later_wins", ModInput_ClaimIdle(BTN_A, MODINPUT_OWNER_TEST_IDLE, DO_ACTION_JUMP) &&
                                             (ModInput_LabelFor(BTN_A, DO_ACTION_NONE) == DO_ACTION_JUMP));
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_UpdatePost(&sPlay, NULL);

    // The takes: a roll's (the held jump's) takes A where it would do nothing or roll, the running roll outdoors (ATTACK
    // while not Z-targeting) too, but not the lock-on's jump attack (ATTACK while Z-targeting) nor the put-away
    SAY("roll_claim", ModInput_ClaimIdleEx(BTN_A, MODINPUT_OWNER_DEV_KIT, DO_ACTION_JUMP, MODINPUT_IDLE_TAKES_ROLL));
    SAY("roll_takes_none", ModInput_LabelFor(BTN_A, DO_ACTION_NONE) == DO_ACTION_JUMP);
    SAY("roll_takes_none_owner", ModInput_IdleOwner(BTN_A) == MODINPUT_OWNER_DEV_KIT);
    SAY("roll_takes_running_roll", ModInput_LabelFor(BTN_A, DO_ACTION_ATTACK) == DO_ACTION_JUMP);
    SAY("roll_takes_running_roll_owner", ModInput_IdleOwner(BTN_A) == MODINPUT_OWNER_DEV_KIT);
    SAY("roll_leaves_putaway", ModInput_LabelFor(BTN_A, DO_ACTION_PUTAWAY) == DO_ACTION_PUTAWAY);
    SAY("roll_leaves_putaway_owner", ModInput_IdleOwner(BTN_A) == MODINPUT_OWNER_NONE);
    SAY("roll_leaves_talk", ModInput_LabelFor(BTN_A, DO_ACTION_SPEAK) == DO_ACTION_SPEAK);
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_ClaimIdleEx(BTN_A, MODINPUT_OWNER_DEV_KIT, DO_ACTION_JUMP,
                         MODINPUT_IDLE_TAKES_ROLL | MODINPUT_IDLE_Z_TARGETING);
    SAY("roll_leaves_jump_attack", ModInput_LabelFor(BTN_A, DO_ACTION_ATTACK) == DO_ACTION_ATTACK);
    SAY("roll_leaves_jump_attack_owner", ModInput_IdleOwner(BTN_A) == MODINPUT_OWNER_NONE);
    SAY("roll_z_targeting_takes_none", ModInput_LabelFor(BTN_A, DO_ACTION_NONE) == DO_ACTION_JUMP);
    // The transformation's takes all three, as before
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_ClaimIdle(BTN_A, MODINPUT_OWNER_TEST_IDLE, DO_ACTION_MARCH);
    SAY("all_takes_jump_attack", ModInput_LabelFor(BTN_A, DO_ACTION_ATTACK) == DO_ACTION_MARCH);
    SAY("all_takes_putaway", ModInput_LabelFor(BTN_A, DO_ACTION_PUTAWAY) == DO_ACTION_MARCH);
    ModInput_UpdatePost(&sPlay, NULL);
    // The lock-on's hops (MODINPUT_IDLE_TAKES_HOP: a body's jumps while he's locked on): Player's own JUMP there (his
    // label locked on with nothing drawn) taken with it, never without it
    ModInput_ClaimIdleEx(BTN_A, MODINPUT_OWNER_DEV_KIT, DO_ACTION_JUMP, MODINPUT_IDLE_TAKES_ALL | MODINPUT_IDLE_TAKES_HOP);
    ModInput_LabelFor(BTN_A, DO_ACTION_JUMP);
    SAY("hop_takes_lock_on_jump_owner", ModInput_IdleOwner(BTN_A) == MODINPUT_OWNER_DEV_KIT);
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_ClaimIdle(BTN_A, MODINPUT_OWNER_DEV_KIT, DO_ACTION_JUMP);
    ModInput_LabelFor(BTN_A, DO_ACTION_JUMP);
    SAY("all_leaves_lock_on_jump_owner", ModInput_IdleOwner(BTN_A) == MODINPUT_OWNER_NONE);
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_UpdatePost(&sPlay, NULL);

    // ModInput_IdlePressed: the idle claim's owner's press only where Player's own A is one it takes, and nobody's
    // claimed or taken A this frame or the last finished one
    ModInput_LabelFor(BTN_A, DO_ACTION_NONE);
    Pad(BTN_A, BTN_A, 0, 0);
    SAY("idle_pressed_no_claim", !ModInput_IdlePressed(MODINPUT_OWNER_DEV_KIT, BTN_A));
    ModInput_ClaimIdleEx(BTN_A, MODINPUT_OWNER_DEV_KIT, DO_ACTION_JUMP, MODINPUT_IDLE_TAKES_ROLL);
    SAY("idle_pressed", ModInput_IdlePressed(MODINPUT_OWNER_DEV_KIT, BTN_A));
    SAY("idle_pressed_other_owner", !ModInput_IdlePressed(MODINPUT_OWNER_TEST_IDLE, BTN_A));
    SAY("idle_pressed_only_A", !ModInput_IdlePressed(MODINPUT_OWNER_DEV_KIT, BTN_B));
    Pad(BTN_A, 0, 0, 0);
    SAY("idle_pressed_held_not", !ModInput_IdlePressed(MODINPUT_OWNER_DEV_KIT, BTN_A));
    Pad(BTN_A, BTN_A, 0, 0);
    // Player's own A talks: not the claim's
    ModInput_LabelFor(BTN_A, DO_ACTION_SPEAK);
    SAY("idle_pressed_talk_not", !ModInput_IdlePressed(MODINPUT_OWNER_DEV_KIT, BTN_A));
    ModInput_LabelFor(BTN_A, DO_ACTION_NONE);
    // An owner's claim of A (a chest of the mod's): not the idle claim's, nor the frame after
    ModInput_Claim(BTN_A, MODINPUT_OWNER_MOD_CHEST, DO_ACTION_OPEN);
    SAY("idle_pressed_claimed_not", !ModInput_IdlePressed(MODINPUT_OWNER_DEV_KIT, BTN_A));
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_ClaimIdleEx(BTN_A, MODINPUT_OWNER_DEV_KIT, DO_ACTION_JUMP, MODINPUT_IDLE_TAKES_ROLL);
    SAY("idle_pressed_claimed_last_frame_not", !ModInput_IdlePressed(MODINPUT_OWNER_DEV_KIT, BTN_A));
    ModInput_UpdatePost(&sPlay, NULL);
    // Its own idle claim the frame before (an idle claim strips nothing): pressed
    ModInput_ClaimIdleEx(BTN_A, MODINPUT_OWNER_DEV_KIT, DO_ACTION_JUMP, MODINPUT_IDLE_TAKES_ROLL);
    SAY("idle_pressed_own_last_frame", ModInput_IdlePressed(MODINPUT_OWNER_DEV_KIT, BTN_A));
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_UpdatePost(&sPlay, NULL);
    // Its own full claim of A the frame before (a body's air claim, the frame before he lands): A stripped then, but its
    // own, so pressed; another owner's full claim then is not (the chest's, above)
    ModInput_Claim(BTN_A, MODINPUT_OWNER_DEV_KIT, MODINPUT_NO_LABEL);
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_ClaimIdleEx(BTN_A, MODINPUT_OWNER_DEV_KIT, DO_ACTION_JUMP, MODINPUT_IDLE_TAKES_ROLL);
    SAY("idle_pressed_own_claim_last_frame", ModInput_IdlePressed(MODINPUT_OWNER_DEV_KIT, BTN_A));
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_UpdatePost(&sPlay, NULL);
    // A take of every button (the developer kit's menu): nobody's
    ModInput_ClaimIdleEx(BTN_A, MODINPUT_OWNER_DEV_KIT, DO_ACTION_JUMP, MODINPUT_IDLE_TAKES_ROLL);
    ModInput_Take(MODINPUT_BUTTONS | MODINPUT_STICK, MODINPUT_OWNER_DEV_KIT);
    SAY("idle_pressed_taken_not", !ModInput_IdlePressed(MODINPUT_OWNER_DEV_KIT, BTN_A));
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_UpdatePost(&sPlay, NULL);
    // Read by an actor after Player's update has ended the frame's claims (a transformation's wind-up): the last finished
    // frame's idle claim, while nobody's made one since
    ModInput_ClaimIdle(BTN_A, MODINPUT_OWNER_TEST_IDLE, DO_ACTION_MARCH);
    ModInput_UpdatePost(&sPlay, NULL);
    SAY("idle_pressed_last_frame", ModInput_IdlePressed(MODINPUT_OWNER_TEST_IDLE, BTN_A));
    ModInput_UpdatePost(&sPlay, NULL);
    SAY("idle_pressed_two_frames_on_not", !ModInput_IdlePressed(MODINPUT_OWNER_TEST_IDLE, BTN_A));
    Pad(0, 0, 0, 0);

    // A scene start forgets the last frame too
    ModInput_Claim(BTN_R, MODINPUT_OWNER_TEST_VEHICLE2, MODINPUT_NO_LABEL);
    ModInput_UpdatePost(&sPlay, NULL);
    ModInput_OnSceneStart(&sPlay);
    SAY("scene_start_game_may", ModInput_GameMay(BTN_R));
    Pad(BTN_R, 0, 0, 0);
    SAY("scene_start_not_held", !ModInput_Held(MODINPUT_OWNER_TEST_VEHICLE2, BTN_R));

    // Labels of the mod's own: "Taunt", five letters
    {
        static u8 tex[DO_ACTION_TEX_SIZE];
        static u8 again[DO_ACTION_TEX_SIZE];

        FakeLabels();
        SAY("label_known", ModInput_LabelTex(MOD_DO_ACTION_TAUNT, NULL));
        SAY("label_game_not_mod", !ModInput_LabelTex(DO_ACTION_PUNCH, NULL) &&
                                      !ModInput_LabelTex(MOD_DO_ACTION_FIRST - 1, NULL) &&
                                      !ModInput_LabelTex(DO_ACTION_NONE, tex));
        SAY("label_spelled", ModInput_LabelTex(MOD_DO_ACTION_TAUNT, tex));
        CheckLabel(tex);
        ModInput_LabelTex(MOD_DO_ACTION_TAUNT, again);
        SAY("label_kept", memcmp(tex, again, DO_ACTION_TEX_SIZE) == 0);
    }
    return 0;
}
"""


# The test's own owners, after the kit's: stand-ins for a mod's, each at a priority the cases need (an owner that takes
# Link's controls over at 8, a fire's button at 7 under it, a cursor at 4, two vehicles and a power's buttons at 3, a
# transformation's idle claim of A at 2, a prompt's A at 1)
TEST_OWNERS = (
    ("MODINPUT_OWNER_TEST_TAKEOVER", 'MODINPUT_OWNER_LINE(8, MODINPUT_TAKES_OVER, "a take-over")'),
    ("MODINPUT_OWNER_TEST_FIRE", 'MODINPUT_OWNER_LINE(7, 0, "a fire on L")'),
    ("MODINPUT_OWNER_TEST_CURSOR", 'MODINPUT_OWNER_LINE(4, 0, "a cursor")'),
    ("MODINPUT_OWNER_TEST_VEHICLE", 'MODINPUT_OWNER_LINE(3, 0, "a vehicle")'),
    ("MODINPUT_OWNER_TEST_VEHICLE2", 'MODINPUT_OWNER_LINE(3, 0, "another vehicle")'),
    ("MODINPUT_OWNER_TEST_STAND", 'MODINPUT_OWNER_LINE(3, 0, "a power\'s buttons")'),
    ("MODINPUT_OWNER_TEST_IDLE", 'MODINPUT_OWNER_LINE(2, 0, "a transformation")'),
    ("MODINPUT_OWNER_TEST_PROMPT", 'MODINPUT_OWNER_LINE(1, 0, "a prompt")'),
)


def main():
    mod = Path(sys.argv[1]).resolve()
    decomp = Path(sys.argv[2]).resolve()
    os_cont = (decomp / "include/PR/os_cont.h").read_text()
    controller = (decomp / "include/controller.h").read_text()
    interface = (decomp / "include/z64interface.h").read_text()
    buttons = ["R_CBUTTONS", "L_CBUTTONS", "D_CBUTTONS", "U_CBUTTONS", "R_TRIG", "L_TRIG", "R_JPAD", "L_JPAD",
               "D_JPAD", "U_JPAD", "START_BUTTON", "Z_TRIG", "B_BUTTON", "A_BUTTON"]
    btns = ["BTN_A", "BTN_B", "BTN_Z", "BTN_START", "BTN_DUP", "BTN_DDOWN", "BTN_DLEFT", "BTN_DRIGHT", "BTN_L", "BTN_R",
            "BTN_CUP", "BTN_CDOWN", "BTN_CLEFT", "BTN_CRIGHT", "CHECK_BTN_ALL", "CHECK_BTN_ANY"]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "libc").mkdir()
        (tmp / "ultra64.h").write_text(
            "#ifndef ULTRA64_H\n#define ULTRA64_H\n#include <string.h>\n"
            "typedef signed char s8;\ntypedef unsigned char u8;\ntypedef short s16;\ntypedef unsigned short u16;\n"
            "typedef int s32;\ntypedef unsigned int u32;\ntypedef float f32;\ntypedef unsigned long long u64;\n"
            "#endif\n")
        (tmp / "libc/assert.h").write_text("#define static_assert(cond, msg) _Static_assert(cond, msg)\n")
        (tmp / "global.h").write_text(
            "#ifndef GLOBAL_H\n#define GLOBAL_H\n#include \"ultra64.h\"\n"
            "#define true 1\n#define false 0\n#define NULL ((void*)0)\n"
            "#define ARRAY_COUNT(arr) (s32)(sizeof(arr) / sizeof(arr[0]))\n"
            "#define bzero(begin, length) memset((begin), 0, (length))\n"
            "#define bcopy(src, dest, n) memmove((dest), (src), (n))\n"
            + defines(os_cont, buttons) + "\n" + defines(controller, btns) + "\n"
            + "typedef struct OSContPad { u16 button; s8 stick_x; s8 stick_y; u8 errno; } OSContPad;\n"
            "typedef struct Input { OSContPad cur; OSContPad prev; OSContPad press; OSContPad rel; } Input;\n"
            "typedef struct GameState { Input input[4]; } GameState;\n"
            "typedef struct PlayState { GameState state; } PlayState;\n"
            "typedef struct Player { int unused; } Player;\n"
            "#define CONTROLLER1(gameState) (&(gameState)->input[0])\n"
            # (The game's read of the stick as a push and a way: its push is what the test asks, rel's x here)
            "static void Lib_GetControlStickData(f32* mag, s16* angle, Input* input) {\n"
            "    *mag = input->rel.stick_x; *angle = input->rel.stick_y; }\n"
            + enum_block(interface, "DoAction") + "\n"
            + defines(interface, ["DO_ACTION_TEX_WIDTH", "DO_ACTION_TEX_HEIGHT", "DO_ACTION_TEX_SIZE"]) + "\n"
            # (The ROM: the stand-in do_action_static the driver fills, at 0)
            "extern u8 gTestRom[];\n"
            "#define SEGMENT_ROM_START(segName) 0\n"
            "static s32 DmaMgr_RequestSync(void* ram, u32 vrom, u32 size) { memcpy(ram, gTestRom + vrom, size); return 0; }\n"
            "#define osWritebackDCache(vaddr, nbytes) ((void)0)\n"
            "#endif\n")
        # An owner that never claims anything, for "another owner" (any id of the enum's that isn't the fire's or
        # the take-over's will do: the fire's own read is what it stands in for)
        driver = DRIVER.replace("MODINPUT_OWNER_FIRE_STANDIN", "MODINPUT_OWNER_TEST_FIRE")
        (tmp / "driver.c").write_text(driver)
        # The arbiter as it is, with the test's own owners after the kit's (as tools/kit.py new-actor adds one): a
        # copy beside its header's copy, so its #include "mod_input.h" finds the one with them
        header = (mod / "src/mod_input.h").read_text()
        code = (mod / "src/code/z_mod_input.c").read_text()
        if "    MODINPUT_OWNER_MAX\n" not in header or not re.search(r"static const u8 sOwners\[\] = \{\n.*?\n\};\n", code, re.S):
            raise SystemExit("test_input: no MODINPUT_OWNER_MAX or sOwners where they were looked for")
        header = header.replace("    MODINPUT_OWNER_MAX\n", "".join(f"    {o},\n" for o, _ in TEST_OWNERS) +
                                "    MODINPUT_OWNER_MAX\n", 1)
        end = re.search(r"static const u8 sOwners\[\] = \{\n.*?\n(\};\n)", code, re.S).start(1)
        code = code[:end] + "".join(f"    /* {o} */ {line},\n" for o, line in TEST_OWNERS) + code[end:]
        (tmp / "mod_input.h").write_text(header)
        (tmp / "z_mod_input.c").write_text(code)
        exe = tmp / "test_input"
        cmd = ["gcc", "-std=gnu89", "-w", "-I", str(tmp), "-I", str(mod / "src"), "-o", str(exe),
               str(tmp / "driver.c"), str(tmp / "z_mod_input.c")]
        built = subprocess.run(cmd, capture_output=True, text=True)
        if built.returncode != 0:
            print(built.stdout + built.stderr)
            raise SystemExit("test_input: z_mod_input.c didn't build on the host against the stubs")
        run = subprocess.run([str(exe)], capture_output=True, text=True, check=True)
    results = [line.split() for line in run.stdout.splitlines()]
    for name, value in results:
        check(name.replace("_", " "), value == "1")
    print(f"== the input arbiter on the host: {len(results)} checks, {len(failures)} failed")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
