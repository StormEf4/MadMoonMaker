/*
 * File: z_boss_maker_game.c
 * Overlay: ovl_Boss_Maker_Game
 * Description: Mod - the Zelda maker's keeper of one of the game's own fights: a boss of the game's, fought as the game
 * has it in a room of a project's scene (z_boss_maker_game.h; maker/README.md, "The boss")
 *
 * Started by tools/kit.py new-actor (--kind room_boss, --plain) from tools/templates/boss_room.c.in, its code the
 * runtime's own. The fight is the game's: its boss's own actor, untouched, with the cutscenes the game's room has for it
 * (the keeper's own cutscene entry, handed on), what it fights with (its helpers) and its room's lights (read from the
 * game's scene's own file, so a project holds none of them). What the game's boss room did round it is the keeper's: the
 * room sealed behind Link (docs/boss-kit.md, "A fight in a room"), the clock held and the continue point (every boss
 * fight's), what only a lair lets Link do (the Giant's Mask, the Fierce Deity's: ModMaker_PlayAs), how its fight ends
 * (z_boss_maker_game.h's three ways), and what's won, the project's: its flag, a heart container, a blue warp.
 *
 * A bad project never crashes the game: no record, and it isn't there; a boss that can't come (its object isn't in the
 * room, no memory left) leaves its room open, as if it were beaten.
 */

#include "z_boss_maker_game.h"
#include "zelda_arena.h"
#include "mod_boss.h"
#include "mod_actor.h"
#include "mod_scene.h"
#include "mod_maker_ocarina.h"
#include "overlays/actors/ovl_Door_Warp1/z_door_warp1.h"
// The room kit (CLAUDE.md, "Code and memory"): its room, seal, clear and rewards
#include "kit/mod_boss_room.inc.c"
#include "kit/mod_boss_claim.inc.c"
#include "kit/mod_boss_save.inc.c"

// Both culling flags, always (its room is kept from here wherever Link looks: z_actor.c:2734-2741)
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((BossMakerGame*)thisx)

void BossMakerGame_Init(Actor* thisx, PlayState* play);
void BossMakerGame_Destroy(Actor* thisx, PlayState* play);
void BossMakerGame_Update(Actor* thisx, PlayState* play);
void BossMakerGame_Draw(Actor* thisx, PlayState* play);

void BossMakerGame_Wait(BossMakerGame* this, PlayState* play);
void BossMakerGame_There(BossMakerGame* this, PlayState* play);
void BossMakerGame_Fight(BossMakerGame* this, PlayState* play);
void BossMakerGame_Won(BossMakerGame* this, PlayState* play);
void BossMakerGame_Reward(BossMakerGame* this, PlayState* play);

// ACTORCAT_BOSS: the game refuses an ENEMY in a room cleared this cycle. Spawned before its boss, so updated after it
// (a list's newest is its first): what the boss does in a frame, the keeper sees in the same one. Its object is
// GAMEPLAY_KEEP, always loaded (230e826)
ActorProfile Boss_Maker_Game_Profile = {
    /**/ ACTOR_BOSS_MAKER_GAME,
    /**/ ACTORCAT_BOSS,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(BossMakerGame),
    /**/ BossMakerGame_Init,
    /**/ BossMakerGame_Destroy,
    /**/ BossMakerGame_Update,
    /**/ BossMakerGame_Draw,
};

// Every boss fight holds the clock and continues at its start after a game over, and none locks the songs (the user's
// decision: f0eac26, f8d5c83)
#define BOSS_MAKER_GAME_FIGHT_FLAGS (MODBOSSFIGHT_HOLD_CLOCK | MODBOSSFIGHT_CONTINUE_HERE)
#define BOSS_MAKER_GAME_GIVE_UP 100 // Frames its boss is tried for before its room is left open without it
#define BOSS_MAKER_GAME_LATE 120    // Frames after its last cutscene a reward the fight hasn't put out is put out anyway
#define BOSS_MAKER_GAME_SILENCE 20  // Frames of silence after its win fanfare the room's own music comes back after
#define BOSS_MAKER_GAME_ABOVE 60.0f // How far over the floor its fight may put a reward out: it's put down on it
#define BOSS_MAKER_GAME_COMMANDS 32 // A scene file's header's commands, at most

// The records' sizes, as makerkit writes them (maker/makerkit/parts/boss.py)
typedef char sBossMakerGameRecSize[(sizeof(ModMakerGameFightRec) == 0x30) ? 1 : -1];
typedef char sBossMakerGameHelperSize[(sizeof(ModMakerHelperRec) == 0x12) ? 1 : -1];
typedef char sBossMakerGameLightSize[(sizeof(EnvLightSettings) == 0x16) ? 1 : -1];

static u8 sFlamePrim[3] = { 255, 220, 160 };
static u8 sFlameEnv[3] = { 200, 40, 0 };

// ---------------------------------------------------------------------------------------------------------------------
// Its room's lights

/**
 * The lights of the game's scene it's fought in, from the scene's own file in the ROM (Ocarina of Time's: from the
 * project's file of what's that game's), into `lights`: how many (0: none of the game's, or no memory to read it for
 * the moment)
 */
static s32 BossMakerGame_ReadLights(BossMakerGame* this) {
    RomFile* file;
    SceneCmd* cmd;
    u8* data;
    u32 size;
    u32 off;
    s32 count = 0;
    s32 i;

    if ((this->rec.ocarinaLights != 0) && (gModMakerOcarina.data != 0)) {
        off = gModMakerOcarina.data + sizeof(ModMakerOcarinaData) +
              (this->rec.ocarinaLights - 1) * sizeof(ModMakerOcarinaLights);
        DmaMgr_RequestSync(&count, off, sizeof(count));
        count = CLAMP(count, 0, MIN(MOD_MAKER_OCARINA_LIGHTS, BOSS_MAKER_GAME_LIGHTS));
        if (count != 0) {
            DmaMgr_RequestSync(this->lights, off + sizeof(count), count * sizeof(EnvLightSettings));
        }
        return count;
    }
    if ((this->rec.scene <= 0) || (this->rec.scene >= SCENE_MAX)) {
        return 0;
    }
    file = &gSceneTable[this->rec.scene].segment;
    size = file->vromEnd - file->vromStart;
    data = (size != 0) ? ZeldaArena_Malloc(size) : NULL;
    if (data == NULL) {
        return 0;
    }
    DmaMgr_RequestSync(data, file->vromStart, size);
    cmd = (SceneCmd*)data;
    for (i = 0; (i < BOSS_MAKER_GAME_COMMANDS) && (cmd->base.code != SCENE_CMD_ID_END); i++, cmd++) {
        if (cmd->base.code == SCENE_CMD_ID_ENV_LIGHT_SETTINGS) {
            off = SEGMENT_OFFSET(cmd->lightSettingList.segment);
            count = CLAMP_MAX(cmd->lightSettingList.num, BOSS_MAKER_GAME_LIGHTS);
            if ((off > size) || (count * sizeof(EnvLightSettings) > size - off)) {
                count = 0;
            } else {
                bcopy(data + off, this->lights, count * sizeof(EnvLightSettings));
            }
            break;
        }
    }
    ZeldaArena_Free(data);
    return count;
}

/**
 * Its scene's lights in place of the room's, so what its fight does with them (dimmer as Gomess calls the dark, white
 * as Twinmold's sands blow) is what it does in the game. The room's own is kept after them: the room goes from it to
 * the fight's as a room's lights change, and it's the project's wherever its record says so (`roomLights`: a small
 * boss's own room had only its dungeon's)
 */
static void BossMakerGame_LightsIn(BossMakerGame* this, PlayState* play) {
    EnvironmentContext* env = &play->envCtx;
    EnvLightSettings* own;
    s32 i;

    this->lightCount = BossMakerGame_ReadLights(this);
    if ((this->lightCount == 0) || (env->lightSettingsList == NULL) || (env->numLightSettings == 0)) {
        return;
    }
    own = &this->lights[this->lightCount];
    *own = env->lightSettingsList[(env->lightSetting < env->numLightSettings) ? env->lightSetting : 0];
    if ((env->lightMode == LIGHT_MODE_TIME) && (env->lightSettings.zFar != 0)) {
        // By day and night it's what the hour makes it
        bcopy(&env->lightSettings, own, 0x12);
        own->blendRateAndFogNear = (1 << 10) | (env->lightSettings.fogNear & 0x3FF);
        own->zFar = env->lightSettings.zFar;
    }
    for (i = 0; i < this->lightCount; i++) {
        if (this->rec.roomLights & (1 << i)) {
            this->lights[i] = *own;
        }
    }
    this->sceneLights = env->lightSettingsList;
    this->sceneLightCount = env->numLightSettings;
    this->sceneLightMode = env->lightMode;
    this->sceneLight = env->lightSetting;
    env->lightSettingsList = this->lights;
    env->numLightSettings = this->lightCount + 1;
    env->lightMode = LIGHT_MODE_SETTINGS;
    env->prevLightSetting = this->lightCount;
    env->lightSetting = 0;
    env->lightBlend = 0.0f;
    this->lightsIn = true;
}

// Its fight over: from its lights to the room's own (the last of the list), as a room's lights change
static void BossMakerGame_LightsBack(BossMakerGame* this, PlayState* play) {
    EnvironmentContext* env = &play->envCtx;

    if (this->lightsIn && (env->lightSettingsList == this->lights)) {
        env->prevLightSetting = env->lightSetting;
        env->lightSetting = this->lightCount;
        env->lightBlend = 0.0f;
        env->lightSettingOverride = LIGHT_SETTING_OVERRIDE_NONE;
        env->lightBlendOverride = LIGHT_BLEND_OVERRIDE_NONE;
    }
}

// The scene's own list again (its memory goes with it)
static void BossMakerGame_LightsOut(BossMakerGame* this, PlayState* play) {
    EnvironmentContext* env = &play->envCtx;

    if (!this->lightsIn) {
        return;
    }
    this->lightsIn = false;
    if (env->lightSettingsList == this->lights) {
        env->lightSettingsList = this->sceneLights;
        env->numLightSettings = this->sceneLightCount;
        env->lightMode = this->sceneLightMode;
        env->lightSetting = env->prevLightSetting = this->sceneLight;
        env->lightBlend = 1.0f;
        env->lightSettingOverride = LIGHT_SETTING_OVERRIDE_NONE;
        env->lightBlendOverride = LIGHT_BLEND_OVERRIDE_NONE;
    }
}

// ---------------------------------------------------------------------------------------------------------------------

// What it fights with, or what's there once it's beaten (`when`): actors of the game's, in its room
static void BossMakerGame_Helpers(BossMakerGame* this, PlayState* play, s32 when) {
    ModMakerHelperRec helper;
    Actor* actor;
    Vec3f pos;
    s32 i;

    for (i = 0; i < this->rec.helperCount; i++) {
        if (ModMaker_Record(MOD_MAKER_TABLE_HELPERS, this->rec.firstHelper + i, &helper, sizeof(ModMakerHelperRec)) &&
            (helper.when & when) && (helper.actorId > 0) && (helper.actorId < ACTOR_ID_MAX)) {
            Math_Vec3s_ToVec3f(&pos, &helper.pos);
            actor = Actor_Spawn(&play->actorCtx, play, helper.actorId, pos.x, pos.y, pos.z, helper.rot.x, helper.rot.y,
                                helper.rot.z, helper.params);
            if (actor != NULL) {
                actor->room = this->actor.room;
            }
        }
    }
}

void BossMakerGame_Init(Actor* thisx, PlayState* play) {
    BossMakerGame* this = THIS;
    ModMakerGameFightRec* rec = &this->rec;
    s32 beaten;

    // No project, or no such record: it isn't there. Killed before anything's begun, so its Destroy has nothing to end
    if (!ModMaker_Record(MOD_MAKER_TABLE_FIGHTS, this->actor.params, rec, sizeof(ModMakerGameFightRec)) ||
        (rec->actorId <= 0) || (rec->actorId >= ACTOR_ID_MAX)) {
        Actor_Kill(&this->actor);
        return;
    }
    if (((rec->warpTo >> 9) & 0x7F) >= ENTR_SCENE_MAX) {
        rec->warpTo = 0;
    }
    rec->helperCount = CLAMP_MAX(rec->helperCount, BOSS_MAKER_GAME_HELPERS);
    Math_Vec3s_ToVec3f(&this->heartPos, &rec->heartPos);
    Math_Vec3s_ToVec3f(&this->warpPos, &rec->warpPos);
    ModBossRoom_Init(&this->room, play, this->actor.room);
    // The door's camera handed over to its cutscenes as soon as Link is in (Big Slime's way)
    this->room.cutDoorCamera = true;
    this->begins = play->gameplayFrames == 0;
    beaten = ModMaker_FlagGet(play, &rec->beaten);
    // What its lair lets Link do, beaten or not, as in the game (but the Giant's Mask, its fight's own)
    if (!beaten || !(rec->flags & BOSS_MAKER_GAME_GIANT)) {
        ModMaker_PlayAs(rec->scene);
    }
    if (beaten) {
        BossMakerGame_Helpers(this, play, BOSS_MAKER_GAME_HELPER_BEATEN);
        if ((rec->flags & BOSS_MAKER_GAME_POOL) && (play->colCtx.colHeader->numWaterBoxes != 0)) {
            play->colCtx.colHeader->waterBoxes[0].minPos.y = BGCHECK_Y_MIN;
        }
        this->actionFunc = BossMakerGame_Reward;
        this->state = BOSS_MAKER_GAME_STATE_REWARD;
        return;
    }
    ModMaker_IntroOf(play, this->actor.params, rec->intro);
    BossMakerGame_LightsIn(this, play);
    this->actionFunc = BossMakerGame_Wait;
    this->state = BOSS_MAKER_GAME_STATE_WAIT;
}

void BossMakerGame_Destroy(Actor* thisx, PlayState* play) {
    BossMakerGame* this = THIS;

    // Killed at its Init: nothing was begun
    if (this->actionFunc == NULL) {
        return;
    }
    BossMakerGame_LightsOut(this, play);
    ModMaker_PlayAs(0);
    if (this->savedMagic != 0) {
        gSaveContext.save.saveInfo.playerData.magic = this->savedMagic;
    }
    ModBossFight_End(&this->fight, play, &this->actor, false);
    // Its seal: the doors let go, the exits and the room's clear given back (only what it changed)
    ModBossRoom_Destroy(&this->room, play);
}

// ---------------------------------------------------------------------------------------------------------------------
// The boss brought in

// Whether everything its room loads is in: its boss, its helpers and what they bring in themselves
static s32 BossMakerGame_ObjectsIn(PlayState* play) {
    s32 i;

    for (i = 0; i < play->objectCtx.numEntries; i++) {
        if (!Object_IsLoaded(&play->objectCtx, i)) {
            return false;
        }
    }
    return true;
}

/**
 * Its boss and, before it, what it fights with: actors of the game's in its room, the boss with the keeper's own
 * cutscene entry (the game's rooms give their bosses theirs). Whether the boss came
 */
static s32 BossMakerGame_BringIn(BossMakerGame* this, PlayState* play) {
    ModMakerGameFightRec* rec = &this->rec;
    Actor* actor;

    // The game refuses an enemy in a room cleared this cycle, and this one isn't, whatever else was beaten in it
    if ((this->actor.room >= 0) && (this->actor.room < 32)) {
        Flags_UnsetClear(play, this->actor.room);
        Flags_UnsetClearTemp(play, this->actor.room);
    }
    if (this->timer == 1) {
        BossMakerGame_Helpers(this, play, BOSS_MAKER_GAME_HELPER_FIGHT);
    }
    actor = Actor_SpawnAsChildAndCutscene(&play->actorCtx, play, rec->actorId, this->actor.home.pos.x,
                                          this->actor.home.pos.y, this->actor.home.pos.z, this->actor.home.rot.x,
                                          this->actor.home.rot.y, rec->rotZ, rec->params,
                                          this->actor.csId, HALFDAYBIT_ALL, NULL);
    if (actor == NULL) {
        return false;
    }
    actor->room = this->actor.room;
    return true;
}

/**
 * Its fight begun, in the kit's eyes, as Link's well inside: the room sealed behind him, the clock held, and where he
 * stands the continue point. False when it can't be now (asked again as he's next seen well inside)
 */
static s32 BossMakerGame_Begin(BossMakerGame* this, PlayState* play) {
    Player* player = GET_PLAYER(play);
    f32 floorY;

    this->room.wasInside = false;
    // A room with more doorways than the kit keeps can't be sealed, and its fight goes on unsealed
    if (!ModBossRoom_Seal(&this->room, play, MODBOSS_SEAL_ALL) && !this->room.overflow) {
        return false;
    }
    this->fight.continuePos = player->actor.world.pos;
    floorY = ModBoss_GroundBelow(play, &player->actor.world.pos, 100.0f);
    if (floorY > BGCHECK_Y_MIN) {
        this->fight.continuePos.y = floorY;
    }
    this->fight.continueYaw = Math_Vec3f_Yaw(&player->actor.world.pos, &this->actor.home.pos);
    this->fight.rules.refuse = this->rec.refuse;
    if (!ModBossFight_Begin(&this->fight, play, &this->actor, BOSS_MAKER_GAME_FIGHT_FLAGS)) {
        ModBossRoom_Unseal(&this->room, play);
        return false;
    }
    this->room.wasInside = true;
    ModBoss_SetRespawn(play, &this->fight.continuePos, this->fight.continueYaw);
    ModBossSave_Set(ACTOR_BOSS_MAKER_GAME, MODBOSS_KEEP_CYCLE, MODBOSS_SAVE_MET);
    return true;
}

static void BossMakerGame_SetWon(BossMakerGame* this, PlayState* play);
static void BossMakerGame_Finish(BossMakerGame* this, PlayState* play);

/**
 * Its boss brought in once what its room loads is in: with the room when it waits for Link by itself, as he's well
 * inside when its cutscene begins at once (and the doors shut behind him first), or at once where the scene begins here
 */
void BossMakerGame_Wait(BossMakerGame* this, PlayState* play) {
    // (an object of Ocarina of Time's never is without that ROM: its boss can't come either, and it's given up on below)
    if (!BossMakerGame_ObjectsIn(play) && (++this->timer < BOSS_MAKER_GAME_GIVE_UP)) {
        return;
    }
    if (!(this->rec.flags & BOSS_MAKER_GAME_THERE) && !this->begins && !ModBoss_IsFightBoss(&this->actor) &&
        (!this->room.entered || !BossMakerGame_Begin(this, play))) {
        return;
    }
    this->timer++;
    if (BossMakerGame_BringIn(this, play)) {
        this->actionFunc = BossMakerGame_There;
        this->state = BOSS_MAKER_GAME_STATE_THERE;
    } else if (this->timer >= BOSS_MAKER_GAME_GIVE_UP) {
        // It can't come: nobody's shut in with nothing to beat
        BossMakerGame_SetWon(this, play);
        BossMakerGame_Finish(this, play);
    }
}

// Its boss waiting in its room, or in its first cutscene, until Link's well inside with his hands free
void BossMakerGame_There(BossMakerGame* this, PlayState* play) {
    if (ModBoss_IsFightBoss(&this->actor) || (this->room.entered && BossMakerGame_Begin(this, play))) {
        this->actionFunc = BossMakerGame_Fight;
        this->state = BOSS_MAKER_GAME_STATE_FIGHT;
        return;
    }
    // Beaten before he was ever well inside (from the doorway, or by something of the project's)
    BossMakerGame_Fight(this, play);
}

// ---------------------------------------------------------------------------------------------------------------------
// The end of its fight

// One of the game's rewards its fight has put out, `id` in its category's list, taken away: where it was
static s32 BossMakerGame_TakeOut(BossMakerGame* this, PlayState* play, s16 id, s32 category, Vec3f* pos) {
    Actor* actor = play->actorCtx.actorLists[category].first;

    for (; actor != NULL; actor = actor->next) {
        if ((actor->id != id) || (actor->update == NULL)) {
            continue;
        }
        if (this->rec.flags & BOSS_MAKER_GAME_GIANT) {
            // In a small world as he's a giant: its place is the record's. A warp its boss still moves is held still
            // until he's himself (BossMakerGame_Won)
            if (id == ACTOR_DOOR_WARP1) {
                ModActor_Freeze(actor, 2);
                return true;
            }
        } else {
            *pos = actor->home.pos;
        }
        Actor_Kill(actor);
        return true;
    }
    return false;
}

// Whether its fight has ended, the way its boss's does
static s32 BossMakerGame_Ended(BossMakerGame* this, PlayState* play) {
    switch (this->rec.end) {
        case BOSS_MAKER_GAME_END_WARP:
            if (!this->heartFound) {
                this->heartFound =
                    BossMakerGame_TakeOut(this, play, ACTOR_ITEM_B_HEART, ACTORCAT_BOSS, &this->heartPos);
            }
            if (!this->warpFound || (this->rec.flags & BOSS_MAKER_GAME_GIANT)) {
                this->warpFound |=
                    BossMakerGame_TakeOut(this, play, ACTOR_DOOR_WARP1, ACTORCAT_ITEMACTION, &this->warpPos);
            }
            return this->heartFound || this->warpFound;

        case BOSS_MAKER_GAME_END_LEAVE:
            // Its cutscene's last frame begins the way to somewhere else
            if ((play->transitionTrigger == TRANS_TRIGGER_START) &&
                (play->nextEntrance != gSaveContext.save.entrance) && Play_InCsMode(play)) {
                return true;
            }
            FALLTHROUGH;
        default:
            return ModActor_Find(play, this->rec.actorId, -1) == NULL;
    }
}

/**
 * Link's back in this room, where its rewards wait, instead of where its boss sends him: the scene again, from the
 * middle of the room, as the game brings him back from a fall (no blow taken for it)
 */
static void BossMakerGame_StayHere(BossMakerGame* this, PlayState* play) {
    Vec3f pos = this->fight.continuePos;
    Actor* boss = ModActor_Find(play, this->rec.actorId, -1);

    // (nor does it send him again, each frame to the last, as Ganon does)
    if (boss != NULL) {
        boss->update = Actor_Noop;
    }

    if (!this->room.sealed) {
        pos = this->actor.home.pos;
    }
    Play_SetRespawnData(play, RESPAWN_MODE_DOWN, gSaveContext.save.entrance, this->actor.room,
                        PLAYER_PARAMS(0xFF, PLAYER_START_MODE_B), &pos, this->fight.continueYaw);
    ModScene_RedirectStart(play, gSaveContext.respawn[RESPAWN_MODE_DOWN].entrance);
    gSaveContext.respawnFlag = -5;
    gSaveContext.nextCutsceneIndex = 0xFFEF;
    if ((this->actor.room >= 0) && (this->actor.room < 32)) {
        Flags_SetClear(play, this->actor.room);
    }
}

// Beaten: the kit's fight handed back (the clock), and its flag set (what the project shows on it appears)
static void BossMakerGame_SetWon(BossMakerGame* this, PlayState* play) {
    ModBossFight_End(&this->fight, play, &this->actor, true);
    ModMaker_FlagPut(play, &this->rec.beaten, true);
    this->wonNow = true;
    this->timer = 0;
    this->actionFunc = BossMakerGame_Won;
    this->state = BOSS_MAKER_GAME_STATE_WON;
}

void BossMakerGame_Fight(BossMakerGame* this, PlayState* play) {
    s32 result = ModBossFight_Update(&this->fight, play, &this->actor);
    Actor* actor;

    // Sealed in the sealing scroll (every boss handles it wherever it asks: tools/check_seals.py): gone, and its fight
    // with it
    if (result == MODBOSSFIGHT_SEALED) {
        while ((actor = ModActor_Find(play, this->rec.actorId, -1)) != NULL) {
            Actor_Kill(actor);
        }
        BossMakerGame_SetWon(this, play);
        return;
    }
    // Out of its room (a room it couldn't seal): its doors let go, and it waits for him
    if (result == MODBOSSFIGHT_LINK_LEFT) {
        ModBossFight_End(&this->fight, play, &this->actor, false);
        ModBossRoom_Unseal(&this->room, play);
        this->room.wasInside = false;
        this->actionFunc = BossMakerGame_There;
        this->state = BOSS_MAKER_GAME_STATE_THERE;
        return;
    }
    if (!BossMakerGame_Ended(this, play)) {
        return;
    }
    if ((this->rec.end == BOSS_MAKER_GAME_END_LEAVE) && (play->transitionTrigger == TRANS_TRIGGER_START)) {
        BossMakerGame_StayHere(this, play);
    }
    BossMakerGame_SetWon(this, play);
}

// Down on the floor under it: its own room's may be lower or higher there than the project's is
static void BossMakerGame_PutDown(PlayState* play, Vec3f* pos) {
    f32 floorY = ModBoss_GroundBelow(play, pos, BOSS_MAKER_GAME_ABOVE);

    if (floorY > BGCHECK_Y_MIN) {
        pos->y = floorY;
    }
}

// Its rewards, each once: the project's, where its fight put the game's out, or where its record says
static void BossMakerGame_Heart(BossMakerGame* this, PlayState* play) {
    if (!this->heartOut) {
        this->heartOut = true;
        if ((this->rec.heart.kind != MOD_FLAG_NONE) && !ModMaker_FlagGet(play, &this->rec.heart)) {
            BossMakerGame_PutDown(play, &this->heartPos);
            ModBossReward_Heart(&this->reward, play, &this->actor, &this->heartPos);
        }
    }
}

static void BossMakerGame_Warp(BossMakerGame* this, PlayState* play) {
    if (!this->warpOut) {
        this->warpOut = true;
        if (this->rec.warp) {
            BossMakerGame_PutDown(play, &this->warpPos);
            // Where its record says (an entrance), or back where Link came into the scene
            ModBossReward_Warp(&this->reward, play, &this->actor, &this->warpPos, MODBOSS_WARP_BACK,
                               this->rec.warpTo);
        }
    }
}

// Its room won: cleared the game's way (its shutters locked to the clear open), and its rewards all out
static void BossMakerGame_Finish(BossMakerGame* this, PlayState* play) {
    ModBossRoom_Clear(&this->room, play, true);
    this->room.cutDoorCamera = false;
    BossMakerGame_LightsBack(this, play);
    this->timer = 0;
    BossMakerGame_Heart(this, play);
    BossMakerGame_Warp(this, play);
    this->actionFunc = BossMakerGame_Reward;
    this->state = BOSS_MAKER_GAME_STATE_REWARD;
}

/**
 * Beaten, and its last cutscene goes on: the kit's heart container and blue warp take the places of the game's as its
 * fight puts each out. Once it's over (and Link, if he fought as a giant, is himself again: the game lets him be one
 * only as long as his magic lasts, so it's let run out now, and given back), its room's won
 */
void BossMakerGame_Won(BossMakerGame* this, PlayState* play) {
    Player* player = GET_PLAYER(play);
    Actor* warp;
    s32 giant = (this->rec.flags & BOSS_MAKER_GAME_GIANT) && (player->currentMask == PLAYER_MASK_GIANT);

    if (this->rec.end == BOSS_MAKER_GAME_END_WARP) {
        BossMakerGame_Ended(this, play);
        if (!(this->rec.flags & BOSS_MAKER_GAME_GIANT)) {
            if (this->heartFound) {
                BossMakerGame_Heart(this, play);
            }
            if (this->warpFound) {
                BossMakerGame_Warp(this, play);
            }
        }
    }
    if (Play_InCsMode(play) || (play->transitionTrigger != TRANS_TRIGGER_OFF)) {
        this->timer = 0;
        return;
    }
    if (giant) {
        if (gSaveContext.save.saveInfo.playerData.magic != 0) {
            this->savedMagic = gSaveContext.save.saveInfo.playerData.magic;
            gSaveContext.save.saveInfo.playerData.magic = 0;
        }
        this->timer = 0;
        return;
    }
    this->timer++;
    if (this->rec.flags & BOSS_MAKER_GAME_GIANT) {
        if (this->timer < 20) {
            return;
        }
        if (this->savedMagic != 0) {
            gSaveContext.save.saveInfo.playerData.magic = this->savedMagic;
            this->savedMagic = 0;
        }
        // No giant any more: nothing of its fight moves its warp now
        ModMaker_PlayAs(0);
        warp = ModActor_Find(play, ACTOR_DOOR_WARP1, -1);
        if (warp != NULL) {
            Actor_Kill(warp);
        }
    } else if ((this->rec.end == BOSS_MAKER_GAME_END_WARP) && (!this->heartFound || !this->warpFound) &&
               (this->timer < BOSS_MAKER_GAME_LATE)) {
        return;
    }
    BossMakerGame_Finish(this, play);
}

/**
 * Its rewards, all out (a room come back to has them again until they're taken): it stays, unseen, the heart's giver and
 * the warp's keeper, until Link goes. A lair of the game's is silent from the win fanfare on, with nothing left in it
 * but the way out; a project's room has its own music back after it
 */
void BossMakerGame_Reward(BossMakerGame* this, PlayState* play) {
    BossMakerGame_Heart(this, play);
    BossMakerGame_Warp(this, play);
    if (this->wonNow) {
        this->timer = (AudioSeq_GetActiveSeqId(SEQ_PLAYER_BGM_MAIN) == NA_BGM_DISABLED) ? this->timer + 1 : 0;
        if (this->timer >= BOSS_MAKER_GAME_SILENCE) {
            this->wonNow = false;
            gModBossMusicStopped = true;
            ModBoss_RestoreMusic(play);
        }
    }
    if (ModBossReward_Update(&this->reward, play, &this->actor) & MODBOSS_REWARD_HEART_TAKEN) {
        ModMaker_FlagPut(play, &this->rec.heart, true);
    }
}

// ---------------------------------------------------------------------------------------------------------------------

void BossMakerGame_Update(Actor* thisx, PlayState* play) {
    BossMakerGame* this = THIS;

    // Everything it does runs from here, so a time stop freezes it all, as it does its boss (7d534bc; da47a91). Its
    // room first: where Link is, the walk-in, its doors kept shut, and a clear waiting for a cutscene to end
    ModBossRoom_Update(&this->room, play, &this->actor);
    this->actionFunc(this, play);
}

void BossMakerGame_Draw(Actor* thisx, PlayState* play) {
    BossMakerGame* this = THIS;

    // Only drawing here (da47a91): its sealed doorways, a curtain of flames each, and the heart container (last: it
    // binds its own object)
    ModBossRoom_Draw(&this->room, play, sFlamePrim, sFlameEnv);
    ModBossReward_Draw(&this->reward, play, &this->actor);
}
