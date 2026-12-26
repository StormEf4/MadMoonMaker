"""
The editor's 3D view's data (makerkit/preview.py; maker/README.md, "The 3D view"): every scene of every sample
previews; each marker's pointer names a thing the project has, of its kind; each room's triangles sit inside it; and
what the preview draws is what the game draws: each room's triangles (their points, colours and texture coordinates)
and each texture's texels the same as the room's and the scene's files as the build writes them (the display lists
read back), one room alone the same as in its whole scene. With the runtime's manifest (MAKER_RUNTIME, or
maker/out/runtime.json).

    python3 -m unittest discover -s maker/tests      (from the kit's root; standard library only)
"""

import json
import os
import struct
import sys
import unittest
from collections import Counter
from pathlib import Path

MAKER = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAKER))

from makerkit import moved, preview, rooms  # noqa: E402
from makerkit import scene as scene_mod  # noqa: E402
from makerkit.project import check as check_project  # noqa: E402
from makerkit.runtime import Runtime  # noqa: E402

import scenekit  # noqa: E402 (the kit's tools/, which makerkit puts on the path)

PROJECTS = sorted((MAKER / "projects").glob("*.json"))
MANIFEST = Path(os.environ.get("MAKER_RUNTIME", MAKER / "out" / "runtime.json"))
# The marker's type: the list its pointer is in
LISTS = {"spawn": "spawns", "thing": "put", "piece": "pieces", "way": "doors"}


def resolve(doc, ptr):
    """The value at a JSON Pointer (RFC 6901), or KeyError"""
    v = doc
    for part in ptr.split("/")[1:]:
        part = part.replace("~1", "/").replace("~0", "~")
        if isinstance(v, list):
            if not part.isdigit() or int(part) >= len(v):
                raise KeyError(ptr)
            v = v[int(part)]
        elif isinstance(v, dict) and part in v:
            v = v[part]
        else:
            raise KeyError(ptr)
    return v


def vertices(group):
    """A GROUP's vertices: (x, y, z, s, t, r, g, b, a) each"""
    n = group["count"]
    pos = struct.unpack(f"<{3 * n}h", group["positions"])
    uv = struct.unpack(f"<{2 * n}h", group["uvs"])
    col = group["colors"]
    return [pos[3 * i:3 * i + 3] + uv[2 * i:2 * i + 2] + tuple(col[4 * i:4 * i + 4]) for i in range(n)]


def drawn(room):
    """A ROOM's triangles: Counter of (texture, tint, (three vertices))"""
    out = Counter()
    for g in room["groups"]:
        vs = vertices(g)
        tint = tuple(g["tint"]) if g["tint"] else None
        for k in range(0, len(vs), 3):
            out[(g["texture"], tint, tuple(vs[k:k + 3]))] += 1
    return out


def room_file_triangles(room_file, files, names, fills=None):
    """A room file's triangles as the game draws them (F3DEX2's display lists read back: its shape's opaque and
    see-through lists): Counter of (texture, tint, (three vertices)); the texture named by its texels (`names`: greys
    -> name), read from the file its image is in (`files`: segment -> bytes), the tint a scrolling texture's primitive
    colour. One of the games' textures is the hole its faces' lists call (`fills`: [(its first address, its end, its
    name, its tint)]), which loads it once it's filled in and sets the tint, laid on its faces' colours here"""
    def word(data, off):
        return struct.unpack_from(">II", data, off)

    def seg(addr):
        return files[addr >> 24], addr & 0xFFFFFF

    out = Counter()
    code, _, _, shape = struct.unpack_from(">BBHI", room_file, 0)
    off = 0
    while code != scenekit.CMD_ROOM_SHAPE:
        off += 8
        code, _, _, shape = struct.unpack_from(">BBHI", room_file, off)
        assert code != scenekit.CMD_END, "a room file without its shape"
    data, at = seg(shape)
    kind, count, entries = struct.unpack_from(">BBxxI", data, at)
    lists = []
    for k in range(count):
        data, at = seg(entries + 8 * k)
        lists += [a for a in struct.unpack_from(">II", data, at) if a]
    for dl in lists:
        data, at = seg(dl)
        buf = [None] * 32
        on, image, prim, fill, wash = False, None, None, None, None
        while True:
            w0, w1 = word(data, at)
            at += 8
            op = w0 >> 24
            if op == 0xDF:  # G_ENDDL
                break
            if op == 0x01:  # G_VTX
                n = (w0 >> 12) & 0xFF
                v0 = ((w0 >> 1) & 0x7F) - n
                vd, va = seg(w1)
                for i in range(n):
                    x, y, z, _, s, t, r, g, b, a = struct.unpack_from(">hhhHhhBBBB", vd, va + 16 * i)
                    buf[v0 + i] = (x, y, z, s, t, r, g, b, a)
            elif op in (0x05, 0x06):  # G_TRI1, G_TRI2
                tris = [((w0 >> 16) & 0xFF, (w0 >> 8) & 0xFF, w0 & 0xFF)]
                if op == 0x06:
                    tris.append(((w1 >> 16) & 0xFF, (w1 >> 8) & 0xFF, w1 & 0xFF))
                name = (fill or names[image]) if on else None
                tint = prim if name in scenekit.SCROLL_TEXTURES else None
                for corners in tris:
                    vs = [buf[c // 2] for c in corners]
                    if fill and on:
                        vs = [(*v[:5], *(round(c * t / 255) for c, t in zip(v[5:8], wash)), v[8]) for v in vs]
                    out[(name, tint, tuple(vs))] += 1
            elif op == 0xD7:  # G_TEXTURE
                on = bool((w0 >> 1) & 0x7F)
            elif op == 0xFD:  # G_SETTIMG
                image, fill = w1, None
            elif op == 0xFA:  # G_SETPRIMCOLOR
                prim = (w1 >> 24, (w1 >> 16) & 0xFF, (w1 >> 8) & 0xFF, w1 & 0xFF)
            elif op == 0xDE:  # G_DL: a hole's, or a material's own segment (8 on: its scroll or colour): neither draws
                fill, wash = next((f[2:] for f in fills or () if f[0] <= w1 < f[1]), (None, None))
                assert fill or w1 >> 24 >= 8, f"a display list called at {w1:08X}"
    return out


def put_back(triangles, by):
    """A Counter of triangles where they were before their scene moved `by` (moved.py)"""
    return Counter({(texture, tint, tuple(tuple(v - d for v, d in zip(vertex, by)) + vertex[3:] for vertex in vs)): n
                    for (texture, tint, vs), n in triangles.items()})


def apart(ours, theirs):
    """What two Counters of triangles don't share: ([only in ours], [only in theirs]). One of the games' textures' tint
    and light are laid on in two steps in the game and one in the preview, each rounded: their colours may be 1 apart"""
    a, b = list((ours - theirs).elements()), list((theirs - ours).elements())
    for t in list(a):
        near = next((u for u in b if u[0] == t[0] and u[1] is t[1] is None and ":" in (t[0] or "") and
                     all(v[:5] == w[:5] and all(abs(x - y) <= 1 for x, y in zip(v[5:], w[5:]))
                         for v, w in zip(t[2], u[2]))), None)
        if near is not None:
            a.remove(t)
            b.remove(near)
    return a, b


def texture_names(files, room_file_dls, textures):
    """{image address: texture name}, each image read as its texture's format and matched to the preview's texels"""
    greys = {}
    for name, t in textures.items():
        greys[bytes(t["rgba"][0::4])] = (name, t["format"], t["width"] * t["height"])
    out = {}
    for addr in room_file_dls:
        data, at = files[addr >> 24], addr & 0xFFFFFF
        for grey, (name, fmt, n) in greys.items():
            raw = data[at:at + (n // 2 if fmt == "I4" else n)]
            texels = bytes(v for b in raw for v in ((b >> 4) * 17, (b & 15) * 17)) if fmt == "I4" else raw
            if texels == grey:
                out[addr] = name
    return out


def images(room_file, files):
    """Every image address a room file's display lists load (G_SETTIMG)"""
    out = set()
    for off in range(0, len(room_file) - 7, 8):
        w0, w1 = struct.unpack_from(">II", room_file, off)
        if w0 >> 24 == 0xFD and (w1 >> 24) in files:
            out.add(w1)
    return out


@unittest.skipUnless(MANIFEST.exists(), f"no runtime manifest at {MANIFEST} (maker/build-runtime.sh)")
class Preview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rt = Runtime(json.loads(MANIFEST.read_text()))
        cls.S = preview.State(cls.rt)
        cls.samples = {p.name: json.loads(p.read_text()) for p in PROJECTS}
        cls.answers = {}
        for name, project in cls.samples.items():
            for n in range(len(project["scenes"])):
                cls.answers[(name, n)] = preview.scene(cls.S, project, n)

    def test_every_scene_previews(self):
        for (name, n), a in self.answers.items():
            with self.subTest(sample=name, scene=n):
                self.assertTrue(a["ok"], a["diagnostics"])
                self.assertEqual(len(a["rooms"]), len(self.samples[name]["scenes"][n]["rooms"]))
                for r in a["rooms"]:
                    self.assertTrue(r["ok"] and r["drawn"] and r["triangles"] > 0, r["name"])
                    for g in r["groups"]:
                        self.assertEqual(len(g["positions"]), 6 * g["count"])
                        self.assertEqual(len(g["colors"]), 4 * g["count"])
                        self.assertEqual(len(g["uvs"]), 4 * g["count"])
                        self.assertEqual(g["count"] % 3, 0)
                        self.assertTrue(g["texture"] is None or g["texture"] in a["textures"], g["texture"])
                for t in a["textures"].values():
                    self.assertEqual(len(t["rgba"]), 4 * t["width"] * t["height"])
                json.dumps(preview.jsonable(a))  # (the command line's fixture)

    def test_markers_point_at_their_things(self):
        for (name, n), a in self.answers.items():
            project, desc = self.samples[name], self.samples[name]["scenes"][n]
            with self.subTest(sample=name, scene=n):
                types = Counter(m["type"] for m in a["markers"])
                self.assertEqual(types["spawn"], len(desc.get("spawns") or []))
                self.assertEqual(types["way"], len(desc.get("doors") or []))
                self.assertEqual(types["thing"], sum(len(r.get("put") or []) for r in desc["rooms"]))
                self.assertEqual(types["piece"], sum(len(r.get("pieces") or []) for r in desc["rooms"]))
                self.assertGreaterEqual(types["exit"], sum(len(r.get("exits") or []) for r in desc["rooms"]))
                for m in a["markers"]:
                    thing = resolve(project, m["ptr"])
                    self.assertTrue(m["ptr"].startswith(f"/scenes/{n}/"), m["ptr"])
                    self.assertIn(m["room"], range(len(desc["rooms"])))
                    self.assertEqual(len(m["pos"]), 3)
                    parts = m["ptr"].split("/")
                    if m["type"] in LISTS:
                        self.assertEqual(parts[-2], LISTS[m["type"]], m["ptr"])
                    if m["type"] == "thing":
                        self.assertEqual(thing["kind"], m["kind"])
                    elif m["type"] == "piece":
                        self.assertEqual(thing["piece"], m["kind"])
                        self.assertIsNotNone(m["bounds"])
                    elif m["type"] == "way":
                        self.assertEqual(thing.get("kind", "door"), m["kind"])
                    elif m["type"] == "exit":
                        self.assertIn(parts[-2], ("exits", "legend"))
                        self.assertTrue("exit" in thing if parts[-2] == "legend" else "box" in thing)
                        self.assertTrue(m["pads"])
                    if "cell" in thing:
                        self.assertEqual(m["cell"], thing["cell"])

    def test_triangles_inside_their_rooms(self):
        for (name, n), a in self.answers.items():
            desc = self.samples[name]["scenes"][n]
            for r, d in zip(a["rooms"], desc["rooms"]):
                with self.subTest(sample=name, scene=n, room=r["name"]):
                    if r["grid"]:
                        (ox, oz), size = r["grid"]["origin"], r["grid"]["cell"]
                        x0, z0 = ox, oz
                        x1, z1 = ox + size * r["grid"]["columns"], oz + size * r["grid"]["rows"]
                    else:  # (a box room joined by a door grown to the middle of the wall between: scene.py's)
                        half = rooms.WAY_WALL / 2
                        x0, z0, x1, z1 = d["box"][0] - half, d["box"][1] - half, d["box"][2] + half, d["box"][3] + half
                    lo, hi = r["bounds"][:3], r["bounds"][3:]
                    self.assertTrue(x0 <= lo[0] and hi[0] <= x1 and z0 <= lo[2] and hi[2] <= z1,
                                    f"{r['bounds']} outside {[x0, z0, x1, z1]}")
                    self.assertTrue(r["floor"] - rooms.PIT_DEPTH - 1000 <= lo[1] and hi[1] <= r["top"],
                                    f"{r['bounds']} under its pits or over its top {r['top']}")
                    for m in a["markers"]:
                        if m["room"] == r["index"] and m["type"] != "way":
                            self.assertTrue(x0 <= m["pos"][0] <= x1 and z0 <= m["pos"][2] <= z1, m)

    def test_the_game_draws_the_same(self):
        for name, project in self.samples.items():
            ctx = check_project(project, self.rt)["context"]
            for n in range(len(project["scenes"])):
                with self.subTest(sample=name, scene=n):
                    tr = ctx.scenes_seen[n]
                    places = {}
                    scene_file, room_files = scenekit.scene_files(tr.scene, scene_mod.assembler(self.rt),
                                                                  name=f"mod_maker_{n}", places=places)
                    fills = [(0x02000000 | places[hole] & 0xFFFFFF, (0x02000000 | places[hole] & 0xFFFFFF) + what.size8,
                              what.id, what.tint) for hole, what in tr.scene.filled_textures().items()]
                    a = self.answers[(name, n)]
                    # (a scene written moved over, for a fight of a set place, is drawn where its project has it)
                    by = ctx.moves[n].by if n in ctx.moves else moved.STILL
                    for r, room_file in zip(a["rooms"], room_files):
                        files = {2: scene_file, 3: room_file}
                        names = texture_names(files, images(room_file, files), a["textures"])
                        theirs = put_back(room_file_triangles(room_file, files, names, fills), by)
                        self.assertEqual(apart(drawn(r), theirs), ([], []),
                                         f"room {r['name']}: the preview's triangles aren't the room file's")

    def test_one_room_as_in_its_scene(self):
        project = self.samples["rooms.json"]
        whole = self.answers[("rooms.json", 0)]
        for k, r in enumerate(whole["rooms"]):
            one = preview.scene(self.S, project, 0, room=k)
            with self.subTest(room=r["name"]):
                self.assertTrue(one["ok"], one["diagnostics"])
                self.assertEqual([x["drawn"] for x in one["rooms"]], [x == k for x in range(len(whole["rooms"]))])
                self.assertEqual(drawn(one["rooms"][k]), drawn(r))
                self.assertEqual(sorted(m["ptr"] for m in one["markers"]),
                                 sorted(m["ptr"] for m in whole["markers"] if m["room"] == k or
                                        k in m.get("rooms", ())))

    def test_a_scene_with_problems_is_drawn_as_far_as_it_can_be(self):
        project = json.loads(json.dumps(self.samples["rooms.json"]))
        rooms_ = project["scenes"][0]["rooms"]
        rooms_[1]["legend"]["S"]["to"] = 400  # (too steep)
        rooms_[3]["put"][0]["cell"] = [40, 40]
        a = preview.scene(self.S, project, 0)
        self.assertFalse(a["ok"])
        paths = [d["path"] for d in a["diagnostics"] if d["level"] == "error"]
        self.assertIn("/scenes/0/rooms/1/legend/S", paths)
        self.assertIn("/scenes/0/rooms/3/put/0/cell", paths)
        self.assertEqual([r["drawn"] for r in a["rooms"]], [True, False, True, True, True, True])
        self.assertNotIn("/scenes/0/rooms/3/put/0", [m["ptr"] for m in a["markers"]])
        bad = preview.scene(self.S, project, 9)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["rooms"], [])

    def test_an_outdoor_scene(self):
        # Lit by the game's lights through the day (its vertices carry normals there): drawn in the day's light, its
        # faces the indoor scene's in other colours but at its walls' top: no ceiling, and the tops of its walls
        # stood apart at its ways capped instead
        project = json.loads(json.dumps(self.samples["rooms.json"]))
        project["scenes"][0]["outdoor"] = True
        a = preview.scene(self.S, project, 0)
        self.assertTrue(a["ok"] and a["lit"] and a["outdoor"], a["diagnostics"])
        for mine, indoor in zip(a["rooms"], self.answers[("rooms.json", 0)]["rooms"]):
            with self.subTest(room=mine["name"]):
                self.assertFalse(mine["ceiling"])
                inside, outside = (Counter((texture, tint, tuple(v[:5] for v in tri)) for texture, tint, tri in
                                           drawn(room).elements()) for room in (indoor, mine))
                ceiling, caps = inside - outside, outside - inside
                self.assertTrue(ceiling, "the indoor scene's ceiling")
                for _, _, tri in ceiling + caps:
                    self.assertTrue(all(v[1] == indoor["top"] for v in tri), f"{tri}: not at its walls' top")

    def test_the_command_line(self):
        import base64
        import subprocess
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "fixture.json"
            subprocess.run([sys.executable, "-m", "makerkit.preview", "projects/rooms.json", "--scene", "0", "--room",
                            "3", "--runtime", str(MANIFEST), "--out", str(out)], cwd=MAKER, check=True,
                           capture_output=True)
            fixture = json.loads(out.read_text())
        mine = preview.scene(self.S, self.samples["rooms.json"], 0, room=3)
        pool = fixture["rooms"][3]
        self.assertEqual(pool["triangles"], mine["rooms"][3]["triangles"])
        for theirs, g in zip(pool["groups"], mine["rooms"][3]["groups"]):
            self.assertEqual(base64.b64decode(theirs["positions"]["$bytes"]), g["positions"])
        self.assertEqual(base64.b64decode(fixture["textures"]["water"]["rgba"]["$bytes"]),
                         mine["textures"]["water"]["rgba"])

    def test_textures(self):
        t = preview.textures(self.S)["textures"]
        self.assertEqual([x["name"] for x in t], list(rooms.texkit.TILED_TEXTURES))
        for x in t:
            self.assertEqual(len(x["rgba"]), 4 * x["width"] * x["height"])
            self.assertEqual(x["width"], preview.SWATCH)
            self.assertTrue(0.3 < x["mean"] <= 1.0)


if __name__ == "__main__":
    unittest.main()
