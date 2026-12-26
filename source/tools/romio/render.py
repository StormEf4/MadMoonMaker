"""
A packed piece drawn offline, for the eye check (tools/kit.py oot render): a skeleton posed (its limbs' matrices as
SkelAnime_DrawFlexLod makes them, a flex skeleton's 0x0D matrices too), a list alone, or a skeleton with one limb's
list swapped for another root (what a body's list map does in the game), each triangle textured from the piece's own
bytes and shaded by its normals or vertex colours, rasterised into a picture in memory. And Super Mario 64's body
(tools/kit.py sm64 render): its parts posed as the body's draw poses them (sm64_pose: the joint, then Rz Ry Rx), its
lists walked as Fast3D (the reader's) or as F3DEX2 (the filled piece's converted lists) keeping each triangle's look
(Fast3DLook, F3dex2Look), each lit by its own lights and coloured by cycle 1 of its combiner, so the two draw the same
pixels.

Local only and never in CI: what it draws is the user's own ROM's, so its pictures are written outside the repo (the
command refuses a path inside it) and never committed, as the play test's frames aren't. The standard library only.
"""

import math
import struct
import zlib

from . import gbi

G_TEXTURE_GEN = 0x00040000  # a shiny surface: its texture coordinates made from its normals as seen
FRAME_S16 = 67   # a Player animation frame: the root's translation, 21 limbs' rotations, the face
LIMB_LOD = 0x10
NO_LIMB = 0xFF


def u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


# --- matrices (row-major 4x4, column vectors: M * p)

def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def identity():
    return [[1.0 if i == j else 0.0 for j in range(4)] for i in range(4)]


def translate(x, y, z):
    m = identity()
    m[0][3], m[1][3], m[2][3] = x, y, z
    return m


def rot(axis, a):
    c, s = math.cos(a), math.sin(a)
    if axis == "x":
        return [[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]]
    if axis == "y":
        return [[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]]
    return [[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]


def binang(v):
    return v * math.pi / 32768.0


def translate_rotate_zyx(m, pos, r):
    """Matrix_TranslateRotateZYX: the translation, then the rotations about z, y and x"""
    m = mul(m, translate(*pos))
    m = mul(m, rot("z", binang(r[2])))
    m = mul(m, rot("y", binang(r[1])))
    return mul(m, rot("x", binang(r[0])))


def apply(m, p):
    x, y, z = p
    return (m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3], m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
            m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3])


def apply_dir(m, n):
    x, y, z = n
    return (m[0][0] * x + m[0][1] * y + m[0][2] * z, m[1][0] * x + m[1][1] * y + m[1][2] * z,
            m[2][0] * x + m[2][1] * y + m[2][2] * z)


# --- a skeleton, read from the packed piece

def read_skeleton(image, seg, off):
    """A packed LOD skeleton's limbs: [(joint, child, sibling, near list)] and its flex count"""
    table = u32(image, off)
    count = image[off + 4]
    flex = image[off + 8]
    limbs = []
    for i in range(count):
        la = u32(image, (table & 0xFFFFFF) + 4 * i) & 0xFFFFFF
        joint = struct.unpack_from(">3h", image, la)
        limbs.append((joint, image[la + 6], image[la + 7], u32(image, la + 8)))
        if (table >> 24) != seg:
            raise ValueError("the skeleton's limb table isn't in the piece's segment 0x%X" % seg)
    return limbs, flex


def pose_matrices(limbs, joints, base=None):
    """Each limb's matrix as SkelAnime_DrawFlexLod makes them, and the flex matrices (one per limb with a list, in
    the order drawn): ({limb: matrix}, [matrix])"""
    out, flex = {}, []

    def limb(i, parent):
        joint, child, sibling, dl = limbs[i]
        pos = joints[0] if i == 0 else joint
        m = translate_rotate_zyx(parent, pos, joints[i + 1])
        out[i] = m
        if dl:
            flex.append((i, m))
        if child != NO_LIMB:
            limb(child, m)
        if sibling != NO_LIMB:
            limb(sibling, parent)

    limb(0, base or identity())
    return out, flex


def zero_pose(count):
    return [(0, 0, 0)] * (count + 1)


def player_pose(frame_s16):
    """A Player animation frame (FRAME_S16 s16s) as a joint table: the root's translation, then each limb's rotation"""
    v = list(frame_s16)
    return [tuple(v[3 * i:3 * i + 3]) for i in range(22)]


# --- textures

def _rgba16(v):
    return (((v >> 11) & 31) * 255 // 31, ((v >> 6) & 31) * 255 // 31, ((v >> 1) & 31) * 255 // 31,
            255 if v & 1 else 0)


def decode(segs, key):
    """A texture's texels [(r, g, b, a)] row-major (w x h), from its key (address, format, bits, w, h, palette)"""
    addr, fmt, bits, w, h, pal = key
    seg = segs.get(addr >> 24)
    if seg is None or w <= 0 or h <= 0:
        return None
    o = addr & 0xFFFFFF
    n = w * h
    px = []
    palette = None
    if fmt == "CI" and pal is not None and segs.get(pal >> 24) is not None:
        ps = segs[pal >> 24]
        po = pal & 0xFFFFFF
        cnt = 16 if bits == 4 else 256
        palette = [_rgba16(struct.unpack_from(">H", ps, po + 2 * i)[0]) if po + 2 * i + 2 <= len(ps) else (0, 0, 0, 255)
                   for i in range(cnt)]
    for i in range(n):
        if bits == 4:
            b = o + i // 2
            if b >= len(seg):
                return None
            v = (seg[b] >> 4) if i % 2 == 0 else (seg[b] & 15)
        elif bits == 8:
            if o + i >= len(seg):
                return None
            v = seg[o + i]
        elif bits == 16:
            if o + 2 * i + 2 > len(seg):
                return None
            v = struct.unpack_from(">H", seg, o + 2 * i)[0]
        else:
            if o + 4 * i + 4 > len(seg):
                return None
            v = u32(seg, o + 4 * i)
        if fmt == "RGBA":
            px.append(_rgba16(v) if bits == 16 else ((v >> 24) & 255, (v >> 16) & 255, (v >> 8) & 255, v & 255))
        elif fmt == "CI":
            px.append(palette[v] if palette else (v, v, v, 255))
        elif fmt == "IA":
            if bits == 4:
                i_, a = (v >> 1) * 255 // 7, 255 if v & 1 else 0
            elif bits == 8:
                i_, a = (v >> 4) * 17, (v & 15) * 17
            else:
                i_, a = v >> 8, v & 255
            px.append((i_, i_, i_, a))
        else:  # I
            i_ = v * 17 if bits == 4 else v & 255
            px.append((i_, i_, i_, 255))
    return px


# --- the picture

class Picture:
    """Triangles in world space, drawn orthographically from a yaw and pitch, fitted to what's drawn"""

    def __init__(self, size=512, bg=(70, 80, 100)):
        self.size, self.bg = size, bg
        self.tris = []     # (3 world points, 3 world normals or None, 3 colours, 3 uvs or None, texture or None)
        self.decals = []   # each triangle's: a decal (ZMODE_DEC), drawn over what's at its own depth
        self.cutouts = []  # each triangle's: its texels' alpha cuts it out (its combiner's alpha reads TEXEL0)
        self.looks = []    # each triangle's own look, or None: (lights, combiner's cycle 1, primitive, environment)

    def add(self, pts, normals, colours, uvs, tex, decal=False, cutout=True, look=None):
        """A triangle. With `look` (Mario 64's: add_looks) it's lit by its own lights (ambient plus each diffuse
        times n.l, the light's direction in the view's space), coloured by its combiner's cycle 1, and cut out where
        `cutout` (its alpha compare) and the combined alpha is low; else by the picture's one light"""
        self.tris.append((pts, normals, colours, uvs, tex))
        self.decals.append(decal)
        self.cutouts.append(cutout)
        self.looks.append(look)

    def draw(self, yaw=0, pitch=10):
        size = self.size
        view = mul(rot("x", math.radians(pitch)), rot("y", math.radians(-yaw)))
        light = (0.4, 0.75, 0.5)
        ll = math.sqrt(sum(x * x for x in light))
        light = tuple(x / ll for x in light)
        vtris = [([apply(view, p) for p in t[0]],) + t[1:] for t in self.tris]
        allp = [p for t in vtris for p in t[0]]
        if not allp:
            raise ValueError("nothing to draw")
        minx, maxx = min(p[0] for p in allp), max(p[0] for p in allp)
        miny, maxy = min(p[1] for p in allp), max(p[1] for p in allp)
        span = max(maxx - minx, maxy - miny, 1) * 1.08
        cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
        zbuf = [[-1e30] * size for _ in range(size)]
        img = [[list(self.bg) for _ in range(size)] for _ in range(size)]
        # A decal's depth test lets it through on what's at its own depth, give or take this (the RDP's ZMODE_DEC: an
        # emblem laid on a face)
        slack = span * 0.01
        for (pts, normals, colours, uvs, tex), decal, cutout, look in zip(vtris, self.decals, self.cutouts,
                                                                          self.looks):
            sp = [((p[0] - cx) / span * size + size / 2, size / 2 - (p[1] - cy) / span * size, p[2]) for p in pts]
            area = (sp[1][0] - sp[0][0]) * (sp[2][1] - sp[0][1]) - (sp[2][0] - sp[0][0]) * (sp[1][1] - sp[0][1])
            if area >= 0:
                continue  # back-face (the game's lists cull the back faces too)
            if uvs == "gen":
                uvs = []
                for n in normals:
                    n = apply_dir(view, n)
                    nl = math.sqrt(sum(x * x for x in n)) or 1
                    uvs.append(((n[0] / nl * 0.5 + 0.5) * tex[1], (0.5 - n[1] / nl * 0.5) * tex[2]))
            if look is not None:
                if look[0] is not None:
                    colours = [_lit(apply_dir(view, n), look[0], c[3]) for n, c in zip(normals, colours)]
            elif normals is not None:
                shades = []
                for n, base in zip(normals, colours):
                    n = apply_dir(view, n)
                    nl = math.sqrt(sum(x * x for x in n)) or 1
                    d = max(0.0, sum(n[i] / nl * light[i] for i in range(3)))
                    s = 0.35 + 0.65 * d
                    shades.append((base[0] * s, base[1] * s, base[2] * s, 255))
                colours = shades
            self._raster(img, zbuf, sp, colours, uvs, tex, slack if decal else 0.0, cutout, look)
        return img

    def _raster(self, img, zbuf, sp, cols, uvs, tex, slack=0.0, cutout=True, look=None):
        size = self.size
        xs, ys = [p[0] for p in sp], [p[1] for p in sp]
        x0, x1 = max(0, int(min(xs))), min(size - 1, int(max(xs)) + 1)
        y0, y1 = max(0, int(min(ys))), min(size - 1, int(max(ys)) + 1)
        (ax, ay, az), (bx, by, bz), (cx, cy, cz) = sp
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if den == 0:
            return
        texels, tw, th = (tex[0], tex[1], tex[2]) if tex else (None, 0, 0)
        for y in range(y0, y1 + 1):
            py = y + 0.5
            for x in range(x0, x1 + 1):
                px = x + 0.5
                w0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
                w1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
                w2 = 1 - w0 - w1
                if w0 < 0 or w1 < 0 or w2 < 0:
                    continue
                z = w0 * az + w1 * bz + w2 * cz
                if z + slack <= zbuf[y][x]:
                    continue
                c = [w0 * cols[0][i] + w1 * cols[1][i] + w2 * cols[2][i] for i in range(4)]
                if look is not None:
                    t = (255, 255, 255, 255)
                    if texels is not None:
                        u = w0 * uvs[0][0] + w1 * uvs[1][0] + w2 * uvs[2][0]
                        v = w0 * uvs[0][1] + w1 * uvs[1][1] + w2 * uvs[2][1]
                        t = texels[min(th - 1, _wrap(v, tex[4][1], tex[3][1])) * tw +
                                   min(tw - 1, _wrap(u, tex[4][0], tex[3][0]))]
                    c = _cc(look[1], c, t, look[2], look[3]) if look[1] else [c[i] * t[i] / 255.0 for i in range(4)]
                    if cutout and c[3] < 96:
                        continue  # cut out by its alpha compare
                    zbuf[y][x] = z
                    img[y][x] = [int(c[i]) for i in range(3)]
                    continue
                if texels is not None:
                    u = w0 * uvs[0][0] + w1 * uvs[1][0] + w2 * uvs[2][0]
                    v = w0 * uvs[0][1] + w1 * uvs[1][1] + w2 * uvs[2][1]
                    t = texels[min(th - 1, _wrap(v, tex[4][1], tex[3][1])) * tw + min(tw - 1, _wrap(u, tex[4][0], tex[3][0]))]
                    if cutout and t[3] < 96:
                        continue  # cut out, as the lists' alpha compare does
                    c = [c[i] * t[i] / 255.0 for i in range(3)] + [255]
                zbuf[y][x] = z
                a = c[3] / 255.0
                old = img[y][x]
                img[y][x] = [int(old[i] * (1 - a) + c[i] * a) for i in range(3)]


def _lit(n, lights, alpha):
    """A vertex's colour lit as the RSP lights it: the ambient plus each light's colour times max(0, n.l), n and l
    normalised, l taken in the view's space"""
    amb, dirs = lights
    nl = math.sqrt(sum(x * x for x in n)) or 1
    c = list(amb)
    for col, d in dirs:
        dl = math.sqrt(sum(x * x for x in d)) or 1
        k = max(0.0, sum(n[i] / nl * d[i] / dl for i in range(3)))
        c = [c[i] + col[i] * k for i in range(3)]
    return tuple(min(255.0, x) for x in c) + (alpha,)


def _wrap(c, size, mode):
    """A texel coordinate wrapped as the tile's axis says: clamped to the tile, then mirrored or repeated by its mask"""
    _f, mirror, clamp, mask = mode
    i = int(math.floor(c))
    if clamp:
        i = max(0, min(size - 1, i))
    period = (1 << mask) if mask else size
    if mirror and (i // period) % 2:
        return period - 1 - i % period
    return i % period


def png(img):
    """The picture as PNG bytes"""
    h, w = len(img), len(img[0])
    raw = b"".join(b"\x00" + bytes(max(0, min(255, c)) for px in row for c in px) for row in img)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# --- a piece's lists into a picture

class _Walk(gbi.Walk):
    """A walk that notes whether each triangle it keeps was drawn lit (its normals) or not (its colours)"""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.tri_lit = []
        self.tri_uv = []      # each kept triangle's texture scale (s, t) and its render tile's wrap of each axis
        self._scale = (1.0, 1.0)
        self._wrap = {}
        self._cmb = None
        self._prim = (255, 255, 255)
        self.tri_env = []     # each kept triangle's (reads the environment colour: a tunic, the primitive colour)
        self.tri_decal = []   # each kept triangle's: drawn as a decal (the other mode's ZMODE_DEC)
        self.tri_cutout = []  # each kept triangle's: its combiner's alpha reads the texel (else it's drawn whole)
        self._other_l = 0     # The RDP's other mode, low word, as G_SETOTHERMODE_L commands set it

    def _command(self, seg, off, op, w0, w1, data, depth):
        if op == gbi.G_SETCOMBINE:
            self._cmb = ((w0 & 0xFFFFFF) << 32) | w1
        elif op == 0xFA:  # G_SETPRIMCOLOR
            self._prim = ((w1 >> 24) & 255, (w1 >> 16) & 255, (w1 >> 8) & 255)
        elif op == 0xE2:  # G_SETOTHERMODE_L (F3DEX2: 32 - shift - length, length - 1)
            length = (w0 & 0xFF) + 1
            shift = 32 - ((w0 >> 8) & 0xFF) - length
            mask = ((1 << length) - 1) << shift
            self._other_l = (self._other_l & ~mask) | (w1 & mask)
        elif op == 0xD7:  # G_TEXTURE: the coordinates' scale
            self._scale = (((w1 >> 16) & 0xFFFF) / 65536.0, (w1 & 0xFFFF) / 65536.0)
        elif op == gbi.G_SETTILE:
            def axis(cm, mask, shift):
                f = 1.0 if shift == 0 else (1.0 / (1 << shift) if shift <= 10 else float(1 << (16 - shift)))
                return f, cm & 1, cm & 2, mask
            self._wrap[(w1 >> 24) & 7] = (axis((w1 >> 8) & 3, (w1 >> 4) & 15, w1 & 15),
                                          axis((w1 >> 18) & 3, (w1 >> 14) & 15, (w1 >> 10) & 15),
                                          ((w0 >> 9) & 0x1FF) * 8)
        return gbi.Walk._command(self, seg, off, op, w0, w1, data, depth)

    def _tri(self, a, b, c):
        drawn = gbi.Walk._tri(self, a, b, c)
        if drawn:
            self.tri_lit.append(bool(self.geometry & gbi.G_LIGHTING) | (bool(self.geometry & G_TEXTURE_GEN) << 1))
            colour = [x for cyc in gbi.combine_inputs(self._cmb) for x in cyc[0]] if self._cmb is not None else []
            self.tri_env.append(("ENVIRONMENT" in colour, self._prim if "PRIMITIVE" in colour else None))
            size = self._tiles.get(0, {}).get("size")
            self.tri_uv.append((self._scale, self._wrap.get(0, ((1.0, 0, 0, 0), (1.0, 0, 0, 0), 0)), size))
            self.tri_decal.append(((self._other_l >> 10) & 3) == 3)
            self.tri_cutout.append(self._cmb is None or alpha_reads_texel(self._cmb))
        return drawn


def alpha_reads_texel(cmb):
    """Whether a combiner's alpha comes from the texel: its second cycle's alpha reads TEXEL0, or reads COMBINED and
    the first cycle's does (a 1-cycle combiner sets both cycles alike). A hand's glove drawn with alpha 1 is whole
    whatever its palette's alpha bits say"""
    (_c0, a0), (_c1, a1) = gbi.combine_inputs(cmb)
    return "TEXEL0" in a1 or ("COMBINED" in a1 and "TEXEL0" in a0)


def add_list(pic, segs, draw, addr, own, flex, env=None):
    """One list walked (gbi.Walk) and its triangles added: each vertex placed by its own limb's matrix `own`, or by the
    flex matrix a G_MTX into 0x0D loaded before it (`flex`, [matrix] in the order drawn). Its triangle count"""
    w = _Walk(segs, draw=draw, strict=True)
    w.run(addr)
    cache = {}
    for t, lit, (scale, wrap, size), uses_env, decal, cutout in zip(w.tris, w.tri_lit, w.tri_uv, w.tri_env,
                                                                    w.tri_decal, w.tri_cutout):
        mats = [own if v[8] is None or not flex else flex[min(v[8], len(flex) - 1)] for v in t]
        pts = [apply(m, v[2:5]) for m, v in zip(mats, t)]
        key = t[0][9]
        tex = None
        if key is not None:
            # The image is as wide as the render tile's line (a mirrored texture is half its tile), as tall as its tile
            line = wrap[2] * 8 // key[2] if wrap[2] else key[3]
            key = key[:3] + (line or key[3], key[4]) + key[5:]
            if key not in cache:
                px = decode(segs, key)
                cache[key] = (px, key[3], key[4]) if px else None
            tex = cache[key]
            if tex:
                tex = tex + (wrap, size or (key[3], key[4]))
        uvs = [(v[5] / 32.0 * scale[0] * wrap[0][0], v[6] / 32.0 * scale[1] * wrap[1][0]) for v in t] if tex else None
        tint = env if (env is not None and uses_env[0]) else (255, 255, 255)
        if uses_env[1] is not None:
            tint = tuple(a * b // 255 for a, b in zip(tint, uses_env[1]))
        if lit:
            normals = [apply_dir(m, tuple(((c + 128) & 0xFF) - 128 for c in v[7][:3])) for m, v in zip(mats, t)]
            if tex and lit & 2:
                uvs = "gen"
            pic.add(pts, normals, [tint + (255,)] * 3, uvs, tex, decal, cutout)
        else:
            pic.add(pts, None, [tuple(c * k // 255 for c, k in zip(v[7][:3], tint)) + (v[7][3],) for v in t], uvs, tex,
                    decal, cutout)
    return len(w.tris)


# --- Super Mario 64's body (tools/kit.py sm64 render): his lists as Fast3D (the reader's) or converted to F3DEX2 (the
# filled piece's), each triangle lit by its own lights (his colours: ambient plus diffuse times n.l, the direction in
# the view's space, as the RSP takes it) and coloured by cycle 1 of its combiner

class _LookMixin:
    """A walk's state at each triangle it keeps, for both microcodes (OP_*: the opcodes that differ): `looks`, one
    (lit, texture generated, lights, combiner's cycle 1, primitive, environment, other mode L, texture scale, the render
    tile's wrap, its size) a triangle; lights is (ambient, ((diffuse, direction), ...)), or None unlit"""

    OP_TEXTURE = OP_OTHERMODE_L = OP_MOVEWORD = None

    def _look_init(self):
        self.looks = []
        self._l_scale, self._l_wrap, self._l_cmb = (1.0, 1.0), {}, None
        self._l_prim, self._l_env, self._l_oml = (255, 255, 255, 255), (255, 255, 255, 255), 0
        self._l_lights = {}

    def _light_bytes(self, w1, n):
        w = self.where(w1)
        if w is None:
            return None
        seg, off = w
        return bytes(self.segments[seg][off:off + n])

    def _look(self, op, w0, w1):
        if op == gbi.G_SETCOMBINE:
            self._l_cmb = ((w0 & 0xFFFFFF) << 32) | w1
        elif op == 0xFA:
            self._l_prim = ((w1 >> 24) & 255, (w1 >> 16) & 255, (w1 >> 8) & 255, w1 & 255)
        elif op == 0xFB:
            self._l_env = ((w1 >> 24) & 255, (w1 >> 16) & 255, (w1 >> 8) & 255, w1 & 255)
        elif op == self.OP_TEXTURE:
            self._l_scale = (((w1 >> 16) & 0xFFFF) / 65536.0, (w1 & 0xFFFF) / 65536.0)
        elif op == self.OP_OTHERMODE_L:
            shift, length = self._othermode_field(w0)
            mask = ((1 << length) - 1) << shift
            self._l_oml = (self._l_oml & ~mask) | (w1 & mask)
        elif op == gbi.G_SETTILE:
            def axis(cm, mask, shift):
                f = 1.0 if shift == 0 else (1.0 / (1 << shift) if shift <= 10 else float(1 << (16 - shift)))
                return f, cm & 1, cm & 2, mask
            self._l_wrap[(w1 >> 24) & 7] = (axis((w1 >> 8) & 3, (w1 >> 4) & 15, w1 & 15),
                                            axis((w1 >> 18) & 3, (w1 >> 14) & 15, (w1 >> 10) & 15),
                                            ((w0 >> 9) & 0x1FF) * 8)
        else:
            slot = self._light_slot(op, w0)
            if slot is not None:
                self._l_lights[slot] = self._light_bytes(w1, 16)

    def _look_tri(self):
        lit = bool(self.geometry & gbi.G_LIGHTING)
        lights = None
        if lit:
            n = self._numlights()
            amb = self._l_lights.get(n)
            dirs = [self._l_lights.get(i) for i in range(n)]
            if amb is None or None in dirs:
                raise ValueError("a triangle drawn lit before its lights were loaded")
            lights = (tuple(amb[0:3]), tuple((tuple(d[0:3]), tuple(((c + 128) & 0xFF) - 128 for c in d[8:11]))
                                             for d in dirs))
        cmb = gbi.combine_inputs(self._l_cmb)[0] if self._l_cmb is not None else None
        self.looks.append((lit, bool(self.geometry & G_TEXTURE_GEN), lights, cmb, self._l_prim, self._l_env,
                           self._l_oml, self._l_scale, self._l_wrap.get(0, ((1.0, 0, 0, 0), (1.0, 0, 0, 0), 0)),
                           self._tiles.get(0, {}).get("size")))


class Fast3DLook(_LookMixin, gbi.Fast3D):
    """Fast3D's walk (Mario 64's lists as the reader reads them), keeping each triangle's look"""

    OP_TEXTURE, OP_OTHERMODE_L = 0xBB, 0xB9

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._look_init()

    @staticmethod
    def _othermode_field(w0):
        return (w0 >> 8) & 0xFF, w0 & 0xFF

    @staticmethod
    def _light_slot(op, w0):
        p = (w0 >> 16) & 0xFF
        if op == gbi.F3D_MOVEMEM and gbi.F3D_MV_L0 <= p <= gbi.F3D_MV_L7 and not p % 2:
            return (p - gbi.F3D_MV_L0) // 2
        return None

    def _numlights(self):
        return self.numlights if self.numlights is not None else 1

    def _command(self, seg, off, op, w0, w1, data, depth):
        self._look(op, w0, w1)
        return super()._command(seg, off, op, w0, w1, data, depth)

    def _tri(self, a, b, c):
        drawn = super()._tri(a, b, c)
        if drawn:
            self._look_tri()
        return drawn


class F3dex2Look(_LookMixin, gbi.Walk):
    """F3DEX2's walk (the filled piece's converted lists), keeping each triangle's look; `numlights` the count the
    draw sets before its lists (the body's prelude: one)"""

    OP_TEXTURE, OP_OTHERMODE_L = 0xD7, 0xE2

    def __init__(self, *a, numlights=1, geometry=0, **k):
        super().__init__(*a, **k)
        self._look_init()
        self.numlights, self.geometry = numlights, geometry

    @staticmethod
    def _othermode_field(w0):
        length = (w0 & 0xFF) + 1
        return 32 - ((w0 >> 8) & 0xFF) - length, length

    @staticmethod
    def _light_slot(op, w0):
        # G_MOVEMEM G_MV_LIGHT: light n (1 the first) at offset 24 + 24n
        if op == 0xDC and (w0 & 0xFF) == 0x0A:
            off = ((w0 >> 8) & 0xFF) * 8
            if off >= 48 and off % 24 == 0:
                return off // 24 - 2
        return None

    def _numlights(self):
        return self.numlights

    def _command(self, seg, off, op, w0, w1, data, depth):
        self._look(op, w0, w1)
        if op == 0xDB and ((w0 >> 16) & 0xFF) == 2:  # G_MOVEWORD G_MW_NUMLIGHT
            self.numlights = w1 // 24
        return super()._command(seg, off, op, w0, w1, data, depth)

    def _tri(self, a, b, c):
        drawn = super()._tri(a, b, c)
        if drawn:
            self._look_tri()
        return drawn


def sm64_pose(parts, joints, translation, rotations, base=None):
    """Each part's matrix as the body's draw makes them (SM64's: the joint, the root's plus the animation's
    translation, then Rz Ry Rx): parts [(parent or None)], joints [(x, y, z)], rotations [(x, y, z)] a part"""
    out = []
    for i, parent in enumerate(parts):
        pos = joints[i]
        if i == 0:
            pos = tuple(a + b for a, b in zip(pos, translation))
        m = translate_rotate_zyx(out[parent] if parent is not None else (base or identity()), pos, rotations[i])
        out.append(m)
    return out


def scaled(m, s):
    """A matrix with a uniform scale applied first (a fist's swell: the list only, never the children)"""
    return mul(m, [[s, 0, 0, 0], [0, s, 0, 0], [0, 0, s, 0], [0, 0, 0, 1]])


def add_looks(pic, walk, start, end, m, cache=None):
    """The triangles walk.tris[start:end] (each with its look) added to the picture, placed by matrix m"""
    cache = {} if cache is None else cache
    segs = walk.segments
    for t, look in zip(walk.tris[start:end], walk.looks[start:end]):
        lit, gen, lights, cmb, prim, env, oml, scale, wrap, size = look
        pts = [apply(m, v[2:5]) for v in t]
        key = t[0][9]
        tex = None
        if key is not None:
            line = wrap[2] * 8 // key[2] if wrap[2] else key[3]
            key = key[:3] + (line or key[3], key[4]) + key[5:]
            if key not in cache:
                px = decode(segs, key)
                cache[key] = (px, key[3], key[4]) if px else None
            tex = cache[key]
            if tex:
                tex = tex + (wrap, size or (key[3], key[4]))
        uvs = [(v[5] / 32.0 * scale[0] * wrap[0][0], v[6] / 32.0 * scale[1] * wrap[1][0]) for v in t] if tex else None
        if lit:
            normals = [apply_dir(m, tuple(((c + 128) & 0xFF) - 128 for c in v[7][:3])) for v in t]
            if tex and gen:
                uvs = "gen"
            colours = [(255, 255, 255, v[7][3]) for v in t]
        else:
            normals, colours = None, [tuple(v[7]) for v in t]
        pic.add(pts, normals, colours, uvs, tex, decal=((oml >> 10) & 3) == 3,
                cutout=bool(oml & 3), look=(lights, cmb, prim, env))
    return end - start


def _cc(cyc, shade, tex, prim, env):
    """Cycle 1 of a combiner ((colour a, b, c, d), (alpha a, b, c, d) by name) on 0-255 RGBA inputs"""
    (ca, cb, cc, cd), (aa, ab, ac, ad) = cyc
    src = {"TEXEL0": tex, "TEXEL1": tex, "PRIMITIVE": prim, "SHADE": shade, "ENVIRONMENT": env}

    def col(n, i):
        if n in src:
            return src[n][i]
        if n == "1":
            return 255
        if n.endswith("_ALPHA"):
            base = {"TEXEL0_ALPHA": tex, "TEXEL1_ALPHA": tex, "PRIMITIVE_ALPHA": prim, "SHADE_ALPHA": shade,
                    "ENV_ALPHA": env}.get(n)
            return base[3] if base else 0
        return 0

    out = []
    for i in range(3):
        v = (col(ca, i) - col(cb, i)) * col(cc, i) / 255.0 + col(cd, i)
        out.append(max(0.0, min(255.0, v)))
    a = (col(aa, 3) - col(ab, 3)) * col(ac, 3) / 255.0 + col(ad, 3)
    out.append(max(0.0, min(255.0, a)))
    return out
