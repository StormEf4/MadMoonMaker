"""
The game's own models, read as the RSP and the RDP read them (F3DEX2): a display list walked, or a skeleton posed by an
animation and each limb's list walked, its triangles out with their textures and colours. Two callers: the runtime's
build, which reads every object once to list every model of the game's (maker/runtime/parts/models.py: what each needs,
its size), and the editor's worker, which reads one from the maker's own ROM to draw it (makerkit/models.py). Bytes in,
triangles out, the standard library only, the same in CPython and Pyodide.

    r = Reader({6: the object's bytes, 4: gameplay_keep's, ...}, bind={8: ("tex", 0x06001234), 12: ("dl", None)})
    r.walk(address)                                        walks a display list
    r.skeleton(address, kind, r.frame(animation, n, limbs)) or a skeleton, at an animation's frame
    r.groups       {key: Group}: its triangles by texture and how they're drawn
    r.paints       {segment or 0: bits}: the colours the game's actor gives it
    r.asks         {segment: {what it's asked for}}: the segments it names that aren't files ("tex", fmt, siz, w, h),
                   ("dl",), ("mtx",), ("vtx",), ("tlut",), ("bad",): what the game's actor gives it as it draws

How it's drawn comes out as the RDP is told it: each material's combiner, colours and one or two textures with how each is
laid (Group.material), for whoever draws it to put together (the editor's: web/editor/src/rooms/n64.js). A vertex the scene's light falls on has its colour before the light and the way it
faces (Group.normals), for whoever draws it to light as the game would; and each says which limb it moves with
(Group.bones), so a model is moved without being read again.
"""

import array
import math
import struct

DL_STEPS_MAX = 60000  # A display list walked no further (a loop in a damaged file)
TRIANGLES_MAX = 24000

G_ZBUFFER, G_SHADE, G_CULL_FRONT, G_CULL_BACK = 0x1, 0x4, 0x200, 0x400
G_LIGHTING, G_TEXTURE_GEN, G_TEXTURE_GEN_LINEAR = 0x20000, 0x40000, 0x80000
GEOMETRY = G_ZBUFFER | G_SHADE | G_CULL_BACK | G_LIGHTING | 0x200000  # As Gfx_SetupDL25 leaves it
# Gfx_SetupDL25's combiner: G_CC_MODULATEIA_PRIM2 after a pass
COMBINE = (0xFC127E03, 0xFFFFFDF8)
# ... and as Gfx_SetupDL66 does, for a picture (what lies for Link): its texture as it is, its clear texels left out, unlit
FLAT = {"combine": (0xFCFFFFFF, 0xFFFCF279), "mode_l": 0x1000, "geometry": G_ZBUFFER | G_SHADE}
# ... and as SETUPDL_20 does, for a flame's: seen through, unlit, from both its sides, in one pass (G_RM_ZB_CLD_SURF)
CLOUD = {"mode_l": 0x00504B50, "mode_h": 0, "geometry": G_ZBUFFER | G_SHADE}
# The other setups (gSetupDLs' rows, by number) that a list which leaves its drawing to them is drawn after: most a puff's,
# a ripple's or a spark's, its colours its actor's and its texture how much of it's there. Each its combiner's two words,
# its other modes' two and its geometry
USUAL = 25
SETUPS = {
    0: (0xFC30B3FF, 0x5FFEFE38, 0x182CA0, 0xC8104B50, 0x210405),
    7: (0xFC119623, 0xFF2FFFFF, 0x082C00, 0x005041C8, 0x220004),
    20: (0xFC119623, 0xFF2FFFFF, 0x082C00, 0x00504B51, 0x200005),
    26: (0xFC127E03, 0xFF0FF3FF, 0x182C00, 0x0C192078, 0x220405),
    41: (0xFC121824, 0xFF33FFFF, 0x082C00, 0x00504A50, 0x200005),
    44: (0xFC1197FF, 0xFFFFFE38, 0x182C00, 0xC8104F50, 0x210405),
    47: (0xFC11FE23, 0xFFFFF7FB, 0x082C00, 0x00504A50, 0x200005),
    51: (0xFC119623, 0xFF2FFFFF, 0x082C00, 0x00504240, 0x000400),
    54: (0xFC262A60, 0x150C937F, 0x102C30, 0x0C184241, 0x000400),
    60: (0xFC30B261, 0x5566FF7F, 0x082C00, 0x00504B50, 0x200405),
    61: (0xFC30B261, 0x5566FF7F, 0x082CA0, 0x00504B50, 0x200405),
    65: (0xFC119623, 0xFF2FFFFF, 0x082C00, 0x00504341, 0x200004),
    66: (0xFCFFFFFF, 0xFFFCF279, 0x082C00, 0x0F0A3231, 0x200005),
    71: (0xFC127E03, 0xFF0FF3FF, 0x182C40, 0xC81049D8, 0x230405),
    72: (0xFC127E03, 0xFF0FF3FF, 0x182C40, 0xC8104B50, 0x230005),
    # (past the game's own: the usual one, with a combiner an actor of the game's sets by itself after it, in the order
    # of kit/maker_model.inc.c's sMakerModelCombiners: a Freezard's ice, the core in a Biri's hood)
    128: (0xFC272660, 0x3514937F, 1 << 20, 0x00552078, GEOMETRY),
    129: (0xFC121603, 0xFF5BFFF8, 1 << 20, 0x00552078, GEOMETRY),
}
IDENTITY = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0)
# What a list leaves for the next in its buffer (Reader.reset)
RUNNING = ("vertices", "geometry", "combine", "mode_l", "mode_h", "prim", "env", "prim_from", "env_from", "lod", "timg",
           "tiles", "tmem", "tlut", "tex_on", "tex_scale", "tex_tile", "matrix", "stack", "said", "_material")

FMT = ("RGBA", "YUV", "CI", "IA", "I")
BITS = (4, 8, 16, 32)


def _table5551():
    out = []
    for v in range(65536):
        r, g, b = (v >> 11) & 31, (v >> 6) & 31, (v >> 1) & 31
        out.append(bytes(((r << 3) | (r >> 2), (g << 3) | (g >> 2), (b << 3) | (b >> 2), 255 if v & 1 else 0)))
    return out


_T = {}


def _tables(name):
    """The texel tables, each made the first time a texture asks for it"""
    if name not in _T:
        if name == "rgba16":
            _T[name] = _table5551()
        elif name == "ia8":
            _T[name] = [bytes(((v >> 4) * 17,) * 3 + ((v & 15) * 17,)) for v in range(256)]
        elif name == "i8":
            _T[name] = [bytes((v, v, v, v)) for v in range(256)]
        elif name == "i4":
            _T[name] = [bytes(((v >> 4) * 17,) * 4 + ((v & 15) * 17,) * 4) for v in range(256)]
        elif name == "ia4":
            def one(n):
                return bytes(((n >> 1) * 255 // 7,) * 3 + (255 if n & 1 else 0,))
            _T[name] = [one(v >> 4) + one(v & 15) for v in range(256)]
    return _T[name]


def multiply(m, n):
    """m times n: n's points first (3 by 4, row by row)"""
    a, b, c, d, e, f, g, h, i, j, k, o = m
    p, q, r, s, t, u, v, w, x, y, z, l_ = n
    return (a * p + b * t + c * x, a * q + b * u + c * y, a * r + b * v + c * z, a * s + b * w + c * l_ + d,
            e * p + f * t + g * x, e * q + f * u + g * y, e * r + f * v + g * z, e * s + f * w + g * l_ + h,
            i * p + j * t + k * x, i * q + j * u + k * y, i * r + j * v + k * z, i * s + j * w + k * l_ + o)


def placed(pos, rot):
    """Matrix_TranslateRotateZYX: moved to pos, then turned about z, y and x (binary angles)"""
    ax, ay, az = (v * math.pi / 32768.0 for v in rot)
    sx, cx, sy, cy, sz, cz = math.sin(ax), math.cos(ax), math.sin(ay), math.cos(ay), math.sin(az), math.cos(az)
    return (cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx, float(pos[0]),
            sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx, float(pos[1]),
            -sy, cy * sx, cy * cx, float(pos[2]))


def scaled(k):
    """A scale: one number, or (x, y, z)"""
    x, y, z = k if isinstance(k, (list, tuple)) else (k, k, k)
    return (x, 0, 0, 0, 0, y, 0, 0, 0, 0, z, 0)


def moved(x, y, z, rx=0, ry=0, rz=0):
    """Moved, then turned about y, x and z (binary angles), as the runtime makes a model's own moves"""
    m = multiply(placed((x, y, z), (0, ry, 0)), placed((0, 0, 0), (rx, 0, 0)))
    return multiply(m, placed((0, 0, 0), (0, 0, rz)))


def link_frames(keep, moves, address, limbs=21, root=1.0):
    """link_joints for every frame of it: (how many, every joint table, one after another, as a flat array of int16s)"""
    n, at = struct.unpack_from(">hxxI", keep, address & 0xFFFFFF)
    wide = 3 * (limbs + 1)
    out = array.array("h")
    for k in range(n):
        out.extend(struct.unpack_from(f">{wide}h", moves, (at & 0xFFFFFF) + (2 * wide + 2) * k))
    for k in range(3):
        out[k::wide] = array.array("h", [int(v * root) for v in out[k::wide]])
    return n, out


def link_joints(keep, moves, address, frame=0, limbs=21, root=1.0):
    """Link's joint table at a frame of one of his animations (AnimTaskQueue_AddLoadPlayerFrame): `keep` gameplay_keep's
    bytes, which has its header at `address`, `moves` link_animetion's, which has its frames, `root` how high the body
    stands of the grown one's (Player's ageProperties->unk_08)"""
    frames, at = struct.unpack_from(">hxxI", keep, address & 0xFFFFFF)
    step = 6 * (limbs + 1) + 2
    values = struct.unpack_from(f">{3 * (limbs + 1)}h", moves,
                                (at & 0xFFFFFF) + step * max(0, min(int(frame), frames - 1)))
    joints = [values[3 * i:3 * i + 3] for i in range(limbs + 1)]
    joints[0] = tuple(int(v * root) for v in joints[0])
    return joints


class Group:
    """The triangles of one material: `texture` (a key of the reader's textures, or None), `blend` ("solid", "cut": its
    clear texels left out, or "clear": see-through), `sides` (2: seen from behind too), `decal`, `shine` (its texture laid
    by the way it faces the eye, a metal's gleam: (a, b, c, d), s = a * across + b and t = c * up + d of it, each -1 to 1;
    or None), and `material`, how the RDP colours it: {"combine": the combiner's two words, "two": in two cycles, "prim",
    "env": its two colours (r, g, b, a), "lod": the primitive's share of a detail, "tiles": [{"texture": a key, "mask",
    "mode" (1 mirrored, 2 clamped), "scale", "from", "size": each (s, t)}, ...]} (gbi.h's words for each). For each vertex:
    its place, its colour (r, g, b, a: what's lit, before its light), its texture's coordinates in texels, `normals` (the
    way it faces, x, y, z of -127 to 127, then 127 for one the scene's light falls on, 0 for one with its light in its
    colour) and `bones` (the limb it moves with, 255: none)"""
    __slots__ = ("texture", "blend", "sides", "decal", "shine", "material", "positions", "colors", "uvs", "normals",
                 "bones")

    def __init__(self, texture, blend, sides, decal, shine=None, material=None):
        self.texture, self.blend, self.sides, self.decal, self.shine = texture, blend, sides, decal, shine
        self.material = material
        self.positions, self.colors, self.uvs, self.normals, self.bones = [], [], [], [], []


class Reader:
    def __init__(self, segments, bind=None, prim=(255, 255, 255, 255), env=(255, 255, 255, 255), pictures=True):
        self.segments = segments
        self.start = {}  # What's set before its lists that isn't as SETUPDL_25 leaves it (begins())
        self.clear, self.kept = False, {}  # Which of the game's two buffers it's in, and how the other was left (into())
        self.settled = set()  # The colours (paints' places) that the other's lists read: what of each they do stays so
        self.bind = bind or {}
        self.prim0, self.env0 = tuple(prim), tuple(env)
        self.pictures = pictures  # Its textures' texels read too (the build only counts)
        self.groups, self.textures, self.asks = {}, {}, {}
        self.triangles = 0
        self.steps = 0
        self.reached = set()  # Every display list walked, by its address
        self.loaded = set()  # Every texture's address
        self.xlu = self.opa = 0
        self.unset = 0  # Its materials whose mix none of its lists set: the setup's own, or another list's before them
        self.paints = {}  # {segment, or 0: the bits (1 prim, 2 env) of the colour its materials read of it}: a colour
        #                   no list of the file sets, given by the game's actor: in a list of its own at the segment, or (0)
        #                   before it draws
        self.faint = set()  # Those of them whose shade's alpha they read too
        self.lo, self.hi = [1e9] * 3, [-1e9] * 3
        self.limbs = []         # A skeleton's, once it's walked (skeleton())
        self.limb_matrices = []
        self.limb_bones = []    # Each of them's limb
        self.bone = 255         # The limb the matrix is of
        self.dress = {}         # What its actor does to a limb as it draws it, by the limb's number (1 the first): {"prim",
        #                         "env": a colour set before it, "draw": another list (0: none), "after": [(a list, its
        #                         matrix on the limb or None)], "size": its scale, "bind": what's given at a segment for it
        #                         alone}
        self.moves = {}         # What its actor would give a segment of matrices: {segment: [matrix, ...]} (moved())
        self.base = IDENTITY    # Where the list being walked begins: the model's place, or its limb's
        self.reset()

    def reset(self):
        self.vertices = [None] * 64
        self.geometry = GEOMETRY
        self.combine = COMBINE
        self.mode_l, self.mode_h = 0x00552078, 1 << 20  # (two cycles, as the setup leaves it)
        self.prim, self.env = self.prim0, self.env0
        self.prim_from = self.env_from = 0  # Where each colour was last set: None in the file, a segment, or 0 before it
        self.lod = 1.0
        self.timg = (0, 0, 0, 0)
        self.tiles = [dict(fmt=0, siz=2, line=0, tmem=0, pal=0, cms=0, cmt=0, masks=0, maskt=0, shifts=0, shiftt=0,
                           uls=0, ult=0, lrs=0, lrt=0) for _ in range(8)]
        self.tmem = {}
        self.tlut = {}
        self.tex_on, self.tex_scale, self.tex_tile = True, (1.0, 1.0), 0  # (as the game's setup leaves it)
        self.matrix = IDENTITY
        self.stack = []
        self.said = False  # Whether one of its lists has set how it's mixed
        self._material = None
        vars(self).update(self.start)

    def begins(self, setup=USUAL, **more):
        """What's set before its lists: the game's setup, by its number, and what its actor sets after that"""
        if setup in SETUPS:
            c0, c1, high, low, geometry = SETUPS[setup]
            self.start.update(combine=(c0, c1), mode_h=high, mode_l=low, geometry=geometry)
        self.start.update(more)
        self.reset()

    def into(self, see):
        """The next list goes into the game's buffer of what's solid, or (`see`) of what's seen through, which is drawn
        once all the solid is: each begins as the setup leaves it, and goes on from its own last list"""
        if bool(see) != self.clear:
            self.kept[self.clear] = {k: getattr(self, k) for k in RUNNING}
            self.clear, self.settled = bool(see), set(self.paints)
            if self.clear in self.kept:
                vars(self).update(self.kept[self.clear])
            else:
                self.reset()

    # ------------------------------------------------------------------------------------------------------ memory

    def at(self, address, size=1):
        """(bytes, offset) of a segmented address with `size` bytes there, or None"""
        data = self.segments.get(address >> 24)
        off = address & 0xFFFFFF
        return (data, off) if data is not None and off + size <= len(data) else None

    def ask(self, address, what):
        self.asks.setdefault(address >> 24, set()).add(what + ((address & 0xFFFFFF,) if address & 0xFFFFFF else ()))

    # ------------------------------------------------------------------------------------------------ display lists

    def is_material(self, address):
        """Whether a face is a list, a material to choose (an Iron Knuckle's armour), and no picture: one begins by
        setting its colour"""
        spot = self.at(address, 8)
        return spot is not None and spot[0][spot[1]:spot[1] + 4] == b"\xfa\0\0\0"

    def walk(self, address, depth=0):
        if depth > 18:
            return
        while True:
            seg = address >> 24
            if seg not in self.segments:
                how = self.bind.get(seg)
                self.ask(address, ("dl",))
                if how and how[1] and (how[0] == "dl" or how[0] == "tex" and self.is_material(how[1])):
                    address = how[1]
                    continue
                if how and how[0] == "paint":
                    if how[1] & 1:
                        self.prim, self.prim_from = how[2], seg
                    if how[1] & 2:
                        self.env, self.env_from = how[-1], seg
                    self._material = None
                elif not how:  # (what the actor may set there; one the file has set is taken as kept)
                    self.prim_from = None if self.prim_from is None else seg
                    self.env_from = None if self.env_from is None else seg
                return
            spot = self.at(address, 8)
            if spot is None:
                self.ask(address, ("bad",))
                return
            data, off = spot
            self.reached.add(address)
            next_ = None
            while off + 8 <= len(data):
                w0, w1 = struct.unpack_from(">II", data, off)
                off += 8
                self.steps += 1
                if self.steps > DL_STEPS_MAX or self.triangles > TRIANGLES_MAX:
                    return
                op = w0 >> 24
                if op == 0x05 or op == 0x06 or op == 0x07:
                    self.triangle((w0 >> 17) & 63, (w0 >> 9) & 63, (w0 >> 1) & 63)
                    if op != 0x05:
                        self.triangle((w1 >> 17) & 63, (w1 >> 9) & 63, (w1 >> 1) & 63)
                elif op == 0x01:
                    self.load_vertices(w0, w1)
                elif op == 0xDF:
                    return
                elif op == 0xDE:
                    if (w0 >> 16) & 0xFF:  # (a branch: no way back)
                        next_ = w1
                        break
                    self.walk(w1, depth + 1)
                elif op >= 0xD7 or op == 0x02:
                    self.command(op, w0, w1)
            if next_ is None:
                return
            address = next_

    def command(self, op, w0, w1):
        if op == 0xD7:
            self.tex_on = bool(w0 & 0xFE)
            self.tex_tile = (w0 >> 8) & 7
            self.tex_scale = ((w1 >> 16) / 65536.0, (w1 & 0xFFFF) / 65536.0)
        elif op == 0xD9:
            self.geometry = (self.geometry & (w0 & 0xFFFFFF)) | w1
        elif op == 0xDA:
            self.load_matrix(w0, w1)
            return
        elif op == 0xD8:
            for _ in range(max(1, w1 // 64)):
                if self.stack:
                    self.matrix, self.bone = self.stack.pop()
            return
        elif op == 0xE2:
            shift, size = 31 - ((w0 >> 8) & 0xFF) - (w0 & 0xFF), (w0 & 0xFF) + 1
            mask = ((1 << size) - 1) << max(0, shift)
            self.mode_l = (self.mode_l & ~mask) | (w1 & mask)
        elif op == 0xE3:
            shift, size = 31 - ((w0 >> 8) & 0xFF) - (w0 & 0xFF), (w0 & 0xFF) + 1
            mask = ((1 << size) - 1) << max(0, shift)
            self.mode_h = (self.mode_h & ~mask) | (w1 & mask)
        elif op == 0xEF:
            self.mode_h, self.mode_l = w0 & 0xFFFFFF, w1
        elif op == 0xFC:
            self.combine, self.said = (w0, w1), True
        elif op == 0xFA:
            self.prim, self.prim_from = tuple(w1.to_bytes(4, "big")), None
            self.lod = (w0 & 0xFF) / 255.0
        elif op == 0xFB:
            self.env, self.env_from = tuple(w1.to_bytes(4, "big")), None
        elif op == 0xFD:
            self.timg = (w1, (w0 >> 21) & 7, (w0 >> 19) & 3, (w0 & 0xFFF) + 1)
        elif op == 0xF5:
            t = self.tiles[(w1 >> 24) & 7]
            t.update(fmt=(w0 >> 21) & 7, siz=(w0 >> 19) & 3, line=(w0 >> 9) & 0x1FF, tmem=w0 & 0x1FF,
                     pal=(w1 >> 20) & 15, cmt=(w1 >> 18) & 3, maskt=(w1 >> 14) & 15, shiftt=(w1 >> 10) & 15,
                     cms=(w1 >> 8) & 3, masks=(w1 >> 4) & 15, shifts=w1 & 15)
        elif op == 0xF2:
            t = self.tiles[(w1 >> 24) & 7]
            t.update(uls=(w0 >> 12) & 0xFFF, ult=w0 & 0xFFF, lrs=(w1 >> 12) & 0xFFF, lrt=w1 & 0xFFF)
        elif op == 0xF3:
            self.tmem[self.tiles[(w1 >> 24) & 7]["tmem"]] = (self.timg[0], None)
        elif op == 0xF4:
            t = self.tiles[(w1 >> 24) & 7]
            stride = self.timg[3] * BITS[self.timg[2]] // 8
            uls, ult = ((w0 >> 12) & 0xFFF) >> 2, (w0 & 0xFFF) >> 2
            self.tmem[t["tmem"]] = (self.timg[0] + ult * stride + uls * BITS[self.timg[2]] // 8, stride)
        elif op == 0xF0:
            self.tlut[self.tiles[(w1 >> 24) & 7]["tmem"]] = self.timg[0]
        else:
            return
        self._material = None

    def load_matrix(self, w0, w1):
        push, load = not (w0 & 1), bool(w0 & 2)  # (G_MTX_PUSH is written inverted)
        if w0 & 4:
            return  # (a projection: none of a model's)
        seg = w1 >> 24
        bone = self.bone
        if seg == 0x0D:
            n = (w1 & 0xFFFFFF) // 0x40
            m = self.limb_matrices[n] if n < len(self.limb_matrices) else None
            bone = self.limb_bones[n] if m is not None else bone
            if m is None:
                self.ask(w1, ("mtx",))
                m = self.matrix
        elif seg == 0x01:
            return  # (the billboard's: it faces the camera; here the front)
        else:
            spot = self.at(w1, 64)
            if spot is None:
                self.ask(w1, ("mtx",))
                given, n = self.moves.get(seg, ()), (w1 & 0xFFFFFF) // 0x40
                if n < len(given):  # (its actor makes each of them from where the list began)
                    if push:
                        self.stack.append((self.matrix, self.bone))
                    self.matrix = multiply(self.base if load else self.matrix, given[n])
                return
            hi = struct.unpack_from(">16h", spot[0], spot[1])
            lo = struct.unpack_from(">16H", spot[0], spot[1] + 32)
            f = [h + v / 65536.0 for h, v in zip(hi, lo)]
            m = (f[0], f[4], f[8], f[12], f[1], f[5], f[9], f[13], f[2], f[6], f[10], f[14])
        if push:
            self.stack.append((self.matrix, self.bone))
        self.bone = bone
        self.matrix = m if load else multiply(self.matrix, m)

    def load_vertices(self, w0, w1):
        n = (w0 >> 12) & 0xFF
        first = ((w0 >> 1) & 0x7F) - n
        spot = self.at(w1, 16 * n)
        if spot is None:
            self.ask(w1, ("vtx",))
            for i in range(n):
                if 0 <= first + i < 64:
                    self.vertices[first + i] = None
            return
        data, off = spot
        a, b, c, d, e, f, g, h, i_, j, k, o = self.matrix
        lit = self.geometry & G_LIGHTING
        gen = lit and self.geometry & G_TEXTURE_GEN
        out = self.vertices
        for i in range(n):
            x, y, z, _, s, t, r0, g0, b0, a0 = struct.unpack_from(">hhhHhhBBBB", data, off + 16 * i)
            px, py, pz = a * x + b * y + c * z + d, e * x + f * y + g * z + h, i_ * x + j * y + k * z + o
            if lit:
                nx, ny, nz = (v - 256 if v > 127 else v for v in (r0, g0, b0))
                wx, wy, wz = a * nx + b * ny + c * nz, e * nx + f * ny + g * nz, i_ * nx + j * ny + k * nz
                size = math.sqrt(wx * wx + wy * wy + wz * wz) or 1.0
                wx, wy, wz = wx / size, wy / size, wz / size
                colour = (255, 255, 255, a0)
                normal = (int(127 * wx), int(127 * wy), int(127 * wz), 127)
                if gen:
                    s, t = int((wx + 1) * 0x4000), int((1 - wy) * 0x4000)
            else:
                colour, normal = (r0, g0, b0, a0), (0, 0, 0, 0)
            if 0 <= first + i < 64:
                out[first + i] = (px, py, pz, s, t, colour, normal, self.bone)

    # ---------------------------------------------------------------------------------------------------- triangles

    def triangle(self, i, j, k):
        a, b, c = self.vertices[i], self.vertices[j], self.vertices[k]
        if a is None or b is None or c is None:
            return
        if self._material is None:
            self._material = self.material()
        group, uv = self._material
        self.triangles += 1
        if group.blend == "clear":
            self.xlu += 1
        else:
            self.opa += 1
        lo, hi = self.lo, self.hi
        for v in (a, b, c):
            for n in range(3):
                if v[n] < lo[n]:
                    lo[n] = v[n]
                if v[n] > hi[n]:
                    hi[n] = v[n]
            if not self.pictures:
                continue
            group.positions.extend(v[:3])
            col = v[5]
            group.colors.extend(col)
            group.normals.extend(v[6])
            group.bones.append(v[7])
            group.uvs.extend((v[3] * uv[0], v[4] * uv[1]) if uv else (0.0, 0.0))

    def material(self):
        self.unset += not self.said
        uses = self.combiner()
        z = self.mode_l & 0xC00
        # (the render mode's bits: CVG_X_ALPHA 0x1000, the texture's own edges; FORCE_BL 0x4000, blended; ALPHA_CVG_SEL
        # 0x2000 is on every plain surface too, whose alpha the console never looks at)
        mix = (self.mode_l >> 16) & 0xFFFF
        see = z == 0x800 or (self.mode_l & 0x4000 and not self.mode_l & 0x2000 and
                             (mix in (0x0055, 0x0044, 0x0040) or mix & 0x0333 == 0x0010))  # (in by its alpha over what's there)
        blend = "clear" if see else "cut" if self.mode_l & 0x1000 else "solid"
        sides = 1 if self.geometry & (G_CULL_BACK | G_CULL_FRONT) else 2
        decal = z == 0xC00
        texture = uv = shine = None
        tiles = []
        if ("t" in uses or "t2" in uses) and self.tex_on:
            for n in range(2 if "t2" in uses and self.pictures else 1):
                t = self.tiles[(self.tex_tile + n) & 7]
                got = self.texture(t)
                if not got:
                    if n == 0:
                        break
                    tiles.append(tiles[0])  # (one its actor gives it: the first stands for it)
                    continue
                tiles.append({"texture": got, "mask": (t["masks"], t["maskt"]), "mode": (t["cms"], t["cmt"]),
                              "scale": tuple(1 << (16 - t[k]) if t[k] > 10 else 1.0 / (1 << t[k])
                                             for k in ("shifts", "shiftt")),
                              "from": (t["uls"] / 4.0, t["ult"] / 4.0),
                              "size": tuple(max(1, ((t[b] - t[a]) >> 2) + 1) for a, b in (("uls", "lrs"),
                                                                                         ("ult", "lrt")))})
        if tiles:
            texture = tiles[0]["texture"]
            uv = (self.tex_scale[0] / 32.0, self.tex_scale[1] / 32.0)
            if self.geometry & G_LIGHTING and self.geometry & G_TEXTURE_GEN:
                a, c = 0x4000 * uv[0], -0x4000 * uv[1]
                shine = (a, a, c, -c)
        two = ((self.mode_h >> 20) & 3) == 1
        key = (tuple((t["texture"], t["mask"], t["mode"], t["scale"], t["from"], t["size"]) for t in tiles), blend, sides,
               decal, shine, self.combine, two, self.prim, self.env, self.lod)
        if key not in self.groups:
            self.groups[key] = Group(texture, blend, sides, decal, shine,
                                     {"combine": self.combine, "two": two, "prim": self.prim, "env": self.env,
                                      "lod": self.lod, "tiles": tiles})
        return self.groups[key], uv

    def combiner(self):
        """What the combiner reads: of "t", "t2" (its two textures), "s" (the shade), "p" and "e" (its two colours)"""
        w0, w1 = self.combine
        two = ((self.mode_h >> 20) & 3) == 1
        cyc = [((w0 >> 20) & 15, (w1 >> 28) & 15, (w0 >> 15) & 31, (w1 >> 15) & 7),
               ((w0 >> 5) & 15, (w1 >> 24) & 15, w0 & 31, (w1 >> 6) & 7)]
        acyc = [((w0 >> 12) & 7, (w1 >> 12) & 7, (w0 >> 9) & 7, (w1 >> 9) & 7),
                ((w1 >> 21) & 7, (w1 >> 3) & 7, (w1 >> 18) & 7, w1 & 7)]
        if not two:
            cyc, acyc = cyc[:1], acyc[:1]
        # (in the second cycle the two textures' names change places: gbi.h. The second's read only where it's times
        # something: a material that names it for nothing has one)
        used = set()
        for k, ((a, b, c, d), (e, f, g, h)) in enumerate(zip(cyc, acyc)):
            first, second = ("t", "t2") if k == 0 else ("t2", "t")
            names = {1: first, 2: second, 3: "p", 4: "s", 5: "e"}
            more = {**names, 8: first, 9: second, 10: "p", 11: "s", 12: "e"}
            every = [names.get(n) for n in (a, b, d, e, f, g, h)] + [more.get(c)]
            used.update(("t" if n == "t2" else n) for n in every)
            if a != b and more.get(c) == "t2" or c not in (13, 15) and "t2" in (names.get(a), names.get(b)) and a != b or \
                    names.get(d) == "t2" or (e != f and "t2" in (names.get(e), names.get(f), names.get(g))) or \
                    names.get(h) == "t2":
                used.add("t2")
        used.discard(None)
        for name, bit, at in (("p", 1, self.prim_from), ("e", 2, self.env_from)):
            if at is not None and name in used and at not in self.settled:
                self.paints[at] = self.paints.get(at, 0) | bit
        if self.env_from is not None and any(5 in alpha or colour[2] == 12 for colour, alpha in zip(cyc, acyc)):
            self.faint.add(self.env_from)
        return used

    # ----------------------------------------------------------------------------------------------------- textures

    def texture(self, t):
        """The key in self.textures of tile t's texels, or None"""
        fmt, siz = t["fmt"], t["siz"]
        where = self.tmem.get(t["tmem"])
        if where is None or fmt > 4:
            return None
        address, stride = where
        bits = BITS[siz]
        line = t["line"] * 8 * (2 if siz == 3 else 1)
        stride = stride or line
        size_s, size_t = ((t["lrs"] - t["uls"]) >> 2) + 1, ((t["lrt"] - t["ult"]) >> 2) + 1
        w = 1 << t["masks"] if t["masks"] else size_s
        h = 1 << t["maskt"] if t["maskt"] else size_t
        if line and line * 8 // bits < w:
            w = line * 8 // bits
        if t["masks"] and t["cms"] & 2 and size_s < w:
            w = max(1, size_s)
        if t["maskt"] and t["cmt"] & 2 and size_t < h:
            h = max(1, size_t)
        w, h = max(1, min(w, 512)), max(1, min(h, 512))
        stride = stride or (w * bits + 7) // 8
        seg = address >> 24
        if seg not in self.segments:
            self.ask(address, ("tex", fmt, siz, w, h))
            how = self.bind.get(seg)
            if not how or how[0] != "tex" or not how[1]:
                return None
            address = how[1] + (address & 0xFFFFFF)
        self.loaded.add(address)
        lut = None
        if fmt == 2:
            lut = self.tlut.get(0x100 + (t["pal"] * 16 if siz == 0 else 0)) or self.tlut.get(0x100) or \
                next(reversed(self.tlut.values()), None)  # (one of its own not loaded: the last that was)
            if lut is None:
                return None
            if lut >> 24 not in self.segments:
                self.ask(lut, ("tlut",))
                how = self.bind.get(lut >> 24)
                if not how or how[0] != "tex" or not how[1]:
                    return None
                lut = how[1] + (lut & 0xFFFFFF)
        key = (address, fmt, siz, w, h, stride, lut)
        if key in self.textures:
            return key if self.textures[key] else None
        if not self.pictures:
            self.textures[key] = True
            return key
        rgba = self.texels(address, fmt, siz, w, h, stride, lut)
        if rgba is None:
            self.textures[key] = None
            return None
        self.textures[key] = {"width": w, "height": h, "rgba": bytes(rgba)}
        return key

    def texels(self, address, fmt, siz, w, h, stride, lut):
        """The texture's own texels as RGBA, row by row"""
        spot = self.at(address)
        if spot is None:
            return None
        data, off = spot
        row = (w * BITS[siz] + 7) // 8
        pal = None
        if fmt == 2:
            n = 16 if siz == 0 else 256
            at = self.at(lut)
            if at is None:
                return None
            raw = at[0][at[1]:at[1] + 2 * n].ljust(2 * n, b"\0")
            t = _tables("rgba16")
            pal = [t[v] for v in struct.unpack(f">{n}H", raw)]
            if siz == 0:
                pal = [pal[v >> 4] + pal[v & 15] for v in range(256)]
        elif siz == 0:
            pal = _tables("ia4" if fmt == 3 else "i4")
        elif siz == 1:
            pal = _tables("ia8" if fmt == 3 else "i8")
        out = []
        for y in range(h):
            start = off + y * stride
            line = data[start:start + row].ljust(row, b"\0")
            if siz <= 1:
                px = b"".join(map(pal.__getitem__, line))[:4 * w]
            elif siz == 2 and fmt == 3:
                px = bytearray(4 * w)
                px[0::4] = px[1::4] = px[2::4] = line[0::2]
                px[3::4] = line[1::2]
                px = bytes(px)
            elif siz == 2:
                px = b"".join(map(_tables("rgba16").__getitem__, struct.unpack(f">{w}H", line)))
            else:
                px = line
            out.append(px)
        return b"".join(out)

    # ----------------------------------------------------------------------------------------------------- skeletons

    def frame(self, address, frame, limbs):
        """An animation's joint table at a frame (SkelAnime_GetFrameData): [the root's place, each limb's turn]"""
        spot = self.at(address, 16)
        if spot is None:
            return None
        frames, tbl, idx, fixed = struct.unpack_from(">hxxIIH", spot[0], spot[1])
        a, b = self.at(tbl), self.at(idx, 6 * (limbs + 1))
        if a is None or b is None:
            return None
        frame = max(0, min(int(frame), frames - 1))

        def value(i):
            i = i if i < fixed else i + frame
            o = a[1] + 2 * i
            return struct.unpack_from(">h", a[0], o)[0] if o + 2 <= len(a[0]) else 0
        ref = struct.unpack_from(f">{3 * (limbs + 1)}H", b[0], b[1])
        return [tuple(value(v) for v in ref[3 * i:3 * i + 3]) for i in range(limbs + 1)]

    def frames(self, address, limbs):
        """(how many, every frame's joint table (frame()'s), one after another, as a flat array of int16s)"""
        spot = self.at(address, 16)
        if spot is None:
            return 0, array.array("h")
        n, tbl, idx, fixed = struct.unpack_from(">hxxIIH", spot[0], spot[1])
        a, b = self.at(tbl), self.at(idx, 6 * (limbs + 1))
        if a is None or b is None or n < 1:
            return 0, array.array("h")
        wide = 3 * (limbs + 1)
        out = array.array("h", bytes(2 * wide * n))
        for k, i in enumerate(struct.unpack_from(f">{wide}H", b[0], b[1])):
            o = a[1] + 2 * i
            if i < fixed:
                v = struct.unpack_from(">h", a[0], o)[0] if o + 2 <= len(a[0]) else 0
                out[k::wide] = array.array("h", [v] * n)
            else:
                have = max(0, min(n, (len(a[0]) - o) // 2))
                out[k::wide] = array.array("h", struct.unpack_from(f">{have}h", a[0], o) + (0,) * (n - have))
        return n, out

    def limbs_of(self, address):
        """A skeleton's limbs, none drawn: where each is jointed to its parent's, its child, its sibling"""
        table, count = struct.unpack_from(">IB", *self.at(address, 8))
        return [struct.unpack_from(">hhhBB", *self.at(limb, 12))
                for limb in struct.unpack_from(f">{count}I", *self.at(table, 4 * count))]

    def skeleton(self, address, kind, joints=None, skip=()):
        """A skeleton's limbs walked under `joints` (none: each limb as it is). `kind`: "skel", "flex", "lod", "lodflex"
        (Link's) or "skin" (Epona's)"""
        spot = self.at(address, 8)
        if spot is None:
            return
        table, count = struct.unpack_from(">IB", spot[0], spot[1])
        t = self.at(table, 4 * count)
        if t is None:
            return
        limbs = struct.unpack_from(f">{count}I", t[0], t[1])
        self.limb_matrices, self.limb_bones = [], []
        self.limbs = [(0, 0, 0, 255, 255)] * count  # Each limb: where it's jointed to its parent's, its child, its sibling
        seen = set()
        skins = {}
        lists = []  # (each limb's list, its matrix: walked once every limb's placed, as a flex limb's vertices may be
        #            another's further down)

        def draw(i, parent):
            while i < count and i not in seen:
                seen.add(i)
                spot = self.at(limbs[i], 12)
                if spot is None:
                    return
                x, y, z, child, sibling = self.limbs[i] = struct.unpack_from(">hhhBB", spot[0], spot[1])
                rot = joints[i + 1] if joints and i + 1 < len(joints) else (0, 0, 0)
                pos = joints[0] if i == 0 and joints else (x, y, z)
                m = multiply(parent, placed(pos, rot))
                if kind == "skin":
                    skins[i] = (m, struct.unpack_from(">iI", spot[0], spot[1] + 8))
                else:
                    dl, = struct.unpack_from(">I", spot[0], spot[1] + 8)
                    if dl:
                        self.limb_matrices.append(m)
                        self.limb_bones.append(i)
                        if i + 1 not in skip:
                            lists.append((dl, m, i))
                    elif (self.dress.get(i + 1) or {}).get("after"):
                        lists.append((0, m, i))
                if child != 0xFF:
                    draw(child, m)
                i = sibling
        draw(0, IDENTITY)
        for dl, m, self.bone in lists:
            its = self.dress.get(self.bone + 1) or {}
            for k in ("prim", "env"):
                if its.get(k):
                    setattr(self, k, tuple(its[k]))
                    self._material = None
            if its.get("size"):
                m = multiply(m, scaled(its["size"]))
            bind = self.bind
            if its.get("bind"):
                self.bind, self._material = {**bind, **its["bind"]}, None
            for what, where in [(its.get("draw", dl), None), *(its.get("after") or [])]:
                if what:
                    self.matrix = self.base = multiply(m, where) if where else m
                    self.stack = []
                    self.walk(what)
            if self.bind is not bind:
                self.bind, self._material = bind, None
        for i, (m, (what, seg)) in skins.items():
            self.matrix, self.stack, self.bone = m, [], i
            if what == 11 and seg:
                self.walk(seg)
            elif what == 4 and seg:
                self.skin_limb(seg, skins)

    def skin_limb(self, address, skins):
        """A limb of Epona's (SkinAnimatedLimbData): its vertices each by the limbs it follows, then its list"""
        spot = self.at(address, 12)
        if spot is None:
            return
        total, count, mods, dl = struct.unpack_from(">HHII", spot[0], spot[1])
        buf = bytearray(16 * total)
        for k in range(count):
            m = self.at(mods + 16 * k, 16)
            if m is None:
                return
            nv, nt, _, verts, trans = struct.unpack_from(">HHHxxII", m[0], m[1])
            tr = self.at(trans, 10 * nt)
            vs = self.at(verts, 10 * nv)
            if tr is None or vs is None:
                return
            px = py = pz = 0.0
            first = None
            for j in range(nt):
                limb, x, y, z, scale = struct.unpack_from(">BxhhhB", tr[0], tr[1] + 10 * j)
                a = skins[limb][0] if limb in skins else IDENTITY
                first = first or a
                f = scale / 100.0
                px += f * (a[0] * x + a[1] * y + a[2] * z + a[3])
                py += f * (a[4] * x + a[5] * y + a[6] * z + a[7])
                pz += f * (a[8] * x + a[9] * y + a[10] * z + a[11])
            for j in range(nv):
                index, s, t, nx, ny, nz, alpha = struct.unpack_from(">HhhbbbB", vs[0], vs[1] + 10 * j)
                a = first or IDENTITY
                n = [a[0] * nx + a[1] * ny + a[2] * nz, a[4] * nx + a[5] * ny + a[6] * nz,
                     a[8] * nx + a[9] * ny + a[10] * nz]
                if index < total:
                    struct.pack_into(">hhhHhhbbbB", buf, 16 * index, *(max(-32768, min(32767, int(round(v))))
                                                                        for v in (px, py, pz)), 0, s, t,
                                     *(max(-127, min(127, int(v))) for v in n), alpha)
        self.matrix, self.bone = IDENTITY, 255
        before = self.segments.get(8)
        self.segments[8] = bytes(buf)
        self.walk(dl)
        if before is None:
            del self.segments[8]
        else:
            self.segments[8] = before

    def size(self):
        """[x0, y0, z0, x1, y1, z1] of what's been walked (None: nothing)"""
        return None if self.hi[0] < self.lo[0] else [round(v) for v in self.lo + self.hi]
