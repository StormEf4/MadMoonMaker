/*
 * The mod's own scenes (src/mod_scenes.def) in the game's scene and entrance tables, after the game's own lines so that
 * no id of the game's moves (docs/how-it-works.md, "Scenes of the mod's own").
 *
 * No include guard: the patch includes this file in three places, one for each table, and each place is told apart by
 * what is defined there:
 * - at the end of include/tables/scene_table.h, where DEFINE_SCENE is defined: each scene's line as the game's own
 *   (the SceneId enum, gSceneTable and the segment names it declares, the restrictions in z_parameter.c and the cycle
 *   flags kept in z_sram_NES.c);
 * - at the end of sSceneEntranceTable (src/code/z_scene_table.c), where SCENE_ENTRANCE is defined: each scene's row,
 *   naming its spawns' list (<name>EntranceTable, written by tools/gen_scenes.py into
 *   src/code/mod_scene_entrances.inc.c, which the same file includes just above the table);
 * - before ENTR_SCENE_MAX in the EntranceSceneId enum (include/z64scene.h), where neither is: each entrance scene.
 * The enum and the entrance table are in the same order, the list's, so ENTR_SCENE_MOD_X is the row naming X's spawns.
 */

#if defined(DEFINE_SCENE)
#include "mod_scene_titles.h"
// The line as it is: its arguments reach DEFINE_SCENE as written, not expanded first (a cycle flags' macro expands to
// a list with commas in it, which a macro passing it on would split)
#define DEFINE_MOD_SCENE DEFINE_SCENE
#elif defined(SCENE_ENTRANCE)
#define DEFINE_MOD_SCENE(name, _enumValue, _textId, _drawConfig, _restrictionFlags, _persistentCycleFlags) \
    SCENE_ENTRANCE(name##EntranceTable, #name),
#else
// Its entrance scene is named after its scene: SCENE_MOD_X's is ENTR_SCENE_MOD_X
#define DEFINE_MOD_SCENE(_name, enumValue, _textId, _drawConfig, _restrictionFlags, _persistentCycleFlags) \
    ENTR_##enumValue,
#endif

#include "mod_scenes.def"

#undef DEFINE_MOD_SCENE
