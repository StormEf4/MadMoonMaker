/*
 * File: mod_link_dash.inc.c
 * Description: Mod - Link's dash and blink, an overlay kit (see mod_link.h, "Link's dash")
 *
 * The checks a dash is asked through, then the code segment's ModLink_Dash, which only this file calls
 * (tools/check_kit_calls.py): a point (or a place beside an actor) he'd be carried or blinked to is refused if it's too
 * far or in another room, behind a wall, over no safe ground (a void, an exit, deep water, a climb, a drop too far), with
 * no room for his body, or outside a fight's playable area. Compiled into each actor that dashes him, its C file
 * including mod_boss.h, then this file (#include "kit/mod_link_dash.inc.c"). Static, so two overlays that include it
 * never define one symbol; UNUSED, so an actor that calls only some of them gets no warning for the rest.
 *
 * A dash that carries him over frames is its actor's ANIMATION hold's (ModHold_Begin): a time stop goes on with it.
 * A blink (no frames) needs no hold (MODLINK_DASH_ON_FOOT). A feature that dashes him for an ability asks the fight's
 * rules first (ModBoss_Allows, ModBoss_TryUse). All of it is called from its actor's own update, so frozen with it in
 * stopped time.
 *
 * The enemy chain's finder (the flash chain's next enemy, with a clear line and room beside it) is an overlay kit of its
 * own, src/kit/mod_link_chain.inc.c (ModLinkChain_Next), which includes this one: IDO keeps every static a file
 * compiles in, called or not, and the mask disguise includes this kit. For the same reason a file that wants only the
 * checks (the flash chain's readiness, ModLinkDash_MayStand) #defines MODLINK_DASH_CHECKS_ONLY before the include, and
 * ModLinkDash_Try isn't compiled into it.
 */

#ifndef MOD_LINK_DASH_INC_C
#define MOD_LINK_DASH_INC_C

#include "mod_link.h"
#include "mod_boss.h"

// The longest dash, from where he is to where his feet go
#define MODLINK_DASH_MAX 800.0f
// Ground is looked for from this far over the point asked (a step up he'd take), and the wall test goes this high
// over his feet at both ends
#define MODLINK_DASH_STEP 30.0f
// The farthest the ground may be under the point asked, unless MODLINK_DASH_DROP_OK
#define MODLINK_DASH_DROP 60.0f
// Water he stands in, no deeper
#define MODLINK_DASH_WADE 30.0f
// How a ModLinkDash is asked, besides ModLink_Dash's (mod_link.h: ON_FOOT, DROP_OK, KEEP_HEIGHT)
#define MODLINK_DASH_FACE_WAY (1 << 3) // He faces the way he goes (`yaw` unused)

typedef struct ModLinkDash {
    /* 0x00 */ Vec3f to;             // Where his feet go (with no `toward`)
    /* 0x0C */ struct Actor* toward; // Or: beside this actor, `reach` short of it on his line to it, facing it
    /* 0x10 */ f32 reach;
    /* 0x14 */ s16 yaw;              // The way he faces as he goes
    /* 0x16 */ u8 frames;            // 0: a blink
    /* 0x17 */ u8 flags;             // MODLINK_DASH_*
} ModLinkDash; // size = 0x18

/**
 * Whether Link may be carried from `from` to `to` (his feet), the checks alone (a finder, a check before a press):
 * MODLINK_DASH_GO with `to` put on its ground (or, KEEP_HEIGHT, kept over lower ground), or ROOM (too far), WALL,
 * NO_GROUND, NO_ROOM or ARENA
 */
static UNUSED s32 ModLinkDash_MayStand(PlayState* play, Vec3f* from, Vec3f* to, u8 flags) {
    Player* player = GET_PLAYER(play);
    ModBossGround ground;
    Vec3f chestFrom;
    Vec3f chestTo;
    Vec3f feet;

    if (Math_Vec3f_DistXZ(from, to) > MODLINK_DASH_MAX) {
        return MODLINK_DASH_ROOM;
    }
    // Walls only, at his chest (a slope's rise isn't one)
    chestFrom = *from;
    chestFrom.y += MODLINK_DASH_STEP;
    chestTo = *to;
    chestTo.y += MODLINK_DASH_STEP;
    if (ModBoss_WallBetween(play, &chestFrom, &chestTo, NULL)) {
        return MODLINK_DASH_WALL;
    }
    // Ground he may stand on: land or shallow water, no void, exit, lava or slide, within a drop
    feet = *to;
    ModBoss_ProbeGround(play, &player->actor, &feet, MODLINK_DASH_STEP, MODLINK_DASH_WADE, &ground);
    if (!ModBoss_IsSafeGround(&ground) ||
        (!(flags & MODLINK_DASH_DROP_OK) && ((to->y - ground.floorY) > MODLINK_DASH_DROP))) {
        return MODLINK_DASH_NO_GROUND;
    }
    // Room for his body there, on the ground (a scene of several rooms is no bar: he keeps to the ground)
    feet.y = ground.floorY;
    if (!ModBoss_RoomForBody(play, &feet, Player_GetHeight(player), player->cylinder.dim.radius,
                             MODBOSS_BODY_GROUNDED)) {
        return MODLINK_DASH_NO_ROOM;
    }
    if ((flags & MODLINK_DASH_KEEP_HEIGHT) && (to->y > feet.y)) {
        feet.y = to->y;
    }
    if (!ModBoss_PlayerMayStand(play, &feet)) {
        return MODLINK_DASH_ARENA;
    }
    *to = feet;
    return MODLINK_DASH_GO;
}

#ifndef MODLINK_DASH_CHECKS_ONLY
/**
 * Link dashed (or blinked) as `dash` asks, by `by` (its ANIMATION hold's: NULL for a blink with ON_FOOT): the checks
 * (ModLinkDash_MayStand, and `toward` in his room), then ModLink_Dash. MODLINK_DASH_GO, or what refused it (WAIT: try
 * again next frame). Asked again each frame while ModLink_Dashing, a moving `toward` is followed
 */
static UNUSED s32 ModLinkDash_Try(PlayState* play, Actor* by, ModLinkDash* dash) {
    Player* player = GET_PLAYER(play);
    Vec3f to = dash->to;
    s16 yaw = dash->yaw;
    f32 dist;
    s32 result;

    if (dash->toward != NULL) {
        if ((dash->toward->room != play->roomCtx.curRoom.num) && (dash->toward->room != -1)) {
            gModLinkDash.result = MODLINK_DASH_ROOM;
            return MODLINK_DASH_ROOM;
        }
        yaw = Math_Vec3f_Yaw(&player->actor.world.pos, &dash->toward->world.pos);
        dist = Math_Vec3f_DistXZ(&player->actor.world.pos, &dash->toward->world.pos) - dash->reach;
        if (dist < 0.0f) {
            dist = 0.0f;
        }
        to.x = player->actor.world.pos.x + Math_SinS(yaw) * dist;
        to.y = dash->toward->world.pos.y;
        to.z = player->actor.world.pos.z + Math_CosS(yaw) * dist;
    } else if (dash->flags & MODLINK_DASH_FACE_WAY) {
        yaw = Math_Vec3f_Yaw(&player->actor.world.pos, &to);
    }
    result = ModLinkDash_MayStand(play, &player->actor.world.pos, &to, dash->flags);
    if (result != MODLINK_DASH_GO) {
        gModLinkDash.result = result;
        return result;
    }
    return ModLink_Dash(play, by, &to, yaw, dash->frames, dash->flags);
}
#endif

#endif
