#ifndef MOD_WEAR_H
#define MOD_WEAR_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_objstream.h"

struct Actor;
struct PlayState;
struct Player;

/**
 * Mod: the wear kit, things on Link's limbs (a blade in his hand, a charm, a marker on his head): z_mod_wear.c.
 *
 * Each thing he can wear is a line of src/mod_wears.def, by its id (MOD_WEAR_*): its look (an object of the mod's
 * streamed in while it's worn, gameplay_keep's, or his own object's), and where it goes on each of his bodies
 * (MODWEAR_BODY_*: a limb, a place on it, its size along each axis). Everything a line names is the code segment's or
 * an object's, so an ask is kept by its id and never by a pointer into an actor's overlay.
 *
 * The rule: what's on his limbs is asked for every frame it's worn, never drawn by hand in Player's callbacks.
 * - ModWear_On(play, MOD_WEAR_X, scale): asked from a module's `drawLink` row (the dispatcher's point inside Player's
 *   draw, before his skeleton: a row only asks there, it draws nothing), good for that draw only; or from an actor's
 *   Draw (actors draw after Player, category 2), good for Link's next draw too (an actor's grace: killed in the next
 *   update, its ask still draws once, by id). Answers MODWEAR_DRAWN (its look in and a place on his body now),
 *   MODWEAR_WAITING (streaming) or MODWEAR_NO_ROOM (a look he puts on himself, refused for room: nothing more to ask).
 * - ModWear_Start(play, MOD_WEAR_X): at the press that puts it on (in update time): its look begun at once, false
 *   when there's no room for it (a look Link puts on himself, without MODWEAR_STORY, keeps the margin), and the
 *   press is refused then (the error sound, nothing switched on). True for a wear with no object.
 * - ModWear_Keep(MOD_WEAR_X): its look kept streamed without drawing it (a blade sheathed, so it's in before the
 *   first swing).
 * - ModWear_DrawHere(play, holder, MOD_WEAR_X, scale): drawn now at the current matrix on something else (the second
 *   boss's planted katana, a blade laid on a rest), asking its look (the same buffer as Link's), as it sits in human
 *   Link's hand (its MODWEAR_BODY_HUMAN place's turn, offset and size, the current matrix his hand's), or whole without
 *   one.
 * - ModWear_Ready(MOD_WEAR_X): whether its look is in, asking nothing (an update's test); ModWear_Absent(MOD_WEAR_X):
 *   whether its look is an absent piece's, never to stream.
 * - ModWear_AuraPasses: a blade's aura drawn in two flickering passes (the katana's, the awakened Master Sword's), from
 *   a line's draw.
 * - ModWear_Worn(MOD_WEAR_X): drawn on Link at his last draw.
 *
 * Player's draw (the patch's three calls, the kit's alone) draws them after the whole skeleton, so a look's material
 * never touches his own: ModWear_Fist (a hand drawn as an empty fist round what it holds), ModWear_Limb (each limb's
 * matrix taken as it's drawn, for the asks placed on it: a limb not drawn, the head in first person, wears nothing)
 * and ModWear_DrawLink (each look at its place, segment 6 its object's and put back after). A body drawn on Player's
 * own skeleton (adult Link: the body kit, mod_body.h) is a body of its own here (ModLink_Body: ModBody_WearBody), its
 * limbs taken the same way. Another skeleton's actor that draws a body of Link's takes the limbs the same way from
 * its PostLimbDraw (ModWear_LimbOf) and draws them after its skeleton (ModWear_DrawCaptured).
 *
 * The looks are polled from the row's frameInput (in stopped time too: Link's own things don't freeze with the world,
 * so a blade chosen in a time stop still streams in), kept MODWEAR_KEEP_FRAMES after nothing asks, and forgotten
 * with the scene.
 */

// A wear's id: its line's place in src/mod_wears.def
typedef enum ModWearId {
#define MOD_WEAR(wear, object, flags, dl, draw) wear,
#define MOD_WEAR_AT(wear, body, limb, flags, sx, sy, sz, x, y, z, rz, ry, rx)
#include "mod_wears.def"
#undef MOD_WEAR
#undef MOD_WEAR_AT
    MOD_WEAR_COUNT
} ModWearId;
#define MOD_WEAR_NONE (-1) // No wear (a blade line's look the game draws itself)

// The bodies a wear has places on: Player's forms (PLAYER_FORM_*'s numbers), and the bodies to come
typedef enum ModWearBody {
    /* 0 */ MODWEAR_BODY_FIERCE_DEITY,
    /* 1 */ MODWEAR_BODY_GORON,
    /* 2 */ MODWEAR_BODY_ZORA,
    /* 3 */ MODWEAR_BODY_DEKU,
    /* 4 */ MODWEAR_BODY_HUMAN,
    /* 5 */ MODWEAR_BODY_HUMAN_ADULT, // Adult Link on his human form: drawn by Player's own skeleton draw through the
                                      // body kit (mod_body.h), his limbs PLAYER_LIMB_*'s, taken as the human's are
    /* 6 */ MODWEAR_BODY_MAX
} ModWearBody;

// A line's object (MOD_WEAR's `object`) besides an OBJECT_MOD_*
#define MODWEAR_NO_OBJECT (-1)     // gameplay_keep's or the code segment's: nothing streamed
#define MODWEAR_HOLDER_OBJECT (-2) // Its wearer's own object (segment 6 left as it is)
// A line's flags (MOD_WEAR's `flags`)
#define MODWEAR_STORY (1 << 0) // A look the story gave Link: begun wherever a block holds it (ModObjStream_Start)
#define MODWEAR_XLU (1 << 1)   // Its dl on the translucent list
#define MODWEAR_BODY (1 << 2)  // A body's look (mod_bodies.def's `look`): no places, its buffer asked by the body kit
                               // (ModWear_LookBuf), and the last look slot kept for it alone
// A place's flags (MOD_WEAR_AT's `flags`)
#define MODWEAR_FIST (1 << 0)          // The hand drawn as an empty fist round it, whatever it would hold
#define MODWEAR_ON_SWORD_HAND (1 << 1) // Worn only while the hand holds a sword (its model the game's sword's), an
                                       // empty fist round it then: a blade drawn in place of the game's

#define MODWEAR_LOOKS 4        // Objects streamed at once (a blade, a charm, one spare; the last a body's alone)
#define MODWEAR_ASKS 4         // Things worn at once
#define MODWEAR_KEEP_FRAMES 20 // Frames a look is kept after nothing asks for it (a form's change and back)

// ModWear_On's answers
#define MODWEAR_DRAWN 1
#define MODWEAR_WAITING 0
#define MODWEAR_NO_ROOM (-1)

// A look streamed in (a line's object): its stream, and whether it's wanted
typedef struct ModWearLook {
    ModObjStream stream;
    s16 objectId; // OBJECT_MOD_* (0: the slot's free)
    u8 started;   // Begun this scene
    u8 keep;      // Frames left before it's let go (MODWEAR_KEEP_FRAMES each frame it's asked)
    u8 asked;     // Asked since the last poll
    u8 noRoom;    // Refused for room (a look without MODWEAR_STORY), or an absent piece's (any look: mod_foreign.h):
                  // asked again, it stays refused until let go
    u8 drawn;     // Drawn since the last poll (its buffer is freed a frame late)
} ModWearLook;

// An ask: what's worn, at what size, since when
typedef struct ModWearAsk {
    s8 wear;    // MOD_WEAR_* (MOD_WEAR_NONE: free)
    u8 grace;   // An actor's ask, good for Link's next draw too
    u8 fist;    // ModWear_Fist made its hand a fist at this draw
    u8 limb;    // The limb it was taken at, this draw (0: none)
    f32 scale;
    u32 frame;  // The game's frame it was asked in (play->state.frames)
} ModWearAsk;

typedef struct ModWearState {
    ModWearLook looks[MODWEAR_LOOKS];
    ModWearAsk asks[MODWEAR_ASKS];
    MtxF mtx[MODWEAR_ASKS]; // Each ask's limb's matrix, taken as the limb was drawn
    u32 limbs;              // The limbs something was drawn on at Link's last draw (a bit each, PLAYER_LIMB_*)
    u32 worn;               // The wears drawn on Link at his last draw (a bit each, by id)
    u16 drawn;              // Things drawn on Link, counted
    u16 drawnHere;          // Things drawn on something else (ModWear_DrawHere), counted
    u8 rowsAsking;          // The drawLink rows are asking (an ask then is good for that draw only)
} ModWearState;

extern ModWearState gModWear;

s32 ModWear_On(struct PlayState* play, s32 wear, f32 scale);
s32 ModWear_Start(struct PlayState* play, s32 wear);
void ModWear_Keep(s32 wear);
s32 ModWear_DrawHere(struct PlayState* play, struct Actor* holder, s32 wear, f32 scale);
s32 ModWear_Worn(s32 wear);
// Whether `wear`'s look is in, to be drawn now (a wear with no object of the mod's always is; one out of range never):
// asks nothing, keeps nothing and begins nothing (what an update asks before something it waits on the look for; a
// draw that uses the buffer asks ModWear_LookBuf)
s32 ModWear_Ready(s32 wear);
// Whether `wear`'s look is an absent piece's (its object never streams: the ROM hasn't the piece of another game it's
// made of, ModForeign_ObjectAbsent): what its user draws instead (a blade laid on a rest, its own sword's get-item
// model). False for a wear with no object of the mod's, or out of range
s32 ModWear_Absent(s32 wear);
/**
 * An aura that flickers as the katana's does, at the current matrix: `dl` (an untextured translucent list of the
 * caller's object, segment 6 set) drawn twice on the translucent list, each pass scaled and rolled about the x axis at
 * height `pivotY` (the blade's axis, in the look's units) at its own rate, its prim colour `prim1` then `prim2`
 * (0xRRGGBBAA). A wear line's draw calls it after its blade (the awakened Master Sword's, say). Only drawing: nothing
 * kept or counted
 */
void ModWear_AuraPasses(struct PlayState* play, Gfx* dl, f32 pivotY, u32 prim1, u32 prim2);
/**
 * The buffer of `wear`'s look for a draw that isn't a wear's (a body's, ModBody_DrawBegin): its look asked (kept and
 * begun, as ModWear_Keep), marked drawn when it's answered (its buffer then freed a frame late), NULL until it's in
 * (and for a wear with no object of the mod's)
 */
void* ModWear_LookBuf(s32 wear);

// Player's draw (z_player_lib.c's patch): his left hand an empty fist (Player_OverrideLimbDrawGameplayDefault),
// each limb's matrix as it's drawn (Player_PostLimbDrawGameplay: `dl` the limb's, NULL when it isn't drawn), and what
// he wears drawn after his skeleton (Player_DrawImpl). Each only for the player Link is
s32 ModWear_Fist(struct Player* player, s32 limb);
void ModWear_Limb(struct PlayState* play, struct Actor* actor, s32 limb, Gfx* dl);
void ModWear_DrawLink(struct PlayState* play, struct Actor* actor);
// Another skeleton's actor drawing a body of Link's: a limb of `body` drawn now (from its PostLimbDraw, the limb's
// matrix current), and what it wears drawn after its skeleton
void ModWear_LimbOf(s32 body, s32 limb);
void ModWear_DrawCaptured(struct PlayState* play, struct Actor* holder);

// The dispatcher's: the drawLink rows begin and end asking (ModHooks_DrawLink: the asks no longer good dropped as they
// begin); and its row (z_mod_hooks.c)
void ModWear_RowsAsking(struct PlayState* play, s32 on);
void ModWear_OnSceneStart(struct PlayState* play);
void ModWear_FrameInput(struct PlayState* play, struct Player* player, void* input);

#endif
