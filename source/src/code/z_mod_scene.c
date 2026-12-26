/*
 * File: z_mod_scene.c
 * Description: Mod: the hand-off mailbox from one scene to the next, and the scene changes (see mod_scene.h)
 */

#include "global.h"
#include "mod_scene.h"
#include "mod_music.h"
#include "mod_foreign.h"

// Carried by the scene being left, not arrived yet
static u32 sCarried;
// Arrived with a scene start, not taken yet (global, and in no header, only so the play test can read it from the ELF,
// where IDO names no static: ModScene_Arrived is how the mod asks)
u32 gModSceneArrived;
// The values the first bits carry, and those that arrived. A bit's value is written only as that bit is carried, so the
// carried ones arrive whole: a bit not carried this time still has the value it arrived with
// A bit's place in them is the bit halved (bit 0 at 0, 1 at 1, 2 at 2, 3 at 4)
#define MOD_CARRY_SLOT(what) ((what) >> 1)
typedef struct ModCarryValues {
    s16 value[MOD_CARRY_SLOT(1 << (MOD_CARRY_VALUES - 1)) + 1];
} ModCarryValues;
static ModCarryValues sCarriedValues;
static ModCarryValues sArrivedValues;

void ModScene_Carry(u32 what) {
    sCarried |= what;
}

void ModScene_CarryValue(u32 what, s16 value) {
    sCarriedValues.value[MOD_CARRY_SLOT(what)] = value;
    sCarried |= what;
}

s32 ModScene_Arrived(u32 what) {
    return (gModSceneArrived & what) != 0;
}

s16 ModScene_ArrivedValue(u32 what) {
    return (gModSceneArrived & what) ? sArrivedValues.value[MOD_CARRY_SLOT(what)] : 0;
}

void ModScene_Done(u32 what) {
    gModSceneArrived &= ~what;
}

s32 ModScene_RedirectStart(PlayState* play, u16 entrance) {
    if (play->transitionTrigger != TRANS_TRIGGER_START) {
        return false;
    }
    play->nextEntrance = entrance;
    return true;
}

void ModScene_OnSceneStart(PlayState* play) {
    sArrivedValues = sCarriedValues;
    gModSceneArrived |= sCarried;
    sCarried = 0;
}

void ModScene_OnCycleReset(void) {
    sCarried = 0;
    gModSceneArrived = 0;
}

// ---------------------------------------------------------------------------------------------------------------------
// Changing scenes

void ModScene_Redirect(PlayState* play, u16 entrance, u8 transIn, u8 transOut) {
    play->nextEntrance = entrance;
    // To the entrance's own spawn, not a respawn's
    gSaveContext.respawnFlag = 0;
    play->transitionType = transOut;
    gSaveContext.nextTransitionType = transIn;
}

s32 ModScene_Go(PlayState* play, u16 entrance, u8 transIn, u8 transOut, s16 musicFade) {
    if ((play->transitionTrigger != TRANS_TRIGGER_OFF) || (play->transitionMode != TRANS_MODE_OFF)) {
        return false;
    }
    // Never into a scene of another game's piece that isn't in this ROM (mod_foreign.h)
    if (ModForeign_SceneAbsent(Entrance_GetSceneIdAbsolute(entrance))) {
        return false;
    }
    play->transitionTrigger = TRANS_TRIGGER_START;
    ModScene_Redirect(play, entrance, transIn, transOut);
    if (musicFade >= 0) {
        ModMusic_FadeOut(NA_BGM_DISABLED, musicFade);
    }
    return true;
}

void ModScene_EnterInstead(u16 entrance) {
    gSaveContext.save.entrance = entrance;
    // At the entrance's own spawn (never at a respawn point of the scene refused), on its first cutscene layer
    gSaveContext.respawnFlag = 0;
    gSaveContext.nextCutsceneIndex = 0xFFEF;
    gSaveContext.save.cutsceneIndex = 0;
}

s32 ModScene_SpawnPos(PlayState* play, s32 spawn, Vec3f* pos, s16* yaw) {
    ActorEntry* entry;

    // The scene's spawn list is kept only as Link's own entry in it: the list is found from that
    if ((play->linkActorEntry == NULL) || (play->setupEntranceList == NULL)) {
        return false;
    }
    entry = play->linkActorEntry - play->setupEntranceList[play->curSpawn].spawn + play->setupEntranceList[spawn].spawn;
    pos->x = entry->pos.x;
    pos->y = entry->pos.y;
    pos->z = entry->pos.z;
    if (yaw != NULL) {
        // As Actor_SpawnEntry reads a spawn's: degrees, in bits 7 to 15
        *yaw = (((entry->rot.y >> 7) & 0x1FF) << 16) / 360;
    }
    return true;
}
