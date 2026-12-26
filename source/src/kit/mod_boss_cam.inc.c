/*
 * File: mod_boss_cam.inc.c
 * Description: Mod - the boss kit's overlay kit for the boss camera's timed moves, its zoom and its keep-out (ModBossCam_Move,
 * _Blend, _MoveDone, _Zoom, _KeepOut, _Clear: mod_boss_cam.h)
 *
 * Compiled into each actor that uses them (its C file includes mod_boss.h, then this file:
 * #include "kit/mod_boss_cam.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so they cost the code segment
 * nothing (memory E6: they were its before), and two overlays that include them never define one symbol. UNUSED: what
 * an actor doesn't call costs it little. They only set the camera's own ModBossCam; its update, which eases it along,
 * and the rigs stay the code segment's (z_mod_boss_cam.c).
 *
 * A time stop wins: each is called from the actor's own update, frozen with it.
 */

#ifndef MOD_BOSS_CAM_INC_C
#define MOD_BOSS_CAM_INC_C

#include "global.h"
#include "mod_boss.h"

#define CAM_FOV MODBOSSCAM_FOV

static UNUSED void ModBossCam_Blend(ModBossCam* cam, s16 frames, u8 ease) {
    cam->eyeFrom = cam->eye;
    cam->atFrom = cam->at;
    cam->blendTimer = 0;
    cam->blendFrames = frames;
    cam->blendEase = ease;
}

static UNUSED void ModBossCam_Move(ModBossCam* cam, Vec3f* eye, Vec3f* at, s16 frames) {
    ModBossCam_Blend(cam, (frames > 0) ? frames : 0, MODBOSSCAM_EASE_INOUT);
    ModBossCam_Set(cam, eye, at, 1.0f);
}

static UNUSED s32 ModBossCam_MoveDone(ModBossCam* cam) {
    return cam->blendFrames == 0;
}

static UNUSED void ModBossCam_Zoom(ModBossCam* cam, f32 fov, f32 speed) {
    cam->lens = true;
    if (cam->fov <= 0.0f) {
        cam->fov = CAM_FOV;
    }
    cam->fovTarget = (fov > 0.0f) ? fov : CAM_FOV;
    cam->fovSpeed = speed;
    if (speed >= 1.0f) {
        cam->fov = cam->fovTarget;
    }
}

// The keep-out and the side test only in an actor that asks for them (#define MODBOSSCAM_KEEP_OUT before the include):
// even unused, IDO keeps a stub of each static function, and the tightest budgets that include this kit (the first
// boss's, the Prelude's flashback) can't take them
#ifdef MODBOSSCAM_KEEP_OUT

// ModBossCam_KeepOut's tries round what it looks at: a sixteenth of a turn each, alternately either way
#define CAM_KEEP_OUT_TURN 0x800
#define CAM_KEEP_OUT_TRIES 8
#define CAM_KEEP_OUT_SAMPLES 12

/**
 * Whether the line from `eye` to `at` runs through the upright core `radius` round `base` (up to `height` over it), short
 * of its last `skip` at `at`'s end (what it looks at may be on that body)
 */
static UNUSED s32 ModBossCam_LineThrough(Vec3f* eye, Vec3f* at, Vec3f* base, f32 radius, f32 height, f32 skip) {
    f32 len = Math_Vec3f_DistXYZ(eye, at);
    f32 end;
    f32 u;
    Vec3f p;
    s32 i;

    if (len < 1.0f) {
        return false;
    }
    end = 1.0f - skip / len;
    for (i = 0; i <= CAM_KEEP_OUT_SAMPLES; i++) {
        u = end * i / CAM_KEEP_OUT_SAMPLES;
        if (u <= 0.0f) {
            continue;
        }
        p.x = eye->x + (at->x - eye->x) * u;
        p.y = eye->y + (at->y - eye->y) * u;
        p.z = eye->z + (at->z - eye->z) * u;
        if ((p.y > base->y) && (p.y < base->y + height) && (Math_Vec3f_DistXZ(&p, base) < radius)) {
            return true;
        }
    }
    return false;
}

/**
 * The camera kept out of a body far bigger than Link (a colossus, a boss the size of a hill), whatever placed its shot:
 * its eye's target pushed out of the upright cylinder `radius` round `base`, up to `height` over it, and, with `sight`
 * over 0, turned round what it looks at (a sixteenth of a turn at a time, either way, up to a quarter) until the line
 * between them no longer runs through the body's core (`sight` round `base`): it never shows the inside of a model, or
 * a back filling the frame. What it looks at may be on that body itself (its face): the line's last `sight` and a half
 * there isn't asked. After the Set or the rig, every frame, once for each body; a cut (speed 1) moves the eye with it
 */
static UNUSED void ModBossCam_KeepOut(ModBossCam* cam, Vec3f* base, f32 radius, f32 height, f32 sight) {
    Vec3f eye = cam->eyeTarget;
    Vec3f* at = &cam->atTarget;
    Vec3f turned;
    f32 dx = eye.x - base->x;
    f32 dz = eye.z - base->z;
    f32 dist = sqrtf(SQ(dx) + SQ(dz));
    s16 turn;
    s32 i;

    // Out of it
    if ((dist < radius) && (eye.y > base->y - 60.0f) && (eye.y < base->y + height)) {
        if (dist < 1.0f) {
            // Right in its middle: out the way it looks from
            dx = base->x - at->x;
            dz = base->z - at->z;
            dist = CLAMP_MIN(sqrtf(SQ(dx) + SQ(dz)), 1.0f);
        }
        eye.x = base->x + dx / dist * radius;
        eye.z = base->z + dz / dist * radius;
    }
    // A clear line to what it looks at
    if ((sight > 0.0f) && ModBossCam_LineThrough(&eye, at, base, sight, height, 1.5f * sight)) {
        dx = eye.x - at->x;
        dz = eye.z - at->z;
        for (i = 1; i <= CAM_KEEP_OUT_TRIES; i++) {
            turn = ((i + 1) / 2) * CAM_KEEP_OUT_TURN * ((i & 1) ? 1 : -1);
            turned.x = at->x + dx * Math_CosS(turn) + dz * Math_SinS(turn);
            turned.y = eye.y;
            turned.z = at->z - dx * Math_SinS(turn) + dz * Math_CosS(turn);
            if ((Math_Vec3f_DistXZ(&turned, base) >= radius) &&
                !ModBossCam_LineThrough(&turned, at, base, sight, height, 1.5f * sight)) {
                eye = turned;
                break;
            }
        }
    }
    cam->eyeTarget = eye;
    if ((cam->speed >= 1.0f) && (cam->blendFrames == 0)) {
        cam->eye = eye;
    }
}

/**
 * Whether nothing solid of the scene's stands between `at` and `eye` (a wall, a hill): for a shot choosing its side once
 * as it begins (the camera's own keep-in-sight would pull a blocked eye in right up to the wall, filling the frame)
 */
static UNUSED s32 ModBossCam_Clear(PlayState* play, Vec3f* at, Vec3f* eye) {
    CollisionPoly* poly;
    s32 bgId;
    Vec3f hit;

    return !BgCheck_CameraLineTest1(&play->colCtx, at, eye, &hit, &poly, true, true, true, true, &bgId);
}

// The camera for play in a fight between giants only in an actor that asks for it too (#define MODBOSSCAM_FIGHT as
// well): the Moon's
#ifdef MODBOSSCAM_FIGHT

// ModBossCam_FightShot's eye eased round its hero, at most this much of a turn a frame; off the line from the foe through
// the hero by CAM_FIGHT_SIDE (the hero to one side of the frame, the foe beside it), and swung out by CAM_FIGHT_NEAR more
// as the foe comes in over it (side on to the two: a foe standing over the hero, or fallen at its feet, seen whole)
#define CAM_FIGHT_TURN 0x300
#define CAM_FIGHT_SIDE 0x1600
#define CAM_FIGHT_NEAR 0x2000
// Its eye out from behind the foe's limbs (ModBossCamLimbs): a turn round the hero tried CAM_FIGHT_LIMB_TURN apart, up to
// CAM_FIGHT_LIMB_TRIES of them each way, turned to at most CAM_FIGHT_LIMB_ESCAPE a frame (cut to, past
// CAM_FIGHT_LIMB_CUT); the line of sight to each of the two counted short of it by CAM_FIGHT_LIMB_END (a fist on the hero
// hides nothing), a limb near the eye counted up to three times as thick (it fills more of the frame)
#define CAM_FIGHT_LIMB_TURN 0x800
#define CAM_FIGHT_LIMB_TRIES 8
#define CAM_FIGHT_LIMB_ESCAPE 0x700
#define CAM_FIGHT_LIMB_CUT 0x3000
#define CAM_FIGHT_LIMB_END 0.85f
#define CAM_DOT(u, v) ((u).x * (v).x + (u).y * (v).y + (u).z * (v).z)

/**
 * A giant foe's limbs, for ModBossCam_FightShot to see past: its joints where they'll be drawn this frame (the caller's,
 * ModSkel_PointsNow's), its bones each a pair of their numbers, and their thickness (world units)
 */
typedef struct {
    Vec3f* joints;
    u8* bones;
    s32 count;
    f32 radius;
} ModBossCamLimbs;

/**
 * The least distance (squared) between the segments `p1`-`q1` and `p2`-`q2`, and how far along the first it is (0 to 1)
 */
static UNUSED f32 ModBossCam_SegDistSq(Vec3f* p1, Vec3f* q1, Vec3f* p2, Vec3f* q2, f32* along) {
    Vec3f d1;
    Vec3f d2;
    Vec3f r;
    Vec3f gap;
    f32 a;
    f32 b;
    f32 c;
    f32 e;
    f32 f;
    f32 s = 0.0f;
    f32 t = 0.0f;
    f32 denom;

    Math_Vec3f_Diff(q1, p1, &d1);
    Math_Vec3f_Diff(q2, p2, &d2);
    Math_Vec3f_Diff(p1, p2, &r);
    a = Math3D_Vec3fMagnitudeSq(&d1);
    e = Math3D_Vec3fMagnitudeSq(&d2);
    c = CAM_DOT(d1, r);
    f = CAM_DOT(d2, r);
    if (a > 1.0f) {
        if (e <= 1.0f) {
            s = CLAMP(-c / a, 0.0f, 1.0f);
        } else {
            b = CAM_DOT(d1, d2);
            denom = a * e - b * b;
            if (denom > 1.0f) {
                s = CLAMP((b * f - c * e) / denom, 0.0f, 1.0f);
            }
            t = (b * s + f) / e;
            if (t < 0.0f) {
                t = 0.0f;
                s = CLAMP(-c / a, 0.0f, 1.0f);
            } else if (t > 1.0f) {
                t = 1.0f;
                s = CLAMP((b - c) / a, 0.0f, 1.0f);
            }
        }
    } else if (e > 1.0f) {
        t = CLAMP(f / e, 0.0f, 1.0f);
    }
    gap.x = r.x + d1.x * s - d2.x * t;
    gap.y = r.y + d1.y * s - d2.y * t;
    gap.z = r.z + d1.z * s - d2.z * t;
    *along = s;
    return Math3D_Vec3fMagnitudeSq(&gap);
}

/**
 * How badly the foe's limbs hide what the fight's camera shows from `eye`: 2 for the hero (`chest`), 1 for the foe's
 * `focus` (its face), both added; 0: both seen
 */
static UNUSED s32 ModBossCam_LimbsHide(ModBossCamLimbs* limbs, Vec3f* eye, Vec3f* chest, Vec3f* focus) {
    Vec3f* to[2];
    Vec3f end;
    s32 hidden = 0;
    s32 i;
    s32 k;
    f32 along;
    f32 thick;
    f32 dsq;

    to[0] = chest;
    to[1] = focus;
    for (k = 0; k < 2; k++) {
        end.x = eye->x + (to[k]->x - eye->x) * CAM_FIGHT_LIMB_END;
        end.y = eye->y + (to[k]->y - eye->y) * CAM_FIGHT_LIMB_END;
        end.z = eye->z + (to[k]->z - eye->z) * CAM_FIGHT_LIMB_END;
        for (i = 0; i < limbs->count; i++) {
            dsq = ModBossCam_SegDistSq(eye, &end, &limbs->joints[limbs->bones[2 * i]],
                                       &limbs->joints[limbs->bones[2 * i + 1]], &along);
            thick = limbs->radius * (3.0f - 2.0f * along);
            if (dsq < SQ(thick)) {
                hidden += (k == 0) ? 2 : 1;
                break;
            }
        }
    }
    return hidden;
}

// The fight's eye at `yaw` round `pos`, `back` out and `up` over it
static UNUSED void ModBossCam_FightEye(Vec3f* eye, Vec3f* pos, s16 yaw, f32 back, f32 up) {
    eye->x = pos->x + Math_SinS(yaw) * back;
    eye->y = pos->y + up;
    eye->z = pos->z + Math_CosS(yaw) * back;
}

/**
 * The camera for play in a fight between giants, every frame of it, before its Update (a ModBossCam begun with its
 * noHold MODBOSSCAM_PLAY, and ended before any cutscene): from behind `hero` (Link's own body as big as the boss, the
 * colossus he is, `heroHeight` tall), off to one side and up over its head, looking past it at `focus` (the foe's face,
 * or where it's coming down), the foe's body `foeRadius` round `foe` (its bulk's middle, on its ground) and `foeHeight`
 * tall: both in frame, further back and more side on as the foe comes in over the hero. Its side is the one with
 * nothing of the scene's between its eye and what it looks at (the town's wall behind it pulled the eye in over the
 * fires), the nearer where both are. `yaw` is the caller's own (its eye's turn round the hero, kept from frame to
 * frame): eased to its place (a foe stepping over the hero never whips it round), held while the foe's over it or
 * `hold` (the foe up in the sky, `foe` and `focus` where it's coming down), and never turned by the keep-out, which
 * pushes only the eye out of the foe's body (an eye turned by it was held behind the foe's back). Its first frame eases
 * from where the camera was, or cuts where that was on the foe's side. The stick's way is the way it looks (the game
 * reads the active camera's): up walks at the foe, left and right circle it. `limbs` (NULL: none) are the foe's limbs,
 * this frame's: never between its eye and the hero, nor its face if it can help it (the Moon's arm over the colossus
 * filled half the frame with the colossus unseen). Its turn eases to its place only while the way there and the place
 * are clear of them; an eye they hide turns (held or not) to its place, or the turn nearest straight behind the hero
 * (from the foe) that shows the hero, the face too where it can (cut to, far round), or, with none, the least hidden,
 * lifted and pulled back over them
 */
static UNUSED void ModBossCam_FightShot(ModBossCam* cam, PlayState* play, s16* yaw, s32 hold, Actor* hero,
                                        f32 heroHeight, Vec3f* foe, Vec3f* focus, f32 foeRadius, f32 foeHeight,
                                        ModBossCamLimbs* limbs) {
    Vec3f* pos = &hero->world.pos;
    f32 dist = Math_Vec3f_DistXZ(pos, foe);
    f32 near = CLAMP(1.0f - dist / (2.0f * foeRadius), 0.0f, 1.0f);
    f32 back = CLAMP_MAX(heroHeight * (1.3f + 0.7f * near) + dist * 0.12f, heroHeight * 2.4f);
    f32 up = heroHeight * 1.05f + dist * 0.08f;
    s16 away = Math_Vec3f_Yaw(foe, pos);
    s16 off = CAM_FIGHT_SIDE + (s16)(near * CAM_FIGHT_NEAR);
    s16 now = (cam->frame == 0) ? Math_Vec3f_Yaw(pos, &cam->eye) : *yaw;
    s16 want = away + off;
    s16 turn;
    s16 best;
    s32 clear[2];
    s32 hidden;
    s32 least;
    f32 speed = 0.35f;
    Vec3f eye;
    Vec3f at;
    Vec3f chest;
    s32 i;

    at.x = pos->x + (focus->x - pos->x) * 0.55f;
    at.y = pos->y + heroHeight * 0.7f + (focus->y - pos->y - heroHeight * 0.7f) * 0.55f;
    at.z = pos->z + (focus->z - pos->z) * 0.55f;
    chest = *pos;
    chest.y += heroHeight * 0.6f;
    for (i = 0; i < 2; i++) {
        ModBossCam_FightEye(&eye, pos, away + (i ? -off : off), back, up);
        clear[i] = ModBossCam_Clear(play, &at, &eye);
    }
    if ((clear[1] && !clear[0]) ||
        ((clear[1] == clear[0]) && (ABS((s16)(away - off - now)) < ABS((s16)(away + off - now))))) {
        want = away - off;
    }
    if (cam->frame == 0) {
        *yaw = now;
        if (ABS((s16)(want - now)) > 0x4000) {
            *yaw = want;
            speed = 1.0f;
        }
    } else if (!hold && (dist > 0.5f * foeRadius)) {
        // Eased to its place only while that and the way there are clear of the limbs (no turn into an arm and back)
        if (limbs != NULL) {
            ModBossCam_FightEye(&eye, pos, want, back, up);
            hidden = ModBossCam_LimbsHide(limbs, &eye, &chest, focus);
            ModBossCam_FightEye(&eye, pos, *yaw + (s16)((s16)(want - *yaw) / 2), back, up);
            hidden += ModBossCam_LimbsHide(limbs, &eye, &chest, focus);
        } else {
            hidden = 0;
        }
        if (hidden == 0) {
            Math_ApproachS(yaw, want, 4, CAM_FIGHT_TURN);
        }
    }
    ModBossCam_FightEye(&eye, pos, *yaw, back, up);
    if ((limbs != NULL) && ((least = ModBossCam_LimbsHide(limbs, &eye, &chest, focus)) != 0)) {
        // Hidden: a turn on the hero's side, away from the foe, that shows more, the hero first: its place first, then
        // straight behind the hero and out either way from there (never round the foe's side, its body between: a
        // turn held from before was on it once the foe came down somewhere else)
        best = *yaw;
        for (i = 0; (i <= 2 * CAM_FIGHT_LIMB_TRIES + 1) && (least != 0); i++) {
            turn = (i == 0) ? want : away + (s16)((i / 2) * CAM_FIGHT_LIMB_TURN * ((i & 1) ? 1 : -1));
            ModBossCam_FightEye(&eye, pos, turn, back, up);
            hidden = ModBossCam_LimbsHide(limbs, &eye, &chest, focus);
            if (hidden < least) {
                least = hidden;
                best = turn;
            }
        }
        if ((cam->frame == 0) || (ABS((s16)(best - *yaw)) > CAM_FIGHT_LIMB_CUT)) {
            // Far round: a cut there, never a long swing through the limbs
            *yaw = best;
            speed = 1.0f;
        } else {
            Math_ApproachS(yaw, best, 2, CAM_FIGHT_LIMB_ESCAPE);
            speed = 0.5f;
        }
        if (least >= 2) {
            // Nowhere round shows the hero: up over the limbs and further back, looking down past them
            up += heroHeight * 0.9f;
            back *= 1.3f;
        }
        ModBossCam_FightEye(&eye, pos, *yaw, back, up);
    }
    ModBossCam_Set(cam, &eye, &at, speed);
    ModBossCam_KeepOut(cam, foe, foeRadius, foeHeight, 0.0f);
}

#undef CAM_FIGHT_TURN
#undef CAM_FIGHT_SIDE
#undef CAM_FIGHT_NEAR
#undef CAM_FIGHT_LIMB_TURN
#undef CAM_FIGHT_LIMB_TRIES
#undef CAM_FIGHT_LIMB_ESCAPE
#undef CAM_FIGHT_LIMB_CUT
#undef CAM_FIGHT_LIMB_END
#undef CAM_DOT

#endif

// The camera for play for Link on foot against a boss far taller than him only in an actor that asks for it too
// (#define MODBOSSCAM_TALL as well as MODBOSSCAM_KEEP_OUT): the Hollow's Eye's
#ifdef MODBOSSCAM_TALL

// ModBossCam_TallShot's eye: off the line from the foe through Link by CAM_TALL_SIDE (Link to one side of the frame,
// the foe's base beside him), eased round at most CAM_TALL_TURN a frame; back from him at the nearest of its distances
// that has his chest (CAM_TALL_CHEST over his feet) and the foe's focus both inside the view's middle CAM_TALL_SAFE of
// its height (clear of the hearts and the C buttons over it and a boss's health bar under it), up CAM_TALL_UP over his
// feet and CAM_TALL_RISE of its way back (low, looking up at the foe over him: the span between them least, and the
// foe towering); where the room has no clear space that far back, the view's widened to fit them, up to
// CAM_TALL_FOV_MAX degrees. It looks CAM_TALL_LOOK of the way from his chest up to the focus
#define CAM_TALL_SIDE 0x1400
#define CAM_TALL_TURN 0x300
#define CAM_TALL_CHEST 40.0f
#define CAM_TALL_UP 32.0f
#define CAM_TALL_RISE 0.05f
#define CAM_TALL_SAFE 0.5f
#define CAM_TALL_FOV_MAX 80.0f
#define CAM_TALL_LOOK 0.5f
#define CAM_TALL_ROOM 1.6f
// The tall shot's eye at `yaw` round `pos`, `back` out and `up` over it
static UNUSED void ModBossCam_TallEye(Vec3f* eye, Vec3f* pos, s16 yaw, f32 back, f32 up) {
    eye->x = pos->x + Math_SinS(yaw) * back;
    eye->y = pos->y + up;
    eye->z = pos->z + Math_CosS(yaw) * back;
}

/**
 * How much of the view's height (a binary angle) Link's chest and `focus` take, from an eye `back` behind him and `up`
 * over his feet (`beyond`: how much further the focus is, along the ground)
 */
static UNUSED s16 ModBossCam_TallSpan(Vec3f* pos, Vec3f* focus, f32 back, f32 up, f32 beyond) {
    return (s16)(Math_Atan2S(focus->y - pos->y - up, back + beyond) - Math_Atan2S(CAM_TALL_CHEST - up, back));
}

/**
 * The camera for play for Link on foot against a boss far taller than him, every frame of it, before its Update (a
 * ModBossCam begun with its noHold MODBOSSCAM_PLAY, and ended before any cutscene): from behind Link, away from `foe`
 * (its body's middle on its ground, `foeRadius` round and `foeHeight` tall), off to its clearer side and up, as far back
 * as it takes to have both him and the foe's `focus` (its eye, its skull, however high it hangs) in frame, looking up
 * past him at it: the nearest distance back that frames both and that nothing of the scene's stands in (from his chest),
 * or the farthest clear one with the view widened to fit. `yaw` is the caller's own (its turn round Link, kept from
 * frame to frame): eased to its place, held while Link's under the foe's middle; its first frame eases from where the
 * camera was, or cuts where that was on the foe's side. The eye's kept out of the foe's body. The stick's way is the
 * way it looks (up walks at the foe, left and right circle it)
 */
static UNUSED void ModBossCam_TallShot(ModBossCam* cam, PlayState* play, s16* yaw, Vec3f* foe, Vec3f* focus,
                                       f32 foeRadius, f32 foeHeight) {
    static const f32 sCamTallBacks[] = { 200.0f, 270.0f, 350.0f, 440.0f, 540.0f, 650.0f };
    Vec3f* pos = &GET_PLAYER(play)->actor.world.pos;
    f32 beyond = Math_Vec3f_DistXZ(pos, focus);
    f32 dist = Math_Vec3f_DistXZ(pos, foe);
    s16 away = (dist > 1.0f) ? Math_Vec3f_Yaw(foe, pos) : *yaw;
    s16 now = (cam->frame == 0) ? Math_Vec3f_Yaw(pos, &cam->eye) : *yaw;
    s16 room = 2 * Math_Atan2S(CAM_TALL_SAFE * Math_SinS(DEG_TO_BINANG(MODBOSSCAM_FOV / 2)),
                               Math_CosS(DEG_TO_BINANG(MODBOSSCAM_FOV / 2)));
    s16 want;
    s16 low;
    s16 high;
    s16 pitch;
    s16 half;
    f32 speed = 0.25f;
    f32 up;
    f32 fov;
    f32 reach;
    Vec3f chest;
    Vec3f eye;
    Vec3f at;
    s32 need;
    s32 i;
    s32 side;

    chest = *pos;
    chest.y += CAM_TALL_CHEST;
    // How far back frames both, straight on
    for (need = 0; need < ARRAY_COUNT(sCamTallBacks) - 1; need++) {
        if (ModBossCam_TallSpan(pos, focus, sCamTallBacks[need], CAM_TALL_UP + sCamTallBacks[need] * CAM_TALL_RISE,
                                beyond) <= room) {
            break;
        }
    }
    // Its side: the one nearer where it is, unless only the other has open space behind it (clear from his chest out
    // to CAM_TALL_ROOM times as far back: a wall or a pillar close by on one side, the other's open), then, nearer in,
    // the first back from there that's clear on either side
    side = (ABS((s16)(away - CAM_TALL_SIDE - now)) < ABS((s16)(away + CAM_TALL_SIDE - now))) ? -1 : 1;
    up = CAM_TALL_UP + sCamTallBacks[need] * CAM_TALL_RISE;
    ModBossCam_TallEye(&eye, pos, away + side * CAM_TALL_SIDE, sCamTallBacks[need] * CAM_TALL_ROOM, up);
    if (!ModBossCam_Clear(play, &chest, &eye)) {
        ModBossCam_TallEye(&eye, pos, away - side * CAM_TALL_SIDE, sCamTallBacks[need] * CAM_TALL_ROOM, up);
        if (ModBossCam_Clear(play, &chest, &eye)) {
            side = -side;
        }
    }
    for (i = need; i >= 0; i--) {
        up = CAM_TALL_UP + sCamTallBacks[i] * CAM_TALL_RISE;
        ModBossCam_TallEye(&eye, pos, away + side * CAM_TALL_SIDE, sCamTallBacks[i], up);
        if (ModBossCam_Clear(play, &chest, &eye)) {
            break;
        }
        ModBossCam_TallEye(&eye, pos, away - side * CAM_TALL_SIDE, sCamTallBacks[i], up);
        if (ModBossCam_Clear(play, &chest, &eye)) {
            side = -side;
            break;
        }
    }
    i = CLAMP_MIN(i, 0);
    want = away + side * CAM_TALL_SIDE;
    if (cam->frame == 0) {
        *yaw = now;
        if (ABS((s16)(want - now)) > 0x4000) {
            *yaw = want;
            speed = 1.0f;
        }
    } else if (dist > 0.3f * foeRadius) {
        Math_ApproachS(yaw, want, 4, CAM_TALL_TURN);
    }
    ModBossCam_TallEye(&eye, pos, *yaw, sCamTallBacks[i], CAM_TALL_UP + sCamTallBacks[i] * CAM_TALL_RISE);
    // Its tilt: from his chest up to the focus, as seen from there, and the view wide enough for both
    low = Math_Atan2S(chest.y - eye.y, CLAMP_MIN(Math_Vec3f_DistXZ(&eye, &chest), 1.0f));
    high = Math_Atan2S(focus->y - eye.y, CLAMP_MIN(Math_Vec3f_DistXZ(&eye, focus), 1.0f));
    pitch = low + (s16)((s16)(high - low) * CAM_TALL_LOOK);
    at.x = pos->x + (focus->x - pos->x) * 0.5f;
    at.z = pos->z + (focus->z - pos->z) * 0.5f;
    reach = CLAMP_MIN(Math_Vec3f_DistXZ(&eye, &at), 1.0f);
    at.y = eye.y + reach * Math_SinS(pitch) / CLAMP_MIN(Math_CosS(pitch), 0.2f);
    half = (s16)(high - low) / 2;
    fov = CLAMP(2.0f * BINANG_TO_DEG(Math_Atan2S(Math_SinS(half), CAM_TALL_SAFE * Math_CosS(half))), MODBOSSCAM_FOV,
                CAM_TALL_FOV_MAX);
    if (cam->fov <= 0.0f) {
        cam->fov = MODBOSSCAM_FOV;
    }
    Math_ApproachF(&cam->fov, fov, (speed >= 1.0f) ? 1.0f : 0.15f, 1.5f);
    ModBossCam_Set(cam, &eye, &at, speed);
    ModBossCam_KeepOut(cam, foe, foeRadius, foeHeight, 0.0f);
}

#undef CAM_TALL_SIDE
#undef CAM_TALL_TURN
#undef CAM_TALL_CHEST
#undef CAM_TALL_UP
#undef CAM_TALL_RISE
#undef CAM_TALL_SAFE
#undef CAM_TALL_FOV_MAX
#undef CAM_TALL_LOOK
#undef CAM_TALL_ROOM

#endif

#undef CAM_KEEP_OUT_TURN
#undef CAM_KEEP_OUT_TRIES
#undef CAM_KEEP_OUT_SAMPLES

#endif

#undef CAM_FOV

#endif
