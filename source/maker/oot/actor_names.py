"""
What Majora's Mask calls the things Ocarina of Time's creatures' code names (make_actors.py): its functions, a few of its
data and assets, and the numbers whose names differ. Names of the public decomps' only, each pair found by comparing the
two games' sources: a function here does the same with the same arguments. What isn't in here, nor in both games under
one name, is the host's (maker/runtime/src/mod_maker_ocarina_calls.def), or its actor is left out of the list.
"""

# The creatures and bosses, and what they bring with them, in the order they're made ready for the maker
ACTORS = """
Bg_Breakwall Bg_Ganon_Otyuka Bg_Sst_Floor Bg_Vb_Sima Boss_Dodongo Boss_Fd Boss_Fd2 Boss_Ganon Boss_Ganon2 Boss_Ganondrof Boss_Goma
Boss_Mo Boss_Sst Boss_Tw Boss_Va En_Am En_Anubice En_Anubice_Fire En_Anubice_Tag En_Ba En_Bb En_Bdfire En_Bigokuta En_Bili En_Brob
En_Bw En_Bx En_Crow En_Dekubaba En_Dekunuts En_Dh En_Dha En_Dodojr En_Dodongo En_Eiyer En_Encount1 En_Encount2 En_Fd
En_Fd_Fire En_fHG En_Fhg_Fire En_Fire_Rock En_Firefly En_Floormas En_Fw En_Fz En_Ganon_Mant En_Ganon_Organ En_GeldB
En_Goma En_Hintnuts En_Honotrap En_Ik En_Karebaba En_Mb En_Nutsball En_Ny En_Okuta En_Part En_Peehat En_Po_Sisters
En_Poh En_Rd En_Reeba En_Rr En_Sb En_Shopnuts En_Skb En_Skj En_Skjneedle En_St En_Sw En_Test En_Tite En_Tp En_Vali
En_Vb_Ball En_Vm En_Wallmas En_Weiyer En_Wf En_Zf
""".split()

# Ocarina's function: Majora's Mask's
FUNCTIONS = {
    "Actor_IsLockedOn": "Actor_IsTargeted",
    "Actor_MoveXYZ": "Actor_MoveWithoutGravity",
    "Actor_MoveXZGravity": "Actor_MoveWithGravity",
    "Actor_OtherIsLockedOn": "Actor_OtherIsTargeted",
    "Actor_SetPlayerKnockbackLarge": "func_800B8D50",
    "Actor_SetPlayerKnockbackLargeNoDamage": "func_800B8D98",
    "Actor_UpdateVelocityXYZ": "Actor_UpdateVelocityWithoutGravity",
    "Actor_UpdateVelocityXZGravity": "Actor_UpdateVelocityWithGravity",
    "Animation_ChangeByInfo": "Actor_ChangeAnimationByInfo",
    "Audio_IsSfxPlaying": "AudioSfx_IsPlaying",
    "Audio_PlaySfxGeneral": "AudioSfx_PlaySfx",
    "Audio_PlaySfxIncreasinglyTransposed": "Audio_PlaySfx_IncreasinglyTransposed",
    "Audio_PlaySfxRandom": "Audio_PlaySfx_Randomized",
    "Audio_StopSfxById": "AudioSfx_StopById",
    "Audio_StopSfxByPos": "AudioSfx_StopByPos",
    "Audio_StopSfxByPosAndId": "AudioSfx_StopByPosAndId",
    "BgCheck_EntityRaycastDown1": "BgCheck_EntityRaycastFloor1",
    "BgCheck_EntityRaycastDown4": "BgCheck_EntityRaycastFloor5",
    "cosf": "__cosf",
    "Effect_Delete": "Effect_Destroy",
    "EffectSsDeadDs_SpawnStationary": "func_800B31BC",
    "EffectSsHitMark_SpawnFixedScale": "EffectSsHitmark_SpawnFixedScale",
    "EffectSsKiraKira_SpawnSmall": "EffectSsKirakira_SpawnSmall",
    "func_80026230": "func_800AE2A0",
    "func_80026608": "func_800AE5A0",
    "func_80026860": "func_800AE778",
    "func_80026A6C": "func_800AE8EC",
    "func_8002829C": "func_800B0DE0",
    "func_8002836C": "func_800B0EB0",
    "func_8002843C": "func_800B0F80",
    "func_800286CC": "func_800B1210",
    "func_8002DDE4": "func_800B715C",
    "func_8002EABC": "Hilite_DrawOpa",
    "func_8002EB44": "Hilite_DrawXlu",
    "func_8002EBCC": "func_800B8050",
    "func_8002ED80": "func_800B8118",
    "func_80033480": "func_800BBFB0",
    "func_80033C30": "func_800BC620",
    "func_8003424C": "CollisionCheck_SpawnShieldParticlesMetal",
    "func_8003435C": "func_800BCC68",
    "func_800354B4": "func_800BE184",
    "func_80035844": "func_800BE33C",
    "func_800359B8": "func_800BE3D0",
    "func_80038A28": "func_800C0094",
    "func_800435D8": "DynaPolyActor_ValidateMove",
    "func_800F5ACC": "Audio_PlayBgm_StorePrevBgm",
    "func_800F5B58": "Audio_RestorePrevBgm",
    "Gfx_SetupDL_25Opa": "Gfx_SetupDL25_Opa",
    "Gfx_SetupDL_25Xlu": "Gfx_SetupDL25_Xlu",
    "Gfx_SetupDL_25Xlu2": "Gfx_SetupDL25_Xlu2",
    "Gfx_SetupDL_44Xlu": "Gfx_SetupDL44_Xlu",
    "Gfx_SetupDL_60NoCDXlu": "Gfx_SetupDL60_XluNoCD",
    "Interface_ChangeHudVisibilityMode": "Interface_SetHudVisibility",
    "Letterbox_SetSizeTarget": "ShrinkWindow_Letterbox_SetSizeTarget",
    "Matrix_MtxFToYXZRotS": "Matrix_MtxFToYXZRot",
    "Matrix_MtxFToZYXRotS": "Matrix_MtxFToZYXRot",
    "Matrix_RotateAxis": "Matrix_RotateAxisF",
    "Matrix_RotateX": "Matrix_RotateXF",
    "Matrix_RotateY": "Matrix_RotateYF",
    "Matrix_RotateZ": "Matrix_RotateZF",
    "Play_ReturnToMainCam": "func_80169AFC",
    "Play_TriggerRespawn": "func_80169FDC",
    "Sfx_PlaySfxAtPos": "Audio_PlaySfx_AtPos",
    "Sfx_PlaySfxCentered": "Audio_PlaySfx",
    "Sfx_PlaySfxCentered2": "Audio_PlaySfx_2",
    "SfxSource_PlaySfxAtFixedWorldPos": "SoundSource_PlaySfxAtFixedWorldPos",
    "sinf": "__sinf",
    "Skin_DrawPT": "func_80138228",
    "Actor_SetPlayerKnockback": "func_800B8D10",
    "Actor_SetPlayerKnockbackSmall": "func_800B8DD4",
    "EffectSsKiraKira_SpawnDispersed": "EffectSsKirakira_SpawnDispersed",
    "Gfx_SetupDL_20NoCD": "Gfx_SetupDL20_NoCD",
}

# Functions of one name in both, whose arguments the two sources say otherwise and that take the same all the same: an
# enum for a number, a pointer to a state's start for the state's, one argument fewer (nothing reads the ones left over)
SAME = """
Actor_HasParent Actor_OfferGetItem Actor_OfferGetItemNearby Actor_SetColorFilter Actor_SetDropFlag Actor_SetDropFlagJntSph
Actor_TextboxIsClosing Actor_TalkOfferAccepted Actor_UpdateBgCheckInfo CollisionHeader_GetVirtual Effect_Add
FrameAdvance_IsEnabled Item_DropCollectible Matrix_Finalize Matrix_Mult Matrix_RotateZYX Matrix_Scale Matrix_ToMtx
Matrix_Translate Message_ShouldAdvance Play_ChangeCameraStatus Play_InCsMode Player_InCsMode SkelAnime_Draw
SkelAnime_DrawFlex SkelAnime_DrawFlexOpa SkelAnime_DrawOpa SkelAnime_Init SkelAnime_InitFlex Skin_Free Skin_Init
SurfaceType_GetFloorProperty SurfaceType_GetFloorType
""".split()

# Assets of the shared files (gameplay_keep, gameplay_dangeon_keep), byte for byte the same in Majora's Mask's under
# another name
ASSETS = {
    "gDust1Tex": "gEffDust1Tex", "gDust2Tex": "gEffDust2Tex", "gDust3Tex": "gEffDust3Tex", "gDust4Tex": "gEffDust4Tex",
    "gDust5Tex": "gEffDust5Tex", "gDust6Tex": "gEffDust6Tex", "gDust7Tex": "gEffDust7Tex", "gDust8Tex": "gEffDust8Tex",
    "gEffUnknown10Tex": "gameplay_keep_Tex_028BB8", "gEffUnknown12Tex": "gEffIceFragmentTex",
    "gEffFireCircleDL": "gameplay_keep_DL_02E510", "gEffFire1Tex": "gEffFireMaskTex", "gEffFire2Tex": "gEffFireTex",
    "gUnknownCircle3Tex": "gameplay_keep_Tex_02CAB0", "gUnknownCircle6Tex": "gameplay_keep_Tex_054F20",
    # The nearest it has: another silver eye's surface, stones for a broken egg's shell
    "gEyeSwitch2DL": "gEyeSwitchSilverDL", "gBrownFragmentDL": "gBoulderFragmentsDL",
    # Numbers and switches of the game's own
    "gGsFlagsMasks": "gGsFlagsMask", "gGsFlagsShifts": "gGsFlagsShift", "gCustomLensFlareOn": "gCustomLensFlare1On",
    "gCustomLensFlarePos": "gCustomLensFlare1Pos", "gLensFlareColorIntensity": "D_801F4E48",
    "gLensFlareGlareStrength": "D_801F4E4C", "gLensFlareScale": "D_801F4E44",  # (its own a half: the host's to mend)
    # King Dodongo cools the lava of his own room, a picture of it, which a room of the maker's hasn't: his title in
    # Japanese, which nothing shows, takes it
    "gDodongosCavernBossLavaFloorTex": 0x06017410,
    # and Ganondorf breaks the windows of his: his own title in Japanese
    "ganon_boss_sceneTex_006C18": 0x0600CF00, "ganon_boss_sceneTex_007418": 0x0600D700,
}

# What only a talk, a game with an ocarina or a story of Ocarina's asks for, none of them in a maker's room: a function
# of the host's that does nothing
NOTHING = """
AudioOcarina_SetPlaybackSong Cutscene_SetScript MaskReaction_GetTextId Message_StartOcarina
Message_StartOcarinaSunsSongDisabled Message_UpdateOcarinaMemoryGame Player_UnsetMask func_800F5BF0 func_800F5C2C
gDcOpeningCs gSpiritBossNabooruKnuckleDefeatCs
""".split()

# Actors of Ocarina's scenery and story that they look for or bring in, and which one they get: the last of the
# project's rows, which stays empty (nobody's found, and nothing comes), or the host, brought in with params of its own
# (it does nothing but be there: their code plays a sound at the bars it shuts)
NOBODY, SOMEBODY = "ACTOR_MAKER_OCARINA_39", "ACTOR_EN_MAKER_OCARINA"
OTHERS = {
    "ACTOR_BG_HIDAN_CURTAIN": NOBODY, "ACTOR_BG_JYA_IRONOBJ": NOBODY,
    "ACTOR_DEMO_GJ": NOBODY, "ACTOR_EN_DNS": NOBODY, "ACTOR_DOOR_SHUTTER": SOMEBODY, "ACTOR_EN_ZL3": SOMEBODY,
    "ACTOR_EN_RU1": "ACTOR_DOOR_WARP1",  # (Barinade's: Princess Ruto stands in its warp)
}

# An actor's number that's compiled as Ocarina's in one creature's code, which has it in one register with something else
# of the same number: {the creature: {its name: (that number, the place of the instruction that has it alone, which gets
# Majora's Mask's)}}. Ganon's is Navi's, whom it looks for to watch a moment of his coming from where she is: Tatl does
KEPT = {"Boss_Ganon2": {"ACTOR_EN_ELF": (0x18, 0x2534)}}

# What one creature's code gets in a room of a maker's, where that game's own has something else there (a word of the
# same kind, so that the code is as long): {the creature: {a name of its source, or a piece of a line: what's there
# instead}}. Gohma begins with Link anywhere in her room, not at its door. The last blow to Ganon is any weapon's, not
# the Master Sword's alone (Link's own room is always none, -1). A Stalchild is out by night only: by the mark that
# Link's a child there, which is never 0. Skull Kid fights once Link has gone some way with that game's grown-up trades:
# by any place of the host's bag, where nothing is (ITEM_NONE, past them all). A Moblin with a club that Link comes to
# from behind is put at the other end of its hall, 600 away: here it only turns round
INSTEAD = {"Boss_Goma": {"player->actor.world.pos.x - 150.0f) < 60.0f": "player->actor.world.pos.x - 150.0f) < 8192.0f",
                         "player->actor.world.pos.z - 350.0f) < 60.0f": "player->actor.world.pos.z - 350.0f) < 8192.0f"},
           "Boss_Ganon2": {"player->heldItemAction == PLAYER_IA_SWORD_MASTER": "player->actor.room == -1"},
           "En_Skb": {"IS_DAY": "(gSaveContext.ocarinaLinkAge == 0)"},
           "En_Skj": {"ITEM_TRADE_ADULT": "ITEM_OCARINA_OF_TIME", "ITEM_POACHERS_SAW": "0x32"},
           "En_Mb": {"thisx->world.pos.z + 600.0f": "thisx->world.pos.z + 0.0078125f"}}

# A function one creature calls that isn't what the others get by that name: {the creature: {Ocarina's: the host's}}
FOR_ONE = {"En_Reeba": {"SurfaceType_GetFloorType": "Sand"}}

# What they say, by the message's number in their source: a message of the maker's own words, by its name (makerkit's
# oot_actors.TEXTS), or Majora's Mask's of the same (its number)
TEXTS = {
    "Boss_Ganon": {0x70C8: "GANONDORF_1", 0x70C9: "GANONDORF_2", 0x70CA: "GANONDORF_3", 0x70CB: "GANONDORF_4",
                   0x70CC: "GANONDORF_5", 0x70CD: "GANONDORF_DARK",
                   **{0x70CE + k: f"GANONDORF_END_{k + 1}" for k in range(5)}},
    "Boss_Ganon2": {0x70D3: "GANON_NOISE", 0x70D4: "GANON_TATL", 0x70D6: "GANON_SWORD", 0x70D7: "GANON_NOW",
                    0x70D8: "GANON_LIGHT", 0x70D9: "GANON_END"},
    "Boss_Ganondrof": {0x108E: "PHANTOM_END"},
    "Boss_Mo": {0x403F: "MORPHA_WATER"},
    "Boss_Tw": {0x6048: "TWINROVA_COMES", 0x6049: "TWINROVA_FIRE", 0x604A: "TWINROVA_ICE", 0x6059: "TWINROVA_TOGETHER",
                0x605A: "TWINROVA_ONE", **{0x604B + k: f"TWINROVA_END_{k + 1}" for k in range(14)}},
    "En_GeldB": {0x6003: "GERUDO_CAUGHT"},
    "En_Poh": {0x5005: "POE_BEATEN", 0x5006: "POE_NO_BOTTLE", 0x5007: "POE_LET_GO", 0x5008: "POE_CAUGHT",
               **dict.fromkeys((0x5000, 0x500F, 0x5010, 0x5012, 0x5013, 0x5014), "COMPOSER_BEATEN")},
    "En_Rr": dict.fromkeys((0x305F, 0x3060, 0x3061), 0x00F6),
}

# Numbers whose name Majora's Mask hasn't, or has for something else, by hand: Ocarina's name: Majora's Mask's, or a
# number that's nothing's in it. Link's ways in a cutscene (PLAYER_CSACTION_*) are by their animation
NOWHERE = 0x7F00
NUMBERS = {
    "ENTR_GERUDO_VALLEY_1": NOWHERE + 0x20, "ENTR_GERUDOS_FORTRESS_17": NOWHERE + 0x21,  # (the host's Draw)
    "ENTR_GERUDOS_FORTRESS_18": NOWHERE + 0x22,
    # Ganondorf's way out, beaten, and Ganon's: where this game's last boss sends Link (Boss_Maker_Game brings him back)
    "ENTR_GANONS_TOWER_COLLAPSE_EXTERIOR_0": 0x5400, "ENTR_CHAMBER_OF_THE_SAGES_0": 0x5400,
    "ITEM_BOTTLE_POE": "ITEM_POE",
    "OBJECT_GAMEPLAY_KEEP": "GAMEPLAY_KEEP", "OBJECT_GAMEPLAY_FIELD_KEEP": "GAMEPLAY_FIELD_KEEP",
    "OBJECT_GAMEPLAY_DANGEON_KEEP": "GAMEPLAY_DANGEON_KEEP",
    "GI_DEKU_NUTS_1": "GI_DEKU_NUTS_1", "GI_DEKU_STICKS_1": "GI_DEKU_STICKS_1", "GI_HEART_PIECE": "GI_HEART_PIECE",
    "ITEM00_ARROWS_SINGLE": "ITEM00_ARROWS_10", "ITEM00_ARROWS_SMALL": "ITEM00_ARROWS_10",
    "ITEM00_FLEXIBLE": "ITEM00_FLEXIBLE", "ITEM00_MAGIC_SMALL": "ITEM00_MAGIC_JAR_SMALL",
    "ITEM00_NUTS": "ITEM00_DEKU_NUTS_1", "ITEM00_RECOVERY_HEART": "ITEM00_RECOVERY_HEART",
    "ITEM00_RUPEE_BLUE": "ITEM00_RUPEE_BLUE", "ITEM00_RUPEE_ORANGE": "ITEM00_RUPEE_HUGE",
    "ITEM00_RUPEE_PURPLE": "ITEM00_RUPEE_PURPLE", "ITEM00_RUPEE_RED": "ITEM00_RUPEE_RED",
    "ITEM00_SHIELD_DEKU": "ITEM00_SHIELD_HERO", "ITEM00_SHIELD_HYLIAN": "ITEM00_SHIELD_HERO",
    "ITEM00_SMALL_KEY": "ITEM00_SMALL_KEY", "ITEM00_TUNIC_GORON": "ITEM00_RUPEE_RED",
    "ITEM00_TUNIC_ZORA": "ITEM00_RUPEE_RED",
    "PLAYER_CSACTION_7": "PLAYER_CSACTION_END", "PLAYER_CSACTION_8": "PLAYER_CSACTION_WAIT",
    **{f"PLAYER_CSACTION_{theirs}": f"PLAYER_CSACTION_{ours}" for theirs, ours in {
        2: 115, 5: 4, 9: 8, 10: 9, 12: 123, 20: 13, 23: 15, 24: 96, 37: 18, 57: 21, 74: 127, 75: 23, 76: 128, 81: 129,
        82: 130, 83: 131, 84: 132, 85: 133, 86: 134, 87: 135, 88: 136, 96: 133, 97: 74, 98: 75, 99: 27, 100: 28,
        101: 29, 102: 30,
        19: 4, 80: 4,  # (none of its own: startled, for a start and a gasp)
        # (96, his sword taken out of the ground: this game's gives him a Razor Sword with it. On his guard, as at 85.
        # 97 and 98, his last blow to Ganon: this game's stop it, so the host plays them (its sLastBlow))
        30: 20, 77: 20, 78: 20, 79: 20}.items()},  # (nor these: he stands, as he draws his sword, looks up or turns)
    "PLAYER_MASK_SKULL": 0x7F,
    **{name: NOWHERE + k for k, name in enumerate((  # (each its own, as they are where they're asked one by one)
        "SCENE_DEATH_MOUNTAIN_TRAIL", "SCENE_GANONS_TOWER_COLLAPSE_EXTERIOR", "SCENE_GANONS_TOWER_COLLAPSE_INTERIOR",
        "SCENE_GANON_BOSS", "SCENE_HAUNTED_WASTELAND", "SCENE_HYRULE_FIELD", "SCENE_INSIDE_GANONS_CASTLE_COLLAPSE"))},
}
# What Tatl says of a creature (its NAVI_ENEMY_*): what Majora's Mask's TATL_HINT_ID_* of the same name does, or of this
# one; where it has neither, NO_HINT and Ocarina's own, which the host makes nothing (a creature's code can have the
# game's own number for nothing in one register with others of its own)
NO_HINT = 0x80
HINTS = {
    "BIGOCTO": "BIG_OCTO", "BIG_SKULLTULA": "SKULLTULA", "DEKU_SCRUB": "MAD_SCRUB",
    "IRON_KNUCKLE_NABOORU": "IRON_KNUCKLE", "POE_SISTER_JOELLE": "POE_SISTER_JO", "SHELL_BLADE": "SHELLBLADE",
    "WITHERED_DEKU_BABA": "WILTED_DEKU_BABA",
}
# Its sounds that Majora's Mask hasn't (or plays without end where Ocarina's stops by itself): the nearest it has, one
# that stops where Ocarina's does (both without their NA_SE_)
SOUNDS = dict(pair.split("=") for pair in """
EN_AMOS_DAMAGE=EN_EYEGOLE_DAMAGE EN_AMOS_DEAD=EN_EYEGOLE_DEAD EN_ANUBIS_DEAD=EN_PO_DEAD
EN_ANUBIS_FIRE=EV_FLAME_OF_FIRE EN_ANUBIS_FIREBOMB=EV_FLAME_IGNITION EN_BALINADE_BL_DEAD=EN_BARI_DEAD
EN_BALINADE_BL_SPARK=EN_BIRI_SPARK EN_BALINADE_BREAK=EN_CUTBODY EN_BALINADE_BREAK2=EN_B_PAMET_BREAK
EN_BALINADE_DAMAGE=EN_BARI_DAMAGE EN_BALINADE_DEAD=EN_DAIOCTA_DEAD2 EN_BALINADE_FAINT=EN_MIBOSS_FAINT_OLD
EN_BALINADE_HAND_DAMAGE=EN_DEKU_DAMAGE EN_BALINADE_HAND_DEAD=EN_DEKU_DEAD EN_BALINADE_HAND_DOWN=EN_SLIME_SURFACE
EN_BALINADE_HAND_UP=EN_FALL_UP EN_BALINADE_HIT_RINK=EN_COMMON_E_BALL_HIT EN_BALINADE_LEVEL=EN_BARI_ROLL
EN_BALINADE_STICK=EN_SLIME_JUMP1 EN_BALINADE_THUNDER=EN_COMMON_THUNDER_THR EN_BIRI_BUBLE=EN_BIRI_FLY
EN_BROB_WAVE=EN_COMMON_ELEC_ARK EN_DAIOCTA_LAND_WATER=EV_BOMB_DROP_WATER EN_DAIOCTA_MAHI=EN_DAIOCTA_REVERSE
EN_DAIOCTA_SPLASH=EV_DIVE_INTO_WATER_L EN_DAIOCTA_VOICE=EN_DAIOCTA_DAMAGE EN_DEADHAND_BITE=EN_REDEAD_ATTACK
EN_DEADHAND_DAMAGE=EN_REDEAD_DAMAGE EN_DEADHAND_DEAD=EN_REDEAD_DEAD EN_DEADHAND_GRIP=EN_FALL_CATCH
EN_DEADHAND_HAND_AT=EN_FALL_CATCH EN_DEADHAND_HAND_DEAD=EN_FLOORMASTER_SM_DEAD EN_DEADHAND_HIDE=EN_KUSAMUSHI_HIDE
EN_DEADHAND_LAUGH=EN_REDEAD_CRY EN_DEADHAND_WALK=EN_LIKE_WALK EN_DEKU_JR_ATTACK=EN_MIZUBABA1_ATTACK
EN_DEKU_JR_MOUTH=EN_MIZUBABA1_MOUTH EN_DODO_K_BREATH=EN_DODO_J_BREATH EN_DODO_K_COLI=EV_BIGBALL_BOUND
EN_DODO_K_COLI2=EV_BIGWALL_BOUND EN_DODO_K_CRY=EN_DODO_J_CRY EN_DODO_K_DAMAGE=EN_DODO_J_DAMAGE
EN_DODO_K_DEAD=EN_DODO_J_DEAD EN_DODO_K_DOWN=EN_DODO_M_DOWN EN_DODO_K_DRINK=EN_DODO_M_EAT EN_DODO_K_END=EN_DODO_M_DEAD
EN_DODO_K_FIRE=EN_DODO_J_FIRE EN_DODO_K_LAST=EN_DODO_J_DEAD EN_DODO_K_LAVA=EV_BOUND_ON_MAGMA
EN_DODO_K_OTAKEBI=EN_DODO_J_CRY EN_DODO_K_ROLL=EN_B_PAMET_ROLL EN_DODO_K_WALK=EN_EYEGOLE_WALK
EN_DODO_M_GND=EN_DODO_M_MOVE EN_DUMMY482=EN_DEKU_DAMAGE EN_EIER_ATTACK=EN_KAICHO_ATTACK EN_EIER_CRY=EN_KAICHO_CRY
EN_EIER_DAMAGE=EN_KAICHO_DAMAGE EN_EIER_DEAD=EN_KAICHO_DEAD EN_EIER_FLUTTER=EN_KAICHO_FLUTTER
EN_EIER_FLY=EN_KAICHO_FLUTTER EN_FALL_DEAD=EN_FLOORMASTER_SM_DEAD EN_FANTOM_ATTACK=EN_PO_LAUGH
EN_FANTOM_DAMAGE2=EN_FANTOM_DAMAGE EN_FANTOM_DEAD=EN_FOLLOWERS_DEAD EN_FANTOM_EYE=EN_EYEGOLE_EYE
EN_FANTOM_FIRE=EN_COMMON_E_BALL EN_FANTOM_FLOAT=EN_PO_FLY EN_FANTOM_HIT_THUNDER=EN_COMMON_E_BALL_HIT
EN_FANTOM_LAST=EN_FOLLOWERS_DEAD EN_FANTOM_LAUGH=EN_PO_LAUGH2 EN_FANTOM_MASIC1=EN_COMMON_E_BALL_THR
EN_FANTOM_MASIC2=EN_COMMON_E_BALL_THR EN_FANTOM_SPARK=EN_COMMON_ELEC_ARK EN_FANTOM_STICK=EN_MIBOSS_SWORD_OLD
EN_FANTOM_ST_LAUGH=EN_PO_LAUGH2 EN_FANTOM_THUNDER=EN_COMMON_THUNDER_THR EN_FANTOM_THUNDER_GND=EN_COMMON_THUNDER_THR
EN_FANTOM_TRANSFORM=EN_PO_DISAPPEAR EN_FLAME_DAMAGE=EN_WIZ_DAMAGE EN_FLAME_FIRE_ATTACK=EV_FIRE_PILLAR
EN_FLAME_KICK=EN_FROG_KICK EN_FLAME_LAUGH=EN_WIZ_LAUGH2 EN_FLAME_MAN_DAMAGE=EN_WIZ_DAMAGE
EN_FLAME_MAN_RUN=EN_FLOORMASTER_SM_WALK EN_FLAME_MAN_SLIDE=EN_BARI_ROLL EN_FLAME_MAN_SURP=EN_WIZ_LAUGH2
EN_FLAME_ROLL=EN_BAKUO_ROLL EN_FLAME_RUN=EN_WIZ_RUN EN_FLOORMASTER_SPLIT=EN_FLOORMASTER_EXPAND
EN_GANON_AT_RETURN=EN_COMMON_E_BALL_THR EN_GANON_BIGMASIC=EN_COMMON_E_BALL_THR EN_GANON_BODY_SPARK=EN_COMMON_ELEC_ARK
EN_GANON_BREATH=EN_BOSU_SHOCK EN_GANON_CASBREAK=EV_ROCK_BROKEN EN_GANON_CHARGE_MASIC=EN_COMMON_E_BALL
EN_GANON_CUTBODY=EN_TWINROBA_CUTBODY EN_GANON_DAMAGE1=EN_BOSU_DAMAGE EN_GANON_DAMAGE2=EN_BOSU_DAMAGE
EN_GANON_DARKWAVE=EN_EVIL_POWER EN_GANON_DARKWAVE_M=EN_EVIL_POWER EN_GANON_DD_THUNDER=EN_COMMON_THUNDER_THR
EN_GANON_DEAD=EN_BOSU_DEAD_VOICE EN_GANON_DOWN=EN_BOSU_SHIT EN_GANON_FIRE=EN_COMMON_E_BALL EN_GANON_FLOAT=EN_PO_FLY
EN_GANON_HIT_GND=EV_ROCK_BROKEN EN_GANON_HIT_GND_IMP=EV_BIGWALL_BOUND EN_GANON_HIT_THUNDER=EN_COMMON_E_BALL_HIT
EN_GANON_LAUGH=EN_BOSU_LAUGH_DEMO EN_GANON_SPARK=EN_COMMON_ELEC_ARK EN_GANON_THROW=EN_BOSU_ATTACK
EN_GANON_THROW_BIG=EN_BOSU_ATTACK EN_GANON_THROW_MASIC=EN_COMMON_E_BALL_THR EN_GANON_TOKETU=EN_BOSU_SHOCK
EN_GANON_WAVE_GND=EN_COMMON_THUNDER_THR EN_GERUDOFT_ATTACK=EN_PIRATE_ATTACK EN_GERUDOFT_BREATH=EN_PIRATE_BREATH
EN_GERUDOFT_DAMAGE=EN_PIRATE_DAMAGE EN_GERUDOFT_DEAD=EN_PIRATE_DEAD EN_GOMA_BJR_CRY=EN_BOMCHU_VOICE
EN_GOMA_BJR_DAM1=EN_TEKU_DAMAGE EN_GOMA_BJR_DAM2=EN_TEKU_DAMAGE EN_GOMA_BJR_DEAD=EN_TEKU_DEAD
EN_GOMA_BJR_EGG1=EN_AWA_BOUND EN_GOMA_BJR_EGG2=EN_AWA_BREAK EN_GOMA_BJR_FREEZE=EN_COMMON_FREEZE
EN_GOMA_BJR_LAND=EN_FLOORMASTER_SM_LAND EN_GOMA_BJR_LAND2=EN_FLOORMASTER_SM_LAND EN_GOMA_BJR_WALK=EN_BOMCHU_WALK
EN_GOMA_CLIM=EN_STALTU_ROLL EN_GOMA_CRY1=EN_ICEB_CRY_OLD EN_GOMA_CRY2=EN_DODO_J_CRY EN_GOMA_DAM1=EN_MIBOSS_DAMAGE_OLD
EN_GOMA_DAM2=EN_MIBOSS_DAMAGE_OLD EN_GOMA_DEAD=EN_MIBOSS_DEAD_OLD EN_GOMA_DEMO_EYE=EN_EYEGOLE_DEMO_EYE
EN_GOMA_EGG1=EN_AWA_BOUND EN_GOMA_EGG2=EN_AWA_BREAK EN_GOMA_FAINT=EN_MIBOSS_FAINT_OLD EN_GOMA_HIGH=EN_INBOSS_ROAR_OLD
EN_GOMA_JR_CRY=EN_BOMCHU_VOICE EN_GOMA_JR_DAM1=EN_TEKU_DAMAGE EN_GOMA_JR_DAM2=EN_TEKU_DAMAGE
EN_GOMA_JR_DEAD=EN_TEKU_DEAD EN_GOMA_JR_FREEZE=EN_COMMON_FREEZE EN_GOMA_JR_LAND=EN_FLOORMASTER_SM_LAND
EN_GOMA_JR_LAND2=EN_FLOORMASTER_SM_LAND EN_GOMA_JR_WALK=EN_BOMCHU_WALK EN_GOMA_LAST=EN_MIBOSS_DEAD_OLD
EN_GOMA_UNARI=EN_MIBOSS_UNARI_OLD EN_GOMA_UNARI2=EN_MIBOSS_UNARI_OLD EN_GOMA_WALK=EN_EYEGOLE_WALK
EN_IRONNACK_ARMOR_DEMO=EN_IRONNACK_ARMOR_HIT EN_IRONNACK_DASH=EN_IRONNACK_WALK
EN_IRONNACK_FINGER_DEMO=EN_IRONNACK_ARMOR_HIT EN_IRONNACK_STAGGER_DEMO=EN_IRONNACK_WALK
EN_IRONNACK_WAKEUP=EN_IRONNACK_PULLOUT EN_IRONNACK_WAVE_DEMO=EN_IRONNACK_SWING_AXE EN_LIKE_DRINK=EN_SUISEN_DRINK
EN_LIKE_EAT=EN_SUISEN_EAT EN_LIKE_THROW=EN_SUISEN_THROW EN_MGANON_BREATH=EN_LAST3_DEAD_WIND1_OLD
EN_MGANON_DAMAGE=EN_EYEGOLE_DAMAGE EN_MGANON_DEAD1=EN_EYEGOLE_DEAD EN_MGANON_DEAD2=EN_EYEGOLE_DEAD
EN_MGANON_ROAR=EN_INBOSS_ROAR_OLD EN_MGANON_SWDIMP=EN_IRONNACK_HIT_GND EN_MGANON_UNARI=EN_MIBOSS_UNARI_OLD
EN_MGANON_WALK=EN_EYEGOLE_WALK EN_MOFER_APPEAR=EV_WATER_WALL EN_MOFER_ATTACK=EN_UTSUBO_BITE
EN_MOFER_BUBLE_DEMO=EV_WATER_BUBBLE EN_MOFER_CATCH=EN_FALL_CATCH EN_MOFER_CORE_DAMAGE=EN_SLIME_DAMAGE
EN_MOFER_CORE_JUMP=EN_MOFER_CORE_SMJUMP EN_MOFER_CORE_LAND=EN_SLIME_JUMP1 EN_MOFER_CORE_ROLL=EN_MOFER_CORE_MOVE_WT
EN_MOFER_CUT=EN_CUTBODY EN_MOFER_DEAD=EN_SLIME_DEAD EN_MOFER_LASTVOICE=EN_B_SLIME_BREAK EN_MOFER_MOVE_DEMO=EV_WAVE_S
EN_MOFER_WAVE=EV_WATER_WALL3 EN_MONBLIN_HAM_DOWN=EN_IRONNACK_HIT_GND EN_MONBLIN_HAM_LAND=EV_BIGWALL_BOUND
EN_MORIBLIN_ATTACK=EN_YASE_ATTACK EN_MORIBLIN_DASH=EN_DEBU_WALK EN_MORIBLIN_DEAD=EN_YASE_DEAD
EN_MORIBLIN_SLIDE=EN_HIPLOOP_FOOTSTEP EN_MORIBLIN_SPEAR_AT=EN_ANSATSUSYA_SWORD
EN_MORIBLIN_SPEAR_NORM=EN_ANSATSUSYA_SWORD EN_MORIBLIN_VOICE=EN_DEBU_PAUSE EN_MORIBLIN_WALK=EN_DEBU_WALK
EN_MUSI_LAND=EN_PIRATE_ONGND EN_NUTS_CUTBODY=EN_CUTBODY EN_NUTS_FAINT=EN_NUT_FAINT EN_NYU_DEAD=EN_ME_DEAD
EN_NYU_HIT_STOP=EN_ME_DAMAGE EN_NYU_MOVE=EN_ME_EXIST EN_OCTAROCK_BUBLE=EV_WATER_BUBBLE
EN_OCTAROCK_FLOAT=EN_OCTAROCK_JUMP EN_OCTAROCK_LAND=EN_DAIOCTA_LAND EN_OCTAROCK_SINK=EN_DAIOCTA_SINK
EN_PO_APPEAR=EN_PO_DISAPPEAR EN_PO_DEAD2=EN_PO_DEAD EN_RIVA_APPEAR=EN_RIVA_BIG_APPEAR EN_RIZA_DOWN=EN_GERUDOFT_DOWN
EN_RIZA_ONGND=EN_PIRATE_ONGND EN_SHADEST_CATCH=EN_HANDW_GET EN_SHADEST_CLAP=EN_HIPLOOP_LAND
EN_SHADEST_DAMAGE=EN_EYEGOLE_DAMAGE EN_SHADEST_DAMAGE_HAND=EN_EYEGOLE_DAMAGE EN_SHADEST_DEAD=EN_EYEGOLE_DEAD
EN_SHADEST_DISAPPEAR=EN_PO_DISAPPEAR EN_SHADEST_FLY_ATTACK=EN_FALL_AIM EN_SHADEST_FREEZE=EN_COMMON_FREEZE
EN_SHADEST_HAND_FLY=EN_PO_FLY EN_SHADEST_HAND_WAVE=EN_FALL_WALK EN_SHADEST_LAND=EN_FALL_LAND
EN_SHADEST_LAST=EN_EYEGOLE_DEAD EN_SHADEST_MOVE=EN_PO_FLY EN_SHADEST_PRAY=EN_REDEAD_AIM
EN_SHADEST_SHAKEHAND=EN_FALL_WALK EN_SHADEST_TAIKO_HIGH=EV_BIGWALL_BOUND EN_SHADEST_TAIKO_LOW=EV_BIGBALL_BOUND
EN_SHELL_DEAD=EN_UTSUBO_DEAD EN_SHELL_MOUTH=EN_UTSUBO_BITE EN_STALWALL_DEAD=EN_STALTU_DEAD
EN_STAL_JUMP=EN_STALKIDS_JUMP EN_TEKU_REVERSE=EN_KTIA_PAUSE_K EN_TWINROBA_APPEAR_MS=EN_NPC_APPEAR
EN_TWINROBA_DAMAGE_VOICE=EN_KOUME_DAMAGE EN_TWINROBA_DIE=EN_KOUME_DAMAGE2 EN_TWINROBA_FB_FLY=EN_KOTAKE_ROLL
EN_TWINROBA_FIGHT=EN_KOUME_LAUGH EN_TWINROBA_FIRE_EXP=EV_FIRE_PILLAR EN_TWINROBA_FLY=EN_KOUME_FLY
EN_TWINROBA_MASIC_SET=EN_NPC_APPEAR EN_TWINROBA_MS_FIRE=EV_FIRE_PLATE EN_TWINROBA_MS_FREEZE=EV_ICE_FREEZE
EN_TWINROBA_POWERUP=EN_KOUME_REGAIN EN_TWINROBA_REFL_FIRE=IT_SHIELD_REFLECT_MG
EN_TWINROBA_REFL_FREEZE=IT_SHIELD_REFLECT_MG EN_TWINROBA_ROLL=EN_KOTAKE_ROLL EN_TWINROBA_SENSE=EN_KOTAKE_SURPRISED
EN_TWINROBA_SHOOT_FIRE=EV_FIRE_PLATE EN_TWINROBA_SHOOT_FREEZE=EN_FREEZAD_BREATH
EN_TWINROBA_THROW_MASIC=EN_COMMON_E_BALL_THR EN_TWINROBA_TRANSFORM=EN_LAST1_TRANSFORM
EN_TWINROBA_UNARI=EN_KOTAKE_SURPRISED2 EN_TWINROBA_YOUNG_DAMAGE=EN_PIRATE_DAMAGE
EN_TWINROBA_YOUNG_DAMAGE2=EN_PIRATE_DAMAGE EN_TWINROBA_YOUNG_DEAD=EN_PIRATE_DEAD
EN_TWINROBA_YOUNG_LAUGH=EN_PIRATE_COOL_LAUGH EN_TWINROBA_YOUNG_SHOOTVC=EN_PIRATE_ATTACK
EN_TWINROBA_YOUNG_WINK=EN_PIRATE_CYNICAL EN_VALVAISA_APPEAR=EV_VOLCANO EN_VALVAISA_BURN=EV_BURNING
EN_VALVAISA_DAMAGE1=EN_DODO_J_DAMAGE EN_VALVAISA_DAMAGE2=EN_DODO_J_DAMAGE EN_VALVAISA_DEAD=EN_DODO_J_DEAD
EN_VALVAISA_FIRE=EN_DODO_J_FIRE EN_VALVAISA_KNOCKOUT=EN_DODO_M_DOWN EN_VALVAISA_LAND2=EN_VALVAISA_LAND
EN_VALVAISA_MAHI1=EN_DODO_J_CRY EN_VALVAISA_MAHI2=EN_DODO_J_CRY EN_VALVAISA_ROAR=EN_INBOSS_ROAR_OLD
EN_VALVAISA_ROCK=EV_ROCK_BROKEN EN_VALVAISA_SW_NAIL=EN_IRONNACK_SWING_AXE EV_BUYODOOR_CLOSE=EV_SLIDE_DOOR_CLOSE
EV_FAIRY_DASH=EV_WHITE_FAIRY_DASH EV_FANTOM_WARP_L=EV_FANTOM_WARP_L2 EV_FANTOM_WARP_S=EV_FANTOM_WARP_S2
EV_GANON_HORSE_GROAN=EV_HORSE_GROAN EV_GANON_HORSE_NEIGH=EV_HORSE_NEIGH EV_GANON_MANTLE=EN_KAICHO_FLUTTER
EV_HORSE_LAND2=EV_KID_HORSE_LAND2 EV_HORSE_SANDDUST=EV_KID_HORSE_SANDDUST EV_STONE_BOUND=EV_BIGBALL_BOUND
EV_TRIFORCE_FLASH=EV_SPOT_LIGHT_OPEN EV_TRIFORCE_MARK=EV_SPOT_LIGHT_OPEN EV_WHITE_OUT=EV_SPOT_LIGHT_OPEN
EV_ZELDA_POWER=EV_SPOT_LIGHT_OPEN IT_ARROW_STICK_CRE=IT_ARROW_STICK_OBJ IT_SHIELD_POSTURE=IT_SHIELD_SWING
PL_JUMP=PL_JUMP_GROUND PL_LAND=PL_LAND_GROUND VO_LI_DAMAGE_S_KID=VO_LI_DAMAGE_S VO_LI_TAKEN_AWAY_KID=VO_LI_TAKEN_AWAY
VO_TA_SLEEP=VO_NP_SLEEP_OUT VO_Z1_PAIN=VO_Z1_CRY_0
""".split())
