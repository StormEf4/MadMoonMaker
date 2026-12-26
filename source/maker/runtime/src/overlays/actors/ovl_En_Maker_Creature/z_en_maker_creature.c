/*
 * File: z_en_maker_creature.c
 * Overlay: ovl_En_Maker_Creature
 * Description: Mod - the Zelda maker's creature: an enemy drawn as any of the games' models, its health, moves, armour
 * and attacks read from its records in the maker's pool (z_en_maker_creature.h; maker/README.md, "Creatures")
 *
 * Started by tools/kit.py new-actor (--kind enemy) from tools/templates/enemy.c.in, and built on it: it waits (stands,
 * wanders, walks its beat or lies buried) until it notices Link, goes after him on the kit's steering as its record
 * says (a guard has him held instead, and sends him back where he came into the scene), plays its
 * cards (the maker's fighting kit: a tell, the blow, an opening), reads blows on it into its health if its armour lets
 * them, is stunned, burnt, frozen or lit with the game's own effects, flinches, and dies the game's way with a drop.
 * Each rule of the template's it keeps is commented with the commit that paid for it.
 *
 * A bad project never crashes the game: its records are read once, at Init, and every number clamped; no record, and
 * it isn't there.
 */

#include "z_en_maker_creature.h"
#include "mod_actor.h"
#include "mod_hold.h"
#include "mod_scene.h"
#include "kit/mod_enemy.inc.c"
#include "kit/mod_boss_status.inc.c"
// Its body and its cards (the maker's fighting kit, which includes the boss kit's pieces they play)
#include "kit/maker_fight.inc.c"

// Both culling flags, always: an actor culled doesn't update at all (z_actor.c:2734-2741; 230e826)
#define FLAGS                                                                                  \
    (ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_HOSTILE | ACTOR_FLAG_UPDATE_CULLING_DISABLED | \
     ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((EnMakerCreature*)thisx)

void EnMakerCreature_Init(Actor* thisx, PlayState* play);
void EnMakerCreature_Destroy(Actor* thisx, PlayState* play);
void EnMakerCreature_Update(Actor* thisx, PlayState* play);
void EnMakerCreature_Draw(Actor* thisx, PlayState* play);

void EnMakerCreature_Idle(EnMakerCreature* this, PlayState* play);
void EnMakerCreature_Hunt(EnMakerCreature* this, PlayState* play);
void EnMakerCreature_Flinch(EnMakerCreature* this, PlayState* play);
void EnMakerCreature_Return(EnMakerCreature* this, PlayState* play);
void EnMakerCreature_Dying(EnMakerCreature* this, PlayState* play);
void EnMakerCreature_Caught(EnMakerCreature* this, PlayState* play);

// ACTORCAT_ENEMY: the last one of Link's room to go clears the room (its shutters open). Its object is GAMEPLAY_KEEP,
// always loaded (230e826): its body's is taken as its own once it's in (the maker's models)
ActorProfile En_Maker_Creature_Profile = {
    /**/ ACTOR_EN_MAKER_CREATURE,
    /**/ ACTORCAT_ENEMY,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnMakerCreature),
    /**/ EnMakerCreature_Init,
    /**/ EnMakerCreature_Destroy,
    /**/ EnMakerCreature_Update,
    /**/ EnMakerCreature_Draw,
};

#define CREATURE_FOV 0x5000        // It notices Link this far either side of where it faces...
#define CREATURE_NEAR 120.0f       // ...or anywhere, this near
#define CREATURE_LOSE_FRAMES 120   // Out of its sight this long, and it goes home
#define CREATURE_FIRST_WAIT 20     // Frames from noticing him to its first attack
#define CREATURE_HOP 7.0f
#define CREATURE_DYING_FRAMES 26   // Its death's pose, before it goes
#define CREATURE_LOOK_FRAMES 40    // A look round at each point of its beat
#define CREATURE_BEAT_GIVE_UP 400  // Frames on the way to a point before it makes for the next (something's in its way)
#define CREATURE_GUARD_FOV 0x1C00  // A guard sees less: this far either side of where it faces, and hears him...
#define CREATURE_GUARD_NEAR 40.0f  // ...this near
#define CREATURE_GUARD_UP 100.0f   // ...and nobody this far over or under it
#define CREATURE_GUARD_CALM 90     // Frames from its room's coming in that a guard notices nobody
#define CREATURE_CAUGHT_FRAMES 34  // Link held, before the scene goes

typedef char sEnMakerCreatureRecSize[(sizeof(ModMakerCreatureRec) == 0x28) ? 1 : -1];

// Its body: blows on it (the kit reads them), and Link and others bump into it. One cylinder: a pack of enemies shares
// the frame's collider slots (the game takes 50 AT, 60 AC and 50 OC colliders a frame and drops the rest silently)
static ColliderCylinderInit sCylinderInit = {
    {
        COL_MATERIAL_HIT0,
        AT_NONE,
        AC_ON | AC_TYPE_PLAYER,
        OC1_ON | OC1_TYPE_ALL,
        OC2_TYPE_1,
        COLSHAPE_CYLINDER,
    },
    {
        ELEM_MATERIAL_UNK0,
        { 0x00000000, 0x00, 0x00 },
        { MOD_AC_DMGFLAGS, 0x00, 0x00 },
        ATELEM_NONE,
        ACELEM_ON,
        OCELEM_ON,
    },
    { 20, 40, 0, { 0, 0, 0 } },
};

// Its touch, as data (the kit's ModStrike lands it the way the game would in Link's situation); its damage its record's
static ModHit sTouchHit = { 0x08, MOD_REACT_HOP, 0, 5.0f, 0.0f, 0.0f, MOD_GUARDFX_NONE };

static void EnMakerCreature_SetAction(EnMakerCreature* this, EnMakerCreatureActionFunc action, s32 state) {
    this->actionFunc = action;
    this->stateTimer = 0;
    this->state = state;
}

/**
 * Its record and its cards, read once and made safe. False when it has none
 */
static s32 EnMakerCreature_ReadRecord(EnMakerCreature* this) {
    ModMakerCreatureRec* rec = &this->rec;
    s32 n = 0;
    s32 i;

    if (!ModMaker_Record(MOD_MAKER_TABLE_CREATURES, this->actor.params, rec, sizeof(ModMakerCreatureRec))) {
        return false;
    }
    rec->scale = ModMakerFight_Clamp(rec->scale, 10, 500);
    rec->health = ModMakerFight_Clamp(rec->health, 1, 200);
    rec->idle = (rec->idle < CREATURE_IDLES) ? rec->idle : CREATURE_IDLE_STAND;
    rec->move = (rec->move <= MOD_STEER_FLEE) ? rec->move : MOD_STEER_CHASE;
    rec->speed = ModMakerFight_Clamp(rec->speed, 0, 120);
    rec->notice = ModMakerFight_Clamp(rec->notice, 50, 2000);
    rec->idleRange = ModMakerFight_Clamp(rec->idleRange, 40, 800);
    rec->pause = CLAMP_MIN(rec->pause, 5);
    for (i = 0; (i < rec->cardCount) && (i < CREATURE_CARDS); i++) {
        if (ModMakerFight_ReadCard(&this->cards[n], rec->firstCard + i)) {
            this->lines[n].id = n;
            this->lines[n].weight = this->cards[n].weight;
            this->lines[n].minDist = this->cards[n].near;
            this->lines[n].maxDist = this->cards[n].far;
            n++;
        }
    }
    rec->cardCount = n;
    return true;
}

void EnMakerCreature_Init(Actor* thisx, PlayState* play) {
    EnMakerCreature* this = THIS;
    f32 size;

    // No project, or no such record: it isn't there. Killed before anything's begun
    if (!EnMakerCreature_ReadRecord(this)) {
        Actor_Kill(&this->actor);
        return;
    }
    // A passive Init: it runs inside Actor_Spawn, even in stopped time, and Destroy runs after an Init that
    // kills itself: nothing starts here (03abc77; 7d534bc)
    size = this->rec.scale / 100.0f;
    ModMakerFight_Init(&this->f, play, &this->actor, this->rec.body, size, this->cards);
    this->f.tough = this->rec.tough;
    Actor_SetScale(&this->actor, MAKER_MODEL_UNIT * size);
    ActorShape_Init(&this->actor.shape, 0.0f, ActorShadow_DrawCircle,
                    CLAMP_MAX(this->f.radius, 90.0f) * 0.015f / this->actor.scale.x);
    this->actor.gravity = -2.0f;
    this->f.steer.gravity = -2.0f;
    this->actor.colChkInfo.mass = (this->rec.speed == 0) ? MASS_IMMOVABLE : MASS_HEAVY;
    this->actor.colChkInfo.damageTable = &gModDamageTable;
    Collider_InitAndSetCylinder(play, &this->collider, &this->actor, &sCylinderInit);
    this->collider.dim.radius = CLAMP_MIN(this->f.radius, 10.0f);
    this->collider.dim.height = CLAMP_MIN(this->f.height, 20.0f);
    // Its body for the Postman's revolver, which aims at colChkInfo's cylinder, not at colliders
    ModHurt_SetBody(&this->actor, this->collider.dim.radius, this->collider.dim.height, 0);
    // An enemy's health: damage, not blows, and its killing blow never held back for a boss's cutscene
    ModHealth_InitEnemy(&this->hp, this->rec.health);
    ModStatus_Init(&this->status);
    this->status.size = CLAMP(this->f.height / 110.0f, 0.2f, 1.5f);
    ModAttacks_Init(&this->attacks, CREATURE_FIRST_WAIT);
    this->parts[0] = this->parts[1] = this->roam = this->actor.world.pos;
    this->step = 1;
    this->calm = CREATURE_GUARD_CALM;
    if (this->rec.flags & CREATURE_LENS) {
        ModEnemy_SetHidden(&this->actor, true);
    }
    if (this->rec.idle == CREATURE_IDLE_BURIED) {
        this->f.body.hidden = true;
        this->actor.flags &= ~ACTOR_FLAG_ATTENTION_ENABLED;
    }
    EnMakerCreature_SetAction(this, EnMakerCreature_Idle, CREATURE_STATE_IDLE);
    // Killed before, and its flag still set: it isn't there. Last, so its Destroy finds it set up like any other
    if ((this->rec.beaten.kind != MOD_FLAG_NONE) && ModMaker_FlagGet(play, &this->rec.beaten)) {
        Actor_Kill(&this->actor);
    }
}

void EnMakerCreature_Destroy(Actor* thisx, PlayState* play) {
    EnMakerCreature* this = THIS;

    if (this->actionFunc == NULL) {
        return; // Killed at its Init: nothing was begun
    }
    // Its hold on Link let go, its adds gone with it, its models given back
    ModMakerFight_Destroy(&this->f, play, &this->actor);
    Collider_DestroyCylinder(play, &this->collider);
}

// Moving between its attacks, as its record says
static void EnMakerCreature_Go(EnMakerCreature* this, PlayState* play) {
    s32 move = (this->rec.speed == 0) ? MOD_STEER_STAND : this->rec.move;

    ModSteer_Set(&this->f.steer, move, this->rec.speed / 10.0f);
    this->f.steer.nearDist = (move == MOD_STEER_CHASE) ? this->f.radius + 15.0f : 160.0f;
    this->f.steer.farDist = 300.0f;
    ModMakerBody_Pose(&this->f.body, play, (move == MOD_STEER_STAND) ? MAKER_POSE_STAND : MAKER_POSE_WALK, 0, true);
}

/**
 * After Link from now on
 */
static void EnMakerCreature_StartHunt(EnMakerCreature* this, PlayState* play) {
    ModMakerFight_Start(&this->f, play, this->rec.cardCount);
    EnMakerCreature_Go(this, play);
    this->lost = 0;
    EnMakerCreature_SetAction(this, EnMakerCreature_Hunt, CREATURE_STATE_HUNT);
}

/**
 * Whether it notices Link now (the enemy kit's: before it and in sight, not hidden from it; or close by), asked every
 * third frame: it's a line through the scene's collision. Then it goes for him, with a cry
 */
static s32 EnMakerCreature_Notice(EnMakerCreature* this, PlayState* play) {
    s32 guard = this->rec.flags & CREATURE_CATCHES;
    f32 near = MIN((guard ? CREATURE_GUARD_NEAR : CREATURE_NEAR) + this->f.radius, this->rec.notice);

    if (guard && ((DECR(this->calm) != 0) || (fabsf(this->actor.playerHeightRel) > CREATURE_GUARD_UP))) {
        return false;
    }
    if (((this->timer % 3) != 0) ||
        (!ModEnemy_Notices(&this->actor, play, this->rec.notice, guard ? CREATURE_GUARD_FOV : CREATURE_FOV) &&
         !ModEnemy_Notices(&this->actor, play, near, 0x7FFF))) {
        return false;
    }
    if (guard) {
        // Never while he's in someone else's hands (another guard's, a cutscene's), nor on his way out already
        if (!ModEvent_CanStartCutscene(play) || (play->transitionTrigger != TRANS_TRIGGER_OFF)) {
            return false;
        }
        Audio_PlaySfx(NA_SE_SY_FOUND);
        this->actor.speed = 0.0f;
        EnMakerCreature_SetAction(this, EnMakerCreature_Caught, CREATURE_STATE_CAUGHT);
        return true;
    }
    ModMakerFight_Cry(&this->actor, this->f.body.rec.cry, NA_SE_EN_RIZA_CRY);
    if (this->f.body.hidden) {
        // Up out of the ground
        this->f.body.hidden = false;
        this->actor.flags |= ACTOR_FLAG_ATTENTION_ENABLED;
        ModFx_DustRing(play, &this->actor.world.pos, 10, this->f.radius, 4.0f);
    }
    EnMakerCreature_StartHunt(this, play);
    return true;
}

/**
 * Its beat: from point to point of its scene's path, a look round at each, and round again or back the way it came
 */
static void EnMakerCreature_Patrol(EnMakerCreature* this, PlayState* play) {
    Path* path = &play->setupPathList[this->rec.path];
    Vec3s* points = Lib_SegmentedToVirtual(path->points);

    if (this->look > 0) {
        this->look--;
        Math_ApproachF(&this->actor.speed, 0.0f, 0.5f, 1.0f);
        // (to one side and the other)
        this->actor.shape.rot.y = this->actor.world.rot.y +
                                  (s16)(0x1800 * Math_SinS((CREATURE_LOOK_FRAMES - this->look) *
                                                           (0x10000 / CREATURE_LOOK_FRAMES)));
        ModMakerBody_Pose(&this->f.body, play, MAKER_POSE_STAND, 0, true);
        return;
    }
    this->point = CLAMP(this->point, 0, path->count - 1);
    Math_Vec3s_ToVec3f(&this->roam, &points[this->point]);
    if ((Math_Vec3f_DistXZ(&this->actor.world.pos, &this->roam) < 15.0f) ||
        (this->stateTimer > CREATURE_BEAT_GIVE_UP)) {
        this->stateTimer = 0;
        this->look = CREATURE_LOOK_FRAMES;
        if (this->rec.round) {
            this->point = (this->point + 1) % path->count;
        } else {
            if ((this->point + this->step < 0) || (this->point + this->step >= path->count)) {
                this->step = -this->step;
            }
            this->point += this->step;
        }
        return;
    }
    ModSteer_Set(&this->f.steer, MOD_STEER_CHASE, this->rec.speed / 20.0f);
    this->f.steer.nearDist = 5.0f;
    ModSteer_Update(&this->f.steer, play, &this->actor, &this->roam);
    this->actor.shape.rot.y = this->actor.world.rot.y;
    ModMakerBody_Pose(&this->f.body, play, MAKER_POSE_WALK, 0, true);
}

/**
 * A guard that's seen Link: he's held, it faces him, and he's back where he came into the scene
 */
void EnMakerCreature_Caught(EnMakerCreature* this, PlayState* play) {
    ModHold_Begin(play, &this->actor, MOD_HOLD_CUTSCENE);
    Math_SmoothStepToS(&this->actor.shape.rot.y, this->actor.yawTowardsPlayer, 3, 0x1000, 0x80);
    this->actor.world.rot.y = this->actor.shape.rot.y;
    ModMakerBody_Pose(&this->f.body, play, MAKER_POSE_STAND, 0, true);
    if (this->stateTimer >= CREATURE_CAUGHT_FRAMES) {
        // (asked every frame: nothing happens while a scene change is on)
        ModScene_Go(play, gSaveContext.save.entrance, TRANS_TYPE_FADE_BLACK, TRANS_TYPE_FADE_BLACK,
                    MODSCENE_KEEP_MUSIC);
    }
}

/**
 * Where it was put until it notices Link: standing the way it was put, wandering about there, or on its beat
 */
void EnMakerCreature_Idle(EnMakerCreature* this, PlayState* play) {
    if (!ModMakerBody_Settled(&this->f.body) || EnMakerCreature_Notice(this, play)) {
        return;
    }
    if ((this->rec.idle == CREATURE_IDLE_PATROL) && (this->rec.path != CREATURE_NO_PATH) &&
        (this->rec.speed != 0) && (play->setupPathList != NULL)) {
        EnMakerCreature_Patrol(this, play);
        return;
    }
    if ((this->rec.idle != CREATURE_IDLE_WANDER) || (this->rec.speed == 0)) {
        this->actor.speed = 0.0f;
        Math_SmoothStepToS(&this->actor.world.rot.y, this->actor.home.rot.y, 4, 0x400, 0x40);
        this->actor.shape.rot.y = this->actor.world.rot.y;
        ModMakerBody_Pose(&this->f.body, play, MAKER_POSE_STAND, 0, true);
        return;
    }
    // To a spot about home, a while there, then another
    if ((this->stateTimer > 100) && (this->stateTimer > 100 + (this->actor.params % 7) * 10)) {
        s16 yaw = Rand_ZeroOne() * 0x10000;
        f32 far = Rand_ZeroOne() * this->rec.idleRange;

        this->stateTimer = 0;
        this->roam.x = this->actor.home.pos.x + Math_SinS(yaw) * far;
        this->roam.z = this->actor.home.pos.z + Math_CosS(yaw) * far;
        ModSteer_Set(&this->f.steer, MOD_STEER_CHASE, this->rec.speed / 20.0f);
        this->f.steer.nearDist = 15.0f;
    }
    if (Math_Vec3f_DistXZ(&this->actor.world.pos, &this->roam) < 20.0f) {
        Math_ApproachF(&this->actor.speed, 0.0f, 0.5f, 1.0f);
        ModMakerBody_Pose(&this->f.body, play, MAKER_POSE_STAND, 0, true);
        return;
    }
    ModSteer_Update(&this->f.steer, play, &this->actor, &this->roam);
    this->actor.shape.rot.y = this->actor.world.rot.y;
    ModMakerBody_Pose(&this->f.body, play, MAKER_POSE_WALK, 0, true);
}

/**
 * After him on the kit's steering, and when its wait's done (counted only while Link can be attacked) one of its cards.
 * Lost too long, it goes home
 */
void EnMakerCreature_Hunt(EnMakerCreature* this, PlayState* play) {
    ModMakerFight* f = &this->f;
    s32 id;

    if (f->card >= 0) {
        if (!ModMakerFight_Card(f, play, &this->actor)) {
            EnMakerCreature_Go(this, play);
        }
        return;
    }
    this->lost = f->target.visible ? 0 : (this->lost + 1);
    if (this->lost > CREATURE_LOSE_FRAMES) {
        f->steer.nearDist = 10.0f;
        ModSteer_Set(&f->steer, MOD_STEER_CHASE, this->rec.speed / 10.0f);
        EnMakerCreature_SetAction(this, EnMakerCreature_Return, CREATURE_STATE_RETURN);
        return;
    }
    ModSteer_Update(&f->steer, play, &this->actor, &f->target.pos);
    if ((f->steer.mode == MOD_STEER_CHASE) || (f->steer.mode == MOD_STEER_FLEE)) {
        this->actor.shape.rot.y = this->actor.world.rot.y;
    } else {
        Math_SmoothStepToS(&this->actor.shape.rot.y, this->actor.yawTowardsPlayer, 4, 0x800, 0x80);
    }
    if ((this->rec.flags & CREATURE_HOPS) && (this->actor.speed > 0.5f) &&
        (this->actor.bgCheckFlags & BGCHECKFLAG_GROUND)) {
        this->actor.velocity.y = CREATURE_HOP;
    }
    if ((this->rec.cardCount == 0) || !ModAttacks_Update(&this->attacks, play)) {
        return;
    }
    id = ModAttacks_Choose(&this->attacks, play, &this->actor, this->lines, this->rec.cardCount, 0, this->rec.pause);
    if (id >= 0) {
        ModMakerFight_Play(f, play, &this->actor, id);
    }
}

/**
 * A blow's jolt: pushed back along it, easing off, then after Link
 */
void EnMakerCreature_Flinch(EnMakerCreature* this, PlayState* play) {
    Math_StepToF(&this->actor.speed, 0.0f, 0.6f);
    if (this->stateTimer >= 12) {
        this->actor.speed = 0.0f;
        EnMakerCreature_StartHunt(this, play);
    }
}

/**
 * Back where it was put, after losing him. It notices him again on the way
 */
void EnMakerCreature_Return(EnMakerCreature* this, PlayState* play) {
    ModSteer_Update(&this->f.steer, play, &this->actor, &this->actor.home.pos);
    this->actor.shape.rot.y = this->actor.world.rot.y;
    if ((this->rec.speed == 0) || (this->stateTimer > 400) ||
        (Actor_WorldDistXZToPoint(&this->actor, &this->actor.home.pos) < 25.0f)) {
        this->actor.speed = 0.0f;
        this->roam = this->actor.world.pos;
        ModAttacks_Init(&this->attacks, CREATURE_FIRST_WAIT);
        EnMakerCreature_SetAction(this, EnMakerCreature_Idle, CREATURE_STATE_IDLE);
        return;
    }
    EnMakerCreature_Notice(this, play);
}

/**
 * Its death's pose, then gone the game's way: the finishing blow, a puff, its drop bent by what killed it, the room's
 * clear
 */
void EnMakerCreature_Dying(EnMakerCreature* this, PlayState* play) {
    static ModFlag sNone = { MOD_FLAG_NONE, 0 };

    this->actor.speed = 0.0f;
    if ((this->f.body.rec.pose[MAKER_POSE_DIE] != 0) && (this->stateTimer < CREATURE_DYING_FRAMES)) {
        return;
    }
    if (this->rec.flags & CREATURE_BURSTS) {
        ModFx_Explode(play, &this->actor, &this->f.middle, 60.0f, 0x10, 3);
    }
    if (this->rec.beaten.kind != MOD_FLAG_NONE) {
        ModMaker_FlagPut(play, &this->rec.beaten, true);
    }
    ModEnemy_Die(&this->actor, play, &this->hurt, this->rec.drop, &sNone);
}

/**
 * What a blow or its burning did (its health says): dead, or it cries out
 */
static void EnMakerCreature_Hurt(EnMakerCreature* this, PlayState* play, s32 result) {
    ModMakerFight* f = &this->f;

    if (!(result & MODHEALTH_HIT) || (this->state == CREATURE_STATE_DYING) ||
        (this->state == CREATURE_STATE_CAUGHT)) {
        return;
    }
    this->blows++;
    if (!(result & MODHEALTH_DEFEAT)) {
        ModMakerFight_Cry(&this->actor, f->body.rec.cryHurt, NA_SE_EN_RIZA_DAMAGE);
        return;
    }
    ModMakerFight_CallOff(f, play, &this->actor);
    ModBossMinions_KillAll(&f->minions, play, true);
    ModMakerFight_Cry(&this->actor, f->body.rec.cryDie, NA_SE_EN_RIZA_DEAD);
    ModMakerBody_Pose(&f->body, play, MAKER_POSE_DIE, 0, false);
    this->actor.flags &= ~(ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_HOSTILE);
    EnMakerCreature_SetAction(this, EnMakerCreature_Dying, CREATURE_STATE_DYING);
}

/**
 * Blows on it: read by the kit before its collider is set again (CollisionCheck_SetAC clears what the game found), its
 * armour first (the fighting kit's: what may hurt it, and what knocks it down), its health, then its element. A blow
 * that hurt it makes it flinch back along it, unless it's steady. Its collider is put up again where it now stands
 */
static void EnMakerCreature_UpdateDamage(EnMakerCreature* this, PlayState* play) {
    ModMakerFight* f = &this->f;
    ModHurt hurt;
    s32 result;

    if ((ModHurt_Read(&hurt, play, &this->actor, &this->collider.base) == MOD_HURT_HIT) &&
        ModMakerFight_Takes(f, play, &this->actor, &hurt)) {
        this->hurt = hurt;
        result = ModHealth_TakeHit(&this->hp, play, &this->actor, &hurt);
        EnMakerCreature_Hurt(this, play, result);
        if (this->state == CREATURE_STATE_DYING) {
            return;
        }
        if (ModStatus_Apply(&this->status, play, &this->actor, &hurt)) {
            ModMakerFight_Stop(f, play, &this->actor);
        } else if ((result & MODHEALTH_HIT) && (f->down == 0)) {
            if (!(this->rec.flags & CREATURE_STEADY) && (this->rec.speed != 0)) {
                ModMakerFight_Stop(f, play, &this->actor);
                this->actor.world.rot.y = hurt.yaw;
                this->actor.speed = 6.0f;
                ModMakerBody_Pose(&f->body, play, MAKER_POSE_HURT, 0, false);
                EnMakerCreature_SetAction(this, EnMakerCreature_Flinch, CREATURE_STATE_FLINCH);
            } else if ((this->state == CREATURE_STATE_IDLE) || (this->state == CREATURE_STATE_RETURN)) {
                EnMakerCreature_StartHunt(this, play);
            }
        }
    }
    if (f->body.hidden) {
        return;
    }
    Collider_UpdateCylinder(&this->actor, &this->collider);
    this->collider.dim.pos.y += f->body.raise * f->body.size;
    CollisionCheck_SetOC(play, &play->colChkCtx, &this->collider.base);
    if (this->hp.invincible == 0) {
        CollisionCheck_SetAC(play, &play->colChkCtx, &this->collider.base);
    }
}

// Its touch, but for a card whose blow it is
static void EnMakerCreature_Touch(EnMakerCreature* this, PlayState* play) {
    ModMakerFight* f = &this->f;
    s32 kind = (f->card >= 0) ? f->cards[f->card].kind : MAKER_CARD_KINDS;

    if ((this->rec.touch == 0) || (this->state != CREATURE_STATE_HUNT) || (f->down > 0) || f->body.hidden ||
        (kind == MAKER_CARD_CHARGE) || (kind == MAKER_CARD_GRAB) || (kind == MAKER_CARD_SPIN) ||
        !ModBoss_PlayerTouches(play, &f->middle, CLAMP_MIN(f->radius, 15.0f))) {
        return;
    }
    sTouchHit.damage = this->rec.touch;
    ModStrike(play, &this->actor, &sTouchHit, &this->actor.world.pos, this->actor.yawTowardsPlayer);
}

void EnMakerCreature_Update(Actor* thisx, PlayState* play) {
    EnMakerCreature* this = THIS;
    ModMakerFight* f = &this->f;
    s32 wasDown = f->down > 0;

    // Everything it does runs from here, so a time stop freezes it all (7d534bc; da47a91)
    this->timer++;
    this->stateTimer++;
    ModHealth_Update(&this->hp);
    EnMakerCreature_Hurt(this, play, ModStatus_Update(&this->status, play, &this->actor, &this->hp));
    if (this->hp.health <= 0) { // (whatever took the last of it: never left standing with none)
        EnMakerCreature_Hurt(this, play, MODHEALTH_HIT | MODHEALTH_DEFEAT);
    }
    if (this->state == CREATURE_STATE_DYING) {
        this->actionFunc(this, play);
        if (this->actor.update == NULL) {
            return;
        }
    } else if (this->state == CREATURE_STATE_CAUGHT) {
        this->actionFunc(this, play); // (it has Link: nothing stops it any more)
    } else if (MODSTATUS_CANT_ACT(&this->status)) {
        // Stunned, frozen or electrocuted: it stands there (what it was doing was dropped when it happened)
        this->actor.speed = 0.0f;
    } else if (((this->state != CREATURE_STATE_HUNT) && !wasDown) ||
               !ModMakerFight_Update(f, play, &this->actor, this->rec.notice * 1.5f)) {
        if (wasDown) {
            EnMakerCreature_StartHunt(this, play); // Up again
        }
        this->actionFunc(this, play);
    }
    Actor_MoveWithGravity(&this->actor);
    Actor_UpdateBgCheckInfo(play, &this->actor, 20.0f, f->steer.radius, f->height,
                            UPDBGCHECKINFO_FLAG_1 | UPDBGCHECKINFO_FLAG_4);
    // Knocked over the void or into deep water: back where it last stood, in a puff (the kit's leash)
    ModHome_Update(&this->home, play, &this->actor, &f->steer, 20);
    if (!MODSTATUS_CANT_ACT(&this->status)) {
        ModMakerFight_Move(f, play, &this->actor);
    }
    this->parts[0] = this->parts[1] = f->middle;
    this->parts[0].y -= f->height * 0.2f;
    this->parts[1].y += f->height * 0.2f;
    if ((this->state != CREATURE_STATE_DYING) && (this->state != CREATURE_STATE_CAUGHT)) {
        EnMakerCreature_Touch(this, play);
        EnMakerCreature_UpdateDamage(this, play);
    }
}

void EnMakerCreature_Draw(Actor* thisx, PlayState* play) {
    EnMakerCreature* this = THIS;
    Vec3f kept = this->actor.world.pos;

    // Only drawing here (da47a91): where it stands, jolted by a blow, with what it's put out
    this->actor.world.pos.x += 2.0f * this->hp.flinch * Math_SinS(this->timer * 0x4000);
    ModMakerFight_Draw(&this->f, play, &this->actor, 1.0f);
    this->actor.world.pos = kept;
    // Stunned, burning, frozen or lit: the game's own effects over its body
    ModStatus_Draw(&this->status, play, &this->actor, this->parts, ARRAY_COUNT(this->parts));
}
