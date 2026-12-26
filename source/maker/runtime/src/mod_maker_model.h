#ifndef MOD_MAKER_MODEL_H
#define MOD_MAKER_MODEL_H

#include "global.h"
#include "mod_maker.h"

/**
 * Mod: any of the game's models drawn by an actor of the maker's (maker/README.md, "The game's models"): which model it
 * is, its animation, its faces and its colours are a record of MOD_MAKER_TABLE_MODELS (ModMakerModelRec), written by
 * makerkit from the runtime's own catalog (maker/runtime/parts/models.py), so nothing here names a model. An overlay
 * kit (src/kit/maker_model.inc.c, included after this by each actor that uses it: the general thing and the person):
 *
 * - ModMakerModel_Init(model, play, index) from Init: its record read and its object asked for (false: the actor can't
 *   be there);
 * - ModMakerModel_Ready(model, play, actor) from the update, every frame until it's true: its object in, made the
 *   actor's own, and its skeleton set up on it. Nothing is drawn before;
 * - ModMakerModel_Update(model, play) from the update: its animation a frame on (so a time stop freezes it);
 *   ModMakerModel_Play(model, play, which, morph) for its other animation (a person's talk) or its first again;
 * - ModMakerModel_Draw(model, play, actor) from Draw, under the actor's own matrix (its scale MAKER_MODEL_UNIT for a
 *   model at its own size);
 * - ModMakerModel_Destroy(model, play) from Destroy.
 */

// The actor's scale for a model at the size the game draws it (its collision's units are the kit's solids': world
// units x 10, mod_solid.h)
#define MAKER_MODEL_UNIT 0.1f

// How a model is drawn (its record's `kind`)
#define MAKER_MODEL_LISTS 0  // Display lists, one after another
#define MAKER_MODEL_SKEL 1   // A skeleton, its limbs' matrices made as they're drawn
#define MAKER_MODEL_FLEX 2   // A skeleton with its limbs' matrices in segment 13
#define MAKER_MODEL_LOD 3    // A skeleton of near and far limbs (its near ones)
#define MAKER_MODEL_PLAYER 4 // One of Link's bodies, on his own animations (gameplay_keep's), or, for one of Ocarina of
                             // Time's that this game hasn't, one in its own object: a header, then its frames
#define MAKER_MODEL_SKIN 5   // A skinned one (Epona)

#define MAKER_MODEL_LISTS_MAX 12
#define MAKER_MODEL_SEGMENTS 6  // The segments a model's lists read what its actor gives it from: 8 to 13
#define MAKER_MODEL_ANIMS 2     // Its animations: its own, and a second (a person's while they talk)
#define MAKER_MODEL_ACTING 0xFF // (`playing`: one a cutscene gave it, ModMakerModel_Act)
#define MAKER_MODEL_COMBINERS 128 // (`setup`: past the game's own, kit/maker_model.inc.c's sMakerModelCombiners from here)

// How it plays an animation (its record's `play`)
#define MAKER_MODEL_PLAY_LOOP 0
#define MAKER_MODEL_PLAY_ONCE 1 // To its end, and it stays there
#define MAKER_MODEL_PLAY_HOLD 2 // Still, at `frame`

// A colour's bits (a paint's fourth byte): what of the drawing's it is
#define MAKER_MODEL_PAINT_PRIM 1
#define MAKER_MODEL_PAINT_ENV 2

typedef struct ModMakerModelRec {
    /* 0x00 */ s16 objectId;      // The object it's in
    /* 0x02 */ s16 animObjectId;  // The object its animations are in (0: its own)
    /* 0x04 */ u8 kind;           // MAKER_MODEL_*
    /* 0x05 */ u8 count;          // Its display lists
    /* 0x06 */ u8 empty;          // A bit for each segment (8 the first) that's given an empty list...
    /* 0x07 */ u8 still;          // ...and for each that's given matrices of its own place
    /* 0x08 */ u16 see;           // A bit for each list that's see-through (a skeleton: bit 0)
    /* 0x0A */ u8 play;           // MAKER_MODEL_PLAY_*
    /* 0x0B */ u8 tint;           // How much of `color` it's washed with (0: none, 255: all)
    /* 0x0C */ u32 at[MAKER_MODEL_LISTS_MAX]; // Its lists, or its skeleton (the first), segmented
    /* 0x3C */ u32 anim[MAKER_MODEL_ANIMS];   // Its animations, segmented (0: none, it stands as it's made)
    /* 0x44 */ s16 animSpeed;     // Hundredths of its own
    /* 0x46 */ s16 frame;         // The frame it starts at (HOLD: stays at)
    /* 0x48 */ u32 face[MAKER_MODEL_SEGMENTS]; // The texture given at each segment, segmented (0: none; with a colour
                                  // there too, it's `limb`'s alone, and the other limbs' lists get the colour)
    /* 0x60 */ u8 paint[1 + MAKER_MODEL_SEGMENTS][4]; // The colour given before it's drawn, then at each segment: red,
                                  // green, blue and what it colours (MAKER_MODEL_PAINT_*, 0: none given)
    /* 0x7C */ u8 color[3];       // What it's washed with
    /* 0x7F */ u8 setup;          // The game's drawing setup its lists begin from (SETUPDL_*: a puff's leaves them to it),
                                  // or, from MAKER_MODEL_COMBINERS on, the usual one with a combiner of its actor's
    /* 0x80 */ f32 scale;         // World units to one of the model's
    /* 0x84 */ f32 root;          // Link's bodies: his animations' height times this
    /* 0x88 */ s16 tilt[3];       // The turn that stands it up (binary angles, turned about y, x, then z)
    /* 0x8E */ s16 box[6];        // Its box as it stands, world units at its own size: x, y, z from, then to
    /* 0x9A */ u8 matrices;       // How many matrices a list of its reads of a segment that has `still`'s
    /* 0x9B */ u8 limb;           // The limb whose list reads `moves`, or a face no other limb's does (0: its own list)
    /* 0x9C */ u32 moves;         // Where in the pool its ModMakerModelMoves are (0: none)
    /* 0xA0 */ u8 shade[4];       // The shade that goes with a colour of both (red, green, blue), and a bit for each of
                                  // `paint`'s that has it (another's: the colour, half as bright)
    /* 0xA4 */ u8 alpha;          // Every shade's alpha: a flame's edge and a splash's are made with it (255 for most)
    /* 0xA5 */ u8 pad[3];
} ModMakerModelRec; // size = 0xA8

// The matrices its lists read of a segment where they aren't all its own place (Zelda's hair, a hood's ears, a
// tentacle's lengths): each a place and a turn from where the list began
#define MAKER_MODEL_MOVES 14 // At most

typedef struct ModMakerModelMoves {
    /* 0x0 */ u8 count;
    /* 0x1 */ u8 segment;
    /* 0x2 */ u8 over; // Each is laid over the last (the list multiplies by it), else it takes its place
    /* 0x3 */ u8 pad;
    /* 0x4 */ s16 at[MAKER_MODEL_MOVES][6]; // x, y, z, then binary angles about x, y and z, turned about y, x, then z
} ModMakerModelMoves; // size = 0xAC

typedef struct ModMakerModel {
    /* 0x00 */ ModMakerModelRec rec;
    /* 0xA8 */ Skin skin;       // Its skeleton (its skelAnime; the rest a skinned one's)
    /* 0x138 */ s8 slot;        // Its object's slot
    /* 0x139 */ s8 animSlot;    // Its animations' object's
    /* 0x13A */ u8 ready;       // Its object's in and its skeleton set up: drawn from then on
    /* 0x13B */ u8 playing;     // Which of its animations is on
    /* 0x13C */ ModMakerModelMoves* moves; // Its moves, read once (NULL: it has none)
    /* 0x140 */ u8* frames;     // A Link's: the frames of the animation in his own object he's on (NULL: the game's)
} ModMakerModel;

#endif
