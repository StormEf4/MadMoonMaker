/*
 * File: z_mod_place.c
 * Description: Mod: places, the scene additions table (see mod_place.h)
 *
 * The table, sPlaceLines, and what makes its lines so: at a scene's start its lines are found, its exits taken into a
 * copy of the module's own (when a line sends one elsewhere or a door has its own) and its doors between rooms
 * changed; at each pass over a room's actors (the dispatcher's onRoomActors: a room loaded, a dawn or a dusk) the
 * room's own list is changed in its RAM copy and what's added is spawned; every frame the exits are sent where their
 * lines say. Every edit of a room's list is undone at the next pass of the same load, before the lines are asked
 * again.
 *
 * A DROP line watches its enemy every frame, and spawns what it drops where it fell once it's gone.
 *
 * A GROTTO line sends Link's drop into one of the room's grotto holes elsewhere, the frame his fall's scene change
 * begins, and marks his way back at the hole.
 *
 * With no line for a scene, nothing here touches the game: every function returns at its first test (sNumLines is 0,
 * no exits are taken, no way back is marked, no DROP line is kept).
 */

#include "global.h"
#include "mod_place.h"
#include "mod_scene.h"
// A GROTTO line names a spawn of a scene of the mod's by its name (MOD_<SCENE>_SPAWN_<NAME>)
#include "mod_scene_names.h"
#include "mod_boss.h"
#include "mod_flags.h"
// A line's cond may need a quest at a step (MOD_FLAG_QUEST, MOD_QUEST_FLAG)
#include "mod_quest.h"
#include "mod_solid.h"
#include "mod_enemy.h"
#include "overlays/actors/ovl_En_Door/z_en_door.h"
#include "mod_hooks.h"
#include "mod_item.h" // The lines' items (MODCOND_NOT_ITEM, a drop's)
#include "overlays/actors/ovl_En_Mod_Pickup/z_en_mod_pickup.h"

// A scene's lines (more are passed by). Raised on purpose from 32 to 40 (16 bytes): the trial build's field holds a
// gallery of every solid piece and variant besides its own lines, 33 with the school's screen (MOD_SOLID_SCHOOL_SCREEN);
// and from 40 to 44 (8 bytes): the flash chain's three enemies made it 41
#define SCENE_LINES_MAX 44
// Entries of a room's list changed at once (more aren't changed)
#define UNDO_MAX 16
// How far out in front of a way back's door Link comes back (and walks on from)
#define WAY_BACK_OUT 30.0f
// How near the door Link has to be when he goes through it
#define WAY_BACK_NEAR 150.0f
// How near a grotto hole's middle Link is as his fall into it begins (DoorAna_GrabLink holds him within 20 of it)
#define GROTTO_NEAR 40.0f
// A grotto hole's kind (its params' bits 8-9, DOORANA_TYPE_BITMASK in z_door_ana.h), and the kind whose way is the
// scene's exit list (DOORANA_TYPE_VISIBLE_SCENE_EXIT), which marks no way back of its own
#define GROTTO_KIND 0x300
#define GROTTO_KIND_EXIT 0x300

// The game's spawn of a scene entry (z_actor.c, in no header)
Actor* Actor_SpawnEntry(ActorContext* actorCtx, ActorEntry* actorEntry, PlayState* play);

/**
 * The scene additions table: a line each (mod_place.h), found by its condition's scene. tools/kit.py new-place
 * writes one above the end, tools/kit.py list places shows them, tools/kit.py room <SCENE> prints what a line has to
 * name (from the user's own ROM), and tools/check_places.py checks them. (Each line: what, room, flags, exit, actor,
 * new actor, params, object, place, rotation, new place, entrance, and its condition: scene, flags, half-days, time
 * from and to, forms, mask, a flag needed and one not, room, spawn, item, stage from and to, the room and the stages
 * always 0)
 */
static const ModPlaceLine sPlaceLines[] = {
    // (The end of the table: new lines go above this one)
    { MODPLACE_NONE },
};

// sPlaceLines' lines, its end's line left out
#define PLACE_TABLE_LINES (ARRAY_COUNT(sPlaceLines) - 1)

// Lines a module registered at run time (ModPlace_AddLines), read after sPlaceLines' (NULL: none)
static const ModPlaceLine* sMoreLines;

// A line by its index: sPlaceLines' first, then the registered table's
static const ModPlaceLine* ModPlace_Line(s32 index) {
    return (index < PLACE_TABLE_LINES) ? &sPlaceLines[index] : &sMoreLines[index - PLACE_TABLE_LINES];
}

void ModPlace_AddLines(const ModPlaceLine* lines) {
    sMoreLines = lines;
}

typedef struct ModPlaceUndo {
    s16 index;        // The entry's place in the room's list (a SKIP's: -1 - it, its entry spawned here when the line
                      // stops holding)
    ActorEntry entry; // As it was
} ModPlaceUndo;

// This scene's lines, by their index (ModPlace_Line: sPlaceLines', then a registered table's)
static s16 sLines[SCENE_LINES_MAX];
static u8 sNumLines;
// The room load whose list the edits were made in (NULL: none, a room with no list of its own), and the edits (that
// room load; a load reads the room's file afresh, so the last load's are forgotten, never put back)
static ActorEntry* sList;
static ModPlaceUndo sUndo[UNDO_MAX];
static u8 sNumUndo;
// The scene's own exits, and the copy play->setupExitList points at while the scene has an EXIT or DOOR line (the
// scene)
static u8 sExitsTaken;
static u16* sSceneExits;
static u16 sExits[MODPLACE_EXIT_FIRST + MODPLACE_EXIT_MAX];
// Where the last way back's door left Link to come back to (respawn[RESPAWN_MODE_UNK_3]'s, until it's used: kept
// through the scene change it's for)
static u8 sWayBack;
static Vec3f sWayBackPos;
// Link sent into the next scene by its respawn data (the way back, an ARRIVE exit): that scene's way in for a void-out
// and a game over is then where he lands (ModPlace_OnSceneStart), as Player_Init leaves it on respawnFlag 4
static u8 sLanded;
// The ARRIVE exit line that holds this frame (frameInput's, asked in post: ModPlace_Post), or NULL
static const ModPlaceLine* sArrive;
// The scene's DROP line and what it watches (mod_place.h)
ModPlaceDrop gModPlaceDrop;

static s32 ModPlace_SamePlace(const Vec3s* a, const Vec3s* b) {
    return (a->x == b->x) && (a->y == b->y) && (a->z == b->z);
}

// The half-days a line's actor has (an ADD's, a DOOR's): its condition's, or all
static s32 ModPlace_HalfDays(const ModPlaceLine* line) {
    return (line->cond.halfDays != 0) ? line->cond.halfDays : HALFDAYBIT_ALL;
}

/**
 * The scene's exits copied into sExits, with each DOOR's own above them, and play->setupExitList pointed at the copy.
 * The list has no length: past the end of a shorter one this reads the scene file's other data, which no exit of the
 * scene names
 */
static void ModPlace_TakeExits(PlayState* play) {
    const ModPlaceLine* line;
    s32 i;

    sSceneExits = play->setupExitList;
    bzero(sExits, sizeof(sExits));
    if (sSceneExits != NULL) {
        bcopy(sSceneExits, sExits, MODPLACE_EXIT_FIRST * sizeof(u16));
    }
    for (i = 0; i < sNumLines; i++) {
        line = ModPlace_Line(sLines[i]);
        if (line->what == MODPLACE_DOOR) {
            sExits[line->exit] = line->entrance;
        }
    }
    play->setupExitList = sExits;
    sExitsTaken = true;
}

/**
 * A TRANSITION: the scene's door between rooms at the line's place changed in the scene's RAM copy, before any is
 * spawned. Left out, its id is made negative, which Actor_SpawnTransitionActors takes as already spawned (and nothing
 * spawned it to give it back on its Destroy)
 */
static void ModPlace_ChangeTransition(const ModPlaceLine* line, PlayState* play) {
    TransitionActorEntry* entry = play->transitionActors.list;
    s32 i;

    for (i = 0; i < play->transitionActors.count; i++, entry++) {
        if ((entry->id < 0) || ((entry->id & 0x1FFF) != line->actorId) ||
            !ModPlace_SamePlace(&entry->pos, &line->pos)) {
            continue;
        }
        if ((line->room >= 0) && (entry->sides[0].room != line->room) && (entry->sides[1].room != line->room)) {
            continue;
        }
        if (line->flags & MODPLACE_LEAVE_OUT) {
            entry->id = -entry->id;
        } else {
            // Its own bits only: the high ones are its index, given when it's spawned (TRANSITION_ACTOR_PARAMS)
            entry->params = (entry->params & ~0x3FF) | (line->params & 0x3FF);
        }
    }
}

void ModPlace_OnSceneStart(PlayState* play) {
    const ModPlaceLine* line;
    s32 scene = Play_GetOriginalSceneId(play->sceneId);
    s32 exits = false;
    s32 i;

    // Landed by the respawn data (Link not spawned yet, respawnFlag still 4): the scene's way in made that spot, so a
    // void-out or a game over doesn't take him back to the scene he came from (bcopy: fewer bytes of the code segment's
    // than a structure's copy)
    if (sLanded && (gSaveContext.respawnFlag == 4)) {
        bcopy(&gSaveContext.respawn[RESPAWN_MODE_UNK_3], &gSaveContext.respawn[RESPAWN_MODE_DOWN], sizeof(RespawnData));
        gSaveContext.respawn[RESPAWN_MODE_DOWN].playerParams = PLAYER_PARAMS(0xFF, PLAYER_START_MODE_B);
        bcopy(&gSaveContext.respawn[RESPAWN_MODE_DOWN], &gSaveContext.respawn[RESPAWN_MODE_TOP], sizeof(RespawnData));
    }
    sLanded = false;
    sArrive = NULL;
    sNumLines = 0;
    sList = NULL;
    sNumUndo = 0;
    sExitsTaken = false;
    gModPlaceDrop.line = NULL;
    gModPlaceDrop.of = NULL;
    gModPlaceDrop.due = false;
    for (i = 0; (i < PLACE_TABLE_LINES) || (sMoreLines != NULL); i++) {
        line = ModPlace_Line(i);
        if (line->what == MODPLACE_NONE) {
            break;
        }
        if ((line->cond.flags & MODCOND_VARIANTS) ? (Play_GetOriginalSceneId(line->cond.sceneId) != scene)
                                                       : (line->cond.sceneId != play->sceneId)) {
            continue;
        }
        if (sNumLines >= SCENE_LINES_MAX) {
            break;
        }
        sLines[sNumLines++] = i;
        if ((line->what == MODPLACE_EXIT) || (line->what == MODPLACE_DOOR)) {
            exits = true;
        }
        if (line->what == MODPLACE_DROP) {
            gModPlaceDrop.line = line;
        }
        // Link isn't spawned yet: what he wears can't be asked (tools/check_places.py)
        if ((line->what == MODPLACE_TRANSITION) && ModBossCond_Check(&line->cond, play, -1)) {
            ModPlace_ChangeTransition(line, play);
        }
    }
    if (exits) {
        ModPlace_TakeExits(play);
    }
}

// Whether an entry of the list is changed by this pass already
static s32 ModPlace_Edited(s32 index) {
    s32 i;

    for (i = 0; i < sNumUndo; i++) {
        if ((sUndo[i].index == index) || (sUndo[i].index == -1 - index)) {
            return true;
        }
    }
    return false;
}

/**
 * A SKIP or a REPLACE: every entry of the room's list at the line's place, by the line's actor, changed in the room's
 * RAM copy (and kept to undo), for the game's loop to pass over or spawn as changed
 */
static void ModPlace_Edit(const ModPlaceLine* line, PlayState* play, s32 halfDay) {
    ActorEntry* entry = sList;
    ModPlaceUndo* undo;
    s32 bits;
    s32 i;

    for (i = 0; i < play->numSetupActors; i++, entry++) {
        if (((entry->id & 0x1FFF) != line->actorId) || !ModPlace_SamePlace(&entry->pos, &line->pos) ||
            ModPlace_Edited(i) || (sNumUndo >= UNDO_MAX)) {
            continue;
        }
        undo = &sUndo[sNumUndo++];
        undo->index = (line->what == MODPLACE_SKIP) ? -1 - i : i;
        undo->entry = *entry;
        if (line->what == MODPLACE_SKIP) {
            // Half-days that miss the coming one (never none, which means all): the game's loop passes it by
            bits = HALFDAYBIT_ALL & ~halfDay;
            entry->rot.x = (entry->rot.x & ~7) | ((bits >> 7) & 7);
            entry->rot.z = (entry->rot.z & ~0x7F) | (bits & 0x7F);
        } else {
            // Its rotation's format bits kept with the rotation
            entry->id = (entry->id & 0xE000) | line->newId;
            entry->params = line->params;
            entry->pos = line->newPos;
            // Into the scene's list if the room lacks it: the spawn needs only its slot (its Init waits for the load)
            ModObject_Request(play, line->objectId);
        }
    }
}

// The live actor `id` whose home is `pos` exactly, or NULL: a line's actor there already (kept through the rooms, or up
// since the room's last pass), a DROP's enemy
static Actor* ModPlace_At(PlayState* play, s16 id, const Vec3s* pos) {
    Actor* actor;
    s32 category;

    for (category = 0; category < ACTORCAT_MAX; category++) {
        for (actor = play->actorCtx.actorLists[category].first; actor != NULL; actor = actor->next) {
            if ((actor->id == id) && (actor->update != NULL) && (actor->home.pos.x == pos->x) &&
                (actor->home.pos.y == pos->y) && (actor->home.pos.z == pos->z)) {
                return actor;
            }
        }
    }
    return NULL;
}

s32 ModPlace_LineOf(PlayState* play, Actor* actor, Vec3s* pos) {
    const ModPlaceLine* line;
    s32 i;

    for (i = 0; i < sNumLines; i++) {
        line = ModPlace_Line(sLines[i]);
        if ((line->what == MODPLACE_ADD) && (line->actorId == actor->id) && (actor->home.pos.x == line->pos.x) &&
            (actor->home.pos.y == line->pos.y) && (actor->home.pos.z == line->pos.z)) {
            *pos = line->pos;
            return true;
        }
    }
    return false;
}

// A REPLACE line of this scene whose new actor `actor` is (at its new place), or NULL
static const ModPlaceLine* ModPlace_ReplaceOf(Actor* actor) {
    const ModPlaceLine* line;
    s32 i;

    for (i = 0; i < sNumLines; i++) {
        line = ModPlace_Line(sLines[i]);
        if ((line->what == MODPLACE_REPLACE) && (line->newId == actor->id) && (actor->home.pos.x == line->newPos.x) &&
            (actor->home.pos.y == line->newPos.y) && (actor->home.pos.z == line->newPos.z)) {
            return line;
        }
    }
    return NULL;
}

s16 ModPlace_StandsFor(Actor* actor, Vec3s* pos) {
    const ModPlaceLine* line = ModPlace_ReplaceOf(actor);

    if (line == NULL) {
        return 0;
    }
    if (pos != NULL) {
        *pos = line->pos;
    }
    return line->actorId;
}

Actor* ModPlace_Find(PlayState* play, s16 id) {
    const ModPlaceLine* line;
    Actor* actor = ModActor_Find(play, id, -1);
    s32 i;

    for (i = 0; (actor == NULL) && (i < sNumLines); i++) {
        line = ModPlace_Line(sLines[i]);
        if ((line->what == MODPLACE_REPLACE) && (line->actorId == id)) {
            actor = ModActor_Find(play, line->newId, -1);
            if ((actor != NULL) && (ModPlace_ReplaceOf(actor) != line)) {
                actor = NULL;
            }
        }
    }
    return actor;
}

s32 ModPlace_GiveBack(PlayState* play, Actor* actor) {
    const ModPlaceLine* line = ModPlace_ReplaceOf(actor);
    ActorEntry* entry;
    s32 i;

    if ((line == NULL) || (sList == NULL)) {
        return false;
    }
    for (i = 0; i < sNumUndo; i++) {
        entry = &sList[sUndo[i].index];
        if ((sUndo[i].index >= 0) && ((entry->id & 0x1FFF) == actor->id) &&
            ModPlace_SamePlace(&entry->pos, &line->newPos)) {
            // The room's own entry back in its list (the edit undone now, not at the next pass), and spawned as the
            // room has it: its actor, params, place and half-days
            *entry = sUndo[i].entry;
            sUndo[i] = sUndo[--sNumUndo];
            Actor_Kill(actor);
            Actor_SpawnEntry(&play->actorCtx, entry, play);
            return true;
        }
    }
    return false;
}

/**
 * An ADD or a DOOR spawned, as the game spawns its entries (its half-days on now, and not before), with the line's
 * half-days as its own: the next half-day's pass takes it away as it would one of the room's. Its object only needs a
 * slot: the actor's Init waits for it to load (Actor_UpdateActor). A DOOR is the game's framed door, its exit (plus
 * one) on both sides
 */
static void ModPlace_Add(const ModPlaceLine* line, PlayState* play) {
    s16 id = line->actorId;
    s16 rotX = DEG_TO_BINANG(line->rot.x);
    s16 rotZ = DEG_TO_BINANG(line->rot.z);
    s32 params = line->params;
    Actor* actor;
    ActorEntry entry;

    if (line->what == MODPLACE_DOOR) {
        id = ACTOR_EN_DOOR;
        params = ENDOOR_PARAMS_FRAMED(ENDOOR_FRAMED_FRAME);
        rotX = rotZ = line->exit + 1;
    } else if (ModObject_Request(play, line->objectId) <= OBJECT_SLOT_NONE) {
        return;
    }
    if (ModPlace_At(play, id, &line->pos) != NULL) {
        return;
    }
    actor = Actor_SpawnAsChildAndCutscene(&play->actorCtx, play, id, line->pos.x, line->pos.y, line->pos.z, rotX,
                                          DEG_TO_BINANG(line->rot.y), rotZ, params, CS_ID_NONE,
                                          ModPlace_HalfDays(line), NULL);
    if (actor == NULL) {
        return;
    }
    // Out of its room in the same frame: the move out of the enemies counts the last enemy of the room gone (it clears
    // it) only for an actor of the room (as ModActor_Spawn)
    if (line->flags & (MODPLACE_ALL_ROOMS | MODPLACE_NOT_ENEMY)) {
        actor->room = -1;
    }
    if (line->flags & MODPLACE_NOT_ENEMY) {
        Actor_ChangeCategory(play, &play->actorCtx, actor, ACTORCAT_MISC);
    }
    // An entry of the room's to every onEntrySpawned row (a person killed here this cycle comes back dead, one squashed
    // flat comes back flat): its id, place and params the line's (its rotation 0: the line's is degrees, not an entry's
    // packed angle and half-days)
    entry.id = id;
    entry.pos = line->pos;
    entry.rot.x = entry.rot.y = entry.rot.z = 0;
    entry.params = params;
    ModHooks_EntrySpawned(play, &entry, actor);
}

void ModPlace_OnRoomActors(PlayState* play, s32 prevHalfDay, s32 halfDay) {
    const ModPlaceLine* line;
    ActorEntry* entry;
    s16 skipped[UNDO_MAX];
    s32 numSkipped = 0;
    s32 bits;
    s32 i;

    if (sNumLines == 0) {
        return;
    }
    if (prevHalfDay == 0) {
        // A room loaded: its list is fresh from its file, the last load's edits gone with the last load's data
        sNumUndo = 0;
        sList = (play->numSetupActors > 0) ? play->setupActorList : NULL;
    } else if (sList != play->setupActorList) {
        // A dawn in a room with no list of its own: the game's pass is over the room before's, left alone
        sNumUndo = 0;
        sList = NULL;
    }
    // The last pass's edits put back before the lines are asked again
    for (i = 0; i < sNumUndo; i++) {
        if (sUndo[i].index < 0) {
            skipped[numSkipped++] = -1 - sUndo[i].index;
        }
        sList[(sUndo[i].index < 0) ? (-1 - sUndo[i].index) : sUndo[i].index] = sUndo[i].entry;
    }
    sNumUndo = 0;
    for (i = 0; i < sNumLines; i++) {
        line = ModPlace_Line(sLines[i]);
        if ((line->room >= 0) && (line->room != play->roomCtx.curRoom.num)) {
            continue;
        }
        if ((line->what == MODPLACE_ADD) || (line->what == MODPLACE_DOOR)) {
            bits = ModPlace_HalfDays(line);
            if (!(bits & prevHalfDay) && (bits & halfDay) && ModBossCond_Check(&line->cond, play, -1)) {
                ModPlace_Add(line, play);
            }
        } else if (((line->what == MODPLACE_SKIP) || (line->what == MODPLACE_REPLACE)) && (sList != NULL) &&
                   ModBossCond_Check(&line->cond, play, -1)) {
            ModPlace_Edit(line, play, halfDay);
        }
    }
    // A SKIP that stopped holding: its entry is back, and the game's loop spawns it if it comes on now; if it was on
    // before, the loop takes it as up already, so it's spawned here
    for (i = 0; i < numSkipped; i++) {
        if (!ModPlace_Edited(skipped[i])) {
            entry = &sList[skipped[i]];
            bits = ((entry->rot.x & 7) << 7) | (entry->rot.z & 0x7F);
            if (bits == 0) {
                bits = HALFDAYBIT_ALL;
            }
            if ((bits & prevHalfDay) && (bits & halfDay)) {
                Actor_SpawnEntry(&play->actorCtx, entry, play);
            }
        }
    }
}

/**
 * The scene's DROP line, every frame: its enemy (at the line's place) watched once it's beaten while the condition
 * holds, where it was last kept while it falls (an enemy beaten has health 0 until its own death kills it; one that
 * flies off unbeaten drops nothing), and once it's gone what it drops spawned there, as soon as the actors' heap has
 * room for it with the margin kept (asked again each frame, while the condition holds: a drop's Init that kills itself,
 * the item owned, ends the wait). In stopped time its enemy is frozen, and a drop spawned then is frozen at once
 * (ModActor_Spawn)
 */
static void ModPlace_Drop(PlayState* play) {
    ModPlaceDrop* drop = &gModPlaceDrop;
    Actor* actor;

    if (drop->line == NULL) {
        return;
    }
    if (drop->due) {
        if (!ModBossCond_Check(&drop->line->cond, play, -1) ||
            (ModBoss_RoomForActor(play, drop->line->newId, sizeof(EnModPickup), 0) &&
             (ModActor_Spawn(play, NULL, drop->line->newId, &drop->at, 0, drop->line->params, 0) != NULL))) {
            drop->due = false;
        }
        return;
    }
    if (drop->of != NULL) {
        if (ModActor_Alive(play, drop->of, drop->line->actorId)) {
            Math_Vec3f_Copy(&drop->at, &drop->of->world.pos);
        } else {
            drop->of = NULL;
            drop->due = true;
        }
        return;
    }
    if (!ModBossCond_Check(&drop->line->cond, play, -1)) {
        return;
    }
    // Its Init run (one waiting for its object has no health yet)
    actor = ModPlace_At(play, drop->line->actorId, &drop->line->pos);
    if ((actor != NULL) && (actor->init == NULL) && (actor->colChkInfo.health == 0)) {
        drop->of = actor;
        Math_Vec3f_Copy(&drop->at, &actor->world.pos);
    }
}

void ModPlace_FrameInput(PlayState* play, Player* player, void* input) {
    const ModPlaceLine* line;
    s32 i;

    ModPlace_Drop(play);
    if (!sExitsTaken) {
        return;
    }
    // Taken again if anything gave the scene its own list back
    if (play->setupExitList != sExits) {
        ModPlace_TakeExits(play);
    }
    sArrive = NULL;
    for (i = 0; i < sNumLines; i++) {
        line = ModPlace_Line(sLines[i]);
        if (line->what == MODPLACE_EXIT) {
            if (ModBossCond_Check(&line->cond, play, -1)) {
                sExits[line->exit] = line->entrance;
                if (line->flags & MODPLACE_ARRIVE) {
                    sArrive = line;
                }
            } else {
                sExits[line->exit] = (sSceneExits != NULL) ? sSceneExits[line->exit] : 0;
            }
        }
    }
}

/**
 * A WAY_BACK door's: Link's way back marked as a grotto's is (the scene, the room, a spot in front of the door on his
 * side facing out, walking out, the room's temporary flags), for an exit 0xFFFF of the scene it leads to. A WAY_BACK
 * exit's (a threshold's): its own spot beside the threshold, facing its way
 */
static void ModPlace_MarkWayBack(const ModPlaceLine* line, PlayState* play, Player* player) {
    Vec3f pos;
    s16 yaw = DEG_TO_BINANG(line->rot.y);

    pos.x = line->pos.x;
    pos.y = line->pos.y;
    pos.z = line->pos.z;
    if (line->what == MODPLACE_DOOR) {
        if ((Math_SinS(yaw) * (player->actor.world.pos.x - pos.x) +
             Math_CosS(yaw) * (player->actor.world.pos.z - pos.z)) < 0.0f) {
            yaw += 0x8000;
        }
        pos.x += Math_SinS(yaw) * WAY_BACK_OUT;
        pos.z += Math_CosS(yaw) * WAY_BACK_OUT;
    }
    Play_SetRespawnData(play, RESPAWN_MODE_UNK_3, gSaveContext.save.entrance, play->roomCtx.curRoom.num,
                        PLAYER_PARAMS(0xFF, PLAYER_START_MODE_E), &pos, yaw);
    sWayBackPos = pos;
    sWayBack = true;
}

void ModPlace_MarkWayOut(u16 entrance, s32 room, const Vec3s* pos, s16 facing) {
    RespawnData* out = &gSaveContext.respawn[RESPAWN_MODE_UNK_3];

    bzero(out, sizeof(RespawnData)); // (No room's temporary flags: he has been in none)
    out->entrance = entrance;
    out->roomIndex = (room < 0) ? 0 : room;
    out->yaw = DEG_TO_BINANG(facing);
    out->pos.x = pos->x + (Math_SinS(out->yaw) * WAY_BACK_OUT);
    out->pos.y = pos->y;
    out->pos.z = pos->z + (Math_CosS(out->yaw) * WAY_BACK_OUT);
    out->playerParams = PLAYER_PARAMS(0xFF, PLAYER_START_MODE_E);
    sWayBackPos = out->pos;
    sWayBack = true;
}

void ModPlace_MarkReturn(PlayState* play) {
    Player* player = GET_PLAYER(play);

    Play_SetRespawnData(play, RESPAWN_MODE_UNK_3, gSaveContext.save.entrance, play->roomCtx.curRoom.num,
                        PLAYER_PARAMS(0xFF, PLAYER_START_MODE_B), &player->actor.world.pos,
                        player->actor.shape.rot.y);
    sWayBack = false;
}

s32 ModPlace_GoReturn(PlayState* play, u8 transIn, u8 transOut, s16 musicFade) {
    if (!ModScene_Go(play, gSaveContext.respawn[RESPAWN_MODE_UNK_3].entrance, transIn, transOut, musicFade)) {
        return false;
    }
    gSaveContext.respawnFlag = 4;
    sLanded = true;
    return true;
}

/**
 * A GROTTO line's: Link's fall into a grotto hole of the room (Door_Ana, under him) began its scene change this frame
 * (Player_Action_77, after the hole set the next entrance: the game's grottos by its own table or, the scene-exit kind,
 * the scene's exit list), and it leads into the game's grottos: sent to the line's entrance instead, the fall's fade
 * and music kept (ModScene_RedirectStart). His way back is the game's mark at the hole (the grotto kinds' respawn data:
 * where he stood, the hole's height and facing), and the scene-exit kind, which marks none, gets one marked the same
 * way, so the way back's exit (0xFFFF) springs him out of the hole again. The first line that holds sends it
 */
static void ModPlace_Grotto(PlayState* play, Player* player) {
    const ModPlaceLine* line;
    Actor* hole;
    s32 i;

    if (Entrance_GetSceneIdAbsolute(play->nextEntrance) != SCENE_KAKUSIANA) {
        return;
    }
    for (hole = play->actorCtx.actorLists[ACTORCAT_ITEMACTION].first; hole != NULL; hole = hole->next) {
        if ((hole->id == ACTOR_DOOR_ANA) && (Actor_WorldDistXZToActor(hole, &player->actor) < GROTTO_NEAR)) {
            break;
        }
    }
    if (hole == NULL) {
        return;
    }
    for (i = 0; i < sNumLines; i++) {
        line = ModPlace_Line(sLines[i]);
        if ((line->what == MODPLACE_GROTTO) && ((line->room < 0) || (line->room == hole->room)) &&
            ModBossCond_Check(&line->cond, play, -1)) {
            ModScene_RedirectStart(play, line->entrance);
            if ((hole->params & GROTTO_KIND) == GROTTO_KIND_EXIT) {
                Play_SetRespawnData(play, RESPAWN_MODE_UNK_3, gSaveContext.save.entrance, play->roomCtx.curRoom.num,
                                    PLAYER_PARAMS(0xFF, PLAYER_START_MODE_GROTTO), &player->actor.world.pos,
                                    hole->home.rot.y);
                gSaveContext.respawn[RESPAWN_MODE_UNK_3].pos.y = hole->world.pos.y;
            }
            // A grotto's way back, not a door's: the game's own white fade out of it
            sWayBack = false;
            return;
        }
    }
}

void ModPlace_Post(PlayState* play, Player* player) {
    const ModPlaceLine* line;
    RespawnData* at = &gSaveContext.respawn[RESPAWN_MODE_UNK_3];
    f32 dx;
    f32 dz;
    s32 i;

    if (play->transitionTrigger != TRANS_TRIGGER_START) {
        return;
    }
    ModPlace_Grotto(play, player);
    // Back out by the way back (Player took an exit 0xFFFF this frame): the grotto's white fade made black. A grotto
    // gone into since has marked a way back of its own
    if (sWayBack && (gSaveContext.respawnFlag == 4) &&
        (gSaveContext.respawn[RESPAWN_MODE_UNK_3].pos.x == sWayBackPos.x) &&
        (gSaveContext.respawn[RESPAWN_MODE_UNK_3].pos.y == sWayBackPos.y) &&
        (gSaveContext.respawn[RESPAWN_MODE_UNK_3].pos.z == sWayBackPos.z)) {
        play->transitionType = TRANS_TYPE_FADE_BLACK;
        gSaveContext.nextTransitionType = TRANS_TYPE_FADE_BLACK;
        sWayBack = false;
        sLanded = true;
    }
    // An exit that lands Link at a spot of its own (MODPLACE_ARRIVE, holding this frame: frameInput's sArrive): sent
    // there by the respawn data, as the way back is (RESPAWN_MODE_UNK_3, written as Play_SetRespawnData would, standing
    // there: PLAYER_START_MODE_B, as a void-out's respawn, since D would walk him 180 units on; none of this scene's
    // temporary flags, which Player_Init copies in)
    line = sArrive;
    if ((line != NULL) && (play->nextEntrance == line->entrance) &&
        ((gSaveContext.respawnFlag == 0) || (gSaveContext.respawnFlag == -2))) {
        at->pos.x = line->pos.x;
        at->pos.y = line->pos.y;
        at->pos.z = line->pos.z;
        at->yaw = (line->rot.y * 0x10000) / 360;
        at->playerParams = PLAYER_PARAMS(0xFF, PLAYER_START_MODE_B);
        at->entrance = line->entrance;
        at->roomIndex = line->params;
        at->tempSwitchFlags = at->unk_18 = at->tempCollectFlags = 0;
        gSaveContext.respawnFlag = 4;
        sWayBack = false;
        sLanded = true;
    }
    // Through a way back's door or threshold (Player took its exit this frame, at the door, or on the threshold beside
    // the exit line's spot)
    for (i = 0; i < sNumLines; i++) {
        line = ModPlace_Line(sLines[i]);
        if (((line->what != MODPLACE_DOOR) && (line->what != MODPLACE_EXIT)) || !(line->flags & MODPLACE_WAY_BACK) ||
            (play->nextEntrance != line->entrance)) {
            continue;
        }
        dx = player->actor.world.pos.x - line->pos.x;
        dz = player->actor.world.pos.z - line->pos.z;
        if (SQ(dx) + SQ(dz) < SQ(WAY_BACK_NEAR)) {
            ModPlace_MarkWayBack(line, play, player);
        }
    }
}
