"""
A maker project (JSON, format "maker-2") written into the runtime: read, checked, and made into the pool, by the
runtime's parts (makerkit/parts/<part>.py, in PARTS' order: each registers the kinds of thing a room can have put in
it and writes its own tables).

A project:
  {"format": "maker-2", "name": "...",
   "text": {"name": {"text": "...", "box": "plain"}, ...},     its messages (text.py)
   "flags": ["name", {"name": "name", "cycle": true}, ...],   its flags: kept, or for the cycle
   "start": {"scene": "hall", "spawn": 0},                     the project's way in (kept in its header for the app
                                                               and for a game that begins there)
   "begin": "dungeon",                                         how a new file of its game begins (BEGINS): "game", the
                                                               game's own opening (the same without); "dungeon", at the
                                                               project's start; "town", in Clock Town, past the opening
   "clock": "still",                                           whether the game's clock goes on in its scenes (CLOCKS):
                                                               "runs", as in the game (the same without), or "still"
   "scenes": [{...}, ...],                                     its scenes (scene.py, rooms.py): the runtime has
                                                               MOD_MAKER_SCENES
   "places": [{...}, ...],                                     changes to the game's rooms (parts/places.py)
   ...}                                                        and what each part reads (its own key)

Names: an actor by its ACTOR_ name, an object by its OBJECT_ name, a game scene by its SCENE_ name, an entrance into the
game's scenes by its ENTR_SCENE_ name without the prefix (SOUTH_CLOCK_TOWN) and a spawn.
"""

import importlib
import json

from . import formats, moved, oot_songs
from . import scene as scenes_mod
from .base import MakerError, Report, at, checking, error, guard, need, report, warn
from .files import FileTable
from .ootpack import Objects
from .pool import Pool
from .text import TextBank

FORMAT = formats.FORMAT
# The parts, in order (makerkit/parts/<part>.py); a part that isn't there yet is skipped
PARTS = ["models", "things", "places", "puzzles", "props", "people", "creatures", "fight", "boss", "items", "link",
         "cutscenes"]
WAY_BACK = 0xFFFF
# How a new file of the project's game begins ("begin"): the runtime's own number for it (mod_maker.h)
BEGINS = {"game": "MOD_MAKER_BEGIN_GAME", "dungeon": "MOD_MAKER_BEGIN_HERE", "town": "MOD_MAKER_BEGIN_TOWN"}
# Whether the game's clock goes on in the project's scenes ("clock"): how fast time goes in their rooms (scenekit.Room)
TIME_SPEED = 3
CLOCKS = {"runs": TIME_SPEED, "still": 0}


def load(path_or_dict):
    """A project (a dict, or a JSON file's path) in this makerkit's format: an older one migrated (formats.py)"""
    p = path_or_dict if isinstance(path_or_dict, dict) else json.load(open(path_or_dict))
    need(isinstance(p, dict), "a project is a JSON object: {\"format\": \"maker-2\", \"scenes\": [...], ...}",
         code="project-not-object")
    return formats.migrate(p)


def load_parts():
    out = []
    for name in PARTS:
        try:
            out.append((name, importlib.import_module(f"{__package__}.parts.{name}")))
        except ModuleNotFoundError as e:
            if e.name != f"{__package__}.parts.{name}":
                raise
    return out


class Context:
    """A project being written: the runtime, the pool, the text bank, the flags, the tables, the kinds a room's `put`
    can have, the scenes by name"""

    def __init__(self, project, runtime, pool_vrom, oot=None, plain=None):
        self.project = project
        self.runtime = runtime
        self.pool_vrom = pool_vrom
        self.pool = Pool(runtime)
        self.files = FileTable(runtime, pool_vrom)
        self.text = TextBank(runtime)
        self.flags = {}
        self.tables = {}  # table id -> (record size, [records])
        self.kinds = {}   # a `put`'s kind -> its part's function (ctx, item, where) -> (actor, params, object)
        self.scene_numbers = {}
        self.scenes = {}
        self.scene = None
        self.room = None
        self.parts = load_parts()
        self.pool_bytes = None  # the pool, once written whole (write())
        self.flag_counts = (0, 0)
        self.run_time = {}  # (scene, room index): [(ACTOR_X, how many)] its things spawn as the game runs
        self._names = {}  # (name_of's)
        self.kinds["actor"] = put_actor
        self.time_speed = TIME_SPEED  # How fast time goes in its rooms ("clock")
        self.moves = {}  # A scene's number -> how it's written moved over, for a fight of a set place (moved.py)
        # The project's own: its models of Ocarina of Time's (`oot`: that ROM), and its rooms' textures of either game's
        # (`plain`: the maker's own Majora's Mask)
        self.objects = Objects(self, oot, plain)

    # ------------------------------------------------------------------------------------------- names

    def value(self, name):
        return self.runtime.value(name)

    def at_run_time(self, actor, count=1):
        """An actor the room being written spawns as the game runs (a boss's summons, its reward), for the meter's
        heap and object space (meter.py)"""
        if self.scene is not None and self.room is not None:
            self.run_time.setdefault((self.scene.name, self.room.index), []).append((actor, count))

    def flag(self, ref, where, key=None):
        """A flag a project names, as the runtime's ModMakerFlag (kind, id): None (none), a project flag's name, or
        {"switch": n} / {"chest": n} / {"collectible": n} / {"cleared": room} of the scene it's asked in. `key`: where in the
        value being read the flag is (its problems' path)"""
        if ref is None:
            return (self.value("MOD_FLAG_NONE"), 0)
        if isinstance(ref, str):
            need(ref in self.flags, f"{where}: there's no flag called {ref!r} in the project's flags", key,
                 "flag-unknown")
            return (self.value("MOD_FLAG_SAVED"), self.flags[ref])
        need(isinstance(ref, dict) and len(ref) == 1, f"{where}: a flag is a name or {{\"switch\": n}} (or chest, "
                                                      "collectible, cleared)", key, "flag-form")
        (kind, n), = ref.items()
        limits = {"switch": 0x7F, "chest": 0x1F, "collectible": 0x7F, "cleared": 0x1F}
        need(kind in limits, f"{where}: a flag's kind is a project flag's name, or one of {', '.join(limits)}", key,
             "flag-form")
        need(isinstance(n, int) and not isinstance(n, bool), f"{where}: a {kind} flag is a number", key, "flag-form")
        need(0 <= n <= limits[kind], f"{where}: a {kind} flag is 0 to {limits[kind]}", key, "flag-range")
        return (self.value(f"MOD_FLAG_{kind.upper()}"), n)

    def flag_bytes(self, ref, where, key=None):
        import struct
        kind, n = self.flag(ref, where, key)
        return struct.pack(">BxH", kind, n)

    def entrance(self, to, where, key=None):
        """An entrance a project names: "back" (the way Link came in), {"scene": a project scene's name, "spawn": n},
        or {"game": an ENTR_SCENE_ name without the prefix, "spawn": n}"""
        if to == "back":
            return WAY_BACK
        keys = [] if key is None else [key] if not isinstance(key, list) else key
        need(isinstance(to, dict), f"{where}: where it leads is \"back\", {{\"scene\": name, \"spawn\": n}} or "
                                   "{\"game\": ENTRANCE_NAME, \"spawn\": n}", key, "entrance-form")
        spawn = to.get("spawn", 0)
        need(isinstance(spawn, int) and not isinstance(spawn, bool) and 0 <= spawn < 32, f"{where}: a spawn is 0 to 31",
             keys + ["spawn"], "entrance-spawn")
        if "scene" in to:
            need(to["scene"] in self.scene_numbers, f"{where}: there's no scene called {to['scene']!r} in the project",
                 keys + ["scene"], "scene-unknown")
            n = self.scene_numbers[to["scene"]]
            need(spawn < self.value("MOD_MAKER_SPAWNS"), f"{where}: a maker scene has spawns 0 to "
                                                         f"{self.value('MOD_MAKER_SPAWNS') - 1}", keys + ["spawn"],
                 "entrance-spawn")
            spawns = len(self.project["scenes"][self._scene_index(to["scene"])].get("spawns") or [])
            need(spawn < spawns, f"{where}: scene {to['scene']!r} has {spawns} spawns (0 to {spawns - 1})",
                 keys + ["spawn"], "entrance-spawn")
            _, entr = self.runtime.maker_scene(n)
        elif "game" in to:
            name = to["game"]
            need(name in self.runtime.entrance_scenes, f"{where}: {name} isn't one of the game's entrances (an "
                                                       "ENTR_SCENE_ name without its prefix: SOUTH_CLOCK_TOWN)",
                 keys + ["game"], "entrance-unknown")
            entr = self.runtime.entrance_scenes[name]
        else:
            raise MakerError(f"{where}: where it leads names a \"scene\" or a \"game\" entrance", key, "entrance-form")
        return ((entr & 0x7F) << 9) | ((spawn & 0x1F) << 4)

    def _scene_index(self, name):
        for i, s in enumerate(self.project.get("scenes") or []):
            if s.get("name", f"scene{i}") == name:
                return i
        raise MakerError(f"there's no scene called {name!r}")

    def sequence(self, name, where, key=None):
        """A song by its NA_BGM_ name, or one of Ocarina of Time's ("oot:...", oot_songs.py); none: no music"""
        if name is None:
            return 0x7F
        if isinstance(name, int):
            return name
        if oot_songs.is_one(name):
            return self.objects.song(name, where, key)
        need(name in self.runtime.sequences, f"{where}: {name} isn't a song of the game's (an NA_BGM_ name)", key,
             "song-unknown")
        return self.runtime.sequences[name]

    # ------------------------------------------------------------------------------------------- tables

    def declare(self, table, struct_name):
        """A part's table of records: its id (a MOD_MAKER_TABLE_ name) and its record's struct (its size the
        runtime's)"""
        tid = self.value(table)
        size = self.runtime.record_size(struct_name)
        self.tables.setdefault(tid, (size, []))
        return tid

    def record(self, table, blob):
        """A record added to a table: its index (an actor's params)"""
        tid = self.value(table) if isinstance(table, str) else table
        need(tid in self.tables, f"internal: table {table} wasn't declared")
        size, rows = self.tables[tid]
        need(len(blob) <= size, f"internal: a record of {table} is {len(blob)} bytes, the runtime's {size}")
        rows.append(blob + bytes(size - len(blob)))
        return len(rows) - 1

    # ------------------------------------------------------------------------------------------- rooms

    def put(self, item, where):
        """Something put into a room by its kind's part (the room being written is self.room, of the scene self.scene:
        a rooms.GridRoom and its rooms.Translation): an entry of the room's actor list, as the translator's put hook
        gives it (rooms.Translation.thing): (actor, pos, rot, params, object, {"half_days": n, "raw": "z",
        "objects": [more the room loads for it], "cs": [its cutscene's entry]})"""
        need(isinstance(item, dict), f"{where}: a thing put in a room is {{\"kind\": ..., \"pos\": [x, y, z], ...}}",
             code="put-form")
        kind = item.get("kind")
        need(kind in self.kinds, f"{where}: kind {kind!r} is none this runtime has ({', '.join(sorted(self.kinds))})",
             "kind", "kind-unknown")
        pos = item.get("pos")
        need(isinstance(pos, (list, tuple)) and len(pos) == 3 and all(isinstance(v, (int, float)) for v in pos),
             f"{where}: its pos is [x, y, z]", "pos", "pos-form")
        yaw = item.get("yaw", 0)
        need(isinstance(yaw, (int, float)) and not isinstance(yaw, bool), f"{where}: its yaw is a number of degrees",
             "yaw")
        half_days = item.get("half_days", 0)
        need(isinstance(half_days, int) and not isinstance(half_days, bool), f"{where}: its half_days are a number",
             "half_days")
        got = self.kinds[kind](self, item, where)
        actor, params, obj = got[:3]
        # (a fourth, a kind's say on its entry: {"plain": {"z": n}} its z rotation (or x, or y) as a plain number, for
        # an actor of the game's that reads a number there, as En_Box its switch flag; {"turn": (x, z)} how it leans, in
        # degrees; {"yaw": deg} the way it faces, whatever its item says; {"up": n} how far over its spot it stands,
        # {"out": (x, z)} how far off it;
        # {"objects": [names]} more the room loads for it; {"cs": [scenekit.Cutscene's keywords, ...]} its cutscene's
        # entry, or a chain of them)
        entry = got[3] if len(got) > 3 else {}
        if obj and obj in self.keeps():
            obj = 0
        plain, turn = entry.get("plain", {}), entry.get("turn", (0, 0))
        need(all(a in "xyz" and -180 < n <= 180 for a, n in plain.items()),
             f"internal: an entry's plain rotations are -179 to 180, not {plain}")
        yaw = entry.get("yaw", yaw)
        rot = [plain.get(a, d) for a, d in zip("xyz", (int(round(turn[0])), int(round(yaw)), int(round(turn[1]))))]
        half_days &= self.value("HALFDAYBIT_ALL")
        if half_days == self.value("HALFDAYBIT_ALL"):
            half_days = 0  # (every half-day: the game reads 0 as all of them)
        out = entry.get("out", (0, 0))
        pos = (pos[0] + out[0], pos[1] + entry.get("up", 0), pos[2] + out[1])
        return (self.name_of("actors", self.runtime.actor(actor)), pos, tuple(rot),
                int(params) & 0xFFFF, self.name_of("objects", obj) if obj else None,
                {"half_days": half_days, "raw": "".join(sorted(plain)), "objects": entry.get("objects", []),
                 "cs": entry.get("cs", [])})

    def name_of(self, what, number):
        """An actor's or an object's name (the kit's scenes name them: its checks read them by name), from its
        number; the number itself, written out, for one the runtime's manifest has no name for"""
        names = self._names.get(what)
        if names is None:
            names = self._names[what] = {}
            for name, i in getattr(self.runtime, what).items():
                names.setdefault(i, name)
        return names.get(number, str(number))

    def keeps(self):
        rt = self.runtime
        return {rt.object(k) for k in ("GAMEPLAY_KEEP", "GAMEPLAY_FIELD_KEEP", "GAMEPLAY_DANGEON_KEEP")}


def put_actor(ctx, item, where):
    """A game actor by name: {"kind": "actor", "actor": "ACTOR_X", "params": n, "object": "OBJECT_X" (its profile's by
    default), "pos": [...], "yaw": deg}"""
    rt = ctx.runtime
    need("actor" in item, f"{where}: an actor names its \"actor\" (ACTOR_X)", "actor")
    with at("actor"):
        actor = rt.actor(item["actor"])
    obj = item.get("object")
    if obj is None and isinstance(item["actor"], str):
        obj = rt.m.get("actor_objects", {}).get(item["actor"])
    with at("object"):
        obj = rt.object(obj) if obj else 0
    return actor, int(item.get("params", 0)), obj


def check(project, runtime, pool_vrom=None, test=None, oot=None):
    """Every problem a project has, and what it needs of the game's memory against what the game has: {"ok": no
    errors, "diagnostics": [{"level", "code", "path", "message"}, ...], "measures": the meter's (meter.py), "context":
    the project as written}. What the app runs on every change (`test`: as a test build, testplay.py; `oot`: the
    maker's Ocarina of Time ROM as .z64 bytes, which a project with models of it needs)"""
    from . import meter
    from .runtime import Runtime
    if not isinstance(runtime, Runtime):
        runtime = Runtime(runtime)
    rep = Report()
    with checking(rep):
        ctx = write(project, runtime, runtime.m["pool_vrom"] if pool_vrom is None else pool_vrom, test, oot)
        measures = {}
        with guard(topic="meter"):
            measures = meter.measure(ctx)
    return {"ok": not rep.errors, "diagnostics": rep.diagnostics, "measures": measures, "context": ctx}


def build(project, runtime, pool_vrom, test=None, oot=None, plain=None):
    """The project's pool (bytes) for the runtime, and its context (its scene and room files are ctx.files, a
    FileTable; a test build's start, `test` as testplay.py has it, ctx.test). A project with errors is a MakerError:
    the first error's, every problem the check found in its `diagnostics`"""
    rep = Report()
    with checking(rep):
        ctx = write(project, runtime, pool_vrom, test, oot, plain)
    if rep.errors:
        first = rep.errors[0]
        e = MakerError(first["message"], code=first["code"], path=first["path"])
        e.diagnostics = rep.diagnostics
        raise e
    return ctx.pool_bytes, ctx


def begins(ctx, project):
    """How a new file of the project's game begins ("begin"), written in the pool's header; a game that begins in the
    project does at its start, or its first scene's first spawn when it names none (or names the way back)"""
    begin = project.get("begin", "game")
    need(isinstance(begin, str) and begin in BEGINS, f"a game begins as one of {', '.join(BEGINS)}, not {begin!r}", "begin",
         "begin")
    ctx.pool.begin = ctx.value(BEGINS[begin])
    if begin != "dungeon" or ctx.pool.start not in (0, WAY_BACK):
        return
    first = next((name for name, n in ctx.scene_numbers.items() if n == 0), None)
    need(first is not None, "its game begins in the project, which has no scene to begin in", "begin", "begin-scene")
    ctx.pool.start = ctx.entrance({"scene": first, "spawn": 0}, "where its game begins")


def write(project, runtime, pool_vrom, test=None, oot=None, plain=None):
    """The project written for the runtime inside a check (base.checking): every problem kept in the check's report,
    each part of the project that can still be read written; the context (its pool's bytes `pool_bytes`, None when a
    problem stopped it; its scene and room files ctx.files). With a `test` (testplay.py), a test build: its pool's
    header names where the game starts (testStart), a spawn added for it where the room has none, and ctx.test says
    what Link starts at; without, the shared build, ctx.test None"""
    from . import testplay
    ctx = None
    chosen = None
    with guard(topic="format") as g:
        project = load(project)
    if g.failed:
        return Context({}, runtime, pool_vrom)
    if test is not None:
        with guard(topic="test") as g:
            project, chosen = testplay.prepare(project, runtime, test)
        if g.failed:
            chosen = None
    ctx = Context(project, runtime, pool_vrom, oot, plain)
    ctx.pool_bytes = None
    ctx.test = None
    from . import schema
    schema.warn_unknown(project)
    # (from here on, a scene with a fight of the game's that works at one place only is where that place is)
    project, ctx.moves = moved.moved(project)
    ctx.project = project
    titles = {s.get("title") for s in project.get("scenes") or [] if isinstance(s, dict) and
              isinstance(s.get("title"), str)}
    with guard("text", topic="text"):
        need(isinstance(project.get("text") or {}, dict), "the project's text is {name: message}", code="text-form")
        for name, msg in (project.get("text") or {}).items():
            with guard(name):
                if name in titles:
                    msg = dict(msg) if isinstance(msg, dict) else {"text": msg}
                    need(msg.setdefault("box", "title") == "title",
                         f"message {name!r} is a scene's title: its box is \"title\" (or none), not {msg['box']!r}",
                         "box")
                ctx.text.add(name, msg)
    keep, cycle = runtime.value("MOD_MAKER_FLAGS_KEEP"), runtime.value("MOD_MAKER_FLAGS_CYCLE")
    nk = nc = 0
    with guard("flags", topic="flag"):
        need(isinstance(project.get("flags") or [], list), "the project's flags are a list", code="flags-form")
        for k, f in enumerate(project.get("flags") or []):
            with guard(k):
                need(isinstance(f, (str, dict)), "a flag is its name, or {\"name\": ..., \"cycle\": true}",
                     code="flag-form")
                name, is_cycle = (f, False) if isinstance(f, str) else (f.get("name"), bool(f.get("cycle")))
                need(isinstance(name, str) and name, "a flag has a name", "name")
                need(name not in ctx.flags, f"two flags are called {name!r}", code="flag-twice")
                if is_cycle:
                    need(nc < cycle, f"more than {cycle} flags for the cycle", code="too-many-flags")
                    ctx.flags[name] = keep + nc
                    nc += 1
                else:
                    need(nk < keep, f"more than {keep} kept flags", code="too-many-flags")
                    ctx.flags[name] = nk
                    nk += 1
    ctx.flag_counts = (nk, nc)
    with guard("clock", topic="clock"):
        need(project.get("clock", "runs") in CLOCKS, f"the project's clock is one of {', '.join(CLOCKS)}, not "
                                                     f"{project.get('clock')!r}", code="clock")
        ctx.time_speed = CLOCKS[project.get("clock", "runs")]
    scenes = project.get("scenes") or []
    with guard("scenes", topic="scene"):
        need(isinstance(scenes, list), "the project's scenes are a list", code="scenes-form")
        need(len(scenes) <= runtime.value("MOD_MAKER_SCENES"), f"more than {runtime.value('MOD_MAKER_SCENES')} scenes",
             code="too-many-scenes")
    if not isinstance(scenes, list):
        scenes = []
    scenes = scenes[:runtime.value("MOD_MAKER_SCENES")]
    for i, s in enumerate(scenes):
        with guard("scenes", i, topic="scene"):
            need(isinstance(s, dict), "a scene is {\"name\": ..., \"rooms\": [...], ...}", code="scene-form")
            name = s.get("name", f"scene{i}")
            need(name not in ctx.scene_numbers, f"two scenes are called {name!r}", "name", "scene-twice")
            ctx.scene_numbers[name] = i
    for name, part in ctx.parts:
        if hasattr(part, "prepare"):
            with guard(topic=name):
                part.prepare(ctx)
    # (a part's prepare may give the project a copy with more in it: a cutscene a room starts is put in its room)
    if isinstance(ctx.project.get("scenes"), list):
        scenes = ctx.project["scenes"][:runtime.value("MOD_MAKER_SCENES")]
    for i, s in enumerate(scenes):
        if not isinstance(s, dict):
            continue
        with guard("scenes", i, topic="scene"):
            sc, vroms = scenes_mod.write(ctx, i, s)
            ctx.scenes[sc.name] = sc
            title = 0
            if s.get("title"):
                with at("title"):
                    title = ctx.text.id(s["title"], f"scene {sc.name!r}'s title")
            ctx.pool.scenes[i] = (vroms, title, sc.draw_config, sc.on)
    for name, part in ctx.parts:
        if hasattr(part, "finish"):
            with guard(topic=name):
                part.finish(ctx)
    with guard(topic="models"):
        ctx.objects.finish()
    for tid, (size, rows) in sorted(ctx.tables.items()):
        ctx.pool.table(tid, rows, size)
    bank, count = ctx.text.bank()
    if count:
        ctx.pool.text = (ctx.pool.add(bank), len(bank))
        ctx.pool.text_count = count
    if project.get("start"):
        with guard("start", topic="start"):
            ctx.pool.start = ctx.entrance(project["start"], "the project's start")
    with guard(topic="begin"):
        begins(ctx, project)
    if chosen is not None:
        with guard(topic="test"):
            ctx.test = testplay.answer(ctx, chosen)
    elif test is not None:
        rep = report()
        if rep is not None and not rep.errors:
            error("the test's start couldn't be chosen: the scene it's in can't be read", "test", "test-scene")
        return ctx
    ctx.pool_bytes = ctx.pool.bytes()
    return ctx
