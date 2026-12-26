/*
 * File: z_mod_maker_keys.c
 * Description: Mod: the Zelda maker's small keys (see mod_maker_keys.h): the game's own small keys, locked doors and
 * boss key in a maker scene, counted on a dungeon index the game never counts keys on, and the key counter shown there.
 *
 * Part of the code segment because it has to run before a maker scene's actors are spawned (the dungeon index its
 * doors and chests count on) and with the HUD in every maker scene. It holds one visit's state: which index, and
 * whether the scene has a door locked by a key.
 */

#include "global.h"
#include "mod_maker.h"
#include "mod_maker_keys.h"
#include "mod_hud.h"
#include "overlays/actors/ovl_Door_Shutter/z_door_shutter.h"
#include "overlays/actors/ovl_En_Door/z_en_door.h"

// The maker's scenes' indices are past the temples' and the inverted one's, and the Song of Time zeroes every one of
// them with the game's own (named typedefs, as z_mod_maker.c's)
typedef char sModMakerKeysFirst[(MOD_MAKER_KEYS_FIRST == DUNGEON_SCENE_INDEX_STONE_TOWER_TEMPLE_INVERTED) ? 1 : -1];
typedef char sModMakerKeysReset[(MOD_MAKER_KEYS_FIRST + MOD_MAKER_SCENES <= MOD_MAKER_KEYS_RESET) ? 1 : -1];

ModMakerKeysState gModMakerKeys = { -1, false, -1, 0, 0 };

static const s16 sScenes[MOD_MAKER_SCENES] = {
    SCENE_MOD_MAKER_0,
    SCENE_MOD_MAKER_1,
    SCENE_MOD_MAKER_2,
    SCENE_MOD_MAKER_3,
};

/**
 * Whether a door of the scene's list (a transition actor) is locked by a key: a shutter of the key-locked kind or the
 * boss door, a knob door of the locked kind (their params as their actors read them: the kind in bits 7 to 9)
 */
static s32 ModMakerKeys_Locked(TransitionActorEntry* entry) {
    s32 id = ABS_ALT(entry->id);
    s32 kind = (entry->params >> 7) & 7;

    if (id == ACTOR_DOOR_SHUTTER) {
        return (kind == DOORSHUTTER_TYPE_4) || (kind == DOORSHUTTER_TYPE_BOSS_DOOR);
    }
    if (id == ACTOR_EN_DOOR) {
        return kind == ENDOOR_TYPE_LOCKED;
    }
    return false;
}

void ModMakerKeys_OnSceneStart(PlayState* play) {
    s32 i;

    gModMakerKeys.index = -1;
    gModMakerKeys.locks = false;
    gModMakerKeys.shown = -1;
    for (i = 0; i < MOD_MAKER_SCENES; i++) {
        if (play->sceneId == sScenes[i]) {
            break;
        }
    }
    if (i == MOD_MAKER_SCENES) {
        return;
    }
    // Its keys count here from now on: the game's chests, pickups and doors read mapIndex as they're used
    gModMakerKeys.index = MOD_MAKER_KEYS_FIRST + i;
    gSaveContext.mapIndex = gModMakerKeys.index;
    // Its doors are in the scene's list before any actor is spawned (Play_SpawnScene, then Actor_InitContext)
    for (i = 0; i < play->transitionActors.count; i++) {
        if (ModMakerKeys_Locked(&play->transitionActors.list[i])) {
            gModMakerKeys.locks = true;
            break;
        }
    }
}

/**
 * The key counter: in a maker scene with a lock, once a key has been had there, where and as the game draws its own
 * (the interface's alpha for it, magicAlpha)
 */
void ModMakerKeys_DrawHud(PlayState* play) {
    s32 count;
    u8 alpha;

    if ((gModMakerKeys.index < 0) || !gModMakerKeys.locks) {
        return;
    }
    count = DUNGEON_KEY_COUNT(gModMakerKeys.index);
    if (count < 0) {
        return;
    }
    alpha = play->interfaceCtx.magicAlpha;
    ModHud_Icon(play, MODHUD_ICON_SMALL_KEY, MOD_MAKER_KEYS_ICON_X, MOD_MAKER_KEYS_ICON_Y, alpha);
    ModHud_Number(play, count, 1, MOD_MAKER_KEYS_COUNT_X, MOD_MAKER_KEYS_COUNT_Y, 255, 255, 255, alpha);
    gModMakerKeys.shown = count;
    gModMakerKeys.frame = play->state.frames;
}
