/*
 * File: z_en_maker_item.c
 * Overlay: ovl_En_Maker_Item
 * Description: Mod - one of the Zelda maker's items lying for Link, or in a chest (src/mod_maker_item.h). Lying: its
 * icon, read by the item registry from the project's pool, turning over its spot; touched, the item is held up over
 * Link's head as it's given (the give kit: given at once, before Link is let go) with its record's box. In a chest: the
 * game's chest (OBJECT_BOX, drawn as En_Box draws it, solid as En_Box is), opened with A through the give kit's chest
 * of the mod's (ModChestMod), its opened kept by the scene's chest flag. Its params are its slot, and a chest's bit and
 * fields (z_en_maker_item.h).
 */

#include "z_en_maker_item.h"
#include "mod_solid.h"
#include "kit/mod_give.inc.c"
#include "assets/objects/object_box/object_box.h"

// Both culling flags, always: without them an actor outside its culling volume doesn't update at all (the kit's rule,
// tools/templates/actor.c.in)
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((EnMakerItem*)thisx)

// How near Link has to be (xz) to take it, and how far up or down; its icon's size and how high it floats
#define EN_MAKER_ITEM_TOUCH_XZ 30.0f
#define EN_MAKER_ITEM_TOUCH_Y 60.0f
#define EN_MAKER_ITEM_SIZE 24.0f
#define EN_MAKER_ITEM_BOB 4.0f

// A chest's numbers, En_Box's (z_en_box.c): its scale and focus, small and big; an appearing one's sparkles, then its
// fade-in (40 frames, then 12 of alpha a frame); a falling one's wait after its switch flag, its fall (gravity and
// fastest), its bounces (each that much of its speed back up, till it's slower than the least) and its tip as it falls
// (binary angle a unit over the floor)
#define EN_MAKER_ITEM_CHEST_SCALE_SMALL 0.0075f
#define EN_MAKER_ITEM_CHEST_SCALE 0.01f
#define EN_MAKER_ITEM_CHEST_FOCUS_SMALL 20.0f
#define EN_MAKER_ITEM_CHEST_FOCUS 40.0f
#define EN_MAKER_ITEM_SPARKLE_FRAMES 40
#define EN_MAKER_ITEM_FADE_STEP 12
#define EN_MAKER_ITEM_FALL_WAIT 12
#define EN_MAKER_ITEM_GRAVITY (-5.5f)
#define EN_MAKER_ITEM_FALL_MAX (-50.0f)
#define EN_MAKER_ITEM_BOUNCE_BIG 0.55f
#define EN_MAKER_ITEM_BOUNCE_SMALL 0.65f
#define EN_MAKER_ITEM_BOUNCE_LEAST 5.5f
#define EN_MAKER_ITEM_TIP 50.0f

void EnMakerItem_Init(Actor* thisx, PlayState* play);
void EnMakerItem_Destroy(Actor* thisx, PlayState* play);
void EnMakerItem_Update(Actor* thisx, PlayState* play);
void EnMakerItem_Draw(Actor* thisx, PlayState* play);

// The game's (z_skelanime.c), which no header declares: an animation's pose at a frame
void SkelAnime_GetFrameData(AnimationHeader* animation, s32 frame, s32 limbCount, Vec3s* frameTable);

ActorProfile En_Maker_Item_Profile = {
    /**/ ACTOR_EN_MAKER_ITEM,
    /**/ ACTORCAT_PROP,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnMakerItem),
    /**/ EnMakerItem_Init,
    /**/ EnMakerItem_Destroy,
    /**/ EnMakerItem_Update,
    /**/ EnMakerItem_Draw,
};

// A fading chest's render mode (segment 8 of OBJECT_BOX's display lists), En_Box's: its env colour's alpha its own
static Gfx sChestFadeDL[] = {
    gsDPSetRenderMode(AA_EN | Z_CMP | Z_UPD | IM_RD | CLR_ON_CVG | CVG_DST_WRAP | ZMODE_XLU | FORCE_BL |
                          G_RM_FOG_SHADE_A,
                      AA_EN | Z_CMP | Z_UPD | IM_RD | CLR_ON_CVG | CVG_DST_WRAP | ZMODE_XLU | FORCE_BL |
                          GBL_c2(G_BL_CLR_IN, G_BL_A_IN, G_BL_CLR_MEM, G_BL_1MA)),
    gsSPEndDisplayList(),
};

/**
 * A chest set up (its record read): its object asked for, its size, its chest flag, and whether it stands open. Its
 * object comes in later (its update waits for it), and with it its collision
 */
static void EnMakerItem_ChestInit(EnMakerItem* this, PlayState* play) {
    Actor* actor = &this->dyna.actor;
    s32 small = EN_MAKER_ITEM_CHEST_SIZE(actor->params) == EN_MAKER_ITEM_CHEST_SMALL;
    s32 empty;

    // Its switch flag is its entry's z rotation (as En_Box's): kept in its home's, its turn taken off
    actor->world.rot.z = actor->shape.rot.z = 0;
    // OBJECT_BOX: in its room's object list (makerkit puts it there), or asked for; none to be had, it isn't there
    this->boxSlot = ModObject_Request(play, OBJECT_BOX);
    if (this->boxSlot <= OBJECT_SLOT_NONE) {
        Actor_Kill(actor);
        return;
    }
    this->once.kind = MOD_FLAG_CHEST;
    this->once.id = EN_MAKER_ITEM_CHEST_FLAG(actor->params);
    // Opened already this cycle (its chest flag), or nothing in it for him (Link has the item, or it's out of the item
    // pool: whatever lies for him asks ModItem_ToGet): it stands open and empty
    empty = ModMaker_FlagGet(play, &this->once) || !ModItem_ToGet(this->item);
    ModReward_ChestModInit(&this->chest, this->item, this->aboutText, NULL, empty);
    // Solid as En_Box is: nothing it carries (its collision goes on from its update, ModSolid_Attach)
    DynaPolyActor_Init(&this->dyna, 0);
    Actor_SetScale(actor, small ? EN_MAKER_ITEM_CHEST_SCALE_SMALL : EN_MAKER_ITEM_CHEST_SCALE);
    actor->gravity = EN_MAKER_ITEM_GRAVITY;
    actor->terminalVelocity = EN_MAKER_ITEM_FALL_MAX;
    actor->floorHeight = actor->world.pos.y;
    this->tip = Rand_ZeroOne() < 0.5f;
    this->phase = EN_MAKER_ITEM_PHASE_OBJECT;
}

void EnMakerItem_Init(Actor* thisx, PlayState* play) {
    EnMakerItem* this = THIS;
    ModMakerItemRec rec;
    s32 slot = EN_MAKER_ITEM_SLOT(this->dyna.actor.params);

    // No project, or no such item: it isn't there
    if ((slot >= MOD_MAKER_ITEM_SLOTS) || !ModMaker_Record(MOD_MAKER_TABLE_ITEMS, slot, &rec, sizeof(ModMakerItemRec))) {
        Actor_Kill(&this->dyna.actor);
        return;
    }
    this->item = ModMakerItem_Id(slot);
    this->aboutText = rec.aboutText;
    if (EN_MAKER_ITEM_IS_CHEST(this->dyna.actor.params)) {
        EnMakerItem_ChestInit(this, play);
        return;
    }
    this->once.kind = EN_MAKER_ITEM_ONCE_KIND(this->dyna.actor.params);
    this->once.id = EN_MAKER_ITEM_ONCE_ID(this->dyna.actor.params);
    // Nothing to get (Link has it, or it's out of the item pool), or a once pickup taken already: it isn't there
    if (!ModItem_ToGet(this->item) || ((this->once.kind != MOD_FLAG_NONE) && ModMaker_FlagGet(play, &this->once))) {
        Actor_Kill(&this->dyna.actor);
        return;
    }
    Actor_SetScale(&this->dyna.actor, 0.01f);
    ActorShape_Init(&this->dyna.actor.shape, 0.0f, ActorShadow_DrawCircle, 12.0f);
}

void EnMakerItem_Destroy(Actor* thisx, PlayState* play) {
    EnMakerItem* this = THIS;

    if (EN_MAKER_ITEM_IS_CHEST(this->dyna.actor.params)) {
        // Gone mid-way (a scene change): Link let go; its collision off (nothing if it was never on)
        ModReward_ChestModEnd(&this->chest, play, &this->dyna.actor);
        if (this->phase != EN_MAKER_ITEM_PHASE_OBJECT) {
            ModSolid_Detach(&this->dyna, play);
        }
        return;
    }
    // Gone mid-way (a scene change): Link let go
    if (this->giving) {
        ModGive_End(&this->chest.give, play, &this->dyna.actor);
    }
}

// Its feet on the floor under it, as En_Box puts one that's there from the start (before its own collision is on: the
// terrain kit's look down, from a unit over its spot)
static void EnMakerItem_ChestToFloor(EnMakerItem* this, PlayState* play) {
    f32 floor = ModBoss_FloorBelow(play, &this->dyna.actor.world.pos, 1.0f);

    if (floor != BGCHECK_Y_MIN) {
        this->dyna.actor.world.pos.y = this->dyna.actor.floorHeight = floor;
    }
}

// Whether what it appears on holds: its room's clear, or its switch flag
static s32 EnMakerItem_ChestCalled(EnMakerItem* this, PlayState* play, s32 appear) {
    ModMakerFlag flag;

    flag.pad = 0;
    if (appear == EN_MAKER_ITEM_APPEAR_CLEARED) {
        // (A room's: one put in every room has none, and is never cleared)
        if (this->dyna.actor.room < 0) {
            return false;
        }
        flag.kind = MOD_FLAG_CLEARED;
        flag.id = (u8)this->dyna.actor.room;
    } else {
        flag.kind = MOD_FLAG_SWITCH;
        flag.id = EN_MAKER_ITEM_CHEST_SWITCH(&this->dyna.actor);
    }
    if (!ModMaker_FlagGet(play, &flag)) {
        return false;
    }
    // The room's clear kept for the scene as it appears, as En_Box keeps it
    if (appear == EN_MAKER_ITEM_APPEAR_CLEARED) {
        ModMaker_FlagPut(play, &flag, true);
    }
    return true;
}

/**
 * A chest's phases, from its update. Everything it does runs from here, so a time stop freezes it
 */
static void EnMakerItem_ChestUpdate(EnMakerItem* this, PlayState* play) {
    Actor* actor = &this->dyna.actor;
    s32 appear = EN_MAKER_ITEM_CHEST_APPEAR(actor->params);
    CollisionHeader* header;
    Vec3f spot;
    s32 state;

    if (this->phase == EN_MAKER_ITEM_PHASE_OBJECT) {
        // OBJECT_BOX in: its own from now on (the game sets segment 6 to it before its update and draw)
        if (!Object_IsLoaded(&play->objectCtx, this->boxSlot)) {
            return;
        }
        actor->objectSlot = this->boxSlot;
        Actor_SetObjectDependency(play, actor);
        // There already: from the start, opened, or what it appears on held as its room was entered (En_Box's)
        if ((appear == EN_MAKER_ITEM_APPEAR_THERE) || (this->chest.state == MODCHEST_EMPTY) ||
            EnMakerItem_ChestCalled(this, play, appear)) {
            this->phase = EN_MAKER_ITEM_PHASE_THERE;
            this->alpha = 255;
            EnMakerItem_ChestToFloor(this, play);
        } else {
            this->phase = EN_MAKER_ITEM_PHASE_HIDDEN;
        }
        this->timer = 0;
    }
    // Its collision (OBJECT_BOX's, as En_Box's) on, if the scene's solid budget has room for it: asked again every frame
    // it doesn't (never killed: what it holds would go with it), and nothing else done till then. Off while it isn't
    // there yet
    if (!ModSolid_IsAttached(&this->dyna)) {
        CollisionHeader_GetVirtual(&gBoxChestCol, &header);
        if (ModSolid_Attach(&this->dyna, play, header) != MODSOLID_ATTACHED) {
            return;
        }
        DynaPoly_DisableCeilingCollision(play, &play->colCtx.dyna, this->dyna.bgId);
        if (this->phase == EN_MAKER_ITEM_PHASE_HIDDEN) {
            ModSolid_Enable(&this->dyna, play, false);
        }
    }
    if (this->timer < 0x7FFF) {
        this->timer++;
    }
    switch (this->phase) {
        case EN_MAKER_ITEM_PHASE_HIDDEN:
            if (!EnMakerItem_ChestCalled(this, play, appear)) {
                this->timer = 0;
                break;
            }
            if (appear != EN_MAKER_ITEM_APPEAR_FALLS) {
                Actor_PlaySfx(actor, NA_SE_EV_TRE_BOX_APPEAR);
                this->phase = EN_MAKER_ITEM_PHASE_RISE;
                this->timer = 0;
                ModSolid_Enable(&this->dyna, play, true);
            } else if (this->timer > EN_MAKER_ITEM_FALL_WAIT) {
                // A falling one drops a moment after its flag, seen at once
                this->phase = EN_MAKER_ITEM_PHASE_FALL;
                this->alpha = 255;
                ModSolid_Enable(&this->dyna, play, true);
            }
            break;

        case EN_MAKER_ITEM_PHASE_RISE:
            // Sparkles round its spot going up, then it fades in
            if (this->timer <= EN_MAKER_ITEM_SPARKLE_FRAMES) {
                spot = actor->home.pos;
                spot.x += Math_SinS(this->timer * 0x9A6) * 45.0f;
                spot.z += Math_CosS(this->timer * 0x9A6) * 45.0f;
                spot.y += 0.03f * this->timer + 0.01f * SQ(this->timer);
                EffectSsKirakira_SpawnSmallYellow(play, &spot, &gZeroVec3f, &gZeroVec3f);
                break;
            }
            if (this->alpha < 255 - EN_MAKER_ITEM_FADE_STEP) {
                this->alpha += EN_MAKER_ITEM_FADE_STEP;
                break;
            }
            this->alpha = 255;
            this->phase = EN_MAKER_ITEM_PHASE_THERE;
            break;

        case EN_MAKER_ITEM_PHASE_FALL:
            Actor_MoveWithGravity(actor);
            Actor_UpdateBgCheckInfo(play, actor, 0.0f, 0.0f, 0.0f,
                                    UPDBGCHECKINFO_FLAG_4 | UPDBGCHECKINFO_FLAG_8 | UPDBGCHECKINFO_FLAG_10);
            if (actor->bgCheckFlags & BGCHECKFLAG_GROUND) {
                // A bounce, the other way over, till it's too slow to: then it rests
                this->tip = !this->tip;
                actor->velocity.y = -actor->velocity.y * ((EN_MAKER_ITEM_CHEST_SIZE(actor->params) ==
                                                           EN_MAKER_ITEM_CHEST_SMALL)
                                                              ? EN_MAKER_ITEM_BOUNCE_SMALL
                                                              : EN_MAKER_ITEM_BOUNCE_BIG);
                Actor_PlaySfx(actor, NA_SE_EV_TRE_BOX_BOUND);
                ModFx_DustRing(play, &actor->world.pos, 8, 25.0f, 1.0f);
                if (actor->velocity.y < EN_MAKER_ITEM_BOUNCE_LEAST) {
                    actor->velocity.y = 0.0f;
                    actor->world.pos.y = actor->floorHeight;
                    actor->shape.rot.z = 0;
                    this->phase = EN_MAKER_ITEM_PHASE_THERE;
                    break;
                }
            }
            actor->shape.rot.z = (actor->world.pos.y - actor->floorHeight) * (this->tip ? EN_MAKER_ITEM_TIP :
                                                                                         -EN_MAKER_ITEM_TIP);
            break;

        case EN_MAKER_ITEM_PHASE_THERE:
            // Nothing in it for him while he has the item (another of it given here): no A, it stays as it is
            if ((this->chest.state == MODCHEST_SHUT) && !ModItem_ToGet(this->item)) {
                break;
            }
            state = this->chest.state;
            // The kit's A in front of it, Link's opening, the lid, the item held up: given as the hold-up begins, and
            // its chest flag set then (opened is kept from that frame on)
            if ((ModReward_ChestMod(&this->chest, play, actor) == MODCHEST_GIVE) && (state != MODCHEST_GIVE)) {
                ModMaker_FlagPut(play, &this->once, true);
            }
            break;

        default:
            break;
    }
    Actor_SetFocus(actor, (EN_MAKER_ITEM_CHEST_SIZE(actor->params) == EN_MAKER_ITEM_CHEST_SMALL)
                              ? EN_MAKER_ITEM_CHEST_FOCUS_SMALL
                              : EN_MAKER_ITEM_CHEST_FOCUS);
}

void EnMakerItem_Update(Actor* thisx, PlayState* play) {
    EnMakerItem* this = THIS;
    Player* player = GET_PLAYER(play);
    f32 dx;
    f32 dz;
    f32 dy;

    if (EN_MAKER_ITEM_IS_CHEST(this->dyna.actor.params)) {
        EnMakerItem_ChestUpdate(this, play);
        return;
    }
    if (this->giving) {
        if (ModGive_Update(&this->chest.give, play, &this->dyna.actor)) {
            this->giving = false;
            Actor_Kill(&this->dyna.actor);
        }
        return;
    }
    // Link has it now (another of it given, or the same one): nothing to get here any more
    if (!ModItem_ToGet(this->item)) {
        Actor_Kill(&this->dyna.actor);
        return;
    }
    this->timer += 0x500;
    this->dyna.actor.world.pos.y = this->dyna.actor.home.pos.y + EN_MAKER_ITEM_BOB * Math_SinS(this->timer);
    this->dyna.actor.focus.pos = this->dyna.actor.world.pos;
    dx = player->actor.world.pos.x - this->dyna.actor.world.pos.x;
    dz = player->actor.world.pos.z - this->dyna.actor.world.pos.z;
    dy = player->actor.world.pos.y - this->dyna.actor.home.pos.y;
    if ((SQ(dx) + SQ(dz) > SQ(EN_MAKER_ITEM_TOUCH_XZ)) || (dy < -EN_MAKER_ITEM_TOUCH_Y) ||
        (dy > EN_MAKER_ITEM_TOUCH_Y)) {
        return;
    }
    // Touched: taken for good, if it's a once pickup (its flag set, whatever comes of the give)
    if (this->once.kind != MOD_FLAG_NONE) {
        ModMaker_FlagPut(play, &this->once, true);
    }
    // Held up if Link can be (the give kit's needs), given at once otherwise; either way given now
    if (ModGive_Begin(&this->chest.give, play, &this->dyna.actor, this->item, this->aboutText)) {
        this->giving = true;
    } else {
        Actor_Kill(&this->dyna.actor);
    }
}

// OBJECT_BOX's skeleton: its limbs have no display lists of their own, En_Box draws its base and its lid at them (the
// chest's size's: small, big gilded, or ornate), as here
static void EnMakerItem_ChestLimb(PlayState* play, s32 limbIndex, Gfx** dList, Vec3s* rot, Actor* thisx, Gfx** gfx) {
    s32 size = EN_MAKER_ITEM_CHEST_SIZE(thisx->params);
    Gfx* dl;

    if (limbIndex == OBJECT_BOX_CHEST_LIMB_01) {
        dl = (size == EN_MAKER_ITEM_CHEST_ORNATE) ? gBoxChestBaseOrnateDL
             : (size == EN_MAKER_ITEM_CHEST_BIG)  ? gBoxChestBaseGildedDL
                                                  : gBoxChestBaseDL;
    } else if (limbIndex == OBJECT_BOX_CHEST_LIMB_03) {
        dl = (size == EN_MAKER_ITEM_CHEST_ORNATE) ? gBoxChestLidOrnateDL
             : (size == EN_MAKER_ITEM_CHEST_BIG)  ? gBoxChestLidGildedDL
                                                  : gBoxChestLidDL;
    } else {
        return;
    }
    MATRIX_FINALIZE_AND_LOAD((*gfx)++, play->state.gfxCtx);
    gSPDisplayList((*gfx)++, dl);
}

/**
 * A chest drawn, once it's there and solid (never something Link sees but walks through): the game's chest, closed as
 * its opening's first frame has it and its lid turned by the kit (chest.lid); what's in it rising as it opens, then over
 * Link's head as he holds it up. Only drawing here
 */
static void EnMakerItem_ChestDraw(EnMakerItem* this, PlayState* play) {
    Vec3s joints[OBJECT_BOX_CHEST_LIMB_MAX];
    SkeletonHeader* skel;
    void** limbs;
    Vec3f pos;
    f32 rise;

    if ((this->phase < EN_MAKER_ITEM_PHASE_RISE) || (this->alpha == 0) || !ModSolid_IsAttached(&this->dyna)) {
        return;
    }
    SkelAnime_GetFrameData(&gBoxChestOpenAnim, 0, OBJECT_BOX_CHEST_LIMB_MAX, joints);
    joints[OBJECT_BOX_CHEST_LIMB_03].z += this->chest.lid;
    skel = Lib_SegmentedToVirtual(&gBoxChestSkel);
    limbs = Lib_SegmentedToVirtual(skel->segment);
    // Its front is the way it faces (ModChestMod's, where Link opens it): the model's back, turned half round as En_Box
    // turns it
    Matrix_RotateYS(0x8000, MTXMODE_APPLY);

    OPEN_DISPS(play->state.gfxCtx);

    if (this->alpha == 255) {
        gDPPipeSync(POLY_OPA_DISP++);
        gDPSetEnvColor(POLY_OPA_DISP++, 0, 0, 0, 255);
        gSPSegment(POLY_OPA_DISP++, 0x08, gEmptyDL);
        Gfx_SetupDL25_Opa(play->state.gfxCtx);
        POLY_OPA_DISP = SkelAnime_Draw(play, limbs, joints, NULL, EnMakerItem_ChestLimb, &this->dyna.actor,
                                       POLY_OPA_DISP);
    } else {
        gDPPipeSync(POLY_XLU_DISP++);
        Gfx_SetupDL25_Xlu(play->state.gfxCtx);
        gDPSetEnvColor(POLY_XLU_DISP++, 0, 0, 0, this->alpha);
        gSPSegment(POLY_XLU_DISP++, 0x08, sChestFadeDL);
        POLY_XLU_DISP = SkelAnime_Draw(play, limbs, joints, NULL, EnMakerItem_ChestLimb, &this->dyna.actor,
                                       POLY_XLU_DISP);
    }

    CLOSE_DISPS(play->state.gfxCtx);

    // What's in it, rising out of it in its light (the kit's sparkles), then held up over Link's head
    rise = ModReward_ChestModRise(&this->chest);
    if (rise > 0.0f) {
        pos = this->dyna.actor.world.pos;
        pos.y += 20.0f + rise * MODCHEST_RISE;
        ModGive_DrawIconEx(play, this->item, &pos, EN_MAKER_ITEM_SIZE, 0);
    }
    ModGive_Draw(&this->chest.give, play);
}

void EnMakerItem_Draw(Actor* thisx, PlayState* play) {
    EnMakerItem* this = THIS;

    if (EN_MAKER_ITEM_IS_CHEST(this->dyna.actor.params)) {
        EnMakerItem_ChestDraw(this, play);
        return;
    }
    if (this->giving) {
        // Over Link's head, once he's raised it
        ModGive_Draw(&this->chest.give, play);
        return;
    }
    ModGive_DrawIconEx(play, this->item, &this->dyna.actor.world.pos, EN_MAKER_ITEM_SIZE, 0);
}
