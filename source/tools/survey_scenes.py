#!/usr/bin/env python3
"""
Map survey: finds where a boss arena fits best in a scene (Termina Field and Great Bay Coast for the Map survey
workflow; any scene with `tools/kit.py survey SCENE_X`).

Reads the scenes' own files out of the extracted ROM (decomp/extracted/n64-us/baserom/, made by the build from your
ROM) and writes only numbers derived from them, never game data: for each scene, where Link comes in, which actors
stand where (ids and positions), the water boxes, and the best spots for a round arena of a given radius (open, flat,
dry, no walls, no loading zones, and on ground the boss kit takes: scenekit's ground_at, ModBoss_IsSafeGround's
rule, so no void, burning, sinking or steep floor), plus a coarse top-down map (heights in grey, water blue, walls
red, loading zones yellow, the best spots circled green) to look at.

It also measures the open space round every point (open_space): how far it is to the nearest place Link can't be or a
flyer would hit (no floor, a loading zone, water, ground too steep, a second floor over the ground, a wall rising over
the ground, a ceiling or overhang below a flyer's height, ground the boss kit refuses). The roomiest points are the
spots for a fight that flies round its arena (the first boss's flyer): `open_spots`, circled cyan on the map, each with
its clear radius, and the clear radius at each of the kit's own spots (`clear_at`, read from the kit: kit_spots).

    python3 tools/survey_scenes.py <extracted baserom dir> <actor_table.h> <out dir>

The scene files' parsing is tools/scenekit.py's (read_scene), shared with tools/kit.py room and survey.
"""

import json
import math
import re
import struct
import sys
import zlib
from pathlib import Path

from scenekit import actor_names, read_scene

MOD = Path(__file__).resolve().parents[1]
# The Map survey workflow's scenes: its report's key, the scene's id and file
SCENES = {
    "termina_field": ("SCENE_00KEIKOKU", "Z2_00KEIKOKU"),
    "great_bay_coast": ("SCENE_30GYOSON", "Z2_30GYOSON"),
}
RADII = (420, 620, 800)  # the first boss's Great Bay ring, his the lower arena ring, and roomier
STEP = 50.0  # Height samples
CENTRE_STEP = 100.0  # Candidate arena centres
MAP_PX = 256  # The map's longer side

# The open space (open_space)
OPEN_GRID = 50.0  # Its cells
OPEN_STEP_UP = 40.0  # A wall rising more than this over the ground closes it (Link can't walk over it)
OPEN_AIR = 650.0  # How high over the ground a flyer goes: a wall, a ceiling or a second floor under this closes it
OPEN_SLOPE = 0.7  # Ground steeper than this (its normal's y) closes it
OPEN_ARENA = 650.0  # The arena's radius the flatness is measured over
OPEN_MIN = 900.0  # The least clear radius a spot is listed with (the workflow's; kit.py survey's is 0, the top ones)
OPEN_KEEP = 12


def kit_spots(mod=MOD):
    """The boss kit's own arena spots, read from the kit: each of sArenaSpots' rows (src/kit/mod_boss_steer.inc.c)
    with its MODBOSS_SPOT_<NAME>_X/_Y/_Z (src/mod_boss_terrain.h), {name: {scene, room, x, y, z, radius}}"""
    defines = {m.group(1): float(m.group(2)) for m in re.finditer(
        r"^#define (MODBOSS_SPOT_\w+_[XYZ]) \(?(-?[\d.]+)f\)?", (mod / "src/mod_boss_terrain.h").read_text(), re.M)}
    code = (mod / "src/kit/mod_boss_steer.inc.c").read_text()
    table = code[code.index("sArenaSpots[] = {"):]
    table = table[:table.index("};")]
    out = {}
    for m in re.finditer(r"\{\s*(SCENE_\w+),\s*(-?\d+),\s*\{\s*MODBOSS_SPOT_(\w+)_X,\s*MODBOSS_SPOT_\w+_Y,"
                         r"\s*MODBOSS_SPOT_\w+_Z\s*\},\s*([\d.]+)f\s*\}", table):
        name = m.group(3)
        out[name] = {"scene": m.group(1), "room": int(m.group(2)), "radius": float(m.group(4)),
                     **{k: defines[f"MODBOSS_SPOT_{name}_{k.upper()}"] for k in "xyz"}}
    return out


def ground(col, x, z):
    """The top floor at (x, z) as the boss kit reads it (scenekit's ground_at), or None"""
    floors = col.ground_at(x, z)
    if not floors:
        return None
    g = floors[0]
    p = g["poly"]
    return {"y": g["y"], "exit": p["exit"], "floor_type": p["floor_type"], "floor_prop": p["floor_prop"],
            "layers": len(floors), "wet": col.wet(x, z, g["y"]), "kind": g["kind"], "safe": g["safe"]}


def ring_points(x, z, radius):
    pts = [(x, z)]
    for frac, n in ((1 / 3, 8), (2 / 3, 16), (0.95, 24)):
        for k in range(n):
            a = 2 * math.pi * k / n
            pts.append((x + math.cos(a) * radius * frac, z + math.sin(a) * radius * frac))
    return pts


def arena_spots(col, radius, keep=12):
    found = []
    x = col.min[0] + radius
    while x <= col.max[0] - radius:
        z = col.min[2] + radius
        while z <= col.max[2] - radius:
            g = [ground(col, px, pz) for px, pz in ring_points(x, z, radius)]
            if all(s is not None and not s["wet"] and s["safe"] for s in g):
                ys = [s["y"] for s in g]
                centre_y = g[0]["y"]
                spread = max(ys) - min(ys)
                mean = sum(ys) / len(ys)
                rough = math.sqrt(sum((y - mean) ** 2 for y in ys) / len(ys))
                walls = col.walls_near(x, z, radius, centre_y + 10, centre_y + 150)
                layered = sum(1 for s in g if s["layers"] > 1)
                score = rough + 0.25 * spread + 40.0 * walls + 20.0 * layered
                found.append({"x": round(x), "z": round(z), "y": round(centre_y), "spread": round(spread),
                              "rough": round(rough, 1), "walls": walls, "layered_points": layered,
                              "floor_types": sorted({s["floor_type"] for s in g}),
                              "score": round(score, 1)})
            z += CENTRE_STEP
        x += CENTRE_STEP
    found.sort(key=lambda c: c["score"])
    best = []
    for c in found:
        if all(math.hypot(c["x"] - b["x"], c["z"] - b["z"]) > radius for b in best):
            best.append(c)
        if len(best) >= keep:
            break
    return best


class OpenSpace:
    """The open space round every point of a scene's collision, on a grid of OPEN_GRID cells: each cell's ground (the
    top floor over it, or None) and its clear radius, how far it is to the nearest closed cell (no floor, a loading
    zone, water, steep ground, a second floor within OPEN_AIR over the ground, a wall rising over the ground by more
    than OPEN_STEP_UP and below OPEN_AIR over it, a ceiling under OPEN_AIR over it, ground the boss kit refuses,
    scenekit.ground_safe; and the grid's edge)"""

    def __init__(self, col, grid=OPEN_GRID, step_up=OPEN_STEP_UP, air=OPEN_AIR):
        self.grid = grid
        self.x0, self.z0 = col.min[0], col.min[2]
        self.nx = int((col.max[0] - col.min[0]) / grid) + 1
        self.nz = int((col.max[2] - col.min[2]) / grid) + 1
        nx, nz = self.nx, self.nz
        self.ground = [None] * (nx * nz)
        closed = bytearray(nx * nz)
        for j in range(nz):
            z = self.z0 + (j + 0.5) * grid
            for i in range(nx):
                x = self.x0 + (i + 0.5) * grid
                floors = col.ground_at(x, z)
                k = j * nx + i
                if not floors:
                    closed[k] = 1
                    continue
                g = floors[0]
                y, poly = g["y"], g["poly"]
                self.ground[k] = y
                if (not g["safe"] or poly["n"][1] < OPEN_SLOPE or col.wet(x, z, y) or
                        any(y - f["y"] < air for f in floors[1:])):
                    closed[k] = 1
        # Walls, and ceilings: each marks the cells it crosses where it's in a flyer's way over that cell's ground
        for poly in col.polys:
            ny = poly["n"][1]
            if ny > 0.5:
                continue
            ys = [v[1] for v in poly["v"]]
            lo, hi = min(ys), max(ys)
            for i, j in self.cells_under(poly["v"], ny < -0.5):
                k = j * nx + i
                g = self.ground[k]
                if g is None or closed[k]:
                    continue
                if (ny < -0.5 and g < lo < g + air) or (ny >= -0.5 and hi > g + step_up and lo < g + air):
                    closed[k] = 1
        self.closed = closed
        self.clear = self.distance(closed)

    def cell(self, x, z):
        return int((x - self.x0) / self.grid), int((z - self.z0) / self.grid)

    def cells_under(self, v, fill):
        """The cells a polygon crosses seen from above: along its edges (a wall's a line from above), and inside it
        too when `fill` (a ceiling)"""
        out = set()
        for k in range(3):
            (ax, _, az), (bx, _, bz) = v[k], v[(k + 1) % 3]
            steps = int(max(abs(bx - ax), abs(bz - az)) / (self.grid * 0.5)) + 1
            for t in range(steps + 1):
                out.add(self.cell(ax + (bx - ax) * t / steps, az + (bz - az) * t / steps))
        if fill:
            xs, zs = [p[0] for p in v], [p[2] for p in v]
            i0, j0 = self.cell(min(xs), min(zs))
            i1, j1 = self.cell(max(xs), max(zs))
            for i in range(i0, i1 + 1):
                for j in range(j0, j1 + 1):
                    x, z = self.x0 + (i + 0.5) * self.grid, self.z0 + (j + 0.5) * self.grid
                    d = [(v[(m + 1) % 3][0] - v[m][0]) * (z - v[m][2]) - (v[(m + 1) % 3][2] - v[m][2]) * (x - v[m][0])
                         for m in range(3)]
                    if all(e >= 0 for e in d) or all(e <= 0 for e in d):
                        out.add((i, j))
        return [(i, j) for i, j in out if 0 <= i < self.nx and 0 <= j < self.nz]

    def distance(self, closed):
        """Each cell's distance to the nearest closed cell or the grid's edge (two passes of a 3x3 chamfer: within a few
        percent of the straight line)"""
        nx, nz, g = self.nx, self.nz, self.grid
        diag = g * math.sqrt(2.0)
        inf = float("inf")
        d = [0.0 if closed[k] else inf for k in range(nx * nz)]
        for j in range(nz):
            for i in range(nx):
                k = j * nx + i
                if d[k] == 0.0:
                    continue
                edge = g * (min(i, j, nx - 1 - i, nz - 1 - j) + 0.5)
                best = min(d[k], edge)
                if i > 0:
                    best = min(best, d[k - 1] + g)
                if j > 0:
                    best = min(best, d[k - nx] + g)
                    if i > 0:
                        best = min(best, d[k - nx - 1] + diag)
                    if i < nx - 1:
                        best = min(best, d[k - nx + 1] + diag)
                d[k] = best
        for j in range(nz - 1, -1, -1):
            for i in range(nx - 1, -1, -1):
                k = j * nx + i
                best = d[k]
                if i < nx - 1:
                    best = min(best, d[k + 1] + g)
                if j < nz - 1:
                    best = min(best, d[k + nx] + g)
                    if i < nx - 1:
                        best = min(best, d[k + nx + 1] + diag)
                    if i > 0:
                        best = min(best, d[k + nx - 1] + diag)
                d[k] = best
        return d

    def at(self, x, z):
        """The clear radius at (x, z), and its ground (None if it has none)"""
        i, j = self.cell(x, z)
        if not (0 <= i < self.nx and 0 <= j < self.nz):
            return 0.0, None
        k = j * self.nx + i
        return self.clear[k], self.ground[k]

    def flatness(self, x, z, radius):
        """The ground's spread (highest less lowest) and roughness (its deviation) over the disc"""
        ys = []
        i0, j0 = self.cell(x - radius, z - radius)
        i1, j1 = self.cell(x + radius, z + radius)
        for j in range(max(0, j0), min(self.nz, j1 + 1)):
            for i in range(max(0, i0), min(self.nx, i1 + 1)):
                cx, cz = self.x0 + (i + 0.5) * self.grid, self.z0 + (j + 0.5) * self.grid
                g = self.ground[j * self.nx + i]
                if g is not None and math.hypot(cx - x, cz - z) <= radius:
                    ys.append(g)
        if not ys:
            return None, None
        mean = sum(ys) / len(ys)
        return max(ys) - min(ys), math.sqrt(sum((y - mean) ** 2 for y in ys) / len(ys))

    def spots(self, least=OPEN_MIN, arena=OPEN_ARENA, keep=OPEN_KEEP):
        """The roomiest points (their clear radius at least `least`), each a clear radius apart from a roomier one's
        centre, with the flatness of an arena `arena` round them"""
        cells = sorted((k for k in range(self.nx * self.nz) if self.clear[k] >= least), key=lambda k: -self.clear[k])
        best = []
        for k in cells:
            i, j = k % self.nx, k // self.nx
            x, z = self.x0 + (i + 0.5) * self.grid, self.z0 + (j + 0.5) * self.grid
            if any(math.hypot(x - b["x"], z - b["z"]) < max(b["clear"], self.clear[k]) for b in best):
                continue
            spread, rough = self.flatness(x, z, arena)
            best.append({"x": round(x), "z": round(z), "y": round(self.ground[k]), "clear": round(self.clear[k]),
                         "arena_spread": None if spread is None else round(spread),
                         "arena_rough": None if rough is None else round(rough, 1)})
            if len(best) >= keep:
                break
        return best


def write_png(path, w, h, rgb_rows):
    raw = b"".join(b"\x00" + bytes(row) for row in rgb_rows)

    def chunk(tag, payload):
        c = struct.pack(">I", len(payload)) + tag + payload
        return c + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    Path(path).write_bytes(png)


def draw_map(col, path, circles, open_circles=()):
    sx = col.max[0] - col.min[0]
    sz = col.max[2] - col.min[2]
    scale = max(sx, sz) / MAP_PX
    w, h = max(1, int(sx / scale)), max(1, int(sz / scale))
    samples = [[ground(col, col.min[0] + (i + 0.5) * scale, col.min[2] + (j + 0.5) * scale) for i in range(w)]
               for j in range(h)]
    ys = [s["y"] for row in samples for s in row if s is not None]
    lo, hi = (min(ys), max(ys)) if ys else (0, 1)
    rows = []
    for j in range(h):
        row = []
        for i in range(w):
            s = samples[j][i]
            if s is None:
                px = (0, 0, 0)
            else:
                v = int(40 + 200 * (s["y"] - lo) / max(1.0, hi - lo))
                px = (v, v, v)
                if s["wet"]:
                    px = (30, 60, 140 + v // 4)
                if s["exit"]:
                    px = (230, 200, 40)
            row.extend(px)
        rows.append(row)
    for wall in col.polys:
        if abs(wall["n"][1]) > 0.5:
            continue
        # Its outline seen from above
        for k in range(3):
            a, b = wall["v"][k], wall["v"][(k + 1) % 3]
            steps = int(max(abs(b[0] - a[0]), abs(b[2] - a[2])) / scale) + 1
            for t in range(steps + 1):
                i = int((a[0] + (b[0] - a[0]) * t / steps - col.min[0]) / scale)
                j = int((a[2] + (b[2] - a[2]) * t / steps - col.min[2]) / scale)
                if 0 <= i < w and 0 <= j < h:
                    rows[j][3 * i:3 * i + 3] = [200, 40, 40]
    for colour, list_ in (([40, 230, 60], circles), ([40, 220, 230], open_circles)):
        for c, r in list_:
            for k in range(180):
                a = 2 * math.pi * k / 180
                i = int((c["x"] + math.cos(a) * r - col.min[0]) / scale)
                j = int((c["z"] + math.sin(a) * r - col.min[2]) / scale)
                if 0 <= i < w and 0 <= j < h:
                    rows[j][3 * i:3 * i + 3] = colour
    write_png(path, w, h, rows)
    return {"px_per_unit": 1.0 / scale, "origin": [col.min[0], col.min[2]], "size": [w, h],
            "note": "x to the right, z downwards"}


def spawn_rooms(scene):
    """Each of the base layer's spawns' room, by its index in the spawn list (from the entrance list)"""
    info = scene["layers"][0]
    o, data = info.get("entrance_list"), scene["data"]
    rooms = {}
    if o is None:
        return rooms
    for n in range(len(info["spawns"]) * 2 + 8):
        if o + 2 * n + 2 > len(data):
            break
        index, room = data[o + 2 * n], data[o + 2 * n + 1]
        if index < len(info["spawns"]):
            rooms.setdefault(index, room)
    return rooms


def survey(decomp, scene_file, radii=RADII, least=OPEN_MIN, spots=(), room=None, near_spawn=None, keep=OPEN_KEEP):
    """One scene's survey from the extracted ROM (scenekit.read_scene): its layers' spawns and actors, bounds, counts,
    water boxes, the best centres for each radius (arena_spots), the roomiest points (OpenSpace's spots, at least
    `least` clear) and the clear radius at each of `spots` (kit_spots' rows of this scene). Each centre has the
    nearest spawn (distance, index, its height less the spawn's, its room) and the actors inside it (with `room`, only
    that room's); `near_spawn` keeps only the centres within that of a spawn. The collision, for a map, is "col" """
    names = actor_names(decomp)
    from scenekit import baserom  # noqa: E402
    scene = read_scene(baserom(decomp), scene_file)
    col = scene["collision"]
    entry = {"layers": {}}
    for layer, info in sorted(scene["layers"].items()):
        entry["layers"][layer] = {
            "link_spawns": [{"index": sp["index"], "pos": list(sp["pos"]), "yaw": sp["rot"][1]}
                            for sp in info["spawns"]],
            "transition_actors": len(info["transitions"])}
    for r, layers in enumerate(scene["rooms"]):
        for layer, info in layers.items():
            entry["layers"].setdefault(layer, {})[f"actors_{scene_file}_room_{r:02}"] = [
                {"id": a["id"], "name": names[a["id"]] if a["id"] < len(names) else hex(a["id"]),
                 "pos": list(a["pos"]), "yaw": a["rot"][1], "params": a["params"], "room": r}
                for a in info["actors"]]
    if col is None:
        entry["error"] = "no collision header"
        return entry
    entry["col"] = col
    entry["bounds"] = {"min": col.min, "max": col.max}
    entry["counts"] = {"vertices": len(col.vtx), "polys": len(col.polys)}
    entry["water"] = col.water
    base_layer = entry["layers"].get(0, {})
    spawns = base_layer.get("link_spawns", [])
    rooms_of = spawn_rooms(scene)
    props = [a for k, v in base_layer.items() if k.startswith("actors_") for a in v
             if room is None or a["room"] == room]

    def placed(c, r):
        near = min(((math.hypot(c["x"] - sp["pos"][0], c["z"] - sp["pos"][2]), sp) for sp in spawns),
                   key=lambda t: t[0], default=None)
        c["nearest_spawn"] = None if near is None else [round(near[0]), near[1]["index"]]
        if near is not None:
            c["spawn_rise"] = round(c["y"] - near[1]["pos"][1])
            c["spawn_room"] = rooms_of.get(near[1]["index"])
        inside = [a["name"] for a in props if math.hypot(c["x"] - a["pos"][0], c["z"] - a["pos"][2]) < r]
        c["actors_inside"] = {n: inside.count(n) for n in sorted(set(inside))}
        return near is not None and (near_spawn is None or near[0] <= near_spawn)

    entry["arena_spots"] = {}
    for r in radii:
        found = arena_spots(col, r, keep=keep if near_spawn is None else keep * 8)
        found = [c for c in found if placed(c, r) or (near_spawn is None and not spawns)]
        entry["arena_spots"][r] = found[:keep]
    # The open space: the roomiest points, and how roomy the kit's own spots are
    space = OpenSpace(col)
    entry["open_spots"] = [c for c in space.spots(least=least, keep=keep if near_spawn is None else keep * 8)
                           if placed(c, c["clear"]) or (near_spawn is None and not spawns)][:keep]
    entry["clear_at"] = {}
    for name, spot in spots:
        clear, y = space.at(spot["x"], spot["z"])
        spread, rough = space.flatness(spot["x"], spot["z"], OPEN_ARENA)
        entry["clear_at"][name] = {"x": spot["x"], "z": spot["z"], "y": None if y is None else round(y),
                                   "clear": round(clear), "arena_spread": None if spread is None else round(spread)}
    entry["open_params"] = {"grid": OPEN_GRID, "step_up": OPEN_STEP_UP, "air": OPEN_AIR, "slope": OPEN_SLOPE,
                            "arena": OPEN_ARENA, "least": least}
    return entry


def main():
    base, table, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    # The table is the decomp's include/tables/actor_table.h
    decomp = Path(table).resolve().parents[2]
    if base.resolve() != (decomp / "extracted/n64-us/baserom").resolve():
        sys.exit(f"{base} isn't {decomp}'s extracted ROM: the scenes are read from the decomp's own")
    report = {}
    kit = kit_spots()
    for key, (scene_id, scene_file) in SCENES.items():
        if not (base / scene_file).exists():
            report[key] = {"error": f"{scene_file} not found in {base}"}
            continue
        entry = survey(decomp, scene_file, spots=[(n, s) for n, s in kit.items() if s["scene"] == scene_id])
        col = entry.pop("col", None)
        if col is None:
            report[key] = entry
            continue
        circles = [(c, 620) for c in entry["arena_spots"][620][:5]] + [(c, 420) for c in entry["arena_spots"][420][:5]]
        open_circles = [(c, c["clear"]) for c in entry["open_spots"][:4]]
        entry["map"] = draw_map(col, out / f"{key}.png", circles, open_circles)
        report[key] = entry
        print(f"== {key}: {len(col.polys)} polys, {len(col.water)} water boxes")
        for r in RADII:
            for c in entry["arena_spots"][r][:6]:
                print(f"   r={r}: ({c['x']}, {c['y']}, {c['z']}) spread {c['spread']} rough {c['rough']} "
                      f"walls {c['walls']} score {c['score']} spawn {c['nearest_spawn']} inside {c['actors_inside']}")
        for c in entry["open_spots"]:
            print(f"   open: ({c['x']}, {c['y']}, {c['z']}) clear {c['clear']} arena spread {c['arena_spread']} "
                  f"rough {c['arena_rough']} spawn {c['nearest_spawn']} inside {c['actors_inside']}")
        for name, c in entry["clear_at"].items():
            print(f"   kit spot {name}: ({c['x']}, {c['y']}, {c['z']}) clear {c['clear']} "
                  f"arena spread {c['arena_spread']}")
    (out / "survey.json").write_text(json.dumps(report, indent=1))
    print(f"wrote {out}/survey.json")


if __name__ == "__main__":
    main()
