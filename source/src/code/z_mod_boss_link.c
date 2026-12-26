/*
 * File: z_mod_boss_link.c
 * Description: Mod - the boss kit's part about Link (see mod_boss_link.h)
 *
 * The kit's pieces about Link, in the order the header gives them. Everything here runs from a boss's own update, so
 * a time stop freezes it with the boss; the dispatcher's row (in stopped time too) says what it does at its function.
 */

#include "global.h"
#include "overlays/actors/ovl_Arms_Hook/z_arms_hook.h"
#include "overlays/actors/ovl_En_Horse/z_en_horse.h"
#include "overlays/effects/ovl_Effect_Ss_Hitmark/z_eff_ss_hitmark.h"
#include "mod_vehicle.h"
#include "mod_link.h"
#include "mod_boss.h"

// Frames in a row Link has to be ready before the cutscene gate opens: not the frame he lands, or a knockback's last
#define GATE_STEADY 3
// A dismount asked of Epona is taken back after this long if he's still on (no ground beside her, say)
#define DISMOUNT_GIVE_UP 60
// A knockback of speed k carries Link about this many times k (a tuning figure: where its landing is looked at)
#define KNOCKBACK_REACH 6.0f
// What Player's fall takes off a knockback's lift each frame (his gravity): a lift of l keeps him up 2 l frames
#define KNOCKBACK_GRAVITY 1.0f
// What a throw's whole way is looked at past its flight (his body, and his slide as he lands), and every how far
#define KNOCKBACK_PAST 30.0f
#define KNOCKBACK_STEP 20.0f
// An UNBLOCKABLE hit through the Stone Guard lands at most once in this many frames
#define STONE_GUARD_COOLDOWN 20
// Player's own body radius (Player_ResetCylinder) at his normal scale, 0.01
#define BODY_RADIUS 12.0f

// Epona, asked to put Link down (ModBoss_FreePlayer), and for how long: the request is taken back once he's off, or
// after a while, since a horse left asking throws him off every time he gets on
static EnHorse* sDismountHorse;
static s16 sDismountTimer;
// The boss that has hold of Link (ModBossGrab): compared with Link's parent, never read (it may be gone)
static Actor* sGrabber;
// When an UNBLOCKABLE hit last went through the Stone Guard (play->gameplayFrames)
static u32 sStoneHitFrame;

// ---------------------------------------------------------------------------------------------------------------------
// Ready for a cutscene

s32 ModBoss_ReadyLinkAllow(PlayState* play, u32 allow) {
    Player* player = GET_PLAYER(play);

    return ModBoss_CanStartCutscene(play) && ((player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) ||
                                              ((allow & MODBOSS_LINK_DRIVING) && ModVehicle_Driving()));
}

/**
 * Epona asked to let Link off: Player's own dismount (his animation, on whichever side has ground) runs when the horse
 * says so, a flag the game itself never sets
 */
static void ModBoss_RequestDismount(PlayState* play) {
    Player* player = GET_PLAYER(play);

    if ((player->rideActor != NULL) && (player->rideActor->id == ACTOR_EN_HORSE)) {
        sDismountHorse = (EnHorse*)player->rideActor;
        sDismountHorse->stateFlags |= ENHORSE_FLAG_6;
        sDismountTimer = 0;
    }
}

/**
 * The request taken back (the horse is the same actor still, or it's let be)
 */
static void ModBoss_ClearDismount(void) {
    if ((sDismountHorse != NULL) && (sDismountHorse->actor.update != NULL) &&
        (sDismountHorse->actor.id == ACTOR_EN_HORSE)) {
        sDismountHorse->stateFlags &= ~ENHORSE_FLAG_6;
    }
    sDismountHorse = NULL;
}

void ModBoss_EndHookshot(PlayState* play, Actor* onlyFrom) {
    Player* player = GET_PLAYER(play);

    // The hook is Link's parent while it pulls him
    if ((player->stateFlags3 & PLAYER_STATE3_FLYING_WITH_HOOKSHOT) && (player->actor.parent != NULL) &&
        (player->actor.parent->id == ACTOR_ARMS_HOOK)) {
        ArmsHook* hook = (ArmsHook*)player->actor.parent;

        if ((onlyFrom != NULL) && (hook->attachedActor != onlyFrom)) {
            return;
        }
        // It lets go of what it holds, and is where his hand is: it arrives, and lets him go, the next frame
        if (hook->attachedActor != NULL) {
            hook->attachedActor->flags &= ~ACTOR_FLAG_HOOKSHOT_ATTACHED;
            hook->attachedActor = NULL;
        }
        hook->actor.world.pos = player->rightHandWorld.pos;
    }
}

s32 ModBoss_FreePlayer(PlayState* play, s32 what) {
    Player* player = GET_PLAYER(play);
    s32 free = true;

    // Only while he drives: the request is a latch the vehicle takes only then
    if ((what & MOD_BOSS_FREE_VEHICLE) && ModLink_Seated(player)) {
        ModVehicle_Eject();
        free = false;
    }
    if ((what & MOD_BOSS_FREE_EPONA) && (player->stateFlags1 & PLAYER_STATE1_800000)) {
        ModBoss_RequestDismount(play);
        free = false;
    }
    if ((what & MOD_BOSS_FREE_HOOK) && (player->stateFlags3 & PLAYER_STATE3_FLYING_WITH_HOOKSHOT)) {
        ModBoss_EndHookshot(play, NULL);
        free = false;
    }
    return free;
}

void ModBossCsGate_Init(ModBossCsGate* gate, u32 allow, s16 freeAfter) {
    gate->allow = allow;
    gate->freeAfter = freeAfter;
    gate->waited = 0;
    gate->steady = 0;
    gate->frame = 0;
}

s32 ModBossCsGate_Update(ModBossCsGate* gate, PlayState* play, ModBossCam* cam) {
    u32 s;
    u32 blocked;

    // Asked every frame it waits: a frame without asking starts it over
    if (play->gameplayFrames != gate->frame + 1) {
        gate->waited = 0;
        gate->steady = 0;
    }
    gate->frame = play->gameplayFrames;
    if (gate->waited < 0x7FFF) {
        gate->waited++;
    }
    s = ModBoss_PlayerSituation(play);
    blocked = s & MODBOSS_LINK_CANT_HOLD & ~gate->allow;
    if (!ModBoss_CanStartCutscene(play) || ModBoss_TimeStopped() || (blocked != 0)) {
        gate->steady = 0;
        // Waited long enough: out of what the kit can end (the rest ends by itself). Never in stopped time
        if ((gate->freeAfter >= 0) && (gate->waited > gate->freeAfter) && !ModBoss_TimeStopped()) {
            ModBoss_FreePlayer(play, ((blocked & MODBOSS_LINK_DRIVING) ? MOD_BOSS_FREE_VEHICLE : 0) |
                                         ((blocked & MODBOSS_LINK_ON_EPONA) ? MOD_BOSS_FREE_EPONA : 0) |
                                         ((blocked & MODBOSS_LINK_HOOKSHOT) ? MOD_BOSS_FREE_HOOK : 0));
        }
        return false;
    }
    if (++gate->steady < GATE_STEADY) {
        return false;
    }
    // Open: in the water he's held with the game's own wait, which keeps a swimmer afloat
    cam->holdAfloat = (s & MODBOSS_LINK_SWIMMING) ? true : false;
    gate->waited = 0;
    gate->steady = 0;
    return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// Link, held by a cutscene

s32 ModBoss_PlayerIsHeld(PlayState* play) {
    Player* player = GET_PLAYER(play);

    // Player copies his cutscene action into prevCsAction on the hold's first frame, and clears it with no cutscene
    return ((player->csAction == PLAYER_CSACTION_MOD_HOLD) || (player->csAction == PLAYER_CSACTION_WAIT)) &&
           (player->prevCsAction == player->csAction) && !(player->stateFlags1 & PLAYER_STATE1_800000) &&
           !ModLink_Seated(player);
}

s32 ModBoss_PlayerAct(PlayState* play, void* anim, s32 loop) {
    Player* player = GET_PLAYER(play);

    // The kit's hold plays nothing itself, so what's played here plays out; the game's wait plays its own
    if (!ModBoss_PlayerIsHeld(play) || (player->csAction != PLAYER_CSACTION_MOD_HOLD) ||
        (player->stateFlags1 & PLAYER_STATE1_8000000)) {
        return false;
    }
    PlayerAnimation_Change(play, &player->skelAnime, anim, 1.0f, 0.0f, Animation_GetLastFrame(anim),
                           loop ? ANIMMODE_LOOP : ANIMMODE_ONCE, -6.0f);
    return true;
}

void ModBoss_PlayerFace(PlayState* play, s16 yaw) {
    Player* player = GET_PLAYER(play);

    player->actor.shape.rot.y = player->actor.world.rot.y = player->yaw = yaw;
}

// ---------------------------------------------------------------------------------------------------------------------
// Link's body and guard

void ModBoss_PlayerBody(PlayState* play, ModBossBody* body) {
    Player* player = GET_PLAYER(play);
    ModVehicleBody* big = ModVehicle_Body(play);

    // Inside a body that takes his blows (the vehicle kit's: the disguise mask's colossus): its cylinder and chest
    if (big != NULL) {
        body->base = big->base;
        body->height = big->height;
        body->radius = big->radius;
        body->chest = big->base;
        body->chest.y += big->height * big->chestUp;
        return;
    }

    // Player's hurt cylinder: its height and where it starts are rebuilt every frame from his feet and head. Its radius
    // isn't his body's while he attacks (a roll, a pound, a spin widen it), so that's his own, at his scale
    body->base = player->actor.world.pos;
    body->base.y += player->cylinder.dim.yShift;
    body->height = player->cylinder.dim.height;
    body->radius = BODY_RADIUS * (player->actor.scale.x / 0.01f);
    body->chest = body->base;
    body->chest.y += body->height * 0.55f;
}

// Whether a point touches Link's body (ModBoss_PlayerTouches) is the lobs kit's, src/kit/mod_boss_lobs.inc.c

f32 ModBoss_PlayerMark(PlayState* play, Vec3f* feet, Vec3f* chest) {
    Player* player = GET_PLAYER(play);
    ModVehicleBody* big = ModVehicle_Body(play);

    if (big != NULL) {
        *feet = *chest = big->base;
        chest->y += big->height * big->chestUp;
        return big->radius;
    }
    *feet = *chest = player->actor.world.pos;
    chest->y += 25.0f;
    return 0.0f;
}

s32 ModBoss_PlayerGuard(PlayState* play, Vec3f* from) {
    Player* player = GET_PLAYER(play);
    s16 toward;

    if (!(player->stateFlags1 & PLAYER_STATE1_400000)) {
        return MODBOSS_GUARD_NONE;
    }
    // A Goron or a Deku crouches behind a hard guard all round him
    if (Player_IsGoronOrDeku(player)) {
        return MODBOSS_GUARD_ALL_ROUND;
    }
    // A shield in his hand (a Zora's fins count): guarding with the Great Fairy's Sword, he holds none
    if (player->rightHandType != PLAYER_MODELTYPE_RH_SHIELD) {
        return MODBOSS_GUARD_NONE;
    }
    toward = Math_Vec3f_Yaw(&player->actor.world.pos, from);
    if (ABS_ALT((s16)(toward - player->actor.shape.rot.y)) >= 0x3000) {
        return MODBOSS_GUARD_NONE;
    }
    return Player_IsHoldingMirrorShield(play) ? MODBOSS_GUARD_MIRROR : MODBOSS_GUARD_SHIELD;
}

// ---------------------------------------------------------------------------------------------------------------------
// Hitting Link without a collider

s32 ModBoss_DamagePlayer(PlayState* play, s32 damage) {
    Player* player = GET_PLAYER(play);

    // Player's own rules (Player_InflictDamage): not through invincibility or the game's immunity, and in a cutscene
    // only while held by something
    if ((damage <= 0) || (player->invincibilityTimer != 0) || (player->stateFlags3 & PLAYER_STATE3_400000) ||
        (!(player->stateFlags2 & PLAYER_STATE2_80) && Player_InBlockingCsMode(play, player))) {
        return false;
    }
    play->damagePlayer(play, -damage);
    player->invincibilityTimer = 20;
    Player_PlaySfx(player, NA_SE_PL_DAMAGE);
    Player_PlaySfx(player, NA_SE_VO_LI_DAMAGE_S + player->ageProperties->voiceSfxIdOffset);
    return true;
}

s32 ModVehicle_HurtLink(PlayState* play, s32 damage) {
    Player* player = GET_PLAYER(play);
    s8 seat = player->invincibilityTimer;
    s32 hurt;

    // Through the invincibility his seat keeps him in (the colossus's: nothing aimed at him up there reaches him), put
    // back as it was: the body that carries him has its own moment after a blow
    player->invincibilityTimer = 0;
    hurt = ModBoss_DamagePlayer(play, damage);
    player->invincibilityTimer = seat;
    return hurt;
}

s32 ModBoss_LinkCanSwim(PlayState* play) {
    Player* player = GET_PLAYER(play);

    // A Goron sinks and dies, a Deku hops once and drowns, and a curse that sinks him (MOD_SINKS: the fire power's)
    // makes the water a blackout
    return (player->transformation != PLAYER_FORM_GORON) && (player->transformation != PLAYER_FORM_DEKU) &&
           !(ModAbility_Active(play) & MOD_SINKS);
}

/**
 * Whether Link thrown to `pos` lands somewhere he lives through: not the void, and dry land unless he can swim
 */
static s32 ModBoss_SafeLanding(PlayState* play, Vec3f* pos, s32 canSwim) {
    if (ModBoss_FloorBelow(play, pos, 100.0f) <= BGCHECK_Y_MIN) {
        return false;
    }
    return canSwim || ModBoss_IsDryLand(play, pos);
}

/**
 * Whether Link thrown `flight` along `yaw` from where he stands goes over a loading zone on the way (a field's gate):
 * Player takes an exit the moment he's over it and near its floor, wherever he was going, so a throw that only lands
 * past it still takes him out of the scene. The ground looked at every KNOCKBACK_STEP from just ahead of him to
 * KNOCKBACK_PAST past the flight's end, from over the throw's top
 */
static s32 ModBoss_ThrowCrossesExit(PlayState* play, Player* player, s16 yaw, f32 flight) {
    ModBossGround ground;
    Vec3f at;
    f32 along;

    for (along = KNOCKBACK_STEP; along < flight + KNOCKBACK_PAST + KNOCKBACK_STEP; along += KNOCKBACK_STEP) {
        ModBoss_Offset(&at, &player->actor.world.pos, yaw, along, 0.0f, 0.0f);
        ModBoss_ProbeGround(play, &player->actor, &at, 100.0f, 0.0f, &ground);
        if (ground.flags & MODBOSS_GROUND_EXIT) {
            return true;
        }
    }
    return false;
}

s16 ModBoss_SafeKnockbackYaw(PlayState* play, s16 yaw, f32* dist, f32 flight) {
    static s16 sTurns[] = { 0, 0x1800, -0x1800, 0x3000, -0x3000, 0x4800, -0x4800, 0x6000, -0x6000 };
    Player* player = GET_PLAYER(play);
    s32 canSwim = ModBoss_LinkCanSwim(play);
    s32 i;

    if (flight < *dist) {
        flight = *dist;
    }
    for (i = 0; i < ARRAY_COUNT(sTurns); i++) {
        Vec3f land;

        ModBoss_Offset(&land, &player->actor.world.pos, yaw + sTurns[i], *dist, 0.0f, 0.0f);
        if (ModBoss_SafeLanding(play, &land, canSwim) &&
            !ModBoss_ThrowCrossesExit(play, player, yaw + sTurns[i], flight)) {
            return yaw + sTurns[i];
        }
    }
    *dist *= 0.25f;
    return yaw;
}

/**
 * A guard takes the blow: a clang where it lands (and the hit's own show of it: guardFx, an overlay kit's function),
 * and a push back
 */
static void ModBoss_Guarded(PlayState* play, ModBossHit* hit, ModBossBody* body, s16 yaw) {
    Player* player = GET_PLAYER(play);

    EffectSsHitmark_SpawnFixedScale(play, EFFECT_HITMARK_METAL, &body->chest);
    if (hit->guardFx != NULL) {
        hit->guardFx(play, &body->chest);
    }
    Player_PlaySfx(player, NA_SE_IT_SHIELD_REFLECT_SW);
    ModBoss_ShovePlayer(play, yaw, (hit->shove > 0.0f) ? hit->shove : hit->knockback);
}

s32 ModStrike(PlayState* play, Actor* boss, ModBossHit* hit, Vec3f* from, s16 yaw) {
    Player* player = GET_PLAYER(play);
    u32 s;
    s32 guard;
    s32 react;
    f32 knockback;
    f32 reach;
    ModBossBody body;

    if (ModBoss_TimeStopped()) {
        return MOD_STRUCK_NOTHING;
    }
    s = ModBoss_PlayerSituation(play);
    // Inside a body that takes his blows (the disguise mask's colossus: the vehicle kit's), every blow that reaches it
    // is its own, his seat's invincibility aside (it keeps him out of what's aimed at him up there): no guard, no
    // knockback of his; the body takes it its own way from its update (ModVehicle_TakeBlow: his own hearts, its flinch
    // and its shove), spaced by its own moment after a blow (MODVEHICLE_BODY_SAFE). Never in a cutscene or dying
    if (s & MODBOSS_LINK_COLOSSUS) {
        if ((s & (MODBOSS_LINK_CUTSCENE | MODBOSS_LINK_DEAD)) ||
            !ModVehicle_Strike(play, hit->damage, hit->react, hit->knockback, yaw, hit->flags)) {
            return MOD_STRUCK_NOTHING;
        }
        ModBoss_NoteLanded();
        return MOD_STRUCK_HIT;
    }
    // As the game: nothing reaches him in a cutscene, dying, just hit, flying on the hookshot, or sunk in a flower
    if ((s & (MODBOSS_LINK_CUTSCENE | MODBOSS_LINK_DEAD | MODBOSS_LINK_INVINCIBLE | MODBOSS_LINK_HOOKSHOT)) ||
        ((s & MODBOSS_LINK_IN_FLOWER) && !(hit->flags & MOD_HIT_SEEKS))) {
        return MOD_STRUCK_NOTHING;
    }
    ModBoss_PlayerBody(play, &body);
    guard = ModBoss_PlayerGuard(play, from);
    if (guard == MODBOSS_GUARD_STONE) {
        if (!(hit->flags & MOD_HIT_UNBLOCKABLE)) {
            ModBoss_Guarded(play, hit, &body, yaw);
            return MOD_STRUCK_GUARDED;
        }
        // Through it, now and then: the disguise sets his invincibility back every frame, so it's the kit's own count
        // that spaces the hits, and it's damage and a shove (a knockback would end in its guard again)
        if ((u32)(play->gameplayFrames - sStoneHitFrame) < STONE_GUARD_COOLDOWN) {
            return MOD_STRUCK_NOTHING;
        }
        sStoneHitFrame = play->gameplayFrames;
        player->invincibilityTimer = 0;
        ModBoss_DamagePlayer(play, hit->damage);
        ModBoss_ShovePlayer(play, yaw, hit->knockback);
        ModBoss_NoteLanded();
        return MOD_STRUCK_HIT;
    }
    // A roll's own moment of invincibility (below zero, as the game's bounce): nothing
    if (player->invincibilityTimer < 0) {
        return MOD_STRUCK_NOTHING;
    }
    if ((guard != MODBOSS_GUARD_NONE) && !(hit->flags & MOD_HIT_UNBLOCKABLE) &&
        ((guard == MODBOSS_GUARD_MIRROR) || !(hit->flags & MOD_HIT_MAGIC))) {
        ModBoss_Guarded(play, hit, &body, yaw);
        return MOD_STRUCK_GUARDED;
    }
    // Player takes no knockback while he has a parent (Epona, a vehicle, whatever holds him): the damage alone
    if (s & (MODBOSS_LINK_ON_EPONA | MODBOSS_LINK_DRIVING | MODBOSS_LINK_GRABBED)) {
        if (!ModBoss_DamagePlayer(play, hit->damage)) {
            return MOD_STRUCK_NOTHING;
        }
        ModBoss_NoteLanded();
        return MOD_STRUCK_HIT;
    }
    react = (hit->react == MOD_REACT_KNOCKDOWN) ? 3 : hit->react;
    knockback = hit->knockback;
    reach = knockback * KNOCKBACK_REACH;
    // Its whole flight (Player's: the knockback's speed for as long as its lift keeps him up) crosses no loading zone
    yaw = ModBoss_SafeKnockbackYaw(play, yaw, &reach,
                                   knockback * 2.0f * ((hit->lift > 0.0f) ? hit->lift : knockback * 0.6f) /
                                       KNOCKBACK_GRAVITY);
    knockback = reach / KNOCKBACK_REACH;
    // Player reads one knockback a frame, the last asked: one stronger than this, asked this frame, stays
    if ((player->unk_B75 == 0) || (player->unk_B74 < hit->damage) ||
        ((player->unk_B74 == hit->damage) && (player->unk_B75 < react))) {
        func_800B8D10(play, boss, knockback, yaw, (hit->lift > 0.0f) ? hit->lift : knockback * 0.6f, react,
                      hit->damage);
    }
    // Player's own burning (what a fire arrow's hit starts), where he lives through it
    if ((hit->flags & MOD_HIT_BURNS) && !(s & MODBOSS_LINK_SWIMMING) &&
        ((player->transformation == PLAYER_FORM_HUMAN) || (player->transformation == PLAYER_FORM_GORON) ||
         (player->transformation == PLAYER_FORM_FIERCE_DEITY))) {
        s32 i;

        for (i = 0; i < ARRAY_COUNT(player->bodyFlameTimers); i++) {
            player->bodyFlameTimers[i] = Rand_S16Offset(0, 200);
        }
        player->bodyIsBurning = true;
    }
    ModBoss_NoteLanded();
    return MOD_STRUCK_HIT;
}

// ---------------------------------------------------------------------------------------------------------------------
// Taking hold of Link: who holds him (the rest is the grab's overlay kit, src/kit/mod_boss_grab.inc.c)

/**
 * `boss` lets go of Link, as the game's grabbers do: still in his held action, a full struggle ends it (he lands on his
 * feet); his parent is cleared, so he moves and takes knockbacks again. Once he's out of the held action, its count is
 * another action's, and only the parent is cleared
 */
void ModBossGrab_LetGo(Player* player, Actor* boss) {
    if (player->actor.parent == boss) {
        if (player->stateFlags2 & PLAYER_STATE2_80) {
            player->av2.actionVar2 = 100;
        }
        player->actor.parent = NULL;
        player->actor.shape.rot.x = player->actor.shape.rot.z = 0;
    }
    if (sGrabber == boss) {
        sGrabber = NULL;
    }
}

// The kit's note of who holds him (ModGrab_Try's), which its row reads
void ModBossGrab_Took(Actor* boss) {
    sGrabber = boss;
}

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's row

void ModBossLink_OnSceneStart(PlayState* play) {
    // Every actor is new: no horse is asked anything, and no boss holds Link
    sDismountHorse = NULL;
    sGrabber = NULL;
}

void ModBossLink_FrameInput(PlayState* play, Player* player, void* input) {
    // A boss frozen with hold of Link (a time stop, telekinesis) doesn't see him struggle free: Player clears his held
    // state but not his parent, and with a parent he can neither move nor be hurt. He's let go here, before he acts.
    // Only compared, never read: the boss may be gone. In stopped time too: this lets Link go, it's not the boss acting
    if (sGrabber != NULL) {
        if (player->actor.parent != sGrabber) {
            sGrabber = NULL;
        } else if (!(player->stateFlags2 & PLAYER_STATE2_80)) {
            ModBossGrab_LetGo(player, sGrabber);
        }
    }
    // Epona's dismount, once he's off (or not after all)
    if (sDismountHorse != NULL) {
        if (!(player->stateFlags1 & PLAYER_STATE1_800000) || (++sDismountTimer > DISMOUNT_GIVE_UP)) {
            ModBoss_ClearDismount();
        }
    }
}
