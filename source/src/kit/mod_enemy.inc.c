/*
 * File: mod_enemy.inc.c
 * Description: Mod - the overlay kit for enemies (see mod_enemy.h)
 *
 * ModEnemy's own few functions, compiled into each enemy that uses them: its C file includes mod_enemy.h, then this
 * file (#include "kit/mod_enemy.inc.c"). The code segment has no room to spare (every byte of it is a byte less for the
 * actors' heap in every scene: docs/how-it-works.md, "Memory"), so these are static functions in the enemy's own
 * overlay, loaded only while one of it lives, and two overlays that include them never define one symbol (every overlay
 * is linked into the same ELF). UNUSED: an enemy that doesn't call one of them gets no warning for it.
 *
 * A time stop wins: both are called from the enemy's own update, frozen with it.
 */

#include "z_en_item00.h"

/**
 * Its death, the game's way, on the frame its health runs out (MODHEALTH_DEFEAT, or a burn's): the finishing blow (the
 * game's flash and its few frames' freeze of every actor, with its sound: Enemy_StartFinishingBlow, which the game's
 * enemies call on every killing blow), a puff of smoke and the sound of it going, a drop from the game's tables bent by
 * what killed it, its stay-dead flag set, and gone (Actor_Kill: the last enemy of Link's room to go clears the room,
 * z_actor.c:3434-3438, unless it was placed MODPLACE_NOT_ENEMY).
 * - hurt: the blow that killed it (its source bends the drop as the game's arrows do: a fire arrow's 30 arrows, an ice
 *   arrow's heart, a light arrow's purple rupee; told by ModHurt.source, never the damage bits, which the mod's weapons
 *   borrow). NULL: a death no blow made (a fall);
 * - dropTable: the game's table, 0x00 to 0x100 by 0x10 (MODENEMY_GET_DROP), or MODENEMY_NO_DROP;
 * - stayDead: its flag (MODENEMY_STAY_KIND and MODENEMY_GET_FLAG), set before it goes; NULL or MOD_FLAG_NONE: it comes
 *   back as the game's enemies do.
 */
static UNUSED void ModEnemy_Die(Actor* actor, PlayState* play, ModHurt* hurt, s16 dropTable, const ModFlag* stayDead) {
    Enemy_StartFinishingBlow(play, actor);
    ModFx_Vanish(play, &actor->world.pos, 20.0f, true);
    actor->dropFlag = DROPFLAG_NONE;
    if (hurt != NULL) {
        if (hurt->source == MOD_SRC_FIRE_ARROW) {
            actor->dropFlag = DROPFLAG_1;
        } else if (hurt->source == MOD_SRC_ICE_ARROW) {
            actor->dropFlag = DROPFLAG_2;
        } else if (hurt->source == MOD_SRC_LIGHT_ARROW) {
            actor->dropFlag = DROPFLAG_20;
        }
    }
    Item_DropCollectibleRandom(play, actor, &actor->world.pos, dropTable);
    // Its flag before it goes: a room change or a game over this frame can't leave it set without the enemy gone
    if (stayDead != NULL) {
        ModFlag_Set(play, (ModFlag*)stayDead);
    }
    Actor_Kill(actor);
}

/**
 * Whether it notices Link: within `range` of it, within `fov` either side of where it faces (0, or 0x8000 and over: all
 * round), nothing solid between its eyes (its focus' height over its feet) and the middle of his body (the kit's line
 * test, ModBoss_CanSeePlayer), and not hidden from it: the Stone Mask (as from the game's enemies that look), sunk into
 * a Deku flower, or diving. An Elegy shell doesn't hide him: whom it then goes for is ModTarget's (MOD_TARGET_DECOYS)
 */
static UNUSED s32 ModEnemy_Notices(Actor* actor, PlayState* play, f32 range, u16 fov) {
    if (ModBoss_PlayerSituation(play) & (MODBOSS_LINK_STONE_MASK | MODBOSS_LINK_IN_FLOWER | MODBOSS_LINK_DIVING)) {
        return false;
    }
    return ModBoss_CanSeePlayer(play, actor, actor->focus.pos.y - actor->world.pos.y, range, fov);
}
