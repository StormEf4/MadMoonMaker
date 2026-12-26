"""
Ocarina of Time's models a maker can place, beside Majora's Mask's (maker/README.md, "Ocarina of Time's models"): writes
maker/makerkit/oot_models.json, the same list the runtime's manifest has of Majora's Mask's (maker/runtime/parts/models.py, which
reads both games: this module only says where Ocarina's files, names and tables are). Names, addresses, counts and
sizes only: nothing of the ROM's.

    python3 -I maker/oot/make_models.py --decomp OOT_DECOMP --rom YOUR_OOT_ROM.z64 [--check]

OOT_DECOMP is a checkout of the public decomp (zeldaret/oot), read as data: its objects' XML, its actors' and tables'
sources, and its list of the ROM's files. The ROM is US 1.0, as the kit's readers check it (tools/romio/oot.py). It's
run by hand when a name changes (model_names.txt) or the reader does, and the list is committed, so that no build
needs the ROM or the decomp. --check writes nothing, and fails if the list would change.

A model is one of parts/models.py's, but for: its id starts "oot:"; "file": its object's row of the ROM's file table, and
so the fourth value of an animation in another file; and a "player" one (Link) has "anims": "link", the list's own "link": every animation of his,
[words, address, frames, symbol], their frames in link_animetion's file. The symbol is empty for one Majora's Mask's
Link hasn't got (a hammer's blow, a boomerang's throw): it's packed into the game with him (ootpack.py), and every other
plays from Majora's Mask's own. Which it has is read from a build of the runtime (maker/out/runtime.json).
"""

import argparse
import importlib.util
import json
import re
import struct
import sys
import xml.etree.ElementTree as ElementTree
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAKER = HERE.parent
sys.path[:0] = [str(MAKER), str(MAKER.parent / "tools")]

from makerkit import yaz0  # noqa: E402
from romio import oot as romio_oot  # noqa: E402

spec = importlib.util.spec_from_file_location("maker_parts_models", MAKER / "runtime" / "parts" / "models.py")
mm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mm)

spec = importlib.util.spec_from_file_location("maker_cutscene_anims", MAKER / "runtime/parts/cutscene_anims.py")
names = importlib.util.module_from_spec(spec)
spec.loader.exec_module(names)

mm.MIXED["gFireTempleFireballDL"] = 20  # (its actors hand their buffer to a function of their own, set up already)

VERSION = "ntsc-1.0"
IDLE = "gPlayerAnim_link_normal_wait_free"  # How Link stands unasked
# Link's animations a maker chooses from: [symbol, words]
LINK_MOVES = (
    (IDLE, "Stand"), ("gPlayerAnim_link_normal_wait", "Stand, on guard"), ("gPlayerAnim_link_normal_walk_free", "Walk"),
    ("gPlayerAnim_link_normal_run_free", "Run"), ("gPlayerAnim_link_normal_defense_free", "Crouch behind the shield"),
    ("gPlayerAnim_link_normal_talk_free", "Talk"), ("gPlayerAnim_link_wait_typeA_20f", "Look about"),
    ("gPlayerAnim_link_wait_itemA_20f", "Look at the hand"), ("gPlayerAnim_link_wait_heat1_20f", "Fan himself"),
    ("gPlayerAnim_link_wait_typeB_20f", "Stretch"),
    ("gPlayerAnim_link_swimer_swim_wait", "Tread water"), ("gPlayerAnim_link_swimer_swim", "Swim"),
    ("gPlayerAnim_link_uma_wait_1", "Sit on a horse"), ("gPlayerAnim_link_demo_get_itemA", "Hold an item up"),
    ("gPlayerAnim_link_okarina_swing", "Play the ocarina"), ("gPlayerAnim_link_fighter_normal_kiru", "Cut down"),
    ("gPlayerAnim_link_fighter_rolling_kiru", "Spin with the sword"), ("gPlayerAnim_link_derth_rebirth", "Fall down"),
)
PLAYER = "gPlayerAnim_"
# Those Majora's Mask's Link hasn't got (the rest are said by the cutscene library's words)
OWN_WORDS = {
    "clink_demo_DDbox_open": "Open a big chest, a child",
    "link_demo_DDbox_open": "Open a big chest",
    "link_anchor_bom_side_walkL": "Carry a bomb, step left",
    "link_anchor_bom_side_walkR": "Carry a bomb, step right",
    "link_anchor_jump_kiru_finsh_endR": "Jump slash, right side, recover",
    "link_anchor_power_kiru_wait_endR": "Charged slash, right side, recover",
    "link_anchor_waitL_defense": "Raise the shield, left side",
    "link_anchor_waitL_defense_wait": "Hold the shield, left side",
    "link_anchor_waitL_pierce_kiru": "Stab, left side",
    "link_anchor_waitR_defense": "Raise the shield, right side",
    "link_anchor_waitR_defense_wait": "Hold the shield, right side",
    "link_anchor_waitR_pierce_kiru": "Stab, right side",
    "link_boom_catch": "Catch the boomerang",
    "link_boom_throwL": "Throw the boomerang left",
    "link_boom_throwR": "Throw the boomerang right",
    "link_boom_throw_side_walkL": "Aim the boomerang, step left",
    "link_boom_throw_side_walkR": "Aim the boomerang, step right",
    "link_boom_throw_wait2waitR": "Aim the boomerang",
    "link_bottle_drink_demo": "Drink",
    "link_bow_bow_shoot": "Shoot the bow",
    "link_bow_side_runL": "Aim the bow, run left",
    "link_bow_side_runR": "Aim the bow, run right",
    "link_child_tunnel_door": "Crawl through a door",
    "link_fighter_defense": "Raise the shield",
    "link_fighter_defense_long": "Block with a big sword",
    "link_fighter_defense_long_wait": "Hold a big sword's block",
    "link_fighter_defense_wait": "Hold the shield",
    "link_fighter_heavy_run_long": "Run with a big sword",
    "link_fighter_jump_kiru": "Jump slash",
    "link_fighter_upper_kiruR": "Upward slash, right side",
    "link_fighter_upper_pierce_kiru": "Upward stab",
    "link_fighter_upper_pierce_kiru_end": "Upward stab, recover",
    "link_fighter_wait2waitL_long": "Ready a big sword",
    "link_fishing_fish_catch": "Land a fish",
    "link_fishing_fish_catch_end": "Show the fish",
    "link_fishing_reel_down": "Reel in, rod low",
    "link_fishing_reel_left": "Reel in, rod left",
    "link_fishing_reel_right": "Reel in, rod right",
    "link_fishing_reel_up": "Reel in, rod high",
    "link_fishing_throw": "Cast the line",
    "link_fishing_wait": "Fish",
    "link_hammer_hit": "Hammer down",
    "link_hammer_hit_end": "Hammer down, recover",
    "link_hammer_hit_endR": "Hammer down, right side, recover",
    "link_hammer_side_hit": "Swing the hammer",
    "link_hammer_side_hit_end": "Swing the hammer, recover",
    "link_hammer_side_hit_endR": "Swing the hammer, right side, recover",
    "link_hook_side_runL": "Aim the hookshot, run left",
    "link_hook_side_runR": "Aim the hookshot, run right",
    "link_hook_side_walk": "Aim the hookshot, step aside",
    "link_magic_tame_kaijyo": "Let the magic go",
    "link_normal_heavy_carry": "Lift something huge",
    "link_normal_heavy_carry_end": "Throw something huge",
    "link_normal_heavy_run": "Run in heavy boots",
    "link_normal_heavy_run_free": "Run in heavy boots, empty handed",
    "link_normal_jump2landing": "Land from a jump",
    "link_normal_jump_up": "Jump up",
    "link_normal_push_fall": "Fall while pushing",
    "link_normal_rebound": "Bounce back",
    "link_normal_talk_navi": "Talk to a fairy",
    "link_normal_talk_navi_wait": "Listen to a fairy",
    "link_normal_wait2waitL": "Take guard",
    "link_normal_wakeup": "Wake up",
    "link_swimer_swim_dead": "Drown",
    "link_uma_anim_walk2": "Ride at a walk",
}
# The things of the "you got" screen (z_draw.c's sDrawItemTable), where the table's word for one isn't a person's
ITEMS = {
    "BOTTLE_EMPTY": "Empty bottle", "SONG_MINUET": "Green song note", "SONG_BOLERO": "Red song note",
    "SONG_SERENADE": "Blue song note", "SONG_REQUIEM": "Orange song note", "SONG_NOCTURNE": "Purple song note",
    "SONG_PRELUDE": "Yellow song note", "MEDALLION_FOREST": "Forest Medallion", "MEDALLION_FIRE": "Fire Medallion",
    "MEDALLION_WATER": "Water Medallion", "MEDALLION_SPIRIT": "Spirit Medallion",
    "MEDALLION_SHADOW": "Shadow Medallion", "MEDALLION_LIGHT": "Light Medallion", "DEKU_NUTS": "Deku nut",
    "HEART_PIECE": "Piece of Heart", "HEART_CONTAINER": "Heart Container", "QUIVER_30": "Quiver",
    "QUIVER_40": "Big quiver", "QUIVER_50": "Biggest quiver", "BOMB_BAG_20": "Bomb bag", "BOMB_BAG_30": "Big bomb bag",
    "BOMB_BAG_40": "Biggest bomb bag", "DEKU_STICK": "Deku stick", "SHIELD_DEKU": "Deku Shield",
    "MAGIC_JAR_SMALL": "Small magic jar", "MAGIC_JAR_LARGE": "Large magic jar", "STONE_OF_AGONY": "Stone of Agony",
    "WALLET_ADULT": "Adult's wallet", "WALLET_GIANT": "Giant's wallet", "GERUDOS_CARD": "Gerudo's card",
    "ARROWS_5": "Arrow", "ARROWS_10": "Two arrows", "ARROWS_30": "Three arrows", "EGG": "Egg",
    "SCALE_SILVER": "Silver Scale", "SCALE_GOLDEN": "Golden Scale", "SHIELD_HYLIAN": "Hylian Shield",
    "OCARINA_OF_TIME": "Ocarina of Time", "OCARINA_FAIRY": "Fairy Ocarina", "BOTTLE_MILK_FULL": "Bottle of milk",
    "LENS_OF_TRUTH": "Lens of Truth", "BOTTLE_POTION_GREEN": "Green potion", "BOTTLE_POTION_RED": "Red potion",
    "BOTTLE_POTION_BLUE": "Blue potion", "SHIELD_MIRROR": "Mirror Shield", "ZELDAS_LETTER": "Zelda's Letter",
    "TUNIC_GORON": "Goron Tunic", "TUNIC_ZORA": "Zora Tunic", "MAGIC_BEAN": "Magic bean", "FISH": "Caught fish",
    "POACHERS_SAW": "Poacher's saw", "HAMMER": "Megaton Hammer", "GRASS": "Tuft of grass",
    "SWORD_BIGGORON": "Biggoron's Sword", "BOTTLE_RUTOS_LETTER": "Ruto's letter in a bottle",
    "BOOTS_IRON": "Iron Boots", "BOOTS_HOVER": "Hover Boots", "SWORD_KOKIRI": "Kokiri Sword",
    "MASK_KEATON": "Keaton Mask", "MASK_SPOOKY": "Spooky Mask", "MASK_SKULL": "Skull Mask", "MASK_BUNNY": "Bunny Hood",
    "MASK_BUNNY_HOOD": "Bunny Hood", "MASK_TRUTH": "Mask of Truth", "MASK_GORON": "Goron Mask",
    "MASK_ZORA": "Zora Mask", "MASK_GERUDO": "Gerudo Mask", "SKULL_TOKEN": "Gold Skulltula token",
    "SKULL_TOKEN_2": None, "RUPEE_GREEN": "Green Rupee", "RUPEE_BLUE": "Blue Rupee", "RUPEE_RED": "Red Rupee",
    "RUPEE_PURPLE": "Purple Rupee", "RUPEE_GOLD": "Gold Rupee", "DINS_FIRE": "Din's Fire",
    "FARORES_WIND": "Farore's Wind", "NAYRUS_LOVE": "Nayru's Love", "ARROW_FIRE": "Fire Arrow",
    "ARROW_ICE": "Ice Arrow", "ARROW_LIGHT": "Light Arrow", "GORONS_BRACELET": "Goron's Bracelet",
    "GAUNTLETS_SILVER": "Silver Gauntlets", "GAUNTLETS_GOLD": "Golden Gauntlets", "ODD_MUSHROOM": "Odd Mushroom",
    "ODD_POTION": "Odd Potion", "BROKEN_GORONS_SWORD": "Broken Goron's Sword", "CLAIM_CHECK": "Claim check",
}


def flat(element):
    """An XML file's elements for this version of the game (a <Version>'s only where its pattern is this one's)"""
    for e in element:
        if e.tag == "Version":
            if re.fullmatch(e.get("Pattern"), VERSION):
                yield from flat(e)
        else:
            yield e


def animation_at(data, o, segment):
    if o + 16 > len(data):
        return False
    frames, pad, values, index = struct.unpack_from(">hhII", data, o)
    return 0 < frames < 4000 and pad == 0 and all(a >> 24 == segment and a & 0xFFFFFF < o for a in (values, index))


def skeleton_at(data, o, segment):
    if o + 8 > len(data):
        return False
    at, count = struct.unpack_from(">IB", data, o)
    return at >> 24 == segment and 0 < count < 90 and (at & 0xFFFFFF) + 4 * count == o


FOUND = {"Animation": animation_at, "Skeleton": skeleton_at}


def size_of(e, data, at):
    """How many bytes an element of the XML takes"""
    if e.tag == "Texture":
        return int(e.get("Width")) * int(e.get("Height")) * int(re.search(r"\d+$", e.get("Format"))[0]) // 8
    if e.tag == "Array":
        return int(e.get("Count")) * (16 if e.find("Vtx") is not None else 6)
    if e.tag == "DList":
        o = at
        while o + 8 < len(data) and data[o] != 0xDF:
            o += 8
        return o + 8 - at
    if e.tag == "LimbTable":
        return 4 * int(e.get("Count"))
    if e.tag == "Limb":
        return 12 if e.get("LimbType") == "Standard" else 16
    if e.tag == "Skeleton":
        return 12 if e.get("Type") == "Flex" else 8
    if e.tag == "Blob":
        return int(e.get("Size"), 16)
    return {"Animation": 16, "Collision": 0x2C, "PlayerAnimation": 8, "Mtx": 64}.get(e.tag, 0)


def placed(data, element, where):
    """The file's elements with every offset as a number: one with none comes right after what's before it, one with a
    relative offset (".+0x8") that far after it"""
    out = ElementTree.Element("File", element.attrib)
    segment = int(element.get("Segment", "6"))
    end = 0
    for e in flat(element):
        o = e.get("Offset") or ".+0x0"
        at = end + int(o[2:], 16) if o.startswith(".+") else int(o, 16)
        ok = FOUND.get(e.tag)
        if ok and o.startswith(".+") and not ok(data, at, segment):
            sys.exit(f"make_models: {where}: {e.get('Name')} isn't at 0x{at:X}")
        end = at + size_of(e, data, at)
        new = ElementTree.SubElement(out, e.tag, e.attrib)
        new.set("Offset", hex(at))
    return out


class Writer(mm.Writer):
    ALL_MOVES = True

    def __init__(self, decomp, rom):
        self.rom = rom
        super().__init__(decomp)

    def file(self, name):
        _, _, start, end = self.table[self.rows[name]]
        a, b = self.table[self.rows[name]][:2]
        return bytes(self.rom[start:start + b - a]) if end == 0 else yaz0.decompress(self.rom[start:end])

    def load(self, decomp):
        self.names = mm.Names(HERE / "model_names.txt")
        base = decomp / "baseroms" / VERSION
        rows = [line.split(",")[0].strip() for line in (base / "segments.csv").read_text().splitlines()[1:] if line]
        self.rows = {name: i for i, name in enumerate(rows)}
        count = romio_oot.US10["files"]
        assert len(rows) == count, f"{len(rows)} files in the list, not {count}"
        self.table = [struct.unpack_from(">4I", self.rom, romio_oot.US10["dmadata"] + 16 * i) for i in range(count)]
        self.objects = {}
        config = (base / "config.yml").read_text()
        table = (decomp / "include/tables/object_table.h").read_text()
        self.enum = dict(re.findall(r"DEFINE_OBJECT\w*\((\w+),\s*(\w+)\)", table))
        for name, path in re.findall(r"- name: objects/(\w+)\n  xml_path: (\S+)", config):
            if name not in self.enum:
                continue  # (a file of pictures no object's row names)
            data = self.file(name)
            for element in ElementTree.parse(decomp / path).getroot().findall("File"):
                self.objects[name] = mm.Object(data, placed(data, element, name))
                self.objects[name].name, self.objects[name].short = name, name.replace("object_", "", 1)
        self.keep_moves = {e.get("Name"): 0x04000000 | int(e.get("Offset"), 16) for e in ElementTree.parse(
            decomp / "assets/xml/objects/gameplay_keep.xml").getroot().iter("PlayerAnimation")}
        self.link_moves = self.file("link_animetion")
        self.items = self.item_sets(decomp)

    def object_name(self, obj):
        return self.enum[obj.name]

    def move_file(self, source):
        return self.rows[source.name]

    def item_sets(self, decomp):
        """[(GID, object, [symbols])] of the "you got" screen's things (z_draw.c), each in the object that has it"""
        text = (decomp / "src/code/z_draw.c").read_text()
        orders = mm.draw_orders(text)
        text = text[text.index("sDrawItemTable[] = {"):]
        text = text[:text.index("\n};")]
        home = {n: o.name for o in self.objects.values() if o.short.startswith("gi_") for n, _ in o.lists}
        out = []
        for m in re.finditer(r"// GID_(\w+)\s*\n\s*\{\s*GetItem_Draw(\w+),\s*\{([^}]*)\}", text):
            lists = [s.strip() for s in m[3].split(",") if s.strip()]
            if lists[0] in home:
                out.append((m[1], home[lists[0]], [lists[k] for k in orders[m[2]]]))
        return out

    def said_item(self, gid):
        return ITEMS.get(gid, gid.replace("MASK_", "").replace("_", " ").capitalize() +
                         (" Mask" if gid.startswith("MASK_") else ""))

    def every_link_move(self):
        """[[words, address, frames, symbol or ""]]: the ones a beginner knows first (LINK_MOVES), then every other, by
        the cutscene library's words for them (maker/runtime/parts/cutscene_anims.py)"""
        said = dict(LINK_MOVES)
        library = {a["symbol"]: a["name"] for a in json.loads(
            (MAKER / "out" / "runtime.json").read_text())["animations"]["link"]}
        order = [s for s, _ in LINK_MOVES if s in self.keep_moves] + [s for s in self.keep_moves if s not in said]
        out, used, nameless = [], set(), 0
        for symbol in order:
            words = said.get(symbol) or OWN_WORDS.get(symbol[len(PLAYER):])
            if words is None and re.fullmatch(PLAYER + "[0-9A-F]{6}", symbol):
                nameless += 1
                words = f"Move {nameless}"
            elif words is None:
                words = library.get(symbol) or names.link_name(symbol[len(PLAYER):])[0]
                words = words[:1].upper() + words[1:].replace("_", " ")
            base, n = words, 2
            while words in used:
                words, n = f"{base} ({n})", n + 1
            used.add(words)
            at = self.keep_moves[symbol]
            frames, = struct.unpack_from(">h", self.objects["gameplay_keep"].data, at & 0xFFFFFF)
            out.append([words, at, frames, symbol if symbol in library else ""])
        return out

    def write(self):
        self.link_idle = self.keep_moves[IDLE]
        return super().write([{"symbol": IDLE, "addr": self.link_idle}])


def section(decomp, rom):
    w = Writer(Path(decomp), rom)
    out = w.write()
    files = out.pop("files")
    keeps = {k: w.rows[k] for k in ("gameplay_keep", "gameplay_field_keep", "gameplay_dangeon_keep", "link_animetion")}
    for m in out["list"]:
        m["id"] = "oot:" + m["id"]
        m["file"] = files[m["object"]]
    out.pop("keep"), out.pop("link")
    return {"about": "Generated by maker/oot/make_models.py: names, addresses, counts and sizes, nothing of the ROM's",
            "game": "oot", "sha1": "ad69c91157f6705e8ab06c79fe08aad47bb57ba7", "dmadata": romio_oot.US10["dmadata"],
            "count": romio_oot.US10["files"], "keeps": keeps, "groups": out["groups"], "link": w.every_link_move(),
            "list": out["list"]}


def said(models):
    """The list as a file: a model a line"""
    head = {k: v for k, v in models.items() if k != "list"}
    lines = [json.dumps(m, separators=(",", ":"), ensure_ascii=False) for m in models["list"]]
    return json.dumps(head, separators=(",", ":"))[:-1] + ',"list":[\n' + ",\n".join(lines) + "\n]}\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.strip().split("\n")[0])
    ap.add_argument("--decomp", required=True)
    ap.add_argument("--rom", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", default=str(HERE.parent / "makerkit" / "oot_models.json"))
    args = ap.parse_args()
    rom = Path(args.rom).read_bytes()
    romio_oot.Oot(args.rom)  # (refuses any other ROM, by name)
    text = said(section(args.decomp, rom))
    out = Path(args.out)
    if args.check:
        sys.exit(0 if out.is_file() and out.read_text() == text else "make_models: oot_models.json isn't what it writes")
    out.write_text(text)
    print(f"make_models: {out}: {text.count(chr(10)) - 2} models, {len(text)} bytes")


if __name__ == "__main__":
    main()
