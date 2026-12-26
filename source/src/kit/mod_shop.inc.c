/*
 * File: mod_shop.inc.c
 * Description: Mod - a counter shop (src/mod_shop.h): a stock list run as lines of the shopkeeper's conversation
 *
 * An overlay kit: static functions a shopkeeper includes once, after its own header, the give kit and the conversation
 * kit (`#include "kit/mod_give.inc.c"`, `#include "kit/mod_talk.inc.c"`, then `#include "kit/mod_shop.inc.c"`), so they're compiled into its overlay and
 * loaded only while it lives (two overlays never define one symbol: every overlay is linked into the same ELF). The
 * code segment has none of it (docs/how-it-works.md, "Memory").
 *
 * The selling is the conversation kit's own lines (src/kit/mod_talk.inc.c): an ASK for an item's box, PAY for its
 * price (the HUD's accumulator counted), GIVE for the item (a game item held up with its fanfare as its box closes, the
 * talk taken up again for the thanks; one of the mod's held up by the give kit the same way, src/mod_give.h), FLAG for an item sold once. What the shop adds
 * is where each answer goes, worked out every frame before the conversation runs (the kit reads its table every frame):
 * which items are on offer, and whether Link can carry the one he's buying. Its counter draws what's on offer, the game's
 * items with their get-item models, as the game's shops do (EnGirlA: GetItem_Draw, their objects in the scene's list).
 */

#include "global.h"
#include "mod_shop.h"
#ifndef MODGIVE_KIT
#error "the shop kit needs the give kit first: #include \"kit/mod_give.inc.c\" before kit/mod_talk.inc.c"
#endif
#include "mod_item.h"
#include "z64draw.h"

// A line of the shop's: one of its own (MODSHOP_LINE_*), or an item's box (its PAY, GIVE and FLAG after it)
#define MODSHOP_LINE(shop, n) ((shop)->first + (n))
#define MODSHOP_OFFER(shop, i) ((shop)->first + MODSHOP_LINE_ITEMS + (MODSHOP_ITEM_LINES * (i)))
// The counter: its items this far apart, over its top, at a get-item model's size on the game's shelves (EnGirlA's
// 0.25), turning this much a frame (the one it's offering three times as fast)
#define MODSHOP_SPACING 32.0f
#define MODSHOP_LIFT 8.0f
#define MODSHOP_MODEL_SCALE 0.25f
#define MODSHOP_SPIN 0x180

/**
 * Whether Link has room for `item` (a GI_* of the game's, or one of the mod's), as the game's shops ask before a sale
 * (EnGirlA's tests): room in the quiver, the bomb bag, the nut and stick bags (and the bag or quiver at all), an empty
 * bottle for what goes in one, room in the wallet for rupees, and one of the mod's items he hasn't got (the registry
 * gives one of each). Anything else he can always take; a mask or anything he keeps one of is an item sold once
 */
static s32 ModShop_CanCarry(s32 item) {
    if (MOD_ITEM_IS_OWN_ID(item)) {
        return !ModItem_Owned(item);
    }
    if ((item >= GI_RUPEE_GREEN) && (item <= GI_RUPEE_HUGE)) {
        return gSaveContext.save.saveInfo.playerData.rupees < CUR_CAPACITY(UPG_WALLET);
    }
    if ((item >= GI_BOMBS_1) && (item <= GI_BOMBS_30)) {
        return (CUR_UPG_VALUE(UPG_BOMB_BAG) != 0) && (AMMO(ITEM_BOMB) < CUR_CAPACITY(UPG_BOMB_BAG));
    }
    if ((item == GI_BOMBCHUS_1) || (item == GI_BOMBCHUS_5) || (item == GI_BOMBCHUS_10) || (item == GI_BOMBCHUS_20)) {
        return (CUR_UPG_VALUE(UPG_BOMB_BAG) != 0) && (AMMO(ITEM_BOMBCHU) < CUR_CAPACITY(UPG_BOMB_BAG));
    }
    if ((item >= GI_ARROWS_10) && (item <= GI_ARROWS_50)) {
        return (CUR_UPG_VALUE(UPG_QUIVER) != 0) && (AMMO(ITEM_BOW) < CUR_CAPACITY(UPG_QUIVER));
    }
    if ((item >= GI_DEKU_NUTS_1) && (item <= GI_DEKU_NUTS_10)) {
        return (CUR_CAPACITY(UPG_DEKU_NUTS) == 0) || (AMMO(ITEM_DEKU_NUT) < CUR_CAPACITY(UPG_DEKU_NUTS));
    }
    if (item == GI_DEKU_STICKS_1) {
        return (CUR_CAPACITY(UPG_DEKU_STICKS) == 0) || (AMMO(ITEM_DEKU_STICK) < CUR_CAPACITY(UPG_DEKU_STICKS));
    }
    if (((item >= GI_POTION_RED) && (item <= GI_FAIRY)) || ((item >= GI_FISH) && (item <= GI_MUSHROOM)) ||
        (item == GI_SEAHORSE) || ((item >= GI_CHATEAU) && (item <= GI_SEAHORSE_CAUGHT))) {
        return Inventory_HasEmptyBottle();
    }
    return true;
}

/**
 * A box of the shopkeeper's own: `text`, then `next`
 */
static void ModShop_Say(ModTalkLine* line, u16 text, s32 next) {
    line->what = MODTALK_SAY;
    line->text = text;
    line->next[0] = next;
}

static s32 ModShop_Init(ModShop* shop, ModTalkLine* lines, s32 first, const ModShopItem* stock, s32 count,
                        const ModShopTexts* texts, const ModCond* conds, ModFlag* flags) {
    ModTalkLine* line;
    s32 offer;
    s32 i;

    bzero(shop, sizeof(ModShop));
    count = CLAMP(count, 0, MODSHOP_STOCK_MAX);
    shop->lines = lines;
    shop->stock = stock;
    shop->conds = conds;
    shop->flags = flags;
    shop->count = count;
    shop->first = first;
    shop->item = MODSHOP_NONE;
    bzero(&lines[first], MODSHOP_LINES(count) * sizeof(ModTalkLine));
    // Its own boxes (where the welcome, "can't carry" and "not enough" go on to is ModShop_Update's, every frame)
    ModShop_Say(&lines[MODSHOP_LINE(shop, MODSHOP_LINE_WELCOME)], texts->welcome,
                MODSHOP_LINE(shop, MODSHOP_LINE_SOLD_OUT));
    ModShop_Say(&lines[MODSHOP_LINE(shop, MODSHOP_LINE_NO_ROOM)], texts->noRoom,
                MODSHOP_LINE(shop, MODSHOP_LINE_SOLD_OUT));
    ModShop_Say(&lines[MODSHOP_LINE(shop, MODSHOP_LINE_NO_MONEY)], texts->noMoney,
                MODSHOP_LINE(shop, MODSHOP_LINE_SOLD_OUT));
    ModShop_Say(&lines[MODSHOP_LINE(shop, MODSHOP_LINE_THANKS)], texts->thanks, MODTALK_DONE);
    ModShop_Say(&lines[MODSHOP_LINE(shop, MODSHOP_LINE_SOLD_OUT)], texts->soldOut, MODTALK_DONE);
    for (i = 0; i < count; i++) {
        offer = MODSHOP_OFFER(shop, i);
        line = &lines[offer];
        // Its box: "I'll buy it" (paid for, or ModShop_Update's "can't carry"), "Something else" (the next on offer,
        // ModShop_Update's), "No thanks" (the end)
        line[0].what = MODTALK_ASK;
        line[0].text = stock[i].text;
        line[0].next[MODSHOP_CHOICE_BUY] = offer + 1;
        line[0].next[MODSHOP_CHOICE_NEXT] = offer;
        line[0].next[MODSHOP_CHOICE_LEAVE] = MODTALK_DONE;
        // Its price: paid, it's handed over; not enough, "not enough rupees"
        line[1].what = MODTALK_PAY;
        line[1].price = stock[i].price;
        line[1].next[0] = offer + 2;
        line[1].next[1] = MODSHOP_LINE(shop, MODSHOP_LINE_NO_MONEY);
        // It, handed over; then sold (an item sold once: its flag set as Link has it) and the thanks
        line[2].what = MODTALK_GIVE;
        line[2].item = stock[i].item;
        line[2].next[0] = (stock[i].once != MODSHOP_NONE) ? offer + 3 : MODSHOP_LINE(shop, MODSHOP_LINE_THANKS);
        if (stock[i].once != MODSHOP_NONE) {
            line[3].what = MODTALK_FLAG;
            line[3].flag = stock[i].once;
            line[3].next[0] = MODSHOP_LINE(shop, MODSHOP_LINE_THANKS);
        }
    }
    return MODSHOP_LINE(shop, MODSHOP_LINE_WELCOME);
}

static void ModShop_Update(ModShop* shop, PlayState* play, ModTalk* talk) {
    ModTalkLine* lines = shop->lines;
    const ModShopItem* stock = shop->stock;
    s32 offered = 0;
    s32 first = -1;
    s32 offer;
    s32 back;
    s32 next;
    s32 i;
    s32 j;

    // Only here, never in Draw: a time stop freezes it with the shopkeeper
    shop->spin += MODSHOP_SPIN;
    shop->talking = ModTalk_On(talk);
    // The item the conversation's on: the one whose lines it's at (kept through "can't carry" and "not enough")
    if (shop->talking && (talk->line >= MODSHOP_OFFER(shop, 0)) && (talk->line < MODSHOP_OFFER(shop, shop->count))) {
        shop->item = (talk->line - MODSHOP_OFFER(shop, 0)) / MODSHOP_ITEM_LINES;
    }
    // On offer: its test holds (none holds with no ModCond list given, as the schedule kit's) and it isn't sold. Its
    // model's object asked for, as the game's shops have theirs in the scene's object list (ModObject_Request: at the
    // end of the list, and asked again after a room's change)
    for (i = 0; i < shop->count; i++) {
        if (((stock[i].cond == MODSHOP_NONE) ||
             ((shop->conds != NULL) && ModCond_Check(&shop->conds[stock[i].cond], play))) &&
            ((stock[i].once == MODSHOP_NONE) || !ModFlag_Get(play, &shop->flags[stock[i].once]))) {
            offered |= 1 << i;
            if (first < 0) {
                first = i;
            }
            if ((stock[i].object > 0) && !MOD_ITEM_IS_OWN_ID(stock[i].item)) {
                ModObject_Request(play, stock[i].object);
            }
        }
    }
    shop->offered = offered;
    for (i = 0; i < shop->count; i++) {
        offer = MODSHOP_OFFER(shop, i);
        // "I'll buy it": its price, or "can't carry" when Link has no room for it
        lines[offer].next[MODSHOP_CHOICE_BUY] =
            ModShop_CanCarry(stock[i].item) ? (offer + 1) : MODSHOP_LINE(shop, MODSHOP_LINE_NO_ROOM);
        // "Something else": the next item on offer after it, round again (itself if it's the only one)
        next = MODSHOP_LINE(shop, MODSHOP_LINE_SOLD_OUT);
        for (j = 1; j <= shop->count; j++) {
            if ((offered >> ((i + j) % shop->count)) & 1) {
                next = MODSHOP_OFFER(shop, (i + j) % shop->count);
                break;
            }
        }
        lines[offer].next[MODSHOP_CHOICE_NEXT] = next;
    }
    // The welcome: the first item on offer, or "sold out"; "can't carry" and "not enough": back to the item's box while
    // it's still on offer
    lines[MODSHOP_LINE(shop, MODSHOP_LINE_WELCOME)].next[0] =
        (first >= 0) ? MODSHOP_OFFER(shop, first) : MODSHOP_LINE(shop, MODSHOP_LINE_SOLD_OUT);
    back = ((shop->item != MODSHOP_NONE) && ((offered >> shop->item) & 1))
               ? MODSHOP_OFFER(shop, shop->item)
               : lines[MODSHOP_LINE(shop, MODSHOP_LINE_WELCOME)].next[0];
    lines[MODSHOP_LINE(shop, MODSHOP_LINE_NO_ROOM)].next[0] = back;
    lines[MODSHOP_LINE(shop, MODSHOP_LINE_NO_MONEY)].next[0] = back;
}

static void ModShop_Draw(ModShop* shop, PlayState* play, Actor* actor, Vec3f* at, s16 yaw) {
    const ModShopItem* stock;
    Vec3f pos;
    f32 across;
    f32 s = Math_SinS(yaw);
    f32 c = Math_CosS(yaw);
    s32 count = 0;
    s32 slot;
    s32 k = 0;
    s32 i;

    for (i = 0; i < shop->count; i++) {
        count += (shop->offered >> i) & 1;
    }
    OPEN_DISPS(play->state.gfxCtx);

    for (i = 0; i < shop->count; i++) {
        if (!((shop->offered >> i) & 1)) {
            continue;
        }
        stock = &shop->stock[i];
        // In a row along the counter, across the way it faces (its +x, turned), the middle of the row at `at`
        across = (k - ((count - 1) * 0.5f)) * MODSHOP_SPACING;
        k++;
        pos.x = at->x + (across * c);
        pos.y = at->y + MODSHOP_LIFT;
        pos.z = at->z - (across * s);
        if (MOD_ITEM_IS_OWN_ID(stock->item)) {
            ModGive_DrawIcon(play, stock->item, &pos);
            continue;
        }
        if ((stock->drawId < 0) || (stock->object <= 0)) {
            continue;
        }
        slot = Object_GetSlot(&play->objectCtx, stock->object);
        if ((slot <= OBJECT_SLOT_NONE) || !Object_IsLoaded(&play->objectCtx, slot)) {
            continue;
        }
        // Its get-item model, from its object at segment 6 (the display list's and the CPU's, for what it reads there)
        gSPSegment(POLY_OPA_DISP++, 0x06, play->objectCtx.slots[slot].segment);
        gSPSegment(POLY_XLU_DISP++, 0x06, play->objectCtx.slots[slot].segment);
        gSegments[0x06] = OS_K0_TO_PHYSICAL(play->objectCtx.slots[slot].segment);
        Matrix_Translate(pos.x, pos.y, pos.z, MTXMODE_NEW);
        Matrix_RotateYS(yaw + ((ModShop_Item(shop) == i) ? (shop->spin * 3) : shop->spin), MTXMODE_APPLY);
        Matrix_Scale(MODSHOP_MODEL_SCALE, MODSHOP_MODEL_SCALE, MODSHOP_MODEL_SCALE, MTXMODE_APPLY);
        GetItem_Draw(play, stock->drawId);
    }
    // Segment 6 back to its own object's, as Actor_Draw set it
    gSPSegment(POLY_OPA_DISP++, 0x06, play->objectCtx.slots[actor->objectSlot].segment);
    gSPSegment(POLY_XLU_DISP++, 0x06, play->objectCtx.slots[actor->objectSlot].segment);
    Actor_SetObjectDependency(play, actor);

    CLOSE_DISPS(play->state.gfxCtx);
}
