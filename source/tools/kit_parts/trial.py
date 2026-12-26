"""
The trial build: the trial's scenes, pieces, events, people, bosses and sounds written into a checkout that's built and
thrown away.

Part of tools/kit.py, not a module of its own: kit.py runs its parts in order (its _PARTS) in its own namespace, so the
names here are its globals, and the parts before this one's are seen here.
"""


# ---------------------------------------------------------------------------------------------------------------------
# The trial build (docs/github-build.md, "A trial build"): the kit's scenes, pieces and events in a real ROM, written
# into a checkout that is built and thrown away (the CI build's trial_scene; scripts/build.sh's MOD_TRIAL), never into
# the mod's own lists


TRIAL_EVENT = "Obj_Trial_Event"
# Its enemy: the template's (new-actor --kind enemy), in the dungeon's fight room beside its Keese
TRIAL_ENEMY = "En_Trial_Enemy"
# Its person (6.3): new-actor --kind npc as it comes, in the middle of the Trial Hall, facing the way in (the hall's
# spawn is at its front, z 190, Link walking in towards -z: tools/templates/scene.py.in)
TRIAL_PERSON = "En_Trial_Person"
TRIAL_PERSON_SPOT = ("0,0,-150", "0,0,0")
# Its skeletons (6.7): the flower's actor (its model tools/trial/trial_skeletons.py's) and the puppet's, and its rig
TRIAL_FLOWER = "Obj_Trial_Flower"
TRIAL_PUPPET = "Obj_Trial_Puppet"
TRIAL_PUPPET_MODEL = "trial_puppet"
TRIAL_BODY = "Obj_Trial_Body"
# Its wearer (the wear kit's actor ask: mod_wear.h): a prop as new-actor --kind prop --plain writes it, its Draw asking
# a head wear on Link (MOD_WEAR_HEAD_MARKER) every frame it's drawn, and killed by its own update once the Trial Hall's
# switch flag TRIAL_WEARER_FLAG is set (the play test's WEAR_HEAD sets it while it asks): in the hall's east half, by
# the way in
TRIAL_WEARER = "Obj_Trial_Wearer"
TRIAL_WEARER_SPOT = ("120,0,60", "0,0,0")
TRIAL_WEARER_FLAG = 0x21
# The gold leaf's things (the flat Gilded Sword's effects: the play test's GOLD_LEAF_* steps), each a place line in the
# hall's west half, clear of the person, the shopkeeper's counter and walk and the wearer: a pot (OBJECT_TSUBO's kind,
# 2 << 7, its drop 0x12 none and its bit 0x10 no random drop) and a tuft of grass (OBJECT_KUSA's ENKUSA_TYPE_GRASS, its
# no-drop bit 0x1000), each on its own object, for its confetti, and a green rupee, a recovery heart and a small magic
# jar (EnItem00's ITEM00_RUPEE_GREEN, _RECOVERY_HEART and _MAGIC_JAR_SMALL, their collectible flag 0: back every visit)
# for its magnet, one of each kind it draws; each (its place, its params) as tools/playtest/mm.py's TRIAL_GOLD_*
# (test_playtest.py checks they're the same)
TRIAL_GOLD_POT = ("-170,0,20", "0x112")
TRIAL_GOLD_GRASS = ("-170,0,-50", "0x1002")
TRIAL_GOLD_RUPEE = ("-170,0,140", "0")
TRIAL_GOLD_HEART = ("-170,0,170", "0x3")
TRIAL_GOLD_JAR = ("-170,0,100", "0xF")
TRIAL_GOLD_OBJECTS = {"ACTOR_OBJ_TSUBO": "OBJECT_TSUBO", "ACTOR_EN_KUSA": "OBJECT_KUSA"}
# The paddle's things (the flat Fierce Deity's Sword's bats: the play test's PADDLE_* steps), each a place line in the
# Trial Field's south-east (east of the proof piece, north of the moves' spot and the dash pad), there only while a
# switch flag of the field's is set (the play test's steps set it and come in again, so no other step of the field
# meets them): a pot (OBJECT_TSUBO's kind, as the gold leaf's: it drops nothing; its object the line's) and a Cucco
# (EnNiw, its object its profile's) while TRIAL_PADDLE_FLAG is set, and a Mad Scrub (EnDekunuts' plain kind, params 0:
# it shoots nuts at Link from 160 out, facing west) while TRIAL_PADDLE_SCRUB_FLAG is, and a bomb (EnBom's body,
# BOMB_TYPE_BODY: its fuse lit as it's spawned, so the play test keeps it up until the paddle has it) while
# TRIAL_PADDLE_BOMB_FLAG is; each (its place, its params) as tools/playtest/mm.py's TRIAL_PADDLE_* (test_playtest.py
# checks they're the same)
TRIAL_PADDLE_FLAG, TRIAL_PADDLE_SCRUB_FLAG, TRIAL_PADDLE_BOMB_FLAG = 0x14, 0x15, 0x16
TRIAL_PADDLE_POT = ("620,0,120", "0x112")
TRIAL_PADDLE_CUCCO = ("620,0,320", "0")
TRIAL_PADDLE_SCRUB = ("720,0,220", "0")
TRIAL_PADDLE_BOMB = ("620,0,220", "0")
# The flash chain's enemies (the awakened Master Sword's chain: the play test's FLASH_CHAIN_* steps), each a place line
# in the Trial Field's west half, on the grass clear of the pond, the runner, the gallery's walks and the quarry's
# corners, there only while its switch flag TRIAL_CHAIN_FLAG is set (the play test's steps set it and come in again, so
# no other step of the field meets them): two Chuchus (EnSlime's green kind, no revive byte: back 10 seconds after
# they fall; their object their profile's) and the trial's enemy (params 0: no stay-dead flag), each within a blink
# (MODLINK_CHAIN_HOP) of the next. (actor, (its place, its params), its object or None, what); Link's start
# TRIAL_CHAIN_SPOT ((x, y, z), yaw) by the west wall, within a blink of the first Chuchu but past where either notices
# him (EnSlime's 280: one that did lunged and broke his charge) and the trial enemy's (400, and beside its gaze), facing
# away from them (a blow thrown by the slash that starts his charge flies clear of them). tools/playtest/mm.py's
# TRIAL_CHAIN_* are the same (test_playtest.py checks it)
TRIAL_CHAIN_FLAG = 0x17
TRIAL_CHAIN_ENEMIES = (("ACTOR_EN_SLIME", ("-420,0,-40", "0x0001"), None, "Chuchu"),
                       ("ACTOR_EN_SLIME", ("-220,0,-180", "0x0001"), None, "Chuchu"),
                       ("ACTOR_EN_TRIAL_ENEMY", ("-60,0,-20", "0"), None, "trial's enemy"))
TRIAL_CHAIN_SPOT = ((-740.0, 0.0, 80.0), 0xC000)
TRIAL_WEARER_INCLUDE = ('#include "mod_actor.h"\n', '#include "mod_actor.h"\n#include "mod_wear.h"\n')
TRIAL_WEARER_DRAW = ("    ModFx_DrawFlame(play, &pos, 0.015f, sFlamePrim, sFlameEnv, this->timer);\n",
                     "    ModFx_DrawFlame(play, &pos, 0.015f, sFlamePrim, sFlameEnv, this->timer);\n"
                     "    // The trial's wearer: a head wear on Link, asked every frame it's drawn (an actor's ask: good for "
                     "Link's\n    // next draw too)\n"
                     "    ModWear_On(play, MOD_WEAR_HEAD_MARKER, 1.0f);\n")
TRIAL_WEARER_KILL = ("    this->timer++;\n    this->actionFunc(this, play);\n",
                     "    this->timer++;\n"
                     f"    // The trial's wearer killed while it asks (its switch flag, the play test's WEAR_HEAD)\n"
                     f"    if (Flags_GetSwitch(play, 0x{TRIAL_WEARER_FLAG:02X})) {{\n"
                     "        Actor_Kill(&this->actor);\n        return;\n    }\n"
                     "    this->actionFunc(this, play);\n")
# A person of the game's in the Trial Hall (a game person's talk, src/mod_voice.h): the bean seller (ACTOR_EN_MS, a plain
# person whose body is OBJECT_MS's), an entry of the hall's own list (its description written as a user writes one,
# then scene-files again), in its east half facing the way in. The voice that speaks for him (new-voice TRIAL_MS
# --then-theirs: its box once a cycle, then his own talk), and the remake that stands in for him (new-actor --remake
# ACTOR_EN_MS, put in his place by a REPLACE line) only while the hall's switch flag TRIAL_REMAKE_FLAG is set (the play
# test's step sets it and comes in again). (x, y, z), yaw in degrees
TRIAL_MS = "ACTOR_EN_MS"
TRIAL_MS_OBJECT = "OBJECT_MS"
TRIAL_MS_SPOT = ((160, 0, -180), 0)
TRIAL_MS_PLACE = ('    return Room(model=model, collision=collision, kind=KIND)\n',
                  '    # The trial\'s person of the game\'s (tools/kit.py trial): the bean seller, in the first hall\'s east half\n'
                  '    places = [Place("{actor}", {pos}, rot=(0, {yaw}, 0))] if i == 0 else []\n'
                  '    return Room(model=model, collision=collision, kind=KIND, places=places,\n'
                  '                objects=["{obj}"] if i == 0 else [])\n')
TRIAL_VOICE = "TRIAL_MS"
TRIAL_VOICE_SAY = "(The bean seller's voice, the trial's: the mod's words first, then his own.)"
TRIAL_REMAKE = "En_Trial_Remake"
TRIAL_REMAKE_FLAG = 0x22
TRIAL_REMAKE_ABOUT = "The trial's remake in the bean seller's place while its switch flag is set"
# The bean seller's own line by name (new-game-text: a line of src/mod_game_texts.def, his answer when Link won't buy,
# one box that ends there), said first by his remake (MODTALK_TEXT_PICKED, the talk kit's: its greeting after it). The
# remake's source is given it by hand, as a user would (TRIAL_REMAKE_PICKED's edits, each found once); the play test's
# remake step reads its box first (tools/playtest/mm.py's TRIAL_GAME_TEXT)
TRIAL_GAME_TEXT, TRIAL_GAME_TEXT_ID = "TRIAL_MS_NO", "0x934"
TRIAL_REMAKE_PICKED = (
    ('#include "mod_actor.h"\n', '#include "mod_actor.h"\n#include "mod_game_text.h"\n'),
    ("#define TALK_NOTHING 8\n", "#define TALK_NOTHING 8\n#define TALK_PICKED 9\n"),
    ("MOD_EN_TRIAL_REMAKE_TEXT_NOTHING, 0, 0, 0, 0 },\n};\n",
     "MOD_EN_TRIAL_REMAKE_TEXT_NOTHING, 0, 0, 0, 0 },\n"
     "    // The bean seller's own line first, by name (the line its update picks: ModTalk_Pick), then its greeting\n"
     "    /* TALK_PICKED */ { MODTALK_SAY, { TALK_HELLO, 0, 0 }, MODTALK_TEXT_PICKED, 0, 0, 0, 0 },\n};\n"),
    ("    state = ModTalk_Update(&this->talk, play, &this->actor, EN_TRIAL_REMAKE_TALK_RANGE, TALK_HELLO);\n",
     f"    ModTalk_Pick(&this->talk, MOD_GAME_TEXT_{TRIAL_GAME_TEXT});\n"
     "    state = ModTalk_Update(&this->talk, play, &this->actor, EN_TRIAL_REMAKE_TALK_RANGE, TALK_PICKED);\n"),
)
# A drop from a game enemy (new-place drop): the fight room's third Keese (the one no other line of the trial's
# touches: tools/trial/mod_trial_dungeon.py's fight room), beaten, leaves the journal where it fell (ovl_En_Mod_Pickup's
# row, its "got it" box), from the trial's quest's first step (--need-quest: a line under a quest's step, MOD_FLAG_QUEST)
# until Link has it. The play test's step writes the quest's step and the Keese's death
TRIAL_DROP_AT = "0,120,-1400"
TRIAL_DROP_ABOUT = "The trial's fight room's third Keese beaten drops the journal, from the trial's quest's first step"
# The game's songs taken in one place (new-game-song): the Song of Time refused in the Trial Hall (its box the line's
# text, the cycle not reset), and in the Trial Field a warp to South Clock Town instead of the dawn of the first day
# (never into a scene of the mod's: its way out is the way back, the respawn data only a door marking it writes)
TRIAL_GAME_SONGS = (
    ("TRIAL_HALL_TIME", "SCENE_MOD_TRIAL_HALL", "refuse", ("--say", "(The trial's refusal: the Song of Time isn't "
                                                                    "heard in the Trial Hall.)")),
    ("TRIAL_FIELD_TIME", "SCENE_MOD_TRIAL_FIELD", "warp", ("--to", "SOUTH_CLOCK_TOWN,0")),
)
# Its shopkeeper (6.4): new-actor --kind npc --schedule --shop as it comes, in the Trial Hall's west half behind a
# counter of two of the kit's stone blocks sunk 20 into the floor (their tops at the template's COUNTER_TOP, 40, their
# middle its COUNTER_AHEAD, 70, in front of it), facing the way in; its walk (the template's: 200 to its left, then 330
# ahead) takes it behind the counter and up the hall's east side, clear of the person
TRIAL_SHOP = "En_Trial_Shop"
TRIAL_SHOP_SPOT = ("-130,0,-240", "0,0,0")
TRIAL_SHOP_COUNTER = ("-160,-20,-170", "-100,-20,-170")
# A stone block of the kit's in the dungeon's puzzle room (its south-east corner), by a place line that needs the
# event's place flag (a ModCond of MOD_FLAG_SAVED: in the room only once the event's been solved this cycle); the
# play test's trial route looks for it there (tools/playtest/mm.py's TRIAL_EVENT_BLOCK)
TRIAL_EVENT_BLOCK = "200,0,-550"
TRIAL_EVENT_BLOCK_ABOUT = "The trial event's block, in the puzzle room once its place flag is set"
# The place lines' kinds played (place-kinds-played), each as new-place writes it: in the Trial Dungeon's fight room
# (room 2) a SKIP of its first Keese unless switch flag 0x05, a REPLACE of its second by a stone block of the kit's
# somewhere else, an ADD of a Keese moved out of the enemies (MODPLACE_NOT_ENEMY); the wooden door in room 0's west wall
# given its closed text's other offset (a TRANSITION: it stays open every half-day, so every walk still goes through
# it); the side chamber's way to the Trial Hall (exit index 1) sent to North Clock Town while switch flag 0x05 is set
# (an EXIT: never into a scene of the mod's whose way out is the way back, which only its door may lead into); and in the Trial Field two crates (Obj_Kibako, its params' bit 15 picking OBJECT_KIBAKO, which the field
# doesn't load: the line's --object), one of them there by day only (its condition's half-days)
TRIAL_PLACE_SWITCH = 0x05
TRIAL_PLACE_SKIP = "-120,100,-1250"
TRIAL_PLACE_REPLACE = ("120,100,-1300", "-190,0,-1440")
TRIAL_PLACE_NOT_ENEMY = "0,100,-1150"
TRIAL_PLACE_DOOR = ("-200,0,0", "0x000F")
TRIAL_PLACE_EXIT = (1, "NORTH_CLOCK_TOWN,0")
TRIAL_PLACE_CRATES = (("-720,0,100", None), ("-720,0,-40", "day"))
# The solids gallery (solids-gallery-played): every solid piece of src/mod_solids.def, and a second floor switch that
# holds only while pressed (MODSOLID_HOLD), a gate risen until that switch's flag (MODSOLID_INVERT) and a lift that
# moves only once the first floor switch's flag is set (MODSOLID_ON_FLAG), each put into the Trial Field by a place
# line of its own on the free grass between the ember strip and the pond (clear of the runner's run, x -560, and of
# the field's other things), there only while the field's switch flag 0x1F is set (the play test's step sets it and
# comes in, so no other step of the field meets them). (piece, x,y,z, yaw, its flag, its variant): the platforms' tops
# 40 up, so Link on one is off the ground
TRIAL_GALLERY_FLAG = 0x1F
TRIAL_GALLERY = (
    ("PLATFORM", "-380,40,120", 0, 0, "0"),
    ("PLANK", "-200,40,120", 90, 0, "0"),
    ("LIFT", "-20,40,120", 0, 0, "0"),
    ("LIFT", "160,40,120", 0, 0x10, "MODSOLID_ON_FLAG"),
    ("TURNTABLE", "-380,40,-60", 0, 0, "0"),
    ("CRUMBLE", "-200,40,-60", 0, 0, "0"),
    ("FERRY", "-20,40,-60", 180, 0, "0"),
    ("FLOOR_SWITCH", "160,0,-60", 0, 0x10, "0"),
    ("FLOOR_SWITCH", "-160,0,-220", 0, 0x11, "MODSOLID_HOLD"),
    ("GATE", "-160,0,-330", 0, 0x11, "MODSOLID_INVERT"),
    ("HEAVY_SWITCH", "-300,0,-220", 0, 0x13, "0"),
    ("CRYSTAL", "130,0,-240", 0, 0x12, "0"),
    ("GATE", "130,0,-380", 0, 0x12, "0"),
    ("WALL", "-120,0,-480", 0, 0, "0"),
    ("CHAMBER", "-600,0,-560", 0, 0, "0"),
    ("BLOCK", "-380,0,320", 0, 0, "0"),
    # Floating, its bottom 110 up: Link's head bumps it from below in a jump (Link's contacts: a BUMP on a solid)
    ("BLOCK", "-520,110,320", 0, 0, "0"),
    # The school's screen (collision only, nothing drawn: 400 wide), turned to run north-south by the field's west wall,
    # clear of the gallery's walks, the runner's (140 east of it) and the crates' lines (south of its end)
    ("SCHOOL_SCREEN", "-700,0,360", 90, 0, "0"),
)
# The solid budget refused on purpose (solid-budget-measured): a piece of 64 polygons placed nine times in the Trial
# Field's south-east corner, only in the final hours (no other step of the trial is there then): 9 x 64 is past the
# scene's 544 less the kit's margins, so the kit refuses the pieces past the budget (the play test's step for it)
TRIAL_HEAVY = "TRIAL_HEAVY"
TRIAL_HEAVY_SPOTS = tuple(f"{x},0,{z}" for x in (420, 540, 660) for z in (380, 500, 620))
TRIAL_HEAVY_ABOUT = "The trial's heavy piece {} of nine, in the final hours: the solid budget refused on purpose"
TRIAL_HEAVY_SHAPE = (
    "    # 64 polygons (the most a piece has): a slab 60 across and 2 thick, its top and its bottom each a grid of\n"
    "    # 4 x 4 squares\n"
    "    cells = [(x, z) for x in range(-300, 300, 150) for z in range(-300, 300, 150)]\n"
    "    faces = [rect(\"y\", 20, (x, x + 150), (z, z + 150), 1) for x, z in cells] + \\\n"
    "        [rect(\"y\", 0, (x, x + 150), (z, z + 150), -1) for x, z in cells]\n"
    "    return solid(faces, STONE, \"stone\")\n")
# The fill's proof piece (docs/how-it-works.md, "Pieces of other games: the fill"): a prop drawing a piece of Ocarina
# of Time's (new-actor --foreign: the Master Sword in its pedestal, from the piece oot_toki_objects), put into the
# Trial Field by a place line (its object the profile's, OBJECT_MOD_OOT_TOKI_OBJECTS) on the grass east of the middle
# between the ember strip and the pond, clear of the gallery, the pond and the statue. With the player's Ocarina of
# Time ROM the patcher fills it and it stands there; without it its object is refused and it never comes (the play
# test's trial steps for both: tools/playtest/mm.py's TRIAL_FOREIGN has these names)
TRIAL_FOREIGN = ("Obj_Trial_Oot", "oot_toki_objects", "SWORD_DL")
TRIAL_FOREIGN_SPOT = ("420,0,60", "0,0,0")
# Its ROM past 32 MiB (the brief's 40 MiB ROM, tested): a data file of the trial's own, zeros, uncompressed, last of
# spec/mod_static.inc, so the mod's scenes and objects after it (the proof piece's hole among them) lie past 32 MiB
# (tools/mod_memory.py's TRIAL_ROM_PAD bytes: more than the room a build leaves under 32 MiB); the play test's proof
# step fails when its hole isn't past there
TRIAL_ROM_PAD_FILE = "mod_trial_pad"
# What its stock gains, as docs/adding-things.md adds an item: one of the kit's (the journal: owning it changes nothing
# but the pause screen's page), its box written by new-text, its icon on the counter
TRIAL_SHOP_ITEM = ("ITEM_MOD_JOURNAL", 10, "JOURNAL", "The journal: 10 Rupees.")
# Its door: in South Clock Town, near where Link comes out of the Clock Tower (the spawn a new file starts at)
TRIAL_DOOR_SCENE = "SCENE_CLOCKTOWER"
TRIAL_DOOR_SPAWN = 0
TRIAL_DOOR_PLACE = "South Clock Town, in front of the Clock Tower's door"
# The trial's dungeon: its description (tools/trial/), over what new-scene --rooms 4 --dungeon starts
TRIAL_DUNGEON = MOD / "tools/trial/mod_trial_dungeon.py"
# Its field: the same, over what new-scene --outdoor --region CLOCK_TOWN starts
TRIAL_FIELD = MOD / "tools/trial/mod_trial_field.py"
# Its ocarina song (new-song): a warp to South Clock Town, taught by a person standing by the Trial Field's way in (the
# play test's trial route finds the song's line by its name, MOD_SONG_TRIAL_AIR, and the teacher by its: both as
# tools/playtest/mm.py's TRIAL_SONG and TRIAL_TEACHER have them). Its notes are the first of these the mod's own songs
# leave it (tools/check_songs.py: never another line's, inside or out); the route reads them from its line
TRIAL_SONG, TRIAL_SONG_TITLE = "trial_air", "Trial's Air"
TRIAL_SONG_NOTES = ("A^<A^<", "<A<A<A", "^vA^vA", "v>v>v>", ">^>^>^", "A<vA<v", "<v^<v^", "^A>^A>", "vv^^AA",
                    "<<AA^^", ">>^^<<", "A^v<>A^v")
TRIAL_SONG_TO = "SOUTH_CLOCK_TOWN,0"
TRIAL_TEACHER, TRIAL_TEACHER_POS = "En_Trial_Bard", "-120,0,560"
# Its quest and its minigame (6.10): a runner in the field (its description places him) whose run to a mark against the
# HUD's timer is the quest's one step
TRIAL_QUEST = "TRIAL_RUN"
TRIAL_GAME = "En_Trial_Runner"
# Its two bosses, each the template as new-actor writes it (trial-boss-templates): the field's (--kind boss), brought in
# by the Song of Storms played in the Trial Field (its encounter line's MODBOSS_ENC_SONG: never there on the trial's
# other steps in the field, whose walks would start its fight and whose memory it would share), on the ground at its
# spot facing the way in, until it's beaten this cycle; and the room's (--kind room_boss), in the dungeon's boss room
# (room 5, behind a shutter in the side chamber's north wall barred until the room's cleared) each time Link comes into
# it, at its spot facing the shutter. (x, y, z), yaw in binary angle
# The dash kit's trial (src/kit/mod_link_dash.inc.c): a prop of new-actor's that dashes Link who stands on it (its
# ANIMATION hold, ModLinkDash_Try) TRIAL_DASH_LENGTH the way it faces over TRIAL_DASH_FRAMES frames; its pads in the
# Trial Field (where, its yaw in degrees, its line's about): one that arrives, on the grass south of the ember strip
# clear of the statue, and one into the pond's deep water, refused (MODLINK_DASH_NO_GROUND)
TRIAL_DASH = "En_Trial_Dash"
TRIAL_DASH_LENGTH, TRIAL_DASH_FRAMES = 300, 8
TRIAL_DASH_PADS = (("500,0,600", 270, "The trial's dash pad: a dash west over the grass"),
                   ("60,0,-300", 90, "The trial's dash pad: a dash east into the pond, refused"))
TRIAL_BOSS, TRIAL_ROOM_BOSS = "Boss_Trial", "Boss_Trial_Room"
TRIAL_BOSS_SPOT = ((-250, 0, -350), 0)
TRIAL_BOSS_ROOM, TRIAL_ROOM_BOSS_SPOT = 5, ((-500, 0, -580), 0)
# Its sounds (6.8): its bell, an instrument of the mod's own soundfont; its chime, a voice on it the event plays in place
# of the game's chime (the chime's sound over new-sfx's stand-in); a sound on the enemy bank's font, which has the gap
TRIAL_CHIME = MOD / "tools/trial/trial_chime.py"
TRIAL_EVENT_CHIME = ("Audio_PlaySfx(NA_SE_SY_CORRECT_CHIME);", "Audio_PlaySfx(NA_SE_MOD_TRIAL_CHIME);")


def trial_door_spot(decomp, scenekit):
    """(room, pos, yaw in degrees, where in words) of the trial's door: on open, flat ground a few steps in front of
    where Link comes out of the Clock Tower in South Clock Town, facing him (scenekit.door_spot), read from the user's
    ROM (decomp/extracted; numbers only, never copied anywhere but the door's line). Without it (check.sh), a stand-in
    place"""
    base = scenekit.baserom(decomp)
    if base is None:
        return 0, (0, 0, 0), 0, "a stand-in place (no extracted ROM: the door's line is only checked, never built)"
    data = scenekit.read_scene(base, scenekit.scenes(decomp)[TRIAL_DOOR_SCENE][1])
    spawn, room = scenekit.spawn_of(data, 0, TRIAL_DOOR_SPAWN)
    if spawn is None or data["collision"] is None:
        die(f"{TRIAL_DOOR_SCENE}: no spawn {TRIAL_DOOR_SPAWN} or no collision in your ROM's scene file")
    found = scenekit.door_spot(data, spawn)
    if found is None:
        die(f"{TRIAL_DOOR_SCENE}: no open, flat ground found near spawn {TRIAL_DOOR_SPAWN} for the trial's door")
    (x, y, z), yaw, dist, side = found
    hand = "right" if side > 0 else "left"
    where = (f"{TRIAL_DOOR_PLACE}: about {dist} units ({dist // 40} steps) ahead of where Link comes out of the Clock "
             f"Tower, {abs(side)} to his {hand}, facing him (at {x}, {y}, {z})")
    return room, (x, y, z), yaw, where


# The trial's threshold (mod-exits-low-index): a walk-in loading zone into the Trial Hall in South Clock Town, on open
# ground away from the trial's door and the arrival's spot (trial_threshold_spot), facing the door, Link coming back
# beside it, this far toward the door from its middle, facing on (a threshold is 60 deep)
TRIAL_THRESHOLD_BACK = 90


def trial_threshold_spot(decomp, scenekit, door, door_yaw, avoid):
    """(pad's pos, its yaw in degrees, the spot Link comes back to, where in words) of the trial's threshold, read from
    the user's ROM: the nearest open, level ground to where Link comes out of the Clock Tower (a grid of 30) with the
    pad's footprint and a step round it flat, dry, no exit and at his height, no wall within 60, 80 from every actor,
    door and spawn of the scene's lists and 200 from the trial's door, the places `avoid` ((x, z) each) and his spawn;
    facing the trial's door, the spot he comes back to TRIAL_THRESHOLD_BACK toward it (scenekit.arrive_errors' fine).
    Without the ROM, a stand-in"""
    base = scenekit.baserom(decomp)
    if base is None:
        return (0, 0, 120), 0, (0, 0, 120 + TRIAL_THRESHOLD_BACK), "at a stand-in spot (no extracted ROM)"
    import math  # noqa: E402
    data = scenekit.read_scene(base, scenekit.scenes(decomp)[TRIAL_DOOR_SCENE][1])
    col = data["collision"]
    spawn, _ = scenekit.spawn_of(data, 0, TRIAL_DOOR_SPAWN)
    sx, sy, sz = spawn["pos"]
    taken = [(e["pos"][0], e["pos"][2]) for info in data["layers"].values() for e in info["spawns"] + info["transitions"]]
    taken += [(a["pos"][0], a["pos"][2]) for room in data["rooms"] for info in room.values() for a in info["actors"]]
    far = [(door[0], door[2]), (sx, sz)] + list(avoid)

    def level(x, z):
        y = scenekit.door_floor(col, x, z, sy, 10, plain=True)
        return y is not None and abs(y - sy) <= 2

    grid = sorted(((math.hypot(gx, gz), sx + gx, sz + gz) for gx in range(-1500, 1501, 30)
                   for gz in range(-1500, 1501, 30)))
    for _, x, z in grid:
        if not all(level(x + dx, z + dz) for dx in (-60, 0, 60) for dz in (-60, 0, 60)) or \
                col.walls_near(x, z, 60, sy + 10, sy + 140) or \
                any(math.hypot(px - x, pz - z) < 80 for px, pz in taken) or \
                any(math.hypot(px - x, pz - z) < 200 for px, pz in far):
            continue
        face = math.atan2(door[0] - x, door[2] - z)
        back = (round(x + math.sin(face) * TRIAL_THRESHOLD_BACK), sy,
                round(z + math.cos(face) * TRIAL_THRESHOLD_BACK))
        if scenekit.arrive_errors(data, back, 0):
            continue
        yaw = round(math.degrees(face)) % 360
        return (x, sy, z), yaw, back, (f"at ({x}, {sy}, {z}), {round(math.hypot(x - sx, z - sz))} from where Link "
                                       f"comes out of the Clock Tower, facing the trial's door, Link coming back at "
                                       f"{back}")
    die(f"{TRIAL_DOOR_SCENE}: no open, level ground found for the trial's threshold")


# The trial dungeon's exit to South Clock Town (its east passage: tools/trial/mod_trial_dungeon.py's exit 4, index 3),
# whose place line lands Link at a spot of its own (MODPLACE_ARRIVE)
TRIAL_ARRIVE_EXIT = 3
TRIAL_ARRIVE_TO = "SOUTH_CLOCK_TOWN"


def trial_arrive_spot(decomp, scenekit, door, door_yaw):
    """(pos, yaw in degrees, where in words) of the spot the trial dungeon's ARRIVE exit lands Link: open, flat ground a
    few steps from the trial's door, facing it (scenekit.arrive_spot), read from the user's ROM. Without it, a stand-in"""
    base = scenekit.baserom(decomp)
    if base is None:
        return (0, 0, 0), 0, "at a stand-in spot (no extracted ROM: the line is only checked, never built)"
    data = scenekit.read_scene(base, scenekit.scenes(decomp)[TRIAL_DOOR_SCENE][1])
    found = scenekit.arrive_spot(data, (*door, door_yaw))
    if found is None:
        die(f"{TRIAL_DOOR_SCENE}: no open, flat ground found near the trial's door for its ARRIVE exit")
    (x, y, z), yaw = found
    return (x, y, z), yaw, f"at ({x}, {y}, {z}) facing the trial's door ({yaw} degrees)"


def trial_song_notes(decomp):
    """The trial's song's notes: the first of TRIAL_SONG_NOTES that's no song of the game's or of the mod's own lines,
    inside or out, as tools/check_songs.py checks a line; None when there's none, or no line left (MOD_SONG_MAX)"""
    check_songs, _ = song_tools()
    lines, errors = check_songs.song_lines(SONGS)
    if errors:
        die("; ".join(errors))
    if len(lines) >= SONG_MAX:
        return None
    taken = dict(check_songs.game_songs(decomp))
    # (Only the ocarina's lines: one on another instrument is heard only in its own free play)
    taken.update({line["song"]: line["notes"].strip('"') for _, line in lines if line["instrument"] == SONG_OCARINA})
    return next((notes for notes in TRIAL_SONG_NOTES if not check_songs.clashes(notes, taken)), None)


def trial_shop_item(decomp):
    """The trial's shopkeeper's stock gains one of the mod's items, as docs/adding-things.md adds an item: a line after
    the template's last (its price, its box, its icon on the counter), and its box written by new-text with the shop's
    three choices"""
    item, price, text, words = TRIAL_SHOP_ITEM
    values = actor_values(TRIAL_SHOP, "", "npc", "", "")
    ovl = MOD / "src/overlays/actors" / f"ovl_{TRIAL_SHOP}"
    source = ovl / (values["FILE"] + ".c")
    code = source.read_text()
    last = re.search(r"^    \{ GI_HEART_PIECE, .*\},\n", code, re.M)
    if not last:
        die(f"{rel(source)}: can't find its stock's last line (the template's piece of heart)")
    line = (f"    // The trial's own: one of the mod's items (its icon on the counter; Link can't carry a second)\n"
            f"    {{ {item}, {price}, MOD_{values['UPPER']}_TEXT_{text}, MODSHOP_NONE, MODSHOP_NONE, 0, GID_NONE }},\n")
    source.write_text(code[:last.end()] + line + code[last.end():])
    out = run_tool(MOD / "tools/kit.py", "new-text", f"MOD_{values['UPPER']}_TEXT_{text}", words, "--choices",
                   *SHOP_CHOICES, "--header", rel(ovl / (values["FILE"] + ".h")), "--about",
                   "The trial's shopkeeper: the mod's item's box", "--decomp", decomp)
    print("  " + out.split("Left to do by hand:")[0].strip().replace("\n", "\n  "))


def setup(decomp):
    """scripts/setup.sh: the decomp's vanilla files as the patch has them and the mod's files copied in"""
    out = subprocess.run([str(MOD / "scripts/setup.sh"), str(decomp)], capture_output=True, text=True)
    if out.returncode != 0:
        die(f"scripts/setup.sh failed:\n{out.stdout}{out.stderr}")


def trial_models(kit):
    """The trial's models (6.6): files of its own (tools/trial/trial_models.py: never the ROM's), put where a user puts
    theirs and imported with the kit's commands: a crate a prop draws as its own model, and a statue that is an object
    of the mod's own. The Trial Field places both (tools/trial/mod_trial_field.py)"""
    sys.path.insert(0, str(MOD / "tools/trial"))
    import trial_models as models  # noqa: E402

    print("trial: its models (tools/trial/trial_models.py): a crate drawn by a prop of its own, and a statue that is an "
          "object of the mod's own")
    models.write_all(MODEL_FILES)
    kit("new-model", models.CRATE, "--from", f"assets/models/{models.CRATE}/{models.CRATE}.obj", "--about",
        "The trial's crate: an OBJ with its MTL, a texture and a collision box")
    kit("new-actor", "Obj_Trial_Crate", "--kind", "prop", "--model", models.CRATE, "--about",
        "The trial's crate, its model imported into its overlay")
    kit("new-model", models.STATUE, "--from", f"assets/models/{models.STATUE}/{models.STATUE}.glb", "--object",
        "--about", "The trial's statue: a glTF of nodes, vertex colours, a cut-out texture and a see-through gem")
    kit("new-actor", "Obj_Trial_Statue", "--kind", "prop", "--object", models.STATUE, "--about",
        "The trial's statue, an object of the mod's own")


def trial_skeletons(kit):
    """The trial's skeletons (6.7): a flower made in "Blender" (tools/trial/trial_skeletons.py's glTF: an armature, a
    skinned mesh, two animations; never the ROM's) put where a user puts theirs and imported as an object of the
    mod's own, and a wooden puppet built in Python (new-model --rig, the template's own rig), each animated by a prop
    of its own (new-actor --skeleton). The Trial Field places both (tools/trial/mod_trial_field.py)"""
    sys.path.insert(0, str(MOD / "tools/trial"))
    import trial_skeletons as skeletons  # noqa: E402

    print("trial: its skeletons: a flower with an armature (an object of the mod's own) and a puppet built in Python, "
          "each animated by a prop of its own")
    skeletons.write_all(MODEL_FILES)
    kit("new-model", skeletons.FLOWER, "--from", f"assets/models/{skeletons.FLOWER}/{skeletons.FLOWER}.glb", "--object",
        "--about", "The trial's flower: a glTF armature, a skinned mesh and two animations")
    # Its Nod plays once: marked so in its description (new-model makes every animation loop), as a user would, and
    # imported again
    description = MODELS / f"{skeletons.FLOWER}.py"
    text = description.read_text()
    if '"Nod": Anim(loop=True),' not in text:
        die(f"{rel(description)}: no \"Nod\": Anim(loop=True) to mark as played once")
    description.write_text(text.replace('"Nod": Anim(loop=True),', '"Nod": Anim(loop=False),'))
    segment = f"object_mod_{skeletons.FLOWER}"
    folder = MOD / "src/objects" / segment
    print("  " + run_tool(IMPORTER, skeletons.FLOWER, folder / f"{segment}.c"))
    print("  " + run_tool(IMPORTER, "--header", skeletons.FLOWER, folder / f"{segment}.h"))
    kit("new-actor", TRIAL_FLOWER, "--kind", "prop", "--skeleton", skeletons.FLOWER, "--about",
        "The trial's flower, a skeleton in an object of the mod's own")
    kit("new-model", TRIAL_PUPPET_MODEL, "--rig", "--about", "The trial's puppet: a rig built in Python")
    kit("new-actor", TRIAL_PUPPET, "--kind", "prop", "--skeleton", TRIAL_PUPPET_MODEL, "--about",
        "The trial's puppet, a rig's skeleton in its own overlay")
    kit("new-actor", TRIAL_BODY, "--kind", "prop", "--body", KIT_BODY, "--about",
        "The trial's cow, a body of the game's own (its skeleton named by symbol)")


def trial(args):
    """Writes the trial into this checkout with the kit's own commands, each as a user would run it"""
    scenekit = scene_tools()
    decomp = args.decomp
    if any(line["name"].startswith("mod_trial") for line in scenekit.mod_scene_lines(SCENES)):
        die("the trial is already written in this checkout (src/mod_scenes.def has its scenes)")
    if (MOD / ".git").exists() and not args.scratch:
        print("note: the trial writes into this checkout's own lists: only for a checkout that's built and thrown "
              "away (the CI build's trial_scene, or a copy: --scratch says it is one)")

    def kit(*words):
        # (The trial's things are thrown away with its checkout: none of them is the player's manual's)
        manual = ("--manual-by-kit", "trial") if words[0] in MANUAL_COMMANDS else ()
        out = run_tool(MOD / "tools/kit.py", *words, *manual, "--decomp", decomp)
        print("  " + out.split("Left to do by hand:")[0].strip().replace("\n", "\n  "))

    print(f"trial: the event {TRIAL_EVENT}")
    kit("new-actor", TRIAL_EVENT, "--kind", "event", "--about", "The trial's event: a chest appears once its switch is "
        "down")
    print(f"trial: the enemy {TRIAL_ENEMY}")
    kit("new-actor", TRIAL_ENEMY, "--kind", "enemy", "--about", "The trial's enemy: the template's, in the fight room")
    trial_models(kit)
    trial_skeletons(kit)
    print(f"trial: the person {TRIAL_PERSON}, as new-actor --kind npc writes one")
    kit("new-actor", TRIAL_PERSON, "--kind", "npc", "--about", "The trial's person")
    print(f"trial: the shopkeeper {TRIAL_SHOP}, as new-actor --kind npc --schedule --shop writes one, one of the mod's "
          "items added to its stock")
    kit("new-actor", TRIAL_SHOP, "--kind", "npc", "--schedule", "--shop", "--about", "The trial's shopkeeper")
    trial_shop_item(decomp)
    trial_wearer(kit)
    print(f"trial: the quest MOD_QUEST_{TRIAL_QUEST}, and its minigame {TRIAL_GAME}")
    # (In the last slot of each list if the mod has taken the rest: the mod's own have one fewer, --trial-slot)
    kit("new-quest", TRIAL_QUEST, "--title", "The Trial Run", "--steps", "The runner in the Trial Field dares you to "
        "reach his mark before the time runs out.", "--about", "The trial's quest: the runner's dare", "--trial-slot")
    kit("new-actor", TRIAL_GAME, "--kind", "minigame", "--quest", TRIAL_QUEST, "--about", "The trial's minigame: a run "
        "to a mark against the clock", "--trial-slot")
    trial_bosses(kit)
    print("trial: the template's scene, mod_trial_hall, as new-scene writes it")
    kit("new-scene", "trial_hall", "--title", "Trial Hall", "--about", "The trial build's hall: the template's scene")
    trial_hall_person(kit, scenekit)
    print("trial: its dungeon, mod_trial_dungeon, from tools/trial/mod_trial_dungeon.py")
    kit("new-scene", "trial_dungeon", "--title", "Trial Dungeon", "--rooms", "6", "--dungeon", "--region", "CLOCK_TOWN",
        "--about", "The trial build's dungeon")
    print("trial: its field, mod_trial_field, outdoors, from tools/trial/mod_trial_field.py")
    kit("new-scene", "trial_field", "--title", "Trial Field", "--outdoor", "--region", "CLOCK_TOWN", "--about",
        "The trial build's field")
    (MOD / scenekit.DESCRIPTIONS / "mod_trial_field.py").write_text(TRIAL_FIELD.read_text())
    kit("scene-files", "mod_trial_field")
    # (The dungeon's description leads into the field: written once the field is a line.) Its fight room's enemy kept
    # dead by a place flag names its row: a cycle row of its own first
    print("trial: a place flag for the fight room's enemy that a place flag keeps dead (a cycle row)")
    changes = Changes()
    place_row(changes, TRIAL_ENEMY, "The trial's enemy kept dead by a place flag", suffix="KILLED",
              what="killed this cycle (its fight room's west corner)")
    changes.apply()
    print("  " + run_tool(MOD / "tools/mod_flags.py", MOD / "src/mod_flags.h"))
    (MOD / scenekit.DESCRIPTIONS / "mod_trial_dungeon.py").write_text(TRIAL_DUNGEON.read_text())
    kit("scene-files", "mod_trial_dungeon")
    # The decomp needs the new scenes' entrance scenes and the event's actor for the door's line (the person's for
    # its own)
    setup(decomp)
    print("trial: its person in the Trial Hall, by a line of the scene additions table")
    kit("new-place", "add", "SCENE_MOD_TRIAL_HALL", "--room", "0", "--actor", f"ACTOR_{TRIAL_PERSON.upper()}", "--pos",
        TRIAL_PERSON_SPOT[0], "--rot", TRIAL_PERSON_SPOT[1], "--any-layer", "--about", "The trial's person, in the "
        "middle of its hall")
    print("trial: its shopkeeper in the Trial Hall, behind its counter (two stone blocks), by lines of the scene "
          "additions table")
    kit("new-place", "add", "SCENE_MOD_TRIAL_HALL", "--room", "0", "--actor", f"ACTOR_{TRIAL_SHOP.upper()}", "--pos",
        TRIAL_SHOP_SPOT[0], "--rot", TRIAL_SHOP_SPOT[1], "--any-layer", "--about", "The trial's shopkeeper, behind its "
        "counter")
    print("trial: its wearer in the Trial Hall, by a line of the scene additions table")
    kit("new-place", "add", "SCENE_MOD_TRIAL_HALL", "--room", "0", "--actor", f"ACTOR_{TRIAL_WEARER.upper()}", "--pos",
        TRIAL_WEARER_SPOT[0], "--rot", TRIAL_WEARER_SPOT[1], "--any-layer", "--about", "The trial's wearer, by the "
        "hall's way in")
    print("trial: the gold leaf's pot, grass, green rupee, recovery heart and small magic jar in the Trial Hall, by "
          "lines of the scene additions table")
    for actor, (pos, params), what in (("ACTOR_OBJ_TSUBO", TRIAL_GOLD_POT, "pot that drops nothing"),
                                       ("ACTOR_EN_KUSA", TRIAL_GOLD_GRASS, "tuft of grass that drops nothing"),
                                       ("ACTOR_EN_ITEM00", TRIAL_GOLD_RUPEE, "green rupee"),
                                       ("ACTOR_EN_ITEM00", TRIAL_GOLD_HEART, "recovery heart"),
                                       ("ACTOR_EN_ITEM00", TRIAL_GOLD_JAR, "small magic jar")):
        obj = TRIAL_GOLD_OBJECTS.get(actor)
        kit("new-place", "add", "SCENE_MOD_TRIAL_HALL", "--room", "0", "--actor", actor, "--params", params,
            *(("--object", obj) if obj else ()), "--pos", pos, "--rot", "0,0,0", "--any-layer", "--about",
            f"A {what} for the gold leaf, in the hall's west half")
    for pos in TRIAL_SHOP_COUNTER:
        kit("new-place", "add", "SCENE_MOD_TRIAL_HALL", "--room", "0", "--actor", "ACTOR_OBJ_MOD_SOLID", "--params",
            "MODSOLID_PARAMS(MOD_SOLID_BLOCK, 0, 0)", "--pos", pos, "--rot", "0,0,0", "--any-layer", "--about",
            "The trial shopkeeper's counter, a stone block of the kit's sunk into the floor")
    print("trial: a stone block in its dungeon's puzzle room, by a place line that needs the event's place flag")
    kit("new-place", "add", "SCENE_MOD_TRIAL_DUNGEON", "--room", "1", "--actor", "ACTOR_OBJ_MOD_SOLID", "--params",
        "MODSOLID_PARAMS(MOD_SOLID_BLOCK, 0, 0)", "--pos", TRIAL_EVENT_BLOCK, "--rot", "0,0,0", "--about",
        TRIAL_EVENT_BLOCK_ABOUT)
    trial_place_need(TRIAL_EVENT_BLOCK_ABOUT, f"MOD_PLACE_FLAG_{TRIAL_EVENT.upper()}_DONE")
    trial_heavy(kit)
    trial_place_kinds(kit)
    trial_drop(kit)
    trial_gallery(kit)
    trial_paddle(kit)
    trial_chain(kit)
    trial_dash(kit, decomp)
    trial_foreign(kit, decomp)
    # The door's spot and the arrival's are read from the user's ROM: in the decomp's extracted ROM, or --rom-from's
    # (check.sh's trial copy is a clone of the decomp, which git leaves without extracted/)
    rom = args.rom_from or decomp
    room, pos, yaw, where = trial_door_spot(rom, scenekit)
    print(f"trial: its door, {where}")
    kit("new-place", "door", TRIAL_DOOR_SCENE, "--room", str(room), "--pos", ",".join(str(v) for v in pos), "--rot",
        f"0,{yaw},0", "--to", "MOD_TRIAL_DUNGEON,0", "--any-layer", "--about", "The trial build's door into its "
        "dungeon")
    arrive, face, where = trial_arrive_spot(rom, scenekit, pos, yaw)
    print(f"trial: its dungeon's exit to {TRIAL_DOOR_PLACE.split(',')[0]} lands Link {where}")
    kit("new-place", "exit", "SCENE_MOD_TRIAL_DUNGEON", "--exit", str(TRIAL_ARRIVE_EXIT), "--to",
        f"{TRIAL_ARRIVE_TO},0", "--arrive", ",".join(str(v) for v in arrive), "--arrive-yaw", str(face),
        "--any-layer", "--about", "The trial dungeon's east passage, landing Link at a spot of its own")
    # A threshold into the Trial Hall (a new exit, 0x12: its EXIT line first, which its ADD's check asks for)
    pad, pad_yaw, back, where = trial_threshold_spot(rom, scenekit, pos, yaw, [(arrive[0], arrive[2])])
    print(f"trial: a threshold into its hall in {TRIAL_DOOR_PLACE.split(',')[0]}, {where}")
    kit("new-place", "exit", TRIAL_DOOR_SCENE, "--new", "--to", "MOD_TRIAL_HALL,0", "--pos",
        ",".join(str(v) for v in back), "--rot", f"0,{pad_yaw},0", "--any-layer", "--about",
        "The trial's threshold's new exit, into its hall, Link coming back beside it")
    kit("new-place", "add", TRIAL_DOOR_SCENE, "--room", str(room), "--actor", "ACTOR_OBJ_MOD_SOLID", "--params",
        "MODSOLID_PARAMS(MOD_SOLID_THRESHOLD, 0, 0)", "--pos", ",".join(str(v) for v in pad), "--rot",
        f"0,{pad_yaw},0", "--any-layer", "--about", "The trial's threshold, a walk-in loading zone into its hall")
    notes = trial_song_notes(decomp)
    if notes:
        print(f"trial: its ocarina song, the {TRIAL_SONG_TITLE} ({notes}), and its teacher in the Trial Field")
        kit("new-song", TRIAL_SONG, "--notes", notes, "--does", "warp", "--to", TRIAL_SONG_TO, "--fight", "allowed",
            "--title", TRIAL_SONG_TITLE, "--teacher", TRIAL_TEACHER, "--about", "The trial build's song")
        # (The teacher's source in the decomp, for its place line's object)
        setup(decomp)
        kit("new-place", "add", "SCENE_MOD_TRIAL_FIELD", "--room", "0", "--actor", f"ACTOR_{TRIAL_TEACHER.upper()}",
            "--pos", TRIAL_TEACHER_POS, "--rot", "0,0,0", "--any-layer", "--about", "The trial song's teacher, by "
            "the field's way in")
    else:
        print(f"trial: no ocarina song: src/mod_songs.def has its {SONG_MAX} songs (MOD_SONG_MAX), or the mod's own "
              f"songs clash with every one of the trial's melodies ({', '.join(TRIAL_SONG_NOTES)}): the trial goes "
              "without its song and its teacher, and the play test's step for it is skipped")
    setup(decomp)
    trial_game_person(kit, decomp)
    setup(decomp)
    trial_sounds(kit, decomp)
    summary = [
        "## A trial build",
        "",
        "This is a **test build** with a trial scene of the mod's own, never the shipped game. Its door: "
        f"**{where}**.",
        "",
        "- **Trial Dungeon** (six rooms, each its own camera and colour; its title card as you come in):",
        "  - **Entry** (stone): you walk in from its south doorway, whose dark passage takes you back out of the "
        "door. A corridor north goes through a **dark loading hall** into the puzzle room; a **wooden door** in the "
        "west wall opens into the side chamber.",
        "  - **Puzzle** (green): step on the **floor switch** in the middle. The **gate** against the north wall "
        "rises, and a short **cutscene** shows a **chest** appearing by the west wall (a red rupee). Behind the gate "
        "is a **shutter**. Once it's solved, the room has a **stone block** in its south-east corner the next time "
        "you come in (a place line that needs the event's place flag); the **Song of Time** clears both. A second "
        "**shutter** in its east wall stays barred until the floor switch is down, then opens into a small **niche**.",
        "  - **Fight** (red, another camera): through the shutter, **three Keese** and the **trial's enemy** (the "
        "template's, `tools/kit.py new-actor --kind enemy`: a flame that notices you, closes in, warns of its bite "
        "with a ring of flames and bites; four sword blows, stunned by a nut, burnt by a fire arrow, frozen by an ice "
        "arrow; it dies in a puff with the finishing blow's flash, drops rupees, and stays dead for the cycle). The "
        "template's enemy three more times: one in the far right corner (the developer kit's), one by the shutter's "
        "right side facing the east wall that only the **Lens of Truth** shows (its params' own first bit), and one in "
        "the far left corner facing the west wall kept dead by a **place flag** of the trial's (a cycle row). The "
        "shutter bars behind you until they're all dead, then opens (and stays open: the room is cleared).",
        "  - **Side chamber** (blue): a shallow **pool** (water), a passage west whose dark end takes you to the "
        "**Trial Hall**, and a passage south whose dark end takes you to the **Trial Field**.",
        "  - **Boss room** (purple): through a **shutter** in the side chamber's north wall, the **trial's room boss** "
        "(the template's, `tools/kit.py new-actor --kind room_boss`: a green flame). Walk in: the shutter bars behind "
        "you (a curtain of flames on it), its intro and the mini-boss theme; it chases you and sends **Keese** at you "
        "(its adds: up to three at once). Beaten (16 health), its Keese go up in smoke, it dies in its cutscene, the "
        "fanfare plays, the room is **cleared** (the shutter opens, a **chest** rises with a purple rupee), and a "
        "**heart container** (the first time ever) and a **blue warp** out come. Back later in the cycle: no fight, "
        "only what it still owes.",
        "  - On the pause screen's map, Link's face is on **Clock Town** (its region).",
        "- **Trial Hall** (the scene a new scene starts as, `tools/kit.py new-scene`): one stone hall with its title "
        "card. Its dark passage takes you back out of the trial's door in South Clock Town. It has no region: no face "
        "on the pause screen's map.",
        "  - **A person** in the middle of it (a villager in blue, `tools/kit.py new-actor --kind npc` as it comes): it "
        "turns to you as you come near, follows you with its eyes and blinks. Talk to it (**A**): \"Hello!\" "
        "with three answers. **Got a gift for me?** hands you a **red rupee**, held up with its fanfare (once a "
        "cycle: ask again and it's given all it had). **Look at this!** asks to see something: the C buttons light up, "
        "press one (a mask is only looked at; a bottle's content it would keep), or B for nothing. **Just saying hi** "
        "ends it. Target it and press **C-up**: Tatl's hint on it.",
        "  - **The bean seller** in the hall's east half (a person of the game's, an entry of the hall's own list): "
        "talk to him (**A**) and a **voice** of the mod's speaks for him first (`tools/kit.py new-voice --then-theirs`: "
        "its box once a cycle), then his own talk (beans for 10 Rupees). With the hall's switch flag 0x22 set (the play "
        "test sets it), a **remake** of him stands in his place (`tools/kit.py new-actor --kind npc --remake "
        "ACTOR_EN_MS`: his body, size and flags, the template's talk) by a REPLACE line.",
        "  - The **Song of Time** isn't heard here: its box says so, and the cycle goes on (`tools/kit.py "
        "new-game-song --does refuse`). In the **Trial Field** it takes you to South Clock Town instead, the day "
        "kept (`--does warp`).",
        "  - **A wearer** by the way in, on your right as you come in (a flame, `tools/kit.py new-actor --kind prop "
        "--plain`): while it's drawn, Link wears a **marker on his head** (a sword's blade laid flat across it, "
        "`MOD_WEAR_HEAD_MARKER`), asked from its draw every frame (the wear kit's ask from an actor). The play test "
        "kills it while it asks, and the marker goes with it.",
        "  - **A shopkeeper** with hours (`new-actor --kind npc --schedule --shop` as it comes, one of the mod's items "
        "added to its stock), in the hall's **west half behind a counter** of two stone blocks. **From 6:00 to 12:00** "
        "it sells: talk to it across the counter (**A**), and it offers its items **one at a time**, each with "
        "**I'll buy it**, **Something else** and **No thanks**: a **Red Potion** (20 Rupees: an empty bottle needed, "
        "else \"you can't carry any more\"), **ten arrows** (10: a quiver with room), a **Piece of Heart** (50, sold "
        "**once ever**: then it's gone from the counter), and the mod's **flyer keys** (10: its icon on the "
        "counter; once you have them, \"you can't carry any more\"). Not enough Rupees: \"you haven't got enough\". "
        "What's on offer stands on the counter, turning, the one it's offering faster. **From 12:00 to 18:00** it "
        "walks: out from behind the counter to its left, then up the hall's east side (\"I'm closed now\" if you talk "
        "to it). "
        "**From 18:00 to midnight** it stands by the way in. **After midnight** it's gone (no talk, no lock-on) until "
        "the morning. The **Song of Double Time** (or the Inverted Song of Time, to watch it walk slowly) shows each.",
        "- **Trial Field** (outdoors, `new-scene --outdoor`): a walled square of grass under the **sky**, its light "
        "the game's through the **day** (dawn, day, dusk, night, the sun moving with the clock), a **pond** you can "
        "swim in with **flowing water**, a strip of **ember paving** that flows, and a stone whose top **glows** "
        "on and off. Its dark passage takes you back out of the trial's door. Link's face on the map: Clock Town.",
        "  - Two **imported models** (made by a script as Blender would: `tools/kit.py new-model`) stand on its grass "
        "south of the ember strip: a **wooden crate** (planks on every side) on the left as you come in, a prop drawing "
        "its own model, and on the right a **statue**, an object of the mod's own: a grey stone pedestal lighter at its "
        "top, a red banner with a gold ring on its front (its foot notched: you see through the notch), and a "
        "see-through blue gem floating over it. Both bob a little and turn to face you (the prop template's stand-in "
        "behaviour), and you walk through them (a prop has no collision).",
        "  - Two **skeletons** (the game's own skeletal animation, `tools/kit.py new-actor --skeleton`) stand straight "
        "ahead as you come in, either side of the middle, past the crate and the statue, just before the ember strip "
        "(about 450 units in): on the left a "
        "**wooden puppet** (a rig built in Python) that breathes and swings its arms and waves its right arm every few "
        "seconds; on the right a **flower** (made as in Blender: an armature and a skinned mesh, an object of the "
        "mod's own) whose stem sways and bends without cracks, its leaves flapping, nodding its petal head every few "
        "seconds. Both turn to face you, their heads first, and stop dead in a time stop.",
        "  - A piece of **Ocarina of Time** (`tools/kit.py new-actor --foreign`): east of the middle, between the "
        "ember strip and the pond, the **Master Sword in its pedestal**, drawn from your own Ocarina of Time ROM by the "
        "patcher. Without that ROM (the .bps alone, or a build without it) it isn't there at all. The trial's ROM is "
        "padded so that piece lies past 32 MiB (a 40 MiB ROM): it's loaded from there.",
        "  - A **blade rest** (the sword master's straw mat, `ovl_Obj_Blade_Rest`) west of that piece, and a **gossip "
        "stone** west of it. The mat is there only once the sword master has asked to see a blade stomped flat (his "
        "quest's third step): with your sword put away, stand beside it facing it and press **A** to lay the blade B swings on it; **B** "
        "takes it back. With the **charm** on, a held high jump onto the mat stomps the blade: the Gilded "
        "Sword is beaten into a gold leaf, the Great Fairy's Sword into a bubble wand, the Fierce Deity's sword (laid "
        "as him, stomped as Link) into a god's paddle; a Kokiri or Razor Sword is unharmed, the katana refuses (it throws "
        "you back), the Master Sword awakens. A low hop only rattles it. Hit the gossip stone with a flat blade to "
        "mend it.",
        "- **The runner** (in the Trial Field, on the grass west of the way in, a flame for now: "
        "`tools/kit.py new-actor --kind minigame`): talk to him and, as his box closes, the game's **timer** comes up "
        "on the HUD (30 seconds, counting down) with your **score** under it (the time left, in tenths). Run north "
        "across the ember strip to his **mark** (a green flame) before it runs out: a reward by score (50 rupees with "
        "20 seconds to spare, else 5), and the best score kept on the file. While **a time stop** has time stopped the "
        "timer stands still. No warp songs or vehicles while it's on.",
        "- **The quest log** (`tools/kit.py new-quest`): talking to the runner begins **The Trial Run** (the "
        "notebook's jingle and **QUEST LOG UPDATED** in the middle of the screen), and winning finishes it (again).",
        "- **The journal** (the mod's own, `ITEM_MOD_JOURNAL`, a stand-in icon: the sword master gives it as his "
        "quest begins): put it on a C button and press it: each quest under way, its step's message (A the next, B "
        "closes), or a box saying none is, Link standing still while it's open.",
    ]
    if notes:
        summary.append(
            f"- **The {TRIAL_SONG_TITLE}** (`tools/kit.py new-song`): its **teacher** (a pale flame) stands a few steps "
            "in from the Trial Field's way in. Talk to it: its text shows the notes "
            f"({', '.join(SONG_BUTTONS[n][1] for n in notes)}) while the **melody plays on the ocarina**, and the song "
            "is learned. Play it on the ocarina (C-Right) anywhere the Song of Soaring works: the **correct chime**, "
            "and a **white fade to South Clock Town**.")
    summary.append("- **The trial's field boss** (the template's, `tools/kit.py new-actor --kind boss`: a flame): play "
                   "the **Song of Storms** anywhere in the **Trial Field** and it comes, on the grass north-west of the "
                   "ember strip, facing the way in. Walk up to it and press **A** (or just walk onto its ground): its "
                   "intro, title card and the boss theme, a **wall of fire** round it, rain. It stalks you, stomps, "
                   "swipes, grabs and throws you, roars and leaps; past half its health it lobs firebombs (send them "
                   "back with the shield or sword), leaves the ground burning and drops rocks. Beaten (24 health), it "
                   "dies in slow motion and the music comes back; the song brings it no more this cycle.")
    summary.append("- **Springs** (the developer kit's): hold **A** where it would roll or do nothing and Link jumps "
                   "three times his height (a tap about once), bounces off what he comes down on, and takes no fall "
                   "damage. Two **dash pads** (flames) in the Trial Field: step onto the one on the grass south-east "
                   "and you're carried west; the one by the pond refuses to throw you into its deep water.")
    summary.append(f"- **The paddle's things** (the flat Fierce Deity's Sword's): with the Trial Field's switch flag "
                   f"0x{TRIAL_PADDLE_FLAG:02X} set, a **pot** and a **Cucco** on the grass in its south-east; with "
                   f"0x{TRIAL_PADDLE_SCRUB_FLAG:02X}, a **Mad Scrub** east of them, facing west; with "
                   f"0x{TRIAL_PADDLE_BOMB_FLAG:02X}, a **bomb** between them, its fuse lit. As the Fierce Deity "
                   "with his sword flat, a swing bats the pot into the sky (it breaks up there), the Cucco up and "
                   "back down, the scrub's nut straight back at it, and the bomb up to burst in the sky.")
    summary.append(f"- **The flash chain's enemies** (the awakened Master Sword's): with the Trial Field's switch flag "
                   f"0x{TRIAL_CHAIN_FLAG:02X} set, two **Chuchus** and the trial's enemy on the grass in its west half. "
                   "With the awakened sword drawn, charge a full spin near them and let go: Link blinks to each in "
                   "turn, slashing, and lands on his feet; a time stop stops the chain at once.")
    summary.append("- **Sounds of the mod's own:** the chime as the puzzle's chest appears is the trial's own sound "
                   "(`NA_SE_MOD_TRIAL_CHIME`, three notes rising on a bell), a voice on the mod's own soundfont's "
                   "instrument (`TRIAL_BELL`, a bell made by `tools/seqkit.py`), in place of the game's chime.")
    if args.summary:
        args.summary.parent.mkdir(parents=True, exist_ok=True)
        args.summary.write_text("\n".join(summary) + "\n")
    print("\n".join(summary))


def trial_dash(kit, decomp):
    """The dash kit's trial: TRIAL_DASH, new-actor's prop with its Idle made a pad (src/kit/mod_link_dash.inc.c), and its
    pads in the Trial Field (TRIAL_DASH_PADS)"""
    print(f"trial: the dash kit's pads, {TRIAL_DASH}, in its field")
    kit("new-actor", TRIAL_DASH, "--kind", "prop", "--plain", "--about",
        "The trial's dash pad: Link dashed the way it faces")
    ovl = MOD / "src/overlays/actors" / f"ovl_{TRIAL_DASH}"
    struct = TRIAL_DASH.replace("_", "")
    upper = TRIAL_DASH.upper()
    header = ovl / f"z_{TRIAL_DASH.lower()}.h"
    text = header.read_text()
    line = re.search(r"^    s16 stateTimer;.*\n", text, re.M)
    if line is None:
        die(f"{header}: no stateTimer field (tools/templates/actor.h.in changed: change trial_dash with it)")
    header.write_text(text[:line.end()] + f"    u8 phase;           // {upper}_*: its pad's state\n" +
                      text[line.end():])
    source = ovl / f"z_{TRIAL_DASH.lower()}.c"
    code = source.read_text()
    edits = (
        ('#include "mod_link.h"\n',
         '#include "mod_link.h"\n#include "mod_hold.h"\n// The dash kit (Link carried to a point, its checks first)\n'
         '#include "kit/mod_link_dash.inc.c"\n\n'
         f"#define {upper}_LENGTH {TRIAL_DASH_LENGTH}.0f // How far ahead it dashes him\n"
         f"#define {upper}_FRAMES {TRIAL_DASH_FRAMES}       // Over how many frames\n"
         f"#define {upper}_REACH 30.0f   // Link this near stands on it\n"
         f"#define {upper}_AWAY 60.0f    // And this far has left it\n"
         f"#define {upper}_WAIT 60       // Frames its hold may take to begin\n"
         f"#define {upper}_READY 0\n#define {upper}_ASKING 1\n#define {upper}_GOING 2\n#define {upper}_DONE 3\n"),
        ("    Collider_DestroyCylinder(play, &this->collider);\n",
         "    Collider_DestroyCylinder(play, &this->collider);\n    // Its dash and its hold, if they're still its own\n"
         "    ModLink_DashEnd(play, &this->actor);\n    ModHold_End(play, &this->actor);\n"),
        ("    CollisionCheck_SetOC(play, &play->colChkCtx, &this->collider.base);\n",
         "    // (No OC: Link stands on it)\n"),
    )
    for old, new in edits:
        if old not in code:
            die(f"{source}: no {old.strip()!r} (tools/templates/actor.c.in changed: change trial_dash with it)")
        code = code.replace(old, new, 1)
    start = code.find("/**\n * What it does while nothing else is going on\n */")
    end = code.find(f"void {struct}_Update(Actor* thisx, PlayState* play) {{", start)
    if start < 0 or end < 0:
        die(f"{source}: no Idle to make a pad (tools/templates/actor.c.in changed: change trial_dash with it)")
    idle = f"""/**
 * A pad: Link standing on it held (its ANIMATION hold: a time stop goes on with it) and dashed {upper}_LENGTH the way
 * it faces over {upper}_FRAMES frames (ModLinkDash_Try: its checks first), the hold ended as the dash arrives or is
 * refused; again once he's left it
 */
void {struct}_Idle({struct}* this, PlayState* play) {{
    Player* player = GET_PLAYER(play);
    ModLinkDash dash;
    f32 dist = Actor_WorldDistXZToActor(&this->actor, &player->actor);
    s32 result;

    this->stateTimer++;
    switch (this->phase) {{
        case {upper}_READY:
            if ((dist < {upper}_REACH) && ModHold_Begin(play, &this->actor, MOD_HOLD_ANIMATION)) {{
                this->phase = {upper}_ASKING;
                this->stateTimer = 0;
            }}
            break;

        case {upper}_ASKING:
            dash.to.x = this->actor.world.pos.x + Math_SinS(this->actor.shape.rot.y) * {upper}_LENGTH;
            dash.to.y = this->actor.world.pos.y;
            dash.to.z = this->actor.world.pos.z + Math_CosS(this->actor.shape.rot.y) * {upper}_LENGTH;
            dash.toward = NULL;
            dash.reach = 0.0f;
            dash.yaw = this->actor.shape.rot.y;
            dash.frames = {upper}_FRAMES;
            dash.flags = MODLINK_DASH_FACE_WAY;
            result = ModLinkDash_Try(play, &this->actor, &dash);
            if (result == MODLINK_DASH_GO) {{
                this->phase = {upper}_GOING;
            }} else if ((result != MODLINK_DASH_WAIT) || (this->stateTimer > {upper}_WAIT)) {{
                ModHold_End(play, &this->actor);
                this->phase = {upper}_DONE;
            }}
            break;

        case {upper}_GOING:
            if (!ModLink_Dashing(play, &this->actor)) {{
                ModHold_End(play, &this->actor);
                this->phase = {upper}_DONE;
            }}
            break;

        default:
            if (dist > {upper}_AWAY) {{
                this->phase = {upper}_READY;
            }}
            break;
    }}
}}

"""
    code = code[:start] + idle + code[end:]
    source.write_text(code)
    # (Its source in the decomp, for its place lines' object)
    setup(decomp)
    for pos, yaw, about in TRIAL_DASH_PADS:
        kit("new-place", "add", "SCENE_MOD_TRIAL_FIELD", "--room", "0", "--actor", f"ACTOR_{upper}", "--pos", pos,
            "--rot", f"0,{yaw},0", "--any-layer", "--about", about)


def trial_bosses(kit):
    """The trial's two bosses (trial-boss-templates), each the template as new-actor writes it, and its encounter line
    (new-actor's, off until it's given its place) given its place, as its next steps say a line's place is given by
    hand: the field's boss summoned by the Song of Storms in the Trial Field, the room's in the dungeon's boss room"""
    print(f"trial: its field boss {TRIAL_BOSS}, as new-actor --kind boss writes one, summoned by the Song of Storms in "
          "the Trial Field")
    kit("new-actor", TRIAL_BOSS, "--kind", "boss", "--about", "The trial's field boss: the boss template's")
    (x, y, z), yaw = TRIAL_BOSS_SPOT
    trial_encounter(f"ACTOR_{TRIAL_BOSS.upper()}", "The trial's field boss, summoned by the Song of Storms in the "
                    "Trial Field (never into another boss's fight), on the ground at its spot facing the way in, until "
                    "it's beaten this cycle",
                    "MODBOSS_ENC_SONG", "OCARINA_SONG_STORMS", "MODBOSS_ENC_NOT_IN_FIGHT", (x, y, z), yaw,
                    "SCENE_MOD_TRIAL_FIELD", "MODBOSSCOND_NOT_BEATEN", 0)
    print(f"trial: its room boss {TRIAL_ROOM_BOSS}, as new-actor --kind room_boss writes one, in its dungeon's room "
          f"{TRIAL_BOSS_ROOM}")
    kit("new-actor", TRIAL_ROOM_BOSS, "--kind", "room_boss", "--about", "The trial's room boss: the room boss "
        "template's")
    (x, y, z), yaw = TRIAL_ROOM_BOSS_SPOT
    trial_encounter(f"ACTOR_{TRIAL_ROOM_BOSS.upper()}", f"The trial's room boss, in the Trial Dungeon's boss room (room "
                    f"{TRIAL_BOSS_ROOM}) each time Link comes into it (beaten, only what it still owes), at its spot "
                    "facing the shutter", "MODBOSS_ENC_ON_ENTER", "0", "0", (x, y, z), yaw, "SCENE_MOD_TRIAL_DUNGEON",
                    "MODCOND_ROOM", TRIAL_BOSS_ROOM)


def trial_encounter(actor, about, when, song, flags, pos, yaw, scene, cond, room):
    """The encounter line new-actor wrote for `actor` (off until it's given its place) given it: when, its song, its
    flags, where (on the ground at `pos`, facing `yaw`), and its condition (its scene, its MODBOSSCOND_* and room)"""
    text = SPAWN.read_text()
    m = re.compile(r"(?:    //[^\n]*\n)*    \{ " + actor + r", 0, MODBOSS_ENC_OFF, .*?\}, 0 \},\n", re.S).search(text)
    if m is None:
        die(f"{rel(SPAWN)}: new-actor's encounter line for {actor} (off until it's given its place) isn't there")
    x, y, z = pos
    line = (f"    // {about}\n"
            f"    {{ {actor}, 0, {when}, MODBOSS_AT_GROUND, {song}, {flags},\n"
            f"      {{ {x:.1f}f, {y:.1f}f, {z:.1f}f }}, {yaw}, 0.0f,\n"
            f"      {{ {scene}, {cond}, 0, 0, 0, 0, 0, {{ MOD_FLAG_NONE, 0 }},\n"
            f"        {{ MOD_FLAG_NONE, 0 }}, {room}, 0, 0, 0, 0 }}, 0 }},\n")
    SPAWN.write_text(text[:m.start()] + line + text[m.end():])


def trial_heavy(kit):
    """The solid budget refused on purpose: a piece of 64 polygons (new-solid's stand-in shape made one, as a user
    makes it what it is), placed nine times in the Trial Field by place lines that hold only in the final hours"""
    print(f"trial: a solid piece of 64 polygons, MOD_SOLID_{TRIAL_HEAVY}, nine of it in the Trial Field in the final "
          "hours (the solid budget refused on purpose)")
    kit("new-solid", TRIAL_HEAVY, "--does", "still", "--about", "The trial's heavy piece, 64 polygons")
    text = SOLID_GEN.read_text()
    at = text.find(f"def {TRIAL_HEAVY.lower()}():")
    stub = '    return solid(box(-200, 200, 0, 400, -200, 200), STONE, "stone")\n'
    end = text.find(stub, at) if at >= 0 else -1
    if end < 0:
        die(f"{rel(SOLID_GEN)}: new-solid's stand-in for {TRIAL_HEAVY.lower()}() isn't there")
    SOLID_GEN.write_text(text[:end] + TRIAL_HEAVY_SHAPE + text[end + len(stub):])
    print("  " + run_tool(SOLID_GEN, SOLID_OUT))
    for i, pos in enumerate(TRIAL_HEAVY_SPOTS):
        about = TRIAL_HEAVY_ABOUT.format(i + 1)
        kit("new-place", "add", "SCENE_MOD_TRIAL_FIELD", "--room", "0", "--actor", "ACTOR_OBJ_MOD_SOLID", "--params",
            f"MODSOLID_PARAMS(MOD_SOLID_{TRIAL_HEAVY}, 0, 0)", "--pos", pos, "--rot", "0,0,0", "--any-layer",
            "--about", about)
        trial_place_cond(about, "MODCOND_FINAL_HOURS")


def trial_place_cond(about, cond):
    """The place line new-place wrote (by its about) held to a condition of ModCond's flags too (`cond`, a
    MODBOSSCOND_* beside what it has), as its next steps say a line's condition is given by hand"""
    text = PLACE.read_text()
    at = text.find(f"// {about}:")
    line = text.find("{ MODPLACE_", at) if at >= 0 else -1
    m = re.compile(r"\{ (SCENE_\w+), ([\w| ]+?), ").search(text, line) if line >= 0 else None
    if m is None or -1 < text.find("{ MODPLACE_", line + 1) < m.start():
        die(f"{rel(PLACE)}: the line '{about}' new-place wrote isn't there with its condition")
    flags = cond if m.group(2) == "0" else f"{m.group(2)} | {cond}"
    PLACE.write_text(text[:m.start(2)] + flags + text[m.end(2):])


def trial_place_kinds(kit):
    """The place lines' kinds (TRIAL_PLACE_*), each written by new-place as a user would and its flag test by hand"""
    print("trial: place lines of every kind in its dungeon (a skip, a replace, a Keese out of the enemies, a door's "
          "params, an exit sent elsewhere) and two crates in its field, one by day only")
    flag = f"0x{TRIAL_PLACE_SWITCH:02X}"
    dungeon = ("new-place", "SCENE_MOD_TRIAL_DUNGEON")
    about = "The trial's fight room's first Keese left out until its switch flag"
    kit(dungeon[0], "skip", dungeon[1], "--room", "2", "--actor", "ACTOR_EN_FIREFLY", "--pos", TRIAL_PLACE_SKIP,
        "--any-layer", "--about", about)
    trial_place_flags(about, unless=("MOD_FLAG_SWITCH", flag))
    kit(dungeon[0], "replace", dungeon[1], "--room", "2", "--actor", "ACTOR_EN_FIREFLY", "--pos",
        TRIAL_PLACE_REPLACE[0], "--new-actor", "ACTOR_OBJ_MOD_SOLID", "--params",
        "MODSOLID_PARAMS(MOD_SOLID_BLOCK, 0, 0)", "--new-pos", TRIAL_PLACE_REPLACE[1], "--any-layer", "--about",
        "The trial's fight room's second Keese made a stone block of the kit's in its far corner")
    kit(dungeon[0], "add", dungeon[1], "--room", "2", "--actor", "ACTOR_EN_FIREFLY", "--params", "2", "--pos",
        TRIAL_PLACE_NOT_ENEMY, "--rot", "0,0,0", "--flags", "NOT_ENEMY", "--off-ground", "--any-layer", "--about",
        "A Keese in the trial's fight room that isn't one of its enemies")
    kit(dungeon[0], "transition", dungeon[1], "--room", "0", "--actor", "ACTOR_EN_DOOR", "--pos", TRIAL_PLACE_DOOR[0],
        "--params", TRIAL_PLACE_DOOR[1], "--any-layer", "--about", "The trial dungeon's wooden door, its closed text "
        "another")
    about = "The trial dungeon's way to the Trial Hall sent to North Clock Town while its switch flag is set"
    kit(dungeon[0], "exit", dungeon[1], "--exit", str(TRIAL_PLACE_EXIT[0]), "--to", TRIAL_PLACE_EXIT[1],
        "--any-layer", "--about", about)
    trial_place_flags(about, need=("MOD_FLAG_SWITCH", flag))
    for pos, half in TRIAL_PLACE_CRATES:
        kit("new-place", "add", "SCENE_MOD_TRIAL_FIELD", "--room", "0", "--actor", "ACTOR_OBJ_KIBAKO", "--params",
            "0x8000", "--object", "OBJECT_KIBAKO", "--pos", pos, "--rot", "0,0,0", "--any-layer",
            *(("--half-days", half) if half else ()), "--about",
            "A crate in the Trial Field" + (" by day only" if half else "") + ", its object the line's")


def trial_rom_pad():
    """The trial's ROM past 32 MiB (TRIAL_ROM_PAD_FILE): its data file, zeros, written into src/static/ and last of
    spec/mod_static.inc, which spec/spec includes before the mod's scenes and objects"""
    import mod_memory  # noqa: PLC0415 - the ROM's numbers' home (TRIAL_ROM_PAD)

    pad = mod_memory.TRIAL_ROM_PAD
    name = TRIAL_ROM_PAD_FILE
    (MOD / "src/static" / f"{name}.c").write_text(
        f"/*\n * The trial build's pad (tools/kit.py trial, written into a checkout that's built and thrown away): 0x{pad:X} "
        "zero bytes in\n * the ROM, uncompressed, before the mod's scenes and objects, so the fill's proof piece's hole "
        "lies past\n * 32 MiB (tools/mod_memory.py's TRIAL_ROM_PAD). Nothing reads it.\n */\n\n"
        f'#include "ultra64.h"\n\nu64 gModTrialPad[0x{pad:X} / 8] = {{ 0 }};\n')
    spec = MOD / "spec/mod_static.inc"
    spec.write_text(spec.read_text().rstrip("\n") + "\n\n"
                    "// The trial build's pad (tools/kit.py trial): zeros, so the mod's scenes and objects after it lie "
                    "past 32 MiB,\n// the fill's proof piece's hole among them (src/static/mod_trial_pad.c)\n"
                    f'beginseg\n    name "{name}"\n    include "$(BUILD_DIR)/src/static/{name}.o"\nendseg\n')
    print(f"trial: its ROM past 32 MiB: {name}, 0x{pad:X} zero bytes before the mod's scenes and objects")


def trial_foreign(kit, decomp):
    """The fill's proof piece (TRIAL_FOREIGN): a prop drawing one of its display lists (new-actor --foreign), and its
    place line in the Trial Field, its object the profile's; and the pad that puts its hole past 32 MiB"""
    name, piece, root = TRIAL_FOREIGN
    if not re.search(rf"^DEFINE_FOREIGN\({piece},", (MOD / "src/mod_foreign.def").read_text(), re.M):
        print(f"trial: no piece of another game's in its field: src/mod_foreign.def has no {piece} (tools/kit.py "
              "new-foreign makes one)")
        return
    trial_rom_pad()
    print(f"trial: a piece of another game's in its field: {name} draws {root} of {piece} (filled by the patcher from "
          "your Ocarina of Time ROM, or never there)")
    kit("new-actor", name, "--kind", "prop", "--foreign", piece, "--root", root, "--about",
        "The trial's piece of Ocarina of Time: the Master Sword in its pedestal")
    # (Its source in the decomp, for its place line's object: the profile's)
    setup(decomp)
    kit("new-place", "add", "SCENE_MOD_TRIAL_FIELD", "--room", "0", "--actor", f"ACTOR_{name.upper()}", "--pos",
        TRIAL_FOREIGN_SPOT[0], "--rot", TRIAL_FOREIGN_SPOT[1], "--any-layer", "--about",
        "The trial's piece of Ocarina of Time, east of the field's middle")


def trial_gallery(kit):
    """The solids gallery (TRIAL_GALLERY): each piece a place line of new-place's in the Trial Field, needing the
    field's switch flag TRIAL_GALLERY_FLAG"""
    print(f"trial: a solids gallery in its field, every solid piece and its variants (while switch flag "
          f"0x{TRIAL_GALLERY_FLAG:02X} is set)")
    for i, (piece, pos, yaw, flag, variant) in enumerate(TRIAL_GALLERY):
        about = f"The trial's solids gallery, {i + 1} of {len(TRIAL_GALLERY)}: MOD_SOLID_{piece}"
        kit("new-place", "add", "SCENE_MOD_TRIAL_FIELD", "--room", "0", "--actor", "ACTOR_OBJ_MOD_SOLID", "--params",
            f"MODSOLID_PARAMS(MOD_SOLID_{piece}, 0x{flag:02X}, {variant})", "--pos", pos, "--rot", f"0,{yaw},0",
            *(("--off-ground",) if pos.split(",")[1] != "0" else ()), "--any-layer", "--about", about)
        trial_place_flags(about, need=("MOD_FLAG_SWITCH", f"0x{TRIAL_GALLERY_FLAG:02X}"))


def trial_paddle(kit):
    """The paddle's things (TRIAL_PADDLE_*): each a place line of new-place's in the Trial Field, needing its switch flag
    of the field's"""
    print(f"trial: the paddle's pot and Cucco in its field (while switch flag 0x{TRIAL_PADDLE_FLAG:02X} is set), its "
          f"Mad Scrub (while 0x{TRIAL_PADDLE_SCRUB_FLAG:02X} is) and its bomb (while "
          f"0x{TRIAL_PADDLE_BOMB_FLAG:02X} is)")
    for actor, (pos, params), yaw, flag, what in (
            ("ACTOR_OBJ_TSUBO", TRIAL_PADDLE_POT, 0, TRIAL_PADDLE_FLAG, "pot that drops nothing"),
            ("ACTOR_EN_NIW", TRIAL_PADDLE_CUCCO, 0, TRIAL_PADDLE_FLAG, "Cucco"),
            ("ACTOR_EN_DEKUNUTS", TRIAL_PADDLE_SCRUB, 270, TRIAL_PADDLE_SCRUB_FLAG, "Mad Scrub facing west"),
            ("ACTOR_EN_BOM", TRIAL_PADDLE_BOMB, 0, TRIAL_PADDLE_BOMB_FLAG, "bomb, its fuse lit")):
        about = f"A {what} for the paddle, in the field's south-east"
        kit("new-place", "add", "SCENE_MOD_TRIAL_FIELD", "--room", "0", "--actor", actor, "--params", params,
            *(("--object", "OBJECT_TSUBO") if actor == "ACTOR_OBJ_TSUBO" else ()), "--pos", pos, "--rot",
            f"0,{yaw},0", "--any-layer", "--about", about)
        trial_place_flags(about, need=("MOD_FLAG_SWITCH", f"0x{flag:02X}"))


def trial_chain(kit):
    """The flash chain's enemies (TRIAL_CHAIN_*): each a place line of new-place's in the Trial Field, needing its
    switch flag of the field's"""
    print(f"trial: the flash chain's two Chuchus and the trial's enemy in its field (while switch flag "
          f"0x{TRIAL_CHAIN_FLAG:02X} is set)")
    for i, (actor, (pos, params), obj, what) in enumerate(TRIAL_CHAIN_ENEMIES):
        about = f"The flash chain's {what} ({i + 1} of {len(TRIAL_CHAIN_ENEMIES)}), in the field's west half"
        kit("new-place", "add", "SCENE_MOD_TRIAL_FIELD", "--room", "0", "--actor", actor, "--params", params,
            *(("--object", obj) if obj else ()), "--pos", pos, "--rot", "0,0,0", "--any-layer", "--about", about)
        trial_place_flags(about, need=("MOD_FLAG_SWITCH", f"0x{TRIAL_CHAIN_FLAG:02X}"))


def trial_place_need(about, flag):
    """The place line new-place wrote (by its about) given its condition by hand, as its next steps say: a place flag
    needed (MOD_FLAG_SAVED), its first flag test (scripts/check.sh's trial copy checks the table with it)"""
    trial_place_flags(about, need=("MOD_FLAG_SAVED", flag))


def trial_place_flags(about, need=None, unless=None):
    """The place line new-place wrote (by its about) given its condition's flag tests by hand, as its next steps say:
    `need` a flag that must be set, `unless` one that mustn't, each (MOD_FLAG_*, its id)"""
    text = PLACE.read_text()
    at = text.find(f"// {about}:")
    line = text.find("{ MODPLACE_", at) if at >= 0 else -1
    none = "{ MOD_FLAG_NONE, 0 }, { MOD_FLAG_NONE, 0 }"
    end = text.find(none, line) if line >= 0 else -1
    if at < 0 or line < 0 or end < 0 or -1 < text.find("{ MODPLACE_", line + 1) < end:
        die(f"{rel(PLACE)}: the line '{about}' new-place wrote isn't there with its two flag tests unset")
    tests = [need or ("MOD_FLAG_NONE", 0), unless or ("MOD_FLAG_NONE", 0)]
    text = text[:end] + "".join(f"\n        {{ {kind}, {flag} }}," for kind, flag in tests) + \
        text[end + len(none) + 1:]
    PLACE.write_text(text)


def trial_hall_person(kit, scenekit):
    """The bean seller, an entry of the Trial Hall's own list: its description (new-scene's, the template's) given him
    and his object in its first room, as a user writes a Place, then its files written again"""
    print(f"trial: a person of the game's in the Trial Hall, the bean seller ({TRIAL_MS}), an entry of its own list")
    description = MOD / scenekit.DESCRIPTIONS / "mod_trial_hall.py"
    text = description.read_text()
    (x, y, z), yaw = TRIAL_MS_SPOT
    imports = re.search(r"^from scenekit import ([^\n]+)$", text, re.M)
    if text.count(TRIAL_MS_PLACE[0]) != 1 or imports is None:
        die(f"{rel(description)}: the template's hall ({TRIAL_MS_PLACE[0].strip()}) or its scenekit import isn't there "
            "once")
    names = sorted(set(n.strip() for n in imports.group(1).split(",")) | {"Place"}, key=lambda n: (n[0].islower(), n))
    text = text[:imports.start(1)] + ", ".join(names) + text[imports.end(1):]
    description.write_text(text.replace(TRIAL_MS_PLACE[0], TRIAL_MS_PLACE[1].format(
        actor=TRIAL_MS, pos=(x, y, z), yaw=yaw, obj=TRIAL_MS_OBJECT)))
    kit("scene-files", "mod_trial_hall")


def trial_game_person(kit, decomp):
    """A game person's talk in the trial: the bean seller's voice (new-voice), his remake (new-actor --remake, put in
    his place by a REPLACE line while the hall's switch flag is set), and the game's Song of Time taken in the hall and
    the field (new-game-song)"""
    (x, y, z), yaw = TRIAL_MS_SPOT
    print(f"trial: the bean seller's voice, MODVOICE_{TRIAL_VOICE} (a box once a cycle, then his own talk)")
    kit("new-voice", TRIAL_VOICE, "--for", TRIAL_MS, "--then-theirs", "--say", TRIAL_VOICE_SAY, "--about",
        "The trial's voice for the bean seller")
    print(f"trial: the bean seller remade, {TRIAL_REMAKE} (new-actor --remake {TRIAL_MS})")
    kit("new-actor", TRIAL_REMAKE, "--kind", "npc", "--remake", TRIAL_MS, "--about", "The trial's remake of the "
        "bean seller")
    # (Its source in the decomp, for its REPLACE line's object)
    setup(decomp)
    kit("new-place", "replace", "SCENE_MOD_TRIAL_HALL", "--room", "0", "--actor", TRIAL_MS, "--pos", f"{x},{y},{z}",
        "--rot", f"0,{yaw},0", "--new-actor", f"ACTOR_{TRIAL_REMAKE.upper()}", "--any-layer", "--about",
        TRIAL_REMAKE_ABOUT)
    trial_place_flags(TRIAL_REMAKE_ABOUT, need=("MOD_FLAG_SWITCH", f"0x{TRIAL_REMAKE_FLAG:02X}"))
    print(f"trial: the bean seller's own line by name, MOD_GAME_TEXT_{TRIAL_GAME_TEXT} (new-game-text), said first by "
          "his remake (MODTALK_TEXT_PICKED)")
    kit("new-game-text", TRIAL_GAME_TEXT, "--actor", TRIAL_MS, "--id", TRIAL_GAME_TEXT_ID, "--about",
        "The trial's bean seller: his answer when Link won't buy")
    trial_remake_picked()
    for name, scene, does, more in TRIAL_GAME_SONGS:
        print(f"trial: the Song of Time in {scene}: {does}")
        kit("new-game-song", name, "--song", "time", "--scene", scene, "--does", does, *more, "--fight", "allowed",
            "--about", f"The trial's Song of Time in {scene} ({does})")


def trial_remake_picked():
    """The remake's source given the bean seller's own line first (TRIAL_REMAKE_PICKED), as a user writes it by hand"""
    path = MOD / "src/overlays/actors" / f"ovl_{TRIAL_REMAKE}" / f"z_{TRIAL_REMAKE.lower()}.c"
    text = path.read_text()
    for old, new in TRIAL_REMAKE_PICKED:
        if text.count(old) != 1:
            die(f"{rel(path)}: the template's {old.strip()!r} isn't there once")
        text = text.replace(old, new)
    path.write_text(text)


def trial_drop(kit):
    """A drop from a game enemy (TRIAL_DROP_*): the journal where the fight room's third Keese fell, by a DROP line of
    new-place's (its pickup's row written with it), from the trial's quest's first step"""
    print("trial: a drop from a game enemy: the journal where the fight room's third Keese fell (from the trial's "
          "quest's first step)")
    kit("new-place", "drop", "SCENE_MOD_TRIAL_DUNGEON", "--room", "2", "--actor", "ACTOR_EN_FIREFLY", "--pos",
        TRIAL_DROP_AT, "--new-actor", "ACTOR_EN_MOD_PICKUP", "--item", "ITEM_MOD_JOURNAL", "--text",
        "MOD_JOURNAL_TEXT_GOT", "--need-quest", f"{TRIAL_QUEST}:1", "--any-layer", "--about", TRIAL_DROP_ABOUT)


def trial_wearer(kit):
    """The trial's wearer: a plain prop (new-actor --kind prop --plain), its Draw asking a head wear on Link and its
    update killing it once its switch flag is set"""
    print(f"trial: its wearer {TRIAL_WEARER}, a prop whose Draw asks a head wear on Link (the wear kit's actor ask)")
    kit("new-actor", TRIAL_WEARER, "--kind", "prop", "--plain", "--about", "The trial's wearer: a head wear asked on "
        "Link from its Draw")
    source = MOD / "src/overlays/actors" / f"ovl_{TRIAL_WEARER}" / f"z_{TRIAL_WEARER.lower()}.c"
    text = source.read_text()
    for old, new in (TRIAL_WEARER_INCLUDE, TRIAL_WEARER_DRAW, TRIAL_WEARER_KILL):
        if text.count(old) != 1:
            die(f"{rel(source)}: the prop template's {old.strip().splitlines()[0]} isn't there once")
        text = text.replace(old, new)
    source.write_text(text)


def trial_sounds(kit, decomp):
    """The trial's sounds (6.8): its bell, its chime on it (the event's, in place of the game's), and a stand-in on the
    enemy bank's font, each with the kit's commands as a user runs them"""
    print("trial: its bell, an instrument of the mod's own soundfont")
    kit("new-instrument", "trial_bell", "--about", "The trial build's bell, the voice of its chime")
    print("trial: its chime, a voice on the bell, which its event plays")
    kit("new-sfx", "trial_chime", "--bank", "system", "--importance", "0x40", "--about", "The trial's chime")
    (MOD / "tools/sfx/trial_chime.py").write_text(TRIAL_CHIME.read_text())
    run_tool(MOD / "tools/gen_sfx.py")
    event = MOD / "src/overlays/actors" / f"ovl_{TRIAL_EVENT}" / f"z_{TRIAL_EVENT.lower()}.c"
    text = event.read_text()
    if text.count(TRIAL_EVENT_CHIME[0]) != 1:
        die(f"{rel(event)}: the event template's chime ({TRIAL_EVENT_CHIME[0]}) isn't there once")
    event.write_text(text.replace(*TRIAL_EVENT_CHIME))
    print("trial: a sound on the enemy bank's font (its bank's gap filled), new-sfx's stand-in")
    kit("new-sfx", "trial_growl", "--bank", "enemy", "--about", "The trial's growl, new-sfx's stand-in")
    setup(decomp)
