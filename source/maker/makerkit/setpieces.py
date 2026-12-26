"""The maker's own set pieces: scenery built from modelkit's shapes, no part of any game's. rooms.py puts them in a room
(its `piece`), each with its collision, and preview.py draws one alone for its picture.

  SIZES[kind]   {size: (default, least, most)}
  LOOKS[kind]   the look a kind has when a project names none: (its body's, its second part's), None: the room's walls'
  SECOND[kind]  what its second part is, in words (a kind with one look isn't in it): a project's "second" is its look
  faces(kind, sizes, seed)  (its body's faces, its second part's), round the origin, standing on y 0, facing +z
  hull(kind, sizes, box)    its collision, from the caller's `box` (rooms._box_hull: never narrower than Link's push)

A face standing on another is sunk into it or stands well off it (docs/adding-things.md, "A model"): two at one depth
flicker."""

import math

import modelkit
from modelkit import box, ellipsoid, frustum_y, level_disc, loft, placed, prism, pyramid, tube, wound

UP = (0.0, 1.0, 0.0)
SUNK = 6.0  # How far into the ground what stands on it goes
POST_GAP = 90  # A fence's posts are about this far apart
SHELF_ROW = 44  # A bookcase's shelves are about this far apart

SIZES = {
    "obelisk": {"wide": (56, 30, 200), "height": (300, 80, 1200)},
    "pedestal": {"wide": (70, 40, 300), "tall": (60, 16, 300)},
    "statue": {"height": (220, 80, 900)},
    "fountain": {"radius": (110, 60, 300), "tall": (110, 40, 400)},
    "well": {"radius": (50, 30, 150), "tall": (45, 25, 120), "roof": (60, 0, 200)},
    "pavilion": {"radius": (140, 80, 400), "tall": (170, 100, 600), "roof": (80, 20, 400), "sides": (6, 4, 8)},
    "crystals": {"radius": (50, 20, 200), "height": (140, 30, 600), "count": (6, 1, 10)},
    "boulder": {"wide": (110, 40, 500), "tall": (80, 20, 400)},
    "tree": {"height": (320, 100, 1200), "radius": (22, 8, 100), "leaves": (110, 0, 400)},
    "mushroom": {"height": (120, 30, 700), "radius": (70, 20, 400)},
    "fence": {"length": (200, 60, 1000), "tall": (60, 30, 200)},
    "lamp": {"height": (160, 60, 500)},
    "table": {"wide": (120, 40, 400), "deep": (70, 40, 300), "tall": (44, 20, 120)},
    "bookcase": {"wide": (110, 50, 400), "tall": (150, 60, 400), "deep": (40, 40, 120)},
}
STONE, BRASS = (150, 142, 128), (196, 160, 84)
LOOKS = {
    "obelisk": ({"texture": "glyphs", "color": [176, 160, 128], "size": 64}, None),
    "pedestal": ({"texture": "knots", "color": [160, 150, 128], "size": 64}, None),
    "statue": ({"texture": "rock", "color": list(STONE), "size": 96}, list(BRASS)),
    "fountain": ({"texture": "masonry", "color": list(STONE)},
                 {"texture": "crystal", "color": [96, 168, 206], "size": 64}),
    "well": ({"texture": "cobbles", "color": [146, 140, 128], "size": 64},
             {"texture": "planks", "color": [132, 92, 58], "size": 64}),
    "pavilion": ({"texture": "masonry", "color": [172, 162, 140], "size": 64},
                 {"texture": "scales", "color": [70, 112, 120], "size": 64}),
    "crystals": ({"texture": "crystal", "color": [128, 150, 236], "size": 64}, None),
    "boulder": ({"texture": "rock", "color": [136, 128, 114], "size": 96}, None),
    "tree": ({"texture": "bark", "color": [126, 92, 62], "size": 64},
             {"texture": "ivy", "color": [92, 140, 60], "size": 96}),
    "mushroom": ({"texture": "strata", "color": [214, 200, 170], "size": 64},
                 {"texture": "sinew", "color": [196, 72, 60]}),
    "fence": ({"texture": "planks", "color": [146, 106, 68], "size": 64}, None),
    "lamp": ({"texture": "plates", "color": [92, 90, 96], "size": 48}, [255, 226, 140]),
    "table": ({"texture": "planks", "color": [150, 106, 66], "size": 64}, None),
    "bookcase": ({"texture": "planks", "color": [116, 78, 48], "size": 64},
                 {"texture": "planks", "color": [156, 60, 52], "size": 64}),
}
SECOND = {
    "statue": "its sword", "fountain": "its water", "well": "its roof", "pavilion": "its roof", "tree": "its leaves",
    "mushroom": "its cap", "lamp": "its light", "bookcase": "its books",
}


def _some(seed, *v):
    return modelkit._rnd(seed, *v)  # (0 to 1, the same for the same numbers)


def _round(radius, y, sides, phase=0.0, rz=None):
    rz = radius if rz is None else rz
    return [(radius * math.cos(2 * math.pi * i / sides + phase), y, rz * math.sin(2 * math.pi * i / sides + phase))
            for i in range(sides)]


def _square(half, y):
    return [(-half, y, -half), (half, y, -half), (half, y, half), (-half, y, half)]


def _turned(profile, sides, phase=0.0, top=True):
    """A shape turned on a lathe: `profile` its (radius, y) from the ground up, its top closed"""
    faces = loft([_round(r, y, sides, phase) for r, y in profile], caps=False)
    if top:
        faces.append(wound(_round(profile[-1][0], profile[-1][1], sides, phase), UP))
    return faces


def _stood(faces):
    """What's left of faces that stand on the ground once those lying on or under it are gone"""
    return [f for f in faces if max(p[1] for p in f) > 0.5]


def _obelisk(s, seed):
    h, tall = s["wide"] / 2, s["height"]
    foot = min(tall * 0.12, h * 0.8)
    shaft = tall - h * 1.1
    faces = box(-h, h, -SUNK, foot, -h, h)
    faces += loft([_square(h * 0.74, foot - 1), _square(h * 0.5, shaft)], caps=False)
    faces += pyramid([tuple(p) for p in reversed(_square(h * 0.5, shaft))], (0.0, tall, 0.0), cap=False)
    return faces, []


def _pedestal(s, seed):
    h, tall = s["wide"] / 2, s["tall"]
    step = min(tall * 0.22, 14.0)
    faces = frustum_y(-SUNK, step, (-h, h, -h, h), (-h * 0.94, h * 0.94, -h * 0.94, h * 0.94))
    faces += loft([_square(h * 0.76, step - 1), _square(h * 0.70, tall - step)], caps=False)
    lip = [_square(h * 0.70, tall - step), _square(h * 0.96, tall - step * 0.6), _square(h * 0.96, tall)]
    faces += loft(lip, caps=False) + [wound(lip[-1], UP)]
    return faces, []


def _statue(s, seed):
    """A hooded watcher leaning on a sword, its point on the plinth"""
    k = s["height"] / 220.0
    body = box(-44, 44, -SUNK / k, 14, -40, 40) + box(-36, 36, 13, 28, -32, 32)
    robe = [(27, 27, 24), (22, 60, 18), (17, 100, 13), (24, 138, 14), (20, 154, 12), (8, 163, 8)]
    body += loft([_round(rx, y, 8, math.pi / 8, rz) for rx, y, rz in robe], caps=False)
    hood = [(9, 156, 9, 0), (16, 170, 15, 1), (16, 186, 16, 1), (10, 202, 12, -3), (3, 214, 4, -10)]
    rings = [[(x, y, z + dz) for x, _, z in _round(rx, y, 8, math.pi / 8, rz)] for rx, y, rz, dz in hood]
    body += loft(rings, caps=False) + [wound(rings[-1], UP)]
    for side in (-1, 1):
        body += tube([(side * 21, 148, 0), (side * 31, 122, 8), (side * 19, 108, 24), (side * 3, 106, 34)],
                     [8, 8.5, 9, 6], 6)
    body += ellipsoid(0, 106, 34, 8, 6, 6, 6, 4)
    sword = loft([[(-1.5, 28, 34), (0, 28, 35), (1.5, 28, 34), (0, 28, 33)],
                  [(-6, 40, 34), (0, 40, 36.5), (6, 40, 34), (0, 40, 31.5)],
                  [(-7, 92, 34), (0, 92, 37), (7, 92, 34), (0, 92, 31)]], caps=False)
    sword += box(-22, 22, 91, 97, 30, 38) + prism("y", 96, 116, 34, 0, 3, 6, caps=False)
    sword += ellipsoid(0, 119, 34, 6, 6, 6, 6, 4)
    return modelkit.scale(body, k, k, k), modelkit.scale(sword, k, k, k)


def _fountain(s, seed):
    r, tall = s["radius"], s["tall"]
    rim = min(34.0, tall * 0.45)
    water = rim * 0.62
    stone = _turned([(r, -SUNK), (r, rim * 0.72), (r * 1.06, rim * 0.78), (r * 1.06, rim)], 8, top=False)
    stone += loft([_round(r * 1.06, rim, 8), _round(r * 0.88, rim, 8)], caps=False)
    inner = loft([_round(r * 0.88, rim, 8), _round(r * 0.88, 2, 8)], caps=False)
    stone += [list(reversed(f)) for f in inner]  # (seen from within it)
    stone = [wound(f, UP) if abs(modelkit.face_normal_f(f)[1]) > 0.9 else f for f in stone]
    stem, bowl = r * 0.13, r * 0.42
    stone += _turned([(stem * 1.7, 2), (stem * 1.4, water + 6), (stem, tall * 0.55), (stem, tall * 0.72),
                      (bowl, tall * 0.88), (bowl, tall * 0.96)], 8, top=False)
    stone += [wound(f, UP) for f in loft([_round(bowl, tall * 0.96, 8), _round(bowl * 0.84, tall * 0.96, 8)],
                                         caps=False)]
    inner = loft([_round(bowl * 0.84, tall * 0.96, 8), _round(bowl * 0.8, tall * 0.88, 8)], caps=False)
    stone += [list(reversed(f)) for f in inner]
    stone += _turned([(stem * 0.8, tall * 0.88), (stem * 0.5, tall * 1.12), (stem * 0.9, tall * 1.16),
                      (stem * 0.2, tall * 1.3)], 6)
    wet = [wound(level_disc(0, water, 0, r * 0.89, 8), UP), wound(level_disc(0, tall * 0.92, 0, bowl * 0.83, 8), UP)]
    for i in range(4):  # Four thin falls from the bowl's edge into the basin
        a = math.pi / 8 + math.pi / 2 * i
        c, z = math.cos(a), math.sin(a)
        wet += tube([(c * bowl * f, y, z * bowl * f) for f, y in ((0.95, tall * 0.975), (1.12, tall * 0.9),
                                                                 (1.24, tall * 0.6), (1.3, water - 3))],
                    [r * 0.03, r * 0.035, r * 0.04, r * 0.05], 4)
    return stone, wet


def _well(s, seed):
    r, tall, roof = s["radius"], s["tall"], s["roof"]
    stone = _turned([(r * 1.04, -SUNK), (r, tall * 0.8), (r * 1.08, tall * 0.84), (r * 1.08, tall)], 10, top=False)
    stone += [wound(f, UP) for f in loft([_round(r * 1.08, tall, 10), _round(r * 0.72, tall, 10)], caps=False)]
    stone += [list(reversed(f)) for f in loft([_round(r * 0.72, tall, 10), _round(r * 0.72, tall * 0.1, 10)],
                                              caps=False)]
    stone.append(wound(level_disc(0, tall * 0.1, 0, r * 0.72, 10), UP))
    if roof <= 0:
        return stone, []
    eaves, half, out = tall + r * 1.5, r * 1.15, r * 1.25
    wood = []
    for side in (-1, 1):
        x = side * r * 0.9
        wood += box(x - 5, x + 5, tall * 0.5, eaves + roof * 0.5, -5, 5)
        slope = [(-out, eaves, side * half), (out, eaves, side * half), (out, eaves + roof, 0), (-out, eaves + roof, 0)]
        under = [(x_, y - 5, z) for x_, y, z in slope]
        wood += [wound(slope, (0, 1, side)), wound(under, (0, -1, -side)),
                 wound([slope[0], slope[1], under[1], under[0]], (0, 0, side))]
        gable = [(side * r * 1.1, eaves - 3, -half * 0.94), (side * r * 1.1, eaves - 3, half * 0.94),
                 (side * r * 1.1, eaves + roof * 0.93, 0)]
        wood += modelkit.quad_both(gable)
    wood += prism("x", -r * 0.9, r * 0.9, eaves - r * 0.35, 0, 4.5, 6, caps=False)
    wood += tube([(0, eaves - r * 0.35, 5), (0, tall + r * 0.42, 5)], 1.6, 3)
    wood += frustum_y(tall + r * 0.12, tall + r * 0.44, (-7, 7, -2, 12), (-9, 9, -4, 14))
    return stone, wood


def _pavilion(s, seed):
    r, tall, roof, n = s["radius"], s["tall"], s["roof"], int(s["sides"])
    phase = math.pi / n
    stone = []
    for x, _, z in _round(r * 0.86, 0, n, phase):
        stone += modelkit.translate(_stood(modelkit.broken_column(max(7.0, r * 0.075), tall, sides=6, seed=seed)),
                                    x, 0, z)
    stone += loft([_round(r * 0.97, tall - 2, n, phase), _round(r * 0.97, tall + 16, n, phase)], caps=False)
    stone.append(wound(_round(r * 0.97, tall - 2, n, phase), (0, -1, 0)))
    # Its roof: eaves past the ring, two slopes, a ball on its point
    y = tall + 15
    slopes = [(r * 1.16, y - 8), (r * 0.62, y + roof * 0.42), (r * 0.12, y + roof), (r * 0.05, y + roof * 1.08)]
    top = _turned(slopes, n, phase)
    top.append(wound(_round(r * 1.16, y - 8, n, phase), (0, -1, 0)))
    ball = r * 0.08
    return stone, top + ellipsoid(0, y + roof * 1.08 + ball * 0.7, 0, ball, ball, ball, 6, 4)


def _crystals(s, seed):
    r, h, count = s["radius"], s["height"], int(s["count"])
    faces = []
    for i in range(count):
        a = 2 * math.pi * (i - 1) / max(1, count - 1) + 0.7 * _some(seed, i, 1)
        far = 0.0 if i == 0 else r * (0.45 + 0.3 * _some(seed, i, 2))
        tall = h if i == 0 else h * (0.34 + 0.36 * _some(seed, i, 3))
        wide = r * (0.32 if i == 0 else 0.16 + 0.1 * _some(seed, i, 4))
        lean = 4 if i == 0 else 16 + 22 * _some(seed, i, 5)
        one = loft([_round(wide * 0.8, -wide * 0.9, 6), _round(wide, tall * 0.72, 6)], caps=False)
        one += pyramid([tuple(p) for p in reversed(_round(wide, tall * 0.72, 6))],
                       (wide * 0.25, tall, 0), cap=False)
        faces += placed(one, far * math.sin(a), 0, far * math.cos(a), math.degrees(a), lean)
    return faces, []


def _boulder(s, seed):
    w, tall = s["wide"] / 2, s["tall"]
    lumps = {}

    def lump(p):
        key = tuple(round(v, 2) for v in p)
        k = lumps.setdefault(key, 0.86 + 0.24 * _some(seed, *(int(v * 97) for v in key)))
        return (p[0] * k * w, p[1] * (k if p[1] > 0 else 1.0) * tall * 0.62 + tall * 0.36, p[2] * k * w)

    faces = []
    for f in ellipsoid(0, 0, 0, 0.94, 1.0, 0.94, 8, 5):
        f = [lump(p) for p in f]
        for i in range(1, len(f) - 1):  # (its lumps bend a square: as triangles)
            faces.append(wound([f[0], f[i], f[i + 1]], [sum(p[k] for p in f) - (0, tall, 0)[k] for k in range(3)]))
    return _stood(faces), []


def _tree(s, seed):
    h, r, crown = s["height"], s["radius"], s["leaves"]
    sway = [(_some(seed, 11) - 0.5) * r * 1.6, (_some(seed, 12) - 0.5) * r * 1.6]
    trunk = [(0, -SUNK, 0), (0, h * 0.06, 0), (sway[0] * 0.5, h * 0.34, sway[1] * 0.5), (sway[0], h * 0.62, sway[1]),
             (sway[0] * 0.6, h * (0.82 if crown else 0.97), sway[1] * 0.6)]
    bark = tube(trunk, [r * 1.5, r * 1.05, r * 0.85, r * 0.68, r * 0.3 if crown else 0], 7)
    for i in range(5):  # Its roots
        a = 2 * math.pi * (i + 0.6 * _some(seed, i, 21)) / 5
        bark += tube([(math.cos(a) * r * 0.7, h * 0.05 + r * 0.5, math.sin(a) * r * 0.7),
                      (math.cos(a) * r * 1.7, r * 0.2, math.sin(a) * r * 1.7),
                      (math.cos(a) * r * 2.5, -SUNK, math.sin(a) * r * 2.5)], [r * 0.5, r * 0.38, r * 0.12], 5)
    leaves, reach = [], crown or h * 0.3
    for i in range(4 if crown else 6):  # Its boughs, a cloud of leaves on each
        a = 2 * math.pi * (i + 0.5 * _some(seed, i, 31)) / (4 if crown else 6)
        y0 = h * (0.44 + 0.1 * (i % 3) + 0.05 * _some(seed, i, 32))
        y1 = y0 + h * (0.16 + 0.1 * _some(seed, i, 33))
        far = reach * (0.62 + 0.25 * _some(seed, i, 34))
        tip = (math.cos(a) * far, y1, math.sin(a) * far)
        bark += tube([(sway[0] * 0.8, y0, sway[1] * 0.8), (tip[0] * 0.55, y0 + (y1 - y0) * 0.35, tip[2] * 0.55), tip],
                     [r * 0.42, r * 0.28, r * 0.12 if crown else 0], 5)
        if crown:
            size = crown * (0.52 + 0.14 * _some(seed, i, 35))
            leaves += ellipsoid(tip[0], y1 + size * 0.2, tip[2], size, size * 0.72, size, 7, 4)
        else:
            bark += tube([(tip[0] * 0.55, y0 + (y1 - y0) * 0.35, tip[2] * 0.55),
                          (tip[0] * 0.7 - math.sin(a) * far * 0.3, y1 * 1.02, tip[2] * 0.7 + math.cos(a) * far * 0.3)],
                         [r * 0.22, 0], 4)
    if crown:
        leaves += ellipsoid(sway[0] * 0.6, h - crown * 0.62, sway[1] * 0.6, crown * 0.86, crown * 0.62, crown * 0.86, 8, 5)
    return bark, leaves


def _mushroom(s, seed):
    h, r = s["height"], s["radius"]
    lean = (_some(seed, 41) - 0.5) * r * 0.3
    stem = tube([(0, -SUNK, 0), (0, h * 0.12, 0), (lean * 0.6, h * 0.42, 0), (lean, h * 0.74, 0)],
                [r * 0.36, r * 0.3, r * 0.2, r * 0.24], 8)
    under = loft([[(x + lean, y, z) for x, y, z in _round(q, y, 10)] for q, y in
                  ((r * 0.22, h * 0.72), (r * 0.92, h * 0.6))], caps=False)
    stem += [wound(f, (0, -1, 0)) for f in under]
    ring = [(r * 0.92, h * 0.6), (r, h * 0.64), (r * 0.86, h * 0.8), (r * 0.5, h * 0.95), (r * 0.12, h)]
    return stem, modelkit.translate(_turned(ring, 10), lean, 0, 0)


def _fence(s, seed):
    half, tall = s["length"] / 2, s["tall"]
    n = max(1, round(s["length"] / POST_GAP))
    faces = []
    for i in range(n + 1):
        x = -half + 6 + (s["length"] - 12) * i / n
        top = tall * (0.94 + 0.06 * _some(seed, i, 51))
        faces += box(x - 6, x + 6, -SUNK, top, -6, 6)[:4] + pyramid(
            [(x - 6, top, 6), (x + 6, top, 6), (x + 6, top, -6), (x - 6, top, -6)], (x, top + 7, 0), cap=False)
    for k in (0.36, 0.74):
        for i in range(n):
            x0, x1 = (-half + 6 + (s["length"] - 12) * (i + e) / n for e in (0, 1))
            y = tall * k + 3 * (_some(seed, i, int(k * 100)) - 0.5)
            rail = box(x0 + 5, x1 - 5, y - 4.5, y + 4.5, -2.5, 2.5)
            faces += rail[:2] + rail[4:]  # (its ends are in the posts)
    return faces, []


def _lamp(s, seed):
    h = s["height"]
    k = h / 160.0
    iron = _turned([(15, -SUNK), (15, 8), (8, 14), (5, 24), (4, 104), (7, 110), (14, 116)], 6)
    iron += _turned([(17, 144), (15, 149), (4, 158), (1, 166)], 6)
    iron.append(wound(_round(17, 144, 6), (0, -1, 0)))
    for x, _, z in _round(12.5, 0, 6):
        iron += box(x - 1.3, x + 1.3, 115, 145, z - 1.3, z + 1.3)[:4]
    light = _turned([(6, 115.5), (10, 124), (10, 138), (7, 144.5)], 6)
    return modelkit.scale(iron, k, k, k), modelkit.scale(light, k, k, k)


def _table(s, seed):
    w, d, tall = s["wide"] / 2, s["deep"] / 2, s["tall"]
    faces = box(-w, w, tall - 6, tall, -d, d)
    leg = 5.0
    for sx in (-1, 1):
        for sz in (-1, 1):
            x, z = sx * (w - leg * 2), sz * (d - leg * 2)
            faces += box(x - leg, x + leg, -SUNK, tall - 5, z - leg, z + leg)[:4]
        x = sx * (w - leg * 2)
        faces += box(x - 2.5, x + 2.5, tall * 0.26, tall * 0.26 + 6, -d + leg * 3, d - leg * 3)
    faces += box(-w + leg * 2 + 2.5, w - leg * 2 - 2.5, tall * 0.26 + 1, tall * 0.26 + 5, -2.5, 2.5)
    return faces, []


def _bookcase(s, seed):
    w, d, tall = s["wide"] / 2, s["deep"] / 2, s["tall"]
    wood = box(-w, -w + 6, -SUNK, tall, -d, d) + box(w - 6, w, -SUNK, tall, -d, d)
    wood += box(-w - 3, w + 3, tall - 1, tall + 6, -d - 1, d + 3) + box(-w + 5, w - 5, 0, 9, -d + 1, d - 1)
    wood += box(-w + 5, w - 5, 8, tall, -d + 1, -d + 5)
    rows = max(1, round((tall - 9) / SHELF_ROW))
    gap, books = (tall - 9) / rows, []
    for row in range(rows):
        y = 9 + gap * row
        if row:
            wood += box(-w + 5, w - 5, y - 4, y, -d + 4, d - 1)
        x, i = -w + 7, 0
        while x < w - 14:
            wide = 5 + 5 * _some(seed, row, i, 61)
            if _some(seed, row, i, 62) > 0.2:
                h = (gap - 8) * (0.62 + 0.34 * _some(seed, row, i, 63))
                front = d - 7 - 5 * _some(seed, row, i, 64)
                books += [f for k, f in enumerate(box(x, x + wide - 0.8, y - 1, y + h, -d + 4.5, front)) if k in
                          (0, 2, 3, 4)]
            x, i = x + wide, i + 1
    return wood, books


_MAKE = {"obelisk": _obelisk, "pedestal": _pedestal, "statue": _statue, "fountain": _fountain, "well": _well,
         "pavilion": _pavilion, "crystals": _crystals, "boulder": _boulder, "tree": _tree, "mushroom": _mushroom,
         "fence": _fence, "lamp": _lamp, "table": _table, "bookcase": _bookcase}


def faces(kind, s, seed):
    return _MAKE[kind](s, seed)


def hull(kind, s, box_):
    if kind == "obelisk":
        h = s["wide"] / 2
        return box_(-h, h, 0, s["height"] * 0.9, -h, h)
    if kind == "pedestal":
        h = s["wide"] / 2
        return box_(-h, h, 0, s["tall"], -h, h)
    if kind == "statue":
        k = s["height"] / 220.0
        return box_(-44 * k, 44 * k, 0, 160 * k, -40 * k, 40 * k)
    if kind == "fountain":
        r, rim = s["radius"], min(34.0, s["tall"] * 0.45)
        return _drum(r * 1.04, 0, rim) + _drum(max(20.0, r * 0.3), rim, s["tall"] * 1.1)
    if kind == "well":
        return _drum(s["radius"] * 1.06, 0, s["tall"])
    if kind == "pavilion":
        r, n = s["radius"], int(s["sides"])
        out, half = [], max(10.0, r * 0.1)
        for x, _, z in _round(r * 0.86, 0, n, math.pi / n):
            out += box_(x - half, x + half, 0, s["tall"], z - half, z + half)
        return out
    if kind == "crystals":
        r = s["radius"] * 0.62
        return box_(-r, r, 0, s["height"] * 0.7, -r, r)
    if kind == "boulder":
        return _drum(s["wide"] * 0.44, 0, s["tall"] * 0.86, 0.72)
    if kind == "tree":
        r = s["radius"] * 1.2
        return box_(-r, r, 0, s["height"] * 0.6, -r, r)
    if kind == "mushroom":
        r = s["radius"] * 0.32
        return box_(-r, r, 0, s["height"] * 0.7, -r, r)
    if kind == "fence":
        return box_(-s["length"] / 2, s["length"] / 2, 0, s["tall"], -8, 8)
    if kind == "lamp":
        return box_(-12, 12, 0, s["height"], -12, 12)
    half = s["deep"] / 2
    return box_(-s["wide"] / 2, s["wide"] / 2, 0, s["tall"], -half, half)


def _drum(r, y0, y1, top=1.0):
    """A round solid's faces but its foot: eight sides, its top `top` as wide"""
    r = max(r, 22.0)
    return _turned([(r, y0), (r * top, y1)], 8, math.pi / 8)
