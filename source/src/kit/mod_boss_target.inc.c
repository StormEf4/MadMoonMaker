/*
 * File: mod_boss_target.inc.c
 * Description: Mod - the boss kit's overlay kit for whom to aim at: Link, an Elegy shell nearer it, or where it last saw
 * him (ModBossTarget, mod_boss_rules.h)
 *
 * ModTarget_Init, _Update and _BreakDecoy, compiled into each actor that uses them (its C file includes mod_boss.h or
 * mod_enemy.h, then this file: #include "kit/mod_boss_target.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and
 * memory"), so they cost the code segment nothing (memory E6: they were its before), and two overlays that include them
 * never define one symbol. UNUSED: what an actor doesn't call costs it little. The state is the actor's own
 * ModBossTarget; Link's body and situation are read through the code segment's ModBoss_PlayerBody and
 * _PlayerSituation.
 *
 * A time stop wins: each is called from the actor's own update, frozen with it.
 */

#ifndef MOD_BOSS_TARGET_INC_C
#define MOD_BOSS_TARGET_INC_C

#include "global.h"
#include "libc/string.h"
#include "mod_boss.h"
#include "mod_link.h"
#include "mod_vehicle.h"
#include "overlays/actors/ovl_En_Torch2/z_en_torch2.h"

static UNUSED void ModTarget_Init(ModBossTarget* target, PlayState* play, u8 flags) {
    Player* player = GET_PLAYER(play);

    bzero(target, sizeof(*target));
    target->flags = flags;
    target->lastSeen = player->actor.world.pos;
    target->pos = player->actor.world.pos;
    target->actor = &player->actor;
    target->visible = true;
}

/**
 * The nearest of the Elegy's shells standing solid nearer to `boss` than `dist`, or NULL
 */
static UNUSED EnTorch2* ModBossTarget_Decoy(PlayState* play, Actor* boss, f32 dist) {
    EnTorch2* best = NULL;
    s32 i;

    for (i = 0; i < ARRAY_COUNT(play->actorCtx.elegyShells); i++) {
        EnTorch2* shell = play->actorCtx.elegyShells[i];
        f32 d;

        if ((shell == NULL) || (shell->actor.update == NULL) || (shell->state != TORCH2_STATE_SOLID)) {
            continue;
        }
        d = Actor_WorldDistXYZToActor(boss, &shell->actor);
        if (d < dist) {
            dist = d;
            best = shell;
        }
    }
    return best;
}

static UNUSED void ModTarget_Update(ModBossTarget* target, PlayState* play, Actor* boss, f32 sightRange) {
    Player* player = GET_PLAYER(play);
    u32 situation = ModBoss_PlayerSituation(play);
    ModBossBody body;
    EnTorch2* shell;

    ModBoss_PlayerBody(play, &body);
    target->hidden = (situation & (MODBOSS_LINK_IN_FLOWER | MODBOSS_LINK_DIVING)) != 0;
    target->visible = !((target->flags & MOD_TARGET_STONE_BLIND) && (Player_GetMask(play) == PLAYER_MASK_STONE)) &&
                      ((sightRange <= 0.0f) || (Math_Vec3f_DistXYZ(&boss->focus.pos, &body.chest) <= sightRange)) &&
                      !((target->flags & MOD_TARGET_NEEDS_SIGHT) &&
                        ModBoss_LineSolid(play, &boss->focus.pos, &body.chest, NULL));
    // A shell nearer than Link draws it (whether it sees him or not)
    if ((target->flags & MOD_TARGET_DECOYS) &&
        ((shell = ModBossTarget_Decoy(play, boss, Actor_WorldDistXYZToActor(boss, &player->actor))) != NULL)) {
        target->actor = &shell->actor;
        target->pos = shell->actor.focus.pos;
    } else if (target->visible) {
        // Link, or what carries him (Epona, his vehicle), aimed at his body's middle
        target->actor = (player->rideActor != NULL) ? player->rideActor
                        : (ModLink_Seated(player) && (ModVehicle_Current(play) != NULL)) ? ModVehicle_Current(play)
                                                                                         : &player->actor;
        target->pos = body.chest;
    } else {
        target->actor = NULL;
        target->pos = target->lastSeen;
    }
    if (target->visible) {
        target->lastSeen = body.chest;
        target->lostTimer = 0;
    } else if (target->lostTimer < 0x7FFF) {
        target->lostTimer++;
    }
}

static UNUSED void ModTarget_BreakDecoy(ModBossTarget* target, PlayState* play) {
    Actor* shell = target->actor;
    s32 i;

    if (shell == NULL) {
        return;
    }
    // Only one of the Elegy's shells, still the same one (the game never breaks them: the kit's puff, then it's gone, as
    // when Link plays the song again and his oldest shell goes)
    for (i = 0; i < ARRAY_COUNT(play->actorCtx.elegyShells); i++) {
        if ((play->actorCtx.elegyShells[i] != NULL) && (&play->actorCtx.elegyShells[i]->actor == shell) &&
            (shell->update != NULL)) {
            ModFx_Vanish(play, &shell->focus.pos, 0.0f, false);
            SoundSource_PlaySfxAtFixedWorldPos(play, &shell->focus.pos, 20, NA_SE_EV_ICE_BROKEN);
            Actor_Kill(shell);
            target->actor = NULL;
            return;
        }
    }
}

#endif
