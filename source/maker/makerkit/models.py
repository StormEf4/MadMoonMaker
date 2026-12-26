"""
The game's own models, read from the maker's own ROM (maker/README.md, "The game's models"): what the editor draws in
its picker and its 3D view, so that a maker chooses a model by its look, never by a name or a number. Bytes in, a
picture's triangles out, the same in CPython and in the editor's worker (Pyodide):

  model(S, id, look)     one model of the runtime's list (runtime.json's "models": maker/runtime/parts/models.py), as
                         the game draws it: {"id", "groups": [{"texture": an index of "textures" or None, "blend":
                         "solid", "cut" (its clear texels left out) or "clear" (see-through), "sides": 1 or 2,
                         "decal", "shine" and "material" (gfxread.Group's, its tiles' textures as indexes), "count",
                         "positions": float32 x, y, z..., "colors": uint8 r, g, b, a..., "uvs": float32 s, t in
                         texels..., "normals": int8 x, y, z, 127 for one the scene's light falls on..., "bones": uint8
                         its limb...}], "textures": [{"width", "height", "rgba"}], "box": its bounds, "scale": the size
                         the game draws it at, "moves": its animation, or None for one still: {"frames": how many,
                         "frame": the one it's read at, "limbs": int16 x, y, z, child, sibling..., "joints": int16
                         each frame's joint table, the root's place then each limb's turn...}}; positions and box are
                         the model's own units, at the world's size once times the scale. `look`, all of it optional:
                         {"anim": the number of one of its animations, or the name of one of Link's, "frame": n,
                         "faces": [n, ...] (one for each of its "faces"), "paints": [[r, g, b], ...] (one for each of
                         its "paints"), "wears": {a segment: a texture's address, or [a display list's]}, "prim" and
                         "env": [r, g, b, a], "flat": true (a picture: gfxread.FLAT), "cloud": true (seen through:
                         gfxread.CLOUD), "combine": [w0, w1], "lod": 0 to 1, "limbs": {a limb's number, from 1:
                         {"draw": another list's address in place of its own (0: none), "after": [[a list drawn on it
                         too, [x, y, z, rx, ry, rz], its scale], ...], "prim", "env", "size"}} (what only its actor
                         gives it)}

S is the editor's worker's state, as gameroom.py's: S.manifest the runtime's, S.plain the maker's own ROM, S.oot their
Ocarina of Time's or None (an id that starts "oot:" is one of its models: oot.py). Where each
object's file is is the manifest's; the rest is read from the ROM as the game reads it (gfxread.py). What comes out is
for the maker's own screen: it's the ROM's, never saved into a project, a patch or the repository.
"""

import array
import time

from . import acts, gameroom, gfxread, oot
from .base import need
from .runtime import Runtime

APP_CALLS = ("model",)

FILES_KEPT = 24  # Objects' files kept read, the last used (one object has several models)
_CACHE = {"plain": None, "files": {}}
KEEPS = {4: "GAMEPLAY_KEEP", 5: "GAMEPLAY_DANGEON_KEEP"}
LENT = 0x20  # Another file's picture, given at a segment: read as a segment this many on, past any of the console's


def _files(S, rt):
    """{a row of the ROM's file table: its bytes}'s reader, kept while the ROM is the same"""
    plain, rows = gameroom._rom(S, rt)
    if _CACHE["plain"] is not plain:
        _CACHE.update(plain=plain, files={})
    kept = _CACHE["files"]

    def read(row):
        if row not in kept:
            while len(kept) >= FILES_KEPT:
                del kept[next(iter(kept))]
            kept[row] = gameroom._file(plain, rows[row])
        else:
            kept[row] = kept.pop(row)
        return kept[row]
    return read


class _Segments(dict):
    """An object's segments, a keep's file read only if the model reaches into it"""

    def __init__(self, have, later):
        super().__init__(have)
        self.later = {k: v for k, v in later.items() if k not in have}

    def __contains__(self, k):
        return dict.__contains__(self, k) or k in self.later

    def get(self, k, default=None):
        if k in self.later:
            self[k] = self.later.pop(k)()
        return dict.get(self, k, default)


def model(S, id, look=None):
    """One model as the game draws it (this module's notes)"""
    t0 = time.perf_counter()
    r = read(S, id, look)
    out = answer(r)
    out.update(id=id, scale=r.scale, ms=round((time.perf_counter() - t0) * 1000, 1))
    return out


def read(S, id, look=None):
    """One model walked (gfxread.Reader), the size the game draws it at its `scale`"""
    rt = S.manifest if hasattr(S, "manifest") else S["manifest"]
    if not isinstance(rt, Runtime):
        rt = Runtime(rt)
    look = look or {}
    m = rt.model(id)
    need(m is not None, f"there's no model {id!r} in the game's", code="model-unknown")
    if oot.is_one(id):
        files, keeps = oot.files(S), oot.catalog()["keeps"]
        r = reader(m, lambda what: files(keeps["gameplay_dangeon_keep"] if what == KEEPS[5] else what),
                   lambda: files(keeps["gameplay_keep"]), lambda: files(keeps["link_animetion"]), look)
    else:
        act = look.get("act")
        if act:  # (a person's move over what they play: parts/people.py's "act", its rig their look's)
            name = f"EN_MAKER_PERSON_RIG_{str(act.get('look')).upper()}_"
            rig = [rt.value(name + str(j)) for j in range(len(acts.PARENTS))] if rt.has(name + "0") else None
            look = dict(look, act=dict(act, rig=rig) if rig else None)
        files = _files(S, rt)
        rows = rt.models["files"]
        r = reader(m, lambda name: files(rows[name]), lambda: files(rt.models["keep"]),
                   lambda: files(rt.models["link"]), look, rt.animations_of("link"))
    r.scale = m["scale"]
    return r


def reader(m, file, keep, moves, look, link=()):
    """A model walked (gfxread.Reader): `file(object)` an object's bytes (one of Ocarina's by its row of that ROM's
    files), `keep()` gameplay_keep's, `moves()` Link's animations' frames"""
    own = m["at"][0] >> 24
    bind, worn, lent = {}, {}, {}
    chosen = look.get("faces") or []
    for k, (segment, faces) in enumerate(m.get("faces") or []):
        n = chosen[k] if k < len(chosen) and isinstance(chosen[k], int) else 0
        _, address, *row = faces[n if 0 <= n < len(faces) else 0]
        if row:  # (another file's: read as a segment of its own)
            lent[LENT + segment] = file(row[0])
            address = LENT + segment << 24 | address & 0xFFFFFF
        (worn if m.get("limb") else bind)[segment] = ("tex", address)
    prim = env = (255, 255, 255, 255)
    given = look.get("paints") or []
    for k, (segment, bits, own_colour, *its) in enumerate(m.get("paints") or []):
        mine = given[k] if k < len(given) else None
        colour = tuple(mine or own_colour)[:3] + (255,)
        # (both: the shade is the one the game has with its own colour, or half as bright as another)
        shade = colour[:3] if bits != 3 else tuple(its[0]) if its and not mine else tuple(c >> 1 for c in colour[:3])
        shade += (m.get("alpha", 255),)
        if segment:
            bind[segment] = ("paint", bits, colour, shade)
        else:
            prim, env = colour if bits & 1 else prim, shade if bits & 2 else env
    # (what its actor alone gives it: a texture for a segment, by its address, its colours as they are)
    for segment, address in (look.get("wears") or {}).items():
        bind[int(segment)] = ("dl", address[0]) if isinstance(address, (list, tuple)) else ("tex", address)
    if look.get("prim") or look.get("env"):
        bind = {k: v for k, v in bind.items() if v[0] != "paint"}
    prim, env = (tuple(look.get(k) or was) for k, was in (("prim", prim), ("env", env)))
    lent.update((int(segment), file(row)) for segment, row in (m.get("with") or {}).items())
    segments = _Segments({own: file(m.get("file", m["object"])), **lent}, {4: keep, 5: lambda: file(KEEPS[5])})
    r = gfxread.Reader(segments, bind=bind, prim=prim, env=env)
    if worn:
        r.dress[m["limb"]] = {"bind": worn}
    for number, how in (look.get("limbs") or {}).items():
        after = [(a, gfxread.multiply(gfxread.moved(*(where or [0, 0, 0])), gfxread.scaled(size)))
                 for a, where, size in how.get("after") or []]
        r.dress[int(number)] = dict(r.dress.get(int(number)) or {}, **dict(how, after=after))
    first = dict(gfxread.FLAT if look.get("flat") else gfxread.CLOUD if look.get("cloud") else {})
    if look.get("combine"):
        first.setdefault("combine", tuple(look["combine"]))
    if look.get("lod") is not None:
        first["lod"] = look["lod"]
    r.begins(m.get("setup", gfxread.USUAL), **first)
    if m.get("moves"):
        r.moves[m["moves"][0]] = [gfxread.moved(*v) for v in m["moves"][3]]
    if m["kind"] == "list":
        for k, a in enumerate(m["at"]):
            r.into(m.get("see", 0) >> k & 1)
            r.matrix, r.stack = gfxread.IDENTITY, []
            r.walk(a)
        return r
    joints = every = None  # (the frame's, and all of them, asked for once they're wanted)
    anim, frame = look.get("anim"), int(look.get("frame") or 0)
    anims = m.get("anims")
    n = anim if isinstance(anim, int) and isinstance(anims, list) and 0 <= anim < len(anims) else 0
    if m["kind"] == "player" and isinstance(anims, list):  # (Ocarina's Link: a list of his own)
        given = keep(), moves(), anims[n][1]
    elif m["kind"] == "player":
        given = None
        entry = next((a for a in link if a["name"] == anim), None) or \
            next((a for a in link if a["name"] == "stand_empty_handed"), None)
        if entry:
            given = keep(), moves(), entry["addr"]
    elif anims:
        address = anims[n][1]
        source = r
        away = m.get("from") or (anims[n][3] if len(anims[n]) > 3 else None)
        if away is not None:  # (in another file)
            source = gfxread.Reader({address >> 24: file(away)})
        joints = source.frame(address, frame, m["limbs"])
        every = lambda: source.frames(address, m["limbs"])  # noqa: E731
    if m["kind"] == "player" and given:
        root = m.get("root", 1.0)
        joints = gfxread.link_joints(*given, frame, root=root)
        every = lambda: gfxread.link_frames(*given, root=root)  # noqa: E731
    act = look.get("act")
    if act and every:
        count, table = acts.table(*every(), r.limbs_of(m["at"][0]), act["rig"], act, m["scale"] * act.get("size", 1))
        joints = [tuple(table[3 * i:3 * i + 3]) for i in range(m["limbs"] + 1)]
        every, frame = (lambda: (count, table)), 0  # noqa: E731
    r.moving = None
    r.skeleton(m["at"][0], {"player": "lodflex"}.get(m["kind"], m["kind"]), joints)
    if every and r.limbs and m["kind"] != "skin":  # (Epona's skin follows several limbs at once: still)
        count, table = every()
        if count > 1:
            r.moving = {"frames": count, "frame": max(0, min(frame, count - 1)),
                        "limbs": _little([v for limb in r.limbs for v in limb], "h"), "joints": _little(table, "h")}
    return r


def _little(values, kind):
    a = array.array(kind, values)
    if array.array("H", b"\1\0")[0] != 1:
        a.byteswap()
    return a.tobytes()


def answer(r):
    """What a reader read, as the editor draws it"""
    used, textures, groups = {}, [], []

    def place(key):
        if key not in used:
            used[key] = len(textures)
            textures.append(r.textures[key])
        return used[key]
    for g in r.groups.values():
        if not g.positions:
            continue
        m = dict(g.material, combine=list(g.material["combine"]), prim=list(g.material["prim"]),
                 env=list(g.material["env"]), tiles=[{k: place(v) if k == "texture" else list(v) for k, v in t.items()}
                                                     for t in g.material["tiles"]])
        groups.append({"texture": place(g.texture) if g.texture is not None else None, "blend": g.blend,
                       "sides": g.sides, "decal": bool(g.decal), "material": m,
                       "count": len(g.positions) // 3, "positions": _little(g.positions, "f"),
                       "colors": bytes(max(0, min(255, int(c))) for c in g.colors), "uvs": _little(g.uvs, "f"),
                       "normals": array.array("b", g.normals).tobytes(), "bones": bytes(g.bones),
                       "shine": list(g.shine) if g.shine else None})
    order = {"solid": 0, "cut": 1, "clear": 2}
    groups.sort(key=lambda g: (order[g["blend"]], g["decal"]))
    return {"groups": groups, "textures": textures, "box": list(r.size()),
            "moves": getattr(r, "moving", None)}
