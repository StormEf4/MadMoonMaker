"""
The runtime's core (maker/README.md, "What the core gives every part"): the maker module (src/code/z_mod_maker.c:
the pool read, the scenes pointed at a project's, records, places, flags, messages), the maker's four scenes with
thirty-two entrances each, its flags, the pool as the last file of the ROM layout, the file table's rows for a
project's scene and room files, the message lookup's hook, and the place module's room for a project's places.
"""

import re
import sys

# Every item of the game's Link can be given (its get-item table's, z_player.c), but its maps and compasses, tied to its
# own dungeons, a skull token (counted for its own houses) and what's stolen and bought back. What fills a bottle (a
# potion alone, a fish, a big poe) needs an empty one
GETS = [
    "GI_RUPEE_GREEN", "GI_RUPEE_BLUE", "GI_RUPEE_10", "GI_RUPEE_RED", "GI_RUPEE_PURPLE", "GI_RUPEE_SILVER",
    "GI_RUPEE_HUGE", "GI_WALLET_ADULT", "GI_WALLET_GIANT", "GI_RECOVERY_HEART", "GI_HEART_PIECE",
    "GI_HEART_CONTAINER", "GI_MAGIC_JAR_SMALL", "GI_MAGIC_JAR_BIG", "GI_BOMBS_1", "GI_BOMBS_5", "GI_BOMBS_10",
    "GI_BOMBS_20", "GI_BOMBS_30", "GI_BOMB_BAG_20", "GI_BOMB_BAG_30", "GI_BOMB_BAG_40", "GI_BOMBCHUS_1",
    "GI_BOMBCHUS_5", "GI_BOMBCHUS_10", "GI_BOMBCHUS_20", "GI_POWDER_KEG", "GI_DEKU_STICKS_1", "GI_DEKU_NUTS_1",
    "GI_DEKU_NUTS_5", "GI_DEKU_NUTS_10", "GI_MAGIC_BEANS", "GI_ARROWS_10", "GI_ARROWS_30", "GI_ARROWS_40",
    "GI_ARROWS_50", "GI_QUIVER_30", "GI_QUIVER_40", "GI_QUIVER_50", "GI_ARROW_FIRE", "GI_ARROW_ICE",
    "GI_ARROW_LIGHT", "GI_SHIELD_HERO", "GI_SHIELD_MIRROR", "GI_SWORD_KOKIRI", "GI_SWORD_RAZOR",
    "GI_SWORD_GILDED", "GI_SWORD_GREAT_FAIRY", "GI_HOOKSHOT", "GI_LENS_OF_TRUTH", "GI_PICTOGRAPH_BOX",
    "GI_OCARINA_OF_TIME", "GI_BOMBERS_NOTEBOOK", "GI_BOTTLE", "GI_POTION_RED_BOTTLE", "GI_MILK_BOTTLE",
    "GI_CHATEAU_BOTTLE", "GI_GOLD_DUST", "GI_POTION_RED", "GI_POTION_GREEN", "GI_POTION_BLUE", "GI_FAIRY",
    "GI_MILK", "GI_CHATEAU", "GI_FISH", "GI_BUG", "GI_POE", "GI_BIG_POE", "GI_SPRING_WATER",
    "GI_HOT_SPRING_WATER", "GI_ZORA_EGG", "GI_MUSHROOM", "GI_SEAHORSE", "GI_HYLIAN_LOACH", "GI_MASK_DEKU",
    "GI_MASK_GORON", "GI_MASK_ZORA", "GI_MASK_FIERCE_DEITY", "GI_MASK_CAPTAIN", "GI_MASK_GIANT",
    "GI_MASK_ALL_NIGHT", "GI_MASK_BUNNY", "GI_MASK_KEATON", "GI_MASK_GARO", "GI_MASK_ROMANI",
    "GI_MASK_CIRCUS_LEADER", "GI_MASK_POSTMAN", "GI_MASK_COUPLE", "GI_MASK_GREAT_FAIRY", "GI_MASK_GIBDO",
    "GI_MASK_DON_GERO", "GI_MASK_KAMARO", "GI_MASK_TRUTH", "GI_MASK_STONE", "GI_MASK_BREMEN", "GI_MASK_BLAST",
    "GI_MASK_SCENTS", "GI_MASK_KAFEIS_MASK", "GI_MOONS_TEAR", "GI_DEED_LAND", "GI_DEED_SWAMP", "GI_DEED_MOUNTAIN",
    "GI_DEED_OCEAN", "GI_ROOM_KEY", "GI_LETTER_TO_MAMA", "GI_LETTER_TO_KAFEI", "GI_PENDANT_OF_MEMORIES",
    "GI_REMAINS_ODOLWA", "GI_REMAINS_GOHT", "GI_REMAINS_GYORG", "GI_REMAINS_TWINMOLD", "GI_TINGLE_MAP_CLOCK_TOWN",
    "GI_TINGLE_MAP_WOODFALL", "GI_TINGLE_MAP_SNOWHEAD", "GI_TINGLE_MAP_ROMANI_RANCH", "GI_TINGLE_MAP_GREAT_BAY",
    "GI_TINGLE_MAP_STONE_TOWER",
]

SCENES = 4  # mod_maker.h's MOD_MAKER_SCENES
SPAWNS = 32  # MOD_MAKER_SPAWNS: all an entrance's 5 bits of spawn have (tools/scenekit.py's SPAWNS_MAX)
# The maker's flags (MOD_MAKER_FLAGS_KEEP, _CYCLE): every place flag of the save's (64 kept, 64 for the cycle) left
# once the runtime's parts have theirs (a person's piece of heart sold, kept; an event solved, for the cycle), less what
# scripts/check.sh's trial copy, built on the runtime, takes after it (two kept: its shopkeeper's sale and its song
# learned; five for the cycle: its event, its enemy kept dead, its person's and its remake's gifts and its voice)
FLAGS_KEEP = 61  # MOD_MAKER_FLAGS_KEEP
FLAGS_CYCLE = 58  # MOD_MAKER_FLAGS_CYCLE

# The stand-in hall's spawns (the description new-scene writes has one): Link's first spawn as the template has it,
# then the rest on the hall's floor (400 by 500), standing, in four rows of eight (a project's own scene has its own
# spawns: these are only the entrances' count, and somewhere to stand in a scene the project hasn't)
SPAWNS_OLD = "spawns=[Spawn((0, 0, FRONT - 10), yaw=180)],"
SPAWNS_NEW = ("spawns=[Spawn((0, 0, FRONT - 10), yaw=180)] + [\n"
              "            Spawn((-175 + 50 * (i % 8), 0, 80 - 100 * (i // 8)), yaw=180, mode=\"PLAYER_START_MODE_B\")\n"
              f"            for i in range({SPAWNS - 1})],")

# The module's row as tools/kit.py new-module writes it (taken out: the runtime's goes above the place module's)
ROW_NEW_MODULE = (r'    // [^\n]*\n    MOD_MODULE\("maker"\)\n        MODHOOK_AT\(onSceneStart, ModMaker_OnSceneStart\), '
                  r'MODHOOK_AT\(onCycleReset, ModMaker_OnCycleReset\),\n        MODHOOK_AT\(frameWorld, '
                  r'ModMaker_UpdateWorld\),\n')
ROW = ("    // The Zelda maker's runtime (mod_maker.h): a project's pool read and the maker's scenes pointed at its own, as\n"
       "    // the first scene is entered, and a test build's start taken there (onSceneEnter, before its file is read), or\n"
       "    // a file's that begins in the project (one opened, onFileLoad, or a new cycle, onCycleReset), its progress kept\n"
       "    // as Link goes on (post); what a new file has past the game's opening (onNewFile); the moon fallen in a test\n"
       "    // build, whose file isn't in the flash (onMoonCrashBefore, onMoonCrashAfter); a\n"
       "    // scene's place records registered as the place module's lines, before the place module's row finds them\n"
       "    // (onSceneStart); the live block written every frame of Play (post, in stopped time too, and drawHud, while\n"
       "    // the game is paused too)\n"
       "    MOD_MODULE(\"maker\")\n"
       "        MODHOOK_AT(onSceneStart, ModMaker_OnSceneStart), MODHOOK_AT(onCycleReset, ModMaker_OnCycleReset),\n"
       "        MODHOOK_AT(onFileLoad, ModMaker_OnFileLoad),\n"
       "        MODHOOK_AT(onMoonCrashBefore, ModMaker_OnMoonCrashBefore),\n"
       "        MODHOOK_AT(onMoonCrashAfter, ModMaker_OnMoonCrashAfter), MODHOOK_AT(post, ModMaker_Post),\n"
       "        MODHOOK_AT(drawHud, ModMaker_DrawHud), MODHOOK_AT(onNewFile, ModMaker_OnNewFile),\n"
       "        MODHOOK_AT(onSceneEnter, ModMaker_OnSceneEnter),\n")

FIND_OLD = """s32 ModHooks_FindMessage(PlayState* play, u16 textId) {
    // No text bank of a mod's own yet: the game's table
    return false;
}"""
FIND_NEW = """s32 ModHooks_FindMessage(PlayState* play, u16 textId) {
    // The Zelda maker's text bank (a project's messages, mod_maker.h), else the game's table
    return ModMaker_FindMessage(play, textId);
}"""

STATIC_SEGMENT = """
// The Zelda maker runtime's table (src/static/mod_maker_static.c): which build of the runtime this is, and where the
// pool is, found by makerkit by its magic
beginseg
    name "mod_maker_static"
    include "$(BUILD_DIR)/src/static/mod_maker_static.o"
endseg
"""

# The pool last in the ROM layout: its include after every other of the mod's (decomp/spec/spec, saved into the patch)
SPEC_LAST = '#include "spec/mod_objects.inc"\n'
SPEC_POOL = ('#include "spec/mod_objects.inc"\n\n'
             "// Mod: the Zelda maker's pool, the very last file (the maker's runtime only: maker/runtime/spec/mod_maker.inc)\n"
             '#include "spec/mod_maker.inc"\n')

# The file table's rows for a project's files (mod_maker.h's MOD_MAKER_FILE_ROWS): its padding after its end made that
# many rows longer, zeros (a line of the vanilla src/dmadata/dmadata.c, saved into the patch). DmaMgr reads the table
# up to its first row whose vromEnd is 0, so rows of zeros after it are never read; makerkit writes a project's rows
# from the end's row on, and the end after them (maker/makerkit/rom.py)
DMA_INCLUDE_OLD = '#include "z64dma.h"\n'
DMA_INCLUDE_NEW = '#include "z64dma.h"\n#include "mod_maker.h"\n'
DMA_PAD_OLD = "u8 sDmaDataPadding[0xF0] = { 0 };"
DMA_PAD_NEW = ("// Mod: the Zelda maker's file rows (its runtime only, maker/runtime/parts/core.py): zeros after the table's end,\n"
               "// where makerkit writes the rows of a project's scene and room files, and the end after them\n"
               "u8 sDmaDataPadding[0xF0 + MOD_MAKER_FILE_ROWS * sizeof(DmaEntry)] = { 0 };")


# The project's own objects (mod_maker.h's MOD_MAKER_OBJECTS): empty lines at the very end of the game's object table,
# past the kit's own, which z_mod_maker.c gives their files
OBJECTS_OLD = '#include "mod_objects.def"\n'
OBJECTS_NEW = ("#include \"mod_objects.def\"\n\n"
               "// The Zelda maker's (its runtime only, maker/runtime/parts/core.py): a project's own objects, empty until\n"
               "// z_mod_maker.c gives them their files (mod_maker.h's MOD_MAKER_OBJECTS)\n")


# The place module's scene lines (z_mod_place.c's SCENE_LINES_MAX, the kit's own lines a scene can have): as many
# more again as the maker registers for one (mod_maker.h's MOD_MAKER_SCENE_LINES), so a project's places all count
# beside the kit's own; written as a number, which tools/check_places.py reads
PLACE_LINES = r"^#define SCENE_LINES_MAX (\d+)$"
PLACE_LINES_NEW = ("// The Zelda maker's places (its runtime only, maker/runtime/parts/core.py): the kit's {kit} and a project's,\n"
                   "// registered for the scene (ModPlace_AddLines), as many more as the maker registers (mod_maker.h's\n"
                   "// MOD_MAKER_SCENE_LINES, {maker})\n"
                   "#define SCENE_LINES_MAX {total}")


# The maker's flags' place flags, flag n's the nth (z_mod_maker.c's sFlagRows), written as core.py writes their rows
FLAG_ROWS = ("// Written by maker/runtime/parts/core.py: the maker's flags' place flags (mod_maker.h's MOD_MAKER_FLAGS, the\n"
             "// kept ones and then the cycle's: their rows of the save-flag registry, tools/mod_flags.py), flag n's the nth,\n"
             "// for z_mod_maker.c's sFlagRows\n"
             "#ifndef MOD_MAKER_FLAG_ROWS_H\n#define MOD_MAKER_FLAG_ROWS_H\n\n"
             "#define MOD_MAKER_FLAG_ROWS_KEEP {keep}\n#define MOD_MAKER_FLAG_ROWS_CYCLE {cycle}\n"
             "#define MOD_MAKER_FLAG_ROWS \\\n{rows}\n\n#endif\n")


# The play test's maker routes' parts (tools/playtest/route_parts/: maker.py, the helpers every part's route uses and the
# core's route, maker_core; maker_rooms.py; maker_start.py, a test build's start, maker_start; maker_smoke.py, the
# smoke test's route, maker_smoke)
ROUTE_PARTS = ["maker.py", "maker_begin.py", "maker_rooms.py", "maker_start.py", "maker_smoke.py"]


def commands(kit):
    kit.kit("new-module", "maker", "--about", "the Zelda maker's runtime: a project's pool, scenes, records, places, "
            "flags and messages")
    for n in range(SCENES):
        kit.kit("new-scene", f"mod_maker_{n}", "--rooms", "1", "--dungeon", "--title", f"Maker Hall {n + 1}",
                "--manual-by-kit", "part", "--about",
                f"the Zelda maker's scene {n}: a project's own scene file in the pool, else this stand-in hall")
        kit.edit(f"tools/scenes/mod_maker_{n}.py", SPAWNS_OLD, SPAWNS_NEW)
        kit.kit("scene-files", f"mod_maker_{n}")


def place_rows(kit):
    """The maker's flags: FLAGS_KEEP keep rows and FLAGS_CYCLE cycle rows of the save-flag registry's place flags, on the
    first free bits, and src/mod_flags.h written again"""
    sys.path.insert(0, str(kit.path("tools")))
    import mod_flags  # noqa: E402 (the copy's registry, as it is now)

    text = kit.read("tools/mod_flags.py")
    m = re.search(r"^PLACES = \[\n(.*?)^\]\n", text, re.S | re.M)
    if not m:
        raise SystemExit("core: can't find PLACES in tools/mod_flags.py")
    rows = ""
    names = []
    for lifetime, count, word in ((mod_flags.KEEP, FLAGS_KEEP, "KEEP"), (mod_flags.CYCLE, FLAGS_CYCLE, "CYCLE")):
        free = mod_flags.free_places(mod_flags.PLACES, lifetime)
        if len(free) < count:
            raise SystemExit(f"core: the save-flag registry has {len(free)} {lifetime} place flags left, not {count}")
        for i in range(count):
            names.append(f"MOD_PLACE_FLAG_MAKER_{word}_{i:02}")
            rows += (f'    place("{names[-1]}", {free[i]}, {word}, "maker",\n'
                     f'          "The Zelda maker\'s flag {i + (0 if word == "KEEP" else FLAGS_KEEP)}: a project\'s, '
                     f'{"kept" if word == "KEEP" else "for the cycle"}"),\n')
    at = m.end() - len("]\n")
    kit.write("tools/mod_flags.py", text[:at] + rows + text[at:])
    kit.run(sys.executable, "tools/mod_flags.py")
    kit.write("src/mod_maker_flag_rows.h", FLAG_ROWS.format(
        keep=FLAGS_KEEP, cycle=FLAGS_CYCLE,
        rows=" \\\n".join("    " + ", ".join(names[i:i + 3]) + ("," if i + 3 < len(names) else "")
                           for i in range(0, len(names), 3))))


def edits(kit):
    # The dispatcher's row: above the place module's (its lines registered before the place module's start finds
    # them), on the points it has
    kit.sub("src/code/z_mod_hooks.c", ROW_NEW_MODULE, "")
    kit.sub("src/code/z_mod_hooks.c", r'^((?: *//[^\n]*\n)*) *MOD_MODULE\("place"\)',
            lambda m: ROW + m.group(0))
    kit.edit("src/code/z_mod_hooks.c", FIND_OLD, FIND_NEW)
    # The maker's flags
    place_rows(kit)
    # The place module's room for a project's places
    maker = int(re.search(r"^#define MOD_MAKER_SCENE_LINES (\d+)", kit.read("src/mod_maker.h"), re.M).group(1))
    kit.sub("src/code/z_mod_place.c", PLACE_LINES, lambda m: PLACE_LINES_NEW.format(
        kit=m.group(1), maker=maker, total=int(m.group(1)) + maker))
    # The runtime's table, and the pool last in the ROM layout (a line of the vanilla spec, saved into the patch)
    kit.write("spec/mod_static.inc", kit.read("spec/mod_static.inc") + STATIC_SEGMENT)
    kit.edit("decomp/spec/spec", SPEC_LAST, SPEC_POOL)
    # A project's own objects
    count = int(re.search(r"^#define MOD_MAKER_OBJECTS (\d+)", kit.read("src/mod_maker.h"), re.M).group(1))
    kit.edit("src/mod_object_table.h", OBJECTS_OLD, OBJECTS_NEW + "".join(
        f"DEFINE_OBJECT_UNSET(OBJECT_MAKER_{n})\n" for n in range(count)))
    # The file table's rows for a project's files
    kit.edit("decomp/src/dmadata/dmadata.c", DMA_INCLUDE_OLD, DMA_INCLUDE_NEW)
    kit.edit("decomp/src/dmadata/dmadata.c", DMA_PAD_OLD, DMA_PAD_NEW)
    kit.kit("save-patch")
