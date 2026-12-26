#ifndef MOD_LINK_CHAIN_H
#define MOD_LINK_CHAIN_H

#include "ultra64.h"
#include "z64math.h"

struct Actor;

/**
 * Mod: the enemy chain, an overlay kit: which enemies in Link's room a move that strikes one after another may take
 * (a flash chain, and its readiness), and
 * where he'd stand to strike the next. Its functions are src/kit/mod_link_chain.inc.c's, compiled into each actor that
 * includes it (static: two overlays never define one symbol); its state, ModLinkChain, is the caller's own (this
 * header, so an actor's struct and the play test's layout can hold it).
 *
 * - ModLinkChain_Begin: a chain begun where Link stands, nothing struck yet, his Z target as it begins kept (read once:
 *   Player may drop it while he's held).
 * - ModLinkChain_Takes: whether `actor` may be a link, the cheap test (no rays): an enemy (ACTORCAT_ENEMY) alive,
 *   targetable now (ACTOR_FLAG_ATTENTION_ENABLED: hidden, burrowed, dying and invisible ones aren't), with health, in
 *   his room, updating (ModActor_Updates: not frozen by a time stop, a stun or its list), held by no feature
 *   (ModActor_Holder: telekinesis, the paddle's launch, the gold leaf's pull), on or within MODLINK_CHAIN_LIFT of its
 *   ground, within MODLINK_CHAIN_AREA of where the chain began; never a boss (MOD_ACTOR_GAME_BOSS, _BOSS_REMAINS,
 *   _BOSS_SIZED, the fight's boss: ModBoss_IsFightBoss) nor one a time stop can't hold (MOD_ACTOR_TIME_STOP_EXEMPT);
 *   never one struck already. A squashed enemy counts (it fights on flat), and a fight's claimed adds (only struck,
 *   never taken). An enemy a chain must leave gets a trait of its own then, with its first user.
 * - ModLinkChain_Any: whether any enemy Takes within MODLINK_CHAIN_HOP of Link; with `rays` (MODLINK_CHAIN_RAYS
 *   compiled in), whether a blink reaches one of the nearest MODLINK_CHAIN_TESTS (ModLinkChain_Reaches): what a
 *   readiness asks once it would act (a full charge), so a chain that starts has somewhere to go.
 * - ModLinkChain_Reaches (MODLINK_CHAIN_RAYS): whether Link may blink beside `actor`: a clear line from his chest to
 *   its focus (ModBoss_LineSolid: nothing through a floor, a grate or a wall), and its approach point (its body's
 *   radius plus MODLINK_CHAIN_REACH short of it on his line to it, on its ground) where the dash kit lets him stand
 *   (ModLinkDash_MayStand: walls, voids, exits, deep water, no room, a fight's playable area). Fills a ModLinkDash for a
 *   blink there (frames 0), facing it.
 * - ModLinkChain_Next (MODLINK_CHAIN_NEXT): the next link: of the enemies Takes passes within MODLINK_CHAIN_HOP of
 *   him, his Z target first (as the chain began) and then the nearest, the first a blink Reaches, MODLINK_CHAIN_TESTS
 *   tested at most each call (ray tests are dear: `later` set when more were left untested, for the caller to ask again
 *   next frame); marked struck (or, for one no blink reaches, passed over) so it's never asked again. NULL when none.
 *
 * Everything is called from its actor's own update, so frozen with it in stopped time. A file that wants the
 * rays #defines MODLINK_CHAIN_RAYS (or MODLINK_CHAIN_NEXT, which brings them) before the kit's include; the rays bring
 * the dash kit's checks (src/kit/mod_link_dash.inc.c, ModLinkDash_MayStand), and Next its blink (ModLinkDash_Try) too.
 * The finder isn't in the dash kit itself: IDO keeps every static of a kit an overlay includes, called or not, and the
 * mask disguise includes the dash kit.
 */

#define MODLINK_CHAIN_MAX 8        // Links at most
#define MODLINK_CHAIN_PASSED 8     // Enemies passed over (no blink reaches them) at most, besides
#define MODLINK_CHAIN_AREA 1000.0f // How far from where it began an enemy may be
#define MODLINK_CHAIN_HOP 600.0f   // One blink at most (the dash kit's own limit is 800: kept short for the camera)
#define MODLINK_CHAIN_LIFT 100.0f  // A flier no higher than this over its ground is reached from that ground
#define MODLINK_CHAIN_REACH 30.0f  // He lands this far outside its body, on his line to it
#define MODLINK_CHAIN_TESTS 4      // Enemies ray-tested at most in one call (the nearest first)
#define MODLINK_CHAIN_CHEST 40.0f  // His line to an enemy leaves this high over his feet

typedef struct ModLinkChain {
    /* 0x00 */ Vec3f start;                                                 // Where it began (Link's feet)
    /* 0x0C */ struct Actor* done[MODLINK_CHAIN_MAX + MODLINK_CHAIN_PASSED]; // Struck or passed over: only compared
    /* 0x4C */ struct Actor* focus;                                         // His Z target as it began: only compared
    /* 0x50 */ u8 count;                                                    // In done[]
    /* 0x51 */ u8 struck;                                                   // Of them, links (ModLinkChain_Next's)
    /* 0x52 */ u8 later;                                                    // Next stopped with more left to test
} ModLinkChain; // size = 0x54

#endif
