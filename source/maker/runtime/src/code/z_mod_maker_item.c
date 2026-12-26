/*
 * File: z_mod_maker_item.c
 * Description: Mod: the Zelda maker's items (see mod_maker_item.h): pouch items of the item registry's whose name, icon
 * and use are a project's records (their icons in the blob table, mod_maker.h).
 *
 * Part of the code segment because the item registry calls it (its lines' C buttons, its looks: the pause menu, the
 * interface and a give's hold-up ask for a maker item's icon and name), and so does the ability registry (its asked
 * lines: a boss's rules read a maker item's flags). It holds nothing in RAM but the mask worn: a record is read from the
 * pool each time it's asked for (a press, an icon or a name not read in yet, a line asked), and a glyph of the game's
 * font a piece at a time. A shot's flight is its own actor's (En_Maker_Shot), loaded only while one is out.
 */

#include "global.h"
#include "mod_maker_item.h"
#include "mod_item.h"
#include "mod_ability.h"
#include "mod_boss.h"
#include "mod_link.h"
#include "mod_input.h"
#include "mod_scene.h"
#include "sys_cmpdma.h"

// The lines new-item wrote for the slots are one after another (maker/runtime/parts/items.py runs it for each in
// turn), and the record is makerkit's (maker/makerkit/parts/items.py). (Named typedefs, as z_mod_maker.c's: IDO's
// static_assert names one by its line, which a header's may share)
typedef char sModMakerItemIdsInRun[(ITEM_MOD_MAKER_29 == ITEM_MOD_MAKER_0 + MOD_MAKER_ITEM_SLOTS - 1) ? 1 : -1];
typedef char sModMakerItemSlotsInParams[(MOD_MAKER_ITEM_SLOTS <= (1 << MOD_MAKER_ITEM_SLOT_BITS)) ? 1 : -1];
// (A pickup's params: its slot, its once flag's kind (3 bits) and id (7: every maker flag's number), in 15 bits)
typedef char sModMakerItemParamsFit[((MOD_MAKER_ITEM_SLOT_BITS + 3 + 7 <= 15) && (MOD_MAKER_FLAGS <= 0x80)) ? 1 : -1];
typedef char sModMakerItemRecSize[(sizeof(ModMakerItemRec) == 0x4C) ? 1 : -1];

// The mask worn (MOD_MAKER_ITEM_USE_MASK): its slot plus one (0: none), and its power (read from its record as it's
// put on). One at a time: another of the maker's replaces it, and one of the game's (or a form) takes it off
static u8 sMaskOn;
static u8 sMaskPower;

// A guard on (MOD_MAKER_ITEM_USE_GUARD): the frames it has left, counted by the module's frameInput
static s16 sGuard;
// A hover's frames left in the air (MOD_MAKER_ITEM_POWER_HOVER): full again on his feet
static u8 sHover;
// Magic paid for a use (ModMakerItem_Pay): the frames its meter still flashes, then it's let go (Magic_Reset: until
// then nothing else can take any, as the game's own weapons that take it let it go when they're done)
static u8 sPaid;
#define MOD_MAKER_ITEM_PAID_FRAMES 10
// The spot a return item marked (MOD_MAKER_ITEM_USE_RETURN), one for all of them, until it's gone back to
static u8 sMarkOn;
static RespawnData sMark;
#define MOD_MAKER_ITEM_MARK_SPARKLE 6 // Frames between its sparkles, seen from its own room

// What each use can do (its line's flags in the ability registry, mod_ability.h), and a mask's power's besides
static const u32 sUseCan[MOD_MAKER_ITEM_USE_MAX] = {
    0,                                                 // _NONE
    MOD_CAN_HEAL,                                      // _HEAL
    MOD_CAN_RESTORE_MAGIC,                             // _MAGIC
    0,                                                 // _RUPEES
    0,                                                 // _FLAG
    MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR,                // _SHOT
    MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR | MOD_CAN_BURN, // _FIRE
    MOD_CAN_DAMAGE,                                    // _SWING
    MOD_IS_MASK,                                       // _MASK
    MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR,                // _THROW
    MOD_CAN_DAMAGE | MOD_CAN_EXPLODE,                  // _SMASH (it breaks what a bomb does)
    MOD_CAN_GUARD,                                     // _GUARD
    MOD_CAN_TELEPORT | MOD_CAN_TRAVEL,                 // _RETURN
};
static const u32 sElementCan[MOD_MAKER_ITEM_ELEMENT_MAX] = {
    0,            // _NONE
    MOD_CAN_BURN, // _FIRE
    MOD_CAN_STUN, // _ICE
    0,            // _LIGHT
    MOD_CAN_STUN, // _STUN
};
static const u32 sPowerCan[MOD_MAKER_ITEM_POWER_MAX] = {
    0,                 // _NONE
    MOD_CAN_MOVE_FAR,  // _RUN
    MOD_CAN_JUMP_HIGH, // _JUMP
    0,                 // _FALL
    MOD_CAN_FLY,       // _HOVER
    MOD_CAN_FLY,       // _GLIDE
};

// The game's message font: its widths (z_message_nes.c) and its glyphs (nes_font_static, FONT_CHAR_TEX_SIZE each, I4
// 16x16, from ' ')
extern f32 sNESFontWidths[];

// A glyph read in from the ROM: whole cache lines inside a bigger buffer, so the lines the DMA invalidates hold nothing
// else (as z_mod_maker.c's bounce buffer)
static u64 sGlyph[(FONT_CHAR_TEX_SIZE + 0x10) / sizeof(u64)];

/**
 * A maker item's name drawn into the pause menu's name panel (128x16 IA4: 3 bits of grey and 1 of alpha a pixel, the
 * left one in the high nibble), in the game's own message font at its own size, in the middle: as many of its
 * characters as fit MOD_MAKER_ITEM_NAME_WIDTH (makerkit refuses a wider one)
 */
static void ModMakerItem_DrawName(const char* name, u8* dest) {
    u8* glyph = (u8*)(((uintptr_t)sGlyph + 0xF) & ~0xF);
    f32 width = 0.0f;
    f32 pen;
    s32 i;
    s32 c;
    s32 x;
    s32 y;
    s32 px;
    s32 v;
    u8* at;

    bzero(dest, MOD_ITEM_NAME_TEX_SIZE);
    for (i = 0; (i < MOD_MAKER_ITEM_NAME_MAX) && (name[i] != '\0'); i++) {
        c = (u8)name[i];
        if ((c < ' ') || (c > '~')) {
            break;
        }
        width += sNESFontWidths[c - ' '];
    }
    pen = (width < MOD_MAKER_ITEM_NAME_WIDTH) ? (MOD_MAKER_ITEM_NAME_WIDTH - width) / 2 : 0.0f;
    for (i = 0; (i < MOD_MAKER_ITEM_NAME_MAX) && (name[i] != '\0'); i++) {
        c = (u8)name[i];
        if ((c < ' ') || (c > '~')) {
            break;
        }
        x = (s32)pen;
        pen += sNESFontWidths[c - ' '];
        if (c == ' ') {
            continue;
        }
        if (pen > MOD_MAKER_ITEM_NAME_WIDTH + 2.0f) {
            break;
        }
        DmaMgr_RequestSync(glyph, SEGMENT_ROM_START_OFFSET(nes_font_static, (c - ' ') * FONT_CHAR_TEX_SIZE),
                           FONT_CHAR_TEX_SIZE);
        for (y = 0; y < FONT_CHAR_TEX_HEIGHT; y++) {
            for (px = 0; (px < FONT_CHAR_TEX_WIDTH) && (x + px < MOD_MAKER_ITEM_NAME_WIDTH); px++) {
                // I4: the left pixel in the high nibble. A faint one (the font's edge) is left out: IA4's alpha is a bit
                v = (glyph[y * (FONT_CHAR_TEX_WIDTH / 2) + (px >> 1)] >> ((px & 1) ? 0 : 4)) & 0xF;
                if (v < 4) {
                    continue;
                }
                v = (v & 0xE) | 1;
                at = &dest[y * (MOD_MAKER_ITEM_NAME_WIDTH / 2) + ((x + px) >> 1)];
                if ((x + px) & 1) {
                    if (v > (*at & 0xF)) {
                        *at = (*at & 0xF0) | v;
                    }
                } else if (v > (*at >> 4)) {
                    *at = (*at & 0x0F) | (v << 4);
                }
            }
        }
    }
    // Drawn by the RDP from RAM: out of the data cache
    osWritebackDCache(dest, MOD_ITEM_NAME_TEX_SIZE);
}

s32 ModMakerItem_Look(u8 item, s32 what, void* dest) {
    ModMakerItemRec rec;
    s32 slot = item - ITEM_MOD_MAKER_0;
    uintptr_t rom;
    u32 any = 0;
    s32 i;

    if ((slot < 0) || (slot >= MOD_MAKER_ITEM_SLOTS) ||
        !ModMaker_Record(MOD_MAKER_TABLE_ITEMS, slot, &rec, sizeof(ModMakerItemRec))) {
        return false;
    }
    if (what == MOD_ITEM_LOOK_NAME) {
        if (rec.name[0] == '\0') {
            return false;
        }
        rec.name[MOD_MAKER_ITEM_NAME_MAX] = '\0';
        ModMakerItem_DrawName(rec.name, dest);
        return true;
    }
    if (what != MOD_ITEM_LOOK_ICON) {
        return false;
    }
    switch (rec.iconKind) {
        case MOD_MAKER_ITEM_ICON_BLOB:
            // Straight from the pool into the buffer (16-byte aligned in the ROM, 8 in RAM: the PI's DMA)
            rom = ModMaker_BlobRom(rec.icon, ICON_ITEM_TEX_SIZE);
            if ((rom == 0) || (rec.icon & 0xF)) {
                return false;
            }
            DmaMgr_RequestSync(dest, rom, ICON_ITEM_TEX_SIZE);
            return true;

        case MOD_MAKER_ITEM_ICON_GAME:
            // One of the game's C button items' (the interface's own archive, as it loads a C button's icon)
            if (rec.gameIcon > ITEM_MASK_GIANT) {
                return false;
            }
            CmpDma_LoadFile(SEGMENT_ROM_START(icon_item_static_yar), rec.gameIcon, dest, ICON_ITEM_TEX_SIZE);
            osWritebackDCache(dest, ICON_ITEM_TEX_SIZE);
            return true;

        case MOD_MAKER_ITEM_ICON_FILLED:
            // Another game's, from its place in the project's file for them: all clear until it's filled in
            if ((rec.icon == 0) || (rec.icon & 0xF)) {
                return false;
            }
            DmaMgr_RequestSync(dest, rec.icon, ICON_ITEM_TEX_SIZE);
            for (i = 0; i < (s32)(ICON_ITEM_TEX_SIZE / sizeof(u32)); i++) {
                any |= ((u32*)dest)[i];
            }
            return any != 0;

        default:
            return false;
    }
}

s32 ModMakerItem_Ability(u8 kind, u8 id, ModAbility* line) {
    ModMakerItemRec rec;
    s32 slot = id - ITEM_MOD_MAKER_0;

    if ((kind != MOD_ABILITY_ITEM) || (slot < 0) || (slot >= MOD_MAKER_ITEM_SLOTS) ||
        !ModMaker_Record(MOD_MAKER_TABLE_ITEMS, slot, &rec, sizeof(ModMakerItemRec)) ||
        (rec.use >= MOD_MAKER_ITEM_USE_MAX)) {
        return false;
    }
    line->flags = sUseCan[rec.use];
    if ((rec.use == MOD_MAKER_ITEM_USE_MASK) && (rec.power < MOD_MAKER_ITEM_POWER_MAX)) {
        line->flags |= sPowerCan[rec.power];
    }
    if (rec.element < MOD_MAKER_ITEM_ELEMENT_MAX) {
        line->flags |= sElementCan[rec.element];
    }
    // (The registry keeps it to a rule that fits: limited only for a heal or magic)
    line->inFight = (rec.fight == MOD_FIGHT_DEFAULT) ? MOD_FIGHT_ALLOWED : rec.fight;
    return true;
}

// How many of the maker's shots are out (En_Maker_Shot, each a press's)
static s32 ModMakerItem_ShotsOut(PlayState* play) {
    Actor* actor;
    s32 n = 0;

    for (actor = play->actorCtx.actorLists[ACTORCAT_ITEMACTION].first; actor != NULL; actor = actor->next) {
        if (actor->id == ACTOR_EN_MAKER_SHOT) {
            n++;
        }
    }
    return n;
}

/**
 * The magic one use of an item takes, taken now: false, and nothing taken, when he hasn't as much, or has no magic, or
 * it's draining for something else
 */
static s32 ModMakerItem_Pay(PlayState* play, ModMakerItemRec* rec) {
    if (rec->cost == 0) {
        return true;
    }
    if (!Magic_Consume(play, rec->cost, MAGIC_CONSUME_NOW)) {
        return false;
    }
    sPaid = MOD_MAKER_ITEM_PAID_FRAMES;
    return true;
}

/**
 * A return item's press: the spot he stands on marked (as the game keeps a respawn's), or, once there's a mark, a scene
 * change to it. False when it did neither; `went`: he's on his way (it's used), not only marked
 */
static s32 ModMakerItem_Return(PlayState* play, ModMakerItemRec* rec, s32* went) {
    Player* player = GET_PLAYER(play);
    RespawnData before;

    *went = false;
    if (!sMarkOn) {
        if (!ModLink_OnFeet(play)) {
            return false;
        }
        // (RESPAWN_MODE_TOP is a game over's while a boss fight's on: put back as it was)
        before = gSaveContext.respawn[RESPAWN_MODE_TOP];
        Play_SetupRespawnPoint(play, RESPAWN_MODE_TOP, PLAYER_PARAMS(0xFF, PLAYER_START_MODE_D));
        sMark = gSaveContext.respawn[RESPAWN_MODE_TOP];
        gSaveContext.respawn[RESPAWN_MODE_TOP] = before;
        sMarkOn = true;
        Actor_PlaySfx(&player->actor, NA_SE_PL_MAGIC_WIND_NORMAL);
        return true;
    }
    if (!ModMakerItem_Pay(play, rec) ||
        !ModScene_Go(play, sMark.entrance, TRANS_TYPE_FADE_WHITE, TRANS_TYPE_FADE_WHITE, -1)) {
        return false;
    }
    // Landed by the respawn data (Player_Init's and the first room's), not at the entrance's spawn
    gSaveContext.respawn[RESPAWN_MODE_TOP] = sMark;
    gSaveContext.respawnFlag = RESPAWN_MODE_TOP + 1;
    sMarkOn = false;
    Actor_PlaySfx(&player->actor, NA_SE_PL_MAGIC_WIND_VANISH);
    *went = true;
    return true;
}

/**
 * Slot `slot`'s C button, pressed with Link free enough (its line: the fight rule, where, and what it needs of him,
 * tested first): its record's use. True when it was used; refused (the error sound) when it would change nothing
 */
static s32 ModMakerItem_Use(PlayState* play, s32 slot) {
    ModMakerItemRec rec;
    Player* player = GET_PLAYER(play);
    u8 item = ModMakerItem_Id(slot);
    s32 n;

    if (!ModMaker_Record(MOD_MAKER_TABLE_ITEMS, slot, &rec, sizeof(ModMakerItemRec))) {
        // (No project: a mask of none worn is taken off)
        if (sMaskOn == slot + 1) {
            sMaskOn = 0;
        }
        return false;
    }
    switch (rec.use) {
        case MOD_MAKER_ITEM_USE_HEAL:
            if ((rec.amount <= 0) ||
                (gSaveContext.save.saveInfo.playerData.health >= gSaveContext.save.saveInfo.playerData.healthCapacity)) {
                break;
            }
            n = ModBoss_Spend(play, MOD_ABILITY_ITEM, item, rec.amount);
            if (n <= 0) {
                break;
            }
            Health_ChangeBy(play, n);
            Audio_PlaySfx(NA_SE_SY_HP_RECOVER);
            goto used;

        case MOD_MAKER_ITEM_USE_MAGIC:
            if ((rec.amount <= 0) || !gSaveContext.save.saveInfo.playerData.isMagicAcquired ||
                (gSaveContext.save.saveInfo.playerData.magic >= gSaveContext.magicCapacity)) {
                break;
            }
            n = ModBoss_Spend(play, MOD_ABILITY_ITEM, item, rec.amount);
            if (n <= 0) {
                break;
            }
            Magic_Add(play, n);
            goto used;

        case MOD_MAKER_ITEM_USE_RUPEES:
            if ((rec.amount <= 0) ||
                (gSaveContext.save.saveInfo.playerData.rupees >= CUR_CAPACITY(UPG_WALLET))) {
                break;
            }
            Rupees_ChangeBy(rec.amount);
            Audio_PlaySfx(NA_SE_SY_GET_RUPY);
            goto used;

        case MOD_MAKER_ITEM_USE_FLAG:
            {
                ModBossFlag f;

                ModMaker_Flag(&rec.flag, &f);
                if ((f.kind == MOD_FLAG_NONE) || ModMaker_FlagGet(play, &rec.flag)) {
                    break;
                }
            }
            ModMaker_FlagPut(play, &rec.flag, true);
            Audio_PlaySfx(NA_SE_SY_CORRECT_CHIME);
            goto used;

        case MOD_MAKER_ITEM_USE_SHOT:
        case MOD_MAKER_ITEM_USE_FIRE:
        case MOD_MAKER_ITEM_USE_SWING:
        case MOD_MAKER_ITEM_USE_THROW:
        case MOD_MAKER_ITEM_USE_SMASH:
            // Its shots, an actor of their own (its params the slot: it reads the record), from where Link stands
            // along the way he faces; refused past MOD_MAKER_ITEM_SHOTS_OUT out, or with no room for another
            // (one throw or one smash at a time: it's in his hand again before the next)
            n = ((rec.use == MOD_MAKER_ITEM_USE_THROW) || (rec.use == MOD_MAKER_ITEM_USE_SMASH))
                    ? 1
                    : MOD_MAKER_ITEM_SHOTS_OUT;
            if ((ModMakerItem_ShotsOut(play) >= n) || !ModMakerItem_Pay(play, &rec) ||
                (ModActor_Spawn(play, NULL, ACTOR_EN_MAKER_SHOT, &player->actor.world.pos, player->actor.shape.rot.y,
                                slot, MOD_SPAWN_ALL_ROOMS) == NULL)) {
                break;
            }
            goto used;

        case MOD_MAKER_ITEM_USE_GUARD:
            if ((sGuard > 0) || (rec.seconds == 0) || !ModMakerItem_Pay(play, &rec)) {
                break;
            }
            sGuard = rec.seconds * 20;
            Audio_PlaySfx(NA_SE_PL_MAGIC_SOUL_BALL);
            goto used;

        case MOD_MAKER_ITEM_USE_RETURN:
            if (!ModMakerItem_Return(play, &rec, &n)) {
                break;
            }
            if (n) {
                goto used;
            }
            return true;

        case MOD_MAKER_ITEM_USE_MASK:
            // On (its line's isOn): its button takes it off
            if (sMaskOn == slot + 1) {
                sMaskOn = 0;
                Audio_PlaySfx(NA_SE_PL_CHANGE_ARMS);
                return true;
            }
            // One mask at a time: none of the game's on his face, in his own form (a maker mask he wore is replaced)
            if (!ModLink_CanAct(play, MOD_LINK_NO_MASK | MOD_LINK_HUMAN) || (rec.power >= MOD_MAKER_ITEM_POWER_MAX)) {
                break;
            }
            sMaskOn = slot + 1;
            sMaskPower = rec.power;
            Audio_PlaySfx(NA_SE_PL_CHANGE_ARMS);
            return true;

        default:
            break;
    }
    // Nothing it would change (or nothing it does: a key item)
    Audio_PlaySfx(NA_SE_SY_ERROR);
    return false;

used:
    if (rec.consumed) {
        ModItem_Take(play, item);
    }
    return true;
}

// Each slot's C button and whether its mask is worn (mod_maker_item.h's MOD_MAKER_ITEM_SLOT_DECLS): its line in
// mod_items.def names them
#define MOD_MAKER_ITEM_SLOT_FNS(n)                                            \
    s32 ModMakerItem_UseMaker##n(PlayState* play, Player* player, s32 btn) { \
        return ModMakerItem_Use(play, n);                                    \
    }                                                                        \
    s32 ModMakerItem_IsOnMaker##n(void) {                                    \
        return sMaskOn == (n) + 1;                                           \
    }
MOD_MAKER_ITEM_SLOT_FNS(0)
MOD_MAKER_ITEM_SLOT_FNS(1)
MOD_MAKER_ITEM_SLOT_FNS(2)
MOD_MAKER_ITEM_SLOT_FNS(3)
MOD_MAKER_ITEM_SLOT_FNS(4)
MOD_MAKER_ITEM_SLOT_FNS(5)
MOD_MAKER_ITEM_SLOT_FNS(6)
MOD_MAKER_ITEM_SLOT_FNS(7)
MOD_MAKER_ITEM_SLOT_FNS(8)
MOD_MAKER_ITEM_SLOT_FNS(9)
MOD_MAKER_ITEM_SLOT_FNS(10)
MOD_MAKER_ITEM_SLOT_FNS(11)
MOD_MAKER_ITEM_SLOT_FNS(12)
MOD_MAKER_ITEM_SLOT_FNS(13)
MOD_MAKER_ITEM_SLOT_FNS(14)
MOD_MAKER_ITEM_SLOT_FNS(15)
MOD_MAKER_ITEM_SLOT_FNS(16)
MOD_MAKER_ITEM_SLOT_FNS(17)
MOD_MAKER_ITEM_SLOT_FNS(18)
MOD_MAKER_ITEM_SLOT_FNS(19)
MOD_MAKER_ITEM_SLOT_FNS(20)
MOD_MAKER_ITEM_SLOT_FNS(21)
MOD_MAKER_ITEM_SLOT_FNS(22)
MOD_MAKER_ITEM_SLOT_FNS(23)
MOD_MAKER_ITEM_SLOT_FNS(24)
MOD_MAKER_ITEM_SLOT_FNS(25)
MOD_MAKER_ITEM_SLOT_FNS(26)
MOD_MAKER_ITEM_SLOT_FNS(27)
MOD_MAKER_ITEM_SLOT_FNS(28)
MOD_MAKER_ITEM_SLOT_FNS(29)

/**
 * What lasts after its press. A guard: nothing hurts him (Player's own mark of it, below 0: no blow counts, and he
 * doesn't blink), a glow on him that flickers as it runs out. A mark: a sparkle on its spot, seen from its own room
 */
static void ModMakerItem_FrameLasting(PlayState* play, Player* player) {
    static Vec3f sRise = { 0.0f, 1.2f, 0.0f };
    static Vec3f sStill = { 0.0f, 0.0f, 0.0f };
    static Color_RGBA8 sPrim = { 200, 255, 220, 255 };
    static Color_RGBA8 sEnv = { 40, 200, 120, 255 };
    Vec3f at;

    // (The title screen's Link: a game begun after it has neither)
    if (gSaveContext.gameMode != GAMEMODE_NORMAL) {
        sGuard = 0;
        sMarkOn = false;
        return;
    }
    if ((sPaid > 0) && (--sPaid == 0)) {
        Magic_Reset(play);
    }
    if (ModBoss_TimeStopped()) {
        return;
    }
    if (sGuard > 0) {
        sGuard--;
        player->invincibilityTimer = -2;
        if ((sGuard > 40) || (sGuard & 4)) {
            ModLink_Tint(play, &sGuard, COLORFILTER_COLORFLAG_BLUE, 150, 2);
        }
    }
    if (sMarkOn && ((play->gameplayFrames % MOD_MAKER_ITEM_MARK_SPARKLE) == 0) &&
        (Entrance_GetSceneIdAbsolute(sMark.entrance) == play->sceneId) &&
        (sMark.roomIndex == play->roomCtx.curRoom.num)) {
        at.x = sMark.pos.x + Rand_CenteredFloat(30.0f);
        at.y = sMark.pos.y + Rand_ZeroFloat(20.0f);
        at.z = sMark.pos.z + Rand_CenteredFloat(30.0f);
        EffectSsKirakira_SpawnDispersed(play, &at, &sRise, &sStill, &sPrim, &sEnv, 1000, 20);
    }
}

void ModMakerItem_FrameInput(PlayState* play, Player* player, void* input) {
    ModLinkJump jump;
    f32 speed;
    f32 velocityY;
    u8 item;

    ModMakerItem_FrameLasting(play, player);
    if (sMaskOn == 0) {
        return;
    }
    item = ModMakerItem_Id(sMaskOn - 1);
    // Off once it isn't his to wear: taken from him (or another file's), or another mask on his face or another form
    // (one at a time: the game's own put on, a transformation)
    if (!ModItem_Owned(item) || !ModLink_CanAct(play, MOD_LINK_NO_MASK | MOD_LINK_HUMAN)) {
        sMaskOn = 0;
        return;
    }
    // Its power, asked of the kit this frame, while the fight's rules allow it (its line's: refused, it's only worn)
    if (!ModBoss_Allows(play, MOD_ABILITY_ITEM, item)) {
        return;
    }
    switch (sMaskPower) {
        case MOD_MAKER_ITEM_POWER_RUN:
            ModLink_SpeedScale(play, MOD_MAKER_ITEM_RUN_SCALE);
            break;

        case MOD_MAKER_ITEM_POWER_JUMP:
            bzero(&jump, sizeof(jump));
            jump.velocity = ModLink_JumpFor(play, MOD_MAKER_ITEM_JUMP_HEIGHTS);
            jump.cut = 0.5f;
            jump.flags = MODLINK_JUMP_HELD;
            ModLink_JumpOnA(play, MODINPUT_OWNER_MAKER_MASK, &jump);
            break;

        case MOD_MAKER_ITEM_POWER_FALL:
            ModLink_FallScale(play, 0.0f);
            break;

        case MOD_MAKER_ITEM_POWER_HOVER:
            if (ModLink_OnFeet(play)) {
                sHover = MOD_MAKER_ITEM_HOVER_FRAMES;
            } else if ((sHover > 0) && ModLink_Airborne(play)) {
                // From where he'd begin to fall
                ModLink_Motion(play, &speed, &velocityY);
                if (velocityY <= 0.0f) {
                    sHover--;
                    // (what his gravity takes this frame, so he stays level)
                    ModLink_AirVelocity(play, -player->actor.gravity);
                }
            }
            break;

        case MOD_MAKER_ITEM_POWER_GLIDE:
            ModLink_FallLimit(play, MOD_MAKER_ITEM_GLIDE_SPEED);
            ModLink_FallScale(play, 0.0f);
            break;

        default:
            break;
    }
}
