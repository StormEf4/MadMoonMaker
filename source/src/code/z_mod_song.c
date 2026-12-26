/*
 * File: z_mod_song.c
 * Description: Mod - ocarina songs of the mod's own (see mod_song.h): the registry (a line each in mod_songs.def), the
 * listener in free play, what a song does once it's played, and teaching one
 *
 * Part of the game's code segment because the message system calls it as Link plays (through the lifecycle
 * dispatcher's ModHooks_Ocarina), and every actor that teaches a song or listens for one asks it.
 */

#include "global.h"
#include "libc/assert.h"
#include "mod_song.h"
#include "mod_ability.h"
#include "mod_boss.h"
#include "mod_dev.h"
#include "mod_flags.h"
#include "mod_foreign.h"
#include "mod_link.h"
#include "mod_scene.h"
#include "mod_scene_names.h"
#include "mod_hooks.h"
#include "mod_body.h"

// The game's own buffer of free play's last eight notes (code_8019AF00.c: the pitches it checks its own songs against,
// the latest at [pos - 1]), the pitch of each button (by OCARINA_BTN_*), its playback's song, which a teaching melody's
// notes take the place of, and whether the ocarina reads the pad and checks for songs (both cleared when the game hears
// one of its own: the last note rings on, and no press plays another)
extern u8 sCurOcarinaSongWithoutMusicStaff[8];
extern u8 sOcarinaWithoutMusicStaffPos;
extern u8 sButtonToPitchMap[5];
extern OcarinaNote* sPlaybackSong;
extern u8 sIsOcarinaInputEnabled;
extern u32 sOcarinaFlags;

typedef struct ModSong {
    const char* notes;               // Its buttons: A v > < ^
    u16 learned;                     // Its place flag (MOD_PLACE_FLAG_*), or MODSONG_KNOWN
    u16 entrance;                    // MODSONG_WARP's
    u8 does;                         // ModSongDoes
    u8 instrument;                   // MODSONG_OCARINA, or the OCARINA_INSTRUMENT_* whose free play it's heard in
    void (*onSong)(PlayState* play); // MODSONG_MODULE's
} ModSong;

// The lines of mod_songs.def, in their order
static const ModSong sSongs[] = {
#define MOD_SONG(song, title, notes, instrument, learned, fight, can, does, entrance, onSong) \
    { notes, learned, entrance, does, instrument, onSong },
#include "mod_songs.def"
#undef MOD_SONG
    { "", MODSONG_KNOWN, 0, MODSONG_NOTE, MODSONG_OCARINA, NULL }, // (Not a song: C89 wants the table to hold one line)
};
#define MOD_SONG_COUNT (MOD_SONG_ID_LIST_END - MOD_SONG_FIRST)

// A song of the game's taken (mod_game_songs.def)
typedef struct ModGameSong {
    s16 scene;                         // SCENE_*, or MODSONG_ANY_SCENE
    u16 text;                          // MODSONG_REFUSE's box (0: the game's own)
    u16 entrance;                      // MODSONG_WARP's
    u8 song;                           // OCARINA_SONG_*
    u8 does;                           // ModSongDoes
    s32 (*when)(PlayState* play);      // Must hold too (NULL: always)
    void (*onSong)(PlayState* play);   // MODSONG_MODULE's
} ModGameSong; // size = 0x10

// The lines of mod_game_songs.def, in their order
static const ModGameSong sGameSongs[] = {
#define MOD_GAME_SONG(name, song, scene, when, does, text, entrance, onSong, fight) \
    { scene, text, entrance, song, does, when, onSong },
#include "mod_game_songs.def"
#undef MOD_GAME_SONG
    { MODSONG_ANY_SCENE, 0, 0, 0xFF, MODSONG_NOTE, NULL, NULL }, // (Not a line: C89 wants the table to hold one line)
};

static_assert(MOD_SONG_COUNT <= MOD_SONG_MAX, "mod_songs.def has more songs than the kit's note keeps (MOD_SONG_MAX)");

// The longest song: free play keeps the last eight notes
#define MODSONG_NOTES_MAX 8

// What a song does waits for Link free of the ocarina (its box gone, its camera back), alive, and no scene change on
#define MODSONG_DOES_NEEDS (MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT | MOD_LINK_ALIVE | MOD_LINK_NO_TRANSITION)
// A teaching melody plays while a talk or a text box is up: Link can't take his own ocarina out then
#define MODSONG_MELODY_ENDS (MOD_LINK_NOT_TALKING | MOD_LINK_NO_TEXT)

// The song heard, until it's done what its line says (0: none)
static u8 sPlayed;
// A game song's WARP or MODULE line taken, until it's done what it says (its place plus 1; 0: none)
static u8 sGameSongLine;
// Its last note ringing on, until its box has gone (the ocarina's sound is then turned off)
static u8 sRinging;
// A song heard inside a song the game writes as it runs, held while that one could still be played (see
// ModSong_InsideRuntimeSong): the playing staff's place when it was heard, and the frames since with no new note
static u8 sHeldPos;
static u8 sHeldWait;
// A teaching melody is playing (the ocarina's sound is on for it), or a hummed one (sHumming too: it doesn't end with
// the talk, there being none)
static u8 sTeaching;
static u8 sHumming;
// Free play on another instrument (ModSong_OpenFreePlay): whose it is (NULL: none up), its instrument, the playing
// staff's place at its last note, and its notes so far
static Actor* sFreePlayOwner;
static u8 sFreePlayInstrument;
static u8 sFreePlayPos;
static u8 sFreePlayNotes;
// The teaching melody, written as the game's own songs are (code_8019AF00.c's sOcarinaSongNotes: pitch, length in the
// audio's frames, volume, vibrato, bend, B-flat's side), a rest between two notes the same: a line's notes and their
// rests, the end, and an entry before them all (the playback reads the one before the note it plays)
static OcarinaNote sMelody[1 + 2 * MODSONG_NOTES_MAX + 1];

s32 ModSong_IsModSong(s32 song) {
    return (song >= MOD_SONG_FIRST) && (song < MOD_SONG_ID_LIST_END);
}

static const ModSong* ModSong_Line(s32 song) {
    return ModSong_IsModSong(song) ? &sSongs[song - MOD_SONG_FIRST] : NULL;
}

s32 ModSong_Learned(PlayState* play, s32 song) {
    const ModSong* line = ModSong_Line(song);
    ModBossFlag flag;

    if (line == NULL) {
        return false;
    }
    // Known from the start, or every song while the developer kit's All songs is on (its flag left as it is)
    if ((line->learned == MODSONG_KNOWN) || ModDev_On(MOD_DEV_ALL_SONGS)) {
        return true;
    }
    flag.kind = MOD_FLAG_SAVED;
    flag.id = line->learned;
    return ModFlag_Get(play, &flag);
}

// The pitch the game plays for a button (code_8019AF00.c's sButtonToPitchMap), by its letter in a line's notes
static u8 ModSong_Pitch(char note) {
    switch (note) {
        case 'A':
            return OCARINA_PITCH_D4;
        case 'v':
            return OCARINA_PITCH_F4;
        case '>':
            return OCARINA_PITCH_A4;
        case '<':
            return OCARINA_PITCH_B4;
        case '^':
            return OCARINA_PITCH_D5;
        default:
            return OCARINA_PITCH_NONE;
    }
}

static s32 ModSong_Length(const char* notes) {
    s32 n = 0;

    while ((notes[n] != '\0') && (n < MODSONG_NOTES_MAX)) {
        n++;
    }
    return n;
}

/**
 * Whether free play's last notes are `notes`: as the game checks each of its own songs (the last numButtons pitches of
 * its buffer against the buttons' pitches)
 */
static s32 ModSong_Heard(const char* notes) {
    s32 n = ModSong_Length(notes);
    s32 i;

    if ((n == 0) || (sOcarinaWithoutMusicStaffPos < n)) {
        return false;
    }
    for (i = 0; i < n; i++) {
        if (sCurOcarinaSongWithoutMusicStaff[sOcarinaWithoutMusicStaffPos - n + i] != ModSong_Pitch(notes[i])) {
            return false;
        }
    }
    return true;
}

// How long a song heard inside a song the game writes as it runs waits for its next note: about a second
#define MODSONG_HOLD_FRAMES 20

/**
 * Whether the notes of a song just heard (n of them, the buffer's last) could still be the start of a song the game
 * writes as it runs and checks in this free play: the scarecrow's (Link's own eight notes) or the Termina Field wall's
 * (eight random notes or one of Ocarina of Time's). tools/check_songs.py can't know those, and the game keeps only its
 * own songs out of them, so a line's notes may be inside one: the buffer's last k notes (k at least n, fewer than the
 * song's) are its first k, and the song would be heard on a later note
 */
static s32 ModSong_InsideRuntimeSong(PlayState* play, s32 n) {
    const OcarinaSongButtons* game;
    s32 index;
    s32 k;
    s32 i;

    for (index = OCARINA_SONG_SCARECROW_SPAWN; index <= OCARINA_SONG_TERMINA_WALL; index++) {
        game = &gOcarinaSongButtons[index];
        if (!(play->msgCtx.ocarinaAvailableSongs & (1 << index))) {
            continue;
        }
        for (k = n; (k < game->numButtons) && (k <= sOcarinaWithoutMusicStaffPos); k++) {
            for (i = 0; i < k; i++) {
                if (sCurOcarinaSongWithoutMusicStaff[sOcarinaWithoutMusicStaffPos - k + i] !=
                    sButtonToPitchMap[game->buttonIndex[i]]) {
                    break;
                }
            }
            if (i == k) {
                return true;
            }
        }
    }
    return false;
}

s32 ModSong_OpenFreePlay(PlayState* play, s32 instrument, Actor* owner) {
    if (Message_GetState(&play->msgCtx) != TEXT_STATE_NONE) {
        return false;
    }
    // The game's free play, with none of its songs to hear (and the game's buffer of pitches started afresh)
    Message_DisplayOcarinaStaff(play, OCARINA_ACTION_FREE_PLAY);
    play->msgCtx.ocarinaAvailableSongs = 0;
    sFreePlayOwner = owner;
    sFreePlayInstrument = instrument;
    sFreePlayPos = 0;
    sFreePlayNotes = 0;
    return true;
}

s32 ModSong_FreePlayOpen(PlayState* play, Actor* owner) {
    // (Put away with B: the box gone, which the dispatcher's row notes too)
    return (owner != NULL) && (sFreePlayOwner == owner) && (play->msgCtx.msgMode != MSGMODE_NONE);
}

s32 ModSong_FreePlayNotes(Actor* owner) {
    return ((owner != NULL) && (sFreePlayOwner == owner)) ? sFreePlayNotes : 0;
}

/**
 * Whether a warp (`does`, to `entrance`) is refused where Link plays it: where the Song of Soaring is (the scene's own
 * restriction, a minigame's run and a fight's MODBOSSFIGHT_NO_SONGS), or into a scene of another game's whose pieces
 * aren't all in this ROM (mod_foreign.h: never a chime for a warp ModScene_Go would refuse)
 */
static s32 ModSong_WarpRefused(PlayState* play, s32 does, u16 entrance) {
    return (does == MODSONG_WARP) && ((play->interfaceCtx.restrictions.songOfSoaring != 0) ||
                                      ModForeign_SceneAbsent(Entrance_GetSceneIdAbsolute(entrance)));
}

s32 ModSong_OnOcarina(PlayState* play) {
    MessageContext* msgCtx = &play->msgCtx;
    OcarinaStaff* staff = AudioOcarina_GetPlayingStaff();
    const ModSong* line;
    s32 instrument = MODSONG_OCARINA;
    s32 song;

    if (sFreePlayOwner != NULL) {
        // Another instrument's free play: its sound held for the staff's whole length (the message system gives Link's
        // own as the staff starts, and again after a wrong note), and its notes counted
        instrument = sFreePlayInstrument;
        AudioOcarina_SetInstrument(instrument);
        if ((staff->pos != sFreePlayPos) && (staff->pos != 0)) {
            sFreePlayNotes++;
        }
        sFreePlayPos = staff->pos;
    } else if (msgCtx->ocarinaAvailableSongs == 0) {
        // A staff with none of the game's songs on that isn't the mod's: nothing to hear
        return false;
    }
    // Plain free play (not a song checked for, a prompt or a demonstration)
    if ((MOD_SONG_COUNT == 0) || (msgCtx->ocarinaAction != OCARINA_ACTION_FREE_PLAY)) {
        return false;
    }
    // A song of the game's heard on this note is the game's, as it always was (a scarecrow's song can be any notes)
    if (staff->state < 0xFE) {
        return false;
    }
    // Only the lines of the instrument it's played on
    for (song = MOD_SONG_FIRST; song < MOD_SONG_ID_LIST_END; song++) {
        line = &sSongs[song - MOD_SONG_FIRST];
        if ((line->instrument == instrument) && ModSong_Heard(line->notes) && ModSong_Learned(play, song)) {
            break;
        }
    }
    if (song == MOD_SONG_ID_LIST_END) {
        sHeldWait = 0;
        return false;
    }
    // Heard inside a song the game writes as it runs, which a further note could still finish: held while Link plays
    // on (the game's, if he finishes it; nothing, if he plays another note), and taken once he's stopped a moment
    if (ModSong_InsideRuntimeSong(play, ModSong_Length(line->notes))) {
        if ((sHeldWait == 0) || (staff->pos != sHeldPos)) {
            sHeldPos = staff->pos;
            sHeldWait = 1;
            return false;
        }
        if (sHeldWait++ < MODSONG_HOLD_FRAMES) {
            return false;
        }
    }
    sHeldWait = 0;
    // Refused here: by the fight's rules (its line in the ability registry), or a warp where the Song of Soaring is or
    // into a scene whose pieces aren't in the ROM (ModSong_WarpRefused). The game's own wrong note: the error, and
    // free play starts again (z_message.c, a song not learned)
    if (!ModBoss_Allows(play, MOD_ABILITY_SONG, song) || ModSong_WarpRefused(play, line->does, line->entrance)) {
        AudioOcarina_SetInstrument(OCARINA_INSTRUMENT_OFF);
        Audio_PlaySfx(NA_SE_SY_OCARINA_ERROR);
        msgCtx->msgMode = MSGMODE_OCARINA_STARTING;
        return true;
    }
    // Heard: free play ends as the game ends it for a song it hands to the scene (the Termina Field wall's, Evan's):
    // the ocarina stops reading the pad and checking for songs (as the game's own check does when it hears one), the
    // correct chime, the last note ringing on until the box has gone (then the ocarina's sound is turned off: never
    // the game's timer, which would still be counting if another staff opened), the box closed, and the song the
    // scene's to take until the box has gone (FREE_PLAY_DONE: the message system then hands the ocarina back,
    // OCARINA_MODE_END). Another instrument's is put away as B puts it away: no chime, its sound off at once
    sIsOcarinaInputEnabled = false;
    sOcarinaFlags = 0;
    if (instrument == MODSONG_OCARINA) {
        sRinging = true;
        Audio_PlaySfx(NA_SE_SY_CORRECT_CHIME);
    } else {
        AudioOcarina_SetInstrument(OCARINA_INSTRUMENT_OFF);
        sFreePlayOwner = NULL;
    }
    msgCtx->ocarinaAction = OCARINA_ACTION_FREE_PLAY_DONE;
    msgCtx->lastPlayedSong = song;
    Message_CloseTextbox(play);
    msgCtx->ocarinaMode = OCARINA_MODE_EVENT;
    sPlayed = song;
    return true;
}

/**
 * What a song does, once Link is free: false while it has to wait (a scene change already on: the warp waits for it,
 * and goes with the scene if it's a change of scene)
 */
static s32 ModSong_Does(PlayState* play, s32 does, s32 entrance, void (*onSong)(PlayState* play)) {
    if (does == MODSONG_WARP) {
        // The game's warp fade (a blue warp's): out to white, and in from it, with the blue warp's own sound as it
        // begins (Door_Warp1's, once: it doesn't loop)
        if (!ModScene_Go(play, entrance, TRANS_TYPE_FADE_WHITE, TRANS_TYPE_FADE_WHITE, MODSCENE_KEEP_MUSIC)) {
            return false;
        }
        Audio_PlaySfx(NA_SE_EV_LINK_WARP);
        return true;
    }
    if ((does == MODSONG_MODULE) && (onSong != NULL)) {
        onSong(play);
    }
    return true;
}

void ModSong_UpdateWorld(PlayState* play, Player* player) {
    const ModSong* line = ModSong_Line(sPlayed);
    const ModGameSong* game;

    if (((line == NULL) && (sGameSongLine == 0)) || !ModLink_CanAct(play, MODSONG_DOES_NEEDS)) {
        return;
    }
    if ((line != NULL) && ModSong_Does(play, line->does, line->entrance, line->onSong)) {
        sPlayed = 0;
    }
    if (sGameSongLine != 0) {
        game = &sGameSongs[sGameSongLine - 1];
        if (ModSong_Does(play, game->does, game->entrance, game->onSong)) {
            sGameSongLine = 0;
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// A song of the game's taken (mod_game_songs.def)

/**
 * Whether the scene (or a minigame, or a fight's MODBOSSFIGHT_NO_SONGS) has raised `song`'s own restriction: the game
 * refuses it then, with its own box (z_message.c)
 */
static_assert(OCARINA_SONG_DOUBLE_TIME - OCARINA_SONG_TIME == 7, "ModSong_Restricted's table: the songs' order");
static_assert(offsetof(InterfaceContext, restrictions.songOfStorms) -
                  offsetof(InterfaceContext, restrictions.songOfTime) == 4,
              "ModSong_Restricted's table: the restrictions' order");

static s32 ModSong_Restricted(PlayState* play, s32 song) {
    // Each song's restriction, from the Song of Time's on (its place among the scene's restrictions, from songOfTime's;
    // 0xFF: none), as the songs run from OCARINA_SONG_TIME to OCARINA_SONG_DOUBLE_TIME: a table, smaller than a switch
    static const u8 sRestrictionOf[] = {
        0,    // OCARINA_SONG_TIME: songOfTime
        0xFF, // OCARINA_SONG_HEALING
        0xFF, // OCARINA_SONG_EPONAS
        3,    // OCARINA_SONG_SOARING: songOfSoaring
        4,    // OCARINA_SONG_STORMS: songOfStorms
        0xFF, // OCARINA_SONG_SUNS
        2,    // OCARINA_SONG_INVERTED_TIME: invSongOfTime
        1,    // OCARINA_SONG_DOUBLE_TIME: songOfDoubleTime
    };
    u32 at = song - OCARINA_SONG_TIME;

    if ((at >= ARRAY_COUNT(sRestrictionOf)) || (sRestrictionOf[at] == 0xFF)) {
        return false;
    }
    return (&play->interfaceCtx.restrictions.songOfTime)[sRestrictionOf[at]] != 0;
}

s32 ModSong_OnGameSong(PlayState* play, s32 song) {
    const ModGameSong* line;
    s32 i;

    for (i = 0; i < MOD_GAME_SONG_ID_LIST_END; i++) {
        line = &sGameSongs[i];
        if ((line->song != song) || ((line->scene != MODSONG_ANY_SCENE) && (line->scene != play->sceneId)) ||
            ((line->when != NULL) && !line->when(play)) || !ModBoss_Allows(play, MOD_ABILITY_GAME_SONG, i)) {
            continue;
        }
        if (line->does == MODSONG_REFUSE) {
            return (line->text != 0) ? line->text : MODHOOK_SONG_REFUSED;
        }
        // Taken: but where the song's own restriction is raised (a warp, where Soaring's is, or into a scene whose
        // pieces aren't in the ROM: ModSong_WarpRefused) the game refuses it, or plays it, as ever
        if (ModSong_Restricted(play, song) || ModSong_WarpRefused(play, line->does, line->entrance)) {
            return MODHOOK_SONG_OWN;
        }
        if (line->does == MODSONG_NOTE) {
            ModNote_Hear(song);
        } else {
            sGameSongLine = i + 1;
        }
        return MODHOOK_SONG_TAKEN;
    }
    return MODHOOK_SONG_OWN;
}

// ---------------------------------------------------------------------------------------------------------------------
// Teaching

static void ModSong_StopMelody(void) {
    sTeaching = false;
    sHumming = false;
    AudioOcarina_SetPlaybackSong(0, 0);
    AudioOcarina_SetInstrument(OCARINA_INSTRUMENT_OFF);
}

void ModSong_Recall(PlayState* play, s32 song) {
    const ModSong* line = ModSong_Line(song);
    ModBossFlag flag;

    if ((line == NULL) || (line->learned == MODSONG_KNOWN)) {
        return;
    }
    flag.kind = MOD_FLAG_SAVED;
    flag.id = line->learned;
    ModFlag_Set(play, &flag);
}

// Its melody, taught (its flag set too) or hummed (fainter and slower, and not ended by a talk or a box): its notes, a
// beat each and the last held, as the game's songs go; a short rest between two the same (the playback plays a note
// again only when its pitch changes)
static void ModSong_Melody(PlayState* play, s32 song, s32 hum) {
    const ModSong* line = ModSong_Line(song);
    u8 volume = hum ? MODSONG_HUM_VOLUME : MODSONG_TEACH_VOLUME;
    u8 beat = hum ? MODSONG_HUM_BEAT : MODSONG_TEACH_BEAT;
    s32 n;
    s32 i;
    s32 at;

    if (line == NULL) {
        return;
    }
    if (!hum) {
        ModSong_Recall(play, song);
    }
    bzero(sMelody, sizeof(sMelody));
    n = ModSong_Length(line->notes);
    at = 1;
    for (i = 0; i < n; i++) {
        if ((i > 0) && (line->notes[i] == line->notes[i - 1])) {
            sMelody[at].pitch = OCARINA_PITCH_NONE;
            sMelody[at].length = 4;
            sMelody[at].volume = volume;
            at++;
        }
        sMelody[at].pitch = ModSong_Pitch(line->notes[i]);
        sMelody[at].length = (i == n - 1) ? 80 : beat;
        sMelody[at].volume = volume;
        at++;
    }
    sMelody[at].pitch = OCARINA_PITCH_NONE; // The end: no length
    sMelody[at].volume = volume;
    // The ocarina's sound on, or its own instrument's (the music lowered under it), and the game's playback set up as
    // for one of its own songs, with this one's notes in its place
    AudioOcarina_SetInstrument((line->instrument == MODSONG_OCARINA) ? OCARINA_INSTRUMENT_DEFAULT : line->instrument);
    AudioOcarina_SetPlaybackSong(OCARINA_SONG_SONATA + 1, 1);
    sPlaybackSong = &sMelody[1];
    // The playback's staff is the audio's copy of its state, written at the start of the next frame: playing from now
    // (as EnGakufu writes the staff), so a teacher that updates before Player (a solid piece's ACTORCAT_BG, a row above
    // this one) doesn't see it stopped this frame
    AudioOcarina_GetPlaybackStaff()->state = 1;
    sTeaching = true;
    sHumming = hum;
}

void ModSong_Teach(PlayState* play, s32 song) {
    ModSong_Melody(play, song, false);
}

void ModSong_Hum(PlayState* play, s32 song) {
    ModSong_Melody(play, song, true);
}

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's row

void ModSong_OnSceneStart(PlayState* play) {
    // What a song heard in the scene before would have done goes with it, and so does a teaching or hummed melody, or
    // a song's last note ringing on
    sPlayed = 0;
    sGameSongLine = 0;
    sHeldWait = 0;
    sFreePlayOwner = NULL;
    if (sTeaching) {
        ModSong_StopMelody();
    }
    if (sRinging) {
        sRinging = false;
        AudioOcarina_SetInstrument(OCARINA_INSTRUMENT_OFF);
    }
}

void ModSong_FrameInput(PlayState* play, Player* player, void* input) {
    // Another instrument's free play put away with B: the next staff up (Link's own ocarina) is the game's again
    if ((sFreePlayOwner != NULL) && (play->msgCtx.msgMode == MSGMODE_NONE)) {
        sFreePlayOwner = NULL;
    }
    // The teaching melody ends with the talk or text it goes with (before Link could take his own ocarina out: this
    // runs before Player's update), or by itself: the ocarina's sound off again and the music back up. In stopped time
    // too: it's a sound, not the world. A hummed one only by itself (or with the scene)
    if (sTeaching && ((!sHumming && ModLink_CanAct(play, MODSONG_MELODY_ENDS)) ||
                      (AudioOcarina_GetPlaybackStaff()->state == 0))) {
        ModSong_StopMelody();
    }
    // A song's last note rings on until its box has gone, then the ocarina's sound is off (the music back up)
    if (sRinging && ModLink_CanAct(play, MOD_LINK_NO_TEXT)) {
        sRinging = false;
        AudioOcarina_SetInstrument(OCARINA_INSTRUMENT_OFF);
    }
}
