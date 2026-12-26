"""
The trial build's models (6.6), made by this script: a few faces and a texture each, never anything of the ROM's. As a
user would bring them from Blender, they're written into assets/models/<name>/ (of the throwaway checkout tools/kit.py
trial writes, or of check.sh's stand-ins, tools/kit.py templates) and imported with tools/kit.py new-model:

- trial_crate: a wooden crate 40 units a side, as OBJ with its MTL and a PNG texture (32 x 32, planks in a few
  browns: CI4 by the importer's choice), and a collision object (a box, its material "wood", a surface preset), for a
  prop of the trial's own (an actor's overlay draws it: Obj_Trial_Crate);
- trial_statue: a statue, as a binary glTF (.glb) with its texture inside: a stone pedestal coloured by its vertices
  (unlit), a banner with a cut-out emblem (an RGBA texture with holes, both sides drawn), a see-through gem on top,
  each a node of a small tree (the statue's node turned 45 degrees, its parts moved up from it), and a collision box,
  for an object of the mod's own (OBJECT_MOD_TRIAL_STATUE, drawn by Obj_Trial_Statue).

Also the glTF writer the tests use (tools/test_models.py): gltf(nodes, meshes, ...) as the JSON and its buffer.

Usage: trial_models.py DIR   (writes DIR/trial_crate/ and DIR/trial_statue/)
"""

import json
import math
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from modelio import linear, write_png  # noqa: E402

CRATE = "trial_crate"
STATUE = "trial_statue"


# ---------------------------------------------------------------------------------------------------------------------
# Textures


def planks(size=32):
    """A crate's side: planks in three browns with dark seams, a darker frame and a brace across"""
    browns = [(150, 104, 60), (138, 94, 52), (160, 112, 68)]
    seam, frame = (70, 44, 24), (96, 64, 36)
    out = []
    for y in range(size):
        for x in range(size):
            if x < 3 or y < 3 or x >= size - 3 or y >= size - 3:
                c = frame
            elif abs(x - y) <= 1:
                c = frame
            elif (y - 3) % 7 == 6:
                c = seam
            else:
                c = browns[((y - 3) // 7) % 3]
            out.append(c + (255,))
    return out


def emblem(width=16, height=32):
    """A banner's emblem: a red field with a gold ring, cut out round a notch at its foot (alpha 0 there)"""
    out = []
    for y in range(height):
        for x in range(width):
            notch = y > height - 7 and abs(x - width / 2 + 0.5) < (y - (height - 7))
            if notch:
                out.append((0, 0, 0, 0))
                continue
            d = math.hypot(x - width / 2 + 0.5, y - height / 2.5)
            out.append((230, 190, 60, 255) if 3.5 < d < 5.5 else (170, 30, 40, 255))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# The crate: OBJ and MTL


def box_faces(x0, x1, y0, y1, z0, z1):
    """A box's six quads, counter-clockwise seen from outside (tri_box's), each with its four texture coordinates"""
    pts, _ = tri_box(x0, x1, y0, y1, z0, z1)
    uv = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]  # OBJ's: v up from the image's bottom
    return [([pts[i] for i in quad], uv) for quad in BOX_QUADS]


def write_crate(folder):
    """trial_crate.obj, .mtl and planks.png in `folder`"""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    write_png(folder / "planks.png", 32, 32, planks())
    (folder / f"{CRATE}.mtl").write_text("# The trial's crate (tools/trial/trial_models.py)\n"
                                        "newmtl Planks\nKd 1.0 1.0 1.0\nd 1.0\nillum 2\nmap_Kd planks.png\n\n"
                                        "newmtl wood\nKd 0.5 0.35 0.2\n")
    lines = ["# The trial's crate (tools/trial/trial_models.py): 4 units a side (40 world units at the scale 10)",
             f"mtllib {CRATE}.mtl", "o Crate", "usemtl Planks"]
    v = vt = 0
    for face, uv in box_faces(-2.0, 2.0, 0.0, 4.0, -2.0, 2.0):
        lines += [f"v {x:g} {y:g} {z:g}" for x, y, z in face]
        lines += [f"vt {s:g} {t:g}" for s, t in uv]
        lines.append("f " + " ".join(f"{v + i + 1}/{vt + i + 1}" for i in range(4)))
        v, vt = v + 4, vt + 4
    lines += ["o collision", "usemtl wood"]
    for face, _ in box_faces(-2.0, 2.0, 0.0, 4.0, -2.0, 2.0):
        lines += [f"v {x:g} {y:g} {z:g}" for x, y, z in face]
        lines.append("f " + " ".join(str(v + i + 1) for i in range(4)))
        v += 4
    (folder / f"{CRATE}.obj").write_text("\n".join(lines) + "\n")


# ---------------------------------------------------------------------------------------------------------------------
# glTF


class Gltf:
    """A small glTF 2.0 writer: accessors packed into one buffer, nodes, meshes, materials, images (PNG bytes), skins
    and animations, as a .gltf (its buffer a .bin beside it, or a data: URI) or a .glb"""

    def __init__(self):
        self.doc = {"asset": {"version": "2.0", "generator": "tools/trial/trial_models.py"}, "buffers": [],
                    "bufferViews": [], "accessors": [], "nodes": [], "meshes": [], "materials": [], "scenes": [],
                    "scene": 0}
        self.blob = bytearray()

    def view(self, data):
        while len(self.blob) % 4:
            self.blob.append(0)
        self.doc["bufferViews"].append({"buffer": 0, "byteOffset": len(self.blob), "byteLength": len(data)})
        self.blob += data
        return len(self.doc["bufferViews"]) - 1

    def accessor(self, values, kind, component=5126, normalized=False):
        fmt = {5126: "f", 5123: "H", 5125: "I", 5121: "B"}[component]
        flat = [x for v in values for x in (v if isinstance(v, (tuple, list)) else (v,))]
        acc = {"bufferView": self.view(struct.pack("<" + fmt * len(flat), *flat)), "componentType": component,
               "count": len(values), "type": kind}
        if normalized:
            acc["normalized"] = True
        if kind == "VEC3" and component == 5126:
            acc["min"] = [min(v[k] for v in values) for k in range(3)]
            acc["max"] = [max(v[k] for v in values) for k in range(3)]
        self.doc["accessors"].append(acc)
        return len(self.doc["accessors"]) - 1

    def image(self, png, name):
        self.doc.setdefault("images", []).append({"bufferView": self.view(png), "mimeType": "image/png", "name": name})
        self.doc.setdefault("textures", []).append({"source": len(self.doc["images"]) - 1})
        return len(self.doc["textures"]) - 1

    def material(self, name, colour=(1.0, 1.0, 1.0, 1.0), texture=None, alpha="OPAQUE", double=False, unlit=False):
        # Colours are given as they're displayed; glTF keeps them linear (as Blender writes them)
        factor = [linear(c) for c in colour[:3]] + list(colour[3:])
        m = {"name": name, "pbrMetallicRoughness": {"baseColorFactor": factor}, "alphaMode": alpha}
        if texture is not None:
            m["pbrMetallicRoughness"]["baseColorTexture"] = {"index": texture}
        if double:
            m["doubleSided"] = True
        if unlit:
            m["extensions"] = {"KHR_materials_unlit": {}}
            self.doc.setdefault("extensionsUsed", ["KHR_materials_unlit"])
        self.doc["materials"].append(m)
        return len(self.doc["materials"]) - 1

    def mesh(self, name, positions, triangles, material, uvs=None, colours=None, joints=None, weights=None):
        attrs = {"POSITION": self.accessor(positions, "VEC3")}
        if uvs:
            attrs["TEXCOORD_0"] = self.accessor(uvs, "VEC2")
        if colours:
            attrs["COLOR_0"] = self.accessor([tuple(linear(c) for c in col[:3]) + tuple(col[3:]) for col in colours],
                                             "VEC4")
        if joints:
            attrs["JOINTS_0"] = self.accessor(joints, "VEC4", 5121)
        if weights:
            attrs["WEIGHTS_0"] = self.accessor(weights, "VEC4")
        prim = {"attributes": attrs, "indices": self.accessor([i for t in triangles for i in t], "SCALAR", 5123),
                "material": material}
        self.doc["meshes"].append({"name": name, "primitives": [prim]})
        return len(self.doc["meshes"]) - 1

    def node(self, name, mesh=None, children=(), translation=None, rotation=None, scale=None, skin=None):
        n = {"name": name}
        for key, value in (("mesh", mesh), ("translation", translation), ("rotation", rotation), ("scale", scale),
                           ("skin", skin)):
            if value is not None:
                n[key] = list(value) if isinstance(value, tuple) else value
        if children:
            n["children"] = list(children)
        self.doc["nodes"].append(n)
        return len(self.doc["nodes"]) - 1

    def scene(self, roots):
        self.doc["scenes"].append({"nodes": list(roots)})

    def glb(self):
        self.doc["buffers"] = [{"byteLength": len(self.blob)}]
        js = json.dumps(self.doc, separators=(",", ":")).encode()
        js += b" " * ((-len(js)) % 4)
        blob = bytes(self.blob) + bytes((-len(self.blob)) % 4)
        total = 12 + 8 + len(js) + 8 + len(blob)
        return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js +
                struct.pack("<II", len(blob), 0x004E4942) + blob)

    def gltf(self, bin_name=None):
        """(the .gltf's text, the .bin's bytes or None): its buffer a file named `bin_name`, or a data: URI"""
        import base64  # noqa: E402

        if bin_name:
            self.doc["buffers"] = [{"byteLength": len(self.blob), "uri": bin_name}]
            return json.dumps(self.doc, indent=1), bytes(self.blob)
        uri = "data:application/octet-stream;base64," + base64.b64encode(bytes(self.blob)).decode()
        self.doc["buffers"] = [{"byteLength": len(self.blob), "uri": uri}]
        return json.dumps(self.doc, indent=1), None


# A box's faces, by its corners' numbers (tri_box's), counter-clockwise seen from outside: bottom, top, -z, +x, +z, -x
BOX_QUADS = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]


def tri_box(x0, x1, y0, y1, z0, z1):
    """A box's 8 corners and 12 triangles (counter-clockwise from outside)"""
    pts = [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (x0, y1, z0), (x1, y1, z0), (x1, y1, z1),
           (x0, y1, z1)]
    return pts, [t for a, b, c, d in BOX_QUADS for t in ((a, b, c), (a, c, d))]


def statue():
    """The statue's glTF (a Gltf)"""
    g = Gltf()
    stone = g.material("Pedestal", unlit=True)
    banner = g.material("Banner", texture=g.image(write_png(None, 16, 32, emblem()), "emblem"), alpha="MASK",
                        double=True)
    gem = g.material("Gem", colour=(0.3, 0.9, 1.0, 0.55), alpha="BLEND")
    hull = g.material("stone")
    # The pedestal: 3 units square and 2 tall, lighter at the top (its vertex colours)
    pts, tris = tri_box(-1.5, 1.5, 0.0, 2.0, -1.5, 1.5)
    colours = [(0.45, 0.43, 0.40, 1.0) if p[1] == 0.0 else (0.80, 0.78, 0.72, 1.0) for p in pts]
    pedestal = g.mesh("Pedestal", pts, tris, stone, colours=colours)
    # The banner: a quad 2 wide and 4 tall on the pedestal's front, its texture's top at its top
    quad = [(-1.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 4.0, 0.0), (-1.0, 4.0, 0.0)]
    flag = g.mesh("Banner", quad, [(0, 1, 2), (0, 2, 3)], banner, uvs=[(0, 1), (1, 1), (1, 0), (0, 0)])
    # The gem: an octahedron 1 across
    oct_pts = [(0.0, 1.0, 0.0), (0.6, 0.5, 0.0), (0.0, 0.5, 0.6), (-0.6, 0.5, 0.0), (0.0, 0.5, -0.6), (0.0, 0.0, 0.0)]
    oct_tris = [(0, 2, 1), (0, 3, 2), (0, 4, 3), (0, 1, 4), (5, 1, 2), (5, 2, 3), (5, 3, 4), (5, 4, 1)]
    gem_mesh = g.mesh("Gem", oct_pts, oct_tris, gem)
    hpts, htris = tri_box(-1.5, 1.5, 0.0, 6.0, -1.5, 1.5)
    hull_mesh = g.mesh("Hull", hpts, htris, hull)
    q = (0.0, math.sin(math.radians(22.5)), 0.0, math.cos(math.radians(22.5)))  # 45 degrees about Y
    parts = [g.node("Pedestal", pedestal), g.node("Banner", flag, translation=(0.0, 2.0, 1.55)),
             g.node("Gem", gem_mesh, translation=(0.0, 6.2, 0.0), scale=(1.2, 1.2, 1.2))]
    root = g.node("Statue", children=parts, rotation=q)
    col = g.node("collision", hull_mesh)
    g.scene([root, col])
    return g


def write_statue(folder):
    """trial_statue.glb in `folder`"""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{STATUE}.glb").write_bytes(statue().glb())


def write_all(folder):
    write_crate(Path(folder) / CRATE)
    write_statue(Path(folder) / STATUE)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    write_all(sys.argv[1])
