#ifndef MOD_DEV_H
#define MOD_DEV_H

#include "ultra64.h"
#include "mod_link.h"

struct Actor;
struct GameState;
struct PlayState;
struct Player;

/**
 * Mod: the developer kit (z_mod_dev.c): tools for building and trying the mod's new things and mechanics, each a line
 * of its registry, src/mod_dev.def (tools/kit.py new-devtool; list devtools), turned on and off in two places:
 * - the title screen: a row of its own on the file select's Options page, above the page's window (the stick up to it
 *   from Sound, or down from Z-Targeting; the stick left or right turns the tool it shows on or off, A shows the next
 *   one). Set before a file is loaded, for every file: B keeps it in the flash with the game's options, in the same
 *   page;
 * - the game: the Developer Kit, a pouch item every file has (given as a file is read in), whose C button opens its
 *   menu wherever Link is free (never in a cutscene or in text): a box for each tool saying whether it's on, its
 *   choices turning it on or off, going to the next tool, or closing the menu. What it turns is kept in the flash too.
 *
 * Whatever a tool does, it asks ModDev_On(MOD_DEV_X) where it acts, every time (it can be turned on and off
 * whenever), never a debug flag of its own. Its tools so far:
 * - MOD_DEV_ONE_HIT_KILL: any blow of Link's (ModDev_ByLink: his sword in any form, his arrows, bombs, magic, what he
 *   throws or sends back, and the mod's weapons; never an enemy's or a trap's explosion) kills what it hits: the game's
 *   enemies (ModHooks_Hit, from the game's collision check: its damage raised to all of the actor's
 *   colChkInfo.health), the mod's enemies and bosses on the kit's health (ModHealth_TakeHit and _HurtByLink: all
 *   of it, so a boss goes down a phase a blow, each phase's end and cutscene its own, as the kit stops a blow at a
 *   phase's line), and a boss that keeps its own count (ModDev_LinksBlow). Off, nothing changes. Out of its reach: the
 *   game's actors that take their health from the blow's own damage rather than colChkInfo.damage (Gyorg, Boss_03;
 *   Goht while he runs, Boss_Hakugin), which take a blow's usual damage.
 * - MOD_DEV_BOSS_BLOWS: the boss whose fight is on (ModBoss_IsFightBoss) takes a blow of Link's sword every
 *   MOD_DEV_BLOW_EVERY game frames while Link's free to strike (MOD_DEV_LINK_NEEDS): ModHurt_Read, finding
 *   nothing on the collider it reads (ModBossParts: its soft one, with a part soft), gives its boss a HIT of his sword
 *   (MOD_SRC_SWORD, Link's: byLink) of MOD_DEV_BLOW_DAMAGE as it is: not its damage table's, an element's
 *   defence's or a clang, and whether or not its collider was up that frame (it lands where a sword would bounce:
 *   for forcing a defeat, not for trying a boss's guard). The rest is the boss's own (its health, its phases, its
 *   staggers, its defeat and cutscenes; with one hit kills on too, a phase a blow). Read only from the boss's own
 *   update and never in stopped time (ModBoss_TimeStopped: a boss gets one update as it begins), nor while
 *   it isn't reading blows (a cutscene of his that doesn't). What the play test turns on to play a boss's defeat (it
 *   can't aim a sword); off, nothing changes.
 *
 * Kept: the tools' bits in the flash's options page (gFlashSaveStartPages[8], the one the game keeps Sound and
 * Z-Targeting in for every file: SaveOptions is its first 6 of 128 bytes, and the game writes the rest of the page from
 * whatever its buffer held, so the mod's bytes are its own from MOD_DEV_PAGE_OFFSET, told from that by a magic number
 * and their complement). Never in a file's save, and never a bit the game uses.
 */

// What the kit keeps in RAM: the play test reads and writes `on` (tools/playtest/mm.py, LAYOUT's ModDevState)
typedef struct ModDevState {
    /* 0x00 */ u32 on;       // Which tools are on, (1 << MOD_DEV_*): for good (the flash keeps it for every file)
    /* 0x04 */ u8 menuOpen;  // The Developer Kit's menu box is up (scene)
    /* 0x05 */ u8 menuTool;  // The tool whose box it shows, or last showed (for good, in RAM)
    /* 0x06 */ u8 titleTool; // The tool the title screen's row shows (for good, in RAM)
    /* 0x08 */ u32 blowFrame; // Boss blows: the game frame (play->state.frames) its last blow landed on
    /* 0x0C */ u16 blows;     // Boss blows: how many it has landed (the play test counts them)
} ModDevState;

extern ModDevState gModDev;

// The tools' names, MOD_DEV_*, from their lines: their place is their bit
typedef enum ModDevTool {
#define MOD_DEV(tool, name, on, offText, onText) tool,
#include "mod_dev.def"
#undef MOD_DEV
    MOD_DEV_COUNT
} ModDevTool;

// The most tools the flash keeps (a bit each), and a name's length on the title screen's row
#define MOD_DEV_MAX 32
#define MOD_DEV_NAME_MAX 13
// Where in the flash's options page the tools are kept (the game's SaveOptions is its first 6 bytes)
#define MOD_DEV_PAGE_OFFSET 0x40
// The row's place on the Options page: the cursor's (sSelectedSetting) after the game's Sound (0) and Z-Targeting (1),
// though it's drawn above them (above the page's window: inside it are the game's rows, under it the controls legend)
#define MOD_DEV_OPTIONS_ROW 2

// What the Developer Kit's C button needs of Link: free, on his own (not in a cutscene, text, a talk or a scene change)
#define MOD_DEV_LINK_NEEDS                                                                                             \
    (MOD_LINK_NO_CUTSCENE | MOD_LINK_NOT_IN_CS_MODE | MOD_LINK_NO_TEXT | MOD_LINK_NOT_TALKING | MOD_LINK_ALIVE |       \
     MOD_LINK_NO_TRANSITION)

// Boss blows: one every this many game frames, of the Razor Sword's damage (a blow's read as his sword's)
#define MOD_DEV_BLOW_EVERY 30
#define MOD_DEV_BLOW_DAMAGE 2

// Whether a tool (MOD_DEV_*) is on: asked by whatever it changes, every time it acts
s32 ModDev_On(s32 tool);
// Turns a tool on or off, in RAM (the title screen's row and the menu keep it in the flash)
void ModDev_Set(s32 tool, s32 on);
// A blow of Link's that does `damage` to something with `health` left before its next line (a phase's end, or its
// last): what the tools make of it (one hit kills: all of `health`; nothing on: `damage`). For a boss or enemy that
// counts its own health, once ModDev_ByLink says the blow is his (the kit's ModBossHealth asks it for every one on it)
s32 ModDev_LinksBlow(s32 damage, s32 health);
// Boss blows: whether a blow of Link's is due on `boss` this frame (the tool on, `boss` the fight's, time moving, Link
// free to strike, MOD_DEV_BLOW_EVERY frames since the last); true counts it as handed over. Asked only by the kit's ModHurt_Read, from the boss's update
s32 ModDev_BossBlowDue(struct PlayState* play, struct Actor* boss);
// Whether a blow from `by` (its AT collider's atFlags, its element's dmgFlags) is Link's, as the tools count his:
// Link, what he holds or held (his bombs, bombchus and kegs, a pot or rock he threw), the Blast Mask's blast, a collider
// on his side alone (AT_TYPE_PLAYER: a projectile his shield sent back), his weapons as the boss kit tells them
// (ModHit_Source), something whose parents lead to him, or what the mod marked as his. Never an explosion he
// didn't set off (an enemy's, a trap's: the game's explosions hit everyone)
s32 ModDev_ByLink(struct PlayState* play, struct Actor* by, s32 atFlags, u32 dmgFlags);
// Something of Link's that its parents don't lead back to: a bomb the mod sets off for him (a mask's), from its spawn;
// a colossus he's become, every frame.
// Kept while it lives, for the scene (what he holds and the Blast Mask's are kept by the kit itself)
void ModDev_MarkLinks(struct PlayState* play, struct Actor* actor);

// The dispatcher's (z_mod_hooks.c)
void ModDev_OnSceneStart(struct PlayState* play);
void ModDev_OnSaveRead(void);
void ModDev_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModDev_Post(struct PlayState* play, struct Player* player);
f32 ModDev_OnHit(struct PlayState* play, struct Actor* actor, struct Actor* by, s32 atFlags, u32 dmgFlags, f32 damage);
void ModDev_OnOptions(u8* page, s32 write);
s32 ModDev_OptionsMenu(struct GameState* state, s32 stickX, s32 stickY, u8* cursor);
void ModDev_OptionsDraw(struct GameState* state, u8* font, s16 alpha, s32 cursor);
// Its head marker asked as Link is drawn (MOD_DEV_HEAD_MARKER: the wear kit's MOD_WEAR_HEAD_MARKER)
void ModDev_DrawLink(struct PlayState* play, struct Player* player);

// The item registry (z_mod_item.c): the Developer Kit's C button was pressed, with Link free enough (its line in
// mod_items.def): its menu opens. True when it did
s32 ModDev_UseDevKit(struct PlayState* play, struct Player* player, s32 btn);

// Its text (assets/text/mod_message_data.h)
#define MOD_DEV_TEXT_ONE_HIT_KILL_OFF 0x3E03 // The Developer Kit's menu, One hit kills off
#define MOD_DEV_TEXT_ONE_HIT_KILL_ON 0x3E04 // The Developer Kit's menu, One hit kills on
#define MOD_DEV_TEXT_BOSS_BLOWS_OFF 0x3E07 // The Developer Kit's menu, Boss blows off
#define MOD_DEV_TEXT_BOSS_BLOWS_ON 0x3E08 // The Developer Kit's menu, Boss blows on
#define MOD_DEV_TEXT_ALL_BLADES_OFF 0x3E13 // The Developer Kit's menu, All blades off
#define MOD_DEV_TEXT_ALL_BLADES_ON 0x3E14 // The Developer Kit's menu, All blades on
#define MOD_DEV_TEXT_HEAD_MARKER_OFF 0x3E15 // The Developer Kit's menu, Head marker off
#define MOD_DEV_TEXT_HEAD_MARKER_ON 0x3E16 // The Developer Kit's menu, Head marker on
#define MOD_DEV_TEXT_ALL_SONGS_OFF 0x3E87 // The Developer Kit's menu, All songs off
#define MOD_DEV_TEXT_ALL_SONGS_ON 0x3E88 // The Developer Kit's menu, All songs on

#endif
