/*
 * File: z_mod_boss_spawn.c
 * Description: Mod - the boss kit's part about when and where a boss is, and what its story remembers (see
 * mod_boss_spawn.h)
 *
 * The kit's pieces in the order the header gives them, and its two tables: the encounters (where every boss appears)
 * and the bosses' save lines. Everything a boss asks here is a query or runs from its own update, so a time stop
 * freezes it with the boss; the dispatcher's row says what it does at its functions.
 */

#include "global.h"
#include "zelda_arena.h"
#include "mod_boss.h"
#include "mod_scene_names.h"
#include "mod_blade.h"
#include "mod_flags.h"
#include "mod_item.h"
#include "mod_link.h"
#include "mod_song.h"
#include "mod_voice.h"
#include "mod_quest.h"
#include "mod_foreign.h"
#include "mod_scene_names.h"

// The actor table holds 255: a spawn leaves this many for Link's bombs, arrows and Tatl
#define SPAWN_ACTORS_MAX (255 - 16)
// A NEAR encounter's height band, up and down from its `pos`
#define NEAR_HEIGHT 300.0f
// Frames an encounter's spawn is tried before it gives up for the visit (a song's summon: that playing), the frames it
// waits for the bosses that give way to leave counted too
#define ENC_TRIES 30
// Text ids of a talk kept for ModNote_Talk
#define TALK_TEXTS 4

// ---------------------------------------------------------------------------------------------------------------------
// The tables

/**
 * The encounters: where and when every boss appears, a line each (mod_boss_spawn.h, "Encounters"), brought in by the
 * row's frameWorld. A new boss's line is written by tools/kit.py new-actor --kind boss, off until it's given its place.
 * (Each condition: scene, flags, half-days, time from and to, forms, mask, a flag needed and one not, room, spawn,
 * item, stage from and to; then whose story the line follows, 0 for its own actor's)
 */
static const ModBossEncounter sEncounters[] = {
    // (The end of the table: new lines go above this one)
    { 0 },
};

typedef struct ModBossSaveLine {
    s16 actorId; // ACTOR_*
    u8 stageKeep; // How long its stage lasts: MODBOSS_KEEP_SESSION or _CYCLE
} ModBossSaveLine;

/**
 * The bosses whose story the kit keeps (ModBossSave), a line each. A line's place is where its CYCLE and FOREVER bytes
 * are in every file's modSave: append only (a line moved or taken out would hand its bytes to another boss in every
 * file already saved), at most MODBOSS_SAVE_MAX. A new boss's line is written by tools/kit.py new-actor --kind boss
 */
static const ModBossSaveLine sBossSaves[] = {
    // (The end of the table: new lines go above this one)
    { -1, 0 },
};

// At most MODBOSS_SAVE_MAX lines (and the end's): modSave has room for no more
typedef char ModBossSaveLinesFit[(ARRAY_COUNT(sBossSaves) - 1 <= MODBOSS_SAVE_MAX) ? 1 : -1];
typedef char ModBossSaveRoom[(ARRAY_COUNT(gSaveContext.save.saveInfo.modSave.bossStage) == MODBOSS_SAVE_FIRST &&
                              ARRAY_COUNT(gSaveContext.save.saveInfo.modSave.bossStageMore) ==
                                  MODBOSS_SAVE_MAX - MODBOSS_SAVE_FIRST)
                                 ? 1
                                 : -1];

// A line's byte of modSave's stage or flags: the first MODBOSS_SAVE_FIRST lines' in `first` (bossStage, bossCycle,
// bossForever), the rest's in `more` (their More arrays, mod_save.h)
static u8* ModBossSave_Byte(u8* first, u8* more, s32 line) {
    return (line < MODBOSS_SAVE_FIRST) ? &first[line] : &more[line - MODBOSS_SAVE_FIRST];
}

// The place flags that last a cycle are whole bytes at the end of placeFlags (mod_save.h)
#define PLACE_BITS (8 * sizeof(gSaveContext.save.saveInfo.modSave.placeFlags))
typedef char ModPlaceCycleBytes[(((MOD_PLACE_FLAGS_CYCLE_FIRST & 7) == 0) && (MOD_PLACE_FLAGS_CYCLE_FIRST < PLACE_BITS))
                                    ? 1
                                    : -1];
// A trigger's `gate` (the side gate, an event's: mod_event.h; Link ready for a hold) is in what was padding: a
// trigger is the size it always was
typedef char ModBossTriggerSize[(sizeof(ModBossTrigger) == 64) ? 1 : -1];

// The boss whose story an encounter follows (its stage, flags and spot): its `story`, or its own
#define ENC_STORY(enc) (((enc)->story != 0) ? (enc)->story : (enc)->actorId)
// Whether an encounter brings in a boss that fights, for which the bosses waiting in the scene that give way make way
// (MODBOSS_SPAWN_BOSS): a boss's own line, never what's left of one (a line on another's story: the first boss's
// statue, the third boss's head) nor a boss that gives way itself
#define ENC_BRINGS_BOSS(enc) (((enc)->story == 0) && !((enc)->flags & MODBOSS_ENC_GIVES_WAY))

// A line that brings its boss only when summoned: by its song, or by a rematch (MODBOSS_ENC_SONG, _REMATCH)
#define ENC_SUMMONED(enc) (((enc)->when == MODBOSS_ENC_SONG) || ((enc)->when == MODBOSS_ENC_REMATCH))

// Each encounter in this scene: its boss (compared, never read: ModActor_Alive), whether it's had its turn this
// visit, its failed spawns, whether Link has been out of its room since, and (a song's summon) whether it's due
typedef struct ModBossEncState {
    struct Actor* actor;
    u8 done;
    u8 tries;
    u8 away;
    u8 due;
} ModBossEncState;

static ModBossEncState sEncState[ARRAY_COUNT(sEncounters)];

// The SESSION stage, flags and spot of each line
static u8 sSessionStage[MODBOSS_SAVE_MAX];
static u8 sSessionFlags[MODBOSS_SAVE_MAX];
static Vec3f sSessionSpot[MODBOSS_SAVE_MAX];
static s16 sSessionSpotYaw[MODBOSS_SAVE_MAX];
static u8 sSessionSpotSet[MODBOSS_SAVE_MAX]; // Set this session (a CYCLE stage outlives it: read in from a file)
// A number of the boss's own (ModBossSave_SetValue). Not static: the save kit (src/kit/mod_boss_save.inc.c) reads it
s16 gModBossSessionValue[MODBOSS_SAVE_MAX];

// How Link came into this scene (ModBossEntry): a global only so the play test can read it by name (IDO leaves file
// statics out of the ELF's symbols); the kit's query is ModBoss_SceneEntry
u8 gModBossEntry;

// A boss on its way in (ModBoss_MakeWay): its ACTOR_* (0: none), and the frame it last asked (it counts for that frame
// and the next: the encounters of the frame after it see it, and it lapses by itself once nothing asks)
static s16 sMakingWayFor;
static u32 sMakingWayFrame;
// A waiting boss sent off by it, drawn when it was: hidden, and killed by the kit's row the next frame, whoever asks then
// (compared, never read until it's found alive: ModActor_Alive)
static Actor* sLeaving;
static s16 sLeavingId;

// The notes (ModBoss_Take*): songs played (a bit each), the last talk's actor and texts, a cutscene's end; their ages
static u32 sSongs;
static u32 sModSongs; // The mod's own songs (mod_song.h), a bit each from MOD_SONG_FIRST
static u8 sSongSeen; // Last frame's song in the scene's hands (0xFF: none)
static u8 sSongAge;
static u8 sTalking;
static u8 sTalkEnded;
static s16 sTalkActor;
static u16 sTalkTexts[TALK_TEXTS];
static u8 sTalkAge;
static u8 sInCs;
static u8 sCsEnded;
static u8 sCsAge;

// ---------------------------------------------------------------------------------------------------------------------
// Actors

s32 ModBoss_SceneEnding(PlayState* play) {
    return !play->state.running;
}

s32 ModActor_Alive(PlayState* play, Actor* actor, s16 id) {
    Actor* other;
    s32 i;

    for (i = 0; i < ACTORCAT_MAX; i++) {
        for (other = play->actorCtx.actorLists[i].first; other != NULL; other = other->next) {
            if (other == actor) {
                return (other->update != NULL) && ((id < 0) || (other->id == id));
            }
        }
    }
    return false;
}

s32 ModBoss_ActorListed(PlayState* play, Actor* actor, s16 category) {
    Actor* other;

    for (other = play->actorCtx.actorLists[category].first; other != NULL; other = other->next) {
        if (other == actor) {
            return true;
        }
    }
    return false;
}

s32 ModBoss_HasCollision(PlayState* play, Actor* actor) {
    s32 i;

    for (i = 0; i < BG_ACTOR_MAX; i++) {
        if ((play->colCtx.dyna.bgActorFlags[i] & BGACTOR_IN_USE) && (play->colCtx.dyna.bgActors[i].actor == actor)) {
            return true;
        }
    }
    return false;
}

Actor* ModActor_FindParams(PlayState* play, s16 id, u32 mask, s32 value) {
    Actor* actor;
    s32 i;

    for (i = 0; i < ACTORCAT_MAX; i++) {
        for (actor = play->actorCtx.actorLists[i].first; actor != NULL; actor = actor->next) {
            if ((actor->id == id) && (actor->update != NULL) && !((actor->params ^ value) & mask & 0xFFFF) &&
                (!(mask & MOD_FIND_DRAWN) || actor->isDrawn)) {
                return actor;
            }
        }
    }
    return NULL;
}

s32 ModActor_ClaimUniqueParams(PlayState* play, Actor* self, u16 mask) {
    Actor* other;
    s32 i;

    // Another of its kind whose Init has run (init is cleared once it has), and that isn't killed
    for (i = 0; i < ACTORCAT_MAX; i++) {
        for (other = play->actorCtx.actorLists[i].first; other != NULL; other = other->next) {
            if ((other != self) && (other->id == self->id) && (other->update != NULL) && (other->init == NULL) &&
                !((other->params ^ self->params) & mask)) {
                Actor_Kill(self);
                return false;
            }
        }
    }
    return true;
}

s32 ModBoss_MustGiveWay(PlayState* play, s16 actorId) {
    Actor* actor;
    s32 i;

    if (ModBoss_FightOnBesides(actorId)) {
        return true;
    }
    // A boss on its way in (it's made way for: ModBoss_MakeWay, this frame or the last)
    if ((sMakingWayFor != 0) && (sMakingWayFor != actorId) && ((u32)(play->state.frames - sMakingWayFrame) <= 1)) {
        return true;
    }
    // Another of the boss list that fights (a boss's remains fights no one), or one of a boss's size elsewhere, listed
    // whether or not it was killed this frame (its overlay is freed only once it's taken out)
    if (ModBoss_BossHere(play, actorId)) {
        return true;
    }
    for (i = 0; i < ACTORCAT_MAX; i++) {
        for (actor = play->actorCtx.actorLists[i].first; actor != NULL; actor = actor->next) {
            if ((actor->id != actorId) && (i != ACTORCAT_BOSS) && ModActor_Has(actor, MOD_ACTOR_BOSS_SIZED)) {
                return true;
            }
        }
    }
    return false;
}

s32 ModBoss_BossHere(PlayState* play, s16 exceptId) {
    Actor* actor;

    for (actor = play->actorCtx.actorLists[ACTORCAT_BOSS].first; actor != NULL; actor = actor->next) {
        if ((actor->id != exceptId) && !ModActor_Has(actor, MOD_ACTOR_BOSS_REMAINS)) {
            return true;
        }
    }
    return false;
}

s32 ModBoss_GiveWay(PlayState* play, Actor* boss) {
    // Never the fight's own boss: its fight is what the others give way to
    if (ModBoss_IsFightBoss(boss) || !ModBoss_MustGiveWay(play, boss->id)) {
        return false;
    }
    Actor_Kill(boss);
    return true;
}

s32 ModBoss_OnBossGround(PlayState* play, Vec3f* pos) {
    Actor* actor;

    for (actor = play->actorCtx.actorLists[ACTORCAT_BOSS].first; actor != NULL; actor = actor->next) {
        if ((actor->update != NULL) && !ModActor_Has(actor, MOD_ACTOR_BOSS_REMAINS) &&
            (Math_Vec3f_DistXZ(&actor->home.pos, pos) < MODBOSS_GROUND)) {
            return true;
        }
    }
    return false;
}

s32 ModBoss_MakeWay(PlayState* play, s16 actorId) {
    s32 clear = true;
    Actor* actor;
    s32 i;
    s32 c;

    sMakingWayFor = actorId;
    sMakingWayFrame = play->state.frames;
    for (i = 0; i < ARRAY_COUNT(sEncounters); i++) {
        const ModBossEncounter* enc = &sEncounters[i];

        if (!(enc->flags & MODBOSS_ENC_GIVES_WAY) || (enc->actorId == actorId)) {
            continue;
        }
        for (c = 0; c < ACTORCAT_MAX; c++) {
            for (actor = play->actorCtx.actorLists[c].first; actor != NULL; actor = actor->next) {
                if (actor->id != enc->actorId) {
                    continue;
                }
                // Listed, killed or not: its overlay and its looks are given back only once it's out of the lists
                clear = false;
                // Waiting (its line would bring it: its story hasn't moved on), never the fight's own boss: it leaves,
                // as it would itself (ModBoss_GiveWay), frozen or not (Link at the ocarina freezes it). Drawn last
                // frame, it's hidden first and killed the frame after: a boss killed here, before its turn in the
                // actor pass, would have its Destroy (its looks freed) run this frame while the RCP may still read the
                // frame that drew it; undrawn, it's destroyed and taken out together, as the game's own kill waits for
                if ((actor->update != NULL) && !ModBoss_IsFightBoss(actor) &&
                    ModBossCond_Check(&enc->cond, play, ENC_STORY(enc))) {
                    if (!actor->isDrawn) {
                        Actor_Kill(actor);
                    } else if (sLeaving == NULL) {
                        actor->draw = NULL;
                        sLeaving = actor;
                        sLeavingId = actor->id;
                    }
                }
            }
        }
    }
    return clear;
}

/**
 * Every frame time moves, from the kit's row: a boss ModBoss_MakeWay hid last frame is killed now that a frame hasn't
 * drawn it (destroyed and taken out of the lists together in this frame's actor pass), whether or not anything still
 * asks for the way
 */
static void ModBoss_SendOff(PlayState* play) {
    if ((sLeaving != NULL) && ModActor_Alive(play, sLeaving, sLeavingId)) {
        if (sLeaving->isDrawn) {
            return; // (Drawn after all: its draw put back by itself. Again next frame)
        }
        Actor_Kill(sLeaving);
    }
    sLeaving = NULL;
}

s32 ModBoss_RoomForActor(PlayState* play, s16 actorId, size_t instanceSize, size_t extra) {
    ActorOverlay* overlay = &gActorOverlayTable[actorId];
    size_t need = instanceSize + extra;
    size_t largest;
    size_t free;
    size_t used;

    if ((overlay->vramStart != NULL) && (overlay->loadedRamAddr == NULL)) {
        need += (uintptr_t)overlay->vramEnd - (uintptr_t)overlay->vramStart;
    }
    ZeldaArena_GetSizes(&largest, &free, &used);
    return largest >= need + MODBOSS_MEMORY_MARGIN;
}

Actor* ModActor_Spawn(PlayState* play, Actor* parent, s16 id, Vec3f* pos, s16 yaw, s32 params, s32 flags) {
    Actor* actor;

    // A boss that fights: never beside one waiting that gives way (it leaves first: refused until it's gone)
    if ((flags & MODBOSS_SPAWN_BOSS) && !ModBoss_MakeWay(play, id)) {
        return NULL;
    }
    if (play->actorCtx.totalLoadedActors >= SPAWN_ACTORS_MAX) {
        return NULL;
    }
    if (parent != NULL) {
        actor = Actor_SpawnAsChild(&play->actorCtx, parent, play, id, pos->x, pos->y, pos->z, 0, yaw, 0, params);
    } else {
        actor = Actor_Spawn(&play->actorCtx, play, id, pos->x, pos->y, pos->z, 0, yaw, 0, params);
    }
    // Refused, or gone at once (an Init that kills itself)
    if ((actor == NULL) || (actor->update == NULL)) {
        return NULL;
    }
    // Out of its room in the same frame: the move out of the enemies, at the end of the frame, counts the last enemy of
    // the room gone (it clears it) only for an actor of the room
    if (flags & (MOD_SPAWN_ALL_ROOMS | MOD_SPAWN_NOT_ENEMY)) {
        actor->room = -1;
    }
    if (flags & MOD_SPAWN_NOT_ENEMY) {
        Actor_ChangeCategory(play, &play->actorCtx, actor, ACTORCAT_MISC);
    }
    if (flags & MOD_SPAWN_NO_CULL) {
        actor->flags |= ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED;
    }
    // a time stop freezes actors from its own row: one spawned after it this frame would get a frame of its own (but
    // for one it never freezes: Link's own things, the mask disguise)
    if (ModBoss_TimeStopped() && !ModActor_Has(actor, MOD_ACTOR_TIME_STOP_EXEMPT)) {
        ModActor_Freeze(actor, 2);
    }
    return actor;
}

// ---------------------------------------------------------------------------------------------------------------------
// How Link came in

/**
 * The game's respawnFlag (read before Play_Init clears it, once the scene's actors are set up): who set each value is
 * in docs/how-it-works.md, "Boss encounters" (its How Link came in)
 */
static s32 ModBoss_EntryFrom(s32 respawnFlag) {
    switch (respawnFlag) {
        case 0:
            return MODBOSS_ENTRY_NORMAL;
        case -6:
            // A game over, or Soaring to a dungeon's entrance (which starts Link as from an owl)
            return ((((gSaveContext.respawn[RESPAWN_MODE_TOP].playerParams & 0xF00) >> 8) == PLAYER_START_MODE_OWL)
                        ? MODBOSS_ENTRY_SOAR_ENTRANCE
                        : MODBOSS_ENTRY_GAME_OVER);
        case 1:
        case -1:
        case -5:
            return MODBOSS_ENTRY_VOID_OUT;
        case -2:
            return MODBOSS_ENTRY_FELL_THROUGH;
        case -4:
        case -8:
        case 2:
            return MODBOSS_ENTRY_TIME_SKIP;
        case 4:
            return MODBOSS_ENTRY_GROTTO_EXIT;
        default:
            return MODBOSS_ENTRY_OTHER;
    }
}

s32 ModBoss_SceneEntry(void) {
    return gModBossEntry;
}

// ---------------------------------------------------------------------------------------------------------------------
// What a frozen boss can't see

s32 ModNote_Song(s32 song) {
    u32* songs = &sSongs;

    // A song of the mod's own (mod_song.h): its bit of the mod's word
    if (MOD_SONG_IS_OWN_ID(song)) {
        songs = &sModSongs;
        song -= MOD_SONG_FIRST;
    }
    if ((song < 0) || (song >= 32) || !(*songs & (1 << song))) {
        return false;
    }
    *songs &= ~(1 << song);
    return true;
}

void ModNote_Hear(s32 song) {
    if ((song >= 0) && (song < 32)) {
        sSongs |= 1 << song;
        sSongAge = 0;
    }
}

s32 ModNote_Talk(s16 actorId, u16 textId) {
    s32 i;

    if (!sTalkEnded || ((actorId >= 0) && (sTalkActor != actorId))) {
        return false;
    }
    for (i = 0; (textId != 0) && (i < TALK_TEXTS); i++) {
        if (sTalkTexts[i] == textId) {
            break;
        }
    }
    if (i == TALK_TEXTS) {
        return false;
    }
    sTalkEnded = false;
    return true;
}

s32 ModNote_CutsceneEnd(void) {
    if (!sCsEnded) {
        return false;
    }
    sCsEnded = false;
    return true;
}

/**
 * A note's age: held at 0 while its source goes on, counted while time moves, and the note gone once it's old
 */
static void ModBoss_AgeNote(u8* age, s32 active, s32 stopped) {
    if (active) {
        *age = 0;
    } else if (!stopped && (*age < MODBOSS_LATCH_FRAMES)) {
        (*age)++;
    }
}

/**
 * Every frame, from Player's update, in stopped time too (Link can play and talk then): what a frozen boss can't see,
 * noted for it
 */
static void ModBoss_NoteWhatLinkDoes(PlayState* play, Player* player) {
    s32 stopped = ModBoss_TimeStopped();
    s32 inCs = Play_InCsMode(play);
    // A voice's line said first is the person's talk still (mod_voice.h): the talk goes on until the person's own ends
    s32 talking = ((player->stateFlags1 & PLAYER_STATE1_TALKING) != 0) || ModVoice_HandingBack();
    // The song the scene has been handed this frame: each new one is a playing (the same song held over several
    // frames is one)
    u8 song = (play->msgCtx.ocarinaMode == OCARINA_MODE_EVENT) ? play->msgCtx.lastPlayedSong : 0xFF;
    s32 i;

    if ((song != 0xFF) && (song != sSongSeen) && (song < 32)) {
        sSongs |= 1 << song;
        sSongAge = 0;
    } else if ((song != sSongSeen) && MOD_SONG_IS_OWN_ID(song)) {
        // One of the mod's (mod_song.h), handed over as the game hands its own
        sModSongs |= 1 << (song - MOD_SONG_FIRST);
        sSongAge = 0;
    }
    sSongSeen = song;
    ModBoss_AgeNote(&sSongAge, player->stateFlags2 & PLAYER_STATE2_USING_OCARINA, stopped);
    if (sSongAge >= MODBOSS_LATCH_FRAMES) {
        sSongs = 0;
        sModSongs = 0;
    }

    // A talk: with whom (its id, never the pointer: it may go) and the texts it showed, the latest kept
    if (talking) {
        u16 textId = play->msgCtx.currentTextId;
        Actor* person = ModVoice_Person(player->talkActor);

        if (!sTalking) {
            bzero(sTalkTexts, sizeof(sTalkTexts));
            sTalkEnded = false;
        }
        if (person != NULL) {
            // Whom Link talks to: a voice's person, never the voice (kept through the hand-back, when he talks to none)
            sTalkActor = person->id;
        } else if (!ModVoice_HandingBack()) {
            sTalkActor = -1;
        }
        if ((textId != 0) && (sTalkTexts[0] != textId)) {
            for (i = TALK_TEXTS - 1; i > 0; i--) {
                sTalkTexts[i] = sTalkTexts[i - 1];
            }
            sTalkTexts[0] = textId;
        }
    } else if (sTalking) {
        sTalkEnded = true;
    }
    sTalking = talking;
    ModBoss_AgeNote(&sTalkAge, talking, stopped);
    if (sTalkAge >= MODBOSS_LATCH_FRAMES) {
        sTalkEnded = false;
    }

    if (sInCs && !inCs) {
        sCsEnded = true;
    }
    sInCs = inCs;
    ModBoss_AgeNote(&sCsAge, inCs, stopped);
    if (sCsAge >= MODBOSS_LATCH_FRAMES) {
        sCsEnded = false;
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// The game's flags

// MOD_FLAG_RAM's bits: each module's range its own (MOD_RAM_FLAG_*). Only ModFlag_Get and _Put touch it, through a
// ModFlag; global (and in no header) only so the play test can read it from the ELF, where IDO names no static
u32 gModRamFlags;

s32 ModFlag_Get(PlayState* play, const ModBossFlag* flag) {
    switch (flag->kind) {
        case MOD_FLAG_SWITCH:
            return Flags_GetSwitch(play, flag->id);
        case MOD_FLAG_CLEARED:
            // For the cycle, or since Link came into the room (as the room's doors ask)
            return Flags_GetClear(play, flag->id) || Flags_GetClearTemp(play, flag->id);
        case MOD_FLAG_CHEST:
            return Flags_GetTreasure(play, flag->id);
        case MOD_FLAG_COLLECTIBLE:
            return Flags_GetCollectible(play, flag->id);
        case MOD_FLAG_WEEK:
            return CHECK_WEEKEVENTREG(flag->id) != 0;
        case MOD_FLAG_SAVED:
            return (gSaveContext.save.saveInfo.modSave.placeFlags[flag->id >> 3] >> (flag->id & 7)) & 1;
        case MOD_FLAG_BYTE:
            return gSaveContext.save.saveInfo.weekEventReg[flag->id] != 0;
        case MODBOSS_FLAG_STAGE:
            return ModBossSave_Stage(flag->id >> 4) >= (flag->id & 0xF);
        case MODBOSS_FLAG_STORY:
            // (MODBOSS_STORY_FLAG's packing)
            return ModBossSave_Has(flag->id & 0x3FF, (flag->id >> 10) & 3, 1 << ((flag->id >> 12) & 7));
        case MOD_FLAG_RAM:
            return (flag->id < MOD_RAM_FLAG_COUNT) && ((gModRamFlags >> flag->id) & 1);
        case MOD_FLAG_QUEST:
            // (MOD_QUEST_FLAG's packing)
            return ModQuest_Step(flag->id >> 4) >= (flag->id & 0xF);
        case MOD_FLAG_FOREIGN:
            return ModForeign_Usable(flag->id);
        default:
            return false;
    }
}

void ModFlag_Put(PlayState* play, ModBossFlag* flag, s32 on) {
    ActorContextSceneFlags* scene = &play->actorCtx.sceneFlags;
    s32 id = flag->id;
    u32* word = NULL;
    u32 bit = 1 << (id & 0x1F);
    u8* byte;
    u8 bits;

    // The scene's flags a word and a bit (as Flags_SetSwitch and the rest have them), the save's a byte and its bits
    switch (flag->kind) {
        case MOD_FLAG_SWITCH:
        case MOD_FLAG_COLLECTIBLE:
            if ((id <= ((flag->kind == MOD_FLAG_SWITCH) ? -1 : 0)) || (id >= 0x80)) {
                return;
            }
            word = ((flag->kind == MOD_FLAG_SWITCH) ? scene->switches : scene->collectible) + (id >> 5);
            break;
        case MOD_FLAG_CLEARED:
            if (!on) {
                scene->clearedRoomTemp &= ~bit; // (Since Link came into the room: what ModFlag_Get asks too)
            }
            word = &scene->clearedRoom;
            break;
        case MOD_FLAG_CHEST:
            word = &scene->chest;
            break;
        case MOD_FLAG_WEEK:
            byte = &gSaveContext.save.saveInfo.weekEventReg[id >> 8];
            bits = id & 0xFF;
            break;
        case MOD_FLAG_SAVED:
            byte = &gSaveContext.save.saveInfo.modSave.placeFlags[id >> 3];
            bits = 1 << (id & 7);
            break;
        case MOD_FLAG_RAM:
            if (id >= MOD_RAM_FLAG_COUNT) {
                return;
            }
            word = &gModRamFlags;
            bit = 1 << id;
            break;
        case MOD_FLAG_QUEST:
            // Moved on (only forward: ModQuest_Advance); a quest is never put back
            if (on && (play != NULL)) {
                ModQuest_Advance(play, id >> 4, id & 0xF);
            }
            return;
        default: // (A registry byte, MOD_FLAG_BYTE, its feature's to write; a story its boss's; a piece the fill's)
            return;
    }
    if (word != NULL) {
        *word = on ? (*word | bit) : (*word & ~bit);
    } else {
        *byte = on ? (*byte | bits) : (*byte & (u8)~bits);
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// What a boss's story remembers

// The boss's line (its place), or -1 for one without (the save kit asks it too)
s32 ModBossSave_Line(s16 actorId) {
    s32 i;

    for (i = 0; (actorId >= 0) && (i < ARRAY_COUNT(sBossSaves) - 1); i++) {
        if (sBossSaves[i].actorId == actorId) {
            return i;
        }
    }
    return -1;
}

// Its flags kept `keep` long. Not static: the play test finds the session's flags through it (the one static it reads:
// mm.Game.boss_flags_addr), and the save kit sets and clears them through it (mod_boss_spawn.h)
u8* ModBossSave_Flags(s16 actorId, s32 keep) {
    s32 line = ModBossSave_Line(actorId);

    if (line < 0) {
        return NULL;
    }
    switch (keep) {
        case MODBOSS_KEEP_SESSION:
            return &sSessionFlags[line];
        case MODBOSS_KEEP_CYCLE:
            return ModBossSave_Byte(gSaveContext.save.saveInfo.modSave.bossCycle,
                                    gSaveContext.save.saveInfo.modSave.bossCycleMore, line);
        case MODBOSS_KEEP_FOREVER:
            return ModBossSave_Byte(gSaveContext.save.saveInfo.modSave.bossForever,
                                    gSaveContext.save.saveInfo.modSave.bossForeverMore, line);
        default:
            return NULL;
    }
}

u8 ModBossSave_Stage(s16 actorId) {
    s32 line = ModBossSave_Line(actorId);

    if (line < 0) {
        return 0;
    }
    return (sBossSaves[line].stageKeep == MODBOSS_KEEP_CYCLE)
               ? *ModBossSave_Byte(gSaveContext.save.saveInfo.modSave.bossStage,
                                   gSaveContext.save.saveInfo.modSave.bossStageMore, line)
               : sSessionStage[line];
}

void ModBossSave_SetStage(s16 actorId, s32 stage) {
    s32 line = ModBossSave_Line(actorId);

    if (line < 0) {
        return;
    }
    if (sBossSaves[line].stageKeep == MODBOSS_KEEP_CYCLE) {
        *ModBossSave_Byte(gSaveContext.save.saveInfo.modSave.bossStage, gSaveContext.save.saveInfo.modSave.bossStageMore,
                          line) = stage;
    } else {
        sSessionStage[line] = stage;
    }
}

s32 ModBossSave_Has(s16 actorId, s32 keep, s32 flags) {
    u8* bits = ModBossSave_Flags(actorId, keep);

    return (bits != NULL) && ((*bits & flags) == flags);
}

void ModBossSave_SetValue(s16 actorId, s32 value) {
    s32 line = ModBossSave_Line(actorId);

    if (line >= 0) {
        gModBossSessionValue[line] = value;
    }
}

void ModBossSave_SetSpot(s16 actorId, Vec3f* pos, s16 yaw) {
    s32 line = ModBossSave_Line(actorId);

    if (line >= 0) {
        sSessionSpot[line] = *pos;
        sSessionSpotYaw[line] = yaw;
        sSessionSpotSet[line] = true;
    }
}

// A boss's flags set and cleared, its first time and its number read (ModBossSave_Set, _Clear, _FirstTime, _Value) are
// the save kit's, src/kit/mod_boss_save.inc.c

s32 ModBossSave_HasSpot(s16 actorId) {
    s32 line = ModBossSave_Line(actorId);

    return (line >= 0) && sSessionSpotSet[line];
}

// ---------------------------------------------------------------------------------------------------------------------
// When and where

s32 ModCond_HalfDay(void) {
    // As the game gives its actors theirs (Actor_InitHalfDaysBit): the day, and the night after it until 6:00
    s32 halfDays = CURRENT_DAY * 2;

    if ((CURRENT_TIME < CLOCK_TIME(6, 0)) || (CURRENT_TIME > CLOCK_TIME(18, 0))) {
        halfDays++;
    }
    return HALFDAYBIT_DAY0_DAWN >> halfDays;
}

// Whether Link has `item`: the mod's own by the item registry, the game's in its slot
static s32 ModBoss_LinkOwns(u8 item) {
    return ModItem_IsModItem(item) ? ModItem_Owned(item) : (INV_CONTENT(item) == item);
}

s32 ModBossCond_Check(const ModBossCond* cond, PlayState* play, s16 actorId) {
    Player* player = GET_PLAYER(play);
    s32 flags = cond->flags;
    s32 stage = ModBossSave_Stage(actorId);
    s32 time = CURRENT_TIME;
    s32 form;

    if (!(flags & MODCOND_ANY_SCENE)) {
        if (flags & MODCOND_VARIANTS) {
            if (Play_GetOriginalSceneId(play->sceneId) != Play_GetOriginalSceneId(cond->sceneId)) {
                return false;
            }
        } else if (play->sceneId != cond->sceneId) {
            return false;
        }
    }
    if (!(flags & MODCOND_ANY_LAYER) && (gSaveContext.sceneLayer != 0)) {
        return false;
    }
    if (((flags & MODCOND_FINAL_HOURS) && !Environment_IsFinalHours(play)) ||
        ((flags & MODCOND_NOT_FINAL_HOURS) && Environment_IsFinalHours(play))) {
        return false;
    }
    if (((flags & MODBOSSCOND_NOT_BEATEN) && ModBossSave_Has(actorId, MODBOSS_KEEP_CYCLE, MODBOSS_SAVE_BEATEN)) ||
        ((flags & MODBOSSCOND_NEVER_BEATEN) && ModBossSave_Has(actorId, MODBOSS_KEEP_FOREVER, MODBOSS_SAVE_BEATEN))) {
        return false;
    }
    // A room: only once it's loaded (while one loads, curRoom can be the room Link is walking towards)
    if ((flags & MODCOND_ROOM) && (!ModRoom_Settled(play) || (play->roomCtx.curRoom.num != cond->room))) {
        return false;
    }
    if ((flags & MODCOND_SPAWN) && (play->curSpawn != cond->spawn)) {
        return false;
    }
    // Owns it, or (NOT_ITEM) doesn't: one of the mod's is there to get (ModItem_ToGet: in the pool, and nothing of its
    // pool entry his)
    if ((flags & MODCOND_ITEM) && !ModBoss_LinkOwns(cond->item)) {
        return false;
    }
    if ((flags & MODCOND_NOT_ITEM) &&
        (ModItem_IsModItem(cond->item) ? !ModItem_ToGet(cond->item) : ModBoss_LinkOwns(cond->item))) {
        return false;
    }
    if ((flags & MODCOND_ITEM_ON) && !ModItem_IsOn(cond->item)) {
        return false;
    }
    if ((flags & MODCOND_BLADE_FLAT) &&
        !((cond->item == MODCOND_BLADE_ANY) ? ModBlade_AnyFlat() : ModBlade_Flat(cond->item))) {
        return false;
    }
    if ((flags & MODCOND_BLADE_OWNED) && !ModBlade_OwnedSaved(cond->item)) {
        return false;
    }
    if ((flags & MODBOSSCOND_STAGE) && ((stage < cond->stageMin) || (stage > cond->stageMax))) {
        return false;
    }
    if ((cond->halfDays != 0) && !(cond->halfDays & ModCond_HalfDay())) {
        return false;
    }
    if ((cond->timeFrom != cond->timeTo) &&
        ((cond->timeFrom < cond->timeTo) ? ((time < cond->timeFrom) || (time >= cond->timeTo))
                                          : ((time < cond->timeFrom) && (time >= cond->timeTo)))) {
        return false;
    }
    // What Link is and wears, only to begin the boss's story (a game over turns him human, unmasked). Player is there
    // but while he's being spawned himself
    if (stage == 0) {
        form = (player != NULL) ? player->transformation : gSaveContext.save.playerForm;
        if ((cond->forms != 0) && !(cond->forms & (1 << form))) {
            return false;
        }
        if ((cond->mask != 0) && ((player == NULL) || (player->currentMask != cond->mask))) {
            return false;
        }
    }
    if (((cond->need.kind != MOD_FLAG_NONE) && !ModFlag_Get(play, &cond->need)) ||
        ((cond->unless.kind != MOD_FLAG_NONE) && ModFlag_Get(play, &cond->unless))) {
        return false;
    }
    return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// Encounters

/**
 * Brings in what's due, at most one boss a frame (from frameWorld: never in stopped time). Only once the scene's way in
 * is over (the old scene keeps updating through its fade-out, and a spawn on its last frame would land in the scene
 * going) and a room isn't loading, with Link alive and no game over on
 */
static void ModBoss_UpdateEncounters(PlayState* play, Player* player) {
    s32 i;

    if (!play->state.running || (play->transitionTrigger != TRANS_TRIGGER_OFF) ||
        (play->transitionMode != TRANS_MODE_OFF) || (play->gameOverCtx.state != GAMEOVER_INACTIVE) ||
        (player->stateFlags1 & PLAYER_STATE1_DEAD) || !ModRoom_Settled(play)) {
        return;
    }
    for (i = 0; i < ARRAY_COUNT(sEncounters); i++) {
        const ModBossEncounter* enc = &sEncounters[i];
        ModBossEncState* state = &sEncState[i];
        Vec3f pos;
        s16 yaw;
        f32 floorY;
        s32 line;
        s32 heard = false;
        s32 rematch;
        Actor* boss;

        if (enc->when == MODBOSS_ENC_OFF) {
            continue;
        }
        // A summoned boss: each playing of its song where it would come is taken at once, and Link choosing its fight
        // again after a game over (ModBossFight_TakeRematch, wherever the fight's point is) brings it back as its song
        // would. Either makes it due: brought in over the next frames (the bosses here that give way leaving first, a
        // spawn the game refuses tried again: ENC_TRIES), never spent on a frame the game had no memory for it. Spent
        // only when it can't come (it's there already, or another fight is on). A rematch line (_REMATCH) is the same
        // with no song: only the rematch
        if (ENC_SUMMONED(enc)) {
            rematch = ModBossFight_TakeRematch(enc->actorId);
            heard = (enc->when == MODBOSS_ENC_SONG) && ModBossCond_Check(&enc->cond, play, ENC_STORY(enc)) &&
                    ModNote_Song(enc->song);
            if (rematch || heard) {
                state->due = true;
                state->tries = 0;
            } else if (!state->due) {
                continue;
            }
        }
        if (state->actor != NULL) {
            if (ModActor_Alive(play, state->actor, enc->actorId)) {
                state->due = false;
                continue;
            }
            // Gone: beaten, killed, or unloaded with its room
            state->actor = NULL;
        }
        // A room's boss comes back as Link comes back into its room, as the room's own enemies do
        if (enc->cond.flags & MODCOND_ROOM) {
            if (play->roomCtx.curRoom.num != enc->cond.room) {
                state->away = true;
            } else if (state->away) {
                state->away = false;
                state->done = false;
                state->tries = 0;
            }
        }
        if (state->done || (!ENC_SUMMONED(enc) && !ModBossCond_Check(&enc->cond, play, ENC_STORY(enc)))) {
            continue;
        }
        if ((enc->when == MODBOSS_ENC_ALWAYS) &&
            !(enc->cond.flags & (MODBOSSCOND_STAGE | MODBOSSCOND_NOT_BEATEN))) {
            continue; // Nothing would ever end it
        }
        if ((enc->when == MODBOSS_ENC_NEAR) &&
            ((Math_Vec3f_DistXZ(&player->actor.world.pos, (Vec3f*)&enc->pos) > enc->radius) ||
             (fabsf(player->actor.world.pos.y - enc->pos.y) > NEAR_HEIGHT))) {
            continue;
        }
        // There already (brought another way, or by another line, in whatever params: a boss is one of a kind, and its
        // params can be what it was before its story moved on): it's this line's
        boss = ModActor_Find(play, enc->actorId, -1);
        if (boss != NULL) {
            state->actor = boss;
            state->done = (enc->when == MODBOSS_ENC_ON_ENTER) || (enc->when == MODBOSS_ENC_NEAR);
            state->due = false;
            continue;
        }
        if ((enc->flags & MODBOSS_ENC_AFTER_STORY) && (enc->story != 0) &&
            (ModActor_Find(play, enc->story, -1) != NULL)) {
            continue; // Its boss is still here (his defeat): he leaves it himself
        }
        if ((enc->flags & MODBOSS_ENC_NOT_IN_FIGHT) && ModBoss_FightOnBesides(enc->actorId)) {
            if (heard) {
                Audio_PlaySfx(NA_SE_SY_ERROR);
            }
            state->due = false;
            continue;
        }
        // A boss that gave way: back only once what it gave way to is gone (out of the lists, its memory given back),
        // and never into a cutscene or text (the scene's, an actor's, the game's camera's, a boss's: Link held)
        if ((enc->flags & MODBOSS_ENC_GIVES_WAY) &&
            (ModBoss_MustGiveWay(play, enc->actorId) || !ModLink_CanAct(play, MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT) ||
             (CutsceneManager_GetCurrentCsId() != CS_ID_NONE))) {
            continue;
        }
        pos = enc->pos;
        yaw = enc->yaw;
        if (enc->place == MODBOSS_AT_GROUND) {
            floorY = ModBoss_FloorBelow(play, &pos, 300.0f);
            if (floorY > BGCHECK_Y_MIN) {
                pos.y = floorY;
            }
        } else if (enc->place == MODBOSS_AT_LINK) {
            pos = player->actor.world.pos;
            yaw = player->actor.shape.rot.y;
        } else if (enc->place == MODBOSS_AT_ACROSS) {
            // The way out from `pos` away from Link, `radius` along it, then side-on
            yaw = Math_Atan2S_XY(player->actor.world.pos.z - enc->pos.z, player->actor.world.pos.x - enc->pos.x) +
                  0x8000;
            pos.x = enc->pos.x + Math_SinS(yaw) * enc->radius;
            pos.y = player->actor.world.pos.y + enc->pos.y;
            pos.z = enc->pos.z + Math_CosS(yaw) * enc->radius;
            yaw += 0x4000;
        } else if (enc->place == MODBOSS_AT_SPOT) {
            if (ModBossSave_HasSpot(ENC_STORY(enc))) {
                line = ModBossSave_Line(ENC_STORY(enc));
                pos = sSessionSpot[line];
                yaw = sSessionSpotYaw[line];
            } else {
                // No spot this session (a CYCLE stage read in from a file outlives it, a stage set without one): the
                // line's own place, on the ground under it, as MODBOSS_AT_GROUND (every _SPOT line has one:
                // tools/check_encounters.py)
                floorY = ModBoss_FloorBelow(play, &pos, 300.0f);
                if (floorY > BGCHECK_Y_MIN) {
                    pos.y = floorY;
                }
            }
        }
        // (A boss's own line makes way first: refused, NULL, until the bosses here that give way are gone)
        boss = ModActor_Spawn(play, NULL, enc->actorId, &pos, yaw, enc->params,
                              ((enc->flags & MODBOSS_ENC_ALL_ROOMS) ? MOD_SPAWN_ALL_ROOMS : 0) |
                                 (ENC_BRINGS_BOSS(enc) ? MODBOSS_SPAWN_BOSS : 0));
        if (boss == NULL) {
            // Refused (making way, the actor table full, no memory): again next frame, for a while. A song's summon
            // given up is that playing's (the next is tried afresh); any other line's, the visit's
            if (++state->tries >= ENC_TRIES) {
                if (ENC_SUMMONED(enc)) {
                    state->due = false;
                    state->tries = 0;
                } else {
                    state->done = true;
                }
            }
            continue;
        }
        state->actor = boss;
        state->tries = 0;
        state->due = false;
        state->done = (enc->when == MODBOSS_ENC_ON_ENTER) || (enc->when == MODBOSS_ENC_NEAR);
        return;
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// Triggers (ModTrigger_*, ModBossTrigger_ForCutscene) are the trigger kit's, src/kit/mod_boss_trigger.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's row

void ModBossSpawn_OnSceneStart(PlayState* play) {
    // How Link came in: the game's respawnFlag is still there (Play_Init clears it once the actors are set up)
    gModBossEntry = ModBoss_EntryFrom(gSaveContext.respawnFlag);
    bzero(sEncState, sizeof(sEncState));
    sMakingWayFor = 0;
    sLeaving = NULL;
    sSongs = 0;
    sModSongs = 0;
    sSongSeen = 0xFF;
    sTalking = false;
    sTalkEnded = false;
    sInCs = false;
    sCsEnded = false;
}

void ModBossSpawn_OnCycleReset(void) {
    // SESSION goes with the cycle, and CYCLE too (the Song of Time clears it before the file is saved; a file loaded
    // or the moon's reload reads its own in after this)
    bzero(sSessionStage, sizeof(sSessionStage));
    bzero(sSessionFlags, sizeof(sSessionFlags));
    bzero(sSessionSpot, sizeof(sSessionSpot));
    bzero(sSessionSpotYaw, sizeof(sSessionSpotYaw));
    bzero(sSessionSpotSet, sizeof(sSessionSpotSet));
    bzero(gModBossSessionValue, sizeof(gModBossSessionValue));
    bzero(gSaveContext.save.saveInfo.modSave.bossStage, sizeof(gSaveContext.save.saveInfo.modSave.bossStage));
    bzero(gSaveContext.save.saveInfo.modSave.bossCycle, sizeof(gSaveContext.save.saveInfo.modSave.bossCycle));
    bzero(gSaveContext.save.saveInfo.modSave.bossStageMore, sizeof(gSaveContext.save.saveInfo.modSave.bossStageMore));
    bzero(gSaveContext.save.saveInfo.modSave.bossCycleMore, sizeof(gSaveContext.save.saveInfo.modSave.bossCycleMore));
    // And the place flags that last the cycle (ModFlag's SAVED kind: the save-flag registry's cycle rows), the same way
    bzero(&gSaveContext.save.saveInfo.modSave.placeFlags[MOD_PLACE_FLAGS_CYCLE_FIRST >> 3],
          sizeof(gSaveContext.save.saveInfo.modSave.placeFlags) - (MOD_PLACE_FLAGS_CYCLE_FIRST >> 3));
}

void ModBossSpawn_FrameInput(PlayState* play, Player* player, void* input) {
    ModBoss_NoteWhatLinkDoes(play, player);
}

void ModBossSpawn_FrameWorld(PlayState* play, Player* player) {
    ModBoss_SendOff(play);
    ModBoss_UpdateEncounters(play, player);
}
