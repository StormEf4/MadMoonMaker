#ifndef Z_EN_MAKER_ITEM_H
#define Z_EN_MAKER_ITEM_H

#include "global.h"
#include "mod_give.h"
#include "mod_boss.h"
#include "mod_maker_item.h"

// One of the project's items lying for Link (maker/README.md, "Items"): its params are its slot (record n of
// MOD_MAKER_TABLE_ITEMS is the item ITEM_MOD_MAKER_n) and its once flag. There only while the item is there to get
// (ModItem_ToGet: in the item pool, not Link's yet) and its once flag isn't set; touched, it's held up with the give kit
// (ModGive) and its record's `aboutText` its box, and its once flag set. With no once flag it's there again whenever
// the item is there to get (one used up, `consumed`) as its room is entered; with one, a ModMakerFlag of its kind and
// id (a maker flag kept: gone for good; one of the cycle's, or a switch or collectible flag: for the cycle). Its params'
// bits: its slot (MOD_MAKER_ITEM_SLOT_BITS of them), its once flag's kind past them (3) and its id past that (7: a maker
// flag's number, MOD_MAKER_FLAGS of them, or a switch or collectible flag, 0 to 127): 15 of the 16
#define EN_MAKER_ITEM_ONCE_KIND_AT MOD_MAKER_ITEM_SLOT_BITS
#define EN_MAKER_ITEM_ONCE_ID_AT (MOD_MAKER_ITEM_SLOT_BITS + 3)
#define EN_MAKER_ITEM_SLOT(params) ((params) & ((1 << MOD_MAKER_ITEM_SLOT_BITS) - 1))
#define EN_MAKER_ITEM_ONCE_KIND(params) (((params) >> EN_MAKER_ITEM_ONCE_KIND_AT) & 7) // MOD_FLAG_* (NONE: it comes back)
#define EN_MAKER_ITEM_ONCE_ID(params) (((params) >> EN_MAKER_ITEM_ONCE_ID_AT) & 0x7F)

// Or one in a chest (maker/README.md, "Items"; makerkit's puzzles part: a chest whose "item" is the project's): the
// game's chest, drawn from OBJECT_BOX as En_Box draws it (small, big or ornate, its lid turned by the give kit's
// ModChestMod), solid as En_Box is (OBJECT_BOX's collision, put on through ModSolid_Attach), and opened by Link with A
// (ModChestMod: Link put at its front, his chest-opening animation, the lid, the fanfare, the item rising and held up
// through ModGive with its record's box). Opened is the scene's chest flag (a ModMakerFlag of MOD_FLAG_CHEST, set as the
// item's given), kept for the cycle as En_Box's: the chest stands open, and empty, whenever its room is entered again.
// One whose item isn't there to get (ModItem_ToGet: Link has it, or it's out of the item pool) stands open and empty
// too, as a pickup isn't there. It's there from the start, or appears as its room is cleared or on a switch flag
// (fading in, or falling in from up in the air), as En_Box's kinds do. Its params: the chest bit, how it comes to be
// there, its size, its chest flag, and its slot as a pickup's (the low bits); one that appears on a switch flag reads
// it from its entry's z rotation, as En_Box does (a room of the project's own: a place line has none)
#define EN_MAKER_ITEM_CHEST 0x8000
#define EN_MAKER_ITEM_IS_CHEST(params) (((params) & EN_MAKER_ITEM_CHEST) != 0)
#define EN_MAKER_ITEM_CHEST_FLAG_SHIFT 6    // Its chest flag, 0 to 31 (5 bits)
#define EN_MAKER_ITEM_CHEST_SIZE_SHIFT 11   // EN_MAKER_ITEM_CHEST_SMALL, _BIG or _ORNATE (2 bits)
#define EN_MAKER_ITEM_CHEST_APPEAR_SHIFT 13 // EN_MAKER_ITEM_APPEAR_* (2 bits)
#define EN_MAKER_ITEM_CHEST_FLAG(params) (((params) >> EN_MAKER_ITEM_CHEST_FLAG_SHIFT) & 0x1F)
#define EN_MAKER_ITEM_CHEST_SIZE(params) (((params) >> EN_MAKER_ITEM_CHEST_SIZE_SHIFT) & 3)
#define EN_MAKER_ITEM_CHEST_APPEAR(params) (((params) >> EN_MAKER_ITEM_CHEST_APPEAR_SHIFT) & 3)
#define EN_MAKER_ITEM_CHEST_SWITCH(thisx) ((thisx)->home.rot.z) // Its switch flag (its entry's z rotation, kept)

#define EN_MAKER_ITEM_CHEST_SMALL 0  // En_Box's small chest (its scale 0.0075)
#define EN_MAKER_ITEM_CHEST_BIG 1    // Its big one, gilded
#define EN_MAKER_ITEM_CHEST_ORNATE 2 // Its boss key chest

#define EN_MAKER_ITEM_APPEAR_THERE 0   // There from the start
#define EN_MAKER_ITEM_APPEAR_CLEARED 1 // Appears as its room is cleared (its enemies all beaten)
#define EN_MAKER_ITEM_APPEAR_SWITCH 2  // Appears on its switch flag
#define EN_MAKER_ITEM_APPEAR_FALLS 3   // Falls in from where it's put, up in the air, on its switch flag

// A chest's phase (its `phase`)
#define EN_MAKER_ITEM_PHASE_OBJECT 0 // Waiting for OBJECT_BOX to load: not drawn, nothing it does
#define EN_MAKER_ITEM_PHASE_HIDDEN 1 // Not there yet: waiting for its room's clear or its switch flag
#define EN_MAKER_ITEM_PHASE_RISE 2   // Appearing: sparkles, then fading in
#define EN_MAKER_ITEM_PHASE_FALL 3   // Falling in, bouncing to rest
#define EN_MAKER_ITEM_PHASE_THERE 4  // There: Link opens it (ModChestMod), or it stands open

typedef struct EnMakerItem {
    /* 0x000 */ DynaPolyActor dyna; // A chest's collision (OBJECT_BOX's, ModSolid_Attach); a pickup has none
    /* 0x15C */ ModChestMod chest;  // A chest's opening; a pickup's hold-up is its give (chest.give)
    /* 0x178 */ u16 aboutText;      // Its box (its record's, read at Init)
    /* 0x17A */ u8 item;            // ITEM_MOD_MAKER_n
    /* 0x17B */ u8 giving;          // A pickup touched: its hold-up is on, and it goes once that's done (read by the
                                    // play test)
    /* 0x17C */ s16 timer;          // A pickup's bob; a chest's frames into its phase
    /* 0x17E */ u8 phase;           // A chest's: EN_MAKER_ITEM_PHASE_*
    /* 0x17F */ u8 alpha;           // A chest's: 255 solid, less as it fades in
    /* 0x180 */ ModMakerFlag once;  // A pickup's once flag (MOD_FLAG_NONE: none, it comes back); a chest's chest flag
    /* 0x184 */ s8 boxSlot;         // A chest's: OBJECT_BOX's object slot
    /* 0x185 */ u8 tip;             // A chest's: which way it tips as it falls
    /* 0x186 */ u8 pad186[2];
} EnMakerItem; // size = 0x188

#endif
