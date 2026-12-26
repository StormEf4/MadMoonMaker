/*
 * File: mod_boss_save.inc.c
 * Description: Mod - the boss kit's overlay kit for what a boss's story remembers, set by the boss: its flags set and
 * cleared, its once-ever reward's first time, its own number read (ModBossSave_Set, _Clear, _FirstTime, _Value:
 * mod_boss_spawn.h)
 *
 * Compiled into each actor that uses them (its C file includes mod_boss.h, then this file:
 * #include "kit/mod_boss_save.inc.c"): the overlay-kit rule (CLAUDE.md, "Code and memory"), so they cost the code segment
 * nothing (memory E6: they were its before), and two overlays that include them never define one symbol. UNUSED: what
 * an actor doesn't call costs it little. Where it's all kept stays the code segment's (z_mod_boss_spawn.c: the lines,
 * ModBossSave_Line and _Flags, the session's numbers gModBossSessionValue), and so do what the encounters and the
 * modules ask and set (ModBossSave_Stage, _SetStage, _Has, _SetValue, _SetSpot, _HasSpot).
 */

#ifndef MOD_BOSS_SAVE_INC_C
#define MOD_BOSS_SAVE_INC_C

#include "global.h"
#include "mod_boss.h"

static UNUSED void ModBossSave_Set(s16 actorId, s32 keep, s32 flags) {
    u8* bits = ModBossSave_Flags(actorId, keep);

    if (bits != NULL) {
        *bits |= flags;
    }
}

static UNUSED void ModBossSave_Clear(s16 actorId, s32 keep, s32 flags) {
    u8* bits = ModBossSave_Flags(actorId, keep);

    if (bits != NULL) {
        *bits &= ~flags;
    }
}

static UNUSED s32 ModBossSave_FirstTime(s16 actorId, s32 flags) {
    u8* bits = ModBossSave_Flags(actorId, MODBOSS_KEEP_FOREVER);
    s32 first;

    if (bits == NULL) {
        return false;
    }
    first = (*bits & flags) != flags;
    *bits |= flags;
    return first;
}

static UNUSED s16 ModBossSave_Value(s16 actorId) {
    s32 line = ModBossSave_Line(actorId);

    return (line < 0) ? 0 : gModBossSessionValue[line];
}

#endif
