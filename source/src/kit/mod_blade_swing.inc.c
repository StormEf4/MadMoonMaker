/*
 * File: mod_blade_swing.inc.c
 * Description: Mod - the swing kit, an overlay kit: Link's blade as an actor reads it (see mod_blade_swing.h)
 *
 * Whether a swing began and how long it's been under way, what kind of swing it is, the blade's edge, whether the edge
 * reaches an actor, and what the frame's blows struck (the registry's struck notes).
 * Compiled into each actor that reads Link's swings (a blade_fx actor's template includes it: tools/kit.py new-actor
 * --kind blade_fx), its C file including global.h, then this file (#include "kit/mod_blade_swing.inc.c"). Static, so
 * two overlays that include it never define one symbol; UNUSED, so an actor that calls only some of them gets no
 * warning for the rest.
 *
 * One frame behind Link's pose, on purpose: the edge is the one his last draw left (Player's meleeWeaponInfo[0]), the
 * pose this frame's collision pass hit with, so what it reaches is what the game's own blow reached (mod_blade_swing.h).
 * Read only: nothing here writes Player.
 */

#ifndef MOD_BLADE_SWING_INC_C
#define MOD_BLADE_SWING_INC_C

#include "mod_blade.h"
#include "mod_blade_swing.h"
#include "mod_boss.h"

/**
 * Begins reading the swings from now: a swing already counted is never new to it (from its actor's Init)
 */
static UNUSED void ModBladeSwing_Init(ModBladeSwing* swing) {
    swing->seen = gModBlade.swings;
    swing->frame = 0;
    swing->began = 0;
}

/**
 * Each update of its actor: MODBLADESWING_BEGAN the update a new swing is seen (the registry's count moved on since
 * the last), 0 otherwise; swing->frame counts the updates it's been under way (1 the first), 0 between swings. A swing
 * Link made in stopped time, while its actor was frozen, is new the first update after
 */
static UNUSED s32 ModBladeSwing_Update(ModBladeSwing* swing, PlayState* play) {
    s32 began = (swing->seen != gModBlade.swings) ? MODBLADESWING_BEGAN : 0;

    swing->seen = gModBlade.swings;
    if (!gModBlade.swinging) {
        swing->frame = 0;
    } else if (began || (swing->frame == 0)) {
        swing->frame = 1;
    } else if (swing->frame < 255) {
        swing->frame++;
    }
    swing->began = began;
    return began;
}

/**
 * What the swing under way is (MODBLADESWING_*: mod_blade_swing.h), by Player's move as his last update left it (an
 * actor updated before Player reads the move the registry's swing count goes with): MODBLADESWING_OTHER while none is
 * under way (gModBlade.swinging). Read it with the swing, from the update it's first seen (swing->frame 1) on: a jump
 * attack's blow in the air (JUMP_AIR) and its landing (JUMP) are two swings, each its own kind
 */
static UNUSED s32 ModBladeSwing_Kind(PlayState* play) {
    s32 anim = GET_PLAYER(play)->meleeWeaponAnimation;

    if (!gModBlade.swinging) {
        return MODBLADESWING_OTHER;
    }
    if (anim <= PLAYER_MWA_STAB_COMBO_2H) {
        return MODBLADESWING_SLASH;
    }
    if (anim <= PLAYER_MWA_ZORA_JUMPKICK_START) {
        return MODBLADESWING_JUMP_AIR;
    }
    if (anim <= PLAYER_MWA_ZORA_JUMPKICK_FINISH) {
        return MODBLADESWING_JUMP;
    }
    if ((anim >= PLAYER_MWA_SPIN_ATTACK_1H) && (anim <= PLAYER_MWA_BIG_SPIN_2H)) {
        return MODBLADESWING_SPIN;
    }
    return MODBLADESWING_OTHER;
}

/**
 * The blade's edge, its tip and base (world), as Link's last draw left it: one frame behind his pose, the edge this
 * frame's collision pass hit with (his blade's AT quad, set at that draw). False (tip and base untouched) unless a
 * swing is under way with a blade in his hand (the registry's line at that draw, gModBlade.inHand) and he's been drawn
 * swinging since it began (its first edge comes the update after the swing does)
 */
static UNUSED s32 ModBladeSwing_Edge(PlayState* play, Vec3f* tip, Vec3f* base) {
    Player* player = GET_PLAYER(play);

    if ((gModBlade.inHand == MOD_BLADE_NONE) || (player->meleeWeaponState == 0) ||
        !player->meleeWeaponInfo[0].active) {
        return false;
    }
    *tip = player->meleeWeaponInfo[0].tip;
    *base = player->meleeWeaponInfo[0].base;
    return true;
}

/**
 * Whether the edge (ModBladeSwing_Edge's) reaches `actor`'s cylinder: `radius` round its world.pos, `height` up from
 * it (its collider's, or its colChkInfo's cylRadius and cylHeight). The boss kit's blade touch
 * (ModBoss_PlayerDeflects, MOD_DEFLECT_SWORD: the blade's tip and middle within `radius` and a little leeway) tried at
 * points up its axis, about `radius` apart (MODBLADESWING_POINTS at most), so a tall body is reached at its head or its
 * feet. False with no edge, and in stopped time
 */
static UNUSED s32 ModBladeSwing_Reaches(PlayState* play, Actor* actor, f32 radius, f32 height) {
    Vec3f tip;
    Vec3f base;
    Vec3f at;
    s32 points;
    s32 i;

    if (!ModBladeSwing_Edge(play, &tip, &base)) {
        return false;
    }
    points = (radius > 1.0f) ? (s32)(height / radius) + 1 : 1;
    if (points > MODBLADESWING_POINTS) {
        points = MODBLADESWING_POINTS;
    }
    for (i = 0; i < points; i++) {
        at = actor->world.pos;
        at.y += height * (i + 0.5f) / points;
        if (ModBoss_PlayerDeflects(play, &at, radius, MOD_DEFLECT_SWORD) != 0) {
            return true;
        }
    }
    return false;
}

/**
 * The frame's `n`th struck note (mod_blade.h: a blow of Link's blade the registry's onHit noted, on a breakable), or
 * NULL past the last or when the notes are another frame's. Written as this frame's collision pass applied the
 * blow, before any actor updates: read from its actor's update the same frame, compared by its actor (never followed:
 * it can be gone), its kind (MOD_BLADE_STRUCK_*) and its place where it was struck
 */
static UNUSED const ModBladeStruck* ModBladeSwing_Struck(PlayState* play, s32 n) {
    if ((gModBlade.struckFrame != play->gameplayFrames) || (n < 0) || (n >= gModBlade.numStruck)) {
        return NULL;
    }
    return &gModBlade.struck[n];
}

#endif
