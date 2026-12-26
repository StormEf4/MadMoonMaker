/*
 * File: z_en_maker_shot.c
 * Overlay: ovl_En_Maker_Shot
 * Description: Mod - a press's blows of one of the Zelda maker's items (src/mod_maker_item.h): a shot along the way Link
 * faces, a fire shot, a swing's shots out all round him a short way, a throw out and back to his hand (a boomerang: it
 * brings back the drops it touches), or a smash (a hammer: held still for its swing, a heavy blow on the ground before
 * him), with the project's speed, damage, reach, colour, element and model; gone once they're done. Its shots are
 * Link's side's (the overlay kit src/kit/mod_link_shots.inc.c): they strike what his blows strike, with the damage bits
 * of its use or its element (sUseHits, sElementHits), the targets' own tables deciding what a blow does, and the kit's
 * ModHit_Source tells a boss the source by this actor. Everything runs from its update, so a time stop holds its shots
 * where they are.
 */

#include "z_en_maker_shot.h"
#include "mod_hold.h"
#include "mod_actor.h"
#include "kit/mod_link_shots.inc.c"
#include "kit/mod_link_act.inc.c"
// Which of the game's drops a throw brings back (ModPull_Collectible)
#include "kit/mod_pull.inc.c"
// Any of the game's models as what flies (mod_maker_model.h)
#include "kit/maker_model.inc.c"

// Both culling flags, always: without them an actor outside its culling volume doesn't update at all (the kit's rule,
// tools/templates/actor.c.in)
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((EnMakerShot*)thisx)

// Where its shots leave from (his hands' height over his feet), and a swing's: how many, out round him over how many
// frames, their spheres bigger (12 is the kit's)
#define EN_MAKER_SHOT_HEIGHT 40.0f
#define EN_MAKER_SHOT_SWING_SHOTS 8
#define EN_MAKER_SHOT_SWING_FRAMES 6
#define EN_MAKER_SHOT_SWING_RADIUS 20
// A throw's: its sphere, its spin a frame, caught within this of his hands, gone at last after this many frames back,
// and how near a drop it takes it
#define EN_MAKER_SHOT_THROW_RADIUS 20
#define EN_MAKER_SHOT_THROW_SPIN 0x3000
#define EN_MAKER_SHOT_CATCH 30.0f
#define EN_MAKER_SHOT_BACK_FRAMES 200
#define EN_MAKER_SHOT_CARRY_NEAR 45.0f
#define EN_MAKER_SHOT_CARRIES (MOD_PULL_RUPEES | MOD_PULL_HEARTS | MOD_PULL_MAGIC)
// A smash's: when it lands and when he's let go, how far before him, its spheres, and the hammer's turn (a handle this
// long, from over his head to the ground)
#define EN_MAKER_SHOT_SMASH_LANDS 7
#define EN_MAKER_SHOT_SMASH_ENDS 16
#define EN_MAKER_SHOT_SMASH_FORWARD 45.0f
#define EN_MAKER_SHOT_SMASH_HANDLE 10.0f // (his hands, out from his chest)

// The damage bits of a use's blows, and an element's in their place (a smash keeps its own beside it: it's still a blow)
static u32 sUseHits[MOD_MAKER_ITEM_USE_MAX] = {
    0, 0, 0, 0, 0,
    DMG_NORMAL_ARROW,                 // _SHOT
    DMG_FIRE_ARROW,                   // _FIRE
    DMG_SPIN_ATTACK,                  // _SWING
    0,                                // _MASK
    DMG_ZORA_BOOMERANG,               // _THROW
    DMG_GORON_PUNCH | DMG_EXPLOSIVES, // _SMASH
    0, 0,
};
static u32 sElementHits[MOD_MAKER_ITEM_ELEMENT_MAX] = {
    0, DMG_FIRE_ARROW, DMG_ICE_ARROW, DMG_LIGHT_ARROW, DMG_DEKU_NUT,
};

void EnMakerShot_Init(Actor* thisx, PlayState* play);
void EnMakerShot_Destroy(Actor* thisx, PlayState* play);
void EnMakerShot_Update(Actor* thisx, PlayState* play);
void EnMakerShot_Draw(Actor* thisx, PlayState* play);

ActorProfile En_Maker_Shot_Profile = {
    /**/ ACTOR_EN_MAKER_SHOT,
    /**/ ACTORCAT_ITEMACTION,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnMakerShot),
    /**/ EnMakerShot_Init,
    /**/ EnMakerShot_Destroy,
    /**/ EnMakerShot_Update,
    /**/ EnMakerShot_Draw,
};

void EnMakerShot_Init(Actor* thisx, PlayState* play) {
    EnMakerShot* this = THIS;
    ModMakerItemRec rec;
    s32 slot = EN_MAKER_SHOT_SLOT(this->actor.params);
    Vec3f from;
    u32 dmgFlags;
    s32 radius = 0;
    s32 i;

    this->struckId = -1;
    // No project, no such item, or not one that shoots (its record changed under it): nothing to fire
    if ((slot >= MOD_MAKER_ITEM_SLOTS) || !ModMaker_Record(MOD_MAKER_TABLE_ITEMS, slot, &rec, sizeof(ModMakerItemRec)) ||
        (rec.use >= MOD_MAKER_ITEM_USE_MAX) || (sUseHits[rec.use] == 0)) {
        Actor_Kill(&this->actor);
        return;
    }
    this->use = rec.use;
    this->color[0] = rec.color[0];
    this->color[1] = rec.color[1];
    this->color[2] = rec.color[2];
    // Its numbers clamped to their ranges (makerkit keeps them there; a bad record never crashes the game)
    this->reach = CLAMP(rec.reach, MOD_MAKER_ITEM_REACH_MIN, MOD_MAKER_ITEM_REACH_MAX);
    this->speed = CLAMP(rec.speed, MOD_MAKER_ITEM_SPEED_MIN, MOD_MAKER_ITEM_SPEED_MAX);
    dmgFlags = sUseHits[rec.use];
    if ((rec.element != MOD_MAKER_ITEM_ELEMENT_NONE) && (rec.element < MOD_MAKER_ITEM_ELEMENT_MAX)) {
        dmgFlags = sElementHits[rec.element] | ((rec.use == MOD_MAKER_ITEM_USE_SMASH) ? dmgFlags : 0);
    }
    if (rec.use == MOD_MAKER_ITEM_USE_SWING) {
        radius = EN_MAKER_SHOT_SWING_RADIUS;
    } else if (rec.use == MOD_MAKER_ITEM_USE_THROW) {
        radius = EN_MAKER_SHOT_THROW_RADIUS;
    } else if (rec.use == MOD_MAKER_ITEM_USE_SMASH) {
        radius = CLAMP_MAX(this->reach / 2, 150);
    }
    ModLinkShots_Init(&this->shots, play, &this->actor, dmgFlags, CLAMP(rec.amount, 1, MOD_MAKER_ITEM_DAMAGE_MAX),
                      radius);
    this->on = true;
    // (A model with no room for its object: the streaks instead)
    Actor_SetScale(&this->actor, MAKER_MODEL_UNIT);
    this->hasModel = (rec.model > 0) && ModMakerModel_Init(&this->model, play, rec.model - 1);
    this->size = rec.size;
    this->turn.x = rec.turn[0];
    this->turn.y = rec.turn[1];
    this->turn.z = rec.turn[2];
    this->shift.x = rec.shift[0];
    this->shift.y = rec.shift[1];
    this->shift.z = rec.shift[2];
    from = this->actor.world.pos;
    from.y += EN_MAKER_SHOT_HEIGHT;
    if (rec.use == MOD_MAKER_ITEM_USE_SWING) {
        // Out all round him, `reach` in its frames
        for (i = 0; i < EN_MAKER_SHOT_SWING_SHOTS; i++) {
            ModLinkShots_Fire(&this->shots, &from, this->actor.shape.rot.y + i * (0x10000 / EN_MAKER_SHOT_SWING_SHOTS),
                              0, (f32)this->reach / EN_MAKER_SHOT_SWING_FRAMES, EN_MAKER_SHOT_SWING_FRAMES);
        }
        Actor_PlaySfx(&this->actor,
                      (dmgFlags & DMG_FIRE_ARROW) ? NA_SE_EV_FLAME_IGNITION : NA_SE_IT_ROLLING_CUT);
    } else if (rec.use == MOD_MAKER_ITEM_USE_SMASH) {
        // He stands for it (a hold of its own; one he can't be held in, in the water say, just lands)
        this->phase = EN_MAKER_SHOT_RAISE;
        ModHold_Begin(play, &this->actor, MOD_HOLD_ANIMATION);
        Actor_PlaySfx(&this->actor, NA_SE_IT_HAMMER_SWING);
    } else {
        // Along the way he faces, as far as its reach
        ModLinkShots_Fire(&this->shots, &from, this->actor.shape.rot.y, 0, this->speed,
                          (this->reach + this->speed - 1) / this->speed);
        Actor_PlaySfx(&this->actor, (rec.use == MOD_MAKER_ITEM_USE_THROW)  ? NA_SE_IT_BOOMERANG_THROW
                                    : (dmgFlags & DMG_FIRE_ARROW)          ? NA_SE_EV_FLAME_IGNITION
                                                                           : NA_SE_IT_ARROW_SHOT);
    }
}

/**
 * Every drop it's bringing back let go where it is (at his hand, or wherever a room's end left it)
 */
static void EnMakerShot_LetGo(EnMakerShot* this, PlayState* play) {
    s32 i;

    for (i = 0; i < EN_MAKER_SHOT_CARRY; i++) {
        if ((this->carry[i] != NULL) && ModActor_Held(play, this->carry[i], MOD_ACTOR_HOLD_MAKER)) {
            ModActor_Release(play, this->carry[i]);
        }
        this->carry[i] = NULL;
    }
}

void EnMakerShot_Destroy(Actor* thisx, PlayState* play) {
    EnMakerShot* this = THIS;

    if (this->on) {
        ModLinkShots_Destroy(&this->shots, play);
        EnMakerShot_LetGo(this, play);
        ModHold_End(play, &this->actor);
    }
    if (this->hasModel) {
        ModMakerModel_Destroy(&this->model, play);
    }
}

/**
 * The drops near a throw taken (their own update held still: neither run out nor collected on the way), and those it has
 * carried along with it
 */
static void EnMakerShot_Carry(EnMakerShot* this, PlayState* play, Vec3f* at) {
    Actor* actor;
    s32 i;
    s32 free = -1;

    for (i = 0; i < EN_MAKER_SHOT_CARRY; i++) {
        if ((this->carry[i] != NULL) && ModActor_Held(play, this->carry[i], MOD_ACTOR_HOLD_MAKER)) {
            Math_Vec3f_Copy(&this->carry[i]->world.pos, at);
        } else {
            this->carry[i] = NULL;
            free = i;
        }
    }
    if (free < 0) {
        return;
    }
    for (actor = play->actorCtx.actorLists[ACTORCAT_MISC].first; actor != NULL; actor = actor->next) {
        if ((Math_Vec3f_DistXYZ(&actor->world.pos, at) < EN_MAKER_SHOT_CARRY_NEAR) &&
            ModPull_Collectible(play, actor, EN_MAKER_SHOT_CARRIES) &&
            ModActor_Take(play, actor, MOD_ACTOR_HOLD_MAKER, 0)) {
            this->carry[free] = actor;
            this->carried++;
            return; // (one a frame)
        }
    }
}

/**
 * A throw's frame, its shot moved on already: out until its shot ends (what it struck, a wall, its reach), then back to
 * his hands through anything, striking on the way. True once it's caught
 */
static s32 EnMakerShot_Throw(EnMakerShot* this, PlayState* play) {
    ModBossShot* shot = &this->shots.shots.shot[0];
    Player* player = GET_PLAYER(play);
    Vec3f hand;
    f32 dist;
    f32 step;

    this->actor.shape.rot.y += EN_MAKER_SHOT_THROW_SPIN;
    Actor_PlaySfx(&this->actor, NA_SE_IT_BOOMERANG_FLY - SFX_FLAG);
    if ((this->phase == EN_MAKER_SHOT_OUT) && (shot->timer <= 0)) {
        this->phase = EN_MAKER_SHOT_BACK;
        this->timer = 0;
    }
    if (this->phase == EN_MAKER_SHOT_BACK) {
        hand = player->actor.world.pos;
        hand.y += EN_MAKER_SHOT_HEIGHT;
        dist = Math_Vec3f_DistXYZ(&shot->pos, &hand);
        if ((dist < EN_MAKER_SHOT_CATCH) || (dist < this->speed) || (++this->timer > EN_MAKER_SHOT_BACK_FRAMES)) {
            Math_Vec3f_Copy(&this->actor.world.pos, &player->actor.world.pos);
            EnMakerShot_Carry(this, play, &player->actor.world.pos);
            EnMakerShot_LetGo(this, play);
            Actor_PlaySfx(&player->actor, NA_SE_PL_CATCH_BOOMERANG);
            return true;
        }
        // (Its next step laid down here: the shots' own update stops at a wall, and it doesn't stop on its way back)
        step = this->speed / dist;
        shot->velocity.x = (hand.x - shot->pos.x) * step;
        shot->velocity.y = (hand.y - shot->pos.y) * step;
        shot->velocity.z = (hand.z - shot->pos.z) * step;
        if (shot->timer <= 0) {
            Math_Vec3f_Sum(&shot->pos, &shot->velocity, &shot->pos);
        }
        shot->timer = 2;
    }
    Math_Vec3f_Copy(&this->actor.world.pos, &shot->pos);
    EnMakerShot_Carry(this, play, &shot->pos);
    return false;
}

/**
 * A smash's frame: he swings, it lands before him (its blow, a shake and dust), and he's let go. True once it's over
 */
static s32 EnMakerShot_Smash(EnMakerShot* this, PlayState* play) {
    Player* player = GET_PLAYER(play);
    Vec3f at;

    this->timer++;
    if (!this->swung && (this->timer < EN_MAKER_SHOT_SMASH_LANDS) &&
        ModBoss_PlayerActEx(play, &gPlayerAnim_link_fighter_normal_kiru_finsh, 1.8f, 0.0f, -1.0f, ANIMMODE_ONCE, -2.0f)) {
        // (Once the hold has taken him, a frame or two on: the blow is timed from here)
        this->swung = true;
        this->timer = 1;
    }
    if (this->timer == EN_MAKER_SHOT_SMASH_LANDS) {
        this->phase = EN_MAKER_SHOT_LAND;
        at = player->actor.world.pos;
        at.x += Math_SinS(this->actor.shape.rot.y) * EN_MAKER_SHOT_SMASH_FORWARD;
        at.y += 12.0f;
        at.z += Math_CosS(this->actor.shape.rot.y) * EN_MAKER_SHOT_SMASH_FORWARD;
        // (Still, for two frames: a sphere on the ground)
        ModLinkShots_Fire(&this->shots, &at, this->actor.shape.rot.y, 0, 0.1f, 2);
        at.y = player->actor.floorHeight;
        ModFx_DustRing(play, &at, 10, 10.0f, 6.0f);
        ModBoss_Quake(&this->actor, play, 3, 10);
        Actor_PlaySfx(&this->actor, NA_SE_IT_HAMMER_HIT);
    }
    if (this->timer >= EN_MAKER_SHOT_SMASH_ENDS) {
        ModHold_End(play, &this->actor);
        return true;
    }
    return false;
}

void EnMakerShot_Update(Actor* thisx, PlayState* play) {
    EnMakerShot* this = THIS;
    s32 i;

    // What last frame's spheres struck (the collision check's record on its collider, before the kit clears it)
    if ((this->shots.col.base.atFlags & AT_HIT) && (this->shots.col.base.at != NULL)) {
        this->struckId = this->shots.col.base.at->id;
        if (this->strikes < 0xFF) {
            this->strikes++;
        }
    }
    ModLinkShots_Update(&this->shots, play);
    if (this->hasModel && ModMakerModel_Ready(&this->model, play, &this->actor)) {
        ModMakerModel_Update(&this->model, play);
    }
    if (ModBoss_TimeStopped()) {
        return;
    }
    if (this->use == MOD_MAKER_ITEM_USE_THROW) {
        if (EnMakerShot_Throw(this, play)) {
            Actor_Kill(&this->actor);
        }
        return;
    }
    if (this->use == MOD_MAKER_ITEM_USE_SMASH) {
        if (EnMakerShot_Smash(this, play)) {
            Actor_Kill(&this->actor);
        }
        return;
    }
    // Gone once every shot is (a time stop holds them in the air: their frames don't run out)
    for (i = 0; i < MOD_BOSS_SHOTS_MAX; i++) {
        if (this->shots.shots.shot[i].timer > 0) {
            return;
        }
    }
    Actor_Kill(&this->actor);
}

/**
 * Its model at the matrix's spot: turned, sized and shifted as its record says
 */
static void EnMakerShot_DrawModel(EnMakerShot* this, PlayState* play) {
    f32 size = this->size / 256.0f;

    Matrix_RotateYS(this->turn.y, MTXMODE_APPLY);
    Matrix_RotateXS(this->turn.x, MTXMODE_APPLY);
    Matrix_RotateZS(this->turn.z, MTXMODE_APPLY);
    Matrix_Scale(size, size, size, MTXMODE_APPLY);
    Matrix_Translate(this->shift.x * 0.1f, this->shift.y * 0.1f, this->shift.z * 0.1f, MTXMODE_APPLY);
    Matrix_Scale(MAKER_MODEL_UNIT, MAKER_MODEL_UNIT, MAKER_MODEL_UNIT, MTXMODE_APPLY);
    ModMakerModel_Draw(&this->model, play, &this->actor);
}

void EnMakerShot_Draw(Actor* thisx, PlayState* play) {
    EnMakerShot* this = THIS;
    ModBossShot* shot;
    Player* player = GET_PLAYER(play);
    s16 turn;
    s32 i;

    if (!this->hasModel || !this->model.ready) {
        if (this->use != MOD_MAKER_ITEM_USE_SMASH) {
            ModLinkShots_Draw(&this->shots, play, this->color[0], this->color[1], this->color[2]);
        }
        return;
    }
    if (this->use == MOD_MAKER_ITEM_USE_SMASH) {
        // The hammer, from over his head to the ground
        turn = (CLAMP_MAX(this->timer, EN_MAKER_SHOT_SMASH_LANDS) * 0x4C00) / EN_MAKER_SHOT_SMASH_LANDS - 0x800;
        Matrix_Translate(player->actor.world.pos.x, player->actor.world.pos.y + EN_MAKER_SHOT_HEIGHT * 0.7f,
                         player->actor.world.pos.z, MTXMODE_NEW);
        Matrix_RotateYS(this->actor.shape.rot.y, MTXMODE_APPLY);
        Matrix_RotateXS(turn, MTXMODE_APPLY);
        Matrix_Translate(0.0f, EN_MAKER_SHOT_SMASH_HANDLE, 0.0f, MTXMODE_APPLY);
        EnMakerShot_DrawModel(this, play);
        return;
    }
    for (i = 0; i < MOD_BOSS_SHOTS_MAX; i++) {
        shot = &this->shots.shots.shot[i];
        if (shot->timer <= 0) {
            continue;
        }
        Matrix_SetTranslateRotateYXZ(shot->pos.x, shot->pos.y, shot->pos.z, &this->actor.shape.rot);
        EnMakerShot_DrawModel(this, play);
    }
}
