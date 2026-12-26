#ifndef MOD_BODY_H
#define MOD_BODY_H

#include "ultra64.h"
#include "z64player.h"
#include "mod_foreign.h"
#include "mod_wear.h"

struct PlayState;
struct Player;
struct Actor;
struct ModBossBodyRules;

/**
 * Mod: the body kit, bodies drawn on Link (another game's skeleton on Player's own draw, or a body that draws itself):
 * z_mod_body.c (docs/how-it-works.md, "Bodies on Link: the body kit").
 *
 * A body is a line of src/mod_bodies.def: another body drawn on Player's own skeleton draw while his form stays the
 * line's (PLAYER_FORM_HUMAN for the adult), so every item, mask, C button, song and blade is the form's as ever. A
 * line names its piece of another game (the skeleton, eyes and mouths, packed for MODBODY_SEGMENT), the wear line
 * whose look streams that piece's object while he's drawn as it, the form whose age row its skeleton matches and the
 * size it's drawn at, his tunic, its home scene, the wear body things are placed on while he's drawn as it, a function
 * giving its places in the piece, and its standing rules (mod_boss_rules.h: what it refuses wherever it is).
 *
 * The state is RAM only, never saved (gModBody). Two fields, kept apart:
 * - `body`, the logic: what ModBody_Is answers. ModBody_Become sets it; a new cycle (the Song of
 *   Time, a moon crash), a loaded file, a scene that isn't its home, a flashback and an absent piece end it.
 * - `shown`, the draw: what ModBody_Shown, the draw and ModBody_Age read. Become sets it with `body`; every other end
 *   leaves it until the next scene starts (onSceneStart: shown = body, before the next Player_Init), so the Song of
 *   Time's Yes doesn't turn him into the child in view.
 *
 * The rule: Link drawn as another body is a line here, made his with ModBody_Become and asked with ModBody_Is; never
 * his skeleton, his age properties, a segment of his draw (MODBODY_SEGMENT is borrowed only by the kit) or a list
 * Player picked by hand (tools/check_kit_calls.py's BODY rule). What the body holds in place of the human's lists is
 * the body-items kit's (mod_body_item.h, src/mod_body_items.def).
 *
 * A body that draws itself is a line on the same pieces: MODBODY_KIND_OWN (ModBody_DrawBegin answering NULL: the body
 * drew itself), home MODBODY_ANYWHERE, skeletonForm -1 (Player_AdjustSingleLeg leaves his legs alone), a wear body of
 * its own with no body-items rows when its hands hold nothing, its own rules, and ModBody_Become mid-scene. The three
 * hunks (Player_Init, Player_DrawImpl, Player_AdjustSingleLeg) need no change for it.
 */

// A body's id: MODBODY_LINK (his own), then each line's place in src/mod_bodies.def
typedef enum ModBodyId {
    MODBODY_LINK,
#define MOD_BODY(body, kind, piece, look, form, skeletonForm, sizeNum, sizeDen, taller, tunicR, tunicG, tunicB, home, \
                 wearBody, places, rules, actor, voice)                                                              \
    body,
#include "mod_bodies.def"
#undef MOD_BODY
    MODBODY_COUNT
} ModBodyId;

// Each line's numbers the play test reads (tools/playtest/mm.py's LAYOUT): <body>_SIZE_NUM, _SIZE_DEN and _TALLER
typedef enum ModBodyNumbers {
#define MOD_BODY(body, kind, piece, look, form, skeletonForm, sizeNum, sizeDen, taller, tunicR, tunicG, tunicB, home, \
                 wearBody, places, rules, actor, voice)                                                              \
    body##_SIZE_NUM = sizeNum, body##_SIZE_DEN = sizeDen, body##_TALLER = taller,
#include "mod_bodies.def"
#undef MOD_BODY
    MODBODY_NUMBERS_END
} ModBodyNumbers;

// A line's kind (MOD_BODY's `kind`)
#define MODBODY_KIND_LIMBS 0 // A skeleton limb for limb like its form's (21 limbs, flex 18): drawn by Player's own draw
#define MODBODY_KIND_OWN 1   // Its own draw (its line's actor): ModBody_DrawBegin answers NULL, the body drew itself
// A line's actor (MOD_BODY's `actor`) for a LIMBS body: none (Player's own draw draws it)
#define MODBODY_NO_ACTOR (-1)
// A line's home (MOD_BODY's `home`) besides a SCENE_*
#define MODBODY_ANYWHERE (-1)
// The segment a body's piece is packed for (its description's out_seg) and drawn from: the graph's master list's
// (gGfxMasterDL), borrowed only inside ModBody_DrawBegin..ModBody_DrawEnd and given back. Segment 6 stays Link's own
// object the whole time
#define MODBODY_SEGMENT 0x0E
// Frames a cutscene waits on ModBody_Drawn after ModBody_Become before going on regardless (the look streams in a
// frame or two): the play test's BODY_IN_BUDGET. Also the most draws an OWN body is drawn as nothing while its look
// streams in with its actor in (gModBody.hidden): then it ends, MODBODY_ENDED_ROOM (with no room for its actor, at once)
#define MODBODY_LOOK_WAIT 90
// The most an OWN body's drawing actor's instance takes (its struct, with the actors' heap's two block headers for it
// and its overlay): the body kit asks ModBoss_RoomForActor for its line's actor with this before it spawns it, so the
// ask agrees with ModBodyDraw_SpawnOwn's own margin test once it's in. Each OWN actor's C file asserts its struct fits
#define MODBODY_OWN_INSTANCE 0x400

// Why ModBody_Become refused (gModBody.refused); none since the last Become that was taken
#define MODBODY_REFUSED_NONE 0
#define MODBODY_REFUSED_PIECE 1     // Its piece isn't in this ROM (asked first)
#define MODBODY_REFUSED_AWAY 2      // This scene isn't its home
#define MODBODY_REFUSED_FORM 3      // Link isn't in its form
#define MODBODY_REFUSED_GIANT 4     // Link is giant (the giant module keeps his age row then)
#define MODBODY_REFUSED_FLASHBACK 5 // A flashback's remembered scene (its Link is the child he was)
#define MODBODY_REFUSED_ROOM 6      // The kit's code (En_Mod_Body_Items) found no room to be spawned

// Why the last body ended (gModBody.ended), for the play test
#define MODBODY_ENDED_NONE 0
#define MODBODY_ENDED_CYCLE 1 // A new cycle: the Song of Time, a moon crash
#define MODBODY_ENDED_FILE 2  // A file loaded
#define MODBODY_ENDED_AWAY 3  // A scene that isn't its home, or a flashback
#define MODBODY_ENDED_PIECE 4 // Its piece isn't in this ROM
#define MODBODY_ENDED_ROOM 5  // An OWN body with no room for its actor (at once) or its look (MODBODY_LOOK_WAIT draws)

// A body's places in its piece (its line's `places` function's answer, after ModForeign_Has): its skeleton's header,
// its eye and mouth textures (each index one stride on)
typedef struct ModBodyPlaces {
    u32 skel;   // The skeleton's FlexSkeletonHeader, an offset in the piece
    u32 eyes;   // The first eye texture (PLAYER_EYES_* order), an offset in the piece
    u32 mouths; // The first mouth texture (PLAYER_MOUTH_* order), an offset in the piece
    u16 eyeStride;
    u16 mouthStride;
} ModBodyPlaces;

// A body's line (MOD_BODY), read by the kit's code (src/kit/mod_body_draw.inc.c) through ModBody_Line
typedef struct ModBodyLine {
    u8 kind;          // MODBODY_KIND_*
    s8 piece;         // MOD_FOREIGN_*
    s8 look;          // MOD_WEAR_*: the look that streams its piece's object
    s8 form;          // PLAYER_FORM_* it's drawn on
    s8 skeletonForm;  // PLAYER_FORM_* whose age row and legs its skeleton matches, or -1
    u8 sizeNum;       // Its age row's lengths times sizeNum / sizeDen
    u8 sizeDen;
    u8 taller;        // Taller than the human, drawn as it
    u8 tunic[3];      // Its lists' environment colour
    s8 wearBody;      // MODWEAR_BODY_*
    s16 home;         // SCENE_* or MODBODY_ANYWHERE
    const ModBodyPlaces* (*places)(void);
    const struct ModBossBodyRules* rules;
    s16 actor;        // ACTOR_*: an OWN body's drawing actor (spawned by the kit's code), MODBODY_NO_ACTOR for a
                      // LIMBS one
    u16 voice;        // NA_SE_*: the first of its 32-line voice block in the voice bank (the age row's
                      // voiceSfxIdOffset), 0 for the form's own voice
} ModBodyLine;

// The lines (z_mod_body.c, the only file that expands MOD_BODY), by MODBODY_* past MODBODY_LINK
extern const ModBodyLine gModBodyLines[];
#define ModBody_Line(body) (&gModBodyLines[(body)-1])

typedef struct ModBodyState {
    /* 0x00 */ PlayerAgeProperties age;            // The shown body's age row: its skeleton form's at its size (the
                                                   // kit's code works it out at ModBody_Become)
    /* 0xDC */ PlayerAgeProperties* table;         // Player's own rows (sPlayerAgeProperties), kept by ModBody_Age
    /* 0xE0 */ OverrideLimbDrawFlex gameOverride;  // The override Player passed, wrapped by the kit's code's
    /* 0xE4 */ u32 savedSeg;                       // gSegments[MODBODY_SEGMENT] before ModBody_DrawBegin took it
    /* 0xE8 */ s8 body;                            // The body Link is (logic): MODBODY_*
    /* 0xE9 */ s8 shown;                           // The body Link is drawn as, until the scene ends: MODBODY_*
    /* 0xEA */ s8 drawn;                           // The body drawn at his last draw (its look in): MODBODY_*
    /* 0xEB */ u8 refused;                         // MODBODY_REFUSED_*: why the last Become was refused
    /* 0xEC */ u8 ended;                           // MODBODY_ENDED_*: why the last body ended
    /* 0xED */ u8 drawing;                         // DrawBegin took the segment for this draw (DrawEnd gives it back)
    /* 0xEE */ u8 hidden;                          // His draws in a row that drew nothing: an OWN body shown whose
                                                   // look (or actor, a frame) isn't in yet (never his own body for
                                                   // it); 0 once a draw draws him. MODBODY_LOOK_WAIT of them end the
                                                   // body (MODBODY_ENDED_ROOM)
    // An OWN body's actor (its line's `actor`), each set by its Init and cleared by its Destroy (NULL: not in): its
    // draw (DrawBegin calls it in place of Player's skeleton), its step (the body's `post` row: the animation picked
    // and stepped after Player's update) and its moves (the body's `frameInput` row, before Player's update)
    /* 0xF0 */ void (*own)(struct PlayState* play, struct Player* player);
    /* 0xF4 */ void (*step)(struct PlayState* play, struct Player* player);
    /* 0xF8 */ void (*move)(struct PlayState* play, struct Player* player);
    /* 0xFC */ f32 ownWater[4];                    // An OWN body's water depths for its age row (unk_24, _28, _2C,
                                                   // _30: enter, float, leave, surfacing; 0 keeps its form's own),
                                                   // written by its actor's Init (cleared in its Destroy) and put in
                                                   // the row by ModBody_Become (its actor is spawned first)
} ModBodyState; // size = 0x10C

extern ModBodyState gModBody;

/**
 * What an OWN body's moves and its draw say to each other (phase 8's Mario: the moves ask, the draw answers), data
 * only, so it costs no function and its actor's overlay writes it. The moves write the asks each frame from their
 * frameInput (gModBody.move) or the step, never from a Draw; the step clears them. The rule: an OWN body's animation is
 * asked here, never streamed by a moves file itself
 */
typedef struct ModBodyOwn {
    /* 0x00 */ s16 ask;      // The animation asked this frame (MOD_MARIO_ANIM_*), -1: the fallback picks
    /* 0x02 */ u8 askFlags;  // MODBODYOWN_ONCE | _RESTART
    /* 0x03 */ u8 hands;     // MODBODYOWN_HANDS_*: 0, the playing animation's own
    /* 0x04 */ s16 askSpeed; // 256: the animation's own rate
    /* 0x06 */ Vec3s lean;   // The torso's tilt (SM64's running lean), 0 at rest
    /* 0x0C */ Vec3s look;   // The head's turn
    /* 0x12 */ s8 swell;     // MODBODYOWN_SWELL_*, set once a blow (the body runs its timer)
    /* 0x13 */ u8 powers;    // The moves' power lines in use this frame, a bit each (the body's own), written by
                             // the moves each frame, ORed into ModAbility_Active
    /* 0x14 */ s16 anim;     // Answered by the step: the animation playing
    /* 0x16 */ s16 frame;    // Its frame
    /* 0x18 */ u8 done;      // A once-played animation has ended
    /* 0x19 */ u8 eyes;      // The eyes' state (open, half, closed)
    /* 0x1C */ u32 rows;     // Rows streamed (the play test's)
    /* 0x20 */ u32 drawn;    // Draws as the body (the play test's)
    /* 0x24 */ Vec3f head;   // Answered by the draw, world, as last drawn: the head
    /* 0x30 */ Vec3f fist[2]; // The fists (left, right)
    /* 0x48 */ Vec3f foot[2]; // The feet (left, right)
    /* 0x60 */ s16 pitch;     // The whole body's pitch and roll (a dive, a slide, a swim's), about his feet, and its
    /* 0x62 */ s16 roll;      // lift (world units: a handstand, a swim's bob), asked each frame by the moves, 0 on
    /* 0x64 */ f32 lift;      // land: the draw puts them on before his size
} ModBodyOwn; // size = 0x68

#define MODBODYOWN_ONCE (1 << 0)    // Played once and held on its last frame (`done` then)
#define MODBODYOWN_RESTART (1 << 1) // From its first frame again, even if it's the one playing
#define MODBODYOWN_ROOT_XZ (1 << 2) // The root's x and z moved by the animation's rows too (a hang: SM64's place is the
                                    // ledge's top, where Link stands)
#define MODBODYOWN_HANDS_FIST 1
#define MODBODYOWN_HANDS_OPEN 2
#define MODBODYOWN_SWELL_LEFT (1 << 0)
#define MODBODYOWN_SWELL_RIGHT (1 << 1)
#define MODBODYOWN_SWELL_KICK (1 << 2)
// gModBodyOwn.askSpeed's own rate (0 asks it too)
#define MODBODYOWN_SPEED_OWN 256

extern ModBodyOwn gModBodyOwn;

/**
 * Whether `body` can be Link's in this ROM: its piece is in (ModForeign_Has). MODBODY_LINK always
 */
s32 ModBody_Can(s32 body);

/**
 * Link's body from now on (MODBODY_LINK: his own again): both `body` and `shown`, his age row re-pointed at once and
 * drawn as it from the draw its look is in (a cutscene waits on ModBody_Drawn, MODBODY_LOOK_WAIT frames at most).
 * Kept through every Player_Init after (a respawn, a void-out, a game over's continue, a form changed and back) until
 * it ends. Any update time, in a cutscene, a hold or stopped time. Answers false and changes nothing, gModBody.refused
 * saying why, when: its piece isn't in (MODBODY_REFUSED_PIECE, asked first), this scene isn't its home
 * (MODBODY_REFUSED_AWAY), it's a flashback (MODBODY_REFUSED_FLASHBACK), he's giant (MODBODY_REFUSED_GIANT), or he
 * isn't in its form (MODBODY_REFUSED_FORM). MODBODY_LINK is never refused. The first three are asked here; the rest,
 * and the body made his, are the kit's code's (En_Mod_Body_Items' overlay, src/kit/mod_body_draw.inc.c), spawned
 * here when it isn't in (its Init is passive): MODBODY_REFUSED_ROOM if it can't be
 */
s32 ModBody_Become(struct PlayState* play, s32 body);

/**
 * Whether Link is `body` (the logic: what a rule or a refusal asks, whatever form he's in now)
 */
s32 ModBody_Is(s32 body);

/**
 * Whether Link was drawn as `body` at his last draw, its look in: what a cutscene waits on after ModBody_Become
 */
s32 ModBody_Drawn(s32 body);

/**
 * The body this Player is drawn as now: the shown body while it's the real Link (ACTOR_PLAYER) in the body's form,
 * MODBODY_LINK for anyone else (Kafei, a test's Player) or in another form (a Zora is drawn a Zora). Its look may still
 * be streaming (ModBody_Drawn says whether it's in)
 */
s32 ModBody_Shown(struct Player* player);
// Whether this Player is drawn as his own form's body (the human's lists, frames and vectors as the game has them)
#define ModBody_Native(player) (ModBody_Shown(player) == MODBODY_LINK)

/**
 * The wear body things are placed on (MODWEAR_BODY_*, mod_wear.h): the shown body's line's while ModBody_Shown, his
 * transformation otherwise. ModLink_Body (mod_link.h) is this
 */
s32 ModBody_WearBody(struct Player* player);

/**
 * The form whose leg lengths Player_AdjustSingleLeg reads: the shown body's line's skeletonForm (-1: none, his legs
 * left alone), his transformation otherwise
 */
s32 ModBody_SkeletonForm(struct Player* player);

/**
 * How much taller than the human he is drawn (the camera's and the ability registry's height, ModAbility_LinkHeight):
 * the shown body's line's `taller`, 0 otherwise
 */
f32 ModBody_Taller(struct Player* player);

/**
 * The standing rules of the body Link is (its line's `rules`, mod_boss_rules.h), asked by the rules registry on top of
 * a fight's or a minigame's; NULL while he's his own
 */
const struct ModBossBodyRules* ModBody_Rules(void);

/**
 * Player_Init's age row (the patch's): `table` is Player's own (kept for the kit's code). The shown body's (gModBody.age,
 * worked out by ModBody_Become) while it applies to this Player, &table[his transformation] otherwise
 */
PlayerAgeProperties* ModBody_Age(struct PlayState* play, struct Player* player, PlayerAgeProperties* table);

/**
 * Player_DrawImpl's (the patch's), around SkelAnime_DrawFlexLod: the skeleton to draw. While the real Link is drawn as
 * a body and the kit's code is in, its answer (src/kit/mod_body_draw.inc.c): with the body's look in, segment
 * MODBODY_SEGMENT taken (the RSP's and gSegments), segments 8 and 9 its eyes and mouth, the tunic's environment
 * colour, *override wrapped (the limb's own list kept, Player's override called, a list he picked for the human
 * handed to the body-items map, the tunic set again before each limb's list: a mask drawn on his head changes it), and
 * its skeleton answered. `skeleton` as it is otherwise (his own, his look streaming meanwhile). NULL: the body drew
 * itself (MODBODY_KIND_OWN, phase 8), nothing more to draw
 */
void** ModBody_DrawBegin(struct PlayState* play, struct Actor* actor, void** skeleton, s32 eyeIndex, s32 mouthIndex,
                         OverrideLimbDrawFlex* override);
// After SkelAnime_DrawFlexLod, before ModWear_DrawLink: the segment given back (gGfxMasterDL) if DrawBegin took it
void ModBody_DrawEnd(struct PlayState* play, struct Actor* actor);

// The dispatcher's (z_mod_hooks.c): the home, piece and flashback guard and `shown` caught up (onSceneStart); a new
// cycle and a loaded file end the body (`shown` kept to the scene's end)
void ModBody_OnSceneStart(struct PlayState* play);
void ModBody_OnCycleReset(void);
void ModBody_OnFileLoad(void);
// The dispatcher's (the body row's frameInput and post): an OWN body's moves before Player's update (gModBody.move)
// and its step after it (gModBody.step), each while its actor is in
void ModBody_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModBody_Post(struct PlayState* play, struct Player* player);

#endif
