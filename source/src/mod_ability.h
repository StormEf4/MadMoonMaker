#ifndef MOD_ABILITY_H
#define MOD_ABILITY_H

#include "ultra64.h"

struct Actor;
struct PlayState;
struct Player;

/**
 * Mod: the ability registry. Every item, power, form and transformation that changes what Link can do, the mod's and
 * the game's, is one line in sAbilities (z_mod_ability.c) saying what it can do: capability flags, and its fight
 * rule: whether it can be used while a boss fight is on (a boss can change that for its own fight: ModBossRules,
 * mod_boss_rules.h).
 *
 * The boss kit and anything else that has to cope with "whatever Link can do" asks about the flags, never about item
 * ids: an arena puts back anything that moved Link out of it, a cutscene waits for anything that holds Link, and so
 * on. So a new item or ability is one line here, and every boss handles it from then on.
 *
 * scripts/check.sh (tools/check_abilities.py) fails when something can give Link an ability without a line here: an
 * ITEM_MOD_* item, a pouch item, a ModPower, a Player form, a
 * blade (its line of mod_blades.def makes its line here, from its fight and can columns), a song of the game's taken
 * (its line of mod_game_songs.def makes its line here, from its fight column; a warp can travel).
 */

// What an ability can do, as far as the rest of the mod needs to know
#define MOD_CAN_DAMAGE (1 << 0)        // Hurts things (bosses, enemies, NPCs)
#define MOD_CAN_EXPLODE (1 << 1)       // Sets off explosions
#define MOD_CAN_BURN (1 << 2)          // Sets things alight
#define MOD_CAN_STUN (1 << 3)          // Stuns or freezes others
#define MOD_CAN_MOVE_FAR (1 << 4)      // Covers ground fast: sprints, dashes, launches
#define MOD_CAN_TELEPORT (1 << 5)      // Moves Link without crossing what's in between (through a wall of fire)
#define MOD_CAN_FLY (1 << 6)           // Keeps Link off the ground for long: floats, glides, flies
#define MOD_CAN_JUMP_HIGH (1 << 7)     // Jumps well over head height
#define MOD_IS_VEHICLE (1 << 8)        // Link rides or drives it: he has to be put out of it (ModVehicle_Eject)
#define MOD_CAN_HEAL (1 << 9)          // Gives health back
#define MOD_CAN_RESTORE_MAGIC (1 << 10)
#define MOD_CAN_GUARD (1 << 11)        // Hits bounce off Link, or are soaked up, while it's on
#define MOD_CAN_STOP_TIME (1 << 12)    // Freezes the world (a time stop): see ModBoss_TimeStopped
#define MOD_CAN_GRAB (1 << 13)         // Lifts, pulls or throws other actors (bosses too)
#define MOD_CAN_SUMMON (1 << 14)       // Brings an actor of its own into the scene
#define MOD_CAN_HIDE (1 << 15)         // Enemies lose sight of Link
#define MOD_HOLDS_LINK (1 << 16)       // While it's going on, Link is in no state for a cutscene to start: wait for it
#define MOD_IS_STORY (1 << 17)         // Using it is a cutscene of its own (eating the fruit, the shard's arrow)
#define MOD_CAN_TRAVEL (1 << 18)       // Takes Link to another scene (warps, the flyer to the moon)
#define MOD_CAN_REACH_FAR (1 << 19)    // Hits or pulls from far off (arrows, the hookshot, the revolver)
#define MOD_SINKS (1 << 20)            // Link sinks in deep water while it's on (a curse: the fire power's). Player
                                       // and the kit (ModBoss_LinkCanSwim) ask ModAbility_Active
#define MOD_SEEN_AS_HUMAN (1 << 21)    // A form's line: the game's people take it for Human Link (the Fierce Deity, worn
                                       // anywhere in this mod): ModAbility_SeenForm
#define MOD_IS_MASK (1 << 22)          // A mask of the game's or a transformation, worn on his face: on every
                                       // MOD_ABILITY_MASK line and every form's but the human's (one mask at a time:
                                       // a body's rules refuse it)

// Whether it can be used while a boss fight is on (ModBoss_FightOn): a line's fight rule, the kit's default for every
// fight. A boss changes it for its own fight only (ModBossRules_Set). Every use of an ability asks the boss kit
// (ModBoss_Allows, _TryUse, _Spend: mod_boss_rules.h), which answers by the fight's rules
typedef enum ModAbilityFight {
    /* 0 */ MOD_FIGHT_DEFAULT, // Only in a boss's own rules: the line's rule stands. Never a line's (check_abilities.py)
    /* 1 */ MOD_FIGHT_ALLOWED,
    /* 2 */ MOD_FIGHT_LIMITED, // Within the fight's budget: health for a line that heals (MOD_CAN_HEAL), magic for one
                               // that restores it (MOD_CAN_RESTORE_MAGIC). ModBoss_Spend gives what's left of it
    /* 3 */ MOD_FIGHT_REFUSED  // Refused with the error sound, or greyed out on its C button: it would break the fight
                               // or its story
} ModAbilityFight;

// What kind of thing an entry is about, which says what its id means
typedef enum ModAbilityKind {
    /* 0 */ MOD_ABILITY_ITEM,     // An item id (ItemId, or an ITEM_MOD_* one)
    /* 1 */ MOD_ABILITY_FORM,     // A Player form (PlayerTransformation)
    /* 2 */ MOD_ABILITY_POWER,    // Something else the mod gives Link (ModPower)
    /* 3 */ MOD_ABILITY_MASK,     // A mask worn as itself, not a transformation (PlayerMask)
    /* 4 */ MOD_ABILITY_SONG,     // An ocarina song of the mod's own (ModSongId: its line in mod_songs.def)
    /* 5 */ MOD_ABILITY_BLADE,    // A blade Link swings on B (ModBladeId: its line in mod_blades.def, mod_blade.h)
    /* 6 */ MOD_ABILITY_GAME_SONG // A song of the game's taken by a line of mod_game_songs.def (ModGameSongId, its
                                  // place: mod_song.h)
} ModAbilityKind;

// The mod's powers that aren't an item, a form or a transformation's B ability. New ones go at the end
typedef enum ModPower {
    /* 0 */ MOD_POWER_DRIVING,       // At a vehicle's wheel (the vehicle kit's: a seat with no vehicle line known)
    /* 1 */ MOD_POWER_HOOKSHOT_ANY,  // The hookshot holding onto anything (ModAbility_HookHolds, when the mod has it)
    /* 2 */ MOD_POWER_PSI_LIFT_BOSS, // A lifting power (a mod's telekinesis) taking hold of the fight's boss
    /* 3 */ MOD_POWER_HOOKSHOT_BOSS, // The hookshot holding onto the fight's boss, and pulling Link to it
    /* 4 */ MOD_POWER_BLADE,         // A blade in his hands: every sword on B and on a C button (the blade registry
                                     // asks it, ModBlade_BItem and ModBoss_ItemBlocked's ModBlade_IsBlade); a body
                                     // whose hands hold none refuses it in its standing rules
    /* 5 */ MOD_POWER_COUNT
} ModPower;

typedef struct ModAbility {
    u8 kind;     // ModAbilityKind
    u8 id;       // What `kind` says
    u8 inFight;  // ModAbilityFight: the kit's fight rule for it
    u32 flags;   // MOD_CAN_*, MOD_IS_*, MOD_HOLDS_LINK
} ModAbility;

// The entry for a thing, or NULL if it has none (a plain item: a sword, a bottle of milk). An asked line's (below) is
// its answer now, in the registry's own copy: good until the next ask, so read what's needed of it at once
const ModAbility* ModAbility_Find(u8 kind, u8 id);
// Its flags (0 when it has no entry)
u32 ModAbility_Flags(u8 kind, u8 id);
// A line whose flags and fight rule are data read when it's asked, not its columns (a data-driven item's: the Zelda
// maker's, whose use is a project's record in its pool), is a row of the registry's sAsks (z_mod_ability.c), as an
// item whose icon is data is a row of the item registry's sLooks (mod_item.h). Its `ask` is given a copy of the line
// (its columns: the stand-in's, with no data) and writes what the thing can do now into its `flags` and `inFight`,
// true when it did (false: the columns stand). ModAbility_Find and _Flags answer with it, so everything that reads a
// line (the fight's rules and budgets, a body's or a minigame's refusals by flag, a boss's reasoning) reads the true
// one. The registry keeps the answer to a line's rules, which check_abilities.py can't see in data: a fight rule that
// fits its flags (MOD_FIGHT_LIMITED only on one that heals or restores magic; else its column's, or allowed) and never
// MOD_SEEN_AS_HUMAN. MOD_IS_MASK is the answer only for a thing worn on Link's face as a mask (refused while he wears
// another, and taken off when he puts one on). Asked whenever the line is (a C button's greying asks every frame of a
// fight): the answer is read cheaply. The last one is gModAbilityAsked (the play test reads it)
typedef s32 (*ModAbilityAsk)(u8 kind, u8 id, ModAbility* line);
extern ModAbility gModAbilityAsked;

// Everything Link is using right now (his form, a transformation's ability under way, the revolver drawn, a vehicle,
// telekinesis, the companion, a time stop, the fire power's fire, the hookshot pulling him, a mask with an effect),
// their flags together
u32 ModAbility_Active(struct PlayState* play);

// The form the game's people take `form` (PlayerTransformation) for: Human Link for a form whose line is
// MOD_SEEN_AS_HUMAN (the Fierce Deity), the form itself otherwise. Asked by the game's actors that switch on Link's
// form or read a table by it (their text, a minigame's row: the Fierce Deity sweep), so a form, or a disguise, that
// should count as Human is one line here, never another case in each of them (tools/check_forms.py)
s32 ModAbility_SeenForm(s32 form);
// The Giant's Mask, asked by the game: whether giant Link fits where he stands, at the mask's press
// (Player_UseItem: the game's error sound otherwise; always true in Twinmold's lair, the game's own), and his height
// for the camera (Player_GetHeight: `height` times his size while the giant module has him, as it is otherwise)
s32 ModAbility_GiantFits(struct PlayState* play);
f32 ModAbility_LinkHeight(struct Player* player, f32 height);
// Link's seat (mod_link.h), asked by the game: how much taller he counts for the camera at a vehicle's wheel, 0 on foot
// (Player_GetHeight, in every form: the camera rises and pulls back to see over the vehicle)
f32 ModAbility_SeatHeight(struct Player* player);

// The hookshot holding onto anything (MOD_POWER_HOOKSHOT_ANY, _BOSS), asked by ovl_Arms_Hook. Whether it holds onto
// `actor` (its tip's own hit): updating and drawn, not a projectile or a dropped item (ACTORCAT_ITEMACTION, _MISC),
// not what Link carries or rides, not MOD_ACTOR_HOOK_PASSES (Link and his things, Tatl, the grass), and as the fight's
// rules say (anything, and its boss: ModBoss_Allows). What its path went into without hitting is the overlay kit
// src/kit/mod_line.inc.c's (ModActor_LineHits, in ovl_Arms_Hook), asking this of each body; the hookshot's state from
// frame to frame its own overlay kit's (src/kit/mod_hook.inc.c: ModHookshot_Fired, _WentInto...)
s32 ModAbility_HookHolds(struct PlayState* play, struct Actor* actor);
// Whether the hookshot holds onto anything at all: 0, the game's own hookshot (only what it always held). A mod that
// wants a hookshot of its own sets it to 1
#define MOD_HOOKSHOT_HOLDS_ANYTHING 0

#endif
