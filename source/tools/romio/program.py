"""
A piece's program: how the patcher rebuilds a piece of another game from the player's own ROM, in numbers only. The
packer (pack.py) writes one; tools/foreign.py commits it as tools/fills/<name>.fill and turns it into the ROM's table;
the patcher (tools/fillkit.py) runs it. apply() here is the readers' own pure-Python run of it, for the tests and the
proofs: fillkit's interpreter is the one players run, and the two must agree.

The text, one line each, in this order (numbers in hex, 0x...; a name has no spaces):

    format mmwtf-fill 2
    piece NAME size SIZE sha1 SHA1           the piece: its size (16-aligned) and the sha1 of its bytes, all ops run
    segment SEG own|draw                     its own segment (its pointers into itself), and each set at draw time
    segment SEG piece NAME                   a segment another piece holds (a room's 2: its scene file's piece), its
                                             pointers relocated into that piece
    file FILE GAME LOCATOR... SIZE SHA1      a source file: its game (oot, sm64), where it is in that ROM (dma INDEX:
                                             file INDEX of the ROM's own file table; mio0 START END or raw START END: a
                                             range of the ROM), its decompressed size and sha1
    range FILE FROM LEN SHA1                 the sha1 of bytes [FROM, FROM+LEN) of a source: each copy lies inside
                                             one, so a ROM whose file differs elsewhere still passes; RANGE_MIN bytes
                                             or more (a short copy's run widened: fillkit.widen_ranges)
    copy FILE FROM TO LEN                    the ops, run in order: LEN bytes of FILE at FROM to piece+TO
    zero TO LEN                              LEN zero bytes at piece+TO (the padding that keeps a run's alignment)
    reloc TO NEWSEG ADD                      the address word at piece+TO, w, becomes
                                             ((w & 0xFFFFFF) + ADD) & 0xFFFFFF | NEWSEG << 24: only offsets and the new
                                             segment are numbers of the program, never a word of the source
    put32 TO WORD...                         the mod's own words at piece+TO (at most 1/16 of the piece and 4 KB)
    xform NAME FILE FROM LEN TO OUTLEN PARAM...
                                             fillkit's transform NAME (its TRANSFORMS) of LEN bytes of FILE at FROM,
                                             OUTLEN bytes written at piece+TO, its params the mod's own numbers (a
                                             blade reshaped: vtx_taper)
    base SEG NAME                            the relocs into SEG count from the start of the piece NAME (this one, for
                                             its own segment, or the one that holds SEG), which lies at its hole's
                                             offset in its file: added to them when it's filled (fillkit's base op)
    root NAME OFFSET KIND [SIZE]             a place in the piece the game's code names (a #define of the piece's
                                             header): KIND dl, collision, skeleton-lod, skeleton-standard or data (a
                                             data root with its size in bytes, its header's NAME_SIZE), or number (not
                                             a place: a small number the reader derived, OFFSET the number itself,
                                             under the piece's size: a body's part's parent)

Every byte of the piece is written once by a copy, a zero or an xform (whose bytes hold no pointer word, but for a
transform that keeps its words: fillkit's keeps_words, a list converted in place); a reloc rewrites a copied word (or
one such a transform kept), a put32 a copied or zeroed one. A reloc's ADD counts from the piece's own start (or the start of the piece that holds its segment): a
piece placed at an offset of its segment's file (a scene's file or a room's, after the mod's header) has a base for
its own segment, and one for each segment another piece holds, and the patcher adds each named piece's hole offset to
those relocs' sites once the piece is built and its sha1 checked (fillkit's base op; based() and unbased() here are
the readers' own, for the play test's reads of a hole in RAM). A based piece has a reloc for every pointer word into a
based segment, even one whose ADD is 0. Without bases, its relocs go into its own segment only.
"""

import hashlib
import struct
from collections import namedtuple

from .rom import fillkit  # the patcher's RANGE_MIN: the format's own

FORMAT = "mmwtf-fill 2"
File = namedtuple("File", "name game locator size sha1")    # locator: ("dma", index) | ("mio0"|"raw", start, end)
Range = namedtuple("Range", "file start length sha1")
Root = namedtuple("Root", "name offset kind size", defaults=(None,))
LOCATOR_ARGS = {"dma": 1, "mio0": 2, "raw": 2}
ROOT_KINDS = ("dl", "collision", "skeleton-lod", "skeleton-standard", "data", "number")
PUT32_MAX = 4096  # bytes, and at most 1/16 of the piece
RANGE_MIN = fillkit.RANGE_MIN  # the fewest bytes a range (or a file) holds: a few bytes' sha1 would give them away


class ProgramError(ValueError):
    pass


def sha1(data):
    return hashlib.sha1(data).hexdigest()


def _hex(n):
    return "0x%X" % n


def _int(tok, what):
    try:
        return int(tok, 0)
    except ValueError:
        raise ProgramError("%s: %r is not a number" % (what, tok)) from None


class Program:
    def __init__(self, name, size, digest, segments, files, ranges, ops, roots, holders=None):
        self.name, self.size, self.sha1 = name, size, digest
        self.segments = dict(segments)  # {segment: "own" | "draw" | "piece"}
        self.holders = dict(holders or {})  # {segment: the piece that holds it}, for each "piece" segment
        self.files = list(files)
        self.ranges = list(ranges)
        self.ops = list(ops)           # ("copy", file, from, to, len) | ("zero", to, len) | ("reloc", to, seg, add)
        self.roots = list(roots)       # | ("put32", to, (words...)) | ("base", seg, piece)
        #                                | ("xform", name, file, from, len, to, outlen, (params...))

    @property
    def own_segment(self):
        return next(s for s, k in self.segments.items() if k == "own")

    @property
    def bases(self):
        """{segment: piece name} of its base ops"""
        return {o[1]: o[2] for o in self.ops if o[0] == "base"}

    def count(self, op):
        return sum(1 for o in self.ops if o[0] == op)

    def put32_bytes(self):
        return sum(4 * len(o[2]) for o in self.ops if o[0] == "put32")

    # --- text

    def text(self, generated_by="tools/foreign.py"):
        lines = ["# Generated by %s: derived numbers only (offsets, sizes, sha1s), never a byte of its sources" %
                 generated_by, "format " + FORMAT,
                 "piece %s size %s sha1 %s" % (self.name, _hex(self.size), self.sha1)]
        for seg, kind in sorted(self.segments.items()):
            lines.append("segment %s %s" % (_hex(seg), kind) + (" " + self.holders[seg] if kind == "piece" else ""))
        for f in self.files:
            if f.locator[0] == "dma":
                loc = "dma %d" % f.locator[1]
            else:
                loc = " ".join([f.locator[0]] + [_hex(n) for n in f.locator[1:]])
            lines.append("file %s %s %s %s %s" % (f.name, f.game, loc, _hex(f.size), f.sha1))
        for r in self.ranges:
            lines.append("range %s %s %s %s" % (r.file, _hex(r.start), _hex(r.length), r.sha1))
        for o in self.ops:
            if o[0] == "copy":
                lines.append("copy %s %s %s %s" % (o[1], _hex(o[2]), _hex(o[3]), _hex(o[4])))
            elif o[0] == "zero":
                lines.append("zero %s %s" % (_hex(o[1]), _hex(o[2])))
            elif o[0] == "reloc":
                lines.append("reloc %s %s 0x%06X" % (_hex(o[1]), _hex(o[2]), o[3]))
            elif o[0] == "put32":
                lines.append("put32 %s %s" % (_hex(o[1]), " ".join("0x%08X" % w for w in o[2])))
            elif o[0] == "base":
                lines.append("base %s %s" % (_hex(o[1]), o[2]))
            elif o[0] == "xform":
                lines.append("xform %s %s %s" % (o[1], o[2], " ".join(_hex(n) for n in o[3:7] + tuple(o[7]))))
            else:
                raise ProgramError("an op the program can't write: %r" % (o[0],))
        for r in self.roots:
            lines.append("root %s %s %s" % (r.name, _hex(r.offset), r.kind) +
                         (" " + _hex(r.size) if r.size is not None else ""))
        return "\n".join(lines) + "\n"

    @classmethod
    def parse(cls, text):
        name = size = digest = None
        segments, files, ranges, ops, roots, holders = {}, [], [], [], [], {}
        seen_format = False
        for n, line in enumerate(text.splitlines(), 1):
            t = line.split()
            if not t or t[0].startswith("#"):
                continue
            where = "line %d (%s)" % (n, t[0])
            k = t[0]
            if k == "format":
                if " ".join(t[1:]) != FORMAT:
                    raise ProgramError("%s: format %r, not %r" % (where, " ".join(t[1:]), FORMAT))
                seen_format = True
            elif k == "piece" and len(t) == 6 and t[2] == "size" and t[4] == "sha1":
                name, size, digest = t[1], _int(t[3], where), t[5]
            elif k == "segment" and len(t) == 3 and t[2] in ("own", "draw"):
                segments[_int(t[1], where)] = t[2]
            elif k == "segment" and len(t) == 4 and t[2] == "piece":
                segments[_int(t[1], where)] = "piece"
                holders[_int(t[1], where)] = t[3]
            elif k == "base" and len(t) == 3:
                ops.append(("base", _int(t[1], where), t[2]))
            elif k == "file" and len(t) >= 6 and t[3] in LOCATOR_ARGS and len(t) == 6 + LOCATOR_ARGS[t[3]]:
                loc = (t[3],) + tuple(_int(x, where) for x in t[4:4 + LOCATOR_ARGS[t[3]]])
                files.append(File(t[1], t[2], loc, _int(t[-2], where), t[-1]))
            elif k == "range" and len(t) == 5:
                ranges.append(Range(t[1], _int(t[2], where), _int(t[3], where), t[4]))
            elif k == "copy" and len(t) == 5:
                ops.append(("copy", t[1]) + tuple(_int(x, where) for x in t[2:]))
            elif k == "zero" and len(t) == 3:
                ops.append(("zero", _int(t[1], where), _int(t[2], where)))
            elif k == "reloc" and len(t) == 4:
                ops.append(("reloc",) + tuple(_int(x, where) for x in t[1:]))
            elif k == "xform" and len(t) >= 7:
                nums = tuple(_int(x, where) for x in t[3:])
                ops.append(("xform", t[1], t[2]) + nums[:4] + (nums[4:],))
            elif k == "put32" and len(t) >= 3:
                ops.append(("put32", _int(t[1], where), tuple(_int(x, where) for x in t[2:])))
            elif k == "root" and len(t) in (4, 5):
                roots.append(Root(t[1], _int(t[2], where), t[3], *(_int(x, where) for x in t[4:])))
            else:
                raise ProgramError("%s: a line the program doesn't know: %r" % (where, line.strip()))
        if not seen_format or name is None:
            raise ProgramError("no format or piece line")
        return cls(name, size, digest, segments, files, ranges, ops, roots, holders)

    # --- checks (no source needed)

    def check(self):
        """Every op inside the piece and its sources, every byte written once, relocs on copied words, the put32
        budget, roots inside: a list of what's wrong (empty when it's sound)"""
        bad = []
        if self.size <= 0 or self.size % 16:
            bad.append("its size 0x%X isn't a positive multiple of 16" % self.size)
        if list(self.segments.values()).count("own") != 1:
            bad.append("it has %d own segments, not one" % list(self.segments.values()).count("own"))
        files = {f.name: f for f in self.files}
        if len(files) != len(self.files):
            bad.append("a file is named twice")
        written = bytearray(self.size)   # 0 unwritten, 1 copied, 2 zeroed, 3 transformed, 4 kept by its transform
        for f in self.files:
            if f.size < RANGE_MIN:
                bad.append("file %s is 0x%X bytes, under %d: its sha1 would give it away" % (f.name, f.size, RANGE_MIN))
        for r in self.ranges:
            f = files.get(r.file)
            if f is None or r.length <= 0 or r.start + r.length > f.size:
                bad.append("range %s 0x%X+0x%X: outside its file" % (r.file, r.start, r.length))
            elif r.length < RANGE_MIN:
                bad.append("range %s 0x%X+0x%X: under %d bytes, its sha1 would give them away" % (
                    r.file, r.start, r.length, RANGE_MIN))
        for o in self.ops:
            if o[0] == "xform":
                _k, tname, fname, frm, n, to, outlen, params = o
                if tname not in fillkit.TRANSFORMS:
                    bad.append("xform %s: no such transform in fillkit" % tname)
                elif fillkit.TRANSFORMS[tname][1] not in (None, len(params)):
                    bad.append("xform %s: %d params, not %d" % (tname, len(params), fillkit.TRANSFORMS[tname][1]))
                f = files.get(fname)
                if f is None or n <= 0 or frm + n > f.size:
                    bad.append("xform from %s 0x%X+0x%X: outside its file" % (fname, frm, n))
                elif not any(r.file == fname and r.start <= frm and frm + n <= r.start + r.length
                             for r in self.ranges):
                    bad.append("xform from %s 0x%X+0x%X: no range line hashes it" % (fname, frm, n))
                if outlen <= 0 or to < 0 or to + outlen > self.size:
                    bad.append("xform to 0x%X+0x%X: outside the piece" % (to, outlen))
                elif any(written[to:to + outlen]):
                    bad.append("xform to 0x%X+0x%X: writes a byte written before" % (to, outlen))
                else:
                    keeps = fillkit.keeps_words(tname) and outlen == n
                    written[to:to + outlen] = (b"\4" if keeps else b"\3") * outlen
            elif o[0] in ("copy", "zero"):
                to, n = (o[3], o[4]) if o[0] == "copy" else (o[1], o[2])
                if n <= 0 or to < 0 or to + n > self.size:
                    bad.append("%s to 0x%X+0x%X: outside the piece" % (o[0], to, n))
                    continue
                if any(written[to:to + n]):
                    bad.append("%s to 0x%X+0x%X: writes a byte written before" % (o[0], to, n))
                written[to:to + n] = (b"\1" if o[0] == "copy" else b"\2") * n
                if o[0] == "copy":
                    f = files.get(o[1])
                    if f is None or o[2] + n > f.size:
                        bad.append("copy from %s 0x%X+0x%X: outside its file" % (o[1], o[2], n))
                    if not any(r.file == o[1] and r.start <= o[2] and o[2] + n <= r.start + r.length
                               for r in self.ranges):
                        bad.append("copy from %s 0x%X+0x%X: no range line hashes it" % (o[1], o[2], n))
            elif o[0] == "reloc":
                to, seg, add = o[1:]
                if to % 4 or to < 0 or to + 4 > self.size or written[to:to + 4] not in (b"\1\1\1\1", b"\4\4\4\4"):
                    bad.append("reloc at 0x%X: not an aligned word copied (or kept by its transform) before it" % to)
                if not 0 <= seg <= 0xF or not 0 <= add <= 0xFFFFFF:
                    bad.append("reloc at 0x%X: segment 0x%X or add 0x%X out of range" % (to, seg, add))
            elif o[0] == "put32":
                to, words = o[1], o[2]
                if to % 4 or to < 0 or to + 4 * len(words) > self.size or 0 in written[to:to + 4 * len(words)]:
                    bad.append("put32 at 0x%X: not aligned words written before it" % to)
            elif o[0] == "base":
                pass
            else:
                bad.append("an op the program doesn't know: %r" % (o[0],))
        if 0 in written:
            bad.append("0x%X bytes of the piece no copy or zero writes (from 0x%X)" %
                       (written.count(0), written.index(0)))
        budget = min(PUT32_MAX, self.size // 16)
        if self.put32_bytes() > budget:
            bad.append("put32 writes %d bytes, over its budget of %d" % (self.put32_bytes(), budget))
        for r in self.roots:
            # (A number root is a number the code names, not a place: a voice's BYTES may be the piece's whole size)
            inside = 0 <= r.offset <= 0xFFFFFFFF if r.kind == "number" else 0 <= r.offset < self.size
            if not inside or r.kind not in ROOT_KINDS:
                bad.append("root %s at 0x%X (%s): outside the piece or of no known kind" % (r.name, r.offset, r.kind))
            elif r.size is not None and (r.kind != "data" or r.size <= 0 or r.offset + r.size > self.size):
                bad.append("root %s at 0x%X: a size only a data root has, inside the piece" % (r.name, r.offset))
        bad += self._base_problems()
        return bad

    def _base_problems(self):
        """The base rule (fillkit's): every segment another piece holds named by its holder; with bases, every reloc
        into a based segment and its own based on itself; without, every reloc into its own segment"""
        bad, bases = [], {}
        for o in self.ops:
            if o[0] == "base":
                if o[1] in bases or o[1] not in self.segments or self.segments[o[1]] == "draw":
                    bad.append("base 0x%X: twice, or not its own segment nor one another piece holds" % o[1])
                bases[o[1]] = o[2]
        for seg, kind in self.segments.items():
            if kind == "piece" and (seg not in self.holders or bases.get(seg) != self.holders[seg]):
                bad.append("segment 0x%X is %s's: a base naming it is needed" % (seg, self.holders.get(seg, "?")))
        relocs = {o[2] for o in self.ops if o[0] == "reloc"}
        own = [s for s, k in self.segments.items() if k == "own"]
        if bases:
            if own and bases.get(own[0]) != self.name:
                bad.append("it has bases, but none for its own segment naming itself")
            bad += ["a reloc into segment 0x%X, which no base names" % s for s in sorted(relocs - set(bases))]
        else:
            bad += ["a reloc into segment 0x%X, not its own (one into another piece's needs a base)" % s
                    for s in sorted(relocs - set(own))]
        return bad

    def defines(self, prefix):
        """The piece's header's #defines: its size, each root's offset and each data root's size (integers inside the
        piece only)"""
        out = [("%s_SIZE" % prefix, self.size)]
        for r in self.roots:
            out.append(("%s_%s" % (prefix, r.name), r.offset))
            if r.size is not None:
                out.append(("%s_%s_SIZE" % (prefix, r.name), r.size))
        return out


def _moved(program, data, offsets, sign):
    bases = program.bases
    out = bytearray(data)
    for o in program.ops:
        if o[0] != "reloc" or o[2] not in bases:
            continue
        to, seg = o[1], o[2]
        if bases[seg] not in offsets:
            raise ProgramError("%s: no hole offset for %s, which its base for segment 0x%X names" % (
                program.name, bases[seg], seg))
        w = struct.unpack_from(">I", out, to)[0]
        off = (w & 0xFFFFFF) + sign * offsets[bases[seg]]
        if w >> 24 != seg or not 0 <= off <= 0xFFFFFF:
            raise ProgramError("%s: the word at 0x%X isn't a pointer into segment 0x%X that its base moves" % (
                program.name, to, seg))
        struct.pack_into(">I", out, to, seg << 24 | off)
    return bytes(out)


def based(program, data, offsets):
    """A piece's bytes as the patcher writes them into its hole: each reloc site into a based segment plus the hole
    offset of the piece its base names (offsets: {piece name: its hole's offset in its file})"""
    return _moved(program, data, offsets, 1)


def unbased(program, data, offsets):
    """A hole's bytes as its piece was built (what its sha1 is of): based()'s inverse, for a hole read in RAM"""
    return _moved(program, data, offsets, -1)


def apply(program, sources):
    """The piece, rebuilt from its sources ({file name: decompressed bytes}) as the patcher would: each source's size
    and sha1 (or, where the whole file differs, each range's) checked, the ops run in order, the result's sha1
    checked"""
    bad = program.check()
    if bad:
        raise ProgramError("%s: %s" % (program.name, "; ".join(bad)))
    for f in program.files:
        data = sources.get(f.name)
        if data is None:
            raise ProgramError("%s: no source %s" % (program.name, f.name))
        if len(data) != f.size or sha1(data) != f.sha1:
            for r in program.ranges:
                if r.file == f.name and (r.start + r.length > len(data) or
                                         sha1(data[r.start:r.start + r.length]) != r.sha1):
                    raise ProgramError("%s: %s differs at 0x%X+0x%X from the one the program was made from" %
                                       (program.name, f.name, r.start, r.length))
    buf = bytearray(program.size)
    for o in program.ops:
        if o[0] == "copy":
            _, name, frm, to, n = o
            buf[to:to + n] = sources[name][frm:frm + n]
        elif o[0] == "zero":
            buf[o[1]:o[1] + o[2]] = bytes(o[2])
        elif o[0] == "xform":
            _, tname, fname, frm, n, to, outlen, params = o
            out = fillkit.TRANSFORMS[tname][0](bytes(sources[fname][frm:frm + n]), tuple(params))
            if len(out) != outlen:
                raise ProgramError("%s: the transform %s didn't give 0x%X bytes" % (program.name, tname, outlen))
            buf[to:to + outlen] = out
        elif o[0] == "reloc":
            _, to, seg, add = o
            w = struct.unpack_from(">I", buf, to)[0]
            struct.pack_into(">I", buf, to, (((w & 0xFFFFFF) + add) & 0xFFFFFF) | (seg << 24))
        elif o[0] == "put32":
            for i, w in enumerate(o[2]):
                struct.pack_into(">I", buf, o[1] + 4 * i, w)
    out = bytes(buf)
    if sha1(out) != program.sha1:
        raise ProgramError("%s: the piece rebuilt doesn't match its sha1" % program.name)
    return out
