"""
Ocarina of Time's models in a built game (maker/README.md, "Ocarina of Time's models"). A model a project uses is
packed out of its file of the maker's own Ocarina ROM into an object of its own: what its lists, its skeleton, the
animations and the faces the project asks for reach, from its own file and from the keeps it borrows from, and nothing
else (the kit's packer, tools/romio/pack.py).

None of it is ever in what's shared. The shared game file has zeros where each object goes (a hole) and the kit's fill
table (tools/fillkit.py): for each hole, a program of numbers that says which bytes of the player's own Ocarina ROM go
where, with no byte of them. Whoever has both games fills the holes in from their own copies: the maker's own build
here (filled), a player on the player's page (maker/web/play/fill.js) or with the kit's patcher. The runtime
(z_mod_maker.c) gives an object its place only once its hole is marked filled; until then a thing or a person with that
look is drawn as the crystal, and the dungeon can still be played.

  used(project)          {a model's id: ([animations], [faces]) the project asks of it}
  piece(rom, id, ...)    a model packed: its size, its program, where each of its addresses went
  Objects                a project's: each model's object, its hole, the fill table (parts/models.py asks for them)
  filled(rom, objects)   a built ROM with its holes filled, for the maker's own play
"""

import hashlib
import struct
import sys
from pathlib import Path

from . import game_textures, mm, oot, oot_actors, oot_icons, oot_songs
from .base import MakerError, error, need, warn

SEGMENT = 6  # An object's own
SCENE_SEGMENT = 2
FROM = (15, 14, 3, 2)  # Animations and faces of other files, each read as a segment nothing else has: they never mix
MOVES_ROW = "link_animetion"  # Link's animations' frames, in the catalog's keeps: a header's pointer is into it
JOINTS = 22  # Link's limbs and his place: a frame's turns, then two bytes of his face
DRAWN = (1, 7, 8, 9, 10, 11, 12, 13)  # What the game sets as it draws: the billboard's matrix, and what the record gives
UNSET = 7    # The one of them the runtime never sets: a list that calls it is made to call an empty one
CALL = 0xDE  # A list's command that calls another (gSPDisplayList)
ANIMATION_HEADER, SKIN_LIMB, SKIN_DATA, SKIN_MODIF = 0x10, 0x10, 0xC, 0x10
SKIN_VERTEX, SKIN_TRANSFORM = 0xA, 0xA
TEXTURE_MAX = 0x1000  # As much as the console's texture memory holds
HOST = "ACTOR_EN_MAKER_OCARINA"  # What runs beside Ocarina's creatures wherever one is (the runtime's)
KEPT = 64  # Pieces kept packed, the last used: the project is checked on every change
_PIECES = {"rom": None, "kept": {}}


def _kit():
    """(fillkit, the kit's packer): imported only when a project has a model of Ocarina's"""
    tools = str(Path(__file__).resolve().parents[2] / "tools")
    if (Path(tools) / "fillkit.py").is_file() and tools not in sys.path:
        sys.path.insert(0, tools)
    import fillkit
    from romio import pack
    return fillkit, pack


# ------------------------------------------------------------------------------------------------ what a project uses

def used(project):
    """{a model's id: (the names of the animations, the names of the faces) asked of it anywhere in the project}, in
    the order they're found: one object holds what every thing and person drawn as it needs"""
    from .parts import fight
    out = {}

    def ask(id, named, given):
        if not oot.is_one(id):
            return
        anims, faces = out.setdefault(id, ([], []))
        anims.extend(a for a in dict.fromkeys(named) if a not in anims)
        given = list(given) if isinstance(given, list) else []
        for k in range(len((oot.entry(id) or {}).get("faces") or [])):
            f = (k, given[k] if k < len(given) else None)
            if f not in faces:
                faces.append(f)

    def look(value):
        if isinstance(value, dict):
            asked = value.get("model_look")
            asked = asked if isinstance(asked, dict) else {}
            ask(value.get("model"), [asked.get("anim")] + ([asked["talk"]] if asked.get("talk") else []),
                asked.get("faces"))
            for v in value.values():
                look(v)
        elif isinstance(value, list):
            for v in value:
                look(v)
    look(project)
    # What fights, each with an animation for each thing it does (a ready-made one is only its name in the project)
    for id, named, asked in fight.asked(project):
        ask(id, named, asked.get("faces"))
    return out


# ------------------------------------------------------------------------------------------------- a model, packed

class Piece:
    """A model packed: `size` its object's, `at(address)` where an address of its own file went (segment 6), and what
    its line of the fill table is made from (`program`, `rows`: its files' rows of Ocarina's file table by name)"""

    def __init__(self, name, packed, own, rows, away):
        self.name, self.size, self.own, self.rows = name, packed.size, own, rows
        self.away = away  # {another file's row: the segment its animations were read as}
        self.packed, self.image = packed, packed.image

    def at(self, address, file=None):
        """(`file`: the row of the other file it's in, an animation's fourth value)"""
        got = self.packed.map(address >> 24 if file is None else self.away[file], address & 0xFFFFFF)  # (its image is
        #                                                                                                in memory only)
        need(got is not None, f"internal: {self.name} was packed without 0x{address:08X}")
        return SEGMENT << 24 | got


def _name(id):
    return "".join(c if c.isalnum() or c in "_:.-" else "." for c in id)


def _animation(packer, address, away, limbs):
    """An animation's header, its frames and its joints' places in them, kept (`away`: the segment another file it's in
    is read as, whose pointers name segment 6 as its own do)"""
    seg = away or address >> 24
    at = address & 0xFFFFFF
    data = packer.data_of(seg)

    def pointer(where):
        target, = struct.unpack_from(">I", data, where)
        if away:
            target = away << 24 | target & 0xFFFFFF
        packer.sites.append((seg, where, target))
        return target >> 24, target & 0xFFFFFF
    frames, = struct.unpack_from(">h", data, at)
    fixed, = struct.unpack_from(">H", data, at + 12)
    packer._range(seg, at, at + ANIMATION_HEADER, "animation")
    vs, values = pointer(at + 4)
    js, joints = pointer(at + 8)
    n = 3 * (limbs + 1)
    packer._range(js, joints, joints + 2 * n, "animation")
    most = 0
    for i in struct.unpack_from(f">{n}H", packer.data_of(js), joints):
        most = max(most, i + 1 if i < fixed else i + frames)
    packer._range(vs, values, min(values + 2 * most, len(packer.data_of(vs))), "animation")


def _link_animation(packer, address, away):
    """One of Link's animations that Majora's Mask hasn't got: its header, whose pointer is made its own object's, and
    its frames, from the file of them (`away`, the segment that's read as)"""
    seg, at = address >> 24, address & 0xFFFFFF
    frames, first = struct.unpack_from(">hxxI", packer.data_of(seg), at)
    packer._range(seg, at, at + 8, "animation")
    packer.sites.append((seg, at + 4, away << 24 | first & 0xFFFFFF))
    start = first & 0xFFFFFF
    packer._range(away, start, start + frames * (6 * JOINTS + 2), "animation")


def _skin(packer, address):
    """A skinned skeleton (a horse's): its limbs, each one's list or its vertices and what they follow"""
    seg, at = packer._where(address, "skeleton")
    data = packer.data_of(seg)
    packer._range(seg, at, at + 8, "skeleton")
    count = data[at + 4]
    ts, table = packer._where(packer._pointer(seg, at), "limb table")
    packer._range(ts, table, table + 4 * count, "skeleton")
    for i in range(count):
        ls, limb = packer._where(packer._pointer(ts, table + 4 * i), "limb")
        packer._range(ls, limb, limb + SKIN_LIMB, "skeleton")
        what, segment = struct.unpack_from(">iI", packer.data_of(ls), limb + 8)
        if not segment:
            continue
        target = packer._pointer(ls, limb + 12)
        if what != 4:
            packer.walk.run(target)
            continue
        ds, info = packer._where(target, "skin")
        packer._range(ds, info, info + SKIN_DATA, "skeleton")
        _total, modifs = struct.unpack_from(">HH", packer.data_of(ds), info)
        if modifs:
            ms, first = packer._where(packer._pointer(ds, info + 4), "skin")
            packer._range(ms, first, first + SKIN_MODIF * modifs, "skeleton")
            for k in range(modifs):
                m = first + SKIN_MODIF * k
                vertices, transforms = struct.unpack_from(">HH", packer.data_of(ms), m)
                for where, n, size in ((m + 8, vertices, SKIN_VERTEX), (m + 12, transforms, SKIN_TRANSFORM)):
                    if n:
                        s, o = packer._where(packer._pointer(ms, where), "skin")
                        packer._range(s, o, o + n * size, "skeleton")
        if struct.unpack_from(">I", packer.data_of(ds), info + 8)[0]:
            packer.walk.run(packer._pointer(ds, info + 8))


def _face(packer, entry, place, address):
    """A face's texture, as much of it as the model's lists read through its segment"""
    segment = entry["faces"][place][0]
    seg, at = packer._where(address, "face")
    walk = packer.walker({**packer.walk.segments, segment: packer.data_of(seg)[at:]}, draw=DRAWN, strict=False)
    left = len(packer.data_of(seg)) - at
    most = 1
    for _name, root in packer.dl_roots:
        try:
            walk.run(root)
        except ValueError:  # (a list that calls the segment too, or reads past it: as much as a texture can be)
            most = TEXTURE_MAX
    most = max([most] + [r.end for r in walk.reads if r.seg == segment])
    packer._range(seg, at, at + min(most, left), "face")


def _unset(packer, faces):
    """Calls into a segment the runtime never sets, or sets to a face's texture (Twinrova's hair calls the ones her eyes
    are in), made to call an empty list: the end of one of the model's own"""
    calls = [s for s in packer.walk.sites
             if s.target >> 24 == UNSET or s.op == CALL and s.target >> 24 in {segment for segment, _ in faces}]
    if calls:
        end = next(r for r in packer.walk.reads if r.kind == "dl" and packer.data_of(r.seg)[r.end - 8] == 0xDF)
        for s in calls:
            packer.redirects[(s.seg, s.at)] = end.seg << 24 | end.end - 8


def piece(rom, id, anims=(None,), faces=()):
    """A model packed (Piece) from the maker's Ocarina ROM (.z64 bytes): with these of its animations and its faces, by
    name (None: the first; a name it hasn't is left out, the models part says so)"""
    files = oot.files({"oot": rom})
    entry = oot.entry(id)
    need(entry is not None, f"Ocarina of Time has no model called {id!r}", code="model-unknown")
    chosen, keeps = [], oot.catalog()["keeps"]
    link = entry["kind"] == "player"
    if isinstance(entry.get("anims"), list):
        for name in list(anims) or [None]:
            got = next((a for a in entry["anims"] if name is None or a[0] == name), None)
            if link:
                got = got and not got[3] and (got[1], keeps[MOVES_ROW]) or None
            else:
                got = got and (got[1], got[3] if len(got) > 3 else 0)
            if got is not None and got not in chosen:
                chosen.append(got)
    places = []
    for k, (_segment, options) in enumerate(entry.get("faces") or []):
        for place, name in list(faces) or [(k, None)]:
            got = next((f for f in options if name is None or f[0] == name), None) if place == k else None
            if got is not None and (k, *got[1:]) not in places:
                places.append((k, *got[1:]))
    if _PIECES["rom"] is not rom:
        _PIECES.update(rom=rom, kept={})
    kept, key = _PIECES["kept"], (id, tuple(sorted(chosen)), tuple(sorted(places)))
    if key in kept:
        kept[key] = kept.pop(key)
        return kept[key]
    fillkit, pack = _kit()
    own = entry["at"][0] >> 24
    rows = {own: entry["file"]}
    if own != 4:
        rows[4] = keeps["gameplay_keep"]
    if own != 5:
        rows[5] = keeps["gameplay_dangeon_keep"]
    rows.update((int(seg), row) for seg, row in (entry.get("with") or {}).items())
    away = {}
    for row in [row for _address, row in chosen if row] + [place[2] for place in places if len(place) > 2]:
        if row not in away:
            need(len(away) < len(FROM), f"{entry['name']} has animations and faces of more than {len(FROM)} files of "
                 "Ocarina of Time's: choose fewer", code="oot-pack")
            away[row] = FROM[len(away)]
    rows.update({seg: row for row, seg in away.items()})
    sources = {seg: pack.Source(f"oot:{row}", "oot", ("dma", row), files(row)) for seg, row in rows.items()}
    name = _name(id)
    try:
        packer = pack.Packer(name, sources, seg=own, out_seg=SEGMENT, draw=tuple(s for s in DRAWN if s not in rows))
        kind = entry["kind"]
        if kind == "list":
            for n, address in enumerate(entry["at"]):
                packer.dl(f"list{n}", address)
        elif kind == "skin":
            _skin(packer, entry["at"][0])
        else:
            packer.skeleton("skeleton", entry["at"][0], limb="lod" if kind in ("lod", "player") else "standard",
                            flex=kind in ("flex", "player"), far="near")
        for address, row in chosen:
            if link:
                _link_animation(packer, address, away[row])
            else:
                _animation(packer, address, away.get(row), entry["limbs"])
        for k, address, *row in places:
            _face(packer, entry, k, away[row[0]] << 24 | address & 0xFFFFFF if row else address)
        _unset(packer, entry.get("faces") or ())
        packed = packer.pack()
    except (ValueError, struct.error, IndexError, fillkit.FillError) as e:
        raise MakerError(f"{entry['name']} (Ocarina of Time's) can't be put into a game: {e}", code="oot-pack") from e
    while len(kept) >= KEPT:
        del kept[next(iter(kept))]
    kept[key] = Piece(name, packed, own, {s.name: s.locator[1] for s in sources.values()}, away)
    return kept[key]


class Texture:
    """One of a scene's textures of a game's: its hole (`at` in the file at vromStart `start`), the program that fills
    it, and what's in it then (game_textures.py's hole). `S`: {"plain": the maker's own Majora's Mask, "oot": their
    Ocarina of Time}"""

    def __init__(self, S, entry, tint, start, at):
        self.game = game_textures.game_of(entry)
        self.name, self.start, self.at = entry["id"].replace("/", ":"), start, at
        self.size = game_textures.hole_size(entry)
        read = game_textures.GAMES[self.game].files(S)
        copies, (to, words), zeros = game_textures.hole(entry, SCENE_SEGMENT << 24 | at, tint)
        self.files = {row: read(row) for row, *_ in copies}
        self.sources = {row: f"{'mm_' if self.game == 'mm' else ''}file_{row}" for row in self.files}
        self.ops = [("copy", self.sources[row], *rest) for row, *rest in copies] + \
            [("zero", *z) for z in zeros] + [("put32", to, *words)]
        image = bytearray(self.size)
        for row, start_, to_, length in copies:
            image[to_:to_ + length] = self.files[row][start_:start_ + length]
        struct.pack_into(f">{len(words)}I", image, to, *words)
        self.image = bytes(image)


class Icons:
    """The project's item icons of Ocarina's, one after another in a file of their own"""

    def __init__(self, rom, numbers, file):
        self.data = oot.files({"oot": rom})(oot_icons.ROW)
        self.source, self.size = f"file_{oot_icons.ROW}", file[1] - file[0]
        self.ops, image = [], bytearray(self.size)
        for k, n in enumerate(numbers):
            self.ops.append(("copy", self.source, n * oot_icons.BYTES, k * oot_icons.BYTES, oot_icons.BYTES))
            image[k * oot_icons.BYTES:(k + 1) * oot_icons.BYTES] = oot_icons.pixels({"oot": rom}, n)
        if len(numbers) * oot_icons.BYTES < self.size:
            self.ops.append(("zero", len(numbers) * oot_icons.BYTES, self.size - len(numbers) * oot_icons.BYTES))
        self.image = bytes(image)


# ------------------------------------------------------------------------------------------------- a project's objects

class Objects:
    """A project's own objects (the runtime's OBJECT_MAKER_0 on): one for each of Ocarina's models in it, in the order
    they're first asked for; and the holes in its scenes' files its rooms' textures of either game's go in (game_textures.py).
    `rom`: the maker's Ocarina ROM as .z64 bytes, or None; `plain`: their Majora's Mask, or None (a check without one:
    nothing's made of what's from it)"""

    def __init__(self, ctx, rom, plain=None):
        self.ctx, self.rom, self.plain = ctx, rom, plain
        self.used = used(ctx.project)
        self.pieces = {}  # a model's id -> (its object's name, its Piece)
        self.textures = []  # [Texture], each of a scene's
        self.unread = 0  # How many more are Majora's Mask's, with no ROM of it to read them from
        self.songs = []  # The ids of its songs of Ocarina's (oot_songs.py), NA_BGM_MAKER_SONG_0's the first
        self.actors = []  # Its creatures of Ocarina's by their own code (oot_actors.py), in ACTOR_MAKER_OCARINA_0's order
        self.wishes = []  # Songs of Ocarina's its bosses' own code asks for (song_too)
        self.lit = []  # The scenes of Ocarina's whose lights a boss of that game's has, ModMakerOcarinaLights' order
        self.icons = []  # Its item icons of Ocarina's, by number (oot_icons.py), in the order they're asked for
        self.icons_file = None  # The file of their holes: [vromStart, vromEnd]
        self.holes = []   # [(its file's vromStart, its place there, its Piece or Texture, its mark's place in the pool,
        #                    its mark)], from finish() on

    def of(self, id, where):
        """(the object's name, the Piece) of one of Ocarina's models, packed the first time"""
        got = self.pieces.get(id)
        if got is None:
            rt = self.ctx.runtime
            need(rt.has("MOD_MAKER_OBJECTS"), f"{where}: this runtime has no room for Ocarina of Time's models (build "
                                              "it again)", "model", "runtime-old")
            most = rt.value("MOD_MAKER_OBJECTS")
            need(self.rom is not None, f"{where}: {oot.entry(id)['name']} is from Ocarina of Time: choose your ROM of "
                                       "it too, and it goes in the game", "model", "oot-none")
            need(len(self.pieces) < most, f"{where}: a project has at most {most} different models of Ocarina of "
                                          "Time's", "model", "oot-many")
            made = piece(self.rom, id, *self.used.get(id, ((None,), ())))
            got = self.pieces[id] = (f"OBJECT_MAKER_{len(self.pieces)}", made)
        return got

    def whole(self, name, where):
        """The object's name of one of Ocarina's own objects as it is (oot_actors.Whole): a creature's"""
        got = self.pieces.get(name)
        if got is None:
            most = self.ctx.runtime.value("MOD_MAKER_OBJECTS")
            need(len(self.pieces) < most, f"{where}: a project has at most {most} different models of Ocarina of Time's",
                 code="oot-many")
            got = self.pieces[name] = (f"OBJECT_MAKER_{len(self.pieces)}",
                                       oot_actors.Whole(self.rom, self.ctx.runtime, name, _kit()[0]))
        return got[0]

    def creature(self, name, where, key=None):
        """One of Ocarina's own creatures (oot_actors.py) put into the project with all it brings in: (its actor's name,
        [the objects its room loads for it, its own first])"""
        rt = self.ctx.runtime
        oot_actors.numbers_checked(rt, where)
        need(self.rom is not None, f"{where}: it's from Ocarina of Time: choose your ROM of it too, and it goes in the "
                                   "game", key, "oot-none")
        actors, objects = oot_actors.needed(name)
        more, most = [a for a in actors if a not in self.actors], rt.value("MOD_MAKER_OCARINA_SLOTS") - 1
        need(len(self.actors) + len(more) <= most, f"{where}: a project has at most {most} different creatures of Ocarina "
                                                   "of Time's (some are two: what they throw is one too)", key, "oot-many")
        self.actors += more
        for a in more:
            for said, message in oot_actors.texts(a).items():
                if said not in self.ctx.text.messages:
                    self.ctx.text.add(said, message)
        here = self.ctx.run_time.get((self.ctx.scene.name, self.ctx.room.index), ()) if self.ctx.room else ()
        if (HOST, 1) not in here:
            self.ctx.at_run_time(HOST)
        for a in actors[1:]:
            self.ctx.at_run_time(f"ACTOR_MAKER_OCARINA_{self.actors.index(a)}")
        return f"ACTOR_MAKER_OCARINA_{self.actors.index(name)}", [self.whole(o, where) for o in objects]

    def texture(self, what, start, at, where):
        """A room's texture of a game's (scenekit's Filled, rooms.py's), its hole `at` in its scene's file, which begins
        at vromStart `start`"""
        entry = game_textures.look_of(what.id)
        S = {"plain": self.plain, "oot": self.rom}
        game = game_textures.game_of(entry)
        if not game_textures.there(S, game):
            if game == "mm":  # (the app's builds are made from it: this is a check, or the runtime's ROM by hand)
                self.unread += 1
                return
            error(f"{where}: {game_textures.name_of(entry)} is from Ocarina of Time: choose your ROM of it too, and it "
                  "goes in the game", code="oot-none")
            return
        self.textures.append(Texture(S, entry, what.tint, start, at))

    def song(self, name, where, key=None):
        """One of Ocarina's songs' number in the game (a line the runtime keeps for a project's: NA_BGM_MAKER_SONG_0's
        on), the same one each time it's asked for"""
        rt = self.ctx.runtime
        need(rt.has("NA_BGM_MAKER_SONG_0"), f"{where}: this runtime can't play Ocarina of Time's songs (build it again)",
             key, "runtime-old")
        title = oot_songs.song_of(name)[1]
        need(self.rom is not None, f"{where}: {title} is from Ocarina of Time: choose your ROM of it too, and it goes in "
                                   "the game", key, "oot-none")
        if name not in self.songs:
            most = rt.value("MOD_MAKER_SONGS")
            need(len(self.songs) < most, f"{where}: a project has at most {most} different songs of Ocarina of Time's",
                 key, "oot-many")
            self.songs.append(name)
        return rt.value("NA_BGM_MAKER_SONG_0") + self.songs.index(name)

    def song_too(self, name):
        """One of Ocarina's songs a boss's own code asks for by its number there: it goes in where there's still room for
        it once all the project names are in"""
        self.wishes.append("oot:" + name)

    def lights(self, scene):
        """The number (from 1 on) of the lights of one of Ocarina's scenes in the project's file of what's that game's
        (ModMakerOcarinaLights), for a boss of its own fought in it"""
        if scene not in self.lit:
            self.lit.append(scene)
        return self.lit.index(scene) + 1

    def icon(self, ref, where):
        """Where in the ROM one of Ocarina's item icons goes (its vrom address), or None with a word about it: with no
        ROM of it an item keeps the stand-in"""
        n = oot_icons.number(ref, where)
        if self.rom is None:
            warn(f"{where}: its icon is from Ocarina of Time: choose your ROM of it too, and it goes in the game",
                 code="oot-none")
            return None
        if self.icons_file is None:
            # (one file for every icon the project's items name, each once)
            asked = [i.get("icon") for i in self.ctx.project.get("items") or [] if isinstance(i, dict)]
            most = len({r for r in asked if oot_icons.is_one(r)})
            self.icons_file = self.ctx.files.add(bytes(most * oot_icons.BYTES), "Ocarina of Time's item icons' place",
                                                 hole=True)
        if n not in self.icons:
            self.icons.append(n)
        return self.icons_file[0] + self.icons.index(n) * oot_icons.BYTES

    def sizes(self):
        """{an object's name: its bytes}, for the meter"""
        return {name: made.size for name, made in self.pieces.values()}

    def actor_sizes(self):
        """{an actor's name: (its code's bytes, each one's)} of Ocarina's creatures in it, for the meter"""
        listed = oot_actors.catalog()["actors"] if self.actors else {}
        return {f"ACTOR_MAKER_OCARINA_{k}": (listed[a]["size"] + listed[a]["bss"], listed[a]["instance"])
                for k, a in enumerate(self.actors)}

    def finish(self):
        """The models' holes (a file of zeros each) and the fill table put into the project, and the runtime's table of
        the objects: once every thing, person and room is written"""
        if not self.pieces and not self.textures and not self.songs and not self.icons and not self.actors:
            return
        fillkit, _ = _kit()
        ctx, rt = self.ctx, self.ctx.runtime
        if self.pieces:
            ctx.declare("MOD_MAKER_TABLE_OBJECTS", "ModMakerObjectRec")
        sources, pieces, files = {}, [], []
        for n, (name, made) in enumerate(self.pieces.values()):
            start, end = ctx.files.add(bytes(made.size), f"{made.name}'s place", hole=True)
            files.append((start, end))
            if isinstance(made, oot_actors.Whole):
                self.read_whole(made, sources, fillkit)
                pieces.append(fillkit.Piece(made.name, made.size, hashlib.sha1(made.image).hexdigest(), made.ops, id=n,
                                            hole_vrom=start))
                continue
            program = made.packed.program
            for f in program.files:
                row = made.rows[f.name]
                sources.setdefault(f.name, fillkit.Source(f.name, "oot", "file", oot.vrom(self.rom, row), codec="yaz0",
                                                          size=f.size, sha1=f.sha1))
            pieces.append(fillkit.Piece(made.name, made.size, program.sha1, program.ops, id=n,
                                        segments=1 << SEGMENT | sum(1 << s for s in DRAWN), hole_vrom=start))
        for n, made in enumerate(self.textures, len(files)):
            for row, name in made.sources.items():
                data = made.files[row]
                vrom = mm.vrom(self.plain, row) if made.game == "mm" else oot.vrom(self.rom, row)
                sources.setdefault(name, fillkit.Source(name, made.game, "file", vrom, codec="yaz0", size=len(data),
                                                        sha1=hashlib.sha1(data).hexdigest()))
            pieces.append(fillkit.Piece(f"{made.name}_{n}", made.size, hashlib.sha1(made.image).hexdigest(), made.ops,
                                        id=n, hole_vrom=made.start, hole_offset=made.at))
        songs = None
        if self.wishes:
            self.songs[:] = oot_songs.room_for(self.rom, self.songs, self.wishes, ctx.runtime.value("MOD_MAKER_SONGS"),
                                               ctx.runtime.value("MOD_MAKER_FONTS"))
        if self.songs:
            songs = oot_songs.Made(self.rom, self.songs)
            most = ctx.runtime.value("MOD_MAKER_FONTS")
            need(songs.fonts <= most, f"the project's songs of Ocarina of Time's play on {songs.fonts} different sets of "
                                      f"instruments, and the game has room for {most}: use fewer of its songs",
                 code="oot-many")
            for row, name in songs.sources.items():
                data = songs.files[row]
                sources.setdefault(name, fillkit.Source(name, "oot", "file", oot.vrom(self.rom, row), codec="raw",
                                                        size=len(data), sha1=hashlib.sha1(data).hexdigest()))
            songs_file = ctx.files.add(bytes(songs.size), "Ocarina of Time's songs' place", hole=True)
            songs_at = len(pieces)
            pieces.append(fillkit.Piece("songs", songs.size, hashlib.sha1(songs.image).hexdigest(), songs.ops,
                                        id=songs_at, hole_vrom=songs_file[0]))
        icons = None
        if self.icons:
            icons = Icons(self.rom, self.icons, self.icons_file)
            sources[icons.source] = fillkit.Source(icons.source, "oot", "file", oot.vrom(self.rom, oot_icons.ROW),
                                                   codec="raw", size=len(icons.data),
                                                   sha1=hashlib.sha1(icons.data).hexdigest())
            icons_at = len(pieces)
            pieces.append(fillkit.Piece("icons", icons.size, hashlib.sha1(icons.image).hexdigest(), icons.ops,
                                        id=icons_at, hole_vrom=self.icons_file[0]))
        creatures = None
        if self.actors:
            numbers = oot_actors.numbers(rt, self.actors, {o: self.pieces[o][0] for a in self.actors
                                                           for o in oot_actors.needed(a)[1]}, ctx.text.id)
            creatures = oot_actors.made(self.rom, rt, self.actors, numbers, self.lit, fillkit)
            self.read_whole(creatures, sources, fillkit)
            creatures_file = ctx.files.add(bytes(creatures.size), "Ocarina of Time's creatures' place", hole=True)
            creatures_at = len(pieces)
            pieces.append(fillkit.Piece("creatures", creatures.size, hashlib.sha1(creatures.image).hexdigest(),
                                        creatures.ops, id=creatures_at, hole_vrom=creatures_file[0]))
        for p in pieces:
            fillkit.check_piece(p, sources)
        table = fillkit.encode_table(fillkit.Table(list(sources.values()), pieces))
        marks = ctx.pool.add(table) + len(table) - 4 * len(pieces)
        for n, ((start, end), (_name, made)) in enumerate(zip(files, self.pieces.values())):
            mark = fillkit.MARK_BASE + n
            ctx.record("MOD_MAKER_TABLE_OBJECTS", struct.pack(">IIII", start, end, marks + 4 * n, mark))
            self.holes.append((start, 0, made, marks + 4 * n, mark))
        for n, made in enumerate(self.textures, len(files)):
            self.holes.append((made.start, made.at, made, marks + 4 * n, fillkit.MARK_BASE + n))
        if songs:
            mark = (marks + 4 * songs_at, fillkit.MARK_BASE + songs_at)
            self.holes.append((songs_file[0], 0, songs, *mark))
            ctx.declare("MOD_MAKER_TABLE_SONGS", "ModMakerSongRec")
            for name, (seq, size, font, font_size, counts, effects, on) in zip(self.songs, songs.songs):
                number, _title, _group, like = oot_songs.song_of(name)
                instead = ctx.sequence("NA_BGM_" + like, name)
                ctx.record("MOD_MAKER_TABLE_SONGS", struct.pack(
                    ">10I3H2B", *songs_file, *mark, seq, size, font, font_size, songs.bank, songs.bank_size, counts,
                    effects, instead, on, number))
        if icons:
            self.holes.append((self.icons_file[0], 0, icons, marks + 4 * icons_at, fillkit.MARK_BASE + icons_at))
        if creatures:
            mark = (marks + 4 * creatures_at, fillkit.MARK_BASE + creatures_at)
            self.holes.append((creatures_file[0], 0, creatures, *mark))
            ctx.declare("MOD_MAKER_TABLE_OCARINA", "ModMakerOcarinaRec")
            for a in self.actors:
                ctx.record("MOD_MAKER_TABLE_OCARINA", creatures.record(a, creatures_file[0], *mark))

    def read_whole(self, made, sources, fillkit):
        """The files of Ocarina's a creature's piece (oot_actors.py) is made from, in the fill table"""
        for row, data in made.rows.items():
            sources.setdefault(f"file_{row}", fillkit.Source(
                f"file_{row}", "oot", "file", oot.vrom(self.rom, row), codec="yaz0", size=len(data),
                sha1=hashlib.sha1(data).hexdigest()))

    def needs(self):
        """The games besides Majora's Mask whoever plays it needs for all of it"""
        ocarinas = self.pieces or self.songs or self.icons or self.actors or any(t.game == "oot" for t in self.textures)
        return ["oot"] if ocarinas else []

    def filled_in(self, pool):
        """{(a hole's file's vromStart, its place there): the bytes it should have} of those a built ROM's pool has
        marked filled"""
        return {(start, place): made.image for start, place, made, at, mark in self.holes
                if struct.unpack_from(">I", pool, at)[0] == mark}

    @staticmethod
    def file_of(start, data, holes):
        """A project's file as a ROM with these holes (filled_in's) filled has it"""
        out = bytearray(data)
        for (file, place), image in holes.items():
            if file == start:
                out[place:place + len(image)] = image
        return bytes(out)

    def marked(self, pool, holes):
        """The project's pool as a ROM with these holes (filled_in's keys) filled has it"""
        out = bytearray(pool)
        for start, place, _made, at, mark in self.holes:
            if (start, place) in holes:
                struct.pack_into(">I", out, at, mark)
        return bytes(out)


def without_kits_table(rom):
    """(the runtime's ROM with the kit's own fill table's name taken out, the range it was at): the kit has no pieces,
    and a patcher looks for the one table a ROM has, the project's"""
    fillkit, _ = _kit()
    at = rom.find(fillkit.MAGIC)
    if at < 0:
        return rom, []
    out = bytearray(rom)
    out[at:at + len(fillkit.MAGIC)] = bytes(len(fillkit.MAGIC))
    return bytes(out), [(at, at + len(fillkit.MAGIC))]


def filled(rom, objects, files, pool_at):
    """A built ROM with its holes filled from the maker's own Ocarina ROM, for their own play: never what's shared.
    `files`: where the build put its files, [(vromStart, vromEnd, romStart, romEnd)]"""
    where = {f[0]: f[2] for f in files}
    out = bytearray(rom)
    for start, place, made, mark_at, mark in objects.holes:
        at = where[start] + place
        out[at:at + made.size] = made.image
        struct.pack_into(">I", out, pool_at + mark_at, mark)
    return bytes(out)
