"""
The runtime's items (maker/README.md, "Items"): SLOTS pouch items of the kit's item registry, ITEM_MOD_MAKER_0 on,
started by the kit's new-item (each one's line in src/mod_items.def, its pouch flag, its tick box in the item pool,
its line in the ability registry, its stand-in icon and name, its C button's handler in the module maker_item), whose
name, icon and use are a project's records (MOD_MAKER_TABLE_ITEMS: src/mod_maker_item.h); En_Maker_Item, an item
lying for Link or in a chest, and En_Maker_Shot, a press's shots, started by new-actor. Their code is the runtime's own
(maker/runtime/src/code/z_mod_maker_item.c, src/overlays/actors/ovl_En_Maker_Item/ and ovl_En_Maker_Shot/), copied
over what the commands started.

Each slot's line in the ability registry is an asked line (the kit's sAsks, ModAbilityAsk): its columns are the
stand-in's (it can do nothing), and ModMakerItem_Ability answers with its use's flags and its record's fight rule.
"""

import re

# mod_maker_item.h's MOD_MAKER_ITEM_SLOTS: every id of the kit's items left (0xD0 to 0xEF, src/mod_item.h, less the
# blank kit's two: the Developer Kit's and the Journal's), each with a pouch flag (a week event bit: the blank kit
# leaves 49), an entry of the item pool (32 at most, its mask's bits: the kit's two and these) and a "got it" message
SLOTS = 30


def letters(n):
    """Slot n's letters, its stand-in's name: A to Z, then AA on"""
    return (letters(n // 26 - 1) if n >= 26 else "") + chr(ord("A") + n % 26)


# The game's icons a maker item can have by name (MOD_MAKER_ITEM_ICON_GAME): the C button items' and the masks'
# (icon_item_static's, to ITEM_MASK_GIANT), by their names in the decomp's z64item.h
GAME_ICONS = [
    "ITEM_OCARINA_OF_TIME", "ITEM_BOW", "ITEM_ARROW_FIRE", "ITEM_ARROW_ICE", "ITEM_ARROW_LIGHT", "ITEM_BOMB",
    "ITEM_BOMBCHU", "ITEM_DEKU_STICK", "ITEM_DEKU_NUT", "ITEM_MAGIC_BEANS", "ITEM_POWDER_KEG", "ITEM_PICTOGRAPH_BOX",
    "ITEM_LENS_OF_TRUTH", "ITEM_HOOKSHOT", "ITEM_SWORD_GREAT_FAIRY", "ITEM_BOTTLE", "ITEM_POTION_RED",
    "ITEM_POTION_GREEN", "ITEM_POTION_BLUE", "ITEM_FAIRY", "ITEM_DEKU_PRINCESS", "ITEM_MILK_BOTTLE", "ITEM_MILK_HALF",
    "ITEM_FISH", "ITEM_BUG", "ITEM_POE", "ITEM_BIG_POE", "ITEM_SPRING_WATER", "ITEM_HOT_SPRING_WATER", "ITEM_ZORA_EGG",
    "ITEM_GOLD_DUST", "ITEM_MUSHROOM", "ITEM_SEAHORSE", "ITEM_CHATEAU", "ITEM_HYLIAN_LOACH", "ITEM_MOONS_TEAR",
    "ITEM_DEED_LAND", "ITEM_DEED_SWAMP", "ITEM_DEED_MOUNTAIN", "ITEM_DEED_OCEAN", "ITEM_ROOM_KEY", "ITEM_LETTER_MAMA",
    "ITEM_LETTER_TO_KAFEI", "ITEM_PENDANT_OF_MEMORIES", "ITEM_MASK_DEKU", "ITEM_MASK_GORON", "ITEM_MASK_ZORA",
    "ITEM_MASK_FIERCE_DEITY", "ITEM_MASK_TRUTH", "ITEM_MASK_KAFEIS_MASK", "ITEM_MASK_ALL_NIGHT", "ITEM_MASK_BUNNY",
    "ITEM_MASK_KEATON", "ITEM_MASK_GARO", "ITEM_MASK_ROMANI", "ITEM_MASK_CIRCUS_LEADER", "ITEM_MASK_POSTMAN",
    "ITEM_MASK_COUPLE", "ITEM_MASK_GREAT_FAIRY", "ITEM_MASK_GIBDO", "ITEM_MASK_DON_GERO", "ITEM_MASK_KAMARO",
    "ITEM_MASK_CAPTAIN", "ITEM_MASK_STONE", "ITEM_MASK_BREMEN", "ITEM_MASK_BLAST", "ITEM_MASK_SCENTS",
    "ITEM_MASK_GIANT",
]

# The row tools/kit.py new-module wrote for maker_item, and the runtime's: no points (the item registry calls it: its
# lines' C buttons and looks), its MOD_MODULE line alone
ROW_NEW_MODULE = (r'    // [^\n]*\n    MOD_MODULE\("maker_item"\)\n        MODHOOK_AT\(onSceneStart, '
                  r'ModMakerItem_OnSceneStart\), MODHOOK_AT\(onCycleReset, ModMakerItem_OnCycleReset\),\n        '
                  r'MODHOOK_AT\(frameWorld, ModMakerItem_UpdateWorld\),\n')
ROW = ("    // The Zelda maker's items (mod_maker_item.h): the item registry calls it (its lines' C buttons, its looks) and\n"
       "    // the ability registry (its asked lines); its frameInput, a mask's power while it's worn\n"
       "    MOD_MODULE(\"maker_item\")\n"
       "        MODHOOK_AT(frameInput, ModMakerItem_FrameInput),\n")

# The registry's looks (sLooks, z_mod_item.c): each slot's icon and name read from the project's pool
LOOKS_OLD = "    { ITEM_NONE, NULL }, // (Not a look: C89 wants the table to hold one)\n"
LOOKS_NEW = "".join(f"    {{ ITEM_MOD_MAKER_{n}, ModMakerItem_Look }}, // The Zelda maker's items (mod_maker_item.h)\n"
                    for n in range(SLOTS))


# The "got it" boxes new-item writes for the slots (MOD_MAKER_n_TEXT_GOT, the stand-ins'), their defines kept in a
# header of their own as new-item wrote them (the runtime's mod_maker_item.h, copied over new-item's, includes it)
TEXT_GOT = re.compile(r"^(?:// [^\n]*\n)*#define MOD_MAKER_\d+_TEXT_GOT [^\n]*\n", re.M)
TEXT_HEADER = ("#ifndef MOD_MAKER_ITEM_TEXT_H\n#define MOD_MAKER_ITEM_TEXT_H\n\n"
               "// Written by maker/runtime/parts/items.py: the maker items' stand-in \"got it\" boxes, as tools/kit.py new-item\n"
               "// wrote them (a project's item has its own box: its record's aboutText)\n\n{}\n#endif\n")


# The registry's asked lines (sAsks, z_mod_ability.c): each slot's flags and fight rule its record's
ASKS_OLD = "    { 0, 0, NULL }, // (Not a row: C89 wants the table to hold one)\n"
ASKS_NEW = "".join(f"    {{ MOD_ABILITY_ITEM, ITEM_MOD_MAKER_{n}, ModMakerItem_Ability }}, // The Zelda maker's items "
                   "(mod_maker_item.h)\n" for n in range(SLOTS))
ABILITY_INCLUDE_OLD = '#include "mod_item.h"\n'
ABILITY_INCLUDE_NEW = '#include "mod_item.h"\n#include "mod_maker_item.h"\n'

# Each slot's line's isOn (a mask worn: its C button takes it off, past the fight's rules), new-item's NULL
IS_ON = r"(ModMakerItem_UseMaker{n}, MOD_ITEM_KEEPS_HANDS, NULL, [^,]+, 0,\s+)NULL(, MOD_ITEM_ALL_FORMS)"

# The kit's hit sources (ModHit_Source, z_mod_boss_combat.c): the shots' blows, by their bits
SOURCE_OLD = "        // The mod's weapons, which borrow the game's bits: a case each\n"
SOURCE_NEW = ("        // The Zelda maker's items' shots (ovl_En_Maker_Shot): an arrow's, a fire arrow's or a swing's blow\n"
              "        case ACTOR_EN_MAKER_SHOT:\n"
              "            // (A smash's own bit first: its element is only added to it)\n"
              "            return (dmgFlags & DMG_GORON_PUNCH)      ? MOD_SRC_GORON\n"
              "                   : (dmgFlags & DMG_FIRE_ARROW)     ? MOD_SRC_FIRE_ARROW\n"
              "                   : (dmgFlags & DMG_ICE_ARROW)      ? MOD_SRC_ICE_ARROW\n"
              "                   : (dmgFlags & DMG_LIGHT_ARROW)    ? MOD_SRC_LIGHT_ARROW\n"
              "                   : (dmgFlags & DMG_DEKU_NUT)       ? MOD_SRC_NUT\n"
              "                   : (dmgFlags & DMG_ZORA_BOOMERANG) ? MOD_SRC_ZORA\n"
              "                   : (dmgFlags & DMG_SPIN_ATTACK)    ? MOD_SRC_SPIN\n"
              "                                                     : MOD_SRC_ARROW;\n" + SOURCE_OLD)

# The holder of the drops a throw brings back (ModActor_Take), after the kit's last
HOLDER = r"^(    /\* +(\d+) \*/ MOD_ACTOR_HOLD_ICE)( *//[^\n]*\n)"

# The input arbiter's owner of a maker mask's jump on A (ModLink_JumpOnA's idle claim), after the kit's last owner
OWNER_ENUM_OLD = "    MODINPUT_OWNER_BLADE,\n    MODINPUT_OWNER_MAX\n"
OWNER_ENUM_NEW = "    MODINPUT_OWNER_BLADE,\n    MODINPUT_OWNER_MAKER_MASK,\n    MODINPUT_OWNER_MAX\n"
OWNER_LINE_OLD = ('    /* MODINPUT_OWNER_BLADE */ MODINPUT_OWNER_LINE(8, 0, "a blade taking a spin over"),\n'
                  '};\n')
OWNER_LINE_NEW = ('    /* MODINPUT_OWNER_BLADE */ MODINPUT_OWNER_LINE(8, 0, "a blade taking a spin over"),\n'
                  '    // A held to jump high while a mask of the Zelda maker\'s with that power is worn (mod_maker_item.h:\n'
                  '    // ModLink_JumpOnA\'s idle claim, only where A would roll or do nothing): an idle claim, below\n'
                  '    // every situational owner\n'
                  '    /* MODINPUT_OWNER_MAKER_MASK */ MODINPUT_OWNER_LINE(1, 0, "a maker mask\'s jump"),\n'
                  '};\n')


def commands(kit):
    for n in range(SLOTS):
        letter = letters(n)
        # (Its ability line's columns are the stand-in's, which does nothing: no flags, allowed, as no line is limited
        # by default. A project's item's are asked of its record: ModMakerItem_Ability, an asked line)
        kit.kit("new-item", f"MAKER_{n}", "--fight", "allowed", "--module", "maker_item", "--title",
                f"MAKER ITEM {letter}", "--about", f"maker item {letter}")
    defines = TEXT_GOT.findall(kit.read("src/mod_maker_item.h"))
    if len(defines) != SLOTS:
        raise SystemExit(f"items: new-item's header has {len(defines)} \"got it\" defines, not {SLOTS}")
    kit.write("src/mod_maker_item_text.h", TEXT_HEADER.format("".join(defines)))
    kit.kit("new-actor", "En_Maker_Item", "--kind", "prop", "--plain", "--manual-by-kit", "part", "--about",
            "one of the Zelda maker's items lying for Link: its icon from the project's pool, held up as it's given")
    kit.kit("new-actor", "En_Maker_Shot", "--kind", "itemaction", "--plain", "--manual-by-kit", "part", "--about",
            "a press's shots of one of the Zelda maker's items: a shot, a fire shot or a swing round Link")


# En_Maker_Shot's, the same: it holds the model kit (what's thrown or swung is any of the games' models), Link's shots,
# the pull kit (a throw brings drops back) and Link's acts (a smash's swing); 12368 bytes, and there's one overlay of it
# however many shots are out, only while one is
SHOT_BUDGET = '    "ovl_En_Maker_Shot": 13632,\n'
# En_Maker_Item's size budget (tools/check_sizes.py: new-actor's line is a starting budget), raised on purpose with the
# chest of a project item, its kind: 3,552 bytes a pickup alone, 8,464 with the chest (the give kit's chest of the mod's,
# ModChestMod, about 2.1 KB of it; the chest's own phases and its drawing of OBJECT_BOX's skeleton the rest), set about
# 10% above that. One overlay for both, not an actor of its own: a room with the project's items lying and in chests
# loads one overlay, and the meter counts it with its instances wherever either is
BUDGET = ("    \"ovl_En_Maker_Item\": 9344,             # 8464 (8.3 KB): a project item lying, or in a chest (the\n"
          "                                            # give kit's ModChestMod); set by the maker's items part\n")


def edits(kit):
    kit.sub("tools/check_sizes.py", r'^ *"ovl_En_Maker_Item": [^\n]*\n', lambda m: BUDGET)
    kit.sub("tools/check_sizes.py", r'^ *"ovl_En_Maker_Shot": [^\n]*\n', lambda m: SHOT_BUDGET)
    kit.sub("src/code/z_mod_hooks.c", ROW_NEW_MODULE, lambda m: ROW)
    kit.edit("src/code/z_mod_item.c", LOOKS_OLD, LOOKS_NEW)
    kit.edit("src/code/z_mod_ability.c", ASKS_OLD, ASKS_NEW)
    kit.edit("src/code/z_mod_ability.c", ABILITY_INCLUDE_OLD, ABILITY_INCLUDE_NEW)
    for n in range(SLOTS):
        kit.sub("src/mod_items.def", IS_ON.format(n=n), lambda m, n=n: f"{m.group(1)}ModMakerItem_IsOnMaker{n}{m.group(2)}")
    kit.edit("src/code/z_mod_boss_combat.c", SOURCE_OLD, SOURCE_NEW)
    kit.sub("src/mod_actor.h", HOLDER, lambda m: f"{m.group(1)},{m.group(3)}    /* {int(m.group(2)) + 1} */ "
            "MOD_ACTOR_HOLD_MAKER       // The Zelda maker's: a drop coming back with a throw\n")
    kit.edit("src/mod_input.h", OWNER_ENUM_OLD, OWNER_ENUM_NEW)
    kit.edit("src/code/z_mod_input.c", OWNER_LINE_OLD, OWNER_LINE_NEW)


# The manifest's rows (maker/runtime/manifest.py): the actor's id, the record's size, the slots and their items, a
# pickup's params' bits (its slot's, its once flag's kind's and id's), the uses and icons' numbers, the place conditions an item asks for, and the game's icons by name
MANIFEST_INCLUDES = ["mod_maker_item.h", "mod_ability.h", "mod_boss.h",
                     "overlays/actors/ovl_En_Maker_Item/z_en_maker_item.h",
                     "overlays/actors/ovl_En_Maker_Shot/z_en_maker_shot.h"]
MANIFEST = [(k, k) for k in (
    "ACTOR_EN_MAKER_ITEM", "sizeof(ModMakerItemRec)", "MOD_MAKER_ITEM_SLOTS", "MOD_MAKER_ITEM_SLOT_BITS",
    "EN_MAKER_ITEM_ONCE_KIND_AT", "EN_MAKER_ITEM_ONCE_ID_AT", "MOD_MAKER_ITEM_NAME_MAX",
    "MOD_MAKER_ITEM_NAME_WIDTH", "ITEM_MOD_MAKER_0", "MOD_ITEM_ID_FIRST", "MOD_POUCH_SLOT_FIRST", "ICON_ITEM_TEX_SIZE",
    "MOD_ITEM_NAME_TEX_SIZE", "MODCOND_ITEM", "MODCOND_NOT_ITEM",
    "MOD_MAKER_ITEM_USE_NONE", "MOD_MAKER_ITEM_USE_HEAL", "MOD_MAKER_ITEM_USE_MAGIC", "MOD_MAKER_ITEM_USE_RUPEES",
    "MOD_MAKER_ITEM_USE_FLAG", "MOD_MAKER_ITEM_ICON_STANDIN", "MOD_MAKER_ITEM_ICON_BLOB", "MOD_MAKER_ITEM_ICON_GAME",
    "MOD_MAKER_ITEM_ICON_FILLED", "MOD_MAKER_ITEM_USE_THROW", "MOD_MAKER_ITEM_USE_SMASH", "MOD_MAKER_ITEM_USE_GUARD",
    "MOD_MAKER_ITEM_USE_RETURN", "MOD_MAKER_ITEM_POWER_HOVER", "MOD_MAKER_ITEM_POWER_GLIDE",
    "MOD_MAKER_ITEM_ELEMENT_NONE", "MOD_MAKER_ITEM_ELEMENT_FIRE", "MOD_MAKER_ITEM_ELEMENT_ICE",
    "MOD_MAKER_ITEM_ELEMENT_LIGHT", "MOD_MAKER_ITEM_ELEMENT_STUN", "offsetof(EnMakerShot, phase)", "offsetof(Player, invincibilityTimer)",
    "offsetof(EnMakerShot, carried)", "offsetof(EnMakerShot, model.ready)", "MOD_CAN_STUN", "MOD_CAN_EXPLODE",
    "MOD_CAN_GUARD", "MOD_CAN_TELEPORT", "MOD_CAN_TRAVEL", "MOD_CAN_FLY",
    "MOD_MAKER_ITEM_USE_SHOT", "MOD_MAKER_ITEM_USE_FIRE", "MOD_MAKER_ITEM_USE_SWING",
    "MOD_MAKER_ITEM_USE_MASK", "MOD_MAKER_ITEM_POWER_RUN", "MOD_MAKER_ITEM_POWER_JUMP", "MOD_MAKER_ITEM_POWER_FALL",
    "MOD_MAKER_ITEM_SPEED_MIN", "MOD_MAKER_ITEM_SPEED_MAX", "MOD_MAKER_ITEM_DAMAGE_MAX", "MOD_MAKER_ITEM_REACH_MIN",
    "MOD_MAKER_ITEM_REACH_MAX", "MOD_FIGHT_DEFAULT", "MOD_FIGHT_ALLOWED", "MOD_FIGHT_LIMITED", "MOD_FIGHT_REFUSED",
    "MOD_CAN_DAMAGE", "MOD_CAN_REACH_FAR", "MOD_CAN_BURN", "MOD_CAN_HEAL", "MOD_CAN_RESTORE_MAGIC", "MOD_CAN_MOVE_FAR",
    "MOD_CAN_JUMP_HIGH", "MOD_IS_MASK", "MOD_ABILITY_ITEM", "ACTOR_EN_MAKER_SHOT", "ACTOR_PLAYER",
    "offsetof(EnMakerShot, strikes)", "offsetof(EnMakerShot, struckId)", "offsetof(ModAbility, inFight)",
    "offsetof(ModAbility, flags)", "offsetof(ModBossGameRules, refuse)", "offsetof(ModBossGameRules, ownerId)",
    "MOD_ITEM_ICONS", "MOD_FLAG_SAVED", "MOD_FLAG_SWITCH", "MOD_FLAG_COLLECTIBLE",
    "offsetof(EnMakerItem, giving)", "offsetof(PlayState, pauseCtx.iconItemSegment)",
    # A chest of the project's item (En_Maker_Item's chest kind): its params' fields (makerkit's puzzles part), and
    # what the play test reads of it
    "EN_MAKER_ITEM_CHEST", "EN_MAKER_ITEM_CHEST_FLAG_SHIFT", "EN_MAKER_ITEM_CHEST_SIZE_SHIFT",
    "EN_MAKER_ITEM_CHEST_APPEAR_SHIFT", "EN_MAKER_ITEM_CHEST_SMALL", "EN_MAKER_ITEM_CHEST_BIG",
    "EN_MAKER_ITEM_CHEST_ORNATE", "EN_MAKER_ITEM_APPEAR_THERE", "EN_MAKER_ITEM_APPEAR_CLEARED",
    "EN_MAKER_ITEM_APPEAR_SWITCH", "EN_MAKER_ITEM_APPEAR_FALLS", "EN_MAKER_ITEM_PHASE_THERE",
    "offsetof(EnMakerItem, phase)", "offsetof(EnMakerItem, chest.state)", "offsetof(EnMakerItem, chest.lid)",
    "MODCHEST_SHUT", "MODCHEST_EMPTY", "MODCHEST_LID_OPEN")] + [(k, k) for k in GAME_ICONS]

# Its play test's part (tools/playtest/route_parts/maker_items.py: the route maker_items), and the finished sample's
# (maker_lantern.py: the route maker_lantern, maker/projects/lantern.json), last: it leans on every part's routes
ROUTE_PARTS = ["maker_items.py", "maker_gear.py", "maker_lantern.py"]
