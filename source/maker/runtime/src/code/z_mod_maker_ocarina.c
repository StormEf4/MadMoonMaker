/*
 * File: z_mod_maker_ocarina.c
 * Description: Mod: Ocarina of Time's creatures by their own code (see mod_maker_ocarina.h): their rows of the actor
 * table, the way to the host's functions, and which blows are the host's to judge.
 *
 * Part of the code segment because their code calls the host through a place that never moves (gModMakerOcarinaCalls),
 * and the game's own actor and collision code asks here. What they call is the host's overlay, in memory only in a scene
 * with one of them.
 */

#include "global.h"
#include "mod_actor.h"
#include "mod_boss_spawn.h"
#include "mod_maker_ocarina.h"

typedef char sModMakerOcarinaRecSize[(sizeof(ModMakerOcarinaRec) == 0x20) ? 1 : -1];
typedef char sModMakerOcarinaDataSize[(sizeof(ModMakerOcarinaData) == 0x4C0) ? 1 : -1];
typedef char sModMakerOcarinaSaveSize[(sizeof(ModMakerOcarinaSave) == sizeof(gSaveContext.ocarina)) ? 1 : -1];
typedef char sModMakerOcarinaSlots[(ACTOR_MAKER_OCARINA_LAST == ACTOR_MAKER_OCARINA_0 + MOD_MAKER_OCARINA_SLOTS - 1)
                                       ? 1
                                       : -1];

// The file table's row a VROM is in (src/boot/z_std_dma.c's, not in z64dma.h)
DmaEntry* DmaMgr_FindDmaEntry(uintptr_t vrom);

u32 gModMakerOcarinaCalls[MOD_MAKER_OCARINA_CALL_MAX][2];
ModMakerOcarina gModMakerOcarina;

#define MIPS_JR_RA 0x03E00008 // jr $ra
#define MIPS_NOP 0

void ModMakerOcarina_Read(void) {
    ModMakerOcarinaRec rec;
    ActorOverlay* row;
    DmaEntry* dma;
    u32 mark;
    s32 i;

    for (i = 0; (i < ModMaker_Count(MOD_MAKER_TABLE_OCARINA)) && (i < MOD_MAKER_OCARINA_SLOTS); i++) {
        if (!ModMaker_Record(MOD_MAKER_TABLE_OCARINA, i, &rec, sizeof(ModMakerOcarinaRec)) ||
            !ModMaker_Read(&mark, rec.markAt, sizeof(mark)) || (mark != rec.mark) || (mark == 0)) {
            continue; // (no Ocarina ROM: there's no such actor)
        }
        dma = DmaMgr_FindDmaEntry(rec.file.vromStart);
        if ((dma == NULL) || (rec.file.vromEnd > dma->file.vromEnd) || (dma->romEnd != 0)) {
            continue;
        }
        gModMakerOcarina.data = dma->file.vromStart;
        row = &gActorOverlayTable[ACTOR_MAKER_OCARINA_0 + i];
        row->file.vromStart = rec.file.vromStart;
        row->file.vromEnd = rec.file.vromEnd;
        row->vramStart = (void*)rec.vramStart;
        row->vramEnd = (void*)rec.vramEnd;
        row->profile = (ActorProfile*)rec.profile;
        if (rec.part) {
            gModMakerOcarina.part = ACTOR_MAKER_OCARINA_0 + i;
        }
    }
}

void ModMakerOcarina_OnSceneStart(PlayState* play) {
    s32 i;

    gModMakerOcarina.host = NULL;
    gModMakerOcarina.missed = false;
    for (i = 0; i < MOD_MAKER_OCARINA_CALL_MAX; i++) {
        gModMakerOcarinaCalls[i][0] = MIPS_JR_RA;
        gModMakerOcarinaCalls[i][1] = MIPS_NOP;
    }
    osWritebackDCache(gModMakerOcarinaCalls, sizeof(gModMakerOcarinaCalls));
    osInvalICache(gModMakerOcarinaCalls, sizeof(gModMakerOcarinaCalls));
}

s32 ModMakerOcarina_MayLoad(ActorContext* actorCtx, s32 index) {
    PlayState* play = (PlayState*)((u8*)actorCtx - offsetof(PlayState, actorCtx));

    if ((u32)(index - ACTOR_MAKER_OCARINA_0) >= MOD_MAKER_OCARINA_SLOTS) {
        return true;
    }
    if (gModMakerOcarina.host == NULL) {
        ModActor_Spawn(play, NULL, ACTOR_EN_MAKER_OCARINA, &gZeroVec3f, 0, 0, MOD_SPAWN_ALL_ROOMS);
    }
    MOD_MAKER_OCARINA_ROOM(play) = play->roomCtx.curRoom.num; // (a boss's Init asks it, before the host's next Update)
    if (gModMakerOcarina.host == NULL) { // (its Init's: with nothing of theirs in, or no room for it, none can come)
        gModMakerOcarina.missed = true;
    }
    return !gModMakerOcarina.missed;
}

void ModMakerOcarina_UpdateWorld(PlayState* play, Player* player) {
    s8 room = play->roomCtx.curRoom.num;

    if (!gModMakerOcarina.missed) {
        return;
    }
    gModMakerOcarina.missed = false;
    // (the game clears a room as its last enemy goes: Actor_Delete)
    if ((room >= 0) && (room < 32) && (play->actorCtx.actorLists[ACTORCAT_ENEMY].first == NULL) &&
        (play->actorCtx.actorLists[ACTORCAT_BOSS].first == NULL)) {
        Flags_SetClearTemp(play, room);
    }
}

s32 ModMakerOcarina_Strikes(PlayState* play, void* colChkCtx, void* atCol, void* acCol, void* vs) {
    if ((gModMakerOcarina.host == NULL) || !ModMakerOcarina_Is(((Collider*)acCol)->actor) ||
        ModMakerOcarina_Is(((Collider*)atCol)->actor)) {
        return false;
    }
    gModMakerOcarina.strikes(play, colChkCtx, atCol, acCol, vs);
    return true;
}

s32 ModMakerOcarina_Hurts(PlayState* play, void* col, void* elem) {
    if ((gModMakerOcarina.host == NULL) || !ModMakerOcarina_Is(((Collider*)col)->actor)) {
        return false;
    }
    gModMakerOcarina.hurts(play, col, elem);
    return true;
}
