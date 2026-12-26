/*
 * File: mod_anim_stream.inc.c
 * Description: Mod - the animation stream: rows of an animation streamed one a frame (see mod_anim_stream.h), an
 * overlay kit (phase 8)
 *
 * Its rows DMA'd one a frame into the caller's buffer from an uncompressed file of the ROM, no blend. Compiled into
 * En_Mod_Mario's overlay, its C file including global.h, then this file (#include "kit/mod_anim_stream.inc.c"). Static,
 * so two overlays that include it never define one symbol; UNUSED, so an actor that calls only some of them gets no
 * warning for the rest.
 *
 * Each row is read by a DMA waited on there and then (DmaMgr_RequestSync, 128 bytes: a few microseconds of the PI),
 * in the Step after its owner's update, so a draw never meets one in flight, a Destroy never frees under one, and the
 * caller's buffer (8-aligned, its cache lines' ends maybe shared with the caller's own fields, which nothing writes
 * while the update waits) is the row's as soon as the Step returns. No async DMA of its own: ModObjStream is the kit's
 * one (tools/check_kit_calls.py).
 */

#ifndef MOD_ANIM_STREAM_INC_C
#define MOD_ANIM_STREAM_INC_C

#include "mod_anim_stream.h"

static UNUSED void ModAnimStream_Init(ModAnimStream* s, uintptr_t rom, s16* row) {
    bzero(s, sizeof(*s));
    s->rom = rom;
    s->at = MODANIMSTREAM_NONE;
    s->row = row;
    s->came = MODANIMSTREAM_FRESH;
}

// Whether a row has been read at all (false before the first Play's Step)
static UNUSED s32 ModAnimStream_Ready(ModAnimStream* s) {
    return s->at != MODANIMSTREAM_NONE;
}

// Its owner's Destroy: nothing is ever in flight (each row's DMA is waited on), so only forgotten
static UNUSED void ModAnimStream_Stop(ModAnimStream* s) {
    s->at = MODANIMSTREAM_NONE;
}

/**
 * The animation whose head is at `at` in the file, from its start (`once`: held on its last frame and `done` then,
 * else looped to its loopStart), `speed` its rows a tick (MODANIMSTREAM_SPEED: the game's own rate played at 20 a
 * second). The one playing already: carried on, only its speed and once changed. Its head read now (a 16-byte DMA,
 * waited on); its first row read by the next Step
 */
static UNUSED void ModAnimStream_Play(ModAnimStream* s, u32 at, s32 once, f32 speed) {
    s->speed = speed;
    s->once = once;
    if (at == s->at) {
        return;
    }
    s->at = at;
    DmaMgr_RequestSync(&s->head, s->rom + at, sizeof(ModAnimStreamHead));
    if ((s->head.rows == 0) || (s->head.rowSize == 0)) {
        // (Never in a filled piece: its transform refuses an empty one)
        s->head.rows = 1;
    }
    s->frame = (s->head.start < s->head.rows) ? s->head.start : 0;
    s->done = false;
    s->came = MODANIMSTREAM_FRESH;
}

/**
 * A tick on (none the tick after a Play: its start frame is the first drawn): looped back to loopStart past its last
 * row, or held there and `done` when played once; then this frame's row read into the caller's buffer
 */
static UNUSED void ModAnimStream_Step(ModAnimStream* s) {
    s32 rows;
    s32 from;
    s32 wrapped = false;
    f32 loop;

    if (s->at == MODANIMSTREAM_NONE) {
        return;
    }
    rows = s->head.rows;
    from = (s32)s->frame;
    if (s->came == MODANIMSTREAM_FRESH) {
        from = -1;
    } else {
        s->frame += s->speed;
        if (s->frame >= rows) {
            if (s->once) {
                s->frame = rows - 1;
                s->done = true;
            } else {
                loop = rows - ((s->head.loopStart < rows) ? s->head.loopStart : 0);
                while (s->frame >= rows) {
                    s->frame -= loop;
                }
                wrapped = true;
            }
        }
        if (s->frame < 0.0f) {
            s->frame = 0.0f;
        }
    }
    // The frame it came from (ModAnimStream_At), the top bit a loop back
    s->came = (from < 0) ? MODANIMSTREAM_STARTED : ((from & 0x7F) | (wrapped ? 0x80 : 0));
    DmaMgr_RequestSync(s->row, s->rom + s->at + sizeof(ModAnimStreamHead) + s->head.rowSize * (s32)s->frame,
                       s->head.rowSize);
}

// Its row now (0 from its first), as the last Step left it
#define ModAnimStream_Row(s) ((s32)(s)->frame)

// Whether a once-played animation has ended (held on its last row)
static UNUSED s32 ModAnimStream_Done(ModAnimStream* s) {
    return s->done;
}

/**
 * Whether the last Step reached `frame` (a row, 0 its first): it passed it or landed on it, a loop's wrap counted
 * (a blow's frame, a footstep's). The first Step after a Play reaches its start frame
 */
static UNUSED s32 ModAnimStream_At(ModAnimStream* s, s32 frame) {
    s32 now = (s32)s->frame;
    s32 from;

    if (s->came == MODANIMSTREAM_FRESH) {
        return false;
    }
    if (s->came == MODANIMSTREAM_STARTED) {
        return frame == now;
    }
    from = s->came & 0x7F;
    if (s->came & 0x80) {
        return (frame > from) || (frame <= now);
    }
    return (frame > from) && (frame <= now);
}

#endif
