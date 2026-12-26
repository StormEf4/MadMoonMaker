#ifndef MOD_SCENE_H
#define MOD_SCENE_H

#include "ultra64.h"
#include "z64math.h"

struct PlayState;

/**
 * Mod: handing something over to the next scene (see z_mod_scene.c).
 *
 * The old scene goes on updating through its fade-out, so a flag set as Link leaves, and read every frame, gets used
 * up in the scene it was meant to leave behind. The mailbox keeps that from happening: what one scene carries
 * (ModScene_Carry) only arrives with the next scene's start, so the old scene never sees it as arrived. The next
 * scene takes it, usually in its first settled frame (a module's onSceneSettled, mod_hooks.h), and says so
 * (ModScene_Done). Until then it stays, through any further scene changes; a new cycle or a loaded file throws away
 * whatever is carried or waiting.
 *
 * Each hand-off is one bit, MOD_CARRY_*: new ones take the next bit. One of the first MOD_CARRY_VALUES bits can carry
 * a number with it too (ModScene_CarryValue: a mask, an id), read as it's taken (ModScene_ArrivedValue). Nothing here
 * is saved: the bits can be renumbered freely.
 */
// A flashback (docs/adding-things.md, "A flashback"): what Link remembers is played in the scene he remembers, and he's
// brought back to the very spot he left (ModPlace_MarkReturn and _GoReturn, mod_place.h). Carried by whoever sends him
// there, with the mark, as the scene change begins; it arrives with the remembered scene, whose story actors stand
// down while it's there (ModScene_InFlashback: they kill themselves in Init, never attach, speak or move a quest on),
// and its director takes it (ModScene_Done) in its Destroy, however he leaves (its own way back, or a song played
// before it held him), so it never outlives the scene it's for
#define MOD_CARRY_FLASHBACK (1 << 0)
// Carried by the flashback's director with the way back, back to the scene he left: the one who sent him takes it in
// his Init whether he stays or not (ModScene_Done), and only then may give what the flashback taught
#define MOD_CARRY_FLASHBACK_BACK (1 << 1)
// Carried with _BACK only once the flashback played through (its director's cutscene ended): without it, Link was
// brought back from a flashback he never saw (its piece absent, its object refused, a song played out of it), and
// nothing it would have taught is given
#define MOD_CARRY_FLASHBACK_SEEN (1 << 2)

// The bits that can carry a value: the first four
#define MOD_CARRY_VALUES 4

// Called in the scene being left: `what` arrives with the next scene's start
void ModScene_Carry(u32 what);
// The same for one bit of the first MOD_CARRY_VALUES (one bit only), with `value`, which arrives with it
void ModScene_CarryValue(u32 what, s16 value);
// Whether any of `what` has arrived (carried here from a scene before) and hasn't been taken
s32 ModScene_Arrived(u32 what);
// The value one bit carried (ModScene_CarryValue) that's arrived: 0 if it carried none
s16 ModScene_ArrivedValue(u32 what);
// Taken: `what` is no longer waiting
void ModScene_Done(u32 what);
// A flashback plays in this scene (MOD_CARRY_FLASHBACK has arrived and its director hasn't taken it): the scene's story
// actors stand down (they kill themselves in Init), and nothing of a real visit happens (no Tatl line, hint or quest
// step). Asked from an actor's Init or update, in the remembered scene
#define ModScene_InFlashback() ModScene_Arrived(MOD_CARRY_FLASHBACK)

/**
 * Changing scenes. Never play->nextEntrance, transitionTrigger or the transition types written by hand: each of those
 * went wrong somewhere (a change tried once on a frame a transition was already on, and the cutscene left with the
 * camera on for good; the music stopped by hand outside the music arbiter).
 *
 * - ModScene_Go(play, entrance, transIn, transOut, musicFade): Link leaves for `entrance` (ENTRANCE(...)), this scene
 *   fading out with `transOut` and the next fading in with `transIn` (TRANS_TYPE_*), as an exit of the game's would
 *   (no respawn: the entrance's own spawn). False, with nothing changed, while a scene change is on already (the caller
 *   tries again a frame later: call it every frame until it's true), and for good into a scene that's a piece of
 *   another game the player's ROM hasn't got (ask ModForeign_Has first: mod_foreign.h). `musicFade` frames to fade the main music out
 *   over, through the music arbiter (ModMusic_FadeOut), or MODSCENE_KEEP_MUSIC to leave it to the game (an exit that
 *   keeps it, or the next scene's start). What the next scene should know goes in the mailbox first (ModScene_Carry).
 * - ModScene_Redirect(play, entrance, transIn, transOut): a scene change already on, one an actor of the game's started
 *   (a blue warp: it writes its own exit every frame), sent to `entrance` instead. Called every frame it's on.
 * - ModScene_RedirectStart(play, entrance): a scene change the game has just begun (its trigger set, its fade not yet
 *   started, its entrance not yet taken: the frame a cutscene or an exit asks for it) sent to `entrance` instead,
 *   keeping its transition and its respawn. False, and nothing changed, when no scene change is beginning (a moon
 *   crash brought back another way).
 * - ModScene_EnterInstead(entrance): from an onSceneEnter row only (mod_hooks.h: Play_Init, before the scene's file
 *   is read, no PlayState yet; tools/check_kit_calls.py), the scene about to be entered turned into `entrance`'s: Link
 *   comes in at its own spawn (no respawn point of the scene refused), on its first cutscene layer, with the fade-in
 *   the game had set. The only change of where Link goes besides ModScene_Go and _Redirect (a scene of a piece of
 *   another game the player's ROM hasn't got, however he came to it: a void-out's or a game over's respawn, a
 *   continue, a developer tool, an old save from a filled ROM played on a hollow one: mod_foreign.h).
 * - ModPlace_MarkReturn and ModPlace_GoReturn (mod_place.h): a round trip to another scene and back to the very spot
 *   Link left (a flashback), on the place kit's way back.
 * - ModScene_SpawnPos(play, spawn, &pos, &yaw): where Link comes into this scene by its spawn numbered `spawn` (the
 *   scene's entrance list), as its spawn list has it (`yaw` as Link faces there, or NULL). False when the scene has no
 *   list to read it from.
 */
#define MODSCENE_KEEP_MUSIC (-1)

s32 ModScene_Go(struct PlayState* play, u16 entrance, u8 transIn, u8 transOut, s16 musicFade);
void ModScene_Redirect(struct PlayState* play, u16 entrance, u8 transIn, u8 transOut);
s32 ModScene_RedirectStart(struct PlayState* play, u16 entrance);
void ModScene_EnterInstead(u16 entrance);
s32 ModScene_SpawnPos(struct PlayState* play, s32 spawn, Vec3f* pos, s16* yaw);

// The dispatcher's (z_mod_hooks.c): what was carried arrives, and a new cycle or file forgets it all
void ModScene_OnSceneStart(struct PlayState* play);
void ModScene_OnCycleReset(void);

#endif
