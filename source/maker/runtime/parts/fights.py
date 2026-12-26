"""
The runtime's fights of the game's own (maker/README.md, "The boss"): Boss_Maker_Game, the unseen keeper of a boss of
the game's fought as the game has it in a room of a project's scene. Its record (MOD_MAKER_TABLE_FIGHTS) names the boss,
what it's fought with (MOD_MAKER_TABLE_HELPERS), how its fight ends and what's won, all written by makerkit from its
list of the game's fights (maker/makerkit/fights.py). Started by the kit's new-actor (--kind room_boss) and its code the
runtime's own (maker/runtime/src/overlays/actors/ovl_Boss_Maker_Game/).

The boss is the game's actor, untouched but for what it asks its scene and its save, which the game's lines below ask
the dispatcher instead: a project's scene is no temple (a temple cleared elsewhere in the save has no say in it), and
while a fight is on there it plays as the lair the fight is from (mod_hooks.h's ModHooks_InProject and _PlaysAs). What
the game takes for granted of a lair is asked for too: its sky, its sandstorm and its lights are only what a scene has.
"""

import re


def commands(kit):
    kit.kit("new-actor", "Boss_Maker_Game", "--kind", "room_boss", "--plain", "--manual-by-kit", "part", "--about",
            "the Zelda maker's keeper of a fight of the game's own: its boss brought into a project's room, the room "
            "sealed, its end seen and its reward put out")


# Its overlay's size budget: 14,672 bytes, nearly all of it the boss kit's room (its seal, clear and rewards)
BUDGET = """\
    "ovl_Boss_Maker_Game": 16384,           # 14672 (14.3 KB): the maker's keeper of a fight of the game's: the
                                            # room kit, and its boss brought in and its scene's lights; set by the
                                            # maker's fights part
"""

HOOKS_H_OLD = "s32 ModHooks_DayNumber(void* dest);\n"
HOOKS_H_NEW = HOOKS_H_OLD + """\
// The Zelda maker's (mod_maker.h). Whether this scene is one of a project's: a temple the save says is cleared is none
// of its business, and a boss's cutscene seen in it stays seen, as in a dungeon. And the scene of the game's whose
// rules hold here: a lair's while a fight of the game's own is on in one of a project's rooms (where the Giant's and
// the Fierce Deity's Masks can be worn, the pots that come back, Gyorg's catch), this one's otherwise
s32 ModHooks_InProject(struct PlayState* play);
s32 ModHooks_PlaysAs(struct PlayState* play);
// Every frame, its actors updated: no sky and no sandstorm asked for where the scene hasn't what they're drawn from
// (its own sky, the field's keep): Twinmold asks for both, and a project's scene may have neither
void ModHooks_Weather(struct PlayState* play);
"""
HOOKS_C_OLD = "s32 ModHooks_DayScreen(GraphicsContext* gfxCtx, void** left, void** right) {\n"
HOOKS_C_NEW = """s32 ModHooks_InProject(PlayState* play) {
    return ModMaker_InProject(play);
}

s32 ModHooks_PlaysAs(PlayState* play) {
    return ModMaker_PlaysAs(play);
}

void ModHooks_Weather(PlayState* play) {
    if (play->skyboxCtx.staticSegments[0] == NULL) {
        play->skyboxId = SKYBOX_NONE;
    }
    if (play->objectCtx.slots[play->objectCtx.subKeepSlot].id != GAMEPLAY_FIELD_KEEP) {
        play->envCtx.sandstormState = SANDSTORM_OFF;
    }
}

""" + HOOKS_C_OLD

GIANT_OLD = "    return play->sceneId == SCENE_INISIE_BS;\n"
GIANT_NEW = "    return ModHooks_PlaysAs(play) == SCENE_INISIE_BS;\n"

ACTORS = "decomp/src/overlays/actors/"
# A lair whose temple is cleared has its reward out and no boss: never one in a project's scene (its keeper says)
CLEARED = [
    ("ovl_Boss_01/z_boss_01.c", '#include "z64shrink_window.h"\n',
     "        if (CHECK_WEEKEVENTREG(WEEKEVENTREG_CLEARED_WOODFALL_TEMPLE)) {\n",
     "        if (CHECK_WEEKEVENTREG(WEEKEVENTREG_CLEARED_WOODFALL_TEMPLE) && !ModHooks_InProject(play)) { // Mod: a "
     "project's\n"),
    ("ovl_Boss_02/z_boss_02.c", '#include "z64shrink_window.h"\n',
     "    if (CHECK_WEEKEVENTREG(WEEKEVENTREG_CLEARED_STONE_TOWER_TEMPLE) &&\n"
     "        (TWINMOLD_GET_TYPE(&this->actor) == TWINMOLD_TYPE_RED)) {\n",
     "    if (CHECK_WEEKEVENTREG(WEEKEVENTREG_CLEARED_STONE_TOWER_TEMPLE) && !ModHooks_InProject(play) && // Mod: a "
     "project's\n"
     "        (TWINMOLD_GET_TYPE(&this->actor) == TWINMOLD_TYPE_RED)) {\n"),
    ("ovl_Boss_02/z_boss_02.c", None,
     "            if (CHECK_WEEKEVENTREG(WEEKEVENTREG_CLEARED_STONE_TOWER_TEMPLE) ||\n",
     "            if ((CHECK_WEEKEVENTREG(WEEKEVENTREG_CLEARED_STONE_TOWER_TEMPLE) && !ModHooks_InProject(play)) || "
     "// Mod\n"),
    ("ovl_Boss_03/z_boss_03.c", '#include "vt.h"\n',
     "    if (CHECK_WEEKEVENTREG(WEEKEVENTREG_CLEARED_GREAT_BAY_TEMPLE)) {\n",
     "    if (CHECK_WEEKEVENTREG(WEEKEVENTREG_CLEARED_GREAT_BAY_TEMPLE) && !ModHooks_InProject(play)) { // Mod: a "
     "project's\n"),
    ("ovl_Boss_Hakugin/z_boss_hakugin.c", '#include "z64rumble.h"\n',
     "    if (CHECK_WEEKEVENTREG(WEEKEVENTREG_CLEARED_SNOWHEAD_TEMPLE)) {\n",
     "    if (CHECK_WEEKEVENTREG(WEEKEVENTREG_CLEARED_SNOWHEAD_TEMPLE) && !ModHooks_InProject(play)) { // Mod: a "
     "project's\n"),
]
# What the game lets Link do, and has come back, in a lair by its scene: by the scene this room plays as
PLAYS_AS = [
    ("decomp/src/code/z_parameter.c", None,
     "                    if (play->sceneId != SCENE_INISIE_BS) {\n",
     "                    if (ModHooks_PlaysAs(play) != SCENE_INISIE_BS) { // Mod: or a project's room\n"),
    ("decomp/src/code/z_parameter.c", None,
     "                    if ((play->sceneId != SCENE_MITURIN_BS) && (play->sceneId != SCENE_HAKUGIN_BS) &&\n"
     "                        (play->sceneId != SCENE_SEA_BS) && (play->sceneId != SCENE_INISIE_BS) &&\n"
     "                        (play->sceneId != SCENE_LAST_BS)) {\n",
     "                    s32 lair = ModHooks_PlaysAs(play); // Mod: or a project's room\n\n"
     "                    if ((lair != SCENE_MITURIN_BS) && (lair != SCENE_HAKUGIN_BS) && (lair != SCENE_SEA_BS) &&\n"
     "                        (lair != SCENE_INISIE_BS) && (lair != SCENE_LAST_BS)) {\n"),
    ("decomp/src/code/z_parameter.c", None,
     "        (play->sceneId != SCENE_LAST_GORON) && (play->sceneId != SCENE_LAST_ZORA) &&\n"
     "        (play->sceneId != SCENE_LAST_LINK)) {\n",
     "        (play->sceneId != SCENE_LAST_GORON) && (play->sceneId != SCENE_LAST_ZORA) &&\n"
     "        (play->sceneId != SCENE_LAST_LINK) && !ModHooks_InProject(play)) { // Mod: a project's is a dungeon\n"),
    ("decomp/src/overlays/actors/ovl_player_actor/z_player.c", None,
     "    if (play->sceneId != SCENE_SEA_BS) {\n",
     "    if (ModHooks_PlaysAs(play) != SCENE_SEA_BS) { // Mod: or a project's room\n"),
    (ACTORS + "ovl_Obj_Tsubo/z_obj_tsubo.c", '#include "z_en_item00.h"\n',
     "    return (play->sceneId != SCENE_HAKUGIN_BS) && (play->sceneId != SCENE_INISIE_BS);\n",
     "    s32 lair = ModHooks_PlaysAs(play); // Mod: or a project's room\n\n"
     "    return (lair != SCENE_HAKUGIN_BS) && (lair != SCENE_INISIE_BS);\n"),
]

# Wart's bubbles draw themselves by a list of the room's bosses, taking each for one of them: only they are, whatever
# else fights there (one too many is written past the list's end, over the heap)
BUBBLES = [
    ("        if (tanron2->params < 100) {\n",
     "        if ((tanron2->id == ACTOR_EN_TANRON2) && (tanron2->params < 100)) { // Mod: no other boss\n"),
    ("        if ((tanron2->params < 100) && (((EnTanron2*)tanron2)->unk_15B != 0)) {\n",
     "        if ((tanron2->id == ACTOR_EN_TANRON2) && (tanron2->params < 100) && // Mod: no other boss\n"
     "            (((EnTanron2*)tanron2)->unk_15B != 0)) {\n"),
    ("        if ((tanron2->params < 100) && (((EnTanron2*)tanron2)->unk_15B != 0) &&\n",
     "        if ((tanron2->id == ACTOR_EN_TANRON2) && (tanron2->params < 100) && // Mod: no other boss\n"
     "            (((EnTanron2*)tanron2)->unk_15B != 0) &&\n"),
]

# An actor that changes the room's light by its scene's list (a Dinolfos's fire: the twelfth) has it only where the list
# has that many: a project's scene has its own lights, and past its end is no light
LIGHTS = ("decomp/src/code/z_kankyo.c",
          "        (envCtx->lightSettingOverride <= LIGHT_SETTING_MAX)) {\n",
          "        (envCtx->lightSettingOverride <= LIGHT_SETTING_MAX) &&\n"
          "        (envCtx->lightSettingOverride < envCtx->numLightSettings)) { // Mod: one the scene has\n")

# Twinmold's sky and sandstorm, asked for every frame of his fight: only where the scene has them to draw
WEATHER_AT = "    Environment_Update(this, &this->envCtx, &this->lightCtx, &this->pauseCtx, "
WEATHER = ("decomp/src/code/z_play.c", WEATHER_AT,
           "    ModHooks_Weather(this); // Mod: only a sky and a storm the scene has\n" + WEATHER_AT)


def edits(kit):
    kit.sub("tools/check_sizes.py", r'^ *"ovl_Boss_Maker_Game": [^\n]*\n', lambda m: BUDGET)
    kit.edit("src/mod_hooks.h", HOOKS_H_OLD, HOOKS_H_NEW)
    kit.edit("src/code/z_mod_hooks.c", HOOKS_C_OLD, HOOKS_C_NEW)
    kit.edit("src/code/z_mod_ability.c", GIANT_OLD, GIANT_NEW)
    if not re.search(r'^#include "mod_hooks\.h"', kit.read("src/code/z_mod_ability.c"), re.M):
        kit.sub("src/code/z_mod_ability.c", r'^#include "mod_ability\.h"\n', lambda m: m.group(0) +
                '#include "mod_hooks.h"\n')
    for rel, after, old, new in [(ACTORS + rel, *rest) for rel, *rest in CLEARED] + PLAYS_AS:
        kit.edit(rel, old, new)
        if after is not None:
            kit.edit(rel, after, after + '#include "mod_hooks.h" // Mod\n')
    for old, new in BUBBLES:
        kit.edit(ACTORS + "ovl_En_Tanron2/z_en_tanron2.c", old, new)
    kit.edit(*LIGHTS)
    kit.edit(*WEATHER)
    kit.kit("save-patch")


# The manifest's rows (maker/runtime/manifest.py): its actor's id, its records' sizes, how a fight ends, and where in it
# the play test reads its state (never an offset by hand)
MANIFEST_INCLUDES = ["overlays/actors/ovl_Boss_Maker_Game/z_boss_maker_game.h",
                     "overlays/actors/ovl_En_Wiz/z_en_wiz.h"]
MANIFEST = [(e, e) for e in (
    "MOD_MAKER_TABLE_FIGHTS", "MOD_MAKER_TABLE_HELPERS",
    "ACTOR_BOSS_MAKER_GAME", "sizeof(ModMakerGameFightRec)", "sizeof(ModMakerHelperRec)",
    *(f"EVENTINF_INTRO_CS_WATCHED_{b}" for b in ("GOHT", "ODOLWA", "TWINMOLD", "GYORG", "IGOS_DU_IKANA", "WART",
                                                 "MAJORA", "GOMESS")), "EVENTINF_ENTR_CS_WATCHED_GOHT",
    "sizeof(BossMakerGame)", "BOSS_MAKER_GAME_HELPERS", "BOSS_MAKER_GAME_LIGHTS",
    "BOSS_MAKER_GAME_HELPER_FIGHT", "BOSS_MAKER_GAME_HELPER_BEATEN",
    "BOSS_MAKER_GAME_END_WARP", "BOSS_MAKER_GAME_END_GONE", "BOSS_MAKER_GAME_END_LEAVE",
    "BOSS_MAKER_GAME_THERE", "BOSS_MAKER_GAME_GIANT", "BOSS_MAKER_GAME_POOL",
    "BOSS_MAKER_GAME_STATE_WAIT", "BOSS_MAKER_GAME_STATE_THERE", "BOSS_MAKER_GAME_STATE_FIGHT",
    "BOSS_MAKER_GAME_STATE_WON", "BOSS_MAKER_GAME_STATE_REWARD",
    "offsetof(BossMakerGame, rec)", "offsetof(BossMakerGame, state)", "offsetof(BossMakerGame, lightsIn)",
    "offsetof(BossMakerGame, heartOut)", "offsetof(BossMakerGame, warpOut)", "offsetof(BossMakerGame, room.sealed)",
    "offsetof(BossMakerGame, reward.heartOut)", "offsetof(BossMakerGame, reward.warpOut)",
    # (where a blow lands on the Wizrobe the play test beats)
    "offsetof(EnWiz, actor.colChkInfo.damageEffect)", "offsetof(EnWiz, collider.base.acFlags)", "AC_HIT")]
ROUTE_PARTS = ["maker_fights.py"]
