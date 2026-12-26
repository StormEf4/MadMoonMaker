"""A person's move (parts/people.py's "act") as the editor's 3D view draws it: the joint tables of its model's own
animation with the move laid over them, frame by frame, worked out as the runtime does (En_Maker_Person's
EnMakerPerson_Act eases the keys, src/code/z_mod_pose.c's ModPose_Limb bends each limb about the body's own axes as it's
drawn). Only the view's: the game is given the keys."""

import array
import math

from .base import need
from .parts import cutscenes
from .parts.cutscenes import angle, signed16

PARENTS = (-1, 0, 1, 1, 3, 4, 1, 6, 7, 0, 9, 10, 0, 12, 13)  # Each joint's own (sParents, cutscenes.JOINTS' order)
SHOULDER, WRISTS, ANKLES = 3, (5, 8), (11, 14)
RIGHT = (6, 7, 8, 12, 13, 14)  # MODPOSE_RIGHT_SIDE
FRAMES_MAX = 400  # A table's frames at most: a long idle and a short move go round together within it
TURN = math.pi / 32768.0
ONE = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _mul(a, b):
    return tuple(tuple(r[0] * b[0][c] + r[1] * b[1][c] + r[2] * b[2][c] for c in range(3)) for r in a)


def _undone(a, b):
    """a's turn undone, then b: a's transpose times b"""
    return tuple(tuple(a[0][r] * b[0][c] + a[1][r] * b[1][c] + a[2][r] * b[2][c] for c in range(3)) for r in range(3))


def _turn(rot):
    """A limb's turn as it's drawn: about z, then y, then x"""
    (sx, cx), (sy, cy), (sz, cz) = ((math.sin(v * TURN), math.cos(v * TURN)) for v in rot)
    return ((cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx),
            (sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx), (-sy, cy * sx, cy * cx))


def _angles(m):
    """_turn read back"""
    y = math.asin(max(-1.0, min(1.0, -m[2][0])))
    if abs(m[2][0]) > 0.99999:
        x, z = 0.0, math.atan2(-m[0][1], m[1][1])
    else:
        x, z = math.atan2(m[2][1], m[2][2]), math.atan2(m[1][0], m[0][0])
    return tuple(signed16(int(round(v / TURN)) & 0xFFFF) for v in (x, y, z))


def _bend(b, j):
    """ModPose_Bend: a joint's bend about the body's axes (up, then forward, then its right)"""
    side = -1 if j in RIGHT else 1
    (sx, cx), (sy, cy), (sz, cz) = ((math.sin(v * TURN), math.cos(v * TURN)) for v in (-b[0], side * b[2], side * b[1]))
    y = ((cy, 0.0, sy), (0.0, 1.0, 0.0), (-sy, 0.0, cy))
    z = ((cz, -sz, 0.0), (sz, cz, 0.0), (0.0, 0.0, 1.0))
    return _mul(_mul(y, z), ((1.0, 0.0, 0.0), (0.0, cx, -sx), (0.0, sx, cx)))


class _Pose:
    """A frame's pose: its bends, how much of the stance is its own (`straight`, 0 to 1), its lift and its spin"""

    def __init__(self, values, straight, lift, spin, rig):
        self.bends = [_bend(values[3 * j:3 * j + 3], j) for j in range(len(PARENTS))]
        self.straight, self.lift, self.spin, self.rig = straight, lift, spin, rig
        self.last = (-1, ONE)  # The limb straightened last, and its turn

    def total(self, j):
        """ModPose_Bends: a joint's bend after those of all it hangs from"""
        out = self.bends[j]
        j = PARENTS[j]
        while j >= 0:
            if self.rig[j]:
                out = _mul(out, self.bends[j])
            j = PARENTS[j]
        return out

    def laid(self, j, world):
        """What a limb's turn in the world comes to under the pose (ModPose_Limb; ModPose_Straight)"""
        if self.straight <= 0:
            return _mul(self.bends[j], world)
        up = PARENTS[j]
        if j >= SHOULDER and up >= SHOULDER and self.last[0] == up:
            parent = self.last[1]
        else:
            parent = self.total(up) if up >= 0 else ONE
        own = _undone(parent, world)
        if j in WRISTS:
            turn = _mul(self.bends[j], parent)
        else:
            turn = self.total(j)
            bone = tuple(r[0] for r in own)
            if j >= SHOULDER and j not in ANKLES and bone[1] < 0.999:
                turn = _mul(turn, self.down(bone))
        if j >= SHOULDER:
            self.last = (j, turn)
        return _mul(turn, own)

    def down(self, bone):
        """The shortest turn from a bone's way to straight down, or as far toward it as it's straightened"""
        p = self.straight
        to = (bone[0] * (1 - p), bone[1] * (1 - p) - p, bone[2] * (1 - p))
        k = 1.0 / math.sqrt(sum(v * v for v in to) + 1e-9)
        x, y, z = (v * k for v in to)
        ax, ay, az = bone[1] * z - bone[2] * y, bone[2] * x - bone[0] * z, bone[0] * y - bone[1] * x
        c = bone[0] * x + bone[1] * y + bone[2] * z
        k = 1.0 / (1.0 + c + 1e-6)
        return ((c + ax * ax * k, ax * ay * k - az, ax * az * k + ay), (ax * ay * k + az, c + ay * ay * k, ay * az * k - ax),
                (ax * az * k - ay, ay * az * k + ax, c + az * az * k))


def _eased(keys, frame):
    """The keys' stance at a frame (EnMakerPerson_Act): (every bend, straight, lift, spin, flip)"""
    k = max((i for i, key in enumerate(keys) if key[0] <= frame), default=0)
    a, b = keys[k], keys[min(k + 1, len(keys) - 1)]
    p = 0.0
    if b is not a and b[1] != "step":
        p = (frame - a[0]) / (b[0] - a[0])
        p = {"smooth": p * p * (3 - 2 * p), "out": 1 - (1 - p) ** 2, "in": p * p}.get(b[1], p)
    # (an angle goes the shorter way)
    return ([v + signed16((w - v) & 0xFFFF) * p for v, w in zip(a[2], b[2])], *(v + (w - v) * p for v, w in zip(a[3:], b[3:])))


def table(count, joints, limbs, rig, act, scale):
    """(how many frames, their joint tables one after another): a model's animation (`count` frames of `joints`, for
    `limbs`: gfxread.Reader's) with `act` laid over it. `rig` its limb for each joint (from 1; 0: none), `scale` the
    size it's drawn at"""
    keys = act.get("keys") if isinstance(act, dict) else None
    need(isinstance(keys, list) and keys and all(isinstance(k, dict) for k in keys), "a move has keys", code="act-form")
    length = max(1, cutscenes.frames(act.get("seconds", 2), "a move", "seconds", 0.05, 60))
    read = []
    for key in keys:
        bends = key.get("bends") or {}
        up = (key.get("move") or [0, 0, 0])[1]
        read.append((cutscenes.frames(key.get("at", 0), "a move's key", "at"), key.get("ease", "smooth"),
                     cutscenes.bend_values(bends, "a move's key"), 1.0 if act.get("exact") and bends else 0.0, up,
                     key.get("spin", 0) or 0, key.get("flip", 0) or 0))
    total = min(FRAMES_MAX // length, max(1, math.ceil(count / length))) * length if length < FRAMES_MAX else length
    rounds = max(1, round(total / count))  # (its own animation goes round whole times within it)
    wide = 3 * (len(limbs) + 1)
    joint_of = {limb - 1: j for j, limb in enumerate(rig) if limb}
    stances = {}
    out = array.array("h")
    for f in range(total):
        at = (f * rounds * count // total) % count * wide
        row = list(joints[at:at + wide])
        if f % length not in stances:
            stances[f % length] = _eased(read, f % length)
        values, straight, lift, spin, flip = stances[f % length]
        values = [int(v) for v in values]
        values[0] -= int(angle(flip))  # (head over heels, about its hips)
        pose = _Pose(values, straight, lift, spin, rig)
        around = _turn((0, angle(spin), 0))

        def lay(i, parent):
            while i < len(limbs) and i != 0xFF:
                own = tuple(row[3 * i + 3:3 * i + 6])
                world = _mul(parent, _turn(own))
                if i in joint_of:
                    world = pose.laid(joint_of[i], world)
                if i == 0:
                    x, y, z = row[0], row[1] + pose.lift / scale, row[2]
                    row[0:3] = [max(-32768, min(32767, int(round(v)))) for v in
                                (around[0][0] * x + around[0][2] * z, y, around[2][0] * x + around[2][2] * z)]
                    row[3:6] = _angles(_mul(around, world))
                elif i in joint_of:
                    row[3 * i + 3:3 * i + 6] = _angles(_undone(parent, world))
                child, sibling = limbs[i][3], limbs[i][4]
                if child != 0xFF:
                    lay(child, world)
                i = sibling
        lay(0, ONE)
        out.extend(row)
    return total, out
