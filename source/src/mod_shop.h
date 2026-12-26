#ifndef MOD_SHOP_H
#define MOD_SHOP_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_talk.h"

struct Actor;
struct PlayState;

/**
 * Mod: a counter shop on the kit's conversations (6.4). A shopkeeper's stock is a table in its own data, ModShopItem,
 * one item a line: what it is (a GI_* of the game's, or one of the mod's items), its price, its box (what it is and its
 * price, then "I'll buy it", "Something else", "No thanks": tools/kit.py new-text --choices), whether it's sold once
 * (a place flag) and when it's on offer (a ModCond). The shop fills the shopkeeper's conversation table (ModTalk,
 * src/mod_talk.h) with its lines:
 *
 *     welcome -> the first item on offer's box: I'll buy it -> PAY its price -> GIVE it -> FLAG it sold -> thanks
 *                                               |            \-> "you can't carry it"    \-> "not enough rupees"
 *                                               Something else -> the next item on offer's box (round again)
 *                                               No thanks -> the end
 *
 * and every frame, before the conversation runs, says where each answer goes: an item sold once (its flag set) or
 * whose test doesn't hold isn't offered (nothing on offer: "sold out"), and "I'll buy it" goes to "you can't carry it"
 * when Link has no room for it: a full quiver, bomb bag, nut or stick bag, no empty bottle for what goes in one, a full
 * wallet for rupees, one of the mod's items he has (the game's shops ask the same before a sale: EnGirlA's tests). Its
 * rupees are paid with the kit's PAY (the HUD's accumulator counted), then the item handed over with its GIVE: a game
 * item held up with its fanfare and its own text, one of the mod's given at once (ModItem_Give) with the small fanfare.
 * The items on offer stand on its counter: a game item's get-item model (its object asked for, ModObject_Request, as
 * the game's shops load theirs), one of the mod's its icon (the item registry's, ModItem_Icon: two of the mod's items
 * a frame, for every caller together; one past them is left off the counter while they're drawn).
 *
 * The game's own shops aren't used: each is its shopkeeper's code with a shelf, a cursor and a camera of its own over a
 * table of the game's (EnGirlA's sShopItemEntries), which has no line for anything of the mod's. Its text can't be
 * built at run time (the game reads its messages from the ROM's table), so each item has a box of its own and the
 * shopkeeper offers them one at a time, as the game's shelves show one at a time, rather than a menu listing them all:
 * a menu would be a message to keep in step with the stock by hand, and couldn't leave out what's sold out.
 *
 * It's an overlay kit (docs/how-it-works.md, "Memory"): src/kit/mod_shop.inc.c, static functions the shopkeeper
 * includes once, after its own header and the conversation kit (src/kit/mod_talk.inc.c). A shopkeeper starts from
 * tools/kit.py new-actor --kind npc --shop (docs/adding-things.md, "A shopkeeper").
 *
 * The functions (src/kit/mod_shop.inc.c):
 * - s32 ModShop_Init(ModShop* shop, ModTalkLine* lines, s32 first, const ModShopItem* stock, s32 count,
 *   const ModShopTexts* texts, const ModCond* conds, ModFlag* flags): from Init. Fills `lines` (the actor's
 *   conversation table, writable: the kit reads it every frame) from `first`, MODSHOP_LINES(count) of them; its items'
 *   `once` and `cond` are places in the actor's ModFlag and ModCond lists, the same it gives ModTalk_Init (`conds`
 *   NULL: no item with a `cond` is ever on offer, as a schedule line's never holds). The line its conversation starts
 *   at (its welcome): ModTalk_Update's `start`, or a line of the actor's own goes there.
 * - void ModShop_Update(ModShop* shop, struct PlayState* play, ModTalk* talk): every frame from its update, before
 *   ModTalk_Update: what's on offer, where each answer goes, and the counter's objects asked for.
 * - void ModShop_Draw(ModShop* shop, struct PlayState* play, struct Actor* actor, Vec3f* at, s16 yaw): from Draw: the
 *   items on offer in a row on its counter (`at`: the middle of the counter's top; the row across `yaw`, the way the
 *   counter faces), each turning, the one it's offering faster.
 */

// The most items a shop's stock can have (a bit each: ModShop's `offered`)
#define MODSHOP_STOCK_MAX 8
// An item's `once` or `cond`: none (sold every time; always on offer)
#define MODSHOP_NONE 0xFF
// The lines the shop fills: its own five (welcome, can't carry, not enough, thanks, sold out), then four an item (its
// box, its price, it given, its flag)
#define MODSHOP_LINE_WELCOME 0
#define MODSHOP_LINE_NO_ROOM 1
#define MODSHOP_LINE_NO_MONEY 2
#define MODSHOP_LINE_THANKS 3
#define MODSHOP_LINE_SOLD_OUT 4
#define MODSHOP_LINE_ITEMS 5
#define MODSHOP_ITEM_LINES 4
#define MODSHOP_LINES(count) (MODSHOP_LINE_ITEMS + (MODSHOP_ITEM_LINES * (count)))
// An item's box's choices, in this order (new-text --choices: three, the box's last lines)
#define MODSHOP_CHOICE_BUY 0
#define MODSHOP_CHOICE_NEXT 1
#define MODSHOP_CHOICE_LEAVE 2

typedef struct ModShopItem {
    /* 0x0 */ s16 item;   // A GI_* of the game's (held up with its fanfare and text), or ITEM_MOD_* (given at once)
    /* 0x2 */ s16 price;  // Rupees
    /* 0x4 */ u16 text;   // Its box: what it is and its price, then "I'll buy it", "Something else", "No thanks"
    /* 0x6 */ u8 once;    // A place in the actor's ModFlag list: set as it's sold, then it's gone (a place flag's keep
                          // row: once ever; a cycle row: once a cycle). MODSHOP_NONE: sold every time
    /* 0x7 */ u8 cond;    // A place in its ModCond list: on offer only while it holds. MODSHOP_NONE: always
    /* 0x8 */ s16 object; // The object its get-item model on the counter is in (OBJECT_GI_*: z_player.c's get-item
                          // table has each GI_*'s, tools/check_shops.py compares); 0: none. One of the mod's items
                          // shows its icon (0, GID_NONE)
    /* 0xA */ s8 drawId;  // That model (GID_*), GID_NONE for none
} ModShopItem; // size = 0xC

// The shopkeeper's own boxes (plain ones, tools/kit.py new-text)
typedef struct ModShopTexts {
    /* 0x0 */ u16 welcome; // Its first box, going on to the first item on offer
    /* 0x2 */ u16 noRoom;  // Link can't carry the item: back to its box
    /* 0x4 */ u16 noMoney; // Not enough rupees: back to its box
    /* 0x6 */ u16 thanks;  // After an item's handed over: the end
    /* 0x8 */ u16 soldOut; // Nothing on offer: the end
} ModShopTexts; // size = 0xA

typedef struct ModShop {
    /* 0x00 */ ModTalkLine* lines; // The actor's conversation table, MODSHOP_LINES(count) of it from `first`
    /* 0x04 */ const ModShopItem* stock;
    /* 0x08 */ const ModCond* conds;
    /* 0x0C */ ModFlag* flags;
    /* 0x10 */ u8 count;   // Its items
    /* 0x11 */ u8 first;   // Its lines' first place in the table (its welcome)
    /* 0x12 */ u8 item;    // The item it's offering, or offered last (MODSHOP_NONE: none yet)
    /* 0x13 */ u8 offered; // The items on offer, a bit each
    /* 0x14 */ s16 spin;   // Its counter's items' turn (the one it's offering three times as fast)
    /* 0x16 */ u8 talking; // A conversation is on
} ModShop; // size = 0x18

// The item it's offering in the conversation (a place in its stock), MODSHOP_NONE while it's offering none
#define ModShop_Item(shop) ((shop)->talking ? (shop)->item : MODSHOP_NONE)
// Whether an item (a place in its stock) is on offer now (its test holds, not sold)
#define ModShop_Offered(shop, i) (((shop)->offered >> (i)) & 1)

#endif
