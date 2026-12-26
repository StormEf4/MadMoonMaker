/*
 * Mod: the Zelda maker's pool (src/mod_maker.h), the last file of the ROM layout: 16 bytes of zeros in the runtime (no
 * project). makerkit puts a project's pool past the ROM's end and points this file's row of the file table at it.
 */
#include "ultra64.h"

u64 gModMakerPool[2] = { 0 };
