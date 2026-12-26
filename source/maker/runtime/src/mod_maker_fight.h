#ifndef MOD_MAKER_FIGHT_H
#define MOD_MAKER_FIGHT_H

#include "global.h"
#include "mod_boss.h"
#include "mod_maker.h"
#include "mod_maker_model.h"

/**
 * Mod: what the maker's boss and its creatures share (maker/README.md, "Bodies and attack cards"): a body, any of the
 * models either game has with a pose for each thing it does (ModMakerBodyRec, a row of MOD_MAKER_TABLE_BODIES), and its
 * attacks, a list of cards (ModMakerCardRec, MOD_MAKER_TABLE_CARDS), each played as a timeline: a tell, the blow, an
 * opening. An overlay kit (src/kit/maker_fight.inc.c), included after the boss kit's pieces by each actor that fights.
 *
 * - ModMakerFight_Init from Init, _Destroy from Destroy (it lets go of Link, its adds and its models);
 * - ModMakerFight_Start as its fight begins (or it notices Link);
 * - ModMakerFight_Play(fight, play, actor, id) begins a card; _Card every frame while one's in play (fight->card >= 0);
 * - ModMakerFight_Update every frame it fights: its shots, waves, beams and marks, its time knocked down;
 * - ModMakerFight_Takes(fight, play, actor, hurt) of a blow that landed: whether it hurts (what may hurt it, its armour)
 *   and whether it knocks it down;
 * - ModMakerFight_Move once an update after the actor's moved: its body's place, its poses' frames;
 * - ModMakerFight_Draw from Draw.
 */

// ---------------------------------------------------------------------------------------------------------------------
// The body

// Its poses (ModMakerBodyRec.pose): an animation each, its standing one's in place of one it hasn't
#define MAKER_POSE_STAND 0
#define MAKER_POSE_WALK 1
#define MAKER_POSE_WINDUP 2 // An attack's tell
#define MAKER_POSE_ATTACK 3
#define MAKER_POSE_JUMP 4
#define MAKER_POSE_ROAR 5 // Its intro, a new phase, adds called in
#define MAKER_POSE_HURT 6
#define MAKER_POSE_DOWN 7 // Knocked down, open to every blow
#define MAKER_POSE_DIE 8
#define MAKER_POSE_REST 9 // Its opening, after an attack
#define MAKER_POSES 10

#define MAKER_BODY_DIPS (1 << 0) // One that floats comes down to the ground in its openings
#define MAKER_BODY_BOBS (1 << 1) // Up and down a little as it floats
#define MAKER_BODY_PARTS 2       // Other models beside it at most (hands, a rider)
#define MAKER_BODY_TAIL_MAX 12   // Models following it, one behind the other
#define MAKER_BODY_NONE 0xFFFF

typedef struct ModMakerBodyRec {
    /* 0x00 */ u16 model;    // Its model's record (MOD_MAKER_TABLE_MODELS)
    /* 0x02 */ s16 radius;   // Its body round its feet, world units at its own size
    /* 0x04 */ s16 height;
    /* 0x06 */ s16 base;     // How far its model is raised so that it stands on the ground
    /* 0x08 */ s16 lift;     // How high it floats (0: it walks)
    /* 0x0A */ u8 flags;     // MAKER_BODY_*
    /* 0x0B */ u8 tail;      // How many of `tailModel` follow it
    /* 0x0C */ u16 tailModel;
    /* 0x0E */ s16 tailGap;  // World units between them
    /* 0x10 */ u16 part[MAKER_BODY_PARTS]; // The models beside it (MAKER_BODY_NONE: none)
    /* 0x14 */ s16 partAt[MAKER_BODY_PARTS][3]; // Where each is: to its side, up, ahead
    /* 0x20 */ u32 pose[MAKER_POSES]; // Its animations, segmented (0: none)
    /* 0x48 */ u32 partPose[MAKER_BODY_PARTS][2]; // Each part's while it attacks, and else (0: its model's own)
    /* 0x58 */ u16 cry;      // Its sounds (NA_SE_*, 0: the maker's own choice): as it begins,
    /* 0x5A */ u16 cryHurt;  // hurt,
    /* 0x5C */ u16 cryDie;   // beaten
    /* 0x5E */ u16 cryAttack; // and at an attack's tell
} ModMakerBodyRec; // size = 0x60

#define MAKER_BODY_PATH 48 // Its last places kept, for its tail

typedef struct ModMakerBody {
    ModMakerBodyRec rec;
    u8 on;            // It has one (else the kit's stand-in flame)
    u8 ready;         // Its model's in, and drawn
    u8 pose;          // The pose it's in (MAKER_POSES: a card's own animation)
    u8 hidden;        // Not drawn, nor hit: under the ground, or gone for a moment
    s16 wait;         // Frames it has waited for its model
    s16 turn;         // Turned past where it faces (a spin), only drawn
    s16 timer;
    u8 pathAt;        // The newest place in `path`
    u8 partsActing;
    f32 size;
    f32 raise;        // How high it floats now
    ModMakerModel model;
    ModMakerModel* part[MAKER_BODY_PARTS]; // (NULL: none, or no memory for it)
    ModMakerModel* tail;
    Vec3f* path;
} ModMakerBody;

// ---------------------------------------------------------------------------------------------------------------------
// The cards

// What a card does (ModMakerCardRec.kind)
#define MAKER_CARD_CHARGE 0 // A run at Link: speed, range (how far at most), damage on touch
#define MAKER_CARD_SLAM 1   // A leap onto where Link is, and a shockwave from where it lands: speed (the wave's), range
                            // (how far the wave goes), damage
#define MAKER_CARD_VOLLEY 2 // Shots at Link: count, speed, range (how far they fly), damage, how they spread (`finish`)
#define MAKER_CARD_SUMMON 3 // Adds: count of an enemy (actor, params, its object), range (how far out)
#define MAKER_CARD_GRAB 4   // A lunge at Link that takes hold of him (the kit's grab): speed, range (how far it lunges
                            // at most), then he's held `hold` frames, struggling against its `grip`, and thrown or
                            // crushed for its damage unless he's struggled free
#define MAKER_CARD_SWIPE 5  // A blow in front of it: speed (its step in), range (how far it reaches), hold (its frames)
#define MAKER_CARD_SPIN 6   // Turning round and round after Link: speed, range (how far it reaches), hold
#define MAKER_CARD_BEAM 7   // A beam along where it faces, turned slowly after him: range (its width), hold
#define MAKER_CARD_BREATH 8 // Breathed out ahead: range, hold, its element
#define MAKER_CARD_RAIN 9   // Rocks from above (or lightning, by its element) round Link: count, range (how far round)
#define MAKER_CARD_BURROW 10 // Under the ground after Link, and up beneath him: speed, range (how far round it strikes),
                            // hold (how long it stays under at most)
#define MAKER_CARD_ORBS 11  // Balls that follow Link: count, speed; struck back at it with a blade or the Mirror Shield
                            // they knock it down, once it has struck them back itself `grip` times
#define MAKER_CARD_VANISH 12 // Gone, and back somewhere round Link: range (how far from him), hold (how long), count
#define MAKER_CARD_REST 13  // Nothing: an opening for `hold` frames, in its attack's pose (a mouth held open)
#define MAKER_CARD_KINDS 14

// How a grab card ends, if he hasn't struggled free (ModMakerCardRec.finish)
#define MAKER_FINISH_THROW 0 // Thrown along its facing: the damage as he lands
#define MAKER_FINISH_CRUSH 1 // Squeezed for the damage, then dropped at its feet
// How a volley's shots spread (ModMakerCardRec.finish)
#define MAKER_SPREAD_STREAM 0 // One after another at him
#define MAKER_SPREAD_FAN 1    // All at once, side by side
#define MAKER_SPREAD_RING 2   // All at once, all the way round it

// What a card's made of (ModMakerCardRec.element): its colours, and what else it does to Link
#define MAKER_ELEMENT_PLAIN 0
#define MAKER_ELEMENT_FIRE 1  // Burns
#define MAKER_ELEMENT_ICE 2
#define MAKER_ELEMENT_SHOCK 3 // Throws him down, sparking
#define MAKER_ELEMENT_LIGHT 4
#define MAKER_ELEMENT_DARK 5
#define MAKER_ELEMENT_POISON 6
#define MAKER_ELEMENT_WATER 7
#define MAKER_ELEMENTS 8

// A card, a row of MOD_MAKER_TABLE_CARDS: each number is clamped to its kind's range at Init (sMakerLimits)
typedef struct ModMakerCardRec {
    /* 0x00 */ u8 kind;      // MAKER_CARD_*
    /* 0x01 */ u8 damage;    // Health off Link a blow (16 a heart)
    /* 0x02 */ u8 count;     // VOLLEY: shots; SUMMON: adds; RAIN: rocks; ORBS: balls; VANISH: times
    /* 0x03 */ u8 weight;    // Dealt at random: its copies in the deck, how often it comes up (dealt in turn, once in
                             // its place)
    /* 0x04 */ s16 speed;    // Tenths of a unit a frame: CHARGE its run, SLAM its wave's spread, VOLLEY its shots'
    /* 0x06 */ s16 range;    // By its kind (above)
    /* 0x08 */ s16 windup;   // Frames of its tell before the blow
    /* 0x0A */ s16 recovery; // Frames of its opening after it
    /* 0x0C */ s16 actorId;  // SUMMON: the enemy (ACTOR_*)
    /* 0x0E */ s16 params;   // SUMMON: its params
    /* 0x10 */ s16 objectId; // SUMMON: its object (OBJECT_*: 0 for one in the keeps)
    /* 0x12 */ s16 hold;     // GRAB: frames it holds him before its finish; else how long its blow goes on
    /* 0x14 */ u8 grip;      // GRAB: how much of his struggling it undoes each frame (the kit's grab's hardness, 1 on);
                             // ORBS: how many times it strikes one back
    /* 0x15 */ u8 finish;    // GRAB: MAKER_FINISH_*; VOLLEY: MAKER_SPREAD_*
    /* 0x16 */ u8 element;   // MAKER_ELEMENT_*
    /* 0x17 */ u8 pad;
    /* 0x18 */ u32 windupAnim; // Its body's animations for this card alone, segmented (0: its poses)
    /* 0x1C */ u32 blowAnim;
    /* 0x20 */ s16 near;     // Only while Link is at least this far...
    /* 0x22 */ s16 far;      // ...and at most this far (0: any)
    /* 0x24 */ s32 pad24;
} ModMakerCardRec; // size = 0x28

// ---------------------------------------------------------------------------------------------------------------------
// What hurts it

// Weapons in groups (ModMakerTough.hurts, .stuns)
#define MAKER_WEAPON_BLADE (1 << 0)
#define MAKER_WEAPON_ARROW (1 << 1)
#define MAKER_WEAPON_FIRE (1 << 2)
#define MAKER_WEAPON_ICE (1 << 3)
#define MAKER_WEAPON_LIGHT (1 << 4)
#define MAKER_WEAPON_BOMB (1 << 5)
#define MAKER_WEAPON_NUT (1 << 6)
#define MAKER_WEAPON_HOOKSHOT (1 << 7)
#define MAKER_WEAPON_GORON (1 << 8)
#define MAKER_WEAPON_ZORA (1 << 9)
#define MAKER_WEAPON_DEKU (1 << 10)
#define MAKER_WEAPON_OTHER (1 << 11)
#define MAKER_WEAPONS 0xFFF

#define MAKER_ARMOUR_NONE 0
#define MAKER_ARMOUR_OPENING 1 // Hurt only in its openings (after an attack, or knocked down)
#define MAKER_ARMOUR_DOWN 2    // Hurt only while it's knocked down
#define MAKER_ARMOUR_FRONT 3   // Hurt from behind, or in its openings: a shield before it
#define MAKER_ARMOURS 4

typedef struct ModMakerTough {
    /* 0x0 */ u16 hurts;  // MAKER_WEAPON_*: what hurts it (0: everything)
    /* 0x2 */ u16 stuns;  // What knocks it down (0: nothing)
    /* 0x4 */ u8 armour;  // MAKER_ARMOUR_*
    /* 0x5 */ u8 pad;
} ModMakerTough; // size = 0x6

#define MAKER_FIGHT_STEPS 4 // A card's timeline: its tell, its blow, its opening, the end

// A ball struck back at it (MAKER_CARD_ORBS)
typedef struct ModMakerBall {
    Vec3f pos;
    f32 speed;
    s16 timer;
    u8 rally; // How many more times it'll strike one back
} ModMakerBall;

typedef struct ModMakerFight {
    ModMakerBody body;
    ModMakerTough tough;
    ModMakerCardRec* cards; // Its actor's own
    f32 radius;           // Its body, at its size
    f32 height;
    Vec3f middle;         // Its body's middle this frame
    s8 card;              // The card being played (its place in `cards`; -1: none)
    u8 element;           // The last card's
    u8 open;              // It's in an opening
    u8 grabs;             // Times a grab card took hold of Link
    u8 grabsFreed;        // Times he struggled free
    u8 grabsEnded;        // Times it threw or crushed him
    u8 returned;          // Balls struck back at it that landed
    u8 clangs;            // Blows its armour turned
    s16 actTimer;         // Frames into the card's blow
    s16 down;             // Frames it's knocked down for yet
    s16 downWait;         // Frames before it can be again
    u16 downs;            // Times it was
    u16 dealt;            // Cards dealt
    ModBossSteer steer;   // How it moves (walks, charges, leaps)
    ModBossTarget target; // Whom it aims at
    ModBossMove move;     // The card being played, as a timeline
    ModBossStep steps[MAKER_FIGHT_STEPS + 1];
    ModBossHit hit;       // The card's blow on Link
    ModBossGrab grab;     // A grab card's hold on Link
    ModBossMinions minions; // Its adds, tracked
    ModBossWarn warn;     // A slam's mark where it lands
    ModBossHazards hazards; // Its shockwaves, its rocks and burning ground
    ModBossBeam beam;
    ModBossOrbs orbs;
    ModBossBolts bolts;
    ModBossShots shots;
    ModMakerBall ball;
} ModMakerFight;

#endif
