/*
 * File: mod_boss_rules.inc.c
 * Description: Mod - the boss kit's overlay kit for a fight's own rules set and changed, its boss kept placed after a
 * frame it didn't update, and Link leaving the fight (ModBossRules_Set, _Change, ModBoss_KeepPlaced, _PlayerLeft:
 * mod_boss_rules.h)
 *
 * Compiled into each boss that uses them (its C file includes mod_boss.h, then this file:
 * #include "kit/mod_boss_rules.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so they cost the code
 * segment nothing (memory E6: they were its before), and two overlays that include them never define one symbol. UNUSED:
 * what a boss doesn't call costs it little. The fight that's on, its rules and budgets, stays the code segment's
 * (gModBossRulesNow, z_mod_boss_rules.c), which every use of an ability asks; a boss changes it only for its own fight.
 *
 * A time stop wins: each is called from the boss's own update (or Init, before its fight begins), frozen with
 * it.
 */

#ifndef MOD_BOSS_RULES_INC_C
#define MOD_BOSS_RULES_INC_C

#include "global.h"
#include "mod_boss.h"

static UNUSED void ModBossRules_Set(ModBossRules* rules, u8 kind, u8 id, u8 inFight) {
    ModBossRule* unused = NULL;
    s32 i;

    for (i = 0; i < MODBOSS_RULES_MAX; i++) {
        ModBossRule* rule = &rules->rule[i];

        if (rule->inFight == MOD_FIGHT_DEFAULT) {
            if (unused == NULL) {
                unused = rule;
            }
        } else if ((rule->kind == kind) && (rule->id == id)) {
            rule->inFight = inFight;
            return;
        }
    }
    if (unused != NULL) {
        unused->kind = kind;
        unused->id = id;
        unused->inFight = inFight;
    }
}

static UNUSED void ModBossRules_Change(u8 kind, u8 id, u8 inFight) {
    // Its fight's live rules, read at every use: a later phase's (a time stop still never refused, as Set's)
    if (ModBoss_FightOn()) {
        ModBossRules_Set(&gModBossRulesNow.rules, kind, id, inFight);
    }
}

static UNUSED s32 ModBoss_KeepPlaced(ModBossCarry* carry, PlayState* play, Actor* boss, ModBossArena* arena, f32 margin) {
    Vec3f was = boss->world.pos;
    s32 moved = false;
    f32 floorY;

    if (carry->lastFrame == 0) {
        carry->safe = boss->world.pos;
    } else if ((play->gameplayFrames - carry->lastFrame) > 1) {
        // Frozen since its last update: carried, perhaps, or thrown
        if (!ModBoss_IsDryLand(play, &boss->world.pos)) {
            boss->world.pos = carry->safe;
        }
        if ((arena != NULL) && arena->on) {
            ModBossArena_KeepInside(arena, &boss->world.pos, margin);
        }
        if ((boss->world.pos.x != was.x) || (boss->world.pos.y != was.y) || (boss->world.pos.z != was.z)) {
            moved = true;
            floorY = ModBoss_FloorBelow(play, &boss->world.pos, 100.0f);
            if (floorY > BGCHECK_Y_MIN) {
                boss->world.pos.y = floorY;
            }
            boss->prevPos = boss->world.pos;
            boss->velocity.y = 0.0f;
        }
    } else if ((boss->bgCheckFlags & BGCHECKFLAG_GROUND) && ModBoss_IsDryLand(play, &boss->world.pos)) {
        carry->safe = boss->world.pos;
    }
    carry->lastFrame = play->gameplayFrames;
    // (Never 0 again: that's "none yet")
    if (carry->lastFrame == 0) {
        carry->lastFrame = 1;
    }
    return moved;
}

static UNUSED s32 ModBoss_PlayerLeft(PlayState* play, Actor* boss, ModBossArena* arena) {
    // An exit, a void-out, a warp, the truck's road, the flyer's trip: all scene changes
    if ((play->transitionTrigger != TRANS_TRIGGER_OFF) || (play->transitionMode != TRANS_MODE_OFF)) {
        return MODBOSS_LEFT_SCENE;
    }
    if ((arena != NULL) && arena->fetched) {
        return MODBOSS_LEFT_ARENA;
    }
    return MODBOSS_LEFT_NO;
}

#endif
