#ifndef MOD_BOSS_H
#define MOD_BOSS_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_boss_names.h" // A boss's names for the general pieces
#include "z64collision_check.h"

struct Actor;
struct Player;
struct PlayState;

/**
 * Mod: the boss kit, what the mod's bosses have in common. See z_mod_boss.c.
 *
 * - ModBossFight: the fight itself, one at a time, owned by its boss, holding the clock, the songs, the room and the
 *   continue point while it's on, and asked with ModBoss_FightOn.
 * - The kit's projectiles, their types here and their functions overlay kits (src/kit/mod_boss_<name>.inc.c, included
 *   by each overlay that fires them): ModBossShots, bullets, pellets and the like, flying as streaks, stopped by Link's
 *   shield and by walls (mod_boss_shots.inc.c); ModBossOrbs, balls of dark energy that home in on Link
 *   (mod_boss_orbs.inc.c); ModBossBlasts, ki blasts (mod_boss_blasts.inc.c); ModBossBeam, a great beam of energy
 *   (mod_boss_beam.inc.c); ModBossBolts, lightning, marked on the ground a moment before it strikes there
 *   (mod_boss_bolts.inc.c).
 * - Hurting Link without a collider, checking his shield, and placing things around an actor.
 * - The fight's rules (mod_boss_rules.h): what Link may use in it (every item and power, the mod's and the game's),
 *   the fight's own actors kept from his powers, cutscenes mid-fight, whom to aim at, Link leaving.
 * - The camera (mod_boss_cam.h): ModBossCam, a cutscene camera that eases from shot to shot, stays out of the ground
 *   and keeps the walls from coming between it and what it looks at, and holds Link still (at the wheel of the truck
 *   too); the kit's quake.
 * - Presentation (mod_boss_show.h): title cards, the health bar along the bottom of the screen, the music.
 * - Link (mod_boss_link.h): cutscene gates, hits, his body and guard, grabs.
 * - Terrain (mod_boss_terrain.h): the ground, the arena's wall, the sky.
 * - Combat (mod_boss_combat.h): what hit a boss and what it does (its damage table, health, phases, stuns), a body of
 *   many parts, its blows as colliders, choosing and timing attacks, warnings, lobs, hazards, hit-stop, its death.
 * - Spawning (mod_boss_spawn.h): actors kept, found and spawned safely, how Link came in, what a frozen boss can't see,
 *   when and where (ModBossCond), the encounters, triggers, and each boss's saved stage and flags (ModBossSave).
 * - Rooms (mod_boss_room.h): the fight's room and its doorways, sealed and let go, its clear held and given the game's
 *   way, minions and the game's objects brought into it, and the rewards (heart container, blue warp, chest, drops).
 *
 * A time stop wins against all of it: see ModBoss_TimeStopped.
 *
 * It's in the code segment so every boss overlay can use it (overlays can't call each other).
 */

// A time stop (a time stop) wins against every boss. It freezes actors by holding their freeze timer, so a
// boss stays frozen as long as everything it does (attacks, projectiles, arena, timers) runs from its own update.
// Anything a boss runs from elsewhere checks this and holds still.
s32 ModBoss_TimeStopped(void);

// The fight's rules (z_mod_boss_rules.c): what Link may use in it, its own actors, cutscenes mid-fight, whom a boss
// aims at. Here, before the fight's struct, which carries its rules
#include "mod_boss_rules.h"

// ---------------------------------------------------------------------------------------------------------------------
// The fight: one at a time, owned by its boss

// What a fight holds while it's on (ModBossFight_Begin's flags)
#define MODBOSSFIGHT_HOLD_CLOCK (1 << 0)    // The clock stops: no nightfall, dawn reload or moon crash mid-fight
#define MODBOSSFIGHT_NO_SONGS (1 << 1)      // The Song of Time, Double Time, Inverted Time and Soaring get the game's
                                            // own "you can't use that here"
#define MODBOSSFIGHT_HOLD_ROOM (1 << 2)     // The room's clear-the-enemies doors and chests stay shut until it's won
                                            // (ModBoss_HoldRoomClear: a room fight with doorways to seal uses
                                            // ModBossRoom, whose clear waits for the cutscene to end)
#define MODBOSSFIGHT_CONTINUE_HERE (1 << 3) // After a game over Link starts again at the fight's continuePos, not at
                                            // the scene's entrance, and is asked which he wants (the continue choice)
#define MODBOSSFIGHT_IN_SKIN (1 << 4)       // Fought in a body of Link's own (a colossus he's become): the body held from
                                            // the frame the fight's rules begin to its end (the rules' refusal of its
                                            // mask, or the kit's ejects, never turn him back)

// What ModBossFight_Update says
typedef enum ModBossFightStatus {
    /* 0 */ MODBOSSFIGHT_NOT_MINE,  // This boss's fight isn't on (never begun, ended, or another boss's)
    /* 1 */ MODBOSSFIGHT_ON,
    /* 2 */ MODBOSSFIGHT_LINK_LEFT, // On, but Link's out of the room it began in, or further off than the leash
    /* 3 */ MODBOSSFIGHT_SEALED     // Sealed away (ModBossFight_Seal): every frame
                                    // until it ends its fight. The boss is defeated as its own defeat would leave it,
                                    // without its body's death show: its story's end, its rewards, the win fanfare,
                                    // ModBossFight_End(won), and it goes (drawn as nothing meanwhile: the seal's). Every
                                    // boss handles it wherever it asks ModBossFight_Update (tools/check_seals.py)
} ModBossFightStatus;

// A boss's fight, in its struct like its ModBossCam: what it asks for (set before ModBossFight_Begin). The kit keeps
// what the fight changed and has to give back, so it's put back even if the boss is gone
typedef struct ModBossFight {
    Vec3f continuePos; // MODBOSSFIGHT_CONTINUE_HERE: where Link starts again (on dry land, or it isn't used)
    s16 continueYaw;
    u8 heldBack;       // Set by ModBossFight_Update the frames it put the boss back in the playable area: a boss that
                       // keeps its own copy of where it is (a flyer's) takes world.pos again
    s16 roam;          // Frames the boss may go out of the playable area (a scripted move outside a cutscene: the
                       // boss sets it, the kit counts it down). A cutscene's frames are scripted already
    f32 reach;         // How far past its arena's wall the boss may go (0: MODBOSS_REACH): a flyer round its ring more
    f32 leash;         // Link further than this from the boss has left the fight (0: no leash)
    ModBossRules rules; // What Link may use in it, where it isn't the kit's default (ModBossRules_Set): read when it
                        // begins
} ModBossFight;

// The fight begins, owned by `boss`, holding what `flags` ask for. False, changing nothing, while another boss's fight
// is on: the boss waits. Called again by the owner it's still true, and only adds flags it didn't have, except
// CONTINUE_HERE: that moves the continue point to continuePos as it is now (a fight whose ground moves between phases)
s32 ModBossFight_Begin(ModBossFight* fight, struct PlayState* play, struct Actor* boss, s32 flags);
// Every frame from the boss's own update while its fight is on: it holds the clock again (the game's actors can start
// it), keeps the boss in the playable area (below), and says whether Link's still in the fight. A boss whose Link has left ends the fight (lost) and goes back to
// waiting. HOLD_ROOM holds from Begin to End with nothing each frame (one enemy more is counted: nothing dying can set
// the clear), but a room cleared earlier in the cycle opens its doors when it loads
s32 ModBossFight_Update(ModBossFight* fight, struct PlayState* play, struct Actor* boss);
// The playable area: no boss ever leaves it in its fight unless a script moves it (a cutscene, the kit's or the game's,
// or the frames it sets in `roam`). Each frame ModBossFight_Update puts the boss back where it last was inside (its
// speed gone, `heldBack` set) when it has no floor under it (off the world's edge, over Clock Town's hole in Termina
// Field, deep under the ground), when it's further past its arena's wall than its `reach` (the arena its boss updates,
// ModBossArena_Update), or when it went through a wall or a ceiling of the scene's own since then (between where it
// was and where it is). Arenas are fitted where they're placed (mod_boss_terrain.h)
#define MODBOSS_REACH 100.0f
// The arena `boss` updates, while it's up: the kit's own (ModBossArena_Update)
void ModBossFight_NoteArena(struct Actor* boss, struct ModBossArena* arena);
// Whether Link may be put at `pos` (a dash, a blink: src/kit/mod_link_dash.inc.c): no fight on, or inside its arena
// as far as ModBossArena_Update keeps him (ModBoss_PlayerMargin)
s32 ModBoss_PlayerMayStand(struct PlayState* play, Vec3f* pos);
// How many times a boss has been put back in the playable area since the game started: the play test's to read
extern u32 gModBossHeldBack;
// The fight's over: won, Link beaten, the boss giving up, and always from Destroy. Only the owner's call does
// anything; what Begin changed is put back (only what it changed). Safe in Destroy, while the scene is being taken
// down and in stopped time. A won HOLD_ROOM fight opens the room's doors (at once: end the theme first)
void ModBossFight_End(ModBossFight* fight, struct PlayState* play, struct Actor* boss, s32 won);

// The continue choice. After a game over in a CONTINUE_HERE fight, Link starts again at the fight's continuePos, and
// once he's on his feet with nothing else going on, a box asks him (and holds him, and the enemies, until he answers)
// whether to go back into the fight or to start where he came in: where the game over would have taken him without the
// fight. That takes him there (the game over's own fade, with no damage). Never after anything but a game over, and
// not when where he came in is right where the fight starts. A boss's waiting state needs nothing for it: the box is
// text, and ModBoss_CanStartCutscene waits while there's text and while Link is held.
#define MOD_BOSS_TEXT_CONTINUE 0x3E44 // Back into the fight, or where he came in
// Link chose to go back into the fight of the boss `actorId` (ACTOR_*): true once (the call takes it). A boss that's in
// the scene by itself (the first boss, by his stage) needs nothing: its waiting state starts the fight again. One
// that's summoned (the second boss) is brought back by what summons it, on this
s32 ModBossFight_TakeRematch(s16 actorId);
// The fight that's on sealed (a seal's cutscene, once its boss is sealed away): its
// boss's ModBossFight_Update says MODBOSSFIGHT_SEALED from now until the fight ends. Nothing with no fight on
void ModBossFight_Seal(void);
// The boss whose fight is on, while it's in the scene (the same actor in its list, still its id), else NULL: for what
// acts on the fight's boss from outside it (the seal)
struct Actor* ModBossFight_Boss(struct PlayState* play);

// A boss's blow landed on Link (ModStrike's hit, the kit's pieces' own strikes), or his guard took one
// (ModBoss_ShovePlayer, _Strike guarded), since the last call: true once (the call takes it).
// For a boss's reactions (a gloat, annoyance): it asks every frame from its update, and once as its fight starts to
// forget what came before. Any boss's blows count; a new scene forgets them
s32 ModBoss_TakeLanded(void);
s32 ModBoss_TakeBlocked(void);
// The kit's own (z_mod_boss_link.c's strikes)
void ModBoss_NoteLanded(void);

// Whether any boss's fight is on (one begun with ModBossFight_Begin and not ended). Anything that mustn't happen
// mid-fight asks this
s32 ModBoss_FightOn(void);
// Whether a fight is on that isn't the boss `actorId`'s (ACTOR_*): for a boss, or its summoner, waiting on any fight
// but its own
s32 ModBoss_FightOnBesides(s16 actorId);
// Whether `actor` is the boss whose fight is on
s32 ModBoss_IsFightBoss(struct Actor* actor);

// ---------------------------------------------------------------------------------------------------------------------
// Shots: bullets and pellets

#define MOD_BOSS_SHOTS_MAX 32

typedef struct ModBossShot {
    Vec3f pos;
    Vec3f velocity;
    s16 yaw;
    s16 pitch;
    s16 timer;     // Frames left in the air, 0 when it's gone
    u8 damage;     // 0x10 a heart
    u8 knockback;
} ModBossShot;

typedef struct ModBossShots {
    ModBossShot shot[MOD_BOSS_SHOTS_MAX];
    u8 impactSfx;  // A sound for the next shot to hit the ground or a wall (one per frame is plenty)
    u8 blockSfx;   // The same for the next off Link's shield, and its one shove
} ModBossShots;

// Its functions (Fire, Update, Draw, Clear) are the overlay kit src/kit/mod_boss_shots.inc.c's: a boss that fires them
// includes it after mod_boss.h

// Link's side's shots (a gun of his: the flyer's), the Link shots kit's (kit/mod_link_shots.inc.c, an overlay
// kit, which includes the shots kit: ModLinkShots_Init, _Destroy, _Fire, _Update, _Draw): ModBossShots' flight and
// streaks, each of the first 8 in the air an AT sphere of the player's (the damage bits it's given) that strikes
// enemies, bosses and things, stopped by what it strikes and by walls (ModBoss_LineBlocked), never by Link
#define MOD_LINK_SHOTS_SPHERES 8

typedef struct ModLinkShots {
    ModBossShots shots;
    ColliderJntSph col;
    ColliderJntSphElement elems[MOD_LINK_SHOTS_SPHERES];
    s8 on[MOD_LINK_SHOTS_SPHERES]; // The shot each sphere was put up on last (-1: none)
    u32 frame;                      // When they were last put up (play->gameplayFrames): a later hit is stale
    u8 damage;
} ModLinkShots;

// ---------------------------------------------------------------------------------------------------------------------
// Orbs: balls of dark energy, homing in on Link

#define MOD_BOSS_ORBS_MAX 10

typedef struct ModBossOrb {
    Vec3f pos;
    Vec3f velocity;
    s16 timer; // Frames left, 0 when it's gone
    u8 damage;
} ModBossOrb;

typedef struct ModBossOrbs {
    ModBossOrb orb[MOD_BOSS_ORBS_MAX];
    s16 frame; // Their flicker (frozen with the boss in time stop)
} ModBossOrbs;

// Its functions (Fire, Hold, Launch, Update, Draw, Clear) are the overlay kit src/kit/mod_boss_orbs.inc.c's: a boss that
// fires them includes it after mod_boss.h

// ---------------------------------------------------------------------------------------------------------------------
// Bolts: lightning, called down on a spot

#define MOD_BOSS_BOLTS_MAX 10

typedef struct ModBossBolt {
    Vec3f pos;     // On the ground
    s16 warn;      // Frames before it strikes: the spot crackles meanwhile
    s16 strike;    // Frames of the bolt itself
    u8 damage;
} ModBossBolt;

typedef struct ModBossBolts {
    ModBossBolt bolt[MOD_BOSS_BOLTS_MAX];
    s16 frame;
} ModBossBolts;

// Its functions (Call, Update, Draw, Clear) are the overlay kit src/kit/mod_boss_bolts.inc.c's: an actor that calls them
// down includes it after mod_boss.h

// ---------------------------------------------------------------------------------------------------------------------
// Blasts: balls of energy fired straight (ki blasts), blowing up wherever they hit

#define MOD_BOSS_BLASTS_MAX 24

typedef struct ModBossBlast {
    Vec3f pos;
    Vec3f velocity;
    f32 radius;    // Of the explosion: Link within it is hurt
    s16 timer;     // Frames left, 0 when it's gone
    u8 damage;
} ModBossBlast;

typedef struct ModBossBlasts {
    ModBossBlast blast[MOD_BOSS_BLASTS_MAX];
    s16 frame;     // Their flicker (frozen with the boss in time stop)
} ModBossBlasts;

// Its functions (Fire, Update, Draw, Clear) are the overlay kit src/kit/mod_boss_blasts.inc.c's: a boss that fires them
// includes it after mod_boss.h

// ---------------------------------------------------------------------------------------------------------------------
// Beam: a great beam of energy, held on a line, blowing up whatever it ends on

typedef struct ModBossBeam {
    Vec3f from;    // Where it comes out (the boss's hands), and where it goes, set each frame (ModBossBeam_Aim)
    s16 yaw;
    s16 pitch;     // Positive is down
    Vec3f to;      // Where it ends: the first thing it hits, or as far as it reaches
    f32 length;    // Grows from nothing when it's fired
    f32 width;
    s16 timer;     // Frames left, 0 when it's off
    s16 frame;
    s16 sight;     // Before it fires: its sight is shown (ModBossBeam_Sight)
    u8 damage;
} ModBossBeam;

// Its functions (Fire, Aim, Stop, Sight, Update, Draw) are the overlay kit src/kit/mod_boss_beam.inc.c's: an actor that
// fires one includes it after mod_boss.h

// ---------------------------------------------------------------------------------------------------------------------
// Gas: clouds of poison that roll out, drift and linger, wearing Link's hearts down while he stands in one

#define MODBOSS_GAS_MAX 6

typedef struct ModBossGasCloud {
    Vec3f pos;      // Its middle, on the ground (it follows the ground as it drifts)
    Vec3f velocity; // Its drift, a frame (slowing by a fiftieth a frame: rolled out, it lingers)
    f32 radius;     // Its size now: grown to `size` over its first 20 frames, shrunk away over its last 30
    f32 size;
    s16 timer;      // Frames left (0: gone)
} ModBossGasCloud;

typedef struct ModBossGas {
    ModBossGasCloud cloud[MODBOSS_GAS_MAX];
    s16 sting;      // Frames until it stings again while Link's in it
    u8 every;       // Frames between stings (Init's 30)
    u8 damage;      // A sting's damage, 0x10 a heart (Init's 4: a quarter heart), with no throw (ModBoss_DamagePlayer)
    u8 prim[3];     // Its colours (Init's a sickly green over violet)
    u8 env[3];
    u8 inside;      // Link was in a cloud at its last Update (the play test reads it)
    s16 frame;
} ModBossGas;

// Its functions (Init, Puff, Clear, In, Update) are the overlay kit src/kit/mod_boss_gas.inc.c's: a boss that lets gas
// out includes it after mod_boss.h and the effects kit (kit/mod_fx.inc.c: its puffs are the effects kit's, so nothing
// of it is drawn by the boss)

// ---------------------------------------------------------------------------------------------------------------------
// Helpers

// `from` moved `dist` along `yaw`, `side` to the left of it and `height` up
void ModBoss_Offset(Vec3f* dest, Vec3f* from, s16 yaw, f32 dist, f32 side, f32 height);
// A shove that a shield takes: Player's own push (pushedYaw, pushedSpeed), as the game's bosses shove a shielded Link,
// with no hit reaction, so the shield stays up and nothing gets through (ModStrike's guarded blow is this)
void ModBoss_ShovePlayer(struct PlayState* play, s16 yaw, f32 speed);
// The sky's lightning flash, at once (a boss's bolt strikes now). A storm already on is left on
void ModBoss_FlashLightning(struct PlayState* play);
// Link (and Epona, if he's on her) put down at `pos`, facing `yaw`, from anywhere in the scene, his speed stopped and
// no fall counted: for a cutscene that takes him somewhere (behind a fade, or a flash), a put-back, a dash's step
void ModBoss_MovePlayer(struct PlayState* play, Vec3f* pos, s16 yaw);
// The scene's enemies round `centre`, swept: within `radius` of it across the ground (a negative radius: beyond
// -radius), each gone in the kit's smoke, or thrown up at `lift` a frame (lift above 0). Never a fight's own
// (MOD_ACTOR_FIGHT_KEEPS: a claim gives it), nor one that has hold of Link; a toss and a sweep beyond leave what the
// gathering can't touch (MOD_ACTOR_GATHER_IMMUNE) too. Through its three names:
void ModBoss_SweepEnemies(struct PlayState* play, Vec3f* centre, f32 radius, f32 lift);
// The enemies within `radius` of `centre` go up in smoke: a fight's ground cleared of whatever else lives there (the
// Leevers in the sand, a Chuchu in the grass) when the fight starts
#define ModBoss_ClearEnemies(play, centre, radius) ModBoss_SweepEnemies((play), (centre), (radius), 0.0f)
// The enemies beyond `radius` of `centre` go up in smoke (what's flattened out past the Giants' ring)
#define ModBoss_ClearEnemiesOutside(play, centre, radius) ModBoss_SweepEnemies((play), (centre), -(radius), 0.0f)
// The enemies within `radius` of `centre` thrown up, `lift` a frame (a great weight coming down: a colossus's stomp)
#define ModBoss_TossEnemies(play, centre, radius, lift) ModBoss_SweepEnemies((play), (centre), (radius), (lift))
// Whether a boss's cutscene can start now: no scene change or room being loaded, no cutscene (a manual one, or the
// game's camera cutscenes: a door, a chest, a switch's pan) or text going on, Link free (not playing the ocarina, not
// dying or being brought round by a fairy), not on Epona (the game can't hold Link in a cutscene while he rides: it
// crashes), time moving (a cutscene ends a time stop), and a sub-camera free for its camera (so ModBossCam_Start on the
// frame this was asked always starts). Until it can, the boss waits. Where Link is isn't asked
// (the hang-on rule of a blow that would end a phase asks this, and a jump attack lands in the air): ModBoss_ReadyLink
// and ModBossCsGate wait for him to be where a hold begins. Who may start one mid-fight: ModBoss_CanStartBossCutscene, _SideCutscene (mod_boss_rules.h)
s32 ModBoss_CanStartCutscene(struct PlayState* play);
// What Link is doing right now, as bits (ModBoss_PlayerSituation), read from Player and the mod's own state: attacks,
// grabs and cutscenes ask this instead of the numbered PLAYER_STATE flags. Bosses update after Player, so it's this
// frame's. His form isn't a bit: that's player->transformation. What the flags can't tell: whether Link is in a Deku
// flower but not all the way down, or whether a hold on him has begun (those are Player's action functions)
#define MODBOSS_LINK_AIRBORNE (1 << 0)      // Off the ground (not swimming, riding, driving, hanging, climbing, held
                                            // or on the hookshot)
#define MODBOSS_LINK_SWIMMING (1 << 1)
#define MODBOSS_LINK_DIVING (1 << 2)        // Under the water
#define MODBOSS_LINK_CLIMBING (1 << 3)      // A ladder or vines, or pulling himself up a ledge
#define MODBOSS_LINK_HANGING (1 << 4)       // From a ledge
#define MODBOSS_LINK_ON_EPONA (1 << 5)
#define MODBOSS_LINK_DRIVING (1 << 6)       // At the wheel of the truck or the flyer
#define MODBOSS_LINK_GRABBED (1 << 7)       // Held by something (a boss, a Like Like, Big Octo)
#define MODBOSS_LINK_HOOKSHOT (1 << 8)      // Flying on the hookshot
#define MODBOSS_LINK_CURLED (1 << 9)        // Goron, rolled up
#define MODBOSS_LINK_SPIKES (1 << 10)       // Goron, rolling with spikes
#define MODBOSS_LINK_IN_FLOWER (1 << 11)    // Deku, sunk all the way into a flower (not while going in or coming out)
#define MODBOSS_LINK_GLIDING (1 << 12)      // Deku, launched from a flower or gliding
#define MODBOSS_LINK_BARRIER (1 << 13)      // Zora, his barrier up (it doesn't make him untouchable)
#define MODBOSS_LINK_GUARDING (1 << 14)     // Shield, fins or crouch up, or the disguise's guard
#define MODBOSS_LINK_AIMING (1 << 15)       // In first person: the bow, the hookshot, the telescope, the picture box
#define MODBOSS_LINK_OCARINA (1 << 16)
#define MODBOSS_LINK_BUSY (1 << 17)         // Talking, getting an item, changing masks or forms, an item's own scene
#define MODBOSS_LINK_DOWN (1 << 18)         // Knocked back or down, frozen in ice, stunned
#define MODBOSS_LINK_DEAD (1 << 19)         // Dying, or being brought round by a fairy
#define MODBOSS_LINK_CUTSCENE (1 << 20)     // A cutscene has him (one of his own, or the scene's)
#define MODBOSS_LINK_TELEKINESIS (1 << 21)  // Telekinesis on (it ends by itself when a cutscene starts)
#define MODBOSS_LINK_CARRYING (1 << 22)     // A pot, a bomb or a keg over his head
#define MODBOSS_LINK_STONE_MASK (1 << 23)
#define MODBOSS_LINK_GIANT (1 << 24)        // The Giant's Mask, worn
// (1 << 25) is free
#define MODBOSS_LINK_INVINCIBLE (1 << 26)   // Invincibility frames after a hit, or the game's immunity
#define MODBOSS_LINK_TIME_STOPPED (1 << 27) // A time stop is on
#define MODBOSS_LINK_TEXT (1 << 28)         // A text box is up
#define MODBOSS_LINK_TRANSITION (1 << 29)   // A scene change is on
#define MODBOSS_LINK_JUMP_ATTACK (1 << 30)  // His sword's jump attack, its leap or its landing (it comes down over a
                                            // guard: the second boss's)
#define MODBOSS_LINK_COLOSSUS ((u32)1 << 31)   // Inside a body that takes his blows (the disguise mask's colossus: the
                                            // vehicle kit's ModVehicle_SetBody), with MODBOSS_LINK_DRIVING: his body,
                                            // its feet, chest and width, is the colossus's (ModBoss_PlayerBody, _Mark),
                                            // and every blow that reaches it is (ModStrike)
u32 ModBoss_PlayerSituation(struct PlayState* play);
// An explosion at `pos`: fire, smoke, a shockwave and the bang, and Link within `radius` struck by `damage` (0: no
// one; ModStrike, his guard towards it taking it), thrown away from it. `quake` shakes the camera (0: not at all: several in a frame need only one to)
void ModFx_Explode(struct PlayState* play, struct Actor* boss, Vec3f* pos, f32 radius, s32 damage, s16 quake);
// One flame at `pos`, facing the camera: `scale` 0.024 is an arena flame's size, the colours are like the arena's,
// and `frame` makes it flicker. Its size: the game's flame (gEffFire1DL's quad, measured from the ROM: 8000 wide,
// 16000 tall, its origin at the bottom's middle) widened 1.3, so a flame of scale s is MODBOSS_FLAME_HEIGHT x s tall
// and MODBOSS_FLAME_WIDTH x s wide (0.024: 384 tall). New code asks for a height with MODBOSS_FLAME_SCALE
#define MODBOSS_FLAME_HEIGHT 16000.0f
#define MODBOSS_FLAME_WIDTH 10400.0f // 8000 x the kit's 1.3
#define MODBOSS_FLAME_SCALE(height) ((height) / MODBOSS_FLAME_HEIGHT)
void ModFx_DrawFlame(struct PlayState* play, Vec3f* pos, f32 scale, u8* prim, u8* env, s16 frame);
// A streak from `from` to `to`, `width` units across, in `r` `g` `b` `a`, translucent (on POLY_XLU, after
// ModBoss_StreakSetup)
void ModBoss_StreakSetup(struct PlayState* play);
void ModBoss_DrawStreak(struct PlayState* play, Vec3f* from, Vec3f* to, f32 width, u8 r, u8 g, u8 b, u8 a);
// The streak itself: two crossed strips, 60 across, trailing back 900 along -Z from the origin (the shots kit draws it
// at a scale of its own)
extern Gfx gModBossStreakDL[];

// Called before a new scene's actors are spawned
void ModBoss_OnSceneStart(struct PlayState* play);
// Every frame, after Player's update: a fight whose boss is gone without ending it is ended
void ModBoss_UpdatePost(struct PlayState* play, struct Player* player);

// The kit's cutscene camera (z_mod_boss_cam.c), and its presentation: the title card, the health bar and the music
// (z_mod_boss_show.c)
#include "mod_boss_cam.h"
#include "mod_boss_show.h"

// The kit's part about Link (z_mod_boss_link.c)
#include "mod_boss_link.h"

// The kit's part about the ground, the arena and the sky (z_mod_boss_terrain.c)
#include "mod_boss_terrain.h"

// The kit's part about fighting (z_mod_boss_combat.c)
#include "mod_boss_combat.h"

// The kit's part about when and where a boss is, and what its story remembers (z_mod_boss_spawn.c)
#include "mod_boss_spawn.h"

// The kit's part about rooms, dungeons, seals and rewards (z_mod_boss_room.c)
#include "mod_boss_room.h"

#endif
