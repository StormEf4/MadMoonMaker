"""
The trial build's skeleton made in "Blender" (6.7), written by this script as Blender's glTF exporter would write it,
never anything of the ROM's. As a user would bring it, it's written into assets/models/trial_flower/ (of the throwaway
checkout tools/kit.py trial writes, or of check.sh's stand-ins, tools/kit.py templates) and imported with tools/kit.py
new-model --object, then animated by new-actor --skeleton:

- trial_flower: a flower about 70 units tall (at the importer's scale of 10), a binary glTF (.glb) with an armature
  of seven bones (a root, three up its stem, a head, and a leaf each side): the armature node itself moved and scaled
  (its inverse bind matrices make up for it), each leaf's bone turned along the leaf as Blender's bones lie (its Y
  along the bone), the stem a tube whose rings are weighted across two bones (rounded to the stronger), the head a
  disc of petals with a small texture of its own (CI4: its palette), double-sided leaves skinned to their bones, and
  two animations: Sway (looping, 2 s: the stem bends from side to side, the leaves flap, the head turns, the root bobs
  on a cubic spline, the stem's bones keyed with their unchanged places and scales as Blender writes every channel)
  and Nod (once, 1.2 s: the head bows and comes back up).

The glTF writer is tools/trial/trial_models.py's (Gltf). tools/test_anim.py reads the same flower.

Usage: trial_skeletons.py DIR   (writes DIR/trial_flower/trial_flower.glb)
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from modelio import write_png  # noqa: E402
from trial_models import Gltf  # noqa: E402

FLOWER = "trial_flower"
# The stem's bones' heights (the file's units: the armature's own, before its node's scale)
STEM = (0.0, 2.0, 4.0)
HEAD_AT = 6.0
LEAF_AT = 1.2
LEAF_TILT = 55.0  # Degrees from straight up that each leaf's bone lies (Blender's bone: its Y along it)
ARMATURE_SCALE = 0.8  # The armature node's own scale, and its place: the inverse bind matrices undo both
ARMATURE_AT = (0.0, 0.0, 0.0)


def quat_axis(axis, degrees):
    a = math.radians(degrees) / 2
    s = math.sin(a)
    return (axis[0] * s, axis[1] * s, axis[2] * s, math.cos(a))


def quat_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def petals_texture(size=16):
    """The petals' texture: yellow rays out from an orange middle, in a few colours (the importer makes it CI4)"""
    out = []
    for y in range(size):
        for x in range(size):
            dx, dy = x - size / 2 + 0.5, y - size / 2 + 0.5
            r = math.hypot(dx, dy)
            ray = int((math.atan2(dy, dx) / (2 * math.pi) + 1) * 16) % 2
            if r < 3:
                out.append((200, 90, 20, 255))
            elif ray:
                out.append((250, 210, 40, 255))
            else:
                out.append((240, 170, 30, 255))
    return out


def mat4(m):
    """A 4x4 (rows) as glTF's column-major list"""
    return [float(m[r][c]) for c in range(4) for r in range(4)]


def trs(t=(0.0, 0.0, 0.0), q=(0.0, 0.0, 0.0, 1.0), s=(1.0, 1.0, 1.0)):
    x, y, z, w = q
    r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[r[0][0] * s[0], r[0][1] * s[1], r[0][2] * s[2], t[0]],
            [r[1][0] * s[0], r[1][1] * s[1], r[1][2] * s[2], t[1]],
            [r[2][0] * s[0], r[2][1] * s[1], r[2][2] * s[2], t[2]], [0.0, 0.0, 0.0, 1.0]]


def mul(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(4)) for c in range(4)] for r in range(4)]


def inverse(m):
    a = [list(row) + [1.0 if r == c else 0.0 for c in range(4)] for r, row in enumerate(m)]
    for col in range(4):
        p = max(range(col, 4), key=lambda r: abs(a[r][col]))
        a[col], a[p] = a[p], a[col]
        d = a[col][col]
        a[col] = [v / d for v in a[col]]
        for r in range(4):
            if r != col:
                f = a[r][col]
                a[r] = [a[r][k] - f * a[col][k] for k in range(8)]
    return [row[4:] for row in a]


def flower():
    """The flower's glTF (a Gltf), as Blender's exporter writes an armature, its skinned mesh and its actions"""
    g = Gltf()
    stem_mat = g.material("Stem", colour=(0.30, 0.62, 0.22, 1.0))
    leaf_mat = g.material("Leaf", colour=(0.36, 0.72, 0.26, 1.0), double=True)
    petal_mat = g.material("Petals", texture=g.image(write_png(None, 16, 16, petals_texture()), "petals"),
                           double=True)
    # The bones, as nodes: (name, parent name, translation from its parent, rotation (its rest), the bone's own)
    leaf_l = quat_axis((0, 0, 1), LEAF_TILT)    # Its Y turned toward -x and up
    leaf_r = quat_axis((0, 0, 1), -LEAF_TILT)   # toward +x
    bones = [("Root", None, (0.0, 0.0, 0.0), (0, 0, 0, 1)),
             ("Stem1", "Root", (0.0, STEM[0], 0.0), (0, 0, 0, 1)),
             ("Stem2", "Stem1", (0.0, STEM[1] - STEM[0], 0.0), (0, 0, 0, 1)),
             ("Stem3", "Stem2", (0.0, STEM[2] - STEM[1], 0.0), (0, 0, 0, 1)),
             ("Head", "Stem3", (0.0, HEAD_AT - STEM[2], 0.0), (0, 0, 0, 1)),
             ("LeafL", "Stem1", (0.0, LEAF_AT, 0.0), leaf_l),
             ("LeafR", "Stem1", (0.0, LEAF_AT, 0.0), leaf_r)]
    names = [b[0] for b in bones]
    # Each bone's place in the armature at rest (its bind pose), and the armature node's
    armature = trs(ARMATURE_AT, (0, 0, 0, 1), (ARMATURE_SCALE,) * 3)
    local = {b[0]: trs(b[2], b[3]) for b in bones}
    world = {}
    for name, parent, _, _ in bones:
        world[name] = mul(armature if parent is None else world[parent], local[name])
    joint = {name: i for i, name in enumerate(names)}

    # The mesh, in the armature's world (the bind pose): positions, normals, joints, weights
    pos, nrm, joints, weights, uvs, tris_stem, tris_leaf, tris_petal = [], [], [], [], [], [], [], []

    def add(p, n, js, ws, uv=(0.0, 0.0)):
        pos.append(tuple(v * ARMATURE_SCALE for v in p))
        nrm.append(n)
        joints.append(tuple(js) + (0,) * (4 - len(js)))
        weights.append(tuple(ws) + (0.0,) * (4 - len(ws)))
        uvs.append(uv)
        return len(pos) - 1

    # The stem: a hexagonal tube, a ring a unit, each ring weighted between the bones on either side of it
    sides, radius = 6, 0.22
    rings = []
    for k in range(7):
        y = float(k)
        if y == STEM[1]:
            js, ws = (joint["Stem2"], joint["Stem1"]), (0.55, 0.45)
        elif y == STEM[2]:
            js, ws = (joint["Stem3"], joint["Stem2"]), (0.55, 0.45)
        elif y >= HEAD_AT:
            js, ws = (joint["Stem3"], joint["Head"]), (0.6, 0.4)
        else:
            seg = "Stem1" if y < STEM[1] else "Stem2" if y < STEM[2] else "Stem3"
            js, ws = (joint[seg], joint["Root"]), (0.9, 0.1)
        ring = []
        for i in range(sides):
            a = 2 * math.pi * i / sides
            n = (math.sin(a), 0.0, math.cos(a))
            ring.append(add((radius * n[0], y, radius * n[2]), n, js, ws))
        rings.append(ring)
    for k in range(len(rings) - 1):
        for i in range(sides):
            j = (i + 1) % sides
            a, b, c, d = rings[k][i], rings[k][j], rings[k + 1][j], rings[k + 1][i]
            tris_stem += [(a, b, c), (a, c, d)]
    # The leaves: each a diamond along its bone, both sides drawn, all on its bone
    for name, side in (("LeafL", -1.0), ("LeafR", 1.0)):
        tilt = math.radians(LEAF_TILT)
        along = (side * math.sin(tilt), math.cos(tilt), 0.0)
        base = (0.0, LEAF_AT, 0.0)
        tip = tuple(base[i] + along[i] * 1.8 for i in range(3))
        mid = tuple(base[i] + along[i] * 0.9 for i in range(3))
        corners = [base, (mid[0], mid[1], 0.45), tip, (mid[0], mid[1], -0.45)]
        # Its upper face's normal: across the bone, up (both faces are drawn: the material is double-sided)
        n = (math.cos(tilt), -side * math.sin(tilt), 0.0) if side < 0 else (-math.cos(tilt), side * math.sin(tilt), 0.0)
        ids = [add(p, n, (joint[name],), (1.0,)) for p in corners]
        tris_leaf += [(ids[0], ids[1], ids[2]), (ids[0], ids[2], ids[3])]
    # The head: a disc of petals facing +z (a point every 30 degrees, longer and shorter in turn), on the Head bone
    centre = add((0.0, HEAD_AT + 0.7, 0.15), (0.0, 0.0, 1.0), (joint["Head"],), (1.0,), (0.5, 0.5))
    ring = []
    for i in range(12):
        a = 2 * math.pi * i / 12
        r = 1.1 if i % 2 == 0 else 0.7
        p = (r * math.sin(a), HEAD_AT + 0.7 + r * math.cos(a), 0.0)
        ring.append(add(p, (0.0, 0.0, 1.0), (joint["Head"],), (1.0,), (0.5 + 0.45 * math.sin(a) * r / 1.1,
                                                                        0.5 - 0.45 * math.cos(a) * r / 1.1)))
    for i in range(12):
        tris_petal.append((centre, ring[i], ring[(i + 1) % 12]))

    def mesh_part(tris, mat, name, with_uv=False):
        used = sorted({v for t in tris for v in t})
        at = {v: i for i, v in enumerate(used)}
        return g.mesh(name, [pos[v] for v in used], [tuple(at[v] for v in t) for t in tris], mat,
                      uvs=[uvs[v] for v in used] if with_uv else None, joints=[joints[v] for v in used],
                      weights=[weights[v] for v in used])

    stem_mesh = mesh_part(tris_stem, stem_mat, "Stem")
    # (One mesh, three primitives: the exporter writes a primitive a material)
    leaf_prim = g.doc["meshes"][mesh_part(tris_leaf, leaf_mat, "Leaves")]["primitives"][0]
    petal_prim = g.doc["meshes"][mesh_part(tris_petal, petal_mat, "Petals", True)]["primitives"][0]
    g.doc["meshes"][stem_mesh]["primitives"] += [leaf_prim, petal_prim]
    g.doc["meshes"] = g.doc["meshes"][:stem_mesh + 1]
    g.doc["meshes"][stem_mesh]["name"] = "Flower"

    # The armature's nodes: the bones, then the armature with the root bone under it, and the skinned mesh beside it
    node_of = {}
    for name, parent, t, q in bones:
        node_of[name] = g.node(name, translation=t, rotation=q)
    for name, parent, _, _ in bones:
        kids = [node_of[b[0]] for b in bones if b[1] == name]
        if kids:
            g.doc["nodes"][node_of[name]]["children"] = kids
    binds = g.accessor([tuple(mat4(inverse(world[n]))) for n in names], "MAT4")
    g.doc["skins"] = [{"name": "Armature", "joints": [node_of[n] for n in names], "inverseBindMatrices": binds}]
    body = g.node("Flower", stem_mesh, skin=0)
    arm = g.node("Armature", children=[node_of["Root"]], translation=ARMATURE_AT, scale=(ARMATURE_SCALE,) * 3)
    g.scene([arm, body])

    # The animations: Blender samples every bone's every channel; the stem's keep their places and scales
    def channel(samplers, channels, node, path, times, values, interpolation="LINEAR"):
        samplers.append({"input": g.accessor(times, "SCALAR"), "output": g.accessor(values, "VEC4" if path ==
                                                                                       "rotation" else "VEC3"),
                         "interpolation": interpolation})
        channels.append({"sampler": len(samplers) - 1, "target": {"node": node, "path": path}})

    animations = []
    # Sway: 2 seconds, keys every quarter second, the last the first again
    samplers, channels = [], []
    times = [i * 0.25 for i in range(9)]
    for name, amp, phase in (("Stem1", 6.0, 0.0), ("Stem2", 8.0, 0.4), ("Stem3", 9.0, 0.8)):
        quats = [quat_axis((0, 0, 1), amp * math.sin(2 * math.pi * t / 2.0 - phase)) for t in times]
        channel(samplers, channels, node_of[name], "rotation", times, quats)
        rest = [b for b in bones if b[0] == name][0][2]
        channel(samplers, channels, node_of[name], "translation", [0.0, 2.0], [rest, rest])
        channel(samplers, channels, node_of[name], "scale", [0.0, 2.0], [(1.0, 1.0, 1.0)] * 2)
    head = [quat_axis((0, 1, 0), 20.0 * math.sin(2 * math.pi * t / 2.0)) for t in times]
    channel(samplers, channels, node_of["Head"], "rotation", times, head)
    for name, rest_q, sign in (("LeafL", leaf_l, 1.0), ("LeafR", leaf_r, -1.0)):
        # Each leaf flaps about its own bone's x (its rest turned along the leaf, as Blender's)
        quats = [quat_mul(rest_q, quat_axis((1, 0, 0), sign * 15.0 * math.sin(2 * math.pi * t / 1.0))) for t in times]
        channel(samplers, channels, node_of[name], "rotation", times, quats)
    # The root bobs: a cubic spline (in-tangent, value, out-tangent at each key), up and back down
    bob_times = [0.0, 1.0, 2.0]
    bob = []
    for y in (0.0, 0.15, 0.0):
        bob += [(0.0, 0.0, 0.0), (0.0, y, 0.0), (0.0, 0.0, 0.0)]
    channel(samplers, channels, node_of["Root"], "translation", bob_times, bob, "CUBICSPLINE")
    animations.append({"name": "Sway", "samplers": samplers, "channels": channels})
    # Nod: 1.2 seconds, the head bows forward (about its x) and comes back up
    samplers, channels = [], []
    channel(samplers, channels, node_of["Head"], "rotation", [0.0, 0.5, 0.8, 1.2],
            [(0, 0, 0, 1), quat_axis((1, 0, 0), 40.0), quat_axis((1, 0, 0), 40.0), (0, 0, 0, 1)])
    animations.append({"name": "Nod", "samplers": samplers, "channels": channels})
    g.doc["animations"] = animations
    return g


def write_flower(folder):
    """trial_flower.glb in `folder`"""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{FLOWER}.glb").write_bytes(flower().glb())


def write_all(folder):
    write_flower(Path(folder) / FLOWER)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    write_all(sys.argv[1])
