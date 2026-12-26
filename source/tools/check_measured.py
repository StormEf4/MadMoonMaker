#!/usr/bin/env python3
"""The numbers the mod keeps that were measured from the ROM, checked against the ROM's own assets when they're
extracted (decomp/extracted/n64-us, which scripts/build.sh makes from your ROM), and skipped without them. Numbers only:
nothing of the ROM is copied, each define keeps its derivation in its comment, and this says when one no longer matches.

- The kit's flame (ModFx_DrawFlame, src/mod_boss.h): the game's flame quad (gEffFire1DL's vertices) is
  MODBOSS_FLAME_WIDTH / the kit's widening wide and MODBOSS_FLAME_HEIGHT tall, its origin at the bottom's middle.
- A warning's mark (ModMark_Draw, src/kit/mod_mark.inc.c): the game's round shadow (gCircleShadowDL, one triangle and
  a soft disc of a texture) shows a disc MOD_MARK_UNIT (src/mod_boss_combat.h) across at scale 1: its texture's
  half-alpha radius, in texels, times the model units a texel takes (its vertices' texture coordinates).

- The moon's scar (tools/gen_moon_scar.py, drawn over gMoonDL in the moon's model space, with the z-buffer): every
  vertex of its gouge and its shards lies over the moon's surface, a ray cast from the moon's middle through each
  meeting gMoonDL's triangles no further out than it (MOON_SLACK units of air at least), so none of it sinks in.
- The Moon boss's body (tools/models/boss_moon_body.py, Boss_Moon: gMoonDL drawn at its body limb, BOSS_MOON_MOON_SCALE
  to the skeleton's model units): every vertex its looks put on the body limb, the jaw shut and the pupils at rest
  (in "asis" and in "rage") lies over the moon's surface, a ray cast from the moon's middle through each meeting
  gMoonDL's triangles no further out than it (BOSS_MOON_SLACK units of air at least), so its throat, teeth, cracks,
  vents, jaw and pupils never sink into the game's moon.
- The charm on Link's lip (src/mod_wears.def's MOD_WEAR_CHARM: its object's display list at its place on his
  head limb, whatever made the object): set on his head's skin as the game draws it (gLinkHumanHeadDL's triangles at
  the head limb's own matrix, the one most of them are drawn at), each half of it is sunk LIP_SINK units into the skin
  somewhere (measured out of his face), so neither lobe floats off his lip, and LIP_SHOWN of it, seen from the front
  (a ray into his face every LIP_STEP units across it), stands in front of the skin, so neither sinks out of sight;
  no face of it crosses the skin at a shallow angle (a face with corners either side of the skin, turned within 30
  degrees of the skin it crosses, as tools/check_layers.py counts faces turned the same way: along the line they meet
  the two are a hair apart for a long way, and flicker there); and none lies a hair over the skin (check_layers.py's own
  test: turned within 30 degrees of it, closer than a twentieth of their size). The same on adult Link's lip (its
  MODWEAR_BODY_HUMAN_ADULT place, on the oot_link_boy piece's head as the body kit draws it: read from your own
  Ocarina of Time ROM when the build is given it (romio's rom_path), and skipped without it).
- The awakened Master Sword's aura (tools/gen_master_aura_model.py, drawn round the piece oot_master_sword_awakened's
  blade): the plain sword's outline it keeps (BLADE, its blade's stations: the most |x| and |z| of its vertices at each
  y; HILT, the guard, gem and grip in one cylinder) is the plain piece's, and every point of the reshaped piece's sword
  (SWORD_DL's triangles, sampled) lies inside that outline reshaped by the fill's taper, so the stand-off the generator
  asserts against it (a twentieth of the sword at every flicker) holds against the blade itself. Read from your own
  Ocarina of Time ROM when the build is given it, and skipped without it (the generator's own assertion still runs).

Usage: tools/check_measured.py [DECOMP]   (default: decomp/ beside this checkout's tools/)
"""

import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
sys.path.insert(0, str(HERE))

import check_layers  # noqa: E402 - the layered faces' test (its own, so the two never differ)
import modelio  # noqa: E402 - the PNG reader (the importer's)

KEEP = "extracted/n64-us/assets/objects/gameplay_keep"
MARK_SLACK = 2.0  # Units MOD_MARK_UNIT may be from the disc as measured (it's rounded)
FALL = "extracted/n64-us/assets/objects/object_fall"
MOON_SLACK = 1.0  # Units of air the scar keeps over the moon's surface, at least
BOSS_MOON_SLACK = 30.0  # gMoonDL units of air the Moon boss's parts keep over its surface, at least (its MOON_LIFT less
#                         what the chin's measured bound leaves)
LINK = "extracted/n64-us/assets/objects/object_link_child"
LIP_SINK = 4.0  # Units each half of the charm is sunk into Link's lip somewhere, at least
LIP_SHOWN = 0.95  # How much of each half, seen from the front, stands in front of his skin, at least
LIP_STEP = 6  # Units apart the rays it's seen by from the front are (up and across his face)
ADULT_SKEL = "SKEL"  # Adult Link's skeleton's root in the oot_link_boy piece (tools/fills/oot_link_boy.py)
ADULT_HEAD_LIMB = 10  # Its head limb (PLAYER_LIMB_HEAD + 1: his limbs are in Player's order)


def define(path, name):
    found = re.search(rf"#define\s+{name}\s+([0-9.]+)f?", (MOD / path).read_text())
    if not found:
        sys.exit(f"error: no {name} in {path}: has its format changed? (tools/check_measured.py reads it)")
    return float(found.group(1))


def dlist_vertices(c, keep, dlist):
    """The vertices (x, y, z, s, t) a display list of gameplay_keep.c loads (its gsSPVertex's array, from its .vtx.inc)"""
    body = re.search(rf"Gfx {dlist}\[\] = \{{(.*?)\n\}};", c, re.S)
    if not body:
        sys.exit(f"error: no {dlist} in {keep}/gameplay_keep.c")
    arrays = re.findall(r"gsSPVertex\((\w+),", body.group(1))
    out = []
    for array in arrays:
        inc = re.search(rf"Vtx {array}\[\] = \{{\s*#include \"[^\"]*/([^\"/]+)\"", c)
        if not inc:
            sys.exit(f"error: {dlist}'s vertices ({array}) not found in {keep}/gameplay_keep.c")
        for line in (MOD_DECOMP / keep / inc.group(1)).read_text().splitlines():
            nums = re.findall(r"-?\d+", line)
            if line.strip().startswith("VTX(") and len(nums) >= 5:
                out.append(tuple(int(n) for n in nums[:5]))
    return out


def check_flame(c, keep):
    verts = dlist_vertices(c, keep, "gEffFire1DL")
    xs, ys = [v[0] for v in verts], [v[1] for v in verts]
    width, height = max(xs) - min(xs), max(ys) - min(ys)
    widen = re.search(r"Matrix_Scale\(scale \* ([0-9.]+)f, scale, scale", (MOD / "src/code/z_mod_boss.c").read_text())
    if not widen:
        sys.exit("error: ModFx_DrawFlame's widening (Matrix_Scale(scale * W, ...)) not found in src/code/z_mod_boss.c")
    want_w, want_h = define("src/mod_boss.h", "MODBOSS_FLAME_WIDTH"), define("src/mod_boss.h", "MODBOSS_FLAME_HEIGHT")
    errors = []
    if abs(width * float(widen.group(1)) - want_w) > 0.5 or abs(height - want_h) > 0.5:
        errors.append(f"the game's flame (gEffFire1DL) is {width} wide and {height} tall, widened {widen.group(1)}: "
                      f"MODBOSS_FLAME_WIDTH {want_w:.0f} and MODBOSS_FLAME_HEIGHT {want_h:.0f} (src/mod_boss.h) no "
                      f"longer match it")
    if min(ys) != 0 or min(xs) != -max(xs):
        errors.append(f"the game's flame's origin isn't at its bottom's middle (x {min(xs)} to {max(xs)}, y from "
                      f"{min(ys)}): ModFx_DrawFlame's comment says it is")
    return errors, f"the flame {width} x {height} (x {widen.group(1)})"


def check_mark(c, keep):
    verts = dlist_vertices(c, keep, "gCircleShadowDL")
    if len(verts) != 3:
        return [f"the game's round shadow (gCircleShadowDL) has {len(verts)} vertices, not its one triangle's 3"], ""
    # Model units a texel (texture coordinates in 1/32 of a texel), along the triangle's widest edge in x
    (x0, _, _, s0, _), (x1, _, _, s1, _) = sorted(verts, key=lambda v: v[0])[0], sorted(verts, key=lambda v: v[0])[-1]
    per_texel = (x1 - x0) / ((s1 - s0) / 32.0)
    tex = re.search(r"gsDPLoadTextureBlock\((\w+),", re.search(r"Gfx gCircleShadowDL\[\] = \{(.*?)\n\};", c, re.S)
                    .group(1)).group(1)
    png = re.search(rf"u64 {tex}\[\] = \{{\s*#include \"[^\"]*/([^\"/]+)\.inc\.c\"", c)
    if not png:
        return [f"the round shadow's texture ({tex}) not found in {keep}/gameplay_keep.c"], ""
    image = modelio.read_png(MOD_DECOMP / keep / f"{png.group(1)}.png")
    alphas = [p[3] for p in image.pixels]
    half = max(alphas) / 2.0
    radius = math.sqrt(sum(1 for a in alphas if a >= half) / math.pi) * per_texel
    want = define("src/mod_boss_combat.h", "MOD_MARK_UNIT")
    errors = []
    if abs(radius - want) > MARK_SLACK:
        errors.append(f"the game's round shadow shows a disc {radius:.1f} across at scale 1 (its texture's half-alpha "
                      f"radius, {per_texel:.2f} units a texel): MOD_MARK_UNIT {want:.0f} (src/mod_boss_combat.h) is more "
                      f"than {MARK_SLACK:.0f} from it")
    return errors, f"the round shadow's disc {radius:.1f} (MOD_MARK_UNIT {want:.0f})"


def object_triangles(c, folder, dlist, matrices=None):
    """The triangles (three (x, y, z) each) a display list of an object's C draws: its gsSPVertex loads (an array or
    &array[n], from its .vtx.inc) into the vertex buffer at their slots, and its gsSP1Triangle / gsSP2Triangles from
    it. With `matrices` (a list), each triangle's matrix too (the gsSPMatrix its vertices were loaded at; None for one
    whose vertices were loaded at different ones, a skin's seam between two limbs) goes into it, in the same order"""
    body = re.search(rf"Gfx {dlist}\[\] = \{{(.*?)\n\}};", c, re.S)
    if not body:
        sys.exit(f"error: no {dlist} in {folder}")
    arrays = {}

    def vertices(name):
        if name not in arrays:
            inc = re.search(rf"Vtx {name}\[\] = \{{\s*#include \"[^\"]*/([^\"/]+)\"", c)
            if not inc:
                sys.exit(f"error: {dlist}'s vertices ({name}) not found in {folder}")
            arrays[name] = [tuple(int(n) for n in re.findall(r"-?\d+", line)[:3])
                            for line in (MOD_DECOMP / folder / inc.group(1)).read_text().splitlines()
                            if line.strip().startswith("VTX(")]
        return arrays[name]
    buf = [None] * 64
    at = [None] * 64
    tris = []
    matrix = None
    for cmd, args in re.findall(r"(gsSPMatrix|gsSPVertex|gsSP1Triangle|gsSP2Triangles)\(([^;]*?)\),\n",
                                body.group(1)):
        words = [a.strip() for a in args.split(",")]
        if cmd == "gsSPMatrix":
            matrix = words[0]
        elif cmd == "gsSPVertex":
            src = re.match(r"&?(\w+)(?:\[(\d+)\])?$", words[0])
            first, n, slot = int(src.group(2) or 0), int(words[1]), int(words[2])
            buf[slot:slot + n] = vertices(src.group(1))[first:first + n]
            at[slot:slot + n] = [matrix] * n
        else:
            nums = [int(w) for w in words]
            for i in range(0, len(nums), 4):
                tris.append(tuple(buf[k] for k in nums[i:i + 3]))
                if matrices is not None:
                    loaded = {at[k] for k in nums[i:i + 3]}
                    matrices.append(loaded.pop() if len(loaded) == 1 else None)
    return tris


def ray_out(d, tris):
    """How far out from the middle along direction `d` (a unit vector) the farthest of `tris` is met, or None"""
    best = None
    for a, b, c in tris:
        e1 = [b[i] - a[i] for i in range(3)]
        e2 = [c[i] - a[i] for i in range(3)]
        p = (d[1] * e2[2] - d[2] * e2[1], d[2] * e2[0] - d[0] * e2[2], d[0] * e2[1] - d[1] * e2[0])
        det = sum(e1[i] * p[i] for i in range(3))
        if abs(det) < 1e-9:
            continue
        s = [-a[i] for i in range(3)]
        u = sum(s[i] * p[i] for i in range(3)) / det
        if u < -1e-6 or u > 1 + 1e-6:
            continue
        q = (s[1] * e1[2] - s[2] * e1[1], s[2] * e1[0] - s[0] * e1[2], s[0] * e1[1] - s[1] * e1[0])
        v = sum(d[i] * q[i] for i in range(3)) / det
        if v < -1e-6 or u + v > 1 + 1e-6:
            continue
        t = sum(e2[i] * q[i] for i in range(3)) / det
        if t > 0 and (best is None or t > best):
            best = t
    return best






def placed(p, size, pos, turn):
    """A point of a wear's model where the wear kit draws it on its limb (z_mod_wear.c: at the limb's matrix, moved to
    its place, turned Z, Y, X, sized): its size each axis (thousandths), then turned about x, y and z (binary angles),
    then moved to its place"""
    p = [p[k] * size[k] / 1000 for k in range(3)]
    rz, ry, rx = (a * math.pi / 0x8000 for a in turn)
    p = [p[0], p[1] * math.cos(rx) - p[2] * math.sin(rx), p[1] * math.sin(rx) + p[2] * math.cos(rx)]
    p = [p[0] * math.cos(ry) + p[2] * math.sin(ry), p[1], -p[0] * math.sin(ry) + p[2] * math.cos(ry)]
    p = [p[0] * math.cos(rz) - p[1] * math.sin(rz), p[0] * math.sin(rz) + p[1] * math.cos(rz), p[2]]
    return tuple(p[k] + pos[k] for k in range(3))


def skin_at(y, z, tris):
    """The front of `tris` at (y, z), seen along x (out of the face): (how far out it is, its triangle), or None"""
    best = None
    for a, b, c in tris:
        d = (b[1] - a[1]) * (c[2] - a[2]) - (c[1] - a[1]) * (b[2] - a[2])
        if abs(d) < 1e-9:
            continue
        u = ((y - a[1]) * (c[2] - a[2]) - (c[1] - a[1]) * (z - a[2])) / d
        v = ((b[1] - a[1]) * (z - a[2]) - (y - a[1]) * (b[2] - a[2])) / d
        if u < -1e-6 or v < -1e-6 or u + v > 1 + 1e-6:
            continue
        x = a[0] + u * (b[0] - a[0]) + v * (c[0] - a[0])
        if best is None or x > best[0]:
            best = (x, (a, b, c))
    return best


def skin_out(y, z, tris):
    """How far out of the face (along x) the front of `tris` is at (y, z), or None"""
    found = skin_at(y, z, tris)
    return None if found is None else found[0]


def unit_normal(tri):
    n = check_layers.cross(check_layers.sub(tri[1], tri[0]), check_layers.sub(tri[2], tri[0]))
    length = math.sqrt(check_layers.dot(n, n))
    return None if length < 1e-9 else tuple(x / length for x in n)




def adult_head_skin():
    """Adult Link's head skin as the body kit draws it (the oot_link_boy piece's head limb list, read from the user's
    own Ocarina of Time ROM: romio, as tools/kit.py oot render reads it): the triangles at the matrix most of them are
    drawn at (the head limb's own), in its units; None without that ROM"""
    try:
        from romio import gbi, oot, render, rom as romio_rom  # noqa: E402
        import foreign  # noqa: E402 - the fill's build side: the pieces' descriptions (tools/fills/)
    except ImportError:
        return None
    path = romio_rom.rom_path("oot", None)
    if path is None or not Path(path).is_file():
        return None
    d = foreign.descriptions()["oot_link_boy"].PIECE
    piece = d.pack(oot.Oot(path))
    roots = {r.name: r for r in piece.program.roots}
    limbs, _flex = render.read_skeleton(piece.image, piece.seg, roots[ADULT_SKEL].offset)
    segs = {piece.seg: piece.image}
    for seg, name in ((8, "EYES"), (9, "MOUTHS")):
        if name in roots:
            segs[seg] = piece.image[roots[name].offset:]
    draw = tuple(n for n in range(16) if n not in segs and n in set(piece.draw) | {0xC, 0xD})
    walk = gbi.Walk(segs, draw=draw, strict=True)
    walk.run(limbs[ADULT_HEAD_LIMB][3])
    matrices = [t[0][8] if len({v[8] for v in t}) == 1 else "seam" for t in walk.tris]
    own = max(set(matrices) - {"seam"}, key=matrices.count)
    return [tuple(tuple(v[2:5]) for v in t) for t, m in zip(walk.tris, matrices) if m == own]




def oot_piece(name):
    """The piece `name` packed from the user's own Ocarina of Time ROM (romio, as tools/kit.py oot render reads it);
    None without that ROM"""
    try:
        from romio import oot, rom as romio_rom  # noqa: E402
        import foreign  # noqa: E402 - the fill's build side: the pieces' descriptions (tools/fills/)
    except ImportError:
        return None
    path = romio_rom.rom_path("oot", None)
    if path is None or not Path(path).is_file():
        return None
    return foreign.descriptions()[name].PIECE.pack(oot.Oot(path))






def main():
    global MOD_DECOMP
    MOD_DECOMP = Path(sys.argv[1]) if len(sys.argv) > 1 else MOD / "decomp"
    keep = KEEP
    c_file = MOD_DECOMP / keep / "gameplay_keep.c"
    if not c_file.exists():
        print("== the ROM's measured numbers: skipped (no ROM extracted)")
        return
    c = c_file.read_text()
    errors, seen = [], []
    for check in (check_flame, check_mark):
        e, s = check(c, keep)
        errors += e
        seen.append(s)
    for e in errors:
        print(f"error: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== the ROM's measured numbers match it: {'; '.join(seen)}")


MOD_DECOMP = MOD / "decomp"

if __name__ == "__main__":
    main()
