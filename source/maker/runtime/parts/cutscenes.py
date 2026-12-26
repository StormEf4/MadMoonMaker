"""
The runtime's cutscenes (maker/README.md, "Cutscenes"): En_Maker_Cutscene, a maker's film made on the editor's
timeline, its clips (a camera's shots, words, Link and the people walking, turning and acting, fades, flashes, shakes,
songs and sounds, any of the game's animations on Link and the people, poses laid over them, stop motion's puppets) its record (MOD_MAKER_TABLE_CUTSCENES) and its clips' (MOD_MAKER_TABLE_CLIPS), played on the boss kit's
director after the side gate. Started by the kit's new-actor (--kind event: a cutscene of the mod's that isn't a boss's)
and its code the runtime's own (maker/runtime/src/overlays/actors/ovl_En_Maker_Cutscene/). The people it moves read
their cast rows in the code segment (mod_maker.h's ModMakerCast): the person's own update takes them (z_en_maker_person.c).
An event plays one by spawning it (its record's `cutscene`); makerkit puts one that plays as Link comes into a room, or
in through a door, in the room's list.
"""


def commands(kit):
    kit.kit("new-actor", "En_Maker_Cutscene", "--kind", "prop", "--manual-by-kit", "part", "--about",
            "the Zelda maker's cutscene: a maker's film (camera shots, words, Link and the people moving, fades, "
            "music and sounds) read from its record in the maker's pool, on the boss kit's director")


def edits(kit):
    pass


# The game's sounds a clip may play, by name (the editor's menu: makerkit/parts/cutscenes.py's SOUNDS, their numbers
# the build's own)
SOUNDS = [
    "NA_SE_SY_CORRECT_CHIME", "NA_SE_SY_ERROR", "NA_SE_SY_GET_RUPY", "NA_SE_SY_GET_ITEM", "NA_SE_SY_TRE_BOX_APPEAR",
    "NA_SE_SY_HP_RECOVER", "NA_SE_SY_MESSAGE_PASS", "NA_SE_SY_DEMO_CUT", "NA_SE_SY_ATTENTION_ON",
    "NA_SE_EV_DOOR_OPEN", "NA_SE_EV_STONEDOOR_STOP", "NA_SE_EV_EXPLOSION", "NA_SE_EV_BOMB_BOUND",
    "NA_SE_EV_FLAME_IGNITION", "NA_SE_EV_BLOCK_BOUND", "NA_SE_EV_CHICKEN_CRY_M", "NA_SE_EV_DOG_CRY_EVENING",
    "NA_SE_EV_BIGBELL", "NA_SE_EV_WIND_TRAP", "NA_SE_EV_EARTHQUAKE", "NA_SE_EN_DODO_J_CRY",
    "NA_SE_EN_DEKU_ATTACK", "NA_SE_IT_SWORD_SWING", "NA_SE_IT_SHIELD_BOUND", "NA_SE_VO_LI_SURPRISE",
]

# The manifest's rows (maker/runtime/manifest.py): its actor's id, its records' sizes, its constants, where the play
# test reads its state, the cast rows and the sounds' numbers
MANIFEST_INCLUDES = ["overlays/actors/ovl_En_Maker_Cutscene/z_en_maker_cutscene.h",
                     "overlays/actors/ovl_En_Maker_Person/z_en_maker_person.h"]
MANIFEST = [(e, e) for e in (
    "ACTOR_EN_MAKER_CUTSCENE", "sizeof(ModMakerCutsceneRec)", "sizeof(ModMakerClipRec)", "sizeof(EnMakerCutscene)",
    "MOD_MAKER_TABLE_CUTSCENES", "MOD_MAKER_TABLE_CLIPS", "MOD_MAKER_CAST", "sizeof(ModMakerCast)",
    "offsetof(ModMakerCast, person)", "offsetof(ModMakerCast, pos)", "offsetof(ModMakerCast, talking)",
    "offsetof(EnMakerCutscene, rec)", "offsetof(EnMakerCutscene, times)", "offsetof(EnMakerCutscene, frame)",
    "offsetof(EnMakerCutscene, state)", "offsetof(EnMakerCutscene, skipped)", "offsetof(EnMakerCutscene, cover)",
    "offsetof(EnMakerCutscene, cs)", "offsetof(EnMakerCutscene, flash)",
    "offsetof(ModMakerEventRec, cutscene)", "MOD_MAKER_TABLE_POSE_KEYS", "sizeof(ModMakerPoseKeyRec)",
    "sizeof(ModPose)", "MODPOSE_JOINTS", "offsetof(ModMakerCast, walking)", "offsetof(ModMakerCast, anim)",
    "offsetof(ModMakerCast, pose)", "offsetof(EnMakerCutscene, poses)", "offsetof(EnMakerPerson, castShows)",
    "offsetof(EnMakerPerson, skel)", "EN_MAKER_PERSON_CAST_OWN", "EN_MAKER_PERSON_CAST_WALK",
    "EN_MAKER_PERSON_CAST_ACT", "EN_MAKER_PERSON_CAST_DOLL", "MOD_MAKER_CAST_DOLL", "MODPOSE_STRAIGHT",
    "offsetof(ModMakerPoseKeyRec, pose)", "offsetof(ModMakerPoseKeyRec, pos)", "offsetof(ModMakerPoseKeyRec, yaw)",
    "offsetof(ModMakerPoseKeyRec, flip)",
    "offsetof(ModPose, lift)", "offsetof(ModPose, straight)", "offsetof(Player, bodyPartsPos)",
    "PLAYER_BODYPART_LEFT_SHOULDER", "PLAYER_BODYPART_LEFT_FOREARM", "PLAYER_BODYPART_LEFT_HAND",
    "PLAYER_BODYPART_RIGHT_SHOULDER", "PLAYER_BODYPART_RIGHT_FOREARM", "PLAYER_BODYPART_RIGHT_HAND",
    "PLAYER_BODYPART_LEFT_THIGH", "PLAYER_BODYPART_LEFT_SHIN", "PLAYER_BODYPART_LEFT_FOOT",
)] + [(f"EN_MAKER_CUTSCENE_{k}", f"EN_MAKER_CUTSCENE_{k}") for k in (
    "PLAYS_EVENT", "PLAYS_ENTER", "PLAYS_DOOR", "ONCE", "SKIP",
    "CAMERA", "WORDS", "ACTOR", "SCREEN", "SOUND", "LINK", "NOBODY",
    "SHOT_STILL", "SHOT_MOVE", "SHOT_ORBIT", "SHOT_FOLLOW", "SHOT_FACE", "SHOT_TWO",
    "EASE_LINEAR", "EASE_SMOOTH", "EASE_OUT", "EASE_IN", "GLIDE", "WAIT",
    "DO_WALK", "DO_TURN", "DO_FACE", "DO_PLACE", "DO_ACT", "DO_POSE", "DO_PUPPET", "RUN", "SPOT", "LOOP", "HOLD", "MOVES",
    "LINK_ANIMS", "PERSON_ANIMS", "EASE_STEP", "KEYS",
    "FADE_OUT", "FADE_IN", "FLASH", "SHAKE", "QUAKE", "MUSIC", "SILENCE", "SFX",
    "STATE_WAIT", "STATE_PLAY", "STATE_DONE", "CLIPS", "FRAMES_MAX", "PEOPLE")] + \
    [(k, k) for k in SOUNDS]



def manifest_sections(decomp, elf):
    """The manifest's "animations": the animation library (cutscene_anims.py, beside this file)"""
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("maker_cutscene_anims", Path(__file__).with_name("cutscene_anims.py"))
    anims = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(anims)
    return {"animations": anims.section(decomp, elf)}


# The play test's cutscenes route (tools/playtest/route_parts/maker_cutscenes.py: maker/projects/cutscenes.json's)
ROUTE_PARTS = ["maker_cutscenes.py"]
