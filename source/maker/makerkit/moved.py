"""
A project's scene written somewhere else, the whole of it. A fight of the game's that works at one place only
(fights.py's "at": Goht runs a ring round the middle of the world) is wherever its maker put it in the project; its scene
is written moved over until that spot is the game's. Every room, way, thing, area, path, spawn and film of the scene
moves with it, so nothing in the project, or in how it plays, is any different for it.

  moved(project) -> (the project to write: a copy where a scene of it moves,
                     {its scene's place in the list: Move})
  scene_moved(scene, by), film_moved(film, by): a scene, and a cutscene in it, `by` (dx, dy, dz)
"""

import types
from collections import namedtuple

from . import fights, rooms
from .base import MakerError, Quiet, Report, checking

# How a scene moved (`by`: (dx, dy, dz)), for the fight `fight` in its room `room`, the `put`-th thing put there
Move = namedtuple("Move", "by fight room put")
STILL = (0, 0, 0)


def _numbers(v, n):
    return isinstance(v, (list, tuple)) and len(v) == n and \
        all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in v)


# Each takes a value of the project's and `by`, and gives it moved; one that isn't what it should be, as it is (the
# build says so where it is)

def _spot(v, by):
    """[x, y, z]"""
    return [c + d for c, d in zip(v, by)] if _numbers(v, 3) else v


def _flat(v, by):
    """[x, z]"""
    return [v[0] + by[0], v[1] + by[2]] if _numbers(v, 2) else v


def _area(v, by):
    """[x0, z0, x1, z1] (from the floor up), or [x0, y0, z0, x1, y1, z1]"""
    if _numbers(v, 4):
        return _flat(v[:2], by) + _flat(v[2:], by)
    return _spot(v[:3], by) + _spot(v[3:], by) if _numbers(v, 6) else v


def _keys(value, by, **how):
    """A dict, those of its keys that are named moved, each as it says"""
    if not isinstance(value, dict):
        return value
    return dict(value, **{k: f(value[k], by) for k, f in how.items() if k in value})


def _each(f):
    """A list, each value of it moved by `f`"""
    return lambda v, by: [f(x, by) for x in v] if isinstance(v, (list, tuple)) else v


def _when(v, by):
    return _keys(v, by, beaten=_area, inside=_area)


def _look(v, by):
    """What an event looks at: a spot, or {"at": a spot, "seconds": n}"""
    return _keys(v, by, at=_spot) if isinstance(v, dict) else _spot(v, by)


def _hours(v, by):
    return _keys(v, by, at=_spot, walk=_each(_spot))


def _thing(v, by):
    """A thing put in a room (one by its cell goes with its room, and so does a path's point that's a cell)"""
    return _keys(v, by, pos=_spot, path=_each(_spot), when=_when, look=_look, hours=_each(_hours),
                 stands=_each(_spot))


def _pad(v, by):
    return _keys(v, by, box=_area)


def _piece(v, by):
    return _keys(v, by, at=_flat)


def _room(v, by):
    if not isinstance(v, dict):
        return v
    out = _keys(v, by, box=_area, at=_flat, exits=_each(_pad), pieces=_each(_piece), put=_each(_thing))
    if "box" not in v and "at" not in v:
        out["at"] = _flat([0, 0], by)
    if by[1]:
        floor = v.get("floor", 0)
        out["floor"] = floor + by[1] if isinstance(floor, (int, float)) else floor
    return out


def _spawn(v, by):
    return _keys(v, by, pos=_spot)


def _doll(v, by):
    return _keys(v, by, pos=_spot)


def _picture(v, by):
    return _keys(v, by, dolls=lambda dolls, b: {who: _doll(d, b) for who, d in dolls.items()}
                 if isinstance(dolls, dict) else dolls)


def _clip(v, by):
    """A clip of a film: where its camera is and looks, where its actor goes or faces, where its dolls stand"""
    return _keys(v, by, eye=_spot, look=_spot, to_eye=_spot, to_look=_spot, to=_spot, toward=_spot,
                 pictures=_each(_picture))


def _track(v, by):
    return _keys(v, by, clips=_each(_clip))


def film_moved(film, by):
    return _keys(film, by, tracks=_each(_track))


def _walls(scene):
    """The axis of the wall each of a scene's ways is in (0: a wall along z, 2: along x), by its place in the list"""
    with checking(Report()):
        try:
            tr = rooms.Translation(scene, lambda *a: [], lambda *a: rooms.scenekit.WAY_BACK)
            tr.read_ways()
        except (MakerError, Quiet):
            return {}
    return {w.k: w.axis for w in tr.ways}


def scene_moved(scene, by):
    out = _keys(scene, by, rooms=_each(_room), spawns=_each(_spawn))
    doors = scene.get("doors")
    if isinstance(doors, list) and doors:
        # A way's "at" is a spot, or a number: how far along its wall
        walls = _walls(scene)
        out["doors"] = [_keys(d, by, at=lambda at, b, k=k: _flat(at, b) if isinstance(at, (list, tuple)) else at if
                              at is None or k not in walls else at + (b[2] if walls[k] == 0 else b[0]))
                        for k, d in enumerate(doors)]
    return out


def fixed_fight(scene):
    """The first of a scene's fights of a set place: (its name, its room's number, its number in what's put there, where
    it stands: its floor's spot), or None (the build says what's wrong with one that can't be read)"""
    for i, room in enumerate(scene["rooms"]):
        put = room.get("put") if isinstance(room, dict) else None
        for k, item in enumerate(put if isinstance(put, list) else []):
            name = item.get("fight") if isinstance(item, dict) and item.get("kind") == "boss" else None
            if not (isinstance(name, str) and name in fights.FIGHTS and fights.fixed(fights.FIGHTS[name])):
                continue
            with checking(Report()):
                try:
                    r = rooms.GridRoom(types.SimpleNamespace(name="", kind="dungeon", outdoor=False), i, room)
                    x, _, z = r.placed(item, "")["pos"]
                    y = r.floor_at(x, z)
                except (MakerError, Quiet, TypeError, KeyError):
                    return None
            return None if y is None else (name, i, k, (x, y, z))
    return None


def moved(project):
    scenes, moves = project.get("scenes"), {}
    for n, scene in enumerate(scenes if isinstance(scenes, list) else []):
        found = fixed_fight(scene) if isinstance(scene, dict) and isinstance(scene.get("rooms"), list) else None
        if found is not None:
            name, i, k, spot = found
            x, _, z, floor = fights.FIGHTS[name]["at"][:4]
            moves[n] = Move(tuple(int(round(a - b)) for a, b in zip((x, floor, z), spot)), name, i, k)
    if not any(m.by != STILL for m in moves.values()):
        return project, moves
    names = {str(s.get("name", f"scene{n}")): n for n, s in enumerate(scenes) if isinstance(s, dict)}
    out = dict(project, scenes=[scene_moved(s, moves[n].by) if n in moves else s for n, s in enumerate(scenes)])
    films = project.get("cutscenes")
    if isinstance(films, list):
        def of(film):
            n = names.get(str(film.get("scene"))) if isinstance(film, dict) else None
            return film_moved(film, moves[n].by) if n in moves else film
        out["cutscenes"] = [of(film) for film in films]
    return out, moves
