/*
 * File: z_mod_input.c
 * Description: Mod: the input arbiter (see mod_input.h)
 */

#include "global.h"
#include "mod_input.h"
#include "libc/assert.h"

// An owner's line: its priority (a higher priority's claim can't be taken over, 0 to 0x7F), its flags
// (MODINPUT_TAKES_OVER: it takes Link's controls over, ModInput_TakenOver) and what it is. Only the priority and the
// flags are kept, in one byte: what it is stays here, for whoever reads the table (tools/kit.py list owners), and costs
// no RAM
#define MODINPUT_TAKES_OVER 0x80
#define MODINPUT_OWNER_LINE(priority, flags, what) ((priority) | (flags))

/**
 * Every owner, and its priority. The priorities give each button and label the owner it had before the arbiter, when
 * the last claim of a frame won and two claimed only if A was still free: claims are made in the order the actors
 * update (the props, then the item actions, then the bosses), then the next frame's frameInput rows (z_mod_hooks.c),
 * and a later one has the same or a higher priority than one before it, except where it used to give way.
 */
static const u8 sOwners[] = {
    /* MODINPUT_OWNER_NONE */ MODINPUT_OWNER_LINE(0, 0, "no one"),
    // Link at the wheel of a vehicle of the vehicle kit's (src/kit/mod_vehicle.inc.c): Player gets nothing at all (a
    // take: no claim, no priority)
    /* MODINPUT_OWNER_DRIVING */ MODINPUT_OWNER_LINE(0, 0, "at a wheel"),
    // A hold reserved from a press, until the cutscene that holds Link takes it over (ModHold_Reserve): Player gets
    // nothing at all (a take)
    /* MODINPUT_OWNER_HOLD */ MODINPUT_OWNER_LINE(0, 0, "a hold reserved"),
    // The quest log's journal open (its boxes read the pad): Player gets nothing at all (a take)
    /* MODINPUT_OWNER_JOURNAL */ MODINPUT_OWNER_LINE(0, 0, "the journal"),
    // The developer kit's menu open (its boxes read the pad): Player gets nothing at all (a take)
    /* MODINPUT_OWNER_DEV_KIT */ MODINPUT_OWNER_LINE(0, 0, "the developer kit's menu"),
    // The game's item prompt in a person's talk (ModTalk_Shown, src/kit/mod_talk.inc.c): A, B and the C buttons,
    // above everyone (the box is up: nothing else of the mod's acts)
    /* MODINPUT_OWNER_TALK_SHOW */ MODINPUT_OWNER_LINE(9, 0, "the talk's item prompt"),
    // Start to skip a cutscene of the mod's, while it can be skipped: above everyone (nobody else has Start)
    /* MODINPUT_OWNER_CS_SKIP */ MODINPUT_OWNER_LINE(9, 0, "a cutscene's skip"),
    // A to open a chest of the mod's (the give kit's ModChestMod: an item action)
    /* MODINPUT_OWNER_MOD_CHEST */ MODINPUT_OWNER_LINE(4, 0, "a chest of the mod's"),
    // B in the frame a full charged spin is let go of, with a blade whose effects take it over (the blade registry's
    // row, before Player reads his input: mod_blade.h's MOD_BLADE_TAKES_SPIN). And B taken from Player (a take: no
    // claim) while a blade laid down is out of his hand in the form it was laid in
    /* MODINPUT_OWNER_BLADE */ MODINPUT_OWNER_LINE(8, 0, "a blade taking a spin over"),
};

#define NUM_BITS 17 // The 16 buttons and the stick
#define MODINPUT_A_BIT 15 // BTN_A's place in sOwner

// This frame's claims: who has each button (and the stick), the labels on A and B and whose they are, what Player
// doesn't see, and what's been used up and by whom
static u8 sOwner[NUM_BITS];
static s8 sLabel[2];
static u8 sLabelOwner[2];
static u32 sStrip;
static u32 sConsumed;
static u8 sConsumedBy[NUM_BITS];
// The idle claim of A (ModInput_ClaimIdleEx): its owner, label and takes (MODINPUT_IDLE_*); and Player's own label on
// A as his last update left it (ModInput_LabelFor's `own`), which the takes are about
static u8 sIdleOwner;
static s8 sIdleLabel;
static u8 sIdleTakes;
static s8 sOwnA;
// The remap asked this frame (ModInput_Remap): Player's copy gets sRemapTo where the pad has sRemapFrom (0: none)
static u16 sRemapFrom;
static u16 sRemapTo;
static u8 sRemapOwner;
// The last finished frame's claims: who had each button, and what Player didn't see, and its idle claim of A's owner
// and takes (ModInput_GameMay, ModInput_Has, ModInput_IdlePressed). sLastOwner and sLastStrip not static: the play
// test reads them (mm.Game.input_owners, _input_taken)
u8 sLastOwner[NUM_BITS];
static u8 sLastIdleOwner;
static u8 sLastIdleTakes;
u32 sLastStrip;
// What's been claimed, and what's held by an owner that takes Link's controls over (MODINPUT_TAKES_OVER): this frame's,
// and the last finished frame's, for ModInput_GameMay and _TakenOver
static u32 sClaimed;
static u32 sTakenOver;
static u32 sLastClaimed;
static u32 sLastTakenOver;
// The pad, as the game read it (CONTROLLER1)
static Input* sPad = NULL;
// Player's copy of the pad as ModInput_Filter left it, this frame only (ModInput_TakeNow), NULL outside his update
static Input* sFiltered = NULL;

// A line for every owner, in the enum's order (IDO names the assert by its line: never one of sfx.h's, 63 to 69)
static_assert(ARRAY_COUNT(sOwners) == MODINPUT_OWNER_MAX, "sOwners needs a line for every ModInputOwner");

static s32 ModInput_Priority(s32 owner) {
    // (MODINPUT_OWNER_NONE's line is 0, and an owner below it is past the end as unsigned)
    return ((u32)owner < MODINPUT_OWNER_MAX) ? (sOwners[owner] & ~MODINPUT_TAKES_OVER) : 0;
}

static void ModInput_Clear(void) {
    // (MODINPUT_OWNER_NONE is 0)
    bzero(sOwner, sizeof(sOwner));
    bzero(sConsumedBy, sizeof(sConsumedBy));
    sLabel[0] = sLabel[1] = -1;
    sLabelOwner[0] = sLabelOwner[1] = MODINPUT_OWNER_NONE;
    sStrip = 0;
    sClaimed = 0;
    sTakenOver = 0;
    sConsumed = 0;
    sIdleOwner = MODINPUT_OWNER_NONE;
    sIdleLabel = -1;
    sIdleTakes = 0;
    sRemapFrom = 0;
}

s32 ModInput_Free(u32 buttons, s32 owner) {
    s32 priority = ModInput_Priority(owner);
    s32 i;

    // (Bit by bit while any are left, here and below: a loop the compiler keeps short)
    for (i = 0; buttons != 0; i++, buttons >>= 1) {
        if ((buttons & 1) && (ModInput_Priority(sOwner[i]) > priority)) {
            return false;
        }
    }
    return true;
}

s32 ModInput_ShowLabel(u32 button, s32 owner, s32 label) {
    s32 slot = (button == BTN_A) ? 0 : ((button == BTN_B) ? 1 : -1);

    if ((slot < 0) || (label == MODINPUT_NO_LABEL)) {
        return false;
    }
    // (No one's priority is 0, below any owner's)
    if (ModInput_Priority(sLabelOwner[slot]) > ModInput_Priority(owner)) {
        return false;
    }
    sLabel[slot] = label;
    sLabelOwner[slot] = owner;
    return true;
}

s32 ModInput_Claim(u32 buttons, s32 owner, s32 label) {
    u32 bits = buttons;
    s32 i;

    if (!ModInput_Free(buttons, owner)) {
        return false;
    }
    for (i = 0; bits != 0; i++, bits >>= 1) {
        if (bits & 1) {
            sOwner[i] = owner;
        }
    }
    sStrip |= buttons;
    sClaimed |= buttons;
    // (A claim of a button taken over by one that doesn't take over gives it back to Link, and the other way round)
    if (((u32)owner < MODINPUT_OWNER_MAX) && (sOwners[owner] & MODINPUT_TAKES_OVER)) {
        sTakenOver |= buttons;
    } else {
        sTakenOver &= ~buttons;
    }
    if (buttons & BTN_A) {
        ModInput_ShowLabel(BTN_A, owner, label);
    }
    if (buttons & BTN_B) {
        ModInput_ShowLabel(BTN_B, owner, label);
    }
    return true;
}

void ModInput_Take(u32 buttons, s32 owner) {
    sStrip |= buttons;
}

void ModInput_TakeNow(u32 buttons, s32 owner) {
    ModInput_Take(buttons, owner);
    if (sFiltered != NULL) {
        sFiltered->cur.button &= ~buttons;
        sFiltered->press.button &= ~buttons;
        sFiltered->rel.button &= ~buttons;
    }
}

s32 ModInput_Pressed(s32 owner, u32 button) {
    u32 bits;
    s32 i;

    if ((sPad == NULL) || !CHECK_BTN_ALL(sPad->press.button, button)) {
        return false;
    }
    for (i = 0, bits = button & sConsumed; bits != 0; i++, bits >>= 1) {
        if ((bits & 1) && (sConsumedBy[i] != owner)) {
            return false;
        }
    }
    return true;
}

void ModInput_Consume(u32 buttons, s32 owner) {
    u32 bits;
    s32 i;

    for (i = 0, bits = buttons & ~sConsumed; bits != 0; i++, bits >>= 1) {
        if (bits & 1) {
            sConsumedBy[i] = owner;
        }
    }
    sConsumed |= buttons;
    sStrip |= buttons;
}

s32 ModInput_Label(u32 button) {
    if (button == BTN_A) {
        return sLabel[0];
    }
    if (button == BTN_B) {
        return sLabel[1];
    }
    return -1;
}

/**
 * Labels of the mod's own (mod_input.h): a letter is the ink of `width` columns of the game's label `doAction` from
 * column `x` (the game's labels draw only two shades, ink and its outline, so the ink is what's copied, and the outline
 * drawn again around the word)
 */
typedef struct ModLabelLetter {
    u8 doAction;
    u8 x;
    u8 width;
} ModLabelLetter;

#define MODLABEL_LETTERS 8

typedef struct ModLabel {
    u8 count;
    ModLabelLetter letters[MODLABEL_LETTERS];
} ModLabel;

// By MOD_DO_ACTION_* from MOD_DO_ACTION_FIRST
static const ModLabel sModLabels[] = {
    // MOD_DO_ACTION_TAUNT: Throw's T, Attack's a, Punch's u and n, Quit's t
    { 5,
      { { DO_ACTION_THROW, 12, 5 },
        { DO_ACTION_ATTACK, 23, 4 },
        { DO_ACTION_PUNCH, 17, 4 },
        { DO_ACTION_PUNCH, 22, 4 },
        { DO_ACTION_QUIT, 28, 3 } } },
};

#define MODLABEL_ROW_BYTES (DO_ACTION_TEX_WIDTH / 2)
// A label of the game's is read a band of rows at a time
#define MODLABEL_BAND_ROWS 4
#define MODLABEL_INK 0xF     // IA4: full intensity, opaque
#define MODLABEL_OUTLINE 0x1 // IA4: black, opaque

// The last label spelled (0: none yet), kept, as the B label is loaded every frame; and the band being read
static u64 sModLabelTex[DO_ACTION_TEX_SIZE / sizeof(u64)];
static u16 sModLabelSpelled;
static u64 sModLabelBand[MODLABEL_BAND_ROWS * MODLABEL_ROW_BYTES / sizeof(u64)];

static s32 ModInput_LabelPixel(u8* tex, s32 x, s32 y) {
    u8 b = tex[y * MODLABEL_ROW_BYTES + (x >> 1)];

    return (x & 1) ? (b & 0xF) : (b >> 4);
}

static void ModInput_LabelPut(u8* tex, s32 x, s32 y, s32 v) {
    u8* b = &tex[y * MODLABEL_ROW_BYTES + (x >> 1)];

    *b = (x & 1) ? ((*b & 0xF0) | v) : ((*b & 0x0F) | (v << 4));
}

static void ModInput_SpellLabel(const ModLabel* label) {
    u8* out = (u8*)sModLabelTex;
    u8* band = (u8*)sModLabelBand;
    const ModLabelLetter* letter;
    s32 width = label->count - 1;
    s32 at;
    s32 i;
    s32 row;
    s32 x;
    s32 y;
    s32 dx;
    s32 dy;

    bzero(out, DO_ACTION_TEX_SIZE);
    for (i = 0; i < label->count; i++) {
        width += label->letters[i].width;
    }
    at = (DO_ACTION_TEX_WIDTH - width) / 2;
    for (i = 0; i < label->count; i++) {
        letter = &label->letters[i];
        for (row = 0; row < DO_ACTION_TEX_HEIGHT; row += MODLABEL_BAND_ROWS) {
            DmaMgr_RequestSync(band,
                               SEGMENT_ROM_START(do_action_static) + letter->doAction * DO_ACTION_TEX_SIZE +
                                   row * MODLABEL_ROW_BYTES,
                               sizeof(sModLabelBand));
            for (y = 0; y < MODLABEL_BAND_ROWS; y++) {
                for (x = 0; x < letter->width; x++) {
                    if (ModInput_LabelPixel(band, letter->x + x, y) == MODLABEL_INK) {
                        ModInput_LabelPut(out, at + x, row + y, MODLABEL_INK);
                    }
                }
            }
        }
        at += letter->width + 1;
    }
    // The outline: every pixel that isn't ink, next to some (ink is only ever compared, so this can be done in place)
    for (y = 0; y < DO_ACTION_TEX_HEIGHT; y++) {
        for (x = 0; x < DO_ACTION_TEX_WIDTH; x++) {
            if (ModInput_LabelPixel(out, x, y) == MODLABEL_INK) {
                continue;
            }
            for (dy = -1; dy <= 1; dy++) {
                for (dx = -1; dx <= 1; dx++) {
                    if (((u32)(y + dy) < DO_ACTION_TEX_HEIGHT) && ((u32)(x + dx) < DO_ACTION_TEX_WIDTH) &&
                        (ModInput_LabelPixel(out, x + dx, y + dy) == MODLABEL_INK)) {
                        ModInput_LabelPut(out, x, y, MODLABEL_OUTLINE);
                    }
                }
            }
        }
    }
}

s32 ModInput_LabelTex(u16 doAction, void* tex) {
    if ((doAction < MOD_DO_ACTION_FIRST) || (doAction >= MOD_DO_ACTION_FIRST + ARRAY_COUNT(sModLabels))) {
        return false;
    }
    if (tex == NULL) {
        return true;
    }
    if (sModLabelSpelled != doAction) {
        ModInput_SpellLabel(&sModLabels[doAction - MOD_DO_ACTION_FIRST]);
        sModLabelSpelled = doAction;
    }
    bcopy(sModLabelTex, tex, DO_ACTION_TEX_SIZE);
    // (The RDP reads it from memory, not the CPU's cache)
    osWritebackDCache(tex, DO_ACTION_TEX_SIZE);
    return true;
}

/**
 * Whether `owner` has every bit of `buttons`: claimed by it this frame, or in the last finished frame and by no one
 * since. None of them used up by another owner either
 */
static s32 ModInput_Has(s32 owner, u32 buttons) {
    s32 i;

    if ((owner == MODINPUT_OWNER_NONE) || (sPad == NULL)) {
        return false;
    }
    // (Bit by bit, while any are left)
    for (i = 0; buttons != 0; i++, buttons >>= 1) {
        if (!(buttons & 1)) {
            continue;
        }
        if ((sConsumed & (1 << i)) && (sConsumedBy[i] != owner)) {
            return false;
        }
        if ((sOwner[i] == owner) || ((sOwner[i] == MODINPUT_OWNER_NONE) && (sLastOwner[i] == owner))) {
            continue;
        }
        // An idle claim of A has it while no one claims it, this frame or the last finished one
        if (((1 << i) == BTN_A) && (sOwner[i] == MODINPUT_OWNER_NONE) && (sLastOwner[i] == MODINPUT_OWNER_NONE) &&
            ((sIdleOwner == owner) || (sLastIdleOwner == owner))) {
            continue;
        }
        return false;
    }
    return true;
}

s32 ModInput_Held(s32 owner, u32 button) {
    return ModInput_Has(owner, button) && CHECK_BTN_ALL(sPad->cur.button, button);
}

s32 ModInput_Stick(s32 owner, s8* x, s8* y) {
    if (!ModInput_Has(owner, MODINPUT_STICK)) {
        *x = *y = 0;
        return false;
    }
    *x = sPad->rel.stick_x;
    *y = sPad->rel.stick_y;
    return true;
}

s32 ModInput_StickDir(s32 owner, f32* mag, s16* angle) {
    if (!ModInput_Has(owner, MODINPUT_STICK)) {
        *mag = 0.0f;
        *angle = 0;
        return false;
    }
    Lib_GetControlStickData(mag, angle, sPad);
    return true;
}

s32 ModInput_GameMay(u32 buttons) {
    // Only a claim keeps a button from the game: a take hides it from Player alone (at a wheel, in the journal, the
    // game's L still toggles the minimap, as it always did)
    return !((sClaimed | sLastClaimed) & buttons);
}

s32 ModInput_TakenOver(u32 button) {
    return ((sTakenOver | sLastTakenOver) & button) != 0;
}

s32 ModInput_ClaimIdleEx(u32 button, s32 owner, s32 label, u32 takes) {
    // Only A; an idle claim of a higher priority keeps it, and of the same the later one has it
    if ((button != BTN_A) || (ModInput_Priority(sIdleOwner) > ModInput_Priority(owner))) {
        return false;
    }
    sIdleOwner = owner;
    sIdleLabel = label;
    sIdleTakes = takes;
    return true;
}

/**
 * Whether Player's own A (`own`, his label) is one an idle claim with `takes` takes: nothing or a roll (NONE), an
 * attack (ATTACK: with TAKES_ROLL only while he isn't Z-targeting, when it's the running roll outdoors), a put-away
 */
static s32 ModInput_IdleTakes(s32 own, u32 takes) {
    if (own == DO_ACTION_NONE) {
        return (takes & (MODINPUT_IDLE_TAKES_NONE | MODINPUT_IDLE_TAKES_ROLL)) != 0;
    }
    if (own == DO_ACTION_ATTACK) {
        return (takes & MODINPUT_IDLE_TAKES_ATTACK) ||
               ((takes & MODINPUT_IDLE_TAKES_ROLL) && !(takes & MODINPUT_IDLE_Z_TARGETING));
    }
    if (own == DO_ACTION_DIVE) {
        return (takes & MODINPUT_IDLE_TAKES_DIVE) != 0;
    }
    if (own == DO_ACTION_JUMP) {
        // (Locked on with nothing drawn: his A the lock-on's hop or jump)
        return (takes & MODINPUT_IDLE_TAKES_HOP) != 0;
    }
    return (own == DO_ACTION_PUTAWAY) && (takes & MODINPUT_IDLE_TAKES_PUTAWAY);
}

s32 ModInput_IdleHops(u32 button) {
    return (button == BTN_A) && (sIdleTakes & MODINPUT_IDLE_TAKES_HOP);
}

void ModInput_Remap(u32 button, u32 to, s32 owner) {
    sRemapFrom = button & MODINPUT_BUTTONS;
    sRemapTo = to & MODINPUT_BUTTONS;
    sRemapOwner = owner;
}

s32 ModInput_IdleOwner(u32 button) {
    // Below every claim of A, nothing while Player doesn't see A at all, and only where his own A is one it takes
    return ((button == BTN_A) && !(sStrip & BTN_A) && ModInput_IdleTakes(sOwnA, sIdleTakes)) ? sIdleOwner
                                                                                             : MODINPUT_OWNER_NONE;
}

s32 ModInput_IdlePressed(s32 owner, u32 button) {
    // The idle claim this frame's, or the last finished frame's while none's been made since (an actor that claims
    // after it reads, as Player's update has ended the frame's claims). Never while A is kept from Player this frame,
    // nor while another owner kept it last frame; the owner's own claim of it last frame (Mario's A in the air, the
    // frame before he lands) doesn't keep its idle claim from a press
    s32 now = (sIdleOwner != MODINPUT_OWNER_NONE);
    s32 idle = now ? sIdleOwner : sLastIdleOwner;

    if ((button != BTN_A) || (idle != owner) || (sStrip & BTN_A) ||
        ((sLastStrip & BTN_A) && (sLastOwner[MODINPUT_A_BIT] != owner)) ||
        !ModInput_IdleTakes(sOwnA, now ? sIdleTakes : sLastIdleTakes)) {
        return false;
    }
    return ModInput_Pressed(owner, BTN_A);
}

s32 ModInput_LabelFor(u32 button, s32 own) {
    s32 label = ModInput_Label(button);

    // Player's own label on A, kept for what the idle claims take (asked as his next update acts on A)
    if (button == BTN_A) {
        sOwnA = own;
    }
    if (label >= 0) {
        return label;
    }
    // An idle claim covers A where Player's own A is one it takes
    if (ModInput_IdleOwner(button) != MODINPUT_OWNER_NONE) {
        return sIdleLabel;
    }
    return own;
}

void ModInput_Filter(void* inputArg) {
    Input* input = (Input*)inputArg;
    u16 buttons = sStrip & MODINPUT_BUTTONS;

    sFiltered = input;

    input->cur.button &= ~buttons;
    input->press.button &= ~buttons;
    input->rel.button &= ~buttons;
    if (sStrip & MODINPUT_STICK) {
        input->cur.stick_x = input->cur.stick_y = input->rel.stick_x = input->rel.stick_y = 0;
    }
    // The remap: where the raw pad has it (held, pressed, let go), Player's copy has its stand-in; never while an owner
    // above the asker has either button this frame (telekinesis's R is never Player's Z)
    if ((sRemapFrom != 0) && (sPad != NULL) && ModInput_Free(sRemapFrom | sRemapTo, sRemapOwner)) {
        if ((sPad->cur.button & sRemapFrom) == sRemapFrom) {
            input->cur.button |= sRemapTo;
        }
        if ((sPad->press.button & sRemapFrom) == sRemapFrom) {
            input->press.button |= sRemapTo;
        }
        if ((sPad->rel.button & sRemapFrom) == sRemapFrom) {
            input->rel.button |= sRemapTo;
        }
    }
}

void ModInput_OnSceneStart(PlayState* play) {
    sPad = CONTROLLER1(&play->state);
    ModInput_Clear();
    bzero(sLastOwner, sizeof(sLastOwner));
    sLastIdleOwner = MODINPUT_OWNER_NONE;
    sLastIdleTakes = 0;
    sOwnA = DO_ACTION_NONE;
    sLastStrip = 0;
    sLastClaimed = 0;
    sLastTakenOver = 0;
}

void ModInput_UpdatePost(PlayState* play, Player* player) {
    sFiltered = NULL;
    // Claims last one frame: whoever wants a button next frame claims it again. What this frame's were is kept for
    // whoever asks after it (ModInput_GameMay, _TakenOver, ModInput_Has: the minimap, an actor's A prompt)
    bcopy(sOwner, sLastOwner, sizeof(sOwner));
    sLastIdleOwner = sIdleOwner;
    sLastIdleTakes = sIdleTakes;
    sLastStrip = sStrip;
    sLastClaimed = sClaimed;
    sLastTakenOver = sTakenOver;
    ModInput_Clear();
}
