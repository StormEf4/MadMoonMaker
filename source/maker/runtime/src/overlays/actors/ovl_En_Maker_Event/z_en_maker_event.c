/*
 * File: z_en_maker_event.c
 * Overlay: ovl_En_Maker_Event
 * Description: Mod - the Zelda maker's event: a dungeon's logic, read from its record in the maker's pool
 *
 * Made by tools/kit.py new-actor (--kind event) from tools/templates/event.c.in, its code the runtime's own
 * (maker/runtime/src/): a puzzle on the kit's general names (src/mod_event.h; docs/adding-things.md, "A puzzle or
 * event"), whatever it is its record (src/mod_maker.h, MOD_MAKER_TABLE_EVENTS), written by makerkit from a project, so a
 * new puzzle needs no compiler. Its params are its record's index.
 *
 * Unseen where its room puts it, it waits for its condition: its flags (all of them, or any one), a room's enemies all
 * beaten (the game's own clear of it) or those of a part of it, Link inside a box, any of them together, held for a time. Then its flag is set
 * or cleared (a switch flag a shutter, a chest or a torch of the game's reads, a maker flag a thing reads), with the
 * solved chime, and if it asks, a short look at a spot: a cutscene of the kit's director, begun only once one that
 * isn't a boss's can start (the side gate: never mid-fight) and Link can be held, the flag changed in its middle so
 * the look sees what it does; or a cutscene of the project's (En_Maker_Cutscene, spawned as it happens). Once, or every
 * time its condition comes to hold again. Its saved state is the maker's
 * flags: a once event that sets its flag is done whenever its flag is set.
 */

#include "z_en_maker_event.h"

// Both culling flags, always: an actor outside its culling volume doesn't update at all, so it would miss its
// condition (z_actor.c:2734-2741; 230e826). Unseen: no draw, so telekinesis and the gathering pass it by
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((EnMakerEvent*)thisx)

void EnMakerEvent_Init(Actor* thisx, PlayState* play);
void EnMakerEvent_Destroy(Actor* thisx, PlayState* play);
void EnMakerEvent_Update(Actor* thisx, PlayState* play);

void EnMakerEvent_Wait(EnMakerEvent* this, PlayState* play);
void EnMakerEvent_Ready(EnMakerEvent* this, PlayState* play);
void EnMakerEvent_Look(EnMakerEvent* this, PlayState* play);
void EnMakerEvent_Done(EnMakerEvent* this, PlayState* play);

// Its object is GAMEPLAY_KEEP, always loaded (an actor whose object isn't is killed every frame: 230e826)
ActorProfile En_Maker_Event_Profile = {
    /**/ ACTOR_EN_MAKER_EVENT,
    /**/ ACTORCAT_PROP,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnMakerEvent),
    /**/ EnMakerEvent_Init,
    /**/ EnMakerEvent_Destroy,
    /**/ EnMakerEvent_Update,
    /**/ NULL,
};

// The record's size, as makerkit writes it (maker/makerkit/parts/puzzles.py; maker/out/runtime.json's)
typedef char sModMakerEventRecSize[(sizeof(ModMakerEventRec) == 0x40) ? 1 : -1];

// Frames in a row its look must have been able to start before it begins (the way into the room over)
#define EN_MAKER_EVENT_SETTLE 10
// Its look: the camera this far back from the spot, toward Link, and this far up, easing in at this speed. Its flag
// changes on this frame of it (or halfway through a shorter one)
#define EN_MAKER_EVENT_LOOK_BACK 260.0f
#define EN_MAKER_EVENT_LOOK_UP 140.0f
#define EN_MAKER_EVENT_LOOK_EASE 0.2f
#define EN_MAKER_EVENT_LOOK_ACT 20
#define EN_MAKER_EVENT_EV_ACT 1

void EnMakerEvent_Init(Actor* thisx, PlayState* play) {
    EnMakerEvent* this = THIS;
    ModMakerEventRec* rec = &this->rec;
    s32 act;

    // A passive Init: it runs inside Actor_Spawn, in stopped time too, and Destroy runs after an Init that kills
    // itself. Nothing starts here: no cutscene, hold or claim (03abc77, 7d534bc)
    ModBossCam_Init(&this->cs.cam);
    // No project, or no such record: it isn't there
    if (!ModMaker_Record(MOD_MAKER_TABLE_EVENTS, this->actor.params, rec, sizeof(ModMakerEventRec))) {
        Actor_Kill(&this->actor);
        return;
    }
    // A record is the project's, never trusted: what's out of range is clamped or left out
    if (rec->flagCount > EN_MAKER_EVENT_FLAGS_MAX) {
        rec->flagCount = EN_MAKER_EVENT_FLAGS_MAX;
    }
    if (rec->room >= 32) {
        rec->when &= ~EN_MAKER_EVENT_WHEN_CLEARED;
    }
    if (rec->act > EN_MAKER_EVENT_ACT_CLEAR) {
        rec->act = EN_MAKER_EVENT_ACT_NONE;
    }
    if (rec->lookFrames < EN_MAKER_EVENT_LOOK_MIN) {
        rec->lookFrames = EN_MAKER_EVENT_LOOK_MIN;
    } else if (rec->lookFrames > EN_MAKER_EVENT_LOOK_MAX) {
        rec->lookFrames = EN_MAKER_EVENT_LOOK_MAX;
    }
    // Its look's cues: its flag changed (EN_MAKER_EVENT_LOOK_ACT in, or halfway through a short look), then its end
    act = (rec->lookFrames / 2 < EN_MAKER_EVENT_LOOK_ACT) ? (rec->lookFrames / 2) : EN_MAKER_EVENT_LOOK_ACT;
    this->cues[0].frame = act;
    this->cues[0].type = MODBOSSCUE_EVENT;
    this->cues[0].b = 0;
    this->cues[0].a = EN_MAKER_EVENT_EV_ACT;
    this->cues[1].frame = rec->lookFrames;
    this->cues[1].type = MODBOSSCUE_END;
    this->cues[1].b = 0;
    this->cues[1].a = 0;
    this->state = EN_MAKER_EVENT_STATE_WAIT;
    this->actionFunc = EnMakerEvent_Wait;
}

void EnMakerEvent_Destroy(Actor* thisx, PlayState* play) {
    EnMakerEvent* this = THIS;

    // Whatever it started ends here, and only what it started: safe in stopped time and while the scene is being taken
    // down (a883bc7, 518b83d). A room change mid-look lets Link go
    ModBossCs_End(&this->cs, play, &this->actor);
}

/**
 * Whether it's done for good: a once event that sets its flag, with its flag set (its saved state is that flag)
 */
static s32 EnMakerEvent_IsDone(EnMakerEvent* this, PlayState* play) {
    return !this->rec.every && (this->rec.act == EN_MAKER_EVENT_ACT_SET) && ModMaker_FlagGet(play, &this->rec.target);
}

static s32 EnMakerEvent_InBox(Vec3f* pos, Vec3s* min, Vec3s* max) {
    return (pos->x >= min->x) && (pos->x <= max->x) && (pos->y >= min->y) && (pos->y <= max->y) && (pos->z >= min->z) &&
           (pos->z <= max->z);
}

/**
 * Whether a foe's left of its box: one that's in it, or was put there
 */
static s32 EnMakerEvent_FoeLeft(EnMakerEvent* this, PlayState* play) {
    Actor* foe;

    for (foe = play->actorCtx.actorLists[ACTORCAT_ENEMY].first; foe != NULL; foe = foe->next) {
        // (one killed this frame is still in the list until the game's next walk over it)
        if ((foe->update != NULL) && (EnMakerEvent_InBox(&foe->world.pos, &this->rec.foesMin, &this->rec.foesMax) ||
                                      EnMakerEvent_InBox(&foe->home.pos, &this->rec.foesMin, &this->rec.foesMax))) {
            return true;
        }
    }
    return false;
}

/**
 * Whether its condition holds: everything its record asks, together
 */
static s32 EnMakerEvent_Holds(EnMakerEvent* this, PlayState* play) {
    ModMakerEventRec* rec = &this->rec;
    Player* player = GET_PLAYER(play);
    ModMakerFlag cleared;
    s32 set;
    s32 i;

    if (rec->when & EN_MAKER_EVENT_WHEN_FLAGS) {
        set = 0;
        for (i = 0; i < rec->flagCount; i++) {
            if (ModMaker_FlagGet(play, &rec->flags[i])) {
                set++;
            }
        }
        if (rec->any ? (set == 0) : (set < rec->flagCount)) {
            return false;
        }
    }
    if (rec->when & EN_MAKER_EVENT_WHEN_CLEARED) {
        // The game's own clear of the room (for the cycle, or since Link came into it), as its shutters ask
        cleared.kind = MOD_FLAG_CLEARED;
        cleared.pad = 0;
        cleared.id = rec->room;
        if (!ModMaker_FlagGet(play, &cleared)) {
            return false;
        }
    }
    if ((rec->when & EN_MAKER_EVENT_WHEN_INSIDE) &&
        !EnMakerEvent_InBox(&player->actor.world.pos, &rec->boxMin, &rec->boxMax)) {
        return false;
    }
    return !(rec->when & EN_MAKER_EVENT_WHEN_BEATEN) || !EnMakerEvent_FoeLeft(this, play);
}

/**
 * It happens: its flag set or cleared before anything can stop it (a game over, a room change), and the chime
 */
static void EnMakerEvent_Act(EnMakerEvent* this, PlayState* play) {
    ModMakerEventRec* rec = &this->rec;

    if (rec->act == EN_MAKER_EVENT_ACT_SET) {
        ModMaker_FlagPut(play, &rec->target, true);
    } else if (rec->act == EN_MAKER_EVENT_ACT_CLEAR) {
        ModMaker_FlagPut(play, &rec->target, false);
    }
    if (rec->chime) {
        Audio_PlaySfx(NA_SE_SY_CORRECT_CHIME);
    }
    // Its cutscene: the maker's film, an actor of its own that waits on the side gate and plays (an overlay can't call
    // another's code: it's spawned, its params its record's index)
    if ((rec->cutscene != 0) && !rec->look) {
        this->film = true;
    }
    this->times++;
}

/**
 * Over: once, it's done; every time, it waits for its condition to stop holding and come to hold again
 */
static void EnMakerEvent_Over(EnMakerEvent* this) {
    if (this->rec.every) {
        this->state = EN_MAKER_EVENT_STATE_WAIT;
        this->actionFunc = EnMakerEvent_Wait;
    } else {
        this->state = EN_MAKER_EVENT_STATE_DONE;
        this->actionFunc = EnMakerEvent_Done;
    }
}

/**
 * Waiting for its condition to hold (for `after` frames in a row). A once event whose flag is set (by it on an earlier
 * visit, or by anything else) is done
 */
void EnMakerEvent_Wait(EnMakerEvent* this, PlayState* play) {
    if (EnMakerEvent_IsDone(this, play)) {
        this->state = EN_MAKER_EVENT_STATE_DONE;
        this->actionFunc = EnMakerEvent_Done;
        return;
    }
    if (!EnMakerEvent_Holds(this, play)) {
        this->held = 0;
        this->spent = false;
        return;
    }
    if (this->spent) {
        return;
    }
    if (this->held < 0x7FFF) {
        this->held++;
    }
    if (this->held <= this->rec.after) {
        return;
    }
    this->spent = true;
    if (this->rec.look) {
        // Link waited for, never pulled off Epona or out of a vehicle for a cutscene (freeAfter -1)
        ModBossCsGate_Init(&this->gate, 0, -1);
        this->settled = 0;
        this->state = EN_MAKER_EVENT_STATE_LOOK;
        this->actionFunc = EnMakerEvent_Ready;
        return;
    }
    EnMakerEvent_Act(this, play);
    EnMakerEvent_Over(this);
}

/**
 * Its look begins on the frame both gates say so, once the side gate (no boss fight on, which ModBossCs_Begin doesn't
 * ask) has said so a few frames in a row: Link where a hold begins (e4fd13a: a cutscene on Epona crashed the game).
 * False changes nothing: asked again next frame
 */
void EnMakerEvent_Ready(EnMakerEvent* this, PlayState* play) {
    if (!ModEvent_CanStartCutscene(play)) {
        this->settled = 0;
        return;
    }
    if (this->settled < EN_MAKER_EVENT_SETTLE) {
        this->settled++;
        return;
    }
    if (!ModBossCsGate_Update(&this->gate, play, &this->cs.cam)) {
        return;
    }
    if (!ModBossCs_Begin(&this->cs, play, &this->actor, 0)) {
        return;
    }
    this->actionFunc = EnMakerEvent_Look;
}

/**
 * Its shot: the spot, from its side toward Link, back and up, eased into from where the camera was (6e2f4b1: a shot
 * placed from Link and the spot as they stand)
 */
static void EnMakerEvent_Shot(EnMakerEvent* this, PlayState* play) {
    Player* player = GET_PLAYER(play);
    Vec3f at;
    Vec3f eye;
    f32 dx;
    f32 dz;
    f32 d;

    at.x = this->rec.lookAt.x;
    at.y = this->rec.lookAt.y;
    at.z = this->rec.lookAt.z;
    dx = player->actor.world.pos.x - at.x;
    dz = player->actor.world.pos.z - at.z;
    d = sqrtf(SQ(dx) + SQ(dz));
    if (d < 1.0f) {
        dx = 0.0f;
        dz = 1.0f;
        d = 1.0f;
    }
    eye.x = at.x + dx / d * EN_MAKER_EVENT_LOOK_BACK;
    eye.y = at.y + EN_MAKER_EVENT_LOOK_UP;
    eye.z = at.z + dz / d * EN_MAKER_EVENT_LOOK_BACK;
    ModBossCam_Set(&this->cs.cam, &eye, &at, EN_MAKER_EVENT_LOOK_EASE);
}

void EnMakerEvent_Look(EnMakerEvent* this, PlayState* play) {
    s32 t = ModBossCs_Tick(&this->cs, play);

    if (t == 0) {
        return;
    }
    EnMakerEvent_Shot(this, play);
    switch (ModBossCs_Cues(&this->cs, play, &this->actor, this->cues, ARRAY_COUNT(this->cues))) {
        case EN_MAKER_EVENT_EV_ACT:
            EnMakerEvent_Act(this, play);
            break;

        case MODBOSSCS_DONE:
            ModBossCs_End(&this->cs, play, &this->actor);
            EnMakerEvent_Over(this);
            break;

        default:
            break;
    }
}

/**
 * Done for good: nothing left to do
 */
void EnMakerEvent_Done(EnMakerEvent* this, PlayState* play) {
}

void EnMakerEvent_Update(Actor* thisx, PlayState* play) {
    EnMakerEvent* this = THIS;

    // Everything it does runs from here, so a time stop freezes it all, its condition's count and its look's clock with
    // it (7d534bc; da47a91)
    this->actionFunc(this, play);
    // Its cutscene, spawned as it happens (the kit's spawn: asked again next frame when the game refuses it)
    if (this->film && (ModActor_Spawn(play, &this->actor, ACTOR_EN_MAKER_CUTSCENE, &this->actor.world.pos, 0,
                                      this->rec.cutscene - 1, MOD_SPAWN_NO_CULL) != NULL)) {
        this->film = false;
    }
    if (MODBOSSCS_IS_ON(&this->cs)) {
        ModBossCam_Update(&this->cs.cam, play);
    }
}
