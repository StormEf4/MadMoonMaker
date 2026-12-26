#!/usr/bin/env python3
"""
Generates the solid pieces' models and collision: every shape a line of src/mod_solids.def names, written to
src/overlays/actors/ovl_Obj_Mod_Solid/solid_pieces.inc.c (the kit's overlay, which runs the lines), or one shape for an
actor of its own (--shape: tools/kit.py new-actor --kind solid writes its own file and its check_generated line), or
several for one actor (--shape A,B: a look each, a spent block's and a full one's).

A shape is its model (lit, flat-shaded parts in colours: modelkit's Mesh) and its collision (modelkit.collision: the
game's CollisionHeader), built from the same faces, or the collision from a simpler hull, each collision part with a
surface preset (modelkit.SURFACES: stone, wood, plank, grass, dirt, ice, hookable, climbable, void, hot, no_horse).
Model units are world units x 10, drawn and collided at MODSOLID_SCALE (0.1, mod_solid.h): the game scales a solid
actor's collision by its scale, as its model is drawn. A part whose colour is None is drawn in the piece's own colour,
which its actor sets (a crystal lit when its flag is set): those come first in the display list. A part is flat faces,
or a painted piece kept a mesh (painted_shared: its vertices shared).

Each shape is a function in SHAPES, and has at most modelkit.MAX_POLYS (64) collision polygons, so that a piece can't
take much of the 544 the scene's solid actors share (src/mod_solid.h: ModSolid_Fits refuses a piece past them).
Every line of src/mod_solids.def must name a shape here (this fails otherwise, as the overlay's compile would).

Usage: tools/gen_solid_pieces.py [--shape Name[,Name...]] [output file]
"""

import argparse
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modelkit import (LIT_OPA, LIT_XLU, MAX_POLYS, PIECE_EXIT, Imported, Mesh, Smooth, box, collision,  # noqa: E402, F401
                      face_normal_f, fix_winding_centre, flat, gfx, imported_dl, imported_shape, no_camera, paint, prism,
                      rect, setup_dl)

MOD = Path(__file__).resolve().parent.parent
DEF = MOD / "src/mod_solids.def"
OUT = MOD / "src/overlays/actors/ovl_Obj_Mod_Solid/solid_pieces.inc.c"
LINES_MAX = 64  # A piece's number is 6 bits of the actor's params (MODSOLID_PARAMS, mod_solid.h)
DOES = ("MODSOLID_STILL", "MODSOLID_MOVE", "MODSOLID_TURN", "MODSOLID_RISE", "MODSOLID_FLOOR_SWITCH",
        "MODSOLID_HEAVY_SWITCH", "MODSOLID_CRYSTAL", "MODSOLID_FALL")

# Colours
STONE = (150, 146, 138)
STONE_DARK = (105, 102, 98)
STONE_TOP = (172, 168, 158)
WOOD = (130, 88, 52)
WOOD_DARK = (92, 60, 36)
PLANK = (150, 108, 66)
SWITCH = (70, 110, 170)
SWITCH_RING = (60, 60, 66)
HEAVY = (150, 70, 50)
FLOOR = (118, 100, 80)
THRESHOLD = (226, 206, 150)


class Shape:
    """A piece's model, [(colour or None, faces)], and its collision, [(surface preset, faces)]; see_through: drawn
    translucent, its alpha its actor's environment colour's (an actor whose every shape is: its setup LIT_XLU)"""

    def __init__(self, model, hull, see_through=False):
        self.model = model
        self.hull = hull
        self.see_through = see_through


def solid(faces, colour, surface):
    """A shape whose collision is its model's faces"""
    return Shape([(colour, faces)], [(surface, faces)])


def painted(faces, colour, layers):
    """Flat faces in `colour` with layers [(colour, outlines, view)] painted into them (modelkit.paint), as a model's
    [(colour, faces)]: a crack, a band, a mark is part of the face it's on, never a face of its own a hair over it
    (the N64's depth buffer flickers one through the other)"""
    return [(c, [[m.verts[i] for i in t] for t in m.tris]) for _, c, m in paint(flat(faces), colour, layers)]


def painted_shared(faces, colour, layers):
    """As painted, but each colour's piece kept a mesh (modelkit.Smooth, carrying the faces' own normals), so its
    vertices are shared by its triangles: a face painted with many marks costs about a third of the vertices"""
    return [(c, m) for _, c, m in paint(flat(faces), colour, layers)]


def no_bottom(faces):
    """A closed solid without its bottom (the faces lying flat at its lowest point): a piece that sits on the ground
    needs no ceiling under it, and saves the polygons"""
    low = min(p[1] for f in faces for p in f)
    return [f for f in faces if not all(abs(p[1] - low) < 1e-6 for p in f)]


# ---------------------------------------------------------------------------------------------------------------------
# The shapes (model units: world x 10)


def block():
    """A stone block, 60 a side, its bottom's middle at the origin"""
    faces = box(-300, 300, 0, 600, -300, 300)
    return Shape([(STONE, faces[:4] + faces[5:]), (STONE_TOP, [faces[4]])], [("stone", faces)])


def platform():
    """A wooden platform, 120 square and 20 thick, its top's middle at the origin: planks on a dark frame"""
    faces = box(-600, 600, -200, 0, -600, 600)
    return Shape([(WOOD_DARK, faces[:4] + faces[5:]), (WOOD, [faces[4]])], [("wood", faces)])


def crumble():
    """The platform in stone, cracked: it drops away (MODSOLID_FALL)"""
    faces = box(-600, 600, -200, 0, -600, 600)
    cracks = [[(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
              for (x0, x1), (z0, z1) in (((-450, -350), (-500, 300)), ((150, 250), (-200, 550)), ((-350, 150), (180, 260)))]
    top = painted([faces[4]], STONE, [(STONE_DARK, cracks, "top")])
    return Shape([(STONE_DARK, faces[:4] + faces[5:])] + top, [("stone", faces)])


def gate():
    """A stone gate, 120 wide and tall and 15 thick, its bottom's middle at the origin, with iron bands across it"""
    faces = box(-600, 600, 0, 1200, -75, 75)
    bands = []
    for y in (250, 900):
        band = box(-610, 610, y, y + 80, -90, 90)
        bands += band
    return Shape([(STONE, faces), (SWITCH_RING, bands)], [("stone", faces)])


def wall():
    """A stone wall panel, 120 wide and tall and 15 thick, its bottom's middle at the origin"""
    faces = box(-600, 600, 0, 1200, -75, 75)
    return Shape([(STONE, faces[:4] + faces[5:]), (STONE_TOP, [faces[4]])], [("stone", faces)])


def plank():
    """A bridge plank, 40 wide, 200 long and 6 thick, its top's middle at the origin"""
    faces = box(-200, 200, -60, 0, -1000, 1000)
    return Shape([(WOOD_DARK, faces[:4] + faces[5:]), (PLANK, [faces[4]])], [("plank", faces)])


def floor_switch(colour=SWITCH):
    """A floor switch: an eight-sided plate 25 across and 6 tall on the ground (its bottom's middle at the origin), a
    lighter boss on top"""
    plate = prism("y", 0, 60, 0, 0, 250, 8, phase=0.3927)
    boss = prism("y", 60, 75, 0, 0, 130, 8, radius1=110, phase=0.3927)
    return Shape([(SWITCH_RING, plate), (colour, no_bottom(boss))], [("stone", no_bottom(plate))])


def heavy_switch():
    """A heavy floor switch: the same plate, rust red"""
    return floor_switch(HEAVY)


def crystal():
    """A crystal switch: a crystal on a stone pedestal 30 wide and 20 tall (its bottom's middle at the origin). The
    crystal is drawn in the piece's own colour (lit when its flag is set)"""
    pedestal = box(-150, 150, 0, 200, -150, 150)
    top, low, mid = (0, 700, 0), (0, 200, 0), 450
    ring = [(150, mid, 0), (0, mid, 150), (-150, mid, 0), (0, mid, -150)]
    gem = []
    for i in range(4):
        a, b = ring[i], ring[(i + 1) % 4]
        gem += [[a, b, top], [b, a, low]]
    gem = fix_winding_centre(gem, (0, mid, 0))
    return Shape([(None, gem), (STONE, pedestal)], [("stone", no_bottom(pedestal)), ("stone", gem)])


def chamber():
    """A small stone chamber: 200 square and 140 tall inside, walls 10 thick, a doorway 50 wide and 90 tall in its
    front (+z), its floor 2 above the ground (its outer bottom's middle at the origin). Its collision is its faces: 40
    polygons"""
    w, d, h, t = 1000, 1000, 1400, 100
    door, door_h, step = 250, 900, 20
    inner = [rect("y", step, (-w + t, w - t), (-d + t, d - t), 1),                  # floor
             rect("y", step, (-door, door), (d - t, d), 1),                         # floor through the doorway
             rect("y", h, (-w + t, w - t), (-d + t, d - t), -1),                    # ceiling
             rect("z", -d + t, (-w + t, w - t), (step, h), 1),                      # back
             rect("x", -w + t, (step, h), (-d + t, d - t), 1),                      # left
             rect("x", w - t, (step, h), (-d + t, d - t), -1),                      # right
             rect("z", d - t, (-w + t, -door), (step, h), -1),                      # front, left of the door
             rect("z", d - t, (door, w - t), (step, h), -1),                        # front, right of it
             rect("z", d - t, (-door, door), (door_h, h), -1)]                      # over it
    outer = [rect("y", h + t, (-w, w), (-d, d), 1),                                 # roof
             rect("z", -d, (-w, w), (0, h + t), -1),                                # back
             rect("x", -w, (0, h + t), (-d, d), -1),                                # left
             rect("x", w, (0, h + t), (-d, d), 1),                                  # right
             rect("z", d, (-w, -door), (0, h + t), 1),                              # front, left of the door
             rect("z", d, (door, w), (0, h + t), 1),                                # right of it
             rect("z", d, (-door, door), (door_h, h + t), 1)]                       # over it
    doorway = [rect("x", -door, (0, door_h), (d - t, d), 1),                        # its sides
               rect("x", door, (0, door_h), (d - t, d), -1),
               rect("y", door_h, (-door, door), (d - t, d), -1),                    # its top
               rect("z", d, (-door, door), (0, step), 1)]                           # the step up into it
    model = [(FLOOR, inner[:2]), (STONE_DARK, inner[2:] + doorway), (STONE, outer)]
    return Shape(model, [("stone", inner + outer + doorway)])


def threshold():
    """A threshold: a flush stone pad 120 wide, 60 deep and 2 tall (its bottom's middle at the origin), its lit top a
    floor that takes Link out through the scene's exit 0x12 (modelkit.PIECE_EXIT): a walk-in loading zone, placed with
    an EXIT line of that index (MODPLACE_NEW_EXIT) beside its ADD"""
    faces = no_bottom(box(-600, 600, 0, 20, -300, 300))
    top = [f for f in faces if all(abs(p[1] - 20) < 1e-6 for p in f)]
    sides = [f for f in faces if f not in top]
    return Shape([(STONE_DARK, sides), (THRESHOLD, top)], [("stone", sides), ("stone", top, {"exit": PIECE_EXIT})])


def screen():
    """An invisible screen, 400 wide, 190 tall and 2 thick, its bottom's middle at the origin: nothing drawn; Link and
    the actors stop at it, the camera and projectiles pass (modelkit's "screen" surface). An invisible wall, never
    Link's place held by hand"""
    return Shape([], [("screen", box(-2000, 2000, 0, 1900, -10, 10))])


# Iron, darker iron and rust (the shock pieces' posts, decks and bands)
IRON = (62, 60, 66)
IRON_DARK = (34, 32, 38)
RUST = (100, 50, 32)


# The kit's ice (ovl_Obj_Mod_Ice): pale blue, its shards whiter, drawn see-through (its actor's alpha: LIT_XLU)
ICE = (168, 214, 236)
ICE_SHARD = (222, 242, 252)


def _wobble(seed, k):
    """A steady pseudo-random number in [0, 1) for the k-th point of shape `seed` (the same every run)"""
    return (math.sin(seed * 12.9898 + k * 78.233) * 43758.5453) % 1.0


def _ice_body(half_w, height, half_d, strips, seed, ridges=0.0):
    """A block of ice on the ground, its bottom's middle at the origin: `strips` facets along x, front and back leaning
    in or bulging out a little at each, its top a jagged line (a facet's height 0.78 to 1 of `height`), and with
    `ridges` its front and back ridged up and down (a frozen fall's runs). No bottom: it stands on the ground. Its
    triangles wound out from its middle"""
    xs = [-half_w + 2.0 * half_w * k / strips for k in range(strips + 1)]
    tops = [height * (0.78 + 0.22 * _wobble(seed, k)) for k in range(strips + 1)]
    out_b = [half_d * (1.0 + 0.10 * _wobble(seed + 1, k) + ridges * (k % 2)) for k in range(strips + 1)]
    out_t = [half_d * (0.82 + 0.12 * _wobble(seed + 2, k) + ridges * (k % 2)) for k in range(strips + 1)]
    tris = []
    for sign in (1, -1):
        for k in range(strips):
            a, b = (xs[k], 0, sign * out_b[k]), (xs[k + 1], 0, sign * out_b[k + 1])
            c, d = (xs[k + 1], tops[k + 1], sign * out_t[k + 1]), (xs[k], tops[k], sign * out_t[k])
            tris += [[a, b, c], [a, c, d]]
    for k in range(strips):
        f0, f1 = (xs[k], tops[k], out_t[k]), (xs[k + 1], tops[k + 1], out_t[k + 1])
        b0, b1 = (xs[k], tops[k], -out_t[k]), (xs[k + 1], tops[k + 1], -out_t[k + 1])
        tris += [[f0, f1, b1], [f0, b1, b0]]
    for k in (0, strips):
        fb, bb = (xs[k], 0, out_b[k]), (xs[k], 0, -out_b[k])
        ft, bt = (xs[k], tops[k], out_t[k]), (xs[k], tops[k], -out_t[k])
        tris += [[fb, bb, bt], [fb, bt, ft]]
    return fix_winding_centre(tris, (0, height * 0.4, 0)), xs, tops


def _ice_shards(spots, seed):
    """Shards of ice standing up out of a block's top: (x, y, z, length, lean in degrees) each, a three-sided point
    from a base sunk into the block"""
    tris = []
    for k, (x, y, z, length, lean) in enumerate(spots):
        r = length * 0.26
        a0 = 2 * math.pi * _wobble(seed, k)
        base = [(x + r * math.cos(a0 + 2 * math.pi * i / 3), y - r, z + r * math.sin(a0 + 2 * math.pi * i / 3))
                for i in range(3)]
        tip = (x + length * math.sin(math.radians(lean)), y + length * math.cos(math.radians(lean)), z)
        tris += fix_winding_centre([[base[i], base[(i + 1) % 3], tip] for i in range(3)], (x, y, z))
    return tris


def _ice(half_w, height, half_d, strips, seed, shards, ridges=0.0):
    """A block of ice (_ice_body) with `shards` [(x along it 0-1, length, lean)] on its top, and one box round it as
    its collision (12 polygons), the ice surface. Drawn see-through"""
    body, xs, tops = _ice_body(half_w, height, half_d, strips, seed, ridges)
    spots = []
    for t, length, lean in shards:
        i = min(strips - 1, int(t * strips))
        f = t * strips - i
        spots.append((xs[i] + f * (xs[i + 1] - xs[i]), tops[i] + f * (tops[i + 1] - tops[i]), 0, length, lean))
    hull = box(-half_w, half_w, 0, height, -half_d, half_d)
    return Shape([(ICE, body), (ICE_SHARD, _ice_shards(spots, seed))], [("ice", hull)], see_through=True)


def obj_mod_ice():
    """The kit's ice wall (ovl_Obj_Mod_Ice, OBJ_MOD_ICE_WALL): a slab of ice 240 wide, 60 thick and up to 220 tall
    choking a way (its bottom's middle at the origin), shards along its top; melted by fire and gone"""
    return _ice(1200, 2200, 300, 6, 11, [(0.12, 420, -18), (0.37, 560, 8), (0.63, 380, -6), (0.88, 500, 16)])


def obj_mod_ice_encase():
    """The kit's ice round something frozen in it (ovl_Obj_Mod_Ice, OBJ_MOD_ICE_ENCASE): a block 100 across and up
    to 160 tall, whoever's held in it seen through it, shards on its top"""
    return _ice(500, 1600, 500, 4, 23, [(0.2, 360, -14), (0.55, 460, 6), (0.85, 320, 20)])


def obj_mod_ice_falls():
    """The kit's frozen falls (ovl_Obj_Mod_Ice, OBJ_MOD_ICE_FALLS): water frozen as it fell, 160 wide, 60 thick and
    860 tall (a pit's floor to the ceiling over it), its front ridged with the runs it froze in"""
    return _ice(800, 8600, 300, 8, 37, [(0.3, 300, -10), (0.7, 260, 12)], ridges=0.35)


# The kit's things a shock wakes (ovl_Obj_Mod_Shock): black iron, copper coils, a pale glass knob
COPPER = (176, 104, 56)
COPPER_DARK = (120, 70, 40)
GLASS = (186, 222, 236)


def obj_mod_shock_coil():
    """A dead coil (ovl_Obj_Mod_Shock's COIL), 36 a side and 180 tall, its bottom's middle at the origin: an iron post
    wound with copper near its top, a glass knob on it that a shock wakes. Its collision is the post (a box)"""
    post = no_bottom(box(-180, 180, 0, 1500, -180, 180))
    coils = []
    for k in range(4):
        y = 820 + 160 * k
        coils += box(-260, 260, y, y + 90, -260, 260)
    knob = prism("y", 1500, 1800, 0, 0, 200, 8, radius1=90)
    return Shape([(IRON, post), (COPPER, coils), (GLASS, knob)], [("stone", box(-200, 200, 0, 1800, -200, 200))])


def obj_mod_shock_post():
    """An iron post (ovl_Obj_Mod_Shock's POST), 28 a side and 240 tall, its bottom's middle at the origin: rusted bands
    round it and a copper cap that a burst runs along from post to post. Its collision is the post (a box)"""
    post = no_bottom(box(-140, 140, 0, 2300, -140, 140))
    bands = box(-170, 170, 600, 700, -170, 170) + box(-170, 170, 1500, 1600, -170, 170)
    cap = prism("y", 2300, 2450, 0, 0, 190, 6, radius1=110)
    return Shape([(IRON, post), (RUST, bands), (COPPER, cap)], [("stone", box(-150, 150, 0, 2450, -150, 150))])


def obj_mod_shock_lift():
    """A gear lift (ovl_Obj_Mod_Shock's LIFT), 140 square and 24 thick, its top's middle at the origin: an iron deck
    on a copper gear, its teeth round its edge, a dead engine a shock wakes. Its collision is the deck (a box)"""
    deck = box(-700, 700, -240, 0, -700, 700)
    teeth = []
    for k in range(4):
        for t in (-450, 0, 450):
            x, z = ((t, 720), (720, t), (t, -720), (-720, t))[k]
            teeth += box(x - 70, x + 70, -200, -40, z - 70, z + 70)
    gear = prism("y", -520, -240, 0, 0, 420, 10)
    return Shape([(IRON_DARK, deck[:4] + deck[5:]), (IRON, [deck[4]]), (COPPER_DARK, teeth), (COPPER, gear)],
                 [("stone", deck)])


SHAPES = {
    "Block": block,
    "Platform": platform,
    "Crumble": crumble,
    "Gate": gate,
    "Wall": wall,
    "Plank": plank,
    "FloorSwitch": floor_switch,
    "HeavySwitch": heavy_switch,
    "Crystal": crystal,
    "Chamber": chamber,
    "Threshold": threshold,
    "Screen": screen,
    "ObjModIce": obj_mod_ice,
    "ObjModIceEncase": obj_mod_ice_encase,
    "ObjModIceFalls": obj_mod_ice_falls,
    "ObjModShockCoil": obj_mod_shock_coil,
    "ObjModShockPost": obj_mod_shock_post,
    "ObjModShockLift": obj_mod_shock_lift,
    # (The end of the shapes: tools/kit.py new-solid and new-actor --kind solid add new ones above this line)
}


# ---------------------------------------------------------------------------------------------------------------------
# src/mod_solids.def


LINE = re.compile(r"^MOD_SOLID\((\w+),\s*(\w+),\s*(\w+),\s*(-?[\d.]+)f,\s*(-?\d+),\s*(-?\d+),\s*(-?\d+)\)\s*$")


def read_lines(path=DEF):
    """(piece, shape, does, speed, (x, y, z), about) of every line, in order; raises ValueError on a bad one"""
    out, about, errors = [], "", []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if line.startswith("// ") and not line.startswith("// ("):
            about = line[3:].strip()
            continue
        if not line.startswith("MOD_SOLID("):
            continue
        m = LINE.match(line)
        if not m:
            errors.append(f"{path.name}:{number}: not MOD_SOLID(piece, Shape, does, speed (a float, 1.0f), x, y, z)")
            continue
        piece, shape, does = m.group(1), m.group(2), m.group(3)
        if not piece.startswith("MOD_SOLID_"):
            errors.append(f"{path.name}:{number}: {piece}: a piece's name is MOD_SOLID_*")
        if piece in [p[0] for p in out]:
            errors.append(f"{path.name}:{number}: {piece} is already a line")
        if shape not in SHAPES:
            errors.append(f"{path.name}:{number}: {piece} names the shape {shape}, which tools/gen_solid_pieces.py "
                          f"hasn't got (its SHAPES: {', '.join(SHAPES)})")
        if does not in DOES:
            errors.append(f"{path.name}:{number}: {piece} does {does}, not one of {', '.join(DOES)}")
        out.append((piece, shape, does, float(m.group(4)), tuple(int(m.group(i)) for i in (5, 6, 7)), about))
        about = ""
    if not out:
        errors.append(f"{path.name}: no MOD_SOLID lines")
    if len(out) > LINES_MAX:
        errors.append(f"{path.name}: {len(out)} lines, past {LINES_MAX} (a piece's number is 6 bits of its params)")
    if errors:
        raise ValueError("\n".join(errors))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# Output


def build(name):
    """The C of one shape (its vertices, display list and collision), and its collision"""
    shape = SHAPES[name]()
    if isinstance(shape, Imported):
        return build_imported(name, shape)
    mesh = Mesh(f"sSolid{name}Vtx")
    parts = sorted(shape.model, key=lambda part: part[0] is not None)  # its own colour's parts first
    col = collision(f"sSolid{name}Col", shape.hull, "sSolidNoCamera", MAX_POLYS)
    about = " ".join(SHAPES[name].__doc__.split()).split(": ")[0].split(". ")[0]
    if not parts:
        # Nothing drawn (a screen): its display list only ends (C89 has no empty array for its vertices)
        return f"// {name}: {about}\n" + gfx(f"sSolid{name}DL", []) + "\n" + col.text, col
    dl = []
    for colour, geo in parts:
        # A painted piece kept a mesh shares its vertices (painted_shared); flat faces are each their own
        dl += mesh.smooth_dl([(colour, geo)]) if isinstance(geo, Smooth) else mesh.lit_dl([(colour, geo)])
    text = (f"// {name}: {about}\n" + mesh.vtx_array() + "\n"
            + gfx(f"sSolid{name}DL", dl) + "\n" + col.text)
    return text, col


def build_imported(name, imp):
    """An imported model's shape (modelkit.imported_shape: tools/models/<name>.py, its output "solid"): its textures,
    vertices and display list (each material its own setup, after the pieces' own), and its collision mesh's
    collision. Drawn with the solid faces only: a see-through material is refused"""
    from texkit import emit_bytes  # noqa: E402

    mesh = Mesh(f"sSolid{name}Vtx")
    opa, xlu, data = imported_dl(imp, mesh, f"sSolid{name}")
    if xlu:
        raise ValueError(f"the shape {name} (tools/models/{imp.model.name}.py) has see-through faces: a piece is drawn "
                         "with the solid ones (make its materials opaque or cut-out)")
    col = collision(f"sSolid{name}Col", imp.collision, "sSolidNoCamera", MAX_POLYS)
    text = (f"// {name}: the imported model {imp.model.name} (tools/models/{imp.model.name}.py, {imp.model.source})\n"
            + "".join(emit_bytes(n, raw, "static ", what) for n, raw, what in data)
            + mesh.vtx_array() + "\n" + gfx(f"sSolid{name}DL", opa) + "\n" + col.text)
    return text, col


def write(out, names, what):
    clear = [getattr(SHAPES[name](), "see_through", False) for name in names]
    if any(clear) and not all(clear):
        raise SystemExit(f"error: {', '.join(names)}: an actor's shapes are all see-through or none (one setup)")
    setup = (setup_dl("sSolidSetupDL", LIT_XLU, "Every piece's material: lit, untextured, see-through (each part sets "
                      "its colour, the actor its alpha: the environment colour's), drawn on the translucent list")
             if all(clear) else
             setup_dl("sSolidSetupDL", LIT_OPA, "Every piece's material: lit, untextured, opaque (each part sets its "
                      "colour)"))
    text = ["// Generated by tools/gen_solid_pieces.py; edit that script (or src/mod_solids.def) instead of this file.",
            f"// {what}.",
            "// Model units are world units x 10, drawn and collided at MODSOLID_SCALE (mod_solid.h).",
            "",
            setup,
            "// No camera of its own (modelkit.no_camera)",
            no_camera("sSolidNoCamera")]
    for name in names:
        body, _ = build(name)
        text.append(body)
    Path(out).write_text("\n".join(text))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--shape", help="one shape, or several (a comma list: a look for each of its states, the "
                        "first its collision), for an actor of its own (tools/kit.py new-actor --kind solid)")
    parser.add_argument("out", nargs="?", type=Path, default=OUT)
    args = parser.parse_args()
    if args.shape:
        names = [n.strip() for n in args.shape.split(",") if n.strip()]
        missing = [n for n in names if n not in SHAPES]
        if missing or not names or len(set(names)) != len(names):
            sys.exit(f"error: --shape {args.shape}: each once, each one of tools/gen_solid_pieces.py's SHAPES"
                     + (f" (not {', '.join(missing)})" if missing else ""))
        what = (f"The shape {names[0]}" if len(names) == 1
                else f"The shapes {', '.join(names)}") + ", for an actor of its own"
        write(args.out, names, what)
        return
    try:
        lines = read_lines()
    except ValueError as e:
        sys.exit(f"error: {e}")
    names = list(dict.fromkeys(shape for _, shape, _, _, _, _ in lines))
    write(args.out, names, "Every shape a line of src/mod_solids.def names, for the kit's overlay ovl_Obj_Mod_Solid")


if __name__ == "__main__":
    main()
