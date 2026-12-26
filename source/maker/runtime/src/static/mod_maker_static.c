/*
 * Mod: the Zelda maker runtime's table (src/mod_maker.h), uncompressed so makerkit finds it by its magic in the ROM:
 * which build of the runtime this is (MOD_MAKER_RUNTIME_ID, maker/runtime.json's `id`) and where the pool's file is
 * (its VROM, put in by the link).
 */
#include "global.h"
#include "mod_maker.h"
#include "mod_maker_id.h"

DECLARE_ROM_SEGMENT(mod_maker_pool)

typedef struct ModMakerRomTable {
    /* 0x00 */ char magic[8]; // "MKRUNTIM"
    /* 0x08 */ u32 format;    // MOD_MAKER_FORMAT
    /* 0x0C */ u32 runtime;   // MOD_MAKER_RUNTIME_ID
    /* 0x10 */ u32 poolVrom;  // The pool file's VROM
    /* 0x14 */ u32 pad[3];
} ModMakerRomTable; // size = 0x20

ModMakerRomTable gModMakerRomTable = {
    { 'M', 'K', 'R', 'U', 'N', 'T', 'I', 'M' },
    MOD_MAKER_FORMAT,
    MOD_MAKER_RUNTIME_ID,
    SEGMENT_ROM_START(mod_maker_pool),
    { 0, 0, 0 },
};
