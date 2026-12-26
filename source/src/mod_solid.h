#ifndef MOD_SOLID_H
#define MOD_SOLID_H

#include "ultra64.h"
#include "z64math.h"

struct PlayState;
struct DynaPolyActor;
struct CollisionHeader;

/**
 * Mod: solid pieces, actors with collision of their own (z_mod_solid.c, and the kit's overlay ovl_Obj_Mod_Solid):
 * things Link stands on or walks into. Platforms that stay, move, turn or drop away under him, gates that rise on a
 * flag, walls, bridge planks, blocks, floor switches and crystal switches that set one, a small chamber set into an
 * existing area. Each is a line of mod_solids.def (its shape, from tools/gen_solid_pieces.py: a model and the game's
 * collision built from the same faces, and what it does), placed in a room by a line of the scene additions table:
 *
 *     { MODPLACE_ADD, 2, 0, 0, ACTOR_OBJ_MOD_SOLID, 0, MODSOLID_PARAMS(MOD_SOLID_GATE, 0x10, 0), GAMEPLAY_KEEP,
 *       { 120, 0, -340 }, { 0, 90, 0 }, { 0, 0, 0 }, 0, { SCENE_X, ... } },
 *
 * (a gate that rises while the room's switch flag 0x10 is set; a floor switch is the next line, with the same flag).
 * A piece with a behaviour of its own is its own actor (tools/kit.py new-actor --kind solid), on the same helpers.
 *
 * The game's collision is a DynaPolyActor's (z64actor.h): the game moves its polygons with the actor each frame,
 * carries what stands on it (DYNA_TRANSFORM_POS, _ROT_Y), and tells it who's on top (its interactFlags). The scene's
 * solid actors share 50 slots (BG_ACTOR_MAX) and 544 polygons and 512 vertices (512 and 512 in Romani Ranch, 600
 * polygons in Woodfall: BgCheck_Allocate, z_bgcheck.c), and past those the game stops ("MoveBG OSUGI",
 * DynaPoly_AddBgActorToLookup). So a piece asks ModSolid_Attach, which refuses it, rather than crash a busy room.
 *
 * A time stop wins: a piece moves and reads its press from its own update, which a time stop stops. A platform
 * stops where it is with Link on it (the game carries him only by what it moved since the frame before: nothing), and
 * he walks on and off it as on the ground; a switch pressed, or a crystal hit, in stopped time counts once time moves
 * (the game keeps who stood on it until the piece's next update), as the game's own switches do.
 */

// Its params: a line of mod_solids.def (6 bits), a flag (7 bits: the room's switch flag, or a place flag with
// MODSOLID_PLACE_FLAG) and a variant (3 bits)
#define MODSOLID_PARAMS(piece, flag, variant) (((piece) & 0x3F) | (((flag) & 0x7F) << 6) | ((variant) & 0xE000))
#define MODSOLID_GET_PIECE(thisx) ((thisx)->params & 0x3F)
#define MODSOLID_GET_FLAG(thisx) (((thisx)->params >> 6) & 0x7F)

// The variant: each behaviour reads what it says
#define MODSOLID_PLACE_FLAG (1 << 13) // Its flag is a place flag (MOD_PLACE_FLAG_*, MOD_FLAG_SAVED: a row of
                                      // tools/mod_flags.py), not the room's switch flag. Set, and cleared only by HOLD
#define MODSOLID_HOLD (1 << 14)       // A floor switch's flag is set only while it's pressed (cleared when let go); a
                                      // crystal's flag toggles at each hit. Its switch flag or its place flag alike
                                      // (ModFlag_Clear)
#define MODSOLID_INVERT (1 << 14)     // A RISE piece is risen until its flag is set (the same bit as HOLD)
#define MODSOLID_ON_FLAG (1 << 15)    // A MOVE, TURN or FALL piece does it only while its flag is set (still before)

// What a piece does (a line's `does`)
typedef enum ModSolidDoes {
    /* 0 */ MODSOLID_STILL,        // Stays where it's put
    /* 1 */ MODSOLID_MOVE,         // Back and forth between where it's put and its far end, resting at each, carrying
    /* 2 */ MODSOLID_TURN,         // Turns on the spot, turning Link with it
    /* 3 */ MODSOLID_RISE,         // To its far end (up, down or aside) while its flag is set, back when it isn't
    /* 4 */ MODSOLID_FLOOR_SWITCH, // Pressed by Link (not as Deku) or an actor that presses switches: sets its flag
    /* 5 */ MODSOLID_HEAVY_SWITCH, // Pressed only by something heavy (Goron Link): sets its flag
    /* 6 */ MODSOLID_CRYSTAL,      // A hit sets its flag (or toggles it, MODSOLID_HOLD)
    /* 7 */ MODSOLID_FALL          // Drops away a moment after Link steps on it (he falls), and is back later
} ModSolidDoes;

// The pieces: MOD_SOLID_* by their place in mod_solids.def
typedef enum ModSolidPiece {
#define MOD_SOLID(piece, shape, does, speed, x, y, z) piece,
#include "mod_solids.def"
#undef MOD_SOLID
    MOD_SOLID_MAX
} ModSolidPiece;

// A line of mod_solids.def, as the kit's overlay keeps it
typedef struct ModSolidLine {
    /* 0x00 */ Gfx* dl;                        // Its model (the shape's), drawn after the generator's material
    /* 0x04 */ struct CollisionHeader* header; // Its collision (the shape's)
    /* 0x08 */ u8 does;                        // ModSolidDoes
    /* 0x0C */ f32 speed;                      // World units (degrees, TURN) a frame
    /* 0x10 */ Vec3f travel;                   // World units, in the piece's own frame
} ModSolidLine; // size = 0x1C

// Models and collision are in model units, world units x 10 (tools/gen_solid_pieces.py): the actor's scale, which the
// game applies to its collision as it's drawn
#define MODSOLID_SCALE 0.1f
// A piece's polygons at most (the generator refuses more: modelkit.MAX_POLYS)
#define MODSOLID_POLYS 64

// What's left for the game's own solid actors once a piece is in: a door opened, a block pushed, an actor whose object
// was still loading (its Init, and its collision, come later). Kept as they were set, by the first measurement
// (solid-budget-measured: the play test's sweep, local, seed 3, 2026-11-24): over every scene of the game's at its
// two times, the budget grew at most 1 slot, 10 polygons and 8 vertices in the minute after Link arrived (the Gorman
// Track), well inside them; the next sweep (CI's play_test_sweep) reads them again
#define MODSOLID_MARGIN_ACTORS 4
#define MODSOLID_MARGIN_POLYS 64
#define MODSOLID_MARGIN_VERTICES 64

// Whether `header` fits in the scene's solid budget now: a free slot of the 50, and its polygons, vertices and water
// boxes with every other solid actor's (those going this frame too), leaving the margins above. A pure query
s32 ModSolid_Fits(struct PlayState* play, struct CollisionHeader* header);

// ModSolid_Attach's answers
#define MODSOLID_REFUSED (-1) // It doesn't fit: the piece kills itself (nothing was done)
#define MODSOLID_WAIT 0       // It doesn't fit while two rooms are up (Link going through a door): ask again next frame
#define MODSOLID_ATTACHED 1   // Its collision is on (dyna->bgId)

/**
 * From the piece's update, every frame until it's attached (not from Init: a place line's piece is spawned before the
 * room's own actors, whose collision it must count): its collision on, if it fits (ModSolid_Fits). Its Init has done
 * DynaPolyActor_Init with how it carries what's on it. A piece isn't drawn until it's attached
 */
s32 ModSolid_Attach(struct DynaPolyActor* dyna, struct PlayState* play, struct CollisionHeader* header);
// Its collision is on
#define ModSolid_IsAttached(solid) (((solid)->bgId >= 0) && ((solid)->bgId < BG_ACTOR_MAX))
// From Destroy: its collision off (nothing if it never was on)
#define ModSolid_Detach(solid, play) DynaPoly_DeleteBgActor((play), &(play)->colCtx.dyna, (solid)->bgId)
// While it's attached: its collision turned off (`on` false: a piece fallen away, out of reach) and on again (back in
// its place), its slot kept; never DynaPoly_EnableCollision / _DisableCollision by hand
#define ModSolid_Enable(solid, play, on)                                          \
    ((on) ? DynaPoly_EnableCollision((play), &(play)->colCtx.dyna, (solid)->bgId) \
          : DynaPoly_DisableCollision((play), &(play)->colCtx.dyna, (solid)->bgId))

#endif
