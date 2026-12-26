/*
 * File: z_mod_item.c
 * Description: Mod - the item registry (see mod_item.h): every item of the mod's, a line each in mod_items.def, and
 * what the game's own code asks of them
 *
 * Part of the game's code segment because the interface (C button icons), the pause menu (icons and names, and the
 * pouch's slot) and Player (the C button press) call it. The textures aren't: they're a ROM file of their own
 * (mod_item_static), read from the ROM into the game's own buffers when it loads them, as it does its archives' files.
 *
 * The pouch, where the items are kept, is the registry's too: each item is its line's flag in
 * the save (a weekEventReg kept through the Song of Time), so it never runs out of room the way the six bottle slots
 * did; on a C button its "slot" is a number of its own (MOD_POUCH_SLOT_FIRST and up). The pause menu
 * (z_kaleido_item.c, patched) shows it as one slot in the item page's margin; which item it shows is kept here, in RAM.
 */

#include "global.h"
#include "libc/assert.h"
#include "mod_item.h"
#include "mod_flags.h"
#include "mod_ability.h"
#include "mod_boss.h"
#include "mod_link.h"
#include "mod_dev.h"
#include "mod_input.h"
#include "mod_voice.h"
#include "mod_place.h"
#include "mod_quest.h"
#include "mod_objstream.h"
#include "zelda_arena.h"
#include "kaleido_manager.h"

// The textures the lines name, in mod_item_static (src/static/mod_item_static.c): in the ROM only. Their addresses are
// where the link put them in that file, which is all the registry needs (ModItem_StaticRom)
#define MOD_ITEM(item, id, owned, fight, can, icon, name, use, press, here, start, stop, isOn, forms, given) \
    extern u32 icon[];                                                                                       \
    extern u64 name[];
#include "mod_items.def"
#undef MOD_ITEM
DECLARE_SEGMENT(mod_item_static)
DECLARE_ROM_SEGMENT(mod_item_static)

typedef struct ModItem {
    u8 item;
    // Its pouch flag (WEEKEVENTREG_MOD_POUCH_*: the item registry keeps the pouch)
    u16 owned;
    u8 press;     // MOD_ITEM_KEEPS_HANDS, _EMPTIES_HANDS, _ASKS_LATER
    u8 forms;     // MOD_ITEM_FORM(PLAYER_FORM_*) together
    u32* iconTex; // 32x32 RGBA32, in mod_item_static (the ROM)
    u64* nameTex; // 128x16 IA4, likewise
    s32 (*use)(PlayState* play, Player* player, s32 btn);
    s32 (*here)(PlayState* play); // NULL: anywhere
    u32 start;                    // MOD_LINK_* needs, while it's off
    u32 stop;                     // and while it's on
    s32 (*isOn)(void);            // NULL: never on
    void (*given)(void);          // NULL: having it is only its flag
} ModItem;

// The lines of mod_items.def, in their order
static const ModItem sItems[] = {
#define MOD_ITEM(item, id, owned, fight, can, icon, name, use, press, here, start, stop, isOn, forms, given) \
    { item, owned, press, forms, icon, name, use, here, start, stop, isOn, given },
#include "mod_items.def"
#undef MOD_ITEM
};

// The mod's own ids are none of the game's. (IDO's static_assert names a typedef by its line: none may share a line
// with one of the headers', such as sfx.h's lines 63 to 69, nor stand where one of theirs does: this file's are below
// those, at 70 and on)
//
static_assert((ITEM_CC < MOD_ITEM_ID_FIRST) && (MOD_ITEM_ID_LAST < ITEM_F0), "the mod's item ids are the game's gap");

// Each line's id is MOD_ITEM_ID_FIRST plus its place (so no two share one, and a new line takes the next), in the
// range: the places, then a check of every line against its place
enum {
#define MOD_ITEM(item, id, owned, fight, can, icon, name, use, press, here, start, stop, isOn, forms, given) \
    MOD_ITEM_PLACE_##item,
#include "mod_items.def"
#undef MOD_ITEM
    MOD_ITEM_PLACE_END
};
enum {
    MOD_ITEM_IDS_IN_PLACE =
#define MOD_ITEM(item, id, owned, fight, can, icon, name, use, press, here, start, stop, isOn, forms, given) \
    ((id) == MOD_ITEM_ID_FIRST + MOD_ITEM_PLACE_##item) && MOD_ITEM_IS_OWN_ID(id) &&
#include "mod_items.def"
#undef MOD_ITEM
    1
};
static_assert(MOD_ITEM_IDS_IN_PLACE, "each item's id is MOD_ITEM_ID_FIRST plus its line's place (mod_items.def)");
// The pool's mask has a bit an entry
static_assert(MOD_POOL_COUNT <= 32, "at most 32 entries in the item pool (mod_pool.def)");

// The item pool (mod_pool.def): each entry's items (its line's place its bit in the mask), and the mask as the game
// read it from the ROM's record (gModPool, in mod_item_static: the patcher writes it there)
static const u8 sPool[][2] = {
#define MOD_POOL(name, first, second) { first, second },
#include "mod_pool.def"
#undef MOD_POOL
};
extern const ModPoolRecord gModPool;
u32 gModPoolOut;
u8 gModPoolLoaded;

static const ModItem* ModItem_Find(u8 item) {
    // Its line is at its place (checked above): no search (an id below the first is past the end as unsigned)
    u32 place = item - MOD_ITEM_ID_FIRST;

    return (place < ARRAY_COUNT(sItems)) ? &sItems[place] : NULL;
}

s32 ModItem_IsModItem(u8 item) {
    return ModItem_Find(item) != NULL;
}

// The pool's entry an item of the mod's is in (every line is in one: tools/check_item_ids.py), or -1
static s32 ModItem_PoolEntry(u8 item) {
    s32 i;

    for (i = 0; i < ARRAY_COUNT(sPool); i++) {
        if ((sPool[i][0] == item) || (sPool[i][1] == item)) {
            return i;
        }
    }
    return -1;
}

s32 ModItem_InPool(u8 item) {
    // (Its words 8-byte aligned, as the PI's DMA wants its RAM side; the mask is the record's at 0x10)
    u64 buf[2];
    s32 entry;

    if (ModItem_Find(item) == NULL) {
        return true;
    }
    if (!gModPoolLoaded) {
        gModPoolLoaded = true;
        DmaMgr_RequestSync(buf, ModItem_StaticRom(&gModPool.out), sizeof(u64));
        gModPoolOut = *(u32*)buf;
    }
    entry = ModItem_PoolEntry(item);
    return (entry < 0) || !((gModPoolOut >> entry) & 1);
}

s32 ModItem_ToGet(u8 item) {
    s32 entry = ModItem_PoolEntry(item);

    // (Not one of the mod's, or no entry: nothing of the registry's to get)
    return (entry >= 0) && ModItem_InPool(item) && !ModItem_Owned(sPool[entry][0]) &&
           !ModItem_Owned(sPool[entry][1]);
}

/**
 * An item line's pouch flag (`owned`): a week event flag (WEEKEVENTREG_MOD_POUCH_*), or one past the week event bytes,
 * a bit of the save area (MOD_POUCH_FLAG_*, MOD_POUCH_SAVE_FLAG(bit): modSave.pouchFlags), told apart by its high byte
 */
static s32 ModItem_FlagIs(u16 owned) {
    if (MOD_POUCH_IS_SAVE_FLAG(owned)) {
        return (gSaveContext.save.saveInfo.modSave.pouchFlags[(owned & 0xFF) >> 3] & (1 << (owned & 7))) != 0;
    }
    return CHECK_WEEKEVENTREG(owned) != 0;
}

static void ModItem_FlagSet(u16 owned, s32 on) {
    if (MOD_POUCH_IS_SAVE_FLAG(owned)) {
        if (on) {
            gSaveContext.save.saveInfo.modSave.pouchFlags[(owned & 0xFF) >> 3] |= 1 << (owned & 7);
        } else {
            gSaveContext.save.saveInfo.modSave.pouchFlags[(owned & 0xFF) >> 3] &= ~(1 << (owned & 7));
        }
    } else if (on) {
        SET_WEEKEVENTREG(owned);
    } else {
        CLEAR_WEEKEVENTREG(owned);
    }
}

// The pause menu's pouch: the line its slot shows (the one last shown or added), and whether its cursor is on it (the
// pause menu's kit, src/kit/mod_pause_slots.inc.c, reads and turns them)
ModPause gModPause;

void ModItem_PouchAdd(u8 item) {
    const ModItem* row = ModItem_Find(item);

    if (row != NULL) {
        ModItem_FlagSet(row->owned, true);
        // Shown first, so it's there to equip when the pause menu is next opened
        gModPause.pouchShown = row - sItems;
    }
}

void ModItem_PouchRemove(u8 item) {
    const ModItem* row = ModItem_Find(item);
    s16 btn;

    if (row == NULL) {
        return;
    }
    ModItem_FlagSet(row->owned, false);
    for (btn = EQUIP_SLOT_C_LEFT; btn <= EQUIP_SLOT_C_RIGHT; btn++) {
        if (GET_CUR_FORM_BTN_ITEM(btn) == item) {
            SET_CUR_FORM_BTN_ITEM(btn, ITEM_NONE);
            SET_CUR_FORM_BTN_SLOT(btn, SLOT_NONE);
        }
    }
}

void ModItem_PouchReplace(PlayState* play, u8 oldItem, u8 newItem) {
    u8 onButton[EQUIP_SLOT_C_RIGHT + 1];
    s16 btn;

    // The buttons the old item was on get the new one
    for (btn = EQUIP_SLOT_C_LEFT; btn <= EQUIP_SLOT_C_RIGHT; btn++) {
        onButton[btn] = (GET_CUR_FORM_BTN_ITEM(btn) == oldItem);
    }
    ModItem_PouchRemove(oldItem);
    ModItem_PouchAdd(newItem);
    for (btn = EQUIP_SLOT_C_LEFT; btn <= EQUIP_SLOT_C_RIGHT; btn++) {
        if (onButton[btn]) {
            SET_CUR_FORM_BTN_ITEM(btn, newItem);
            SET_CUR_FORM_BTN_SLOT(btn, ModItem_PouchSlotOf(newItem));
            Interface_LoadItemIconImpl(play, btn);
        }
    }
}

u8 ModItem_PouchSlotOf(u8 item) {
    const ModItem* row = ModItem_Find(item);

    return (row != NULL) ? (MOD_POUCH_SLOT_FIRST + (row - sItems)) : SLOT_NONE;
}

// The pouch's pause-only code (how many Link has, the one shown, turning it, the cursor on it) is the pause menu's
// overlay kit, src/kit/mod_pause_slots.inc.c: it reads gModPause and ModItem_Owned

void ModItem_OnSaveRead(void) {
    s32 i;
    s16 btn;

    for (i = SLOT_BOTTLE_1; i <= SLOT_BOTTLE_6; i++) {
        u8 item = gSaveContext.save.saveInfo.inventory.items[i];

        if (!ModItem_IsModItem(item)) {
            continue;
        }
        // Out of the bottle slot, into the pouch, and the C buttons it was on follow it
        gSaveContext.save.saveInfo.inventory.items[i] = ITEM_NONE;
        ModItem_PouchAdd(item);
        for (btn = EQUIP_SLOT_C_LEFT; btn <= EQUIP_SLOT_C_RIGHT; btn++) {
            if (GET_CUR_FORM_BTN_ITEM(btn) == item) {
                SET_CUR_FORM_BTN_SLOT(btn, ModItem_PouchSlotOf(item));
            }
        }
    }
}

s32 ModItem_Give(PlayState* play, u8 item) {
    const ModItem* row = ModItem_Find(item);

    if ((row == NULL) || !ModItem_InPool(item)) {
        return false;
    }
    // Into the pouch (there's always room), then whatever else having it means
    ModItem_FlagSet(row->owned, true);
    gModPause.pouchShown = row - sItems;
    if (row->given != NULL) {
        row->given();
    }
    return true;
}

s32 ModItem_Take(PlayState* play, u8 item) {
    if (ModItem_Find(item) == NULL) {
        return false;
    }
    // Out of the pouch, and off its C buttons
    ModItem_PouchRemove(item);
    return true;
}

s32 ModItem_Replace(PlayState* play, u8 oldItem, u8 newItem) {
    if ((ModItem_Find(oldItem) == NULL) || (ModItem_Find(newItem) == NULL) || !ModItem_InPool(newItem)) {
        return false;
    }
    // The old one out and the new one in, on the old one's C buttons (their icons loaded again), then given as any is
    // (into the pouch again, which it is already, and what having it means)
    ModItem_PouchReplace(play, oldItem, newItem);
    return ModItem_Give(play, newItem);
}

s32 ModItem_Owned(u8 item) {
    const ModItem* row = ModItem_Find(item);

    // (Never in a bottle slot, where older versions of the mod kept it: ModItem_OnSaveRead moves it as soon as the
    // file is read in)
    return (row != NULL) && ModItem_FlagIs(row->owned);
}

// What the game's people say to the mod's items (src/mod_reactions.def). A sentinel row (no person, -1) ends it (C89
// wants the table to hold one line)
typedef struct ModReaction {
    s16 actor;
    u8 item;
    u8 how;   // MODSAY_ENDS or _THEN_THEIRS, MODREACTION_WORN
    u16 flag; // WEEKEVENTREG_MOD_*
    u16 text;
} ModReaction;

static const ModReaction sReactions[] = {
#define MOD_REACTION(actor, item, flag, text, how) { actor, item, how, flag, text },
#include "mod_reactions.def"
#undef MOD_REACTION
    { -1, ITEM_NONE, MODSAY_NONE, 0, 0 },
};

s32 ModItem_OnTalk(PlayState* play, Actor* person, ModSay* say) {
    const ModReaction* r;

    for (r = sReactions; r->actor >= 0; r++) {
        if (ModPlace_Is(person, r->actor) && ModItem_Owned(r->item) && !CHECK_WEEKEVENTREG(r->flag) &&
            (!(r->how & MODREACTION_WORN) || ModItem_IsOn(r->item))) {
            // Its flag set by the voice's FLAG line once its box has been read: a line not said is said next time
            say->text = r->text;
            say->how = r->how & ~MODREACTION_WORN;
            say->flag.kind = MOD_FLAG_WEEK;
            say->flag.id = r->flag;
            return true;
        }
    }
    return false;
}

// Where one of the lines' textures is in the ROM: the file's ROM start, plus the texture's place in the file (the link
// lays the file out in the ROM as at its addresses)
uintptr_t ModItem_StaticRom(const void* tex) {
    return SEGMENT_ROM_START(mod_item_static) + ((uintptr_t)tex - (uintptr_t)SEGMENT_START(mod_item_static));
}

// The icon stages: an item whose icon changes as the game goes on (the Hollow Key's, filling in piece by piece). Its
// line's icon is all its stages one after another (32x32 RGBA32 each: texkit's emit_icon_stages), and its `stage`
// says which is shown now, from 0. Every other item's icon is its one
typedef struct ModItemIconStages {
    u8 item;
    s32 (*stage)(void);
} ModItemIconStages;

static ModItemIconStages sIconStages[] = {
    { ITEM_NONE, NULL }, // (Not a line: C89 wants the table to hold one)
};

// The item's icon shown now (its stage's), and its stage
static u32* ModItem_IconNow(const ModItem* row, s32* stage) {
    s32 i;

    *stage = 0;
    for (i = 0; i < ARRAY_COUNT(sIconStages); i++) {
        if (sIconStages[i].item == row->item) {
            *stage = sIconStages[i].stage();
        }
    }
    return row->iconTex + *stage * (ICON_ITEM_TEX_SIZE / sizeof(u32));
}

// The looks (mod_item.h, ModItemLookLoad): an item whose icon and name are data read from elsewhere when they're shown
// (the Zelda maker's items, from a project's pool), its `load` reading them in place of its line's own textures
typedef struct ModItemLook {
    u8 item;
    ModItemLookLoad load;
} ModItemLook;

static ModItemLook sLooks[] = {
    { ITEM_NONE, NULL }, // (Not a look: C89 wants the table to hold one)
};

// The item's look read into `dest` (MOD_ITEM_LOOK_*), if it has one: false (nothing read) to read its line's own
static s32 ModItem_LookLoad(u8 item, s32 what, void* dest) {
    s32 i;

    for (i = 0; i < ARRAY_COUNT(sLooks); i++) {
        if ((sLooks[i].item == item) && (sLooks[i].load != NULL)) {
            return sLooks[i].load(item, what, dest);
        }
    }
    return false;
}

s32 ModItem_LoadIcon(u8 item, void* dest) {
    const ModItem* row = ModItem_Find(item);
    s32 stage;

    if (row == NULL) {
        return false;
    }
    if (!ModItem_LookLoad(item, MOD_ITEM_LOOK_ICON, dest)) {
        DmaMgr_RequestSync(dest, ModItem_StaticRom(ModItem_IconNow(row, &stage)), ICON_ITEM_TEX_SIZE);
    }
    return true;
}

void ModItem_IconChanged(PlayState* play, u8 item) {
    s16 btn;

    for (btn = EQUIP_SLOT_C_LEFT; btn <= EQUIP_SLOT_C_RIGHT; btn++) {
        if (GET_CUR_FORM_BTN_ITEM(btn) == item) {
            Interface_LoadItemIconImpl(play, btn);
        }
    }
}

s32 ModItem_LoadName(u8 item, void* dest) {
    const ModItem* row = ModItem_Find(item);

    if (row == NULL) {
        return false;
    }
    if (!ModItem_LookLoad(item, MOD_ITEM_LOOK_NAME, dest)) {
        DmaMgr_RequestSync(dest, ModItem_StaticRom(row->nameTex), MOD_ITEM_NAME_TEX_SIZE);
    }
    return true;
}

// ModItem_Icon's icons, in RAM for the RDP to draw from: up to MOD_ITEM_ICONS, each a block of its own, and a new one
// never goes where this frame or the one before drew from (the RDP can still be drawing that frame while this one is
// built; the one before it is done). The pause menu's pouch slot and its equipping draw one item a frame (the same
// one: the item equipped is the slot's) while the world isn't drawn; anywhere else, whatever is in view draws its own
// (a pickup of a data-driven item, a give's hold-up, a shop's counter: src/kit/mod_shop.inc.c), each kept in its block
// while it's drawn every frame. An icon with no block free and none to be had (all MOD_ITEM_ICONS drawn from, or no room
// for another) is refused (NULL) and its caller draws none that frame.
//
// Each block (gModItemIcons[i], mod_item.h) is taken from the actors' heap only when an icon needs one and none drawn
// from two frames ago is there to reuse, from its top end (ZeldaArena_MallocR: an overlay a give or a shop loads while
// it's held lies below them), and given back by the row's frameInput two frames after the last draw from it (the RDP
// may still read the frame before): one icon in view costs one block, three cost three. A scene start forgets them (the
// actors' heap is new). In the pause menu (its overlay in the kaleido area, Player's out) nothing else can load, so one
// is taken whenever it fits; anywhere else only if the heap keeps the margin beside it (ModObjStream_MarginKept, the
// play test's floor), refused that frame otherwise (NULL). An arena block starts on a data cache line and is a whole
// number of them (16 bytes): a DMA's writes are taken out of the cache by whole lines (osInvalDCache), so nothing else
// may share one
u8* gModItemIcons[MOD_ITEM_ICONS];
static u16 sIconKey[MOD_ITEM_ICONS];   // The key of the icon each holds (an item's id, a blade's pause id): 0, none
static u32 sIconFrame[MOD_ITEM_ICONS]; // The frame each was last drawn from (the graphics context's count of frames)
// The graphics context they were drawn through, for frameInput's count (the game takes play->state.gfxCtx away while
// it updates the world: Play_Main)
static GraphicsContext* sIconGfx;

// Whether the pause menu's overlay is in the kaleido area (Player's out): the pause menu, the game over's and the
// save prompt's screens, while nothing of the world updates or loads
static s32 ModItem_PauseMenuIn(void) {
    return gKaleidoMgrCurOvl == &gKaleidoMgrOverlayTable[KALEIDO_OVL_KALEIDO_SCOPE];
}

// ModItem_IconTex's work, for `item`'s icon (its look's, if it has one: ITEM_NONE, none) or `tex`
static TexturePtr ModItem_IconIn(GraphicsContext* gfxCtx, u16 key, u8 item, const void* tex) {
    u32 frame = gfxCtx->gfxPoolIdx;
    s32 reuse = -1; // A block not drawn from this frame or the one before: the one drawn from longest ago
    s32 empty = -1; // A place with no block
    s32 i;

    sIconGfx = gfxCtx;
    // (The counts only go up: the graphics context is set up once, at boot)
    for (i = 0; i < MOD_ITEM_ICONS; i++) {
        if (gModItemIcons[i] == NULL) {
            if (empty < 0) {
                empty = i;
            }
        } else if (sIconKey[i] == key) {
            sIconFrame[i] = frame;
            return gModItemIcons[i];
        } else if (((frame - sIconFrame[i]) >= 2) &&
                   ((reuse < 0) || ((frame - sIconFrame[i]) > (frame - sIconFrame[reuse])))) {
            reuse = i;
        }
    }
    if (reuse < 0) {
        // A block of its own, if there's a place and room for one
        if (empty < 0) {
            return NULL;
        }
        gModItemIcons[empty] = ZeldaArena_MallocR(ICON_ITEM_TEX_SIZE);
        if (gModItemIcons[empty] == NULL) {
            return NULL;
        }
        if (!ModItem_PauseMenuIn() && !ModObjStream_MarginKept()) {
            ZeldaArena_Free(gModItemIcons[empty]);
            gModItemIcons[empty] = NULL;
            return NULL;
        }
        reuse = empty;
    }
    if (!ModItem_LookLoad(item, MOD_ITEM_LOOK_ICON, gModItemIcons[reuse])) {
        DmaMgr_RequestSync(gModItemIcons[reuse], ModItem_StaticRom(tex), ICON_ITEM_TEX_SIZE);
    }
    sIconKey[reuse] = key;
    sIconFrame[reuse] = frame;
    return gModItemIcons[reuse];
}

TexturePtr ModItem_IconTex(GraphicsContext* gfxCtx, u16 key, const void* tex) {
    return ModItem_IconIn(gfxCtx, key, ITEM_NONE, tex);
}

void ModItem_FrameInput(PlayState* play, Player* player, void* input) {
    u32 frame;
    s32 i;

    // Each given back two frames after the last draw from it (never while paused: Player's update, and this row, don't
    // run), counted by the graphics context it was drawn through (taken whenever a block was)
    for (i = 0; i < MOD_ITEM_ICONS; i++) {
        if (gModItemIcons[i] != NULL) {
            frame = sIconGfx->gfxPoolIdx;
            if ((frame - sIconFrame[i]) >= 2) {
                ZeldaArena_Free(gModItemIcons[i]);
                gModItemIcons[i] = NULL;
            }
        }
    }
}

void ModItem_OnSceneStart(PlayState* play) {
    // They went with the scene before's actors' heap: forgotten, never freed
    bzero(gModItemIcons, sizeof(gModItemIcons));
}

TexturePtr ModItem_Icon(GraphicsContext* gfxCtx, u8 item) {
    const ModItem* row = ModItem_Find(item);
    u32* tex;
    s32 stage;

    if (row == NULL) {
        return gItemIcons[item];
    }
    // Kept by its id and its stage: a stage's key is past every item's and blade's (MOD_ITEM_ICON_STAGE_KEY)
    tex = ModItem_IconNow(row, &stage);
    return ModItem_IconIn(gfxCtx, MOD_ITEM_ICON_STAGE_KEY(item, stage), item, tex);
}

s32 ModItem_FormCanUse(s32 form, u8 item) {
    const ModItem* row = ModItem_Find(item);

    if (row != NULL) {
        return (row->forms >> form) & 1;
    }
    return gPlayerFormItemRestrictions[form][item];
}

static s32 ModItem_LinkCanUseRow(PlayState* play, const ModItem* row) {
    return ModLink_CanAct(play, ((row->isOn != NULL) && row->isOn()) ? row->stop : row->start);
}

s32 ModItem_LinkCanUse(PlayState* play, u8 item) {
    const ModItem* row = ModItem_Find(item);

    return (row != NULL) && ModItem_LinkCanUseRow(play, row);
}

s32 ModItem_IsOn(u8 item) {
    const ModItem* row = ModItem_Find(item);

    return (row != NULL) && (row->isOn != NULL) && row->isOn();
}

s32 ModItem_Press(PlayState* play, Player* player, s32 btn) {
    u8 item = GET_CUR_FORM_BTN_ITEM(btn);
    const ModItem* row = ModItem_Find(item);

    // The boss fight's rules first (the kit's, from the item's line in the ability registry), unless it's on: its
    // button turns it off
    if (((row == NULL) || (row->isOn == NULL) || !row->isOn()) && !ModBoss_TryUse(play, MOD_ABILITY_ITEM, item)) {
        return false;
    }
    if (row == NULL) {
        return false;
    }
    // Where it can be used, then what it needs of Link (unless it tests that itself, when it acts)
    if (((row->here != NULL) && !row->here(play)) ||
        (!(row->press & MOD_ITEM_ASKS_LATER) && !ModItem_LinkCanUseRow(play, row))) {
        Audio_PlaySfx(NA_SE_SY_ERROR);
        return false;
    }
    if (row->use(play, player, btn) && (row->press & MOD_ITEM_EMPTIES_HANDS)) {
        return true;
    }
    return false;
}

s32 ModItem_PressedOwn(PlayState* play, u8 item) {
    // EQUIP_SLOT_C_LEFT's button and on
    static const u16 sCButtons[] = { BTN_CLEFT, BTN_CDOWN, BTN_CRIGHT };
    s32 i;

    if (!ModItem_IsOn(item)) {
        return false;
    }
    // The first C button it's on that was pressed
    for (i = 0; i < ARRAY_COUNT(sCButtons); i++) {
        // (A C button's item, as GET_CUR_FORM_BTN_ITEM has it: every form's C buttons are kept in the first's)
        if ((BUTTON_ITEM_EQUIP(0, EQUIP_SLOT_C_LEFT + i) == item) &&
            ModInput_Pressed(MODINPUT_OWNER_NONE, sCButtons[i])) {
            break;
        }
    }
    if (i == ARRAY_COUNT(sCButtons)) {
        return false;
    }
    // Nobody else acts on it, Player included (he'd turn it on again). Then the press as Player's would go: it's on,
    // so no fight rule is asked, only its stop path
    ModInput_Consume(sCButtons[i], MODINPUT_OWNER_NONE);
    ModItem_Press(play, GET_PLAYER(play), EQUIP_SLOT_C_LEFT + i);
    return true;
}
