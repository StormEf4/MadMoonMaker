#ifndef MOD_BOSS_COMBAT_H
#define MOD_BOSS_COMBAT_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_boss_names.h" // A boss's names for the general pieces
#include "z64collision_check.h"

struct Actor;
struct PlayState;

/**
 * Mod: the boss kit's part about fighting (z_mod_boss_combat.c): what hit a boss and what it does to it (its damage
 * table, health, phases, stuns and burns), a body of many parts, its own blows as colliders, choosing and timing its
 * attacks, the warnings before them, things it throws, the hazards it leaves, hit-stop and its death. Included at the
 * end of mod_boss.h: a boss includes only that.
 *
 * Blows on Link without a collider are ModStrike's (mod_boss_link.h). The older projectiles (ModBossShots, Orbs,
 * Bolts, Blasts, Beam) are in mod_boss.h, as they were.
 *
 * A time stop wins: everything here runs from a boss's own update (or only draws, from its draw), so it's
 * frozen with the boss, and nothing that reaches Link or registers a collider does anything while
 * ModBoss_TimeStopped().
 */

// ---------------------------------------------------------------------------------------------------------------------
// The damage table, and what hit the boss

// The first number of a damage table's line (DMG_ENTRY(multiplier, effect)) picks a multiplier of the weapon's own
// damage (z_collision_check.c:53-81): it isn't the damage. 3 is half and 4 a quarter
#define MOD_DMG_IMMUNE 0  // Nothing: with effect 0 the blow passes straight through (no hit, no clang): give it
                          // MOD_DMGEFF_CLANG for a clang
#define MOD_DMG_X1 1      // The weapon's own damage
#define MOD_DMG_X2 2
#define MOD_DMG_HALF 3
#define MOD_DMG_QUARTER 4
#define MOD_DMG_X3 5
#define MOD_DMG_X4 6

// The second number, the line's effect: what the kit makes of it (ModBossStatus, ModBossHurt)
#define MOD_DMGEFF_NONE 0
#define MOD_DMGEFF_STUN 1   // Stunned (a Deku Nut, a Deku spin)
#define MOD_DMGEFF_FIRE 2   // Burns (a fire arrow, the fire power)
#define MOD_DMGEFF_FREEZE 3 // Frozen in ice (an ice arrow)
#define MOD_DMGEFF_LIGHT 4  // Light (a light arrow, the Mirror Shield's ray)
#define MOD_DMGEFF_SHOCK 5  // Electrocuted (the Zora barrier)
#define MOD_DMGEFF_CLANG 15 // With MOD_DMG_IMMUNE: it bounces off, with a clang

// The kit's damage table: every line Link's things use is DMG_ENTRY(MOD_DMG_X1, its element), so a blow does the
// weapon's own damage (Kokiri Sword 1, Razor 2, Gilded 3, Great Fairy's Sword 4, twice that in a jump or spin; the
// katana twice the Gilded; the Fierce Deity's beam 3; arrows 2; bombs 2; a Powder Keg 4 and over) and the kit tells
// what hit (ModBossHurt.source). A boss points colChkInfo.damageTable at it, or copies it (`sTable = gModDamageTable;`)
// to change a line. Never written to: every boss shares it
extern DamageTable gModDamageTable;
// What a boss's body takes (its colliders' AC dmgFlags): Player's own body's, which leaves out the shield's push and
// the Mirror Shield's ray. With the ray: a boss that light can hurt
#define MOD_AC_DMGFLAGS 0xF7CFFFFF
#define MOD_AC_DMGFLAGS_LIGHT (MOD_AC_DMGFLAGS | DMG_LIGHT_RAY)

// What hit (ModBossHurt.source), told by the attacking actor before its damage bits: the mod's weapons borrow the
// game's (a punch as a Zora's, a fire as a fire arrow's, a gun's shot as an arrow's). A weapon of the mod's that hits
// harder than its source's gets a line of its own here and a case of ModHit_Source
typedef enum ModBossSource {
    /*  0 */ MOD_SRC_OTHER,
    /*  1 */ MOD_SRC_SWORD,        // The Kokiri, Razor or Gilded Sword, or a Deku Stick
    /*  2 */ MOD_SRC_GREAT_FAIRY,  // The Great Fairy's Sword
    /*  3 */ MOD_SRC_KATANA,         // The katana, the second boss's katana
    /*  4 */ MOD_SRC_SPIN,         // A spin attack (the blade, or its energy)
    /*  5 */ MOD_SRC_FIERCE_DEITY, // The Fierce Deity's sword
    /*  6 */ MOD_SRC_BEAM,         // The Fierce Deity's beam
    /*  7 */ MOD_SRC_ARROW,
    /*  8 */ MOD_SRC_FIRE_ARROW,
    /*  9 */ MOD_SRC_ICE_ARROW,
    /* 10 */ MOD_SRC_LIGHT_ARROW,
    /* 11 */ MOD_SRC_NUT,
    /* 12 */ MOD_SRC_EXPLOSION,    // A bomb or a Bombchu
    /* 13 */ MOD_SRC_KEG,
    /* 14 */ MOD_SRC_GORON,        // A punch, a pound or the spikes
    /* 15 */ MOD_SRC_ZORA,         // A punch or the fins
    /* 16 */ MOD_SRC_BARRIER,      // The Zora barrier
    /* 17 */ MOD_SRC_DEKU,         // A spin, a bubble or a flower's launch
    /* 18 */ MOD_SRC_HOOKSHOT,
    /* 19 */ MOD_SRC_MIRROR,       // The Mirror Shield's ray
    /* 20 */ MOD_SRC_MASTER,       // The Master Sword (its blade line, mod_blades.def)
    /* 21 */ MOD_SRC_MASTER_AWAKENED  // The Master Sword awakened (its blade line): a blade's, harder than any other
} ModBossSource;

// What ModHurt_Read found
#define MOD_HURT_NONE 0
#define MOD_HURT_HIT 1   // A blow that counts: damage, or a line's effect alone (damage 0)
#define MOD_HURT_CLANG 2 // It bounced off: a hard collider (armour, a guard), or a MOD_DMGEFF_CLANG line

// A blow on a boss, as the kit reads it
// A blade's blow (a sword of any kind, a spin): what a count that weighs blades does (a poise's weights: never a list of
// sword sources by hand)
#define MODBOSS_SRC_IS_BLADE(src)                                                                                   \
    (((src) == MOD_SRC_SWORD) || ((src) == MOD_SRC_GREAT_FAIRY) || ((src) == MOD_SRC_KATANA) ||                      \
     ((src) == MOD_SRC_SPIN) || ((src) == MOD_SRC_FIERCE_DEITY) || ((src) == MOD_SRC_MASTER) ||                    \
     ((src) == MOD_SRC_MASTER_AWAKENED))
// A Master Sword's blow, asleep or awakened (their two sources): what reads "a Master line" (the body-items kit's
// sheath), never a test of one source alone
#define MOD_SRC_IS_MASTER(src) (((src) == MOD_SRC_MASTER) || ((src) == MOD_SRC_MASTER_AWAKENED))

typedef struct ModBossHurt {
    u8 result;    // MODBOSS_HURT_*
    u8 source;    // ModBossSource (a HIT's; OTHER for a clang)
    u8 effect;    // The damage table line's effect (MODBOSS_DMGEFF_*)
    s8 part;      // Which of the collider's elements (ModBossParts: which part), -1 when it has one
    s16 damage;   // After the damage table and the element's defence: this element's own, not the actor's
    s16 yaw;      // The way the blow pushes the boss (from what hit it)
    u32 dmgFlags; // The weapon's DMG_* bits (a HIT's)
    Vec3f pos;    // Where it landed
    u8 byLink;    // A HIT of Link's, as the developer kit counts his (ModDev_ByLink: never an explosion he didn't set off)
} ModBossHurt;

// What hit `col`, one of the boss's own AC colliders (any shape), since the boss's last update: read once a frame from
// its update before it sets the collider again (CollisionCheck_SetAC clears what the game found), and the collider's
// hit flags cleared. A clang gets a spark and its sound here (but on a COL_MATERIAL_METAL collider, which the game
// gives its own). A hit that landed while the boss was frozen (a time stop, telekinesis, a hit-stop) is dropped: the
// game has wiped its damage meanwhile, and what struck may be gone. MODBOSS_HURT_*
s32 ModHurt_Read(ModBossHurt* hurt, struct PlayState* play, struct Actor* boss, Collider* col);
// What `by` hit with, its blow's `dmgFlags`: ModBossSource. The attacker first (the mod's weapons borrow the game's
// bits), then the bits, then Link's form and sword
s32 ModHit_Source(struct PlayState* play, struct Actor* by, u32 dmgFlags);

// ---------------------------------------------------------------------------------------------------------------------
// Health

#define MODHEALTH_PHASES_MAX 4

// A boss's health: what each blow does to it, its phases, and staggers. Its timers count down in ModHealth_Update
typedef struct ModBossHealth {
    s16 health;
    s16 max;
    s16 phaseAt[MODHEALTH_PHASES_MAX]; // Health at or under which the next phase begins, highest first (0: no more).
                                       // A blow stops at the line, one phase a blow, never two
    u8 phase;        // Lines passed (0 in the first phase)
    u8 countHits;    // Each blow takes 1 (2 from the Fierce Deity, 3 from the awakened Master Sword: its source,
                     // MOD_SRC_MASTER_AWAKENED), whatever its damage (the second boss's rule: the same fight with any
                     // sword), and a burn it lights nothing more (ModStatus_Update)
    u8 holdBlow;     // On by Init: a blow that would end a phase or the fight while a boss's cutscene can't start
                     // (ModBoss_CanStartCutscene: Link on Epona, text up) leaves it just above, and the next blow once
                     // it can ends it (the first boss's rule). Off for a boss whose every cutscene waits at a
                     // ModBossCsGate
    u8 staggerHits;  // Blows close together that stagger it (0: never)
    u8 streak;
    u8 burnSteady;   // A burn's points (ModStatus_Update) leave it no more invincible than it was (0 by Init: each
                     // a blow's, with its iframes): a boss whose burning is its opening (the first boss set alight in
                     // his huff). In what was padding: the size is the same
    s16 streakTimer;
    s16 staggerFrames; // How long a stagger lasts: blows meanwhile don't build the next
    s16 staggered;   // Frames left of it
    s16 iframes;     // Frames it can't be hurt after a blow (10 by Init)
    s16 invincible;  // Frames left of them
    s16 flinch;      // Frames left of a blow's jolt (8 a blow, none when it staggers): for its draw
    f32 scale;       // Damage taken times this (1 by Init): 2 caught reloading, 0 guarding. The boss sets it back
} ModBossHealth;

// What a blow did (ModHealth_TakeHit, _Hurt)
#define MODHEALTH_HIT (1 << 0)     // It hurt
#define MODHEALTH_STAGGER (1 << 1) // staggerHits blows close together: it reels
#define MODHEALTH_PHASE (1 << 2)   // A phase's line crossed: phase went up, its health is on the line
#define MODHEALTH_DEFEAT (1 << 3)  // Its health is gone
#define MODBOSSHEALTH_CANT_ACT (1 << 4) // (ModBossHurt_Take only: the fight kit, kit/mod_boss_fight.inc.c) The blow
                                       // left it stunned, frozen or electrocuted: it drops what it was doing

// A poise (a break meter beside health: blows on a colossus's legs until he falls), counted by the poise kit
// (kit/mod_boss_poise.inc.c: ModBossPoise_Reset, _TakeHit, _Update). Each blow adds its weight (its part's and source's,
// from a table of ModBossPoiseWeight lines: the most of those that match, 1 if none), times `scale`; at `max` it's
// broken (the boss falls), and the boss resets it
typedef struct ModBossPoise {
    s16 value;      // What it's taken
    s16 max;        // Broken at this
    f32 scale;      // Each blow's weight times this (1 by Reset: 2 in an opening)
    s16 iframes;    // Frames after a blow when none counts (8 by Reset)
    s16 invincible; // Frames left of them
    u16 sfxId;      // The boss's grunt as a blow counts (0: none)
    u8 hitStop;     // Frames it holds still at a blow (ModHitStop: 2 by Reset; 0 none)
} ModBossPoise;
typedef struct ModBossPoiseWeight {
    s8 part;   // A part of its (ModBossParts: hurt.part), or MODBOSS_POISE_ANY
    u8 source; // ModBossSource, MODBOSS_POISE_BLADE (any MODBOSS_SRC_IS_BLADE) or MODBOSS_POISE_ANY
    u8 weight; // What a blow that matches adds
} ModBossPoiseWeight;
#define MODBOSS_POISE_ANY 0x7F   // (A line's part or source: any)
#define MODBOSS_POISE_BLADE 0x7E // (A line's source: a blade's)
// What ModBossPoise_TakeHit says
#define MODBOSSPOISE_HIT (1 << 0)    // It counted
#define MODBOSSPOISE_BROKEN (1 << 1) // And it's at its max: the boss falls

void ModHealth_Init(ModBossHealth* hp, s16 max);
// A HIT from ModHurt_Read: its damage taken (a line's effect alone takes none: ModBossStatus's), with a red flash
// on the boss, blood, and a moment of invincibility. MODBOSSHEALTH_* (0: nothing, as while it's invincible)
s32 ModHealth_TakeHit(ModBossHealth* hp, struct PlayState* play, struct Actor* boss, ModBossHurt* hurt);
// Damage with no collider (its own blast, a rock, a lob sent back, burning) by the same rules, the blood at `pos`
// (NULL: its focus)
s32 ModHealth_Hurt(ModBossHealth* hp, struct PlayState* play, struct Actor* boss, s32 damage, Vec3f* pos);
// The same for a blow of Link's that comes with no collider (a lob he sent back): what the developer kit's tools make
// of it first (one hit kills: all it has, so it stops at the next phase's line). TakeHit does it for a HIT of his
s32 ModBossHealth_HurtByLink(ModBossHealth* hp, struct PlayState* play, struct Actor* boss, s32 damage, Vec3f* pos);
// Every frame from its update: the timers
void ModHealth_Update(ModBossHealth* hp);
// ModHealth_Fraction(hp): health left, 0 to 1 (how angry it is: 1 - this). The trail kit's, src/kit/mod_boss_trail.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Stuns, burns and ice

// What a blow's element does to a boss, drawn with the game's own damage effects (the fire, ice, light and sparks
// every enemy shows). Never with the boss's freezeTimer: a time stop holds that up, so ice would melt in stopped time
typedef struct ModBossStatus {
    s16 stun;          // Frames it can't act (stunned, frozen, electrocuted): MODSTATUS_CANT_ACT
    s16 burn;          // Frames it burns
    s16 resist;        // No new stun or freeze until this runs out (a boss can't be nut-locked)
    s16 stunFrames;    // How long each lasts (Init's: 40, 80, 60; 0: immune to it), and the resistance after
    s16 freezeFrames;
    s16 burnFrames;
    s16 resistFrames;  // (Init's: 120)
    u8 frozen;
    u8 drawType;       // ACTOR_DRAW_DMGEFF_*
    f32 alpha;         // The effect's strength (it fades)
    f32 steam;
    f32 size;          // The effect's size on each part (0.6 by Init, a body Link's size)
} ModBossStatus;

#define MODSTATUS_CANT_ACT(st) ((st)->stun > 0)

// Its functions are the status kit's, the overlay kit src/kit/mod_boss_status.inc.c (an actor that has a status includes
// it after mod_boss.h; the fight kit includes it too), compiled into the actor:
// ModStatus_Init(st).
// ModStatus_Apply(st, play, boss, hurt): after ModHurt_Read: a HIT's effect (stunned, burning, frozen, electrocuted, light), and a blunt blow breaks the
// ice. True when it can't act now: it drops what it was doing
// ModStatus_Update(st, play, boss, hp): every frame from its update: the timers, the ice thawing, and a point of damage every 20 frames while it burns
// (into `hp`; NULL: none; none either into health that counts blows, countHits: the blow that lit it was its one;
// with its `burnSteady`, a point that leaves it no more invincible than it was).
// What the burning did (MODBOSSHEALTH_*): it can end a phase or the fight like a blow
// ModStatus_Draw(st, play, boss, parts, count): from its draw: the effect over its `count` `parts` (world positions). Silent in stopped time

// ---------------------------------------------------------------------------------------------------------------------
// A body of many parts

#define MOD_PARTS_MAX 8

// What each part is (ModParts_Set)
#define MOD_PART_OFF 0   // Not there (burrowed, broken off): nothing hits it, nothing bumps into it
#define MOD_PART_BODY 1  // Takes blows
#define MOD_PART_WEAK 2  // Takes blows, and the lock-on goes to it (the first)
#define MOD_PART_ARMOR 3 // Blows bounce off: the sword recoils, arrows glance off, with a clang. A clang anywhere
                         // on it that frame wins over a blow on a soft part (as Odolwa's shield)
#define MOD_PART_SHOCK 4 // Electrified: blows land (its line decides the damage), and a sword that strikes it
                         // electrocutes Link

// A boss's body as up to 8 spheres placed every frame from its pose, each with its role: two of the game's colliders
// (soft and hard: hardness is a whole collider's), three of the frame's collider slots. The mod's hookshot takes any
// live part, armour too
typedef struct ModBossParts {
    ColliderJntSph soft;
    ColliderJntSphElement softElems[MOD_PARTS_MAX];
    ColliderJntSph hard;
    ColliderJntSphElement hardElems[MOD_PARTS_MAX];
    u8 count;
    u8 solid;               // Link and others bump into it (on by Init: the boss is made immovable)
    u8 role[MOD_PARTS_MAX]; // As registered (a blow is read with the role it was hit in)
    u8 next[MOD_PARTS_MAX]; // As set this frame
} ModBossParts;

// What hit one of its colliders, as ModHurt_Read (the piece the parts' overlay kit reads its two with): `devBlow`,
// whether a frame nothing hit `col` may take the developer kit's boss blow (ModBossParts asks it of its soft collider
// alone, which a blow of Link's sword lands on: its hard one, read first, would spend it on a read thrown away)
s32 ModHurt_ReadCol(ModBossHurt* hurt, struct PlayState* play, struct Actor* boss, Collider* col, s32 devBlow);
// Its functions (ModParts_Init, _Destroy, _Set, _Update) are the overlay kit src/kit/mod_boss_parts.inc.c's: a boss
// of many parts includes it after mod_boss.h

// ---------------------------------------------------------------------------------------------------------------------
// Its blows as colliders

#define MOD_HITBOX_MAX 4

// What a hitbox can hit (ModHitbox_Init's `targets`, any of them)
#define MOD_HITBOX_LINK (1 << 0)    // Link
#define MOD_HITBOX_ENEMIES (1 << 1) // Enemies, its own adds, as if Link had hit them (as an explosion: their own
                                    // tables decide)
#define MOD_HITBOX_THINGS (1 << 2)  // Bombs, kegs, boulders, switches

// What it does to Link (Player's own reaction to a collider's blow, which only a collider gives)
#define MOD_ELEM_HURT 0       // A blow
#define MOD_ELEM_BURN 1       // Set alight (no knockback)
#define MOD_ELEM_FREEZE 2     // Frozen in ice: he mashes free
#define MOD_ELEM_SHOCK 3      // Held shaking while it hurts
#define MOD_ELEM_KNOCKDOWN 4  // Knocked down (not under the Giant's Mask)
#define MOD_ELEM_SHOCK_DOWN 7 // Knocked down, sparking
#define MOD_ELEM_BURN_DOWN 9  // Knocked down, alight

// A sphere's flags (ModHitbox_Arm)
#define MOD_HITBOX_UNBLOCKABLE (1 << 0) // No shield or guard stops it
#define MOD_HITBOX_LETHAL (1 << 1)      // Its element as given: fire on a Deku or Zora Link and ice on a Zora kill
                                        // him (Player's own death and respawn: the fight's lost). Without it, fire
                                        // is a plain blow on them and ice a shock on a Zora
#define MOD_HITBOX_STUN (1 << 2)        // On Link's side (a hitbox of ENEMIES or THINGS): it strikes as a Deku Nut
                                        // (their tables' stun: a colossus's roar)
#define MOD_HITBOX_FIRE (1 << 3)        // On Link's side: it strikes as a fire arrow (their tables' fire: steam,
                                        // breath)

// A boss's blows (claws, a sword, a body slam, breath) as up to 4 spheres of the game's own: Link reacts as to the
// game's enemies (his shield and guards with their recoil, burning, ice, the electric stun, knockdowns; the Zora
// barrier only if its own field touches the boss). A collider's knockback is Player's own, small and from the boss's
// middle: a throw is ModStrike's. On Epona Player takes none of it
typedef struct ModBossHitbox {
    ColliderJntSph col;
    ColliderJntSphElement elems[MOD_HITBOX_MAX];
    u32 dmgFlags; // What it strikes with: Link's body's mask, or one bit (explosives) when it hits others too
    u32 frame;    // When it was last put up (play->gameplayFrames): a later result is stale
    u8 armed;     // Spheres armed this frame (a bit each)
    u8 lethal;    // Which are LETHAL
} ModBossHitbox;

// void ModHitbox_Init(ModBossHitbox* hb, struct PlayState* play, struct Actor* boss, s32 targets) (the hitbox kit's, src/kit/mod_boss_hitbox.inc.c: static there)
// void ModHitbox_Destroy(ModBossHitbox* hb, struct PlayState* play) (the hitbox kit's, src/kit/mod_boss_hitbox.inc.c: static there)
// Sphere `i` live this frame: at `pos`, `radius` across, `damage` (0x10 a heart) with `elem` (MODBOSS_ELEM_*) and
// `flags` (MODBOSS_HITBOX_*). Every frame of the blow's window, before ModHitbox_Update
// void ModHitbox_Arm(ModBossHitbox* hb, s32 i, Vec3f* pos, f32 radius, s32 damage, s32 elem, s32 flags) (the hitbox kit's, src/kit/mod_boss_hitbox.inc.c: static there)
// Every frame from its update: what last frame's spheres did to Link (MODBOSS_STRUCK_*: HIT, GUARDED by his shield or
// guard, or NOTHING), then this frame's armed ones are put up (none in stopped time)
// s32 ModHitbox_Update(ModBossHitbox* hb, struct PlayState* play) (the hitbox kit's, src/kit/mod_boss_hitbox.inc.c: static there)

// ---------------------------------------------------------------------------------------------------------------------
// Choosing its attacks

#define MOD_ATTACKS_MAX 12

// When an attack may be chosen (ModBossAttack.flags)
#define MOD_ATK_NO_REPEAT (1 << 0) // Never twice in a row
#define MOD_ATK_GROUNDED (1 << 1)  // Only at Link on his feet (a shockwave along the ground)
#define MOD_ATK_AIRBORNE (1 << 2)  // Only at Link off the ground
#define MOD_ATK_SIGHT (1 << 3)     // Only at Link it can see (nothing solid between)
#define MOD_ATK_LEVEL (1 << 4)     // Only at Link not far above or below it (a blow that has to reach him)
#define MODBOSS_ATK_DECK (1 << 5)  // One of a shuffled deck: each DECK line that fits is dealt once before any is
                                   // dealt again, and a fresh deck never deals first the one dealt last

// An attack, as a line of a boss's table
typedef struct ModBossAttack {
    u8 id;        // The boss's own (its fight state)
    u8 weight;    // How likely, against the others that fit
    u8 phase;     // From this phase on (ModBossHealth.phase)
    u8 flags;     // MODBOSS_ATK_*
    s16 minDist;  // Link this far across the ground, at least
    s16 maxDist;  // And at most (0: any)
    s16 cooldown; // Frames before it may be chosen again
} ModBossAttack;

// What a boss's choice remembers, in its struct
typedef struct ModBossAttacks {
    s16 wait;                      // Frames before the next attack: counts only while Link can be attacked
    s16 cooldown[MOD_ATTACKS_MAX]; // A line's, by its place in the table
    s16 last;                      // The id chosen last (-1: none)
    u16 dealt;                     // The DECK lines dealt from this deck (a bit each, by place: the play test's)
} ModBossAttacks;

void ModAttacks_Init(ModBossAttacks* atk, s16 firstWait);
// Every frame from its update: the cooldowns, and the wait while Link can be attacked (not in a cutscene, dying, in
// text or a scene change). True once it's time to attack
s32 ModAttacks_Update(ModBossAttacks* atk, struct PlayState* play);
// The next attack, from `table` (`count` lines, at most MOD_ATTACKS_MAX), for Link as he is now in `phase`: the
// lines that fit, weighed. Its id, and `gap` frames to wait after it; -1 when none fits (Link on a ledge out of reach:
// the boss moves, and it asks again in a moment)
s32 ModAttacks_Choose(ModBossAttacks* atk, struct PlayState* play, struct Actor* boss, const ModBossAttack* table,
                      s32 count, s32 phase, s16 gap);

// ---------------------------------------------------------------------------------------------------------------------
// An attack as a timeline

#define MOD_LUNGE_THROUGH 127 // A step's lunge: a dash through where Link stands, and a little past

// What a step does besides (ModBossStep.flags)
#define MOD_STEP_TRACK (1 << 0)     // It turns towards Link (a wind-up)
#define MOD_STEP_OPEN (1 << 1)      // Its opening: the boss decides what that means (a weak part out, double damage)
#define MOD_STEP_STILL (1 << 2) // It holds the body still: a body steered from outside its moves (Link's colossus, by the
                                // stick) walks only in the steps without it (the actor asks its step's flags)

// One step of an attack: a pose held for some frames. A list of them ends with a step of 0 frames
typedef struct ModBossStep {
    u8 frames;  // How long (times the move's haste)
    u8 pose;    // The boss's own pose, handed back
    u8 rate;    // How fast it blends there, a hundredth a frame (the boss's to use)
    u8 hits;    // Which of its hitbox spheres are live (a bit each: the boss arms them)
    s8 lunge;   // Its speed forward as the step starts (it eases off), or MOD_LUNGE_THROUGH
    u8 event;   // The boss's own event (a sound, a shot), handed back on the step's first frame
    u8 flags;   // MODBOSS_STEP_*
    s16 spin;   // Turned a frame
} ModBossStep;

typedef struct ModBossMove {
    const ModBossStep* steps; // NULL when none is on
    s16 step;
    s16 timer;
    f32 haste;  // Each step's frames times this (0.7: a phase faster)
    f32 lunge;
    u8 event;   // This frame's (0 if none)
} ModBossMove;

void ModMove_Start(ModBossMove* move, const ModBossStep* steps, f32 haste);
// Every frame from its update while one's on: the step it's in, NULL once it's done (then it's off). It turns the boss
// (its spin, tracking Link) and sets its speed (the lunge, along where it faces): no steering meanwhile
const ModBossStep* ModMove_Update(ModBossMove* move, struct Actor* boss);
// Frames from the first frame of its step `from` to the first frame of its step `to`, as the move counts them (its
// haste's): a warning ring placed on the one for a blow on the other shows to that frame for this many + 1, and an
// animation begun on the one reaches its frame F on the other at a speed of F / (this + 1). ModBossMove_Frames(move,
// from, to): the trail kit's, src/kit/mod_boss_trail.inc.c (an actor that counts a move's frames includes it), on a step's
// frames as the move counts them, its haste's (ModBossMove_StepFrames: the code segment's)
s32 ModBossMove_StepFrames(ModBossMove* move, const ModBossStep* step);
// Frames into the whole move (0 on its first frame), as it counts them: a moment between its steps (a sweep's hand
// along its path), what a body that keeps its own clock read by hand before. Only while it's on (after its Update this
// frame)
#define ModBossMove_Frame(move) (ModBossMove_Frames((move), 0, (move)->step + 1) - (move)->timer - 1)

// ---------------------------------------------------------------------------------------------------------------------
// Warnings

#define MODBOSS_WARN_FLAMES 12

// A ring of flames (about 100 to 280 units tall) on the ground where something will land or go off, closing in and
// quickening as it nears: the player's warning, with no geometry of its own, each flame on the ground under it
// (slopes, steps)
typedef struct ModBossWarn {
    Vec3f centre;
    f32 radius;
    s16 timer;  // Frames to impact (0: off)
    s16 frames;
    u8 prim[3]; // Its colours (Place sets fire's)
    u8 env[3];
    f32 flameY[MODBOSS_WARN_FLAMES];
} ModBossWarn;

// The radius of the game's round shadow (gCircleShadowDL, gameplay_keep) drawn at scale 1, as it shows: one triangle
// about 257 a side (its inscribed circle 74, which isn't the disc), its 32x32 soft disc texture mapped at about 3.6
// units a texel, the texture's half-alpha radius 14.3 texels. A mark on the ground under a warning ring (ModMark_Draw,
// the overlay kit src/kit/mod_mark.inc.c) is drawn at the ring's radius / this
#define MOD_MARK_UNIT 52.0f

// A warning round `centre` (on the ground: its height is looked for), `radius` across, for `frames`
// void ModWarn_Place(ModBossWarn* warn, struct PlayState* play, Vec3f* centre, f32 radius, s16 frames) (the warn kit's, src/kit/mod_boss_warn.inc.c: static there)
// It follows something (Link, until the strike locks on): one probe at the new centre
// void ModWarn_Move(ModBossWarn* warn, struct PlayState* play, Vec3f* centre) (the warn kit's, src/kit/mod_boss_warn.inc.c: static there)
// Every frame from its update
// void ModWarn_Update(ModBossWarn* warn) (the warn kit's, src/kit/mod_boss_warn.inc.c: static there)
// void ModWarn_Draw(ModBossWarn* warn, struct PlayState* play) (the warn kit's, src/kit/mod_boss_warn.inc.c: static there)
#define MODWARN_CLEAR(warn) ((warn)->timer = 0)

// The tell before a shot: a glint at `pos` and the lock-on chime from `boss`
void ModGlint(struct PlayState* play, struct Actor* boss, Vec3f* pos);

// ---------------------------------------------------------------------------------------------------------------------
// Things it throws

// The velocity that takes something from `from` to `to` in exactly `frames` frames, falling by `gravity` a frame (as
// the kit moves things: velocity.y -= gravity, then pos += velocity)
// void ModBoss_LobVelocity(Vec3f* velocity, Vec3f* from, Vec3f* to, s16 frames, f32 gravity) (the lobs kit's, src/kit/mod_boss_lobs.inc.c: static there)

// How Link can send something back (ModBoss_PlayerDeflects), by the game's own rules
#define MOD_DEFLECT_SHIELD (1 << 0) // The Hero's Shield (or a Goron's or Deku's guard with it), as the Octoroks'
                                    // rocks and the Deku nuts. Not the Mirror Shield
#define MOD_DEFLECT_MIRROR (1 << 1) // The Mirror Shield up and facing it, as Majora's beam
#define MOD_DEFLECT_SWORD (1 << 2)  // His blade swung through it

// Whether Link sends back something at `pos`, `radius` across, by one of `how` (MODBOSS_DEFLECT_*): which, or 0
s32 ModBoss_PlayerDeflects(struct PlayState* play, Vec3f* pos, f32 radius, s32 how);

#define MOD_LOBS_MAX 6

typedef struct ModBossLob {
    Vec3f pos;
    Vec3f velocity;
    s16 timer;  // Frames left before it goes off in the air (0: gone)
    u8 bounces; // Bounces left before it goes off on the ground
    u8 damage;
    u8 back;    // Sent back by Link: it flies at the boss
    u8 sitting; // Landed on its fuse (ModBossLobs.fuse): it hisses where it lies until its time's up
    u8 hitFlags;  // Its blast's MODBOSS_HIT_* (0 by Throw: Link's guard towards it takes it)...
    u8 knockback; // ...and how hard it throws him (0 by Throw: the kit's 8). Set after Throw (the first boss's cans: no guard
                  // stops the flyer's, both throw 12). In what was padding: the size is the same
} ModBossLob;

// Bombs and rocks thrown in arcs that land where they're aimed, bounce, and go off. Set gravity, blast and deflect
// before throwing
typedef struct ModBossLobs {
    ModBossLob lob[MOD_LOBS_MAX];
    f32 gravity;   // Taken off their speed up each frame
    f32 blast;     // How far round each goes off
    u8 deflect;    // How Link can send them back (MODBOSS_DEFLECT_*; 0: he can't)
    u8 style;      // What they are (MODBOSS_LOBS_*; 0: bombs, as the kit always had). In what was padding: the size is
                   // the same
    s16 frame;
    s16 fuse;      // Frames one that lands with no bounces left lies hissing before it goes off (0: it goes off as it
                   // lands)
    u8 targets;    // Whom they strike: MOD_HITBOX_LINK (or 0: as the kit always has), or Link's side (ENEMIES,
                   // THINGS): never Link then, and what they strike struck by the lobs kit's hitbox
                   // (ModBossLobs_StrikeOthers, kit/mod_boss_lobs.inc.c)
    u8 wentOff;    // The slots that went off in the last Update (a bit each), at their pos
} ModBossLobs;

// What a set of lobs is (ModBossLobs.style)
#define MODBOSS_LOBS_ROCK (1 << 0) // Heavy rocks, not bombs: one comes down (on the ground after its last bounce, a wall,
                                   // its time up) with a crash and no blast: a ring of dust, a rock's break and a small
                                   // quake where it lands. It still strikes what's within `blast` there (Link, or Link's
                                   // side's targets: wentOff), its bounces a rock bounding on, and it falls on through
                                   // water to the bottom with a splash (a bomb sinks harmless)

// Whether a set of lobs or hazards strikes Link (its `targets`: 0 is Link, as the kit always had it)
#define MODBOSS_TARGETS_LINK(targets) (((targets) == 0) || ((targets) & MOD_HITBOX_LINK))

// One from `from`, landing on `to` after `frames`, bouncing `bounces` times before it goes off. Its slot, or -1
// s32 ModLobs_Throw(ModBossLobs* lobs, Vec3f* from, Vec3f* to, s16 frames, s32 damage, s32 bounces) (the lobs kit's, src/kit/mod_boss_lobs.inc.c: static there)
// Every frame from its update: they fly; go off on Link (his guard towards it takes it), on the ground after their
// last bounce, against a wall or when their time's up, or sink in the water; one Link sends back flies at the boss and
// goes off on it. How many went off on the boss (ModHealth_Hurt it for them)
// s32 ModLobs_Update(ModBossLobs* lobs, struct PlayState* play, struct Actor* boss) (the lobs kit's, src/kit/mod_boss_lobs.inc.c: static there)
// Each a ball of fire in `prim` and `env`
// void ModLobs_Draw(ModBossLobs* lobs, struct PlayState* play, u8* prim, u8* env) (the lobs kit's, src/kit/mod_boss_lobs.inc.c: static there)
// void ModLobs_Clear(ModBossLobs* lobs) (the lobs kit's, src/kit/mod_boss_lobs.inc.c: static there)
// The lobs kit (kit/mod_boss_lobs.inc.c, an overlay kit) has the rest: ModBossLobs_Detonate (one goes off now, an
// airburst), a warning ring on the ground where each lands, kept with it (ModBossLobMarks: _ThrowMarked, _UpdateMarks,
// _DrawMarks), each drawn its own way (ModBossLobs_DrawEach) and Link's side's lobs striking what they reach, where
// they land and, if asked, in flight (ModBossLobs_StrikeOthers)
typedef struct ModBossLobMarks {
    ModBossWarn warn[MOD_LOBS_MAX]; // A lob's, by its slot
} ModBossLobMarks;
// A lob's own look (ModBossLobs_DrawEach): `lob` in `slot`, from the boss's draw
typedef void (*ModBossLobDraw)(struct PlayState* play, ModBossLob* lob, s32 slot, void* arg);

// ---------------------------------------------------------------------------------------------------------------------
// Hazards

#define MOD_HAZARDS_MAX 6

// What a hazard is (ModBossHazard.kind)
#define MOD_HAZARD_RING 1 // A shockwave spreading along the ground: it reaches Link only on his feet (jump it)
#define MOD_HAZARD_FIRE 2 // A patch of burning ground: walking in it sets him alight
#define MOD_HAZARD_ROCK 3 // A rock falling on a spot, marked on the ground before it lands

typedef struct ModBossHazard {
    Vec3f pos;
    f32 radius;  // RING: how far it's spread; FIRE, ROCK: its size
    f32 speed;   // RING: how fast it spreads
    f32 reach;   // RING: how far it goes
    s16 timer;   // Frames left (0: gone); ROCK: before it lands
    s16 frames;
    u8 kind;
    u8 damage;
    u8 struck;   // RING: it's reached Link once (a ring hurts him once)
    u8 how;      // RING: MODBOSS_RING_* (the hazards kit's ModBossHazards_RingEx; 0 by Ring). In what was padding: the
                 // size is the same
} ModBossHazard;

// How a ring spreads and strikes (ModBossHazard.how, ModBossHazards_RingEx's)
#define MODBOSS_RING_WHOLE (1 << 0) // On Link's side: it strikes across its whole width, middle to edge (one sphere as
                                    // wide as it's spread: whatever's inside it, things too), not only the enemies its
                                    // edge passes under (ModBossHazards_StrikeOthers)
#define MODBOSS_RING_EASE (1 << 1)  // It spreads fast, then slows: `speed` is the share of the way left to its reach it
                                    // goes each frame (0.3: a stomp's dust thrown out), not units a frame

typedef struct ModBossHazards {
    ModBossHazard hazard[MOD_HAZARDS_MAX];
    s16 frame;
    u8 targets;  // Whom they strike: MOD_HITBOX_LINK (or 0: as the kit always has), or Link's side (ENEMIES,
                 // THINGS): never Link then, and what they reach struck by the hazards kit's hitbox
                 // (ModBossHazards_StrikeOthers, kit/mod_boss_hazards.inc.c)
    u8 ownLook;  // The kinds it draws no look for (a bit each, 1 << MODBOSS_HAZARD_*): the boss's own, or the hazards
                 // kit's (ModBossHazards_Blasts: a ring as a row of explosions)
    u8 landed;   // The ROCKs that landed in the last Update (a bit each)
    u8 ringThrow; // How hard a ring throws Link (its knockback; 0: the kit's 8) and how far it shoves a guard (0:
    u8 ringShove; // none): a boss's own heavier wave (the first boss's 14 and 15). In what was padding: the size is the same
    u8 live;      // The hazards that ran in the last Update (a bit each), their last frame too: what Link's side's
                  // strike (ModBossHazards_StrikeOthers). In what was padding: the size is the same
} ModBossHazards;

// A shockwave from `pos` (on the ground), spreading `speed` a frame to `reach`. Its slot, or -1 (all in use)
// s32 ModHazards_Ring(ModBossHazards* hz, Vec3f* pos, f32 speed, f32 reach, s32 damage) (the hazards kit's, src/kit/mod_boss_hazards.inc.c: static there)
// Burning ground round `pos`, `radius` across, for `frames`
// s32 ModHazards_Fire(ModBossHazards* hz, Vec3f* pos, f32 radius, s16 frames, s32 damage) (the hazards kit's, src/kit/mod_boss_hazards.inc.c: static there)
// A rock landing on `pos` (on the ground) after `frames`, `radius` across where it lands
// s32 ModHazards_Rock(ModBossHazards* hz, Vec3f* pos, f32 radius, s16 frames, s32 damage) (the hazards kit's, src/kit/mod_boss_hazards.inc.c: static there)
// Every frame from its update: they spread, burn and fall, and reach Link (ModStrike: his guard towards them
// takes them)
// void ModHazards_Update(ModBossHazards* hz, struct PlayState* play, struct Actor* boss) (the hazards kit's, src/kit/mod_boss_hazards.inc.c: static there)
// void ModHazards_Draw(ModBossHazards* hz, struct PlayState* play) (the hazards kit's, src/kit/mod_boss_hazards.inc.c: static there)
// void ModHazards_Clear(ModBossHazards* hz) (the hazards kit's, src/kit/mod_boss_hazards.inc.c: static there)
// The hazards kit (kit/mod_boss_hazards.inc.c, an overlay kit) has the rest: a ring that eases out or strikes across
// its whole width (ModBossHazards_RingEx, MODBOSS_RING_*), a ring's look as a row of explosions along it
// (ModBossHazards_Blasts, with its kind in `ownLook`), Link's side's hazards striking what they reach
// (ModBossHazards_StrikeOthers), and fires only for show (ModBossFires below)

#define MODBOSS_FIRES_MAX 16

// Fires for show (a town burning, a wreck, where a fireball landed): no hurt (burning ground is ModHazards_Fire),
// up to 16, each catching after a delay, the oldest giving way to a new one once they're all lit (or first a lit one
// of the size `givesWay` names: a trail of spilt fuel burning down as new fires start). The hazards kit's
// ModBossFires_Add, _Catch, _Update, _Clear
typedef struct ModBossFires {
    Vec3f pos[MODBOSS_FIRES_MAX];
    s16 scale[MODBOSS_FIRES_MAX]; // Its flames' size (ModFx_Fire's); 80 and up smoke too
    s16 delay[MODBOSS_FIRES_MAX]; // -1: not lit (spilt fuel, waiting for ModBossFires_Catch); 0: burning; more: catching
                                  // in that many frames
    u8 count;
    u8 next;                      // The one a new fire takes the place of once they're all in use
    s16 frame;
    s16 givesWay;                 // A lit fire of this scale gives way first once they're all in use (0: none)
} ModBossFires;

// ---------------------------------------------------------------------------------------------------------------------
// Hit-stop, slow motion and death

// A heavy blow's moment: the boss alone holds still `frames` frames (at most 4), as it would in a time stop, which it
// can only add to, never cut short. Not in a cutscene: its camera runs in its update. Blows on it meanwhile don't count.
// ModHitStop(boss, frames) and ModBoss_SlowMotion(play) are the trail kit's, src/kit/mod_boss_trail.inc.c (an actor that
// calls them includes it after mod_boss.h; the death and poise kits include it too)
// The whole game at half speed for each frame it's called (every other frame held, as the game's finishing blow
// holds it), ModBoss_SlowMotion. In a cutscene only: held frames drop Link's button presses. It ends any screen fill
// that's up

// What ModDeath_Update says
#define MODDEATH_EV_BLAST 1 // An explosion over its body this frame
#define MODDEATH_EV_FINAL 2 // The last, great one
#define MODDEATH_EV_DONE 3  // Over: its reward, and its cutscene ends

// Its death as a sequence, in its own cutscene: the finishing blow's freeze, slow motion, explosions over its body,
// fading, and a last great blast that whites the screen out (the kit's owned flash: stop it in Destroy). Set its
// timings before ModDeath_Start
typedef struct ModBossDeath {
    s16 timer;
    s16 frames;      // How long, all of it
    s16 slowFrames;  // Slow motion after the finishing blow
    s16 blastEvery;  // An explosion over its body every this many frames (0: none)
    s16 blastsEnd;   // Until here; it fades out after
    f32 blastRadius;
    f32 fade;        // 1, then down to 0 after the blasts: draw it at this
    ModBossFlash flash; // The last blast's white
} ModBossDeath;

// Its functions (ModDeath_Start, _Update) are the overlay kit src/kit/mod_boss_death.inc.c's: a boss that dies this
// way includes it after mod_boss.h

// ---------------------------------------------------------------------------------------------------------------------
// Trails

#define MODBOSS_TRAIL_POINTS 6

// The streak behind a claw or a blade as it swings: the last few places of its tip
typedef struct ModBossTrail {
    Vec3f point[MODBOSS_TRAIL_POINTS]; // Newest first
    u8 count;
} ModBossTrail;

// Its functions are the trail kit's, src/kit/mod_boss_trail.inc.c (an actor with a trail includes it after mod_boss.h):
// ModTrail_Push(trail, pos), where the tip is this frame (while it swings); ModTrail_Fade(trail), a frame without a
// swing: it shortens; ModTrail_Draw(trail, play, width, r, g, b), streaks `width` across in `r` `g` `b`, thinner and
// fainter with age
#define MODTRAIL_CLEAR(trail) ((trail)->count = 0)

#endif
