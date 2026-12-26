/*
 * File: mod_pause_slots.inc.c
 * Description: Mod - the pause menu's own code for the pouch and the blade slot, the overlay kit of ovl_kaleido_scope
 *
 * What only the pause menu asks of the item registry (mod_item.h) and the blade registry (mod_blade.h): the pouch's
 * slot (how many items Link has, the one it shows, turning it, whether the cursor is on it) and the blade slot
 * (whether it's shown, flat or refused, its icon, its cursorItem, choosing the next blade, its name). Included by the
 * patch in both files of the pause menu's overlay that ask them (z_kaleido_item.c and z_kaleido_scope_NES.c, after
 * mod_item.h and mod_blade.h): its functions static, so they cost the code segment nothing and are paid in the kaleido
 * area, which is as large as the larger of the pause menu's overlay and Player's (z_kaleido_manager.c), so the pause
 * menu's code is free while its overlay stays the smaller (tools/mod_memory.py --check). UNUSED: a file that doesn't
 * call one keeps an 8-byte stub of it (IDO's).
 *
 * The state stays the registries': the line the pouch shows and whether the cursor is on it are gModPause (the item
 * registry's: a give shows the item first, and a pause opened later keeps what the last one showed), the lines and what
 * Link owns are read through the registries' queries (ModItem_Owned, ModBlade_Line, _Owned, _Chosen, _Effective,
 * _Choose, _Flat; ModItem_IconTex and ModItem_StaticRom for the textures in the ROM file mod_item_static).
 */

#ifndef MOD_PAUSE_SLOTS_INC_C
#define MOD_PAUSE_SLOTS_INC_C

#include "global.h"
#include "mod_item.h"
#include "mod_blade.h"

// The mod's items, in the registry's order: each id is MOD_ITEM_ID_FIRST plus its line's place (mod_item.h)
#define MOD_PAUSE_ITEMS (MOD_ITEM_ID_LIST_END - MOD_ITEM_ID_FIRST)

// How many of the mod's items Link has
static UNUSED s32 ModItem_PouchCount(void) {
    s32 count = 0;
    s32 i;

    for (i = 0; i < MOD_PAUSE_ITEMS; i++) {
        if (ModItem_Owned(MOD_ITEM_ID_FIRST + i)) {
            count++;
        }
    }
    return count;
}

// The one the pouch's slot shows (the one last shown, or the first Link has; ITEM_NONE when he has none)
static UNUSED u8 ModItem_PouchShown(void) {
    s32 i;

    // The one last shown, or the first there is
    for (i = 0; i < MOD_PAUSE_ITEMS; i++) {
        s32 k = (gModPause.pouchShown + i) % MOD_PAUSE_ITEMS;

        if (ModItem_Owned(MOD_ITEM_ID_FIRST + k)) {
            gModPause.pouchShown = k;
            return MOD_ITEM_ID_FIRST + k;
        }
    }
    return ITEM_NONE;
}

// Turns the pouch's slot to the next item Link has, in the registry's order
static UNUSED void ModItem_PouchShowNext(void) {
    s32 i;

    for (i = 1; i <= MOD_PAUSE_ITEMS; i++) {
        s32 k = (gModPause.pouchShown + i) % MOD_PAUSE_ITEMS;

        if (ModItem_Owned(MOD_ITEM_ID_FIRST + k)) {
            gModPause.pouchShown = k;
            return;
        }
    }
}

// Whether the pause menu's cursor is on the pouch's slot, and putting it there or taking it off
static UNUSED s32 ModItem_PouchCursorIn(void) {
    return gModPause.pouchCursorIn;
}

static UNUSED void ModItem_PouchSetCursorIn(s32 in) {
    gModPause.pouchCursorIn = in;
}

// The slot's A: the next blade offered chosen, round to the first (one the fight refuses skipped), the B icon reloaded
// (ModBlade_Choose); MOD_BLADE_NONE when none is but the one chosen
static UNUSED s32 ModBlade_ChooseNext(PlayState* play) {
    s32 chosen = ModBlade_Chosen();
    s32 blade;
    s32 i;

    for (i = 1; i < MOD_BLADE_COUNT; i++) {
        blade = (chosen + i) % MOD_BLADE_COUNT;
        if (ModBlade_Choose(play, blade)) {
            return blade;
        }
    }
    return MOD_BLADE_NONE;
}

// The pause menu's name (Kaleido_LoadItemNameStatic): a MOD_BLADE_PAUSE_ID's, read from the ROM into `dest`
// (MOD_ITEM_NAME_TEX_SIZE); false otherwise (the game loads its own)
static UNUSED s32 ModBlade_LoadName(u32 namedItem, void* dest) {
    const ModBlade* line;

    if (!MOD_BLADE_IS_PAUSE_ID(namedItem)) {
        return false;
    }
    line = ModBlade_Line(namedItem - MOD_BLADE_PAUSE_ID(0));
    if (line->name == NULL) {
        return false;
    }
    DmaMgr_RequestSync(dest, ModItem_StaticRom(line->name), MOD_ITEM_NAME_TEX_SIZE);
    return true;
}

// Whether the blade slot is shown: an offered blade owned besides his own
static UNUSED s32 ModBlade_SlotShown(void) {
    s32 blade;

    for (blade = MOD_BLADE_OWN + 1; blade < MOD_BLADE_COUNT; blade++) {
        if ((ModBlade_Line(blade)->flags & MOD_BLADE_CHOOSE) && ModBlade_Owned(blade)) {
            return true;
        }
    }
    return false;
}

// Whether the chosen one is flat (its icon drawn squashed)
static UNUSED s32 ModBlade_SlotFlat(void) {
    return ModBlade_Flat(ModBlade_Chosen());
}

// Whether the fight refuses the chosen one (its icon and name grey: B swings his own)
static UNUSED s32 ModBlade_SlotRefused(void) {
    return ModBlade_Effective() != ModBlade_Chosen();
}

// The slot's icon this frame: a mod blade's own (ModItem_IconTex: NULL, none this frame, when both icons are being
// drawn from), any other's in the game's icon archive
static UNUSED TexturePtr ModBlade_SlotIcon(GraphicsContext* gfxCtx) {
    s32 blade = ModBlade_Chosen();
    const ModBlade* line = ModBlade_Line(blade);

    if (line->icon != NULL) {
        return ModItem_IconTex(gfxCtx, MOD_BLADE_PAUSE_ID(blade), line->icon);
    }
    return gItemIcons[ModBlade_SlotItem(blade)];
}

// The slot's cursorItem: the game's item, or a MOD_BLADE_PAUSE_ID
static UNUSED u16 ModBlade_SlotCursorItem(void) {
    s32 blade = ModBlade_Chosen();

    return (ModBlade_Line(blade)->icon != NULL) ? MOD_BLADE_PAUSE_ID(blade) : ModBlade_SlotItem(blade);
}

#endif
