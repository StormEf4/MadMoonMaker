#ifndef MOD_BLADE_SWING_H
#define MOD_BLADE_SWING_H

#include "ultra64.h"

/**
 * Mod: the swing kit, Link's blade as an actor reads it (a blade's effects' actor, mod_blade.h's ModBlade_FxOf: the gold
 * leaf, the bubble wand, the paddle). Its functions are the overlay kit src/kit/mod_blade_swing.inc.c's, compiled into
 * each actor that includes it (static: two overlays never define one symbol); its state, ModBladeSwing, is the
 * caller's own, kept in its instance (this header, so an actor's struct and the play test's layout can hold it).
 *
 * - ModBladeSwing_Init and _Update: whether a swing began (the blade registry's count of swings, gModBlade.swings) and
 *   how many updates it's been under way (gModBlade.swinging);
 * - ModBladeSwing_Edge: the blade's edge, its tip and base (world), while a swing is under way and a blade is in his
 *   hand;
 * - ModBladeSwing_Reaches: whether that edge reaches an actor's cylinder, on the boss kit's blade touch
 *   (ModBoss_PlayerDeflects with MOD_DEFLECT_SWORD: its tip and middle), never a second copy of it;
 * - ModBladeSwing_Kind: what the swing under way is (a slash, a jump attack in the air or its landing blow, a spin, or
 *   another), by Player's own move (meleeWeaponAnimation, its group): a jump attack is two swings to the registry (its
 *   blow in the air, then its landing's), told apart here;
 * - ModBladeSwing_Struck: what a blow of his blade struck this frame (the registry's struck notes, mod_blade.h's
 *   ModBladeStruck: a breakable, by its kind), noted as the game applied the blow, never a hit flag read off the actor.
 *
 * Everything is the game's as its last frame left it, one frame behind Link's pose: Player's edge (meleeWeaponInfo[0])
 * is written as he's drawn, so in any actor's update it's the pose this frame's collision pass hit with (his blade's
 * AT quad, set at that draw), the same blow the game's own hits are; a swing's first edge comes the update after the
 * swing began, once he's been drawn swinging. The swings are counted as Player's update ends (the registry's post): an
 * actor updated before Player (ACTORCAT_SWITCH, a blade_fx actor's) sees them a frame late too, with the edge they
 * go with. All of it is read from its actor's update, so frozen with it in stopped time (and the touch
 * answers nothing there: ModBoss_PlayerDeflects).
 *
 * The only files that read Player's weapon fields (meleeWeaponInfo, meleeWeaponState, meleeWeaponQuads,
 * meleeWeaponAnimation) are this kit and the blade registry (z_mod_blade.c), and the boss kit's two counted sites
 * (tools/check_kit_calls.py: they only go down): an actor asks here.
 */

// ModBladeSwing_Update's answer: a new swing was seen this update (gModBlade.swings moved on)
#define MODBLADESWING_BEGAN (1 << 0)
// ModBladeSwing_Kind's answers: what the swing under way is (Player's PLAYER_MWA_* groups)
#define MODBLADESWING_OTHER 0    // None under way, or another move (a punch, a kick: never a blade's)
#define MODBLADESWING_SLASH 1    // A slash or a stab, one- or two-handed, a combo's too (PLAYER_MWA_FORWARD_SLASH_1H to
                                 // _STAB_COMBO_2H, 0-15)
#define MODBLADESWING_JUMP_AIR 2 // A jump attack's blow in the air (_FLIPSLASH_START, _JUMPSLASH_START, 16-18)
#define MODBLADESWING_JUMP 3     // A jump attack's landing blow (_FLIPSLASH_FINISH, _JUMPSLASH_FINISH, 19-21): one jump
                                 // attack is a JUMP_AIR swing then a JUMP swing, two to the registry's count
#define MODBLADESWING_SPIN 4     // A spin, half-charged or full (_SPIN_ATTACK_1H to _BIG_SPIN_2H, 30-33), a stick's too
// Points up an actor's cylinder the touch is tried at, at most (ModBladeSwing_Reaches)
#define MODBLADESWING_POINTS 4

typedef struct ModBladeSwing {
    /* 0x0 */ u16 seen;  // gModBlade.swings at the last update (ModBladeSwing_Init: the count then, so a swing begun
                         // before it's never new)
    /* 0x2 */ u8 frame;  // Updates the swing has been under way, 1 the first (0 between swings; at most 255)
    /* 0x3 */ u8 began;  // The last update's answer (MODBLADESWING_BEGAN or 0)
} ModBladeSwing; // size = 0x4

#endif
