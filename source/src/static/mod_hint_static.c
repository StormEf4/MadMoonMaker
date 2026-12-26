/*
 * File: mod_hint_static.c
 * Description: Mod - the HUD's control hints, a ROM file of their own (mod_hint_static, spec/mod_static.inc)
 *
 * Not in RAM: a hint is shown while its feature is (the companion out, the colossus's C-Up held, a vehicle driven...),
 * so it's never held in an overlay or the code segment for good. The HUD (z_mod_hud.c: ModHud_Hint) reads one from the
 * ROM into a slot of its cache the first frame it's asked for, and draws it from there while it's still asked for; a
 * feature only takes a hint's address. The hints are generated (their generators' --hud files, and
 * tools/gen_item_textures.py's section for an item's, on texkit's rom_textures()): global under MOD_HINT_STATIC,
 * declared extern beside their sizes otherwise. The band of rows the HUD reads is mod_hud.h's (each file checks
 * texkit's is the same).
 */

#include "ultra64.h"
#include "mod_hud.h"

#define MOD_HINT_STATIC
#include "code/mod_item_textures.inc.c"
