"""
The game's own fights (maker/README.md, "The boss"; makerkit/fights.py, moved.py, parts/boss.py's put_fight): each of
the list is the game's by the runtime's names, and written into a room of a project; a fight of a set place has its
scene written moved over, everything in it with it; and what a check says of a room, a scene and a Link that don't suit
one. With a runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json), and with your Ocarina ROM (MOD_OOT_ROM: US
1.0) that game's own bosses too. How each is fought is played: maker/test.sh.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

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
from makerkit import fighters, fights, moved, oot_actors, ootroom, rooms, schema  # noqa: E402
from makerkit.parts import boss, link  # noqa: E402

OOT = Path(os.environ.get("MOD_OOT_ROM") or "-")
OOT = OOT.read_bytes() if OOT.exists() else None
FIGHTS = fights.FIGHTS
OURS = {name: row for name, row in FIGHTS.items() if "actor" in row}  # (Majora's Mask's)
WITH = FIGHTS if OOT else OURS  # (what can be written here)


def runtime():
    path = os.environ.get("MAKER_RUNTIME") or str(MAKER / "out/runtime.json")
    rt = makerkit.Runtime(json.loads(Path(path).read_text())) if Path(path).exists() else None
    return rt if rt is not None and rt.has("MOD_MAKER_TABLE_FIGHTS") else None


def arena(name="arena", at=(0, 0), side=12, cell=100, height=800, put=(), **more):
    """A plain square room"""
    return {"name": name, "at": list(at), "cell": cell, "height": height, "cells": ["a" * side] * side,
            "legend": {"a": 0}, "put": list(put), **more}


def fight(name, cell=(6, 6), **more):
    return dict({"kind": "boss", "fight": name, "cell": list(cell), "reward": {"flag": "beaten"}}, **more)


def project(*scenes, **more):
    """A project of these scenes, each a list of rooms or a whole scene"""
    out = []
    for k, scene in enumerate(scenes):
        scene = scene if isinstance(scene, dict) else {"rooms": scene}
        first = scene["rooms"][0]["name"]
        out.append(dict({"name": f"s{k}", "spawns": [{"room": first, "cell": [1, 1], "yaw": 0, "mode": "stand"}]}, **scene))
    return dict({"format": "maker-2", "name": "Fights", "flags": ["beaten"], "scenes": out,
                 "start": {"scene": "s0", "spawn": 0}}, **more)


def room_of(name):
    """A plain room big enough for a fight, it in the middle (of a pool, when it lives in one)"""
    row = FIGHTS[name]
    cell = 100 if row["reach"] < 2000 else 400
    side = 2 * math.ceil(row["reach"] * (1.1 if cell == 100 else 1.3) / cell) + 1
    room = arena(side=side, cell=cell, height=row["tall"] + 50, put=[fight(name, (side // 2, side // 2))])
    if "pool" in row:
        wet = range(side // 2 - 2, side // 2 + 3)
        room["legend"]["p"] = {"floor": -100, "water": -10}
        room["cells"] = ["".join("p" if x in wet and z in wet else "a" for x in range(side)) for z in range(side)]
    return room


class OnItsOwn(unittest.TestCase):
    """The list, without a runtime"""

    def test_a_row_says_all_it_must(self):
        for name, row in FIGHTS.items():
            for key in ("name", "about", "group", "look", "end", "reach", "tall",
                        *(("actor", "objects") if name in OURS else ("ocarina", "scene", "songs", "at"))):
                self.assertIn(key, row, name)
            self.assertIn(row["look"], fighters.FIGHTERS, name)
            self.assertIn(row["group"], fights.GROUPS, name)
            self.assertIn(row["end"], fights.ENDS, name)
            if fights.fixed(row):
                self.assertEqual((len(row["at"]), len(row["heart"]), len(row["warp"])), (5, 3, 3), name)
            would_do = set(link.THING) | {"mirror_shield", "fire", "ice", "light"}
            self.assertLessEqual({n for some in row.get("needs", ()) for n in some}, would_do, name)
            self.assertLessEqual(set(row.get("helps", ())), set(link.THING), name)

    def test_ocarinas_are_in_its_lists(self):
        for name, row in FIGHTS.items():
            if name in OURS:
                continue
            self.assertTrue(name.startswith("oot_"), name)
            for actor in (row["ocarina"], *(h[0] for key in ("helpers", "after") for h in row.get(key, ()))):
                self.assertIn(actor, oot_actors.catalog()["actors"], name)
            self.assertIn(row["scene"], ootroom.DUNGEONS, name)

    def test_a_ring_of_walls_goes_all_the_way_round(self):
        # (each wall ends where another begins, but for the four straight sides, and each faces the ring)
        walls = FIGHTS["goht"]["walls"]
        ends = [p for a, b, _ in walls for p in (a, b)]
        self.assertEqual(sum(ends.count(p) == 1 for p in set(ends)), 16)
        for (x0, z0), (x1, z1), (nx, nz) in walls:
            x, z = (x0 + x1) / 2, (z0 + z1) / 2
            self.assertAlmostEqual(math.hypot(nx, nz), 1)
            self.assertEqual((nx * x + nz * z) > 0, math.hypot(x, z) < 1600)  # (the inner walls out, the outer in)

    def test_a_scene_moved_and_moved_back_is_as_it_was(self):
        scene = json.loads((MAKER / "projects/keys.json").read_text())["scenes"][0]
        there = moved.scene_moved(scene, (130, -40, 2500))
        self.assertNotEqual(there, scene)
        back = moved.scene_moved(there, (-130, 40, -2500))
        for r in back["rooms"]:  # (a room on the ground says so once it has moved)
            if r.get("floor") == 0:
                del r["floor"]
        was = copy.deepcopy(scene)
        for r in was["rooms"]:
            if r.get("floor") == 0:
                del r["floor"]
        self.assertEqual(json.loads(json.dumps(back)), was)

    def test_everything_in_a_scene_moves_with_it(self):
        thing = {"kind": "thing", "pos": [10, 20, 30], "path": [[1, 2], [4, 5, 6]],
                 "when": {"inside": [0, 0, 10, 10]}, "look": {"at": [7, 8, 9], "seconds": 2},
                 "hours": [{"at": [1, 1, 1], "walk": [[2, 2, 2]]}]}
        scene = {"rooms": [arena(put=[thing], exits=[{"box": [0, 0, 60, 60], "to": "back"}],
                                 pieces=[{"piece": "pillar", "at": [50, 60]}, {"piece": "pillar", "cell": [2, 2]}])],
                 "spawns": [{"room": "arena", "pos": [5, 6, 7]}], "doors": [{"at": [100, 200]}]}
        got = moved.scene_moved(scene, (100, 10, 1000))
        r = got["rooms"][0]
        self.assertEqual((r["at"], r["floor"]), ([100, 1000], 10))
        self.assertEqual(r["exits"][0]["box"], [100, 1000, 160, 1060])
        self.assertEqual(r["pieces"], [{"piece": "pillar", "at": [150, 1060]}, {"piece": "pillar", "cell": [2, 2]}])
        self.assertEqual(r["put"][0], {
            "kind": "thing", "pos": [110, 30, 1030], "path": [[1, 2], [104, 15, 1006]],
            "when": {"inside": [100, 1000, 110, 1010]}, "look": {"at": [107, 18, 1009], "seconds": 2},
            "hours": [{"at": [101, 11, 1001], "walk": [[102, 12, 1002]]}]})
        self.assertEqual(got["spawns"][0]["pos"], [105, 16, 1007])
        self.assertEqual(got["doors"][0]["at"], [200, 1200])
        film = {"tracks": [{"clips": [{"eye": [0, 0, 0], "look": [1, 1, 1], "pictures": [
            {"dolls": {"link": {"pos": [3, 3, 3]}}}]}]}]}
        clip = moved.film_moved(film, (100, 10, 1000))["tracks"][0]["clips"][0]
        self.assertEqual((clip["eye"], clip["look"]), ([100, 10, 1000], [101, 11, 1001]))
        self.assertEqual(clip["pictures"][0]["dolls"]["link"]["pos"], [103, 13, 1003])


@unittest.skipIf(runtime() is None, "no manifest of a runtime with the game's own fights (MAKER_RUNTIME, or "
                                    "maker/out/runtime.json)")
class Written(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.rt = runtime()

    def check(self, p):
        got = makerkit.check(p, self.rt, oot=OOT)
        said = [(d["level"], d["code"], d["path"]) for d in got["diagnostics"] if not d["code"].startswith("meter")]
        return got["context"], said

    def record(self, ctx, n=0):
        rec = ctx.tables[self.rt.value("MOD_MAKER_TABLE_FIGHTS")][1][n]
        keys = ("actor", "params", "end", "flags", "seen", "seen_too", "scene", "warp", "helpers", "helper", "warp_to")
        out = dict(zip(keys, struct.unpack_from(">hHBBBBhBBHH", rec)))
        out["refuse"], out["lights"] = struct.unpack_from(">II", rec, 0x18)
        out["heart"], out["blue"] = struct.unpack_from(">3h", rec, 0x20), struct.unpack_from(">3h", rec, 0x26)
        out["turn"], = struct.unpack_from(">h", rec, 0x2C)
        self.assertEqual(len(rec), self.rt.value("sizeof(ModMakerGameFightRec)"))
        return out

    def test_each_is_the_runtimes(self):
        for name, row in OURS.items():
            self.rt.actor(row["actor"])
            for o in row["objects"]:
                self.rt.object(o)
            for actor, _, _, _, o in row.get("helpers", ()):
                self.rt.actor(actor), self.rt.object(o)
            for value in row.get("seen", []) + [fights.ENDS[row["end"]]]:
                self.rt.value(value)
            if "scene" in row:
                self.assertGreater(self.rt.scene_id(row["scene"]), 0, name)
            if row.get("sky"):
                self.assertIn("scene", row, name)

    def test_each_is_written_where_the_game_has_it(self):
        for name, row in WITH.items():
            p = project([room_of(name)])
            self.assertEqual(schema.validate(p), [], name)
            ctx, said = self.check(p)
            self.assertEqual([s for s in said if s[0] == "error"], [], name)
            rec = self.record(ctx)
            self.assertEqual(rec["actor"], self.rt.actor(row.get("actor", "ACTOR_MAKER_OCARINA_0")), name)
            if "variants" not in row:
                self.assertEqual(rec["params"], fights.params(row), name)
            things = {(h[0], h[2]) for key in ("helpers", "after") for h in row.get(key, ())}
            self.assertEqual(rec["helpers"], len(things) + (4 if "stands" in row else 0), name)
            keeper, = [place for place in ctx.scenes["s0"].rooms[0].places if place.actor == "ACTOR_BOSS_MAKER_GAME"]
            self.assertEqual(len(keeper.cs), len(fights.chain(row)), name)
            if fights.fixed(row):
                x, y, z, _, yaw = row["at"]
                self.assertEqual((keeper.pos, keeper.rot[1]), ((x, y, z), yaw), name)
                self.assertEqual((rec["heart"], rec["blue"]), (row["heart"], row["warp"]), name)
            else:
                self.assertEqual(rec["heart"], tuple(int(v) for v in keeper.pos), name)
                self.assertNotEqual(rec["blue"], rec["heart"], name)

    def test_a_fight_moves_its_scene_and_only_that(self):
        here = [arena("arena", (-600, -600), 16, put=[fight("odolwa", (8, 8))]), arena("hall", (1000, -600))]
        p = project({"rooms": here, "doors": [{"kind": "door", "rooms": ["arena", "hall"], "at": 0}]},
                    [arena("other", put=[fight("gomess")])])
        ctx, said = self.check(p)
        self.assertEqual([s for s in said if s[0] == "error"], [])
        self.assertEqual({n: m.by for n, m in ctx.moves.items()}, {0: (-250, 0, -250)})
        hall = ctx.scenes["s0"].rooms[1]
        self.assertEqual((min(v[0] for v in _spots(hall)), min(v[2] for v in _spots(hall))), (750, -850))
        self.assertEqual(ctx.scenes_seen[1].by, (0, 0, 0))

    def test_a_place_for_one_only(self):
        both = [arena("a", put=[fight("odolwa")]), arena("b", (3000, 0), put=[fight("majora")])]
        _, said = self.check(project(both))
        self.assertIn(("error", "fight-places", "/scenes/0/rooms/1/put/0/fight"), said)
        _, said = self.check(project([both[0]], [both[1]]))
        self.assertEqual([s for s in said if s[0] == "error"], [])

    def test_a_room_for_one_only(self):
        own = {"kind": "boss", "cell": [2, 2], "phases": [{"cards": [{"kind": "charge"}]}], "reward": {"flag": "beaten"}}
        for put, bad in (([fight("wart"), own], True), ([own, fight("wart")], True), ([own, dict(own, cell=[9, 9])], False)):
            _, said = self.check(project([arena(put=put)]))
            self.assertEqual([s[1] for s in said if s[0] == "error"], ["fight-alone"] if bad else [])

    def test_what_isnt_its_own_is_refused(self):
        for more, code, key in (({"health": 9}, "fight-own", "health"), ({"stands": [[1, 1]] * 4}, "fight-own", "stands"),
                                ({"variant": "green"}, "fight-own", "variant"), ({"lost": "back"}, "fight-own", "lost")):
            _, said = self.check(project([arena(put=[fight("gomess", **more)])]))
            self.assertIn(("error", code, f"/scenes/0/rooms/0/put/0/{key}"), said)
        _, said = self.check(project([arena(put=[fight("nobody")])]))
        self.assertIn("/scenes/0/rooms/0/put/0/fight", [s[2] for s in said if s[0] == "error"])

    def test_each_kind_of_one(self):
        for name, row in FIGHTS.items():
            for kind, (label, its) in row.get("variants", {}).items():
                ctx, said = self.check(project([arena(put=[fight(name, variant=kind)])]))
                self.assertEqual([s for s in said if s[0] == "error"], [])
                rec = self.record(ctx)
                self.assertTrue(label)
                self.assertEqual((rec["turn"], rec["params"]), (its.get("turn", 0), its.get("params", row.get("params"))))
            first = self.record(self.check(project([arena(put=[fight(name)])]))[0]) if row.get("variants") else None
            for kind in list(row.get("variants", {}))[:1]:
                again = self.record(self.check(project([arena(put=[fight(name, variant=kind)])]))[0])
                self.assertEqual(first, again, name)
        _, said = self.check(project([arena(put=[fight("pirate", variant="fire")])]))
        self.assertIn("/scenes/0/rooms/0/put/0/variant", [s[2] for s in said if s[0] == "error"])

    def test_where_a_pirate_leader_sends_link(self):
        ctx, said = self.check(project([arena(put=[fight("pirate")])]))
        self.assertEqual([s for s in said if s[0] == "error"], [])
        self.assertEqual(ctx.scenes["s0"].exits[self.record(ctx)["params"] & 0x3F], "ENTRANCE(MOD_MAKER_0, 0)")
        way = {"game": "SOUTH_CLOCK_TOWN", "spawn": 2}
        ctx, _ = self.check(project([arena(put=[fight("pirate", lost=way)], exits=[{"box": [0, 0, 100, 100], "to": "back"}])]))
        self.assertIn("SOUTH_CLOCK_TOWN, 2", ctx.scenes["s0"].exits[self.record(ctx)["params"] & 0x3F])

    def test_a_wizrobes_stands(self):
        spots = [[2, 2], [9, 2], [2, 9], [9, 9], [6, 2]]
        ctx, said = self.check(project([arena(put=[fight("wizrobe", stands=spots)])]))
        self.assertEqual([s for s in said if s[0] == "error"], [])
        rows = ctx.tables[self.rt.value("MOD_MAKER_TABLE_HELPERS")][1]
        self.assertEqual([struct.unpack_from(">3h", r, 4) for r in rows], [(c * 100 + 50, 0, r * 100 + 50) for c, r in spots])
        _, said = self.check(project([arena(side=4, put=[fight("wizrobe", (1, 1))])]))
        self.assertIn(("error", "fight-room", "/scenes/0/rooms/0/put/0/cell"), said)
        # Beside a wall, his own stands say where he goes; with none, he's told his room is too narrow
        beside = [arena(side=12, put=[fight("wizrobe", (6, 0), stands=spots)])]
        self.assertEqual([s[1] for s in self.check(project(beside))[1]], [])

    def test_what_doesnt_suit_it_is_said(self):
        def codes(p):
            return {s[1] for s in self.check(p)[1]}
        self.assertEqual(codes(project([room_of("odolwa")])), set())
        self.assertEqual(codes(project([dict(room_of("odolwa"), height=400)])), {"fight-low"})
        self.assertEqual(codes(project([arena(put=[fight("odolwa")])])), {"fight-narrow"})
        self.assertEqual(codes(project([room_of("gyorg")])), {"fight-shape"})
        if OOT:
            dry = dict(room_of("oot_morpha"), cells=["a" * 15] * 15)
            self.assertIn("fight-pool", codes(project([dry])))
        self.assertEqual(codes(project([room_of("twinmold")])), {"fight-sky"})
        self.assertEqual(codes(project({"rooms": [room_of("twinmold")], "kind": "normal", "outdoor": True})), set())

    def test_what_link_needs_is_said(self):
        def missing(p):
            return [s[1] for s in self.check(p)[1]].count("fight-needs")
        lair = room_of("gekko_jelly")
        self.assertEqual(missing(project([lair])), 0)  # (from the game: he comes with what he has)
        self.assertEqual(missing(project([lair], begin="dungeon")), 2)
        self.assertEqual(missing(project([lair], begin="dungeon", link={"has": ["bow", "ice_arrow"]})), 0)
        chests = [{"kind": "chest", "item": gi, "flag": n, "cell": [1 + n, 0], "yaw": 0}
                  for n, gi in enumerate(("GI_QUIVER_30", "GI_ARROW_ICE"))]
        self.assertEqual(missing(project([dict(lair, put=lair["put"] + chests)], begin="town")), 0)
        rod = {"id": "rod", "name": "Ice Rod", "use": "shot", "element": "ice"}
        self.assertEqual(missing(project([lair], begin="dungeon", items=[rod])), 0)

    def test_its_walls_and_its_small_room_are_built(self):
        def faces(room):
            """(How many faces its room's collision has, where the highest of them is)"""
            ctx, said = self.check(project([room]))
            self.assertEqual([s for s in said if s[0] == "error"], [])
            built = ctx.scenes["s0"].rooms[0]
            return sum(len(f) for _, f, *_ in built.collision), max(y for _, y, _ in _spots(built))

        ring = arena(at=(-2000, -2000), side=40, height=800, put=[fight("goht", (27, 4))])
        self.assertEqual(faces(ring), (faces(dict(ring, put=[]))[0] + len(FIGHTS["goht"]["walls"]), 800))
        desert = room_of("twinmold")
        plain, small = faces(dict(desert, put=[])), faces(desert)
        scale, up = FIGHTS["twinmold"]["mini"]
        self.assertEqual(small[0], 2 * plain[0])
        self.assertAlmostEqual(small[1], up + scale * desert["height"], delta=60)


def _spots(room):
    """The corners of a written room's collision"""
    return [v for _, faces, *_ in room.collision for face in faces for v in face]


if __name__ == "__main__":
    unittest.main()
