#ifndef MOD_SAVE_H
#define MOD_SAVE_H

#include "ultra64.h"

/**
 * Mod: the mod's own area of the save, SaveInfo.modSave (gSaveContext.save.saveInfo.modSave). include/z64save.h
 * includes this file (through the patch) for it.
 *
 * It's where SaveInfo's unk_DF4 was: 0x54 bytes the game never reads or writes. Every file has it, and it's saved and
 * loaded with the rest of the file, by a normal save and by an owl save alike (both write the whole Save). Every
 * file, the game's own included, has zeros there: a new file is zeroed (Sram_ResetSave) and nothing ever wrote it.
 * The Song of Time doesn't touch it, and a moon crash reloads it from the last save like everything else.
 *
 * Saved state the mod adds from now on goes here, not in the week event bytes (only a few spare bits are left there,
 * see mod_flags.h): a new field takes bytes from `unused`, at the end, so nothing before it moves. Zero must mean
 * "not yet" (that's what every older file has), and anything that should go with the Song of Time is cleared by its
 * module's onCycleReset. The size must stay 0x54: everything after it in the save would move.
 *
 * `version` is for migrations: the version of what the mod keeps in the file that this file has been brought up to.
 * A change of it, such as moving a week event flag in here, is a migration: it raises MOD_SAVE_VERSION and adds a step
 * to ModSave_OnSaveRead (z_mod_save.c), which runs every step past a file's version, in order, as the file is read in
 * (the dispatcher's onSaveRead: before the game reads any of it), then sets its version. Versions 0 to 3 are the
 * history of the mod the kit was split out of: the kit starts at 3, the layout below, with no steps of its own, and a
 * mod's first migration is version 4 (z_mod_save.c). Fields added with no version of their own, because every file
 * has zeros there and zero is their "not yet": the place flags, the quest log's steps and the minigames' best scores
 * (the area's last 16 bytes).
 */

#define MOD_SAVE_VERSION 3

// The first place flag that lasts the cycle (a whole byte of placeFlags): the save-flag registry gives a cycle row a
// bit from here, a kept one a bit below
#define MOD_PLACE_FLAGS_CYCLE_FIRST 64

// The dispatcher's onSaveRead: an older file brought up to date
void ModSave_OnSaveRead(void);

typedef struct ModSave {
    /* 0x00 */ u8 version; // The layout this file has been brought up to (MOD_SAVE_VERSION); 0 before versions began
    // The boss kit's ModBossSave (mod_boss_spawn.h), a byte for each of its lines (MODBOSS_SAVE_MAX): a boss's stage
    // kept for the cycle, its CYCLE flags (both cleared by the Song of Time) and its FOREVER flags
    /* 0x01 */ u8 bossStage[8];
    /* 0x09 */ u8 bossCycle[8];
    /* 0x11 */ u8 bossForever[8];
    // The place flags (128 bits), named by the save-flag registry (tools/mod_flags.py, mod_flags.h: MOD_PLACE_FLAG_*),
    // read and set as a ModFlag of kind MOD_FLAG_SAVED (mod_event.h): bit n is placeFlags[n >> 3]'s bit (n & 7). Bits
    // 0-63 are kept, 64-127 last the cycle (MOD_PLACE_FLAGS_CYCLE_FIRST: the Song of Time clears their bytes, from the
    // boss kit's onCycleReset). Zero is "not yet" in every older file, so they needed no migration
    /* 0x19 */ u8 placeFlags[16];
    // The blade registry's (mod_blade.h, src/mod_blades.def), kept through the Song of Time: the blade chosen (its line,
    // 0 his own sword); the blades owned (a bit each by line, the MOD_BLADE_OWNED_BIT lines'); the blades stomped flat
    // and not yet mended (a bit each by line); and which of his own swords was stomped (its EQUIP_VALUE_SWORD_*: his own
    // sword's flat bit is that sword's, cleared once another is equipped)
    /* 0x29 */ u8 blade;
    /* 0x2A */ u16 bladeOwned;
    /* 0x2C */ u16 bladeFlat;
    /* 0x2E */ u8 bladeFlatSword;
    // Two bytes no part of the kit keeps (the mod the kit was split out of kept its own state here): zero in every
    // file the kit writes, so a mod may take them for fields of its own (zero meaning "not yet")
    /* 0x2F */ u8 spare2F;
    /* 0x30 */ u8 spare30;
    // The pouch flags past the week event bytes: a bit each, named by the save-flag registry (tools/mod_flags.py's
    // POUCHES, mod_flags.h's MOD_POUCH_FLAG_*: an item line's `owned`), kept through the Song of Time as the week event
    // pouch flags are. Zero is "not owned" in every older file
    /* 0x31 */ u8 pouchFlags[2];
    // The boss kit's lines past the first eight (ModBossSave, mod_boss_spawn.h: from MODBOSS_SAVE_FIRST on), as
    // bossStage, bossCycle and bossForever above: taken from the start of unused, zero ("not yet") in every older file
    /* 0x33 */ u8 bossStageMore[5];
    /* 0x38 */ u8 bossCycleMore[5];
    /* 0x3D */ u8 bossForeverMore[5];
    /* 0x42 */ u8 unused[0x2];
    // At the end of the area (taken from the end of unused, so a field taken from its start never moves them): the
    // quest log's steps (mod_quest.h, src/mod_quests.def), a nibble each, quest n's in questSteps[n >> 1] (the low
    // nibble for an even n, the high one for an odd n): 0 not begun, 1-14 its step, 15 done. A cycle quest's are
    // cleared by the Song of Time (the quest log's onCycleReset). Zero is "not begun" in every older file
    /* 0x44 */ u8 questSteps[8];
    // The minigames' best scores (mod_game.h, src/mod_games.def), one each in its line's order: 0 is none yet, as in
    // every older file
    /* 0x4C */ u16 gameBest[4];
} ModSave; // size = 0x54

#endif
