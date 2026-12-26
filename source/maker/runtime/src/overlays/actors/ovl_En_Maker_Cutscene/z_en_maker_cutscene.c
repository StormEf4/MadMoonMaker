/*
 * File: z_en_maker_cutscene.c
 * Overlay: ovl_En_Maker_Cutscene
 * Description: Mod - the Zelda maker's cutscene: a maker's film, its clips read from its record in the maker's pool
 *
 * Made by tools/kit.py new-actor (--kind event) from tools/templates/event.c.in, its code the runtime's own
 * (maker/runtime/src/): a cutscene of the mod's that isn't a boss's, on the kit's general names (src/mod_event.h;
 * docs/boss-kit.md, "The rules every boss keeps": a cutscene of the mod's that isn't a boss's still runs on ModBossCs,
 * begun after the side gate), whatever it shows its record (z_en_maker_cutscene.h), written by makerkit from a
 * project's timeline, so a new film needs no compiler. Its params are its record's index.
 *
 * Unseen where it stands. It waits until a cutscene that isn't a boss's can start (the side gate: never mid-fight) and
 * Link can be held, then plays its clips on the director's clock: the camera's shots (its own eye and look, a move, an
 * orbit, the kit's rigs for a follow, a close look and a two-shot), words in boxes (the clock held while one it waits
 * for is up), Link walked, turned and acting by the kit's link-act pieces, the people it names moved through the cast
 * rows (mod_maker.h's ModMakerCast: their own update reads them), the screen faded and flashed by its own fill
 * (ModBossFlash), shaken and quaked by the kit, songs as the music arbiter's cues and sounds. Everything it does runs
 * from its update, so a time stop holds the whole film, its clock, its fades and its cast with it.
 */

#include "z_en_maker_cutscene.h"
#include "zelda_arena.h"
#include "assets/objects/gameplay_keep/gameplay_keep.h"
#include "mod_music.h"
// Link in a cutscene (his acts, a spot each frame, his turns) and the camera's zoom: overlay kits, compiled in here
#include "kit/mod_link_act.inc.c"
#include "kit/mod_boss_cam.inc.c"
#include "kit/mod_cs.inc.c"

// Both culling flags, always: an actor outside its culling volume doesn't update at all (z_actor.c:2734-2741; 230e826).
// Unseen: no draw
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((EnMakerCutscene*)thisx)

void EnMakerCutscene_Init(Actor* thisx, PlayState* play);
void EnMakerCutscene_Destroy(Actor* thisx, PlayState* play);
void EnMakerCutscene_Update(Actor* thisx, PlayState* play);

void EnMakerCutscene_Wait(EnMakerCutscene* this, PlayState* play);
void EnMakerCutscene_Play(EnMakerCutscene* this, PlayState* play);
void EnMakerCutscene_Ending(EnMakerCutscene* this, PlayState* play);
void EnMakerCutscene_Done(EnMakerCutscene* this, PlayState* play);

// Its object is GAMEPLAY_KEEP, always loaded (an actor whose object isn't is killed every frame: 230e826)
ActorProfile En_Maker_Cutscene_Profile = {
    /**/ ACTOR_EN_MAKER_CUTSCENE,
    /**/ ACTORCAT_PROP,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnMakerCutscene),
    /**/ EnMakerCutscene_Init,
    /**/ EnMakerCutscene_Destroy,
    /**/ EnMakerCutscene_Update,
    /**/ NULL,
};

// The records' sizes, as makerkit writes them (maker/makerkit/parts/cutscenes.py; maker/out/runtime.json's)
typedef char sModMakerCutsceneRecSize[(sizeof(ModMakerCutsceneRec) == 0x20) ? 1 : -1];
typedef char sModMakerClipRecSize[(sizeof(ModMakerClipRec) == 0x28) ? 1 : -1];
typedef char sModMakerPoseKeyRecSize[(sizeof(ModMakerPoseKeyRec) == 0x6C) ? 1 : -1];

// Frames in a row it must have been able to begin before it does (the way into the room over)
#define EN_MAKER_CUTSCENE_SETTLE 10
// Frames into the film before Start skips it
#define EN_MAKER_CUTSCENE_SKIP_AFTER 20
// How fast a gliding shot eases into place (a cut: 1)
#define EN_MAKER_CUTSCENE_GLIDE_SPEED 0.12f
// How long a glide eases in, in frames (0.88 to the 30th: 2% of the way left, then set)
#define EN_MAKER_CUTSCENE_GLIDE_FRAMES 30
// How fast the kit's rigs follow what they frame
#define EN_MAKER_CUTSCENE_RIG_SPEED 0.35f
// A two-shot's margin round the two
#define EN_MAKER_CUTSCENE_TWO_MARGIN 60.0f
// How high Link's eyes are over his feet, for a close look at him
#define EN_MAKER_CUTSCENE_LINK_EYES 40.0f

void EnMakerCutscene_Init(Actor* thisx, PlayState* play) {
    EnMakerCutscene* this = THIS;
    ModMakerCutsceneRec* rec = &this->rec;
    s32 n;
    s32 i;

    // A passive Init: it runs inside Actor_Spawn, in stopped time too, and Destroy runs after an Init that kills
    // itself. Nothing starts here: no cutscene, hold or claim (03abc77, 7d534bc)
    ModBossCam_Init(&this->cs.cam);
    this->clipCount = 0;
    // No project, or no such record: it isn't there
    if (!ModMaker_Record(MOD_MAKER_TABLE_CUTSCENES, this->actor.params, rec, sizeof(ModMakerCutsceneRec))) {
        Actor_Kill(&this->actor);
        return;
    }
    // A record is the project's, never trusted: what's out of range is clamped or left out
    if (rec->frames > EN_MAKER_CUTSCENE_FRAMES_MAX) {
        rec->frames = EN_MAKER_CUTSCENE_FRAMES_MAX;
    }
    if (rec->plays > EN_MAKER_CUTSCENE_PLAYS_DOOR) {
        rec->plays = EN_MAKER_CUTSCENE_PLAYS_EVENT;
    }
    n = (rec->clipCount > EN_MAKER_CUTSCENE_CLIPS) ? EN_MAKER_CUTSCENE_CLIPS : rec->clipCount;
    if (n <= 0) {
        n = 1;
    }
    this->block = ZeldaArena_Malloc(n * (sizeof(Vec3f) + sizeof(ModMakerClipRec) + sizeof(s16)));
    if (this->block == NULL) {
        Actor_Kill(&this->actor);
        return;
    }
    this->from = this->block;
    this->clips = (ModMakerClipRec*)(this->from + n);
    this->fromYaw = (s16*)(this->clips + n);
    bzero(this->block, n * (sizeof(Vec3f) + sizeof(ModMakerClipRec) + sizeof(s16)));
    for (i = 0; (i < n) && (i < rec->clipCount); i++) {
        ModMakerClipRec* clip = &this->clips[this->clipCount];

        if (!ModMaker_Record(MOD_MAKER_TABLE_CLIPS, rec->firstClip + i, clip, sizeof(ModMakerClipRec))) {
            break;
        }
        if ((clip->kind > EN_MAKER_CUTSCENE_SOUND) || (clip->start < 0)) {
            continue;
        }
        if (clip->frames < 0) {
            clip->frames = 0;
        }
        if ((clip->kind == EN_MAKER_CUTSCENE_ACTOR) && (clip->op == EN_MAKER_CUTSCENE_DO_ACT) &&
            (((u16)clip->a.x >> 8) != ((clip->who == EN_MAKER_CUTSCENE_LINK) ? EN_MAKER_CUTSCENE_LINK_ANIMS
                                                                              : EN_MAKER_CUTSCENE_PERSON_ANIMS))) {
            // An act's animation is Link's own (gameplay_keep) or a person's look's (its object): never anything else
            continue;
        }
        if ((clip->kind == EN_MAKER_CUTSCENE_ACTOR) &&
            ((clip->op == EN_MAKER_CUTSCENE_DO_POSE) || (clip->op == EN_MAKER_CUTSCENE_DO_PUPPET)) &&
            ((clip->a.x <= 0) || (clip->value + clip->a.x > rec->keyCount) ||
             (clip->value + clip->a.x > EN_MAKER_CUTSCENE_KEYS))) {
            continue;
        }
        this->clipCount++;
    }
    this->state = EN_MAKER_CUTSCENE_STATE_WAIT;
    this->actionFunc = EnMakerCutscene_Wait;
}

/**
 * Its cast given back: every row it took (the people stand where they were left, and go on with their own lives)
 */
static void EnMakerCutscene_FreeCast(EnMakerCutscene* this) {
    s32 i;
    s32 k;

    for (i = 0; i < this->clipCount; i++) {
        ModMakerCast* cast;

        if ((this->clips[i].kind != EN_MAKER_CUTSCENE_ACTOR) && (this->clips[i].kind != EN_MAKER_CUTSCENE_WORDS)) {
            continue;
        }
        for (k = 0; (k < MOD_MAKER_CAST) && ((cast = ModMaker_CastOf(this->clips[i].who)) != NULL); k++) {
            cast->person = -1;
            cast->walking = 0;
            cast->anim = NULL;
            cast->pose = NULL;
        }
    }
}

void EnMakerCutscene_Destroy(Actor* thisx, PlayState* play) {
    EnMakerCutscene* this = THIS;

    // Whatever it started ends here, and only what it started: safe in stopped time and while the scene is being taken
    // down (a883bc7, 518b83d). A room change mid-film lets Link go
    if (MODBOSSCS_IS_ON(&this->cs)) {
        EnMakerCutscene_FreeCast(this);
    }
    ModBossFlash_Stop(&this->flash, play);
    ModBossCs_End(&this->cs, play, &this->actor);
    if (this->block != NULL) {
        ZeldaArena_Free(this->block);
        this->block = NULL;
        this->clipCount = 0;
    }
}

/**
 * A person it names, as it stands in the room (NULL: not here, or not on view)
 */
static Actor* EnMakerCutscene_Person(PlayState* play, s32 who) {
    if (who < 0) {
        return NULL;
    }
    return ModActor_Find(play, ACTOR_EN_MAKER_PERSON, who);
}

/**
 * Whoever `who` is, as an actor: Link, a person of the room, or NULL
 */
static Actor* EnMakerCutscene_Who(PlayState* play, s32 who) {
    if (who == EN_MAKER_CUTSCENE_LINK) {
        return &GET_PLAYER(play)->actor;
    }
    return EnMakerCutscene_Person(play, who);
}

/**
 * Where `who` stands and the way it faces now: a person moved by the film is where its cast row says
 */
static s32 EnMakerCutscene_Where(PlayState* play, s32 who, Vec3f* pos, s16* yaw) {
    ModMakerCast* cast = (who >= 0) ? ModMaker_CastOf(who) : NULL;
    Actor* actor;

    if (cast != NULL) {
        *pos = cast->pos;
        *yaw = cast->yaw;
        return true;
    }
    actor = EnMakerCutscene_Who(play, who);
    if (actor == NULL) {
        return false;
    }
    *pos = actor->world.pos;
    *yaw = actor->shape.rot.y;
    return true;
}

/**
 * `who` put at `pos` facing `yaw` this frame: Link by the kit (held), a person through its cast row
 */
static void EnMakerCutscene_Put(PlayState* play, s32 who, Vec3f* pos, s16 yaw) {
    ModMakerCast* cast;

    if (who == EN_MAKER_CUTSCENE_LINK) {
        ModBoss_PlayerPlace(play, pos, yaw);
        return;
    }
    cast = ModMaker_CastOf(who);
    if (cast != NULL) {
        cast->pos = *pos;
        cast->yaw = yaw;
    }
}

/**
 * Its cast taken as it begins: a row for each person its clips move or give words to, where the person stands
 */
static void EnMakerCutscene_TakeCast(EnMakerCutscene* this, PlayState* play) {
    s32 i;
    s32 k;

    for (i = 0; i < this->clipCount; i++) {
        ModMakerClipRec* clip = &this->clips[i];
        Actor* person;

        if (((clip->kind != EN_MAKER_CUTSCENE_ACTOR) && (clip->kind != EN_MAKER_CUTSCENE_WORDS)) || (clip->who < 0) ||
            (ModMaker_CastOf(clip->who) != NULL)) {
            continue;
        }
        person = EnMakerCutscene_Person(play, clip->who);
        if (person == NULL) {
            continue;
        }
        for (k = 0; k < MOD_MAKER_CAST; k++) {
            if (gModMakerCast[k].person < 0) {
                gModMakerCast[k].person = clip->who;
                gModMakerCast[k].pos = person->world.pos;
                gModMakerCast[k].yaw = person->shape.rot.y;
                gModMakerCast[k].talking = false;
                gModMakerCast[k].walking = 0;
                gModMakerCast[k].anim = NULL;
                gModMakerCast[k].pose = NULL;
                break;
            }
        }
    }
}

/**
 * Whether it's done for good: a once film that has been seen
 */
static s32 EnMakerCutscene_Seen(EnMakerCutscene* this, PlayState* play) {
    return (this->rec.flags & EN_MAKER_CUTSCENE_ONCE) && ModMaker_FlagGet(play, &this->rec.seen);
}

/**
 * Waiting to begin: once the side gate (no boss fight on) has said so a few frames in a row and Link can be held. A
 * film seen already, or one for a door Link didn't come in by, is done at once
 */
void EnMakerCutscene_Wait(EnMakerCutscene* this, PlayState* play) {
    Player* player = GET_PLAYER(play);
    Vec3f door;
    s32 i;

    if (EnMakerCutscene_Seen(this, play)) {
        this->state = EN_MAKER_CUTSCENE_STATE_DONE;
        this->actionFunc = EnMakerCutscene_Done;
        return;
    }
    if ((this->rec.plays == EN_MAKER_CUTSCENE_PLAYS_DOOR) && !this->checked) {
        // Where Link is as the room comes in: through its door (he's still in the doorway), or by some other way
        this->checked = true;
        door.x = this->rec.door.x;
        door.y = this->rec.door.y;
        door.z = this->rec.door.z;
        if (Math_Vec3f_DistXZ(&player->actor.world.pos, &door) > this->rec.doorRadius) {
            this->state = EN_MAKER_CUTSCENE_STATE_DONE;
            this->actionFunc = EnMakerCutscene_Done;
            return;
        }
    }
    if (!ModEvent_CanStartCutscene(play)) {
        this->settled = 0;
        return;
    }
    if (this->settled == 0) {
        // Link waited for, never pulled off Epona or out of a vehicle for a cutscene (freeAfter -1)
        ModBossCsGate_Init(&this->gate, 0, -1);
    }
    if (this->settled < EN_MAKER_CUTSCENE_SETTLE) {
        this->settled++;
        return;
    }
    if (!ModBossCsGate_Update(&this->gate, play, &this->cs.cam)) {
        return;
    }
    if (!ModBossCs_Begin(&this->cs, play, &this->actor, 0)) {
        return;
    }
    if (this->rec.flags & EN_MAKER_CUTSCENE_ONCE) {
        ModMaker_FlagPut(play, &this->rec.seen, true);
    }
    EnMakerCutscene_TakeCast(this, play);
    this->times++;
    this->frame = 0;
    this->cover = 0;
    this->fov = 0;
    this->linkActed = false;
    for (i = 0; i < 1 + MOD_MAKER_CAST; i++) {
        this->posing[i] = -1;
        this->keys[i].clip = -1;
    }
    this->state = EN_MAKER_CUTSCENE_STATE_PLAY;
    this->actionFunc = EnMakerCutscene_Play;
}

/**
 * How far into a clip `local` frames is, eased: 0 at its start, 1 at its end (and after)
 */
static f32 EnMakerCutscene_Progress(ModMakerClipRec* clip, s32 local) {
    f32 p;

    if ((clip->frames <= 0) || (local >= clip->frames)) {
        return 1.0f;
    }
    p = (f32)local / clip->frames;
    switch (clip->ease) {
        case EN_MAKER_CUTSCENE_EASE_SMOOTH:
            return p * p * (3.0f - 2.0f * p);
        case EN_MAKER_CUTSCENE_EASE_OUT:
            return 1.0f - (1.0f - p) * (1.0f - p);
        case EN_MAKER_CUTSCENE_EASE_IN:
            return p * p;
        default:
            return p;
    }
}

static void EnMakerCutscene_Lerp(Vec3s* a, Vec3s* b, f32 p, Vec3f* out) {
    out->x = a->x + (b->x - a->x) * p;
    out->y = a->y + (b->y - a->y) * p;
    out->z = a->z + (b->z - a->z) * p;
}

static void EnMakerCutscene_ToF(Vec3s* v, Vec3f* out) {
    out->x = v->x;
    out->y = v->y;
    out->z = v->z;
}

/**
 * The shot of the camera clip on now (the latest begun: a shot holds until the next one)
 */
static void EnMakerCutscene_Camera(EnMakerCutscene* this, PlayState* play, ModMakerClipRec* clip, s32 local) {
    ModBossCam* cam = &this->cs.cam;
    f32 p = EnMakerCutscene_Progress(clip, local);
    // A glide eases in from the shot before over its first frames; after them, or in a cut, a shot of a spot is set
    // at once and a rig (following someone) keeps up with them
    s32 gliding = (clip->flag & EN_MAKER_CUTSCENE_GLIDE) && (local < EN_MAKER_CUTSCENE_GLIDE_FRAMES);
    f32 speed = gliding ? EN_MAKER_CUTSCENE_GLIDE_SPEED : 1.0f;
    f32 rig = gliding ? EN_MAKER_CUTSCENE_GLIDE_SPEED : ((local == 0) ? 1.0f : EN_MAKER_CUTSCENE_RIG_SPEED);
    Actor* who;
    Actor* other;
    Vec3f eye;
    Vec3f at;
    s16 yaw;

    if (clip->extra != this->fov) {
        this->fov = clip->extra;
        ModBossCam_Zoom(cam, (f32)clip->extra, (clip->flag & EN_MAKER_CUTSCENE_GLIDE) ? 0.1f : 1.0f);
    }
    switch (clip->op) {
        case EN_MAKER_CUTSCENE_SHOT_STILL:
            EnMakerCutscene_ToF(&clip->a, &eye);
            EnMakerCutscene_ToF(&clip->b, &at);
            ModBossCam_Set(cam, &eye, &at, speed);
            break;

        case EN_MAKER_CUTSCENE_SHOT_MOVE:
            EnMakerCutscene_Lerp(&clip->a, &clip->c, p, &eye);
            EnMakerCutscene_Lerp(&clip->b, &clip->d, p, &at);
            ModBossCam_Set(cam, &eye, &at, speed);
            break;

        case EN_MAKER_CUTSCENE_SHOT_ORBIT:
            // Its own clock's angle, not the camera's (which counts from the film's start)
            EnMakerCutscene_ToF(&clip->b, &at);
            yaw = (s16)(clip->value + (s32)(clip->c.x * p * (32768.0f / 180.0f)));
            eye.x = at.x + Math_SinS(yaw) * clip->a.x;
            eye.y = at.y + clip->a.y;
            eye.z = at.z + Math_CosS(yaw) * clip->a.x;
            ModBossCam_Set(cam, &eye, &at, speed);
            break;

        case EN_MAKER_CUTSCENE_SHOT_FOLLOW:
            who = EnMakerCutscene_Who(play, clip->who);
            if (who != NULL) {
                ModBossCam_Follow(cam, who, -(f32)clip->a.x, (f32)clip->a.z, (f32)clip->a.y, (f32)clip->b.y,
                                  rig);
            }
            break;

        case EN_MAKER_CUTSCENE_SHOT_FACE:
            who = EnMakerCutscene_Who(play, clip->who);
            if (who != NULL) {
                f32 eyes = (clip->who == EN_MAKER_CUTSCENE_LINK) ? EN_MAKER_CUTSCENE_LINK_EYES
                                                                 : (who->focus.pos.y - who->world.pos.y);

                ModBossCam_Follow(cam, who, (f32)clip->a.x, 0.0f, eyes + clip->a.y, eyes,
                                  rig);
            }
            break;

        case EN_MAKER_CUTSCENE_SHOT_TWO:
            who = EnMakerCutscene_Who(play, clip->who);
            other = EnMakerCutscene_Who(play, (s16)clip->value);
            if ((who != NULL) && (other != NULL) && (who != other)) {
                ModBossCam_TwoShot(cam, play, who, other, 0, EN_MAKER_CUTSCENE_TWO_MARGIN, (f32)clip->a.y,
                                   rig);
            }
            break;

        default:
            break;
    }
}

/**
 * A box of words, as its clip begins: the film runs on under it, and one it waits for holds the film at the clip's end
 * if it's still up then (EnMakerCutscene_Play)
 */
static void EnMakerCutscene_Words(EnMakerCutscene* this, PlayState* play, ModMakerClipRec* clip) {
    Actor* talker = (clip->who == EN_MAKER_CUTSCENE_NOBODY) ? NULL : EnMakerCutscene_Who(play, clip->who);
    ModMakerCast* cast;
    s32 i;

    for (i = 0; i < MOD_MAKER_CAST; i++) {
        gModMakerCast[i].talking = false;
    }
    cast = (clip->who >= 0) ? ModMaker_CastOf(clip->who) : NULL;
    if (cast != NULL) {
        cast->talking = true;
    }
    if (play->msgCtx.msgMode == MSGMODE_NONE) {
        Message_StartTextbox(play, clip->value, talker);
    } else {
        // A box still up (one the player hasn't closed yet) gives way to the next words
        Message_ContinueTextbox(play, clip->value);
    }
}

/**
 * An act as its clip begins: Link plays the animation by the kit (held), a person through its cast row (its look's
 * own, played afresh on its row's serial)
 */
static void EnMakerCutscene_Act(EnMakerCutscene* this, PlayState* play, ModMakerClipRec* clip) {
    void* anim = (void*)(((u32)(u16)clip->a.x << 16) | (u16)clip->a.y);
    ModMakerCast* cast;

    if (clip->who == EN_MAKER_CUTSCENE_LINK) {
        ModBoss_PlayerActEx(play, anim, clip->b.y / 100.0f, clip->a.z, clip->b.x,
                            (clip->flag & EN_MAKER_CUTSCENE_LOOP) ? ANIMMODE_LOOP : ANIMMODE_ONCE, -(f32)clip->b.z);
        this->linkActed = true;
        return;
    }
    cast = ModMaker_CastOf(clip->who);
    if (cast != NULL) {
        cast->walking = 0;
        cast->anim = anim;
        cast->animStart = clip->a.z;
        cast->animEnd = clip->b.x;
        cast->animSpeed = clip->b.y;
        cast->animBlend = clip->b.z;
        cast->animLoop = (clip->flag & EN_MAKER_CUTSCENE_LOOP) ? true : false;
        cast->animSerial++;
    }
}

/**
 * Whose place `who` has among the posed: Link's 0, a person's its cast row's, or -1 (not in the film)
 */
static s32 EnMakerCutscene_Slot(s32 who) {
    ModMakerCast* cast;

    if (who == EN_MAKER_CUTSCENE_LINK) {
        return 0;
    }
    cast = (who >= 0) ? ModMaker_CastOf(who) : NULL;
    return (cast != NULL) ? (1 + (cast - gModMakerCast)) : -1;
}

/**
 * The pose or puppet clip on each of them this frame: the latest begun wins; one ended lets go, unless it holds to the
 * film's end
 */
static void EnMakerCutscene_Posing(EnMakerCutscene* this) {
    s32 slot;
    s32 local;
    s32 i;

    for (i = 0; i < 1 + MOD_MAKER_CAST; i++) {
        this->posing[i] = -1;
    }
    for (i = 0; i < this->clipCount; i++) {
        ModMakerClipRec* clip = &this->clips[i];

        local = this->frame - clip->start;
        if ((clip->kind != EN_MAKER_CUTSCENE_ACTOR) ||
            ((clip->op != EN_MAKER_CUTSCENE_DO_POSE) && (clip->op != EN_MAKER_CUTSCENE_DO_PUPPET)) || (local < 0) ||
            ((local > clip->frames) && !(clip->flag & EN_MAKER_CUTSCENE_HOLD))) {
            continue;
        }
        slot = EnMakerCutscene_Slot(clip->who);
        if (slot >= 0) {
            this->posing[slot] = i;
        }
    }
}

static void EnMakerCutscene_ReadKey(EnMakerCutscene* this, ModMakerClipRec* clip, s32 k, ModMakerPoseKeyRec* out) {
    ModMaker_Record(MOD_MAKER_TABLE_POSE_KEYS, this->rec.firstKey + clip->value + k, out, sizeof(ModMakerPoseKeyRec));
}

/**
 * The keys of the clip on `slot` either side of now: read from the pool as the film goes on, never all at once
 */
static EnMakerCutsceneKeys* EnMakerCutscene_Keys(EnMakerCutscene* this, s32 slot) {
    EnMakerCutsceneKeys* keys = &this->keys[slot];
    ModMakerClipRec* clip = &this->clips[this->posing[slot]];
    s32 local = this->frame - clip->start;
    s32 last = clip->a.x - 1;

    if ((keys->clip != this->posing[slot]) || ((keys->key > 0) && (local < keys->from.frame))) {
        keys->clip = this->posing[slot];
        keys->key = 0;
        EnMakerCutscene_ReadKey(this, clip, 0, &keys->from);
        EnMakerCutscene_ReadKey(this, clip, MIN(1, last), &keys->to);
    }
    while ((keys->key < last) && (keys->to.frame <= local)) {
        keys->from = keys->to;
        keys->key++;
        if (keys->key < last) {
            EnMakerCutscene_ReadKey(this, clip, keys->key + 1, &keys->to);
        }
    }
    return keys;
}

static s16 EnMakerCutscene_LerpS(s16 a, s16 b, f32 p) {
    return a + (s32)((b - a) * p);
}

/**
 * The key on `slot` now: its clip's keys, eased between the two either side (before its first, the first; after its
 * last, the last), each angle of its bends the shorter way round
 */
static void EnMakerCutscene_KeyAt(EnMakerCutscene* this, s32 slot, ModMakerPoseKeyRec* out) {
    EnMakerCutsceneKeys* keys = EnMakerCutscene_Keys(this, slot);
    ModMakerClipRec* clip = &this->clips[this->posing[slot]];
    ModMakerPoseKeyRec* to = &keys->to;
    ModMakerClipRec ease;
    f32 p;
    s32 local = this->frame - clip->start;
    s32 j;

    if (local > clip->frames) {
        local = clip->frames;
    }
    *out = keys->from;
    if ((keys->key >= clip->a.x - 1) || (local <= out->frame) || (to->ease == EN_MAKER_CUTSCENE_EASE_STEP)) {
        return;
    }
    // (The camera's eases, on a clip of the keys' span)
    ease.frames = to->frame - out->frame;
    ease.ease = to->ease;
    p = EnMakerCutscene_Progress(&ease, local - out->frame);
    for (j = 0; j < MODPOSE_JOINTS; j++) {
        out->pose.bend[j].x += (s16)((s16)(to->pose.bend[j].x - out->pose.bend[j].x) * p);
        out->pose.bend[j].y += (s16)((s16)(to->pose.bend[j].y - out->pose.bend[j].y) * p);
        out->pose.bend[j].z += (s16)((s16)(to->pose.bend[j].z - out->pose.bend[j].z) * p);
    }
    out->pose.lift = EnMakerCutscene_LerpS(out->pose.lift, to->pose.lift, p);
    out->pose.straight = EnMakerCutscene_LerpS(out->pose.straight, to->pose.straight, p);
    out->pos.x = EnMakerCutscene_LerpS(out->pos.x, to->pos.x, p);
    out->pos.z = EnMakerCutscene_LerpS(out->pos.z, to->pos.z, p);
    out->yaw = EnMakerCutscene_LerpS(out->yaw, to->yaw, p);
    out->flip = EnMakerCutscene_LerpS(out->flip, to->flip, p);
}

/**
 * Where a moving pose (EN_MAKER_CUTSCENE_MOVES) has someone at a key: from where they stood and faced as it began
 */
static void EnMakerCutscene_Moved(ModMakerPoseKeyRec* key, Vec3f* from, s16 fromYaw, Vec3f* pos, s16* yaw) {
    pos->x = from->x + Math_CosS(fromYaw) * key->pos.x + Math_SinS(fromYaw) * key->pos.z;
    pos->y = from->y;
    pos->z = from->z - Math_SinS(fromYaw) * key->pos.x + Math_CosS(fromYaw) * key->pos.z;
    *yaw = (s16)(fromYaw + (s32)(key->yaw * (32768.0f / 180.0f)));
}

/**
 * This frame's poses, asked every frame they're wanted (the clock held too): Link's by the pose layer, each person's
 * through its cast row
 */
static void EnMakerCutscene_Poses(EnMakerCutscene* this, PlayState* play) {
    ModMakerPoseKeyRec key;
    s32 i;

    for (i = 0; i < 1 + MOD_MAKER_CAST; i++) {
        if (this->posing[i] >= 0) {
            EnMakerCutscene_KeyAt(this, i, &key);
            this->poses[i] = key.pose;
            // (Forward: the hips' x the other way round. Any number of turns: the angle comes round by itself)
            this->poses[i].bend[MODPOSE_HIPS].x -= (s16)(s32)(key.flip * (32768.0f / 180.0f));
        }
    }
    if (this->posing[0] >= 0) {
        ModPose_Link(play, &this->poses[0]);
    }
    for (i = 0; i < MOD_MAKER_CAST; i++) {
        if (gModMakerCast[i].person >= 0) {
            gModMakerCast[i].pose = (this->posing[1 + i] >= 0) ? &this->poses[1 + i] : NULL;
        }
    }
}

/**
 * A puppet clip `i` this frame: a doll held still on its idle's first frame, put where its picture has it; at the
 * clip's end it comes back to life where it stands
 */
static void EnMakerCutscene_Puppet(EnMakerCutscene* this, PlayState* play, s32 i, s32 local) {
    ModMakerClipRec* clip = &this->clips[i];
    s32 slot = EnMakerCutscene_Slot(clip->who);
    ModMakerCast* cast = (slot > 0) ? &gModMakerCast[slot - 1] : NULL;
    EnMakerCutsceneKeys* keys;
    Vec3f pos;

    if ((slot < 0) || (this->posing[slot] != i)) {
        return;
    }
    keys = EnMakerCutscene_Keys(this, slot);
    EnMakerCutscene_ToF(&keys->from.pos, &pos);
    EnMakerCutscene_Put(play, clip->who, &pos, keys->from.yaw);
    if (cast != NULL) {
        cast->anim = NULL;
        cast->walking = (local < clip->frames) ? MOD_MAKER_CAST_DOLL : 0;
    } else if (local == 0) {
        ModBoss_PlayerActEx(play, &gPlayerAnim_link_normal_wait, 0.0f, 0.0f, 0.0f, ANIMMODE_ONCE, 0.0f);
        this->linkActed = true;
    } else if (local == clip->frames) {
        ModBoss_PlayerActEx(play, &gPlayerAnim_link_normal_wait, 1.0f, 0.0f, -1.0f, ANIMMODE_LOOP, -5.0f);
        this->linkActed = false;
    }
}

/**
 * A moving pose clip `i` this frame: whoever it's on put where its keys have them
 */
static void EnMakerCutscene_Moves(EnMakerCutscene* this, PlayState* play, s32 i) {
    ModMakerClipRec* clip = &this->clips[i];
    s32 slot = EnMakerCutscene_Slot(clip->who);
    ModMakerPoseKeyRec key;
    Vec3f pos;
    s16 yaw;

    if ((slot >= 0) && (this->posing[slot] == i)) {
        EnMakerCutscene_KeyAt(this, slot, &key);
        EnMakerCutscene_Moved(&key, &this->from[i], this->fromYaw[i], &pos, &yaw);
        EnMakerCutscene_Put(play, clip->who, &pos, yaw);
    }
}

/**
 * Link or a person doing an actor clip's part this frame (`local` frames into it)
 */
static void EnMakerCutscene_Actor(EnMakerCutscene* this, PlayState* play, s32 i, s32 local) {
    ModMakerClipRec* clip = &this->clips[i];
    ModMakerCast* cast;
    f32 p = EnMakerCutscene_Progress(clip, local);
    Vec3f pos;
    Vec3f to;
    s16 yaw;
    s16 aim;
    s32 link = (clip->who == EN_MAKER_CUTSCENE_LINK);

    if (local == 0) {
        // Where it stands as its clip begins: a walk and a turn go from there
        if (!EnMakerCutscene_Where(play, clip->who, &this->from[i], &this->fromYaw[i])) {
            return;
        }
        if (link && (clip->op == EN_MAKER_CUTSCENE_DO_WALK)) {
            ModBoss_PlayerActEx(play,
                                (clip->flag & EN_MAKER_CUTSCENE_RUN) ? &gPlayerAnim_link_normal_run
                                                                     : &gPlayerAnim_link_normal_walk,
                                1.0f, 0.0f, -1.0f, ANIMMODE_LOOP, -5.0f);
            this->linkActed = false;
        }
        if (clip->op == EN_MAKER_CUTSCENE_DO_ACT) {
            EnMakerCutscene_Act(this, play, clip);
        }
    } else if (!EnMakerCutscene_Where(play, clip->who, &pos, &yaw)) {
        return;
    }
    switch (clip->op) {
        case EN_MAKER_CUTSCENE_DO_WALK:
            EnMakerCutscene_ToF(&clip->a, &to);
            pos.x = this->from[i].x + (to.x - this->from[i].x) * p;
            pos.y = this->from[i].y + (to.y - this->from[i].y) * p;
            pos.z = this->from[i].z + (to.z - this->from[i].z) * p;
            aim = (Math_Vec3f_DistXZ(&this->from[i], &to) > 1.0f) ? Math_Vec3f_Yaw(&this->from[i], &to)
                                                                 : this->fromYaw[i];
            EnMakerCutscene_Put(play, clip->who, &pos, aim);
            if (link && (local == clip->frames) && !this->linkActed) {
                // There: he stands
                ModBoss_PlayerActEx(play, &gPlayerAnim_link_normal_wait, 1.0f, 0.0f, -1.0f, ANIMMODE_LOOP, -5.0f);
            }
            if (!link && ((cast = ModMaker_CastOf(clip->who)) != NULL)) {
                // A person walks with its look's walk (or run) until it's there, then stands (or acts again)
                cast->walking = (local < clip->frames)
                                    ? ((clip->flag & EN_MAKER_CUTSCENE_RUN) ? MOD_MAKER_CAST_RUN : MOD_MAKER_CAST_WALK)
                                    : 0;
                if (local == 0) {
                    cast->anim = NULL;
                }
            }
            break;

        case EN_MAKER_CUTSCENE_DO_TURN:
        case EN_MAKER_CUTSCENE_DO_FACE:
            if (clip->op == EN_MAKER_CUTSCENE_DO_TURN) {
                aim = (s16)clip->value;
            } else if (clip->flag & EN_MAKER_CUTSCENE_SPOT) {
                EnMakerCutscene_ToF(&clip->a, &to);
                aim = Math_Vec3f_Yaw(&this->from[i], &to);
            } else if (EnMakerCutscene_Where(play, (s16)clip->value, &to, &yaw)) {
                aim = Math_Vec3f_Yaw(&this->from[i], &to);
            } else {
                aim = this->fromYaw[i];
            }
            yaw = (s16)(this->fromYaw[i] + (s32)((s16)(aim - this->fromYaw[i]) * p));
            if (local == 0) {
                pos = this->from[i];
            }
            EnMakerCutscene_Put(play, clip->who, &pos, yaw);
            break;

        case EN_MAKER_CUTSCENE_DO_PLACE:
            EnMakerCutscene_ToF(&clip->a, &to);
            EnMakerCutscene_Put(play, clip->who, &to, (s16)clip->value);
            break;

        case EN_MAKER_CUTSCENE_DO_PUPPET:
            EnMakerCutscene_Puppet(this, play, i, local);
            break;

        case EN_MAKER_CUTSCENE_DO_POSE:
            if (clip->flag & EN_MAKER_CUTSCENE_MOVES) {
                EnMakerCutscene_Moves(this, play, i);
            }
            break;

        default:
            // An act: its animation plays by itself, and it stays where it is
            break;
    }
}

/**
 * A screen clip as it begins (a shake, a quake), and the screen's fill this frame: a fade or a flash on, or the cover a
 * finished fade-out left
 */
static void EnMakerCutscene_Screen(EnMakerCutscene* this, PlayState* play, ModMakerClipRec* clip, s32 local,
                                   s16* alpha, u8* rgb) {
    f32 p = EnMakerCutscene_Progress(clip, local);
    f32 decay;
    s16 a = -1;

    switch (clip->op) {
        case EN_MAKER_CUTSCENE_FADE_OUT:
            a = 255 * p;
            if (local >= clip->frames) {
                this->cover = 255;
                this->coverRgb[0] = clip->rgb[0];
                this->coverRgb[1] = clip->rgb[1];
                this->coverRgb[2] = clip->rgb[2];
            }
            break;

        case EN_MAKER_CUTSCENE_FADE_IN:
            this->cover = 0;
            if (local < clip->frames) {
                a = 255 * (1.0f - p);
            }
            break;

        case EN_MAKER_CUTSCENE_FLASH:
            if (local < clip->frames) {
                a = 255 * (1.0f - p);
            }
            break;

        case EN_MAKER_CUTSCENE_SHAKE:
            if (local == 0) {
                decay = (clip->frames > 0) ? (3.0f / clip->frames) : 1.0f;
                ModBossCam_Shake(&this->cs.cam, (f32)clip->value, CLAMP(decay, 0.01f, 1.0f));
            }
            break;

        case EN_MAKER_CUTSCENE_QUAKE:
            if (local == 0) {
                ModBoss_Quake(&this->actor, play, clip->value, clip->frames);
            }
            break;

        default:
            break;
    }
    if (a > *alpha) {
        *alpha = a;
        rgb[0] = clip->rgb[0];
        rgb[1] = clip->rgb[1];
        rgb[2] = clip->rgb[2];
    }
}

/**
 * A sound clip as it begins: a song (a cue of the music arbiter's, left to the scene after), the music hushed, a sound
 */
static void EnMakerCutscene_Sound(EnMakerCutscene* this, PlayState* play, ModMakerClipRec* clip) {
    u8 fade = (clip->frames > 255) ? 255 : clip->frames;

    switch (clip->op) {
        case EN_MAKER_CUTSCENE_MUSIC:
            ModMusic_PlayFade(MODMUSIC_OWNER_CUE, clip->value, fade);
            break;

        case EN_MAKER_CUTSCENE_SILENCE:
            ModMusic_FadeOut(NA_BGM_DISABLED, fade);
            break;

        case EN_MAKER_CUTSCENE_SFX:
            Audio_PlaySfx(clip->value);
            break;

        default:
            break;
    }
}

/**
 * The screen's fill kept on every frame it's wanted, the clock held too (the kit takes off a fill its owner didn't
 * ask for that frame)
 */
static void EnMakerCutscene_Fill(EnMakerCutscene* this, PlayState* play, s16 alpha, u8* rgb) {
    if (alpha > 0) {
        ModBossFlash_Set(&this->flash, play, rgb[0], rgb[1], rgb[2], alpha);
    } else if (this->flash.on) {
        ModBossFlash_Stop(&this->flash, play);
    }
}

/**
 * Over: its camera ends and Link is let go, its cast given back, its fill off
 */
static void EnMakerCutscene_Finish(EnMakerCutscene* this, PlayState* play) {
    EnMakerCutscene_FreeCast(this);
    ModBossFlash_Stop(&this->flash, play);
    ModBossCs_End(&this->cs, play, &this->actor);
    this->state = EN_MAKER_CUTSCENE_STATE_DONE;
    this->actionFunc = EnMakerCutscene_Done;
}

/**
 * Skipped: everyone its clips still had to move is put where they'd have ended, a frame for the people to take it,
 * then it's over
 */
static void EnMakerCutscene_Skip(EnMakerCutscene* this, PlayState* play) {
    ModMakerPoseKeyRec key;
    s32 i;
    Vec3f to;
    s16 yaw;

    for (i = 0; i < this->clipCount; i++) {
        ModMakerClipRec* clip = &this->clips[i];

        if ((clip->kind != EN_MAKER_CUTSCENE_ACTOR) || (clip->start + clip->frames < this->frame)) {
            continue;
        }
        if (clip->op == EN_MAKER_CUTSCENE_DO_PUPPET) {
            // Where its last picture has it
            EnMakerCutscene_ReadKey(this, clip, clip->a.x - 1, &key);
            EnMakerCutscene_ToF(&key.pos, &to);
            EnMakerCutscene_Put(play, clip->who, &to, key.yaw);
            continue;
        }
        if ((clip->op == EN_MAKER_CUTSCENE_DO_POSE) && (clip->flag & EN_MAKER_CUTSCENE_MOVES)) {
            // Where its last key does, from where they stood as it began (or stand now, if it hasn't)
            if ((clip->start >= this->frame) &&
                !EnMakerCutscene_Where(play, clip->who, &this->from[i], &this->fromYaw[i])) {
                continue;
            }
            EnMakerCutscene_ReadKey(this, clip, clip->a.x - 1, &key);
            EnMakerCutscene_Moved(&key, &this->from[i], this->fromYaw[i], &to, &yaw);
            EnMakerCutscene_Put(play, clip->who, &to, yaw);
            continue;
        }
        if ((clip->op != EN_MAKER_CUTSCENE_DO_WALK) && (clip->op != EN_MAKER_CUTSCENE_DO_PLACE)) {
            continue;
        }
        EnMakerCutscene_ToF(&clip->a, &to);
        EnMakerCutscene_Put(play, clip->who,
                            &to, (clip->op == EN_MAKER_CUTSCENE_DO_PLACE) ? (s16)clip->value : this->fromYaw[i]);
    }
    if (Message_GetState(&play->msgCtx) != TEXT_STATE_NONE) {
        Message_CloseTextbox(play);
    }
    this->skipped = true;
    this->actionFunc = EnMakerCutscene_Ending;
}

void EnMakerCutscene_Play(EnMakerCutscene* this, PlayState* play) {
    s32 t = ModBossCs_Tick(&this->cs, play);
    s16 alpha = 0;
    u8 rgb[3];
    s32 camera = -1;
    s32 local;
    s32 i;

    rgb[0] = this->coverRgb[0];
    rgb[1] = this->coverRgb[1];
    rgb[2] = this->coverRgb[2];
    if (t == 0) {
        // A box it waits for is up: the clock holds, and so does the screen, and every pose
        EnMakerCutscene_Fill(this, play, this->cover, rgb);
        EnMakerCutscene_Poses(this, play);
        return;
    }
    this->frame = t - 1;
    if ((this->rec.flags & EN_MAKER_CUTSCENE_SKIP) && ModBossCs_Skip(&this->cs, play, EN_MAKER_CUTSCENE_SKIP_AFTER)) {
        EnMakerCutscene_Skip(this, play);
        return;
    }
    alpha = this->cover;
    EnMakerCutscene_Posing(this);
    for (i = 0; i < this->clipCount; i++) {
        ModMakerClipRec* clip = &this->clips[i];

        local = this->frame - clip->start;
        if (local < 0) {
            continue;
        }
        switch (clip->kind) {
            case EN_MAKER_CUTSCENE_CAMERA:
                // The latest begun holds the camera
                if ((camera < 0) || (clip->start >= this->clips[camera].start)) {
                    camera = i;
                }
                break;

            case EN_MAKER_CUTSCENE_WORDS:
                if (local == 0) {
                    EnMakerCutscene_Words(this, play, clip);
                }
                if ((clip->flag & EN_MAKER_CUTSCENE_WAIT) && (local == clip->frames) &&
                    (play->msgCtx.msgMode != MSGMODE_NONE)) {
                    // Its end, and its box still up: the clock holds till the player closes it (the kit's wait, so
                    // the cutscene's end closes it too)
                    this->cs.textWaiting = true;
                }
                break;

            case EN_MAKER_CUTSCENE_ACTOR:
                if (local <= clip->frames) {
                    EnMakerCutscene_Actor(this, play, i, local);
                }
                break;

            case EN_MAKER_CUTSCENE_SCREEN:
                if (local <= clip->frames) {
                    EnMakerCutscene_Screen(this, play, clip, local, &alpha, rgb);
                }
                break;

            case EN_MAKER_CUTSCENE_SOUND:
                if (local == 0) {
                    EnMakerCutscene_Sound(this, play, clip);
                }
                break;

            default:
                break;
        }
    }
    if (camera >= 0) {
        EnMakerCutscene_Camera(this, play, &this->clips[camera], this->frame - this->clips[camera].start);
    }
    EnMakerCutscene_Poses(this, play);
    if (this->cover > alpha) {
        alpha = this->cover;
    }
    EnMakerCutscene_Fill(this, play, alpha, rgb);
    if ((this->frame >= this->rec.frames) && !this->cs.textWaiting) {
        EnMakerCutscene_Finish(this, play);
    }
}

/**
 * The frame after a skip: the people have taken their last places from the cast rows
 */
void EnMakerCutscene_Ending(EnMakerCutscene* this, PlayState* play) {
    EnMakerCutscene_Finish(this, play);
}

/**
 * Played, or not to play this visit: nothing left to do (an event spawns another for its next time)
 */
void EnMakerCutscene_Done(EnMakerCutscene* this, PlayState* play) {
}

void EnMakerCutscene_Update(Actor* thisx, PlayState* play) {
    EnMakerCutscene* this = THIS;

    // Everything it does runs from here, so a time stop freezes it all, its clock, its fades and its cast with it
    // (7d534bc; da47a91)
    this->actionFunc(this, play);
    if (MODBOSSCS_IS_ON(&this->cs)) {
        ModBossCam_Update(&this->cs.cam, play);
    }
}
