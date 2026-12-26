"""
The game's models as things and people (maker/README.md, "The game's models"; makerkit/parts/models.py, models.py,
gfxread.py). With the runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json): every model has what the picker
shows and what the runtime needs, a room's things and people can be any of them with every setting, and what's wrong is
said by its key; the editor's own tables (the enemies' words and models, src/people/enemies.js, src/models/stand.js and
ocarina.js) name what makerkit and the manifest have. With your ROM too (MAKER_ROM: Majora's Mask US 1.0): one model in
eight, and every one the editor's tables name, read as the editor draws it: triangles, textures of their size, inside its
box; and every one there is, with Ocarina of Time's too (MOD_OOT_ROM), has each picture its lists read given to it.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import json
import os
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

from makerkit import gfxread, models, oot, oot_actors, preview  # noqa: E402
from makerkit.parts import models as packed  # noqa: E402
from makerkit.parts.puzzles import ENEMIES  # noqa: E402
from makerkit.project import check  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402
from makerkit.temple import ON_WALLS  # noqa: E402

MANIFEST = Path(os.environ.get("MAKER_RUNTIME", MAKER / "out" / "runtime.json"))
EDITOR = MAKER / "web/editor/src"
# Models that read a picture no actor of the game's gives them: early ones it never shows, and loose pieces
UNGIVEN = {"oF1d_map/@3298", "oot:oF1s/object_oF1s_Skel_000110", "oot:oE1s/object_oE1s_Skel_000190",
           "oot:kingdodongo/@245F0"}
# Those whose lists call a segment a picture's at as if it were a list, which their packer has call an empty one
CALLING = {"oot:tw/gTwinrovaSkel"}


def project(*put):
    return {"format": "maker-2", "name": "models", "start": {"scene": "s", "spawn": 0}, "text": {"hi": {"text": "Hi!"}},
            "scenes": [{"name": "s", "kind": "normal", "rooms": [
                {"name": "r", "at": [0, 0], "cell": 100, "height": 300, "cells": ["aaaaaa"] * 6, "legend": {"a": 0},
                 "put": list(put)}], "spawns": [{"room": "r", "cell": [3, 5], "yaw": 180}]}]}


def js_table(file, name):
    """The keys and strings of one of the editor's tables: {key: [the strings in its value]}"""
    text = (EDITOR / file).read_text()
    text = text[text.index(f"const {name} = {{"):]
    text = text[:text.index("\n};")]
    return {k: re.findall(r'"((?:[^"\\]|\\.)*)"', v) for k, v in re.findall(r"\n  (\w+): (.*?)(?=\n  \w+: |\Z)", text, re.S)}


@unittest.skipUnless(MANIFEST.exists(), "no runtime (maker/build-runtime.sh)")
class Models(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rt = Runtime(json.loads(MANIFEST.read_text()))
        cls.list = cls.rt.models["list"]
        cls.ids = {m["id"]: m for m in cls.list}
        cls.both = {**cls.ids, **{m["id"]: m for m in oot.catalog()["list"]}}

    def problems(self, *put):
        r = check(project(*put), self.rt)
        return [(d["path"], d["message"]) for d in r["diagnostics"] if d["level"] == "error"]

    def test_every_model_can_be_picked(self):
        groups = {k for k, _ in self.rt.models["groups"]}
        self.assertGreater(len(self.list), 1500)
        for m in self.list:
            with self.subTest(m["id"]):
                self.assertTrue(m["name"].strip())
                self.assertNotRegex(m["name"], r"_|Skel\b|DL\b|0x")
                self.assertIn(m["group"], groups)
                self.assertTrue(m["scale"] > 0 and len(m["box"]) == 6)
                self.assertTrue(all(a <= b for a, b in zip(m["box"][:3], m["box"][3:])))
        names = [(m["name"], m["group"]) for m in self.list]
        self.assertEqual(len(names), len(set(names)), "two of a group with one name")

    def test_a_things_settings(self):
        moving = next(m for m in self.list if m.get("anims") not in (None, "link") and len(m["anims"]) > 2 and
                      m.get("faces") and m.get("group") == "people")
        look = {"anim": moving["anims"][2][0], "speed": 0.5, "play": "once", "frame": 3, "tint": [255, 0, 0], "wash": 0.3,
                "faces": [moving["faces"][0][1][-1][0]]}
        base = {"kind": "thing", "model": moving["id"], "cell": [1, 1]}
        self.assertEqual(self.problems({**base, "model_look": look, "scale": 2, "stretch": [1, 2, 1], "lean": [10, -5],
                                        "raise": 40, "shadow": False, "solid": "box", "hit": "break", "hits": 3,
                                        "drop": "heart", "motion": "slide", "start": 0.5, "touch": "hurt", "amount": 8}), [])
        for motion in ("still", "spin", "bob", "circle", "float", "slide", "lift", "rock", "face"):
            self.assertEqual(self.problems({**base, "motion": motion}), [], motion)
        person = {"kind": "person", "name": "x", "model": moving["id"], "cell": [2, 2], "talk": [{"say": "hi"}],
                  "model_look": {**look, "talk": moving["anims"][1][0]}, "turns": False}
        self.assertEqual(self.problems(person), [])

    def test_whats_wrong_is_said_by_its_key(self):
        cow = {"kind": "thing", "model": "cow/gCowSkel", "cell": [1, 1]}
        for bad, key in (({**cow, "model": "cow/none"}, "model"), ({**cow, "model_look": {"anim": "Fly"}}, "anim"),
                         ({**cow, "solid": "soft"}, "solid"), ({**cow, "scale": 0}, "scale"),
                         ({"kind": "thing", "cell": [1, 1], "solid": "box"}, "solid")):
            got = self.problems(bad)
            self.assertTrue(got and got[0][0].endswith("/" + key), (bad, got))

    def test_the_editors_enemies(self):
        text = (EDITOR / "people/enemies.js").read_text()
        words = text[text.index("export const ENEMIES = {"):text.index("export const ON_WALL")]
        said = {k: re.findall(r'\["(\w+)", "', v) for k, v in re.findall(r"\n  (\w+): \{ name(.*?)\]\] \}", words, re.S)}
        self.assertEqual(said, {k: list(e[2]) for k, e in ENEMIES.items()})
        # Those that live in water, cling to a wall or go along a path, as makerkit has them
        lives = {w: {k for k, v in re.findall(r"\n  (\w+): \{ name(.*?)\]\] \}", words, re.S) if f"{w}: true" in v}
                 for w in ("water", "wall")}
        self.assertLessEqual(set(oot_actors.SWIMS), lives["water"])
        self.assertEqual(lives["wall"], {k for k in ON_WALLS if k in ENEMIES})
        along = re.search(r"const ALONG = \{(.*?)\};", text)[1]
        self.assertEqual({(k, v) for k, vs in re.findall(r"(\w+): \[(.*?)\]", along) for v in re.findall(r'"(\w+)"', vs)},
                         set(oot_actors.PATHS))
        stand = {**js_table("models/stand.js", "ENEMY_MODELS"), **js_table("models/ocarina.js", "OCARINA")}
        self.assertEqual(set(stand), set(ENEMIES))

    def test_the_editors_models_are_the_runtimes(self):
        text = (EDITOR / "models/stand.js").read_text()
        for name in self.named(text):
            self.assertIn(name, self.ids)

    @staticmethod
    def named(text):
        return [n for n in re.findall(r'"(\w+/[@\w]+)"', text)]

    def test_a_model_begins_with_the_setup_the_game_draws_it_after(self):
        """The game's setup lists by number (gfxread.SETUPS: what the editor's own reader begins with), one named only
        where it isn't the usual; and what only sets a colour is drawn in the buffer of what it colours"""
        both = self.both
        for id, m in both.items():
            self.assertIn(m.get("setup", 0), gfxread.SETUPS, id)
            self.assertNotEqual(m.get("setup"), gfxread.USUAL, id)
        for id, setup in (("gameplay_keep/gEffDustDL", 0), ("gameplay_keep/gCircleShadowDL", 44),
                          ("oot:gameplay_keep/gEffDustDL", 61), ("oot:gameplay_keep/gCircleShadowDL", 44),
                          ("fz/gFreezardBodyIntactDL", 128), ("oot:bl/gBiriSkel", 129)):
            self.assertEqual(both[id]["setup"], setup, id)
        for id in ("gi_rupy/rupee_green", "oot:gi_rupy/rupee_gold"):  # (its colour, its shell; its edge's colour, its edge)
            self.assertEqual(both[id]["see"], 0b1100, id)
        # ... and one the game draws after a list that's only its material has that before it
        for id in ("kanban/gSignPostUpperModelDL", "death/gGomessBatFrame1DL", "oot:kanban/@1488", "oot:fz/gFreezardSteamDL"):
            self.assertEqual(len(both[id]["at"]), 2, id)

    def test_an_items_lists_come_in_the_order_the_game_draws_them(self):
        """... not its table's, so that each colour is before what it colours, and none is painted by hand"""
        for id in ("gi_bombpouch/bomb_bag_30", "oot:gi_bombpouch/bomb_bag_30", "oot:gi_arrowcase/quiver_40",
                   "oot:gi_scale/scale_silver", "oot:gi_gloves/gold_gauntlets", "oot:gi_clothes/tunic_goron"):
            m = self.both.get(id)
            self.assertTrue(m and not m.get("paints"), (id, m))
        self.assertEqual([p[0] for p in self.both["oot:gi_jewel/goron_s_ruby"]["paints"]], [8, 9])  # (whole: two parts)

    def test_a_colour_has_its_own_shade(self):
        """A flame's yellow has red in its shade: as the list has it, in the runtime's record, and as the editor draws
        it; a colour a person picks has a shade half as bright"""
        for id, m in self.both.items():
            shades = {tuple(p[3]) for p in m.get("paints") or () if len(p) > 3}
            self.assertLess(len(shades), 2, id)  # (the record has one)
            self.assertTrue(all(p[1] == 3 for p in m.get("paints") or () if len(p) > 3), id)
        flame = self.ids["gameplay_keep/gEffFire1DL"]
        self.assertEqual(flame["paints"], [[8, 3, [255, 255, 0], [255, 0, 0]]])
        self.assertEqual(self.both["oot:fw/gFlareDancerSkel"]["paints"][0], [8, 3, [255, 255, 0], [255, 0, 0]])
        splash = self.ids["zo/gZoraSplashModelDL"]
        self.assertEqual((splash["paints"], splash["alpha"]), ([[0, 3, [180, 180, 180], [200, 200, 200]]], 0))
        ctx = SimpleNamespace(runtime=self.rt, models={}, pool=SimpleNamespace(add=lambda _: 0))
        # (the shade; a bit for each place that has it, bit 0 the one before all, bit 1 segment 8; and its alpha)
        for m, look, end in ((flame, {}, [255, 0, 0, 2, 255]), (flame, {"paints": [[200, 100, 40]]}, [0, 0, 0, 0, 255]),
                             (splash, {}, [200, 200, 200, 1, 0])):
            self.assertEqual(packed.pack(ctx, m, look, "it", m["object"])[-8:], bytes([*end, 0, 0, 0]), (m["id"], look))
        if os.environ.get("MAKER_ROM"):
            s = preview.State(self.rt)
            s.plain = Path(os.environ["MAKER_ROM"]).read_bytes()
            for m, look, light, shade in ((flame, None, (255, 255, 0), (255, 0, 0, 255)),
                                          (flame, {"paints": [[200, 100, 40]]}, (200, 100, 40), (100, 50, 20, 255)),
                                          (splash, None, (180, 180, 180), (200, 200, 200, 0))):
                r = models.read(s, m["id"], look)
                self.assertEqual((tuple(r.prim[:3]), tuple(r.env)), (light, shade), (m["id"], look))

    def test_the_actors_own_combiners_are_the_runtimes(self):
        """gfxread.SETUPS past the game's own: the usual setup's, each with a combiner of sMakerModelCombiners, in order"""
        text = (Path(gfxread.__file__).parent.parent / "runtime/src/kit/maker_model.inc.c").read_text()
        text = text[text.index("sMakerModelCombiners[] = {"):]
        colour = {"COMBINED": 0, "TEXEL0": 1, "TEXEL1": 2, "PRIMITIVE": 3, "SHADE": 4, "ENVIRONMENT": 5, "1": 6}
        a = {**colour, "PRIM_LOD_FRAC": 6, "0": 7}
        colour = {**colour, "PRIM_LOD_FRAC": 14, "0": 31}
        words = []
        for said in re.findall(r"gsDPSetCombineLERP\(([^)]*)\)", text[:text.index("};")]):
            v = [(colour if k % 8 < 4 else a)[w.strip()] for k, w in enumerate(said.split(","))]
            words.append((0xFC << 24 | (v[0] & 15) << 20 | v[2] << 15 | v[4] << 12 | v[6] << 9 | (v[8] & 15) << 5 | v[10],
                          (v[1] & 15) << 28 | (v[3] & 7) << 15 | v[5] << 12 | v[7] << 9 | (v[9] & 15) << 24 | v[12] << 21 |
                          v[14] << 18 | (v[11] & 7) << 6 | v[13] << 3 | v[15]))
        own = [n for n in sorted(gfxread.SETUPS) if n > 127]
        self.assertEqual(own, list(range(128, 128 + len(words))))
        self.assertEqual([gfxread.SETUPS[n][:2] for n in own], words)

    @unittest.skipUnless(os.environ.get("MAKER_ROM"), "no MAKER_ROM")
    def test_read_from_the_rom(self):
        s = preview.State(self.rt)
        s.plain = Path(os.environ["MAKER_ROM"]).read_bytes()
        bare = []
        for m in [self.ids[n] for n in self.named((EDITOR / "models/stand.js").read_text())] + self.list[::8]:
            with self.subTest(m["id"]):
                got = models.model(s, m["id"])
                self.assertTrue(got["groups"])
                for t in got["textures"]:
                    self.assertEqual(len(t["rgba"]), 4 * t["width"] * t["height"])
                for g in got["groups"]:
                    self.assertEqual(len(g["positions"]), 12 * g["count"])
                    self.assertTrue(g["texture"] is None or g["texture"] < len(got["textures"]))
            if not m.get("piece") and not got["textures"]:
                bare.append(m["id"])
        self.assertLess(len(bare), 12, bare)  # (a few of the game's are only coloured)

    @unittest.skipUnless(os.environ.get("MAKER_ROM"), "no MAKER_ROM")
    def test_every_picture_a_model_reads_is_given_it(self):
        s = preview.State(self.rt)
        s.plain = Path(os.environ["MAKER_ROM"]).read_bytes()
        both = list(self.list)
        if os.environ.get("MOD_OOT_ROM"):
            s.oot = Path(os.environ["MOD_OOT_ROM"]).read_bytes()
            both += oot.catalog()["list"]
        ungiven, calling = set(), set()
        for m in both:
            r = models.read(s, m["id"])
            faces, paints = ({row[0] for row in m.get(k) or ()} for k in ("faces", "paints"))
            for segment, asked in r.asks.items():
                kinds = {a[0] for a in asked}
                if 7 < segment < 14 and "tex" in kinds and segment not in faces:
                    ungiven.add(m["id"])
                if segment in faces and "dl" in kinds and segment not in paints and \
                        not r.is_material(m["faces"][0][1][0][1]):
                    calling.add(m["id"])
            if faces & paints:
                self.assertTrue(m.get("limb"), m["id"])  # (the faces one limb's, the colours the others')
        self.assertEqual((ungiven, calling), ({k for k in UNGIVEN if k in {m["id"] for m in both}},
                                              {k for k in CALLING if k in {m["id"] for m in both}}))


if __name__ == "__main__":
    unittest.main()
