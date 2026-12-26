/*
 * File: mod_schedule.inc.c
 * Description: Mod - days and hours (src/mod_schedule.h): a person's schedule, read from the clock in its update
 *
 * An overlay kit: static functions that each actor with hours includes once, after its own header
 * (`#include "kit/mod_schedule.inc.c"`), so they're compiled into its overlay and loaded only while it lives (two
 * overlays never define one symbol: every overlay is linked into the same ELF). The code segment has none of it
 * (docs/how-it-works.md, "Memory"). IDO leaves out what an actor doesn't call.
 *
 * Nothing is kept from one frame to the next but what's drawn: where the person is, and whether it's there at all, is
 * worked out from the clock every frame (CURRENT_DAY, CURRENT_TIME), as the game's own people work out theirs from
 * their schedule scripts (Schedule_RunScript, which only answers "which line now": the walking, hiding and talking are
 * each person's own code, as here). A walk is straight from point to point at an even pace, the place along it the
 * share of its line's hours gone by; the game's time pathing (SubS_TimePathing_*) curves round its points instead,
 * which on a path written by hand would cut a corner through a wall.
 */

#include "global.h"
#include "mod_schedule.h"

// A move of more than this in a frame is a jump (it comes back, its line changes place, the clock jumps): its height
// is set from where it goes too (the path's point, or its home), rather than left to its gravity and the floor
#define MODSCHEDULE_JUMP 50.0f

/**
 * Whether a line holds now: its days, its hours (as a ModCond's: from `from` up to `to`, across midnight when `to` is
 * the smaller, all day when they're the same), its scene, its room (for an instance in `room`; MODSCHEDULE_ANY_ROOM:
 * any) and its test
 */
static s32 ModSchedule_Holds(const ModScheduleLine* line, PlayState* play, const ModCond* conds, s32 room) {
    s32 time = CURRENT_TIME;

    if ((line->days != MODSCHEDULE_EVERY_DAY) && !(line->days & (1 << CURRENT_DAY))) {
        return false;
    }
    if ((line->from != line->to) && ((line->from < line->to) ? ((time < line->from) || (time >= line->to))
                                                               : ((time < line->from) && (time >= line->to)))) {
        return false;
    }
    if ((line->scene != MODSCHEDULE_ANY_SCENE) && (line->scene != play->sceneId)) {
        return false;
    }
    if ((line->room != MODSCHEDULE_ANY_ROOM) && (room != MODSCHEDULE_ANY_ROOM) && (line->room != room)) {
        return false;
    }
    return (line->cond == MODSCHEDULE_ALWAYS) || ((conds != NULL) && ModCond_Check(&conds[line->cond], play));
}

/**
 * The first line that holds now for an instance in `room` (MODSCHEDULE_ANY_ROOM: any), MODSCHEDULE_AWAY if none. A pure
 * query (ModSchedule_Now asks it for any room)
 */
static s32 ModSchedule_NowIn(const ModScheduleLine* lines, s32 count, PlayState* play, const ModCond* conds, s32 room) {
    s32 i;

    for (i = 0; i < count; i++) {
        if (ModSchedule_Holds(&lines[i], play, conds, room)) {
            return i;
        }
    }
    return MODSCHEDULE_AWAY;
}

/**
 * A line's path as the game keeps one: the actor's own, or the scene's own (MODPATH_SCENE: play->setupPathList, NULL
 * in a scene with none); NULL for none or an empty one. `fromHome`: whether its points are from the actor's home (the
 * actor's own path's MODPATH_HOME; never the scene's)
 */
static Path* ModSchedule_Path(ModSchedule* sch, PlayState* play, s32 index, s32* fromHome) {
    Path* path;

    *fromHome = false;
    if ((index < 0) || (sch->paths == NULL)) {
        return NULL;
    }
    path = (Path*)&sch->paths[index];
    if ((path->count == 0) && (path->points == NULL)) {
        if (play->setupPathList == NULL) {
            return NULL;
        }
        path = &play->setupPathList[path->additionalPathIndex];
    } else {
        *fromHome = (path->customValue == MODPATH_HOME);
    }
    return ((path->count != 0) && (path->points != NULL)) ? path : NULL;
}

/**
 * Point `i` of a path in the world: as it is, or from the actor's home and turned with it (x its left, z ahead)
 */
static void ModSchedule_Point(Path* path, s32 fromHome, Actor* actor, s32 i, Vec3f* out) {
    Vec3s* points = Lib_SegmentedToVirtual(path->points);
    f32 x = points[i].x;
    f32 z = points[i].z;
    f32 s;
    f32 c;

    if (!fromHome) {
        out->x = x;
        out->y = points[i].y;
        out->z = z;
        return;
    }
    s = Math_SinS(actor->home.rot.y);
    c = Math_CosS(actor->home.rot.y);
    out->x = actor->home.pos.x + (x * c) + (z * s);
    out->y = actor->home.pos.y + points[i].y;
    out->z = actor->home.pos.z - (x * s) + (z * c);
}

/**
 * Where it is `progress` (0 to 1) of the way along a path of two or more points, at an even pace (straight from point
 * to point, by the distance over the ground), in `out`, and the way it goes in `yaw`. Whether it's still on its way
 */
static s32 ModSchedule_Along(Path* path, s32 fromHome, Actor* actor, f32 progress, Vec3f* out, s16* yaw) {
    Vec3f a;
    Vec3f b;
    f32 length = 0.0f;
    f32 d;
    f32 t;
    s32 i;

    for (i = 1; i < path->count; i++) {
        ModSchedule_Point(path, fromHome, actor, i - 1, &a);
        ModSchedule_Point(path, fromHome, actor, i, &b);
        length += Math_Vec3f_DistXZ(&a, &b);
    }
    progress = CLAMP(progress, 0.0f, 1.0f);
    length *= progress;
    for (i = 1; i < path->count; i++) {
        ModSchedule_Point(path, fromHome, actor, i - 1, &a);
        ModSchedule_Point(path, fromHome, actor, i, &b);
        d = Math_Vec3f_DistXZ(&a, &b);
        if (d > 0.0f) {
            *yaw = Math_Vec3f_Yaw(&a, &b);
        }
        if ((length <= d) || (i == path->count - 1)) {
            t = (d > 0.0f) ? CLAMP(length / d, 0.0f, 1.0f) : 1.0f;
            out->x = a.x + ((b.x - a.x) * t);
            out->y = a.y + ((b.y - a.y) * t);
            out->z = a.z + ((b.z - a.z) * t);
            return progress < 1.0f;
        }
        length -= d;
    }
    return false;
}

static void ModSchedule_Place(ModSchedule* sch, PlayState* play, Actor* actor) {
    const ModScheduleLine* line;
    Path* path;
    Vec3f to;
    s32 fromHome;
    s32 index = ModSchedule_NowIn(sch->lines, sch->count, play, sch->conds, actor->room);
    s32 elapsed;
    s32 total;

    if (index == MODSCHEDULE_AWAY) {
        // Away: not drawn (every feature of the mod's that aims at people, the revolver, the gathering, telekinesis,
        // passes over an actor with no draw), and no lock-on. Back, it's put where it goes at once
        actor->draw = NULL;
        actor->flags &= ~ACTOR_FLAG_ATTENTION_ENABLED;
        sch->line = MODSCHEDULE_AWAY;
        sch->walking = false;
        sch->placed = false;
        return;
    }
    if (sch->line == MODSCHEDULE_AWAY) {
        actor->draw = sch->draw;
        actor->flags |= sch->attention;
    }
    line = &sch->lines[index];
    sch->line = index;
    sch->walking = false;
    sch->yaw = actor->home.rot.y;
    to = actor->home.pos;
    path = ModSchedule_Path(sch, play, line->path, &fromHome);
    if (path != NULL) {
        if (path->count == 1) {
            ModSchedule_Point(path, fromHome, actor, 0, &to);
        } else {
            // From its start at the line's `from` to its end at its `to`: the share of the line's hours gone by (all
            // day when they're the same), in the clock's own units, across midnight too
            elapsed = (u16)(CURRENT_TIME - line->from);
            total = (line->to == line->from) ? 0x10000 : (u16)(line->to - line->from);
            sch->walking = ModSchedule_Along(path, fromHome, actor, (f32)elapsed / total, &to, &sch->yaw);
        }
    }
    if (!sch->placed || (Math_Vec3f_DistXZ(&actor->world.pos, &to) > MODSCHEDULE_JUMP)) {
        // Put there at once, its height too (and where it was, or its wall check would sweep it back along the jump)
        actor->world.pos = to;
        actor->prevPos = to;
        actor->velocity.y = 0.0f;
        sch->placed = true;
    } else {
        // Walked: its height is its gravity's and the floor's
        actor->world.pos.x = to.x;
        actor->world.pos.z = to.z;
    }
}

static void ModSchedule_Init(ModSchedule* sch, const ModScheduleLine* lines, s32 count, const ModCond* conds,
                             const ModPath* paths, PlayState* play, Actor* actor) {
    bzero(sch, sizeof(ModSchedule));
    sch->lines = lines;
    sch->count = count;
    sch->conds = conds;
    sch->paths = paths;
    sch->draw = actor->draw;
    sch->attention = actor->flags & ACTOR_FLAG_ATTENTION_ENABLED;
    sch->line = MODSCHEDULE_AWAY;
    sch->yaw = actor->home.rot.y;
    // Where it is now, or hidden, before it's ever drawn
    ModSchedule_Place(sch, play, actor);
}
