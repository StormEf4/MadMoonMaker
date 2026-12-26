// The mod's data files (src/static/), in the ROM only: no segment address, never loaded whole. The code reads a piece
// of one at a time (DmaMgr_RequestSync from the segment's ROM start, at a symbol's offset in it), so they're stored
// uncompressed (no `compress`: the game's DMA can only read a compressed file whole). spec/spec includes this file at
// its very end, after the actor overlays, so no vanilla file moves; setup.sh copies it into the decomp's spec/.

// The pouch items' icons and pause menu names (src/static/mod_item_static.c), for the item registry (z_mod_item.c)
beginseg
    name "mod_item_static"
    include "$(BUILD_DIR)/src/static/mod_item_static.o"
endseg

// The quest log's notice (src/static/mod_quest_static.c), for the quest log (z_mod_quest.c)
beginseg
    name "mod_quest_static"
    include "$(BUILD_DIR)/src/static/mod_quest_static.o"
endseg

// The bosses' and items' title cards (src/static/mod_title_static.c), for the boss kit's title card and bar name
// (z_mod_boss_show.c)
beginseg
    name "mod_title_static"
    include "$(BUILD_DIR)/src/static/mod_title_static.o"
endseg

// The HUD's control hints (src/static/mod_hint_static.c), for the HUD's cache (z_mod_hud.c: ModHud_Hint)
beginseg
    name "mod_hint_static"
    include "$(BUILD_DIR)/src/static/mod_hint_static.o"
endseg

// The fill table (src/static/mod_foreign_static.c, written by tools/foreign.py): how the patcher rebuilds each piece of
// another game from the player's own ROMs, and the marks it writes, which the fill's registry reads (z_mod_foreign.c).
// The patcher finds it by its magic in the ROM's uncompressed files (tools/fillkit.py)
beginseg
    name "mod_foreign_static"
    include "$(BUILD_DIR)/src/static/mod_foreign_static.o"
endseg
