"""
The display-list walkers: F3DEX2's (`Walk`; F3DZEX: Ocarina of Time's 2.06H and Majora's Mask's 2.08I are one family)
and Fast3D's (`Fast3D`, Super Mario 64's microcode: the same RDP commands, its own RSP ones). Each follows a list
through the segments it's given, as the RSP would, and records

- every pointer word (`sites`: the segment and offset of the word, the command, its target), which a packer relocates:
  G_VTX, G_DL, G_MTX, G_MOVEMEM, G_SETTIMG, G_SETZIMG, G_SETCIMG and the address a G_BRANCH_Z or G_LOAD_UCODE takes
  from the G_RDPHALF_1 before it;
- every segment a list refers to (`refs`), and each call into a segment set at draw time (`draw_calls`: one the actor
  or the scene's draw config sets, given as `draw`), never followed;
- every byte range it reads (`reads`: the lists themselves, vertices, texels and palettes by what each load reads,
  matrices, lights), which a packer keeps;
- its triangles (each corner's place, position, texture coordinates, colour or normal, matrix and texture), textures,
  combiners and modes, for counts and for proving a packed copy draws what its source does (`signature`).

It refuses what it can't be sure of: an opcode it doesn't know, a list that runs off its file, a load past its file, a
list nested deeper than the microcode's stack, and (strict, the default) a pointer into a segment neither given nor set
at draw time.

A walk keeps one RSP state over all the lists it runs (the vertex buffer, the texture, the modes and, for Fast3D, the
lights): lists run one after another in the order the game draws them inherit what the ones before set, as on the
console (Mario's head draws its logo in the light his torso's list loaded).
"""

import hashlib
import struct
from collections import Counter, namedtuple

FMT = {0: "RGBA", 1: "YUV", 2: "CI", 3: "IA", 4: "I"}
SIZ_BITS = {0: 4, 1: 8, 2: 16, 3: 32}
NAMES = {
    0x00: "NOOP", 0x01: "VTX", 0x02: "MODIFYVTX", 0x03: "CULLDL", 0x04: "BRANCH_Z", 0x05: "TRI1", 0x06: "TRI2",
    0x07: "QUAD", 0xC0: "RDPNOOP", 0xD7: "TEXTURE", 0xD8: "POPMTX", 0xD9: "GEOMETRYMODE", 0xDA: "MTX",
    0xDB: "MOVEWORD", 0xDC: "MOVEMEM", 0xDD: "LOAD_UCODE", 0xDE: "DL", 0xDF: "ENDDL", 0xE0: "SPNOOP",
    0xE1: "RDPHALF_1", 0xE2: "SETOTHERMODE_L", 0xE3: "SETOTHERMODE_H", 0xE4: "TEXRECT", 0xE5: "TEXRECTFLIP",
    0xE6: "RDPLOADSYNC", 0xE7: "RDPPIPESYNC", 0xE8: "RDPTILESYNC", 0xE9: "RDPFULLSYNC", 0xEA: "SETKEYGB",
    0xEB: "SETKEYR", 0xEC: "SETCONVERT", 0xED: "SETSCISSOR", 0xEE: "SETPRIMDEPTH", 0xEF: "RDPSETOTHERMODE",
    0xF0: "LOADTLUT", 0xF1: "RDPHALF_2", 0xF2: "SETTILESIZE", 0xF3: "LOADBLOCK", 0xF4: "LOADTILE", 0xF5: "SETTILE",
    0xF6: "FILLRECT", 0xF7: "FILLCOLOR", 0xF8: "FOGCOLOR", 0xF9: "BLENDCOLOR", 0xFA: "PRIMCOLOR", 0xFB: "ENVCOLOR",
    0xFC: "SETCOMBINE", 0xFD: "SETTIMG", 0xFE: "SETZIMG", 0xFF: "SETCIMG",
}
G_VTX, G_BRANCH_Z, G_TRI1, G_TRI2, G_QUAD = 0x01, 0x04, 0x05, 0x06, 0x07
G_MTX, G_MOVEWORD, G_MOVEMEM, G_LOAD_UCODE, G_DL, G_ENDDL = 0xDA, 0xDB, 0xDC, 0xDD, 0xDE, 0xDF
G_RDPHALF_1, G_TEXRECT, G_TEXRECTFLIP = 0xE1, 0xE4, 0xE5
G_LOADTLUT, G_SETTILESIZE, G_LOADBLOCK, G_LOADTILE, G_SETTILE = 0xF0, 0xF2, 0xF3, 0xF4, 0xF5
G_SETCOMBINE, G_SETTIMG, G_SETZIMG, G_SETCIMG, G_GEOMETRYMODE = 0xFC, 0xFD, 0xFE, 0xFF, 0xD9
G_MW_SEGMENT = 0x06
G_LIGHTING = 0x00020000
MTX_SIZE = 0x40
DL_STACK = 18          # How deep the microcode's G_DL stack goes
VERTEX_BUFFER = 32     # F3DEX2's vertices at once
MAX_COMMANDS = 1 << 20  # A list that runs on this long is a loop

Site = namedtuple("Site", "seg at op target")     # a pointer word: in segment `seg` at offset `at` (the word itself)
Read = namedtuple("Read", "seg start end kind")    # bytes [start, end) of segment `seg` a list reads


class GbiError(ValueError):
    pass


def u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


class Walk:
    """F3DEX2 display lists walked through `segments` ({segment: bytes}); calls into `draw` segments recorded, not
    followed. Call run(address) for each root; the records add up over the roots."""

    NAMES = NAMES
    DL_STACK = DL_STACK
    VERTEX_BUFFER = VERTEX_BUFFER
    TRI_SCALE = 2          # a triangle's vertex index is its slot times this

    def __init__(self, segments, draw=(), strict=True, mtx_seg=0x0D, max_commands=MAX_COMMANDS):
        self.segments = dict(segments)
        self.max_commands = max_commands
        self.draw = set(draw)
        self.strict = strict
        self.mtx_seg = mtx_seg
        self.sites, self._site_keys = [], set()
        self.reads = []
        self.refs = Counter()         # every pointer word's target segment
        self.draw_calls = Counter()   # G_DL / G_BRANCH_Z into a draw-time segment
        self.unknown_refs = Counter()  # (not strict) targets in a segment neither given nor draw-time
        self.segment_sets = []        # G_MOVEWORD G_MW_SEGMENT in a list: (segment, base)
        self.ops = Counter()
        self.cmds = self.calls = self.vtx_loads = 0
        self.tris = []
        self.textures = Counter()     # a triangle's texture (image address, format, bits, size, palette): its uses
        self.loaded = {}              # image address -> bytes its loads read
        self.images = set()           # the images loaded as textures (not palettes): their addresses
        self.combiners, self.othermodes = set(), set()
        self.geometry = 0
        self.lit = False              # lighting turned on by some list
        self.lit_tris = 0             # triangles drawn with it on (a room's are unlit: their colours baked in)
        self.unloaded_images = 0      # a SETTIMG no load read (kept as a pointer to one byte)
        self._vbuf = [None] * self.VERTEX_BUFFER
        self._timg = None             # (fmt, siz, width, address, site key)
        self._timg_loaded = True
        self._tiles = {}              # tile -> its descriptor (fmt, siz, tmem, pal, size), as SETTILE and SETTILESIZE set
        self._tmem = {}               # TMEM word address -> the image a texture load put there
        self._tluts = {}              # TMEM word address -> (palette address, entries) a LOADTLUT put there
        self._mtx = None
        self._steps = 0

    # --- addresses

    def where(self, addr):
        """(segment, offset) of a given segment's address, or None"""
        seg = addr >> 24
        if seg in self.segments:
            return seg, addr & 0xFFFFFF
        return None

    def note_target(self, addr, what):
        """Note a pointer's target segment; refuse one neither given nor draw-time (strict)"""
        seg = addr >> 24
        self.refs[seg] += 1
        if seg in self.segments or seg in self.draw:
            return
        if self.strict:
            raise GbiError("%s points into segment 0x%X (0x%08X), neither given nor set at draw time" %
                           (what, seg, addr))
        self.unknown_refs[seg] += 1

    def _site(self, seg, at, op, target):
        self.note_target(target, self.NAMES.get(op, "0x%02X" % op))
        if (seg, at) not in self._site_keys:
            self._site_keys.add((seg, at))
            self.sites.append(Site(seg, at, op, target))

    def _read(self, addr, n, kind):
        """A read of n bytes at a given segment's address (refused past its file); None for a draw-time segment's"""
        w = self.where(addr)
        if w is None:
            return None
        seg, off = w
        if n <= 0 or off + n > len(self.segments[seg]):
            raise GbiError("a %s read of 0x%X bytes at 0x%08X runs past its file (0x%X bytes)" %
                           (kind, n, addr, len(self.segments[seg])))
        self.reads.append(Read(seg, off, off + n, kind))
        return seg, off

    # --- the walk

    def run(self, addr, depth=0):
        """Walk the list at `addr` (and every list it calls)"""
        if depth == 0:
            self.note_target(addr, "a root list")
        w = self.where(addr)
        if w is None:
            if addr >> 24 in self.draw:
                self.draw_calls[addr >> 24] += 1
            return
        if depth >= self.DL_STACK:
            raise GbiError("a list nested deeper than the microcode's stack (%d) at 0x%08X" % (self.DL_STACK, addr))
        seg, start = w
        data = self.segments[seg]
        off = start
        try:
            while True:
                if off + 8 > len(data):
                    raise GbiError("the list at 0x%08X runs off its file (0x%X bytes)" % (addr, len(data)))
                self._steps += 1
                if self._steps > self.max_commands:
                    raise GbiError("the list at 0x%08X runs on past %d commands" % (addr, self.max_commands))
                w0, w1 = struct.unpack_from(">II", data, off)
                op = w0 >> 24
                self.cmds += 1
                self.ops[op] += 1
                if self._command(seg, off, op, w0, w1, data, depth):
                    off += 8
                    break
                off += 8
                if op in (G_TEXRECT, G_TEXRECTFLIP):
                    off += 16  # its RDPHALF_1 and RDPHALF_2 (texture coordinates, not addresses)
        finally:
            self.reads.append(Read(seg, start, off, "dl"))
        if depth == 0:
            self._end_image()

    def _command(self, seg, off, op, w0, w1, data, depth):
        """One command; True when the list ends here"""
        if op == G_VTX:
            n = (w0 >> 12) & 0xFF
            end = (w0 >> 1) & 0x7F
            if n == 0 or end > VERTEX_BUFFER or n > end:
                raise GbiError("G_VTX of %d vertices to %d at 0x%X:0x%X" % (n, end, seg, off))
            self._site(seg, off + 4, op, w1)
            self.vtx_loads += 1
            r = self._read(w1, n * 16, "vtx")
            for i in range(n):
                self._vbuf[end - n + i] = self._vertex(r, i) if r else None
        elif op == G_TRI1:
            self._tri((w0 >> 16) & 0xFF, (w0 >> 8) & 0xFF, w0 & 0xFF)
        elif op in (G_TRI2, G_QUAD):
            self._tri((w0 >> 16) & 0xFF, (w0 >> 8) & 0xFF, w0 & 0xFF)
            self._tri((w1 >> 16) & 0xFF, (w1 >> 8) & 0xFF, w1 & 0xFF)
        elif op == G_DL:
            self._site(seg, off + 4, op, w1)
            self.calls += 1
            self.run(w1, depth + 1)
            if (w0 >> 16) & 0xFF:  # G_DL_NOPUSH: a branch, this list ends
                return True
        elif op == G_ENDDL:
            return True
        elif op == G_RDPHALF_1:
            nxt = u32(data, off + 8) >> 24 if off + 12 <= len(data) else None
            if nxt == G_LOAD_UCODE:
                raise GbiError("a list that loads microcode at 0x%X:0x%X" % (seg, off))
            if nxt == G_BRANCH_Z:  # gSPBranchLessZ: the list it may branch to, then this one goes on
                self._site(seg, off + 4, G_BRANCH_Z, w1)
                self.calls += 1
                self.run(w1, depth + 1)
        elif op == G_MTX:
            self._site(seg, off + 4, op, w1)
            if (w1 >> 24) == self.mtx_seg:
                self._mtx = (w1 & 0xFFFFFF) // MTX_SIZE
            else:
                self._read(w1, MTX_SIZE, "mtx")
        elif op == G_MOVEMEM:
            self._site(seg, off + 4, op, w1)
            self._read(w1, (((w0 >> 19) & 0x1F) + 1) * 8, "mem")
        elif op == G_MOVEWORD:
            if (w0 >> 16) & 0xFF == G_MW_SEGMENT:
                self.segment_sets.append(((w0 & 0xFFFF) // 4, w1))
        elif op == G_SETTIMG:
            self._end_image()
            self._site(seg, off + 4, op, w1)
            self._timg = ((w0 >> 21) & 7, (w0 >> 19) & 3, (w0 & 0xFFF) + 1, w1)
            self._timg_loaded = False
        elif op in (G_SETZIMG, G_SETCIMG):
            self._site(seg, off + 4, op, w1)
        elif op == G_SETTILE:
            # The descriptor's format, TMEM address and palette; its size (SETTILESIZE's) is kept
            self._tiles.setdefault((w1 >> 24) & 7, {}).update(fmt=(w0 >> 21) & 7, siz=(w0 >> 19) & 3,
                                                               tmem=w0 & 0x1FF, pal=(w1 >> 20) & 0xF)
        elif op == G_SETTILESIZE:
            tile = (w1 >> 24) & 7
            w = (((w1 >> 12) & 0xFFF) - ((w0 >> 12) & 0xFFF)) // 4 + 1
            h = ((w1 & 0xFFF) - (w0 & 0xFFF)) // 4 + 1
            self._tiles.setdefault(tile, {})["size"] = (w, h)
        elif op in (G_LOADBLOCK, G_LOADTILE, G_LOADTLUT):
            self._load(op, w0, w1)
        elif op == G_GEOMETRYMODE:
            self.geometry = (self.geometry & (w0 & 0xFFFFFF)) | w1
            if self.geometry & G_LIGHTING:
                self.lit = True
        elif op == G_SETCOMBINE:
            self.combiners.add(((w0 & 0xFFFFFF) << 32) | w1)
        elif op in (0xE2, 0xE3):
            self.othermodes.add((op, w0 & 0xFFFFFF, w1))
        elif op not in NAMES or op in (G_LOAD_UCODE, 0xFE, 0xFF):
            raise GbiError("an opcode the walker doesn't know, 0x%02X, at 0x%X:0x%X" % (op, seg, off))
        return False

    def _load(self, op, w0, w1):
        if self._timg is None:
            raise GbiError("a texture load with no image set")
        fmt, siz, width, addr = self._timg
        tile = (w1 >> 24) & 7
        tmem = self._tiles.get(tile, {}).get("tmem", 0)
        if op == G_LOADBLOCK:
            texels = ((w1 >> 12) & 0xFFF) + 1
            n = (texels * SIZ_BITS[siz] + 7) // 8
            kind = "tex"
        elif op == G_LOADTILE:
            uls, ult = ((w0 >> 12) & 0xFFF) >> 2, (w0 & 0xFFF) >> 2
            lrs, lrt = ((w1 >> 12) & 0xFFF) >> 2, (w1 & 0xFFF) >> 2
            n = ((lrt * width + lrs + 1) * SIZ_BITS[siz] + 7) // 8  # from the image's start: its pointer is kept
            kind = "tex"
        else:
            n = (((w1 >> 14) & 0x3FF) + 1) * 2
            kind = "tlut"
            self._tluts[tmem] = (addr, n // 2)
        if self._read(addr, n, kind) is not None:
            self.loaded[addr] = max(self.loaded.get(addr, 0), n)
        if kind == "tex":
            self.images.add(addr)
        self._timg_loaded = True
        if op != G_LOADTLUT:
            self._tmem[tmem] = self._timg  # into TMEM at the load tile's address: a tile set later reads it there

    def _end_image(self):
        """A SETTIMG no load read: its pointer still needs a kept target (one byte)"""
        if self._timg is not None and not self._timg_loaded:
            if self._read(self._timg[3], 1, "timg") is not None:
                self.unloaded_images += 1
            self._timg_loaded = True

    def _vertex(self, where, i):
        seg, off = where
        o = off + i * 16
        x, y, z, _f, s, t, r, g, b, a = struct.unpack_from(">hhhHhhBBBB", self.segments[seg], o)
        return (seg, o, x, y, z, s, t, (r, g, b, a), self._mtx, None)

    def _texture(self):
        """The render tile's texture as the RDP reads it at a triangle: (image address, format, bits, width, height,
        palette). The image is what a load put at the tile's TMEM address (a palette loaded after the texture, by the
        same load tile, leaves it there); a CI texture's palette is the TLUT loaded over TMEM's upper half at 0x100
        (a CI4 tile's, 16 entries further for each palette number)"""
        t0 = self._tiles.get(0)
        if not t0 or "fmt" not in t0:
            return None
        src = self._tmem.get(t0.get("tmem", 0))
        if src is None:
            return None
        size = t0.get("size") or (0, 0)
        pal = None
        if t0["fmt"] == 2:
            want = 0x100 + (16 * t0.get("pal", 0) if SIZ_BITS[t0["siz"]] == 4 else 0)
            for start, (addr, count) in self._tluts.items():
                if start <= want < start + count:
                    pal = addr + (want - start) * 2
        return (src[3], FMT.get(t0["fmt"], "?"), SIZ_BITS[t0["siz"]], size[0], size[1], pal)

    def _tri(self, a, b, c):
        """A triangle of three vertex indices; True if it was drawn (none of its corners in a draw-time segment)"""
        vs = []
        for i in (a, b, c):
            if i % self.TRI_SCALE or i // self.TRI_SCALE >= self.VERTEX_BUFFER:
                raise GbiError("a triangle's vertex index %d isn't one of the buffer's" % i)
            vs.append(self._vbuf[i // self.TRI_SCALE])
        if None in vs:
            return False
        # The texture is the RDP's at the triangle (a vertex loaded before a texture was set takes the one drawn with)
        tex = self._texture()
        vs = [v[:9] + (tex,) + v[10:] for v in vs]
        self.tris.append(tuple(vs))
        if self.geometry & G_LIGHTING:
            self.lit_tris += 1
        if vs[0][9]:
            self.textures[vs[0][9]] += 1
        return True

    # --- what it found

    def vertices(self):
        """The distinct vertices the triangles use, by place"""
        return {(v[0], v[1]) for t in self.tris for v in t}

    def signature(self):
        """Each triangle as what it draws (positions, texture coordinates, colours or normals, matrix, the texture's
        format and the hash of its loaded bytes): equal for a packed copy and its source"""
        out = []
        for t in self.tris:
            key = t[0][9]
            tex = None
            if key:
                w = self.where(key[0])
                if w:
                    seg, off = w
                    n = self.loaded.get(key[0], 0)
                    tex = hashlib.sha1(self.segments[seg][off:off + n]).hexdigest()
            out.append((tuple(v[2:9] for v in t), tex, key[1:5] if key else None))
        return out


# Fast3D (F3D, Super Mario 64's microcode): its RSP commands, and the RDP commands it shares with F3DEX2
F3D_NAMES = {
    0x00: "SPNOOP", 0x01: "MTX", 0x03: "MOVEMEM", 0x04: "VTX", 0x06: "DL", 0xB2: "RDPHALF_CONT", 0xB3: "RDPHALF_2",
    0xB4: "RDPHALF_1", 0xB6: "CLEARGEOMETRYMODE", 0xB7: "SETGEOMETRYMODE", 0xB8: "ENDDL", 0xB9: "SETOTHERMODE_L",
    0xBA: "SETOTHERMODE_H", 0xBB: "TEXTURE", 0xBC: "MOVEWORD", 0xBD: "POPMTX", 0xBE: "CULLDL", 0xBF: "TRI1",
}
F3D_RDP = {op for op in NAMES if op == 0xC0 or op >= G_TEXRECT}  # what F3DEX2's walk does for both microcodes
F3D_NAMES.update({op: NAMES[op] for op in F3D_RDP})
F3D_MTX, F3D_MOVEMEM, F3D_VTX, F3D_DL = 0x01, 0x03, 0x04, 0x06
F3D_CLEARGEOMETRYMODE, F3D_SETGEOMETRYMODE, F3D_ENDDL = 0xB6, 0xB7, 0xB8
F3D_SETOTHERMODE_L, F3D_SETOTHERMODE_H, F3D_MOVEWORD, F3D_TRI1 = 0xB9, 0xBA, 0xBC, 0xBF
F3D_MV_L0, F3D_MV_L7 = 0x86, 0x94     # G_MOVEMEM's light slots, two apart (a Light is 16 bytes)
F3D_MW_NUMLIGHT = 0x02


class Fast3D(Walk):
    """Fast3D display lists (Super Mario 64's microcode) walked as Walk walks F3DEX2's, with the same records: a
    16-vertex buffer, G_TRI1's indices ten times the slot, a 10-deep G_DL stack, the geometry mode set and cleared by
    two commands, and the lights loaded by G_MOVEMEM into slots that stay loaded from one list to the next.

    Beyond Walk's records: `lights` (each slot's address, as last loaded), `light_sets` (the distinct lights loaded),
    `materials` (for each triangle: the lights in force, the combiner and the texture) and `unlit_by_light` (triangles
    drawn with lighting on before any light was loaded: they'd take whatever the RSP held)."""

    NAMES = F3D_NAMES
    DL_STACK = 10
    VERTEX_BUFFER = 16
    TRI_SCALE = 10

    def __init__(self, segments, draw=(), strict=True, mtx_seg=None, max_commands=MAX_COMMANDS, geometry=0,
                 numlights=None):
        """`geometry` and `numlights`: the state the game sets before the lists (Mario 64's init_rsp turns lighting
        on, with one light, at each frame's start)"""
        super().__init__(segments, draw=draw, strict=strict, mtx_seg=mtx_seg, max_commands=max_commands)
        self.geometry = geometry
        self.lit = bool(geometry & G_LIGHTING)
        self.lights = {}           # slot -> address its light was loaded from
        self.light_sets = set()    # every light's address loaded
        self.numlights = numlights  # G_MW_NUMLIGHT's count, once set
        self.materials = []        # per triangle: (lights in force, combiner, texture)
        self.unlit_by_light = 0
        self._combine = None

    def _command(self, seg, off, op, w0, w1, data, depth):
        if op == F3D_VTX:
            n = ((w0 >> 20) & 0xF) + 1
            v0 = (w0 >> 16) & 0xF
            if (w0 & 0xFFFF) != n * 16 or v0 + n > self.VERTEX_BUFFER:
                raise GbiError("G_VTX of %d vertices to slot %d (%d bytes) at 0x%X:0x%X" %
                               (n, v0, w0 & 0xFFFF, seg, off))
            self._site(seg, off + 4, op, w1)
            self.vtx_loads += 1
            r = self._read(w1, n * 16, "vtx")
            for i in range(n):
                self._vbuf[v0 + i] = self._vertex(r, i) if r else None
        elif op == F3D_TRI1:
            self._tri((w1 >> 16) & 0xFF, (w1 >> 8) & 0xFF, w1 & 0xFF)
        elif op == F3D_DL:
            self._site(seg, off + 4, op, w1)
            self.calls += 1
            self.run(w1, depth + 1)
            if (w0 >> 16) & 0xFF:  # G_DL_NOPUSH: a branch, this list ends
                return True
        elif op == F3D_ENDDL:
            return True
        elif op == F3D_MTX:
            self._site(seg, off + 4, op, w1)
            if self.mtx_seg is not None and (w1 >> 24) == self.mtx_seg:
                self._mtx = (w1 & 0xFFFFFF) // MTX_SIZE
            else:
                self._read(w1, MTX_SIZE, "mtx")
        elif op == F3D_MOVEMEM:
            self._site(seg, off + 4, op, w1)
            self._read(w1, w0 & 0xFFFF, "mem")
            slot = (w0 >> 16) & 0xFF
            if F3D_MV_L0 <= slot <= F3D_MV_L7 and not slot % 2:
                self.lights[(slot - F3D_MV_L0) // 2] = w1
                self.light_sets.add(w1)
        elif op == F3D_MOVEWORD:
            index, offset = w0 & 0xFF, (w0 >> 8) & 0xFFFF
            if index == G_MW_SEGMENT:
                self.segment_sets.append((offset // 4, w1))
            elif index == F3D_MW_NUMLIGHT:
                self.numlights = ((w1 & 0x7FFFFFFF) // 32) - 1
        elif op == F3D_SETGEOMETRYMODE:
            self.geometry |= w1
            if self.geometry & G_LIGHTING:
                self.lit = True
        elif op == F3D_CLEARGEOMETRYMODE:
            self.geometry &= ~w1
        elif op in (F3D_SETOTHERMODE_L, F3D_SETOTHERMODE_H):
            self.othermodes.add((op, w0 & 0xFFFFFF, w1))
        elif op in (0x00, 0xB2, 0xB3, 0xB4, 0xBB, 0xBD, 0xBE):
            pass  # no pointer, nothing drawn: a no-op, a texture rectangle's half-words, G_TEXTURE, a pop, a cull
        elif op in F3D_RDP:
            if op == G_SETCOMBINE:
                self._combine = ((w0 & 0xFFFFFF) << 32) | w1
            return Walk._command(self, seg, off, op, w0, w1, data, depth)
        else:
            raise GbiError("an opcode the Fast3D walker doesn't know, 0x%02X, at 0x%X:0x%X" % (op, seg, off))
        return False

    def _tri(self, a, b, c):
        if not Walk._tri(self, a, b, c):
            return False
        lit = bool(self.geometry & G_LIGHTING)
        if lit and 0 not in self.lights:
            self.unlit_by_light += 1
        count = self.numlights if self.numlights is not None else 1
        lights = tuple(self.lights.get(i) for i in range(count + 1)) if lit else ()
        self.materials.append((lights, self._combine, self.tris[-1][0][9]))
        return True


# The combiner's inputs by their place (G_CCMUX_* and G_ACMUX_*), each cycle's (a - b) * c + d
CC_A = ("COMBINED", "TEXEL0", "TEXEL1", "PRIMITIVE", "SHADE", "ENVIRONMENT", "1", "NOISE")
CC_B = ("COMBINED", "TEXEL0", "TEXEL1", "PRIMITIVE", "SHADE", "ENVIRONMENT", "CENTER", "K4")
CC_C = ("COMBINED", "TEXEL0", "TEXEL1", "PRIMITIVE", "SHADE", "ENVIRONMENT", "SCALE", "COMBINED_ALPHA",
        "TEXEL0_ALPHA", "TEXEL1_ALPHA", "PRIMITIVE_ALPHA", "SHADE_ALPHA", "ENV_ALPHA", "LOD_FRACTION",
        "PRIM_LOD_FRAC", "K5")
CC_D = ("COMBINED", "TEXEL0", "TEXEL1", "PRIMITIVE", "SHADE", "ENVIRONMENT", "1", "0")
AC_ABD = ("COMBINED", "TEXEL0", "TEXEL1", "PRIMITIVE", "SHADE", "ENVIRONMENT", "1", "0")
AC_C = ("LOD_FRACTION", "TEXEL0", "TEXEL1", "PRIMITIVE", "SHADE", "ENVIRONMENT", "PRIM_LOD_FRAC", "0")
READS_PRIM = ("PRIMITIVE", "PRIMITIVE_ALPHA", "PRIM_LOD_FRAC")
READS_ENV = ("ENVIRONMENT", "ENV_ALPHA")
CYCLES = ("1CYCLE", "2CYCLE", "COPY", "FILL")
G_PRIMCOLOR, G_ENVCOLOR, G_SETOTHERMODE_H, G_RDPSETOTHERMODE = 0xFA, 0xFB, 0xE3, 0xEF
G_MDSFT_CYCLETYPE = 20


def combine_inputs(cmb):
    """A G_SETCOMBINE's 56 bits ((w0 & 0xFFFFFF) << 32 | w1): ((colour a, b, c, d), (alpha a, b, c, d)) of each cycle,
    by name"""
    w0, w1 = (cmb >> 32) & 0xFFFFFF, cmb & 0xFFFFFFFF

    def pick(table, v):
        return table[v] if v < len(table) else "0"

    out = []
    for a, c, aa, ac, b, d, ab, ad in (
            ((w0 >> 20) & 0xF, (w0 >> 15) & 0x1F, (w0 >> 12) & 7, (w0 >> 9) & 7,
             (w1 >> 28) & 0xF, (w1 >> 15) & 7, (w1 >> 12) & 7, (w1 >> 9) & 7),
            ((w0 >> 5) & 0xF, w0 & 0x1F, (w1 >> 21) & 7, (w1 >> 18) & 7,
             (w1 >> 24) & 0xF, (w1 >> 6) & 7, (w1 >> 3) & 7, w1 & 7)):
        out.append(((pick(CC_A, a), pick(CC_B, b), pick(CC_C, c), pick(CC_D, d)),
                    (pick(AC_ABD, aa), pick(AC_ABD, ab), pick(AC_C, ac), pick(AC_ABD, ad))))
    return tuple(out)


def combine_reads(cmb, cycle=None):
    """The inputs a combiner reads, by name (both cycles', or with `cycle` "1CYCLE" its first's: the macros set both
    alike then)"""
    cycles = combine_inputs(cmb)
    if cycle == "1CYCLE":
        cycles = cycles[:1]
    return sorted({x for colour, alpha in cycles for x in colour + alpha} - {"0", "1"})


CallSite = namedtuple("CallSite", "seg at target cycle combiner reads prim env prim_set env_set tiles")


class CallWalk(Walk):
    """A Walk that also records each call into a draw-time segment (`call_sites`, in the order walked): where the call
    is, the segment it calls, and what draws after it: the cycle type and the combiner in force at its first triangle
    (`cycle`: None when no list of the walk set it, the game's then; `combiner`, its 56 bits; `reads`, its inputs by
    name, both cycles' unless it's "1CYCLE"; `prim` and `env`, whether it reads the primitive or the
    environment colour), whether a list of the walk set either colour before the call (`prim_set`, `env_set`), and the
    tiles whose sizes or loads its lists set between the call and that triangle (`tiles`). Each root starts with none
    set (what the game set before the lists isn't the walk's). Names and offsets only: never a colour."""

    def __init__(self, segments, draw=(), strict=True, mtx_seg=0x0D, max_commands=MAX_COMMANDS):
        super().__init__(segments, draw=draw, strict=strict, mtx_seg=mtx_seg, max_commands=max_commands)
        self.call_sites = []
        self._pending = []
        self._reset_rdp()

    def _reset_rdp(self):
        self._combine, self._mode_h, self._prim_set, self._env_set = None, None, False, False
        self._tiles_since = set()

    def run(self, addr, depth=0):
        if depth == 0:
            self._reset_rdp()
        super().run(addr, depth)
        if depth == 0:
            for p in self._pending:
                self.call_sites.append(CallSite(*p[:3], cycle=None, combiner=None, reads=(), prim=False,
                                                env=False, prim_set=p[3], env_set=p[4], tiles=()))
            self._pending = []

    def _command(self, seg, off, op, w0, w1, data, depth):
        if op == G_DL and (w1 >> 24) in self.draw and (w1 >> 24) not in self.segments:
            self._pending.append((seg, off + 4, w1 >> 24, self._prim_set, self._env_set))
            self._tiles_since = set()
        elif op == G_SETCOMBINE:
            self._combine = ((w0 & 0xFFFFFF) << 32) | w1
        elif op == G_PRIMCOLOR:
            self._prim_set = True
        elif op == G_ENVCOLOR:
            self._env_set = True
        elif op == G_SETOTHERMODE_H:
            length = (w0 & 0xFF) + 1
            shift = 32 - ((w0 >> 8) & 0xFF) - length
            mask = ((1 << length) - 1) << shift
            if self._mode_h is not None or shift <= G_MDSFT_CYCLETYPE < shift + length:
                self._mode_h = ((self._mode_h or 0) & ~mask) | (w1 & mask)
        elif op == G_RDPSETOTHERMODE:
            self._mode_h = w0 & 0xFFFFFF
        elif op in (G_SETTILESIZE, G_LOADBLOCK, G_LOADTILE):
            self._tiles_since.add((w1 >> 24) & 7)
        return Walk._command(self, seg, off, op, w0, w1, data, depth)

    def _tri(self, a, b, c):
        if self._pending:
            cycle = CYCLES[(self._mode_h >> G_MDSFT_CYCLETYPE) & 3] if self._mode_h is not None else None
            reads = tuple(combine_reads(self._combine, cycle)) if self._combine is not None else ()
            for p in self._pending:
                self.call_sites.append(CallSite(*p[:3], cycle=cycle, combiner=self._combine, reads=reads,
                                                prim=any(r in READS_PRIM for r in reads),
                                                env=any(r in READS_ENV for r in reads), prim_set=p[3],
                                                env_set=p[4], tiles=tuple(sorted(self._tiles_since))))
            self._pending = []
        return Walk._tri(self, a, b, c)


def summary(walk):
    """A walk's counts, as kit.py prints them (numbers and names only)"""
    by_seg = Counter(a >> 24 for a in walk.images)
    drawn = {k[0]: "%s%d" % (k[1], k[2]) for k in walk.textures}
    formats = Counter(drawn.get(a, "on another tile") for a in walk.images)
    return dict(commands=walk.cmds, calls=walk.calls, triangles=len(walk.tris), vertices=len(walk.vertices()),
                vtx_loads=walk.vtx_loads, textures=len(walk.images), textures_by_segment=dict(by_seg),
                formats=dict(formats), sites=len(walk.sites), refs=dict(walk.refs),
                draw_calls=dict(walk.draw_calls), combiners=len(walk.combiners), lit_tris=walk.lit_tris,
                unloaded_images=walk.unloaded_images, segment_sets=len(walk.segment_sets),
                lights=len(getattr(walk, "light_sets", ())), materials=len(set(getattr(walk, "materials", ()))),
                unlit_by_light=getattr(walk, "unlit_by_light", 0))
