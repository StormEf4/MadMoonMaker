/*
 * File: z_mod_body_item.c
 * Description: Mod: the body-items kit, a body's own lists, frames and blade looks for the human's (see
 * mod_body_item.h)
 *
 * Made by tools/kit.py new-module. The code segment's part only: the names Player's draw (z_player_lib.c, the code
 * segment) and the blade registry ask in every scene, each a call through gModBodyItem.kit, and the module's two rows.
 * The lines (src/mod_body_items.def) and the code behind the names are En_Mod_Body_Items' overlay, kept alive by the
 * frameInput row only while Link is drawn as another body: they cost the actors' memory nothing anywhere else.
 *
 * Every byte of it, .bss too, comes off the actors' memory in every scene (docs/how-it-works.md, "Memory").
 */

#include "global.h"
#include "mod_body_item.h"
#include "mod_body.h"
#include "mod_boss_spawn.h"
#include "assets/objects/object_link_child/object_link_child.h"

// No root used on any limb until a body's lines are (-1)
ModBodyItemState gModBodyItem = { { -1, -1, -1, -1, -1 }, 0, 0, 0, NULL, NULL };

Gfx gModBodyItemGildedDL[] = {
    gsSPDisplayList(gLinkHumanGildedSwordHandleDL),
    gsSPBranchList(gLinkHumanGildedSwordBladeDL),
};

void ModBodyItem_Frame(PlayState* play, Player* player, s32 site, s32 begin) {
    if (gModBodyItem.kit != NULL) {
        gModBodyItem.kit->frame(play, player, site, begin);
    }
}

Vec3f* ModBodyItem_Vec(Player* player, s32 site, Vec3f* v) {
    return (gModBodyItem.kit != NULL) ? gModBodyItem.kit->vec(player, site, v) : v;
}

s32 ModBodyItem_BladeLook(Player* player, s32 blade, s32 look) {
    return (gModBodyItem.kit != NULL) ? gModBodyItem.kit->bladeLook(player, blade, look) : look;
}

void ModBodyItem_FrameInput(PlayState* play, Player* player, void* input) {
    if (gModBody.shown == MODBODY_LINK) {
        return;
    }
    // While he's to be drawn as another body: its look kept streamed in every form (a transformation mask taken off
    // draws him as the body from the first frame, never the child), and its actor (whose Init sets
    // gModBodyItem.actor and the kit), in before the body's look is
    ModWear_Keep(ModBody_Line(gModBody.shown)->look);
    if (gModBodyItem.actor == NULL) {
        ModActor_Spawn(play, NULL, ACTOR_EN_MOD_BODY_ITEMS, &player->actor.world.pos, 0, 0, MOD_SPAWN_ALL_ROOMS);
    }
    if ((gModBody.body != gModBody.shown) || (ModBody_Line(gModBody.shown)->kind != MODBODY_KIND_OWN)) {
        return;
    }
    // An OWN body (drawn as nothing until its actor and look are in): its actor tried again each frame it isn't in, and
    // the body ended at once when it can't come in (no room for it, or for the kit's own actor): never Link unseen
    // with no moves to claim his buttons, a roll, a slash or the shield his for a frame. Its look streaming with its
    // actor in (the moves running, A, B and R claimed) ends it after MODBODY_LOOK_WAIT draws of nothing. Its item says
    // so (the body mask's notice)
    if (((gModBody.own == NULL) && ((gModBodyItem.kit == NULL) || !gModBodyItem.kit->own(play, player))) ||
        (gModBody.hidden >= MODBODY_LOOK_WAIT)) {
        ModBody_Become(play, MODBODY_LINK);
        gModBody.ended = MODBODY_ENDED_ROOM;
        gModBody.hidden = 0;
    }
}

void ModBodyItem_DrawLinkRow(PlayState* play, Player* player) {
    if (gModBodyItem.kit != NULL) {
        gModBodyItem.kit->drawLink(play, player);
    }
}
