#ifndef Z_EN_MAKER_CREATURE_H
#define Z_EN_MAKER_CREATURE_H

#include "global.h"
#include "mod_boss.h"
#include "mod_enemy.h"
#include "mod_maker.h"
#include "mod_maker_fight.h"

/**
 * Mod: the Zelda maker's creature (maker/README.md, "Creatures"): an enemy drawn as any model of either game's, whose
 * health, moves and attacks are its record (ModMakerCreatureRec, a row of MOD_MAKER_TABLE_CREATURES: its params are its
 * index), its body's and its cards' (mod_maker_fight.h, shared with the maker's boss), read once at Init and clamped.
 */

#define CREATURE_CARDS 4

// What it does until it notices Link (ModMakerCreatureRec.idle)
#define CREATURE_IDLE_STAND 0
#define CREATURE_IDLE_WANDER 1 // About where it was put, within idleRange of it
#define CREATURE_IDLE_BURIED 2 // Under the ground, out of sight
#define CREATURE_IDLE_PATROL 3 // Along its beat (path), a look round at each of its points
#define CREATURE_IDLES 4

#define CREATURE_LENS (1 << 0)   // Hidden but to the Lens of Truth
#define CREATURE_HOPS (1 << 1)   // It goes along in hops
#define CREATURE_STEADY (1 << 2) // A blow doesn't stop what it's doing
#define CREATURE_BURSTS (1 << 3) // It goes up in an explosion as it dies
#define CREATURE_CATCHES (1 << 4) // A guard: it doesn't fight Link, it sees him and he's back where he came in

// Where it is in its life (EnMakerCreature.state: what the play test reads)
#define CREATURE_STATE_IDLE 0
#define CREATURE_STATE_HUNT 1
#define CREATURE_STATE_FLINCH 2
#define CREATURE_STATE_RETURN 3
#define CREATURE_STATE_DYING 4
#define CREATURE_STATE_CAUGHT 5 // A guard's: it's seen Link, and has him held

typedef struct ModMakerCreatureRec {
    /* 0x00 */ u16 body;       // Its body's record (MOD_MAKER_TABLE_BODIES)
    /* 0x02 */ s16 scale;      // Hundredths of its body's own size
    /* 0x04 */ s16 health;     // Damage it takes: the Kokiri Sword's slash is 1
    /* 0x06 */ u8 idle;        // CREATURE_IDLE_*
    /* 0x07 */ u8 move;        // How it moves after it's noticed Link (ModBossSteerMode)
    /* 0x08 */ s16 speed;      // Tenths of a unit a frame
    /* 0x0A */ s16 notice;     // How far off it notices him
    /* 0x0C */ s16 idleRange;  // How far it wanders
    /* 0x0E */ u8 pause;       // Frames between its attacks
    /* 0x0F */ u8 cardCount;
    /* 0x10 */ u16 firstCard;  // Its first card's record; the rest follow it
    /* 0x12 */ u8 touch;       // Health off Link as it bumps into him (0: none)
    /* 0x13 */ u8 flags;       // CREATURE_*
    /* 0x14 */ ModMakerTough tough; // What hurts it, what knocks it down, and its armour
    /* 0x1A */ s16 drop;       // What it leaves: the game's drop table's row (0xFFFF: nothing)
    /* 0x1C */ ModMakerFlag beaten; // Set as it dies, and while it's set it isn't there (MOD_FLAG_NONE: it's back
                                    // whenever its room is come into)
    /* 0x20 */ u16 path;       // Its beat: one of its scene's paths (CREATURE_NO_PATH: none)
    /* 0x22 */ u8 round;       // It goes round its beat, from the last point to the first (else back the way it came)
    /* 0x23 */ u8 pad[5];
} ModMakerCreatureRec; // size = 0x28

#define CREATURE_NO_PATH 0xFFFF

struct EnMakerCreature;

typedef void (*EnMakerCreatureActionFunc)(struct EnMakerCreature*, PlayState*);

typedef struct EnMakerCreature {
    Actor actor;
    ModMakerCreatureRec rec;
    ModMakerCardRec cards[CREATURE_CARDS];
    ModAttack lines[CREATURE_CARDS]; // Its cards as the kit's attack lines
    EnMakerCreatureActionFunc actionFunc;
    ModMakerFight f;       // Its body and its cards (the maker's fighting kit)
    ColliderCylinder collider;
    ModHealth hp;
    ModStatus status;      // Stunned, burning, frozen or lit
    ModHurt hurt;          // The last blow that landed on it: what killed it bends its drop
    ModHome home;          // Where it's put back if it's knocked somewhere it can't come back from
    ModAttacks attacks;
    Vec3f parts[2];        // Where the game's damage effects are drawn over it
    Vec3f roam;            // Where it's wandering to, or its beat's next point
    s16 point;             // Its beat's next point
    s16 look;              // Frames of its look round left
    s8 step;               // Which way along its beat (1, -1)
    u8 calm;               // Frames a guard has yet to notice nobody in: Link's just come back in from being caught
    s16 timer;
    s16 stateTimer;
    s16 lost;              // Frames since it last saw Link, while it hunts him
    u8 state;              // CREATURE_STATE_*
    u8 blows;              // Blows that hurt it
} EnMakerCreature;

#endif
