#ifndef MOD_SONG_H
#define MOD_SONG_H

#include "ultra64.h"

struct Actor;
struct PlayState;
struct Player;

/**
 * Mod: ocarina songs of the mod's own (z_mod_song.c). Each is a line of mod_songs.def: its notes, the place flag that
 * says Link has learned it, its fight rule, and what playing it does. The game's 24 songs are a fixed table sized into
 * the quest page, the staff's demonstration and a 24-bit mask, so the mod's are heard beside them, never in them.
 *
 * - Heard: as Link plays in free play, the message system asks the lifecycle dispatcher (ModHooks_Ocarina, before it
 *   looks for a song of the game's), and the listener here reads the game's own buffer of free play's last eight notes,
 *   the pitches the game checks its songs against (a note bent with the stick, or raised or lowered with R or Z, isn't
 *   its button's). When they end with a learned song's notes, free play ends the game's way for a song it hands to the
 *   scene (the correct chime, the box closed, lastPlayedSong the song's id and ocarinaMode OCARINA_MODE_EVENT), and the
 *   song does what its line says once Link is free. A song of the game's heard on the same note is the game's.
 * - Listened for: its id (MOD_SONG_FIRST and up) is what lastPlayedSong holds, so whoever listens takes it as a game's
 *   song: ModNote_Song(MOD_SONG_X), the kit's take-once note that a frozen boss or event reads later; a boss's
 *   MODBOSS_ENC_SONG; a trigger's MOD_TRIGGER_SONG.
 * - Taught: ModSong_Teach plays its melody on the ocarina (the game's own playback, the notes the line's) and sets its
 *   flag, while its teacher's text shows its notes in the buttons' glyphs ([A] [C-Up]...). tools/kit.py new-song writes
 *   the text, and with --teacher a person who teaches it (tools/templates/song_teacher.c.in).
 * - Remembered: a song Link knows from his own story is learned by ModSong_Recall (the flag alone, nothing shown), and
 *   heard only as ModSong_Hum plays it, faint, with no box (a flashback's: docs/adding-things.md, "A flashback").
 * - In a boss fight, its line's fight rule decides (ModBoss_Allows: its line in the ability registry). A warp also goes
 *   only where the Song of Soaring would (the scene's own restriction, a minigame's run, and a fight's
 *   MODBOSSFIGHT_NO_SONGS), and only into a scene whose pieces are all in this ROM (a scene of another game's:
 *   ModForeign_SceneAbsent, mod_foreign.h). Refused, at the note, it's the game's own wrong note: the error, and free
 *   play starts again (never a chime for nothing). A game song's WARP line (mod_game_songs.def) refused the same ways
 *   is the game's own song again.
 * - A warp is the game's warp fade, out to white and in from it (a blue warp's), with the blue warp's own sound
 *   (NA_SE_EV_LINK_WARP) as it begins; Link arrives as its entrance's spawn has him (its start mode).
 * - The developer kit's All songs (MOD_DEV_ALL_SONGS) makes every line learned while it's on, its flag left as it is:
 *   a song tried before the story that gives it.
 *
 * - On another instrument: a line's `instrument` an OCARINA_INSTRUMENT_* (a horn's, an organ's) is heard only in that
 *   instrument's free play, which an actor of the mod's opens with ModSong_OpenFreePlay (R at the truck's wheel: its
 *   horn), never on Link's ocarina; the game's songs and the ocarina's lines aren't heard there. Heard the same way
 *   (the game's buffer of pitches: a note bent with the stick, or moved with R or Z, isn't its button's), and handed
 *   over the same way (lastPlayedSong, ModNote_Song), but the staff is put away as B puts it away: no chime, the
 *   instrument's sound off at once.
 *
 * A time stop wins: a song is heard in stopped time as the game's are (the message system runs then) and
 * handed over at once (the kit's note keeps it for a frozen listener), but what it does (a warp, a module's onSong)
 * waits for time to move (the dispatcher's frameWorld).
 */

// The first id of the mod's songs: past every song of the game's (OCARINA_SONG_MAX, and the scarecrow's long song
// after it), and the first of the MOD_SONG_MAX the kit's note keeps a bit for (mod_boss_spawn.h)
#define MOD_SONG_FIRST 0x40
#define MOD_SONG_MAX 32
#define MOD_SONG_IS_OWN_ID(song) (((song) >= MOD_SONG_FIRST) && ((song) < MOD_SONG_FIRST + MOD_SONG_MAX))

// A song Link knows from the start (a line's `learned`)
#define MODSONG_KNOWN 0xFFFF
// A song played on Link's own ocarina, in whatever form (a line's `instrument`; any other is an OCARINA_INSTRUMENT_*)
#define MODSONG_OCARINA 0

// What playing it does (a line's `does`), besides handing it to whoever listens
typedef enum ModSongDoes {
    /* 0 */ MODSONG_NOTE,  // Nothing more: an event or a boss that listens takes it (ModNote_Song)
    /* 1 */ MODSONG_WARP,  // The game's warp fade to its entrance, once Link is free
    /* 2 */ MODSONG_MODULE, // Its module's onSong(play), once Link is free
    /* 3 */ MODSONG_REFUSE  // A game song's line only (mod_game_songs.def): refused, its text in the restricted song's box
} ModSongDoes;

// The songs' names, MOD_SONG_*, from their lines: MOD_SONG_FIRST plus the line's place (the list's ends aren't songs)
typedef enum ModSongId {
    MOD_SONG_ID_LIST_START = MOD_SONG_FIRST - 1,
#define MOD_SONG(song, title, notes, instrument, learned, fight, can, does, entrance, onSong) song,
#include "mod_songs.def"
#undef MOD_SONG
    MOD_SONG_ID_LIST_END
} ModSongId;

/**
 * A song of the game's taken (src/mod_game_songs.def): the game's own song played in free play where a line holds (its
 * scene, its `when`, its fight rule) is the mod's, that playing only. The message system asks the dispatcher's
 * onGameSong once the song is heard (its chime played, its box shown), before the game decides what it does, and the
 * songs' row answers from the lines: a NOTE line hands it to whoever listens (ModNote_Hear: ModNote_Song(song), a
 * trigger's MOD_TRIGGER_SONG), a WARP or MODULE line does what it says once Link is free and time moves, and for each
 * of them the game does nothing more (no actor of the game's hears it, no Song of Time's question or new cycle, no
 * owl's map); a REFUSE line shows its text in the restricted song's box. A line that takes a song leaves it the game's
 * while that song's own restriction is raised (and a WARP while the Song of Soaring's is), so a scene's, a minigame's
 * and a fight's refusals stand.
 */
// A game song's line held in every scene (its `scene`)
#define MODSONG_ANY_SCENE (-1)

// The lines' names, MOD_GAME_SONG_*: their places in mod_game_songs.def, their lines' ids in the ability registry
// (MOD_ABILITY_GAME_SONG)
typedef enum ModGameSongId {
#define MOD_GAME_SONG(name, song, scene, when, does, text, entrance, onSong, fight) name,
#include "mod_game_songs.def"
#undef MOD_GAME_SONG
    MOD_GAME_SONG_ID_LIST_END
} ModGameSongId;

// The dispatcher's onGameSong: the game's `song` just heard in free play: MODHOOK_SONG_OWN (the game's), _TAKEN, or a
// refusal (MODHOOK_SONG_REFUSED, or the text to show). Only decides and notes: what it does waits for frameWorld
s32 ModSong_OnGameSong(struct PlayState* play, s32 song);

// Whether `song` is one of the mod's (a line of mod_songs.def)
s32 ModSong_IsModSong(s32 song);
// Whether Link has learned it (its flag is set, or it's known from the start, or the developer kit's All songs is on);
// false for anything else
s32 ModSong_Learned(struct PlayState* play, s32 song);
// Learns it with nothing shown or heard: sets its learned flag (nothing for a song known from the start, or not the
// mod's). For a song Link knows from his own story (a flashback's: called by whoever sent him there, once he's back
// and MOD_CARRY_FLASHBACK_SEEN says he saw it, mod_scene.h), never in the scene he remembers it in. Safe in any state,
// stopped time too; asked again, it changes nothing
void ModSong_Recall(struct PlayState* play, s32 song);
// Teaches it: plays its melody on the ocarina (MODSONG_TEACH_VOLUME, a MODSONG_TEACH_BEAT beat) and sets its learned
// flag (ModSong_Recall). From its teacher's update as the talk begins
// (Actor_TalkOfferAccepted; a teacher of any category, before Player's update or after it), the teacher's own text
// showing its notes: the melody plays while Link talks or a text box is up, and stops with them (so it never plays over
// his own ocarina). Asked again, it only plays the melody again
void ModSong_Teach(struct PlayState* play, s32 song);
// Hums it: its melody, faint (MODSONG_HUM_VOLUME) and slower (a MODSONG_HUM_BEAT beat, slow enough to learn by ear),
// on its instrument with no box, no staff and no flag. It ends by itself (its last note done) or with the scene's
// start, never with a talk or a box as Teach's does, so a held cutscene can play it: called after the scene change
// that brings Link to it has landed (the scene's start stops it). Called again, it starts again from its first note
void ModSong_Hum(struct PlayState* play, s32 song);
#define MODSONG_TEACH_VOLUME 88
#define MODSONG_TEACH_BEAT 30
#define MODSONG_HUM_VOLUME 48
#define MODSONG_HUM_BEAT 40

// Free play on `instrument` (an OCARINA_INSTRUMENT_*: a line's), for `owner`, the actor of the mod's that plays it: the
// ocarina's staff up, its notes in that instrument's sound for the staff's whole length, and only that instrument's
// lines heard (none of the game's songs). Put away with B, or once one of its lines is heard (whoever listens takes it,
// ModNote_Song). False while a text box is up (nothing opened)
s32 ModSong_OpenFreePlay(struct PlayState* play, s32 instrument, struct Actor* owner);
// Whether `owner`'s free play is still up
s32 ModSong_FreePlayOpen(struct PlayState* play, struct Actor* owner);
// How many notes have been played in `owner`'s free play since it opened (each new note on the staff: a horn honks
// once a note); 0 for anyone else
s32 ModSong_FreePlayNotes(struct Actor* owner);

// The lifecycle dispatcher's row (z_mod_hooks.c): a song played in the scene before, and the teaching melody, end with
// it; the melody's end looked for every frame (in stopped time too); what a song does, while time moves
void ModSong_OnSceneStart(struct PlayState* play);
void ModSong_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModSong_UpdateWorld(struct PlayState* play, struct Player* player);
// The dispatcher's onOcarina: every frame Link plays the ocarina in free play, before the game looks for a song of its
// own in the notes. True when a song of the mod's was heard (the game's look is skipped for the frame)
s32 ModSong_OnOcarina(struct PlayState* play);

// Its text (assets/text/mod_message_data.h)

#endif
