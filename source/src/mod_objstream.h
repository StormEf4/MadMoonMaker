#ifndef MOD_OBJSTREAM_H
#define MOD_OBJSTREAM_H

#include "ultra64.h"
#include "z64dma.h"

/**
 * Mod: an object of the game's streamed into a buffer of an actor's own (z_mod_objstream.c), so the actor can draw it
 * in any scene, whichever objects the scene loads, and the scene's object space is left alone. A streamed character
 * or creature uses this,
 * and gets the fixes of 12d09fc with it: the buffer is never freed under its DMA still writing, never while the frame
 * that drew it may still be read by the RCP, and a DMA whose message was taken is never waited on again.
 *
 * - ModObjStream_Start(stream, objectId): the object's DMA begins, into a buffer of the actor's own (the arena's).
 *   False, with nothing begun, when no free block holds it (`noRoom` MODOBJSTREAM_NO_FIT), or when it's the object of a
 *   piece of another game this ROM wasn't filled with (MODOBJSTREAM_NO_PIECE: its file is the fill's hole, zeros,
 *   mod_foreign.h), so nothing that streams (ModLook, the wear kit's looks) ever draws a hole.
 * - ModObjStream_StartIfRoom(stream, objectId): the same, for an object a player asks for and can be refused (a
 *   disguise's character): begun only if the actors' heap keeps MODOBJSTREAM_MARGIN in one free block beside it, what
 *   the game must still be able to bring into the moment (tools/mod_memory.py's MARGIN, the play test's floor). False,
 *   with nothing begun and the heap as it was, when it can't (`noRoom`: MODOBJSTREAM_NO_FIT when no block holds the
 *   object at all, MODOBJSTREAM_NO_MARGIN when one does but less than the margin would be left, the object taken and
 *   given straight back; MODOBJSTREAM_NO_PIECE as for a start): the caller refuses (the error sound), never a test of
 *   the heap of its own. An object that fits only by giving up the margin doesn't fit: the next thing the moment brings
 *   in (an attack's effect, an enemy) would find no block, the route's floor. An object a story needs (a boss's look,
 *   the Giants) uses ModObjStream_Start.
 * - ModObjStream_Ready(stream): whether it's in: asked every frame until it's true (never waits), then draw it from
 *   `buf` (gSegments[6] and segment 0x06 of the display lists).
 * - ModObjStream_Release(stream, drawn): it's let go of (waiting out a DMA still writing). If it was drawn last frame
 *   (`drawn`), its buffer is freed at the next ModObjStream_Update instead of now.
 * - ModObjStream_Update(stream): from the start of the actor's update, every frame: a buffer let go of while drawn is
 *   freed (the graph thread has waited for last frame's display list by then).
 * - ModObjStream_Destroy(stream): from Destroy: everything freed now, a DMA still writing waited out first.
 * - ModObjStream_Size(objectId): the bytes its buffer takes (what ModBoss_RoomForActor is told it'll allocate).
 * - ModObjStream_MarginKept(): whether the actors' heap has MODOBJSTREAM_MARGIN in one free block now: the margin rule's
 *   one home, which StartIfRoom asks once its buffer is taken, and so does anything else a player brings in that can be
 *   refused (the item registry's icons outside the pause menu, ModItem_IconTex: taken, asked, given straight back).
 *
 * The struct is the actor's own (zeroed with it), so there's nothing for a scene start or the time stop to do (a time
 * stop freezes the actor's update, and with it the polls). A module of the code segment may keep one in its own state
 * for what it draws in the scene (a moon's scar): polled (Ready, Release, Update) from its row's frameWorld (still in
 * stopped time, as an actor's update is), its "drawn last frame" kept as an actor keeps it, and at its row's
 * onSceneStart. The wear kit's looks (what's worn on Link: mod_wear.h) are polled from its row's frameInput instead,
 * which runs in stopped time too: Link is drawn while time is stopped, so what he wears is kept, let go of and started
 * then as well (a look asked at a press is started there and then, ModWear_Start). Either way, at onSceneStart:
 * - ModObjStream_Forget(stream): its buffer went with the scene before (the actors' arena is new at every scene), so
 *   it's forgotten, never freed (a DMA still writing is waited out first). Started again in the new scene if it's
 *   wanted there.
 *
 * Several looks of an actor's, each with a skeleton set up once it's in (a boss's looks by phase), are the look kit's
 * (ModLook, mod_look.h, the overlay kit src/kit/mod_look.inc.c), never a hand-written set of streams and bits.
 */
typedef struct ModObjStream {
    void* buf;         // The object, once Ready (NULL: none)
    void* pendingFree; // A buffer let go of while it was drawn: freed at the next ModObjStream_Update
    DmaRequest req;
    OSMesgQueue queue;
    OSMesg msg;
    u8 loading;        // Its DMA is still writing into `buf` (its message not taken yet)
    u8 noRoom;         // Why the last start found no room for it, MODOBJSTREAM_NO_* (0: it had room; until the next
                       // start: the play test reads it)
} ModObjStream;

// What ModObjStream_StartIfRoom keeps in one free block of the actors' heap beside the object (tools/mod_memory.py's
// MARGIN: its check holds the two the same)
#define MODOBJSTREAM_MARGIN (64 * 1024)

// ModObjStream.noRoom: no free block holds the object; one does, but less than MODOBJSTREAM_MARGIN would be left in
// one block (ModObjStream_StartIfRoom's own refusal); the object is an absent piece's (ModForeign_ObjectAbsent), never
// streamed whatever the room
#define MODOBJSTREAM_NO_FIT 1
#define MODOBJSTREAM_NO_MARGIN 2
#define MODOBJSTREAM_NO_PIECE 3

s32 ModObjStream_Start(ModObjStream* stream, s16 objectId);
s32 ModObjStream_StartIfRoom(ModObjStream* stream, s16 objectId);
s32 ModObjStream_MarginKept(void);
s32 ModObjStream_Ready(ModObjStream* stream);
void ModObjStream_Release(ModObjStream* stream, s32 drawn);
void ModObjStream_Update(ModObjStream* stream);
size_t ModObjStream_Size(s16 objectId);
void ModObjStream_Forget(ModObjStream* stream);
#define ModObjStream_Destroy(stream) ModObjStream_Release(stream, false)

#endif
