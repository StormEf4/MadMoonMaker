#ifndef MOD_MAKER_KEYS_H
#define MOD_MAKER_KEYS_H

#include "ultra64.h"

struct PlayState;

/**
 * Mod: the Zelda maker's small keys (maker/README.md, "Puzzles and dungeons"): the game's own, counted on dungeon
 * indices the game never counts keys on.
 *
 * The save keeps a small key count for nine dungeon indices (DUNGEON_KEY_COUNT, DungeonSceneIndex, z64save.h), and
 * gSaveContext.mapIndex says which one is counted: Map_Init points it at the scene's as a temple or a boss lair is
 * entered, and leaves it as it was in any other scene. The game's four temples count on 0 to 3. 4 (the inverted Stone
 * Tower Temple's) is never counted on, as Map_GetDungeonSceneIndex folds the inverted temple into 3; 5 to 8 are the
 * boss lairs', where nothing gives, spends or shows a key. So the maker's scene n counts its keys on index
 * MOD_MAKER_KEYS_FIRST + n (4 to 7): mapIndex is pointed at it as the scene is entered, and the game's own pieces do
 * the rest, its keys never touched. A chest's or a pickup's small key (Item_Give's ITEM_KEY_SMALL) counts one up; a
 * door locked by one (Door_Shutter's key-locked kind, En_Door's ENDOOR_TYPE_LOCKED: drawn with its chains and its
 * lock) takes one, sets its switch flag and stays open; the boss key (Item_Give's ITEM_KEY_BOSS) opens the boss door
 * (Door_Shutter's DOORSHUTTER_TYPE_BOSS_DOOR) of its scene. The Song of Time zeroes the four indices with the game's
 * own and takes the boss keys (Sram_SaveEndOfCycle, indices 0 to 7), as it closes the scene's chests and doors again
 * (their chest and switch flags are the cycle's).
 *
 * The game shows the key counter only in its temples. In a maker scene with a door locked by a key (one in the scene's
 * list of doors as it's entered), the counter is the kit's HUD icon and number (ModHud_Icon, ModHud_Number), where and
 * as the game draws it, by the game's own rule: once a key has been had there (its count 0 or more).
 */

#define MOD_MAKER_KEYS_FIRST 4 // DUNGEON_SCENE_INDEX_STONE_TOWER_TEMPLE_INVERTED: the maker's scene 0's
#define MOD_MAKER_KEYS_RESET 8 // The Song of Time zeroes indices up to here (Sram_SaveEndOfCycle's)

// Where the key counter is (the game's own: its icon, then its count)
#define MOD_MAKER_KEYS_ICON_X 26
#define MOD_MAKER_KEYS_ICON_Y 190
#define MOD_MAKER_KEYS_COUNT_X 42
#define MOD_MAKER_KEYS_COUNT_Y 190

typedef struct ModMakerKeysState {
    /* 0x0 */ s8 index;  // The dungeon index its keys count on this visit (-1: not a maker scene)
    /* 0x1 */ u8 locks;  // The scene has a door locked by a key: its counter can show
    /* 0x2 */ s8 shown;  // The count the HUD was last asked to show (read by the play test)
    /* 0x3 */ u8 pad;
    /* 0x4 */ u32 frame; // The frame it was last asked for
} ModMakerKeysState; // size = 0x8

extern ModMakerKeysState gModMakerKeys;

// The dispatcher's (z_mod_hooks.c): mapIndex pointed at a maker scene's index, and its locks found, before its actors
// are spawned (onSceneStart); the counter asked for, above the HUD's own row (drawHud)
void ModMakerKeys_OnSceneStart(struct PlayState* play);
void ModMakerKeys_DrawHud(struct PlayState* play);

#endif
