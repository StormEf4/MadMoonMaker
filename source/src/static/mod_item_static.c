/*
 * File: mod_item_static.c
 * Description: Mod - the pouch items' icons (32x32 RGBA32) and pause menu names (128x16 IA4), and the item pool's
 * record, a ROM file of their own (mod_item_static, spec/mod_static.inc)
 *
 * Not in RAM: the item registry (z_mod_item.c) reads one at a time from the ROM into wherever it's drawn from, as the
 * game does its own icons and names from its archives, so each item costs ROM, not RAM. The textures are generated
 * (tools/gen_item_textures.py writes them into mod_item_textures.inc.c, in its MOD_ITEM_TEXTURES section); the
 * registry only takes their addresses, for where each is in this file.
 */

#include "ultra64.h"
#include "mod_item.h"

// The item pool's record (mod_item.h, ModPoolRecord; its lines src/mod_pool.def): what the patcher (tools/fillkit.py)
// finds by its magic in the ROM's uncompressed files, lists by name and writes the out-of-pool mask of; the item
// registry reads the mask from here (ModItem_InPool). Every entry in as the build makes it
const ModPoolRecord gModPool = {
    { 'W', 'T', 'F', '-', 'P', 'O', 'O', 'L' }, MOD_POOL_VERSION, MOD_POOL_COUNT, sizeof(ModPoolEntry), 0, 0,
    { 0, 0, 0 },
    {
#define MOD_POOL(name, first, second) { { first, second, ITEM_NONE, ITEM_NONE }, name },
#include "mod_pool.def"
#undef MOD_POOL
    },
};

#define MOD_ITEM_TEXTURES
#include "../code/mod_item_textures.inc.c"
