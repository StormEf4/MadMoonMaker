/*
 * File: mod_boss_grab.inc.c
 * Description: Mod - the boss kit's overlay kit for taking hold of Link (ModBossGrab, mod_boss_link.h)
 *
 * Compiled into the boss's own overlay (its C file includes mod_boss.h, then this file:
 * #include "kit/mod_boss_grab.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so it costs
 * the code segment nothing, and two overlays that include it never define one symbol. UNUSED: what a boss doesn't call
 * costs it little (IDO keeps an 8-byte stub of a static function nothing calls). Who holds Link is the code segment's
 * (ModBossGrab_Took, ModBossGrab_LetGo): its row lets him go before he acts when a boss frozen with hold of him can't
 * see him struggle free, in stopped time too.
 *
 * A time stop wins: everything here is called from the boss's own update, frozen with it, and nothing takes
 * hold of him while time stands still.
 */

#ifndef MOD_BOSS_GRAB_INC_C
#define MOD_BOSS_GRAB_INC_C

#include "mod_link.h" // ModLink_Seated


// Called before it's defined
static void ModGrab_Release(ModBossGrab* grab, PlayState* play, Actor* boss);

// Takes hold of Link if he can be held now (Player's own rules: not dying, hanging, climbing, aiming, on Epona, on the
// hookshot or held already; and not at the wheel, in a cutscene, behind the Zora barrier or in stopped time).
// Telekinesis goes off (it would keep his buttons). True if he's held
static UNUSED s32 ModGrab_Try(ModBossGrab* grab, PlayState* play, Actor* boss) {
    Player* player = GET_PLAYER(play);

    if (ModBoss_TimeStopped() || ModLink_Seated(player) || (player->csAction != PLAYER_CSACTION_NONE) ||
        (player->actor.parent != NULL) || (ModBoss_PlayerSituation(play) & MODBOSS_LINK_BARRIER)) {
        return false;
    }
    // Player's own rules for being held, and his held action (he struggles with the stick and A or B)
    if (!play->grabPlayer(play, player)) {
        return false;
    }
    player->actor.parent = boss;
    ModBossGrab_Took(boss);
    ModBoss_FreePlayer(play, MOD_BOSS_FREE_PSI);
    grab->holding = true;
    grab->timer = 0;
    return true;
}


// Lets go, with no throw: a phase change, its defeat, and always from Destroy (the game never clears Link's parent when
// an actor goes, and with one he takes no knockback again). Safe when it doesn't hold him
static UNUSED void ModGrab_Release(ModBossGrab* grab, PlayState* play, Actor* boss) {
    Player* player = GET_PLAYER(play);

    if (player != NULL) {
        ModBossGrab_LetGo(player, boss);
    }
    grab->holding = false;
}

// Every frame while held, from the boss's update: he's kept at `pos`, facing `yaw`. False once he's gone (struggled
// free, his barrier, dead, or let go while the boss was frozen): the hold is over
static UNUSED s32 ModGrab_Hold(ModBossGrab* grab, PlayState* play, Actor* boss, Vec3f* pos, s16 yaw) {
    Player* player = GET_PLAYER(play);

    if (!grab->holding) {
        return false;
    }
    // Gone: struggled free (or freed by his barrier, the game clearing his held state), or dead
    if (!(player->stateFlags2 & PLAYER_STATE2_80) || (player->actor.parent != boss) || (player->unk_B62 != 0) ||
        (gSaveContext.save.saveInfo.playerData.health == 0)) {
        ModGrab_Release(grab, play, boss);
        return false;
    }
    player->actor.world.pos = *pos;
    player->actor.prevPos = *pos;
    ModBoss_PlayerFace(play, yaw);
    player->actor.velocity.y = 0.0f;
    player->actor.speed = 0.0f;
    // His struggling, undone as fast as the grip says
    if (grab->hardness == 0) {
        player->av2.actionVar2 = 0;
    } else {
        player->av2.actionVar2 = MAX(0, player->av2.actionVar2 - grab->hardness);
    }
    grab->timer++;
    return true;
}

// A squeeze or a bite while he's held (ModBoss_DamagePlayer); it lets go if it kills him. True if it hurt
static UNUSED s32 ModGrab_Hurt(ModBossGrab* grab, PlayState* play, Actor* boss, s32 damage) {
    s32 hurt;

    if (!grab->holding || ModBoss_TimeStopped()) {
        return false;
    }
    hurt = ModBoss_DamagePlayer(play, damage);
    if (gSaveContext.save.saveInfo.playerData.health == 0) {
        ModGrab_Release(grab, play, boss);
    }
    return hurt;
}

// Lets go, throwing him along `yaw` at `speed` (and `lift` up), with `damage` when he lands (0 speed: just dropped)
static UNUSED void ModGrab_Throw(ModBossGrab* grab, PlayState* play, Actor* boss, s16 yaw, f32 speed, f32 lift,
                                 s32 damage) {
    Player* player = GET_PLAYER(play);

    if (!grab->holding || (player->actor.parent != boss)) {
        ModGrab_Release(grab, play, boss);
        return;
    }
    // As Goht throws him: let go, a little up, and a knockback Player takes once he has no parent (the next frame)
    ModGrab_Release(grab, play, boss);
    player->invincibilityTimer = 0;
    player->actor.world.pos.y += 10.0f;
    if (speed > 0.0f) {
        func_800B8D50(play, boss, speed, yaw, lift, damage);
    }
}

#endif
