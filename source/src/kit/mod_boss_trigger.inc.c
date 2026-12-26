/*
 * File: mod_boss_trigger.inc.c
 * Description: Mod - the boss kit's overlay kit for triggers: a place, a line, a flag, a room, a song, a talk, a
 * cutscene's end or a timer that sets a boss, an event or a minigame going (ModBossTrigger, mod_boss_spawn.h; its general
 * names ModTrigger_*, mod_event.h)
 *
 * ModTrigger_Circle, _Box, _Line, _Flag, _Set, _Reset, _Update and ModBossTrigger_ForCutscene, compiled into each actor
 * that uses them (its C file includes mod_boss.h or mod_event.h, then this file: #include "kit/mod_boss_trigger.inc.c";
 * the minigame kit, src/kit/mod_game.inc.c, includes it too): the overlay-kit rule (CLAUDE.md, "Code and memory"), so
 * they cost the code segment nothing (memory E6: they were its before), and two overlays that include them never define
 * one symbol. UNUSED: what an actor doesn't call costs it little. The trigger's state is the actor's own ModBossTrigger;
 * what Link did that it asks of (ModNote_Song, _Talk, _CutsceneEnd), the flags (ModFlag_Get) and the gates
 * (ModBoss_CanStartCutscene, _ReadyLinkAllow) stay the code segment's.
 *
 * A time stop wins: each is called from the actor's own update, frozen with it (nothing fires and no timer
 * counts in stopped time).
 */

#ifndef MOD_BOSS_TRIGGER_INC_C
#define MOD_BOSS_TRIGGER_INC_C

#include "global.h"
#include "libc/string.h"
#include "mod_boss.h"

static UNUSED void ModBossTrigger_Clear(ModBossTrigger* trig, s32 kind) {
    bzero(trig, sizeof(ModBossTrigger));
    trig->kind = kind;
}

static UNUSED void ModTrigger_Circle(ModBossTrigger* trig, Vec3f* centre, f32 radius, f32 below, f32 above) {
    ModBossTrigger_Clear(trig, MOD_TRIGGER_CIRCLE);
    trig->a = *centre;
    trig->radius = radius;
    trig->below = below;
    trig->above = above;
}

static UNUSED void ModTrigger_Box(ModBossTrigger* trig, Vec3f* min, Vec3f* max) {
    ModBossTrigger_Clear(trig, MOD_TRIGGER_BOX);
    trig->a = *min;
    trig->b = *max;
}

static UNUSED void ModTrigger_Line(ModBossTrigger* trig, Vec3f* from, Vec3f* to) {
    ModBossTrigger_Clear(trig, MOD_TRIGGER_LINE);
    trig->a = *from;
    trig->b = *to;
}

static UNUSED void ModTrigger_Flag(ModBossTrigger* trig, ModBossFlag* flag) {
    ModBossTrigger_Clear(trig, MOD_TRIGGER_FLAG);
    trig->flag = *flag;
}

static UNUSED void ModTrigger_Set(ModBossTrigger* trig, s32 kind, s32 value) {
    ModBossTrigger_Clear(trig, kind);
    trig->value = value;
    trig->timer = value;
}

static UNUSED void ModBossTrigger_ForCutscene(ModBossTrigger* trig, s32 frames) {
    trig->settle = frames;
    trig->settled = 0;
}

static UNUSED void ModTrigger_Reset(ModBossTrigger* trig) {
    trig->fired = false;
    trig->primed = false;
    trig->settled = 0;
    if (trig->kind == MOD_TRIGGER_TIMER) {
        trig->timer = trig->value;
    }
}

// Which side of the line from `a` to `b` `p` is on, across the ground: its sign
static UNUSED f32 ModBossTrigger_Side(Vec3f* a, Vec3f* b, Vec3f* p) {
    return (b->x - a->x) * (p->z - a->z) - (b->z - a->z) * (p->x - a->x);
}

static UNUSED s32 ModTrigger_Update(ModBossTrigger* trig, PlayState* play) {
    Player* player = GET_PLAYER(play);
    Vec3f* link = &player->actor.world.pos;
    s32 on = false;
    f32 dy;

    if (trig->fired) {
        return false;
    }
    // A LINE sees where Link is every frame, so a crossing while it waits to settle still counts
    if (trig->kind == MOD_TRIGGER_LINE) {
        if (!trig->primed) {
            trig->primed = true;
        } else {
            // From where he was to where he is, across the line between its ends
            on = ((ModBossTrigger_Side(&trig->a, &trig->b, &trig->last) > 0.0f) !=
                  (ModBossTrigger_Side(&trig->a, &trig->b, link) > 0.0f)) &&
                 ((ModBossTrigger_Side(&trig->last, link, &trig->a) > 0.0f) !=
                  (ModBossTrigger_Side(&trig->last, link, &trig->b) > 0.0f));
        }
        trig->last = *link;
    }
    // the first boss's wait: a cutscene that can start, for frames in a row, before the trigger is asked. A boss's
    // waits on the bare gate (it asks about other fights itself); an event's (GATE_SIDE) on the side gate's too, never
    // mid-fight (ModEvent_CanStartCutscene's own test); a walk-up's (GATE_READY) on Link ready for a hold
    if (trig->settle > 0) {
        if (!((trig->gate & MODBOSS_GATE_READY)
                  ? ModBoss_ReadyLinkAllow(play, (trig->gate & MODBOSS_GATE_DRIVING) ? MODBOSS_LINK_DRIVING : 0)
                  : ModBoss_CanStartCutscene(play)) ||
            ((trig->gate & MODBOSS_GATE_SIDE) && ModBoss_FightOn())) {
            trig->settled = 0;
            return false;
        }
        if (trig->settled < trig->settle) {
            trig->settled++;
            return false;
        }
    }
    switch (trig->kind) {
        case MOD_TRIGGER_CIRCLE:
            dy = link->y - trig->a.y;
            on = (Math_Vec3f_DistXZ(link, &trig->a) <= trig->radius) && (dy >= -trig->below) && (dy <= trig->above);
            break;
        case MOD_TRIGGER_BOX:
            on = (link->x >= trig->a.x) && (link->x <= trig->b.x) && (link->y >= trig->a.y) && (link->y <= trig->b.y) &&
                 (link->z >= trig->a.z) && (link->z <= trig->b.z);
            break;
        case MOD_TRIGGER_FLAG:
            on = ModFlag_Get(play, &trig->flag);
            break;
        case MOD_TRIGGER_ROOM:
            on = ModRoom_Settled(play) && (play->roomCtx.curRoom.num == trig->value);
            break;
        case MOD_TRIGGER_MATERIAL:
            on = (player->actor.bgCheckFlags & BGCHECKFLAG_GROUND) && (player->actor.floorPoly != NULL) &&
                 (SurfaceType_GetMaterial(&play->colCtx, player->actor.floorPoly, player->actor.floorBgId) ==
                  trig->value);
            break;
        case MOD_TRIGGER_SONG:
            on = ModNote_Song(trig->value);
            break;
        case MOD_TRIGGER_TALKED:
            on = ModNote_Talk(trig->value, 0);
            break;
        case MOD_TRIGGER_CS_ENDED:
            on = ModNote_CutsceneEnd();
            break;
        case MOD_TRIGGER_TIMER:
            on = (--trig->timer <= 0);
            break;
    }
    if (on) {
        trig->fired = true;
    }
    return on;
}

#endif
