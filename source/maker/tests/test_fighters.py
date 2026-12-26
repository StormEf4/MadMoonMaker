"""
The bodies and attack cards bosses and creatures share (maker/README.md, "Bodies and attack cards"; makerkit/fighters.py,
parts/fight.py, creatures.py): every ready-made fighter's model, animations, voice and attacks are ones the lists and the
runtime have, as a creature and as a boss; one put in a room of its own checks clean (with your own Ocarina ROM too,
MOD_OOT_ROM: US 1.0); and a body changed under its attacks leaves the first one's animations out with a warning.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import json
import os
import re
import sys
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(MAKER), str(MAKER.parent / "tools")]

from makerkit import fighters, oot  # noqa: E402
from makerkit.parts import creatures, fight  # noqa: E402
from makerkit.project import check  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402

MANIFEST = Path(os.environ.get("MAKER_RUNTIME", MAKER / "out" / "runtime.json"))
ROM = os.environ.get("MOD_OOT_ROM")
FIGHTERS = fighters.FIGHTERS


def project(*put, **more):
    return {"format": "maker-2", "name": "fighters", "start": {"scene": "s", "spawn": 0},
            "flags": ["won"], "scenes": [{"name": "s", "rooms": [
                {"name": "r", "box": [-500, -500, 500, 500], "height": 500, "put": list(put)}],
                "spawns": [{"room": "r", "pos": [0, 0, 400], "yaw": 180}]}], **more}


def boss(look, **more):
    return dict({"kind": "boss", "pos": [0, 0, -150], "look": look, "reward": {"flag": "won"},
                 "phases": [{"from": 1.0, "cards": [{"kind": "charge"}]}]}, **more)


def creature(**more):
    return dict({"kind": "creature", "pos": [0, 0, -150]}, **more)


class ReadyMade(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not MANIFEST.exists():
            raise unittest.SkipTest("no runtime (maker/build-runtime.sh)")
        cls.runtime = Runtime(MANIFEST)
        cls.rom = Path(ROM).read_bytes() if ROM else None

    def found(self, p):
        """The codes of what the check finds, but for the meter's and (with no Ocarina ROM) that it's missing"""
        got = check(p, self.runtime, **({"oot": self.rom} if self.rom else {}))["diagnostics"]
        return [d for d in got if not d["code"].startswith("meter") and d["code"] != "oot-none"]

    def test_the_runtime_has_every_voice(self):
        text = (MAKER / "runtime" / "parts" / "boss.py").read_text()
        said = set(re.search(r'VOICES = \(\n(.*?)\)\.split\(\)', text, re.S).group(1).replace('"', " ").split())
        self.assertEqual(said, {v for voice in fighters.VOICES.values() for v in voice})
        self.assertLessEqual({f["voice"] for f in FIGHTERS.values() if f.get("voice")}, set(fighters.VOICES))

    def test_every_animation_named_is_its_models(self):
        ocarinas = oot.catalog()["by_id"]
        for key, f in FIGHTERS.items():
            if not str(f.get("model", "")).startswith(oot.PREFIX):
                continue  # (Majora's Mask's are the manifest's: the check below reads them)
            model = ocarinas[f["model"]]
            if not isinstance(model.get("anims"), list):
                continue
            have = {a[0] for a in model["anims"]}
            for pose, name in fight.poses_of(f["poses"]).items():
                self.assertIn(pose, fight.POSES, key)
                self.assertIn(name, have, f"{key}'s {pose}")

    def test_each_one_checks_clean(self):
        for key, f in FIGHTERS.items():
            if f["group"] != "boss":
                self.assertEqual(self.found(project(creature(creature=key))), [], key)
            if "boss" in f:
                put = boss(key, health=f["boss"]["health"], phases=f["boss"]["phases"], scale=f.get("boss_size", 1))
                self.assertEqual(self.found(project(put)), [], key)

    def test_a_card_of_the_projects_calls_a_creature(self):
        put = boss("gohma", phases=[{"from": 1.0, "cards": ["call"]}])
        self.assertEqual(self.found(project(put, cards={"call": {"kind": "summon", "creature": "gohma_larva"}})), [])

    def test_another_body_under_its_attacks(self):
        got = self.found(project(creature(look={"model": "oot:sk2/gStalfosSkel"},
                                          cards=[{"kind": "swipe", "attack_anim": "No such move"}])))
        if self.rom or got:
            self.assertEqual({(d["level"], d["code"]) for d in got} - {("warning", "card-anim")}, set(), got)
        swapped = [d for d in got if d["code"] == "card-anim"]
        self.assertTrue(not self.rom or swapped and swapped[0]["path"].endswith("/cards/0/attack_anim"), got)

    def test_what_cannot_be_beaten_or_built_is_said(self):
        for want, p in (("creature-unknown", project(creature(creature="no such thing"))),
                        ("creature-bodiless", project(creature())),
                        ("never-down", project(creature(creature="stalfos", tough={"armour": "down", "stuns": []})))):
            self.assertIn(want, [d["code"] for d in self.found(p)], want)

    def test_majoras_own_need_only_its_rom(self):
        """What a ready-made one of Majora's Mask's calls in is that game's too"""
        def cards(f):
            for phase in (f.get("boss") or {}).get("phases", ()):
                yield from phase["cards"]
            yield from (f.get("creature") or {}).get("cards", ())

        def ocarinas(f):
            return "oot:" in json.dumps({k: v for k, v in f.items() if k not in ("boss", "creature")})
        for name, f in FIGHTERS.items():
            for c in () if ocarinas(f) else cards(f):
                called = c.get("creature") if isinstance(c, dict) else None
                self.assertFalse(called and ocarinas(FIGHTERS[called]), f"{name} calls {called}")

    def test_every_drop_is_a_row_of_the_games_table(self):
        self.assertTrue(all(v == -1 or v % 16 == 0 for v in creatures.DROPS.values()))


if __name__ == "__main__":
    unittest.main()
