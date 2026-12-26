/*
 * File: z_en_maker_ocarina.c
 * Overlay: ovl_En_Maker_Ocarina
 * Description: Mod - the host of Ocarina of Time's creatures (src/mod_maker_ocarina.h): what their own code calls that
 * this game hasn't or does otherwise, a function each (Ocarina_<name>, with that game's arguments), and a blow of
 * Link's on one of them taken as that game takes it. Brought in with the first of them (ModMakerOcarina_MayLoad).
 *
 * Its functions are called by code that isn't ours, from anywhere in an actor's update or draw: each does only what the
 * game's own does, on the arguments given.
 */

#include "z_en_maker_ocarina.h"
#include "mod_boss.h"
#include "mod_hooks.h"
#include "kit/mod_fx.inc.c"
#include "kit/mod_link_act.inc.c"
#include "z_en_item00.h"
#include "zelda_arena.h"
#include "overlays/actors/ovl_En_Elf/z_en_elf.h"

// (never held still while a cutscene holds the rest: what it keeps for the creatures goes on)
#define FLAGS                                                                                              \
    (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED | ACTOR_FLAG_FREEZE_EXCEPTION | \
     ACTOR_FLAG_UPDATE_DURING_OCARINA)

#define THIS ((EnMakerOcarina*)thisx)

void EnMakerOcarina_Init(Actor* thisx, PlayState* play);
void EnMakerOcarina_Destroy(Actor* thisx, PlayState* play);
void EnMakerOcarina_Update(Actor* thisx, PlayState* play);
void EnMakerOcarina_Draw(Actor* thisx, PlayState* play);

ActorProfile En_Maker_Ocarina_Profile = {
    /**/ ACTOR_EN_MAKER_OCARINA,
    /**/ ACTORCAT_PROP,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnMakerOcarina),
    /**/ EnMakerOcarina_Init,
    /**/ EnMakerOcarina_Destroy,
    /**/ EnMakerOcarina_Update,
    /**/ EnMakerOcarina_Draw,
};

static EnMakerOcarina* sHost;

// A blow

// Ocarina's bits of damage (its DMG_*): the weapons its creatures know
#define OCARINA_DMG_NUT (1 << 0)
#define OCARINA_DMG_STICK (1 << 1)
#define OCARINA_DMG_SLINGSHOT (1 << 2)
#define OCARINA_DMG_EXPLOSIVE (1 << 3)
#define OCARINA_DMG_BOOMERANG (1 << 4)
#define OCARINA_DMG_ARROW (1 << 5)
#define OCARINA_DMG_HAMMER (1 << 6)
#define OCARINA_DMG_HOOKSHOT (1 << 7)
#define OCARINA_DMG_SLASH_1 (1 << 8) // A child's sword's, that takes 1
#define OCARINA_DMG_SLASH_2 (1 << 9) // A grown Link's, 2
#define OCARINA_DMG_SLASH_4 (1 << 10) // The great one's, 4
#define OCARINA_DMG_ARROW_FIRE (1 << 11)
#define OCARINA_DMG_ARROW_ICE (1 << 12)
#define OCARINA_DMG_ARROW_LIGHT (1 << 13)
#define OCARINA_DMG_MAGIC_LIGHT (1 << 19)
#define OCARINA_DMG_SHIELD (1 << 20)
#define OCARINA_DMG_RAY (1 << 21)
#define OCARINA_DMG_SPIN_1 (1 << 22)
#define OCARINA_DMG_SPIN_4 (1 << 23)
#define OCARINA_DMG_SPIN_2 (1 << 24)
#define OCARINA_DMG_JUMP_2 (1 << 25)
#define OCARINA_DMG_JUMP_8 (1 << 26)
#define OCARINA_DMG_JUMP_4 (1 << 27)
#define OCARINA_DMG_UNBLOCKABLE (1 << 29)
#define OCARINA_DMG_HAMMER_JUMP (1 << 30)

// Which of them each of this game's weapons is (its damage's bit): a sword's cut and a spin are by how hard they hit
static u32 sWeapons[32] = {
    OCARINA_DMG_NUT,         // DMG_DEKU_NUT
    OCARINA_DMG_STICK,       // DMG_DEKU_STICK
    OCARINA_DMG_SLASH_2,     // DMG_HORSE_TRAMPLE
    OCARINA_DMG_EXPLOSIVE,   // DMG_EXPLOSIVES
    OCARINA_DMG_BOOMERANG,   // DMG_ZORA_BOOMERANG
    OCARINA_DMG_ARROW,       // DMG_NORMAL_ARROW
    0,                       //
    OCARINA_DMG_HOOKSHOT,    // DMG_HOOKSHOT
    OCARINA_DMG_HAMMER,      // DMG_GORON_PUNCH
    OCARINA_DMG_SLASH_1,     // DMG_SWORD
    OCARINA_DMG_HAMMER_JUMP, // DMG_GORON_POUND
    OCARINA_DMG_ARROW_FIRE,  // DMG_FIRE_ARROW
    OCARINA_DMG_ARROW_ICE,   // DMG_ICE_ARROW
    OCARINA_DMG_ARROW_LIGHT, // DMG_LIGHT_ARROW
    OCARINA_DMG_HAMMER_JUMP, // DMG_GORON_SPIKES
    OCARINA_DMG_SLASH_1,     // DMG_DEKU_SPIN
    OCARINA_DMG_SLINGSHOT,   // DMG_DEKU_BUBBLE
    OCARINA_DMG_SLASH_2,     // DMG_DEKU_LAUNCH
    0,                       //
    OCARINA_DMG_SLASH_1,     // DMG_ZORA_BARRIER
    OCARINA_DMG_SHIELD,      // DMG_NORMAL_SHIELD
    OCARINA_DMG_RAY,         // DMG_LIGHT_RAY
    OCARINA_DMG_STICK,       // DMG_THROWN_OBJECT
    OCARINA_DMG_SLASH_2,     // DMG_ZORA_PUNCH
    OCARINA_DMG_SPIN_1,      // DMG_SPIN_ATTACK
    OCARINA_DMG_SLASH_4,     // DMG_SWORD_BEAM
    0,                       // DMG_NORMAL_ROLL
    0,                       //
    0,                       //
    OCARINA_DMG_UNBLOCKABLE, // DMG_UNBLOCKABLE
    0,                       //
    OCARINA_DMG_EXPLOSIVE,   // DMG_POWDER_KEG
};

/**
 * A blow's bits as Ocarina's: one weapon's as sWeapons has it, anything else (an enemy's own blow, every bit but the
 * shield's) as it is
 */
static u32 EnMakerOcarina_Weapon(u32 dmgFlags, s32 damage) {
    s32 i;

    if ((dmgFlags == 0) || (dmgFlags & (dmgFlags - 1))) {
        return dmgFlags;
    }
    if (dmgFlags == DMG_SWORD) {
        return (damage < 2) ? OCARINA_DMG_SLASH_1 : (damage < 3) ? OCARINA_DMG_SLASH_2
               : (damage < 8) ? OCARINA_DMG_SLASH_4 : OCARINA_DMG_JUMP_8;
    }
    if (dmgFlags == DMG_SPIN_ATTACK) {
        return (damage < 2) ? OCARINA_DMG_SPIN_1 : (damage < 3) ? OCARINA_DMG_SPIN_2 : OCARINA_DMG_SPIN_4;
    }
    for (i = 0; !(dmgFlags & (1 << i)); i++) {}
    return sWeapons[i];
}

// Collider `col`'s element `i`, NULL past its last
static ColliderElement* EnMakerOcarina_Element(Collider* col, s32 i) {
    switch (col->shape) {
        case COLSHAPE_JNTSPH:
            return (i < ((ColliderJntSph*)col)->count) ? &((ColliderJntSph*)col)->elements[i].base : NULL;

        case COLSHAPE_TRIS:
            return (i < ((ColliderTris*)col)->count) ? &((ColliderTris*)col)->elements[i].base : NULL;

        case COLSHAPE_CYLINDER:
            return (i == 0) ? &((ColliderCylinder*)col)->elem : NULL;

        case COLSHAPE_QUAD:
            return (i == 0) ? &((ColliderQuad*)col)->elem : NULL;

        case COLSHAPE_SPHERE:
            return (i == 0) ? &((ColliderSphere*)col)->elem : NULL;

        default:
            return NULL;
    }
}

#define BLOW_ELEMENTS 32 // The most a weapon's collider has

/**
 * One of the game's colliders (`atCol`: a weapon's) against one of an Ocarina creature's: the game's own test, with the
 * weapon's bits as Ocarina's while it's made (which of them a creature takes is by those). What hit it is then a copy
 * with those bits, as its code asks them of what hit it
 */
static void EnMakerOcarina_Strikes(PlayState* play, void* colChkCtx, void* atCol, void* acCol, void* vs) {
    u32 were[BLOW_ELEMENTS];
    ColliderElement* elem;
    ColliderElement* hit;
    s32 i;
    s32 j;

    for (i = 0; (i < BLOW_ELEMENTS) && ((elem = EnMakerOcarina_Element(atCol, i)) != NULL); i++) {
        were[i] = elem->atDmgInfo.dmgFlags;
        elem->atDmgInfo.dmgFlags = EnMakerOcarina_Weapon(were[i], elem->atDmgInfo.damage);
    }
    ((void (*)(PlayState*, void*, void*, void*))vs)(play, colChkCtx, atCol, acCol);
    for (j = 0; (hit = EnMakerOcarina_Element(acCol, j)) != NULL; j++) {
        if (!(hit->acElemFlags & ACELEM_HIT) || (hit->acHit != atCol)) {
            continue;
        }
        for (i = 0; (i < BLOW_ELEMENTS) && ((elem = EnMakerOcarina_Element(atCol, i)) != NULL); i++) {
            if (hit->acHitElem == elem) {
                sHost->blow = (sHost->blow + 1) % EN_MAKER_OCARINA_BLOWS;
                sHost->blows[sHost->blow] = *elem;
                hit->acHitElem = &sHost->blows[sHost->blow];
                break;
            }
        }
    }
    for (i = 0; (i < BLOW_ELEMENTS) && ((elem = EnMakerOcarina_Element(atCol, i)) != NULL); i++) {
        elem->atDmgInfo.dmgFlags = were[i];
    }
}

/**
 * What a blow does to an Ocarina creature (its CollisionCheck_ApplyDamage): what its own table says of the weapon, or
 * with no table, what the weapon does less what it's guarded against
 */
static void EnMakerOcarina_Hurts(PlayState* play, void* colliding, void* element) {
    Collider* col = colliding;
    ColliderElement* elem = element;
    CollisionCheckInfo* info = &col->actor->colChkInfo;
    f32 damage;
    u32 flags;
    s32 i;

    if (elem->acHitElem == NULL) {
        return;
    }
    flags = elem->acHitElem->atDmgInfo.dmgFlags;
    if (info->damageTable == NULL) {
        damage = CLAMP_MIN(elem->acHitElem->atDmgInfo.damage - elem->acDmgInfo.defense, 0);
    } else {
        for (i = 0; (i < ARRAY_COUNT(info->damageTable->attack) - 1) && !(flags & 1); i++) {
            flags >>= 1;
        }
        damage = info->damageTable->attack[i] & 0xF;
        info->damageEffect = (info->damageTable->attack[i] >> 4) & 0xF;
    }
    if (!(col->acFlags & AC_HARD)) {
        if (col->actor->colChkInfo.health != 0) {
            damage = ModHooks_Hit(play, col->actor, (elem->acHit != NULL) ? elem->acHit->actor : NULL,
                                  (elem->acHit != NULL) ? elem->acHit->atFlags : 0,
                                  elem->acHitElem->atDmgInfo.dmgFlags, damage);
        }
        info->damage += damage;
    }
}

#include "z_en_maker_ocarina_calls.inc.c"

#define OCARINA_CALL(name) (u32)Ocarina_##name,
static u32 sCalls[] = {
#include "mod_maker_ocarina_calls.def"
};
#undef OCARINA_CALL

#define MIPS_J 0x08000000

void EnMakerOcarina_Init(Actor* thisx, PlayState* play) {
    EnMakerOcarina* this = THIS;
    s32 i;

    // One a creature brought in with params of its own is somebody to be there alone (maker/oot/actor_names.py's OTHERS)
    if ((gModMakerOcarina.host != NULL) && (this->actor.params != 0)) {
        this->actor.update = Actor_Noop;
        return;
    }
    if ((gModMakerOcarina.host != NULL) || (gModMakerOcarina.data == 0)) {
        Actor_Kill(&this->actor);
        return;
    }
    this->actor.room = -1;
    this->play = play;
    this->room = play->roomCtx.curRoom.num;
    DmaMgr_RequestSync(&this->data, gModMakerOcarina.data, sizeof(this->data));
    sHost = this;
    gModMakerOcarina.host = this;
    gModMakerOcarina.strikes = EnMakerOcarina_Strikes;
    gModMakerOcarina.hurts = EnMakerOcarina_Hurts;
    for (i = 0; i < MOD_MAKER_OCARINA_CALL_MAX; i++) {
        gModMakerOcarinaCalls[i][0] = MIPS_J | ((sCalls[i] >> 2) & 0x03FFFFFF);
    }
    osWritebackDCache(gModMakerOcarinaCalls, sizeof(gModMakerOcarinaCalls));
    osInvalICache(gModMakerOcarinaCalls, sizeof(gModMakerOcarinaCalls));
    gModMakerOcarinaSave.linkAge = MOD_MAKER_OCARINA_CHILD;
    for (i = 0; i < ARRAY_COUNT(gModMakerOcarinaSave.inventory); i++) {
        gModMakerOcarinaSave.inventory[i] = ITEM_NONE;
    }
}

void EnMakerOcarina_Destroy(Actor* thisx, PlayState* play) {
    s32 i;

    for (i = 0; i < ARRAY_COUNT(sQuakes); i++) {
        ModBoss_SwayEnd(&sQuakes[i]);
    }
}

// What Tatl says of one of them, past this and short of TATL_HINT_ID_NONE: nothing (maker/oot/actor_names.py's NO_HINT)
#define OCARINA_NO_HINT 0x80
// The first of the 256 numbers that are nowhere in this game (its NOWHERE)
#define OCARINA_NOWHERE 0x7F00

// Where the Forest Temple's halls are that three of the four Poe Sisters go to, to fight Link there (x and z)
static f32 sSistersHalls[][2] = { { -632.0f, -3440.0f }, { 752.0f, -3440.0f }, { 1992.0f, -1440.0f } };

// Link's last blow to Ganon, and as he stands after it. This game's Player has the two still, with a sword put in his
// hand that it knows for two of his forms only, and stops for the others: two of its ways that no creature asks for
// (maker/oot/actor_names.py's PLAYER_CSACTION_97 and 98) are given their animations here
typedef struct OcarinaBlow {
    /* 0x0 */ s32 csAction;
    /* 0x4 */ PlayerAnimationHeader* anim;
} OcarinaBlow; // size = 0x8
static OcarinaBlow sLastBlow[] = {
    { PLAYER_CSACTION_74, &gPlayerAnim_link_last_hit_motion1 },
    { PLAYER_CSACTION_75, &gPlayerAnim_link_last_hit_motion2 },
};

static void EnMakerOcarina_LastBlow(PlayState* play, Player* player) {
    s32 i;

    if ((player->csActor == NULL) || !ModMakerOcarina_Is(player->csActor)) {
        return;
    }
    for (i = 0; i < ARRAY_COUNT(sLastBlow); i++) {
        ModBoss_PlayerActInstead(play, sLastBlow[i].csAction, sLastBlow[i].anim, 2.0f / 3.0f);
    }
}

void EnMakerOcarina_Update(Actor* thisx, PlayState* play) {
    EnMakerOcarina* this = THIS;
    Actor* actor;
    s32 i;
    s32 j;

    if (this->room != play->roomCtx.curRoom.num) {
        this->room = play->roomCtx.curRoom.num;
        this->switches[0] = this->switches[1] = 0;
    }
    MOD_MAKER_OCARINA_ROOM(play) = play->roomCtx.curRoom.num;
    MOD_MAKER_OCARINA_EFFECTS(play) = play->specialEffects;
    MOD_MAKER_OCARINA_FRAMES(play) = play->gameplayFrames;
    EnMakerOcarina_LastBlow(play, GET_PLAYER(play));
    for (i = 0; i < ACTORCAT_MAX; i++) {
        for (actor = play->actorCtx.actorLists[i].first; actor != NULL; actor = actor->next) {
            if (!ModMakerOcarina_Is(actor)) {
                continue;
            }
            if ((u8)actor->hintId >= OCARINA_NO_HINT) {
                actor->hintId = TATL_HINT_ID_NONE;
            }
            for (j = 0; j < ARRAY_COUNT(sSistersHalls); j++) { // (hers is where she is)
                if ((actor->home.pos.x == sSistersHalls[j][0]) && (actor->home.pos.z == sSistersHalls[j][1])) {
                    actor->home.pos.x = actor->world.pos.x;
                    actor->home.pos.z = actor->world.pos.z;
                }
            }
        }
    }
    // A flare's size is a half there, which its actor puts in the first two bytes of this game's
    if (gCustomLensFlare1On && ((*(u32*)&D_801F4E44 & 0xFFFF) == 0) && (*(u32*)&D_801F4E44 < 0x04000000)) {
        D_801F4E44 = (s16)(*(u32*)&D_801F4E44 >> 16);
    }
}

/**
 * After every creature's Draw, and before a boss's: one that has just come has its effects told of by now. A Gerudo Thief
 * who has Link sends him to one of that game's scenes there, by a number that's nowhere in this one
 * (maker/oot/actor_names.py's NOWHERE). He's taken where a Wallmaster takes him
 */
void EnMakerOcarina_Draw(Actor* thisx, PlayState* play) {
    MOD_MAKER_OCARINA_EFFECTS(play) = play->specialEffects;
    if ((play->transitionTrigger == TRANS_TRIGGER_START) && ((play->nextEntrance & 0xFF00) == OCARINA_NOWHERE)) {
        func_80169FDC(play);
    }
}
