"""
A boss's own room of the game's, built again as a room of the maker's: the last of a dungeon read from the maker's own
ROM (temple.py) whose boss is fought as in the game (fights.py). It's at the game's own place and as big as the game has
it, with its floor's heights and slopes, its water, its walls and floors papered as the game's are, and its pots, its
grass and its flowers; so the fight has all that the game gives it, and every cell of it can be painted over.

  lair(reads, fight, papers, looks, drops) -> (the room as a project has it, where Link comes in: {"pos", "yaw", "mode"})

`reads` are the answers of gameroom.room for its scene's rooms (temple.read_rooms: "files" with them), `fight` a name of
fights.FIGHTS, `papers` temple.Papers, `looks` the plain (floor, wall, ceiling) where the game's own can't be had, `drops`
what a pot of the game's holds, by its number. The room is on a grid of its own: cells as small as let it fit in one
room, from the west and north ends of its floor.
"""

import math
from collections import Counter

from . import fights, skins, temple_props
from .base import need
from .rooms import SLOPE_MAX

SIDES = (60, 80, 100, 120, 150, 200, 250, 300, 400)  # A cell's side
CELLS_MAX = 64      # A room's cells a side (rooms.GRID_MAX)
HEIGHT_MAX = 2000   # A room's walls (rooms.py's most)
OPEN = 1500         # Walls round what has no ceiling, over its floor
ROOM_UP = 300       # A ceiling is at least this far over the floor its boss stands on
ACROSS = 180        # An end of its floor is as wide as this, at least: a doorway's isn't
POINT = 20          # ... and its narrowing to a point is followed this far at a time
AT = (0.01, 0.5, 0.99)  # Where in a cell its floor is looked for, each way
STEEP = 0.7         # A floor this steep is the foot of a wall: its cells are as high as the floor beside them
LEVEL = 2           # A floor that rises less than this over a cell is level
STRAIGHT, NEARLY = 8, 14  # A ramp is this near the game's floor all along it, and one beside it that joins it
SAME_RAMP = 3       # Columns (or rows) of cells a ramp is wide, at least, to be one
BRUSHES = 44        # Kinds of floor it has at most, before those of other looks
ROUNDS = (1, 5, 10, 20, 30, 40, 60, 80, 100, 150)  # What its heights are rounded to, until there are no more of them
OTHER_LOOKS, OTHER_LEAST = 4, 5  # Other floors of the game's own it has at most, and the cells one's worth having for
OFF_WALLS = 32      # How far from a wall Link comes in
LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"


def over(corners, xs, zs):
    """[(column, row, height)] of the spots (xs[column], zs[row]) under or over a triangle"""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = corners
    wide = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz)
    if not wide:
        return []
    x0, x1, z0, z1 = min(ax, bx, cx), max(ax, bx, cx), min(az, bz, cz), max(az, bz, cz)
    out = []
    for i in (i for i, x in enumerate(xs) if x0 <= x <= x1):
        for j in (j for j, z in enumerate(zs) if z0 <= z <= z1):
            a = ((bz - cz) * (xs[i] - cx) + (cx - bx) * (zs[j] - cz)) / wide
            b = ((cz - az) * (xs[i] - cx) + (ax - cx) * (zs[j] - cz)) / wide
            if a >= -1e-6 and b >= -1e-6 and a + b <= 1 + 1e-6:
                out.append((i, j, a * ay + b * by + (1 - a - b) * cy))
    return out


def steep(corners):
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = corners
    up = abs((bz - az) * (cx - ax) - (bx - ax) * (cz - az))
    side = math.hypot((by - ay) * (cz - az) - (bz - az) * (cy - ay), (bx - ax) * (cy - ay) - (by - ay) * (cx - ax))
    return side > STEEP * up


class Ground:
    """The floor of one of the game's rooms, on cells"""

    def __init__(self, read, row):
        self.read, self.row = read, row
        v, t = read["vertices"], read["triangles"]
        faces = [[tuple(v[3 * t[3 * i + k] + m] for m in range(3)) for k in range(3)] for i in range(len(read["kinds"]))]
        self.x, _, self.z, self.under = row["at"][:4]
        roofs = [f for f, kind in zip(faces, read["kinds"]) if kind == 2]
        self.top = self.ceiling(roofs)
        most = min(self.top, row.get("below", self.top))
        self.faces = [f for f, kind in zip(faces, read["kinds"]) if kind == 0 and min(p[1] for p in f) < most]
        self.cells = {}  # {(column, row): its height, or (the way it rises, from, to)}
        if "desert" in row:
            self.cell, self.at, self.size = self.desert(*row["desert"])
        else:
            self.cell, self.at, self.size = self.grid()
            self.fill()

    def ceiling(self, roofs):
        """How high most of the ceiling over the boss's floor is, or OPEN over that"""
        by = Counter()
        for f in roofs:
            if min(p[1] for p in f) >= self.under + ROOM_UP:
                (ax, _, az), (bx, _, bz), (cx, _, cz) = f
                by[max(p[1] for p in f)] += abs((bx - ax) * (cz - az) - (cx - ax) * (bz - az))
        return min(by.most_common(1)[0][0] if by else self.under + max(OPEN, self.row["tall"]), self.under + HEIGHT_MAX)

    def grid(self):
        """(a cell's side, (the west and north ends of the floor), (columns, rows)): the least side that fits"""
        ends = []
        for axis in (0, 2):
            across = 2 - axis
            lines = sorted({p[axis] for f in self.faces for p in f})

            def width(at):
                spans = []
                for f in self.faces:
                    if min(p[axis] for p in f) <= at <= max(p[axis] for p in f):
                        cut = [a[across] + (b[across] - a[across]) * (at - a[axis]) / (b[axis] - a[axis])
                               for a, b in zip(f, f[1:] + f[:1]) if a[axis] != b[axis] and
                               min(a[axis], b[axis]) <= at <= max(a[axis], b[axis])]
                        if cut:
                            spans.append((min(cut), max(cut)))
                return max((b for _, b in spans), default=0) - min((a for a, _ in spans), default=0)

            ends.append(tuple(self.end(lines[::way], way, width) for way in (1, -1)))
        long = max(b - a for a, b in ends)
        # (the first that goes into it whole, or fits it at all; one too long for any: its middle)
        fits = [s for s in SIDES if math.ceil((long - 1) / s) <= CELLS_MAX] or [SIDES[-1]]
        side = next((s for s in fits[:2] if all((b - a) % s == 0 for a, b in ends)), fits[0])
        at, size = [], []
        for a, b in ends:
            n = min(CELLS_MAX, math.ceil((b - a - 1) / side))
            at.append(a if n * side >= b - a - 1 else round((a + b) / 2 / side) * side - n * side // 2)
            size.append(n)
        return side, tuple(at), tuple(size)

    @staticmethod
    def end(lines, way, width):
        """Where a floor ends one way: the first of its corners' lines it's wide enough at, or, when it narrows to a point
        from there, as far toward that as it still is"""
        k = next(k for k, a in enumerate(lines) if width(a + way) >= ACROSS)
        end = lines[k]
        if k:
            out = next((d for d in range(POINT, abs(end - lines[k - 1]), POINT) if width(end - way * d) < ACROSS), None)
            out = abs(end - lines[k - 1]) if out is None else out - POINT
            if out > SIDES[0]:
                end -= way * out
        return end

    def desert(self, step, to, middle):
        """Dunes on the widest cells: as high as they are at the cells' corners, to the nearest step, and level or
        sloped between; what stands in the middle is the cell there. -> its cells' side, place and number (grid)"""
        cell, half = SIDES[-1], CELLS_MAX // 2 - 1
        lines = [(k - 0.5) * cell for k in range(-half, half + 2)]
        tops = {}
        for f in self.faces:
            for i, j, y in over(f, lines, lines):
                tops[(i, j)] = max(tops.get((i, j), -1e9), y)
        tops = {c: int(round(y / step)) * step for c, y in tops.items()}
        got = {}
        for i, j in tops:
            ys = [tops.get(c) for c in ((i, j), (i + 1, j), (i, j + 1), (i + 1, j + 1))]
            if None in ys or min(ys) >= to:
                continue
            nw, ne, sw, se = ys
            if nw == sw and ne == se and nw != ne:
                got[(i, j)] = ("we"[ne > nw], min(ys), max(ys))
            elif nw == ne and sw == se and nw != sw:
                got[(i, j)] = ("ns"[sw > nw], min(ys), max(ys))
            else:  # (level, or a dune's corner)
                got[(i, j)] = sorted(ys)[1]
        got[(half, half)] = middle
        i0, j0 = (min(c[k] for c in got) for k in (0, 1))
        self.cells = {(i - i0, j - j0): y for (i, j), y in got.items()}
        return cell, (int(lines[i0]), int(lines[j0])), tuple(max(c[k] for c in self.cells) + 1 for k in (0, 1))

    def fill(self):
        cell, (x0, z0), (wide, deep) = self.cell, self.at, self.size
        xs = [x0 + (i + a) * cell for i in range(wide) for a in AT]
        zs = [z0 + (j + a) * cell for j in range(deep) for a in AT]
        found, foot_of = {}, set()  # {(a column of spots, a row): its highest floor}, those of them on a wall's foot
        for f in self.faces:
            is_foot = steep(f)
            for i, j, y in over(f, xs, zs):
                if y > found.get((i, j), -1e9):
                    found[(i, j)] = y
                    (foot_of.add if is_foot else foot_of.discard)((i, j))
        n, least = len(AT), 1 if "walls" in self.row else 5
        rises, foot = ({}, {}), []  # {a cell that rises along x: (its height at one side, at the other)}, along z
        for c in ((i, j) for j in range(deep) for i in range(wide)):
            spots = {(a, b): (n * c[0] + a, n * c[1] + b) for a in range(n) for b in range(n)}
            seen = {k: found[s] for k, s in spots.items() if s in found}
            if len(seen) < least:
                continue
            gentle = {k: y for k, y in seen.items() if spots[k] not in foot_of}
            if len(gentle) * 2 < len(seen):
                foot.append(c)
                continue
            self.cells[c] = gentle.get((1, 1), sorted(gentle.values())[len(gentle) // 2])
            if len(gentle) == n * n:
                for axis in (0, 1):
                    lines = [[gentle[(k, m) if axis == 0 else (m, k)] for m in range(n)] for k in range(n)]
                    if LEVEL <= abs(lines[2][1] - lines[0][1]) <= SLOPE_MAX * cell and \
                            all(max(line) - min(line) < LEVEL for line in lines):
                        rises[axis][c] = (lines[0][1], lines[2][1])
        for axis in (0, 1):
            self.ramp(axis, rises[axis], foot)
        self.round()
        foot = [c for c in foot if c not in self.cells]
        while foot:  # (the rest of the walls' feet: as low as the floor beside them)
            low = {}
            for c in foot:
                ys = [round(self.height(*self.middle(m))) for m in ((c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1),
                                                                    (c[0], c[1] - 1)) if m in self.cells]
                if ys:
                    low[c] = min(ys)
            if not low:
                break
            self.cells.update(low)
            foot = [c for c in foot if c not in low]
        if "hole" in self.row:  # (what stands over it has a floor of its own: the ground under that)
            wide, y = self.row["hole"]
            for c in ((i, j) for j in range(self.size[1]) for i in range(self.size[0]) if (i, j) not in self.cells):
                if math.dist(self.middle(c), (self.x, self.z)) < wide:
                    self.cells[c] = y
        for x, y, z in self.row.get("steps", ()):
            self.cells[self.cell_at(x, z)] = y
        here = self.cell_at(self.x, self.z)
        need(here in self.cells, f"{self.row['name']}'s place has no floor in this ROM's room", code="temple-boss")
        self.cells[here] = self.under

    def ramp(self, axis, rises, foot):
        """The cells that rise along an axis, as ramps: each some runs of them side by side, straight enough to be one
        and enough of them; and the cells beside it that are nearly as high, or a wall's foot, with it"""
        runs, done, foot = {}, set(), set(foot)
        for c in sorted(rises, key=lambda c: (c[1 - axis], c[axis])):
            if c in done:
                continue
            run, ends = [c], [rises[c]]
            while True:
                on = (run[-1][0] + (axis == 0), run[-1][1] + (axis == 1))
                if on not in rises or (rises[on][1] > rises[on][0]) != (ends[0][1] > ends[0][0]):
                    break
                low, high = ends[0][0], rises[on][1]
                if any(abs(y - low - (high - low) * (k + 1) / (len(run) + 1)) > STRAIGHT for k, (_, y) in enumerate(ends)):
                    break
                run.append(on)
                ends.append(rises[on])
            done |= set(run)
            y0, y1 = round(ends[0][0]), round(ends[-1][1])
            if y0 != y1:
                runs.setdefault((y0, y1, c[axis], len(run)), []).append(c[1 - axis])
        for (y0, y1, first, long), them in runs.items():
            if len(them) < SAME_RAMP:
                continue
            brush = ((("e", "w"), ("s", "n"))[axis][y1 < y0], min(y0, y1), max(y0, y1))
            todo, seen = list(them), set(them)
            while todo:
                at = todo.pop()
                line = [(first + k, at) if axis == 0 else (at, first + k) for k in range(long)]
                self.cells.update(dict.fromkeys(line, brush))
                for n in (at - 1, at + 1):
                    on = [(first + k, n) if axis == 0 else (n, first + k) for k in range(long)]
                    if n not in seen and all(not isinstance(self.cells[c], tuple) and abs(
                            self.cells[c] - y0 - (y1 - y0) * (k + 0.5) / long) <= NEARLY if c in self.cells else c in foot
                            for k, c in enumerate(on)):
                        seen.add(n)
                        todo.append(n)

    def round(self):
        """Its level floors' heights rounded, until there are few enough"""
        level = {c: y for c, y in self.cells.items() if not isinstance(y, tuple)}
        ramps = len({y for y in self.cells.values() if isinstance(y, tuple)})
        for to in ROUNDS:
            got = {c: int(round(y / to)) * to for c, y in level.items()}
            if len(set(got.values())) + ramps <= BRUSHES:
                break
        self.cells.update(got)

    def cell_at(self, x, z):
        return int((x - self.at[0]) // self.cell), int((z - self.at[1]) // self.cell)

    def middle(self, c):
        return self.at[0] + (c[0] + 0.5) * self.cell, self.at[1] + (c[1] + 0.5) * self.cell

    def height(self, x, z):
        """How high the floor is at a spot, or None"""
        c = self.cell_at(x, z)
        y = self.cells.get(c)
        if not isinstance(y, tuple):
            return y
        way, low, high = y
        axis, sign = {"e": (0, 1), "w": (0, -1), "s": (1, 1), "n": (1, -1)}[way]
        ends = []
        for step in (-1, 1):
            k = list(c)
            while self.cells.get((k[0] + step * (axis == 0), k[1] + step * (axis == 1))) == y:
                k[axis] += step
            ends.append(self.at[axis] + (k[axis] + (step > 0)) * self.cell)
        t = ((x, z)[axis] - ends[0]) / (ends[1] - ends[0])
        return low + (high - low) * (t if sign > 0 else 1 - t)

    def clear(self, x, z):
        """A spot, or as far from it toward the boss's place as keeps Link off the walls"""
        far = math.dist((x, z), (self.x, self.z))
        for k in range(int(far // 10) + 1):
            at = [round(a + (b - a) * 10 * k / (far or 1)) for a, b in ((x, self.x), (z, self.z))]
            ys = [self.height(at[0] + i * OFF_WALLS, at[1] + j * OFF_WALLS) for i in (-1, 0, 1) for j in (-1, 0, 1)]
            if None not in ys and max(ys) - min(ys) < OFF_WALLS:
                return at
        return [x, z]

    def low(self):
        return min(y[1] if isinstance(y, tuple) else y for y in self.cells.values())

    def water(self, c):
        """The surface of the water over a cell, or None"""
        (x, z), y = self.middle(c), self.cells[c]
        y = y[2] if isinstance(y, tuple) else y
        return max((w["y"] for w in self.read["water"] if w["y"] > y and w["x"] <= x <= w["x"] + w["xlen"] and
                    w["z"] <= z <= w["z"] + w["zlen"]), default=None)


def papered(ground, papers):
    """({"floor", "wall", "ceiling"}: the game's own most of each, or None, {cell: its floor's, where that's another})"""
    cell, (x0, z0), (wide, deep) = ground.cell, ground.at, ground.size
    xs, zs = ([a + (k + 0.5) * cell for k in range(n)] for a, n in ((x0, wide), (z0, deep)))
    floors, most = {}, {"floor": Counter(), "wall": Counter(), "ceiling": Counter()}
    drawn = papers.drawn(*ground.row["ground"]) if "ground" in ground.row else []
    for id, use in papers.of(ground.read["files"]) + drawn:
        face = skins.facing(use)
        if min(p[1] for p in use.corners) >= ground.top and face != "ceiling":
            continue
        if face != "floor" or steep(use.corners):
            most["wall" if face == "floor" else face][id] += use.area
            continue
        for i, j, y in over(use.corners, xs, zs):
            c = (i, j)
            if c in ground.cells:
                off = abs(y - (ground.height(xs[i], zs[j])))
                if off < floors.get(c, (100,))[0] - skins.SAME:
                    floors[c] = (off, id)
    most["floor"].update(id for _, id in floors.values())
    first = {k: v.most_common(1)[0][0] if v else None for k, v in most.items()}
    first["wall"] = first["wall"] or first["floor"]  # (a desert ends where its sand is too steep)
    others = {}
    for id, n in most["floor"].most_common(OTHER_LOOKS + 1)[1:]:
        more = {**others, **{c: i for c, (_, i) in floors.items() if i == id}}
        if n >= OTHER_LEAST and len({(ground.cells[c], ground.water(c), more.get(c)) for c in ground.cells}) <= len(LETTERS):
            others = more
    return first, others


def things(ground, drops):
    """What else the game has in it that a maker has too, each at its own spot"""
    out = []
    for a in ground.read["actors"]:
        x, _, z = a["pos"]
        y = ground.height(x, z)
        if y is None:
            continue
        pos = [x, round(y), z]
        if a["actor"] == "ACTOR_OBJ_TSUBO":
            out.append({"kind": "pot", "pos": pos, "drop": drops.get(a["params"] & 0x1F, "rupee_green")})
            continue
        got = temple_props.read(a)
        if got and got.get("prop") in temple_props.CALMING + ("bomb_flower",):
            out.append(dict({"kind": "prop"}, **{k: v for k, v in got.items() if k != "along"}, pos=pos,
                            yaw=int(a["yaw"] or 0)))
    return out


def arrives(ground, spawns):
    """(x, z, yaw): where Link comes in, as in the game: at the first of its scene's spawns that's on this floor, or, as
    he comes from another room, the side of this one that's nearest that"""
    for s in spawns:
        x, y, z = s["pos"]
        here = ground.height(x, z)
        if here is not None and abs(here - y) <= 60:
            return *ground.clear(x, z), s["yaw"] or 0
    x, z = min((ground.middle(c) for c in ground.cells),
               key=lambda p: min(math.dist(p, (s["pos"][0], s["pos"][2])) for s in spawns))
    return *ground.clear(x, z), round(math.degrees(math.atan2(ground.x - x, ground.z - z)) / 90) % 4 * 90


def lair(reads, fight, papers, looks, drops):
    row = fights.FIGHTS[fight]
    # (every one of Ocarina's is in the last of its scene's)
    read = next(r for r in reads if any(a["actor"] == row["actor"] for a in r["actors"])) if "actor" in row else reads[-1]
    ground = Ground(read, row)
    base = ground.low()
    own, others = papered(ground, papers)
    keys, legend, plan = {}, {}, {}
    steps = {ground.cell_at(x, z) for x, _, z in row.get("steps", ())}
    for c in sorted(ground.cells, key=lambda c: (c[1], c[0])):
        y, water = ground.cells[c], ground.water(c)
        brush = {"slope": y[0], "from": y[1] - base, "to": y[2] - base} if isinstance(y, tuple) else {"floor": y - base}
        if water is not None:
            brush["water"] = water - base
        if "hot" in row and not isinstance(y, tuple) and y <= row["hot"]:
            brush["surface"] = "hot"
        if c in steps or \
                "climbs" in row and max(abs(a - b) for a, b in zip(ground.middle(c), row["climbs"])) < row["climbs"][2]:
            brush["climb"] = True
        if c in others:
            brush["look"] = others[c]
        key = repr(brush)
        if key not in keys:
            need(len(keys) < len(LETTERS), f"{row['name']}'s room has more than {len(LETTERS)} kinds of floor",
                 code="temple-letters")
            keys[key] = LETTERS[len(keys)]
            legend[keys[key]] = brush if set(brush) != {"floor"} else brush["floor"]
        plan[c] = keys[key]
    wide, deep = ground.size
    look = {part: {"texture": own[part]} if own[part] else plain for part, plain in zip(("floor", "wall", "ceiling"), looks)}
    room = {"name": "lair", "at": list(ground.at), "cell": ground.cell, "floor": base, "height": ground.top - base,
            "cells": ["".join(plan.get((i, j), ".") for i in range(wide)) for j in range(deep)], "legend": legend,
            "look": look, **({"ceiling": False} if row.get("open") else {})}
    x, _, z, under, _ = row["at"]
    room["put"] = [{"kind": "boss", "fight": fight, "pos": [x, under, z]}] + things(ground, drops)
    x, z, yaw = arrives(ground, [s for r in reads for s in r["spawns"]])
    return room, {"room": "lair", "pos": [x, round(ground.height(x, z)), z], "yaw": yaw, "mode": "stand"}
