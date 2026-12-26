/*
 * File: mod_link_hand.inc.c
 * Description: Mod - where Link's right hand is, an overlay kit (a thing he holds out: the Thornlash's whip, the
 * Drowned Bell)
 *
 * Compiled into each actor that uses it, its C file including it (#include "kit/mod_link_hand.inc.c"). A piece of its
 * own, not in mod_link_act.inc.c: IDO keeps 16 bytes of every static function an overlay never calls, and the give
 * kit includes that one in every actor that gives something.
 *
 * Called from its actor's own update, so frozen with it in stopped time.
 */

#ifndef MOD_LINK_HAND_INC_C
#define MOD_LINK_HAND_INC_C

#include "global.h"

#define MODLINK_HAND_Y 40.0f // Where his hand is taken to be over his feet before he's first drawn

/**
 * Where Link's right hand is (a thing he holds: a whip's root, a bell): his body part, which his draw writes every
 * frame (Player's rightHandWorld is only kept while he holds the Hookshot); before he's first drawn, over his feet.
 * Read, never written (check_kit_calls)
 */
static void ModLink_Hand(PlayState* play, Vec3f* hand) {
    Player* player = GET_PLAYER(play);
    Vec3f* part = &player->bodyPartsPos[PLAYER_BODYPART_RIGHT_HAND];

    if ((part->x == 0.0f) && (part->y == 0.0f) && (part->z == 0.0f)) {
        *hand = player->actor.world.pos;
        hand->y += MODLINK_HAND_Y;
    } else {
        *hand = *part;
    }
}

#endif
