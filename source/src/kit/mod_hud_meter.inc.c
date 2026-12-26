/*
 * File: mod_hud_meter.inc.c
 * Description: Mod - the overlay kit that draws a meter on the HUD (ModHudMeter, mod_hud.h)
 *
 * A meter in one of the HUD's two styles: a row of icons under Link's hearts and magic meter (MODHUD_METER_ICONS: the
 * fire power's fire hearts), or a bar with a target zone and a marker (MODHUD_METER_BAR: the pickpocketing's timing).
 * The code segment only keeps where it went (ModHud_Meters, z_mod_hud.c), so the hints and later meters stack clear of
 * it; the placing and the drawing are static functions compiled into whoever includes this file
 * (`#include "kit/mod_hud_meter.inc.c"`, after its own header): an actor's overlay, or a module of the code segment's that draws one from its drawHud row
 * (its bytes then in the code segment, as its own drawing was). The code segment has no room to spare (every byte of
 * it is a byte less for the actors' heap in every scene: docs/how-it-works.md, "Memory"). UNUSED: a file that includes
 * it and doesn't call it gets no warning for it.
 *
 * A code-segment module that draws only a row of icons defines MODHUD_METER_ICONS_ONLY before including it: the bar's
 * placing and drawing are left out (its bytes would be every scene's for nothing).
 *
 * Only drawing: from Draw or a drawHud row, every frame it shows, never from Update (a frozen actor doesn't update, so
 * its meter would vanish while a time stop has time stopped). It writes nothing but where the meter went.
 */

#include "mod_hud.h"

/**
 * `want` placed among this frame's meters: moved off any placed before it (`down`: below it, else above it; only ever
 * further the one way, so it ends, each move looked at again from the first) and added to them. False, placing
 * nothing, when MODHUD_METERS_MAX are placed this frame already
 */
static UNUSED s32 ModHudMeter_Place(PlayState* play, ModHudRect* want, s32 down) {
    ModHudMeters* meters = ModHud_Meters(play);
    ModHudRect* other;
    s32 i;

    if (meters->count >= MODHUD_METERS_MAX) {
        return false;
    }
    for (i = 0; i < meters->count; i++) {
        other = &meters->placed[i];
        if ((want->x < other->x + other->w) && (other->x < want->x + want->w) && (want->y < other->y + other->h) &&
            (other->y < want->y + want->h)) {
            want->y = down ? (other->y + other->h + MODHUD_METER_GAP) : (other->y - MODHUD_METER_GAP - want->h);
            i = -1;
        }
    }
    meters->placed[meters->count++] = *want;
    return true;
}

/**
 * `meter` placed for this frame (its x, y, w and h written back: mod_hud.h) and drawn there, on the overlay display
 * list as the interface draws. Nothing drawn when it couldn't be placed (MODHUD_METERS_MAX this frame already), nor an
 * icon row while the hearts are faded out. False then
 */
static UNUSED s32 ModHudMeter_Draw(PlayState* play, ModHudMeter* meter) {
    s16 alpha = play->interfaceCtx.healthAlpha;
    s32 twoRows = gSaveContext.save.saveInfo.playerData.healthCapacity > 0xA0;
    ModHudRect covers;
    s32 above; // How far what it covers starts above it (a bar's marker)
    s32 x;
    s32 y;
    s32 i;
    u8* c;

#ifndef MODHUD_METER_ICONS_ONLY
    if (meter->style == MODHUD_METER_ICONS) {
#else
    {
#endif
        // Under the hearts (a row of them 10 high round 26, a second round 36) and the magic meter (16 high, at 34
        // under one row of hearts and 42 under two, as Magic_DrawMeter has it), then under the meters before it
        meter->x = MODHUD_ICONS_LEFT;
        meter->w = meter->count * meter->size;
        meter->h = meter->size;
        if (gSaveContext.save.saveInfo.playerData.magicLevel != 0) {
            meter->y = (twoRows ? 42 : 34) + 16 + MODHUD_METER_GAP;
        } else {
            meter->y = (twoRows ? 42 : 32) + MODHUD_METER_GAP;
        }
        covers.x = meter->x;
        covers.w = meter->w;
        covers.h = meter->h;
        above = 0;
    }
#ifndef MODHUD_METER_ICONS_ONLY
    else {
        // What it covers: its frame round it, and the marker above and below it
        covers.x = meter->x - 2;
        covers.w = meter->w + 4;
        covers.h = meter->h + 8;
        above = 4;
    }
#endif
    covers.owner = meter->owner;
    covers.y = meter->y - above;
    if (!ModHudMeter_Place(play, &covers, meter->style == MODHUD_METER_ICONS)) {
        return false;
    }
    // (Only ever moved up or down)
    meter->y = covers.y + above;
    x = meter->x;
    y = meter->y;
    if ((meter->style == MODHUD_METER_ICONS) && (alpha <= 0)) {
        // Placed, but faded out with the hearts
        return false;
    }

    OPEN_DISPS(play->state.gfxCtx);

#ifndef MODHUD_METER_ICONS_ONLY
    if (meter->style == MODHUD_METER_ICONS) {
#else
    {
#endif
        OVERLAY_DISP = Gfx_SetupDL52_NoCD(OVERLAY_DISP);
        gDPSetCombineMode(OVERLAY_DISP++, G_CC_MODULATEIA_PRIM, G_CC_MODULATEIA_PRIM);
        gDPLoadTextureBlock(OVERLAY_DISP++, meter->tex, G_IM_FMT_RGBA, G_IM_SIZ_32b, meter->texSize, meter->texSize, 0,
                            G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK,
                            G_TX_NOLOD, G_TX_NOLOD);
        for (i = 0; (i < meter->count) && (i < MODHUD_METER_COLOURS); i++) {
            c = meter->rgba[i];
            // Its own alpha, times the hearts'
            gDPSetPrimColor(OVERLAY_DISP++, 0, 0, c[0], c[1], c[2], (c[3] * alpha) / 255);
            gSPTextureRectangle(OVERLAY_DISP++, x << 2, y << 2, (x + meter->size) << 2, (y + meter->size) << 2,
                                G_TX_RENDERTILE, 0, 0, (meter->texSize << 10) / meter->size,
                                (meter->texSize << 10) / meter->size);
            x += meter->size;
        }
    }
#ifndef MODHUD_METER_ICONS_ONLY
    else {
        Gfx_SetupDL39_Overlay(play->state.gfxCtx);
        gDPSetCombineMode(OVERLAY_DISP++, G_CC_PRIMITIVE, G_CC_PRIMITIVE);
        gDPSetRenderMode(OVERLAY_DISP++, G_RM_XLU_SURF, G_RM_XLU_SURF2);
        // Its frame, its body, the zone, then the marker standing out above and below it
        for (i = 0; i < 4; i++) {
            c = meter->rgba[i];
            gDPPipeSync(OVERLAY_DISP++);
            gDPSetPrimColor(OVERLAY_DISP++, 0, 0, c[0], c[1], c[2], c[3]);
            if (i == 0) {
                gDPFillRectangle(OVERLAY_DISP++, x - 2, y - 2, x + meter->w + 2, y + meter->h + 2);
            } else if (i == 1) {
                gDPFillRectangle(OVERLAY_DISP++, x, y, x + meter->w, y + meter->h);
            } else if (i == 2) {
                gDPFillRectangle(OVERLAY_DISP++, x + meter->zoneFrom, y, x + meter->zoneTo + 1, y + meter->h);
            } else {
                gDPFillRectangle(OVERLAY_DISP++, x + meter->marker - 1, y - 4, x + meter->marker + 2, y + meter->h + 4);
            }
        }
    }
#endif

    CLOSE_DISPS(play->state.gfxCtx);
    return true;
}
