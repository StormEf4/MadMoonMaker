/*
 * File: mod_quest_static.c
 * Description: Mod - the quest log's notice on the HUD (128x16 IA8, a hint), a ROM file of its own (mod_quest_static,
 * spec/mod_static.inc)
 *
 * Not in RAM: the quest log (z_mod_quest.c) reads it from the ROM into the actors' heap when a quest moves on, and lets
 * it go once the notice is gone, so it costs no RAM the rest of the time. The texture is generated
 * (tools/gen_quest_textures.py writes it into mod_quest_notice.inc.c); the quest log only takes its address, for where
 * it is in this file.
 */

#include "ultra64.h"

#include "mod_quest_notice.inc.c"
