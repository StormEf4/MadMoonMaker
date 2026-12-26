#!/usr/bin/env python3
"""
Checks that no model of the mod's lays a face a hair over another (docs/adding-things.md, "A model"): in each display
list of each model file (with the display lists it calls), no two triangles of different materials turned the same way
(within 30 degrees) lie over each other closer than a twentieth of their size, where the outer one shows (seen from
outside the model, some way round it).

Why: the N64 keeps depth to about a two-thousandth of the distance from the camera, and stores less. Two surfaces that
close can't be told apart from a few hundred units off: they flicker through each other (z-fighting), worst on a real
console and the accurate emulators, while the detail is still a few pixels across. A detail on a surface (an eye, a
scar, a strap, rust, a band) is painted into it (modelkit.paint, modelkit.split); a part glued onto a face leaves the
face out under it (paint's None); anything else stands well off the surface or meets it at an angle.

Its size is the overlap's own, or the smaller triangle's if that's bigger (a detail cut into pieces by the surface's
triangles is as big as its pieces), each measured across (twice its area over its longest span: a thin strip's width,
not its length: how wide it shows decides whether its flicker can be seen). A display list is checked on its own: a
skeleton's limbs, each drawn in its own frame, aren't checked against each other.

Usage: tools/check_layers.py [--under DIR] [FILE...]   (default: every file under src/, or DIR, with Vtx and Gfx
arrays: scripts/check.sh checks the mod's and the templates' as tools/kit.py templates writes them)
Prints each layered pair's display list, its two colours, the gap and where, and exits 1 if there's any.
"""

import math
import re
import sys
from collections import defaultdict
from pathlib import Path

MOD = Path(__file__).resolve().parent.parent
GAP = 0.05                       # A pair this close (over its size) is layered
TURNED = math.cos(math.radians(30))  # Turned the same way: normals within 30 degrees

VTX = re.compile(r"VTX\(\s*(-?\d+),\s*(-?\d+),\s*(-?\d+),")
VTX_ARRAY = re.compile(r"^\s*(?:static\s+)?Vtx\s+(\w+)\[\]\s*=\s*\{")
GFX_ARRAY = re.compile(r"^\s*(?:static\s+)?Gfx\s+(\w+)\[\]\s*=\s*\{")
COMMAND = re.compile(r"(gs\w+)\((.*)\)")
LOAD = re.compile(r"&?(\w+)(?:\[(\d+)\])?\s*(?:\+\s*(\d+))?\s*,\s*(\d+)\s*,\s*(\d+)")


def parse(text):
    """A model file's vertex arrays {name: [(x, y, z)]} and display lists {name: [(command, its arguments)]}"""
    vtx, gfx, cur, kind = {}, {}, None, None
    for line in text.splitlines():
        m = VTX_ARRAY.match(line)
        if m:
            cur, kind = m.group(1), "v"
            vtx[cur] = []
            continue
        m = GFX_ARRAY.match(line)
        if m:
            cur, kind = m.group(1), "g"
            gfx[cur] = []
            continue
        if line.startswith("};"):
            cur = None
            continue
        if cur is None:
            continue
        if kind == "v":
            vtx[cur] += [tuple(int(x) for x in v.groups()) for v in VTX.finditer(line)]
        else:
            m = COMMAND.search(line)
            if m:
                gfx[cur].append((m.group(1), m.group(2)))
    return vtx, gfx


def triangles(name, vtx, gfx, state=None, buf=None, out=None, depth=0):
    """A display list's triangles (with those of the lists it calls): [(three points, its material)], its material its
    primitive colour and render mode"""
    if out is None:
        out, buf, state = [], [None] * 32, {"prim": None, "rm": None}
    for cmd, args in gfx.get(name, []):
        if cmd == "gsSPVertex":
            m = LOAD.match(args)
            if not m or m.group(1) not in vtx:
                buf[:] = [None] * 32
                continue
            arr, first = vtx[m.group(1)], int(m.group(2) or m.group(3) or 0)
            for k in range(int(m.group(4))):
                buf[int(m.group(5)) + k] = arr[first + k] if first + k < len(arr) else None
        elif cmd in ("gsSP1Triangle", "gsSP2Triangles"):
            idx = [int(x) for x in re.findall(r"-?\d+", args)]
            for tri in ([idx[0:3]] if cmd == "gsSP1Triangle" else [idx[0:3], idx[4:7]]):
                pts = [buf[i] for i in tri]
                if None not in pts:
                    out.append((pts, (state["prim"], state["rm"])))
        elif cmd == "gsDPSetPrimColor":
            state["prim"] = args.replace(" ", "")
        elif cmd == "gsDPSetRenderMode":
            state["rm"] = args.replace(" ", "")
        elif cmd in ("gsSPDisplayList", "gsSPBranchList") and depth < 8:
            called = args.strip().lstrip("&")
            if called in gfx:
                triangles(called, vtx, gfx, state, buf, out, depth + 1)
            if cmd == "gsSPBranchList":
                break
        elif cmd == "gsSPEndDisplayList":
            break
    return out


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
               for i in range(len(poly))) / 2


def across(poly, poly_area):
    """How wide a polygon (2D) is across: twice its area over its longest span"""
    span = max(math.dist(p, q) for p in poly for q in poly)
    return 2 * poly_area / span if span > 0 else 0.0


def clip(poly, a, b):
    """The part of a polygon (2D) on the left of a->b"""
    out = []
    for i in range(len(poly)):
        p, q = poly[i], poly[(i + 1) % len(poly)]
        sp = (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        sq = (b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])
        if sp >= 0:
            out.append(p)
        if (sp >= 0) != (sq >= 0):
            t = sp / (sp - sq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def layered(tris, extent):
    """Pairs of triangles of different materials lying over each other closer than GAP of their size: [(i, j, the gap
    (j over i), the overlap's middle on the outer one, i's normal)]"""
    info = []
    for pts, _ in tris:
        n = cross(sub(pts[1], pts[0]), sub(pts[2], pts[0]))
        length = math.sqrt(dot(n, n))
        if length < 1e-9:
            info.append(None)
            continue
        n = (n[0] / length, n[1] / length, n[2] / length)
        size = max(max(p[k] for p in pts) - min(p[k] for p in pts) for k in range(3))
        lo = [min(p[k] for p in pts) - GAP * size for k in range(3)]
        hi = [max(p[k] for p in pts) + GAP * size for k in range(3)]
        flat = [(dot(sub(p, pts[0]), sub(pts[1], pts[0])), 0.0) for p in pts]  # Only its own across matters
        u = sub(pts[1], pts[0])
        lu = math.sqrt(dot(u, u))
        v = cross(n, (u[0] / lu, u[1] / lu, u[2] / lu))
        flat = [(dot(sub(p, pts[0]), u) / lu, dot(sub(p, pts[0]), v)) for p in pts]
        info.append((n, lo, hi, length / 2, across(flat, length / 2)))
    # A grid of cells to find the triangles near each other
    sizes = sorted(max(i[2][k] - i[1][k] for k in range(3)) for i in info if i)
    cell = max(1.0, sizes[len(sizes) // 2] if sizes else 1.0)
    grid = defaultdict(list)
    for t, inf in enumerate(info):
        if not inf:
            continue
        lo, hi = inf[1], inf[2]
        for x in range(int(math.floor(lo[0] / cell)), int(math.floor(hi[0] / cell)) + 1):
            for y in range(int(math.floor(lo[1] / cell)), int(math.floor(hi[1] / cell)) + 1):
                for z in range(int(math.floor(lo[2] / cell)), int(math.floor(hi[2] / cell)) + 1):
                    grid[(x, y, z)].append(t)
    least = (0.01 * extent) ** 2  # An overlap smaller than this is a sliver where two faces meet
    seen, found = set(), []
    for members in grid.values():
        for ai in range(len(members)):
            for bi in range(ai + 1, len(members)):
                i, j = members[ai], members[bi]
                if (i, j) in seen:
                    continue
                seen.add((i, j))
                if tris[i][1] == tris[j][1]:
                    continue
                A, B = info[i], info[j]
                if any(A[2][k] < B[1][k] or B[2][k] < A[1][k] for k in range(3)) or dot(A[0], B[0]) < TURNED:
                    continue
                # Into A's plane
                n, pa = A[0], tris[i][0]
                u = sub(pa[1], pa[0])
                lu = math.sqrt(dot(u, u))
                u = (u[0] / lu, u[1] / lu, u[2] / lu)
                v = cross(n, u)
                heights = [dot(sub(p, pa[0]), n) for p in tris[j][0]]
                reach = GAP * max(math.sqrt(2 * A[3]), math.sqrt(2 * B[3]))
                if min(heights) > reach or max(heights) < -reach:
                    continue
                a2 = [(dot(sub(p, pa[0]), u), dot(sub(p, pa[0]), v)) for p in pa]
                b2 = [(dot(sub(p, pa[0]), u), dot(sub(p, pa[0]), v)) for p in tris[j][0]]
                if area(a2) < 0:
                    a2 = a2[::-1]
                if area(b2) < 0:
                    b2 = b2[::-1]
                poly = b2
                for k in range(3):
                    poly = clip(poly, a2[k], a2[(k + 1) % 3])
                    if len(poly) < 3:
                        break
                if len(poly) < 3:
                    continue
                ov = area(poly)
                if ov <= max(least, 0.005 * max(A[3], B[3])):
                    continue
                # B's height over A at the overlap's corners (along A's normal, to B's plane)
                nb, pb = B[0], tris[j][0][0]
                over = []
                for (x, y) in poly:
                    p = tuple(pa[0][k] + u[k] * x + v[k] * y for k in range(3))
                    over.append(dot(sub(pb, p), nb) / dot(nb, n))
                smaller = A if A[3] <= B[3] else B
                size = max(across(poly, ov), smaller[4])
                if max(abs(h) for h in over) <= GAP * size:
                    cx = sum(x for x, _ in poly) / len(poly)
                    cy = sum(y for _, y in poly) / len(poly)
                    h = sum(over) / len(over)
                    on_a = tuple(pa[0][k] + u[k] * cx + v[k] * cy for k in range(3))
                    outer = tuple(on_a[k] + n[k] * max(h, 0) for k in range(3))
                    found.append((i, j, h, outer, n, max(A[3], B[3])))
    return found


def ray_hits(o, d, tri):
    """Whether the ray from o along d crosses the triangle (Moller-Trumbore)"""
    e1, e2 = sub(tri[1], tri[0]), sub(tri[2], tri[0])
    pv = cross(d, e2)
    det = dot(e1, pv)
    if abs(det) < 1e-12:
        return False
    tv = sub(o, tri[0])
    uu = dot(tv, pv) / det
    if uu < 0 or uu > 1:
        return False
    qv = cross(tv, e1)
    vv = dot(d, qv) / det
    if vv < 0 or uu + vv > 1:
        return False
    return dot(e2, qv) / det > 1e-6


def directions(n):
    """n, and rings of directions 40 and 75 degrees off it"""
    a = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
    u = cross(n, a)
    lu = math.sqrt(dot(u, u))
    u = (u[0] / lu, u[1] / lu, u[2] / lu)
    v = cross(n, u)
    out = [n]
    for tilt, count in ((math.radians(40), 6), (math.radians(75), 8)):
        for k in range(count):
            phi = 2 * math.pi * k / count
            out.append(tuple(n[i] * math.cos(tilt) + (u[i] * math.cos(phi) + v[i] * math.sin(phi)) * math.sin(tilt)
                             for i in range(3)))
    return out


def shows(tris, normals, boxes, pair):
    """Whether the pair's outer triangle shows from outside the model: some ray from it, along its normal or round it,
    leaves without crossing a face turned away from it (one it would see the back of: the model's inside)"""
    i, j, _, outer, n, size = pair
    o = tuple(outer[k] + n[k] * 1e-3 * math.sqrt(size) for k in range(3))
    for d in directions(n):
        blocked = False
        for t, (pts, _) in enumerate(tris):
            if t in (i, j) or normals[t] is None or dot(normals[t], d) <= 0:
                continue
            lo, hi = boxes[t]
            tmin, tmax, ok = 0.0, 1e18, True
            for k in range(3):
                if abs(d[k]) < 1e-12:
                    if o[k] < lo[k] or o[k] > hi[k]:
                        ok = False
                        break
                else:
                    t0, t1 = sorted(((lo[k] - o[k]) / d[k], (hi[k] - o[k]) / d[k]))
                    tmin, tmax = max(tmin, t0), min(tmax, t1)
                    if tmin > tmax:
                        ok = False
                        break
            if ok and ray_hits(o, d, pts):
                blocked = True
                break
        if not blocked:
            return True
    return False


def check_list(tris):
    """A display list's layered pairs that show"""
    points = [p for pts, _ in tris for p in pts]
    extent = max(max(p[k] for p in points) - min(p[k] for p in points) for k in range(3))
    normals, boxes = [], []
    for pts, _ in tris:
        n = cross(sub(pts[1], pts[0]), sub(pts[2], pts[0]))
        length = math.sqrt(dot(n, n))
        normals.append(None if length < 1e-9 else (n[0] / length, n[1] / length, n[2] / length))
        boxes.append(([min(p[k] for p in pts) for k in range(3)], [max(p[k] for p in pts) for k in range(3)]))
    return [p for p in layered(tris, extent) if shows(tris, normals, boxes, p)]


def colour(material):
    return material[0].split(",", 2)[2] if material[0] else "its vertices' colours"


def check_file(path):
    """Lines saying where a model file lays a face over another (none: it doesn't)"""
    vtx, gfx = parse(path.read_text(errors="replace"))
    called = {a.strip().lstrip("&") for g in gfx.values() for c, a in g if c in ("gsSPDisplayList", "gsSPBranchList")}
    lines = []
    for name in gfx:
        if name in called:
            continue
        tris = triangles(name, vtx, gfx)
        if not tris:
            continue
        groups = {}
        for i, j, h, outer, *_ in check_list(tris):
            inner, out = (i, j) if h >= 0 else (j, i)
            key = (colour(tris[out][1]), colour(tris[inner][1]))
            g = groups.setdefault(key, [0, abs(h), abs(h), outer])
            g[0] += 1
            g[1], g[2] = min(g[1], abs(h)), max(g[2], abs(h))
        for (out, inner), (count, lo, hi, at) in groups.items():
            where = ", ".join(str(round(c)) for c in at)
            lines.append(f"{path.relative_to(MOD) if path.is_relative_to(MOD) else path}: {name}: {out} laid over "
                         f"{inner}, {lo:.1f} to {hi:.1f} units apart ({count} triangle pair{'s' * (count > 1)}, one at "
                         f"{where})")
    return lines


def model_files(root):
    """Every file under `root` with vertex arrays and display lists"""
    out = []
    for path in sorted(root.rglob("*.c")):
        text = path.read_text(errors="replace")
        if re.search(r"\bVtx\s+\w+\[\]\s*=", text) and re.search(r"\bGfx\s+\w+\[\]\s*=", text):
            out.append(path)
    return out


def main():
    args = sys.argv[1:]
    root = MOD / "src"
    if args[:1] == ["--under"]:
        root, args = Path(args[1]).resolve(), args[2:]
    files = [Path(f).resolve() for f in args] or model_files(root)
    lines = [line for f in files for line in check_file(f)]
    for line in lines:
        print(line)
    if lines:
        print(f"check_layers: {len(lines)} place(s) where a model lays a face a hair over another, which the N64's "
              "depth buffer flickers through: paint the detail into the surface (modelkit.paint, split), leave the "
              "face out under a part glued onto it (paint's None), or stand the part well off it "
              "(docs/adding-things.md, \"A model\")")
        sys.exit(1)
    print(f"check_layers: {len(files)} model files{'' if root == MOD / 'src' else f' under {root}'}, no face laid over "
          "another")


if __name__ == "__main__":
    main()
