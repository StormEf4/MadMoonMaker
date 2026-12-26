#ifndef MOD_ANIM_STREAM_H
#define MOD_ANIM_STREAM_H

#include "ultra64.h"
#include "z64dma.h"

/**
 * Mod: the animation stream, an overlay kit (src/kit/mod_anim_stream.inc.c; phase 8, Mario's body): an animation of
 * fixed-size rows (one a frame) in an uncompressed file of the ROM, played one row a frame by a DMA of its own into
 * the caller's buffer, never through link_animetion's queue. No blend between animations (one row buffer is enough).
 *
 * Its functions are the overlay kit's (static, included by the one actor that uses it): Init, Play, Step, Ready,
 * Done and At (docs/how-it-works.md, "Bodies on Link: the body kit"). Rows are fewer than 0x7E (the
 * stream's `came` keeps one in 7 bits).
 */

// No animation (ModAnimStream.at before a Play)
#define MODANIMSTREAM_NONE 0xFFFFFFFF
// ModAnimStream.came: just played (no Step yet), and the Step that reached its start frame
#define MODANIMSTREAM_FRESH 0xFF
#define MODANIMSTREAM_STARTED 0xFE
// Rows a tick at an animation's own rate: 30 a second played at the game's 20
#define MODANIMSTREAM_SPEED 1.5f

// An animation's head in the file (read once at Play: a 16-byte DMA)
typedef struct ModAnimStreamHead {
    /* 0x00 */ u16 rows;      // Its rows (frames)
    /* 0x02 */ u16 start;     // The frame it starts on
    /* 0x04 */ u16 loopStart; // The frame a loop goes back to
    /* 0x06 */ u16 flags;
    /* 0x08 */ u16 rowSize;   // Bytes a row
    /* 0x0A */ u16 first;
    /* 0x0C */ u32 pad;
} ModAnimStreamHead; // size = 0x10

typedef struct ModAnimStream {
    /* 0x00 */ uintptr_t rom;         // The file's ROM start
    /* 0x04 */ u32 at;                // This animation's head, an offset in the file
    /* 0x08 */ ModAnimStreamHead head;
    /* 0x18 */ f32 frame;             // Its frame from 0 (head.start)
    /* 0x1C */ f32 speed;             // Rows a tick (1.5 times the asked speed: 30 a second played 20 a second)
    /* 0x20 */ s16* row;              // The caller's buffer, head.rowSize bytes, 8-aligned
    // (Room for an async read, unused: each row's DMA is waited on in the Step. Kept so the instances' layouts, which
    // the play test reads, stay as they were; a stream without them is a later trim)
    /* 0x24 */ DmaRequest req;
    /* 0x44 */ OSMesgQueue queue;
    /* 0x5C */ OSMesg msg;
    /* 0x60 */ u8 pending;
    /* 0x61 */ u8 once;               // Held on its last frame (not looped)
    /* 0x62 */ u8 done;               // A once-played animation has ended
    /* 0x63 */ u8 came;               // The row the last step came from, its top bit a loop back
                                      // (ModAnimStream_At), or MODANIMSTREAM_FRESH, _STARTED
} ModAnimStream; // size = 0x64

#endif
