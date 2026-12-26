/*
 * File: mod_body_segment.inc.c
 * Description: Mod - the body kit's segment swap inside an OWN body's draw, an overlay kit (phase 9)
 *
 * The body kit lends segment 0x0E (MODBODY_SEGMENT, gGfxMasterDL's) to an OWN body's look around his draw
 * (ModBody_DrawBegin and _DrawEnd, src/code/z_mod_body.c). A second piece of the body's own drawn inside that lend (Mario's
 * far body, En_Mod_Mario_Far: its lists in place of the near piece's) points the RSP's segment at it for the lists that
 * follow and back at the lent look after them; this is the kit's one way to do it (tools/check_kit_calls.py's body
 * rule), compiled only into the overlay that draws the second piece, as the memory rule wants while
 * mod_memory.overlay_kits() is true (it was in the code segment once, though only that overlay calls it).
 *
 * Compiled into the overlay's file, its C file including global.h, then this file (#include
 * "kit/mod_body_segment.inc.c"). Static, so two overlays that include it never define one symbol; UNUSED, so one that
 * calls none of it gets no warning.
 */

#ifndef MOD_BODY_SEGMENT_INC_C
#define MOD_BODY_SEGMENT_INC_C

#include "mod_body.h"

/**
 * Inside an OWN body's draw (gModBody.drawing, the lend): the RSP's segment 0x0E at `buf` (a second piece of the body's
 * own) for the lists that follow, or back at the lent look (NULL), which the draw gives back before it returns. Nothing
 * outside the lend. gSegments keeps the lent piece throughout: the CPU's reads of it, the joints, are the lent piece's
 */
static UNUSED void ModBodySegment_Own(PlayState* play, void* buf) {
    if (!gModBody.drawing) {
        return;
    }
    OPEN_DISPS(play->state.gfxCtx);
    gSPSegment(POLY_OPA_DISP++, MODBODY_SEGMENT,
               (buf != NULL) ? buf : (void*)OS_PHYSICAL_TO_K0(gSegments[MODBODY_SEGMENT]));
    CLOSE_DISPS(play->state.gfxCtx);
}

#endif
