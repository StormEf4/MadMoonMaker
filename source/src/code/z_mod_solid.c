/*
 * File: z_mod_solid.c
 * Description: Mod: solid pieces, the scene's solid budget asked as a piece's collision goes on (see mod_solid.h)
 *
 * Made by tools/kit.py new-module from tools/templates/module.c.in. Its row in the lifecycle dispatcher (sModules,
 * z_mod_hooks.c) has no points: every piece is an actor (the kit's ovl_Obj_Mod_Solid, or one of its own), which calls
 * these from its own update, so nothing runs outside the pieces. Never a new call in a vanilla file (0edaaa1).
 */

#include "global.h"
#include "mod_solid.h"
#include "mod_boss.h"

s32 ModSolid_Fits(PlayState* play, CollisionHeader* header) {
    DynaCollisionContext* dyna = &play->colCtx.dyna;
    s32 slots = MODSOLID_MARGIN_ACTORS + 1;
    s32 polys = header->numPolygons + MODSOLID_MARGIN_POLYS;
    s32 vertices = header->numVertices + MODSOLID_MARGIN_VERTICES;
    s32 boxes = header->numWaterBoxes;
    s32 i;

    // As the game counts them each frame (DynaPoly_UpdateContext): a slot is taken until the frame after its actor
    // lets it go (BGACTOR_1), and every solid actor's polygons, vertices and water boxes are laid out one after another
    // in the shared lists (DynaPoly_AddBgActorToLookup), whose ends are the scene's (BgCheck_Allocate). One whose
    // collision is off for now counts too: it can be turned on again
    for (i = 0; i < BG_ACTOR_MAX; i++) {
        if (dyna->bgActorFlags[i] & BGACTOR_IN_USE) {
            CollisionHeader* other = dyna->bgActors[i].colHeader;

            slots++;
            if (!(dyna->bgActorFlags[i] & BGACTOR_1) && (other != NULL)) {
                polys += other->numPolygons;
                vertices += other->numVertices;
                boxes += other->numWaterBoxes;
            }
        }
    }
    return (slots <= BG_ACTOR_MAX) && (polys <= dyna->polyListMax) && (vertices <= dyna->vtxListMax) &&
           (boxes <= DYNA_WATERBOX_MAX);
}

s32 ModSolid_Attach(DynaPolyActor* dyna, PlayState* play, CollisionHeader* header) {
    if (!ModSolid_Fits(play, header)) {
        // Two rooms up (Link in a doorway) count both rooms' solid actors: the one he leaves goes once he's through
        return ModRoom_Settled(play) ? MODSOLID_REFUSED : MODSOLID_WAIT;
    }
    // A pointer into an overlay is already a RAM address: segment 0, which is 0 (CollisionHeader_GetVirtual leaves it)
    DynaPolyActor_LoadMesh(play, dyna, header);
    return ModSolid_IsAttached(dyna) ? MODSOLID_ATTACHED : MODSOLID_REFUSED;
}
