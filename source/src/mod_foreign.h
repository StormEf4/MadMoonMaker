#ifndef MOD_FOREIGN_H
#define MOD_FOREIGN_H

#include "ultra64.h"

struct PlayState;

/**
 * Mod: the fill's registry (docs/how-it-works.md, "Pieces of other games: the fill"). The pieces of Ocarina of Time and
 * Super Mario 64 the mod uses (src/mod_foreign.def) are holes in the patch, zeros, which the patcher (tools/fillkit.py)
 * fills from the player's own ROMs, marking each in the ROM's fill table (src/static/mod_foreign_static.c). The .bps
 * alone is a whole game without them: this says which are there, and the kit refuses what isn't.
 *
 * - ModForeign_Has(MOD_FOREIGN_<NAME>): whether the piece is in this ROM (the patcher filled and checked it). Every use
 *   of a piece's header (src/foreign/<name>.h: the places in it the code names) sits in a function that asks this of
 *   that piece before it (tools/check_foreign.py). The quest's steps that need a piece ask it before setting any flag
 *   or taking any item, so a game without the piece says so at the step's start and never soft-locks part-way.
 * - ModForeign_Usable(MOD_FOREIGN_<NAME>): the piece is in, and so is everything it's a part of: for one of a scene's
 *   pieces, every piece of that scene (its scene file's and each room's: the scene is entered whole or not at all);
 *   for an object's piece, every data piece that names its object as its target too (Mario's body and animations).
 *   What a story asks before it offers something that needs the piece (a talk that sends Link there); a table asks it
 *   as a ModFlag, { MOD_FLAG_FOREIGN, MOD_FOREIGN_<NAME> } (mod_boss_spawn.h: a talk's IF, a place line's need), its
 *   absent case a line of its own and the kit's notice, MOD_FOREIGN_TEXT_NEEDS_OOT below.
 * - The kit's guards: ModObject_Request and _RequestEx (mod_boss_room.h) refuse an object that's an absent piece's hole
 *   (OBJECT_SLOT_NONE: the actor that asks never comes), ModObjStream_Start and _StartIfRoom (mod_objstream.h) refuse
 *   to stream one (false, `noRoom` MODOBJSTREAM_NO_PIECE: a ModLook's look and the wear kit's never come), ModScene_Go
 *   (mod_scene.h) a scene that is one (false, and nothing changes: ask ModForeign_Usable first), and the dispatcher's
 *   onSceneEnter turns any other way into one (a void-out's or a game over's respawn, a continue-here, a developer
 *   tool, an old save) into MOD_FOREIGN_WAY_OUT before the scene's file is read (ModScene_EnterInstead). A scene is
 *   absent when any of its pieces is (ModForeign_SceneAbsent). A table's line (a .def's) never names a place in a
 *   piece: a line is file scope, so the call rule above refuses it there too.
 *
 * The marks are read once, as the first scene is entered (the title screen's Play_Init: the dispatcher's
 * onSceneEnter), into gModForeignPresent, and gModForeignLoaded set: the play test waits on that, then compares the
 * bits with the ROM's own marks.
 */

#define DEFINE_FOREIGN(name, id, kind, target, size) id,
typedef enum ModForeignId {
#include "mod_foreign.def"
    MOD_FOREIGN_COUNT
} ModForeignId;
#undef DEFINE_FOREIGN

// Where a piece's hole is (a def line's kind)
typedef enum ModForeignKind {
    MOD_FOREIGN_OBJECT, // Its target an object of the mod's own (OBJECT_MOD_<NAME>), its file the hole
    MOD_FOREIGN_SCENE,  // Its target a scene of the mod's own (SCENE_MOD_<NAME>), holes in its files
    MOD_FOREIGN_DATA,   // A data file of its own (spec/mod_foreign.inc), its target 0 or its object piece's
    MOD_FOREIGN_SAMPLE, // A sample's frames in the mod's sample bank (Audiotable), its target 0 or its object piece's
    MOD_FOREIGN_BOOK    // That sample's book in the mod's soundfont (Audiobank), the line right after its sample's
} ModForeignKind;

// The mark the patcher writes for a filled piece: "WTF\0" + its id (tools/fillkit.py's MARK_BASE)
#define MOD_FOREIGN_MARK(id) (0x57544600 + (id))

// A place in a piece through its segment (6, an object's: the game points it at the object for its actor), as a
// display list's address: MOD_FOREIGN_ADDR(6, FOREIGN_<NAME>_<ROOT>), the offset from the piece's header
#define MOD_FOREIGN_ADDR(segment, offset) ((void*)(((u32)(segment) << 24) | (u32)(offset)))

// Where Link is sent out of a scene that's an absent piece (until each such scene has a way back of its own)
#define MOD_FOREIGN_WAY_OUT ENTRANCE(SOUTH_CLOCK_TOWN, 0)

// A bit each, by id (gModForeignPresent[id >> 5] >> (id & 31)); and whether the marks have been read
extern u32 gModForeignPresent[(MOD_FOREIGN_COUNT + 32) / 32];
extern u8 gModForeignLoaded;

s32 ModForeign_Has(s32 id);
// The piece is in, and every piece of what it's a part of (a scene's: all of that scene's)
s32 ModForeign_Usable(s32 id);
// The kit's guards (above): whether an object, or a scene, is an absent piece's (any of its pieces, for a scene)
s32 ModForeign_ObjectAbsent(s16 objectId);
s32 ModForeign_SceneAbsent(s16 sceneId);

// The dispatcher's onSceneEnter (z_mod_hooks.c): the marks read as the first scene is entered, and a scene that's an
// absent piece's turned into MOD_FOREIGN_WAY_OUT before its file is read
void ModForeign_OnSceneEnter(void);

// The kit's notice for a thing of the mod's that needs Ocarina of Time's pieces and found them absent
// (ModForeign_Usable false): it names that game and the mod's patcher, never a piece or a game's line. Said after the
// thing's own line in its world (the person's own words first, then this), each time it's refused; its text is the
// kit's (assets/text/mod_message_data.h)
#define MOD_FOREIGN_TEXT_NEEDS_OOT 0x3E6B
#define MOD_FOREIGN_TEXT_NEEDS_SM64 0x3EDD // the kit's notice: Super Mario 64's pieces absent

#endif
