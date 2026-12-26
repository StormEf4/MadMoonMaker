#ifndef MOD_HUD_H
#define MOD_HUD_H

#include "ultra64.h"

struct PlayState;

/**
 * Mod: the HUD's hints, stacked (z_mod_hud.c). A feature's control hints (the companion's, telekinesis's, the fire
 * power's...) are strips of the pixel font (tools/texkit.py's hint(): IA8, 128 by 16), each wanting a place on the
 * screen. Asked for here every frame they show, they're drawn with the interface where they asked to be, except that a
 * block of hints that would overlap one placed before it this frame goes up above it instead: two features' hints never
 * draw over each other.
 *
 * Ask from Draw (an actor's) or a module's drawHud row, never from Update: a frozen actor doesn't update (a time stop,
 * telekinesis), so its hints would vanish while it's frozen. The hints asked for in a frame are drawn that frame only
 * (from the interface's drawing, after every actor's).
 *
 * A feature's hints are in the ROM only, never in its overlay or the code segment: the hints' ROM file
 * (src/static/mod_hint_static.c, written by their generators on texkit's rom_textures()), the feature passing a hint's
 * address there. The HUD reads it from the ROM into a slot of its cache the first frame it's asked for (only its band
 * of rows, MODHUD_HINT_BAND_TOP on: the rest is empty, texkit's check_rom_hint; CI4 after a palette of IA16 colours,
 * each an IA8 value of the strip as the RDP widens it, so it's drawn just as the IA8 strip is) and draws it from
 * there, so it costs no RAM of the feature's; it keeps its slot while it's asked for each frame. A hint anywhere else
 * (in RAM: the quest log's notice, read into the actors' heap, a whole IA8 strip) is drawn where it is, so it has to
 * stay there until the frame's drawn.
 */

#define MODHUD_HINT_WIDTH 128
#define MODHUD_HINT_HEIGHT 16
#define MODHUD_HINTS_MAX 12
// The rows of a hint in the ROM that the HUD reads and draws (texkit's HINT_BAND_TOP and HINT_BAND_ROWS: each hint
// file checks they're the same). Its first and last are empty too, so it looks just as the whole strip would
#define MODHUD_HINT_BAND_TOP 2
#define MODHUD_HINT_BAND_ROWS 12
// A hint in the ROM: its palette (MODHUD_HINT_COLOURS IA16 colours), then its band of rows, CI4 (texkit's
// HINT_COLOURS and HINT_ROM_SIZE, which each hint file checks too)
#define MODHUD_HINT_COLOURS 16
#define MODHUD_HINT_ROM_SIZE (MODHUD_HINT_COLOURS * 2 + MODHUD_HINT_WIDTH * MODHUD_HINT_BAND_ROWS / 2)
// The cache's slots (MODHUD_HINT_ROM_SIZE each): the most hints in the ROM that can show at once, the companion's three
// beside the colossus's five. Telekinesis refuses a vehicle and a disguise (the gun's), and the fire power's fire shows
// its hints only while it could be used (in his own form, out of a vehicle and a disguise); telekinesis keeps L from
// the fire, whose hints go out at once as telekinesis's come in; the colossus and the truck refuse a disguise, so the
// gun's one goes only with the flyer's two. A slot is given to another hint only once it's been asked for in neither
// this frame nor the last (the RDP can still be drawing the last frame from it). A block (one owner's hints, below)
// with a hint that finds no slot free, or no room in the stack (MODHUD_HINTS_MAX), shows none of its hints that frame:
// it shows whole, a frame or two late, never in part
#define MODHUD_HINT_SLOTS 8

// A hint this frame: `tex` (a hint's address in the hints' ROM file, or one in RAM: IA8, MODHUD_HINT_WIDTH by
// MODHUD_HINT_HEIGHT) at `x`, `y`, in `r` `g` `b` `a`. The hints asked for one after another with the same `owner`
// (any pointer of the feature's: its actor, or a static of its module) are one block, kept together where it goes
void ModHud_Hint(struct PlayState* play, void* owner, void* tex, s16 x, s16 y, u8 r, u8 g, u8 b, u8 a);

// A number this frame: `value` (0 to 999999, at least `digits` digits, 0s in front) in the game's own counter digits
// (the interface's textures, 8 by 16 each, a shadow under them, as the game draws its rupees and keys), its top left
// at `x`, `y`, in `r` `g` `b` `a`. Asked for like a hint, every frame it shows, from Draw or a drawHud row; drawn with
// the interface. A minigame's score (ModGame_Draw, mod_game.h) is one
#define MODHUD_NUMBERS_MAX 4
#define MODHUD_DIGIT_WIDTH 8
void ModHud_Number(struct PlayState* play, s32 value, s32 digits, s16 x, s16 y, u8 r, u8 g, u8 b, u8 a);

// One of the interface's own icons this frame, as the game draws it by its counters (its texture parameter_static's,
// at segment 2 while the interface draws, in the game's own colours for it), its top left at `x`, `y`, at alpha `a`.
// Asked for like a number, every frame it shows, from Draw or a drawHud row; drawn with the interface, before the
// numbers: a counter is an icon and a number. MODHUD_ICON_SMALL_KEY is the small key counter's (16 by 16, the game's
// at 26, 190 with its count at 42, 190), which the game shows only in its own temples: a scene of the mod's whose doors
// are locked by the game's small keys shows its count with it
#define MODHUD_ICON_SMALL_KEY 0
#define MODHUD_ICONS_MAX 4
void ModHud_Icon(struct PlayState* play, s32 icon, s16 x, s16 y, u8 a);

// What a hint or a meter covers on the screen, `w` by `h` at `x`, `y`, and whose it is
typedef struct ModHudRect {
    /* 0x00 */ void* owner;
    /* 0x04 */ s16 x;
    /* 0x06 */ s16 y;
    /* 0x08 */ s16 w;
    /* 0x0A */ s16 h;
} ModHudRect; // size = 0xC

// A meter this frame, in one of two styles, drawn by the overlay kit src/kit/mod_hud_meter.inc.c (ModHudMeter_Draw,
// every frame it shows, from Draw or a drawHud row, as a hint is asked for), which places it among this frame's meters
// (ModHud_Meters); the hints are then stacked clear of it.
// - MODHUD_METER_ICONS: a row of `count` icons (`tex`, RGBA32, `texSize` square, each drawn `size` square, each in its
//   own colour: `rgba[i]`, which can say how full it is), under Link's hearts and his magic meter (one row of hearts or
//   two, by his heart containers; the magic meter if he has one), and under any meter placed before it this frame
//   that it would be on. Each icon's alpha is its own times the hearts' (they fade together).
// - MODHUD_METER_BAR: a bar `w` by `h` at `x`, `y` (a frame round it in `rgba[0]`, its body `rgba[1]`), a target zone
//   from pixel `zoneFrom` to `zoneTo` of it in `rgba[2]`, and a marker round pixel `marker`, standing out above and
//   below it, in `rgba[3]`: where it asks to be, or up above a meter placed before it this frame that it would be on.
// Where it went is written back into `x`, `y`, `w` and `h` (an icon row's: its first icon's top left, and all of it).
// `owner` is any pointer of the feature's (its actor, or a static of its module), kept with where it went
#define MODHUD_METERS_MAX 3
#define MODHUD_METER_COLOURS 10
#define MODHUD_METER_ICONS 0
#define MODHUD_METER_BAR 1
// An icon row's left edge: under the first heart
#define MODHUD_ICONS_LEFT 25
#define MODHUD_METER_GAP 2
typedef struct ModHudMeter {
    /* 0x00 */ void* owner;
    /* 0x04 */ void* tex;    // ICONS
    /* 0x08 */ s16 x;        // BAR: where it's asked for; both: where it went
    /* 0x0A */ s16 y;
    /* 0x0C */ s16 w;        // BAR: its size; ICONS: what it came to
    /* 0x0E */ s16 h;
    /* 0x10 */ s16 zoneFrom; // BAR
    /* 0x12 */ s16 zoneTo;   // BAR
    /* 0x14 */ s16 marker;   // BAR
    /* 0x16 */ u8 style;     // MODHUD_METER_*
    /* 0x17 */ u8 count;     // ICONS: up to MODHUD_METER_COLOURS
    /* 0x18 */ u8 size;      // ICONS
    /* 0x19 */ u8 texSize;   // ICONS
    /* 0x1A */ u8 rgba[MODHUD_METER_COLOURS][4];
} ModHudMeter; // size = 0x44

// The meters placed this frame: what each covers (its frame and marker included), in the order placed
typedef struct ModHudMeters {
    /* 0x00 */ u32 frame; // The frame they were placed in (play->state.frames)
    /* 0x04 */ s32 count;
    /* 0x08 */ ModHudRect placed[MODHUD_METERS_MAX];
} ModHudMeters; // size = 0x2C
// This frame's meters, emptied when a new frame first asks: the overlay kit's (ModHudMeter_Draw places a meter off
// the ones before it and adds it), read by the hints' stacking. Nothing else writes it
ModHudMeters* ModHud_Meters(struct PlayState* play);

// Called before a new scene's actors are spawned, and from the interface's drawing (the numbers, then the hints,
// stacked clear of each other and of the meters)
void ModHud_OnSceneStart(struct PlayState* play);
void ModHud_Draw(struct PlayState* play);

#endif
