/*
 * What Ocarina of Time's creatures call that this game hasn't or does otherwise (mod_maker_ocarina_calls.def): a
 * function each, named Ocarina_<its name there>, with that game's arguments (included by z_en_maker_ocarina.c).
 */

#include "overlays/actors/ovl_Arms_Hook/z_arms_hook.h"
#include "overlays/actors/ovl_Door_Warp1/z_door_warp1.h"
#include "overlays/effects/ovl_Effect_Ss_En_Ice/z_eff_ss_en_ice.h"

// Creatures and what's thrown at them

DamageTable* Ocarina_DamageTable_Get(s32 index) {
    return ((index >= 0) && (index < MOD_MAKER_OCARINA_DAMAGE_TABLES)) ? (DamageTable*)sHost->data.damage[index] : NULL;
}

// The bomb or blast that has hit `collider`, taken off it; NULL: none has
Actor* Ocarina_Actor_GetCollidedExplosive(PlayState* play, Collider* collider) {
    if (!(collider->acFlags & AC_HIT) || (collider->ac == NULL) || (collider->ac->category != ACTORCAT_EXPLOSIVES)) {
        return NULL;
    }
    collider->acFlags &= ~AC_HIT;
    return collider->ac;
}

// An arrow, or the hookshot's tip, about to reach an actor (this game's own way of knowing)
Actor* Ocarina_Actor_GetProjectileActor(PlayState* play, Actor* actor, f32 radius) {
    return func_800BC270(play, actor, radius, ~DMG_ZORA_BOOMERANG);
}

// What a sword's blow takes from the biggest of them, which count it themselves (the bits are Ocarina's)
u8 Ocarina_CollisionCheck_GetSwordDamage(u32 dmgFlags) {
    if (dmgFlags & (OCARINA_DMG_SLASH_1 | OCARINA_DMG_SPIN_1)) {
        return 1;
    }
    if (dmgFlags & (OCARINA_DMG_STICK | OCARINA_DMG_HAMMER | OCARINA_DMG_SLASH_2 | OCARINA_DMG_SPIN_2 |
                    OCARINA_DMG_JUMP_2)) {
        return 2;
    }
    if (dmgFlags & (OCARINA_DMG_HAMMER_JUMP | OCARINA_DMG_SLASH_4 | OCARINA_DMG_SPIN_4 | OCARINA_DMG_JUMP_4)) {
        return 4;
    }
    return (dmgFlags & OCARINA_DMG_JUMP_8) ? 8 : 0;
}

// Whether the blow on `collider` is a hammer's brought down (this game's: a Goron's pound)
u8 Ocarina_func_800355E4(PlayState* play, Collider* collider) {
    ColliderElement* elem = EnMakerOcarina_Element(collider, 0);

    return (collider->acFlags & AC_TYPE_PLAYER) && (elem != NULL) && (elem->acHitElem != NULL) &&
           (elem->acHitElem->atDmgInfo.dmgFlags & (OCARINA_DMG_HAMMER | OCARINA_DMG_HAMMER_JUMP));
}

// The hookshot's tip, handed from one actor it's in to another
void Ocarina_Actor_SwapHookshotAttachment(PlayState* play, Actor* from, Actor* to) {
    Actor* tip = SubS_FindActor(play, NULL, ACTORCAT_ITEMACTION, ACTOR_ARMS_HOOK);

    if ((tip == NULL) || (to == NULL)) {
        return;
    }
    ((ArmsHook*)tip)->attachedActor = to;
    Math_Vec3f_Copy(&((ArmsHook*)tip)->attachPointOffset, &gZeroVec3f);
    to->flags |= ACTOR_FLAG_HOOKSHOT_ATTACHED;
    from->flags &= ~ACTOR_FLAG_HOOKSHOT_ATTACHED;
}

// A person's words by a number of Ocarina's text, which this game hasn't: none
void Ocarina_Actor_SetTextWithPrefix(PlayState* play, Actor* actor, s16 textId) {
    actor->textId = 0;
}

// An actor of its own brought in. Its warps out of a dungeon are kinds this game's warp hasn't (and one it has does
// something else): this game's own for a beaten boss
#define OCARINA_SPAWNED(actorId, params) (((actorId) == ACTOR_DOOR_WARP1) ? ENDOORWARP1_FF_1 : (params))

Actor* Ocarina_Actor_Spawn(ActorContext* actorCtx, PlayState* play, s16 actorId, f32 x, f32 y, f32 z, s16 rotX,
                           s16 rotY, s16 rotZ, s32 params) {
    return Actor_Spawn(actorCtx, play, actorId, x, y, z, rotX, rotY, rotZ, OCARINA_SPAWNED(actorId, params));
}

Actor* Ocarina_Actor_SpawnAsChild(ActorContext* actorCtx, Actor* parent, PlayState* play, s16 actorId, f32 x, f32 y,
                                  f32 z, s16 rotX, s16 rotY, s16 rotZ, s32 params) {
    return Actor_SpawnAsChild(actorCtx, parent, play, actorId, x, y, z, rotX, rotY, rotZ,
                              OCARINA_SPAWNED(actorId, params));
}

// Whether Link makes the noise that wakes a creature on a web
s32 Ocarina_func_8002DDF4(PlayState* play) {
    return GET_PLAYER(play)->stateFlags2 & PLAYER_STATE2_1000;
}

// A step toward a point, a coordinate at a time: how far it went, 0 within `near` of it
f32 Ocarina_func_80033AEC(Vec3f* target, Vec3f* pos, f32 scale, f32 maxStep, f32 far, f32 near) {
    f32 dist = Math_Vec3f_DistXYZ(target, pos);

    if ((dist < far) && (dist <= near)) {
        return 0.0f;
    }
    return Math_SmoothStepToF(&pos->x, target->x, scale, maxStep, 0.0f) +
           Math_SmoothStepToF(&pos->y, target->y, scale, maxStep, 0.0f) +
           Math_SmoothStepToF(&pos->z, target->z, scale, maxStep, 0.0f);
}

s32 Ocarina_BgCheck_GetWaterSurface(PlayState* play, CollisionContext* colCtx, f32 x, f32 z, f32* surface,
                                    WaterBox** box) {
    s32 bgId;

    return BgCheck_GetWaterSurface(play, colCtx, x, z, surface, box, &bgId);
}

s32 Ocarina_Math_StepUntilS(s16* value, s16 limit, s16 step) {
    s16 was = *value;

    *value += step;
    if ((*value - limit) * (was - limit) > 0) {
        return false;
    }
    *value = limit;
    return true;
}

// What only a talk, a song or a story of Ocarina's asks for (maker/oot/actor_names.py's NOTHING)
s32 Ocarina_Nothing(void) {
    return 0;
}

// Its bosses' titles are in Japanese first, then in English; the boss makes their sound itself
void Ocarina_TitleCard_InitBossName(PlayState* play, void* unused, u8* texture, s16 x, s16 y, u8 width, u8 height) {
    ModBoss_ShowTitleEx(play, texture + width * height, width, height, x, y, true);
}

void Ocarina_Lib_MemSet(u8* to, u32 size, u8 value) {
    while (size-- != 0) {
        *to++ = value;
    }
}

// What a beaten one leaves

// Each of this game's things for one of Ocarina's (its ITEM00_*), as near as there is
static u8 sDrops[] = {
    ITEM00_RUPEE_GREEN,     // RUPEE_GREEN
    ITEM00_RUPEE_BLUE,      // RUPEE_BLUE
    ITEM00_RUPEE_RED,       // RUPEE_RED
    ITEM00_RECOVERY_HEART,  // RECOVERY_HEART
    ITEM00_BOMBS_A,         // BOMBS_A
    ITEM00_ARROWS_10,       // ARROWS_SINGLE
    ITEM00_HEART_PIECE,     // HEART_PIECE
    ITEM00_HEART_CONTAINER, // HEART_CONTAINER
    ITEM00_ARROWS_10,       // ARROWS_SMALL
    ITEM00_ARROWS_10,       // ARROWS_MEDIUM
    ITEM00_ARROWS_30,       // ARROWS_LARGE
    ITEM00_BOMBS_B,         // BOMBS_B
    ITEM00_DEKU_NUTS_1,     // NUTS
    ITEM00_DEKU_STICK,      // STICK
    ITEM00_MAGIC_JAR_BIG,   // MAGIC_LARGE
    ITEM00_MAGIC_JAR_SMALL, // MAGIC_SMALL
    ITEM00_ARROWS_10,       // SEEDS
    ITEM00_SMALL_KEY,       // SMALL_KEY
    ITEM00_FLEXIBLE,        // FLEXIBLE
    ITEM00_RUPEE_HUGE,      // RUPEE_ORANGE
    ITEM00_RUPEE_PURPLE,    // RUPEE_PURPLE
    ITEM00_SHIELD_HERO,     // SHIELD_DEKU
    ITEM00_SHIELD_HERO,     // SHIELD_HYLIAN
    ITEM00_NO_DROP,         // TUNIC_ZORA
    ITEM00_NO_DROP,         // TUNIC_GORON
    ITEM00_BOMBS_A,         // BOMBS_SPECIAL
};
#define OCARINA_DROP_FLEXIBLE 0x12

// The one of a table's sixteen that an arrow of a kind always gets (`flag`: Actor_SetDropFlag's), its row and place
typedef struct OcarinaLuck {
    /* 0x0 */ u8 flag;
    /* 0x1 */ u8 row;
    /* 0x2 */ u8 place;
} OcarinaLuck; // size = 0x3
static OcarinaLuck sLuck[] = {
    { 0x01, 1, 11 }, { 0x02, 1, 6 }, { 0x04, 6, 9 }, { 0x08, 3, 11 }, { 0x10, 6, 12 }, { 0x20, 0, 0 }, { 0x40, 0, 1 },
};

/**
 * What Link needs most, for a drop that's whatever that is: what it is (ITEM00_*), how many in `count`; a fairy comes
 * by itself
 */
static s32 EnMakerOcarina_Needed(PlayState* play, Vec3f* pos, s32* count) {
    SavePlayerData* link = &gSaveContext.save.saveInfo.playerData;

    *count = 1;
    if (link->health <= 0x10) {
        Actor_Spawn(&play->actorCtx, play, ACTOR_EN_ELF, pos->x, pos->y + 40.0f, pos->z, 0, 0, 0,
                    FAIRY_PARAMS(FAIRY_TYPE_2, false, 0));
        SoundSource_PlaySfxAtFixedWorldPos(play, pos, 40, NA_SE_EV_BUTTERFRY_TO_FAIRY);
        return ITEM00_NO_DROP;
    }
    if (link->health <= 0x50) {
        *count = (link->health <= 0x30) ? 3 : 1;
        return ITEM00_RECOVERY_HEART;
    }
    if ((link->magicLevel != 0) && (link->magic <= (link->magicLevel >> 1))) {
        return (link->magic == 0) ? ITEM00_MAGIC_JAR_BIG : ITEM00_MAGIC_JAR_SMALL;
    }
    if (AMMO(ITEM_BOW) < 6) {
        return ITEM00_ARROWS_10;
    }
    if (AMMO(ITEM_BOMB) < 6) {
        return ITEM00_BOMBS_A;
    }
    return (link->rupees < 11) ? ITEM00_RUPEE_RED : ITEM00_NO_DROP;
}

// A drop by Ocarina's own tables of luck (`params`: a table's number, sixteen to one)
void Ocarina_Item_DropCollectibleRandom(PlayState* play, Actor* actor, Vec3f* pos, s16 params) {
    s32 table = (params & 0x7FF0) >> 4;
    s32 place = Rand_ZeroOne() * MOD_MAKER_OCARINA_DROPS;
    s32 count;
    s32 drop;
    s32 i;

    for (i = 0; (actor != NULL) && (i < ARRAY_COUNT(sLuck)); i++) {
        if (actor->dropFlag & sLuck[i].flag) {
            table = sLuck[i].row;
            place = sLuck[i].place;
            break;
        }
    }
    if (table >= MOD_MAKER_OCARINA_DROP_TABLES) {
        return;
    }
    drop = sHost->data.dropIds[table][place];
    count = sHost->data.dropCounts[table][place];
    if ((actor != NULL) && (actor->dropFlag & 0x20)) { // (a light arrow's)
        drop = ITEM00_RUPEE_PURPLE;
    } else if (drop == OCARINA_DROP_FLEXIBLE) {
        drop = EnMakerOcarina_Needed(play, pos, &count);
    } else {
        drop = (drop < ARRAY_COUNT(sDrops)) ? sDrops[drop] : ITEM00_NO_DROP;
    }
    for (i = 0; (drop != ITEM00_NO_DROP) && (i < count); i++) {
        Item_DropCollectible(play, pos, drop);
    }
}

// A body come apart: its limbs' models kept as it's drawn, then each thrown as an actor of its own (its En_Part)

typedef struct OcarinaBreak {
    /* 0x00 */ MtxF* matrices;
    /* 0x04 */ s16* objectSlots;
    /* 0x08 */ s16 count;
    /* 0x0C */ Gfx** dLists;
    /* 0x10 */ s32 state; // OCARINA_BREAK_*, or while they're kept, the next one's place (from 1)
    /* 0x14 */ s32 limb;  // The last one asked about
} OcarinaBreak; // size = 0x18
#define OCARINA_BREAK_READY -1
#define OCARINA_BREAK_DONE 0

void Ocarina_BodyBreak_Alloc(OcarinaBreak* parts, s32 count, PlayState* play) {
    s32 each = sizeof(MtxF) + sizeof(Gfx*) + sizeof(s16);

    // (in one piece: only BodyBreak_SpawnParts gives it back)
    parts->matrices = ZeldaArena_Malloc((count + 1) * each);
    if (parts->matrices == NULL) {
        return;
    }
    bzero(parts->matrices, (count + 1) * each);
    parts->dLists = (Gfx**)&parts->matrices[count + 1];
    parts->objectSlots = (s16*)&parts->dLists[count + 1];
    parts->state = 1;
}

void Ocarina_BodyBreak_SetInfo(OcarinaBreak* parts, s32 limb, s32 first, s32 last, u32 count, Gfx** dList,
                               s16 objectSlot) {
    if ((sHost->play->actorCtx.freezeFlashTimer == 0) && (parts->state > 0)) {
        if ((limb >= first) && (limb <= last) && (*dList != NULL)) {
            parts->dLists[parts->state] = *dList;
            parts->objectSlots[parts->state] = objectSlot;
            Matrix_Get(&parts->matrices[parts->state]);
            parts->state++;
        }
        if (parts->limb != limb) {
            parts->count++;
        }
        if ((u32)parts->count >= count) {
            parts->count = parts->state - 1;
            parts->state = OCARINA_BREAK_READY;
        }
    }
    parts->limb = limb;
}

// That game's En_Part, one of its creatures here
typedef struct OcarinaPart {
    /* 0x000 */ Actor actor;
    /* 0x144 */ u8 action; // OCARINA_PART_WAVE, or 0: what it's for is its params'
    /* 0x146 */ s16 timer;
    /* 0x148 */ Gfx* dList; // NULL: nothing
    /* 0x14C */ f32 turn;
    /* 0x150 */ f32 turning;
} OcarinaPart; // size = 0x154
#define OCARINA_PART_WAVE 2 // A blow running on along the ground

// A piece of `actor` as an actor of its own, at a place: NULL, there's no room
static OcarinaPart* EnMakerOcarina_Part(PlayState* play, Actor* actor, f32 x, f32 y, f32 z, s16 rotX, s16 rotY,
                                        s32 slot, s16 params) {
    OcarinaPart* part;

    if (gModMakerOcarina.part == 0) {
        return NULL;
    }
    part = (OcarinaPart*)Actor_SpawnAsChild(&play->actorCtx, actor, play, gModMakerOcarina.part, x, y, z, rotX, rotY,
                                            0, params);
    if (part != NULL) {
        part->actor.objectSlot = slot;
        Math_Vec3f_Copy(&part->actor.scale, &actor->scale);
    }
    return part;
}

s32 Ocarina_BodyBreak_SpawnParts(Actor* actor, OcarinaBreak* parts, PlayState* play, s16 params) {
    if (parts->state != OCARINA_BREAK_READY) {
        return false;
    }
    for (; parts->count > 0; parts->count--) {
        MtxF* matrix = &parts->matrices[parts->count];
        s16 slot = parts->objectSlots[parts->count];
        OcarinaPart* part;

        Matrix_Put(matrix);
        Matrix_Scale(1.0f / actor->scale.x, 1.0f / actor->scale.y, 1.0f / actor->scale.z, MTXMODE_APPLY);
        Matrix_Get(matrix);
        part = EnMakerOcarina_Part(play, actor, matrix->xw, matrix->yw, matrix->zw, 0, 0,
                                   (slot >= 0) ? slot : actor->objectSlot, params);
        if (part != NULL) {
            Matrix_MtxFToZYXRot(matrix, &part->actor.shape.rot, false);
            part->dList = parts->dLists[parts->count];
        }
    }
    parts->state = OCARINA_BREAK_DONE;
    ZeldaArena_Free(parts->matrices);
    return true;
}

// A piece thrown along the ground (`thrown`: its speed, its turn and how fast it turns)
Actor* Ocarina_func_800358DC(Actor* actor, Vec3f* pos, Vec3s* rot, f32* thrown, s32 timer, s16* unused, PlayState* play,
                             s16 params, Gfx* dList) {
    OcarinaPart* part;

    part = EnMakerOcarina_Part(play, actor, pos->x, pos->y, pos->z, rot->x, rot->y, actor->objectSlot, params);
    if (part == NULL) {
        return NULL;
    }
    part->actor.speed = thrown[0];
    part->dList = dList;
    part->action = OCARINA_PART_WAVE;
    part->timer = timer;
    part->turn = thrown[1];
    part->turning = thrown[2];
    return &part->actor;
}

// Effects

static void EnMakerOcarina_Colour(Color_RGBA8* colour, s32 r, s32 g, s32 b, s32 a) {
    colour->r = r;
    colour->g = g;
    colour->b = b;
    colour->a = a;
}

void Ocarina_EffectSsBlast_SpawnWhiteShockwaveSetScale(PlayState* play, Vec3f* pos, Vec3f* velocity, Vec3f* accel,
                                                       s16 scale, s16 scaleStep, s16 life) {
    Color_RGBA8 inner = { 255, 255, 255, 255 };
    Color_RGBA8 outer = { 200, 200, 200, 0 };

    EffectSsBlast_Spawn(play, pos, velocity, accel, &inner, &outer, scale, scaleStep, 35, life);
}

void Ocarina_EffectSsDFire_SpawnFixedScale(PlayState* play, Vec3f* pos, Vec3f* velocity, Vec3f* accel, s16 alpha,
                                           s16 fadeDelay) {
    EffectSsDFire_Spawn(play, pos, velocity, accel, 100, 35, alpha, 5, fadeDelay, 8);
}

// The flame a beaten creature goes in, with its sound
void Ocarina_EffectSsDeadDb_Spawn(PlayState* play, Vec3f* pos, Vec3f* velocity, Vec3f* accel, s16 scale, s16 scaleStep,
                                  s16 primR, s16 primG, s16 primB, s16 primA, s16 envR, s16 envG, s16 envB, s16 unused,
                                  s32 life, s16 sound) {
    Color_RGBA8 prim;
    Color_RGBA8 env;

    EnMakerOcarina_Colour(&prim, primR, primG, primB, primA);
    EnMakerOcarina_Colour(&env, envR, envG, envB, 0);
    EffectSsDeadDb_Spawn(play, pos, velocity, accel, &prim, &env, scale, scaleStep, life);
    if (sound) {
        SoundSource_PlaySfxAtFixedWorldPos(play, pos, 10, NA_SE_EN_EXTINCT);
    }
}

void Ocarina_EffectSsDeadDd_Spawn(PlayState* play, Vec3f* pos, Vec3f* velocity, Vec3f* accel, s16 scale, s16 scaleStep,
                                  s16 primR, s16 primG, s16 primB, s16 alpha, s16 envR, s16 envG, s16 envB,
                                  s16 alphaStep, s32 life) {
    Color_RGBA8 prim;
    Color_RGBA8 env;

    EnMakerOcarina_Colour(&prim, primR, primG, primB, alpha);
    EnMakerOcarina_Colour(&env, envR, envG, envB, 0);
    EffectSsDeadDd_Spawn(play, pos, velocity, accel, &prim, &env, scale, scaleStep, alphaStep, life);
}

// A sound that stays where it was made
void Ocarina_EffectSsDeadSound_SpawnStationary(PlayState* play, Vec3f* pos, u16 sfxId, s16 unused, s16 repeats,
                                               s32 life) {
    SoundSource_PlaySfxAtFixedWorldPos(play, pos, life, sfxId);
}

// The ice about a frozen creature, which goes as it does
void Ocarina_EffectSsEnIce_SpawnFlyingVec3f(PlayState* play, Actor* actor, Vec3f* pos, s16 primR, s16 primG, s16 primB,
                                            s16 primA, s16 envR, s16 envG, s16 envB, f32 scale) {
    EffectSsEnIceInitParams ice;

    ice.actor = actor;
    Math_Vec3f_Copy(&ice.pos, pos);
    ice.type = ENICE_TYPE_FLYING;
    EnMakerOcarina_Colour(&ice.primColor, primR, primG, primB, primA);
    EnMakerOcarina_Colour(&ice.envColor, envR, envG, envB, 0);
    ice.scale = scale;
    if (actor != NULL) {
        Actor_PlaySfx(actor, NA_SE_PL_FREEZE_S);
    }
    EffectSs_Spawn(play, EFFECT_SS_EN_ICE, 80, &ice);
}

void Ocarina_EffectSsEnIce_SpawnFlyingVec3s(PlayState* play, Actor* actor, Vec3s* pos, s16 primR, s16 primG, s16 primB,
                                            s16 primA, s16 envR, s16 envG, s16 envB, f32 scale) {
    Vec3f posF;

    Math_Vec3s_ToVec3f(&posF, pos);
    Ocarina_EffectSsEnIce_SpawnFlyingVec3f(play, actor, &posF, primR, primG, primB, primA, envR, envG, envB, scale);
}

// Fire about a creature that burns: this game's flame, as big (Ocarina's ring isn't in this game's files)
void Ocarina_EffectSsFCircle_Spawn(PlayState* play, Actor* actor, Vec3f* pos, s16 radius, s16 height) {
    EffectSsEnFire_SpawnVec3f(play, actor, pos, CLAMP(radius, 20, 200), 0, 0, -1);
}

// Lava's bubbles
void Ocarina_EffectSsGMagma_Spawn(PlayState* play, Vec3f* pos) {
    EffectSsGFire_Spawn(play, pos);
}

// A hit's colour over a creature drawn see-through, as func_800AE2A0 is over a solid one; no colour: red
void Ocarina_func_80026690(PlayState* play, Color_RGBA8* color, s16 timer, s16 duration) {
    f32 fade = Math_CosS((0x8000 / duration) * timer);

    OPEN_DISPS(play->state.gfxCtx);
    gDPPipeSync(POLY_XLU_DISP++);
    if (color == NULL) {
        gDPSetFogColor(POLY_XLU_DISP++, 255, 0, 0, 0);
    } else {
        gDPSetFogColor(POLY_XLU_DISP++, color->r, color->g, color->b, color->a);
    }
    gSPFogPosition(POLY_XLU_DISP++, 0, (s16)(fabsf(fade) * 3000.0f) + 1500);
    CLOSE_DISPS(play->state.gfxCtx);
}

// A glint of dust that falls
void Ocarina_func_800355B8(PlayState* play, Vec3f* pos) {
    static Vec3f sVelocity = { 0.0f, -1.5f, 0.0f };
    static Vec3f sAccel = { 0.0f, -0.2f, 0.0f };
    Color_RGBA8 prim = { 200, 160, 120, 0 };
    Color_RGBA8 env = { 130, 90, 50, 0 };

    EffectSsKirakira_SpawnSmall(play, pos, &sVelocity, &sAccel, &prim, &env);
}

Gfx* Ocarina_func_80094E78(GraphicsContext* gfxCtx, u32 x, u32 y) {
    return Gfx_TexScroll(gfxCtx, x, y, 0, 0);
}

// Effects of their own objects', which this game hasn't: drawn by the host, whose they are till they go

#define EFFECT_ALPHA regs[0]
#define EFFECT_SPIN regs[1]
#define EFFECT_KIND regs[2]
#define EFFECT_TIMER regs[3]
#define EFFECT_RATE regs[4]
#define EFFECT_FRAME regs[5]
#define EFFECT_SCALE regs[6]

// A new one at a place, of the object of the creature whose update this is (segment 6's)
static void EnMakerOcarina_NewEffect(EffectSs* effect, Vec3f* pos, Gfx* dList, EffectSsUpdateFunc update,
                                     EffectSsDrawFunc draw) {
    bzero(effect, sizeof(EffectSs));
    Math_Vec3f_Copy(&effect->pos, pos);
    effect->life = 100;
    effect->priority = 128;
    effect->gfx = dList;
    effect->actor = (Actor*)OS_PHYSICAL_TO_K0(gSegments[6]); // (only the host reads it: the object, not an actor)
    effect->update = update;
    effect->draw = draw;
}

static void EnMakerOcarina_BeginEffect(PlayState* play, EffectSs* effect) {
    f32 scale = effect->EFFECT_SCALE * 0.01f;

    OPEN_DISPS(play->state.gfxCtx);
    Matrix_Translate(effect->pos.x, effect->pos.y, effect->pos.z, MTXMODE_NEW);
    Matrix_Scale(scale, scale, scale, MTXMODE_APPLY);
    gSPSegment(POLY_XLU_DISP++, 0x06, effect->actor);
    CLOSE_DISPS(play->state.gfxCtx);
}

#define OCARINA_LIGHT_BALL ((Gfx*)0x06010D60) // gPhantomEnergyBallDL, in object_fhg

static void EnMakerOcarina_UpdateLightBall(PlayState* play, u32 index, EffectSs* effect) {
    effect->EFFECT_SPIN += (s16)(Rand_ZeroOne() * 20000.0f) + 0x4000;
    effect->EFFECT_ALPHA = CLAMP_MIN(effect->EFFECT_ALPHA - 10, 0);
    if (effect->EFFECT_SCALE > 0) {
        effect->EFFECT_SCALE = CLAMP_MIN(effect->EFFECT_SCALE - 10, 0);
        if (effect->EFFECT_SCALE == 0) {
            effect->life = 0;
        }
    }
}

static void EnMakerOcarina_DrawLightBall(PlayState* play, u32 index, EffectSs* effect) {
    static Color_RGB8 sColours[] = {
        { 165, 255, 61 }, { 0, 255, 255 }, { 255, 40, 0 },  { 255, 255, 0 }, { 0, 0, 255 },
        { 255, 0, 255 },  { 255, 150, 0 }, { 0, 0, 0 },     { 0, 0, 0 },
    };
    Color_RGB8* colour = &sColours[effect->EFFECT_KIND];

    EnMakerOcarina_BeginEffect(play, effect);
    OPEN_DISPS(play->state.gfxCtx);
    Gfx_SetupDL25_Xlu(play->state.gfxCtx);
    gDPSetPrimColor(POLY_XLU_DISP++, 0, 0, 255, 255, 255, effect->EFFECT_ALPHA);
    gDPSetEnvColor(POLY_XLU_DISP++, colour->r, colour->g, colour->b, 0);
    Matrix_ReplaceRotation(&play->billboardMtxF);
    Matrix_RotateZS(effect->EFFECT_SPIN, MTXMODE_APPLY);
    MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_XLU_DISP++, effect->gfx);
    CLOSE_DISPS(play->state.gfxCtx);
}

// A spark of a ball of light
void Ocarina_EffectSsFhgFlash_SpawnLightBall(PlayState* play, Vec3f* pos, Vec3f* velocity, Vec3f* accel, s16 scale,
                                             u8 colour) {
    EffectSs effect;

    EnMakerOcarina_NewEffect(&effect, pos, OCARINA_LIGHT_BALL, EnMakerOcarina_UpdateLightBall,
                             EnMakerOcarina_DrawLightBall);
    Math_Vec3f_Copy(&effect.velocity, velocity);
    Math_Vec3f_Copy(&effect.accel, accel);
    effect.EFFECT_KIND = MIN(colour, 8);
    effect.EFFECT_SCALE = scale;
    effect.EFFECT_ALPHA = 255;
    EffectSs_Insert(play, &effect);
}

// Its picture's model, and the first of its ten pictures (object_kingdodongo's)
#define OCARINA_MAGMA ((Gfx*)0x06024690)
#define OCARINA_MAGMA_PICTURE 0x0602D0E0
#define OCARINA_MAGMA_PICTURES 10

static void EnMakerOcarina_UpdateMagma(PlayState* play, u32 index, EffectSs* effect) {
    effect->EFFECT_TIMER += effect->EFFECT_RATE;
    if (effect->EFFECT_TIMER < 10) {
        return;
    }
    effect->EFFECT_TIMER -= 10;
    effect->EFFECT_FRAME++;
    if (effect->EFFECT_FRAME >= OCARINA_MAGMA_PICTURES) {
        effect->life = 0;
    }
}

static void EnMakerOcarina_DrawMagma(PlayState* play, u32 index, EffectSs* effect) {
    Color_RGBA8* prim = (Color_RGBA8*)&effect->vec.x;
    Color_RGBA8* env = (Color_RGBA8*)&effect->vec.y;
    s32 frame = MIN(effect->EFFECT_FRAME, OCARINA_MAGMA_PICTURES - 1);
    s32 fade = (effect->EFFECT_KIND == 0) ? 26 * frame : 0; // (one kind of it darkens as it goes)

    EnMakerOcarina_BeginEffect(play, effect);
    OPEN_DISPS(play->state.gfxCtx);
    MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
    POLY_XLU_DISP = Gfx_SetupDL(POLY_XLU_DISP, (effect->EFFECT_KIND == 0) ? SETUPDL_61 : SETUPDL_0);
    gDPSetPrimColor(POLY_XLU_DISP++, 0, 0, prim->r, CLAMP_MIN(prim->g - fade, 0), 0, prim->a);
    gDPSetEnvColor(POLY_XLU_DISP++, CLAMP_MIN(env->r - fade, 0), env->g, 0, env->a);
    gSPSegment(POLY_XLU_DISP++, 0x08, (u8*)effect->actor + (OCARINA_MAGMA_PICTURE & 0xFFFFFF) + 0x400 * frame);
    gSPDisplayList(POLY_XLU_DISP++, effect->gfx);
    CLOSE_DISPS(play->state.gfxCtx);
}

// The ring of fire a beast's great weight leaves on the ground
void Ocarina_EffectSsGMagma2_Spawn(PlayState* play, Vec3f* pos, Color_RGBA8* prim, Color_RGBA8* env, s16 rate, s16 kind,
                                   s16 scale) {
    EffectSs effect;

    EnMakerOcarina_NewEffect(&effect, pos, OCARINA_MAGMA, EnMakerOcarina_UpdateMagma, EnMakerOcarina_DrawMagma);
    Color_RGBA8_Copy((Color_RGBA8*)&effect.vec.x, prim);
    Color_RGBA8_Copy((Color_RGBA8*)&effect.vec.y, env);
    effect.EFFECT_RATE = rate;
    effect.EFFECT_KIND = kind;
    effect.EFFECT_SCALE = scale;
    EffectSs_Insert(play, &effect);
}

// The camera

// Their quakes, two at once at most: a new one takes the place of the older
static ModBossSway sQuakes[2];
static u8 sQuakeNext;

s32 Ocarina_Camera_RequestQuake(Camera* camera, s32 unused, s16 y, s32 duration) {
    ModBossSway* sway = &sQuakes[sQuakeNext];
    s16 perturb[4];

    sQuakeNext ^= 1;
    perturb[0] = y;
    perturb[1] = perturb[2] = perturb[3] = 0;
    ModBoss_SwayEnd(sway);
    ModBoss_QuakeEx(sway, sHost->play, QUAKE_TYPE_3, 25000, perturb, duration);
    return true;
}

// Its ways of following Link and its short looks at something aren't this game's: the camera stays as it is
s32 Ocarina_Camera_RequestSetting(Camera* camera, s16 setting) {
    return true;
}

s16 Ocarina_OnePointCutscene_Init(PlayState* play, s16 csId, s16 timer, Actor* actor, s16 parentCamId) {
    return CAM_ID_NONE;
}

// Sound

// The song for one of Ocarina's its creatures ask for (its NA_BGM_*): the project's own copy of it, or this game's
// nearest
static s32 EnMakerOcarina_Song(s32 song) {
    ModMakerSongRec rec;
    s32 i;

    for (i = 0; i < ModMaker_Count(MOD_MAKER_TABLE_SONGS); i++) {
        if (ModMaker_Record(MOD_MAKER_TABLE_SONGS, i, &rec, sizeof(ModMakerSongRec)) && (rec.ocarinas == song)) {
            return NA_BGM_MAKER_SONG_0 + i;
        }
    }
    switch (song) {
        case 0x21: // NA_BGM_BOSS_CLEAR
            return NA_BGM_CLEAR_BOSS;

        case 0x23: // NA_BGM_OPENING_GANON
        case 0x38: // NA_BGM_MINI_BOSS
            return NA_BGM_MINI_BOSS;

        default:
            return NA_BGM_BOSS;
    }
}

void Ocarina_func_800F436C(Vec3f* pos, u16 sfxId, f32 pitch) {
    static f32 sPitch;

    sPitch = (pitch < 0.75f) ? (pitch / 3.0f) + 0.5f : pitch;
    if (sPitch > 0.5f) {
        AudioSfx_PlaySfx(sfxId, pos, 4, &sPitch, &gSfxDefaultFreqAndVolScale, &gSfxDefaultReverb);
    }
}

/**
 * A command for the music, Ocarina's as this game's: a song there is the project's own copy of it, or this game's of the
 * same kind
 */
void Ocarina_Audio_QueueSeqCmd(u32 cmd) {
    if ((cmd >> 28) == SEQCMD_OP_PLAY_SEQUENCE) {
        cmd = (cmd & 0xFFFF0000) | EnMakerOcarina_Song(cmd & 0xFF);
    }
    AudioSeq_QueueSeqCmd(cmd);
}
/**
 * A switch flag of theirs (which of the 64 there are, the last 32 a room's): their numbers are that game's rooms', so
 * they're kept here, never among the project's. EN_MAKER_OCARINA_SWITCH_ON is always set
 */
static u32* EnMakerOcarina_Switch(s32 flag, u32* bit) {
    *bit = 1 << (flag & 0x1F);
    return &sHost->switches[(flag < 0x20) ? 0 : 1];
}

s32 Ocarina_Flags_GetSwitch(PlayState* play, s32 flag) {
    u32 bit;
    u32* switches = EnMakerOcarina_Switch(flag, &bit);

    return (flag == EN_MAKER_OCARINA_SWITCH_ON) || (*switches & bit);
}

void Ocarina_Flags_SetSwitch(PlayState* play, s32 flag) {
    u32 bit;
    u32* switches = EnMakerOcarina_Switch(flag, &bit);

    *switches |= bit;
}

void Ocarina_Flags_UnsetSwitch(PlayState* play, s32 flag) {
    u32 bit;
    u32* switches = EnMakerOcarina_Switch(flag, &bit);

    *switches &= ~bit;
}

/**
 * The kind of floor a Leever asks of, before it comes up and as it goes: sand, wherever its maker put it
 */
s32 Ocarina_Sand(CollisionContext* colCtx, CollisionPoly* poly, s32 bgId) {
    return FLOOR_TYPE_4;
}

