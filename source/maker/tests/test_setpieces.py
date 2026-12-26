"""
The maker's own set pieces and a person's moves (maker/README.md, "Rooms on a grid", "People"; makerkit/setpieces.py,
acts.py): every kind at its smallest, its usual and its largest is whole (no face without an area, none far under the
ground, its collision about its size and never narrower than Link's push, few enough faces), its looks read, and a room
of all of them translates with its second looks in its model; and a move laid over an animation leaves it as it was
where the move says nothing, brings an arm down and turns it as its bends say, and goes round whole.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import array
import math
import sys
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

from makerkit import acts, preview, rooms, setpieces  # noqa: E402
from makerkit.base import MakerError  # noqa: E402

FACES_MAX = 700  # A piece's triangles at its usual size (a room's budget is a few thousand)
JOINTS = len(acts.PARENTS)


def triangles(faces):
    return sum(len(f) - 2 for f in faces)


def bounds(faces):
    pts = [p for f in faces for p in f]
    return [(min(p[k] for p in pts), max(p[k] for p in pts)) for k in range(3)]


class Pieces(unittest.TestCase):
    def test_every_kind_at_every_size(self):
        for kind, sizes in setpieces.SIZES.items():
            for which in range(3):
                for seed in (0, 1, 7):
                    with self.subTest(kind=kind, which=which, seed=seed):
                        s = {k: v[which] for k, v in sizes.items()}
                        body, second, hull = rooms.piece_faces(kind, s, seed)
                        self.assertTrue(body and hull)
                        if kind in setpieces.SECOND and s.get("roof", 1) and s.get("leaves", 1):
                            self.assertTrue(second)
                        for face in body + second + hull:
                            self.assertGreaterEqual(len(face), 3)
                            for p in face:
                                self.assertTrue(all(math.isfinite(v) for v in p))
                        (x0, x1), (y0, y1), (z0, z1) = bounds(body + second)
                        self.assertGreater(y0, -max(40, (y1 - y0) * 0.2))
                        (hx0, hx1), (hy0, hy1), (hz0, hz1) = bounds(hull)
                        self.assertGreaterEqual(min(hx1 - hx0, hz1 - hz0), 39.9)
                        self.assertAlmostEqual(hy0, 0)
                        self.assertLessEqual(hy1, y1 + 1)
                        if which == 0:
                            self.assertLess(triangles(body + second), FACES_MAX)

    def test_a_room_of_them(self):
        kinds = list(setpieces.SIZES)
        room = {"name": "r", "at": [0, 0], "cell": 100, "height": 600, "cells": ["a" * 40] * 12, "legend": {"a": 0},
                "pieces": [dict({"piece": k, "cell": [3 + 5 * (i % 7), 3 + 6 * (i // 7)], "yaw": 25 * i},
                                **({"second": [10, 20, 30 + i]} if k in setpieces.SECOND else {}))
                           for i, k in enumerate(kinds)]}
        project = {"scenes": [{"name": "s", "rooms": [room], "spawns": [{"room": "r", "cell": [1, 1]}]}]}
        out = preview.scene(None, project, 0)
        self.assertEqual(out["diagnostics"], [])
        self.assertEqual(len([m for m in out["markers"] if m["type"] == "piece"]), len(kinds))
        room["pieces"] = [{"piece": "table", "cell": [3, 3], "second": [1, 2, 3]}]
        self.assertTrue(preview.scene(None, project, 0)["diagnostics"])  # (a table has no second part)

    def test_each_alone(self):
        for kind in rooms.PIECE_SIZES:
            answer = preview.piece(None, kind)
            self.assertTrue(answer["groups"])
        with self.assertRaises(MakerError):
            preview.piece(None, "sofa")


# A body of a root, a chest, a head, and an arm of three, each limb's bone along its x: (place, child, sibling)
LIMBS = [(0, 0, 0, 1, 0xFF), (500, 0, 0, 2, 0xFF), (500, 0, 0, 0xFF, 3), (300, 200, 0, 4, 0xFF), (400, 0, 0, 5, 0xFF),
         (300, 0, 0, 0xFF, 0xFF)]
RIG = [1, 2, 3, 4, 5, 6] + [0] * (JOINTS - 6)


def idle(frames=4):
    """The root standing up (its x axis up), the arm held out to its left, moving a little"""
    row = lambda f: [0, 3000, 0, 0, 0, 0x4000, 0, 0, 0, 0, 0, 0, 0, 0x4000 + 100 * f, 0, 0, 0, 0, 0, 0, 0]  # noqa: E731
    return frames, array.array("h", [v - 0x10000 if v >= 0x8000 else v for f in range(frames) for v in row(f)])


def world(row):
    out = {}

    def go(i, parent):
        while i != 0xFF and i < len(LIMBS):
            m = acts._mul(parent, acts._turn(row[3 * i + 3:3 * i + 6]))
            out[i] = m
            if LIMBS[i][3] != 0xFF:
                go(LIMBS[i][3], m)
            i = LIMBS[i][4]
    go(0, acts.ONE)
    return out


class Moves(unittest.TestCase):
    def laid(self, act, scale=0.01):
        n, joints = idle()
        count, table = acts.table(n, joints, LIMBS, RIG, act, scale)
        wide = 3 * (len(LIMBS) + 1)
        self.assertEqual(len(table), count * wide)
        return count, [list(table[k * wide:(k + 1) * wide]) for k in range(count)]

    def near(self, a, b, places=2):
        for r, q in zip(a, b):
            for v, w in zip(r, q):
                self.assertAlmostEqual(v, w, places)

    def test_nothing_said_is_as_it_stands(self):
        count, rows = self.laid({"seconds": 0.2, "keys": [{"at": 0, "bends": {}}]})
        self.assertEqual(count, 4)
        n, joints = idle()
        for f, row in enumerate(rows):
            was = world(list(joints[f * len(row):(f + 1) * len(row)]))
            for i, m in world(row).items():
                self.near(m, was[i], 3)

    def test_an_exact_arm_hangs_then_bends(self):
        _, rows = self.laid({"seconds": 1, "exact": True, "keys": [{"at": 0, "bends": {"head": [0, 0, 1]}}]})
        arm = world(rows[0])[3]
        self.near([[arm[k][0] for k in range(3)]], [[0, -1, 0]])
        _, rows = self.laid({"seconds": 1, "exact": True, "keys": [{"at": 0, "bends": {"left_shoulder": [90, 0, 0]}}]})
        arm = world(rows[0])[3]
        self.near([[arm[k][0] for k in range(3)]], [[0, 0, 1]])  # (raised forward: the way it faces)

    def test_it_lifts_and_spins(self):
        keys = [{"at": 0, "bends": {}}, {"at": 1, "bends": {}, "ease": "linear", "move": [0, 10, 0], "spin": 90}]
        _, rows = self.laid({"seconds": 2, "keys": keys}, 0.01)
        self.assertEqual(rows[10][1], 3000 + 500)  # (half way: 5 units, at a hundredth of its size)
        self.assertEqual(rows[25][1], 3000 + 1000)
        arm = world(rows[30])[3]
        n, joints = idle()
        was = world(list(joints[:len(rows[0])]))[3]
        self.near([[arm[0][0], arm[2][0]]], [[was[2][0], -was[0][0]]], 1)  # (a quarter round to its left)


if __name__ == "__main__":
    unittest.main()
