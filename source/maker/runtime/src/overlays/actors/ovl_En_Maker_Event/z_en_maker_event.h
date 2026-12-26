#ifndef Z_EN_MAKER_EVENT_H
#define Z_EN_MAKER_EVENT_H

#include "global.h"
#include "mod_maker.h"
#include "mod_event.h" // The kit's general names for a puzzle (ModFlag, ModBossCs, ModBossCsGate...)

struct EnMakerEvent;

typedef void (*EnMakerEventActionFunc)(struct EnMakerEvent*, PlayState*);

// What its condition asks (its record's `when`, bits; none of them: it holds at once)
#define EN_MAKER_EVENT_WHEN_FLAGS (1 << 0)   // Its flags: all of them set, or any one (`any`)
#define EN_MAKER_EVENT_WHEN_CLEARED (1 << 1) // Room `room`'s enemies all beaten (the game's own clear of it, as the
                                             // room's shutters ask)
#define EN_MAKER_EVENT_WHEN_INSIDE (1 << 2)  // Link inside the box from `boxMin` to `boxMax`
#define EN_MAKER_EVENT_WHEN_BEATEN (1 << 3)  // No foe left of the box from `foesMin` to `foesMax`: none in it, nor any
                                             // put there and gone after Link

// What it does to its flag (`act`)
#define EN_MAKER_EVENT_ACT_NONE 0
#define EN_MAKER_EVENT_ACT_SET 1
#define EN_MAKER_EVENT_ACT_CLEAR 2

#define EN_MAKER_EVENT_FLAGS_MAX 4

// Where it is (`state`, read by the play test)
#define EN_MAKER_EVENT_STATE_WAIT 0 // Waiting for its condition
#define EN_MAKER_EVENT_STATE_LOOK 1 // Its look: waiting on the side gate, or on
#define EN_MAKER_EVENT_STATE_DONE 2 // Done for good (once, and its flag is as it makes it)

// Its record, a row of the maker's MOD_MAKER_TABLE_EVENTS (written by makerkit's puzzles part, its size checked
// against maker/out/runtime.json's): WHEN its condition holds (for `after` frames in a row), THEN its flag is set or
// cleared, with the solved chime and a short look at a spot as it asks
typedef struct ModMakerEventRec {
    /* 0x00 */ u8 when;      // EN_MAKER_EVENT_WHEN_* (0: its condition holds at once)
    /* 0x01 */ u8 flagCount; // Its flags (0 to EN_MAKER_EVENT_FLAGS_MAX)
    /* 0x02 */ u8 any;       // Any one of its flags set will do (else all of them)
    /* 0x03 */ u8 every;     // It happens every time its condition comes to hold (else once)
    /* 0x04 */ ModMakerFlag flags[EN_MAKER_EVENT_FLAGS_MAX];
    /* 0x14 */ Vec3s boxMin; // WHEN_INSIDE's box (world units)
    /* 0x1A */ Vec3s boxMax;
    /* 0x20 */ u8 room;      // WHEN_CLEARED's room (0 to 31)
    /* 0x21 */ u8 act;       // EN_MAKER_EVENT_ACT_*
    /* 0x22 */ u16 after;    // Frames its condition must have held, in a row, before it happens (0: at once)
    /* 0x24 */ ModMakerFlag target; // The flag it sets or clears
    /* 0x28 */ u8 chime;     // The solved chime as it happens
    /* 0x29 */ u8 look;      // A short look at `lookAt` as it happens: a cutscene on the side gate
    /* 0x2A */ u16 lookFrames; // The look's length (clamped to EN_MAKER_EVENT_LOOK_MIN to _MAX)
    /* 0x2C */ Vec3s lookAt;
    /* 0x32 */ u8 cutscene;  // A cutscene of the project's played as it happens: its record's index + 1 (0: none),
                             // an En_Maker_Cutscene spawned where it stands (never with a look)
    /* 0x33 */ u8 reserved;
    /* 0x34 */ Vec3s foesMin; // WHEN_BEATEN's box (world units)
    /* 0x3A */ Vec3s foesMax;
} ModMakerEventRec; // size = 0x40

#define EN_MAKER_EVENT_LOOK_MIN 30
#define EN_MAKER_EVENT_LOOK_MAX 400

typedef struct EnMakerEvent {
    /* 0x000 */ Actor actor;
    /* 0x144 */ ModMakerEventRec rec; // Its record, read at Init (its params the record's index), clamped
    /* 0x184 */ s32 times;            // Times it has happened this visit (read by the play test)
    /* 0x188 */ s16 held;             // Frames its condition has held in a row
    /* 0x18A */ u8 state;             // EN_MAKER_EVENT_STATE_*
    /* 0x18B */ u8 spent;             // It has happened since its condition last came to hold (it waits for it to stop)
    /* 0x18C */ u8 settled;           // Frames in a row its look could have started (the side gate)
    /* 0x190 */ EnMakerEventActionFunc actionFunc;
    ModBossCs cs;        // Its look (ended in Destroy whether or not one began)
    ModBossCsGate gate;  // Its look waits here until Link can be held
    ModBossCue cues[2];  // Its look's cues: its flag changed, its end
    u8 film;             // Its cutscene is to be spawned (the game refused it a frame: asked again)
} EnMakerEvent;

#endif
