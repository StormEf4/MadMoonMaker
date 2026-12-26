#ifndef Z_BOSS_MAKER_GAME_H
#define Z_BOSS_MAKER_GAME_H

#include "global.h"
#include "mod_boss.h"
#include "mod_maker.h"

/**
 * Mod: the Zelda maker's keeper of one of the game's own fights (maker/README.md, "The boss"): a boss of the game's,
 * its own actor with its own logic, cutscenes, title and music, fought in a room of a project's scene. The keeper
 * stands unseen where the boss is put and does what the game's own boss room did for it: it brings it in with what it
 * fights with (its helpers: Igos's light, Twinmold's sands), with its cutscenes and its room's lights, seals the room,
 * holds the clock, sees how its fight ends, and puts out what the project says is won (the boss kit's rewards).
 * Everything it does is its record (ModMakerGameFightRec, a row of MOD_MAKER_TABLE_FIGHTS: its params are its index),
 * written by makerkit from its list of the game's fights (maker/makerkit/fights.py).
 */

// How its fight ends (ModMakerGameFightRec.end)
#define BOSS_MAKER_GAME_END_WARP 0  // It puts out a heart container and a blue warp, as the four lairs' bosses do: the
                                    // kit's take their places
#define BOSS_MAKER_GAME_END_GONE 1  // It's gone from the room (the small bosses)
#define BOSS_MAKER_GAME_END_LEAVE 2 // It sends Link to another scene (Majora): he comes back into its room instead

// ModMakerGameFightRec.flags
#define BOSS_MAKER_GAME_THERE 1 // It's there as Link comes to the door (one that waits for him by itself); else it comes
                                // once he's well inside, or at once where the scene begins in its room
#define BOSS_MAKER_GAME_GIANT 2 // Its fight may leave Link a giant (the Giant's Mask): he's himself again before the end
#define BOSS_MAKER_GAME_POOL 4  // The scene's first water is its own pool, which it drains as it's beaten: dry from then on

// Its helpers: rows of MOD_MAKER_TABLE_HELPERS, one after another (Ganondorf's are the most: the tiles of his floor)
#define BOSS_MAKER_GAME_HELPERS 48

// When one is there (ModMakerHelperRec.when)
#define BOSS_MAKER_GAME_HELPER_FIGHT 1  // Spawned just before its boss
#define BOSS_MAKER_GAME_HELPER_BEATEN 2 // As Link comes back to its room, once it's beaten: what's its room's own by then
                                        // (the tiles again, the hard lid over King Dodongo's lava)
typedef struct ModMakerHelperRec {
    /* 0x00 */ s16 actorId;
    /* 0x02 */ s16 params;
    /* 0x04 */ Vec3s pos;
    /* 0x0A */ Vec3s rot;
    /* 0x10 */ u8 when; // BOSS_MAKER_GAME_HELPER_FIGHT, _BEATEN
} ModMakerHelperRec; // size = 0x12

// The lights of the game's scene it's fought in, at most (its scene's own list, read from its file)
#define BOSS_MAKER_GAME_LIGHTS 32

typedef struct ModMakerGameFightRec {
    /* 0x00 */ s16 actorId;       // The game's boss: ACTOR_*
    /* 0x02 */ s16 params;        // Its own
    /* 0x04 */ u8 end;            // BOSS_MAKER_GAME_END_*
    /* 0x05 */ u8 flags;          // BOSS_MAKER_GAME_THERE, _GIANT, _POOL
    /* 0x06 */ u8 intro[2];       // The game's flags for its cutscenes seen (EVENTINF_*, 0: none): a rematch goes
                                  // straight to the fight, as in the game
    /* 0x08 */ s16 scene;         // The game's scene it's fought in: its rules (what the Giant's Mask, the Fierce
                                  // Deity's Mask and its pots ask) and its lights. 0: this one's
    /* 0x0A */ u8 warp;           // A blue warp out once it's beaten (to warpTo)
    /* 0x0B */ u8 helperCount;
    /* 0x0C */ u16 firstHelper;
    /* 0x0E */ u16 warpTo;        // Where its blue warp takes Link: an ENTRANCE() (0: back where he came in)
    /* 0x10 */ ModMakerFlag beaten; // As the maker's own boss's (ModMakerBossRec)
    /* 0x14 */ ModMakerFlag heart;
    /* 0x18 */ u32 refuse;
    /* 0x1C */ u32 roomLights;    // Which of its scene's lights are the project's room's own instead (a bit each)
    /* 0x20 */ Vec3s heartPos;    // Where its heart container and its blue warp are when Link comes back for them, or
    /* 0x26 */ Vec3s warpPos;     // where its fight's end doesn't put them out itself
    /* 0x2C */ s16 rotZ;       // Its turn about z as it's brought in, by which the game tells some of theirs which they
                                  // are (its three pirates)
    /* 0x2E */ u16 ocarinaLights;  // Ocarina of Time's scene's it's fought in, whose lights they are instead: a number from
                                  // 1 on (ModMakerOcarinaLights), 0: none
} ModMakerGameFightRec; // size = 0x30

// Where it is in its story (BossMakerGame.state: what the play test reads)
#define BOSS_MAKER_GAME_STATE_WAIT 0   // Its boss not in yet
#define BOSS_MAKER_GAME_STATE_THERE 1  // Its boss is in, Link isn't
#define BOSS_MAKER_GAME_STATE_FIGHT 2
#define BOSS_MAKER_GAME_STATE_WON 3    // Beaten: the end of its last cutscene waited for
#define BOSS_MAKER_GAME_STATE_REWARD 4

struct BossMakerGame;

typedef void (*BossMakerGameActionFunc)(struct BossMakerGame*, PlayState*);

typedef struct BossMakerGame {
    /* 0x000 */ Actor actor;
    /* 0x144 */ ModMakerGameFightRec rec;
    u8 state;          // BOSS_MAKER_GAME_STATE_*
    u8 begins;         // The scene began in its room: no doorway to come through
    u8 lightsIn;       // Its scene's lights are the room's
    u8 heartFound;     // Its fight put its heart container out, and
    u8 warpFound;      // its blue warp: where they were
    u8 heartOut;       // The kit's are out
    u8 warpOut;
    u8 savedMagic;     // GIANT: Link's magic, kept as it's let run out (0: it isn't)
    u8 wonNow;         // Beaten on this visit, and the room's own music not back yet
    s16 timer;         // Frames it has waited for its boss (WAIT), since it was won (WON), of silence after (REWARD)
    BossMakerGameActionFunc actionFunc;
    Vec3f heartPos;
    Vec3f warpPos;
    ModBossRoom room;     // Its room, sealed while its fight is on
    ModBossFight fight;   // Its fight, in the kit's eyes: the clock, the continue point, what it refuses
    ModBossReward reward;
    // The room's lights as they were, and its scene's
    EnvLightSettings* sceneLights;
    u8 sceneLightCount;
    u8 sceneLightMode;
    u8 sceneLight;
    u8 lightCount;
    EnvLightSettings lights[BOSS_MAKER_GAME_LIGHTS + 1]; // (The last: the room's own, blended from as it comes in)
} BossMakerGame;

#endif
