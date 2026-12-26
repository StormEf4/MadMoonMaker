#ifndef Z_EN_MAKER_THING_H
#define Z_EN_MAKER_THING_H

#include "global.h"
#include "mod_maker.h"
#include "mod_boss.h" // The flags (ModBossFlag, MOD_FLAG_*)
#include "mod_maker_model.h"

// What a thing's motion is
#define EN_MAKER_THING_MOTION_STILL 0
#define EN_MAKER_THING_MOTION_SPIN 1   // Turns: speed is its turn a frame (binary angle)
#define EN_MAKER_THING_MOTION_BOB 2    // Bobs: speed its step a frame, radius how high
#define EN_MAKER_THING_MOTION_CIRCLE 3 // Goes round its spot: speed its step a frame, radius the circle's
#define EN_MAKER_THING_MOTION_FLOAT 4  // Bobs, and turns as it does (a pickup's)
#define EN_MAKER_THING_MOTION_SLIDE 5  // Back and forth along the way it faces: radius how far each way
#define EN_MAKER_THING_MOTION_LIFT 6   // Up from its spot and down again: radius how high
#define EN_MAKER_THING_MOTION_ROCK 7   // Rocks from side to side: radius how far, degrees
#define EN_MAKER_THING_MOTION_FACE 8   // Turns to face Link: speed its turn a frame at most
#define EN_MAKER_THING_MOTION_PATH 9   // From point to point of its scene's path: speed in tenths of a unit a frame
#define EN_MAKER_THING_MOTION_MAX 10

// What it does while its `on` flag is set (and back again as it's cleared): a gate, a bridge, a floor that comes up
#define EN_MAKER_THING_ON_NOTHING 0
#define EN_MAKER_THING_ON_UP 1     // Up by `far`, as the game's bars go
#define EN_MAKER_THING_ON_DOWN 2   // Down by it
#define EN_MAKER_THING_ON_ASIDE 3  // To its left (the way it faces)
#define EN_MAKER_THING_ON_AHEAD 4  // The way it faces
#define EN_MAKER_THING_ON_GONE 5   // It isn't there
#define EN_MAKER_THING_ON_START 6  // Its motion goes (until then it's still)
#define EN_MAKER_THING_ON_MAX 7

// What touching it does
#define EN_MAKER_THING_TOUCH_NONE 0
#define EN_MAKER_THING_TOUCH_HEAL 1   // amount: health (16 a heart)
#define EN_MAKER_THING_TOUCH_HURT 2   // amount: health
#define EN_MAKER_THING_TOUCH_RUPEES 3 // amount: rupees
#define EN_MAKER_THING_TOUCH_FLAG 4   // sets its flag (a switch, a maker flag...): a pressure pad, a token

// What of it is solid
#define EN_MAKER_THING_SOLID_NONE 0  // Link walks through it
#define EN_MAKER_THING_SOLID_ROUND 1 // He's kept off it: a cylinder round its middle (a person, a post)
#define EN_MAKER_THING_SOLID_BOX 2   // Its whole box: he stands on it, and it carries him as it moves (a crate, a wall)

// What hitting it does
#define EN_MAKER_THING_HIT_NONE 0
#define EN_MAKER_THING_HIT_BREAK 1 // It breaks, after `hits` of them, and leaves its drop
#define EN_MAKER_THING_HIT_FLAG 2  // Its flag is set, after `hits` of them

#define EN_MAKER_THING_DROP_NONE 0xFF

// Its record, a row of the maker's MOD_MAKER_TABLE_THINGS (written by makerkit's things part, its size checked
// against maker/out/runtime.json's)
typedef struct ModMakerThingRec {
    /* 0x00 */ u8 shape;      // 0: a diamond, 1: one of the game's models (`model`)
    /* 0x01 */ u8 motion;     // EN_MAKER_THING_MOTION_*
    /* 0x02 */ u8 touch;      // EN_MAKER_THING_TOUCH_*
    /* 0x03 */ u8 once;       // Its touch happens once (its flag set, it's gone): a pickup
    /* 0x04 */ u8 color[4];   // Its tint, RGBA
    /* 0x08 */ s16 scale;     // Its size in hundredths (100: one)
    /* 0x0A */ s16 speed;
    /* 0x0C */ s16 radius;
    /* 0x0E */ s16 amount;
    /* 0x10 */ ModMakerFlag flag; // TOUCH_FLAG's flag; a `once` thing's "taken" (set: it isn't there)
    /* 0x14 */ ModMakerFlag need; // Only there while this is set (MOD_FLAG_NONE: always)
    /* 0x18 */ u16 model;     // Its model: a row of MOD_MAKER_TABLE_MODELS
    /* 0x1A */ u8 solid;      // EN_MAKER_THING_SOLID_*
    /* 0x1B */ u8 hit;        // EN_MAKER_THING_HIT_*
    /* 0x1C */ u8 hits;       // How many it takes
    /* 0x1D */ u8 drop;       // What it leaves as it breaks (ITEM00_*, EN_MAKER_THING_DROP_NONE)
    /* 0x1E */ u8 noShadow;
    /* 0x1F */ u8 start;      // Where in its motion it starts (of 256): two that aren't in step
    /* 0x20 */ s16 stretch[3]; // Its width, height and depth, hundredths of its size
    /* 0x26 */ s16 lean[2];   // Its turns about x and z, binary angles
    /* 0x2A */ u8 onDoes;     // EN_MAKER_THING_ON_*
    /* 0x2B */ u8 round;      // MOTION_PATH: round from its last point to its first (else back the way it came)
    /* 0x2C */ ModMakerFlag on;
    /* 0x30 */ s16 far;       // How far ON_UP to ON_AHEAD take it
    /* 0x32 */ u16 path;      // MOTION_PATH's: one of its scene's paths
} ModMakerThingRec; // size = 0x34

typedef struct EnMakerThing {
    /* 0x000 */ DynaPolyActor dyna;
    /* 0x15C */ ModMakerThingRec rec; // Its record, read at Init (its params the record's index)
    /* 0x190 */ s16 angle;            // Where its bob or circle is
    /* 0x192 */ u8 touching;          // Link is touching it now (its effect happens once a touch)
    /* 0x193 */ u8 hidden;            // Not there: its `need` flag isn't set, or its `on` flag took it away
    /* 0x194 */ s32 touches;          // Times Link has touched it (read by the play test)
    /* 0x198 */ s16 struck;           // Times it's been hit
    /* 0x19A */ s16 hitWait;          // Frames until it can be hit again
    Vec3f base;                       // Where it was put: its home goes from there as its `on` flag moves it
    f32 gone;                         // How far its `on` flag has taken it (of rec.far)
    f32 going;                        // ...and how fast
    s16 point;                        // MOTION_PATH's next point
    s8 step;                          // Which way along its path (1, -1)
    u8 lit;                           // Its `on` flag was set, last it looked
    s16 flash;                        // Frames of its shake left (hit, and still whole)
    s8 solidOn;                       // Its box's collision: MODSOLID_* as ModSolid_Attach answers
    ModMakerModel model;              // Its model (shape 1)
    ColliderCylinder collider;        // Kept off (SOLID_ROUND), and hit
    // Its box's collision (SOLID_BOX), made from its model's box: the kit's solids' units (mod_solid.h)
    CollisionHeader header;
    Vec3s vertices[8];
    CollisionPoly polys[12];
} EnMakerThing;

#endif
