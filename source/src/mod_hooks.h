#ifndef MOD_HOOKS_H
#define MOD_HOOKS_H

#include "ultra64.h"

struct Actor;
struct ActorEntry;
struct GameState;
struct Player;
struct PlayState;
struct GraphicsContext;

/**
 * Mod: the lifecycle dispatcher. The game calls the mod at a few fixed points (a scene starting, a new cycle, a file
 * loaded, every frame from Player's update, the HUD, a blow landing, the title screen's options), and each of those
 * points calls one ModHooks_* function here, which goes down one table, sModules (z_mod_hooks.c): a row for each of
 * the mod's modules in the code segment, its MOD_MODULE line and then the module's function for each point it has
 * (MODHOOK_AT), the points it hasn't left out.
 *
 * So a new module never needs a new call in a vanilla file: it gets a row in sModules. The rows run in table order at
 * every point; the order matters where one module's work has to come before another's in the same frame (see the
 * table's comments). scripts/check.sh fails when a module in src/code/ has no row.
 *
 * What each point is for:
 * - onSceneStart: a new scene (or the same one again), before its actors are spawned (Actor_InitContext). Reset what
 *   pointed at the old scene's actors, and what lasts one visit.
 * - onSceneSettled: the first frame of a scene with no transition on (neither play->transitionTrigger nor
 *   play->transitionMode), just before the module's frameInput. The old scene keeps updating through its fade-out,
 *   so this, not the frame, is where something handed over from the scene before is taken.
 * - onCycleReset: the Song of Time (Sram_SaveEndOfCycle) and a moon crash (Sram_ResetSaveFromMoonCrash): what the mod
 *   keeps in RAM for the cycle starts afresh. A loaded file does it too (see onFileLoad).
 * - onFileLoad: a file loaded from the file select (Sram_OpenSave), right after every module's onCycleReset (the RAM
 *   cycle state of the file played before mustn't carry over). The save isn't read in yet at that point.
 * - onMoonCrashBefore and onMoonCrashAfter: a moon crash reloads the file from its last save. Before runs while the
 *   save in RAM is still the one played (just before the cycle reset), after once the file's been read back in: what
 *   has to outlive the reload is copied out and put back.
 * - onSaveRead: a file's save has just been read into RAM, before anything of the game's reads it: from the file
 *   select (Sram_OpenSave, after onFileLoad, a normal save or an owl save alike), or back from its last save by a moon
 *   crash (after onMoonCrashAfter). Every way a save gets into RAM comes through here, so it's where an older file is
 *   brought up to date (mod_save.h).
 * - onRoomActors: the game is about to spawn a room's own actors (Actor_SpawnSetupActors, first thing in every frame's
 *   actor update): as a room loads (prevHalfDay 0; a room with no actor list of its own too, which the game makes no
 *   pass for), and at each dawn and dusk while Link is in it (prevHalfDay the half-day before). halfDay is the one
 *   coming (HALFDAYBIT_*). What a room's list holds can be changed here in its RAM copy, before the game reads it. In
 *   stopped time too (a door opened in a time stop): only places (mod_place.h) uses it.
 * - frameInput: every frame, from Player's update, before Player reads its input (`input`, which can be changed). Only
 *   for the player Link is, and only while Player's own update runs (not while he looks through a telescope). It runs
 *   even while time is stopped: what Link does (button claims, toggles, his own powers' timers).
 * - onDied: every frame Link is dead, from the game over starting (GAMEOVER_DEATH_START) until the scene reloads; not
 *   when a fairy brings him round (GAMEOVER_REVIVE_*). Just after the module's frameInput. It's called again each
 *   frame, so what it does must be the same done once or many times.
 * - frameWorld: every frame, after every module's frameInput (and onDied), but not while time is stopped
 *   (ModBoss_TimeStopped): what the world does around Link (fires, quakes, timers, spawns). This is a time stop's rule
 *   for work outside an actor's update, kept by the dispatcher instead of by each module.
 * - post: every frame, from Player's update, after Player's own update.
 * - telescope: every frame while Link looks through a telescope, in place of Player's own update (which doesn't run).
 * - drawHud: drawn with the HUD, after Link's hearts (Interface_Draw). This also runs while the game is paused, when
 *   the Player overlay may be unloaded (the pause menu's own code takes its place): nothing here may call into Player,
 *   for instance through Link's seat (ModLink_Seated).
 * - onOcarina: every frame Link plays the ocarina (the message system's MSGMODE_OCARINA_PLAYING, as it draws: in
 *   stopped time too, as the game's own songs are heard then), before the game looks at the notes for a song of its
 *   own. True when the row has taken the notes (a song of the mod's: mod_song.h): the game's look is skipped for that
 *   frame, and no row after it is asked. Only the songs' row has one.
 * - onHit: a blow the game's collision check found (CollisionCheck_ApplyDamage), the AT collider of `by` (its
 *   atFlags, its element's dmgFlags) on one of `actor`'s AC colliders, as it's about to go into actor's colChkInfo.damage, which the game's
 *   actors take off their colChkInfo.health (Actor_ApplyDamage, or by hand): the damage it does, each row given the one
 *   before's. Only a blow that gets past the game's own tests (not a hard collider's clang) comes here, its damage 0
 *   for one with an effect alone (a Deku Nut's stun). Every frame, in stopped time too (a blow lands then): only the
 *   developer kit's row has one (its tools, mod_dev.h: one hit kills), and a row that has none changes nothing.
 * - onOptions: the title screen's options, kept in the flash for every file in one page (gFlashSaveStartPages[8]):
 *   the game's SaveOptions in its first bytes, the rest the mod's. `write` false: the page has just been read in at
 *   the file select's start (func_801457CC), NULL when it couldn't be (each row takes its defaults); true: it's about
 *   to be written (Sram_WriteSaveOptionsToBuffer, as the Options page closes), each row writing its own bytes into it.
 *   Only the developer kit's row has one (its tools, from offset MOD_DEV_PAGE_OFFSET).
 * - optionsMenu and optionsDraw: the file select's Options page (no PlayState: before any file is loaded), rows of the
 *   mod's with the game's two (Sound, Z-Targeting; `cursor` is the page's sSelectedSetting, 0 and 1 the game's, 2 and
 *   on the mod's), drawn outside the page's window (its own rows fill it, the controls legend is under it). optionsMenu every frame the page takes input, after B (which keeps the options) and before the game's
 *   own stick and A: true when a row took the frame's input (the game's own isn't looked at then, and no row after
 *   it is asked); `stickX` and `stickY` are the page's (stickAdjX, stickAdjY: past 30 a move, repeating while held).
 *   optionsDraw last in the page's draw, the page's matrix loaded, with the file select's font (its I4 glyphs) and the
 *   page's alpha. Only the developer kit's row has them (its row: mod_dev.h).
 * - onNewFile: a new file made at the file select (Sram_InitSave), after the game's own new save is set up and before
 *   its name is written in: what a new file of the mod's starts with. Only the story's row has one (its start: the
 *   debug save's items, the first cycle, the testing masks).
 * - onFirstCycle: a first-cycle file opened (Sram_OpenSave, isFirstCycle), once the game has put its day, time and
 *   entrance (South Clock Town) in: where it starts. Only the story's row has one (the prologue in Majora's Lair).
 * - onEntrySpawned: one of a room's (or a scene's) actor list's entries has just been spawned as `actor`
 *   (Actor_SpawnEntry: the game's own pass over a room's list, every entry it spawns; never NULL here): what the
 *   entry's actor is to be like. A place line's ADD comes here too (ModPlace_Add calls the point), as an entry whose id,
 *   place and params are its line's (its rot 0). The NPC kills' row (one killed earlier this cycle comes back dead) and
 *   the squash's (one squashed flat comes back flat) know it by its origin (ModActor_EntryOrigin, mod_actor.h).
 * - onLinkHurt: Link's health is about to change by `damage` (negative: a hurt) from a blow (Player's damage,
 *   func_808339D4, after the Giant's Mask's quartering): what it changes by, each row given the one before's. In
 *   stopped time too (a blow lands then). The companion's guard halves it, then the fire power's fire hearts soak it up
 *   (the rows' order).
 * - drawMoon: the moon drawn (EnFall_Moon_Draw, its closed-mouth high-detail moons: the sky's, the crashing one), its
 *   model just drawn and its matrix still the current one: what the mod draws on it, in its model space (segment 6
 *   the moon's object: a row that points it elsewhere points it back). Every frame it's drawn, in stopped time and
 *   through a telescope too. Only the truck's row has one (the scar a blast leaves).
 * - onTalk: Link accepts a person's offer to talk (Player_ActionHandler_Talk, on A or an auto-accepted offer: never the
 *   C-up to Tatl, the ocarina's end, a get-item's, a door's or the horse's, which go on as the game's), the person
 *   `person`: each row may claim it, filling `say` (mod_voice.h: a line of the mod's said first, or instead, or a
 *   whole conversation of the mod's) and answering true. The first claim a voice can be spawned for wins: Link talks to
 *   that voice (ovl_En_Voice, an invisible person of the mod's at the person's focus), which says it and, for a line
 *   said first, hands back to the person; no claim (or no room for the voice), and he talks to the person as ever.
 *   Asked only when the voice module lets a talk be taken (ModVoice_MayTake: not a cutscene offer, an item shown, a
 *   call-out, mid-fight, in stopped time...). The rows' order is the order they're asked: the squash's, the item
 *   registry's reactions, the voice module's tables (mod_voices.def)
 * - onGameSong: a song of the game's `song` (OCARINA_SONG_*) just heard in free play (Message_DrawMain's MSGMODE_18,
 *   its chime played and its box shown, before the game decides what it does: in stopped time too): MODHOOK_SONG_OWN
 *   leaves it the game's, any other answer is the mod's (MODHOOK_SONG_TAKEN: nothing more of the game's, no new cycle,
 *   no actor hears it; MODHOOK_SONG_REFUSED or a text: the restricted song's box). The first row that doesn't answer
 *   OWN wins. Only the songs' row has one (src/mod_game_songs.def), and it only decides: what a taken song does
 *   waits for Link to be free and time to move (its frameWorld)
 * - drawLink: Link's skeleton about to be drawn (Player_DrawImpl, only for the player Link is): each row asks for what
 *   it puts on his limbs (ModWear_On, mod_wear.h), an ask good for this draw only. It asks and draws nothing: the wear
 *   kit draws everything asked after his skeleton, at each limb's matrix (ModWear_DrawLink), so no row's gfx touches
 *   his own (tools/check_hooks.py's LIMB_DRAWS). Every frame he's drawn (twice in a frame with his reflection), in
 *   stopped time too; no spawning, no game state. The blade registry's row asks the blade in his hand, the developer
 *   kit's its head marker.
 * - onSceneEnter: Play_Init, a scene about to be entered, before its file is read (there is no PlayState yet: the game
 *   state is being set up). gSaveContext.save.entrance is where Link is coming in; a row may turn it into another
 *   (ModScene_EnterInstead, mod_scene.h: only from a row of this point, tools/check_kit_calls.py) and does nothing
 *   else. Every way into a scene comes through here (a door, a warp, a void-out's or a game over's respawn, a continue,
 *   a file loaded, the title screen's own). Only the fill's row has one (a scene of a piece the player's ROM hasn't got
 *   is turned into the way out: mod_foreign.h); it's also where the fill's marks are read, at the title screen's.
 * - drawActor: every actor Actor_Draw draws, every frame (in stopped time and through a telescope too): just before its
 *   own draw (`done` false: its matrix and colour filter set) and just after it (`done` true: before the filter's end
 *   and its shadow). A row draws nothing of its own here: it changes how the actor is drawn (another shape,
 *   ModActor_ReshapeBegin and _End, mod_actor.h), and undoes it after. Asked twice for every actor drawn, so its rows are
 *   walked over their own span of the table (found once, at the first scene start), not the whole table: with none, a
 *   compare. Only the squash's row has one (a squashed actor drawn flat).
 *
 * And four points with no column, three kept by Link's kit: ModHooks_OnBonk (Player's roll into a tree or a Beaver Race
 * ring, the actor it went into) and ModHooks_OnBodies (the collision pass's overlap of Link's body with another's), his
 * contacts for any actor to ask (ModLink_Bonked, ModLink_Stomped, mod_link.h); and ModHooks_PlayerInit (Player_Init
 * handing over its driving action's two functions, which an overlay can't call), for the seat (ModLink_Seat,
 * ModLink_Seated). And one for a text bank of the mod's own: ModHooks_FindMessage (Message_FindMessageNES's first
 * line, a message looked up: a bank's own messages found in their own index), false in the kit (the game's table). And
 * four for a world state of the mod's own, the game's asks of its days: ModHooks_DayAdvances (Sram_IncrementDay, and
 * Play_Init's next day), ModHooks_MoonGone (EnFall_Init), ModHooks_DayScreen (DayTelop_Draw) and ModHooks_DayNumber
 * (Interface_NewDay: the HUD clock's day, a mark loaded in place of the game's ordinal), the game's own answers in
 * the kit.
 */
// A row's module: its file is src/code/z_mod_<name>.c (scripts/check.sh and tools/kit.py read it; not in the build,
// where a name a row never reads would cost the code segment its pointer and its string). Its entries follow it
#define MOD_MODULE(name)

// What the dispatcher calls at each point: a module's function, as the point's type (ModHook_<point>) has it. A row
// is its module's MOD_MODULE line, then an entry for each point it has (MODHOOK_AT, z_mod_hooks.c), in this order:
// only the points a module has take room in the code segment (8 bytes each)
typedef void (*ModHook_onSceneStart)(struct PlayState* play);
typedef void (*ModHook_onSceneSettled)(struct PlayState* play, struct Player* player);
typedef void (*ModHook_onCycleReset)(void);
typedef void (*ModHook_onFileLoad)(void);
typedef void (*ModHook_onMoonCrashBefore)(void);
typedef void (*ModHook_onMoonCrashAfter)(void);
typedef void (*ModHook_onSaveRead)(void);
typedef void (*ModHook_onRoomActors)(struct PlayState* play, s32 prevHalfDay, s32 halfDay);
typedef void (*ModHook_frameInput)(struct PlayState* play, struct Player* player, void* input);
typedef void (*ModHook_onDied)(struct PlayState* play);
typedef void (*ModHook_frameWorld)(struct PlayState* play, struct Player* player);
typedef void (*ModHook_post)(struct PlayState* play, struct Player* player);
typedef void (*ModHook_telescope)(struct PlayState* play, struct Player* player);
typedef void (*ModHook_drawHud)(struct PlayState* play);
typedef s32 (*ModHook_onOcarina)(struct PlayState* play);
typedef f32 (*ModHook_onHit)(struct PlayState* play, struct Actor* actor, struct Actor* by, s32 atFlags, u32 dmgFlags, f32 damage);
typedef void (*ModHook_onOptions)(u8* page, s32 write);
typedef s32 (*ModHook_optionsMenu)(struct GameState* state, s32 stickX, s32 stickY, u8* cursor);
typedef void (*ModHook_optionsDraw)(struct GameState* state, u8* font, s16 alpha, s32 cursor);
typedef void (*ModHook_onNewFile)(void);
typedef void (*ModHook_onFirstCycle)(void);
typedef void (*ModHook_onEntrySpawned)(struct PlayState* play, struct ActorEntry* entry, struct Actor* actor);
typedef s32 (*ModHook_onLinkHurt)(struct PlayState* play, s32 damage);
typedef void (*ModHook_drawMoon)(struct PlayState* play, struct Actor* moon);
struct ModSay;
typedef s32 (*ModHook_onTalk)(struct PlayState* play, struct Actor* person, struct ModSay* say);
typedef s32 (*ModHook_onGameSong)(struct PlayState* play, s32 song);
typedef void (*ModHook_drawLink)(struct PlayState* play, struct Player* player);
typedef void (*ModHook_drawActor)(struct PlayState* play, struct Actor* actor, s32 done);
typedef void (*ModHook_onSceneEnter)(void);

typedef enum ModHookPoint {
    /*  0 */ MODHOOK_onSceneStart,
    /*  1 */ MODHOOK_onSceneSettled,
    /*  2 */ MODHOOK_onCycleReset,
    /*  3 */ MODHOOK_onFileLoad,
    /*  4 */ MODHOOK_onMoonCrashBefore,
    /*  5 */ MODHOOK_onMoonCrashAfter,
    /*  6 */ MODHOOK_onSaveRead,
    /*  7 */ MODHOOK_onRoomActors,
    /*  8 */ MODHOOK_frameInput,
    /*  9 */ MODHOOK_onDied,
    /* 10 */ MODHOOK_frameWorld,
    /* 11 */ MODHOOK_post,
    /* 12 */ MODHOOK_telescope,
    /* 13 */ MODHOOK_drawHud,
    /* 14 */ MODHOOK_onOcarina,
    /* 15 */ MODHOOK_onHit,
    /* 16 */ MODHOOK_onOptions,
    /* 17 */ MODHOOK_optionsMenu,
    /* 18 */ MODHOOK_optionsDraw,
    /* 19 */ MODHOOK_onNewFile,
    /* 20 */ MODHOOK_onFirstCycle,
    /* 21 */ MODHOOK_onEntrySpawned,
    /* 22 */ MODHOOK_onLinkHurt,
    /* 23 */ MODHOOK_drawMoon,
    /* 24 */ MODHOOK_onTalk,
    /* 25 */ MODHOOK_onGameSong,
    /* 26 */ MODHOOK_drawLink,
    /* 27 */ MODHOOK_drawActor,
    /* 28 */ MODHOOK_onSceneEnter,
    MODHOOK_MAX
} ModHookPoint;

// One entry of sModules: a point and its module's function (its type checked against the point's by the host compiler:
// MODHOOK_AT)
typedef struct ModHook {
    u8 point; // MODHOOK_*
    void (*fn)(void);
} ModHook;

// Play_Init: a scene about to be entered, before its file is read (each row's onSceneEnter)
void ModHooks_OnSceneEnter(void);
// Actor_InitContext: a new scene, before its actors are spawned
void ModHooks_OnSceneStart(struct PlayState* play);
// Sram_SaveEndOfCycle: a new cycle
void ModHooks_OnCycleReset(void);
// Sram_OpenSave: a file loaded (it implies the cycle reset)
void ModHooks_OnFileLoad(void);
// Sram_ResetSaveFromMoonCrash, before the file is read back in (it implies the cycle reset), and after
void ModHooks_OnMoonCrashBefore(void);
void ModHooks_OnMoonCrashAfter(void);
// Actor_SpawnSetupActors, first thing every frame: each row's onRoomActors when a pass over a room's actors is due
void ModHooks_RoomActors(struct PlayState* play);
// Sram_OpenSave, once the file is read in (a moon crash's read is ModHooks_OnMoonCrashAfter's: it calls the rows too)
void ModHooks_OnSaveRead(void);
// Player_Update, before Player's own update (only for GET_PLAYER): `input` is what Player is about to read. Every
// module's onSceneSettled (the first frame with no transition), frameInput and onDied, then their frameWorld
void ModHooks_Frame(struct PlayState* play, struct Player* player, void* input);
// Player_Update, after Player's own update (only for GET_PLAYER)
void ModHooks_Post(struct PlayState* play, struct Player* player);
// Player's telescope update (func_8083A98C), every frame Link looks through one
void ModHooks_Telescope(struct PlayState* play, struct Player* player);
// Interface_Draw, after Link's hearts
void ModHooks_DrawHud(struct PlayState* play);
// Message_DrawMain's MSGMODE_OCARINA_PLAYING, before the game's own look for a song: true when a row took the notes
s32 ModHooks_Ocarina(struct PlayState* play);
// CollisionCheck_ApplyDamage, a blow on `actor` from `by` about to go into its colChkInfo.damage: what it does
f32 ModHooks_Hit(struct PlayState* play, struct Actor* actor, struct Actor* by, s32 atFlags, u32 dmgFlags,
                 f32 damage);
// func_801457CC, the options page read in at the file select's start (NULL: it couldn't be); and
// Sram_WriteSaveOptionsToBuffer, about to be written (each row's onOptions)
void ModHooks_OptionsRead(u8* page);
void ModHooks_OptionsWrite(u8* page);
// FileSelect_UpdateOptionsMenu, after B: true when a row took the frame's input. FileSelect_DrawOptionsImpl, last
s32 ModHooks_OptionsMenu(struct GameState* state, s32 stickX, s32 stickY, u8* cursor);
void ModHooks_OptionsDraw(struct GameState* state, u8* font, s16 alpha, s32 cursor);
// Sram_InitSave: a new file, its game save set up (each row's onNewFile)
void ModHooks_OnNewFile(void);
// Sram_OpenSave: a first-cycle file opened, its day, time and entrance put in (each row's onFirstCycle)
void ModHooks_OnFirstCycle(void);
// Actor_SpawnEntry: an actor list's entry spawned as `actor` (each row's onEntrySpawned; nothing when it's NULL)
void ModHooks_EntrySpawned(struct PlayState* play, struct ActorEntry* entry, struct Actor* actor);
// func_808339D4 (Player): Link's health about to change by `damage`: what it changes by (each row's onLinkHurt)
s32 ModHooks_LinkHurt(struct PlayState* play, s32 damage);
// EnFall_Moon_Draw, the moon's model drawn, its matrix current (each row's drawMoon)
void ModHooks_DrawMoon(struct PlayState* play, struct Actor* moon);
// Player_ActionHandler_Talk: Link accepts `person`'s offer: whom he talks to, the person or a voice of the mod's that
// speaks first or instead (each row's onTalk, in order; never NULL)
struct Actor* ModHooks_TalkStart(struct PlayState* play, struct Actor* person);
// Message_DrawMain's MSGMODE_18: a song of the game's heard in free play, before the game decides what it does: what
// the first row that takes it says (each row's onGameSong; MODHOOK_SONG_OWN when none does)
#define MODHOOK_SONG_OWN 0     // The game's own, as ever
#define MODHOOK_SONG_TAKEN 1   // The mod's: the game does nothing more with it (no actor hears it, no new cycle)
#define MODHOOK_SONG_REFUSED 2 // The game's "can't play that here" box (0x1B95); any other answer: a text of the mod's
                               // shown in that box's place (a MOD_*_TEXT_* of tools/kit.py new-text)
s32 ModHooks_GameSong(struct PlayState* play, s32 song);
// Player_DrawImpl, before Link's skeleton (only for the player Link is): each row's drawLink asks what he wears
void ModHooks_DrawLink(struct PlayState* play, struct Actor* actor);
// Actor_Draw, just before an actor's own draw and just after it (each drawActor row, `done` false and then true)
void ModHooks_ActorDraw(struct PlayState* play, struct Actor* actor);
void ModHooks_ActorDrawn(struct PlayState* play, struct Actor* actor);
// Player_ActionHandler's roll into a tree (or a Beaver Race ring): the actor Link went into, for ModLink_Bonked
void ModHooks_OnBonk(struct PlayState* play, struct Actor* actor);
// CollisionCheck_SetOCvsOC: two bodies (OC colliders) overlapping, one of them of the player's type, before they're
// pushed apart: what Link came down on or bumped from below (ModLink_OnBodies, mod_link.h). The colliders are the
// game's Collider and ColliderElement (no struct tag to name here)
void ModHooks_OnBodies(struct PlayState* play, void* leftCol, void* leftElem, void* rightCol, void* rightElem);
// Message_FindMessageNES, first: a message of a text bank of the mod's found in its own index, its place set on the font
// (true: the game's table isn't searched), else false
s32 ModHooks_FindMessage(struct PlayState* play, u16 textId);
// A world state's (the game's own in the kit). Sram_IncrementDay and Play_Init's next day (the Song of
// Double Time, a sleep): whether the dawn may move the day on. EnFall_Init: whether the game's moons are gone (the
// title screen's stays). DayTelop_Draw, first: true when a day screen of the mod's own was drawn from the game's
// day textures (`left` and `right`, its sDayLeftTextures and sDayRightTextures), the game's own not drawn
s32 ModHooks_DayAdvances(void);
s32 ModHooks_MoonGone(struct PlayState* play);
s32 ModHooks_DayScreen(struct GraphicsContext* gfxCtx, void** left, void** right);
s32 ModHooks_DayNumber(void* dest);
// Player_Init: Player's driving action's functions (Player_ModSetDriving, Player_ModIsDriving), for Link's seat
void ModHooks_PlayerInit(void (*seat)(struct PlayState* play, struct Player* player, struct Actor* vehicle),
                         s32 (*seated)(struct Player* player));

#endif
