#ifndef Z_BOSS_MAKER_H
#define Z_BOSS_MAKER_H

#include "global.h"
#include "mod_boss.h"
#include "mod_maker.h"
#include "mod_maker_fight.h"

/**
 * Mod: the Zelda maker's boss (maker/README.md, "The boss"): a boss fought in a room of a project's scene, on the boss
 * kit (docs/boss-kit.md, "A fight in a room"). Everything it is comes from its record (ModMakerBossRec, a row of the
 * maker's MOD_MAKER_TABLE_BOSSES: its params are its index), its body's and its cards' (mod_maker_fight.h, shared with
 * the maker's creatures), read once at Init and clamped to what the runtime can do: a bad project never crashes the game.
 */

#define BOSS_MAKER_PHASES MODHEALTH_PHASES_MAX // Its phases: each a line of its health (the kit's ModBossHealth)
#define BOSS_MAKER_PHASE_CARDS 6               // A phase's cards at most (a deck: under MOD_ATTACKS_MAX)
#define BOSS_MAKER_CARDS (BOSS_MAKER_PHASES * BOSS_MAKER_PHASE_CARDS)

// How a phase deals its cards (ModMakerBossPhase.order)
#define BOSS_MAKER_ORDER_TURN 0   // One after another, in the order the project lists them
#define BOSS_MAKER_ORDER_RANDOM 1 // Shuffled: the kit's deck (MODBOSS_ATK_DECK), each card its weight's times in it,
                                  // all of it dealt before any again
#define BOSS_MAKER_DECK_MAX MOD_ATTACKS_MAX // A shuffled deck's cards, its weights' copies: the kit's table at most

// Where it is in its story (BossMaker.state: what the play test reads)
#define BOSS_MAKER_STATE_WAIT 0   // Waiting in its room for Link
#define BOSS_MAKER_STATE_INTRO 1  // Its intro (its title, its theme)
#define BOSS_MAKER_STATE_FIGHT 2
#define BOSS_MAKER_STATE_BEATEN 3 // Its death, in its defeat's cutscene
#define BOSS_MAKER_STATE_REWARD 4 // Beaten: its reward out, unseen

// A phase of its fight, in its record
typedef struct ModMakerBossPhase {
    /* 0x0 */ u8 from;       // It begins at this share of the boss's health left, in hundredths (the first: 100)
    /* 0x1 */ u8 order;      // BOSS_MAKER_ORDER_*
    /* 0x2 */ u8 count;      // Its cards (1 to BOSS_MAKER_PHASE_CARDS)
    /* 0x3 */ u8 pause;      // Frames between its cards
    /* 0x4 */ u16 firstCard; // Its first card's record (MOD_MAKER_TABLE_CARDS); the rest follow it
    /* 0x6 */ u8 speed;      // How fast it walks between cards, tenths of a unit a frame
    /* 0x7 */ u8 move;       // How (ModBossSteerMode): after Link, keeping its distance, round him, away, or not at all
} ModMakerBossPhase; // size = 0x8

// Its record, a row of the maker's MOD_MAKER_TABLE_BOSSES (written by makerkit's boss part, its size checked against
// maker/out/runtime.json's)
typedef struct ModMakerBossRec {
    /* 0x00 */ u16 body;        // Its body's record (MOD_MAKER_TABLE_BODIES; MAKER_BODY_NONE: the kit's stand-in flame)
    /* 0x02 */ s16 scale;       // Its body's size, in hundredths of the game's own (100)
    /* 0x04 */ s16 health;      // Blows it takes (the kit's countHits: a sword blow 1, whatever the sword)
    /* 0x06 */ u16 titleTextId; // Its title, a project message in the title-card box (0: none)
    /* 0x08 */ u16 music;       // Its theme, NA_BGM_* (NA_BGM_DISABLED or past the game's songs: none)
    /* 0x0A */ u8 warp;         // A blue warp out once it's beaten (to warpTo)
    /* 0x0B */ u8 phaseCount;   // 1 to BOSS_MAKER_PHASES
    /* 0x0C */ ModMakerFlag beaten; // Set when it's beaten; while it's set it isn't fought again (a cycle flag: back
                                    // next cycle)
    /* 0x10 */ ModMakerFlag heart;  // A heart container once it's beaten, until this is set as Link takes it
                                    // (MOD_FLAG_NONE: none)
    /* 0x14 */ ModMakerBossPhase phase[BOSS_MAKER_PHASES];
    /* 0x34 */ u32 refuse;      // What its fight refuses, MOD_CAN_* bits (the kit's fight rules' refuse: every ability
                                // line that can do one, for its fight only; never the time stop)
    /* 0x38 */ u16 warpTo;      // Where its blue warp takes Link: an ENTRANCE() (0: back where he came into the scene)
    /* 0x3A */ ModMakerTough tough; // What hurts it, what knocks it down, and its armour
} ModMakerBossRec; // size = 0x40

struct BossMaker;

typedef void (*BossMakerActionFunc)(struct BossMaker*, PlayState*);

typedef struct BossMaker {
    /* 0x000 */ Actor actor;
    /* 0x144 */ ModMakerBossRec rec;   // Its record, read and clamped at Init (its params the record's index)
    ModMakerCardRec cards[BOSS_MAKER_CARDS]; // Its phases' cards, read and clamped at Init (by phase, in order)
    u8 cardCount[BOSS_MAKER_PHASES];        // Each phase's
    u8 state;             // BOSS_MAKER_STATE_*
    u8 titleShown;        // Its title went up
    u8 musicStarted;      // Its theme is playing (ended in Destroy)
    u8 rewardsOut;        // Its heart container and blue warp are out
    u8 phaseSeen;         // The phase its cards are dealt from
    u8 turn;              // ORDER_TURN: the next card's place in its phase
    u16 phaseChanges;     // Phases begun after the first
    u8 deckCount;         // Its phase's attack lines (a shuffled deck: each card's weight in copies)
    s16 timer;            // Frames since it was spawned
    f32 size;             // Its record's scale (1: the body's own)
    BossMakerActionFunc actionFunc;
    ModBossRoom room;     // Its room: where Link is, the walk-in, its doors sealed and its clear (put back in Destroy)
    ModBossParts parts;   // Its body: what hits it
    ModBossHealth hp;     // Its health and its phases' lines
    ModMakerFight f;      // Its body and its cards (the maker's fighting kit)
    ModBossCs cs;         // Its cutscenes
    ModBossCsGate gate;   // Its defeat's cutscene waits here until Link can be held
    ModBossFight fight;   // Its fight
    ModBossArena arena;   // The room's own walls, stopped at its doorways
    ModBossDeath death;   // Its death, in its defeat's cutscene
    ModBossReward reward; // The heart container and the blue warp
    ModBossAttacks atk;   // Its deck (the kit's choosing)
    ModBossAttack lines[BOSS_MAKER_DECK_MAX]; // Its phase's cards as the kit's attack lines
} BossMaker;

#endif
