"""
What Link begins with (maker/README.md, "What Link begins with"; makerkit/parts/link.py): the start record of each thing
he can have, as the runtime reads it; what's refused, and where; and what the editor's panel and a fight's needs are
told of it. With a runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json). That he begins with it is played:
maker/test.sh.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import json
import os
import struct
import sys
import types
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

import makerkit  # noqa: E402
from makerkit import schema, temple_links  # noqa: E402
from makerkit.parts import link  # noqa: E402

FULL = {"hearts": 12, "magic": 2, "defense": True, "rupees": 500, "wallet": 500, "sword": "gilded", "shield": "mirror",
        "has": [t[0] for t in link.THINGS], "arrows": 50, "bombs": 40, "bottles": ["empty", "fairy", "poe"],
        "songs": [s[0] for s in link.SONGS], "buttons": ["hookshot", None, "ice_arrow"]}


def runtime():
    path = os.environ.get("MAKER_RUNTIME") or str(MAKER / "out/runtime.json")
    rt = makerkit.Runtime(json.loads(Path(path).read_text())) if Path(path).exists() else None
    return rt if rt is not None and rt.has("MOD_MAKER_TABLE_START") else None


def project(begins=None, **more):
    p = {"format": "maker-2", "name": "Link", "start": {"scene": "s", "spawn": 0}, "scenes": [
        {"name": "s", "rooms": [{"name": "r", "at": [0, 0], "cells": ["aaaa"] * 4, "legend": {"a": 0}}],
         "spawns": [{"room": "r", "cell": [1, 1], "yaw": 0, "mode": "stand"}]}]}
    p.update({k: v for k, v in dict(more, link=begins).items() if v is not None})
    return p


@unittest.skipIf(runtime() is None, "no manifest of a runtime with a start record (MAKER_RUNTIME, or "
                                    "maker/out/runtime.json)")
class Begins(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.rt = runtime()

    def read(self, begins, **more):
        """The record of a project's start, by its fields' names (mod_maker.h's ModMakerStartRec)"""
        p = project(begins, **more)
        self.assertEqual(schema.validate(p), [])
        got = makerkit.check(p, self.rt)
        self.assertEqual([d for d in got["diagnostics"] if d["level"] == "error"], [])
        rec, = got["context"].tables[self.rt.value("MOD_MAKER_TABLE_START")][1]
        v, at, out = self.rt.value, 0, {}
        self.assertEqual(len(rec), v("sizeof(ModMakerStartRec)"))
        for name, form in (("items", f"{v('MOD_MAKER_START_ITEMS')}B"), ("ammo", f"{v('MOD_MAKER_START_AMMO')}b"),
                           ("upgrades", f"{v('MOD_MAKER_START_UPGRADES')}B"), ("quest", "I"), ("own", "I"),
                           ("equips", "H"), ("health", "H"), ("rupees", "H"), ("magic", "B"), ("defense", "B"),
                           ("buttons", "4B"), ("slots", "4B")):
            got = struct.unpack_from(">" + form, rec, at)
            out[name], at = got if len(got) > 1 else got[0], at + struct.calcsize(">" + form)
        self.assertEqual(at, len(rec))
        return out

    def wrong(self, begins, **more):
        """(What's wrong with it, where) of each error, under the project's "link\""""
        got = makerkit.check(project(begins, **more), self.rt)
        return [(d["code"], d["path"].removeprefix("/link")) for d in got["diagnostics"] if d["level"] == "error"]

    def test_nothing_said_is_a_new_file(self):
        got = makerkit.check(project(), self.rt)
        self.assertNotIn(self.rt.value("MOD_MAKER_TABLE_START"), {k for k, t in got["context"].tables.items() if t[1]})
        v, rec = self.rt.value, self.read({"hearts": 3})
        self.assertEqual(rec["equips"], v("MOD_MAKER_START_EQUIPS") | v("EQUIP_VALUE_SWORD_KOKIRI") |
                         v("EQUIP_VALUE_SHIELD_HERO") << 4)
        self.assertEqual((rec["health"], rec["rupees"], rec["magic"], rec["defense"]), (0x30, 0, 0, 0))
        self.assertEqual(set(rec["items"]), {v("ITEM_NONE")})
        self.assertEqual(set(rec["ammo"]) | set(rec["upgrades"]) | {rec["quest"], rec["own"]}, {0})
        self.assertEqual(rec["buttons"], (v("ITEM_SWORD_KOKIRI"),) + (v("ITEM_NONE"),) * 3)

    def test_all_of_it(self):
        v, rec = self.rt.value, self.read(FULL)
        for name, _, _, item, count, _ in link.THINGS:
            slot = v("SLOT_OCARINA" if name == "ocarina" else f"SLOT_{item}")
            self.assertEqual(rec["items"][slot], v(f"ITEM_{item}"), name)
            if count is not None:
                self.assertEqual(rec["ammo"][slot], {"bow": 50, "bombs": 40}.get(name, count), name)
        for k, name in enumerate(("BOTTLE", "FAIRY", "POE")):
            self.assertEqual(rec["items"][v(f"SLOT_BOTTLE_{k + 1}")], v(f"ITEM_{name}"))
        self.assertEqual([rec["upgrades"][v(f"UPG_{u}")] for u in ("QUIVER", "BOMB_BAG", "WALLET")], [3, 3, 2])
        self.assertEqual(rec["quest"], sum(1 << v(f"QUEST_SONG_{s[2]}") for s in link.SONGS))
        self.assertEqual((rec["health"], rec["rupees"], rec["magic"], rec["defense"]), (0xC0, 500, 2, 1))
        self.assertEqual(rec["equips"] & 0xFF, v("EQUIP_VALUE_SWORD_GILDED") | v("EQUIP_VALUE_SHIELD_MIRROR") << 4)
        self.assertEqual(rec["buttons"], (v("ITEM_SWORD_GILDED"), v("ITEM_HOOKSHOT"), v("ITEM_NONE"), v("ITEM_BOW_ICE")))
        self.assertEqual(rec["slots"], (v("SLOT_NONE"), v("SLOT_HOOKSHOT"), v("SLOT_NONE"), v("SLOT_ARROW_ICE")))

    def test_each_word_is_the_runtimes(self):
        v = self.rt.value
        for name, *_ in link.SWORDS:
            sword = self.read({"sword": name})
            self.assertEqual(sword["equips"] & 0xF == 0, name == "none", name)
            self.assertEqual(sword["buttons"][0] == v("ITEM_NONE"), name == "none", name)
        for name, *_ in link.SHIELDS:
            self.assertEqual(self.read({"shield": name})["equips"] & 0xF0 == 0, name == "none", name)
        for name, _, item in link.BOTTLES:
            self.assertEqual(self.read({"bottles": [name]})["items"][v("SLOT_BOTTLE_1")], v(f"ITEM_{item}"), name)
        for _, _, _, _, _, gives in link.THINGS:
            for gi in gives:
                self.assertIn(f"GI_{gi}", self.rt.m["values"])

    def test_what_he_has_in_each_of_the_games_dungeons(self):
        for id in temple_links.LINKS:
            with self.subTest(dungeon=id):
                self.assertEqual(self.wrong(temple_links.link_of(id), begin="dungeon"), [])
                self.assertEqual(schema.validate(project(temple_links.link_of(id))), [])
        self.assertIsNone(temple_links.link_of("nowhere"))

    def test_songs_bring_the_ocarina(self):
        rec = self.read({"songs": ["sonata"]})
        self.assertEqual(rec["items"][self.rt.value("SLOT_OCARINA")], self.rt.value("ITEM_OCARINA_OF_TIME"))

    def test_the_first_three_are_on_his_buttons(self):
        v = self.rt.value
        rec = self.read({"has": ["hookshot", "bombs", "goron_mask", "lens"]})
        self.assertEqual(rec["buttons"][1:], (v("ITEM_HOOKSHOT"), v("ITEM_BOMB"), v("ITEM_MASK_GORON")))
        # (a bow with arrows of an element is on the button with them)
        rec = self.read({"has": ["bow", "fire_arrow"]})
        self.assertEqual(rec["buttons"][1:], (v("ITEM_BOW_FIRE"), v("ITEM_NONE"), v("ITEM_NONE")))

    def test_the_projects_own_things(self):
        own = [{"id": f"thing{k}", "name": f"Thing {k}", "use": "none"} for k in range(3)]
        rec, v = self.read({"has": ["thing2", "Thing 0"]}, items=own), self.rt.value
        self.assertEqual(rec["own"], 0b101)
        self.assertEqual(rec["buttons"][1:3], (v("ITEM_MOD_MAKER_0") + 2, v("ITEM_MOD_MAKER_0")))
        self.assertEqual(self.wrong({"has": ["thing9"]}, items=own), [("link-unknown", "/has/0")])

    def test_what_isnt_right_is_said_where_it_is(self):
        for begins, code, where in (
                ({"hearts": 0}, "link-number", "/hearts"), ({"hearts": 21}, "link-number", "/hearts"),
                ({"magic": 3}, "link-number", "/magic"), ({"rupees": 100}, "link-number", "/rupees"),
                ({"wallet": 100}, "link-number", "/wallet"), ({"arrows": 31}, "link-number", "/arrows"),
                ({"bombs": 50}, "link-number", "/bombs"), ({"defense": 1}, "link-form", "/defense"),
                ({"sword": "master"}, "link-unknown", "/sword"), ({"shield": "deku"}, "link-unknown", "/shield"),
                ({"has": ["bow", "boomerang"]}, "link-unknown", "/has/1"), ({"has": "bow"}, "link-form", "/has"),
                ({"has": ["fire_arrow"]}, "link-bow", "/has/0"), ({"songs": ["saria"]}, "link-unknown", "/songs/0"),
                ({"bottles": ["empty"] * 7}, "link-bottles", "/bottles"),
                ({"bottles": ["soup"]}, "link-unknown", "/bottles/0"),
                ({"has": ["bow"], "buttons": ["bow", "lens"]}, "link-buttons", "/buttons/1"),
                ({"has": ["bow"], "buttons": ["bow"] * 4}, "link-buttons", "/buttons")):
            self.assertEqual(self.wrong(begins), [(code, where)], begins)

    def test_what_he_may_come_to_have(self):
        def gives(begins=None, **more):
            return link.gives(types.SimpleNamespace(project=project(begins, **more)))
        self.assertEqual(gives(), set())
        self.assertEqual(gives({"has": ["bow"], "shield": "mirror"}), {"bow", "mirror_shield"})
        self.assertEqual(gives(items=[{"name": "Rod", "element": "fire"}]), {"fire"})
        self.assertEqual(gives(people=[{"gives": "GI_QUIVER_40"}, {"sells": ["GI_MASK_GORON", "GI_SHIELD_MIRROR"]}]),
                         {"bow", "goron_mask", "mirror_shield"})

    def test_the_editors_menus(self):
        got = json.loads(json.dumps(link.tables(None)))
        self.assertEqual([t[0] for t in got["things"]], list(link.THING))
        for name, label, icon, *_ in got["things"] + got["swords"] + got["shields"] + got["bottles"]:
            self.assertTrue(label, name)
            for gi in icon if isinstance(icon, list) else [icon]:
                self.assertTrue(gi in self.rt.m["values"] if gi else name in ("none", "deku_princess"), name)
        self.assertTrue(set(got["bow"]) < set(got["magic"]) < set(link.THING))

    def test_what_uses_magic_and_no_magic(self):
        chest = {"kind": "chest", "cell": [2, 2], "gi": "GI_ARROW_FIRE"}
        ring = {"id": "ring", "name": "Ring", "use": "fire", "cost": 8}
        def said(begins=None, put=(), **more):
            p = project(begins, **{"begin": "dungeon", **more})
            p["scenes"][0]["rooms"][0]["put"] = list(put)
            got = makerkit.check(p, self.rt)["diagnostics"]
            return [(d["level"], d["path"], d["message"]) for d in got if d["code"] == "link-magic"]
        self.assertEqual(said() + said({"has": ["bow"]}) + said({"magic": 1}, [chest], items=[ring]), [])
        (level, path, message), = said({"has": ["bow", "lens"]}, [chest], items=[ring])
        self.assertEqual((level, path), ("warning", "/link/magic"))
        self.assertIn("have Fire Arrows, Lens of Truth and Ring, and", message)
        self.assertEqual(len(said(None, [chest])), 1)
        self.assertEqual(said(None, [chest], begin="game"), [])  # (he has what he found on his way there)


if __name__ == "__main__":
    unittest.main()
