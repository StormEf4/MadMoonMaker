#ifndef MOD_SHOCK_H
#define MOD_SHOCK_H

#include "ultra64.h"

/**
 * Mod: shocks, a kit of names. A shock is a blow of the Zora's barrier's kind (DMG_ZORA_BARRIER: enemies take it as the
 * game's electric stun, and their damage tables say what it does to each), its strength the blow's damage: a jolt
 * (MOD_SHOCK_JOLT) or a burst (MOD_SHOCK_BURST, a charged one; the Zora's own barrier counts as one). An actor of the
 * mod's gives them (a sphere where it is, and one on everything in the water it's in); whatever answers a shock takes it on an AC collider with MOD_SHOCK_DMG among its damage flags, and
 * reads how strong it was with MOD_SHOCK_OF on the element that was hit: the kit's things a shock wakes
 * (ovl_Obj_Mod_Shock: a dead coil, an iron post that passes a burst on, a gear lift), and later the Hollow's Eye.
 */

#define MOD_SHOCK_DMG DMG_ZORA_BARRIER // The damage flag a shock deals, and that what answers one takes
#define MOD_SHOCK_JOLT 1               // A jolt's damage: a tap of B, a little magic
#define MOD_SHOCK_BURST 2              // A burst's: B held and let go, more magic. Iron passes only a burst on

// How strong the shock that struck `elem` (a ColliderElement*, AC_HIT on its collider) was: MOD_SHOCK_JOLT,
// MOD_SHOCK_BURST, or 0 when what struck it wasn't a shock
#define MOD_SHOCK_OF(elem)                                                                                  \
    ((((elem)->acHitElem == NULL) || !((elem)->acHitElem->atDmgInfo.dmgFlags & MOD_SHOCK_DMG)) ? 0          \
     : ((elem)->acHitElem->atDmgInfo.damage >= MOD_SHOCK_BURST)                               ? MOD_SHOCK_BURST \
                                                                                              : MOD_SHOCK_JOLT)

#endif
