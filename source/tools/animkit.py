"""
Skeletons and animations in the game's own formats (6.7): what a model made in Blender with its armature (glTF 2.0's
skin and animations, read by tools/modelio.py), or a rig built in Python (Rig: limbs of modelkit parts and keyframed
poses), becomes for the game's SkelAnime. Shared like modelkit: tools/import_model.py writes it into an actor's
.inc.c or an object's file, never by importing a generator.

What it writes (skeleton_c, skeleton_h):
- a flex skeleton: its limbs (StandardLimb: its joint's place from its parent's, its first child and next sibling, its
  display list), their table and the FlexSkeletonHeader (<prefix>Skel), in draw order: each limb, then its children,
  then its next sibling (SkelAnime_DrawFlexOpa's, z_skelanime.c), the root first;
- each limb's display list: each material's setup (a display list of its own, <prefix>Mat<n>, modelkit's), then its
  triangles' vertices in batches of at most 32 and the triangles. A vertex is in the frame of the limb that moves it
  (its strongest joint): one a triangle shares with another limb is loaded with that limb's matrix, which
  SkelAnime_DrawFlexOpa has written in its buffer at segment 0x0D (a limb with a display list each, in draw order, 0x40
  apart), and the limb's own matrix loaded again for its own vertices: one matrix a vertex, the game's skinning;
- an AnimationHeader an animation (<prefix><Anim>Anim): its frame count, its frame data (s16) and a JointIndex for the
  root's place and each limb's turn (x, y, z): a channel that doesn't change in the animation is one value (below
  staticIndexMax, shared by every channel of that value), one that does a run of a value a frame
  (SkelAnime_GetFrameData);
- the limbs' numbers (an enum: <PFX>_LIMB_NONE, <PFX>_LIMB_<LIMB>..., <PFX>_LIMB_MAX, the joint tables' length and what
  a limb callback is given), and <PFX>_HEAD when a limb is the head.

What the game can do, and so what this does:
- a limb only turns: it sits at a fixed place from its parent and turns by its x, y and z (0x10000 a turn, applied Z,
  then Y, then X: Matrix_TranslateRotateZYX); only the root's place moves. A glTF animation that moves or scales any
  other bone is refused, naming the bone and the animation, never quietly dropped;
- a limb's axes are the model's (Y up, its front +Z) whatever the bone's in Blender: its turn in a frame is the bone's
  turn from where it was bound, so a limb callback turns a head by its x (down) and y (to its left), whatever the rig;
- one matrix a vertex: blended weights are rounded to the vertex's strongest joint, so a bend is shaped by the mesh's
  edge loops, as in the game's own models;
- animations are sampled at the game's 20 frames a second (one frame a game frame at speed 1: SkelAnime_Update). A
  looping one plays round(seconds x 20) frames (its last moment is its first again, as a cycle's keys end where they
  began); one that plays once round(seconds x 20) + 1, ending on its last pose;
- at most 254 limbs (a limb's child and sibling are a u8, 0xFF none, and SkelAnime's limbCount is limbs + 1 in a u8);
  past 99, SkelAnime's interpolated modes (ANIMMODE_*_INTERP) overflow their table of 100 (SkelAnime_AnimateFrame):
  ModAnim_Play never uses them;
- no morph targets (faces change by texture or limb swaps, as the game's do), no per-limb scale, nothing see-through
  on its own (a skeleton is drawn with the solid faces, SkelAnime_DrawFlexOpa), but a whole skeleton may be: fade=True
  (a ghost, a spirit, a body fading out) writes every material see-through, its alpha the environment colour's, which
  the skeleton kit's ModSkel_DrawFade sets as it draws it with the see-through faces (SkelAnime_DrawFlex on
  POLY_XLU_DISP). Its faces don't hide each other, so each limb draws its parts in the order the description gives
  them (the later over the earlier), and its limbs in draw order;
- a limb whose faces are another's, in its own frame, with no vertex on another limb (an arm and its mirror twin
  drawn from one list, a hand-posed character's rigid parts), shares that limb's display list and vertices: the
  game loads each limb's own matrix before its list.

Sources (a Model's skeleton=, tools/models/<name>.py):
- Skin(animations={"Idle": Anim(loop=True), ...}, skin=None, head=None): the model's glTF file's skin (its first, or
  the one named) and the animations named (all of the file's when None); its meshes skinned to it, and meshes parented
  to one of its bones (Blender's Ctrl+P > Bone), each rigid on its bone;
- Rig(head=None, fade=False): built in Python, rig.limb(name, parent, pivot, parts) (parts as modelkit's: (colour,
  faces), S(...) or F(...), at the rig's rest pose) and rig.animation(name, keys, loop) (keys (seconds, {limb: (x, y, z)
  degrees}), Key(seconds, pose, move=(x, y, z)) for the root's place, eased between). A part wrapped in Unlit(...) is a
  glow (eyes that burn, a scar): drawn unlit, at its colour whatever the light (its material without G_LIGHTING, its
  vertices' shade white), still solid. Rig(colours_only=True): each material only its colour (a gsDPSetPrimColor where
  its part begins), the surface its actor's own setup display list's: one body drawn solid and as a silhouette of one
  colour of the actor's (the second boss and his afterimages: the skeleton kit's ModSkel_DrawSetup, ModSkel_DrawKept);
  its parts drawn in the order given, no glows, no textures. A character made of rigid parts posed by hand (each part
  modelled about its own joint, a table of turns a pose) is the same rig: rig.part(name, parent, at, parts) puts a
  part's limb `at` its joint's place from its parent's (the root's from the rig's origin), its parts in its own frame
  (its joint at the origin), and rig.pose(name, pose) is a pose of the table as an animation of one key (the game's
  morphs blend between them: ModAnim_Play's morph). Never the parts drawn joint by joint, or a pose table, in C.
"""

import math
import re

FPS = 20  # The game's frames a second: an animation moves a frame a game frame at speed 1 (R_UPDATE_RATE 3)
MAX_LIMBS = 254  # A limb's child and sibling are a u8 (0xFF none); SkelAnime's limbCount (u8) is limbs + 1
INTERP_LIMBS = 99  # SkelAnime_AnimateFrame's table of 100 joints, in the interpolated modes
MATRIX_SEGMENT = 0x0D000000  # SkelAnime_DrawFlexOpa's limb matrices (gSPSegment 0x0D), in draw order
MTX_SIZE = 0x40  # sizeof(Mtx)
BATCH = 32  # The RSP's vertex buffer (F3DEX2)
S16 = (-32768, 32767)
JOINT_INDEX_MAX = 0xFFFF  # JointIndex's fields are u16
MOVE_TOLERANCE = 1.0  # Model units a non-root joint may stray from its place in a frame before it's said to move
SCALE_TOLERANCE = 2e-3


def _modelkit():
    import modelkit  # noqa: E402

    return modelkit


# ---------------------------------------------------------------------------------------------------------------------
# Descriptions


class Anim:
    """How an animation of the file is used: loop (it loops: round(seconds x 20) frames) or not (it plays once:
    round(seconds x 20) + 1), and its name in C (<prefix><Name>Anim; the file's own, as letters and digits, when None)"""

    def __init__(self, loop=True, name=None):
        self.loop, self.name = bool(loop), name


class Skin:
    """A model's glTF file's skin, as a skeleton: its animations ({the file's name: Anim}, in the order the actor
    knows them, the first its default; None: every one of the file's, looping), which skin (its name: the file's first
    when None), and its head (a joint's name: the limb a callback turns toward Link; a joint called head when None)"""

    def __init__(self, animations=None, skin=None, head=None, fade=False):
        self.animations, self.skin, self.head = animations, skin, head
        self.fade = bool(fade)

    def errors(self):
        out = []
        if self.animations is not None:
            if not isinstance(self.animations, dict):
                out.append("its skeleton's animations are {the file's animation: Anim(...)}")
            else:
                for name, spec in self.animations.items():
                    if not isinstance(spec, Anim):
                        out.append(f"its skeleton's animation {name!r} isn't an Anim(...)")
                    elif spec.name is not None and not re.fullmatch(r"[A-Za-z0-9]+", str(spec.name)):
                        out.append(f"its skeleton's animation {name!r} is named {spec.name!r} in C: a name there is "
                                   "letters and digits (<prefix><Name>Anim), as WaveHand")
        return out


class Key:
    """A key of a Rig's animation: at `t` seconds, the limbs' turns (pose: {limb: (x, y, z) degrees, the game's
    Z, Y, X order}), and the root's place moved by `move` (x, y, z, the rig's units) from its pivot"""

    def __init__(self, t, pose=None, move=None):
        self.t, self.pose, self.move = float(t), dict(pose or {}), move


def Unlit(part):
    """A Rig's part that glows: drawn at its own colour whatever the light (a material of its own, unlit, its vertices'
    shade white), still solid. The part is any of a limb's (colour, faces), S(...) or F(...)"""
    return ("unlit", part)


def _moved_part(part, off):
    """A Rig's part (any of a limb's: (colour, faces), S(...), F(...), Unlit(...)) moved by `off`"""
    def faces(fs):
        return [[tuple(float(p[i]) + off[i] for i in range(3)) for p in face] for face in fs]

    if len(part) == 2 and part[0] == "unlit":
        return ("unlit", _moved_part(part[1], off))
    if len(part) == 3 and part[0] == "smooth":
        return ("smooth", part[1], part[2].transformed(lambda p: tuple(p[i] + off[i] for i in range(3))))
    if len(part) == 3 and part[0] == "flat":
        return ("flat", part[1], faces(part[2]))
    return (part[0], faces(part[1]))


class Rig:
    """A skeleton built in Python (for a character made without Blender): limbs of modelkit parts, each turning about
    its pivot, and animations of keyframed poses, eased between. Its units are the description's (with Model(scale=1)
    a unit is a world unit), +Y up and its front +Z, as the game's actors. fade=True: drawn see-through as a whole (its
    alpha the environment colour's: the skeleton kit's ModSkel_DrawFade), its parts drawn in the order they're given"""

    def __init__(self, head=None, fade=False, looks=None, colours_only=False):
        self.limbs = []  # (name, parent name or None, pivot, parts)
        self.animations = []  # (name, [Key], loop)
        self.head = head
        self.fade = bool(fade)
        # Each material only its colour, the surface its actor's setup's (drawn solid and as a silhouette: the second
        # boss's)
        self.colours_only = bool(colours_only)
        # Its looks ({look: the object of the mod's own its limbs' lists are in}, in order: the first's parts are each
        # limb's `parts`, the others' its `looks`), or None: one look, the skeleton's own (below, "Looks")
        self.looks = dict(looks) if looks else None
        self.look_parts = {}  # {limb: {look: parts}}: the looks after the first
        self.feet_points = []  # (limb, point): what it stands on (Rig.feet)
        self.named_points = []  # (name, limb, point): the points its actor reads (Rig.point)

    def limb(self, name, parent, pivot, parts=(), looks=None):
        """A limb: `parent` a limb named before it (None for the root: one only), `pivot` the point it turns about at
        rest, `parts` its faces at rest, as modelkit's part lists: (colour, faces), S(smooth, colour) or F(faces,
        colour); with the rig's looks, `parts` the first look's and `looks` the others' ({look: parts}: a look it isn't
        in draws nothing on it). Returns its name"""
        self.limbs.append((name, parent, tuple(float(v) for v in pivot), list(parts)))
        self.look_parts[name] = {look: list(p) for look, p in (looks or {}).items()}
        return name

    def part(self, name, parent, at, parts=(), looks=None):
        """A rigid part as a hand-posed character's was modelled, as a limb: `at` its joint's place from its parent's
        (the root's from the rig's origin), its parts in its own frame (its joint at the origin, as its display list
        was drawn with its joint's matrix), and each other look's (`looks`: {look: parts}) the same. Returns its
        name"""
        base = (0.0, 0.0, 0.0)
        if parent is not None:
            match = [limb for limb in self.limbs if limb[0] == parent]
            if not match:
                raise ValueError(f"the rig's part {name!r} names {parent!r} as its parent before that's a limb of it")
            base = match[0][2]
        pivot = tuple(base[i] + float(at[i]) for i in range(3))
        return self.limb(name, parent, pivot, [_moved_part(p, pivot) for p in parts],
                         {look: [_moved_part(p, pivot) for p in ps] for look, ps in (looks or {}).items()})

    def feet(self, limb, *points):
        """What it stands on: points (its description's units, at rest, in the limb's own frame as Rig.part gives
        its parts: from its joint) of a limb, its soles' heels and toes, the fronts of its knees. Its skeleton's
        `stance` reads each animation's lowest of them against standing straight (tools/kit.py list skeletons), as
        the skeleton kit's ModSkel_Lowest reads them in the game (the actor's own table of ModSkelPoints: these
        points in model units)"""
        for p in points:
            self.feet_points.append((limb, tuple(float(v) for v in p)))
        return limb

    def point(self, name, limb, p):
        """A point its actor reads on a limb (an eye, a fist, its weak spot), `p` in the limb's own frame as Rig.feet's
        (its description's units, from its joint). An actor's own rig (output "overlay") only: its .inc.c gets the
        table s<Name>Points[<PFX>_PT_MAX] of ModSkelPoints (model units) and its header the points' numbers,
        <PFX>_PT_<NAME>, for the skeleton kit's ModSkel_Points (from a limb callback) and ModSkel_PointsNow (from the
        update). Returns its name"""
        self.named_points.append((str(name), limb, tuple(float(v) for v in p)))
        return name

    @staticmethod
    def mirrored(pose):
        """A pose (a hand-typed table's {limb: (x, y, z) degrees}) the other way round, its left for its right: each
        limb named ..._r turned as its ..._l twin was and the other way (a limb named ..._left or ..._right too), every
        turn about y and z the other way (x, a bend forward or back, stays): the claws' other rake, the other fist.
        A limb with no twin (the spine, the head) only turns the other way"""
        def twin(name):
            for a, b in (("_r", "_l"), ("_right", "_left")):
                if name.endswith(a):
                    return name[:-len(a)] + b
                if name.endswith(b):
                    return name[:-len(b)] + a
            return name

        out = {}
        for limb, turn in pose.items():
            x, y, z = (float(v) for v in turn)
            out[twin(limb)] = (x, -y, -z)
        return out

    def pose(self, name, pose, loop=True, hold=None):
        """A pose (a hand-typed table's {limb: (x, y, z) degrees}) as an animation of one key: held, the game's
        morphs (or the skeleton kit's eased blends, ModSkel_Spring and ModSkel_Smooth) blending into it from the pose
        before. `hold` seconds: held that long, its frame moving as the play test reads it (a held pose's data is the
        same size however long it's held)"""
        if hold:
            return self.animation(name, [Key(0.0, pose), Key(float(hold), pose)], loop)
        return self.animation(name, [Key(0.0, pose)], loop)

    def animation(self, name, keys, loop=True):
        """An animation: its keys, each Key(t, pose, move) or (t, pose[, move]), in time order from 0; a limb no key
        names stays at rest. A looping one's last key is its first again"""
        out = []
        for k in keys:
            out.append(k if isinstance(k, Key) else Key(*k))
        self.animations.append((name, out, bool(loop)))
        return name

    def errors(self):
        out = []
        names = [limb[0] for limb in self.limbs]
        if not self.limbs:
            out.append("its rig has no limbs")
        if len(set(names)) != len(names):
            out.append("its rig names a limb twice")
        roots = [limb[0] for limb in self.limbs if limb[1] is None]
        if len(roots) != 1:
            out.append(f"its rig has {len(roots)} roots ({', '.join(roots) or 'none'}): one limb has no parent")
        seen = set()
        for name, parent, pivot, parts in self.limbs:
            if parent is not None and parent not in seen:
                out.append(f"its rig's limb {name!r} names {parent!r} as its parent before that's a limb of it")
            seen.add(name)
        for name, keys, _ in self.animations:
            last = -1.0
            for k in keys:
                if k.t < last:
                    out.append(f"its rig's animation {name!r} has its keys out of time order")
                    break
                last = k.t
                for limb in k.pose:
                    if limb not in seen:
                        out.append(f"its rig's animation {name!r} turns {limb!r}, which isn't a limb of it")
        if self.head is not None and self.head not in seen:
            out.append(f"its rig's head {self.head!r} isn't a limb of it")
        for limb, _ in self.feet_points:
            if limb not in seen:
                out.append(f"its rig's feet name {limb!r}, which isn't a limb of it")
        point_names = [name for name, _, _ in self.named_points]
        if len(set(point_names)) != len(point_names):
            out.append("its rig names a point twice")
        for name, limb, _ in self.named_points:
            if not re.fullmatch(r"[a-z][a-z0-9_]*", name):
                out.append(f"its rig's point {name!r}: a name of lower-case letters, digits and _")
            if limb not in seen:
                out.append(f"its rig's point {name!r} is on {limb!r}, which isn't a limb of it")
        if self.looks is not None:
            if self.fade:
                out.append("its rig has looks and fades: a look's limbs are drawn with the solid faces")
            for name, by_look in self.look_parts.items():
                for look in by_look:
                    if look not in self.looks or look == next(iter(self.looks)):
                        out.append(f"its rig's limb {name!r} has parts for the look {look!r}, which isn't one of its "
                                   f"looks after its first ({', '.join(list(self.looks)[1:]) or 'none'})")
            for look, obj in self.looks.items():
                if not re.fullmatch(r"[a-z][a-z0-9_]*", str(look)) or not re.fullmatch(r"[a-z][a-z0-9_]*", str(obj)):
                    out.append(f"its rig's look {look!r} names the object {obj!r}: each a name of lower-case letters, "
                               "digits and _ (its object object_mod_<name>)")
        elif any(self.look_parts.values()):
            out.append("its rig gives a limb parts for a look, but the rig has no looks (Rig(looks={...}))")
        if self.colours_only and (self.fade or self.looks is not None):
            out.append("its rig's materials are only colours (colours_only=True), its surface its actor's setup's: it "
                       "neither fades (fade=True) nor has looks")
        if self.colours_only:
            for name, _, _, parts in self.limbs:
                if any(len(part) == 2 and part[0] == "unlit" for part in parts):
                    out.append(f"its rig's limb {name!r} has a glow (Unlit), but its materials are only colours "
                               "(colours_only=True): the actor's setup lights them all")
        return out


def description_errors(model):
    """What's wrong with a Model's skeleton (modelkit.Model.errors asks it)"""
    sk = model.skeleton
    out = []
    if not isinstance(sk, (Skin, Rig)):
        return ["its skeleton is an animkit.Skin(...) (its file's armature) or an animkit.Rig()"]
    if model.output not in ("overlay", "object"):
        out.append(f"a skeleton's output is \"overlay\" or \"object\" (an actor's or an object of the mod's), not "
                   f"{model.output!r}")
    if model.collision == "model":
        out.append("a skeleton has no collision of its own (its actor's collider is): collision=None")
    if isinstance(sk, Skin) and not model.source:
        out.append("a Skin is its file's armature: the model needs its file (source=)")
    if isinstance(sk, Rig) and model.source:
        out.append("a Rig is built in Python: the model has no file (source=None)")
    if isinstance(sk, Rig) and sk.named_points and model.output != "overlay":
        out.append("a rig's points (Rig.point) are its actor's own table: its output is \"overlay\"")
    out += sk.errors()
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Maths: 4x4 matrices as rows (modelio's), 3x3 rotations, quaternions (x, y, z, w), the game's angles


def _modelio():
    import modelio  # noqa: E402

    return modelio


def inverse4(m):
    """A 4x4 matrix's inverse (Gauss-Jordan); ValueError when it has none"""
    a = [list(map(float, row)) + [1.0 if r == c else 0.0 for c in range(4)] for r, row in enumerate(m)]
    for col in range(4):
        pivot = max(range(col, 4), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            raise ValueError("a matrix with no inverse")
        a[col], a[pivot] = a[pivot], a[col]
        p = a[col][col]
        a[col] = [v / p for v in a[col]]
        for r in range(4):
            if r != col and a[r][col]:
                f = a[r][col]
                a[r] = [a[r][k] - f * a[col][k] for k in range(8)]
    return [row[4:] for row in a]


def rot3(m):
    return [[m[r][c] for c in range(3)] for r in range(3)]


def mul3(a, b):
    return [[sum(a[r][k] * b[k][c] for k in range(3)) for c in range(3)] for r in range(3)]


def transpose3(a):
    return [[a[c][r] for c in range(3)] for r in range(3)]


def apply3(m, v):
    return tuple(m[r][0] * v[0] + m[r][1] * v[1] + m[r][2] * v[2] for r in range(3))


def column_scales(m):
    return [math.sqrt(sum(m[r][c] ** 2 for r in range(3))) for c in range(3)]


def zyx_matrix(x, y, z):
    """Rz(z) * Ry(y) * Rx(x) (radians): Matrix_TranslateRotateZYX's turn, applied to a limb's vertices X first"""
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    return [[cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
            [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
            [-sy, cy * sx, cy * cx]]


def zyx_angles(r, prev=None):
    """A rotation's (x, y, z) radians as Rz(z) Ry(y) Rx(x), of its two answers the one nearest `prev` (so a channel's
    angles don't jump between frames: the game blends them a component at a time)"""
    sy = max(-1.0, min(1.0, -r[2][0]))
    y = math.asin(sy)
    if math.cos(y) > 1e-6:
        x = math.atan2(r[2][1], r[2][2])
        z = math.atan2(r[1][0], r[0][0])
    else:
        x = 0.0
        z = math.atan2(-r[0][1], r[1][1])
    answers = [(x, y, z), (x + math.pi, math.pi - y, z + math.pi)]
    if prev is None:
        return answers[0]

    def off(a):
        return sum(abs(_wrap(a[k] - prev[k])) for k in range(3))

    return min(answers, key=off)


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def binang(radians):
    """Radians as the game's s16 angle (0x10000 a turn)"""
    v = int(round(radians * 0x8000 / math.pi)) & 0xFFFF
    return v - 0x10000 if v >= 0x8000 else v


def quat_matrix(q):
    return rot3(_modelio().trs_matrix((0.0, 0.0, 0.0), q, (1.0, 1.0, 1.0)))


def quat_normal(q):
    n = math.sqrt(sum(v * v for v in q)) or 1.0
    return tuple(v / n for v in q)


def slerp(a, b, t):
    dot = sum(a[k] * b[k] for k in range(4))
    if dot < 0:
        b, dot = tuple(-v for v in b), -dot
    if dot > 0.9995:
        return quat_normal(tuple(a[k] + (b[k] - a[k]) * t for k in range(4)))
    theta = math.acos(dot)
    s = math.sin(theta)
    wa, wb = math.sin((1 - t) * theta) / s, math.sin(t * theta) / s
    return tuple(a[k] * wa + b[k] * wb for k in range(4))


def ease(t):
    """Smoothstep: a Rig's poses ease in and out of their keys"""
    return t * t * (3 - 2 * t)


def axes_matrix(axes):
    """The file's axes into the game's (modelkit's place: a Z-up file's (x, y, z) is (x, z, -y))"""
    if axes == "z_up":
        return [[1.0, 0.0, 0.0], [0.0, 0.0, 1.0], [0.0, -1.0, 0.0]]
    return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


# ---------------------------------------------------------------------------------------------------------------------
# A skeleton, ready to write


def c_word(name):
    """A name as the C enum's word (upper case, letters, digits and _): Bone.001 -> BONE_001"""
    out = "".join(ch.upper() if ch.isascii() and ch.isalnum() else "_" for ch in name)
    while "__" in out:
        out = out.replace("__", "_")
    out = out.strip("_") or "LIMB"
    return out if not out[0].isdigit() else "L" + out


def c_pascal(name):
    """A name as a piece of a C name: wave_hand -> WaveHand, Bone.001 -> Bone001"""
    return "".join(w[:1].upper() + w[1:].lower() for w in c_word(name).split("_") if w)


class Limb:
    """A limb: its name, its parent (an index, None for the root), its joint's place at rest (model units, in the
    model's space) and its word in C"""

    def __init__(self, name, parent, rest):
        self.name, self.parent, self.rest = name, parent, tuple(rest)
        self.word = c_word(name)
        self.children = []


class Animation:
    """An animation sampled for the game: its name in C, whether it loops, and its frames, each (the root's place in
    model units, [(x, y, z) of each limb's turn in the game's angles])"""

    def __init__(self, name, loop, frames, source=None):
        self.name, self.loop, self.frames, self.source = name, loop, frames, source


class Skeleton:
    """What a skeleton becomes: its limbs (draw order: the root, then each limb's children before its siblings), its
    sections ([(modelkit.Section's setup, [triangle: 3 corners of (limb, position in model units in the model's space at
    rest, (s, t), colour or None, unit normal)])]), its textures (modelkit.ImportedTexture), its animations and its
    head (a limb's index, or None)"""

    def __init__(self, limbs, sections, textures, animations, head=None, source="", fade=False, runs=None, feet=(),
                 colours_only=False, points=()):
        self.limbs, self.sections, self.textures = limbs, sections, textures
        self.animations, self.head, self.source = animations, head, source
        # fade: see-through as a whole (ModSkel_DrawFade); runs: {limb: [(section index, [triangle])]}, each limb's
        # parts in the order they're drawn (a rig's, as given), or None (a limb's sections in their own order)
        self.fade, self.runs = fade, runs
        # colours_only: each material only its colour, the surface its actor's setup's (a rig's Rig(colours_only=True))
        self.colours_only = colours_only
        # feet: [(limb index, point in model units in the limb's own frame)], what it stands on (a rig's Rig.feet)
        self.feet = list(feet)
        # points: [(name, limb index, point in model units in the limb's own frame)], what its actor reads (Rig.point)
        self.points = list(points)

    def matrices(self, frame):
        """Each limb's place in one of its animations' frames as the game's flex draw builds it (the root at the
        frame's place, each limb Matrix_TranslateRotateZYX'd from its parent's by its joint's offset and its turn):
        [(3x3 turn, place)], model units from the actor's origin, in draw order"""
        place, turns = frame
        out = []
        for i, limb in enumerate(self.limbs):
            r = zyx_matrix(*(a * math.pi / 32768.0 for a in turns[i]))
            if limb.parent is None:
                out.append((r, tuple(float(v) for v in place)))
                continue
            pr, pt = out[limb.parent]
            off = apply3(pr, [limb.rest[k] - self.limbs[limb.parent].rest[k] for k in range(3)])
            out.append((mul3(pr, r), tuple(pt[k] + off[k] for k in range(3))))
        return out

    def lowest(self, frame, points=None):
        """The lowest of `points` ([(limb index, point in its frame)]; its feet when None) in a frame: (height in model
        units from the actor's origin, the limb's name), as the skeleton kit's ModSkel_Lowest reads it"""
        mats = self.matrices(frame)
        best = None
        for limb, p in (self.feet if points is None else points):
            r, t = mats[limb]
            y = apply3(r, p)[1] + t[1]
            if best is None or y < best[0]:
                best = (y, self.limbs[limb].name)
        return best

    def stance(self):
        """Its feet in each animation's first frame against standing straight (every turn 0, the root at rest):
        [(animation's name, how far its lowest is above standing's in model units, below when less than 0, the limb)];
        none without feet"""
        if not self.feet:
            return []
        rest = (self.limbs[0].rest, [(0, 0, 0)] * len(self.limbs))
        stand = self.lowest(rest)[0]
        out = []
        for anim in self.animations:
            y, limb = self.lowest(anim.frames[0])
            out.append((anim.name, y - stand, limb))
        return out

    def triangle_count(self):
        return sum(len(tris) for _, tris in self.sections)


def _check_limbs(limbs, where):
    if len(limbs) > MAX_LIMBS:
        raise ValueError(f"{where}: {len(limbs)} limbs, past the game's {MAX_LIMBS} (a limb's child and sibling are a "
                         "u8): join some bones")
    # NONE and MAX are the enum's own first and last words (limb_enum): a limb called None or Max is renamed as a
    # clash is (MAX_2), as is a renamed word that clashes again
    words = {"NONE": None, "MAX": None}
    for i, limb in enumerate(limbs):
        if limb.word in words:
            base, n = limb.word, i
            while f"{base}_{n}" in words:
                n += 1
            limb.word = f"{base}_{n}"
        words[limb.word] = i
    for i, limb in enumerate(limbs):
        if limb.parent is not None:
            limbs[limb.parent].children.append(i)
    # Draw order: SkelAnime_DrawFlexOpa draws a limb, its child and the child's line, then its next sibling: the
    # limbs' order here must be that walk, so a limb's matrix is the n-th of those with a display list
    walk = []

    def visit(i):
        walk.append(i)
        for c in limbs[i].children:
            visit(c)

    visit(0)
    if walk != list(range(len(limbs))):
        raise ValueError(f"{where}: internal: the limbs aren't in draw order")


def _pre_order(names, parent_of, root):
    """Names in draw order from `root`: each, then its children (in the order given) and theirs"""
    children = {n: [c for c in names if parent_of[c] == n] for n in names}
    out = []

    def visit(n):
        out.append(n)
        for c in children[n]:
            visit(c)

    visit(root)
    return out


def _frames(duration, loop):
    """How many frames an animation of `duration` seconds is sampled into"""
    steps = int(round(duration * FPS))
    return max(1, steps if loop else steps + 1)


# ---------------------------------------------------------------------------------------------------------------------
# From a glTF's skin


def _strongest(joints, weights, k, what, count):
    ws = weights[k]
    best = max(range(4), key=lambda i: (ws[i], -i))
    if ws[best] <= 0:
        raise ValueError(f"{what}: its vertex {k} has no weight on any joint (weight it in Blender)")
    j = int(joints[k][best])
    if not 0 <= j < count:
        raise ValueError(f"{what}: its vertex {k} names joint {j}, past the skin's {count}")
    return j


def _sample(ch, t):
    """A channel's value at `t` seconds (its interpolation's: LINEAR, STEP or CUBICSPLINE)"""
    times = ch.times
    cubic = ch.interpolation == "CUBICSPLINE"
    values = [ch.values[3 * i + 1] for i in range(len(times))] if cubic else ch.values
    rotation = ch.path == "rotation"
    if t <= times[0] or len(times) == 1:
        v = values[0]
    elif t >= times[-1]:
        v = values[-1]
    else:
        i = max(k for k in range(len(times) - 1) if times[k] <= t)
        t0, t1 = times[i], times[i + 1]
        s = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
        if ch.interpolation == "STEP":
            v = values[i]
        elif cubic:
            dt = t1 - t0
            out_tan = ch.values[3 * i + 2]
            in_tan = ch.values[3 * (i + 1)]
            s2, s3 = s * s, s * s * s
            v = tuple((2 * s3 - 3 * s2 + 1) * values[i][k] + (s3 - 2 * s2 + s) * dt * out_tan[k] +
                      (-2 * s3 + 3 * s2) * values[i + 1][k] + (s3 - s2) * dt * in_tan[k] for k in range(len(values[i])))
        elif rotation:
            v = slerp(quat_normal(values[i]), quat_normal(values[i + 1]), s)
        else:
            v = tuple(values[i][k] + (values[i + 1][k] - values[i][k]) * s for k in range(len(values[i])))
    v = tuple(float(x) for x in v)
    return quat_normal(v) if rotation else v


def _rest(node):
    return {"translation": node.translation, "rotation": node.rotation, "scale": node.scale}


def is_skeleton(asset, where):
    """Whether a file (modelio's) is a skeleton: it has an armature (a skin: its mesh bound to it with weights, or its
    parts only parented to its bones, which from_skin takes as they are). Animations with no armature are refused: the
    game animates a skeleton, and a still model would leave them out without a word"""
    if asset.skins:
        return True
    if asset.animations:
        raise ValueError(f"{where} has animations ({', '.join(a.name for a in asset.animations)}) but no armature (a "
                         "skin): a character that moves is a skeleton. Export it with its armature (if its parts are "
                         "only parented to bones and the file still has no skin, bind one of them to the armature with "
                         "weights), or leave the animations out of the export for a still model")
    return False


def from_skin(model, units):
    """A Model whose skeleton is a Skin: its file's skin, meshes and animations as a Skeleton"""
    modelio = _modelio()
    modelkit = _modelkit()
    desc = model.skeleton
    where = f"tools/models/{model.name}.py ({model.source})"
    try:
        asset = modelio.load(model.root / model.source)
    except (OSError, ValueError) as e:
        raise ValueError(f"{where}: {e}") from None
    k = round(model.scale * units, 9)  # (a description in model units: exactly 1)
    axes = axes_matrix(model.axes)
    axes_t = transpose3(axes)

    def to_model(p):
        q = apply3(axes, p)
        return (q[0] * k, q[1] * k, q[2] * k)

    if not asset.skins:
        raise ValueError(f"{where}: its file has no skin (an armature its mesh is bound to): export it with its "
                         "armature, or build the skeleton as an animkit.Rig")
    names = [s.name for s in asset.skins]
    if desc.skin is None:
        skin_index = 0
    elif desc.skin in names:
        skin_index = names.index(desc.skin)
    else:
        raise ValueError(f"{where}: no skin {desc.skin!r} in its file (it has {', '.join(names)})")
    skin = asset.skins[skin_index]
    joints = list(skin.joints)
    if not joints:
        raise ValueError(f"{where}: its skin {skin.name} has no joints")
    if all(_is_identity(m) for m in skin.inverse_binds) and len(joints) > 1:
        raise ValueError(f"{where}: its skin {skin.name} has no inverse bind matrices (export the armature with its "
                         "skin's bind pose)")
    jset = set(joints)
    nodes = asset.nodes

    def joint_above(n):
        p = nodes[n].parent
        while p is not None and p not in jset:
            p = nodes[p].parent
        return p

    roots = [j for j in joints if joint_above(j) is None]
    if len(roots) != 1:
        raise ValueError(f"{where}: its armature has {len(roots)} root bones ({', '.join(nodes[j].name for j in roots)})"
                         ": the game's skeleton has one root, which the others hang from (parent them to one bone)")
    order = []

    def visit(n):
        if n in jset:
            order.append(n)
        for c in nodes[n].children:
            visit(c)

    visit(roots[0])
    limb_of = {n: i for i, n in enumerate(order)}
    ibm = {n: skin.inverse_binds[joints.index(n)] for n in joints}
    try:
        bind = {n: inverse4(ibm[n]) for n in joints}
    except ValueError:
        raise ValueError(f"{where}: an inverse bind matrix of its skin {skin.name} has no inverse") from None
    centre = {n: (bind[n][0][3], bind[n][1][3], bind[n][2][3]) for n in joints}
    limbs = [Limb(nodes[n].name, limb_of[joint_above(n)] if joint_above(n) is not None else None, to_model(centre[n]))
             for n in order]
    _check_limbs(limbs, where)
    head = None
    if desc.head is not None:
        match = [i for i, limb in enumerate(limbs) if limb.name == desc.head]
        if not match:
            raise ValueError(f"{where}: its head {desc.head!r} isn't a bone of its armature")
        head = match[0]
    else:
        match = [i for i, limb in enumerate(limbs) if limb.name.lower() == "head"]
        head = match[0] if match else None

    # Its triangles, in the bind pose (the mesh's own space: glTF draws a skinned mesh as bound), each corner with the
    # limb whose matrix moves it
    tris, owners = [], []
    rigid = {}
    for i, node in enumerate(nodes):
        if node.mesh is None or modelkit._is_collision(node.name):
            continue
        mesh = asset.meshes[node.mesh]
        if node.skin == skin_index:
            for pi, prim in enumerate(mesh.primitives):
                what = f"{where}: the object {node.name}'s mesh {mesh.name}, primitive {pi}"
                if prim.joints is None or prim.weights is None:
                    raise ValueError(f"{what}: bound to the armature, but its vertices have no joints and weights")
                strongest = [limb_of[joints[_strongest(prim.joints, prim.weights, v, what, len(joints))]]
                             for v in range(len(prim.positions))]
                for tri in prim.triangles:
                    pos = [prim.positions[v] for v in tri]
                    face_n = modelio.unit(modelio.cross(modelio.sub(pos[1], pos[0]), modelio.sub(pos[2], pos[0])))
                    corners = []
                    for v in tri:
                        n = modelio.unit(prim.normals[v]) if prim.normals else face_n
                        corners.append(modelio.Corner(prim.positions[v], n if any(n) else face_n,
                                                      prim.uvs[v] if prim.uvs else None,
                                                      prim.colours[v] if prim.colours else None))
                    tris.append(modelio.Triangle(node.name, prim.material, corners))
                    owners.append([strongest[v] for v in tri])
        elif node.skin is not None:
            raise ValueError(f"{where}: the object {node.name} is bound to another skin of the file's (one skeleton a "
                             "model: export the armatures separately)")
        else:
            j = node.parent
            while j is not None and j not in jset:
                j = nodes[j].parent
            if j is None:
                raise ValueError(f"{where}: the object {node.name} is neither bound to the armature nor parented to one "
                                 "of its bones (in Blender: Ctrl+P > Bone, or bind it with weights)")
            rigid[i] = j
            # Its vertices into the bind pose: where they are on their bone (its rest pose), with the bone as bound
            m = modelio.mat_mul(bind[j], modelio.mat_mul(inverse4(asset.world(j)), asset.world(i)))
            nm = modelio.normal_matrix(m)
            flip = modelio.det3(m) < 0
            for prim in mesh.primitives:
                for tri in prim.triangles:
                    order3 = (0, 2, 1) if flip else (0, 1, 2)
                    pos = [modelio.mat_point(m, prim.positions[v]) for v in tri]
                    face_n = modelio.unit(modelio.cross(modelio.sub(pos[order3[1]], pos[order3[0]]),
                                                        modelio.sub(pos[order3[2]], pos[order3[0]])))
                    corners = []
                    for c in order3:
                        v = tri[c]
                        n = modelio.unit(modelio.mat_dir(nm, prim.normals[v])) if prim.normals else face_n
                        corners.append(modelio.Corner(pos[c], n if any(n) else face_n,
                                                      prim.uvs[v] if prim.uvs else None,
                                                      prim.colours[v] if prim.colours else None))
                    tris.append(modelio.Triangle(node.name, prim.material, corners))
                    owners.append([limb_of[j]] * 3)
    if not tris:
        raise ValueError(f"{where}: nothing to draw: no mesh is bound to its armature or parented to its bones")
    sections, textures = _sections_of(model, units, asset, tris, owners, where, desc.fade)

    # Its animations
    chosen = desc.animations
    by_name = {a.name: a for a in asset.animations}
    if chosen is None:
        chosen = {a.name: Anim() for a in asset.animations}
    for name in chosen:
        if name not in by_name:
            raise ValueError(f"{where}: no animation {name!r} in its file (it has "
                             f"{', '.join(by_name) or 'none'})")
    animations = []
    for name, spec in chosen.items():
        animations.append(_sample_skin(asset, by_name[name], spec, order, joints, ibm, centre, rigid, limbs, k,
                                       axes, axes_t, to_model, where))
    if not animations:
        # None in the file: its rest pose, one frame (the game needs an animation to start a skeleton)
        animations.append(_sample_skin(asset, modelio.Animation("Pose", []), Anim(True, "Pose"), order, joints, ibm,
                                       centre, rigid, limbs, k, axes, axes_t, to_model, where))
    _check_animation_names(animations, where)
    return Skeleton(limbs, sections, textures, animations, head, model.source, desc.fade)


def _is_identity(m):
    return all(abs(m[r][c] - (1.0 if r == c else 0.0)) < 1e-9 for r in range(4) for c in range(4))


def _sections_of(model, units, asset, tris, owners, where, fade=False):
    """The triangles' materials, textures and corners as modelkit's import makes them (the same lighting, colours,
    texture formats and coordinates as any imported model), each corner with its limb: [(Section, [triangle])]"""
    import copy  # noqa: E402

    modelkit = _modelkit()
    for t in tris:
        src = asset.materials[t.material] if t.material is not None else None
        desc = model.materials.get(src.name, modelkit.ModelMaterial()) if src else modelkit.ModelMaterial()
        alpha = modelkit.ALPHA[desc.alpha] if desc.alpha else (src.alpha_mode if src else "OPAQUE")
        if alpha == "BLEND" and not fade:
            raise ValueError(f"{where}: the material {src.name if src else 'default'} is see-through: a skeleton is "
                             "drawn with the solid faces (SkelAnime_DrawFlexOpa), so make it opaque or cut-out (or "
                             "the whole skeleton see-through: Skin(fade=True), drawn with ModSkel_DrawFade)")
    plain = copy.copy(model)
    plain.collision = None
    asset.triangles = lambda objects=None: list(tris)
    imp = modelkit.imported(plain, units, asset=asset)
    # The import keeps each material's triangles in order, the materials in the file's order (the default last): so
    # its sections' triangles are ours, matched up here and checked corner by corner
    by_mat = {}
    for i, t in enumerate(tris):
        by_mat.setdefault(t.material, []).append(i)
    order = [m for m in range(len(asset.materials)) if m in by_mat] + ([None] if None in by_mat else [])
    if len(order) != len(imp.sections):
        raise ValueError(f"{where}: internal: the import's materials aren't the skeleton's")
    k = round(model.scale * units, 9)  # (a description in model units: exactly 1)
    axes = axes_matrix(model.axes)
    out = []
    for section, mat in zip(imp.sections, order):
        idx = by_mat[mat]
        if len(idx) != len(section.triangles):
            raise ValueError(f"{where}: internal: the import's triangles of {section.name} aren't the skeleton's")
        out_tris = []
        for tri, i in zip(section.triangles, idx):
            corners = []
            for (pos, st, colour, normal), owner, src in zip(tri, owners[i], tris[i].corners):
                expect = tuple(int(round(v * k)) for v in apply3(axes, src.pos))
                if expect != pos:
                    raise ValueError(f"{where}: internal: the import's corner {pos} isn't the skeleton's {expect}")
                corners.append((owner, pos, st, colour, normal))
            out_tris.append(corners)
        out.append((section, out_tris))
    return out, imp.textures


def _check_animation_names(animations, where):
    seen = {}
    for a in animations:
        if a.name in seen:
            raise ValueError(f"{where}: two animations are {a.name} in C ({seen[a.name]!r} and {a.source!r}): give one "
                             "a name of its own (Anim(name=...))")
        seen[a.name] = a.source


def _sample_skin(asset, anim, spec, order, joints, ibm, centre, rigid, limbs, k, axes, axes_t, to_model, where):
    """A glTF animation sampled at the game's frames: each frame's root place and limbs' turns"""
    modelio = _modelio()
    nodes = asset.nodes
    name = spec.name or c_pascal(anim.name)
    what = f"{where}: the animation {anim.name}"
    if not re.fullmatch(r"[A-Za-z0-9]+", str(name)):
        raise ValueError(f"{what} is named {name!r} in C: a name there is letters and digits (<prefix><Name>Anim), "
                         "as WaveHand")
    jset = set(joints)
    root = order[0]
    by_node = {}
    for ch in anim.channels:
        if ch.path == "weights":
            raise ValueError(f"{what} changes the morph targets of {nodes[ch.node].name}: the game has none (faces "
                             "change by texture or limb swaps)")
        if not ch.times:
            continue
        if ch.node in rigid:
            raise ValueError(f"{what} moves the object {nodes[ch.node].name} on its own: only the armature's bones are "
                             "animated (a part that moves is a bone's)")
        by_node.setdefault(ch.node, {})[ch.path] = ch
        if ch.node in jset and ch.node != root and ch.path in ("translation", "scale"):
            rest = _rest(nodes[ch.node])[ch.path]
            values = [_sample(ch, t) for t in ch.times]
            off = max(max(abs(v[i] - rest[i]) for i in range(3)) for v in values)
            limit = (MOVE_TOLERANCE / k) if ch.path == "translation" else SCALE_TOLERANCE
            if off > limit:
                verb = "moves" if ch.path == "translation" else "scales"
                raise ValueError(f"{what} {verb} the bone {nodes[ch.node].name} (its {ch.path}, by up to {off:g}): "
                                 "the game's limbs only turn, and only the root moves")
    duration = max([ch.times[-1] for chs in by_node.values() for ch in chs.values()] or [0.0])
    count = _frames(duration, spec.loop)
    frames = []
    prev = [None] * len(order)
    for f in range(count):
        t = min(f / FPS, duration)
        world = {}

        def local(n):
            node = nodes[n]
            if node.matrix is not None:
                return node.matrix
            trs = _rest(node)
            for path, ch in by_node.get(n, {}).items():
                trs[path] = _sample(ch, t)
            return modelio.trs_matrix(trs["translation"], trs["rotation"], trs["scale"])

        def world_of(n):
            if n not in world:
                p = nodes[n].parent
                world[n] = local(n) if p is None else modelio.mat_mul(world_of(p), local(n))
            return world[n]

        moved = {}
        for n in order:
            d = modelio.mat_mul(world_of(n), ibm[n])
            scales = column_scales(d)
            if any(abs(s - 1.0) > SCALE_TOLERANCE for s in scales):
                raise ValueError(f"{what}, {t:.2f} s: the bone {nodes[n].name} is scaled ({', '.join(f'{s:.3f}' for s in scales)}"
                                 "): the game's limbs only turn (apply the armature's scale in Blender: Ctrl+A)")
            r = [[d[row][c] / scales[c] for c in range(3)] for row in range(3)]
            moved[n] = (r, modelio.mat_point(d, centre[n]))
        turns = []
        r_root, at_root = moved[root]
        root_place = to_model(at_root)
        for i, n in enumerate(order):
            r, at = moved[n]
            if i == 0:
                rel = r
            else:
                p = order[limbs[i].parent]
                rp, at_p = moved[p]
                rel = mul3(transpose3(rp), r)
                # Where it is from its parent, in its parent's frame: always its joint's place (only turns)
                off = apply3(transpose3(rp), modelio.sub(at, at_p))
                want = modelio.sub(centre[n], centre[p])
                stray = max(abs(off[c] - want[c]) for c in range(3)) * k
                if stray > MOVE_TOLERANCE:
                    raise ValueError(f"{what}, {t:.2f} s: the bone {nodes[n].name} moves from its parent "
                                     f"{nodes[p].name} (by {stray:.1f} model units): the game's limbs only turn, and "
                                     "only the root moves")
            game = mul3(mul3(axes, rel), axes_t)
            angles = zyx_angles(game, prev[i])
            prev[i] = angles
            turns.append(tuple(binang(a) for a in angles))
        frames.append((tuple(int(round(v)) for v in root_place), turns))
    return Animation(name, spec.loop, frames, anim.name)


# ---------------------------------------------------------------------------------------------------------------------
# From a Rig


def _part_triangles(part):
    """A modelkit part as triangles: [(colour, [(three points, three unit normals)])]"""
    modelkit = _modelkit()
    if len(part) == 3 and part[0] in ("smooth", "flat"):
        kind, colour, geo = part
    else:
        kind, colour, geo = "flat", part[0], part[1]
    out = []
    if kind == "smooth":
        # (Its own triangles' averaged, or those it carries: a piece of a painted mesh, modelkit.paint)
        normals = geo.unit_normals()
        for a, b, c in geo.tris:
            out.append(((geo.verts[a], geo.verts[b], geo.verts[c]), (normals[a], normals[b], normals[c])))
    else:
        for face in geo:
            n = tuple(modelkit.face_normal_f(face))
            for i in range(1, len(face) - 1):
                out.append(((face[0], face[i], face[i + 1]), (n, n, n)))
    return colour, out


def from_rig(model, units, look=None):
    """A Model whose skeleton is a Rig: its limbs' parts and keyed animations as a Skeleton (with the rig's looks,
    `look`'s parts: its first's when None)"""
    modelkit = _modelkit()
    rig = model.skeleton
    where = f"tools/models/{model.name}.py (its rig)"
    if look is not None and (rig.looks is None or look not in rig.looks):
        raise ValueError(f"{where}: it has no look {look!r}" + (f" (its looks: {', '.join(rig.looks)})" if rig.looks
                                                                 else " (it has no looks)"))
    first = look is None or rig.looks is None or look == next(iter(rig.looks))
    errors = rig.errors()
    if errors:
        raise ValueError(f"{where}: " + "; ".join(errors))
    k = round(model.scale * units, 9)  # (a description in model units: exactly 1)
    axes = axes_matrix(model.axes)

    def to_model(p):
        q = apply3(axes, p)
        return (q[0] * k, q[1] * k, q[2] * k)

    parent_of = {limb[0]: limb[1] for limb in rig.limbs}
    root = next(limb[0] for limb in rig.limbs if limb[1] is None)
    names = _pre_order([limb[0] for limb in rig.limbs], parent_of, root)
    index = {n: i for i, n in enumerate(names)}
    defs = {limb[0]: limb for limb in rig.limbs}
    limbs = [Limb(n, index[parent_of[n]] if parent_of[n] is not None else None, to_model(defs[n][2])) for n in names]
    _check_limbs(limbs, where)
    by_colour = {}
    runs = {}
    for n in names:
        for part in (defs[n][3] if first else rig.look_parts.get(n, {}).get(look, [])):
            # A glow (Unlit(...)): a material of its own, unlit, whatever the light
            glow = len(part) == 2 and part[0] == "unlit"
            if glow:
                part = part[1]
            colour, tris = _part_triangles(part)
            colour = tuple(int(c) for c in colour) + (255,) * (4 - len(colour))
            if colour[3] != 255:
                raise ValueError(f"{where}: the limb {n} has a see-through colour {colour}: a skeleton is drawn with the "
                                 "solid faces")
            key = (colour, glow)
            section = by_colour.get(key)
            if section is None:
                section = by_colour[key] = (modelkit.Section(
                    f"colour {colour[0]} {colour[1]} {colour[2]}" + (", a glow" if glow else ""), None, colour,
                    not glow, "OPAQUE", False, "bilerp", ("wrap", "wrap"), []), [])
            si = list(by_colour).index(key)
            limb_runs = runs.setdefault(index[n], [])
            if not limb_runs or limb_runs[-1][0] != si:
                limb_runs.append((si, []))
            for pts, normals in tris:
                corners = []
                for p, nrm in zip(pts, normals):
                    pos = tuple(int(round(v)) for v in to_model(p))
                    if any(not S16[0] <= v <= S16[1] for v in pos):
                        raise ValueError(f"{where}: the limb {n} has a point {tuple(p)} past a vertex's s16 in model "
                                         "units")
                    corners.append((index[n], pos, (0, 0), None, apply3(axes, nrm)))
                section[1].append(corners)
                limb_runs[-1][1].append(corners)
    # Only the sections with faces, numbered again (a limb's runs by their new numbers)
    keep = [i for i, s in enumerate(by_colour.values()) if s[1]]
    renumber = {old: new for new, old in enumerate(keep)}
    sections = [s for s in by_colour.values() if s[1]]
    runs = {limb: [(renumber[si], tris) for si, tris in rs if tris] for limb, rs in runs.items()}
    if not sections:
        raise ValueError(f"{where}: nothing to draw: no limb has a part" + (f" in its look {look!r}" if look else ""))
    animations = []
    for name, keys, loop in rig.animations:
        animations.append(_sample_rig(name, keys, loop, names, limbs, k, axes, to_model))
    if not animations:
        animations.append(_sample_rig("Pose", [Key(0.0)], True, names, limbs, k, axes, to_model))
    _check_animation_names(animations, where)
    head = index.get(rig.head) if rig.head is not None else index.get("head")
    # Its feet in model units, from each limb's joint (as its parts are drawn round it)
    feet = [(index[limb], tuple(v * k for v in apply3(axes, p))) for limb, p in rig.feet_points]
    points = [(name, index[limb], tuple(v * k for v in apply3(axes, p))) for name, limb, p in rig.named_points]
    return Skeleton(limbs, sections, [], animations, head, "a rig in Python", rig.fade, runs, feet, rig.colours_only,
                    points)


def _sample_rig(name, keys, loop, names, limbs, k, axes, to_model):
    duration = keys[-1].t if keys else 0.0
    count = _frames(duration, loop)
    axes_t = transpose3(axes)
    rest_root = limbs[0].rest

    def channel(values, t):
        """(time, value) keys of one limb (or the root's move), eased between, held before the first and after the
        last"""
        if not values:
            return None
        if t <= values[0][0]:
            return values[0][1]
        if t >= values[-1][0]:
            return values[-1][1]
        for (t0, v0), (t1, v1) in zip(values, values[1:]):
            if t0 <= t <= t1:
                s = ease((t - t0) / (t1 - t0)) if t1 > t0 else 1.0
                return tuple(v0[i] + (v1[i] - v0[i]) * s for i in range(3))
        return values[-1][1]

    turns_of = {n: [(key.t, tuple(float(v) for v in key.pose[n])) for key in keys if n in key.pose] for n in names}
    moves = [(key.t, tuple(float(v) for v in key.move)) for key in keys if key.move is not None]
    frames = []
    for f in range(count):
        t = min(f / FPS, duration)
        move = channel(moves, t) or (0.0, 0.0, 0.0)
        place = tuple(rest_root[i] + to_model(move)[i] for i in range(3))
        turns = []
        for n in names:
            deg = channel(turns_of[n], t) or (0.0, 0.0, 0.0)
            if axes != axes_matrix("y_up"):
                r = mul3(mul3(axes, zyx_matrix(*(math.radians(v) for v in deg))), axes_t)
                turns.append(tuple(binang(a) for a in zyx_angles(r)))
            else:
                turns.append(tuple(binang(math.radians(v)) for v in deg))
        frames.append((tuple(int(round(v)) for v in place), turns))
    return Animation(c_pascal(name), loop, frames, name)


def build(model, units=None, look=None):
    """A Model with a skeleton (a Skin or a Rig) as a Skeleton (a rig with looks: `look`'s, its first's when None);
    ValueError naming what the game can't do"""
    modelkit = _modelkit()
    units = units or model.model_units()
    if isinstance(model.skeleton, Rig):
        return from_rig(model, units, look)
    if look is not None:
        raise ValueError(f"tools/models/{model.name}.py: a Skin has no looks (a rig's: Rig(looks=...))")
    return from_skin(model, units)


def looks_of(model):
    """A rig's looks: [(look, the object of the mod's own its limbs' lists are in, its Skeleton)], or [] for a
    skeleton with one look (its own)"""
    rig = model.skeleton
    if not isinstance(rig, Rig) or rig.looks is None:
        return []
    return [(look, obj, build(model, look=look)) for look, obj in rig.looks.items()]


def looks_layout(skels):
    """The limbs with a display list in any of a skeleton's looks (each limb's matrix its place among them in draw
    order, the same in every look), as layout's: (with_dl, matrix_of)"""
    with_dl = set()
    for skel in skels:
        with_dl |= set(layout(skel)[1])
    with_dl = sorted(with_dl)
    return with_dl, {limb: i for i, limb in enumerate(with_dl)}


# ---------------------------------------------------------------------------------------------------------------------
# The C


def _limb_values(skel):
    """Each limb's joint place (from its parent; the root's own place), as whole model units"""
    out = []
    for limb in skel.limbs:
        here = tuple(int(round(v)) for v in limb.rest)
        if limb.parent is None:
            out.append(here)
        else:
            there = tuple(int(round(v)) for v in skel.limbs[limb.parent].rest)
            out.append(tuple(here[i] - there[i] for i in range(3)))
    return out


def frame_data(anim, limb_count):
    """An animation's frame data and joint indices as SkelAnime_GetFrameData reads them: (values, [(x, y, z) index],
    staticIndexMax). Each channel (the root's place x, y, z, then each limb's turn) that's the same in every frame is
    one value of the static part, shared with every channel of that value; one that changes is a run of a value a
    frame after it, its index the run's start (read at index + frame)"""
    n = len(anim.frames)
    channels = []
    for c in range(3):
        channels.append([f[0][c] for f in anim.frames])
    for limb in range(limb_count):
        for c in range(3):
            channels.append([f[1][limb][c] for f in anim.frames])
    statics, static_at, dynamic = [], {}, []
    for values in channels:
        if all(v == values[0] for v in values):
            if values[0] not in static_at:
                static_at[values[0]] = len(statics)
                statics.append(values[0])
    for values in channels:
        if not all(v == values[0] for v in values):
            dynamic.append(values)
    static_max = len(statics)
    data = list(statics)
    indices, at = [], static_max
    flat = []
    for values in channels:
        if all(v == values[0] for v in values):
            flat.append(static_at[values[0]])
        else:
            flat.append(at)
            data += values
            at += n
    for i in range(0, len(flat), 3):
        indices.append(tuple(flat[i:i + 3]))
    for v in data:
        if not S16[0] <= v <= S16[1]:
            raise ValueError(f"the animation {anim.name}: a value {v} past s16 (the root's place too far from the "
                             "model's origin)")
    if flat and max(flat) > JOINT_INDEX_MAX:
        raise ValueError(f"the animation {anim.name}: {len(data)} values, past what a JointIndex reaches (65535): "
                         "shorten it, or split it")
    if n > S16[1]:
        raise ValueError(f"the animation {anim.name}: {n} frames, past an s16")
    return data, indices, static_max


def _vertex(corner, lit):
    owner, pos, st, colour, normal = corner
    if lit:
        c = tuple(max(-127, min(127, int(round(127 * v)))) & 0xFF for v in normal) + (255,)
    elif colour is not None:
        c = colour
    else:
        c = (255, 255, 255, 255)
    return owner, tuple(pos) + tuple(st) + tuple(c)


class _Emit:
    """The vertices of every limb's display list (one Vtx array) and the display lists' lines"""

    def __init__(self, skel, prefix):
        self.skel, self.prefix = skel, prefix
        self.vtx = []
        self.places = [tuple(int(round(v)) for v in limb.rest) for limb in skel.limbs]

    def local(self, owner, v):
        """A vertex (x, y, z, s, t, r, g, b, a) in its limb's frame: its place less its joint's"""
        at = self.places[owner]
        out = (v[0] - at[0], v[1] - at[1], v[2] - at[2]) + tuple(v[3:])
        if any(not S16[0] <= x <= S16[1] for x in out[:3]):
            raise ValueError(f"a vertex {v[:3]} is past s16 from its limb {self.skel.limbs[owner].name}")
        return out

    def matrix(self, n):
        return f"    gsSPMatrix(0x{MATRIX_SEGMENT + n * MTX_SIZE:08X}, G_MTX_NOPUSH | G_MTX_LOAD | G_MTX_MODELVIEW),"

    def limb_dl(self, limb, parts, matrix_of, mat_calls, palettes):
        """A limb's display list's lines: for each material its setup (`mat_calls`' line: its display list called, or
        only its colour set), then batches of its triangles' vertices, each loaded with its own limb's matrix (the
        others' first, its own last), and the triangles"""
        lines, current = [], limb
        for si, tris, lit in parts:
            lines.append(mat_calls[si])
            batch, slots = [], {}

            def flush():
                nonlocal current
                if not batch:
                    return
                keys = list(slots)
                groups = {}
                for key in keys:
                    groups.setdefault(key[0], []).append(key)
                order = sorted((o for o in groups if o != limb), key=lambda o: matrix_of[o])
                if limb in groups:
                    order.append(limb)
                place, slot = {}, 0
                for owner in order:
                    if owner != current:
                        lines.append(self.matrix(matrix_of[owner]))
                        current = owner
                    start = len(self.vtx)
                    for key in groups[owner]:
                        self.vtx.append(self.local(owner, key[1]))
                        place[key] = slot
                        slot += 1
                    lines.append(f"    gsSPVertex(&{self.prefix}Vtx[{start}], {len(groups[owner])}, "
                                 f"{slot - len(groups[owner])}),")
                ids = [tuple(place[c] for c in tri) for tri in batch]
                for i in range(0, len(ids) - 1, 2):
                    a, b = ids[i], ids[i + 1]
                    lines.append(f"    gsSP2Triangles({a[0]}, {a[1]}, {a[2]}, 0, {b[0]}, {b[1]}, {b[2]}, 0),")
                if len(ids) % 2:
                    a = ids[-1]
                    lines.append(f"    gsSP1Triangle({a[0]}, {a[1]}, {a[2]}, 0),")
                batch.clear()
                slots.clear()

            for tri in tris:
                keys = [_vertex(c, lit) for c in tri]
                new = [key for key in dict.fromkeys(keys) if key not in slots]
                if len(slots) + len(new) > BATCH:
                    flush()
                for key in dict.fromkeys(keys):
                    if key not in slots:
                        slots[key] = len(slots)
                batch.append(keys)
            flush()
            if si in palettes:
                # The palette's look-up off again: what's drawn next may not set it
                lines += ["    gsDPPipeSync(),", "    gsDPSetTextureLUT(G_TT_NONE),"]
        if current != limb:
            lines.append(self.matrix(matrix_of[limb]))
        return lines


def layout(skel):
    """{limb: its triangles by section [(section index, [triangle])]}, the limbs that have a display list (those with
    triangles, and those whose matrix another limb's vertices are loaded with), and each one's matrix (its place among
    them in draw order)"""
    owned = {}
    used = set()
    for si, (section, tris) in enumerate(skel.sections):
        for tri in tris:
            owners = [c[0] for c in tri]
            # A triangle is drawn by the limb most of its corners are on (the later one in draw order on a tie: a
            # child's, which loads its parent's vertices)
            best = max(set(owners), key=lambda o: (owners.count(o), o))
            owned.setdefault(best, {}).setdefault(si, []).append(tri)
            used |= set(owners)
    with_dl = sorted(set(owned) | used)
    matrix_of = {limb: i for i, limb in enumerate(with_dl)}
    return owned, with_dl, matrix_of


def _geometry_c(skel, prefix, storage, union=None):
    """A skeleton's textures, materials, vertices and limbs' display lists as C: (its pieces, {limb: its display list's
    name}, its sizes). `union`: (with_dl, matrix_of) of all of a rig's looks (looks_layout), the limbs' matrices the
    same in each look"""
    modelkit = _modelkit()
    import texkit  # noqa: E402

    out, sizes = [], {}
    tex_names, palettes = {}, set()
    for n, tex in enumerate(skel.textures):
        tex_names[tex.key] = (f"{prefix}Tex{n}", f"{prefix}Pal{n}")
        img = tex.image
        out.append(texkit.emit_bytes(f"{prefix}Tex{n}", tex.data, storage, f"{img.name}: {img.width}x{img.height}, "
                                     f"{tex.format}"))
        sizes["textures"] = sizes.get("textures", 0) + len(tex.data) + len(tex.palette or b"")
        if tex.palette:
            out.append(texkit.emit_bytes(f"{prefix}Pal{n}", tex.palette, storage,
                                         f"{img.name}'s palette: {len(tex.palette) // 2} colours, RGBA16"))
    # Each material's setup, a display list of its own that each limb drawing it calls (only its colour, set where its
    # part begins, when the surface is the actor's setup's: colours_only)
    mat_calls, mat_lines = [], []
    for si, (section, tris) in enumerate(skel.sections):
        name = f"{prefix}Mat{si}"
        if skel.colours_only:
            c = section.colour
            mat_calls.append(f"    gsDPSetPrimColor(0, 0, {c[0]}, {c[1]}, {c[2]}, {c[3]}),")
            continue
        mat_calls.append(f"    gsSPDisplayList({name}),")
        tex_lines = []
        if section.texture is not None:
            tex_lines = modelkit._texture_lines(section.texture, *tex_names[section.texture.key], section.wrap,
                                                section.filter)
            if section.texture.palette:
                palettes.add(si)
        lines = modelkit._section_setup(section, section.lit, tex_lines)
        if skel.fade:
            lines = fade_setup(lines, bool(tex_lines))
        about = (f"{section.name}: " + ("lit" if section.lit else "unlit") +
                 (", see-through as the whole skeleton fades (its alpha the environment colour's)" if skel.fade else
                  {"OPAQUE": "", "MASK": ", cut out", "BLEND": ", see-through"}[section.alpha]) +
                 (", both sides" if section.double_sided else "") +
                 (f", {section.texture.format} {section.texture.image.width}x{section.texture.image.height}"
                  if section.texture else ""))
        mat_lines.append(f"// The material {about}\n{storage}Gfx {name}[] = {{\n" +
                         "\n".join(lines + ["    gsSPEndDisplayList(),"]) + "\n};\n")
    sizes["materials"] = sum(m.count("\n    gs") * 8 for m in mat_lines)
    owned, with_dl, matrix_of = layout(skel)
    if union is not None:
        # (This look's limbs with a list, each at its matrix among every look's)
        with_dl = [limb for limb in union[0] if limb in set(with_dl)]
        matrix_of = union[1]
    emit = _Emit(skel, prefix)
    dl_entries, dl_names, shared = [], {}, {}
    for limb in with_dl:
        if (skel.fade or skel.colours_only) and skel.runs is not None:
            # See-through (or drawn so as a silhouette by its actor): its parts in the order given (the later drawn over
            # the earlier)
            parts = [(si, tris, skel.sections[si][0].lit) for si, tris in skel.runs.get(limb, [])]
        else:
            parts = [(si, tris, skel.sections[si][0].lit) for si, tris in sorted(owned.get(limb, {}).items())]
        start = len(emit.vtx)
        lines = emit.limb_dl(limb, parts, matrix_of, mat_calls, palettes)
        # A limb whose list is another's in its own frame (the same vertices and lines, no other limb's matrix loaded:
        # an arm and its twin) shares that list: the game loads each limb's own matrix before it
        key = None
        if not any("gsSPMatrix" in line for line in lines):
            key = (tuple(emit.vtx[start:]), tuple(_rebased(line, prefix, start) for line in lines))
            if key in shared:
                del emit.vtx[start:]
                entry = shared[key]
                entry[3].append(skel.limbs[limb].name)
                dl_names[limb] = entry[0]
                continue
        name = f"{prefix}{c_pascal(skel.limbs[limb].word)}DL"
        dl_names[limb] = name
        tri_count = sum(len(t) for _, t, _ in parts)
        entry = [name, f"// The limb {skel.limbs[limb].name}: {tri_count} triangles, its matrix the "
                       f"{_nth(matrix_of[limb])} at segment 0x0D", lines, []]
        dl_entries.append(entry)
        if key is not None:
            shared[key] = entry
    dl_text = []
    for name, about, lines, twins in dl_entries:
        if twins:
            about += f" (and the limb{'s' if len(twins) > 1 else ''} {', '.join(twins)}: the same faces in "
            about += "its own frame, at its own matrix)" if len(twins) == 1 else "their own frames, at their own matrices)"
        dl_text.append(f"{about}\n{storage}Gfx {name}[] = {{\n" + "\n".join(lines + ["    gsSPEndDisplayList(),"]) +
                       "\n};\n")
    sizes["display lists"] = sum(t.count("\n    gs") * 8 for t in dl_text)
    out.append(f"{storage}Vtx {prefix}Vtx[] = {{\n" + "\n".join(
        "    VTX({}, {}, {}, {}, {}, {}, {}, {}, {}),".format(*v) for v in emit.vtx) + "\n};\n")
    sizes["vertices"] = 16 * len(emit.vtx)
    out += mat_lines + dl_text
    return out, dl_names, sizes


def look_c(skel, prefix, union, storage=""):
    """One look of a rig with looks (looks_of) as C for its object of the mod's own (global: `prefix` the object's,
    gMod<Object>): its materials, vertices and each limb's display list, <prefix><Limb>DL, which the skeleton's look
    table in the actor's overlay names (skeleton_c's `looks`). `union`: looks_layout's of all its looks. Returns (the
    C, [(C type, name)] of its display lists, its sizes)"""
    out, dl_names, sizes = _geometry_c(skel, prefix, storage, union)
    names = [("Gfx", name) for name in dict.fromkeys(dl_names[limb] for limb in sorted(dl_names))]
    return "\n".join(out), names, sizes


def look_dl_names(skel, prefix, union):
    """{limb: its display list's name} of a look (look_c's), without its C"""
    return _geometry_c(skel, prefix, "", union)[1]


def skeleton_c(skel, prefix, storage="static ", looks=None):
    """The skeleton and its animations as C (an actor's .inc.c with `storage` "static ", an object's file with ""):
    (the C, [(C type, name) of what an actor uses], its sizes {what: bytes}). With `looks` (a rig with looks:
    [(look, its object's prefix gMod<Object>, its Skeleton)]), its limbs' display lists are each look's, in its object
    (look_c), and here only a list that draws nothing on each limb and the looks' table, <prefix>LookDLs[look][limb]:
    the skeleton kit's ModLook_DrawLimbs swaps them in as it draws"""
    names = []
    if looks:
        union = looks_layout([ls for _, _, ls in looks])
        with_dl = union[0]
        dl_names = {limb: f"{prefix}LimbDL" for limb in with_dl}
        out = [f"// What each limb draws when no look's lists are swapped in: nothing (a look's own are in its object)\n"
               f"{storage}Gfx {prefix}LimbDL[] = {{\n    gsSPEndDisplayList(),\n}};\n"]
        sizes = {"display lists": 8}
        tables, externs = [], []
        for look, obj_prefix, ls in looks:
            names_of = look_dl_names(ls, obj_prefix, union)
            for name in dict.fromkeys(names_of[limb] for limb in sorted(names_of)):
                externs.append(f"extern Gfx {name}[];")
            row = ["NULL"] + [names_of.get(i, "NULL") for i in range(len(skel.limbs))]
            tables.append(f"    // {look}\n    {{ " + ", ".join(row) + " },")
        out.append("// Each look's limbs' display lists, in its object of the mod's own (at segment 6)\n" +
                   "\n".join(dict.fromkeys(externs)) + "\n")
        out.append(f"// The looks' display lists by limb, as a limb callback numbers them (the root's place first: "
                   f"none)\n{storage}Gfx* {prefix}LookDLs[{len(looks)}][{len(skel.limbs) + 1}] = {{\n" +
                   "\n".join(tables) + "\n};\n")
        sizes["looks"] = 4 * len(looks) * (len(skel.limbs) + 1)
        names.append(("Gfx*", f"{prefix}LookDLs"))
    else:
        out, dl_names, sizes = _geometry_c(skel, prefix, storage)
        with_dl = layout(skel)[1]
    # The limbs, in draw order, and the skeleton
    places = _limb_values(skel)
    limb_names = []
    limb_lines = []
    for i, limb in enumerate(skel.limbs):
        name = f"{prefix}{c_pascal(limb.word)}Limb"
        limb_names.append(name)
        child = limb.children[0] if limb.children else 0xFF
        sibling = 0xFF
        if limb.parent is not None:
            mates = skel.limbs[limb.parent].children
            at = mates.index(i)
            sibling = mates[at + 1] if at + 1 < len(mates) else 0xFF
        if any(not S16[0] <= v <= S16[1] for v in places[i]):
            raise ValueError(f"the limb {limb.name}'s joint is {places[i]} model units from its parent's, past s16")
        x, y, z = places[i]
        limb_lines.append(f"{storage}StandardLimb {name} = {{ {{ {x}, {y}, {z} }}, "
                          f"{'LIMB_DONE' if child == 0xFF else f'{child:d}'}, "
                          f"{'LIMB_DONE' if sibling == 0xFF else f'{sibling:d}'}, {dl_names.get(i, 'NULL')} }};"
                          f" // {i}: {limb.name}" + (f", from {skel.limbs[limb.parent].name}" if limb.parent is not None
                                                      else ", the root"))
    out.append("// The limbs, in draw order (each, its children, then its next sibling): its joint's place from its "
               "parent's\n// (model units), its first child, its next sibling, its display list\n" +
               "\n".join(limb_lines) + "\n")
    out.append(f"{storage}void* {prefix}Limbs[] = {{\n" + "\n".join(f"    &{n}," for n in limb_names) + "\n};\n")
    out.append(f"// {len(skel.limbs)} limbs, {len(with_dl)} with a display list (each a matrix at segment 0x0D)\n"
               f"{storage}FlexSkeletonHeader {prefix}Skel = {{ {{ {prefix}Limbs, {len(skel.limbs)} }}, "
               f"{len(with_dl)} }};\n")
    sizes["limbs"] = 12 * len(skel.limbs) + 4 * len(skel.limbs) + 12
    names.append(("FlexSkeletonHeader", f"{prefix}Skel"))
    # The animations
    for anim in skel.animations:
        data, indices, static_max = frame_data(anim, len(skel.limbs))
        base = f"{prefix}{anim.name}Anim"
        rows = [", ".join(str(v) for v in data[i:i + 16]) for i in range(0, len(data), 16)]
        out.append(f"// The animation {anim.source or anim.name}: {len(anim.frames)} frames"
                   + (", looping" if anim.loop else ", once") +
                   f"; {static_max} values that don't change, {len(data) - static_max} that do ({len(data)} in all)\n"
                   f"{storage}s16 {base}FrameData[] = {{\n    " + ",\n    ".join(rows) + ",\n};\n" +
                   f"{storage}JointIndex {base}JointIndices[] = {{\n" +
                   "\n".join(f"    {{ {x}, {y}, {z} }}," for x, y, z in indices) + "\n};\n" +
                   f"{storage}AnimationHeader {base} = {{ {{ {len(anim.frames)} }}, {base}FrameData, "
                   f"{base}JointIndices, {static_max} }};\n")
        sizes[f"animation {anim.name}"] = 2 * len(data) + 6 * len(indices) + 16
        names.append(("AnimationHeader", base))
    if skel.points:
        rows = []
        for name, limb, p in skel.points:
            pos = tuple(int(round(v)) for v in p)
            if any(not S16[0] <= v <= S16[1] for v in pos):
                raise ValueError(f"the point {name} is {pos} model units from its limb's joint, past s16")
            rows.append(f"    {{ {limb + 1}, {{ {pos[0]}, {pos[1]}, {pos[2]} }} }}, // {name}, on {skel.limbs[limb].name}")
        out.append("// The points its actor reads (Rig.point), as its header numbers them: each its limb (from 1) and its "
                   "place in\n// the limb's own frame (model units), for the skeleton kit's ModSkel_Points and "
                   f"ModSkel_PointsNow\n{storage}ModSkelPoint {prefix}Points[] = {{\n" + "\n".join(rows) + "\n};\n")
        sizes["points"] = 8 * len(skel.points)
        names.append(("ModSkelPoint", f"{prefix}Points"))
    return "\n".join(out), names, sizes


def fade_setup(lines, textured):
    """A material's setup lines (modelkit's) made see-through for a skeleton that fades as a whole: the see-through
    surface, its alpha the environment colour's (times the texture's) for ModSkel_DrawFade to set"""
    out = []
    for line in lines:
        if line.startswith("    gsDPSetRenderMode("):
            line = "    gsDPSetRenderMode(G_RM_FOG_SHADE_A, G_RM_AA_ZB_XLU_SURF2),"
        elif line.startswith("    gsDPSetCombineLERP("):
            line = ("    gsDPSetCombineLERP(TEXEL0, 0, SHADE, 0, TEXEL0, 0, ENVIRONMENT, 0, COMBINED, 0, PRIMITIVE, 0, "
                    "0, 0, 0, COMBINED)," if textured else
                    "    gsDPSetCombineLERP(PRIMITIVE, 0, SHADE, 0, 0, 0, 0, ENVIRONMENT, 0, 0, 0, COMBINED, 0, 0, 0, "
                    "COMBINED),")
        out.append(line)
    return out


def _rebased(line, prefix, start):
    """A display list's line with its vertices' place in the array counted from `start` (to see two lists alike)"""
    m = re.match(rf"^    gsSPVertex\(&{prefix}Vtx\[(\d+)\], (.*)$", line)
    if m:
        return f"    gsSPVertex(&{prefix}Vtx[{int(m.group(1)) - start}], {m.group(2)}"
    return line


def _nth(n):
    return f"{n + 1}{'th' if 10 <= (n + 1) % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get((n + 1) % 10, 'th')}"


def limb_enum(skel, pfx, type_name):
    """The limbs' numbers as the joint tables and a limb callback have them: C lines"""
    out = ["// Its limbs, as its joint tables and a limb callback number them (the first, _LIMB_NONE, is the root's "
           "place;", "// _LIMB_MAX the tables' length)", f"typedef enum {type_name} {{", f"    /* 0x00 */ {pfx}_LIMB_NONE,"]
    for i, limb in enumerate(skel.limbs):
        out.append(f"    /* 0x{i + 1:02X} */ {pfx}_LIMB_{limb.word},")
    out += [f"    /* 0x{len(skel.limbs) + 1:02X} */ {pfx}_LIMB_MAX", f"}} {type_name};"]
    if skel.head is not None:
        out += ["", "// Its head: the limb a callback turns toward Link (tools/kit.py new-actor --skeleton's)",
                f"#define {pfx}_HEAD {pfx}_LIMB_{skel.limbs[skel.head].word}"]
    if getattr(skel, "points", None):
        out += ["", "// The points its actor reads, as its .inc.c's points' table numbers them (Rig.point: ModSkel_Points, "
                "ModSkel_PointsNow)", f"typedef enum {type_name[:-4]}Point {{"]
        out += [f"    /* {i:2d} */ {pfx}_PT_{name.upper()}, // on {skel.limbs[limb].name}"
                for i, (name, limb, _) in enumerate(skel.points)]
        out += [f"    /* {len(skel.points):2d} */ {pfx}_PT_MAX", f"}} {type_name[:-4]}Point;"]
    return out


def summary(skel, sizes=None):
    """A line saying what the skeleton is"""
    anims = ", ".join(f"{a.name} ({len(a.frames)} frames, {'loops' if a.loop else 'once'})" for a in skel.animations)
    total = f", {sum(sizes.values())} bytes" if sizes else ""
    return (f"Its skeleton, from {skel.source}: {len(skel.limbs)} limbs, {skel.triangle_count()} triangles in "
            f"{len(skel.sections)} material(s), {len(skel.textures)} texture(s); its animations {anims}{total}.")


# ---------------------------------------------------------------------------------------------------------------------
# A rig's keys settled on the ground (moved here from the third boss's parts, tools/third_body.py): each frame's root
# put down so the limbs a key rests on stand on the ground


def _v_add(a, b):
    return tuple(a[i] + b[i] for i in range(3))


def _v_sub(a, b):
    return tuple(a[i] - b[i] for i in range(3))


def part_points(part):
    """Every point of a rig's part (animkit's Unlit, modelkit's S and F, or (colour, faces))"""
    if len(part) == 2 and part[0] == "unlit":
        part = part[1]
    if len(part) == 3 and part[0] in ("smooth", "flat"):
        geo = part[2]
        return list(geo.verts) if part[0] == "smooth" else [p for f in geo for p in f]
    return [p for f in part[1] for p in f]


def limb_places(rig, pose, move=(0.0, 0.0, 0.0)):
    """Each limb's turn and place in the world for a pose ({limb: (x, y, z) degrees}) and the root's move: {limb: (3x3
    turn, its joint's place)}, as SkelAnime_DrawFlexOpa makes them (Matrix_TranslateRotateZYX down the limbs)"""
    out = {}
    pivots = {name: pivot for name, _, pivot, _ in rig.limbs}
    for name, parent, pivot, _ in rig.limbs:
        deg = pose.get(name, (0.0, 0.0, 0.0))
        turn = zyx_matrix(*(math.radians(v) for v in deg))
        if parent is None:
            out[name] = (turn, _v_add(pivot, move))
        else:
            pt, pp = out[parent]
            here = _v_add(pp, apply3(pt, _v_sub(pivot, pivots[parent])))
            out[name] = (mul3(pt, turn), here)
    return out


_POINTS = {}


def lowest(rig, pose, on=None, move=(0.0, 0.0, 0.0)):
    """The lowest point (its height) of the limbs `on` (every limb when None) in a pose"""
    points = _POINTS.get(id(rig))
    if points is None or points[0] is not rig:
        # Each limb's points from its joint, once a rig (a few of each part's are enough: its outline)
        points = (rig, {name: [_v_sub(p, pivot) for part in parts for p in part_points(part)]
                        for name, _, pivot, parts in rig.limbs})
        _POINTS[id(rig)] = points
    places = limb_places(rig, pose, move)
    low = None
    for name, local in points[1].items():
        if on is not None and name not in on:
            continue
        turn, at = places[name]
        row = turn[1]
        y = at[1] + min(row[0] * q[0] + row[1] * q[1] + row[2] * q[2] for q in local)
        low = y if low is None or y < low else low
    return low


def at(t, pose, on=None, lift=0.0, dz=0.0):
    """A key of an animation to settle(): at t seconds, the pose, the limbs it rests on (every limb when None), how
    far above the ground their lowest point is, and how far forward the root has moved"""
    return (float(t), pose, on, float(lift), float(dz))


def _ease(t):
    return t * t * (3 - 2 * t)


def _channel(values, t):
    """animkit's own easing between a channel's keys (held before the first and after the last)"""
    if not values:
        return None
    if t <= values[0][0]:
        return values[0][1]
    if t >= values[-1][0]:
        return values[-1][1]
    for (t0, v0), (t1, v1) in zip(values, values[1:]):
        if t0 <= t <= t1:
            s = _ease((t - t0) / (t1 - t0)) if t1 > t0 else 1.0
            return tuple(v0[i] + (v1[i] - v0[i]) * s for i in range(len(v0)))
    return values[-1][1]


def settle(rig, plan, loop=False):
    """An animation's keys from a plan of at(...)s: the poses as they are, and the root's place worked out at every
    frame (a key of its own each frame, which is what the game reads: a channel that moves is a value a frame), so the
    limbs each key rests on, and between two keys the limbs either rests on, stand on the ground (its lift above it)"""
    names = [limb[0] for limb in rig.limbs]
    duration = plan[-1][0]
    frames = max(1, int(round(duration * FPS)) if loop else int(round(duration * FPS)) + 1)
    keys = [Key(t, pose) for t, pose, _, _, _ in plan]
    turns = {n: [(t, tuple(float(v) for v in pose[n])) for t, pose, _, _, _ in plan if n in pose] for n in names}
    lifts = [(t, (lift, dz)) for t, _, _, lift, dz in plan]
    for f in range(frames):
        t = min(f / FPS, duration)
        pose = {n: _channel(turns[n], t) or (0.0, 0.0, 0.0) for n in names}
        lift, dz = _channel(lifts, t)
        # What it rests on: the key's at a key, both neighbours' between two
        on = set()
        whole = False
        exact = [key[2] for key in plan if abs(key[0] - t) < 1e-9]
        if exact:
            sets = exact[-1:]
        else:
            k = max(i for i, key in enumerate(plan) if key[0] <= t)
            sets = [plan[k][2], plan[min(k + 1, len(plan) - 1)][2]]
        for o in sets:
            if o is None:
                whole = True
            else:
                on |= set(o)
        low = lowest(rig, pose, None if whole else on)
        keys.append(Key(t, {}, move=(0.0, lift - low, dz)))
    keys.sort(key=lambda k: k.t)
    return keys
