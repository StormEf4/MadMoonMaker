#ifndef MOD_FONT_SLOTS_H
#define MOD_FONT_SLOTS_H

/*
 * Places kept at the end of the game's soundfont and sample bank tables for fonts whose files aren't the build's own:
 * empty rows (no size), which the code that has the files fills in once the audio has started (an entry's ROM address,
 * size and counts, then AudioLoad_InitSoundFont). None in the kit; the Zelda maker's runtime keeps some for a project's
 * songs (maker/runtime/parts/music.py writes this file anew there). The game's status arrays have 0x30 fonts in all.
 */

#define MOD_FONT_SLOTS 0
#define MOD_FONT_SLOT_LINES
#define MOD_BANK_SLOTS 0
#define MOD_BANK_SLOT_LINES

#endif
