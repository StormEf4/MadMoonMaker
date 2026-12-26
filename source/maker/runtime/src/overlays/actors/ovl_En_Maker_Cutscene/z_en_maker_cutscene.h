#ifndef Z_EN_MAKER_CUTSCENE_H
#define Z_EN_MAKER_CUTSCENE_H

#include "global.h"
#include "mod_maker.h"
#include "mod_pose.h"
#include "mod_event.h" // The kit's general names for a puzzle's cutscene (ModBossCs, ModBossCsGate, ModBossFlash...)

/**
 * The Zelda maker's cutscene (maker/README.md, "Cutscenes"): a maker's film, made on the editor's timeline and played
 * here on the boss kit's director (ModBossCs: its camera, its clock held while a box it waits for is up), begun only on
 * the side gate (ModEvent_CanStartCutscene: never mid-fight) once Link can be held. Its params are its record's index in
 * MOD_MAKER_TABLE_CUTSCENES; the record names its clips, a span of MOD_MAKER_TABLE_CLIPS, each a piece of one track: a
 * camera shot, words in a box, Link or a person walking, turning or acting, the screen fading, flashing or shaking, a
 * song or a sound. Everything it does runs from its update, so a time stop holds the whole film.
 *
 * Where it comes from (its record's `plays`): put in its room by makerkit, it plays as Link comes into the room, or
 * comes in through one door of it; spawned by an event (En_Maker_Event), it plays as the event happens. Once (its
 * `seen` flag, a kept flag of makerkit's, set as it begins) or every time.
 */

struct EnMakerCutscene;

typedef void (*EnMakerCutsceneActionFunc)(struct EnMakerCutscene*, PlayState*);

// What makes it play (its record's `plays`)
#define EN_MAKER_CUTSCENE_PLAYS_EVENT 0 // An event spawns it as it happens
#define EN_MAKER_CUTSCENE_PLAYS_ENTER 1 // Link comes into its room (put in the room's list)
#define EN_MAKER_CUTSCENE_PLAYS_DOOR 2  // Link comes into its room through the door at `door` (within `doorRadius`)

// Its record's `flags`
#define EN_MAKER_CUTSCENE_ONCE (1 << 0) // Only ever once: `seen` set as it begins, and it never plays with it set
#define EN_MAKER_CUTSCENE_SKIP (1 << 1) // Start skips it, a second in
#define EN_MAKER_CUTSCENE_HIDE_HUD (1 << 2) // (the kit's director always hides it: kept for a later runtime)

// A clip's track (`kind`)
#define EN_MAKER_CUTSCENE_CAMERA 0 // A shot
#define EN_MAKER_CUTSCENE_WORDS 1  // A box of words
#define EN_MAKER_CUTSCENE_ACTOR 2  // Link (`who` EN_MAKER_CUTSCENE_LINK) or a person (`who` its record) moving
#define EN_MAKER_CUTSCENE_SCREEN 3 // A fade, a flash, a shake or a quake
#define EN_MAKER_CUTSCENE_SOUND 4  // A song or a sound

// `who`: a person's record (0 on), or these
#define EN_MAKER_CUTSCENE_LINK (-1)
#define EN_MAKER_CUTSCENE_NOBODY (-2)

// A camera clip's shot (`op`): its eye and where it looks, held from its start to the next shot
#define EN_MAKER_CUTSCENE_SHOT_STILL 0  // Eye `a`, looking at `b`
#define EN_MAKER_CUTSCENE_SHOT_MOVE 1   // From eye `a` at `b` to eye `c` at `d`, over the clip, eased (`ease`)
#define EN_MAKER_CUTSCENE_SHOT_ORBIT 2  // Round `b`: `a.x` out, `a.y` up, from the side `value` (an angle) turning
                                        // `c.x` degrees over the clip
#define EN_MAKER_CUTSCENE_SHOT_FOLLOW 3 // Behind `who`: `a.x` back, `a.y` up, `a.z` to its left, looking `b.y` over it
#define EN_MAKER_CUTSCENE_SHOT_FACE 4   // A close look at `who`'s face: from `a.x` in front of it, `a.y` up from its
                                        // eyes, looking at its eyes
#define EN_MAKER_CUTSCENE_SHOT_TWO 5    // `who` and `value` (a who) both in frame, side on, `a.y` up
// Its `ease` (a MOVE's)
#define EN_MAKER_CUTSCENE_EASE_LINEAR 0
#define EN_MAKER_CUTSCENE_EASE_SMOOTH 1 // Gentle at both ends
#define EN_MAKER_CUTSCENE_EASE_OUT 2    // Fast, then gentle
#define EN_MAKER_CUTSCENE_EASE_IN 3     // Gentle, then fast
// A camera clip's `flag`: it glides into its shot from where the last one left off (else a cut)
#define EN_MAKER_CUTSCENE_GLIDE (1 << 0)
// A camera clip's `extra`: its field of view in degrees (0: the usual)

// A words clip: message `value` (a project message's id), said by `who` (its box placed by them) or by nobody (placed
// by its header). With `flag` EN_MAKER_CUTSCENE_WAIT the film waits for the player to close it (the clock holds);
// without, it closes by itself at the clip's end (makerkit writes it with a fade) and the film goes on under it
#define EN_MAKER_CUTSCENE_WAIT (1 << 0)

// An actor clip's `op`: what `who` does
#define EN_MAKER_CUTSCENE_DO_WALK 0  // Walks from where it is to `a` over the clip (`flag` EN_MAKER_CUTSCENE_RUN: runs)
#define EN_MAKER_CUTSCENE_DO_TURN 1  // Turns to face the angle `value`
#define EN_MAKER_CUTSCENE_DO_FACE 2  // Turns to face `value` (a who), or the spot `a` (`flag` EN_MAKER_CUTSCENE_SPOT)
#define EN_MAKER_CUTSCENE_DO_PLACE 3 // Is put at `a`, facing the angle `value`, at once (behind a fade)
#define EN_MAKER_CUTSCENE_DO_ACT 4   // Plays an animation of the game's (the animation library's: Link's in gameplay_keep,
                                     // a person's in its look's object): its segmented address `a.x` (high) and `a.y`
                                     // (low), from frame `a.z` to `b.x` (below 0: its last) at `b.y` hundredths of its
                                     // speed (0: `a.z` held, a pose), blended in over `b.z` frames; held on its last
                                     // frame, or looped (`flag` EN_MAKER_CUTSCENE_LOOP). It stays until another act or
                                     // a walk (a person's walk is its look's own)
#define EN_MAKER_CUTSCENE_DO_POSE 5  // A pose laid over whatever it plays (the pose layer, mod_pose.h): keys `value` on
                                     // of the cutscene's (MOD_MAKER_TABLE_POSE_KEYS, from its record's firstKey), `a.x`
                                     // of them, each a frame into the clip and its bends, eased between; off at the
                                     // clip's end, or kept to the film's (`flag` EN_MAKER_CUTSCENE_HOLD). With `flag`
                                     // EN_MAKER_CUTSCENE_MOVES its keys move and turn them too, from where they stood
                                     // and faced as it began: they stay where its last key puts them
#define EN_MAKER_CUTSCENE_DO_PUPPET 6 // A stop motion film's puppet: over the clip it stands on its idle's first frame, a
                                     // doll (MODPOSE_STRAIGHT), and each of its keys (as a pose's) puts it at the key's
                                     // `pos`, facing its `yaw`, in its pose, till the next (EN_MAKER_CUTSCENE_EASE_STEP)
#define EN_MAKER_CUTSCENE_RUN (1 << 0)
#define EN_MAKER_CUTSCENE_SPOT (1 << 1)
#define EN_MAKER_CUTSCENE_LOOP (1 << 2)
#define EN_MAKER_CUTSCENE_HOLD (1 << 3)
#define EN_MAKER_CUTSCENE_MOVES (1 << 4)
// An act's address's segment: Link's (gameplay_keep), a person's (its look's object)
#define EN_MAKER_CUTSCENE_LINK_ANIMS 0x04
#define EN_MAKER_CUTSCENE_PERSON_ANIMS 0x06
// A pose key's `ease` into it from the key before (EN_MAKER_CUTSCENE_EASE_*, or this: held until it, then at once)
#define EN_MAKER_CUTSCENE_EASE_STEP 4

// A screen clip's `op`, its colour `rgb`
#define EN_MAKER_CUTSCENE_FADE_OUT 0 // To the colour over the clip, and kept covered until a FADE_IN
#define EN_MAKER_CUTSCENE_FADE_IN 1  // From the colour over the clip
#define EN_MAKER_CUTSCENE_FLASH 2    // The colour at once, fading away over the clip
#define EN_MAKER_CUTSCENE_SHAKE 3    // The camera shaken `value` units, dying away over the clip
#define EN_MAKER_CUTSCENE_QUAKE 4    // The ground quaking `value` high for the clip

// A sound clip's `op`
#define EN_MAKER_CUTSCENE_MUSIC 0   // Song `value` (an NA_BGM_ one), faded in over the clip (a cue: left to the scene)
#define EN_MAKER_CUTSCENE_SILENCE 1 // The music faded out over the clip
#define EN_MAKER_CUTSCENE_SFX 2     // Sound `value` (an NA_SE_ one), from no one

// Where it is (`state`, read by the play test)
#define EN_MAKER_CUTSCENE_STATE_WAIT 0  // Not begun: waiting for the side gate and Link
#define EN_MAKER_CUTSCENE_STATE_PLAY 1  // Playing
#define EN_MAKER_CUTSCENE_STATE_DONE 2  // Played (or not to play: seen, or Link didn't come through its door)

// Clips a cutscene has at most (makerkit refuses more): room for its own is taken as it comes (`block`)
#define EN_MAKER_CUTSCENE_CLIPS 200
#define EN_MAKER_CUTSCENE_FRAMES_MAX 6000 // Its length at most: five minutes
#define EN_MAKER_CUTSCENE_PEOPLE MOD_MAKER_CAST // People it moves at most
// Pose keys a cutscene has at most (makerkit refuses more): read from the pool as it plays, two at a time for each one
// posed, so a long stop motion film costs no memory
#define EN_MAKER_CUTSCENE_KEYS 12000

// Its record, a row of MOD_MAKER_TABLE_CUTSCENES (written by makerkit's cutscenes part)
typedef struct ModMakerCutsceneRec {
    /* 0x00 */ u16 firstClip;  // Its clips: records firstClip on of MOD_MAKER_TABLE_CLIPS
    /* 0x02 */ u16 clipCount;
    /* 0x04 */ u16 frames;     // Its length (its last frame)
    /* 0x06 */ u8 plays;       // EN_MAKER_CUTSCENE_PLAYS_*
    /* 0x07 */ u8 flags;       // EN_MAKER_CUTSCENE_ONCE, _SKIP
    /* 0x08 */ ModMakerFlag seen; // A once cutscene's flag: set as it begins
    /* 0x0C */ Vec3s door;     // PLAYS_DOOR's door
    /* 0x12 */ u16 doorRadius;
    /* 0x14 */ u16 firstKey;   // Its pose clips' keys: records firstKey on of MOD_MAKER_TABLE_POSE_KEYS
    /* 0x16 */ u16 keyCount;
    /* 0x18 */ u8 reserved[0x8];
} ModMakerCutsceneRec; // size = 0x20

// A clip, a row of MOD_MAKER_TABLE_CLIPS: a piece of one track, from frame `start` for `frames`
typedef struct ModMakerClipRec {
    /* 0x00 */ s16 start;
    /* 0x02 */ s16 frames;
    /* 0x04 */ u8 kind;   // EN_MAKER_CUTSCENE_CAMERA...
    /* 0x05 */ u8 op;     // Its track's: a shot, a do, a screen's, a sound's
    /* 0x06 */ u8 ease;   // EN_MAKER_CUTSCENE_EASE_*
    /* 0x07 */ u8 flag;
    /* 0x08 */ s16 who;   // A person's record, EN_MAKER_CUTSCENE_LINK or _NOBODY
    /* 0x0A */ u16 value; // A message, an angle, a who, an act, a strength, a song, a sound
    /* 0x0C */ Vec3s a;
    /* 0x12 */ Vec3s b;
    /* 0x18 */ Vec3s c;
    /* 0x1E */ Vec3s d;
    /* 0x24 */ u8 rgb[3];
    /* 0x27 */ u8 extra;  // A camera clip's field of view (0: the usual)
} ModMakerClipRec; // size = 0x28

// A pose key, a row of MOD_MAKER_TABLE_POSE_KEYS: a pose clip's bends `frame` frames into it (the pose layer's,
// mod_pose.h: each joint's x, y and z about the character's own axes), eased into from the key before (`ease`); a
// puppet clip's too, with where it stands and the way it faces
typedef struct ModMakerPoseKeyRec {
    /* 0x00 */ s16 frame;
    /* 0x02 */ u8 ease;  // EN_MAKER_CUTSCENE_EASE_*, _STEP
    /* 0x03 */ u8 pad;
    /* 0x04 */ ModPose pose;
    /* 0x62 */ Vec3s pos; // A puppet's: where its feet are (its pose's `lift` is over it). A moving pose's: how far from
                          // where they stood, x to their left, z forward (y 0: the pose's `lift`)
    /* 0x68 */ s16 yaw;   // A puppet's: the way it faces. A moving pose's: how far they've spun to their left, in
                          // degrees (720: twice round)
    /* 0x6A */ s16 flip;  // How far the body's turned head over heels, forward, in degrees, about its hips
} ModMakerPoseKeyRec; // size = 0x6C

// The keys one posed (Link, a cast row) is between, read as the film reaches them
typedef struct EnMakerCutsceneKeys {
    /* 0x00 */ s16 clip; // The clip they're of (its place in `clips`), or -1
    /* 0x02 */ s16 key;  // `from`'s place among its keys
    /* 0x04 */ ModMakerPoseKeyRec from;
    /* 0x70 */ ModMakerPoseKeyRec to; // The key after it (`from` again at its last)
} EnMakerCutsceneKeys; // size = 0xDC

typedef struct EnMakerCutscene {
    /* 0x000 */ Actor actor;
    /* 0x144 */ ModMakerCutsceneRec rec; // Its record, read at Init (its params the record's index), clamped
    /* 0x164 */ s32 times;    // Times it has begun this visit (read by the play test)
    /* 0x168 */ s16 frame;    // Its clock: frames into the film (read by the play test)
    /* 0x16A */ u8 state;     // EN_MAKER_CUTSCENE_STATE_*
    /* 0x16B */ u8 settled;   // Frames in a row it could have begun (the side gate)
    /* 0x16C */ u8 checked;   // A door cutscene has looked where Link came in
    /* 0x16D */ u8 skipped;   // It was skipped (read by the play test)
    /* 0x16E */ s16 clipCount;
    /* 0x170 */ EnMakerCutsceneActionFunc actionFunc;
    /* 0x174 */ s16 cover;    // The screen's cover left by a FADE_OUT (0: none), and its colour
    /* 0x176 */ u8 coverRgb[3];
    /* 0x179 */ u8 linkActed; // Link has played an act since his last walk (its animation stays)
    s16 fov;                   // The field of view asked for, in degrees (0: the usual)
    ModBossCs cs;              // Its director (ended in Destroy whether or not one began)
    ModBossCsGate gate;        // It waits here until Link can be held
    ModBossFlash flash;        // Its fades and flashes
    void* block;               // The room its clips have, of the actors' memory (given back in Destroy), as three lists:
    Vec3f* from;               // Where each actor clip's who stood as it began
    ModMakerClipRec* clips;    // Its clips, `clipCount` of them
    s16* fromYaw;              // ...and the way each actor clip's who faced as it began
    s16 posing[1 + MOD_MAKER_CAST];              // The pose or puppet clip on each now (Link's, then each cast row's), or -1
    EnMakerCutsceneKeys keys[1 + MOD_MAKER_CAST]; // ...the keys it's between
    ModPose poses[1 + MOD_MAKER_CAST];           // ...and this frame's poses
} EnMakerCutscene;

#endif
