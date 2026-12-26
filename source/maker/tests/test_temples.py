"""
The game's temples built again of the maker's own parts (maker/README.md, "The game's temples"; makerkit/temple.py).
Without a ROM: a made-up floor walked, cut, flooded, given pits and slopes. With your ROM (MAKER_ROM: Majora's Mask US
1.0) and a runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json): every temple made, checked by makerkit with
nothing to warn of, held to the schema, and walked on the kit's own grid by this file's rules, not temple.py's: every
door, stair, chest and switch reached from every way in, nowhere to fall and never come back from, every guard's beat
walked, every gate opened by one Link, and the whole of it played to its end with the keys and switches it finds,
whatever door the small keys are spent on. With MOD_OOT_ROM (Ocarina of Time US 1.0) too, that game's as well.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import json
import math
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

import makerkit  # noqa: E402
from makerkit import temple as T  # noqa: E402
from makerkit import oot, rooms  # noqa: E402
from makerkit.base import MakerError  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402

HOP = 49         # Link climbs onto a step this high, holding the stick (his ledge step)
OUT_OF_WATER = 14
SOLID = ("chest", "crate", "torch", "block")
MS = 8000        # A temple's making, in CPython (about 1 to 3 s)
# What the meter may say of a temple as big as a project can be: near what there's room for, and still in it
NEAR = ("meter.rooms", "meter.spawns", "meter.exits", "meter.scenes", "meter.objects", "meter.collision_nodes")
FOES = ("enemy", "creature", "boss")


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

    def blocked(self, name):
        """The cells with something solid on them for good (not a gate, that a switch opens, nor a block that's pushed)"""
        return {tuple(p["cell"]) for p in self.rooms[name].get("put", []) if p["kind"] in SOLID and not
                (p["kind"] == "block" and self.gates(name)) or p.get("solid") and "moves_on" not in p}

    def gates(self, name):
        return {tuple(p["cell"]): p["moves_on"]["switch"] for p in self.rooms[name].get("put", []) if "moves_on" in p}

    def exits(self, name):
        r = self.rooms[name]
        return {(i, j): r["legend"][ch]["exit"] for j, row in enumerate(r["cells"]) for i, ch in enumerate(row)
                if ch != "." and isinstance(r["legend"][ch], dict) and "exit" in r["legend"][ch]}

    def step(self, name, a, b):
        """Whether Link gets from cell a to b, next to it: up a step, down any drop, into water, out where it's low"""
        g = self.grids[name]
        ca, cb = g.cells[a], g.cells.get(b)
        if cb is None or cb.kind == "pit":
            return False
        (ax0, az0, ax1, az1), (bx0, bz0, bx1, bz1) = g.box(*a), g.box(*b)
        x = (max(ax0, bx0) + min(ax1, bx1)) / 2
        z = (max(az0, bz0) + min(az1, bz1)) / 2
        ya = ca.water if ca.water is not None else ca.height(x, z)
        yb = cb.water if cb.water is not None else cb.height(x, z)
        return yb - ya <= (OUT_OF_WATER if ca.water is not None and cb.water is None else HOP)

    def reach(self, name, start, back=False, shut=()):
        """The cells Link gets to from one (`back`: gets to it from; `shut`: past none of these); the last cell may be
        an exit's"""
        blocked, exits = self.blocked(name) | set(shut), self.exits(name)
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

    def test_every_room_is_walked_and_none_is_a_trap(self):
        for a in self.made.values():
            for scene in a["project"]["scenes"]:
                w = Walk(scene)
                ends = {}
                for _, es in w.ways():
                    for r, c in es:
                        ends.setdefault(r, []).append(c)
                for s in scene["spawns"]:
                    ends.setdefault(s["room"], []).append(tuple(s["cell"]))
                # (rooms of two parts joined by a stair of their own: each part on its own ends)
                for r, starts in ends.items():
                    with self.subTest(temple=a["id"], scene=scene["name"], room=r):
                        self.walk(a, scene, w, ends, r)

    def walk(self, a, scene, w, ends, r):
        starts = ends[r]
        exits = w.exits(r)
        lands = {tuple(s["cell"]) for s in scene["spawns"] if s["room"] == r}
        hops = {c: tuple(scene["spawns"][to["spawn"]]["cell"]) for c, to in exits.items()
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
        for p in w.rooms[r].get("put", []):
            c = tuple(p["cell"])
            if p["kind"] in SOLID or p.get("solid"):
                beside = [(c[0] + i, c[1] + j) for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1))]
                self.assertTrue(any(n in all_ for n in beside), f"{r}: a {p['kind']} at {c} not reached")
            else:
                self.assertIn(c, all_, f"{r}: a {p['kind']} not reached")
        out = set()
        for c in starts:
            out |= w.reach(r, c, back=True)
        for c in exits:
            out |= w.reach(r, c, back=True)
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
                        if "path" in p:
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
            next(tuple(s["cell"]) for s in w.scene["spawns"] if s["room"] == name)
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
                    for p in puts:
                        there = p.get("appear")
                        if p["kind"] == "chest" and (there is None or there == "cleared" and beaten or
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
