/*
 * File: z_mod_save.c
 * Description: Mod: the mod's save area (mod_save.h): bringing an older file up to date, once, as it's read in
 *
 * Each change of what the mod keeps in a file is a version (MOD_SAVE_VERSION). A file read in (the dispatcher's
 * onSaveRead: from the file select, an owl save too, or back from its last save by a moon crash) goes through every
 * step past its own version, in order, and then has the new version: it's saved with it the next time the game saves,
 * and never goes through those steps again. A file not saved since goes through them again the next time it's read
 * in, from the same place, so each step must give the same file every time it runs on one.
 *
 * The kit starts at version 3 (the layout of SaveInfo.modSave it was split out with) and has no steps of its own: a
 * mod made on it that changes what it keeps adds its first step as version 4, here, in order.
 */

#include "global.h"
#include "mod_save.h"
#include "mod_item.h"
#include "mod_event.h"
#include "mod_flags.h"
#include "mod_blade.h"

void ModSave_OnSaveRead(void) {
    ModSave* modSave = &gSaveContext.save.saveInfo.modSave;

    // (A file from a later version of the mod keeps its own)
    if (modSave->version < MOD_SAVE_VERSION) {
        modSave->version = MOD_SAVE_VERSION;
    }
}
