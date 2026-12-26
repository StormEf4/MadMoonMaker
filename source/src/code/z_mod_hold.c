/*
 * File: z_mod_hold.c
 * Description: Mod: owned holds on Link (see mod_hold.h)
 */

#include "global.h"
#include "mod_vehicle.h"
#include "mod_link.h"
#include "mod_hold.h"
#include "mod_input.h"

// The hold taken through ModHold_Begin (mod_hold.h). A reserved hold (ModHold_Reserve) is its kind MOD_HOLD_PENDING
// with no owner (the play test reads it there)
ModHoldState gModHold;

/**
 * Whether the hold taken through ModHold_Begin is still on
 */
static s32 ModHold_IsOn(Player* player) {
    return (gModHold.by != NULL) && (player != NULL) && (player->csAction == gModHold.action) &&
           (player->csActor == gModHold.by) && (gModHold.by->id == gModHold.byId);
}

void ModHold_LetGo(PlayState* play, Actor* by) {
    Player* player = GET_PLAYER(play);

    if (ModLink_Seated(player)) {
        // He never left the driver's seat: the hold just ends
        player->csAction = PLAYER_CSACTION_NONE;
        player->unk_AA5 = PLAYER_UNKAA5_0;
    } else {
        Player_SetCsAction(play, by, PLAYER_CSACTION_END);
    }
}

/**
 * `by` holds Link in `csAction`
 */
static s32 ModHold_Take(PlayState* play, Actor* by, s32 kind, u8 csAction) {
    Player* player = GET_PLAYER(play);

    if ((by == NULL) || (ModHold_IsOn(player) && (gModHold.by != by))) {
        return false;
    }
    if (!Player_SetCsAction(play, by, csAction)) {
        return false;
    }
    // (A reserved hold is taken over: its kind is this hold's now)
    gModHold.letGo = false;
    gModHold.by = by;
    gModHold.byId = by->id;
    gModHold.kind = kind;
    gModHold.action = csAction;
    return true;
}

s32 ModHold_Begin(PlayState* play, Actor* by, s32 kind) {
    return ModHold_Take(play, by, kind, PLAYER_CSACTION_MOD_HOLD);
}

s32 ModHold_BeginWait(PlayState* play, Actor* by, s32 kind) {
    return ModHold_Take(play, by, kind, PLAYER_CSACTION_WAIT);
}

void ModHold_End(PlayState* play, Actor* by) {
    Player* player = GET_PLAYER(play);

    if ((by == NULL) || (gModHold.by != by)) {
        return;
    }
    // Only its own: Link still in its hold action, with `by` as his csActor. An animation's hold let go leaves its
    // mark until Player acts on the END (ModHold_LetGoOfAttack: a time stop goes on)
    if (ModHold_IsOn(player)) {
        ModHold_LetGo(play, by);
        gModHold.letGo = (gModHold.kind == MOD_HOLD_ANIMATION);
    }
    gModHold.by = NULL;
}

s32 ModHold_Holds(PlayState* play, Actor* by) {
    return (by != NULL) && (gModHold.by == by) && ModHold_IsOn(GET_PLAYER(play));
}

s32 ModHold_Pass(PlayState* play, Actor* from, Actor* to) {
    Player* player = GET_PLAYER(play);

    if ((to == NULL) || !ModHold_Holds(play, from)) {
        return false;
    }
    // Link stays in the action he's in: only his csActor and the hold's owner change
    player->csActor = to;
    gModHold.by = to;
    gModHold.byId = to->id;
    return true;
}

s32 ModHold_Kind(Player* player) {
    if (ModHold_IsOn(player)) {
        return gModHold.kind;
    }
    if (player->csAction != PLAYER_CSACTION_MOD_HOLD) {
        // Reserved, and not yet taken over (no owner while it waits)
        return ((gModHold.by == NULL) && (gModHold.kind == MOD_HOLD_PENDING)) ? MOD_HOLD_PENDING : MOD_HOLD_NONE;
    }
    // A hold taken without ModHold_Begin: every one of those is a cutscene's
    return MOD_HOLD_CUTSCENE;
}

s32 ModHold_Reserve(PlayState* play) {
    if (ModHold_IsOn(GET_PLAYER(play))) {
        return false;
    }
    gModHold.by = NULL;
    gModHold.kind = MOD_HOLD_PENDING;
    return true;
}

void ModHold_Release(PlayState* play) {
    // Only a reservation still waiting: a hold that took it over is its holder's to end
    if ((gModHold.by == NULL) && (gModHold.kind == MOD_HOLD_PENDING)) {
        gModHold.kind = MOD_HOLD_NONE;
    }
}

void ModHold_OnSceneStart(PlayState* play) {
    // Player and the scene's actors are new: no hold carries over, nor one reserved
    gModHold.by = NULL;
    gModHold.kind = MOD_HOLD_NONE;
    gModHold.letGo = false;
}

void ModHold_FrameInput(PlayState* play, Player* player, void* input) {
    // An animation's hold let go: its mark kept until Player has acted on the END (after the companion's row has read
    // it)
    if (player->csAction != PLAYER_CSACTION_END) {
        gModHold.letGo = false;
    }
    // A reserved hold: nothing of the pad reaches Player, and he carries no momentum into what holds him (what
    // Player_StopHorizontalMovement does, before he acts this frame)
    if (ModHold_Kind(player) == MOD_HOLD_PENDING) {
        ModInput_Take(MODINPUT_BUTTONS | MODINPUT_STICK, MODINPUT_OWNER_HOLD);
        player->speedXZ = 0.0f;
        player->actor.speed = 0.0f;
    }
}
