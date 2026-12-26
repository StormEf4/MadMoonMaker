/*
 * File: z_mod_maker.c
 * Description: Mod: the Zelda maker's runtime (see mod_maker.h): a project's pool read, its scenes, records, places,
 * flags and messages.
 *
 * Nothing here runs without a project: the pool's header is read once (16 bytes, zeros in the runtime alone), and
 * every query answers as if the tables were empty.
 */

#include "global.h"
#include "mod_maker.h"
#include "mod_maker_ocarina.h"
#include "mod_maker_id.h"
#include "mod_maker_flag_rows.h"
#include "mod_place.h"
#include "mod_boss.h"
#include "mod_flags.h"
#include "mod_hooks.h"
#include "mod_scene.h"
#include "mod_link.h"
#include "mod_item.h"
#include "mod_maker_item.h"
#include "mod_font_slots.h"
#include "sys_flashrom.h"

DECLARE_ROM_SEGMENT(mod_maker_pool)
DECLARE_ROM_SEGMENT(message_data_static)

// The file table's row a VROM is in (src/boot/z_std_dma.c's, not in z64dma.h): a project's scene file is checked
// against it before the scene table is pointed there
DmaEntry* DmaMgr_FindDmaEntry(uintptr_t vrom);

// The cycle's scene flags put in the save, and the save, its checksum made, in the flash's buffer twice: what the Song of
// Time keeps (src/code/z_sram_NES.c's, not in a header)
void func_80145698(SramContext* sramCtx);

// The audio's tables made, and a font's row made from its table's (src/audio/lib/load.c's, not in a header)
extern s32 gAudioCtxInitialized;
void AudioLoad_InitSoundFont(s32 fontId);

// The bounce buffer a piece of the pool is read into (DmaMgr_RequestSync): whole cache lines inside a bigger buffer,
// so the lines the DMA invalidates hold nothing else
#define MAKER_BOUNCE 0x100

// What a project's place may ask of its condition: not what check_places.py refuses a place line
// (NOT_FOR_PLACES), nor what reads a registry by a number the runtime can't check (a blade, an item that's on)
#define MAKER_PLACE_COND                                                                                    \
    (MODCOND_VARIANTS | MODCOND_ANY_LAYER | MODCOND_FINAL_HOURS | MODCOND_NOT_FINAL_HOURS | MODCOND_SPAWN | \
     MODCOND_ITEM | MODCOND_NOT_ITEM)

ModMakerState gModMaker;
ModMakerCast gModMakerCast[MOD_MAKER_CAST];

// A test build's start taken (the header's testStart: the first scene after power-on or a reset), and the game frame
// the live block last counted (GameState's frames: post and drawHud both write it each frame, one counts it)
static u8 sTestStarted;
static u8 sSongsRead; // The project's own songs given their places
static u32 sLiveFrame;

// The game about to begin again: a file opened, or a cycle (the Song of Time's, or after the moon fell); and the moon
// fallen in a test build, whose file is made anew then
#define MAKER_GOING_ON 0
#define MAKER_FILE_OPENED 1 // The next scene entered is the file's first (or the first since the moon fell)
#define MAKER_NEW_CYCLE 2   // The Song of Time's: the game begins it in South Clock Town
static u8 sBeginning;
static u8 sTestMoonFell;

// The progress of a file that begins in the project (the header's MOD_MAKER_BEGIN_HERE), kept as Link goes on: the
// frames he has been free for and those since it was kept last, what was kept (ModMaker_Progress), and a write to the
// flash going on
static u8 sKeeping;
static u8 sFreeFrames;
static u16 sKeptFrames;
static u32 sKept;

static u64 sBounce[(MAKER_BOUNCE + 0x10) / sizeof(u64)];

// The place records registered for the scene being entered, as the place module's lines (mod_place.h), and their end
static ModPlaceLine sLines[MOD_MAKER_SCENE_LINES + 1];

// The maker's scenes, by their number in the header
static const s16 sScenes[MOD_MAKER_SCENES] = {
    SCENE_MOD_MAKER_0,
    SCENE_MOD_MAKER_1,
    SCENE_MOD_MAKER_2,
    SCENE_MOD_MAKER_3,
};

// The maker's flags: each one's place flag (the runtime's rows of the save-flag registry, tools/mod_flags.py: the
// kept ones, then the cycle's), as maker/runtime/parts/core.py wrote their rows
static const u8 sFlagRows[MOD_MAKER_FLAGS] = { MOD_MAKER_FLAG_ROWS };
typedef char sModMakerFlagRowsKeep[(MOD_MAKER_FLAG_ROWS_KEEP == MOD_MAKER_FLAGS_KEEP) ? 1 : -1];
typedef char sModMakerFlagRowsCycle[(MOD_MAKER_FLAG_ROWS_CYCLE == MOD_MAKER_FLAGS_CYCLE) ? 1 : -1];

// The records' and the header's sizes, as makerkit writes them (maker/makerkit/pool.py and parts/places.py)
typedef char sModMakerHeaderSize[(sizeof(ModMakerHeader) == 0x200) ? 1 : -1];
typedef char sModMakerCastSize[(sizeof(ModMakerCast) == 0x24) ? 1 : -1];
typedef char sModMakerObjectRecSize[(sizeof(ModMakerObjectRec) == 0x10) ? 1 : -1];
typedef char sModMakerSongRecSize[(sizeof(ModMakerSongRec) == 0x30) ? 1 : -1];
typedef char sModMakerPlaceRecSize[(sizeof(ModMakerPlaceRec) == 0x38) ? 1 : -1];
typedef char sModMakerFlagSize[(sizeof(ModMakerFlag) == 0x4) ? 1 : -1];
typedef char sModMakerStartRecSize[(sizeof(ModMakerStartRec) == 0x68) ? 1 : -1];
typedef char sModMakerLiveSize[(sizeof(ModMakerLive) == 0x18) ? 1 : -1];
typedef char sModMakerLiveAt[(offsetof(ModMakerState, live) == 0x204) ? 1 : -1];

// A piece of the pool, wherever it is: read by the 16 bytes round it, a bounce buffer at a time
static void ModMaker_ReadRaw(void* dest, u32 off, u32 size) {
    u8* buf = (u8*)(((uintptr_t)sBounce + 0xF) & ~0xF);
    u8* out = dest;
    u32 start;
    u32 skip;
    u32 n;

    while (size != 0) {
        start = off & ~0xF;
        skip = off - start;
        n = MAKER_BOUNCE - skip;
        if (n > size) {
            n = size;
        }
        DmaMgr_RequestSync(buf, SEGMENT_ROM_START(mod_maker_pool) + start, ALIGN16(skip + n));
        bcopy(buf + skip, out, n);
        out += n;
        off += n;
        size -= n;
    }
}

s32 ModMaker_Read(void* dest, u32 off, u32 size) {
    if (!gModMaker.on || (off > gModMaker.header.size) || (size > gModMaker.header.size - off)) {
        return false;
    }
    ModMaker_ReadRaw(dest, off, size);
    return true;
}

s32 ModMaker_Count(s32 table) {
    if (!gModMaker.on || (table < 0) || (table >= MOD_MAKER_TABLES)) {
        return 0;
    }
    return gModMaker.header.table[table].count;
}

s32 ModMaker_Record(s32 table, s32 index, void* dest, u32 size) {
    ModMakerTable* t;
    u32 n;

    bzero(dest, size);
    if ((index < 0) || (index >= ModMaker_Count(table))) {
        return false;
    }
    t = &gModMaker.header.table[table];
    n = (size < t->size) ? size : t->size;
    return ModMaker_Read(dest, t->off + (u32)index * t->size, n);
}

uintptr_t ModMaker_BlobRom(u32 off, u32 size) {
    ModMakerTable* t = &gModMaker.header.table[MOD_MAKER_TABLE_BLOBS];
    u32 span;

    if (!gModMaker.on || (t->size != 0x10)) {
        return 0;
    }
    span = (u32)t->count * 0x10;
    if ((off > span) || (size > span - off) || (t->off > gModMaker.header.size) ||
        (span > gModMaker.header.size - t->off)) {
        return 0;
    }
    return SEGMENT_ROM_START(mod_maker_pool) + t->off + off;
}

void ModMaker_Flag(const ModMakerFlag* flag, ModBossFlag* out) {
    out->kind = MOD_FLAG_NONE;
    out->id = 0;
    switch (flag->kind) {
        case MOD_FLAG_SWITCH:
        case MOD_FLAG_CLEARED:
        case MOD_FLAG_CHEST:
        case MOD_FLAG_COLLECTIBLE:
            out->kind = flag->kind;
            out->id = flag->id;
            break;

        case MOD_FLAG_SAVED:
            if (flag->id < MOD_MAKER_FLAGS) {
                out->kind = MOD_FLAG_SAVED;
                out->id = sFlagRows[flag->id];
            }
            break;

        default:
            break;
    }
}

s32 ModMaker_FlagGet(PlayState* play, const ModMakerFlag* flag) {
    ModBossFlag f;

    ModMaker_Flag(flag, &f);
    return (f.kind != MOD_FLAG_NONE) && ModFlag_Get(play, &f);
}

void ModMaker_FlagPut(PlayState* play, const ModMakerFlag* flag, s32 on) {
    ModBossFlag f;

    ModMaker_Flag(flag, &f);
    if (f.kind != MOD_FLAG_NONE) {
        ModFlag_Put(play, &f, on);
    }
}

s32 ModMaker_InProject(PlayState* play) {
    s32 i;

    for (i = 0; i < MOD_MAKER_SCENES; i++) {
        if (play->sceneId == sScenes[i]) {
            return gModMaker.on;
        }
    }
    return false;
}

void ModMaker_PlayAs(s32 sceneId) {
    gModMaker.playsAs = sceneId;
}

s32 ModMaker_PlaysAs(PlayState* play) {
    return (gModMaker.playsAs != 0) ? gModMaker.playsAs : play->sceneId;
}

void ModMaker_IntroOf(PlayState* play, s32 fight, const u8* flags) {
    u16 key = (play->sceneId << 8) | ((fight + 1) & 0xFF);
    s32 i;

    if (gModMaker.introOf != key) {
        gModMaker.introOf = key;
        for (i = 0; i < 2; i++) {
            if (flags[i] != 0) {
                CLEAR_EVENTINF(flags[i]);
            }
        }
        // (and Ocarina of Time's marks of its bosses met)
        bzero(gModMakerOcarinaSave.eventChkInf, sizeof(gModMakerOcarinaSave.eventChkInf));
    }
}

/**
 * The project's own objects (OBJECT_MAKER_0 on) given their files, each only if the player's Ocarina ROM filled it in
 * (its mark is written): the game's object table has none for the rest, so nothing ever loads a hole
 */
static void ModMaker_ReadObjects(void) {
    ModMakerObjectRec rec;
    DmaEntry* dma;
    u32 mark;
    s32 count = ModMaker_Count(MOD_MAKER_TABLE_OBJECTS);
    s32 i;

    for (i = 0; (i < count) && (i < MOD_MAKER_OBJECTS); i++) {
        if (!ModMaker_Record(MOD_MAKER_TABLE_OBJECTS, i, &rec, sizeof(ModMakerObjectRec)) ||
            !ModMaker_Read(&mark, rec.markAt, sizeof(mark)) || (mark != rec.mark) || (mark == 0)) {
            continue;
        }
        dma = DmaMgr_FindDmaEntry(rec.file.vromStart);
        if ((dma == NULL) || (dma->file.vromStart != rec.file.vromStart) ||
            (dma->file.vromEnd != rec.file.vromEnd)) {
            continue;
        }
        gObjectTable[OBJECT_MAKER_0 + i].vromStart = rec.file.vromStart;
        gObjectTable[OBJECT_MAKER_0 + i].vromEnd = rec.file.vromEnd;
    }
}

/**
 * The project's own songs (NA_BGM_MAKER_SONG_0 on) given their places, once the audio thread has made its tables: each
 * line's sequence, font and samples are in the project's file for them if the player's Ocarina ROM filled it in (its mark
 * is written), and otherwise it's the game's song its record says, as a line of the game's own is another's
 */
static void ModMaker_ReadSongs(void) {
    ModMakerSongRec rec;
    AudioTableEntry* entry;
    DmaEntry* dma;
    u16* fonts = (u16*)gSequenceFontTable; // Each song's list of fonts: where it is in this table
    u32 mark;
    uintptr_t rom;
    s32 bank = gSampleBankTable.header.numEntries - MOD_BANK_SLOTS;
    s32 font;
    s32 seq;
    s32 i;

    if (sSongsRead || !gAudioCtxInitialized) {
        return;
    }
    sSongsRead = true;
    for (i = 0; (i < ModMaker_Count(MOD_MAKER_TABLE_SONGS)) && (i < MOD_MAKER_SONGS); i++) {
        if (!ModMaker_Record(MOD_MAKER_TABLE_SONGS, i, &rec, sizeof(ModMakerSongRec)) ||
            (rec.font >= MOD_MAKER_FONTS) || (rec.instead >= NA_BGM_MAKER_SONG_0)) {
            continue;
        }
        seq = NA_BGM_MAKER_SONG_0 + i;
        entry = &((AudioTable*)gSequenceTable)->entries[seq];
        dma = DmaMgr_FindDmaEntry(rec.file.vromStart);
        if (!ModMaker_Read(&mark, rec.markAt, sizeof(mark)) || (mark != rec.mark) || (mark == 0) || (dma == NULL) ||
            (dma->file.vromStart != rec.file.vromStart) || (dma->romEnd != 0)) {
            // (A line that's another's has that one's number, and no size: one deep only)
            if (((AudioTable*)gSequenceTable)->entries[rec.instead].size == 0) {
                rec.instead = ((AudioTable*)gSequenceTable)->entries[rec.instead].romAddr;
            }
            entry->romAddr = rec.instead;
            entry->size = 0;
            fonts[seq] = fonts[rec.instead];
            continue;
        }
        rom = dma->romStart;
        entry->romAddr = rom + rec.seqOff;
        entry->size = rec.seqSize;
        font = gSoundFontTable.header.numEntries - MOD_FONT_SLOTS + rec.font;
        gSequenceFontTable[fonts[seq]] = 1;
        gSequenceFontTable[fonts[seq] + 1] = font;
        entry = &gSampleBankTable.entries[bank];
        entry->romAddr = rom + rec.bankOff;
        entry->size = rec.bankSize;
        entry = &gSoundFontTable.entries[font];
        entry->romAddr = rom + rec.fontOff;
        entry->size = rec.fontSize;
        entry->shortData1 = (bank << 8) | 0xFF; // (its samples' bank, and no second one)
        entry->shortData2 = rec.fontCounts;
        entry->shortData3 = rec.fontSfx;
        AudioLoad_InitSoundFont(font);
    }
}

/**
 * The pool's header, read once: a project of this runtime's points the game's scene table at its scenes. Another
 * runtime's, or none, leaves everything as the runtime has it
 */
static void ModMaker_ReadHeader(void) {
    ModMakerHeader* header = &gModMaker.header;
    ModMakerScene* scene;
    SceneTableEntry* entry;
    DmaEntry* dma;
    s32 i;

    gModMaker.read = true;
    ModMaker_ReadRaw(header, 0, 0x10);
    if ((header->magic != MOD_MAKER_MAGIC) || (header->format != MOD_MAKER_FORMAT) ||
        (header->runtime != MOD_MAKER_RUNTIME_ID) || (header->size < sizeof(ModMakerHeader))) {
        bzero(header, sizeof(ModMakerHeader));
        return;
    }
    ModMaker_ReadRaw(header, 0, sizeof(ModMakerHeader));
    gModMaker.on = true;
    for (i = 0; i < MOD_MAKER_SCENES; i++) {
        scene = &header->scene[i];
        // Only a whole row of the file table: DmaMgr stops the game on a read it can't find, or of part of a
        // compressed file
        dma = DmaMgr_FindDmaEntry(scene->file.vromStart);
        if ((scene->file.vromEnd == 0) || (dma == NULL) || (dma->file.vromStart != scene->file.vromStart) ||
            (dma->file.vromEnd != scene->file.vromEnd)) {
            continue;
        }
        entry = &gSceneTable[sScenes[i]];
        entry->segment.vromStart = scene->file.vromStart;
        entry->segment.vromEnd = scene->file.vromEnd;
        entry->titleTextId = scene->titleTextId;
        entry->drawConfig = scene->drawConfig;
    }
    ModMaker_ReadObjects();
    ModMakerOcarina_Read();
}

/**
 * What Link has past the game's opening, for a file that never plays it: Tatl, and the marks the game's own debug file
 * has for it (Sram_InitDebugSave: her second cycle's lines, South Clock Town entered, the clock tower's door)
 */
static void ModMaker_PastOpening(void) {
    gSaveContext.save.hasTatl = true;
    SET_WEEKEVENTREG(WEEKEVENTREG_15_20);
    SET_WEEKEVENTREG(WEEKEVENTREG_31_04);
    SET_WEEKEVENTREG(WEEKEVENTREG_59_04);
    gSaveContext.save.saveInfo.permanentSceneFlags[SCENE_INSIDETOWER].switch0 |= 1;
}

/**
 * What the project says Link begins with (its start record), over the new file's own: his items and their counts, what
 * holds them, his songs, sword, shield, hearts, magic and rupees, and what's on his buttons. A slot or a button the
 * record leaves empty is the new file's
 */
static void ModMaker_BeginWith(void) {
    ModMakerStartRec rec;
    SaveInfo* info = &gSaveContext.save.saveInfo;
    s32 i;

    if (!ModMaker_Record(MOD_MAKER_TABLE_START, 0, &rec, sizeof(ModMakerStartRec))) {
        return;
    }
    for (i = 0; i < MOD_MAKER_START_ITEMS; i++) {
        if (rec.items[i] != ITEM_NONE) {
            info->inventory.items[i] = rec.items[i];
        }
    }
    for (i = 0; i < MOD_MAKER_START_AMMO; i++) {
        if (rec.ammo[i] > 0) {
            info->inventory.ammo[i] = rec.ammo[i];
        }
    }
    for (i = 0; i < MOD_MAKER_START_UPGRADES; i++) {
        if (rec.upgrades[i] != 0) {
            Inventory_ChangeUpgrade(i, rec.upgrades[i]);
        }
    }
    info->inventory.questItems |= rec.questItems;
    for (i = 0; i < MOD_MAKER_ITEM_SLOTS; i++) {
        if (rec.own & (1 << i)) {
            ModItem_Give(NULL, ModMakerItem_Id(i)); // (its flag alone: none of them does more as it's given)
        }
    }
    if (rec.equipment & MOD_MAKER_START_EQUIPS) {
        info->equips.equipment = rec.equipment & ~MOD_MAKER_START_EQUIPS;
        info->playerData.swordHealth = 100;                             // (the Razor Sword's edge)
        BUTTON_ITEM_EQUIP(0, EQUIP_SLOT_B) = rec.buttons[EQUIP_SLOT_B]; // (nothing, where he has no sword)
    }
    if (rec.health != 0) {
        info->playerData.healthCapacity = info->playerData.health = CLAMP(rec.health, 0x10, 0x140);
    }
    info->playerData.rupees = CLAMP_MAX(rec.rupees, 500);
    if (rec.magic != 0) {
        // Full, its meter made as a file's opened (magicLevel 0: Interface_Update)
        info->playerData.isMagicAcquired = true;
        info->playerData.isDoubleMagicAcquired = (rec.magic > 1);
        info->playerData.magicLevel = 0;
        info->playerData.magic = MAGIC_NORMAL_METER * ((rec.magic > 1) ? 2 : 1);
    }
    if (rec.defense) {
        info->playerData.doubleDefense = true;
        info->inventory.defenseHearts = 20;
    }
    for (i = EQUIP_SLOT_C_LEFT; i <= EQUIP_SLOT_C_RIGHT; i++) {
        if (rec.buttons[i] != ITEM_NONE) {
            BUTTON_ITEM_EQUIP(0, i) = rec.buttons[i];
            C_SLOT_EQUIP(0, i) = rec.slots[i];
        }
    }
}

/**
 * A new file made (the file select's, before it's written; a test build's too): where the project's game begins past
 * the opening, what Link has by then. In Clock Town he has been through the first cycle, so the file opens at the first
 * day's dawn there (Sram_OpenSave), with the ocarina, its two songs and the Deku Mask. Then what the project gives him
 * to begin with: a game that begins as the game does gives him nothing, but a test of it begins in the project, with
 * what he's meant to have by then
 */
void ModMaker_OnNewFile(void) {
    if (!gModMaker.on) {
        return;
    }
    if (gModMaker.header.begin == MOD_MAKER_BEGIN_GAME) {
        if (sTestStarted) {
            ModMaker_BeginWith();
        }
        return;
    }
    ModMaker_PastOpening();
    if (gModMaker.header.begin == MOD_MAKER_BEGIN_TOWN) {
        gSaveContext.save.isFirstCycle = true;
        INV_CONTENT(ITEM_OCARINA_OF_TIME) = ITEM_OCARINA_OF_TIME;
        INV_CONTENT(ITEM_MASK_DEKU) = ITEM_MASK_DEKU;
        BUTTON_ITEM_EQUIP(0, EQUIP_SLOT_C_LEFT) = ITEM_OCARINA_OF_TIME;
        C_SLOT_EQUIP(0, EQUIP_SLOT_C_LEFT) = SLOT_OCARINA;
        SET_QUEST_ITEM(QUEST_SONG_TIME);
        SET_QUEST_ITEM(QUEST_SONG_HEALING);
    }
    ModMaker_BeginWith();
}

void ModMaker_OnFileLoad(void) {
    sBeginning = MAKER_FILE_OPENED;
}

// (also as a file's opened, before the row above)
void ModMaker_OnCycleReset(void) {
    sBeginning = MAKER_NEW_CYCLE;
}

/**
 * The moon fallen: the game reads the file back from the flash (Sram_ResetSaveFromMoonCrash, in its last cutscene of
 * it), so the scene entered next is the file's first again (in the game's own: the clock tower, the mask salesman
 * waiting). A test build's is no file's (ModMaker_TestFile: its pages would be read past the table's end), so the first
 * file's pages are read and a new save put in their place; the test starts again (ModMaker_OnSceneEnter)
 */
void ModMaker_OnMoonCrashBefore(void) {
    if (gSaveContext.fileNum == 0xFF) {
        gSaveContext.fileNum = 0;
        sTestMoonFell = true;
    }
}

void ModMaker_OnMoonCrashAfter(void) {
    s32 cutsceneIndex = gSaveContext.save.cutsceneIndex;

    sBeginning = MAKER_FILE_OPENED;
    if (sTestMoonFell) {
        Sram_InitNewSave();
        gSaveContext.save.cutsceneIndex = cutsceneIndex;
        gSaveContext.fileNum = 0xFF;
    }
}

// The first day's morning (not 6:00 itself, where the clock's actor swaps night for day at once)
static void ModMaker_FirstMorning(void) {
    gSaveContext.save.day = 1;
    gSaveContext.save.eventDayCount = 1;
    gSaveContext.save.time = CLOCK_TIME(8, 0);
    gSaveContext.save.isNight = false;
}

// Where a project's first door in Termina is put (the editor's)
#define MAKER_TOWN_DOOR_X -398
#define MAKER_TOWN_DOOR_Z -521
#define MAKER_TOWN_DOOR_YAW 157

/**
 * The way back out (an exit 0xFFFF) of a game that starts in the project, where Link came in by no door of the game's:
 * marked as one of the project's own doors marks it, at its first with a way back, or in South Clock Town with none
 */
static void ModMaker_MarkWayOut(void) {
    static const u8 sNoEntrances[] = { // The rows the game's table of entrances leaves empty (nothing to read a scene from)
        ENTR_SCENE_UNSET_08, ENTR_SCENE_UNSET_09, ENTR_SCENE_UNSET_0B, ENTR_SCENE_UNSET_0C,
        ENTR_SCENE_UNSET_0D, ENTR_SCENE_UNSET_0F, ENTR_SCENE_UNSET_2E, ENTR_SCENE_UNSET_37,
    };
    ModMakerPlaceRec rec;
    s32 i;
    s32 none;

    for (i = 0; i < ModMaker_Count(MOD_MAKER_TABLE_PLACES); i++) {
        if (ModMaker_Record(MOD_MAKER_TABLE_PLACES, i, &rec, sizeof(rec)) && (rec.what == MODPLACE_DOOR) &&
            (rec.flags & MODPLACE_WAY_BACK)) {
            break;
        }
    }
    if (i == ModMaker_Count(MOD_MAKER_TABLE_PLACES)) {
        rec.sceneId = SCENE_CLOCKTOWER;
        rec.room = 0;
        rec.pos.x = MAKER_TOWN_DOOR_X;
        rec.pos.y = 0;
        rec.pos.z = MAKER_TOWN_DOOR_Z;
        rec.rot.y = MAKER_TOWN_DOOR_YAW;
    }
    for (i = 0, none = 0; i < ENTR_SCENE_MAX; i++) {
        if ((none < ARRAY_COUNT(sNoEntrances)) && (i == sNoEntrances[none])) {
            none++;
        } else if (Entrance_GetSceneIdAbsolute(i << 9) == rec.sceneId) { // (ENTRANCE's own: its scene, and spawn 0)
            ModPlace_MarkWayOut(i << 9, rec.room, &rec.pos, rec.rot.y);
            return;
        }
    }
}

/**
 * Whether a file that begins in the project, opened or at a new cycle, is made ready to: it starts at the project's
 * start (a test build's: the test's) instead of where the game sends it (its opening, South Clock Town), on the first
 * day's morning, with three hearts at least. An owl's save goes back to its statue as ever
 */
static s32 ModMaker_BeginsHere(void) {
    if ((gModMaker.header.begin != MOD_MAKER_BEGIN_HERE) || (gModMaker.header.start == 0) ||
        gSaveContext.save.isOwlSave) {
        return false;
    }
    ModMaker_FirstMorning();
    gSaveContext.save.playerForm = PLAYER_FORM_HUMAN;
    if (gSaveContext.save.saveInfo.playerData.health < 0x30) {
        gSaveContext.save.saveInfo.playerData.health = 0x30;
    }
    sKept = 0;
    ModMaker_MarkWayOut();
    return true;
}

/**
 * A test build's new file, made in RAM as the game makes one and opens it (never written to the flash): the game's
 * new save (Sram_InitNewSave: human Link, three hearts, the Kokiri Sword on B and the Kokiri Sword and Hero's Shield
 * as his gear), the mod's rows for a new file (Sram_InitSave's), its name and mark as the file select writes them, the
 * mod's rows for a file loaded and its save read (Sram_OpenSave's), the first day's morning, and what the file select
 * sets as it opens a file (FileSelect_LoadGame's). No file's: fileNum 0xFF, as the game's own map select's file, so
 * the Song of Time and an owl save write nothing, and flashSaveAvailable false, so the pause menu's save writes
 * nothing either
 */
static void ModMaker_TestFile(void) {
    static const u8 sName[] = { 0x15, 0x12, 0x17, 0x14, 0x3E, 0x3E, 0x3E, 0x3E }; // "LINK    " (the file select's)
    static const u8 sNewf[] = { 'Z', 'E', 'L', 'D', 'A', '3' };
    s32 i;

    Sram_InitNewSave();
    ModHooks_OnNewFile();
    for (i = 0; i < ARRAY_COUNT(sName); i++) {
        gSaveContext.save.saveInfo.playerData.playerName[i] = sName[i];
    }
    for (i = 0; i < ARRAY_COUNT(sNewf); i++) {
        gSaveContext.save.saveInfo.playerData.newf[i] = sNewf[i];
    }
    ModHooks_OnFileLoad();
    ModHooks_OnSaveRead();
    ModMaker_PastOpening();
    gSaveContext.save.saveInfo.playerData.magicLevel = 0;
    gSaveContext.save.playerForm = PLAYER_FORM_HUMAN;
    ModMaker_FirstMorning();
    gSaveContext.fileNum = 0xFF;
    gSaveContext.flashSaveAvailable = false;
    // FileSelect_LoadGame's, but for the timers (all off) and the forced sequence (none): as SaveContext_Init left them
    // at power-on or the reset, the first scene being entered now (and the kit owns them: ModTimer, ModMusic)
    gSaveContext.gameMode = GAMEMODE_NORMAL;
    gSaveContext.respawn[RESPAWN_MODE_DOWN].entrance = ENTR_LOAD_OPENING;
    gSaveContext.seqId = (u8)NA_BGM_DISABLED;
    gSaveContext.ambienceId = AMBIENCE_ID_DISABLED;
    gSaveContext.showTitleCard = true;
    gSaveContext.dogParams = 0;
    gSaveContext.prevHudVisibility = HUD_VISIBILITY_ALL;
    gSaveContext.nayrusLoveTimer = 0;
    gSaveContext.healthAccumulator = 0;
    gSaveContext.magicFlag = 0;
    gSaveContext.skyboxTime = CLOCK_TIME(0, 0);
    gSaveContext.nextTransitionType = TRANS_NEXT_TYPE_DEFAULT;
    gSaveContext.cutsceneTrigger = 0;
    gSaveContext.chamberCutsceneNum = 0;
    gSaveContext.nextDayTime = NEXT_TIME_NONE;
    gSaveContext.retainWeatherMode = false;
    gSaveContext.buttonStatus[EQUIP_SLOT_B] = BTN_ENABLED;
    gSaveContext.buttonStatus[EQUIP_SLOT_C_LEFT] = BTN_ENABLED;
    gSaveContext.buttonStatus[EQUIP_SLOT_C_DOWN] = BTN_ENABLED;
    gSaveContext.buttonStatus[EQUIP_SLOT_C_RIGHT] = BTN_ENABLED;
    gSaveContext.buttonStatus[EQUIP_SLOT_A] = BTN_ENABLED;
    gSaveContext.hudVisibilityForceButtonAlphasByStatus = false;
    gSaveContext.nextHudVisibility = HUD_VISIBILITY_IDLE;
    gSaveContext.hudVisibility = HUD_VISIBILITY_IDLE;
    gSaveContext.hudVisibilityTimer = 0;
    gSaveContext.save.saveInfo.playerData.tatlTimer = 0;
}

/**
 * A scene about to be entered, before its file is read: the pool's header read at the first (the title demo's), and in
 * a test build (the header's testStart) that first scene is the test's start instead, with a new file made in RAM
 * (ModMaker_TestFile): once after power-on or a reset (a reset clears this module's state with the code segment's), and
 * again after the moon fell in it. In a game that begins in the project, the first scene of a file opened, or of a new
 * cycle, is the project's start instead (ModMaker_BeginsHere)
 */
void ModMaker_OnSceneEnter(void) {
    if (!gModMaker.read) {
        ModMaker_ReadHeader();
    }
    if (sKeeping) { // (ModMaker_KeepProgress waits for it as a scene change begins: only a way out it doesn't see)
        SysFlashrom_AwaitResult();
        sKeeping = false;
    }
    ModMaker_ReadSongs();
    if (!gModMaker.on) {
        return;
    }
    if ((gModMaker.header.testStart != 0) &&
        (sTestStarted ? sTestMoonFell : (gSaveContext.gameMode == GAMEMODE_TITLE_SCREEN))) {
        sTestStarted = true;
        sTestMoonFell = false;
        ModMaker_TestFile();
        ModMaker_MarkWayOut();
        sBeginning = MAKER_GOING_ON;
        ModScene_EnterInstead(gModMaker.header.testStart);
        return;
    }
    if ((gSaveContext.gameMode == GAMEMODE_NORMAL) &&
        ((sBeginning == MAKER_FILE_OPENED) ||
         ((sBeginning == MAKER_NEW_CYCLE) && (gSaveContext.save.entrance == ENTRANCE(SOUTH_CLOCK_TOWN, 0))))) {
        sBeginning = MAKER_GOING_ON;
        if (ModMaker_BeginsHere()) {
            ModScene_EnterInstead(sTestStarted ? gModMaker.header.testStart : gModMaker.header.start);
        }
    }
}

// What Link must be for his progress to be kept: free, with nothing being given to him (a chest's flag is set before its
// thing is his), for so many frames; and the frames from one time to the next
#define MAKER_KEEP_NEEDS                                                                                          \
    (MOD_LINK_NO_CUTSCENE | MOD_LINK_NOT_IN_CS_MODE | MOD_LINK_NO_TEXT_BOX | MOD_LINK_NOT_TALKING | MOD_LINK_ALIVE | \
     MOD_LINK_HAS_CONTROLS | MOD_LINK_NO_TRANSITION | MOD_LINK_NOT_GRABBED)
#define MAKER_KEEP_FREE 20
#define MAKER_KEEP_EVERY 100

/**
 * What there is to keep, as one number: the scene's flags and what's in the file but Link's health, magic, rupees and
 * arrows (a shot is no progress)
 */
static u32 ModMaker_Progress(PlayState* play) {
    ActorContextSceneFlags* flags = &play->actorCtx.sceneFlags;
    SaveInfo* info = &gSaveContext.save.saveInfo;
    u32 sum = play->sceneId;

    sum = (sum * 31) + flags->chest;
    sum = (sum * 31) + flags->switches[0];
    sum = (sum * 31) + flags->switches[1];
    sum = (sum * 31) + flags->collectible[0];
    sum = (sum * 31) + flags->clearedRoom;
    sum = (sum * 31) + info->inventory.questItems;
    sum = (sum * 31) + info->inventory.upgrades;
    sum = (sum * 31) + info->playerData.healthCapacity;
    sum = (sum * 31) + Sram_CalcChecksum(info->inventory.items, sizeof(info->inventory.items));
    sum = (sum * 31) + Sram_CalcChecksum(info->inventory.dungeonKeys, sizeof(info->inventory.dungeonKeys));
    return (sum * 31) + Sram_CalcChecksum(&info->modSave, sizeof(info->modSave));
}

/**
 * A file that begins in the project has its progress kept as Link goes on: in the project's scenes, soon after something
 * is done or found. It's written as the game's new cycle's save is (the file, and its copy), while the game goes on; a
 * scene change waits for it, the buffer it's written from being the scene's. The file opens at the project's start again
 * (ModMaker_BeginsHere)
 */
static void ModMaker_KeepProgress(PlayState* play) {
    s32 file = gSaveContext.fileNum;
    u32 now;

    if (sKeeping) {
        // (IsBusy, by its name in the game's code, says it's done)
        if ((SysFlashrom_IsBusy() != 0) || (play->transitionTrigger != TRANS_TRIGGER_OFF)) {
            SysFlashrom_AwaitResult();
            sKeeping = false;
        }
        return;
    }
    if (sKeptFrames < MAKER_KEEP_EVERY) {
        sKeptFrames++;
    }
    if ((gModMaker.header.begin != MOD_MAKER_BEGIN_HERE) || (file > 1) || !gSaveContext.flashSaveAvailable ||
        (gModMaker.live.makerScene == MOD_MAKER_LIVE_GAME_SCENE) || !ModLink_CanAct(play, MAKER_KEEP_NEEDS)) {
        sFreeFrames = 0;
        return;
    }
    if ((++sFreeFrames < MAKER_KEEP_FREE) || (sKeptFrames < MAKER_KEEP_EVERY)) {
        return;
    }
    sFreeFrames = 0;
    now = ModMaker_Progress(play);
    if (now == sKept) {
        return;
    }
    sKept = now;
    sKeptFrames = 0;
    gSaveContext.save.isOwlSave = false; // (an owl's save once opened still says it's one)
    Play_SaveCycleSceneFlags(play);
    func_80145698(&play->sramCtx);
    SysFlashrom_WriteAsync(play->sramCtx.saveBuf, gFlashSaveStartPages[file * 2], gFlashSpecialSaveNumPages[file * 2]);
    sKeeping = true;
}

/**
 * The live block (mod_maker.h's ModMakerLive), written each frame of Play from both rows below (post: after Player's
 * update, in stopped time too; drawHud: also while the game is paused), its frames counted once a game frame
 */
static void ModMaker_Live(PlayState* play) {
    ModMakerLive* live = &gModMaker.live;
    Player* player = GET_PLAYER(play);
    s32 i;

    if ((live->magic != MOD_MAKER_LIVE_MAGIC) || (play->state.frames != sLiveFrame)) {
        live->frames++;
    }
    sLiveFrame = play->state.frames;
    live->magic = MOD_MAKER_LIVE_MAGIC;
    live->sceneId = play->sceneId;
    live->room = play->roomCtx.curRoom.num;
    live->booted = sTestStarted;
    live->entrance = gSaveContext.save.entrance;
    live->makerScene = MOD_MAKER_LIVE_GAME_SCENE;
    for (i = 0; i < MOD_MAKER_SCENES; i++) {
        if (play->sceneId == sScenes[i]) {
            live->makerScene = i;
        }
    }
    live->health = gSaveContext.save.saveInfo.playerData.health / 0x10;
    if (player != NULL) {
        live->pos.x = player->actor.world.pos.x;
        live->pos.y = player->actor.world.pos.y;
        live->pos.z = player->actor.world.pos.z;
    }
}

void ModMaker_Post(PlayState* play, Player* player) {
    ModMaker_Live(play);
    ModMaker_KeepProgress(play);
}

void ModMaker_DrawHud(PlayState* play) {
    ModMaker_Live(play);
}

/**
 * The cast row naming a person, or NULL (mod_maker.h, ModMakerCast)
 */
ModMakerCast* ModMaker_CastOf(s32 person) {
    s32 i;

    for (i = 0; i < MOD_MAKER_CAST; i++) {
        if ((gModMakerCast[i].person >= 0) && (gModMakerCast[i].person == person)) {
            return &gModMakerCast[i];
        }
    }
    return NULL;
}

/**
 * The project's scene's own flag that's set from the start (ModMakerScene's on), before the scene's flags are read
 */
static void ModMaker_FlagOn(s32 scene) {
    CycleSceneFlags* flags = &gSaveContext.cycleSceneFlags[scene];
    s32 on;
    s32 i;

    for (i = 0; i < MOD_MAKER_SCENES; i++) {
        on = gModMaker.header.scene[i].on;
        if ((scene != sScenes[i]) || (on == 0) || (on > MOD_MAKER_SCENE_ON)) {
            continue;
        }
        if (on < 0x20) {
            flags->switch0 |= 1 << on;
        } else {
            flags->switch1 |= 1 << (on - 0x20);
        }
    }
}

/**
 * A new scene, before the place module's start: the place records whose scene it is registered as its lines (none:
 * the registered table taken away)
 */
void ModMaker_OnSceneStart(PlayState* play) {
    ModMakerPlaceRec rec;
    ModPlaceLine* line;
    s32 count = ModMaker_Count(MOD_MAKER_TABLE_PLACES);
    s32 scene = Play_GetOriginalSceneId(play->sceneId);
    s32 n = 0;
    s32 i;

    ModMaker_FlagOn(scene);
    gModMaker.playsAs = 0; // (the last scene's fight went with it)

    // A cutscene's cast given back (its cutscene went with the last scene)
    for (i = 0; i < MOD_MAKER_CAST; i++) {
        gModMakerCast[i].person = -1;
        gModMakerCast[i].anim = NULL;
        gModMakerCast[i].pose = NULL;
    }

    for (i = 0; (i < count) && (n < MOD_MAKER_SCENE_LINES); i++) {
        if (!ModMaker_Record(MOD_MAKER_TABLE_PLACES, i, &rec, sizeof(rec))) {
            break;
        }
        if ((rec.condFlags & MODCOND_VARIANTS) ? (Play_GetOriginalSceneId(rec.sceneId) != scene)
                                               : (rec.sceneId != play->sceneId)) {
            continue;
        }
        line = &sLines[n++];
        bzero(line, sizeof(ModPlaceLine));
        line->what = rec.what;
        line->room = rec.room;
        line->flags = rec.flags;
        line->exit = rec.exit;
        line->actorId = rec.actorId;
        line->newId = rec.newId;
        line->params = rec.params;
        line->objectId = rec.objectId;
        line->pos = rec.pos;
        line->rot = rec.rot;
        line->newPos = rec.newPos;
        line->entrance = rec.entrance;
        line->cond.sceneId = rec.sceneId;
        line->cond.flags = rec.condFlags & MAKER_PLACE_COND;
        line->cond.halfDays = rec.halfDays;
        line->cond.timeFrom = rec.timeFrom;
        line->cond.timeTo = rec.timeTo;
        line->cond.forms = rec.forms;
        line->cond.mask = rec.mask;
        ModMaker_Flag(&rec.need, &line->cond.need);
        ModMaker_Flag(&rec.unless, &line->cond.unless);
        line->cond.item = rec.item;
        line->cond.spawn = rec.spawn;
    }
    sLines[n].what = MODPLACE_NONE;
    ModPlace_AddLines((n != 0) ? sLines : NULL);
}

/**
 * Message_FindMessageNES, first: a project's message (MOD_MAKER_TEXT_FIRST on) found in the text bank's index, its
 * place set on the font as the game's lookup sets it (from message_data_static's start: the pool is past it)
 */
s32 ModMaker_FindMessage(PlayState* play, u16 textId) {
    Font* font = &play->msgCtx.font;
    ModMakerHeader* header = &gModMaker.header;
    u32 at[2];
    u32 n;

    if (!gModMaker.on || (textId < MOD_MAKER_TEXT_FIRST)) {
        return false;
    }
    n = textId - MOD_MAKER_TEXT_FIRST;
    if ((n >= header->textCount) || !ModMaker_Read(at, header->text.off + n * sizeof(u32), sizeof(at)) ||
        (at[1] < at[0]) || (at[1] - at[0] > sizeof(font->msgBuf)) || (at[1] > header->text.size)) {
        return false;
    }
    font->messageStart = (SEGMENT_ROM_START(mod_maker_pool) + header->text.off + at[0]) -
                         SEGMENT_ROM_START(message_data_static);
    font->messageEnd = at[1] - at[0];
    return true;
}
