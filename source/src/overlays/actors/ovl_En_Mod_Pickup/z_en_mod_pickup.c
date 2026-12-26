/*
 * File: z_en_mod_pickup.c
 * Overlay: ovl_En_Mod_Pickup
 * Description: Mod - One of the mod's items lying where a game enemy fell, walked into to take it
 *
 * Made by tools/kit.py new-actor (--kind prop --plain) from tools/templates/actor.c.in. The rules it starts from are
 * each commented with the commit that paid for them: keep them as the actor grows.
 *
 * Spawned by the place module where an enemy of the game's a DROP line watches was last (src/mod_place.h,
 * MODPLACE_DROP), or by a feature of the mod's that drops one: it hops as it lands, turns over the ground, and Link walking into it holds it up (the give kit,
 * src/mod_give.h), then the quest its row names moves on. Its params are its row (sRows, its header's names), which
 * tools/kit.py new-place drop and new-squash-drop write. Not there to get (owned, or out of the item pool:
 * ModItem_ToGet), it's gone at once; fallen where there's no floor, it's lost (the next beating drops it again, as the
 * line still holds). Drawn as the item's icon (ModGive_DrawIcon): no model of its own.
 */

#include "z_en_mod_pickup.h"
#include "mod_actor.h"
#include "mod_event.h"
#include "mod_item.h"
#include "mod_quest.h"
// The give kit (src/mod_give.h): the hold-up as Link takes it, and the item's icon it's drawn as
#include "kit/mod_give.inc.c"
// Its rows' items' headers (their "got it" boxes: tools/kit.py new-place drop adds each item's)

// Both culling flags, always: without them an actor outside its culling volume doesn't update at all (not just isn't
// drawn), so it freezes mid-move as soon as the camera turns away (z_actor.c:2734-2741). Every actor of the mod's has
// had both since its first boss (230e826)
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((EnModPickup*)thisx)

void EnModPickup_Init(Actor* thisx, PlayState* play);
void EnModPickup_Destroy(Actor* thisx, PlayState* play);
void EnModPickup_Update(Actor* thisx, PlayState* play);
void EnModPickup_Draw(Actor* thisx, PlayState* play);

// Its object is GAMEPLAY_KEEP, which is always loaded (an actor whose object isn't loaded in the scene is killed every
// frame, z_actor.c:2645-2646; 230e826): it draws the item's icon, from the ROM
ActorProfile En_Mod_Pickup_Profile = {
    /**/ ACTOR_EN_MOD_PICKUP,
    /**/ ACTORCAT_PROP,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnModPickup),
    /**/ EnModPickup_Init,
    /**/ EnModPickup_Destroy,
    /**/ EnModPickup_Update,
    /**/ EnModPickup_Draw,
};

// What lies there, a row each (its params the row's place, its header's EN_MOD_PICKUP_* names; tools/kit.py new-place
// drop writes one with its DROP line): the item, the quest its taking moves on and to which step (0: none), and its
// "got it" box (new-item's MOD_<NAME>_TEXT_GOT)
typedef struct EnModPickupRow {
    u8 item;   // ITEM_MOD_*
    u8 quest;  // MOD_QUEST_*, with `step`
    u8 step;   // The quest's step once Link has it (ModQuest_Advance: only forward), or 0
    u16 text;  // Its "got it" box, or 0
} EnModPickupRow;

static const EnModPickupRow sRows[] = {
    // (The end of the rows: tools/kit.py new-place drop adds new ones above this line)
    { 0, 0, 0, 0 },
};

// How near Link walks to take it, and how far above or below it he may be (the gathering's relic's reach)
#define EN_MOD_PICKUP_REACH 45.0f
#define EN_MOD_PICKUP_HEIGHT 60.0f
// Frames it may go on with no floor under it before it's lost
#define EN_MOD_PICKUP_LOST_FRAMES 60
// How high its icon floats over where it lies
#define EN_MOD_PICKUP_ICON_Y 15.0f

void EnModPickup_Init(Actor* thisx, PlayState* play) {
    EnModPickup* this = THIS;

    // A passive Init: it runs inside Actor_Spawn, even in stopped time and in the middle of another
    // actor's update, and Destroy runs after an Init that kills itself. So Init only sets this instance up: nothing
    // starts here (no cutscene, music, hold, claim or fight) (03abc77, 7d534bc)
    if ((this->actor.params < 0) || (this->actor.params >= ARRAY_COUNT(sRows) - 1) ||
        !ModItem_ToGet(sRows[this->actor.params].item)) {
        // No row of its own, or not there to get (Link has it or what it becomes, or it's out of the item pool):
        // nothing lies there
        Actor_Kill(&this->actor);
        return;
    }
    Actor_SetScale(&this->actor, 0.01f);
    ActorShape_Init(&this->actor.shape, 0.0f, ActorShadow_DrawCircle, 12.0f);
    // It hops as it lands where the enemy fell
    this->actor.gravity = -1.5f;
    this->actor.velocity.y = 5.0f;
    // Held up in his form's own pose (Deku Link's)
    this->give.flags = MODGIVE_FORM_POSE;
}

void EnModPickup_Destroy(Actor* thisx, PlayState* play) {
    EnModPickup* this = THIS;

    // Whatever it started ends here, and only what it started: its hold-up let go if it's on (the item was given as it
    // began) (a883bc7, 518b83d)
    ModGive_End(&this->give, play, &this->actor);
}

/**
 * Taken: the quest its row names moved on, and it's gone
 */
static void EnModPickup_Taken(EnModPickup* this, PlayState* play) {
    const EnModPickupRow* row = &sRows[this->actor.params];

    if (row->step != 0) {
        ModQuest_Advance(play, row->quest, row->step);
    }
    Actor_Kill(&this->actor);
}

void EnModPickup_Update(Actor* thisx, PlayState* play) {
    EnModPickup* this = THIS;
    const EnModPickupRow* row = &sRows[this->actor.params];

    // Everything it does runs from here, never from Draw: a time stop freezes an actor by
    // holding its freeze timer, which stops this update, so all of it freezes with it (7d534bc; da47a91)
    this->timer++;
    if (this->giving) {
        // Held up (the give kit's: given at its start, his raise, the fanfare, its box), until he's let go
        if (ModGive_Update(&this->give, play, &this->actor)) {
            EnModPickup_Taken(this, play);
        }
        return;
    }
    Actor_MoveWithGravity(&this->actor);
    Actor_UpdateBgCheckInfo(play, &this->actor, 20.0f, 12.0f, 0.0f, UPDBGCHECKINFO_FLAG_1 | UPDBGCHECKINFO_FLAG_4);
    this->actor.shape.rot.y += 0x300;
    // Fallen where there's no floor (over a void, into the sky's edge): lost; the next beating drops it again
    if (this->actor.floorHeight <= BGCHECK_Y_MIN) {
        if (++this->lost > EN_MOD_PICKUP_LOST_FRAMES) {
            Actor_Kill(&this->actor);
        }
        return;
    }
    this->lost = 0;
    // Link walks into it, ready for a hold-up (on his feet, no fight) where a side cutscene can start
    if ((this->actor.xzDistToPlayer < EN_MOD_PICKUP_REACH) &&
        (fabsf(this->actor.playerHeightRel) < EN_MOD_PICKUP_HEIGHT) && ModEvent_ReadyLink(play, 0) &&
        ModEvent_CanStartCutscene(play)) {
        this->giving = true;
        // Given at once where he can't be held up: taken all the same
        if (!ModGive_Begin(&this->give, play, &this->actor, row->item, row->text)) {
            EnModPickup_Taken(this, play);
        }
    }
}

void EnModPickup_Draw(Actor* thisx, PlayState* play) {
    EnModPickup* this = THIS;
    Vec3f pos = this->actor.world.pos;

    // Only drawing here: nothing that moves, counts or changes state (da47a91). Over Link's hands while he holds it up,
    // else its icon floating over where it lies
    if (this->giving) {
        ModGive_Draw(&this->give, play);
        return;
    }
    pos.y += EN_MOD_PICKUP_ICON_Y + 3.0f * Math_SinS(this->timer * 0x400);
    ModGive_DrawIcon(play, sRows[this->actor.params].item, &pos);
}
