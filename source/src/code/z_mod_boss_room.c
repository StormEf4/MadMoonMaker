/*
 * File: z_mod_boss_room.c
 * Description: Mod - the boss kit's part about rooms, dungeons, seals and rewards (see mod_boss_room.h): what several
 * rooms share and what the game's code or a module asks
 *
 * The rest (a room's doorways, its seal, its clear, its adds, its rewards) is the overlay kit
 * src/kit/mod_boss_room.inc.c, compiled into the actor that uses it: here only the kit's own state (the exits a seal
 * cleared, the holds on a room's clear) and what reads and writes it, forgotten with the scene, and the pieces a module
 * or the game's code calls (whether the rooms are settled, an object asked for, an actor kept through room changes,
 * drops spread, a get-item offered). Everything a boss asks here runs from its own update or draw, so a time stop
 * freezes it with the boss; what a seal holds without a frame's work (the cleared exits, the extra enemy counted) holds
 * in stopped time too. The kit's own row only forgets the scene before's.
 */

#include "global.h"
#include "mod_boss.h"
#include "mod_link.h"
#include "mod_foreign.h"
#include "z_en_item00.h"

// The walk-in's `side` (an event's room, mod_event.h) took a byte of what was the flames' s16 timer, so a room is the
// size it always was (676 bytes), and so is every actor with one
typedef char ModBossRoomSize[(sizeof(ModBossRoom) == 676) ? 1 : -1];

// ---------------------------------------------------------------------------------------------------------------------
// The kit's own state: the exits a seal cleared, and the holds on a room's clear. Forgotten with the scene (the scene's
// collision is read in again and the actor lists are cleared at every scene start, so nothing of it can outlive it)

// The exits a seal cleared (their type mod_boss_room.h's). Not static: the room kit's seal (src/kit/mod_boss_room.inc.c)
// clears them and puts them back
ModBossSealedExit gModBossSealedExits[MODBOSS_SEAL_EXITS_MAX];
u8 gModBossSealedCount;
u8 gModBossExitSeals; // Rooms holding the exits cleared: the last to let go puts them back
static u8 sClearHolds; // Enemies counted more than there are (ModBoss_HoldRoomClear)
static s16 sKeptObjects[MODOBJECT_PERSIST_MAX]; // Objects kept for the scene (MODOBJECT_PERSIST), 0 for none

void ModBossRoom_OnSceneStart(PlayState* play) {
    gModBossSealedCount = 0;
    gModBossExitSeals = 0;
    sClearHolds = 0;
    bzero(sKeptObjects, sizeof(sKeptObjects));
}

// ---------------------------------------------------------------------------------------------------------------------
// Rooms

s32 ModRoom_Settled(PlayState* play) {
    return (play->roomCtx.status == 0) && (play->roomCtx.prevRoom.num < 0) && (play->roomCtx.curRoom.num >= 0);
}


// The seal's clearing the scene's exits, putting them back and whether Link stands on one (ModBoss_SealExits,
// _UnsealExits, _OnSealedExit) are the room kit's, src/kit/mod_boss_room.inc.c: here only their state

// ---------------------------------------------------------------------------------------------------------------------
// The room's clear

void ModBoss_HoldRoomClear(PlayState* play, s32 hold) {
    ActorListEntry* enemies = &play->actorCtx.actorLists[ACTORCAT_ENEMY];

    // The game sets a room's clear when the last enemy in it goes (Actor_RemoveFromCategory): while one more is counted
    // than there is, the count never gets there. Only that function and the one adding an actor read the count
    if (hold) {
        sClearHolds++;
        enemies->length++;
    } else if (sClearHolds > 0) {
        sClearHolds--;
        if (!ModBoss_SceneEnding(play) && (enemies->length > 0)) {
            enemies->length--;
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Actors in rooms

s32 ModObject_Request(PlayState* play, s16 objectId) {
    ObjectContext* ctx = &play->objectCtx;
    s32 slot = Object_GetSlot(ctx, objectId);
    s32 n = ctx->numEntries;
    uintptr_t size;

    // There (or loading) already
    if (slot > OBJECT_SLOT_NONE) {
        return slot;
    }
    if ((objectId <= 0) || (objectId >= OBJECT_ID_MAX) || (n >= ARRAY_COUNT(ctx->slots) - 1)) {
        return OBJECT_SLOT_NONE;
    }
    // Never a piece of another game's that isn't in this ROM (its file is its hole, zeros: mod_foreign.h)
    if (ModForeign_ObjectAbsent(objectId)) {
        return OBJECT_SLOT_NONE;
    }
    // At the end of the scene's list, as a room's own objects are added: the free space starts at the next slot's
    size = gObjectTable[objectId].vromEnd - gObjectTable[objectId].vromStart;
    if ((size == 0) || ((uintptr_t)ctx->slots[n].segment + size > (uintptr_t)ctx->spaceEnd)) {
        return OBJECT_SLOT_NONE;
    }
    // Loaded in the background (Object_UpdateEntries, every frame)
    ctx->slots[n + 1].segment = func_8012F73C(ctx, n, objectId);
    ctx->numEntries = n + 1;
    return n;
}

s32 ModObject_RequestEx(PlayState* play, s16 objectId, s32 flags) {
    s32 i;

    // Never kept for the scene when it's a piece of another game's that isn't in this ROM (mod_foreign.h)
    if (ModForeign_ObjectAbsent(objectId)) {
        return OBJECT_SLOT_NONE;
    }
    if (flags & MODOBJECT_PERSIST) {
        for (i = 0; i < MODOBJECT_PERSIST_MAX; i++) {
            if ((sKeptObjects[i] == objectId) || (sKeptObjects[i] == 0)) {
                sKeptObjects[i] = objectId;
                break;
            }
        }
    }
    return ModObject_Request(play, objectId);
}

void ModBossRoom_OnRoomActors(PlayState* play, s32 prevHalfDay, s32 halfDay) {
    s32 i;

    // (Before the room's own actors read the list: they find it there, or loading)
    for (i = 0; (i < MODOBJECT_PERSIST_MAX) && (sKeptObjects[i] != 0); i++) {
        ModObject_Request(play, sKeptObjects[i]);
    }
}

s32 ModObject_Ready(PlayState* play, s16 objectId) {
    s32 slot = Object_GetSlot(&play->objectCtx, objectId);

    return (slot > OBJECT_SLOT_NONE) && Object_IsLoaded(&play->objectCtx, slot);
}

void ModActor_Persist(Actor* actor) {
    actor->flags |= ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED;
    actor->room = -1;
}

// ---------------------------------------------------------------------------------------------------------------------
// Rewards

void ModReward_Drops(PlayState* play, Vec3f* pos, s32 item00, s32 count, f32 radius) {
    Player* player = GET_PLAYER(play);
    ModBossGround ground;
    Vec3f spot;
    s32 i;
    s32 step;

    for (i = 0; i < count; i++) {
        ModBoss_Offset(&spot, pos, (s16)(i * (0x10000 / MAX(count, 1)) + (s16)Rand_CenteredFloat(0x2000)),
                       radius * Rand_ZeroOne(), 0.0f, 0.0f);
        // Over water or a pit, pulled in towards Link; at his feet if there's no ground on the way
        for (step = 0; step < 3; step++) {
            if ((ModBoss_ProbeGround(play, NULL, &spot, 100.0f, 20.0f, &ground) != MODBOSS_GROUND_NONE) &&
                ModBoss_IsSafeGround(&ground)) {
                break;
            }
            spot.x += (player->actor.world.pos.x - spot.x) * 0.5f;
            spot.z += (player->actor.world.pos.z - spot.z) * 0.5f;
        }
        if (step == 3) {
            spot = player->actor.world.pos;
        } else {
            spot.y = ground.floorY;
        }
        spot.y += 10.0f;
        Item_DropCollectible(play, &spot, item00);
    }
}

// A get-item offered (ModReward_Offer) is the claim kit's, src/kit/mod_boss_claim.inc.c

