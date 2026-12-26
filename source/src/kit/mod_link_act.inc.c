/*
 * File: mod_link_act.inc.c
 * Description: Mod - Link in a cutscene, an overlay kit (see mod_boss_link.h, "Link, held by a cutscene")
 *
 * What a cutscene does with Link besides holding him: a part of an animation of his at a speed and a blend, his face,
 * his voice, where it puts him each frame and the way he turns; and Tatl kept at a point of its own (ModTatl_HoldAt).
 * Compiled into each actor that uses them, its C file including mod_boss.h (or mod_event.h), then this file
 * (#include "kit/mod_link_act.inc.c"). Static, so two overlays that include it never define one symbol; UNUSED, so an
 * actor that calls only some of them gets no warning for the rest. The pieces every cutscene needs (ModBoss_PlayerAct, _PlayerFace, _PlayerIsHeld, the queued
 * ModBossCam_PlayerActOnHold) are the code segment's.
 *
 * All of it is called from its actor's own update, so frozen with it in stopped time.
 */

#ifndef MOD_LINK_ACT_INC_C
#define MOD_LINK_ACT_INC_C
// (Guarded: the give kit includes it too, so an actor may include both)

#include "mod_boss.h"

/**
 * Link, held, plays `anim` (a PlayerAnimationHeader: gPlayerAnim_*) from `startFrame` to `endFrame` (below 0: its last
 * frame) at `speed` (0 holds `startFrame`: a pose), ANIMMODE_* `mode`, blending in over `morph` frames (negative: the
 * game's smooth blend; 0 cuts). Only where ModBoss_PlayerAct plays one (the kit's hold begun, not the game's wait, not
 * on Epona or at the wheel): false, and nothing played, otherwise
 */
static UNUSED s32 ModBoss_PlayerActEx(PlayState* play, void* anim, f32 speed, f32 startFrame, f32 endFrame, u8 mode,
                                     f32 morph) {
    Player* player = GET_PLAYER(play);

    if (!ModBoss_PlayerIsHeld(play) || (player->csAction != PLAYER_CSACTION_MOD_HOLD) ||
        (player->stateFlags1 & PLAYER_STATE1_8000000)) {
        return false;
    }
    PlayerAnimation_Change(play, &player->skelAnime, anim, speed, startFrame,
                           (endFrame < 0.0f) ? Animation_GetLastFrame(anim) : endFrame, mode, morph);
    return true;
}

/**
 * Link in a cutscene action of the game's own, `csAction` (PLAYER_CSACTION_*: a hold that isn't the kit's), plays `anim`
 * once at `speed` in the place of that action's own animation, and stays on its last frame: asked every frame. False,
 * and nothing played, outside that action and in its first frame, which starts its own
 */
static UNUSED s32 ModBoss_PlayerActInstead(PlayState* play, s32 csAction, void* anim, f32 speed) {
    Player* player = GET_PLAYER(play);

    if ((player->csAction != csAction) || (player->prevCsAction != csAction)) {
        return false;
    }
    if (player->skelAnime.animation != anim) {
        PlayerAnimation_Change(play, &player->skelAnime, anim, speed, 0.0f, Animation_GetLastFrame(anim), ANIMMODE_ONCE,
                               -6.0f);
    }
    return true;
}

/**
 * Link, held, plays `anim` at `speed` (ANIMMODE_* `mode`, the game's -5 blend) now if the hold has taken him, or once
 * it has: kept in `wait`, played by ModBoss_PlayerActWaiting (mod_boss_link.h, ModLinkActWait)
 */
static UNUSED void ModBoss_PlayerActLater(ModLinkActWait* wait, PlayState* play, void* anim, f32 speed, u8 mode) {
    wait->anim = anim;
    wait->speed = speed;
    wait->mode = mode;
    if (ModBoss_PlayerActEx(play, anim, speed, 0.0f, -1.0f, mode, -5.0f)) {
        wait->anim = NULL;
    }
}

static UNUSED void ModBoss_PlayerActWaiting(ModLinkActWait* wait, PlayState* play) {
    if ((wait->anim != NULL) && ModBoss_PlayerActEx(play, wait->anim, wait->speed, 0.0f, -1.0f, wait->mode, -5.0f)) {
        wait->anim = NULL;
    }
}

static UNUSED void ModBoss_PlayerActForget(ModLinkActWait* wait) {
    wait->anim = NULL;
}

/**
 * Link's face for this frame (PLAYER_FACE_*): the animation's own face for the frame is set aside too, in case it sets
 * one. Every frame it's to show, after his animation has played (from the actor's update, which comes after his)
 */
static UNUSED void ModBoss_PlayerSetFace(PlayState* play, s32 face) {
    Player* player = GET_PLAYER(play);
    PlayerAnimationFrame* frame = (PlayerAnimationFrame*)player->skelAnime.jointTable;

    player->actor.shape.face = face;
    frame->appearanceInfo = 0;
}

/**
 * Link's voice: `sfxId` (NA_SE_VO_LI_*), as his form and age say it (their voice's offset)
 */
static UNUSED void ModBoss_PlayerVoice(PlayState* play, u16 sfxId) {
    Player* player = GET_PLAYER(play);

    Player_PlaySfx(player, sfxId + player->ageProperties->voiceSfxIdOffset);
}

/**
 * Link, held, put at `pos` facing `yaw`, still: every frame a cutscene moves him (a walk it drives, a spot it keeps him
 * on), after his own update so it's where he's drawn. His place a frame ago too, so nothing between the two is taken
 * for a move he made. Only once the kit's hold has begun (ModBoss_PlayerIsHeld): false, and nothing moved, otherwise.
 * A jump far across walls is ModBoss_MovePlayer's (mod_boss.h)
 */
static UNUSED s32 ModBoss_PlayerPlace(PlayState* play, Vec3f* pos, s16 yaw) {
    Player* player = GET_PLAYER(play);

    if (!ModBoss_PlayerIsHeld(play)) {
        return false;
    }
    player->actor.world.pos = player->actor.prevPos = *pos;
    player->actor.velocity.y = 0.0f;
    player->actor.speed = 0.0f;
    player->speedXZ = 0.0f;
    ModBoss_PlayerFace(play, yaw);
    return true;
}

/**
 * Link turned towards `yaw` by `step` a frame (scaled with the frame rate, as the game's own turns): his shape, his
 * movement and Player's own heading together. Held or not (a cursor that keeps him facing what it holds). True once
 * he faces it
 */
static UNUSED s32 ModBoss_PlayerTurn(PlayState* play, s16 yaw, s16 step) {
    Player* player = GET_PLAYER(play);
    s16 now = player->actor.shape.rot.y;
    s32 done = Math_ScaledStepToS(&now, yaw, step);

    ModBoss_PlayerFace(play, now);
    return done;
}


/**
 * Tatl kept at `pos` this frame, still (a cutscene that has her fly a path of its own: she dives into him, hovers over
 * him): every frame she's held, from the actor's update; let go by no longer calling it, when her own flight takes
 * her back to Link. False (nothing moved) when she isn't out
 */
static UNUSED s32 ModTatl_HoldAt(PlayState* play, Vec3f* pos) {
    Actor* tatl = GET_PLAYER(play)->tatlActor;

    if (tatl == NULL) {
        return false;
    }
    tatl->world.pos = *pos;
    tatl->velocity.x = tatl->velocity.y = tatl->velocity.z = 0.0f;
    return true;
}

#endif
