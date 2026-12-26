/*
 * File: z_mod_dev.c
 * Description: Mod: the developer kit (see mod_dev.h): its tools' registry (mod_dev.def), kept for every file in the
 * flash's options page, its row on the title screen's Options page, the Developer Kit's menu in the game, and what its
 * tools do where the dispatcher brings them (one hit kills: onHit)
 *
 * A registry and its dispatcher row, so a module of the code segment: the game reaches it only through its row
 * (ModHooks_*), and an actor or the kit asks ModDev_On. What it keeps is a word for the tools and three bytes for its
 * menus (in the save: nothing).
 */

#include "global.h"
#include "libc/assert.h"
#include "sys_flashrom.h"
#include "PR/os_internal_flash.h"
#include "z64font.h"
#include "mod_dev.h"
#include "mod_body.h"
#include "mod_wear.h"
#include "mod_boss.h"
#include "mod_input.h"
#include "mod_item.h"
#include "mod_link.h"

typedef struct ModDevLine {
    const char* name; // On the title screen's row
    u16 offText;      // Its box in the Developer Kit's menu, off and on
    u16 onText;
} ModDevLine;

static const ModDevLine sTools[] = {
#define MOD_DEV(tool, name, on, offText, onText) { name, offText, onText },
#include "mod_dev.def"
#undef MOD_DEV
    { NULL, 0, 0 }, // (The end: C89 wants a table to have something in it)
};

// The flash keeps a bit for each, and a name fits its row
static_assert(MOD_DEV_COUNT <= MOD_DEV_MAX, "mod_dev.def has more lines than the flash keeps bits for");

// The tools on in a flash that has never kept them (each line's `on`), in RAM from the start too: a console with no
// flash to read never brings the page's defaults in
ModDevState gModDev = {
    0
#define MOD_DEV(tool, name, on, offText, onText) | ((u32)(on) << (tool))
#include "mod_dev.def"
#undef MOD_DEV
};

// ---------------------------------------------------------------------------------------------------------------------
// The registry

s32 ModDev_On(s32 tool) {
    return (tool >= 0) && (tool < MOD_DEV_COUNT) && ((gModDev.on >> tool) & 1);
}

void ModDev_Set(s32 tool, s32 on) {
    if ((tool < 0) || (tool >= MOD_DEV_COUNT)) {
        return;
    }
    if (on) {
        gModDev.on |= 1u << tool;
    } else {
        gModDev.on &= ~(1u << tool);
    }
}

s32 ModDev_LinksBlow(s32 damage, s32 health) {
    // One hit kills: a blow that hurts at all takes everything to the next line
    if (ModDev_On(MOD_DEV_ONE_HIT_KILL) && (damage > 0) && (health > damage)) {
        return health;
    }
    return damage;
}

s32 ModDev_BossBlowDue(PlayState* play, Actor* boss) {
    u32 frames = play->state.frames;

    // The boss whose fight is on, time moving (a boss gets one update as a time stop begins), Link free to strike (none
    // in a cutscene of the boss's that reads blows, as the second boss's bandana does), MOD_DEV_BLOW_EVERY frames after
    // the last blow (or in a scene after it: a new play state counts its frames from 0 again)
    if (!ModDev_On(MOD_DEV_BOSS_BLOWS) || !ModBoss_IsFightBoss(boss) || ModBoss_TimeStopped() ||
        !ModLink_CanAct(play, MOD_DEV_LINK_NEEDS) ||
        ((frames >= gModDev.blowFrame) && (frames - gModDev.blowFrame < MOD_DEV_BLOW_EVERY))) {
        return false;
    }
    gModDev.blowFrame = frames;
    gModDev.blows++;
    return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// Kept for every file: the flash's options page

// The tools' bytes in the page, from MOD_DEV_PAGE_OFFSET: the rest of the page past the game's SaveOptions is written
// from whatever the file select's buffer held (a file's save, mostly), so they're told from that by a magic number
// ("MDEV") and the complement of the bits
#define MOD_DEV_MAGIC 0x4D444556

typedef struct ModDevPage {
    u32 magic;
    u32 on;    // (1 << MOD_DEV_*)
    u32 check; // ~on
} ModDevPage;

static_assert((MOD_DEV_PAGE_OFFSET >= sizeof(SaveOptions)) &&
                  (MOD_DEV_PAGE_OFFSET + sizeof(ModDevPage) <= FLASH_BLOCK_SIZE),
              "the tools' bytes are in the options page, past the game's SaveOptions");

// Every tool's bit (what a page read in can have on)
static u32 ModDev_All(void) {
    return (MOD_DEV_COUNT >= MOD_DEV_MAX) ? 0xFFFFFFFF : ((1u << MOD_DEV_COUNT) - 1);
}

// Each line's `on`
static u32 ModDev_Defaults(void) {
    return 0
#define MOD_DEV(tool, name, on, offText, onText) | ((u32)(on) << (tool))
#include "mod_dev.def"
#undef MOD_DEV
        ;
}

/**
 * Link about to be drawn (the dispatcher's drawLink: only asks): the head marker on his head while its tool is on (the
 * wear kit draws it after his skeleton, hidden with his head in first person)
 */
void ModDev_DrawLink(PlayState* play, Player* player) {
    if (ModDev_On(MOD_DEV_HEAD_MARKER)) {
        ModWear_On(play, MOD_WEAR_HEAD_MARKER, 1.0f);
    }
}

void ModDev_OnOptions(u8* page, s32 write) {
    ModDevPage kept;

    if (write) {
        kept.magic = MOD_DEV_MAGIC;
        kept.on = gModDev.on;
        kept.check = ~gModDev.on;
        Lib_MemCpy(page + MOD_DEV_PAGE_OFFSET, &kept, sizeof(kept));
        return;
    }
    if (page != NULL) {
        Lib_MemCpy(&kept, page + MOD_DEV_PAGE_OFFSET, sizeof(kept));
        if ((kept.magic == MOD_DEV_MAGIC) && (kept.check == ~kept.on)) {
            gModDev.on = kept.on & ModDev_All();
            return;
        }
    }
    // A flash that has never kept them (a new one, or one the mod's never written), or that couldn't be read
    gModDev.on = ModDev_Defaults();
}

/**
 * In the game (the Developer Kit's menu): the options page written as the title screen's Options page writes it, so
 * a tool turned on or off here stays so for every file, after a reset too. Read first, so whatever else is in it
 * stays; the game's own options as they are in RAM (the file select read them, and only it changes them). Not while
 * the game is writing a save to the flash (the request is one at a time), nor with no flash: then it's for this
 * session only
 */
static void ModDev_Keep(PlayState* play) {
    // The page 16-byte aligned in a buffer of its own on the stack: the flash's DMA invalidates and writes back whole
    // cache lines, which mustn't take anything else's bytes with them
    u8 buf[FLASH_BLOCK_SIZE + 16];
    u8* page = (u8*)ALIGN16((uintptr_t)buf);

    if (!gSaveContext.flashSaveAvailable || (play->sramCtx.status != 0)) {
        return;
    }
    if (SysFlashrom_Read(page, gFlashSaveStartPages[8], 1) != 0) {
        return;
    }
    Lib_MemCpy(page, &gSaveContext.options, sizeof(SaveOptions));
    ModDev_OnOptions(page, true);
    SysFlashrom_WriteSync(page, gFlashSaveStartPages[8], 1);
}

// ---------------------------------------------------------------------------------------------------------------------
// The title screen: the row on the file select's Options page

// Above the page's window, in the page's units (about a pixel each: the window's matrix, z_file_choose_NES.c: its
// Translate(0, 0, -93.6) and Scale(0.78) seen from 64 away at a fovy of 60 make screen y 120 - 1.03 y), on one line:
// "Dev Kit", the tool's name, ON or OFF. The window (FileSelect_SetWindowVtx) is 240 by 160 about the page's middle,
// from y 80 down to -80 (screen 38 to 202), and the page's own rows fill it, its title at its top (y 72); under it is the
// file select's controls legend (FileSelect_Main's Decide / Save, screen 204 to 220). Above it is only the sky: the row
// is at y 98 to 86 (screen 19 to 32), across the window's middle (x -118 to 118, screen 39 to 281), and turns with it
#define ROW_TOP 98
#define ROW_LEFT (-118)
// A letter as the file select draws a file's name (its font's 16x16 I4 glyphs, 11 by 12), a little closer together
#define GLYPH_WIDTH 11
#define GLYPH_HEIGHT 12
#define GLYPH_ADVANCE 9
// The columns: the heading, the tool's name, its state
#define COL_HEADING 0
#define COL_NAME 9
#define COL_STATE (COL_NAME + MOD_DEV_NAME_MAX + 1)

// A character's glyph in the file select's font, as Font_LoadOrderedFont loads it (z_kanfont.c: digits, capitals, small
// letters, then space, - . :); anything else is a space (tools/kit.py list devtools checks every name)
static s32 ModDev_Glyph(char c) {
    if ((c >= '0') && (c <= '9')) {
        return c - '0';
    }
    if ((c >= 'A') && (c <= 'Z')) {
        return c - 'A' + 10;
    }
    if ((c >= 'a') && (c <= 'z')) {
        return c - 'a' + 36;
    }
    if (c == '-') {
        return 63;
    }
    if (c == '.') {
        return 64;
    }
    if (c == ':') {
        return 65;
    }
    return 62;
}

/**
 * `text` from the row's column `col`, (dx, dy) off it (a shadow's), in one colour: a quad for each letter, in the
 * frame's graphics memory, loaded eight letters at a time
 */
static void ModDev_DrawText(GraphicsContext* gfxCtx, u8* font, const char* text, s32 col, s32 dx, s32 dy, u8 r, u8 g,
                            u8 b, s16 alpha) {
    Vtx* vtx;
    Vtx* v;
    s32 len = 0;
    s32 i;
    s32 j;
    s32 x;

    while (text[len] != '\0') {
        len++;
    }
    if (len == 0) {
        return;
    }
    vtx = GRAPH_ALLOC(gfxCtx, len * 4 * sizeof(Vtx));
    for (i = 0; i < len; i++) {
        x = ROW_LEFT + (col + i) * GLYPH_ADVANCE + dx;
        for (j = 0; j < 4; j++) {
            // Top left, top right, bottom left, bottom right
            v = &vtx[i * 4 + j];
            v->v.ob[0] = x + ((j & 1) ? GLYPH_WIDTH : 0);
            v->v.ob[1] = ROW_TOP + dy - ((j & 2) ? GLYPH_HEIGHT : 0);
            v->v.ob[2] = 0;
            v->v.flag = 0;
            v->v.tc[0] = (j & 1) ? (16 << 5) : 0;
            v->v.tc[1] = (j & 2) ? (16 << 5) : 0;
            v->v.cn[0] = v->v.cn[1] = v->v.cn[2] = v->v.cn[3] = 255;
        }
    }

    OPEN_DISPS(gfxCtx);

    gDPPipeSync(POLY_OPA_DISP++);
    gDPSetPrimColor(POLY_OPA_DISP++, 0, 0, r, g, b, alpha);
    for (i = 0; i < len; i++) {
        if ((i % 8) == 0) {
            gSPVertex(POLY_OPA_DISP++, &vtx[i * 4], ((len - i) < 8 ? (len - i) : 8) * 4, 0);
        }
        if (text[i] == ' ') {
            continue;
        }
        j = (i % 8) * 4;
        gDPLoadTextureBlock_4b(POLY_OPA_DISP++, font + ModDev_Glyph(text[i]) * FONT_CHAR_TEX_SIZE, G_IM_FMT_I, 16, 16,
                               0, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK,
                               G_TX_NOLOD, G_TX_NOLOD);
        gSP1Quadrangle(POLY_OPA_DISP++, j, j + 2, j + 3, j + 1, 0);
    }

    CLOSE_DISPS(gfxCtx);
}

void ModDev_OptionsDraw(GameState* state, u8* font, s16 alpha, s32 cursor) {
    s32 tool = gModDev.titleTool;
    const char* name;
    const char* now;
    s32 pulse;
    u8 r;
    u8 g;
    u8 b;

    if ((MOD_DEV_COUNT == 0) || (alpha <= 0)) {
        return;
    }
    if (tool >= MOD_DEV_COUNT) {
        tool = 0;
    }
    name = sTools[tool].name;
    now = ModDev_On(tool) ? "ON" : "OFF";
    if (cursor == MOD_DEV_OPTIONS_ROW) {
        // The cursor's on it: its state pulses between white and cyan, as the page's own cursor does
        pulse = state->frames % 40;
        pulse = (pulse < 20) ? pulse : (40 - pulse);
        r = 255 - (pulse * 255) / 20;
        g = b = 255;
    } else {
        // As the page shows a row's setting without the cursor: white
        r = g = b = 255;
    }

    OPEN_DISPS(state->gfxCtx);

    gDPPipeSync(POLY_OPA_DISP++);
    // The glyph's intensity as the alpha, the colour the prim's, as the file select draws a file's name
    gDPSetCombineLERP(POLY_OPA_DISP++, 0, 0, 0, PRIMITIVE, TEXEL0, 0, PRIMITIVE, 0, 0, 0, 0, PRIMITIVE, TEXEL0, 0,
                      PRIMITIVE, 0);

    CLOSE_DISPS(state->gfxCtx);

    // Their shadows first, then the letters
    ModDev_DrawText(state->gfxCtx, font, "Dev Kit", COL_HEADING, 1, -1, 0, 0, 0, alpha);
    ModDev_DrawText(state->gfxCtx, font, name, COL_NAME, 1, -1, 0, 0, 0, alpha);
    ModDev_DrawText(state->gfxCtx, font, now, COL_STATE, 1, -1, 0, 0, 0, alpha);
    ModDev_DrawText(state->gfxCtx, font, "Dev Kit", COL_HEADING, 0, 0, 255, 255, 255, alpha);
    ModDev_DrawText(state->gfxCtx, font, name, COL_NAME, 0, 0, 200, 200, 200, alpha);
    ModDev_DrawText(state->gfxCtx, font, now, COL_STATE, 0, 0, r, g, b, alpha);
}

s32 ModDev_OptionsMenu(GameState* state, s32 stickX, s32 stickY, u8* cursor) {
    Input* input = CONTROLLER1(state);
    s32 rows = MOD_DEV_OPTIONS_ROW + 1;
    s32 tool;

    if (MOD_DEV_COUNT == 0) {
        return false;
    }
    if ((stickY < -30) || (stickY > 30)) {
        // The page's cursor goes through the kit's row (above the window) and the game's two, down with the stick down:
        // from the kit's to Sound and Z-Targeting, and round to the kit's again
        Audio_PlaySfx(NA_SE_SY_FSEL_CURSOR);
        *cursor = (stickY < -30) ? ((*cursor + 1) % rows) : ((*cursor + rows - 1) % rows);
        return true;
    }
    if (*cursor != MOD_DEV_OPTIONS_ROW) {
        // The game's own rows, as they always were
        return false;
    }
    tool = (gModDev.titleTool < MOD_DEV_COUNT) ? gModDev.titleTool : 0;
    if ((stickX < -30) || (stickX > 30)) {
        // On or off, as the stick changes the game's own rows' settings
        Audio_PlaySfx(NA_SE_SY_FSEL_CURSOR);
        ModDev_Set(tool, !ModDev_On(tool));
    } else if (CHECK_BTN_ALL(input->press.button, BTN_A)) {
        // The next tool
        Audio_PlaySfx(NA_SE_SY_FSEL_DECIDE_L);
        tool = (tool + 1) % MOD_DEV_COUNT;
    }
    gModDev.titleTool = tool;
    return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The game: the Developer Kit's menu

// A tool's box in the menu, as it is now
static u16 ModDev_Text(s32 tool) {
    return ModDev_On(tool) ? sTools[tool].onText : sTools[tool].offText;
}

s32 ModDev_UseDevKit(PlayState* play, Player* player, s32 btn) {
    if ((MOD_DEV_COUNT == 0) || gModDev.menuOpen || (Message_GetState(&play->msgCtx) != TEXT_STATE_NONE)) {
        return false;
    }
    if (gModDev.menuTool >= MOD_DEV_COUNT) {
        gModDev.menuTool = 0;
    }
    // No actor: the box's place is its header's
    Message_StartTextbox(play, ModDev_Text(gModDev.menuTool), NULL);
    gModDev.menuOpen = true;
    return true;
}

/**
 * While the menu's open: Link stands still (Player gets no buttons and no stick), and a choice made on a tool's box
 * (A, read as the game's own choice boxes are read) turns it on or off and shows its box again, goes on to the next
 * tool's, or closes the menu
 */
void ModDev_FrameInput(PlayState* play, Player* player, void* input) {
    s32 tool = gModDev.menuTool;

    if (!gModDev.menuOpen) {
        return;
    }
    if (Message_GetState(&play->msgCtx) == TEXT_STATE_NONE) {
        // Closed by something else
        gModDev.menuOpen = false;
        return;
    }
    ModInput_Take(MODINPUT_BUTTONS | MODINPUT_STICK, MODINPUT_OWNER_DEV_KIT);
    if ((Message_GetState(&play->msgCtx) != TEXT_STATE_CHOICE) || !Message_ShouldAdvance(play)) {
        return;
    }
    switch (play->msgCtx.choiceIndex) {
        case 0:
            Audio_PlaySfx_MessageDecide();
            ModDev_Set(tool, !ModDev_On(tool));
            ModDev_Keep(play);
            Message_ContinueTextbox(play, ModDev_Text(tool));
            break;

        case 1:
            Audio_PlaySfx(NA_SE_SY_MESSAGE_PASS);
            gModDev.menuTool = (tool + 1) % MOD_DEV_COUNT;
            Message_ContinueTextbox(play, ModDev_Text(gModDev.menuTool));
            break;

        default:
            Audio_PlaySfx_MessageCancel();
            Message_CloseTextbox(play);
            gModDev.menuOpen = false;
            break;
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// One hit kills: whose blow it is, and a blow on one of the game's actors

// What's Link's without its parents leading to him: what he held (his bombs, bombchus and kegs, a pot or rock he threw:
// the game clears a held actor's parent as it leaves his hands), the Blast Mask's blast, and what the mod marks as his
// (ModDev_MarkLinks). An explosion is anyone's (enemies and traps set the game's off too), so only these are his. Each
// kept with its id while it's a live actor (forgotten the frame it's killed, before the game frees it), for the scene
#define MOD_DEV_LINKS_MAX 8

static Actor* sLinks[MOD_DEV_LINKS_MAX];
static s16 sLinksIds[MOD_DEV_LINKS_MAX];
static u8 sLinksNext;
static u16 sBlastMaskTimer; // Player's blastMaskTimer as the last frame left it (its start is a blast)

void ModDev_MarkLinks(PlayState* play, Actor* actor) {
    s32 i;

    if (actor == NULL) {
        return;
    }
    for (i = 0; i < MOD_DEV_LINKS_MAX; i++) {
        if ((sLinks[i] == actor) && (sLinksIds[i] == actor->id)) {
            return;
        }
    }
    // A free place, or the oldest
    for (i = 0; i < MOD_DEV_LINKS_MAX; i++) {
        if (sLinks[i] == NULL) {
            break;
        }
    }
    if (i == MOD_DEV_LINKS_MAX) {
        i = sLinksNext;
        sLinksNext = (sLinksNext + 1) % MOD_DEV_LINKS_MAX;
    }
    sLinks[i] = actor;
    sLinksIds[i] = actor->id;
}

static s32 ModDev_Marked(Actor* actor) {
    s32 i;

    for (i = 0; i < MOD_DEV_LINKS_MAX; i++) {
        if ((sLinks[i] == actor) && (sLinksIds[i] == actor->id)) {
            return true;
        }
    }
    return false;
}

/**
 * After Player's update: what was Link's and is gone (killed, or freed) forgotten, then what he holds now, and the Blast
 * Mask's blast the frame he sets it off (Player spawns it with no parent and starts the mask's timer: it's the last
 * explosive in the list, as a new actor goes at its list's end)
 */
void ModDev_Post(PlayState* play, Player* player) {
    Actor* actor;
    Actor* blast = NULL;
    s32 i;

    for (i = 0; i < MOD_DEV_LINKS_MAX; i++) {
        if ((sLinks[i] != NULL) && !ModActor_Alive(play, sLinks[i], sLinksIds[i])) {
            sLinks[i] = NULL;
        }
    }
    if (player->heldActor != NULL) {
        ModDev_MarkLinks(play, player->heldActor);
    }
    if ((player->blastMaskTimer != 0) && (sBlastMaskTimer == 0)) {
        for (actor = play->actorCtx.actorLists[ACTORCAT_EXPLOSIVES].first; actor != NULL; actor = actor->next) {
            if (actor->id == ACTOR_EN_BOM) {
                blast = actor;
            }
        }
        ModDev_MarkLinks(play, blast);
    }
    sBlastMaskTimer = player->blastMaskTimer;
}

s32 ModDev_ByLink(PlayState* play, Actor* by, s32 atFlags, u32 dmgFlags) {
    Player* player = GET_PLAYER(play);
    Actor* parent;
    s32 i;

    if ((by == NULL) || (player == NULL)) {
        return false;
    }
    if ((by == &player->actor) || (by->parent == &player->actor) || ModDev_Marked(by)) {
        return true;
    }
    if ((by->id == ACTOR_EN_BOM) || (by->id == ACTOR_EN_BOM_CHU)) {
        // An explosion that isn't one of his (an enemy's, a trap's): never his, whatever its bits
        return false;
    }
    // On his side (a collider of the player's alone: a pot he threw, a rock his shield sent back), or one of his weapons
    // as the boss kit tells them (his arrows, magic, hookshot, the mod's weapons)
    if (((atFlags & AT_TYPE_ALL) == AT_TYPE_PLAYER) || (ModHit_Source(play, by, dmgFlags) != MOD_SRC_OTHER)) {
        return true;
    }
    // Something of his further down: its parents lead to him. A parent's pointer isn't cleared when it goes, so one is
    // followed only while it's a live actor
    parent = by->parent;
    for (i = 0; (parent != NULL) && (i < 2); i++) {
        if (!ModActor_Alive(play, parent, -1)) {
            return false;
        }
        parent = parent->parent;
        if (parent == &player->actor) {
            return true;
        }
    }
    return false;
}

f32 ModDev_OnHit(PlayState* play, Actor* actor, Actor* by, s32 atFlags, u32 dmgFlags, f32 damage) {
    s32 blow;

    // Never Link himself (his own bomb), and only a blow that hurts
    if (!ModDev_On(MOD_DEV_ONE_HIT_KILL) || (damage < 1.0f) || (actor == NULL) ||
        (actor->category == ACTORCAT_PLAYER) || !ModDev_ByLink(play, by, atFlags, dmgFlags)) {
        return damage;
    }
    // All of what the actor has (the game's actors take colChkInfo.damage off colChkInfo.health); a boss of the
    // kit's has its own, which ModHealth_TakeHit asks for
    blow = ModDev_LinksBlow((s32)damage, actor->colChkInfo.health);
    return (blow > (s32)damage) ? (f32)blow : damage;
}

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's row

void ModDev_OnSceneStart(PlayState* play) {
    s32 i;

    // A box doesn't outlive its scene, nor what was Link's
    gModDev.menuOpen = false;
    for (i = 0; i < MOD_DEV_LINKS_MAX; i++) {
        sLinks[i] = NULL;
    }
    sBlastMaskTimer = 0;
}

void ModDev_OnSaveRead(void) {
    // Every file has the Developer Kit, from the first time it's read in: a tool of the developer's, not something
    // found
    if (!ModItem_Owned(ITEM_MOD_DEV_KIT)) {
        ModItem_Give(NULL, ITEM_MOD_DEV_KIT);
    }
}
