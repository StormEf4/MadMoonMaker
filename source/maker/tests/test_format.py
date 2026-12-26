"""
The project file's format kept in step with makerkit (maker/README.md, "The project file"): the schema's files
(maker/schema/) are makerkit/schema.py's, every sample keeps to them, every key makerkit reads from a project is in
them and every key in them is read, an unknown key is a warning where it is, and an older format is migrated. With
a runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json), a check finds every problem of a broken project in
one pass, each where it is, and checks each sample within its budget (QUICK_MS, or its own in QUICK_MS_OF).

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import ast
import copy
import json
import os
import struct
import sys
import time
import unittest
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

import makerkit  # noqa: E402
from makerkit import base, formats, rooms, schema  # noqa: E402
from makerkit.parts import creatures, cutscenes, fight, people, props  # noqa: E402

import scenekit  # noqa: E402 (the kit's tools/, which makerkit puts on the path)

PROJECTS = sorted((MAKER / "projects").glob("*.json"))
# What a sample's check may take (the app checks on every change): since round 2 makerkit writes every scene and room
# with the kit (scenekit's C, binkit's bytes) and runs the kit's checks of them, from 12 to 180 ms on the samples. The
# kit's way-wall check (scenekit.Scene.way_wall_errors) was timed apart, by name, while it took from one to six seconds
# on a sample's scene with ways; its quicker version is in, so its time counts (WAY_WALLS_APART False)
QUICK_MS = 300
WAY_WALLS_APART = False
# The finished dungeon (projects/lantern.json: seven grid rooms, six ways, five of them into its hall) is a whole scene
# where each other sample shows a part: its check takes about 420 ms, half of it the way-wall check of the hall's
# walls, so it's held to a budget of its own and the parts' samples stay at QUICK_MS. The templates are whole scenes too
# (maker/README.md, "The templates"): the dungeon of keys (seven rooms, six ways, four into its great hall) checks in
# about as long as the Lantern Keep, and is held to its budget; the others fit QUICK_MS
QUICK_MS_OF = {"lantern.json": 600, "keys.json": 600}
# The modules that read a project (the rest read the runtime's manifest, a ROM or makerkit's own results)
READERS = ["project.py", "scene.py", "rooms.py", "text.py", "formats.py"] + [f"parts/{p.name}" for p in
                                                                   sorted((MAKER / "makerkit/parts").glob("*.py"))]
# Keys of the format that makerkit doesn't read itself: who does
READ_ELSEWHERE = {"playtest": "maker/test.sh (its route)", "about": "the app (a project's own)"}
# What a reader reads from something besides the project (the manifest's keys, makerkit's own tables), by its receiver
NOT_PROJECT = ("rt.m", "runtime.m", "self.m", "manifest", "__dict__", ".tables", "messages", "CARD_LIMITS", "LOOKS",
               "KINDS", "ctx.people", "item_about", "names", "found", "seen", "values", "first", "entry",
               "more", "fighter", "extra", "row", "way", "flagged", "plain", "PROPS")
# Keys read through a part's own table of them (a talk node's kinds, its actions, a shop's boxes, a pose's joints,
# a body's poses, a creature's flags, how far off a card's played, a prop's choices and flags)
TABLE_READS = set(people.NODE_KINDS) | set(people.ACTIONS) | {k for k, _ in people.SHOP_TEXTS} | \
    {k for sizes in rooms.PIECE_SIZES.values() for k in sizes} | set(rooms.LOOKS) | set(cutscenes.JOINTS) | \
    set(fight.POSES) | set(creatures.KEYS) | set(props.CHOICES) | set(props.FLAGS) | {"near", "far", "grip", "rally"}


def runtime():
    path = os.environ.get("MAKER_RUNTIME") or str(MAKER / "out/runtime.json")
    return makerkit.Runtime(json.load(open(path))) if Path(path).exists() else None


def letters(n):
    """A name's letters for n (A to Z, then AA, AB...): an item's name is the pouch's font's"""
    return chr(ord("A") + n) if n < 26 else letters(n // 26 - 1) + chr(ord("A") + n % 26)


def with_items(n):
    """The items sample with n items: its own, then copies of its first"""
    p = json.loads((MAKER / "projects/items.json").read_text())
    first = p["items"][0]
    for k in range(len(p["items"]), n):
        p["items"].append(dict(copy.deepcopy(first), id=f"extra_{k}", name=f"Berry {letters(k)}"))
    del p["items"][n:]
    return p


def with_flags(keep, cycle):
    """The core sample with `keep` kept flags and `cycle` for the cycle: its own, then spare ones"""
    p = json.loads((MAKER / "projects/core.json").read_text())
    kept = [f for f in p["flags"] if isinstance(f, str)]
    cycled = [f for f in p["flags"] if isinstance(f, dict)]
    kept += [f"spare_keep_{k}" for k in range(keep - len(kept))]
    cycled += [{"name": f"spare_cycle_{k}", "cycle": True} for k in range(cycle - len(cycled))]
    p["flags"] = kept + cycled
    return p


def with_spawns(n, to):
    """The core sample with n spawns in its second scene (its own, then copies of its first), its hall's exit pad to
    spawn `to` of it"""
    p = json.loads((MAKER / "projects/core.json").read_text())
    spawns = p["scenes"][1]["spawns"]
    spawns += [copy.deepcopy(spawns[0]) for _ in range(n - len(spawns))]
    del spawns[n:]
    exits = [e for e in p["scenes"][0]["rooms"][1]["exits"] if isinstance(e.get("to"), dict)]
    exits[0]["to"]["spawn"] = to
    return p


def with_places(n):
    """The core sample with n places in its door's scene: its door, then entries of the game's left out"""
    p = json.loads((MAKER / "projects/core.json").read_text())
    door = p["places"][0]
    p["places"] += [{"what": "skip", "scene": door["scene"], "room": 0, "actor": "ACTOR_EN_KUSA",
                     "pos": [k, 0, 0]} for k in range(n - len(p["places"]))]
    return p


def schema_keys():
    """Every property name the schema has"""
    out = set()

    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                if k in ("properties", "patternProperties") and isinstance(v, dict):
                    out.update(k2 for k2 in v if k == "properties")
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(schema.FILES)
    return out


def read_keys():
    """Every key the readers read from a dict by a literal: x.get("k"), x["k"], "k" in x, set(x) against {"k", ...},
    and a helper's key argument (choice(item, "k", ...)); {key: [where]}"""
    found = {}
    for rel in READERS:
        src = (MAKER / "makerkit" / rel).read_text()
        for node in ast.walk(ast.parse(src)):
            keys, recv = [], None
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in (
                    "get", "setdefault") and node.args and isinstance(node.args[0], ast.Constant):
                keys, recv = [node.args[0].value], node.func.value
            elif isinstance(node, ast.For) and isinstance(node.iter, ast.Tuple) and \
                    all(isinstance(e, ast.Constant) for e in node.iter.elts):
                # (for key in ("item", "not_item"): when.get(key)...)
                keys, recv = [e.value for e in node.iter.elts], node.target
            elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and \
                    not isinstance(node.ctx, ast.Store):
                keys, recv = [node.slice.value], node.value
            elif isinstance(node, ast.Compare) and isinstance(node.left, ast.Constant) and \
                    isinstance(node.ops[0], (ast.In, ast.NotIn)):
                keys, recv = [node.left.value], node.comparators[0]
            elif isinstance(node, ast.Compare) and isinstance(node.left, ast.Call) and \
                    getattr(node.left.func, "id", None) == "set":
                keys = [e.value for c in node.comparators if isinstance(c, ast.Set) for e in c.elts]
                recv = node.left.args[0] if node.left.args else None
            elif isinstance(node, ast.BinOp) and isinstance(node.left, ast.Call) and \
                    getattr(node.left.func, "id", None) == "set" and isinstance(node.right, ast.Set):
                keys, recv = [e.value for e in node.right.elts], node.left.args[0]
            elif isinstance(node, ast.Call) and getattr(node.func, "id", None) in ("choice", "listed", "number", "numbers",
                                                                                                 "whole") and \
                    len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                keys, recv = [node.args[1].value], node.args[0]
            if not keys or recv is None:
                continue
            text = ast.get_source_segment(src, recv) or ""
            if any(n in text for n in NOT_PROJECT):
                continue
            for k in keys:
                if isinstance(k, str) and k.isidentifier():
                    found.setdefault(k, []).append(f"{rel}:{node.lineno}")
    return found


class Format(unittest.TestCase):
    def test_schema_files_are_makerkits(self):
        for name, text in schema.documents().items():
            path = MAKER / "schema" / name
            self.assertTrue(path.exists(), f"maker/schema/{name} isn't written (python3 -m makerkit schema --write)")
            self.assertEqual(path.read_text(), text, f"maker/schema/{name} isn't makerkit/schema.py's: write it again")
        self.assertEqual(sorted(p.name for p in (MAKER / "schema").glob("*.json")), sorted(schema.FILES))

    def test_samples_keep_to_the_schema(self):
        for path in PROJECTS:
            self.assertEqual(schema.validate(json.loads(path.read_text())), [], path.name)

    def test_every_key_read_is_in_the_schema_and_every_key_in_it_read(self):
        reads, keys = read_keys(), schema_keys()
        self.assertEqual({k: v for k, v in reads.items() if k not in keys}, {},
                         "makerkit reads these, and the schema hasn't them")
        self.assertEqual(sorted(keys - set(reads) - TABLE_READS - set(READ_ELSEWHERE)), [],
                         "the schema has these, and makerkit doesn't read them")

    def test_an_unknown_key_is_a_warning_where_it_is(self):
        p = json.load(open(MAKER / "projects/puzzles.json"))
        p["colour"] = 1
        p["scenes"][0]["rooms"][1]["put"][0]["flagg"] = 3
        with base.checking() as rep:
            schema.warn_unknown(p)
        self.assertEqual(sorted((d["level"], d["code"], d["path"]) for d in rep.diagnostics),
                         [("warning", "unknown-key", "/colour"),
                          ("warning", "unknown-key", "/scenes/0/rooms/1/put/0/flagg")])

    def test_an_older_format_is_migrated_and_a_newer_refused(self):
        def rename(p):  # a made-up maker-1, whose flags were its "switches"
            p["flags"] = p.pop("switches", [])
            return p
        old = formats.MIGRATIONS.copy()
        formats.MIGRATIONS["maker-1"] = rename
        try:
            p = {"format": "maker-1", "switches": ["a"], "scenes": []}
            got = formats.migrate(p)
            self.assertEqual(got, {"format": "maker-2", "flags": ["a"], "scenes": []})
            self.assertEqual(p["format"], "maker-1", "the project given is left as it was")
            with self.assertRaises(base.MakerError) as e:
                formats.migrate({"format": "maker-0"})
            self.assertEqual(e.exception.code, "format-old")
        finally:
            formats.MIGRATIONS.clear()
            formats.MIGRATIONS.update(old)
        for fmt, code in (("maker-3", "format-newer"), ("maker", "format-unknown"), (None, "format-unknown")):
            with self.assertRaises(base.MakerError) as e:
                formats.migrate({"format": fmt})
            self.assertEqual((e.exception.code, e.exception.path), (code, "/format"))


@unittest.skipIf(runtime() is None, "no runtime's manifest (MAKER_RUNTIME, or maker/out/runtime.json)")
class Check(unittest.TestCase):
    def test_samples_are_fine_and_quick(self):
        rt = runtime()
        for path in PROJECTS:
            p = json.load(open(path))
            makerkit.check(p, rt)
            apart = [0.0]
            walls = scenekit.Scene.way_wall_errors

            def timed(scene):
                t = time.perf_counter()
                try:
                    return walls(scene)
                finally:
                    apart[0] += time.perf_counter() - t
            scenekit.Scene.way_wall_errors = timed
            try:
                t0 = time.perf_counter()
                result = makerkit.check(p, rt)
                ms = (time.perf_counter() - t0 - (apart[0] if WAY_WALLS_APART else 0)) * 1000
            finally:
                scenekit.Scene.way_wall_errors = walls
            self.assertTrue(result["ok"], (path.name, result["diagnostics"]))
            self.assertEqual([d for d in result["diagnostics"] if not d["code"].startswith("meter")], [], path.name)
            self.assertLess(ms, QUICK_MS_OF.get(path.name, QUICK_MS), f"{path.name} took {ms:.0f} ms to check" +
                            (f" (and {apart[0] * 1000:.0f} ms more in the way-wall check)" if WAY_WALLS_APART else ""))

    def test_every_problem_in_one_pass(self):
        p = json.load(open(MAKER / "projects/puzzles.json"))
        q = copy.deepcopy(p)
        rooms = q["scenes"][0]["rooms"]
        rooms[1]["box"] = [0, 0, 10]
        rooms[2]["put"][0]["flag"] = "nope"
        rooms[3]["put"].append({"kind": "thing", "pos": [0, 0, 0], "motion": "fly"})
        rooms[4]["put"].append({"kind": "zzz", "pos": [0, 0, 0]})
        q["text"]["wide"] = {"text": "x" * 200}
        q["flags"].append(3)
        q["places"][0]["scene"] = "SCENE_NOPE"
        q["scenes"][0]["spawns"][0]["mode"] = "fly"
        q["extra"] = 1
        result = makerkit.check(q, runtime())
        self.assertFalse(result["ok"])
        got = {(d["level"], d["code"], d["path"]) for d in result["diagnostics"]}
        self.assertEqual(got, {
            ("warning", "unknown-key", "/extra"),
            ("error", "flag-form", "/flags/3"),
            ("error", "room.box", "/scenes/0/rooms/1/box"),
            ("error", "switch-flag", "/scenes/0/rooms/2/put/0/flag"),
            ("error", "thing.motion", "/scenes/0/rooms/3/put/5/motion"),
            ("error", "kind-unknown", "/scenes/0/rooms/4/put/3/kind"),
            ("error", "spawn.mode", "/scenes/0/spawns/0/mode"),
            ("error", "game-scene-unknown", "/places/0/scene"),
            ("error", "text-width", "/text/wide/text"),
        })
        with self.assertRaises(makerkit.MakerError) as e:
            makerkit.build(q, runtime(), runtime().m["pool_vrom"])
        self.assertEqual(len(e.exception.diagnostics), len(result["diagnostics"]))


    def test_a_chest_holds_a_project_item(self):
        rt = runtime()
        if not rt.has("EN_MAKER_ITEM_CHEST"):
            self.skipTest("a runtime from before the chest of a project's items (build it again)")
        v = rt.value
        p = json.loads((MAKER / "projects/items.json").read_text())
        puts = p["scenes"][1]["rooms"][0]["put"]
        puts.append({"kind": "chest", "item": "Star Wand", "flag": 5, "size": "big", "appear": {"switch": 9},
                     "falls": True, "pos": [0, 150, 0], "yaw": 180})
        p["places"].append({"what": "add", "scene": "SCENE_CLOCKTOWER", "room": 0,
                            "put": {"kind": "chest", "item": "gem", "flag": 30, "pos": [-300, 0, -500]}})
        result = makerkit.check(p, rt)
        self.assertTrue(result["ok"], result["diagnostics"])
        ctx = result["context"]
        # In the project's room: the runtime's chest of it (En_Maker_Item's chest kind), its switch flag its z
        chests = [pl for pl in ctx.scenes_seen[1].scene.rooms[0].places
                  if pl.actor == "ACTOR_EN_MAKER_ITEM" and pl.params & v("EN_MAKER_ITEM_CHEST")]
        self.assertEqual([(pl.params, pl.rot, pl.raw_z) for pl in chests[-1:]], [(
            v("EN_MAKER_ITEM_CHEST") | v("EN_MAKER_ITEM_APPEAR_FALLS") << v("EN_MAKER_ITEM_CHEST_APPEAR_SHIFT") |
            v("EN_MAKER_ITEM_CHEST_BIG") << v("EN_MAKER_ITEM_CHEST_SIZE_SHIFT") |
            5 << v("EN_MAKER_ITEM_CHEST_FLAG_SHIFT") | ctx.item_slot("wand", "the test"), (0, 180, 9), True)])
        self.assertIn("OBJECT_BOX", ctx.scenes_seen[1].scene.rooms[0].objects)
        # In a room of the game's: a place line of the same actor, its params signed as the line's are
        size, rows = ctx.tables[v("MOD_MAKER_TABLE_PLACES")]
        adds = [row for row in rows if row[0] == v("MODPLACE_ADD")]
        self.assertEqual([struct.unpack_from(">hhh", row, 4)[::2] for row in adds], [(
            rt.actor("ACTOR_EN_MAKER_ITEM"),
            (v("EN_MAKER_ITEM_CHEST") | 30 << v("EN_MAKER_ITEM_CHEST_FLAG_SHIFT") | ctx.item_slot("gem", "the test"))
            - 0x10000)])
        # None of the project's by that name; a switch flag's chest in a room of the game's; a runtime without it
        puts[-1]["item"] = "Moon Wand"
        p["places"][-1]["put"]["appear"] = {"switch": 2}
        got = {(d["code"], d["path"]) for d in makerkit.check(p, rt)["diagnostics"] if d["level"] == "error"}
        self.assertEqual(got, {("item-unknown", "/scenes/1/rooms/0/put/%d/item" % (len(puts) - 1)),
                               ("maker-scene-only", "/places/%d/put/appear" % (len(p["places"]) - 1))})
        old = copy.deepcopy(rt.m)
        del old["values"]["EN_MAKER_ITEM_CHEST"]
        got = {(d["code"], d["path"]) for d in makerkit.check(json.loads((MAKER / "projects/items.json").read_text()),
                                                              makerkit.Runtime(old))["diagnostics"]
               if d["level"] == "error"}
        self.assertEqual(got, {("runtime-old", "/scenes/1/rooms/0/put/1/item")})

    def test_the_meter_reads_every_room_and_errs_where_it_is(self):
        rt = runtime()
        for path in PROJECTS:
            rooms = [room for s in makerkit.check(json.loads(path.read_text()), rt)["measures"]["scenes"]
                     for room in s["rooms"]]
            self.assertTrue(rooms, path.name)
            for room in rooms:
                for what in ("heap", "heap_door", "objects", "object_slots"):
                    self.assertLessEqual(room[what]["used"], room[what]["limit"], (path.name, room["path"], what))
        # Items past four fifths of the runtime's slots: a warning where they are
        items = makerkit.check(with_items(rt.value("MOD_MAKER_ITEM_SLOTS")), rt)["diagnostics"]
        self.assertIn(("warning", "meter.items", "/items"), {(d["level"], d["code"], d["path"]) for d in items})
        # A runtime of less object space: each room past it an error at its own path
        core = json.loads((MAKER / "projects/core.json").read_text())
        over = {room["path"] for s in makerkit.check(core, rt)["measures"]["scenes"] for room in s["rooms"]
                if room["objects"]["used"] > 800000}
        self.assertTrue(over)
        small = copy.deepcopy(rt.m)
        small["memory"]["object_space"] = 800000
        result = makerkit.check(core, makerkit.Runtime(small))
        self.assertFalse(result["ok"])
        self.assertEqual({d["path"] for d in result["diagnostics"] if d["level"] == "error"}, over)
        self.assertEqual({d["code"] for d in result["diagnostics"] if d["level"] == "error"}, {"meter.objects"})
    def test_each_count_at_its_ceiling_and_one_past(self):
        """A project at each of the runtime's counts (its items, kept and cycle flags, a scene's spawns, the places in
        one of the game's scenes) is fine, and one more is refused where it is, in words that name the count"""
        rt = runtime()

        def errors(p):
            return {(d["code"], d["path"]): d["message"] for d in makerkit.check(p, rt)["diagnostics"]
                    if d["level"] == "error"}

        def fine(p, what):
            self.assertEqual(errors(p), {}, what)

        def refused(p, code, path, words, what):
            got = errors(p)
            self.assertIn((code, path), got, (what, got))
            self.assertIn(words, got[(code, path)], what)

        # Items: every slot, then one more
        most = rt.value("MOD_MAKER_ITEM_SLOTS")
        fine(with_items(most), f"{most} items")
        refused(with_items(most + 1), "too-many-items", "/items", f"the runtime has room for {most}", "an item more")
        # Flags: every kept flag and every cycle flag, then one more of each
        keep, cycle = rt.value("MOD_MAKER_FLAGS_KEEP"), rt.value("MOD_MAKER_FLAGS_CYCLE")
        fine(with_flags(keep, cycle), f"{keep} kept flags and {cycle} for the cycle")
        refused(with_flags(keep + 1, cycle), "too-many-flags", f"/flags/{keep}", f"more than {keep} kept flags",
                "a kept flag more")
        refused(with_flags(keep, cycle + 1), "too-many-flags", f"/flags/{keep + cycle}",
                f"more than {cycle} flags for the cycle", "a cycle flag more")
        # Spawns: a scene with every spawn, an exit to its last; then one more spawn, and an exit past them all
        spawns = rt.value("MOD_MAKER_SPAWNS")
        fine(with_spawns(spawns, spawns - 1), f"{spawns} spawns, an exit to spawn {spawns - 1}")
        refused(with_spawns(spawns + 1, 0), "spawns-count", "/scenes/1/spawns", f"1 to {spawns} spawns",
                "a spawn more")
        refused(with_spawns(spawns, spawns), "entrance-spawn", "/scenes/0/rooms/1/exits/0/to/spawn",
                f"is 0 to {spawns - 1}", "an exit past the spawns")
        # Places: as many in one of the game's scenes as the runtime registers, then one more
        lines = rt.value("MOD_MAKER_SCENE_LINES")
        fine(with_places(lines), f"{lines} places in one scene")
        refused(with_places(lines + 1), "too-many-places", f"/places/{lines}/scene",
                f"more than {lines} places in one scene", "a place more")

if __name__ == "__main__":
    unittest.main()
