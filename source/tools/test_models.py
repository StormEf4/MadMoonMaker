#!/usr/bin/env python3
"""
The model importer's own tests, with no ROM (scripts/check.sh runs them): models made here, never anything of the
ROM's.

- tools/modelio.py's readers: PNGs of every colour type the reader takes (paletted with tRNS, grey of 16 bits,
  interlaced, every scanline filter), OBJ with its MTL, glTF as a .glb, as a .gltf with its .bin and its PNG beside
  it, and with data: URIs (the same triangles each way), the node tree's transforms, a sparse accessor, a skin and an
  animation (what 6.7 reads);
- tools/texkit.py's N64 texture formats: each encoder's bytes, the format chosen, TMEM's limits, the palettes;
- tools/modelkit.py's import (and tools/import_model.py's C): batches of at most 32 vertices, a texture's load, and
  each refusal naming what it refuses: a texture past TMEM or not a power of two, a vertex past s16, texture
  coordinates past what a face holds, a JPEG, a collision material that isn't a surface preset, an extension the
  reader doesn't take.
- tools/modelkit.py's painting (paint): details painted into a mesh cover its surface exactly (its area, every side
  two triangles': no crack, no T-junction), carry its normals and are their layers' colours where their outlines are;
  a layer of no colour (None) leaves a hole where its outline is, a band 'around' an upright line off the middle is
  painted all the way round that line, and an outline that isn't convex, or a view it hasn't, is refused.
- tools/check_layers.py: a model with an eye laid a hair over its head is refused, naming the display list and the
  two colours; the same eye painted in, or stood well off the head, passes.
- tools/modelkit.py's ground and cave pieces: a grid's cells face up (a ring's too, one cell more a row) and an uneven
  grid is refused; a face wound the other way keeps its first point; a ring, a disc and its outline lie flat and face
  up at their radii; a tube's faces face out from its path, its tip triangles; a ridge's two slopes a stretch face
  out from the surface, one each side.

Usage: tools/test_models.py
"""

import json
import math
import re
import struct
import sys
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "trial"))
import check_layers  # noqa: E402
import import_model  # noqa: E402
import modelio  # noqa: E402
import modelkit  # noqa: E402
import texkit  # noqa: E402
import trial_models  # noqa: E402

FAILS = []


def check(cond, what):
    if not cond:
        FAILS.append(what)
        print(f"FAILED: {what}")


def refuses(fn, words, what):
    """fn() raises ValueError whose message has every one of `words`"""
    try:
        fn()
    except ValueError as e:
        msg = str(e)
        check(all(w in msg for w in words), f"{what}: the refusal says {words} ({msg})")
        return
    check(False, f"{what}: not refused")


# ---------------------------------------------------------------------------------------------------------------------
# PNG


def png(width, height, ctype, depth, rows, palette=None, trns=None, interlace=False):
    """A PNG from rows of samples (each row a list of samples, channels interleaved), each scanline with a filter of its
    own (0 to 4 in turn), Adam7 when interlaced"""
    channels = modelio.CHANNELS[ctype]
    bpp = max(1, depth * channels // 8)

    def pack(samples):
        if depth == 8:
            return bytes(samples)
        if depth == 16:
            return b"".join(struct.pack(">H", v) for v in samples)
        out, per = bytearray(), 8 // depth
        for i in range(0, len(samples), per):
            byte = 0
            for k, v in enumerate(samples[i:i + per]):
                byte |= v << (8 - depth * (k + 1))
            out.append(byte)
        return bytes(out)

    def filtered(lines):
        out, prev, kind = bytearray(), None, 0
        for line in lines:
            prev = prev or bytes(len(line))
            f = bytearray(len(line))
            for i in range(len(line)):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                if kind == 0:
                    pred = 0
                elif kind == 1:
                    pred = a
                elif kind == 2:
                    pred = b
                elif kind == 3:
                    pred = (a + b) >> 1
                else:
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pred = a if pa <= pb and pa <= pc else b if pb <= pc else c
                f[i] = (line[i] - pred) & 0xFF
            out += bytes([kind]) + f
            prev, kind = line, (kind + 1) % 5
        return out

    if interlace:
        raw = bytearray()
        for x0, y0, dx, dy in modelio.ADAM7:
            sub = [[s for x in range(x0, width, dx) for s in rows[y][x * channels:(x + 1) * channels]]
                   for y in range(y0, height, dy)]
            if sub and sub[0]:
                raw += filtered([pack(r) for r in sub])
    else:
        raw = filtered([pack(r) for r in rows])

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    data = modelio.PNG_SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, ctype, 0, 0,
                                                              1 if interlace else 0))
    if palette:
        data += chunk(b"PLTE", b"".join(bytes(c) for c in palette))
    if trns is not None:
        data += chunk(b"tRNS", trns)
    return data + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b"")


def test_png():
    # RGBA, as write_png writes it
    pixels = [((x * 40) & 255, (y * 50) & 255, (x * y * 9) & 255, 255 if (x + y) % 3 else 0)
              for y in range(5) for x in range(6)]
    img = modelio.read_png(modelio.write_png(None, 6, 5, pixels), "rgba")
    check((img.width, img.height) == (6, 5) and img.pixels == pixels, "an RGBA PNG read back")
    # Paletted, 4 bits, with tRNS, every filter
    pal = [(0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255), (250, 250, 250)]
    rows = [[(x + y) % 5 for x in range(7)] for y in range(6)]
    img = modelio.read_png(png(7, 6, 3, 4, rows, pal, bytes([0, 255, 128])), "paletted")
    want = [pal[i] + ((0, 255, 128)[i] if i < 3 else 255,) for r in rows for i in r]
    check(img.pixels == want, "a paletted 4-bit PNG with tRNS, every scanline filter")
    # Grey, 16 bits
    rows = [[(x * 9000 + y * 300) & 0xFFFF for x in range(5)] for y in range(4)]
    img = modelio.read_png(png(5, 4, 0, 16, rows), "grey16")
    want = [(v * 255 + 32767) // 65535 for r in rows for v in r]
    check([p[0] for p in img.pixels] == want and all(p[0] == p[1] == p[2] and p[3] == 255 for p in img.pixels),
          "a 16-bit grey PNG")
    # Grey and alpha, interlaced (Adam7)
    rows = [[v for x in range(11) for v in ((x * 23 + y * 7) & 255, (x * 11) & 255)] for y in range(9)]
    img = modelio.read_png(png(11, 9, 4, 8, rows, interlace=True), "interlaced")
    want = [(r[2 * x], r[2 * x], r[2 * x], r[2 * x + 1]) for r in rows for x in range(11)]
    check(img.pixels == want, "an interlaced grey-and-alpha PNG")
    refuses(lambda: modelio.read_png(b"\xff\xd8\xff\xe0JFIF", "a.jpg"), ["a.jpg", "PNG"], "a JPEG's bytes")


# ---------------------------------------------------------------------------------------------------------------------
# OBJ and glTF


def test_obj(tmp):
    trial_models.write_crate(tmp / "crate")
    asset = modelio.load(tmp / "crate/trial_crate.obj")
    tris = asset.triangles()
    check(len(tris) == 24 and asset.objects() == ["Crate", "collision"], f"the crate's triangles ({len(tris)})")
    check([m.name for m in asset.materials] == ["Planks", "wood"] and asset.materials[0].texture.width == 32,
          "the crate's materials and texture")
    uvs = {c.uv for t in tris if t.object == "Crate" for c in t.corners}
    check(uvs == {(0.0, 1.0), (1.0, 1.0), (1.0, 0.0), (0.0, 0.0)}, f"OBJ's texture coordinates turned to glTF's ({uvs})")
    normals = {tuple(round(v, 3) for v in t.corners[0].normal) for t in tris}
    check(len(normals) == 6 and (0.0, 1.0, 0.0) in normals and (0.0, -1.0, 0.0) in normals,
          f"the crate's faces wound outward ({sorted(normals)})")
    # A face past the indices it has, and a missing texture, are refused naming the line
    (tmp / "bad.obj").write_text("v 0 0 0\nv 1 0 0\nf 1 2 3\n")
    refuses(lambda: modelio.load(tmp / "bad.obj"), ["bad.obj:3", "index"], "an OBJ face past its vertices")
    (tmp / "jpeg.mtl").write_text("newmtl Stone\nmap_Kd stone.jpg\n")
    (tmp / "stone.jpg").write_bytes(b"\xff\xd8\xff")
    (tmp / "jpeg.obj").write_text("mtllib jpeg.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl Stone\nf 1 2 3\n")
    refuses(lambda: modelio.load(tmp / "jpeg.obj"), ["stone.jpg", "PNG"], "an OBJ's JPEG texture")


def test_gltf(tmp):
    g = trial_models.statue()
    (tmp / "statue.glb").write_bytes(g.glb())
    text, blob = trial_models.statue().gltf("statue.bin")
    (tmp / "statue.gltf").write_text(text)
    (tmp / "statue.bin").write_bytes(blob)
    text, _ = trial_models.statue().gltf()
    (tmp / "statue_uri.gltf").write_text(text)
    shapes = []
    for name in ("statue.glb", "statue.gltf", "statue_uri.gltf"):
        asset = modelio.load(tmp / name)
        shapes.append(sorted(tuple(round(v, 4) for c in t.corners for v in c.pos) for t in asset.triangles()))
    check(shapes[0] == shapes[1] == shapes[2] and len(shapes[0]) == 34, "a glTF as .glb, .gltf + .bin and data: URIs")
    asset = modelio.load(tmp / "statue.glb")
    xs = [c.pos[0] for t in asset.triangles() if t.object == "Pedestal" for c in t.corners]
    check(abs(max(xs) - 1.5 * 2 ** 0.5) < 1e-6, f"the statue's node turned 45 degrees ({max(xs)})")
    gem = [c.pos[1] for t in asset.triangles() if t.object == "Gem" for c in t.corners]
    check(abs(max(gem) - 7.4) < 1e-6 and abs(min(gem) - 6.2) < 1e-6, f"a child node moved and scaled ({gem[:3]})")
    m = {mat.name: mat for mat in asset.materials}
    check(m["Pedestal"].unlit and m["Banner"].alpha_mode == "MASK" and m["Banner"].double_sided and
          m["Gem"].alpha_mode == "BLEND" and m["Banner"].texture.width == 16, "the statue's materials")
    cols = {c.colour for t in asset.triangles() if t.object == "Pedestal" for c in t.corners}
    check(len(cols) == 2, f"vertex colours ({cols})")
    # glTF's colours are linear (as Blender writes them): drawn as they're displayed, Blender's default base colour
    # (0.8 linear) as 231 and a vertex painted #808080 (0.214 linear, here as normalized bytes) as 128
    g = trial_models.Gltf()
    mat = g.material("Paint")
    g.doc["materials"][mat]["pbrMetallicRoughness"]["baseColorFactor"] = [0.8, 0.8, 0.8, 1.0]
    mesh = g.mesh("Tri", [(0, 0, 0), (1, 0, 0), (0, 1, 0)], [(0, 1, 2)], mat)
    g.doc["meshes"][mesh]["primitives"][0]["attributes"]["COLOR_0"] = g.accessor([(55, 55, 55, 255)] * 3, "VEC4",
                                                                                5121, True)
    g.scene([g.node("Tri", mesh)])
    (tmp / "paint.glb").write_bytes(g.glb())
    asset = modelio.load(tmp / "paint.glb")
    got = (round(asset.materials[0].colour[0] * 255), round(asset.triangles()[0].corners[0].colour[0] * 255))
    check(got == (231, 128), f"glTF's linear colours as they're displayed ({got})")
    # A skin, an animation and a sparse accessor (what 6.7 reads)
    g = trial_models.Gltf()
    mat = g.material("Skin")
    mesh = g.mesh("Arm", [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)], [(0, 1, 2), (1, 3, 2)], mat,
                  joints=[(0, 0, 0, 0), (0, 0, 0, 0), (1, 0, 0, 0), (1, 0, 0, 0)],
                  weights=[(1.0, 0.0, 0.0, 0.0)] * 4)
    bone2 = g.node("Forearm", translation=(0.0, 1.0, 0.0))
    bone1 = g.node("Upper", children=[bone2])
    binds = g.accessor([tuple(float(v) for v in (1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, -k, 0, 1)) for k in (0, 1)],
                       "MAT4")
    g.doc["skins"] = [{"name": "Rig", "joints": [bone1, bone2], "inverseBindMatrices": binds}]
    arm = g.node("Arm", mesh, skin=0)
    times = g.accessor([0.0, 0.5, 1.0], "SCALAR")
    quats = g.accessor([(0.0, 0.0, 0.0, 1.0), (0.0, 0.0, 0.3826834, 0.9238795), (0.0, 0.0, 0.0, 1.0)], "VEC4")
    g.doc["animations"] = [{"name": "Wave", "samplers": [{"input": times, "output": quats}],
                            "channels": [{"sampler": 0, "target": {"node": bone2, "path": "rotation"}}]}]
    # A sparse accessor: the first position moved to (5, 5, 5)
    pos_acc = g.doc["meshes"][0]["primitives"][0]["attributes"]["POSITION"]
    idx_view = g.view(struct.pack("<H", 0) + b"\0\0")
    val_view = g.view(struct.pack("<3f", 5.0, 5.0, 5.0))
    g.doc["accessors"][pos_acc]["sparse"] = {"count": 1, "indices": {"bufferView": idx_view, "componentType": 5123},
                                             "values": {"bufferView": val_view}}
    g.scene([bone1, arm])
    (tmp / "rig.glb").write_bytes(g.glb())
    asset = modelio.load(tmp / "rig.glb")
    skin = asset.skins[0]
    check(skin.name == "Rig" and [asset.nodes[j].name for j in skin.joints] == ["Upper", "Forearm"] and
          abs(skin.inverse_binds[1][1][3] + 1.0) < 1e-6, "a skin's joints and inverse bind matrices")
    ch = asset.animations[0].channels[0]
    check(asset.animations[0].name == "Wave" and asset.nodes[ch.node].name == "Forearm" and ch.path == "rotation" and
          ch.times == [0.0, 0.5, 1.0] and abs(ch.values[1][2] - 0.3826834) < 1e-6, "an animation's channel")
    prim = asset.meshes[0].primitives[0]
    check(prim.positions[0] == (5.0, 5.0, 5.0) and prim.joints[2] == (1, 0, 0, 0), "a sparse accessor, the joints")
    check(abs(asset.world(bone2)[1][3] - 1.0) < 1e-6 and asset.nodes[bone2].parent == bone1, "the node tree")
    # A glTF that needs Draco is refused, naming the extension
    doc = json.loads(trial_models.statue().gltf()[0])
    doc["extensionsRequired"] = ["KHR_draco_mesh_compression"]
    (tmp / "draco.gltf").write_text(json.dumps(doc))
    refuses(lambda: modelio.load(tmp / "draco.gltf"), ["KHR_draco_mesh_compression"], "a glTF that needs Draco")
    # A glTF's uris are percent-decoded: Blender writes a space in a file's name as %20
    text, blob = trial_models.statue().gltf("my%20statue.bin")
    (tmp / "spaced").mkdir()
    (tmp / "spaced/my statue.gltf").write_text(text)
    (tmp / "spaced/my statue.bin").write_bytes(blob)
    check(len(modelio.load(tmp / "spaced/my statue.gltf").triangles()) == 34, "a glTF's %20 uri")
    # Every file a model names is inside its own folder: never through ../ or an absolute path (it wouldn't be in
    # the repository, and could be the ROM's)
    (tmp / "inner").mkdir()
    (tmp / "inner/out.gltf").write_text(trial_models.statue().gltf("../statue.bin")[0])
    refuses(lambda: modelio.load(tmp / "inner/out.gltf"), ["buffer", "../statue.bin", "outside the model's folder"],
            "a glTF's buffer outside its folder")
    (tmp / "inner/web.gltf").write_text(trial_models.statue().gltf("https://example.com/statue.bin")[0])
    refuses(lambda: modelio.load(tmp / "inner/web.gltf"), ["https://example.com/statue.bin", "isn't a file"],
            "a glTF's uri of another scheme")
    modelio.write_png(tmp / "far.png", 4, 4, [(9, 9, 9, 255)] * 16)
    for name in ("../far.png", str((tmp / "far.png").resolve())):
        (tmp / "inner/far.mtl").write_text(f"newmtl Far\nmap_Kd {name}\n")
        (tmp / "inner/far.obj").write_text("mtllib far.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl Far\nf 1 2 3\n")
        refuses(lambda: modelio.load(tmp / "inner/far.obj"), ["texture", name, "outside the model's folder"],
                f"an MTL's texture outside the model's folder ({name})")
    (tmp / "inner/up.obj").write_text("mtllib ../up.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n")
    (tmp / "up.mtl").write_text("newmtl Up\n")
    refuses(lambda: modelio.load(tmp / "inner/up.obj"), ["materials' file", "../up.mtl", "outside"],
            "an OBJ's MTL outside its folder")


# ---------------------------------------------------------------------------------------------------------------------
# Texture formats


def test_texkit():
    red = [(255, 0, 0, 255)] * 16
    data, pal = texkit.encode_texture("RGBA16", red, 4, 4)
    check(data[:2] == b"\xf8\x01" and len(data) == 32 and pal is None, "RGBA16")
    grey = [(v, v, v, 255 if v > 100 else 0) for v in range(0, 256, 16)]
    check(texkit.encode_texture("I8", grey, 16, 1)[0] == bytes(range(0, 256, 16)), "I8")
    check(texkit.encode_texture("I4", grey, 16, 1)[0][:2] == bytes([0x01, 0x23]), "I4")
    check(texkit.encode_texture("IA8", grey, 16, 1)[0][6] == 0x60 and texkit.encode_texture("IA8", grey, 16, 1)[0][7]
          == 0x7F, "IA8")
    check(texkit.encode_texture("IA16", grey, 16, 1)[0][-2:] == bytes([240, 255]), "IA16")
    check(texkit.encode_texture("IA4", grey, 16, 1)[0][-1] == ((7 << 1 | 1) << 4 | (7 << 1 | 1)), "IA4")
    check(texkit.encode_texture("RGBA32", red[:4], 4, 1)[0] == bytes([255, 0, 0, 255]) * 4, "RGBA32")
    many = [((x * 16) & 255, (y * 16) & 255, 128, 255) for y in range(16) for x in range(16)]
    data, pal = texkit.encode_texture("CI4", many, 16, 16)
    check(len(data) == 128 and len(pal) == 32, "CI4: 4 bits a texel, a palette of 16 (quantized)")
    data, pal = texkit.encode_texture("CI8", many, 16, 16)
    check(len(data) == 256 and len(pal) == 512 and len(set(data)) > 16, "CI8: a palette of 256")
    check(texkit.choose_format(grey, 16, 1) in ("IA8", "IA4"), f"grey with alpha: IA ({texkit.choose_format(grey, 16, 1)})")
    check(texkit.choose_format([(9, 9, 9, 255)] * 64, 8, 8) == "I8", "grey: I8")
    check(texkit.choose_format([(9, 9, 9, 255)] * 64, 8, 8, alpha_used=True) == "IA16",
          "grey and opaque on a cut-out or see-through material: IA (an I texel's alpha is its brightness)")
    check(texkit.choose_format(red * 16, 16, 16) == "CI4", "a few colours: CI4")
    check(texkit.choose_format(many * 8, 64, 32) == "RGBA16", "many colours: RGBA16")
    check(texkit.choose_format(many * 16, 64, 64) == "CI4", f"many colours, too big for RGBA16 or CI8: CI4 "
          f"({texkit.choose_format(many * 16, 64, 64)})")
    refuses(lambda: texkit.check_texture("RGBA16", 64, 64, "big"), ["big", "8192", "4096"], "past TMEM")
    refuses(lambda: texkit.check_texture("CI8", 64, 64, "ci8"), ["ci8", "2048", "palette"], "a paletted one past 2 KB")
    refuses(lambda: texkit.check_texture("I8", 48, 32, "odd"), ["odd", "48", "powers of two"], "not a power of two")
    refuses(lambda: texkit.check_texture("I4", 8, 8, "thin"), ["thin", "16 wide"], "a row under a TMEM word")
    for fmt in texkit.FORMATS:
        if fmt not in ("RGBA32",):
            texkit.check_texture(fmt, 32, 32, fmt)


# ---------------------------------------------------------------------------------------------------------------------
# The import


def model(tmp, name, source, output="overlay", actor="Obj_Test", **more):
    m = modelkit.Model(source, more.pop("scale", 10), output, actor, **more)
    m.name, m.root = name, tmp
    return m


def test_import(tmp):
    trial_models.write_all(tmp / "assets/models")
    crate = model(tmp, "crate", "assets/models/trial_crate/trial_crate.obj")
    imp = modelkit.imported(crate)
    check(imp.triangle_count() == 12 and len(imp.collision) == 1 and imp.collision[0][0] == "wood",
          "the crate imported, its collision the collision object's, its material's name its preset")
    check(imp.textures[0].format == "CI4" and imp.bounds == ((-200, 0, -200), (200, 400, 200)),
          f"its texture CI4, its bounds in model units ({imp.textures[0].format}, {imp.bounds})")
    text = import_model.overlay_c(crate)
    check("gsDPLoadTLUT_pal16(0, sCrateTex0)" not in text and "gsDPLoadTLUT_pal16(0, sCratePal0)" in text and
          "gsDPLoadTextureBlock_4b(sCrateTex0, G_IM_FMT_CI, 32, 32" in text and "static Gfx sCrateXluDL[]" in text,
          "the crate's C: its palette and texture loaded, an empty see-through list")
    statue = model(tmp, "statue", "assets/models/trial_statue/trial_statue.glb", "object", None)
    text = import_model.object_c(statue)
    check("Gfx gModStatueXluDL[]" in text and "G_RM_AA_ZB_TEX_EDGE2" in text and "G_RM_AA_ZB_XLU_SURF2" in text and
          "static" not in text.split("#include")[-1], "the statue's object: cut-out and see-through faces, all global")
    header = import_model.object_h(statue)
    check("#define OBJECT_MOD_STATUE_SCALE 0.1f" in header and "extern Gfx gModStatueDL[];" in header and
          "extern CollisionHeader gModStatueCol;" in header, "the object's header")
    # Batches of at most 32 vertices, every triangle's index within its batch
    g = trial_models.Gltf()
    pts, tris = [], []
    for i in range(40):
        for j in range(5):
            pts.append((i * 0.5, j * 0.5, (i * j) % 3 * 0.1))
    for i in range(39):
        for j in range(4):
            a = i * 5 + j
            tris += [(a, a + 5, a + 1), (a + 1, a + 5, a + 6)]
    mesh = g.mesh("Sheet", pts, tris, g.material("Sheet"))
    g.scene([g.node("Sheet", mesh)])
    (tmp / "assets/models/sheet.glb").write_bytes(g.glb())
    text = import_model.overlay_c(model(tmp, "sheet", "assets/models/sheet.glb"))
    loads = [int(n) for n in re.findall(r"gsSPVertex\(&sSheetVtx\[\d+\], (\d+), 0\)", text)]
    ids = [int(v) for args in re.findall(r"gsSP[12]Triangles?\(([^)]*)\)", text) for v in args.split(",")]
    check(len(loads) > 3 and max(loads) <= 32 and max(ids) < 32, f"batches of 32 vertices ({loads})")
    # The refusals, each naming what it refuses
    big = [(x * 3 & 255, y * 5 & 255, 9, 255) for y in range(128) for x in range(128)]
    modelio.write_png(tmp / "assets/models/big.png", 128, 128, big)
    (tmp / "assets/models/big.mtl").write_text("newmtl Huge\nmap_Kd big.png\n")
    (tmp / "assets/models/big.obj").write_text("mtllib big.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 0 1\n"
                                               "usemtl Huge\nf 1/1 2/2 3/3\n")
    refuses(lambda: modelkit.imported(model(tmp, "big", "assets/models/big.obj")), ["Huge", "big", "128x128"],
            "a texture past TMEM")
    refuses(lambda: modelkit.imported(model(tmp, "far", "assets/models/trial_crate/trial_crate.obj", scale=10000)),
            ["Crate", "face", "-32768"], "a vertex past s16")
    (tmp / "assets/models/wide.obj").write_text("mtllib big.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\nvt 40 0\nvt 0 1\n"
                                                "usemtl Huge\nf 1/1 2/2 3/3\n")
    wide = model(tmp, "wide", "assets/models/wide.obj", materials={"Huge": modelkit.ModelMaterial(format="CI4")})
    big64 = [(x * 3 & 255, y * 5 & 255, 9, 255) for y in range(64) for x in range(64)]
    modelio.write_png(tmp / "assets/models/big.png", 64, 64, big64)
    refuses(lambda: modelkit.imported(wide), ["wide", "face 0", "1024 texels"], "texture coordinates past a face's")
    (tmp / "assets/models/col.mtl").write_text("newmtl Rock\nKd 1 1 1\n")
    (tmp / "assets/models/col.obj").write_text("mtllib col.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\no Thing\nf 1 2 3\n"
                                               "o collision\nusemtl Rock\nf 1 2 3\n")
    refuses(lambda: modelkit.imported(model(tmp, "col", "assets/models/col.obj")), ["Rock", "surface preset"],
            "a collision material that isn't a preset")
    many = ["mtllib col.mtl", "v 0 0 0", "v 1 0 0", "v 0 1 0", "o Thing", "f 1 2 3", "o collision", "usemtl Rock"]
    for i in range(80):
        many += [f"v {i} 0 0", f"v {i + 1} 0 0", f"v {i} 0 1", f"f {4 + 3 * i} {5 + 3 * i} {6 + 3 * i}"]
    (tmp / "assets/models/many.obj").write_text("\n".join(many) + "\n")
    rock = {"Rock": modelkit.ModelMaterial(surface="stone")}
    refuses(lambda: import_model.object_c(model(tmp, "many", "assets/models/many.obj", "object", None, materials=rock)),
            ["gModManyCol", "80 polygons", "64"], "an object's collision past a piece's 64 polygons")
    ok = model(tmp, "col", "assets/models/col.obj", materials={"Rock": modelkit.ModelMaterial(surface="stone")})
    check(modelkit.imported(ok).collision[0][0] == "stone", "a collision material's surface given by its description")
    ramp = [(x * 16, x * 16, x * 16, 255) for y in range(16) for x in range(16)]
    modelio.write_png(tmp / "assets/models/ramp.png", 16, 16, ramp)
    (tmp / "assets/models/ramp.mtl").write_text("newmtl Glass\nd 0.5\nmap_Kd ramp.png\nnewmtl Leaf\nmap_Kd ramp.png\n")
    (tmp / "assets/models/ramp.obj").write_text("mtllib ramp.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 0 1\n"
                                                "usemtl Glass\nf 1/1 2/2 3/3\nusemtl Leaf\nf 1/1 3/3 2/2\n")
    cut = {"Leaf": modelkit.ModelMaterial(alpha="cutout")}
    got = {s.name: (s.alpha, s.texture.format) for s in modelkit.imported(
        model(tmp, "ramp", "assets/models/ramp.obj", materials=cut)).sections}
    check(got == {"Glass": ("BLEND", "IA16"), "Leaf": ("MASK", "IA16")},
          f"an opaque grey texture on see-through and cut-out materials: IA, its alpha the file's ({got})")
    refuses(lambda: modelkit.imported(model(tmp, "ramp", "assets/models/ramp.obj", materials={
        "Glass": modelkit.ModelMaterial(format="I8")})), ["Glass", "I8", "see-through", "brightness"],
        "an I format named for a see-through material")
    # Two objects' globals, linked into the ROM's one ELF, never share a name
    check(import_model.object_clash("pot_2", ["pot2"]) and import_model.object_clash("door_xlu", ["door"]) and
          import_model.object_clash("door", ["door_col"]) and import_model.object_clash("lamp", [], {"gModLampDL"}) and
          not import_model.object_clash("rock_big", ["rock", "rocky"], {"gModLampDL"}),
          "an object whose globals would clash with another's (pot_2 and pot2, door and door_xlu, door and door_col) "
          "or the mod's (lamp)")
    refuses(lambda: modelkit.imported(model(tmp, "col", "assets/models/col.obj", materials={
        "Rok": modelkit.ModelMaterial(surface="stone")})), ["'Rok'", "doesn't have", "'Rock'"],
        "a description's material the file doesn't have")
    for wrong in ({"colour": (1.0, 0.5, 0.2)}, {"colour": (300, 0, 0)}, {"lit": "no"}, {"double_sided": 1}):
        check(model(tmp, "x", "a.obj", materials={"M": modelkit.ModelMaterial(**wrong)}).errors(),
              f"a description's material with {wrong}")
    check(model(tmp, "x", "a.obj", output="nowhere").errors() and
          model(tmp, "x", "a.obj", materials={"M": modelkit.ModelMaterial(format="RGB5")}).errors(),
          "a description's mistakes")


# ---------------------------------------------------------------------------------------------------------------------
# Painting


def test_paint():
    """modelkit.paint on a ball: an eye (an oval from the front), a brow over it (a mitred strip) and a band round it
    (a strip, around): the pieces are the ball's surface exactly, carry its normals, each its layer's colour"""
    import math
    from collections import Counter
    ball = modelkit.smooth_sphere(0, 0, 0, 100, 120, 90, n=12, stacks=8)
    skin, white, brown, red = (200, 150, 120), (240, 240, 240), (80, 50, 30), (180, 20, 20)
    eye = modelkit.oval(30, 20, 18, 12)
    brow = modelkit.strip([(8, 42), (30, 50), (52, 42)], 6, mitred=True)
    band = modelkit.strip([(-1.0, -40), (1.0, -40)], 10)
    parts = modelkit.paint(ball, skin, [(white, [eye], "front"), (brown, brow, "front"), (red, band, "around")])
    check([c for _, c, _ in parts] == [skin, white, brown, red], f"paint: the mesh's colour first, then each layer's "
          f"({[c for _, c, _ in parts]})")

    def area(m):
        total = 0.0
        for a, b, c in m.tris:
            n = modelkit.cross([m.verts[b][k] - m.verts[a][k] for k in range(3)],
                               [m.verts[c][k] - m.verts[a][k] for k in range(3)])
            total += math.sqrt(sum(x * x for x in n)) / 2
        return total
    painted = sum(area(m) for _, _, m in parts)
    check(abs(painted - area(ball)) < 1e-6 * area(ball), f"paint: the pieces' area {painted} is the ball's "
          f"{area(ball)}")
    sides = Counter()
    for _, _, m in parts:
        for tri in m.tris:
            pts = [tuple(round(v, 6) for v in m.verts[i]) for i in tri]
            for i in range(3):
                sides[(pts[i], pts[(i + 1) % 3])] += 1
    open_sides = [k for k, n in sides.items() if sides.get((k[1], k[0]), 0) != n]
    check(not open_sides, f"paint: every side is two triangles' (no crack, no T-junction): {len(open_sides)} aren't, "
          f"{open_sides[:2]}")
    normals = {tuple(round(v, 9) for v in p): n for p, n in zip(ball.verts, ball.unit_normals())}
    off = 0
    for _, _, m in parts:
        check(m.fixed is not None, "paint: a piece carries the mesh's normals (Smooth.fixed)")
        for p, n in zip(m.verts, m.unit_normals()):
            was = normals.get(tuple(round(v, 9) for v in p))
            if was is not None and max(abs(a - b) for a, b in zip(n, was)) > 1e-6:
                off += 1
    check(off == 0, f"paint: {off} of the ball's own vertices shaded otherwise than on the ball")
    inside = outside = 0
    for _, c, m in parts:
        for tri in m.tris:
            x, y, z = (sum(m.verts[i][k] for i in tri) / 3 for k in range(3))
            if z <= 0:
                continue
            r = ((x - 30) / 18) ** 2 + ((y - 20) / 12) ** 2
            if r < 0.64:
                inside += 1
                check(c == white, f"paint: a piece inside the eye's outline is {c}, not the eye's white")
            elif r > 1.1 and y < 35 and y > -30 and c == white:
                outside += 1
    check(inside > 0 and outside == 0, f"paint: the eye's white is where its outline is ({inside} pieces in it, "
          f"{outside} out of it)")
    # A layer of no colour leaves a hole: the rest of the ball is all that's left, the eye's piece missing from it
    holed = modelkit.paint(ball, skin, [(None, [eye], "front")])
    eye_area = sum(area(m) for _, c, m in parts if c == white)
    check([c for _, c, _ in holed] == [skin],
          f"paint: a layer of no colour gives no piece ({[c for _, c, _ in holed]})")
    check(abs(sum(area(m) for _, _, m in holed) + eye_area - area(ball)) < 1e-6 * area(ball),
          "paint: a layer of no colour leaves out just what's inside its outline")
    # Round an upright line off the middle (a limb's): a band all the way round that line, none of it elsewhere
    limb = modelkit.smooth_loft([modelkit.ring(y, 40, 30, 12, 300, -50) for y in (-100, -20, 40, 100)])
    bands = modelkit.paint(limb, skin, [(red, modelkit.strip([(-3.2, 0), (3.2, 0)], 30), ("around", 300, -50))])
    reds = [tuple(sum(m.verts[i][k] for i in tri) / 3 for k in range(3)) for _, c, m in bands if c == red
            for tri in m.tris]
    turns = {round(math.degrees(math.atan2(x - 300, z + 50)) / 30) for x, _, z in reds}
    check(reds and all(abs(y) <= 15 + 1e-6 for _, y, _ in reds) and len(turns) >= 12,
          f"paint: a band round ('around', x, z) goes all the way round that line between its edges "
          f"({len(reds)} pieces, at {len(turns)} of 12 turns)")
    refuses(lambda: modelkit.paint(ball, skin, [(white, [[(0, 0), (10, 0), (2, 2), (0, 10)]], "front")]),
            ["isn't convex"], "paint: an outline that isn't convex")
    refuses(lambda: modelkit.paint(ball, skin, [(white, [eye], "side")]), ["no view", "side"],
            "paint: a view it hasn't")


def test_layers(tmp):
    """tools/check_layers.py on a head with an eye: laid a hair over it, refused (its display list and its two
    colours named); painted in, or stood well off, passed"""
    skin, white = (200, 150, 120), (240, 240, 240)
    head = modelkit.smooth_sphere(0, 0, 0, 1000, 1200, 900, n=16, stacks=10)
    eye = modelkit.oval(300, 200, 180, 120)
    eye_piece = [m for _, c, m in modelkit.paint(head, skin, [(white, [eye], "front")]) if c == white][0]

    def lifted(m, by):
        """The eye's piece moved out from the head's middle by `by` (a share of how far it is)"""
        out = modelkit.Smooth()
        out.verts = [tuple(v * (1 + by) for v in p) for p in m.verts]
        out.tris = list(m.tris)
        return out

    def verdict(name, parts):
        mesh = modelkit.Mesh("sTestVtx")
        dl = modelkit.emit_parts(mesh, parts)
        path = tmp / f"{name}.c"
        path.write_text("static Vtx sTestVtx[] = {\n" + "\n".join(mesh.vtx) + "\n};\n\n" +
                        modelkit.gfx("sTestHeadDL", dl))
        return check_layers.check_file(path)

    laid = verdict("laid", [modelkit.S(head, skin), modelkit.S(lifted(eye_piece, 0.003), white)])
    check(laid and all("sTestHeadDL" in line and "240,240,240" in line and "200,150,120" in line for line in laid),
          f"check_layers: an eye laid 3 units over a head is refused, naming its list and colours ({laid})")
    painted = verdict("painted", modelkit.paint(head, skin, [(white, [eye], "front")]))
    check(not painted, f"check_layers: the same eye painted into the head passes ({painted})")
    off = verdict("off", [modelkit.S(head, skin), modelkit.S(lifted(eye_piece, 0.08), white)])
    check(not off, f"check_layers: an eye stood well off the head passes ({off})")


def test_ground_pieces():
    def normal(face):
        return modelkit.face_normal_f(face)

    rows = [[(x, (x * 7 + z * 3) % 11, z) for x in (0, 100, 200)] for z in (0, 100, 200)]
    cells = modelkit.grid_faces(rows)
    check(len(cells) == 2 and all(len(r) == 2 for r in cells), "grid_faces: a cell between each two rows and points")
    check(all(normal(f)[1] > 0.9 for r in cells for f in r), "grid_faces: its cells face up")
    down = modelkit.grid_faces(rows, up=(0, -1, 0))
    check(all(normal(f)[1] < -0.9 for r in down for f in r), "grid_faces: its cells face `up` (here down)")
    ring = modelkit.grid_faces([[(100 * math.sin(a), 0, 100 * math.cos(a)) for a in (0, 2, 4)],
                                [(200 * math.sin(a), 0, 200 * math.cos(a)) for a in (0, 2, 4)]], closed=True)
    check(len(ring[0]) == 3 and all(normal(f)[1] > 0.9 for f in ring[0]), "grid_faces: a ring, one cell more a row")
    refuses(lambda: modelkit.grid_faces([[(0, 0, 0), (1, 0, 0)], [(0, 0, 1)]]), ["grid_faces", "as long"],
            "grid_faces: rows not as long")

    face = [(0, 0, 0), (0, 0, 10), (10, 0, 10), (10, 0, 0)]
    flipped = modelkit.wound(face, (0, -1, 0))
    check(flipped[0] == face[0] and normal(flipped)[1] < -0.9, "wound: turned to face down, its first point kept")
    check(normal(face)[1] > 0.9 and modelkit.wound(face, (0, 1, 0)) == face,
          "wound: a face already facing that way is kept as it is")

    rim = modelkit.annulus(5, 3, -5, 40, 60, 6)
    check(len(rim) == 6 and all(normal(f)[1] > 0.99 and all(p[1] == 3 for p in f) for f in rim),
          "annulus: n flat quads facing up at its height")
    radii = sorted({round(math.hypot(p[0] - 5, p[2] + 5)) for f in rim for p in f})
    check(radii == [40, 60], f"annulus: its points at its two radii ({radii})")
    top = modelkit.level_disc(0, 7, 0, 50, 6, 0.3)
    check(len(top) == 6 and normal(top)[1] > 0.99 and all(round(math.hypot(p[0], p[2])) == 50 for p in top),
          "disc: one flat face of n points facing up at its radius")
    check(sorted((round(p[0], 6), round(p[2], 6)) for p in top) ==
          sorted((round(x, 6), round(z, 6)) for x, z in modelkit.disc_outline(0, 0, 50, 6, 0.3)),
          "disc: its corners disc_outline's")

    path = [(0, 0, 0), (0, 100, 30), (0, 180, 120)]
    bent = modelkit.tube(path, [12, 8, 0], 3)
    check(len(bent) == 6 and [len(f) for f in bent] == [4, 4, 4, 3, 3, 3],
          "tube: a quad a side a stretch, tip triangles")
    for i, f in enumerate(bent):
        a, b = path[i // 3], path[i // 3 + 1]
        mid = [(a[k] + b[k]) / 2 for k in range(3)]
        centre = [sum(p[k] for p in f) / len(f) for k in range(3)]
        n = normal(f)
        check(sum(n[k] * (centre[k] - mid[k]) for k in range(3)) > 0, f"tube: face {i} faces out from its path")
    refuses(lambda: modelkit.tube([(0, 0, 0)], 5), ["tube"], "tube: one point")

    seam = modelkit.ridge([(0, 0, 0), (100, 0, 0), (200, 0, 0)], (0, 1, 0), 20, 8)
    check(len(seam) == 4 and all(normal(f)[1] > 0.5 for f in seam),
          "ridge: two slopes a stretch, facing off the surface")
    check(normal(seam[0])[2] * normal(seam[1])[2] < 0, "ridge: its two slopes face either side")


def test_presets_in_game(decomp):
    """With the user's ROM extracted (decomp/extracted): every surface preset is one the game's own polygons have,
    every field of it, so a preset says what the game means by it (counted here, never stored). Without it, a note"""
    import scenekit  # noqa: E402

    base = scenekit.baserom(decomp)
    if base is None:
        print("== the surface presets not matched against the game's polygons: no extracted ROM")
        return
    wanted = {name: modelkit.preset_fields(name, decomp) for name in modelkit.SURFACES}
    seen = set()
    for _, file in scenekit.scenes(decomp).values():
        if not (base / file).exists() or len(seen) == len(wanted):
            continue
        col = scenekit.read_scene(base, file)["collision"]
        for p in col.polys if col else ():
            for name, fields in wanted.items():
                if name not in seen and all(p[f] == v for f, v in fields.items()):
                    seen.add(name)
    for name in wanted:
        check(name in seen, f"the surface preset {name!r} ({wanted[name]}) is on no polygon of the game's: give it "
              "the fields the game's own surfaces of that kind have (tools/kit.py room SCENE_X --surfaces)")


def main():
    test_presets_in_game(Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent / "decomp")
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        test_png()
        test_obj(tmp)
        test_gltf(tmp)
        test_texkit()
        test_import(tmp)
        test_paint()
        test_layers(tmp)
        test_ground_pieces()
    if FAILS:
        print(f"{len(FAILS)} of the model importer's own tests failed")
        sys.exit(1)
    print("== the model importer's own tests passed (PNG, OBJ, glTF; the N64's texture formats; the import and its "
          "refusals; painting; the layered-face check; the ground and cave pieces)")


if __name__ == "__main__":
    main()
