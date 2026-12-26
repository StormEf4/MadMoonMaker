#!/usr/bin/env python3
"""
Makes makerkit/mm_textures.json and makerkit/oot_textures.json: the floors, walls and ceilings of the two games' places
that a room's look can have (makerkit/game_textures.py). It reads each place's rooms in your own ROM as the game draws
them, and keeps of each texture only where it is and how it's used: its file's row in the ROM's file table, its place
there, its format and size, how many units across it's drawn at, which faces it's on, and its mean colour (three numbers,
for the stand-in a player without the ROM sees). No picture is kept: whoever has the ROM reads it from there.

A texture that's in a list keeps its name there for good (projects name it); new ones come after.

    python3 maker/make_textures.py --mm YOUR_ROM.z64 --oot YOUR_OOT_ROM.z64      (either, or both)
"""

import argparse
import collections
import hashlib
import itertools
import json
import sys
from pathlib import Path
from types import SimpleNamespace

MAKER = Path(__file__).resolve().parent
sys.path[:0] = [str(MAKER), str(MAKER.parent / "tools")]

from makerkit import fights, game_textures, oot, ootroom, skins  # noqa: E402
from makerkit import rom as romkit  # noqa: E402

A_PLACE = 40      # As many of each place's, those that cover the most first
SMALLEST = 4e4    # The least a texture covers, in square units (a door's trim, a lone lamp: not a wall)
SMALL = 104       # The least a texture's drawn across: a room's widest face has at most sixteen of it
FLAT = 6          # How little a texture's brightness varies, at most, that's as good as a plain colour
BOSSES = {"deku_tree_boss": "deku_tree", "dodongos_cavern_boss": "dodongos_cavern", "jabu_jabu_boss": "jabu_jabu",
          "forest_temple_boss": "forest_temple", "fire_temple_boss": "fire_temple", "water_temple_boss": "water_temple",
          "spirit_temple_boss": "spirit_temple", "shadow_temple_boss": "shadow_temple",
          "ganondorf_boss": "ganons_castle", "ganons_tower": "ganons_castle", "gerudos_fortress": "thieves_hideout",
          "tower_outside": "castle_falling", "tower_falling": "castle_falling", "ganon_boss": "castle_falling"}
TITLES = {"castle_falling": "Ganon's Castle, falling"}  # (a place of several scenes, where the first's name isn't its)
# Majora's Mask's places: their key, name and scenes, in the order the picker has them
PLACES = [
    ("woodfall_temple", "Woodfall Temple", "MITURIN MITURIN_BS"),
    ("snowhead_temple", "Snowhead Temple", "HAKUGIN HAKUGIN_BS"),
    ("great_bay_temple", "Great Bay Temple", "SEA SEA_BS"),
    ("stone_tower_temple", "Stone Tower Temple", "INISIE_N INISIE_R INISIE_BS"),
    ("clock_town", "Clock Town", "TOWN ICHIBA BACKTOWN CLOCKTOWER ALLEY OKUJOU"),
    ("clock_tower", "The Clock Tower", "INSIDETOWER OPENINGDAN"),
    ("town_houses", "Clock Town's houses", "YADOYA SONCHONOIE MILK_BAR POSTHOUSE BOMYA TAKARAYA DOUJOU AYASHIISHOP "
     "8ITEMSHOP KAJIYA SECOM BOWLING TAKARAKUJI TENMON_DAI"),
    ("termina_field", "Termina Field", "00KEIKOKU KAKUSIANA"),
    ("milk_road", "Romani Ranch", "ROMANYMAE F01 F01_B F01C OMOYA KOEPONARACE"),
    ("swamp", "Southern Swamp", "20SICHITAI 24KEMONOMITI 26SARUNOMORI 21MITURINMAE LOST_WOODS KINSTA1 WITCH_SHOP"),
    ("deku_palace", "Deku Palace", "22DEKUCITY DEKU_KING DEKUTES DANPEI"),
    ("mountain", "Snowhead and the Goron Village", "10YUKIYAMANOMURA 10YUKIYAMANOMURA2 11GORONNOSATO 12HAKUGINMAE "
     "14YUKIDAMANOMITI 16GORON_HOUSE 17SETUGEN GORON_HAKA GORONRACE"),
    ("great_bay", "Great Bay and Zora Hall", "30GYOSON 31MISAKI 33ZORACITY 35TAKI KONPEKI_ENT LABO SINKAI KINDAN2 BANDROOM"),
    ("pirates_fortress", "Pirates' Fortress", "KAIZOKU PIRATE TORIDE"),
    ("ikana", "Ikana Canyon", "IKANAMAE IKANA MUSICHOUSE BOTI REDEAD TOUGITES RANDOM"),
    ("ikana_castle", "Ikana Castle", "CASTLE IKNINSIDE"),
    ("graves", "Beneath the graves", "HAKASHITA DANPEI2TEST"),
    ("stone_tower", "Stone Tower", "F40 F41"),
    ("moon", "The Moon", "SOUGEN LAST_DEKU LAST_GORON LAST_ZORA LAST_LINK LAST_BS"),
    ("fairy_fountain", "Fairy Fountains", "YOUSEI_IZUMI"),
    ("swamp_spiders", "Swamp Spider House", "KINSTA1"),
    ("ocean_spiders", "Oceanside Spider House", "KINDAN2"),
    ("beneath_the_well", "Beneath the Well", "REDEAD"),
    ("secret_shrine", "Secret Shrine", "RANDOM"),
    ("deku_shrine", "Deku Shrine", "DANPEI"),
    ("sakons_hideout", "Sakon's Hideout", "SECOM"),
    ("way_to_town", "The way to Clock Town", "OPENINGDAN"),
]


def middle(values):
    return sorted(values)[len(values) // 2]


def places(game, runtime):
    """[(a place's key, its name, [(its scene's file's row, [its rooms'])], [(an object's row, its display lists that draw
    a floor of it)])] of a game's: `runtime`, a manifest, for Majora's Mask's"""
    if game == "mm":
        scenes, objects = runtime["game_scenes"], runtime["models"]["files"]
        grounds = {f["scene"]: f["ground"] for f in fights.FIGHTS.values() if "ground" in f}
        return [(key, name, [(scenes[n]["file"], scenes[n]["rooms"]) for n in names],
                 [(objects[grounds[n][0]], grounds[n][1]) for n in names if n in grounds])
                for key, name, names in ((k, name, ["SCENE_" + n for n in some.split()]) for k, name, some in PLACES)]
    out = collections.OrderedDict()
    for scene, (row, rooms, _title) in ootroom.DUNGEONS.items():
        out.setdefault(BOSSES.get(scene, scene), []).append((row, [row + 1 + i for i in range(rooms)]))
    return [(key, TITLES.get(key, ootroom.DUNGEONS[key][2]), rows, []) for key, rows in out.items()]


def found_in(S, game, rows, things):
    """{a texture's bytes' SHA-1: [its entry, {where: area}, [units a texel]]} of a place's rooms and floors"""
    read, found = game_textures.GAMES[game].files(S), collections.OrderedDict()
    seen = {}  # {(a texture's place, its size, its palette's): its SHA-1, or None where it can't be read}
    for use in itertools.chain(*(skins.room(read, scene, room) for scene, rooms in rows for room in rooms),
                               *(skins.thing(read, *thing) for thing in things)):
        if not game_textures.fits(use.format, use.width, use.height):
            continue
        entry = {"row": use.row, "at": use.at, "format": use.format, "width": use.width, "height": use.height}
        if use.palette is not None:
            entry["palette"] = list(use.palette)
        if any(use.mirror):
            entry["mirror"] = use.mirror
        key = repr(entry)
        if key not in seen:
            raw = game_textures.raw(S, dict(entry, id=game + ":"))
            seen[key] = raw and hashlib.sha1(raw).hexdigest()
        if seen[key] is None:
            continue
        kept = found.setdefault(seen[key], [entry, collections.Counter(), []])
        kept[1][skins.facing(use)] += use.area
        kept[2].append(use.units)
    return found


def make(S, game, runtime):
    path = MAKER / "makerkit" / f"{game}_textures.json"
    # (projects name them: each keeps its name for good, and the new ones come after)
    kept = json.loads(path.read_text())["list"] if path.exists() else []
    out, groups = [], []
    seen = {hashlib.sha1(game_textures.raw(S, t)).hexdigest() for t in kept}
    for group, title, rows, things in places(game, runtime):
        mine = [t for t in kept if t["group"] == group]
        numbers = collections.Counter(t["use"] for t in mine)
        out += mine
        found = found_in(S, game, rows, things)
        for sha, (entry, where, units) in sorted(found.items(), key=lambda kv: -sum(kv[1][1].values())):
            if sha in seen or sum(where.values()) < SMALLEST or numbers.total() >= A_PLACE:
                continue
            use = where.most_common(1)[0][0]
            line = dict({"id": f"{game}:{group}/{use}_{numbers[use] + 1}", "group": group, "use": use}, **entry)
            pixels = game_textures.pixels(S, line)
            n = len(pixels) // 4
            mean = [sum(pixels[k::4]) // n for k in range(3)]
            # (one with holes in it is a grating or a leaf)
            if min(pixels[3::4]) == 0 or sum(abs(v - mean[1]) for v in pixels[1::4]) < FLAT * n:
                continue
            seen.add(sha)
            numbers[use] += 1
            out.append(dict(line, size=max(SMALL, min(1024, int(round(entry["width"] * middle(units) / 8)) * 8)), mean=mean))
        if numbers:
            groups.append([group, title])
    path.write_text("{\"groups\": " + json.dumps(groups) + ",\n \"list\": [\n  " +
                    ",\n  ".join(json.dumps(t) for t in out) + "\n]}\n")
    print(f"{path.name}: {len(out)} textures of {len(groups)} places, {path.stat().st_size // 1024} KB")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--mm", help="Majora's Mask's US 1.0 ROM")
    p.add_argument("--oot", help="Ocarina of Time's US 1.0 ROM")
    p.add_argument("--runtime", default=str(MAKER / "out" / "runtime.json"), help="a runtime's manifest: the games' scenes")
    a = p.parse_args()
    if not a.mm and not a.oot:
        p.error("give a ROM")
    if a.mm:
        make(SimpleNamespace(plain=romkit.plain_rom(Path(a.mm).read_bytes())), "mm", json.loads(Path(a.runtime).read_text()))
    if a.oot:
        make(SimpleNamespace(oot=oot.plain_rom(Path(a.oot).read_bytes())), "oot", None)


if __name__ == "__main__":
    main()
