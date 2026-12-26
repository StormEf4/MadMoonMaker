/*
 * File: mod_title_static.c
 * Description: Mod - the bosses' and items' title cards, a ROM file of their own (mod_title_static,
 * spec/mod_static.inc)
 *
 * Not in RAM: a card is shown for a moment of its boss's or item's story, so it's never held in its actor's overlay for
 * its whole life. The boss kit (z_mod_boss_show.c: ModBoss_ShowTitleEx, a bar's name) reads one from the ROM into its
 * own copy when it's shown; an actor only takes a card's address. The cards are generated (tools/gen_title_cards.py
 * writes the second boss's and the katana's, and the rest are their generators' --hud files and gen_third_title.py's,
 * gen_moon_title.py's, gen_bellwether_title.py's, gen_ossuary_title.py's, gen_frost_warden_title.py's,
 * gen_mire_title.py's, gen_hollow_eye_title.py's, gen_march.py's and gen_seal_title.py's, on texkit's
 * rom_textures()): global under MOD_TITLE_STATIC, declared extern beside their sizes otherwise. And the HUD clock's
 * changed day mark (gen_blessed_clock.py's), which the world state reads into the interface's day buffer.
 */

#include "ultra64.h"

#define MOD_TITLE_STATIC
