#!/usr/bin/env python3
"""
The game by name, for the play test (docs/how-it-works.md, "The play test"): the build's symbols, read from its ELF
(decomp/build/n64-us/mm-n64-us.elf, linked with every symbol), the game's structures at the offsets of LAYOUT, and what
the route asks of them: which game state is running, the scene, the room, Link, the actors, the text box, the file
select's menus, a crash, and the memory left. Nothing is read but RDRAM, the ELF's symbol table and the mod's own lists.

LAYOUT is every offset and number the harness uses, each with the C expression it is in the game's headers. check.sh
compiles those expressions with IDO against the decomp (--layout-c, then --check-layout on the object) and fails on any
difference, so a header that changes can't leave the harness reading the wrong field.

Usage: mm.py --layout-c FILE [--trial MOD]   writes the C file of LAYOUT's expressions (and the trial's scene numbers
                                             and its enemy's actor id)
       mm.py --check-layout OBJECT [--trial MOD]   compares the compiled numbers with LAYOUT (and the trial's parse)
"""

import bisect
import importlib.util
import math
import re
import struct
import sys
from pathlib import Path

MOD = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------------------------------------------------
# The layout: (name, C expression in the game's headers, its value). A name with a dot is an offset in a structure, the
# rest are numbers (enums, macros, sizes)

LAYOUT_INCLUDES = [
    "global.h",
    "fault.h",
    "kaleido_manager.h",
    "libc64/os_malloc.h",
    "z64actor_dlftbls.h",
    "z64effect_ss.h",
    "overlays/gamestates/ovl_file_choose/z_file_select.h",
    "overlays/actors/ovl_En_Door/z_en_door.h",
    "mod_place.h",
    "mod_quest.h",
    "mod_hold.h",
    # Memory (tools/mod_memory.py, and the memory route's moments)
    "buffers.h",
    "sys_cfb.h",
    "mod_boss_spawn.h",
    "mod_item.h",
    "mod_anim.h",
    # The boss kit (its cutscenes' and show's types, which the headers below use)
    "mod_boss.h",
    # A vehicle's body (ModVehicleBody)
    "mod_vehicle.h",
]

LAYOUT = [
    # The game state (include/z64game.h): the running one is the system heap's block whose main is one of the mains
    ("GameState.main", "offsetof(GameState, main)", 0x4),
    ("GameState.frames", "offsetof(GameState, frames)", 0x9C),
    # (Its update rate: SkelAnime_Update moves an actor's animation playSpeed times framerateDivisor / 3 frames each
    # game frame)
    ("GameState.framerateDivisor", "offsetof(GameState, framerateDivisor)", 0xA2),
    ("GAMESTATE_MAP_SELECT", "GAMESTATE_MAP_SELECT", 1),
    ("GAMESTATE_CONSOLE_LOGO", "GAMESTATE_CONSOLE_LOGO", 2),
    ("GAMESTATE_TITLE_SETUP", "GAMESTATE_TITLE_SETUP", 4),
    ("GAMESTATE_FILE_SELECT", "GAMESTATE_FILE_SELECT", 5),
    ("GAMESTATE_DAYTELOP", "GAMESTATE_DAYTELOP", 6),
    ("GameStateOverlay.loadedRamAddr", "offsetof(GameStateOverlay, loadedRamAddr)", 0x0),
    ("GameStateOverlay.vramStart", "offsetof(GameStateOverlay, vramStart)", 0xC),
    ("sizeof(GameStateOverlay)", "sizeof(GameStateOverlay)", 0x30),
    # Play (include/z64play.h)
    ("PlayState.sceneId", "offsetof(PlayState, sceneId)", 0xA4),
    ("PlayState.cameraPtrs", "offsetof(PlayState, cameraPtrs)", 0x800),
    ("PlayState.activeCamId", "offsetof(PlayState, activeCamId)", 0x810),
    ("PlayState.actorCtx", "offsetof(PlayState, actorCtx)", 0x1CA0),
    ("PlayState.csCtx.state", "offsetof(PlayState, csCtx.state)", 0x1F2C),
    ("PlayState.msgCtx.currentTextId", "offsetof(PlayState, msgCtx.currentTextId)", 0x1680C),
    ("PlayState.msgCtx.msgMode", "offsetof(PlayState, msgCtx.msgMode)", 0x1682A),
    ("PlayState.pauseCtx.state", "offsetof(PlayState, pauseCtx.state)", 0x16F1C),
    ("PlayState.objectCtx", "offsetof(PlayState, objectCtx)", 0x17D88),
    ("PlayState.roomCtx.curRoom.num", "offsetof(PlayState, roomCtx.curRoom.num)", 0x186E0),
    ("PlayState.gameplayFrames", "offsetof(PlayState, gameplayFrames)", 0x18840),
    ("PlayState.transitionTrigger", "offsetof(PlayState, transitionTrigger)", 0x18875),
    ("PlayState.nextEntrance", "offsetof(PlayState, nextEntrance)", 0x1887A),
    ("PlayState.transitionType", "offsetof(PlayState, transitionType)", 0x1887F),
    ("PlayState.transitionMode", "offsetof(PlayState, transitionMode)", 0x18B4A),
    ("TRANS_TRIGGER_START", "TRANS_TRIGGER_START", 20),
    ("TRANS_TYPE_FADE_BLACK", "TRANS_TYPE_FADE_BLACK", 2),
    # (The rendered pass's lag: a warp's fade to black, its strength frame by frame against the picture read back)
    ("PlayState.transitionCtx.fbdemoType", "offsetof(PlayState, transitionCtx.fbdemoType)", 0x18BF2),
    ("PlayState.transitionCtx.instanceData.fade.color.a",
     "offsetof(PlayState, transitionCtx.instanceData.fade.color.a)", 0x18BFF),
    ("FBDEMO_FADE", "FBDEMO_FADE", 0),
    ("TRANS_MODE_OFF", "TRANS_MODE_OFF", 0),
    ("MSGMODE_NONE", "MSGMODE_NONE", 0),
    ("MSGMODE_SCENE_TITLE_CARD_FADE_IN_BACKGROUND", "MSGMODE_SCENE_TITLE_CARD_FADE_IN_BACKGROUND", 0x45),
    ("MSGMODE_SCENE_TITLE_CARD_FADE_OUT_BACKGROUND", "MSGMODE_SCENE_TITLE_CARD_FADE_OUT_BACKGROUND", 0x49),
    ("PAUSE_STATE_OFF", "PAUSE_STATE_OFF", 0),
    ("CS_STATE_IDLE", "CS_STATE_IDLE", 0),
    ("Camera.inputDir.y", "offsetof(Camera, inputDir.y)", 0x136),
    # Actors (include/z64actor.h, z64player.h)
    ("ActorContext.totalLoadedActors", "offsetof(ActorContext, totalLoadedActors)", 0xE),
    ("ActorContext.actorLists", "offsetof(ActorContext, actorLists)", 0x10),
    ("ActorContext.sceneFlags.switches", "offsetof(ActorContext, sceneFlags.switches)", 0x1B8),
    ("sizeof(ActorListEntry)", "sizeof(ActorListEntry)", 0xC),
    ("ActorListEntry.first", "offsetof(ActorListEntry, first)", 0x4),
    ("Actor.id", "offsetof(Actor, id)", 0x0),
    ("Actor.category", "offsetof(Actor, category)", 0x2),
    ("Actor.room", "offsetof(Actor, room)", 0x3),
    ("Actor.params", "offsetof(Actor, params)", 0x1C),
    ("Actor.home.rot.z", "offsetof(Actor, home.rot.z)", 0x18),
    ("Actor.world.pos", "offsetof(Actor, world.pos)", 0x24),
    ("Actor.shape.rot.y", "offsetof(Actor, shape.rot.y)", 0xBE),
    ("Actor.next", "offsetof(Actor, next)", 0x12C),
    ("Player.csAction", "offsetof(Player, csAction)", 0x394),
    ("Player.transformation", "offsetof(Player, transformation)", 0x14B),
    ("Player.stateFlags1", "offsetof(Player, stateFlags1)", 0xA6C),
    # (what Link's lock-on is on, set in his own update: the actor's isLockedOn waits for its update, none in stopped time)
    ("Player.focusActor", "offsetof(Player, focusActor)", 0x730),
    # Link locked on (Z): he faces his target, so a door he's turned to with the stick never offers itself
    ("PLAYER_STATE1_Z_TARGETING", "PLAYER_STATE1_Z_TARGETING", 0x8000),
    # The door the game offers Link (A opens it): EnDoor_Idle sets both each frame he's in its reach, facing it
    ("Player.doorType", "offsetof(Player, doorType)", 0x37C),
    ("Player.doorActor", "offsetof(Player, doorActor)", 0x380),
    ("PLAYER_DOORTYPE_HANDLE", "PLAYER_DOORTYPE_HANDLE", 1),
    # A sliding door's offer (Door_Shutter: a shutter, the boss door), and a door's message instead of opening (one
    # locked by a key Link hasn't got: En_Door's, Door_Shutter's), as Player.doorType's byte holds it (it's -1)
    ("PLAYER_DOORTYPE_SLIDING", "PLAYER_DOORTYPE_SLIDING", 2),
    ("PLAYER_DOORTYPE_TALKING", "(u8)PLAYER_DOORTYPE_TALKING", 0xFF),
    ("ACTORCAT_PLAYER", "ACTORCAT_PLAYER", 2),
    ("ACTORCAT_DOOR", "ACTORCAT_DOOR", 10),
    ("ACTORCAT_MAX", "ACTORCAT_MAX", 12),
    ("PLAYER_CSACTION_NONE", "PLAYER_CSACTION_NONE", 0),
    ("ACTOR_EN_DOOR", "ACTOR_EN_DOOR", 0x5),
    ("ACTOR_EN_BOX", "ACTOR_EN_BOX", 0x6),
    ("ACTOR_OBJ_MOD_SOLID", "ACTOR_OBJ_MOD_SOLID", 0x40),
    # An enemy (6.5's step): hurt is its red colour filter (the kit's ModHealth flashes it), and its drop an EnItem00
    ("Actor.colorFilterParams", "offsetof(Actor, colorFilterParams)", 0x11A),
    ("Actor.colorFilterTimer", "offsetof(Actor, colorFilterTimer)", 0x11C),
    ("COLORFILTER_COLORFLAG_RED", "COLORFILTER_COLORFLAG_RED", 0x4000),
    # A killed actor (Actor_Kill) has no update from that frame on, but stays in its list until the next frame's
    # Actor_UpdateAll deletes it: its drop is already there by then
    ("Actor.update", "offsetof(Actor, update)", 0x138),
    ("ACTORCAT_ENEMY", "ACTORCAT_ENEMY", 5),
    ("ACTOR_EN_ITEM00", "ACTOR_EN_ITEM00", 0xE),
    # The framed door a DOOR place line puts in a room (src/code/z_mod_place.c): its params, and its exit (plus one)
    # in its x and z rotations, from MODPLACE_EXIT_FIRST
    ("ENDOOR_PARAMS_FRAMED(ENDOOR_FRAMED_FRAME)", "ENDOOR_PARAMS_FRAMED(ENDOOR_FRAMED_FRAME)", 0x380),
    ("MODPLACE_EXIT_FIRST", "MODPLACE_EXIT_FIRST", 0x40),
    # Objects (include/z64object.h)
    ("ObjectContext.spaceStart", "offsetof(ObjectContext, spaceStart)", 0x0),
    ("ObjectContext.spaceEnd", "offsetof(ObjectContext, spaceEnd)", 0x4),
    ("ObjectContext.numEntries", "offsetof(ObjectContext, numEntries)", 0x8),
    ("ObjectContext.slots", "offsetof(ObjectContext, slots)", 0xC),
    ("ObjectContext.slots.count", "sizeof(((ObjectContext*)0)->slots) / sizeof(ObjectEntry)", 35),
    ("sizeof(ObjectEntry)", "sizeof(ObjectEntry)", 0x44),
    ("ObjectEntry.segment", "offsetof(ObjectEntry, segment)", 0x4),
    ("ObjectEntry.id", "offsetof(ObjectEntry, id)", 0x0),
    # Scenes and entrances (include/tables/scene_table.h, include/z64scene.h): the mod's own scenes come after the
    # game's, in the order of src/mod_scenes.def
    ("SCENE_SPOT00", "SCENE_SPOT00", 0x08),
    ("SCENE_00KEIKOKU", "SCENE_00KEIKOKU", 0x2D),
    ("SCENE_TOWN", "SCENE_TOWN", 0x6C),
    ("SCENE_ICHIBA", "SCENE_ICHIBA", 0x6D),
    ("SCENE_BACKTOWN", "SCENE_BACKTOWN", 0x6E),
    ("SCENE_CLOCKTOWER", "SCENE_CLOCKTOWER", 0x6F),
    ("SCENE_ALLEY", "SCENE_ALLEY", 0x70),
    ("first mod scene", "SCENE_ALLEY + 1", 0x71),
    ("ENTR_SCENE_TERMINA_FIELD", "ENTR_SCENE_TERMINA_FIELD", 0x2A),
    ("ENTR_SCENE_EAST_CLOCK_TOWN", "ENTR_SCENE_EAST_CLOCK_TOWN", 0x69),
    ("ENTR_SCENE_WEST_CLOCK_TOWN", "ENTR_SCENE_WEST_CLOCK_TOWN", 0x6A),
    ("ENTR_SCENE_NORTH_CLOCK_TOWN", "ENTR_SCENE_NORTH_CLOCK_TOWN", 0x6B),
    ("ENTR_SCENE_SOUTH_CLOCK_TOWN", "ENTR_SCENE_SOUTH_CLOCK_TOWN", 0x6C),
    ("first mod entrance scene", "ENTR_SCENE_LAUNDRY_POOL + 1", 0x6E),
    ("ENTRANCE(SOUTH_CLOCK_TOWN, 0)", "ENTRANCE(SOUTH_CLOCK_TOWN, 0)", 0xD800),
    # The file select (src/overlays/gamestates/ovl_file_choose/z_file_select.h)
    ("FileSelectState.newf", "offsetof(FileSelectState, newf)", 0x243F4),
    ("FileSelectState.buttonIndex", "offsetof(FileSelectState, buttonIndex)", 0x24480),
    ("FileSelectState.confirmButtonIndex", "offsetof(FileSelectState, confirmButtonIndex)", 0x24482),
    ("FileSelectState.menuMode", "offsetof(FileSelectState, menuMode)", 0x24484),
    ("FileSelectState.configMode", "offsetof(FileSelectState, configMode)", 0x24486),
    ("FileSelectState.selectMode", "offsetof(FileSelectState, selectMode)", 0x2448C),
    ("FileSelectState.kbdButton", "offsetof(FileSelectState, kbdButton)", 0x24510),
    ("FileSelectState.kbdX", "offsetof(FileSelectState, kbdX)", 0x24518),
    ("FileSelectState.kbdY", "offsetof(FileSelectState, kbdY)", 0x2451A),
    ("FileSelectState.newFileNameCharCount", "offsetof(FileSelectState, newFileNameCharCount)", 0x2451C),
    ("FS_MENU_MODE_CONFIG", "FS_MENU_MODE_CONFIG", 1),
    ("FS_MENU_MODE_SELECT", "FS_MENU_MODE_SELECT", 2),
    ("CM_MAIN_MENU", "CM_MAIN_MENU", 0x02),
    ("CM_ROTATE_TO_NAME_ENTRY", "CM_ROTATE_TO_NAME_ENTRY", 0x22),
    ("CM_START_NAME_ENTRY", "CM_START_NAME_ENTRY", 0x23),
    ("CM_NAME_ENTRY", "CM_NAME_ENTRY", 0x24),
    # The Options page (the developer kit's row on it: src/code/z_mod_dev.c), and the main menu's buttons
    ("CM_OPTIONS_MENU", "CM_OPTIONS_MENU", 0x29),
    ("FS_BTN_MAIN_FILE_1", "FS_BTN_MAIN_FILE_1", 0),
    ("FS_BTN_MAIN_OPTIONS", "FS_BTN_MAIN_OPTIONS", 5),
    ("SM_CONFIRM_FILE", "SM_CONFIRM_FILE", 3),
    ("SM_FADE_OUT", "SM_FADE_OUT", 6),
    ("FS_BTN_CONFIRM_YES", "FS_BTN_CONFIRM_YES", 0),
    ("FS_KBD_BTN_END", "FS_KBD_BTN_END", 4),
    # The save (include/z64save.h, src/mod_save.h)
    ("SaveContext.save.entrance", "offsetof(SaveContext, save.entrance)", 0x0),
    ("SaveContext.save.day", "offsetof(SaveContext, save.day)", 0x18),
    ("SaveContext.save.time", "offsetof(SaveContext, save.time)", 0xC),
    ("SaveContext.save.saveInfo.weekEventReg", "offsetof(SaveContext, save.saveInfo.weekEventReg)", 0xEF8),
    # (the scenes whose map Link has: Inventory_IsMapVisible's bits, a u32 a 32 scenes)
    ("SaveContext.save.saveInfo.scenesVisible", "offsetof(SaveContext, save.saveInfo.scenesVisible)", 0xEA4),
    ("SaveContext.save.saveInfo.modSave.placeFlags", "offsetof(SaveContext, save.saveInfo.modSave.placeFlags)", 0xE31),
    ("SaveContext.save.saveInfo.modSave.pouchFlags", "offsetof(SaveContext, save.saveInfo.modSave.pouchFlags)", 0xE49),
    ("SaveContext.fileNum", "offsetof(SaveContext, fileNum)", 0x3CA0),
    ("SaveContext.gameMode", "offsetof(SaveContext, gameMode)", 0x3CA8),
    # (the options screen's Z targeting: 0 Switch, 1 Hold; Player_UpdateZTargeting reads it at each Z press)
    ("SaveContext.options.zTargetSetting", "offsetof(SaveContext, options.zTargetSetting)", 0x3F45),
    ("GAMEMODE_NORMAL", "GAMEMODE_NORMAL", 0),
    # The heaps (include/libc64/os_malloc.h): the system heap (malloc_arena) and the actors' (sZeldaArena). (Not
    # allocFailures: the US build never counts a failed allocation, __osMalloc.c's CHECK_ALLOC_FAILURE being empty for
    # N64_US, so the largest free block is what tells of one coming)
    ("Arena.head", "offsetof(Arena, head)", 0x0),
    ("Arena.isInit", "offsetof(Arena, isInit)", 0x21),
    ("ArenaNode.magic", "offsetof(ArenaNode, magic)", 0x0),
    ("ArenaNode.isFree", "offsetof(ArenaNode, isFree)", 0x2),
    ("ArenaNode.size", "offsetof(ArenaNode, size)", 0x4),
    ("ArenaNode.next", "offsetof(ArenaNode, next)", 0x8),
    ("ArenaNode.prev", "offsetof(ArenaNode, prev)", 0xC),
    ("sizeof(ArenaNode)", "sizeof(ArenaNode)", 0x10),
    # Memory (tools/mod_memory.py): the sizes the game shares its RAM out by. The system heap ends at the framebuffers;
    # before play's arena it keeps the register editor, the depth and work buffers, the RSP's output and the play
    # state; play's arena gives every scene a save buffer, soft sprites, the day's textures and the C buttons' icons
    ("FRAMEBUFFERS_START_ADDR", "FRAMEBUFFERS_START_ADDR", 0x80780000),
    ("sizeof(RegEditor)", "sizeof(RegEditor)", 0x15D4),
    ("sizeof(*gZBufferLoRes)", "sizeof(*gZBufferLoRes)", 0x25800),
    ("sizeof(*gWorkBufferLoRes)", "sizeof(*gWorkBufferLoRes)", 0x25800),
    ("sizeof(*gGfxSPTaskOutputBufferLoRes)", "sizeof(*gGfxSPTaskOutputBufferLoRes)", 0x18000),
    ("sizeof(PlayState)", "sizeof(PlayState)", 0x19258),
    ("sizeof(EffectSs)", "sizeof(EffectSs)", 0x60),
    ("SAVE_BUFFER_SIZE", "SAVE_BUFFER_SIZE", 0x4000),
    ("DO_ACTION_OFFSET_DAY_NUMBER + WEEK_STATIC_TEX_SIZE", "DO_ACTION_OFFSET_DAY_NUMBER + WEEK_STATIC_TEX_SIZE", 0xC90),
    ("ICON_ITEM_TEX_SIZE", "ICON_ITEM_TEX_SIZE", 0x1000),
    ("MOD_ITEM_ICONS", "MOD_ITEM_ICONS", 8),
    # The sweep's and the memory route's scenes and clocks, a boss save line's keep, the ocarina's modes and its last
    # song, and the C buttons' items and slots
    ("SCENE_MILK_BAR", "SCENE_MILK_BAR", 0x15),
    ("SCENE_30GYOSON", "SCENE_30GYOSON", 0x37),
    ("CLOCK_TIME(12, 0)", "CLOCK_TIME(12, 0)", 0x8000),
    ("CLOCK_TIME(22, 0)", "CLOCK_TIME(22, 0)", 0xEAAA),
    ("MODBOSS_KEEP_CYCLE", "MODBOSS_KEEP_CYCLE", 1),
    ("PlayState.msgCtx.ocarinaMode", "offsetof(PlayState, msgCtx.ocarinaMode)", 0x16932),
    ("PlayState.msgCtx.lastPlayedSong", "offsetof(PlayState, msgCtx.lastPlayedSong)", 0x16936),
    ("OCARINA_MODE_EVENT", "OCARINA_MODE_EVENT", 3),
    ("SaveContext.save.saveInfo.equips.buttonItems", "offsetof(SaveContext, save.saveInfo.equips.buttonItems)", 0x4C),
    ("SaveContext.save.saveInfo.equips.cButtonSlots", "offsetof(SaveContext, save.saveInfo.equips.cButtonSlots)",
     0x5C),
    ("EQUIP_SLOT_C_LEFT", "EQUIP_SLOT_C_LEFT", 1),
    ("PlayState.roomCtx.prevRoom.num", "offsetof(PlayState, roomCtx.prevRoom.num)", 0x186F4),
    ("PlayState.roomCtx.status", "offsetof(PlayState, roomCtx.status)", 0x18711),
    ("Player.ageProperties", "offsetof(Player, ageProperties)", 0xA68),
    ("PlayerAgeProperties.unk_0C", "offsetof(PlayerAgeProperties, unk_0C)", 0xC),
    # A crash (include/fault.h, include/PR/os_thread.h): the fault thread's faultedThread and its saved registers
    ("FaultMgr.msgId", "offsetof(FaultMgr, msgId)", 0x7CD),
    ("FaultMgr.faultedThread", "offsetof(FaultMgr, faultedThread)", 0x7D0),
    ("FaultMgr.clients", "offsetof(FaultMgr, clients)", 0x7D8),
    ("FaultClient.next", "offsetof(FaultClient, next)", 0x0),
    ("FaultClient.callback", "offsetof(FaultClient, callback)", 0x4),
    ("FaultClient.arg0", "offsetof(FaultClient, arg0)", 0x8),
    ("OSThread.id", "offsetof(OSThread, id)", 0x14),
    ("OSThread.context.sp", "offsetof(OSThread, context.sp) + 4", 0xF4),
    ("OSThread.context.ra", "offsetof(OSThread, context.ra) + 4", 0x104),
    ("OSThread.context.pc", "offsetof(OSThread, context.pc)", 0x11C),
    ("OSThread.context.cause", "offsetof(OSThread, context.cause)", 0x120),
    ("OSThread.context.badvaddr", "offsetof(OSThread, context.badvaddr)", 0x124),
    # The overlay tables, to name a crash's place in an overlay
    ("ActorOverlay.vramStart", "offsetof(ActorOverlay, vramStart)", 0x8),
    ("ActorOverlay.vramEnd", "offsetof(ActorOverlay, vramEnd)", 0xC),
    ("ActorOverlay.loadedRamAddr", "offsetof(ActorOverlay, loadedRamAddr)", 0x10),
    ("sizeof(ActorOverlay)", "sizeof(ActorOverlay)", 0x20),
    ("sizeof(KaleidoMgrOverlay)", "sizeof(KaleidoMgrOverlay)", 0x1C),
    ("sizeof(EffectSsOverlay)", "sizeof(EffectSsOverlay)", 0x1C),
    # The game's button bits (include/controller.h): every one, each the bit of tools/playtest/emu.py's BTN that the
    # harness presses (check_layout compares the two)
    ("BTN_A", "BTN_A", 0x8000),
    ("BTN_B", "BTN_B", 0x4000),
    ("BTN_Z", "BTN_Z", 0x2000),
    ("BTN_START", "BTN_START", 0x1000),
    ("BTN_DUP", "BTN_DUP", 0x0800),
    ("BTN_DDOWN", "BTN_DDOWN", 0x0400),
    ("BTN_DLEFT", "BTN_DLEFT", 0x0200),
    ("BTN_DRIGHT", "BTN_DRIGHT", 0x0100),
    ("BTN_L", "BTN_L", 0x0020),
    ("BTN_R", "BTN_R", 0x0010),
    ("BTN_CUP", "BTN_CUP", 0x0008),
    ("BTN_CDOWN", "BTN_CDOWN", 0x0004),
    ("BTN_CLEFT", "BTN_CLEFT", 0x0002),
    ("BTN_CRIGHT", "BTN_CRIGHT", 0x0001),
    # A conversation (6.3: src/mod_talk.h): a person found by its profile in the actor table, the text box's end (a
    # choice box, the game's item prompt) and its cursor, the C-left press that shows an item, and the wallet
    ("ActorOverlay.profile", "offsetof(ActorOverlay, profile)", 0x14),
    ("PlayState.msgCtx.textboxEndType", "offsetof(PlayState, msgCtx.textboxEndType)", 0x16928),
    ("PlayState.msgCtx.choiceIndex", "offsetof(PlayState, msgCtx.choiceIndex)", 0x16929),
    ("MSGMODE_TEXT_DONE", "MSGMODE_TEXT_DONE", 0x42),
    ("TEXTBOX_ENDTYPE_TWO_CHOICE", "TEXTBOX_ENDTYPE_TWO_CHOICE", 0x10),
    ("TEXTBOX_ENDTYPE_THREE_CHOICE", "TEXTBOX_ENDTYPE_THREE_CHOICE", 0x11),
    ("SaveContext.save.saveInfo.playerData.rupees", "offsetof(SaveContext, save.saveInfo.playerData.rupees)", 0x3A),
    ("SaveContext.rupeeAccumulator", "offsetof(SaveContext, rupeeAccumulator)", 0x1018),
    # Timers, minigames and the quest log (6.10): the HUD's timer the mod lends (src/code/z_mod_timer.c: the game's
    # TIMER_ID_MINIGAME_2; timerCurTimes are u64s, read by their low word), the quest log's steps and the minigames'
    # best scores (src/mod_save.h), and an actor's home (where it was placed, facing)
    ("SaveContext.timerStates", "offsetof(SaveContext, timerStates)", 0x3DD0),
    ("SaveContext.timerCurTimes", "offsetof(SaveContext, timerCurTimes)", 0x3DE0),
    ("TIMER_ID_MINIGAME_2", "TIMER_ID_MINIGAME_2", 4),
    ("SaveContext.save.saveInfo.modSave.questSteps", "offsetof(SaveContext, save.saveInfo.modSave.questSteps)", 0xE5C),
    ("SaveContext.save.saveInfo.modSave.gameBest", "offsetof(SaveContext, save.saveInfo.modSave.gameBest)", 0xE64),
    # The journal's box with no quest under way (ModQuest_ShowJournal), and where the mod's items' ids and pouch slots
    # start (a pouch item's C slot is its line's place past MOD_POUCH_SLOT_FIRST: the trial's journal's)
    ("MOD_QUEST_TEXT_NONE", "MOD_QUEST_TEXT_NONE", 0x3EF0),
    ("MOD_ITEM_ID_FIRST", "MOD_ITEM_ID_FIRST", 0xD0),
    ("MOD_POUCH_SLOT_FIRST", "MOD_POUCH_SLOT_FIRST", 48),
    ("Actor.home.pos", "offsetof(Actor, home.pos)", 0x8),
    ("Actor.home.rot.y", "offsetof(Actor, home.rot.y)", 0x16),
    # A skeleton of the mod's (6.7, src/mod_anim.h): its ModSkel right after the actor's Actor (the template keeps it
    # there, as the game's actors keep their SkelAnime), and the game's SkelAnime in it (include/z64animation.h)
    ("sizeof(Actor)", "sizeof(Actor)", 0x144),
    ("ModSkel.skelAnime", "offsetof(ModSkel, skelAnime)", 0x0),
    ("SkelAnime.limbCount", "offsetof(SkelAnime, limbCount)", 0x0),
    ("SkelAnime.mode", "offsetof(SkelAnime, mode)", 0x1),
    ("SkelAnime.dListCount", "offsetof(SkelAnime, dListCount)", 0x2),
    ("SkelAnime.skeleton", "offsetof(SkelAnime, skeleton)", 0x4),
    ("SkelAnime.animation", "offsetof(SkelAnime, animation)", 0x8),
    ("SkelAnime.endFrame", "offsetof(SkelAnime, endFrame)", 0x10),
    ("SkelAnime.animLength", "offsetof(SkelAnime, animLength)", 0x14),
    ("SkelAnime.curFrame", "offsetof(SkelAnime, curFrame)", 0x18),
    ("SkelAnime.playSpeed", "offsetof(SkelAnime, playSpeed)", 0x1C),
    # Its joints as SkelAnime_GetFrameData filled them (the table the actor keeps: limbCount Vec3s, the root's place
    # first), its blend out of the last pose (0 once it's over), and the kit's head turn and its limb
    ("SkelAnime.jointTable", "offsetof(SkelAnime, jointTable)", 0x20),
    ("SkelAnime.morphWeight", "offsetof(SkelAnime, morphWeight)", 0x28),
    ("ModSkel.headRot", "offsetof(ModSkel, headRot)", 0x44),
    ("ModSkel.headLimb", "offsetof(ModSkel, headLimb)", 0x4A),
    ("ModSkel.turns", "offsetof(ModSkel, turns)", 0x4C),
    ("ModSkel.turnCount", "offsetof(ModSkel, turnCount)", 0x50),
    ("sizeof(ModSkelTurn)", "sizeof(ModSkelTurn)", 0x8),
    ("ModSkelTurn.limb", "offsetof(ModSkelTurn, limb)", 0x0),
    ("ModSkelTurn.rot", "offsetof(ModSkelTurn, rot)", 0x2),
    ("Actor.yawTowardsPlayer", "offsetof(Actor, yawTowardsPlayer)", 0x92),
    ("ANIMMODE_ONCE", "ANIMMODE_ONCE", 2),
    # People's hours and shops (6.4: src/mod_schedule.h, src/mod_shop.h): an actor drawn or away (a person its hours
    # hide has no draw), where it was placed, facing (its schedule's paths are from there), the bottles a red potion
    # bought goes in, and the hours the trial's shopkeeper is looked at in (its template's lines: 6:00 home, 12:00 to
    # 18:00 its walk, its evening spot until midnight)
    ("Actor.draw", "offsetof(Actor, draw)", 0x13C),
    ("SaveContext.save.saveInfo.inventory.items", "offsetof(SaveContext, save.saveInfo.inventory.items)", 0x70),
    ("SLOT_BOTTLE_1", "SLOT_BOTTLE_1", 0x12),
    ("BOTTLE_MAX", "BOTTLE_MAX", 6),
    ("ITEM_POTION_RED", "ITEM_POTION_RED", 0x13),
    ("CLOCK_TIME(1, 0)", "CLOCK_TIME(1, 0)", 0xAAA),
    ("CLOCK_TIME(20, 0)", "CLOCK_TIME(20, 0)", 0xD555),
    # The camera watch (every frame in play, route.py's Runner.watch_camera): the active camera's eye, where it looks
    # and its tilt (Play_SetCameraRoll's, the view's up turned by it: z_camera.c's Camera_CalcUpVec)
    ("Camera.eye", "offsetof(Camera, eye)", 0x5C),
    ("Camera.at", "offsetof(Camera, at)", 0x50),
    ("Camera.roll", "offsetof(Camera, roll)", 0x15A),
    ("Camera.fov", "offsetof(Camera, fov)", 0xFC),
    # A look's view held (--frames only: Runner.hold_view): the active camera kept from the view (CAM_STATUS_UNK3: its
    # update runs, Camera_Update's View_LookAt doesn't), the view's eye, where it looks and its up written instead
    ("Camera.status", "offsetof(Camera, status)", 0x140),
    ("CAM_STATUS_UNK3", "CAM_STATUS_UNK3", 3),
    ("CAM_STATUS_ACTIVE", "CAM_STATUS_ACTIVE", 7),
    ("PlayState.view.eye", "offsetof(PlayState, view.eye)", 0xE0),
    ("PlayState.view.at", "offsetof(PlayState, view.at)", 0xEC),
    ("PlayState.view.up", "offsetof(PlayState, view.up)", 0xF8),
    ("ModBossArena.centre", "offsetof(ModBossArena, centre)", 0x0),
    ("ModBossArena.radius", "offsetof(ModBossArena, radius)", 0xC),
    ("ModBossArena.on", "offsetof(ModBossArena, on)", 0x14),
    ("Actor.prevPos", "offsetof(Actor, prevPos)", 0x108),
    ("SaveContext.save.saveInfo.playerData.health", "offsetof(SaveContext, save.saveInfo.playerData.health)", 0x36),
    ("Actor.parent", "offsetof(Actor, parent)", 0x120),
    ("Actor.bgCheckFlags", "offsetof(Actor, bgCheckFlags)", 0x90),
    ("BGCHECKFLAG_GROUND", "BGCHECKFLAG_GROUND", 1),
    ("BGCHECKFLAG_WALL", "BGCHECKFLAG_WALL", 8),
    ("Player.stateFlags2", "offsetof(Player, stateFlags2)", 0xA70),
    ("PLAYER_STATE2_20000000", "PLAYER_STATE2_20000000", 0x20000000),
]

# How far the view draws (its far plane)
LAYOUT += [
    ("PlayState.view.zFar", "offsetof(PlayState, view.zFar)", 0xD8),
]


# The HUD's places the kit draws at, in the N64's screen (320 by 240; Runner.screen_rect reads a region of the rendered
# pass there): a quest's notice (a hint strip), a minigame's score (its counter digits), a boss's health bar
LAYOUT_INCLUDES += ["mod_hud.h", "mod_boss_show.h", "mod_game.h", ]
LAYOUT += [
    ("MODQUEST_NOTICE_X", "MODQUEST_NOTICE_X", 96),
    ("MODQUEST_NOTICE_Y", "MODQUEST_NOTICE_Y", 104),
]


# The audio heap and the sound effects (6.8; include/z64audio.h, include/audio/heap.h, include/sfx.h): the audio heap's
# pools at every look at the memory, and for a sound of the mod's own its bank's entries and sequence 0's channel and
# layer playing it. Each bank's first id of the mod's is its last of the game's plus one (src/mod_sfx_bank.h)
LAYOUT_INCLUDES += ["z64audio.h", "audio/heap.h", "audio/load.h", "sequence.h"]
LAYOUT += [
    ("AudioContext.sampleDmaCount", "offsetof(AudioContext, sampleDmaCount)", 0x2640),
    ("AudioContext.numNotes", "offsetof(AudioContext, numNotes)", 0x28B8),
    ("AudioContext.audioErrorFlags", "offsetof(AudioContext, audioErrorFlags)", 0x29A0),
    ("AudioContext.sessionPool", "offsetof(AudioContext, sessionPool)", 0x29C0),
    ("AudioContext.miscPool", "offsetof(AudioContext, miscPool)", 0x29F0),
    ("AudioContext.permanentPool", "offsetof(AudioContext, permanentPool)", 0x2D80),
    ("AudioContext.permanentEntries", "offsetof(AudioContext, permanentEntries)", 0x2D90),
    ("AudioContext.temporarySampleCache.pool.size", "offsetof(AudioContext, temporarySampleCache.pool.size)", 0x392C),
    ("AudioContext.fontLoadStatus", "offsetof(AudioContext, fontLoadStatus)", 0x4398),
    # (z64audio.h's comment says 0x4449: the patch widens seqLoadStatus by 0x80, as seqPlayers' 0x44E0 shows)
    ("AudioContext.resetStatus", "offsetof(AudioContext, resetStatus)", 0x44C8),
    ("AudioContext.specId", "offsetof(AudioContext, specId)", 0x44C9),
    ("AudioContext.seqPlayers", "offsetof(AudioContext, seqPlayers)", 0x44E0),
    ("AudioAllocPool.startAddr", "offsetof(AudioAllocPool, startAddr)", 0x0),
    ("AudioAllocPool.curAddr", "offsetof(AudioAllocPool, curAddr)", 0x4),
    ("AudioAllocPool.size", "offsetof(AudioAllocPool, size)", 0x8),
    ("AudioAllocPool.count", "offsetof(AudioAllocPool, count)", 0xC),
    ("AudioCacheEntry.addr", "offsetof(AudioCacheEntry, addr)", 0x0),
    ("AudioCacheEntry.size", "offsetof(AudioCacheEntry, size)", 0x4),
    ("AudioCacheEntry.tableType", "offsetof(AudioCacheEntry, tableType)", 0x8),
    ("AudioCacheEntry.id", "offsetof(AudioCacheEntry, id)", 0xA),
    ("sizeof(AudioCacheEntry)", "sizeof(AudioCacheEntry)", 0xC),
    ("FONT_TABLE", "FONT_TABLE", 1),
    ("LOAD_STATUS_PERMANENT", "LOAD_STATUS_PERMANENT", 5),
    ("sizeof(SequencePlayer)", "sizeof(SequencePlayer)", 0x160),
    ("SequencePlayer.seqData", "offsetof(SequencePlayer, seqData)", 0x18),
    # (A trace's numbers: the main music's sequence and tempo)
    ("SequencePlayer.seqId", "offsetof(SequencePlayer, seqId)", 0x4),
    ("SequencePlayer.tempo", "offsetof(SequencePlayer, tempo)", 0x8),
    ("SEQ_PLAYER_BGM_MAIN", "SEQ_PLAYER_BGM_MAIN", 0),
    ("SequencePlayer.channels", "offsetof(SequencePlayer, channels)", 0x38),
    ("SequenceChannel.layers", "offsetof(SequenceChannel, layers)", 0x54),
    ("SequenceLayer.instrument", "offsetof(SequenceLayer, instrument)", 0x58),
    ("SequenceLayer.scriptState.pc", "offsetof(SequenceLayer, scriptState.pc)", 0x64),
    ("SEQ_PLAYER_SFX", "SEQ_PLAYER_SFX", 2),
    ("SfxBankEntry.sfxId", "offsetof(SfxBankEntry, sfxId)", 0x22),
    ("SfxBankEntry.state", "offsetof(SfxBankEntry, state)", 0x26),
    ("SfxBankEntry.channelIndex", "offsetof(SfxBankEntry, channelIndex)", 0x2A),
    ("sizeof(SfxBankEntry)", "sizeof(SfxBankEntry)", 0x30),
    ("SfxBankEntry.posX", "offsetof(SfxBankEntry, posX)", 0x0),
    ("SFX_FLAG_MASK", "SFX_FLAG_MASK", 0xC00),
    ("ARRAY_COUNT(gSfxBanks)", "ARRAY_COUNT(gSfxBanks)", 7),
    ("SFX_STATE_PLAYING_REFRESH", "SFX_STATE_PLAYING_REFRESH", 3),
    ("first mod sfx PLAYER", "NA_SE_PL_WALK_WALL_DEKU + 1", 0x9D0),
    ("first mod sfx ITEM", "NA_SE_IT_DUMMY_111 + 1", 0x1870),
    ("first mod sfx ENVIRONMENT", "NA_SE_EV_BOMBERS_TAORE + 1", 0x29D0),
    ("first mod sfx ENEMY", "NA_SE_EN_TUBOOCK_FLY + 1", 0x3AE0),
    ("first mod sfx SYSTEM", "NA_SE_SY_SECOM_WARNING + 1", 0x4860),
    ("first mod sfx VOICE", "NA_SE_VO_DEMO_394 + 1", 0x6990),
]
LAYOUT += [
    ("ModBossHealth.health", "offsetof(ModBossHealth, health)", 0),
    ("ModBossHealth.phase", "offsetof(ModBossHealth, phase)", 0xC),
    ("ModBossHealth.phaseAt", "offsetof(ModBossHealth, phaseAt)", 0x4),
    ("SaveContext.save.saveInfo.modSave.bossCycle", "offsetof(SaveContext, save.saveInfo.modSave.bossCycle)", 0xE21),
    ("SaveContext.save.saveInfo.playerData.healthCapacity",
     "offsetof(SaveContext, save.saveInfo.playerData.healthCapacity)", 0x34),
]
# The scene's time-of-day music (envCtx.timeSeqState: TIMESEQ_REQUEST while a song forced on the scene holds it)
LAYOUT += [
    ("PlayState.envCtx.timeSeqState", "offsetof(PlayState, envCtx.timeSeqState)", 0x170E8),
    # (A trace's numbers, route.py's Runner.tracing: the screen's fill, Play_FillScreen's, on and its colour: registers
    # of gRegEditor's, regs.h's MREGs, each at its place in the RegEditor: LAYOUT_PRELUDE points gRegEditor at 0)
    ("RegEditor R_PLAY_FILL_SCREEN_ON", "(u32)&R_PLAY_FILL_SCREEN_ON", 0x454),
    # (and the minimap's L toggle, an XREG)
    ("RegEditor R_MINIMAP_DISABLED", "(u32)&R_MINIMAP_DISABLED", 0xB52),
    ("RegEditor R_PLAY_FILL_SCREEN_R", "(u32)&R_PLAY_FILL_SCREEN_R", 0x456),
    ("RegEditor R_PLAY_FILL_SCREEN_G", "(u32)&R_PLAY_FILL_SCREEN_G", 0x458),
    ("RegEditor R_PLAY_FILL_SCREEN_B", "(u32)&R_PLAY_FILL_SCREEN_B", 0x45A),
    ("RegEditor R_PLAY_FILL_SCREEN_ALPHA", "(u32)&R_PLAY_FILL_SCREEN_ALPHA", 0x45C),
    # What moves an actor a frame (Actor_MoveWithGravity: its speed and velocity; Actor_UpdatePos adds the push the
    # collision check left it, colChkInfo.displacement)
    ("Actor.speed", "offsetof(Actor, speed)", 0x70),
    ("Actor.velocity", "offsetof(Actor, velocity)", 0x64),
    ("Actor.colChkInfo.displacement", "offsetof(Actor, colChkInfo.displacement)", 0xA4),
]
MOD_FONT = 0x29  # The mod's own soundfont (tools/seqkit.py's MOD_FONT)
MOD_BODY_FONT = 0x2A  # A body's voice font (tools/seqkit.py's MOD_BODY_FONT: the persistent font cache)

# The developer kit (src/mod_dev.h): which of its tools are on, a bit each by its place in src/mod_dev.def (the route
# turns one on and off through the game's own word for it, gModDev.on)
LAYOUT_INCLUDES += ["mod_dev.h"]
LAYOUT += [
    ("ModDevState.on", "offsetof(ModDevState, on)", 0x0),
    ("MOD_DEV_ONE_HIT_KILL", "MOD_DEV_ONE_HIT_KILL", 0),
    ("ModDevState.blows", "offsetof(ModDevState, blows)", 0xC),
]

# The kit's owned holds on actors (z_mod_actor.c's gModActorHolds, ModActorHold in mod_actor.h): who holds which actor
# (a feature that takes an actor of the game's: ModActor_Take), Game.holds()
LAYOUT_INCLUDES += ["mod_actor.h"]
LAYOUT += [
    ("ModActorHold.actor", "offsetof(ModActorHold, actor)", 0x0),
    ("ModActorHold.owner", "offsetof(ModActorHold, owner)", 0x18),
    ("sizeof(ModActorHold)", "sizeof(ModActorHold)", 0x1C),
    ("MOD_ACTOR_HOLDS_MAX", "MOD_ACTOR_HOLDS_MAX", 16),
]

# The kit's enemies' params (src/mod_enemy.h's MODENEMY_PARAMS(drop, flag, how)): the trial's two enemies are told
# apart by the switch flag that keeps each dead, read with the flag's field in place and its lowest bit, and the Sim
# builds theirs from the same macro
LAYOUT_INCLUDES += ["mod_enemy.h"]
LAYOUT += [
    ("MODENEMY_PARAMS(0, 0x7F, 0)", "MODENEMY_PARAMS(0, 0x7F, 0)", 0xFE0),
    ("MODENEMY_PARAMS(0, 1, 0)", "MODENEMY_PARAMS(0, 1, 0)", 0x20),
    ("MODENEMY_PARAMS(0x90, 0, 0)", "MODENEMY_PARAMS(0x90, 0, 0)", 0x9),
    # An actor's flags (the Lens's on a hidden enemy, and whether it's drawn: Actor_DrawAll)
    ("Actor.flags", "offsetof(Actor, flags)", 0x4),
    ("Actor.isDrawn", "offsetof(Actor, isDrawn)", 0x11D),
    ("ACTOR_FLAG_REACT_TO_LENS", "ACTOR_FLAG_REACT_TO_LENS", 0x80),
    ("PlayState.roomCtx.curRoom.lensMode", "offsetof(PlayState, roomCtx.curRoom.lensMode)", 0x186E5),
    ("SaveContext.save.saveInfo.inventory.ammo", "offsetof(SaveContext, save.saveInfo.inventory.ammo)", 0xA0),
    # The Deku Nut Link throws (En_Arrow) and its flash where it bursts (En_M_Fire1: the cylinder that stuns)
    ("ACTOR_EN_ARROW", "ACTOR_EN_ARROW", 0xF),
]

# The screen's tint (gPlayVisMonoColor, the kit's ModScreen_Tint: its alpha)
LAYOUT += [
    ("Color_RGBA8_u32.a", "offsetof(Color_RGBA8_u32, a)", 3),
]

LAYOUT += [
    ("Player.currentMask", "offsetof(Player, currentMask)", 0x153),
    ("Player.currentBoots", "offsetof(Player, currentBoots)", 0x145),
    ("Player.cylinder.dim.radius", "offsetof(Player, cylinder.dim.radius)", 0x558),
    ("Actor.scale", "offsetof(Actor, scale)", 0x58),
    ("SaveContext.magicState", "offsetof(SaveContext, magicState)", 0x3F28),
    ("SaveContext.buttonStatus", "offsetof(SaveContext, buttonStatus)", 0x3F18),
    ("SaveContext.save.equippedMask", "offsetof(SaveContext, save.equippedMask)", 0x4),
    ("SaveContext.save.saveInfo.playerData.magic", "offsetof(SaveContext, save.saveInfo.playerData.magic)", 0x39),
    ("SaveContext.save.saveInfo.playerData.isMagicAcquired",
     "offsetof(SaveContext, save.saveInfo.playerData.isMagicAcquired)", 0x40),
    ("PLAYER_STATE1_100", "PLAYER_STATE1_100", 0x100),
    # (His shield up: set again each frame by his guard's action)
    ("PLAYER_STATE1_400000", "PLAYER_STATE1_400000", 0x400000),
    ("PLAYER_MASK_NONE", "PLAYER_MASK_NONE", 0),
    ("PLAYER_MASK_GIANT", "PLAYER_MASK_GIANT", 0x14),
    ("ITEM_MASK_GIANT", "ITEM_MASK_GIANT", 0x49),
    ("SLOT_MASK_GIANT", "SLOT_MASK_GIANT", 0x2E),
    ("ITEM_NONE", "ITEM_NONE", 0xFF),
    ("MAGIC_STATE_CONSUME_GIANTS_MASK", "MAGIC_STATE_CONSUME_GIANTS_MASK", 12),
    ("BUTTON_GREYED", "BTN_DISABLED", 0xFF),
    ("EQUIP_SLOT_C_DOWN", "EQUIP_SLOT_C_DOWN", 2),
    # (The mask refused where the sky or a ceiling is: the scene's sky and the rooms it has, as ModBoss_UnderSky and
    # ModBoss_RoomToStand read them; a giant's fall, as Player measures it from where he last stood (EnKyojin_Fall
    # rewrites it); and his body's height, as ModBoss_PlayerBody reads it, against MOD_GIANT_REACH)
    ("PlayState.skyboxId", "offsetof(PlayState, skyboxId)", 0x18874),
    ("PlayState.envCtx.skyboxDisabled", "offsetof(PlayState, envCtx.skyboxDisabled)", 0x17019),
    ("PlayState.roomList.count", "offsetof(PlayState, roomList.count)", 0x18848),
    ("Player.fallStartHeight", "offsetof(Player, fallStartHeight)", 0xB68),
    ("Player.cylinder.dim.height", "offsetof(Player, cylinder.dim.height)", 0x55A),
    ("Player.cylinder.dim.yShift", "offsetof(Player, cylinder.dim.yShift)", 0x55C),
]

# The cycle's reset (the Song of Time: route.song_of_time, which every trial kit's lifetimes are checked across): the
# quest item that lets Link play it (questItems' bit QUEST_SONG_TIME), and the form the file comes back in (the one
# he played it in; a step that wants Deku writes it, and Deku presses no floor switch: Player clears
# ACTOR_FLAG_CAN_PRESS_SWITCHES for him)
LAYOUT += [
    ("SaveContext.save.saveInfo.inventory.questItems", "offsetof(SaveContext, save.saveInfo.inventory.questItems)",
     0xBC),
    ("SaveContext.save.playerForm", "offsetof(SaveContext, save.playerForm)", 0x20),
    ("PLAYER_FORM_HUMAN", "PLAYER_FORM_HUMAN", 4),
]
# The trial shopkeeper's counter (6.4): the objects its stock's models are in (its stock table's OBJECT_GI_* names,
# trial_shop_stock), and the heart pieces Link has (questItems' four bits from QUEST_HEART_PIECE_COUNT)
LAYOUT += [
    ("QUEST_HEART_PIECE_COUNT", "QUEST_HEART_PIECE_COUNT", 0x1C),
]
# The trial's song played further (6.9): the teaching melody's playback staff (sPlaybackStaff, a global of the audio
# code's, its state 0 once stopped), what the scene refuses (the Song of Soaring's restriction, which refuses a warp of
# the mod's: z_mod_song.c), the Astral Observatory (its scene table row refuses Soaring, and no cutscene meets Link
# coming in), the songs free play listens for (the scarecrow's bit), the save's scarecrow song (set, and the notes the
# audio code keeps of it: sOcarinaSongNotes's row, OcarinaNotes), the buttons' order the pitches are kept in
# (sButtonToPitchMap) and the error's restart of free play
LAYOUT += [
    ("OcarinaStaff.state", "offsetof(OcarinaStaff, state)", 0x1),
    ("PlayState.interfaceCtx.restrictions.songOfSoaring",
     "offsetof(PlayState, interfaceCtx.restrictions.songOfSoaring)", 0x16CFD),
    ("PlayState.msgCtx.ocarinaAvailableSongs", "offsetof(PlayState, msgCtx.ocarinaAvailableSongs)", 0x169A8),
    ("OCARINA_SONG_SCARECROW_SPAWN", "OCARINA_SONG_SCARECROW_SPAWN", 22),
    ("SaveContext.save.saveInfo.scarecrowSpawnSongSet", "offsetof(SaveContext, save.saveInfo.scarecrowSpawnSongSet)",
     0xF65),
    ("sizeof(OcarinaNote)", "sizeof(OcarinaNote)", 8),
    ("OcarinaNote.length", "offsetof(OcarinaNote, length)", 2),
    ("OcarinaNote.volume", "offsetof(OcarinaNote, volume)", 4),
    ("OCARINA_PITCH_NONE", "OCARINA_PITCH_NONE", 0xFF),
    ("OCARINA_BTN_A", "OCARINA_BTN_A", 0),
    ("OCARINA_BTN_C_DOWN", "OCARINA_BTN_C_DOWN", 1),
    ("OCARINA_BTN_C_RIGHT", "OCARINA_BTN_C_RIGHT", 2),
    ("OCARINA_BTN_C_LEFT", "OCARINA_BTN_C_LEFT", 3),
    ("OCARINA_BTN_C_UP", "OCARINA_BTN_C_UP", 4),
]
LAYOUT_INCLUDES += ["mod_song.h"]
# Whether Link's lock-on (Z) is on an actor (Actor.isLockedOn: while it is, Actor_OfferTalk tests no range, so a talk
# begins as far off as the lock holds)
LAYOUT += [
    ("Actor.isLockedOn", "offsetof(Actor, isLockedOn)", 0x114),
]
# The pouch in the pause menu (route.py's step_pouch_menu): the pause menu's main state, its page and its item page's
# cursor (its special place, the item and slot under it), the name panel's buffer, the interface's C button icons, and
# the item registry's sizes (a name's texture, an icon's: ICON_ITEM_TEX_SIZE above)
LAYOUT += [
    ("PlayState.pauseCtx.mainState", "offsetof(PlayState, pauseCtx.mainState)", 0x16F30),
    ("PlayState.pauseCtx.pageIndex", "offsetof(PlayState, pauseCtx.pageIndex)", 0x16F34),
    ("PlayState.pauseCtx.cursorSpecialPos", "offsetof(PlayState, pauseCtx.cursorSpecialPos)", 0x16F88),
    ("PlayState.pauseCtx.cursorItem", "offsetof(PlayState, pauseCtx.cursorItem)", 0x16F8E),
    ("PlayState.pauseCtx.cursorSlot", "offsetof(PlayState, pauseCtx.cursorSlot)", 0x16F98),
    ("PlayState.pauseCtx.nameSegment", "offsetof(PlayState, pauseCtx.nameSegment)", 0x16EA8),
    ("PlayState.interfaceCtx.iconItemSegment", "offsetof(PlayState, interfaceCtx.iconItemSegment)", 0x16B60),
    ("PAUSE_STATE_MAIN", "PAUSE_STATE_MAIN", 6),
    ("PAUSE_MAIN_STATE_IDLE", "PAUSE_MAIN_STATE_IDLE", 0),
    ("PAUSE_MAIN_STATE_EQUIP_ITEM", "PAUSE_MAIN_STATE_EQUIP_ITEM", 3),
    ("PAUSE_ITEM", "PAUSE_ITEM", 0),
    ("PAUSE_CURSOR_PAGE_RIGHT", "PAUSE_CURSOR_PAGE_RIGHT", 11),
    ("MOD_ITEM_NAME_TEX_SIZE", "MOD_ITEM_NAME_TEX_SIZE", 0x400),
    ("EQUIP_SLOT_C_RIGHT", "EQUIP_SLOT_C_RIGHT", 3),
]
LAYOUT_INCLUDES += ["overlays/kaleido_scope/ovl_kaleido_scope/z_kaleido_scope.h"]
# One of the mod's items held up as it's given (the give kit, src/mod_give.h): Link's hold (its cutscene action and
# the actor holding him) and the animation he plays (his skelAnime's, against the ELF's symbol)
LAYOUT += [
    ("PLAYER_CSACTION_MOD_HOLD", "PLAYER_CSACTION_MOD_HOLD", 0x8C),
    ("Player.csActor", "offsetof(Player, csActor)", 0x398),
    ("Player.skelAnime.animation", "offsetof(Player, skelAnime.animation)", 0x248),
]
# The B button's do-action (what its label says, and whether one is up) and an object stream's buffer once it's ready
# (ModObjStream, src/mod_objstream.h)
LAYOUT += [
    ("PlayState.interfaceCtx.bButtonPlayerDoActionActive",
     "offsetof(PlayState, interfaceCtx.bButtonPlayerDoActionActive)", 0x16C04),
    ("PlayState.interfaceCtx.bButtonPlayerDoAction", "offsetof(PlayState, interfaceCtx.bButtonPlayerDoAction)",
     0x16C06),
    ("ModObjStream.buf", "offsetof(ModObjStream, buf)", 0x0),
]

# The main music (Game.main_music): the id AudioSeq_GetActiveSeqId gives (gActiveSeqs[SEQ_PLAYER_BGM_MAIN]: the
# sequence a SEQCMD started, or the one it waits on fonts for), the player's own sequence, whether it's enabled, and its
# channels (an instrument or a wave, each one's font loaded); and the music the route expects by name (the mod's own
# songs are the sequence table's lines past the game's: src/mod_sequences.def's)
MUSIC = ("NA_BGM_MAJORAS_WRATH", "NA_BGM_MINI_BOSS", "NA_BGM_KAMARO_DANCE", "NA_BGM_BOSS", "NA_BGM_FINAL_HOURS",
         "NA_BGM_TERMINA_FIELD", "NA_BGM_CLOCK_TOWN_MAIN_SEQUENCE", "NA_BGM_DISABLED")
LAYOUT += [
    ("sizeof(ActiveSequence)", "sizeof(ActiveSequence)", 0x21C),
    ("ActiveSequence.seqId", "offsetof(ActiveSequence, seqId)", 0x20A),
    ("ActiveSequence.isWaitingForFonts", "offsetof(ActiveSequence, isWaitingForFonts)", 0x210),
    ("ActiveSequence.startAsyncSeqCmd", "offsetof(ActiveSequence, startAsyncSeqCmd)", 0x1FC),
    ("SEQCMD_SEQID_MASK", "SEQCMD_SEQID_MASK", 0xFF),
    ("SEQ_NUM_CHANNELS", "SEQ_NUM_CHANNELS", 16),
    ("SequenceChannel.fontId", "offsetof(SequenceChannel, fontId)", 0x7),
    ("SequenceChannel.instOrWave", "offsetof(SequenceChannel, instOrWave)", 0x26),
    ("SequenceChannel.instrument", "offsetof(SequenceChannel, instrument)", 0x4C),
    ("LOAD_STATUS_COMPLETE", "LOAD_STATUS_COMPLETE", 2),
    ("ModObjStream.loading", "offsetof(ModObjStream, loading)", 0x44),
    # The wear kit (z_mod_wear.c): its looks' streams (each a wear line's object, kept MODWEAR_KEEP_FRAMES after it's
    # asked), and what it drew on Link at his last draw (the wears by id, the limbs) and how many times, counted
    ("ModWearState.looks", "offsetof(ModWearState, looks)", 0x0),
    ("sizeof(ModWearLook)", "sizeof(ModWearLook)", 0x50),
    ("ModWearLook.objectId", "offsetof(ModWearLook, objectId)", 0x48),
    ("ModWearLook.started", "offsetof(ModWearLook, started)", 0x4A),
    ("ModWearLook.keep", "offsetof(ModWearLook, keep)", 0x4B),
    ("ModWearLook.noRoom", "offsetof(ModWearLook, noRoom)", 0x4D),
    ("ModWearState.limbs", "offsetof(ModWearState, limbs)", 0x270),
    ("ModWearState.worn", "offsetof(ModWearState, worn)", 0x274),
    ("ModWearState.drawn", "offsetof(ModWearState, drawn)", 0x278),
    ("ModWearState.drawnHere", "offsetof(ModWearState, drawnHere)", 0x27A),
    ("MODWEAR_LOOKS", "MODWEAR_LOOKS", 4),
    # The blade registry (z_mod_blade.c, src/mod_blades.def): the line in Link's hand at his last draw, the one B's icon
    # shows, the swings begun, and the lines the fight refuses; its lines' ids; the save's choice, blades owned and flat
    # (and the sword that was stomped); the blade slot (the Great Fairy's Sword's) and a mod blade's pause id
    ("ModBladeState.refused", "offsetof(ModBladeState, refused)", 0x0),
    ("ModBladeState.inHand", "offsetof(ModBladeState, inHand)", 0x2),
    ("ModBladeState.shownB", "offsetof(ModBladeState, shownB)", 0x3),
    ("ModBladeState.swings", "offsetof(ModBladeState, swings)", 0x4),
    ("ModBladeState.stomped", "offsetof(ModBladeState, stomped)", 0x9),
    ("ModBladeState.stompAnswer", "offsetof(ModBladeState, stompAnswer)", 0xA),
    ("ModBladeState.laid", "offsetof(ModBladeState, laid)", 0xB),
    ("ModBladeState.stomps", "offsetof(ModBladeState, stomps)", 0x10),
    ("ModBladeState.laidForm", "offsetof(ModBladeState, laidForm)", 0x12),
    ("ModBladeState.numStruck", "offsetof(ModBladeState, numStruck)", 0x13),
    ("ModBladeState.struckFrame", "offsetof(ModBladeState, struckFrame)", 0x14),
    ("ModBladeState.struck", "offsetof(ModBladeState, struck)", 0x18),
    ("ModBladeState.mends", "offsetof(ModBladeState, mends)", 0x58),
    ("ModBladeStruck.id", "offsetof(ModBladeStruck, id)", 0xA),
    ("ModBladeStruck.kind", "offsetof(ModBladeStruck, kind)", 0xC),
    ("ModBladeStruck.blade", "offsetof(ModBladeStruck, blade)", 0xD),
    ("sizeof(ModBladeStruck)", "sizeof(ModBladeStruck)", 0x10),
    ("MOD_BLADE_STRUCK_MAX", "MOD_BLADE_STRUCK_MAX", 4),
    ("SaveContext.save.saveInfo.modSave.blade", "offsetof(SaveContext, save.saveInfo.modSave.blade)", 0xE41),
    ("SaveContext.save.saveInfo.modSave.bladeOwned", "offsetof(SaveContext, save.saveInfo.modSave.bladeOwned)", 0xE42),
    ("SaveContext.save.saveInfo.modSave.bladeFlat", "offsetof(SaveContext, save.saveInfo.modSave.bladeFlat)", 0xE44),
    ("EQUIP_SLOT_B", "EQUIP_SLOT_B", 0),
] + [(name, name, value) for name, value in zip(MUSIC, (0x69, 0x38, 0x71, 0x1B, 0x57, 0x2, 0x1D, 0xFFFF))]
LAYOUT_INCLUDES += ["mod_wear.h", "mod_blade.h"]
# A DROP line of the scene additions table (ovl_En_Mod_Pickup's row, the place watcher's DROP line: mod_place.h's
# ModPlaceDrop, z_mod_place.c's gModPlaceDrop: mm.Game.drop_watch) and an actor's health, which it reads
LAYOUT_INCLUDES += [
                    "overlays/actors/ovl_En_Mod_Pickup/z_en_mod_pickup.h", "mod_game_text.h", 
                    "mod_solid.h"]
LAYOUT += [
    ("Actor.colChkInfo.health", "offsetof(Actor, colChkInfo.health)", 0xB7),
    ("ModPlaceDrop.line", "offsetof(ModPlaceDrop, line)", 0x0),
    ("ModPlaceDrop.of", "offsetof(ModPlaceDrop, of)", 0x4),
    ("ModPlaceDrop.at", "offsetof(ModPlaceDrop, at)", 0x8),
    ("ModPlaceDrop.due", "offsetof(ModPlaceDrop, due)", 0x14),
]
LAYOUT += [
    ("SaveContext.save.saveInfo.modSave.bladeFlatSword", "offsetof(SaveContext, save.saveInfo.modSave.bladeFlatSword)",
     0xE46),
    ("ModSave.bladeFlatSword", "offsetof(ModSave, bladeFlatSword)", 0x2E),
    ("SaveContext.save.saveInfo.equips.equipment", "offsetof(SaveContext, save.saveInfo.equips.equipment)", 0x6C),
    ("EQUIP_VALUE_SWORD_KOKIRI", "EQUIP_VALUE_SWORD_KOKIRI", 1),
    ("ITEM_SWORD_KOKIRI", "ITEM_SWORD_KOKIRI", 0x4D),
    # The gossip stone the trial mends a flat blade on (MOD_ACTOR_MENDS_BLADES)
    ("ACTOR_EN_GS", "ACTOR_EN_GS", 0xEF),
]
# The cow, the trial's body of the game's own (new-actor --body, TRIAL_BODY): its object and its skeleton's joints
LAYOUT_INCLUDES += ["assets/objects/object_cow/object_cow.h"]
LAYOUT += [
    ("OBJECT_COW", "OBJECT_COW", 0x146),
    ("COW_LIMB_MAX", "COW_LIMB_MAX", 6),
]
LAYOUT += [
    ("PlayState.interfaceCtx.aButtonDoAction", "offsetof(PlayState, interfaceCtx.aButtonDoAction)", 0x16BFC),
]

# A SequencePlayer's and a SequenceChannel's first bit-field, `enabled`: the top bit of its first byte (IDO's bit-fields
# start at the top, and offsetof can't name one)
SEQ_ENABLED = 0x80
# A scene of the mod's own, its life (5.4's lifecycle steps): the game's respawn data (where a void-out, a game over and
# the way back take Link: RESPAWN_MODE_DOWN the scene's way in, RESPAWN_MODE_UNK_3 the door Link came in by, which the
# place module writes), the room's temporary switch flags (switches[2], flags 0x40-0x5F, which a respawn keeps), the
# pause screen's page, and the white fade the way back must never show
LAYOUT += [
    ("SaveContext.respawn", "offsetof(SaveContext, respawn)", 0x3CB4),
    ("sizeof(RespawnData)", "sizeof(RespawnData)", 0x20),
    ("RespawnData.pos", "offsetof(RespawnData, pos)", 0x0),
    ("RespawnData.yaw", "offsetof(RespawnData, yaw)", 0xC),
    ("RespawnData.playerParams", "offsetof(RespawnData, playerParams)", 0xE),
    ("RespawnData.entrance", "offsetof(RespawnData, entrance)", 0x10),
    ("RespawnData.roomIndex", "offsetof(RespawnData, roomIndex)", 0x12),
    ("RespawnData.tempSwitchFlags", "offsetof(RespawnData, tempSwitchFlags)", 0x14),
    ("RESPAWN_MODE_DOWN", "RESPAWN_MODE_DOWN", 0),
    ("RESPAWN_MODE_TOP", "RESPAWN_MODE_TOP", 2),
    ("PlayState.pauseCtx.pageIndex", "offsetof(PlayState, pauseCtx.pageIndex)", 0x16F34),
    ("PAUSE_STATE_MAIN", "PAUSE_STATE_MAIN", 6),
    ("ACTOR_EN_TEST4", "ACTOR_EN_TEST4", 0x15A),
]
# Its rooms (5.4b's rooms steps): a room's clear (sceneFlags.clearedRoom, the permanent one the shutter makes it, and
# clearedRoomTemp, which Actor_Delete sets as the last enemy goes), the active camera's setting (CAM_SET_*: the trial's
# description names each room's by name), the depth Link stands in water, the Keese, and the shutter's lock types
LAYOUT += [
    ("ActorContext.sceneFlags.clearedRoom", "offsetof(ActorContext, sceneFlags.clearedRoom)", 0x1CC),
    ("ActorContext.sceneFlags.clearedRoomTemp", "offsetof(ActorContext, sceneFlags.clearedRoomTemp)", 0x1D0),
    ("Camera.setting", "offsetof(Camera, setting)", 0x142),
    ("Actor.depthInWater", "offsetof(Actor, depthInWater)", 0x8C),
    ("CAM_SET_NORMAL0", "CAM_SET_NORMAL0", 0x01),
    ("CAM_SET_DUNGEON0", "CAM_SET_DUNGEON0", 0x11),
]
# Outdoors (5.4c): the light the game blends by the clock (envCtx: its mode, config, sky config and the live
# settings), the scene's animated materials, and the regions visited (the world map's clouds)
LAYOUT += [
    ("PlayState.envCtx", "offsetof(PlayState, envCtx)", 0x17004),
    ("EnvironmentContext.lightMode", "offsetof(EnvironmentContext, lightMode)", 0x1E),
    ("EnvironmentContext.lightConfig", "offsetof(EnvironmentContext, lightConfig)", 0x1F),
    ("EnvironmentContext.skyboxConfig", "offsetof(EnvironmentContext, skyboxConfig)", 0x17),
    ("EnvironmentContext.lightSettings", "offsetof(EnvironmentContext, lightSettings)", 0xC4),
    ("CurrentEnvLightSettings.ambientColor", "offsetof(CurrentEnvLightSettings, ambientColor)", 0x0),
    ("CurrentEnvLightSettings.light1Color", "offsetof(CurrentEnvLightSettings, light1Color)", 0x6),
    ("CurrentEnvLightSettings.fogColor", "offsetof(CurrentEnvLightSettings, fogColor)", 0xF),
    ("CurrentEnvLightSettings.fogNear", "offsetof(CurrentEnvLightSettings, fogNear)", 0x12),
    # The offsets on top of it (the kit's weather's: a boss's, or a module's, the burned town's)
    ("EnvironmentContext.adjLightSettings", "offsetof(EnvironmentContext, adjLightSettings)", 0x8C),
    ("AdjLightSettings.ambientColor", "offsetof(AdjLightSettings, ambientColor)", 0x0),
    ("AdjLightSettings.light1Color", "offsetof(AdjLightSettings, light1Color)", 0x6),
    ("AdjLightSettings.fogColor", "offsetof(AdjLightSettings, fogColor)", 0x12),
    ("AdjLightSettings.fogNear", "offsetof(AdjLightSettings, fogNear)", 0x18),
    ("PlayState.sceneMaterialAnims", "offsetof(PlayState, sceneMaterialAnims)", 0x1886C),
    ("SaveContext.save.saveInfo.regionsVisited", "offsetof(SaveContext, save.saveInfo.regionsVisited)", 0xF5C),
]
LAYOUT += [
    ("EnvironmentContext.precipitation", "offsetof(EnvironmentContext, precipitation)", 0xF2),
    ("PRECIP_SOS_MAX", "PRECIP_SOS_MAX", 4),
]
# And his health bar (the kit's ModBoss_ShowHealthEx: z_mod_boss_show.c's gModBossHud, a bar each up to MOD_BOSS_BARS,
# and the one name the kit holds, over gModBossBarNameKey's bar), against his health (his ModBossHealth: its max and
# phase line)
LAYOUT += [
    ("MOD_BOSS_BARS", "MOD_BOSS_BARS", 2),
    ("MOD_BOSS_BAR_NOTCHES", "MOD_BOSS_BAR_NOTCHES", 4),
    ("MOD_BOSS_BAR_NAME_WIDTH", "MOD_BOSS_BAR_NAME_WIDTH", 128),
    ("sizeof(ModBossHud)", "sizeof(ModBossHud)", 0x1C),
    ("ModBossHud.boss", "offsetof(ModBossHud, boss)", 0x0),
    ("ModBossHud.health", "offsetof(ModBossHud, health)", 0x4),
    ("ModBossHud.maxHealth", "offsetof(ModBossHud, maxHealth)", 0x6),
    ("ModBossHud.shown", "offsetof(ModBossHud, shown)", 0x8),
    ("ModBossHud.linger", "offsetof(ModBossHud, linger)", 0x10),
    ("ModBossHud.alpha", "offsetof(ModBossHud, alpha)", 0x12),
    ("ModBossHud.notchAt", "offsetof(ModBossHud, notchAt)", 0x14),
    ("ModBossHud.shielded", "offsetof(ModBossHud, shielded)", 0x18),
]

# The engine's limits (engine-limits-high-water): what each frame fills of the game's fixed lists, read at a frame's
# end. The five display lists of the graph thread's GraphicsContext (include/gfx.h: a GfxPool's buffers, each a
# TwoHeadGfxArena of display list from its start and matrices and vertices from its end; past either, graph.c's
# THGA_IsCrash skips the frame's task and nothing is drawn), each finished by a gSPEndDisplayList (G_ENDDL) as
# Graph_ExecuteAndDraw hands it over; the collider lists of the play state's CollisionCheckContext (include/
# z64collision_check.h: CollisionCheck_SetAT/AC/OC drop a collider past their end with no word); the soft-sprite table
# (sEffectSsInfo, EffectSs_InitInfo's 100 in Play_Init: a full one replaces a lower-priority effect, or drops the new
# one); and the shared solid budget (include/z64bgcheck.h: DynaCollisionContext's slots and the lists every solid
# actor's polygons and vertices are laid out in, which ModSolid_Fits asks, src/code/z_mod_solid.c)
LAYOUT_INCLUDES += ["gfx.h", "z64bgcheck.h", "z64collision_check.h"]
LAYOUT += [
    ("GameState.gfxCtx", "offsetof(GameState, gfxCtx)", 0x0),
    ("GraphicsContext.polyOpa", "offsetof(GraphicsContext, polyOpa)", 0x2A8),
    ("GraphicsContext.polyXlu", "offsetof(GraphicsContext, polyXlu)", 0x2B8),
    ("GraphicsContext.overlay", "offsetof(GraphicsContext, overlay)", 0x298),
    ("GraphicsContext.work", "offsetof(GraphicsContext, work)", 0x1A4),
    ("GraphicsContext.debug", "offsetof(GraphicsContext, debug)", 0x1B8),
    ("TwoHeadGfxArena.size", "offsetof(TwoHeadGfxArena, size)", 0x0),
    ("TwoHeadGfxArena.start", "offsetof(TwoHeadGfxArena, start)", 0x4),
    ("TwoHeadGfxArena.p", "offsetof(TwoHeadGfxArena, p)", 0x8),
    ("TwoHeadGfxArena.d", "offsetof(TwoHeadGfxArena, d)", 0xC),
    ("sizeof(Gfx)", "sizeof(Gfx)", 0x8),
    ("G_ENDDL", "G_ENDDL", 0xDF),
    ("PlayState.colChkCtx", "offsetof(PlayState, colChkCtx)", 0x18884),
    ("CollisionCheckContext.colATCount", "offsetof(CollisionCheckContext, colATCount)", 0x0),
    ("CollisionCheckContext.colACCount", "offsetof(CollisionCheckContext, colACCount)", 0xCC),
    ("CollisionCheckContext.colOCCount", "offsetof(CollisionCheckContext, colOCCount)", 0x1C0),
    ("CollisionCheckContext.colAT.count", "sizeof(((CollisionCheckContext*)0)->colAT) / sizeof(Collider*)", 50),
    ("CollisionCheckContext.colAC.count", "sizeof(((CollisionCheckContext*)0)->colAC) / sizeof(Collider*)", 60),
    ("CollisionCheckContext.colOC.count", "sizeof(((CollisionCheckContext*)0)->colOC) / sizeof(Collider*)", 50),
    ("EffectSsInfo.table", "offsetof(EffectSsInfo, table)", 0x0),
    ("EffectSsInfo.tableSize", "offsetof(EffectSsInfo, tableSize)", 0x8),
    ("sizeof(EffectSs)", "sizeof(EffectSs)", 0x60),
    ("EffectSs.life", "offsetof(EffectSs, life)", 0x5C),
    ("PlayState.colCtx", "offsetof(PlayState, colCtx)", 0x830),
    ("CollisionContext.dyna", "offsetof(CollisionContext, dyna)", 0x50),
    ("DynaCollisionContext.bgActors", "offsetof(DynaCollisionContext, bgActors)", 0x4),
    ("DynaCollisionContext.bgActorFlags", "offsetof(DynaCollisionContext, bgActorFlags)", 0x138C),
    ("DynaCollisionContext.polyListMax", "offsetof(DynaCollisionContext, polyListMax)", 0x1410),
    ("DynaCollisionContext.vtxListMax", "offsetof(DynaCollisionContext, vtxListMax)", 0x1414),
    ("sizeof(BgActor)", "sizeof(BgActor)", 0x64),
    ("BgActor.colHeader", "offsetof(BgActor, colHeader)", 0x4),
    ("BG_ACTOR_MAX", "BG_ACTOR_MAX", 50),
    ("BGACTOR_IN_USE", "BGACTOR_IN_USE", 0x1),
    ("BGACTOR_1", "BGACTOR_1", 0x2),
    ("CollisionHeader.numVertices", "offsetof(CollisionHeader, numVertices)", 0xC),
    ("CollisionHeader.numPolygons", "offsetof(CollisionHeader, numPolygons)", 0x14),
    ("CollisionHeader.numWaterBoxes", "offsetof(CollisionHeader, numWaterBoxes)", 0x24),
]
# A solid piece attached (solid-budget-measured): a DynaPolyActor's slot in the scene's solid budget, BGACTOR_NEG_ONE
# while it has none (waiting for room, or refused: the kit's ovl_Obj_Mod_Solid then kills it)
LAYOUT += [
    ("DynaPolyActor.bgId", "offsetof(DynaPolyActor, bgId)", 0x144),
    ("BGACTOR_NEG_ONE", "BGACTOR_NEG_ONE", 0xFFFFFFFF),
]
# The sweep (route.py's sweep route): the scene layer the scene was entered on (Play_Init reads it from the save)
LAYOUT += [
    ("SaveContext.sceneLayer", "offsetof(SaveContext, sceneLayer)", 0x3CAC),
]
# The place lines' kinds played (place-kinds-played): the scene's exit list the place module points at its copy, and
# the doors between rooms (the scene's transition actor list, which a TRANSITION line changes as the scene starts)
LAYOUT += [
    ("PlayState.setupExitList", "offsetof(PlayState, setupExitList)", 0x18860),
    ("PlayState.transitionActors.count", "offsetof(PlayState, transitionActors.count)", 0x18760),
    ("PlayState.transitionActors.list", "offsetof(PlayState, transitionActors.list)", 0x18764),
    ("sizeof(TransitionActorEntry)", "sizeof(TransitionActorEntry)", 0x10),
    ("TransitionActorEntry.id", "offsetof(TransitionActorEntry, id)", 0x4),
    ("TransitionActorEntry.pos", "offsetof(TransitionActorEntry, pos)", 0x6),
    ("TransitionActorEntry.params", "offsetof(TransitionActorEntry, params)", 0xE),
    ("TransitionActorEntry.rotY", "offsetof(TransitionActorEntry, rotY)", 0xC),
    ("TransitionActorEntry.sides[0].room", "offsetof(TransitionActorEntry, sides[0].room)", 0x0),
    ("TransitionActorEntry.sides[1].room", "offsetof(TransitionActorEntry, sides[1].room)", 0x2),
    ("ACTOR_OBJ_KIBAKO", "ACTOR_OBJ_KIBAKO", 0x81),
]
# The solids gallery (solids-gallery-played): which solid an actor stands on (BGCHECK_SCENE for the scene's own floor)
LAYOUT += [
    ("Actor.floorBgId", "offsetof(Actor, floorBgId)", 0x85),
    ("BGCHECK_SCENE", "BGCHECK_SCENE", 50),
]
# The display lists Game.gfx reads, by their GraphicsContext rows
GFX_LISTS = ("polyOpa", "polyXlu", "overlay", "work", "debug")
# A boss fight's continue choice (z_mod_boss.c's ModBossFight_AskContinue) and how Link came in (ModBoss_SceneEntry,
# gModBossEntry): the game's respawn points (the scene's own, RESPAWN_MODE_TOP, is where a game over brings him back),
# its respawnFlag (read before Play_Init clears it), the game over's state, the continue box's text and the entry kinds
LAYOUT += [
    ("SaveContext.respawnFlag", "offsetof(SaveContext, respawnFlag)", 0x3CB0),
    ("SaveContext.respawn", "offsetof(SaveContext, respawn)", 0x3CB4),
    ("sizeof(RespawnData)", "sizeof(RespawnData)", 0x20),
    ("RespawnData.pos", "offsetof(RespawnData, pos)", 0x0),
    ("RespawnData.playerParams", "offsetof(RespawnData, playerParams)", 0xE),
    ("RespawnData.entrance", "offsetof(RespawnData, entrance)", 0x10),
    ("RespawnData.roomIndex", "offsetof(RespawnData, roomIndex)", 0x12),
    ("RESPAWN_MODE_DOWN", "RESPAWN_MODE_DOWN", 0),
    ("RESPAWN_MODE_TOP", "RESPAWN_MODE_TOP", 2),
    ("PlayState.gameOverCtx.state", "offsetof(PlayState, gameOverCtx.state)", 0x17000),
    ("GAMEOVER_INACTIVE", "GAMEOVER_INACTIVE", 0),
    ("MOD_BOSS_TEXT_CONTINUE", "MOD_BOSS_TEXT_CONTINUE", 0x3E44),
    ("PLAYER_START_MODE_OWL", "PLAYER_START_MODE_OWL", 0x6),
]
LAYOUT_INCLUDES += ["mod_boss.h", "z64game_over.h"]
# A game's song played note by note: its buttons as the game's own song table keeps them (gOcarinaSongButtons, the
# table free play listens with)
LAYOUT += [
    ("sizeof(OcarinaSongButtons)", "sizeof(OcarinaSongButtons)", 0x9),
    ("OcarinaSongButtons.numButtons", "offsetof(OcarinaSongButtons, numButtons)", 0x0),
    ("OcarinaSongButtons.buttonIndex", "offsetof(OcarinaSongButtons, buttonIndex)", 0x1),
]
# The mod's cutscenes that aren't a boss's (route.py's shard and fruit steps): the director's clock in each actor
# (ModBossCs: its phase, its frame, a box it waits for up), what holds Link (Player's csActor and cutscene action: the
# kit's hold, ModHold_Kind's kinds), the cutscene actors' types, the items, the fire power's town and chest, the Clock
# Tower's inside and its Salesman; and the scene's own collision as the game keeps it in RAM (BgCheck's static
# collision, its header's lists made virtual as the scene loads: the floor under the camera's eye, a step to stand by)
LAYOUT_INCLUDES += [  "mod_hold.h", "mod_link.h", 
                    ]
LAYOUT += [
    ("ModBossCs.timer", "offsetof(ModBossCs, timer)", 0x84),
    ("ModBossCs.phase", "offsetof(ModBossCs, phase)", 0x86),
    ("ModBossCs.textWaiting", "offsetof(ModBossCs, textWaiting)", 0x87),
    ("ModBossCs.cam", "offsetof(ModBossCs, cam)", 0x0),
    ("ModBossCam.eyeTarget", "offsetof(ModBossCam, eyeTarget)", 0x2C),
    ("Player.csActor", "offsetof(Player, csActor)", 0x398),
    ("PLAYER_CSACTION_MOD_HOLD", "PLAYER_CSACTION_MOD_HOLD", 0x8C),
    ("PLAYER_CSACTION_WAIT", "PLAYER_CSACTION_WAIT", 0x7),
    ("Actor.world.rot.y", "offsetof(Actor, world.rot.y)", 0x32),
    ("Player.yaw", "offsetof(Player, yaw)", 0xAD4),
    ("MOD_HOLD_CUTSCENE", "MOD_HOLD_CUTSCENE", 0),
    # The hold taken through ModHold_Begin (gModHold, mod_hold.h): its owner and its kind
    ("ModHoldState.by", "offsetof(ModHoldState, by)", 0x0),
    ("ModHoldState.kind", "offsetof(ModHoldState, kind)", 0x6),
    ("MOD_HOLD_PENDING", "MOD_HOLD_PENDING", 2),
    ("MOD_HOLD_NONE_BYTE", "(u8)MOD_HOLD_NONE", 0xFF),
    ("Player.speedXZ", "offsetof(Player, speedXZ)", 0xAD0),
    # Whom Player talks to (Player_StartTalking hands msgCtx the actor)
    ("PlayState.msgCtx.talkActor", "offsetof(PlayState, msgCtx.talkActor)", 0x16948),
    ("Player.actionFunc", "offsetof(Player, actionFunc)", 0x748),
    # Whether Link's on his feet (Player's own: standing, turning, walking or running): Link's movement requests' state
    # (gModLinkMove, mod_link.h), and what's asked of his movement (a forced run and a speed floor)
    ("ModLinkMove.state", "offsetof(ModLinkMove, state)", 0xF),
    ("ModLinkMove.jump", "offsetof(ModLinkMove, jump)", 0x0),
    ("ModLinkMove.speedFloor", "offsetof(ModLinkMove, speedFloor)", 0x4),
    ("ModLinkMove.speedScale", "offsetof(ModLinkMove, speedScale)", 0x8),
    ("ModLinkMove.runYaw", "offsetof(ModLinkMove, runYaw)", 0xC),
    ("ModLinkMove.run", "offsetof(ModLinkMove, run)", 0xE),
    ("MODLINK_MOVE_ON_FEET", "MODLINK_MOVE_ON_FEET", 1),
    ("MODLINK_MOVE_AIRBORNE", "MODLINK_MOVE_AIRBORNE", 2),
    # The moves (the trial's Springs, MOD_DEV_SPRING): the rest of the requests, the rise of the jump Player last began
    # (jumpRise: the route's bounds), Link's contacts (gModLinkContacts: what he came down on, bumped or rolled into,
    # its window's, and the fall he landed from), a dash's state (gModLinkDash) and Player's own fall
    ("ModLinkMove.jumpCut", "offsetof(ModLinkMove, jumpCut)", 0x14),
    ("ModLinkMove.fallLimit", "offsetof(ModLinkMove, fallLimit)", 0x1C),
    ("ModLinkMove.fallScale", "offsetof(ModLinkMove, fallScale)", 0x20),
    ("ModLinkMove.bounce", "offsetof(ModLinkMove, bounce)", 0x24),
    ("ModLinkMove.jumpRise", "offsetof(ModLinkMove, jumpRise)", 0x30),
    ("ModLinkMove.jumpFlags", "offsetof(ModLinkMove, jumpFlags)", 0x36),
    ("ModLinkContacts.out", "offsetof(ModLinkContacts, out)", 0x0),
    ("ModLinkContacts.outFrame", "offsetof(ModLinkContacts, outFrame)", 0x60),
    ("ModLinkContacts.landed", "offsetof(ModLinkContacts, landed)", 0x64),
    ("ModLinkContacts.outCount", "offsetof(ModLinkContacts, outCount)", 0x68),
    ("ModLinkContacts.dropped", "offsetof(ModLinkContacts, dropped)", 0x6A),
    ("ModLinkContacts.bounced", "offsetof(ModLinkContacts, bounced)", 0x6B),
    ("ModLinkContact.actor", "offsetof(ModLinkContact, actor)", 0x0),
    ("ModLinkContact.speedY", "offsetof(ModLinkContact, speedY)", 0x4),
    ("ModLinkContact.id", "offsetof(ModLinkContact, id)", 0x8),
    ("ModLinkContact.kind", "offsetof(ModLinkContact, kind)", 0xA),
    ("ModLinkContact.solid", "offsetof(ModLinkContact, solid)", 0xB),
    ("sizeof(ModLinkContact)", "sizeof(ModLinkContact)", 0xC),
    ("MODLINK_CONTACTS_MAX", "MODLINK_CONTACTS_MAX", 4),
    ("ModLinkDashState.to", "offsetof(ModLinkDashState, to)", 0xC),
    ("ModLinkDashState.by", "offsetof(ModLinkDashState, by)", 0x18),
    ("ModLinkDashState.frames", "offsetof(ModLinkDashState, frames)", 0x1E),
    ("ModLinkDashState.left", "offsetof(ModLinkDashState, left)", 0x1F),
    ("ModLinkDashState.result", "offsetof(ModLinkDashState, result)", 0x20),
    # How far Link has fallen (Player's fall damage reads it)
    ("Player.fallDistance", "offsetof(Player, fallDistance)", 0xB6A),
    ("PlayState.colCtx.colHeader", "offsetof(PlayState, colCtx.colHeader)", 0x830),
    ("CollisionHeader.numVertices", "offsetof(CollisionHeader, numVertices)", 0xC),
    ("CollisionHeader.vtxList", "offsetof(CollisionHeader, vtxList)", 0x10),
    ("CollisionHeader.numPolygons", "offsetof(CollisionHeader, numPolygons)", 0x14),
    ("CollisionHeader.polyList", "offsetof(CollisionHeader, polyList)", 0x18),
    ("sizeof(CollisionPoly)", "sizeof(CollisionPoly)", 0x10),
    ("CollisionPoly.vtxData", "offsetof(CollisionPoly, vtxData)", 0x2),
    ("sizeof(Vec3s)", "sizeof(Vec3s)", 0x6),
]

# An actor's freeze (a stun held still)
LAYOUT_INCLUDES += [ "mod_boss_spawn.h"]
LAYOUT += [
    ("Actor.freezeTimer", "offsetof(Actor, freezeTimer)", 0x118),
]

# A pot of the game's, and the sword equipment's type (the save's own sword, read through the game's own masks)
LAYOUT_INCLUDES += [ "z_en_item00.h"]
LAYOUT += [
    ("ACTOR_OBJ_TSUBO", "ACTOR_OBJ_TSUBO", 0x82),
    ("EQUIP_TYPE_SWORD", "EQUIP_TYPE_SWORD", 0),
]

LAYOUT_INCLUDES += [
                     "mod_launch.h",
                    "overlays/actors/ovl_En_Bom/z_en_bom.h"]
LAYOUT += [
    ("EnItem00.unk152", "offsetof(EnItem00, unk152)", 0x152),
    ("EffectSs.type", "offsetof(EffectSs, type)", 0x5F),
]

# A bomb's fuse (EnBom.timer)
LAYOUT_INCLUDES += [ "overlays/actors/ovl_En_Bom/z_en_bom.h"]
LAYOUT += [
    ("EnBom.timer", "offsetof(EnBom, timer)", 0x1F0),
]

# Epona at a boss's gate, and a swimmer at a boss's cutscene: Link riding (Player's PLAYER_STATE1_800000 and his
# rideActor), the horse's request to let him off (EnHorse.stateFlags' ENHORSE_FLAG_6, which the kit's
# ModBoss_FreePlayer sets and the game only reads), the song that has Epona come in under him on a warp
# (QUEST_SONG_EPONA, with the game's gHorseIsMounted: Horse_SpawnOverworld), Link swimming (PLAYER_STATE1_8000000) and
# the scene's water (its collision header's water boxes, made virtual as the scene loads)
LAYOUT_INCLUDES += ["overlays/actors/ovl_En_Horse/z_en_horse.h"]
LAYOUT += [
    ("Player.rideActor", "offsetof(Player, rideActor)", 0x390),
    ("PLAYER_STATE1_800000", "PLAYER_STATE1_800000", 0x800000),
    ("PLAYER_STATE1_8000000", "PLAYER_STATE1_8000000", 0x8000000),
    ("ACTOR_EN_HORSE", "ACTOR_EN_HORSE", 0xD),
    ("EnHorse.stateFlags", "offsetof(EnHorse, stateFlags)", 0x1E8),
    ("EnHorse.action", "offsetof(EnHorse, action)", 0x144),
    ("ENHORSE_FLAG_6", "ENHORSE_FLAG_6", 0x40),
    ("EnHorse.animIndex", "offsetof(EnHorse, animIndex)", 0x20C),
    ("QUEST_SONG_EPONA", "QUEST_SONG_EPONA", 0xE),
    ("CollisionHeader.numWaterBoxes", "offsetof(CollisionHeader, numWaterBoxes)", 0x24),
    ("CollisionHeader.waterBoxes", "offsetof(CollisionHeader, waterBoxes)", 0x28),
    ("sizeof(WaterBox)", "sizeof(WaterBox)", 0x10),
    ("WaterBox.minPos", "offsetof(WaterBox, minPos)", 0x0),
    ("WaterBox.xLength", "offsetof(WaterBox, xLength)", 0x6),
    ("WaterBox.zLength", "offsetof(WaterBox, zLength)", 0x8),
]

# Saves: the mod's save area whole (src/mod_save.h: its version, the boss kit's three byte arrays, the place flags,
# the blades, the quests' nibbles), the save's owl and first-cycle bytes, the owls' activations, and an empty C button
LAYOUT += [
    ("SaveContext.save.saveInfo.modSave", "offsetof(SaveContext, save.saveInfo.modSave)", 0xE18),
    ("sizeof(ModSave)", "sizeof(ModSave)", 0x54),
    ("ModSave.version", "offsetof(ModSave, version)", 0x00),
    ("ModSave.bossStage", "offsetof(ModSave, bossStage)", 0x01),
    ("ModSave.bossCycle", "offsetof(ModSave, bossCycle)", 0x09),
    ("ModSave.bossForever", "offsetof(ModSave, bossForever)", 0x11),
    ("ModSave.bossStageMore", "offsetof(ModSave, bossStageMore)", 0x33),
    ("ModSave.bossCycleMore", "offsetof(ModSave, bossCycleMore)", 0x38),
    ("ModSave.bossForeverMore", "offsetof(ModSave, bossForeverMore)", 0x3D),
    ("ModSave.placeFlags", "offsetof(ModSave, placeFlags)", 0x19),
    ("ModSave.questSteps", "offsetof(ModSave, questSteps)", 0x44),
    ("ModSave.blade", "offsetof(ModSave, blade)", 0x29),
    ("ModSave.bladeOwned", "offsetof(ModSave, bladeOwned)", 0x2A),
    ("ModSave.bladeFlat", "offsetof(ModSave, bladeFlat)", 0x2C),
    ("MODBOSS_SAVE_FIRST", "MODBOSS_SAVE_FIRST", 8),
    ("SaveContext.save.isFirstCycle", "offsetof(SaveContext, save.isFirstCycle)", 0x5),
    ("SaveContext.save.isOwlSave", "offsetof(SaveContext, save.isOwlSave)", 0x23),
    ("SaveContext.save.saveInfo.playerData.threeDayResetCount",
     "offsetof(SaveContext, save.saveInfo.playerData.threeDayResetCount)", 0x2A),
    ("SaveContext.save.saveInfo.playerData.owlActivationFlags",
     "offsetof(SaveContext, save.saveInfo.playerData.owlActivationFlags)", 0x46),
    ("ITEM_NONE", "ITEM_NONE", 0xFF),
    ("EQUIP_SLOT_C_RIGHT", "EQUIP_SLOT_C_RIGHT", 3),
]

# The boss kit's rooms, adds and rewards (src/mod_boss_room.h) and its camera's state, as the trial's two bosses keep
# them (trial-boss-templates: the templates' structs, trial_layout's rows), and what their steps wait on: the boss
# kit's save flags, the themes' ends, the chest and the blue warp
LAYOUT += [
    ("ModBossCam.id", "offsetof(ModBossCam, id)", 0x0),
    ("SUB_CAM_ID_DONE", "SUB_CAM_ID_DONE", 0x0),
    ("ModBossRoom.num", "offsetof(ModBossRoom, num)", 0x0),
    ("ModBossRoom.inside", "offsetof(ModBossRoom, inside)", 0x4),
    ("ModBossRoom.sealed", "offsetof(ModBossRoom, sealed)", 0x8),
    ("ModBossRoom.holding", "offsetof(ModBossRoom, holding)", 0x9),
    ("ModBossRoom.clearPending", "offsetof(ModBossRoom, clearPending)", 0xA),
    ("ModBossMinions.actor", "offsetof(ModBossMinions, actor)", 0x0),
    ("ModBossMinions.count", "offsetof(ModBossMinions, count)", 0x30),
    ("MODBOSS_MINIONS_MAX", "MODBOSS_MINIONS_MAX", 0x8),
    ("ModBossClaim.actor", "offsetof(ModBossClaim, actor)", 0x0),
    ("ModBossClaim.traits", "offsetof(ModBossClaim, traits)", 0x8),
    ("sizeof(ModBossClaim)", "sizeof(ModBossClaim)", 0xC),
    ("MODBOSS_CLAIMS_MAX", "MODBOSS_CLAIMS_MAX", 0x10),
    ("ModBossReward.heartPos", "offsetof(ModBossReward, heartPos)", 0x0),
    ("ModBossReward.warpPos", "offsetof(ModBossReward, warpPos)", 0xC),
    ("ModBossReward.heartOut", "offsetof(ModBossReward, heartOut)", 0x1E),
    ("ModBossReward.warpOut", "offsetof(ModBossReward, warpOut)", 0x1F),
    ("ACTOR_DOOR_WARP1", "ACTOR_DOOR_WARP1", 0x38),
]
# The fill (route.py's FOREIGN_PARTS and the trial's proof piece): the segment table the proof piece's lists are walked
# against, and a piece's mark as the game reads it (MOD_FOREIGN_MARK: tools/fillkit.py's MARK_BASE, which writes it)
LAYOUT_INCLUDES += ["mod_foreign.h"]
LAYOUT += [
    ("NUM_SEGMENTS", "NUM_SEGMENTS", 16),
    ("MOD_FOREIGN_MARK(0)", "MOD_FOREIGN_MARK(0)", 0x57544600),
]
# The scene mailbox (z_mod_scene.c's gModSceneArrived, the bits carried into this scene and not yet taken:
# Game.scene_arrived) and a flashback's hand-offs (src/mod_scene.h: sent into the remembered scene, brought back, and
# brought back having seen it through)
LAYOUT_INCLUDES += ["mod_scene.h"]

# A scene as the game loaded it: the files (the scene's and the rooms', their holes a fill's pieces), the collision
# header's pointers the game makes virtual in place (Scene_CommandCollisionHeader), a polygon's surface type, the
# room's shape entries and the scene's animated materials as the game reads them
LAYOUT_INCLUDES += ["mod_scene_names.h"]
LAYOUT += [
    ("PlayState.sceneSegment", "offsetof(PlayState, sceneSegment)", 0xB0),
    ("PlayState.roomCtx.curRoom.segment", "offsetof(PlayState, roomCtx.curRoom.segment)", 0x186EC),
    ("PlayState.roomCtx.prevRoom.segment", "offsetof(PlayState, roomCtx.prevRoom.segment)", 0x18700),
    ("PlayState.roomCtx.curRoom.roomShape", "offsetof(PlayState, roomCtx.curRoom.roomShape)", 0x186E8),
    ("RoomShapeNormal.numEntries", "offsetof(RoomShapeNormal, numEntries)", 0x1),
    ("RoomShapeNormal.entries", "offsetof(RoomShapeNormal, entries)", 0x4),
    ("sizeof(RoomShapeDListsEntry)", "sizeof(RoomShapeDListsEntry)", 0x8),
    ("CollisionHeader.surfaceTypeList", "offsetof(CollisionHeader, surfaceTypeList)", 0x1C),
    ("sizeof(CollisionHeader)", "sizeof(CollisionHeader)", 0x2C),
    ("CollisionPoly.type", "offsetof(CollisionPoly, type)", 0x0),
    ("sizeof(SurfaceType)", "sizeof(SurfaceType)", 0x8),
    ("Actor.floorPoly", "offsetof(Actor, floorPoly)", 0x80),
    ("AnimatedMaterial.segment", "offsetof(AnimatedMaterial, segment)", 0x0),
    ("AnimatedMaterial.type", "offsetof(AnimatedMaterial, type)", 0x2),
    ("AnimatedMaterial.params", "offsetof(AnimatedMaterial, params)", 0x4),
    ("sizeof(AnimatedMaterial)", "sizeof(AnimatedMaterial)", 0x8),
    ("AnimatedMatColorParams.keyFrameCount", "offsetof(AnimatedMatColorParams, keyFrameCount)", 0x2),
    ("AnimatedMatColorParams.primColors", "offsetof(AnimatedMatColorParams, primColors)", 0x4),
    ("AnimatedMatColorParams.envColors", "offsetof(AnimatedMatColorParams, envColors)", 0x8),
]
# Player's states a bow's shot reads (Runner.fire_bow, Game.nocked_arrow: z_en_arrow.h)
LAYOUT_INCLUDES += [
                    "overlays/actors/ovl_En_Arrow/z_en_arrow.h"]
LAYOUT += [
    # Link aiming: in first person (PLAYER_STATE1_100000), an item that fires ready in his hands (PLAYER_STATE1_8)
    ("PLAYER_STATE1_100000", "PLAYER_STATE1_100000", 0x100000),
    ("PLAYER_STATE1_8", "PLAYER_STATE1_8", 0x8),
]
# The kit's notice for a piece of Ocarina of Time's that isn't in the ROM (mod_foreign.h), and the quest log
LAYOUT_INCLUDES += [ "mod_quest.h"]
LAYOUT += [
    ("MOD_FOREIGN_TEXT_NEEDS_OOT", "MOD_FOREIGN_TEXT_NEEDS_OOT", 0x3E6B),
]

# The body kit (src/mod_body.h, z_mod_body.c's gModBody: Game.body): its logic and its draw (body, shown, drawn), why a
# Become was refused and how the body last ended, the age row it made (a PlayerAgeProperties: his height and the size
# his animations are drawn at); the body-items kit's map (src/mod_body_item.h, gModBodyItem: Game.body_items)
LAYOUT_INCLUDES += ["mod_body.h", "mod_body_item.h", "mod_wear.h", "mod_foreign.h"]
LAYOUT += [
    ("ModBodyState.age", "offsetof(ModBodyState, age)", 0x0),
    ("ModBodyState.table", "offsetof(ModBodyState, table)", 0xDC),
    ("ModBodyState.body", "offsetof(ModBodyState, body)", 0xE8),
    ("ModBodyState.shown", "offsetof(ModBodyState, shown)", 0xE9),
    ("ModBodyState.drawn", "offsetof(ModBodyState, drawn)", 0xEA),
    ("ModBodyState.refused", "offsetof(ModBodyState, refused)", 0xEB),
    ("ModBodyState.ended", "offsetof(ModBodyState, ended)", 0xEC),
    ("ModBodyState.drawing", "offsetof(ModBodyState, drawing)", 0xED),
    ("sizeof(PlayerAgeProperties)", "sizeof(PlayerAgeProperties)", 0xDC),
    ("PlayerAgeProperties.ceilingCheckHeight", "offsetof(PlayerAgeProperties, ceilingCheckHeight)", 0x0),
    ("PlayerAgeProperties.unk_08", "offsetof(PlayerAgeProperties, unk_08)", 0x8),
    ("ModBodyItemState.lh", "offsetof(ModBodyItemState, roots[0])", 0x0),
    ("ModBodyItemState.rh", "offsetof(ModBodyItemState, roots[3])", 0x3),
    ("ModBodyItemState.sheath", "offsetof(ModBodyItemState, roots[4])", 0x4),
    ("ModBodyItemState.frames", "offsetof(ModBodyItemState, frames)", 0x6),
    ("ModBodyItemState.mapped", "offsetof(ModBodyItemState, mapped)", 0x8),
    ("ModBodyItemState.kit", "offsetof(ModBodyItemState, kit)", 0xC),
]
LAYOUT += [
    # His shield (Game.equipped_shield)
    ("Player.currentShield", "offsetof(Player, currentShield)", 0x144),
    ("EQUIP_TYPE_SHIELD", "EQUIP_TYPE_SHIELD", 1),
]

LAYOUT_INCLUDES += [ "mod_scene.h", "mod_give.h"]

LAYOUT_INCLUDES += ["mod_ability.h"]

LAYOUT += [
    ("ModBladeState.spinReady", "offsetof(ModBladeState, spinReady)", 0x5A),
]

# A game enemy's blow as the collision pass weighed it and its mass, the boss kit's blow counting
# (ModBossHealth.countHits) and its invincibility after a blow, and Link's sword at rest (Player.meleeWeaponState)
LAYOUT += [
    ("Actor.colChkInfo.damage", "offsetof(Actor, colChkInfo.damage)", 0xB8),
    ("Actor.colChkInfo.mass", "offsetof(Actor, colChkInfo.mass)", 0xB6),
    ("ModBossHealth.countHits", "offsetof(ModBossHealth, countHits)", 0xD),
    ("ModBossHealth.invincible", "offsetof(ModBossHealth, invincible)", 0x1A),
    ("Player.meleeWeaponState", "offsetof(Player, meleeWeaponState)", 0xADB),
]

# The spin's charge (Player.unk_B08, a charging spin's: from 0 to 1.0 with the Great Spin Attack learned, else 0.5),
# the chain kit's numbers (src/mod_link_chain.h), and a Chuchu
LAYOUT_INCLUDES += ["mod_link_chain.h"]
LAYOUT += [
    ("Player.unk_B08", "offsetof(Player, unk_B08)", 0xB08),
    ("WEEKEVENTREG_RECEIVED_GREAT_SPIN_ATTACK", "WEEKEVENTREG_RECEIVED_GREAT_SPIN_ATTACK", 0x1702),
    ("ACTOR_EN_SLIME", "ACTOR_EN_SLIME", 0x14A),
]

# An OWN body (one that draws itself: gModBody's own and move; gModBodyOwn, what its moves ask and its draw answers),
# the drive and what MoveEnd says of walls (gModLinkMove), one mask at a time (MOD_IS_MASK), and the kit's notice
# for Super Mario 64's pieces
LAYOUT_INCLUDES += ["mod_input.h", "mod_boss_combat.h",  
                    ]
LAYOUT += [
    ("ModBodyState.own", "offsetof(ModBodyState, own)", 0xF0),
    ("ModBodyState.move", "offsetof(ModBodyState, move)", 0xF8),
    ("ModBodyOwn.ask", "offsetof(ModBodyOwn, ask)", 0x0),
    ("ModBodyOwn.anim", "offsetof(ModBodyOwn, anim)", 0x14),
    ("ModBodyOwn.frame", "offsetof(ModBodyOwn, frame)", 0x16),
    ("ModBodyOwn.done", "offsetof(ModBodyOwn, done)", 0x18),
    ("ModBodyOwn.eyes", "offsetof(ModBodyOwn, eyes)", 0x19),
    ("ModBodyOwn.rows", "offsetof(ModBodyOwn, rows)", 0x1C),
    ("ModBodyOwn.drawn", "offsetof(ModBodyOwn, drawn)", 0x20),
    ("ModBodyOwn.head", "offsetof(ModBodyOwn, head)", 0x24),
    ("ModBodyOwn.fist", "offsetof(ModBodyOwn, fist)", 0x30),
    ("ModBodyOwn.foot", "offsetof(ModBodyOwn, foot)", 0x48),
    ("ModLinkMove.drive", "offsetof(ModLinkMove, drive)", 0x38),
    ("ModLinkDrive.flags", "offsetof(ModLinkDrive, flags)", 0x14),
    ("MODLINK_MOVE_WALL", "MODLINK_MOVE_WALL", 4),
    ("MOD_IS_MASK", "MOD_IS_MASK", 1 << 22),
    ("MOD_FOREIGN_TEXT_NEEDS_SM64", "MOD_FOREIGN_TEXT_NEEDS_SM64", 0x3EDD),
]

# Places on a body (Player's body parts, an actor's focus and feet) and the age row's voice
LAYOUT += [
    ("Player.bodyPartsPos", "offsetof(Player, bodyPartsPos)", 0xBEC),
    ("Actor.focus.pos", "offsetof(Actor, focus.pos)", 0x3C),
    ("Actor.shape.feetPos", "offsetof(Actor, shape.feetPos)", 0xD4),
    ("PlayerAgeProperties.voiceSfxIdOffset", "offsetof(PlayerAgeProperties, voiceSfxIdOffset)", 0x92),
]

# What Link can reach to interact with, the input arbiter's stick bit, and the fight's rules a step writes
# (gModBossRulesNow)
LAYOUT_INCLUDES += ["mod_ability.h", "mod_boss_rules.h"]
LAYOUT += [
    ("Player.interactRangeActor", "offsetof(Player, interactRangeActor)", 0x388),
    ("MODINPUT_STICK", "MODINPUT_STICK", 1 << 16),
    ("MOD_FIGHT_DEFAULT", "MOD_FIGHT_DEFAULT", 0),
    ("MOD_FIGHT_REFUSED", "MOD_FIGHT_REFUSED", 3),
    ("MODBOSS_RULES_MAX", "MODBOSS_RULES_MAX", 8),
    ("ModBossRulesState.rules", "offsetof(ModBossRulesState, rules)", 0),
    ("ModBossRule.kind", "offsetof(ModBossRule, kind)", 0),
    ("ModBossRule.id", "offsetof(ModBossRule, id)", 1),
    ("ModBossRule.inFight", "offsetof(ModBossRule, inFight)", 2),
    ("sizeof(ModBossRule)", "sizeof(ModBossRule)", 3),
]

# Link's movement kit's water, wall, touch and lock-on (gModLinkMove), the environment's hazard timer, and the age
# row's water depths
LAYOUT += [
    ("ModLinkMove.depth", "offsetof(ModLinkMove, depth)", 0x54),
    ("ModLinkMove.wallKind", "offsetof(ModLinkMove, wallKind)", 0x67),
    ("ModLinkMove.touch", "offsetof(ModLinkMove, touch)", 0x68),
    ("ModLinkMove.touchTop", "offsetof(ModLinkMove, touchTop)", 0x6C),
    ("ModLinkMove.target", "offsetof(ModLinkMove, target)", 0x70),
    ("MODLINK_MOVE_SWIMMING", "MODLINK_MOVE_SWIMMING", 32),
    ("MODLINK_MOVE_FLOOR", "MODLINK_MOVE_FLOOR", 64),
    ("MODLINK_MOVE_LOCKED", "MODLINK_MOVE_LOCKED", 128),
    ("TIMER_ID_ENV_HAZARD", "TIMER_ID_ENV_HAZARD", 5),
    ("PlayerAgeProperties.unk_24", "offsetof(PlayerAgeProperties, unk_24)", 0x24),
    ("PlayerAgeProperties.unk_28", "offsetof(PlayerAgeProperties, unk_28)", 0x28),
    ("PlayerAgeProperties.unk_2C", "offsetof(PlayerAgeProperties, unk_2C)", 0x2C),
    ("PlayerAgeProperties.unk_30", "offsetof(PlayerAgeProperties, unk_30)", 0x30),
]

# Player's own damage request (a knock back the play test asks as a blow would: func_800B8D10's fields), and the
# scene's title card no text box for a body's moves (MOD_LINK_NO_TEXT_BOX)
LAYOUT += [
    ("Player.unk_B74", "offsetof(Player, unk_B74)", 0xB74),
    ("Player.unk_B75", "offsetof(Player, unk_B75)", 0xB75),
    ("Player.unk_B76", "offsetof(Player, unk_B76)", 0xB76),
    ("Player.unk_B78", "offsetof(Player, unk_B78)", 0xB78),
    ("Player.unk_B7C", "offsetof(Player, unk_B7C)", 0xB7C),
    ("MOD_LINK_NO_TEXT_BOX", "MOD_LINK_NO_TEXT_BOX", 1 << 21),
    # (The item in his hands, Player's own)
    ("Player.heldItemAction", "offsetof(Player, heldItemAction)", 0x147),
    ("Player.itemAction", "offsetof(Player, itemAction)", 0x14A),
]

# An OWN body drawn as nothing while its actor or look comes in (gModBody.hidden)
LAYOUT += [
    ("ModBodyState.hidden", "offsetof(ModBodyState, hidden)", 0xEE),
]

LAYOUT += [
    ("SaveContext.magicCapacity", "offsetof(SaveContext, magicCapacity)", 0x3F2E),
]
# A vehicle's body as a blow leaves it (ModVehicleBody, src/mod_vehicle.h)
LAYOUT_INCLUDES += [   "mod_vehicle.h",
                    ]
LAYOUT += [
    ("ModVehicleBody.vehicle", "offsetof(ModVehicleBody, vehicle)", 0x0),
    ("ModVehicleBody.struck", "offsetof(ModVehicleBody, struck)", 0x21),
    ("ModVehicleBody.blowYaw", "offsetof(ModVehicleBody, blowYaw)", 0x22),
    ("ModVehicleBody.blowDamage", "offsetof(ModVehicleBody, blowDamage)", 0x24),
    ("ModVehicleBody.blowReact", "offsetof(ModVehicleBody, blowReact)", 0x26),
    ("ModVehicleBody.blowKnockback", "offsetof(ModVehicleBody, blowKnockback)", 0x28),
    ("ModVehicleBody.blowFlags", "offsetof(ModVehicleBody, blowFlags)", 0x2C),
]
# A chest's flags in the scene (ActorContext.sceneFlags.chest)
LAYOUT_INCLUDES += ["overlays/actors/ovl_Door_Ana/z_door_ana.h"]
LAYOUT += [
    ("ActorContext.sceneFlags.chest", "offsetof(ActorContext, sceneFlags.chest)", 0x1C8),
]


L = {name: value for name, _, value in LAYOUT}


def music_name(seq_id):
    """A main music id by its NA_BGM_ name (MUSIC's), or in hex"""
    for name in MUSIC:
        if L[name] == seq_id:
            return name
    return f"0x{seq_id:X}"

# The trial build's scenes, by their lines' names in src/mod_scenes.def (tools/kit.py trial writes them)
TRIAL_SCENES = ("mod_trial_hall", "mod_trial_dungeon", "mod_trial_field")
# The trial build's enemy (tools/kit.py trial: new-actor --kind enemy), by its actor table line
TRIAL_ENEMY = "En_Trial_Enemy"
# Its fight room's two enemies for the kit's own pieces (tools/trial/mod_trial_dungeon.py): the one hidden but to the
# Lens (its own switch flag) and the one a place flag of the trial's keeps dead (the cycle row tools/kit.py trial adds:
# place_row's name for it; test_playtest.py checks both are the description's)
TRIAL_LENS_ENEMY_FLAG = 0x04
TRIAL_ENEMY_KILLED = "MOD_PLACE_FLAG_EN_TRIAL_ENEMY_KILLED"
# The trial's imported models (6.6): its two actors (their slots the actor table's, in the trial's patch) and its object
# of the mod's own (src/mod_objects.def)
TRIAL_ACTORS = ("ACTOR_OBJ_TRIAL_CRATE", "ACTOR_OBJ_TRIAL_STATUE")
TRIAL_OBJECTS = ("OBJECT_MOD_TRIAL_STATUE",)
# The fill's proof piece in the trial (tools/kit.py trial's TRIAL_FOREIGN and _SPOT, test_playtest.py checks they're the
# same): the prop drawing a piece of Ocarina of Time's (new-actor --foreign), its piece and the display list it draws,
# and where its place line stands it in the Trial Field
TRIAL_FOREIGN = ("Obj_Trial_Oot", "oot_toki_objects", "SWORD_DL")
TRIAL_FOREIGN_SPOT = ("420,0,60", "0,0,0")
# The blade rest and the gossip stone in the Trial Field (tools/kit.py trial's TRIAL_REST_SPOT, TRIAL_GOSSIP and
# _SPOT, test_playtest.py checks they're the same): where their place lines put them and how they're turned (degrees),
# and the stone's actor and params
TRIAL_REST_SPOT = ("300,0,40", "0,0,0")
TRIAL_GOSSIP = ("ACTOR_EN_GS", "0x0FE0")
TRIAL_GOSSIP_SPOT = ("180,0,40", "0,90,0")
FIRST_MOD_OBJECT = 0x283  # The game's objects end at OBJECT_GI_MASK13, 0x282 (include/tables/object_table.h)
# Its wearer (the wear kit's actor ask: tools/kit.py trial's new-actor --kind prop --plain, its Draw asking
# MOD_WEAR_HEAD_MARKER), by its actor's name, and the Trial Hall's switch flag its update kills it on (test_playtest.py
# checks both are kit.py's)
TRIAL_WEARER = "Obj_Trial_Wearer"
TRIAL_WEARER_FLAG = 0x21
# The pull kit's things in the Trial Hall (tools/kit.py trial's TRIAL_GOLD_*, test_playtest.py checks they're the
# same): a pot and a tuft of grass that drop nothing and a green rupee, a recovery heart and a small magic jar, each
# (its place, its params) as its place line has it
TRIAL_GOLD_POT = ("-170,0,20", "0x112")
TRIAL_GOLD_GRASS = ("-170,0,-50", "0x1002")
TRIAL_GOLD_RUPEE = ("-170,0,140", "0")
TRIAL_GOLD_HEART = ("-170,0,170", "0x3")
TRIAL_GOLD_JAR = ("-170,0,100", "0xF")
# The launch kit's things in the Trial Field (tools/kit.py trial's TRIAL_PADDLE_*, test_playtest.py checks they're
# the same): a pot that drops nothing and a Cucco while the field's switch flag TRIAL_PADDLE_FLAG is set, a Mad Scrub
# while TRIAL_PADDLE_SCRUB_FLAG is, a bomb (its fuse lit) while TRIAL_PADDLE_BOMB_FLAG is, each (its place, its
# params) as its place line has it
TRIAL_PADDLE_FLAG, TRIAL_PADDLE_SCRUB_FLAG, TRIAL_PADDLE_BOMB_FLAG = 0x14, 0x15, 0x16
TRIAL_PADDLE_POT = ("620,0,120", "0x112")
TRIAL_PADDLE_CUCCO = ("620,0,320", "0")
TRIAL_PADDLE_SCRUB = ("720,0,220", "0")
TRIAL_PADDLE_BOMB = ("620,0,220", "0")
# The flash chain's enemies in the Trial Field (tools/kit.py trial's TRIAL_CHAIN_*, test_playtest.py checks they're the
# same): two Chuchus and the trial's enemy while the field's switch flag TRIAL_CHAIN_FLAG is set, each (actor, (its
# place, its params), its object or None, what) as its place line has it; Link's start ((x, y, z), yaw) facing away
TRIAL_CHAIN_FLAG = 0x17
TRIAL_CHAIN_ENEMIES = (("ACTOR_EN_SLIME", ("-420,0,-40", "0x0001"), None, "Chuchu"),
                       ("ACTOR_EN_SLIME", ("-220,0,-180", "0x0001"), None, "Chuchu"),
                       ("ACTOR_EN_TRIAL_ENEMY", ("-60,0,-20", "0"), None, "trial's enemy"))
TRIAL_CHAIN_SPOT = ((-740.0, 0.0, 80.0), 0xC000)
# A game person's talk in the trial (src/mod_voice.h): the bean seller (ACTOR_EN_MS, an entry of the Trial Hall's own
# list) and his own talk with beans in the pouch (z_en_ms.c: EnMs_Wait's offer 0x932, its question 0x933, his answer to
# No 0x934); the voice tools/kit.py trial gives him (new-voice TRIAL_MS: its text's define in src/mod_voice.h, its said
# flag new-voice's place row); his remake (new-actor --remake: its actor, its header and the switch flag its REPLACE
# line needs); and the Song of Time's refusal in the Trial Hall (new-game-song --say: its text's define in
# src/mod_song.h). test_playtest.py checks they're kit.py's
TRIAL_MS_TEXTS = (0x932, 0x933, 0x934)
TRIAL_VOICE_TEXT = "MOD_VOICE_TEXT_TRIAL_MS_1"
TRIAL_VOICE_SAID = "MOD_PLACE_FLAG_VOICE_TRIAL_MS_SAID"
TRIAL_REMAKE = "En_Trial_Remake"
TRIAL_REMAKE_HEADER = "overlays/actors/ovl_En_Trial_Remake/z_en_trial_remake.h"
TRIAL_REMAKE_FLAG = 0x22
# The bean seller's own line by name, which the remake says first (tools/kit.py trial's TRIAL_GAME_TEXT: its line of
# src/mod_game_texts.def, MODTALK_TEXT_PICKED)
TRIAL_GAME_TEXT = "TRIAL_MS_NO"
# A drop from a game enemy (tools/kit.py trial's trial_drop: its DROP line in the Trial Dungeon's fight room, the
# journal's row of the pickup's table, the quest step it needs)
TRIAL_DROP_ROW = "EN_MOD_PICKUP_JOURNAL"
PICKUP_HEADER = "overlays/actors/ovl_En_Mod_Pickup/z_en_mod_pickup.h"
TRIAL_GAME_SONG_TEXT = "MOD_GAME_SONG_TEXT_TRIAL_HALL_TIME"
# Its person (6.3: tools/kit.py trial's new-actor --kind npc): its actor's name, the header its texts are defined in,
# the texts the route waits on (its template's, tools/kit.py's NPC_TEXTS) and its gift's place flag
TRIAL_PERSON = "En_Trial_Person"
TRIAL_PERSON_HEADER = "overlays/actors/ovl_En_Trial_Person/z_en_trial_person.h"
TRIAL_PERSON_TEXTS = ("HELLO", "GIFT", "ALREADY", "SHOW", "SHOWN", "NOTHING", "HINT")
# Tatl's hint on an actor (C-up while Link targets it) is the message this plus its hint id (z_player.c's
# Player_ActionHandler_Talk: textId = hintId + 0x1900; test_playtest.py checks it there): the person's HINT, its header's
# MOD_EN_TRIAL_PERSON_HINT_ABOUT (new-text --tatl-hint), is read as that message
TATL_HINT_TEXT = 0x1900
TRIAL_PERSON_GIVEN = "MOD_PLACE_FLAG_EN_TRIAL_PERSON_GIVEN"
# The trial's ocarina song, by its line's name, and its teacher, by its actor's name (tools/kit.py trial: new-song
# TRIAL_SONG --teacher TRIAL_TEACHER; tools/playtest/test_playtest.py checks they're kit.py's), and the button each
# letter of a song's notes is (src/mod_songs.def)
TRIAL_SONG = "MOD_SONG_TRIAL_AIR"
TRIAL_TEACHER = "En_Trial_Bard"
SONG_BUTTONS = {"A": "A", "v": "CDOWN", ">": "CRIGHT", "<": "CLEFT", "^": "CUP"}
# The trial's minigame (6.10): its runner, his quest and his minigame's line, as tools/kit.py trial names them, and how
# far ahead of him his mark is (the template's <ACTOR>_MARK_DIST)
TRIAL_RUNNER = ("En_Trial_Runner", "MOD_QUEST_TRIAL_RUN", "MOD_GAME_EN_TRIAL_RUNNER")
TRIAL_MARK_DIST = 700
# The dash kit's trial pad (tools/kit.py trial's TRIAL_DASH: test_playtest.py checks they're its), how far it dashes Link
# and over how many frames
TRIAL_DASH = "En_Trial_Dash"
TRIAL_DASH_LENGTH, TRIAL_DASH_FRAMES = 300, 8
# Its header and source (the template's, tools/kit.py new-actor --kind minigame): its texts' defines (new-actor's
# MOD_TRIAL_RUNNER_TEXT_*: the offer, the win and the loss) and its rewards by score (sRewards)
TRIAL_RUNNER_HEADER = "overlays/actors/ovl_En_Trial_Runner/z_en_trial_runner.h"
TRIAL_RUNNER_SOURCE = "overlays/actors/ovl_En_Trial_Runner/z_en_trial_runner.c"
TRIAL_RUNNER_TEXTS = ("OFFER", "WON", "LOST")
# The game's box for a song the scene (or a minigame's rules: MODGAME_NO_SONGS) refuses (z_message.c: Message_Update's
# OCARINA_MODE_PROCESS_RESTRICTED_SONG; test_playtest.py checks it there), and the Song of Double Time's notes
# (gOcarinaSongButtons' OCARINA_SONG_DOUBLE_TIME, which QUEST_SONG_TIME lets Link play: checked as SONG_OF_TIME is)
RESTRICTED_SONG_TEXT = 0x1B95
# The journal the trial route reads (the mod's own: new-item JOURNAL --module quest, its C button
# ModQuest_ShowJournal), by its line's name in src/mod_items.def and its pouch flag (the save-flag registry's row
# new-item adds; test_playtest.py checks they're there), and the define of the trial's quest's one step's message
# (new-quest's, in src/mod_quest.h)
TRIAL_JOURNAL = "ITEM_MOD_JOURNAL"
TRIAL_JOURNAL_FLAG = "WEEKEVENTREG_MOD_POUCH_JOURNAL"
TRIAL_QUEST_TEXT = "MOD_QUEST_TEXT_TRIAL_RUN_1"
SONG_OF_DOUBLE_TIME = ">>AAvv"
# The game's Song of Soaring (OCARINA_SONG_SOARING, checked the same way): played out of the Temple, its map opened
SONG_OF_SOARING = "v<^v<^"
# The game's inverted Song of Time (OCARINA_SONG_INVERTED_TIME, checked the same way): its question about time's speed
INVERTED_SONG_OF_TIME = "vA>vA>"
# The trial's skeletons (6.7): the puppet (a rig in its own overlay) and the flower (its skeleton an object of the mod's
# own), their actors' structs and headers (the trial's layout checks their ModSkel is where the route reads it), and
# where each one's limbs are numbered (its skeleton's header: <PFX>_LIMB_MAX)
TRIAL_SKELETONS = ("ACTOR_OBJ_TRIAL_PUPPET", "ACTOR_OBJ_TRIAL_FLOWER")
TRIAL_SKELETON_OBJECTS = ("OBJECT_MOD_TRIAL_FLOWER",)
TRIAL_SKELETON_STRUCTS = ("ObjTrialPuppet", "ObjTrialFlower")
TRIAL_SKELETON_INCLUDES = ("overlays/actors/ovl_Obj_Trial_Puppet/z_obj_trial_puppet.h",
                           "overlays/actors/ovl_Obj_Trial_Flower/z_obj_trial_flower.h")
# Its body of the game's own (new-actor --body: tools/kit.py trial's Obj_Trial_Body, a prop animating the cow's
# skeleton, OBJECT_COW, which the Trial Field's object list loads): its actor, struct and header, and the cow's
# object and limb count as the game's header has them (the body's joint tables are COW_LIMB_MAX long)
TRIAL_BODY = "ACTOR_OBJ_TRIAL_BODY"
TRIAL_BODY_STRUCT = "ObjTrialBody"
TRIAL_BODY_INCLUDE = "overlays/actors/ovl_Obj_Trial_Body/z_obj_trial_body.h"
TRIAL_BODY_OBJECT = "OBJECT_COW"
TRIAL_SKELETON_HEADERS = {"ACTOR_OBJ_TRIAL_PUPPET": "src/overlays/actors/ovl_Obj_Trial_Puppet/trial_puppet_model.h",
                          "ACTOR_OBJ_TRIAL_FLOWER": "src/objects/object_mod_trial_flower/object_mod_trial_flower.h"}
# And where each one's skeleton and animations are written (the C tools/animkit.py wrote, which the play test reads
# back as the game does: skeleton_frames)
TRIAL_SKELETON_DATA = {"ACTOR_OBJ_TRIAL_PUPPET": "src/overlays/actors/ovl_Obj_Trial_Puppet/trial_puppet_model.inc.c",
                       "ACTOR_OBJ_TRIAL_FLOWER": "src/objects/object_mod_trial_flower/object_mod_trial_flower.c"}
# The trial's person's body (new-actor --kind npc as it comes starts on a rig of its own,
# tools/models/en_trial_person_body.py from tools/templates/rig.py.in, in its overlay): its header, its limbs' numbers
TRIAL_PERSON_BODY_HEADER = "src/overlays/actors/ovl_En_Trial_Person/en_trial_person_body_model.h"
# Its shopkeeper (6.4: tools/kit.py trial's new-actor --kind npc --schedule --shop, placed behind a counter in the
# Trial Hall): its actor's name, its header (its texts' defines, new-text's) and its source (its walk's points, the
# template's), the texts the route waits on (the template's, tools/kit.py's NPC_SHOP_TEXTS, and JOURNAL, the box of
# the item the trial adds) and that item's pouch flag (the save-flag registry's row)
TRIAL_SHOP = "En_Trial_Shop"
TRIAL_SHOP_HEADER = "overlays/actors/ovl_En_Trial_Shop/z_en_trial_shop.h"
TRIAL_SHOP_SOURCE = "overlays/actors/ovl_En_Trial_Shop/z_en_trial_shop.c"
TRIAL_SHOP_TEXTS = ("WELCOME", "POTION", "ARROWS", "HEART", "JOURNAL", "NO_ROOM", "NO_MONEY", "THANKS",
                    "SOLD_OUT", "CLOSED")
TRIAL_SHOP_ITEM_FLAG = "WEEKEVENTREG_MOD_POUCH_JOURNAL"
# Its piece of heart's sold flag (the place row tools/kit.py's place_row names for a shop: a keep row, sold once ever)
TRIAL_SHOP_HEART_SOLD = "MOD_PLACE_FLAG_EN_TRIAL_SHOP_SOLD"
# The trial's event (5.2: tools/kit.py trial's new-actor --kind event, in the dungeon's puzzle room): its place flag,
# set as its chest comes out (a cycle row: the Song of Time clears it), and the stone block a place line of the trial's
# adds beside it only once that flag is set (a line's need on a SAVED flag), in the room's south-east corner
TRIAL_EVENT_DONE = "MOD_PLACE_FLAG_OBJ_TRIAL_EVENT_DONE"
TRIAL_EVENT_BLOCK = (200.0, -550.0)
# The solid budget refused on purpose (solid-budget-measured): a piece of 64 polygons (tools/kit.py trial's
# new-solid), placed nine times in the Trial Field by place lines that hold only in the final hours, so the step that
# warps in then sees the kit refuse the pieces past the budget (9 x 64 is past 544 less the margins)
# Its two bosses (trial-boss-templates: tools/kit.py trial's new-actor --kind boss and --kind room_boss, each the
# template as it comes): their actors, their structs (the templates' headers, which the trial's layout reads: the
# fields their steps wait on, trial_layout's rows), the field boss's spot and the room boss's room and spot (tools/kit.py
# trial's TRIAL_BOSS_SPOT and TRIAL_ROOM_BOSS_SPOT: test_playtest.py checks they're its), and the template's numbers
# the steps work from: its health, its phases' lines (half and a quarter of it), its wall's radius, its challenge's
# reach, the room boss's health and its most Keese at once
TRIAL_BOSS, TRIAL_ROOM_BOSS = "Boss_Trial", "Boss_Trial_Room"
TRIAL_BOSS_STRUCTS = ("BossTrial", "BossTrialRoom")
TRIAL_BOSS_INCLUDES = ("overlays/actors/ovl_Boss_Trial/z_boss_trial.h",
                       "overlays/actors/ovl_Boss_Trial_Room/z_boss_trial_room.h")
TRIAL_BOSS_SPOT = ((-250, 0, -350), 0)
TRIAL_BOSS_ROOM, TRIAL_ROOM_BOSS_SPOT = 5, ((-500, 0, -580), 0)
# The templates' structs' fields the steps read, by their names (BossTrial.<field>: trial_layout gives each its offset,
# compiled by IDO in check.sh's trial copy against the headers new-actor wrote)
TRIAL_BOSS_FIELDS = {
    "BossTrial": {"hp": 0x89C, "arena": 0xC54, "cs": 0xB64, "fightState": 0x108E, "musicStarted": 0x1089, "theme": 0x108A,
                  "introSeen": 0x1088},
    "BossTrialRoom": {"room": 0x1FC, "hp": 0x8F4, "minions": 0x918, "cs": 0x94C, "arena": 0xA38, "reward": 0xD94,
                      "musicStarted": 0xDB9, "chestOut": 0xDBA, "rewardsOut": 0xDBB},
}
TRIAL_HEAVY = "MOD_SOLID_TRIAL_HEAVY"
TRIAL_HEAVY_SCENE = "SCENE_MOD_TRIAL_FIELD"
# The game's Song of Time (gOcarinaSongButtons' OCARINA_SONG_TIME, as a song line's letters: tools/check_songs.py reads
# them, and test_playtest.py checks these against it)
SONG_OF_TIME = ">Av>Av"

# ---------------------------------------------------------------------------------------------------------------------
# The ELF

class Elf:
    """An ELF32 big-endian file's symbols (every one: functions and data, local and global) and sections"""

    STT_OBJECT, STT_FUNC = 1, 2
    SHN_UNDEF = 0

    def __init__(self, path):
        self.path = path
        data = Path(path).read_bytes()
        if data[:4] != b"\x7fELF" or data[4] != 1 or data[5] != 2:
            raise ValueError(f"{path} isn't a 32-bit big-endian ELF")
        self.data = data
        shoff, = struct.unpack_from(">I", data, 0x20)
        shentsize, shnum, shstrndx = struct.unpack_from(">HHH", data, 0x2E)
        self.sections = []
        for i in range(shnum):
            name, kind, flags, addr, off, size, link, info, align, entsize = struct.unpack_from(
                ">IIIIIIIIII", data, shoff + i * shentsize)
            self.sections.append({"name": name, "type": kind, "flags": flags, "addr": addr, "off": off,
                                  "size": size, "link": link, "entsize": entsize, "info": info})
        names = self.sections[shstrndx]
        for s in self.sections:
            s["name"] = self._str(names["off"], s["name"])
        self.symbols = {}  # name -> (value, size, type, global)
        self.locals = {}  # name -> [(value, size, type)] (a static may be in several files)
        self.symtab = []  # Every symbol by its index, (info, section index): what a relocation names
        self.symbol_sections = {}  # A global symbol's section index (symbol_bytes)
        funcs = []
        for s in self.sections:
            if s["type"] != 2:  # SHT_SYMTAB
                continue
            strtab = self.sections[s["link"]]
            for i in range(s["size"] // 16):
                name, value, size, info, other, shndx = struct.unpack_from(">IIIBBH", data, s["off"] + i * 16)
                self.symtab.append((info, shndx))
                if shndx == self.SHN_UNDEF or name == 0:
                    continue
                name = self._str(strtab["off"], name)
                kind, bind = info & 0xF, info >> 4
                if kind == self.STT_FUNC:
                    funcs.append((value, size, name))
                if bind == 0:
                    self.locals.setdefault(name, []).append((value, size, kind))
                else:
                    self.symbols[name] = (value, size, kind, True)
                    self.symbol_sections[name] = shndx
        funcs.sort()
        self.func_addrs = [f[0] for f in funcs]
        self.funcs = funcs

    def _str(self, off, idx):
        end = self.data.index(b"\0", off + idx)
        return self.data[off + idx:end].decode(errors="replace")

    def find(self, name):
        """(address, size) of a symbol, a global one first, else a static of that name if there's only one; None"""
        if name in self.symbols:
            return self.symbols[name][:2]
        found = self.locals.get(name, [])
        if len(found) == 1:
            return found[0][:2]
        return None

    def addr(self, name):
        found = self.find(name)
        if found is None:
            raise KeyError(f"the symbol {name} isn't in {self.path}")
        return found[0]

    def func_at(self, addr):
        """'Function+0xOFF' for an address in a function the ELF has, or None"""
        i = bisect.bisect_right(self.func_addrs, addr) - 1
        if i < 0:
            return None
        start, size, name = self.funcs[i]
        end = start + size if size else (self.funcs[i + 1][0] if i + 1 < len(self.funcs) else start + 0x1000)
        if not start <= addr < end:
            return None
        return f"{name}+0x{addr - start:X}"

    def section(self, name):
        for s in self.sections:
            if s["name"] == name:
                return self.data[s["off"]:s["off"] + s["size"]]
        return None

    def symbol_bytes(self, name, n):
        """`n` bytes at a global symbol in the ELF's own copy of the section that holds it (its place in the section,
        from the section's address): the build's data as it linked it, never the ROM's. None for a symbol it hasn't,
        one in a section with no bytes (.bss), or `n` past its section's end"""
        if name not in self.symbols or name not in self.symbol_sections:
            return None
        value = self.symbols[name][0]
        shndx = self.symbol_sections[name]
        if shndx >= len(self.sections):
            return None
        sec = self.sections[shndx]
        if sec["type"] != 1 or not sec["addr"] <= value <= value + n <= sec["addr"] + sec["size"]:  # (SHT_PROGBITS)
            return None
        off = sec["off"] + value - sec["addr"]
        return self.data[off:off + n]

    SHT_REL, STT_SECTION, R_MIPS_HI16, R_MIPS_LO16 = 9, 3, 5, 6

    def statics_of(self, function, suffix=".bss"):
        """The addresses `function` reaches in a section named ...`suffix` through that section's own symbol: its own
        file's statics there. IDO gives a static no symbol and the build drops the debug info that names them, but it
        links with --emit-relocs, and a static is reached by a %hi/%lo pair against its section: each such pair in the
        function's code, read back from its instructions as linked"""
        found = self.find(function)
        if found is None:
            return []
        start, size = found
        out = set()
        for rel in self.sections:
            if rel["type"] != self.SHT_REL:
                continue
            code = self.sections[rel["info"]]
            if not code["addr"] <= start < code["addr"] + code["size"]:
                continue
            his = {}
            for i in range(rel["size"] // 8):
                offset, info = struct.unpack_from(">II", self.data, rel["off"] + 8 * i)
                if not start <= offset < start + size:
                    continue
                kind, sym = info & 0xFF, info >> 8
                if kind == self.R_MIPS_HI16:
                    his[sym] = offset
                elif kind == self.R_MIPS_LO16 and sym in his and sym < len(self.symtab):
                    info_, shndx = self.symtab[sym]
                    if (info_ & 0xF) != self.STT_SECTION or shndx >= len(self.sections) or \
                            not self.sections[shndx]["name"].endswith(suffix):
                        continue
                    hi, = struct.unpack_from(">I", self.data, code["off"] + his[sym] - code["addr"])
                    lo, = struct.unpack_from(">I", self.data, code["off"] + offset - code["addr"])
                    lo &= 0xFFFF
                    out.add(((hi & 0xFFFF) << 16) + (lo - 0x10000 if lo & 0x8000 else lo))
        return sorted(out)

# ---------------------------------------------------------------------------------------------------------------------
# The mod's own lists the route reads (never the ROM's)

def trial_person_texts(mod=MOD):
    """{name: text id} of the trial person's texts (TRIAL_PERSON_TEXTS), from its header's defines (new-text's)"""
    out = {}
    path = Path(mod) / "src" / TRIAL_PERSON_HEADER
    if not path.exists():
        return out
    upper = TRIAL_PERSON.upper()
    text = path.read_text()
    for name, value in re.findall(rf"^#define MOD_{upper}_TEXT_(\w+) (0x[0-9A-Fa-f]+)", text, re.M):
        if name in TRIAL_PERSON_TEXTS:
            out[name] = int(value, 16)
    hint = re.search(rf"^#define MOD_{upper}_HINT_ABOUT (0x[0-9A-Fa-f]+)", text, re.M)
    if hint:
        out["HINT"] = TATL_HINT_TEXT + int(hint.group(1), 16)
    return out

def header_define(mod, header, name):
    """A text's id, `name`'s define in src/<header> (new-text's), or None"""
    path = Path(mod) / "src" / header
    m = re.search(rf"^#define {name} (0x[0-9A-Fa-f]+)", path.read_text(), re.M) if path.exists() else None
    return int(m.group(1), 16) if m else None


def trial_voice(mod=MOD):
    """(its text's id, its said flag's row) of the trial's voice (new-voice TRIAL_MS), or None"""
    text = header_define(mod, "mod_voice.h", TRIAL_VOICE_TEXT)
    return None if text is None else (text, TRIAL_VOICE_SAID)

def trial_remake_texts(mod=MOD):
    """{name: text id} of the trial's remake's texts (the npc template's, new-actor's), from its header's defines"""
    path = Path(mod) / "src" / TRIAL_REMAKE_HEADER
    if not path.exists():
        return {}
    return {name: int(value, 16) for name, value in
            re.findall(rf"^#define MOD_{TRIAL_REMAKE.upper()}_TEXT_(\w+) (0x[0-9A-Fa-f]+)", path.read_text(), re.M)}

def game_text(mod, name):
    """The first message id of a line of src/mod_game_texts.def (MOD_GAME_TEXT_<name>), or None"""
    path = Path(mod) / "src/mod_game_texts.def"
    m = re.search(rf"^MOD_GAME_TEXT\({name}, \w+, (0x[0-9A-Fa-f]+), \d+\)", path.read_text(), re.M) \
        if path.exists() else None
    return int(m.group(1), 16) if m else None

def pickup_row(mod, name):
    """A row of the pickup's table by its name (its header's EN_MOD_PICKUP_* define: the DROP line's params), or None"""
    path = Path(mod) / "src" / PICKUP_HEADER
    m = re.search(rf"^#define {name} (\d+)$", path.read_text(), re.M) if path.exists() else None
    return int(m.group(1)) if m else None

def trial_game_song_text(mod=MOD):
    """The id of the Song of Time's refusal in the Trial Hall (new-game-song --say's text), or None"""
    return header_define(mod, "mod_song.h", TRIAL_GAME_SONG_TEXT)

def trial_shop_texts(mod=MOD):
    """{name: text id} of the trial shopkeeper's texts (TRIAL_SHOP_TEXTS), from its header's defines (new-text's)"""
    out = {}
    path = Path(mod) / "src" / TRIAL_SHOP_HEADER
    if not path.exists():
        return out
    upper = TRIAL_SHOP.upper()
    for name, value in re.findall(rf"^#define MOD_{upper}_TEXT_(\w+) (0x[0-9A-Fa-f]+)", path.read_text(), re.M):
        if name in TRIAL_SHOP_TEXTS:
            out[name] = int(value, 16)
    return out

# The trial shopkeeper's item boxes: the route answers each with its three choices (I'll buy it, Something else,
# No thanks)
TRIAL_SHOP_ITEM_BOXES = ("POTION", "ARROWS", "HEART", "JOURNAL")

def trial_shop_text_errors(mod):
    """What's wrong with the trial shopkeeper's texts as the route reads them (its header's defines), checked as
    trial_text_errors checks the person's: each the id of the message new-text wrote for it (the DEFINE_MESSAGE under
    the comment naming its define, in the trial's assets/text/mod_message_data.h), its items' boxes three-choice boxes
    and its own boxes plain ones. A source of its own, not the header compiled back to itself"""
    texts = trial_shop_texts(mod)
    data = (Path(mod) / "assets/text/mod_message_data.h").read_text()
    errors = []
    for name in TRIAL_SHOP_TEXTS:
        define = f"MOD_{TRIAL_SHOP.upper()}_TEXT_{name}"
        if name not in texts:
            errors.append(f"{mod}/src/{TRIAL_SHOP_HEADER} has no {define}: not a trial checkout")
            continue
        m = re.search(rf"^//[^\n]*\b{define} \([^\n]*\n\s*DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)"
                      r"(.*?)(?=^DEFINE_MESSAGE|^//|\Z)", data, re.M | re.S)
        if not m:
            errors.append(f"{define}: no message under a comment naming it in assets/text/mod_message_data.h")
        elif int(m.group(1), 16) != texts[name]:
            errors.append(f"{define} is 0x{texts[name]:04X}, but its message is {m.group(1)}")
        elif (name in TRIAL_SHOP_ITEM_BOXES) != ("THREE_CHOICE" in m.group(2)):
            errors.append(f"{define}'s message " + ("isn't a three-choice box: the route answers an item's box with its "
                          "three choices" if name in TRIAL_SHOP_ITEM_BOXES else "is a three-choice box: the route "
                          "takes only an item's box for one"))
    return errors

def check_shop_texts(mod):
    """--check-layout --trial's second half: the trial shopkeeper's texts (trial_shop_text_errors)"""
    errors = trial_shop_text_errors(mod)
    for error in errors:
        print(f"error: the trial shopkeeper's texts: {error}", file=sys.stderr)
    if errors:
        raise SystemExit(1)
    print(f"== the play test's trial shopkeeper: its {len(TRIAL_SHOP_TEXTS)} texts their messages, its "
          f"{len(TRIAL_SHOP_ITEM_BOXES)} items' boxes three-choice boxes")

def trial_shop_walk(mod=MOD):
    """The trial shopkeeper's walk and its evening spot, each [(x, y, z)] from its home (the template's s<Shape>Walk and
    s<Shape>Evening: x to its left, z ahead, MODPATH_FROM_HOME), from its source; None without them"""
    path = Path(mod) / "src" / TRIAL_SHOP_SOURCE
    if not path.exists():
        return None
    text = path.read_text()
    out = []
    for which in ("Walk", "Evening"):
        m = re.search(rf"^static Vec3s s\w+{which}\[\] = \{{(.*?)\}};", text, re.S | re.M)
        if not m:
            return None
        out.append([tuple(int(v) for v in point)
                    for point in re.findall(r"\{ *(-?\d+), *(-?\d+), *(-?\d+) *\}", m.group(1))])
    return tuple(out)

def trial_shop_stock(mod=MOD):
    """[{name, price, object}] of the trial shopkeeper's stock, from its source's table (sStock, the template's lines:
    item, price, its box's text MOD_EN_TRIAL_SHOP_TEXT_<name>, once, cond, its counter model's object, draw id), each
    by its box's name (TRIAL_SHOP_TEXTS) and its object's OBJECT_* name (None for one of the mod's items, 0)"""
    path = Path(mod) / "src" / TRIAL_SHOP_SOURCE
    text = path.read_text() if path.exists() else ""
    m = re.search(r"ModShopItem sStock\[\] = \{(.*?)\n\};", text, re.S)
    out = []
    for line in re.finditer(rf"\{{\s*\w+,\s*(\d+),\s*MOD_{TRIAL_SHOP.upper()}_TEXT_(\w+),\s*\w+,\s*\w+,\s*(\w+),",
                            m.group(1) if m else ""):
        out.append({"name": line.group(2), "price": int(line.group(1)),
                    "object": None if line.group(3) == "0" else line.group(3)})
    return out

def schedule_point(points, home, progress):
    """Where the schedule kit puts a person `progress` (0 to 1) along its path from its home (home: x, y, z, yaw):
    src/kit/mod_schedule.inc.c's ModSchedule_Point and _Along, straight from point to point at an even pace over the
    ground. (x, z)"""
    hx, _, hz, yaw = home
    s, c = math.sin(yaw * math.pi / 0x8000), math.cos(yaw * math.pi / 0x8000)
    world = [(hx + x * c + z * s, hz - x * s + z * c) for x, _, z in points]
    if len(world) == 1:
        return world[0]
    legs = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(world, world[1:])]
    at = max(0.0, min(1.0, progress)) * sum(legs)
    for i, d in enumerate(legs):
        if at <= d or i == len(legs) - 1:
            t = min(1.0, at / d) if d > 0 else 1.0
            (ax, az), (bx, bz) = world[i], world[i + 1]
            return ax + (bx - ax) * t, az + (bz - az) * t
        at -= d
    return world[-1]

def mod_scenes(mod=MOD):
    """{line name: (scene id, entrance scene)} of src/mod_scenes.def, in the order the game's tables take them"""
    out = {}
    path = Path(mod) / "src/mod_scenes.def"
    if not path.exists():
        return out
    i = 0
    for line in path.read_text().splitlines():
        m = re.match(r"\s*DEFINE_MOD_SCENE\(\s*(\w+)\s*,\s*(SCENE_MOD_\w+)", line)
        if m:
            out[m.group(1)] = (L["first mod scene"] + i, L["first mod entrance scene"] + i)
            i += 1
    return out

def trial_heavy_lines(mod=MOD):
    """How many place lines of the trial's (src/code/z_mod_place.c) add TRIAL_HEAVY's piece"""
    try:
        text = (Path(mod) / "src/code/z_mod_place.c").read_text()
    except OSError:
        return 0
    return len(re.findall(r"MODSOLID_PARAMS\(\s*" + TRIAL_HEAVY + r"\b", text))

def mod_actor_id(name, mod=MOD):
    """The actor id of the mod's actor `name` (DEFINE_ACTOR(name, ...)): its line's slot in the actor table, as
    tools/kit.py new-actor saved it into the patch (patches/0001-mod-hooks.patch). None if the patch has no such line"""
    patch = Path(mod) / "patches/0001-mod-hooks.patch"
    if not patch.exists():
        return None
    for line in patch.read_text(errors="replace").splitlines():
        m = re.match(r"\+/\* 0x([0-9A-Fa-f]+) \*/ DEFINE_ACTOR\w*\(\s*(\w+)\s*,", line)
        if m and m.group(2) == name:
            return int(m.group(1), 16)
    return None

def mod_actors(mod=MOD):
    """{ACTOR_*: id} of the mod's actors, from the actor table's lines the patch adds (`// Mod`, in their slots)"""
    path = Path(mod) / "patches/0001-mod-hooks.patch"
    if not path.exists():
        return {}
    return {m.group(2): int(m.group(1), 16) for m in re.finditer(
        r"^\+/\* 0x([0-9A-Fa-f]+) \*/ DEFINE_ACTOR\(\w+, (ACTOR_\w+),[^\n]*// Mod", path.read_text(), re.M)}

def mod_foreign(mod=MOD):
    """[name] of src/mod_foreign.def's pieces, in order (a line's place is its id, MOD_FOREIGN_<NAME>)"""
    path = Path(mod) / "src/mod_foreign.def"
    if not path.exists():
        return []
    return re.findall(r"^DEFINE_FOREIGN\(\s*(\w+)\s*,", path.read_text(), re.M)

def mod_pool(mod=MOD):
    """[name] of src/mod_pool.def's entries, in order (an entry's place is its bit in the item pool's mask)"""
    path = Path(mod) / "src/mod_pool.def"
    if not path.exists():
        return []
    return re.findall(r'^MOD_POOL\(\s*"([^"]+)"', path.read_text(), re.M)


def _fillkit():
    """tools/fillkit.py, the patcher (the fill table's one reader)"""
    tools = str(Path(__file__).resolve().parents[1])
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import fillkit  # noqa: PLC0415
    return fillkit

def foreign_program(mod, name):
    """A piece's committed program (tools/fills/<name>.fill), as numbers: {size, sha1, segments (the map's bits),
    roots [(name, offset, kind)]}, or None when it has none"""
    path = Path(mod) / "tools/fills" / f"{name}.fill"
    if not path.exists():
        return None
    fillkit = _fillkit()
    piece, _sources = fillkit.parse_program(path.read_text(), str(path))
    return {"size": piece.size, "sha1": piece.sha1, "segments": piece.segments, "roots": list(piece.roots)}

_SCENES = {}

def mod_scene(name, mod=MOD):
    """A scene of the mod's own's description (tools/scenes/<name>.py, read by tools/scenekit.py): its spawns, landmarks
    (scene.landmark(NAME): (x, y, z) and room), paths and exit floors, as its files were written from"""
    key = (str(mod), name)
    if key not in _SCENES:
        tools = str(Path(mod) / "tools")
        sys.path.insert(0, tools)
        try:
            import scenekit  # noqa: PLC0415
            _SCENES[key] = scenekit.load_description(Path(tools) / "scenes" / f"{name}.py")
        finally:
            sys.path.remove(tools)
    return _SCENES[key]

def scene_names(mod=MOD):
    """{define: value} of src/mod_scene_names.h: the mod's scenes' named spawns and landmarks"""
    path = Path(mod) / "src/mod_scene_names.h"
    if not path.exists():
        return {}
    return {m.group(1): int(m.group(2)) for m in re.finditer(r"^#define (MOD_\w+) (-?\d+)", path.read_text(), re.M)}

def fill_state(rom):
    """What the ROM file being played holds of the fill (docs/how-it-works.md, "Pieces of other games: the fill"),
    read from the file by tools/fillkit.py: its table's pieces (fillkit.table_summary: each one's name, id, size, sha1,
    games, its hole's place in the ROM and its state, filled or hollow), the ids it marks filled (`marked`) and the
    file's size (`rom_size`); names, numbers and hashes only. {"error": why, "pieces": [], "marked": []} when it can't
    be read (no file, or a ROM with no fill table: the self-test's)"""
    if not rom:
        return {"error": "no ROM file given", "pieces": [], "marked": []}
    try:
        data = Path(rom).read_bytes()
    except OSError as e:
        return {"error": f"{Path(rom).name}: {e.strerror}", "pieces": [], "marked": []}
    fillkit = _fillkit()
    data = fillkit.to_z64(data) or data
    try:
        state = fillkit.table_summary(data)
        _at, table = fillkit.find_table(data)
    except fillkit.FillError as e:
        return {"error": str(e), "pieces": [], "marked": []}
    state["marked"] = [i for i, p in enumerate(table.pieces) if table.marks[i] == L["MOD_FOREIGN_MARK(0)"] + p.id]
    state["rom_size"] = len(data)
    return state

def mod_objects(mod=MOD):
    """{OBJECT_MOD_*: id} of the mod's own objects, in the order of src/mod_objects.def, after the game's"""
    path = Path(mod) / "src/mod_objects.def"
    if not path.exists():
        return {}
    names = re.findall(r"^DEFINE_MOD_OBJECT\(\s*\w+\s*,\s*(\w+)\s*\)", path.read_text(), re.M)
    return {name: FIRST_MOD_OBJECT + i for i, name in enumerate(names)}

def mod_songs(mod=MOD):
    """[{song, notes, instrument, learned, does, entrance}] of src/mod_songs.def's lines, in order (a line's place is
    its id: from MOD_SONG_FIRST; its instrument MODSONG_OCARINA, Link's own, or an OCARINA_INSTRUMENT_*)"""
    path = Path(mod) / "src/mod_songs.def"
    if not path.exists():
        return []
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", path.read_text(), flags=re.S)
    return [dict(zip(("song", "notes", "instrument", "learned", "does", "entrance"), m.groups()))
            for m in re.finditer(r'MOD_SONG\(\s*(MOD_SONG_\w+),\s*"[^"]*",\s*"([^"]*)",\s*(\w+),\s*(\w+),\s*\w+,'
                                 r'\s*[^,]+,\s*(MODSONG_\w+),\s*(ENTRANCE\(\w+, \w+\)|0)', text)]

# The ocarina's buttons by a song's letters (OCARINA_BTN_*: the order sButtonToPitchMap keeps their pitches in)
SONG_BUTTON_INDEX = {"A": "OCARINA_BTN_A", "v": "OCARINA_BTN_C_DOWN", ">": "OCARINA_BTN_C_RIGHT",
                     "<": "OCARINA_BTN_C_LEFT", "^": "OCARINA_BTN_C_UP"}


def song_hold_frames(mod=MOD):
    """MODSONG_HOLD_FRAMES (src/code/z_mod_song.c): the frames a song of the mod's heard inside one the game writes as
    it runs (the scarecrow's) is held while Link might play on"""
    m = re.search(r"#define MODSONG_HOLD_FRAMES (\d+)", (Path(mod) / "src/code/z_mod_song.c").read_text())
    return int(m.group(1))

def mod_actor(mod, name):
    """An actor of the mod's id (its slot) by its name, from its line in the actor table as the patch adds it"""
    path = Path(mod) / "patches/0001-mod-hooks.patch"
    m = re.search(rf"^\+/\* 0x([0-9A-Fa-f]+) \*/ DEFINE_ACTOR\({re.escape(name)}, ", path.read_text(), re.M) \
        if path.exists() else None
    return int(m.group(1), 16) if m else None

def def_place(mod, path, macro, name):
    """The place of `name`'s line in one of the mod's .def lists (comments out), or None"""
    text = re.sub(r"//[^\n]*|/\*.*?\*/", "", (Path(mod) / path).read_text(), flags=re.S)
    names = [m.group(1) for m in re.finditer(rf"^\s*{macro}\(\s*(\w+)", text, re.M)]
    return names.index(name) if name in names else None


def talk_give_range(mod=MOD):
    """How far off the conversation kit offers a person's get-item (src/kit/mod_talk.inc.c's MODTALK_GIVE_RANGE): a
    gift asked for from further than this proves the kit's far-gift fix (offered from any distance as its box closes)"""
    text = (Path(mod) / "src/kit/mod_talk.inc.c").read_text()
    m = re.search(r"^#define MODTALK_GIVE_RANGE ([0-9.]+)f?", text, re.M)
    if not m:
        raise ValueError("src/kit/mod_talk.inc.c has no MODTALK_GIVE_RANGE")
    return float(m.group(1))

def trial_minigame(mod=MOD):
    """{actor, quest, game, mark} of the trial's minigame: its runner's actor id (his line of the actor table in the
    trial's patch: the slot new-actor gave him), his quest's place in src/mod_quests.def (its nibble of the save), his
    minigame's in src/mod_games.def (its best score's slot), and how far ahead of him his mark is. ValueError when the
    checkout has no trial minigame"""
    name, quest, game = TRIAL_RUNNER
    patch = (Path(mod) / "patches/0001-mod-hooks.patch").read_text()
    m = re.search(rf"^\+/\* 0x([0-9A-Fa-f]+) \*/ DEFINE_ACTOR\({name}, ACTOR_{name.upper()},", patch, re.M)
    q = def_place(mod, "src/mod_quests.def", "MOD_QUEST", quest)
    s = def_place(mod, "src/mod_games.def", "MOD_GAME", game)
    if m is None or q is None or s is None:
        raise ValueError(f"no {name} in the patch's actor table, {quest} in src/mod_quests.def or {game} in "
                         "src/mod_games.def")
    texts, rewards = trial_runner_texts(mod), trial_runner_rewards(mod)
    if set(texts) != set(TRIAL_RUNNER_TEXTS) or not rewards:
        raise ValueError(f"src/{TRIAL_RUNNER_HEADER} has texts {sorted(texts)}, not {list(TRIAL_RUNNER_TEXTS)}, or "
                         f"src/{TRIAL_RUNNER_SOURCE} no rewards (sRewards) of rupees")
    return {"actor": int(m.group(1), 16), "quest": q, "game": s, "mark": TRIAL_MARK_DIST, "texts": texts,
            "rewards": rewards}

def trial_journal(mod=MOD):
    """{item, slot, step} of the trial's journal: its item id and C slot (its line's place in src/mod_items.def past
    MOD_ITEM_ID_FIRST and MOD_POUCH_SLOT_FIRST) and its quest's step message (TRIAL_QUEST_TEXT, src/mod_quest.h); None
    without them"""
    defs, header = Path(mod) / "src/mod_items.def", Path(mod) / "src/mod_quest.h"
    place = def_place(mod, "src/mod_items.def", "MOD_ITEM", TRIAL_JOURNAL) if defs.exists() else None
    m = re.search(rf"^#define {TRIAL_QUEST_TEXT} (0x[0-9A-Fa-f]+)", header.read_text(), re.M) if header.exists() else None
    if place is None or m is None:
        return None
    return {"item": L["MOD_ITEM_ID_FIRST"] + place, "slot": L["MOD_POUCH_SLOT_FIRST"] + place,
            "step": int(m.group(1), 16)}

def mod_items(mod=MOD):
    """Each line of src/mod_items.def, in its order: {item, id, flag, icon, name, slot}: its ITEM_MOD_* name, its id,
    its pouch flag (the save-flag registry's name), its icon's and its name's texture symbols, and its pouch slot
    (MOD_POUCH_SLOT_FIRST plus its place)"""
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", (Path(mod) / "src/mod_items.def").read_text(), flags=re.S)
    out = []
    for m in re.finditer(r"^MOD_ITEM\(([^)]*)\)", text, re.M):
        cols = [c.strip() for c in m.group(1).split(",")]
        out.append({"item": cols[0], "id": int(cols[1], 0), "flag": cols[2], "icon": cols[5], "name": cols[6],
                    "slot": L["MOD_POUCH_SLOT_FIRST"] + len(out)})
    return out

def blade_columns(mod=MOD):
    """The blade registry's columns, by name in order: MOD_BLADE('s parameters as src/mod_blade.h defines it (every
    reader names the same, tools/check_blades.py)"""
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", (Path(mod) / "src/mod_blade.h").read_text(), flags=re.S)
    m = re.search(r"#define MOD_BLADE\(([^)]*)\)", text.replace("\\\n", " "))
    return [c.strip() for c in m.group(1).split(",")]

def blade_lines(mod=MOD):
    """Each line of src/mod_blades.def, in its order (its place is its id), read by its columns' names
    (blade_columns): {blade, item, owned, flags, look, flat, fx, fxFlat, awakensTo, icon, name}: its MOD_BLADE_*
    name, its item (ITEM_*, MOD_BLADE_ITEM_OWN or ITEM_NONE), its owned (MOD_BLADE_OWNED_*), its flags' names (a set),
    its look's and flat look's wears (MOD_WEAR_* or MOD_WEAR_NONE), its effects' actors whole and flat (ACTOR_* or
    "0"), the line a stomp awakens it into (MOD_BLADE_* or MOD_BLADE_NONE) and its icon's and name's texture symbols
    (NULL: the game's own)"""
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", (Path(mod) / "src/mod_blades.def").read_text(), flags=re.S)
    names = blade_columns(mod)
    out = []
    for m in re.finditer(r"^MOD_BLADE\(([^)]*)\)", text, re.M):
        cols = dict(zip(names, (c.strip() for c in m.group(1).split(","))))
        out.append({"blade": cols["blade"], "item": cols["item"], "owned": cols["owned"],
                    "flags": set(re.findall(r"MOD_BLADE_[A-Z_]+", cols["flags"])), "look": cols["look"],
                    "flat": cols["flat"], "fx": cols["fx"], "fxFlat": cols["fxFlat"], "awakensTo": cols["awakensTo"],
                    "icon": cols["icon"], "name": cols["name"]})
    return out

def wear_lines(mod=MOD):
    """{wear: {object, limb}} of src/mod_wears.def's lines: each MOD_WEAR_*'s object (OBJECT_*, MODWEAR_HOLDER_OBJECT:
    its holder's own, or MODWEAR_NO_OBJECT: nothing streamed) and the limb of its first body (PLAYER_LIMB_*)"""
    text = re.sub(r"/\*.*?\*/|//[^\n]*", "", (Path(mod) / "src/mod_wears.def").read_text(), flags=re.S)
    out = {}
    for m in re.finditer(r"^MOD_WEAR\(([^)]*)\)", text, re.M):
        cols = [c.strip() for c in m.group(1).split(",")]
        out[cols[0]] = {"object": cols[1], "limb": None}
    for m in re.finditer(r"^MOD_WEAR_AT\(([^)]*)\)", text, re.M):
        cols = [c.strip() for c in m.group(1).split(",")]
        if cols[0] in out and out[cols[0]]["limb"] is None:
            out[cols[0]]["limb"] = cols[2]
    return out

def trial_runner_texts(mod=MOD):
    """{name: text id} of the trial runner's texts (TRIAL_RUNNER_TEXTS), from his header's defines (new-actor's)"""
    path = Path(mod) / "src" / TRIAL_RUNNER_HEADER
    if not path.exists():
        return {}
    return {name: int(value, 16) for name, value in
            re.findall(r"^#define MOD_TRIAL_RUNNER_TEXT_(\w+) (0x[0-9A-Fa-f]+)", path.read_text(), re.M)
            if name in TRIAL_RUNNER_TEXTS}

def trial_runner_rewards(mod=MOD):
    """[(score, rupees)] of the trial runner's rewards by score, best first (the template's sRewards: the time left at
    the mark in tenths, the first line reached given), from his source; [] if one isn't rupees"""
    path = Path(mod) / "src" / TRIAL_RUNNER_SOURCE
    m = re.search(r"ModGameReward sRewards\[\] = \{(.*?)\n\};", path.read_text() if path.exists() else "", re.S)
    lines = re.findall(r"\{\s*(\d+),\s*(\w+),\s*(-?\d+),", m.group(1) if m else "")
    if any(kind != "MODGAME_REWARD_RUPEES" for _, kind, _ in lines):
        return []
    return [(int(score), int(what)) for score, _, what in lines]

def sfx_names(decomp=None):
    """{id: NA_SE_* name} of the game's sound effects, from the decomp's bank tables (include/tables/sfx/: each bank's
    ids from its base, include/sfx.h)"""
    tables = Path(decomp or MOD / "decomp") / "include/tables/sfx"
    names = {}
    for table, base in (("playerbank_table.h", 0x800), ("itembank_table.h", 0x1800),
                        ("environmentbank_table.h", 0x2800), ("enemybank_table.h", 0x3800),
                        ("systembank_table.h", 0x4800), ("ocarinabank_table.h", 0x5800),
                        ("voicebank_table.h", 0x6800)):
        if (tables / table).exists():
            text = re.sub(r"//[^\n]*|/\*.*?\*/", "", (tables / table).read_text(), flags=re.S)
            for i, name in enumerate(re.findall(r"DEFINE_SFX\(\s*\w+\s*,\s*(\w+)", text)):
                names[base + i] = name
    return names

def mod_sfx(mod=MOD):
    """{NA_SE_MOD_*: its id} of src/mod_sfx.def: each bank's first of the mod's (LAYOUT), then in its lines' order (a
    block's aliases, DEFINE_MOD_SFX_AS, too)"""
    out, count = {}, {}
    path = Path(mod) / "src/mod_sfx.def"
    if not path.exists():
        return out
    for m in re.finditer(r"^DEFINE_MOD_SFX(?:_AS)?\(\s*(\w+)\s*,\s*(\w+)", path.read_text(), re.M):
        bank, sfx_id = m.group(1), m.group(2)
        out[sfx_id] = L[f"first mod sfx {bank}"] + count.get(bank, 0)
        count[bank] = count.get(bank, 0) + 1
    return out

def seq0_symbols(elf_path):
    """{label: offset in sequence 0} of the build's sequence 0 (build/n64-us/assets/audio/sequences/seq_0.prg.o, beside
    the ELF), or {} without it"""
    path = Path(elf_path).parent / "assets/audio/sequences/seq_0.prg.o"
    if not path.exists():
        return {}
    seq = Elf(path)
    out = {name: found[0][0] for name, found in seq.locals.items() if len(found) == 1}
    out.update({name: v[0] for name, v in seq.symbols.items()})
    return out

def skeleton_limbs(mod, header):
    """A skeleton's limbs plus one (its header's <PFX>_LIMB_MAX: what SkelAnime's limbCount is), or None"""
    path = Path(mod) / header
    if not path.exists():
        return None
    # The enum's last word (tools/animkit.py limb_enum), not a limb's
    m = re.search(r"/\* 0x([0-9A-Fa-f]+) \*/ \w+_LIMB_MAX\s*\n\}", path.read_text())
    return int(m.group(1), 16) if m else None

def skeleton_frames(mod, c_file, count):
    """A skeleton's animations as the game plays them, read back from the C tools/animkit.py wrote (tools/animread.py,
    which the skeleton kit's own tests read it with): {frame count: [[joint table at frame 0, 1, ...], ...]} (one list
    per animation that long), each table `count` (x, y, z) entries, the root's place first, as SkelAnime_GetFrameData
    fills the actor's joint table; None if the file isn't there"""
    path = Path(mod) / c_file
    if not path.exists():
        return None
    sys.path.insert(0, str(Path(mod) / "tools"))
    try:
        import animread  # noqa: E402
    finally:
        sys.path.pop(0)
    return animread.frames(animread.parse_c(path.read_text()), count)

def entrance(entrance_scene, spawn=0):
    """ENTRANCE(scene, spawn) (include/z64scene.h)"""
    return ((entrance_scene & 0x7F) << 9) | ((spawn & 0x1F) << 4)

def boss_save_line(actor, mod=MOD):
    """(line, keep) of a boss's save line in src/code/z_mod_boss_spawn.c's sBossSaves, by its actor's name"""
    text = (Path(mod) / "src/code/z_mod_boss_spawn.c").read_text()
    m = re.search(r"sBossSaves\[\] = \{(.*?)\n\};", text, re.S)
    rows = re.findall(r"^\s*(?:/\*\s*\d+\s*\*/\s*)?\{\s*(ACTOR_\w+)\s*,\s*(MODBOSS_KEEP_\w+)", m.group(1) if m else "",
                      re.M)
    for i, (name, keep) in enumerate(rows):
        if name == actor:
            return i, keep
    raise KeyError(f"{actor} has no boss save line (sBossSaves, src/code/z_mod_boss_spawn.c)")

def actor_names(decomp):
    """{actor id: ovl_<Name>} of a decomp's actor table, in its order (include/tables/actor_table.h); {} without one"""
    path = Path(decomp) / "include/tables/actor_table.h"
    if not path.exists():
        return {}
    out = {}
    for m in re.finditer(r"^/\*\s*0x([0-9A-Fa-f]+)\s*\*/\s*DEFINE_ACTOR(?:_INTERNAL)?\(\s*(\w+)", path.read_text(),
                         re.M):
        out[int(m.group(1), 16)] = f"ovl_{m.group(2)}"
    return out

def save_flag(name, mod=MOD):
    """(offset in gSaveContext, mask) of a row of the save-flag registry (tools/mod_flags.py) by its name: a week event
    flag or bits of a byte, or a place flag"""
    sys.path.insert(0, str(Path(mod) / "tools"))
    try:
        import mod_flags  # noqa: E402
    finally:
        sys.path.pop(0)
    for row in mod_flags.ROWS:
        if row.name == name and row.kind in ("flag", "bits"):
            return L["SaveContext.save.saveInfo.weekEventReg"] + row.byte, row.mask
    for place in mod_flags.PLACES:
        if place.name == name:
            return L["SaveContext.save.saveInfo.modSave.placeFlags"] + (place.bit >> 3), 1 << (place.bit & 7)
    for row in getattr(mod_flags, "POUCHES", ()):
        if row.name == name:
            return L["SaveContext.save.saveInfo.modSave.pouchFlags"] + (row.bit >> 3), 1 << (row.bit & 7)
    raise KeyError(f"{name} isn't a row of tools/mod_flags.py")

def save_field(name, mod=MOD):
    """(offset in gSaveContext, bytes) of a `field` row of the save-flag registry (tools/mod_flags.py) by its first
    byte's name: a number kept in whole week event bytes, high byte first"""
    sys.path.insert(0, str(Path(mod) / "tools"))
    try:
        import mod_flags  # noqa: E402
    finally:
        sys.path.pop(0)
    for row in mod_flags.ROWS:
        if row.kind == "field" and row.byteName == name:
            return L["SaveContext.save.saveInfo.weekEventReg"] + row.byte, row.count
    raise KeyError(f"{name} isn't a field row of tools/mod_flags.py")

_MOD_FLAGS = {}  # tools/mod_flags.py of each checkout, by its path

def song_of_time_clears(name, mod=MOD):
    """Whether the Song of Time clears a place flag: its row's lifetime (tools/mod_flags.py's PLACES row by its name) is
    the cycle's (CYCLE), not a kept one (KEEP, KEEP_CRASH). Read from `mod`'s own registry (a trial checkout's has the
    trial's rows), loaded by its path"""
    path = Path(mod) / "tools/mod_flags.py"
    if path not in _MOD_FLAGS:
        spec = importlib.util.spec_from_file_location(f"mod_flags_{len(_MOD_FLAGS)}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _MOD_FLAGS[path] = module
    mod_flags = _MOD_FLAGS[path]
    for place in mod_flags.PLACES:
        if place.name == name:
            return place.lifetime == mod_flags.CYCLE
    raise KeyError(f"{name} isn't a place row of tools/mod_flags.py")

def mod_flags_of(mod=MOD):
    """`mod`'s own save-flag registry (tools/mod_flags.py), loaded by its path once (as song_of_time_clears loads it)"""
    path = Path(mod) / "tools/mod_flags.py"
    if path not in _MOD_FLAGS:
        spec = importlib.util.spec_from_file_location(f"mod_flags_{len(_MOD_FLAGS)}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        _MOD_FLAGS[path] = module
    return _MOD_FLAGS[path]

def lifetime_cells(mod=MOD):
    """[(name, week event byte, mask, lifetime)] of every row of the save-flag registry, a cell for each byte it takes
    (a field's every byte), RETIRED rows left out (the old place of a flag that moved: the game may own it, and only
    the migration reads it)"""
    flags = mod_flags_of(mod)
    return [(row.label(), byte, mask, row.lifetime) for row in flags.ROWS if row.lifetime != flags.RETIRED
            for byte, mask in row.cells()]

def retired_cells(mod=MOD):
    """[(name, week event byte, mask)] of the registry's RETIRED rows (what ModItem_OnSaveRead moves)"""
    flags = mod_flags_of(mod)
    return [(row.label(), byte, mask) for row in flags.ROWS if row.lifetime == flags.RETIRED
            for byte, mask in row.cells()]

def retired_moves(mod=MOD):
    """[(name, week event byte, mask, to)] of the registry's RETIRED rows, `to` the name of the row each moved to (a
    week event flag's, which ModItem_OnSaveRead moves to, or a place flag's, version 2's step: save_flag reads either)"""
    flags = mod_flags_of(mod)
    return [(row.label(), byte, mask, row.to) for row in flags.ROWS if row.lifetime == flags.RETIRED
            for byte, mask in row.cells()]

def boss_save_lines(mod=MOD):
    """[(actor, keep)] of src/code/z_mod_boss_spawn.c's sBossSaves, in its order (a line's place is its byte in
    modSave's bossStage, bossCycle and bossForever, or past MODBOSS_SAVE_FIRST their More arrays)"""
    text = (Path(mod) / "src/code/z_mod_boss_spawn.c").read_text()
    m = re.search(r"sBossSaves\[\] = \{(.*?)\n\};", text, re.S)
    return re.findall(r"^\s*(?:/\*\s*\d+\s*\*/\s*)?\{\s*(ACTOR_\w+)\s*,\s*(MODBOSS_KEEP_\w+)", m.group(1) if m else "",
                      re.M)

def quest_lines(mod=MOD):
    """[(quest, keep)] of src/mod_quests.def, in its order (a line's place is its nibble of modSave's questSteps)"""
    path = Path(mod) / "src/mod_quests.def"
    if not path.exists():
        return []
    return re.findall(r"^\s*MOD_QUEST\(\s*(\w+)\s*,\s*(MODQUEST_\w+)", path.read_text(), re.M)

def clock_time(minutes):
    """The game's time of day for `minutes` after midnight (include/z64save.h's CLOCK_TIME)"""
    return int(minutes * 0x10000 // (24 * 60)) & 0xFFFF

def cycle_minutes(day, time):
    """The cycle's clock in minutes since 6:00 of the first day (z_mod_timer.c's ModClock_CycleMinutes), from the
    save's day and time of day"""
    minutes = time * 24 * 60 // 0x10000
    return (min(max(day, 1), 4) - 1) * 24 * 60 + ((minutes - 6 * 60 + 24 * 60) % (24 * 60))


# ---------------------------------------------------------------------------------------------------------------------
# The game

CAUSES = {0: "an interrupt", 1: "a write to a read-only TLB page", 2: "a TLB miss on a load (a bad pointer read)",
          3: "a TLB miss on a store (a bad pointer written)", 4: "an address error on a load (unaligned or bad)",
          5: "an address error on a store (unaligned or bad)", 6: "a bus error on an instruction fetch",
          7: "a bus error on a load or store", 8: "a syscall", 9: "a breakpoint (a failed assertion)",
          10: "a reserved instruction", 11: "a coprocessor unusable", 12: "an arithmetic overflow", 13: "a trap",
          15: "a floating-point exception", 23: "a watchpoint"}

STATE_MAINS = (
    ("Play_Main", None, "play"),
    ("ConsoleLogo_Main", "GAMESTATE_CONSOLE_LOGO", "console logo"),
    ("TitleSetup_Main", "GAMESTATE_TITLE_SETUP", "title setup"),
    ("FileSelect_Main", "GAMESTATE_FILE_SELECT", "file select"),
    ("DayTelop_Main", "GAMESTATE_DAYTELOP", "day title"),
    ("MapSelect_Main", "GAMESTATE_MAP_SELECT", "map select"),
)

def s8(v):
    return v - 0x100 if v & 0x80 else v

def s32(v):
    return v - (1 << 32) if v & 0x80000000 else v

def s16(v):
    return v - 0x10000 if v & 0x8000 else v

def f32(word):
    return struct.unpack(">f", struct.pack(">I", word))[0]

class Game:
    """The game, read from RDRAM (mem: emu.Emulator's u8/u16/u32/read/write_*) by the build's symbols (elf)"""

    def __init__(self, mem, elf, mod=MOD):
        self.m = mem
        self.elf = elf
        self.mod = mod
        self.state_addr = None
        self.state_kind = None
        self.state_main = None
        self._flags = {}

    def sym(self, name):
        return self.elf.addr(name)

    # -------------------------------------------------------------------------------------------------------------
    # Heaps

    def arena(self, name, max_nodes=8192):
        """The heap `name` (an Arena symbol): {nodes, used, free, largest, second, ok, why, set_up} (`second` the next
        largest free block's size), walking its nodes. Not ok with set_up is a corrupt heap: a node without its magic,
        or past `max_nodes` nodes (a loop)"""
        m = self.m
        arena = self.sym(name)
        out = {"nodes": 0, "used": 0, "free": 0, "largest": 0, "second": 0, "ok": True, "why": None, "set_up": True}
        if not m.u8(arena + L["Arena.isInit"]):
            out["ok"], out["set_up"] = False, False
            out["why"] = "not set up"
            return out
        node = m.u32(arena + L["Arena.head"])
        seen = 0
        while node:
            if seen >= max_nodes:
                out["ok"], out["why"] = False, f"over {max_nodes} nodes (a loop?)"
                break
            if m.u16(node + L["ArenaNode.magic"]) != 0x7373:
                out["ok"], out["why"] = False, f"node 0x{node:08X} has a bad magic (the heap is corrupt)"
                break
            size = m.u32(node + L["ArenaNode.size"])
            if m.u16(node + L["ArenaNode.isFree"]):
                out["free"] += size
                if size > out["largest"]:
                    out["second"], out["largest"] = out["largest"], size
                else:
                    out["second"] = max(out["second"], size)
            else:
                out["used"] += size
            seen += 1
            node = m.u32(node + L["ArenaNode.next"])
        out["nodes"] = seen
        return out

    def heap_blocks(self, name, max_nodes=8192):
        """(payload address, size) of each block in use in the heap `name`, up to a node without its magic or past
        `max_nodes` nodes of either kind (a loop, of free nodes too, ends there: arena() says which it was, and the
        route's look at the heaps fails the run on it)"""
        m = self.m
        arena = self.sym(name)
        node = m.u32(arena + L["Arena.head"])
        out = []
        seen = 0
        while node and seen < max_nodes:
            if m.u16(node + L["ArenaNode.magic"]) != 0x7373:
                break
            if not m.u16(node + L["ArenaNode.isFree"]):
                out.append((node + L["sizeof(ArenaNode)"], m.u32(node + L["ArenaNode.size"])))
            seen += 1
            node = m.u32(node + L["ArenaNode.next"])
        return out

    # -------------------------------------------------------------------------------------------------------------
    # The game state

    def overlay_entry(self, table, index, size):
        return self.sym(table) + index * size

    def reloc(self, vram, ovl_index):
        """Where a game state overlay's function `vram` is in RAM, or None while the overlay isn't loaded"""
        ovl = self.sym("gGameStateOverlayTable") + ovl_index * L["sizeof(GameStateOverlay)"]
        loaded = self.m.u32(ovl + L["GameStateOverlay.loadedRamAddr"])
        if not loaded:
            return None
        return vram - self.m.u32(ovl + L["GameStateOverlay.vramStart"]) + loaded

    def mains(self):
        """{address of a game state's main function as it is now: its name}"""
        out = {}
        for func, ovl, kind in STATE_MAINS:
            found = self.elf.find(func)
            if found is None:
                continue
            addr = found[0] if ovl is None else self.reloc(found[0], L[ovl])
            if addr:
                out[addr] = kind
        return out

    def state(self):
        """(kind, address) of the running game state, or (None, None) between two"""
        m = self.m
        if self.state_addr is not None:
            try:
                if m.u32(self.state_addr + L["GameState.main"]) == self.state_main:
                    return self.state_kind, self.state_addr
            except Exception:  # noqa: BLE001
                pass
        self.state_addr = self.state_kind = self.state_main = None
        mains = self.mains()
        for block, size in self.heap_blocks("malloc_arena"):
            if size < 0xA4:
                continue
            main = m.u32(block + L["GameState.main"])
            if main in mains:
                self.state_addr, self.state_kind, self.state_main = block, mains[main], main
                break
        return self.state_kind, self.state_addr

    def kind(self):
        return self.state()[0]

    def frames(self):
        kind, addr = self.state()
        return self.m.u32(addr + L["GameState.frames"]) if addr else None

    def update_rate(self):
        """The frames an actor's animation of playSpeed 1 moves each game frame (SkelAnime_Update's updateRate,
        gFramerateDivisorThird: the game state's framerateDivisor / 3, 1 at the game's 20 a second; Player's own are a
        half's, never read here), or None with no game state"""
        kind, addr = self.state()
        return self.m.u8(addr + L["GameState.framerateDivisor"]) / 3.0 if addr else None

    def play(self):
        """The PlayState's address while play runs, else None"""
        kind, addr = self.state()
        return addr if kind == "play" else None

    def file_select(self):
        kind, addr = self.state()
        return addr if kind == "file select" else None

    # -------------------------------------------------------------------------------------------------------------
    # Play

    def scene(self):
        play = self.play()
        return s16(self.m.u16(play + L["PlayState.sceneId"])) if play else None

    def room(self):
        play = self.play()
        return s8(self.m.u8(play + L["PlayState.roomCtx.curRoom.num"])) if play else None

    def actors(self, category=None, max_each=400):
        """[(address, id, category, params)] of the actors in play, of one category or all"""
        play = self.play()
        if not play:
            return []
        m = self.m
        lists = play + L["PlayState.actorCtx"] + L["ActorContext.actorLists"]
        cats = range(L["ACTORCAT_MAX"]) if category is None else (category,)
        out = []
        for cat in cats:
            entry = lists + cat * L["sizeof(ActorListEntry)"]
            actor = m.u32(entry + L["ActorListEntry.first"])
            n = 0
            while actor and n < max_each:
                out.append((actor, s16(m.u16(actor + L["Actor.id"])), m.u8(actor + L["Actor.category"]),
                            s16(m.u16(actor + L["Actor.params"]))))
                actor = m.u32(actor + L["Actor.next"])
                n += 1
        return out

    def actor_count(self):
        play = self.play()
        return self.m.u8(play + L["PlayState.actorCtx"] + L["ActorContext.totalLoadedActors"]) if play else None

    def find_actors(self, actor_id, category=None):
        return [a for a in self.actors(category) if a[1] == actor_id]

    def actor_room(self, actor):
        """The room an actor belongs to (Actor.room): -1 for one spawned in all rooms, never unloaded with its room"""
        return s8(self.m.u8(actor + L["Actor.room"]))

    def actor_id(self, name):
        """An actor's id by its name (its ActorProfile, <Name>_Profile: the line of gActorOverlayTable that points at
        it), or None"""
        found = self.elf.find(name + "_Profile")
        table = self.elf.find("gActorOverlayTable")
        if found is None or table is None:
            return None
        size = L["sizeof(ActorOverlay)"]
        for i in range(table[1] // size):
            if self.m.u32(table[0] + i * size + L["ActorOverlay.profile"]) == found[0]:
                return i
        return None

    def pos(self, actor):
        base = actor + L["Actor.world.pos"]
        return tuple(f32(self.m.u32(base + 4 * i)) for i in range(3))

    def yaw(self, actor):
        return s16(self.m.u16(actor + L["Actor.shape.rot.y"]))

    def home_rot_z(self, actor):
        return s16(self.m.u16(actor + L["Actor.home.rot.z"]))

    def updating(self, actor):
        """Whether an actor still has an update: false from the frame Actor_Kill killed it, though it's still listed
        until the next frame"""
        return self.m.u32(actor + L["Actor.update"]) != 0

    def color_filter(self, actor):
        """(colorFilterParams, colorFilterTimer) of an actor: a blow's red flash is COLORFILTER_COLORFLAG_RED, on while
        the timer runs"""
        return self.m.u16(actor + L["Actor.colorFilterParams"]), self.m.u8(actor + L["Actor.colorFilterTimer"])

    def player(self):
        play = self.play()
        if not play:
            return None
        entry = play + L["PlayState.actorCtx"] + L["ActorContext.actorLists"] + \
            L["ACTORCAT_PLAYER"] * L["sizeof(ActorListEntry)"]
        return self.m.u32(entry + L["ActorListEntry.first"]) or None

    def link_pos(self):
        player = self.player()
        return self.pos(player) if player else None

    def msg_mode(self):
        play = self.play()
        return self.m.u8(play + L["PlayState.msgCtx.msgMode"]) if play else None

    def text_id(self):
        play = self.play()
        return self.m.u16(play + L["PlayState.msgCtx.currentTextId"]) if play else None

    def talk_actor_id(self):
        """The id of the actor Link talks to (msgCtx.talkActor, the one Player_StartTalking was handed), or None"""
        play = self.play()
        actor = self.m.u32(play + L["PlayState.msgCtx.talkActor"]) if play else 0
        return s16(self.m.u16(actor + L["Actor.id"])) if actor else None

    def title_card(self):
        """The scene's title card on arrival (msgMode MSGMODE_SCENE_TITLE_CARD_*, Message_DisplaySceneTitleCard): not a
        text box. It fades in, shows and fades out by its own timers (z_message.c), takes no button, and Link can act
        while it's up"""
        mode = self.msg_mode()
        return mode is not None and (L["MSGMODE_SCENE_TITLE_CARD_FADE_IN_BACKGROUND"] <= mode <=
                                     L["MSGMODE_SCENE_TITLE_CARD_FADE_OUT_BACKGROUND"])

    def text_box(self):
        """A text box is up (any message mode but none and the scene's title card): what B and A close"""
        mode = self.msg_mode()
        return mode is not None and mode != L["MSGMODE_NONE"] and not self.title_card()
    def text_end(self):
        """How the text box ends (TEXTBOX_ENDTYPE_*: a choice, the item prompt...), once it's printed"""
        play = self.play()
        return self.m.u8(play + L["PlayState.msgCtx.textboxEndType"]) if play else None

    def choice(self):
        """Where a choice box's cursor is (its first choice 0)"""
        play = self.play()
        return self.m.u8(play + L["PlayState.msgCtx.choiceIndex"]) if play else None

    def paused(self):
        play = self.play()
        return bool(play) and self.m.u16(play + L["PlayState.pauseCtx.state"]) != L["PAUSE_STATE_OFF"]

    def transition(self):
        """(trigger, mode) of play's transition: (0, 0) when there's none"""
        play = self.play()
        if not play:
            return None
        return (s8(self.m.u8(play + L["PlayState.transitionTrigger"])), self.m.u8(play + L["PlayState.transitionMode"]))

    def fade(self):
        """The transition's fade's strength (0 to 255) while play's transition is a fade (FBDEMO_FADE), else None"""
        play = self.play()
        if not play or self.m.u8(play + L["PlayState.transitionCtx.fbdemoType"]) != L["FBDEMO_FADE"]:
            return None
        return self.m.u8(play + L["PlayState.transitionCtx.instanceData.fade.color.a"])

    def cutscene(self):
        play = self.play()
        return self.m.u8(play + L["PlayState.csCtx.state"]) if play else None

    def link_held(self):
        """Link's cutscene action (a hold, a cutscene's): 0 when he's free"""
        player = self.player()
        return self.m.u8(player + L["Player.csAction"]) if player else None

    def link_speed(self):
        """Link's own speed along the ground (Player's speedXZ: what a reserved hold holds at 0)"""
        player = self.player()
        return f32(self.m.u32(player + L["Player.speedXZ"])) if player else None

    def link_hold_up(self):
        """(cutscene action, the actor holding him, his animation) of Link: the give kit's hold-up reads them"""
        player = self.player()
        if not player:
            return None
        m = self.m
        return (m.u8(player + L["Player.csAction"]), m.u32(player + L["Player.csActor"]),
                m.u32(player + L["Player.skelAnime.animation"]))


    def wear(self):
        """The wear kit (z_mod_wear.c): {worn, limbs, drawn, here}, the wears drawn on Link at his last draw (a bit each,
        by MOD_WEAR_* id) and the limbs they were on (a bit each, PLAYER_LIMB_*), and the things drawn on him and on
        something else (ModWear_DrawHere), counted"""
        base = self.sym("gModWear")
        return {"worn": self.m.u32(base + L["ModWearState.worn"]), "limbs": self.m.u32(base + L["ModWearState.limbs"]),
                "drawn": self.m.u16(base + L["ModWearState.drawn"]),
                "here": self.m.u16(base + L["ModWearState.drawnHere"])}

    def wear_look(self, object_id):
        """The wear kit's look of an object (OBJECT_MOD_*, by number): {started, buf, ready, keep, noRoom}, its stream
        begun this scene, its buffer, whether its object's in (a buffer, its DMA done), the frames left before it's let
        go and whether it was refused for room; or None while no slot holds it"""
        base = self.sym("gModWear") + L["ModWearState.looks"]
        for i in range(L["MODWEAR_LOOKS"]):
            look = base + i * L["sizeof(ModWearLook)"]
            if s16(self.m.u16(look + L["ModWearLook.objectId"])) != object_id:
                continue
            buf = self.m.u32(look + L["ModObjStream.buf"])
            return {"started": bool(self.m.u8(look + L["ModWearLook.started"])), "buf": buf,
                    "ready": bool(buf) and not self.m.u8(look + L["ModObjStream.loading"]),
                    "keep": self.m.u8(look + L["ModWearLook.keep"]),
                    "noRoom": bool(self.m.u8(look + L["ModWearLook.noRoom"]))}
        return None

    def set_wear_no_room(self, object_id, on=True):
        """The wear kit's look of an object (OBJECT_MOD_*, by number) marked refused for room (ModWearLook.noRoom), as a
        stream refused for room leaves it: asked again, it's no look (ModWear_LookBuf NULL) until it's let go, which
        clears the mark and frees its buffer. Whether a slot held it"""
        base = self.sym("gModWear") + L["ModWearState.looks"]
        for i in range(L["MODWEAR_LOOKS"]):
            look = base + i * L["sizeof(ModWearLook)"]
            if s16(self.m.u16(look + L["ModWearLook.objectId"])) == object_id:
                self.m.write_u8(look + L["ModWearLook.noRoom"], 1 if on else 0)
                return True
        return False


    def blade(self):
        """The blade registry (z_mod_blade.c) and the save's blades (mod_save.h): {chosen, owned, flat, flatSword,
        inHand, shownB, swings, refused, stomped, stompAnswer, stomps, laid, laidForm, mends, spinReady}, the line chosen
        (modSave.blade), the lines owned and flat (a bit each by line), the sword of his own that was stomped flat
        (modSave.bladeFlatSword, EQUIP_VALUE_SWORD_*: his own line is flat only while it's his sword), the line in
        Link's hand at his last draw (-1: none), the one B's icon shows, the swings begun, the lines the fight refuses
        (a bit each), the blade note not yet taken (-1: none), the last stomp's answer (MOD_BLADE_STOMP_*), the stomps
        counted, the line laid on a blade rest (-1: none) with the form it was laid in, the flat blades mended
        (counted), and whether the line's fx said a charged spin may be taken over this frame (the registry's spin
        mark, cleared each frameInput)"""
        base, save = self.sym("gModBlade"), self.save_base()
        return {"chosen": self.m.u8(save + L["SaveContext.save.saveInfo.modSave.blade"]),
                "owned": self.m.u16(save + L["SaveContext.save.saveInfo.modSave.bladeOwned"]),
                "flat": self.m.u16(save + L["SaveContext.save.saveInfo.modSave.bladeFlat"]),
                "flatSword": self.m.u8(save + L["SaveContext.save.saveInfo.modSave.bladeFlatSword"]),
                "inHand": s8(self.m.u8(base + L["ModBladeState.inHand"])),
                "shownB": s8(self.m.u8(base + L["ModBladeState.shownB"])),
                "swings": self.m.u16(base + L["ModBladeState.swings"]),
                "refused": self.m.u16(base + L["ModBladeState.refused"]),
                "stomped": s8(self.m.u8(base + L["ModBladeState.stomped"])),
                "stompAnswer": s8(self.m.u8(base + L["ModBladeState.stompAnswer"])),
                "stomps": self.m.u16(base + L["ModBladeState.stomps"]),
                "laid": s8(self.m.u8(base + L["ModBladeState.laid"])),
                "laidForm": s8(self.m.u8(base + L["ModBladeState.laidForm"])),
                "mends": self.m.u16(base + L["ModBladeState.mends"]),
                "spinReady": self.m.u8(base + L["ModBladeState.spinReady"])}

    def spin_charge(self):
        """Link's spin attack's charge (Player.unk_B08 while he charges one: rising to its top, spin_cap's)"""
        player = self.player()
        return f32(self.m.u32(player + L["Player.unk_B08"])) if player else 0.0

    def spin_cap(self):
        """(top, full) of the spin's charge: where Player stops it (1.0 with the Great Spin Attack learned, 0.5
        without) and where the registry takes a charged spin over from (ModBlade_SpinFull: 0.85 or 0.45)"""
        flag = L["WEEKEVENTREG_RECEIVED_GREAT_SPIN_ATTACK"]
        return (1.0, 0.85) if self.week(flag >> 8) & (flag & 0xFF) else (0.5, 0.45)


    def set_blade_note(self, blade, answer):
        """The blade note written as a stomp leaves it (ModBlade_Stomp: the line, gModBlade.stomped, and its answer,
        stompAnswer), for its taker to take on its next update"""
        base = self.sym("gModBlade")
        self.m.write_u8(base + L["ModBladeState.stomped"], blade & 0xFF)
        self.m.write_u8(base + L["ModBladeState.stompAnswer"], answer & 0xFF)

    def set_own_sword(self, value):
        """Link's own sword written as the smithy leaves it: the equipment's sword (EQUIP_VALUE_SWORD_*) and human B's
        item (ITEM_SWORD_KOKIRI on, or none)"""
        base = self.save_base()
        at = base + L["SaveContext.save.saveInfo.equips.equipment"]
        self.m.write_u16(at, (self.m.u16(at) & ~0xF) | (value & 0xF))
        item = L["ITEM_SWORD_KOKIRI"] + value - L["EQUIP_VALUE_SWORD_KOKIRI"] if value else L["ITEM_NONE"]
        self.m.write_u8(base + L["SaveContext.save.saveInfo.equips.buttonItems"] + L["EQUIP_SLOT_B"], item)


    def blade_struck(self):
        """The blade registry's struck notes (mod_blade.h's ModBladeStruck, written by its onHit): {frame, notes},
        the game frame they're of and each {id, kind, blade} (an actor id, MOD_BLADE_STRUCK_*, the line that struck it)"""
        base = self.sym("gModBlade")
        notes = []
        for i in range(min(self.m.u8(base + L["ModBladeState.numStruck"]), L["MOD_BLADE_STRUCK_MAX"])):
            note = base + L["ModBladeState.struck"] + i * L["sizeof(ModBladeStruck)"]
            notes.append({"id": self.m.u16(note + L["ModBladeStruck.id"]),
                          "kind": self.m.u8(note + L["ModBladeStruck.kind"]),
                          "blade": s8(self.m.u8(note + L["ModBladeStruck.blade"]))})
        return {"frame": self.m.u32(base + L["ModBladeState.struckFrame"]), "notes": notes}


    def set_blades(self, chosen=None, owned=None, flat=None, flat_sword=None):
        """The save's blade chosen (MOD_BLADE_*, by number), the lines owned and flat (a bit each by line) and the game's
        sword its own line was flattened as (EQUIP_VALUE_SWORD_*, 0 none), as the blade registry keeps them
        (ModBlade_Choose, _Give, _SetFlat): in RAM, the B icon put right at the registry's next frame. His own line's
        flat bit stays only while `flat_sword` is his sword (own_sword): its frameInput clears it otherwise"""
        save = self.save_base()
        if flat_sword is not None:
            self.m.write_u8(save + L["SaveContext.save.saveInfo.modSave.bladeFlatSword"], flat_sword)
        if owned is not None:
            self.m.write_u16(save + L["SaveContext.save.saveInfo.modSave.bladeOwned"], owned)
        if flat is not None:
            self.m.write_u16(save + L["SaveContext.save.saveInfo.modSave.bladeFlat"], flat)
        if chosen is not None:
            self.m.write_u8(save + L["SaveContext.save.saveInfo.modSave.blade"], chosen)

    def equipped_shield(self):
        """Link's shield as Player has it (Player.currentShield: PLAYER_SHIELD_*), or None without him"""
        player = self.player()
        return self.m.u8(player + L["Player.currentShield"]) if player else None

    def set_equipped_shield(self, value):
        """Link's shield (PLAYER_SHIELD_*) written as the pause menu's choice leaves it: the save's equipment (through
        the game's own masks, gEquipMasks and gEquipShifts) and Player's (Player_SetEquipmentData's currentShield).
        His models take it at their next change (a sword drawn or put away)"""
        kind = L["EQUIP_TYPE_SHIELD"]
        mask = self.m.u16(self.sym("gEquipMasks") + 2 * kind)
        shift = self.m.u8(self.sym("gEquipShifts") + kind)
        at = self.save_base() + L["SaveContext.save.saveInfo.equips.equipment"]
        self.m.write_u16(at, (self.m.u16(at) & ~mask) | ((value << shift) & mask))
        player = self.player()
        if player:
            self.m.write_u8(player + L["Player.currentShield"], value)

    def first_person(self):
        """Whether Link is in first person (PLAYER_STATE1_100000: C-Up's look, or an item aimed from his eyes)"""
        player = self.player()
        return bool(player) and bool(self.m.u32(player + L["Player.stateFlags1"]) & L["PLAYER_STATE1_100000"])

    def own_sword(self):
        """Link's own sword (EQUIP_VALUE_SWORD_*: the blade registry's OWN_SWORD, GET_CUR_EQUIP_VALUE), the save's
        equipment read through the game's own masks (gEquipMasks, gEquipShifts)"""
        sword = L["EQUIP_TYPE_SWORD"]
        mask = self.m.u16(self.sym("gEquipMasks") + 2 * sword)
        shift = self.m.u8(self.sym("gEquipShifts") + sword)
        return (self.m.u16(self.save_base() + L["SaveContext.save.saveInfo.equips.equipment"]) & mask) >> shift


    def effect_count(self, kind):
        """How many soft sprites of `kind` (an EffectSsType: EFFECT_SS_*) are alive now, or None"""
        found = self.elf.find("sEffectSsInfo")
        if not found or not self.play():
            return None
        m = self.m
        table = m.u32(found[0] + L["EffectSsInfo.table"])
        size = m.u32(found[0] + L["EffectSsInfo.tableSize"])
        if not table or not 0 < size <= 1000:
            return None
        each, life, at = L["sizeof(EffectSs)"], L["EffectSs.life"], L["EffectSs.type"]
        data = m.read(table, size * each)
        return sum(1 for i in range(size) if struct.unpack_from(">h", data, i * each + life)[0] != -1 and
                   data[i * each + at] == kind)

    def holds(self):
        """The kit's owned holds on actors (z_mod_actor.c's gModActorHolds, ModActor_Take): {actor's address: its
        holder (MOD_ACTOR_HOLD_*)}, the slots in use (one whose actor has gone is forgotten as its owner next asks)"""
        base = self.sym("gModActorHolds")
        out = {}
        for i in range(L["MOD_ACTOR_HOLDS_MAX"]):
            hold = base + i * L["sizeof(ModActorHold)"]
            owner = self.m.u8(hold + L["ModActorHold.owner"])
            if owner:
                out[self.m.u32(hold + L["ModActorHold.actor"])] = owner
        return out

    def b_icon(self):
        """The bytes of B's icon in the interface's icon buffer (EQUIP_SLOT_B's place), or None"""
        return self.c_icon(L["EQUIP_SLOT_B"])

    def hud_hints(self):
        """The HUD's stack of hints (z_mod_hud.c, ModHud_Hint): {frame, asked}, the last frame any was asked for in
        (sHintFrame, the game state's frames) and whether that's this frame (the count, sNumHints, is put back to 0 as
        the interface draws them, so it's never read but mid-frame)"""
        frame = self.m.u32(self.sym("sHintFrame"))
        return {"frame": frame, "asked": frame == self.frames()}

    def object_size(self, name):
        """An object's size (`name` its file's, object_in: its segment's in the ROM, the ELF's _<name>SegmentRomStart
        and End: what ModObjStream takes for it), or None"""
        try:
            return self.sym(f"_{name}SegmentRomEnd") - self.sym(f"_{name}SegmentRomStart")
        except KeyError:
            return None


    def wear_mask(self, mask):
        """The mask Link wears written, Player's and the save's (Player.currentMask and save.equippedMask, as putting it
        on leaves them: a save keeps it, and Player's init puts it back on)"""
        self.set_mask(mask)
        self.m.write_u8(self.save_base() + L["SaveContext.save.equippedMask"], mask)

    def boss_bars(self):
        """The kit's health bars on the screen (gModBossHud: z_mod_boss_show.c), each {boss, health, max, shown, linger,
        alpha, notches (along the bar, 0 none), shielded, named (the kit's one name is over it: gModBossBarNameKey's),
        nameHeight, nameInk (its copy's pixels with any alpha: gModBossBarName, read from the ROM)}, a bar
        with no boss left out"""
        m, out = self.m, []
        key, height = m.u32(self.sym("gModBossBarNameKey")), m.u8(self.sym("gModBossBarNameHeight"))
        name = self.sym("gModBossBarName")
        ink = sum(1 for b in m.read(name, L["MOD_BOSS_BAR_NAME_WIDTH"] * height) if b & 0xF) if height else 0
        for i in range(L["MOD_BOSS_BARS"]):
            hud = self.sym("gModBossHud") + i * L["sizeof(ModBossHud)"]
            boss = m.u32(hud + L["ModBossHud.boss"])
            if not boss:
                continue
            out.append({"boss": boss, "health": s16(m.u16(hud + L["ModBossHud.health"])),
                        "max": s16(m.u16(hud + L["ModBossHud.maxHealth"])),
                        "shown": f32(m.u32(hud + L["ModBossHud.shown"])),
                        "linger": s16(m.u16(hud + L["ModBossHud.linger"])),
                        "alpha": s16(m.u16(hud + L["ModBossHud.alpha"])),
                        "notches": [m.u8(hud + L["ModBossHud.notchAt"] + n) for n in range(L["MOD_BOSS_BAR_NOTCHES"])],
                        "shielded": bool(m.u8(hud + L["ModBossHud.shielded"])),
                        "named": key == boss, "nameHeight": height if key == boss else 0,
                        "nameInk": ink if key == boss else 0})
        return out


    def door_offered(self, door):
        """Whether the game offers Link the knob door `door` now, so that A opens it: Player's doorType a knob door's
        (PLAYER_DOORTYPE_HANDLE) and doorActor the door. EnDoor_Idle sets both each frame Link is within 20 across, 20
        up or down and 50 ahead of the door, facing it (z_en_door.c:481-551), after Player's update has cleared them
        (z_player.c, Player_UpdateCommon), and an A press then opens it (Player_ActionHandler_1)"""
        player = self.player()
        if not player:
            return False
        return (s8(self.m.u8(player + L["Player.doorType"])) == L["PLAYER_DOORTYPE_HANDLE"] and
                self.m.u32(player + L["Player.doorActor"]) == door)

    def link_swinging(self):
        """Whether Link's sword is in a swing (Player.meleeWeaponState: its blow live), not at rest"""
        player = self.player()
        return bool(player) and self.m.u8(player + L["Player.meleeWeaponState"]) != 0

    def link_anim(self):
        """Player's animation now by its name (a gPlayerAnim_ symbol of the ELF's, the prefix left off), its address in
        hex for one the ELF doesn't name, or None"""
        player = self.player()
        if not player:
            return None
        anim = self.m.u32(player + L["Player.skelAnime.animation"])
        if getattr(self, "_player_anims", None) is None:
            self._player_anims = {v[0]: n[len("gPlayerAnim_"):] for n, v in self.elf.symbols.items()
                                  if n.startswith("gPlayerAnim_")}
        return self._player_anims.get(anim, f"0x{anim:08X}")

    def knock_link(self, kind, speed=8.0, velocity_y=6.0):
        """Player's own damage request, as a blow writes it (func_800B8D10's fields, read at his next update): `kind` 1
        a knock back on his feet, 3 a knock down (he falls and gets up), `speed` away and `velocity_y` up; no damage"""
        player = self.player()
        m = self.m
        m.write_u8(player + L["Player.unk_B74"], 0)
        m.write_u32(player + L["Player.unk_B78"], struct.unpack(">I", struct.pack(">f", speed))[0])
        m.write_u32(player + L["Player.unk_B7C"], struct.unpack(">I", struct.pack(">f", velocity_y))[0])
        m.write_u16(player + L["Player.unk_B76"], 0)
        m.write_u8(player + L["Player.unk_B75"], kind)

    def item_action(self):
        """(Player.itemAction, Player.heldItemAction), signed (PlayerItemAction): the item in his hands as Player's
        update left it (PLAYER_IA_NONE: none; a sword's while it's drawn), or None without Player"""
        player = self.player()
        if not player:
            return None
        return (s8(self.m.u8(player + L["Player.itemAction"])), s8(self.m.u8(player + L["Player.heldItemAction"])))

    def set_item_action(self, item_action, held_item_action):
        """Player's item in his hands written (Player.itemAction, heldItemAction: as item_action read them), as an item
        drawn and not yet put away leaves them; Player's next update keeps it while a button holds it, or puts it
        away"""
        player = self.player()
        self.m.write_u8(player + L["Player.itemAction"], item_action & 0xFF)
        self.m.write_u8(player + L["Player.heldItemAction"], held_item_action & 0xFF)

    def z_targeting(self):
        """Whether Link is locked on (Z): PLAYER_STATE1_Z_TARGETING"""
        player = self.player()
        return bool(player) and bool(self.m.u32(player + L["Player.stateFlags1"]) & L["PLAYER_STATE1_Z_TARGETING"])

    def z_target_hold(self):
        """Whether Z targeting is the Hold kind (gSaveContext.options.zTargetSetting 1), not the Switch kind (0)"""
        return bool(self.m.u8(self.save_base() + L["SaveContext.options.zTargetSetting"]))

    def set_z_target_hold(self, hold):
        """Z targeting put to the Hold kind (a lock-on lasts while Z is held, let go with it) or the Switch kind (a
        press locks on, the next switches to another target if there's one, and lets go only where there's none), as
        the options screen puts it: read at each Z press, so put before the lock-on it's for"""
        self.m.write_u8(self.save_base() + L["SaveContext.options.zTargetSetting"], 1 if hold else 0)

    def door_offer(self):
        """(Player.doorType, as signed: -1 a message instead, 1 a knob door, 2 a sliding door; Player.doorActor;
        Player.stateFlags1 and csAction, which keep a door from offering itself: Player_InCsMode) as Player's update
        left them: what an A press does at a door now"""
        player = self.player()
        if not player:
            return None
        return (s8(self.m.u8(player + L["Player.doorType"])), self.m.u32(player + L["Player.doorActor"]),
                self.m.u32(player + L["Player.stateFlags1"]), self.m.u8(player + L["Player.csAction"]))

    def free(self):
        """Link on his own: in play, no text box (nor the scene's title card, which ends by itself), no transition, no
        cutscene, not held, not paused"""
        play = self.play()
        if not play or not self.player():
            return False
        return (self.msg_mode() == L["MSGMODE_NONE"] and self.transition() == (0, L["TRANS_MODE_OFF"]) and
                self.cutscene() == L["CS_STATE_IDLE"] and self.link_held() == L["PLAYER_CSACTION_NONE"] and
                not self.paused())

    def camera_yaw(self):
        """The yaw the stick's up is in (the active camera's input direction), as Player reads it"""
        play = self.play()
        cam_id = s16(self.m.u16(play + L["PlayState.activeCamId"]))
        cam = self.m.u32(play + L["PlayState.cameraPtrs"] + 4 * (cam_id & 3))
        return s16(self.m.u16(cam + L["Camera.inputDir.y"])) if cam else 0

    def camera(self):
        """The active camera, as the view is built from it: {"id", "eye", "at", "roll"} (its eye and the point it looks
        at, and the horizon's tilt, a binary angle), or None"""
        play = self.play()
        if not play:
            return None
        cam_id = s16(self.m.u16(play + L["PlayState.activeCamId"]))
        cam = self.m.u32(play + L["PlayState.cameraPtrs"] + 4 * (cam_id & 3))
        if not cam:
            return None
        return {"id": cam_id, "eye": self.vec3f(cam + L["Camera.eye"]), "at": self.vec3f(cam + L["Camera.at"]),
                "roll": s16(self.m.u16(cam + L["Camera.roll"])), "fov": f32(self.m.u32(cam + L["Camera.fov"]))}

    def set_view(self, eye, at):
        """The picture's view put at `eye`, looking at `at` (the view's own eye, at and up), the active camera kept from
        it (CAM_STATUS_UNK3: it runs, and leaves the view alone); `eye` None gives the view back to the camera
        (CAM_STATUS_ACTIVE). For a look's view only (Runner.hold_view, --frames): written every frame it's held"""
        play = self.play()
        if not play:
            return
        cam_id = s16(self.m.u16(play + L["PlayState.activeCamId"]))
        cam = self.m.u32(play + L["PlayState.cameraPtrs"] + 4 * (cam_id & 3))
        if not cam:
            return
        self.m.write_u16(cam + L["Camera.status"], L["CAM_STATUS_ACTIVE" if eye is None else "CAM_STATUS_UNK3"])
        if eye is None:
            return
        for field, v3 in (("PlayState.view.eye", eye), ("PlayState.view.at", at), ("PlayState.view.up", (0, 1, 0))):
            for i, v in enumerate(v3):
                self.m.write_u32(play + L[field] + 4 * i, struct.unpack(">I", struct.pack(">f", v))[0])

    def motion(self, actor):
        """What moves `actor` a frame: its speed and velocity (Actor_MoveWithGravity's), the push the collision check
        left it (colChkInfo.displacement, Actor_UpdatePos adds it), and whether it's against a wall (BGCHECKFLAG_WALL)"""
        m = self.m
        return {"speed": f32(m.u32(actor + L["Actor.speed"])), "velocity": self.vec3f(actor + L["Actor.velocity"]),
                "push": self.vec3f(actor + L["Actor.colChkInfo.displacement"]),
                "wall": bool(m.u16(actor + L["Actor.bgCheckFlags"]) & L["BGCHECKFLAG_WALL"])}

    def vec3f(self, addr):
        return tuple(f32(self.m.u32(addr + 4 * i)) for i in range(3))


    def boss_cs_on(self, cs):
        """Whether a boss's cutscene (its ModBossCs at `cs`) is on: its camera's sub-camera taken (MODBOSSCS_IS_ON)"""
        return s16(self.m.u16(cs + L["ModBossCs.cam"] + L["ModBossCam.id"])) != s16(L["SUB_CAM_ID_DONE"])

    def trial_boss(self, actor):
        """The trial's field boss (the boss template's, TRIAL_BOSS: `actor` its) as it runs: its cutscene's camera on
        (its intro or its defeat), its wall of fire (as boss_ring's), its health, its phase and its phases' lines (the
        kit's ModBossHealth) and its frames left of invincibility after a blow, its fight's state (the template's), its
        theme on and which, and whether its intro had played before this session"""
        m = self.m
        hp = actor + TRIAL_BOSS_FIELDS["BossTrial"]["hp"]
        arena = actor + TRIAL_BOSS_FIELDS["BossTrial"]["arena"]
        return {"cs": self.boss_cs_on(actor + TRIAL_BOSS_FIELDS["BossTrial"]["cs"]),
                "arena": {"centre": self.vec3f(arena + L["ModBossArena.centre"]),
                          "radius": f32(m.u32(arena + L["ModBossArena.radius"])),
                          "on": bool(m.u8(arena + L["ModBossArena.on"]))},
                "health": s16(m.u16(hp + L["ModBossHealth.health"])), "phase": m.u8(hp + L["ModBossHealth.phase"]),
                "invincible": s16(m.u16(hp + L["ModBossHealth.invincible"])),
                "lines": [s16(m.u16(hp + L["ModBossHealth.phaseAt"] + 2 * i)) for i in range(2)],
                "state": m.u8(actor + TRIAL_BOSS_FIELDS["BossTrial"]["fightState"]),
                "music": bool(m.u8(actor + TRIAL_BOSS_FIELDS["BossTrial"]["musicStarted"])), "theme": m.u16(actor + TRIAL_BOSS_FIELDS["BossTrial"]["theme"]),
                "intro_seen": bool(m.u8(actor + TRIAL_BOSS_FIELDS["BossTrial"]["introSeen"])), "pos": self.pos(actor)}

    def set_trial_boss_health(self, actor, struct_name, value):
        """A trial boss's health written (its ModBossHealth's: a step's lines crossed by one blow each)"""
        self.m.write_u16(actor + TRIAL_BOSS_FIELDS[struct_name]["hp"] + L["ModBossHealth.health"], value & 0xFFFF)

    def trial_room_boss(self, actor):
        """The trial's room boss (the room boss template's, TRIAL_ROOM_BOSS: `actor` its) as it runs: its room (the
        kit's ModBossRoom: its number, Link inside, the seal's flags on, the room's clear held, a clear waiting for a
        cutscene to end), its health, its Keese alive (the kit's ModBossMinions: their count as of its last update and
        each one's actor), its cutscene's camera on, its wall on, its rewards (the heart container out and where, the
        blue warp out and where), its theme on, its chest put out, its rewards put out"""
        m = self.m
        room = actor + TRIAL_BOSS_FIELDS["BossTrialRoom"]["room"]
        minions = actor + TRIAL_BOSS_FIELDS["BossTrialRoom"]["minions"]
        reward = actor + TRIAL_BOSS_FIELDS["BossTrialRoom"]["reward"]
        count = m.u8(minions + L["ModBossMinions.count"])
        return {"room": s8(m.u8(room + L["ModBossRoom.num"])), "inside": bool(m.u8(room + L["ModBossRoom.inside"])),
                "sealed": m.u8(room + L["ModBossRoom.sealed"]), "holding": bool(m.u8(room + L["ModBossRoom.holding"])),
                "clear_pending": bool(m.u8(room + L["ModBossRoom.clearPending"])),
                "health": s16(m.u16(actor + TRIAL_BOSS_FIELDS["BossTrialRoom"]["hp"] + L["ModBossHealth.health"])),
                "minions": count,
                "minion_actors": [m.u32(minions + L["ModBossMinions.actor"] + 4 * i)
                                  for i in range(min(count, L["MODBOSS_MINIONS_MAX"]))],
                "cs": self.boss_cs_on(actor + TRIAL_BOSS_FIELDS["BossTrialRoom"]["cs"]),
                "arena": bool(m.u8(actor + TRIAL_BOSS_FIELDS["BossTrialRoom"]["arena"] + L["ModBossArena.on"])),
                "heart": bool(m.u8(reward + L["ModBossReward.heartOut"])),
                "heart_pos": self.vec3f(reward + L["ModBossReward.heartPos"]),
                "warp": m.u8(reward + L["ModBossReward.warpOut"]),
                "warp_pos": self.vec3f(reward + L["ModBossReward.warpPos"]),
                "music": bool(m.u8(actor + TRIAL_BOSS_FIELDS["BossTrialRoom"]["musicStarted"])),
                "chest": bool(m.u8(actor + TRIAL_BOSS_FIELDS["BossTrialRoom"]["chestOut"])),
                "rewards": bool(m.u8(actor + TRIAL_BOSS_FIELDS["BossTrialRoom"]["rewardsOut"])), "pos": self.pos(actor)}

    def boss_claims(self):
        """{actor: traits} of the fight's claims (the boss kit's gModBossClaims, z_mod_boss_rules.c: ModBoss_ClaimActor's, each
        slot an actor and the traits it gives it while the fight is on; a free slot's actor 0)"""
        m, base = self.m, self.sym("gModBossClaims")
        out = {}
        for i in range(L["MODBOSS_CLAIMS_MAX"]):
            slot = base + i * L["sizeof(ModBossClaim)"]
            actor = m.u32(slot + L["ModBossClaim.actor"])
            if actor:
                out[actor] = m.u32(slot + L["ModBossClaim.traits"])
        return out

    def boss_flags(self, actor, keep="cycle"):
        """A boss's flags kept for the cycle or forever (MODBOSS_SAVE_*: modSave.bossCycle or bossForever, by its line
        of sBossSaves)"""
        line, _ = boss_save_line(actor, self.mod)
        return self.m.u8(self.boss_save_byte("bossCycle" if keep == "cycle" else "bossForever", line))

    def boss_save_byte(self, field, line):
        """Where a boss save line's byte of modSave's bossStage, bossCycle or bossForever (`field`) is: the first
        MODBOSS_SAVE_FIRST lines' in that array, the rest's in its More array (ModBossSave_Byte)"""
        mod_save = self.save_base() + L["SaveContext.save.saveInfo.modSave.bossCycle"] - L["ModSave.bossCycle"]
        if line < L["MODBOSS_SAVE_FIRST"]:
            return mod_save + L[f"ModSave.{field}"] + line
        return mod_save + L[f"ModSave.{field}More"] + line - L["MODBOSS_SAVE_FIRST"]

    def set_boss_forever(self, actor, flags):
        """A boss's flags kept forever (MODBOSS_SAVE_*: modSave.bossForever, by its line of sBossSaves)"""
        line, _ = boss_save_line(actor, self.mod)
        self.m.write_u8(self.boss_save_byte("bossForever", line), flags)


    def set_health(self, value):
        """Link's health (the save's: 16 a heart)"""
        self.m.write_u16(self.save_base() + L["SaveContext.save.saveInfo.playerData.health"], value & 0xFFFF)

    def health_capacity(self):
        return s16(self.m.u16(self.save_base() + L["SaveContext.save.saveInfo.playerData.healthCapacity"]))

    def set_boss_cycle(self, actor, flags):
        """A boss's flags kept for the cycle (MODBOSS_SAVE_*: its CYCLE line's modSave.bossCycle, sBossSaves)"""
        line, keep = boss_save_line(actor, self.mod)
        if keep != "MODBOSS_KEEP_CYCLE":
            raise KeyError(f"{actor}'s boss save line keeps its stage for the session: its cycle flags are in the save "
                           f"all the same, but a reload clears its stage")
        self.m.write_u8(self.boss_save_byte("bossCycle", line), flags)

    def put_link(self, pos):
        """Link put down at `pos`, as the game's own respawn does it (z_player.c): his world.pos, prevPos and home.pos,
        the last where Player's next wall check starts from, so no wall between there and here stops him"""
        player = self.player()
        for field in ("Actor.world.pos", "Actor.prevPos", "Actor.home.pos"):
            for i, v in enumerate(pos):
                self.m.write_u32(player + L[field] + 4 * i, struct.unpack(">I", struct.pack(">f", v))[0])

    def turn_link(self, yaw):
        """Link turned to `yaw` (a binary angle), as a cutscene turns him (z_en_mera.c's chest): his shape's and world's
        facing and Player's own"""
        player = self.player()
        for field in ("Actor.shape.rot.y", "Actor.world.rot.y", "Player.yaw"):
            self.m.write_u16(player + L[field], yaw & 0xFFFF)

    def link_hidden(self):
        """Link hidden: the game's own hide (PLAYER_STATE2_20000000, which the shops use: Player draws nothing of
        himself)"""
        player = self.player()
        return bool(player) and bool(self.m.u32(player + L["Player.stateFlags2"]) & L["PLAYER_STATE2_20000000"])

    def parent(self, actor):
        """An actor's parent (Link's: what carries him, such as a vehicle), or None"""
        return self.m.u32(actor + L["Actor.parent"]) or None

    def aiming(self):
        """Whether Link aims something that fires (the bow, the hookshot): its item ready in his hands, or in first
        person"""
        player = self.player()
        return bool(player) and bool(self.m.u32(player + L["Player.stateFlags1"]) &
                                     (L["PLAYER_STATE1_100000"] | L["PLAYER_STATE1_8"]))

    def nocked_arrow(self):
        """(address, params) of the arrow on Link's bow string (an En_Arrow whose parent is Link: z_en_arrow.c keeps it
        while it's nocked and lets go as it's loosed; its params its ARROW_TYPE_*), or None"""
        player = self.player()
        if not player:
            return None
        for actor, _, _, params in self.find_actors(L["ACTOR_EN_ARROW"]):
            if self.parent(actor) == player:
                return actor, params
        return None


    def magic(self):
        """Magic Link has (the meter's)"""
        return self.m.u8(self.save_base() + L["SaveContext.save.saveInfo.playerData.magic"])

    def on_ground(self, actor):
        """Whether an actor stands on the ground (BGCHECKFLAG_GROUND)"""
        return bool(self.m.u16(actor + L["Actor.bgCheckFlags"]) & L["BGCHECKFLAG_GROUND"])


    def strike_vehicle_body(self, damage, yaw=0, knockback=0.0):
        """A blow written into the body that takes Link's blows (gModVehicleBody), as ModVehicle_Strike notes one for
        its vehicle to take from its next update (ModVehicle_TakeBlow): `damage` Link's own (16 a heart). False when no
        body is set"""
        base = self.sym("gModVehicleBody")
        if not self.m.u32(base + L["ModVehicleBody.vehicle"]):
            return False
        self.m.write_u16(base + L["ModVehicleBody.blowYaw"], yaw & 0xFFFF)
        self.m.write_u16(base + L["ModVehicleBody.blowDamage"], damage & 0xFFFF)
        self.m.write_u8(base + L["ModVehicleBody.blowReact"], 0)
        self.m.write_u32(base + L["ModVehicleBody.blowKnockback"], struct.unpack(">I", struct.pack(">f", knockback))[0])
        self.m.write_u32(base + L["ModVehicleBody.blowFlags"], 0)
        self.m.write_u8(base + L["ModVehicleBody.struck"], 1)
        return True


    def song_notes(self, song):
        """A song of the game's (an OCARINA_SONG_* name) as a song line's letters (SONG_BUTTONS'), read from the game's
        own table free play listens with (gOcarinaSongButtons)"""
        at = self.sym("gOcarinaSongButtons") + L[song] * L["sizeof(OcarinaSongButtons)"]
        letter = {L[name]: key for key, name in SONG_BUTTON_INDEX.items()}
        count = self.m.u8(at + L["OcarinaSongButtons.numButtons"])
        return "".join(letter[self.m.u8(at + L["OcarinaSongButtons.buttonIndex"] + i)] for i in range(count))

    def respawn_flag(self):
        """The game's respawnFlag (how the next scene is come into: -6 a game over; Play_Init clears it)"""
        v = self.m.u32(self.save_base() + L["SaveContext.respawnFlag"])
        return v - (1 << 32) if v & 0x80000000 else v

    def set_respawn_entrance(self, mode, entrance, flag, pos=None):
        """Writes a respawn as a void-out leaves it (func_80169EFC: respawn[mode]'s entrance, and its place, then
        respawnFlag): for a warp's setup to come into `entrance` by a respawn, not by its spawn"""
        if isinstance(mode, str):
            mode = L[mode]
        base = self.save_base() + L["SaveContext.respawn"] + mode * L["sizeof(RespawnData)"]
        self.m.write_u16(base + L["RespawnData.entrance"], entrance)
        for i, v in enumerate(pos or ()):
            self.m.write_u32(base + L["RespawnData.pos"] + 4 * i, struct.unpack(">I", struct.pack(">f", v))[0])
        self.m.write_u32(self.save_base() + L["SaveContext.respawnFlag"], flag & 0xFFFFFFFF)

    def save_entrance(self):
        """The entrance the save keeps (SaveContext.save.entrance: the one Link came into this scene by, scene and
        spawn, as mm.entrance builds one), which a scene change sets as it begins"""
        return self.m.u32(self.save_base() + L["SaveContext.save.entrance"]) & 0xFFFF

    def scene_arrived(self):
        """The scene mailbox (z_mod_scene.c's gModSceneArrived): the MOD_CARRY_* bits carried into this scene and not
        yet taken (ModScene_Arrived asks it; ModScene_Done clears a bit)"""
        return self.m.u32(self.sym("gModSceneArrived"))

    def set_scene_arrived(self, bits):
        """The scene mailbox written (a set-up's: the bits a scene's start adds to what's carried, as it reads them)"""
        self.m.write_u32(self.sym("gModSceneArrived"), bits)

    def scene_entry(self):
        """How Link came into this scene (ModBoss_SceneEntry: a MODBOSS_ENTRY_* number, gModBossEntry)"""
        return self.m.u8(self.sym("gModBossEntry"))

    def game_over_state(self):
        """The game over's state (GameOverContext.state: GAMEOVER_INACTIVE while none is under way), or None"""
        play = self.play()
        return self.m.u16(play + L["PlayState.gameOverCtx.state"]) if play else None

    def health(self):
        """Link's health (the save's: 16 a heart)"""
        return s16(self.m.u16(self.save_base() + L["SaveContext.save.saveInfo.playerData.health"]))

    # -------------------------------------------------------------------------------------------------------------
    # A trace's numbers (route.py's Runner.tracing): what the kit's moves must leave as they were, frame for frame

    def fill(self):
        """The screen's fill (Play_FillScreen's: R_PLAY_FILL_SCREEN_ON and its colour, gRegEditor's registers) as
        (on, r, g, b, a), or None before the registers are made"""
        regs = self.m.u32(self.sym("gRegEditor"))
        if not regs:
            return None
        return tuple(s16(self.m.u16(regs + L[f"RegEditor R_PLAY_FILL_SCREEN_{n}"]))
                     for n in ("ON", "R", "G", "B", "ALPHA"))

    def map_visible(self, scene):
        """Whether Link has `scene`'s map (Inventory_IsMapVisible: its bit of scenesVisible), which the minimap's L
        toggle needs in a scene with no dungeon map (MapDisp_CanDisplayMinimap)"""
        addr = self.save_base() + L["SaveContext.save.saveInfo.scenesVisible"] + (scene >> 5) * 4
        return bool(self.m.u32(addr) & (1 << (scene & 31)))

    def set_map_visible(self, scene, on=True):
        addr = self.save_base() + L["SaveContext.save.saveInfo.scenesVisible"] + (scene >> 5) * 4
        value = self.m.u32(addr)
        bit = 1 << (scene & 31)
        self.m.write_u32(addr, (value | bit) if on else (value & ~bit))


    def drop_life(self, actor):
        """A collectible's (an En_Item00's) life left: frames before it goes (its countdown, unk152: the game's timed
        drops blink their last 40 and go at 0), or -1 for one that never goes (a room's own, or one it never set)"""
        return s16(self.m.u16(actor + L["EnItem00.unk152"]))

    def bomb_fuse(self, actor):
        """A bomb's (an En_Bom's) fuse: frames before it goes off (EnBom.timer)"""
        return s16(self.m.u16(actor + L["EnBom.timer"]))

    def set_bomb_fuse(self, actor, frames):
        """A bomb's fuse set to `frames` (EnBom.timer): a step that carries one round before it goes off"""
        self.m.write_u16(actor + L["EnBom.timer"], frames & 0xFFFF)


    def link_action(self):
        """Player's action now, by its function's name (name_pc's 'Function+0xOFF', the offset left off), or None"""
        player = self.player()
        name = self.name_pc(self.m.u32(player + L["Player.actionFunc"])) if player else None
        return name.split("+")[0] if name else None


    def player_drawn(self):
        """Whether Player's actor was drawn in the last frame (Actor.isDrawn: Actor_Draw ran for him, whatever his
        skeleton's draw drew)"""
        player = self.player()
        return bool(player) and bool(self.m.u8(player + L["Actor.isDrawn"]))

    def link_state2(self, flag):
        """Whether Player's stateFlags2 has `flag` (its number or a PLAYER_STATE2_* name)"""
        player = self.player()
        if isinstance(flag, str):
            flag = L[flag]
        return bool(player) and bool(self.m.u32(player + L["Player.stateFlags2"]) & flag)

    def link_state1(self, flag):
        """Whether Player's stateFlags1 has `flag` (its number or a PLAYER_STATE1_* name)"""
        player = self.player()
        if isinstance(flag, str):
            flag = L[flag]
        return bool(player) and bool(self.m.u32(player + L["Player.stateFlags1"]) & flag)

    def effect_lives(self):
        """{index: life} of the soft sprites alive now (sEffectSsInfo's entries whose life isn't -1), or None"""
        found = self.elf.find("sEffectSsInfo")
        if not found or not self.play():
            return None
        m = self.m
        table = m.u32(found[0] + L["EffectSsInfo.table"])
        size = m.u32(found[0] + L["EffectSsInfo.tableSize"])
        if not table or not 0 < size <= 1000:
            return None
        each, life = L["sizeof(EffectSs)"], L["EffectSs.life"]
        data = m.read(table, size * each)
        lives = (struct.unpack_from(">h", data, i * each + life)[0] for i in range(size))
        return {i: v for i, v in enumerate(lives) if v != -1}

    def minimap_off(self):
        """Whether the minimap is off (R_MINIMAP_DISABLED, the register Map_Update's L toggles), or None before the
        registers are made"""
        regs = self.m.u32(self.sym("gRegEditor"))
        if not regs:
            return None
        return s16(self.m.u16(regs + L["RegEditor R_MINIMAP_DISABLED"])) != 0

    def main_seq(self):
        """The main music's sequence player: (its sequence id, its tempo)"""
        player = (self.sym("gAudioCtx") + L["AudioContext.seqPlayers"] +
                  L["SEQ_PLAYER_BGM_MAIN"] * L["sizeof(SequencePlayer)"])
        return self.m.u8(player + L["SequencePlayer.seqId"]), self.m.u16(player + L["SequencePlayer.tempo"])

    def main_music_id(self):
        """The main music's sequence as AudioSeq_GetActiveSeqId(SEQ_PLAYER_BGM_MAIN) gives it (gActiveSeqs': the one a
        SEQCMD started, or the one it's waiting on fonts for), NA_BGM_DISABLED for none"""
        m = self.m
        active = self.sym("gActiveSeqs") + L["SEQ_PLAYER_BGM_MAIN"] * L["sizeof(ActiveSequence)"]
        if m.u8(active + L["ActiveSequence.isWaitingForFonts"]) == 1:
            return m.u32(active + L["ActiveSequence.startAsyncSeqCmd"]) & L["SEQCMD_SEQID_MASK"]
        return m.u16(active + L["ActiveSequence.seqId"])

    def main_music(self):
        """The main music: its id (main_music_id), the player's own sequence, whether the player's enabled, its tempo,
        its enabled channels with an instrument or a wave, and how many of those have their font loaded"""
        m = self.m
        ctx = self.sym("gAudioCtx")
        player = ctx + L["AudioContext.seqPlayers"] + L["SEQ_PLAYER_BGM_MAIN"] * L["sizeof(SequencePlayer)"]
        channels = loaded = 0
        for i in range(L["SEQ_NUM_CHANNELS"]):
            channel = m.u32(player + L["SequencePlayer.channels"] + 4 * i)
            if not channel or not m.u8(channel) & SEQ_ENABLED:
                continue
            if not m.u16(channel + L["SequenceChannel.instOrWave"]) and \
                    not m.u32(channel + L["SequenceChannel.instrument"]):
                continue
            channels += 1
            font = m.u8(channel + L["SequenceChannel.fontId"])
            if m.u8(ctx + L["AudioContext.fontLoadStatus"] + font) >= L["LOAD_STATUS_COMPLETE"]:
                loaded += 1
        return {"id": self.main_music_id(), "seq": m.u8(player + L["SequencePlayer.seqId"]),
                "enabled": bool(m.u8(player) & SEQ_ENABLED), "tempo": m.u16(player + L["SequencePlayer.tempo"]),
                "channels": channels, "fonts_loaded": loaded}


    def b_action(self):
        """The B button's label Player shows (interfaceCtx.bButtonPlayerDoAction: a DO_ACTION_*, -1 while it shows none
        of his: the B item's icon), or None out of play"""
        play = self.play()
        if not play:
            return None
        if not self.m.u16(play + L["PlayState.interfaceCtx.bButtonPlayerDoActionActive"]):
            return -1
        return self.m.u16(play + L["PlayState.interfaceCtx.bButtonPlayerDoAction"])

    def link_moves(self):
        """Link's movement requests (gModLinkMove, mod_link.h), as the last actor's update left them for Player's next:
        {jump, run, runYaw, speedFloor, speedScale, onFeet, airborne} (onFeet and airborne what Player said of him as
        his last update ended)"""
        base, m = self.sym("gModLinkMove"), self.m
        state = m.u8(base + L["ModLinkMove.state"])
        return {"jump": f32(m.u32(base + L["ModLinkMove.jump"])), "run": bool(m.u8(base + L["ModLinkMove.run"])),
                "runYaw": s16(m.u16(base + L["ModLinkMove.runYaw"])),
                "speedFloor": f32(m.u32(base + L["ModLinkMove.speedFloor"])),
                "speedScale": f32(m.u32(base + L["ModLinkMove.speedScale"])),
                "onFeet": bool(state & L["MODLINK_MOVE_ON_FEET"]), "airborne": bool(state & L["MODLINK_MOVE_AIRBORNE"]),
                "jumpCut": f32(m.u32(base + L["ModLinkMove.jumpCut"])),
                "fallLimit": f32(m.u32(base + L["ModLinkMove.fallLimit"])),
                "fallScale": f32(m.u32(base + L["ModLinkMove.fallScale"])),
                "bounce": f32(m.u32(base + L["ModLinkMove.bounce"])),
                "jumpRise": f32(m.u32(base + L["ModLinkMove.jumpRise"])),
                "jumpFlags": m.u8(base + L["ModLinkMove.jumpFlags"])}

    def link_contacts(self):
        """Link's contacts (gModLinkContacts, mod_link.h) as the last window published them: {"frame" (the game frame
        it was published in), "landed" (the unscaled height of the fall he landed from, its peak down to where he
        landed; -1 none), "dropped", "bounced" (StompBounce's bounce went off its bodies), "out": [{"actor",
        "speedY", "id", "kind", "solid"}]}. The window is the game's for a frame after it's published
        (ModLink_ContactCount): read it each frame"""
        base, m = self.sym("gModLinkContacts"), self.m
        out = []
        for i in range(min(m.u8(base + L["ModLinkContacts.outCount"]), L["MODLINK_CONTACTS_MAX"])):
            at = base + L["ModLinkContacts.out"] + i * L["sizeof(ModLinkContact)"]
            out.append({"actor": m.u32(at + L["ModLinkContact.actor"]),
                        "speedY": f32(m.u32(at + L["ModLinkContact.speedY"])),
                        "id": s16(m.u16(at + L["ModLinkContact.id"])), "kind": m.u8(at + L["ModLinkContact.kind"]),
                        "solid": bool(m.u8(at + L["ModLinkContact.solid"]))})
        return {"frame": m.u32(base + L["ModLinkContacts.outFrame"]),
                "landed": s16(m.u16(base + L["ModLinkContacts.landed"])),
                "dropped": m.u8(base + L["ModLinkContacts.dropped"]),
                "bounced": bool(m.u8(base + L["ModLinkContacts.bounced"])), "out": out}

    def link_dash(self):
        """A dash's state (gModLinkDash, mod_link.h): {"to", "by", "frames", "left" (frames left, 0 none), "result"
        (MODLINK_DASH_*: the last try's, or how the dash ended)}"""
        base, m = self.sym("gModLinkDash"), self.m
        return {"to": self.vec3f(base + L["ModLinkDashState.to"]), "by": m.u32(base + L["ModLinkDashState.by"]),
                "frames": m.u8(base + L["ModLinkDashState.frames"]), "left": m.u8(base + L["ModLinkDashState.left"]),
                "result": m.u8(base + L["ModLinkDashState.result"])}

    def fall_distance(self):
        """How far Link has fallen as Player counts it (fallDistance: what his fall damage reads, a fall scale's)"""
        return s16(self.m.u16(self.player() + L["Player.fallDistance"]))

    def a_action(self):
        """The A button's label (interfaceCtx.aButtonDoAction: a DO_ACTION_*), or None out of play"""
        play = self.play()
        return self.m.u16(play + L["PlayState.interfaceCtx.aButtonDoAction"]) if play else None

    def distortion(self):
        """The distortion's request (z_quake.c's sDistortionRequest): (type, timer)"""
        req = self.sym("sDistortionRequest")
        f = SOURCE_STRUCTS["DistortionRequest"][1]
        return self.m.u32(req + f["type"]), s16(self.m.u16(req + f["timer"]))

    def quake(self):
        """The quake's first request (z_quake.c's sQuakeRequests[0]): (type, timer, y, x, fov, roll)"""
        req = self.sym("sQuakeRequests")
        f = SOURCE_STRUCTS["QuakeRequest"][1]
        m = self.m
        return (m.u32(req + f["type"]), s16(m.u16(req + f["timer"])), s16(m.u16(req + f["y"])),
                s16(m.u16(req + f["x"])), s16(m.u16(req + f["fov"])), s16(m.u16(req + f["upRollOffset"])))

    # -------------------------------------------------------------------------------------------------------------
    # The mod's cutscenes that aren't a boss's (route.py's shard and fruit steps)

    def cs_clock(self, actor, struct_name):
        """A cutscene actor's director (its ModBossCs, at `struct_name`'s cs: "EnCompanion" or "EnMera"): (its phase,
        the frame of the phase, a box it waits for up). The frame stands still while that box is up (ModBossCs_Tick)"""
        cs = actor + L[f"{struct_name}.cs"]
        return (self.m.u8(cs + L["ModBossCs.phase"]), s16(self.m.u16(cs + L["ModBossCs.timer"])),
                bool(self.m.u8(cs + L["ModBossCs.textWaiting"])))

    def cs_shot(self, actor, struct_name):
        """Where a cutscene actor's camera is told to go (its ModBossCam's eyeTarget, the shot ModBossCam_Set gave it)"""
        return self.vec3f(actor + L[f"{struct_name}.cs"] + L["ModBossCs.cam"] + L["ModBossCam.eyeTarget"])


    def link_hold(self):
        """What holds Link, as ModHold_Kind answers it (z_mod_hold.c): (kind, holder), the kind MOD_HOLD_CUTSCENE or
        _ANIMATION and the holder Player's csActor, or (MOD_HOLD_PENDING, 0) for a hold reserved from a press
        (ModHold_Reserve) that nothing has taken over yet; None when he isn't in the kit's hold. The hold taken through
        ModHold_Begin is gModHold (mod_hold.h, read where LAYOUT has it): its owner, which must be Player's csActor
        for the hold to be on (ModHold_IsOn), and its kind (a reserved hold's: no owner)"""
        player = self.player()
        if not player:
            return None
        action = self.m.u8(player + L["Player.csAction"])
        holder = self.m.u32(player + L["Player.csActor"])
        hold = self.sym("gModHold")
        if action not in (L["PLAYER_CSACTION_MOD_HOLD"], L["PLAYER_CSACTION_WAIT"]):
            pending = (self.m.u32(hold + L["ModHoldState.by"]) == 0
                       and s8(self.m.u8(hold + L["ModHoldState.kind"])) == L["MOD_HOLD_PENDING"])
            return (L["MOD_HOLD_PENDING"], 0) if pending and action == 0 else None
        if holder and self.m.u32(hold + L["ModHoldState.by"]) == holder:
            return s8(self.m.u8(hold + L["ModHoldState.kind"])), holder
        # A hold taken without ModHold_Begin (the continue choice) is a cutscene's; the game's
        # own wait isn't the kit's
        return (L["MOD_HOLD_CUTSCENE"], holder) if action == L["PLAYER_CSACTION_MOD_HOLD"] else None

    def reserve_hold(self, on):
        """The hold a press reserves (ModHold_Reserve), put on as it leaves gModHold (its kind MOD_HOLD_PENDING, no
        holder), or taken off as ModHold_Release leaves it (MOD_HOLD_NONE): only while nothing holds Link (a hold on is
        its holder's). For a check of the reservation's own frames (its input taken, his momentum stopped), which the
        shard's press never shows: its cutscene's hold takes it over in the same frame"""
        hold = self.sym("gModHold")
        if self.m.u32(hold + L["ModHoldState.by"]) != 0:
            raise ValueError("the kit's hold has a holder: a reservation is put on only while nothing holds Link")
        self.m.write_u8(hold + L["ModHoldState.kind"], L["MOD_HOLD_PENDING"] if on else L["MOD_HOLD_NONE_BYTE"])

    def collision(self):
        """The scene's own collision as the game keeps it (BgCheck's static collision: play->colCtx.colHeader, its
        lists made virtual as the scene loaded), read once a scene into tools/scenekit.py's Collision (its floors'
        heights worked out as the game's are). No actor's platform (the dynamic collision): what the kit's raycast finds
        on open ground"""
        play = self.play()
        if not play:
            return None
        header = self.m.u32(play + L["PlayState.colCtx.colHeader"])
        if not header:
            return None
        nv = self.m.u16(header + L["CollisionHeader.numVertices"])
        npoly = self.m.u16(header + L["CollisionHeader.numPolygons"])
        key = (self.scene(), header, nv, npoly)
        if getattr(self, "_collision", (None,))[0] != key:
            sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
            try:
                import scenekit  # noqa: E402
            finally:
                sys.path.pop(0)
            vsize, psize = L["sizeof(Vec3s)"], L["sizeof(CollisionPoly)"]
            raw = self.m.read(self.m.u32(header + L["CollisionHeader.vtxList"]), nv * vsize)
            vtx = [struct.unpack_from(">hhh", raw, vsize * i) for i in range(nv)]
            raw = self.m.read(self.m.u32(header + L["CollisionHeader.polyList"]), npoly * psize)
            polys = []
            for i in range(npoly):
                a, b, c = struct.unpack_from(">HHH", raw, psize * i + L["CollisionPoly.vtxData"])
                corners = [vtx[v & 0x1FFF] for v in (a, b, c) if (v & 0x1FFF) < nv]
                if len(corners) == 3:
                    polys.append({"v": corners, "flags": a >> 13, "flags_b": b >> 13})
            self._collision = (key, scenekit.Collision.from_polys(polys))
        return self._collision[1]

    def ground_below(self, x, y, z, above):
        """The floor the entities' raycast finds at (x, z) from y + `above` down (ModBoss_FloorBelow's, on the scene's
        own collision: the kit's camera looks for the ground under its eye from 110 above it), or None"""
        col = self.collision()
        found = col.ground(x, y, z, up=above) if col is not None else None
        return None if found is None else found[0]

    def water_boxes(self):
        """The scene's water (its collision header's water boxes, as the game keeps them): (xMin, ySurface, zMin,
        xLength, zLength) each, every room's"""
        play = self.play()
        header = self.m.u32(play + L["PlayState.colCtx.colHeader"]) if play else 0
        if not header:
            return []
        n = self.m.u16(header + L["CollisionHeader.numWaterBoxes"])
        size = L["sizeof(WaterBox)"]
        raw = self.m.read(self.m.u32(header + L["CollisionHeader.waterBoxes"]), n * size) if n else b""
        boxes = []
        for i in range(n):
            x, y, z = struct.unpack_from(">hhh", raw, size * i + L["WaterBox.minPos"])
            xl = struct.unpack_from(">h", raw, size * i + L["WaterBox.xLength"])[0]
            zl = struct.unpack_from(">h", raw, size * i + L["WaterBox.zLength"])[0]
            boxes.append((x, y, z, xl, zl))
        return boxes

    def swimming(self):
        """Whether Link swims (Player's PLAYER_STATE1_8000000)"""
        player = self.player()
        return bool(player) and bool(self.m.u32(player + L["Player.stateFlags1"]) & L["PLAYER_STATE1_8000000"])

    def riding(self):
        """The horse Link rides (Player's rideActor while PLAYER_STATE1_800000), or None"""
        player = self.player()
        if not player or not (self.m.u32(player + L["Player.stateFlags1"]) & L["PLAYER_STATE1_800000"]):
            return None
        return self.m.u32(player + L["Player.rideActor"]) or None

    def horse(self):
        """The scene's horse (Epona: ACTOR_EN_HORSE), or None"""
        found = self.find_actors(L["ACTOR_EN_HORSE"])
        return found[0][0] if found else None

    def dismount_asked(self, horse):
        """Whether the horse is asked to let Link off (ENHORSE_FLAG_6: only the kit's ModBoss_FreePlayer sets it, and
        Player's horse action reads it, z_player.c)"""
        return bool(self.m.u32(horse + L["EnHorse.stateFlags"]) & L["ENHORSE_FLAG_6"])

    def horse_state(self, horse):
        """The horse's action (ENHORSE_ACTION_*) and animation (ENHORSE_ANIM_*): she offers herself to Link only idle
        (EnHorse_GetMountSide)"""
        return self.m.u32(horse + L["EnHorse.action"]), self.m.u32(horse + L["EnHorse.animIndex"])

    def mount_on_entry(self, on):
        """Link brought in on Epona by the next warp (`on`), as the game does after he left a scene riding: its
        gHorseIsMounted, with the Song of Epona his (Horse_SpawnOverworld spawns her under him and mounts him then);
        off, only gHorseIsMounted put back (the song's bit is the caller's to put back)"""
        self.m.write_u32(self.sym("gHorseIsMounted"), 1 if on else 0)
        if on:
            self.give_quest(L["QUEST_SONG_EPONA"])

    def turn_actor(self, actor, yaw):
        """An actor turned to `yaw` (a binary angle): its shape's and world's facing"""
        for field in ("Actor.shape.rot.y", "Actor.world.rot.y"):
            self.m.write_u16(actor + L[field], yaw & 0xFFFF)

    def put_actor(self, actor, pos):
        """An actor put down at `pos` (its world.pos and prevPos, so its next collision check starts there): the horse
        Link rides carries him with it"""
        for field in ("Actor.world.pos", "Actor.prevPos"):
            for i, v in enumerate(pos):
                self.m.write_u32(actor + L[field] + 4 * i, struct.unpack(">I", struct.pack(">f", v))[0])

    def song_rain(self):
        """The Song of Storms' rain (envCtx.precipitation[PRECIP_SOS_MAX]: the song sets it to 60 and counts it down, a
        boss's storm holds it under 60, and at 60 the game waters soft soil), or None out of play"""
        play = self.play()
        return self.m.u8(play + L["PlayState.envCtx"] + L["EnvironmentContext.precipitation"] + L["PRECIP_SOS_MAX"]) \
            if play else None


    def time_seq(self):
        """The scene's time-of-day music's state (envCtx.timeSeqState: TIMESEQ_REQUEST while a song forced on the scene
        holds it, the day's song whatever the hour), or None out of play"""
        play = self.play()
        return self.m.u8(play + L["PlayState.envCtx.timeSeqState"]) if play else None

    def switch_flag(self, flag):
        play = self.play()
        word = self.m.u32(play + L["PlayState.actorCtx"] + L["ActorContext.sceneFlags.switches"] + 4 * (flag >> 5))
        return bool(word & (1 << (flag & 31)))

    def set_switch_flag(self, flag, on=True):
        """A switch flag of the room's written (0x40-0x5F the temporary ones, switches[2]: what a respawn keeps)"""
        play = self.play()
        addr = play + L["PlayState.actorCtx"] + L["ActorContext.sceneFlags.switches"] + 4 * (flag >> 5)
        word = self.m.u32(addr)
        bit = 1 << (flag & 31)
        self.m.write_u32(addr, (word | bit) if on else (word & ~bit))

    def env_light(self):
        """The light as the game has it now: {"mode", "config", "sky", "ambient", "light1", "fog", "fog_near"} (envCtx's
        light mode and config, its sky config, and the live settings it blended by the clock)"""
        play = self.play()
        env = play + L["PlayState.envCtx"]
        live = env + L["EnvironmentContext.lightSettings"]
        m = self.m

        def rgb(field):
            return tuple(m.u8(live + L[f"CurrentEnvLightSettings.{field}"] + i) for i in range(3))
        return {"mode": m.u8(env + L["EnvironmentContext.lightMode"]),
                "config": m.u8(env + L["EnvironmentContext.lightConfig"]),
                "sky": m.u8(env + L["EnvironmentContext.skyboxConfig"]), "ambient": rgb("ambientColor"),
                "light1": rgb("light1Color"), "fog": rgb("fogColor"),
                "fog_near": s16(m.u16(live + L["CurrentEnvLightSettings.fogNear"]))}

    def env_adj(self):
        """The offsets on the light (envCtx.adjLightSettings: the kit's weather writes them): {"ambient", "light1",
        "fog", "fog_near"}, signed"""
        adj = self.play() + L["PlayState.envCtx"] + L["EnvironmentContext.adjLightSettings"]
        m = self.m

        def three(field):
            return tuple(s16(m.u16(adj + L[f"AdjLightSettings.{field}"] + 2 * i)) for i in range(3))
        return {"ambient": three("ambientColor"), "light1": three("light1Color"), "fog": three("fogColor"),
                "fog_near": s16(m.u16(adj + L["AdjLightSettings.fogNear"]))}

    def material_anims(self):
        """The scene's animated materials (play->sceneMaterialAnims: 0 for none)"""
        return self.m.u32(self.play() + L["PlayState.sceneMaterialAnims"])

    def gameplay_frames(self):
        return self.m.u32(self.play() + L["PlayState.gameplayFrames"])

    def regions_visited(self):
        return self.m.u32(self.save_base() + L["SaveContext.save.saveInfo.regionsVisited"])

    def set_regions_visited(self, value):
        self.m.write_u32(self.save_base() + L["SaveContext.save.saveInfo.regionsVisited"], value)

    def cleared(self, room):
        """(the room's clear for the scene, its clear for now): sceneFlags.clearedRoom's and clearedRoomTemp's bits"""
        play = self.play()
        flags = play + L["PlayState.actorCtx"]
        return (bool(self.m.u32(flags + L["ActorContext.sceneFlags.clearedRoom"]) & (1 << room)),
                bool(self.m.u32(flags + L["ActorContext.sceneFlags.clearedRoomTemp"]) & (1 << room)))

    def chest_flag(self, flag):
        """A chest flag of the scene's (sceneFlags.chest: opened)"""
        play = self.play()
        return bool(self.m.u32(play + L["PlayState.actorCtx"] + L["ActorContext.sceneFlags.chest"]) & (1 << flag))

    def set_cleared(self, room, on=True):
        """The room's clear, for the scene and for now (sceneFlags.clearedRoom and clearedRoomTemp), written: the scene
        keeps the first when it's left (its cycle's scene flags), so a room come into again after it's undone spawns
        its enemies again"""
        flags = self.play() + L["PlayState.actorCtx"]
        for name in ("ActorContext.sceneFlags.clearedRoom", "ActorContext.sceneFlags.clearedRoomTemp"):
            value = self.m.u32(flags + L[name])
            self.m.write_u32(flags + L[name], (value | (1 << room)) if on else (value & ~(1 << room)))

    def camera_setting(self):
        """The active camera's setting (CAM_SET_*)"""
        play = self.play()
        cam_id = s16(self.m.u16(play + L["PlayState.activeCamId"]))
        cam = self.m.u32(play + L["PlayState.cameraPtrs"] + 4 * (cam_id & 3))
        return s16(self.m.u16(cam + L["Camera.setting"])) if cam else None

    def depth_in_water(self, actor):
        """How deep `actor` stands in the water box it's over (negative: the water's below it)"""
        return f32(self.m.u32(actor + L["Actor.depthInWater"]))

    def respawn(self, mode="RESPAWN_MODE_TOP"):
        """The game's respawn data of `mode` (RESPAWN_MODE_*, its number or its name): {"entrance", "room", "pos",
        "yaw", "params", "temp"} (temp: the temporary switch flags it brings back); the scene's own (TOP) is where a
        game over brings Link back, and a fight's continue point while one holds it"""
        if isinstance(mode, str):
            mode = L[mode]
        base = self.save_base() + L["SaveContext.respawn"] + mode * L["sizeof(RespawnData)"]
        m = self.m
        return {"entrance": m.u16(base + L["RespawnData.entrance"]), "room": m.u8(base + L["RespawnData.roomIndex"]),
                "pos": self.vec3f(base + L["RespawnData.pos"]), "yaw": s16(m.u16(base + L["RespawnData.yaw"])),
                "params": m.u16(base + L["RespawnData.playerParams"]),
                "temp": m.u32(base + L["RespawnData.tempSwitchFlags"])}

    def transition_type(self):
        """The transition's type (TRANS_TYPE_*: a fade to black, to white...) play has set for the next one"""
        play = self.play()
        return self.m.u8(play + L["PlayState.transitionType"]) if play else None

    def pause_state(self):
        """(state, page) of the pause screen (PAUSE_STATE_*, PauseMenuPage): (0, page) while it's off"""
        play = self.play()
        if not play:
            return None
        return self.m.u16(play + L["PlayState.pauseCtx.state"]), self.m.u16(play + L["PlayState.pauseCtx.pageIndex"])

    def objects(self):
        """{used, free, slots} of the object space"""
        play = self.play()
        if not play:
            return None
        m = self.m
        ctx = play + L["PlayState.objectCtx"]
        start = m.u32(ctx + L["ObjectContext.spaceStart"])
        end = m.u32(ctx + L["ObjectContext.spaceEnd"])
        n = m.u8(ctx + L["ObjectContext.numEntries"])
        if n < L["ObjectContext.slots.count"]:
            nxt = m.u32(ctx + L["ObjectContext.slots"] + n * L["sizeof(ObjectEntry)"] + L["ObjectEntry.segment"])
        else:
            nxt = end
        return {"used": nxt - start, "free": end - nxt, "slots": n}

    # -------------------------------------------------------------------------------------------------------------
    # The engine's limits (engine-limits-high-water): read at a frame's end, the most of each kept by the route

    def gfx_lists(self):
        """("built" or "building", {list: (size, used)}) of the graph thread's five display lists (GFX_LISTS), bytes:
        used is the head's display list from the start plus the tail's matrices and vertices from the end (a
        TwoHeadGfxArena's p and d). "built" when every list's head comes right after a gSPEndDisplayList
        (Graph_ExecuteAndDraw ends each list with one as the frame is done, once GameState_Update has run), "building"
        when one doesn't (Graph_SetNextGfxPool put every head back at its list's start before GameState_Update: the
        frame callback has come while the game is inside its next frame). (None, None) when it can't say: no game
        state, no graphics context, or a list that isn't set up (its start 0, or its heads outside it)"""
        kind, state = self.state()
        if state is None:
            return None, None
        m = self.m
        gfx_ctx = m.u32(state + L["GameState.gfxCtx"])
        if not gfx_ctx:
            return None, None
        out, built = {}, True
        for name in GFX_LISTS:
            arena = gfx_ctx + L[f"GraphicsContext.{name}"]
            size = m.u32(arena + L["TwoHeadGfxArena.size"])
            start = m.u32(arena + L["TwoHeadGfxArena.start"])
            head = m.u32(arena + L["TwoHeadGfxArena.p"])
            tail = m.u32(arena + L["TwoHeadGfxArena.d"])
            if not start or not (start <= head <= tail <= start + size):
                return None, None
            if head < start + L["sizeof(Gfx)"] or m.u32(head - L["sizeof(Gfx)"]) != L["G_ENDDL"] << 24:
                built = False
            out[name] = (size, (head - start) + (start + size - tail))
        return ("built", out) if built else ("building", out)

    def frame_phase(self):
        """Where the graph thread is in its frame as the frame callback reads it (the callback comes as the RSP starts a
        frame's display list; when frames run late the game is already inside its next one):
        - "end": every display list finished (gfx_lists "built"): the frame's update and its draw both done;
        - "update": the frame's update under way, the game's world half moved (an actor moved by its gravity and not
          yet put on its floor): in play, Play_Main clears the game state's gfxCtx for the whole of Play_Update and
          puts it back for Play_Draw, its own mark; in any other game state (the menus, whose update and draw
          interleave), its lists still being built;
        - "draw": in play, the gfxCtx back and the lists still being built: Play_Update has returned (or the next one
          hasn't begun) and the frame's picture is being drawn, its world as its update left it;
        - None: it can't say (no game state: booting, a state changing; a list not set up).
        The runner defers an "update" read (Runner.on_frame) and reads a "draw" one, never its display lists (gfx)"""
        kind, state = self.state()
        if state is None:
            return None
        if kind == "play" and not self.m.u32(state + L["GameState.gfxCtx"]):
            return "update"
        status = self.gfx_lists()[0]
        if status is None:
            return None
        if status == "built":
            return "end"
        return "draw" if kind == "play" else "update"

    def gfx(self):
        """{list: (size, used)} of the five display lists at the end of the frame the graph thread is handing over
        (gfx_lists), or None for a frame still being built (frame_phase "draw": skipped and counted by the runner) or
        with no game state"""
        status, out = self.gfx_lists()
        return out if status == "built" else None

    def colliders(self):
        """(AT, AC, OC): the colliders set in the play state's lists this frame (cleared before the actors' update)"""
        play = self.play()
        if not play:
            return None
        m = self.m
        ctx = play + L["PlayState.colChkCtx"]
        return (s16(m.u16(ctx + L["CollisionCheckContext.colATCount"])),
                m.u32(ctx + L["CollisionCheckContext.colACCount"]), m.u32(ctx + L["CollisionCheckContext.colOCCount"]))

    def effects(self):
        """(used, size) of the soft-sprite table (sEffectSsInfo: an entry is free while its life is -1), or None"""
        found = self.elf.find("sEffectSsInfo")
        if not found or not self.play():
            return None
        m = self.m
        table = m.u32(found[0] + L["EffectSsInfo.table"])
        size = m.u32(found[0] + L["EffectSsInfo.tableSize"])
        if not table or not 0 < size <= 1000:
            return None
        each, life = L["sizeof(EffectSs)"], L["EffectSs.life"]
        data = m.read(table, size * each)
        used = sum(1 for i in range(size) if struct.unpack_from(">h", data, i * each + life)[0] != -1)
        return used, size

    def dyna(self):
        """The scene's shared solid budget as ModSolid_Fits counts it (src/code/z_mod_solid.c): {slots, polys, verts,
        polys_max, verts_max}. A slot in use counts (BGACTOR_IN_USE), and its collision's polygons and vertices unless
        it's being let go (BGACTOR_1); the lists' ends are the scene's (BgCheck_Allocate)"""
        play = self.play()
        if not play:
            return None
        m = self.m
        dyna = play + L["PlayState.colCtx"] + L["CollisionContext.dyna"]
        slots = polys = verts = 0
        for i in range(L["BG_ACTOR_MAX"]):
            flags = m.u16(dyna + L["DynaCollisionContext.bgActorFlags"] + 2 * i)
            if not flags & L["BGACTOR_IN_USE"]:
                continue
            slots += 1
            header = m.u32(dyna + L["DynaCollisionContext.bgActors"] + i * L["sizeof(BgActor)"] + L["BgActor.colHeader"])
            if not flags & L["BGACTOR_1"] and header:
                polys += m.u16(header + L["CollisionHeader.numPolygons"])
                verts += m.u16(header + L["CollisionHeader.numVertices"])
        return {"slots": slots, "polys": polys, "verts": verts,
                "polys_max": m.u32(dyna + L["DynaCollisionContext.polyListMax"]),
                "verts_max": m.u32(dyna + L["DynaCollisionContext.vtxListMax"])}

    def solid_pieces(self):
        """[(actor, bgId)] of the kit's solid pieces (ACTOR_OBJ_MOD_SOLID) in the actor lists, less one killed this
        frame (refused: no update, gone the next): bgId -1 (BGACTOR_NEG_ONE) while one has no slot in the scene's solid
        budget"""
        return [(actor, s32(self.m.u32(actor + L["DynaPolyActor.bgId"])))
                for actor, *_ in self.find_actors(L["ACTOR_OBJ_MOD_SOLID"]) if self.updating(actor)]

    def floor_bg(self, actor):
        """The solid an actor stands on: a DynaPolyActor's bgId, or BGCHECK_SCENE for the scene's own floor"""
        return self.m.u8(actor + L["Actor.floorBgId"])

    def exit_entry(self, index):
        """The scene's exit `index` as the game reads it (play->setupExitList[index]: the place module's copy while the
        scene has an EXIT or DOOR line), or None"""
        play = self.play()
        exits = self.m.u32(play + L["PlayState.setupExitList"]) if play else 0
        return self.m.u16(exits + 2 * index) if exits else None

    def scene_file(self, size):
        """(address, bytes) of the scene's file as the game loaded it (play->sceneSegment: segment 2's), its first
        `size` bytes, or None outside play"""
        play = self.play()
        at = self.m.u32(play + L["PlayState.sceneSegment"]) if play else 0
        return (at, self.m.read(at, size)) if at else None

    def room_file(self, size, which="cur"):
        """(address, bytes) of a loaded room's file (the room context's curRoom or prevRoom segment: 3's while it's
        drawn), its first `size` bytes, or None when that room isn't loaded"""
        play = self.play()
        if not play or s8(self.m.u8(play + L[f"PlayState.roomCtx.{which}Room.num"])) < 0:
            return None
        at = self.m.u32(play + L[f"PlayState.roomCtx.{which}Room.segment"])
        return (at, self.m.read(at, size)) if at else None

    def room_shape_entries(self):
        """[(opa, xlu)] of the current room's shape (a RoomShapeNormal's entries, segmented as its header has them)"""
        play = self.play()
        shape = self.m.u32(play + L["PlayState.roomCtx.curRoom.roomShape"]) if play else 0
        if not shape:
            return []
        n = self.m.u8(shape + L["RoomShapeNormal.numEntries"])
        entries = self.m.u32(shape + L["RoomShapeNormal.entries"])
        size = L["sizeof(RoomShapeDListsEntry)"]
        if entries >> 24 == 3:
            seg = self.m.u32(self.play() + L["PlayState.roomCtx.curRoom.segment"])
            entries = seg + (entries & 0xFFFFFF)
        return [(self.m.u32(entries + size * i), self.m.u32(entries + size * i + 4)) for i in range(n)]

    def collision_header(self):
        """(address, its raw bytes) of the scene's collision header as the game keeps it (its pointers made virtual
        in place as the scene loaded: Scene_CommandCollisionHeader), or None"""
        play = self.play()
        header = self.m.u32(play + L["PlayState.colCtx.colHeader"]) if play else 0
        return (header, self.m.read(header, L["sizeof(CollisionHeader)"])) if header else None

    def poly_exit(self, index):
        """(surface type, exit index) of the scene's collision polygon `index` (SurfaceType_GetSceneExitIndex: its
        surface type's first word, bits 8-12; 0 for none), or None past its polygons"""
        found = self.collision_header()
        if found is None:
            return None
        header, _ = found
        if index >= self.m.u16(header + L["CollisionHeader.numPolygons"]):
            return None
        poly = self.m.u32(header + L["CollisionHeader.polyList"]) + index * L["sizeof(CollisionPoly)"]
        kind = self.m.u16(poly + L["CollisionPoly.type"])
        surface = self.m.u32(header + L["CollisionHeader.surfaceTypeList"]) + kind * L["sizeof(SurfaceType)"]
        return kind, (self.m.u32(surface) >> 8) & 0x1F

    def exit_polys(self):
        """[(index, exit, (x, y, z) its corners' middle)] of the scene's collision polygons that lead out (their surface
        type's exit index, SurfaceType_GetSceneExitIndex's, not 0), read whole from the lists the game keeps"""
        found = self.collision_header()
        if found is None:
            return []
        header, _ = found
        m = self.m
        nv, npoly = m.u16(header + L["CollisionHeader.numVertices"]), m.u16(header + L["CollisionHeader.numPolygons"])
        psize, vsize = L["sizeof(CollisionPoly)"], L["sizeof(Vec3s)"]
        polys = m.read(m.u32(header + L["CollisionHeader.polyList"]), npoly * psize)
        vtx = m.read(m.u32(header + L["CollisionHeader.vtxList"]), nv * vsize)
        kinds = sorted({struct.unpack_from(">H", polys, psize * i + L["CollisionPoly.type"])[0] for i in range(npoly)})
        surfaces = m.read(m.u32(header + L["CollisionHeader.surfaceTypeList"]),
                          (kinds[-1] + 1) * L["sizeof(SurfaceType)"]) if kinds else b""
        out = []
        for i in range(npoly):
            kind = struct.unpack_from(">H", polys, psize * i + L["CollisionPoly.type"])[0]
            exit = (struct.unpack_from(">I", surfaces, kind * L["sizeof(SurfaceType)"])[0] >> 8) & 0x1F
            if not exit:
                continue
            corners = [struct.unpack_from(">hhh", vtx, vsize * (v & 0x1FFF)) for v in
                       struct.unpack_from(">HHH", polys, psize * i + L["CollisionPoly.vtxData"]) if (v & 0x1FFF) < nv]
            mid = tuple(sum(c[k] for c in corners) / len(corners) for k in range(3)) if corners else None
            out.append((i, exit, mid))
        return out

    def floor_poly(self, actor):
        """The index in the scene's own collision of the polygon an actor stands over (Actor.floorPoly), or None when
        it's none or an actor's platform's"""
        found = self.collision_header()
        poly = self.m.u32(actor + L["Actor.floorPoly"])
        if found is None or not poly or self.floor_bg(actor) != L["BGCHECK_SCENE"]:
            return None
        base = self.m.u32(found[0] + L["CollisionHeader.polyList"])
        index, rest = divmod(poly - base, L["sizeof(CollisionPoly)"])
        return index if not rest and 0 <= index < self.m.u16(found[0] + L["CollisionHeader.numPolygons"]) else None

    def material_list(self):
        """[(segment, type, params)] of the scene's animated materials as the game reads them (play->sceneMaterialAnims:
        each entry's segment is its number minus 7, the last negative), at most 16"""
        at = self.material_anims()
        out = []
        size = L["sizeof(AnimatedMaterial)"]
        for i in range(16 if at else 0):
            e = at + size * i
            seg = s8(self.m.u8(e + L["AnimatedMaterial.segment"]))
            out.append((seg, s16(self.m.u16(e + L["AnimatedMaterial.type"])),
                        self.m.u32(e + L["AnimatedMaterial.params"])))
            if seg <= 0:
                break
        return out

    def material_colour(self, params):
        """(keys, prim (r, g, b, a), env (r, g, b, a) or None) of an animated material's colour params (its first key),
        their pointers segmented into the scene's file"""
        def virtual(addr):
            if addr >> 24 == 2:
                return self.m.u32(self.play() + L["PlayState.sceneSegment"]) + (addr & 0xFFFFFF)
            return addr
        params = virtual(params)
        keys = self.m.u16(params + L["AnimatedMatColorParams.keyFrameCount"])
        prim = virtual(self.m.u32(params + L["AnimatedMatColorParams.primColors"]))
        env = self.m.u32(params + L["AnimatedMatColorParams.envColors"])
        return (keys, tuple(self.m.read(prim, 4)), tuple(self.m.read(virtual(env), 4)) if env else None)

    def transitions(self):
        """[(id, (x, y, z), params)] of the scene's doors between rooms (its transition actor list in RAM: an id made
        negative is one left out or spawned already, its low 13 bits the actor)"""
        play = self.play()
        if not play:
            return []
        m = self.m
        n = m.u8(play + L["PlayState.transitionActors.count"])
        base = m.u32(play + L["PlayState.transitionActors.list"])
        out = []
        for i in range(n if base else 0):
            e = base + i * L["sizeof(TransitionActorEntry)"]
            pos = tuple(s16(m.u16(e + L["TransitionActorEntry.pos"] + 2 * j)) for j in range(3))
            out.append((s16(m.u16(e + L["TransitionActorEntry.id"])), pos, m.u16(e + L["TransitionActorEntry.params"])))
        return out

    def room_ways(self):
        """The scene's ways between two rooms (its transition actor list in RAM, the lines whose sides are two rooms):
        [{"actor", "pos", "yaw", "rooms"}] each, its actor (the low 13 bits of its id, made negative or not), where it
        is, its facing in binangs (its rotY's high 9 bits, degrees, as the game spawns it) and its sides' rooms (sides[0],
        behind its facing, then sides[1], before it: En_Holl's playerSide)"""
        play = self.play()
        if not play:
            return []
        m = self.m
        n = m.u8(play + L["PlayState.transitionActors.count"])
        base = m.u32(play + L["PlayState.transitionActors.list"])
        out = []
        for i in range(n if base else 0):
            e = base + i * L["sizeof(TransitionActorEntry)"]
            rooms = (s8(m.u8(e + L["TransitionActorEntry.sides[0].room"])),
                     s8(m.u8(e + L["TransitionActorEntry.sides[1].room"])))
            if rooms[0] == rooms[1]:
                continue
            rot = m.u16(e + L["TransitionActorEntry.rotY"])
            out.append({"actor": abs(s16(m.u16(e + L["TransitionActorEntry.id"]))) & 0x1FFF,
                        "pos": tuple(s16(m.u16(e + L["TransitionActorEntry.pos"] + 2 * j)) for j in range(3)),
                        "yaw": int(((rot >> 7) & 0x1FF) * 0x8000 / 180) & 0xFFFF, "rooms": rooms})
        return out

    def rooms_loaded(self):
        """The rooms in memory (the room context's): the current one, the one before (-1: none, a room change done) and
        whether a room is still being loaded (its status: 0 free)"""
        play = self.play()
        if not play:
            return None
        m = self.m
        return {"cur": s8(m.u8(play + L["PlayState.roomCtx.curRoom.num"])),
                "prev": s8(m.u8(play + L["PlayState.roomCtx.prevRoom.num"])),
                "status": s8(m.u8(play + L["PlayState.roomCtx.status"]))}

    def ledge_reach(self):
        """How high a ledge Link looks for to climb (his age properties' unk_0C, Player's ledge check's top: a man's
        own, or a giant's 10x)"""
        player = self.player()
        if not player:
            return None
        props = self.m.u32(player + L["Player.ageProperties"])
        return f32(self.m.u32(props + L["PlayerAgeProperties.unk_0C"])) if props else None

    def scene_layer(self):
        """The layer the scene was entered on (gSaveContext.sceneLayer)"""
        return self.m.u32(self.save_base() + L["SaveContext.sceneLayer"])

    def foreign(self):
        """The fill's registry as the game has it (src/code/z_mod_foreign.c): whether it has read the ROM's marks
        (gModForeignLoaded) and the ids of the pieces it found filled (gModForeignPresent's bits), or None in a build
        without it"""
        present, loaded = self.elf.find("gModForeignPresent"), self.elf.find("gModForeignLoaded")
        if present is None or loaded is None:
            return None
        addr, size = present
        words = [self.m.u32(addr + 4 * i) for i in range(max(1, size // 4))]
        return {"loaded": bool(self.m.u8(loaded[0])),
                "present": [i for i in range(32 * len(words)) if words[i >> 5] >> (i & 31) & 1]}

    def set_foreign_present(self, name, on=True):
        """A piece (its src/mod_foreign.def name) made present or absent to the game, as the fill's registry has it
        (gModForeignPresent's bit, which ModForeign_Has reads): in RAM only, for a step's absent case in a ROM with the
        piece (the patch's marks stay as they are). Put it back the same way"""
        ident = mod_foreign().index(name)
        addr = self.sym("gModForeignPresent") + 4 * (ident >> 5)
        word = self.m.u32(addr)
        self.m.write_u32(addr, (word | (1 << (ident & 31))) if on else (word & ~(1 << (ident & 31))))

    def pool(self):
        """The item pool as the game has it (src/code/z_mod_item.c): whether it has read the ROM record's mask
        (gModPoolLoaded), the mask (gModPoolOut: bit i, src/mod_pool.def's entry i out) and the names of the entries
        out, or None in a build without it"""
        out, loaded = self.elf.find("gModPoolOut"), self.elf.find("gModPoolLoaded")
        if out is None or loaded is None:
            return None
        mask = self.m.u32(out[0])
        return {"loaded": bool(self.m.u8(loaded[0])), "mask": mask,
                "out": [n for i, n in enumerate(mod_pool(self.mod)) if mask >> i & 1]}

    def set_pool_mask(self, mask, loaded=True):
        """The item pool's mask as the game has it, written in RAM only (the ROM's record as the patcher left it), read
        (`loaded`: the game won't read the record's over it): for a step's out-of-pool case. Put it back as pool() read
        it"""
        self.m.write_u32(self.sym("gModPoolOut"), mask)
        self.m.write_u8(self.sym("gModPoolLoaded"), 1 if loaded else 0)

    def body(self):
        """The body kit's state (z_mod_body.c's gModBody, src/mod_body.h): {body (the logic: ModBody_Is), shown (the
        draw, held until the next scene starts), drawn (what Player's last draw drew: ModBody_Drawn), refused (why the
        last ModBody_Become was, MODBODY_REFUSED_*), ended (how the body last ended, MODBODY_ENDED_*), drawing (inside
        Player's skeleton draw), hidden (his draws in a row that drew nothing: an OWN body whose actor or look isn't in), unk_08 and height (the age row it made: the size his animations are drawn at, and
        ceilingCheckHeight), age (whether Player's ageProperties is that row)}, MODBODY_* ids"""
        m, base = self.m, self.sym("gModBody")
        age = base + L["ModBodyState.age"]
        player = self.player()
        return {"body": s8(m.u8(base + L["ModBodyState.body"])), "shown": s8(m.u8(base + L["ModBodyState.shown"])),
                "drawn": s8(m.u8(base + L["ModBodyState.drawn"])), "refused": m.u8(base + L["ModBodyState.refused"]),
                "ended": m.u8(base + L["ModBodyState.ended"]), "drawing": m.u8(base + L["ModBodyState.drawing"]),
                "hidden": m.u8(base + L["ModBodyState.hidden"]),
                "unk_08": f32(m.u32(age + L["PlayerAgeProperties.unk_08"])),
                "height": f32(m.u32(age + L["PlayerAgeProperties.ceilingCheckHeight"])),
                "age": bool(player) and m.u32(player + L["Player.ageProperties"]) == age}

    def body_move(self):
        """The body kit's moves call (gModBody.move: an OWN body's frameInput), 0 with none"""
        return self.m.u32(self.sym("gModBody") + L["ModBodyState.move"])

    def link_in_reach(self):
        """The actor Player has in reach to pick up or open (Player.interactRangeActor: what his own A would take), its
        actor id, or None"""
        player = self.player()
        actor = self.m.u32(player + L["Player.interactRangeActor"]) if player else 0
        return self.m.u16(actor + L["Actor.id"]) if actor else None

    def input_owners(self):
        """The input arbiter's owners as its last finished frame left them (z_mod_input.c's sLastOwner): {"A", "B", "Z",
        "R", "stick"} each a MODINPUT_OWNER_* (MODINPUT_OWNER_NONE: Player's)"""
        base = self.sym("sLastOwner")
        bit = {name: L[f"BTN_{name}"].bit_length() - 1 for name in ("A", "B", "Z", "R")}
        bit["stick"] = L["MODINPUT_STICK"].bit_length() - 1
        return {name: self.m.u8(base + i) for name, i in bit.items()}

    def input_taken(self):
        """The buttons the input arbiter kept from Player in its last finished frame (z_mod_input.c's sLastStrip: every
        claim's and take's, BTN_* bits and MODINPUT_STICK)"""
        return self.m.u32(self.sym("sLastStrip"))

    def refuse_in_fight(self, kind, ident):
        """A rule written into the fight that's on (gModBossRulesNow, as ModBossRules_Change writes it from a boss's
        update): the line (`kind`, `ident`) refused, in the first unused slot; its slot, or None with none free"""
        base = self.sym("gModBossRulesNow") + L["ModBossRulesState.rules"]
        for i in range(L["MODBOSS_RULES_MAX"]):
            at = base + i * L["sizeof(ModBossRule)"]
            if self.m.u8(at + L["ModBossRule.inFight"]) == L["MOD_FIGHT_DEFAULT"]:
                self.m.write_u8(at + L["ModBossRule.kind"], kind)
                self.m.write_u8(at + L["ModBossRule.id"], ident)
                self.m.write_u8(at + L["ModBossRule.inFight"], L["MOD_FIGHT_REFUSED"])
                return i
        return None


    def link_where(self):
        """What Link's kit says of where he is (gModLinkMove): {swimming, floor, locked (MODLINK_MOVE_*), depth
        (his feet's in water, MODLINK_NO_WATER over none), wallKind (MODLINK_WALL_*, with a wall), touch and touchTop
        (what he touched: 0 none), target (his lock-on's, 0 none), drive (the drive's flags asked this frame)}"""
        base, m = self.sym("gModLinkMove"), self.m
        state = m.u8(base + L["ModLinkMove.state"])
        return {"swimming": bool(state & L["MODLINK_MOVE_SWIMMING"]), "floor": bool(state & L["MODLINK_MOVE_FLOOR"]),
                "locked": bool(state & L["MODLINK_MOVE_LOCKED"]), "wall": bool(state & L["MODLINK_MOVE_WALL"]),
                "depth": f32(m.u32(base + L["ModLinkMove.depth"])), "wallKind": m.u8(base + L["ModLinkMove.wallKind"]),
                "touch": m.u32(base + L["ModLinkMove.touch"]), "touchTop": f32(m.u32(base + L["ModLinkMove.touchTop"])),
                "target": m.u32(base + L["ModLinkMove.target"]),
                "drive": m.u8(base + L["ModLinkMove.drive"] + L["ModLinkDrive.flags"])}

    def age_water(self):
        """The water depths of Link's age row (Player.ageProperties: unk_24, _28, _2C, _30, enter, float, leave and
        surfacing), as Player reads them: an OWN body's own (gModBody.ownWater) where it gives them, or None"""
        player = self.player()
        props = self.m.u32(player + L["Player.ageProperties"]) if player else 0
        if not props:
            return None
        return tuple(f32(self.m.u32(props + L["PlayerAgeProperties." + n])) for n in ("unk_24", "unk_28", "unk_2C",
                                                                                     "unk_30"))

    def env_timer(self):
        """The environment's hazard timer's state (gSaveContext.timerStates[TIMER_ID_ENV_HAZARD]: the air under water, a
        hot room), TIMER_STATE_OFF when it isn't running"""
        return self.m.u8(self.save_base() + L["SaveContext.timerStates"] + L["TIMER_ID_ENV_HAZARD"])

    def body_items(self):
        """The body-items kit's map as Player's last draw left it (gModBodyItem, src/mod_body_item.h): {lh, rh, sheath
        (each the place of the src/mod_body_items.def line used there, -1 for none), frames (the sites framed in the
        last whole draw, a bit each MODBODY_SITE_*), mapped (how many lists the map answered, counted), kit (whether
        its code is in: En_Mod_Body_Items alive, while he's drawn as another body)}"""
        m, base = self.m, self.sym("gModBodyItem")
        return {"lh": s8(m.u8(base + L["ModBodyItemState.lh"])), "rh": s8(m.u8(base + L["ModBodyItemState.rh"])),
                "sheath": s8(m.u8(base + L["ModBodyItemState.sheath"])),
                "frames": m.u8(base + L["ModBodyItemState.frames"]),
                "mapped": m.u16(base + L["ModBodyItemState.mapped"]),
                "kit": m.u32(base + L["ModBodyItemState.kit"]) != 0}

    def own_body(self):
        """An OWN body as its moves ask it and its draw answers (gModBodyOwn, src/mod_body.h): {own (the body kit's draw
        is its line's actor's: gModBody.own set), ask, anim and frame (what plays: its animation's id and its row), done,
        eyes, rows (streamed), drawn (draws as the body), head, fist and foot (world, as last drawn: a fist and a foot
        each side, left first)}"""
        m, base = self.m, self.sym("gModBodyOwn")

        def vec(at):
            return tuple(f32(m.u32(at + 4 * i)) for i in range(3))
        return {"own": m.u32(self.sym("gModBody") + L["ModBodyState.own"]) != 0,
                "ask": s16(m.u16(base + L["ModBodyOwn.ask"])), "anim": s16(m.u16(base + L["ModBodyOwn.anim"])),
                "frame": s16(m.u16(base + L["ModBodyOwn.frame"])), "done": m.u8(base + L["ModBodyOwn.done"]),
                "eyes": m.u8(base + L["ModBodyOwn.eyes"]), "rows": m.u32(base + L["ModBodyOwn.rows"]),
                "drawn": m.u32(base + L["ModBodyOwn.drawn"]), "head": vec(base + L["ModBodyOwn.head"]),
                "fist": [vec(base + L["ModBodyOwn.fist"] + 12 * i) for i in range(2)],
                "foot": [vec(base + L["ModBodyOwn.foot"] + 12 * i) for i in range(2)]}


    def body_part(self, player, part):
        """A place on Player's body (Player.bodyPartsPos[PLAYER_BODYPART_*], world): his limb callbacks', or an OWN
        body's draw's"""
        at = player + L["Player.bodyPartsPos"] + 12 * part
        return tuple(f32(self.m.u32(at + 4 * i)) for i in range(3))

    def feet_pos(self, actor):
        """An actor's feet (Actor.shape.feetPos: left, right), world, as its last draw put them"""
        at = actor + L["Actor.shape.feetPos"]
        return [tuple(f32(self.m.u32(at + 12 * f + 4 * i)) for i in range(3)) for f in range(2)]

    def focus_pos(self, actor):
        """An actor's focus (Actor.focus.pos), world"""
        at = actor + L["Actor.focus.pos"]
        return tuple(f32(self.m.u32(at + 4 * i)) for i in range(3))

    def arena_hide(self, name, at_least):
        """Every free block of the heap `name` of `at_least` bytes or more marked in use (ArenaNode.isFree cleared), so
        the allocator passes it by: a step's heap with no room in it, for a moment. [node] of the blocks hidden, which
        arena_unhide gives back (a block freed beside a hidden one meanwhile isn't merged with it, as with any in use)"""
        m = self.m
        hidden = []
        node = m.u32(self.sym(name) + L["Arena.head"])
        for _ in range(8192):
            if not node or m.u16(node + L["ArenaNode.magic"]) != 0x7373:
                break
            if m.u16(node + L["ArenaNode.isFree"]) and m.u32(node + L["ArenaNode.size"]) >= at_least:
                m.write_u16(node + L["ArenaNode.isFree"], 0)
                hidden.append(node)
            node = m.u32(node + L["ArenaNode.next"])
        return hidden

    def arena_unhide(self, hidden):
        """The blocks arena_hide hid given back to the allocator"""
        for node in hidden:
            if self.m.u16(node + L["ArenaNode.magic"]) == 0x7373:
                self.m.write_u16(node + L["ArenaNode.isFree"], 1)

    def arena_pad(self, name, less):
        """The heap `name`'s largest free block made `less` bytes smaller for a moment (16-aligned, a node's included):
        its first `less` bytes a block of their own marked in use, the rest a free block after it, as __osMalloc lays
        out a split (a node's size its payload's, the next node right after it). The pad's node, which arena_unpad
        gives back, or None when the largest block isn't larger than `less` and a node"""
        m = self.m
        node = m.u32(self.sym(name) + L["Arena.head"])
        best = None
        for _ in range(8192):
            if not node or m.u16(node + L["ArenaNode.magic"]) != 0x7373:
                break
            size = m.u32(node + L["ArenaNode.size"])
            if m.u16(node + L["ArenaNode.isFree"]) and (best is None or size > best[1]):
                best = (node, size)
            node = m.u32(node + L["ArenaNode.next"])
        nodesize = L["sizeof(ArenaNode)"]
        if best is None or less & 0xF or best[1] < less + nodesize:
            return None
        pad, size = best
        rest = pad + less
        after = m.u32(pad + L["ArenaNode.next"])
        m.write_u16(rest + L["ArenaNode.magic"], 0x7373)
        m.write_u16(rest + L["ArenaNode.isFree"], 1)
        m.write_u32(rest + L["ArenaNode.size"], size - less)
        m.write_u32(rest + L["ArenaNode.next"], after)
        m.write_u32(rest + L["ArenaNode.prev"], pad)
        if after:
            m.write_u32(after + L["ArenaNode.prev"], rest)
        m.write_u32(pad + L["ArenaNode.next"], rest)
        m.write_u32(pad + L["ArenaNode.size"], less - nodesize)
        m.write_u16(pad + L["ArenaNode.isFree"], 0)
        return pad

    def arena_unpad(self, pad):
        """The block arena_pad took given back, merged with a free block either side of it as __osFree merges"""
        m = self.m
        nodesize = L["sizeof(ArenaNode)"]
        if not pad or m.u16(pad + L["ArenaNode.magic"]) != 0x7373:
            return
        m.write_u16(pad + L["ArenaNode.isFree"], 1)

        def merge(node):
            nxt = m.u32(node + L["ArenaNode.next"])
            if nxt and m.u16(nxt + L["ArenaNode.isFree"]) and \
                    node + nodesize + m.u32(node + L["ArenaNode.size"]) == nxt:
                after = m.u32(nxt + L["ArenaNode.next"])
                m.write_u32(node + L["ArenaNode.size"],
                            m.u32(node + L["ArenaNode.size"]) + nodesize + m.u32(nxt + L["ArenaNode.size"]))
                m.write_u32(node + L["ArenaNode.next"], after)
                if after:
                    m.write_u32(after + L["ArenaNode.prev"], node)

        merge(pad)
        prev = m.u32(pad + L["ArenaNode.prev"])
        if prev and m.u16(prev + L["ArenaNode.isFree"]):
            merge(prev)

    def age_row(self, form):
        """The game's own age row of a form (PLAYER_FORM_*) in the table Player_Init hands the body kit (gModBody.table,
        sPlayerAgeProperties): {height (ceilingCheckHeight), reach (unk_0C, the ledge he looks for)}, or None before
        Player has asked"""
        table = self.m.u32(self.sym("gModBody") + L["ModBodyState.table"])
        if not table:
            return None
        row = table + form * L["sizeof(PlayerAgeProperties)"]
        return {"height": f32(self.m.u32(row + L["PlayerAgeProperties.ceilingCheckHeight"])),
                "reach": f32(self.m.u32(row + L["PlayerAgeProperties.unk_0C"]))}

    def set_carry(self, bit):
        """A hand-off (its LAYOUT name, MOD_CARRY_*) carried into the next scene as ModScene_Carry carries it (the
        mailbox's sCarried): for a step that enters a scene as a feature would have sent him"""
        addr = self.sym("sCarried")
        self.m.write_u32(addr, self.m.u32(addr) | L[bit])

    def object_bytes(self, object_id, size):
        """(address, bytes) of an object loaded in the object space: the first `size` bytes at its slot's segment
        (what Actor_Draw points segment 6 at for its actors), or None while it isn't loaded"""
        slot = self.object_slot(object_id)
        if not slot or not slot[1]:
            return None
        ctx = self.play() + L["PlayState.objectCtx"]
        segment = self.m.u32(ctx + L["ObjectContext.slots"] + slot[0] * L["sizeof(ObjectEntry)"] +
                             L["ObjectEntry.segment"])
        return segment, self.m.read(segment, size)

    def segments(self):
        """The live segment table (gSegments: each segment's physical address, 0 for one never set)"""
        base = self.sym("gSegments")
        return [self.m.u32(base + 4 * i) for i in range(L["NUM_SEGMENTS"])]

    def object_slot(self, object_id):
        """(slot, whether it's loaded) of an object in the object space, or None when it isn't there (an entry's id is
        negative while it loads)"""
        play = self.play()
        if not play:
            return None
        m = self.m
        ctx = play + L["PlayState.objectCtx"]
        n = min(m.u8(ctx + L["ObjectContext.numEntries"]), L["ObjectContext.slots.count"])
        for slot in range(n):
            entry = s16(m.u16(ctx + L["ObjectContext.slots"] + slot * L["sizeof(ObjectEntry)"] + L["ObjectEntry.id"]))
            if abs(entry) == object_id:
                return slot, entry > 0
        return None

    def skel(self, actor):
        """An actor's skeleton (a ModSkel right after its Actor: an actor of the mod's made with --skeleton): its
        SkelAnime's limbs (plus one), mode, display lists, skeleton and animation (addresses), frame and length, its
        playSpeed (`speed`), its blend's weight (`morph`: 0.0 once the blend from the pose before is over), its joint table (`joints`: limbs
        entries of (x, y, z), the root's place first, as SkelAnime_GetFrameData filled it), and the kit's head turn
        (`head`: headRot's x, y, z) and its limb (`head_limb`, 0 for none)"""
        mod_skel = actor + L["sizeof(Actor)"]
        base = mod_skel + L["ModSkel.skelAnime"]
        m = self.m
        limbs = m.u8(base + L["SkelAnime.limbCount"])
        table = m.u32(base + L["SkelAnime.jointTable"])
        joints = None
        if table:
            joints = [tuple(s16(m.u16(table + 6 * i + 2 * k)) for k in range(3)) for i in range(limbs)]
        head = mod_skel + L["ModSkel.headRot"]
        return {"limbs": limbs, "mode": m.u8(base + L["SkelAnime.mode"]),
                "dlists": m.u8(base + L["SkelAnime.dListCount"]), "skeleton": m.u32(base + L["SkelAnime.skeleton"]),
                "animation": m.u32(base + L["SkelAnime.animation"]),
                "end": f32(m.u32(base + L["SkelAnime.endFrame"])),
                "length": f32(m.u32(base + L["SkelAnime.animLength"])),
                "frame": f32(m.u32(base + L["SkelAnime.curFrame"])),
                "speed": f32(m.u32(base + L["SkelAnime.playSpeed"])),
                "morph": f32(m.u32(base + L["SkelAnime.morphWeight"])),
                "joints": joints,
                "head": tuple(s16(m.u16(head + 2 * k)) for k in range(3)),
                "head_limb": s16(m.u16(mod_skel + L["ModSkel.headLimb"]))}

    def skel_turns(self, actor):
        """An actor's turns from code laid over its skeleton's animation (the skeleton kit's ModSkel_Turns: its ModSkel
        right after its Actor): [(limb, (x, y, z))], in its table's order; [] for none"""
        mod_skel = actor + L["sizeof(Actor)"]
        m = self.m
        table, count = m.u32(mod_skel + L["ModSkel.turns"]), s16(m.u16(mod_skel + L["ModSkel.turnCount"]))
        if not table or count <= 0:
            return []
        out = []
        for i in range(min(count, 64)):
            turn = table + i * L["sizeof(ModSkelTurn)"]
            out.append((s16(m.u16(turn + L["ModSkelTurn.limb"])),
                        tuple(s16(m.u16(turn + L["ModSkelTurn.rot"] + 2 * k)) for k in range(3))))
        return out

    def yaw_to_link(self, actor):
        """An actor's yawTowardsPlayer (Actor_UpdateAll's, before its update: what the kit's head turn reads)"""
        return s16(self.m.u16(actor + L["Actor.yawTowardsPlayer"]))

    def warp(self, entrance_value):
        """The game's own transition to `entrance_value`, as a door's or the map select's"""
        play = self.play()
        m = self.m
        m.write_u16(play + L["PlayState.nextEntrance"], entrance_value)
        m.write_u8(play + L["PlayState.transitionType"], L["TRANS_TYPE_FADE_BLACK"])
        m.write_u8(play + L["PlayState.transitionTrigger"], L["TRANS_TRIGGER_START"])

    # -------------------------------------------------------------------------------------------------------------
    # The audio heap and the sound effects (6.8)

    def audio_pool(self, name):
        """{used, free, size} of an AudioAllocPool of gAudioCtx (miscPool, permanentPool)"""
        pool = self.sym("gAudioCtx") + L[f"AudioContext.{name}"]
        start = self.m.u32(pool + L["AudioAllocPool.startAddr"])
        cur = self.m.u32(pool + L["AudioAllocPool.curAddr"])
        size = self.m.u32(pool + L["AudioAllocPool.size"])
        return {"used": cur - start, "free": start + size - cur, "size": size}

    def audio(self):
        """The audio heap: its misc pool's room left (the sample DMA buffers take its end, as many as fit), the
        permanent pool's (sequence 0's fonts, the mod's own among them), the DMA buffers it got (four a note when all
        fit), the temporary sample cache (0 if it didn't fit), whether the mod's soundfont is loaded (and a body's
        voice font, in the persistent font cache: loaded again by sequence 0 after every heap reset), the audio spec
        the heap is split by (gAudioSpecs' row: a scene's, 0xA in file select and the pause menu), and whether the
        heap is being reset (for a new spec: its numbers mean nothing until it's done, its DMA buffers 0 for a while)"""
        ctx = self.sym("gAudioCtx")
        m = self.m
        misc, perm = self.audio_pool("miscPool"), self.audio_pool("permanentPool")
        return {"misc_free": misc["free"], "permanent_free": perm["free"], "permanent_used": perm["used"],
                "sample_dmas": m.u32(ctx + L["AudioContext.sampleDmaCount"]),
                "notes": m.u32(ctx + L["AudioContext.numNotes"]),
                "temp_sample_cache": m.u32(ctx + L["AudioContext.temporarySampleCache.pool.size"]),
                "mod_font": m.u8(ctx + L["AudioContext.fontLoadStatus"] + MOD_FONT) == L["LOAD_STATUS_PERMANENT"],
                "body_font": m.u8(ctx + L["AudioContext.fontLoadStatus"] + MOD_BODY_FONT) >= L["LOAD_STATUS_COMPLETE"],
                "spec": m.u8(ctx + L["AudioContext.specId"]),
                "resetting": m.u8(ctx + L["AudioContext.resetStatus"]) != 0}

    def audio_errors(self, clear=False):
        """The audio library's last error (gAudioCtx.audioErrorFlags: AUDIO_ERROR(font or 0, instrument or font, kind),
        0 for none; set when a layer asks a font that isn't loaded, or an instrument or drum it hasn't, and never
        cleared by the game), read; `clear` writes it 0 first, so a step reads only its own"""
        at = self.sym("gAudioCtx") + L["AudioContext.audioErrorFlags"]
        if clear:
            self.m.write_u32(at, 0)
        return self.m.u32(at)

    def permanent_font(self, font):
        """(address, size) of a soundfont in the audio heap's permanent pool, or None"""
        ctx = self.sym("gAudioCtx")
        m = self.m
        count = m.u32(ctx + L["AudioContext.permanentPool"] + L["AudioAllocPool.count"])
        for i in range(min(count, 32)):
            entry = ctx + L["AudioContext.permanentEntries"] + i * L["sizeof(AudioCacheEntry)"]
            if s16(m.u16(entry + L["AudioCacheEntry.tableType"])) == L["FONT_TABLE"] and \
                    s16(m.u16(entry + L["AudioCacheEntry.id"])) == font:
                return m.u32(entry + L["AudioCacheEntry.addr"]), m.u32(entry + L["AudioCacheEntry.size"])
        return None

    def sfx_channel_layout(self):
        """The sound effects' channel layout (gSfxChannelLayout: a row of gUsedChannelsPerBank, which the music's
        sequence sets; the environment bank has one channel in layouts 1 and 2)"""
        return self.m.u8(self.sym("gSfxChannelLayout"))

    def sfx_playing(self, sfx_id):
        """None, or {channel, pc, instrument} for a sound effect sfx_id the game is playing: its bank's entry (playing),
        sequence 0's channel for it, and its first layer's place in sequence 0 (an offset) and instrument"""
        m = self.m
        bank = (sfx_id >> 12) & 0xF
        entries = m.u32(self.sym("gSfxBanks") + 4 * bank)
        size = m.u8(self.sym("sSfxBankSizes") + bank)
        player = self.sym("gAudioCtx") + L["AudioContext.seqPlayers"] + L["SEQ_PLAYER_SFX"] * L["sizeof(SequencePlayer)"]
        for i in range(1, size):
            entry = entries + i * L["sizeof(SfxBankEntry)"]
            if m.u16(entry + L["SfxBankEntry.sfxId"]) != sfx_id or \
                    m.u8(entry + L["SfxBankEntry.state"]) < L["SFX_STATE_PLAYING_REFRESH"]:
                continue
            index = m.u8(entry + L["SfxBankEntry.channelIndex"])
            channel = m.u32(player + L["SequencePlayer.channels"] + 4 * (index & 0xF))
            layer = m.u32(channel + L["SequenceChannel.layers"]) if channel else 0
            if not layer:
                return {"channel": index, "pc": None, "instrument": None}
            seq = m.u32(player + L["SequencePlayer.seqData"])
            pc = m.u32(layer + L["SequenceLayer.scriptState.pc"]) - seq
            # (A layer whose script has ended may have no place left in sequence 0: not read as one)
            return {"channel": index, "pc": pc if 0 <= pc < 0x10000 else None,
                    "instrument": m.u32(layer + L["SequenceLayer.instrument"])}
        return None

    def sfx_entry_playing(self, bank, slot):
        """The sfxId a bank entry is playing, or None (not in a playing state: a sound played again goes back to
        SFX_STATE_QUEUED, AudioSfx_ProcessRequest)"""
        m = self.m
        entry = m.u32(self.sym("gSfxBanks") + 4 * bank) + slot * L["sizeof(SfxBankEntry)"]
        if m.u8(entry + L["SfxBankEntry.state"]) < L["SFX_STATE_PLAYING_REFRESH"]:
            return None
        return m.u16(entry + L["SfxBankEntry.sfxId"])

    def sfx_entries(self):
        """Every sound effect the game is playing: (bank, slot, sfxId, posX, channelIndex) of each bank entry in a
        playing state (slot 0 is each bank's list head)"""
        m = self.m
        out = []
        for bank in range(L["ARRAY_COUNT(gSfxBanks)"]):
            entries = m.u32(self.sym("gSfxBanks") + 4 * bank)
            for slot in range(1, m.u8(self.sym("sSfxBankSizes") + bank)):
                entry = entries + slot * L["sizeof(SfxBankEntry)"]
                if m.u8(entry + L["SfxBankEntry.state"]) >= L["SFX_STATE_PLAYING_REFRESH"]:
                    out.append((bank, slot, m.u16(entry + L["SfxBankEntry.sfxId"]),
                                m.u32(entry + L["SfxBankEntry.posX"]), m.u8(entry + L["SfxBankEntry.channelIndex"])))
        return out

    # -------------------------------------------------------------------------------------------------------------
    # The save

    def save_base(self):
        return self.sym("gSaveContext")

    def flag(self, name):
        if name not in self._flags:
            self._flags[name] = save_flag(name, self.mod)
        off, mask = self._flags[name]
        return bool(self.m.u8(self.save_base() + off) & mask)

    def set_flag(self, name, on=True):
        if name not in self._flags:
            self._flags[name] = save_flag(name, self.mod)
        off, mask = self._flags[name]
        addr = self.save_base() + off
        value = self.m.u8(addr)
        self.m.write_u8(addr, (value | mask) if on else (value & ~mask))

    # The saves steps (route.py's): the mod's bytes of the save read and written whole, as the game keeps them

    def week(self, byte):
        """A week event byte of the save (weekEventReg[byte])"""
        return self.m.u8(self.save_base() + L["SaveContext.save.saveInfo.weekEventReg"] + byte)

    def set_week(self, byte, value):
        self.m.write_u8(self.save_base() + L["SaveContext.save.saveInfo.weekEventReg"] + byte, value & 0xFF)

    def mod_save(self):
        """The mod's save area (SaveInfo.modSave, src/mod_save.h) as bytes"""
        return self.m.read(self.save_base() + L["SaveContext.save.saveInfo.modSave"], L["sizeof(ModSave)"])

    def set_mod_save(self, offset, data):
        """Bytes of the mod's save area written from `offset` (ModSave's, by its LAYOUT row)"""
        base = self.save_base() + L["SaveContext.save.saveInfo.modSave"] + offset
        for i, value in enumerate(data):
            self.m.write_u8(base + i, value)

    def item(self, slot):
        """The item in an inventory slot (SLOT_*: a bottle's)"""
        return self.m.u8(self.save_base() + L["SaveContext.save.saveInfo.inventory.items"] + slot)

    def first_cycle(self):
        return bool(self.m.u8(self.save_base() + L["SaveContext.save.isFirstCycle"]))

    def owl_save(self):
        """The save in RAM is an owl save (isOwlSave: what its load reads it as)"""
        return bool(self.m.u8(self.save_base() + L["SaveContext.save.isOwlSave"]))

    def cycles_ended(self):
        """The game's own count of the cycles the file has ended with the Song of Time (threeDayResetCount: raised
        only by Sram_SaveEndOfCycle, 0 in a new file, saved with it)"""
        return self.m.u16(self.save_base() + L["SaveContext.save.saveInfo.playerData.threeDayResetCount"])

    def set_cycles_ended(self, count):
        self.m.write_u16(self.save_base() + L["SaveContext.save.saveInfo.playerData.threeDayResetCount"], count)

    def owl_activated(self, owl):
        """An owl statue's activation (OWL_WARP_*: GET_OWL_STATUE_ACTIVATED's bit of owlActivationFlags)"""
        flags = self.m.u16(self.save_base() + L["SaveContext.save.saveInfo.playerData.owlActivationFlags"])
        return bool(flags & (1 << owl))

    def activate_owl(self, owl):
        """An owl statue activated (SET_OWL_STATUE_ACTIVATED's bit), as Sram_ActivateOwl leaves it: its Obj_Warpstone
        reads it as it's made (ObjWarpstone_Init), so it opens on the next scene's start"""
        addr = self.save_base() + L["SaveContext.save.saveInfo.playerData.owlActivationFlags"]
        self.m.write_u16(addr, self.m.u16(addr) | (1 << owl))

    def field(self, name):
        """A number kept in the save-flag registry's field row `name` (its bytes, high byte first)"""
        off, count = save_field(name, self.mod)
        value = 0
        for i in range(count):
            value = (value << 8) | self.m.u8(self.save_base() + off + i)
        return value

    def set_field(self, name, value):
        """A number kept in the save-flag registry's field row `name` (its bytes, high byte first)"""
        off, count = save_field(name, self.mod)
        for i in range(count):
            self.m.write_u8(self.save_base() + off + i, (value >> (8 * (count - 1 - i))) & 0xFF)


    def z_far(self):
        play = self.play()
        return f32(self.m.u32(play + L["PlayState.view.zFar"])) if play else None

    def game_mode(self):
        return self.m.u32(self.save_base() + L["SaveContext.gameMode"])

    def timer(self):
        """(state, hundredths shown) of the HUD's timer the mod lends (TIMER_ID_MINIGAME_2: TIMER_STATE_*)"""
        base = self.save_base()
        i = L["TIMER_ID_MINIGAME_2"]
        return (self.m.u8(base + L["SaveContext.timerStates"] + i),
                self.m.u32(base + L["SaveContext.timerCurTimes"] + 8 * i + 4))

    def quest_step(self, quest):
        """A quest's step (its nibble of modSave.questSteps): 0 not begun, MODQUEST_DONE done"""
        byte = self.m.u8(self.save_base() + L["SaveContext.save.saveInfo.modSave.questSteps"] + (quest >> 1))
        return (byte >> ((quest & 1) * 4)) & 0xF

    def set_quest_step(self, quest, step):
        """A quest's step written (its nibble of modSave.questSteps), as a step's set-up puts the save where it needs"""
        addr = self.save_base() + L["SaveContext.save.saveInfo.modSave.questSteps"] + (quest >> 1)
        shift = (quest & 1) * 4
        self.m.write_u8(addr, (self.m.u8(addr) & ~(0xF << shift) & 0xFF) | ((step & 0xF) << shift))

    def actor_health(self, actor):
        """An actor's health (colChkInfo.health: what a game enemy's own death and the DROP line read)"""
        return self.m.u8(actor + L["Actor.colChkInfo.health"])

    def set_actor_health(self, actor, value):
        """An actor's health written (colChkInfo.health), as a blow that beats it leaves it"""
        self.m.write_u8(actor + L["Actor.colChkInfo.health"], value)

    def actor_blow(self, actor):
        """What the last collision pass's blow on an actor weighed (colChkInfo.damage: its damage table's row times the
        blow's damage), as its own update reads it"""
        return self.m.u8(actor + L["Actor.colChkInfo.damage"])

    def actor_mass(self, actor):
        """An actor's mass (colChkInfo.mass: a Mad Scrub's MASS_IMMOVABLE in its hole, 50 once a blow has it out)"""
        return self.m.u8(actor + L["Actor.colChkInfo.mass"])

    def set_trial_boss_count_hits(self, actor, struct_name, on):
        """A trial boss's health counting blows or not (its ModBossHealth's countHits)"""
        self.m.write_u8(actor + TRIAL_BOSS_FIELDS[struct_name]["hp"] + L["ModBossHealth.countHits"], 1 if on else 0)

    def drop_watch(self):
        """The scene's DROP line as the place watcher keeps it (z_mod_place.c's gModPlaceDrop, ModPlace_Drop at every
        frameInput): {line, of, at, due}, whether the scene has one, the enemy it watches once that's beaten (0: none;
        from its first frameInput with health 0 until it's gone), where that was last, and whether it's gone and what
        it drops is still to spawn (waiting for the actors' heap's room)"""
        base = self.sym("gModPlaceDrop")
        return {"line": self.m.u32(base + L["ModPlaceDrop.line"]) != 0, "of": self.m.u32(base + L["ModPlaceDrop.of"]),
                "at": self.vec3f(base + L["ModPlaceDrop.at"]), "due": bool(self.m.u8(base + L["ModPlaceDrop.due"]))}


    def kill_actor(self, actor):
        """An actor killed as Actor_Kill does it: its update and draw cleared, so the game deletes it (Actor_UpdateAll)"""
        self.m.write_u32(actor + L["Actor.update"], 0)
        self.m.write_u32(actor + L["Actor.draw"], 0)

    def game_best(self, slot):
        """A minigame's best score kept (modSave.gameBest): 0 none yet"""
        return self.m.u16(self.save_base() + L["SaveContext.save.saveInfo.modSave.gameBest"] + 2 * slot)


    def mono_alpha(self):
        """The screen's tint's strength (gPlayVisMonoColor's alpha: a vanilla cutscene's sepia, or the kit's
        ModScreen_Tint)"""
        return self.m.u8(self.sym("gPlayVisMonoColor") + L["Color_RGBA8_u32.a"])

    def shield_up(self):
        """Whether Link's guard is up (PLAYER_STATE1_400000, set again by its action each frame it's held)"""
        player = self.player()
        return bool(player) and bool(self.m.u32(player + L["Player.stateFlags1"]) & L["PLAYER_STATE1_400000"])

    def giant(self):
        """The Giant's Mask (src/mod_giant.h): what Link wears (PLAYER_MASK_*) and the save's, his boots, his size
        (Actor.scale's y: 0.01 his own), his body's radius, his change under way (PLAYER_STATE1_100: the giant's action),
        the magic meter's state (MAGIC_STATE_*) and what it holds, and C-Left's and C-Down's statuses (BUTTON_GREYED,
        BTN_DISABLED: greyed)"""
        m = self.m
        player = self.player()
        base = self.save_base()
        if not player:
            return None
        return {"mask": m.u8(player + L["Player.currentMask"]),
                "equipped": m.u8(base + L["SaveContext.save.equippedMask"]),
                "boots": m.u8(player + L["Player.currentBoots"]),
                "scale": f32(m.u32(player + L["Actor.scale"] + 4)),
                "radius": s16(m.u16(player + L["Player.cylinder.dim.radius"])),
                "changing": bool(m.u32(player + L["Player.stateFlags1"]) & L["PLAYER_STATE1_100"]),
                "magic_state": s16(m.u16(base + L["SaveContext.magicState"])),
                "magic": m.u8(base + L["SaveContext.save.saveInfo.playerData.magic"]),
                "c_left": m.u8(base + L["SaveContext.buttonStatus"] + L["EQUIP_SLOT_C_LEFT"]),
                "c_down": m.u8(base + L["SaveContext.buttonStatus"] + L["EQUIP_SLOT_C_DOWN"])}

    def giant_place(self):
        """What the giant's test asks of the scene Link is in (ModBoss_RoomToStand, ModBoss_UnderSky): its sky (SKYBOX_*,
        SKYBOX_NONE none), whether a room turned it off, and the rooms it has"""
        play = self.play()
        return {"sky": self.m.u8(play + L["PlayState.skyboxId"]),
                "sky_off": self.m.u8(play + L["PlayState.envCtx.skyboxDisabled"]),
                "rooms": self.m.u8(play + L["PlayState.roomList.count"])}

    def giant_body(self):
        """Link's body as ModBoss_PlayerBody reads it: his hurt cylinder's height (rebuilt every frame from his feet and
        head, in world units) and where it starts over his feet"""
        player = self.player()
        return {"height": s16(self.m.u16(player + L["Player.cylinder.dim.height"])),
                "y_shift": s16(self.m.u16(player + L["Player.cylinder.dim.yShift"]))}

    def set_fall_start(self, y):
        """Where Player measures Link's fall from (fallStartHeight: the last ground he stood on, which a step off a ledge
        leaves where the ledge was)"""
        self.m.write_u16(self.player() + L["Player.fallStartHeight"], int(y) & 0xFFFF)

    def button_status(self, button):
        """The interface's status of a C button (EQUIP_SLOT_C_*): BTN_DISABLED greyed"""
        return self.m.u8(self.save_base() + L["SaveContext.buttonStatus"] + button)

    def set_magic(self, value):
        """Magic Link has (and has learned: on a new file the meter grows, then fills to it, as the game's own upgrade
        does: Interface_Update)"""
        base = self.save_base()
        self.m.write_u8(base + L["SaveContext.save.saveInfo.playerData.isMagicAcquired"], 1)
        self.m.write_u8(base + L["SaveContext.save.saveInfo.playerData.magic"], value)

    def magic_capacity(self):
        """The magic meter's size (SaveContext.magicCapacity: 0 until it's grown)"""
        return s16(self.m.u16(self.save_base() + L["SaveContext.magicCapacity"]))


    def c_item(self, button):
        """(item, slot) on a C button of Link's own form, as equip_c writes them"""
        base = self.save_base()
        return (self.m.u8(base + L["SaveContext.save.saveInfo.equips.buttonItems"] + button),
                self.m.u8(base + L["SaveContext.save.saveInfo.equips.cButtonSlots"] + button))

    def give_item(self, slot, item):
        """An item in its inventory slot (the pause menu's: a mask Link has)"""
        self.m.write_u8(self.save_base() + L["SaveContext.save.saveInfo.inventory.items"] + slot, item)

    def inventory_item(self, slot):
        """The item in an inventory slot (ITEM_NONE: none)"""
        return self.m.u8(self.save_base() + L["SaveContext.save.saveInfo.inventory.items"] + slot)

    def take_off_mask(self):
        """Link's mask taken off at once (Player's and the save's), as a route's clean-up after a failure leaves it"""
        player = self.player()
        if player:
            self.m.write_u8(player + L["Player.currentMask"], L["PLAYER_MASK_NONE"])
        self.m.write_u8(self.save_base() + L["SaveContext.save.equippedMask"], L["PLAYER_MASK_NONE"])


    def dev_tools(self):
        """The developer kit's tools on, (1 << MOD_DEV_*) (src/mod_dev.h)"""
        return self.m.u32(self.sym("gModDev") + L["ModDevState.on"])


    def dev_blows(self):
        """How many blows the developer kit's boss blows have landed (ModDevState.blows: ModDev_BossBlowDue's count)"""
        return self.m.u16(self.sym("gModDev") + L["ModDevState.blows"])

    def set_dev_tool(self, tool, on=True):
        """A tool of the developer kit (its LAYOUT name, MOD_DEV_*) turned on or off, as its menus turn it (the word
        every feature asks with ModDev_On): in RAM, not the flash"""
        bits = self.dev_tools()
        bits = (bits | (1 << L[tool])) if on else (bits & ~(1 << L[tool]))
        self.m.write_u32(self.sym("gModDev") + L["ModDevState.on"], bits)


    def cycle_minutes(self):
        """The cycle's clock (ModClock_CycleMinutes), from the save's day and time"""
        return cycle_minutes(self.day(), self.time())

    def freeze_timer(self, actor):
        """An actor's freeze (Actor.freezeTimer: no update while it's above 0)"""
        return self.m.u16(actor + L["Actor.freezeTimer"])

    def set_freeze_timer(self, actor, frames):
        """An actor frozen for `frames` (Actor.freezeTimer: its update skipped while it counts down), as a stun leaves
        it: a step's keep (runner.keep) holds a fight's boss still while Link does what the step is about"""
        self.m.write_u16(actor + L["Actor.freezeTimer"], frames & 0xFFFF)

    def home(self, actor):
        """(x, y, z, yaw) where an actor was placed (its home), facing"""
        base = actor + L["Actor.home.pos"]
        x, y, z = (f32(self.m.u32(base + 4 * i)) for i in range(3))
        return x, y, z, s16(self.m.u16(actor + L["Actor.home.rot.y"]))

    def day(self):
        return self.m.u32(self.save_base() + L["SaveContext.save.day"])

    def lens(self, actor):
        """(the actor's Lens flag set, drawn last frame (Actor.isDrawn), the room's lens mode)"""
        play = self.play()
        return (bool(self.m.u32(actor + L["Actor.flags"]) & L["ACTOR_FLAG_REACT_TO_LENS"]),
                bool(self.m.u8(actor + L["Actor.isDrawn"])),
                self.m.u8(play + L["PlayState.roomCtx.curRoom.lensMode"]) if play else None)

    def set_mask(self, mask):
        """The mask Link wears written (Player.currentMask: PLAYER_MASK_*), as putting one on leaves it"""
        player = self.player()
        if player:
            self.m.write_u8(player + L["Player.currentMask"], mask)

    def give_ammo(self, item, slot, count):
        """An item with ammo in its inventory slot (Deku Nuts, bombs), `count` of it"""
        self.give_item(slot, item)
        self.m.write_u8(self.save_base() + L["SaveContext.save.saveInfo.inventory.ammo"] + slot, count)

    def ammo(self, slot):
        return self.m.u8(self.save_base() + L["SaveContext.save.saveInfo.inventory.ammo"] + slot)

    def drawn(self, actor):
        """Whether an actor is drawn (its draw set: a person its hours hide, away, has none)"""
        return self.m.u32(actor + L["Actor.draw"]) != 0

    def bottles(self, item):
        """How many of Link's bottles hold `item`"""
        items = self.save_base() + L["SaveContext.save.saveInfo.inventory.items"] + L["SLOT_BOTTLE_1"]
        return sum(1 for i in range(L["BOTTLE_MAX"]) if self.m.u8(items + i) == item)

    def locked_on(self, actor):
        """Whether Link's lock-on (Z) is on `actor`"""
        return bool(self.m.u8(actor + L["Actor.isLockedOn"]))

    def focused_on(self, actor):
        """Whether Link's lock-on (Z) is on `actor` as his own update has it (Player.focusActor, with Z targeting on):
        locked_on's Actor.isLockedOn is set in the actor's update, which a frozen actor never gets"""
        player = self.player()
        return (bool(player) and self.m.u32(player + L["Player.focusActor"]) == actor and
                bool(self.m.u32(player + L["Player.stateFlags1"]) & L["PLAYER_STATE1_Z_TARGETING"]))

    def bottle_slot(self, item):
        """The inventory slot of the first of Link's bottles holding `item` (SLOT_BOTTLE_*), or None"""
        items = self.save_base() + L["SaveContext.save.saveInfo.inventory.items"]
        for i in range(L["BOTTLE_MAX"]):
            if self.m.u8(items + L["SLOT_BOTTLE_1"] + i) == item:
                return L["SLOT_BOTTLE_1"] + i
        return None

    def playback_state(self):
        """The ocarina's playback staff's state (sPlaybackStaff: a teaching melody's, 0 once it's stopped)"""
        return self.m.u8(self.sym("sPlaybackStaff") + L["OcarinaStaff.state"])

    def last_song(self):
        play = self.play()
        return self.m.u16(play + L["PlayState.msgCtx.lastPlayedSong"]) if play else None

    def soaring_refused(self):
        """The scene's restriction on the Song of Soaring (interfaceCtx.restrictions: non-zero, refused)"""
        play = self.play()
        return self.m.u8(play + L["PlayState.interfaceCtx.restrictions.songOfSoaring"]) if play else None

    def songs_listened(self):
        """The songs free play listens for (msgCtx.ocarinaAvailableSongs: a bit by OCARINA_SONG_*)"""
        play = self.play()
        return self.m.u32(play + L["PlayState.msgCtx.ocarinaAvailableSongs"]) if play else 0

    def scarecrow_song(self):
        """(set, the audio code's row of its notes, raw) to put back with set_scarecrow_song"""
        row = self.sym("sOcarinaSongNotes") + L["OCARINA_SONG_SCARECROW_SPAWN"] * 20 * L["sizeof(OcarinaNote)"]
        return (self.m.u8(self.save_base() + L["SaveContext.save.saveInfo.scarecrowSpawnSongSet"]),
                self.m.read(row, 16 * L["sizeof(OcarinaNote)"]))

    def set_scarecrow_song(self, letters=None, saved=None):
        """The scarecrow's song written as Link's recording of `letters` is kept (the save's set flag, and its notes in
        the audio code's row, as a file's load copies them in: a pitch each from sButtonToPitchMap, a beat long,
        the rest of its 16 none), or `saved` (scarecrow_song's) put back"""
        row = self.sym("sOcarinaSongNotes") + L["OCARINA_SONG_SCARECROW_SPAWN"] * 20 * L["sizeof(OcarinaNote)"]
        flag = self.save_base() + L["SaveContext.save.saveInfo.scarecrowSpawnSongSet"]
        if saved is not None:
            self.m.write_u8(flag, saved[0])
            for i, b in enumerate(saved[1]):
                self.m.write_u8(row + i, b)
            return
        size = L["sizeof(OcarinaNote)"]
        pitches = self.m.read(self.sym("sButtonToPitchMap"), 5)
        data = bytearray()
        for i in range(16):
            note = bytearray(size)
            note[0] = pitches[L[SONG_BUTTON_INDEX[letters[i]]]] if i < len(letters) else L["OCARINA_PITCH_NONE"]
            note[L["OcarinaNote.length"]:L["OcarinaNote.length"] + 2] = (20 if i < len(letters) else 0).to_bytes(2, "big")
            note[L["OcarinaNote.volume"]] = 88 if i < len(letters) else 0
            data += note
        for i, b in enumerate(data):
            self.m.write_u8(row + i, b)
        self.m.write_u8(flag, 1)

    def heart_pieces(self):
        """The pieces of heart Link has towards his next container (questItems' count from QUEST_HEART_PIECE_COUNT)"""
        items = self.m.u32(self.save_base() + L["SaveContext.save.saveInfo.inventory.questItems"])
        return (items >> L["QUEST_HEART_PIECE_COUNT"]) & 0xF

    def set_rupees(self, value):
        """The wallet written (and the HUD's count still to come, the accumulator, emptied)"""
        base = self.save_base()
        self.m.write_u16(base + L["SaveContext.save.saveInfo.playerData.rupees"], value)
        self.m.write_u16(base + L["SaveContext.rupeeAccumulator"], 0)

    def has_quest(self, bit):
        """A quest item's bit of the save (QUEST_*: a song learned, a remains)"""
        return bool(self.m.u32(self.save_base() + L["SaveContext.save.saveInfo.inventory.questItems"]) & (1 << bit))

    def give_quest(self, bit):
        """A quest item given (the save's questItems bit): a song Link can then play"""
        addr = self.save_base() + L["SaveContext.save.saveInfo.inventory.questItems"]
        self.m.write_u32(addr, self.m.u32(addr) | (1 << bit))

    def take_quest(self, bit):
        """A quest item taken back (the save's questItems bit cleared): a boss's remains a step gave for its own end"""
        addr = self.save_base() + L["SaveContext.save.saveInfo.inventory.questItems"]
        self.m.write_u32(addr, self.m.u32(addr) & ~(1 << bit))

    def link_form(self):
        """The form Player is in now (Player.transformation, PLAYER_FORM_*), or None without him: a mask's change
        writes the save's (player_form) as it begins, and his own once it's over"""
        player = self.player()
        return self.m.u8(player + L["Player.transformation"]) if player else None

    def player_form(self):
        """The form the save has Link in (PLAYER_FORM_*): the one a scene starting puts him in"""
        return self.m.u8(self.save_base() + L["SaveContext.save.playerForm"])

    def set_player_form(self, form):
        """The save's form written (as a warp is under way: the scene coming makes Link in it)"""
        self.m.write_u8(self.save_base() + L["SaveContext.save.playerForm"], form)

    def rupees(self):
        """The wallet, with what the HUD has yet to count out (the accumulator)"""
        base = self.save_base()
        return (s16(self.m.u16(base + L["SaveContext.save.saveInfo.playerData.rupees"])) +
                s16(self.m.u16(base + L["SaveContext.rupeeAccumulator"])))

    # -------------------------------------------------------------------------------------------------------------
    # The memory route's set-ups (route.py's MEMORY): written as the game keeps them, as a warp is under way (Runner.warp)
    # for the scene coming to read them

    def set_clock(self, day, time):
        """The save's day and time (CLOCK_TIME): a scene started after it has that half-day's actors"""
        self.m.write_u32(self.save_base() + L["SaveContext.save.day"], day)
        self.m.write_u16(self.save_base() + L["SaveContext.save.time"], time)

    def time(self):
        return self.m.u16(self.save_base() + L["SaveContext.save.time"])

    def boss_stage_addr(self, actor):
        """Where a boss's story stage is kept (its boss save line, src/code/z_mod_boss_spawn.c's sBossSaves): the save
        for a CYCLE line, else the kit's session stage"""
        line, keep = boss_save_line(actor, self.mod)
        if keep == "MODBOSS_KEEP_CYCLE":
            return self.boss_save_byte("bossStage", line)
        # The session's stages are a static of z_mod_boss_spawn.c (sSessionStage), with no symbol: the one static
        # ModBossSave_Stage reads (its other reads are the save's and its own file's read-only lines)
        statics = self.elf.statics_of("ModBossSave_Stage")
        if len(statics) != 1:
            raise KeyError(f"the boss kit's session stages: ModBossSave_Stage reads {len(statics)} statics in .bss "
                           f"of {self.elf.path}, not one")
        return statics[0] + line

    def boss_stage(self, actor):
        return self.m.u8(self.boss_stage_addr(actor))

    def boss_session_flags_addr(self, actor):
        """Where a boss's SESSION flags are kept (ModBossSave_Has(actor, MODBOSS_KEEP_SESSION, ...)): the kit's static
        sSessionFlags, the one static ModBossSave_Flags reads (its other reads are the save's)"""
        line, _ = boss_save_line(actor, self.mod)
        statics = self.elf.statics_of("ModBossSave_Flags")
        if len(statics) != 1:
            raise KeyError(f"the boss kit's session flags: ModBossSave_Flags reads {len(statics)} statics in .bss "
                           f"of {self.elf.path}, not one")
        return statics[0] + line

    def set_boss_stage(self, actor, stage):
        self.m.write_u8(self.boss_stage_addr(actor), stage)

    def set_boss_session(self, actor, flags):
        """A boss's flags kept for the session (MODBOSS_SAVE_*: ModBossSave_Set(actor, MODBOSS_KEEP_SESSION, ...), the
        kit's sSessionFlags), as a new session leaves them (0: its intro not seen yet)"""
        self.m.write_u8(self.boss_session_flags_addr(actor), flags)

    def boss_spot_set_addr(self, actor):
        """Whether a boss's story has its spot this session (ModBossSave_SetSpot: its MODBOSS_AT_SPOT line puts what
        follows its story there, else at the line's own place): the kit's static sSessionSpotSet, the one static
        ModBossSave_HasSpot reads"""
        line, _ = boss_save_line(actor, self.mod)
        statics = self.elf.statics_of("ModBossSave_HasSpot")
        if len(statics) != 1:
            raise KeyError(f"the boss kit's session spots: ModBossSave_HasSpot reads {len(statics)} statics in .bss "
                           f"of {self.elf.path}, not one")
        return statics[0] + line

    def boss_spot_set(self, actor):
        return self.m.u8(self.boss_spot_set_addr(actor)) != 0

    def forget_boss_spot(self, actor):
        """Its spot gone for the session, as a stage set without one (or a CYCLE stage read in from a file) leaves it"""
        self.m.write_u8(self.boss_spot_set_addr(actor), 0)

    def song_event(self, song):
        """A song played as the game hands it to the scene (Message_Update: lastPlayedSong, the ocarina's EVENT mode);
        what the mode was, to put back (end_song_event) once it's been seen"""
        play = self.play()
        before = self.m.u16(play + L["PlayState.msgCtx.ocarinaMode"])
        self.m.write_u16(play + L["PlayState.msgCtx.lastPlayedSong"], song)
        self.m.write_u16(play + L["PlayState.msgCtx.ocarinaMode"], L["OCARINA_MODE_EVENT"])
        return before

    def end_song_event(self, before):
        play = self.play()
        if play:
            self.m.write_u16(play + L["PlayState.msgCtx.ocarinaMode"], before)

    def ocarina_mode(self):
        """The ocarina's mode (PlayState.msgCtx.ocarinaMode, OCARINA_MODE_*): the Song of Time's question
        (OCARINA_MODE_PROCESS_SOT), the inverted song's (_PROCESS_INVERTED_TIME), a refused song's box
        (_PROCESS_RESTRICTED_SONG: the scene's, or a REFUSE line's of src/mod_game_songs.def); None out of play"""
        play = self.play()
        return self.m.u16(play + L["PlayState.msgCtx.ocarinaMode"]) if play else None

    def pause(self):
        """The pause menu: {state, main, page, special, item, slot} (its state, its main state, the page shown, the
        cursor's special place, and the item and slot under the item page's cursor), or None out of play"""
        play = self.play()
        if not play:
            return None
        m, item_page = self.m, 2 * L["PAUSE_ITEM"]
        return {"state": m.u16(play + L["PlayState.pauseCtx.state"]),
                "main": m.u16(play + L["PlayState.pauseCtx.mainState"]),
                "page": m.u16(play + L["PlayState.pauseCtx.pageIndex"]),
                "special": s16(m.u16(play + L["PlayState.pauseCtx.cursorSpecialPos"])),
                "item": m.u16(play + L["PlayState.pauseCtx.cursorItem"] + item_page),
                "slot": m.u16(play + L["PlayState.pauseCtx.cursorSlot"] + item_page)}

    def pause_name(self):
        """The bytes of the pause menu's name panel (MOD_ITEM_NAME_TEX_SIZE at pauseCtx.nameSegment), or None"""
        play = self.play()
        seg = self.m.u32(play + L["PlayState.pauseCtx.nameSegment"]) if play else 0
        return self.m.read(seg, L["MOD_ITEM_NAME_TEX_SIZE"]) if seg else None

    def c_icon(self, button):
        """The bytes of a C button's icon (EQUIP_SLOT_C_*) in the interface's icon buffer (ICON_ITEM_TEX_SIZE each, at
        the button's place: Interface_LoadItemIconImpl's), or None"""
        play = self.play()
        seg = self.m.u32(play + L["PlayState.interfaceCtx.iconItemSegment"]) if play else 0
        return self.m.read(seg + button * L["ICON_ITEM_TEX_SIZE"], L["ICON_ITEM_TEX_SIZE"]) if seg else None

    def item_icon_blocks(self):
        """Where each of the item registry's icons is in RAM (gModItemIcons: up to MOD_ITEM_ICONS blocks of the actors'
        heap, each taken while an icon is drawn from it and given back two frames after its last), the taken ones"""
        base = self.sym("gModItemIcons")
        return [a for a in (self.m.u32(base + 4 * i) for i in range(L["MOD_ITEM_ICONS"])) if a]

    def item_icon_space(self):
        """How much of the actors' heap the item registry's icons hold (bytes: ICON_ITEM_TEX_SIZE a block), 0 while it
        has none"""
        return len(self.item_icon_blocks()) * L["ICON_ITEM_TEX_SIZE"]

    def item_icon_cache(self):
        """The bytes of each of the item registry's icons in RAM (item_icon_blocks'), [] while it has none"""
        return [self.m.read(a, L["ICON_ITEM_TEX_SIZE"]) for a in self.item_icon_blocks()]

    def equip_c(self, button, item, slot):
        """An item on a C button of Link's own form (BUTTON_ITEM_EQUIP and C_SLOT_EQUIP of form 0)"""
        base = self.save_base()
        self.m.write_u8(base + L["SaveContext.save.saveInfo.equips.buttonItems"] + button, item)
        self.m.write_u8(base + L["SaveContext.save.saveInfo.equips.cButtonSlots"] + button, slot)

    def loaded_overlays(self):
        """[(actor id, bytes in RAM)] of the actor overlays loaded now (gActorOverlayTable's loadedRamAddr)"""
        m = self.m
        found = self.elf.find("gActorOverlayTable")
        if not found:
            return []
        base, total = found
        size = L["sizeof(ActorOverlay)"]
        out = []
        for i in range(total // size):
            entry = base + i * size
            if m.u32(entry + L["ActorOverlay.loadedRamAddr"]):
                out.append((i, m.u32(entry + L["ActorOverlay.vramEnd"]) - m.u32(entry + L["ActorOverlay.vramStart"])))
        return out

    def actor_name(self, actor_id):
        """ovl_<Name> of an actor id, from the build's actor table (include/tables/actor_table.h beside the ELF)"""
        if not hasattr(self, "_actor_names"):
            self._actor_names = actor_names(Path(self.elf.path).resolve().parents[2])
        return self._actor_names.get(actor_id, f"actor 0x{actor_id:X}")

    # -------------------------------------------------------------------------------------------------------------
    # The file select

    def fs(self, field):
        addr = self.file_select()
        if not addr:
            return None
        return s16(self.m.u16(addr + L["FileSelectState." + field]))

    def fs_occupied(self, slot):
        addr = self.file_select()
        return bool(addr) and self.m.read(addr + L["FileSelectState.newf"] + 6 * slot, 6) == b"ZELDA3"

    # -------------------------------------------------------------------------------------------------------------
    # A crash

    def cstr(self, addr, limit=120):
        try:
            raw = self.m.read(addr, limit)
        except Exception:  # noqa: BLE001
            return None
        raw = raw.split(b"\0")[0]
        return "".join(chr(c) if 32 <= c < 127 else "?" for c in raw)

    def fault(self):
        """None, or what crashed: {thread, pc, where, ra, ra_where, cause, cause_code, what, badvaddr, kind, hungup}"""
        m = self.m
        found = self.elf.find("sFaultInstance")
        if found is None:
            return None
        mgr = m.u32(found[0])
        if not mgr:
            return None
        thread = m.u32(mgr + L["FaultMgr.faultedThread"])
        if not thread:
            return None
        pc = m.u32(thread + L["OSThread.context.pc"])
        cause = m.u32(thread + L["OSThread.context.cause"])
        code = (cause >> 2) & 0x1F
        out = {
            "thread": m.u32(thread + L["OSThread.id"]),
            "pc": f"0x{pc:08X}",
            "where": self.name_pc(pc),
            "ra": f"0x{m.u32(thread + L['OSThread.context.ra']):08X}",
            "ra_where": self.name_pc(m.u32(thread + L["OSThread.context.ra"])),
            "sp": f"0x{m.u32(thread + L['OSThread.context.sp']):08X}",
            "cause": f"0x{cause:08X}",
            "cause_code": code,
            "what": CAUSES.get(code, f"exception {code}"),
            "badvaddr": f"0x{m.u32(thread + L['OSThread.context.badvaddr']):08X}",
            "kind": {1: "a CPU break", 2: "a fault"}.get(m.u8(mgr + L["FaultMgr.msgId"]), "a fault"),
            "hungup": None,
        }
        # A hang-up the game called itself (Fault_AddHungupAndCrash: "HungUp file:line"), named by its fault client
        hangup = self.elf.find("Fault_HangupFaultClient")
        client = m.u32(mgr + L["FaultMgr.clients"])
        n = 0
        while client and n < 16:
            if hangup and m.u32(client + L["FaultClient.callback"]) == hangup[0]:
                out["hungup"] = self.cstr(m.u32(client + L["FaultClient.arg0"]))
            client = m.u32(client + L["FaultClient.next"])
            n += 1
        return out

    def name_pc(self, addr):
        """'Function+0xOFF' for an address in the code segment or in an overlay loaded now, else None"""
        tables = (
            ("gActorOverlayTable", "actor overlay", L["sizeof(ActorOverlay)"], "ActorOverlay"),
            ("gGameStateOverlayTable", "game state overlay", L["sizeof(GameStateOverlay)"], "GameStateOverlay"),
            ("gKaleidoMgrOverlayTable", "kaleido overlay", L["sizeof(KaleidoMgrOverlay)"], "KaleidoMgrOverlay"),
            ("gEffectSsOverlayTable", "effect overlay", L["sizeof(EffectSsOverlay)"], "EffectSsOverlay"),
        )
        m = self.m
        try:
            for table, what, size, struct_name in tables:
                found = self.elf.find(table)
                if not found:
                    continue
                base, total = found
                for i in range(total // size if total else 0):
                    entry = base + i * size
                    loaded = m.u32(entry + L[struct_name + ".loadedRamAddr"])
                    if not loaded:
                        continue
                    vram_start = m.u32(entry + L[struct_name + ".vramStart"])
                    vram_end = m.u32(entry + L[struct_name + ".vramEnd"])
                    if loaded <= addr < loaded + (vram_end - vram_start):
                        name = self.elf.func_at(addr - loaded + vram_start)
                        return f"{name or '?'} ({what} {i}, loaded at 0x{loaded:08X})"
        except Exception:  # noqa: BLE001 - a crash is reported with what can be read
            pass
        return self.elf.func_at(addr)



# ---------------------------------------------------------------------------------------------------------------------
# The layout's check (scripts/check.sh)

def trial_layout(mod):
    """The trial's scene numbers and its enemy's actor id as the route works them out (mod_scenes, mod_actor_id), with
    the C expressions that give them"""
    out = []
    scenes = mod_scenes(mod)
    for name in TRIAL_SCENES:
        if name not in scenes:
            raise SystemExit(f"error: {mod}/src/mod_scenes.def has no line {name}: not a trial checkout")
        scene_id, entr = scenes[name]
        upper = name.upper()
        out.append((f"SCENE_{upper}", f"SCENE_{upper}", scene_id))
        out.append((f"ENTRANCE({upper}, 0)", f"ENTRANCE({upper}, 0)", entrance(entr, 0)))
    # Its enemy's actor id, as the route reads it from the patch
    enemy = mod_actor_id(TRIAL_ENEMY, mod)
    if enemy is None:
        raise SystemExit(f"error: {mod}/patches/0001-mod-hooks.patch has no actor table line for {TRIAL_ENEMY}: not a "
                         "trial checkout")
    name = "ACTOR_" + TRIAL_ENEMY.upper()
    out.append((name, name, enemy))
    # Its imported models' actors and object, as the route parses them (the patch's actor table lines, the objects'
    # list)
    ids = {**mod_actors(mod), **mod_objects(mod)}
    for name in TRIAL_ACTORS + TRIAL_OBJECTS:
        if name not in ids:
            raise SystemExit(f"error: {mod} has no {name}: not a trial checkout with its models")
        out.append((name, name, ids[name]))
    # Its ocarina song's teacher, by the slot its line in the patch gives it (none when the trial has no song: the
    # mod's own songs left it none, tools/kit.py trial)
    teacher = mod_actor(mod, TRIAL_TEACHER)
    if teacher is None and not trial_song_left_out(mod):
        raise SystemExit(f"error: {mod}/patches/0001-mod-hooks.patch has no actor {TRIAL_TEACHER}: not a trial checkout")
    if teacher is not None:
        out.append((f"ACTOR_{TRIAL_TEACHER.upper()}", f"ACTOR_{TRIAL_TEACHER.upper()}", teacher))
    # Its minigame (6.10): the runner's actor id, his quest's and minigame's places, his mark's distance
    try:
        game = trial_minigame(mod)
    except ValueError as e:
        raise SystemExit(f"error: {mod}: not a trial checkout with its minigame ({e})")
    name, quest, line = TRIAL_RUNNER
    out.append((f"ACTOR_{name.upper()}", f"ACTOR_{name.upper()}", game["actor"]))
    out.append((quest, quest, game["quest"]))
    out.append((line, line, game["game"]))
    out.append((f"{name.upper()}_MARK_DIST", f"(s32){name.upper()}_MARK_DIST", game["mark"]))
    out += [(f"MOD_TRIAL_RUNNER_TEXT_{t}", f"MOD_TRIAL_RUNNER_TEXT_{t}", v) for t, v in game["texts"].items()]
    # Its journal: the item's id and C slot as the route works them out from src/mod_items.def, its quest's step text
    journal = trial_journal(mod)
    if journal is None:
        raise SystemExit(f"error: {mod} has no {TRIAL_JOURNAL} in src/mod_items.def or {TRIAL_QUEST_TEXT}: not a trial "
                         "checkout with its journal")
    out += [(TRIAL_JOURNAL, TRIAL_JOURNAL, journal["item"]),
            ("the journal's C slot", f"MOD_POUCH_SLOT_FIRST + {TRIAL_JOURNAL} - MOD_ITEM_ID_FIRST", journal["slot"]),
            (TRIAL_QUEST_TEXT, TRIAL_QUEST_TEXT, journal["step"])]
    # Its sounds' ids as the route works them out (mod_sfx), against C's
    out += [(name, name, value) for name, value in mod_sfx(mod).items()]
    # Its skeletons (6.7): their actors and object, and each actor's ModSkel right after its Actor, where the route reads
    # its SkelAnime (Game.skel)
    for name in TRIAL_SKELETONS + TRIAL_SKELETON_OBJECTS:
        if name not in ids:
            raise SystemExit(f"error: {mod} has no {name}: not a trial checkout with its skeletons")
        out.append((name, name, ids[name]))
    for struct_name in TRIAL_SKELETON_STRUCTS:
        out.append((f"offsetof({struct_name}, skel)", f"offsetof({struct_name}, skel)", L["sizeof(Actor)"]))
    # Its two bosses (trial-boss-templates): their actors, and their structs' fields where their steps read them
    for name in (TRIAL_BOSS, TRIAL_ROOM_BOSS):
        actor = mod_actor_id(name, mod)
        if actor is None:
            raise SystemExit(f"error: {mod}/patches/0001-mod-hooks.patch has no actor table line for {name}: not a trial "
                             "checkout with its bosses")
        out.append((f"ACTOR_{name.upper()}", f"ACTOR_{name.upper()}", actor))
    for struct_name, fields in TRIAL_BOSS_FIELDS.items():
        out += [(f"{struct_name}.{field}", f"offsetof({struct_name}, {field})", offset)
                for field, offset in fields.items()]
    # Its body of the game's own: its actor, its ModSkel where Game.skel reads it, its joint tables the cow's length
    if TRIAL_BODY not in ids:
        raise SystemExit(f"error: {mod} has no {TRIAL_BODY}: not a trial checkout with its body")
    out += [(TRIAL_BODY, TRIAL_BODY, ids[TRIAL_BODY]),
            (f"offsetof({TRIAL_BODY_STRUCT}, skel)", f"offsetof({TRIAL_BODY_STRUCT}, skel)", L["sizeof(Actor)"]),
            ("OBJ_TRIAL_BODY_BODY_LIMB_MAX", "OBJ_TRIAL_BODY_BODY_LIMB_MAX", L["COW_LIMB_MAX"])]
    return out

# The trial's own headers the trial's layout reads (its minigame's actor and line)
TRIAL_INCLUDES = ["mod_game.h", f"overlays/actors/ovl_{TRIAL_RUNNER[0]}/z_{TRIAL_RUNNER[0].lower()}.h"]

def trial_song_left_out(mod):
    """Whether tools/kit.py trial wrote no song (its line and its teacher both missing): the mod's own songs fill the
    registry (MOD_SONG_MAX), or clash with every melody the trial's could be"""
    return mod_actor(mod, TRIAL_TEACHER) is None and not any(s["song"] == TRIAL_SONG for s in mod_songs(mod))

def trial_text_errors(mod):
    """What's wrong with the trial person's texts as the route reads them (its header's defines): each the id of the
    message new-text wrote for it (the DEFINE_MESSAGE under the comment naming its define, in the trial's
    assets/text/mod_message_data.h), its greeting a three-choice box. A source of its own, not the header compiled
    back to itself"""
    texts = trial_person_texts(mod)
    data = (Path(mod) / "assets/text/mod_message_data.h").read_text()
    errors = []
    for name in TRIAL_PERSON_TEXTS:
        define = f"MOD_{TRIAL_PERSON.upper()}_" + ("HINT_ABOUT" if name == "HINT" else f"TEXT_{name}")
        if name not in texts:
            errors.append(f"{mod}/src/{TRIAL_PERSON_HEADER} has no {define}: not a trial checkout")
            continue
        m = re.search(rf"^//[^\n]*\b{define} \([^\n]*\n\s*DEFINE_MESSAGE\(\s*(0x[0-9A-Fa-f]+)"
                      r"(.*?)(?=^DEFINE_MESSAGE|^//|\Z)", data, re.M | re.S)
        if not m:
            errors.append(f"{define}: no message under a comment naming it in assets/text/mod_message_data.h")
        elif int(m.group(1), 16) != texts[name]:
            errors.append(f"{define} is 0x{texts[name]:04X}, but its message is {m.group(1)}")
        elif name == "HELLO" and "THREE_CHOICE" not in m.group(2):
            errors.append(f"{define}'s message isn't a three-choice box: the route picks its second and third choices")
    return errors

# After the headers, before the expressions: the debug registers' macros (regs.h, gRegEditor->data[...]) made into
# their offsets in the RegEditor, gRegEditor pointed at 0 for this file alone
LAYOUT_PRELUDE = ["#define gRegEditor ((RegEditor*)0)"]

def layout_c(path, trial=None):
    rows = LAYOUT + (trial_layout(trial) if trial else [])
    lines = ["/* Written by tools/playtest/mm.py --layout-c (scripts/check.sh): the play test's offsets and numbers, "
             "as the game's headers have them */"]
    trial_includes = (TRIAL_INCLUDES + list(TRIAL_SKELETON_INCLUDES) + [TRIAL_BODY_INCLUDE] +
                      list(TRIAL_BOSS_INCLUDES) if trial else [])
    lines += [f'#include "{h}"' for h in LAYOUT_INCLUDES + trial_includes]
    lines += [""] + LAYOUT_PRELUDE
    lines += ["", "u32 gPlaytestLayout[] = {"]
    lines += [f"    {expr}, /* {name} */" for name, expr, _ in rows]
    lines += ["};", ""]
    Path(path).write_text("\n".join(lines))

# Structures the game defines in a C file of its own, not a header (so no IDO expression reaches them): read by their
# global's symbol (the ELF's) at the offsets the decomp's file gives each field, which check_layout reads back from it
# (its "/* 0xNN */ type name;" lines). The quake's and the distortion's requests (z_quake.c), for a trace's numbers
SOURCE_STRUCTS = {
    "QuakeRequest": ("src/code/z_quake.c", {"type": 0x08, "y": 0x0C, "x": 0x0E, "fov": 0x10, "upRollOffset": 0x12,
                                            "timer": 0x1E}),
    "DistortionRequest": ("src/code/z_quake.c", {"type": 0x04, "timer": 0x08}),
}
SOURCE_SIZES = {"QuakeRequest": 0x24}

def source_struct_errors(decomp=None):
    """Each SOURCE_STRUCTS field's offset against its typedef in the decomp's file (and SOURCE_SIZES' sizes)"""
    decomp = Path(decomp) if decomp else MOD / "decomp"
    errors = []
    for struct_name, (rel, fields) in SOURCE_STRUCTS.items():
        try:
            text = (decomp / rel).read_text()
        except OSError as e:
            errors.append(f"{struct_name}: the decomp's {rel} can't be read ({e})")
            continue
        m = re.search(r"typedef struct \{([^{}]*)\}\s*" + struct_name + r"\s*;\s*(?://\s*size = (0x[0-9A-Fa-f]+))?",
                      text, re.S)
        if not m:
            errors.append(f"{struct_name}: no typedef of it in the decomp's {rel}")
            continue
        body = m.group(1)
        for field, offset in fields.items():
            fm = re.search(r"/\*\s*(0x[0-9A-Fa-f]+)\s*\*/\s*[\w*]+\s+" + field + r"\b", body)
            if not fm or int(fm.group(1), 16) != offset:
                errors.append(f"{struct_name}.{field}: the play test reads it at 0x{offset:X}, the decomp's {rel} has "
                              f"{fm.group(1) if fm else 'no such field'}")
        size = SOURCE_SIZES.get(struct_name)
        if size is not None and (m.group(2) is None or int(m.group(2), 16) != size):
            errors.append(f"{struct_name}: the play test steps its entries 0x{size:X} apart, the decomp's {rel} says "
                          f"its size is {m.group(2)}")
    return errors

def check_layout(obj, trial=None):
    rows = LAYOUT + (trial_layout(trial) if trial else [])
    elf = Elf(obj)
    data = elf.section(".data")
    if data is None or len(data) < 4 * len(rows):
        raise SystemExit(f"error: {obj} has no data for the play test's layout")
    bad = 0
    for i, (name, expr, value) in enumerate(rows):
        got, = struct.unpack_from(">I", data, 4 * i)
        if got != value:
            bad += 1
            print(f"error: the play test reads {name} as 0x{value:X}, but the game's headers make it 0x{got:X} "
                  f"({expr}): fix LAYOUT in tools/playtest/mm.py (or the trial's parse of src/mod_scenes.def)",
                  file=sys.stderr)
    # The buttons the harness presses (emu.BTN, the input plugin's word) are the headers' bits: each name a BTN_ row
    import emu
    buttons = {name[4:]: value for name, _, value in LAYOUT if name.startswith("BTN_")}
    if buttons != emu.BTN:
        bad += 1
        print(f"error: tools/playtest/emu.py's BTN {emu.BTN} isn't LAYOUT's BTN_ rows, the game's bits {buttons}",
              file=sys.stderr)
    texts = trial_text_errors(trial) if trial else []
    for error in texts:
        print(f"error: the trial person's texts: {error}", file=sys.stderr)
    for error in source_struct_errors():
        bad += 1
        print(f"error: {error}: fix SOURCE_STRUCTS in tools/playtest/mm.py", file=sys.stderr)
    if bad or texts:
        raise SystemExit(1)
    print(f"== the play test's layout: {len(rows)} offsets and numbers match the game's headers, the buttons it "
          f"presses their bits" + (f", the trial person's {len(TRIAL_PERSON_TEXTS)} texts their messages" if trial
                                   else ""))

def main():
    args = sys.argv[1:]
    trial = None
    if "--trial" in args:
        i = args.index("--trial")
        trial = Path(args[i + 1])
        del args[i:i + 2]
    if len(args) == 2 and args[0] == "--layout-c":
        layout_c(args[1], trial)
    elif len(args) == 2 and args[0] == "--check-layout":
        check_layout(args[1], trial)
        if trial:
            check_shop_texts(trial)
    else:
        raise SystemExit(__doc__)

if __name__ == "__main__":
    main()
