/*
 * File: z_mod_flags.c
 * Description: Mod: the save-flag registry's moon-crash keep list (see mod_flags.h, written by tools/mod_flags.py),
 * and the checks that the mod's save area (mod_save.h) left the save's layout as it was
 *
 * A moon crash reloads the file from its last save, which may be from before some of the mod's keep+crash bits were
 * set (the prologue seen, say): they're copied out before the reload and put back after it.
 */

#include "global.h"
#include "mod_flags.h"

typedef struct ModFlagsCell {
    u8 byte; // A week event byte
    u8 mask; // Its keep+crash bits
} ModFlagsCell;

// The mod's save area (mod_save.h) is exactly where SaveInfo's unk_DF4 was, the same size, so nothing in the save
// moved: a file from before reads the same
typedef char ModSaveAtDF4[(offsetof(SaveInfo, modSave) == 0xDF4) ? 1 : -1];
typedef char ModSaveSize[(sizeof(ModSave) == 0x54) ? 1 : -1];
typedef char ModSaveNextAtE48[(offsetof(SaveInfo, dekuPlaygroundHighScores) == 0xE48) ? 1 : -1];
typedef char ModSaveSaveSize[(sizeof(Save) == 0x100C) ? 1 : -1];

static const ModFlagsCell sCrashKeep[] = MOD_FLAGS_CRASH_KEEP;

// Their values in the save that was played, kept over the reload
static u8 sCrashKept[ARRAY_COUNT(sCrashKeep)];

void ModFlags_OnMoonCrashBefore(void) {
    s32 i;

    for (i = 0; i < ARRAY_COUNT(sCrashKeep); i++) {
        sCrashKept[i] = gSaveContext.save.saveInfo.weekEventReg[sCrashKeep[i].byte] & sCrashKeep[i].mask;
    }
}

void ModFlags_OnMoonCrashAfter(void) {
    s32 i;

    for (i = 0; i < ARRAY_COUNT(sCrashKeep); i++) {
        gSaveContext.save.saveInfo.weekEventReg[sCrashKeep[i].byte] |= sCrashKept[i];
    }
}
