"""
Reading models made outside the mod (in Blender, or anything that writes OBJ or glTF 2.0), with the standard library
alone (json, struct, zlib), like every tool here. Shared by tools/import_model.py (the importer), tools/modelkit.py's
imported models (what a model becomes for the game), and the skeleton and animation tools after it (6.7): never by
importing a generator.

What it reads:
- OBJ with its MTL (Wavefront): objects (`o`, or `g` when there's no `o`), positions (and the `v x y z r g b` vertex
  colours some exporters write), texture coordinates, normals, faces of any size (fanned into triangles), materials
  (`newmtl`: `Kd` colour, `d` or `Tr` alpha, `map_Kd` texture, `illum` 0 as unlit);
- glTF 2.0: a `.gltf` with its `.bin` and images beside it (or in `data:` URIs), or a `.glb`: the node tree, meshes
  (positions, normals, TEXCOORD_0, COLOR_0, JOINTS_0 and WEIGHTS_0, indices; triangles, strips and fans), materials
  (base colour and its texture, alpha mode and cutoff, double-sided, KHR_materials_unlit), textures' samplers (wrap,
  mirror, clamp; nearest or linear), skins (joints, inverse bind matrices) and animations (channels, samplers),
  sparse accessors included;
- PNG images (every colour type and bit depth, interlaced or not, with tRNS), and writes one (`write_png`).

The API (an Asset, whatever the format):

    asset = modelio.load("assets/models/crate/crate.glb")
    asset.materials   [Material]: name, colour (r, g, b, a: 0-1, as displayed: glTF's linear ones in sRGB), texture
                      (an Image or None), alpha_mode ("OPAQUE", "MASK" or "BLEND"), alpha_cutoff, double_sided,
                      unlit, wrap (s, t: "wrap", "mirror" or "clamp"), filter ("bilerp" or "point")
    asset.images      [Image]: name, width, height, pixels (row by row from the top, (r, g, b, a) of 0-255)
    asset.meshes      [Mesh]: name, primitives [Primitive]: material (index or None), positions [(x, y, z)], normals,
                      uvs ((u, v), v down from the image's top as glTF has it: OBJ's are turned to match), colours
                      ((r, g, b, a) 0-1, as displayed: glTF's linear ones in sRGB), joints and weights (four each
                      a vertex), triangles [(a, b, c)] (indices)
    asset.nodes       [Node]: name, parent, children, translation, rotation (a quaternion x, y, z, w), scale, matrix
                      (a 4x4, rows, or None), mesh, skin (indices or None); local() and asset.world(i) their matrices
    asset.roots       the scene's top nodes
    asset.skins       [Skin]: name, joints (node indices), inverse_binds (4x4 each), skeleton (a node or None)
    asset.animations  [Animation]: name, channels [Channel]: node, path ("translation", "rotation", "scale" or
                      "weights"), times (seconds), values (a tuple each), interpolation ("LINEAR", "STEP" or
                      "CUBICSPLINE": then each time has an in-tangent, a value and an out-tangent, in that order)
    asset.triangles() [Triangle] in the scene's own space (every node's transform applied; a skinned mesh as it was
                      bound): object (its node's or OBJ object's name), material (index or None), corners [Corner]
                      x3: pos, normal (unit; the face's own when the file has none), uv (or None), colour (or None)
    asset.objects()   the names of the objects (nodes with a mesh; OBJ's objects) in the file's order

Every error is a ValueError that says which file and what (a missing texture, a JPEG, an accessor out of its buffer,
a file it names outside the model file's own folder: through ../ or an absolute path). A glTF's uris are
percent-decoded (a space is %20), and only files and data: URIs are read.

Usage: modelio.py FILE   (prints what the file has: a quick look at a model before it's imported)
"""

import base64
import json
import math
import re
import struct
import sys
import urllib.parse
import zlib
from pathlib import Path


# ---------------------------------------------------------------------------------------------------------------------
# The asset


class Image:
    """A decoded image: `pixels` row by row from the top, each (r, g, b, a) of 0-255"""

    def __init__(self, name, width, height, pixels, source=None):
        self.name, self.width, self.height, self.pixels, self.source = name, width, height, pixels, source

    def __repr__(self):
        return f"Image({self.name!r}, {self.width}x{self.height})"


class Material:
    """A material as the file has it (what the game makes of it is modelkit's)"""

    def __init__(self, name, colour=(1.0, 1.0, 1.0, 1.0), texture=None, alpha_mode="OPAQUE", alpha_cutoff=0.5,
                 double_sided=False, unlit=False, wrap=("wrap", "wrap"), filter="bilerp"):
        self.name, self.colour, self.texture = name, tuple(colour), texture
        self.alpha_mode, self.alpha_cutoff, self.double_sided, self.unlit = alpha_mode, alpha_cutoff, double_sided, unlit
        self.wrap, self.filter = tuple(wrap), filter

    def __repr__(self):
        return f"Material({self.name!r}, texture={self.texture!r}, {self.alpha_mode})"


class Primitive:
    """Triangles of one material: per-vertex lists (None when the file has none) and the triangles' indices"""

    def __init__(self, material, positions, normals=None, uvs=None, colours=None, joints=None, weights=None,
                 triangles=()):
        self.material, self.positions, self.normals, self.uvs = material, positions, normals, uvs
        self.colours, self.joints, self.weights, self.triangles = colours, joints, weights, list(triangles)


class Mesh:
    def __init__(self, name, primitives):
        self.name, self.primitives = name, primitives


class Node:
    """A node of the scene's tree: its place relative to its parent (translation, rotation, scale, or a matrix), and
    what hangs on it (a mesh, a skin)"""

    def __init__(self, name, translation=(0.0, 0.0, 0.0), rotation=(0.0, 0.0, 0.0, 1.0), scale=(1.0, 1.0, 1.0),
                 matrix=None, mesh=None, skin=None, children=()):
        self.name, self.translation, self.rotation, self.scale = name, tuple(translation), tuple(rotation), tuple(scale)
        self.matrix, self.mesh, self.skin, self.children = matrix, mesh, skin, list(children)
        self.parent = None

    def local(self):
        """Its 4x4 matrix (rows) relative to its parent"""
        return self.matrix if self.matrix is not None else trs_matrix(self.translation, self.rotation, self.scale)


class Skin:
    def __init__(self, name, joints, inverse_binds, skeleton=None):
        self.name, self.joints, self.inverse_binds, self.skeleton = name, joints, inverse_binds, skeleton


class Channel:
    def __init__(self, node, path, times, values, interpolation):
        self.node, self.path, self.times, self.values, self.interpolation = node, path, times, values, interpolation


class Animation:
    def __init__(self, name, channels):
        self.name, self.channels = name, channels


class Corner:
    """A triangle's corner: its position, unit normal, texture coordinate (or None) and colour (or None)"""

    def __init__(self, pos, normal, uv, colour):
        self.pos, self.normal, self.uv, self.colour = pos, normal, uv, colour


class Triangle:
    def __init__(self, obj, material, corners):
        self.object, self.material, self.corners = obj, material, corners


class Asset:
    """A model file, read: see the module's description"""

    def __init__(self, path, kind):
        self.path, self.format = Path(path), kind
        self.materials, self.images, self.meshes, self.nodes = [], [], [], []
        self.roots, self.skins, self.animations = [], [], []

    def world(self, index):
        """Node `index`'s matrix in the scene's space (its parents' applied)"""
        m = self.nodes[index].local()
        parent = self.nodes[index].parent
        while parent is not None:
            m = mat_mul(self.nodes[parent].local(), m)
            parent = self.nodes[parent].parent
        return m

    def objects(self):
        return [n.name for n in self.nodes if n.mesh is not None]

    def triangles(self, objects=None):
        """Every triangle of every node with a mesh (of `objects`' names only, when given), in the scene's space"""
        out = []
        for i, node in enumerate(self.nodes):
            if node.mesh is None or (objects is not None and node.name not in objects):
                continue
            # A skinned mesh is drawn as it was bound: glTF ignores its node's own transform
            m = identity() if node.skin is not None else self.world(i)
            nm = normal_matrix(m)
            flip = det3(m) < 0
            for prim in self.meshes[node.mesh].primitives:
                for tri in prim.triangles:
                    pos = [mat_point(m, prim.positions[k]) for k in tri]
                    # A mirroring transform turns the faces inside out: their corners are swapped back, and the
                    # normals (through the inverse transpose) already point out
                    order = (0, 2, 1) if flip else (0, 1, 2)
                    face_n = unit(cross(sub(pos[order[1]], pos[order[0]]), sub(pos[order[2]], pos[order[0]])))
                    corners = []
                    for j in order:
                        k = tri[j]
                        n = unit(mat_dir(nm, prim.normals[k])) if prim.normals else face_n
                        corners.append(Corner(pos[j], n if any(n) else face_n,
                                              prim.uvs[k] if prim.uvs else None,
                                              prim.colours[k] if prim.colours else None))
                    out.append(Triangle(node.name, prim.material, corners))
        return out


def load(path):
    """An Asset from an OBJ, a .gltf or a .glb, by its extension"""
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".obj":
        return read_obj(path)
    if ext in (".gltf", ".glb"):
        return read_gltf(path)
    raise ValueError(f"{path}: not a model the importer reads (OBJ, .gltf or .glb)")


# ---------------------------------------------------------------------------------------------------------------------
# Maths: 4x4 matrices as lists of four rows, applied to column vectors


def identity():
    return [[1.0 if r == c else 0.0 for c in range(4)] for r in range(4)]


def mat_mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def mat_point(m, p):
    return tuple(m[r][0] * p[0] + m[r][1] * p[1] + m[r][2] * p[2] + m[r][3] for r in range(3))


def mat_dir(m, d):
    return tuple(m[r][0] * d[0] + m[r][1] * d[1] + m[r][2] * d[2] for r in range(3))


def det3(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) +
            m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


def normal_matrix(m):
    """The inverse transpose of m's 3x3 part (as a 4x4 for mat_dir), so normals stay at right angles to their faces
    under a scale that differs by axis"""
    d = det3(m)
    if abs(d) < 1e-12:
        return m
    c = [[(m[(r + 1) % 3][(k + 1) % 3] * m[(r + 2) % 3][(k + 2) % 3] -
           m[(r + 1) % 3][(k + 2) % 3] * m[(r + 2) % 3][(k + 1) % 3]) / d for k in range(3)] for r in range(3)]
    # c is the cofactor matrix over the determinant: the inverse's transpose
    out = identity()
    for r in range(3):
        for k in range(3):
            out[r][k] = c[r][k]
    return out


def trs_matrix(t, q, s):
    """A node's translation, rotation (quaternion x, y, z, w) and scale as one matrix (T * R * S)"""
    x, y, z, w = q
    r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[r[0][0] * s[0], r[0][1] * s[1], r[0][2] * s[2], t[0]],
            [r[1][0] * s[0], r[1][1] * s[1], r[1][2] * s[2], t[1]],
            [r[2][0] * s[0], r[2][1] * s[1], r[2][2] * s[2], t[2]],
            [0.0, 0.0, 0.0, 1.0]]


def sub(a, b):
    return tuple(a[i] - b[i] for i in range(3))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(v):
    length = math.sqrt(sum(x * x for x in v))
    return tuple(x / length for x in v) if length > 1e-12 else (0.0, 0.0, 0.0)


# ---------------------------------------------------------------------------------------------------------------------
# PNG


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# Adam7's passes: (x0, y0, dx, dy)
ADAM7 = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))
CHANNELS = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def read_png(source, name=None):
    """An Image from a PNG's path or bytes"""
    data = Path(source).read_bytes() if not isinstance(source, (bytes, bytearray)) else bytes(source)
    what = name or (str(source) if not isinstance(source, (bytes, bytearray)) else "a PNG")
    if data[:8] != PNG_SIGNATURE:
        raise ValueError(f"{what}: not a PNG (the importer reads PNG textures only: save it as a PNG)")
    pos, idat, palette, trns = 8, [], None, None
    width = height = depth = ctype = interlace = None
    while pos + 8 <= len(data):
        length, kind = struct.unpack_from(">I4s", data, pos)
        body = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if kind == b"IHDR":
            width, height, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            palette = [tuple(body[i:i + 3]) for i in range(0, len(body) - 2, 3)]
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    if width is None or ctype not in CHANNELS or depth not in (1, 2, 4, 8, 16):
        raise ValueError(f"{what}: a PNG this reader doesn't understand (colour type {ctype}, depth {depth})")
    if ctype == 3 and palette is None:
        raise ValueError(f"{what}: a paletted PNG with no palette")
    raw = zlib.decompress(b"".join(idat))
    channels = CHANNELS[ctype]
    bpp = max(1, depth * channels // 8)
    samples = [[None] * width for _ in range(height)]
    passes = ADAM7 if interlace else ((0, 0, 1, 1),)
    at = 0
    for x0, y0, dx, dy in passes:
        w = (width - x0 + dx - 1) // dx if width > x0 else 0
        h = (height - y0 + dy - 1) // dy if height > y0 else 0
        if not w or not h:
            continue
        stride = (w * depth * channels + 7) // 8
        prev = bytearray(stride)
        for row in range(h):
            kind = raw[at]
            line = bytearray(raw[at + 1:at + 1 + stride])
            at += 1 + stride
            _unfilter(kind, line, prev, bpp, what)
            values = _samples(line, w * channels, depth)
            for col in range(w):
                samples[y0 + row * dy][x0 + col * dx] = values[col * channels:(col + 1) * channels]
            prev = line
    top = (1 << depth) - 1
    pixels = []
    for row in samples:
        for s in row:
            pixels.append(_pixel(ctype, s, depth, top, palette, trns))
    return Image(name or (Path(source).stem if not isinstance(source, (bytes, bytearray)) else "image"), width, height,
                 pixels, None if isinstance(source, (bytes, bytearray)) else Path(source))


def _unfilter(kind, line, prev, bpp, what):
    n = len(line)
    if kind == 0:
        return
    if kind == 1:
        for i in range(bpp, n):
            line[i] = (line[i] + line[i - bpp]) & 0xFF
    elif kind == 2:
        for i in range(n):
            line[i] = (line[i] + prev[i]) & 0xFF
    elif kind == 3:
        for i in range(n):
            left = line[i - bpp] if i >= bpp else 0
            line[i] = (line[i] + ((left + prev[i]) >> 1)) & 0xFF
    elif kind == 4:
        for i in range(n):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            p = a + b - c
            pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
            line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 0xFF
    else:
        raise ValueError(f"{what}: a scanline with filter {kind} (the PNG is damaged)")


def _samples(line, count, depth):
    if depth == 8:
        return list(line[:count])
    if depth == 16:
        return [(line[2 * i] << 8) | line[2 * i + 1] for i in range(count)]
    per = 8 // depth
    mask = (1 << depth) - 1
    out = []
    for i in range(count):
        byte = line[i // per]
        shift = 8 - depth * (i % per + 1)
        out.append((byte >> shift) & mask)
    return out


def _pixel(ctype, s, depth, top, palette, trns):
    def to8(v):
        return (v * 255 + top // 2) // top if depth != 8 else v

    if ctype == 3:
        r, g, b = palette[s[0]] if s[0] < len(palette) else (0, 0, 0)
        a = trns[s[0]] if trns is not None and s[0] < len(trns) else 255
        return (r, g, b, a)
    if ctype == 0:
        a = 0 if trns is not None and len(trns) >= 2 and s[0] == struct.unpack(">H", trns[:2])[0] else 255
        v = to8(s[0])
        return (v, v, v, a)
    if ctype == 4:
        v = to8(s[0])
        return (v, v, v, to8(s[1]))
    if ctype == 2:
        a = 255
        if trns is not None and len(trns) >= 6 and tuple(s) == struct.unpack(">HHH", trns[:6]):
            a = 0
        return (to8(s[0]), to8(s[1]), to8(s[2]), a)
    return (to8(s[0]), to8(s[1]), to8(s[2]), to8(s[3]))


def write_png(path, width, height, pixels):
    """An RGBA PNG (8 bits a channel, no filters) from pixels row by row from the top, each (r, g, b, a)"""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for r, g, b, a in pixels[y * width:(y + 1) * width]:
            raw += bytes((r, g, b, a))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    data = (PNG_SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    if path is None:
        return data
    Path(path).write_bytes(data)
    return data


def srgb(c):
    """A linear colour value (0-1) as it's displayed: sRGB's transfer function. glTF's base colour factor and vertex
    colours are linear (Blender writes its colours so); the game draws its colours as they're displayed, like every
    texture (a PNG is sRGB already)"""
    c = max(0.0, min(1.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def linear(c):
    """srgb's inverse: a displayed colour value (0-1) as glTF stores it"""
    c = max(0.0, min(1.0, c))
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _inside(root, base, name, what, kind):
    """A file a model names (its MTL, a texture, a glTF's buffer), `name` from `base`: it must be inside the model
    file's own folder `root` (its subfolders too), where the user's own files are (assets/models/<name>/). One
    anywhere else (through ../, or an absolute path: what Blender writes for a texture outside the folder it exported
    to) is refused, naming it: it wouldn't be in the repository, so another checkout couldn't import the model again,
    and it could be the ROM's (decomp/extracted/), which never goes into the repository"""
    path = (Path(base) / name).resolve()
    if not path.is_relative_to(Path(root).resolve()):
        raise ValueError(f"{what}: its {kind} {name} is outside the model's folder ({root}): copy it into that folder "
                         "and name it from there (a model's files are the user's own, in its folder under "
                         "assets/models/; never anything of the ROM's)")
    return path


def _uri_name(uri, what, kind):
    """The file a glTF's uri names (not a data: one), percent-decoded as glTF's URIs are (a space is %20): a path
    beside the file, never another scheme (http:, file:...), which is refused"""
    if re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", uri):
        raise ValueError(f"{what}: its {kind}'s uri {uri} isn't a file beside the model (the importer reads files in "
                         "the model's folder and data: URIs only)")
    return urllib.parse.unquote(uri)


def _image_file(base, name, what, root=None):
    """An image a model names: a PNG beside it, in the model's folder `root` (`base` when None; anywhere else, a
    JPEG or anything else is refused, saying so)"""
    path = _inside(root if root is not None else base, base, name, what, "texture")
    if not path.exists():
        raise ValueError(f"{what}: its texture {name} isn't there ({path})")
    if path.suffix.lower() != ".png":
        raise ValueError(f"{what}: its texture {name} isn't a PNG (the importer reads PNG textures only: export it as "
                         "a PNG)")
    return read_png(path)


# ---------------------------------------------------------------------------------------------------------------------
# OBJ and MTL


def _obj_index(text, count, what):
    i = int(text)
    if i < 0:
        i += count
    else:
        i -= 1
    if not 0 <= i < count:
        raise ValueError(f"{what}: an index {text} past the {count} it has")
    return i


def read_mtl(path, images, root=None):
    """{name: Material} of an MTL file (textures read into `images`, each inside the model's folder `root`: the
    MTL's own when None)"""
    out, cur = {}, None
    for number, line in enumerate(Path(path).read_text(errors="replace").splitlines(), 1):
        words = line.split("#", 1)[0].split()
        if not words:
            continue
        key, rest = words[0], words[1:]
        what = f"{path}:{number}"
        if key == "newmtl":
            cur = Material(" ".join(rest))
            out[cur.name] = cur
        elif cur is None:
            continue
        elif key == "Kd" and len(rest) >= 3:
            cur.colour = (float(rest[0]), float(rest[1]), float(rest[2]), cur.colour[3])
        elif key == "d" and rest:
            cur.colour = cur.colour[:3] + (float(rest[-1]),)
        elif key == "Tr" and rest:
            cur.colour = cur.colour[:3] + (1.0 - float(rest[-1]),)
        elif key == "illum" and rest:
            cur.unlit = rest[0] == "0"
        elif key == "map_Kd" and rest:
            # Its options (-s, -o, -clamp...) come before the file's name, which is last
            name = rest[-1]
            if "-clamp" in rest and rest[rest.index("-clamp") + 1:rest.index("-clamp") + 2] == ["on"]:
                cur.wrap = ("clamp", "clamp")
            image = _image_file(Path(path).parent, name, what, root)
            images.append(image)
            cur.texture = image
    for m in out.values():
        if m.colour[3] < 1.0:
            m.alpha_mode = "BLEND"
    return out


def read_obj(path):
    """An Asset from an OBJ (and the MTL files it names): each object a node with a mesh of its own, its faces fanned
    into triangles, one primitive a material"""
    path = Path(path)
    asset = Asset(path, "obj")
    v, vc, vt, vn = [], [], [], []
    materials = {}
    objects = []  # (name, {material name: [corners of each triangle]})
    cur_obj, cur_mat, saw_o = None, None, False

    def obj(name):
        nonlocal cur_obj
        cur_obj = (name, {})
        objects.append(cur_obj)

    for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
        words = line.split("#", 1)[0].split()
        if not words:
            continue
        key, rest = words[0], words[1:]
        what = f"{path}:{number}"
        try:
            if key == "v":
                v.append(tuple(float(x) for x in rest[:3]))
                vc.append(tuple(float(x) for x in rest[3:6]) + (1.0,) if len(rest) >= 6 else None)
            elif key == "vt":
                u = float(rest[0])
                t = float(rest[1]) if len(rest) > 1 else 0.0
                vt.append((u, 1.0 - t))  # OBJ's v is up from the image's bottom: glTF's is down from its top
            elif key == "vn":
                vn.append(tuple(float(x) for x in rest[:3]))
            elif key == "o":
                saw_o = True
                obj(" ".join(rest) or f"object{len(objects)}")
            elif key == "g" and not saw_o:
                obj(" ".join(rest) or f"object{len(objects)}")
            elif key == "usemtl":
                cur_mat = " ".join(rest)
            elif key == "mtllib":
                lib = _inside(path.parent, path.parent, " ".join(rest), what, "materials' file")
                if not lib.exists():
                    raise ValueError(f"{what}: its materials' file {lib.name} isn't there")
                materials.update(read_mtl(lib, asset.images, path.parent))
            elif key == "f":
                if cur_obj is None:
                    obj(path.stem)
                corners = []
                for word in rest:
                    parts = (word.split("/") + ["", ""])[:3]
                    corners.append((_obj_index(parts[0], len(v), what),
                                    _obj_index(parts[1], len(vt), what) if parts[1] else None,
                                    _obj_index(parts[2], len(vn), what) if parts[2] else None))
                if len(corners) < 3:
                    raise ValueError(f"{what}: a face with {len(corners)} corners")
                tris = cur_obj[1].setdefault(cur_mat, [])
                for i in range(1, len(corners) - 1):
                    tris.append((corners[0], corners[i], corners[i + 1]))
        except (ValueError, IndexError) as e:
            if isinstance(e, ValueError) and str(e).startswith(str(path)):
                raise
            raise ValueError(f"{what}: {line.strip()!r} doesn't read ({e})") from None
    names = list(materials)
    for name, by_mat in objects:
        prims = []
        for mat_name, tris in by_mat.items():
            if mat_name is not None and mat_name not in materials:
                raise ValueError(f"{path}: the object {name} uses the material {mat_name}, which its MTL hasn't got")
            positions, uvs, normals, colours, triangles, index = [], [], [], [], [], {}
            has_uv = all(c[1] is not None for t in tris for c in t)
            has_n = all(c[2] is not None for t in tris for c in t)
            has_c = all(vc[c[0]] is not None for t in tris for c in t)
            for t in tris:
                ids = []
                for c in t:
                    key = (c[0], c[1] if has_uv else None, c[2] if has_n else None)
                    if key not in index:
                        index[key] = len(positions)
                        positions.append(v[c[0]])
                        uvs.append(vt[c[1]] if has_uv else None)
                        normals.append(vn[c[2]] if has_n else None)
                        colours.append(vc[c[0]] if has_c else None)
                    ids.append(index[key])
                triangles.append(tuple(ids))
            prims.append(Primitive(names.index(mat_name) if mat_name is not None else None, positions,
                                   normals if has_n else None, uvs if has_uv else None, colours if has_c else None,
                                   triangles=triangles))
        asset.meshes.append(Mesh(name, prims))
        asset.nodes.append(Node(name, mesh=len(asset.meshes) - 1))
    asset.materials = [materials[n] for n in names]
    asset.roots = list(range(len(asset.nodes)))
    return asset


# ---------------------------------------------------------------------------------------------------------------------
# glTF 2.0


COMPONENTS = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
TYPES = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
NORMALIZED = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}
WRAPS = {10497: "wrap", 33648: "mirror", 33071: "clamp"}
GLB_MAGIC, GLB_JSON, GLB_BIN = 0x46546C67, 0x4E4F534A, 0x004E4942


def _data_uri(uri, what):
    head, _, body = uri.partition(",")
    if ";base64" not in head:
        raise ValueError(f"{what}: a data: URI that isn't base64")
    return base64.b64decode(body)


def read_gltf(path):
    """An Asset from a .gltf (its buffers and images beside it or in data: URIs) or a .glb"""
    path = Path(path)
    raw = path.read_bytes()
    glb_bin = None
    if raw[:4] == b"glTF":
        magic, version, length = struct.unpack_from("<III", raw, 0)
        if version != 2:
            raise ValueError(f"{path}: a GLB of version {version}: only glTF 2.0 is read")
        pos, doc = 12, None
        while pos + 8 <= min(length, len(raw)):
            size, kind = struct.unpack_from("<II", raw, pos)
            body = raw[pos + 8:pos + 8 + size]
            if kind == GLB_JSON:
                doc = json.loads(body.decode("utf-8"))
            elif kind == GLB_BIN and glb_bin is None:
                glb_bin = body
            pos += 8 + size
        if doc is None:
            raise ValueError(f"{path}: a GLB with no JSON chunk")
    else:
        doc = json.loads(raw.decode("utf-8"))
    version = str(doc.get("asset", {}).get("version", ""))
    if not version.startswith("2"):
        raise ValueError(f"{path}: glTF version {version or '(none)'}: only 2.0 is read")
    for ext in doc.get("extensionsRequired", []):
        if ext not in ("KHR_materials_unlit",):
            raise ValueError(f"{path}: it requires the extension {ext}, which the importer doesn't read (export it "
                             "without: Draco compression, for one, is refused)")
    asset = Asset(path, "gltf")
    buffers = []
    for i, b in enumerate(doc.get("buffers", [])):
        what = f"{path}: buffer {i}"
        if "uri" not in b:
            if glb_bin is None:
                raise ValueError(f"{what} has no uri and the file no binary chunk")
            buffers.append(glb_bin)
        elif b["uri"].startswith("data:"):
            buffers.append(_data_uri(b["uri"], what))
        else:
            file = _inside(path.parent, path.parent, _uri_name(b["uri"], what, "buffer"), what, "buffer")
            if not file.exists():
                raise ValueError(f"{what}: its file {b['uri']} isn't there")
            buffers.append(file.read_bytes())
    views = doc.get("bufferViews", [])

    def view_bytes(index, what):
        bv = views[index]
        buf = buffers[bv["buffer"]]
        start = bv.get("byteOffset", 0)
        end = start + bv["byteLength"]
        if end > len(buf):
            raise ValueError(f"{path}: {what}: its buffer view {index} runs past its buffer")
        return buf[start:end], bv.get("byteStride")

    accessors = doc.get("accessors", [])
    cache = {}

    def accessor(index):
        if index in cache:
            return cache[index]
        acc = accessors[index]
        what = f"accessor {index}"
        fmt, size = COMPONENTS[acc["componentType"]]
        n = TYPES[acc["type"]]
        count = acc["count"]
        norm = acc.get("normalized", False)
        if "bufferView" in acc:
            data, stride = view_bytes(acc["bufferView"], what)
            off = acc.get("byteOffset", 0)
            stride = stride or size * n
            if count and off + (count - 1) * stride + size * n > len(data):
                raise ValueError(f"{path}: {what} runs past its buffer view")
            values = [struct.unpack_from("<" + fmt * n, data, off + i * stride) for i in range(count)]
        else:
            values = [(0,) * n for _ in range(count)]
        sparse = acc.get("sparse")
        if sparse:
            idx_data, _ = view_bytes(sparse["indices"]["bufferView"], what + "'s sparse indices")
            ifmt, isize = COMPONENTS[sparse["indices"]["componentType"]]
            ioff = sparse["indices"].get("byteOffset", 0)
            val_data, _ = view_bytes(sparse["values"]["bufferView"], what + "'s sparse values")
            voff = sparse["values"].get("byteOffset", 0)
            values = list(values)
            for k in range(sparse["count"]):
                at = struct.unpack_from("<" + ifmt, idx_data, ioff + k * isize)[0]
                values[at] = struct.unpack_from("<" + fmt * n, val_data, voff + k * size * n)
        if norm and acc["componentType"] in NORMALIZED:
            top = NORMALIZED[acc["componentType"]]
            values = [tuple(max(-1.0, x / top) for x in v) for v in values]
        cache[index] = values
        return values

    # Images and textures
    for i, img in enumerate(doc.get("images", [])):
        what = f"{path}: image {i} ({img.get('name') or img.get('uri') or 'embedded'})"
        mime = img.get("mimeType", "")
        if "bufferView" in img:
            data, _ = view_bytes(img["bufferView"], what)
            if mime and mime != "image/png":
                asset.images.append(ValueError(f"{what} is {mime}: the importer reads PNG textures only"))
                continue
            asset.images.append(read_png(data, img.get("name") or f"image{i}"))
        elif img.get("uri", "").startswith("data:"):
            if not img["uri"].startswith("data:image/png"):
                asset.images.append(ValueError(f"{what} isn't a PNG: the importer reads PNG textures only"))
                continue
            asset.images.append(read_png(_data_uri(img["uri"], what), img.get("name") or f"image{i}"))
        elif "uri" in img:
            try:
                asset.images.append(_image_file(path.parent, _uri_name(img["uri"], what, "image"), what))
            except ValueError as e:
                asset.images.append(e)
        else:
            asset.images.append(ValueError(f"{what} has neither a uri nor a buffer view"))
    samplers = doc.get("samplers", [])
    textures = doc.get("textures", [])

    for i, m in enumerate(doc.get("materials", [])):
        pbr = m.get("pbrMetallicRoughness", {})
        factor = tuple(pbr.get("baseColorFactor", (1.0, 1.0, 1.0, 1.0)))
        mat = Material(m.get("name") or f"material{i}", tuple(srgb(c) for c in factor[:3]) + tuple(factor[3:]),
                       None, m.get("alphaMode", "OPAQUE"), m.get("alphaCutoff", 0.5), m.get("doubleSided", False),
                       "KHR_materials_unlit" in m.get("extensions", {}))
        tex_ref = pbr.get("baseColorTexture")
        if tex_ref is not None:
            if tex_ref.get("texCoord", 0) != 0:
                raise ValueError(f"{path}: the material {mat.name}'s texture uses TEXCOORD_{tex_ref['texCoord']}: "
                                 "only the first set of texture coordinates is read")
            tex = textures[tex_ref["index"]]
            image = asset.images[tex["source"]] if "source" in tex else None
            if isinstance(image, ValueError):
                raise ValueError(f"the material {mat.name}: {image}")
            mat.texture = image
            sampler = samplers[tex["sampler"]] if "sampler" in tex else {}
            mat.wrap = (WRAPS.get(sampler.get("wrapS", 10497), "wrap"), WRAPS.get(sampler.get("wrapT", 10497), "wrap"))
            mat.filter = "point" if sampler.get("magFilter") == 9728 else "bilerp"
        asset.materials.append(mat)
    asset.images = [img for img in asset.images if isinstance(img, Image)]

    # Meshes
    for i, mesh in enumerate(doc.get("meshes", [])):
        prims = []
        for j, p in enumerate(mesh.get("primitives", [])):
            what = f"{path}: mesh {mesh.get('name') or i}, primitive {j}"
            mode = p.get("mode", 4)
            attrs = p.get("attributes", {})
            if "POSITION" not in attrs:
                raise ValueError(f"{what} has no positions")
            if mode not in (4, 5, 6):
                continue  # Points and lines: nothing the game draws as a model
            positions = [tuple(x) for x in accessor(attrs["POSITION"])]
            count = len(positions)

            def attr(key, size):
                if key not in attrs:
                    return None
                vals = accessor(attrs[key])
                if len(vals) != count:
                    raise ValueError(f"{what}: its {key} has {len(vals)} values for {count} positions")
                return [tuple(v[:size]) if len(v) >= size else tuple(v) + (1.0,) for v in vals]

            colours = attr("COLOR_0", 4)
            if colours is not None and accessors[attrs["COLOR_0"]]["componentType"] not in (5126, 5121, 5123):
                raise ValueError(f"{what}: its colours are of a kind glTF doesn't allow")
            if colours is not None:
                colours = [tuple(srgb(c) for c in v[:3]) + tuple(v[3:]) for v in colours]
            idx = [v[0] for v in accessor(p["indices"])] if "indices" in p else list(range(count))
            if mode == 4:
                tris = [tuple(idx[k:k + 3]) for k in range(0, len(idx) - 2, 3)]
            elif mode == 5:
                tris = [(idx[k], idx[k + 1], idx[k + 2]) if k % 2 == 0 else (idx[k + 1], idx[k], idx[k + 2])
                        for k in range(len(idx) - 2)]
            else:
                tris = [(idx[0], idx[k], idx[k + 1]) for k in range(1, len(idx) - 1)]
            for t in tris:
                if any(not 0 <= k < count for k in t):
                    raise ValueError(f"{what}: an index past its {count} vertices")
            tris = [t for t in tris if len(set(t)) == 3]
            prims.append(Primitive(p.get("material"), positions, attr("NORMAL", 3), attr("TEXCOORD_0", 2), colours,
                                   attr("JOINTS_0", 4), attr("WEIGHTS_0", 4), tris))
        asset.meshes.append(Mesh(mesh.get("name") or f"mesh{i}", prims))

    # The node tree
    for i, n in enumerate(doc.get("nodes", [])):
        matrix = None
        if "matrix" in n:
            c = n["matrix"]  # column-major
            matrix = [[c[col * 4 + row] for col in range(4)] for row in range(4)]
        asset.nodes.append(Node(n.get("name") or f"node{i}", n.get("translation", (0.0, 0.0, 0.0)),
                                n.get("rotation", (0.0, 0.0, 0.0, 1.0)), n.get("scale", (1.0, 1.0, 1.0)), matrix,
                                n.get("mesh"), n.get("skin"), n.get("children", ())))
    for i, n in enumerate(asset.nodes):
        for c in n.children:
            if asset.nodes[c].parent is not None:
                raise ValueError(f"{path}: node {c} has two parents")
            asset.nodes[c].parent = i
    scenes = doc.get("scenes", [])
    if scenes:
        asset.roots = list(scenes[doc.get("scene", 0)].get("nodes", []))
    else:
        asset.roots = [i for i, n in enumerate(asset.nodes) if n.parent is None]
    # Only what hangs from the scene's roots is drawn: a node outside it is dropped (as a viewer would)
    reached, todo = set(), list(asset.roots)
    while todo:
        k = todo.pop()
        if k not in reached:
            reached.add(k)
            todo += asset.nodes[k].children
    for k, n in enumerate(asset.nodes):
        if k not in reached:
            n.mesh = None

    for i, s in enumerate(doc.get("skins", [])):
        binds = accessor(s["inverseBindMatrices"]) if "inverseBindMatrices" in s else [None] * len(s["joints"])
        binds = [[[b[col * 4 + row] for col in range(4)] for row in range(4)] if b else identity() for b in binds]
        asset.skins.append(Skin(s.get("name") or f"skin{i}", list(s["joints"]), binds, s.get("skeleton")))
    for i, a in enumerate(doc.get("animations", [])):
        channels = []
        for ch in a.get("channels", []):
            target = ch.get("target", {})
            if "node" not in target:
                continue
            sampler = a["samplers"][ch["sampler"]]
            times = [t[0] for t in accessor(sampler["input"])]
            channels.append(Channel(target["node"], target["path"], times, accessor(sampler["output"]),
                                    sampler.get("interpolation", "LINEAR")))
        asset.animations.append(Animation(a.get("name") or f"animation{i}", channels))
    return asset


# ---------------------------------------------------------------------------------------------------------------------


def describe(asset):
    """What a file has, in lines (modelio.py FILE)"""
    out = [f"{asset.path}: {asset.format.upper()}"]
    tris = asset.triangles()
    if tris:
        lo = [min(c.pos[k] for t in tris for c in t.corners) for k in range(3)]
        hi = [max(c.pos[k] for t in tris for c in t.corners) for k in range(3)]
        out.append(f"  {len(tris)} triangles, from ({', '.join(f'{v:g}' for v in lo)}) to "
                   f"({', '.join(f'{v:g}' for v in hi)}) in the file's units")
    out.append(f"  objects: {', '.join(asset.objects()) or '(none)'}")
    for i, m in enumerate(asset.materials):
        used = sum(1 for t in tris if t.material == i)
        tex = f", texture {m.texture.name} {m.texture.width}x{m.texture.height}" if m.texture else ""
        out.append(f"  material {m.name}: colour ({', '.join(f'{c:.2f}' for c in m.colour)}){tex}, {m.alpha_mode}"
                   + (", unlit" if m.unlit else "") + (", double-sided" if m.double_sided else "")
                   + f", {used} triangles")
    if asset.skins:
        out.append(f"  skins: {', '.join(f'{s.name} ({len(s.joints)} joints)' for s in asset.skins)}")
    if asset.animations:
        out.append("  animations: " + ", ".join(
            f"{a.name} ({max((c.times[-1] for c in a.channels if c.times), default=0):.2f} s)"
            for a in asset.animations))
    return out


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        print("\n".join(describe(load(sys.argv[1]))))
    except ValueError as e:
        sys.exit(f"error: {e}")
