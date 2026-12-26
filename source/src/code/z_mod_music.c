/*
 * File: z_mod_music.c
 * Description: Mod: the music arbiter, and the sounds held for a time (see mod_music.h)
 */

#include "global.h"
#include "libc/assert.h"
#include "mod_music.h"
#include "mod_boss.h"

typedef struct ModMusicOwnerInfo {
    u8 priority; // Of the owners that want the music, the highest has it
    u8 flags;    // MODMUSIC_*
} ModMusicOwnerInfo;

// What an owner is, for its reader (tools/kit.py list music): not in the build
#define MODMUSIC_WHAT(what)

/**
 * Every owner, its priority and what the arbiter does for it: of the owners that want the music, the highest has it.
 * A mod's owner is a line here and one in ModMusicOwner (mod_music.h), in the same place
 */
static const ModMusicOwnerInfo sOwners[] = {
    /* MODMUSIC_OWNER_NONE */ { 0, 0 MODMUSIC_WHAT("no one") },
    // While a boss's theme plays (the boss kit's: it starts, ends and hands it back itself)
    /* MODMUSIC_OWNER_BOSS_THEME */ { 5, 0 MODMUSIC_WHAT("a boss's theme (the boss kit's)") },
};

// A line for every owner, in the enum's order, and a bit each
static_assert(ARRAY_COUNT(sOwners) == MODMUSIC_OWNER_MAX, "sOwners needs a line for every ModMusicOwner");
static_assert(MODMUSIC_OWNER_MAX <= 32, "ModMusicOwner is a bit of a u32");

// Who wants the music since the last look, and who wanted it at the last look (a bit each); the song each wanted last
static u32 sWanted;
static u32 sWantedBefore;
static u16 sWantSeq[MODMUSIC_OWNER_MAX];
// A kept song's frames before it's looked at again
static u8 sWait[MODMUSIC_OWNER_MAX];

void ModMusic_Want(s32 owner, u16 seqId) {
    if ((owner > MODMUSIC_OWNER_NONE) && (owner < MODMUSIC_OWNER_MAX)) {
        sWanted |= 1 << owner;
        sWantSeq[owner] = seqId;
    }
}

void ModMusic_PlayFade(s32 owner, u16 seqId, u8 fadeIn) {
    if (sOwners[owner].flags & MODMUSIC_KEEP) {
        sWait[owner] = MODMUSIC_KEEP_WAIT;
        Audio_SetMainBgmVolume(0x7F, 0);
    }
    SEQCMD_PLAY_SEQUENCE(SEQ_PLAYER_BGM_MAIN, fadeIn, seqId);
}

s32 ModMusic_FadeOut(u16 seqId, u8 frames) {
    u16 active = AudioSeq_GetActiveSeqId(SEQ_PLAYER_BGM_MAIN);

    if ((active != NA_BGM_DISABLED) && ((seqId == NA_BGM_DISABLED) || ((active & 0xFF) == (seqId & 0xFF)))) {
        SEQCMD_STOP_SEQUENCE(SEQ_PLAYER_BGM_MAIN, frames);
        return true;
    }
    return false;
}

/**
 * The owner that has the music: the highest priority that wants it (MODMUSIC_OWNER_NONE: no one)
 */
static s32 ModMusic_Winner(void) {
    s32 winner = MODMUSIC_OWNER_NONE;
    s32 owner;

    for (owner = MODMUSIC_OWNER_NONE + 1; owner < MODMUSIC_OWNER_MAX; owner++) {
        if ((sWanted & (1 << owner)) && (sOwners[owner].priority > sOwners[winner].priority)) {
            winner = owner;
        }
    }
    return winner;
}

/**
 * Whether the main music player has `owner`'s song
 */
static s32 ModMusic_Playing(s32 owner) {
    return (AudioSeq_GetActiveSeqId(SEQ_PLAYER_BGM_MAIN) & 0xFF) == (sWantSeq[owner] & 0xFF);
}

/**
 * The look is done: what was wanted is the last look's, and the next look's wants start afresh
 */
static void ModMusic_EndLook(void) {
    sWantedBefore = sWanted;
    sWanted = 0;
}

// ---------------------------------------------------------------------------------------------------------------------
// Sounds held for a time

// Each held sound and the frames it has left (0: a free line)
static u16 sHeldSfx[MODSFX_HELD];
static u16 sHeldFrames[MODSFX_HELD];

void ModSfx_PlayFor(u16 sfxId, u16 frames) {
    s32 i;
    s32 line = -1;

    // Its own line if it's held already, else the last free one
    for (i = 0; i < MODSFX_HELD; i++) {
        if (sHeldFrames[i] == 0) {
            line = i;
        } else if (sHeldSfx[i] == sfxId) {
            line = i;
            break;
        }
    }
    if (line >= 0) {
        sHeldSfx[line] = sfxId;
        sHeldFrames[line] = frames;
        Audio_PlaySfx(sfxId);
    }
}

/**
 * Every frame time moves: a held sound whose frames are up is stopped (`all`: every one, at once)
 */
static void ModSfx_Count(s32 all) {
    s32 i;

    for (i = 0; i < MODSFX_HELD; i++) {
        if ((sHeldFrames[i] != 0) && (all || (--sHeldFrames[i] == 0))) {
            sHeldFrames[i] = 0;
            AudioSfx_StopById(sHeldSfx[i]);
        }
    }
}

void ModSfx_UpdateWorld(PlayState* play, Player* player) {
    ModSfx_Count(false);
}

// ---------------------------------------------------------------------------------------------------------------------
// The looks

/**
 * A new scene (the dispatcher's last row, so every module has said what it wants for it)
 */
void ModMusic_OnSceneStart(PlayState* play) {
    s32 winner = ModMusic_Winner();
    s32 owner;

    // The scene before's held sounds go with it
    ModSfx_Count(true);

    for (owner = MODMUSIC_OWNER_NONE + 1; owner < MODMUSIC_OWNER_MAX; owner++) {
        sWait[owner] = 0;
        if ((sOwners[owner].flags & MODMUSIC_KEEP) && (sWantedBefore & (1 << owner)) && !(sWanted & (1 << owner))) {
            // A kept song not wanted here: it stops (or a boss's theme that would hand the music back to it), and the
            // scene's own music starts, even the one it drowned out
            if (ModMusic_Playing(owner) || ModBoss_ThemePlaying()) {
                SEQCMD_STOP_SEQUENCE(SEQ_PLAYER_BGM_MAIN, 0);
            }
            gSaveContext.seqId = (u8)NA_BGM_DISABLED;
        }
    }
    if ((winner != MODMUSIC_OWNER_NONE) && (sWantSeq[winner] != NA_BGM_DISABLED) &&
        ((sOwners[winner].flags & MODMUSIC_FROM_THE_TOP) || !ModMusic_Playing(winner))) {
        // Played by the scene in place of its own music
        gSaveContext.forcedSeqId = sWantSeq[winner];
    }
    ModMusic_EndLook();
}

void ModMusic_OnCycleReset(void) {
    sWanted = sWantedBefore = 0;
}

/**
 * Every frame, from Player's update (the dispatcher's last row's frameInput, after every want), in stopped time too
 */
void ModMusic_Update(PlayState* play, Player* player, void* input) {
    s32 winner = ModMusic_Winner();
    s32 owner;

    for (owner = MODMUSIC_OWNER_NONE + 1; owner < MODMUSIC_OWNER_MAX; owner++) {
        if (!(sWanted & (1 << owner))) {
            // Let go of since the last look: a song only for as long as it was wanted fades out
            if ((sOwners[owner].flags & MODMUSIC_FADE_ON_RELEASE) && (sWantedBefore & (1 << owner)) &&
                ModMusic_Playing(owner)) {
                SEQCMD_STOP_SEQUENCE(SEQ_PLAYER_BGM_MAIN, MODMUSIC_RELEASE_FADE);
            }
            continue;
        }
        if (sOwners[owner].flags & MODMUSIC_HOLD_TIME) {
            play->envCtx.timeSeqState = TIMESEQ_REQUEST;
        }
        if (sOwners[owner].flags & MODMUSIC_KEEP) {
            if (sWait[owner] > 0) {
                sWait[owner]--;
            } else if ((owner == winner) && (play->transitionTrigger == TRANS_TRIGGER_OFF) &&
                       (play->transitionMode == TRANS_MODE_OFF) && !ModMusic_Playing(owner)) {
                ModMusic_Play(owner, sWantSeq[owner]);
            }
        }
    }
    // A silence has the music: whatever plays goes
    if (sWantSeq[winner] == NA_BGM_DISABLED) {
        ModMusic_FadeOut(NA_BGM_DISABLED, MODMUSIC_SILENCE_FADE);
    }
    ModMusic_EndLook();
}
