/*
 * Mod: the mod's own sound effects in the game's sound effect bank tables. Each table the mod adds to
 * (include/tables/sfx/<bank>bank_table.h: player, item, environment, enemy, system and voice) sets MOD_SFX_BANK to its
 * bank's number (SfxBankType's) and includes this at its end, through the patch; this puts src/mod_sfx.def's lines of
 * that bank there, after the game's, as the table's own DEFINE_SFX lines. Whoever reads the table reads them too:
 * include/sfx.h's NA_SE_* ids (and its limits on each bank's size), src/audio/sfx_params.c's parameters, and sequence
 * 0, which counts the ids and then lists each id's channel (CHAN_<id>, in assets/audio/sequences/mod_sfx.inc, written
 * by tools/gen_sfx.py from the line's sound in tools/sfx/).
 *
 * The gap: two banks end in ids the game's C side has and sequence 0 hasn't ("#ifndef _LANGUAGE_ASEQ" at the end of
 * the enemy and voice tables). The game never plays them and the mod mustn't (tools/check_sfx.py fails on C that
 * names one): played, one reads past its bank's table in sequence 0 and runs whatever is there. So that the mod's ids
 * and their places in sequence 0's table are the same, sequence 0 counts the gap into the ids the first time it
 * includes a table, and the second time (the table itself) fills the gap with a silent channel, CHAN_MOD_SFX_SILENT,
 * only when the bank has lines of the mod's: a bank without any is the game's own byte for byte. tools/check_sfx.py
 * checks both: every mod id the same in C and in sequence 0, and sequence 0 with no lines the game's.
 */
#ifndef MOD_SFX_BANK
#error "a sound effect bank table sets MOD_SFX_BANK (its bank's number) before it includes mod_sfx_bank.h"
#endif

// One line: the table's own kind of line, with its channel (counted in sequence 0, below)
#define MOD_SFX_LINE(chan, id, importance, distance, random, flags2, flags) \
    DEFINE_SFX(chan, id, importance, distance, random, flags2, flags) MOD_SFX_COUNTED
#define MOD_SFX_NONE(chan, id, importance, distance, random, flags2, flags)

// A line's bank picks it out: the including table's bank keeps its lines, the others' are left out
#if MOD_SFX_BANK == 0
#define MOD_SFX_PLAYER MOD_SFX_LINE
#else
#define MOD_SFX_PLAYER MOD_SFX_NONE
#endif
#if MOD_SFX_BANK == 1
#define MOD_SFX_ITEM MOD_SFX_LINE
#else
#define MOD_SFX_ITEM MOD_SFX_NONE
#endif
#if MOD_SFX_BANK == 2
#define MOD_SFX_ENVIRONMENT MOD_SFX_LINE
#else
#define MOD_SFX_ENVIRONMENT MOD_SFX_NONE
#endif
#if MOD_SFX_BANK == 3
#define MOD_SFX_ENEMY MOD_SFX_LINE
#else
#define MOD_SFX_ENEMY MOD_SFX_NONE
#endif
#if MOD_SFX_BANK == 4
#define MOD_SFX_SYSTEM MOD_SFX_LINE
#else
#define MOD_SFX_SYSTEM MOD_SFX_NONE
#endif
#if MOD_SFX_BANK == 6
#define MOD_SFX_VOICE MOD_SFX_LINE
#else
#define MOD_SFX_VOICE MOD_SFX_NONE
#endif

// A line's channel is named after its id; an alias's (a block's line that shares a sound, tools/kit.py new-sfx-block)
// is another line's, CHAN_<as>, or the silent one's (as MOD_SFX_SILENT: CHAN_MOD_SFX_SILENT, nothing)
#define DEFINE_MOD_SFX(bank, id, importance, distance, random, flags2, flags) \
    MOD_SFX_##bank(CHAN_##id, id, importance, distance, random, flags2, flags)
#define DEFINE_MOD_SFX_AS(bank, id, as, importance, distance, random, flags2, flags) \
    MOD_SFX_##bank(CHAN_##as, id, importance, distance, random, flags2, flags)

// The gap at the table's end: the ids C has and sequence 0 hasn't
#if MOD_SFX_BANK == 3
#define MOD_SFX_GAP 3 // NA_SE_EN_KITA_SNORE, NA_SE_EN_IRONNACK_DASH, NA_SE_EN_TUBOOCK_FLY
#elif MOD_SFX_BANK == 6
#define MOD_SFX_GAP 8 // NA_SE_VO_DEMO_387 to NA_SE_VO_DEMO_394
#else
#define MOD_SFX_GAP 0
#endif

#ifdef _LANGUAGE_ASEQ
// Sequence 0: the bank's lines of the mod's, counted (MOD_SFX_COUNT_<bank>) the first time the table is included, the
// ids. The second time, the table, the gap is filled before them when there are any
#define MOD_SFX_JOIN(a, b) MOD_SFX_JOIN_(a, b)
#define MOD_SFX_JOIN_(a, b) a##b
#define MOD_SFX_COUNT MOD_SFX_JOIN(MOD_SFX_COUNT_, MOD_SFX_BANK)
#define MOD_SFX_COUNTED ; .set MOD_SFX_COUNT, MOD_SFX_COUNT + 1
.ifndef MOD_SFX_COUNT
    .set MOD_SFX_COUNT, 0
    .set __SFX_ID_CTR, __SFX_ID_CTR + MOD_SFX_GAP
.else
    .if MOD_SFX_COUNT > 0
        .rept MOD_SFX_GAP
            entry CHAN_MOD_SFX_SILENT
        .endr
    .endif
.endif
#else
#define MOD_SFX_COUNTED
#endif

#include "mod_sfx.def"

#undef MOD_SFX_BANK
#undef MOD_SFX_LINE
#undef MOD_SFX_NONE
#undef MOD_SFX_PLAYER
#undef MOD_SFX_ITEM
#undef MOD_SFX_ENVIRONMENT
#undef MOD_SFX_ENEMY
#undef MOD_SFX_SYSTEM
#undef MOD_SFX_VOICE
#undef DEFINE_MOD_SFX
#undef DEFINE_MOD_SFX_AS
#undef MOD_SFX_GAP
#undef MOD_SFX_COUNTED
#ifdef _LANGUAGE_ASEQ
#undef MOD_SFX_JOIN
#undef MOD_SFX_JOIN_
#undef MOD_SFX_COUNT
#endif
