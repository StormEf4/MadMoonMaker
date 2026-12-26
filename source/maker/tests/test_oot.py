"""
Ocarina of Time's models as things and people (maker/README.md, "Ocarina of Time's models"; makerkit/oot.py, ootpack.py):
the list has what the picker and a build need and nothing of the ROM's, and a project with one, without that ROM, says
so and nothing else. With your own Ocarina ROM too (MOD_OOT_ROM: US 1.0): one model in forty packed with its first
animation and face, a project of them built, its patch with not a byte of them, and the holes filled by the kit's own
filler as makerkit fills them.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import json
import math
import os
import struct
import sys
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(MAKER), str(MAKER.parent / "tools")]

import fillkit  # noqa: E402
from makerkit import oot, oot_icons, oot_songs, game_textures, ootpack  # noqa: E402
from makerkit.parts import items  # noqa: E402
from makerkit.base import MakerError  # noqa: E402
from makerkit.project import build, check  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402

MANIFEST = Path(os.environ.get("MAKER_RUNTIME", MAKER / "out" / "runtime.json"))
ROM, PLAIN = os.environ.get("MOD_OOT_ROM"), os.environ.get("MAKER_ROM")
SARIA, BLOCK, LINK = "oot:sa/gSariaSkel", "oot:timeblock/gSongOfTimeBlockDL", "oot:link_boy/gLinkAdultSkel"


def project(*put):
    return {"format": "maker-2", "name": "ocarina", "start": {"scene": "s", "spawn": 0},
            "text": {"hi": {"text": "Hi!"}}, "scenes": [{"name": "s", "kind": "normal", "rooms": [
                {"name": "r", "at": [0, 0], "cell": 100, "height": 300, "cells": ["aaaaaa"] * 6, "legend": {"a": 0},
                 "put": list(put)}], "spawns": [{"room": "r", "cell": [3, 5], "yaw": 180}]}]}


FRIENDS = project({"kind": "person", "name": "saria", "model": SARIA, "cell": [1, 1], "talk": [{"say": "hi"}]},
                  {"kind": "thing", "model": BLOCK, "cell": [4, 1]},
                  {"kind": "thing", "model": LINK, "cell": [4, 4], "model_look": {"anim": "Walk"}},
                  {"kind": "thing", "model": LINK, "cell": [1, 4]})


WALLS = [t["id"] for t in game_textures.catalog()["list"] if t["id"].startswith("oot:")]
MASKS = [t["id"] for t in game_textures.catalog()["list"] if t["id"].startswith("mm:")]


def walled(*ids):
    """A room with its floor, its walls and its ceiling of three of the games' textures, the last one tinted and wide"""
    p = project()
    floor, wall, top = ids
    p["scenes"][0]["rooms"][0]["look"] = {"floor": floor, "wall": wall, "ceiling": {
        "texture": top, "color": [200, 180, 160], "size": 256}}
    return p


class List(unittest.TestCase):
    def test_every_model_can_be_picked_and_read(self):
        got = oot.catalog()
        self.assertGreater(len(got["list"]), 1300)
        self.assertEqual(len(got["by_id"]), len(got["list"]))
        groups = {k for k, _ in got["groups"]}
        for m in got["list"]:
            self.assertTrue(m["id"].startswith(oot.PREFIX) and m["name"], m["id"])
            self.assertIn(m["group"], groups, m["id"])
            self.assertTrue(0 < m["file"] < oot.FILES and all(a >> 24 in (4, 5, 6) for a in m["at"]), m["id"])
            for anim in m["anims"] if isinstance(m.get("anims"), list) else ():
                self.assertIn(len(anim), (4,) if m["kind"] == "player" else (3, 4), m["id"])
                if m["kind"] != "player" and len(anim) == 4:  # (in another file)
                    self.assertTrue(0 < anim[3] < oot.FILES, m["id"])
            if isinstance(m.get("anims"), list):
                self.assertEqual(len({a[0] for a in m["anims"]}), len(m["anims"]), m["id"])
            for segment, faces in m.get("faces") or ():
                self.assertTrue(7 < segment < 14 and faces, m["id"])
                self.assertEqual(len({f[0] for f in faces}), len(faces), m["id"])
                self.assertTrue(all(0 < row < oot.FILES for f in faces for row in f[2:]), m["id"])  # (in another file)
            for segment, row in (m.get("with") or {}).items():
                self.assertTrue(7 < int(segment) < 14 and 0 < row < oot.FILES, m["id"])
            if "moves" in m:
                self.assertTrue(0 < len(m["moves"][3]) <= 14, m["id"])  # (the runtime's MAKER_MODEL_MOVES)

    def test_eyes_and_mouths_begin_as_themselves(self):
        for id, usual in (("zl2/gZelda2Skel", ["Eye open", "Eye open", "Mouth serious"]), ("md/gMidoSkel", ["Eye open"]),
                          ("link_boy/gLinkAdultSkel", ["Eyes open", "Mouth closed"]), ("ta/gTalonSkel", ["Eye open", "Skin"]),
                          ("door_killer/object_door_killer_Skel_001BC8", ["Wooden door"]), ("mjin/gWarpPadBaseDL", ["Light"])):
            self.assertEqual([faces[0][0] for _, faces in oot.entry("oot:" + id)["faces"]], usual, id)


@unittest.skipUnless(MANIFEST.exists(), "no runtime (maker/build-runtime.sh)")
class WithoutTheRom(unittest.TestCase):
    def test_it_says_what_it_needs(self):
        got = check(FRIENDS, Runtime(json.loads(MANIFEST.read_text())))
        errors = [d for d in got["diagnostics"] if d["level"] == "error"]
        self.assertEqual({d["code"] for d in errors}, {"oot-none"}, errors)
        self.assertIn("Saria is from Ocarina of Time", errors[0]["message"])

    def test_a_link_it_knows_by_majoras_own_animations(self):
        rt = Runtime(json.loads(MANIFEST.read_text()))
        have = {a.get("symbol") for a in rt.animations_of("link")}
        self.assertEqual([a[3] for a in oot.entry(LINK)["anims"] if a[3] and a[3] not in have], [])


class Textures(unittest.TestCase):
    """The rooms' floors, walls and ceilings of the games' own (game_textures.py)"""

    def test_the_list_has_what_a_build_needs(self):
        got = game_textures.catalog()
        self.assertGreater(len(WALLS), 250)
        self.assertGreater(len(MASKS), 500)
        self.assertEqual(len(got["by_id"]), len(got["list"]))
        for t in got["list"]:
            self.assertTrue(game_textures.fits(t["format"], t["width"], t["height"]), t["id"])
            self.assertIn(game_textures.whole(t), (2, 4, 8), t["id"])
            self.assertIn(t["use"], game_textures.STANDINS, t["id"])
            self.assertEqual("palette" in t, t["format"] in game_textures.PALETTES, t["id"])
            words = [w for c in game_textures.load(t, 0x02000000, (255, 255, 255)) for w in c]
            self.assertLessEqual(len(words), 2 * game_textures.HOLE_COMMANDS, t["id"])
            self.assertLessEqual(4 * len(words), game_textures.hole_size(t) // 16, t["id"])  # (fillkit's budget)

    @unittest.skipUnless(MANIFEST.exists(), "no runtime (maker/build-runtime.sh)")
    def test_without_the_rom_it_says_so(self):
        got = check(walled(*WALLS[:3]), Runtime(json.loads(MANIFEST.read_text())))
        self.assertEqual({d["code"] for d in got["diagnostics"] if d["level"] == "error"}, {"oot-none"})

    @unittest.skipUnless(MANIFEST.exists(), "no runtime (maker/build-runtime.sh)")
    def test_a_name_it_hasnt_is_refused(self):
        got = check(walled("oot:nowhere/wall_1", *WALLS[:2]), Runtime(json.loads(MANIFEST.read_text())))
        self.assertIn("texture-unknown", {d["code"] for d in got["diagnostics"]})

    @unittest.skipUnless(MANIFEST.exists(), "no runtime (maker/build-runtime.sh)")
    def test_a_check_needs_no_rom_for_the_games_own(self):
        got = check(walled(*MASKS[:3]), Runtime(json.loads(MANIFEST.read_text())))
        self.assertEqual([d for d in got["diagnostics"] if d["level"] == "error"], [])
        self.assertEqual((got["context"].objects.unread, got["context"].objects.needs()), (3, []))

    @unittest.skipUnless(ROM and PLAIN and MANIFEST.exists(), "no MOD_OOT_ROM, no MAKER_ROM or no runtime")
    def test_each_kind_is_a_hole_of_zeros_the_kits_filler_fills(self):
        rom, rt = oot.plain_rom(Path(ROM).read_bytes()), Runtime(json.loads(MANIFEST.read_text()))
        S = {"oot": rom, "plain": Path(PLAIN).read_bytes()}
        kinds = {}
        for t in game_textures.catalog()["list"]:
            kinds.setdefault((game_textures.game_of(t), t["format"], t["width"], t["height"], str(t.get("mirror"))), t["id"])
        ids = list(kinds.values())
        for k in range(0, len(ids), 3):
            three = (ids + ids[:2])[k:k + 3]
            ctx = build(walled(*three), rt, rt.m["pool_vrom"], oot=rom, plain=S["plain"])[1]
            self.assertEqual(ctx.objects.needs(), ["oot"] if any(t.startswith("oot:") for t in three) else [])
            table = fillkit.decode_table(ctx.pool_bytes[ctx.pool_bytes.index(fillkit.MAGIC):])
            self.assertEqual(len(table.pieces), 3)
            sources = {s.name: s for s in table.sources}
            files = {(s.game, s.a): s for s in table.sources}
            self.assertEqual(len(files), len(sources))
            for piece, (start, at, made, _, _) in zip(table.pieces, ctx.objects.holes):
                self.assertEqual((piece.hole_vrom, piece.hole_offset, piece.size), (start, at, made.size))
                data = next(f[2] for f in ctx.files.files if f[0] == start)
                self.assertIn(start, ctx.files.holes)
                self.assertFalse(any(data[at:at + made.size]), three)
                self.assertEqual(data[at + made.size:at + made.size + 8], bytes.fromhex("DF00000000000000"))
                fillkit.check_piece(piece, sources)
                read = {s.name: game_textures.GAMES[made.game].files(S)(made_row) for made_row, name in made.sources.items()
                        for s in table.sources if s.name == name}
                self.assertEqual(fillkit.build_piece(piece, sources, read), made.image)


def geared(*made):
    """A room with a project's items (songs: `music` of the first, its scene's)"""
    return dict(project(), items=[{"id": f"i{n}", "name": f"Item {n}", **it} for n, it in enumerate(made)])


def singing(*songs):
    """A scene each, with a song of Ocarina's each"""
    p = project()
    first = p["scenes"][0]
    p["scenes"] = [dict(json.loads(json.dumps(first)), name=f"s{n}", music=s) for n, s in enumerate(songs)]
    p["start"]["scene"] = "s0"
    return p


def errors(p, rt, **k):
    return [d for d in check(p, rt, **k)["diagnostics"] if d["level"] == "error"]


@unittest.skipUnless(MANIFEST.exists(), "no runtime (maker/build-runtime.sh)")
class Items(unittest.TestCase):
    """What an item can do beyond a shot (parts/items.py), and Ocarina's item pictures and songs in a check"""

    @classmethod
    def setUpClass(cls):
        cls.rt = Runtime(json.loads(MANIFEST.read_text()))

    def test_every_use_and_its_own_numbers(self):
        self.assertEqual(errors(geared(
            {"use": "throw", "element": "ice", "model": "gi_sword_4/sword_great_fairy", "model_size": 2},
            {"use": "smash", "damage": 4, "model": "gi_stick/deku_stick"}, {"use": "guard", "seconds": 60, "cost": 96},
            {"use": "return", "cost": 12}, {"use": "mask", "power": "hover"}, {"use": "mask", "power": "glide"}), self.rt), [])

    def test_what_isnt_its_own_is_refused_at_its_place(self):
        for it, key in (({"use": "heal", "amount": 16, "element": "fire"}, "element"), ({"use": "shot", "seconds": 3}, "seconds"),
                        ({"use": "mask", "power": "run", "cost": 4}, "cost"), ({"use": "shot", "model_size": 2}, "model_size"),
                        ({"use": "guard", "model": "gi_stick/deku_stick"}, "model"),
                        ({"use": "throw", "element": "mud"}, "element")):
            got = errors(geared(it), self.rt)
            self.assertEqual([d["path"] for d in got], [f"/items/0/{key}"], (it, got))

    def test_a_model_is_turned_by_its_handle(self):
        """Its head up in his hands, its point ahead as it flies: the runtime's turns (about y, x, then z) undone"""
        def turned(turn, v):
            x, y, z = (a * math.pi / 0x8000 for a in turn)
            v = (v[0] * math.cos(z) - v[1] * math.sin(z), v[0] * math.sin(z) + v[1] * math.cos(z), v[2])
            v = (v[0], v[1] * math.cos(x) - v[2] * math.sin(x), v[1] * math.sin(x) + v[2] * math.cos(x))
            return (v[0] * math.cos(y) + v[2] * math.sin(y), v[1], v[2] * math.cos(y) - v[0] * math.sin(y))
        for name, (up, side, _, _) in items.HELD.items():
            self.assertGreater(turned(items.turn_of(up, side), up)[1], 0.99, name)
            self.assertGreater(turned(items.turn_of(items.cross(up, side), up), up)[2], 0.99, name)

    def test_a_picture_of_ocarinas_needs_its_rom_only_to_be_seen(self):
        got = check(geared({"icon": "oot:boomerang"}), self.rt)["diagnostics"]
        self.assertEqual([d["level"] for d in got], ["warning"], got)
        self.assertEqual([d["path"] for d in errors(geared({"icon": "oot:nothing"}), self.rt)], ["/items/0/icon"])
        self.assertEqual(len(oot_icons.icons(None)), len(oot_icons.LIST))

    def test_a_song_needs_its_rom_and_its_name(self):
        self.assertEqual({d["code"] for d in errors(singing("oot:forest_temple"), self.rt)}, {"oot-none"})
        self.assertTrue(errors(singing("oot:no_such_song"), self.rt))
        self.assertEqual(len(oot_songs.songs()["songs"]), len(oot_songs.SONGS))


@unittest.skipUnless(ROM and MANIFEST.exists(), "no Ocarina ROM (MOD_OOT_ROM)")
class WithTheRom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rom = Path(ROM).read_bytes()
        cls.rt = Runtime(json.loads(MANIFEST.read_text()))

    def test_one_in_forty_packs(self):
        for m in oot.catalog()["list"][::40]:
            made = ootpack.piece(self.rom, m["id"], (None,), [(k, None) for k in range(len(m.get("faces") or ()))])
            self.assertTrue(0 < made.size < 0x20000 and made.size % 16 == 0, m["id"])
            self.assertEqual(made.at(m["at"][0]) >> 24, 6, m["id"])

    def test_a_picture_in_another_file_comes_with_it(self):
        files = oot.files({"oot": self.rom})
        pad = oot.entry("oot:mjin/gWarpPadBaseDL")
        got = ootpack.piece(self.rom, pad["id"], (None,), [(0, "Fire"), (0, "Water")])
        for said, address, row in [f for f in pad["faces"][0][1] if f[0] in ("Fire", "Water")]:
            at = got.at(address, row) & 0xFFFFFF
            self.assertEqual(got.image[at:at + 64 * 64], files(row)[:64 * 64], said)
        hall = oot.entry("oot:mori_hineri1/@24E0")
        self.assertIn(hall["with"]["8"], ootpack.piece(self.rom, hall["id"]).rows.values())

    def test_a_name_it_hasnt_is_refused(self):
        with self.assertRaises(MakerError):
            ootpack.piece(self.rom, "oot:sa/gNobodySkel")

    def hollow(self, got):
        """The check's holes, each with nothing in it, not a run of what fills it in the pool, and the fill's table
        listing them"""
        self.assertEqual([d for d in got["diagnostics"] if d["level"] == "error"], [])
        objects = got["context"].objects
        pool = got["context"].pool_bytes
        table = fillkit.decode_table(pool[pool.index(fillkit.MAGIC):])
        self.assertEqual([p.size for p in table.pieces], [made.size for _, _, made, _, _ in objects.holes])
        for start, _, made, at, mark in objects.holes:
            self.assertEqual(struct.unpack_from(">I", pool, at), (0,))
            data = next(f[2] for f in got["context"].files.files if f[0] == start)
            self.assertFalse(any(data), "a hole has something in it")
            image = made.image
            runs = [image[i:i + 32] for i in range(0, len(image) - 31, 32)]
            self.assertFalse([r for r in runs if len(set(r)) > 8 and r in pool])
        return objects.holes

    def test_songs_and_pictures_are_holes_the_filler_fills(self):
        p = singing("oot:forest_temple", "oot:fire_temple")
        p["items"] = [{"id": "b", "name": "B", "icon": "oot:boomerang"}]
        holes = self.hollow(check(p, self.rt, oot=self.rom))
        self.assertEqual(len(holes), 2)  # (the songs' one file, and the pictures')
        self.assertIn(oot_icons.BYTES, [made.size for _, _, made, _, _ in holes])

    def test_a_project_is_hollow_and_the_kits_filler_fills_it(self):
        self.assertEqual(len(self.hollow(check(FRIENDS, self.rt, oot=self.rom))), 3)  # (one Link: both ask one object)


if __name__ == "__main__":
    unittest.main()
