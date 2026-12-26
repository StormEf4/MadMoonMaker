#ifndef MOD_ITEM_H
#define MOD_ITEM_H

#include "ultra64.h"
#include "z64item.h"

struct GraphicsContext;
struct PlayState;
struct Actor;
struct Player;

/**
 * Mod: the item registry. Every item of the mod's (the pouch's: the companion items, the truck, the fire power, the
 * flyer keys, telekinesis, the gathering, the Developer Kit) is one line in mod_items.def, in pouch order, and
 * everything about it that more than its own module needs comes from that line: its id, its pouch flag, its line in the ability
 * registry, its icon and name, what its C button does and what that needs, the forms it can be used in. A new item is a new line at the end. See
 * z_mod_item.c.
 *
 * The game's own code reaches the mod's items through the functions below (its C buttons, its pause menu).
 *
 * The pouch is the registry's slot in the pause menu:
 * the mod's items used to take bottle slots, and now each is its line's flag in the save, shown one at a time in one
 * more slot on the item page's right-hand margin. A turns it to the next, and the C buttons equip whichever is shown.
 */

// The forms an item can be used in (its line's `forms`): (1 << PLAYER_FORM_*) together
#define MOD_ITEM_FORM(form) (1 << (form))
#define MOD_ITEM_ALL_FORMS                                                                                             \
    (MOD_ITEM_FORM(PLAYER_FORM_FIERCE_DEITY) | MOD_ITEM_FORM(PLAYER_FORM_GORON) | MOD_ITEM_FORM(PLAYER_FORM_ZORA) |     \
     MOD_ITEM_FORM(PLAYER_FORM_DEKU) | MOD_ITEM_FORM(PLAYER_FORM_HUMAN))

// How a press of the item's C button is taken (its line's `press`)
#define MOD_ITEM_KEEPS_HANDS 0   // Player carries on as he was, whatever `use` says
#define MOD_ITEM_EMPTIES_HANDS 1 // When `use` says it was used, Player puts away whatever he holds (for a cutscene)
#define MOD_ITEM_ASKS_LATER 2    // The press only asks: the item acts in a frame of its own, and tests its needs then
                                 // (ModItem_LinkCanUse), so ModItem_Press doesn't

// A pause menu item name: 128x16, 4 bits a pixel (IA4), like the game's
#define MOD_ITEM_NAME_TEX_SIZE (128 * 16 / 2)

// The items' names, ITEM_MOD_*, from their lines (MOD_ITEM_ID_LIST_END isn't one: C89 wants nothing after the last
// comma)
typedef enum ModItemId {
#define MOD_ITEM(item, id, owned, fight, can, icon, name, use, press, here, start, stop, isOn, forms, given) item = id,
#include "mod_items.def"
#undef MOD_ITEM
    MOD_ITEM_ID_LIST_END
} ModItemId;

// The ids of the mod's own items, 0xD0 to 0xEF: no item of the game's has one (z64item.h's ids stop at 0xCC and
// start again at 0xF0; z_mod_item.c checks it), and every line's id is in it (MOD_ITEM_ID_FIRST plus its place, 32
// items at most). Every table the game keeps by item id ends before them, so wherever the game reads one by an id
// that can be a mod item's (a C button's, the pause menu's) it branches to the registry first (tools/check_item_ids.py
// fails otherwise). The game's Item_Give and Item_CheckObtainability hand an id in this range to the registry
// (ModItem_Give, ModItem_Owned), and only those, so a mod item can come from the game's chests, shops and rewards
// (each also needs a get-item entry: see docs/how-it-works.md)
#define MOD_ITEM_ID_FIRST 0xD0
#define MOD_ITEM_ID_LAST 0xEF
#define MOD_ITEM_IS_OWN_ID(item) (((item) >= MOD_ITEM_ID_FIRST) && ((item) <= MOD_ITEM_ID_LAST))

// The item page's slot numbers stop at 23 and the mask page's at 47: each of the mod's items has its own C button
// "slot" from here (its line's place past it), so the pause menu's equipping (which tells items apart by slot) treats
// them as different items, and the game itself only looks at slots for bottles
#define MOD_POUCH_SLOT_FIRST 48

// The pouch's slot on the item page, in the page's own units: the grid's right edge is at 96 and the page's at 120,
// and it sits in the page's bottom right-hand corner, level with the bottles' row (centred at -54), below the page's
// R arrow
#define MOD_POUCH_QUAD_LEFT 97
#define MOD_POUCH_QUAD_TOP (-42)
#define MOD_POUCH_QUAD_SIZE 24
// The cursor over it (the cursor's own units: the page's times 0.8125, give or take 3)
#define MOD_POUCH_CURSOR_X 92.0f
#define MOD_POUCH_CURSOR_Y (-47.0f)
#define MOD_POUCH_CURSOR_SIZE 13.0f

// The item pool (mod_pool.def): the mod's items as the player chose them on the patcher's page (a tick box an entry,
// all on by default). Its record is in the ROM only (mod_item_static: gModPool), where the patcher (tools/fillkit.py)
// finds it by its magic and writes its mask; the game reads the mask once, at the first ask (gModPoolOut,
// gModPoolLoaded). docs/how-it-works.md, "The item registry"
#define MOD_POOL_VERSION 1
#define MOD_POOL_NAME_MAX 27 // A tick box's words, ASCII, no comma
typedef enum ModPoolPlace {
#define MOD_POOL(name, first, second) MOD_POOL_OF_##first,
#include "mod_pool.def"
#undef MOD_POOL
    MOD_POOL_COUNT
} ModPoolPlace;
typedef struct ModPoolEntry {
    /* 0x00 */ u8 items[4];                      // Its items (ITEM_MOD_*), ITEM_NONE after the last
    /* 0x04 */ char name[MOD_POOL_NAME_MAX + 1]; // Its tick box's words, ended by a 0
} ModPoolEntry;                                  // size = 0x20
typedef struct ModPoolRecord {
    /* 0x00 */ char magic[8];   // "WTF-POOL", no 0 after it
    /* 0x08 */ u16 version;     // MOD_POOL_VERSION
    /* 0x0A */ u16 count;       // MOD_POOL_COUNT
    /* 0x0C */ u16 entrySize;   // sizeof(ModPoolEntry)
    /* 0x0E */ u16 pad0E;
    /* 0x10 */ u32 out;         // Bit i: entry i out of the pool (0, as the build makes it: every one in)
    /* 0x14 */ u32 pad14[3];
    /* 0x20 */ ModPoolEntry entries[MOD_POOL_COUNT];
} ModPoolRecord;
extern u32 gModPoolOut;   // The mask as the game read it (the play test reads and writes it)
extern u8 gModPoolLoaded; // Whether it has been read
// Whether `item` is in the pool: one of the mod's whose entry the player left ticked, or any of the game's. Out of the
// pool, it's never given (ModItem_Give, ModItem_Replace refuse it)
s32 ModItem_InPool(u8 item);
// Whether one of the mod's items is there for Link to get: in the pool, and nothing of its entry his (the sealing
// scroll isn't while the summoning scroll is). What lies anywhere for him asks it (the pickup, a DROP line's
// MODCOND_NOT_ITEM, a squash drop): out of the pool or had, nothing lies there
s32 ModItem_ToGet(u8 item);

// Whether `item` is one of the mod's
s32 ModItem_IsModItem(u8 item);
// Gives Link one of the mod's items: sets its pouch flag (and shows it first in the pause menu's pouch), then runs its
// line's `given`. False, giving nothing, for any other item and for one out of the pool (ModItem_InPool). Every give
// of a mod item comes through here, an actor's as well as the game's own (Item_Give). Give it before Link is let go
// from a cutscene that hands it over: once he's free he can use it, or leave the scene
s32 ModItem_Give(struct PlayState* play, u8 item);
// Whether Link has one of the mod's items (false for any other)
s32 ModItem_Owned(u8 item);
// What a person of the game's says to one of the mod's items Link has (a line of src/mod_reactions.def): the
// dispatcher's onTalk row, as Link takes the person's offer (mod_voice.h). A line whose person it is (or its stand-in,
// ModPlace_Is), whose item Link has (and has on, MODREACTION_WORN) and whose save flag isn't set yet claims it: its
// text said first (MODSAY_THEN_THEIRS) or instead (MODSAY_ENDS) by a voice, its flag set once its box has been read
struct ModSay;
// A line's `how`: said only while the item is on (ModItem_IsOn: the companion out, a mask of the mod's worn)
#define MODREACTION_WORN 0x80
s32 ModItem_OnTalk(struct PlayState* play, struct Actor* person, struct ModSay* say);
// Takes one of the mod's items back from Link, the counterpart of ModItem_Give: its pouch flag cleared, and off every C
// button it was on. False, taking nothing, for any other item. Whatever it had turned on is its module's to end first
s32 ModItem_Take(struct PlayState* play, u8 item);
// One of the mod's items becomes another (the companion's item the companion): `oldItem` taken, `newItem` given through
// the registry (its `given` run, as ModItem_Give's), on every C button the old one was on. False, changing nothing,
// unless both are the mod's and the new one's in the pool
s32 ModItem_Replace(struct PlayState* play, u8 oldItem, u8 newItem);
// The item's own C button pressed while it's on, under its owner's claim of the C buttons (telekinesis, which has
// every button while it's on, so Player and ModItem_Press never see the press): the press used up for everyone else,
// then its line's stop path (where, its stop needs, then `use`), with the error sound for a refusal. True when it was
// pressed (whatever its line answered); false while it's off, or on no C button pressed this frame. Asked every frame
// it's on, from the owner's frameInput row
s32 ModItem_PressedOwn(struct PlayState* play, u8 item);
// The interface: reads the item's C button icon from the ROM into `dest` (ICON_ITEM_TEX_SIZE, 8-byte aligned, as the
// game's own buffers are). False for any other item (the game loads its own)
s32 ModItem_LoadIcon(u8 item, void* dest);
// An item whose icon has stages (the registry's sIconStages: the Hollow Key's, filling in piece by piece) moved on to
// another: the C buttons it's on load the new one (the pause menu's asks each frame)
void ModItem_IconChanged(struct PlayState* play, u8 item);
// The key ModItem_Icon keeps an item's icon by: its id, and its stage past every id (a blade's MOD_BLADE_PAUSE_ID is
// 0x100 plus its line)
#define MOD_ITEM_ICON_STAGE_KEY(item, stage) ((item) + ((stage) << 10))
// The pause menu: reads the item's name texture from the ROM into `dest` (MOD_ITEM_NAME_TEX_SIZE). False for any
// other item
s32 ModItem_LoadName(u8 item, void* dest);
// An item whose icon and name aren't its line's textures but data read from elsewhere when they're shown (a
// data-driven item's: the Zelda maker's, from its project's pool) is a row of the registry's sLooks (z_mod_item.c):
// its `load` reads the one asked for into `dest` (MOD_ITEM_LOOK_ICON: ICON_ITEM_TEX_SIZE, 32x32 RGBA32, 8-byte
// aligned; MOD_ITEM_LOOK_NAME: MOD_ITEM_NAME_TEX_SIZE, 128x16 IA4), as ModItem_LoadIcon, _LoadName and ModItem_Icon
// would read its line's own (whatever it writes with the CPU written back from the data cache), and answers false to
// have its line's own read instead (no data: the stand-in)
#define MOD_ITEM_LOOK_ICON 0
#define MOD_ITEM_LOOK_NAME 1
typedef s32 (*ModItemLookLoad)(u8 item, s32 what, void* dest);
// The item's icon (32x32 RGBA32) for a display list in this frame (`gfxCtx`'s): a mod item's own (read from the ROM
// into one of up to MOD_ITEM_ICONS the registry keeps in RAM, a block of the actors' heap each while it's drawn, none
// read into while this frame or the one before draws from it: NULL when none is free and there's no place or room for
// another, and the caller draws no icon this frame; the pause menu's pouch slot and its equipping draw one item a
// frame, the same, while the world isn't drawn; anywhere else each thing in view draws its own: pickups, a give's
// hold-up, a shop's counter), any other's in the game's icon archive (gItemIcons: a segment 0x08 address, for while
// the pause menu has the archive loaded there; never NULL). A block is taken from the actors' heap when an icon needs
// one and given back two frames after the last draw from it (gModItemIcons): outside the pause menu only if the heap
// keeps its margin beside it, NULL that frame otherwise. Every place the game draws an icon by an id that can be a mod
// item's asks this, never gItemIcons: the table stops long before the mod's ids
TexturePtr ModItem_Icon(struct GraphicsContext* gfxCtx, u8 item);
// The same for any icon of mod_item_static's (`tex`), kept by `key` (an item's id, a staged icon's
// MOD_ITEM_ICON_STAGE_KEY, or a blade's MOD_BLADE_PAUSE_ID: the keys never meet): the blade slot's (mod_blade.h). NULL
// when no block is free and none can be taken
TexturePtr ModItem_IconTex(struct GraphicsContext* gfxCtx, u16 key, const void* tex);
// How many icons can be in view at once (in RAM only while drawn: ICON_ITEM_TEX_SIZE of the actors' heap each), each
// one's block (from the actors' heap while its icon is drawn; NULL: none), and the registry's row: each is given back
// two frames after its last draw (frameInput), forgotten at a scene's start
#define MOD_ITEM_ICONS 8
extern u8* gModItemIcons[MOD_ITEM_ICONS];
void ModItem_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModItem_OnSceneStart(struct PlayState* play);
// Where one of mod_item_static's textures (an item's or a blade's icon or name) is in the ROM, to be read from there
uintptr_t ModItem_StaticRom(const void* tex);
// Whether the item can be on a C button in a form (PlayerTransformation): a mod item by its line's forms, any other by
// the game's gPlayerFormItemRestrictions (read as the game reads it, past its end too). The interface greys the button
// out, and the pause menu the item's icon, when it can't
s32 ModItem_FormCanUse(s32 form, u8 item);
// Player: a C button holding one of the mod's items was pressed. Runs the item's line (the fight rule, where, the
// needs, then `use`), with the error sound for a refusal. True when Player is to put away whatever he holds
s32 ModItem_Press(struct PlayState* play, struct Player* player, s32 btn);
// Whether one of the mod's items is on (its line's isOn: the companion out, telekinesis on); false for any other
s32 ModItem_IsOn(u8 item);
// Whether Link can use the item now, by its line's needs: its stop needs while it's on, its start needs otherwise
s32 ModItem_LinkCanUse(struct PlayState* play, u8 item);

// The pouch, the registry's slot in the pause menu (z_kaleido_item.c). Its pause API:
// The C button "slot" of one of the mod's items: MOD_POUCH_SLOT_FIRST plus its line's place (SLOT_NONE for any other)
u8 ModItem_PouchSlotOf(u8 item);
// How many of the mod's items Link has, the one the pouch's slot shows (the one last shown, or the first Link has;
// ITEM_NONE when he has none), turning it to the next he has in the registry's order, and whether the pause menu's
// cursor is on it: ModItem_PouchCount, _PouchShown, _PouchShowNext, _PouchCursorIn and _PouchSetCursorIn, the pause
// menu's own code, are the overlay kit src/kit/mod_pause_slots.inc.c's (included by z_kaleido_item.c and
// z_kaleido_scope_NES.c). Their state, kept here so a give shows its item first and a pause keeps what the last showed:
typedef struct ModPause {
    u8 pouchShown;    // The line the pouch's slot shows (its place in mod_items.def)
    u8 pouchCursorIn; // The pause menu's cursor is on the pouch's slot
} ModPause;
extern ModPause gModPause;
// Its flags, for the items' own modules (anything else gives with ModItem_Give and asks ModItem_Owned):
// Sets the item's flag alone (not its line's `given`: for a `given` that gives it itself), and shows it first
void ModItem_PouchAdd(u8 item);
// Clears its flag, and takes it off any C button it was on
void ModItem_PouchRemove(u8 item);
// Swaps one for another, on the C buttons too (the companion's item becoming the companion)
void ModItem_PouchReplace(struct PlayState* play, u8 oldItem, u8 newItem);
// The dispatcher's onSaveRead (the item row, after the save area's): moves the mod's items an older version of the mod
// kept in bottle slots into the pouch, and telekinesis's flag from its old place
void ModItem_OnSaveRead(void);

#endif
