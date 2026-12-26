/*
 * File: mod_boss_room.inc.c
 * Description: Mod - the boss kit's overlay kit for a fight in a room: its doorways, seals, clear, adds and rewards
 * (ModBossRoom, ModBossMinions, ModBossReward, mod_boss_room.h)
 *
 * Compiled into the actor's own overlay (its C file includes mod_boss.h, or mod_event.h, then this file:
 * #include "kit/mod_boss_room.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so it costs
 * the code segment nothing, and two overlays that include it never define one symbol. UNUSED: what an actor doesn't call
 * costs it little (IDO keeps an 8-byte stub of a static function nothing calls). What several rooms share stays in the code segment
 * (z_mod_boss_room.c): the state of the exits a seal cleared (gModBossSealedExits, which ModBoss_SealExits, _UnsealExits
 * and _OnSealedExit here clear, put back and read) and the holds on a room's clear (ModBoss_HoldRoomClear), forgotten at
 * every scene start, and what the game's code or a module asks (ModRoom_Settled, ModObject_Request, _ObjectReady,
 * ModActor_Persist, ModReward_Drops). It includes the arena's overlay kit (kit/mod_boss_arena.inc.c) for the room's
 * walls (ModBossArena_PlaceWalls), and the claim kit (kit/mod_boss_claim.inc.c) for its adds' claims and
 * ModReward_Offer.
 *
 * The pieces in the order the header gives them. Everything an actor asks here runs from its own update or draw, so a
 * time stop freezes it with the actor; what a seal holds without a frame's work (the doors' freeze timers, the cleared
 * exits, the extra enemy counted) holds in stopped time too.
 */

#ifndef MOD_BOSS_ROOM_INC_C
#define MOD_BOSS_ROOM_INC_C

#include "z64door.h"
#include "z_en_item00.h"
#include "assets/objects/object_gi_hearts/object_gi_hearts.h"
#include "overlays/actors/ovl_En_Holl/z_en_holl.h"
#include "overlays/actors/ovl_En_Box/z_en_box.h"
#include "overlays/actors/ovl_Door_Warp1/z_door_warp1.h"
#include "overlays/actors/ovl_Item_B_Heart/z_item_b_heart.h"
#include "mod_link.h"
#include "mod_actor.h"
#include "mod_scene.h"
#include "kit/mod_boss_arena.inc.c"
#include "kit/mod_boss_claim.inc.c"

// ---------------------------------------------------------------------------------------------------------------------
// The scene's exits, the seal's (their state the code segment's: gModBossSealedExits, mod_boss_room.h)

// Whether the floor Link stands on is one of the exits a seal cleared
static UNUSED s32 ModBoss_OnSealedExit(Player* player) {
    s32 i;

    if ((player->actor.floorPoly == NULL) || (player->actor.floorBgId != BGCHECK_SCENE)) {
        return false;
    }
    for (i = 0; i < gModBossSealedCount; i++) {
        if (gModBossSealedExits[i].type == player->actor.floorPoly->type) {
            return true;
        }
    }
    return false;
}

// ---------------------------------------------------------------------------------------------------------------------
// Seals

/**
 * The scene's exits cleared (the exit bits of each of its floors' surface types), all or none. Only the scene's own
 * collision: a platform's (an actor's) isn't touched
 */
static UNUSED s32 ModBoss_SealExits(PlayState* play) {
    CollisionHeader* header = play->colCtx.colHeader;
    u32* data;
    s32 maxType = -1;
    s32 count = 0;
    s32 i;

    if (gModBossExitSeals != 0) {
        gModBossExitSeals++;
        return true;
    }
    if ((header == NULL) || (header->surfaceTypeList == NULL)) {
        gModBossExitSeals++;
        return true;
    }
    // The header doesn't say how many surface types it has: as many as its floors use
    for (i = 0; i < header->numPolygons; i++) {
        maxType = MAX(maxType, header->polyList[i].type);
    }
    for (i = 0; i <= maxType; i++) {
        if (header->surfaceTypeList[i].data[0] & 0x1F00) {
            count++;
        }
    }
    if (count > MODBOSS_SEAL_EXITS_MAX) {
        return false;
    }
    gModBossSealedCount = 0;
    for (i = 0; i <= maxType; i++) {
        data = &header->surfaceTypeList[i].data[0];
        if (*data & 0x1F00) {
            gModBossSealedExits[gModBossSealedCount].type = i;
            gModBossSealedExits[gModBossSealedCount].bits = *data & 0x1F00;
            gModBossSealedCount++;
            *data &= ~0x1F00;
        }
    }
    gModBossExitSeals++;
    return true;
}

// One room lets go of them: the last puts them back (not while the scene is being taken down: it goes with it)
static UNUSED void ModBoss_UnsealExits(PlayState* play) {
    CollisionHeader* header = play->colCtx.colHeader;
    s32 i;

    if ((gModBossExitSeals == 0) || (--gModBossExitSeals != 0)) {
        return;
    }
    for (i = 0; (i < gModBossSealedCount) && !ModBoss_SceneEnding(play) && (header != NULL); i++) {
        header->surfaceTypeList[gModBossSealedExits[i].type].data[0] |= gModBossSealedExits[i].bits;
    }
    gModBossSealedCount = 0;
}

// A door's actor held shut this long (the freeze timer counts down only while it's not refreshed: the seal refreshes
// it every frame, so this only matters if a boss went without its Destroy, which can't happen)
#define WAY_HOLD 0x7FFF
// Link this far through a doorway, on its far side, got out (while the boss was frozen): he's brought back
#define WAY_BEYOND 40.0f

// Called before they're defined
static void ModRoom_Unseal(ModBossRoom* room, PlayState* play);
static void ModRoom_HoldClear(ModBossRoom* room, PlayState* play, s32 hold);
static void ModRoom_Clear(ModBossRoom* room, PlayState* play, s32 keep);
static void ModBoss_ConfinePlayer(PlayState* play, Vec3f* pos);
static s32 ModRoom_ClipLine(ModBossRoom* room, Vec3f* from, Vec3f* to);

// ---------------------------------------------------------------------------------------------------------------------
// Rooms

// `pos` in a doorway's own frame: across it (x), up (y), and through it (z), as the game's doors and halls measure Link
// (Actor_WorldToActorCoords)
static UNUSED void ModBossWay_Local(ModBossWay* way, Vec3f* pos, Vec3f* local) {
    f32 s = Math_SinS(way->yaw);
    f32 c = Math_CosS(way->yaw);
    f32 dx = pos->x - way->pos.x;
    f32 dz = pos->z - way->pos.z;

    local->x = dx * c - dz * s;
    local->y = pos->y - way->pos.y;
    local->z = dz * c + dx * s;
}

// And back
static UNUSED void ModBossWay_World(ModBossWay* way, Vec3f* local, Vec3f* pos) {
    f32 s = Math_SinS(way->yaw);
    f32 c = Math_CosS(way->yaw);

    pos->x = way->pos.x + local->x * c + local->z * s;
    pos->y = way->pos.y + local->y;
    pos->z = way->pos.z + local->z * c - local->x * s;
}

// A new doorway's place, or NULL (the room has more than the kit keeps: it can't be sealed)
static UNUSED ModBossWay* ModBossRoom_AddWay(ModBossRoom* room) {
    if (room->numWays >= MODBOSS_ROOM_WAYS) {
        room->overflow = true;
        return NULL;
    }
    return &room->way[room->numWays++];
}

/**
 * A doorway's kind and keep-out zone, from its actor (an En_Holl by its type: z_en_holl.h's planes, a little wider), as
 * far as the game's doorways reach for Link
 */
static UNUSED void ModBossWay_SetZone(ModBossWay* way, PlayState* play, s32 params) {
    s32 type = (params >> 7) & 7;

    way->kind = MODBOSS_WAY_DOOR;
    way->halfWidth = 40.0f;
    way->depth = 70.0f;
    way->bottom = -20.0f;
    way->top = 120.0f;
    if (way->actorId != ACTOR_EN_HOLL) {
        return;
    }
    if ((type == EN_HOLL_TYPE_VERTICAL) || (type == EN_HOLL_TYPE_VERTICAL_BG_COVER)) {
        way->kind = MODBOSS_WAY_HOLE;
        way->halfWidth = EN_HOLL_RADIUS + 30.0f;
        way->bottom = -EN_HOLL_ACTIVATION_PLANE_DISTANCE_VERTICAL;
        way->top = EN_HOLL_ACTIVATION_PLANE_DISTANCE_VERTICAL;
        way->bgCover = (type == EN_HOLL_TYPE_VERTICAL_BG_COVER);
        return;
    }
    way->kind = MODBOSS_WAY_HALL;
    way->bottom = EN_HOLL_BOTTOM_DEFAULT;
    way->top = EN_HOLL_TOP_DEFAULT;
    if (type == EN_HOLL_TYPE_TRANSPARENT) {
        // It loads the next room 100 out (its activation plane)
        way->halfWidth = EN_HOLL_HALFWIDTH_TRANSPARENT + 20.0f;
        way->depth = EN_HOLL_ACTIVATION_PLANE_DISTANCE;
        if (play->sceneId == SCENE_PIRATE) {
            way->top = EN_HOLL_TOP_PIRATE;
        }
    } else {
        // A visible hall (or one to another scene) acts on Link 200 out
        way->halfWidth = ((play->sceneId == SCENE_IKANA) ? EN_HOLL_HALFWIDTH_IKANA : EN_HOLL_HALFWIDTH_DEFAULT) + 20.0f;
        way->depth = 200.0f;
        if (play->sceneId == SCENE_IKANA) {
            way->bottom = EN_HOLL_BOTTOM_IKANA;
        }
    }
}

// From Init, or once the room is known: the fight's room `roomNum` (the boss's own, actor->room; for a boss kept in
// room -1, play->roomCtx.curRoom.num once ModRoom_Settled) and its doorways. False when it has more doorways than
// the kit can seal (it still says where Link is)
static UNUSED s32 ModBossRoom_Init(ModBossRoom* room, PlayState* play, s32 roomNum) {
    TransitionActorEntry* entry;
    ModBossWay* way;
    s32 i;

    bzero(room, sizeof(ModBossRoom));
    room->num = roomNum;
    room->savedType = 0xFF;
    room->enterDepth = 120.0f;
    if (roomNum < 0) {
        return true;
    }
    // Every transition actor with a side in the room (doors, halls, holes), spawned or not (a negative id: spawned)
    for (i = 0; i < play->transitionActors.count; i++) {
        entry = &play->transitionActors.list[i];
        if ((entry->sides[0].room != roomNum) && (entry->sides[1].room != roomNum)) {
            continue;
        }
        way = ModBossRoom_AddWay(room);
        if (way == NULL) {
            return false;
        }
        way->pos.x = entry->pos.x;
        way->pos.y = entry->pos.y;
        way->pos.z = entry->pos.z;
        way->yaw = DEG_TO_BINANG((entry->rotY >> 7) & 0x1FF);
        way->index = i;
        way->actorId = ABS_ALT(entry->id) & 0x1FFF;
        // Its side 0 is its local z < 0 (a hole's: above it)
        way->side = ((entry->sides[0].room == roomNum) && (entry->sides[1].room == roomNum)) ? 0
                    : (entry->sides[0].room == roomNum)                                      ? -1
                                                                                             : 1;
        ModBossWay_SetZone(way, play, entry->params);
    }
    // Its grotto holes are the room's own actors, spawned after the boss perhaps: ModRoom_Update finds them
    return true;
}

// Whether `actor` is the doorway's own
static UNUSED s32 ModBossWay_Is(ModBossWay* way, Actor* actor) {
    if (actor->id != way->actorId) {
        return false;
    }
    if (way->index >= 0) {
        return DOOR_GET_TRANSITION_ID(actor) == way->index;
    }
    return Math_Vec3f_DistXYZ(&actor->home.pos, &way->pos) < 1.0f;
}

// The room's grotto holes (Door_Ana), once the rooms are settled and its actors are all spawned
static UNUSED void ModBossRoom_FindGrottos(ModBossRoom* room, PlayState* play) {
    Actor* actor = play->actorCtx.actorLists[ACTORCAT_ITEMACTION].first;
    ModBossWay* way;

    room->grottosFound = true;
    for (; actor != NULL; actor = actor->next) {
        if ((actor->id != ACTOR_DOOR_ANA) || (actor->room != room->num)) {
            continue;
        }
        way = ModBossRoom_AddWay(room);
        if (way == NULL) {
            return;
        }
        way->pos = actor->home.pos;
        way->index = -1;
        way->actorId = ACTOR_DOOR_ANA;
        way->kind = MODBOSS_WAY_GROTTO;
        way->halfWidth = 60.0f;
    }
}

/**
 * The doorways' actors held still (`hold`), or let go: found again each frame by their transition line (or a grotto's
 * place). Held, a door never offers itself to Link and a hall or hole never loads a room, in stopped time too (The
 * World leaves doors moving). Not one Link is going through, one still sliding shut (held once it's shut), or a hole
 * that has the screen blacked out (only it takes the black off)
 */
static UNUSED void ModBossRoom_HoldWays(ModBossRoom* room, PlayState* play, s32 hold) {
    Player* player = GET_PLAYER(play);
    Actor* actor;
    ModBossWay* way;
    s32 cat;
    s32 i;

    for (cat = 0; cat < ACTORCAT_MAX; cat++) {
        for (actor = play->actorCtx.actorLists[cat].first; actor != NULL; actor = actor->next) {
            for (i = 0; i < room->numWays; i++) {
                way = &room->way[i];
                if (!ModBossWay_Is(way, actor) || (actor->update == NULL)) {
                    continue;
                }
                if (!hold) {
                    if (way->held) {
                        ModActor_Unfreeze(actor);
                        way->held = false;
                    }
                } else if (!(((player->stateFlags1 & PLAYER_STATE1_20000000) && (player->doorActor == actor)) ||
                             (Math_Vec3f_DistXYZ(&actor->world.pos, &actor->home.pos) > 1.0f) ||
                             (way->bgCover && (play->bgCoverAlpha != 0)))) {
                    ModActor_Freeze(actor, WAY_HOLD);
                    way->held = true;
                }
            }
        }
    }
}

/**
 * Link kept out of the room's halls and holes (put back at their edge), and brought back inside, where he last stood,
 * from beyond any doorway (got through while the boss was frozen) or off an exit the seal cleared. Whether he's where
 * he can be: not in a doorway's zone
 */
static UNUSED s32 ModBossRoom_KeepIn(ModBossRoom* room, PlayState* play) {
    Player* player = GET_PLAYER(play);
    Vec3f* link = &player->actor.world.pos;
    ModBossWay* way;
    Vec3f local;
    Vec3f edge;
    f32 dist;
    s32 clear = true;
    s32 i;

    for (i = 0; i < room->numWays; i++) {
        way = &room->way[i];
        ModBossWay_Local(way, link, &local);
        if (way->kind == MODBOSS_WAY_GROTTO) {
            continue;
        }
        if (way->kind == MODBOSS_WAY_HOLE) {
            dist = sqrtf(SQ(local.x) + SQ(local.z));
            if (dist >= way->halfWidth) {
                continue;
            }
            // Through it to the far side (however far he fell): back inside
            if ((way->side != 0) && (local.y * way->side > WAY_BEYOND)) {
                if (room->hasLastInside) {
                    ModBoss_MovePlayer(play, &room->lastInside, player->actor.shape.rot.y);
                    return false;
                }
                continue;
            }
            if ((local.y > way->bottom) && (local.y < way->top)) {
                // Pushed out of its column, the way he's nearest
                if (dist < 1.0f) {
                    local.x = dist = 1.0f;
                }
                local.x *= way->halfWidth / dist;
                local.z *= way->halfWidth / dist;
                ModBossWay_World(way, &local, &edge);
                ModBoss_ConfinePlayer(play, &edge);
                clear = false;
            }
            continue;
        }
        if ((local.y < way->bottom - 100.0f) || (local.y > way->top + 100.0f)) {
            continue;
        }
        if (way->side == 0) {
            // A doorway inside the room (to another scene): kept off either side of it
            if ((way->kind == MODBOSS_WAY_HALL) && (fabsf(local.x) < way->halfWidth) && (fabsf(local.z) < way->depth) &&
                (local.y > way->bottom) && (local.y < way->top)) {
                local.z = (local.z < 0.0f) ? -way->depth : way->depth;
                ModBossWay_World(way, &local, &edge);
                ModBoss_ConfinePlayer(play, &edge);
                clear = false;
            }
            continue;
        }
        // How far into the room he is (negative: through the doorway, out of it)
        dist = local.z * way->side;
        if (fabsf(local.x) < way->halfWidth + 150.0f) {
            if ((dist < -WAY_BEYOND) && room->hasLastInside) {
                ModBoss_MovePlayer(play, &room->lastInside, player->actor.shape.rot.y);
                return false;
            }
        }
        if ((way->kind == MODBOSS_WAY_HALL) && (fabsf(local.x) < way->halfWidth) && (dist < way->depth) &&
            (local.y > way->bottom) && (local.y < way->top)) {
            local.z = way->depth * way->side;
            ModBossWay_World(way, &local, &edge);
            ModBoss_ConfinePlayer(play, &edge);
            clear = false;
        }
    }
    if ((room->sealed & MOD_SEAL_EXITS) && (player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) &&
        ModBoss_OnSealedExit(player)) {
        if (room->hasLastInside) {
            ModBoss_MovePlayer(play, &room->lastInside, player->actor.shape.rot.y);
        }
        return false;
    }
    return clear;
}

// Whether Link is well inside: further than enterDepth (or the doorway's own reach) from every doorway
static UNUSED s32 ModBossRoom_WellInside(ModBossRoom* room, PlayState* play) {
    Player* player = GET_PLAYER(play);
    ModBossWay* way;
    Vec3f local;
    f32 depth;
    s32 i;

    for (i = 0; i < room->numWays; i++) {
        way = &room->way[i];
        ModBossWay_Local(way, &player->actor.world.pos, &local);
        depth = MAX(room->enterDepth, way->depth);
        if ((way->kind == MODBOSS_WAY_HOLE) || (way->kind == MODBOSS_WAY_GROTTO)) {
            if (sqrtf(SQ(local.x) + SQ(local.z)) < MAX(room->enterDepth, way->halfWidth)) {
                return false;
            }
        } else if ((fabsf(local.x) < way->halfWidth + room->enterDepth) && (fabsf(local.z) < depth)) {
            return false;
        }
    }
    return true;
}

// Every frame from the boss's update: whether Link is inside, the walk-in (entered), the seal kept, a clear waiting
// for its cutscene to end
static UNUSED void ModRoom_Update(ModBossRoom* room, PlayState* play, Actor* boss) {
    Player* player = GET_PLAYER(play);
    s32 settled = ModRoom_Settled(play);
    s32 free;

    room->timer++;
    room->entered = false;
    if (!settled) {
        return; // curRoom can be the room Link is walking towards: all as it was
    }
    if (!room->grottosFound && (room->num >= 0)) {
        ModBossRoom_FindGrottos(room, play);
    }
    room->inside = (room->num < 0) || (play->roomCtx.curRoom.num == room->num);
    if (!room->inside) {
        room->wasInside = false;
    }
    if (room->clearPending) {
        ModRoom_Clear(room, play, room->clearKeep);
    }
    if (room->sealed & MOD_SEAL_WAYS) {
        ModBossRoom_HoldWays(room, play, true);
    }
    // Link's own moves, not the game's placing of him (a void-out, a door, a scene change)
    free = room->inside && (play->transitionTrigger == TRANS_TRIGGER_OFF) &&
           !(player->stateFlags1 & (PLAYER_STATE1_DEAD | PLAYER_STATE1_20000000)) &&
           !(player->stateFlags3 & PLAYER_STATE3_10000000);
    if (free && (room->sealed & (MOD_SEAL_WAYS | MOD_SEAL_EXITS)) && !ModBossRoom_KeepIn(room, play)) {
        return;
    }
    // Where he last stood on the room's own floor (not a platform, not an exit), to bring him back to
    if (free && (player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) && (player->actor.floorBgId == BGCHECK_SCENE) &&
        !ModBoss_OnSealedExit(player)) {
        room->lastInside = player->actor.world.pos;
        room->hasLastInside = true;
    }
    if (!room->inside || room->wasInside) {
        return;
    }
    // The walk-in: the door's camera stopped once he's in, as Big Slime takes over from it, if the boss asks
    if (room->cutDoorCamera && (CutsceneManager_GetCurrentCsId() == CS_ID_GLOBAL_DOOR)) {
        CutsceneManager_Stop(CS_ID_GLOBAL_DOOR);
    }
    // A boss's walk-in waits on the bare gate (its own test of other fights follows); an event's on the side gate's too
    // (ModEvent_CanStartCutscene's own test: no boss fight on)
    if (ModBossRoom_WellInside(room, play) && ModBoss_CanStartCutscene(play) && !(room->side && ModBoss_FightOn())) {
        room->entered = true;
        room->wasInside = true;
    }
}

// From Destroy: whatever the seal changed is put back (only that), and the clear let go. Safe while the scene is
// being taken down and in stopped time, and on a room never sealed
static UNUSED void ModRoom_Destroy(ModBossRoom* room, PlayState* play) {
    ModRoom_Unseal(room, play);
    ModRoom_HoldClear(room, play, false);
    room->clearPending = false;
}

// ---------------------------------------------------------------------------------------------------------------------
// Seals

// FIGHT's restrictions: A, B and all, in that order
static UNUSED u8* ModBossRoom_Restriction(PlayState* play, s32 i) {
    switch (i) {
        case 0:
            return &play->interfaceCtx.restrictions.aButton;
        case 1:
            return &play->interfaceCtx.restrictions.bButton;
        default:
            return &play->interfaceCtx.restrictions.all;
    }
}

// Locks Link in (MODBOSS_SEAL_*), from the boss's update as its fight starts. False, nothing done, until the rooms are
// settled with Link in no door, void-out or scene change, and when the room overflowed: a boss asks again. A door
// still sliding shut is held once it's shut. Take the hold (SEAL_CLEAR) before ModBoss_ClearEnemies
static UNUSED s32 ModRoom_Seal(ModBossRoom* room, PlayState* play, s32 what) {
    Player* player = GET_PLAYER(play);
    u8* restriction;
    s32 i;

    if (!ModRoom_Settled(play) || (player->stateFlags1 & PLAYER_STATE1_20000000) ||
        (play->transitionTrigger != TRANS_TRIGGER_OFF) || (play->transitionMode != TRANS_MODE_OFF) || room->overflow) {
        return false;
    }
    what &= ~room->sealed;
    if ((what & MOD_SEAL_EXITS) && !ModBoss_SealExits(play)) {
        return false;
    }
    room->sealed |= what;
    if (what & MOD_SEAL_WAYS) {
        ModBossRoom_HoldWays(room, play, true);
    }
    if (what & MOD_SEAL_FIGHT) {
        // A house's rules lifted: its run speed and its A-button jump and roll (the room's type), its buttons
        if ((play->roomCtx.curRoom.num == room->num) && (play->roomCtx.curRoom.type == ROOM_TYPE_INDOORS)) {
            room->savedType = play->roomCtx.curRoom.type;
            play->roomCtx.curRoom.type = ROOM_TYPE_DUNGEON;
            func_80123140(play, player);
        }
        for (i = 0; i < 3; i++) {
            restriction = ModBossRoom_Restriction(play, i);
            if (*restriction != 0) {
                room->savedRestrictions[i] = *restriction;
                room->wroteRestrictions |= 1 << i;
                *restriction = 0;
            }
        }
    }
    if (what & MOD_SEAL_CLEAR) {
        ModRoom_HoldClear(room, play, true);
    }
    return true;
}

// Lets him out (ModRoom_Clear does it first)
static UNUSED void ModRoom_Unseal(ModBossRoom* room, PlayState* play) {
    u8* restriction;
    s32 i;

    if (room->sealed & MOD_SEAL_EXITS) {
        ModBoss_UnsealExits(play);
    }
    if (room->sealed & MOD_SEAL_CLEAR) {
        ModRoom_HoldClear(room, play, false);
    }
    if (!ModBoss_SceneEnding(play)) {
        if (room->sealed & MOD_SEAL_WAYS) {
            ModBossRoom_HoldWays(room, play, false);
        }
        // Only what the seal changed, and only if it's still as the seal left it (a room change reads the type again,
        // and a blue warp in a lair raises its own restrictions)
        if ((room->savedType != 0xFF) && (play->roomCtx.curRoom.num == room->num) &&
            (play->roomCtx.curRoom.type == ROOM_TYPE_DUNGEON)) {
            play->roomCtx.curRoom.type = room->savedType;
            func_80123140(play, GET_PLAYER(play));
        }
        for (i = 0; i < 3; i++) {
            restriction = ModBossRoom_Restriction(play, i);
            if ((room->wroteRestrictions & (1 << i)) && (*restriction == 0)) {
                *restriction = room->savedRestrictions[i];
            }
        }
    }
    room->savedType = 0xFF;
    room->wroteRestrictions = 0;
    room->sealed = 0;
}

// From the boss's draw: a curtain of flames across each sealed door and hall, in `prim` and `env` (the arena's)
static UNUSED void ModRoom_Draw(ModBossRoom* room, PlayState* play, u8* prim, u8* env) {
    ModBossWay* way;
    Vec3f local;
    Vec3f pos;
    s32 i;
    s32 j;

    if (!(room->sealed & MOD_SEAL_WAYS)) {
        return;
    }
    for (i = 0; i < room->numWays; i++) {
        way = &room->way[i];
        if (!way->held || ((way->kind != MODBOSS_WAY_DOOR) && (way->kind != MODBOSS_WAY_HALL))) {
            continue;
        }
        // Five flames across it, on the room's side
        for (j = 0; j < 5; j++) {
            local.x = (j - 2) * (way->halfWidth * 0.5f);
            local.y = 0.0f;
            local.z = 15.0f * way->side;
            ModBossWay_World(way, &local, &pos);
            ModFx_DrawFlame(play, &pos, 0.02f, prim, env, room->timer + j * 7);
        }
    }
}

// Link put back at `pos` as a wall puts him back: the hookshot's pull ended, what carries him (Epona, a vehicle)
// moved with him
static UNUSED void ModBoss_ConfinePlayer(PlayState* play, Vec3f* pos) {
    Player* player = GET_PLAYER(play);
    Actor* mover;
    f32 dx = pos->x - player->actor.world.pos.x;
    f32 dz = pos->z - player->actor.world.pos.z;

    // The hookshot's pull ends here, as if he'd got there; what carries him (Epona, a vehicle, which seats him again
    // each frame) moves with him and stops
    ModBoss_EndHookshot(play, NULL);
    mover = ModBoss_PlayerMover(play);
    if ((mover != NULL) && (mover->id != ACTOR_ARMS_HOOK)) {
        mover->world.pos.x += dx;
        mover->world.pos.z += dz;
        mover->prevPos = mover->world.pos;
        mover->speed = 0.0f;
    }
    player->actor.world.pos.x = pos->x;
    player->actor.world.pos.z = pos->z;
    // A long way: no wall check between there and here (home.pos is where Player's next one starts)
    if (SQ(dx) + SQ(dz) > SQ(40.0f)) {
        player->actor.prevPos = player->actor.home.pos = player->actor.world.pos;
    }
}

// `to` brought back to where the line from `from` first crosses one of the room's doorways (a hall or an open door has
// no wall to stop a ray: ModBossArena_PlaceWalls). Whether it did
static UNUSED s32 ModRoom_ClipLine(ModBossRoom* room, Vec3f* from, Vec3f* to) {
    ModBossWay* way;
    Vec3f a;
    Vec3f b;
    f32 best = 1.0f;
    f32 t;
    s32 i;

    for (i = 0; i < room->numWays; i++) {
        way = &room->way[i];
        if ((way->kind != MODBOSS_WAY_DOOR) && (way->kind != MODBOSS_WAY_HALL)) {
            continue;
        }
        ModBossWay_Local(way, from, &a);
        ModBossWay_Local(way, to, &b);
        if ((a.z > 0.0f) == (b.z > 0.0f)) {
            continue;
        }
        // Where it crosses the doorway's plane, and whether that's in the doorway
        t = a.z / (a.z - b.z);
        if ((t < best) && (fabsf(a.x + t * (b.x - a.x)) < way->halfWidth)) {
            best = t;
        }
    }
    if (best >= 1.0f) {
        return false;
    }
    // A little short of the plane
    t = MAX(0.0f, best - 10.0f / MAX(1.0f, Math_Vec3f_DistXYZ(from, to)));
    to->x = from->x + t * (to->x - from->x);
    to->y = from->y + t * (to->y - from->y);
    to->z = from->z + t * (to->z - from->z);
    return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The room's clear

// The room's clear held off, or let go: enemies dying in it (the boss's minions, ModBoss_ClearEnemies, what lived
// there) can't open its room-clear doors, raise its room-clear chests or stop its timer. Airtight: the game counts one
// enemy more in the scene while it's held. Never with the game's mini-bosses as minions (Gekko, Big Slime, Gomess set
// the clear themselves). Letting go clears nothing: ModRoom_Clear does
static UNUSED void ModRoom_HoldClear(ModBossRoom* room, PlayState* play, s32 hold) {
    if (!hold == !room->holding) {
        return;
    }
    room->holding = (hold != 0);
    ModBoss_HoldRoomClear(play, hold);
}

// The fight's won: the seal comes off and the room is cleared the game's way, its room-clear doors opening and its
// chests rising with their own cutscenes. `keep`: for the cycle (its enemies don't come back), else until Link leaves
// it (room-clear doors and chests keep it for the cycle whatever this says). Waits for any cutscene to end. End the
// boss's theme first: a door opening hands the music back
static UNUSED void ModRoom_Clear(ModBossRoom* room, PlayState* play, s32 keep) {
    // Not under a cutscene (the boss's own camera, a door's): the doors' and chests' own cutscenes start under it
    if (Play_InCsMode(play) || (CutsceneManager_GetCurrentCsId() != CS_ID_NONE)) {
        room->clearPending = true;
        room->clearKeep = keep;
        return;
    }
    room->clearPending = false;
    ModRoom_Unseal(room, play);
    ModRoom_HoldClear(room, play, false);
    // The game's flag functions have no bounds (32 rooms)
    if ((room->num >= 0) && (room->num < 32)) {
        Flags_SetClearTemp(play, room->num);
        if (keep) {
            Flags_SetClear(play, room->num);
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Actors in rooms

// An actor put into room `room` (-1: kept through room changes, ModActor_Persist's) through ModActor_Spawn: spawned
// even in a room cleared this cycle (the game refuses enemies there: the clear is lifted round the spawn), with no
// parent (the game's enemies read their parent as one of their own kind). NULL when it can't be (the actor table full,
// its object not loaded: ModObject_Request)
static UNUSED Actor* ModActor_SpawnInRoom(PlayState* play, s16 id, Vec3f* pos, s16 yaw, s32 params, s32 room) {
    s32 cur = play->roomCtx.curRoom.num;
    // The game refuses an enemy in a room cleared this cycle (by Link's room): lifted round the spawn, whose Init runs
    // inside it (its object loaded), so an Init that kills itself in a cleared room doesn't either
    s32 lift = (cur >= 0) && (cur < 32) && Flags_GetClear(play, cur);
    Actor* actor;

    if (lift) {
        Flags_UnsetClear(play, cur);
    }
    actor = ModActor_Spawn(play, NULL, id, pos, yaw, params, (room < 0) ? MOD_SPAWN_ALL_ROOMS : 0);
    if (lift) {
        Flags_SetClear(play, cur);
    }
    if ((actor != NULL) && (room >= 0)) {
        actor->room = room;
    }
    return actor;
}

// A boss's add: in its room, and claimed for its fight (MODBOSS_CLAIM_ADD: the gathering, telekinesis and
// ModBoss_ClearEnemies leave it alone). From its update, its fight on
static UNUSED Actor* ModBoss_SpawnMinion(PlayState* play, Actor* boss, s16 id, Vec3f* pos, s16 yaw, s32 params) {
    Actor* actor = ModActor_SpawnInRoom(play, id, pos, yaw, params, boss->room);

    ModBoss_ClaimActor(play, actor, MODBOSS_CLAIM_ADD);
    return actor;
}

// One more (ModBoss_SpawnMinion); NULL when there are MOD_SPAWNS_MAX already, or it can't be
static UNUSED Actor* ModSpawns_Spawn(ModBossMinions* minions, PlayState* play, Actor* boss, s16 id, Vec3f* pos,
                                     s16 yaw, s32 params) {
    Actor* actor;
    s32 i;

    for (i = 0; (i < MOD_SPAWNS_MAX) && (minions->actor[i] != NULL); i++) {}
    if (i == MOD_SPAWNS_MAX) {
        return NULL;
    }
    actor = ModBoss_SpawnMinion(play, boss, id, pos, yaw, params);
    if (actor != NULL) {
        minions->actor[i] = actor;
        minions->id[i] = actor->id;
        minions->count++;
    }
    return actor;
}

// Every frame from the boss's update: the dead are let go. How many are left
static UNUSED s32 ModSpawns_Update(ModBossMinions* minions, PlayState* play) {
    s32 i;

    minions->count = 0;
    for (i = 0; i < MOD_SPAWNS_MAX; i++) {
        if (minions->actor[i] == NULL) {
            continue;
        }
        // Gone (killed, or unloaded with its room): its claim goes with the fight's others
        if (!ModActor_Alive(play, minions->actor[i], minions->id[i])) {
            minions->actor[i] = NULL;
        } else {
            minions->count++;
        }
    }
    return minions->count;
}

// All gone (in a puff of smoke with `puff`): when it's beaten, and from Destroy (while the scene is being taken down
// it only forgets them)
static UNUSED void ModSpawns_KillAll(ModBossMinions* minions, PlayState* play, s32 puff) {
    Actor* actor;
    s32 i;

    // While the scene is being taken down the enemies were destroyed before the bosses: nothing to touch
    for (i = 0; (i < MOD_SPAWNS_MAX) && !ModBoss_SceneEnding(play); i++) {
        actor = minions->actor[i];
        if ((actor == NULL) || !ModActor_Alive(play, actor, minions->id[i])) {
            continue;
        }
        if (puff) {
            ModFx_Vanish(play, &actor->world.pos, 20.0f, true);
        }
        Actor_Kill(actor);
        ModBoss_ReleaseActor(actor);
    }
    bzero(minions, sizeof(ModBossMinions));
}

// ---------------------------------------------------------------------------------------------------------------------
// Rewards

// The heart container's out: the kit's (1) or the game's own, in a lair (2)
#define HEART_KIT 1
#define HEART_LAIR 2
// The warp: waiting for its object (1), out (2)
#define WARP_WAITING 1
#define WARP_OUT 2

// Whether this is one of the game's boss lairs (Odolwa's, Goht's, Gyorg's, Twinmold's): their blue warp gives the
// remains and clears the temple, and their heart container's flag is kept
static UNUSED s32 ModBoss_InLair(PlayState* play) {
    return (play->sceneId == SCENE_MITURIN_BS) || (play->sceneId == SCENE_HAKUGIN_BS) ||
           (play->sceneId == SCENE_SEA_BS) || (play->sceneId == SCENE_INISIE_BS);
}

// The heart container at `pos`, spinning and growing in like the game's and taken like it (GI_HEART_CONTAINER). The
// boss stands in for the game's actor (it's moved there, the giver): from then on it mustn't draw itself, be targeted
// or be hit, and lives until it's taken. In a lair, the game's own (Item_B_Heart) is put out instead
static UNUSED void ModBossReward_Heart(ModBossReward* reward, PlayState* play, Actor* boss, Vec3f* pos) {
    reward->heartPos = *pos;
    reward->heartScale = 0.0f;
    reward->heartSpin = 0;
    if (ModBoss_InLair(play)) {
        // The lair keeps its own heart container's flag (collectible 0x1F) through the Song of Time; anywhere else it
        // would come back every cycle, or hide behind the scene's own use of the flag. None if it's taken already
        reward->heartOut =
            (ModActor_SpawnInRoom(play, ACTOR_ITEM_B_HEART, pos, 0, BHEART_PARAM_NORMAL, boss->room) != NULL)
                ? HEART_LAIR
                : 0;
        return;
    }
    ModObject_Request(play, OBJECT_GI_HEARTS);
    reward->heartOut = HEART_KIT;
    // The boss is the giver, where the heart is (the offer measures from it), and no longer a target or hostile
    boss->world.pos = *pos;
    boss->speed = 0.0f;
    boss->flags &= ~(ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_HOSTILE);
}

// The blue warp at `pos`, in the boss's room: in a lair, the game's own way (the remains, the Giants); anywhere else
// it takes Link out by `exitIndex` (play->setupExitList's, or MODBOSS_WARP_BACK), or to `entrance` (an ENTRANCE() of
// any scene) if it isn't 0. Never takes him on Epona or at the wheel (the game's holds him there: it crashes). Don't
// tint the sky while it's out (its Destroy wipes the light's offsets)
static UNUSED void ModBossReward_Warp(ModBossReward* reward, PlayState* play, Actor* boss, Vec3f* pos, s32 exitIndex,
                                      u16 entrance) {
    reward->warpPos = *pos;
    reward->warpExit = exitIndex;
    reward->warpEntrance = entrance;
    reward->warpRoom = boss->room;
    reward->warpOut = WARP_WAITING;
    // Awake while the warp holds Link (the game freezes its bosses then), or it can't say where that leads
    boss->flags |= ACTOR_FLAG_FREEZE_EXCEPTION;
    ModObject_Request(play, OBJECT_WARP1);
}

// The boss's warp, found again (a room change can take it, with its object)
static UNUSED Actor* ModBossReward_FindWarp(ModBossReward* reward, PlayState* play) {
    Actor* actor = play->actorCtx.actorLists[ACTORCAT_ITEMACTION].first;

    for (; actor != NULL; actor = actor->next) {
        if ((actor->id == ACTOR_DOOR_WARP1) && (actor->update != NULL) &&
            (Math_Vec3f_DistXYZ(&actor->home.pos, &reward->warpPos) < 1.0f)) {
            return actor;
        }
    }
    return NULL;
}

// Every frame from the boss's update while a reward is out: MODBOSS_REWARD_* bits
static UNUSED s32 ModBossReward_Update(ModBossReward* reward, PlayState* play, Actor* boss) {
    Player* player = GET_PLAYER(play);
    Actor* warp;
    s32 result = 0;

    if (reward->heartOut == HEART_LAIR) {
        if (Flags_GetCollectible(play, 0x1F)) {
            reward->heartOut = 0;
            result |= MODBOSS_REWARD_HEART_TAKEN;
        }
    } else if ((reward->heartOut == HEART_KIT) && ModObject_Ready(play, OBJECT_GI_HEARTS)) {
        // Spinning and growing in, as the game's (Item_B_Heart)
        reward->heartSpin += 0x400;
        Math_ApproachF(&reward->heartScale, 0.4f, 0.1f, 0.01f);
        boss->world.pos = reward->heartPos;
        if (Actor_HasParent(boss, play)) {
            // Taken: Player made the boss his giver's parent, which a time stop would then leave unfrozen
            boss->parent = NULL;
            reward->heartOut = 0;
            result |= MODBOSS_REWARD_HEART_TAKEN;
        } else {
            Actor_OfferGetItem(boss, play, GI_HEART_CONTAINER, 30.0f, 80.0f);
        }
    } else if (reward->heartOut == HEART_KIT) {
        // Its object thrown out by a room change: asked again
        ModObject_Request(play, OBJECT_GI_HEARTS);
    }

    if ((reward->warpOut == WARP_WAITING) && ModObject_Ready(play, OBJECT_WARP1) &&
        (ModActor_SpawnInRoom(play, ACTOR_DOOR_WARP1, &reward->warpPos, 0, (reward->warpExit << 8) | ENDOORWARP1_FF_1,
                              reward->warpRoom) != NULL)) {
        reward->warpOut = WARP_OUT;
    }
    if (reward->warpOut == WARP_OUT) {
        warp = ModBossReward_FindWarp(reward, play);
        if (warp == NULL) {
            reward->warpOut = WARP_WAITING;
            ModObject_Request(play, OBJECT_WARP1);
        } else if (player->csActor == warp) {
            // Taking him: somewhere else than its exit, every frame (it writes its own every frame)
            if ((play->transitionTrigger != TRANS_TRIGGER_OFF) || (play->transitionMode != TRANS_MODE_OFF)) {
                result |= MODBOSS_REWARD_WARPING;
                if (reward->warpEntrance != 0) {
                    ModScene_Redirect(play, reward->warpEntrance, TRANS_TYPE_FADE_WHITE, TRANS_TYPE_FADE_WHITE);
                } else if ((reward->warpExit == MODBOSS_WARP_BACK) && (gSaveContext.respawnFlag == -1)) {
                    // The game's way back is a void out's, which costs a heart as he lands: the same spot, for nothing
                    gSaveContext.respawnFlag = RESPAWN_MODE_TOP + 1;
                }
            }
        } else if (!ModLink_CanAct(play, MOD_LINK_NOT_EPONA | MOD_LINK_NOT_DRIVING)) {
            // It holds Link in a cutscene with no test for the horse or the wheel: it waits while he's on one
            ModActor_Freeze(warp, 2);
        }
    }
    return result;
}

// Last in the boss's draw: the heart container (it uses segment 6 for the heart's object, and puts the boss's back)
static UNUSED void ModBossReward_Draw(ModBossReward* reward, PlayState* play, Actor* boss) {
    s32 slot;

    if ((reward->heartOut != HEART_KIT) || !ModObject_Ready(play, OBJECT_GI_HEARTS)) {
        return;
    }
    slot = Object_GetSlot(&play->objectCtx, OBJECT_GI_HEARTS);

    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL25_Opa(play->state.gfxCtx);
    gSPSegment(POLY_OPA_DISP++, 0x06, play->objectCtx.slots[slot].segment);
    Matrix_Translate(reward->heartPos.x, reward->heartPos.y + 20.0f, reward->heartPos.z, MTXMODE_NEW);
    Matrix_RotateYS(reward->heartSpin, MTXMODE_APPLY);
    Matrix_Scale(reward->heartScale, reward->heartScale, reward->heartScale, MTXMODE_APPLY);
    MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_OPA_DISP++, gGiHeartBorderDL);
    gSPDisplayList(POLY_OPA_DISP++, gGiHeartContainerDL);
    // The boss's own object back
    gSPSegment(POLY_OPA_DISP++, 0x06, play->objectCtx.slots[boss->objectSlot].segment);

    CLOSE_DISPS(play->state.gfxCtx);
}

// A chest (En_Box, ENBOX_TYPE_*) at `pos` in room `room`, holding `getItemId` (GI_*, below 0x80) with the scene's chest
// flag `chestFlag` (0x00-0x1F, which keeps it opened for the cycle). A ROOM_CLEAR type rises when ModRoom_Clear
// clears the room. NULL until its object is in (call again), or when it can't be spawned
static UNUSED Actor* ModReward_Chest(PlayState* play, s32 room, Vec3f* pos, s16 yaw, s32 type, s32 getItemId,
                                       s32 chestFlag) {
    if ((ModObject_Request(play, OBJECT_BOX) <= OBJECT_SLOT_NONE) || !ModObject_Ready(play, OBJECT_BOX)) {
        return NULL;
    }
    return ModActor_SpawnInRoom(play, ACTOR_EN_BOX, pos, yaw, ENBOX_PARAMS(type, getItemId & 0x7F, chestFlag), room);
}

// ---------------------------------------------------------------------------------------------------------------------
// The arena's wall on the room's own walls (mod_boss_terrain.h's ModBossArena)

/**
 * The arena's wall on the room's own walls: measured along MOD_BOSS_ARENA_POINTS ways from `centre`, at chest height, as
 * far as the first wall or `reach`, and invisible (the walls show where it is). In `room` (the boss's ModBossRoom, or
 * NULL) each way stops at the room's doorways (ModRoom_ClipLine): a hall or an open door has no wall to stop a ray,
 * which would run on into the next room. Not fitted (measured from them, it fits). In a room with walls and a ceiling;
 * it holds Link as every Place's wall does (mod_boss_terrain.h)
 */
static UNUSED void ModBossArena_PlaceWalls(ModBossArena* arena, PlayState* play, Vec3f* centre, f32 reach,
                                           ModBossRoom* room) {
    Vec2f points[MOD_BOSS_ARENA_POINTS];
    Vec3f from = *centre;
    Vec3f to;
    Vec3f hit;
    s32 i;

    // At chest height, the scene's own walls only, faces turned towards the middle: the first wall out along each way
    from.y += 50.0f;
    for (i = 0; i < MOD_BOSS_ARENA_POINTS; i++) {
        ModBoss_Offset(&to, &from, (s16)(i * (0x10000 / MOD_BOSS_ARENA_POINTS)), reach, 0.0f, 0.0f);
        if (ModBossArena_SceneWall(play, &from, &to, &hit)) {
            to = hit;
        }
        // Not out through a doorway of the room (the kit's rooms)
        if (room != NULL) {
            ModRoom_ClipLine(room, &from, &to);
        }
        points[i].x = to.x;
        points[i].z = to.z;
    }
    ModBossArena_PlacePoints(arena, play, centre, points, MOD_BOSS_ARENA_POINTS, false);
    // The room's own walls show where it is
    ModBossArena_SetStyle(arena, MODBOSS_ARENA_INVISIBLE);
}

#endif
