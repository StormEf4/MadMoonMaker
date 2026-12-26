#ifndef MOD_HOLD_H
#define MOD_HOLD_H

#include "ultra64.h"

struct Actor;
struct Player;
struct PlayState;

/**
 * Mod: owned holds on Link. A hold keeps Link where he is in PLAYER_CSACTION_MOD_HOLD (which plays nothing: whoever
 * holds him drives his animations, or leaves him standing), with the holder as his csActor. Taken through here, a hold
 * has an owner and a kind, so one holder never lets go of another's, and what reasons about Link held asks the kind,
 * never who's holding him.
 *
 * - ModHold_Begin: `by` (an actor, never NULL) holds Link. False if someone else holds him through here (the hold
 *   isn't taken, and nothing changes), or if Player won't take a cutscene action now, or while he grows or shrinks
 *   with the Giant's Mask (a hold taken while he's giant ends the giant). `by` beginning again while it
 *   holds him is fine.
 * - ModHold_End: `by` lets go, if the hold is still its own: Link still in its hold action with `by` as his
 *   csActor (anything else since, a vanilla cutscene or another hold, is left as it is). At the truck's wheel he never
 *   left his seat, and the hold just ends. Safe to call when `by` doesn't hold him (from Destroy, say).
 * - ModHold_BeginWait: the same, holding him with the game's own PLAYER_CSACTION_WAIT (the vanilla cutscenes' hold)
 *   instead: for Link in the water, which the mod's hold has no handling for (the game's keeps a swimmer afloat, and
 *   plays his own waiting animations). ModBossCam takes it when the cutscene gate opened on a swimmer, or when its
 *   boss asks for his waiting animation (holdWait: the second boss's).
 * - ModHold_Kind: what's holding Link. A MOD_HOLD taken without ModHold_Begin (the continue choice) is a cutscene.
 * - ModHold_Holds: whether `by` holds Link through here now (its hold on: Link still in its action with `by` as his
 *   csActor). What an actor asks of its own hold, never gModHold read by hand.
 * - ModHold_Pass: `from`'s hold handed to `to` (an actor `from` spawned to carry on what it began: the awakened Master
 *   Sword's watcher to its flash chain), Link never let go: his csActor and the hold's owner `to` now, the kind and
 *   the action kept (Player isn't put in the action again, which would start it over). False, and nothing changed,
 *   unless `from` holds him (ModHold_Holds) and `to` isn't NULL. `to` lets go with ModHold_End, as any holder.
 * - A time stop and an animation's hold let go: ModHold_End of a MOD_HOLD_ANIMATION hold puts Link in
 *   PLAYER_CSACTION_END, which Player acts on in his next update; until he has (csAction END, or NONE), the hold's
 *   let-go mark (ModHoldState.letGo) says it was an animation's, and ModHold_LetGoOfAttack answers true, so a time
 *   stop never takes that END for a cutscene's start and goes on.
 * - ModHold_Reserve: a hold from a press, before the actor that will hold him exists (an item whose cutscene's actor
 *   it spawns, which begins its hold a frame or more later). Until a ModHold_Begin takes it over (any holder's) or
 *   ModHold_Release drops it, ModHold_Kind is MOD_HOLD_PENDING: Player gets no input at all (the hold's input take,
 *   MODINPUT_OWNER_HOLD) and no momentum (his speed held at 0 every frame, before he acts). False, and nothing
 *   reserved, while someone holds him through here. A new scene drops it. Its reserver releases it when what was to
 *   hold him never does (the actor's Destroy: ModHold_Release is safe when nothing's reserved, and leaves a hold that
 *   took it over alone).
 *
 * Users: ModBossCam (a cutscene: a boss's, the companion's item's, the fire power's), the truck's pickpocketing (a
 * cutscene) and the fire power's fist and eruption (an animation); the companion's item's press reserves its
 * cutscene's hold (ModHold_Reserve).
 */
typedef enum ModHoldKind {
    /* -1 */ MOD_HOLD_NONE = -1, // Link isn't held
    /*  0 */ MOD_HOLD_CUTSCENE,  // A cutscene: a time stop ends when one starts
    /*  1 */ MOD_HOLD_ANIMATION, // Held still for an attack's animation, not a cutscene: a time stop goes on
    /*  2 */ MOD_HOLD_PENDING    // Reserved from a press (ModHold_Reserve): no input, no momentum, not yet in a hold
} ModHoldKind;

// The hold taken through ModHold_Begin: its owner (with the owner's actor id, so an actor that's gone and another in
// its place isn't taken for it), its kind, and the cutscene action it holds him in (PLAYER_CSACTION_MOD_HOLD, or the
// game's PLAYER_CSACTION_WAIT from ModHold_BeginWait). It's still on only while Link is in that action with the owner
// as his csActor: anything else that put him in a cutscene since has taken it over. Only z_mod_hold.c writes it; it's
// named (not a file's statics) so the play test reads it where the header has it (tools/playtest/mm.py's LAYOUT)
typedef struct ModHoldState {
    /* 0x0 */ struct Actor* by; // NULL: no hold taken through ModHold_Begin
    /* 0x4 */ s16 byId;
    /* 0x6 */ s8 kind; // ModHoldKind
    /* 0x7 */ u8 action;
    /* 0x8 */ u8 letGo; // An animation's hold let go into PLAYER_CSACTION_END, not acted on yet (ModHold_LetGoOfAttack)
} ModHoldState; // size = 0xC

extern ModHoldState gModHold;

s32 ModHold_Begin(struct PlayState* play, struct Actor* by, s32 kind);
s32 ModHold_BeginWait(struct PlayState* play, struct Actor* by, s32 kind);
void ModHold_End(struct PlayState* play, struct Actor* by);
s32 ModHold_Kind(struct Player* player);
s32 ModHold_Holds(struct PlayState* play, struct Actor* by);
s32 ModHold_Pass(struct PlayState* play, struct Actor* from, struct Actor* to);
// Whether Link's PLAYER_CSACTION_END is an animation's hold let go (ModHold_End of a MOD_HOLD_ANIMATION), not a
// cutscene's end: what a time stop asks besides ModHold_Kind. A macro, read where it's asked (the code
// segment's bytes: one user)
#define ModHold_LetGoOfAttack(player) (gModHold.letGo && ((player)->csAction == PLAYER_CSACTION_END))

// Lets Link go from a hold taken without ModHold_Begin, whoever's it is (the continue choice's, by no actor): Player's
// cutscene end, or at the truck's wheel the hold just ending
void ModHold_LetGo(struct PlayState* play, struct Actor* by);

s32 ModHold_Reserve(struct PlayState* play);
void ModHold_Release(struct PlayState* play);

void ModHold_OnSceneStart(struct PlayState* play);
// Every frame before Player acts: a reserved hold takes his input and stops his momentum
void ModHold_FrameInput(struct PlayState* play, struct Player* player, void* input);

#endif
