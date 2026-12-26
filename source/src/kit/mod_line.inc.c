/*
 * File: mod_line.inc.c
 * Description: Mod - the overlay kit for what a line goes into (ModActor_LineHits; story-misc-hook-body-query)
 *
 * The first actor with a body (a collider up this frame, as a body, OC, or as something to hit, AC: cylinders, spheres,
 * joint spheres and triangles, never the quads, which are weapons) the line from `from` to `to` goes into, having
 * started outside it, or NULL; `hitPos` is where. An actor stops it when it's updating and drawn, has none of
 * `passTraits` (0: any; the actor traits table's, ModActor_Has), and `accept` takes it (NULL: any); an element of
 * ELEM_MATERIAL_UNK4 (eye switches, invisible rupees, targets) never does. The line is stepped every LINE_STEP (at most
 * MODLINE_STEPS_MAX steps), so the first thing it went into wins.
 *
 * An overlay kit (CLAUDE.md, "Code and memory"): its functions are static, compiled into the overlay of
 * each actor that includes it (#include "kit/mod_line.inc.c", after global.h and mod_actor.h), so it costs the code
 * segment nothing and two overlays that include it never define one symbol. UNUSED: an actor that doesn't call it gets
 * no warning for it. The hookshot's path is the first (ovl_Arms_Hook, through the patch: what its tip went into without
 * hitting, its holds the ability registry's ModAbility_HookHolds); a shot is another (the first person, enemy or boss
 * its bullet goes into).
 *
 * Only reading: the colliders and the actors, nothing written, so it's safe from a frozen actor's update.
 */

#include "global.h"
#include "mod_actor.h"

// How finely the line is checked against bodies: every LINE_STEP, in at most MODLINE_STEPS_MAX steps (an actor whose
// line is long defines its own before it includes this: the revolver's, so a body as thin as a person's is never
// stepped over)
#define LINE_STEP 5.0f
#ifndef MODLINE_STEPS_MAX
#define MODLINE_STEPS_MAX 24
#endif

// The actor stops the line: it's updating and drawn, has none of `passTraits`, and `accept` (if any) takes it
static s32 ModActor_LineStops(PlayState* play, Actor* actor, u32 passTraits,
                              s32 (*accept)(PlayState* play, Actor* actor)) {
    return (actor != NULL) && (actor->update != NULL) && (actor->draw != NULL) &&
           ((passTraits == 0) || !ModActor_Has(actor, passTraits)) && ((accept == NULL) || accept(play, actor));
}

/**
 * The element is up, as a body (OC) or as something to hit (AC), and isn't one nothing's line stops at
 * (ELEM_MATERIAL_UNK4: eye switches, invisible rupees, targets: the hookshot has always gone
 * through them)
 */
static s32 ModActor_ElementLive(ColliderElement* elem, s32 asAC) {
    if (elem->elemMaterial == ELEM_MATERIAL_UNK4) {
        return false;
    }
    return asAC ? (elem->acElemFlags & ACELEM_ON) : (elem->ocElemFlags & OCELEM_ON);
}

static s32 ModActor_InCylinder(Cylinder16* cyl, Vec3f* p) {
    f32 dx = p->x - cyl->pos.x;
    f32 dz = p->z - cyl->pos.z;
    f32 bottom = cyl->pos.y + cyl->yShift;

    return (cyl->radius > 0) && (SQ(dx) + SQ(dz) <= SQ((f32)cyl->radius)) && (p->y >= bottom) &&
           (p->y <= bottom + cyl->height);
}

static s32 ModActor_InSphere(Sphere16* sph, Vec3f* p) {
    f32 dx = p->x - sph->center.x;
    f32 dy = p->y - sph->center.y;
    f32 dz = p->z - sph->center.z;

    return (sph->radius > 0) && (SQ(dx) + SQ(dy) + SQ(dz) <= SQ((f32)sph->radius));
}

/**
 * Whether `p` is inside one of the collider's live elements (only the shapes with an inside)
 */
static s32 ModActor_Inside(Collider* col, s32 asAC, Vec3f* p) {
    s32 i;

    switch (col->shape) {
        case COLSHAPE_CYLINDER: {
            ColliderCylinder* cyl = (ColliderCylinder*)col;

            return ModActor_ElementLive(&cyl->elem, asAC) && ModActor_InCylinder(&cyl->dim, p);
        }
        case COLSHAPE_SPHERE: {
            ColliderSphere* sph = (ColliderSphere*)col;

            return ModActor_ElementLive(&sph->elem, asAC) && ModActor_InSphere(&sph->dim.worldSphere, p);
        }
        case COLSHAPE_JNTSPH: {
            ColliderJntSph* jntSph = (ColliderJntSph*)col;

            for (i = 0; i < jntSph->count; i++) {
                if (ModActor_ElementLive(&jntSph->elements[i].base, asAC) &&
                    ModActor_InSphere(&jntSph->elements[i].dim.worldSphere, p)) {
                    return true;
                }
            }
            return false;
        }
        default:
            return false;
    }
}

/**
 * Whether the line went through the triangle between `a` and `b` (`hitPos` is where)
 */
static s32 ModActor_ThroughTri(TriNorm* tri, Vec3f* a, Vec3f* b, Vec3f* hitPos) {
    Vec3f* n = &tri->plane.normal;
    f32 da = n->x * a->x + n->y * a->y + n->z * a->z + tri->plane.originDist;
    f32 db = n->x * b->x + n->y * b->y + n->z * b->z + tri->plane.originDist;
    f32 t;
    s32 i;
    s32 sign = 0;

    if (((da > 0.0f) && (db > 0.0f)) || ((da < 0.0f) && (db < 0.0f)) || (da == db)) {
        return false;
    }
    t = da / (da - db);
    hitPos->x = a->x + (b->x - a->x) * t;
    hitPos->y = a->y + (b->y - a->y) * t;
    hitPos->z = a->z + (b->z - a->z) * t;

    // Inside it: on the same side of all three edges
    for (i = 0; i < 3; i++) {
        Vec3f* v0 = &tri->vtx[i];
        Vec3f* v1 = &tri->vtx[(i + 1) % 3];
        Vec3f edge;
        Vec3f toHit;
        f32 side;

        Math_Vec3f_Diff(v1, v0, &edge);
        Math_Vec3f_Diff(hitPos, v0, &toHit);
        side = n->x * (edge.y * toHit.z - edge.z * toHit.y) + n->y * (edge.z * toHit.x - edge.x * toHit.z) +
               n->z * (edge.x * toHit.y - edge.y * toHit.x);
        if (side > 0.0f) {
            if (sign < 0) {
                return false;
            }
            sign = 1;
        } else if (side < 0.0f) {
            if (sign > 0) {
                return false;
            }
            sign = -1;
        }
    }
    return true;
}

/**
 * Whether the line went into the collider between `a` and `b` (having started out at `from`, outside it)
 */
static s32 ModActor_Into(Collider* col, s32 asAC, Vec3f* from, Vec3f* a, Vec3f* b, Vec3f* hitPos) {
    s32 i;

    if (col->shape == COLSHAPE_TRIS) {
        ColliderTris* tris = (ColliderTris*)col;

        for (i = 0; i < tris->count; i++) {
            if (ModActor_ElementLive(&tris->elements[i].base, asAC) &&
                ModActor_ThroughTri(&tris->elements[i].dim, a, b, hitPos)) {
                return true;
            }
        }
        return false;
    }
    if (ModActor_Inside(col, asAC, b) && !ModActor_Inside(col, asAC, from)) {
        *hitPos = *b;
        return true;
    }
    return false;
}

static UNUSED Actor* ModActor_LineHits(PlayState* play, Vec3f* from, Vec3f* to, Vec3f* hitPos, u32 passTraits,
                                       s32 (*accept)(PlayState* play, Actor* actor)) {
    CollisionCheckContext* colChkCtx = &play->colChkCtx;
    Vec3f diff;
    Vec3f a;
    Vec3f b;
    s32 steps;
    s32 step;
    s32 asAC;
    s32 i;

    Math_Vec3f_Diff(to, from, &diff);
    steps = (s32)(sqrtf(SQXYZ(diff)) / LINE_STEP) + 1;
    steps = CLAMP_MAX(steps, MODLINE_STEPS_MAX);
    a = *from;

    // Step along the path, so the first thing it went into wins
    for (step = 1; step <= steps; step++) {
        f32 t = (f32)step / steps;

        b.x = from->x + diff.x * t;
        b.y = from->y + diff.y * t;
        b.z = from->z + diff.z * t;

        // The bodies (OC), then the things there to be hit (AC)
        for (asAC = false; asAC <= true; asAC++) {
            Collider** list = asAC ? colChkCtx->colAC : colChkCtx->colOC;
            s32 count = asAC ? colChkCtx->colACCount : colChkCtx->colOCCount;

            for (i = 0; i < count; i++) {
                Collider* col = list[i];

                if ((col == NULL) || !(asAC ? (col->acFlags & AC_ON) : (col->ocFlags1 & OC1_ON)) ||
                    !ModActor_LineStops(play, col->actor, passTraits, accept)) {
                    continue;
                }
                if (ModActor_Into(col, asAC, from, &a, &b, hitPos)) {
                    return col->actor;
                }
            }
        }
        a = b;
    }
    return NULL;
}
