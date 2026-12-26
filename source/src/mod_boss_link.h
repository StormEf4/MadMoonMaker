#ifndef MOD_BOSS_LINK_H
#define MOD_BOSS_LINK_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_boss_names.h" // A boss's names for the general pieces

struct Actor;
struct Player;
struct PlayState;

/**
 * Mod: the boss kit's part about Link (z_mod_boss_link.c): getting him ready for a cutscene and freeing him from what
 * holds him, turning and animating him while a cutscene holds him, his real body and guard, hitting him without a
 * collider, and taking hold of him. Included at the end of mod_boss.h: a boss includes only that.
 *
 * What Link is doing is ModBoss_PlayerSituation's bits (mod_boss.h). Older pieces about him are still in mod_boss.h:
 * ModBoss_CanStartCutscene, ModBoss_ShovePlayer, ModBoss_MovePlayer.
 *
 * A time stop wins: everything here is called from a boss's own update, so it's frozen with the boss, and
 * what acts on Link does nothing while ModBoss_TimeStopped(). The kit's own row (ModBossLink_FrameInput) runs in
 * stopped time too: it only takes back a dismount it asked for, and lets Link go.
 */

// ---------------------------------------------------------------------------------------------------------------------
// Ready for a cutscene

// A boss's cutscene can start (ModBoss_CanStartCutscene) and Link is on his feet on the ground, where a hold on him
// begins at once: what a boss checks before starting a cutscene on a frame of its choosing (Link walking up to it).
// With `allow` MODBOSS_LINK_DRIVING, at the wheel of the truck or the flyer counts too (the camera's hold stops
// the vehicle where it is: rolling up in the truck). Never in mid-air, hanging, climbing or swimming
s32 ModBoss_ReadyLinkAllow(struct PlayState* play, u32 allow);
#define ModBoss_ReadyLink(play) ModBoss_ReadyLinkAllow((play), 0)

// What ModBoss_FreePlayer gets Link out of
#define MOD_BOSS_FREE_VEHICLE (1 << 0) // The truck or the flyer: put out beside it the next frame (the flyer
                                       // puts him down under its door at once: over deep water that's the sea bed)
#define MOD_BOSS_FREE_EPONA (1 << 1)   // Epona: he gets off by Player's own dismount, on whichever side has ground
                                       // (none: he stays on). Not seen in game yet; nothing of the game's asks for it
#define MOD_BOSS_FREE_HOOK (1 << 2)    // A hookshot pull: it ends where he is, as if he'd got there
#define MOD_BOSS_FREE_PSI (1 << 3)     // Telekinesis: off, and the cursor lets go of what it holds
// Gets Link out of what `what` asks (MOD_BOSS_FREE_*). True once none of it holds him; false while it's still ending (a
// vehicle or Epona takes frames): call it again each frame until it's true
s32 ModBoss_FreePlayer(struct PlayState* play, s32 what);
// Ends a hookshot pull where Link is; with `onlyFrom`, only one whose hook holds that actor (a boss that vanishes,
// burrows or teleports cuts the hook in it: the mod's hookshot holds bosses, and would drag him after it)
void ModBoss_EndHookshot(struct PlayState* play, struct Actor* onlyFrom);

// What Link can be doing and still not be held by a cutscene now (ModBoss_PlayerSituation's bits): in mid-air he'd fall
// first; held by something, hanging, climbing, on Epona (a crash), in a flower or rolled up, the hold never begins (his
// action doesn't take it) and the camera runs while he keeps his controls; in the water the kit's hold has no swimming
#define MODBOSS_LINK_CANT_HOLD                                                                                       \
    (MODBOSS_LINK_AIRBORNE | MODBOSS_LINK_SWIMMING | MODBOSS_LINK_DIVING | MODBOSS_LINK_CLIMBING |                  \
     MODBOSS_LINK_HANGING | MODBOSS_LINK_ON_EPONA | MODBOSS_LINK_DRIVING | MODBOSS_LINK_GRABBED |                  \
     MODBOSS_LINK_HOOKSHOT | MODBOSS_LINK_CURLED | MODBOSS_LINK_SPIKES | MODBOSS_LINK_IN_FLOWER |                  \
     MODBOSS_LINK_GLIDING | MODBOSS_LINK_OCARINA | MODBOSS_LINK_BUSY | MODBOSS_LINK_DOWN | MODBOSS_LINK_DEAD |      \
     MODBOSS_LINK_CUTSCENE | MODBOSS_LINK_TEXT | MODBOSS_LINK_TRANSITION | MODBOSS_LINK_TIME_STOPPED)

// The cutscene gate: a boss that wants a cutscene (its intro, a phase change, its defeat) asks it every frame until it
// opens, then starts its ModBossCam that same frame. It opens once ModBoss_CanStartCutscene is true and Link has been
// somewhere a hold can begin for a few frames in a row (not the frame he lands, or a knockback's last). After
// `freeAfter` frames of waiting it gets him out of what the kit can end (ModBoss_FreePlayer: the truck or the
// flyer, Epona, a hookshot pull); everything else ends on its own. A frame without a call starts it over
typedef struct ModBossCsGate {
    u32 allow;      // MODBOSS_LINK_CANT_HOLD bits Link may be in all the same: MODBOSS_LINK_SWIMMING for a sea boss
                    // (he's held with the game's own wait, which keeps a swimmer afloat), MODBOSS_LINK_DRIVING to hold
                    // him at the wheel (ModBossCam's hold does: the vehicle stops)
    s16 freeAfter;  // Frames before it frees him (-1: never)
    s16 waited;     // Frames it's waited
    u8 steady;      // Frames in a row he's been ready
    u32 frame;      // The frame it was last asked (play->gameplayFrames)
} ModBossCsGate;

void ModBossCsGate_Init(ModBossCsGate* gate, u32 allow, s16 freeAfter);
// True once the cutscene may start (then start it, this frame): `cam`'s hold is set for where he is (afloat in water).
// A boss that has hold of Link itself (ModBossGrab) lets go first: a hold never begins while he's held
s32 ModBossCsGate_Update(ModBossCsGate* gate, struct PlayState* play, struct ModBossCam* cam);

// ---------------------------------------------------------------------------------------------------------------------
// Link, held by a cutscene

// Whether a cutscene's hold on Link has begun: his hold action has started (not still landing, getting up, or in an
// action that doesn't take it), and he isn't on Epona or at the wheel
s32 ModBoss_PlayerIsHeld(struct PlayState* play);
// Link, held, plays `anim` (a PlayerAnimationHeader: gPlayerAnim_*) once and stays on its last frame, or loops it. Only
// once the kit's hold on him has begun, and not in the game's wait (in the water, or a camera's holdWait: that plays
// his animation itself): false, and nothing played, otherwise. On Epona or at the wheel his animation isn't his own,
// and one of these crashes the game
s32 ModBoss_PlayerAct(struct PlayState* play, void* anim, s32 loop);
// Link turned to face `yaw`: his shape, his movement and Player's own heading (the three a turn has to set)
void ModBoss_PlayerFace(struct PlayState* play, s16 yaw);

// An animation of Link's asked for before the hold has taken him (the frame a hold begins, Player hasn't taken it
// yet): ModBoss_PlayerActLater plays it at once if it can and keeps it otherwise, ModBoss_PlayerActWaiting (every
// frame, from the top of its actor's update) plays it once it can, ModBoss_PlayerActForget drops it (as the hold's
// let go). The link-act overlay kit's (src/kit/mod_link_act.inc.c): an actor's own hold, with no camera to queue it on
// (ModBossCam_PlayerActOnHold)
typedef struct ModLinkActWait {
    void* anim;  // The animation waiting (a PlayerAnimationHeader), or NULL
    f32 speed;
    u8 mode;     // ANIMMODE_*
} ModLinkActWait;

// ---------------------------------------------------------------------------------------------------------------------
// Link's body and guard

// Link's body as the game sees it this frame: Player's own hurt cylinder, rebuilt every frame from his feet to his head
// (his form, curled up, on Epona, the Fierce Deity's size, the Giant's Mask's 10x); inside a body that
// takes his blows (a colossus he's become, MODBOSS_LINK_COLOSSUS: the vehicle kit's ModVehicle_SetBody), its own
typedef struct ModBossBody {
    Vec3f base;  // The bottom of his body, under his middle
    Vec3f chest; // Where homing things aim, and blows land
    f32 radius;
    f32 height;
} ModBossBody;

void ModBoss_PlayerBody(struct PlayState* play, ModBossBody* body);
// Where the kit's own pieces find Link (its hazards, bolts, beams, orbs, blasts, shots and explosions): his feet and his
// chest 25 over them, as points (returns 0); inside a body that takes his blows (MODBOSS_LINK_COLOSSUS), its feet, its
// chest, and its width (returned: what each piece adds to its reach)
f32 ModBoss_PlayerMark(struct PlayState* play, Vec3f* feet, Vec3f* chest);
// Whether a ball `radius` across at `pos` touches Link's body
// s32 ModBoss_PlayerTouches(struct PlayState* play, Vec3f* pos, f32 radius) (the lobs kit's, src/kit/mod_boss_lobs.inc.c: static there)

// How Link guards against something (ModBoss_PlayerGuard)
typedef enum ModBossGuard {
    /* 0 */ MODBOSS_GUARD_NONE,
    /* 1 */ MODBOSS_GUARD_SHIELD,    // A shield, or a Zora's fins, up towards it (not the Great Fairy's Sword)
    /* 2 */ MODBOSS_GUARD_MIRROR,    // The Mirror Shield up towards it: magic stops on it too
    /* 3 */ MODBOSS_GUARD_ALL_ROUND, // A Goron or Deku crouched behind his guard: from every side
    /* 4 */ MODBOSS_GUARD_STONE      // The disguise's Stone Guard: from every side
} ModBossGuard;

// How Link is guarding against something at `from` (the Fierce Deity can't guard)
s32 ModBoss_PlayerGuard(struct PlayState* play, Vec3f* from);

// ---------------------------------------------------------------------------------------------------------------------
// Hitting Link without a collider

// How he reacts (Player's own knockbacks)
#define MOD_REACT_KNOCKDOWN 0 // Thrown back and down (the default)
#define MOD_REACT_FLINCH 1    // A stagger where he stands
#define MOD_REACT_HOP 2       // A little hop back
#define MOD_REACT_SHOCK 4     // Thrown down, sparking

// What a hit does besides
#define MOD_HIT_UNBLOCKABLE (1 << 0) // No guard stops it (the Stone Guard only once in a while: see ModStrike)
#define MOD_HIT_MAGIC (1 << 1)       // Only the Mirror Shield stops it, as the game's magic
#define MOD_HIT_BURNS (1 << 2)       // Sets him alight, the game's own burning (only in his own form, as a Goron or
                                     // the Fierce Deity, out of the water: Deku and Zora Link would die of it)
#define MOD_HIT_SEEKS (1 << 3)       // Reaches a Deku sunk in his flower (nothing of the game's does)

// What a guard that takes a hit shows besides the clang and the metal hitmark at his chest (ModBossHit's guardFx): a
// function of an overlay kit's, drawn by ModStrike at his chest. The kit's own are the guard effects' kit
// (src/kit/mod_guard_fx.inc.c, which the actor includes): MOD_GUARDFX_SPARKS, a spray of yellow sparks off it (a
// head-butt, a blade on metal); MOD_GUARDFX_FLASH, a small white blast (a claw, a burst of force). In the code
// segment it's only this pointer, so a guard's show costs every scene nothing; it's called from the striking actor's
// update (ModStrike), while its overlay is loaded
typedef void (*ModBossGuardFx)(struct PlayState* play, Vec3f* at);
#define MOD_GUARDFX_NONE NULL // The clang and the hitmark alone

// A hit, as data: a boss keeps one for each attack (`static ModBossHit sStompHit = { 0x10, ... };`)
typedef struct ModBossHit {
    u8 damage;     // 0x10 a heart
    u8 react;      // MODBOSS_REACT_*
    u8 flags;      // MODBOSS_HIT_*
    f32 knockback; // How hard he's thrown back
    f32 lift;      // And up (0: 0.6 of the knockback)
    f32 shove;     // How hard a guard is pushed back (0: as hard as the knockback)
    ModBossGuardFx guardFx; // What a guard that takes it shows: MOD_GUARDFX_NONE (the clang alone), _SPARKS,
                            // _FLASH (the guard effects' kit). Last; every hit writes it (GCC warns of one left off)
} ModBossHit;

// What ModStrike did
typedef enum ModBossStruck {
    /* 0 */ MOD_STRUCK_NOTHING, // He can't be hit now (just hit, a cutscene, dying, on the hookshot, in a flower)
    /* 1 */ MOD_STRUCK_HIT,
    /* 2 */ MOD_STRUCK_GUARDED  // His guard took it: he's pushed back, with a clang
} ModBossStruck;

// `hit` on Link from `boss`, coming from `from` (for his guard), throwing him along `yaw`. It lands the way the game
// would in his situation: guarded (a shove and a clang), thrown back, or, on Epona, at the wheel or held by something,
// as damage alone (Player takes no knockback then). The knockback turns aside from the void, from deep water for a
// Link who can't swim, and from a loading zone anywhere along its flight (ModBoss_SafeKnockbackYaw: a blow never throws
// him out of the scene, through a field's gate). One knockback a frame reaches Player: a stronger one made this frame
// stays. The Stone Guard is the disguise's: it holds his invincibility below zero every frame it's up, so an
// UNBLOCKABLE hit through it lands at most once every 20 frames, with a shove, not a throw. ModBossStruck
s32 ModStrike(struct PlayState* play, struct Actor* boss, ModBossHit* hit, Vec3f* from, s16 yaw);
// A blow of the kit's own pieces (an explosion, a shot, an orb, a ki blast, the beam, a bolt, an arena's wall) on Link:
// ModStrike with a hit made for it (`react`, `flags`, `knockback` and `shove` its ModBossHit's; no lift, no guard
// effect), so each lands as the boss kit's every blow does (his guard all round as a Goron or Deku, the Stone Guard,
// the safe knockback, nothing on the hookshot or in a flower). The kit's (z_mod_boss.c's), and its projectiles'
// overlay kits'
s32 ModBoss_StrikeWith(struct PlayState* play, struct Actor* boss, Vec3f* from, s16 yaw, s32 damage, s32 react,
                       s32 flags, f32 knockback, f32 shove);
// `damage` with no throw, by Player's own rules (the Giant's Mask, the companion's guard, the fire hearts), and the
// moment of invincibility after it. In any situation the game lets him be hurt in (held, on Epona); false when it can't
// now
s32 ModBoss_DamagePlayer(struct PlayState* play, s32 damage);
// Whether Link comes through deep water as he is: not a Goron or a Deku, and not having eaten the fire power
s32 ModBoss_LinkCanSwim(struct PlayState* play);
// `yaw` turned (a little either way, then further) so that throwing Link `*dist` along it doesn't land him over the
// void, or in deep water if he can't swim, and his whole `flight` along it (as far as the throw carries him before he's
// down, and a little past: never less than `*dist`) goes over no loading zone, which Player takes the moment he's over
// it; with no safe way, `yaw` as it was and `*dist` a quarter as far
s16 ModBoss_SafeKnockbackYaw(struct PlayState* play, s16 yaw, f32* dist, f32 flight);

// ---------------------------------------------------------------------------------------------------------------------
// Taking hold of Link

// A boss's hold on Link, in its struct, by Player's own rules for being held (a Like Like's, a ReDead's): he struggles,
// and the Zora barrier frees him
typedef struct ModBossGrab {
    u8 holding;  // He's held
    u8 hardness; // How much of his struggling it undoes each frame (0: he can't struggle free; 100 frees him)
    s16 timer;   // Frames he's been held
} ModBossGrab;

// Its functions are the grab's overlay kit's (src/kit/mod_boss_grab.inc.c, which the boss includes after mod_boss.h),
// where each is described: ModGrab_Try(grab, play, boss), _Hold(grab, play, boss, pos, yaw) every frame while
// held, _Hurt(grab, play, boss, damage), _Throw(grab, play, boss, yaw, speed, lift, damage), and _Release(grab, play,
// boss), always from Destroy too. Who holds him is the code segment's, the kit's own pieces, not a boss's to call: the
// hold noted, and `boss` letting go of him as the game's grabbers do (its row lets him go when a boss frozen with hold
// of him can't see him struggle free)
void ModBossGrab_Took(struct Actor* boss);
void ModBossGrab_LetGo(struct Player* player, struct Actor* boss);

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's row

void ModBossLink_OnSceneStart(struct PlayState* play);
// Every frame, before Player acts, in stopped time too: Link let go by a boss frozen with hold of him (he struggled
// free meanwhile), and a dismount Epona was asked for put away once he's off
void ModBossLink_FrameInput(struct PlayState* play, struct Player* player, void* input);

#endif
