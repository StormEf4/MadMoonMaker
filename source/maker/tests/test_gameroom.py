"""
The game's rooms read from the maker's own ROM (maker/README.md, "The game's rooms"; makerkit/gameroom.py). Without a
ROM: a made-up ROM (a file table, a scene file and two room files, one of them Yaz0) read as the game reads it, every
answer checked (each triangle's kind by its normal, a room's own triangles in a scene of two, spawns by the entrance
list, actors and doors by name, water boxes by room, the bounds, a floor's height, the errors). With your ROM
(MAKER_ROM: Majora's Mask US 1.0) and a runtime's manifest with the game's scenes (MAKER_RUNTIME, or
maker/out/runtime.json): the manifest's rows against it, every room of every scene read, South Clock Town's within
its time, and each sample's door in it on a floor.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import json
import os
import struct
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

from makerkit import gameroom, yaz0  # noqa: E402
from makerkit.base import MakerError  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402

ROOM_MS = 1000  # South Clock Town's room, read from the ROM the first time (well under: about 10 ms in CPython)


def cmd(code, data1, word):
    return struct.pack(">BBxxI", code, data1, word)


def s16(v):
    return v - 0x10000 if v > 0x7FFF else v


def entry(raw_id, pos, rot, params):
    return struct.pack(">H6hH", raw_id, *pos, *(s16(r) for r in rot), params)


def poly(stype, a, b, c, ny):
    return struct.pack(">4H4h", stype, a, b, c, 0, ny, 0, 0)


def scene_file(room_vroms):
    """A scene of two rooms: room 0 a floor (y 0) from x 0 to 400, a wall and a ceiling over it; room 1 a floor (y 100)
    from x 1000 to 1400, one of its triangles a loading zone, one a floor that voids Link out"""
    body = bytearray()
    header_size = 8 * 6

    def put(data, align=4):
        while (header_size + len(body)) % align:
            body.append(0)
        at = header_size + len(body)
        body.extend(data)
        return 0x02000000 + at
    spawns = put(entry(0, (200, 0, 200), (0, 90 << 7, 0), 0x0FFF) + entry(0, (1200, 100, 200), (0, 180 << 7, 0), 0x0F01))
    rooms = put(b"".join(struct.pack(">II", *v) for v in room_vroms))
    entrances = put(bytes([0, 0, 1, 1, 0, 7]))  # (spawn 0 in room 0, spawn 1 in room 1; one naming a room it hasn't)
    doors = put(struct.pack(">bBbBh3hhH", 0, 0, 1, 0, 0x1F, 700, 0, 200, s16(270 << 7), 0))
    verts = [(0, 0, 0), (400, 0, 0), (400, 0, 400), (0, 0, 400), (0, 200, 0), (0, 200, 400), (0, 300, 0),
             (400, 300, 0), (0, 300, 400),
             (1000, 100, 0), (1400, 100, 0), (1400, 100, 400), (1000, 100, 400)]
    vo = put(b"".join(struct.pack(">3h", *v) for v in verts))
    floor, wall, ceiling = 0x7FFF, 0, -0x7FFF
    polys = [poly(0, 0, 2, 1, floor), poly(0, 0, 3, 2, floor), poly(0, 0, 4, 5, wall), poly(0, 0, 5, 3, wall),
             poly(0, 6, 7, 8, ceiling),
             poly(0, 9, 11, 10, floor), poly(1, 9 | 0x2000, 12, 11, floor),   # (a flag in a vertex's top bits)
             poly(2, 9, 10, 12, floor)]
    po = put(b"".join(polys))
    so = put(struct.pack(">II", 0, 0) + struct.pack(">II", 1 << 8, 0) + struct.pack(">II", 5 << 26, 0))
    water = [(1000, 50, 0, 400, 400, 1 << 13), (0, -50, 0, 100, 100, 0x3F << 13), (0, 0, 0, 1, 1, (1 << 19))]
    wo = put(b"".join(struct.pack(">5h2xI", *w) for w in water))
    col = put(struct.pack(">6hH2xIHxxIIIHxxI", -10, -10, -10, 1500, 400, 500, len(verts), vo, len(polys), po, so, 0,
                          len(water), wo))
    header = cmd(0x00, 2, spawns) + cmd(0x04, len(room_vroms), rooms) + cmd(0x06, 0, entrances) + cmd(0x0E, 1, doors) + \
        cmd(0x03, 0, col) + cmd(0x14, 0, 0)
    assert len(header) == header_size
    return header + bytes(body)


def room_file(actors, square):
    """A room: its actors, and its shape (ROOM_SHAPE_TYPE_NORMAL) a display list that draws a square from x0 to x1 at
    y0, one corner raised to y1 (its walls' height)"""
    x0, x1, y, y1 = square
    acts = b"".join(entry(*a) for a in actors)
    shape_at, entries_at, dl_at = 0x20, 0x30, 0x40
    vtx_at = dl_at + 0x20
    data = bytearray(cmd(0x01, len(actors), 0x03000000 + 0x100) + cmd(0x0A, 0, 0x03000000 + shape_at) +
                     cmd(0x14, 0, 0))
    data.extend(bytes(shape_at - len(data)))
    data[shape_at:shape_at + 12] = struct.pack(">BBxxII", 0, 1, 0x03000000 + entries_at, 0x03000000 + entries_at + 8)
    data.extend(bytes(0x100 - len(data)))
    data[entries_at:entries_at + 8] = struct.pack(">II", 0x03000000 + dl_at, 0)
    dl = struct.pack(">II", (0x01 << 24) | (4 << 12) | (4 << 1), 0x03000000 + vtx_at)  # G_VTX: 4 at 0
    dl += struct.pack(">II", (0x06 << 24) | (0 << 16) | (4 << 8) | 2, (0 << 16) | (6 << 8) | 4)  # G_TRI2 (facing up)
    dl += struct.pack(">II", 0xDF << 24, 0)  # G_ENDDL
    data[dl_at:dl_at + len(dl)] = dl
    corners = [(x0, y, 0), (x1, y, 0), (x1, y, 400), (x0, y1, 400)]
    data[vtx_at:vtx_at + 64] = b"".join(struct.pack(">3hH2h4B", *c, 0, 0, 0, 255, 255, 255, 255) for c in corners)
    return bytes(data) + acts


def made_up_rom(extra_row=False):
    """A ROM: a file table (as the game's: its first row makerom's, its third its own), a scene file, its two rooms
    (room 0 Yaz0), and a second scene of one room (its own file, the first's room list naming none of it)"""
    rom = bytearray(0x80000)
    dma = 0x1060
    files = []
    room0 = room_file([(0x0010, (100, 0, 100), (0, 90 << 7, 0), 7), (0x8011, (300, 0, 300), (0, 45 << 7, 0), 0)],
                      (0, 400, 0, 300))
    room1 = room_file([(0x0010, (1200, 100, 300), (0, 0, 0), 1)], (1000, 1400, 100, 100))
    vroms = [(0x20000, 0x20000 + len(room0)), (0x30000, 0x30000 + len(room1))]
    scene = scene_file(vroms)
    packed0 = yaz0.compress(room0)
    rows = [(0, 0x1060, 0, 0), (0x1000, dma, 0x1000, 0)]
    n = 8
    rows.append((dma, dma + 16 * n, dma, 0))
    rows.append((0x10000, 0x10000 + len(scene), 0x10000, 0))
    rows.append((0x20000, 0x20000 + len(room0), 0x40000, 0x40000 + len(packed0)))
    rows.append((0x30000, 0x30000 + len(room1), 0x30000, 0))
    rom[0x10000:0x10000 + len(scene)] = scene
    rom[0x40000:0x40000 + len(packed0)] = packed0
    rom[0x30000:0x30000 + len(room1)] = room1
    # The second scene: one room, the same room file as the first's room 1 (its own scene file)
    one = scene_file([vroms[1]])
    rows.append((0x50000, 0x50000 + len(one), 0x50000, 0))
    rom[0x50000:0x50000 + len(one)] = one
    if extra_row:
        rows.append((0x60000, 0x60010, 0x60000, 0))
    for i, r in enumerate(rows):
        rom[dma + 16 * i:dma + 16 * i + 16] = struct.pack(">IIII", *r)
    rom[0:4] = gameroom.ROM_Z64
    return bytes(rom)


def manifest(**more):
    m = {"format": 2, "id": "0x00001234", "values": {}, "objects": {}, "entrance_scenes": {},
         "actors": {"ACTOR_PLAYER": 0, "ACTOR_EN_TEST": 0x10, "ACTOR_EN_KEPT": 0x11, "ACTOR_EN_DOOR": 0x1F},
         "scenes": {"SCENE_TEST": 5, "SCENE_ONE": 6},
         "game_scenes": {"SCENE_TEST": {"file": 3, "rooms": [4, 5], "entrances": ["TEST_PLACES_OF_KINGS"]},
                         "SCENE_ONE": {"file": 6, "rooms": [5], "entrances": []}},
         "game_files": 7}
    m.update(more)
    return m


class MadeUp(unittest.TestCase):
    def setUp(self):
        self.S = SimpleNamespace(manifest=Runtime(manifest()), plain=made_up_rom(), bps=None)

    def test_scenes(self):
        got = gameroom.scenes(self.S)["scenes"]
        self.assertEqual([(s["scene"], s["name"], s["rooms"], s["id"]) for s in got],
                         [("SCENE_ONE", "One", 1, 6), ("SCENE_TEST", "Test Places of King's", 2, 5)])
        self.assertEqual(gameroom.scenes(SimpleNamespace(manifest=manifest(), plain=None))["scenes"], got,
                         "the scenes need no ROM (and take the manifest's dict)")

    def test_room(self):
        a = gameroom.room(self.S, "SCENE_TEST", 0)
        kinds = [a["kind_names"][k] for k in a["kinds"]]
        self.assertEqual(kinds, ["floor", "floor", "wall", "wall", "ceiling"], "room 0's own triangles, each its kind")
        self.assertFalse(a["whole_scene"])
        self.assertEqual(a["bounds"], {"min": [0, 0, 0], "max": [400, 300, 400]})
        self.assertEqual(len(a["vertices"]), 3 * 9, "each vertex once")
        self.assertEqual(len(a["triangles"]), 3 * len(a["kinds"]))
        self.assertEqual([s["spawn"] for s in a["spawns"]], [0], "the entrance list puts spawn 0 in room 0")
        self.assertEqual((a["spawns"][0]["pos"], a["spawns"][0]["yaw"]), ([200, 0, 200], 90))
        self.assertEqual([(x["actor"], x["pos"], x["rot"], x["yaw"], x["params"]) for x in a["actors"]],
                         [("ACTOR_EN_TEST", [100, 0, 100], [0, 90, 0], 90, 7),
                          ("ACTOR_EN_KEPT", [300, 0, 300], [0, 45, 0], None, 0)],
                         "actors by name; a yaw its id keeps as a number isn't one")
        self.assertEqual([(d["actor"], d["rooms"], d["yaw"]) for d in a["doors"]], [("ACTOR_EN_DOOR", [0, 1], 270)])
        self.assertEqual(a["water"], [{"x": 0, "y": -50, "z": 0, "xlen": 100, "zlen": 100}], "only every room's")
        self.assertEqual((a["exits"], a["voids"]), ([], []))
        self.assertEqual(gameroom.floor_at(a, 100, 50)["y"], 0)
        self.assertEqual(gameroom.floor_at(a, 400, 400)["y"], 0, "an edge is on it")
        self.assertIsNone(gameroom.floor_at(a, 700, 50))
        self.assertLess(a["ms"], 1000)

    def test_second_room(self):
        a = gameroom.room(self.S, "SCENE_TEST", 1)
        self.assertEqual(a["kinds"], [0, 0, 0], "room 1's three floors, nothing of room 0's")
        self.assertEqual((a["exits"], a["voids"]), ([1], [2]), "a loading zone and a floor that voids")
        self.assertEqual([s["spawn"] for s in a["spawns"]], [1])
        self.assertEqual([w["x"] for w in a["water"]], [1000, 0], "its own water box and every room's")
        self.assertEqual(gameroom.floor_at(a, 1200, 100)["y"], 100)
        self.assertEqual([x["actor"] for x in a["actors"]], ["ACTOR_EN_TEST"])

    def test_one_room(self):
        a = gameroom.room(self.S, "SCENE_ONE", 0)
        self.assertTrue(a["whole_scene"], "a scene of one room has the whole collision")
        self.assertEqual(len(a["kinds"]), 8)
        self.assertEqual([s["spawn"] for s in a["spawns"]], [0, 1], "every spawn the entrance list puts in it")

    def test_cache(self):
        a = gameroom.room(self.S, "SCENE_TEST", 0)
        b = gameroom.room(self.S, "SCENE_TEST", 0)
        self.assertIs(a["vertices"], b["vertices"], "a room asked again is kept")
        self.S.plain = made_up_rom()
        c = gameroom.room(self.S, "SCENE_TEST", 0)
        self.assertIsNot(a["vertices"], c["vertices"], "another ROM is read again")
        self.assertEqual(a["vertices"], c["vertices"])

    def test_byte_order(self):
        z64 = made_up_rom()
        v64 = bytes(b for i in range(0, len(z64), 2) for b in (z64[i + 1], z64[i]))
        a = gameroom.room(SimpleNamespace(manifest=manifest(), plain=v64), "SCENE_TEST", 1)
        self.assertEqual(a["kinds"], [0, 0, 0], "a .v64 ROM read in .z64 order")

    def test_errors(self):
        def code(S, *args):
            with self.assertRaises(MakerError) as e:
                gameroom.room(S, *args)
            return e.exception.code
        self.assertEqual(code(SimpleNamespace(manifest=manifest(), plain=None), "SCENE_TEST", 0), "rom-none")
        self.assertEqual(code(SimpleNamespace(manifest=manifest(), plain=made_up_rom(True)), "SCENE_TEST", 0),
                         "rom-not-plain", "a ROM with another file table (the runtime's, a project's)")
        self.assertEqual(code(self.S, "SCENE_X", 0), "game-scene-unknown")
        self.assertEqual(code(self.S, "SCENE_TEST", 2), "game-room-unknown")
        old = manifest()
        del old["game_scenes"]
        self.assertEqual(code(SimpleNamespace(manifest=old, plain=made_up_rom()), "SCENE_TEST", 0), "runtime-old")
        wrong = manifest()
        wrong["game_scenes"]["SCENE_TEST"]["rooms"] = [5, 4]
        self.assertEqual(code(SimpleNamespace(manifest=wrong, plain=made_up_rom()), "SCENE_TEST", 0), "rom-not-plain")

    def test_check_rows(self):
        m = manifest()
        self.assertEqual(gameroom.check_rows(made_up_rom(), m["game_scenes"], 7), [])
        self.assertEqual(len(gameroom.check_rows(made_up_rom(), m["game_scenes"], 8)), 1)
        m["game_scenes"]["SCENE_TEST"]["rooms"] = [4]
        self.assertEqual(gameroom.check_rows(made_up_rom(), m["game_scenes"], 7),
                         ["SCENE_TEST: its room list has 2 rooms, the list 1"])

    def test_yaz0_start(self):
        data = bytes(range(256)) * 40 + b"abc" * 500
        z = yaz0.compress(data)
        for n in (0, 1, 7, 8, 100, 4000, len(data), len(data) + 5):
            self.assertEqual(yaz0.decompress(z, n), data[:n])


def plain_rom():
    path = os.environ.get("MAKER_ROM")
    return Path(path).read_bytes() if path and Path(path).exists() else None


def runtime_with_scenes():
    path = os.environ.get("MAKER_RUNTIME") or str(MAKER / "out/runtime.json")
    if not Path(path).exists():
        return None
    m = json.loads(Path(path).read_text())
    return Runtime(m) if m.get("game_scenes") else None


@unittest.skipIf(plain_rom() is None or runtime_with_scenes() is None,
                 "no ROM (MAKER_ROM) or no runtime's manifest with the game's scenes (MAKER_RUNTIME, or "
                 "maker/out/runtime.json)")
class TheRom(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rt = runtime_with_scenes()
        cls.S = SimpleNamespace(manifest=cls.rt, plain=plain_rom(), bps=None)

    def test_rows(self):
        self.assertEqual(gameroom.check_rows(self.S.plain, self.rt.game_scenes, self.rt.game_files), [])

    def test_south_clock_town(self):
        gameroom._CACHE["rom"] = None
        t = time.perf_counter()
        a = gameroom.room(self.S, "SCENE_CLOCKTOWER", 0)
        ms = (time.perf_counter() - t) * 1000
        self.assertLess(ms, ROOM_MS)
        self.assertEqual(a["name"], "South Clock Town")
        self.assertGreater(a["kinds"].count(0), 50)
        self.assertTrue(a["spawns"] and a["actors"])
        for sample in sorted((MAKER / "projects").glob("*.json")):
            for k, place in enumerate(json.loads(sample.read_text()).get("places") or []):
                if place.get("what") == "door" and place.get("scene") == "SCENE_CLOCKTOWER":
                    x, y, z = place["pos"]
                    floor = gameroom.floor_at(a, x, z)
                    self.assertIsNotNone(floor, f"{sample.name}'s place {k} isn't over a floor")
                    self.assertLessEqual(abs(floor["y"] - y), 1, f"{sample.name}'s place {k} isn't on the floor")

    def test_every_room(self):
        empty = []
        for s in gameroom.scenes(self.S)["scenes"]:
            for r in range(s["rooms"]):
                a = gameroom.room(self.S, s["scene"], r)
                self.assertEqual(len(a["triangles"]), 3 * len(a["kinds"]))
                if not a["kinds"]:
                    empty.append(f"{s['scene']} {r}")
        # A few tiny rooms have no ground of the scene's own (what's drawn there stands on an actor's)
        self.assertLessEqual(len(empty), 5, empty)


if __name__ == "__main__":
    unittest.main()
