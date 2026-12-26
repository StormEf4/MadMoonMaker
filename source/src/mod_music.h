#ifndef MOD_MUSIC_H
#define MOD_MUSIC_H

#include "ultra64.h"

struct PlayState;
struct Player;

/**
 * Mod: the music arbiter. A song of the mod's that takes the main music over, in place of the scene's own, goes
 * through here, so two features never fight over it: each is an owner, and the owners have an order and say what the
 * arbiter does for them (sOwners, z_mod_music.c).
 *
 * - ModMusic_Want(owner, seqId): `owner` wants `seqId` as the main music. Called every frame it should play, from a
 *   module's frameInput (rows above the `music` row in sModules: its own frameInput, which comes after theirs, looks
 *   at the wants), and from a module's onSceneStart for a new scene's first music. Of the owners that want it, the
 *   highest priority has it.
 * - ModMusic_Play(owner, seqId): the owner's song starts now, at a moment of its own (a cue in a cutscene, the end of
 *   one): whoever wants the music, the next look decides who keeps it. Never SEQCMD_PLAY_SEQUENCE on the main music by
 *   hand (tools/check_kit_calls.py). ModMusic_PlayFade(owner, seqId, fadeIn): the same, faded in over `fadeIn` frames.
 *   A cutscene's cue that no one wants after it (the prologue's songs, the first boss's town, the Salesman's dance) is
 *   MODMUSIC_OWNER_CUE's (below): played and left to the scene.
 *
 * - ModMusic_Want(owner, NA_BGM_DISABLED) (ModMusic_WantSilence): `owner` wants no main music at all (a burned town, a
 *   cutscene's hush). While it has the music, whatever plays on the main music is faded out (MODMUSIC_SILENCE_FADE
 *   frames), every frame, so the scene's own music, the time of day's and a song left playing never come back under
 *   it; an owner above it (a boss's theme, a dance) still has its song.
 * - ModMusic_FadeOut(seqId, frames): the main music faded out over `frames` if it's `seqId` (NA_BGM_DISABLED: whatever
 *   it is), as a song's owner is done with it (the Giants' theme once they've stopped, the music as a scene change's
 *   fade begins: ModScene_Go). Nothing puts it back but a want: an owner with MODMUSIC_KEEP stops wanting it first.
 *   True when it was playing and is fading.
 * - ModMusic_Fanfare(seqId) and ModMusic_StopFanfare(): a fanfare over the main music (an item's, a win's; the game's
 *   own fanfare player, which hands the main music back by itself), and the fanfare cut off. Never Audio_PlayFanfare or
 *   SEQCMD_STOP_SEQUENCE on the main music or the fanfares by hand.
 *
 * What the arbiter does with the wants, by each owner's flags:
 * - MODMUSIC_HOLD_TIME: while it wants the music, the scene's time-of-day music is kept away (envCtx.timeSeqState at
 *   TIMESEQ_REQUEST, the state of the game's own forced songs: no change at dawn or dusk, no Final Hours), every
 *   frame, even while a higher owner has the music;
 * - MODMUSIC_KEEP: a kept song. MODMUSIC_KEEP_WAIT frames after it starts, while it has the music, it's put back (at
 *   full volume) whenever something else has the main music player, but not while a scene change is on (its
 *   fade-out is left to fade). ModMusic_Play starts it at full volume too. At a scene start that it's no longer
 *   wanted at, it stops (or a boss's theme that would hand the music back to it), and the new scene starts its own
 *   music, even the one the song drowned out;
 * - MODMUSIC_FADE_ON_RELEASE: the first look it no longer wants the music, its song is faded out
 *   (MODMUSIC_RELEASE_FADE frames) if it's still playing: a song that's only for as long as something lasts (the
 *   Salesman's dance), left to no one when it's over;
 * - at a scene start, the owner that has the music starts the scene with its song in place of the scene's own
 *   (gSaveContext.forcedSeqId, which also keeps the time-of-day music away for the visit), unless it's playing
 *   already; with MODMUSIC_FROM_THE_TOP, even then, from the top. A silence starts nothing: the scene's own music is
 *   faded out from its first frame.
 *
 * A boss's theme is an owner too, the highest: the boss kit wants it while one plays (ModBoss_ThemePlaying, from its
 * frameInput), and starts, ends and hands it back itself (ModBoss_PlayTheme, its ends, mod_boss_show.h), so no song
 * here is put back over it.
 *
 * Wants last until the next look (each frame's, or a scene start's); a cycle reset or a loaded file forgets them. The
 * looks run from frameInput, so in stopped time too, as the music always has.
 */

// Who wants the main music. Each has a priority and flags in sOwners (z_mod_music.c): that, not this order, decides
typedef enum ModMusicOwner {
    MODMUSIC_OWNER_NONE,
    MODMUSIC_OWNER_BOSS_THEME,
    MODMUSIC_OWNER_MAX
} ModMusicOwner;

// A cutscene's cue (the prologue's songs, the first boss's town, the Salesman's dance): played once with ModMusic_Play,
// never wanted, never kept, the scene's own music again at the next scene. The arbiter's row for no one, which no want
// can name: a row of its own would cost the code segment its loops over one more owner (about 140 bytes under IDO)
#define MODMUSIC_OWNER_CUE MODMUSIC_OWNER_NONE

// What the arbiter does for an owner (sOwners)
#define MODMUSIC_HOLD_TIME (1 << 0)    // The time-of-day music kept away while it's wanted
#define MODMUSIC_KEEP (1 << 1)         // Put back if lost, stopped when it's no longer wanted at a scene start
#define MODMUSIC_FROM_THE_TOP (1 << 2) // A scene start plays it from the top, even when it's playing already
#define MODMUSIC_FADE_ON_RELEASE (1 << 3) // Faded out the first look it's no longer wanted, if it's still playing

// Frames after a kept song starts before it's looked at again
#define MODMUSIC_KEEP_WAIT 60
// Frames a silence fades the main music out over, and a released song (MODMUSIC_FADE_ON_RELEASE)
#define MODMUSIC_SILENCE_FADE 20
#define MODMUSIC_RELEASE_FADE 40

void ModMusic_Want(s32 owner, u16 seqId);
#define ModMusic_WantSilence(owner) ModMusic_Want(owner, NA_BGM_DISABLED)
void ModMusic_PlayFade(s32 owner, u16 seqId, u8 fadeIn);
#define ModMusic_Play(owner, seqId) ModMusic_PlayFade(owner, seqId, 0)
s32 ModMusic_FadeOut(u16 seqId, u8 frames);
// (The game's fanfare player, named here so the arbiter is where the music is decided: tools/check_kit_calls.py)
#define ModMusic_Fanfare(seqId) Audio_PlayFanfare(seqId)
#define ModMusic_StopFanfare() SEQCMD_STOP_SEQUENCE(SEQ_PLAYER_FANFARE, 0)

/**
 * A sound held for a time (ModSfx_PlayFor, z_mod_music.c): a sound of the game's that loops until it's stopped (a
 * shimmer, a beam's hum: check_sfx.looping_sfx), played with no position for `frames` frames and then stopped. The
 * frames count only while time moves (a time stop holds it, as it holds everything else), and a scene change stops it.
 * Played again before it's over, it plays on from then for `frames`. Up to MODSFX_HELD at once: past that it isn't
 * played. Never Audio_PlaySfx of a looping sound with no stop (tools/check_kit_calls.py).
 */
#define MODSFX_HELD 4

void ModSfx_PlayFor(u16 sfxId, u16 frames);

// The dispatcher's (z_mod_hooks.c): the scene start's look, every frame's look, and the cycle forgotten; the held sounds
// counted while time moves
void ModMusic_OnSceneStart(struct PlayState* play);
void ModMusic_OnCycleReset(void);
void ModMusic_Update(struct PlayState* play, struct Player* player, void* input);
void ModSfx_UpdateWorld(struct PlayState* play, struct Player* player);

#endif
