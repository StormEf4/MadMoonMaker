/*
 * File: z_mod_boss.c
 * Description: Mod - the boss kit: what the mod's bosses have in common
 *
 * The fight (one at a time, owned by its boss), the streaks the kit's projectiles are drawn with, and a few helpers
 * (see mod_boss.h). It's part of the game's code segment so that every boss overlay can use it. Its parts by domain
 * are z_mod_boss_<domain>.c; the projectiles themselves (shots, orbs, blasts, the beam, bolts) are overlay kits,
 * src/kit/mod_boss_<name>.inc.c, included by each overlay that fires them.
 */

#include "global.h"
#include "libc/string.h"
#include "mod_vehicle.h"
#include "mod_boss.h"
#include "mod_ability.h"
#include "mod_link.h"
#include "mod_hold.h"
#include "mod_timer.h"
#include "assets/objects/gameplay_keep/gameplay_keep.h"

// The fight that's on (ModBossFight_Begin), and what it changed that has to be put back when it ends. Kept here, not
// in the boss: it's put back even if the boss is gone without ending it
typedef struct ModBossFightState {
    struct Actor* owner; // Its boss, NULL when no fight is on. Only compared, never read: it can be gone
    s16 ownerId;         // The boss's actor id: once it's gone, its memory can be another actor's
    u8 flags;            // The MODBOSSFIGHT_* it holds
    s8 room;             // The room it began in
    u8 songsRaised;      // NO_SONGS: which of the song restrictions it raised (bits, in ModBossFight_Song's order)
    // The playable area (ModBossFight_KeepInPlay): where its boss last was inside it, whether that's known, whether the
    // last frame was a script's (the next isn't measured from there), and the arena its boss updates while it's up (the
    // owner's own, read only from the owner's calls)
    u8 goodSet;
    u8 scripted;
    Vec3f lastGood;
    struct ModBossArena* arena;
    u8 sealed; // In the sealing scroll (ModBossFight_Seal): its boss's Update says MODBOSSFIGHT_SEALED
} ModBossFightState;

static ModBossFightState sFight;

// CONTINUE_HERE: the game over's respawn point (respawn[RESPAWN_MODE_TOP]) as it was before a fight put its own in,
// the fight's own as it was written, and the boss whose fight it is. Not cleared with the scene: a game over reloads
// it, and the retry's fight must still put back the scene's own point, not the one it left
static u8 sContinueOn;
static RespawnData sContinueBefore;
static RespawnData sContinueFight;
static s16 sContinueBossId;

// The continue choice, after a game over back at a fight's point
typedef enum ModBossContinueAsk {
    /* 0 */ MODBOSSCONTINUE_NONE,
    /* 1 */ MODBOSSCONTINUE_WAITING, // For Link to be on his feet with nothing else going on
    /* 2 */ MODBOSSCONTINUE_ASKING   // The box is up, and Link is held
} ModBossContinueAsk;

static u8 sContinueAsk;
static u8 sRematch; // Link chose the fight: sContinueBossId's summoner takes it (ModBossFight_TakeRematch)

// Where he came in is right where the fight starts (this close, in the same room): there's nothing to choose
#define CONTINUE_SAME_PLACE 100.0f

// A blow of a boss's landed on Link, or his guard took one, since its last look (ModBoss_TakeLanded, _TakeBlocked)
static u8 sLanded;
static u8 sBlocked;

static void ModBossFight_OnSceneStart(void);

void ModBoss_OnSceneStart(PlayState* play) {
    // The old scene's bosses ended their fights in their Destroy, and a new scene starts its own clock and song
    // restrictions anyway
    bzero(&sFight, sizeof(sFight));
    sLanded = sBlocked = false;
    ModBossFight_OnSceneStart();
}

s32 ModBoss_TakeLanded(void) {
    s32 landed = sLanded;

    sLanded = false;
    return landed;
}

s32 ModBoss_TakeBlocked(void) {
    s32 blocked = sBlocked;

    sBlocked = false;
    return blocked;
}

void ModBoss_NoteLanded(void) {
    sLanded = true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The fight

s32 ModBoss_FightOn(void) {
    return sFight.owner != NULL;
}

s32 ModBoss_FightOnBesides(s16 actorId) {
    return (sFight.owner != NULL) && (sFight.ownerId != actorId);
}

// Whether `boss` (an actor that's here: it's the caller) owns the fight
static s32 ModBossFight_IsOwner(Actor* boss) {
    return (sFight.owner != NULL) && (sFight.owner == boss) && (sFight.ownerId == boss->id);
}

s32 ModBoss_IsFightBoss(Actor* actor) {
    return (actor != NULL) && ModBossFight_IsOwner(actor);
}

// Whether the fight's boss is still in the scene: the same actor in one of the lists, and still its id (the memory of
// one that's gone is handed to the next actor spawned)
static s32 ModBossFight_OwnerHere(PlayState* play) {
    Actor* actor;
    s32 i;

    for (i = 0; i < ACTORCAT_MAX; i++) {
        for (actor = play->actorCtx.actorLists[i].first; actor != NULL; actor = actor->next) {
            if (actor == sFight.owner) {
                return actor->id == sFight.ownerId;
            }
        }
    }
    return false;
}

// The song restrictions NO_SONGS raises. Any non-zero value refuses the song with the game's own text (z_message.c)
#define MODBOSSFIGHT_SONGS 4

static u8* ModBossFight_Song(PlayState* play, s32 i) {
    switch (i) {
        case 0:
            return &play->interfaceCtx.restrictions.songOfTime;
        case 1:
            return &play->interfaceCtx.restrictions.songOfDoubleTime;
        case 2:
            return &play->interfaceCtx.restrictions.invSongOfTime;
        default:
            return &play->interfaceCtx.restrictions.songOfSoaring;
    }
}

// Whether the game over's respawn point is still the one a fight put in
static s32 ModBossFight_ContinueIsOurs(void) {
    RespawnData* top = &gSaveContext.respawn[RESPAWN_MODE_TOP];

    return (top->entrance == sContinueFight.entrance) && (top->roomIndex == sContinueFight.roomIndex) &&
           (top->pos.x == sContinueFight.pos.x) && (top->pos.y == sContinueFight.pos.y) &&
           (top->pos.z == sContinueFight.pos.z);
}

// Whether the scene's own point is where the fight's is: the same entrance and room, and a few steps apart at most
static s32 ModBossFight_ContinueSamePlace(void) {
    return (sContinueBefore.entrance == sContinueFight.entrance) &&
           (sContinueBefore.roomIndex == sContinueFight.roomIndex) &&
           (Math_Vec3f_DistXYZ(&sContinueBefore.pos, &sContinueFight.pos) < CONTINUE_SAME_PLACE);
}

static void ModBossFight_OnSceneStart(void) {
    RespawnData* top = &gSaveContext.respawn[RESPAWN_MODE_TOP];

    // A choice not made is gone with the scene it was for
    sContinueAsk = MODBOSSCONTINUE_NONE;
    sRematch = false;
    if (!sContinueOn) {
        return;
    }
    // A game over (respawnFlag -6, read before Play_Init clears it) back to the fight's point: the boss puts it in
    // again when the fight begins again, and the scene's own is still kept. Anything else: the fight's point goes
    // (the respawn point outlives the scene, and a game over in the next one would send Link back here)
    if ((gSaveContext.respawnFlag == -6) && ModBossFight_ContinueIsOurs()) {
        // Link is asked where he wants to start, unless it's the same place either way. The Song of Soaring's "back to
        // the entrance" in a dungeon is a -6 to this point too, but brings him in as from an owl
        // (PLAYER_START_MODE_OWL, in the point's playerParams): that isn't a game over
        if ((((top->playerParams & 0xF00) >> 8) != PLAYER_START_MODE_OWL) && !ModBossFight_ContinueSamePlace()) {
            sContinueAsk = MODBOSSCONTINUE_WAITING;
        }
        return;
    }
    if (ModBossFight_ContinueIsOurs()) {
        gSaveContext.respawn[RESPAWN_MODE_TOP] = sContinueBefore;
    }
    sContinueOn = false;
}

// What `flags` ask for, put in place (only flags the fight doesn't hold yet)
static void ModBossFight_Hold(ModBossFight* fight, PlayState* play, s32 flags) {
    u8* restriction;
    s32 i;

    if (flags & MODBOSSFIGHT_HOLD_CLOCK) {
        // Held beside a time stop's, if it's on: the clock runs again only once both have let go
        ModClock_Hold(MODCLOCK_BY_FIGHT);
    }
    if (flags & MODBOSSFIGHT_NO_SONGS) {
        // Only the ones that weren't refused already (the lairs refuse some): those are left as they are at the end
        for (i = 0; i < MODBOSSFIGHT_SONGS; i++) {
            restriction = ModBossFight_Song(play, i);
            if (*restriction == 0) {
                *restriction = 1;
                sFight.songsRaised |= 1 << i;
            }
        }
    }
    if ((flags & MODBOSSFIGHT_HOLD_ROOM) && (sFight.room >= 0)) {
        // A clear from earlier in the visit taken back, and the room's clear held off for the fight (the kit's rooms:
        // one enemy more counted, so no minion dying can set it)
        Flags_UnsetClearTemp(play, sFight.room);
        ModBoss_HoldRoomClear(play, true);
    } else {
        flags &= ~MODBOSSFIGHT_HOLD_ROOM;
    }
    if (flags & MODBOSSFIGHT_CONTINUE_HERE) {
        // Not in a grotto (the game doesn't keep a point there either), and never over water or the void: Link would
        // drown or fall out again and again
        if ((play->sceneId == SCENE_KAKUSIANA) || !ModBoss_IsDryLand(play, &fight->continuePos)) {
            flags &= ~MODBOSSFIGHT_CONTINUE_HERE;
        } else {
            if (!sContinueOn) {
                sContinueBefore = gSaveContext.respawn[RESPAWN_MODE_TOP];
                sContinueOn = true;
            }
            Play_SetRespawnData(play, RESPAWN_MODE_TOP, gSaveContext.save.entrance, play->roomCtx.curRoom.num,
                                PLAYER_PARAMS(0xFF, PLAYER_START_MODE_B), &fight->continuePos, fight->continueYaw);
            sContinueFight = gSaveContext.respawn[RESPAWN_MODE_TOP];
            sContinueBossId = sFight.ownerId;
        }
    }
    sFight.flags |= flags;
}

// The fight's over: what it changed is put back, and it's no one's
static void ModBossFight_Release(PlayState* play, s32 won) {
    s32 i;

    if (sFight.flags & MODBOSSFIGHT_HOLD_ROOM) {
        ModBoss_HoldRoomClear(play, false);
        if (won && !ModBoss_SceneEnding(play)) {
            Flags_SetClearTemp(play, sFight.room);
        }
    }
    // Only what the fight raised: the lairs' blue warp raises some of the same ones itself
    for (i = 0; i < MODBOSSFIGHT_SONGS; i++) {
        if (sFight.songsRaised & (1 << i)) {
            *ModBossFight_Song(play, i) = 0;
        }
    }
    // While the scene is being taken down the point stays: after a game over Link comes back to the fight. The next
    // scene's start sorts out which it is
    if ((sFight.flags & MODBOSSFIGHT_CONTINUE_HERE) && play->state.running) {
        if (ModBossFight_ContinueIsOurs()) {
            gSaveContext.respawn[RESPAWN_MODE_TOP] = sContinueBefore;
        }
        sContinueOn = false;
    }
    // A void-out's point the fight set (ModBoss_SetRespawn), likewise
    ModBoss_ClearRespawn(play);
    ModClock_Release(MODCLOCK_BY_FIGHT);
    // Every ability back to its own rule
    ModBossRules_OnEnd();
    bzero(&sFight, sizeof(sFight));
}

s32 ModBossFight_Begin(ModBossFight* fight, PlayState* play, Actor* boss, s32 flags) {
    if (ModBossFight_IsOwner(boss)) {
        // CONTINUE_HERE again: the point moves to where continuePos is now
        ModBossFight_Hold(fight, play, (flags & ~sFight.flags) | (flags & MODBOSSFIGHT_CONTINUE_HERE));
        return true;
    }
    if (sFight.owner != NULL) {
        if (ModBossFight_OwnerHere(play)) {
            return false;
        }
        // Its boss went without ending it
        ModBossFight_Release(play, false);
    }
    // The fight's on again before the continue choice could be asked: it's been made
    if (sContinueAsk == MODBOSSCONTINUE_WAITING) {
        sContinueAsk = MODBOSSCONTINUE_NONE;
    }
    sFight.owner = boss;
    sFight.ownerId = boss->id;
    sFight.room = (boss->room >= 0) ? boss->room : play->roomCtx.curRoom.num;
    sFight.goodSet = false;
    sFight.scripted = true;
    sFight.arena = NULL;
    fight->heldBack = false;
    // Its rules, read now (a call again by the owner reads nothing: its budgets go on from where they are)
    ModBossRules_OnBegin(&fight->rules);
    ModBossFight_Hold(fight, play, flags);
    return true;
}

u32 gModBossHeldBack;

void ModBossFight_NoteArena(Actor* boss, ModBossArena* arena) {
    if (ModBossFight_IsOwner(boss)) {
        sFight.arena = arena->on ? arena : NULL;
    }
}

s32 ModBoss_PlayerMayStand(PlayState* play, Vec3f* pos) {
    // Inside the fight's arena (its playable area), as its update keeps him
    return !ModBoss_FightOn() || (sFight.arena == NULL) || !sFight.arena->on ||
           ModBossArena_Contains(sFight.arena, pos, ModBoss_PlayerMargin(GET_PLAYER(play)));
}

// The playable area: lines between two places are tested this high over each, and the floor under the boss is looked
// for from this high over it (sunk into a slope, or a little way under the ground as he rises out of it)
#define BOUNDS_CHEST 50.0f
#define BOUNDS_ABOVE 100.0f

/**
 * The boss kept in the playable area (mod_boss.h): put back where it last was inside, unless a script is moving it
 */
static void ModBossFight_KeepInPlay(ModBossFight* fight, PlayState* play, Actor* boss) {
    Vec3f from;
    Vec3f to;
    s32 out = false;
    f32 reach = (fight->reach > 0.0f) ? fight->reach : MODBOSS_REACH;

    fight->heldBack = false;
    if ((fight->roam > 0) || (play->csCtx.state != CS_STATE_IDLE)) {
        // A script's: the boss goes where it's sent. The first frame after isn't measured from before it
        if (fight->roam > 0) {
            fight->roam--;
        }
        sFight.scripted = true;
        return;
    }
    if (ModBoss_FloorBelow(play, &boss->world.pos, BOUNDS_ABOVE) <= BGCHECK_Y_MIN) {
        // Nothing under it: off the world's edge, over a hole in it, or deep under the ground
        out = true;
    } else if ((sFight.arena != NULL) && (ModBossArena_EdgeDist(sFight.arena, &boss->world.pos, NULL) < -reach)) {
        // Too far out of its arena
        out = true;
    } else if (sFight.goodSet && !sFight.scripted) {
        // Through a wall or a ceiling of the scene's own since it was last in: a face of it turned towards where it was,
        // between there and here (a moving platform's, or an actor's, isn't the edge of anything)
        from = sFight.lastGood;
        from.y += BOUNDS_CHEST;
        to = boss->world.pos;
        to.y += BOUNDS_CHEST;
        if (ModBoss_SceneFaceBetween(play, &from, &to)) {
            out = true;
        }
    }
    sFight.scripted = false;
    if (!out) {
        sFight.lastGood = boss->world.pos;
        sFight.goodSet = true;
        return;
    }
    if (sFight.goodSet) {
        boss->world.pos = sFight.lastGood;
    } else if (sFight.arena != NULL) {
        // Never inside yet (it began out of it): its arena's the playable area it knows
        ModBossArena_KeepInside(sFight.arena, &boss->world.pos, -reach);
    } else {
        // Nowhere it's known to be inside: left as it is
        return;
    }
    boss->prevPos = boss->world.pos;
    boss->speed = 0.0f;
    boss->velocity.x = boss->velocity.z = 0.0f;
    if (boss->velocity.y > 0.0f) {
        boss->velocity.y = 0.0f;
    }
    fight->heldBack = true;
    gModBossHeldBack++;
}

s32 ModBossFight_Update(ModBossFight* fight, PlayState* play, Actor* boss) {
    Player* player = GET_PLAYER(play);

    if (!ModBossFight_IsOwner(boss)) {
        return MODBOSSFIGHT_NOT_MINE;
    }
    // Sealed: the boss ends its fight as its defeat would (nothing else asked of it now: it's in the scroll)
    if (sFight.sealed) {
        return MODBOSSFIGHT_SEALED;
    }
    ModBossFight_KeepInPlay(fight, play, boss);
    // Held again every frame: some of the game's actors start the clock when they're done with it (ModClock_Hold)
    if (sFight.flags & MODBOSSFIGHT_HOLD_CLOCK) {
        ModClock_Hold(MODCLOCK_BY_FIGHT);
    }
    // In another room: only once the move's done (until then curRoom can be the room he's walking towards)
    if ((sFight.room >= 0) && ModRoom_Settled(play) && (play->roomCtx.curRoom.num != sFight.room)) {
        return MODBOSSFIGHT_LINK_LEFT;
    }
    if ((fight->leash > 0.0f) && (Math_Vec3f_DistXZ(&player->actor.world.pos, &boss->world.pos) > fight->leash)) {
        return MODBOSSFIGHT_LINK_LEFT;
    }
    return MODBOSSFIGHT_ON;
}

void ModBossFight_End(ModBossFight* fight, PlayState* play, Actor* boss, s32 won) {
    if (ModBossFight_IsOwner(boss)) {
        ModBossFight_Release(play, won);
    }
}

void ModBossFight_Seal(void) {
    if (sFight.owner != NULL) {
        sFight.sealed = true;
    }
}

Actor* ModBossFight_Boss(PlayState* play) {
    return ((sFight.owner != NULL) && ModBossFight_OwnerHere(play)) ? sFight.owner : NULL;
}

s32 ModBossFight_TakeRematch(s16 actorId) {
    if (sRematch && (sContinueBossId == actorId)) {
        sRematch = false;
        return true;
    }
    return false;
}

/**
 * The continue choice: asked on the first frame Link is on his feet with nothing else going on, after a game over back
 * at a fight's point (ModBossFight_OnSceneStart). He's held, and the enemies with him, while the box is up
 */
static void ModBossFight_AskContinue(PlayState* play, Player* player) {
    if (sContinueAsk == MODBOSSCONTINUE_WAITING) {
        if (ModLink_CanAct(play, MOD_LINK_CUTSCENE_CAN_START | MOD_LINK_ON_GROUND | MOD_LINK_TIME_MOVES)) {
            Player_SetCsActionWithHaltedActors(play, NULL, PLAYER_CSACTION_MOD_HOLD);
            Message_StartTextbox(play, MOD_BOSS_TEXT_CONTINUE, NULL);
            sContinueAsk = MODBOSSCONTINUE_ASKING;
        }
        return;
    }
    if (sContinueAsk != MODBOSSCONTINUE_ASKING) {
        return;
    }
    if (Message_GetState(&play->msgCtx) == TEXT_STATE_NONE) {
        // Something else closed it: he stays where he is, as if he'd chosen the fight
        ModHold_LetGo(play, NULL);
        sRematch = true;
        sContinueAsk = MODBOSSCONTINUE_NONE;
        return;
    }
    if ((Message_GetState(&play->msgCtx) != TEXT_STATE_CHOICE) || !Message_ShouldAdvance(play)) {
        return;
    }
    Audio_PlaySfx_MessageDecide();
    Message_CloseTextbox(play);
    sContinueAsk = MODBOSSCONTINUE_NONE;
    if (play->msgCtx.choiceIndex == 0) {
        // Back into the fight: nothing else changes, and the boss's waiting state takes it from here
        ModHold_LetGo(play, NULL);
        sRematch = true;
        return;
    }
    // Where he came in: the scene's own point back, and the game over's own way there (z_game_over.c), so he arrives
    // as from a game over, with no damage (a void-out's -1 would cost a heart). He stays held through the fade. The
    // fight's point is gone, so the next scene's start asks nothing
    gSaveContext.respawn[RESPAWN_MODE_TOP] = sContinueBefore;
    sContinueOn = false;
    func_80169F78(play);
    if (gSaveContext.respawnFlag != -7) {
        gSaveContext.respawnFlag = -6;
    }
    gSaveContext.nextTransitionType = TRANS_TYPE_FADE_BLACK;
}

void ModBoss_UpdatePost(PlayState* play, Player* player) {
    // A boss that went without ending its fight (it would hold the clock, the songs and Link's respawn, and keep every
    // other fight from beginning, for the rest of the scene)
    if ((sFight.owner != NULL) && !ModBossFight_OwnerHere(play)) {
        ModBossFight_Release(play, false);
    }
    ModBossFight_AskContinue(play, player);
}

// ---------------------------------------------------------------------------------------------------------------------
// Helpers

s32 ModBoss_TimeStopped(void) {
    // No time stop in the kit: a mod that adds one answers here
    return false;
}

void ModBoss_Offset(Vec3f* dest, Vec3f* from, s16 yaw, f32 dist, f32 side, f32 height) {
    dest->x = from->x + Math_SinS(yaw) * dist + Math_CosS(yaw) * side;
    dest->y = from->y + height;
    dest->z = from->z + Math_CosS(yaw) * dist - Math_SinS(yaw) * side;
}

s32 ModBoss_CanStartCutscene(PlayState* play) {
    Player* player = GET_PLAYER(play);

    return (play->transitionMode == TRANS_MODE_OFF) && (play->transitionTrigger == TRANS_TRIGGER_OFF) &&
           !Play_InCsMode(play) && (Message_GetState(&play->msgCtx) == TEXT_STATE_NONE) &&
           (player->csAction == PLAYER_CSACTION_NONE) &&
           !(player->stateFlags1 & (PLAYER_STATE1_800000 | PLAYER_STATE1_DEAD)) &&
           !(ModAbility_Active(play) & MOD_HOLDS_LINK) && !ModBoss_TimeStopped() &&
           // What Play_InCsMode doesn't see: the game's camera cutscenes (CutsceneManager), a room loading, a fairy
           // bringing Link round (the game over's own fade), the ocarina
           (CutsceneManager_GetCurrentCsId() == CS_ID_NONE) && (play->roomCtx.status == 0) &&
           (play->gameOverCtx.state == GAMEOVER_INACTIVE) && !(player->stateFlags2 & PLAYER_STATE2_USING_OCARINA) &&
           // A sub-camera free for its camera
           ModBossCam_Free(play);
}

u32 ModBoss_PlayerSituation(PlayState* play) {
    Player* player = GET_PLAYER(play);
    u32 s = 0;

    // Swimming at the surface or under it; diving under it (Zora or not)
    if (player->stateFlags1 & PLAYER_STATE1_8000000) {
        s |= MODBOSS_LINK_SWIMMING;
    }
    if (player->stateFlags2 & (PLAYER_STATE2_400 | PLAYER_STATE2_800)) {
        s |= MODBOSS_LINK_DIVING;
    }
    // A ladder or vines (200000), climbing a ledge (4), pulling himself up (4000); hanging from a ledge (2000)
    if (player->stateFlags1 & (PLAYER_STATE1_200000 | PLAYER_STATE1_4 | PLAYER_STATE1_4000)) {
        s |= MODBOSS_LINK_CLIMBING;
    }
    if (player->stateFlags1 & PLAYER_STATE1_2000) {
        s |= MODBOSS_LINK_HANGING;
    }
    if (player->stateFlags1 & PLAYER_STATE1_800000) {
        s |= MODBOSS_LINK_ON_EPONA;
    }
    if (ModVehicle_Driving()) {
        s |= MODBOSS_LINK_DRIVING;
        // Inside a body that takes his blows (the vehicle kit's: the disguise mask's colossus)
        if (ModVehicle_Body(play) != NULL) {
            s |= MODBOSS_LINK_COLOSSUS;
        }
    }
    if (player->stateFlags3 & PLAYER_STATE3_FLYING_WITH_HOOKSHOT) {
        s |= MODBOSS_LINK_HOOKSHOT;
    }
    // Held (STATE2_80, set by the grab), or with a parent that isn't the hook, Epona or a vehicle. The parent is only
    // compared, never read: a grabber that's gone leaves it behind
    if ((player->stateFlags2 & PLAYER_STATE2_80) ||
        ((player->actor.parent != NULL) &&
         !(s & (MODBOSS_LINK_HOOKSHOT | MODBOSS_LINK_ON_EPONA | MODBOSS_LINK_DRIVING)))) {
        s |= MODBOSS_LINK_GRABBED;
    }
    // Goron: rolled up (cleared every frame, set again by the roll), and with spikes
    if (player->stateFlags3 & PLAYER_STATE3_1000) {
        s |= MODBOSS_LINK_CURLED;
    }
    if (player->stateFlags3 & PLAYER_STATE3_80000) {
        s |= MODBOSS_LINK_SPIKES;
    }
    // Deku: all the way down in a flower; launched from one, or gliding
    if (player->stateFlags3 & PLAYER_STATE3_100) {
        s |= MODBOSS_LINK_IN_FLOWER;
    }
    if (player->stateFlags3 & (PLAYER_STATE3_200 | PLAYER_STATE3_2000)) {
        s |= MODBOSS_LINK_GLIDING;
    }
    // Zora: unk_B62 is the barrier's strength
    if ((player->transformation == PLAYER_FORM_ZORA) && (player->unk_B62 != 0)) {
        s |= MODBOSS_LINK_BARRIER;
    }
    // A guard up (STATE1_400000, set again each frame by the action), or the disguise's guard (a negative timer)
    if ((player->stateFlags1 & PLAYER_STATE1_400000) || (player->invincibilityTimer < 0)) {
        s |= MODBOSS_LINK_GUARDING;
    }
    if (player->stateFlags1 & PLAYER_STATE1_100000) {
        s |= MODBOSS_LINK_AIMING;
    }
    if (player->stateFlags2 & PLAYER_STATE2_USING_OCARINA) {
        s |= MODBOSS_LINK_OCARINA;
    }
    // Talking, getting an item (400), changing form (2) or mask (100), an item's own scene (10000000), and the state
    // Player_InCsMode counts as one too
    if ((player->stateFlags1 & (PLAYER_STATE1_TALKING | PLAYER_STATE1_400 | PLAYER_STATE1_2 | PLAYER_STATE1_100 |
                                PLAYER_STATE1_10000000)) ||
        (player->unk_AA5 == PLAYER_UNKAA5_5)) {
        s |= MODBOSS_LINK_BUSY;
    }
    // Knocked back (every knockback sets 4000000), frozen in ice (STATE2_4000), or stopped
    if ((player->stateFlags1 & PLAYER_STATE1_4000000) || (player->stateFlags2 & PLAYER_STATE2_4000) ||
        (player->actor.freezeTimer > 0)) {
        s |= MODBOSS_LINK_DOWN;
    }
    if ((player->stateFlags1 & PLAYER_STATE1_DEAD) || (gSaveContext.save.saveInfo.playerData.health == 0)) {
        s |= MODBOSS_LINK_DEAD;
    }
    if ((player->csAction != PLAYER_CSACTION_NONE) || (play->csCtx.state != CS_STATE_IDLE)) {
        s |= MODBOSS_LINK_CUTSCENE;
    }
    if (player->stateFlags1 & PLAYER_STATE1_CARRYING_ACTOR) {
        s |= MODBOSS_LINK_CARRYING;
    }
    if (player->currentMask == PLAYER_MASK_STONE) {
        s |= MODBOSS_LINK_STONE_MASK;
    }
    if (player->currentMask == PLAYER_MASK_GIANT) {
        s |= MODBOSS_LINK_GIANT;
    }
    // A positive timer after a hit (a negative one is the disguise's guard, above), or the game's immunity
    if ((player->invincibilityTimer > 0) || (player->stateFlags3 & PLAYER_STATE3_400000)) {
        s |= MODBOSS_LINK_INVINCIBLE;
    }
    if (ModBoss_TimeStopped()) {
        s |= MODBOSS_LINK_TIME_STOPPED;
    }
    if (Message_GetState(&play->msgCtx) != TEXT_STATE_NONE) {
        s |= MODBOSS_LINK_TEXT;
    }
    if ((play->transitionTrigger != TRANS_TRIGGER_OFF) || (play->transitionMode != TRANS_MODE_OFF)) {
        s |= MODBOSS_LINK_TRANSITION;
    }
    if ((player->meleeWeaponState != 0) && ((player->meleeWeaponAnimation == PLAYER_MWA_JUMPSLASH_START) ||
                                            (player->meleeWeaponAnimation == PLAYER_MWA_JUMPSLASH_FINISH))) {
        s |= MODBOSS_LINK_JUMP_ATTACK;
    }
    // Last: off the ground, and not for one of the reasons above
    if (!(player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) &&
        !(s & (MODBOSS_LINK_SWIMMING | MODBOSS_LINK_ON_EPONA | MODBOSS_LINK_DRIVING | MODBOSS_LINK_HANGING |
               MODBOSS_LINK_CLIMBING | MODBOSS_LINK_GRABBED | MODBOSS_LINK_HOOKSHOT))) {
        s |= MODBOSS_LINK_AIRBORNE;
    }
    return s;
}

// (mod_boss.h: the blow of the kit's own pieces, the projectiles' overlay kits' too)
s32 ModBoss_StrikeWith(PlayState* play, Actor* boss, Vec3f* from, s16 yaw, s32 damage, s32 react, s32 flags,
                       f32 knockback, f32 shove) {
    ModBossHit hit;

    hit.damage = damage;
    hit.react = react;
    hit.flags = flags;
    hit.knockback = knockback;
    hit.lift = 0.0f;
    hit.shove = shove;
    hit.guardFx = MOD_GUARDFX_NONE;
    return ModStrike(play, boss, &hit, from, yaw);
}

void ModBoss_ShovePlayer(PlayState* play, s16 yaw, f32 speed) {
    Player* player = GET_PLAYER(play);

    // Player's own push (as the game's bosses shove a shielded Link): no hit reaction, so the shield stays up
    sBlocked = true;
    player->pushedYaw = yaw;
    player->pushedSpeed = speed;
}

void ModBoss_FlashLightning(PlayState* play) {
    // The sky's own lightning, now: the environment otherwise waits a random while (delayTimer up to 500) to flash.
    // A storm already on (the third day's) is left on
    if (play->envCtx.lightningState == LIGHTNING_OFF) {
        play->envCtx.lightningState = LIGHTNING_LAST;
    }
    gLightningStrike.delayTimer = 501.0f;
}

void ModBoss_MovePlayer(PlayState* play, Vec3f* pos, s16 yaw) {
    Player* player = GET_PLAYER(play);

    // On Epona, the horse is what carries him: it goes too
    if ((player->stateFlags1 & PLAYER_STATE1_800000) && (player->rideActor != NULL)) {
        player->rideActor->world.pos = *pos;
        player->rideActor->prevPos = *pos;
        player->rideActor->shape.rot.y = player->rideActor->world.rot.y = yaw;
        player->rideActor->speed = 0.0f;
    }
    // home.pos too, with prevPos: the ground and wall checks go from the last frame's place to this one, and every wall
    // between would stop him. Player keeps that place in home.pos (saved at the end of his update, made his prevPos at
    // the start of the next: z_player.c), so prevPos alone is thrown away, and a long move was tested against every
    // wall on the way and stopped at the first (the first boss's drag to the lower arena left Link outside the ring)
    player->actor.world.pos = *pos;
    player->actor.prevPos = *pos;
    player->actor.home.pos = *pos;
    player->actor.shape.rot.y = player->actor.world.rot.y = player->yaw = yaw;
    // (His speed too: Player makes actor.speed from it again as he moves)
    player->actor.speed = player->speedXZ = 0.0f;
    player->actor.velocity.y = 0.0f;
    // Not a fall, whatever the height he was at
    player->fallStartHeight = (s16)pos->y;
    player->fallDistance = 0;
}

void ModBoss_SweepEnemies(PlayState* play, Vec3f* centre, f32 radius, f32 lift) {
    Player* player = GET_PLAYER(play);
    Actor* actor = play->actorCtx.actorLists[ACTORCAT_ENEMY].first;
    // A toss, and a sweep beyond, spare what the gathering can't touch too (the march's flattening, a colossus's stomp)
    u32 spare = ((lift > 0.0f) || (radius < 0.0f)) ? (MOD_ACTOR_FIGHT_KEEPS | MOD_ACTOR_GATHER_IMMUNE)
                                                   : MOD_ACTOR_FIGHT_KEEPS;
    f32 dist;

    while (actor != NULL) {
        // Killed actors stay in the list until the end of the frame
        Actor* next = actor->next;

        // (Not one that has hold of Link: he'd be left held. Nor a fight's own: ModBoss_ClaimActor)
        if ((actor->update != NULL) && (actor != player->actor.parent) && !ModActor_Has(actor, spare)) {
            dist = Math_Vec3f_DistXZ(&actor->world.pos, centre);
            if ((radius < 0.0f) ? (dist > -radius) : (dist < radius)) {
                if (lift > 0.0f) {
                    actor->velocity.y = lift;
                } else {
                    ModFx_Vanish(play, &actor->world.pos, 20.0f, true);
                    Actor_Kill(actor);
                }
            }
        }
        actor = next;
    }
}

void ModFx_Explode(PlayState* play, Actor* boss, Vec3f* pos, f32 radius, s32 damage, s16 quake) {
    s16 scale = CLAMP(radius * 0.9f, 40.0f, 200.0f);
    s32 count = (radius > 100.0f) ? 3 : 1;
    s32 i;

    for (i = 0; i < count; i++) {
        Vec3f p;

        p.x = pos->x + Rand_CenteredFloat(radius * 0.6f);
        p.y = pos->y + Rand_ZeroFloat(radius * 0.3f);
        p.z = pos->z + Rand_CenteredFloat(radius * 0.6f);
        EffectSsBomb2_SpawnLayered(play, &p, &gZeroVec3f, &gZeroVec3f, scale, scale / 5);
    }
    EffectSsBlast_SpawnWhiteShockwave(play, pos, &gZeroVec3f, &gZeroVec3f);
    SoundSource_PlaySfxAtFixedWorldPos(play, pos, 40,
                                       (radius > 100.0f) ? NA_SE_IT_BIG_BOMB_EXPLOSION : NA_SE_IT_BOMB_EXPLOSION);
    if (quake > 0) {
        ModBoss_Quake(boss, play, quake, 10 + quake * 2);
    }
    if (damage > 0) {
        Vec3f feet;
        Vec3f chest;
        f32 wide;

        // (Where the kit's pieces find him: his chest, or a body's that takes his blows, its width counted)
        wide = ModBoss_PlayerMark(play, &feet, &chest);
        if (Math_Vec3f_DistXYZ(&chest, pos) < radius + wide) {
            ModBoss_StrikeWith(play, boss, pos, Math_Vec3f_Yaw(pos, &chest), damage, MOD_REACT_KNOCKDOWN, 0,
                               CLAMP_MAX(8.0f + radius * 0.04f, 16.0f), 0.0f);
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Flames, streaks and the sky

// A streak: two crossed strips, 60 across, trailing back 900 along -Z from where it is (ModBoss_DrawStreak stretches it
// from one point to another; the shots kit, kit/mod_boss_shots.inc.c, draws it at its SHOT_SCALE)
static Vtx sShotVtx[] = {
    VTX(-30, 0, 0, 0, 0, 255, 255, 255, 255),  VTX(30, 0, 0, 0, 0, 255, 255, 255, 255),
    VTX(30, 0, -900, 0, 0, 255, 255, 255, 255), VTX(-30, 0, -900, 0, 0, 255, 255, 255, 255),
    VTX(0, -30, 0, 0, 0, 255, 255, 255, 255),  VTX(0, 30, 0, 0, 0, 255, 255, 255, 255),
    VTX(0, 30, -900, 0, 0, 255, 255, 255, 255), VTX(0, -30, -900, 0, 0, 255, 255, 255, 255),
};

Gfx gModBossStreakDL[] = {
    gsSPVertex(sShotVtx, 8, 0),
    gsSP2Triangles(0, 1, 2, 0, 0, 2, 3, 0),
    gsSP2Triangles(4, 5, 6, 0, 4, 6, 7, 0),
    gsSPEndDisplayList(),
};

void ModFx_DrawFlame(PlayState* play, Vec3f* pos, f32 scale, u8* prim, u8* env, s16 frame) {
    s16 camYaw = Camera_GetCamDirYaw(GET_ACTIVE_CAM(play));

    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL25_Xlu(play->state.gfxCtx);
    gSPSegment(POLY_XLU_DISP++, 0x08,
               Gfx_TwoTexScroll(play->state.gfxCtx, 0, 0, 0, 0x20, 0x40, 1, 0, (frame * -20) & 0x1FF, 0x20, 0x80));
    gDPSetPrimColor(POLY_XLU_DISP++, 0x80, 0x80, prim[0], prim[1], prim[2], 255);
    gDPSetEnvColor(POLY_XLU_DISP++, env[0], env[1], env[2], 0);
    Matrix_Translate(pos->x, pos->y, pos->z, MTXMODE_NEW);
    Matrix_RotateYS(BINANG_ROT180(camYaw), MTXMODE_APPLY);
    Matrix_Scale(scale * 1.3f, scale, scale, MTXMODE_APPLY);
    MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_XLU_DISP++, gEffFire1DL);

    CLOSE_DISPS(play->state.gfxCtx);
}

void ModBoss_StreakSetup(PlayState* play) {
    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL25_Xlu(play->state.gfxCtx);
    gDPSetCombineLERP(POLY_XLU_DISP++, 0, 0, 0, PRIMITIVE, 0, 0, 0, PRIMITIVE, 0, 0, 0, COMBINED, 0, 0, 0, COMBINED);
    // Translucent, with the alpha given (setup 25's own render mode is opaque)
    gDPSetRenderMode(POLY_XLU_DISP++, G_RM_FOG_SHADE_A, G_RM_AA_ZB_XLU_SURF2);
    gSPClearGeometryMode(POLY_XLU_DISP++, G_CULL_BACK | G_LIGHTING);

    CLOSE_DISPS(play->state.gfxCtx);
}

void ModBoss_DrawStreak(PlayState* play, Vec3f* from, Vec3f* to, f32 width, u8 r, u8 g, u8 b, u8 a) {
    f32 length = Math_Vec3f_DistXYZ(from, to);

    if (length < 1.0f) {
        return;
    }

    OPEN_DISPS(play->state.gfxCtx);

    gDPSetPrimColor(POLY_XLU_DISP++, 0, 0, r, g, b, a);
    // The streak trails back along -Z from `to`, to reach `from`
    Matrix_Translate(to->x, to->y, to->z, MTXMODE_NEW);
    Matrix_RotateYS(Math_Vec3f_Yaw(from, to), MTXMODE_APPLY);
    Matrix_RotateXS(Math_Vec3f_Pitch(from, to), MTXMODE_APPLY);
    Matrix_Scale(width / 60.0f, width / 60.0f, length / 900.0f, MTXMODE_APPLY);
    MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_XLU_DISP++, gModBossStreakDL);

    CLOSE_DISPS(play->state.gfxCtx);
}
