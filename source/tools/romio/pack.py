"""
The packer: a piece of another game walked from its roots (display lists, a skeleton, a collision header, a plain
range such as a face's textures) and what they reach packed into one buffer, each range kept at its source's alignment
(mod 16), every pointer to them rewritten to the piece's own segment, and its program (program.py) made: copies of the
source's runs, zeros between them, relocations of the pointer words. Pointers into a segment set at draw time are kept
as they are; into another piece already packed (a room's into its scene's textures), relocated into that piece's.

A piece can be packed for another segment than its source's (`out_seg`: adult Link's, read from OoT's object through
segment 6, drawn through 0x0E): its sources stay keyed by their own segments for the walk, and every pointer into them
is relocated to `out_seg`, which is then the piece's own segment (its segment map, its roots, its audit).

A based piece (one placed at an offset of its file: a scene's or a room's, after the mod's header; any piece that
reads another's) has a reloc for every pointer word into its own segment and the other pieces', even one whose amount
is 0, and a base op for each of those segments naming the piece that holds it (program.py; fillkit's base op), so the
patcher can add each piece's hole offset once the piece is built.

A run of a source can be reshaped (`Packer.xform`: fillkit's transform of those bytes, the same length, in place of
their copy, the copy around it split): the piece's image is what the patcher's run of the program gives, the transform
included, and no pointer word may lie in the run unless the transform keeps its words (fillkit's keeps_words: a list
converted from another microcode, its relocations landing on words the transform left as they were, which the
patcher checks). A run can also be read whole into something smaller of the piece's own (`Packer.derive`: a geo
layout's joints, fillkit's geo_joints), laid out after what the piece keeps as a data root. A piece walked in another
microcode says so (`walker`: gbi.Fast3D for Super Mario 64's lists), and a reader that walks its roots itself (each
case of a body in its game's draw order, with one state) hands the packer its walks (`adopt`, `dl_root`).

The piece's bytes (`Piece.image`) are in memory only, for checks: what goes into the repo is its program and roots.
"""

import struct
from bisect import bisect_right
from collections import Counter, namedtuple

from . import gbi
from .program import File, Program, Range, Root, apply, sha1
from .rom import fillkit  # widen_ranges: the gated ranges' one rule

# A source: a file of the other game's ROM, read through a segment (its name, e.g. "oot:object_toki_objects"; its game;
# where it is in that ROM, e.g. ("dma", 586); its decompressed bytes)
Source = namedtuple("Source", "name game locator data")
COLLISION_HEADER, BGCAM, WATERBOX, COLLISION_POLY, COLLISION_VERTEX, SURFACE_TYPE = 0x2C, 8, 0x10, 0x10, 6, 8
LIMB_SIZE = {"lod": 0x10, "standard": 0xC}


class PackError(ValueError):
    pass


def u16(d, o):
    return struct.unpack_from(">H", d, o)[0]


def u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


class Piece:
    """A packed piece: its bytes (in memory only), its program, its roots, and where each kept source range went"""

    def __init__(self, name, seg, image, program, layout, draw, dl_roots):
        self.name, self.seg, self.image, self.program = name, seg, image, program
        self.layout = layout          # [(source segment, start, end, piece offset)] in source order
        self.draw = tuple(draw)
        self.dl_roots = dl_roots      # [(name, address in the piece)] of every list root (skeletons' limbs too)
        self._starts = {}
        for s, a, b, d in layout:
            self._starts.setdefault(s, []).append((a, b, d))

    @property
    def size(self):
        return len(self.image)

    @property
    def roots(self):
        return {r.name: r.offset for r in self.program.roots}

    def map(self, seg, off):
        """Where source offset `off` of segment `seg` landed in the piece, or None if it wasn't kept"""
        runs = self._starts.get(seg, [])
        i = bisect_right(runs, (off, float("inf"), 0)) - 1
        if i >= 0 and runs[i][0] <= off < runs[i][1]:
            return runs[i][2] + off - runs[i][0]
        return None

    def audit(self, others=()):
        """The segment audit: every list of the piece walked in its own image (and other pieces' it points into), any
        reference outside its own segment, the other pieces' and its draw-time segments refused. The walk"""
        segs = {self.seg: self.image}
        for p in others:
            segs[p.seg] = p.image
        w = gbi.Walk(segs, draw=self.draw, strict=True)
        for _, addr in self.dl_roots:
            w.run(addr)
        return w


class Packer:
    """A piece of `sources` ({segment: Source}: what its lists read through each segment, all packed into it), its
    own segment `seg`, the segments set at draw time `draw`; `external` ({segment: (bytes, Piece)}) a segment its lists
    read that is another piece's, packed before it; `based` whether it's placed at an offset of its file (the
    module's docstring: always when it reads another piece); `out_seg` the segment the packed piece is drawn
    through, when it isn't `seg` (its pointers relocated there: the module's docstring)."""

    def __init__(self, name, sources, seg=6, draw=(), external=None, based=False, out_seg=None, walker=None,
                 walker_args=None):
        self.name, self.sources, self.seg = name, dict(sources), seg
        self.out_seg = seg if out_seg is None else out_seg
        if not 0 <= self.out_seg <= 15:
            raise PackError("%s: its output segment 0x%X isn't one of the 16" % (name, self.out_seg))
        if self.out_seg != seg and self.out_seg in set(sources) | set(external or {}):
            raise PackError("%s: its output segment 0x%X is one it reads" % (name, self.out_seg))
        if self.out_seg in tuple(draw):
            raise PackError("%s: its output segment 0x%X is set at draw time" % (name, self.out_seg))
        self.external = dict(external or {})
        self.based = bool(based or self.external)
        overlap = set(self.sources) & set(self.external)
        if overlap:
            raise PackError("segment %s is both this piece's and another's" % sorted(overlap))
        segs = {s: src.data for s, src in self.sources.items()}
        segs.update({s: d for s, (d, _) in self.external.items()})
        self.draw = tuple(draw)
        self.walker, self.walker_args = walker or gbi.Walk, dict(walker_args or {})
        self.walk = self.walker(segs, draw=self.draw, strict=True, **self.walker_args)
        self.reads = []            # extra ranges (structures, plain data) on top of the walk's
        self.sites = []            # pointer words in structures: (seg, at, target)
        self.redirects = {}        # (seg, at) -> address it is made to point at (a far list made the near one)
        self.roots = []            # (name, seg, offset, kind, size: a data root's, else None)
        self.dl_roots = []         # (name, source address) of every list walked from a root
        self.xforms = []           # (transform name, seg, offset, length, params): runs reshaped in place
        self.derived = []          # (root name, transform name, seg, offset, length, params): runs read whole into
        self.numbers = []          # data roots of their own; and (name, value): numbers the reader derived

    # --- the source

    def data_of(self, seg):
        if seg in self.sources:
            return self.sources[seg].data
        if seg in self.external:
            return self.external[seg][0]
        raise PackError("segment 0x%X is none of this piece's sources" % seg)

    def _where(self, addr, what):
        seg = addr >> 24
        if seg not in self.sources and seg not in self.external:
            raise PackError("%s at 0x%08X: segment 0x%X isn't one the piece reads" % (what, addr, seg))
        return seg, addr & 0xFFFFFF

    def _range(self, seg, start, end, kind):
        if not 0 <= start < end <= len(self.data_of(seg)):
            raise PackError("a %s range 0x%X-0x%X of segment 0x%X outside its file" % (kind, start, end, seg))
        self.reads.append(gbi.Read(seg, start, end, kind))

    def _pointer(self, seg, at):
        """A pointer word in a structure: relocated with the rest (a null one is left)"""
        target = u32(self.data_of(seg), at)
        if target:
            self.walk.note_target(target, "a structure's pointer")
            self.sites.append((seg, at, target))
        return target

    # --- roots

    def dl(self, name, addr):
        """A display list the game draws by name"""
        self._where(addr, "list %s" % name)
        self.walk.run(addr)
        self.roots.append((name, addr >> 24, addr & 0xFFFFFF, "dl", None))
        self.dl_roots.append((name, addr))

    def data(self, name, addr, length):
        """A plain range the game reads by name (textures a draw sets as a segment: eyes, mouths)"""
        seg, off = self._where(addr, "data %s" % name)
        self._range(seg, off, off + length, "data")
        self.roots.append((name, seg, off, "data", length))

    def collision(self, name, addr):
        """A CollisionHeader and what it points to (the same layout in both Zelda games). Its counts"""
        seg, off = self._where(addr, "collision %s" % name)
        d = self.data_of(seg)
        self._range(seg, off, off + COLLISION_HEADER, "collision")
        n_vtx, n_poly, n_water = u16(d, off + 0xC), u16(d, off + 0x14), u16(d, off + 0x24)
        out = dict(vertices=n_vtx, polygons=n_poly, waterboxes=n_water, surfaces=0, bgcams=0)
        # Each list's pointer is relocated only when what it points to is kept (a count of 0 leaves it as it is)
        if n_vtx:
            self._range(*self._span(self._pointer(seg, off + 0x10), n_vtx * COLLISION_VERTEX, "collision vertices"))
        types, cam_max = [], -1
        if n_poly:
            ps, po = self._where(self._pointer(seg, off + 0x18), "collision polygons")
            self._range(ps, po, po + n_poly * COLLISION_POLY, "collision")
            types = [u16(self.data_of(ps), po + COLLISION_POLY * i) for i in range(n_poly)]
        if types:
            n_surf = max(types) + 1
            ss, so = self._where(self._pointer(seg, off + 0x1C), "surface types")
            self._range(ss, so, so + n_surf * SURFACE_TYPE, "collision")
            out["surfaces"] = n_surf
            cam_max = max(u32(self.data_of(ss), so + SURFACE_TYPE * i) & 0xFF for i in range(n_surf))
        if n_water:
            ws, wo = self._where(self._pointer(seg, off + 0x28), "water boxes")
            self._range(ws, wo, wo + n_water * WATERBOX, "collision")
            cam_max = max([cam_max] + [u32(self.data_of(ws), wo + WATERBOX * i + 0xC) & 0xFF
                                       for i in range(n_water)])
        if u32(d, off + 0x20) and cam_max >= 0:
            cs, co = self._where(self._pointer(seg, off + 0x20), "camera list")
            self._range(cs, co, co + (cam_max + 1) * BGCAM, "collision")
            out["bgcams"] = cam_max + 1
            for i in range(cam_max + 1):
                e = co + BGCAM * i
                count = struct.unpack_from(">h", self.data_of(cs), e + 2)[0]
                fd = self._pointer(cs, e + 4)
                if fd:
                    self._range(*self._span(fd, max(count, 3) * 6, "camera data"))
        self.roots.append((name, seg, off, "collision", None))
        return out

    def skeleton(self, name, addr, limb="lod", flex=True, far="keep"):
        """A skeleton header (flex or not) of LOD or standard limbs, its limbs and their lists; far="near" points each
        far list at its limb's near one (MM's own objects do: the far lists aren't kept). Its limbs' (child, sibling)"""
        if limb not in LIMB_SIZE:
            raise PackError("a limb type the packer doesn't know: %r" % limb)
        seg, off = self._where(addr, "skeleton %s" % name)
        d = self.data_of(seg)
        self._range(seg, off, off + (0xC if flex else 0x8), "skeleton")
        table = self._pointer(seg, off)
        count = d[off + 4]
        ts, to = self._where(table, "limb table")
        self._range(ts, to, to + 4 * count, "skeleton")
        tree = []
        for i in range(count):
            la = self._pointer(ts, to + 4 * i)
            ls, lo = self._where(la, "limb %d" % i)
            ld = self.data_of(ls)
            self._range(ls, lo, lo + LIMB_SIZE[limb], "skeleton")
            tree.append((ld[lo + 6], ld[lo + 7]))
            near = self._pointer(ls, lo + 8)
            if near:
                self.walk.run(near)
                self.dl_roots.append(("%s limb %d" % (name, i), near))
            if limb == "lod":
                if far == "near":
                    if u32(ld, lo + 12) and near:
                        self.redirects[(ls, lo + 12)] = near
                else:
                    f = self._pointer(ls, lo + 12)
                    if f:
                        self.walk.run(f)
                        self.dl_roots.append(("%s limb %d far" % (name, i), f))
        self.roots.append((name, seg, off, "skeleton-" + limb, None))
        return tree

    def xform(self, name, addr, length, params):
        """A run the piece keeps (its lists' vertices) reshaped by fillkit's transform `name` with the mod's own
        `params`, in place of its copy (the same length: the piece's layout and roots don't move)"""
        seg, off = self._where(addr, "transform %s" % name)
        if name not in fillkit.TRANSFORMS:
            raise PackError("%s: no transform %s in fillkit" % (self.name, name))
        count = fillkit.TRANSFORMS[name][1]
        if count is not None and len(params) != count:
            raise PackError("%s: %s takes %d params, not %d" % (self.name, name, count, len(params)))
        if seg not in self.sources or length <= 0:
            raise PackError("%s: a transform reads a run of one of its own sources" % self.name)
        self.xforms.append((name, seg, off, length, tuple(params)))

    def derive(self, name, addr, length, transform, params):
        """A data root of the piece's own: fillkit's transform `transform` of a run of one of its sources (read whole,
        hashed whole), laid out after what the piece keeps"""
        seg, off = self._where(addr, "derived %s" % name)
        if transform not in fillkit.TRANSFORMS or fillkit.keeps_words(transform):
            raise PackError("%s: %s isn't a transform that makes a root of its own" % (self.name, transform))
        if seg not in self.sources or length <= 0 or off + length > len(self.sources[seg].data):
            raise PackError("%s: a derived root reads a run of one of its own sources" % self.name)
        self.derived.append((name, transform, seg, off, length, tuple(params)))

    def number(self, name, value):
        """A small number the reader derived, a root of kind number (a body's part's parent): its header's #define"""
        self.numbers.append((name, value))

    def dl_root(self, name, addr):
        """A display list the game draws by name, walked by the reader itself (its walk adopted)"""
        self._where(addr, "list %s" % name)
        self.roots.append((name, addr >> 24, addr & 0xFFFFFF, "dl", None))
        self.dl_roots.append((name, addr))

    def adopt(self, walk):
        """What another piece's walk read in this piece's segments (a room's lists reading the scene file's textures
        and calling its lists): kept here, and their pointer words relocated here"""
        self.reads += [r for r in walk.reads if r.seg in self.sources]
        self.sites += [(s.seg, s.at, s.target) for s in walk.sites if s.seg in self.sources]

    def _span(self, addr, n, what):
        seg, off = self._where(addr, what)
        return seg, off, off + n, what

    # --- the piece

    def pack(self):
        """The piece: its ranges laid out, copied, its pointers relocated, its program made and checked by applying it
        to its sources"""
        order = [self.seg] + sorted(s for s in self.sources if s != self.seg)
        kept = sorted((order.index(r.seg), r.start, r.end) for r in self.walk.reads + self.reads
                      if r.seg in self.sources)
        merged = []
        for si, a, b in kept:
            if merged and merged[-1][0] == si and a <= merged[-1][2]:
                merged[-1][2] = max(merged[-1][2], b)
            else:
                merged.append([si, a, b])
        layout, ops, runs, image = [], [], {}, bytearray()
        for si, a, b in merged:
            seg = order[si]
            src = self.sources[seg]
            pad = (a - len(image)) % 16
            if pad:
                ops.append(("zero", len(image), pad))
                image += bytes(pad)
            dst = len(image)
            image += src.data[a:b]
            layout.append((seg, a, b, dst))
            ops.append(("copy", src.name, a, dst, b - a))
            runs.setdefault(seg, []).append((a, b - a))
        # Each source's gated ranges: its copies' runs, a short one widened to fillkit's RANGE_MIN inside its file (a
        # sha1 of a few bytes would give them away)
        for _name, _t, seg, a, n, _p in self.derived:
            runs.setdefault(seg, []).append((a, n))
        ranges = [Range(self.sources[seg].name, a, n, sha1(self.sources[seg].data[a:a + n]))
                  for seg in order if seg in runs
                  for a, n in fillkit.widen_ranges(runs[seg], len(self.sources[seg].data))]
        for name, seg, a, n, params in self.xforms:
            at = next((i for i, o in enumerate(ops) if o[0] == "copy" and o[1] == self.sources[seg].name and
                       o[2] <= a and a + n <= o[2] + o[4]), None)
            if at is None:
                raise PackError("%s: the transform %s at 0x%X:0x%X+0x%X reshapes bytes the piece doesn't keep in one run"
                                % (self.name, name, seg, a, n))
            _c, fname, frm, dst, length = ops[at]
            to = dst + a - frm
            pointers = [w for s, w, *_t in self.walk.sites + self.sites if s == seg] + \
                       [w for s, w in self.redirects if s == seg]
            if not fillkit.keeps_words(name) and any(a - 3 <= w < a + n for w in pointers):
                raise PackError("%s: the transform %s's run 0x%X:0x%X+0x%X holds a pointer word" % (
                    self.name, name, seg, a, n))
            try:
                out = fillkit.TRANSFORMS[name][0](bytes(image[to:to + n]), params)
            except fillkit.FillError as e:
                raise PackError("%s: %s" % (self.name, e)) from None
            if len(out) != n:
                raise PackError("%s: the transform %s gave 0x%X bytes, not 0x%X" % (self.name, name, len(out), n))
            image[to:to + n] = out
            split = [("copy", fname, frm, dst, a - frm)] if a > frm else []
            split.append(("xform", name, fname, a, n, to, n, params))
            if a + n < frm + length:
                split.append(("copy", fname, a + n, to + n, frm + length - a - n))
            ops[at:at + 1] = split
        derived_roots = []
        for name, tname, seg, a, n, params in self.derived:
            pad = -len(image) % 16
            if pad:
                ops.append(("zero", len(image), pad))
                image += bytes(pad)
            try:
                out = fillkit.TRANSFORMS[tname][0](bytes(self.sources[seg].data[a:a + n]), params)
            except fillkit.FillError as e:
                raise PackError("%s: %s" % (self.name, e)) from None
            ops.append(("xform", tname, self.sources[seg].name, a, n, len(image), len(out), params))
            derived_roots.append(Root(name, len(image), "data", len(out)))
            image += out
        tail = -len(image) % 16
        if tail or not image:
            tail = tail or 16
            ops.append(("zero", len(image), tail))
            image += bytes(tail)
        out = self.out_seg
        piece = Piece(self.name, out, bytes(image), None, layout, self.draw, [])

        relocs = {}
        for seg, at, _op, target in self.walk.sites:
            if seg in self.sources:
                relocs[(seg, at)] = target
        for seg, at, target in self.sites:
            if seg in self.sources:
                relocs[(seg, at)] = target
        relocs.update(self.redirects)
        reloc_ops, holders = [], {}
        for (seg, at), target in sorted(relocs.items(), key=lambda kv: piece.map(*kv[0]) or 0):
            site = piece.map(seg, at)
            if site is None:
                continue  # a pointer in data the piece doesn't keep

            tseg, toff = target >> 24, target & 0xFFFFFF
            if tseg in self.sources:
                newseg, new = out, piece.map(tseg, toff)
            elif tseg in self.external:
                other = self.external[tseg][1]
                if other is None:
                    raise PackError("%s: segment 0x%X's piece isn't packed yet" % (self.name, tseg))
                newseg, new = other.seg, other.map(tseg, toff)
                holders[newseg] = other.name
            elif tseg in self.draw:
                continue  # set at draw time: the word stays as it is
            else:
                raise PackError("%s: the pointer at 0x%X:0x%X points into segment 0x%X, which is neither the piece's "
                                "nor set at draw time" % (self.name, seg, at, tseg))
            if new is None:
                raise PackError("%s: the pointer at 0x%X:0x%X points to 0x%08X, which the piece doesn't keep" %
                                (self.name, seg, at, target))
            word = u32(image, site)
            add = (new - (word & 0xFFFFFF)) & 0xFFFFFF
            final = (newseg << 24) | new
            if final != word or self.based:
                reloc_ops.append(("reloc", site, newseg, add))
                struct.pack_into(">I", image, site, final)
        files = []
        for seg in order:
            s = self.sources[seg]
            if any(r.file == s.name for r in ranges):
                files.append(File(s.name, s.game, s.locator, len(s.data), sha1(s.data)))
        roots = []
        for name, seg, off, kind, size in self.roots:
            if seg in self.sources:
                roots.append(Root(name, piece.map(seg, off), kind, size))
        roots += derived_roots + [Root(name, value, "number") for name, value in self.numbers]
        segments = {out: "own"}
        segments.update({s: "draw" for s in self.draw})
        for s, (_data, other) in self.external.items():
            if other is not None:
                holders.setdefault(other.seg, other.name)
        segments.update({s: "piece" for s in holders})
        bases = []
        if self.based:
            bases = [("base", out, self.name)] + [("base", s, n) for s, n in sorted(holders.items())]
        program = Program(self.name, len(image), sha1(bytes(image)), segments, files, ranges,
                          ops + reloc_ops + bases, roots, holders)
        built = apply(program, {self.sources[s].name: self.sources[s].data for s in self.sources})
        if built != bytes(image):
            raise PackError("%s: its program doesn't rebuild it" % self.name)
        dl_roots = []
        for name, addr in self.dl_roots:
            seg, off = addr >> 24, addr & 0xFFFFFF
            if seg in self.sources:
                dl_roots.append((name, (out << 24) | piece.map(seg, off)))
        return Piece(self.name, out, built, program, layout, self.draw, dl_roots)


def segment_refs(walk):
    """{segment: pointer words into it} of a walk, as printed"""
    return dict(sorted(Counter(walk.refs).items()))
