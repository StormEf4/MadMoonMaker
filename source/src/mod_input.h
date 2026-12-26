#ifndef MOD_INPUT_H
#define MOD_INPUT_H

#include "ultra64.h"

struct PlayState;
struct Player;

/**
 * Mod: the input arbiter. Every button the mod takes from Player, and every A or B label it shows, goes through here,
 * so two features never fight over one: each has an owner, and the owners have an order (sOwners, z_mod_input.c).
 *
 * - ModInput_Claim(buttons, owner, label): `owner` has `buttons` for this frame. Player doesn't see them, and if A or
 *   B is among them, it shows `label` (MODINPUT_NO_LABEL: whatever it showed). False, with nothing changed, if an
 *   owner of a higher priority already has one of them; an owner of the same priority takes them over.
 * - ModInput_ShowLabel(button, owner, label): `label` on A or B, without taking the button from Player (for an owner
 *   that takes Player's buttons another way, or not at all), by the same priorities.
 * - ModInput_Take(buttons, owner): Player doesn't see `buttons` this frame. Not a claim: nobody is refused anything,
 *   and no label changes (an owner that has to hide a press from Player, whoever else wants the button).
 * - ModInput_Free(buttons, owner): whether a claim of `buttons` by `owner` would be given now.
 * - ModInput_Pressed(owner, button): a press on the pad (the raw pad, as the owners have always read it: Player's copy
 *   is the one stripped), unless another owner has used it up.
 * - ModInput_Consume(buttons, owner): uses this frame's presses of `buttons` up for everyone else, Player included.
 * - ModInput_Label(button): the label the mod shows on A or B this frame, or -1 for Player's own.
 * - ModInput_Held(owner, button): every bit of `button` held down on the pad, each `owner`'s (below), none used up by
 *   another owner: a held button (the fire's L, the colossus's Z) read only by the owner that has it.
 * - ModInput_Stick(owner, &x, &y): the stick as the game reads it (the pad's rel.stick_x and _y, -60 to 60 past its
 *   dead zone) while `owner` has MODINPUT_STICK; 0 and 0 (and false) otherwise.
 * - ModInput_StickDir(owner, &mag, &angle): the same stick as a push and a way, as Player and the game's own actors read
 *   it (Lib_GetControlStickData: its push 0 to 60, its way the pad's own, to be added to the camera's yaw) while `owner`
 *   has MODINPUT_STICK; 0 and 0 (and false) otherwise. What a body steered by the stick turns by (the colossus's).
 * - ModInput_GameMay(buttons): whether the game's own use of `buttons` (the minimap's L, in Map_Update) may go ahead:
 *   no owner has claimed one of them this frame or the last completed one. A take doesn't count (it hides a button
 *   from Player only: at a wheel or in the journal the minimap's L works as it always did). It's asked after the post
 *   row has ended the frame's claims, so the last frame's count: an owner that keeps a button from the game claims it
 *   every frame it wants it (the fire power's fire claims L while its power is Link's; telekinesis every button).
 * - ModInput_TakenOver(button): whether an owner that takes Link's controls over (its line's MODINPUT_TAKES_OVER in
 *   sOwners: telekinesis) holds `button`, this frame or in the last completed one: an actor's A prompt, asked after
 *   the claims have ended, gives way to it (MOD_LINK_A_FREE, mod_link.h). A priority alone never says it.
 * - ModInput_ClaimIdleEx(button, owner, label, takes): a weak claim of A, below every claim of it: Player keeps A, and
 *   shows `label` (and leaves A to `owner`) only where his own A, as his last update left it (ModInput_LabelFor's
 *   `own`, kept), is one of `takes` (MODINPUT_IDLE_TAKES_*: what A would do); talking, opening, climbing and the like
 *   still win. Among idle claims the owners' priorities decide (sOwners), the later of the same priority having it;
 *   false when one above it has it. Player asks ModInput_LabelFor and ModInput_IdleOwner.
 * - ModInput_ClaimIdle(button, owner, label): ModInput_ClaimIdleEx taking A where it would roll, attack, put away or
 *   do nothing (a mask transformation's A ability).
 * - ModInput_LabelFor(button, own): what Player shows on A or B, `own` being his own label (kept for the idle claims'
 *   takes): a claim's (ModInput_Label), or on A an idle claim's where `own` is one it takes, or `own`.
 * - ModInput_IdleOwner(button): the owner with an idle claim of A (MODINPUT_OWNER_NONE: none) while Player's own A is
 *   one it takes, and nobody claims or takes A: while one has it Player doesn't roll or put away on A.
 * - ModInput_IdlePressed(owner, button): a press of A that's `owner`'s idle claim's (ModInput_IdleOwner is `owner`,
 *   no owner claimed or took A this frame, nor another owner in the last finished frame: the owner's own full claim of
 *   it then doesn't count, Mario's in the air): what the idle claim's owner acts on, never ModInput_Pressed (a press
 *   that also opened a chest of the mod's or a menu).
 *
 * "`owner`'s" (ModInput_Held, _Stick): claimed by `owner` this frame, or in the last finished frame and by no one else
 * since. So an owner reads what it has whether it claims before or after it reads, from the code segment or an actor.
 * An idle claim of A makes A its owner's too while no one claims A, this frame or the last finished one (the Postman's
 * wind-up, A held).
 *
 * Claims last until the end of the frame (the `post` row), so a claim made from the code segment, before Player reads
 * his input (`frameInput`), takes effect the same frame, and one made from an actor (after Player) the next. Player's
 * copy is filtered once (ModInput_Filter, from the dispatcher), after every module's frameInput. The last finished
 * frame's claims are kept for ModInput_GameMay and the reads above.
 *
 * The stick is MODINPUT_STICK, claimed and taken like a button.
 */

#define MODINPUT_STICK (1 << 16)
// Every button, Start included (BTN_* are the low 16 bits)
#define MODINPUT_BUTTONS 0xFFFF
#define MODINPUT_NO_LABEL -1

// Who has buttons. Each has a priority and says what it is in sOwners (z_mod_input.c): that column, not this order,
// decides between them. A tie goes to the later claim in the frame (ModInput_Claim takes over a claim of the same
// priority; among idle claims of A the later of the same priority has it), so an owner below every situational one
// claims at the lowest priority it can. A mod's own owner is a line here and in sOwners (tools/kit.py new-actor
// writes one for an actor that claims buttons)
typedef enum ModInputOwner {
    MODINPUT_OWNER_NONE,
    MODINPUT_OWNER_DRIVING,
    MODINPUT_OWNER_HOLD,
    MODINPUT_OWNER_JOURNAL,
    MODINPUT_OWNER_DEV_KIT,
    MODINPUT_OWNER_TALK_SHOW,
    MODINPUT_OWNER_CS_SKIP,
    MODINPUT_OWNER_MOD_CHEST,
    MODINPUT_OWNER_BLADE,
    MODINPUT_OWNER_MAX
} ModInputOwner;

s32 ModInput_Claim(u32 buttons, s32 owner, s32 label);
s32 ModInput_ShowLabel(u32 button, s32 owner, s32 label);
void ModInput_Take(u32 buttons, s32 owner);
// As ModInput_Take, and Player's copy of the pad stripped of `buttons` at once, for the rest of his update this frame
// (a body made his by an item's press, mid-update: nothing of his own on the press's frame); nothing more outside it
void ModInput_TakeNow(u32 buttons, s32 owner);
s32 ModInput_Free(u32 buttons, s32 owner);
s32 ModInput_Pressed(s32 owner, u32 button);
void ModInput_Consume(u32 buttons, s32 owner);
s32 ModInput_Label(u32 button);
s32 ModInput_Held(s32 owner, u32 button);
s32 ModInput_Stick(s32 owner, s8* x, s8* y);
s32 ModInput_StickDir(s32 owner, f32* mag, s16* angle);
s32 ModInput_GameMay(u32 buttons);
s32 ModInput_TakenOver(u32 button);
// What an idle claim of A takes (ModInput_ClaimIdleEx), by what Player's own A would do (his label, kept)
#define MODINPUT_IDLE_TAKES_NONE (1 << 0)    // Nothing, or roll (his label shows nothing)
#define MODINPUT_IDLE_TAKES_ATTACK (1 << 1)  // His label ATTACK: the lock-on's jump attack, or the running roll outdoors
#define MODINPUT_IDLE_TAKES_PUTAWAY (1 << 2) // Put the sword away
#define MODINPUT_IDLE_TAKES_ROLL (1 << 3)    // Roll: his label NONE, or ATTACK while he isn't Z-targeting (outdoors, A
                                             // rolls him while he runs forward), never the lock-on's jump attack
#define MODINPUT_IDLE_TAKES_DIVE (1 << 4) // Player's dive (DO_ACTION_DIVE: swimming, A dives him): Mario's swim
#define MODINPUT_IDLE_TAKES_HOP (1 << 5)  // While an idle claim with it has A, Player's hops on A while he Z-targets
                                          // (his side hop and backflip) are refused too (ModInput_IdleHops: the
                                          // patch's lock-on hop line asks it), and his label JUMP there taken
#define MODINPUT_IDLE_Z_TARGETING (1 << 7)   // Not a take: given with them, Link is Z-targeting (his ATTACK is the jump
                                             // attack): the caller reads it off Player (ModLink_JumpOnA)
#define MODINPUT_IDLE_TAKES_ALL (MODINPUT_IDLE_TAKES_NONE | MODINPUT_IDLE_TAKES_ATTACK | MODINPUT_IDLE_TAKES_PUTAWAY)
s32 ModInput_ClaimIdleEx(u32 button, s32 owner, s32 label, u32 takes);
#define ModInput_ClaimIdle(button, owner, label) ModInput_ClaimIdleEx((button), (owner), (label), MODINPUT_IDLE_TAKES_ALL)
s32 ModInput_LabelFor(u32 button, s32 own);
s32 ModInput_IdleOwner(u32 button);
s32 ModInput_IdlePressed(s32 owner, u32 button);
// Whether the idle claim of `button` (A) takes Player's lock-on hops too (MODINPUT_IDLE_TAKES_HOP): Player's
// (check_hooks' QUERIES)
s32 ModInput_IdleHops(u32 button);

/**
 * Labels of the mod's own: a label (a claim's, a ShowLabel's, an idle claim's) of MOD_DO_ACTION_FIRST or above is a
 * line of sModLabels (z_mod_input.c), a word spelled at run time out of the letters of the game's own labels
 * (do_action_static), so it looks like one of them: each letter is the ink of a column range of one of the game's
 * labels (its label, first column and width: numbers read off them, never their pixels), the letters one column apart
 * and centred, then outlined as every label of the game's is (each pixel next to the ink, the diagonals too, dark).
 * A new one is a define here, in sModLabels' order, and its line there, each letter one the game's labels have.
 */
#define MOD_DO_ACTION_FIRST 0x40
#define MOD_DO_ACTION_TAUNT 0x40 // "Taunt"
// Whether `doAction` is a label of the mod's own; if so, and `tex` isn't NULL, its texture (IA4, 48 by 16) is written
// to `tex`: the game's A and B label loads (z_parameter.c) ask it before their DMA of one of the game's (check_hooks'
// QUERIES)
s32 ModInput_LabelTex(u16 doAction, void* tex);

/**
 * A button remapped for Player: while `owner` asks it each frame (like a claim, ended with the frame's claims), Player's
 * copy of the pad gets `to` wherever the pad's raw `button` is held or pressed, after the owners' strip (Mario's R as
 * Player's Z: the lock-on, its targets, Tatl and the camera all Player's own). One at a time (the newest asked); a
 * button any owner has claimed or taken stays stripped as `button`, never seen by Player as itself; none at all while
 * an owner above `owner` has claimed `button` or `to` that frame
 */
void ModInput_Remap(u32 button, u32 to, s32 owner);

// The dispatcher's: Player's copy of the pad (`input`, an Input*), stripped of what's been claimed or taken
void ModInput_Filter(void* input);

void ModInput_OnSceneStart(struct PlayState* play);
void ModInput_UpdatePost(struct PlayState* play, struct Player* player);

#endif
