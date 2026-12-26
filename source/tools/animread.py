#!/usr/bin/env python3
"""
A skeleton's C read back as the game reads it (tools/animkit.py writes it): its vertices, display lists, limbs, limb
table, skeleton header and animations parsed from the text (parse_c), and an animation's joint table at a frame as
SkelAnime_GetFrameData fills it (get_frame_data: each channel below staticIndexMax a constant, else at its index plus
the frame). Shared by the skeleton kit's tests (tools/test_anim.py) and the play test (tools/playtest/mm.py's
skeleton_frames, which compares the game's joint tables with these), so both read the generated C one way. Nothing of
the ROM's.
"""

import re


def parse_c(text):
    """What the game reads of a skeleton's C: vertices, display lists (as commands), limbs, the limb table, the
    skeleton header and the animations"""
    out = {"vtx": {}, "gfx": {}, "limbs": {}, "tables": {}, "skel": {}, "s16": {}, "joints": {}, "anims": {}}
    for m in re.finditer(r"Vtx (\w+)\[\] = \{(.*?)\n\};", text, re.S):
        out["vtx"][m.group(1)] = [tuple(int(v) for v in row.split(","))
                                  for row in re.findall(r"VTX\(([^)]*)\)", m.group(2))]
    for m in re.finditer(r"Gfx (\w+)\[\] = \{(.*?)\n\};", text, re.S):
        cmds = []
        for line in m.group(2).splitlines():
            line = line.strip().rstrip(",")
            c = re.match(r"(gs\w+)\((.*)\)$", line)
            if c:
                cmds.append((c.group(1), [a.strip() for a in c.group(2).split(",")] if c.group(2) else []))
        out["gfx"][m.group(1)] = cmds
    for m in re.finditer(r"StandardLimb (\w+) = \{ \{ (-?\d+), (-?\d+), (-?\d+) \}, (\w+), (\w+), (\w+) \};", text):
        def link(v):
            return 0xFF if v == "LIMB_DONE" else int(v)
        out["limbs"][m.group(1)] = ((int(m.group(2)), int(m.group(3)), int(m.group(4))), link(m.group(5)),
                                    link(m.group(6)), None if m.group(7) == "NULL" else m.group(7))
    for m in re.finditer(r"void\* (\w+)\[\] = \{(.*?)\n\};", text, re.S):
        out["tables"][m.group(1)] = re.findall(r"&(\w+)", m.group(2))
    for m in re.finditer(r"FlexSkeletonHeader (\w+) = \{ \{ (\w+), (\d+) \}, (\d+) \};", text):
        out["skel"][m.group(1)] = (m.group(2), int(m.group(3)), int(m.group(4)))
    for m in re.finditer(r"s16 (\w+)\[\] = \{(.*?)\n\};", text, re.S):
        out["s16"][m.group(1)] = [int(v) for v in re.findall(r"-?\d+", m.group(2))]
    for m in re.finditer(r"JointIndex (\w+)\[\] = \{(.*?)\n\};", text, re.S):
        out["joints"][m.group(1)] = [tuple(int(v) for v in t) for t in re.findall(r"\{ (\d+), (\d+), (\d+) \}",
                                                                                   m.group(2))]
    for m in re.finditer(r"AnimationHeader (\w+) = \{ \{ (\d+) \}, (\w+), (\w+), (\d+) \};", text):
        out["anims"][m.group(1)] = (int(m.group(2)), m.group(3), m.group(4), int(m.group(5)))
    return out


def get_frame_data(c, anim, frame, count):
    """SkelAnime_GetFrameData: the joint table at `frame`"""
    frames, data_name, joints_name, static_max = c["anims"][anim]
    data, joints = c["s16"][data_name], c["joints"][joints_name]
    out = []
    for i in range(count):
        out.append(tuple(data[j] if j < static_max else data[frame + j] for j in joints[i]))
    return out


def frames(c, count):
    """Each animation's joint tables, frame by frame: {frame count: [[table at frame 0, at 1, ...], ...]} (one list per
    animation of that many frames), `count` entries a table (the skeleton's limbs plus one: the root's place first)"""
    out = {}
    for name, (n, _, _, _) in c["anims"].items():
        out.setdefault(n, []).append([get_frame_data(c, name, f, count) for f in range(n)])
    return out
