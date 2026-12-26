"""
What moves, and what hangs (maker/README.md, "Things that move" and "Creatures"): a thing or a creature's
path, a thing that moves as a flag is set, a guard, a rule that waits for the foes of a part of a room, a thing on a wall,
the game's crystal and eye switches, and a chest's items past its params' seven bits. Each is put in a room and read
back from its record or its entry, and each way to say it wrong is a problem at its own place.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import os
import struct
import sys
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(MAKER), str(MAKER.parent / "tools")]

from makerkit.parts import puzzles, things  # noqa: E402
from makerkit.project import check  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402

MANIFEST = Path(os.environ.get("MAKER_RUNTIME", MAKER / "out" / "runtime.json"))
BARS = "yukimura_obj/@758"


def project(*put):
    """A room of 10 by 10 cells of 60, one cell of it a step up, one a pit"""
    rows = ["a" * 10] * 4 + ["aaaabaaapa"] + ["a" * 10] * 5
    return {"format": "maker-2", "name": "moves", "start": {"scene": "s", "spawn": 0}, "flags": ["open"],
            "scenes": [{"name": "s", "rooms": [
                {"name": "r", "at": [0, 0], "cell": 60, "cells": rows, "height": 400,
                 "legend": {"a": 0, "b": 30, "p": {"pit": True}}, "put": list(put)}],
                "spawns": [{"room": "r", "cell": [5, 9], "yaw": 180}]}]}


@unittest.skipUnless(MANIFEST.exists(), "no runtime (maker/build-runtime.sh)")
class Moves(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rt = Runtime(MANIFEST)
        cls.v = staticmethod(cls.rt.value)

    def made(self, *put):
        """(its context, its one room's entries) of a project with these put in its room"""
        got = check(project(*put), self.rt)
        self.assertTrue(got["ok"], got["diagnostics"][:3])
        return got["context"], got["context"].scenes_seen[0].scene

    def rec(self, ctx, table):
        return ctx.tables[self.v(table)][1][-1]

    def wrong(self, put):
        """{(code, the end of its path)} of the problems a thing put there has"""
        return {(d["code"], d["path"].split("/put/0")[-1]) for d in check(project(put), self.rt)["diagnostics"]
                if d["level"] == "error"}

    # ------------------------------------------------------------------------------------- paths

    def test_a_things_path_is_one_of_its_scenes(self):
        lift = {"kind": "thing", "model": BARS, "motion": "path", "path": [[4, 1], [4, 4]], "cell": [1, 1]}
        ctx, scene = self.made(lift, dict(lift, round=True))
        self.assertEqual([p.points for p in scene.paths], [[(90, 0, 90), (270, 0, 90), (270, 30, 270)]])
        rec = self.rec(ctx, "MOD_MAKER_TABLE_THINGS")
        self.assertEqual(len(rec), self.v("sizeof(ModMakerThingRec)"))
        self.assertEqual((rec[0x2B], struct.unpack_from(">H", rec, 0x32)[0]), (1, 0))

    def test_a_beat_is_walked_by_a_creature(self):
        guard = {"kind": "creature", "creature": "deku_guard", "idle": "patrol", "path": [[4, 1], [400, 0, 90]],
                 "cell": [1, 1]}
        ctx, scene = self.made(guard)
        self.assertEqual(scene.paths[0].points, [(90, 0, 90), (270, 0, 90), (400, 0, 90)])
        rec = self.rec(ctx, "MOD_MAKER_TABLE_CREATURES")
        self.assertEqual(rec[6], self.v("CREATURE_IDLE_PATROL"))
        self.assertEqual(struct.unpack_from(">HB", rec, 0x20), (0, 0))
        self.assertTrue(rec[0x13] & self.v("CREATURE_CATCHES"))  # (a guard's own say)
        ctx, _ = self.made(dict(guard, idle="stand", catches=False))
        rec = self.rec(ctx, "MOD_MAKER_TABLE_CREATURES")
        self.assertEqual(struct.unpack_from(">H", rec, 0x20)[0], self.v("CREATURE_NO_PATH"))
        self.assertFalse(rec[0x13] & self.v("CREATURE_CATCHES"))

    def test_a_path_that_goes_nowhere_is_a_problem_where_it_is(self):
        lift = {"kind": "thing", "model": BARS, "motion": "path", "cell": [1, 1]}
        self.assertEqual(self.wrong(lift), {("path-form", "/path")})
        self.assertEqual(self.wrong(dict(lift, path=[])), {("path-form", "/path")})
        self.assertEqual(self.wrong(dict(lift, path=[[1, 1]])), {("path-form", "/path")})
        self.assertEqual({p for _, p in self.wrong(dict(lift, path=[[2, 1], [8, 4]]))}, {"/path/1"})
        self.assertEqual(self.wrong({"kind": "creature", "creature": "deku_guard", "idle": "patrol", "cell": [1, 1]}),
                         {("path-form", "/path")})

    def test_a_platform_may_start_over_a_pit(self):
        lift = {"kind": "thing", "model": BARS, "solid": "box", "motion": "path", "pos": [510, 0, 270],
                "path": [[330, 0, 270]]}
        _, scene = self.made(lift)
        self.assertEqual(scene.paths[0].points, [(510, 0, 270), (330, 0, 270)])
        self.assertEqual(self.wrong(dict(lift, pos=[700, 0, 270])), {("pos-outside", "/pos")})
        self.assertEqual(self.wrong({"kind": "pot", "pos": [510, 0, 270]}), {("pos-outside", "/pos")})

    # ------------------------------------------------------------------------------------- on a flag

    def test_a_gate_goes_its_own_height_up(self):
        gate = {"kind": "thing", "model": BARS, "cell": [1, 1], "solid": "box", "moves_on": {"switch": 5}}
        box = self.rt.model(BARS)["box"]
        for more, does, far in (({}, "up", box[4] - box[1]), ({"moves": "down", "stretch": [1, 2, 1]}, "down",
                                                             2 * (box[4] - box[1])),
                                ({"moves": "aside", "moves_by": -90}, "aside", -90), ({"moves": "away"}, "away", 0)):
            ctx, _ = self.made(dict(gate, **more))
            rec = self.rec(ctx, "MOD_MAKER_TABLE_THINGS")
            self.assertEqual((rec[0x2A], struct.unpack_from(">h", rec, 0x30)[0]), (things.MOVES[does], round(far)))
            self.assertEqual(rec[0x2C:0x30], ctx.flag_bytes({"switch": 5}, "the test"))

    def test_what_moves_on_a_flag_says_which(self):
        gate = {"kind": "thing", "model": BARS, "cell": [1, 1]}
        self.assertEqual(self.wrong(dict(gate, moves="up")), {("moves-flag", "/moves_on")})
        self.assertEqual(self.wrong(dict(gate, moves="starts", moves_on={"switch": 5})), {("moves-still", "/motion")})
        self.assertEqual(self.wrong(dict(gate, moves="up", moves_on={"switch": 5}, motion="path", path=[[3, 1]])),
                         {("moves-path", "/moves")})

    # ------------------------------------------------------------------------------------- a part of a room's foes

    def test_a_rule_waits_for_the_foes_of_a_part_of_its_room(self):
        ctx, _ = self.made({"kind": "enemy", "enemy": "keese", "cell": [1, 1]},
                           {"kind": "event", "cell": [2, 2], "when": {"beaten": [0, 0, 300, 200]},
                            "then": {"set": {"switch": 9}}})
        rec = self.rec(ctx, "MOD_MAKER_TABLE_EVENTS")
        self.assertEqual(rec[0], self.v("EN_MAKER_EVENT_WHEN_BEATEN"))
        self.assertEqual(struct.unpack_from(">6h", rec, 0x34),
                         (0, -puzzles.INSIDE_BELOW, 0, 300, puzzles.INSIDE_ABOVE, 200))
        self.assertEqual(self.wrong({"kind": "event", "cell": [2, 2], "when": {"beaten": [0, 0, 5]}}),
                         {("event.inside", "/when/beaten")})

    # ------------------------------------------------------------------------------------- on a wall

    def test_what_hangs_has_its_back_to_the_wall(self):
        eye = {"kind": "switch", "type": "eye", "flag": 3, "on": "wall"}
        _, scene = self.made(dict(eye, cell=[4, 0]), dict(eye, cell=[0, 4], yaw=90),
                             dict(eye, cell=[9, 4], yaw=280, **{"raise": 100}))
        self.assertEqual([(p.pos, p.rot[1]) for p in scene.rooms[0].places if p.actor == "ACTOR_OBJ_SWITCH"],
                         [((270, 60, 1), 0), ((1, 60, 270), 90), ((599, 100, 270), 270)])
        self.assertEqual(self.wrong(dict(eye, cell=[4, 0], yaw=180)), {("wall-none", "/yaw")})
        self.assertEqual(self.wrong(dict(eye, cell=[4, 6])), {("wall-none", "/cell")})
        self.assertEqual(self.wrong(dict(eye, pos=[30, 0, 30])), {("wall-cell", "/cell")})

    def test_a_model_on_a_wall_comes_out_of_it_by_its_own_depth(self):
        sign = {"kind": "thing", "model": "kaizoku_obj/gPirateBarredShutterDL", "on": "wall", "cell": [4, 0]}
        _, scene = self.made(sign)
        _, foot, deep, *_ = (-v for v in self.rt.model(sign["model"])["box"])
        self.assertEqual([p.pos for p in scene.rooms[0].places if p.actor == "ACTOR_EN_MAKER_THING"],
                         [(270, 60 + round(foot), 1 + round(deep))])

    # ------------------------------------------------------------------------------------- switches and chests

    def test_each_switch_is_the_games_own_type(self):
        for more, kind in (({}, "OBJSWITCH_TYPE_FLOOR"), ({"big": True}, "OBJSWITCH_TYPE_FLOOR_LARGE"),
                           ({"type": "crystal"}, "OBJSWITCH_TYPE_CRYSTAL"), ({"type": "eye"}, "OBJSWITCH_TYPE_EYE")):
            _, scene = self.made(dict({"kind": "switch", "flag": 3, "cell": [4, 0]}, **more))
            self.assertEqual([p.params & 7 for p in scene.rooms[0].places if p.actor == "ACTOR_OBJ_SWITCH"],
                             [self.v(kind)])
        crystal = {"kind": "switch", "type": "crystal", "flag": 3, "cell": [4, 0]}
        self.assertEqual(self.wrong(dict(crystal, mode="hold")), {("switch-hold", "/mode")})
        self.assertEqual(self.wrong(dict(crystal, big=True)), {("switch-big", "/big")})

    def test_a_chest_holds_what_is_past_its_seven_bits(self):
        gi = self.v("GI_MASK_COUPLE")
        self.assertGreater(gi, 0x7F)
        _, scene = self.made({"kind": "chest", "item": "GI_MASK_COUPLE", "flag": 2, "cell": [4, 0], "yaw": 90,
                              "appear": {"switch": 7}})
        box = next(p for p in scene.rooms[0].places if p.actor == "ACTOR_EN_BOX")
        self.assertEqual((box.params >> 5 & 0x7F | box.rot[0], box.rot, "".join(sorted(box.raw))),
                         (gi, (self.v("ENBOX_ITEM_HIGH"), 90, 7), "xz"))


if __name__ == "__main__":
    unittest.main()
