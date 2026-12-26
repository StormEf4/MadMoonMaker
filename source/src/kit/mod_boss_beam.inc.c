/*
 * File: mod_boss_beam.inc.c
 * Description: Mod - the boss kit's overlay kit for the beam (ModBossBeam, mod_boss.h)
 *
 * A great beam of energy, held on a line, blowing up whatever it ends on (the first boss's; the prologue's in
 * En_Story). Compiled into each overlay that fires one (its C file includes mod_boss.h, then this file: #include
 * "kit/mod_boss_beam.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"; no overlay loaded at the measured
 * tightest moment calls it), so it costs the code segment nothing, and two overlays that include it never define one
 * symbol. UNUSED: what an actor doesn't call costs it little (IDO keeps an 8-byte stub of a static function nothing
 * calls). Its state is the caller's own (ModBossBeam, in its struct); its blow on Link is the kit's own pieces'
 * (ModBoss_StrikeWith), and what it tests and draws with the code segment's (ModBoss_LineSolid, ModBoss_PlayerGuard,
 * ModFx_Explode, ModFx_DrawFlame, the streaks).
 *
 * A time stop wins: everything here is called from its actor's own update and draw, frozen with it.
 */

#ifndef MOD_BOSS_BEAM_INC_C
#define MOD_BOSS_BEAM_INC_C

#include "global.h"
#include "mod_boss.h"

#define BEAM_REACH 1500.0f
#define BEAM_GROW 80.0f      // How fast it reaches out, a frame
#define BEAM_BLOW_UP_EVERY 4 // Frames between explosions where it ends
// Link braced in it is pushed back this fast. Set every frame, and moved 1.5 times over like every actor's velocity:
// about 2.25 units a frame, at most about 180 over a beam held on him for 80 frames
#define BEAM_SHIELD_SHOVE 1.5f

// Fires it, for `frames`, `width` across
static UNUSED void ModBossBeam_Fire(ModBossBeam* beam, Vec3f* from, s16 yaw, s16 pitch, s16 frames, f32 width,
                                    s32 damage) {
    beam->from = beam->to = *from;
    beam->yaw = yaw;
    beam->pitch = pitch;
    beam->length = 0.0f;
    beam->width = width;
    beam->timer = frames;
    beam->sight = 0;
    beam->damage = damage;
}

// Where it comes from and goes this frame (the boss turning it)
static UNUSED void ModBossBeam_Aim(ModBossBeam* beam, Vec3f* from, s16 yaw, s16 pitch) {
    beam->from = *from;
    beam->yaw = yaw;
    beam->pitch = pitch;
}

static UNUSED void ModBossBeam_Stop(ModBossBeam* beam) {
    beam->timer = beam->sight = 0;
}

// Its sight, before it fires: a thin flickering line from `from` along where it will go, to whatever it would end on,
// with no harm in it, shown while this is called every frame (the boss's aim locked: the moment to step aside)
static UNUSED void ModBossBeam_Sight(ModBossBeam* beam, Vec3f* from, s16 yaw, s16 pitch) {
    ModBossBeam_Aim(beam, from, yaw, pitch);
    // (Counted down in its update: gone a frame after it's no longer called)
    beam->sight = 2;
}

// Every frame, from the boss's update: it reaches out, strikes Link anywhere along it (his guard towards it stops
// the damage: he's only pushed back, gently), and where it ends blows up (hurting him only within the beam's width of
// it, and not through his guard). Turn it after him slower than he runs, or he can't get out
static UNUSED void ModBossBeam_Update(ModBossBeam* beam, PlayState* play, Actor* boss) {
    Vec3f feet;
    Vec3f chest;
    f32 wide;
    Vec3f dir;
    Vec3f end;
    Vec3f hit;
    Vec3f closest;
    f32 along;
    s32 blocked;
    s32 sighting = (beam->timer <= 0);

    if (sighting) {
        // Only its sight: out as far as it reaches, to what it would end on
        if (beam->sight <= 0) {
            return;
        }
        beam->sight--;
        beam->length = BEAM_REACH;
    } else {
        beam->timer--;
    }
    beam->frame++;
    // (Where the kit's pieces find him: his chest, or a body's that takes his blows, its width counted)
    wide = ModBoss_PlayerMark(play, &feet, &chest);
    dir.x = Math_SinS(beam->yaw) * Math_CosS(beam->pitch);
    dir.y = -Math_SinS(beam->pitch);
    dir.z = Math_CosS(beam->yaw) * Math_CosS(beam->pitch);
    if (!sighting) {
        beam->length = CLAMP_MAX(beam->length + BEAM_GROW, BEAM_REACH);
    }
    end.x = beam->from.x + dir.x * beam->length;
    end.y = beam->from.y + dir.y * beam->length;
    end.z = beam->from.z + dir.z * beam->length;
    blocked = ModBoss_LineSolid(play, &beam->from, &end, &hit);
    if (blocked) {
        beam->to = hit;
        beam->length = Math_Vec3f_DistXYZ(&beam->from, &hit);
    } else {
        beam->to = end;
    }
    if (sighting) {
        return;
    }

    // Link anywhere along it
    along = (chest.x - beam->from.x) * dir.x + (chest.y - beam->from.y) * dir.y + (chest.z - beam->from.z) * dir.z;
    along = CLAMP(along, 0.0f, beam->length);
    closest.x = beam->from.x + dir.x * along;
    closest.y = beam->from.y + dir.y * along;
    closest.z = beam->from.z + dir.z * along;
    if (Math_Vec3f_DistXYZ(&closest, &chest) < beam->width * 0.5f + 20.0f + wide) {
        s16 away = (Math_Vec3f_DistXZ(&closest, &chest) > 5.0f) ? Math_Vec3f_Yaw(&closest, &chest) : beam->yaw;

        // Braced, he's only pushed, gently: a beam held on him for seconds would carry him off (into a ring of fire)
        ModBoss_StrikeWith(play, boss, &beam->from, away, beam->damage, MOD_REACT_KNOCKDOWN, 0, 14.0f,
                           BEAM_SHIELD_SHOVE);
    }

    // Whatever it ends on goes up. Its blast only hurts Link within the beam's own width of it (out of the beam is
    // out of the blast too), and not through his shield up towards the beam
    if (blocked && ((beam->frame % BEAM_BLOW_UP_EVERY) == 0)) {
        s32 damage = beam->damage;

        if ((Math_Vec3f_DistXYZ(&chest, &beam->to) > beam->width + wide) ||
            (ModBoss_PlayerGuard(play, &beam->from) != MODBOSS_GUARD_NONE)) {
            damage = 0;
        }
        ModFx_Explode(play, boss, &beam->to, beam->width * 1.6f, damage,
                      ((beam->frame % (BEAM_BLOW_UP_EVERY * 3)) == 0) ? 3 : 0);
    }
    // (it loops until it's stopped: asked for every frame it's wanted, as the game's own beams do)
    Actor_PlaySfx(boss, NA_SE_EN_FOLLOWERS_BEAM - SFX_FLAG);
}

// A white-hot core in an aura of `r` `g` `b`
static UNUSED void ModBossBeam_Draw(ModBossBeam* beam, PlayState* play, u8 r, u8 g, u8 b) {
    f32 flicker;
    u8 prim[3];
    u8 env[3];
    Vec3f base;

    if (beam->timer <= 0) {
        if (beam->sight > 0) {
            // Its sight: one thin line, flickering
            ModBoss_StreakSetup(play);
            ModBoss_DrawStreak(play, &beam->from, &beam->to, 4.0f, (r + 255) / 2, (g + 255) / 2, (b + 255) / 2,
                               (u8)(125.0f + 35.0f * Math_SinS(beam->frame * 0x3800)));
        }
        return;
    }
    flicker = 1.0f + 0.12f * Math_SinS(beam->frame * 0x3800);
    ModBoss_StreakSetup(play);
    ModBoss_DrawStreak(play, &beam->from, &beam->to, beam->width * 2.0f * flicker, r, g, b, 100);
    ModBoss_DrawStreak(play, &beam->from, &beam->to, beam->width * 1.1f * flicker, (r + 255) / 2, (g + 255) / 2,
                       (b + 255) / 2, 170);
    ModBoss_DrawStreak(play, &beam->from, &beam->to, beam->width * 0.45f, 255, 255, 255, 235);
    // Flaring where it comes out and where it ends
    prim[0] = prim[1] = prim[2] = 255;
    env[0] = r;
    env[1] = g;
    env[2] = b;
    base = beam->from;
    base.y -= beam->width * 0.5f;
    ModFx_DrawFlame(play, &base, beam->width * 0.0007f * flicker, prim, env, beam->frame);
    base = beam->to;
    base.y -= beam->width * 0.5f;
    ModFx_DrawFlame(play, &base, beam->width * 0.0009f * flicker, prim, env, beam->frame + 7);
}

#endif
