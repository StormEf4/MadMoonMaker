#ifndef MOD_ACTOR_H
#define MOD_ACTOR_H

#include "ultra64.h"
#include "z64math.h"

struct Actor;
struct ActorEntry;
struct PlayState;

/**
 * Mod: the actor traits table. Every actor that one of the mod's abilities or features treats specially is a row in
 * sActorTraits (z_mod_actor.c) saying how: the hookshot goes through it, the gathering can't touch it, and so on.
 * Features ask ModActor_Has instead of keeping a list of actor ids of their own, so an actor is decided about in one
 * place, and a new feature that treats actors specially adds a trait here.
 *
 * A row can be for some of an actor's params only (the telekinesis cursor and the moon's puddle are both En_Psi): the
 * first row for the actor whose params match is the one that counts.
 *
 * scripts/check.sh (tools/check_actor_traits.py) fails when one of the mod's own actors (`// Mod` in the actor table)
 * has no row, so each new one is decided about; a row with no traits (0) is fine. It also fails when the rows aren't
 * in actor id order (the table is searched by halves).
 *
 * A boss fight can give an actor of its own (an add, a prop) traits for as long as it's on (ModBoss_ClaimActor): the
 * same questions answer for them, so no feature needs to know about fights.
 */

// What's special about an actor. The dynamic rules (categories, whether an NPC is dead, the Salesman before the Song
// of Healing) stay with the features: these are only about which actor it is
#define MOD_ACTOR_HOOK_PASSES (1 << 0)      // The hookshot goes through it (Link and his things, Tatl, the grass)
#define MOD_ACTOR_GATHER_IMMUNE (1 << 1)       // The gathering (and the march's flattening) can't touch it
#define MOD_ACTOR_NO_LIFT (1 << 2)          // Telekinesis won't lift it
#define MOD_ACTOR_TIME_STOP_EXEMPT (1 << 3) // A time stop doesn't freeze it (Link's own things, Tatl)
#define MOD_ACTOR_NOT_PERSON (1 << 4)       // In the NPC list but not a person: it can't be killed like one
#define MOD_ACTOR_SPARED_BY_FIRE (1 << 5)   // The truck's and the first boss's fire never burns it
#define MOD_ACTOR_PROJECTILE (1 << 6)       // A projectile among the props, that the companion breaks
#define MOD_ACTOR_FIGHT_KEEPS (1 << 7)      // A boss fight's own: ModBoss_ClearEnemies leaves it (claims give it)
#define MOD_ACTOR_BOSS_REMAINS (1 << 8)     // In the boss list, but no fight of its own (a beaten boss's statue): a
                                            // boss waiting in the scene doesn't give way to it (ModBoss_MustGiveWay)
#define MOD_ACTOR_BOSS_SIZED (1 << 9)       // Not in the boss list, but a boss's weight in memory (Link's colossus): a
                                            // boss waiting in the scene gives way to it as to another boss
#define MOD_ACTOR_GAME_BOSS (1 << 10)       // A boss of the game's own (a lair's, a temple's mini-boss), in the boss
                                            // list: while one's there its fight is on for the fight rules, the lines'
                                            // own (ModBoss_GameFightOn, mod_boss_rules.h), as the mod's fights' are
#define MOD_ACTOR_NO_STOMP (1 << 11)        // Link's stomps and bumps never count on it (mod_link.h: no contact, no
                                            // bounce, no squash): every boss, mini-boss, boss's statue and Link's
                                            // colossus, the Happy Mask Salesman; a fight's adds when it claims them so
#define MOD_ACTOR_ONE_PERSON (1 << 12)      // One of a kind, who goes from scene to scene on his hours (the Postman,
                                            // Anju, Kafei): remembered as himself wherever he is (ModActor_OriginOf),
                                            // by his id and his params under the row's paramsMask, not by a room entry
#define MOD_ACTOR_MENDS_BLADES (1 << 13)    // A flat blade's blow on it makes the blade whole (an owl statue, a gossip
                                            // stone: the mending reads Link's blow itself, mod_blade.h; both are
                                            // AC_HARD, so a blow never reaches the registry's onHit)
#define MOD_ACTOR_BREAKABLE (1 << 14)       // A sword blow that lands breaks it (grass, bushes, pots, flowerpots,
                                            // Keaton grass): the blade registry's onHit notes the blow (the struck
                                            // notes, gModBlade.struck in mod_blade.h), so a reader never touches it.
                                            // It breaks on its AC flags whatever the blow's damage: whatever keeps
                                            // one whole takes it first (ModActor_Take)
#define MOD_ACTOR_BATS (1 << 15)            // The paddle bats it into the sky (the flat Fierce Deity's Sword's
                                            // effects: a bomb, a small rock, a pot, the small enemies)
#define MOD_ACTOR_BATS_BACK (1 << 16)       // The paddle bats it, and it comes back down where it was (a Cucco)
#define MOD_ACTOR_POLE (1 << 17)            // Mario climbs it as SM64's pole (a tree, a palm): what Link touches
                                            // (ModLink_Touching, mod_link.h) and its top, read from what he touched
#define MOD_ACTOR_SPIRIT_PASSES (1 << 18)   // Bars or a grating: Link's spirit (the Soulstring's) slips through its
                                            // collision, which stops Link

typedef struct ModActorTraits {
    /* 0x0 */ s16 id;          // ActorId
    /* 0x2 */ u16 paramsMask;  // The row is for actors whose (params & paramsMask) == params: 0 for every actor
    /* 0x4 */ u16 params;
    /* 0x8 */ u32 traits;      // MOD_ACTOR_*
} ModActorTraits; // size = 0xC

// Whether `actor` has any of the traits in `trait`
s32 ModActor_Has(struct Actor* actor, u32 trait);
// All of `actor`'s traits: its row's (0 for an actor with no row), and those a boss fight's claim on it gives it while
// the fight is on (ModBoss_ClaimActor, mod_boss_rules.h)
u32 ModActor_Traits(struct Actor* actor);

// ---------------------------------------------------------------------------------------------------------------------
// Where an actor came from (ModActorOrigin): what a feature that remembers an actor through the cycle keeps (the NPC
// kills, the squash), so that the same one is known again as the room spawns it again

typedef struct ModActorOrigin {
    /* 0x0 */ s16 sceneId; // The scene whose entry or line it came from; MOD_ACTOR_ORIGIN_* below for none
    /* 0x2 */ s16 actorId; // Its own (a stand-in's: the one it stands in for)
    /* 0x4 */ Vec3s pos;   // Its entry's place (a place line's ADD: the line's place); ONE_PERSON: its params under the
                           // row's mask in x
} ModActorOrigin; // size = 0xA

#define MOD_ACTOR_ORIGIN_SPAWNED -1 // Spawned by another actor: no entry or line to know it by (gone with the scene)
#define MOD_ACTOR_ORIGIN_ANYWHERE -2 // MOD_ACTOR_ONE_PERSON: himself in any scene

// Where `actor` came from: a stand-in's, the entry it stands in for (ModPlace_StandsFor); a ONE_PERSON row's, himself
// anywhere; else the closest entry of its id to its home in the room's list (as it wandered off), else its place line's
// (ModPlace_LineOf). False (sceneId MOD_ACTOR_ORIGIN_SPAWNED, its home in pos) for one spawned by another actor
s32 ModActor_OriginOf(struct PlayState* play, struct Actor* actor, ModActorOrigin* origin);
// An entry's origin as it spawns (the dispatcher's onEntrySpawned: a room's entry, or a place line's ADD passed as one):
// a stand-in's original's, a ONE_PERSON row's himself, else the entry's id and place
void ModActor_EntryOrigin(struct PlayState* play, struct ActorEntry* entry, struct Actor* actor,
                          ModActorOrigin* origin);
// The same origin (never one spawned by another actor: there's nothing to know it by)
s32 ModActor_SameOrigin(const ModActorOrigin* a, const ModActorOrigin* b);

// ---------------------------------------------------------------------------------------------------------------------
// An actor drawn another shape (a person squashed flat, say): from a drawActor row of the dispatcher's
// (mod_hooks.h), Begin before its draw (`done` false) and End after it (`done` true). `width` (x and z) and `height` (y)
// about its feet (world.pos), in world space: every vertex it draws goes through it, whatever its own matrices
// (Actor_Draw's model matrix isn't what every actor draws with: limbs rebuilt with MTXMODE_NEW, billboards). It's the
// view's projection that's changed (G_MTX_PROJECTION, only here: tools/check_kit_calls.py) and put back by End, so its
// lighting, colliders, focus and shadow are as they were. One at a time; End with nothing begun does nothing. Never the
// scale of an actor the feature hasn't taken (ModActor_Take): another shape is drawn, the actor's own fields untouched
void ModActor_ReshapeBegin(struct PlayState* play, struct Actor* actor, f32 width, f32 height);
void ModActor_ReshapeEnd(struct PlayState* play);

// What a line goes into (ModActor_LineHits: the first actor with a body on it) is an overlay kit,
// src/kit/mod_line.inc.c, which an actor that asks it includes (the hookshot's ovl_Arms_Hook)

// A colour filter (COLORFILTER_COLORFLAG_*, `intensity` 0 to 255, for `frames`) on an actor that isn't the caller:
// refused (false) but where the filter is no one's timer, Link (whose is ModLink_Tint's, mod_link.h) and an NPC the
// mod froze or killed. An enemy's filter is its stun's timer, and a boss's is the kit's
// (ModBossStatus), so neither is tinted from outside. A filter on the caller itself stays Actor_SetColorFilter
// (tools/check_kit_calls.py)
s32 ModActor_Tint(struct Actor* actor, u16 colorFlag, u16 intensity, u16 frames);
// Another colour for one actor while it's drawn, never a timer: from a drawActor row of the dispatcher's (mod_hooks.h),
// Begin before its draw (`done` false) and End after it (`done` true). The game's own hit-flash fog in `rgba`
// (0xRRGGBBAA), `depth` 0 (faint) to 256 (a flash's deepest, about three fifths of it over the actor's own colour), and
// deeper up to 512 (its far end drawn in: at 512 nearly all of it, the actor's shading all but gone), on its opaque
// polygons only, its own (no layer drawn over it: nothing for the depth buffer to fight). Nothing while its own filter
// runs (a hit's flash, a stun's blue: the game's own, set before the row), and nothing on what it draws without the
// fog's render modes. End with nothing begun does nothing. The game's filter calls (func_800AE434 and its kind) are
// made only here (tools/check_kit_calls.py): a gilded person's gold, say
void ModActor_ColourBegin(struct PlayState* play, struct Actor* actor, u32 rgba, s16 depth);
void ModActor_ColourEnd(struct PlayState* play);

// Held still: `actor`'s update doesn't run for `frames` more frames (its freeze timer topped up, never cut short, so
// a time stop, telekinesis's carry and a boss's hit-stop (ModHitStop) never undo each other's). The one way the mod
// holds another actor still (tools/check_kit_calls.py). A fight's boss is held the same way: its stuns, burns and ice
// are its ModBossStatus's own timers, never its freeze timer, so they wait while it's held and go on after, as they do
// in stopped time
void ModActor_Freeze(struct Actor* actor, s16 frames);
// Whether `actor` will update this frame, as Actor_UpdateActor decides it, asked from an update before its own (a
// SWITCH actor's, a frameWorld row's): no freeze left past this frame (a time stop's, telekinesis's, a hit-stop's),
// inside its culling volume or never culled, its list not frozen by what Link is doing (talking, a cutscene: the
// game's sCategoryFreezeMasks). What a blow put up for its update asks first (the squash's, the flash chain's)
s32 ModActor_Updates(struct PlayState* play, struct Actor* actor);
// A hold of the caller's own let go at once (its freeze timer back to 0): only for a hold it tops up every frame
// while it lasts (the boss room's doorways, ModBossRoom_HoldWays), so nothing else's is cut short by it. A hold that's
// left to run out needs nothing
#define ModActor_Unfreeze(actor) ((void)((actor)->freezeTimer = 0))
// Taken along by something of the mod's that follows Link through the scene's rooms (an owned hold's
// MOD_ACTOR_TAKE_ROOMS, below): kept through room changes (its room -1) until it's let go. Returns its own room, for
// ModActor_Return. The mod's own companions are spawned so from the start (ModActor_Spawn's MOD_SPAWN_ALL_ROOMS)
s8 ModActor_Keep(struct Actor* actor);
// Let go of again: back in `room` (ModActor_Keep's) while that room is still loaded, otherwise in the room Link is in
// now (it was carried there); -1 stays -1 (it was never a room's). With `play` NULL (a caller that has none) its own
// room, whichever: the game's next room change takes it away if that room's gone
void ModActor_Return(struct PlayState* play, struct Actor* actor, s8 room);


// ---------------------------------------------------------------------------------------------------------------------
// An owned hold on another actor (ModActor_Take): a feature of the mod's that takes an actor over and moves it itself
// (the gathering's followers, telekinesis's carry and throw, the march's children). One owner at a time: the hold
// says who has it, so two features never move one actor (a Joy follower isn't lifted by telekinesis, nor what the
// cursor carries filled with joy). While it's held its update doesn't run (ModActor_Freeze, each frame its owner asks
// ModActor_Held), and its scale and tilt (its shape's x and z turns) are kept to give back: whoever lets it go
// (ModActor_Release, its owner's Destroy's ModActor_ReleaseAll) puts them back, its room (MOD_ACTOR_TAKE_ROOMS) and
// the Lens's hiding (MOD_ACTOR_TAKE_SEEN). The kit lets go of it by itself when it's killed or leaves its actor list (asked as its owner
// asks) and when a boss fight claims it (ModBoss_ClaimActor); a new scene
// starts with none. Its table is in the code segment (MOD_ACTOR_HOLDS_MAX holds, about 450 bytes of .bss), as the
// boss claims' is: every feature that asks is in an overlay of its own, and the claims and kills are the code
// segment's. Never an actor's freezeTimer, scale or turns written by a feature that hasn't taken it

// Who holds it
typedef enum ModActorHolder {
    /* 0 */ MOD_ACTOR_HOLD_NONE,
    /* 1 */ MOD_ACTOR_HOLD_GATHER,     // Bouncing along behind Link, filled with joy (an ability's hold)
    /* 2 */ MOD_ACTOR_HOLD_ICE        // The kit's ice: frozen in a block of it until it's melted (ovl_Obj_Mod_Ice)
} ModActorHolder;

// ModActor_Take's flags: taken along through the scene's rooms (ModActor_Keep) until it's let go, back in its own then
#define MOD_ACTOR_TAKE_ROOMS (1 << 0)
// Seen without the Lens of Truth while it's held (one only the Lens shows: its ACTOR_FLAG_REACT_TO_LENS off until it's
// let go: the gathering's givers)
#define MOD_ACTOR_TAKE_SEEN (1 << 1)
// (The kit's own, in a hold's flags: it was only the Lens's, given back as it's let go)
#define MOD_ACTOR_TAKE_WAS_LENS (1 << 7)
// Holds at once: the gathering's ten followers and telekinesis's carry and four throws
#define MOD_ACTOR_HOLDS_MAX 16

// A hold (the kit's table, z_mod_actor.c's gModActorHolds: here so the play test reads it, never a feature)
typedef struct ModActorHold {
    /* 0x00 */ struct Actor* actor; // Compared, never read until it's found in its list (ModBoss_ActorListed)
    /* 0x04 */ Vec3f scale;         // Its own, given back
    /* 0x10 */ Vec3s rot;           // Its shape's turns as it was taken: x and z (its tilt) given back
    /* 0x16 */ s16 category;        // Its actor list
    /* 0x18 */ u8 owner;            // MOD_ACTOR_HOLD_* (NONE: a free slot)
    /* 0x19 */ u8 flags;            // MOD_ACTOR_TAKE_*
    /* 0x1A */ s8 room;             // Its own room (MOD_ACTOR_TAKE_ROOMS)
} ModActorHold; // size = 0x1C

// `owner` takes `actor` (MOD_ACTOR_TAKE_*): true once it's `owner`'s (already its own: true), false when another owner
// holds it or the table's full. Held still from now (its freeze), its scale and tilt kept
s32 ModActor_Take(struct PlayState* play, struct Actor* actor, s32 owner, s32 flags);
// Every frame its owner moves it, from the owner's update: true while `actor` is still `owner`'s, held still one more
// frame; false (and forgotten) once it's gone (killed, out of its list), let go by the kit, or another's
s32 ModActor_Held(struct PlayState* play, struct Actor* actor, s32 owner);
// Who holds `actor` (MOD_ACTOR_HOLD_*; NONE: no one): a feature about to take one asks first (the cursor's target)
s32 ModActor_Holder(struct PlayState* play, struct Actor* actor);
// Let go by whoever holds it (its owner's choice, or a claim's or a kill's): its scale and tilt put back, and its room
// (MOD_ACTOR_TAKE_ROOMS); its freeze runs out by itself. Nothing if no one holds it
void ModActor_Release(struct PlayState* play, struct Actor* actor);
// Everything `owner` holds let go (its Destroy)
void ModActor_ReleaseAll(struct PlayState* play, s32 owner);
// The dispatcher's onSceneStart: no holds (the last scene's actors are gone)
void ModActor_OnSceneStart(struct PlayState* play);

#endif
