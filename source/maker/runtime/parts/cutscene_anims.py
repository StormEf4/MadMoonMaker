"""
The cutscene editor's animation library (maker/README.md, "Cutscenes"): every animation of the game's that a
cutscene can play on Link (gameplay_keep's PlayerAnimations, all of them) and on each person's look (every animation
of its object), each with a name of the maker's own, a group and whether it loops. The one home of these names:
manifest.py writes them into the manifest's "animations" (section(), below), each with its address (the build's own
ELF: a segmented address, 0x04 Link's, 0x06 the look's object) and its length in frames (the decomp's own source),
and makerkit and the editor read them there.

Link's names: the ones below by hand (a beginner's words, in groups), the rest made from the decomp's symbol by a
glossary of its words (the game's own Japanese and English), in a group by its words, a number added where two would be
one name. A name is a project's word for an animation ("act": "wave"): never renamed once it's been in a runtime.
"""

import re
from pathlib import Path

# The groups, in the editor's order (a beginner's first)
GROUPS = [
    ("feelings", "Feelings"), ("stand", "Stand and wait"), ("move", "Walk and run"), ("story", "Story moments"),
    ("sit_lie", "Sit, lie and get up"), ("items", "Items and magic"), ("music", "Music"),
    ("sword", "Sword and shield"), ("jump_fall", "Jump and fall"), ("hurt", "Hurt"),
    ("climb_swim", "Climb, push and swim"), ("riding", "Riding"), ("goron", "Goron Link"), ("zora", "Zora Link"),
    ("deku", "Deku Link"),
]

# Link's by hand: gPlayerAnim_<symbol> -> (name, group). The first six are the creator's first acts' words
LINK = {
    "link_normal_wait": ("stand", "stand"),
    "alink_kyoro": ("look_around", "feelings"),
    "al_yes": ("nod", "feelings"),
    "al_no": ("shake_head", "feelings"),
    "cl_ononoki": ("startled", "feelings"),
    "demo_suwari1": ("sit", "sit_lie"),
    # Feelings
    "alink_kyoro_loop": ("look_around_loop", "feelings"), "al_unun": ("nod_along", "feelings"),
    "al_yareyare": ("sigh", "feelings"), "al_gaku": ("slump", "feelings"), "alink_ee": ("gasp", "feelings"),
    "alink_ee_loop": ("gasp_hold", "feelings"), "alink_tereru": ("bashful", "feelings"),
    "alink_somukeru": ("look_away", "feelings"), "alink_somukeru_loop": ("look_away_hold", "feelings"),
    "alink_ozigi": ("bow", "feelings"), "alink_ozigi_loop": ("bow_hold", "feelings"),
    "alink_ozigi_modori": ("bow_rise", "feelings"), "alink_powerup": ("power_up", "feelings"),
    "alink_powerup_loop": ("power_up_hold", "feelings"), "alink_dance_loop": ("dance", "feelings"),
    "alink_yurayura": ("sway", "feelings"), "cl_furafura": ("dizzy", "feelings"), "cl_tewofuru": ("wave", "feelings"),
    "cl_dakisime": ("hug", "feelings"), "cl_dakisime_loop": ("hug_hold", "feelings"),
    "cl_jibun_miru": ("look_at_self", "feelings"), "cl_nigeru": ("flee", "feelings"),
    "link_demo_bikkuri": ("surprised", "feelings"), "link_hatto_demo": ("gasp_turn", "feelings"),
    "urusai": ("cover_ears", "feelings"), "d_link_orooro": ("fret", "feelings"),
    "d_link_orowait": ("fret_hold", "feelings"), "d_link_imanodare": ("who_was_that", "feelings"),
    "link_demo_kousan": ("give_up", "feelings"), "kf_dakiau": ("embrace", "feelings"),
    "kf_dakiau_loop": ("embrace_hold", "feelings"), "kf_tetunagu_loop": ("hold_hands", "feelings"),
    "dl_jibunmiru": ("look_down_at_self", "feelings"), "link_keirei": ("salute", "feelings"),
    "cl_wakare": ("farewell", "feelings"), "cl_wakare_loop": ("farewell_hold", "feelings"),
    "demo_pikupiku": ("twitch", "feelings"),
    # Stand and wait
    "link_normal_wait_free": ("stand_empty_handed", "stand"), "link_kei_wait": ("stand_at_attention", "stand"),
    "link_normal_talk_free": ("talk", "stand"), "link_normal_talk_free_wait": ("listen", "stand"),
    "link_wait_heat1_20f": ("pant_in_heat", "stand"), "link_wait_itemA_20f": ("fidget", "stand"),
    "Link_ue_wait": ("look_up_hold", "stand"), "Link_miageru": ("look_up", "stand"),
    "demo_link_nwait": ("wait_calmly", "stand"), "spotlight": ("spotlight_pose", "stand"),
    "spotlight_wait": ("spotlight_hold", "stand"), "vs_yousei": ("talk_to_fairy", "stand"),
    # Walk and run
    "link_normal_walk": ("walk", "move"), "link_normal_run": ("run", "move"),
    "link_normal_back_walk": ("walk_back", "move"), "link_normal_side_walk": ("side_step", "move"),
    "link_fighter_run": ("run_ready", "move"), "link_normal_back_run": ("run_back", "move"),
    "link_normal_back_brake": ("skid", "move"), "link_normal_45_turn": ("quick_turn", "move"),
    "clink_demo_atozusari": ("back_away", "move"), "link_demo_kakeyori": ("run_up", "move"),
    # Story moments
    "link_demo_look_hand": ("look_at_hand", "story"), "link_demo_kenmiru1": ("look_at_sword", "story"),
    "link_demo_furimuki": ("turn_around", "story"), "link_demo_furimuki2": ("turn_around_2", "story"),
    "clink_demo_mimawasi": ("look_about", "story"), "clink_demo_nozoki": ("peek", "story"),
    "link_demo_nozokikomi": ("peer_in", "story"), "clink_demo_miokuri": ("watch_them_go", "story"),
    "link_demo_kaoage": ("raise_head", "story"), "link_demo_ue": ("gaze_up", "story"), "link_demo_warp": ("warp_away", "story"),
    "link_okarina_warp_goal": ("warp_in", "story"), "link_derth_rebirth": ("revive", "story"),
    "link_last_hit_motion1": ("final_blow", "story"), "link_demo_gurad": ("brace", "story"),
    "link_demo_get_itemA": ("hold_up_item", "story"), "link_demo_get_itemB": ("hold_up_item_2", "story"),
    "link_demo_Tbox_open": ("open_chest", "story"), "link_demo_doorA_link": ("open_door", "story"),
    "cl_setmask": ("put_on_mask", "story"), "cl_maskoff": ("take_off_mask", "story"),
    "al_hensin": ("transform", "story"), "cl_tobikakaru": ("pounce", "story"),
    "cl_kubisime": ("choked", "story"), "dl_yusaburu": ("shake_someone", "story"),
    # Sit, lie and get up
    "demo_suwari2": ("sit_2", "sit_lie"), "demo_suwari3": ("sit_3", "sit_lie"),
    "sirimochi": ("fall_on_bottom", "sit_lie"), "sirimochi_wait": ("sit_on_bottom", "sit_lie"),
    "okiagaru": ("get_up", "sit_lie"), "okiagaru_wait": ("lie_still", "sit_lie"),
    "clink_op3_negaeri": ("toss_in_sleep", "sit_lie"), "clink_op3_okiagari": ("sit_up", "sit_lie"),
    "clink_op3_tatiagari": ("stand_up", "sit_lie"), "clink_op3_wait1": ("sleep", "sit_lie"),
    "clink_demo_standup": ("stand_up_2", "sit_lie"), "link_shagamu_demo": ("crouch", "sit_lie"),
    "link_okiru_demo": ("wake_up", "sit_lie"), "dl_kokeru": ("trip", "sit_lie"),
    # Items and magic
    "link_normal_give_other": ("give", "items"), "link_normal_take_out": ("take_out", "items"),
    "link_normal_throw": ("throw", "items"), "link_normal_put": ("put_down", "items"),
    "link_normal_carryB_wait": ("carry", "items"), "link_bottle_drink_demo_start": ("drink", "items"),
    "link_bottle_read": ("read", "items"), "link_magic_honoo1": ("cast_fire", "items"),
    "link_magic_kaze1": ("cast_wind", "items"), "link_magic_tamashii1": ("cast_light", "items"),
    "link_magic_tame": ("gather_magic", "items"), "link_bow_bow_ready": ("aim_bow", "items"),
    "link_normal_check": ("look_closely", "items"),
    # Music
    "link_normal_okarina_start": ("ocarina", "music"), "link_normal_okarina_swing": ("ocarina_play", "music"),
    "okarinatori": ("take_ocarina", "music"),
    # Sword and shield
    "link_fighter_normal_kiru": ("slash", "sword"), "link_normal_defense": ("shield_up", "sword"),
    "link_normal_defense_wait": ("shield_hold", "sword"), "link_fighter_power_kiru_start": ("charge_spin", "sword"),
    "link_fighter_rolling_kiru": ("spin_slash", "sword"), "link_fighter_pierce_kiru": ("stab", "sword"),
    "link_fighter_jump_rollkiru": ("jump_slash", "sword"), "link_normal_box_kick": ("kick", "sword"),
    # Jump and fall, hurt
    "link_normal_jump": ("jump", "jump_fall"), "link_normal_landing": ("land", "jump_fall"),
    "link_normal_landing_roll": ("roll", "jump_fall"), "link_normal_hip_down": ("land_hard", "jump_fall"),
    "link_normal_front_hit": ("hit_from_front", "hurt"), "link_normal_back_hit": ("hit_from_back", "hurt"),
    "link_normal_front_downA": ("knocked_down", "hurt"), "link_normal_front_down_wake": ("get_up_from_fall", "hurt"),
    "link_normal_electric_shock": ("shocked", "hurt"), "link_normal_ice_down": ("frozen", "hurt"),
    "alink_fukitobu": ("blown_back", "hurt"),
    # Climb, push and swim
    "link_normal_pushing": ("push", "climb_swim"), "link_normal_pulling": ("pull", "climb_swim"),
    "link_swimer_swim": ("swim", "climb_swim"), "link_swimer_swim_wait": ("tread_water", "climb_swim"),
    "link_normal_climb_up": ("climb", "climb_swim"),
}

# The decomp's words, for the rest of Link's: a word (or the start of one) -> the maker's, "" to leave it out
GLOSSARY = {
    "link": "", "clink": "", "alink": "", "al": "", "cl": "", "kf": "", "dl": "", "d": "", "demo": "", "normal": "",
    "anim": "", "20f": "", "free": "empty_handed", "long": "two_handed", "kiru": "slash", "finsh": "finish",
    "fighter": "fight", "Lside": "left_side", "Rside": "right_side", "LLside": "far_left_side",
    "LRside": "left_right_side", "Lnormal": "left", "Lpierce": "left_stab", "Lrolling": "left_spin", "Lpower": "left_spin",
    "L": "", "Link": "", "fighter2free": "put_away_sword", "normal2fighter": "ready_up", "fighter2long": "two_handed_ready",
    "normal2free": "relax", "free2fighter": "ready_up", "newroll": "roll", "newside": "side", "modoru": "return",
    "backturn": "back_flip", "landingR": "landing_right", "waitL2wait": "wait_left_to_wait", "waitR2wait": "wait_right_to_wait",
    "wait2waitR": "wait_to_wait_right", "anchor2fighter": "untarget", "waitL2defense": "wait_left_to_shield",
    "waitR2defense": "wait_right_to_shield", "side_walkL": "side_step_left", "walkL": "walk_left", "walkR": "walk_right",
    "free2free": "relax_2", "free2freeB": "relax_3", "free2bom": "hold_bomb", "normal2bom": "hold_bomb_2", "long2bom": "hold_bomb_3",
    "walk2ready": "walk_to_aim", "100step": "step_100", "150step": "step_150", "250jump": "jump_250", "45": "",
    "15step": "step_15", "land2swim": "land_to_swim", "wait2swim": "wait_to_swim", "hold2upL": "hold_to_up_left", "anchor": "targeted", "defense": "shield", "gurad": "guard", "gurd": "guard",
    "furimuki": "turn_around", "furimuki2": "turn_around_2", "bikkuri": "surprised", "kakeyori": "run_up",
    "mimawasi": "look_about", "miokuri": "watch_go", "kaoage": "raise_head", "kenmiru1": "look_at_sword",
    "kenmiru2": "look_at_sword_2", "kousan": "give_up", "nozokikomi": "peer_in", "nozoki": "peek", "sita": "look_down",
    "ue": "look_up", "zeldamiru": "look_at_someone", "jibunmiru": "look_at_self", "jibun": "self", "miru": "look",
    "look": "look", "hand": "hand", "get": "get", "item": "item", "itemA": "item_a", "itemB": "item_b",
    "Tbox": "chest", "open": "open", "doorA": "door", "doorB": "door_2", "okarina": "ocarina", "gakki": "instrument",
    "gakkiplay": "play_instrument", "gakkistart": "take_instrument", "gakkiwait": "instrument_wait",
    "gakkiplayA": "play_a", "gakkiplayD": "play_down", "gakkiplayL": "play_left", "gakkiplayR": "play_right",
    "gakkiplayU": "play_up", "tame": "gather", "honoo1": "fire", "honoo2": "fire_2", "honoo3": "fire_3",
    "kaze1": "wind", "kaze2": "wind_2", "kaze3": "wind_3", "tamashii1": "light", "tamashii2": "light_2",
    "tamashii3": "light_3", "swimer": "", "swim": "swim", "uma": "horse", "muti": "whip", "okiru": "wake",
    "shagamu": "crouch", "keirei": "salute", "kei": "attention", "hatto": "gasp", "derth": "death",
    "rebirth": "revive", "hook": "hookshot", "boom": "boomerang", "silver": "heavy", "carry": "carry",
    "carryB": "carry", "nocarry": "no_carry", "throw": "throw", "put": "put", "push": "push", "pushing": "pushing",
    "pull": "pull", "pulling": "pulling", "climb": "climb", "Fclimb": "climb_face", "slip": "slip", "slope": "slope",
    "step": "step", "hip": "hip", "ice": "ice", "electric": "electric", "shock": "shock", "re": "grabbed",
    "dead": "", "give": "give", "other": "", "take": "take", "out": "out", "check": "check", "talk": "talk",
    "side": "side", "back": "back", "front": "front", "brake": "brake", "backspace": "hop_back", "turn": "turn",
    "wait": "wait", "waitF": "wait_shield", "kiruL": "slash_left", "kiruR": "slash_right", "upL": "up_left", "upR": "up_right", "waitL": "wait_left", "waitR": "wait_right", "walk": "walk",
    "run": "run", "jump": "jump", "landing": "landing", "fall": "fall", "down": "down", "downA": "down",
    "downB": "down_2", "wake": "get_up", "hit": "hit", "hitR": "hit_right", "hitL": "hit_left", "shit": "flinch",
    "shitR": "flinch_right", "damage": "hurt", "rebound": "rebound", "reboundR": "rebound_right", "roll": "roll",
    "rolling": "spin", "Wrolling": "big_spin", "power": "spin", "pierce": "stab", "start": "start", "end": "end",
    "endL": "end_left", "endR": "end_right", "loop": "loop", "modori": "return", "hold": "hold", "up": "up",
    "short": "short", "bom": "bomb", "light": "light", "drink": "drink", "drinkend": "drink_end",
    "drinkstart": "drink_start", "bottle": "bottle", "bug": "bug", "fish": "fish", "read": "read", "miss": "miss",
    "in": "in", "bow": "bow", "ready": "ready", "shoot": "shoot", "next": "next", "fly": "fly", "shot": "shot",
    "hammer": "hammer", "magic": "magic", "box": "box", "kick": "kick", "hang": "hang", "tunnel": "tunnel",
    "child": "", "warp": "warp", "goal": "goal", "last": "last", "motion1": "blow", "motion2": "blow_2",
    "suwari1": "sit", "suwari2": "sit_2", "suwari3": "sit_3", "nwait": "wait", "twait": "wait_2",
    "orosuu": "lower", "tewatashi": "hand_over", "pikupiku": "twitch", "rakka": "fall", "rakkatyu": "falling",
    "rakuba": "fall_off_horse", "okiagaru": "get_up", "tatu": "stand", "lost": "lost", "horse": "horse",
    "horse2": "horse_2", "sirimochi": "fall_on_bottom", "spotlight": "spotlight", "urusai": "cover_ears",
    "sude": "bare", "nw": "", "lkt": "", "kolink": "", "odoroki": "startled", "om": "", "o": "", "mae": "before",
    "ato": "after", "op3": "", "negaeri": "toss", "okiagari": "sit_up", "tatiagari": "stand_up", "standup": "stand_up",
    "koutai": "step_back", "kennuki": "draw_sword", "atozusari": "back_away", "bashi": "dash", "futtobi": "blown",
    "goto": "go", "future": "future", "return": "return", "to": "to", "past": "past", "baru": "balloon",
    "op1": "1", "op2": "2", "op3a": "3", "imanodare": "who_was_that", "orooro": "fret", "orowait": "fret_wait",
    "kokeru": "trip", "yusaburu": "shake_someone", "awase": "meet", "dakiau": "embrace", "hanare": "part",
    "miseau": "show_each_other", "omen": "mask", "tetunagu": "hold_hands", "1kyoro": "glance", "2kyoro": "glance_2",
    "bouzen": "stunned", "hajikareru": "knocked_back", "kamaeru": "stand_ready", "ken": "sword", "kennasi": "no_sword",
    "w": "", "kw": "wait", "mukinaoru": "turn_back", "sagaru": "step_back", "ha": "gasp", "m": "", "miageru": "look_up",
    "muku": "face", "otituku": "calm_down", "elf": "fairy", "tobidasi": "pops_out", "fuwafuwa": "float",
    "gaku": "slump", "hensin": "transform", "unun": "nod_along", "yareyare": "sigh", "yes": "nod", "no": "shake_head",
    "dance": "dance", "ee": "gasp", "fukitobu": "blown_back", "kaitenmiss": "spin_miss", "kyoro": "look_around",
    "ozigi": "bow", "powerup": "power_up", "somukeru": "look_away", "tereru": "bashful", "yurayura": "sway",
    "furikaeru": "look_back", "bajyo": "horseback", "dakisime": "hug", "furafura": "dizzy", "hoo": "hoo",
    "kubisime": "choked", "maskoff": "mask_off", "msbowait": "mask_bow_wait", "nigeru": "flee",
    "ononoki": "startled", "setmask": "put_on_mask", "setmaskend": "put_on_mask_end", "tewofuru": "wave",
    "tobikakaru": "pounce", "umamiage": "look_up_at_horse", "umanoru": "mount_horse", "wakare": "farewell",
    "leftup": "left_up", "rightup": "right_up", "left": "left", "right": "right", "maru": "curl", "change": "change",
    "punchA": "punch", "punchB": "punch_2", "punchC": "punch_3", "punchAend": "punch_end", "punchBend": "punch_2_end",
    "punchCend": "punch_3_end", "punchAendR": "punch_end_right", "punchBendR": "punch_2_end_right",
    "punchCendR": "punch_3_end_right", "attack": "attack", "attackA": "attack", "attackB": "attack_2",
    "attackC": "attack_3", "attackAend": "attack_end", "attackBend": "attack_2_end", "attackCend": "attack_3_end",
    "attackAendR": "attack_end_right", "attackBendR": "attack_2_end_right", "attackCendR": "attack_3_end_right",
    "bladeon": "fins_out", "cutterattack": "fin_throw", "cuttercatch": "fin_catch", "cutterwaitA": "fin_wait",
    "cutterwaitB": "fin_wait_2", "cutterwaitC": "fin_wait_3", "cutterwaitanim": "fin_wait_4", "fishswim": "swim_fast",
    "jumpAT": "jump_attack", "jumpATend": "jump_attack_end", "maskoffstart": "mask_off", "swimtowait": "swim_to_stand",
    "waterroll": "water_roll", "batabata": "flutter", "getA": "get_item", "getB": "get_item_2", "kakku": "glide",
    "kakkufinish": "glide_end", "rakkafinish": "land_from_flower", "tamahaki": "spit_bubble",
    "tamahakidf": "spit_bubble_2", "gakki2": "instrument_2",
}

# A word in a symbol that sets the group of one not named by hand, in this order (form animations first)
GROUP_WORDS = [
    ("pg_", "goron"), ("pz_", "zora"), ("pn_", "deku"),
    (("uma", "horse", "bajyo", "rakuba"), "riding"),
    (("okarina", "gakki"), "music"),
    (("swim", "climb", "push", "pull", "hang_up", "tunnel"), "climb_swim"),
    (("bottle", "bow_", "hook", "boom", "hammer", "magic", "silver", "carry", "throw", "_put", "give", "take_out",
      "bom", "Tbox", "get_item", "om_get", "o_get", "check", "item"), "items"),
    (("fighter", "anchor", "kiru", "defense", "rebound", "gurad"), "sword"),
    (("damage", "hit", "down", "shock", "ice_", "re_dead", "fukitobu", "futtobi", "kubisime"), "hurt"),
    (("jump", "landing", "fall", "roll", "step_up", "slip", "hip_down", "rakka"), "jump_fall"),
    (("suwari", "okiagar", "okiru", "shagamu", "negaeri", "tatiagari", "standup", "sirimochi", "kokeru"), "sit_lie"),
    (("walk", "run", "brake", "backspace", "turn", "side"), "move"),
    (("wait", "talk"), "stand"),
]

# Each look's animations: (its object's symbol, its name, loops). The carpenter's and the woman's are only numbers in
# the decomp: their names are what they're seen doing (their skeletons put through each, maker/HANDOFF.md)
LOOKS = {
    "man": [
        ("object_daiku_Anim_002FA0", "arms_folded", True), ("object_daiku_Anim_00ACD0", "stand", True),
        ("object_daiku_Anim_00D328", "talk", True), ("object_daiku_Anim_000600", "hammer", True),
        ("object_daiku_Anim_000C44", "run", True), ("object_daiku_Anim_001114", "raise_arm", True),
        ("object_daiku_Anim_001A24", "crouch_and_work", True), ("object_daiku_Anim_002134", "stand_up", False),
        ("object_daiku_Anim_00B690", "hand_up", True), ("object_daiku_Anim_00BEAC", "wave", True),
        ("object_daiku_Anim_00C234", "sit", True), ("object_daiku_Anim_00C92C", "throw_arms_out", False),
    ],
    "woman": [
        ("object_ah_Anim_001860", "stand", True), ("object_ah_Anim_000968", "arms_up", True),
        ("object_ah_Anim_000DDC", "hands_together", True), ("object_ah_Anim_002280", "open_arms", False),
    ],
    "child": [
        ("gRomaniIdleAnim", "stand", True), ("gRomaniWalkAnim", "walk", True), ("gRomaniRunAnim", "run", True),
        ("gRomaniLookAroundAnim", "look_around", True), ("gRomaniSittingAnim", "sit", True),
        ("gRomaniSittingHeadShakeAnim", "sit_shake_head", True), ("gRomaniSittingLookDownAnim", "sit_look_down", True),
        ("gRomaniShootBowAnim", "shoot_bow", False), ("gRomaniAbductedAnim", "carried_off", True),
        ("gRomaniTurnAroundAndFlickHairAnim", "turn_and_flick_hair", False), ("gRomaniSingStartAnim", "sing_start", False),
        ("gRomaniSingLoopAnim", "sing", True),
    ],
    "old_woman": [
        ("gBombShopLadyIdleAnim", "stand", True), ("gBombShopLadySwayAnim", "sway", True),
        ("gBombShopLadyIdleHoldingBagAnim", "hold_bag", True), ("gBombShopLadyWalkingHoldingBagAnim", "walk", True),
        ("gBombShopLadyKnockedOverAnim", "knocked_over", False), ("gBombShopLadyLyingDownAnim", "lie_down", True),
    ],
    "goron": [
        ("gGoronStandingIdleAnim", "stand", True), ("gGoronStandingHandTappingAnim", "tap_hands", True),
        ("gGoronCoverEarsAnim", "cover_ears", True), ("gGoronDropKegAnim", "drop_keg", False),
        ("gGoronShiverAnim", "shiver", True), ("gGoronShiveringSurprisedAnim", "shiver_surprised", True),
        ("gGoronLyingDownIdleAnim", "lie_down", True), ("gGoronUnrollAnim", "unroll", False),
        ("gGoronSleepyAnim", "sleepy", True), ("gGoronTPoseAnim", "arms_out", True),
    ],
    "zora": [
        ("gZoraIdleAnim", "stand", True), ("gZoraStandAnim", "stand_tall", True), ("gZoraWalkAnim", "walk", True),
        ("gZoraRunAnim", "run", True), ("gZoraHandsOnHipsTappingFootAnim", "hands_on_hips", True),
        ("gZoraArmsOpenAnim", "open_arms", True), ("gZoraThrowRupeeAnim", "throw", False),
        ("gZoraListenAnim", "listen", True), ("gZoraBobHandAnim", "bob_hand", True), ("gZoraSitAnim", "sit", True),
        ("gZoraSurfacingAnim", "surface", False), ("gZoraTreadingWaterAnim", "tread_water", True),
        ("gZoraFixSpeakerStartAnim", "tinker_start", False), ("gZoraFixSpeakerLoopAnim", "tinker", True),
        ("gZoraFixSpeakerEndAnim", "tinker_end", False),
    ],
    "deku": [
        ("gBusinessScrubStandingAnim", "stand", True), ("gBusinessScrubBobAnim", "bob", True),
        ("gBusinessScrubWalkAnim", "walk", True), ("gBusinessScrubJumpAnim", "jump", False),
        ("gBusinessScrubThinkAnim", "think", True), ("gBusinessScrubTakeOffHatAnim", "take_off_hat", False),
        ("gBusinessScrubShockedStartAnim", "shocked_start", False),
        ("gBusinessScrubShockedShakeHeadAnim", "shocked_shake_head", True),
        ("gBusinessScrubShockedPoundAnim", "shocked_pound", True), ("gBusinessScrubShockedEndAnim", "shocked_end", False),
        ("gBusinessScrubExcitedStartAnim", "excited_start", False), ("gBusinessScrubExcitedLoopAnim", "excited", True),
        ("gBusinessScrubExcitedEndAnim", "excited_end", False), ("gBusinessScrubFlyStartAnim", "fly_start", False),
        ("gBusinessScrubFlyLoopAnim", "fly", True), ("gBusinessScrubFlyEndAnim", "fly_end", False),
        ("gBusinessScrubBurrowAnim", "burrow", False), ("gBusinessScrubRiseUpAnim", "rise_up", False),
    ],
    "scholar": [
        ("gMarineResearcherIdleAnim", "stand", True), ("gMarineResearcherStrokeChinAnim", "stroke_chin", True),
        ("gMarineResearcherHeadWaggleAnim", "waggle_head", True), ("gMarineResearcherYellAnim", "yell", True),
        ("gMarineResearcherShakeInFearAnim", "shake_in_fear", True),
    ],
}
# Each look's object (the decomp's file for its frames)
LOOK_OBJECTS = {"man": "object_daiku", "woman": "object_ah", "child": "object_ma1", "old_woman": "object_bba",
                "goron": "object_oF1d_map", "zora": "object_zo", "deku": "object_dnt", "scholar": "object_mk"}

LINK_PREFIX = "gPlayerAnim_"


def split_words(symbol):
    """The symbol's words: its underscores' parts (a part's own words kept: the glossary knows them)"""
    return [w for w in symbol.split("_") if w]


def link_name(symbol):
    """(name, group) of Link's animation `symbol` (gPlayerAnim_ left off)"""
    if symbol in LINK:
        return LINK[symbol]
    group = "story"
    for words, g in GROUP_WORDS:
        words = (words,) if isinstance(words, str) else words
        if any((symbol.startswith(w) if w.endswith("_") and len(w) == 3 else w in symbol) for w in words):
            group = g
            break
    out = []
    for w in split_words(symbol[3:] if group in ("goron", "zora", "deku") else symbol):
        got = GLOSSARY.get(w)
        if got is None:
            got = re.sub(r"([a-z])([A-Z])", r"\1_\2", w).lower()
        out += [p for p in got.split("_") if p]
    # A word said twice in a row once
    words = [w for k, w in enumerate(out) if k == 0 or out[k - 1] != w] or ["move"]
    if group in ("goron", "zora", "deku"):
        words = [group] + words
    return "_".join(words), group


def loops(symbol):
    s = symbol.lower()
    return any(w in s for w in ("loop", "wait", "walk", "run", "swim", "pushing", "pulling", "dance", "yurayura"))


def frames_of(c_text, kind, symbol):
    m = re.search(kind + r" " + re.escape(symbol) + r" = \{\s*\{\s*(\d+)\s*\}", c_text)
    if m is None:
        raise ValueError(f"the decomp's source has no {kind} {symbol}")
    return int(m.group(1))


def section(decomp, elf):
    """The manifest's "animations": {"groups": [[id, words], ...], "link": [ANIM, ...], "looks": {look: [ANIM...]}},
    ANIM {"name", "group" (Link's), "symbol", "addr" (segmented), "frames", "loop"}; `elf` the build's (mm.Elf)"""
    objects = Path(decomp) / "extracted/n64-us/assets/objects"
    keep = (objects / "gameplay_keep/gameplay_keep.c").read_text()
    link, names = [], {}
    for symbol in re.findall(r"^LinkAnimationHeader " + LINK_PREFIX + r"(\w+) = \{", keep, re.M):
        name, group = link_name(symbol)
        base, n = name, 2
        while name in names:
            name, n = f"{base}_{n}", n + 1
        names[name] = symbol
        link.append({"name": name, "group": group, "symbol": LINK_PREFIX + symbol,
                     "addr": elf.addr(LINK_PREFIX + symbol), "frames": frames_of(keep, "LinkAnimationHeader",
                                                                                LINK_PREFIX + symbol),
                     "loop": loops(symbol)})
    missing = [s for s in LINK if LINK_PREFIX + s not in {a["symbol"] for a in link}]
    if missing:
        raise ValueError(f"the animation library names Link's {', '.join(missing)}, not in gameplay_keep")
    looks = {}
    for look, anims in LOOKS.items():
        obj = LOOK_OBJECTS[look]
        c = (objects / obj / f"{obj}.c").read_text()
        every = set(re.findall(r"^AnimationHeader (\w+) = \{", c, re.M))
        listed = {s for s, _, _ in anims}
        if every != listed:
            raise ValueError(f"the animation library's {look} isn't {obj}'s every animation: "
                             f"{', '.join(sorted(every ^ listed))}")
        looks[look] = [{"name": name, "symbol": s, "addr": elf.addr(s), "frames": frames_of(c, "AnimationHeader", s),
                        "loop": loop} for s, name, loop in anims]
    return {"groups": [list(g) for g in GROUPS], "link": link, "looks": looks}
