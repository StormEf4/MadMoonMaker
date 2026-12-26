"""
Test builds (maker/README.md, "Test-play: start here"; makerkit/testplay.py): a test build's pool names its start in
its header (testStart) and a shared build's keeps 0 there, its bytes as before; a room without a spawn gets one on its
free floor nearest its middle, facing its first door; the project's start; a test that can't be is an error where it
is ("test"); the smoke test's plan has every room of every scene, in as few builds as the scenes' spawns allow; and the
command line's --test. With a runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json); a test build's ROM too
with the runtime's ROM beside it.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import argparse
import copy
import json
import math
import os
import struct
import sys
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

import makerkit  # noqa: E402
from makerkit import MakerError, testplay  # noqa: E402
from makerkit import __main__ as cli  # noqa: E402
from makerkit import rom as romkit  # noqa: E402
from makerkit.project import BEGINS  # noqa: E402

PROJECTS = sorted((MAKER / "projects").glob("*.json"))


def manifest_path():
    return os.environ.get("MAKER_RUNTIME") or str(MAKER / "out/runtime.json")


def runtime():
    path = manifest_path()
    return makerkit.Runtime(json.loads(Path(path).read_text())) if Path(path).exists() else None


def sample(name):
    return json.loads((MAKER / "projects" / f"{name}.json").read_text())


def build(project, rt, test=None):
    return makerkit.build(project, rt, rt.m["pool_vrom"], test)


def test_start(rt, pool):
    """The header's testStart, where the manifest says it is"""
    return struct.unpack_from(">H", pool, rt.value("offsetof(ModMakerHeader, testStart)"))[0]


class Arguments(unittest.TestCase):
    def test_the_command_lines_test(self):
        self.assertEqual(cli.test_arg("start"), {"start": True})
        self.assertEqual(cli.test_arg("hall"), {"scene": "hall"})
        self.assertEqual(cli.test_arg("hall/inner"), {"scene": "hall", "room": "inner"})
        self.assertEqual(cli.test_arg("0/1"), {"scene": 0, "room": 1})
        with self.assertRaises(argparse.ArgumentTypeError):
            cli.test_arg("/inner")


@unittest.skipIf(runtime() is None, "no runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json)")
class TestBuilds(unittest.TestCase):
    def setUp(self):
        self.rt = runtime()

    def test_a_shared_build_keeps_no_start_and_its_bytes(self):
        for path in PROJECTS:
            project = json.loads(path.read_text())
            pool, ctx = build(project, self.rt)
            self.assertIsNone(ctx.test, path.name)
            self.assertEqual(test_start(self.rt, pool), 0, path.name)
            # (its testFlags too; how the game begins, after them, is the project's own)
            at = self.rt.value("offsetof(ModMakerHeader, testStart)")
            begin = self.rt.value(BEGINS[project.get("begin", "game")])
            self.assertEqual(pool[at:at + 4], bytes([0, 0, 0, begin]), path.name)

    def test_a_room_with_a_spawn_starts_at_it(self):
        project = sample("core")
        before = copy.deepcopy(project)
        shared, _ = build(project, self.rt)
        pool, ctx = build(project, self.rt, {"scene": "hall", "room": "entry"})
        self.assertEqual(project, before, "the project given is never changed")
        self.assertEqual((ctx.test["scene"], ctx.test["room"], ctx.test["spawn"], ctx.test["added"]),
                         ("hall", "entry", 0, None))
        self.assertEqual(ctx.test["entrance"], ctx.entrance({"scene": "hall", "spawn": 0}, "the test"))
        self.assertEqual(test_start(self.rt, pool), ctx.test["entrance"])
        # Nothing else differs from the shared build
        at = self.rt.value("offsetof(ModMakerHeader, testStart)")
        self.assertEqual(len(pool), len(shared))
        self.assertEqual([i for i in range(len(pool)) if pool[i] != shared[i]], [i for i in (at, at + 1)
                                                                                  if pool[i] != shared[i]])

    def test_a_room_without_one_gets_one_on_its_free_floor(self):
        project = sample("core")
        pool, ctx = build(project, self.rt, {"scene": "hall", "room": "inner"})
        test = ctx.test
        self.assertEqual((test["scene"], test["room"]), ("hall", "inner"))
        self.assertEqual(test["spawn"], len(project["scenes"][0]["spawns"]), "added after the scene's own")
        self.assertIsNotNone(test["added"])
        self.assertEqual(test_start(self.rt, pool), test["entrance"])
        # By index too, the same
        _, again = build(project, self.rt, {"scene": 0, "room": 1})
        self.assertEqual(again.test, test)
        # Where it stands: in the room, on floor, clear of its things and its door, facing that door
        scene = ctx.scenes["hall"]
        room, (x, y, z), yaw = scene.spawns[test["spawn"]].room, scene.spawns[test["spawn"]].pos, \
            scene.spawns[test["spawn"]].yaw
        inner = scene.room("inner", "the test")
        self.assertEqual(room, inner.index)
        self.assertTrue(inner.inside(x, z, 0))
        for item in inner.desc.get("put") or []:
            if "pos" in item:
                self.assertGreaterEqual(math.hypot(x - item["pos"][0], z - item["pos"][2]), testplay.CLEAR_THING,
                                        item)
        ways = [w for w in scene.ways if inner in (w.a, w.b)]
        self.assertTrue(ways)
        wx, _, wz = ways[0].pos()
        self.assertGreaterEqual(math.hypot(x - wx, z - wz), testplay.CLEAR_WAY)
        added = test["added"]
        want = math.degrees(math.atan2(wx - x, wz - z))
        self.assertLess(abs((added["yaw"] - want + 180) % 360 - 180), 1.0, (added, want))
        self.assertEqual(added["mode"], "stand")

    def test_link_starts_well_off_a_boss(self):
        def off(size):
            boss = [size // 2, size // 2]
            scene = {"name": "s", "kind": "dungeon", "spawns": [{"room": "r", "cell": [1, 1], "yaw": 0}],
                     "rooms": [{"name": "r", "at": [0, 0], "cell": 60, "cells": ["a" * size] * size, "legend": {"a": 0},
                                "height": 300, "put": [{"kind": "boss", "cell": boss}]}]}
            return 60 * math.dist(testplay.room_spawn(scene, 0)["cell"], boss)
        self.assertGreaterEqual(off(16), testplay.BOSS_OFF)
        self.assertLess(off(16), testplay.BOSS_OFF + 60, "no farther than it need be")
        self.assertGreater(off(5), 100, "in a small room, as far as it goes")

    def test_every_room_of_the_samples_has_a_spot(self):
        for path in PROJECTS:
            project = json.loads(path.read_text())
            for s, scene in enumerate(project["scenes"]):
                for r, _ in enumerate(scene["rooms"]):
                    spot = testplay.room_spawn(scene, r)
                    self.assertIsNotNone(spot, f"{path.name}: scene {s} room {r}")

    def test_the_projects_start(self):
        for path in PROJECTS:
            project = json.loads(path.read_text())
            pool, ctx = build(project, self.rt, {"start": True})
            start = project.get("start")
            if isinstance(start, dict) and "scene" in start:
                want = ctx.entrance(start, "the start")
            elif isinstance(start, dict) and "game" in start:
                want = ctx.entrance(start, "the start")
            else:
                want = ctx.entrance({"scene": project["scenes"][0]["name"], "spawn": 0}, "the start")
            self.assertEqual(ctx.test["entrance"], want, path.name)
            self.assertEqual(test_start(self.rt, pool), want, path.name)
            self.assertIsNone(ctx.test["added"], path.name)

    def test_a_test_that_cant_be_is_an_error_where_it_is(self):
        project = sample("core")
        cases = [({"scene": "nope"}, "test-scene"), ({"scene": "hall", "room": 7}, "test-room"),
                 ({"scene": "hall", "room": "nope"}, "test-room"), ({"room": "inner"}, "test-form"),
                 ({"start": True, "scene": "hall"}, "test-form"), ("hall", "test-form")]
        for test, code in cases:
            with self.assertRaises(MakerError, msg=test) as e:
                build(project, self.rt, test)
            self.assertEqual(e.exception.code, code, test)
            self.assertEqual(e.exception.path, "/test", test)
        # A scene whose spawns are all taken, none in the room
        full = sample("core")
        spawns = full["scenes"][0]["spawns"]
        while len(spawns) < self.rt.value("MOD_MAKER_SPAWNS"):
            spawns.append(copy.deepcopy(spawns[0]))
        with self.assertRaises(MakerError) as e:
            build(full, self.rt, {"scene": "hall", "room": "inner"})
        self.assertEqual(e.exception.code, "test-spawn")
        # A check says it too, with the project's other problems
        res = makerkit.check(project, self.rt, test={"scene": "nope"})
        self.assertFalse(res["ok"])
        self.assertIn("test-scene", [d["code"] for d in res["diagnostics"]])

    def test_the_smoke_plan_has_every_room(self):
        for path in PROJECTS:
            project = json.loads(path.read_text())
            plan = testplay.smoke_plan(project, self.rt)
            self.assertEqual(plan["unchecked"], [], path.name)
            self.assertEqual(len(plan["builds"]), 1, f"{path.name}: one build is enough for the samples")
            rooms = [(e["scene"], e["room"]) for b in plan["builds"] for e in b["rooms"]]
            want = [(s["name"], r["name"]) for s in project["scenes"] for r in s["rooms"]]
            self.assertEqual(sorted(rooms), sorted(want), path.name)
            for b in plan["builds"]:
                pool, ctx = build(b["project"], self.rt, b["test"])
                self.assertEqual((ctx.test["scene"], ctx.test["room"]), (b["rooms"][0]["scene"], b["rooms"][0]["room"]))
                self.assertIsNone(ctx.test["added"], "the plan's project has the spawns already")
                for e in b["rooms"]:
                    sc = ctx.scenes[e["scene"]]
                    self.assertEqual(sc.spawns[e["spawn"]].room, sc.room(e["room"], "the plan").index, (path.name, e))

    def test_the_smoke_plan_spreads_rooms_over_builds(self):
        project = sample("rooms")
        spawns = project["scenes"][0]["spawns"]
        lacking = len(project["scenes"][0]["rooms"]) - len({s.get("room") for s in spawns})
        most = self.rt.value("MOD_MAKER_SPAWNS")
        while len(spawns) < most - 2:
            spawns.append(copy.deepcopy(spawns[0]))
        plan = testplay.smoke_plan(project, self.rt)
        self.assertEqual(len(plan["builds"]), math.ceil(lacking / 2))
        self.assertEqual(sum(len(b["rooms"]) for b in plan["builds"]), len(project["scenes"][0]["rooms"]))
        for b in plan["builds"]:
            self.assertLessEqual(len(b["project"]["scenes"][0]["spawns"]), most)
            build(b["project"], self.rt, b["test"])
        while len(spawns) < most:
            spawns.append(copy.deepcopy(spawns[0]))
        plan = testplay.smoke_plan(project, self.rt)
        self.assertEqual(len(plan["unchecked"]), lacking)


@unittest.skipIf(runtime() is None or not (Path(manifest_path()).with_name("runtime.z64")).exists(),
                 "no runtime's ROM beside its manifest")
class TestRom(unittest.TestCase):
    def test_a_test_builds_rom_holds_its_start(self):
        rt = runtime()
        rom = (Path(manifest_path()).with_name("runtime.z64")).read_bytes()
        project = sample("core")
        out, info = makerkit.fill(rom, project, rt, test={"scene": "hall", "room": "inner"})
        shared, sinfo = makerkit.fill(rom, project, rt)
        self.assertIsNone(sinfo["test"])
        self.assertEqual(info["test"]["room"], "inner")
        at = romkit.find_table(out)["pool_vrom"]
        rows = [row for row in romkit.dma_rows(out) if row[1] == at]
        self.assertEqual(len(rows), 1)
        pool = out[rows[0][3]:rows[0][3] + rows[0][2] - rows[0][1]]
        self.assertEqual(test_start(rt, pool), info["test"]["entrance"])
        rows = [row for row in romkit.dma_rows(shared) if row[1] == at]
        self.assertEqual(test_start(rt, shared[rows[0][3]:rows[0][3] + rows[0][2] - rows[0][1]]), 0)


if __name__ == "__main__":
    unittest.main()
