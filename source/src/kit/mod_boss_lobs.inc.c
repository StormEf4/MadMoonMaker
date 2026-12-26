/*
 * File: mod_boss_lobs.inc.c
 * Description: Mod - what only some lobs need, an overlay kit (see mod_boss_combat.h, "Things it throws")
 *
 * ModBossLobs throws, flies, bounces and sets off its lobs, and lays one on its fuse (ModBossLobs.fuse): ModLobs_Throw,
 * _Update, _Draw, _Clear and ModBoss_LobVelocity (with ModBoss_PlayerTouches, whether a point touches Link's body), here
 * since memory E (the code segment's before). Then the rest: one set off now (an airburst), a warning ring where each lands that goes with
 * it, a look of the boss's own for each, and Link's side's lobs striking what they reach. Compiled into each actor that
 * uses them, its C file including mod_boss.h, then this file (#include "kit/mod_boss_lobs.inc.c"). Static, so two
 * overlays that include it never define one symbol; UNUSED, so an actor that calls only some of them gets no warning
 * for the rest.
 *
 * All of it is called from its boss's own update and draw, so frozen with it in stopped time.
 */

#ifndef MOD_BOSS_LOBS_INC_C
#define MOD_BOSS_LOBS_INC_C

#include "global.h"
#include "mod_boss.h"
#include "kit/mod_boss_fx.inc.c"
#include "kit/mod_boss_warn.inc.c"
#include "kit/mod_boss_hitbox.inc.c"

// ---------------------------------------------------------------------------------------------------------------------
// The lobs themselves: thrown, flying, bouncing, going off (ModBossLobs, the actor's own)

#define LOB_RADIUS 15.0f
#define LOB_BOUNCE_UP 0.55f
#define LOB_BOUNCE_ALONG 0.7f
#define LOB_BACK_SPEED 12.0f

static UNUSED s32 ModBoss_PlayerTouches(PlayState* play, Vec3f* pos, f32 radius) {
    ModBossBody body;

    ModBoss_PlayerBody(play, &body);
    return (Math_Vec3f_DistXZ(pos, &body.base) < body.radius + radius) && (pos->y > body.base.y - radius) &&
           (pos->y < body.base.y + body.height + radius);
}

static UNUSED void ModBoss_LobVelocity(Vec3f* velocity, Vec3f* from, Vec3f* to, s16 frames, f32 gravity) {
    f32 n = CLAMP_MIN(frames, 1);

    // After n frames of (v.y -= g; y += v.y): y0 + n v.y - g n (n + 1) / 2
    velocity->x = (to->x - from->x) / n;
    velocity->z = (to->z - from->z) / n;
    velocity->y = (to->y - from->y) / n + gravity * (n + 1.0f) * 0.5f;
}

static UNUSED void ModLobs_Clear(ModBossLobs* lobs) {
    s32 i;

    for (i = 0; i < MOD_LOBS_MAX; i++) {
        lobs->lob[i].timer = 0;
    }
}

static UNUSED s32 ModLobs_Throw(ModBossLobs* lobs, Vec3f* from, Vec3f* to, s16 frames, s32 damage, s32 bounces) {
    ModBossLob* lob;
    s32 i;

    for (i = 0; i < MOD_LOBS_MAX; i++) {
        if (lobs->lob[i].timer <= 0) {
            break;
        }
    }
    if (i == MOD_LOBS_MAX) {
        return -1;
    }
    lob = &lobs->lob[i];
    lob->pos = *from;
    ModBoss_LobVelocity(&lob->velocity, from, to, frames, lobs->gravity);
    // Long enough to land and bounce, and then it goes off in the air
    lob->timer = frames + 30 + bounces * 30;
    lob->bounces = bounces;
    lob->damage = damage;
    lob->back = false;
    lob->sitting = false;
    lob->hitFlags = 0;
    lob->knockback = 0;
    return i;
}

/**
 * A lob goes off at `pos`: Link within its blast is struck (his guard towards it takes it)
 */
static UNUSED void ModBossLobs_GoOff(ModBossLobs* lobs, PlayState* play, Actor* boss, ModBossLob* lob, Vec3f* pos) {
    ModBossHit hit;
    ModBossBody body;

    if (lobs->style & MODBOSS_LOBS_ROCK) {
        // A rock comes down with a crash, no blast
        ModFx_DustRing(play, pos, 10, lobs->blast * 0.25f, 8.0f);
        ModBoss_Quake(boss, play, 3, 8);
        SoundSource_PlaySfxAtFixedWorldPos(play, pos, 20, NA_SE_EV_ROCK_BROKEN);
    } else {
        ModFx_Explode(play, boss, pos, lobs->blast, 0, 2);
    }
    ModBoss_PlayerBody(play, &body);
    // Where it went off, for what strikes Link's side's targets (the lobs kit's ModBossLobs_StrikeOthers)
    lob->pos = *pos;
    lobs->wentOff |= 1 << (lob - lobs->lob);
    if (!lob->back && MODBOSS_TARGETS_LINK(lobs->targets) &&
        (Math_Vec3f_DistXYZ(&body.chest, pos) < lobs->blast + body.radius)) {
        hit.damage = lob->damage;
        hit.react = MOD_REACT_KNOCKDOWN;
        hit.flags = lob->hitFlags;
        hit.guardFx = MOD_GUARDFX_NONE;
        hit.knockback = (lob->knockback != 0) ? lob->knockback : 8.0f;
        hit.lift = 0.0f;
        hit.shove = 0.0f;
        ModStrike(play, boss, &hit, pos, Math_Vec3f_Yaw(pos, &body.chest));
    }
    lob->timer = 0;
}

static UNUSED s32 ModLobs_Update(ModBossLobs* lobs, PlayState* play, Actor* boss) {
    s32 onBoss = 0;
    Vec3f next;
    Vec3f hit;
    Vec3f normal;
    s32 i;

    lobs->frame++;
    lobs->wentOff = 0;
    for (i = 0; i < MOD_LOBS_MAX; i++) {
        ModBossLob* lob = &lobs->lob[i];

        if (lob->timer <= 0) {
            continue;
        }
        if (--lob->timer == 0) {
            // Its time's up, wherever it is (over the void, it goes off in the air)
            ModBossLobs_GoOff(lobs, play, boss, lob, &lob->pos);
            continue;
        }
        if (lob->sitting) {
            // On its fuse where it lies, hissing
            SoundSource_PlaySfxAtFixedWorldPos(play, &lob->pos, 2, NA_SE_IT_BOMB_IGNIT);
            continue;
        }
        if (!lob->back) {
            lob->velocity.y -= lobs->gravity;
        }
        Math_Vec3f_Sum(&lob->pos, &lob->velocity, &next);
        if (lob->back) {
            // Sent back: straight at the boss, and it goes off on it
            if (Math_Vec3f_DistXYZ(&next, &boss->focus.pos) < LOB_RADIUS + 40.0f) {
                ModBossLobs_GoOff(lobs, play, boss, lob, &next);
                onBoss++;
                continue;
            }
        } else if (MODBOSS_TARGETS_LINK(lobs->targets) && ModBoss_PlayerTouches(play, &next, LOB_RADIUS)) {
            s32 how = ModBoss_PlayerDeflects(play, &next, LOB_RADIUS, lobs->deflect);

            if (how != 0) {
                Vec3f at = boss->focus.pos;

                lob->back = true;
                lob->timer = 60;
                Math_Vec3f_Diff(&at, &next, &lob->velocity);
                Math_Vec3f_Scale(&lob->velocity, LOB_BACK_SPEED / CLAMP_MIN(Math3D_Vec3fMagnitude(&lob->velocity),
                                                                             1.0f));
                SoundSource_PlaySfxAtFixedWorldPos(play, &next, 20, NA_SE_IT_SHIELD_REFLECT_SW);
                continue;
            }
            ModBossLobs_GoOff(lobs, play, boss, lob, &next);
            continue;
        }
        // Into the water: it sinks with a splash (a rock on to the bottom)
        if (ModBoss_LineHitsWater(play, &lob->pos, &next, &hit)) {
            ModFx_Splash(play, &hit, 30.0f);
            if (!(lobs->style & MODBOSS_LOBS_ROCK)) {
                lob->timer = 0;
                continue;
            }
        }
        if (ModBoss_LineBlocked(play, &lob->pos, &next, &hit, &normal)) {
            if ((lob->bounces > 0) && (normal.y > 0.5f) && !lob->back) {
                // Off the ground and up again, slower
                lob->bounces--;
                lob->pos = hit;
                lob->pos.y += 2.0f;
                lob->velocity.y = -lob->velocity.y * LOB_BOUNCE_UP;
                lob->velocity.x *= LOB_BOUNCE_ALONG;
                lob->velocity.z *= LOB_BOUNCE_ALONG;
                SoundSource_PlaySfxAtFixedWorldPos(play, &hit, 20, NA_SE_EV_BOMB_BOUND);
                continue;
            }
            if ((lobs->fuse > 0) && (normal.y > 0.5f) && !lob->back) {
                // Down on the ground on its fuse
                lob->sitting = true;
                lob->pos = hit;
                lob->pos.y += LOB_RADIUS * 0.5f;
                lob->timer = lobs->fuse;
                SoundSource_PlaySfxAtFixedWorldPos(play, &hit, 20, NA_SE_EV_BOMB_BOUND);
                continue;
            }
            ModBossLobs_GoOff(lobs, play, boss, lob, &hit);
            continue;
        }
        lob->pos = next;
    }
    return onBoss;
}

static UNUSED void ModLobs_Draw(ModBossLobs* lobs, PlayState* play, u8* prim, u8* env) {
    s32 i;

    for (i = 0; i < MOD_LOBS_MAX; i++) {
        if (lobs->lob[i].timer > 0) {
            ModFx_DrawFlame(play, &lobs->lob[i].pos, 0.012f, prim, env, lobs->frame + i * 9);
        }
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// What only some lobs need

/**
 * The lob in `slot` goes off where it is on the next ModLobs_Update (call this before it, the same frame: an
 * airburst, a can shot out of the air), as one whose time ran out: in the air or on its fuse. Nothing if it's gone
 */
static UNUSED void ModBossLobs_Detonate(ModBossLobs* lobs, s32 slot) {
    if ((slot >= 0) && (slot < MOD_LOBS_MAX) && (lobs->lob[slot].timer > 0)) {
        lobs->lob[slot].timer = 1;
    }
}

/**
 * ModLobs_Throw, and a warning ring `radius` across on the ground at `to`, closing in on the frame it lands (the
 * kit's ModBossWarn, in `marks` by its slot). Its slot, or -1 (none free: no ring either)
 */
static UNUSED s32 ModBossLobs_ThrowMarked(ModBossLobs* lobs, ModBossLobMarks* marks, PlayState* play, Vec3f* from,
                                          Vec3f* to, s16 frames, s32 damage, s32 bounces, f32 radius) {
    s32 slot = ModLobs_Throw(lobs, from, to, frames, damage, bounces);

    if (slot >= 0) {
        ModWarn_Place(&marks->warn[slot], play, to, radius, frames);
    }
    return slot;
}

/**
 * Every frame from its update, after ModLobs_Update: each ring counts down, and goes with its lob (gone off, sunk)
 */
static UNUSED void ModBossLobs_UpdateMarks(ModBossLobs* lobs, ModBossLobMarks* marks) {
    s32 i;

    for (i = 0; i < MOD_LOBS_MAX; i++) {
        if (lobs->lob[i].timer <= 0) {
            MODWARN_CLEAR(&marks->warn[i]);
        }
        ModWarn_Update(&marks->warn[i]);
    }
}

/**
 * From its draw: the rings that are on
 */
static UNUSED void ModBossLobs_DrawMarks(ModBossLobMarks* marks, PlayState* play) {
    s32 i;

    for (i = 0; i < MOD_LOBS_MAX; i++) {
        ModWarn_Draw(&marks->warn[i], play);
    }
}

/**
 * From its draw, in place of ModLobs_Draw's balls of fire: `draw` for each lob in the air or on its fuse (a can, a
 * boulder: its own display list at lob->pos), with `arg` passed on
 */
static UNUSED void ModBossLobs_DrawEach(ModBossLobs* lobs, PlayState* play, ModBossLobDraw draw, void* arg) {
    s32 i;

    for (i = 0; i < MOD_LOBS_MAX; i++) {
        if (lobs->lob[i].timer > 0) {
            draw(play, &lobs->lob[i], i, arg);
        }
    }
}

/**
 * Every frame from its update, after ModLobs_Update, for lobs on Link's side (`targets` ENEMIES or THINGS): each
 * that went off strikes what's within its blast through `hb` (a ModBossHitbox of the boss's, inited with those
 * targets, `flags` MODBOSS_HITBOX_*), and, `flying` more than 0, each still in the air what it passes through, a
 * sphere `flying` across round it (a heavy rock's, MODBOSS_LOBS_ROCK); its spheres from `first` on (the boss's own
 * blows keep those before it), one a lob, MOD_HITBOX_MAX at most a frame; then the boss puts it up with
 * ModHitbox_Update as for any blow of its. The next sphere free
 */
static UNUSED s32 ModBossLobs_StrikeOthers(ModBossLobs* lobs, ModBossHitbox* hb, s32 first, s32 flags, f32 flying) {
    s32 n = first;
    s32 i;

    for (i = 0; (i < MOD_LOBS_MAX) && (n < MOD_HITBOX_MAX); i++) {
        ModBossLob* lob = &lobs->lob[i];
        f32 radius = (lobs->wentOff & (1 << i)) ? lobs->blast : ((lob->timer > 0) && !lob->sitting) ? flying : 0.0f;

        if (radius > 0.0f) {
            ModHitbox_Arm(hb, n++, &lob->pos, radius, lob->damage, MOD_ELEM_HURT, flags);
        }
    }
    return n;
}

#endif
