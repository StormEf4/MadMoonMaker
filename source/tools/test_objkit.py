#!/usr/bin/env python3
"""
tools/objkit.py's own tests, with no ROM (scripts/check.sh runs them): an object made here, never anything of the ROM's.

The object: segment 6, three vertices, a flex skeleton of two limbs (the root and its child, each with a display list:
the root's loads a vertex under its own matrix, then one under segment 0x0D's second, the child's, and reads a texture
of segment 8), an animation of three frames with a static channel (the child's turn about x) and a moving one (the
root's about z), a display list that calls another, one that never ends and its XML. Read back by every reader:
xml_files, symbols, data, skeletons, animations, dlist_points, bounds, pose (bind pose, frame 0, frame 2),
skeleton_segments, limb_enum_max; and what they do with a skeleton of a kind that isn't posed, a file too short for its
header and limbs, a limb table in another segment and a vertex load from another segment.

Usage: tools/test_objkit.py
"""

import struct
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import objkit  # noqa: E402

FAILS = []

SEG = 6
VTX, DL_ROOT, DL_CHILD, DL_CALL, LIMBS, TABLE, SKEL, ANIM, FRAMES, JOINTS, DL_FOREIGN, DL_RUNS = (
    0x00, 0x40, 0x80, 0x90, 0xA0, 0xB8, 0xC0, 0xD0, 0xE0, 0xF0, 0x110, 0x120)
XML = f"""﻿<Root>
    <File Name="object_t" Segment="{SEG}">
        <DList Name="gTRootDL" Offset="0x{DL_ROOT:X}"/>
        <DList Name="gTChildDL" Offset="0x{DL_CHILD:X}"/>
        <DList Name="gTCallDL" Offset="0x{DL_CALL:X}"/>
        <Limb Name="gTRootLimb" Type="Standard" EnumName="T_LIMB_ROOT" Offset="0x{LIMBS:X}"/>
        <Limb Name="gTChildLimb" Type="Standard" EnumName="T_LIMB_CHILD" Offset="0x{LIMBS + 12:X}"/>
        <Skeleton Name="gTSkel" Type="Flex" LimbType="Standard" EnumName="TLimb" LimbNone="T_LIMB_NONE"
                  LimbMax="T_LIMB_MAX" Offset="0x{SKEL:X}"/>
        <Animation Name="gTTurnAnim" Offset="0x{ANIM:X}"/>
        <DList Name="gTForeignDL" Offset="0x{DL_FOREIGN:X}"/>
    </File>
</Root>
"""


def check(cond, what):
    if not cond:
        FAILS.append(what)
        print(f"FAIL: {what}", file=sys.stderr)


def raises(fn, what):
    try:
        fn()
    except (ValueError, IndexError, struct.error):
        return
    check(False, what)


def addr(off, seg=SEG):
    return (seg << 24) | off


def cmd(op, w0_low, w1):
    return struct.pack(">II", (op << 24) | w0_low, w1)


def vtx_cmd(count, off, seg=SEG):
    return cmd(objkit.G_VTX, count << 12, addr(off, seg))


END = cmd(objkit.G_ENDDL, 0, 0)


def build():
    d = bytearray(0x140)
    for i, p in enumerate([(10, 0, 0), (0, 0, 0), (0, 5, 0)]):
        struct.pack_into(">hhh", d, VTX + 16 * i, *p)
    # The root's list: (10, 0, 0) under its own matrix; (0, 0, 0) under 0x0D's second (the child's); a texture of 8
    d[DL_ROOT:DL_ROOT + 40] = (vtx_cmd(1, VTX) + cmd(objkit.G_MTX, 0, addr(objkit.MTX_SIZE, objkit.MTX_SEGMENT))
                               + vtx_cmd(1, VTX + 16) + cmd(objkit.G_SETTIMG, 0, addr(0, 8)) + END)
    d[DL_CHILD:DL_CHILD + 16] = vtx_cmd(1, VTX + 32) + END
    d[DL_CALL:DL_CALL + 16] = cmd(objkit.G_DL, 0, addr(DL_CHILD)) + END
    # Limbs: the root (child 1), the child 100 up
    struct.pack_into(">hhhBBI", d, LIMBS, 0, 0, 0, 1, 0xFF, addr(DL_ROOT))
    struct.pack_into(">hhhBBI", d, LIMBS + 12, 0, 100, 0, 0xFF, 0xFF, addr(DL_CHILD))
    struct.pack_into(">II", d, TABLE, addr(LIMBS), addr(LIMBS + 12))
    struct.pack_into(">IBxxxB", d, SKEL, addr(TABLE), 2, 2)
    # Three frames; staticIndexMax 2: values 0 and 0x4000 static, then the moving channel 0, 0x2000, 0x4000
    struct.pack_into(">hxxIIH", d, ANIM, 3, addr(FRAMES), addr(JOINTS), 2)
    struct.pack_into(">5h", d, FRAMES, 0, 0x4000, 0, 0x2000, 0x4000)
    struct.pack_into(">9H", d, JOINTS, 0, 0, 0, 0, 0, 2, 1, 0, 0)  # root place, root's turn (z moves), child's (x)
    d[DL_FOREIGN:DL_FOREIGN + 16] = vtx_cmd(4, 0, 9) + END
    d[DL_RUNS:DL_RUNS + 8] = vtx_cmd(1, VTX)  # and nothing after it: it never ends
    return bytes(d)


def close(box, want):
    return box is not None and all(abs(a - b) < 1e-6 for lo, hi in zip(box, want) for a, b in zip(lo, hi))


def main():
    d = build()
    with tempfile.TemporaryDirectory() as tmp:
        decomp = Path(tmp)
        (decomp / objkit.XML_DIR).mkdir(parents=True)
        (decomp / objkit.XML_DIR / "object_t.xml").write_text(XML, encoding="utf-8")
        check(objkit.data(decomp, "object_t") is None, "data() gives None without an extracted ROM")
        base = decomp / "extracted/n64-us/baserom"
        base.mkdir(parents=True)
        (base / "object_t").write_bytes(d)
        files = objkit.xml_files(decomp)
        check(set(files) == {"object_t"} and files["object_t"].segment == SEG, f"xml_files: {sorted(files)}")
        f = files["object_t"]
        check(objkit.data(decomp, "object_t") == d, "data() reads the object's file from the extracted ROM")
        check(objkit.symbols(decomp).get("gTSkel") == ("object_t", "Skeleton"), "symbols() names the skeleton")
        check(f.named("gTTurnAnim")[0] == "Animation" and f.named("gTNone") is None, "File.named")

        skels = objkit.skeletons(f)
        check(len(skels) == 1 and skels[0]["limbs"] is None and skels[0]["type"] == "Flex"
              and skels[0]["limb_max"] == "T_LIMB_MAX", f"skeletons() without the bytes: {skels}")
        s = objkit.skeletons(f, d)[0]
        check((s["limbs"], s["dlists"]) == (2, 2), f"skeletons() reads limbCount and dListCount: {s}")
        check(objkit.skeletons(f, d[:SKEL + 6])[0]["limbs"] is None, "a file too short for the header: no limbs read")
        anims = objkit.animations(f, d)
        check([(a["name"], a["frames"]) for a in anims] == [("gTTurnAnim", 3)], f"animations(): {anims}")

        pts, foreign, ended = objkit.dlist_points(d, DL_ROOT, SEG)
        check(pts == [((10, 0, 0), None), ((0, 0, 0), 1)] and foreign == {8} and ended,
              f"dlist_points of the root's list: {pts}, {foreign}, {ended}")
        pts, foreign, ended = objkit.dlist_points(d, DL_CALL, SEG)
        check(pts == [((0, 5, 0), None)] and ended, f"a G_DL call is followed: {pts}, {ended}")
        pts, foreign, ended = objkit.dlist_points(d, DL_FOREIGN, SEG)
        check(pts == [] and foreign == {9} and ended, f"a vertex load from segment 9 is named, not read: {pts}")
        check(not objkit.dlist_points(d, DL_RUNS, SEG)[2], "a list that runs off the file hasn't ended")
        check(objkit.bounds([(1, 2, 3), (-1, 5, 0)]) == ((-1, 2, 0), (1, 5, 3)) and objkit.bounds([]) is None,
              "bounds")
        check(objkit.skeleton_segments(d, SEG, SKEL) == {8}, "skeleton_segments names the texture's segment 8")

        # The bind pose: the child 100 up, unturned
        box, unended, n = objkit.pose(d, SEG, SKEL)
        check(n == 2 and not unended and close(box, ((0, 0, 0), (10, 105, 0))), f"the bind pose: {box}")
        # Frame 0: the child turned 90 degrees about x (static), so its (0, 5, 0) is (0, 100, 5)
        box, _, _ = objkit.pose(d, SEG, SKEL, ANIM, 0)
        check(close(box, ((0, 0, 0), (10, 100, 5))), f"frame 0: {box}")
        # Frame 2: the root turned 90 degrees about z too (the moving channel's third value): x goes to y
        box, _, _ = objkit.pose(d, SEG, SKEL, ANIM, 2)
        check(close(box, ((-100, 0, 0), (0, 10, 5))), f"frame 2: {box}")
        # A frame past the end is the last
        check(close(objkit.pose(d, SEG, SKEL, ANIM, 9)[0], box), "a frame past the animation's end is its last")

        raises(lambda: objkit.pose(d, SEG, SKEL, limb_type="Curve"), "a Curve skeleton isn't posed")
        raises(lambda: objkit.pose(d[:LIMBS + 6], SEG, SKEL), "a file too short for its limbs raises")
        raises(lambda: objkit.pose(d, 4, SKEL), "a limb table in another segment raises")

        header = ("typedef enum TLimb {\n    T_LIMB_NONE,\n    T_LIMB_ROOT, /* 1 */\n    T_LIMB_CHILD,\n"
                  "    T_LIMB_MAX\n} TLimb;")
        check(objkit.limb_enum_max(header, "T_LIMB_MAX") == 3 and objkit.limb_enum_max(header, "X_LIMB_MAX") is None,
              "limb_enum_max")
    if FAILS:
        print(f"{len(FAILS)} of objkit's own tests failed")
        sys.exit(1)
    print("== objkit's own tests passed (the XML and file readers, display lists, a skeleton posed, the refusals)")


if __name__ == "__main__":
    main()
