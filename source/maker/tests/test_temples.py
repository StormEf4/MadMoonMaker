"""
The game's temples built again of the maker's own parts (maker/README.md, "The game's temples"; makerkit/temple.py).
Without a ROM: a made-up floor walked, cut, flooded, given pits and slopes. With your ROM (MAKER_ROM: Majora's Mask US
1.0) and a runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json): every temple made, checked by makerkit with
nothing to warn of, held to the schema, and walked on the kit's own grid by this file's rules, not temple.py's: every
door, stair, chest and switch reached from every way in past all that stands there, nowhere to fall and never come back
from, every guard's beat walked, every boulder and lift given a clear way, every gate opened by one Link, and the whole
of it played to its end with the keys and switches it finds, whatever door the small keys are spent on. Majora's bosses,
small and big, are the game's own fights, each where the game has it, and a big one's room is the game's by its floor.
With MOD_OOT_ROM (Ocarina of Time US 1.0) too, that game's as well.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import itertools
import json
import math
import os
import sys
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

import makerkit  # noqa: E402
from makerkit import temple as T  # noqa: E402
from makerkit import temple_props as P  # noqa: E402
from makerkit import fights, lairs, oot, rooms, temple_links  # noqa: E402
from makerkit.parts import props, puzzles  # noqa: E402
from makerkit.base import MakerError  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402

HOP = 49         # Link climbs onto a step this high, holding the stick (his ledge step)
OUT_OF_WATER = 14
SOLID = ("chest", "crate", "torch", "block")
MS = 8000        # A temple's making, in CPython (about 1 to 3 s)
# What the meter may say of a temple as big as a project can be: near what there's room for, and still in it
NEAR = ("meter.rooms", "meter.spawns", "meter.exits", "meter.scenes", "meter.objects", "meter.collision_nodes")
FOES = ("enemy", "creature", "boss")
# The game's own things Link doesn't walk through, and what each takes of the floor: its square, the four beside it too
# (1), or all those round it (2)
STAND = {"fire_ring": 1, "goron_switch": 2, "web_tent": 2, "great_snowball": 2, "sun_block": 1, "ice_block": 0,
         "brown_boulder": 1, "hookshot_post": 0, "cow": 1, "tree": 0, "shrub": 0, "flag": 0, "ice_spike": 0,
         "flame_jet": 0, "snowball": 0, "barrel": 0}
WIDER = {("fire_ring", "large"): 2, ("sun_block", "large"): 2, ("ice_block", "medium"): 1, ("ice_block", "large"): 2}
HANG = {"great_icicle": 225, "icicle": 120, "beehive": 40, "hanging_mine": 0, "falling_rocks": 0, "dripping_water": 0}
HURT = ("fire_ring", "ice_spike", "flame_jet", "flying_pot", "boulder", "blade_trap", "spiked_log", "spiked_post",
        "great_icicle", "icicle", "hanging_mine", "falling_rocks", "sea_mine")
UNDER = 75       # What passes or hangs over Link's head is this far over the floor
# Some of what the game has in each, and must be there again: at least so many
AGAIN = {
    "woodfall": {"deku_flower": 15, "grass": 25, "flower_lift": 1}, "snowhead": {"snowball": 15, "ice_block": 10,
    "great_icicle": 3, "goron_switch": 4}, "greatbay": {"water_jet": 3, "barrel": 8}, "stonetower": {"sun_block": 6,
    "hanging_mine": 2, "fire_ring": 1}, "well": {"spiked_log": 4, "spiked_post": 3, "blade_trap": 4, "cow": 1},
    "dekushrine": {"deku_lift": 2, "flame_jet": 10}, "dekupalace": {"water_lily": 12}, "pirates": {"boat": 1, "barrel": 8},
    "swampspiders": {"beehive": 8, "dog": 1}, "oceanspiders": {"web_tent": 3}, "moon": {"spinning_flowers": 1},
    "ikanacastle": {"lens_platform": 1, "sun_block": 3}, "icecavern": {"ice_spike": 35, "ice_block": 7},
    "fire": {"boulder": 6, "flame_jet": 20, "fire_ring": 1}, "dodongos": {"bomb_flower": 20, "blade_trap": 3},
    "spirit": {"boulder": 3, "blade_trap": 5}, "shadow": {"blade_trap": 6}, "gerudotraining": {"hookshot_target": 8},
    "dekutree": {"web": 3, "spiked_log": 1}, "bottomwell": {"brown_boulder": 3}, "forest": {"glow": 5},
    "ganons": {"glow": 12, "blade_trap": 4}, "escape": {"rock": 25, "falling_rocks": 8}, "hideout": {"flag": 1}}
# Whom each is fought with: a fight of the game's own (fights.py), but for those of Ocarina's who are the maker's (MADE)
MADE = {"dark_link", "big_octo"}
BOSSES = {
    "woodfall": ["gekko", "odolwa"], "snowhead": ["wizrobe", "wizrobe", "goht"], "greatbay": ["gekko_jelly", "wart", "gyorg"],
    "stonetower": ["wizrobe", "gomess", "twinmold"], "pirates": ["pirate"] * 3, "ikanacastle": ["wizrobe", "igos"],
    "secretshrine": ["wizrobe", "wart"], "moon": ["majora"], "dekutree": ["oot_gohma"], "dodongos": ["oot_king_dodongo"],
    "jabujabu": ["oot_barinade"], "forest": ["oot_phantom_ganon"], "fire": ["oot_volvagia"], "water": ["oot_morpha"],
    "shadow": ["oot_bongo_bongo"], "spirit": ["oot_twinrova"], "ganons": ["oot_ganondorf"], "escape": ["oot_ganon"]}
# How much of a big boss's own floor his room has again (Twinmold's desert ends where its dunes are too steep), and how
# much of that is as high as the game's, but for a step (Goht's ring is banked at its edge; a few rooms of Ocarina's have
# a passage at their door too narrow for a room of the maker's, and stones no wider than its cells)
FLOORS = {"twinmold": (0.6, 0.85), "goht": (0.98, 0.85), "oot_gohma": (0.97, 1), "oot_barinade": (0.98, 0.97),
          "oot_phantom_ganon": (0.92, 0.93), "oot_morpha": (1, 0.92), "oot_twinrova": (1, 0.96), "oot_ganon": (0.98, 1)}


def floor(rows, heights, start=(0, 0)):
    room = SimpleNamespace(index=0, read={"water": []})
    cells = {(i, j): heights[ch] for j, row in enumerate(rows) for i, ch in enumerate(row) if ch != "."}
    f = T.Floor(room, cells, "r", None)
    f.start = start
    return f


class Floors(unittest.TestCase):
    def test_a_way_is_cut_up_a_cliff(self):
        f = floor(["aaaaaaaaaabb"] * 3, {"a": 0, "b": 120}, (0, 1))
        self.assertIsNone(f.path((0, 1), (11, 1)))
        self.assertTrue(f.carve((11, 1), lambda c: False))
        self.assertIsNotNone(f.path((0, 1), (11, 1)))

    def test_what_is_cut_is_a_slope(self):
        f = floor(["aaaaaaaaaabb"], {"a": 0, "b": 120})
        self.assertTrue(f.carve((11, 0), lambda c: False))
        slopes = f.slopes()
        self.assertGreaterEqual(len(slopes), 2)
        for way, low, high, _ in slopes.values():
            self.assertEqual(way, "e")
            self.assertLess(low, high)

    def test_a_pool_is_climbed_out_of(self):
        f = floor(["aaaaaa"] + ["abbbba"] * 3 + ["aaaaaa"], {"a": 0, "b": -200})
        f.flood([{"x": 0, "z": 0, "xlen": 400, "zlen": 400, "y": -60}], None)
        f.pools()
        self.assertEqual(len(f.water), 12)
        self.assertEqual(set(f.water.values()), {-T.WATER_UNDER})
        self.assertIn((2, 2), f.reached())

    def test_a_drop_with_no_way_back_is_a_pit(self):
        f = floor(["aa" + "b" * 12] * 2, {"a": 0, "b": -200})
        f.seen = f.reached()
        f.prune()
        self.assertEqual(len(f.pit), 24)

    def test_few_heights(self):
        rows = ["".join(chr(97 + i) for i in range(20))] * 3
        f = floor(rows, {chr(97 + i): 15 * i for i in range(20)})
        f.level()
        self.assertLessEqual(len(set(f.h.values())), T.LEVELS)


class Props(unittest.TestCase):
    """The game's own things put back (temple_props.py), on a made-up floor"""

    def space(self, rows, loads=lambda got: {}):
        f = floor(rows, {"a": 0, "b": -200}, next((i, 0) for i, ch in enumerate(rows[0]) if ch != "."))
        f.seen = f.reached()
        dungeon = SimpleNamespace(ways=[], lair=None, flags={}, shifted=lambda f, c: c)
        return f, P.Space(SimpleNamespace(d=dungeon, top=lambda f: 240, loads=loads, set=set()), f)

    def test_whatever_an_actor_of_the_games_says_it_is_can_be_placed(self):
        table, seen = props.table(), set()
        for actor, params, rot in itertools.product(P.READ, [*range(256), *range(256, 0x10000, 37)],
                                                    ((0, 0, 0), (0x7F, 0, 1), (9, 90, 30))):
            got = P.read({"actor": actor, "params": params, "rot": rot})
            if got is None or "flame" in got:
                self.assertIn((got or {}).get("flame", "orange"), table["glow"]["variant"])
                continue
            row, said = table[got["prop"]], (actor, hex(params), rot, got)
            seen.add(got["prop"])
            for k, v in got.items():
                if k in ("variant", "size", "speed", "colour"):
                    self.assertIn(v, row[k], said)
                elif k in props.FLAGS:
                    self.assertTrue(k in row["flags"] and 0 <= v < P.NONE, said)
                elif k == "drop":
                    self.assertIn(v, puzzles.DROPS, said)
                elif k != "prop":
                    self.assertIn({"along": "path"}.get(k, k), row, said)
        self.assertEqual(seen - P.PUT.keys(), set())
        self.assertEqual(P.PUT.keys() - seen, {"flame"})

    def test_nothing_solid_is_put_in_the_only_way(self):
        hall = ["aaaaaaaaa"] * 2
        for rows, cells in ((hall + ["aaaaaaaaa"] + hall, {(4, 2)}), (hall + ["....a...."] + hall, {(3, 1), (5, 1)}),
                            (["....a....", "aaaaaaaaa", "....a...."], {(4, 0), (4, 2)}), (["a" * 9] * 1, {None})):
            f, space = self.space(rows)
            space.calm = set()
            space.put({"pos": (4.5 * 60, 0, (len(rows) // 2 + 0.5) * 60), "yaw": 0}, P.prop("ice_block"))
            self.assertIn(f.puts[0][0] if f.puts else None, cells, rows)

    def test_a_room_has_so_much_room_for_them(self):
        f, space = self.space(["a" * 12] * 12, lambda got: {got["prop"]: P.BYTES if got["prop"] == "rock" else 1})
        for name in ("rock", "grass", "rock"):
            space.put({"pos": (400, 0, 400), "yaw": 0}, P.prop(name))
        self.assertEqual([p["prop"] for _, p in f.puts], ["rock", "rock"])

    def test_a_path_is_cut_where_it_cant_go(self):
        points = [((0, 0), 0), ((6, 0), 0), ((6, 3), 0)]
        self.assertEqual(P.Space.stretch(points, lambda p, q: q[0][0] < 5), [((0, 0), 0), ((4, 0), 0)])
        self.assertEqual(P.Space.stretch(points, lambda p, q: True), points)
        self.assertEqual(P.Space.stretch(points, lambda p, q: False), [])

    def test_what_hangs_leaves_room_to_walk(self):
        self.assertEqual(P.roof(P.prop("great_icicle")), P.HANGS["great_icicle"] + P.LINK_UNDER)
        for rows, tall in ((["aaaa"] * 4, False), (["aaaa"] * 2 + ["bbbb"] * 2, True)):
            f, space = self.space(rows)
            f.pit = {c for c, y in f.h.items() if y < 0}
            space.calm = set()
            space.put({"pos": (90, 240, 150), "yaw": 0}, P.prop("great_icicle"))
            self.assertEqual(bool(f.puts), False, "a ceiling 240 over the floor is too low for it, over a pit too")
            space.put({"pos": (90, -60, 150), "yaw": 0}, P.prop("beehive"))
            self.assertEqual(bool(f.puts), False, "what hangs under a bridge isn't put over it")
            space.put({"pos": (90, 240, 150), "yaw": 0}, P.prop("beehive"))
            self.assertEqual("pos" in f.puts[0][1], tall)


class Storeys(unittest.TestCase):
    def rooms(self, height):
        """Two rooms side by side with no way between them, the second's floor at a height"""
        one = {"name": "low", "at": [0, 0], "cell": 60, "cells": ["aaaa"] * 4, "legend": {"a": 0}, "height": 200}
        two = dict(one, name="high", at=[240, 0], floor=height)
        tr = rooms.Translation({"name": "s", "kind": "dungeon", "rooms": [one, two], "doors": [], "spawns": []}, {}, None)
        tr.check_touching()

    def test_rooms_that_touch_are_refused_but_not_one_over_the_other(self):
        with self.assertRaisesRegex(Exception, "touch along the wall"):
            self.rooms(100)
        self.rooms(400)


class ComesIn(unittest.TestCase):
    """The game walks Link in by himself, with no look for a wall: where he'd go through one, he stands instead"""

    def mode(self, cells, mode="walk", yaw=0, pieces=(), **legend):
        """How Link comes in, in the middle of the room's first cell, facing down its cells"""
        room = {"name": "a", "at": [0, 0], "cell": 60, "cells": cells, "legend": {"a": 0, **legend}, "height": 300,
                "pieces": list(pieces)}
        tr = rooms.Translation({"name": "s", "kind": "dungeon", "rooms": [room], "doors": [],
                                "spawns": [{"room": "a", "cell": [0, 0], "yaw": yaw, "mode": mode}]}, {},
                               rooms.exit_to)
        tr.make(check=False)
        return {v: k for k, v in rooms.SPAWN_MODES.items()}[tr.spawns[0].mode]

    def test_he_walks_in_on_a_clear_floor(self):
        self.assertEqual(self.mode(["aa", "aa"]), "walk")
        self.assertEqual(self.mode(["aa", "ba"], b=30), "walk")
        self.assertEqual(self.mode(["aa", "ba"], b=-120), "walk")
        self.assertEqual(self.mode(["a", "a", "a"], "run"), "run")

    def test_he_stands_before_anything_he_would_go_through_or_leave_by(self):
        self.assertEqual(self.mode(["aa", ".a"]), "stand")
        self.assertEqual(self.mode(["aa", "aa"], yaw=270), "stand")
        self.assertEqual(self.mode(["aa", "ba"], b=60), "stand")
        self.assertEqual(self.mode(["aa", "ba"], b={"pit": True}), "stand")
        self.assertEqual(self.mode(["aa", "ba"], b={"floor": 0, "exit": "back"}), "stand")
        self.assertEqual(self.mode(["a", "a"], "run"), "stand")
        self.assertEqual(self.mode(["aa", "aa"], pieces=[{"piece": "column", "at": [45, 80]}]), "stand")


def _rom():
    rom = os.environ.get("MAKER_ROM")
    m = Path(os.environ.get("MAKER_RUNTIME") or MAKER / "out/runtime.json")
    return (Path(rom), m) if rom and Path(rom).exists() and m.exists() else None


class Walk:
    """A scene of a project walked on the kit's own grid (rooms.Translation)"""

    def __init__(self, scene):
        self.scene = scene
        bare = json.loads(json.dumps(scene))
        for r in bare["rooms"]:
            r.pop("put", None)
            for b in r["legend"].values():
                if isinstance(b, dict):
                    b.pop("exit", None)
        self.tr = rooms.Translation(bare, {}, None)
        self.rooms = {r["name"]: r for r in scene["rooms"]}
        self.grids = {r.name: r.grid for r in self.tr.rooms}

    def blocked(self, name, rings=True):
        """The cells with something solid on them for good (not a gate, that a switch opens, nor a block that's pushed),
        with the rings of fire that a switch puts out burning, or out"""
        puts, gates = self.rooms[name].get("put", []), self.gates(name)
        out = {tuple(p["cell"]) for p in puts if p["kind"] in SOLID and not (p["kind"] == "block" and gates) or
               p.get("solid") and "moves_on" not in p}
        for p in puts:
            if p.get("prop") in STAND and (rings or "gone_on" not in p):
                out |= self.takes(p)
        return out

    @staticmethod
    def takes(p):
        (i, j), wide = p["cell"], WIDER.get((p["prop"], p.get("size")), STAND[p["prop"]])
        return {(i + m, j + n) for m in (-1, 0, 1) for n in (-1, 0, 1) if abs(m) + abs(n) <= wide}

    def cell(self, name, p):
        """The cell something put (or a spawn), or a point of its path, is over"""
        if isinstance(p, dict):
            return tuple(p["cell"]) if "cell" in p else self.cell(name, p["pos"])
        r = self.rooms[name]
        return tuple(p) if len(p) == 2 else tuple(int((p[k] - r["at"][k // 2]) // r["cell"]) for k in (0, 2))

    def top(self, name, c):
        """The highest a cell's floor is"""
        x0, z0, x1, z1 = self.grids[name].box(*c)
        return max(self.grids[name].cells[c].height(x, z) for x in (x0, x1) for z in (z0, z1))

    def gates(self, name):
        return {tuple(p["cell"]): p["moves_on"]["switch"] for p in self.rooms[name].get("put", [])
                if "moves_on" in p and p["kind"] != "prop"}

    def exits(self, name):
        r = self.rooms[name]
        return {(i, j): r["legend"][ch]["exit"] for j, row in enumerate(r["cells"]) for i, ch in enumerate(row)
                if ch != "." and isinstance(r["legend"][ch], dict) and "exit" in r["legend"][ch]}

    def step(self, name, a, b):
        """Whether Link gets from cell a to b, next to it: up a step or a side that's climbed, down any drop, into water,
        out where it's low"""
        g = self.grids[name]
        ca, cb = g.cells[a], g.cells.get(b)
        if cb is None or cb.kind == "pit":
            return False
        (ax0, az0, ax1, az1), (bx0, bz0, bx1, bz1) = g.box(*a), g.box(*b)
        x = (max(ax0, bx0) + min(ax1, bx1)) / 2
        z = (max(az0, bz0) + min(az1, bz1)) / 2
        ya = ca.water if ca.water is not None else ca.height(x, z)
        yb = cb.water if cb.water is not None else cb.height(x, z)
        return cb.climb or yb - ya <= (OUT_OF_WATER if ca.water is not None and cb.water is None else HOP)

    def reach(self, name, start, back=False, shut=(), rings=True):
        """The cells Link gets to from one (`back`: gets to it from; `shut`: past none of these; `rings`: the rings of
        fire burn); the last cell may be an exit's"""
        blocked, exits = self.blocked(name, rings) | set(shut), self.exits(name)
        seen, todo = {start}, [start]
        while todo:
            c = todo.pop()
            if c in exits and c != start:
                continue
            for n in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)):
                if n in seen or n in blocked or n not in self.grids[name].cells:
                    continue
                if self.step(name, n, c) if back else self.step(name, c, n):
                    if back and n in exits:
                        continue
                    seen.add(n)
                    todo.append(n)
        return seen

    def ways(self):
        """[(door, [(room, its cell before the door)] * 2)]"""
        out = []
        for d in self.scene["doors"]:
            x, z = d["at"]
            (a, ga), (b, gb) = ((r, self.grids[r]) for r in d["rooms"])
            for p, q in (((x - 30, z), (x + 30, z)), ((x + 30, z), (x - 30, z)), ((x, z - 30), (x, z + 30)),
                         ((x, z + 30), (x, z - 30))):
                ca, cb = ga.find(*p), gb.find(*q)
                if ca in ga.cells and cb in gb.cells and x % 60 == (0 if p[1] == z else x % 60):
                    out.append((d, [(a, ca), (b, cb)]))
                    break
            else:
                raise AssertionError(f"door {d} stands between no two cells")
        return out


@unittest.skipUnless(_rom(), "needs your ROM (MAKER_ROM) and a runtime (maker/out)")
class Temples(unittest.TestCase):
    GAME = "mm"
    IDS = ["dekupalace", "dekushrine", "graveyard", "greatbay", "ikanacastle", "moon", "oceanspiders", "opening", "pirates",
           "sakons", "secretshrine", "snowhead", "stonetower", "swampspiders", "well", "woodfall"]
    OOT = None

    @classmethod
    def setUpClass(cls):
        rom, manifest = _rom()
        cls.rt = Runtime(json.loads(manifest.read_text()))
        cls.S = SimpleNamespace(manifest=cls.rt, plain=rom.read_bytes(),
                                oot=cls.OOT and oot.plain_rom(Path(cls.OOT).read_bytes()))
        cls.made = {}
        for t in T.temples(cls.S)["temples"]:
            if t["game"] == cls.GAME:
                cls.made[t["id"]] = T.temple(cls.S, t["id"])

    def test_they_are_all_there(self):
        self.assertEqual(sorted(self.made), self.IDS)

    def test_they_check_with_nothing_to_warn_of(self):
        for a in self.made.values():
            c = makerkit.check(a["project"], self.rt, oot=Path(self.OOT).read_bytes() if self.OOT else None)
            self.assertTrue(c["ok"], [d["message"] for d in c["diagnostics"][:3]])
            self.assertEqual([d["message"] for d in c["diagnostics"] if d["level"] != "info" and d["code"] not in NEAR],
                             [])

    def test_made_the_same_each_time_and_quickly(self):
        for id, a in self.made.items():
            again = T.temple(self.S, id)
            self.assertEqual(json.dumps(again["project"]), json.dumps(a["project"]))
            self.assertLess(a["ms"], MS)

    def test_link_comes_in_on_a_floor(self):
        """What a temple says of how he comes in is so: never a walk the kit makes him stand for (a wall before him)"""
        for a in self.made.values():
            for scene in a["project"]["scenes"]:
                tr = Walk(scene).tr
                tr.read_spawns()
                for r in tr.rooms:
                    walls = tr.faces(r)[1]
                    for k, s in enumerate(tr.spawns):
                        if s.room == r.index:
                            self.assertTrue(tr.walks_in(s, walls), f"{a['id']} {scene['name']}, spawn {k}")

    def test_every_room_is_walked_and_none_is_a_trap(self):
        for a in self.made.values():
            for scene in a["project"]["scenes"]:
                w = Walk(scene)
                ends = {}
                for _, es in w.ways():
                    for r, c in es:
                        ends.setdefault(r, []).append(c)
                for s in scene["spawns"]:
                    ends.setdefault(s["room"], []).append(w.cell(s["room"], s))
                # (rooms of two parts joined by a stair of their own: each part on its own ends)
                for r, starts in ends.items():
                    with self.subTest(temple=a["id"], scene=scene["name"], room=r):
                        self.walk(a, scene, w, ends, r)

    def walk(self, a, scene, w, ends, r):
        starts = ends[r]
        exits = w.exits(r)
        lands = {w.cell(r, s) for s in scene["spawns"] if s["room"] == r}
        hops = {c: w.cell(r, scene["spawns"][to["spawn"]]) for c, to in exits.items()
                if isinstance(to, dict) and to["scene"] == scene["name"] and
                scene["spawns"][to["spawn"]]["room"] == r}
        all_, todo = set(), [starts[0]]
        while todo:
            s = todo.pop()
            got = w.reach(r, s)
            todo += [hops[c] for c in got if c in hops and hops[c] not in all_ and hops[c] not in todo]
            all_ |= got
        lost = [c for c in starts if c not in all_]
        self.assertEqual(lost, [], f"{a['id']} {scene['name']} {r}: ways not reached from {starts[0]}")
        self.assertEqual([c for c in exits if c not in all_], [], f"{r}: exits not reached")
        puts = w.rooms[r].get("put", [])
        ringed = set().union(*(w.takes(p) for p in puts if "gone_on" in p)) if any("gone_on" in p for p in puts) else ()
        put_out = set().union(*(w.reach(r, s, rings=False) for s in starts)) if ringed else all_
        for p in puts:
            c, what = w.cell(r, p), f"{r}: a {p.get('prop', p['kind'])}"
            if "pos" in p or "raise" in p or p.get("prop") in HANG or p.get("on") == "wall":
                self.assertIn(c, w.grids[r].cells, what)
                continue
            got = put_out if c in ringed else all_
            if p["kind"] in SOLID or p.get("solid"):
                beside = {(c[0] + i, c[1] + j) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))}
                self.assertTrue(p.get("lit") == "lit" or beside & got, f"{what} at {c} not reached")
            elif p.get("prop") not in STAND:
                self.assertIn(c, got, f"{what} not reached")
            if p.get("prop") in HURT:
                self.assertGreater(min(max(abs(c[0] - i), abs(c[1] - j)) for i, j in starts), 2, f"{what} by a way in")
        out = set()
        for c in starts:
            out |= w.reach(r, c, back=True)
        for c in list(exits) + [w.cell(r, p) for p in puts if p["kind"] == "boss" and "warp" in p.get("reward", {})]:
            out |= w.reach(r, c, back=True)  # (a big boss's blue warp is a way out of his room)
        trap = sorted(all_ - out - set(exits))
        self.assertEqual(trap, [], f"{a['id']} {scene['name']} {r}: no way back out")
        self.assertTrue(lands <= all_)
        for d in scene["doors"]:  # (z_en_holl.c: an open way changes rooms by where Link is, 200 off it)
            for c in lands if d["kind"] == "hall" and r in d["rooms"] else ():
                x, z = (w.rooms[r]["at"][k] + 60 * c[k] + 30 for k in (0, 1))
                self.assertGreater(max(abs(x - d["at"][0]), abs(z - d["at"][1])), 200,
                                   f"{a['id']} {r}: a stair by an open way")

    def test_every_guard_walks_its_beat(self):
        beats = 0
        for a in self.made.values():
            for scene in a["project"]["scenes"]:
                w = Walk(scene)
                for name, r in w.rooms.items():
                    for p in r.get("put", []):
                        if "path" in p and p.get("prop", "dog") == "dog":
                            beats += 1
                            points = [p["cell"], *p["path"], *([p["cell"]] if p.get("round") else [])]
                            for m, n in zip(points, points[1:]):
                                with self.subTest(temple=a["id"], room=name, guard=p["cell"], way=(m, n)):
                                    self.assertNotEqual(m, n)
                                    self.straight(w, name, m, n)
        self.assertGreater(beats, 3)

    def straight(self, w, name, m, n):
        """Floor, with no more than a step from cell to cell, all along the straight line between two cells' middles"""
        steps, was = 8 * max(abs(n[0] - m[0]), abs(n[1] - m[1])), tuple(m)
        for k in range(1, steps + 1):
            c = tuple(math.floor(m[i] + 0.5 + (n[i] - m[i]) * k / steps) for i in (0, 1))
            if c != was:
                self.assertIn(c, w.grids[name].cells)
                self.assertTrue(w.step(name, was, c) and w.step(name, c, was), f"{was} to {c}")
                was = c

    def test_what_rolls_has_a_floor_and_what_carries_link_has_none_in_its_way(self):
        seen = Counter()
        for a in self.made.values():
            for scene in a["project"]["scenes"]:
                w = Walk(scene)
                for name, r in w.rooms.items():
                    for p in r.get("put", []):
                        if p["kind"] == "prop" and "path" in p and p["prop"] != "dog":
                            seen[p["prop"]] += 1
                            with self.subTest(temple=a["id"], room=name, prop=p["prop"], at=p.get("cell") or p["pos"]):
                                self.along(w, name, p)
        self.assertGreater(seen["boulder"] + seen["blade_trap"], 3)

    def along(self, w, name, p):
        """A way over the squares of one floor, or through the air: over a pit or a pool, or Link's head"""
        points = [p.get("cell") or p["pos"], *p["path"]] + ([p.get("cell") or p["pos"]] if p.get("round") else [])
        grid = w.grids[name].cells
        first = grid[w.cell(name, points[0])]
        for m, n in zip(points, points[1:]):
            self.assertNotEqual(m, n)
            a, b = w.cell(name, m), w.cell(name, n)
            for k in range(steps := 8 * max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1) + 1):
                c = tuple(math.floor(a[i] + 0.5 + (b[i] - a[i]) * k / steps) for i in (0, 1))
                g = grid[c]
                if p["prop"] in ("boulder", "blade_trap"):
                    self.assertEqual((g.kind, g.y, g.water), ("floor", first.y, None))
                elif p["prop"] == "boat":
                    self.assertIsNotNone(g.water)
                elif p["prop"] in ("spiked_log", "spiked_post"):
                    self.assertNotEqual(g.kind, "pit")
                    self.assertGreaterEqual(min(m[1], n[1]), w.top(name, c) - 15)
                elif g.kind != "pit":
                    self.assertGreaterEqual(min(m[1], n[1]), g.water if g.water is not None else w.top(name, c) + UNDER)

    def test_what_hangs_is_over_links_head(self):
        for a in self.made.values():
            for scene in a["project"]["scenes"]:
                w = Walk(scene)
                for name, r in w.rooms.items():
                    top = r.get("floor", 0) + r["height"]
                    for p in r.get("put", []):
                        if HANG.get(p.get("prop")) and w.grids[name].cells[w.cell(name, p)].kind != "pit":
                            self.assertGreaterEqual(top - HANG[p["prop"]] - w.top(name, w.cell(name, p)), UNDER,
                                                    (a["id"], name, p))

    def test_the_games_own_things_are_there_again(self):
        for id, a in self.made.items():
            got = Counter(p["prop"] for s in a["project"]["scenes"] for r in s["rooms"] for p in r.get("put", [])
                          if p["kind"] == "prop")
            with self.subTest(temple=id):
                self.assertEqual({k: n for k, n in AGAIN.get(id, {}).items() if got[k] < n}, {}, dict(got))

    def test_each_has_its_own_bosses(self):
        for id, a in self.made.items():
            got = [p.get("fight") or p["look"] for s in a["project"]["scenes"] for r in s["rooms"]
                   for p in r.get("put", []) if p["kind"] == "boss"]
            with self.subTest(temple=id):
                self.assertEqual(sorted(got), sorted(BOSSES.get(id, [])))
                self.assertLessEqual({name for name in got if name not in fights.FIGHTS}, MADE)

    def test_a_big_bosss_room_is_the_games_own(self):
        """Its floor again at the game's own place, and as high, wherever the game has one"""
        for id, a in self.made.items():
            plan = T.TEMPLES[id]
            if "fight" not in plan:
                continue
            row = fights.FIGHTS[plan["fight"]]
            scene, room = next((s, r) for s in a["project"]["scenes"] for r in s["rooms"] if r["name"] == "lair")
            boss = next(p for p in room["put"] if p["kind"] == "boss")
            east, south = boss["pos"][0] - row["at"][0], boss["pos"][2] - row["at"][2]
            reads = T.read_rooms(self.S, self.rt, plan, plan["lair"])
            read = reads[-1] if self.GAME == "oot" else \
                next(r for r in reads if any(a["actor"] == row["actor"] for a in r["actors"]))
            ground = lairs.Ground(read, row)
            grid, step = Walk(scene).grids["lair"], 100
            spots = range(-9000, 9001, step)
            there = {}
            for f in ground.faces:
                for i, j, y in lairs.over(f, spots, spots):
                    if not lairs.steep(f):
                        there[(spots[i], spots[j])] = max(y, there.get((spots[i], spots[j]), -1e9))
            has = {(x, z): grid.cells[c] for x, z in there if (c := grid.find(x + east, z + south)) in grid.cells}
            near = [k for k, c in has.items() if abs(c.height(k[0] + east, k[1] + south) - there[k]) <= HOP]
            much, high = FLOORS.get(plan["fight"], (1, 0.97))
            with self.subTest(temple=id):
                self.assertGreaterEqual(len(has), 0.97 * much * len(there))
                self.assertGreaterEqual(len(near), high * len(has))
                self.assertGreaterEqual(room["height"], row["tall"])

    def test_a_big_bosss_room_goes_into_any_project(self):
        """The editor's "bring in his own room": the one its dungeon has, and nothing to say of it there"""
        for id, a in self.made.items():
            name = T.TEMPLES[id].get("fight")
            if name is None:
                continue
            got = T.own_room(self.S, name)
            (room,), (put,) = got["scene"]["rooms"], [p for p in got["scene"]["rooms"][0]["put"] if p["kind"] == "boss"]
            with self.subTest(fight=name):
                self.assertEqual(got["name"], fights.FIGHTS[name]["name"])
                there = next(r for s in a["project"]["scenes"] for r in s["rooms"] if r["name"] == "lair")
                self.assertEqual(room["cells"], there["cells"])
                put["reward"] = {"flag": "beaten", "warp": "back"}
                c = makerkit.check({"format": a["project"]["format"], "name": "Any", "flags": ["beaten"],
                                    "start": {"scene": "lair", "spawn": 0}, "scenes": [got["scene"]]}, self.rt,
                                   oot=Path(self.OOT).read_bytes() if self.OOT else None)
                self.assertEqual([d["message"] for d in c["diagnostics"] if d["level"] != "info" and
                                  d["code"] not in NEAR], [])
        with self.assertRaises(makerkit.MakerError):
            T.own_room(self.S, "wart")

    def test_link_has_what_he_would_there(self):
        self.assertEqual(sorted(temple_links.LINKS), sorted(T.TEMPLES))
        for id, a in self.made.items():
            self.assertEqual(a["project"]["link"], temple_links.LINKS[id])

    def test_every_gate_is_opened_by_one_link(self):
        for a in self.made.values():
            for scene in a["project"]["scenes"]:
                w = Walk(scene)
                for name, r in w.rooms.items():
                    gates = w.gates(name)
                    if gates:
                        with self.subTest(temple=a["id"], room=name):
                            self.gates(w, name, r, gates)

    def gates(self, w, name, r, gates):
        start = next((tuple(c) for _, es in w.ways() for n, c in es if n == name), None) or \
            next(w.cell(name, s) for s in w.scene["spawns"] if s["room"] == name)
        flags, was = set(), None
        while flags != was:
            was, seen = set(flags), w.reach(name, start, shut=[c for c, flag in gates.items() if flag not in flags])
            foes = [(p["cell"], tuple(p["cell"]) in seen) for p in r["put"] if p["kind"] in FOES]
            for p in r["put"]:
                if p["kind"] == "switch" and tuple(p["cell"]) in seen:
                    flags.add(p["flag"])
                area = (p.get("when") or {}).get("beaten")
                if area:
                    x0, z0 = (area[k] / 60 - r["at"][k] / 60 for k in (0, 1))
                    x1, z1 = (area[k + 2] / 60 - r["at"][k] / 60 for k in (0, 1))
                    self.assertTrue(any(x0 <= i < x1 and z0 <= j < z1 for (i, j), _ in foes))
                    if all(there for (i, j), there in foes if x0 <= i < x1 and z0 <= j < z1):
                        flags.add(p["then"]["set"]["switch"])
        self.assertEqual({flag for flag in gates.values() if flag not in flags}, set())

    def test_every_one_can_be_finished(self):
        for a in self.made.values():
            with self.subTest(temple=a["id"]):
                self.play(a["project"])

    def play(self, project):
        """Every order of the small keys: each comes to all the rooms of all its scenes, or to a door it still has a key
        for (a scene counts its own, and has its own switch flags)"""
        rooms_ = {(s["name"], r["name"]): r for s in project["scenes"] for r in s["rooms"]}
        spawns = {s["name"]: s["spawns"] for s in project["scenes"]}
        doors = [(s["name"], d) for s in project["scenes"] for d in s["doors"]]
        links = [(at, (b["exit"]["scene"], spawns[b["exit"]["scene"]][b["exit"]["spawn"]]["room"]))
                 for at, r in rooms_.items() for b in r["legend"].values()
                 if isinstance(b, dict) and isinstance(b.get("exit"), dict) and b["exit"].get("scene") in spawns]
        first = project["scenes"][0]["name"]
        todo, done = [frozenset()], set()
        while todo:
            opened = todo.pop()
            if opened in done:
                continue
            done.add(opened)
            seen, flags, boss = {(first, spawns[first][0]["room"])}, set(), set()
            size = None
            while size != (len(seen), len(flags)):
                size = (len(seen), len(flags))
                keys, closed = {}, []
                for at in list(seen):
                    scene, puts = at[0], rooms_[at].get("put", [])
                    beaten = any(p["kind"] in FOES for p in puts)
                    rings = {tuple(p["cell"]): (scene, p["gone_on"]["switch"]) for p in puts if "gone_on" in p}
                    for p in puts:
                        there = p.get("appear")
                        if p["kind"] == "chest" and rings.get(tuple(p["cell"])) in {None, *flags} and (
                                there is None or there == "cleared" and beaten or
                                isinstance(there, dict) and (scene, there["switch"]) in flags):
                            keys[scene] = keys.get(scene, 0) + (p["item"] == "GI_KEY_SMALL")
                            if p["item"] == "GI_KEY_BOSS":
                                boss.add(scene)
                        elif p["kind"] == "switch" or p["kind"] == "torch" and p.get("lit") == "sets_switch":
                            flags.add((scene, p["flag"]))
                        elif p["kind"] in ("thing", "creature") and isinstance(p.get("flag"), dict):
                            flags.add((scene, p["flag"]["switch"]))
                        elif p["kind"] == "event" and (beaten or "cleared" not in p.get("when", {})) and \
                                all((scene, f["switch"]) in flags for f in p.get("when", {}).get("flags", [])):
                            flags.add((scene, p["then"]["set"]["switch"]))
                seen |= {y for x, y in links if x in seen}
                for k, (scene, d) in enumerate(doors):
                    x, y = ((scene, r) for r in d["rooms"])
                    if (x in seen) == (y in seen):
                        continue
                    lock = d.get("lock")
                    if d["kind"] == "boss":
                        go = scene in boss and y in seen
                    elif isinstance(lock, dict) and "key" in lock:
                        go = k in opened
                        if not go:
                            closed.append(k)
                    elif isinstance(lock, dict):
                        go = (scene, lock["switch"]) in flags or x in seen
                    elif lock == "clear":
                        go = x in seen or any(p["kind"] in FOES for p in rooms_[y].get("put", []))
                    else:
                        go = True
                    if go:
                        seen |= {x, y}
            if closed:
                for scene in {doors[k][0] for k in closed}:
                    self.assertGreater(keys.get(scene, 0), sum(doors[k][0] == scene for k in opened),
                                       f"{scene}: no key left at doors {closed}, {sorted(opened)} opened")
                todo += [opened | {k} for k in closed]
            else:
                self.assertEqual(set(rooms_) - seen, set(), "rooms never reached")
                for at in seen:
                    for p in rooms_[at].get("put", []):
                        if p["kind"] == "chest" and isinstance(p.get("appear"), dict):
                            self.assertIn((at[0], p["appear"]["switch"]), flags, f"{at}: a chest that never appears")
                        if "gone_on" in p:
                            self.assertIn((at[0], p["gone_on"]["switch"]), flags, f"{at}: a ring of fire never put out")
        lairs = [r for (_, name), r in rooms_.items() if name == "lair"]
        self.assertTrue(all(any(p["kind"] == "boss" for p in r["put"]) for r in lairs))


@unittest.skipUnless(_rom() and Path(os.environ.get("MOD_OOT_ROM") or "-").exists(),
                     "needs your ROMs (MAKER_ROM, and MOD_OOT_ROM: Ocarina of Time US 1.0) and a runtime (maker/out)")
class OcarinasTemples(Temples):
    GAME, OOT = "oot", os.environ.get("MOD_OOT_ROM")
    IDS = ["bottomwell", "dampesgrave", "dekutree", "dodongos", "escape", "fire", "forest", "ganons", "gerudotraining",
           "hideout", "icecavern", "jabujabu", "royaltomb", "shadow", "spirit", "water"]

    def test_none_without_its_rom(self):
        with self.assertRaises(MakerError) as e:
            T.temple(SimpleNamespace(manifest=self.rt, plain=self.S.plain, oot=None), "forest")
        self.assertEqual(e.exception.code, "oot-none")


if __name__ == "__main__":
    unittest.main()
