/*
 * File: z_mod_boss_combat.c
 * Description: Mod - the boss kit's part about fighting (see mod_boss_combat.h)
 *
 * The kit's pieces about fighting, in the order the header gives them. Everything here runs from a boss's own update
 * (or only draws, from its draw), so a time stop freezes it with the boss; what reaches Link or puts up a collider
 * checks ModBoss_TimeStopped() too, for the one update a boss gets as a time stop begins.
 */

#include "global.h"
#include "mod_boss.h"
#include "mod_ability.h"
#include "mod_blade.h"
#include "mod_dev.h"
#include "overlays/effects/ovl_Effect_Ss_Hitmark/z_eff_ss_hitmark.h"

// Health: a blow's jolt, and how long blows close together count as a streak
#define HEALTH_FLINCH 8
#define HEALTH_STREAK_FRAMES 60
// Choosing: how near in height Link has to be for a LEVEL attack, and how long to wait when nothing fits
#define ATTACK_LEVEL 80.0f
#define ATTACK_RETRY 10
// A lob's size (where it touches Link or the boss), and how a bounce takes its speed
// A ring's band (Link this near its edge is in it) and height (what's this far above or below it is clear of it)

// ---------------------------------------------------------------------------------------------------------------------
// The damage table, and what hit the boss

DamageTable gModDamageTable = {
    /* Deku Nut       */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_STUN),
    /* Deku Stick     */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Horse trample  */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Explosives     */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Zora boomerang */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Normal arrow   */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE), // The flyer's guns, the revolver
    /* UNK_DMG_0x06   */ DMG_ENTRY(MOD_DMG_IMMUNE, MOD_DMGEFF_NONE),
    /* Hookshot       */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_STUN),
    /* Goron punch    */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE), // Telekinesis's throws, the truck
    /* Sword          */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Goron pound    */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Fire arrow     */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_FIRE), // The fire power
    /* Ice arrow      */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_FREEZE),
    /* Light arrow    */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_LIGHT),
    /* Goron spikes   */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Deku spin      */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_STUN),
    /* Deku bubble    */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Deku launch    */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* UNK_DMG_0x12   */ DMG_ENTRY(MOD_DMG_IMMUNE, MOD_DMGEFF_NONE),
    /* Zora barrier   */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_SHOCK),
    /* Normal shield  */ DMG_ENTRY(MOD_DMG_IMMUNE, MOD_DMGEFF_NONE),
    /* Light ray      */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_LIGHT), // Only with MOD_AC_DMGFLAGS_LIGHT
    /* Thrown object  */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Zora punch     */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE), // The companion
    /* Spin attack    */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Sword beam     */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
    /* Normal Roll    */ DMG_ENTRY(MOD_DMG_IMMUNE, MOD_DMGEFF_NONE),
    /* UNK_DMG_0x1B   */ DMG_ENTRY(MOD_DMG_IMMUNE, MOD_DMGEFF_NONE),
    /* UNK_DMG_0x1C   */ DMG_ENTRY(MOD_DMG_IMMUNE, MOD_DMGEFF_NONE),
    /* Unblockable    */ DMG_ENTRY(MOD_DMG_IMMUNE, MOD_DMGEFF_NONE),
    /* UNK_DMG_0x1E   */ DMG_ENTRY(MOD_DMG_IMMUNE, MOD_DMGEFF_NONE),
    /* Powder Keg     */ DMG_ENTRY(MOD_DMG_X1, MOD_DMGEFF_NONE),
};

s32 ModHit_Source(PlayState* play, Actor* by, u32 dmgFlags) {
    Player* player;

    if (by == NULL) {
        return MOD_SRC_OTHER;
    }
    switch (by->id) {
        case ACTOR_EN_ARROW:
            if (dmgFlags & DMG_FIRE_ARROW) {
                return MOD_SRC_FIRE_ARROW;
            }
            if (dmgFlags & DMG_ICE_ARROW) {
                return MOD_SRC_ICE_ARROW;
            }
            if (dmgFlags & DMG_LIGHT_ARROW) {
                return MOD_SRC_LIGHT_ARROW;
            }
            if (dmgFlags & DMG_DEKU_NUT) {
                return MOD_SRC_NUT;
            }
            return (dmgFlags & DMG_DEKU_BUBBLE) ? MOD_SRC_DEKU : MOD_SRC_ARROW;
        case ACTOR_EN_BOM:
            return (dmgFlags & DMG_POWDER_KEG) ? MOD_SRC_KEG : MOD_SRC_EXPLOSION;
        case ACTOR_EN_BOM_CHU:
            return MOD_SRC_EXPLOSION;
        case ACTOR_EN_BOOM:
            return MOD_SRC_ZORA;
        case ACTOR_EN_M_THUNDER:
            // The spin attack's energy, and the Fierce Deity's beam
            return (dmgFlags & DMG_SWORD_BEAM) ? MOD_SRC_BEAM : MOD_SRC_SPIN;
        case ACTOR_ARMS_HOOK:
            return MOD_SRC_HOOKSHOT;
        case ACTOR_MIR_RAY3:
            return MOD_SRC_MIRROR;
        // The mod's weapons, which borrow the game's bits: a case each
        case ACTOR_PLAYER:
            break;
        default:
            return MOD_SRC_OTHER;
    }
    player = (Player*)by;
    if (player->transformation == PLAYER_FORM_FIERCE_DEITY) {
        return MOD_SRC_FIERCE_DEITY;
    }
    if (dmgFlags & (DMG_GORON_PUNCH | DMG_GORON_POUND | DMG_GORON_SPIKES)) {
        return MOD_SRC_GORON;
    }
    if (dmgFlags & DMG_ZORA_BARRIER) {
        return MOD_SRC_BARRIER;
    }
    if (dmgFlags & DMG_ZORA_PUNCH) {
        return MOD_SRC_ZORA;
    }
    if (dmgFlags & (DMG_DEKU_SPIN | DMG_DEKU_LAUNCH)) {
        return MOD_SRC_DEKU;
    }
    if (dmgFlags & DMG_SPIN_ATTACK) {
        return MOD_SRC_SPIN;
    }
    // A blade's blow: the one in his hand's (the blade registry's line), his own sword's or a stick's otherwise
    return ModBlade_Source(player);
}

/**
 * The element of `col` (any shape) the game found hit, and which (-1: the collider has only one); every element's hit
 * flag cleared
 */
static ColliderElement* ModBossHurt_HitElement(Collider* col, s8* part) {
    ColliderElement* found = NULL;
    ColliderElement* elem;
    s32 count = 0;
    s32 size = 0;
    u8* first = NULL;
    s32 i;

    *part = -1;
    switch (col->shape) {
        case COLSHAPE_JNTSPH:
            count = ((ColliderJntSph*)col)->count;
            first = (u8*)((ColliderJntSph*)col)->elements;
            size = sizeof(ColliderJntSphElement);
            break;
        case COLSHAPE_TRIS:
            count = ((ColliderTris*)col)->count;
            first = (u8*)((ColliderTris*)col)->elements;
            size = sizeof(ColliderTrisElement);
            break;
        case COLSHAPE_CYLINDER:
            found = &((ColliderCylinder*)col)->elem;
            break;
        case COLSHAPE_QUAD:
            found = &((ColliderQuad*)col)->elem;
            break;
    }
    if (found != NULL) {
        if (!(found->acElemFlags & ACELEM_HIT)) {
            found = NULL;
        }
        if (found != NULL) {
            found->acElemFlags &= ~ACELEM_HIT;
        }
        return found;
    }
    // Each element's ColliderElement is its first member
    for (i = 0; (first != NULL) && (i < count); i++) {
        elem = (ColliderElement*)(first + i * size);
        if (elem->acElemFlags & ACELEM_HIT) {
            elem->acElemFlags &= ~ACELEM_HIT;
            if (found == NULL) {
                found = elem;
                *part = i;
            }
        }
    }
    return found;
}

s32 ModHurt_ReadCol(ModBossHurt* hurt, PlayState* play, Actor* boss, Collider* col, s32 devBlow) {
    u8 flags = col->acFlags;
    ColliderElement* elem;
    Collider* at;
    u32 effect;
    f32 damage;

    hurt->result = MOD_HURT_NONE;
    hurt->source = MOD_SRC_OTHER;
    hurt->effect = MOD_DMGEFF_NONE;
    hurt->damage = 0;
    hurt->dmgFlags = 0;
    hurt->byLink = false;
    hurt->yaw = boss->shape.rot.y;
    col->acFlags &= ~(AC_HIT | AC_BOUNCED);
    elem = ModBossHurt_HitElement(col, &hurt->part);
    if (!(flags & AC_HIT) || (elem == NULL)) {
        // The developer kit's boss blows (mod_dev.h): with nothing on it, a HIT of Link's sword handed to the boss as it
        // is (its damage MOD_DEV_BLOW_DAMAGE: not its damage table's, a defence's or a clang, whether or not the
        // collider was up), for the boss to take as any blow
        if (devBlow && ModDev_BossBlowDue(play, boss)) {
            hurt->part = -1;
            hurt->pos = boss->focus.pos;
            hurt->damage = MOD_DEV_BLOW_DAMAGE;
            hurt->dmgFlags = DMG_SWORD;
            hurt->source = MOD_SRC_SWORD;
            hurt->byLink = true;
            hurt->yaw = Actor_WorldYawTowardActor(&GET_PLAYER(play)->actor, boss);
            hurt->result = MOD_HURT_HIT;
            return MOD_HURT_HIT;
        }
        return MOD_HURT_NONE;
    }
    hurt->pos.x = elem->acDmgInfo.hitPos.x;
    hurt->pos.y = elem->acDmgInfo.hitPos.y;
    hurt->pos.z = elem->acDmgInfo.hitPos.z;
    if (!(flags & (AC_BOUNCED | AC_HARD))) {
        // A blow that landed while the boss was frozen: the game zeroed its damage and effect meanwhile, and what struck
        // may be gone, so it's never looked at. A fresh one always leaves one or the other (the game drops a blow with
        // neither), so nothing fresh is lost
        if ((boss->colChkInfo.damage == 0) && (boss->colChkInfo.damageEffect == 0)) {
            return MOD_HURT_NONE;
        }
        at = elem->acHit;
        // This element's own, not the actor's (the most of any of its colliders', with the last one's effect)
        damage = CollisionCheck_GetDamageAndEffectOnElementAC(at, elem->acHitElem, col, elem, &effect);
        damage = CollisionCheck_ApplyElementATDefense(damage, elem);
        hurt->effect = effect;
        if (effect != MOD_DMGEFF_CLANG) {
            hurt->damage = (damage >= 1.0f) ? (s16)damage : 0;
            hurt->dmgFlags = elem->acHitElem->atDmgInfo.dmgFlags;
            hurt->source = ModHit_Source(play, at->actor, hurt->dmgFlags);
            hurt->byLink = ModDev_ByLink(play, at->actor, at->atFlags, hurt->dmgFlags);
            if (at->actor != NULL) {
                hurt->yaw = Actor_WorldYawTowardActor(at->actor, boss);
            }
            hurt->result = MOD_HURT_HIT;
            return MOD_HURT_HIT;
        }
    }
    // A clang. A metal collider's the game gives its own spark and sound
    if (col->colMaterial != COL_MATERIAL_METAL) {
        EffectSsHitmark_SpawnFixedScale(play, EFFECT_HITMARK_METAL, &hurt->pos);
        SoundSource_PlaySfxAtFixedWorldPos(play, &hurt->pos, 20, NA_SE_IT_SHIELD_REFLECT_SW);
    }
    hurt->result = MOD_HURT_CLANG;
    return MOD_HURT_CLANG;
}

s32 ModHurt_Read(ModBossHurt* hurt, PlayState* play, Actor* boss, Collider* col) {
    return ModHurt_ReadCol(hurt, play, boss, col, true);
}

// ---------------------------------------------------------------------------------------------------------------------
// Health

void ModHealth_Init(ModBossHealth* hp, s16 max) {
    bzero(hp, sizeof(ModBossHealth));
    hp->health = hp->max = max;
    hp->holdBlow = true;
    hp->iframes = 10;
    hp->scale = 1.0f;
}

s32 ModHealth_TakeHit(ModBossHealth* hp, PlayState* play, Actor* boss, ModBossHurt* hurt) {
    s32 damage = hurt->damage;

    if ((hurt->result != MOD_HURT_HIT) || (damage <= 0)) {
        return 0;
    }
    // A blow counted (countHits): the awakened Master Sword's 3, half again the Fierce Deity's 2 (its damage, 6, half
    // again his 4), its spin too (the game's own spin in a fight, a source of its own, MOD_SRC_SPIN, as his spin is
    // counted by his form); anything else 1, its ghost blades too
    if (hp->countHits) {
        Player* player = GET_PLAYER(play);

        damage = (hurt->source == MOD_SRC_MASTER_AWAKENED)                  ? 3
                 : (player->transformation == PLAYER_FORM_FIERCE_DEITY) ? 2
                                                                         : 1;
    }
    // A blow of Link's as the developer kit's tools have it (never an explosion he didn't set off)
    if (hurt->byLink) {
        return ModBossHealth_HurtByLink(hp, play, boss, damage, &hurt->pos);
    }
    return ModHealth_Hurt(hp, play, boss, damage, &hurt->pos);
}

s32 ModBossHealth_HurtByLink(ModBossHealth* hp, PlayState* play, Actor* boss, s32 damage, Vec3f* pos) {
    // One hit kills: all it has, past its scale; ModHealth_Hurt stops it at the next phase's line, so a boss goes
    // down a phase a blow, each with its own end
    if (hp->scale > 0.0f) {
        damage = ModDev_LinksBlow(damage, (s32)(hp->health / hp->scale) + 1);
    }
    return ModHealth_Hurt(hp, play, boss, damage, pos);
}

s32 ModHealth_Hurt(ModBossHealth* hp, PlayState* play, Actor* boss, s32 damage, Vec3f* pos) {
    s32 flags = MODHEALTH_HIT;
    s32 next;
    s32 left;

    if ((hp->invincible > 0) || (hp->health <= 0) || (damage <= 0) || (hp->scale <= 0.0f)) {
        return 0;
    }
    damage = (s32)(damage * hp->scale + 0.5f);
    if (damage < 1) {
        damage = 1;
    }
    // The next line it can't pass in one blow: the next phase's, or the end
    next = (hp->phase < MODHEALTH_PHASES_MAX) ? hp->phaseAt[hp->phase] : 0;
    left = hp->health - damage;
    if (left <= next) {
        if (hp->holdBlow && !ModBoss_CanStartCutscene(play)) {
            // Its cutscene can't start (Link on Epona: a cutscene there crashes the game): it hangs on just above
            left = next + 1;
        } else if (next > 0) {
            left = next;
            hp->phase++;
            flags |= MODHEALTH_PHASE;
        } else {
            left = 0;
            flags |= MODHEALTH_DEFEAT;
        }
    }
    hp->health = left;
    hp->invincible = hp->iframes;
    hp->flinch = HEALTH_FLINCH;
    // On itself only: other actors use their own filter as a timer
    Actor_SetColorFilter(boss, COLORFILTER_COLORFLAG_RED, 255, COLORFILTER_BUFFLAG_OPA, hp->iframes);
    CollisionCheck_RedBlood(play, NULL, (pos != NULL) ? pos : &boss->focus.pos);
    // Blows close together stagger it, but not while it reels already, nor the blow that ends a phase
    if (!(flags & (MODHEALTH_PHASE | MODHEALTH_DEFEAT)) && (hp->staggerHits != 0) && (hp->staggered == 0)) {
        hp->streak = (hp->streakTimer > 0) ? hp->streak + 1 : 1;
        hp->streakTimer = HEALTH_STREAK_FRAMES;
        if (hp->streak >= hp->staggerHits) {
            hp->streak = 0;
            hp->flinch = 0;
            hp->staggered = hp->staggerFrames;
            flags |= MODHEALTH_STAGGER;
        }
    }
    return flags;
}

void ModHealth_Update(ModBossHealth* hp) {
    DECR(hp->invincible);
    DECR(hp->flinch);
    DECR(hp->streakTimer);
    DECR(hp->staggered);
}

// ---------------------------------------------------------------------------------------------------------------------
// Stuns, burns and ice: ModStatus_Init, _Apply, _Update and _Draw are the status kit's, src/kit/mod_boss_status.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Its blows as colliders (ModHitbox_Init, _Destroy, _Arm, _Update) are the hitbox kit's, src/kit/mod_boss_hitbox.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Choosing its attacks

void ModAttacks_Init(ModBossAttacks* atk, s16 firstWait) {
    bzero(atk, sizeof(ModBossAttacks));
    atk->wait = firstWait;
    atk->last = -1;
}

s32 ModAttacks_Update(ModBossAttacks* atk, PlayState* play) {
    s32 i;

    for (i = 0; i < MOD_ATTACKS_MAX; i++) {
        DECR(atk->cooldown[i]);
    }
    // Only while Link can be attacked: no pressing on while he talks, dies or is in a cutscene
    if ((atk->wait > 0) && !(ModBoss_PlayerSituation(play) & (MODBOSS_LINK_CUTSCENE | MODBOSS_LINK_DEAD |
                                                              MODBOSS_LINK_TEXT | MODBOSS_LINK_TRANSITION))) {
        atk->wait--;
    }
    return atk->wait <= 0;
}

/**
 * Whether `a` may be chosen now
 */
static s32 ModBossAttacks_Fits(ModBossAttacks* atk, PlayState* play, Actor* boss, const ModBossAttack* a, s32 i,
                               s32 phase, s32 footing) {
    if ((a->weight == 0) || (atk->cooldown[i] > 0) || (phase < a->phase) ||
        ((a->flags & MOD_ATK_NO_REPEAT) && (a->id == atk->last)) ||
        ((a->flags & MODBOSS_ATK_DECK) && (atk->dealt & (1 << i))) || (boss->xzDistToPlayer < a->minDist) ||
        ((a->maxDist > 0) && (boss->xzDistToPlayer > a->maxDist))) {
        return false;
    }
    if (((a->flags & MOD_ATK_GROUNDED) && (footing != MODBOSS_FOOT_GROUND)) ||
        ((a->flags & MOD_ATK_AIRBORNE) && (footing != MODBOSS_FOOT_AIR) && (footing != MODBOSS_FOOT_FLYING)) ||
        ((a->flags & MOD_ATK_LEVEL) && (fabsf(boss->playerHeightRel) > ATTACK_LEVEL))) {
        return false;
    }
    // Last, the costly one: a line from its eyes to him
    return !(a->flags & MOD_ATK_SIGHT) ||
           ModBoss_CanSeePlayer(play, boss, boss->focus.pos.y - boss->world.pos.y, 10000.0f, 0);
}

s32 ModAttacks_Choose(ModBossAttacks* atk, PlayState* play, Actor* boss, const ModBossAttack* table, s32 count,
                      s32 phase, s16 gap) {
    s32 footing = ModBoss_PlayerFooting(play);
    u16 fits = 0;
    s32 total = 0;
    f32 roll;
    s32 i;
    s32 deal;

    count = CLAMP_MAX(count, MOD_ATTACKS_MAX);
    // The lines that fit; with none (the deck's lines all dealt), a fresh deck, its first never the one dealt last
    // (unless it's all that fits)
    for (deal = 0; deal < 3; deal++) {
        for (i = 0; i < count; i++) {
            if (ModBossAttacks_Fits(atk, play, boss, &table[i], i, phase, footing) &&
                !((deal == 1) && (table[i].flags & MODBOSS_ATK_DECK) && (table[i].id == atk->last))) {
                fits |= 1 << i;
                total += table[i].weight;
            }
        }
        if ((total > 0) || ((deal == 0) && (atk->dealt == 0))) {
            break;
        }
        atk->dealt = 0;
    }
    if (total == 0) {
        atk->wait = ATTACK_RETRY;
        return -1;
    }
    roll = Rand_ZeroFloat(total);
    for (i = 0; i < count; i++) {
        if (!(fits & (1 << i))) {
            continue;
        }
        roll -= table[i].weight;
        if ((roll < 0.0f) || (i == count - 1)) {
            break;
        }
    }
    // (The last that fits, if the roll ran past the end)
    while (!(fits & (1 << i))) {
        i--;
    }
    atk->cooldown[i] = table[i].cooldown;
    atk->last = table[i].id;
    if (table[i].flags & MODBOSS_ATK_DECK) {
        atk->dealt |= 1 << i;
    }
    atk->wait = gap;
    return table[i].id;
}

// ---------------------------------------------------------------------------------------------------------------------
// An attack as a timeline

void ModMove_Start(ModBossMove* move, const ModBossStep* steps, f32 haste) {
    move->steps = steps;
    move->step = -1;
    move->timer = 0;
    move->haste = (haste > 0.0f) ? haste : 1.0f;
    move->lunge = 0.0f;
    move->event = 0;
}

/**
 * A step's frames as the move counts them, its haste's
 */
s32 ModBossMove_StepFrames(ModBossMove* move, const ModBossStep* step) {
    s32 frames = (s16)(step->frames * move->haste + 0.5f);

    return (frames < 1) ? 1 : frames;
}

const ModBossStep* ModMove_Update(ModBossMove* move, Actor* boss) {
    const ModBossStep* step;

    move->event = 0;
    if (move->steps == NULL) {
        return NULL;
    }
    if (move->timer <= 0) {
        move->step++;
        step = &move->steps[move->step];
        if (step->frames == 0) {
            move->steps = NULL;
            boss->speed = 0.0f;
            return NULL;
        }
        move->timer = ModBossMove_StepFrames(move, step);
        if (step->lunge == MOD_LUNGE_THROUGH) {
            // Through where Link stands now, and a little past him, in the step's time
            boss->shape.rot.y = boss->yawTowardsPlayer;
            move->lunge = (boss->xzDistToPlayer + 120.0f) / move->timer;
        } else {
            move->lunge = step->lunge / move->haste;
        }
        move->event = step->event;
    }
    step = &move->steps[move->step];
    move->timer--;
    boss->shape.rot.y += step->spin;
    if (step->flags & MOD_STEP_TRACK) {
        Math_SmoothStepToS(&boss->shape.rot.y, boss->yawTowardsPlayer, 3, 0x1000, 0x100);
    }
    boss->world.rot.y = boss->shape.rot.y;
    boss->speed = move->lunge;
    if (step->lunge != MOD_LUNGE_THROUGH) {
        move->lunge *= 0.85f;
    }
    return step;
}

// ---------------------------------------------------------------------------------------------------------------------
// Warnings (ModWarn_Place, _Move, _Update, _Draw) are the warn kit's, src/kit/mod_boss_warn.inc.c

void ModGlint(PlayState* play, Actor* boss, Vec3f* pos) {
    static Color_RGBA8 sGlintPrim = { 255, 255, 220, 255 };
    static Color_RGBA8 sGlintEnv = { 255, 160, 60, 255 };

    EffectSsKirakira_SpawnSmall(play, pos, &gZeroVec3f, &gZeroVec3f, &sGlintPrim, &sGlintEnv);
    Actor_PlaySfx(boss, NA_SE_SY_LOCK_ON);
}

// ---------------------------------------------------------------------------------------------------------------------
// Things it throws

s32 ModBoss_PlayerDeflects(PlayState* play, Vec3f* pos, f32 radius, s32 how) {
    Player* player = GET_PLAYER(play);
    s32 guard;

    if (ModBoss_TimeStopped()) {
        return 0;
    }
    guard = ModBoss_PlayerGuard(play, pos);
    // The Hero's Shield, as the Octoroks' rocks: its own guard, or a Goron's or Deku's with it on him
    if ((how & MOD_DEFLECT_SHIELD) && (player->currentShield == PLAYER_SHIELD_HEROS_SHIELD) &&
        ((guard == MODBOSS_GUARD_SHIELD) || (guard == MODBOSS_GUARD_ALL_ROUND))) {
        return MOD_DEFLECT_SHIELD;
    }
    // The Mirror Shield facing it squarely, as Majora's beam
    if ((how & MOD_DEFLECT_MIRROR) && (guard == MODBOSS_GUARD_MIRROR) &&
        (ABS_ALT(BINANG_SUB(Math_Vec3f_Yaw(&player->actor.world.pos, pos), player->actor.shape.rot.y)) < 0x2000)) {
        return MOD_DEFLECT_MIRROR;
    }
    // His blade (its tip and middle, last frame's: a little leeway)
    if ((how & MOD_DEFLECT_SWORD) && (player->meleeWeaponState != 0)) {
        Vec3f mid;

        Math_Vec3f_Lerp(&player->meleeWeaponInfo[0].tip, &player->meleeWeaponInfo[0].base, 0.5f, &mid);
        if ((Math_Vec3f_DistXYZ(pos, &player->meleeWeaponInfo[0].tip) < radius + 10.0f) ||
            (Math_Vec3f_DistXYZ(pos, &mid) < radius + 10.0f)) {
            return MOD_DEFLECT_SWORD;
        }
    }
    return 0;
}

// A boss's lobs (ModBoss_LobVelocity, ModLobs_Throw, _Update, _Draw, _Clear) are the lobs kit's,
// src/kit/mod_boss_lobs.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Hazards (ModHazards_Ring, _Fire, _Rock, _Update, _Draw, _Clear) are the hazards kit's,
// src/kit/mod_boss_hazards.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Hit-stop and slow motion (ModHitStop, ModBoss_SlowMotion) are the trail kit's, src/kit/mod_boss_trail.inc.c

// ---------------------------------------------------------------------------------------------------------------------
// Trails (ModTrail_Push, _Fade, _Draw) are the trail kit's, src/kit/mod_boss_trail.inc.c, and so are ModHealth_Fraction and
// ModBossMove_Frames
