"""
The meter's rooms against the ways between them (makerkit/meter.py; maker/README.md, "The meter"), and the object
lists it reads, the kit's as it writes them (makerkit/scene.py's meter_facts, scenekit's Scene.room_objects): a room a
hall joins to another counts both rooms' objects, where a room an opening joins counts its own; and a boss door's object
heads both its rooms' lists in the meter's reading and in the room files written, so it stays loaded through their room
change; and a room with nothing in it reads its "empty". With a runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json).

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import copy
import json
import os
import sys
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

import makerkit  # noqa: E402
from makerkit import meter  # noqa: E402

import scenekit  # noqa: E402 (the kit's tools/, which makerkit puts on the path)


def runtime():
    path = os.environ.get("MAKER_RUNTIME") or str(MAKER / "out/runtime.json")
    return makerkit.Runtime(json.loads(Path(path).read_text())) if Path(path).exists() else None


def keep(way="hall"):
    """The rooms sample (projects/rooms.json) with a pot put in its court and a keese in its pool, two rooms its hall
    joins (or a way of kind `way` there), each with an object of its own"""
    project = json.loads((MAKER / "projects/rooms.json").read_text())
    scene = project["scenes"][0]
    named = {r["name"]: r for r in scene["rooms"]}
    named["court"].setdefault("put", []).append({"kind": "pot", "cell": [5, 5]})
    named["pool"].setdefault("put", []).append({"kind": "enemy", "cell": [0, 3], "enemy": "keese"})
    hall = [d for d in scene["doors"] if d["kind"] == "hall"][0]
    hall["kind"] = way
    return project


def rooms_of(result):
    return {room["name"]: room for s in result["measures"]["scenes"] for room in s["rooms"]}


@unittest.skipIf(runtime() is None, "no runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json)")
class Meter(unittest.TestCase):
    def test_a_hall_counts_both_rooms_objects(self):
        rt = runtime()
        sizes = rt.m["object_sizes"]
        pot, keese = meter.a16(sizes["OBJECT_TSUBO"]), meter.a16(sizes["OBJECT_FIREFLY"])
        hall = makerkit.check(keep("hall"), rt)
        opening = makerkit.check(keep("opening"), rt)
        self.assertTrue(hall["ok"] and opening["ok"], [d["message"] for d in hall["diagnostics"]])
        alone, both = rooms_of(opening), rooms_of(hall)
        # Through an opening each room's objects are its own; through the hall each counts the other's too, and names it
        for name, other, theirs in (("court", "pool", keese), ("pool", "court", pot)):
            self.assertNotIn("hall", alone[name]["objects"])
            self.assertEqual(both[name]["objects"]["used"], alone[name]["objects"]["used"] + theirs, name)
            self.assertEqual(both[name]["objects"]["hall"], other)
            self.assertEqual(both[name]["object_slots"]["used"], alone[name]["object_slots"]["used"] + 1, name)
            self.assertEqual(both[name]["object_slots"]["hall"], other)
        # The rooms a hall doesn't touch are as they were
        for name in ("entry", "gallery", "vault", "lair"):
            self.assertEqual(both[name]["objects"], alone[name]["objects"], name)
        # Their heap through the way is both rooms' actors already, as through any door
        self.assertEqual(both["court"]["heap_door"]["used"], alone["court"]["heap_door"]["used"])
        self.assertGreater(both["court"]["heap_door"]["used"], both["court"]["heap"]["used"])

    def test_a_hall_past_the_object_space_errs_at_its_room(self):
        rt = runtime()
        hall = rooms_of(makerkit.check(keep("hall"), rt))
        # A runtime whose object space holds each room's own objects but not the two together
        small = copy.deepcopy(rt.m)
        small["memory"]["object_space"] = hall["court"]["objects"]["used"] - 16
        alone = rooms_of(makerkit.check(keep("opening"), makerkit.Runtime(small)))
        self.assertLessEqual(alone["court"]["objects"]["used"], small["memory"]["object_space"])
        index = {r["name"]: k for k, r in enumerate(keep()["scenes"][0]["rooms"])}
        hall_rooms = {f"/scenes/0/rooms/{index[n]}": n for n in ("court", "pool")}

        def errors(way):
            result = makerkit.check(keep(way), makerkit.Runtime(small))
            return {d["path"]: d for d in result["diagnostics"] if d["level"] == "error" and d["path"] in hall_rooms}

        # Through the hall both its rooms err, each naming the other; through an opening neither
        got = errors("hall")
        self.assertEqual(set(got), set(hall_rooms))
        for path, d in got.items():
            other = "pool" if hall_rooms[path] == "court" else "court"
            self.assertEqual(d["code"], "meter.objects")
            self.assertIn(f"both rooms of the hall to {other!r}", d["message"])
        self.assertEqual(errors("opening"), {})

    def test_a_room_with_nothing_in_it_reads_its_empty(self):
        rt = runtime()
        project = {"format": makerkit.FORMAT, "name": "bare", "scenes": [{"name": "Bare", "rooms": [
            {"name": "hall", "cell": 100, "cells": ["aaaa"] * 4, "legend": {"a": 0}}]}]}
        what = ("heap", "heap_door", "objects", "object_slots")
        bare = rooms_of(makerkit.check(project, rt))["hall"]
        for w in what:
            self.assertEqual(bare[w]["used"], bare[w]["empty"], w)
            self.assertLess(bare[w]["empty"], bare[w]["limit"], w)
        # With a pot in it, each reads more, over the same start
        project["scenes"][0]["rooms"][0]["put"] = [{"kind": "pot", "cell": [1, 1]}]
        pot = rooms_of(makerkit.check(project, rt))["hall"]
        for w in what:
            self.assertGreater(pot[w]["used"], pot[w]["empty"], w)
            self.assertEqual(pot[w]["empty"], bare[w]["empty"], w)

    def test_a_boss_doors_object_heads_both_its_rooms_lists(self):
        rt = runtime()
        project = json.loads((MAKER / "projects/rooms.json").read_text())
        names = {r["name"]: r for r in project["scenes"][0]["rooms"]}
        # The lair with an object of its own, so the boss door's has one to go before
        names["lair"].setdefault("put", []).append({"kind": "pot", "cell": [1, 1]})
        _, ctx = makerkit.build(project, rt, rt.m["pool_vrom"])
        bdoor = rt.object(scenekit.BOSS_DOOR_OBJECT)
        tr = ctx.scenes["keep"]
        files = {what: data for _, _, data, what in ctx.files.files}
        for room in tr.rooms:
            # The room's file as written: its object list (SCENE_CMD_OBJECT_LIST), the meter's
            data = files[f"{room.where}'s file"]
            written = []
            for _, off in scenekit.headers(data, 3):
                for code, count, addr in scenekit.commands(data, off):
                    if code == scenekit.CMD_OBJECT_LIST:
                        at = scenekit.seg_off(addr, 3)
                        written = [scenekit.s16(data, at + 2 * i) for i in range(count)]
            self.assertEqual(written, room.object_ids, room.name)
            boss = any(w.kind == "boss" and room in (w.a, w.b) for w in tr.ways)
            self.assertEqual(bdoor in written, boss, room.name)
            if boss:
                self.assertEqual(written[0], bdoor, (room.name, written))
                self.assertGreater(len(written), 1, room.name)


if __name__ == "__main__":
    unittest.main()
