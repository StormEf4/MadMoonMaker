#ifndef MOD_BOSS_CAM_H
#define MOD_BOSS_CAM_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_boss_names.h" // A boss's names for the general pieces

struct Actor;
struct Player;
struct PlayState;

/**
 * Mod: the boss kit's cutscene camera (z_mod_boss_cam.c), and its quake. Included at the end of mod_boss.h: a boss
 * includes only that.
 *
 * A time stop wins: a boss calls all of it from its own update, so it's frozen with the boss. A cutscene ends
 * a time stop, and none starts while it's on (ModBoss_CanStartCutscene).
 */

// ---------------------------------------------------------------------------------------------------------------------
// The cutscene camera

typedef struct ModBossCam {
    s16 id;          // The sub-camera, MODBOSSCAM_ID_MAIN (a camera for play's), or SUB_CAM_ID_DONE when none is on
    s16 uid;         // That camera's uid: if its slot is cleared and reused by someone else, it isn't ours any more.
                     // A camera for play's: the game's camera setting it gives back (MODBOSSCAM_ID_MAIN)
    u8 keepInSight;  // Coming in when something solid is between it and what it looks at (on by default)
    u8 noHold;       // Link isn't held (he's not on his feet: looking through the telescope); off by default.
                     // MODBOSSCAM_PLAY: a camera for play, no cutscene at all (ModBossCam_FightShot's)
    u8 holdAfloat;   // Link's held with the game's own wait, which keeps a swimmer afloat (set by ModBossCsGate)
    u8 holdWait;     // Link's always held with the game's own wait: his waiting animation plays, as in the game's own
                     // cutscenes, where the kit's hold leaves him as he was (a run goes on in place). Off by default;
                     // set before Start (the second boss's)
    u8 haltActors;   // MODBOSSCAM_HALT: the enemies (and the game's MISC actors) stand still while it holds Link, as
                     // for the game's own bosses (set before Start; off by default)
    u8 blur;         // The game's motion blur is on for it (ModBossCam_Blur: the director's kit), off at its End
    u8 linkLoop;     // The queued animation loops (ModBossCam_PlayerActOnHold)
    u8 hideLink;     // MODBOSSCAM_HIDE: Link isn't drawn while it holds him (set before Start; off by default)
    void* linkAnim;  // Link's animation queued for the hold's first frame (NULL: none): played by Update
    f32 fov;         // Its field of view, or 0 for the camera's own
    Vec3f eye;
    Vec3f at;
    Vec3f eyeTarget;
    Vec3f atTarget;
    f32 speed;       // How fast it eases towards the targets (1: cuts straight there)
    // Its lens and timing (ModBossCam_Move, _Blend, _Zoom, _Kick, _Roll, _Shake): all off until asked for, and then
    // only ever on this camera, never the game's (a camera for play's on the game's main camera while it drives it,
    // and put plain again as it gives it back)
    Vec3f eyeFrom;   // Where a timed move started
    Vec3f atFrom;
    s16 blendTimer;
    s16 blendFrames; // A timed move's length (0: none, the speed's ease)
    u8 blendEase;    // MODBOSSCAM_EASE_*
    u8 lens;         // Whether any of the lens has been asked for (fov, kick, roll, shake)
    s16 frame;       // Its own clock, frames since it started: frozen with the boss (its orbit and its shake)
    s16 roll;        // The horizon's tilt, turning to rollTarget by rollStep a frame
    s16 rollTarget;
    s16 rollStep;
    f32 fovTarget;   // ModBossCam_Zoom: the field of view it eases to, at fovSpeed
    f32 fovSpeed;
    f32 fovKick;     // ModBossCam_Kick: degrees narrower, springing back
    f32 shake;       // ModBossCam_Shake: a handheld wobble, units, dying away by shakeDecay a frame
    f32 shakeDecay;
} ModBossCam;

#define MODBOSSCAM_IS_ON(cam) ((cam)->id != SUB_CAM_ID_DONE)
// noHold's value for a camera for play (set before Start): no cutscene begun, Link not held, no letterbox, the fight
// going on under it (the stick's way is its view's, as the game reads the active camera's). Ended before any cutscene
#define MODBOSSCAM_PLAY 2
// A camera for play's id: it drives the game's own main camera, never a sub-camera, because the game reads Link's item
// buttons only while the main camera is the one showing (Player_UpdateItems), so his C items work under it. Its
// setting is CAM_SET_FREE0 while it drives it (the game's setting that leaves its eye and at where they're put), asked
// for every frame over the room's camera data, the setting it had kept in uid and given back at End. The game's
// camera is lent back while Link takes his own view (docs/boss-kit.md, "What's in it"): the C-Up look, the
// bow, the hookshot and the Pictograph Box pressed (ModBossCam_FrameInput), and as long as he aims or looks through
// them (the game's camera in one of their modes), or it follows someone else (the Soulstring's spirit: ModCam_Follow)
#define MODBOSSCAM_ID_MAIN 0x40

// haltActors: the enemies stand still (Player's own halt, which holds ENEMY and MISC actors, never a BOSS). A boss
// that is itself an enemy or MISC actor is let go on through it while it lasts (the kit gives it the game's freeze
// exception, which a time stop still beats, and takes it back at the end: MODBOSSCAM_HALT_EXEMPT says it did)
#define MODBOSSCAM_HALT (1 << 0)
#define MODBOSSCAM_HALT_EXEMPT (1 << 1)
// hideLink: Link unseen while the cutscene holds him (a flashback, where he only remembers: docs/adding-things.md, "A
// flashback"), as the game's shopkeepers hide him (PLAYER_STATE2_20000000, which Player_Draw skips him by and Player
// never clears itself). Set at Start once the hold has begun, and cleared at its End only if it set it
// (MODBOSSCAM_HIDDEN says it did): never written by hand (tools/check_kit_calls.py). His shadow is drawn apart from
// him (Actor_Draw), so it stays: a hidden Link stands out of the shot
#define MODBOSSCAM_HIDE (1 << 0)
#define MODBOSSCAM_HIDDEN (1 << 1)

void ModBossCam_Init(ModBossCam* cam);
// Starts a cutscene from where the camera is now, holding Link where he is. On a frame of the boss's choosing (Link
// walked up to it), after ModBoss_ReadyLink; on its own time (a phase change, its defeat), when ModBossCsGate opens.
// True when it's on (already on, too); false when no sub-camera is free (the game has three), changing nothing: Link
// isn't held and the game's camera stays. Try again the next frame
s32 ModBossCam_Start(ModBossCam* cam, struct PlayState* play, struct Actor* boss);
// Whether a sub-camera is free for ModBossCam_Start (ModBoss_CanStartCutscene asks it too, so a cutscene started on the
// frame that was checked always starts)
s32 ModBossCam_Free(struct PlayState* play);
// The next shot: eases there at `speed` (0 to 1), or cuts at 1 (except during a timed move: then it only says where the
// move goes, so a move onto something still moving lands on it). Set it every frame to follow what it frames
void ModBossCam_Set(ModBossCam* cam, Vec3f* eye, Vec3f* at, f32 speed);
// Every frame while the cutscene is on
void ModBossCam_Update(ModBossCam* cam, struct PlayState* play);

// The lens and timing. A shot that eases at a speed never arrives at a known frame; these do, and give the camera a
// field of view, a tilt and a hand. All of it runs in ModBossCam_Update, from the boss's update: frozen with it
#define MODBOSSCAM_EASE_LINEAR 0
#define MODBOSSCAM_EASE_INOUT 1 // Smoothstep: a push-in or a pan that starts and ends gently
#define MODBOSSCAM_EASE_OUT 2   // Fast at first, gentle at the end: a whip pan

// Its timed moves and zoom are the cam kit's, the overlay kit src/kit/mod_boss_cam.inc.c (an actor that calls them
// includes it after mod_boss.h), compiled into the actor:
// - ModBossCam_Move(cam, eye, at, frames): the camera goes to `eye`, `at` in exactly `frames`, smoothly (0 cuts). Set
//   again while it moves (ModBossCam_Set or a rig, every frame), the place it's going to follows along, and it still
//   lands on time;
// - ModBossCam_Blend(cam, frames, ease): the same from wherever it is to the next targets set (by ModBossCam_Set or a
//   rig), with an ease of choice;
// - ModBossCam_MoveDone(cam): whether a timed move has landed (or none is on);
// - ModBossCam_Zoom(cam, fov, speed): its field of view eased to `fov` degrees at `speed` (1 cuts; 0 degrees: the
//   camera's own, MODBOSSCAM_FOV);
// - (with #define MODBOSSCAM_KEEP_OUT before the include) ModBossCam_KeepOut(cam, base, radius, height, sight): its eye kept out of a giant's body (the upright cylinder
//   `radius` round `base`, `height` tall) and, with `sight`, turned round what it looks at until the line to it misses
//   the body's core: after each Set or rig, once for each body big enough to fill the frame;
// - ModBossCam_Clear(play, at, eye): whether nothing solid stands between them, for a shot choosing its side as it
//   begins (a blocked eye is pulled in to the wall by keepInSight, and the wall fills the frame)
// - (with #define MODBOSSCAM_FIGHT as well) ModBossCam_FightShot(cam, play, &yaw, hold, hero, heroHeight, foe, focus,
//   foeRadius, foeHeight, limbs): the camera for play in a fight between giants (MODBOSSCAM_PLAY), its eye kept from
//   behind the foe's limbs (a ModBossCamLimbs: its joints this frame, its bones in pairs of their numbers, their
//   thickness; NULL: none) (docs/boss-kit.md);
// - (with #define MODBOSSCAM_TALL as well) ModBossCam_TallShot(cam, play, &yaw, foe, focus, foeRadius, foeHeight):
//   the camera for play for Link on foot against a boss far taller than him: from behind and above him, far enough
//   back that the foe's `focus` (its eye, its skull) and Link are both in frame, never through its body (the upright
//   cylinder `foeRadius` round `foe`, `foeHeight` tall) (docs/boss-kit.md)
#define MODBOSSCAM_FOV 60.0f
// A punch in: the view `deg` degrees narrower at once, springing back over a few frames (a shot, a roar, a blow)
void ModBossCam_Kick(ModBossCam* cam, f32 deg);
// The horizon tilted to `roll` (a binary angle), turning `step` a frame, at most MODBOSSCAM_ROLL_STEP_MAX (0, or more
// than that: at once). Only its own camera's: the game's is never tilted, and the tilt goes with the camera
#define MODBOSSCAM_ROLL_STEP_MAX 0x4000
void ModBossCam_Roll(ModBossCam* cam, s16 roll, s16 step);
// A handheld wobble of `amount` units, dying away by `decay` (0 to 1) a frame (0 keeps it until it's set to 0). Added
// to the view only, after the ground and the walls are kept out of it: where the cutscene ends is never shaken
void ModBossCam_Shake(ModBossCam* cam, f32 amount, f32 decay);

// Rigs: shots placed from the actors, not from fixed offsets, so the same shot works on an open field, in a small room
// and in a corridor. Each sets the camera's targets (ModBossCam_Set at `speed`): call it every frame to follow what it
// frames, after ModBossCam_Move or _Blend for a timed move onto it. In a cutscene only (a two-shot reads where the
// camera is)

// Round `centre`, `dist` out and `height` up, from the `yaw` side, turning `yawStep` a frame (its clock), looking at
// `atHeight` over it
void ModBossCam_Orbit(ModBossCam* cam, Vec3f* centre, s16 yaw, s16 yawStep, f32 dist, f32 height, f32 atHeight,
                      f32 speed);
// Both `a` and `b` in the frame, side on to the line between them (`side` 1: left of a looking at b, -1: right, 0:
// whichever side has room, nothing solid in the way), far enough back for both and `margin` at its field of view,
// `height` up, looking at the middle of them
void ModBossCam_TwoShot(ModBossCam* cam, struct PlayState* play, struct Actor* a, struct Actor* b, s32 side,
                        f32 margin, f32 height, f32 speed);
// Over `from`'s shoulder, `back` behind it, `side` to its left and `height` up, looking at `to` (the reveal: behind
// Link, the boss beyond)
void ModBossCam_OverShoulder(ModBossCam* cam, struct Actor* from, struct Actor* to, f32 back, f32 side, f32 height,
                             f32 speed);
// Riding with `target`: `dist` ahead of it (behind, negative), `side` to its left and `height` up, turning with it,
// looking at `atHeight` over it
void ModBossCam_Follow(ModBossCam* cam, struct Actor* target, f32 dist, f32 side, f32 height, f32 atHeight,
                       f32 speed);

// Link plays `anim` (ModBoss_PlayerAct: once, or looped) on the first frame this camera's hold on him has begun: a
// reaction on the cutscene's first frame, when he isn't held yet. Played by ModBossCam_Update (from the boss's update:
// frozen with it), dropped at its End if the hold never began. A later one in its place before then wins
#define ModBossCam_PlayerActOnHold(cam, anim, loop) ((cam)->linkAnim = (void*)(anim), (cam)->linkLoop = (loop))

// Back to the game's camera, from where the cutscene's left off, and Link is let go. Only this cutscene's own camera
// is cleared, so another cutscene running alongside keeps its own. Its motion blur goes off (ModBossCam_Blur)
void ModBossCam_End(ModBossCam* cam, struct PlayState* play, struct Actor* boss);

// ---------------------------------------------------------------------------------------------------------------------
// The cutscene director: one clock per phase, held while text is up

// A cutscene of a boss's: its camera, and its clock. The clock is the cutscene's own, never one of the boss's (a
// helper that reset the caller's clock repeated a first frame forever: d1cc2fd), one per phase, and it holds while a
// box the cutscene waits for is up. Its camera is updated by the boss every frame (ModBossCam_Update), held or not
typedef struct ModBossCs {
    ModBossCam cam;
    s16 timer;      // Frames into the phase: 1 on its first frame (ModBossCs_Tick)
    u8 phase;       // The boss's own phases
    u8 textWaiting; // A box the clock waits for is up (ModBossCs_Say, a TEXT or TATL cue)
    Vec3f linkPos;  // Where Link stood when it began, and the way he faced
    s16 linkYaw;
    u8 talking;     // Who says the box it waits for (MODBOSSCS_TALK_*): ModBossCs_Beat keeps time with it
    u8 ocarina;     // The ocarina's playing a song for it (a MODBOSSCUE_OCARINA): put away at its End
    s16 beatTimer;  // ModBossCs_Beat's count
    u8 beatSide;    // The side the last beat was on (0 or 1)
    u8 boxEnded;    // This box's end has had its beat
} ModBossCs;

// Who says a box the director waits for (ModBossCs_Say, the TEXT and TATL cues)
#define MODBOSSCS_TALK_NONE 0
#define MODBOSSCS_TALK_ACTOR 1 // Its talker (the boss)
#define MODBOSSCS_TALK_TATL 2  // No actor: Tatl, or a box placed by its header

#define MODBOSSCS_IS_ON(cs) MODBOSSCAM_IS_ON(&(cs)->cam)
#define MODBOSSCS_DONE (-1)

// It begins, in `phase`, if a boss's cutscene can start now (ModBoss_CanStartCutscene) and its camera starts: call it
// on the frame the boss's own test passed (ModBoss_ReadyLink, ModBossCsGate, _CanStartBossCutscene), and act on it
// only if it's true. False changes nothing: try again the next frame
s32 ModBossCs_Begin(ModBossCs* cs, struct PlayState* play, struct Actor* boss, s32 phase);
// The HUD kept down for a cutscene about to begin, asked every frame it waits under a cover of the kit's (ModBossFlash:
// a flashback's white, which the HUD is drawn over once the scene's fade-in is done). It's the game's own for a
// cutscene (Cutscene_StartManual's): its cutscene keeps it down from its first frame, and the game puts it back as it
// would after any of the kit's cutscenes. Only before a cutscene that's sure to begin
#define ModBossCs_HideHud() Interface_SetHudVisibility(HUD_VISIBILITY_NONE)
// At the top of the cutscene's function, every frame: 0 while a box it waits for is up (the clock holds; return), else
// the frame of the phase, 1 on its first
s32 ModBossCs_Tick(ModBossCs* cs, struct PlayState* play);
// The next phase, its clock from 0 (its first frame is the next Tick's 1)
void ModBossCs_Phase(ModBossCs* cs, s32 phase);
// A box the clock waits for: from `talker` (placed by it), or NULL (Tatl, or a box placed by its header). Who says it
// is kept (`talking`), for the talker to keep time with its words (ModBossCs_Beat, the director's kit)
void ModBossCs_Say(ModBossCs* cs, struct PlayState* play, u16 textId, struct Actor* talker);
// The ocarina plays `song` (OCARINA_SONG_*) back as the game plays a song back, or is put away
// (MODBOSSCUE_OCARINA_OFF): a MODBOSSCUE_OCARINA's, for a cutscene that ends it off its cues (a skip). Put away by its End
void ModBossCs_Ocarina(ModBossCs* cs, u16 song);
// Over: its camera ends and Link is let go (only its own hold), a box it waited for is closed, the ocarina put away
// (a MODBOSSCUE_OCARINA's), the motion blur off. Also from Destroy
void ModBossCs_End(ModBossCs* cs, struct PlayState* play, struct Actor* boss);

// Whether a box the caller waits for (`*waiting`, set when it started one) is still up: false once it's gone, clearing
// `*waiting`. What ModBossCs_Tick does, for a cutscene with a clock of its own
s32 ModBoss_TextHolds(struct PlayState* play, u8* waiting);

// A cutscene as data: cues on frames of a phase's clock, run by ModBossCs_Cues after each Tick. What only the boss can
// do (its poses, its own effects, a spawn) is an EVENT handed back to it (overlays can't be called from the kit)
typedef enum ModBossCueType {
    /* 0 */ MODBOSSCUE_END,   // Over: ModBossCs_Cues says MODBOSSCS_DONE
    /* 1 */ MODBOSSCUE_EVENT, // `a`, handed back to the boss (one a frame)
    /* 2 */ MODBOSSCUE_TEXT,  // Text `a` from the boss: the clock holds until it's gone
    /* 3 */ MODBOSSCUE_TATL,  // Text `a` with no actor (Tatl's, or placed by its header): the clock holds
    /* 4 */ MODBOSSCUE_SAY,   // Text `a` that closes itself (ends in FADE): the clock runs on
    /* 5 */ MODBOSSCUE_SFX,   // Sound `a` at the boss
    /* 6 */ MODBOSSCUE_QUAKE, // ModBoss_Quake, `a` high for `b` frames
    /* 7 */ MODBOSSCUE_KICK,  // ModBossCam_Kick, `a` degrees
    /* 8 */ MODBOSSCUE_SHAKE,   // ModBossCam_Shake, `a` units, dying away by `b` hundredths a frame
    /* 9 */ MODBOSSCUE_SFX_FAR, // Sound `a` at the listener (far off, from no actor: steps, a voice across the field), at
                                // `b` hundredths of its pitch (0: its own)
    /* 10 */ MODBOSSCUE_OCARINA // The ocarina plays song `a` (OCARINA_SONG_*) as the game plays a song back (its notes
                                // on screen); MODBOSSCUE_OCARINA_OFF puts it away, as the cutscene's End does
} ModBossCueType;

#define MODBOSSCUE_OCARINA_OFF 0xFFFF

typedef struct ModBossCue {
    s16 frame; // On this frame of the phase's clock
    u8 type;   // MODBOSSCUE_*
    u8 b;
    u16 a;
} ModBossCue;

// The cues of this frame of the phase (`count` of them, a table of the boss's, for the phase it's in): their text,
// sounds, quakes and lens, done. Says the EVENT's `a` (0: none this frame) or MODBOSSCS_DONE at the END
s32 ModBossCs_Cues(ModBossCs* cs, struct PlayState* play, struct Actor* boss, const ModBossCue* cues, s32 count);

// ---------------------------------------------------------------------------------------------------------------------
// Quakes

// The screen shakes `y` high for `duration` frames, with a rumble. Several asked for in one frame on the same camera
// are one quake (the biggest, as long as the longest), so the game's four quake slots aren't all taken (a vanilla
// cutscene's own among them). Not while time stands still, and those on stop when a time stop begins. Use this in a
// cutscene, not Actor_RequestQuakeAndRumble: the game's own quake shakes only the main camera, which waits while a
// cutscene's camera is the one showing
void ModBoss_Quake(struct Actor* actor, struct PlayState* play, s16 y, s16 duration);
// A sway and a ripple of an actor's own (the effects kit's ModBoss_QuakeEx and ModBoss_Distort, src/kit/mod_fx.inc.c):
// a quake of the game's of any kind, renewed while it's asked for, and the screen's distortion, ended by its actor
// (ModBoss_SwayEnd both, from Destroy too; ModBoss_DistortEnd the distortion alone). A `ModBossSway sway;` in the actor
// (zero: nothing on)
typedef struct ModBossSway {
    struct Camera* cam; // The camera its quake is on (NULL: no quake on)
    s16 quake;          // Its quake's index
    s16 distortion;     // The distortion it asked for (DISTORTION_TYPE_*; 0: none)
} ModBossSway;

// A distortion (DISTORTION_TYPE_*), or with 0 the quake `quake` (its index), of an actor's own, taken off as a time
// stop begins, as the kit's own quakes are: its asker, frozen, can't (the effects kit's, for ModBoss_QuakeEx and
// _Distort). A quake is kept at the game's own slot for it, so no other quake of the kit's pushes out one still on;
// every distortion asked for is kept, and the one of them showing taken off
void ModBossCam_Keep(s16 quake, s32 distortion);

// Called before a new scene's actors are spawned, every frame before Player reads his buttons (a camera for play lent
// back to the game for Link's own view: MODBOSSCAM_ID_MAIN), and every frame after Player's update (stops its quakes
// in a time stop, counts the distortion)
void ModBossCam_OnSceneStart(struct PlayState* play);
void ModBossCam_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModBossCam_UpdatePost(struct PlayState* play, struct Player* player);

#endif
