"""
Super Mario 64's names the reader prints (the public decomp's, sm64's `include/mario_animation_ids.h` and its sound
bank 8): only those the designs checked against the user's ROM, the animations by drawing their poses or by their
frames, the voice samples by their lengths. Every other animation and
sample is printed by its number. Names only: no number here is read from a ROM.
"""

# Mario's animations by their index in the table at 0x4EC000 (the moves the body mask's beginnings need)
ANIM_NAMES = {
    4: "backflip", 14: "a_pose", 15: "skid_on_ground", 17: "crouch_from_fast_longjump", 19: "fast_longjump",
    20: "slow_longjump", 58: "ground_pound_landing", 60: "start_ground_pound", 61: "ground_pound", 72: "walking",
    75: "land_from_double_jump", 76: "double_jump_fall", 77: "single_jump", 78: "land_from_single_jump", 79: "air_kick",
    80: "double_jump_rise", 86: "general_fall", 87: "general_land", 102: "ground_kick", 103: "first_punch",
    104: "second_punch", 113: "breakdance", 114: "running", 116: "soft_back_kb", 117: "soft_front_kb",
    123: "backward_kb", 124: "forward_kb", 151: "start_crouching", 152: "crouching", 190: "side_flip_land",
    191: "side_flip", 192: "triple_jump_land", 193: "triple_jump", 195: "idle_head_left", 196: "idle_head_right",
    197: "idle_head_center", 203: "slidejump", 204: "start_wallkick",
}

# Mario's voice (sound bank 8): its samples in the order of their place in the bank's sample file (instrument k plays
# the k-th), named by their lengths
VOICE_NAMES = (
    "jump_hoo", "jump_wah", "yah", "haha", "yahoo", "uh", "hrmm", "wah2", "whoa", "eeuh", "attacked", "ooof",
    "here_we_go", "yawning", "snoring1", "snoring2", "doh", "game_over", "hello", "press_start_to_play",
    "twirl_bounce", "snoring3", "so_longa_bowser", "ima_tired", "waha", "yippee", "lets_a_go",
)
VOICE_BANK = 8
# Mario's other voice lines (sound bank 10): its first samples, his, in their order there and named by their lengths as
# VOICE_NAMES are (the bank's later samples are another voice's, never read: they're printed by their numbers)
VOICE_NAMES_10 = (
    "waaaooow", "hoohoo", "panting", "dying", "on_fire", "uh2", "coughing", "its_a_me", "punch_yah", "punch_hoo",
    "mama_mia", "okey_dokey", "drowning", "thank_you",
)
# Each bank the reader names samples of: its names
VOICE_BANKS = {VOICE_BANK: VOICE_NAMES, 10: VOICE_NAMES_10}
