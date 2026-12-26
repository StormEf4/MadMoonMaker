"""
The runtime's puzzles and dungeons (maker/README.md, "Puzzles and dungeons"): En_Maker_Event, a dungeon's logic whose
condition and effect are its record (MOD_MAKER_TABLE_EVENTS), started by the kit's new-actor (--kind event: its row in
every list the kit has) and its code the runtime's own (maker/runtime/src/overlays/actors/ovl_En_Maker_Event/). The
game's own puzzle pieces and enemies need no code: makerkit's puzzles part (maker/makerkit/parts/puzzles.py) writes
them into a project's rooms by name, their params from the numbers below, read from the build's own headers. The
small keys are the game's own too, counted in a maker scene on a dungeon index the game never counts keys on: the code
segment's module maker_keys (maker/runtime/src/code/z_mod_maker_keys.c, mod_maker_keys.h) points gSaveContext.mapIndex
at it as the scene is entered and shows the key counter there.
"""

# The row tools/kit.py new-module wrote for maker_keys (taken out), and the runtime's: above the HUD's row, which draws
# what the rows before it asked for (its counter's icon and number)
ROW_NEW_MODULE = (r'(?:    // [^\n]*\n)+    MOD_MODULE\("maker_keys"\)\n        MODHOOK_AT\(onSceneStart, '
                  r'ModMakerKeys_OnSceneStart\), MODHOOK_AT\(onCycleReset, ModMakerKeys_OnCycleReset\),\n        '
                  r'MODHOOK_AT\(frameWorld, ModMakerKeys_UpdateWorld\),\n')
ROW = ("    // The Zelda maker's small keys (mod_maker_keys.h): a maker scene's keys counted on its dungeon index (mapIndex\n"
       "    // pointed at it before the scene's doors and chests are spawned), and its key counter asked for above the\n"
       "    // HUD's row, which draws it\n"
       "    MOD_MODULE(\"maker_keys\")\n"
       "        MODHOOK_AT(onSceneStart, ModMakerKeys_OnSceneStart), MODHOOK_AT(drawHud, ModMakerKeys_DrawHud),\n")


def commands(kit):
    kit.kit("new-actor", "En_Maker_Event", "--kind", "event", "--manual-by-kit", "part", "--about",
            "the Zelda maker's event: a dungeon's logic (when its flags, a room's clear or Link in a box hold, a flag "
            "set or cleared, with a chime and a look), read from its record in the maker's pool")
    kit.kit("new-module", "maker_keys", "--about", "the Zelda maker's small keys: a maker scene's own count, and its "
            "counter")


def edits(kit):
    kit.sub("src/code/z_mod_hooks.c", ROW_NEW_MODULE, "")
    kit.sub("src/code/z_mod_hooks.c", r'^((?: *//[^\n]*\n)*) *MOD_MODULE\("hud"\)', lambda m: ROW + m.group(0))


# The game's actors' headers, for the numbers makerkit's catalog builds their params from
GAME_HEADERS = [
    "overlays/actors/ovl_En_Box/z_en_box.h",
    "overlays/actors/ovl_Obj_Switch/z_obj_switch.h",
    "overlays/actors/ovl_Obj_Syokudai/z_obj_syokudai.h",
    "overlays/actors/ovl_Obj_Kibako2/z_obj_kibako2.h",
    "overlays/actors/ovl_En_Firefly/z_en_firefly.h",
    "overlays/actors/ovl_En_Slime/z_en_slime.h",
    "overlays/actors/ovl_En_Dekubaba/z_en_dekubaba.h",
    "overlays/actors/ovl_En_Karebaba/z_en_karebaba.h",
    "overlays/actors/ovl_En_Crow/z_en_crow.h",
    "overlays/actors/ovl_Door_Shutter/z_door_shutter.h",
    "overlays/actors/ovl_En_Door/z_en_door.h",
    "z_en_item00.h",
]

# What a chest may hold, by the game's get-item name (GetItemId, z64item.h): what a chest of the game's gives anywhere,
# never what the game ties to its own dungeons (small and boss keys, maps, compasses, stray fairies) or its story
CHEST_ITEMS = [
    "GI_RUPEE_GREEN", "GI_RUPEE_BLUE", "GI_RUPEE_10", "GI_RUPEE_RED", "GI_RUPEE_PURPLE", "GI_RUPEE_SILVER",
    "GI_RUPEE_HUGE", "GI_RECOVERY_HEART", "GI_HEART_PIECE", "GI_HEART_CONTAINER", "GI_MAGIC_JAR_SMALL",
    "GI_MAGIC_JAR_BIG", "GI_BOMBS_5", "GI_BOMBS_10", "GI_BOMBS_20", "GI_BOMBS_30", "GI_DEKU_STICKS_1", "GI_BOMBCHUS_5",
    "GI_BOMBCHUS_10", "GI_BOMBCHUS_20", "GI_ARROWS_10", "GI_ARROWS_30", "GI_ARROWS_40", "GI_ARROWS_50",
    "GI_DEKU_NUTS_5", "GI_DEKU_NUTS_10", "GI_BOMB_BAG_20", "GI_QUIVER_30", "GI_WALLET_ADULT", "GI_SHIELD_HERO",
    "GI_SHIELD_MIRROR", "GI_MAGIC_BEANS", "GI_POWDER_KEG", "GI_HOOKSHOT", "GI_LENS_OF_TRUTH", "GI_PICTOGRAPH_BOX",
    "GI_ARROW_FIRE", "GI_ARROW_ICE", "GI_ARROW_LIGHT", "GI_BOTTLE", "GI_POTION_RED_BOTTLE", "GI_MASK_DEKU",
    "GI_MASK_GORON", "GI_MASK_ZORA", "GI_MASK_CAPTAIN", "GI_MASK_GIANT", "GI_MASK_ALL_NIGHT", "GI_MASK_BUNNY",
]
# What only a chest in a room of the project's own scenes may hold: the keys, counted on the scene's own dungeon index
# (mod_maker_keys.h). In a room of the game's, mapIndex is the game's (or none), so a key there would count on another
KEY_ITEMS = ["GI_KEY_SMALL", "GI_KEY_BOSS"]

# The game's enumerations the catalog reads (each a name of its actor's header)
GAME_VALUES = [
    "ENBOX_TYPE_BIG", "ENBOX_TYPE_SMALL", "ENBOX_TYPE_BIG_SWITCH_FLAG", "ENBOX_TYPE_SMALL_SWITCH_FLAG",
    "ENBOX_TYPE_BIG_SWITCH_FLAG_FALL", "ENBOX_TYPE_SMALL_SWITCH_FLAG_FALL", "ENBOX_TYPE_BIG_ROOM_CLEAR",
    "ENBOX_TYPE_SMALL_ROOM_CLEAR",
    "OBJSWITCH_TYPE_FLOOR", "OBJSWITCH_TYPE_FLOOR_LARGE", "OBJSWITCH_TYPE_CRYSTAL", "OBJSWITCH_SUBTYPE_ONCE",
    "OBJSWITCH_SUBTYPE_TOGGLE", "OBJSWITCH_SUBTYPE_RESET",
    "OBJ_SYOKUDAI_TYPE_SWITCH_CAUSES_FLAME", "OBJ_SYOKUDAI_TYPE_FLAME_CAUSES_SWITCH", "OBJ_SYOKUDAI_TYPE_NO_SWITCH",
    "OBJ_SYOKUDAI_SWITCH_FLAG_NONE",
    "OBJKIBAKO2_CONTENTS_COLLECTIBLE",
    "KEESE_NORMAL_FLY", "KEESE_NORMAL_PERCH", "KEESE_FIRE_FLY", "KEESE_ICE_FLY",
    "EN_SLIME_TYPE_BLUE", "EN_SLIME_TYPE_GREEN", "EN_SLIME_TYPE_YELLOW", "EN_SLIME_TYPE_RED",
    "DEKUBABA_NORMAL", "DEKUBABA_BIG", "KAREBABA_MINI", "GUAY_TYPE_NORMAL",
    "ITEM00_RUPEE_GREEN", "ITEM00_RUPEE_BLUE", "ITEM00_RUPEE_RED", "ITEM00_RUPEE_PURPLE", "ITEM00_RUPEE_HUGE",
    "ITEM00_RECOVERY_HEART", "ITEM00_HEART_PIECE", "ITEM00_MAGIC_JAR_SMALL", "ITEM00_MAGIC_JAR_BIG",
    "ITEM00_DEKU_NUTS_1", "ITEM00_DEKU_NUTS_10", "ITEM00_DEKU_STICK", "ITEM00_BOMBS_A", "ITEM00_ARROWS_10",
    "ITEM00_ARROWS_30", "ITEM00_SMALL_KEY", "ENBOX_TYPE_BIG_ORNATE",
    # A door locked by a key: its actor's kind (makerkit/scene.py's KEY_LOCKS)
    "ENDOOR_TYPE_LOCKED", "DOORSHUTTER_TYPE_4", "DOORSHUTTER_TYPE_BOSS_DOOR",
] + CHEST_ITEMS + KEY_ITEMS

# The manifest's rows (maker/runtime/manifest.py): its actor's id, its record's size, the event's fields the play test
# reads, the scene's collectible flags' place, and the game's numbers above
MANIFEST_INCLUDES = ["overlays/actors/ovl_En_Maker_Event/z_en_maker_event.h", "mod_maker_keys.h"] + GAME_HEADERS
MANIFEST = [("ACTOR_EN_MAKER_EVENT", "ACTOR_EN_MAKER_EVENT"),
            ("sizeof(ModMakerEventRec)", "sizeof(ModMakerEventRec)"),
            ("offsetof(EnMakerEvent, rec)", "offsetof(EnMakerEvent, rec)"),
            ("offsetof(EnMakerEvent, times)", "offsetof(EnMakerEvent, times)"),
            ("offsetof(EnMakerEvent, state)", "offsetof(EnMakerEvent, state)"),
            ("offsetof(EnMakerEvent, cs)", "offsetof(EnMakerEvent, cs)"),
            ("offsetof(EnBox, switchFlag)", "offsetof(EnBox, switchFlag)"),
            ("offsetof(EnBox, alpha)", "offsetof(EnBox, alpha)"),
            ("offsetof(ObjSyokudai, snuffTimer)", "offsetof(ObjSyokudai, snuffTimer)"),
            ("OBJ_SYOKUDAI_SNUFF_OUT", "OBJ_SYOKUDAI_SNUFF_OUT"),
            ("offsetof(Player, getItemId)", "offsetof(Player, getItemId)"),
            ("offsetof(Player, interactRangeActor)", "offsetof(Player, interactRangeActor)"),
            ("offsetof(PlayState, actorCtx.sceneFlags.collectible)",
             "offsetof(PlayState, actorCtx.sceneFlags.collectible)"),
            # The keys: the maker scenes' dungeon indices, where the save keeps their counts and boss keys, and the
            # counter's module's state (the play test's)
            ("MOD_MAKER_KEYS_FIRST", "MOD_MAKER_KEYS_FIRST"),
            ("offsetof(SaveContext, mapIndex)", "offsetof(SaveContext, mapIndex)"),
            ("offsetof(SaveContext, save.saveInfo.inventory.dungeonKeys)",
             "offsetof(SaveContext, save.saveInfo.inventory.dungeonKeys)"),
            ("offsetof(SaveContext, save.saveInfo.inventory.dungeonItems)",
             "offsetof(SaveContext, save.saveInfo.inventory.dungeonItems)"),
            ("DUNGEON_BOSS_KEY", "DUNGEON_BOSS_KEY"),
            ("offsetof(ModMakerKeysState, index)", "offsetof(ModMakerKeysState, index)"),
            ("offsetof(ModMakerKeysState, locks)", "offsetof(ModMakerKeysState, locks)"),
            ("offsetof(ModMakerKeysState, shown)", "offsetof(ModMakerKeysState, shown)"),
            ("offsetof(ModMakerKeysState, frame)", "offsetof(ModMakerKeysState, frame)"),
            # A torch lit by fire (the play test's Deku Stick): what Link holds, and his stick's flame
            ("offsetof(Player, heldItemAction)", "offsetof(Player, heldItemAction)"),
            ("offsetof(Player, unk_B28)", "offsetof(Player, unk_B28)"),
            ("offsetof(Player, meleeWeaponInfo[0].tip)", "offsetof(Player, meleeWeaponInfo[0].tip)"),
            ("PLAYER_IA_DEKU_STICK", "PLAYER_IA_DEKU_STICK"), ("ITEM_DEKU_STICK", "ITEM_DEKU_STICK"),
            ("SLOT_DEKU_STICK", "SLOT_DEKU_STICK"),
            ("OBJ_SYOKUDAI_STICK_IGNITION_HEIGHT", "OBJ_SYOKUDAI_STICK_IGNITION_HEIGHT")] + \
    [(f"EN_MAKER_EVENT_{k}", f"EN_MAKER_EVENT_{k}") for k in (
        "WHEN_FLAGS", "WHEN_CLEARED", "WHEN_INSIDE", "ACT_NONE", "ACT_SET", "ACT_CLEAR", "FLAGS_MAX", "LOOK_MIN",
        "LOOK_MAX", "STATE_WAIT", "STATE_LOOK", "STATE_DONE")] + \
    [(k, k) for k in GAME_VALUES]

# The play test's puzzles route (tools/playtest/route_parts/maker_puzzles.py: maker/projects/puzzles.json's)
ROUTE_PARTS = ["maker_puzzles.py"]
