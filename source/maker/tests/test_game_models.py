"""
The game's models as things and people (maker/README.md, "The game's models"; makerkit/parts/models.py, models.py,
gfxread.py). With the runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json): every model has what the picker
shows and what the runtime needs, a room's things and people can be any of them with every setting, and what's wrong is
said by its key; the editor's own tables (the enemies' words and models, src/people/words.js and src/models/stand.js)
name what makerkit and the manifest have. With your ROM too (MAKER_ROM: Majora's Mask US 1.0): one model in eight, and
every one the editor's tables name, read as the editor draws it: triangles, textures of their size, inside its box.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import json
import os
import re
import sys
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

from makerkit import models, preview  # noqa: E402
from makerkit.parts.puzzles import ENEMIES  # noqa: E402
from makerkit.project import check  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402

MANIFEST = Path(os.environ.get("MAKER_RUNTIME", MAKER / "out" / "runtime.json"))
EDITOR = MAKER / "web/editor/src"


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
        words = (EDITOR / "people/words.js").read_text()
        words = words[words.index("export const ENEMIES = {"):words.index("export const enemyWords")]
        said = {k: re.findall(r'\["(\w+)", "', v) for k, v in re.findall(r"\n  (\w+): \{ name(.*?)\]\] \}", words, re.S)}
        self.assertEqual(said, {k: list(e[2]) for k, e in ENEMIES.items()})
        stand = js_table("models/stand.js", "ENEMY_MODELS")
        self.assertEqual(set(stand), set(ENEMIES))

    def test_the_editors_models_are_the_runtimes(self):
        text = (EDITOR / "models/stand.js").read_text()
        for name in self.named(text):
            self.assertIn(name, self.ids)

    @staticmethod
    def named(text):
        return [n for n in re.findall(r'"(\w+/[@\w]+)"', text)]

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


if __name__ == "__main__":
    unittest.main()
