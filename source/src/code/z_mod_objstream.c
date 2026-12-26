/*
 * File: z_mod_objstream.c
 * Description: Mod: an object of the game's streamed into a buffer of an actor's own (see mod_objstream.h)
 *
 * It keeps nothing of its own: every stream is an actor's, so its row in the lifecycle dispatcher has nothing to do.
 */

#include "global.h"
#include "zelda_arena.h"
#include "mod_objstream.h"
#include "mod_foreign.h"

size_t ModObjStream_Size(s16 objectId) {
    return gObjectTable[objectId].vromEnd - gObjectTable[objectId].vromStart;
}

s32 ModObjStream_MarginKept(void) {
    size_t largest;
    size_t freeBytes;
    size_t usedBytes;

    ZeldaArena_GetSizes(&largest, &freeBytes, &usedBytes);
    return largest >= MODOBJSTREAM_MARGIN;
}

/**
 * The object's buffer taken from the actors' heap and its DMA begun; with `margin`, only if the heap still has
 * MODOBJSTREAM_MARGIN in one free block once it's taken (ModObjStream_MarginKept: the buffer given straight back
 * otherwise, the heap as it was, before anything writes into it). Never an absent piece's object (its file the fill's
 * hole, zeros: mod_foreign.h): nothing taken or begun
 */
static s32 ModObjStream_Begin(ModObjStream* stream, s16 objectId, s32 margin) {
    RomFile* file = &gObjectTable[objectId];
    size_t size = ModObjStream_Size(objectId);

    if (ModForeign_ObjectAbsent(objectId)) {
        stream->noRoom = MODOBJSTREAM_NO_PIECE;
        return false;
    }
    stream->noRoom = 0;
    stream->buf = ZeldaArena_Malloc(size);
    if (stream->buf == NULL) {
        stream->noRoom = MODOBJSTREAM_NO_FIT;
        return false;
    }
    if (margin && !ModObjStream_MarginKept()) {
        ZeldaArena_Free(stream->buf);
        stream->buf = NULL;
        stream->noRoom = MODOBJSTREAM_NO_MARGIN;
        return false;
    }
    osCreateMesgQueue(&stream->queue, &stream->msg, 1);
    DmaMgr_RequestAsync(&stream->req, stream->buf, file->vromStart, size, 0, &stream->queue, NULL);
    stream->loading = true;
    return true;
}

s32 ModObjStream_Start(ModObjStream* stream, s16 objectId) {
    return ModObjStream_Begin(stream, objectId, false);
}

s32 ModObjStream_StartIfRoom(ModObjStream* stream, s16 objectId) {
    return ModObjStream_Begin(stream, objectId, true);
}

s32 ModObjStream_Ready(ModObjStream* stream) {
    if (stream->loading) {
        if (osRecvMesg(&stream->queue, NULL, OS_MESG_NOBLOCK) != 0) {
            return false;
        }
        // Its message is taken: never waited on again
        stream->loading = false;
    }
    return stream->buf != NULL;
}

void ModObjStream_Release(ModObjStream* stream, s32 drawn) {
    if (stream->loading) {
        // The buffer must not be freed while the DMA is still writing into it
        osRecvMesg(&stream->queue, NULL, OS_MESG_BLOCK);
        stream->loading = false;
    }
    ModObjStream_Update(stream);
    if (stream->buf != NULL) {
        if (drawn) {
            // Drawn last frame, and the RCP may still be running that frame's display list while this one updates:
            // freed at the start of the next update, by when the graph thread has waited for it
            stream->pendingFree = stream->buf;
        } else {
            ZeldaArena_Free(stream->buf);
        }
        stream->buf = NULL;
    }
}

void ModObjStream_Forget(ModObjStream* stream) {
    if (stream->loading) {
        osRecvMesg(&stream->queue, NULL, OS_MESG_BLOCK);
    }
    // Its buffers were the scene before's arena's, which is new now: nothing to free
    bzero(stream, sizeof(*stream));
}

void ModObjStream_Update(ModObjStream* stream) {
    if (stream->pendingFree != NULL) {
        ZeldaArena_Free(stream->pendingFree);
        stream->pendingFree = NULL;
    }
}
