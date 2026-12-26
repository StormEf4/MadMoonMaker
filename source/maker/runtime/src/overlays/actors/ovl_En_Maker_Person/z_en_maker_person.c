/*
 * File: z_en_maker_person.c
 * Overlay: ovl_En_Maker_Person
 * Description: Mod - the Zelda maker's general person and signpost: its look, talk, hours and shop are its records in
 * the maker's pool (src/mod_maker.h; z_en_maker_person.h), written by makerkit from a project, so a new person needs
 * no compiler. Its params are its record's index.
 *
 * Started by tools/kit.py new-actor (--kind npc --schedule --shop) from tools/templates/npc.c.in, a person on the kit's
 * conversations (src/mod_talk.h), hours (src/mod_schedule.h) and shop (src/mod_shop.h), and kept on them: at Init its
 * records are made into the kit's own tables in this instance's memory (its ModTalkLines, ModScheduleLines and
 * ModShopItems), which the kit then runs as it runs any person's. Its look is one of a palette of the game's own people,
 * its object found in its room's object list (or asked for) and its skeleton set up once that's in: it stands where
 * it's put (or where its hours say), turns to Link when he comes near and talks. A signpost is the same with the
 * game's signpost for its look: it never turns, and its talk is read with A.
 */

#include "z_en_maker_person.h"
#include "mod_actor.h"
// The give kit first (src/mod_give.h): the shop kit draws the mod's items' icons with it, and the talk kit holds them up
#include "kit/mod_give.inc.c"
#include "kit/mod_talk.inc.c"
#include "kit/mod_shop.inc.c"
#include "kit/mod_schedule.inc.c"
// The skeleton kit with its turns from code (ModSkel_Turns): its head's turn toward Link on its look's own head limb;
// and a cutscene's pose laid over its animation (ModSkel_Pose: the pose layer, mod_pose.h)
#define MODSKEL_TURNS
#define MODSKEL_POSE
#include "kit/mod_anim.inc.c"
// Any of the game's models as its look (mod_maker_model.h)
#include "kit/maker_model.inc.c"

// Its looks' bodies: the game's own, named by symbol (nothing of them in the repo: the build reads them from the user's
// ROM)
#include "assets/objects/object_daiku/object_daiku.h"
#include "assets/objects/object_ah/object_ah.h"
#include "assets/objects/object_ma1/object_ma1.h"
#include "assets/objects/object_bba/object_bba.h"
#include "assets/objects/object_oF1d_map/object_oF1d_map.h"
#include "assets/objects/object_zo/object_zo.h"
#include "assets/objects/object_dnt/object_dnt.h"
#include "assets/objects/object_mk/object_mk.h"
#include "assets/objects/object_kanban/object_kanban.h"

// Lock-on (Tatl's hint is read off the actor Link targets) and friendly (no battle music); both culling flags, always:
// without them an actor outside its culling volume doesn't update at all, so it would stop talking or turning as soon
// as the camera turns away (z_actor.c:2734-2741; every actor of the mod's has had both since its first boss, 230e826)
#define FLAGS \
    (ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_FRIENDLY | ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((EnMakerPerson*)thisx)

void EnMakerPerson_Init(Actor* thisx, PlayState* play);
void EnMakerPerson_Destroy(Actor* thisx, PlayState* play);
void EnMakerPerson_Update(Actor* thisx, PlayState* play);
void EnMakerPerson_Draw(Actor* thisx, PlayState* play);

// Its object is GAMEPLAY_KEEP, always loaded, so it's spawned whatever its look: an actor whose object isn't loaded is
// killed every frame (z_actor.c:2645-2646). Its look's object becomes its own once it's in (EnMakerPerson_Update).
// ACTORCAT_NPC: a person
ActorProfile En_Maker_Person_Profile = {
    /**/ ACTOR_EN_MAKER_PERSON,
    /**/ ACTORCAT_NPC,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnMakerPerson),
    /**/ EnMakerPerson_Init,
    /**/ EnMakerPerson_Destroy,
    /**/ EnMakerPerson_Update,
    /**/ EnMakerPerson_Draw,
};

#define EN_MAKER_PERSON_TALK_RANGE 80.0f  // Link this close (and free) is offered a talk (its record's range, if set)
#define EN_MAKER_PERSON_LOOK_RANGE 240.0f // Link this close is turned to
// Its counter (a shopkeeper's): the middle of its top, this far in front of where it's put and this high, the items
// on offer in a row along it (the template's)
#define EN_MAKER_PERSON_COUNTER_AHEAD 70.0f
#define EN_MAKER_PERSON_COUNTER_TOP 40.0f

// A look of the palette
typedef struct EnMakerPersonLook {
    /* 0x00 */ s16 objectId;
    /* 0x02 */ s16 eyes;     // Its eyes' height over its feet, world units at its own size: its focus (the text box
                             // and the lock-on arrow are placed by it)
    /* 0x04 */ FlexSkeletonHeader* skel; // NULL: the signpost, its display lists
    /* 0x08 */ AnimationHeader* anim;    // Its idle, looping
    /* 0x0C */ AnimationHeader* talk;    // Its talking animation, looping while a talk is on (EN_MAKER_PERSON_TALK_*)
    /* 0x10 */ void (*setup)(GraphicsContext* gfxCtx); // The setup display list its vanilla actor's Draw sets up
    /* 0x14 */ TexturePtr seg[3];        // Segments 8, 9 and 10 as its vanilla actor's Draw sets them (its eyes, a
                                         // mouth, a bandana: the first of each), NULL for none
    /* 0x20 */ u8 env[4];                // Its environment colour (alpha 0: not set)
    /* 0x24 */ s16 radius;   // Its cylinder, its vanilla actor's
    /* 0x26 */ s16 height;
    /* 0x28 */ u8 turns;     // It turns to Link (a signpost doesn't)
    /* 0x29 */ u8 noDL0C;    // Segment 12 an empty display list (the Zora's, sTransparencyDlist's end in En_Zo)
    /* 0x2A */ s8 head;      // Its head's limb (<PFX>_LIMB_*, from 1), turned toward Link; 0: none
    /* 0x2B */ s8 yaw;       // Where its vanilla actor's limb callback adds its head's yaw and pitch: an axis of the
    /* 0x2C */ s8 pitch;     // limb's own (EN_MAKER_PERSON_AXIS_*, negative the other way)
    /* 0x30 */ AnimationHeader* walk; // Its walk, looping, as a cutscene walks it (NULL: it glides, as it stands)
    /* 0x34 */ AnimationHeader* run;  // Its run (NULL: its walk)
    /* 0x38 */ u8 rig[MODPOSE_JOINTS]; // Its limb for each of a pose's joints (MODPOSE_*, from 1; 0: it has none)
} EnMakerPersonLook;

// Each skeleton's joint tables fit its own: its limbs and the root
static_assert(OBJECT_DAIKU_LIMB_MAX <= EN_MAKER_PERSON_LIMBS, "a look's skeleton has more limbs than the tables");
static_assert(OBJECT_AH_LIMB_MAX <= EN_MAKER_PERSON_LIMBS, "a look's skeleton has more limbs than the tables");
static_assert(ROMANI_LIMB_MAX <= EN_MAKER_PERSON_LIMBS, "a look's skeleton has more limbs than the tables");
static_assert(BOMB_SHOP_LADY_LIMB_MAX <= EN_MAKER_PERSON_LIMBS, "a look's skeleton has more limbs than the tables");
static_assert(GORON_LIMB_MAX <= EN_MAKER_PERSON_LIMBS, "a look's skeleton has more limbs than the tables");
static_assert(ZORA_LIMB_MAX <= EN_MAKER_PERSON_LIMBS, "a look's skeleton has more limbs than the tables");
static_assert(BUSINESS_SCRUB_LIMB_MAX <= EN_MAKER_PERSON_LIMBS, "a look's skeleton has more limbs than the tables");
static_assert(MARINE_RESEARCHER_LIMB_MAX <= EN_MAKER_PERSON_LIMBS, "a look's skeleton has more limbs than the tables");

// Its records' sizes, as makerkit packs them (the manifest has them for makerkit)
static_assert(sizeof(ModMakerPersonRec) == 0x20, "ModMakerPersonRec's size is makerkit's");
static_assert(sizeof(ModMakerTalkRec) == 0x10, "ModMakerTalkRec's size is makerkit's");
static_assert(sizeof(ModMakerHoursRec) == 0x24, "ModMakerHoursRec's size is makerkit's");
static_assert(sizeof(ModMakerShopRec) == 0x10, "ModMakerShopRec's size is makerkit's");

// A shop's item's line that hands it over: its third of four (src/mod_shop.h: its box, its price, it given, its flag)
#define EN_MAKER_PERSON_SHOP_GIVEN 2

// The palette (EN_MAKER_PERSON_LOOK_*'s order): each look as its vanilla actor's Init and Draw have it (its skeleton, its
// first animation, its setup, its segments, its cylinder and focus), with its talking animation and its head: the limb
// its vanilla actor turns toward Link in its limb callback, and the axes it adds the turn to there (the carpenter's,
// Romani's and the researcher's add it to the limb's turn, the Zora's and the bomb shop lady's turn the limb's matrix
// the same way; Anju's mother's and the Goron's set the head's turn in the world's axes, whose head limbs lie as
// Romani's: its x up the neck, so a yaw about x and a pitch about z). A business scrub has no head of its own to turn
static EnMakerPersonLook sLooks[EN_MAKER_PERSON_LOOKS] = {
    { EN_MAKER_PERSON_OBJECT_MAN, 65, &object_daiku_Skel_00A850, &object_daiku_Anim_002FA0, &EN_MAKER_PERSON_TALK_MAN,
      Gfx_SetupDL25_Opa, { NULL, NULL, NULL }, { 170, 10, 70, 255 }, 20, 60, true, false, OBJECT_DAIKU_LIMB_0F, EN_MAKER_PERSON_AXIS_X, EN_MAKER_PERSON_AXIS_Z,
      NULL, &object_daiku_Anim_000C44,
      { OBJECT_DAIKU_LIMB_01, OBJECT_DAIKU_LIMB_08, OBJECT_DAIKU_LIMB_0F, OBJECT_DAIKU_LIMB_09, OBJECT_DAIKU_LIMB_0A, OBJECT_DAIKU_LIMB_0B, OBJECT_DAIKU_LIMB_0C, OBJECT_DAIKU_LIMB_0D, OBJECT_DAIKU_LIMB_0E, OBJECT_DAIKU_LIMB_02, OBJECT_DAIKU_LIMB_03, OBJECT_DAIKU_LIMB_04, OBJECT_DAIKU_LIMB_05, OBJECT_DAIKU_LIMB_06, OBJECT_DAIKU_LIMB_07 } },
    { EN_MAKER_PERSON_OBJECT_WOMAN, 60, &object_ah_Skel_009E70, &object_ah_Anim_001860, &EN_MAKER_PERSON_TALK_WOMAN,
      Gfx_SetupDL25_Opa, { object_ah_Tex_006D70, object_ah_Tex_008D70, NULL }, { 0, 0, 0, 0 }, 10, 68, true, false,
      OBJECT_AH_LIMB_07, EN_MAKER_PERSON_AXIS_X, EN_MAKER_PERSON_AXIS_Z,
      NULL, NULL,
      { OBJECT_AH_LIMB_01, OBJECT_AH_LIMB_02, OBJECT_AH_LIMB_07, OBJECT_AH_LIMB_03, OBJECT_AH_LIMB_04, 0, OBJECT_AH_LIMB_05, OBJECT_AH_LIMB_06, 0, OBJECT_AH_LIMB_09, OBJECT_AH_LIMB_0A, OBJECT_AH_LIMB_0B, OBJECT_AH_LIMB_0C, OBJECT_AH_LIMB_0D, OBJECT_AH_LIMB_0E } },
    { EN_MAKER_PERSON_OBJECT_CHILD, 40, &gRomaniSkel, &gRomaniIdleAnim, &EN_MAKER_PERSON_TALK_CHILD, Gfx_SetupDL25_Opa,
      { gRomaniEyeOpenTex, gRomaniMouthHappyTex, NULL }, { 0, 0, 0, 0 }, 18, 46, true, false, ROMANI_LIMB_HEAD, EN_MAKER_PERSON_AXIS_X,
      EN_MAKER_PERSON_AXIS_Z,
      &gRomaniWalkAnim, &gRomaniRunAnim,
      { ROMANI_LIMB_ROOT, ROMANI_LIMB_TORSO, ROMANI_LIMB_HEAD, ROMANI_LIMB_LEFT_UPPER_ARM, ROMANI_LIMB_LEFT_FOREARM, ROMANI_LIMB_LEFT_HAND, ROMANI_LIMB_RIGHT_UPPER_ARM, ROMANI_LIMB_RIGHT_FOREARM, ROMANI_LIMB_RIGHT_HAND, ROMANI_LIMB_LEFT_THIGH, ROMANI_LIMB_LEFT_SHIN, ROMANI_LIMB_LEFT_FOOT, ROMANI_LIMB_RIGHT_THIGH, ROMANI_LIMB_RIGHT_SHIN, ROMANI_LIMB_RIGHT_FOOT } },
    { EN_MAKER_PERSON_OBJECT_OLD_WOMAN, 55, &gBombShopLadySkel, &gBombShopLadyIdleAnim, &EN_MAKER_PERSON_TALK_OLD_WOMAN,
      Gfx_SetupDL37_Opa, { gBombShopLadyEyeTex, NULL, NULL }, { 0, 0, 0, 0 }, 18, 64, true, false,
      BOMB_SHOP_LADY_LIMB_NECK, EN_MAKER_PERSON_AXIS_X, EN_MAKER_PERSON_AXIS_Z,
      &gBombShopLadyWalkingHoldingBagAnim, NULL,
      { BOMB_SHOP_LADY_LIMB_UPPER_LEGS, BOMB_SHOP_LADY_LIMB_UPPER_ROOT, BOMB_SHOP_LADY_LIMB_NECK, BOMB_SHOP_LADY_LIMB_LEFT_UPPER_ARM, BOMB_SHOP_LADY_LIMB_LEFT_LOWER_ARM_ROOT, BOMB_SHOP_LADY_LIMB_LEFT_HAND, BOMB_SHOP_LADY_LIMB_RIGHT_UPPER_ARM, BOMB_SHOP_LADY_LIMB_RIGHT_LOWER_ARM_ROOT, BOMB_SHOP_LADY_LIMB_RIGHT_HAND, 0, 0, 0, 0, 0, 0 } },
    { EN_MAKER_PERSON_OBJECT_GORON, 75, &gGoronSkel, &gGoronStandingIdleAnim, &EN_MAKER_PERSON_TALK_GORON,
      Gfx_SetupDL25_Opa, { gGoronEyeOpenTex, NULL, NULL }, { 0, 0, 0, 0 }, 30, 80, true, false, GORON_LIMB_HEAD, EN_MAKER_PERSON_AXIS_X,
      EN_MAKER_PERSON_AXIS_Z,
      NULL, NULL,
      { GORON_LIMB_ROOT, GORON_LIMB_BODY, GORON_LIMB_HEAD, GORON_LIMB_LEFT_UPPER_ARM, GORON_LIMB_LEFT_FOREARM, GORON_LIMB_LEFT_HAND, GORON_LIMB_RIGHT_UPPER_ARM, GORON_LIMB_RIGHT_FOREARM, GORON_LIMB_RIGHT_HAND, GORON_LIMB_LEFT_THIGH, GORON_LIMB_LEFT_SHIN, GORON_LIMB_LEFT_FOOT, GORON_LIMB_RIGHT_THIGH, GORON_LIMB_RIGHT_SHIN, GORON_LIMB_RIGHT_FOOT } },
    { EN_MAKER_PERSON_OBJECT_ZORA, 65, &gZoraSkel, &gZoraIdleAnim, &EN_MAKER_PERSON_TALK_ZORA, Gfx_SetupDL25_Opa,
      { gZoraEyeOpenTex, NULL, NULL }, { 0, 0, 0, 255 }, 18, 64, true, true, ZORA_LIMB_HEAD, EN_MAKER_PERSON_AXIS_X, EN_MAKER_PERSON_AXIS_Z,
      &gZoraWalkAnim, &gZoraRunAnim,
      { ZORA_LIMB_PELVIS, ZORA_LIMB_TORSO, ZORA_LIMB_HEAD, ZORA_LIMB_LEFT_UPPER_ARM, ZORA_LIMB_LEFT_FOREARM, ZORA_LIMB_LEFT_HAND, ZORA_LIMB_RIGHT_UPPER_ARM, ZORA_LIMB_RIGHT_FOREARM, ZORA_LIMB_RIGHT_HAND, ZORA_LIMB_LEFT_THIGH, ZORA_LIMB_LEFT_SHIN, ZORA_LIMB_LEFT_FOOT, ZORA_LIMB_RIGHT_THIGH, ZORA_LIMB_RIGHT_SHIN, ZORA_LIMB_RIGHT_FOOT } },
    { EN_MAKER_PERSON_OBJECT_DEKU, 40, &gBusinessScrubSkel, &gBusinessScrubStandingAnim, &EN_MAKER_PERSON_TALK_DEKU,
      Gfx_SetupDL25_Opa, { NULL, NULL, NULL }, { 0, 0, 0, 0 }, 27, 32, true, false, 0, 0, 0,
      &gBusinessScrubWalkAnim, NULL,
      { BUSINESS_SCRUB_LIMB_ROOT, 0, BUSINESS_SCRUB_LIMB_HEAD, BUSINESS_SCRUB_LIMB_LEFT_UPPER_ARM, BUSINESS_SCRUB_LIMB_LEFT_FOREARM, BUSINESS_SCRUB_LIMB_LEFT_HAND, BUSINESS_SCRUB_LIMB_RIGHT_UPPER_ARM, BUSINESS_SCRUB_LIMB_RIGHT_FOREARM, BUSINESS_SCRUB_LIMB_RIGHT_HAND_HAT, BUSINESS_SCRUB_LIMB_LEFT_THIGH, BUSINESS_SCRUB_LIMB_LEFT_SHIN, BUSINESS_SCRUB_LIMB_LEFT_FOOT, BUSINESS_SCRUB_LIMB_RIGHT_THIGH, BUSINESS_SCRUB_LIMB_RIGHT_SHIN, BUSINESS_SCRUB_LIMB_RIGHT_FOOT } },
    { EN_MAKER_PERSON_OBJECT_SCHOLAR, 60, &gMarineResearcherSkel, &gMarineResearcherIdleAnim,
      &EN_MAKER_PERSON_TALK_SCHOLAR, Gfx_SetupDL25_Opa, { NULL, NULL, NULL }, { 0, 0, 0, 0 }, 30, 40, true, false,
      MARINE_RESEARCHER_LIMB_HEAD, -EN_MAKER_PERSON_AXIS_Y, EN_MAKER_PERSON_AXIS_Z,
      NULL, NULL,
      { MARINE_RESEARCHER_LIMB_LOWER_TORSO, MARINE_RESEARCHER_LIMB_MID_TORSO, MARINE_RESEARCHER_LIMB_HEAD, MARINE_RESEARCHER_LIMB_LEFT_SHOULDER, MARINE_RESEARCHER_LIMB_LEFT_ARM, MARINE_RESEARCHER_LIMB_LEFT_HAND, MARINE_RESEARCHER_LIMB_RIGHT_SHOULDER, MARINE_RESEARCHER_LIMB_RIGHT_ARM, MARINE_RESEARCHER_LIMB_RIGHT_HAND, 0, 0, 0, 0, 0, 0 } },
    { EN_MAKER_PERSON_OBJECT_SIGN, 40, NULL, NULL, NULL, Gfx_SetupDL25_Opa, { NULL, NULL, NULL }, { 0, 0, 0, 0 }, 20,
      50, false, false, 0, 0, 0,
      NULL, NULL,
      { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 } },
};

// The signpost's pieces, whole (En_Kanban's display lists, after its material), drawn as En_Kanban draws a whole sign
static Gfx* sSignDLs[] = {
    gSignUpperSideLeftModelDL,  gSignLeftSideUpperModelDL, gSignLeftSideLowerModelDL,  gSignRightSideUpperModelDL,
    gSignRightSideLowerModelDL, gSignLowerSideLeftModelDL, gSignUpperSideRightModelDL, gSignLowerSideRightModelDL,
    gSignPostUpperModelDL,      gSignPostLowerModelDL,     gSignPostStandModelDL,
};
// Its model sits this far back of its place (model units), as En_Kanban's whole sign is drawn
#define EN_MAKER_PERSON_SIGN_BACK -100.0f

static Gfx sEmptyDL[] = {
    gsSPEndDisplayList(),
};

static ColliderCylinderInit sCylinderInit = {
    {
        COL_MATERIAL_HIT3,
        AT_NONE,
        AC_NONE,
        OC1_ON | OC1_TYPE_ALL,
        OC2_TYPE_1,
        COLSHAPE_CYLINDER,
    },
    {
        ELEM_MATERIAL_UNK0,
        { 0x00000000, 0x00, 0x00 },
        { 0x00000000, 0x00, 0x00 },
        ATELEM_NONE,
        ACELEM_NONE,
        OCELEM_ON,
    },
    { 18, 64, 0, { 0, 0, 0 } },
};

// The look a model stands for (EnMakerPerson_Look), made from its record each time it's asked
static EnMakerPersonLook sModelLook;

/**
 * Its look: one of the palette's, or (LOOK_MODEL) what its model's box says of one, with no skeleton of the palette's
 */
static EnMakerPersonLook* EnMakerPerson_Look(EnMakerPerson* this) {
    ModMakerModelRec* rec = &this->model.rec;

    if (this->rec.look != EN_MAKER_PERSON_LOOK_MODEL) {
        return &sLooks[this->rec.look];
    }
    bzero(&sModelLook, sizeof(EnMakerPersonLook));
    sModelLook.objectId = rec->objectId;
    sModelLook.height = CLAMP(rec->box[4], 10, 2000);
    sModelLook.eyes = sModelLook.height * 0.85f;
    sModelLook.radius = CLAMP(0.2f * ((rec->box[3] - rec->box[0]) + (rec->box[5] - rec->box[2])), 8.0f, 1000.0f);
    sModelLook.turns = (rec->kind != MAKER_MODEL_LISTS);
    return &sModelLook;
}

/**
 * Whether a record's text is one of the project's messages (the text bank's)
 */
static s32 EnMakerPerson_TextOk(u16 text) {
    return (text >= MOD_MAKER_TEXT_FIRST) && (text < MOD_MAKER_TEXT_FIRST + gModMaker.header.textCount);
}

/**
 * Whether a record's item is one a person can give or sell: a GI_* of the game's, or one of the maker's items (a line
 * of the item registry's: ITEM_MOD_MAKER_*, the items part's slots)
 */
static s32 EnMakerPerson_ItemOk(s16 item) {
    return ((item > GI_NONE) && (item < GI_MAX)) || (MOD_ITEM_IS_OWN_ID(item) && ModItem_IsModItem(item));
}

/**
 * A head's turn (an angle) added to its limb's turn on one of the limb's own axes (EN_MAKER_PERSON_AXIS_*, negative the
 * other way; 0: none)
 */
static void EnMakerPerson_Axis(Vec3s* rot, s32 axis, s16 angle) {
    s16* at;

    if (axis == 0) {
        return;
    }
    at = (ABS(axis) == EN_MAKER_PERSON_AXIS_X) ? &rot->x : (ABS(axis) == EN_MAKER_PERSON_AXIS_Y) ? &rot->y : &rot->z;
    *at += (axis < 0) ? -angle : angle;
}

/**
 * A flag a record names as a place in its ModFlag list (the same flag twice is one place): -1 for none, or no room
 */
static s32 EnMakerPerson_Flag(EnMakerPerson* this, const ModMakerFlag* flag) {
    ModFlag f;
    s32 i;

    ModMaker_Flag(flag, &f);
    if (f.kind == MOD_FLAG_NONE) {
        return -1;
    }
    for (i = 0; i < this->flagCount; i++) {
        if ((this->flags[i].kind == f.kind) && (this->flags[i].id == f.id)) {
            return i;
        }
    }
    if (this->flagCount >= EN_MAKER_PERSON_FLAGS) {
        return -1;
    }
    this->flags[this->flagCount] = f;
    return this->flagCount++;
}

/**
 * A test that a record's flag is set, as a place in its ModCond list (any scene and layer: it's asked wherever it
 * stands): -1 for none, or no room
 */
static s32 EnMakerPerson_Cond(EnMakerPerson* this, const ModMakerFlag* flag) {
    ModCond* cond;
    ModFlag f;

    ModMaker_Flag(flag, &f);
    if ((f.kind == MOD_FLAG_NONE) || (this->condCount >= EN_MAKER_PERSON_CONDS)) {
        return -1;
    }
    cond = &this->conds[this->condCount];
    bzero(cond, sizeof(ModCond));
    cond->flags = MODCOND_ANY_SCENE | MODCOND_ANY_LAYER;
    cond->need = f;
    cond->unless.kind = MOD_FLAG_NONE;
    return this->condCount++;
}

/**
 * Its talk's records made into the kit's lines (lines 0 on), each refused that it can't be (an END: the talk ends
 * there). `kinds` keeps each record's own kind, for the lines that go to its shop
 */
static void EnMakerPerson_ReadTalk(EnMakerPerson* this, PlayState* play, u8* kinds) {
    ModMakerTalkRec rec;
    ModTalkLine* line;
    s32 count = MIN(this->rec.talkCount, EN_MAKER_PERSON_TALK_MAX);
    s32 i;
    s32 k;
    s32 n;

    this->lineCount = count;
    for (i = 0; i < count; i++) {
        line = &this->lines[i];
        bzero(line, sizeof(ModTalkLine));
        line->next[0] = line->next[1] = line->next[2] = MODTALK_DONE;
        kinds[i] = EN_MAKER_PERSON_DO_END;
        if (!ModMaker_Record(MOD_MAKER_TABLE_TALKS, this->rec.talkFirst + i, &rec, sizeof(rec))) {
            continue;
        }
        for (k = 0; k < 3; k++) {
            line->next[k] = (rec.next[k] < count) ? rec.next[k] : MODTALK_DONE;
        }
        kinds[i] = rec.what;
        switch (rec.what) {
            case EN_MAKER_PERSON_DO_SAY:
            case EN_MAKER_PERSON_DO_ASK:
                if (EnMakerPerson_TextOk(rec.text)) {
                    line->what = (rec.what == EN_MAKER_PERSON_DO_SAY) ? MODTALK_SAY : MODTALK_ASK;
                    line->text = rec.text;
                }
                break;

            case EN_MAKER_PERSON_DO_IF:
                n = EnMakerPerson_Cond(this, &rec.flag);
                if (n >= 0) {
                    line->what = MODTALK_IF;
                    line->cond = n;
                }
                break;

            case EN_MAKER_PERSON_DO_GIVE:
                // A game item is held up with its fanfare as its box closes; one of the maker's by the give kit (its
                // ModGive, this->give), given as it's held up, before Link is let go, its box the item's own
                if (EnMakerPerson_ItemOk(rec.item)) {
                    line->what = MODTALK_GIVE;
                    line->item = rec.item;
                    line->text = (MOD_ITEM_IS_OWN_ID(rec.item) && EnMakerPerson_TextOk(rec.text)) ? rec.text : 0;
                }
                break;

            case EN_MAKER_PERSON_DO_PAY:
                line->what = MODTALK_PAY;
                line->price = CLAMP(rec.amount, 0, EN_MAKER_PERSON_RUPEES_MAX);
                break;

            case EN_MAKER_PERSON_DO_SET:
                n = EnMakerPerson_Flag(this, &rec.flag);
                if (n >= 0) {
                    line->what = MODTALK_FLAG;
                    line->flag = n;
                }
                break;

            // Its own steps (EnMakerPerson_Step): an EVENT line whose `item` is the step, `price` its amount
            case EN_MAKER_PERSON_DO_CLEAR:
                n = EnMakerPerson_Flag(this, &rec.flag);
                if (n >= 0) {
                    line->what = MODTALK_EVENT;
                    line->item = EN_MAKER_PERSON_STEP_CLEAR;
                    line->flag = n;
                }
                break;

            case EN_MAKER_PERSON_DO_RUPEES:
                line->what = MODTALK_EVENT;
                line->item = EN_MAKER_PERSON_STEP_RUPEES;
                line->price = CLAMP(rec.amount, 0, EN_MAKER_PERSON_RUPEES_MAX);
                break;

            case EN_MAKER_PERSON_DO_HEAL:
                line->what = MODTALK_EVENT;
                line->item = EN_MAKER_PERSON_STEP_HEAL;
                line->price = CLAMP(rec.amount, 0, EN_MAKER_PERSON_HEAL_MAX);
                break;

            default:
                // END, SHOP (a line going here goes to the shop's welcome), or a kind this runtime hasn't: the end
                break;
        }
    }
}

/**
 * Its stock's records made into the shop kit's items, and its shop's lines into its conversation after its own talk's
 * (ModShop_Init). Anything it can't sell is left out; with nothing to sell, or its boxes not the project's, no shop
 */
static void EnMakerPerson_ReadShop(EnMakerPerson* this, PlayState* play) {
    ModMakerShopRec rec;
    ModShopItem* item;
    u16 got[MODSHOP_STOCK_MAX];
    s32 count = MIN(this->rec.shopCount, MODSHOP_STOCK_MAX);
    s32 i;
    s32 n = 0;
    s32 f;

    this->stockCount = 0;
    for (i = 0; i < ARRAY_COUNT(this->rec.shopText); i++) {
        if (!EnMakerPerson_TextOk(this->rec.shopText[i])) {
            return;
        }
    }
    for (i = 0; i < count; i++) {
        if (!ModMaker_Record(MOD_MAKER_TABLE_SHOPS, this->rec.shopFirst + i, &rec, sizeof(rec)) ||
            !EnMakerPerson_ItemOk(rec.item) || !EnMakerPerson_TextOk(rec.text)) {
            continue;
        }
        item = &this->stock[n];
        item->item = rec.item;
        item->price = CLAMP(rec.price, 0, EN_MAKER_PERSON_RUPEES_MAX);
        item->text = rec.text;
        item->once = MODSHOP_NONE;
        item->cond = MODSHOP_NONE;
        if (rec.once.kind != MOD_FLAG_NONE) {
            f = EnMakerPerson_Flag(this, &rec.once);
            if (f < 0) {
                continue;
            }
            item->once = f;
        }
        // On the counter: a game item's get-item model (its object asked for by the shop kit), one of the maker's its
        // icon (the item registry's)
        item->object =
            (!MOD_ITEM_IS_OWN_ID(rec.item) && (rec.object > 0) && (rec.object < OBJECT_ID_MAX)) ? rec.object : 0;
        item->drawId = (item->object != 0) ? rec.drawId : GID_NONE;
        got[n] = (MOD_ITEM_IS_OWN_ID(rec.item) && EnMakerPerson_TextOk(rec.got)) ? rec.got : 0;
        n++;
    }
    if (n == 0) {
        return;
    }
    this->stockCount = n;
    this->shopTexts.welcome = this->rec.shopText[0];
    this->shopTexts.noRoom = this->rec.shopText[1];
    this->shopTexts.noMoney = this->rec.shopText[2];
    this->shopTexts.thanks = this->rec.shopText[3];
    this->shopTexts.soldOut = this->rec.shopText[4];
    ModShop_Init(&this->shop, this->lines, this->lineCount, this->stock, n, &this->shopTexts, this->conds, this->flags);
    // One of the maker's items handed over is held up with its own box (its GIVE line's `text`, the give kit's)
    for (i = 0; i < n; i++) {
        this->lines[this->lineCount + MODSHOP_LINE_ITEMS + (MODSHOP_ITEM_LINES * i) + EN_MAKER_PERSON_SHOP_GIVEN].text =
            got[i];
    }
}

/**
 * Its hours' records made into the schedule kit's lines (and their paths, in the world): false with none (always here)
 */
static s32 EnMakerPerson_ReadHours(EnMakerPerson* this, PlayState* play) {
    ModMakerHoursRec rec;
    ModScheduleLine* hour;
    ModPath* path;
    s32 count = MIN(this->rec.hoursCount, EN_MAKER_PERSON_HOURS_MAX);
    s32 i;
    s32 k;
    s32 n;

    this->hourCount = 0;
    for (i = 0; i < count; i++) {
        if (!ModMaker_Record(MOD_MAKER_TABLE_HOURS, this->rec.hoursFirst + i, &rec, sizeof(rec))) {
            break;
        }
        hour = &this->hours[this->hourCount];
        hour->days = rec.days & (MODSCHEDULE_DAY_1 | MODSCHEDULE_DAY_2 | MODSCHEDULE_DAY_3);
        hour->from = rec.from;
        hour->to = rec.to;
        hour->scene = MODSCHEDULE_ANY_SCENE;
        hour->room = MODSCHEDULE_ANY_ROOM;
        hour->cond = MODSCHEDULE_ALWAYS;
        if (rec.need.kind != MOD_FLAG_NONE) {
            n = EnMakerPerson_Cond(this, &rec.need);
            if (n < 0) {
                continue;
            }
            hour->cond = n;
        }
        n = MIN(rec.points, EN_MAKER_PERSON_POINTS);
        if (n == 0) {
            hour->path = MODSCHEDULE_HOME;
            hour->doing = EN_MAKER_PERSON_STAND;
        } else {
            // A path of its own, in the world (MODPATH's): a spot, or a walk from its first point to its last
            for (k = 0; k < n; k++) {
                this->points[this->hourCount][k] = rec.point[k];
            }
            path = &this->paths[this->hourCount];
            path->count = n;
            path->additionalPathIndex = ADDITIONAL_PATH_INDEX_NONE;
            path->customValue = 0;
            path->points = this->points[this->hourCount];
            hour->path = this->hourCount;
            hour->doing = (n > 1) ? EN_MAKER_PERSON_WALK : EN_MAKER_PERSON_STAND;
        }
        this->hourCount++;
    }
    return this->hourCount != 0;
}

void EnMakerPerson_Init(Actor* thisx, PlayState* play) {
    EnMakerPerson* this = THIS;
    EnMakerPersonLook* look;
    ModTalkLine* line;
    u8 kinds[EN_MAKER_PERSON_TALK_MAX];
    f32 scale;
    s32 own;
    s32 i;
    s32 k;

    // A passive Init: it runs inside Actor_Spawn, even in stopped time, and Destroy runs after an Init that
    // kills itself. So Init only sets this instance up, from its records: no talk starts here (03abc77, 7d534bc).
    // No project, no such record, or a look this runtime hasn't: it isn't there
    if (!ModMaker_Record(MOD_MAKER_TABLE_PEOPLE, this->actor.params, &this->rec, sizeof(ModMakerPersonRec)) ||
        ((this->rec.look >= EN_MAKER_PERSON_LOOKS) && (this->rec.look != EN_MAKER_PERSON_LOOK_MODEL)) ||
        ((this->rec.look == EN_MAKER_PERSON_LOOK_MODEL) && !ModMakerModel_Init(&this->model, play, this->rec.model))) {
        Actor_Kill(&this->actor);
        return;
    }
    own = (this->rec.look == EN_MAKER_PERSON_LOOK_MODEL);
    look = EnMakerPerson_Look(this);
    // Its look's object: in its room's object list (makerkit puts it there), or asked for; none to be had, it isn't
    // there. It becomes its own once it's in (an actor whose object isn't in is killed: z_actor.c)
    this->slot = own ? this->model.slot : ModObject_Request(play, look->objectId);
    if (this->slot <= OBJECT_SLOT_NONE) {
        Actor_Kill(&this->actor);
        return;
    }
    if ((this->rec.scale < 10) || (this->rec.scale > 1000)) {
        this->rec.scale = 100;
    }
    scale = (own ? MAKER_MODEL_UNIT : 0.01f) * this->rec.scale / 100.0f;
    Actor_SetScale(&this->actor, scale);
    // The game draws the shadow at its scale times this: the same size in the world at every size. None for a sign
    ActorShape_Init(&this->actor.shape, 0.0f, ((look->skel != NULL) || look->turns) ? ActorShadow_DrawCircle : NULL,
                    20.0f * 0.01f / scale);
    Collider_InitAndSetCylinder(play, &this->collider, &this->actor, &sCylinderInit);
    this->collider.dim.radius = look->radius * this->rec.scale / 100;
    this->collider.dim.height = look->height * this->rec.scale / 100;

    // Its talk, its shop after it, and the lines that go to the shop sent to its welcome
    EnMakerPerson_ReadTalk(this, play, kinds);
    EnMakerPerson_ReadShop(this, play);
    for (i = 0; i < this->lineCount; i++) {
        line = &this->lines[i];
        for (k = 0; k < 3; k++) {
            if ((line->next[k] != MODTALK_DONE) && (kinds[line->next[k]] == EN_MAKER_PERSON_DO_SHOP)) {
                line->next[k] = (this->stockCount != 0) ? (this->lineCount + MODSHOP_LINE_WELCOME) : MODTALK_DONE;
            }
        }
    }
    if (this->lineCount != 0) {
        this->start = 0;
        if (kinds[0] == EN_MAKER_PERSON_DO_SHOP) {
            this->start = (this->stockCount != 0) ? (this->lineCount + MODSHOP_LINE_WELCOME) : MODTALK_DONE;
        }
    } else {
        this->start = (this->stockCount != 0) ? (this->lineCount + MODSHOP_LINE_WELCOME) : MODTALK_DONE;
    }
    ModTalk_Init(&this->talk, this->lines, this->conds, this->flags);
    // A mod item it gives is held up (src/mod_give.h): its hold let go by ModTalk_End in Destroy
    this->talk.give = &this->give;
    // Tatl's C-up hint on a person while Link targets it (new-text --tatl-hint); none on a signpost
    if ((look->skel != NULL) || look->turns) {
        ModTatl_SetHint(&this->actor, MOD_EN_MAKER_PERSON_HINT_PERSON);
    }
    this->actor.gravity = -2.0f;
    // Its hours (src/mod_schedule.h): put where the clock says, or hidden, before it's ever drawn. Last: it keeps the
    // draw and lock-on it was set up with, to give back as it comes back
    this->here = true;
    if (EnMakerPerson_ReadHours(this, play)) {
        ModSchedule_Init(&this->schedule, this->hours, this->hourCount, this->conds, this->paths, play, &this->actor);
        this->here = ModSchedule_Here(&this->schedule);
    }
}

void EnMakerPerson_Destroy(Actor* thisx, PlayState* play) {
    EnMakerPerson* this = THIS;

    // Whatever it started ends here, and only what it started: its box closed if it's up, and nothing of the game's
    // left pointing at it (a room change, a scene change, killed in Init; a883bc7, 518b83d)
    Collider_DestroyCylinder(play, &this->collider);
    ModMakerModel_Destroy(&this->model, play);
    ModTalk_End(&this->talk, play, &this->actor);
}

/**
 * Its own step at an EVENT line of its talk, done at once: rupees given, health given, a flag cleared
 */
static void EnMakerPerson_Step(EnMakerPerson* this, PlayState* play) {
    const ModTalkLine* line = &this->lines[this->talk.line];

    switch (line->item) {
        case EN_MAKER_PERSON_STEP_RUPEES:
            Rupees_ChangeBy(line->price);
            Audio_PlaySfx(NA_SE_SY_GET_RUPY);
            break;

        case EN_MAKER_PERSON_STEP_HEAL:
            Health_ChangeBy(play, line->price);
            Audio_PlaySfx(NA_SE_SY_HP_RECOVER);
            break;

        case EN_MAKER_PERSON_STEP_CLEAR:
            ModFlag_Clear(play, &this->flags[line->flag]);
            break;

        default:
            break;
    }
    if (this->steps < 0xFF) {
        this->steps++;
    }
}

static void EnMakerPerson_ActKey(EnMakerPerson* this, s32 k) {
    this->actKey = k;
    ModMaker_Record(MOD_MAKER_TABLE_POSE_KEYS, this->rec.actFirst + k, &this->actKeys[0], sizeof(ModMakerPoseKeyRec));
    if (k + 1 < this->rec.actCount) {
        ModMaker_Record(MOD_MAKER_TABLE_POSE_KEYS, this->rec.actFirst + k + 1, &this->actKeys[1],
                        sizeof(ModMakerPoseKeyRec));
    }
}

static s16 EnMakerPerson_ActPart(EnMakerPerson* this, s16 a, s16 b, f32 p) {
    return (a + (s16)(b - a) * p) * this->actPart;
}

/**
 * What it does as it stands (its record's act): a move of the maker's own, its keys eased from one to the next and
 * round again, laid over its idle by the pose layer. It eases out of it to talk (or while its hours walk it), and back
 */
static void EnMakerPerson_Act(EnMakerPerson* this, s32 on) {
    ModMakerPoseKeyRec* a = &this->actKeys[0];
    ModMakerPoseKeyRec* b = &this->actKeys[1];
    s32 last = this->rec.actCount - 1;
    f32 p = 0.0f;
    s32 j;

    if (this->rec.actCount == 0) {
        return;
    }
    Math_StepToF(&this->actPart, on ? 1.0f : 0.0f, 0.1f);
    if (this->actPart <= 0.0f) {
        this->actOn = false;
        this->actSpin = 0;
        ModSkel_Pose(&this->skel, NULL, NULL);
        return;
    }
    if (!this->actOn || (++this->actFrame >= this->rec.actFrames)) {
        this->actOn = true;
        this->actFrame = 0;
        EnMakerPerson_ActKey(this, 0);
    }
    while ((this->actKey < last) && (this->actFrame >= b->frame)) {
        EnMakerPerson_ActKey(this, this->actKey + 1);
    }
    if ((this->actKey < last) && (this->actFrame > a->frame) && (b->ease != EN_MAKER_CUTSCENE_EASE_STEP)) {
        p = (f32)(this->actFrame - a->frame) / (b->frame - a->frame);
        if (b->ease == EN_MAKER_CUTSCENE_EASE_SMOOTH) {
            p = p * p * (3.0f - 2.0f * p);
        } else if (b->ease == EN_MAKER_CUTSCENE_EASE_OUT) {
            p = 1.0f - (1.0f - p) * (1.0f - p);
        } else if (b->ease == EN_MAKER_CUTSCENE_EASE_IN) {
            p = p * p;
        }
    }
    if (this->actKey >= last) {
        b = a;
    }
    for (j = 0; j < MODPOSE_JOINTS; j++) {
        this->act.bend[j].x = EnMakerPerson_ActPart(this, a->pose.bend[j].x, b->pose.bend[j].x, p);
        this->act.bend[j].y = EnMakerPerson_ActPart(this, a->pose.bend[j].y, b->pose.bend[j].y, p);
        this->act.bend[j].z = EnMakerPerson_ActPart(this, a->pose.bend[j].z, b->pose.bend[j].z, p);
    }
    this->act.lift = EnMakerPerson_ActPart(this, a->pose.lift, b->pose.lift, p);
    this->act.straight = EnMakerPerson_ActPart(this, a->pose.straight, b->pose.straight, p);
    // (its turns: in degrees, as a cutscene's; head over heels about its hips)
    this->actSpin = (s32)((a->yaw + (b->yaw - a->yaw) * p) * this->actPart * (32768.0f / 180.0f));
    this->act.bend[MODPOSE_HIPS].x -=
        (s16)(s32)((a->flip + (b->flip - a->flip) * p) * this->actPart * (32768.0f / 180.0f));
    ModSkel_Pose(&this->skel, &this->act, EnMakerPerson_Look(this)->rig);
}

/**
 * Its model's animation for now: its second while it talks, if it has one
 */
static s32 EnMakerPerson_ModelAnim(EnMakerPerson* this) {
    return (this->talking && (this->model.rec.anim[1] != 0)) ? 1 : 0;
}

/**
 * A cutscene moving it (mod_maker.h's ModMakerCast: En_Maker_Cutscene writes its row, every frame it moves it): it
 * stands where the row says, faces its way, and plays what the row says: its walk (or run) while it's walked, an
 * animation of its look's the cutscene gave it (an act: played from its start each time the row's serial moves on,
 * then held or looped), else its idle, or its talking animation while it speaks; a pose laid over all of it (the pose
 * layer). Nothing of its own moves it then (its hours, its turns to Link, its talk, which the cutscene's hold on Link
 * keeps shut anyway); once the row is given back it goes on from where it was left, its own idle again
 */
static void EnMakerPerson_Cast(EnMakerPerson* this, PlayState* play, ModMakerCast* cast) {
    EnMakerPersonLook* look = EnMakerPerson_Look(this);
    AnimationHeader* walk = (cast->walking == MOD_MAKER_CAST_RUN && look->run != NULL) ? look->run : look->walk;
    u8 shows;
    f32 end;

    this->actor.world.pos = cast->pos;
    this->actor.velocity.y = 0.0f;
    if (look->turns || (this->rec.look == EN_MAKER_PERSON_LOOK_MODEL)) {
        this->actor.shape.rot.y = this->actor.world.rot.y = cast->yaw;
    }
    if (look->skel != NULL) {
        shows = (cast->walking == MOD_MAKER_CAST_DOLL)     ? EN_MAKER_PERSON_CAST_DOLL
                : ((cast->walking != 0) && (walk != NULL)) ? EN_MAKER_PERSON_CAST_WALK
                : (cast->anim != NULL)                     ? EN_MAKER_PERSON_CAST_ACT
                                                           : EN_MAKER_PERSON_CAST_OWN;
        if (shows == EN_MAKER_PERSON_CAST_WALK) {
            ModAnim_Play(&this->skel.skelAnime, walk, true, 4.0f);
        } else if ((shows == EN_MAKER_PERSON_CAST_DOLL) && (this->castShows != EN_MAKER_PERSON_CAST_DOLL)) {
            Animation_Change(&this->skel.skelAnime, look->anim, 0.0f, 0.0f, 0.0f, ANIMMODE_ONCE, 0.0f);
        } else if ((shows == EN_MAKER_PERSON_CAST_ACT) &&
                   ((this->castShows != EN_MAKER_PERSON_CAST_ACT) || (this->castSerial != cast->animSerial))) {
            // (Its address the project's: makerkit took it from this look's own list, segment 6 its object)
            this->castSerial = cast->animSerial;
            end = (cast->animEnd < 0) ? Animation_GetLastFrame(cast->anim) : cast->animEnd;
            Animation_Change(&this->skel.skelAnime, cast->anim, cast->animSpeed / 100.0f, cast->animStart, end,
                             cast->animLoop ? ANIMMODE_LOOP : ANIMMODE_ONCE, -(f32)cast->animBlend);
        } else if ((shows == EN_MAKER_PERSON_CAST_OWN) &&
                   ((this->castShows != EN_MAKER_PERSON_CAST_OWN) || (cast->talking != this->talking))) {
            this->talking = cast->talking;
            ModAnim_Play(&this->skel.skelAnime, this->talking ? look->talk : look->anim, true, 4.0f);
        }
        this->castShows = shows;
        ModSkel_Pose(&this->skel, cast->pose, look->rig);
    }
    if (this->rec.look == EN_MAKER_PERSON_LOOK_MODEL) {
        // (Its model's own animations: an act of its object's the cutscene gave it, else its own, or its second as it
        // speaks. It has no walk of a palette's: walked, it glides as it stands. A doll is held as it is, and it has no
        // joints of the pose layer's: of a pose, only how high it's lifted)
        if (cast->pose != NULL) {
            this->actor.world.pos.y += cast->pose->lift;
        }
        if (cast->walking == MOD_MAKER_CAST_DOLL) {
            this->castShows = EN_MAKER_PERSON_CAST_DOLL;
        } else if (cast->anim != NULL) {
            if ((this->castShows != EN_MAKER_PERSON_CAST_ACT) || (this->castSerial != cast->animSerial)) {
                this->castSerial = cast->animSerial;
                ModMakerModel_Act(&this->model, play, cast->anim, cast->animSpeed / 100.0f, cast->animStart,
                                  cast->animEnd, cast->animLoop, cast->animBlend);
            }
            this->castShows = EN_MAKER_PERSON_CAST_ACT;
        } else {
            this->castShows = EN_MAKER_PERSON_CAST_OWN;
            this->talking = cast->talking;
            ModMakerModel_Play(&this->model, play, EnMakerPerson_ModelAnim(this), 4.0f);
        }
        if (this->castShows != EN_MAKER_PERSON_CAST_DOLL) {
            ModMakerModel_Update(&this->model, play);
        }
    }
    this->actor.focus.pos = this->actor.world.pos;
    this->actor.focus.pos.y += look->eyes * this->rec.scale / 100.0f;
    if (look->head != 0) {
        Actor_TrackNone(&this->headRot, &this->torsoRot);
        this->turns[0].rot.x = this->turns[0].rot.y = this->turns[0].rot.z = 0;
        EnMakerPerson_Axis(&this->turns[0].rot, look->yaw, this->headRot.y);
        EnMakerPerson_Axis(&this->turns[0].rot, look->pitch, this->headRot.x);
    }
    if (look->skel != NULL) {
        ModSkel_Update(&this->skel, &this->actor, play);
    }
    Collider_UpdateCylinder(&this->actor, &this->collider);
    CollisionCheck_SetOC(play, &play->colChkCtx, &this->collider.base);
}

void EnMakerPerson_Update(Actor* thisx, PlayState* play) {
    EnMakerPerson* this = THIS;
    EnMakerPersonLook* look = EnMakerPerson_Look(this);
    f32 range = (this->rec.range != 0) ? this->rec.range : EN_MAKER_PERSON_TALK_RANGE;
    s32 state = MODTALK_STATE_IDLE;
    s32 looking;
    s32 talking;
    s32 n;
    ModMakerCast* cast;

    // Everything it does runs from here, never from Draw: a time stop freezes an actor by holding its
    // freeze timer, which stops this update, so its talk and its turning freeze with it (7d534bc; da47a91).
    // Its look's object in: its own from now on (the game sets segment 6 to it before its update and draw), its skeleton
    // set up on it. Until then it waits, not drawn
    if (this->rec.look == EN_MAKER_PERSON_LOOK_MODEL) {
        if (!ModMakerModel_Ready(&this->model, play, &this->actor)) {
            return;
        }
        this->ready = true;
    }
    if (!this->ready) {
        if (!Object_IsLoaded(&play->objectCtx, this->slot)) {
            return;
        }
        this->actor.objectSlot = this->slot;
        Actor_SetObjectDependency(play, &this->actor);
        if (look->skel != NULL) {
            // Its head turned the game's way, on its own limb's axes (the kit's own head turn is a skeleton of the
            // mod's, whose limbs' axes are the model's: none here)
            ModSkel_Init(&this->skel, play, look->skel, look->anim, this->jointTable, this->morphTable,
                         EN_MAKER_PERSON_LIMBS, 0);
            this->turns[0].limb = look->head;
            ModSkel_Turns(&this->skel, this->turns, (look->head != 0) ? 1 : 0);
        }
        this->ready = true;
    }
    // A cutscene moving it: as its cast row says, and nothing else this frame
    cast = ModMaker_CastOf(this->actor.params);
    if (cast != NULL) {
        EnMakerPerson_Cast(this, play, cast);
        return;
    }
    if ((look->skel != NULL) && (((this->skel.pose != NULL) && (this->skel.pose != &this->act)) ||
                                 (this->castShows != EN_MAKER_PERSON_CAST_OWN))) {
        // Given back by its cutscene: no pose, and its own idle (or talk) again
        ModSkel_Pose(&this->skel, NULL, NULL);
        this->actPart = 0.0f;
        this->castShows = EN_MAKER_PERSON_CAST_OWN;
        ModAnim_Play(&this->skel.skelAnime, this->talking ? look->talk : look->anim, true, 4.0f);
    }
    if (this->rec.look == EN_MAKER_PERSON_LOOK_MODEL) {
        this->castShows = EN_MAKER_PERSON_CAST_OWN;
    }
    // Where its hours put it this frame (before it moves: its height is its gravity's), or hidden. Away, it does
    // nothing but wait: no talk (one that was on ends), no collision, no turning
    if (this->hourCount != 0) {
        ModSchedule_Place(&this->schedule, play, &this->actor);
        this->here = ModSchedule_Here(&this->schedule);
        if (!this->here) {
            if (ModTalk_On(&this->talk)) {
                ModTalk_End(&this->talk, play, &this->actor);
            }
            return;
        }
    }
    // What's on offer and where each answer goes, before the conversation runs this frame
    if (this->stockCount != 0) {
        ModShop_Update(&this->shop, play, &this->talk);
    }
    // Its conversation, every frame whatever it's doing (the kit offers it only while Link is free for it). Its own
    // steps are done as the kit reaches them, and the talk goes straight on: its box still up, as for the kit's FLAG
    if (this->start != MODTALK_DONE) {
        state = ModTalk_Update(&this->talk, play, &this->actor, range, this->start);
        for (n = 0; (n < EN_MAKER_PERSON_STEPS) && (ModTalk_Event(&this->talk) >= 0); n++) {
            EnMakerPerson_Step(this, play);
            ModTalk_Go(&this->talk);
            state = ModTalk_Update(&this->talk, play, &this->actor, range, this->start);
        }
    }
    // Its talking animation while a talk is on (a box up, an item on its way), its idle again after: the game's own
    // for its skeleton, blended in as the game's people blend theirs
    talking = ModTalk_On(&this->talk);
    if ((look->skel != NULL) && (talking != this->talking)) {
        this->talking = talking;
        ModAnim_Play(&this->skel.skelAnime, talking ? look->talk : look->anim, true, 4.0f);
    }
    if (this->rec.look == EN_MAKER_PERSON_LOOK_MODEL) {
        this->talking = talking;
        ModMakerModel_Play(&this->model, play, EnMakerPerson_ModelAnim(this), 4.0f);
        ModMakerModel_Update(&this->model, play);
    }
    // It turns to Link while they talk or he's near (walking, it faces the way it goes unless they talk), and back to
    // the way it was put (or its hours face it) when he's gone. A signpost never turns
    looking = !this->rec.stays &&
              ((state != MODTALK_STATE_IDLE) || (this->actor.xzDistToPlayer < EN_MAKER_PERSON_LOOK_RANGE));
    if (look->turns) {
        if (this->hourCount != 0) {
            Math_SmoothStepToS(&this->actor.world.rot.y,
                               (looking && ((state != MODTALK_STATE_IDLE) || !ModSchedule_Walking(&this->schedule)))
                                   ? this->actor.yawTowardsPlayer
                                   : ModSchedule_Yaw(&this->schedule),
                               4, 0x800, 0x100);
        } else {
            Math_SmoothStepToS(&this->actor.world.rot.y,
                               looking ? this->actor.yawTowardsPlayer : this->actor.home.rot.y, 4, 0x800, 0x100);
        }
        // What it does as it stands, but to talk or on its way somewhere (it may turn it round)
        if (look->skel != NULL) {
            EnMakerPerson_Act(this, (state == MODTALK_STATE_IDLE) && !talking &&
                                        ((this->hourCount == 0) || !ModSchedule_Walking(&this->schedule)));
        }
        this->actor.shape.rot.y = this->actor.world.rot.y + this->actSpin;
    }
    Actor_MoveWithGravity(&this->actor);
    Actor_UpdateBgCheckInfo(play, &this->actor, 30.0f, 20.0f, 40.0f, UPDBGCHECKINFO_FLAG_1 | UPDBGCHECKINFO_FLAG_4);
    // Its focus is its eyes: the text box and the lock-on arrow are placed by it
    this->actor.focus.pos = this->actor.world.pos;
    this->actor.focus.pos.y += look->eyes * this->rec.scale / 100.0f;
    // Its head toward Link while he's near or they talk, back to the front when he's gone, the game's way
    // (Actor_TrackPlayer and Actor_TrackNone, as the game's people turn theirs), put onto its head limb's own axes
    // as its vanilla actor's limb callback puts it (the kit's limb callback adds it as the limb's drawn)
    if (look->head != 0) {
        if (looking) {
            Actor_TrackPlayer(play, &this->actor, &this->headRot, &this->torsoRot, this->actor.focus.pos);
        } else {
            Actor_TrackNone(&this->headRot, &this->torsoRot);
        }
        this->turns[0].rot.x = this->turns[0].rot.y = this->turns[0].rot.z = 0;
        EnMakerPerson_Axis(&this->turns[0].rot, look->yaw, this->headRot.y);
        EnMakerPerson_Axis(&this->turns[0].rot, look->pitch, this->headRot.x);
    }
    // Its animation a frame on: from here, so a time stop freezes it
    if (look->skel != NULL) {
        ModSkel_Update(&this->skel, &this->actor, play);
    }
    Collider_UpdateCylinder(&this->actor, &this->collider);
    CollisionCheck_SetOC(play, &play->colChkCtx, &this->collider.base);
}

/**
 * The setup display list already on (EnMakerPerson_Draw sets it up, then its segments and colour)
 */
static void EnMakerPerson_SetupDone(GraphicsContext* gfxCtx) {
}

void EnMakerPerson_Draw(Actor* thisx, PlayState* play) {
    EnMakerPerson* this = THIS;
    EnMakerPersonLook* look = EnMakerPerson_Look(this);
    Vec3f counter;
    s32 i;

    // Only drawing here: nothing that moves, counts or changes state (da47a91)
    if (!this->ready) {
        return;
    }
    // A shopkeeper's counter's items: the middle of the counter's top, in front of where it's put
    if (this->stockCount != 0) {
        counter.x = this->actor.home.pos.x + (Math_SinS(this->actor.home.rot.y) * EN_MAKER_PERSON_COUNTER_AHEAD);
        counter.y = this->actor.home.pos.y + EN_MAKER_PERSON_COUNTER_TOP;
        counter.z = this->actor.home.pos.z + (Math_CosS(this->actor.home.rot.y) * EN_MAKER_PERSON_COUNTER_AHEAD);
        ModShop_Draw(&this->shop, play, &this->actor, &counter, this->actor.home.rot.y);
    }
    // A mod item it gave, over Link's head while he holds it up
    ModGive_Draw(&this->give, play);

    if (this->rec.look == EN_MAKER_PERSON_LOOK_MODEL) {
        ModMakerModel_Draw(&this->model, play, &this->actor);
        return;
    }
    OPEN_DISPS(play->state.gfxCtx);
    if (look->skel == NULL) {
        // The signpost, whole, under the actor's matrix (Actor_Draw's place, turn and scale)
        Gfx_SetupDL25_Opa(play->state.gfxCtx);
        gSPDisplayList(POLY_OPA_DISP++, gSignMaterialDL);
        Matrix_Translate(0.0f, 0.0f, EN_MAKER_PERSON_SIGN_BACK, MTXMODE_APPLY);
        MATRIX_FINALIZE_AND_LOAD(POLY_OPA_DISP++, play->state.gfxCtx);
        for (i = 0; i < ARRAY_COUNT(sSignDLs); i++) {
            gSPDisplayList(POLY_OPA_DISP++, sSignDLs[i]);
        }
    } else {
        // Its setup display list, its segments (its eyes...) and colour as its vanilla actor's Draw sets them, then its
        // skeleton under the actor's matrix
        look->setup(play->state.gfxCtx);
        for (i = 0; i < ARRAY_COUNT(look->seg); i++) {
            if (look->seg[i] != NULL) {
                gSPSegment(POLY_OPA_DISP++, 0x08 + i, Lib_SegmentedToVirtual(look->seg[i]));
            }
        }
        if (look->noDL0C) {
            gSPSegment(POLY_OPA_DISP++, 0x0C, sEmptyDL);
        }
        if (look->env[3] != 0) {
            gDPPipeSync(POLY_OPA_DISP++);
            gDPSetEnvColor(POLY_OPA_DISP++, look->env[0], look->env[1], look->env[2], look->env[3]);
        }
        ModSkel_DrawSetup(&this->skel, &this->actor, play, EnMakerPerson_SetupDone);
    }
    CLOSE_DISPS(play->state.gfxCtx);
}
