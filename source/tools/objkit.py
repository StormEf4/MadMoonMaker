#!/usr/bin/env python3
"""
The game's objects, read: what tools/kit.py object prints and tools/check_game_objects.py checks.

A shared reader, as tools/scenekit.py is for scenes (no generator imports another): the decomp's asset XMLs
(assets/xml/objects/*.xml, in the decomp without a ROM) name every skeleton, limb, animation and display list of an
object with its offset; the user's extracted ROM (scenekit.baserom: extracted/n64-us/baserom/<file>, the decompressed
files) has their bytes. Numbers only: nothing of the ROM is ever written into the repo but as a line's fields.

- xml_files(decomp): {file name: File} of every object's XML (its segment and elements, in their order);
- data(decomp, name): an object file's bytes, or None without the ROM;
- skeletons(file, data): each skeleton (kind, limb type, its LimbMax name; with data its limbs and display lists);
- animations(file, data): each animation (and gameplay_keep's PlayerAnimations) and, with data, its frames;
- dlist_points(data, off, seg): the vertices a display list loads (following its calls within the segment), the matrix
  each is loaded under (None: the limb's own; n: segment 0x0D's nth, a flex skeleton's nth limb with a display list),
  the other segments it reads, and whether it ended; bounds(points);
- pose(data, seg, skel_off, anim_off, frame): a Standard or LOD skeleton posed in an animation's frame (the bind pose
  with no animation), each limb's display list's vertices placed by the limbs' matrices: its bounds in model units;
- skeleton_segments(data, seg, skel_off): which other segments its limbs' display lists need (the vanilla actor sets
  them: textures at 8 or 9, display lists at 0xC...).
"""

import math
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

import scenekit

XML_DIR = "assets/xml/objects"
MTX_SEGMENT = 0x0D  # A flex skeleton's limb matrices (SkelAnime_DrawFlex: gSPSegment(0x0D, mtx))
MTX_SIZE = 0x40
G_VTX, G_DL, G_ENDDL, G_MTX, G_SETTIMG = 0x01, 0xDE, 0xDF, 0xDA, 0xFD
DL_MAX = 4096  # Commands a display list is read for at most (one that runs on is reported as not ended)
# A limb's size by its type (StandardLimb: Vec3s jointPos, u8 child, u8 sibling, Gfx* dList; LodLimb: two lists)
LIMB_SIZES = {"Standard": 12, "LOD": 16}
LIMB_NONE = 0xFF


class File:
    """An object's File element of its XML: its name, segment and elements ([(tag, attributes)], in order)"""

    def __init__(self, name, segment, elements, xml):
        self.name, self.segment, self.elements, self.xml = name, segment, elements, xml

    def named(self, name):
        """The element named `name` as (tag, attributes), or None"""
        return next(((t, a) for t, a in self.elements if a.get("Name") == name), None)

    def of(self, tag):
        return [a for t, a in self.elements if t == tag]


_XML = {}


def xml_files(decomp):
    """{file name: File} of every <File> of the decomp's object XMLs"""
    key = str(Path(decomp).resolve())
    if key not in _XML:
        out = {}
        for path in sorted((Path(decomp) / XML_DIR).glob("*.xml")):
            root = ET.fromstring(path.read_text(encoding="utf-8-sig"))
            for f in root.iter("File"):
                elements = [(e.tag, dict(e.attrib)) for e in f]
                out[f.get("Name")] = File(f.get("Name"), int(f.get("Segment", "6"), 0), elements, path.name)
        _XML[key] = out
    return _XML[key]


def symbols(decomp):
    """{symbol: (file name, tag)} of every element the object XMLs name"""
    return {a["Name"]: (f.name, t) for f in xml_files(decomp).values() for t, a in f.elements if "Name" in a}


def data(decomp, name):
    """An object file's bytes from the user's extracted ROM, or None (no ROM, or no such file)"""
    base = scenekit.baserom(decomp)
    path = base / name if base is not None else None
    return path.read_bytes() if path is not None and path.exists() else None


def u8(d, o):
    return d[o]


def u16(d, o):
    return struct.unpack_from(">H", d, o)[0]


def s16(d, o):
    return struct.unpack_from(">h", d, o)[0]


def u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


def offset(attrs):
    return int(attrs["Offset"], 0)


def skeletons(file, d=None):
    """Each skeleton of an object: {name, type (Flex, Normal, Curve, Skin...), limb_type, limb_max (its enum's MAX
    name), offset}; with its bytes, its limbs (limbCount) and, a flex one's, its display lists (dListCount)"""
    out = []
    for a in file.of("Skeleton"):
        s = {"name": a["Name"], "type": a.get("Type"), "limb_type": a.get("LimbType"), "limb_max": a.get("LimbMax"),
             "offset": offset(a), "limbs": None, "dlists": None}
        if d is not None and offset(a) + 9 <= len(d):
            s["limbs"] = u8(d, offset(a) + 4)
            if s["type"] == "Flex":
                s["dlists"] = u8(d, offset(a) + 8)
        out.append(s)
    return out


def animations(file, d=None):
    """Each animation of an object (Animation, and gameplay_keep's PlayerAnimation): {name, tag, offset, frames}"""
    out = []
    for tag, a in file.elements:
        if tag in ("Animation", "PlayerAnimation"):
            frames = s16(d, offset(a)) if d is not None and offset(a) + 2 <= len(d) else None
            out.append({"name": a["Name"], "tag": tag, "offset": offset(a), "frames": frames})
    return out


def dlist_points(d, off, seg, _seen=None):
    """The vertices a display list at `off` (in segment `seg`) loads: ([((x, y, z), matrix)], other segments read,
    whether it ended). A G_DL call into the same segment is followed (a branch ends it), G_MTX at segment 0x0D picks the
    nth limb matrix (None before any: the limb's own)"""
    seen = set() if _seen is None else _seen
    points, foreign, mtx = [], set(), None
    pc, n = off, 0
    while pc + 8 <= len(d) and n < DL_MAX:
        w0, w1 = u32(d, pc), u32(d, pc + 4)
        op, aseg, aoff = w0 >> 24, w1 >> 24, w1 & 0xFFFFFF
        n += 1
        pc += 8
        if op == G_ENDDL:
            return points, foreign, True
        if op == G_VTX:
            count = (w0 >> 12) & 0xFF
            if aseg == seg:
                for i in range(count):
                    v = aoff + 16 * i
                    if v + 6 <= len(d):
                        points.append(((s16(d, v), s16(d, v + 2), s16(d, v + 4)), mtx))
            else:
                foreign.add(aseg)
        elif op == G_MTX:
            if aseg == MTX_SEGMENT:
                mtx = aoff // MTX_SIZE
            else:
                foreign.add(aseg)
        elif op == G_SETTIMG:
            if aseg != seg:
                foreign.add(aseg)
        elif op == G_DL:
            branch = (w0 >> 16) & 0xFF
            if aseg != seg:
                foreign.add(aseg)
            elif aoff not in seen:
                seen.add(aoff)
                more, other, ended = dlist_points(d, aoff, seg, seen)
                points += [(p, mtx if m is None else m) for p, m in more]
                foreign |= other
                if branch or not ended:
                    return points, foreign, ended
            if branch:
                return points, foreign, True
    return points, foreign, False


def bounds(points):
    """((min x, y, z), (max x, y, z)) of points ((x, y, z), ...), or None"""
    if not points:
        return None
    return tuple(tuple(f(p[i] for p in points) for i in range(3)) for f in (min, max))


def _limbs(d, seg, skel_off, limb_type):
    """[(jointPos, child, sibling, dList offset or None)] of a skeleton's limbs"""
    table, count = u32(d, skel_off), u8(d, skel_off + 4)
    if table >> 24 != seg:
        raise ValueError(f"its limb table is in segment {table >> 24}, not its own ({seg})")
    out = []
    for i in range(count):
        limb = u32(d, (table & 0xFFFFFF) + 4 * i)
        if limb >> 24 != seg:
            raise ValueError(f"limb {i} is in segment {limb >> 24}, not its own ({seg})")
        lo = limb & 0xFFFFFF
        dl = u32(d, lo + 8)
        out.append(((s16(d, lo), s16(d, lo + 2), s16(d, lo + 4)), u8(d, lo + 6), u8(d, lo + 7),
                    (dl & 0xFFFFFF) if dl and dl >> 24 == seg else None))
    return out


def _joints(d, anim_off, count, frame):
    """The joint table an animation gives in a frame: [(x, y, z)] for the root's place and each limb's rotation
    (SkelAnime_GetFrameData: an index at or past staticIndexMax reads the frame's value, the others a constant)"""
    frames = s16(d, anim_off)
    frame = max(0, min(frame, frames - 1))
    data, indices, static_max = u32(d, anim_off + 4) & 0xFFFFFF, u32(d, anim_off + 8) & 0xFFFFFF, u16(d, anim_off + 12)

    def value(j):
        return s16(d, data + 2 * (j + frame if j >= static_max else j))

    return [tuple(value(u16(d, indices + 6 * i + 2 * k)) for k in range(3)) for i in range(count + 1)]


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _trs(pos, rot):
    """T(pos) * Rz * Ry * Rx (Matrix_TranslateRotateZYX), binary angles"""
    rx, ry, rz = (r * math.pi / 0x8000 for r in rot)
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    mz = [[cz, -sz, 0, 0], [sz, cz, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    my = [[cy, 0, sy, 0], [0, 1, 0, 0], [-sy, 0, cy, 0], [0, 0, 0, 1]]
    mx = [[1, 0, 0, 0], [0, cx, -sx, 0], [0, sx, cx, 0], [0, 0, 0, 1]]
    t = [[1, 0, 0, pos[0]], [0, 1, 0, pos[1]], [0, 0, 1, pos[2]], [0, 0, 0, 1]]
    return _mul(_mul(_mul(t, mz), my), mx)


def _apply(m, p):
    return tuple(m[i][0] * p[0] + m[i][1] * p[1] + m[i][2] * p[2] + m[i][3] for i in range(3))


def pose(d, seg, skel_off, anim_off=None, frame=0, limb_type="Standard"):
    """A skeleton posed in an animation's frame (or its bind pose: no animation, no rotation): each vertex of each
    limb's display list placed by its limb's matrix (or the nth limb with a display list's, segment 0x0D's). (Its
    bounds, the display lists that didn't end, the limbs)"""
    if limb_type not in LIMB_SIZES:
        raise ValueError(f"a {limb_type} skeleton isn't posed (only Standard and LOD limbs)")
    limbs = _limbs(d, seg, skel_off, limb_type)
    joints = _joints(d, anim_off, len(limbs), frame) if anim_off is not None else [(0, 0, 0)] * (len(limbs) + 1)
    mats = [None] * len(limbs)
    ident = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]

    def walk(i, parent):
        while i != LIMB_NONE and i < len(limbs):
            pos, child, sibling, _ = limbs[i]
            mats[i] = _mul(parent, _trs(joints[0] if i == 0 else pos, joints[i + 1]))
            walk(child, mats[i])
            i = sibling

    walk(0, ident)
    with_dl = [i for i, limb in enumerate(limbs) if limb[3] is not None]
    points, unended = [], []
    for i in with_dl:
        got, _, ended = dlist_points(d, limbs[i][3], seg)
        if not ended:
            unended.append(i)
        for p, m in got:
            owner = with_dl[m] if m is not None and m < len(with_dl) else i
            points.append(_apply(mats[owner] or ident, p))
    return bounds(points), unended, len(limbs)


def skeleton_segments(d, seg, skel_off, limb_type="Standard"):
    """The other segments a skeleton's limbs' display lists read (vertices, textures, display lists, matrices but its
    own 0x0D): what its vanilla actor sets up before drawing it"""
    out = set()
    for _, _, _, dl in _limbs(d, seg, skel_off, limb_type):
        if dl is not None:
            out |= dlist_points(d, dl, seg)[1]
    return out - {0}


def limb_enum_max(header_text, max_name):
    """A limb enum's MAX value, read from a header's typedef enum (its members counted, NONE first), or None"""
    for body in re.findall(r"typedef\s+enum\s+\w*\s*\{(.*?)\}", header_text, re.S):
        members = [m.strip().split("=")[0].strip() for m in re.sub(r"/\*.*?\*/|//[^\n]*", "", body).split(",")]
        members = [m for m in members if m]
        if max_name in members:
            return members.index(max_name)
    return None
