#!/usr/bin/env python3
"""
The memory budget: how much RAM the game has, what the mod takes of it in every scene, and the budgets set from that,
in one place (docs/how-it-works.md, "Memory"). tools/check_sizes.py takes the code segment's budget from here,
tools/check_memory.py (the CI build, on the linked map) the system heap's floor, and the play test
(tools/playtest/route.py) its floors. A part that measures again changes MEASURED below, and every budget follows.

Where the game's 8 MB go (the vanilla game, read from the decomp): boot, dmadata (a 16-byte line for each file in the
ROM), the code segment with its .bss, the buffers (the graphics pools, the RSP's, the audio heap), then the system heap,
up to the framebuffers at 0x80780000. The system heap keeps a few buffers for good (the register editor, the depth and
work buffers, the RSP's output) and the running game state (PlayState, in play), and the rest is the game state's arena
(GameState_Realloc). The mod's keeps the depth buffer alone: the lo-res work buffer lies in the high framebuffer's spare
(gHiBuffer.D_80784600, 344.5 KB of which the game writes only a screen-sized image at its start, and only the Bombers'
notebook's hi-res framebuffer covers the rest: src/code/graph.c, the patch), so play's arena is WORK_BUFFER_BACK larger
than the game's. Play takes from its tail what every scene has (the kaleido area, as large as the larger of the pause
menu's and Player's overlays; the save buffer, the text box, the soft sprites, the matrix stack, the item icons, the
map) and what each scene has (its object space: OBJECT_SPACES; its scene file, rooms, collision and sky; the interface's
textures), and what's left is the actors' heap (the ZeldaArena): every actor, every actor overlay while one of its
actors lives, and what they allocate.

So every byte the code segment grows (its code, data and .bss), every file the ROM gains (dmadata's 16 bytes) and every
byte Player's overlay grows (it's the larger of the two that share the kaleido area) is a byte less for the actors, in
every scene. The rule (docs/how-it-works.md, "Memory"): at the worst moment of every scenario the play test measures,
the actors' heap still has MARGIN in one free block (an overlay needs one block: the largest free one is the number that
matters, not the free total); what the code segment may still grow is what's left above that.

Usage: mod_memory.py                    the budgets, and what each comes from
       mod_memory.py --check DECOMP     the vanilla numbers here against the decomp's own tables and sources
                                        (scripts/check.sh)
       mod_memory.py --scenes DECOMP [SCENE_X ...]
                                        what each scene's rooms bring by half-day (actors, their overlays' bytes), its
                                        file and room buffer, and an estimate of what's left (for ordering only: it's
                                        300 to 400 KB above what the play test measures); with no scene named, the
                                        memory route's scenes in full, then every scene ranked. Needs the user's ROM
                                        extracted (a "skipped" line without it)
       mod_memory.py --margin DECOMP [PLAYTEST_JSON]
                                        what MARGIN is for: the sizes of what the game can still bring (MARGIN_NEEDS,
                                        from the build's map), the largest one, a burst's sum, the soft sprites'
                                        overlays; what other half-days of the measured scenes bring; with a run's
                                        playtest.json, which needs each scenario didn't have loaded; and what the margin
                                        doesn't cover (the mod's overlays larger than it, or than the tightest moment's
                                        block). Needs a build (a "skipped" line without its map)
       mod_memory.py --measured PLAYTEST_JSON [PLAYTEST_JSON...] MEMORY_JSON
                                        the MEASURED block for a CI run or scripts/measure.sh (the play test's
                                        playtest.json, one or several runs of one build, and tools/check_memory.py's
                                        memory.json, all from the normal route), to paste below: only from a run that
                                        measured every moment of the memory route, with every step passed (under the
                                        floor is the one failure it takes), and whose files are of one build. Of
                                        several runs, a refused one is skipped (its reason a note) and the lowest of
                                        the rest is taken, each moment's own lowest (and its overlays) from whichever
                                        run read it; whether the budgets change is said (stderr)
"""

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "playtest"))

from mm import L  # noqa: E402 - the play test's layout: sizes from the game's headers, checked by IDO in check.sh

KB = 1024

# ---------------------------------------------------------------------------------------------------------------------
# The vanilla game's RAM (US 1.0), from the decomp's tables of the vanilla ROM (tools/disasm/n64-us/:
# file_addresses.csv, files_boot.csv, files_code.csv, variables.txt); --check reads them again

FRAMEBUFFERS = L["FRAMEBUFFERS_START_ADDR"]  # 0x80780000 (include/buffers.h): the system heap ends where they start
VANILLA = {
    "boot_end": 0x8009F8B0,  # boot with its .bss (files_boot.csv's .end): dmadata comes next
    "code_start": 0x800A5AC0,  # the code segment (file_addresses.csv), right after dmadata
    "code_end": 0x80208EA0,  # with its .bss (files_code.csv's .end): the buffers come next
    "buffers_end": 0x803824C0,  # gSystemHeap (variables.txt): the system heap starts here
    "kaleido_scope": 0x179F0,  # ovl_kaleido_scope in RAM, its .bss included (its VRAM range, file_addresses.csv)
    "player_actor": 0x350E0,  # ovl_player_actor in RAM: the larger, so the kaleido area's size
}
VANILLA_DMADATA = VANILLA["code_start"] - VANILLA["boot_end"]  # 0x6210: 1552 lines, the end's, its padding and .bss
VANILLA_CODE = VANILLA["code_end"] - VANILLA["code_start"]  # 1,455,072 with its .bss
VANILLA_BUFFERS = VANILLA["buffers_end"] - VANILLA["code_end"]  # 0x179620
VANILLA_SYSTEM_HEAP = FRAMEBUFFERS - VANILLA["buffers_end"]  # 0x3FDB40, 4,184,896
VANILLA_KALEIDO_AREA = max(VANILLA["kaleido_scope"], VANILLA["player_actor"])

# Each scene's object space (Object_InitContext, src/code/z_scene.c), by scene; every other scene's is OBJECT_SPACE.
# What a room's objects leave of it (gameplay_keep, the scene's sub-keep, Link's object, the room's list and Epona's
# where she's ridden, each 16-aligned) is scenekit.object_space, which kit.py room prints and check_places.py asks of
# the place lines; it equals the emulator's reading of the free bytes in the seven scenes the play test measures
OBJECT_SPACE = 1380 * KB
OBJECT_SPACES = {
    "SCENE_CLOCKTOWER": 1530 * KB,  # South Clock Town
    "SCENE_TOWN": 1530 * KB,  # East
    "SCENE_BACKTOWN": 1530 * KB,  # North
    "SCENE_ICHIBA": 1530 * KB,  # West
    "SCENE_MILK_BAR": 1580 * KB,
    "SCENE_00KEIKOKU": 1470 * KB,  # Termina Field
}


def align16(n):
    return (n + 15) & ~15


NODE = L["sizeof(ArenaNode)"]


def system_heap_kept(vanilla=False):
    """[(what, bytes)]: the system heap's blocks before play's arena (each with its node), in the order they're taken:
    the mod's, or the vanilla game's. The mod keeps the depth buffer alone where the game keeps the depth and work
    buffers together (src/code/graph.c, the patch): the lo-res work buffer lies in the high framebuffer's spare
    (gHiBuffer.D_80784600 past the screen-sized image its users write at its start; only the Bombers' notebook's hi-res
    framebuffer covers it), WORK_BUFFER_BACK bytes more for play's arena in every scene"""
    work = L["sizeof(*gWorkBufferLoRes)"] if vanilla else 0
    return [
        ("the register editor (gRegEditor, src/code/z_debug.c)", align16(L["sizeof(RegEditor)"]) + NODE),
        ("the depth and work buffers (src/code/graph.c)" if vanilla else
         "the depth buffer (src/code/graph.c; the work buffer in the high framebuffer's spare)",
         align16(L["sizeof(*gZBufferLoRes)"] + work + 64 - 1) + NODE),
        ("the RSP's output buffer (src/code/graph.c)", align16(L["sizeof(*gGfxSPTaskOutputBufferLoRes)"]) + NODE),
        ("the play state (PlayState)", align16(L["sizeof(PlayState)"]) + NODE),
    ]


def play_arena(system_heap, vanilla=False):
    """The play state's arena for a system heap of `system_heap` bytes: the largest free block once the blocks above
    are taken (the heap's first node is one too), less a node's size (GameState_Realloc, src/code/game.c), of which
    GameAlloc keeps none (it asks for that plus its own 16-byte entry: the whole block)"""
    free = (system_heap & ~0xF) - NODE
    for _, size in system_heap_kept(vanilla):
        free -= size
    return free - NODE


# What the work buffer's move gives play's arena (the mod's system heap keeps that much less than the game's)
WORK_BUFFER_BACK = sum(s for _, s in system_heap_kept(True)) - sum(s for _, s in system_heap_kept())


def every_scene(kaleido_area):
    """[(what, bytes)]: what Play_Init takes from its arena's tail in every scene, the scene's own files aside"""
    return [
        ("the kaleido area (the larger of the pause menu's and Player's overlays)", align16(kaleido_area)),
        ("the save buffer (SAVE_BUFFER_SIZE)", L["SAVE_BUFFER_SIZE"]),
        ("the text box (src/code/z_message.c)", TEXT_BOX),
        ("the soft sprites (EffectSs_InitInfo)", align16(SOFT_SPRITES * L["sizeof(EffectSs)"])),
        ("the matrix stack (src/code/sys_matrix.c)", align16(MATRIX_STACK * 0x40)),
        ("the do-action and day textures (Interface_Init)",
         align16(L["DO_ACTION_OFFSET_DAY_NUMBER + WEEK_STATIC_TEX_SIZE"])),
        ("the C buttons' item icons (Interface_Init)", 4 * L["ICON_ITEM_TEX_SIZE"]),
        ("the map's segment (src/code/z_map_exp.c)", MAP_SEGMENT),
    ]


# The numbers every_scene() uses that are in the decomp's sources rather than its headers (--check reads them there)
TEXT_BOX = 0x13C00  # Message_Init's textboxSegment
SOFT_SPRITES = 100  # EffectSs_InitInfo(this, 100), Play_Init
MATRIX_STACK = 20  # MATRIX_STACK_SIZE (src/code/sys_matrix.c), a MtxF (0x40) each
MAP_SEGMENT = 0x1000  # interfaceCtx->mapSegment (src/code/z_map_exp.c)


def left_for_scene(system_heap, kaleido_area, scene=None, vanilla=False):
    """What a scene has left, once play's state and what every scene takes are gone, for its own files (scene file,
    rooms, collision, sky, the interface's textures) and the actors' heap: by its object space"""
    space = OBJECT_SPACES.get(scene, OBJECT_SPACE)
    return play_arena(system_heap, vanilla) - sum(size for _, size in every_scene(kaleido_area)) - space


# ---------------------------------------------------------------------------------------------------------------------
# The budgets

# What the actors' heap keeps in one free block at the worst moment of every scenario the play test measures: room for
# what can still load there that the route didn't see. The play test fails a run whose lowest largest free block goes
# under it; the code segment may grow only by what the measurement left above it. 64 KB: the largest single thing the
# game can still bring is Epona's overlay, 60,176 bytes; where she is loaded, a bomb's blast, 24,448
# (mod_memory.py --margin: MARGIN_NEEDS' sizes read from the build's map)
MARGIN = 64 * KB
RAM_END = 0x80800000  # KSEG0's end with the Expansion Pak: what's linked past it is never a pointer into RAM

# What the game can still bring into any moment that a measured scenario may not have had loaded: Link's items and
# what they spawn, the songs' effects, a bottle's contents, Epona where the scene allows her. Names only: their sizes are
# read from the build's map (--margin), never kept here
MARGIN_NEEDS = [
    ("ovl_En_Horse", "Epona, where the scene allows her"),
    ("ovl_En_Clear_Tag", "a bomb's blast (and other explosions)"),
    ("ovl_En_Bom", "a bomb"),
    ("ovl_En_Bom_Chu", "a bombchu"),
    ("ovl_En_Arrow", "an arrow"),
    ("ovl_Arrow_Fire", "a fire arrow"),
    ("ovl_Arrow_Ice", "an ice arrow"),
    ("ovl_Arrow_Light", "a light arrow"),
    ("ovl_Arms_Hook", "the hookshot"),
    ("ovl_En_Boom", "the Zora's boomerangs"),
    ("ovl_En_M_Thunder", "the spin attack"),
    ("ovl_Eff_Dust", "the spin attack's dust"),
    ("ovl_En_Test6", "the Song of Time"),
    ("ovl_En_Test7", "the Song of Soaring"),
    ("ovl_Oceff_Storm", "the Song of Storms' effect"),
    ("ovl_Oceff_Wipe", "a song's effect"),
    ("ovl_Oceff_Spot", "the Sun's Song's effect"),
    ("ovl_En_Torch2", "the Elegy's shells"),
    ("ovl_En_Elf", "a fairy let out of a bottle"),
    ("ovl_En_Mushi2", "bugs let out of a bottle"),
    ("ovl_En_Fish", "a fish let out of a bottle"),
]
# A plausible burst at one moment, each in a block of its own: a bomb and its blast, an arrow and a fire arrow, a spin
# attack and its dust (and about ten soft-sprite effects, whose overlays --margin sums separately)
MARGIN_BURST = ("ovl_En_Bom", "ovl_En_Clear_Tag", "ovl_En_Arrow", "ovl_Arrow_Fire", "ovl_En_M_Thunder", "ovl_Eff_Dust")

# The play test's measurement, from a CI run or scripts/measure.sh (the normal route: the heaviest scenes and the mod's
# heaviest moments, tools/playtest/route.py's MEMORY): `mod_memory.py --measured playtest.json memory.json` prints the
# block to put here.
# None until the first CI run after 6.2 is read in: until then the budgets below are as they were, and the play test's
# floors (FLOORS) are what fail a run that's short of memory. A part that adds code measures again (a CI run or
# scripts/measure.sh) and changes this block.
MEASURED = {
    "run": "local run, commit 5df6571 (the join of phase 10, its code that of 3a38945), 2026-12-11: normal route",
    "arena_largest_min": 176624,
    "at": "the first boss's flyer, beaten: boss blows to its crash, the drag to the lower arena, Link inside his ring, scene 0x2D room 0, frame 46940",
    "system_heap": 3984592,
    "kaleido_area": 219808,
    "code": 194896,
    "audio_misc_free_min": 400,
    "audio_permanent_free_min": 304,
    "audio_sample_dmas_min": 81,
    "highs": {
        "gfx_polyOpa_used_max": 55888,
        "gfx_polyXlu_used_max": 12088,
        "gfx_overlay_used_max": 5360,
        "gfx_work_used_max": 8,
        "gfx_debug_used_max": 24,
        "colliders_at_max": 9,
        "colliders_ac_max": 43,
        "colliders_oc_max": 36,
        "effects_max": 100,
        "dyna_slots_max": 19,
        "dyna_polys_max": 1194,
        "dyna_verts_max": 91201,
        "gfx_polyOpa_free_min": 49584,
        "gfx_polyXlu_free_min": 4296,
        "gfx_overlay_free_min": 2832,
    },
}
# The measurement at phase 10's join (2026-12-11, on 5df6571: Mario's hands, the body kit's first frames and room,
# SM64's feel, and the pushed branch's light barrier, Song of Time and Master Sword; scripts/measure.sh's three runs,
# all three passed whole and read in): 172.5 KB at the lowest frame (176624, the first boss's flyer beaten, from
# 178176), 108.5 KB above the margin (111088, from 112640), past AMPLE (overlay_kits() False still), the code segment
# 194896 (+1184), the code budget 305984, the system heap's floor 3873504. MARIO_STORM 215680 to 216976 across the runs
# (from 219360 to 227200), the slide family up there in every run (its refusals 0) and SM64's dive seen in each. The one
# before: The measurement after the work buffer's move (2026-12-08, on b340f6b: the lo-res work buffer in the high
# framebuffer's spare, src/code/graph.c, 153,600 bytes back to every scene's actors' heap, WORK_BUFFER_BACK; with the
# play test's fixes after it, the ROM the same: MARIO_STORM's dive waited for at a dive's speed and asked for, the D-Up
# refusals on the heap padded as it was; scripts/measure.sh's three runs, all three passed whole and read in): 174.0 KB
# at the lowest frame (178176, the first boss's flyer beaten: its lowest the same 185024 as before the move, its largest
# block not the one the move grew), 110.0 KB above the margin (112640), past AMPLE (overlay_kits() False now), the code
# segment 193712 (unchanged), the code budget 306352, the system heap's floor 3873152. MARIO_STORM 219360 to 227200
# across the runs (72304 to 73600 before), the slide family up there in every run (its refusals 0) and SM64's dive seen
# in each (phase 9's call 11 resolved); every other moment 153600 higher, give or take its effects. The one before: The
# measurement after phase 9's memory lane (2026-12-08, on e61285c: the climbs' probes exact again, each its trigger's
# whole test, 720 bytes back into En_Mod_Mario; the play test's swim steps and far field run waiting out the dawn's,
# night's and field's title cards; scripts/measure.sh, three runs, all three passed whole and read in): 70.6 KB at the
# lowest frame (72304 to 73600 across the runs), 6.6 KB above the margin (6768: the phase brief's gate, the margin and 4
# KB, met by 2672), under AMPLE (overlay_kits() True), the code segment 193712 (unchanged), the code budget 200480, the
# system heap's floor 3979024. Its lowest frame is MARIO_STORM in every run. En_Mod_Mario 30768 loaded beside it (34736
# before the lane); the slide family still refused there for room (in all three, no dive came). The one before: The
# measurement after phase 9's memory lane's first cut (2026-12-08, on a51b9d1 with wip/p9eye's slide landing merged:
# En_Mod_Mario 4688 bytes smaller, its climbs' tests, dives' begins and water's buttons moved into their families,
# Mario's overlays compiled -O3, his part places a table; scripts/measure.sh, three runs, all three passed whole and
# read in): 71.3 KB at the lowest frame (73024 in all three), 7.1 KB above the margin (7488: the phase brief's gate, the
# margin and 4 KB, met by 3392), under AMPLE (overlay_kits() True), the code segment 193712 (unchanged), the code budget
# 201200, the system heap's floor 3978304. Its lowest frame is MARIO_STORM in every run. En_Mod_Mario 30048 loaded
# beside it (was 34736); the slide family still refused there for room (twice in three runs; no dive came in the third).
# The one before: The measurement after phase 9's review fixes joined (2026-12-08, on d25f0a1: lanes fa, fc and fb, the
# far body's overlay, the voice font kept through fanfares; with the play test's stray fairy put away in the Laundry
# Pool; scripts/measure.sh, three runs, all three passed whole and read in): 66.7 KB at the lowest frame (68336), 2.7 KB
# above the margin (2800: short of the phase brief's gate, the margin and 4 KB, by 1296), under AMPLE (overlay_kits()
# True), the code segment 193712 (288 over the join's), the code budget 196512, the system heap's floor 3982992. Its
# lowest frame is MARIO_STORM in every run (68336 in all three; 65952 to 69632 in the three runs before on the same
# ROM): what moves it is the soft-sprite effects' overlays his punches and the storm load at the top of the largest free
# block (a hit mark's 1280, a splash's 1056, a bubble's 1296: the ones the margin's own sum counts), not the mod's code.
# En_Mod_Mario 31856 beside it (560 over the join's: the review's fixes). The one before: The measurement after phase 9
# joined (2026-12-08, on the join's tree with the cut order's second and third: the far body's code out of En_Mod_Mario,
# and the picker's knockbacks, shock, deaths and panting; scripts/measure.sh, three runs, all three passed whole and
# read in): 68.4 KB at the lowest frame (70032), 4.4 KB above the margin (4496: the phase brief's gate's number, the
# margin and 4 KB, met), under AMPLE (overlay_kits() True), the code segment 193424 (2464 bytes over phase 8's: the
# families' dispatch and requests in Link's kit, the input's remap and takes, the people's text bank), the code budget
# 197920, the system heap's floor 3981664. Its lowest frame is still MARIO_STORM, now with a dive and a slide kick in
# its loop, though the slide family was never up there (refused for room in two runs of three, Player's own moves drawn
# then, and in the third the dive never came: the review's F30, the gate unproven); En_Mod_Mario 30672 beside it. Before
# the cuts the same moment read 67.1 KB (3152 above the margin), after the second 68.0 (4064). The one before: The
# measurement after phase 8 joined (2026-12-07, on 300db4a: the mystery block, the body mask, Mario's body and moves,
# with MARIO_STORM, MARIO_TOWN and MYSTERY_BLOCK_MOMENT in the memory route; scripts/measure.sh, three runs, all three
# passed whole and read in): 82.3 KB at the lowest frame (84272), 18.3 KB above the margin (18736), under AMPLE
# (overlay_kits() True), the code segment 190960 (2032 bytes over E6's 188928: the body kit's OWN kind, the drive, the
# mask's module, the voice block's rows), the code budget 209696, the system heap's floor 3970176. Its lowest frame is
# the new MARIO_STORM: the second boss beside the third boss's colossus at night with the companion out and Mario
# through his mask, his look streamed in, punching and pounding (STORM_COMPANION_NIGHT, the disguise's, 99.0 KB beside
# it). The one before: The measurement after phase 7's review and eye check fixes (2026-12-06, on 488c415 with the play
# test's last fixes: the ghost blades' walled throw, the flash chain never the giant's, the awakened spin's count;
# scripts/measure.sh, three runs, all three passed whole and read in): 81.8 KB at the lowest frame (83776), 17.8 KB
# above the margin (18240), under AMPLE (overlay_kits() True), the code segment 48 bytes larger (199472), the code
# budget 217712, the system heap's floor 3962496, the same moment paused with a pouch item's icon drawn. The one before,
# after part E: The measurement after phase 7's part E (2026-12-06, on ab4cf2a: E1 the pause menu's slot code into its
# overlay, E2 the item icons' space taken from the heap only while drawn, E5 the claims', seals' and reward's calls into
# kit includes, E3 the arena and E4 a boss's blows' colliders, warnings, lobs and hazards into overlay kits; scripts/
# measure.sh, three runs, all three passed whole and read in): 81.8 KB at the lowest frame (83808), 17.8 KB above the
# margin (18272), under AMPLE (overlay_kits() True), the code segment 24960 bytes smaller (199424), the code budget
# 217696, the system heap's floor 3962496. Its lowest frame is the same moment paused, with a pouch item's icon drawn
# (E2's icons' space, 8 KB, taken from the heap in the pause menu only, and given back a frame after it closes);
# unpaused that moment is 24928 higher than before E, every scenario of the memory route the same (93328 at the
# tightest). The first boss's, the third boss's and the colossus's overlays carry their kits now (145568, 52736, 31168),
# at their own moments only. The one before, after phase 7 joined: The measurement after phase 7 joined (2026-12-05, on
# 00eb53b: the awakened Master Sword's four parts merged, its flash chain, its ghosts and the storms' awakened moments
# in the memory route; scripts/measure.sh, three runs, all three passed whole and read in): 65.5 KB at the lowest frame
# (67088), 1.5 KB above the margin (1552), under AMPLE (overlay_kits() True), the code segment 1136 bytes larger than
# after phase 6 (224384: the awakened blade's line and its wear's aura passes and place, the holds handed on in a time
# stop, the Master Sword module's awakened draw, the rows of its sounds, object, ability and actors), the code budget
# 225936, the system heap's floor 3954288. It's read in the same moment, the second boss summoned beside the third
# boss's colossus with a disguise mask on (frame 64460). Phase 7's own moments far off it: the storm by night with the
# awakened sword out 67504, by day 99968, the chain by night on the field 220640, the sword master's school 1223424, the
# Temple 1250064. The one before, after phase 6 joined: The measurement after phase 6 joined (2026-12-04, on 4de0927
# with the review's fixes: the body kit's own code moved out of the code segment into En_Mod_Body_Items' overlay kit,
# src/kit/mod_body_draw.inc.c; scripts/measure.sh, three runs, two passed whole and read in, the first refused at the
# second boss's D-Up band, a seed's heap): 66.8 KB at the lowest frame, 2.8 KB above the margin, under AMPLE
# (overlay_kits() True), the code segment 4080 bytes larger than after phase 5 (the wear kit's fourth look and its
# places, the Master Sword's drawn look, the body kit's thin names and its age row in .bss, Player's hunks, the songs'
# and the rules' rows), the code budget 226096, the system heap's floor 3954272. It's read in The second boss summoned
# beside the third boss's colossus with a disguise mask on (frame 63640). The one before, after phase 5 joined: The
# measurement after phase 5 joined (2026-12-03, commit 3a57ddc: the Temple of Time's four parts merged on its shared
# kit, played whole; scripts/measure.sh, three runs, all 139 steps passed in each but the three absent cases skipped on
# a filled ROM): 69.9 KB at the lowest frame, 5.9 KB above the margin, under AMPLE (overlay_kits() True), the code
# segment 1072 bytes larger than after phase 3 (onSceneEnter's point and row, the foreign scene's way out, the
# flashback's carry bits and the place kit's way back, ModSong_Recall and ModSong_Hum, the Prelude's song line and the
# warp's refusal), the code budget 225216, the system heap's floor 3955568. The lowest frame fell 1392: the system heap
# 1376 smaller, and it's read in the second boss's refusal in a time stop now (frame 62840), the summoned moment's own
# lowest
# 74192. The Temple's own moments far off it: its hall and chamber loaded together 1261120, the flashback's door shot
# 1259888; the sword master's school 1233472. The one before, after phase 3 joined: The measurement after phase 3 joined
# (2026-12-02, commit 75db96f: wip/p3fx's parts C and D merged into parts A and B, the blade rest and the sword master's
# talk, and the story played whole; scripts/measure.sh, three runs, all 129 steps passed in each, two of the three the
# same lowest, the third 1296 higher): 71.3 KB at the same moment, 7.3 KB above the margin, under AMPLE (overlay_kits()
# True), the code segment 1376 bytes larger than after part D (parts A's and B's: the registry's rest, laid and mended
# blades, the stomp's answer and the talk kit's call), the code budget 225536, the system heap's floor 3955552. The
# moment's block fell 3008: the system heap 1712 smaller (the 1376, the new files' table rows the rest) and 1296 more,
# the seed's jitter (the third run's). The story's own moments far off it: the sword master's school with the katana
# laid 1236112, Termina Field at night with a bubble up 254432, the paddle in The first boss's fight out of the lower
# arena 203840, the wand refused there 196592. The one before, after part D: The measurement after phase 3's part D, the
# bubble wand and the paddle (2026-12-02, commit d9013e0, its docs not yet committed: the bubble wand's and the paddle's
# overlays and the launch kit on part C; scripts/measure.sh, three runs, all 124 steps passed in each, all three the
# same lowest): 74.2 KB at the same moment, 10.2 KB above the margin, under AMPLE (overlay_kits() True), the code
# segment 32 bytes larger than after part C (the two power lines, the traits rows and the holds table's name), the code
# budget 227168, the system heap's floor 3954256 kept. The moment's block fell 80: the 32 and 48 more. The wand's and
# the paddle's own moments far off it: Termina Field at night with a bubble up 256144 (the gold leaf's the same), the
# paddle in the first boss's fight out of the lower arena 205552, the wand refused there 198304. The one before, after
# part C: The measurement after phase 3's part C, the gold leaf (2026-12-02, commit e3b417c, its docs not yet committed:
# the shared kit, wip/p3kit, and the gold leaf on it; scripts/measure.sh, three runs, all 121 steps passed in each, all
# three the same lowest): 74.3 KB at the same moment, 10.3 KB above the margin, under AMPLE (overlay_kits() True), the
# code segment 2864 bytes larger than after phase 2 whole (the shared kit's 1296, the gilding and its colour the rest),
# the code budget 227216, the system heap's floor 3954256 kept. The moment's block fell 2928: the 2864 and 64 more. The
# gold leaf's own moment (Termina Field at night, the flat Gilded Sword drawn) far off it: 256224. The one before, after
# phase 2 whole: The measurement after phase 2 whole (2026-12-02, commit 870f2cc: its room, wip/p2room, merged into the
# charm and the sword master's quest; scripts/measure.sh, three runs, all 120 steps passed in each, all three the same
# lowest): 77.1 KB at the same moment, 13.1 KB above the margin, under AMPLE (overlay_kits() True), the code segment
# 1728 bytes larger than after the room (the charm's module and the quest's kit pieces), the code budget 227280, the
# system heap's floor 3954256 kept. The moment's block fell 1968: the 1728 and 240 more. The quest's own moments far off
# it: the sword master's school 1268496, the charm where Takkuri fell 513552. The one before, after phase 2's room: The
# measurement after phase 2's room (2026-12-02, commit be53999: the boss kit's shots, beam and bolts overlay kits, 6496
# bytes out of the code segment, and the code segment compiled without loop unrolling, 3680 more; the first boss's,
# Story's and the flyer's overlays grown by their kits; scripts/measure.sh, three runs, every step passed, all three the
# same lowest): 79.1 KB at the same moment, 15.1 KB above the margin, under AMPLE (overlay_kits() True), the code
# segment 10176 bytes smaller, the code budget 227520, the system heap's floor 3954256. The moment's block rose 11472:
# the 10176 on the high side of the seed's jitter at it (the join's third run, 70784, plus 10176 is 80960 to the byte;
# its other two read 1296 lower), so a run on the low side would read 15.1 KB less 1.3 KB. The one before, after the
# join's review fixes: The measurement after the join's review fixes (2026-12-02, commit 5e8b1aa with the fixes'
# changes: an absent piece's object never streamed, 48 bytes more code; scripts/measure.sh, two runs, read in with the
# normal route played after the same build, every step passed in all three): 67.9 KB at the same moment, 3.9 KB above
# the margin, under AMPLE (overlay_kits() True), the code budget 226224, the system heap's floor 3955552. Two of the
# three runs (seeds 544635 and 426662) read that moment 1328 bytes under the join's measurement, the third 70784 as all
# three of 323e2da's did: the seed's jitter, not the code, so the join's three runs had read it high, and the budget
# fell by 1280. The one before, after the join: The measurement after phase 1's two lanes were joined (2026-12-01,
# commit 323e2da: the fill's ModForeign_Has and its dispatcher row beside phase 1's moves, squash, wear kit, blades,
# talk and songs; scripts/measure.sh, three runs, every step passed, all three the same lowest): 69.2 KB at the same
# moment, 5.2 KB above the margin, under AMPLE (overlay_kits() True), the code segment 944 bytes larger, the code budget
# 227504, the system heap's floor 3954256. Read in again from the same three runs (2026-12-02) once --measured took each
# moment's own lowest of the runs, not the lowest run's: the first boss out of the lower arena, fought 162400 (the
# lowest run read 199904), the second boss's fight let run 344624. The one before, after phase 1: The measurement after
# phase 1 of the body mask quest (2026-12-01, commit 17a360c: Link's moves, the squash, the wear kit and the blade
# registry, a game person's talk and the game's songs, the third boss's and the first boss's kit pieces moved into
# overlay kits; scripts/measure.sh, three runs, every step passed, all three the same lowest): 70.1 KB at the same
# moment, 6.1 KB above the margin, under AMPLE (overlay_kits() True), the code segment 17.5 KB larger, the code budget
# 227552, the system heap's floor 3954256. The one before, after the cleanup's merges: The measurement after the
# cleanup's merges (2026-11-26, commit bfaf5d1: the title cards and HUD hints in the ROM only, The second boss on the
# skeleton kit, the owned hold, the Salesman a person of the mod's, the proof steps with the real Song of Storms beside
# the companion; scripts/measure.sh, three runs, every step passed): 105.2 KB at the same moment, 41.2 KB above the
# margin, still under AMPLE (overlay_kits() True), the code budget 245568, the system heap's floor 3936544. The one
# before, the same morning on 48de5bb: The measurement of 2026-11-26 (commit 48de5bb, scripts/measure.sh's way: the
# normal route three times, seeds 1 to 3, every step passed, all three the same lowest): the code segment 46.6 KB
# smaller than run 126's (the first boss's looks, the boss kit's unreached pieces and the room kit as overlay kits), its
# lowest a moment that's heavier than run 126's: The second boss summoned beside the third boss's colossus at night with
# the companion out and a disguise mask on (ovl_En_Mask_Disguise 34.9 KB beside ovl_Boss_Second 137.5 KB and
# ovl_En_Stand 94.9 KB), 94.1 KB in one block, 30.1 KB above the margin: under AMPLE, so overlay_kits() stays True, and
# the code budget 230608 (from 258480: the code's 46.6 KB smaller while the tightest moment grew), the system heap's
# floor 3951536. Its other moments' lowest largest blocks: the third boss out of his colossus with its body beside him
# 225.4 KB, the second boss's storm with the statue and the Giants walking 224.6 KB, The first boss rising out of the
# lower arena 259.4 KB. Run 126 (the normal route, every step passed, every moment of the memory route measured; its
# trial twin, run 127, on the same commit, passed too) is the first read in with --measured, and the first to measure
# the third boss's moments. Its lowest is a moment no run before measured: the second boss summoned by his song beside
# the third boss's colossus with the companion out (STORM_COMPANION), the third boss gone first (the kit's
# ModBoss_MakeWay: his overlay not among that moment's loaded ones), so ovl_Boss_Second (147.5 KB) and ovl_En_Stand
# (93.5 KB) beside the Giants and Epona's overlay. 75.8 KB in one block, 11.8 KB above the margin: under AMPLE, so
# overlay_kits() is True again (new actor-side kits are overlay kits) and the code budget 258480. Its other moments'
# lowest largest blocks: the second boss's storm with the statue 169.3 KB, the third boss out of his colossus with its
# body beside him 170.6 KB, the first boss rising out of the lower arena 196.0 KB, the first boss out of the lower arena
# 200.3 KB, The first boss's flyer 211.9 KB, the third boss's colossus and the Giants walking (and his head refused
# beside it) 211.9 KB, Link as the colossus 340.7 KB, Link's flyer 395.1 KB, the first boss's camp 495.2 KB; Clock Town
# 653.6 KB at least.
NEXT_RUN = None
# Run 102's (1f04f93, 2026-11-11, the trial route), before the third boss and the companion's moment in the storm, for
# the record: 186.3 KB (190,800) at the second boss's storm with the statue and the Giants walking, 122.3 KB above the
# margin, past AMPLE (overlay_kits() False, code budget 355216); runs 117 to 119 then read 110-132 KB before the third
# boss made way (ModBoss_MakeWay). The rest of that run's numbers, for the record: the other moments' lowest largest
# blocks the first boss out of the lower arena 215.5 KB, The first boss's flyer 227.1 KB, the statue and the Giants
# rising 334.5 KB (the statue came: an actor of its own now), Link's flyer 409.7 KB, the first boss burning South Clock
# Town 418.1 KB, his camp 510.5 KB; Clock Town's four and the Milk Bar 710.1 KB at least; the object space's lowest 69.2
# KB free (East Clock Town), 170 actors at most; the audio heap's misc pool 96 B free at least, sample DMA buffers 83 of
# 96 at least, the permanent pool 832 B free, the mod's soundfont loaded. Run 103, the normal build of the same commit,
# read the same moments about 2 KB higher (the second boss's storm 188.3 KB) and the same artefact at its warp to the
# statue (105.8 KB). Run 98's, before the first boss's looks were streamed and his statue an actor of its own: 94.0 KB
# at "the first boss out of the lower arena" (his 356.6 KB overlay loaded), code 229776, headroom 30720 MEASURED = {
# "run": "Build patch run N, commit 0123abc, 2026-11-xx: normal route", "arena_largest_min": 0,  # the actors' heap's
# lowest largest free block over every scenario (playtest.json) "at": "",  # where it was (the scenario, its scene and
# frame) "system_heap": 0,  # the build's system heap then (memory.json) "kaleido_area": 0,  # and its kaleido area
# (Player's overlay) "code": 0,  # the mod's part of the code segment then (memory.json: as linked; check_sizes.py's
# "code") "overlays": {"ovl_X": 0},  # the mod's actor overlays then, bytes in RAM (memory.json's, the map's)
# "scenarios": {"name": {"largest_min": 0, "overlays": ["ovl_X"]}},  # each moment's lowest largest free block and # the
# mod's overlays loaded then (playtest.json's memory.scenarios): check_sizes.py's room per moment }


def scenario_room(now_code, now_overlays, measured=None):
    """[(scenario, room, {what: growth})], tightest first: what each measured moment has above the margin now, its
    lowest largest free block then less the code segment's growth since (now_code against MEASURED's "code") and each
    of its loaded overlays' (now_overlays, {ovl: bytes}, against MEASURED's "overlays"); [] when MEASURED has no
    scenarios. Streamed objects (the looks) and Player's overlay aren't in it"""
    measured = MEASURED if measured is None else measured
    if not measured or not measured.get("scenarios"):
        return []
    then = measured.get("overlays") or {}
    out = []
    for name, scen in measured["scenarios"].items():
        grown = {"code": now_code - measured["code"]}
        for ovl in scen.get("overlays", []):
            if ovl in then and ovl in now_overlays:
                grown[ovl] = now_overlays[ovl] - then[ovl]
        out.append((name, scen["largest_min"] - MARGIN - sum(grown.values()), grown))
    return sorted(out, key=lambda r: r[1])


def route_room(now_code, measured=None):
    """(where, room): the whole route's lowest largest free block (MEASURED's arena_largest_min, read at any frame, which
    may fall between a scenario's own frames and below every one of theirs) less the margin and the code segment's
    growth since; None unmeasured. The tightest moment is the lower of this and scenario_room's first"""
    measured = MEASURED if measured is None else measured
    if not measured or measured.get("arena_largest_min") is None or measured.get("code") is None:
        return None
    where = f"the route's lowest ({measured.get('at') or 'where unrecorded'})"
    return where, measured["arena_largest_min"] - MARGIN - (now_code - measured["code"])


def headroom():
    """What the measurement left above the margin (negative: the margin's already eaten), or None unmeasured"""
    return None if MEASURED is None else MEASURED["arena_largest_min"] - MARGIN


def code_budget(unmeasured):
    """tools/check_sizes.py's "code": the mod's part of the code segment may grow by what the measurement left above
    the margin (every byte of it, .bss too, comes off the actors' heap in every scene); `unmeasured` (its line in
    check_sizes.py) until MEASURED is filled in. Past it check_sizes.py warns, never fails (the user's "no main code
    limit": an emulator has the console's 8 MB with the Expansion Pak, so this is that RAM speaking); the play test's
    floors (FLOORS, CI's memory route) are what fail a run that's short"""
    if MEASURED is None:
        return unmeasured
    return (MEASURED["code"] + headroom()) & ~0xF


def system_heap_floor():
    """tools/check_memory.py's floor: the system heap the build must leave, the code budget from the other side (it
    sees all the code segment's growth, the patch's and dmadata's too, which check_sizes.py can't); None unmeasured"""
    if MEASURED is None or MEASURED.get("system_heap") is None:
        return None
    return MEASURED["system_heap"] - headroom()


# The play test's floors (tools/playtest/route.py): a run fails when its lowest of each, anywhere on the route, goes
# under it (None: no floor). The largest free block of the actors' heap keeps the margin (the US build counts no
# failed allocation: this is what warns of one coming); the free total says nothing the largest block doesn't; and
# the object space never runs over its end (the game doesn't check: an object loaded past it writes over what the play
# state took before it, src/code/z_scene.c)
# The audio heap's sample DMA buffers (a count, not bytes): the play test reads 82 at the least (the title screen's,
# every local run; specs 0 to 9 are one row of gAudioSpecs, so a scene's spec costs none), less the four small ones
# the mod's sound effects may cost in sequence 0 (seqkit.MOD_SFX_MAX)
FLOORS = {"arena_free": None, "arena_largest": MARGIN, "objects_free": 0, "audio_sample_dmas": 78}
# The trial build's own room: what the trial's scenes, its event, door, item, quest, minigame, songs, wearer, voices and
# proof piece add to the code segment and dmadata (measured 2026-12-02 after the join of phase 1 and the fill, commit
# 5e8b1aa and its review's fixes, both builds' maps through tools/check_memory.py: 5136 bytes off the play state's
# arena, the code 4640 and dmadata 496; phase 1's trial alone about 5040; 4368 on 2026-11-24, once the place lines of
# every kind and the solids gallery were added to the trial; 2944 before them), rounded up as the save's and the
# soundfont's trial rooms are, with a KB for the trial's next pieces. The trial route plays the normal route's memory
# moments too, in a build this much bigger, so its floor at them is the margin less this; the normal route keeps the
# margin, and only its measurement (CI's normal run, --measured) sets the budgets. Measure it again (check_memory.py on
# a normal and a trial build's maps, their "cost") whenever the trial gains a piece: under the trial's real room, the
# trial floor is stricter than the margin
TRIAL_ROOM = 6144
TRIAL_FLOORS = dict(FLOORS, arena_largest=MARGIN - TRIAL_ROOM)

# The play test's ceilings on the engine's fixed lists (engine-limits-high-water; tools/playtest/route.py reads them at
# each frame's end in play): a run fails as "memory" past any of them, as under a floor. The display lists' are the
# fewest bytes a frame may leave free of its list (`<key>_min` in the report): polyOpa's and polyXlu's are the boss
# kit's own reserves (ModBoss_GfxRoom, src/code/z_mod_boss_show.c: 0x2000 and 0x800), so no frame comes inside the room
# the kit's own question keeps, and the overlay list's a reserve as small. The colliders' are the lists' ends
# (CollisionCheckContext: CollisionCheck_SetAT/AC/OC drop a collider past them with no word), failing at the cap
# itself (`<key>_max`). The local normal route of 2026-11-24 (engine-limits-high-water's verdict, before this was in the
# harness) saw at least 50,776, 4,504 and 3,008 bytes left and at most 7, 39 and 33 colliders; the next normal CI run's
# report prints the route's own (playtest.md, and mod_memory.py --measured's "highs"). No ceiling on the soft sprites:
# a full table is the game's own behaviour (EffectSs_Insert replaces a lower-priority effect, or drops the new one), and
# The first boss's burning town and the colossus fill all 100 today: the report names it instead
CEILINGS = {"gfx_polyOpa_free": 0x2000, "gfx_polyXlu_free": 0x800, "gfx_overlay_free": 0x400,
            "colliders_at": 50, "colliders_ac": 60, "colliders_oc": 50}
# The report's keys for the engine's limits (route.py's memory, route-wide and per moment): what --measured prints
# beside MEASURED as the run's highs
LIMITS = tuple(f"gfx_{name}_used_max" for name in ("polyOpa", "polyXlu", "overlay", "work", "debug")) + \
    ("colliders_at_max", "colliders_ac_max", "colliders_oc_max", "effects_max", "dyna_slots_max", "dyna_polys_max",
     "dyna_verts_max")


def ceiling_failure(mem, ceilings=None):
    """(key, seen, ceiling) of the first ceiling (CEILINGS') a report's memory (route.py's) is past, or None"""
    for key, ceiling in (CEILINGS if ceilings is None else ceilings).items():
        if key.endswith("_free"):
            seen = mem.get(key + "_min")
            if seen is not None and seen < ceiling:
                return key, seen, ceiling
        else:
            seen = mem.get(key + "_max")
            if seen is not None and seen >= ceiling:
                return key, seen, ceiling
    return None

# Where Wave 6's code goes (docs/how-it-works.md, "Memory"): code-segment modules as before only once the measurement
# shows room for them, AMPLE above the margin; until then the actor-side kits (talking, schedules, shops, an enemy's
# death, imported animation's helpers) are overlay kits (src/kit/*.inc.c, static functions included by each actor that
# uses them), and only registries and dispatcher rows are in the code segment, each raise of its budget on purpose. The
# first boss's looks streamed by phase and his statue an actor of its own freed about 122 KB of the actors' heap at the
# moments run 98 found tightest, and run 102 measured 122.3 KB above the margin, past AMPLE: the rule relaxed for a
# while. Run 126 measured the third boss's moments and the second boss's storm with the companion out: 11.8 KB above the
# margin, under AMPLE, so the rule is back by itself (overlay_kits): new actor-side kits are overlay kits again; the
# code-segment kits made while it was relaxed stay as they are. MEASURED (2026-11-26, after the cleanup) read 41.2 KB,
# and (2026-12-01, after phase 1 of the body mask quest) 6.1 KB, still under AMPLE. It relaxes again by itself if a run
# reads AMPLE or more
AMPLE = 96 * KB


def overlay_kits():
    """Whether the actor-side kits are overlay kits (True until a measurement shows AMPLE room above the margin)"""
    room = headroom()
    return room is None or room < AMPLE


# ---------------------------------------------------------------------------------------------------------------------
# The static account: what the mod took of the actors' heap in every scene on 2026-12-05, worked out without a ROM by
# compiling every C file of the code segment in a vanilla copy of the decomp and in the patched one with IDO, against the
# stub asset headers only in both, and comparing their sections as the linker lays them out (16-byte aligned, file by
# file): `tools/check_memory.py --static decomp --block` prints this block again. The CI build's map
# (tools/check_memory.py) is the full account, and its report prints this beside its own number: ten of the code
# segment's C files don't compile against the stub headers in either tree and are left out (the patch changes none)
STATIC = {
    "date": "2026-12-05, after 96b0da8, phase 7's awakened Master Sword (part A) and its kit",
    "mod_modules": 224320,  # src/code/z_mod_*.c (text 182816, data 3952, rodata 5936, .bss 31616)
    "game_files": 3392,  # the patch's lines in the game's own code files and the tables they size (text 1616, data
    #                      1632, rodata 16, .bss 128: the sequence table's songs, z_message.c's, the object table's
    #                      objects of the mod's own, z_actor.c's, z_parameter.c's, z_player_lib.c's ...); 10 files
    #                      left out
    "dmadata": 57 * 16,  # 57 files the ROM gains (the mod's actor overlays, data files and objects, the awakened
    #                      Master Sword's among them): a dmadata line each
    "player_actor": 1824,  # z_player.c's patch lines and its relocation table's growth (padded as tools/fado pads it;
    #                        the patch's calls into the code segment are resolved as the ELF is linked)
    "player": 0,  # Player's instance (the patch adds no field to it now)
}


# The vanilla game measured beside the mod's build (2026-11-24, by hand, once): a plain decomp build whose ROM's md5 is
# the user's, and the mod's build of the same day, each in a local mupen64plus run of the title screen's attract demo,
# sampled every 10 frames over 1,500 frames in play. Numbers only. The actors' heap (free + used) is 253,376 bytes
# smaller in each of its three scenes in the mod's build (the map's account: 253,344, its nodes aside); the free total
# a further 35 KB or so smaller, the mask disguise's (EVERY_SCENE_ACTORS: its overlay and instance, in every scene);
# the object space the same. No vanilla route in CI: it would need a second, unpatched build of the decomp on every
# run, and the title demo shows the constant difference exactly
VANILLA_MEASURED = {
    "date": "2026-11-24, the title screen's attract demo, a local run of each build",
    # Scene: (vanilla's actors' heap in all, the mod's; vanilla's free, the mod's)
    "scenes": {"0x08": (1618352, 1364976, 1484960, 1196320), "0x61": (1472800, 1219424, 1252800, 964240),
               "0x6F": (1296560, 1043184, 1011712, 723088)},
    "largest_free_0x6F": (994000, 705376),
    "objects_used": (1133712, 1159008, 1343456),  # the same in both
    "system_heap_used": (4184816, 3933952),  # the map's: 4,184,896 and 3,934,032, the same less one node
    "audio_sample_dmas": ((83, 82), (82, 83)),  # vanilla's then the mod's, at their two moments (not 85)
    "audio_misc_free_min": (208, 160),
    "audio_permanent_used": (98096, 98624),  # 8,400 free in both at the title
    "gfx_used_max": {"polyOpa": (20712, 21000), "polyXlu": (2272, 2344), "overlay": (208, 208)},
}

# The mod's actors that are in every scene (each one's overlay and instance off the actors' heap there, beside the
# account above). None now: the mask disguise (ovl_En_Mask_Disguise), once Player's in every scene, is spawned by its
# module only while a mask with a character is worn (z_mod_disguise.c) and lets itself go after. A player can put one
# on anywhere, the tightest moment too (every disguise is allowed in fights), so the memory route's lowest moment wears
# one (route.py STORM_COMPANION_NIGHT) and MEASURED counts its overlay where it matters. Their bytes come from the map,
# never typed in here
EVERY_SCENE_ACTORS = ()


def static_cost(account=STATIC):
    return sum(v for k, v in account.items() if k != "date")


# ---------------------------------------------------------------------------------------------------------------------
# --scenes: what a scene's own rooms bring, by half-day (an estimate, for ordering only)

# The six half-days of the clock, and each one's bit in an actor entry's half-day mask (Actor_SpawnSetupActors: day 1
# is bit 7, night 1 bit 6, ... ; 0x2AA is every day, 0x155 every night, 0x3FF all of them)
HALF_DAYS = [(f"{'night' if night else 'day'} {day}", day, night) for day in (1, 2, 3) for night in (False, True)]


def half_day_bit(day, night):
    return 1 << (8 - 2 * day) if night else 1 << (9 - 2 * day)


def room_buffer(room_sizes, transitions):
    """The room buffer's size (Room_SetupFirstRoom, src/code/z_room.c): the largest room, or the largest pair of rooms a
    transition actor joins ((front, back) rooms, -1 for none) if larger"""
    size = max(room_sizes, default=0)
    for front, back in transitions:
        a = 0 if front < 0 else room_sizes[front]
        b = 0 if back < 0 else room_sizes[back]
        size = max(size, a + b if front != back else a)
    return size


def overlay_sizes(decomp):
    """{ovl_*: bytes in RAM} of every actor overlay: the build's map's when there is one, else the vanilla game's
    (tools/disasm/n64-us/file_addresses.csv's VRAM ranges)"""
    decomp = Path(decomp)
    build_map = decomp / "build/n64-us/mm-n64-us.map"
    if build_map.exists():
        import check_memory  # noqa: PLC0415 - (it imports this file)
        symbols, _ = check_memory.read_map(build_map.read_text(errors="replace"))
        return {name[1:-len("SegmentStart")]: check_memory.segment_size(symbols, name[1:-len("SegmentStart")])
                for name in symbols if name.startswith("_ovl_") and name.endswith("SegmentStart")}
    rows = [line.split(",") for line in (decomp / "tools/disasm/n64-us/file_addresses.csv").read_text().splitlines()[1:]]
    return {row[0]: int(nxt[5], 16) - int(row[5], 16) for row, nxt in zip(rows, rows[1:])
            if row[0].startswith("ovl_") and row[5] and nxt[5]}


def scene_loads(decomp, scene, sizes=None, names=False):
    """What a scene of the game's brings by its rooms' actor lists: ({layer: {half-day: (actors, overlays, overlay
    bytes)}}, its scene file's bytes, its room buffer), or None for a scene with no file in the extracted ROM. A scene of
    several rooms sums every room's actors (an upper bound: only one or two rooms are loaded at a time). With `names`,
    each half-day's second number is the set of its overlays' names"""
    import scenekit  # noqa: PLC0415
    sizes = overlay_sizes(decomp) if sizes is None else sizes
    base = scenekit.baserom(decomp)
    entry = scenekit.scenes(decomp).get(scene)
    if base is None or entry is None or not (Path(base) / entry[1]).exists():
        return None
    by_id = {i: name for name, (i, name, overlay) in scenekit.actors(decomp).items() if overlay}
    data = scenekit.read_scene(base, entry[1])
    layers = {}
    for layer in sorted(set(data["layers"]) | {k for room in data["rooms"] for k in room}):
        layers[layer] = {}
        for label, day, night in HALF_DAYS:
            bit = half_day_bit(day, night)
            count, overlays = 0, set()
            for room in data["rooms"]:
                for actor in (room.get(layer) or room.get(0) or {}).get("actors", []):
                    if actor["half_days"] & bit:
                        count += 1
                        if actor["id"] in by_id:
                            overlays.add(f"ovl_{by_id[actor['id']]}")
            layers[layer][label] = (count, overlays if names else len(overlays),
                                    sum(sizes.get(o) or 0 for o in overlays))
    room_sizes = [(Path(base) / f"{entry[1]}_room_{r:02}").stat().st_size
                  if (Path(base) / f"{entry[1]}_room_{r:02}").exists() else 0 for r in range(len(data["rooms"]))]
    buffer = max(room_buffer(room_sizes, [t["rooms"] for t in info["transitions"]])
                 for info in data["layers"].values())
    return layers, len(data["data"]), buffer


def route_scenes():
    """The scenes the play test's memory route measures (its memory_scenario lines), in its order"""
    text = (HERE / "playtest/route.py").read_text()
    # (Its code is in its parts, route_parts/, in route.py's _PARTS order)
    parts = re.search(r"^_PARTS = \((.*?)\)", text, re.M | re.S)
    text += "".join((HERE / "playtest/route_parts" / name).read_text()
                    for name in re.findall(r'"([\w.]+)"', parts.group(1)))
    out = []
    for name in re.findall(r'"ENTR_SCENE_\w+",\s*"(SCENE_\w+)"', text):
        if name not in out:
            out.append(name)
    return out


def show_scenes(decomp, names):
    import scenekit  # noqa: PLC0415
    if scenekit.baserom(decomp) is None:
        print("== mod_memory.py --scenes: skipped: no extracted ROM (scripts/build.sh with the user's ROM)")
        return
    sizes = overlay_sizes(decomp)
    build_map = Path(decomp) / "build/n64-us/mm-n64-us.map"
    if build_map.exists():
        import check_memory  # noqa: PLC0415
        symbols, placed = check_memory.read_map(build_map.read_text(errors="replace"))
        out = check_memory.account(symbols, placed, HERE.parent)
        heap, kal, whose = out["system_heap"], out["kaleido_area"], "this build's map"
    else:
        heap, kal, whose = VANILLA_SYSTEM_HEAP - static_cost(), VANILLA_KALEIDO_AREA, "the vanilla game's less STATIC"
    print(f"What each scene's rooms bring, by half-day (an estimate, for ordering only: what's left is {whose}'s "
          "left_for_scene less the scene file, the room buffer and the heaviest half-day's overlays, and it reads 300 "
          "to 400 KB above the emulator's free total: Termina Field 404 KB, the Laundry Pool 359, Clock Town 297 to "
          "333, the Milk Bar 296; actors' instances and what they allocate aren't in it)")
    rows = []
    every = sorted(scenekit.scenes(decomp))
    for name in (names or route_scenes()) + ([] if names else every):
        loads = scene_loads(decomp, name, sizes)
        if loads is None:
            if names:
                print(f"  {name}: no such scene with a file in the extracted ROM")
            continue
        layers, file_size, buffer = loads
        heaviest = max(b for halves in layers.values() for _, _, b in halves.values())
        left = left_for_scene(heap, kal, name) - file_size - buffer - heaviest
        if names or name in route_scenes() and not any(r[0] == name for r in rows):
            print(f"  {name}: scene file {file_size}, room buffer {buffer}, estimated left {left}")
            for layer, halves in layers.items():
                if len(set(halves.values())) == 1:
                    (a, o, b), = set(halves.values())
                    print(f"    layer {layer}: every half-day {a} actors, {o} overlays, {b} bytes")
                    continue
                print(f"    layer {layer}: " + "; ".join(f"{label} {a}/{o}/{b}" for label, (a, o, b) in halves.items())
                      + " (actors/overlays/bytes)")
        if not any(r[0] == name for r in rows):
            rows.append((name, left, heaviest))
    if not names:
        print("  every scene, tightest first (estimated left; the heaviest half-day's overlay bytes):")
        for name, left, heaviest in sorted(rows, key=lambda r: r[1]):
            print(f"    {name:24} {left:9} {heaviest:9}")


# The half-days the memory route measures each of its scenes at (route.py's MEMORY: its clock() and first() set-ups,
# noon on days 2 and 3 in Clock Town, the first night in the Milk Bar, day 1 and its night in Termina Field), for
# --margin's "other half-days"
MEASURED_HALF_DAYS = {"SCENE_CLOCKTOWER": ("day 1", "day 2", "day 3"), "SCENE_BACKTOWN": ("day 2", "day 3"),
                      "SCENE_TOWN": ("day 2", "day 3"), "SCENE_ICHIBA": ("day 2", "day 3"),
                      "SCENE_MILK_BAR": ("night 1",), "SCENE_00KEIKOKU": ("day 1", "night 1"),
                      "SCENE_30GYOSON": ("day 1",)}


def margin_report(decomp, playtest_json=None):
    import scenekit  # noqa: PLC0415
    decomp = Path(decomp)
    if not (decomp / "build/n64-us/mm-n64-us.map").exists():
        print("== mod_memory.py --margin: skipped: no build's map (scripts/build.sh with the user's ROM)")
        return
    sizes = overlay_sizes(decomp)
    print(f"What MARGIN ({MARGIN} bytes in one free block) is for: what the game can still bring into a moment, "
          "each in a block of its own (sizes in RAM, from the build's map):")
    needs = [(ovl, why, sizes.get(ovl)) for ovl, why in MARGIN_NEEDS]
    for ovl, why, size in sorted(needs, key=lambda n: -(n[2] or 0)):
        print(f"  {ovl:20} {size if size is not None else '?':>7}  {why}")
    known = [n for n in needs if n[2] is not None]
    largest = max(known, key=lambda n: n[2])
    rest = max((n for n in known if n[0] != "ovl_En_Horse"), key=lambda n: n[2])
    print(f"  the largest single: {largest[0]} {largest[2]} ({MARGIN - largest[2]} under the margin, before its "
          f"instance); where Epona is already loaded, {rest[0]} {rest[2]}")
    burst = sum(sizes.get(o) or 0 for o in MARGIN_BURST)
    effects = sorted(((name, size) for name, size in sizes.items() if name.startswith("ovl_Effect_Ss_")),
                     key=lambda e: -e[1])
    print(f"  a burst ({', '.join(MARGIN_BURST)}): {burst} in separate blocks")
    if effects:
        print(f"  the soft sprites' overlays: {len(effects)}, the largest {effects[0][0]} {effects[0][1]}, "
              f"{sum(e[1] for e in effects)} together")
    if scenekit.baserom(decomp) is not None:
        print("What other half-days of the memory route's scenes bring that the measured ones don't (layer 0):")
        for scene in route_scenes():
            loads = scene_loads(decomp, scene, sizes, names=True)
            measured = MEASURED_HALF_DAYS.get(scene)
            if loads is None or not measured or 0 not in loads[0]:
                continue
            halves = loads[0][0]
            seen = set().union(*(halves[h][1] for h in measured))
            for label, (_, overlays, _) in halves.items():
                extra = sorted(overlays - seen, key=lambda o: -(sizes.get(o) or 0))
                if label not in measured and extra:
                    print(f"  {scene} {label}: " + ", ".join(f"{o} {sizes.get(o)}" for o in extra) +
                          f" ({sum(sizes.get(o) or 0 for o in extra)})")
    tightest = MEASURED["arena_largest_min"] if MEASURED else None
    if playtest_json:
        play = json.loads(Path(playtest_json).read_text())
        scenarios = (play.get("memory") or {}).get("scenarios", [])
        print(f"Which needs each scenario of {playtest_json} didn't have loaded at its lowest:")
        for scen in scenarios:
            low = scen.get("lowest") or {}
            loaded = set(low.get("overlays") or [name for name, _ in low.get("largest_overlays", [])])
            had = [ovl for ovl, _, _ in needs if ovl in loaded]
            print(f"  {scen['name']}: {scen.get('arena_largest_min')} in one block; not loaded: " +
                  (f"all but {', '.join(had)}" if had else "any of them") +
                  ("" if low.get("overlays") else " (of the six largest loaded: an older run's playtest.json)"))
        lows = [s["arena_largest_min"] for s in scenarios if s.get("arena_largest_min") is not None]
        tightest = min(lows) if lows else tightest
    mod = sorted(((ovl, sizes.get(ovl)) for ovl in mod_overlay_names() if sizes.get(ovl)), key=lambda o: -o[1])
    print("Not covered by the margin (the mod's own overlays):")
    over = [f"{ovl} {size}" for ovl, size in mod if size > MARGIN]
    print(f"  larger than the margin: {', '.join(over) or 'none'}")
    if tightest is not None:
        unfit = [f"{ovl} {size}" for ovl, size in mod if size > tightest]
        print(f"  larger than the tightest moment's largest block ({tightest}): {', '.join(unfit) or 'none'}")


def mod_overlay_names():
    return sorted(p.name for p in (HERE.parent / "src/overlays/actors").glob("ovl_*") if p.is_dir())


# ---------------------------------------------------------------------------------------------------------------------
# --check: the vanilla numbers against the decomp's own tables and sources


def check(decomp):
    decomp = Path(decomp)
    disasm = decomp / "tools/disasm/n64-us"
    errors = []

    def table(name):
        rows = {}
        for line in (disasm / name).read_text().splitlines()[1:]:
            parts = line.split(",")
            rows.setdefault(parts[0], parts)
        return rows

    def expect(what, got, want):
        if got != want:
            errors.append(f"{what}: the decomp has 0x{got:X}, tools/mod_memory.py says 0x{want:X}")

    files = table("file_addresses.csv")
    expect("code's start (file_addresses.csv)", int(files["code"][5], 16), VANILLA["code_start"])
    names = list(files)
    for ovl, key in (("ovl_kaleido_scope", "kaleido_scope"), ("ovl_player_actor", "player_actor")):
        nxt = names[names.index(ovl) + 1]
        expect(f"{ovl}'s size in RAM (file_addresses.csv)", int(files[nxt][5], 16) - int(files[ovl][5], 16),
               VANILLA[key])
    for csv, key in (("files_boot.csv", "boot_end"), ("files_code.csv", "code_end")):
        last = [line.split(",") for line in (disasm / csv).read_text().splitlines() if line.endswith(",.end")]
        if not last:
            errors.append(f"{csv} has no .end line")
        else:
            expect(f"{key} ({csv}'s .end)", int(last[0][1], 16), VANILLA[key])
    m = re.search(r"^gSystemHeap = 0x([0-9A-F]+); // size:0x([0-9A-F]+)", (disasm / "variables.txt").read_text(), re.M)
    if not m:
        errors.append("variables.txt has no gSystemHeap")
    else:
        expect("gSystemHeap (variables.txt)", int(m.group(1), 16), VANILLA["buffers_end"])
        expect("gSystemHeap's size (variables.txt)", int(m.group(2), 16), VANILLA_SYSTEM_HEAP)

    src = decomp / "src/code"
    scene = (src / "z_scene.c").read_text()
    body = scene[scene.index("void Object_InitContext"):]
    body = body[:body.index("objectCtx->numEntries = 0;")]
    found = {}
    for cond, size in re.findall(r"if \(([^{]*)\) \{\s*spaceSize = (\d+) \* 1024;", body):
        for name in re.findall(r"SCENE_\w+", cond):
            found[name] = int(size) * KB
    default = re.search(r"\} else \{\s*spaceSize = (\d+) \* 1024;", body)
    if found != OBJECT_SPACES:
        errors.append(f"the object spaces (Object_InitContext, src/code/z_scene.c) are {found}, not {OBJECT_SPACES}")
    if not default or int(default.group(1)) * KB != OBJECT_SPACE:
        errors.append("the default object space (Object_InitContext, src/code/z_scene.c) isn't OBJECT_SPACE")
    for path, pattern, want, what in (
            ("z_message.c", r"textboxSegment = THA_AllocTailAlign16\(&play->state\.tha, (0x[0-9A-F]+)\)", TEXT_BOX,
             "the text box"),
            ("z_play.c", r"EffectSs_InitInfo\(this, (\d+)\)", SOFT_SPRITES, "the soft sprites"),
            ("sys_matrix.c", r"#define MATRIX_STACK_SIZE (\d+)", MATRIX_STACK, "the matrix stack"),
            ("z_map_exp.c", r"mapSegment = THA_AllocTailAlign16\(&play->state\.tha, (0x[0-9A-F]+)\)", MAP_SEGMENT,
             "the map's segment")):
        m = re.search(pattern, (src / path).read_text())
        if not m:
            errors.append(f"{what}: no longer found in src/code/{path}")
        elif int(m.group(1), 0) != want:
            errors.append(f"{what}: src/code/{path} has {m.group(1)}, tools/mod_memory.py {want}")
    kaleido = (src / "z_kaleido_manager.c").read_text()
    if "THA_AllocTailAlign16(&play->state.tha, largestSize)" not in kaleido:
        errors.append("the kaleido area isn't the larger overlay's size any more (src/code/z_kaleido_manager.c)")
    if MARGIN <= 0 or FLOORS["arena_largest"] != MARGIN:
        errors.append("the play test's floor for the largest free block is the margin")
    found = re.search(r"#define\s+MODBOSS_MEMORY_MARGIN\s+\((\d+)\s*\*\s*1024\)",
                      (HERE.parent / "src/mod_boss_spawn.h").read_text())
    if not found or int(found.group(1)) * 1024 != MARGIN:
        errors.append(f"src/mod_boss_spawn.h's MODBOSS_MEMORY_MARGIN (what ModBoss_RoomForActor keeps free at a press) "
                      f"isn't MARGIN ({MARGIN}): " + (f"it's {int(found.group(1)) * 1024}" if found else "not found as "
                                                       "(N * 1024)"))
    # The kit's room check for an object a player asks for keeps the same margin (ModObjStream_StartIfRoom)
    m = re.search(r"#define MODOBJSTREAM_MARGIN \((\d+) \* 1024\)", (HERE.parent / "src/mod_objstream.h").read_text())
    if not m or int(m.group(1)) * KB != MARGIN:
        errors.append(f"MODOBJSTREAM_MARGIN (src/mod_objstream.h) isn't MARGIN ({MARGIN}): the kit's room check for a "
                      "stream keeps what the play test's floor does")
    for ovl in EVERY_SCENE_ACTORS:
        if not (HERE.parent / "src/overlays/actors" / ovl).is_dir():
            errors.append(f"EVERY_SCENE_ACTORS names {ovl}, not an overlay of the mod's (src/overlays/actors)")
    import scenekit  # noqa: PLC0415
    table = {f"ovl_{name}" for _, name, overlay in scenekit.actors(decomp).values() if overlay}
    for ovl in [o for o, _ in MARGIN_NEEDS] + list(MARGIN_BURST):
        if ovl not in table:
            errors.append(f"MARGIN_NEEDS names {ovl}, not an actor overlay of the decomp's table")
    spare = None
    vanilla = [v - m for v, m, _, _ in VANILLA_MEASURED["scenes"].values()]
    if (decomp / "build/n64-us/mm-n64-us.map").exists():
        import check_memory  # noqa: PLC0415
        symbols, placed = check_memory.read_map((decomp / "build/n64-us/mm-n64-us.map").read_text(errors="replace"))
        apart = f"{min(vanilla)}" if min(vanilla) == max(vanilla) else f"{min(vanilla)} to {max(vanilla)}"
        print(f"== the vanilla build measured ({VANILLA_MEASURED['date']}): the actors' heap {apart} smaller in "
              "the mod's; this build's map: "
              f"{check_memory.account(symbols, placed, HERE.parent)['cost']} (every scene's, its nodes aside)")
        # The pause menu's own code (the pouch's and the blade slot's: the overlay kit src/kit/mod_pause_slots.inc.c,
        # which its overlay includes) is free only while the pause menu's overlay stays smaller than Player's: the
        # kaleido area is the larger of the two (z_kaleido_manager.c, checked above), so a byte past Player's would come
        # off every scene's actors
        kal = check_memory.segment_size(symbols, "ovl_kaleido_scope")
        player = check_memory.segment_size(symbols, "ovl_player_actor")
        if kal is None or player is None:
            errors.append("the build's map has no ovl_kaleido_scope or ovl_player_actor")
        elif kal >= player:
            errors.append(f"the pause menu's overlay ({kal} bytes, the build's map) isn't smaller than Player's "
                          f"({player}): the kaleido area grows with it, and the pause menu's own code "
                          "(src/kit/mod_pause_slots.inc.c) costs every scene's actors")
        else:
            print(f"== the pause menu's overlay is {player - kal} bytes smaller than Player's ({kal} of {player}, the "
                  "build's map): its own code (src/kit/mod_pause_slots.inc.c) costs the kaleido area nothing")
        sizes = overlay_sizes(decomp)
        largest = max((sizes.get(o) or 0, o) for o, _ in MARGIN_NEEDS)
        spare = MARGIN - largest[0]
        if spare <= 0:
            errors.append(f"the largest thing the game can still bring, {largest[1]} ({largest[0]} bytes, the build's "
                          f"map), doesn't fit the margin of {MARGIN}: MARGIN is for it (mod_memory.py --margin)")
        # The boss kit tells a title card in the ROM only (src/static/mod_title_static.c) by its address, and the HUD a
        # hint (src/static/mod_hint_static.c): each file's link addresses must be past the RAM's end (8 MB), where no
        # pointer into RAM can be (z_mod_boss_show.c, z_mod_hud.c)
        for seg, what, kit in (("mod_title_static", "title cards", "the boss kit"),
                               ("mod_hint_static", "hints", "the HUD")):
            span = (symbols.get(f"_{seg}SegmentStart"), symbols.get(f"_{seg}SegmentEnd"))
            if None in span or span[0] < RAM_END:
                errors.append(f"the {what}' ROM file ({seg}) isn't linked past the RAM's end (0x{RAM_END:08X}): "
                              f"{kit} couldn't tell its {what} from ones in RAM")
    for e in errors:
        print(f"error: memory budget: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== the memory budget's vanilla numbers match the decomp: system heap {VANILLA_SYSTEM_HEAP}, play's arena "
          f"{play_arena(VANILLA_SYSTEM_HEAP, True)}, every scene's {sum(s for _, s in every_scene(VANILLA_KALEIDO_AREA))}; "
          f"MARGIN_NEEDS names {len(MARGIN_NEEDS)} real overlays" +
          (f", the largest {spare} under the margin (the build's map)" if spare is not None else ""))


# ---------------------------------------------------------------------------------------------------------------------
# The ROM's room: not RAM, but the cartridge's. The pieces of other games (src/mod_foreign.def: docs/how-it-works.md,
# "Pieces of other games: the fill") are holes stored uncompressed, which the patcher fills in place, so each takes its
# whole size in the ROM; the decomp's compress.py pads the ROM to a multiple of ROM_STEP, so past 32 MiB it is 40. The
# pieces' total is read from the def's lines, and the room from a built ROM's own file table: never a number by hand.

MB = 1024 * KB
ROM_STEP = 8 * MB  # compress.py's pad_to_multiple_of
# The largest ROM the mod's players' emulators and flash carts take (ares, simple64, RMG, Project64, mupen64plus, the
# EverDrive X7 all take 64 MiB): tools/check_foreign.py fails a built ROM past it
ROM_MAX = 64 * MB
# The trial build's pad (tools/kit.py trial; never in the mod's own ROM): a file of zeros, uncompressed, before the
# mod's scenes and objects, more than the room a build leaves under 32 MiB (this file's "The ROM:" line, after a build),
# so the fill's proof piece's hole lies past 32 MiB and its play test step loads it from there, as the game will load
# its pieces once they take the ROM to 40 MiB. The step fails when the hole isn't past 32 MiB: raise it then
TRIAL_ROM_PAD = 1 * MB


def foreign_total(mod=HERE.parent):
    """(pieces, bytes) of src/mod_foreign.def's lines: their holes, uncompressed in the ROM"""
    path = Path(mod) / "src/mod_foreign.def"
    sizes = [int(v, 0) for v in re.findall(r"^DEFINE_FOREIGN\(.*,\s*(0x[0-9A-Fa-f]+|\d+)\s*\)\s*$",
                                            path.read_text(), re.M)] if path.exists() else []
    return len(sizes), sum(sizes)


def rom_room(rom, mod=HERE.parent):
    """A built ROM's room: {size, end (where its last file ends), free (to its size), free_max (to ROM_MAX), pieces,
    pieces_bytes}"""
    import fillkit  # noqa: PLC0415 - the patcher's file table reader (beside this file)

    end = 0
    for vs, ve, rs, re_ in fillkit.dma_entries(rom):
        if rs == 0xFFFFFFFF or ve <= vs:
            continue
        end = max(end, re_ if re_ else rs + (ve - vs))
    pieces, total = foreign_total(mod)
    return {"size": len(rom), "end": end, "free": len(rom) - end, "free_max": ROM_MAX - end, "pieces": pieces,
            "pieces_bytes": total}


def rom_room_line(room):
    return (f"{room['size'] >> 20} MiB, its files ending at 0x{room['end']:X}: {room['free']} bytes free in it "
            f"({room['free'] / MB:.2f} MiB; {room['free_max'] / MB:.2f} MiB under the {ROM_MAX >> 20} MiB most), "
            f"its files holding the {room['pieces']} piece(s) of other games' holes, {room['pieces_bytes']} bytes "
            f"uncompressed")


# ---------------------------------------------------------------------------------------------------------------------
# What the budgets are, and the MEASURED block for a CI run or scripts/measure.sh


def show():
    kept = system_heap_kept(True)
    arena = play_arena(VANILLA_SYSTEM_HEAP, True)
    fixed = every_scene(VANILLA_KALEIDO_AREA)
    print(f"The vanilla game's RAM: code {VANILLA_CODE} bytes with its .bss, dmadata {VANILLA_DMADATA}, buffers "
          f"{VANILLA_BUFFERS}, the system heap {VANILLA_SYSTEM_HEAP} (0x{VANILLA['buffers_end']:08X} to "
          f"0x{FRAMEBUFFERS:08X})")
    for what, size in kept:
        print(f"  {size:9}  {what}")
    print(f"  {arena:9}  the play state's arena (what's left, less a node)")
    for what, size in fixed:
        print(f"  {size:9}  {what}")
    for name in ("SCENE_00KEIKOKU", "SCENE_CLOCKTOWER", "SCENE_MILK_BAR", None):
        space = OBJECT_SPACES.get(name, OBJECT_SPACE)
        left = left_for_scene(VANILLA_SYSTEM_HEAP, VANILLA_KALEIDO_AREA, name, True)
        print(f"  {space:9}  the object space of {name or 'any other scene'}: {left} left for its scene file, rooms, "
              f"collision, sky, the interface's textures and the actors' heap")
    print(f"The mod's system heap keeps {WORK_BUFFER_BACK} bytes less (the lo-res work buffer in the high framebuffer's "
          "spare, src/code/graph.c): play's arena that much larger in every scene")
    cost = static_cost()
    print(f"What the mod takes of the actors' heap in every scene (the static account of {STATIC['date']}): {cost} "
          f"bytes ({', '.join(f'{k} {v}' for k, v in STATIC.items() if k != 'date')})")
    print(f"The margin: {MARGIN} bytes in one free block at every scenario's worst moment (the play test's floor)")
    if MEASURED is None:
        print("Measured: not yet (the first CI run after 6.2: mod_memory.py --measured playtest.json memory.json). "
              "Until then the code budget is check_sizes.py's line, the system heap has no floor, and the actor-side "
              "kits are overlay kits")
    else:
        print(f"Measured ({MEASURED['run']}): the lowest largest free block {MEASURED['arena_largest_min']} at "
              f"{MEASURED['at']}; headroom above the margin {headroom()}; code budget {code_budget(None)}; system heap "
              f"floor {system_heap_floor()}; actor-side kits are "
              f"{'overlay kits' if overlay_kits() else 'code-segment modules'}")
    pieces, total = foreign_total()
    built = HERE.parent / "decomp/build/n64-us/mm-n64-us-compressed.z64"
    print(f"The ROM: {pieces} piece(s) of other games, {total} bytes uncompressed (src/mod_foreign.def); the ROM grows "
          f"in steps of {ROM_STEP >> 20} MiB, to {ROM_MAX >> 20} MiB at most" +
          (f"; the built ROM is {rom_room_line(rom_room(built.read_bytes()))}" if built.exists() else
           " (a build's own room: scripts/build.sh, then this again)"))
    if NEXT_RUN:
        print(f"For the next CI run: {NEXT_RUN}")


def measured_refusal(play, build):
    """Why a run can't set MEASURED, or None: a moment it didn't measure (its heaviest are last, so a run cut short has
    a lowest largest block that's too high, and every budget too generous; one skipped as not for the ROM played, a
    moment of another game's pieces on a ROM without them, isn't missing), a step that failed or a run that didn't
    finish (under the floor is the one failure taken: it says how short the margin is), or its two files of two builds
    (playtest.json's code segment, from the ELF, against memory.json's, from the map)"""
    import route  # noqa: PLC0415 - the play test's memory route (it imports this file)

    mem = play.get("memory") or {}
    if play.get("route") != "normal" or mem.get("arena_largest_min") is None:
        return "not a normal route's run with its memory measured"
    failure = play.get("failure") or {}
    if play.get("result") not in ("pass", "fail") or (play["result"] == "fail" and failure.get("kind") != "memory"):
        return (f"the run's result is {play.get('result')!r}" +
                (f" ({failure.get('kind')} at {failure.get('step')}: {failure.get('message')})" if failure else "") +
                ": only a run that passed, or failed under the memory floor, sets the budgets")
    # (A step for another ROM than the one played, its needs or without unmet, is a named skip of that kind, never a
    # failure: a run without Ocarina of Time's pieces measures every moment but the ones that need them)
    unfilled = {s["name"] for s in play.get("steps", []) if s.get("result") == "skip" and s.get("skip_kind") == "rom"}
    failed = [s["name"] for s in play.get("steps", []) if s.get("result") != "pass" and s["name"] not in unfilled]
    if failed:
        return f"steps failed ({', '.join(failed)}): only a run whose every step passed sets the budgets"
    seen = {s.get("name"): s for s in mem.get("scenarios", [])}
    # (A step that measures a moment it isn't named after names it: the third boss's fight measures himself out of his
    # colossus)
    missing = [step.moment or step.name for step in route.memory_moments()
               if step.name not in unfilled and
               (seen.get(step.moment or step.name) or {}).get("arena_largest_min") is None]
    if missing:
        return f"moments of the memory route not measured ({', '.join(missing)})"
    ours, theirs = (play.get("build") or {}).get("code_segment"), build.get("code")
    if ours is None or ours != theirs:
        return (f"the two files aren't of one build: the play test's code segment is {ours}, the map's {theirs} "
                "(take both from the same run)")
    return None


def measured_changes(block):
    """What a MEASURED block would make of the budgets against today's: {"code_budget", "system_heap_floor",
    "overlay_kits"}, each (now, would be), and "changed" (whether any differs, so the block is pasted)"""
    room = block["arena_largest_min"] - MARGIN
    would = {"code_budget": (block["code"] + room) & ~0xF,
             "system_heap_floor": None if block.get("system_heap") is None else block["system_heap"] - room,
             "overlay_kits": room < AMPLE}
    now = {"code_budget": code_budget(None), "system_heap_floor": system_heap_floor(), "overlay_kits": overlay_kits()}
    out = {k: (now[k], would[k]) for k in would}
    out["changed"] = any(a != b for a, b in out.values())
    return out


def measured(playtest_jsons, memory_json):
    if isinstance(playtest_jsons, (str, Path)):
        playtest_jsons = [playtest_jsons]
    build = json.loads(Path(memory_json).read_text())
    accepted, reasons = [], []  # (path, report) and "path: why"
    for path in playtest_jsons:
        try:
            play = json.loads(Path(path).read_text())
        except (OSError, ValueError) as e:
            why = f"can't be read ({e})"
        else:
            why = measured_refusal(play, build)
        if why is None:
            accepted.append((path, play))
        else:
            reasons.append(f"{path}: {why}")
            if len(playtest_jsons) > 1:
                print(f"note: {path} skipped: {why}", file=sys.stderr)
    if not accepted:
        if len(playtest_jsons) == 1:
            raise SystemExit(f"error: {playtest_jsons[0]}: no MEASURED block from this run: {why}")
        raise SystemExit("error: no MEASURED block from these runs: " + "; ".join(reasons))
    playtest_json, play = min(accepted, key=lambda a: a[1]["memory"]["arena_largest_min"])
    block = measured_block(play, build)
    # Each moment's lowest of the runs, not the lowest run's (a moment may read lower in another run: its room per
    # moment, check_sizes.py's, is never the optimistic one)
    for _, other in accepted:
        for name, scen in measured_block(other, build)["scenarios"].items():
            if name not in block["scenarios"] or scen["largest_min"] < block["scenarios"][name]["largest_min"]:
                block["scenarios"][name] = scen
    print_measured(block)
    if len(accepted) > 1:
        print(f"# the lowest of {len(accepted)} runs: {playtest_json}", file=sys.stderr)
        lows = {}
        for _, p in accepted:
            for s in (p.get("memory") or {}).get("scenarios", []):
                if s.get("arena_largest_min") is not None:
                    lows.setdefault(s["name"], []).append(s["arena_largest_min"])
        for name, values in lows.items():
            if min(values) != max(values):
                print(f"# {name}: {min(values)} to {max(values)} across the runs", file=sys.stderr)
    changes = measured_changes(block)
    if changes["changed"]:
        print("changed: paste the block over MEASURED and update the numbers CLAUDE.md and the docs quote (" +
              ", ".join(f"{k} {v[0]} -> {v[1]}" for k, v in changes.items() if k != "changed" and v[0] != v[1]) + ")",
              file=sys.stderr)
    else:
        kits = "overlay kits" if changes["overlay_kits"][0] else "code-segment kits"
        print(f"unchanged: nothing to paste (budget {changes['code_budget'][0]}, floor "
              f"{changes['system_heap_floor'][0]}, {kits})", file=sys.stderr)
    return changes


def measured_block(play, build):
    """The MEASURED block of a run's playtest.json and memory.json (already read in, measured_refusal None)"""
    mem = play.get("memory", {})
    mods = set(build.get("overlays") or {})
    scenarios = {}
    for scen in mem.get("scenarios", []):
        if scen.get("arena_largest_min") is None:
            continue
        low = scen.get("lowest") or {}
        if "mod_overlays" in low:
            names = [name for name, _ in low["mod_overlays"]]
        else:
            names = [name for name, _ in low.get("largest_overlays", []) if name in mods]
        scenarios[scen["name"]] = {"largest_min": scen["arena_largest_min"], "overlays": names}
    block = {
        "run": f"{build.get('run', 'Build patch run ?')}: normal route",
        "arena_largest_min": mem["arena_largest_min"],
        "at": mem.get("arena_largest_min_at", ""),
        "system_heap": build["system_heap"],
        "kaleido_area": build["kaleido_area"],
        "code": build["mod_code"],
        "overlays": build.get("overlays") or {},
        "scenarios": scenarios,
        # The audio heap's lowest (the play test's: bytes, bytes and DMA buffers)
        "audio_misc_free_min": mem.get("audio_misc_free_min"),
        "audio_permanent_free_min": mem.get("audio_permanent_free_min"),
        "audio_sample_dmas_min": mem.get("audio_sample_dmas_min"),
    }
    # The engine's limits at their highest on the run (engine-limits-high-water): printed beside the block, from the run
    highs = {key: mem[key] for key in LIMITS if mem.get(key) is not None}
    for key in CEILINGS:
        if key.endswith("_free") and mem.get(key + "_min") is not None:
            highs[key + "_min"] = mem[key + "_min"]
    if highs:
        block["highs"] = highs
    return block


def print_measured(block):
    print("MEASURED = {")
    for key, value in block.items():
        if isinstance(value, dict):
            print(f"    {json.dumps(key)}: {{")
            for k, v in value.items():
                print(f"        {json.dumps(k)}: {json.dumps(v)},")
            print("    },")
        else:
            print(f"    {json.dumps(key)}: {json.dumps(value)},")
    print("}")
    room = block["arena_largest_min"] - MARGIN
    print(f"# headroom above the margin: {room}; the code budget would be {(block['code'] + room) & ~0xF}, the "
          f"system heap's floor {block['system_heap'] - room}; the actor-side kits "
          f"{'overlay kits' if room < AMPLE else 'code-segment modules'}", file=sys.stderr)


def main():
    args = sys.argv[1:]
    if not args:
        show()
    elif len(args) == 2 and args[0] == "--check":
        check(args[1])
    elif len(args) >= 2 and args[0] == "--scenes":
        show_scenes(Path(args[1]), args[2:])
    elif len(args) in (2, 3) and args[0] == "--margin":
        margin_report(Path(args[1]), args[2] if len(args) == 3 else None)
    elif len(args) >= 3 and args[0] == "--measured":
        measured(args[1:-1], args[-1])
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
