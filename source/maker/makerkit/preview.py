"""
The editor's 3D view (maker/web/editor/src/rooms/room3d.js; maker/README.md, "The 3D view"): a project's scene as the
game will draw it. Its rooms come from makerkit's own translation (rooms.Translation, the build's: each room's faces,
then the kit's walls stood apart at its ways, scenekit.Scene.stood), and each face gets the colour, texture
coordinates and texture the kit's writer gives the game (scenekit.room_c: Mesh's vertex colours with the scene's light
baked in, modelkit.planar_uv, texkit's textures as the RDP reads them); then markers for what the editor picks. The
translation is the build's without the kit's checks and the parts' things (the check runs those): a scene with a
problem is drawn as far as it can be, its problems in the answer. Standard library only, no file read: the app calls it
in its worker after each edit (APP_CALLS), the same in CPython and Pyodide.

  scene(S, project, scene, room=None) -> {
    "scene": n, "room": the room asked for (None: all), "name", "kind", "outdoor", "lit" (an outdoor scene is lit by
    the game's lights through the day: its rooms' colours are before their light, its groups have "normals"),
    "lights": [LIGHT, ...] (what falls on its models, and on its rooms if it's lit: one, or dawn's, day's, dusk's and
    night's),
    "ok": no problem found, "error": the first error's words, "diagnostics": [{"level", "code", "path", "message"}]
    (makerkit's, each at its JSON Pointer),
    "bounds": [x0, y0, z0, x1, y1, z1] of what's drawn (None: nothing),
    "rooms": [ROOM, ...] (every room of the scene, in its order),
    "markers": [MARKER, ...], "textures": {name: TEXTURE} (each one a group draws), "times": {step: ms}}

  ROOM: {"index", "name", "ptr" ("/scenes/0/rooms/2"), "ok" (it was read), "drawn" (its triangles are here), "kind"
    ("grid" or "box"), "floor" (its base height), "top" (its walls' top), "ceiling", "bounds",
    "grid": {"cell": side, "origin": [x, z] (cell (0, 0)'s north-west corner), "columns", "rows", "cells": the plan's
             rows} (a grid room's: cell (column, row) spans x origin + column * cell, z origin + row * cell),
    "box": [x0, z0, x1, z1] (a box room's), "water": [{"y", "box": [x0, z0, x1, z1]}],
    "triangles": how many, "groups": [GROUP, ...]}
  GROUP: its triangles of one texture and tint, three vertices each (no index), every value as the room's Vtx has it:
    {"texture": a name of "textures" or None (untextured), "tint": [r, g, b, a] or None (a scrolling texture's colour,
     drawn see-through under 255: the texel times the tint times the vertex's colour), "scroll": [s, t] or None (its
     speed: quarter texels a frame, 20 frames a second), "count": vertices,
     "positions": bytes (int16 x, y, z, little-endian: the game's units, y up, north -z),
     "colors": bytes (uint8 r, g, b, a: the vertex's colour, its light baked in),
     "uvs": bytes (int16 s, t, little-endian: 1/32 texel, as the Vtx has them),
     "normals": bytes (int8 x, y, z, 127: the way it faces, as its light falls), or None (its light's in its colour)}
  LIGHT: {"ambient": [r, g, b], "dirs": [[x, y, z], [x, y, z]] (toward each of its two lights), "colours": [[r, g, b],
    [r, g, b]], "fog": [r, g, b], "near" (where the fog begins, 0 to 1000 of the depth)}
  TEXTURE: {"name", "width", "height", "format" (the game's: I4 or I8), "rgba": bytes (row 0 first, its t = 0),
    "wrap": [s, t] ("wrap", "mirror" or "clamp"), "filter" ("bilinear" or "point")}
  MARKER: {"type", "kind", "ptr" (its JSON Pointer in the project), "room" (its room's index), "pos": [x, y, z],
           "yaw" (degrees, 0 facing +z (south), 90 +x (east)), "cell": [column, row] (None in a box room), ...}:
    a spawn ("/scenes/0/spawns/1"; "kind" its mode, "name");
    a thing put in a room ("/scenes/0/rooms/2/put/1"; "kind" its part's kind, "name" if it has one, "item" the thing
      as the project has it, for the look it's drawn with, "path": [[x, y, z], ...] where one with a path goes, from its
      own place);
    a piece ("/scenes/0/rooms/2/pieces/0"; "kind" column, block...; "bounds" [x0, y0, z0, x1, y1, z1] its model's);
    a way ("/scenes/0/doors/3"; "kind" door, shutter, boss, hall, opening; "rooms": [behind, facing] (indexes),
      "pos" its doorway's middle on its floor, "yaw" facing the second room, "lock", "wide", "tall", and "deep": the
      wall it's in, its two rooms' walls stood that far apart);
    an exit ("/scenes/0/rooms/5/exits/0" (a room's exit box) or "/scenes/0/rooms/5/legend/X" (a brush's "exit");
      "kind" "box" or "brush", "to", "cells": [[column, row], ...] (a grid room's), "pads": [[x0, z0, x1, z1, y], ...]
      (its floor's, as the game has it), "pos" the first pad's middle).
  With `room`, only that room is drawn (the translation's: its walls as the whole scene has them) and only its
  markers are given (a way's if it's one of the way's rooms).

  textures(S) -> {"textures": [{"name", "width", "height", "rgba": bytes, "mean"}, ...]}: a SWATCH-texel swatch of
    every texture a look can name (texkit's TILED_TEXTURES), as the game samples it, for pickers. A face drawn with
    one is its colour brightened by 1 / mean (so it keeps its colour on average) times the texel.

  piece(S, kind) -> {"groups", "textures", "box", "scale"}: a piece of scenery alone, in the stone it has unasked, as
    makerkit/models.py answers a model (its picture in the palette).

S is the app's worker state (S.manifest, the runtime's Runtime; S.plain and S.bps aren't read). The command line:

    python3 -m makerkit.preview PROJECT.json [--scene n] [--room n] [--runtime runtime.json] [--out FILE.json]
        [--textures]

writes the answer as JSON (its bytes {"$bytes": base64}), the fixture the editor's dev page shows.
"""

import array
import json
import math
import sys
import time

from . import game_textures, rooms
from .base import BACK, Report, checking, guard, need, pointer, warn
from .parts import props, puzzles, things

import modelkit  # noqa: E402 (the kit's tools/, which rooms.py puts on the path in a checkout)
import scenekit  # noqa: E402
import texkit  # noqa: E402

APP_CALLS = ("scene", "textures", "piece", "games")

SWATCH = 32  # textures()'s swatches: texels a side
PIECE_LOOK = scenekit.Tiled("rock", (150, 140, 124))  # a piece's look alone, for its picture (piece())
UV_ONE = 32  # A Vtx's texture coordinate for one texel (s10.5)
CACHE = 8  # Answers kept: a scene asked for again unchanged (an edit somewhere else) is the same answer
FILTER = "bilinear"  # The rooms' textures: drawn after the game's setup (Gfx_SetupDL25: G_TF_BILERP)
WRAP = ["wrap", "wrap"]  # ... each loaded G_TX_NOMIRROR | G_TX_WRAP both ways (scenekit's _tiled_dl, _material_dl)

_TEXTURES = {}  # name -> TEXTURE, made once a process
_LIFTS = {}  # a still texture's name -> its faces' colours' lift (1 / texkit.tiled_mean)
_ANSWERS = []  # [(key, answer)], the last CACHE


# ---------------------------------------------------------------------------------------------------------------------
# Textures


def games(S, id):
    """TEXTURE: one of the games' own (game_textures.py), from the maker's own ROM of it; without one, the stand-in a
    player without it sees"""
    entry = game_textures.look_of(id)
    need(entry is not None, f"no texture {id!r}", code="preview-texture")
    wrap = ["mirror" if m else "wrap" for m in entry.get("mirror", (0, 0))]
    if game_textures.there(S, game_textures.game_of(entry)):
        got = game_textures.picture(S, id)
        return dict(got, name=id, format=entry["format"], wrap=wrap, filter=FILTER)
    plain = texture(game_textures.STANDINS[entry["use"]])
    rgba = bytearray(plain["rgba"])
    for k, m in enumerate(entry["mean"]):
        rgba[k::4] = bytes(v * m // 255 for v in rgba[k::4])
    return dict(plain, name=id, rgba=bytes(rgba))


def texture(name):
    """TEXTURE: a room's still texture (texkit's TILED_TEXTURES: I4, TILED_SIZE a side, in the scene's file) or a
    scrolling one's (water, lava, mist: I8, TEXTURE_SIZE a side), its texels as the RDP widens them"""
    if name not in _TEXTURES:
        if name in texkit.TILED_TEXTURES:
            size, fmt = scenekit.TILED_SIZE, "I4"
            grey = bytes((p >> 4) * 17 for p in texkit.tiled_texture(name, size))
        else:
            need(name in scenekit.SCROLL_TEXTURES, f"no texture {name!r}", code="preview-texture")
            size, fmt = scenekit.TEXTURE_SIZE, "I8"
            grey = bytes(texkit.surface_texture(name, size))
        rgba = bytearray(len(grey) * 4)
        for k in range(3):
            rgba[k::4] = grey
        rgba[3::4] = b"\xff" * len(grey)  # (an I texel's alpha is its intensity, but neither material reads it)
        _TEXTURES[name] = {"name": name, "width": size, "height": size, "format": fmt, "rgba": bytes(rgba),
                           "wrap": list(WRAP), "filter": FILTER}
    return _TEXTURES[name]


def lift(name):
    """A still texture's faces' colours are brightened by this (scenekit's _tiled_dl)"""
    if name not in _LIFTS:
        _LIFTS[name] = 1.0 / texkit.tiled_mean(name)
    return _LIFTS[name]


def textures(S=None):
    """A swatch of every texture a look can name, for pickers"""
    out = []
    for name in texkit.TILED_TEXTURES:
        t = texture(name)
        w, h, src = t["width"], t["height"], t["rgba"]
        step = max(1, w // SWATCH)
        sw, sh = w // step, h // step
        rgba = bytearray(sw * sh * 4)
        for y in range(sh):
            for x in range(sw):
                for c in range(4):
                    total = sum(src[((y * step + dy) * w + x * step + dx) * 4 + c] for dy in range(step)
                                for dx in range(step))
                    rgba[(y * sw + x) * 4 + c] = (total + step * step // 2) // (step * step)
        out.append({"name": name, "width": sw, "height": sh, "rgba": bytes(rgba), "mean": round(1 / lift(name), 4)})
    return {"textures": out}


def piece(S, kind):
    """A piece of scenery alone, standing at the origin (this module's notes)"""
    need(kind in rooms.PIECE_SIZES, f"no piece {kind!r}", code="piece")
    sizes = {name: default for name, (default, _lo, _hi) in rooms.PIECE_SIZES[kind].items()}
    *parts, _hull = rooms.piece_faces(kind, sizes, 1)
    looks = rooms.piece_looks(kind, {}, PIECE_LOOK)
    drawn, box = _draw([(look.part() if isinstance(look, rooms.Look) else look, model)
                        for look, model in zip(looks, parts) if model], scenekit.Light().shade)
    used = [name for name in dict.fromkeys(g["texture"] for g in drawn) if name]
    groups = []
    for g in drawn:
        uvs = array.array("h", g["uvs"])
        size = texture(g["texture"])["width"] * UV_ONE if g["texture"] else 1
        groups.append({"texture": used.index(g["texture"]) if g["texture"] else None, "blend": "solid", "sides": 1,
                       "decal": False, "count": g["count"], "colors": g["colors"],
                       "positions": array.array("f", array.array("h", g["positions"])).tobytes(),
                       "uvs": array.array("f", (v / size for v in uvs)).tobytes()})
    return {"id": kind, "groups": groups, "textures": [texture(n) for n in used], "box": box, "scale": 1}


# ---------------------------------------------------------------------------------------------------------------------
# A scene's rooms


class _Translation(rooms.Translation):
    """The build's translation, each piece's bounds kept as it's drawn (the view's box to pick it by)"""

    def __init__(self, *args):
        super().__init__(*args)
        self.piece_bounds = {}

    def piece(self, f, r, k, p):
        before = {key: len(v) for key, v in f.model.items()}
        super().piece(f, r, k, p)
        pts = [q for key, v in f.model.items() for face in v[before.get(key, 0):] for q in face]
        if pts:
            self.piece_bounds[(r.index, k)] = _bounds(pts)


def _put_nothing(tr, room, item, where):
    return []  # (the parts' things are the check's: the view draws a marker for each)


def _exit_anywhere(to, where, key=None):
    return scenekit.WAY_BACK  # (where an exit leads is the check's; its floor is drawn the same)


def _bounds(pts):
    if not pts:
        return None
    return [min(p[0] for p in pts), min(p[1] for p in pts), min(p[2] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts), max(p[2] for p in pts)]


def _union(a, b):
    if a is None or b is None:
        return a or b
    return [min(a[k], b[k]) for k in range(3)] + [max(a[k], b[k]) for k in range(3, 6)]


def _le(kind, values):
    """Little-endian bytes of `values` as an array of `kind` ("h" int16, "B" uint8)"""
    a = array.array(kind, values)
    if sys.byteorder == "big" and a.itemsize > 1:
        a.byteswap()
    return a.tobytes()


def _s16(v):
    return -0x8000 if v < -0x8000 else 0x7FFF if v > 0x7FFF else v


def _part(S, id):
    """How much of its period's texels (scenekit's TILED_SIZE) one of the games' textures' width is: the stand-in's, all"""
    entry = game_textures.look_of(id)
    return entry["width"] / scenekit.TILED_SIZE if game_textures.there(S, game_textures.game_of(entry)) else 1


def _material(what, S=None):
    """(texture, tint, scroll), the colour its faces are shaded from, and its texture coordinates' function, as room_c
    draws a model part of this colour (None: drawn some other way, not here: an imported model's)"""
    if isinstance(what, scenekit.Filled):
        def uv(face, flat=modelkit.planar_uv(what.size, scenekit.TILED_SIZE, what.whole), part=_part(S, what.id)):
            return [(s * part, t * part) for s, t in flat(face)]
        return (what.id, None, None), tuple(what.tint), uv
    if isinstance(what, scenekit.Tiled):
        colour = tuple(min(255, round(c * lift(what.texture))) for c in what.colour)
        return (what.texture, None, None), colour, modelkit.planar_uv(what.size, scenekit.TILED_SIZE)
    if isinstance(what, scenekit.Scroll):
        return ((what.texture, tuple(what.colour), tuple(what.speed)), (255, 255, 255),
                modelkit.planar_uv(what.size, scenekit.TEXTURE_SIZE))
    if isinstance(what, scenekit.Pulse):
        return (None, tuple(what.colours[0]), None), (255, 255, 255), None  # (its first colour, still)
    if isinstance(what, (tuple, list)) and len(what) >= 3 and all(isinstance(c, (int, float)) for c in what[:3]):
        return (None, None, None), tuple(what[:3]), None
    return None


# When each of the day's four lights is at its fullest (scenekit.DayLight): dawn at 6:30, day at noon, dusk at 17:30,
# night at midnight, as binary angles round from noon
DAY_HOURS = [round((hour - 12) * 65536 / 24) for hour in (6.5, 12, 17.5, 0)]


def _lights(sc):
    """The LIGHTs that fall on a scene's models: its one, or its day's four, their directions the sun's by the clock
    (Environment_UpdateLights)"""
    out = []
    for k, light in enumerate(sc.light.times if sc.lit() else [sc.light]):
        dirs = [list(light.dir1), list(light.dir2)]
        if sc.lit():
            turn = DAY_HOURS[k] * math.pi / 32768
            sun = [-120 * math.sin(turn), 120 * math.cos(turn), 20 * math.cos(turn)]
            dirs = [sun, [-v for v in sun]]
        out.append({"ambient": list(light.ambient), "dirs": dirs, "colours": [list(light.colour1), list(light.colour2)],
                    "fog": list(light.fog), "near": light.fog_near})
    return out


def _draw(model, shade, S=None):
    """A room's model parts as GROUPs, and the bounds of their vertices (`shade` None: lit as it's drawn)"""
    groups = {}
    lo, hi = [32767] * 3, [-32768] * 3
    for part in model:
        if not isinstance(part[1], (list, tuple)):
            continue
        how = _material(part[0], S)
        if how is None:
            continue
        key, colour, uv = how
        g = groups.get(key)
        if g is None:
            g = groups[key] = (array.array("h"), array.array("B"), array.array("h"), array.array("b"))
        pos, col, tex, nor = g
        for face in part[1]:
            if len(face) < 3:
                continue
            # (Mesh._flush's: the vertex's colour the face's shade, its point and coordinates rounded)
            normal = modelkit.face_normal_f(face)
            c = [max(0, min(255, int(round(v)))) for v in (shade(colour, normal) if shade else colour)] + [255]
            pts = [[_s16(int(round(v))) for v in p] for p in face]
            st = [(_s16(int(round(s * UV_ONE))), _s16(int(round(t * UV_ONE)))) for s, t in uv(face)] if uv else \
                [(0, 0)] * len(face)
            for p in pts:
                for k in range(3):
                    if p[k] < lo[k]:
                        lo[k] = p[k]
                    if p[k] > hi[k]:
                        hi[k] = p[k]
            for i in range(1, len(face) - 1):
                for v in (0, i, i + 1):
                    pos.extend(pts[v])
                    col.extend(c)
                    tex.extend(st[v])
            if not shade:
                nor.extend(([int(127 * v) for v in normal] + [127]) * (3 * (len(face) - 2)))
    out = []
    for (name, tint, scroll), (pos, col, tex, nor) in groups.items():
        if sys.byteorder == "big":
            pos.byteswap()
            tex.byteswap()
        out.append({"texture": name, "tint": list(tint) if tint else None, "scroll": list(scroll) if scroll else None,
                    "count": len(pos) // 3, "positions": pos.tobytes(), "colors": col.tobytes(),
                    "uvs": tex.tobytes(), "normals": None if shade else nor.tobytes()})
    return out, (lo + hi if hi[0] >= lo[0] else None)


def _cell_of(r, x, z):
    """The project's cell [column, row] of a grid room at (x, z) (None outside its plan, or a box room)"""
    if r.boxed or r.origin is None:
        return None
    c, w = math.floor((x - r.origin[0]) / r.cell_size), math.floor((z - r.origin[1]) / r.cell_size)
    rows = r.desc.get("cells") or []
    if 0 <= w < len(rows) and 0 <= c < len(rows[w]):
        return [c, w]
    return None


def _where(r, item, what, floor=False):
    """(x, y, z, cell) of a thing that stands on a cell or at a pos (on the floor there, `floor`)"""
    if "cell" in item:
        x, y, z = r.spot(item["cell"], what)
        return x, y, z, list(item["cell"])
    pos = item.get("pos")
    need(isinstance(pos, (list, tuple)) and len(pos) == 3 and all(isinstance(v, (int, float)) and
                                                                  not isinstance(v, bool) for v in pos),
         f"{what}: its pos is [x, y, z] (or its cell)", "pos", "pos-form")
    x, y, z = pos
    if floor:
        h = r.floor_at(x, z)
        y = y if h is None else round(h)
    return x, y, z, _cell_of(r, x, z)


def _yaw(item):
    yaw = item.get("yaw", 0)
    return yaw if isinstance(yaw, (int, float)) and not isinstance(yaw, bool) else 0


def _up(rt, item, how=things.up_of):
    """How far over its spot a thing's model stands, or out of its wall (parts/things.py)"""
    try:
        return how(rt, item)
    except (TypeError, ValueError, IndexError, ArithmeticError):
        return 0  # (a size half typed: the check says so)


def _exits(tr, r, n):
    """A room's exit MARKERs: its exit boxes', then each brush's with an "exit", from its grid as the game has it"""
    g, out, taken = r.grid, [], set()

    def pad(i, j):
        x0, z0, x1, z1 = g.box(i, j)
        c = g.cells[(i, j)]
        return [x0, z0, x1, z1, round(c.height((x0 + x1) / 2, (z0 + z1) / 2))]

    def marker(kind, ptr, to, keys):
        keys = sorted(keys, key=lambda k: (k[1], k[0]))
        pads = [pad(i, j) for i, j in keys]
        cells = []
        for i, j in keys:
            x0, z0, x1, z1 = g.box(i, j)
            cell = _cell_of(r, (x0 + x1) / 2, (z0 + z1) / 2)
            if cell is not None and cell not in cells:
                cells.append(cell)
        x0, z0, x1, z1, y = pads[0]
        return {"type": "exit", "kind": kind, "ptr": ptr, "room": r.index, "to": to, "cells": cells or None,
                "pads": pads, "pos": [(x0 + x1) / 2, y, (z0 + z1) / 2], "yaw": 0,
                "cell": cells[0] if cells else None}

    for k, e in enumerate(r.desc.get("exits") or []):
        if not (isinstance(e, dict) and isinstance(e.get("box"), (list, tuple)) and len(e["box"]) == 4 and
                all(isinstance(v, (int, float)) for v in e["box"])):
            continue
        x0, z0, x1, z1 = e["box"]
        keys = [(i, j) for (i, j) in g.cells if x0 <= (g.xs[i] + g.xs[i + 1]) / 2 <= x1 and
                z0 <= (g.zs[j] + g.zs[j + 1]) / 2 <= z1]
        if keys:
            taken.update(keys)
            out.append(marker("box", pointer(["scenes", n, "rooms", r.index, "exits", k]), e.get("to", "back"), keys))
    brushes = {}
    for key, c in g.cells.items():
        if key not in taken and c.exit is not None and c.brush is not None:
            brushes.setdefault(c.brush, []).append(key)
    legend = r.desc.get("legend") or {}
    for letter, keys in sorted(brushes.items()):
        b = legend.get(letter)
        out.append(marker("brush", pointer(["scenes", n, "rooms", r.index, "legend", letter]),
                          b.get("exit") if isinstance(b, dict) else None, keys))
    return out


def _markers(tr, desc, n, room, out):
    """Every MARKER of the scene (of `room` alone, if given), each read on its own: one that can't be read is left out,
    its problem the translation's (said where it is)"""
    marks = []
    for k, s in enumerate(desc.get("spawns") or []):
        with guard("spawns", k, topic="spawn"):
            where = f"scene {tr.name!r}, spawn {k}"
            need(isinstance(s, dict), f"{where}: a spawn is {{\"room\", \"cell\" or \"pos\", \"yaw\"}}",
                 code="spawn-form")
            r = tr.room(s.get("room", 0), where, "room")
            if room is None or r.index == room:
                x, y, z, cell = _where(r, s, where, floor=True)
                marks.append({"type": "spawn", "kind": s.get("mode", "walk"), "name": s.get("name"),
                              "ptr": pointer(["scenes", n, "spawns", k]), "room": r.index, "pos": [x, y, z],
                              "yaw": _yaw(s), "cell": cell})
    for r in tr.rooms:
        if room is not None and r.index != room:
            continue
        for k, item in enumerate(r.desc.get("put") or [] if isinstance(r.desc.get("put"), list) else []):
            with guard("rooms", r.index, "put", k, topic="put"):
                where = f"{r.where}, its put {k}"
                need(isinstance(item, dict), f"{where}: a thing is {{\"kind\", \"pos\" or \"cell\", ...}}",
                     code="put-form")
                spot = r.placed(item, where)
                (x, y, z), cell = spot["pos"], item.get("cell")
                mark = {"type": "thing", "kind": item.get("kind"), "ptr": pointer(["scenes", n, "rooms", r.index, "put",
                                                                                   k]),
                        "room": r.index, "pos": [x, y, z], "yaw": _yaw(spot),
                        "cell": list(cell) if cell else _cell_of(r, x, z)}
                if isinstance(item.get("name"), str):
                    mark["name"] = item["name"]
                if item.get("kind") == "thing":
                    up = spot.get("raise", 0)
                    mark["pos"][1] += (up if isinstance(up, (int, float)) else 0) + _up(tr.runtime, item)
                    if BACK in spot:
                        off = _up(tr.runtime, item, things.depth_of)
                        mark["pos"][0] -= spot[BACK][0] * off
                        mark["pos"][2] -= spot[BACK][1] * off
                if item.get("kind") == "prop":
                    mark["pos"][1] += props.rise(r, spot)
                if item.get("kind") == "enemy":
                    mark["pos"][1] += puzzles.rise(r, spot)
                if isinstance(spot.get("path"), list):  # (where it goes, from its own place: the view moves it along)
                    first = spot["path"][0]
                    mark["path"] = [[v - f for v, f in zip(p, first)] for p in spot["path"]]
                mark["item"] = item
                marks.append(mark)
        for k, p in enumerate(r.desc.get("pieces") or [] if isinstance(r.desc.get("pieces"), list) else []):
            with guard("rooms", r.index, "pieces", k, topic="piece"):
                where = f"{r.where}, piece {k}"
                need(isinstance(p, dict), f"{where}: a piece is {{\"piece\": ..., ...}}", "piece")
                if "cell" in p:
                    x, y, z, cell = _where(r, p, where)
                else:
                    at = p.get("at")
                    need(isinstance(at, (list, tuple)) and len(at) == 2, f"{where}'s at (or its cell): [x, z]", "at")
                    x, z = at
                    h = r.floor_at(x, z)
                    y, cell = (r.y if h is None else round(h)), _cell_of(r, x, z)
                marks.append({"type": "piece", "kind": p.get("piece"), "ptr": pointer(["scenes", n, "rooms", r.index,
                                                                                       "pieces", k]),
                              "room": r.index, "pos": [x, y, z], "yaw": _yaw(p), "cell": cell,
                              "bounds": tr.piece_bounds.get((r.index, k))})
        with guard("rooms", r.index, topic="exit"):
            marks += _exits(tr, r, n)
    for w in tr.ways:
        if room is not None and room not in (w.a.index, w.b.index):
            continue
        marks.append({"type": "way", "kind": w.kind, "ptr": pointer(["scenes", n, "doors", w.k]), "room": w.a.index,
                      "rooms": [w.a.index, w.b.index], "pos": list(w.pos()), "yaw": w.yaw, "lock": w.lock,
                      "wide": w.wide, "tall": w.tall, "deep": rooms.WAY_WALL, "cell": None})
    out["markers"] = marks


def _scene(S, project, n, room, out):
    times = out["times"]
    t0 = time.perf_counter()
    scenes = project.get("scenes") if isinstance(project, dict) else None
    need(isinstance(scenes, list) and isinstance(n, int) and not isinstance(n, bool) and 0 <= n < len(scenes),
         f"the project has no scene {n}", code="preview-scene")
    with guard("scenes", n, topic="scene"):
        desc = scenes[n]
        need(isinstance(desc, dict), "a scene is {\"name\": ..., \"rooms\": [...], ...}", code="scene-form")
        rt = getattr(S, "manifest", None)
        spawns = rt.value("MOD_MAKER_SPAWNS") if rt is not None and rt.has("MOD_MAKER_SPAWNS") else \
            scenekit.SPAWNS_MAX
        tr = _Translation(desc, _put_nothing, _exit_anywhere, spawns)
        tr.runtime = rt
        out.update(name=tr.name, kind=tr.kind, outdoor=tr.outdoor)
        need(room is None or (isinstance(room, int) and 0 <= room < len(desc["rooms"])),
             f"scene {tr.name!r} has no room {room}", code="preview-room")
        # As rooms.Translation.make, past its problems: what can be read is drawn
        with guard(topic="scene"):
            tr.read_exits()
        with guard(topic="scene"):
            tr.read_ways()
        with guard(topic="spawn"):
            tr.read_spawns()
        made = {}
        for r in tr.rooms:
            if room is None or r.index == room:
                with guard("rooms", r.index, topic="room"):
                    made[r.index] = tr.faces(r)
        count = len(desc["rooms"])
        times["translate"] = (time.perf_counter() - t0) * 1000
        t1 = time.perf_counter()
        sc = scenekit.Scene(about=str(desc.get("about", tr.name)), spawns=tr.spawns, exits=[scenekit.WAY_BACK],
                            rooms=[scenekit.Room(made[i][0], made[i][1]) if i in made else scenekit.Room([], [])
                                   for i in range(count)],
                            doors=[scenekit.Door(w.kind, w.pos(), w.yaw, (w.a.index, w.b.index), lock=w.lock)
                                   for w in tr.ways], outdoor=tr.outdoor)
        try:
            stood = sc.stood()
        except Exception as e:  # (a scene the kit's checks refuse: its walls drawn as the rooms have them)
            warn(f"scene {tr.name!r}: its walls at its ways are drawn as the rooms have them (the kit couldn't stand "
                 f"them apart: {e})", code="preview-stood")
            stood = [(rm.model, rm.collision) for rm in sc.rooms]
        out["lit"] = sc.lit()
        out["lights"] = _lights(sc)
        shade = None if sc.lit() else sc.light.shade
        times["stand"] = (time.perf_counter() - t1) * 1000
        t2 = time.perf_counter()
        read = {r.index: r for r in tr.rooms}
        used = set()
        for i in range(count):
            r = read.get(i)
            d = desc["rooms"][i]
            entry = {"index": i, "name": r.name if r else (d.get("name", f"room{i}") if isinstance(d, dict) else
                                                          f"room{i}"),
                     "ptr": pointer(["scenes", n, "rooms", i]), "ok": r is not None, "drawn": i in made,
                     "kind": None, "floor": None, "top": None, "ceiling": None, "bounds": None, "grid": None,
                     "box": None, "water": [], "triangles": 0, "groups": []}
            if r is not None:
                entry.update(kind="box" if r.boxed else "grid", floor=r.y, top=r.top, ceiling=r.ceiling)
                if r.boxed:
                    entry["box"] = list(d["box"])
                else:
                    rows = d["cells"]
                    entry["grid"] = {"cell": r.cell_size, "origin": list(r.origin), "columns": len(rows[0]),
                                     "rows": len(rows), "cells": list(rows)}
            if i in made:
                entry["groups"], entry["bounds"] = _draw(stood[i][0], shade, S)
                entry["triangles"] = sum(g["count"] for g in entry["groups"]) // 3
                entry["water"] = [{"y": w.y, "box": [w.lo[0], w.lo[1], w.hi[0], w.hi[1]]}
                                  for w in made[i][2]]
                used.update(g["texture"] for g in entry["groups"] if g["texture"])
                out["bounds"] = _union(out["bounds"], entry["bounds"])
            out["rooms"].append(entry)
        out["textures"] = {name: games(S, name) if game_textures.is_one(name) else texture(name)
                           for name in sorted(used)}
        times["draw"] = (time.perf_counter() - t2) * 1000
        t3 = time.perf_counter()
        _markers(tr, desc, n, room, out)
        times["markers"] = (time.perf_counter() - t3) * 1000


def scene(S, project, scene, room=None):
    """The scene `scene` of the project (a dict, or its JSON text) as the game will draw it (this module's notes)"""
    t0 = time.perf_counter()
    if isinstance(project, (str, bytes, bytearray)):
        project = json.loads(project)
    if room is not None and (type(room).__name__ == "JsNull" or repr(room) == "jsnull"):
        room = None  # (JavaScript's null, as Pyodide passes it: pyodide.ffi.jsnull)
    rt = getattr(S, "manifest", None)
    try:
        key = (json.dumps((project.get("scenes") or [])[scene], sort_keys=True), scene, room,
               rt.value("MOD_MAKER_SPAWNS") if rt is not None and rt.has("MOD_MAKER_SPAWNS") else None,
               [game_textures.there(S, game) for game in game_textures.GAMES])
    except (TypeError, ValueError, IndexError, AttributeError):
        key = None
    for k, answer in _ANSWERS:
        if key is not None and k == key:
            answer = dict(answer, times={"total": (time.perf_counter() - t0) * 1000, "cached": True})
            return answer
    out = {"scene": scene, "room": room, "name": None, "kind": None, "outdoor": False, "lit": False, "ok": False,
           "error": None, "diagnostics": [], "bounds": None, "lights": [], "rooms": [], "markers": [],
           "textures": {}, "times": {}}
    rep = Report()
    with checking(rep):
        with guard(topic="preview"):
            _scene(S, project, scene, room, out)
    out["diagnostics"] = rep.errors + rep.warnings
    out["ok"] = not rep.errors
    out["error"] = rep.errors[0]["message"] if rep.errors else None
    out["times"]["total"] = (time.perf_counter() - t0) * 1000
    if key is not None:
        _ANSWERS.append((key, out))
        del _ANSWERS[:-CACHE]
    return out


# ---------------------------------------------------------------------------------------------------------------------
# The command line


class State:
    """What the app's worker keeps (the calls' S), for the command line"""

    def __init__(self, manifest):
        self.manifest, self.plain, self.bps = manifest, None, None


def jsonable(v):
    """An answer as JSON: its bytes {"$bytes": base64}"""
    import base64

    if isinstance(v, (bytes, bytearray)):
        return {"$bytes": base64.b64encode(bytes(v)).decode("ascii")}
    if isinstance(v, dict):
        return {k: jsonable(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [jsonable(x) for x in v]
    return v


def main(argv=None):
    import argparse
    from pathlib import Path

    from .runtime import Runtime

    ap = argparse.ArgumentParser(prog="python3 -m makerkit.preview", description="A project's scene as the game will "
                                 "draw it, for the editor's 3D view (makerkit/preview.py)")
    ap.add_argument("project")
    ap.add_argument("--scene", type=int, default=0)
    ap.add_argument("--room", type=int)
    ap.add_argument("--runtime", default=str(Path(__file__).resolve().parents[1] / "out" / "runtime.json"),
                    help="the runtime's manifest (maker/out/runtime.json)")
    ap.add_argument("--out", help="the answer as JSON (its bytes base64), the dev page's fixture")
    ap.add_argument("--textures", action="store_true", help="textures() instead: every look's swatch")
    a = ap.parse_args(argv)
    S = State(Runtime(json.load(open(a.runtime))))
    if a.textures:
        answer = textures(S)
        summary = f"{len(answer['textures'])} textures"
    else:
        answer = scene(S, json.load(open(a.project)), a.scene, a.room)
        drawn = [r for r in answer["rooms"] if r["drawn"]]
        summary = (f"scene {answer['name']!r}: {len(drawn)} of {len(answer['rooms'])} rooms drawn, "
                   f"{sum(r['triangles'] for r in drawn)} triangles in "
                   f"{sum(len(r['groups']) for r in drawn)} groups, {len(answer['markers'])} markers, "
                   f"{len(answer['textures'])} textures; {answer['times']['total']:.1f} ms"
                   + ("" if answer["ok"] else f"; {len(answer['diagnostics'])} problems: {answer['error']}"))
    if a.out:
        with open(a.out, "w") as f:
            json.dump(jsonable(answer), f, separators=(",", ":"))
    print(f"makerkit.preview: {a.project}: {summary}" + (f" -> {a.out}" if a.out else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
