#!/usr/bin/env python3
"""
Makes web/editor/src/look/numbers.js: where each game keeps its menus' pictures, letters and sounds, for the editor to
wear them (web/editor/README.md, "The game's look"). It reads the names, places, formats and sizes out of the two
decomps' lists; no picture is read or kept: the page draws each from the maker's own ROM.

    python3 maker/make_look.py --mm DECOMP --oot OOT_DECOMP
"""

import argparse
import json
import re
from pathlib import Path

OUT = Path(__file__).resolve().parent / "web/editor/src/look/numbers.js"
# What the editor calls a picture: what each game's list does. A game without one leaves its place to the editor's own
PAGE = [(x, y) for y in range(5) for x in range(3)]
GAMES = {
    "mm": {
        "table": 0x1A500, "xml": ["assets/xml/interface", "assets/xml/misc", "assets/xml/archives"],
        "segments": "baseroms/n64-us/segments.csv", "key": "OutName",
        # Kept packed a picture at a time: their file is the list's of the same name and this ending
        "packed": {"icon_item_static": "_yar", "icon_item_24_static": "_yar"},
        "files": {
            "parameter_static": "heart_empty heart_half heart_full rupee_counter_icon small_key_counter_icon "
                "button_background equipped_item_outline magic_meter_end magic_meter_mid magic_meter_fill "
                "ocarina_a ocarina_c_down ocarina_c_right ocarina_c_left ocarina_c_up ocarina_treble_clef "
                "picto_box_focus_icon picto_box_focus_border three_day_clock_sun_hour three_day_clock_moon_hour "
                "timer_clock_icon map_boss_icon archery_score_icon",
            "message_static": "message_default_background message_sign_background message_continue_triangle "
                "message_end_square message_arrow",
            "schedule_static": "bombers_notebook_background bombers_notebook_entry_icon_exlamation_point "
                "bombers_notebook_empty_photo bombers_notebook_stamp",
            "title_static": "file_blank_button file_name_box backspace_button options_divider owl_save_icon connector "
                + " ".join(f"window_{y}{x}" for y in range(5) for x in range(4)),
            "icon_item_field_static": "world_map_image",
            "icon_item_dungeon_static": "dungeon_map_blank_floor_button dungeon_map_skull "
                "dungeon_stray_fairy_woodfall_icon",
            "icon_item_static": "name_panel_left name_panel_right pause_menu_cursor pause_game_over_1_0 song_note_icon "
                "a_button_symbol b_button_symbol r_button z_button "
                + " ".join(f"pause_save_{x}_{y}" for x, y in PAGE if (x, y) != (1, 0)) + " pause_map_0_1 pause_map_0_3 pause_map_0_4 pause_map_1_2 "
                "ocarina_of_time_icon bow_icon fire_arrow_icon bomb_icon bombchu_icon deku_stick_icon deku_nut_icon "
                "magic_beans_icon powder_keg_icon picto_box_icon lens_of_truth_icon hookshot_icon great_fairys_sword_icon "
                "empty_bottle_icon red_potion_icon bottled_fairy_icon chateau_romani_icon land_deed_icon "
                "room_key_icon letter_to_mama_icon letter_to_kafei_icon tingle_map_icon moons_tear_icon "
                "kokiri_sword_icon razor_sword_icon gilded_sword_icon heros_shield_icon mirror_shield_icon "
                "adults_wallet_icon quiver_30_icon bomb_bag_20_icon bombers_notebook_icon pendant_of_memories_icon "
                "postmans_hat_icon mask_of_truth_icon keaton_mask_icon bunny_hood_icon couples_mask_icon "
                "deku_mask_icon goron_mask_icon zora_mask_icon fierce_deity_mask_icon captains_hat_icon stone_mask_icon "
                "all_night_mask_icon great_fairy_mask_icon garo_mask_icon don_gero_mask_icon kamaro_mask_icon "
                "bremen_mask_icon blast_mask_icon romani_mask_icon circus_leader_mask_icon "
                "odolwas_remains_icon gohts_remains_icon gyorgs_remains_icon twinmolds_remains_icon "
                "bottled_fish_icon bottled_bug_icon bottled_poe_icon bottled_big_poe_icon hot_spring_water_icon "
                "green_potion_icon blue_potion_icon bottled_full_milk_icon "
                "slingshot_icon fishing_rod_icon light_arrow_icon ice_arrow_icon spring_water_icon magic_arrow_equip_effect "
                "heart_piece_icon_1 fairy_ocarina_icon giants_mask_icon gibdo_mask_icon mask_of_scents_icon "
                "kafeis_mask_icon bottled_mushroom_icon bottled_deku_princess_icon",
            "icon_item_24_static": "heart_container_icon piece_of_heart_icon boss_key_icon compass_icon dungeon_map_icon "
                "small_key_icon small_magic_jar_icon big_magic_jar_icon gold_skulltula_icon link_human_face_icon",
        },
    },
    "oot": {
        "table": 0x7430, "xml": ["assets/xml/textures"], "segments": "baseroms/ntsc-1.0/segments.csv", "key": "Name",
        "packed": {},
        "files": {
            "parameter_static": {
                "heart_empty": "HeartEmpty", "heart_half": "HeartHalf", "heart_full": "HeartFull",
                "rupee_counter_icon": "RupeeCounterIcon", "small_key_counter_icon": "SmallKeyCounterIcon",
                "button_background": "ButtonBackground", "equipped_item_outline": "EquippedItemOutline",
                "magic_meter_end": "MagicMeterEnd", "magic_meter_mid": "MagicMeterMid",
                "magic_meter_fill": "MagicMeterFill", "ocarina_a": "OcarinaBtnIconA",
                "ocarina_c_down": "OcarinaBtnIconCDown", "ocarina_c_right": "OcarinaBtnIconCRight",
                "ocarina_c_left": "OcarinaBtnIconCLeft", "ocarina_c_up": "OcarinaBtnIconCUp",
                "ocarina_treble_clef": "OcarinaTrebleClef", "timer_clock_icon": "ClockIcon",
                "map_boss_icon": "MapBossIcon", "archery_score_icon": "ArcheryScoreIcon"},
            "message_static": {
                "message_default_background": "DefaultMessageBackground", "message_sign_background":
                "SignMessageBackground", "message_continue_triangle": "MessageContinueTriangle",
                "message_end_square": "MessageEndSquare", "message_arrow": "MessageArrow"},
            "title_static": {
                "file_name_box": "FileSelNameBox", "backspace_button": "FileSelBackspaceButton",
                "options_divider": "FileSelOptionsDivider", "connector": "FileSelConnector",
                **{f"window_{y}{x}": f"FileSelWindow{4 * y + x + 1}" for y in range(5) for x in range(4)}},
            "icon_item_static": {},
            "icon_item_24_static": {},
        },
    },
}


# The ground's own pictures: a floor, a wall... of one of its places (the lists makerkit's rooms pick from)
GROUND = {"mm": {"floor": "mm:stone_tower_temple/floor_1", "wall": "mm:stone_tower_temple/wall_1"},
          "oot": {"floor": "oot:forest_temple/floor_1", "wall": "oot:forest_temple/wall_2"}}


SKIP = r"Pause(Equip|Select|Map|Quest|To|Yes|No|Current|SaveP|SaveC|Save10)|Title|JPN"  # (of Ocarina's, what isn't worn)


def ground(game):
    path = Path(__file__).resolve().parent / f"makerkit/{game}_textures.json"
    by_id = {t["id"]: t for t in json.loads(path.read_text())["list"]}
    for ours, theirs in GROUND[game].items():
        t = by_id[theirs]
        yield "ground_" + ours, [t["row"], t["at"], t["format"], t["width"], t["height"], *t.get("palette", [])]


def words(value):
    return {n: n for n in value.split()} if isinstance(value, str) else value


def names_of(path, key):
    """{a texture's name: its line's fields} of one of a decomp's lists"""
    out = {}
    for line in re.findall(r"<Texture ([^>]*)/>", path.read_text()):
        f = dict(re.findall(r'(\w+)="([^"]*)"', line))
        name = f[key]
        out[name if key == "OutName" else re.sub(r"^g(ItemIcon|QuestIcon|Pause)?|Tex$", "", name)] = f
        out[name] = f
    return out


def number(f, k):
    return int(f[k], 0)


def read(game, root):
    spec = GAMES[game]
    rows = [line.split(",")[0] for line in (root / spec["segments"]).read_text().splitlines()[1:]]
    out = {}
    lists = {p.stem: p for d in spec["xml"] for p in sorted((root / d).glob("*.xml"))}
    for file, wanted in spec["files"].items():
        have = names_of(lists[file], spec["key"])
        packed = file in spec["packed"]
        row = rows.index(file + spec["packed"].get(file, ""))
        order = list(dict.fromkeys(f["Offset"] for f in have.values()))
        for ours, theirs in words(wanted).items():
            f = have[theirs]
            at = order.index(f["Offset"]) if packed else number(f, "Offset")
            entry = [row, at, f["Format"], number(f, "Width"), number(f, "Height")]
            out[ours] = entry + ([row, number(f, "TlutOffset")] if "TlutOffset" in f else [])
    return {"table": spec["table"], "packed": [rows.index(n + e) for n, e in spec["packed"].items()], "pictures": out,
            "font": font(root, rows)}, rows, lists


def font(root, rows):
    """The message letters: their file, and how wide each is (the game's own table of the widths)"""
    text = "\n".join(p.read_text() for p in (root / "src/code").glob("z_message*.c") if "staff" not in p.name)
    table = re.search(r"f32 s(?:NES)?FontWidths\[\d+\] = \{(.*?)\};", text, re.S).group(1)
    widths = [int(float(w)) for w in re.findall(r"([\d.]+)f,", table)]
    return {"row": rows.index("nes_font_static"), "widths": widths}


# The menus' sounds: the editor's name for each (ui/sfx.js), and the game's
SOUNDS = {"place": "DECIDE", "erase": "CANCEL", "pick": "CURSOR", "connect": "GET_ITEM", "snap": "LOCK_ON",
          "undo": "WIN_CLOSE", "hint": "ERROR", "open": "WIN_OPEN", "done": "CORRECT_CHIME"}


def sounds(root, spec, rows):
    """Where the sound program is: its files' rows, its tables in the code, and each sound's line of it"""
    config = (root / spec["segments"]).with_name("config.yml").read_text()
    base = int(re.search(r"^code,(\w+)", (root / spec["segments"]).read_text(), re.M).group(1), 16)
    table = lambda n: int(re.search(rf"\b{n}: +(0x\w+)", config).group(1), 16) - base
    program = (root / "assets/audio/sequences/seq_0.prg.seq").read_text()
    lines = (root / "include/tables/sfx/systembank_table.h").read_text()
    at = {}
    for ours, theirs in SOUNDS.items():
        line = re.search(rf"DEFINE_SFX\((\w+), NA_SE_SY_{theirs},", lines).group(1)
        at[ours] = int(re.search(rf"^\.channel {line}\n/\* (0x\w+)", program, re.M).group(1), 16)
    return {"code": rows.index("code"), "rows": [rows.index("Audio" + n) for n in ("bank", "seq", "table")],
            "fonts": table("gSoundFontTable"), "sequences": table("gSequenceTable"),
            "banks": table("gSampleBankTable"), "at": at}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mm", type=Path, required=True)
    ap.add_argument("--oot", type=Path, required=True)
    a = ap.parse_args()
    lines = ["// Made by maker/make_look.py: never by hand. Where each game keeps its menus' pictures (the file's row in the",
             "// ROM's file table, its place there or its number in a packed one, format, width, height, palette), letters and",
             "// sounds.",
             "// Numbers only: the pictures come from the maker's own ROM.", "export const GAMES = {"]
    for game, root in (("mm", a.mm), ("oot", a.oot)):
        got, rows, lists = read(game, root)
        if game == "oot":
            for file in ("icon_item_static", "icon_item_24_static", "icon_item_nes_static"):
                for name, f in names_of(lists[file], "Name").items():
                    if name.startswith("g") and not re.search(SKIP, name):
                        got["pictures"][name[1:-3]] = [rows.index(file), number(f, "Offset"), f["Format"],
                                                       number(f, "Width"), number(f, "Height")]
        got["pictures"].update(ground(game))
        lines.append(f"  {game}: {{ table: {got['table']}, packed: {json.dumps(got['packed'])},")
        lines.append(f"    font: {json.dumps(got['font'])},")
        lines.append(f"    sounds: {json.dumps(sounds(root, GAMES[game], rows))},")
        lines.append("    pictures: {")
        lines += [f"      {name}: {json.dumps(e)}," for name, e in got["pictures"].items()]
        lines.append("    } },")
    OUT.write_text("\n".join(lines + ["};", ""]))
    print(OUT, OUT.stat().st_size)


if __name__ == "__main__":
    main()
