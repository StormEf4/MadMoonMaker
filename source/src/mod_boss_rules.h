#ifndef MOD_BOSS_RULES_H
#define MOD_BOSS_RULES_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_boss_names.h" // A boss's names for the general pieces
#include "mod_ability.h"
#include "mod_actor.h"

struct Actor;
struct Player;
struct PlayState;
struct ModBossArena;

/**
 * Mod: the boss kit's fight rules (z_mod_boss_rules.c): what Link may use while a boss fight is on, the fight's own
 * actors kept from his powers, telekinesis and the fight's boss, which cutscenes may start mid-fight, Link leaving
 * the fight, and whom a boss aims at. Included by
 * mod_boss.h (before the fight's struct, which carries its rules): a boss includes only that.
 *
 * Every line of the ability registry (mod_ability.h: every item, power, form, mask and transformation ability, the
 * mod's and the game's) has a fight rule, the kit's default for every fight: allowed, limited (within the fight's
 * budget) or refused. A boss changes only what's special about it, in its ModBossFight's rules before
 * ModBossFight_Begin (ModBossRules_Set). Every use of an ability asks the kit (ModBoss_Allows, _TryUse, _Spend), never a
 * fight flag of its own, so a new item is refused or allowed in every fight from the moment it has its line. The
 * Stand's time stop is always allowed: no boss can refuse it.
 *
 * A power that's on (the companion out, telekinesis, a vehicle) is asked every frame by the kit, and ended while the
 * fight refuses it, so a boss refusing one never meets it. An item that turns one on is asked at its press: to refuse
 * the Stand outright, a boss refuses its item (no summons) and its power (dismissed if it came out before the fight).
 *
 * A time stop wins: the rules are only asked from Link's side (an item's press, a power as it's used), and
 * only change when a boss begins or ends its fight, from its own update, frozen with it. What the kit ends each frame
 * waits while time is stopped.
 */

// ---------------------------------------------------------------------------------------------------------------------
// The fight's rules

// A boss's own rules for its fight, in its ModBossFight (zeroed with the actor: every rule the kit's)
#define MODBOSS_RULES_MAX 8

typedef struct ModBossRule {
    u8 kind;    // The ability registry line it's about (ModAbilityKind, and its id)
    u8 id;
    u8 inFight; // ModAbilityFight, for this fight. MOD_FIGHT_DEFAULT: an unused slot
} ModBossRule;

typedef struct ModBossRules {
    ModBossRule rule[MODBOSS_RULES_MAX];
    s16 healBudget;  // Health (0x10 a heart) its LIMITED heals may give back over the whole fight (0: the kit's)
    s16 magicBudget; // Magic its LIMITED refills may give (0: the kit's)
    s16 psiHoldMax;  // Frames telekinesis may hold the boss at a time, if its rules allow lifting it (0: the kit's)
    u32 refuse;      // Every line that can do one of these (MOD_CAN_*, MOD_IS_*) refused, where a line of `rule` doesn't
                     // say otherwise: a fight without heals (MOD_CAN_HEAL) refuses the potions and every item that
                     // heals, whatever it is. Never the time stop (a line that can stop time keeps its rule)
} ModBossRules;

// A body's standing rules (a line of src/mod_bodies.def's `rules` column: adult Link's, Mario's later), asked on top of
// a fight's or a minigame's for as long as Link is that body (ModBody_Rules, mod_body.h). A line of `rules`
// (MOD_FIGHT_ALLOWED or _REFUSED only: no budget outside a fight; its budgets 0) wins over `refuse`; an ability that can
// do any of `refuse` (MOD_CAN_*, MOD_IS_*) is refused. What it refuses is refused in every fight too (a fight's rules
// can't allow it back); what it allows is as the fight says. A time stop is never refused, and no body
// refuses the Song of Time (tools/check_bodies.py)
typedef struct ModBossBodyRules {
    ModBossRules rules;
    u32 refuse;
} ModBossBodyRules;

// The kit's budgets, for a boss that limits something without saying how much
#define MODBOSS_HEAL_BUDGET 0x60  // Six hearts
#define MODBOSS_MAGIC_BUDGET 48   // Two of a time stop's
#define MODBOSS_PSI_HOLD_MAX 60

// What a fight refuses by what its lines can do is its rules' `refuse` (MOD_CAN_* bits), set before ModBossFight_Begin
// as its lines are: every line, the game's, the mod's and a project's, whose flags have one of them, at once. The
// fight's rule for the line (`kind`, `id`) is `inFight` (ModAbilityFight), not the line's own: set before
// ModBossFight_Begin (the rules are read when the fight begins). At most MODBOSS_RULES_MAX lines; a time stop can't be
// refused (its rule is ignored): ModBossRules_Set(rules, kind, id, inFight), the rules kit's (below).
// ModBossRules_Change(kind, id, inFight): the same for the fight that's on, from its boss's update, for a later phase
// (the third boss himself refuses the Giant's Mask his colossus allowed): frozen by a time stop with the boss; nothing
// while no fight is on. What it now refuses that Link has going is ended by the kit (ModBossRules_UpdateWorld), and a
// refused item's C button greys. Both are the rules kit's, the overlay kit src/kit/mod_boss_rules.inc.c (a boss that
// sets its fight's rules includes it after mod_boss.h), on the fight that's on: its boss's rules (read when it began,
// the kit's budgets for any it left at 0) and what's left of its budgets, all zero with no fight on
// (z_mod_boss_rules.c's)
typedef struct ModBossRulesState {
    ModBossRules rules;
    s16 healLeft;
    s16 magicLeft;
} ModBossRulesState;
extern ModBossRulesState gModBossRulesNow;

// Whether a boss of the game's own is in the scene (an actor of the boss list with MOD_ACTOR_GAME_BOSS, mod_actor.h: a
// lair's boss, a temple's mini-boss). Its fight is on for the rules while it is: ModBoss_Allows answers the lines' own
// (refused stays refused, nothing's limited), so what a line refuses in the mod's fights (a vehicle called up, colossus
// mode) it refuses against the game's bosses too, wherever it could be called. ModBoss_FightOn stays the mod's fights'
s32 ModBoss_GameFightOn(struct PlayState* play);
// Whether Link may use the ability (`kind`, `id`) now: never where the body he is refuses it (its standing rules,
// ModBossBodyRules above), then in a boss fight by the fight's rules (limited: while its budget lasts), outside one by a
// minigame's while one is on (ModBossRules_GameBegin, below), else against a boss of the game's (ModBoss_GameFightOn) by
// the line's own, and otherwise always. A thing with no registry line is allowed. Asked as the ability is used, every
// time: an item's press, a power as it acts
s32 ModBoss_Allows(struct PlayState* play, u8 kind, u8 id);
// The same, with the error sound when it's refused: for a button press
s32 ModBoss_TryUse(struct PlayState* play, u8 kind, u8 id);
// A heal or a refill of `amount` by the ability: what it may give (all of it where it's allowed, and outside a fight
// with no minigame on; nothing where a fight's or a minigame's rules refuse it; what's left of the fight's budget, at
// most `amount`, where it's limited, and that much comes off the budget)
s32 ModBoss_Spend(struct PlayState* play, u8 kind, u8 id, s32 amount);
// Whether `item` on a C button is greyed out: an item (or the mask, for a form or a mask) the fight's rules refuse, or
// a minigame's while one is on and no fight is, or the line's own against a boss of the game's, or the standing rules
// of the body Link is (adult Link's: the Giant's Mask, the vehicles' keys) wherever he is.
// Never one that's on (the companion out, telekinesis on: its button turns it off), nor the mask Link is wearing or the
// form he's in (its button takes it off). The interface asks it of every C button (z_parameter.c): the mod's items,
// the Fierce Deity's Mask and every item of the game's (the Giant's Mask too, but in Twinmold's lair: the game's own)
s32 ModBoss_ItemBlocked(struct PlayState* play, u8 item);

// ---------------------------------------------------------------------------------------------------------------------
// Cutscenes mid-fight

// A boss's own cutscene can start: ModBoss_CanStartCutscene, and no other boss's fight is on
s32 ModBoss_CanStartBossCutscene(struct PlayState* play, struct Actor* boss);
// Anything else's cutscene can start (an item's, the story's, a notice, a pickup): ModBoss_CanStartCutscene, and no
// boss fight on. A cutscene that holds Link while a boss goes on attacking is a free hit, or a hold he can't be hurt
// in, and two cameras at once break each other
s32 ModEvent_CanStartCutscene(struct PlayState* play);
// A cutscene that isn't a boss's own but must run inside a fight (a seal's): a fight on, the
// mod's (ModBoss_FightOn) or a boss of the game's (ModBoss_GameFightOn), and a cutscene able to start
// (ModBoss_CanStartCutscene: none of the boss's own on). Asked with a ModBossCsGate (its wait for Link to be where a
// hold begins) the frame it's begun; its caller holds every actor of the fight still while it's on
// (ModActor_Freeze), so the hold on Link is never a free hit, and never starts one in stopped time
s32 ModEvent_CanStartFightCutscene(struct PlayState* play);

// ---------------------------------------------------------------------------------------------------------------------
// Link leaving the fight

// How Link left (ModBoss_PlayerLeft). Being in another room, or past its leash, is ModBossFight_Update's
// MODBOSSFIGHT_LINK_LEFT. A game over or a song never shows here: the boss is frozen through both, and a game over
// reloads the scene, which ends the fight in its Destroy
typedef enum ModBossLeft {
    /* 0 */ MODBOSS_LEFT_NO,
    /* 1 */ MODBOSS_LEFT_SCENE, // A scene change is under way: an exit, a void-out, a warp, the truck's road, the
                                // flyer's trip. The boss goes with the scene: nothing new should start
    /* 2 */ MODBOSS_LEFT_ARENA  // The wall had to fetch him back from well outside it (he got out while it couldn't hold
                                // him: in stopped time, say): an attack aimed at where he was is pointless
} ModBossLeft;

// ModBoss_PlayerLeft(play, boss, arena): every frame from the boss's update while its fight is on, after its arena's
// last update (NULL: none). The rules kit's, src/kit/mod_boss_rules.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// The fight's own actors

// A claim on an actor of the fight's (an add, a prop, its projectile, its reward): actor traits (mod_actor.h) it has
// for as long as the fight is on, as if they were its row's in the traits table, so every feature that asks
// ModActor_Has leaves it alone. Without a claim, the gathering freezes an add for good (a fight that wants it killed
// can't be won), telekinesis carries it off, and ModBoss_ClearEnemies smokes it
#define MODBOSS_CLAIM_ADD (MOD_ACTOR_GATHER_IMMUNE | MOD_ACTOR_NO_LIFT | MOD_ACTOR_FIGHT_KEEPS)
#define MODBOSS_CLAIMS_MAX 16

// A claim's slot (the kit's own: the play test reads its slots, tools/playtest/mm.py): the actor with its id, which
// another actor given a dead one's memory wouldn't have. A free slot's actor is NULL
typedef struct ModBossClaim {
    struct Actor* actor; // Compared; read only once found in the actor lists
    s16 id;
    u32 traits;
} ModBossClaim;
extern ModBossClaim gModBossClaims[MODBOSS_CLAIMS_MAX]; // (z_mod_boss_rules.c's)

extern u8 gModBossClaimCount; // Slots in use (z_mod_boss_rules.c's; the claim kit takes and gives them)

// The claim kit's, src/kit/mod_boss_claim.inc.c (an overlay kit: the room kit and the minigame kit include it, and a
// boss that claims its own adds does): ModBoss_ClaimActor(play, actor, traits) claims `actor` with `traits` (more than
// one call adds them), taken from the boss's update, never its Init, dropped when the fight ends (or the scene does), or
// by ModBoss_ReleaseActor(actor), from the boss's update as soon as it sees its claimed actor's update == NULL (killed),
// before its memory goes to another actor at the end of the frame. Full (MODBOSS_CLAIMS_MAX): nothing
// The traits claims give `actor` (0 for anything not claimed). ModActor_Traits adds them in
u32 ModBoss_ActorFlags(struct Actor* actor);

// ---------------------------------------------------------------------------------------------------------------------
// Telekinesis and the fight's boss

// For the telekinesis cursor: whether it may take hold of `actor` (heldFrames 0), or keep holding it `heldFrames` on.
// The fight's boss only where its rules allow lifting it (MOD_POWER_PSI_LIFT_BOSS), and for psiHoldMax at a time; an
// actor with MOD_ACTOR_NO_LIFT (a claim made while it's held) never
s32 ModBoss_PsiMayHold(struct PlayState* play, struct Actor* actor, s32 heldFrames);
// Where a boss telekinesis may have moved is put back from (ModBoss_KeepPlaced), in the boss's struct
typedef struct ModBossCarry {
    Vec3f safe;    // Its last place on dry land, on the ground
    u32 lastFrame; // play->gameplayFrames of its last update (0: none yet)
} ModBossCarry;

// First thing in the boss's update. If it didn't update last frame (frozen: by a time stop, or held or thrown by
// telekinesis, which can carry it anywhere) and it's now over the void or deep water, it's put back where it last
// stood on dry land; and it's kept `margin` inside `arena` (NULL or off: no wall), on the ground. Otherwise its place
// is noted. True if it moved it. For a boss that walks: one that flies or swims keeps its own. ModBoss_KeepPlaced(carry,
// play, boss, arena, margin): the rules kit's, src/kit/mod_boss_rules.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Whom to aim at

#define MOD_TARGET_DECOYS (1 << 0)      // The Elegy's shells draw its attacks (the nearest nearer to it than Link)
#define MOD_TARGET_STONE_BLIND (1 << 1) // The Stone Mask hides Link from it, as from the game's enemies that look
#define MOD_TARGET_NEEDS_SIGHT (1 << 2) // Walls hide him

typedef struct ModBossTarget {
    Vec3f pos;           // Where to aim this frame: the middle of Link's body, a shell, or where it last saw him
    Vec3f lastSeen;      // Where it last saw Link
    struct Actor* actor; // What it aims at: Link (his horse or his vehicle when he rides one), a shell; NULL: where it
                         // last saw him. Valid this frame only
    s16 lostTimer;       // Frames since it last saw him
    u8 flags;            // MODBOSS_TARGET_*
    u8 visible;          // It can see Link now
    u8 hidden;           // He's where it can't reach him: sunk into a Deku flower, or diving
} ModBossTarget;

// Its functions are the target kit's, the overlay kit src/kit/mod_boss_target.inc.c (an actor that aims includes it
// after mod_boss.h), compiled into the actor: ModTarget_Init(target, play, flags), where it starts: Link where he is,
// seen; ModTarget_Update(target, play, boss, sightRange), every frame from the boss's update: whom it aims at, seeing
// as far as `sightRange` (0: anywhere) from its focus; ModTarget_BreakDecoy(target, play), breaks the shell it's
// aiming at (a puff, and it's gone, as when Link plays the Elegy again); nothing if it isn't aiming at one

// ---------------------------------------------------------------------------------------------------------------------
// Its body

// The cylinder the game's own range tests read of an actor (colChkInfo's, from world.pos: a bomb's blast, Player's
// reach), set to the boss's hurt collider (or its weak point). The Postman's revolver no longer reads it: its bullet
// goes into the boss's colliders themselves (ModActor_LineHits, src/kit/mod_line.inc.c)
void ModHurt_SetBody(struct Actor* boss, s16 radius, s16 height, s16 yShift);

// ---------------------------------------------------------------------------------------------------------------------
// A minigame's rules (ModGame, mod_game.h): the fight's rules' type reused, asked as a fight's are while no fight is on

// A minigame that's on: its actor, the lines of its own rules and the flags it refuses. All zero with none on
typedef struct ModBossGameRules {
    struct Actor* owner; // Its actor: only compared, never read (it can be gone)
    s16 ownerId;
    u32 refuse;          // MOD_CAN_* (and MOD_IS_*, MOD_HOLDS_LINK): a line with any of them is refused
    ModBossRules rules;
} ModBossGameRules;
extern ModBossGameRules gModBossGame; // (z_mod_boss_rules.c's; the claim kit begins and ends it)

// The claim kit's, src/kit/mod_boss_claim.inc.c (the minigame kit includes it): ModBossRules_GameBegin(play, owner,
// rules, refuse): `owner`'s minigame is on: from now on, while no fight is on, ModBoss_Allows (_TryUse, _Spend, the
// greyed C buttons and what's ended while time moves) answers by its rules: a line of `rules` (MOD_FIGHT_ALLOWED or
// _REFUSED: a limited one has no budget outside a fight) if it has one, else refused if the line can do any of `refuse`
// (MOD_CAN_*, MOD_IS_*, MOD_HOLDS_LINK), else allowed. A time stop is never refused. False while another's is
// on (its actor still here). ModBossRules_GameEnd(owner): it's over (only `owner`'s own): everything allowed again. A
// new scene ends it too

// ---------------------------------------------------------------------------------------------------------------------
// The kit's own (z_mod_boss.c's fight, and the dispatcher's row)

// The fight began (its rules read, its budgets full), or ended (its claims dropped)
void ModBossRules_OnBegin(ModBossRules* rules);
void ModBossRules_OnEnd(void);
void ModBossRules_OnSceneStart(struct PlayState* play);
// Every frame time moves: what the fight (a minigame, the body Link is) refuses that Link has going is ended (the
// companion dismissed, telekinesis off, put out of a vehicle, the Giant's Mask taken off)
void ModBossRules_UpdateWorld(struct PlayState* play, struct Player* player);

#endif
