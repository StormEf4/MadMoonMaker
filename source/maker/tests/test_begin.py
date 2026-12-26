"""
How a project's game begins, and its clock (maker/README.md, "How its game begins"; makerkit/project.py's BEGINS and
CLOCKS): the pool's header names how a new file begins and, for one that begins in the project, where; one that says
neither is as it was; a word that's neither is an error where it is; and with its clock still, time stands in every room
of the project. With a runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json). What the game does with them is
played: maker/test.sh's core-begin and core-town.

    python3 -m unittest maker.tests.test_begin      (from the kit's root; standard library only)
"""

import json
import os
import struct
import sys
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

import makerkit  # noqa: E402
from makerkit import MakerError, schema  # noqa: E402
from makerkit.project import BEGINS  # noqa: E402


def runtime():
    path = os.environ.get("MAKER_RUNTIME") or str(MAKER / "out/runtime.json")
    return makerkit.Runtime(json.loads(Path(path).read_text())) if Path(path).exists() else None


def core(**changes):
    project = json.loads((MAKER / "projects/core.json").read_text())
    project.update(changes)
    return {k: v for k, v in project.items() if v is not None}


@unittest.skipIf(runtime() is None, "no runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json)")
class Begins(unittest.TestCase):
    def setUp(self):
        self.rt = runtime()

    def build(self, project):
        return makerkit.build(project, self.rt, self.rt.m["pool_vrom"])

    def head(self, project):
        """(the header's start, its begin)"""
        pool, _ = self.build(project)
        at = self.rt.value("offsetof(ModMakerHeader, testStart)")
        return struct.unpack_from(">H", pool, at - 2)[0], pool[at + 3]

    def test_each_way_is_the_runtimes(self):
        start, begin = self.head(core())
        self.assertEqual(begin, self.rt.value("MOD_MAKER_BEGIN_GAME"))
        for word, name in BEGINS.items():
            self.assertEqual(self.head(core(begin=word)), (start, self.rt.value(name)), word)

    def test_a_game_that_begins_in_a_project_has_a_start(self):
        _, ctx = self.build(core())
        first = ctx.entrance({"scene": "hall", "spawn": 0}, "the test")
        self.assertEqual(self.head(core(begin="dungeon", start=None))[0], first)
        self.assertEqual(self.head(core(begin="dungeon", start="back"))[0], first)
        self.assertEqual(self.head(core(begin="dungeon", start={"scene": "annex", "spawn": 16}))[0],
                         ctx.entrance({"scene": "annex", "spawn": 16}, "the test"))
        # (one that doesn't says none, as before)
        self.assertEqual(self.head(core(start=None))[0], 0)

    def test_a_word_that_is_none_of_them(self):
        for key in ("begin", "clock"):
            got = makerkit.check(core(**{key: "sideways"}), self.rt)
            self.assertEqual([d["path"] for d in got["diagnostics"] if d["level"] == "error"], [f"/{key}"], key)
        with self.assertRaises(MakerError):
            self.build({"format": "maker-2", "begin": "dungeon", "scenes": []})

    def test_the_schema_has_them(self):
        for project in (core(begin="town", clock="still"), core(begin="dungeon")):
            self.assertEqual(schema.validate(project), [])
        self.assertTrue(schema.validate(core(begin="sideways")))

    def test_a_still_clock_stops_every_room(self):
        # (a room's file: its time settings, SCENE_CMD_TIME_SETTINGS(0xFF, 0xFF, its speed))
        def speeds(project):
            _, ctx = self.build(project)
            rooms = [data for _, _, data, what in ctx.files.files if "room" in what]
            self.assertEqual(len(rooms), sum(len(s["rooms"]) for s in project["scenes"]))
            return {n for data in rooms for n in range(256)
                    if bytes([0x10, 0, 0, 0, 0xFF, 0xFF, n, 0]) in data[:0x80]}
        self.assertEqual(speeds(core()), {3})
        self.assertEqual(speeds(core(clock="runs")), {3})
        self.assertEqual(speeds(core(clock="still")), {0})


if __name__ == "__main__":
    unittest.main()
