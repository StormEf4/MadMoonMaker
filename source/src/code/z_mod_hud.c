/*
 * File: z_mod_hud.c
 * Description: Mod - the HUD's hints, stacked, and its numbers (see mod_hud.h)
 *
 * Hints asked for in a frame are kept here until the interface draws, then drawn where they asked to be, a block that
 * would overlap one before it going up above it. A hint in the ROM (the hints' ROM file, mod_hint_static) is read into
 * a slot of the cache here the first frame it's asked for, and drawn from there. Nothing here moves or counts: the
 * hints are what the features drew this frame, so a frozen feature's stay as they were. Numbers (ModHud_Number)
 * likewise, drawn where they asked to be in the game's own counter digits. Meters are placed and drawn by their
 * overlay kit (src/kit/mod_hud_meter.inc.c) as they're asked for: only where they went is kept here (ModHud_Meters),
 * for the hints and the meters after them to keep clear of.
 */

#include "global.h"
#include "mod_hud.h"
#include "assets/interface/parameter_static/parameter_static.h"

// Blocks this far apart when one goes above another
#define HINT_GAP 2

typedef struct ModHudHint {
    void* owner;
    void* tex; // In RAM: the whole strip (IA8), or a slot of the cache (its palette and band of rows, CI4)
    s16 x;
    s16 y;
    u8 rgba[4];
    u8 band; // `tex` is a slot of the cache
} ModHudHint;

static ModHudHint sHints[MODHUD_HINTS_MAX];
// How many, and the frame they were asked for in (a frame the interface didn't draw leaves none behind). Not static:
// the play test reads them
s32 sNumHints;
u32 sHintFrame;
// An owner whose block didn't all get in this frame: none of its hints are shown this frame (NULL: none)
static void* sHintRefused;

// The numbers asked for this frame (ModHud_Number)
typedef struct ModHudNumber {
    s32 value;
    s16 x;
    s16 y;
    u8 digits;
    u8 rgba[4];
} ModHudNumber;

static ModHudNumber sNumbers[MODHUD_NUMBERS_MAX];
static s32 sNumNumbers;
static u32 sNumberFrame;

// The interface's own icons (ModHud_Icon): each one's texture (IA8, `size` square, in parameter_static) and its colours
// as the game draws it (Interface_DrawCounters' primitive and environment for it), by MODHUD_ICON_*
typedef struct ModHudIconLook {
    TexturePtr tex;
    u8 size;
    u8 prim[3];
    u8 env[3];
} ModHudIconLook;

static const ModHudIconLook sIconLooks[] = {
    { gSmallKeyCounterIconTex, 16, { 200, 230, 255 }, { 0, 0, 20 } }, // MODHUD_ICON_SMALL_KEY
};

// The icons asked for this frame
typedef struct ModHudIcon {
    s16 x;
    s16 y;
    u8 icon;
    u8 a;
} ModHudIcon;

static ModHudIcon sIcons[MODHUD_ICONS_MAX];
static s32 sNumIcons;
static u32 sIconFrame;

// This frame's meters (ModHud_Meters)
static ModHudMeters sMeters;

// The hints' ROM file (src/static/mod_hint_static.c, spec/mod_static.inc): only its addresses are taken, for where a
// hint is in it. It's linked after every overlay, past the RAM's end, so a hint in RAM is never in its range
// (tools/mod_memory.py checks it on the map)
DECLARE_SEGMENT(mod_hint_static)
DECLARE_ROM_SEGMENT(mod_hint_static)

// A hint in the ROM, as in a slot: its palette, then its band of rows (CI4)
#define HINT_TLUT_SIZE (MODHUD_HINT_COLOURS * 2)

// The cache: each slot a hint as it is in the ROM (8-byte aligned, as the RDP's loads want), the hint it holds (its
// address in mod_hint_static, NULL: none yet) and the last frame it was asked for in
static u64 sHintCache[MODHUD_HINT_SLOTS][MODHUD_HINT_ROM_SIZE / 8];
static void* sHintCached[MODHUD_HINT_SLOTS];
static u32 sHintCachedFrame[MODHUD_HINT_SLOTS];

/**
 * The cache's copy of `tex`, a hint in the ROM: its own slot, or one asked for in neither this frame nor the last (the
 * RDP may still be reading the last frame's from it) read from the ROM now; NULL if every slot is still in use
 */
static void* ModHud_CachedHint(PlayState* play, void* tex) {
    u32 frame = play->state.frames;
    s32 slot = -1;
    s32 i;

    for (i = 0; i < MODHUD_HINT_SLOTS; i++) {
        if (sHintCached[i] == tex) {
            sHintCachedFrame[i] = frame;
            return sHintCache[i];
        }
        // (A slot from another game state's frames is free: its frame is past this one's, so the difference is large)
        if ((slot < 0) && ((sHintCached[i] == NULL) || ((u32)(frame - sHintCachedFrame[i]) >= 2))) {
            slot = i;
        }
    }
    if (slot < 0) {
        return NULL;
    }
    DmaMgr_RequestSync(sHintCache[slot],
                       SEGMENT_ROM_START(mod_hint_static) +
                           ((uintptr_t)tex - (uintptr_t)SEGMENT_START(mod_hint_static)),
                       MODHUD_HINT_ROM_SIZE);
    sHintCached[slot] = tex;
    sHintCachedFrame[slot] = frame;
    return sHintCache[slot];
}

void ModHud_OnSceneStart(PlayState* play) {
    sNumHints = 0;
    sNumNumbers = 0;
    sNumIcons = 0;
    sMeters.count = 0;
}

ModHudMeters* ModHud_Meters(PlayState* play) {
    if (sMeters.frame != play->state.frames) {
        sMeters.frame = play->state.frames;
        sMeters.count = 0;
    }
    return &sMeters;
}

/**
 * `owner`'s block didn't all get in this frame: the hints of it already in go (they keep their slots of the cache), and
 * the rest of it are refused as they're asked for, so it shows whole or not at all
 */
static void ModHud_RefuseBlock(void* owner) {
    sHintRefused = owner;
    while ((sNumHints > 0) && (sHints[sNumHints - 1].owner == owner)) {
        sNumHints--;
    }
}

void ModHud_Hint(PlayState* play, void* owner, void* tex, s16 x, s16 y, u8 r, u8 g, u8 b, u8 a) {
    ModHudHint* hint;
    s32 band;

    if (sHintFrame != play->state.frames) {
        sHintFrame = play->state.frames;
        sNumHints = 0;
        sHintRefused = NULL;
    }
    if ((sHintRefused != NULL) && (owner == sHintRefused)) {
        return;
    }
    if (sNumHints >= MODHUD_HINTS_MAX) {
        ModHud_RefuseBlock(owner);
        return;
    }
    // One in the ROM from the cache (none this frame while every slot's still in use)
    band = ((uintptr_t)tex >= (uintptr_t)SEGMENT_START(mod_hint_static)) &&
           ((uintptr_t)tex < (uintptr_t)SEGMENT_END(mod_hint_static));
    if (band) {
        tex = ModHud_CachedHint(play, tex);
        if (tex == NULL) {
            ModHud_RefuseBlock(owner);
            return;
        }
    }
    hint = &sHints[sNumHints++];
    hint->owner = owner;
    hint->tex = tex;
    hint->band = band;
    hint->x = x;
    hint->y = y;
    hint->rgba[0] = r;
    hint->rgba[1] = g;
    hint->rgba[2] = b;
    hint->rgba[3] = a;
}

void ModHud_Number(PlayState* play, s32 value, s32 digits, s16 x, s16 y, u8 r, u8 g, u8 b, u8 a) {
    ModHudNumber* number;

    if (sNumberFrame != play->state.frames) {
        sNumberFrame = play->state.frames;
        sNumNumbers = 0;
    }
    if (sNumNumbers >= MODHUD_NUMBERS_MAX) {
        return;
    }
    number = &sNumbers[sNumNumbers++];
    number->value = CLAMP(value, 0, 999999);
    number->digits = CLAMP(digits, 1, 6);
    number->x = x;
    number->y = y;
    number->rgba[0] = r;
    number->rgba[1] = g;
    number->rgba[2] = b;
    number->rgba[3] = a;
}

void ModHud_Icon(PlayState* play, s32 icon, s16 x, s16 y, u8 a) {
    ModHudIcon* entry;

    if (sIconFrame != play->state.frames) {
        sIconFrame = play->state.frames;
        sNumIcons = 0;
    }
    if ((sNumIcons >= MODHUD_ICONS_MAX) || (icon < 0) || (icon >= ARRAY_COUNT(sIconLooks))) {
        return;
    }
    entry = &sIcons[sNumIcons++];
    entry->icon = icon;
    entry->x = x;
    entry->y = y;
    entry->a = a;
}

/**
 * This frame's icons, each in its own colours as the game draws it by its counters (the rupee's and the small key's:
 * the overlay's setup, then its primitive and environment)
 */
static void ModHud_DrawIcons(PlayState* play) {
    const ModHudIconLook* look;
    s32 i;

    if ((sNumIcons == 0) || (sIconFrame != play->state.frames)) {
        sNumIcons = 0;
        return;
    }

    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL39_Overlay(play->state.gfxCtx);
    for (i = 0; i < sNumIcons; i++) {
        look = &sIconLooks[sIcons[i].icon];
        gDPPipeSync(OVERLAY_DISP++);
        gDPSetPrimColor(OVERLAY_DISP++, 0, 0, look->prim[0], look->prim[1], look->prim[2], sIcons[i].a);
        gDPSetEnvColor(OVERLAY_DISP++, look->env[0], look->env[1], look->env[2], 255);
        OVERLAY_DISP = Gfx_DrawTexRectIA8(OVERLAY_DISP, look->tex, look->size, look->size, sIcons[i].x, sIcons[i].y,
                                          look->size, look->size, 1 << 10, 1 << 10);
    }

    CLOSE_DISPS(play->state.gfxCtx);
    sNumIcons = 0;
}

/**
 * One of the game's counter digits (gCounterDigit0Tex, 8 by 16 I8: the interface's parameter_static, at segment 2 while
 * the interface draws) at `x`, `y` in `rgba`
 */
static Gfx* ModHud_Digit(Gfx* gfx, s32 digit, s32 x, s32 y, u8* rgba) {
    gDPPipeSync(gfx++);
    gDPSetPrimColor(gfx++, 0, 0, rgba[0], rgba[1], rgba[2], rgba[3]);
    return Gfx_DrawTexRectI8(gfx, (u8*)gCounterDigit0Tex + (8 * 16 * digit), 8, 16, x, y, 8, 16, 1 << 10, 1 << 10);
}

/**
 * This frame's numbers: each digit's shadow a step down and right, then the digit, as the game draws its counters
 */
static void ModHud_DrawNumbers(PlayState* play) {
    static u8 sShadow[4] = { 0, 0, 0, 255 };
    s32 digit[6];
    s32 count;
    s32 value;
    s32 i;
    s32 j;
    s32 x;

    if ((sNumNumbers == 0) || (sNumberFrame != play->state.frames)) {
        sNumNumbers = 0;
        return;
    }

    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL39_Overlay(play->state.gfxCtx);
    gDPSetCombineLERP(OVERLAY_DISP++, 0, 0, 0, PRIMITIVE, TEXEL0, 0, PRIMITIVE, 0, 0, 0, 0, PRIMITIVE, TEXEL0, 0,
                      PRIMITIVE, 0);
    for (i = 0; i < sNumNumbers; i++) {
        ModHudNumber* number = &sNumbers[i];

        // Its digits, the last first
        value = number->value;
        count = 0;
        do {
            digit[count++] = value % 10;
            value /= 10;
        } while ((value != 0) && (count < ARRAY_COUNT(digit)));
        while (count < number->digits) {
            digit[count++] = 0;
        }
        sShadow[3] = number->rgba[3];
        x = number->x;
        for (j = count - 1; j >= 0; j--) {
            OVERLAY_DISP = ModHud_Digit(OVERLAY_DISP, digit[j], x + 1, number->y + 1, sShadow);
            OVERLAY_DISP = ModHud_Digit(OVERLAY_DISP, digit[j], x, number->y, number->rgba);
            x += MODHUD_DIGIT_WIDTH;
        }
    }

    CLOSE_DISPS(play->state.gfxCtx);
    sNumNumbers = 0;
}

/**
 * Whether the hints `from` to `to` (a block), moved `dy`, overlap any of the hints before `from` or a meter placed this
 * frame (ModHud_Meters)
 */
static s32 ModHud_Overlaps(s32 from, s32 to, s32 dy, s32* above) {
    ModHudRect* meter;
    s32 hit = false;
    s32 i;
    s32 j;
    s32 y;

    for (i = from; i < to; i++) {
        y = sHints[i].y + dy;
        for (j = 0; j < from; j++) {
            if ((ABS_ALT(sHints[i].x - sHints[j].x) < MODHUD_HINT_WIDTH) &&
                (ABS_ALT(y - sHints[j].y) < MODHUD_HINT_HEIGHT)) {
                // The highest of what it's on: it goes above that
                if (!hit || (sHints[j].y < *above)) {
                    *above = sHints[j].y;
                }
                hit = true;
            }
        }
        // The meters as the hints (their count read each time round, as `above` could be it: so the loop isn't
        // unrolled, which IDO does to a loop whose count it knows, at twice the bytes)
        for (j = 0; j < sMeters.count; j++) {
            meter = &sMeters.placed[j];
            if ((sHints[i].x < meter->x + meter->w) && (meter->x < sHints[i].x + MODHUD_HINT_WIDTH) &&
                (y < meter->y + meter->h) && (meter->y < y + MODHUD_HINT_HEIGHT)) {
                if (!hit || (meter->y < *above)) {
                    *above = meter->y;
                }
                hit = true;
            }
        }
    }
    return hit;
}

void ModHud_Draw(PlayState* play) {
    s32 from;
    s32 to;
    s32 i;
    s32 dy;
    s32 above;
    s32 tries;
    s32 lut;

    // The icons and the numbers first (a counter's icon, then its count): the hints' setup is their own
    ModHud_DrawIcons(play);
    ModHud_DrawNumbers(play);
    if ((sNumHints == 0) || (sHintFrame != play->state.frames)) {
        sNumHints = 0;
        return;
    }
    // Each block where it asked to be, or up above what it would overlap (placed in the order asked for): the hints
    // before it and this frame's meters (a frame's that drew no hints are gone)
    if (sMeters.frame != sHintFrame) {
        sMeters.count = 0;
    }
    for (from = 0; from < sNumHints; from = to) {
        for (to = from + 1; (to < sNumHints) && (sHints[to].owner == sHints[from].owner); to++) {}
        dy = 0;
        for (tries = 0; (tries < MODHUD_HINTS_MAX) && ModHud_Overlaps(from, to, dy, &above); tries++) {
            // Its lowest hint just above the highest it's on
            dy = above - HINT_GAP - MODHUD_HINT_HEIGHT - sHints[to - 1].y;
        }
        // Never off the top of the screen
        if (sHints[from].y + dy < 0) {
            dy = -sHints[from].y;
        }
        for (i = from; i < to; i++) {
            sHints[i].y += dy;
        }
    }

    OPEN_DISPS(play->state.gfxCtx);

    OVERLAY_DISP = Gfx_SetupDL52_NoCD(OVERLAY_DISP);
    lut = false;
    for (i = 0; i < sNumHints; i++) {
        ModHudHint* hint = &sHints[i];

        gDPSetPrimColor(OVERLAY_DISP++, 0, 0, hint->rgba[0], hint->rgba[1], hint->rgba[2], hint->rgba[3]);
        if (hint->band) {
            // A cached one: its palette (IA16, each colour an IA8 value as the RDP widens it) and its band of rows
            // (CI4), drawn where they are in the strip (the rows round it are empty), so it looks as the IA8 strip does
            if (!lut) {
                gDPPipeSync(OVERLAY_DISP++);
                gDPSetTextureLUT(OVERLAY_DISP++, G_TT_IA16);
                lut = true;
            }
            gDPLoadTLUT_pal16(OVERLAY_DISP++, 0, hint->tex);
            gDPLoadTextureBlock_4b(OVERLAY_DISP++, (u8*)hint->tex + HINT_TLUT_SIZE, G_IM_FMT_CI, MODHUD_HINT_WIDTH,
                                   MODHUD_HINT_BAND_ROWS, 0, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMIRROR | G_TX_CLAMP,
                                   G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD, G_TX_NOLOD);
            gSPTextureRectangle(OVERLAY_DISP++, hint->x << 2, (hint->y + MODHUD_HINT_BAND_TOP) << 2,
                                (hint->x + MODHUD_HINT_WIDTH) << 2,
                                (hint->y + MODHUD_HINT_BAND_TOP + MODHUD_HINT_BAND_ROWS) << 2, G_TX_RENDERTILE, 0, 0,
                                1 << 10, 1 << 10);
        } else {
            if (lut) {
                gDPPipeSync(OVERLAY_DISP++);
                gDPSetTextureLUT(OVERLAY_DISP++, G_TT_NONE);
                lut = false;
            }
            gDPLoadTextureBlock(OVERLAY_DISP++, hint->tex, G_IM_FMT_IA, G_IM_SIZ_8b, MODHUD_HINT_WIDTH,
                                MODHUD_HINT_HEIGHT, 0, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMIRROR | G_TX_CLAMP,
                                G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD, G_TX_NOLOD);
            gSPTextureRectangle(OVERLAY_DISP++, hint->x << 2, hint->y << 2, (hint->x + MODHUD_HINT_WIDTH) << 2,
                                (hint->y + MODHUD_HINT_HEIGHT) << 2, G_TX_RENDERTILE, 0, 0, 1 << 10, 1 << 10);
        }
    }
    // The interface's drawing after it wants no palette
    if (lut) {
        gDPPipeSync(OVERLAY_DISP++);
        gDPSetTextureLUT(OVERLAY_DISP++, G_TT_NONE);
    }

    CLOSE_DISPS(play->state.gfxCtx);
    sNumHints = 0;
}
