"""
The game's own things by name (maker/README.md, "The game's own things"; makerkit/parts/props.py): every one, in every
kind, size, speed and colour of it, in a room of its own that checks clean; the params the game's actor reads for some
of each sort (its path, its flags, its links, its squares, how high it is); what each can't do without said where it's
missing; and the table the format's schema and the editor have of them.

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import json
import os
import sys
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

import makerkit  # noqa: E402
from makerkit import preview, schema  # noqa: E402
from makerkit.parts import props, puzzles  # noqa: E402

TABLE = props.table()
WALLS, POOL = "a" * 8, "aa" + "w" * 5 + "a"


def runtime():
    path = os.environ.get("MAKER_RUNTIME") or str(MAKER / "out/runtime.json")
    return makerkit.Runtime(json.load(open(path))) if Path(path).exists() else None


def room(name, *put, at=(0, 0), water=False, height=400):
    """A room of eight cells by seven, its middle a pool where it's asked"""
    return {"name": name, "at": list(at), "cell": 100, "height": height, "put": list(put),
            "cells": [WALLS] + [POOL if water else WALLS] * 4 + [WALLS] * 2,
            "legend": {"a": 0, "w": {"floor": -160, "water": -10}}}


def project(rooms, outdoor=False):
    return {"format": "maker-2", "name": "Props", "start": {"scene": "s", "spawn": 0}, "scenes": [
        {"name": "s", "kind": "normal" if outdoor else "dungeon", "outdoor": outdoor, "rooms": rooms, "doors": [],
         "spawns": [{"room": r["name"], "cell": [4, 6], "yaw": 180, "mode": "stand"} for r in rooms]}]}


def usual(name, free, **more):
    """A prop as the editor puts it: where it needs a path or a flag, it has one"""
    row = TABLE[name]
    item = {"kind": "prop", "prop": name, "cell": [3, 0] if row.get("wall") else [3, 2], "yaw": 0, **more}
    if row.get("wall"):
        item["on"] = "wall"
    if row.get("path") == "needed":
        item.setdefault("path", [[3, 1]])
    for key, need in row.get("flags", {}).items():
        only = need[1] if isinstance(need, list) else item.get("variant")
        if need != "free" and only == item.get("variant"):
            item.setdefault(key, free)
    return item


def of(item, outdoor=False, **more):
    """What a check says of a room with one thing in it: (its problems' codes and keys, the entry its actor has)"""
    water = bool(TABLE.get(item.get("prop"), {}).get("water"))
    got = makerkit.check(project([room("r", item, **{"water": water, **more})], outdoor), runtime())
    errors = {(d["code"], d["path"].rpartition("/")[2]) for d in got["diagnostics"] if d["level"] == "error"}
    places = got["context"].scenes_seen[0].scene.rooms[0].places if got["ok"] else []
    return errors, places[0] if places else None


@unittest.skipIf(runtime() is None, "no runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json)")
class Props(unittest.TestCase):
    maxDiff = None

    def test_each_in_each_of_its_kinds(self):
        todo = {True: [], False: []}
        for name, row in TABLE.items():
            field = row.get("keep") == "field"
            ways = [{}] + [{"variant": v} for v in row.get("variant", [])] + \
                [{k: v} for k in props.CHOICES for v in row.get(k, [])] + \
                [{k: True, "path": [[3, 1], [2, 1]]} for k in ("round", "breaks") if row.get(k)] + \
                [{"path": [[3, 1]]}] * ("path" in row) + [{"cells": 3}] * ("cells" in row) + \
                [{"drop": "heart", "flag": 9}] * ("drop" in row) + [{"wait": 2.5}] * ("wait" in row)
            for way in ways:
                item = usual(name, len(todo[field]) % 100 + 1, **way)
                todo[field].append(room(f"r{len(todo[field])}", item, water=bool(row.get("water"))))
        for field, rooms in todo.items():
            for n in range(0, len(rooms), 30):
                some = rooms[n:n + 30]
                for k, r in enumerate(some):
                    r["at"] = [(k % 6) * 1200, (k // 6) * 1200]
                p = project(some, field)
                got = makerkit.check(p, runtime())
                self.assertTrue(got["ok"], [d for d in got["diagnostics"] if d["level"] == "error"])
                self.assertEqual(schema.validate(p), [])

    def test_the_params_its_actor_reads(self):
        for want, item, more in [
            # (its actor, its params, its rotation as it's read, how high it is, and what's said of it)
            (("ACTOR_EN_GOROIWA", 0x9300, (4, 0, 0), 0), usual("boulder", 1, variant="snow", size="small", speed="fast"),
             "back the way it came"),
            (("ACTOR_EN_GOROIWA", 0x0100, (2, 0, 0), 0), usual("boulder", 1, breaks=True), "it breaks at its end"),
            (("ACTOR_OBJ_SPINYROLL", 0x4000 | 2 << 7 | 5 << 10, (0, 0, 0), 0), usual("spiked_log", 1, size="long",
                                                                                       path=[[3, 4]], wait=2.5), ""),
            (("ACTOR_OBJ_SPINYROLL", 2 << 7 | 2 << 10 | 0x7F, (0, 0, 0), 0), usual("spiked_log", 1), "still"),
            (("ACTOR_OBJ_MINE", 0x1000 | 25, (0, 0, 0), 400), usual("hanging_mine", 1, chain=25), "from the ceiling"),
            (("ACTOR_BG_ICICLE", 0xFF02, (0, 0, 0), 280), usual("icicle", 1, variant="grows_again"), "its tip down"),
            (("ACTOR_BG_LOTUS", 0, (0, 0, 0), 150), usual("water_lily", 1), "on its water"),
            (("ACTOR_OBJ_ARMOS", 12, (3, 180, 3), 0), usual("armos_statue", 12, cells=3, yaw=180), "pushed home"),
            (("ACTOR_OBJ_ARMOS", 0, (0, 0, 2), 0), {k: v for k, v in usual("armos_statue", 1, cells=0).items()
                                                      if k != "sets"}, "it stays where it is"),
            (("ACTOR_OBJ_HSBLOCK", 0x0581, (0, 0, 0), 0), usual("hookshot_post", 5, variant="rises", colour="green"), ""),
            (("ACTOR_OBJ_RAILLIFT", 0x2000, (7, 0, 30), 42), usual("wooden_lift", 1, path=[[3, 4]], moves_on=7), ""),
            (("ACTOR_OBJ_RAILLIFT", 0x0000, (0, 0, 0), 9), {"kind": "prop", "prop": "wooden_lift", "cell": [3, 2],
                                                             "raise": 9}, "still, and lower"),
            (("ACTOR_OBJ_FIRESHIELD", 0x603F, (0, 0, 0), 0), usual("fire_ring", 1, size="medium", gone_on=63), ""),
            (("ACTOR_OBJ_TARU", 9 << 8 | puzzles.DROPS["rupee_red"], (0, 0, 0), 0),
             usual("barrel", 1, drop="rupee_red", flag=9), "what's in it kept taken")]:
            with self.subTest(prop=item["prop"], more=more):
                errors, place = of(item)
                self.assertEqual(errors, set())
                self.assertEqual((place.actor, place.params, place.rot if place.raw else (0, 0, 0), place.pos[1] +
                                  (160 if TABLE[item["prop"]].get("water") else 0)), want)

    def test_what_it_cant_do_without(self):
        for want, item, more in [
            ({("prop-unknown", "prop")}, {"kind": "prop", "prop": "sofa", "cell": [3, 2]}, {}),
            ({("prop.variant", "variant")}, usual("boulder", 1, variant="gold"), {}),
            ({("prop.variant", "variant")}, usual("barrel", 1, variant="big"), {}),
            ({("prop.wait", "wait")}, usual("boulder", 1, wait=2), {}),
            ({("path-form", "path")}, {"kind": "prop", "prop": "boulder", "cell": [3, 2]}, {}),
            ({("path-straight", "path")}, usual("blade_trap", 1, path=[[5, 5]]), {}),
            ({("prop-flag", "sets")}, {"kind": "prop", "prop": "web", "cell": [3, 2]}, {}),
            ({("prop-flag", "moves_on")}, usual("hookshot_post", 1, variant="rises", moves_on=None), {}),
            ({("prop.moves_on", "moves_on")}, usual("hookshot_post", 1, moves_on=4), {}),
            ({("prop-water", "pos")}, usual("sea_mine", 1), {"water": False}),
            ({("field-only", "kind")}, usual("bush", 1), {}),
            ({("dungeon-only", "kind")}, usual("ice_slider", 1), {"outdoor": True}),
            ({("prop.chain", "chain")}, usual("sea_mine", 1, chain=41), {}),
            ({("prop.cells", "cells")}, usual("stone_block", 1, cells=16), {})]:
            with self.subTest(prop=item["prop"], want=want):
                self.assertEqual(of({k: v for k, v in item.items() if v is not None}, **more)[0], want)

    def test_there_from_the_start(self):
        """What the game has appear on a flag, with none said: on the last of the cycle's nothing in its scene names, that
        the runtime sets as Link comes in"""
        ladders = [{"kind": "prop", "prop": "ladder", "cell": [k, 2]} for k in (2, 4)]
        said = [usual("web", 63), {"kind": "switch", "cell": [5, 5], "flag": 62}, usual("ladder", 1, appears_on=5)]
        for others, on in (([], 63), (said, 61)):
            got = makerkit.check(project([room("r", *ladders, *others)]), runtime())
            self.assertTrue(got["ok"], got["diagnostics"])
            places = got["context"].scenes_seen[0].scene.rooms[0].places
            self.assertEqual([p.params >> 8 for p in places if p.actor == "ACTOR_BG_LADDER"], [on, on] + [5] * bool(others))
            self.assertEqual(got["context"].pool.bytes()[0x10 + 0xB], on)
        got = makerkit.check(project([room("r", usual("web", 63))]), runtime())
        self.assertEqual(got["context"].pool.bytes()[0x10 + 0xB], 0)

    def test_only_so_many_paths(self):
        boats = [usual("boat", 1, path=[[260 + 10 * k, -160, 420]]) for k in range(32)]
        got = makerkit.check(project([room("r", *boats[:31], water=True)]), runtime())
        self.assertNotIn("too-many-paths", {d["code"] for d in got["diagnostics"]})
        got = makerkit.check(project([room("r", *boats, water=True)]), runtime())
        self.assertIn("/scenes/0/rooms/0/put/31/path", {d["path"] for d in got["diagnostics"]
                                                          if d["code"] == "too-many-paths"})

    def test_one_in_a_room_of_the_games(self):
        def told(item):
            p = project([room("r")])
            p["places"] = [{"what": "add", "scene": "SCENE_CLOCKTOWER", "room": 0, "put": {"pos": [0, 5, 0], **item}}]
            got = makerkit.check(p, runtime())
            v = runtime().value
            lines = got["context"].tables[v("MOD_MAKER_TABLE_PLACES")][1] if got["ok"] else []
            return {d["code"] for d in got["diagnostics"] if d["level"] == "error"}, [
                r for r in lines if r[0] == v("MODPLACE_ADD")]
        for item in ({"prop": "barrel"}, {"prop": "gravestone"}, {"prop": "deku_flower"}, {"prop": "ladder", "appears_on": 4}):
            errors, lines = told({"kind": "prop", **item})
            self.assertEqual((errors, len(lines)), (set(), 1), item)
        self.assertEqual(told({"kind": "prop", "prop": "ladder"})[0], {"prop-flag"})
        for item in ({"prop": "wooden_lift", "path": [[0, 0, 100]]}, {"prop": "rock"}, {"prop": "wind"},
                     {"prop": "armos_statue", "sets": 4}):
            self.assertEqual(told({"kind": "prop", **item})[0], {"maker-scene-only"}, item)

    def test_where_the_view_has_it(self):
        for name, above in (("barrel", 0), ("deku_lift", 40), ("hanging_mine", 400), ("beehive", 388), ("boat", 150)):
            item = usual(name, 1)
            out = preview.scene(None, project([room("r", item, water=name == "boat")]), 0)
            mark = next(m for m in out["markers"] if m["type"] == "thing")
            self.assertEqual(mark["pos"][1] + (160 if name == "boat" else 0), above, name)
        out = preview.scene(None, project([room("r", usual("boat", 1))]), 0)  # (none of its water there: on the floor)
        self.assertEqual([m["pos"][1] for m in out["markers"] if m["type"] == "thing"], [0])


class Table(unittest.TestCase):
    def test_it_says_what_each_takes(self):
        for name, row in TABLE.items():
            with self.subTest(prop=name):
                said = {k for k in props.CHOICES + ("variant", "path", "wait", "cells", "chain", "drop", "flag", "round",
                                                    "breaks") if k in row} | set(row.get("flags", {}))
                self.assertEqual(said, set(props.fields(name)))
                for key in ("variant",) + props.CHOICES:
                    self.assertTrue(all(isinstance(v, str) for v in row.get(key, [""])))
        self.assertEqual(json.loads(schema.documents()["props.schema.json"])["props"], TABLE)


if __name__ == "__main__":
    unittest.main()
