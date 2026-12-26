#ifndef MOD_BOSS_SHOW_H
#define MOD_BOSS_SHOW_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_boss_names.h" // A boss's names for the general pieces

struct Actor;
struct Player;
struct PlayState;
struct ModBossCsGate;

/**
 * Mod: the boss kit's presentation (z_mod_boss_show.c): the title card, the health bar and the music. Included at the
 * end of mod_boss.h: a boss includes only that. Its camera is mod_boss_cam.h.
 *
 * A time stop wins: a boss calls all of it from its own update, so it's frozen with the boss; the health bar,
 * drawn from the interface, holds still by itself while ModBoss_TimeStopped().
 */

// ---------------------------------------------------------------------------------------------------------------------
// The title card

// The kit's copy of the title card on screen: the most the game can draw, two 4 KB loads of IA8 (128x64)
#define MOD_BOSS_TITLE_BYTES 8192
// A title card: `tex` is IA8, `width` by `height` (a size TitleCard_Draw can draw: tools/texkit.py's
// check_card_size, so width a multiple of 8, height at most twice 4096 / width, and a width that divides 4096 if
// it's taller than that; a size it can't draw shows nothing), centred at `x`, `y` on screen (160, 180 is where the
// game puts a boss's name), with the title card sound unless `silent` (when the caller plays a fanfare). The card is
// copied into the kit, so the actor that showed it (and its overlay) can go at once: it stays up about 4.5 seconds.
// A new card replaces the one up at once, as the game's do (both of the mod's share the copy: the frame being drawn
// as it's made can show part of the new one). A card the boss holds only for its moment is in the ROM only, never in
// its overlay for its whole life: a line of the title cards' ROM file (src/static/mod_title_static.c, which includes
// the generators' cards, global and declared extern beside their sizes), passed by its address as any other card, and
// the kit reads it from the ROM into its copy (a bar's name too: rows of such a card)
void ModBoss_ShowTitleEx(struct PlayState* play, void* tex, u8 width, u8 height, s16 x, s16 y, s32 silent);
// A boss title card of the game's size (IA8, 128 by 40) at the game's place, with its sound: ModBoss_ShowTitleEx
void ModBoss_ShowTitle(struct PlayState* play, void* tex);
// Whether `tex` is in the title cards' ROM file (src/static/mod_title_static.c): read from the ROM, never in RAM
s32 ModBoss_TitleInRom(void* tex);
// A title that's a message, not a texture (a boss whose name is text: a Zelda maker project's, whose names are its
// messages): the game's own title card of a message (its header's box 0x0C, as a place's name), shown as the game names
// a place and as its cutscenes show one, fading in and out by itself, so nothing waits for it. Only when no text is up
// and time moves: false (nothing shown) otherwise. ModBoss_ShowTitleText(play, textId): the say kit's,
// src/kit/mod_boss_say.inc.c
// `size` bytes of a card (or a bar's name, or another texture of the title cards' ROM file: a mark on the HUD clock)
// into `dest`: read from the ROM when it's in that file, else copied
void ModBoss_ReadCard(void* dest, void* tex, size_t size);
// ModBoss_TitleShowing(play): whether a title card is up (anyone's, the game's too): wait for it before another card or
// a flash over it. The say kit's, src/kit/mod_boss_say.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// The health bar

// Every frame it should be shown (it fades out a little after the calls stop). Each boss has a bar of its own (up to
// MOD_BOSS_BARS at once, the second above the first), so two bosses no longer refill each other's. The first's place
// on the screen (the play test reads them: its screen regions)
#define MODBOSS_BAR_X 70
#define MODBOSS_BAR_Y 210
#define MODBOSS_BAR_W 180
#define MODBOSS_BAR_H 6
// ModBoss_ShowHealth(boss, health, maxHealth): the say kit's, src/kit/mod_boss_say.inc.c (ModBoss_ShowHealthEx with no bar)

#define MOD_BOSS_BARS 2
// A bar's name: an IA8 strip 128 wide and up to 16 high (tools/texkit.py's hint()), copied into the kit (one name at a
// time: the boss's overlay can go while its bar fades), read from the ROM when it's in the title cards' ROM file (rows
// of a card there: the second boss's)
#define MOD_BOSS_BAR_NAME_WIDTH 128
#define MOD_BOSS_BAR_NAME_HEIGHT 16

// How a bar looks, beyond its fill
typedef struct ModBossBar {
    void* name;     // Its name over the bar (IA8, MOD_BOSS_BAR_NAME_WIDTH by nameHeight), or NULL
    u8 nameHeight;  // At most MOD_BOSS_BAR_NAME_HEIGHT
    const s16* phaseAt; // A notch where each of its phases begins (the health of each, highest first, 0 ending them,
                        // up to MOD_BOSS_BAR_NOTCHES: ModBossHealth's phaseAt), or NULL
    u8 shielded;    // It can't be hurt now: grey
} ModBossBar;

#define MOD_BOSS_BAR_NOTCHES 4

// A bar on the screen (the kit's, z_mod_boss_show.c: here for the play test, which reads them)
typedef struct ModBossHud {
    struct Actor* boss; // Its boss (the first of several sharing one)
    s16 health;
    s16 maxHealth;
    f32 shown;  // The bar's fill, catching up with `health`
    f32 lag;    // The pale part behind it, showing what was just lost
    s16 linger;
    s16 alpha;
    u8 notchAt[MOD_BOSS_BAR_NOTCHES]; // Along the bar (0: none)
    u8 shielded;
} ModBossHud;

// The bars, and the one name the kit holds (over the bar of gModBossBarNameKey's boss, so many rows high): the kit's
// own, read by the play test, never written outside z_mod_boss_show.c
extern ModBossHud gModBossHud[MOD_BOSS_BARS];
extern u64 gModBossBarName[MOD_BOSS_BAR_NAME_WIDTH * MOD_BOSS_BAR_NAME_HEIGHT / 8];
extern struct Actor* gModBossBarNameKey;
extern u8 gModBossBarNameHeight;

// The same, with a name, phase notches or a shield (`bar`, NULL for none). One bar for several (twins, a body beaten
// as one): each calls it with the same `boss` (the first of them) and their health together
void ModBoss_ShowHealthEx(struct Actor* boss, s32 health, s32 maxHealth, const ModBossBar* bar);
// The bar of `boss` goes now, fading out, rather than lingering (it's beaten)
void ModBoss_HideHealth(struct Actor* boss);
// Called from the interface's drawing
void ModBoss_DrawHud(struct PlayState* play);

// ---------------------------------------------------------------------------------------------------------------------
// The music

// Whether a boss's theme has the main music (a sequence with SEQ_FLAG_RESTORE: it gives the music back when it ends)
s32 ModBoss_ThemePlaying(void);
// A boss's theme starts (at full volume), replacing the scene's music until ModBoss_EndTheme / ModBoss_EndThemeSeq.
// Always start a theme with this, not Audio_PlayBgm_StorePrevBgm: it also holds off the scene's time-of-day music,
// which would otherwise fade the theme out at 17:10 or swap it for the Final Hours on the last night, mid-fight
void ModBoss_PlayTheme(struct PlayState* play, u16 seqId);
// A boss's theme is done (the fight's won or lost, and from Destroy): the music it replaced comes back
// (Audio_RestorePrevBgm), and the time-of-day music picks up again. While the scene is being taken down, it's stopped
// instead: a hand-back queued then would be played after the next scene's own music had started, and swallow it
void ModBoss_EndTheme(struct PlayState* play);
// The same for a theme that isn't flagged SEQ_FLAG_RESTORE (one of the game's own, like NA_BGM_MAJORAS_WRATH, which
// Audio_RestorePrevBgm won't hand back from): started with ModBoss_PlayTheme, it's ended here by its id, and
// the music it replaced comes back (stopped instead while the scene is being taken down). Nothing happens if
// something else has the music by then
void ModBoss_EndThemeSeq(struct PlayState* play, u16 seqId);
// ModBoss_EndTheme or ModBoss_EndThemeSeq, whichever the theme `seqId` needs (whether the game flags it to hand back)
void ModBoss_EndThemeAuto(struct PlayState* play, u16 seqId);
// A phase's own theme in place of the one playing (started with ModBoss_PlayTheme): the music that comes back at the
// end stays the scene's, even from a theme the game doesn't flag to hand back. End it by its own id. ModBoss_ChangeTheme(
// play, seqId): the say kit's, src/kit/mod_boss_say.inc.c
// The scene's music (or the theme) down to `volume` (0 to 127) over `frames`: the hush before a boss shows itself.
// ModBoss_PlayTheme brings it back up, and so does every end (ModBoss_RestoreMusic)
void ModBoss_HushMusic(u8 volume, u8 frames);
// The scene's music faded out over `frames` for a cutscene (the first boss's town at peace before he comes): the kit's,
// so ModBoss_RestoreMusic (from Destroy, and each end) puts the scene's own for the hour back if nothing has played on
// the main music since. A theme or a song played after it is left as it is. Never SEQCMD_STOP_SEQUENCE by hand in a
// boss. ModBoss_StopMusic(frames): the say kit's, src/kit/mod_boss_say.inc.c, on what the kit stopped
// (z_mod_boss_show.c's)
extern u8 gModBossMusicStopped;
// The theme faster or slower, at the same pitch (1.15 for a boss's last stand; 1 puts it back). A new sequence starts
// at its own tempo, so it never outlasts the theme
void ModBoss_ThemeTempo(f32 scale, u8 frames);
// Won: the theme ends (by `themeSeq`, either kind) and the win fanfare plays (NA_BGM_CLEAR_BOSS, NA_BGM_CLEAR_EVENT for
// a mini-boss): where there's no scene music to come back (a boss room), on the main music as the game's bosses play
// it; elsewhere over the scene's music as it comes back. The scene's time-of-day music is let go either way
void ModBoss_WinFanfare(struct PlayState* play, u16 themeSeq, u16 fanfareSeq);
// The volume and the tempo put back if the kit changed them, and the time-of-day music let go: from Destroy, and each
// new scene (a hushed volume outlasts a scene)
void ModBoss_RestoreMusic(struct PlayState* play);
// What the theme hands back at its end is the scene's own music for the hour, not the song it replaced: chosen as the
// game chooses it when a scene starts (its day's song, its night's sounds, the Final Hours), and the time of day's
// music the game's again from then on, even where a song forced on the scene had held it (the march's: its day's song
// whatever the hour). For a fight that ends the story whose song that was (the third boss's: the march's march, its
// music no longer wanted once he's beaten). Before the theme ends (ModBoss_WinFanfare, ModBoss_EndDefeat)
void ModBoss_HandBackScene(struct PlayState* play);

// ---------------------------------------------------------------------------------------------------------------------
// Text in a fight: lines that don't stop it, and Tatl

// The kit's own lines (any boss may use them; a boss's own go in assets/text/mod_message_data.h by tools/kit.py
// new-text)
#define MOD_BOSS_TEXT_TAUNT 0x3E45    // "Is that all you've got?", at the top, closing itself (ModBoss_Say)
#define MOD_BOSS_TEXT_TATL_STOMP 0x3E46 // Tatl: when it rises up, it's about to stomp (ModTatl_Say)
// Tatl's hints on a boss (ModTatl_SetHint): the game's go up to 0x64, the mod's are 0x65 to 0xFE, each the message
// 0x1900 plus it, named MOD_<FEATURE>_HINT_<NAME> (scripts/check.sh checks each has its message)
#define MOD_BOSS_HINTS_FIRST 0x65
#define MOD_BOSS_HINT_CORE 0x65 // Tatl: its glowing core on top is where it's weak

// A line from the boss that doesn't stop the fight: a box with no actor, placed by its header (HEADER(0x0010, ...): at
// the top, clear of the health bar and the title card), that must end in FADE(n) so it closes by itself (a plain box
// is closed by the next B or C-up, a sword swing). Only when no text is up, no cutscene is on (a cutscene's own lines
// are its cues: ModBossCs), Link isn't talking or dying, the game isn't paused and time moves: false when it can't now.
// ModBoss_Say(play, textId): the say kit's, src/kit/mod_boss_say.inc.c
// `textId` closed if it's the one up (a taunt cut off by the boss's defeat or a cutscene)
void ModBoss_CloseText(struct PlayState* play, u16 textId);
// Tatl's C-up hint on an actor while Link targets it, as the game's own bosses have (one per phase): MOD_*_HINT_*, or
// TATL_HINT_ID_NONE for none. Needs ACTOR_FLAG_ATTENTION_ENABLED; a fight holds still while she talks, as the game's
// (a boss's ModBoss_SetTatlHint)
#define ModTatl_SetHint(actor, hint) ((actor)->hintId = (hint))
// Tatl speaks up by herself (Link on the ground, in the water or on Epona, doing nothing else): call it every frame
// until it's true (the request lasts a frame). Text ids up to 0x7FFF (a boss's ModBoss_TatlCallOut)
s32 ModTatl_Say(struct PlayState* play, u16 textId);

// ---------------------------------------------------------------------------------------------------------------------
// Flashes and fades: the screen filled with a colour, owned

// The screen's fill is one register the game shares: Player's respawn fade (a void-out, drowning) and his room fades
// run on it as a speed, and a write in the middle of one leaves Link held for good. So the kit's fill is owned: it's
// written only while nothing else has it, given up at once when Player's fade needs it, ended by its owner (and from
// Destroy), and taken off by the kit when its owner stops updating it (gone, or frozen while Link dies). Drawn under
// the title card, the HUD, the health bar, the letterbox and text. Never Play_FillScreen by hand in a new boss
typedef struct ModBossFlash {
    u8 rgb[3];
    u8 on;
    s16 alpha;   // This frame's
    s16 peak;
    s16 in;      // Frames up to the peak (0: at once)
    s16 hold;    // Frames held there
    s16 out;     // Frames fading away
    s16 timer;
} ModBossFlash;

// A flash: at once, fading away over `out` frames
void ModBossFlash_Start(ModBossFlash* flash, u8 r, u8 g, u8 b, s32 alpha, s32 out);
// A cover: up to `alpha` over `in` frames, held `hold`, then away over `out` (what's moved behind it, at the peak)
void ModBossFlash_Cover(ModBossFlash* flash, u8 r, u8 g, u8 b, s32 alpha, s32 in, s32 hold, s32 out);
// Every frame from the boss's update (frozen with it)
void ModBossFlash_Update(ModBossFlash* flash, struct PlayState* play);
// The per-frame form: this frame's fill, owned, from the actor's update each frame it's wanted (a pulse or a fade by
// its own clock), with no Update. Refused (and over) while someone else's fill is on; an alpha of 0 ends it, and so
// does a frame its owner doesn't call it (the kit takes it off that frame). Frozen with its owner in stopped time
void ModBossFlash_Set(ModBossFlash* flash, struct PlayState* play, u8 r, u8 g, u8 b, s32 alpha);
// Whether it fills the screen this frame (a cover at its peak, all 255)
s32 ModBossFlash_Covered(ModBossFlash* flash);
// Off at once, if it's still on (and from Destroy: safe when it never began)
void ModBossFlash_Stop(ModBossFlash* flash, struct PlayState* play);

// The screen's tint: the whole picture washed towards a colour (gPlayVisMonoColor: a time stop's cold, a vision's),
// owned. ModScreen_Tint every frame it's wanted (from an update, or a module's frameInput, which runs in stopped time
// too), with the colour, how strong (`alpha`, 0 to 255) and how fast it fades in and out (`step` a frame): the frames
// it isn't asked for (its asker gone, done, or frozen) it fades away by the same step, and the screen's colour is the
// game's again once it's gone. The last asker's is the one shown. The game's own (a vanilla cutscene's sepia or white)
// is left alone while the kit doesn't have it. Never gPlayVisMonoColor by hand (tools/check_kit_calls.py)
void ModScreen_Tint(u8 r, u8 g, u8 b, u8 alpha, u8 step);

// ---------------------------------------------------------------------------------------------------------------------
// The world's warp: a boss's spell on what Link sees (the second boss's second phase)

// What the warp holds (its functions are the overlay kit src/kit/mod_boss_warp.inc.c, which the boss's C file includes
// after mod_boss.h: ModBossWarp_Ripple, _Lurch, _Sway, _Update from its update, _Hold from its draw, _End from Destroy).
// Three things of the game's, each owned: the view's own swim (the projection swaying as under the water, the kit's
// own numbers, written while the game has no distortion of its own on; the game's heat haze can't be used, as the main
// camera takes it off every frame in a room that isn't hot, and no room of the game's is one), the Song of Time's
// lurch (the game's distortion, a few frames at a time), and a slow sway of the camera (a quake of the game's that
// turns and widens the view)
typedef struct ModBossWarp {
    f32 ripple;       // The swim's strength now (0 to 1), easing to rippleTarget
    f32 rippleTarget;
    s16 depthPhase;
    s16 planePhase;
    s16 lurch;        // Frames left of a lurch (0: none)
    s16 quake;        // The sway's quake, while it's on
    s16 swayFov;      // The sway's widening and roll (0 and 0: none)
    s16 swayRoll;
    u8 rippleOn;      // The view's distortion is the warp's (it wrote it last)
    u8 lurching;      // The Song of Time's distortion asked for by it
    u8 swaying;       // Its quake on
} ModBossWarp;

// ---------------------------------------------------------------------------------------------------------------------
// Fight beats: the steps every boss's start and end has, one call each (built on the pieces above and ModBossCs: a boss
// that wants them in another order uses those)

// Its intro begins, on the frame the boss's own test passed (as ModBossCs_Begin, false changing nothing): its
// cutscene, the enemies held still while it plays, and the scene's music hushed
s32 ModBoss_BeginIntro(ModBossCs* cs, struct PlayState* play, struct Actor* boss);
// Its reveal, at its moment in the intro: its title card (128x40, ModBoss_ShowTitle; NULL: none) and its theme
void ModBoss_Reveal(struct PlayState* play, void* titleTex, u16 themeSeq);
// Beaten: every frame from then until it's true, when its defeat's cutscene is on (its clock at 0). The first call,
// while it's still hostile, cuts its taunt off (`tauntTextId`, 0: none), hushes its theme, and makes it no longer a
// target nor hostile; then it waits at `gate` (the boss's, ModBossCsGate_Init'ed as it was beaten) until a cutscene can
// hold Link, and begins it with the enemies held still
s32 ModBoss_BeginDefeat(ModBossCs* cs, struct ModBossCsGate* gate, struct PlayState* play, struct Actor* boss,
                        u16 tauntTextId);
// Its defeat's end: the win fanfare (its theme `themeSeq` ended: ModBoss_WinFanfare), the music put back, its cutscene
// over and Link let go. `fanfareSeq` NA_BGM_DISABLED: none here, the boss had its fanfare at its moment in the cutscene
// (ModBoss_WinFanfare: the first boss's, as Link looks up at the moon, before his reward). ModBoss_EndDefeat(cs, play,
// boss, themeSeq, fanfareSeq): the say kit's, src/kit/mod_boss_say.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// The frame's display lists

// Whether there's room this frame for `n` more translucent pieces (a flame or a streak, with its matrix): the display
// lists are a fixed size, and a frame that runs out isn't drawn at all. A boss drawing many effects asks it first, so
// they thin out instead (margins are left for what draws after the actors). ModBoss_GfxRoom(play, n): the say kit's,
// src/kit/mod_boss_say.inc.c (a boss that draws many effects includes it; the mark kit does)

// ---------------------------------------------------------------------------------------------------------------------
// Bodies: posed rigid parts (a generated model's), a stride, joints that spring

// Angles for a pose table in degrees: MOD_BOSS_P(x, y, z) is a Vec3s's initializer
#define MOD_BOSS_DEG(x) ((s16)((x) * (32768.0f / 180.0f)))
#define MOD_BOSS_P(x, y, z) { MOD_BOSS_DEG(x), MOD_BOSS_DEG(y), MOD_BOSS_DEG(z) }

// A plain ease of `count` joints' rotations towards a pose, the short way round: ModBossPose_Blend(pose, target, count,
// rate), the body's overlay kit's (src/kit/mod_boss_body.inc.c, which the boss includes after mod_boss.h)

// Joints of rigid parts that spring to their pose, with follow-through and kicks (the first boss plan's ModBossJoint,
// for a body without a skeleton: a skeleton's limbs spring on the skeleton kit's ModSkel_Spring, src/mod_anim.h, as the
// first boss's do): each joint's angles as they move, and a kick layer that springs back to nothing on its own. Its
// functions are the body's overlay kit's (src/kit/mod_boss_body.inc.c): ModBoss_SpringJoints(joints, target, out,
// count, rate, lag, damping) every frame from the boss's update (`rate` how quick, 1 or more at once; `lag` and
// `damping` each joint's, 0 to 100, NULL 100 each; stable at any rate; angles aren't wrapped),
// ModBoss_SnapJoints(joints, target, out, count) at once with no kick, ModBoss_KickJoint(joint, x, y, z) a jolt
// springing back by itself
typedef struct ModBossJoint {
    f32 angle[3];
    f32 vel[3];
    f32 kick[3];
    f32 kickVel[3];
} ModBossJoint;

// A stride: its phase going round with the distance walked, and how much of a full stride it is
typedef struct ModBossWalk {
    f32 phase;  // A binary angle, round once a stride
    f32 amount; // 0 standing, to 1 a full stride
} ModBossWalk;

// Its functions are the body's overlay kit's (src/kit/mod_boss_body.inc.c): ModBossWalk_Update(walk, speed, fullSpeed,
// cycle) every frame from the update (true on a footfall), and the limbs' and body's _Swing(walk), _Lift(walk, left),
// _Bob(walk)

// ---------------------------------------------------------------------------------------------------------------------
// Effects

// A ring of `count` puffs of dust on the ground round `centre`, `radius` out, blown outward at `speed` (a landing, a
// stomp, a rotor's wash). Particles: they stand still while time does
void ModFx_DustRing(struct PlayState* play, Vec3f* centre, s32 count, f32 radius, f32 speed);
// The game's dust at `pos` (EffectSsDust's lit kind, func_800B0F18), just as the game's call takes it: moving at `vel`
// and changing by `accel` a frame, in the colours `prim` and `env`, `scale` big and growing by `scaleStep` a frame, for
// `life` frames. What an actor's own dust, smoke and downwash call (the first boss's muzzle smoke, the flyer's
// downwash; never the game's call by hand: tools/check_kit_calls.py); a puff that slows as it goes is the effects'
// overlay kit's ModFx_SteamEx (src/kit/mod_fx.inc.c). A macro, the game's call itself: it costs nothing where it isn't
// called, and an actor that wants only it includes no overlay kit for it
#define ModFx_Dust(play, pos, vel, accel, prim, env, scale, scaleStep, life) \
    func_800B0F18(play, pos, vel, accel, prim, env, scale, scaleStep, life)
// One flame at `pos` (a little to one side, at random), `scale` big (EffectSsKFire's units, about 30 to 100; drawn
// yellow and red), rising and going out by itself: a burning town's, a fire on someone
void ModFx_Fire(struct PlayState* play, Vec3f* pos, s16 scale);
// A puff of black smoke rising from `pos` (a fire's, a Giant's footfall)
void ModFx_Smoke(struct PlayState* play, Vec3f* pos);
// The puff of smoke an actor vanishes in (a defeated enemy's: the game's white puff, EffectSsDeadDb), `rise` above
// `pos`, with the vanishing sound (NA_SE_EN_EXTINCT) if `sound`. A dust puff in its own colours, the dark motes of a
// burst and a burn on someone are the effects kit's, an overlay kit (src/kit/mod_fx.inc.c)
void ModFx_Vanish(struct PlayState* play, Vec3f* pos, f32 rise, s32 sound);
// One puff of that smoke at `pos`, `scale` big (ModFx_Vanish's: 100), white with an edge of the game's colour `color`
// (MODFX_PUFF_*: func_800B3030's table), with no sound: a vanishing of several puffs (a killed person's)
#define MODFX_PUFF_RED 0
#define MODFX_PUFF_GREEN 1
#define MODFX_PUFF_BLUE 2
#define MODFX_PUFF_GREY 3
void ModFx_Puff(struct PlayState* play, Vec3f* pos, s16 scale, s32 color);
// The big one, with its quake and harm: ModBoss_ExplodeBig(play, boss, pos, radius, damage, quake), the effects' overlay
// kit's (src/kit/mod_boss_fx.inc.c, which the boss includes after mod_boss.h)

// Called before a new scene's actors are spawned
void ModBossShow_OnSceneStart(struct PlayState* play);
// Every frame, before Player's update (in stopped time too): a boss's theme playing wants the music from the music
// arbiter (mod_music.h), over every song of the mod's
void ModBossShow_FrameInput(struct PlayState* play, struct Player* player, void* input);
// Every frame, after Player's update: the screen's tint faded, and a fill whose owner stopped updating it is taken off
void ModBossShow_UpdatePost(struct PlayState* play, struct Player* player);

#endif
