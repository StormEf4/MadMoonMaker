"""
Ocarina of Time (US 1.0), read: its file table, its code file's scene and object tables, scene and room headers,
collision (with the surface values whose meaning is the same in Majora's Mask), light settings, room shapes, skeletons,
display lists (gbi.py), and the pieces of it the quest keeps, packed (pack.py) into programs (program.py).

Numbers only: an Oot reads the user's own ROM in memory; what leaves it is counts, offsets, names, sha1s and programs.
Its tables' places (US10) are derived numbers, checked against the ROM by their structure (every row a file of the
file table) before anything is read from them, so another revision is refused by name rather than misread.
"""

import struct
from collections import Counter, namedtuple

from . import gbi, pack
from .oot_names import OBJECT_NAMES, SCENE_NAMES
from .rom import Rom, RomError, rom_path, s16, sha1, u16, u32

# OoT US 1.0's tables: the file table, the code file (its index), the scene table (0x14-byte rows: the scene's file,
# its title card's, then four bytes, the second the draw config) and the object table (8-byte rows of a file's VROM
# start and end; {0, 0} an unset row), each at its offset in the code file
US10 = dict(dmadata=0x7430, files=1510, code=27, scene_table=0xEA440, scene_rows=101, object_table=0xE7F58,
            object_rows=0x192)
SCENE_ROW, OBJECT_ROW = 0x14, 8
# The scene and room header's commands (OoT's names: z64scene.h's SCENE_CMD_ID_*)
COMMANDS = {
    0x00: "SPAWN_LIST", 0x01: "ACTOR_LIST", 0x02: "UNUSED_02", 0x03: "COLLISION_HEADER", 0x04: "ROOM_LIST",
    0x05: "WIND_SETTINGS", 0x06: "ENTRANCE_LIST", 0x07: "SPECIAL_FILES", 0x08: "ROOM_BEHAVIOR", 0x09: "UNDEFINED_9",
    0x0A: "ROOM_SHAPE", 0x0B: "OBJECT_LIST", 0x0C: "LIGHT_LIST", 0x0D: "PATH_LIST", 0x0E: "TRANSITION_ACTOR_LIST",
    0x0F: "ENV_LIGHT_SETTINGS", 0x10: "TIME_SETTINGS", 0x11: "SKYBOX_SETTINGS", 0x12: "SKYBOX_DISABLES",
    0x13: "EXIT_LIST", 0x14: "END", 0x15: "SOUND_SETTINGS", 0x16: "ECHO_SETTINGS", 0x17: "CUTSCENE_DATA",
    0x18: "ALTERNATE_HEADER_LIST", 0x19: "MISC_SETTINGS",
}
END = 0x14
LIGHT_SETTING = 0x16      # EnvLightSettings, the same in both games (MM z64environment.h)
ACTOR_ENTRY, TRANSITION_ENTRY = 0x10, 0x10
SCENE_SEGMENT, ROOM_SEGMENT, OBJECT_SEGMENT = 2, 3, 6
# The segments a scene's draw config sets (OoT's sceneDrawConfigs: 8 to 0xD) and a skeleton's draw (the eyes and mouth
# at 8 and 9, the cull list at 0xC, the limbs' matrices at 0xD)
SCENE_DRAW = (8, 9, 0xA, 0xB, 0xC, 0xD)
SKELETON_DRAW = (8, 9, 0xC, 0xD)

# A surface type's two words, field by field (OoT bgcheck.h and MM z64bgcheck.h lay them out the same)
SURFACE0 = (("bgcam", 0, 0xFF), ("exit", 8, 0x1F), ("floor_type", 13, 0x1F), ("unk18", 18, 7), ("wall_type", 21, 0x1F),
            ("floor_property", 26, 0xF), ("soft", 30, 1), ("horse_blocked", 31, 1))
SURFACE1 = (("material", 0, 0xF), ("floor_effect", 4, 3), ("light", 6, 0x1F), ("echo", 11, 0x3F),
            ("hookshot", 17, 1), ("conveyor_speed", 18, 7), ("conveyor_direction", 21, 0x3F), ("unk27", 27, 1),
            ("rest", 28, 0xF))
# The values of each field whose meaning is the same in both games (from the two decomps' enums); a field not listed
# is an index (into the scene's own cameras, exits or light settings), a sound's echo, a direction or a yes/no, the
# same in both. Material 3 is OoT's JABU and MM's DIRT_SHALLOW; MM adds material 14 (SNOW), floor effect 3, floor
# properties 1, 2 and 13 and floor types 13-15
SURFACE_SAME = dict(
    floor_type=set(range(13)), unk18={0}, wall_type=set(range(13)), floor_property={0, 5, 6, 7, 8, 9, 11, 12},
    material={0, 1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13}, floor_effect={0, 1, 2}, conveyor_speed={0, 1, 2, 3},
    unk27={0}, rest={0})
MATERIALS = ("dirt", "sand", "stone", "jabu", "water_shallow", "water_deep", "tall_grass", "lava", "grass", "bridge",
             "wood", "dirt_soft", "ice", "carpet")
# A polygon's flag bits (the top three of each vertex index): vIA's are the poly's exclusions (camera, entity,
# projectiles) in both; vIB's 0x2000 is the floor conveyor in both, but 0x4000 and 0x8000 are MM's only (a Deku
# flower, and a flag MM's bgcheck reads); vIC has none
POLY_FLAGS_SAME = {"vIA": 0xE000, "vIB": 0x2000, "vIC": 0}
POLY_FLAG_NAMES = {("vIA", 0x2000): "ignore_camera", ("vIA", 0x4000): "ignore_entity",
                   ("vIA", 0x8000): "ignore_projectiles", ("vIB", 0x2000): "conveyor", ("vIB", 0x4000): "mm_only_4000",
                   ("vIB", 0x8000): "mm_only_8000", ("vIC", 0x2000): "vic_2000", ("vIC", 0x4000): "vic_4000",
                   ("vIC", 0x8000): "vic_8000"}

Cmd = namedtuple("Cmd", "code d1 d2 at")
ObjectRow = namedtuple("ObjectRow", "id name vrom_start vrom_end index")
SceneRow = namedtuple("SceneRow", "id name file index title_index draw_config")
RoomRef = namedtuple("RoomRef", "n vrom_start vrom_end index")
Limb = namedtuple("Limb", "index offset joint child sibling dls")


class OotError(ValueError):
    pass


def lookup(names, ref, what):
    """An id from a name (OBJECT_X, SCENE_X, a scene's file name) or a number (0x5E)"""
    if isinstance(ref, int):
        return ref
    try:
        return int(ref, 0)
    except ValueError:
        pass
    want = ref.upper()
    for i, n in enumerate(names):
        if want in (n.split(":")[0], n.split(":")[-1].upper()):
            return i
    raise OotError("no %s named %s" % (what, ref))


def commands(data, off, seg):
    """A scene or room header's commands from `off` to its END"""
    out = []
    while True:
        if off + 8 > len(data):
            raise OotError("a header at 0x%X runs off its file" % off)
        code, d1, d2 = data[off], data[off + 1], u32(data, off + 4)
        if code not in COMMANDS:
            raise OotError("a header command the reader doesn't know, 0x%02X, at 0x%X" % (code, off))
        out.append(Cmd(code, d1, d2, off))
        if code == END:
            return out
        off += 8


def offset(addr, seg, data, what):
    """A segment address's offset in its file, refused if it isn't the file's segment or is past it"""
    if addr >> 24 != seg or (addr & 0xFFFFFF) > len(data):
        raise OotError("%s 0x%08X isn't in its file (segment 0x%X, 0x%X bytes)" % (what, addr, seg, len(data)))
    return addr & 0xFFFFFF


def surface_fields(w0, w1):
    out = {name: (w0 >> shift) & mask for name, shift, mask in SURFACE0}
    out.update({name: (w1 >> shift) & mask for name, shift, mask in SURFACE1})
    return out


def surface_problems(fields, allowed=()):
    """The fields of a surface type whose value means something else in MM (or nothing): [(field, value)], less those
    a description maps (`allowed`: {(field, value)})"""
    return [(f, fields[f]) for f, same in SURFACE_SAME.items()
            if fields[f] not in same and (f, fields[f]) not in allowed]


def poly_flags(data, off, count):
    """{(vertex word, bit): polygons} of the polygons' flag bits"""
    out = Counter()
    for i in range(count):
        p = off + 0x10 * i
        for name, at in (("vIA", 2), ("vIB", 4), ("vIC", 6)):
            v = u16(data, p + at)
            for bit in (0x2000, 0x4000, 0x8000):
                if v & bit:
                    out[(name, bit)] += 1
    return out


def poly_flag_problems(flags, allowed=()):
    """The flag bits set on polygons whose meaning differs in MM: [(name, polygons)]"""
    return [(POLY_FLAG_NAMES[k], n) for k, n in sorted(flags.items())
            if not k[1] & POLY_FLAGS_SAME[k[0]] and POLY_FLAG_NAMES[k] not in allowed]


Polygon = namedtuple("Polygon", "index type corners normal dist")   # corners: vertex indices; normal: unit, floats
Spawn = namedtuple("Spawn", "index actor pos rot params")              # a spawn list's entry (pos, rot: s16 triples)
Transition = namedtuple("Transition", "index front back actor pos yaw params")
FLOOR_NORMAL_Y = 0.5   # a polygon whose normal's y is at least this is a floor (the game's own test is a little off it)
FLOOR_REACH = 50       # how far above a point a floor is still found under it (BgCheck's check starts that high)


def _in_triangle_xz(x, z, a, b, c):
    """Whether (x, z) is in a triangle's xz projection (edges included)"""
    def side(p, q):
        return (q[0] - p[0]) * (z - p[2]) - (q[2] - p[2]) * (x - p[0])

    d1, d2, d3 = side(a, b), side(b, c), side(c, a)
    return not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0))


class Collision:
    """A CollisionHeader read: its counts and lists' offsets, its surface types (fields), its polygons' types and flag
    bits, its cameras and water boxes"""

    def __init__(self, data, off, seg):
        self.offset = off
        if off + 0x2C > len(data):
            raise OotError("a collision header at 0x%X runs off its file" % off)
        self.bounds = (struct.unpack_from(">3h", data, off), struct.unpack_from(">3h", data, off + 6))
        self.n_vertices, self.n_polygons, self.n_waterboxes = (u16(data, off + o) for o in (0xC, 0x14, 0x24))
        ptr = {k: u32(data, off + o) for k, o in (("vertices", 0x10), ("polygons", 0x18), ("surfaces", 0x1C),
                                                  ("bgcams", 0x20), ("waterboxes", 0x28))}
        self.offsets = {k: (offset(v, seg, data, "collision " + k) if v else None) for k, v in ptr.items()}
        po = self.offsets["polygons"]
        self.poly_types = [u16(data, po + 0x10 * i) for i in range(self.n_polygons)] if self.n_polygons else []
        self.flags = poly_flags(data, po, self.n_polygons) if self.n_polygons else Counter()
        so = self.offsets["surfaces"]
        n_surf = max(self.poly_types) + 1 if self.poly_types else 0
        self.surfaces = [surface_fields(u32(data, so + 8 * i), u32(data, so + 8 * i + 4)) for i in range(n_surf)]
        wo = self.offsets["waterboxes"]
        self.waterboxes = [u32(data, wo + 0x10 * i + 0xC) for i in range(self.n_waterboxes)] if wo else []
        cams = [s["bgcam"] for s in self.surfaces] + [p & 0xFF for p in self.waterboxes]
        co = self.offsets["bgcams"]
        self.bgcams = []
        if co is not None and cams:
            for i in range(max(cams) + 1):
                e = co + 8 * i
                self.bgcams.append((u16(data, e), s16(data, e + 2), u32(data, e + 4)))
        # Its geometry, in memory only (a description's landmarks are checked against it, never copied from it)
        vo = self.offsets["vertices"]
        self.vertices = ([struct.unpack_from(">3h", data, vo + 6 * i) for i in range(self.n_vertices)]
                         if vo is not None else [])
        self.polygons = []
        for i in range(self.n_polygons):
            e = po + 0x10 * i
            corners = tuple(u16(data, e + o) & 0x1FFF for o in (2, 4, 6))
            if max(corners) >= len(self.vertices):
                raise OotError("collision polygon %d names a vertex past the %d there are" % (i, len(self.vertices)))
            normal = tuple(v / 32767.0 for v in struct.unpack_from(">3h", data, e + 8))
            self.polygons.append(Polygon(i, self.poly_types[i], corners, normal, s16(data, e + 0xE)))
        self.uses = Counter(self.poly_types)
        # The polygons of each surface type that carry vIB's conveyor bit (a floor that moves Link: an exit's too)
        self.conveyors = Counter()
        for i, t in enumerate(self.poly_types):
            if u16(data, po + 0x10 * i + 4) & 0x2000:
                self.conveyors[t] += 1

    def floors_at(self, x, z, polygons=None):
        """[(polygon, y)] of the floors (normal's y at least FLOOR_NORMAL_Y) over or under (x, z), highest first"""
        out = []
        for p in (self.polygons if polygons is None else polygons):
            if p.normal[1] < FLOOR_NORMAL_Y:
                continue
            a, b, c = (self.vertices[i] for i in p.corners)
            if _in_triangle_xz(x, z, a, b, c):
                out.append((p, -(p.normal[0] * x + p.normal[2] * z + p.dist) / p.normal[1]))
        return sorted(out, key=lambda t: -t[1])

    def floor_at(self, x, y, z, reach=FLOOR_REACH):
        """The floor (polygon, its y) under (x, y, z), as the game's floor check finds it: the highest at or below
        y + reach, or None"""
        for p, fy in self.floors_at(x, z):
            if fy <= y + reach:
                return p, fy
        return None

    def surface_of(self, polygon):
        """The surface type's fields of a polygon"""
        return self.surfaces[polygon.type]

    def exit_polygons(self, n):
        """The polygons whose surface type names exit n (1-based)"""
        return [p for p in self.polygons if self.surfaces[p.type]["exit"] == n]

    def exits(self):
        """The exit indices its surfaces name (1-based: n is the scene's exit list's entry n - 1)"""
        return sorted({s["exit"] for s in self.surfaces if s["exit"]})

    def problems(self, allowed=()):
        """What in it means something else in MM: surface fields by type, and polygon flag bits"""
        out = []
        for i, s in enumerate(self.surfaces):
            for f, v in surface_problems(s, allowed):
                out.append("surface type %d: %s %d" % (i, f, v))
        for name, n in poly_flag_problems(self.flags, allowed):
            out.append("%d polygons with %s" % (n, name))
        return out


class RoomShape:
    """A room's shape: type 0 (normal) or 2 (cullable), its (opa, xlu) lists; type 1 (a prerendered background) is
    refused"""

    def __init__(self, data, off):
        self.offset = off
        self.type, self.count = data[off], data[off + 1]
        if self.type not in (0, 2):
            raise OotError("room shape type %d at 0x%X: only types 0 and 2 are read" % (self.type, off))
        start = offset(u32(data, off + 4), ROOM_SEGMENT, data, "room shape entries")
        self.entries_at = start
        size = 8 if self.type == 0 else 0x10
        self.entries = []
        for i in range(self.count):
            e = start + size * i
            if self.type == 0:
                self.entries.append((u32(data, e), u32(data, e + 4)))
            else:
                self.entries.append((u32(data, e + 8), u32(data, e + 12)))

    def lists(self):
        return [a for e in self.entries for a in e if a]


class Scene:
    def __init__(self, oot, row):
        self.oot, self.row = oot, row
        self.id, self.name, self.index = row.id, row.name, row.index
        self.data = oot.rom.file(row.index)
        self.header = commands(self.data, 0, SCENE_SEGMENT)
        self.cmd = {c.code: c for c in self.header}

    def at(self, code):
        """(count, offset) of a header command's list, or None"""
        c = self.cmd.get(code)
        if c is None:
            return None
        return c.d1, offset(c.d2, SCENE_SEGMENT, self.data, COMMANDS[code])

    def alternate_headers(self):
        """The alternate headers' offsets (None for an unset slot), as far as the list's entries are headers"""
        c = self.cmd.get(0x18)
        if c is None:
            return []
        p, out = offset(c.d2, SCENE_SEGMENT, self.data, "alternate headers"), []
        while p + 4 <= len(self.data) and len(out) < 32:
            a = u32(self.data, p)
            if a == 0:
                out.append(None)
            elif a >> 24 == SCENE_SEGMENT and (a & 0xFFFFFF) % 8 == 0 and (a & 0xFFFFFF) < len(self.data):
                try:
                    commands(self.data, a & 0xFFFFFF, SCENE_SEGMENT)
                except OotError:
                    break
                out.append(a & 0xFFFFFF)
            else:
                break
            p += 4
        while out and out[-1] is None:
            out.pop()
        return out

    def rooms(self):
        n, off = self.at(0x04)
        out = []
        for i in range(n):
            vs, ve = u32(self.data, off + 8 * i), u32(self.data, off + 8 * i + 4)
            out.append(RoomRef(i, vs, ve, self.oot.rom.index(vs, ve)))
        return out

    def room(self, n):
        return Room(self, self.rooms()[n])

    def collision(self):
        c = self.cmd.get(0x03)
        return Collision(self.data, offset(c.d2, SCENE_SEGMENT, self.data, "collision"), SCENE_SEGMENT) if c else None

    def transitions(self):
        """[(front room, back room, actor id, params)] of the transition actors (doors between rooms)"""
        got = self.at(0x0E)
        if not got:
            return []
        n, off = got
        out = []
        for i in range(n):
            e = off + TRANSITION_ENTRY * i
            out.append((self.data[e], self.data[e + 2], u16(self.data, e + 4), u16(self.data, e + 14)))
        return out

    def spawns(self):
        """The spawn list's entries (Link's places and facings: in memory only)"""
        got = self.at(0x00)
        if not got:
            return []
        n, off = got
        return [Spawn(i, u16(self.data, off + ACTOR_ENTRY * i),
                      struct.unpack_from(">3h", self.data, off + ACTOR_ENTRY * i + 2),
                      struct.unpack_from(">3h", self.data, off + ACTOR_ENTRY * i + 8),
                      u16(self.data, off + ACTOR_ENTRY * i + 14)) for i in range(n)]

    def entrances(self):
        """The entrance list's (spawn, room) pairs: as many as its spawn list has entries (the list has no count of
        its own)"""
        c = self.cmd.get(0x06)
        if not c:
            return []
        off = offset(c.d2, SCENE_SEGMENT, self.data, "entrance list")
        n = len(self.spawns())
        if off + 2 * n > len(self.data):
            raise OotError("the entrance list at 0x%X runs off its file" % off)
        return [(self.data[off + 2 * i], self.data[off + 2 * i + 1]) for i in range(n)]

    def transition_places(self):
        """The transition actors with their places and facings (in memory only)"""
        got = self.at(0x0E)
        if not got:
            return []
        n, off = got
        out = []
        for i in range(n):
            e = off + TRANSITION_ENTRY * i
            out.append(Transition(i, self.data[e], self.data[e + 2], u16(self.data, e + 4),
                                  struct.unpack_from(">3h", self.data, e + 6), s16(self.data, e + 12),
                                  u16(self.data, e + 14)))
        return out

    def lights(self):
        """The light settings, each EnvLightSettings' fields (in memory only)"""
        got = self.at(0x0F)
        if not got:
            return []
        n, off = got
        out = []
        for i in range(n):
            b = self.data[off + LIGHT_SETTING * i:off + LIGHT_SETTING * (i + 1)]
            out.append(dict(ambient=tuple(b[0:3]), dir1=struct.unpack(">3b", b[3:6]), col1=tuple(b[6:9]),
                            dir2=struct.unpack(">3b", b[9:12]), col2=tuple(b[12:15]), fog=tuple(b[15:18]),
                            blend_near=u16(b, 18), far=u16(b, 20)))
        return out

    def keep_object(self):
        c = self.cmd.get(0x07)
        return c.d2 & 0xFFFF if c else None


class Room:
    def __init__(self, scene, ref):
        self.scene, self.ref, self.n, self.index = scene, ref, ref.n, ref.index
        self.data = scene.oot.rom.file(ref.index)
        self.header = commands(self.data, 0, ROOM_SEGMENT)
        self.cmd = {c.code: c for c in self.header}

    def shape(self):
        c = self.cmd.get(0x0A)
        return RoomShape(self.data, offset(c.d2, ROOM_SEGMENT, self.data, "room shape"))

    def objects(self):
        c = self.cmd.get(0x0B)
        if not c:
            return []
        off = offset(c.d2, ROOM_SEGMENT, self.data, "object list")
        return [u16(self.data, off + 2 * i) for i in range(c.d1)]

    def actors(self):
        c = self.cmd.get(0x01)
        if not c:
            return []
        off = offset(c.d2, ROOM_SEGMENT, self.data, "actor list")
        return [u16(self.data, off + ACTOR_ENTRY * i) for i in range(c.d1)]

    def segments(self):
        return {SCENE_SEGMENT: self.scene.data, ROOM_SEGMENT: self.data}

    def walk(self, draw=SCENE_DRAW, strict=True, calls=False):
        """The room's lists walked, the scene file at segment 2 and the room at 3 (`calls`: a gbi.CallWalk, its calls
        into the draw-time segments recorded with what draws after each)"""
        w = (gbi.CallWalk if calls else gbi.Walk)(self.segments(), draw=draw, strict=strict)
        for addr in self.shape().lists():
            w.run(addr)
        return w


def skeleton(data, off, seg=OBJECT_SEGMENT, limb=None):
    """A skeleton header's limbs: (limb type, flex dl count or None, [Limb]); `limb` 'lod' or 'standard', else told
    by the limbs' spacing (0x10 apart: LOD)"""
    table = offset(u32(data, off), seg, data, "limb table")
    count = data[off + 4]
    addrs = [offset(u32(data, table + 4 * i), seg, data, "limb %d" % i) for i in range(count)]
    if limb is None:
        steps = {b - a for a, b in zip(addrs, addrs[1:])}
        limb = "lod" if steps == {0x10} else "standard" if steps == {0xC} else None
        if limb is None:
            raise OotError("the skeleton at 0x%X: its limbs' type can't be told (give it)" % off)
    flex = data[off + 8] if off + 0xC <= len(data) and data[off + 5:off + 8] == b"\0\0\0" else None
    out = []
    for i, a in enumerate(addrs):
        joint = struct.unpack_from(">3h", data, a)
        dls = (u32(data, a + 8), u32(data, a + 12)) if limb == "lod" else (u32(data, a + 8),)
        out.append(Limb(i, a, joint, data[a + 6], data[a + 7], dls))
    return limb, flex, out


class Oot:
    """The user's Ocarina of Time ROM (US 1.0's tables, checked by their structure)"""

    def __init__(self, source=None, tables=US10):
        path = source if source is not None else rom_path("oot")
        if path is None:
            raise RomError("no Ocarina of Time ROM: give its path or set MOD_OOT_ROM")
        self.rom = Rom(path, dmadata=tables["dmadata"])
        if self.rom.identity["game"] != "oot":
            raise RomError(self.rom.identity["message"])
        self.t = tables
        if len(self.rom.entries) != tables["files"]:
            raise RomError("%s: its file table has %d files, US 1.0's %d" %
                           (self.rom.identity["name"], len(self.rom.entries), tables["files"]))
        self._pairs = {(e.vrom_start, e.vrom_end): i for i, e in enumerate(self.rom.entries)}
        self._check_tables()

    def _check_tables(self):
        code = self.code()
        for i in range(self.t["scene_rows"]):
            r = self.t["scene_table"] + SCENE_ROW * i
            if (u32(code, r), u32(code, r + 4)) not in self._pairs:
                raise RomError("%s: the scene table isn't where US 1.0 has it (row 0x%X)" %
                               (self.rom.identity["name"], i))
        for oid in range(self.t["object_rows"]):
            r = self.t["object_table"] + OBJECT_ROW * oid
            vs, ve = u32(code, r), u32(code, r + 4)
            if (vs or ve) and vs != ve and (vs, ve) not in self._pairs:
                raise RomError("%s: the object table isn't where US 1.0 has it (row 0x%X)" %
                               (self.rom.identity["name"], oid))

    def code(self):
        return self.rom.file(self.t["code"])

    def file(self, index):
        return self.rom.file(index)

    # --- objects

    def objects(self):
        """Every object row but the unset ones ({0, 0}); an empty row (start = end) has no file"""
        code, out = self.code(), []
        for oid in range(self.t["object_rows"]):
            r = self.t["object_table"] + OBJECT_ROW * oid
            vs, ve = u32(code, r), u32(code, r + 4)
            if vs == 0 and ve == 0:
                continue
            out.append(ObjectRow(oid, OBJECT_NAMES[oid], vs, ve, self._pairs.get((vs, ve))))
        return out

    def object(self, ref):
        oid = lookup(OBJECT_NAMES, ref, "object")
        row = next((o for o in self.objects() if o.id == oid), None)
        if row is None or row.index is None:
            raise OotError("object 0x%X has no file in this ROM" % oid)
        return row

    def object_source(self, ref):
        """An object's file as a packer's source"""
        row = self.object(ref)
        return pack.Source("oot:" + row.name[len("OBJECT_"):].lower(), "oot", ("dma", row.index),
                           self.rom.file(row.index))

    # --- scenes

    def scenes(self):
        code, out = self.code(), []
        for sid in range(self.t["scene_rows"]):
            r = self.t["scene_table"] + SCENE_ROW * sid
            vs, ve, ts, te = (u32(code, r + k) for k in (0, 4, 8, 12))
            enum, fname = SCENE_NAMES[sid].split(":")
            out.append(SceneRow(sid, enum, fname, self._pairs[(vs, ve)], self._pairs.get((ts, te)),
                                code[r + 0x11]))
        return out

    def scene(self, ref):
        sid = lookup(SCENE_NAMES, ref, "scene")
        if not 0 <= sid < self.t["scene_rows"]:
            raise OotError("scene 0x%X isn't one of the %d" % (sid, self.t["scene_rows"]))
        return Scene(self, self.scenes()[sid])

    def scene_source(self, scene):
        return pack.Source("oot:" + scene.row.file, "oot", ("dma", scene.index), scene.data)

    def room_source(self, room):
        return pack.Source("oot:%s_room_%d" % (room.scene.row.file[:-len("_scene")], room.n), "oot",
                           ("dma", room.index), room.data)


# --- the pieces the quest keeps (each a description; tools/foreign.py writes its program and header from it)

# What a root list of a piece begins with: a list the game draws by name opens with a sync or a mode, a matrix or a
# call, never a vertex or a triangle (an offset that isn't a list's start: walked from there, it reads stray words)
LIST_OPENERS = {0xE7: "RDPPIPESYNC", 0xD7: "TEXTURE", 0xDA: "MTX", 0xDE: "DL", 0xE2: "SETOTHERMODE_L",
                0xE3: "SETOTHERMODE_H", 0xD9: "GEOMETRYMODE", 0xFC: "SETCOMBINE"}


class ObjectPiece:
    """A piece made from an object: its roots (display lists, collision headers, skeletons, plain ranges) by offset in
    the object, the other objects its lists read through other segments (packed in: `reads`, {segment: object}), the
    segments set at draw time (`draw`), its own segment, and what a skeleton's far lists become (`far`).

    `out_seg`: the segment the packed piece is drawn through when it isn't `seg` (pack.py: adult Link's 0x0E, so the
    game's segment 6 stays the form's object). `limbs`, `flex`: what its skeleton root must be (its limb count and its
    flex count of limbs with lists), checked against the ROM when it's packed (tools/foreign.py write and verify) and
    read without the ROM by the checks of what draws it (tools/check_bodies.py). `root_draw`: the draw-time segments a
    list root may call or point into (None: any of `draw`; a hand's list for a skeleton's limb: only 0xC, the cull
    list). Every list root must open as a list does (LIST_OPENERS). `xforms`: runs of the object it keeps reshaped by
    fillkit's transforms, [(name, offset in the object, length, (params...))] (pack.py's Packer.xform: a blade made
    sleeker, the same length in place)."""

    def __init__(self, name, obj, dls=(), collisions=(), skeletons=(), data=(), reads=None, draw=(), seg=6,
                 far="keep", about="", out_seg=None, limbs=None, flex=None, root_draw=None, xforms=()):
        self.name, self.obj, self.seg, self.far, self.about = name, obj, seg, far, about
        self.dls, self.collisions, self.skeletons, self.data = list(dls), list(collisions), list(skeletons), list(data)
        self.reads, self.draw = dict(reads or {}), tuple(draw)
        self.out_seg, self.limbs, self.flex = out_seg, limbs, flex
        self.root_draw = None if root_draw is None else tuple(root_draw)
        self.xforms = [(n, off, length, tuple(params)) for n, off, length, params in xforms]

    def packer(self, oot):
        sources = {self.seg: oot.object_source(self.obj)}
        for s, o in self.reads.items():
            sources[s] = oot.object_source(o)
        p = pack.Packer(self.name, sources, seg=self.seg, draw=self.draw, out_seg=self.out_seg)
        own = self.seg << 24
        segs = {s: src.data for s, src in sources.items()}
        for name, off in self.dls:
            self.check_root(segs, name, off)
            p.dl(name, own | off)
        for name, off in self.collisions:
            p.collision(name, own | off)
        for name, off, limb in self.skeletons:
            tree = p.skeleton(name, own | off, limb=limb, far=self.far)
            _limb, flex, _limbs = skeleton(segs[self.seg], off, self.seg, limb)
            if self.limbs is not None and len(tree) != self.limbs:
                raise pack.PackError("%s: its skeleton %s has %d limbs, its description says %d" %
                                     (self.name, name, len(tree), self.limbs))
            if self.flex is not None and flex != self.flex:
                raise pack.PackError("%s: its skeleton %s's flex count is %s, its description says %d" %
                                     (self.name, name, flex, self.flex))
        for name, off, length in self.data:
            p.data(name, own | off, length)
        for name, off, length, params in self.xforms:
            p.xform(name, own | off, length, params)
        return p

    def check_root(self, segs, name, off):
        """A list root opens as a list does, and calls or points into no draw-time segment but `root_draw`'s"""
        data = segs[self.seg]
        if not 0 <= off <= len(data) - 8:
            raise pack.PackError("%s: its root %s at 0x%X is outside its object" % (self.name, name, off))
        if data[off] not in LIST_OPENERS:
            raise pack.PackError("%s: its root %s at 0x%X begins with 0x%02X (%s), not as a list does (%s)" % (
                self.name, name, off, data[off], gbi.NAMES.get(data[off], "?"), ", ".join(LIST_OPENERS.values())))
        if self.root_draw is None:
            return
        w = gbi.Walk(segs, draw=self.draw, strict=True)
        w.run((self.seg << 24) | off)
        stray = sorted(s for s in w.refs if s in self.draw and s not in self.root_draw)
        if stray:
            raise pack.PackError("%s: its root %s at 0x%X reads the draw-time segments %s; its roots may read only %s" %
                                 (self.name, name, off, ", ".join("0x%X" % s for s in stray),
                                  ", ".join("0x%X" % s for s in self.root_draw) or "none"))

    def pack(self, oot):
        return self.packer(oot).pack()


def pack_scene(oot, scene, rooms=None, draw=SCENE_DRAW, seg=SCENE_SEGMENT, room_seg=ROOM_SEGMENT, name=None,
               based=False, packers=None):
    """A scene's pieces: the scene piece (the textures its rooms read from the scene file, its collision, its light
    settings with their size) and one piece per room (its lists), each room's pointers into the scene file relocated
    into the scene piece (each room piece based: it reads another piece's segment). `name` names the scene piece (the
    rooms' NAME_room_N; else OoT's file names), `based` bases the scene piece too (one placed after the mod's header in
    its file: a scene of the mod's own). (scene piece, [room pieces]); `packers`, a list, gets each piece's packer, the
    scene's first"""
    scene = scene if isinstance(scene, Scene) else oot.scene(scene)
    rooms = [scene.room(n) for n in (rooms if rooms is not None else range(len(scene.rooms())))]
    base_name = name if name is not None else scene.row.file[:-len("_scene")]
    room_packers = []
    for r in rooms:
        rp = pack.Packer("%s_room_%d" % (base_name, r.n), {room_seg: oot.room_source(r)},
                         seg=room_seg, draw=draw, external={seg: (scene.data, None)})
        for i, (opa, xlu) in enumerate(r.shape().entries):
            if opa:
                rp.dl("ENTRY%d_OPA_DL" % i, opa)
            if xlu:
                rp.dl("ENTRY%d_XLU_DL" % i, xlu)
        room_packers.append(rp)
    sp = pack.Packer(name if name is not None else scene.row.file, {seg: oot.scene_source(scene)}, seg=seg, draw=draw,
                     based=based)
    for rp in room_packers:
        sp.adopt(rp.walk)
    col = scene.collision()
    if col:
        sp.collision("COLLISION", (seg << 24) | col.offset)
    lights = scene.at(0x0F)
    if lights:
        sp.data("LIGHT_SETTINGS", (seg << 24) | lights[1], lights[0] * LIGHT_SETTING)
    scene_piece = sp.pack()
    out = []
    for rp in room_packers:
        rp.external[seg] = (scene.data, scene_piece)
        out.append(rp.pack())
    if packers is not None:
        packers += [sp] + room_packers
    return scene_piece, out


class ScenePiece:
    """The pieces made from a scene of OoT's for a scene of the mod's own (a ForeignScene: tools/scenekit.py): its
    scene file's piece (`name`: the collision, the light settings and the textures the rooms read) and one piece per
    room of `rooms` (OoT's room numbers, in the mod's rooms' order: `name`_room_N), all based (each hole after the
    mod's header in its file), the segments `draw` set at draw time (the scene's materials). One description makes
    them all (tools/fills/<name>.py); each is a line of src/mod_foreign.def, the scene's first."""

    def __init__(self, name, scene, rooms, draw=SCENE_DRAW, about=""):
        self.name, self.scene, self.rooms, self.draw, self.about = name, scene, tuple(rooms), tuple(draw), about
        self._packed = {}

    @property
    def names(self):
        """The pieces' names, the scene file's first, then each room's"""
        return [self.name] + ["%s_room_%d" % (self.name, n) for n in self.rooms]

    def pack_all(self, oot):
        """[(name, packer, packed piece)] in names' order (packed once per ROM)"""
        key = id(oot)
        if key not in self._packed:
            packers = []
            scene_piece, rooms = pack_scene(oot, self.scene, rooms=self.rooms, draw=self.draw, name=self.name,
                                            based=True, packers=packers)
            self._packed = {key: [(p.name, pk, p) for p, pk in zip([scene_piece] + rooms, packers)]}
        return self._packed[key]

    def piece(self, oot, name):
        """(packer, packed piece) of one of its pieces, and the other packed pieces its lists read ({segment:
        piece}: a room's scene file piece)"""
        packed = self.pack_all(oot)
        for n, pk, p in packed:
            if n == name:
                others = {} if n == self.name else {packed[0][2].seg: packed[0][2]}
                return pk, p, others
        raise OotError("%s: no piece %s (its pieces: %s)" % (self.name, name, ", ".join(self.names)))
