"""
The bosses' own rooms of the game's, built again as rooms of the maker's (maker/README.md, "The game's temples";
makerkit/lairs.py): made-up floors put on cells, with their slopes, dunes, pools and walls' feet, what they're papered
with (skins.py), and where Link comes in. No ROM is needed; the game's own rooms are test_temples.py's, with yours.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import struct
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

from makerkit import fights, lairs, skins  # noqa: E402

BOSS = {"name": "The Beast", "actor": "ACTOR_BEAST", "tall": 500, "at": (0, 0, 0, 0, 0)}
FLOOR, WALL, CEILING = 0, 1, 2


def slab(x0, z0, x1, z1, *ys, kind=FLOOR):
    """Two triangles over a square, as high at its north-west, north-east, south-west and south-east corner"""
    nw, ne, sw, se = ys if len(ys) == 4 else ys * 4
    a, b, c, d = (x0, nw, z0), (x1, ne, z0), (x0, sw, z1), (x1, se, z1)
    return [(kind, (a, c, b)), (kind, (b, c, d))]


def room_of(*slabs, water=(), actors=(), spawns=()):
    """What gameroom.room says of a room"""
    faces = [f for s in slabs for f in s]
    return {"vertices": [v for _, corners in faces for p in corners for v in p], "kinds": [kind for kind, _ in faces],
            "triangles": list(range(3 * len(faces))), "files": None, "water": list(water), "spawns": list(spawns),
            "actors": [{"actor": "ACTOR_BEAST", "params": 0, "pos": [0, 0, 0], "yaw": 0}, *actors]}


def papers(*uses):
    return SimpleNamespace(of=lambda files: list(uses), drawn=lambda *_: [])


class Lairs(unittest.TestCase):
    def setUp(self):
        fights.FIGHTS["beast"] = BOSS

    def tearDown(self):
        del fights.FIGHTS["beast"]

    def ground(self, *slabs, water=(), **row):
        return lairs.Ground(room_of(*slabs, water=water), dict(BOSS, **row))

    def test_its_cells_are_as_small_as_go_into_it(self):
        g = self.ground(slab(-600, -600, 600, 600, 0))
        self.assertEqual((g.cell, g.at, g.size), (60, (-600, -600), (20, 20)))
        self.assertEqual(set(g.cells.values()), {0})
        g = self.ground(slab(-3000, -2000, 3000, 2000, 0))
        self.assertEqual((g.cell, g.size), (100, (60, 40)))
        # One wider than any room: its middle
        g = self.ground(slab(-20000, -20000, 20000, 20000, 0))
        self.assertEqual((g.cell, g.size), (400, (64, 64)))
        self.assertEqual(g.at, (-12800, -12800))

    def test_a_doorways_floor_is_no_end_of_it(self):
        g = self.ground(slab(-600, -600, 600, 600, 0), slab(-60, 600, 60, 900, 0))
        self.assertEqual((g.at, g.size), ((-600, -600), (20, 20)))

    def test_how_high_it_is(self):
        self.assertEqual(self.ground(slab(-600, -600, 600, 600, 0)).top, lairs.OPEN)
        low = slab(-600, -600, 0, 600, 700, kind=CEILING), slab(0, -600, 600, 600, 900, kind=CEILING)
        beam = slab(-600, -600, 600, 600, 100, kind=CEILING)  # (what's lower than he'd fit under is no ceiling)
        self.assertEqual(self.ground(slab(-600, -600, 600, 600, 0), low[0], beam).top, 700)
        self.assertEqual(self.ground(slab(-600, -600, 600, 600, 0), *low, slab(0, 0, 600, 600, 900, kind=CEILING)).top, 900)
        self.assertEqual(self.ground(slab(-600, -600, 600, 600, 0), slab(-600, -600, 600, 600, 5000, kind=CEILING)).top,
                         lairs.HEIGHT_MAX)

    def test_a_ramp_is_a_slope_from_its_foot_to_its_top(self):
        for way, corners in (("e", (0, 120, 0, 120)), ("w", (120, 0, 120, 0)), ("s", (0, 0, 120, 120)),
                             ("n", (120, 120, 0, 0))):
            with self.subTest(way=way):
                g = self.ground(slab(-600, -600, 600, 600, 0), slab(120, 120, 360, 360, *corners))
                ramp = {c for c, y in g.cells.items() if isinstance(y, tuple)}
                self.assertEqual(ramp, {(i, j) for i in range(12, 16) for j in range(12, 16)})
                self.assertEqual({g.cells[c] for c in ramp}, {(way, 0, 120)})
                for x, z in ((130, 240), (240, 130), (240, 240), (350, 350)):
                    along = {"e": x - 120, "w": 360 - x, "s": z - 120, "n": 360 - z}[way]
                    self.assertAlmostEqual(g.height(x, z), along / 2, delta=1)

    def test_a_walls_foot_is_as_low_as_the_floor_beside_it(self):
        g = self.ground(slab(-600, -600, 600, 600, 0), slab(600, -600, 720, 600, 0, 900, 0, 900))
        self.assertEqual(g.size, (22, 20))
        self.assertEqual({y for (i, _), y in g.cells.items() if i >= 20}, {0})

    def test_its_heights_are_few(self):
        steps = [slab(-600 + 60 * i, -600, -540 + 60 * i, 600, 3 * (i - 10)) for i in range(20)]
        many = [slab(-600 + 60 * i, 600 + 60 * j, -540 + 60 * i, 660 + 60 * j, 3 * (20 * j + i)) for i in range(20)
                for j in range(10)]
        g = self.ground(*steps, *many)
        self.assertLessEqual(len(set(g.cells.values())), lairs.BRUSHES)
        self.assertEqual(g.height(1, 1), 0)  # (its boss's place is as it was)

    def test_dunes(self):
        bowl = slab(-3800, -3800, 3800, 3800, 0)
        rise = slab(1800, -3800, 3800, 3800, 0, 1500, 0, 1500)
        g = self.ground(bowl, rise, desert=(150, 800, 20))
        self.assertEqual(g.cell, 400)
        i, j = g.cell_at(0, 0)
        self.assertEqual(g.middle((i, j)), (0, 0))
        self.assertEqual(g.cells[(i, j)], 20)
        slopes = {y for y in g.cells.values() if isinstance(y, tuple)}
        # Each starts where the one before it ends, and the room ends where it's too high
        self.assertEqual(slopes, {("e", 0, 300), ("e", 300, 600), ("e", 600, 900)})
        self.assertEqual(g.middle((max(i for i, _ in g.cells), 0))[0], 2800)

    def test_water_over_it(self):
        pool = {"x": -600, "z": -600, "xlen": 600, "zlen": 1200, "y": 80}
        g = self.ground(slab(-600, -600, 600, 600, 0), water=[pool])
        self.assertEqual({(i < 10, g.water((i, j))) for i, j in g.cells}, {(True, 80), (False, None)})
        self.assertIsNone(self.ground(slab(-600, -600, 600, 600, 100), at=(0, 0, 0, 100, 0), water=[pool]).water((0, 0)))

    def test_link_comes_in_off_the_walls(self):
        g = self.ground(slab(-600, -600, 600, 600, 0))
        spawn = {"pos": [0, 0, 560], "yaw": 180}
        self.assertEqual(lairs.arrives(g, [spawn]), (0, 560, 180))
        x, z, yaw = lairs.arrives(g, [{"pos": [0, 0, 598], "yaw": None}])
        self.assertEqual((x, yaw), (0, 0))
        self.assertLessEqual(z, 600 - lairs.OFF_WALLS)
        # From another room: the side nearest it, and he looks at the boss
        x, z, yaw = lairs.arrives(g, [{"pos": [2000, 0, 0], "yaw": 0}])
        self.assertGreater(x, 500)
        self.assertEqual(yaw, 270)

    def test_a_floor_is_papered_with_what_lies_on_it(self):
        def use(up, *corners):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = corners
            area = abs((bx - ax) * (cz - az) - (cx - ax) * (bz - az)) / 2 or 1000
            return skins.Use(None, 0, "ci4", 32, 32, None, None, up, area, None, corners, None, False, False)
        ground = room_of(slab(-600, -600, 600, 600, 0), spawns=[{"pos": [0, 0, 500], "yaw": 180}])
        lies = [("stone", use(1, *f)) for _, f in slab(-600, -600, 600, 600, 0)]
        rug = [("rug", use(1, *f)) for _, f in slab(-240, -240, 240, 240, 0)]  # (what's laid on another comes first)
        wall = [("brick", use(0, (-600, 0, -600), (600, 0, -600), (600, 500, -600)))]
        room, spawn = lairs.lair([ground], "beast", papers(*rug, *lies, *wall), ("a", "b", "c"), {})
        self.assertEqual(room["look"], {"floor": {"texture": "stone"}, "wall": {"texture": "brick"}, "ceiling": "c"})
        at = [(i, j) for j, row in enumerate(room["cells"]) for i, ch in enumerate(row)
              if isinstance(room["legend"][ch], dict) and room["legend"][ch].get("look") == "rug"]
        self.assertEqual(at, [(i, j) for j in range(6, 14) for i in range(6, 14)])
        self.assertEqual(spawn, {"room": "lair", "pos": [0, 0, 500], "yaw": 180, "mode": "stand"})


class Skins(unittest.TestCase):
    def drawn(self, mode):
        """The one face of a made-up room's display list, drawn in a render mode of the game's"""
        image, corners = 0x100, 0x200
        list_ = [(0xD7000002, 0xFFFFFFFF), (0xFD100000, 0x03000000 | image), (0xF5100000, 0x07000000), (0xF3000000, 0x07000000),
                 (0xF5101000, 0x00014050), (0xF2000000, 31 << 14 | 31 << 2), (0xE200001C, mode),
                 (0x01000000 | 3 << 12 | 3 << 1, 0x03000000 | corners), (0x05000204, 0), (0xDF000000, 0)]
        data = bytearray(b"".join(struct.pack(">II", *w) for w in list_).ljust(corners, b"\0"))
        for x, z in ((0, 0), (0, 640), (640, 0)):
            data += struct.pack(">3h2x2h4B", x, 0, z, x * 32, z * 32, 200, 200, 200, 255)
        reader = skins.Reader({skins.ROOM: ("room", bytes(data))})
        reader.run(0x03000000)
        use, = reader.uses
        return use

    def test_what_a_face_is_drawn_as(self):
        use = self.drawn(0xC8112078)
        self.assertEqual((use.row, use.at, use.format, use.width, use.height, use.corners), (
            "room", 0x100, "rgba16", 32, 32, ((0, 0, 0), (0, 0, 640), (640, 0, 0))))
        self.assertEqual((skins.facing(use), use.area, round(use.units, 3)), ("floor", 640 * 640 / 2, 1))
        # The floor itself; a slab laid on it, which hides it; the light under water on it, and the water over it
        for mode, over, laid in ((0xC8112078, False, False), (0xC8112D58, False, True), (0xC8104DD8, True, False),
                                 (0xC81049D8, True, False)):
            with self.subTest(mode=hex(mode)):
                use = self.drawn(mode)
                self.assertEqual((use.over, use.laid), (over, laid))


if __name__ == "__main__":
    unittest.main()
