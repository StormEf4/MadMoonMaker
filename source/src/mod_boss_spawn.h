#ifndef MOD_BOSS_SPAWN_H
#define MOD_BOSS_SPAWN_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_boss_names.h" // A boss's names for the general pieces

struct Actor;
struct Player;
struct PlayState;

/**
 * Mod: the boss kit's part about when and where a boss is, and what its story remembers (z_mod_boss_spawn.c): actors
 * kept from frame to frame, found, one of a kind and spawned safely; how Link came into the scene; what a frozen boss
 * can't see (a song, a talk, a cutscene's end); flags of the game's as one thing; when and where as data
 * (ModBossCond); the encounters, the registry of where every boss appears; triggers a boss waits on; and each boss's
 * stage and flags, by how long they last (ModBossSave). Included at the end of mod_boss.h: a boss includes only that.
 *
 * A time stop wins: the queries change nothing, triggers and saves are asked from a boss's own update (frozen
 * with it), and the kit's own row only notes what Link does (in stopped time too, as Link can play and talk then) and
 * spawns the encounters from frameWorld, which the dispatcher skips while time is stopped.
 */

// ---------------------------------------------------------------------------------------------------------------------
// Actors: still here, found, one of a kind, spawned

// The scene is being taken down (a Destroy from Play_Destroy, after its last frame): hand nothing back, touch no other
// actor (they're being destroyed too, Player last)
s32 ModBoss_SceneEnding(struct PlayState* play);
// Whether `actor`, a pointer kept from an earlier frame, is still in the scene: in the actor lists, not killed, and
// still an `id` (ACTOR_*; -1: any), since a gone actor's memory is handed to the next one spawned. Its fields are read
// only once it's found in the lists
s32 ModActor_Alive(struct PlayState* play, struct Actor* actor, s16 id);
// Whether `actor`, a pointer kept from an earlier frame with the category it was in, is still in that category's list:
// there even if it was killed this frame (asked of its `update` by the caller when that matters), not if it has moved
// to another category. Telekinesis and the gathering keep what they hold this way
s32 ModBoss_ActorListed(struct PlayState* play, struct Actor* actor, s16 category);
// Whether `actor` has collision of its own (a platform, a push block, a ladder, a tree...): it's ground, and its
// collision would go wherever it was carried
s32 ModBoss_HasCollision(struct PlayState* play, struct Actor* actor);
// The live actor `id` (ACTOR_*) whose params, under `mask`'s low 16 bits, are `value`'s (a field of them: a type in
// the low byte, 0xFF), or NULL. With MOD_FIND_DRAWN in `mask`, only one the game drew last frame (a moon the scene
// shows, not one waiting unseen)
struct Actor* ModActor_FindParams(struct PlayState* play, s16 id, u32 mask, s32 value);
#define MOD_FIND_DRAWN (1 << 16)
// The live actor `id` (ACTOR_*) with `params` (-1: any) in the scene, or NULL
#define ModActor_Find(play, id, params) ModActor_FindParams((play), (id), ((params) < 0) ? 0 : 0xFFFF, (params))
// From the end of Init: whether `self` is the only one of its kind in the scene: of its id, and its params the same
// under `mask` (0: whatever they are; an actor that plays several parts, by the one its type field gives). A second
// one (two spawners, a rule and a summon) is killed, and this is false: its Destroy still runs, so it ends only what's
// its own (an Init that took nothing global has nothing to give back). Of two spawned in the same frame, the second
// dies
s32 ModActor_ClaimUniqueParams(struct PlayState* play, struct Actor* self, u16 mask);
#define ModActor_ClaimUnique(play, self) ModActor_ClaimUniqueParams((play), (self), 0)
// Whether a boss that fights is in the scene besides `exceptId` (ACTOR_*; 0: any): one of the boss list that isn't a
// boss's remains (MOD_ACTOR_BOSS_REMAINS), listed whether or not it was killed this frame (its overlay and looks are
// freed only once it's out of the lists). What a feature as heavy as a boss asks before it comes (Link's colossus). A
// pure query
s32 ModBoss_BossHere(struct PlayState* play, s16 exceptId);
// Whether the boss `actorId` (ACTOR_*), waiting in the scene or about to be brought in, must give way: another boss's
// fight is on, another boss that fights is in the scene (in the boss list, never a boss's remains:
// MOD_ACTOR_BOSS_REMAINS), or an actor of a boss's size (MOD_ACTOR_BOSS_SIZED: Link's colossus). Counted while they're
// listed, killed this frame too: what they hold is given back only once they're out of the lists. A boss on its way in
// counts too (ModBoss_MakeWay asked for it this frame or the last). A scene's memory has room for one boss beside
// what's already there (the march's Giants), not two. A pure query
s32 ModBoss_MustGiveWay(struct PlayState* play, s16 actorId);
// From a waiting boss's update, before anything else of its (never once its story has moved on: its intro, its fight;
// never the fight's own boss): if it must give way, it leaves the scene (Actor_Kill: its Destroy runs, its overlay and
// its looks are freed, and its story's stage, flags and spot are untouched) and this is true (its update returns at
// once). Its encounter line brings it back once it's over (MODBOSS_ENC_ALWAYS with MODBOSS_ENC_GIVES_WAY)
s32 ModBoss_GiveWay(struct PlayState* play, struct Actor* boss);
// How far round its home a boss's ground goes: the room the survey's spots give an arena (620 out from its middle,
// MODBOSS_SPOT_*) and a step past its wall
#define MODBOSS_GROUND 800.0f
// Whether `pos` is on the ground of a boss in the scene: within MODBOSS_GROUND of its home across the ground (where its
// encounter put it: where it waits for Link and fights him), one of the boss list that fights (never a boss's remains,
// MOD_ACTOR_BOSS_REMAINS). What the scene itself does there spares Link while that boss is in the scene, waiting or
// fighting, as its fight does (the march's Giants: their steps crush no one on the third boss's ground). A pure query
s32 ModBoss_OnBossGround(struct PlayState* play, Vec3f* pos);
// Before the boss `actorId` (ACTOR_*) is brought into the scene (an encounter's, a summoner's: MODBOSS_SPAWN_BOSS asks
// it), every frame until it's spawned: the bosses waiting in the scene that give way (an encounter line's with
// MODBOSS_ENC_GIVES_WAY, its condition holding, never the fight's own boss) leave first (hidden, then killed once a
// frame hasn't drawn them: their stories untouched), and none is brought back meanwhile (ModBoss_MustGiveWay counts the
// one on its way in). True once none is listed (their overlays and looks given back, never under a frame that drew
// them: the spawn comes two frames on); false while one still is: ask again next frame, never spawn beside it (its
// overlay and looks beside the newcomer's are what a scene's memory hasn't room for: the second boss's storm beside the
// third boss's colossus, with the companion out)
s32 ModBoss_MakeWay(struct PlayState* play, s16 actorId);

// The room the actors' heap keeps free in one block whatever the mod brings in: what the game can still bring into
// any moment (Epona, a bomb's blast, an arrow, the hookshot: tools/mod_memory.py's MARGIN, the play test's floor, which
// check.sh holds this to)
#define MODBOSS_MEMORY_MARGIN (64 * 1024)
// Whether the actor `actorId` (ACTOR_*) can come into the scene now with memory to spare: the actors' heap's largest
// free block holds its overlay (unless it's loaded already), `instanceSize` (its struct: sizeof) and `extra` (what it
// allocates once it's in: a look streamed in, ModObjStream_Size) and still keeps MODBOSS_MEMORY_MARGIN. Asked before
// something Link calls up that a heavy scene may not hold (the vehicles, colossus mode, the giant's body): refused (the
// error sound, from the press's `here`), never spawned to leave the game short. A pure query
s32 ModBoss_RoomForActor(struct PlayState* play, s16 actorId, size_t instanceSize, size_t extra);

// How ModActor_Spawn places an actor
#define MOD_SPAWN_ALL_ROOMS (1 << 0) // Not unloaded with its room (its room -1): it follows Link through the
                                     // scene's rooms, and is only gone with the scene
#define MOD_SPAWN_NO_CULL (1 << 1)   // Updated and drawn however far off it is
#define MOD_SPAWN_NOT_ENEMY (1 << 2) // An enemy moved to ACTORCAT_MISC: its death doesn't clear the room (and with
                                     // it ALL_ROOMS, which keeps its move out from clearing it). The mod's hookshot
                                     // and the march pass MISC actors by, and the game's enemies that look for
                                     // their kin among the enemies won't find it
#define MODBOSS_SPAWN_BOSS (1 << 3)  // A boss that fights: the bosses waiting in the scene that give way leave first
                                     // (ModBoss_MakeWay), and until they're out of the lists the spawn is refused
                                     // (NULL: ask again next frame, as for a spawn the game refuses for memory)
// Actor_Spawn (as a child of `parent`, if it isn't NULL: its room and half-days) at `pos` facing `yaw` (its x and z
// rotation 0), with the kit's guards: NULL with the actor table nearly full (room kept for Link's bombs, arrows and
// Tatl), or when the game refuses it (no memory, its object not in the scene, an enemy in a room cleared this cycle).
// Every spawn is checked. Its Init has run by then, in stopped time too: frozen at once if time is stopped (unless
// a time stop never freezes it: MOD_ACTOR_TIME_STOP_EXEMPT)
struct Actor* ModActor_Spawn(struct PlayState* play, struct Actor* parent, s16 id, Vec3f* pos, s16 yaw, s32 params,
                             s32 flags);

// ---------------------------------------------------------------------------------------------------------------------
// How Link came into the scene (for the whole visit)

typedef enum ModBossEntry {
    /* 0 */ MODBOSS_ENTRY_NORMAL,        // An exit, a door, Soaring to an owl statue, a new file
    /* 1 */ MODBOSS_ENTRY_GAME_OVER,     // Back after a game over
    /* 2 */ MODBOSS_ENTRY_SOAR_ENTRANCE, // Soaring to a dungeon's entrance
    /* 3 */ MODBOSS_ENTRY_VOID_OUT,      // Fell out (or was crushed, or taken by a Wallmaster) and was put back
    /* 4 */ MODBOSS_ENTRY_FELL_THROUGH,  // Fell into an exit, a whirlpool, or the blue warp out of a lair
    /* 5 */ MODBOSS_ENTRY_TIME_SKIP,     // The dawn of a new day, the scarecrow's skip, the end of Double Time
    /* 6 */ MODBOSS_ENTRY_GROTTO_EXIT,   // Out of a grotto
    /* 7 */ MODBOSS_ENTRY_OTHER          // A warp song, out of Sakon's Hideout
} ModBossEntry;

// How Link came into this scene (ModBossEntry), read at its start (the game forgets it once the scene is set up). The
// fight's own retry after a game over is ModBossFight's continue choice (CONTINUE_HERE)
s32 ModBoss_SceneEntry(void);
// (What ModBoss_SceneEntry reads, declared only for the play test's reading it by name: the kit's code asks the query)
extern u8 gModBossEntry;

// ---------------------------------------------------------------------------------------------------------------------
// What a frozen boss can't see

// A boss is frozen while Link holds the ocarina, while he talks to anyone but it, and while he's dead, so it never sees
// those for itself. The kit notes them every frame (from Player's update), and a boss takes each once, from its own
// update: a note lapses MODBOSS_LATCH_FRAMES frames after Link puts the ocarina away or the talk or cutscene ends
// (counting only frames when time moves), and every note goes with the scene. Taking one changes nothing of the game's
#define MODBOSS_LATCH_FRAMES 60
// Link has played `song` (OCARINA_SONG_*, or a song of the mod's own: MOD_SONG_*, mod_song.h). Only the songs the game
// hands to the scene (OCARINA_MODE_EVENT): never the Song of Time, Double Time, Inverted Time or Soaring, nor the Elegy
// outside Ikana (its shell is made as ever), only where a game song's line takes it (a MODSONG_NOTE line of
// mod_game_songs.def: ModNote_Hear); every song of the mod's
s32 ModNote_Song(s32 song);
// The songs' row's: a song of the game's taken by a MODSONG_NOTE line (mod_game_songs.def) is heard, noted as the
// game's own handed to the scene are (no actor of the game's hears it)
void ModNote_Hear(s32 song);
// A talk has ended, with an actor `actorId` (ACTOR_*; -1: anyone) and in which `textId` was shown (0: any of them)
s32 ModNote_Talk(s16 actorId, u16 textId);
// A cutscene has ended: the scene's, an actor's, or a boss's own (Link held by the kit's camera too)
s32 ModNote_CutsceneEnd(void);

// ---------------------------------------------------------------------------------------------------------------------
// The game's flags as one thing

typedef enum ModFlagKind {
    /* 0 */ MOD_FLAG_NONE,        // No flag: never set (and a condition on it isn't checked)
    /* 1 */ MOD_FLAG_SWITCH,      // The scene's switch flag `id`: 0x00-0x3F kept for the cycle, 0x40-0x5F for the
                                  // visit (through a void-out), 0x60-0x7F for the room only
    /* 2 */ MOD_FLAG_CLEARED,     // Room `id`'s enemies beaten (for the cycle, or for the visit to the room)
    /* 3 */ MOD_FLAG_CHEST,       // The scene's chest flag `id` (opened, for the cycle)
    /* 4 */ MOD_FLAG_COLLECTIBLE, // The scene's collectible flag `id`: 0x20-0x5F last the visit (through a
                                  // void-out), the rest the cycle
    /* 5 */ MOD_FLAG_WEEK,        // A week event flag, `id` WEEKEVENTREG_* (the mod's own are the save-flag
                                  // registry's names, mod_flags.h, never a number)
    /* 6 */ MOD_FLAG_SAVED,       // A place flag, a bit of the mod's save area (modSave.placeFlags, mod_save.h):
                                  // `id` MOD_PLACE_FLAG_*, the save-flag registry's names (mod_flags.h), never a
                                  // number. For the cycle (the Song of Time clears it) or kept, as its row says
    /* 7 */ MOD_FLAG_BYTE,        // A byte of the save-flag registry's is not 0 (`id` its MOD_*_BYTE name,
                                  // mod_flags.h). Read only: what the byte holds is its feature's to write (ModFlag_Set
                                  // and _Clear leave it)
    /* 8 */ MODBOSS_FLAG_STAGE,   // A boss's story has reached a stage: `id` MODBOSS_STAGE_FLAG(ACTOR_*, stage),
                                  // set while its stage (ModBossSave_Stage) is that or later. Read only: the stage
                                  // is its boss's to write. What a place (a place line, an event) asks of a story
                                  // (a place changed once its boss's story got that far), never MODBOSSCOND_STAGE
    /* 9 */ MODBOSS_FLAG_STORY,   // One of a boss's story flags (ModBossSave_Has, below): `id` its
                                  // MODBOSS_STORY_FLAG(actor, keep, flag), e.g. a SESSION flag its story sets that a
                                  // place line asks. Read only: the story's flags are its boss's to set
                                  // (ModBossSave_Set)
    /* 10 */ MOD_FLAG_RAM,        // A bit a module keeps in RAM only: `id` a MOD_RAM_FLAG_* (below), in its
                                  // module's range. Never saved, never cleared by the kit: its module clears it (a
                                  // "said once" line of a game person's talk that lasts as long as what it's about,
                                  // mod_voice.h). Never a place's state (a place flag)
    /* 11 */ MOD_FLAG_QUEST,      // A quest of the quest log at a step or further on: `id` MOD_QUEST_FLAG(MOD_QUEST_*,
                                  // step) (mod_quest.h; step 1 to its steps, or MODQUEST_DONE). Set: the quest moved on
                                  // to that step (ModQuest_Advance: only forward, its jingle and notice); cleared:
                                  // nothing (a quest never goes back). What a table (a place line's condition, a
                                  // talk's IF or FLAG) asks of a quest, never a place flag of its own (but a set of
                                  // things seen in any order toward a step is place flags the person reads, the step
                                  // itself this: adding-things.md, "A quest, and the journal")
    /* 12 */ MOD_FLAG_FOREIGN     // A piece of another game is in this ROM and usable: `id` a MOD_FOREIGN_* (a line
                                  // of mod_foreign.def), set while ModForeign_Usable (mod_foreign.h: the piece filled,
                                  // and the scene or object it's for not missing one of its own). Read only: the fill
                                  // is the patcher's. What a table (a place line's condition, a talk's IF) asks of a
                                  // piece, never a flag of its own
} ModFlagKind;

// MOD_FLAG_RAM's bits (32): a range per module that keeps some, named here, never a number in a line
#define MOD_RAM_FLAG_COUNT 32

// A MODBOSS_FLAG_STAGE's id: the boss `actorId` (ACTOR_*) at `stage` (0 to 15) or later
#define MODBOSS_STAGE_FLAG(actorId, stage) ((u16)(((actorId) << 4) | ((stage) & 0xF)))

// A MODBOSS_FLAG_STORY's id: the boss `actorId` (ACTOR_*, below 0x400), the lifetime `keep` (MODBOSS_KEEP_*) and one
// of its flags `flag` (MODBOSS_SAVE_*, MODBOSS_SAVE_OWN(n): one bit), packed into the u16 a ModBossFlag has
#define MODBOSS_SAVE_BIT(flag)                                                                                         \
    (((flag) & 0xF0) ? (((flag) & 0xC0) ? (((flag) & 0x80) ? 7 : 6) : (((flag) & 0x20) ? 5 : 4))                    \
                     : (((flag) & 0x0C) ? (((flag) & 0x08) ? 3 : 2) : (((flag) & 0x02) ? 1 : 0)))
#define MODBOSS_STORY_FLAG(actorId, keep, flag) ((actorId) | ((keep) << 10) | (MODBOSS_SAVE_BIT(flag) << 12))

typedef struct ModBossFlag {
    u8 kind; // ModFlagKind
    u16 id;
} ModBossFlag;

s32 ModFlag_Get(struct PlayState* play, const ModBossFlag* flag);
// Set (`on`) or cleared: a switch, a room's clear (for the cycle and the visit), a chest, a collectible, a week event
// flag, a place flag
void ModFlag_Put(struct PlayState* play, ModBossFlag* flag, s32 on);
#define ModFlag_Set(play, flag) ModFlag_Put((play), (flag), true)
#define ModFlag_Clear(play, flag) ModFlag_Put((play), (flag), false)

// ---------------------------------------------------------------------------------------------------------------------
// What a boss's story remembers: ModBossSave

// How long it lasts
#define MODBOSS_KEEP_SESSION 0 // In RAM: through game overs, void-outs and scene changes; gone with the Song of Time, a
                               // moon crash, a file loaded (an owl save reloaded too) and a reset
#define MODBOSS_KEEP_CYCLE 1   // In the save (modSave): through owl saves too; gone with the Song of Time
#define MODBOSS_KEEP_FOREVER 2 // In the save, through every Song of Time (but a moon crash takes back what this cycle
                               // set, as it does the game's own)

// Each boss's flags, at each lifetime: the kit's four, and four of its own
#define MODBOSS_SAVE_MET (1 << 0)        // Link has met it
#define MODBOSS_SAVE_INTRO_SEEN (1 << 1) // Its intro has played (SESSION: keep the next one short)
#define MODBOSS_SAVE_BEATEN (1 << 2)     // CYCLE: beaten this cycle; FOREVER: ever
#define MODBOSS_SAVE_REWARDED (1 << 3)   // FOREVER: its once-only reward is given (ModBossSave_FirstTime)
#define MODBOSS_SAVE_OWN(n) (1 << (4 + (n))) // 0 to 3: the boss's own

// The bosses with a line in the kit's table (z_mod_boss_spawn.c, sBossSaves), the room the save area has for them:
// the first MODBOSS_SAVE_FIRST in modSave's bossStage, bossCycle and bossForever, the rest in their More arrays
#define MODBOSS_SAVE_MAX 13
#define MODBOSS_SAVE_FIRST 8

// A boss's stage: how far its story has got (0 until it's begun), kept as its line says (SESSION or CYCLE). A phase
// writes it as it starts, and whatever brings the boss in reads it. A boss without a line has stage 0, always
u8 ModBossSave_Stage(s16 actorId);
void ModBossSave_SetStage(s16 actorId, s32 stage);
// Its flags kept `keep` long (MODBOSS_KEEP_*): whether all of `flags` are set, and (the save kit's, below) setting or
// clearing them: ModBossSave_Set(actorId, keep, flags), ModBossSave_Clear(actorId, keep, flags)
s32 ModBossSave_Has(s16 actorId, s32 keep, s32 flags);
// ModBossSave_FirstTime(actorId, flags): its FOREVER `flags` set, and whether they weren't all already: a once-ever
// reward is given when this is true (the save kit's, below)
// A number of the boss's own kept for the session as its line's flags are (gone with the Song of Time, a moon crash
// and a file loaded): its health through a void-out's reload, say. 0 until it's set; a boss without a line keeps none.
// ModBossSave_Value(actorId): the save kit's, below
void ModBossSave_SetValue(s16 actorId, s32 value);
// Where its story left it (a statue where it fell, a camp it fled to), facing `yaw`, kept for the session (in RAM,
// whatever its stage's keep: gone with the Song of Time, a moon crash and a file loaded): its MODBOSS_AT_SPOT encounter
// brings it back there, and with none set this session (a CYCLE stage read in from a file outlives it, or a stage set
// without one) puts it at the line's own `pos`, on the ground under it, facing the line's `yaw`. So every _SPOT line
// has a place of its own, where its story most likely leaves it (tools/check_encounters.py fails a line without one:
// at 0, 0, 0 it would stand in the scene's middle). Set it before the stage that brings it there (the encounter can
// come the next frame)
void ModBossSave_SetSpot(s16 actorId, Vec3f* pos, s16 yaw);
// Whether its spot is set this session (else its _SPOT line's own place is used)
s32 ModBossSave_HasSpot(s16 actorId);
// The save kit, the overlay kit src/kit/mod_boss_save.inc.c (an actor that sets a boss's flags or reads its number
// includes it after mod_boss.h): ModBossSave_Set, _Clear, _FirstTime and _Value, on what's kept here: a boss's line (its
// place in sBossSaves, -1 for none), its flags kept `keep` long (NULL for none) and the session's numbers
s32 ModBossSave_Line(s16 actorId);
u8* ModBossSave_Flags(s16 actorId, s32 keep);
extern s16 gModBossSessionValue[MODBOSS_SAVE_MAX];

// ---------------------------------------------------------------------------------------------------------------------
// When and where: ModBossCond

// Which of a condition's tests are made (C89 has no designated initialisers, and 0 is a real scene, room, spawn and
// item: each test is made only when its flag says so, and every field after `flags` is 0 when it isn't checked)
#define MODCOND_ANY_SCENE (1 << 0)       // Any scene (`sceneId` isn't read)
#define MODCOND_VARIANTS (1 << 1)        // The scene or any variant of it (the purified swamp, spring Snowhead,
                                         // the Inverted Stone Tower: Play_GetOriginalSceneId)
#define MODCOND_ANY_LAYER (1 << 2)       // Also on a cutscene's scene layer. A blue warp out and many story exits
                                         // enter on one, for the whole visit; without it, never then
#define MODCOND_FINAL_HOURS (1 << 3)     // Only in the final hours (day 3, 0:00 to 5:59)
#define MODCOND_NOT_FINAL_HOURS (1 << 4)
#define MODBOSSCOND_NOT_BEATEN (1 << 5)      // Not once the boss's CYCLE flag BEATEN is set
#define MODBOSSCOND_NEVER_BEATEN (1 << 6)    // Not once its FOREVER flag BEATEN is set
#define MODCOND_ROOM (1 << 7)                // In room `room` (and not while a room is loading)
#define MODCOND_SPAWN (1 << 8)               // Through entrance `spawn` (never after a game over or a void-out, which
                                             // bring Link in by spawn 0: never the only way to a boss)
#define MODCOND_ITEM (1 << 9)                // Link owns `item` (ITEM_*: a mask is an item; the mod's own, by its id)
#define MODBOSSCOND_STAGE (1 << 10)          // The boss's stage is from `stageMin` to `stageMax`
#define MODCOND_NOT_ITEM (1 << 11)           // Link doesn't own `item` (ITEM_*, the mod's own by its id): what's
                                             // there until he takes it. One of the mod's: there to get
                                             // (ModItem_ToGet: in the item pool, nothing of its entry his)
#define MODCOND_ITEM_ON (1 << 12)            // One of the mod's items `item` (ITEM_MOD_*) is on (ModItem_IsOn: the
                                             // Stand out, a mask of the mod's worn): a person's words to it worn
#define MODCOND_BLADE_FLAT (1 << 13)         // Blade `item` (a MOD_BLADE_* line) is flat (ModBlade_Flat), or with
                                             // MODCOND_BLADE_ANY any blade Link owns is (ModBlade_AnyFlat): a
                                             // person's words to a flat blade (the sword master's mending hint)
#define MODCOND_BLADE_ANY 0xFF               // MODCOND_BLADE_FLAT's `item`: any blade of his
#define MODCOND_BLADE_OWNED (1 << 14)        // Blade `item` (a MOD_BLADE_* line) is Link's by his save
                                             // (ModBlade_OwnedSaved: the developer kit's All blades never counts): a
                                             // person's words to a blade he has (the sword master's nudge while the
                                             // Master Sword sleeps)

typedef struct ModBossCond {
    s16 sceneId;    // SCENE_*
    u16 flags;      // MODBOSSCOND_*
    // Each of these is 0 when it isn't checked (write them out: GCC warns of a line that leaves fields off)
    u16 halfDays;   // HALFDAYBIT_* (the halves of days it's on, as the scenes' own actors have; 0: any)
    u16 timeFrom;   // CLOCK_TIME(h, m): from, and up to (wrapping past midnight; the same: any time)
    u16 timeTo;
    u8 forms;       // (1 << PLAYER_FORM_*) Link may be in (0: any)
    u8 mask;        // PLAYER_MASK_* he wears (0: any). What he is and wears is asked only to begin the boss's story
                    // (its stage 0), never to bring a reached stage back: a game over turns him human, unmasked
    ModBossFlag need;   // A flag that must be set (MOD_FLAG_NONE: none)
    ModBossFlag unless; // One that mustn't be
    s8 room;        // MODCOND_ROOM
    u8 spawn;       // MODCOND_SPAWN
    u8 item;        // MODCOND_ITEM, _NOT_ITEM, _ITEM_ON; MODCOND_BLADE_FLAT's and _BLADE_OWNED's blade
    u8 stageMin;    // MODBOSSCOND_STAGE
    u8 stageMax;
} ModBossCond;

// Whether it's the time and place, for the boss `actorId` (whose stage and BEATEN flags are asked). A pure query
s32 ModBossCond_Check(const ModBossCond* cond, struct PlayState* play, s16 actorId);
// The half-day it is, as its HALFDAYBIT_* (as the game gives its actors theirs)
s32 ModCond_HalfDay(void);

// ---------------------------------------------------------------------------------------------------------------------
// Encounters: where every boss appears

// When an encounter's boss is brought in (once its condition holds, the scene's way in is over and Link is alive; never
// in stopped time, and at most one a frame). A boss that's there already (another way, or another line's, whatever its
// params: it's one of a kind, ModActor_ClaimUnique) is taken as the line's. A boss's own line (no `story`, and not one
// that gives way itself) makes way first: the bosses waiting in the scene that give way leave, and it comes once
// they're gone (MODBOSS_SPAWN_BOSS). A spawn the game refuses is tried again, for a while (ENC_TRIES frames)
typedef enum ModBossEncWhen {
    /* 0 */ MODBOSS_ENC_OFF,      // Never (a line not yet given its place)
    /* 1 */ MODBOSS_ENC_ON_ENTER, // Once a visit to the scene; with MODCOND_ROOM, again each time Link comes back
                                  // into its room after it was unloaded with it. Killed or beaten, it stays gone
    /* 2 */ MODBOSS_ENC_ALWAYS,   // Whenever it isn't there: only on a line whose condition ends it (MODBOSSCOND_STAGE
                                  // or _NOT_BEATEN), or it's never brought in
    /* 3 */ MODBOSS_ENC_NEAR,     // Once a visit, when Link comes within `radius` of `pos` (and 300 up or down)
    /* 4 */ MODBOSS_ENC_SONG,     // Each time Link plays `song` (ModNote_Song) where its condition holds, and
                                  // when Link chooses its fight again after a game over (ModBossFight_TakeRematch: a
                                  // summoned boss's summoner): the playing is taken there and the boss is due, brought
                                  // in over the next frames (the bosses here that give way leaving first, a spawn the
                                  // game refuses for memory tried again for a while), never spent on a refusal. Spent
                                  // only when it can't come: it's there already, or another fight is on
    /* 5 */ MODBOSS_ENC_REMATCH   // Only when Link chooses its fight again after a game over (ModBossFight_TakeRematch),
                                  // as a _SONG line's rematch, with no song: a boss something else brings in the first
                                  // time (the Moon, the colossus's taunt), whose spawn then knows it's a rematch by its
                                  // params being the line's (not its summoner's) and puts Link back as the fight needs
} ModBossEncWhen;

// Where it's put
typedef enum ModBossEncPlace {
    /* 0 */ MODBOSS_AT_FIXED,  // At `pos`, facing `yaw`
    /* 1 */ MODBOSS_AT_GROUND, // On the ground under `pos` (its height if there's none), facing `yaw`
    /* 2 */ MODBOSS_AT_LINK,   // Where Link is, facing his way (a boss that places itself)
    /* 3 */ MODBOSS_AT_ACROSS, // On the far side of `pos` from Link, `radius` from it across the ground and `pos.y`
                               // above Link, side-on to it (a quarter turn from the way out: circling it). A flyer
                               // that comes in from beyond the middle of the scene, as the first boss's flyer does
    /* 4 */ MODBOSS_AT_SPOT    // Where its story last left it, facing as it was left (ModBossSave_SetSpot); with no
                               // spot this session, on the ground under `pos`, facing `yaw`: a place every _SPOT line
                               // gives (tools/check_encounters.py), whatever its story's keep
} ModBossEncPlace;

#define MODBOSS_ENC_ALL_ROOMS (1 << 0)   // Spawned with MOD_SPAWN_ALL_ROOMS
#define MODBOSS_ENC_NOT_IN_FIGHT (1 << 1) // Not while another boss's fight is on (a song played: the error sound)
#define MODBOSS_ENC_AFTER_STORY (1 << 2)  // Not while the boss whose story brings it (`story`) is in the scene: what it
                                          // leaves behind, which it spawns itself as it goes (taken as the line's once
                                          // it's gone), and the line brings back on later visits
#define MODBOSS_ENC_GIVES_WAY (1 << 3)    // Not while it must give way (ModBoss_MustGiveWay: another boss's fight,
                                          // another boss here, Link's colossus), nor while a cutscene or text is on: a
                                          // boss that leaves while it waits (ModBoss_GiveWay). With _ALWAYS, it's back
                                          // once that's over, never into another's fight or cutscene, never twice

// A line of the registry (z_mod_boss_spawn.c, sEncounters). The survey's spots are terrain's (MODBOSS_SPOT_*,
// ModBoss_DesignatedSpot): a line names one by its defines
typedef struct ModBossEncounter {
    s16 actorId;      // ACTOR_*
    s16 params;
    u8 when;          // ModBossEncWhen
    u8 place;         // ModBossEncPlace
    u8 song;          // MODBOSS_ENC_SONG: OCARINA_SONG_*, or MOD_SONG_* (mod_song.h)
    u8 flags;         // MODBOSS_ENC_*
    Vec3f pos;
    s16 yaw;
    f32 radius;       // MODBOSS_ENC_NEAR, MODBOSS_AT_ACROSS
    ModBossCond cond;
    s16 story;        // The boss whose story brings it: its stage and flags are what `cond` asks, its spot is where
                      // MODBOSS_AT_SPOT puts it (ACTOR_*: what's left of a boss as an actor of its own, the first
                      // boss's statue, follows his); 0 for the line's own actor
} ModBossEncounter;

// ---------------------------------------------------------------------------------------------------------------------
// Triggers: what a waiting boss waits for

typedef enum ModTriggerKind {
    /*  0 */ MOD_TRIGGER_CIRCLE,   // Link within `radius` of `a` across the ground, from `below` under it to
                                   // `above` over it
    /*  1 */ MOD_TRIGGER_BOX,      // Link inside the box from `a` to `b`
    /*  2 */ MOD_TRIGGER_LINE,     // Link has crossed the line from `a` to `b` (across the ground, either way),
                                   // since the trigger last looked: at any speed, and while the boss was frozen
    /*  3 */ MOD_TRIGGER_FLAG,     // `flag` is set (a room's own switch or clear flag is reset as Link leaves it)
    /*  4 */ MOD_TRIGGER_ROOM,     // Link is in room `value` (once it's loaded)
    /*  5 */ MOD_TRIGGER_MATERIAL, // Link stands on SURFACE_MATERIAL_* `value` (sand, ice, snow...)
    /*  6 */ MOD_TRIGGER_SONG,     // Link has played `value` (OCARINA_SONG_* or MOD_SONG_*: ModNote_Song)
    /*  7 */ MOD_TRIGGER_TALKED,   // A talk with an actor `value` (-1: anyone) has ended (ModNote_Talk)
    /*  8 */ MOD_TRIGGER_CS_ENDED, // A cutscene has ended (ModNote_CutsceneEnd)
    /*  9 */ MOD_TRIGGER_TIMER     // `timer` of the boss's own frames have gone
} ModTriggerKind;

typedef struct ModBossTrigger {
    u8 kind;        // ModTriggerKind
    u8 fired;       // It's gone off (until ModTrigger_Reset)
    u8 primed;      // A LINE's side has been seen once (its first look never fires)
    u8 settle;      // Frames in a row a boss cutscene must have been able to start (ModBoss_CanStartCutscene) before
                    // it's asked at all (0: no wait): the first boss's 15, for the way in to be over
    u8 settled;
    u8 gate;        // What its settle waits on besides ModBoss_CanStartCutscene (MODBOSS_GATE_*; 0 for a boss's): the
                    // side gate's no boss fight (an event's: mod_event.h, ModTrigger_ForCutscene), Link ready for a
                    // hold (ModBossTrigger_ForReadyLink). In what was padding: the struct's size is the same
                    // (z_mod_boss_spawn.c checks it)
    s16 value;
    s32 timer;
    f32 radius;
    f32 below;
    f32 above;
    Vec3f a;
    Vec3f b;
    Vec3f last;     // A LINE: where Link was when it last looked
    ModBossFlag flag;
} ModBossTrigger;

// Its functions are the trigger kit's, the overlay kit src/kit/mod_boss_trigger.inc.c (an actor with a trigger includes
// it after mod_boss.h or mod_event.h; the minigame kit includes it too), compiled into the actor:
// ModTrigger_Circle(trig, centre, radius, below, above), ModTrigger_Box(trig, min, max), ModTrigger_Line(trig, from, to),
// ModTrigger_Flag(trig, flag); ModTrigger_Set(trig, kind, value): ROOM, MATERIAL, SONG, TALKED, CS_ENDED or TIMER
// (`value` frames).
// ModBossTrigger_ForCutscene(trig, frames): it's asked only once a boss cutscene could have started `frames` frames in a
// row (what starts a cutscene waits so). An event's trigger waits on the side gate instead (MODBOSS_GATE_SIDE:
// ModTrigger_ForCutscene, mod_event.h)
// What a settle waits on besides (a trigger's `gate`)
#define MODBOSS_GATE_SIDE (1 << 0)    // No boss fight on (ModEvent_CanStartCutscene): an event's
#define MODBOSS_GATE_READY (1 << 1)   // Link ready for a hold (ModBoss_ReadyLinkAllow): on his feet on the ground
#define MODBOSS_GATE_DRIVING (1 << 2) // With MODBOSS_GATE_READY: at the wheel counts (MODBOSS_LINK_DRIVING allowed)
// After the kind's setter (which clears it): ForCutscene's settle, with Link ready for a hold all those frames
// (ModBoss_ReadyLinkAllow(play, `allow`): only MODBOSS_LINK_DRIVING is read). A walk-up cutscene's trigger: it starts
// on the frame it fires, never with Link in mid-air, hanging or swimming
#define ModBossTrigger_ForReadyLink(trig, frames, allow)                                                           \
    ((trig)->gate |= MODBOSS_GATE_READY | (((allow) & MODBOSS_LINK_DRIVING) ? MODBOSS_GATE_DRIVING : 0),        \
     ModBossTrigger_ForCutscene((trig), (frames)))
// Every frame from the waiting boss's update (frozen with it: nothing fires and no timer counts in stopped time):
// true on the frame it goes off, and not again until it's reset: ModTrigger_Update(trig, play).
// ModTrigger_Reset(trig): armed again (what it fired for was refused: a cutscene that couldn't start)

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's row: how Link came in, and the notes and encounters of the scene before forgotten, at a scene
// start; the SESSION and CYCLE saves at a cycle reset; what Link does noted every frame; the encounters brought in
// while time moves
void ModBossSpawn_OnSceneStart(struct PlayState* play);
void ModBossSpawn_OnCycleReset(void);
void ModBossSpawn_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModBossSpawn_FrameWorld(struct PlayState* play, struct Player* player);

#endif
