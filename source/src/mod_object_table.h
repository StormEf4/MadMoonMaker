/*
 * The mod's own objects (src/mod_objects.def) in the game's object table, after the game's own lines so that no id of
 * the game's moves (docs/how-it-works.md, "Imported models, and objects of the mod's own").
 *
 * No include guard: the patch includes this file at the end of include/tables/object_table.h, which the game includes
 * twice over with DEFINE_OBJECT defined differently each time (the ObjectId enum in z64object.h; the segments'
 * declarations and gObjectTable's ROM_FILE entries in src/code/object_table.c): each line is a DEFINE_OBJECT there, so
 * OBJECT_MOD_<NAME> follows the game's last object and its file is the segment of its name.
 */

#define DEFINE_MOD_OBJECT(name, enumValue) DEFINE_OBJECT(name, enumValue)

#include "mod_objects.def"

#undef DEFINE_MOD_OBJECT
