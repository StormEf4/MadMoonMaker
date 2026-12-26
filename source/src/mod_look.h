#ifndef MOD_LOOK_H
#define MOD_LOOK_H

#include "ultra64.h"
#include "z64animation.h"
#include "mod_anim.h"
#include "mod_objstream.h"

/**
 * Mod: an actor's looks, each an object of the mod's own streamed into a buffer of its own while it's wanted
 * (ModObjStream) and, with a skeleton, set up on the skeleton kit (ModSkel) once it's in: a boss's looks by phase, a
 * creature drawn in any scene, a thing held up. The overlay kit src/kit/mod_look.inc.c, which the actor's C file
 * includes once (`#include "kit/mod_look.inc.c"`: the skeleton kit, kit/mod_anim.inc.c, comes with it): its functions
 * are static, so an overlay pays only for what it calls. Never a hand-written set of streams, ready and drawn
 * bits and segment writes (the first boss's, the third boss's, the colossus's and the head's were each that).
 *
 * The looks are an array of the actor's own (`ModLook looks[N]`, N at most 8, zeroed with it), each set once from Init:
 * - ModLook_Init(look, objectId, skel, &<Skel>, &<first Anim>, joints, morphs, <PFX>_LIMB_MAX): its object, and its
 *   skeleton (the actor's own ModSkel and joint tables; `skel` NULL for a look with none: a display list drawn whole).
 * Then, by a `want` mask (a bit a look, by its place in the array):
 * - ModLook_Update(looks, n, want): from the start of the update, every frame: a look not wanted is let go of (its
 *   buffer freed, or at the next update if the last draw used it), then a wanted one streamed in once nothing let go
 *   of is waiting to be freed (memory first); one refused for want of memory is tried again the next frame.
 * - ModLook_Animate(looks, n, play, actor): after what the actor does, every frame: each skeleton set up once its look's
 *   in (forgotten once it's let go), and its animation a frame on, segment 6 at its buffer. Returns a bit for each
 *   skeleton set up this frame (to put it in a pose of its own at once: a body come back kneeling).
 * - ModLook_In(looks, want): the wanted ones are in (and their skeletons set up): what a phase that shows them waits on.
 * - ModLook_Waited(looks, want, limit): in, or waited on for `limit` frames at least (a phase given up waiting for
 *   memory, drawn without them, never stuck: the first boss's FIRST_LOOK_WAIT, the colossus's COLOSSUS_LOOK_WAIT);
 *   never given up on a look that's in but whose skeleton ModLook_Animate sets up later this frame.
 * - ModLook_Anim(look, &<Anim>, mode, speed, from, morph): an animation of its skeleton from the update (ANIMMODE_*,
 *   blended over `morph` frames; one already looping carries on at the new speed). Nothing until it's set up.
 * - ModLook_Segment(look): its buffer as segment 6, for the actor's own reads of its object from the update (an
 *   animation's last frame). False while it isn't in.
 * From Draw (only drawing):
 * - ModLook_DrawSkel(look, play, actor, &pos, yaw, scale, postLimb): its skeleton (ModSkel_DrawEx), segment 6 at its
 *   buffer in the CPU's and the display list's tables, the look marked drawn. False when it isn't set up.
 * - ModLook_DrawDL(look, play, dl): a look with no skeleton: its display list (`dl`, segment 6's) with the matrix as it
 *   stands. False when it isn't in.
 * - ModLook_DrawLimbs(look, play, actor, skel, dls, &pos, yaw, scale, postLimb): one skeleton that several looks share
 *   (an animkit rig with looks, Rig(looks=...): its skeleton and animations in the actor's overlay, `skel` the actor's
 *   own ModSkel on it, set up from Init), drawn with this look's limbs' display lists swapped in (`dls`, the look's row
 *   of the skeleton's looks' table, <prefix>LookDLs[<PFX>_LOOK_...]: in its object, segment 6 at its buffer) as
 *   ModSkel_DrawExSetup draws it (`pos` NULL: under the matrix as it stands, `yaw` and `scale` not used). While the look
 *   isn't in, the skeleton's own lists, which draw nothing: `postLimb` still notes every limb's points. False then.
 *   Compiled only into an actor that #defines MODSKEL_LOOKS. Two looks share every animation: a boss's phase's look
 *   changes, his poses don't.
 * - ModLook_DrawFade(look, play, actor, &pos, yaw, scale, alpha, postLimb): a look whose own skeleton fades as a whole
 *   (its rig's fade=True) drawn see-through (ModSkel_DrawFadeEx, `alpha` 0-255), segment 6 at its buffer: a body
 *   fading out of a streamed look. False when it isn't set up. Compiled only with MODSKEL_FADE.
 * And ModLook_Destroy(looks, n) from Destroy: every buffer freed now (a DMA still writing waited out first).
 *
 * Everything runs from the actor's update and draw: a time stop freezes the streams' polls and the animations with it.
 */

#define MODLOOK_MAX 8

typedef struct ModLook {
    ModObjStream stream;
    ModSkel* skel;                 // Its skeleton (the actor's own), NULL for none
    FlexSkeletonHeader* skeleton;  // In its object (segment 6)
    AnimationHeader* anim;         // Its first animation (segment 6), looping
    Vec3s* joints;                 // The actor's own joint and morph tables, `limbs` long
    Vec3s* morphs;
    s16 objectId;                  // OBJECT_MOD_*
    s16 limbs;
    s16 wait;                      // Frames it's been wanted and not in
    u8 ready;                      // Its object's in
    u8 skelReady;                  // Its skeleton's set up on it
    u8 drawn;                      // Drawn since the last ModLook_Update (its buffer may be read by the RCP)
} ModLook;

#endif
