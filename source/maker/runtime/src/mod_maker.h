#ifndef MOD_MAKER_H
#define MOD_MAKER_H

#include "ultra64.h"
#include "z64math.h"

struct PlayState;
struct Player;
struct ModBossFlag;

/**
 * Mod: the Zelda maker's runtime (maker/README.md): what lets a maker project, written by the app as data with no
 * compiler, be a part of the game. The runtime is built once with the decomp's toolchain (maker/build-runtime.sh);
 * makerkit (maker/makerkit/) writes a project into it.
 *
 * The pool: one file of the ROM, mod_maker_pool, the last of the ROM layout, so its VROM can grow past every other
 * file's. In the runtime it's 16 bytes of zeros (no project). makerkit puts a project's pool past the end of the ROM
 * (the ROM grows, up to 64 MB) and points the pool's row of the file table at it, uncompressed: every part of the
 * project is a span of it (ModMakerSpan, from the pool's start), read a piece at a time (ModMaker_Read). It starts with
 * the header (ModMakerHeader), which this module reads once, as the first scene is entered:
 * - the maker's scenes (MOD_MAKER_SCENES, SCENE_MOD_MAKER_0 to _3, each with MOD_MAKER_SPAWNS entrances): a scene the
 *   project has is a file of its own, written in the game's own format, and so is each of its rooms (up to
 *   MOD_MAKER_ROOMS): each one a row of the ROM's file table (dmadata), compressed (Yaz0) when that makes it smaller,
 *   so DmaMgr reads them as it reads the game's own. The header names the scene file's place (its VROMs); its room
 *   list names its rooms'. The game's scene table is pointed at the scene file, with its title and draw config. A
 *   scene the project hasn't keeps the runtime's own stand-in hall;
 * - the tables: a project's records, a table each (MOD_MAKER_TABLE_*), each record the size its table says, read by
 *   index (ModMaker_Record). An actor of the maker's (En_Maker_*) takes its record's index as its params;
 * - the text bank: the project's messages, MOD_MAKER_TEXT_FIRST on, found by the game's message lookup
 *   (ModHooks_FindMessage) in the bank's index and read from the pool, in the game's own message format;
 * - the places: lines of the scene additions table (mod_place.h), a record each (ModMakerPlaceRec), registered with the
 *   place module for the scene being entered (ModPlace_AddLines): a door or a grotto into the maker's scenes, an enemy
 *   or a chest put into a room of the game's.
 * The maker's flags (MOD_MAKER_FLAGS) are place flags of the runtime's own (MOD_PLACE_FLAG_MAKER_KEEP_* and _CYCLE_*),
 * named in a record by their number (ModMakerFlag).
 *
 * A project written for another build of the runtime (its header's `runtime` not MOD_MAKER_RUNTIME_ID) is left out
 * whole, as if there were none: the actors' and scenes' ids it names may not be this build's.
 *
 * Start here: a test build (makerkit's build with `test`, for the maker's own play: never shared) has the header's
 * testStart, an entrance. The first scene entered after power-on or a reset, the title demo's, is that entrance
 * instead, with a new file made in RAM as the game makes one (Sram_InitNewSave, the mod's new-file, file-load and
 * save-read rows, then what the file select sets as it opens a file): human Link with the Kokiri Sword and the Hero's
 * Shield, on B and as his gear, three hearts, the first day's morning with the clock running, gameMode normal. It's
 * never written to the flash: no file's (fileNum 0xFF, the game's own map select's), and no save prompt writes it
 * (flashSaveAvailable false). The shared build's header has 0 there, and boots to the title as ever.
 */

#define MOD_MAKER_MAGIC 0x4D4B5233 // "MKR3": the pool's header, once makerkit wrote a project in
#define MOD_MAKER_FORMAT 3 // 3: the scenes' and rooms' files are files of their own (2: spans of the pool)

#define MOD_MAKER_SCENES 4    // The maker's scenes (SCENE_MOD_MAKER_0 to _3): of the seven scenes the save has room for
                              // past the game's, the three left are the trial build's (scripts/check.sh's trial copy)
#define MOD_MAKER_SCENE_SLOTS 7 // The header's room for scenes (a later runtime may have more)
#define MOD_MAKER_SPAWNS 32   // Each one's entrances (ENTRANCE(MOD_MAKER_n, spawn)), its spawns 0 to 31: all an
                              // entrance's 5 bits of spawn have (tools/scenekit.py's SPAWNS_MAX)
#define MOD_MAKER_ROOMS 32    // Each one's rooms, at most
// The rows of the ROM's file table (dmadata) the runtime keeps for a project's files: a scene file and its rooms' for
// each scene. They're rows of zeros after the table's end (src/dmadata/dmadata.c's padding, made longer by the core
// part, maker/runtime/parts/core.py), never read while they're empty: DmaMgr reads the table up to its first row
// whose vromEnd is 0. makerkit writes a project's rows there, from the end's row on, and the end after them
#define MOD_MAKER_FILE_ROWS (MOD_MAKER_SCENES * (1 + MOD_MAKER_ROOMS) + MOD_MAKER_OBJECTS + 2)
// (2: its songs', and its creatures of Ocarina's)
// The objects of a project's own (OBJECT_MAKER_0 on, lines of the game's object table after the kit's, empty in the
// runtime): each one of Ocarina of Time's models, a file the shared game has as zeros (a hole) and the player's own
// Ocarina ROM fills (the kit's fill, tools/fillkit.py). ModMaker_ReadHeader gives a line its file only once its hole is
// marked filled: until then there's no such object, and what would be drawn with it is a crystal (maker_model.inc.c)
#define MOD_MAKER_OBJECTS 48
// A project's own songs (Ocarina of Time's, with their own instruments): lines kept at the end of the sequence table
// (NA_BGM_MAKER_SONG_0 on, maker/runtime/parts/music.py's), and rows of the soundfont table for their fonts (as many as
// the game's status arrays have left, mod_font_slots.h) and one of the sample banks'. ModMaker_ReadSongs gives each its
// place once their file is filled from the player's own Ocarina ROM; until then a line plays the game's song its record
// says
#define MOD_MAKER_SONGS 12
#define MOD_MAKER_FONTS 7
#define MOD_MAKER_TABLES 32   // Tables of records
#define MOD_MAKER_TEXT_FIRST 0x4000 // The project's messages' ids: MOD_MAKER_TEXT_FIRST + the bank's index. Past the
                                    // game's (to 0x354C) and the kit's (0x3E00-0x3EFF), and below 0x4E20, where
                                    // Message_OpenText reads a message as the credits' (staff_message_data_static)
#define MOD_MAKER_TEXT_MAX 0x0E00
// The maker's flags (maker/runtime/parts/core.py's FLAGS_KEEP and FLAGS_CYCLE): every place flag of the save's
// (modSave.placeFlags: 64 kept, 64 for the cycle) that the runtime's parts and the trial build don't take. The
// runtime's parts take one of each (a person's piece of heart sold, an event solved) and scripts/check.sh's trial copy,
// built on the runtime, two kept and five for the cycle
#define MOD_MAKER_FLAGS_KEEP 61  // The maker's flags 0 to 60: kept through the Song of Time
#define MOD_MAKER_FLAGS_CYCLE 58 // 61 to 118: cleared by it
#define MOD_MAKER_FLAGS (MOD_MAKER_FLAGS_KEEP + MOD_MAKER_FLAGS_CYCLE)
#define MOD_MAKER_SCENE_LINES 64 // Place records registered for one scene (more are left out). The place module takes
                                 // this many more lines a scene than the kit's own (core.py: its SCENE_LINES_MAX)

// The tables (ModMakerHeader's `table`): each a part's records, a struct of its own (its size the table's, checked by
// makerkit against maker/runtime.json's)
typedef enum ModMakerTableId {
    /*  0 */ MOD_MAKER_TABLE_PLACES, // ModMakerPlaceRec: scene additions (mod_place.h's lines)
    /*  1 */ MOD_MAKER_TABLE_THINGS, // En_Maker_Thing's records
    /*  2 */ MOD_MAKER_TABLE_EVENTS, // Puzzle pieces and dungeon logic (En_Maker_Event)
    /*  3 */ MOD_MAKER_TABLE_DOORS,  // Ways to an entrance (En_Maker_Door)
    /*  4 */ MOD_MAKER_TABLE_PEOPLE, // People (En_Maker_Person)
    /*  5 */ MOD_MAKER_TABLE_TALKS,  // Their talks' nodes
    /*  6 */ MOD_MAKER_TABLE_HOURS,  // Their hours
    /*  7 */ MOD_MAKER_TABLE_SHOPS,  // Their shops' stock
    /*  8 */ MOD_MAKER_TABLE_BOSSES, // Bosses (Boss_Maker)
    /*  9 */ MOD_MAKER_TABLE_CARDS,  // Their attack cards
    /* 10 */ MOD_MAKER_TABLE_ITEMS,  // The project's items
    /* 11 */ MOD_MAKER_TABLE_BLOBS,  // Variable-sized data a record points into (an offset into this table's span)
    /* 12 */ MOD_MAKER_TABLE_CUTSCENES, // Cutscenes (En_Maker_Cutscene)
    /* 13 */ MOD_MAKER_TABLE_CLIPS,     // Their clips
    /* 14 */ MOD_MAKER_TABLE_POSE_KEYS, // Their pose clips' keys (the pose layer's bends at a frame)
    /* 15 */ MOD_MAKER_TABLE_MODELS,    // The game's models things and people are drawn as (mod_maker_model.h)
    /* 16 */ MOD_MAKER_TABLE_OBJECTS,   // The project's own objects (ModMakerObjectRec), OBJECT_MAKER_0's the first
    /* 17 */ MOD_MAKER_TABLE_BODIES,    // What fights: a model with a pose for each thing it does (mod_maker_fight.h)
    /* 18 */ MOD_MAKER_TABLE_CREATURES, // Creatures (En_Maker_Creature)
    /* 19 */ MOD_MAKER_TABLE_SONGS,     // The project's own songs (ModMakerSongRec), NA_BGM_MAKER_SONG_0's the first
    /* 20 */ MOD_MAKER_TABLE_FIGHTS,    // The game's own fights (Boss_Maker_Game)
    /* 21 */ MOD_MAKER_TABLE_HELPERS,   // What each is fought with: actors of the game's beside its boss
    /* 22 */ MOD_MAKER_TABLE_START,     // What Link begins with (ModMakerStartRec): one record, or none
    /* 23 */ MOD_MAKER_TABLE_OCARINA,   // Ocarina of Time's creatures by their own code (mod_maker_ocarina.h)
    /* 32 */ MOD_MAKER_TABLE_MAX = MOD_MAKER_TABLES
} ModMakerTableId;

// A part of the pool: its offset from the pool's start (16-byte aligned) and its size in bytes (0: none)
typedef struct ModMakerSpan {
    /* 0x0 */ u32 off;
    /* 0x4 */ u32 size;
} ModMakerSpan; // size = 0x8

typedef struct ModMakerTable {
    /* 0x0 */ u32 off;    // The first record's offset from the pool's start
    /* 0x4 */ u16 count;  // Records
    /* 0x6 */ u16 size;   // Each record's size
} ModMakerTable; // size = 0x8

// A file of the project's own: its place in VROM, a row of the ROM's file table (vromEnd 0: none)
typedef struct ModMakerFile {
    /* 0x0 */ u32 vromStart;
    /* 0x4 */ u32 vromEnd;
} ModMakerFile; // size = 0x8

// An object of the project's own: its file, and its word of the project's fill table, which the patcher makes `mark`
// once it has filled the file from the player's own Ocarina ROM
typedef struct ModMakerObjectRec {
    /* 0x0 */ ModMakerFile file;
    /* 0x8 */ u32 markAt; // The word's offset from the pool's start
    /* 0xC */ u32 mark;
} ModMakerObjectRec; // size = 0x10

// A song of the project's own, in its one file for them all (a hole, as an object's is): where its sequence, its font
// and the samples every font's instruments play are in it
typedef struct ModMakerSongRec {
    /* 0x00 */ ModMakerFile file;
    /* 0x08 */ u32 markAt; // As ModMakerObjectRec's
    /* 0x0C */ u32 mark;
    /* 0x10 */ u32 seqOff;
    /* 0x14 */ u32 seqSize;
    /* 0x18 */ u32 fontOff;
    /* 0x1C */ u32 fontSize;
    /* 0x20 */ u32 bankOff; // (every song's the same)
    /* 0x24 */ u32 bankSize;
    /* 0x28 */ u16 fontCounts; // Its instruments << 8 | its drums, as the soundfont table has them
    /* 0x2A */ u16 fontSfx;
    /* 0x2C */ u16 instead;    // NA_BGM_*: the game's song it is until its file is filled
    /* 0x2E */ u8 font;        // Which of the maker's fonts it plays on (0 to MOD_MAKER_FONTS - 1)
    /* 0x2F */ u8 ocarinas;    // Its own number in Ocarina of Time (its NA_BGM_*): what that game's bosses ask it by
} ModMakerSongRec; // size = 0x30

#define MOD_MAKER_SCENE_ON 0x3F // The last switch flag that's the cycle's: what ModMakerScene's `on` may be

typedef struct ModMakerScene {
    /* 0x0 */ ModMakerFile file; // Its scene file (none: the runtime's stand-in)
    /* 0x8 */ u16 titleTextId;   // Its title card's text, a project message's id (0: none)
    /* 0xA */ u8 drawConfig;     // SCENE_DRAW_CFG_*
    /* 0xB */ u8 on;             // A switch flag set as the scene's entered, 1 to MOD_MAKER_SCENE_ON (0: none): what the
                                 // game has appear on a flag is there from the start on it
    /* 0xC */ u8 pad[4];
} ModMakerScene; // size = 0x10

// How a new file of the game begins (the header's `begin`; makerkit's "begin")
#define MOD_MAKER_BEGIN_GAME 0 // As the game's own does, with its opening: the project is where its places have it
#define MOD_MAKER_BEGIN_HERE 1 // At the project's start: a file opened, and a new cycle (the Song of Time's, or after
                               // the moon fell). What's done in the project's scenes is kept in the flash as Link goes on
#define MOD_MAKER_BEGIN_TOWN 2 // Past the game's opening: South Clock Town at the first day's dawn, with what Link has
                               // by then (the ocarina, the Song of Time, the Song of Healing, the Deku Mask)

typedef struct ModMakerHeader {
    /* 0x000 */ u32 magic;   // MOD_MAKER_MAGIC
    /* 0x004 */ u16 format;  // MOD_MAKER_FORMAT
    /* 0x006 */ u16 pad;
    /* 0x008 */ u32 runtime; // MOD_MAKER_RUNTIME_ID of the runtime it was written for
    /* 0x00C */ u32 size;    // The pool's size (a multiple of 16)
    /* 0x010 */ ModMakerScene scene[MOD_MAKER_SCENE_SLOTS]; // The first MOD_MAKER_SCENES used
    /* 0x080 */ ModMakerSpan text; // The text bank: u32 offsets from its start, textCount + 1 of them, then the messages
    /* 0x088 */ u16 textCount;
    /* 0x08A */ u16 start;   // The project's own start: an entrance (0: none)
    /* 0x08C */ u16 testStart; // A test build's start (an entrance): the game boots straight in (0: none, the shared
                               // build's: it boots to the title as ever). Never in a build that's shared
    /* 0x08E */ u8 testFlags;  // MOD_MAKER_TEST_* (none yet: 0)
    /* 0x08F */ u8 begin;      // How a new file begins: MOD_MAKER_BEGIN_*
    /* 0x090 */ ModMakerTable table[MOD_MAKER_TABLES];
    /* 0x190 */ u8 reserved[0x70];
} ModMakerHeader; // size = 0x200

// A flag a record names: as the kit's ModFlag, of these kinds only (anything else reads as unset and is never set):
// MOD_FLAG_SWITCH, _CLEARED, _CHEST, _COLLECTIBLE (the scene's own, `id` as the game's), or MOD_FLAG_SAVED with `id` a
// maker flag's number (0 to MOD_MAKER_FLAGS - 1)
typedef struct ModMakerFlag {
    /* 0x0 */ u8 kind; // MOD_FLAG_*
    /* 0x1 */ u8 pad;
    /* 0x2 */ u16 id;
} ModMakerFlag; // size = 0x4

// A line of the scene additions table (mod_place.h's ModPlaceLine, its fields as there), with its condition's
typedef struct ModMakerPlaceRec {
    /* 0x00 */ u8 what;          // MODPLACE_*
    /* 0x01 */ s8 room;
    /* 0x02 */ u8 flags;         // MODPLACE_* flags
    /* 0x03 */ u8 exit;
    /* 0x04 */ s16 actorId;
    /* 0x06 */ s16 newId;
    /* 0x08 */ s16 params;
    /* 0x0A */ s16 objectId;
    /* 0x0C */ Vec3s pos;
    /* 0x12 */ Vec3s rot;
    /* 0x18 */ Vec3s newPos;
    /* 0x1E */ u16 entrance;
    /* 0x20 */ s16 sceneId;      // Its condition: the scene (the line is registered only as it's entered)
    /* 0x22 */ u16 condFlags;    // MODCOND_* (MODCOND_VARIANTS, _ANY_LAYER...)
    /* 0x24 */ u16 halfDays;     // HALFDAYBIT_* (0: any)
    /* 0x26 */ u16 timeFrom;     // CLOCK_TIME(h, m) (the same as timeTo: any)
    /* 0x28 */ u16 timeTo;
    /* 0x2A */ u8 forms;
    /* 0x2B */ u8 mask;
    /* 0x2C */ ModMakerFlag need;
    /* 0x30 */ ModMakerFlag unless;
    /* 0x34 */ u8 item;
    /* 0x35 */ u8 spawn;
    /* 0x36 */ u8 pad[2];
} ModMakerPlaceRec; // size = 0x38

// What Link begins with where the game begins in the project (or in Clock Town), and in a test build: the save's own
// fields, laid over the new file's (makerkit's "link")
#define MOD_MAKER_START_ITEMS 48
#define MOD_MAKER_START_AMMO 24
#define MOD_MAKER_START_UPGRADES 8
#define MOD_MAKER_START_EQUIPS 0x8000 // ModMakerStartRec.equipment: it's said
typedef struct ModMakerStartRec {
    /* 0x00 */ u8 items[MOD_MAKER_START_ITEMS]; // The inventory's slots: ITEM_*, ITEM_NONE where he hasn't one
    /* 0x30 */ s8 ammo[MOD_MAKER_START_AMMO];   // The first slots' counts
    /* 0x48 */ u8 upgrades[MOD_MAKER_START_UPGRADES]; // What holds them: each of UPG_*'s size (0: the new file's)
    /* 0x50 */ u32 questItems;  // The quest items (songs, remains...) he has too, a bit each
    /* 0x54 */ u32 own;         // The project's own items (mod_maker_item.h) he has, a bit each
    /* 0x58 */ u16 equipment;   // MOD_MAKER_START_EQUIPS and his sword and shield, as the save's equips have them (none
                                // of either is said too: he may begin unarmed), or 0: the new file's
    /* 0x5A */ u16 health;      // His hearts, 0x10 each (0: the new file's three)
    /* 0x5C */ u16 rupees;
    /* 0x5E */ u8 magic;        // 0: none, 1: his first magic, 2: double
    /* 0x5F */ u8 defense;      // Double defense
    /* 0x60 */ u8 buttons[4];   // B, C-left, C-down, C-right: ITEM_* (ITEM_NONE: nothing), and
    /* 0x64 */ u8 slots[4];     // the slots theirs are in
} ModMakerStartRec; // size = 0x68

#define MOD_MAKER_LIVE_MAGIC 0x4D4B4C56 // "MKLV": the live block is written
#define MOD_MAKER_LIVE_GAME_SCENE 0xFF  // ModMakerLive's makerScene in a scene of the game's

/**
 * The live block: where the game is, written every frame of Play (ModMaker_Live: from the dispatcher's post, after
 * Player's update, in stopped time too, and its drawHud, so it goes on while the game is paused) for a reader outside
 * the game: the editor's play view (its emulator reads RDRAM at the manifest's "&gModMaker.live") and the smoke test
 * (maker/smoke.sh). Nothing of the game reads it. Its magic is there from the first frame of Play on; before that
 * (the console logo), and after a reset until Play again, it's zeros
 */
typedef struct ModMakerLive {
    /* 0x00 */ u32 magic;     // MOD_MAKER_LIVE_MAGIC
    /* 0x04 */ u32 frames;    // Play frames since power-on (it stops: the game stopped)
    /* 0x08 */ s16 sceneId;   // play->sceneId
    /* 0x0A */ s8 room;       // play->roomCtx.curRoom.num
    /* 0x0B */ u8 booted;     // 1 once a test build has booted into its start (the header's testStart)
    /* 0x0C */ u16 entrance;  // gSaveContext.save.entrance
    /* 0x0E */ u8 makerScene; // 0 to MOD_MAKER_SCENES - 1: the project's scene (SCENE_MOD_MAKER_n), else
                              // MOD_MAKER_LIVE_GAME_SCENE: a scene of the game's
    /* 0x0F */ u8 health;     // Link's health in whole hearts (playerData.health / 16)
    /* 0x10 */ Vec3s pos;     // Link's position
    /* 0x16 */ u8 pad[2];
} ModMakerLive; // size = 0x18

// What's kept of the project in RAM (read as the first scene is entered), and the live block
typedef struct ModMakerState {
    /* 0x000 */ ModMakerHeader header;
    /* 0x200 */ u8 on;   // A project of this runtime's is in
    /* 0x201 */ u8 read; // The pool's header was read
    /* 0x202 */ u8 pad[2];
    /* 0x204 */ ModMakerLive live;
    /* 0x21C */ s16 playsAs; // The game's scene a fight of its own is on for here (ModMaker_PlayAs), 0: none
    /* 0x21E */ u16 introOf; // The fight whose cutscenes the game's flags say were seen (ModMaker_IntroOf)
} ModMakerState; // size = 0x220

extern ModMakerState gModMaker;

// A cutscene's cast: a person a cutscene moves (En_Maker_Cutscene writes it, En_Maker_Person reads it: one overlay
// can't call another's code, so the hand-off is here). A row is taken by the cutscene as it begins and given back at its
// end, in its Destroy and at every scene start; while a row names a person, the person stands, faces, speaks, walks,
// acts and is posed as the row says, and nothing of its own (its hours, its turns to Link) moves it
#define MOD_MAKER_CAST 4
#define MOD_MAKER_CAST_WALK 1 // `walking`: it walks (its look's walk)
#define MOD_MAKER_CAST_RUN 2  // ... it runs (its look's run, or its walk)
#define MOD_MAKER_CAST_DOLL 3 // ... it's a stop motion film's doll: its idle's first frame, held (its pose the rest)
struct ModPose;
typedef struct ModMakerCast {
    /* 0x00 */ s16 person;  // The person's record (its params), or -1: the row is free
    /* 0x02 */ s16 yaw;     // The way it faces
    /* 0x04 */ Vec3f pos;   // Where it stands
    /* 0x10 */ u8 talking;  // It speaks a box of the cutscene's (its talking animation)
    /* 0x11 */ u8 walking;  // It's walked (MOD_MAKER_CAST_WALK, _RUN, _DOLL), 0: it stands
    /* 0x12 */ u8 animSerial; // Moved on each time the cutscene begins an act of its: the person plays `anim` afresh
    /* 0x13 */ u8 animLoop; // The act loops (else it holds its last frame)
    /* 0x14 */ void* anim;  // The act: an animation of its look's object (segmented), NULL for none (its own idle)
    /* 0x18 */ s16 animStart; // Its frames, from `animStart` to `animEnd` (below 0: its last)
    /* 0x1A */ s16 animEnd;
    /* 0x1C */ s16 animSpeed; // Hundredths of its speed (100 the game's; 0 holds `animStart`: a pose of it)
    /* 0x1E */ s16 animBlend; // Frames it blends in over
    /* 0x20 */ const struct ModPose* pose; // A pose laid over it (the pose layer: the cutscene's own), NULL for none
} ModMakerCast; // size = 0x24

extern ModMakerCast gModMakerCast[MOD_MAKER_CAST];

// The row naming person `person` (its record), or NULL: it's its own
ModMakerCast* ModMaker_CastOf(s32 person);

// Whether a project of this runtime's is in
#define ModMaker_On() (gModMaker.on)

// `size` bytes of the pool from `off` into `dest` (any alignment): false (nothing read) past the pool's end or with no
// project
s32 ModMaker_Read(void* dest, u32 off, u32 size);
// Record `index` of a table into `dest`: `size` bytes, the part past the table's own record size zeroed (a record
// written for an older runtime reads with its new fields 0). False with no such record (`dest` zeroed)
s32 ModMaker_Record(s32 table, s32 index, void* dest, u32 size);
// How many records a table has (0 with no project)
s32 ModMaker_Count(s32 table);
// The blob table (MOD_MAKER_TABLE_BLOBS) is every part's: variable-sized data a record points into (an icon, a
// texture), one span of the pool whose records are 16 bytes each, a blob's place its offset from the table's start
// (makerkit/blobs.py writes it, 16-byte aligned). Where `size` bytes of it from `off` are in the ROM, for a DMA of its
// own (16-byte aligned when `off` is): 0 with no project, or past the table's end
uintptr_t ModMaker_BlobRom(u32 off, u32 size);
// A maker flag as the kit's (a maker flag's number its place flag's row); MOD_FLAG_NONE for a kind it can't be
void ModMaker_Flag(const ModMakerFlag* flag, struct ModBossFlag* out);
// Whether a maker flag is set (MOD_FLAG_NONE: false), and setting or clearing one
s32 ModMaker_FlagGet(struct PlayState* play, const ModMakerFlag* flag);
void ModMaker_FlagPut(struct PlayState* play, const ModMakerFlag* flag, s32 on);

// Whether this scene is one of the project's (ModHooks_InProject)
s32 ModMaker_InProject(struct PlayState* play);
// A fight of the game's in a room of the project's (Boss_Maker_Game): the scene of the game's it's fought in, for what
// the game asks its scene (ModHooks_PlaysAs: where the Giant's and the Fierce Deity's Masks can be worn, the pots that
// come back, Gyorg's catch), 0 as it's over. ModMaker_PlaysAs: that scene, or this one with no fight here
void ModMaker_PlayAs(s32 sceneId);
s32 ModMaker_PlaysAs(struct PlayState* play);
// Its boss's cutscenes, seen or not: the game's flags for them (`flags`: two EVENTINF_*, 0 for none) are the fight's
// here (`fight`, its record), so a rematch goes straight to it and another room's fight has its own
void ModMaker_IntroOf(struct PlayState* play, s32 fight, const u8* flags);

// The dispatcher's (z_mod_hooks.c): what a new file begins with (onNewFile); a file opened (onFileLoad), a cycle over
// (onCycleReset) and the moon fallen in a test build (onMoonCrashBefore, _After); the header read and the scenes pointed
// at the pool's, a test build's start taken, and a file's that begins in the project (onSceneEnter); a scene's place
// records registered (onSceneStart, before the place module's); the live block written (post and drawHud), and such a
// file's progress kept (post); a project's message found (ModHooks_FindMessage)
void ModMaker_OnNewFile(void);
void ModMaker_OnFileLoad(void);
void ModMaker_OnCycleReset(void);
void ModMaker_OnMoonCrashBefore(void);
void ModMaker_OnMoonCrashAfter(void);
void ModMaker_OnSceneEnter(void);
void ModMaker_OnSceneStart(struct PlayState* play);
void ModMaker_Post(struct PlayState* play, struct Player* player);
void ModMaker_DrawHud(struct PlayState* play);
s32 ModMaker_FindMessage(struct PlayState* play, u16 textId);

#endif
