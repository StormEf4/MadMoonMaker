"""
Shared by the tools that read the game's scenes (tools/survey_scenes.py, tools/kit.py room, tools/check_places.py) and
that write the mod's own (tools/gen_scenes.py, tools/check_scenes.py, tools/kit.py new-scene), never by importing each
other:

- the decomp's own tables, which are source, not ROM data: the scenes (include/tables/scene_table.h), the actors
  (actor_table.h) and their profiles' objects (each overlay's ActorProfile), the objects (object_table.h), and the
  entrances (ENTR_SCENE_* in include/z64scene.h, each scene's spawns in src/code/z_scene_table.c), each with the mod's
  own scenes after the game's (src/mod_scenes.def, their spawns in src/code/mod_scene_entrances.inc.c) where asked;
- the scene and room files of the user's own ROM, as the build extracts them (decomp/extracted/n64-us/baserom/): their
  headers and layers, spawns, entrances, exits, transition actors, rooms, objects and actor lists, and collision;
- the mod's own scenes: their list (src/mod_scenes.def), what a description says (tools/scenes/<name>.py: Scene,
  Room, Spawn, Light, Place) and the C the game reads (a scene file and its rooms' files, in the game's own format,
  on tools/modelkit.py's models and collision).

What's read from the ROM is only ever printed to the user's terminal as numbers (or written outside the repo by the
survey), never copied into the mod's files: only the patch is published.
"""

import math
import re
import struct
from pathlib import Path

BASEROM = "extracted/n64-us/baserom"

CMD_SPAWN_LIST = 0x00
CMD_ACTOR_LIST = 0x01
CMD_COL_HEADER = 0x03
CMD_ROOM_LIST = 0x04
CMD_ENTRANCE_LIST = 0x06
CMD_OBJECT_LIST = 0x0B
CMD_PATH_LIST = 0x0D
CMD_TRANSI_ACTOR_LIST = 0x0E
CMD_EXIT_LIST = 0x13
CMD_END = 0x14
CMD_ALTERNATE_HEADER_LIST = 0x18
# The settings commands kit.py room --header prints (SCENE_CMD_ID_*, include/z64scene.h)
CMD_CS_CAM_LIST = 0x02
CMD_WIND = 0x05
CMD_SPECIAL_FILES = 0x07
CMD_ROOM_BEHAVIOR = 0x08
CMD_ROOM_SHAPE = 0x0A
CMD_LIGHT_SETTINGS = 0x0F
CMD_TIME = 0x10
CMD_SKYBOX = 0x11
CMD_SKYBOX_DISABLES = 0x12
CMD_SOUND = 0x15
CMD_ECHO = 0x16
CMD_CS_SCRIPTS = 0x17
CMD_REGION = 0x19
CMD_MAT_ANIM = 0x1A
CMD_CUTSCENES = 0x1B
CMD_MAP = (0x1C, 0x1E)

HALFDAYBIT_ALL = 0x3FF
CELL = 200.0  # Bins for the collision's polygons

# The game's actors that name an exit of the scene's (play->setupExitList) in their params: how, from the decomp's
# own macros (EN_HOLL_GET_EXIT_LIST_INDEX, DOORWARP1_GET_FF00_3, ...), None for a type that never reads the list (so
# its params' bits there mean something else). check_places.py checks every actor reading setupExitList has a line
EXIT_PARAMS = {
    # Only the scene changer reads it (EN_HOLL_TYPE_SCENE_CHANGER, z_en_holl.c)
    "ACTOR_EN_HOLL": lambda p: (p & 0x7F) if ((p >> 7) & 7) == 4 else None,
    "ACTOR_DOOR_WARP1": lambda p: (p >> 8) & 0xFF,
    "ACTOR_EN_WARP_TAG": lambda p: p & 0x3F,
    # Only the visible scene exit (DOORANA_TYPE_VISIBLE_SCENE_EXIT, z_door_ana.c)
    "ACTOR_DOOR_ANA": lambda p: (p & 0x1F) if (p & 0x300) == 0x300 else None,
    "ACTOR_EN_KGY": lambda p: p & 0x1F,
    # Only their type 1 (the Zora band's members who lead Link out)
    "ACTOR_EN_ZOV": lambda p: ((p & 0xFE00) >> 9) if (p & 0xF) == 1 else None,
    "ACTOR_EN_HS": lambda p: p & 0xF,
    "ACTOR_EN_ZOD": lambda p: ((p & 0xFE00) >> 9) if (p & 0xF) == 1 else None,
    "ACTOR_EN_GE3": lambda p: (p & 0x1F0) >> 4,
    "ACTOR_EN_GE2": lambda p: p & 0x1F,
    "ACTOR_EN_KAIZOKU": lambda p: p & 0x3F,
    "ACTOR_EN_TIME_TAG": lambda p: p & 0x1F,
    "ACTOR_EN_JS": lambda p: (p & 0x3F0) >> 4,
    "ACTOR_EN_BOMJIMB": lambda p: (p >> 8) & 0xFF,
}

# The game's actors that leave the way back (WAY_BACK) leading somewhere else, from the decomp: a grotto writes the
# respawn data the way back reads (Play_SetupRespawnPoint, RESPAWN_MODE_UNK_3, z_door_ana.c), all but its visible
# scene exit kind (DOORANA_TYPE_VISIBLE_SCENE_EXIT, which takes an exit of the scene's list instead); an owl statue's
# save keeps the scene's entrance and no respawn data (isOwlSave, z_message.c), so a file begun there finds none.
# Neither may be in a scene whose way out is the way back (Scene.check, check_scenes.py), nor an actor of the mod's that
# marks a round trip's return (_return_markers, below)
RESPAWN_WRITERS = {
    "ACTOR_DOOR_ANA": lambda p: (p & 0x300) != 0x300,
    "ACTOR_OBJ_WARPSTONE": lambda p: True,
}


def _return_markers():
    """The mod's own actors whose code marks a round trip's return (ModPlace_MarkReturn, mod_place.h: it writes the way
    back's respawn data as a grotto does, so a flashback's sender is never in a scene whose way out is the way back),
    read from their overlays' C: {ACTOR_ id: any params}"""
    found = {}
    actors = Path(__file__).resolve().parent.parent / "src/overlays/actors"
    for ovl in sorted(actors.glob("ovl_*")) if actors.is_dir() else []:
        for c in ovl.glob("*.c"):
            code = re.sub(r"//[^\n]*|/\*.*?\*/", "", c.read_text(errors="replace"), flags=re.S)
            if re.search(r"\bModPlace_MarkReturn\s*\(", code):
                found["ACTOR_" + ovl.name[len("ovl_"):].upper()] = lambda p: True
    return found


RESPAWN_WRITERS.update(_return_markers())
RESPAWN_WRITER_WHY = ("a grotto writes the way back's respawn data (z_door_ana.c), as an actor of the mod's that calls "
                      "ModPlace_MarkReturn does (a flashback's sender), and an owl save keeps none, so exit 0xFFFF "
                      "would lead elsewhere (entrance 0, the Mayor's Residence, from a file begun there); give the "
                      "scene a fixed entrance(SCENE, spawn) way out instead, or use a scene-exit grotto (params 0x300)")


def respawn_writer(actor, params):
    """Whether this actor with these params (an int, or a C expression, counted as matching when it isn't a number)
    leaves the way back leading elsewhere (RESPAWN_WRITERS)"""
    test = RESPAWN_WRITERS.get(actor)
    if test is None:
        return False
    if not isinstance(params, int):
        try:
            params = int(str(params).strip(), 0)
        except ValueError:
            return True
    return test(params & 0xFFFF)

# ---------------------------------------------------------------------------------------------------------------------
# The decomp's tables


def _numbered(path, macro):
    """[(index, [args])] of each `/* 0xNNN */ MACRO(args)` line of a table header"""
    out = []
    for m in re.finditer(rf"^/\*\s*(0x[0-9A-Fa-f]+)\s*\*/\s*({macro}\w*)\(([^)]*)\)", Path(path).read_text(), re.M):
        out.append((int(m.group(1), 16), m.group(2), [a.strip() for a in m.group(3).split(",")]))
    return out


def scenes(decomp, mod=False):
    """{SCENE_*: (id, its file's name)} of every scene the game has (not its unset ids), and with `mod` the mod's own
    after them (src/mod_scenes.def as the decomp has it: no ROM file of theirs)"""
    out = {args[1]: (i, args[0]) for i, macro, args in _numbered(Path(decomp) / "include/tables/scene_table.h",
                                                                  "DEFINE_SCENE") if macro == "DEFINE_SCENE"}
    if mod:
        for i, line in enumerate(mod_scene_lines(Path(decomp) / MOD_SCENES)):
            out[line["scene"]] = (FIRST_MOD_SCENE + i, line["name"])
    return out


def actors(decomp):
    """{ACTOR_*: (id, its name, whether it's an overlay)} of every actor in the table (not its unset slots)"""
    return {args[1]: (i, args[0], macro == "DEFINE_ACTOR")
            for i, macro, args in _numbered(Path(decomp) / "include/tables/actor_table.h", "DEFINE_ACTOR")
            if macro in ("DEFINE_ACTOR", "DEFINE_ACTOR_INTERNAL")}


def actor_names(decomp):
    """Each actor id's ACTOR_* name (a hex number for an unset slot)"""
    by_id = {i: name for name, (i, _, _) in actors(decomp).items()}
    return [by_id.get(i, hex(i)) for i in range(max(by_id) + 1)] if by_id else []


def objects(decomp, mod=False):
    """{OBJECT_* (or GAMEPLAY_*): id} of every object, and with `mod` the mod's own after them (src/mod_objects.def as
    the decomp has it: OBJECT_MOD_*, from FIRST_MOD_OBJECT)"""
    out = {args[-1]: i for i, _, args in _numbered(Path(decomp) / "include/tables/object_table.h", "DEFINE_OBJECT")}
    path = Path(decomp) / MOD_OBJECTS
    if mod and path.exists():
        names = re.findall(r"^DEFINE_MOD_OBJECT\(\s*\w+\s*,\s*(\w+)\s*\)", path.read_text(), re.M)
        out.update({name: FIRST_MOD_OBJECT + i for i, name in enumerate(names)})
    return out


def object_files(decomp):
    """{OBJECT_* (or GAMEPLAY_*): its file's name} of every object with a file (DEFINE_OBJECT(name, ENUM),
    include/tables/object_table.h)"""
    text = (Path(decomp) / "include/tables/object_table.h").read_text()
    return {enum: name for name, enum in re.findall(r"DEFINE_OBJECT\(\s*(\w+)\s*,\s*(\w+)\s*\)", text)}


def object_sizes(decomp, mod=None):
    """{object id: its file's bytes} of the game's objects, from the user's extracted ROM (baserom/<file>; numbers only,
    printed), and with `mod` (the mod's dir) each object of the mod's own at its size budget (tools/check_sizes.py's
    BUDGET line: an upper bound). {} without the ROM"""
    base = baserom(decomp)
    if base is None:
        return {}
    ids = objects(decomp)
    out = {ids[enum]: (base / name).stat().st_size for enum, name in object_files(decomp).items()
           if enum in ids and (base / name).exists()}
    if mod is not None:
        import check_sizes  # noqa: E402 (only here: it reads the mod's budgets)
        for enum, i in objects(decomp, mod=True).items():
            name = "object_mod_" + enum[len("OBJECT_MOD_"):].lower()
            if i >= FIRST_MOD_OBJECT and name in check_sizes.BUDGET:
                out[i] = check_sizes.BUDGET[name]
    return out


def horse_scenes(decomp):
    """The scenes Epona can be ridden in (sHorseValidScenes, src/code/z_horse.c): her object is loaded there by
    whoever rides in, so it takes its share of the object space"""
    text = (Path(decomp) / "src/code/z_horse.c").read_text()
    m = re.search(r"sHorseValidScenes\[\] = \{(.*?)\};", text, re.S)
    return set(re.findall(r"\{\s*(SCENE_\w+)\s*,", m.group(1))) if m else set()


# The solid actors' shared budget (BgCheck_Allocate, z_bgcheck.c): every DynaPolyActor's polygons and vertices
# together, and how many there are (BG_ACTOR_MAX)
DYNA_POLYS, DYNA_VERTS, DYNA_SLOTS = 544, 512, 50
DYNA_CALLS = re.compile(r"\b(DynaPolyActor_LoadMesh|DynaPoly_SetBgActor|CollisionHeader_GetVirtual)\s*\(")


def collision_symbols(decomp):
    """{a <Collision>'s symbol: (its file, its offset)} of the decomp's asset XMLs (assets/xml/**), the files their
    <File Name=...> (an object's or an overlay's, as the extracted ROM names it)"""
    out = {}
    for xml in sorted((Path(decomp) / "assets/xml").rglob("*.xml")):
        text = xml.read_text(errors="replace")
        for m in re.finditer(r"<File\s+Name=\"(\w+)\"(.*?)</File>", text, re.S):
            for c in re.finditer(r"<Collision\s+Name=\"(\w+)\"\s+Offset=\"(0x[0-9A-Fa-f]+)\"", m.group(2)):
                out[c.group(1)] = (m.group(1), int(c.group(2), 16))
    return out


def dyna_headers(decomp):
    """{ACTOR_*: [(file, offset)]}: each actor whose source loads a collision header for itself (DynaPolyActor_LoadMesh,
    DynaPoly_SetBgActor, CollisionHeader_GetVirtual) and the headers its source names (decomp source, not the ROM)"""
    symbols = collision_symbols(decomp)
    by_name = {name: actor for actor, (_, name, overlay) in actors(decomp).items() if overlay}
    out = {}
    for folder in sorted((Path(decomp) / "src/overlays/actors").glob("ovl_*")):
        actor = by_name.get(folder.name[len("ovl_"):])
        text = "".join(f.read_text(errors="replace") for f in sorted(folder.glob("*.c")))
        if actor is None or not DYNA_CALLS.search(text):
            continue
        found = sorted({symbols[w] for w in set(re.findall(r"\b\w+\b", text)) if w in symbols})
        if found:
            out[actor] = found
    return out


def header_counts(base, file, offset, _cache={}):
    """(polygons, vertices) of a collision header in a file of the extracted ROM (numVertices at +0x0C, numPolygons at
    +0x14)"""
    key = (str(base), file)
    if key not in _cache:
        path = Path(base) / file
        _cache[key] = path.read_bytes() if path.exists() else b""
    data = _cache[key]
    if offset + 0x16 > len(data):
        return 0, 0
    return u16(data, offset + 0x14), u16(data, offset + 0x0C)


def dyna_limits(decomp, scene):
    """(polygons, vertices) the scene's solid actors share: 544 and 512, but in a small-memory scene
    (sSmallMemSceneIds: 512 and 512) and one with its own (sCustomDynapolyMem), read from z_bgcheck.c"""
    text = (Path(decomp) / "src/code/z_bgcheck.c").read_text()
    m = re.search(r"sSmallMemSceneIds\[\] = \{(.*?)\};", text, re.S)
    if m and scene in re.findall(r"SCENE_\w+", m.group(1)):
        return 512, 512
    m = re.search(r"sCustomDynapolyMem\[\] = \{(.*?)\n\};", text, re.S)
    for s, _, polys, verts in re.findall(r"\{\s*(SCENE_\w+),\s*(\d+),\s*(\d+),\s*(\d+)\s*\}", m.group(1) if m else ""):
        if s == scene:
            return int(polys), int(verts)
    return DYNA_POLYS, DYNA_VERTS


def dyna_estimate(scene, room, layer, counts):
    """The solid actors a room's list (on `layer`) and the transition actors touching it spawn on its fullest
    half-day: {slots, polys: (low, high), verts: (low, high), half_day}, low and high each actor's smallest and
    largest header (`counts`: {actor id: [(polygons, vertices)]}). An estimate: what the game spawns by itself isn't
    counted, and a listed actor may not attach its collision"""
    info = (scene["rooms"][room].get(layer) or scene["rooms"][room].get(0) or {"actors": []})
    trans = (scene["layers"].get(layer) or scene["layers"][0])["transitions"]
    always = [t["id"] for t in trans if room in t["rooms"] and t["id"] in counts]
    best = None
    for bit in range(10):
        ids = always + [a["id"] for a in info["actors"] if a["half_days"] & (1 << bit) and a["id"] in counts]
        est = {"slots": len(ids), "half_day": bit,
               "polys": (sum(min(c[0] for c in counts[i]) for i in ids), sum(max(c[0] for c in counts[i]) for i in ids)),
               "verts": (sum(min(c[1] for c in counts[i]) for i in ids), sum(max(c[1] for c in counts[i]) for i in ids))}
        if best is None or est["polys"][1] > best["polys"][1]:
            best = est
    return best


# The sub-keeps: the object a scene loads beside gameplay_keep (its SCENE_CMD_SPECIAL_FILES, segment 5), whose data
# some actors' profiles name: such an actor is only where the scene loads its sub-keep
SUB_KEEPS = ("GAMEPLAY_FIELD_KEEP", "GAMEPLAY_DANGEON_KEEP")
OBJECT_SLOTS = 35  # OBJECT_SLOT_MAX (z64object.h): the objects a scene has loaded at once
OBJECT_SLOTS_ASKED = 34  # ModObject_Request refuses a slot from here (z_mod_boss_room.c)


def object_space(sizes, space, keep, objects, horse, ids):
    """How a room's objects fill its scene's object space (Object_InitContext, then the room's list): gameplay_keep,
    the scene's sub-keep (`keep`, 0 for none), Link's object (object_link_child) and each object of the room's list,
    each 16-aligned, and Epona's (object_horse_link_child) where she can be ridden (`horse`) and the list lacks her.
    {space, used, free, slots} (slots of OBJECT_SLOTS). `ids` is objects() (the table's names), `sizes`
    object_sizes(). The same as the game's own count in the scenes the play test measured"""
    def a16(n):
        return (n + 15) & ~15

    fixed = [ids["GAMEPLAY_KEEP"], ids["OBJECT_LINK_CHILD"]] + ([keep] if keep else [])
    horse_id = ids["OBJECT_HORSE_LINK_CHILD"]
    loaded = fixed + list(objects) + ([horse_id] if horse and horse_id not in objects else [])
    used = sum(a16(sizes.get(o, 0)) for o in loaded)
    return {"space": space, "used": used, "free": space - used, "slots": len(loaded)}


def profile_field(decomp, actor, index):
    """A field of an actor's profile (its ActorProfile's, from 0: 1 its category, 3 its object), read from its source,
    or None"""
    entry = actors(decomp).get(actor)
    if entry is None:
        return None
    _, name, overlay = entry
    where = [Path(decomp) / "src/overlays/actors" / f"ovl_{name}"] if overlay else []
    where.append(Path(decomp) / "src")
    for d in where:
        for f in sorted(d.rglob("*.c")) if d.is_dir() else []:
            text = f.read_text(errors="replace")
            m = re.search(rf"ActorProfile {re.escape(name)}_Profile = \{{(.*?)\}};", text, re.S)
            if m:
                # Its comments out first (a template's profile says why its object is the one it is)
                body = re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S))
                fields = [x.strip() for x in body.split(",")]
                return fields[index] if len(fields) > index else None
    return None


def profile_object(decomp, actor):
    """The object an actor's profile names (its ActorProfile's fourth field), read from its source, or None"""
    return profile_field(decomp, actor, 3)


def enum_names(path, prefix):
    """{value: name} of an enum's lines numbered in comments (/* 0x01 */ CAM_SET_NORMAL0,) whose names start with
    `prefix`, from a decomp header"""
    text = Path(path).read_text(errors="replace")
    return {int(m.group(1), 0): m.group(2)
            for m in re.finditer(rf"/\*\s*(0x[0-9A-Fa-f]+|\d+)\s*\*/\s*({prefix}\w*)", text)}


def sequence_names(decomp):
    """{sequence id: NA_BGM_* name} in the sequence table's order (include/tables/sequence_table.h, then the mod's
    songs, src/mod_sequence_table.h, which it includes at its end: read from the mod, where tools/kit.py new-seq writes
    them)"""
    text = (Path(decomp) / "include/tables/sequence_table.h").read_text()
    text += (Path(__file__).resolve().parent.parent / "src/mod_sequence_table.h").read_text()
    names = re.findall(r"^DEFINE_SEQUENCE(?:_PTR)?\s*\(\s*\w+\s*,\s*(\w+)", text, re.M)
    out = dict(enumerate(names))
    out[0x7F] = "NA_BGM_NO_MUSIC"
    return out


def scene_variants(decomp):
    """{variant: original} of the scenes the game takes for another (Play_GetOriginalSceneId, src/code/z_play.c: the
    inverted Stone Tower Temple, the spring villages...), what a line with MODCOND_VARIANTS holds in too. Raises
    when the function reads as none, so the parser can't rot unseen"""
    text = (Path(decomp) / "src/code/z_play.c").read_text()
    m = re.search(r"s16 Play_GetOriginalSceneId\(s16 sceneId\) \{(.*?)\n\}", text, re.S)
    pairs = dict(re.findall(r"sceneId == (SCENE_\w+)\) \{\s*return (SCENE_\w+);", m.group(1))) if m else {}
    if not pairs:
        raise ValueError("can't read Play_GetOriginalSceneId's variants (src/code/z_play.c)")
    return pairs


def variants_of(decomp, scene):
    """Every scene with the same original as `scene` (scene_variants), `scene` itself first"""
    pairs = scene_variants(decomp)
    original = pairs.get(scene, scene)
    return [scene] + sorted(s for s in set(pairs) | {original} if s != scene and pairs.get(s, s) == original)


def entrance_scenes(decomp):
    """{ENTR_SCENE_* name without its prefix: its value}, the scenes an ENTRANCE(scene, spawn) names, the mod's own
    after the game's (src/mod_scenes.def)"""
    text = (Path(decomp) / "include/z64scene.h").read_text()
    out = {m.group(2): int(m.group(1), 16)
           for m in re.finditer(r"/\*\s*(0x[0-9A-Fa-f]+)\s*\*/\s*ENTR_SCENE_(\w+),", text)
           if m.group(2) != "MAX"}
    for i, line in enumerate(mod_scene_lines(Path(decomp) / MOD_SCENES)):
        out[line["entrance"][len("ENTR_SCENE_"):]] = FIRST_MOD_ENTRANCE_SCENE + i
    return out


def _entrance_arrays(text):
    """{an entrance table's name: how many spawns it lists} of a C file's `static EntranceTableEntry* x[] = {...}`"""
    return {m.group(1): len([x for x in m.group(2).split(",") if x.strip()])
            for m in re.finditer(r"static EntranceTableEntry\* (\w+)\[\] = \{(.*?)\};", text, re.S)}


def entrance_spawns(decomp):
    """{entrance scene value: (its scene file's name, how many spawns it has)} from src/code/z_scene_table.c, and the
    mod's own scenes' from src/code/mod_scene_entrances.inc.c (tools/gen_scenes.py's)"""
    text = (Path(decomp) / "src/code/z_scene_table.c").read_text()
    arrays = _entrance_arrays(text)
    out = {}
    for m in re.finditer(r"/\*\s*(0x[0-9A-Fa-f]+)\s*\*/\s*SCENE_ENTRANCE\((\w+), \"(\w+)\"\)", text):
        out[int(m.group(1), 16)] = (m.group(3), arrays.get(m.group(2), 0))
    inc = Path(decomp) / MOD_SCENE_ENTRANCES
    arrays = _entrance_arrays(inc.read_text()) if inc.exists() else {}
    for i, line in enumerate(mod_scene_lines(Path(decomp) / MOD_SCENES)):
        out[FIRST_MOD_ENTRANCE_SCENE + i] = (line["name"], arrays.get(line["name"] + "EntranceTable", 0))
    return out


# ---------------------------------------------------------------------------------------------------------------------
# The ROM's scene and room files


def baserom(decomp):
    """The extracted ROM's files, or None when the user's ROM isn't extracted"""
    base = Path(decomp) / BASEROM
    return base if base.is_dir() else None


def u16(d, o):
    return struct.unpack_from(">H", d, o)[0]


def s16(d, o):
    return struct.unpack_from(">h", d, o)[0]


def u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


def seg_off(addr, seg):
    return (addr & 0x00FFFFFF) if (addr >> 24) == seg else None


def commands(data, off):
    cmds = []
    while off + 8 <= len(data):
        code, data1 = data[off], data[off + 1]
        data2 = u32(data, off + 4)
        cmds.append((code, data1, data2))
        if code == CMD_END:
            break
        off += 8
        if len(cmds) > 64:
            break
    return cmds


def headers(data, seg):
    """The base header and every alternate one (scene setups), as (layer, offset)"""
    out = [(0, 0)]
    for code, _, data2 in commands(data, 0):
        if code == CMD_ALTERNATE_HEADER_LIST:
            list_off = seg_off(data2, seg)
            if list_off is None:
                continue
            for i in range(32):
                if list_off + 4 * i + 4 > len(data):
                    break
                addr = u32(data, list_off + 4 * i)
                if addr == 0:
                    continue
                off = seg_off(addr, seg)
                if off is None or off >= len(data):
                    break
                out.append((i + 1, off))
    return out


def actor_entries(data, off, count):
    """(id, x, y, z, rot y in degrees, params) of each entry of an actor list"""
    out = []
    for i in range(count):
        o = off + 16 * i
        if o + 16 > len(data):
            break
        out.append((u16(data, o) & 0x1FFF, s16(data, o + 2), s16(data, o + 4), s16(data, o + 6), s16(data, o + 10),
                    u16(data, o + 14)))
    return out


def spawn_rot(raw, kept):
    """A rotation of an actor list's entry as the actor sees it (Actor_SpawnEntry): its 9 bits, kept as they are (less
    360 over 180) when its id's flag says so, else degrees made a binary angle"""
    v = (raw >> 7) & 0x1FF
    if kept:
        return v - 360 if v > 180 else v
    b = int(v * 0x8000 / 180) & 0xFFFF
    return b - 0x10000 if b & 0x8000 else b


def actor_entries_full(data, off, count):
    """Each entry of an actor list as a dict: its id, place, rotation (in degrees, or binary angles where its id's flag
    says so), params and half-days, as the game reads them (Actor_SpawnEntry, Actor_SpawnSetupActors)"""
    out = []
    for i in range(count):
        o = off + 16 * i
        if o + 16 > len(data):
            break
        raw_id = u16(data, o)
        rx, ry, rz = s16(data, o + 8), s16(data, o + 10), s16(data, o + 12)
        half = ((rx & 7) << 7) | (rz & 0x7F)
        raw = tuple(bool(raw_id & flag) for flag in (0x4000, 0x8000, 0x2000))
        out.append({"index": i, "id": raw_id & 0x1FFF, "pos": (s16(data, o + 2), s16(data, o + 4), s16(data, o + 6)),
                    "rot": tuple((r >> 7) & 0x1FF for r in (rx, ry, rz)), "raw_rot": raw,
                    "spawn_rot": tuple(spawn_rot(r, flag) for r, flag in zip((rx, ry, rz), raw)),
                    "cs": ry & 0x7F, "params": u16(data, o + 14), "half_days": half or HALFDAYBIT_ALL})
    return out


# A collision polygon's surface type, its two words as the game reads them (the SurfaceType_* accessors,
# z_bgcheck.c:4183-4360): word 0's camera (an index into the scene's camera list), exit, floor type, wall type, floor property, soft and horse-blocked bits; word 1's
# material, floor effect, hookshot bit, conveyor speed and direction, and wall damage bit
SURFACE_FIELDS = ("camera", "exit", "floor_type", "wall_type", "floor_prop", "soft", "horse_blocked", "material", "floor_effect",
                  "hookshot", "conveyor_speed", "conveyor_dir", "wall_damage")
# The surfaces' materials, by number (SurfaceMaterial, include/z64bgcheck.h)
MATERIALS = ("DIRT", "SAND", "STONE", "DIRT_SHALLOW", "WATER_SHALLOW", "WATER_DEEP", "TALL_GRASS", "LAVA", "GRASS",
             "BRIDGE", "WOOD", "DIRT_SOFT", "ICE", "CARPET", "SNOW")
WATERBOX_ROOM_ALL = 0x3F  # A water box on in every room (WATERBOX_ROOM_ALL, z64bgcheck.h)
POLY_IGNORE_ENTITY = 2  # A polygon's vertex A flag the entities' raycasts skip (COLPOLY_IGNORE_ENTITY)
POLY_FLOOR_CONVEYOR = 1  # Its vertex B flag (COLPOLY_IS_FLOOR_CONVEYOR)
VOID_FLOORS = (5, 12, 13)  # The floor properties that void Link out (ModBoss_ClassifyGround's)
BGCHECK_OVERLAP = 50  # How far past its box the scene's collision is still asked (BGCHECK_SUBDIV_OVERLAP)
# The ground's kinds and flags, as the boss kit's (ModBossGroundKind and MODBOSS_GROUND_*, src/mod_boss_terrain.h):
# never MOVING here, the scene's own collision having no actor's platform
GROUND_KINDS = ("none", "land", "shallow", "deep", "void", "void-touch")
GROUND_FLAGS = ("HURTS", "ICE", "SINKS", "STEEP", "CONVEYOR", "EXIT")


def surface_fields(s0, s1):
    """{field: number} of a surface type's two words (SURFACE_FIELDS)"""
    return {"camera": s0 & 0xFF, "exit": (s0 >> 8) & 0x1F, "floor_type": (s0 >> 13) & 0x1F, "wall_type": (s0 >> 21) & 0x1F,
            "floor_prop": (s0 >> 26) & 0xF, "soft": (s0 >> 30) & 1, "horse_blocked": (s0 >> 31) & 1,
            "material": s1 & 0xF, "floor_effect": (s1 >> 4) & 3, "hookshot": (s1 >> 17) & 1,
            "conveyor_speed": (s1 >> 18) & 7, "conveyor_dir": (s1 >> 21) & 0x3F, "wall_damage": (s1 >> 27) & 1}


def ground_safe(g):
    """Whether a ground_at floor is one to stand a fight on: ModBoss_IsSafeGround's rule (z_mod_boss_terrain.c)"""
    return (g["kind"] in ("land", "shallow") and not {"HURTS", "STEEP", "EXIT"} & set(g["flags"])
            and g["poly"]["floor_type"] not in (7, 12))


class Collision:
    def __init__(self, data, off):
        if data is None:
            # Made by from_polys
            return
        self.min = (s16(data, off), s16(data, off + 2), s16(data, off + 4))
        self.max = (s16(data, off + 6), s16(data, off + 8), s16(data, off + 10))
        nv = u16(data, off + 0x0C)
        vo = seg_off(u32(data, off + 0x10), 2)
        npoly = u16(data, off + 0x14)
        po = seg_off(u32(data, off + 0x18), 2)
        so = seg_off(u32(data, off + 0x1C), 2)
        nw = u16(data, off + 0x24)
        wo = seg_off(u32(data, off + 0x28), 2)
        self.vtx = [(s16(data, vo + 6 * i), s16(data, vo + 6 * i + 2), s16(data, vo + 6 * i + 4)) for i in range(nv)]
        self.polys = []
        for i in range(npoly):
            o = po + 16 * i
            stype = u16(data, o)
            va, vb = u16(data, o + 2), u16(data, o + 4)
            a, b, c = va & 0x1FFF, vb & 0x1FFF, u16(data, o + 6) & 0x1FFF
            n = (s16(data, o + 8) / 32767.0, s16(data, o + 10) / 32767.0, s16(data, o + 12) / 32767.0)
            dist = s16(data, o + 14)
            s0 = u32(data, so + 8 * stype) if so is not None else 0
            s1 = u32(data, so + 8 * stype + 4) if so is not None else 0
            self.polys.append({
                "index": i, "type": stype,
                "v": (self.vtx[a], self.vtx[b], self.vtx[c]), "n": n, "d": dist,
                "flags": va >> 13, "flags_b": vb >> 13, **surface_fields(s0, s1),
            })
        self.water = []
        for i in range(nw if wo is not None else 0):
            o = wo + 16 * i
            props = u32(data, o + 12)
            self.water.append({"index": i, "x": s16(data, o), "y": s16(data, o + 2), "z": s16(data, o + 4),
                               "xlen": s16(data, o + 6), "zlen": s16(data, o + 8), "props": props,
                               "room": (props >> 13) & 0x3F, "disabled": (props >> 19) & 1})
        # The scene's camera list (bgCamList): as long as the polygons' surfaces ask of it (the list has no length),
        # each entry's setting (CAM_SET_*)
        co = seg_off(u32(data, off + 0x20), 2)
        used = [u32(data, so + 8 * p["type"]) & 0xFF for p in self.polys] if so is not None else []
        self.cameras = [u16(data, co + 8 * i) for i in range(max(used) + 1 if used else 0)
                        if co is not None and co + 8 * i + 2 <= len(data)]
        self.bin()

    @classmethod
    def from_polys(cls, polys, water=()):
        """A collision made of `polys` (each {"v": three (x, y, z), and optionally "exit", "floor_type"...}: its normal
        and distance worked out as the game's are), for a test of what reads one (tools/test_survey.py)"""
        col = cls(None, None)
        col.polys = []
        for i, p in enumerate(polys):
            (ax, ay, az), (bx, by, bz), (cx, cy, cz) = p["v"]
            ux, uy, uz = bx - ax, by - ay, bz - az
            vx, vy, vz = cx - ax, cy - ay, cz - az
            nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
            length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            nx, ny, nz = nx / length, ny / length, nz / length
            poly = {"index": i, "type": p.get("type", i), "v": tuple(tuple(v) for v in p["v"]), "n": (nx, ny, nz),
                    "d": -(nx * ax + ny * ay + nz * az), "flags": p.get("flags", 0), "flags_b": p.get("flags_b", 0)}
            poly.update({k: p.get(k, 0) for k in SURFACE_FIELDS})
            col.polys.append(poly)
        col.vtx = [v for p in col.polys for v in p["v"]]
        col.min = tuple(min(v[k] for v in col.vtx) for k in range(3))
        col.max = tuple(max(v[k] for v in col.vtx) for k in range(3))
        col.water = [dict({"index": i, "room": WATERBOX_ROOM_ALL, "disabled": 0, "props": 0}, **w)
                     for i, w in enumerate(water)]
        col.cameras = []
        col.bin()
        return col

    def bin(self):
        """The polygons by the cells they cross, floors and walls apart"""
        self.floor_bins = {}
        self.wall_bins = {}
        for p in self.polys:
            xs = [v[0] for v in p["v"]]
            zs = [v[2] for v in p["v"]]
            bins = self.floor_bins if p["n"][1] > 0.5 else (self.wall_bins if abs(p["n"][1]) <= 0.5 else None)
            if bins is None:
                continue
            for cx in range(int(math.floor(min(xs) / CELL)), int(math.floor(max(xs) / CELL)) + 1):
                for cz in range(int(math.floor(min(zs) / CELL)), int(math.floor(max(zs) / CELL)) + 1):
                    bins.setdefault((cx, cz), []).append(p)

    def crossings(self, a, b):
        """Every polygon the segment from `a` to `b` (each (x, y, z)) passes through, as (t, poly) nearest `a` first (t
        from 0 at `a` to 1 at `b`): a wall, floor or ceiling of the static collision between two points (a camera's
        eye and what it looks at, Link's head and the eye)"""
        ax, ay, az = a
        dx, dy, dz = b[0] - ax, b[1] - ay, b[2] - az
        lo = [min(a[k], b[k]) for k in range(3)]
        hi = [max(a[k], b[k]) for k in range(3)]
        out = []
        for p in self.polys:
            v0, v1, v2 = p["v"]
            if any(max(v0[k], v1[k], v2[k]) < lo[k] or min(v0[k], v1[k], v2[k]) > hi[k] for k in range(3)):
                continue
            # Moller-Trumbore
            e1 = (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2])
            e2 = (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])
            px, py, pz = dy * e2[2] - dz * e2[1], dz * e2[0] - dx * e2[2], dx * e2[1] - dy * e2[0]
            det = e1[0] * px + e1[1] * py + e1[2] * pz
            if abs(det) < 1e-9:
                continue
            tx, ty, tz = ax - v0[0], ay - v0[1], az - v0[2]
            u = (tx * px + ty * py + tz * pz) / det
            if u < 0.0 or u > 1.0:
                continue
            qx, qy, qz = ty * e1[2] - tz * e1[1], tz * e1[0] - tx * e1[2], tx * e1[1] - ty * e1[0]
            v = (dx * qx + dy * qy + dz * qz) / det
            if v < 0.0 or u + v > 1.0:
                continue
            t = (e2[0] * qx + e2[1] * qy + e2[2] * qz) / det
            if 0.0 <= t <= 1.0:
                out.append((t, p))
        return sorted(out, key=lambda x: x[0])

    def floors_at(self, x, z):
        """Every floor over (x, z), as (y, poly), top first"""
        out = []
        for p in self.floor_bins.get((int(math.floor(x / CELL)), int(math.floor(z / CELL))), ()):
            (x0, _, z0), (x1, _, z1), (x2, _, z2) = p["v"]
            d0 = (x1 - x0) * (z - z0) - (z1 - z0) * (x - x0)
            d1 = (x2 - x1) * (z - z1) - (z2 - z1) * (x - x1)
            d2 = (x0 - x2) * (z - z2) - (z0 - z2) * (x - x2)
            if (d0 >= 0 and d1 >= 0 and d2 >= 0) or (d0 <= 0 and d1 <= 0 and d2 <= 0):
                nx, ny, nz = p["n"]
                out.append((-(nx * x + nz * z + p["d"]) / ny, p))
        out.sort(key=lambda t: -t[0])
        return out

    def wet(self, x, z, y):
        for w in self.water:
            if w["x"] <= x <= w["x"] + w["xlen"] and w["z"] <= z <= w["z"] + w["zlen"] and w["y"] > y - 5:
                return True
        return False

    def walls_near(self, x, z, radius, y_lo, y_hi):
        """Wall polygons crossing the circle between y_lo and y_hi"""
        seen = set()
        count = 0
        r_cells = int(math.ceil(radius / CELL)) + 1
        cx0, cz0 = int(math.floor(x / CELL)), int(math.floor(z / CELL))
        for cx in range(cx0 - r_cells, cx0 + r_cells + 1):
            for cz in range(cz0 - r_cells, cz0 + r_cells + 1):
                for p in self.wall_bins.get((cx, cz), ()):
                    if id(p) in seen:
                        continue
                    seen.add(id(p))
                    ys = [v[1] for v in p["v"]]
                    if max(ys) < y_lo or min(ys) > y_hi:
                        continue
                    if dist_point_tri_xz(x, z, p["v"]) < radius:
                        count += 1
        return count


    # The queries below are what the game asks, mirrored on the scene's own collision only: no solid actor's platform
    # (never MOVING), and water boxes as the file has them (actors move or turn some off as the game runs). Each names
    # the C it mirrors: change both together (kit.py room --at prints them)

    def in_bounds(self, x, z):
        """Whether (x, z) is inside the box round the collision, as BgCheck_PosInStaticBoundingBox asks (z_bgcheck.c:
        the box BGCHECK_SUBDIV_OVERLAP bigger)"""
        return (self.min[0] - BGCHECK_OVERLAP < x < self.max[0] + BGCHECK_OVERLAP and
                self.min[2] - BGCHECK_OVERLAP < z < self.max[2] + BGCHECK_OVERLAP)

    def water_at(self, x, z, room=None):
        """The water box over (x, z) the game finds (BgCheck_GetWaterSurface, z_bgcheck.c:4384-4401): the first in
        the list, inside it strictly, not turned off, and with `room` given, on in that room (its own or every room's).
        None where there's none. Without `room`, the first of any room's (water_boxes_at lists them all)"""
        for w in self.water:
            if w["disabled"] or (room is not None and w["room"] not in (room, WATERBOX_ROOM_ALL)):
                continue
            if w["x"] < x < w["x"] + w["xlen"] and w["z"] < z < w["z"] + w["zlen"]:
                return w
        return None

    def water_boxes_at(self, x, z):
        """Every water box over (x, z), each room's, in the list's order"""
        return [w for w in self.water if w["x"] < x < w["x"] + w["xlen"] and w["z"] < z < w["z"] + w["zlen"]]

    def ground_at(self, x, z, room=None, wade=30.0):
        """The floors over (x, z), top first, as the boss kit's ground reads each (ModBoss_ClassifyGround,
        src/code/z_mod_boss_terrain.c): {y, poly, water_y, kind, flags, safe}, the kind one of GROUND_KINDS and the
        flags of GROUND_FLAGS. Floors the entities' raycasts skip (COLPOLY_IGNORE_ENTITY) are left out, and one
        height found twice (a point on two triangles' shared edge) is one floor"""
        out = []
        water = self.water_at(x, z, room)
        inside = self.in_bounds(x, z)
        for y, p in self.floors_at(x, z):
            if p["flags"] & POLY_IGNORE_ENTITY or (out and abs(out[-1]["y"] - y) < 0.05):
                continue
            ftype = p["floor_type"]
            flags = []
            if ftype in (2, 3):
                flags.append("HURTS")
            if ftype == 5:
                flags.append("ICE")
            if ftype in (4, 7) or ftype >= 12:
                flags.append("SINKS")
            if p["floor_effect"] == 1 or p["n"][1] < 0.7:
                flags.append("STEEP")
            if p["flags_b"] & POLY_FLOOR_CONVEYOR and p["conveyor_speed"] != 0:
                flags.append("CONVEYOR")
            if p["exit"] != 0:
                flags.append("EXIT")
            water_y = water["y"] if water is not None and water["y"] > y else None
            kind = "land" if water_y is None else "deep" if water_y > y + wade else "shallow"
            if not inside:
                kind = "none"
            if p["floor_prop"] in VOID_FLOORS:
                kind = "void"
            if ftype == 9:
                kind = "void-touch"
            g = {"y": y, "poly": p, "water_y": water_y, "water": water if water_y is not None else None,
                 "kind": kind, "flags": flags}
            g["safe"] = ground_safe(g)
            out.append(g)
        return out

    def ceiling_at(self, x, z, y, reach=2000.0):
        """The lowest face over (x, z) from y + 1 to y + reach, a ceiling or a floor seen from under it (a bridge, the
        storey above), as ModBoss_CeilingAbove's line test finds it (z_mod_boss_terrain.c): (height, poly) or None"""
        best = None
        for p in self.polys:
            ny = p["n"][1]
            if abs(ny) <= 0.5:
                continue
            (x0, _, z0), (x1, _, z1), (x2, _, z2) = p["v"]
            d0 = (x1 - x0) * (z - z0) - (z1 - z0) * (x - x0)
            d1 = (x2 - x1) * (z - z1) - (z2 - z1) * (x - x1)
            d2 = (x0 - x2) * (z - z2) - (z0 - z2) * (x - x2)
            if not ((d0 >= 0 and d1 >= 0 and d2 >= 0) or (d0 <= 0 and d1 <= 0 and d2 <= 0)):
                continue
            h = -(p["n"][0] * x + p["n"][2] * z + p["d"]) / ny
            if y + 1 <= h <= y + reach and (best is None or h < best[0]):
                best = (h, p)
        return best

    def ground(self, x, y, z, up=20.0):
        """(height, poly) of the highest floor at or under y + up at (x, z), the one an actor placed at y stands on
        (the entities' raycast: a floor COLPOLY_IGNORE_ENTITY left out), or None"""
        for fy, p in self.floors_at(x, z):
            if fy <= y + up and not p["flags"] & POLY_IGNORE_ENTITY:
                return fy, p
        return None

    def walls_at(self, x, z, radius, y_lo, y_hi):
        """The walls within `radius` of (x, z) between y_lo and y_hi, by the game's classes (a floor's normal y over
        0.5, a ceiling's under -0.8: z_bgcheck.c, so a face between -0.8 and -0.5 is a wall too, which walls_near's
        bins leave out): [(distance, poly)], nearest first"""
        out = []
        for p in self.polys:
            if not -0.8 <= p["n"][1] <= 0.5:
                continue
            ys = [v[1] for v in p["v"]]
            if max(ys) < y_lo or min(ys) > y_hi:
                continue
            d = dist_point_tri_xz(x, z, p["v"])
            if d < radius:
                out.append((d, p))
        out.sort(key=lambda t: t[0])
        return out


def spot_errors(col, pos, reach=50.0, up=20.0):
    """Why something put at `pos` (a place line's ADD or REPLACE) doesn't stand on the scene's floor: no floor from
    `reach` under it to `up` over it, or the floor is an exit, a void or under water. [] when it's fine. The scene's
    static collision only: what stands on a platform, a view or a flyer is the line's MODPLACE_OFF_GROUND"""
    x, y, z = pos
    g = col.ground(x, y, z, up)
    if g is None or g[0] < y - reach:
        return [f"no floor of the scene's from {reach:g} under it to {up:g} over it"
                + (f" (the nearest under it is at {g[0]:.0f})" if g else "")]
    fy, p = g
    out = []
    if p["exit"]:
        out.append(f"its floor (at {fy:.0f}) is an exit's (exit 0x{p['exit'] - 1:02X})")
    if p["floor_prop"] in VOID_FLOORS:
        out.append(f"its floor (at {fy:.0f}) voids Link out (floor property {p['floor_prop']})")
    if col.wet(x, z, fy):
        out.append(f"its floor (at {fy:.0f}) is under water")
    return out


# How far from an ARRIVE's spot (a place line's: arrive_errors) its floor may be and a wall must not be
ARRIVE_NEAR = 30


def door_floor(col, x, z, y, rise, plain=False):
    """The height of a door's floor at (x, z) within `rise` of y: flat (normal y 0.97 or more), dry, not an exit and
    not a void (with `plain`, of no floor property at all), the first floor at or under y + rise + 20; or None. Shared
    by the trial door's search (kit.py trial_door_spot) and a DOOR line's check (door_errors), so they can't disagree"""
    for fy, p in col.floors_at(x, z):
        if fy > y + rise + 20:
            continue
        ok = (abs(fy - y) <= rise and not p["exit"] and p["n"][1] >= 0.97 and
              (p["floor_prop"] == 0 if plain else p["floor_prop"] not in VOID_FLOORS))
        return fy if ok and not col.wet(x, z, fy) else None
    return None


def floor_at(col, x, z, near_y=None):
    """(height, poly) of the floor at (x, z) something stands on (the top one, or with `near_y` the one nearest it,
    as the boss kit reads them: ground_at), or the reason there's none to stand on: "no floor", "an exit", "a void",
    "water" (new-place --on-floor)"""
    floors = col.ground_at(x, z)
    if not floors:
        return "no floor"
    g = floors[0] if near_y is None else min(floors, key=lambda f: abs(f["y"] - near_y))
    if "EXIT" in g["flags"]:
        return "an exit"
    if g["kind"] in ("void", "void-touch", "none"):
        return "a void"
    if g["kind"] in ("shallow", "deep") or col.wet(x, z, g["y"]):
        return "water"
    return g["y"], g["poly"]


def door_spot(scene, near, avoid=()):
    """(pos, yaw in degrees, how far ahead, how far to the side: + his right) of a door on open, flat ground a few
    steps in front of `near` (a spawn entry of read_scene's, or (x, y, z, yaw in degrees)), facing it, clear of the
    scene's walls, water, exits and every actor, door and spawn of its lists, and of the places `avoid` ((x, z) each:
    what's put there besides); strict first (in sight of it, well clear of walls and actors), then less so. None when
    nothing fits (kit.py's trial door and threshold, and new-place door --near-spawn)"""
    col = scene["collision"]
    if isinstance(near, dict):
        (sx, sy, sz), face_deg = near["pos"], near["rot"][1]
    else:
        sx, sy, sz, face_deg = near
    yaw = math.radians(face_deg)
    ahead = (math.sin(yaw), math.cos(yaw))  # The way Link faces as he comes out
    right = (-math.cos(yaw), math.sin(yaw))  # His right hand (y up: ahead x up)
    taken = [(s["pos"][0], s["pos"][2]) for info in scene["layers"].values() for s in info["spawns"]]
    taken += [(t["pos"][0], t["pos"][2]) for info in scene["layers"].values() for t in info["transitions"]]
    taken += [(a["pos"][0], a["pos"][2]) for room_layers in scene["rooms"] for info in room_layers.values()
              for a in info["actors"]]
    taken = [p for p in taken if math.hypot(p[0] - sx, p[1] - sz) > 1]  # (not Link's own spawn)
    taken += [tuple(p) for p in avoid]

    def ground(x, z, rise):
        """The floor's height at (x, z), within `rise` of Link's, if it's flat, dry, not an exit and of no floor
        property (door_floor, which a DOOR line's check asks too)"""
        return door_floor(col, x, z, sy, rise, plain=True)

    for clear, apart, sight, rise in ((110, 160, True, 40), (80, 110, False, 150)):
        for dist in (240, 280, 200, 320, 360):
            for side in (180, -180, 260, -260, 120, -120):
                x = sx + ahead[0] * dist + right[0] * side
                z = sz + ahead[1] * dist + right[1] * side
                y = ground(x, z, rise)
                if y is None:
                    continue
                face = math.atan2(sx - x, sz - z)  # The door faces where Link comes out
                fx, fz = math.sin(face), math.cos(face)
                # Its footprint and the ground before and behind it (Link opens it from either side) at one height
                spots = [(x + fx * d + fz * w, z + fz * d - fx * w) for d in (-70, 0, 70) for w in (-50, 0, 50)]
                heights = [ground(px, pz, rise) for px, pz in spots]
                if any(h is None or abs(h - y) > 8 for h in heights):
                    continue
                if col.walls_near(x, z, clear, y + 10, y + 140) or \
                        any(math.hypot(px - x, pz - z) < apart for px, pz in taken):
                    continue
                # In sight of where Link comes out: no wall between them
                steps = int(math.hypot(x - sx, z - sz) // 30)
                if sight and any(col.walls_near(sx + (x - sx) * i / steps, sz + (z - sz) * i / steps, 20, sy + 20,
                                                sy + 60) for i in range(1, steps)):
                    continue
                return (round(x), round(y), round(z)), round(math.degrees(face)) % 360, dist, side
    return None


def arrive_errors(scene, pos, room):
    """Why Link landed at `pos` in `room` of a scene (a place line's EXIT with MODPLACE_ARRIVE, read_scene's) can't
    stand there: the room isn't one of the scene's, or no flat, dry floor of no exit and no floor property within 30
    under (or over) it (door_floor's ground, which the trial door's search asks too), or a wall within 30. [] when it's
    fine. The scene's static collision only"""
    if not 0 <= room < len(scene["rooms"]):
        return [f"room {room}: the scene has rooms 0 to {len(scene['rooms']) - 1}"]
    col = scene["collision"]
    if col is None:
        return []
    x, y, z = pos
    out = []
    if door_floor(col, x, z, y, ARRIVE_NEAR, plain=True) is None:
        out.append(f"no flat, dry floor of no exit and no floor property within {ARRIVE_NEAR} of it")
    if col.walls_near(x, z, ARRIVE_NEAR, y + 10, y + 140):
        out.append(f"a wall within {ARRIVE_NEAR} of it")
    return out


def arrive_spot(scene, door):
    """(pos, yaw in degrees) of open, flat ground a few steps in front of a door (x, y, z, yaw in degrees), or behind
    it, facing the door (door_spot's search from the door): where kit.py trial's ARRIVE line lands Link, in sight of its
    door. None when nothing fits"""
    x, y, z, yaw = door
    for face in (yaw, yaw + 180):
        found = door_spot(scene, (x, y, z, face))
        if found is not None and not arrive_errors(scene, found[0], 0):
            return found[0], found[1]
    return None


def picks_object(decomp, actor):
    """Whether an actor whose profile names GAMEPLAY_KEEP picks the object it draws at run time, by its params
    (Object_GetSlot in its overlay's source: it kills itself when that object isn't loaded), so a place line gives it
    that object instead (new-place --object, check_places.py)"""
    entry = actors(decomp).get(actor)
    if entry is None or not entry[2] or profile_object(decomp, actor) != "GAMEPLAY_KEEP":
        return False
    folder = Path(decomp) / "src/overlays/actors" / f"ovl_{entry[1]}"
    return folder.is_dir() and any("Object_GetSlot" in f.read_text(errors="replace") for f in folder.rglob("*.c"))


DOOR_STEPS = (30, 70)  # How far out a door's floor must go on a side: WAY_BACK_OUT (z_mod_place.c) and a step on


def door_errors(col, pos, yaw, others=()):
    """(errors, notes) of a door out of the scene (a DOOR line) at `pos` facing `yaw` degrees: its floor flat, dry,
    not an exit or a void, within 5 of its y, and on at least one side the same floor (within 8) 30 and 70 out along
    its facing (where Link comes back out of it); notes for walls within 40 of it and for `others` ((x, z, what): a
    spawn, a door, an actor) within 100"""
    x, y, z = pos
    fy = door_floor(col, x, z, y, 5)
    if fy is None:
        return [f"no flat, dry floor within 5 of its y {y} that isn't an exit or a void"], []
    a = math.radians(yaw)
    fx, fz = math.sin(a), math.cos(a)
    sides = [s for s in (1, -1) if all(
        door_floor(col, x + s * d * fx, z + s * d * fz, fy, 8) is not None for d in DOOR_STEPS)]
    errors = [] if sides else [f"neither side has its floor {DOOR_STEPS[0]} and {DOOR_STEPS[1]} out along its facing "
                               "(where Link comes back out of it)"]
    notes = []
    if col.walls_near(x, z, 40, fy + 10, fy + 140):
        notes.append("a wall of the scene's within 40 of it (a door goes against a wall: is it the one?)")
    for ox, oz, what in others:
        if math.hypot(ox - x, oz - z) < 100:
            notes.append(f"{what} within 100 of it")
    return errors, notes


def dist_point_seg(px, pz, ax, az, bx, bz):
    dx, dz = bx - ax, bz - az
    l2 = dx * dx + dz * dz
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / l2))
    return math.hypot(px - (ax + t * dx), pz - (az + t * dz))


def dist_point_tri_xz(px, pz, v):
    return min(dist_point_seg(px, pz, v[i][0], v[i][2], v[(i + 1) % 3][0], v[(i + 1) % 3][2]) for i in range(3))


def read_scene(base, file):
    """A scene of the ROM: {"layers": {layer: {...}}, "rooms": [{layer: {"actors": [...], "objects": [...]}}],
    "exits": [...]}. Each layer has its spawns, entrances, transition actors and exit list (its offset: the list has no
    length), its sub-keep ("keep": the object of SCENE_CMD_SPECIAL_FILES, 0 for none) and its "settings" (the keep;
    sky: skybox id, sky config, light mode; the light settings' fog near and far; sound: spec, ambience, sequence;
    the actor cutscene list's entries; counts of its cutscene cameras and scripts; whether it has animated materials,
    a region and a map); each room's layer has its "settings" too (type and environment bits, time speed, sky
    disables, echo, wind, shape type). The collision is the base layer's (with its camera list's settings), and
    "exits" are the exits the scene's floors name (their surface types' exit indices, one below the value they store)"""
    data = (Path(base) / file).read_bytes()
    scene = {"layers": {}, "rooms": [], "floor_exits": set(), "data": data, "collision": None}
    num_rooms = 0
    for layer, off in headers(data, 2):
        settings = {"keep": 0, "sky": None, "lights": None, "light_count": 0, "sound": None, "cutscenes": [],
                    "cs_cams": 0, "scripts": 0, "mat_anim": False, "region": False, "map": False}
        info = {"spawns": [], "entrances": [], "transitions": [], "exit_list": None, "keep": 0, "settings": settings}
        for code, data1, data2 in commands(data, off):
            # The settings whose words are numbers, not a segment's address
            if code == CMD_SPECIAL_FILES:
                settings["keep"] = info["keep"] = data2 & 0xFFFF  # The sub-keep object (0: none)
                continue
            if code == CMD_SKYBOX:
                # The skybox's id, its config (the weather byte: Environment_Init's sky config) and the light mode
                settings["sky"] = (data2 >> 24, (data2 >> 16) & 0xFF, (data2 >> 8) & 0xFF)
                continue
            if code == CMD_SOUND:
                settings["sound"] = (data1, (data2 >> 8) & 0xFF, data2 & 0xFF)  # (spec, ambience, sequence)
                continue
            if code == CMD_REGION:
                settings["region"] = True
                continue
            if code in CMD_MAP:
                settings["map"] = True
            elif code == CMD_MAT_ANIM:
                settings["mat_anim"] = True
            elif code == CMD_CS_CAM_LIST:
                settings["cs_cams"] = data1
            elif code == CMD_CS_SCRIPTS:
                settings["scripts"] = data1
            o = seg_off(data2, 2)
            if o is None:
                continue
            if code == CMD_LIGHT_SETTINGS:
                # Each EnvLightSettings (0x16 bytes): its fog's near (the low 10 bits of 0x12) and its far (0x14)
                settings["light_count"] = data1
                settings["lights"] = [(s16(data, o + 0x16 * i + 0x12) & 0x3FF, s16(data, o + 0x16 * i + 0x14))
                                      for i in range(data1) if o + 0x16 * i + 0x16 <= len(data)]
            elif code == CMD_CUTSCENES:
                # Each CutsceneEntry (0x10 bytes, z64cutscene.h), what an actor's cutscene index names
                settings["cutscenes"] = [{"priority": s16(data, c), "length": s16(data, c + 2),
                                          "cs_cam": s16(data, c + 4), "script": s16(data, c + 6),
                                          "additional": s16(data, c + 8), "custom": data[c + 0xB],
                                          "hud": s16(data, c + 0xC)}
                                         for c in (o + 16 * i for i in range(data1)) if c + 16 <= len(data)]
            if code == CMD_SPAWN_LIST:
                info["spawns"] = actor_entries_full(data, o, data1)
            elif code == CMD_ENTRANCE_LIST:
                info["entrance_list"] = o
            elif code == CMD_TRANSI_ACTOR_LIST:
                for i in range(data1):
                    t = o + 16 * i
                    if t + 16 > len(data):
                        break
                    raw = s16(data, t + 4)
                    info["transitions"].append({"index": i, "rooms": (struct.unpack_from(">b", data, t)[0],
                                                                      struct.unpack_from(">b", data, t + 2)[0]),
                                                "id": abs(raw) & 0x1FFF,
                                                "pos": (s16(data, t + 6), s16(data, t + 8), s16(data, t + 10)),
                                                "rot": (u16(data, t + 12) >> 7) & 0x1FF,
                                                "params": u16(data, t + 14)})
            elif code == CMD_EXIT_LIST:
                info["exit_list"] = o
            elif code == CMD_PATH_LIST:
                info["paths"] = path_list(data, o)
            elif code == CMD_ROOM_LIST:
                num_rooms = max(num_rooms, data1)
            elif code == CMD_COL_HEADER and layer == 0:
                col = Collision(data, o)
                scene["collision"] = col
                scene["floor_exits"] = {p["exit"] - 1 for p in col.polys if p["exit"]}
        scene["layers"][layer] = info
    for r in range(num_rooms):
        path = Path(base) / f"{file}_room_{r:02}"
        room = {}
        if path.exists():
            rdata = path.read_bytes()
            for layer, off in headers(rdata, 3):
                settings = {"type": None, "environment": None, "time_speed": None, "sky_disables": None,
                            "echo": None, "wind": None, "shape": None}
                info = {"actors": [], "objects": [], "settings": settings}
                for code, data1, data2 in commands(rdata, off):
                    if code == CMD_ROOM_BEHAVIOR:
                        settings["type"], settings["environment"] = data1, data2  # (ROOM_TYPE_*, its bits)
                    elif code == CMD_TIME:
                        settings["time_speed"] = (data2 >> 8) & 0xFF
                    elif code == CMD_SKYBOX_DISABLES:
                        settings["sky_disables"] = (data2 >> 24, (data2 >> 16) & 0xFF)  # (sky, sun and moon)
                    elif code == CMD_ECHO:
                        settings["echo"] = data2 & 0xFF
                    elif code == CMD_WIND:
                        settings["wind"] = tuple(struct.unpack(">bbbB", struct.pack(">I", data2)))
                    o = seg_off(data2, 3)
                    if o is None:
                        continue
                    if code == CMD_ROOM_SHAPE and o < len(rdata):
                        settings["shape"] = rdata[o]
                    if code == CMD_ACTOR_LIST:
                        info["actors"] = actor_entries_full(rdata, o, data1)
                    elif code == CMD_OBJECT_LIST:
                        info["objects"] = [s16(rdata, o + 2 * i) for i in range(data1) if o + 2 * i + 2 <= len(rdata)]
                room[layer] = info
        scene["rooms"].append(room)
    return scene


def path_list(data, off, seg=2):
    """The paths of a scene's path list (SCENE_CMD_PATH_LIST) at `off`, as far as the file shows them: the list has no
    length, so entries are read while each is a path (a count, its points a segment address in the file) and not past
    where the points of one already read begin (a list never runs into its own points). [{index, count, additional,
    custom, points: [(x, y, z), ...]}], numbers only"""
    out, end = [], len(data)
    for i in range(PATHS_MAX):
        o = off + 8 * i
        if o + 8 > end:
            break
        count, additional, custom = data[o], data[o + 1], s16(data, o + 2)
        p = seg_off(u32(data, o + 4), seg)
        if count == 0 or p is None or p % 2 or p + 6 * count > len(data):
            break
        if p > off:
            end = min(end, p)
        out.append({"index": i, "count": count, "additional": additional, "custom": custom,
                    "points": [(s16(data, p + 6 * k), s16(data, p + 6 * k + 2), s16(data, p + 6 * k + 4))
                               for k in range(count)]})
    return out


def find_entries(scene, ids):
    """(room, layer, entry) of every entry of a ROM scene (read_scene's) whose actor id is in `ids`: its rooms' lists
    on each of their layers, and its layers' transition actors (room None, the entry marked "transition")"""
    for r, rm in enumerate(scene["rooms"]):
        for layer, info in sorted(rm.items()):
            for a in info["actors"]:
                if a["id"] in ids:
                    yield r, layer, a
    for layer, info in sorted(scene["layers"].items()):
        for t in info["transitions"]:
            if t["id"] in ids:
                yield None, layer, dict(t, transition=True)


# The flags of a room's an actor names by its params (or its rotation): read from the actors' own macros in the decomp
# (flag_decoders: an X_GET_..._SWITCH_FLAG(thisx) and its kin), and by hand here for the actors that name theirs
# another way (the decomp's code read: a constant, a field set from its params, a macro of two arguments, a type).
# Each: [(kind, how, fn(P, RX, RY, RZ) -> a flag or a list of them, or None in a type that names none)], or None for
# an actor that names one the table can't read
FLAG_PARAMS_BY_HAND = {
    "ACTOR_BG_DBLUE_ELEVATOR": [("switch", "BG_DBLUE_ELEVATOR_GET_SWITCH_FLAG(thisx, 0 to 2)",
                                 lambda P, RX, RY, RZ: [(P + k) & 0x7F for k in range(3)])],
    "ACTOR_EN_DAI": [("switch", "20, a constant", lambda P, RX, RY, RZ: 20)],
    # Only a locked door (ENDOOR_TYPE_LOCKED): its type var
    "ACTOR_EN_DOOR": [("switch", "ENDOOR_GET_TYPE_VAR, a locked door's",
                       lambda P, RX, RY, RZ: (P & 0x7F) if ((P >> 7) & 7) == 1 else None)],
    "ACTOR_EN_ELFORG": [("switch", "STRAY_FAIRY_GET_FLAG", lambda P, RX, RY, RZ: (P & 0xFE00) >> 9)],
    "ACTOR_EN_LIFT_NUTS": [("switch", "0x40 to 0x42, constants", lambda P, RX, RY, RZ: [0x40, 0x41, 0x42])],
    "ACTOR_EN_OSN": [("switch", "0, a constant", lambda P, RX, RY, RZ: 0)],
    "ACTOR_EN_PM": [("switch", "0 and 1, constants", lambda P, RX, RY, RZ: [0, 1])],
    "ACTOR_EN_RD": [("switch", "EN_RD_GET_FLAGS' low 7 bits", lambda P, RX, RY, RZ: ((P & 0xFF00) >> 8) & 0x7F)],
    # Its params, in the types its own update runs in (not the falling rocks' or Gyorg's)
    "ACTOR_EN_WATER_EFFECT": [("switch", "its params, as its type",
                               lambda P, RX, RY, RZ: None if P in (1, 0x309, 0x30A, 0x30B, 0x30C) else P)],
    "ACTOR_OBJ_BEAN": [("switch", "OBJBEAN_GET_SWITCH_FLAG_1 and _2, offsets 0 and 1",
                        lambda P, RX, RY, RZ: [(P + k) & 0x7F for k in (0, 1)] + [((P >> 7) + k) & 0x7F
                                                                                  for k in (0, 1)])],
    "ACTOR_OBJ_DOWSING": [("switch", "DOWSING_GET_FLAG, a switch's", lambda P, RX, RY, RZ: (P & 0x7F)
                           if (P >> 7) == 3 else None),
                          ("chest", "DOWSING_GET_FLAG, a chest's", lambda P, RX, RY, RZ: (P & 0x7F)
                           if (P >> 7) == 2 else None),
                          ("collectible", "DOWSING_GET_FLAG, a collectible's", lambda P, RX, RY, RZ: (P & 0x7F)
                           if (P >> 7) == 1 else None)],
    "ACTOR_OBJ_TAKARAYA_WALL": [("switch", "TAKARAYA_WALL_GET_SWTICH_FLAG, its rot z",
                                 lambda P, RX, RY, RZ: RZ)],
    # The mod's own solid pieces: their line's params (MODSOLID_PARAMS), which check_places reads
    "ACTOR_OBJ_MOD_SOLID": None,
    # What they drop: its collectible flag
    "ACTOR_EN_ITEM00": [("collectible", "ENITEM00_GET_7F00", lambda P, RX, RY, RZ: (P & 0x7F00) >> 8)],
    "ACTOR_OBJ_TSUBO": [("collectible", "OBJ_TSUBO_PFE00, its drop's", lambda P, RX, RY, RZ: (P >> 9) & 0x7F)],
}
FLAG_KINDS = ("switch", "chest", "collectible")
FLAG_MAX = 0x7F  # A room's switch flags are 0x00 to 0x7F (0x7F is often "none": counted as used, the safe side)
# Their lifetimes (z_actor.c, z_play.c): kept for the cycle, for the visit, cleared with the room
SWITCH_RANGES = (("cycle", 0x00, 0x3F), ("visit", 0x40, 0x5F), ("room", 0x60, 0x7F))
CHEST_MAX = 0x1F
_FLAG_MACRO = re.compile(r"^#define (\w+)\((\w+)\)[ \t]+(.+?)\s*(?://.*)?$", re.M)
_FLAG_EXPR = re.compile(r"[PRXYZ0-9a-fA-Fx()&|<>+\-*~ ]+")


def _flag_kind(name):
    """A macro's flag kind by its name, or None (a type, an id, an item, a path...)"""
    if re.search(r"TYPE|_ID\b|ITEM|PATH", name):
        return None
    if "SWITCH" in name or "SWTICH" in name:
        return "switch"
    if "CHEST" in name or "TREASURE" in name:
        return "chest" if "FLAG" in name or "CHEST" in name else None
    if "COLLECTIBLE" in name and "FLAG" in name:
        return "collectible"
    return None


def flag_decoders(decomp):
    """{ACTOR_*: [(kind, macro, fn(P, RX, RY, RZ))]} from the actors' own headers' one-argument macros that name a
    switch, chest or collectible flag (expressions of the params and the home, world or shape rotation only, casts
    dropped), with FLAG_PARAMS_BY_HAND over them; None for an actor known not to be decoded"""
    by_dir = {f"ovl_{name}": actor for actor, (_, name, _) in actors(decomp).items()}
    out = {}
    for header in sorted((Path(decomp) / "src/overlays/actors").glob("*/z_*.h")):
        actor = by_dir.get(header.parent.name)
        if actor is None:
            continue
        for name, arg, expr in _FLAG_MACRO.findall(header.read_text()):
            kind = _flag_kind(name)
            if kind is None:
                continue
            e = re.sub(r"\s+", "", expr)
            e = re.sub(r"\(\s*" + arg + r"\s*\)->|\b" + arg + r"->", "@", e)
            e = e.replace("@params", "P")
            for k, r in (("x", "RX"), ("y", "RY"), ("z", "RZ")):
                e = re.sub(r"@(?:home|world|shape)\.rot\." + k, r, e)
            e = re.sub(r"\((?:s|u)(?:8|16|32)\)", "", e)
            if "@" in e or not _FLAG_EXPR.fullmatch(e):
                continue
            out.setdefault(actor, []).append((kind, name, eval(f"lambda P, RX, RY, RZ: {e}", {"__builtins__": {}})))
    for actor, how in FLAG_PARAMS_BY_HAND.items():
        out[actor] = how
    return out


def _flags_of(fn, P, rot):
    try:
        got = fn(P, *rot)
    except Exception:  # noqa: BLE001 (a decoder that can't read this entry names nothing)
        return []
    got = got if isinstance(got, list) else [got]
    return [f for f in got if f is not None and 0 <= f <= FLAG_MAX]


def flags_used(scene, decoders, names):
    """The flags a ROM scene's actors name, per layer: {layer: {"switch": {flag: [(actor, where)]}, "chest": ...,
    "collectible": ..., "undecoded": {actor: count}}}, from its rooms' lists and its doors between rooms. An actor that
    calls Flags_*Switch and has no decoder is "undecoded"; one with no decoder at all is left out (it names none)"""
    out = {}
    layers = sorted(set(scene["layers"]) | {layer for room in scene["rooms"] for layer in room})

    def add(info, actor_id, params, rot, where):
        name = names[actor_id] if actor_id < len(names) else hex(actor_id)
        if name not in decoders:
            return
        if decoders[name] is None:
            info["undecoded"][name] = info["undecoded"].get(name, 0) + 1
            return
        P = params - 0x10000 if params & 0x8000 else params
        for kind, _, fn in decoders[name]:
            for flag in _flags_of(fn, P, rot):
                info[kind].setdefault(flag, []).append((name, where))

    for layer in layers:
        info = {"switch": {}, "chest": {}, "collectible": {}, "undecoded": {}}
        for r, room in enumerate(scene["rooms"]):
            for a in (room.get(layer) or room.get(0) or {"actors": []})["actors"]:
                add(info, a["id"], a["params"], a.get("spawn_rot", (0, 0, 0)), f"room {r}")
        for t in (scene["layers"].get(layer) or scene["layers"].get(0) or {"transitions": []})["transitions"]:
            add(info, t["id"], t["params"], (0, 0, 0), f"door {t['index']}")
        out[layer] = info
    return out


def switch_callers(decomp):
    """The actors whose code calls Flags_GetSwitch, _SetSwitch or _UnsetSwitch (their overlays' C files)"""
    by_dir = {f"ovl_{name}": actor for actor, (_, name, _) in actors(decomp).items()}
    out = set()
    for c in sorted((Path(decomp) / "src/overlays/actors").glob("*/z_*.c")):
        if c.parent.name in by_dir and re.search(r"\bFlags_(?:Get|Set|Unset)Switch\b", c.read_text()):
            out.add(by_dir[c.parent.name])
    return out


def exits_named(scene, names):
    """Every exit a ROM scene's actors name by their params (EXIT_PARAMS, by type), as (exit, actor, params, where,
    layer): each room's list on each layer ("room r") and each layer's transition actors ("transition i", their
    params' low 10 bits). `names` is actor_names()"""
    out = []
    for r, rm in enumerate(scene["rooms"]):
        for layer, info in sorted(rm.items()):
            for a in info["actors"]:
                name = names[a["id"]] if a["id"] < len(names) else hex(a["id"])
                fn = EXIT_PARAMS.get(name)
                ex = fn(a["params"]) if fn else None
                if ex is not None:
                    out.append((ex, name, a["params"], f"room {r}", layer))
    for layer, info in sorted(scene["layers"].items()):
        for t in info["transitions"]:
            name = names[t["id"]] if t["id"] < len(names) else hex(t["id"])
            fn = EXIT_PARAMS.get(name)
            ex = fn(t["params"] & 0x3FF) if fn else None
            if ex is not None:
                out.append((ex, name, t["params"] & 0x3FF, f"transition {t['index']}", layer))
    return out


def named_exits(scene, names):
    """{exit index: {who names it}} of a ROM scene: its floors' exits and the exits its actors name in their params
    (exits_named), as kit.py room prints them. `names` is actor_names()"""
    named = {}
    for ex, name, _, where, _ in exits_named(scene, names):
        named.setdefault(ex, set()).add(f"{name} in {where}")
    for e in scene["floor_exits"]:
        named.setdefault(e, set()).add("a floor")
    return named


def exit_errors(scene, names, lines, exit_first):
    """The errors of a game scene's DOOR and EXIT lines (`lines`: (where, kind, exit index, layers) each), ROM-free given
    the scene (read_scene's): the scene's exits are copied up to exit_first (MODPLACE_EXIT_FIRST) for the DOORs' own
    above them, so no actor of the scene may name one from there; an EXIT's layers each have an exit list; an EXIT's
    index is one a floor or an actor of the scene names; a new exit's (MODPLACE_EXIT_NEW: a threshold's) one none
    names"""
    out = []
    if not lines:
        return out
    named = exits_named(scene, names)
    for ex, name, params, where, layer in named:
        if ex >= exit_first:
            out.append(f"{lines[0][0]}: {name} (params 0x{params:04X}) in {where}, layer {layer} names exit 0x{ex:X}, "
                       f"from MODPLACE_EXIT_FIRST (0x{exit_first:X}), where the place lines' doors have theirs")
    floors = set(scene["floor_exits"])
    for where, kind, ex, layers in lines:
        if kind == "MODPLACE_EXIT_NEW":
            names_it = sorted({n[1] for n in named if n[0] == ex})
            if ex in floors or names_it:
                out.append(f"{where}: exit 0x{ex:X} is a new exit's (MODPLACE_NEW_EXIT), but the scene's "
                           + ("floors" if ex in floors else "") + (" and " if ex in floors and names_it else "")
                           + (", ".join(names_it) if names_it else "") + " name it already: a redirect has no "
                           "NEW_EXIT")
            continue
        if kind != "MODPLACE_EXIT":
            continue
        for layer in layers:
            if (scene["layers"].get(layer) or scene["layers"][0])["exit_list"] is None:
                out.append(f"{where}: the scene has no exit list on layer {layer}: there's no exit to send")
        if ex not in floors and ex not in {n[0] for n in named}:
            out.append(f"{where}: exit 0x{ex:X} isn't one the scene's floors or actors name (they name "
                       + (", ".join(f"0x{i:02X}" for i in sorted(floors | {n[0] for n in named})) or "none") + ")")
    return out


def room_ways(scene, names):
    """{layer: {room: (transitions, grottos)}} of a ROM scene (read_scene's), the ways out of each room the boss kit's
    seal keeps track of (ModRoom, z_mod_boss_room.c): the layer's transition actors with the room on either side
    (each once, a door with the room on both sides too), and the grotto holes (ACTOR_DOOR_ANA) of the room's own list
    on that layer (layer 0's where the room has no list of its own there, as the game reads it). `names` is
    actor_names()"""
    out = {}
    for layer, info in scene["layers"].items():
        rooms = out.setdefault(layer, {})
        for r, rm in enumerate(scene["rooms"]):
            trans = [t for t in info["transitions"] if r in t["rooms"]]
            actors = (rm.get(layer) or rm.get(0) or {"actors": []})["actors"]
            grottos = [a for a in actors if a["id"] < len(names) and names[a["id"]] == "ACTOR_DOOR_ANA"]
            rooms[r] = (trans, grottos)
    return out


# A way out's kind, as ModBossWay_SetZone classes it (z_mod_boss_room.c): an En_Holl by its type ((params >> 7) & 7:
# EN_HOLL_TYPE_VERTICAL a hole, _VERTICAL_BG_COVER a hole that blacks the screen out as Link drops through, any other
# a hall), any other transition actor a door, and a room's Door_Ana a grotto hole. Kinds only: the zones' sizes stay
# in the C
def way_kind(actor, params):
    if actor == "ACTOR_DOOR_ANA":
        return "grotto"
    if actor != "ACTOR_EN_HOLL":
        return "door"
    kind = (params >> 7) & 7
    return "hole" if kind == 1 else "hole (blacks out)" if kind == 3 else "hall"


def way_side(t, room):
    """A transition's side for a room, as ModBossRoom_Init gives it: 0 with the room on both sides (a doorway out of
    the scene), -1 on its side 0 (local z < 0; a hole's above it), else 1"""
    a, b = t["rooms"]
    return 0 if a == room and b == room else -1 if a == room else 1


def seal_refusals(trans, grottos, names, ways_max):
    """Why a boss's fight can't be sealed in a room with these ways out (room_ways'), or [] when it can: more than
    the seal keeps track of (MODBOSS_ROOM_WAYS), or a hole that blacks the screen out (never held while it has)"""
    out = []
    count = len(trans) + len(grottos)
    if count > ways_max:
        out.append(f"{count} ways out, more than the {ways_max} the seal keeps track of")
    if any(way_kind(names[t["id"]] if t["id"] < len(names) else "", t["params"]) == "hole (blacks out)"
           for t in trans):
        out.append("a hole that blacks the screen out as Link drops through (never held while it has)")
    return out


def exit_types(col):
    """The scene's surface types that carry an exit, as ModRoom_Seal's MOD_SEAL_EXITS counts them (each one it
    clears and gives back): the distinct types of the polygons with an exit"""
    return len({p["type"] for p in col.polys if p["exit"]}) if col is not None else 0


def seal_exits_max(mod):
    """MODBOSS_SEAL_EXITS_MAX of the boss kit's seal (src/mod_boss_room.h): the exit surface types MOD_SEAL_EXITS can
    clear at once, read from the C (not this module's EXITS_MAX, a floor's 5-bit exit index)"""
    text = (Path(mod) / "src/mod_boss_room.h").read_text()
    return int(re.search(r"^#define MODBOSS_SEAL_EXITS_MAX (\d+)", text, re.M).group(1))


def description_exit_types(scene):
    """The surface types of a scene of the mod's (a description's Scene) that carry an exit: each distinct (preset,
    extras) pair of its collision parts with an exit, as modelkit.collision makes one surface type of each"""
    return len({(part[0], tuple(sorted(part[2].items()))) for part in scene.collision_parts()
                if len(part) > 2 and part[2].get("exit")})


def room_ways_max(mod):
    """MODBOSS_ROOM_WAYS, the ways out of a room ModRoom keeps track of (src/mod_boss_room.h), read from the header"""
    return int(re.search(r"#define MODBOSS_ROOM_WAYS (\d+)", (Path(mod) / "src/mod_boss_room.h").read_text()).group(1))


def spawn_of(scene, layer, spawn):
    """(Link's spawn entry, its room) for an entrance's spawn number on a layer, as the game finds them: the layer's
    entrance list ({spawn, room} each) names the spawn list's entry (Play_InitScene, setupEntranceList)"""
    info = scene["layers"].get(layer) or scene["layers"][0]
    o, data = info.get("entrance_list"), scene["data"]
    if o is None or o + 2 * spawn + 2 > len(data):
        return None, None
    index, room = data[o + 2 * spawn], data[o + 2 * spawn + 1]
    return (info["spawns"][index] if index < len(info["spawns"]) else None), room


# The game's grottos (ENTR_SCENE_GROTTOS, z64scene.h), and a grotto hole's (Door_Ana's) table of where its kinds but the
# scene-exit one lead (sEntrances, z_door_ana.c): its index 0 none, 1 to 14 the grottos' spawns 0 to 13
ENTR_GROTTOS = 0x0A
GROTTO_ENTRANCES = 15


def grotto_holes(scene, door_ana):
    """[(room, layer, entry)] of a scene's grotto holes (Door_Ana, actor id `door_ana`) that lead into the game's grottos,
    on every layer of each room, as the hole reads its way (DoorAna_WaitOpen): the scene-exit kind (params 0x300) by
    the layer's exit list (params & 0x1F), the others by its table, at (params >> 12 & 7) - 1 or, under 0, its z
    rotation + 1. A hole the game's own way takes elsewhere (the Deku Playground's) isn't one"""
    out = []
    for r, room in enumerate(scene["rooms"]):
        for layer, info in sorted(room.items()):
            for a in info["actors"]:
                if a["id"] != door_ana:
                    continue
                p = a["params"]
                if p & 0x300 == 0x300:
                    index = p & 0x1F
                    ways = exit_list(scene, layer, index + 1)
                    into = ways[index] >> 9 if index < len(ways) else None
                else:
                    index = ((p >> 12) & 7) - 1
                    index = a["spawn_rot"][2] + 1 if index < 0 else index
                    into = ENTR_GROTTOS if 1 <= index < GROTTO_ENTRANCES else None
                if into == ENTR_GROTTOS:
                    out.append((r, layer, a))
    return out


def exit_list(scene, layer, count):
    """The first `count` entries of a layer's exit list (entrances), as far as the file goes"""
    info = scene["layers"].get(layer) or scene["layers"][0]
    o = info.get("exit_list")
    data = scene["data"]
    if o is None:
        return []
    return [u16(data, o + 2 * i) for i in range(count) if o + 2 * i + 2 <= len(data)]


# ---------------------------------------------------------------------------------------------------------------------
# The mod's own scenes: their list (src/mod_scenes.def), their descriptions (tools/scenes/<name>.py) and the files the
# game reads, written by tools/gen_scenes.py (docs/how-it-works.md, "Scenes of the mod's own")

MOD_OBJECTS = "src/mod_objects.def"
FIRST_MOD_OBJECT = 0x283  # The game's objects end at OBJECT_GI_MASK13, 0x282 (include/tables/object_table.h)
MOD_SCENES = "src/mod_scenes.def"
MOD_SCENE_ENTRANCES = "src/code/mod_scene_entrances.inc.c"
MOD_SCENE_SPEC = "spec/mod_scenes.inc"
MOD_SCENE_REGIONS = "src/mod_scene_regions.h"
MOD_SCENE_NAMES = "src/mod_scene_names.h"
DESCRIPTIONS = "tools/scenes"
FIRST_MOD_SCENE = 0x71  # The game's scenes end at SCENE_ALLEY, 0x70 (include/tables/scene_table.h)
SCENE_FLAGS_MAX = 120  # The scenes the save keeps flags for (permanentSceneFlags, cycleSceneFlags: z64save.h)
FIRST_MOD_ENTRANCE_SCENE = 0x6E  # The game's entrance scenes end at ENTR_SCENE_LAUNDRY_POOL, 0x6D (z64scene.h)
ENTRANCE_SCENES_MAX = 0x80  # An entrance's scene is 7 bits (ENTRANCE, z64scene.h)
MOD_SCENES_END = "// (The end of the list: tools/kit.py new-scene adds new lines above this one)"
WAY_BACK = "0xFFFF"  # An exit back through the door Link came in by (respawn[RESPAWN_MODE_UNK_3], z_player.c)
SPAWNS_MAX = 32  # An entrance's spawn is 5 bits
EXITS_MAX = 31  # A floor's exit is 5 bits, counted from 1 (SurfaceType_GetSceneExitIndex)
ROOMS_MAX = 32  # ROOM_MAX (z64scene.h)
# A scene's polygons: the game's own largest have about 4400 (Great Bay Temple 4357, Snowhead Temple 4208) of the ids' s16,
# and a dungeon of the maker's with every room it can have up to 6000, at under half of what's really short: the nodes
# (collision_nodes) and the vertices (13 bits), both checked on their own
STATIC_POLYS_MAX = 6144
DEF_FIELDS = ("name", "scene", "title", "draw", "restrictions", "cycle")
ROOM_KINDS = ("ROOM_TYPE_NORMAL", "ROOM_TYPE_DUNGEON", "ROOM_TYPE_INDOORS")
# A scene's audio spec (its SCENE_CMD_SOUND_SETTINGS' first number: which reverb its music has, gAudioSpecs' rows 0
# to 9 being one heap). How many of the game's scenes have each: 0: 8, 1: 29, 2: 11, 3: 14, 4: 11, 5: 26, 6: 3
AUDIO_SPEC_OUTDOORS = 1  # (South and East Clock Town, the fields beyond)
AUDIO_SPEC_DUNGEON = 3   # (dungeons and caves: Woodfall Temple, the grottos, Beneath the Well)
AUDIO_SPEC_INDOORS = 5   # (houses, shops)
AUDIO_SPEC_MAX = 6  # 7 adds a reverb, 0xA to 0xC change the notes or mute banks: none a scene of the mod's
# A room's camera when its description names none: the one the game gives its kind (func_800DDFE0, z_camera.c)
ROOM_CAMERAS = {"ROOM_TYPE_NORMAL": "CAM_SET_NORMAL0", "ROOM_TYPE_DUNGEON": "CAM_SET_DUNGEON0",
                "ROOM_TYPE_INDOORS": "CAM_SET_ROOM0"}
DOORS_MAX = 48  # ROOM_TRANSITION_MAX (z64scene.h): the pause map copies the list into an array that long
PATHS_MAX = 64  # A scene's paths the kit reads or writes (a person's MODPATH_SCENE(n), mod_schedule.h, names one)
PATH_POINTS_MAX = 255  # A path's count is a byte (Path, z64path.h)
# The ways between rooms (a scene's transition actors, play->transitionActors): each kind's actor and params
# - door: the game's wooden door, opened with A (En_Door, ENDOOR_TYPE_WHOLE_DAY open on every day: half-day index 7;
#   gameplay_keep's model, GAMEPLAY_FIELD_KEEP's where that's the sub-keep);
# - shutter: a dungeon's sliding door (Door_Shutter, gameplay_keep's in a scene of the mod's), which opens as Link
#   walks up: plain, or barred from the room it faces until that room is cleared ("clear": a fight's door, type 1) or
#   until a switch flag is set (a flag, type 2) (DoorShutter_SetupDoor: from the other room it's always plain);
# - hall: a loading hall's dark plane (En_Holl's default, on every day: half-day index 7), the next room loaded as Link
#   walks into the black: within 150 of its middle the room ahead is loaded and made the current one, past its middle
#   the room he's walking away from is the current one again, and 150 beyond it the change is finished
#   (EnHoll_VisibleIdle, z_en_holl.c:146-217: the room number is the room ahead's only once he's through);
# - opening: an open doorway with no door (En_Holl's transparent kind): the room ahead is loaded 100 units out;
# - hole: a hole in a floor down to a room below (En_Holl's vertical kind): its rooms are (the room above, below);
# - boss: a boss's door (Door_Shutter's boss door, DOORSHUTTER_TYPE_BOSS_DOOR: wider and taller, its model
#   object_bdoor's, OBJECT_BDOOR, which the generator puts at the head of both its rooms' object lists: WAY_OBJECTS),
#   always locked by the boss key (its lock {"key": n}). As the game's, it opens only from the room it faces, with the
#   boss key, which it doesn't take; from the room behind it (the boss's side) it stays shut (DoorShutter_SetupDoor)
# A door's and a hall's half-day tests read play->actorCtx.halfDaysBit, which a room's list command zeroes and only the
# game's pass over a list with an entry gives back: so no room's list is empty (room_actors)
DOOR_KINDS = {
    "door": ("ACTOR_EN_DOOR", 0x0007),
    "shutter": ("ACTOR_DOOR_SHUTTER", 0x0000),
    "hall": ("ACTOR_EN_HOLL", 0x0007),
    "opening": ("ACTOR_EN_HOLL", 0x0100),
    "hole": ("ACTOR_EN_HOLL", 0x0080),
    "boss": ("ACTOR_DOOR_SHUTTER", 0x0000),
}
SHUTTER_CLEAR, SHUTTER_SWITCH = 0x0080, 0x0100  # Door_Shutter's types 1 and 2 (<< 7)
# A way locked by a key (its lock {"key": n}): each kind's type, in its params' bits 7 to 9, the switch flag n (0x00 to
# 0x7F) in its low bits, which the door sets as it's unlocked and which keeps it open from then on. A knob door's is
# En_Door's ENDOOR_TYPE_LOCKED (drawn with its chains and lock), a shutter's Door_Shutter's DOORSHUTTER_TYPE_4, each
# taking one small key as it's opened; a boss door's DOORSHUTTER_TYPE_BOSS_DOOR, opened by the boss key, which it keeps
# (tools/test_scenes.py checks the types against the decomp's enums). The game counts keys by gSaveContext.mapIndex, a
# dungeon index that Map_Init sets only in its temples, boss lairs and three overworld scenes (z_map_exp.c): in a scene
# of the mod's its keys count on the index the game last set (0, Woodfall Temple's, on a new file), so a mod that uses
# them points mapIndex at an index of its own as its scene is entered, as the maker's runtime does (maker_keys)
KEY_LOCKS = {"door": 1 << 7, "shutter": 4 << 7, "boss": 5 << 7}
BOSS_DOOR_OBJECT = "OBJECT_BDOOR"
# The object a way's actor needs that no keep has, by its kind: the boss door's (Door_Shutter kills a door whose object
# isn't loaded; En_Door's and a plain shutter's models are gameplay_keep's in a scene of the mod's, En_Holl has none).
# Each sits at the head of both its rooms' object lists (way_heads): a room change keeps the objects at the head of the
# new room's list that match the old room's and drops the rest from the first that differs (Scene_CommandObjectList,
# z_scene.c), killing every actor whose object went (Actor_KillAllWithMissingObject). A door that goes as its room
# changes never shuts behind Link, and only its shutting finishes the change (Room_FinishRoomChange): the room he came
# from stays loaded, and anything that waits for a settled room (a boss's seal) waits for ever
WAY_OBJECTS = {"boss": BOSS_DOOR_OBJECT}
# A door's and a shutter's doorway, wide and tall: walled in the collision by the generator, as the game's doorways are
# (Link goes through it while he opens the door: Player leaves out walls then), and kept clear of the room's own faces
# (check_scenes.py: the room's walls meet it on the door's plane). Each kind's is its model's size, measured from the
# decomp's gameplay_keep: En_Door's gDoorSkel (its door limb's vertices at the actor's scale, 0.01: 60 by 100,
# centred) and Door_Shutter's gameplay_keep_DL_077990 (at scale 1: 80 by 110). A description cuts it in its rooms'
# walls on the door's plane; the generator then stands those walls WAY_WALL apart (below), as the game's own doors
# stand in thick walls whose faces are 20 to 30 out, and walls the closed doorway on both faces (Door.wall)
# A boss door's is its model's, gBossDoorDL's (object_bdoor's vertices: 120 wide and 160 tall)
DOORWAYS = {"door": (60, 100), "shutter": (80, 110), "boss": (120, 160)}
# A way's with no model (a hall, an opening): the size the template's gaps were before
DOORWAY = (80, 120)
# How far either side of a way between rooms its rooms' floors are looked for
DOOR_SIDE = 40
# Walls back to back: the game pushes Link off a wall within his radius from either side of it (BgCheck_SphVsStaticWall,
# z_bgcheck.c: a polygon with |planeDist| <= radius moves him radius - planeDist along its normal, even from just behind
# it), so two faces on one plane, or nearly, facing opposite ways and overlapping shove him through into the room behind
# (the trial's fight room did, CI's enemy kit step). His push is his wall radius and a frame's run: the largest
# wallCheckRadius of sPlayerAgeProperties (z_player.c: the Fierce Deity's 27; the Goron's 19.5, the Zora's 18, the
# human's and the Deku's 14) and the fastest run's cap (R_RUN_SPEED_LIMIT / 100 of D_801BFE14, z_player_lib.c: the
# Fierce Deity's boots' 1000; the human's 550, the others' 600 or less). tools/check_scenes.py fails two wall
# polygons of a scene's collision that face opposite ways, overlap and stand back to back closer than that
LINK_WALL_RADIUS, LINK_TOP_SPEED = 27.0, 10.0
LINK_PUSH = LINK_WALL_RADIUS + LINK_TOP_SPEED
# So the generator stands a way's two rooms' walls apart on its plane (Scene.stood): every wall face of either room on
# the way's plane moves WAY_WALL / 2 back into its own room along its normal, the doorway walled round between them
# (its sides and top, in the moved faces' colour and surface) and the moved wall's other ends closed where the room's
# own faces don't (a doorway beside it: Scene.way_wall_errors fails one left open), and a door's or a shutter's closed
# doorway (Door.wall)
# is two faces as far apart: a wall WAY_WALL thick, as the game's own doors stand in (their faces 20 to 30 out). A room
# drawn by an imported model is left as it was made (Scene.check refuses its wall on a way's plane). The way stays
# where it is, on the plane: a door still opens from in front of the wall (En_Door offers itself 50 out,
# z_en_door.c:486; the Fierce Deity stands 47 out, the human 34) and a hall's or an opening's planes are its own
WAY_WALL = 40
# The world map's regions (RegionId, include/z64scene.h): the pause map puts Link's face on the region whose row of
# gSceneIdsPerRegion (src/code/z_inventory.c) has the scene he's in, and a scene's SET_REGION_VISITED command marks it
# visited (its clouds cleared from the map); a scene of the mod's is in the row its description names (Scene's region)
REGIONS = ("REGION_GREAT_BAY", "REGION_ZORA_HALL", "REGION_ROMANI_RANCH", "REGION_DEKU_PALACE", "REGION_WOODFALL",
           "REGION_CLOCK_TOWN", "REGION_SNOWHEAD", "REGION_IKANA_GRAVEYARD", "REGION_IKANA_CANYON",
           "REGION_GORON_VILLAGE", "REGION_STONE_TOWER")
# The skybox an outdoor scene draws: the game's one sky (SKYBOX_NORMAL_SKY, its textures the game's own files,
# Skybox_Setup), its clouds and colours through the day by a sky config, the scene's SKYBOX_SETTINGS' third byte (0-10:
# Environment_Init makes it SKYBOX_CONFIG_<n * 3 + the day> for 0-3, its own for 4-10; z_kankyo.c)
SKY_CONFIGS = range(0, 11)
# A light through the day (LIGHT_MODE_TIME) is the game's 20 light settings, read by the time (sTimeBasedLightConfigs,
# z_kankyo.c): light config 0, every scene of the kit's (its water boxes name light index 0, and the trial field read
# lightConfig 0 at every hour and in its pond), blends 0-3 (dawn, day, dusk, night) by the clock, and 12 from 4:00 to
# 6:00 (the night going to dawn), the same on all three days. 4-11 are configs 1 and 2's rows, which only a water box
# naming another light index selects, and 12-19 also the day's offsets of settings 4-7 (func_800F6CEC: setting
# (day + 1) * 4 + n less setting n on days 2 and 3). The kit writes the four times into all 20 (n % 4): harmless, and
# right if a water box ever names another row. 20 is the smallest full layout, not the only one: of the game's LIGHT_MODE_TIME scenes 22 have 20, 7 have 24, 6 have 28, 12 have 29 and 2 have 4
# (tools/kit.py room SCENE_X --header prints a scene's)
DAY_LIGHT_SETTINGS = 20
# The animated materials (play->sceneMaterialAnims, the scene's draw config SCENE_DRAW_CFG_MAT_ANIM): each sets one of
# the segments 8 to 0xD every frame (AnimatedMat_DrawMain: entry n's segment n + 7, the last entry's negative)
MATERIAL_SEGMENTS = 6
MAT_ANIM = "SCENE_DRAW_CFG_MAT_ANIM"
# The textures a scrolling material can have, drawn by tools/texkit.py (32 x 32 intensity, I8, tiling)
SCROLL_TEXTURES = ("water", "lava", "mist")
TEXTURE_SIZE = 32
# A still material's textures (Tiled), drawn by tools/texkit.py (64 x 64 intensity, I4, tiling), kept in the scene's
# file: one copy for every room that draws one
TILED_SIZE = 64
# The game's static collision (BgCheck_Allocate, z_bgcheck.c): its memory, the room it takes for the lookup table, the
# solid actors' polygons, vertices and nodes, and its own context, and what's left is the polygons' nodes, one for each
# polygon in each cell of the scene's 16 x 4 x 16 its box touches (each cell at least 150 units, 50 units overlapping)
COLLISION_MEMORY = 0x23000
SUBDIVISIONS = (16, 4, 16)
SUBDIVISION_MIN = 150
SUBDIVISION_OVERLAP = 50


def split_args(text):
    """A macro's arguments, split at its top-level commas"""
    out, depth, cur = [], 0, ""
    for c in text:
        if c == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
            continue
        depth += (c == "(") - (c == ")")
        cur += c
    if cur.strip():
        out.append(cur.strip())
    return out


def mod_scene_lines(path):
    """[{name, scene, entrance, title, draw, restrictions, cycle, number}] of src/mod_scenes.def's lines, in order
    (none when it isn't there), the entrance scene named after the scene (ENTR_SCENE_MOD_X); raises ValueError on a
    line that isn't DEFINE_MOD_SCENE(...) with its six fields"""
    path = Path(path)
    if not path.exists():
        return []
    out = []
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), path.read_text(), flags=re.S)
    for number, line in enumerate(text.splitlines(), 1):
        line = line.split("//")[0].strip()
        if not line:
            continue
        m = re.fullmatch(r"DEFINE_MOD_SCENE\((.*)\)", line)
        args = split_args(m.group(1)) if m else []
        if len(args) != len(DEF_FIELDS):
            raise ValueError(f"{path.name}:{number}: not DEFINE_MOD_SCENE({', '.join(DEF_FIELDS)})")
        out.append(dict(zip(DEF_FIELDS, args), entrance="ENTR_" + args[1], number=number))
    return out


def entrance(scene, spawn):
    """An exit to one of the game's (or the mod's) entrances: its ENTR_SCENE_* name without the prefix, and a spawn"""
    return f"ENTRANCE({scene}, {spawn})"


def _ints(values, what, count=3):
    values = tuple(values)
    if len(values) != count or not all(isinstance(v, int) for v in values):
        raise ValueError(f"{what} {values!r}: {count} whole numbers")
    return values


class Spawn:
    """Where Link comes in: pos (world units), yaw (degrees, the way he faces), his room, how he comes in (a
    PLAYER_START_MODE_*: E walks in 120 units as through a doorway, F at the speed he came, D 180 units, B stands
    where he is) and whether the scene's title card shows when he comes in by it; and its name (upper case: its
    number's define, MOD_<SCENE>_SPAWN_<NAME> in src/mod_scene_names.h, which the code and the play test name it by,
    never the number)"""

    def __init__(self, pos, yaw=0, room=0, mode="PLAYER_START_MODE_E", title_card=True, name=None):
        self.pos = _ints(pos, "a spawn's pos")
        self.yaw, self.room, self.mode, self.title_card = int(yaw), room, mode, title_card
        self.name = name


class Cutscene:
    """An actor's own cutscene, an entry of the scene's cutscene list after Player's own (PLAYER_CUTSCENES), as the
    game's mini-bosses have theirs (a Dinolfos' entrance and its music, a Wizzrobe's, a Garo Master's): its camera the
    actor's own (csCamId -1: it sets the eye and the look itself, or the camera turns to look at it), no script, and its
    priority, its HUD (0 hidden), how the camera comes back after it (end_cam: 0 at once, 1 smoothly), its letterbox,
    its length (-1: none, it ends when the actor ends it; frames: the game ends it then, for an actor that never ends
    its own: a torch of a group, Obj_Syokudai, whose last one lit sets the group's flag only as its cutscene starts, so
    a group without one never opens anything) and the sound it ends with (chime: the puzzle's solved,
    CS_END_SFX_CORRECT_CHIME). A Place's `cs` is one, or a chain of them (an actor that asks for its cutscene's next, a
    Wizzrobe's second phase: CutsceneManager_GetAdditionalCsId), each the next's additionalCsId. Without one an actor's
    is CS_ID_NONE, and an actor that waits on its own cutscene's camera holds Link for good or drives the main camera
    (docs/adding-things.md, "A new room")"""

    def __init__(self, priority=2000, hud=0, end_cam=1, letterbox=32, length=-1, chime=False):
        self.priority, self.hud, self.end_cam, self.letterbox = priority, hud, end_cam, letterbox
        self.length, self.chime = length, chime

    def errors(self):
        out = []
        if not (isinstance(self.priority, int) and 0 <= self.priority < 0x8000):
            out.append(f"a cutscene's priority {self.priority!r}: 0 to 0x7FFF (lower goes first)")
        if self.end_cam not in (0, 1, 2) or not (isinstance(self.letterbox, int) and 0 <= self.letterbox <= 32):
            out.append(f"a cutscene's end camera {self.end_cam!r} (0 to 2) or letterbox {self.letterbox!r} (0 to 32)")
        if not (isinstance(self.length, int) and (self.length == -1 or 0 < self.length < 0x8000)):
            out.append(f"a cutscene's length {self.length!r}: -1 (none: its actor ends it) or 1 to 0x7FFF frames")
        return out


class Place:
    """An actor in a room's own list: its actor (ACTOR_*), pos (world units), rot (degrees), params (a number, or the
    kit's MODSOLID_PARAMS or MODENEMY_PARAMS: the room's file includes mod_solid.h and mod_enemy.h) and the half-days
    it's there (HALFDAYBIT_* bits; 0 all of them). A place another actor aims at (a shot of it) has a name (upper case):
    src/mod_scene_names.h defines its spot (MOD_<SCENE>_PLACE_<NAME>_X, _Y, _Z and _ROOM), never copied by hand. Its
    cutscene (`cs`): a Cutscene, or a chain of them (a tuple), for an actor that plays one of its own; None, none
    (CS_ID_NONE). With `raw_z`, its z rotation is a plain number (0 to 180), not degrees, for an actor of the game's
    that reads a number there (En_Box its switch flag, ENBOX_GET_SWITCH_FLAG): the entry's id has its 0x2000 bit, as
    the game's own lists write it (Actor_SpawnEntry, z_actor.c). `raw`: every one of its rotations that is ("x", "xz":
    0x4000 for x's, 0x8000 for y's; each -179 to 180)"""

    def __init__(self, actor, pos, rot=(0, 0, 0), params=0, half_days=0, name=None, cs=None, raw_z=False, raw=""):
        self.actor = actor
        self.pos = _ints(pos, f"{actor}'s pos")
        self.rot = _ints(rot, f"{actor}'s rot")
        self.params, self.half_days, self.name = params, half_days, name
        self.cs = (cs,) if isinstance(cs, Cutscene) else tuple(cs or ())
        self.raw = "".join(a for a in "xyz" if a in raw or (a == "z" and raw_z))

    @property
    def raw_z(self):
        return "z" in self.raw


RAW_BITS = {"x": 0x4000, "y": 0x8000, "z": 0x2000}  # An actor entry's id's, for each rotation that's a plain number


def raw_errors(p, where):
    """What's wrong with a place's plain rotations (each -179 to 180: Actor_SpawnEntry reads 9 bits of it)"""
    return [f"{where}: its plain {a} rotation is {p.rot['xyz'.index(a)]}, not -179 to 180"
            for a in getattr(p, "raw", "") if not -180 < p.rot["xyz".index(a)] <= 180]


def entry_actor(p):
    """A place's actor as its entry's id has it: the bits of its plain rotations with it"""
    bits = sum(RAW_BITS[a] for a in getattr(p, "raw", ""))
    return f"(s16)({p.actor} | 0x{bits:04X})" if bits & 0x8000 else f"{p.actor} | 0x{bits:04X}" if bits else p.actor


class Room:
    """A room: its model, [(colour, faces)], drawn with its light baked in (the scene's Light); its collision,
    [(surface preset, faces)] or [(surface preset, faces, {"exit": n, "camera": n, "light": n})] (modelkit.SURFACES and
    SURFACE_EXTRAS: a floor with "exit": 1 takes Link out through the scene's first exit); its actors (Place) and the
    objects they need besides the game's keeps; its kind (ROOM_TYPE_NORMAL; ROOM_TYPE_INDOORS, where Link walks;
    ROOM_TYPE_DUNGEON, where the game spawns the clock itself as the scene starts), its echo, how fast time goes in it
    (3, the game's usual; 0 stops the clock while Link's inside) and its camera (a CAM_SET_*: by default the scene's, or
    its kind's, ROOM_CAMERAS). Each room has a camera of its own, the scene's camera list's entry with its number, which
    its collision's polygons name unless a part says otherwise ({"camera": n}, another room's)"""

    def __init__(self, model, collision, places=(), objects=(), kind="ROOM_TYPE_NORMAL", echo=0, time_speed=3,
                 camera=None):
        self.model, self.collision = list(model), list(collision)
        self.places, self.objects = list(places), list(objects)
        self.kind, self.echo, self.time_speed, self.camera = kind, echo, time_speed, camera


class Door:
    """A way between two rooms, one of the scene's transition actors: its kind (DOOR_KINDS: "door", "shutter", "hall",
    "opening", "hole"), where it stands (the middle of its bottom, world units), the way it faces (yaw, degrees: 0 is
    +z) and its rooms, (the room behind it, the room it faces), as the game's list has them (sides[0] on its local -z,
    sides[1] on its +z; a hole's are (the room above, the room below)). Its lock: None; a shutter's "clear" (barred
    from the room it faces until that room is cleared) or a switch flag (0x00-0x7F, barred from that room until it's
    set); or a door's, a shutter's or a boss door's {"key": n}, locked by a key (KEY_LOCKS: a small key, the boss key
    for a boss door, which always has one) until it's opened with one, switch flag n keeping it open from then on. A
    door's, a shutter's and a boss door's doorway (doorway(): its model's size, DOORWAYS) is walled in the collision by
    the generator on its plane: the room's own walls leave a hole that size for it there and meet it (checked by
    check_scenes.py)"""

    def __init__(self, kind, pos, yaw, rooms, lock=None):
        self.kind = kind
        self.pos = _ints(pos, f"a {kind}'s pos")
        self.yaw, self.lock = int(yaw), lock
        self.rooms = tuple(rooms)

    def facing(self):
        """(x, z) of the way it faces"""
        return math.sin(math.radians(self.yaw)), math.cos(math.radians(self.yaw))

    def params(self):
        """Its params' low 10 bits (the game puts its index in the list above them)"""
        params = DOOR_KINDS[self.kind][1]
        if key_lock(self.lock) is not None and self.kind in KEY_LOCKS:
            return KEY_LOCKS[self.kind] | key_lock(self.lock)
        if self.kind == "shutter" and self.lock == "clear":
            params |= SHUTTER_CLEAR
        elif self.kind == "shutter" and self.lock is not None:
            params |= SHUTTER_SWITCH | self.lock
        return params

    def doorway(self):
        """(wide, tall) of its doorway: its kind's model's (DOORWAYS), DOORWAY for a kind with none"""
        return DOORWAYS.get(self.kind, DOORWAY)

    def turn(self):
        """(sin, cos) of its yaw, worked out once for each yaw it has (the checks turn thousands of points)"""
        if getattr(self, "_turn", (None,))[0] != self.yaw:
            self._turn = (self.yaw, math.sin(math.radians(self.yaw)), math.cos(math.radians(self.yaw)))
        return self._turn[1], self._turn[2]

    def local(self, p):
        """A world point (x, y, z) as (across the doorway, up from its bottom, out along its facing)"""
        x0, y0, z0 = self.pos
        s, c = self.turn()
        dx, dz = p[0] - x0, p[2] - z0
        return dx * c - dz * s, p[1] - y0, dx * s + dz * c

    def world(self, p):
        """A point (across the doorway, up from its bottom, out along its facing) in the world: local()'s inverse"""
        x0, y0, z0 = self.pos
        s, c = self.turn()
        x, y, z = p
        return _whole((x0 + x * c + z * s, y0 + y, z0 - x * s + z * c))

    def wall(self):
        """Its doorway's faces, both ways (the closed door): its doorway wide and tall, turned to face its way, each
        WAY_WALL / 2 out on its own side of the way's plane (never back to back on it: LINK_PUSH)"""
        from modelkit import rect  # noqa: E402

        w, h = self.doorway()
        return [[self.world(p) for p in rect("z", facing * WAY_WALL // 2, (-w // 2, w // 2), (0, h), facing)]
                for facing in (1, -1)]


def key_lock(lock):
    """The switch flag of a lock by a key ({"key": n}, n 0x00 to 0x7F), None for any other lock"""
    if isinstance(lock, dict) and set(lock) == {"key"} and isinstance(lock["key"], int) and \
            not isinstance(lock["key"], bool) and 0 <= lock["key"] <= 0x7F:
        return lock["key"]
    return None


def way_heads(ways):
    """{room: [object, ...]}: what each room's object list starts with for its ways ([(kind, (room, room))]): the
    scene's way objects (WAY_OBJECTS) in one order, the order its ways first name them, a room's head every one of them
    up to the last its own ways need. So a way's object is at the same place in both its rooms' lists, with only the
    same objects before it, and stays loaded through their room change (WAY_OBJECTS); a room of several such ways,
    whatever their kinds, keeps each of them so. A room no such way touches has none"""
    order = list(dict.fromkeys(WAY_OBJECTS[kind] for kind, _ in ways if kind in WAY_OBJECTS))
    last = {}
    for kind, rooms in ways:
        if kind in WAY_OBJECTS:
            for room in rooms:
                last[room] = max(last.get(room, 0), order.index(WAY_OBJECTS[kind]) + 1)
    return {room: order[:n] for room, n in last.items()}


def room_object_list(objects, head):
    """A room's object list as the generator writes it: `head` (way_heads') first, then its own `objects` past it"""
    return list(head) + [o for o in objects if o not in head]


class Water:
    """A water box: its surface's height, its corners (x, z) and (x, z) and its room (-1: every room). It's only
    there to the game (swimming, diving, wading): the model draws its surface"""

    def __init__(self, y, corner0, corner1, room=-1):
        self.y = int(y)
        (x0, z0), (x1, z1) = corner0, corner1
        self.lo, self.hi = (min(x0, x1), min(z0, z1)), (max(x0, x1), max(z0, z1))
        self.room = room


class ScenePath:
    """A path of the scene's own, in its path list (SCENE_CMD_PATH_LIST): its points (x, y, z), world units, in the
    order they're walked. The list is in the description's order: path n is the one a person of the mod's names with
    MODPATH_SCENE(n) for its hours (src/mod_schedule.h), and a game actor's path index. (Not "Path": that's pathlib's
    here, a file's)"""

    def __init__(self, points):
        self.points = [_ints(p, "a path's point") for p in points]


class Light:
    """The scene's light (one EnvLightSettings, under LIGHT_MODE_SETTINGS: the same all day, as indoors): the ambient
    colour, two directional lights (direction, colour), the fog's colour, where it starts (0-1000 of the depth) and the
    far plane. The rooms' models are lit by `sun` (a direction) over `ambient`, baked into their vertices"""

    def __init__(self, ambient=(70, 66, 62), dir1=(73, 73, 73), colour1=(180, 170, 150), dir2=(-73, -73, -73),
                 colour2=(40, 40, 60), fog=(24, 22, 20), fog_near=993, z_far=12800, sun=(0.35, 0.85, 0.4),
                 shadow=0.55):
        self.ambient, self.dir1, self.colour1 = ambient, dir1, colour1
        self.dir2, self.colour2, self.fog = dir2, colour2, fog
        self.fog_near, self.z_far, self.sun, self.shadow = fog_near, z_far, sun, shadow

    def shade(self, colour, normal):
        """A face's colour with the light baked in: `shadow` of it in the dark, all of it facing `sun`"""
        length = math.sqrt(sum(v * v for v in self.sun)) or 1.0
        lit = max(0.0, sum(n * s / length for n, s in zip(normal, self.sun)))
        k = self.shadow + (1.0 - self.shadow) * lit
        return tuple(c * k for c in colour[:3])


# The four times of day of a light through the day: what each is like when a description names none (the mod's own
# colours: a pale dawn, a clear day, an orange dusk, a blue night)
DAY_LIGHTS = {
    "dawn": dict(ambient=(96, 86, 92), colour1=(255, 196, 160), colour2=(60, 50, 80), fog=(190, 150, 140),
                 fog_near=990, z_far=12800),
    "day": dict(ambient=(110, 110, 104), colour1=(255, 250, 230), colour2=(70, 70, 90), fog=(170, 190, 220),
                fog_near=992, z_far=12800),
    "dusk": dict(ambient=(96, 76, 72), colour1=(255, 150, 90), colour2=(70, 50, 70), fog=(200, 110, 80),
                 fog_near=990, z_far=12800),
    "night": dict(ambient=(40, 46, 72), colour1=(70, 80, 130), colour2=(20, 20, 40), fog=(20, 26, 50),
                  fog_near=985, z_far=12800),
}


class DayLight:
    """The scene's light through the day (LIGHT_MODE_TIME), as the game's outdoor scenes have it: a Light each for
    dawn (6-8), day (8-16), dusk (17-19) and night, which the game blends from one to the next by the clock, the sun's
    direction moving with it (so a Light's directions aren't read). The rooms' models are drawn lit by it (the game's
    lights fall on them) rather than with a light baked in. The same four on each of the three days"""

    def __init__(self, dawn=None, day=None, dusk=None, night=None):
        given = {"dawn": dawn, "day": day, "dusk": dusk, "night": night}
        self.times = [given[k] or Light(**DAY_LIGHTS[k]) for k in ("dawn", "day", "dusk", "night")]

    def settings(self):
        """The game's 20 light settings: index n is the time of day n % 4. Config 0 reads 0-3 and 12 by the clock
        (sTimeBasedLightConfigs); the rest are other configs' rows and the day offsets of 4-7 (DAY_LIGHT_SETTINGS)"""
        return [self.times[i % 4] for i in range(DAY_LIGHT_SETTINGS)]


class Scroll:
    """An animated material: a texture that scrolls (water, lava, mist: SCROLL_TEXTURES, tools/texkit.py's), tinted
    `colour` (r, g, b, alpha: below 255 it's drawn see-through, after the room's solid faces), moving `speed` (x, y) a
    frame, in quarter texels (-128 to 127; a texture is 32 texels across), one texture across every `size` world units.
    It stands for a part's colour in a room's model: [(Scroll("water", (90, 140, 200, 160)), faces)]"""

    def __init__(self, texture, colour=(255, 255, 255, 255), speed=(0, 4), size=128):
        self.texture, self.colour, self.speed, self.size = texture, tuple(colour), tuple(speed), int(size)
        if len(self.colour) == 3:
            self.colour += (255,)

    def key(self):
        return ("scroll", self.texture, self.colour, self.speed, self.size)

    def alpha(self):
        return self.colour[3]

    def errors(self):
        out = []
        if self.texture not in SCROLL_TEXTURES:
            out.append(f"a Scroll's texture is {self.texture!r}, not one of {', '.join(SCROLL_TEXTURES)}")
        if len(self.colour) != 4 or not all(isinstance(c, int) and 0 <= c <= 255 for c in self.colour):
            out.append(f"a Scroll's colour {self.colour!r} isn't (r, g, b[, alpha]) of 0-255")
        if len(self.speed) != 2 or not all(isinstance(s, int) and -128 <= s <= 127 for s in self.speed):
            out.append(f"a Scroll's speed {self.speed!r} isn't (x, y) of -128 to 127")
        if not 8 <= self.size <= 2048:
            out.append(f"a Scroll's size {self.size} isn't 8 to 2048 world units")
        return out


class Pulse:
    """An animated material: a colour that goes from one to the next of `colours` ((r, g, b[, alpha]) each) and back
    to the first, the whole round in `frames` (20 a second), on untextured faces (a glow, embers, a crystal's light).
    It stands for a part's colour in a room's model: [(Pulse([(255, 80, 0), (255, 180, 40)]), faces)]"""

    def __init__(self, colours, frames=60):
        self.colours = [tuple(c) + ((255,) if len(c) == 3 else ()) for c in colours]
        self.frames = int(frames)

    def key(self):
        return ("pulse", tuple(self.colours), self.frames)

    def alpha(self):
        return min(c[3] for c in self.colours) if self.colours else 255

    def keyframes(self):
        """The frames the colours are at, the first again at the end"""
        n = len(self.colours)
        return [round(self.frames * i / n) for i in range(n + 1)]

    def errors(self):
        out = []
        if not 2 <= len(self.colours) <= 16:
            out.append(f"a Pulse has {len(self.colours)} colours: two to 16")
        for c in self.colours:
            if len(c) != 4 or not all(isinstance(v, int) and 0 <= v <= 255 for v in c):
                out.append(f"a Pulse's colour {c!r} isn't (r, g, b[, alpha]) of 0-255")
        if not len(self.colours) <= self.frames <= 0xFFFF:
            out.append(f"a Pulse's {self.frames} frames: at least one a colour, at most 65535")
        return out


class Tiled:
    """A still material: one of tools/texkit.py's textures (TILED_TEXTURES: "rock", "strata", "roots", "sinew", "bone",
    "mire", "masonry", "glyphs", "tiles", "planks", "grass", "bricks", "cobbles", "hexes", "mosaic", "knots", "plates",
    "scales", "crystal", "bark", "ivy", "weave", "sand", "snow") laid flat on its faces from the side each faces most (modelkit.planar_uv: a wall's
    texture upright on it), one texture across every `size` world units, under the part's colour (r, g, b), lit as
    the scene's other faces are (its light baked in, or the game's lights). The faces are brightened by the texture's mean (texkit.tiled_mean), so
    the part keeps its colour on average and only the texture's marks are darker. Not animated: it takes no segment and
    isn't one of the six animated materials, and its texture is in the scene's file, once for every room that draws
    it. It stands for a part's colour in a room's model: [(Tiled("rock", (66, 60, 76)), faces)]"""

    def __init__(self, texture, colour, size=192):
        self.texture, self.colour, self.size = texture, tuple(colour), int(size)

    def key(self):
        return ("tiled", self.texture, self.colour, self.size)

    def errors(self):
        from texkit import TILED_TEXTURES  # noqa: E402

        out = []
        if self.texture not in TILED_TEXTURES:
            out.append(f"a Tiled's texture is {self.texture!r}, not one of {', '.join(TILED_TEXTURES)}")
        if len(self.colour) != 3 or not all(isinstance(c, int) and 0 <= c <= 255 for c in self.colour):
            out.append(f"a Tiled's colour {self.colour!r} isn't (r, g, b) of 0-255 (a still material is opaque)")
        if not 8 <= self.size <= 2048:
            out.append(f"a Tiled's size {self.size} isn't 8 to 2048 world units")
        return out


class Filled(Tiled):
    """A still material whose texture is another game's, filled in from the player's own ROM of it: `name` (a C name) is
    the scene's hole for it, `size8` bytes of zeros in the scene's file, whose last `commands` commands load the texture
    once the fill has written it all. A hole of zeros is commands that do nothing, so until then its faces have the
    texture loaded before it, `texture` (one of texkit's, as Tiled's), in the primitive's colour `mean`. Its faces are
    white under the scene's light: what's loaded says their colour. `whole`: how many textures across its pattern comes
    round again in (one that's mirrored, or taller than it's wide). (makerkit/game_textures.py makes the hole's program;
    a scene of the mod's own takes another game's textures through a piece instead)"""

    def __init__(self, name, texture, mean, size8, commands, size=192, whole=2):
        super().__init__(texture, (255, 255, 255), size)
        self.name, self.mean, self.size8, self.commands = name, tuple(mean), size8, commands
        self.whole = whole

    def key(self):
        return ("filled", self.name, self.size)


MATERIAL_KINDS = (Scroll, Pulse)


class Scene:
    """A scene of the mod's own (tools/scenes/<name>.py's scene()): its rooms, Link's spawns, its exits (WAY_BACK, back
    through the door he came in by, or entrance(SCENE, spawn)), its light (a Light, the same all day; or a DayLight,
    through the day, which an outdoor scene has unless it names one), its music and ambience (NA_BGM_*, AMBIENCE_ID_*),
    its rooms' camera when a room names none (a CAM_SET_*; None: each room's kind's), its sub-keep (OBJECT_INVALID, or
    GAMEPLAY_FIELD_KEEP / GAMEPLAY_DANGEON_KEEP for the game's actors that need theirs: GAMEPLAY_FIELD_KEEP outdoors
    unless it names one), the ways between its rooms (Door: doors, shutters, halls) and its water (Water); whether it's
    outdoors (under the game's sky, a sky config of SKY_CONFIGS, and drawn with it in every room) and the world map's
    region it's in (REGIONS: Link's face on the pause map, the region visited; None, no region: no face, as the game
    does for a scene in none). Its rooms' models may have animated materials (Scroll, Pulse) for a part's colour: its
    line's draw config is then SCENE_DRAW_CFG_MAT_ANIM (tools/kit.py scene-files sets it). A part's colour may also be a
    still texture (Tiled: cracked rock, layered rock, roots, sinew, bone, mire), its texture in the scene's file, once.
    Its paths (ScenePath, in order) are its path list: a person's walk, MODPATH_SCENE(n). Its named spots (Landmark: a
    way up, a spot a later part puts something at), each over a floor of its room's, are written into
    src/mod_scene_names.h with its named spawns, for the code and the play test. Its audio spec (0 to AUDIO_SPEC_MAX:
    the reverb its music has) is AUDIO_SPEC_OUTDOORS outdoors, AUDIO_SPEC_DUNGEON with a room of ROOM_TYPE_DUNGEON and
    AUDIO_SPEC_INDOORS otherwise, unless it names one (spec=). Its entrance list has an entrance for each spawn, or
    `entrances` of them when that's more: entrance k past its spawns is spawn 0's (the Zelda maker's scenes have 16
    entrances whatever their spawns, maker/README.md)"""

    def __init__(self, about, rooms, spawns, exits, light=None, music="NA_BGM_NO_MUSIC", ambience="AMBIENCE_ID_13",
                 camera=None, keep=None, doors=(), water=(), outdoor=False, sky=0, region=None, paths=(), spec=None,
                 landmarks=(), entrances=0):
        self.about, self.rooms, self.spawns, self.exits = about, list(rooms), list(spawns), list(exits)
        self.entrances = entrances
        self.landmarks = list(landmarks)
        self.outdoor, self.sky, self.region = bool(outdoor), sky, region
        self.light = light or (DayLight() if self.outdoor else Light())
        if keep is None:
            keep = "GAMEPLAY_FIELD_KEEP" if self.outdoor else "OBJECT_INVALID"
        self.music, self.ambience, self.camera, self.keep = music, ambience, camera, keep
        self.doors, self.water = list(doors), list(water)
        self.paths = list(paths)
        if spec is None:
            spec = (AUDIO_SPEC_OUTDOORS if self.outdoor else AUDIO_SPEC_DUNGEON
                    if any(r.kind == "ROOM_TYPE_DUNGEON" for r in self.rooms) else AUDIO_SPEC_INDOORS)
        self.spec = spec

    def landmark(self, name):
        """A landmark, or a named spawn as one (its pos and room): the play test's and a part's spot by its name"""
        for m in self.landmarks:
            if m.name == name:
                return m
        for s in self.spawns:
            if getattr(s, "name", None) == name:
                return Landmark(name, s.pos, s.room)
        raise ValueError(f"no landmark or spawn named {name!r}")

    def lit(self):
        """Whether its rooms are drawn lit by the game's lights (a light through the day), not with one baked in"""
        return isinstance(self.light, DayLight)

    def light_settings(self):
        """Its light settings, as the game's list has them: one, or a light through the day's 20"""
        return self.light.settings() if self.lit() else [self.light]

    def materials(self):
        """Its animated materials, each once (the same Scroll or Pulse in two parts is one), in the order its rooms'
        models first use them: material n sets segment n + 8"""
        out, keys = [], []
        for room in self.rooms:
            for part in room.model:
                if isinstance(part[0], MATERIAL_KINDS) and part[0].key() not in keys:
                    keys.append(part[0].key())
                    out.append(part[0])
        return out

    def material_segment(self, material):
        return 8 + [m.key() for m in self.materials()].index(material.key())

    def actor_cutscenes(self):
        """Its actors' own cutscenes (Place.cs), in its rooms' and their lists' order: [(room, place, its entries'
        first index in the scene's list)], each chain's entries one after another after Player's own"""
        out, at = [], len(PLAYER_CUTSCENES)
        for i, room in enumerate(self.rooms):
            for p in room.places:
                if getattr(p, "cs", ()):
                    out.append((i, p, at))
                    at += len(p.cs)
        return out

    def place_cs(self, place):
        """The cutscene index an actor entry's rotation carries: its first entry's, or 0x7F (CS_ID_NONE)"""
        for _, p, at in self.actor_cutscenes():
            if p is place:
                return at
        return 0x7F

    def tiled_textures(self):
        """The textures its rooms' still materials (Tiled) draw, each once, in the order they're first used: the scene's
        file has them"""
        out = []
        for room in self.rooms:
            for part in room.model:
                if isinstance(part[0], Tiled) and part[0].texture not in out:
                    out.append(part[0].texture)
        return out

    def filled_textures(self):
        """The holes its rooms' Filled materials draw from, {name: the material}: in the scene's file, each once"""
        return {part[0].name: part[0] for room in self.rooms for part in room.model if isinstance(part[0], Filled)}

    def draw_config(self, line_draw):
        """The draw config its line should have, given the one it has: SCENE_DRAW_CFG_MAT_ANIM with animated
        materials, the default without (any other the line names is kept)"""
        if self.materials():
            return MAT_ANIM
        return "SCENE_DRAW_CFG_DEFAULT" if line_draw == MAT_ANIM else line_draw

    def room_camera(self, index):
        """Room `index`'s camera setting: its own, the scene's, or its kind's"""
        room = self.rooms[index]
        return room.camera or self.camera or ROOM_CAMERAS.get(room.kind, "CAM_SET_NORMAL0")

    def stood(self):
        """Each room's (model, collision) as the generator writes them: its description's, but for its wall faces on
        a way's plane (a door's, a shutter's, a hall's or an opening's; a hole has none), each moved WAY_WALL / 2 back
        into its own room along its normal so no two rooms' walls stand back to back on it (LINK_PUSH), the doorway
        walled round between the planes (its sides and its top, measured from the faces' own gap on the plane at the
        way) and every other end of the moved wall closed where the room's own faces don't (an end cap: a doorway of
        the room's beside the wall, its other walls moved off the end by another way), each in the room's moved faces'
        colour and surface. A room drawn by an imported model (modelkit.imported_room) is left as it is: its model is
        drawn as it was made, so its walls stand apart in it (Scene.check refuses one on a way's plane). Worked out
        once"""
        if getattr(self, "_stood", None) is not None:
            return self._stood
        moves, jambs = {}, [([], []) for _ in self.rooms]
        # (way index, room, side, what, the moved faces' parts, their (u, v) outlines on the way's plane)
        self._way_moves = []
        for di, d in enumerate(self.doors):
            if d.kind not in DOOR_KINDS or d.kind == "hole" or len(d.rooms) != 2 or \
                    not all(_room_ok(r, self.rooms) for r in d.rooms):
                continue
            fx, fz = d.facing()
            for room in sorted(set(d.rooms)):
                if _imported_room(self.rooms[room]):
                    continue
                found = {}  # side (+1 the way's facing, -1 against it) -> {"model": [...], "collision": [...]}
                for what in ("model", "collision"):
                    for pi, part in enumerate(getattr(self.rooms[room], what)):
                        if what == "model" and not isinstance(part[1], (list, tuple)):
                            continue
                        for fi, face in enumerate(part[1]):
                            n = _face_normal(face)
                            loc = [d.local(p) for p in face]
                            if n is None or not all(abs(p[2]) <= 2 for p in loc) or abs(n[0] * fx + n[2] * fz) < 0.98:
                                continue
                            side = 1 if n[0] * fx + n[2] * fz > 0 else -1
                            moves.setdefault((room, what, pi, fi), (side * fx * WAY_WALL / 2, side * fz * WAY_WALL / 2))
                            found.setdefault(side, {"model": [], "collision": []})[what].append((part, loc))
                for side, faces in sorted(found.items()):
                    model, collision = self._way_jambs(d, side, faces)
                    jambs[room][0].extend(model)
                    jambs[room][1].extend(collision)
                    for what in ("model", "collision"):
                        if faces[what]:
                            self._way_moves.append((di, room, side, what, [part for part, _ in faces[what]],
                                                    [[(p[0], p[1]) for p in loc] for _, loc in faces[what]]))

        def moved(room, what, parts):
            out = []
            for pi, part in enumerate(parts):
                if what == "model" and not isinstance(part[1], (list, tuple)):
                    out.append(part)
                    continue
                faces = []
                for fi, face in enumerate(part[1]):
                    o = moves.get((room, what, pi, fi))
                    faces.append(face if o is None else [_whole((p[0] + o[0], p[1], p[2] + o[1])) for p in face])
                out.append((part[0], faces) + tuple(part[2:]))
            return out

        stood = [(moved(i, "model", r.model) + jambs[i][0], moved(i, "collision", r.collision) + jambs[i][1])
                 for i, r in enumerate(self.rooms)]
        # The moved walls' other ends closed, against each room's faces as they stand now (every way's moves made)
        caps = [([], []) for _ in self.rooms]
        for di, room, side, what, parts, polys in self._way_moves:
            k = 0 if what == "model" else 1
            others = [face for part in stood[room][k] if isinstance(part[1], (list, tuple)) for face in part[1]]
            faces = self._way_caps(self.doors[di], side, polys, others,
                                   lambda pt, room=room, what=what, di=di: self._in_moved_wall(pt, room, what, di))
            if faces:
                caps[room][k].append((parts[0][0], faces) + tuple(parts[0][2:]))
        self._stood = [(m + caps[i][0], c + caps[i][1]) for i, (m, c) in enumerate(stood)]
        return self._stood

    def _in_moved_wall(self, pt, room, what, but):
        """Whether a world point is inside another way's moved wall of the room's (`but` the way it's for): between
        that way's plane and its moved faces, within their outline (a corner where two ways' walls meet is closed)"""
        for di, r, side, w, _, polys in self._way_moves:
            if r != room or w != what or di == but:
                continue
            u, v, out = self.doors[di].local(pt)
            if min(0, side * WAY_WALL / 2) - 0.5 <= out <= max(0, side * WAY_WALL / 2) + 0.5 and \
                    any(_in_convex((u, v), poly) for poly in polys):
                return True
        return False

    def _way_caps(self, d, side, polys, others, enclosed):
        """The end caps of a way's moved wall on one side of its plane: `polys` the moved faces' (u, v) outlines on the
        plane (a grid of their edges: walls are rectangles), each edge of their outline walled between the plane and
        the faces WAY_WALL / 2 out, facing out of the wall, but where `others` (the room's faces as they stand, its
        doorway's sides among them) already lie across it or it's `enclosed` (inside another way's moved wall of the
        room's: a corner). World faces"""
        from modelkit import rect  # noqa: E402

        def grid(values):
            return sorted({round(v, 3) for v in values})

        us, vs = grid(p[0] for poly in polys for p in poly), grid(p[1] for poly in polys for p in poly)
        cell = [[any(_in_convex(((us[i] + us[i + 1]) / 2, (vs[j] + vs[j + 1]) / 2), poly) for poly in polys)
                 for j in range(len(vs) - 1)] for i in range(len(us) - 1)]

        def filled(i, j):
            return 0 <= i < len(us) - 1 and 0 <= j < len(vs) - 1 and cell[i][j]

        # The outline's edges: (axis 0 an edge at u = at along v, 1 at v = at along u; at; (lo, hi); facing out)
        edges = []
        for axis, lines, spans in ((0, us, vs), (1, vs, us)):
            for i, at in enumerate(lines):
                run = None
                for j in range(len(spans) - 1):
                    a, b = (filled(i - 1, j), filled(i, j)) if axis == 0 else (filled(j, i - 1), filled(j, i))
                    facing = 0 if a == b else (1 if a else -1)
                    if run and (facing != run[2] or not facing):
                        edges.append((axis, at, (run[0], run[1]), run[2]))
                        run = None
                    if facing:
                        run = (run[0], spans[j + 1], facing) if run else (spans[j], spans[j + 1], facing)
                if run:
                    edges.append((axis, at, (run[0], run[1]), run[2]))
        depth = tuple(sorted((0.0, side * WAY_WALL / 2)))
        local_others = [[d.local(p) for p in face] for face in others]
        out = []
        for axis, at, (lo, hi), facing in edges:
            # The room's faces on the cap's plane, as (along the edge, out from the way's plane) outlines
            along = 1 - axis  # (u = 0, v = 1 of a local point: the edge runs along the other)
            plane = [[(p[along], p[2]) for p in face] for face in local_others
                     if all(abs(p[axis] - at) <= 0.5 for p in face)]
            ts = grid([lo, hi] + [p[0] for f in plane for p in f if lo < p[0] < hi])
            ws = grid([depth[0], depth[1]] + [p[1] for f in plane for p in f if depth[0] < p[1] < depth[1]])
            for wi in range(len(ws) - 1):
                run = None
                for ti in range(len(ts) - 1):
                    mid = ((ts[ti] + ts[ti + 1]) / 2, (ws[wi] + ws[wi + 1]) / 2)
                    open_ = not any(_in_convex(mid, f, 1e-3) for f in plane)
                    if open_:
                        at3 = [0.0, 0.0, mid[1]]
                        at3[axis], at3[along] = at, mid[0]
                        open_ = not enclosed(d.world(tuple(at3)))
                    if open_:
                        run = (run[0] if run else ts[ti], ts[ti + 1])
                    if run and (not open_ or ti == len(ts) - 2):
                        span, w = run, (ws[wi], ws[wi + 1])
                        if span[1] - span[0] >= 0.5 and w[1] - w[0] >= 0.5:
                            face = rect("x", at, span, w, facing) if axis == 0 else rect("y", at, span, w, facing)
                            out.append([d.world(p) for p in face])
                        run = None
        return out

    def _way_jambs(self, d, side, faces):
        """A way's doorway walled round on one side of its plane, between it and the faces moved WAY_WALL / 2 out on
        that side: its sides at the gap's edges and its top at the gap's top, where the faces (`faces`: {"model",
        "collision"}, each [(part, the face's points in the way's own terms)]) leave a gap at the way. (model parts,
        collision parts); none where they leave none"""
        from modelkit import rect  # noqa: E402

        polys = [[(p[0], p[1]) for p in loc] for _, loc in faces["collision"] or faces["model"]]
        if not polys:
            return [], []
        up = [c for c in (_cut(p, 0, 0.0) for p in polys) if c]
        if any(lo < 0.5 < hi for lo, hi in up):
            return [], []  # (a face across the way's bottom: no gap here)
        top = min((lo for lo, _ in up if lo >= 0.5), default=None)
        height = top if top is not None else max(v for p in polys for _, v in p)
        if height <= 0.5:
            return [], []
        across = [c for c in (_cut(p, 1, height / 2) for p in polys) if c]
        if any(lo < -0.5 and hi > 0.5 for lo, hi in across):
            return [], []
        left = max((hi for _, hi in across if hi <= 0.5), default=None)
        right = min((lo for lo, _ in across if lo >= -0.5), default=None)
        out = sorted((0, side * WAY_WALL // 2))
        local = []
        if left is not None:
            local.append(rect("x", left, (0, height), out, 1))
        if right is not None:
            local.append(rect("x", right, (0, height), out, -1))
        if top is not None:
            us = [u for p in polys for u, _ in p]
            local.append(rect("y", top, (min(us) if left is None else left, max(us) if right is None else right), out,
                              -1))
        world = [[d.world(p) for p in face] for face in local]
        model = [(faces["model"][0][0][0], world)] if faces["model"] else []
        collision = [(part[0], world) + tuple(part[2:]) for part in [faces["collision"][0][0]]] \
            if faces["collision"] else []
        return model, collision

    def room_model(self, index):
        """Room `index`'s model parts as the generator draws them (stood: its walls on a way's plane stood apart)"""
        return self.stood()[index][0]

    def room_parts(self, index, written=False):
        """Room `index`'s collision parts, each naming the room's camera unless it names one: as the generator writes
        them (stood), or as its description wrote them (`written`)"""
        out = []
        for part in (self.rooms[index].collision if written else self.stood()[index][1]):
            extra = dict(part[2]) if len(part) > 2 else {}
            extra.setdefault("camera", index)
            out.append((part[0], part[1], extra))
        return out

    def door_parts(self):
        """The doorways' walls (a door's or a shutter's), in the room behind each's camera"""
        return [("stone", d.wall(), {"camera": d.rooms[0]}) for d in self.doors if d.kind in DOORWAYS
                and _room_ok(d.rooms[0], self.rooms)]

    def room_objects(self, index):
        """Room `index`'s object list as the generator writes it: its ways' objects at its head (way_heads: a boss
        door's, BOSS_DOOR_OBJECT, at the same place in both its rooms' lists, so it lives through the room change),
        then its description's own"""
        return room_object_list(self.rooms[index].objects, way_heads(
            [(d.kind, d.rooms) for d in self.doors if d.kind in DOOR_KINDS and len(d.rooms) == 2]).get(index, []))

    def collision_parts(self):
        return [part for i in range(len(self.rooms)) for part in self.room_parts(i)] + self.door_parts()

    def check(self, name):
        """Raises ValueError on what the game can't take (the rest, an exit's entrance, is tools/check_scenes.py's)"""
        from modelkit import collision  # noqa: E402 (modelkit sits beside this file)

        errors = []
        if not 1 <= len(self.rooms) <= ROOMS_MAX:
            errors.append(f"{len(self.rooms)} rooms: one to {ROOMS_MAX}")
        if not 1 <= len(self.spawns) <= SPAWNS_MAX:
            errors.append(f"{len(self.spawns)} spawns: one to {SPAWNS_MAX} (an entrance's spawn is 5 bits)")
        if not (isinstance(self.entrances, int) and 0 <= self.entrances <= SPAWNS_MAX):
            errors.append(f"{self.entrances!r} entrances: 0 (one a spawn) to {SPAWNS_MAX}")
        if not 1 <= len(self.exits) <= EXITS_MAX:
            errors.append(f"{len(self.exits)} exits: one to {EXITS_MAX} (a floor's exit is 5 bits), a way out at least")
        errors += place_name_errors(self.rooms)
        for i, e in enumerate(self.exits, 1):
            if e != WAY_BACK and not re.fullmatch(r"ENTRANCE\(\w+, \d+\)", e):
                errors.append(f"exit {i} is {e!r}: WAY_BACK or entrance(SCENE, spawn)")
        for i, room in enumerate(self.rooms):
            if room.kind not in ROOM_KINDS:
                errors.append(f"room {i}'s kind is {room.kind}, not one of {', '.join(ROOM_KINDS)}")
            if not room.model or not room.collision:
                errors.append(f"room {i} has no model or no collision")
            if not re.fullmatch(r"CAM_SET_\w+", self.room_camera(i)):
                errors.append(f"room {i}'s camera is {self.room_camera(i)!r}, not a CAM_SET_*")
            for p in room.places:
                if not 0 <= p.half_days <= HALFDAYBIT_ALL:
                    errors.append(f"room {i}'s {p.actor}: half-days 0x{p.half_days:X} aren't HALFDAYBIT_* bits")
                errors += raw_errors(p, f"room {i}'s {p.actor}")
                if p.actor == "ACTOR_EN_TEST4":
                    errors.append(f"room {i} names ACTOR_EN_TEST4: the generator puts the clock first in every "
                                  "room's list (room_actors)")
                if WAY_BACK in self.exits and respawn_writer(p.actor, p.params):
                    errors.append(f"room {i}'s {p.actor}: {RESPAWN_WRITER_WHY}")
                for c in getattr(p, "cs", ()):
                    errors += [f"room {i}'s {p.actor}: {e}" for e in
                               (c.errors() if isinstance(c, Cutscene) else ["its cs isn't a Cutscene (or a chain)"])]
        cs_end = len(PLAYER_CUTSCENES) + sum(len(p.cs) for _, p, _ in self.actor_cutscenes())
        if cs_end > CS_INDEX_MAX:
            errors.append(f"{cs_end} cutscenes with Player's own: an actor entry's cutscene is 7 bits, 0x7F none "
                          f"({CS_INDEX_MAX} at most)")
        errors += self.check_doors()
        errors += self.imported_way_errors()
        if self.region is not None and self.region not in REGIONS:
            errors.append(f"its region is {self.region!r}: None or one of {', '.join(REGIONS)}")
        if self.outdoor and self.sky not in SKY_CONFIGS:
            errors.append(f"its sky is {self.sky!r}: a sky config, 0 to {SKY_CONFIGS[-1]}")
        if not (isinstance(self.spec, int) and 0 <= self.spec <= AUDIO_SPEC_MAX):
            errors.append(f"its audio spec is {self.spec!r}: 0 to {AUDIO_SPEC_MAX} (7 adds a reverb, 0xA to 0xC change "
                          "the notes or mute banks)")
        if not isinstance(self.light, (Light, DayLight)):
            errors.append("its light is a Light (the same all day) or a DayLight (through the day)")
        for i, room in enumerate(self.rooms):
            for part in room.model:
                what = part[0]
                if isinstance(what, MATERIAL_KINDS + (Tiled,)):
                    errors += [f"room {i}: {e}" for e in what.errors()]
                elif _imported(what):
                    if what.units != 1:
                        errors.append(f"room {i}: the imported model {what.model.name} isn't a room's (its output "
                                      f"is {what.model.output!r}: modelkit.imported_room)")
                elif not (isinstance(what, tuple) and len(what) in (3, 4) and
                          all(isinstance(c, int) and 0 <= c <= 255 for c in what)):
                    errors.append(f"room {i}: a model part's colour {what!r} isn't (r, g, b), a Scroll, a Pulse, a "
                                  "Tiled or an imported model (modelkit.imported_room)")
        for i, room in enumerate(self.rooms):
            for part in room.model:
                if isinstance(part[0], Scroll) and not part[0].errors():
                    errors += [f"room {i}: a Scroll's face is {e}" for e in _scroll_errors(part[0], part[1])]
                if isinstance(part[0], Tiled) and not part[0].errors():
                    errors += [f"room {i}: a Tiled's face is {e}"
                               for e in _scroll_errors(part[0], part[1], TILED_SIZE)]
        if len(self.materials()) > MATERIAL_SEGMENTS:
            errors.append(f"{len(self.materials())} animated materials, past the {MATERIAL_SEGMENTS} segments they "
                          "set (8 to 0xD)")
        if len(self.paths) > PATHS_MAX:
            errors.append(f"{len(self.paths)} paths: {PATHS_MAX} at most")
        for i, path in enumerate(self.paths):
            if not isinstance(path, ScenePath) or not 1 <= len(path.points) <= PATH_POINTS_MAX:
                errors.append(f"path {i} isn't a ScenePath of one to {PATH_POINTS_MAX} points (a path's count is a "
                              "byte)")
            elif any(not -0x8000 <= v < 0x8000 for point in path.points for v in point):
                errors.append(f"path {i} has a point past the game's coordinates (-32768 to 32767)")
        for i, w in enumerate(self.water):
            if not (w.room == -1 or _room_ok(w.room, self.rooms)):
                errors.append(f"water {i} is in room {w.room}, which the scene hasn't got (-1: every room)")
            if w.hi[0] <= w.lo[0] or w.hi[1] <= w.lo[1]:
                errors.append(f"water {i} has no area")
        try:
            col = collision(f"{name}Col", self.collision_parts(), f"{name}Cameras", STATIC_POLYS_MAX, "",
                            water=self.water_boxes())
        except ValueError as e:
            raise ValueError(f"{name}: " + "; ".join(errors + [str(e)]))
        for (a, b, c), _, extra in col.triangles:
            if extra.get("exit", 0) > len(self.exits):
                errors.append(f"a polygon takes exit {extra['exit']}, past the scene's {len(self.exits)} exits")
            if extra.get("camera", 0) >= len(self.rooms):
                errors.append(f"a polygon names camera {extra['camera']}, past the scene's {len(self.rooms)} (one a "
                              "room)")
            if extra.get("light", 0) != 0:
                errors.append("a polygon names a light setting past the scene's one (light 0)")
        for i, path in enumerate(self.paths):
            for point in (path.points if isinstance(path, ScenePath) else ()):
                if floor_under(col.triangles, (point[0], point[1] + 10, point[2])) is None:
                    errors.append(f"path {i}'s point {point} has no floor under it")
                    break
        for i, s in enumerate(self.spawns):
            if not _room_ok(s.room, self.rooms):
                errors.append(f"spawn {i} is in room {s.room}, which the scene hasn't got")
                continue
            floor = floor_under(self.room_triangles(s.room), s.pos)
            if floor is None:
                errors.append(f"spawn {i} at {s.pos} has no floor of its room's (room {s.room}) under it")
            elif floor[1].get("exit"):
                errors.append(f"spawn {i} at {s.pos} stands on an exit's floor: Link would leave as he came in")
        names = [s.name for s in self.spawns if s.name is not None] + [m.name for m in self.landmarks]
        for n in names:
            if not re.fullmatch(r"[A-Z][A-Z0-9_]*", n or ""):
                errors.append(f"a spawn or landmark is named {n!r}: upper case (its define's)")
            elif names.count(n) > 1:
                errors.append(f"two spawns or landmarks are named {n}")
        for m in self.landmarks:
            if not _room_ok(m.room, self.rooms):
                errors.append(f"the landmark {m.name} is in room {m.room}, which the scene hasn't got")
            elif floor_under(self.room_triangles(m.room), (m.pos[0], m.pos[1] + 10, m.pos[2])) is None:
                errors.append(f"the landmark {m.name} at {m.pos} has no floor of its room's (room {m.room}) under it")
        errors += [f"room {r} can't be reached from a spawn's room through the ways between rooms (Door)"
                   for r in self.unreachable()]
        nodes, room_for = collision_nodes(col)
        if nodes > room_for:
            errors.append(f"its collision takes up to {nodes} of the game's {room_for} nodes for it (BgCheck_Allocate):"
                          " fewer or smaller polygons")
        if errors:
            raise ValueError(f"{name}: " + "; ".join(dict.fromkeys(errors)))  # (each once: polygons repeat them)
        return col

    def room_triangles(self, index, written=False):
        """Room `index`'s collision's triangles alone (the scene's has every room's in one): as the generator writes
        them, or as its description wrote them (`written`). The generator's are worked out once for each room, as its
        stood faces are (the checks ask for them again and again)"""
        from modelkit import collision  # noqa: E402

        if written:
            return collision(f"room{index}", self.room_parts(index, True), "NULL", STATIC_POLYS_MAX, "").triangles
        stood = self.stood()
        if getattr(self, "_triangles", (None,))[0] is not stood:
            self._triangles = (stood, {})
        made = self._triangles[1]
        if index not in made:
            made[index] = collision(f"room{index}", self.room_parts(index), "NULL", STATIC_POLYS_MAX, "").triangles
        return made[index]

    def check_doors(self):
        """The ways between rooms: within the game's list, of a kind it has, their rooms the scene's, and each side's
        floor its room's (not an exit, unless it's the far side of a door out of the scene, both its rooms one)"""
        errors = []
        if len(self.doors) > DOORS_MAX:
            errors.append(f"{len(self.doors)} ways between rooms, past the game's {DOORS_MAX} (ROOM_TRANSITION_MAX)")
        for i, d in enumerate(self.doors):
            what = f"way {i} (a {d.kind} at {d.pos})"
            if d.kind not in DOOR_KINDS:
                errors.append(f"{what}: no kind {d.kind!r} ({', '.join(DOOR_KINDS)})")
                continue
            if len(d.rooms) != 2 or not all(_room_ok(r, self.rooms) for r in d.rooms):
                errors.append(f"{what}: its rooms {d.rooms} aren't two of the scene's")
                continue
            if key_lock(d.lock) is not None:
                if d.kind not in KEY_LOCKS:
                    errors.append(f"{what}: a lock by a key is a door's, a shutter's or a boss door's")
            elif d.kind == "boss":
                errors.append(f"{what}: a boss door is always locked by the boss key: its lock is {{\"key\": n}}, switch "
                              "flag n (0x00-0x7F) keeping it open once it's opened")
            elif d.lock is not None and (d.kind != "shutter" or isinstance(d.lock, bool) or
                                         not (d.lock == "clear" or (isinstance(d.lock, int) and 0 <= d.lock <= 0x7F))):
                errors.append(f"{what}: a lock is a shutter's, \"clear\" or a switch flag 0x00-0x7F, or a door's, a "
                              "shutter's or a boss door's {\"key\": n} (n 0x00-0x7F)")
            if d.kind == "hole":
                if d.rooms[0] == d.rooms[1]:
                    errors.append(f"{what}: a hole joins two rooms")
                continue
            fx, fz = d.facing()
            for side, sign in ((0, -1), (1, 1)):
                room = d.rooms[side]
                spot = (d.pos[0] + sign * fx * DOOR_SIDE, d.pos[1] + 10, d.pos[2] + sign * fz * DOOR_SIDE)
                floor = floor_under(self.room_triangles(room), spot)
                out = d.kind == "door" and d.rooms[0] == d.rooms[1] and side == 1
                where = "in front of" if side else "behind"
                if floor is None:
                    errors.append(f"{what}: no floor of room {room}'s {DOOR_SIDE} units {where} it")
                elif floor[1].get("exit") and not out:
                    errors.append(f"{what}: the floor {where} it is an exit's (only a door whose rooms are one may "
                                  "lead out, over the floor it faces)")
            if d.rooms[0] == d.rooms[1] and d.kind != "door":
                errors.append(f"{what}: a {d.kind} joins two rooms (only a door may lead out of the scene, both its "
                              "rooms the room it's in)")
        return errors

    def doorway_errors(self, near=2, out=4):
        """A door's, a shutter's or a boss door's doorway that doesn't fit its rooms' walls: a face of the rooms' own on its plane
        (within `near` units) inside the doorway, or a room with a wall on its plane that doesn't cover a point `out`
        units beyond each side and above it (a slit beside the door's model, or a hand-cut gap of another size)"""
        errors, written = [], {}  # (each room's triangles as its description wrote them, once)
        for i, d in enumerate(self.doors):
            if d.kind not in DOORWAYS or len(d.rooms) != 2 or not all(_room_ok(r, self.rooms)
                                                                                 for r in d.rooms):
                continue
            w, h = d.doorway()
            faces = []
            for room in sorted(set(d.rooms)):
                if room not in written:
                    written[room] = self.room_triangles(room, written=True)
                for pts, _, _ in written[room]:
                    loc = [d.local(p) for p in pts]
                    if all(abs(p[2]) <= near for p in loc):
                        faces.append((room, [(p[0], p[1]) for p in loc]))
            what = f"way {i} (a {d.kind} at {d.pos}, its doorway {w} by {h})"
            inside = [(x, y) for x in range(-w // 2 + near, w // 2 - near + 1, 4)
                      for y in range(near, h - near + 1, 4)]
            covering = sorted({room for room, tri in faces for pt in inside if _in_triangle(pt, tri)})
            if covering:
                errors.append(f"{what}: room {covering[0]}'s own faces cross its doorway on its plane: cut the gap "
                              f"{w} wide and {h} tall (scenekit.DOORWAYS)")
            # Each room with a wall on its plane walls it round (a room's walls face into it: the other's don't show)
            for room in sorted({room for room, _ in faces}):
                for name, pt in (("left of", (-w / 2 - out, h / 2)), ("right of", (w / 2 + out, h / 2)),
                                 ("above", (0, h + out))):
                    if not any(_in_triangle(pt, tri) for r, tri in faces if r == room):
                        errors.append(f"{what}: no wall of room {room}'s on its plane {out} units {name} it: the gap "
                                      f"is wider or taller than the door's model, {w} by {h} (scenekit.DOORWAYS)")
        return errors

    def imported_way_errors(self):
        """A room drawn by an imported model (modelkit.imported_room) with a wall of its collision on a way's plane: the
        generator stands a way's walls apart only in the rooms it draws (Scene.stood: an imported model is drawn as it
        was made, so its collision stays with it), and this one would stand back to back with the other room's"""
        errors = []
        for di, d in enumerate(self.doors):
            if d.kind not in DOOR_KINDS or d.kind == "hole" or len(d.rooms) != 2 or \
                    not all(_room_ok(r, self.rooms) for r in d.rooms):
                continue
            fx, fz = d.facing()
            for room in sorted(set(d.rooms)):
                if not _imported_room(self.rooms[room]):
                    continue
                for part in self.rooms[room].collision:
                    on = [f for f in part[1] if _face_normal(f) is not None and
                          abs(_face_normal(f)[0] * fx + _face_normal(f)[2] * fz) >= 0.98 and
                          all(abs(d.local(p)[2]) <= 2 for p in f)]
                    if on:
                        errors.append(f"way {di} (a {d.kind} at {d.pos}): room {room} is an imported model's and has "
                                      f"a wall on its plane: the generator moves only the walls it draws, so stand it "
                                      f"WAY_WALL / 2 ({WAY_WALL // 2}) back into the room in the model, its doorway's "
                                      "sides between")
                        break
        return errors

    def way_wall_errors(self, step=4, tol=0.5):
        """A way's wall moved off its plane (stood) whose end is left open: a point of a moved face's outline that no
        other moved face goes on from, at a depth between the plane and the moved face (every 2), on none of its room's
        faces as the generator writes them (collision and model) nor inside another way's moved wall of the room's: a
        slot into the hollow wall, seen and walked into from beside it. Each way's room's side and kind once, with the
        first such point. (Each point is tried only against the faces near the moved wall: _FaceFinder)"""
        stood = self.stood()
        errors = []
        finders = {}
        for di, room, side, what, _, polys in self._way_moves:
            d = self.doors[di]
            if (room, what) not in finders:
                finders[room, what] = _FaceFinder([face for part in stood[room][0 if what == "model" else 1]
                                                   if isinstance(part[1], (list, tuple)) for face in part[1]], tol)
            # (the box every point below is in: the moved faces' outline, between the plane and the faces)
            us, vs = [p[0] for poly in polys for p in poly], [p[1] for poly in polys for p in poly]
            corners = [d.world((u, v, w)) for u in (min(us), max(us)) for v in (min(vs), max(vs))
                       for w in (side, side * (WAY_WALL // 2))]
            faces = finders[room, what].near([min(p[k] for p in corners) - 1 for k in range(3)],
                                             [max(p[k] for p in corners) + 1 for k in range(3)])
            depths = range(1, WAY_WALL // 2, 2)

            def sample_hole(a, du, dv, nu, nv, t):
                """The first point at a sample of an edge, depth by depth, on no face and in no other moved wall"""
                u, v = a[0] + du * t, a[1] + dv * t
                beyond = (u + nu, v + nv)
                for q in polys:
                    if _in_convex(beyond, q):
                        return None  # (another moved face goes on from it)
                if faces.holds(d.world((u, v, side * depths[0])), d.world((u, v, side * depths[-1]))):
                    return None  # (a face holds every depth: _FaceFinder.holds)
                for out in depths:
                    pt = d.world((u, v, side * out))
                    if not faces.on(pt) and not self._in_moved_wall(pt, room, what, di):
                        return pt
                return None

            def edge_hole(a, du, dv, nu, nv, ts):
                """The first hole along an edge, its samples in order: a run of them whose four corners (its first
                and last sample, at the first and last depth) one face holds is passed whole, as every point between
                is on that face; any other run is halved, down to its samples"""
                runs = [(0, len(ts))]
                while runs:
                    i, j = runs.pop()
                    if j - i > 2:
                        if not faces.holds(*[d.world((a[0] + du * t, a[1] + dv * t, side * out))
                                             for t in (ts[i], ts[j - 1]) for out in (depths[0], depths[-1])]):
                            runs += [((i + j) // 2, j), (i, (i + j) // 2)]  # (the first half first)
                        continue
                    for t in ts[i:j]:
                        pt = sample_hole(a, du, dv, nu, nv, t)
                        if pt:
                            return pt
                return None

            hole = None
            for poly in polys:
                cu, cv = sum(p[0] for p in poly) / len(poly), sum(p[1] for p in poly) / len(poly)
                for a, b in zip(poly, poly[1:] + poly[:1]):
                    length = math.hypot(b[0] - a[0], b[1] - a[1])
                    if length < 2 * step:
                        continue
                    du, dv = (b[0] - a[0]) / length, (b[1] - a[1]) / length
                    nu, nv = dv, -du
                    if nu * (a[0] - cu) + nv * (a[1] - cv) < 0:
                        nu, nv = -nu, -nv
                    hole = edge_hole(a, du, dv, nu, nv, [step * k for k in range(1, int(length / step))])
                    if hole:
                        break
                if hole:
                    break
            if hole:
                errors.append(f"way {di} (a {d.kind} at {d.pos}): room {room}'s wall on its plane, stood "
                              f"{WAY_WALL // 2} back into the room, leaves its end open at "
                              f"({hole[0]:.0f}, {hole[1]:.0f}, {hole[2]:.0f}) in its {what}: a slot into the hollow "
                              "wall (Scene.stood closes a moved wall's ends where the room's own faces don't)")
        return errors

    def unreachable(self):
        """The rooms Link can't get to from his spawns' rooms through the ways between rooms (a hole only down)"""
        seen = {s.room for s in self.spawns}
        todo = list(seen)
        while todo:
            r = todo.pop()
            for d in self.doors:
                if d.kind not in DOOR_KINDS or len(d.rooms) != 2:
                    continue
                ways = [(d.rooms[0], d.rooms[1])] + ([] if d.kind == "hole" else [(d.rooms[1], d.rooms[0])])
                for a, b in ways:
                    if a == r and b not in seen:
                        seen.add(b)
                        todo.append(b)
        return [r for r in range(len(self.rooms)) if r not in seen]

    def water_boxes(self):
        """The water boxes as modelkit.collision() takes them: (x, y, z, x length, z length, properties)"""
        return [(w.lo[0], w.y, w.lo[1], w.hi[0] - w.lo[0], w.hi[1] - w.lo[1],
                 f"WATERBOX_PROPERTIES({w.room if w.room >= 0 else 0}, 0, "
                 f"{w.room if w.room >= 0 else 'WATERBOX_ROOM_ALL'}, false)") for w in self.water]


# ---------------------------------------------------------------------------------------------------------------------
# A scene of another game's pieces (src/mod_foreign.def's MOD_FOREIGN_SCENE lines: docs/how-it-works.md, "Scenes of the
# mod's own", "Pieces of other games: the fill")

FOREIGN_DEFS = "src/mod_foreign.def"
FOREIGN_HEADERS = "src/foreign"
FOREIGN_FILLS = "tools/fills"
# AnimatedMat_DrawColor (z_scene_proc.c), the animated materials' kind 2: a colour each frame, with no blend between keys
# (the kind a ForeignTint is: one key)
MAT_COLOR = 2
# How near a landmark's or a spawn's height must be to the floor under it the reader finds (tools/kit.py oot scene
# --check): the game puts Link on the floor within 50 above or below (BgCheck's floor probe), a description's number is
# its floor's
LANDMARK_FLOOR = 1


def _foreign_root(mod):
    return Path(mod) if mod is not None else Path(__file__).resolve().parent.parent


def foreign_lines(mod=None):
    """{name: (kind, target, size)} of src/mod_foreign.def's lines (its plain reading: tools/foreign.py reads it whole,
    and imports this file)"""
    path = _foreign_root(mod) / FOREIGN_DEFS
    out = {}
    if path.exists():
        for m in re.finditer(r"^DEFINE_FOREIGN\(\s*(\w+)\s*,\s*\w+\s*,\s*(\w+)\s*,\s*(\w+)\s*,\s*(0x[0-9A-Fa-f]+|\d+)\s*\)",
                             path.read_text(), re.M):
            out[m.group(1)] = (m.group(2), m.group(3), int(m.group(4), 0))
    return out


def foreign_defines(piece, mod=None):
    """{name: value} of a piece's header's defines (src/foreign/<piece>.h, tools/foreign.py header writes it from the
    piece's program), their FOREIGN_<PIECE>_ prefix taken off; None when it has none yet"""
    path = _foreign_root(mod) / FOREIGN_HEADERS / f"{piece}.h"
    if not path.exists():
        return None
    prefix = f"FOREIGN_{piece.upper()}_"
    return {m.group(1)[len(prefix):]: int(m.group(2), 0)
            for m in re.finditer(r"^#define (\w+) (0x[0-9A-Fa-f]+|\d+)\b", path.read_text(), re.M)
            if m.group(1).startswith(prefix)}


def foreign_draw_segments(piece, mod=None):
    """The segments a piece's program says its lists call at draw time (its segment map's, but its own and the ones
    another piece holds); None without a program yet"""
    path = _foreign_root(mod) / FOREIGN_FILLS / f"{piece}.fill"
    if not path.exists():
        return None
    m = re.search(r"^piece \S+ size \S+ sha1 \S+ segments ([0-9,]+)", path.read_text(), re.M)
    held = {int(s) for s in re.findall(r"^(?:segment|base) (\d+) ", path.read_text(), re.M)}
    return sorted(int(s) for s in m.group(1).split(",") if int(s) not in held) if m else []


def pascal_name(name):
    """A piece's hole's symbol's name after gMod (tools/foreign.py's pascal)"""
    return "".join(w[:1].upper() + w[1:] for w in name.split("_") if w)


class ForeignTint:
    """A segment's colour in a scene of another game's pieces: what that game's draw config set on segment `segment` (8
    to 0xD) for its rooms' lists that call it, a primitive colour (r, g, b, a) and an environment colour (r, g, b, a,
    or None: left as it is), set every frame by the scene's animated materials (SCENE_DRAW_CFG_MAT_ANIM's colour, one
    key: AnimatedMat_DrawColor, which always sets the primitive colour). Derived numbers: the other game's draw config's
    in its steady state"""

    def __init__(self, segment, prim, env=None):
        self.segment, self.prim = int(segment), tuple(prim)
        self.env = tuple(env) if env is not None else None

    def key(self):
        return ("tint", self.segment, self.prim, self.env)

    def alpha(self):
        return self.prim[3] if len(self.prim) == 4 else 255

    def errors(self):
        out = []
        if not 8 <= self.segment <= 8 + MATERIAL_SEGMENTS - 1:
            out.append(f"a ForeignTint's segment is 0x{self.segment:X}: 8 to 0x{7 + MATERIAL_SEGMENTS:X}")
        for what, c in (("prim", self.prim), ("env", self.env)):
            if c is not None and (len(c) != 4 or not all(isinstance(v, int) and 0 <= v <= 255 for v in c)):
                out.append(f"a ForeignTint's {what} {c!r} isn't (r, g, b, a) of 0-255")
        return out


class ForeignRoom:
    """A room of a scene of another game's pieces: its piece (a MOD_FOREIGN_SCENE line of src/mod_foreign.def: its
    display lists, packed from the other game's room), the mod's actors in its own list (Place, after the clock), the
    objects they need, its kind, echo (the other game's room header's) and how fast time goes in it (3, the game's
    usual). Its shape is the piece's: one entry each ENTRY<n>_OPA_DL / _XLU_DL its header has"""

    def __init__(self, piece, places=(), objects=(), kind="ROOM_TYPE_NORMAL", echo=0, time_speed=3, about=""):
        self.piece = piece
        self.places, self.objects = list(places), list(objects)
        self.kind, self.echo, self.time_speed, self.about = kind, echo, time_speed, about
        self.model, self.collision, self.camera = [], [], None


class ExitFloor:
    """An exit's floor in the piece's collision, as a box: the exit's number (from 1, as the floors name them), its
    corners (x, z) and (x, z) and the floor's height. The reader checks it is that exit's floor (tools/kit.py oot scene
    --check); the play test and the simulation read it here"""

    def __init__(self, exit, corner0, corner1, y):
        self.exit, self.y = int(exit), int(y)
        (x0, z0), (x1, z1) = corner0, corner1
        self.lo, self.hi = (min(x0, x1), min(z0, z1)), (max(x0, x1), max(z0, z1))

    def middle(self):
        return ((self.lo[0] + self.hi[0]) // 2, self.y, (self.lo[1] + self.hi[1]) // 2)


class Landmark:
    """A named spot of a scene, on a floor of its room's (world units): the play test's and the other parts' place to
    walk Link to or check him at (never a number by hand), written into src/mod_scene_names.h with the spawns' names"""

    def __init__(self, name, pos, room, about=""):
        self.name, self.pos, self.room, self.about = name, _ints(pos, f"the landmark {name}'s pos"), room, about


class ForeignScene:
    """A scene of the mod's own made of another game's pieces (tools/scenes/<name>.py's scene()): its scene file's
    piece (`piece`: the collision as that game has it, its light settings and the textures its rooms read; a
    MOD_FOREIGN_SCENE line of src/mod_foreign.def) and its rooms (ForeignRoom, each a piece of the same scene), the
    patcher filling each from the player's own ROM into a hole after the mod's header in its file. What is the mod's
    own is written here: Link's spawns (Spawn, each with a name for src/mod_scene_names.h), the exits its floors take
    (exit n the piece's floors' exit n: entrance(SCENE, spawn); never the way back, it's entered by a warp), the ways
    between its rooms (Door), its paths, its animated materials (ForeignTint: the colours the other game's draw config
    set on the segments its lists call), the music and ambience, its named spots (Landmark) and exit floors (ExitFloor),
    for the play test and the other parts. Never entered without its pieces: the fill's onSceneEnter row turns its
    entrance into MOD_FOREIGN_WAY_OUT first (z_mod_foreign.c)"""

    foreign = True

    def __init__(self, about, piece, rooms, spawns, exits, doors=(), paths=(), materials=(), music="NA_BGM_NO_MUSIC",
                 ambience="AMBIENCE_ID_13", landmarks=(), exit_floors=(), spec=AUDIO_SPEC_INDOORS,
                 keep="OBJECT_INVALID", region=None, camera=None):
        self.about, self.piece, self.rooms = about, piece, list(rooms)
        self.spawns, self.exits, self.doors, self.paths = list(spawns), list(exits), list(doors), list(paths)
        self.tints = list(materials)
        self.music, self.ambience, self.spec, self.keep, self.region = music, ambience, spec, keep, region
        self.camera = camera
        self.landmarks, self.exit_floors = list(landmarks), list(exit_floors)
        self.water, self.outdoor, self.sky, self.light = [], False, 0, None

    @property
    def foreign_pieces(self):
        """Its pieces' names in order: its scene file's, then each room's (tools/check_foreign.py reads it)"""
        return [self.piece] + [r.piece for r in self.rooms]

    def lit(self):
        return False

    def materials(self):
        """Its animated materials in their segments' order (each a ForeignTint)"""
        return sorted(self.tints, key=lambda t: t.segment)

    def material_segment(self, material):
        return material.segment

    def draw_config(self, line_draw):
        if self.materials():
            return MAT_ANIM
        return "SCENE_DRAW_CFG_DEFAULT" if line_draw == MAT_ANIM else line_draw

    def room_camera(self, index):
        return self.rooms[index].camera or self.camera or ROOM_CAMERAS.get(self.rooms[index].kind, "CAM_SET_NORMAL0")

    def spawn_index(self, name):
        """A spawn's number by its name"""
        for i, s in enumerate(self.spawns):
            if getattr(s, "name", None) == name:
                return i
        raise ValueError(f"no spawn named {name!r}")

    def landmark(self, name):
        """A landmark, or a named spawn as one (its pos and room)"""
        for m in self.landmarks:
            if m.name == name:
                return m
        for s in self.spawns:
            if getattr(s, "name", None) == name:
                return Landmark(name, s.pos, s.room)
        raise ValueError(f"no landmark or spawn named {name!r}")

    def piece_facts(self, mod=None):
        """{piece: (size, {define: value}, draw segments)} of its pieces, from src/mod_foreign.def, their headers and
        their programs (None where one isn't written yet)"""
        lines = foreign_lines(mod)
        return {p: (lines.get(p, (None, None, None))[2], foreign_defines(p, mod), foreign_draw_segments(p, mod))
                for p in self.foreign_pieces}

    def room_entries(self, index, mod=None):
        """Room `index`'s shape's entries [(opa root or None, xlu root or None)], from its piece's header"""
        defines = foreign_defines(self.rooms[index].piece, mod) or {}
        out = []
        n = 0
        while f"ENTRY{n}_OPA_DL" in defines or f"ENTRY{n}_XLU_DL" in defines:
            out.append(tuple(f"ENTRY{n}_{k}_DL" if f"ENTRY{n}_{k}_DL" in defines else None for k in ("OPA", "XLU")))
            n += 1
        return out

    def check(self, name, mod=None):
        """Raises ValueError on what the game can't take or the pieces don't give: its own parts (the collision and the
        light are the piece's, checked against it by the reader with the ROM: tools/kit.py oot scene --check)"""
        errors = []
        if not 1 <= len(self.rooms) <= ROOMS_MAX:
            errors.append(f"{len(self.rooms)} rooms: one to {ROOMS_MAX}")
        if not 1 <= len(self.spawns) <= SPAWNS_MAX:
            errors.append(f"{len(self.spawns)} spawns: one to {SPAWNS_MAX} (an entrance's spawn is 5 bits)")
        if not (isinstance(self.entrances, int) and 0 <= self.entrances <= SPAWNS_MAX):
            errors.append(f"{self.entrances!r} entrances: 0 (one a spawn) to {SPAWNS_MAX}")
        if not 1 <= len(self.exits) <= EXITS_MAX:
            errors.append(f"{len(self.exits)} exits: one to {EXITS_MAX}, as many as its pieces' floors name")
        for i, e in enumerate(self.exits, 1):
            if e == WAY_BACK:
                errors.append(f"exit {i} is the way back: a scene of another game's pieces is entered by a warp, which "
                              "writes no way back (entrance(SCENE, spawn))")
            elif not re.fullmatch(r"ENTRANCE\(\w+, \d+\)", e):
                errors.append(f"exit {i} is {e!r}: entrance(SCENE, spawn)")
        names = [getattr(s, "name", None) for s in self.spawns] + [m.name for m in self.landmarks]
        for n in names:
            if n is None or not re.fullmatch(r"[A-Z][A-Z0-9_]*", n):
                errors.append(f"a spawn or landmark is named {n!r}: every one has a name, upper case (its define's)")
            elif names.count(n) > 1:
                errors.append(f"two spawns or landmarks are named {n}")
        errors += place_name_errors(self.rooms)
        for i, s in enumerate(self.spawns):
            if not _room_ok(s.room, self.rooms):
                errors.append(f"spawn {i} is in room {s.room}, which the scene hasn't got")
        for m in self.landmarks:
            if not _room_ok(m.room, self.rooms):
                errors.append(f"the landmark {m.name} is in room {m.room}, which the scene hasn't got")
        for f in self.exit_floors:
            if not 1 <= f.exit <= len(self.exits):
                errors.append(f"an exit floor takes exit {f.exit}, past the scene's {len(self.exits)} exits")
        for i, room in enumerate(self.rooms):
            if not isinstance(room, ForeignRoom):
                errors.append(f"room {i} isn't a ForeignRoom (a piece's)")
                continue
            if room.kind not in ROOM_KINDS:
                errors.append(f"room {i}'s kind is {room.kind}, not one of {', '.join(ROOM_KINDS)}")
            for p in room.places:
                if not 0 <= p.half_days <= HALFDAYBIT_ALL:
                    errors.append(f"room {i}'s {p.actor}: half-days 0x{p.half_days:X} aren't HALFDAYBIT_* bits")
                errors += raw_errors(p, f"room {i}'s {p.actor}")
                if p.actor == "ACTOR_EN_TEST4":
                    errors.append(f"room {i} names ACTOR_EN_TEST4: the generator puts the clock first in every "
                                  "room's list (room_actors)")
        errors += [e for e in self.check_doors()]
        errors += [f"room {r} can't be reached from a spawn's room through the ways between rooms (Door)"
                   for r in self.unreachable()]
        for t in self.tints:
            if not isinstance(t, ForeignTint):
                errors.append(f"its materials are ForeignTints, not {t!r}")
                continue
            errors += t.errors()
        segs = [t.segment for t in self.tints if isinstance(t, ForeignTint)]
        if len(set(segs)) != len(segs):
            errors.append("two of its materials set one segment")
        if self.region is not None and self.region not in REGIONS:
            errors.append(f"its region is {self.region!r}: None or one of {', '.join(REGIONS)}")
        if not (isinstance(self.spec, int) and 0 <= self.spec <= AUDIO_SPEC_MAX):
            errors.append(f"its audio spec is {self.spec!r}: 0 to {AUDIO_SPEC_MAX}")
        for i, path in enumerate(self.paths):
            if not isinstance(path, ScenePath) or not 1 <= len(path.points) <= PATH_POINTS_MAX:
                errors.append(f"path {i} isn't a ScenePath of one to {PATH_POINTS_MAX} points")
        # Its pieces: lines of src/mod_foreign.def of this scene, their headers' roots and programs' draw segments
        lines = foreign_lines(mod)
        for p in self.foreign_pieces:
            kind = lines.get(p, (None,))[0]
            if kind != "MOD_FOREIGN_SCENE":
                errors.append(f"its piece {p} isn't a MOD_FOREIGN_SCENE line of {FOREIGN_DEFS}")
        facts = self.piece_facts(mod)
        scene_defs = facts[self.piece][1]
        if scene_defs is not None:
            for root in ("COLLISION", "LIGHT_SETTINGS", "LIGHT_SETTINGS_SIZE"):
                if root not in scene_defs:
                    errors.append(f"its scene file's piece {self.piece} has no {root} (its header, "
                                  f"{FOREIGN_HEADERS}/{self.piece}.h)")
        for i, room in enumerate(self.rooms):
            if isinstance(room, ForeignRoom) and facts[room.piece][1] is not None and not self.room_entries(i, mod):
                errors.append(f"room {i}'s piece {room.piece} has no ENTRY0_OPA_DL (its header)")
        drawn = sorted({s for _, _, d in facts.values() if d for s in d})
        missing = [s for s in drawn if s not in segs]
        if missing:
            errors.append("its pieces' lists call segment(s) " + ", ".join(f"0x{s:X}" for s in missing) + " at draw "
                          "time with no material of its setting them (a ForeignTint each: the game would follow a "
                          "pointer left from another scene)")
        if errors:
            raise ValueError(f"{name}: " + "; ".join(dict.fromkeys(errors)))
        return None

    def room_objects(self, index):
        """Room `index`'s object list as the generator writes it (its description's)"""
        return list(self.rooms[index].objects)

    def check_doors(self):
        """Its ways between rooms: of a kind the kit has (a hall, an opening, a hole: no door, shutter or boss door,
        whose doorway the generator would cut in walls it doesn't write), its rooms two of the scene's"""
        errors = []
        if len(self.doors) > DOORS_MAX:
            errors.append(f"{len(self.doors)} ways between rooms, past the game's {DOORS_MAX}")
        for i, d in enumerate(self.doors):
            what = f"way {i} (a {d.kind} at {d.pos})"
            if d.kind not in DOOR_KINDS or d.kind in DOORWAYS:
                errors.append(f"{what}: a scene of another game's pieces has a hall, an opening or a hole between its "
                              "rooms (its walls are the piece's: no doorway is cut)")
            elif len(d.rooms) != 2 or not all(_room_ok(r, self.rooms) for r in d.rooms) or d.rooms[0] == d.rooms[1]:
                errors.append(f"{what}: its rooms {d.rooms} aren't two of the scene's")
        return errors

    def unreachable(self):
        return Scene.unreachable(self)

    def room_triangles(self, index, written=False):
        return []

    def way_wall_errors(self):
        return []

    def doorway_errors(self):
        return []


def _scroll_errors(scroll, faces, texels=TEXTURE_SIZE):
    """A textured material's faces (a Scroll's, a Tiled's) whose texture coordinates wouldn't fit the game's vertices
    (s10.5: 1024 texels)"""
    from modelkit import planar_uv  # noqa: E402

    uv = planar_uv(scroll.size, texels)
    for face in faces:
        if max(max(abs(s), abs(t)) for s, t in uv(face)) >= 1024:
            return [f"over {1024 // texels} of its textures across ({scroll.size} units each): a bigger size, or "
                    "smaller faces"]
    return []


def _room_ok(room, rooms):
    return isinstance(room, int) and 0 <= room < len(rooms)


def _whole(p):
    """A point with each coordinate within a millionth of a whole number made that number (sin and cos of a right
    angle aren't quite 0 and 1)"""
    return tuple([r if abs(v - r) < 1e-6 else v for v, r in zip(p, map(round, p))])


def _face_normal(face):
    """A polygon's unit normal (Newell's: the way it faces, counter-clockwise seen from there), or None if it has none"""
    n = [0.0, 0.0, 0.0]
    for a, b in zip(face, face[1:] + face[:1]):
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    length = math.sqrt(sum(v * v for v in n))
    return None if length < 1e-9 else tuple(v / length for v in n)


def _cut(poly, axis, at):
    """Where a line across a convex polygon of (u, v) points meets it: the line u = `at` (axis 0, its (lo, hi) in v) or
    v = `at` (axis 1, its (lo, hi) in u), or None if it misses"""
    other = 1 - axis
    hits = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        if (a[axis] - at) * (b[axis] - at) <= 0 and a[axis] != b[axis]:
            t = (at - a[axis]) / (b[axis] - a[axis])
            hits.append(a[other] + t * (b[other] - a[other]))
        elif a[axis] == at:
            hits.append(a[other])
    return (min(hits), max(hits)) if hits else None


def _imported(what):
    """Whether a room's model part is an imported model (modelkit.imported_room's), drawn with its own materials"""
    from modelkit import Imported  # noqa: E402

    return isinstance(what, Imported)


def _imported_room(room):
    """Whether a room is drawn by an imported model (a part of its model is one): its walls are the model's"""
    return any(_imported(part[0]) for part in room.model)


def _in_convex(pt, poly, eps=1e-6):
    """Whether a point (u, v) is inside a convex polygon of (u, v) points (either winding), its edges counted in"""
    x, y = pt
    below = above = False
    for a, b in zip(poly, poly[1:] + poly[:1]):
        v = (b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0])
        if v < -eps:
            below = True
        if v > eps:
            above = True
    return not (below and above)


def _on_face(pt, face, tol):
    """Whether a world point lies on a convex face (within `tol` of its plane and of its outline)"""
    n = _face_normal(face)
    if n is None or abs(sum(n[k] * (pt[k] - face[0][k]) for k in range(3))) > tol:
        return False
    for a, b in zip(face, face[1:] + face[:1]):
        e = [b[k] - a[k] for k in range(3)]
        r = [pt[k] - a[k] for k in range(3)]
        c = (e[1] * r[2] - e[2] * r[1], e[2] * r[0] - e[0] * r[2], e[0] * r[1] - e[1] * r[0])
        if sum(c[k] * n[k] for k in range(3)) < -tol * math.sqrt(sum(v * v for v in e)):
            return False
    return True


def _face_box(face, n, tol):
    """A box (x0, y0, z0, x1, y1, z1) round a face (`n` its normal) holding every point _on_face(pt, face, tol) finds
    on it, or None if its outline isn't convex on its plane. The test lets a point `tol` off the face's plane and each
    edge's `tol` (more for an edge out of the plane: tol times its length over its length on the plane) beyond its
    edge's line; with every line pushed out by the most of those, a convex outline's corner of angle a moves that over
    sin(a / 2) out, and nowhere it lets a point by is further than that from the face. A millimetre's more covers the
    arithmetic"""
    dirs, push = [], tol
    for a, b in zip(face, face[1:] + face[:1]):
        e = [b[k] - a[k] for k in range(3)]
        along = sum(e[k] * n[k] for k in range(3))
        q = [e[k] - along * n[k] for k in range(3)]
        length, whole = math.sqrt(sum(v * v for v in q)), math.sqrt(sum(v * v for v in e))
        if length < 1e-6 * max(1.0, whole):
            return None  # (an edge with no length on the plane)
        dirs.append([v / length for v in q])
        push = max(push, tol * whole / length)
    turned, reach = 0.0, 0.0
    for i, w in enumerate(dirs):
        u = dirs[i - 1]
        s = (u[1] * w[2] - u[2] * w[1]) * n[0] + (u[2] * w[0] - u[0] * w[2]) * n[1] + (u[0] * w[1] - u[1] * w[0]) * n[2]
        if s < 0:
            return None  # (a corner turning the other way: not convex)
        turn = math.atan2(s, sum(u[k] * w[k] for k in range(3)))
        turned += turn
        if math.cos(turn / 2) < 1e-3:
            return None  # (a corner of no angle)
        reach = max(reach, push / math.cos(turn / 2))
    if abs(turned - 2 * math.pi) > 1e-6:
        return None  # (an outline round more than once)
    off = max(abs(sum(n[k] * (p[k] - face[0][k]) for k in range(3))) for p in face)
    m = reach + off + tol + 1e-3
    return tuple(min(p[k] for p in face) - m for k in range(3)) + tuple(max(p[k] for p in face) + m for k in range(3))


class _FaceFinder:
    """Whether a world point lies on any of a list of convex faces (_on_face's answer for each, `tol` its tolerance),
    asked of many points: each face's normal and edges worked out once, and a face tried only where its box
    (_face_box) holds the point, so a check asks it of thousands of points at the cost of a few faces each. Its answers
    are _on_face's exactly: the same arithmetic on the same numbers, and no face left out that could take the point"""

    HOLD = 0.01  # (holds(): how far inside each tolerance both points are)

    def __init__(self, faces, tol, _items=None):
        self.tol = tol
        if _items is not None:
            self.items = _items
            return
        self.items = []  # (box or None, normal, its first point, [(a, e, the edge's limit)])
        for face in faces:
            n = _face_normal(face)
            if n is None:
                continue  # (on no face without a normal)
            edges = []
            for a, b in zip(face, face[1:] + face[:1]):
                e = [b[k] - a[k] for k in range(3)]
                length = math.sqrt(sum(v * v for v in e))
                edges.append((a, e, -tol * length, -tol * length + self.HOLD * length + self.HOLD / 10))
            self.items.append((_face_box(face, n, tol), n, face[0], edges))

    def near(self, lo, hi):
        """The finder for points inside the box from `lo` to `hi` alone: its faces whose box meets it"""
        return _FaceFinder(None, self.tol, [it for it in self.items if it[0] is None or all(
            it[0][k] <= hi[k] and lo[k] <= it[0][k + 3] for k in range(3))])

    def on(self, pt):
        """Whether `pt` lies on one of the faces: any(_on_face(pt, face, tol) for face in faces)"""
        x, y, z = pt
        tol = self.tol
        for box, n, f0, edges in self.items:
            if box is not None and not (box[0] <= x <= box[3] and box[1] <= y <= box[4] and box[2] <= z <= box[5]):
                continue
            n0, n1, n2 = n
            if abs(n0 * (x - f0[0]) + n1 * (y - f0[1]) + n2 * (z - f0[2])) > tol:
                continue
            for a, e, limit, _ in edges:
                r0, r1, r2 = x - a[0], y - a[1], z - a[2]
                if (e[1] * r2 - e[2] * r1) * n0 + (e[2] * r0 - e[0] * r2) * n1 + (e[0] * r1 - e[1] * r0) * n2 < limit:
                    break
            else:
                return True
        return False

    def holds(self, *points):
        """Whether one of the faces holds every one of the points HOLD inside each of _on_face's tolerances (and a
        tenth of that more for the arithmetic's error): then every point between them (in their hull) is on it too,
        as _on_face finds it (its tests are linear in the point, so they hold between points that pass them by more
        than any error of its arithmetic or of a point's rounding to whole units: _whole)"""
        x0, x1 = min(p[0] for p in points), max(p[0] for p in points)
        y0, y1 = min(p[1] for p in points), max(p[1] for p in points)
        z0, z1 = min(p[2] for p in points), max(p[2] for p in points)
        plane = self.tol - self.HOLD
        for box, n, f0, edges in self.items:
            if box is not None and not (box[0] <= x0 and x1 <= box[3] and box[1] <= y0 and y1 <= box[4] and
                                        box[2] <= z0 and z1 <= box[5]):
                continue
            n0, n1, n2 = n
            held = True
            for x, y, z in points:
                if abs(n0 * (x - f0[0]) + n1 * (y - f0[1]) + n2 * (z - f0[2])) > plane:
                    held = False
                    break
                for a, e, _, inside in edges:
                    r0, r1, r2 = x - a[0], y - a[1], z - a[2]
                    if (e[1] * r2 - e[2] * r1) * n0 + (e[2] * r0 - e[0] * r2) * n1 + (e[0] * r1 - e[1] * r0) * n2 < inside:
                        held = False
                        break
                if not held:
                    break
            if held:
                return True
        return False


def _in_triangle(pt, tri):
    """Whether a point (x, y) is inside a triangle of three (x, y), its edges counted in"""
    x, y = pt
    d = [(b[0] - a[0]) * (y - a[1]) - (b[1] - a[1]) * (x - a[0]) for a, b in zip(tri, tri[1:] + tri[:1])]
    return not (any(v < -1e-6 for v in d) and any(v > 1e-6 for v in d))


def floor_under(triangles, pos):
    """(its height, its extras) of the highest floor at or below `pos` (within 50 units above it), or None"""
    best = None
    x, y, z = pos
    for (a, b, c), n, extra in triangles:
        if n[1] <= 0.5:
            continue
        d0 = (b[0] - a[0]) * (z - a[2]) - (b[2] - a[2]) * (x - a[0])
        d1 = (c[0] - b[0]) * (z - b[2]) - (c[2] - b[2]) * (x - b[0])
        d2 = (a[0] - c[0]) * (z - c[2]) - (a[2] - c[2]) * (x - c[0])
        if (d0 < 0 or d1 < 0 or d2 < 0) and (d0 > 0 or d1 > 0 or d2 > 0):
            continue
        h = a[1] - (n[0] * (x - a[0]) + n[2] * (z - a[2])) / n[1]
        if h <= y + 50 and (best is None or h > best[0]):
            best = (h, extra)
    return best


def collision_nodes(col):
    """(at most how many nodes the scene's polygons take, how many the game has room for), as BgCheck_Allocate lays
    out a scene's static collision (z_bgcheck.c): each polygon in every cell its box touches. The room is the game's
    own number: read in the emulator on the normal route's eight scenes with these 16 x 4 x 16 cells, it equalled
    polyNodes.max in all eight (and with a scene's own cells and memory, Termina Field's and Great Bay Coast's too).
    The node count is an upper bound, 5 to 90 percent over the game's count in those scenes, never under."""
    lo, hi = col.bounds
    lengths = []
    for k in range(3):
        length = max(int((hi[k] - lo[k]) / SUBDIVISIONS[k]) + 1, SUBDIVISION_MIN)
        lengths.append(length)
    nodes = 0
    for pts, _, _ in col.triangles:
        cells = 1
        for k in range(3):
            d0, d1 = min(p[k] for p in pts) - lo[k], max(p[k] for p in pts) - lo[k]
            s0, s1 = int(d0 / lengths[k]), int(d1 / lengths[k])
            if int(d0) % lengths[k] < SUBDIVISION_OVERLAP and s0 > 0:
                s0 -= 1
            if lengths[k] - SUBDIVISION_OVERLAP < int(d1) % lengths[k] and s1 < SUBDIVISIONS[k] - 1:
                s1 += 1
            cells *= min(s1, SUBDIVISIONS[k] - 1) - min(s0, SUBDIVISIONS[k] - 1) + 1
        nodes += cells
    taken = (SUBDIVISIONS[0] * SUBDIVISIONS[1] * SUBDIVISIONS[2] * 6 + col.polys + 1000 * 4 + 544 * 16 + 512 * 6
             + 0x1470)
    return nodes, (COLLISION_MEMORY - taken) // 4


def load_description(path):
    """A scene's description, tools/scenes/<name>.py: the Scene its scene() returns"""
    import importlib.util  # noqa: E402

    path = Path(path)
    spec = importlib.util.spec_from_file_location(f"scene_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not hasattr(module, "scene"):
        raise ValueError(f"{path}: no scene() (it returns the scene's Scene)")
    return module.scene()


def _s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


def _rot(deg, flags):
    """An actor entry's rotation (degrees, the game's ActorEntry format: rotation << 7 | flags) as an s16"""
    return _s16(((int(deg) % 360) << 7) | flags)


# Player's own cutscenes (Play_AssignPlayerCsIdsFromScene: an item's, the ocarina's, the Song of Soaring's warp, a
# death, a revive, a mask's change...), each a CutsceneEntry with a global camera (CS_CAM_ID_GLOBAL_*), chained by
# their additionalCsId from the spawns' cutscene (an ActorEntry's rot.y low 7 bits). Every scene of the game's has
# them; a scene without them leaves playerCsIds CS_ID_NONE, and what waits on one never goes on (the Song of Soaring's
# warp, En_Test7, kills itself in Init and leaves Link in its cutscene action for good: seen played in the Temple of
# Time). Derived numbers: (priority, csCamId, endCam, letterboxSize), the game's own in every scene that has them
PLAYER_CUTSCENES = ((700, "CS_CAM_ID_GLOBAL_ITEM_OCARINA", 0, 27), (600, "CS_CAM_ID_GLOBAL_ITEM_GET", 0, 27),
                    (700, "CS_CAM_ID_GLOBAL_ITEM_BOTTLE", 1, 27), (700, "CS_CAM_ID_GLOBAL_ITEM_SHOW", 0, 27),
                    (500, "CS_CAM_ID_GLOBAL_WARP_PAD_MOON", 0, 32), (400, "CS_CAM_ID_GLOBAL_MASK_TRANSFORMATION", 1, 32),
                    (100, "CS_CAM_ID_GLOBAL_DEATH", 0, 32), (200, "CS_CAM_ID_GLOBAL_REVIVE", 0, 32),
                    (800, "CS_CAM_ID_GLOBAL_SONG_WARP", 0, 32))
PLAYER_CUTSCENE_HEAD = 0  # The spawns' cutscene: the chain's first
CS_INDEX_MAX = 0x7F  # An actor entry's cutscene is its rotation's low 7 bits, 0x7F none


def cutscene_count(scene):
    """How many entries the scene's cutscene list has: Player's own and its actors' (Place.cs)"""
    actors = scene.actor_cutscenes() if hasattr(scene, "actor_cutscenes") else []
    return len(PLAYER_CUTSCENES) + sum(len(p.cs) for _, p, _ in actors)


def player_cutscenes_c(name, scene=None):
    """The scene's cutscene list: Player's own (PLAYER_CUTSCENES), chained from the spawns' (PLAYER_CUTSCENE_HEAD),
    then its actors' own (Place.cs: Cutscene), each chain's entries naming the next"""
    actors = scene.actor_cutscenes() if scene is not None and hasattr(scene, "actor_cutscenes") else []
    out = ["// Player's own cutscenes (the ocarina's, an item's, the Song of Soaring's warp, a death...), chained from",
           "// the spawns' (their rotation's cutscene, PLAYER_CUTSCENE_HEAD): the game finds them there for him"]
    if actors:
        out += ["// (Play_AssignPlayerCsIdsFromScene), as in every scene of its own; then its actors' own (Place.cs), each",
                "// the camera the actor drives itself (csCamId -1), as the game's mini-bosses' are"]
    else:
        out += ["// (Play_AssignPlayerCsIdsFromScene), as in every scene of its own; no cutscene of the scene's"]
    out.append(f"CutsceneEntry {name}Cutscenes[] = {{")
    for i, (priority, cam, end_cam, letterbox) in enumerate(PLAYER_CUTSCENES):
        nxt = i + 1 if i + 1 < len(PLAYER_CUTSCENES) else "CS_ID_NONE"
        out.append(f"    {{ {priority}, -1, {cam}, CS_SCRIPT_ID_NONE, {nxt}, CS_END_SFX_NONE, 255, 0, {end_cam}, "
                   f"{letterbox} }},")
    for room, p, at in actors:
        for k, c in enumerate(p.cs):
            nxt = at + k + 1 if k + 1 < len(p.cs) else "CS_ID_NONE"
            sfx = "CS_END_SFX_CORRECT_CHIME" if c.chime else "CS_END_SFX_NONE"
            out.append(f"    {{ {c.priority}, {c.length}, -1, CS_SCRIPT_ID_NONE, {nxt}, {sfx}, 255, {c.hud}, "
                       f"{c.end_cam}, {c.letterbox} }}, // {at + k}: room {room}'s {p.actor}"
                       + (", its next" if k else ""))
    return out + ["};", ""]


def _params(p):
    return str(_s16(p)) if isinstance(p, int) else str(p)


def _generated(what, source):
    return [f"// Generated by tools/gen_scenes.py from {source}; edit that instead of this file.", f"// {what}"]


def scene_c(name, scene):
    """The scene file's C (src/scenes/<name>/<name>.c): its header first, the file's first bytes (the game runs it
    from the file's start), then what it names: the spawns, the entrance list, the rooms, the collision with its camera
    and exits, the light (one setting, or the 20 of a light through the day), the exits, its sky, its region, its
    animated materials, and a cutscene list of Player's own (player_cutscenes_c: the game's manager keeps the scene
    before's otherwise); a scene of another game's pieces is foreign_scene_c's"""
    if getattr(scene, "foreign", False):
        return foreign_scene_c(name, scene)
    col = scene.check(name)
    lights = scene.light_settings()
    materials = scene.materials()
    rooms = [f"{name}_room_{i:02}" for i in range(len(scene.rooms))]
    out = _generated(f"The scene {name}: {scene.about}", f"tools/scenes/{name}.py")
    out += ["// Segment 2: its header is the file's first bytes, and nothing of it is const (IDO would put that in",
            "// .rodata, after the header's .data): tools/check_scenes.py reads the object to see it.", "",
            '#include "global.h"', '#include "command_macros_base.h"', ""]
    out += [f"DECLARE_ROM_SEGMENT({r})" for r in rooms]
    out += ["", f"extern ActorEntry {name}Spawns[];", f"extern EntranceEntry {name}Entrances[];",
            f"extern RomFile {name}Rooms[];", f"extern CollisionHeader {name}Col;",
            f"extern EnvLightSettings {name}Lights[];", f"extern u16 {name}Exits[];",
            f"extern CutsceneEntry {name}Cutscenes[];"]
    if scene.doors:
        out.append(f"extern TransitionActorEntry {name}Doors[];")
    if materials:
        out.append(f"extern AnimatedMaterial {name}Materials[];")
    if scene.paths:
        out.append(f"extern Path {name}Paths[];")
    out += ["", f"SceneCmd {name}Header[] = {{",
            f"    SCENE_CMD_SOUND_SETTINGS({scene.spec}, {scene.ambience}, {scene.music}),",
            f"    SCENE_CMD_ROOM_LIST({len(rooms)}, {name}Rooms),"]
    if scene.doors:
        out.append(f"    SCENE_CMD_TRANSITION_ACTOR_LIST({len(scene.doors)}, {name}Doors),")
    out += [f"    SCENE_CMD_COL_HEADER(&{name}Col),",
            f"    SCENE_CMD_ENTRANCE_LIST({name}Entrances),",
            f"    SCENE_CMD_SPECIAL_FILES(NAVI_QUEST_HINTS_NONE, {scene.keep}),",
            f"    SCENE_CMD_SPAWN_LIST({len(scene.spawns)}, {name}Spawns),",
            f"    SCENE_CMD_SKYBOX_SETTINGS(0, {'SKYBOX_NORMAL_SKY' if scene.outdoor else 'SKYBOX_NONE'}, "
            f"{scene.sky if scene.outdoor else 0}, {'LIGHT_MODE_TIME' if scene.lit() else 'LIGHT_MODE_SETTINGS'}),",
            f"    SCENE_CMD_EXIT_LIST({name}Exits),",
            f"    SCENE_CMD_ENV_LIGHT_SETTINGS({len(lights)}, {name}Lights),"]
    if scene.region is not None:
        out.append("    SCENE_CMD_SET_REGION_VISITED(),")
    if materials:
        out.append(f"    SCENE_CMD_ANIMATED_MATERIAL_LIST({name}Materials),")
    if scene.paths:
        out.append(f"    SCENE_CMD_PATH_LIST({name}Paths),")
    out += [f"    SCENE_CMD_ACTOR_CUTSCENE_LIST({cutscene_count(scene)}, {name}Cutscenes),",
            "    SCENE_CMD_END(),", "};", ""]
    out += ["// Link's spawns (each an entrance's: ENTRANCE(scene, spawn)), facing the way given"]
    out += [f"ActorEntry {name}Spawns[] = {{"]
    for i, s in enumerate(scene.spawns):
        out.append(f"    {{ ACTOR_PLAYER, {{ {s.pos[0]}, {s.pos[1]}, {s.pos[2]} }}, {{ 0, {_rot(s.yaw, PLAYER_CUTSCENE_HEAD)}, 0 }}, "
                   f"PLAYER_PARAMS(0xFF, {s.mode}) }}, // {i}: facing {s.yaw % 360} degrees, room {s.room}")
    out += ["};", "", f"EntranceEntry {name}Entrances[] = {{"]
    out += [f"    {{ {i}, {s.room} }}," for i, s in enumerate(scene.spawns)]
    out += [f"    {{ 0, {scene.spawns[0].room} }}, // entrance {i}: spawn 0's"
            for i in range(len(scene.spawns), getattr(scene, "entrances", 0))]
    out += ["};", "", f"RomFile {name}Rooms[] = {{"]
    out += [f"    ROM_FILE({r})," for r in rooms]
    out += ["};", "", "// Where its floors' exits lead, from exit 1: 0xFFFF back through the door Link came in by"]
    out += [f"u16 {name}Exits[] = {{"] + [f"    {e}, // exit {i}" for i, e in enumerate(scene.exits, 1)] + ["};", ""]
    if scene.lit():
        out += ["// Its light through the day (LIGHT_MODE_TIME): the game's 20 settings, which it blends by the clock and",
                "// the day (setting n is the time of day n % 4: dawn, day, dusk, night), each: ambient, two lights (their",
                "// directions the sun's, from the clock), fog, fog's start, far plane"]
    else:
        out += ["// Its light, the same all day (LIGHT_MODE_SETTINGS): ambient, two lights, fog, fog's start, far plane"]
    out += [f"EnvLightSettings {name}Lights[] = {{"]
    for i, light in enumerate(lights):
        out.append("    { " + ", ".join("{ " + ", ".join(str(v) for v in c) + " }"
                                     for c in (light.ambient, light.dir1, light.colour1, light.dir2, light.colour2,
                                               light.fog))
                   + f", (1 << 10) | {light.fog_near}, {light.z_far} }},"
                   + (f" // {i}: {('dawn', 'day', 'dusk', 'night')[i % 4]}" if scene.lit() else ""))
    out += ["};", ""]
    if materials:
        out += materials_c(name, scene)
    out += tiled_c(name, scene)
    if scene.paths:
        out += paths_c(name, scene)
    out += player_cutscenes_c(name, scene)
    if scene.doors:
        out += ["// The ways between its rooms (the game's transition actors): each side's room (side 0 behind it, on",
                "// its local -z; side 1 the room it faces) with the camera for going through (-1: the game's door",
                "// camera), its actor, place, rotation (degrees << 7, its cutscene 0x7F: none) and params (the game",
                "// puts its index in the list above their low 10 bits). The game sizes its room buffer from the rooms",
                "// these join",
                f"TransitionActorEntry {name}Doors[] = {{"]
        for i, d in enumerate(scene.doors):
            if key_lock(d.lock) is not None:
                lock = (f", locked: the {'boss' if d.kind == 'boss' else 'small'} key opens it, switch flag "
                        f"0x{key_lock(d.lock):02X} keeping it open")
            elif d.lock == "clear":
                lock = ", barred until the room it faces is cleared"
            elif isinstance(d.lock, int):
                lock = f", barred until switch flag 0x{d.lock:02X}"
            else:
                lock = ""
            out.append(f"    {{ {{ {{ {d.rooms[0]}, -1 }}, {{ {d.rooms[1]}, -1 }} }}, {DOOR_KINDS[d.kind][0]}, "
                       f"{{ {d.pos[0]}, {d.pos[1]}, {d.pos[2]} }}, {_rot(d.yaw, 0x7F)}, 0x{d.params():04X} }}, "
                       f"// {i}: a {d.kind}{lock}, rooms {d.rooms[0]} and {d.rooms[1]}, facing {d.yaw % 360} degrees")
        out += ["};", ""]
    out += ["// Its cameras: one a room, which its floors name (camera n is room n's)",
            f"BgCamInfo {name}Cameras[] = {{"]
    out += [f"    {{ {scene.room_camera(i)}, 0, NULL }}, // room {i}" for i in range(len(scene.rooms))]
    out += ["};", ""]
    out += ["// Its collision: every room's, as one (the game's static collision), exits on their floors, doorways",
            "// walled", col.text]
    return "\n".join(out)


def room_actors(scene, index):
    """Room `index`'s actor list as the generator writes it: the clock (En_Test4) first, then the room's own (Place).
    Every room's list has the clock, a dungeon's too, so that no list is empty: a room's list command zeroes the
    half-day the game's actors read (play->actorCtx.halfDaysBit, Scene_CommandActorList, z_scene.c:185-189), and only
    the game's pass over a list with an entry gives it back (Actor_InitHalfDaysBit, in Actor_SpawnSetupActors's
    `numSetupActors > 0`, z_actor.c:2557-2591). In a room with an empty list every half-day test fails until another
    room's list is passed over: a loading hall kills itself on its first update (EnHoll_VisibleIdle,
    z_en_holl.c:151-159) and a wooden door reads shut, with a message that doesn't exist (EnDoor_Idle,
    z_en_door.c:511-536). The clock is one of a kind, so the list's goes at once where one is up already
    (EnTest4_Init, z_en_test4.c:339-341): the game's own in a dungeon, spawned as the scene starts
    (z_play.c:2319-2322), and the first room's in a scene's later rooms. And a room has a list at all, because
    without one the room before's (play->setupActorList, kept from room to room) would be read again at the next dawn"""
    return [Place("ACTOR_EN_TEST4", (0, 0, 0))] + list(scene.rooms[index].places)


def paths_c(name, scene):
    """Its path list (SCENE_CMD_PATH_LIST): a Path a path (its count and points), then each one's points, after the
    list, so a reader of the list (scenekit.path_list, tools/kit.py room) stops where they begin: the list has no
    length"""
    out = ["// Its paths (SCENE_CMD_PATH_LIST), in its description's order: path n is MODPATH_SCENE(n) for a person's",
           "// hours (src/mod_schedule.h). Each one's count and points (world units, in the order they're walked)"]
    out += [f"extern Vec3s {name}PathPoints{i}[];" for i in range(len(scene.paths))]
    out += [f"Path {name}Paths[] = {{"]
    out += [f"    {{ {len(p.points)}, ADDITIONAL_PATH_INDEX_NONE, 0, {name}PathPoints{i} }}, // path {i}"
            for i, p in enumerate(scene.paths)]
    out += ["};", ""]
    for i, p in enumerate(scene.paths):
        out += [f"Vec3s {name}PathPoints{i}[] = {{"]
        out += [f"    {{ {x}, {y}, {z} }}," for x, y, z in p.points]
        out += ["};", ""]
    return out


def room_c(name, scene, index, checked=False):
    """A room file's C (src/scenes/<name>/<name>_room_NN.c): its header first, then its shape, its actors (room_actors:
    the clock, En_Test4, first in every room, then the room's own) and objects, and its model: drawn with its light
    baked in (a Light) or lit by the game's lights (a DayLight), its animated materials' parts after the rest, then its
    imported models' (modelkit.imported_room: their own materials and textures, their light baked in as the room's
    is), the see-through ones in a second display list drawn after the scene's solid faces; a room of a scene of
    another game's pieces is foreign_room_c's. `checked`: the scene's been checked since it was last changed"""
    from modelkit import LIT_OPA, SHADED_OPA, Mesh, imported_dl, material  # noqa: E402

    if getattr(scene, "foreign", False):
        return foreign_room_c(name, scene, index)

    if not checked:
        scene.check(name)
    room = scene.rooms[index]
    objects = scene.room_objects(index)  # (a boss door's object at its head: Scene.room_objects)
    r = f"{name}_room_{index:02}"
    places = room_actors(scene, index)
    mesh = Mesh(f"{r}Vtx")
    model = scene.room_model(index)  # (its walls on a way's plane stood apart: Scene.stood)
    plain = [part for part in model if not isinstance(part[0], MATERIAL_KINDS + (Tiled,)) and not _imported(part[0])]
    if scene.lit():
        dl = material(LIT_OPA) + mesh.lit_dl(plain)
    else:
        dl = material(SHADED_OPA) + mesh.shaded_dl(plain, scene.light.shade)
    dl += _tiled_dl(name, scene, [part for part in model if isinstance(part[0], Tiled)], mesh)
    xlu, textures = [], []
    for what, faces in [(part[0], part[1]) for part in model if isinstance(part[0], MATERIAL_KINDS)]:
        lines = _material_dl(r, scene, what, faces, mesh, textures)
        (xlu if what.alpha() < 255 else dl).extend(lines)
    model_data = []
    for n, part in enumerate([p for p in model if _imported(p[0])]):
        opa, see, data = imported_dl(part[0], mesh, f"{r}Model{n}", None if scene.lit() else scene.light.shade)
        dl.extend(opa)
        xlu.extend(see)
        model_data += data
    out = _generated(f"Room {index} of the scene {name}: {scene.about}", f"tools/scenes/{name}.py")
    out += ["// Segment 3: its header is the file's first bytes, and nothing of it is const (IDO would put that in",
            "// .rodata, after the header's .data): tools/check_scenes.py reads the object to see it.", "",
            '#include "global.h"', '#include "command_macros_base.h"',
            '#include "mod_solid.h" // A solid piece in its actors: MODSOLID_PARAMS',
            '#include "mod_enemy.h" // An enemy in its actors: MODENEMY_PARAMS', "",
            f"extern RoomShapeNormal {r}Shape;", f"extern RoomShapeDListsEntry {r}DLists[];",
            f"extern ActorEntry {r}Actors[];", f"extern Gfx {r}DL[];", f"extern Vtx {r}Vtx[];"]
    if xlu:
        out.append(f"extern Gfx {r}XluDL[];")
    out += [f"extern u64 {r}Tex_{kind}[];" for kind in textures]
    out += [f"extern u64 {name}Tiled_{kind}[]; // (the scene's file has it: segment 2)" for kind in
            dict.fromkeys(part[0].texture for part in model if isinstance(part[0], Tiled))]
    out += [f"extern u64 {name}Filled_{hole}[]; // (and this hole)" for hole in
            dict.fromkeys(part[0].name for part in model if isinstance(part[0], Filled))]
    out += [f"extern u64 {data_name}[];" for data_name, _, _ in model_data]
    if objects:
        out.append(f"extern s16 {r}Objects[];")
    out += ["", f"SceneCmd {r}Header[] = {{",
            f"    SCENE_CMD_ROOM_BEHAVIOR({room.kind}, ROOM_ENV_DEFAULT, LENS_MODE_SHOW_ACTORS, false, false, false),",
            f"    SCENE_CMD_SKYBOX_DISABLES({'false, false' if scene.outdoor else 'true, true'}),",
            f"    SCENE_CMD_TIME_SETTINGS(0xFF, 0xFF, {room.time_speed}),",
            f"    SCENE_CMD_ECHO_SETTINGS({room.echo}),",
            f"    SCENE_CMD_ROOM_SHAPE(&{r}Shape),"]
    if objects:
        out.append(f"    SCENE_CMD_OBJECT_LIST({len(objects)}, {r}Objects),")
    out += [f"    SCENE_CMD_ACTOR_LIST({len(places)}, {r}Actors),", "    SCENE_CMD_END(),", "};", ""]
    out += [f"RoomShapeNormal {r}Shape = {{ {{ ROOM_SHAPE_TYPE_NORMAL }}, 1, {r}DLists, {r}DLists + 1 }};", "",
            f"RoomShapeDListsEntry {r}DLists[] = {{", f"    {{ {r}DL, {r + 'XluDL' if xlu else 'NULL'} }},", "};", ""]
    out += ["// Its actors: rotations in degrees, each `rotation << 7 | flags` (x's and z's flags its half-days, 0 all",
            "// of them; y's its cutscene, 0x7F none), as the game's own lists have them. The clock first in every",
            "// room (one of a kind: where one is up, this one goes at once), so no list is empty: the list's command",
            "// zeroes the half-day, and only the game's pass over a list with an entry gives it back",
            f"ActorEntry {r}Actors[] = {{"]
    for p in places:
        half = p.half_days
        cs = scene.place_cs(p) if hasattr(scene, "place_cs") else 0x7F
        rot = (_rot(p.rot[0], (half >> 7) & 7), _rot(p.rot[1], cs), _rot(p.rot[2], half & 0x7F))
        raw = getattr(p, "raw", "")
        out.append(f"    {{ {entry_actor(p)}, {{ {p.pos[0]}, {p.pos[1]}, {p.pos[2]} }}, "
                   f"{{ {rot[0]}, {rot[1]}, {rot[2]} }}, {_params(p.params)} }}, "
                   f"// rot ({p.rot[0]}, {p.rot[1]}, {p.rot[2]}{f' plain ({raw})' if raw else ''})"
                   + (f", half-days 0x{half:03X}" if half else "") + (f", cutscene {cs}" if cs != 0x7F else ""))
    out += ["};", ""]
    if objects:
        out += [f"s16 {r}Objects[] = {{", "    " + ", ".join(objects) + ",", "};", ""]
    if scene.lit():
        out += ["// Its model: lit by the game's lights (the scene's light through the day), its vertices' normals"]
    else:
        out += ["// Its model: unlit, its light baked into the vertices' colours (the scene's Light)"]
    out += [f"Gfx {r}DL[] = {{"] + dl + ["    gsSPEndDisplayList(),", "};", ""]
    if xlu:
        out += ["// Its see-through faces (animated materials with alpha), drawn after the scene's solid ones",
                f"Gfx {r}XluDL[] = {{"] + xlu + ["    gsSPEndDisplayList(),", "};", ""]
    out += [f"Vtx {r}Vtx[] = {{"] + mesh.vtx + ["};", ""]
    for kind in textures:
        from texkit import emit_ia8, surface_texture  # noqa: E402

        out += [f"// The {kind} texture its scrolling material draws (32 x 32, I8: tools/texkit.py)",
                emit_ia8(f"{r}Tex_{kind}", surface_texture(kind, TEXTURE_SIZE), TEXTURE_SIZE, TEXTURE_SIZE, "")]
    for data_name, raw, what in model_data:
        from texkit import emit_bytes  # noqa: E402

        out.append(emit_bytes(data_name, raw, "", f"An imported model's texture: {what}"))
    return "\n".join(out)


def _tiled_dl(name, scene, parts, mesh):
    """A room's still materials (Tiled), after its plain faces: each texture loaded once (the scene's file has it), then
    its parts, each face's colour brightened by the texture's mean (texkit.tiled_mean) and its light baked in (or its
    colour the primitive's, lit by the game's lights)"""
    from modelkit import material, planar_uv  # noqa: E402
    from texkit import tiled_mean  # noqa: E402

    if not parts:
        return []
    geometry = "G_ZBUFFER | G_SHADE | G_CULL_BACK | G_FOG | " + ("G_LIGHTING | " if scene.lit() else "") + \
        "G_SHADING_SMOOTH"
    lines = material(("G_RM_FOG_SHADE_A, G_RM_AA_ZB_OPA_SURF2",
                      "TEXEL0, 0, SHADE, 0, 0, 0, 0, 1, COMBINED, 0, PRIMITIVE, 0, 0, 0, 0, COMBINED", geometry))
    lines[1] = "    gsSPTexture(0xFFFF, 0xFFFF, 0, G_TX_RENDERTILE, G_ON),"
    if not scene.lit():
        lines.append("    gsDPSetPrimColor(0, 0, 255, 255, 255, 255), // (the colour is the vertices')")
    load = "G_IM_FMT_I, {0}, {0}, 0, G_TX_NOMIRROR | G_TX_WRAP, G_TX_NOMIRROR | G_TX_WRAP, 6, 6, G_TX_NOLOD, " \
        "G_TX_NOLOD),".format(TILED_SIZE)

    def faces_of(what, faces, colour, whole=1):
        uv = planar_uv(what.size, TILED_SIZE, whole)
        if scene.lit():
            return mesh._emit_batches([(colour, faces)], True, None, None, uv)
        return mesh._emit_batches([(colour, faces)], False, None, scene.light.shade, uv)

    plain = [p for p in parts if not isinstance(p[0], Filled)]
    for kind in dict.fromkeys(part[0].texture for part in plain):
        lift = 1.0 / tiled_mean(kind)
        lines.append(f"    gsDPLoadTextureBlock_4b({name}Tiled_{kind}, {load}")
        for what, faces in [(p[0], p[1]) for p in plain if p[0].texture == kind]:
            lines += faces_of(what, faces, tuple(min(255, round(c * lift)) for c in what.colour))
    filled = [p for p in parts if isinstance(p[0], Filled)]
    for hole in dict.fromkeys(part[0].name for part in filled):
        first = next(p[0] for p in filled if p[0].name == hole)
        at = first.size8 // 8 - first.commands
        c = first.mean
        lines += [f"    gsDPLoadTextureBlock_4b({name}Tiled_{first.texture}, {load}",
                  f"    gsDPSetPrimColor(0, 0, {c[0]}, {c[1]}, {c[2]}, 255), // (the stand-in's)",
                  f"    gsSPDisplayList((Gfx*)&{name}Filled_{hole}[{at}]), // (its own, once it's filled in)"]
        for what, faces in [(p[0], p[1]) for p in filled if p[0].name == hole]:
            lines += faces_of(what, faces, None if scene.lit() else what.colour, what.whole)
    if filled:
        lines.append("    gsDPSetTextureLUT(G_TT_NONE),")
    return lines


def _material_dl(r, scene, what, faces, mesh, textures):
    """An animated material's faces in room `r`'s model: its setup (a Scroll's texture loaded, then its segment, which
    moves the texture; a Pulse's segment, which sets the colour), then the faces, lit or with their light baked in"""
    from modelkit import material, planar_uv  # noqa: E402

    xlu = what.alpha() < 255
    blend = "G_RM_FOG_SHADE_A, " + ("G_RM_AA_ZB_XLU_SURF2" if xlu else "G_RM_AA_ZB_OPA_SURF2")
    geometry = "G_ZBUFFER | G_SHADE | G_CULL_BACK | G_FOG | " + ("G_LIGHTING | " if scene.lit() else "") + \
        "G_SHADING_SMOOTH"
    segment = scene.material_segment(what)
    shade = None if scene.lit() else scene.light.shade
    if isinstance(what, Scroll):
        if what.texture not in textures:
            textures.append(what.texture)
        lines = material((blend, "TEXEL0, 0, PRIMITIVE, 0, 0, 0, 0, PRIMITIVE, COMBINED, 0, SHADE, 0, 0, 0, 0, COMBINED",
                          geometry))
        lines[1] = "    gsSPTexture(0xFFFF, 0xFFFF, 0, G_TX_RENDERTILE, G_ON),"
        c = what.colour
        lines += [f"    gsDPLoadTextureBlock({r}Tex_{what.texture}, G_IM_FMT_I, G_IM_SIZ_8b, {TEXTURE_SIZE}, "
                  f"{TEXTURE_SIZE}, 0, G_TX_NOMIRROR | G_TX_WRAP, G_TX_NOMIRROR | G_TX_WRAP, 5, 5, G_TX_NOLOD, "
                  "G_TX_NOLOD),",
                  f"    gsDPSetPrimColor(0, 0, {c[0]}, {c[1]}, {c[2]}, {c[3]}),",
                  f"    gsSPDisplayList(0x{segment:02X}000000), // its scroll (the scene's animated material "
                  f"{segment - 8}: the texture's place this frame)"]
        return lines + mesh.textured_dl(faces, planar_uv(what.size, TEXTURE_SIZE), lit=scene.lit(), shade=shade)
    lines = material((blend, "PRIMITIVE, 0, SHADE, 0, 0, 0, 0, PRIMITIVE, 0, 0, 0, COMBINED, 0, 0, 0, COMBINED",
                      geometry))
    lines += [f"    gsSPDisplayList(0x{segment:02X}000000), // its colour (the scene's animated material "
              f"{segment - 8}: this frame's)"]
    if shade is not None:
        return lines + mesh._emit_batches([((255, 255, 255), faces)], False, None, shade)
    return lines + mesh._emit_batches([(None, faces)], True, None)


def tiled_c(name, scene):
    """The textures its rooms' still materials (Tiled) draw, each once: in the scene's file, which stays loaded while
    any of its rooms is, so a texture two rooms draw is kept once"""
    from texkit import emit_bytes, encode_texture, tiled_texture  # noqa: E402

    out = []
    for kind in scene.tiled_textures():
        data, _ = encode_texture("I4", [(v, v, v, 255) for v in tiled_texture(kind, TILED_SIZE)], TILED_SIZE,
                                 TILED_SIZE)
        out.append(emit_bytes(f"{name}Tiled_{kind}", data, "",
                              f"The {kind} texture its rooms' still material draws ({TILED_SIZE} x {TILED_SIZE}, I4: "
                              "tools/texkit.py)"))
    for hole, what in scene.filled_textures().items():
        out += [f"// The hole for {hole}, a texture of another game's and the commands that load it (Filled), then its end",
                f"u64 {name}Filled_{hole}[{what.size8 // 8} + 1] = {{", "    " + "0, " * (what.size8 // 8) +
                "0xDF00000000000000,", "};"]
    return out


def materials_c(name, scene):
    """The scene's animated materials (SCENE_CMD_ANIMATED_MATERIAL_LIST): each one's params, then the list, entry n
    setting segment n + 8 (AnimatedMat_DrawMain: its segment n + 1, the last one's negative)"""
    materials = scene.materials()
    out = ["// Its animated materials (its line's draw config SCENE_DRAW_CFG_MAT_ANIM runs them every frame): each sets a",
           "// segment its rooms' models call where it's drawn, a scrolling texture's place or a colour"]
    entries = []
    for i, m in enumerate(materials):
        seg = f"{name}Material{i}"
        if isinstance(m, ForeignTint):
            seg = f"{name}Material{m.segment - 8}"
            env = f"{seg}Env" if m.env is not None else "NULL"
            p = m.prim + (255,) * (4 - len(m.prim))
            out += [f"// Segment 0x{m.segment:02X}: the colour the other game's draw config set on it (one key)",
                    f"F3DPrimColor {seg}Prim[] = {{", f"    {{ {p[0]}, {p[1]}, {p[2]}, {p[3]}, 0 }},", "};"]
            if m.env is not None:
                out += [f"F3DEnvColor {seg}Env[] = {{", "    { " + ", ".join(str(v) for v in m.env) + " },", "};"]
            out += [f"AnimatedMatColorParams {seg}[] = {{", f"    {{ 1, 1, {seg}Prim, {env}, NULL }},", "};"]
            last = i == len(materials) - 1
            entries.append(f"    {{ {-(m.segment - 7) if last else m.segment - 7}, {MAT_COLOR}, {seg} }}, "
                           f"// segment 0x{m.segment:02X}" + (" (the last: its segment negative)" if last else ""))
            continue
        if isinstance(m, Scroll):
            out += [f"// {i} (segment 0x{8 + i:02X}): {m.texture}, moving ({m.speed[0]}, {m.speed[1]}) quarter texels a "
                    "frame",
                    f"AnimatedMatTexScrollParams {seg}[] = {{", f"    {{ {m.speed[0]}, {m.speed[1]}, {TEXTURE_SIZE}, "
                    f"{TEXTURE_SIZE} }},", "};"]
            kind = 0
        else:
            frames = m.keyframes()
            colours = m.colours + m.colours[:1]
            out += [f"// {i} (segment 0x{8 + i:02X}): {len(m.colours)} colours, round in {m.frames} frames",
                    f"F3DPrimColor {seg}Colours[] = {{"]
            out += [f"    {{ {c[0]}, {c[1]}, {c[2]}, {c[3]}, 0 }}," for c in colours]
            out += ["};", f"u16 {seg}Frames[] = {{", "    " + ", ".join(str(f) for f in frames) + ",", "};",
                    f"AnimatedMatColorParams {seg}[] = {{",
                    f"    {{ {m.frames}, {len(frames)}, {seg}Colours, NULL, {seg}Frames }},", "};"]
            kind = 3
        last = i == len(materials) - 1
        entries.append(f"    {{ {-(i + 1) if last else i + 1}, {kind}, {seg} }}, // segment 0x{8 + i:02X}"
                       + (" (the last: its segment negative)" if last else ""))
    out += [f"AnimatedMaterial {name}Materials[] = {{"] + entries + ["};", ""]
    return out


def _hole_expr(piece, define, kind):
    """A place in a piece's hole as a static initialiser: the hole's symbol plus the root's offset (its header's
    define), the pointer the link gives at the file's segment, which the patcher's base op keeps true once filled"""
    return f"({kind}*)((u8*)gMod{pascal_name(piece)} + FOREIGN_{piece.upper()}_{define})"


def _hole_line(piece, size):
    """A piece's hole: the last thing in its file, of its line's size (tools/check_foreign.py checks it)"""
    return f"u64 gMod{pascal_name(piece)}[0x{size:X} / 8] = {{ 0 }};"


def _foreign_sizes(scene, name):
    facts = scene.piece_facts()
    for p, (size, defines, _) in facts.items():
        if size is None:
            raise ValueError(f"{name}: its piece {p} isn't a line of {FOREIGN_DEFS}")
        if defines is None:
            raise ValueError(f"{name}: its piece {p} has no header yet ({FOREIGN_HEADERS}/{p}.h: tools/foreign.py write "
                             f"{scene.piece} with your ROM writes it)")
    return facts


def foreign_scene_c(name, scene):
    """A scene of another game's pieces' scene file (src/scenes/<name>/<name>.c): its header first, then the mod's own
    parts (the spawns, entrances, rooms, exits, the ways between rooms, the animated materials, the paths, an empty
    cutscene list), its collision and light settings the piece's (pointers into its hole), and the hole last"""
    scene.check(name)
    facts = _foreign_sizes(scene, name)
    piece = scene.piece
    rooms = [f"{name}_room_{i:02}" for i in range(len(scene.rooms))]
    materials = scene.materials()
    out = _generated(f"The scene {name}: {scene.about}", f"tools/scenes/{name}.py")
    out += ["// Segment 2: its header is the file's first bytes, and nothing of it is const (IDO would put that in",
            "// .rodata, after the header's .data): tools/check_scenes.py reads the object to see it. Its collision",
            f"// and light are the piece {piece}'s (src/mod_foreign.def), the hole at the end of the file that the",
            "// patcher fills from the player's own ROM, its pointers based on where the hole is: the scene is never",
            "// entered without it (the fill's onSceneEnter row, z_mod_foreign.c).", "",
            '#include "global.h"', '#include "command_macros_base.h"', f'#include "foreign/{piece}.h"', ""]
    out += [f"DECLARE_ROM_SEGMENT({r})" for r in rooms]
    out += ["", f"extern ActorEntry {name}Spawns[];", f"extern EntranceEntry {name}Entrances[];",
            f"extern RomFile {name}Rooms[];", f"extern u16 {name}Exits[];", f"extern CutsceneEntry {name}Cutscenes[];",
            f"extern u64 gMod{pascal_name(piece)}[];"]
    if scene.doors:
        out.append(f"extern TransitionActorEntry {name}Doors[];")
    if materials:
        out.append(f"extern AnimatedMaterial {name}Materials[];")
    if scene.paths:
        out.append(f"extern Path {name}Paths[];")
    prefix = f"FOREIGN_{piece.upper()}"
    out += ["", f"SceneCmd {name}Header[] = {{",
            f"    SCENE_CMD_SOUND_SETTINGS({scene.spec}, {scene.ambience}, {scene.music}),",
            f"    SCENE_CMD_ROOM_LIST({len(rooms)}, {name}Rooms),"]
    if scene.doors:
        out.append(f"    SCENE_CMD_TRANSITION_ACTOR_LIST({len(scene.doors)}, {name}Doors),")
    out += [f"    SCENE_CMD_COL_HEADER({_hole_expr(piece, 'COLLISION', 'CollisionHeader')}),",
            f"    SCENE_CMD_ENTRANCE_LIST({name}Entrances),",
            f"    SCENE_CMD_SPECIAL_FILES(NAVI_QUEST_HINTS_NONE, {scene.keep}),",
            f"    SCENE_CMD_SPAWN_LIST({len(scene.spawns)}, {name}Spawns),",
            "    SCENE_CMD_SKYBOX_SETTINGS(0, SKYBOX_NONE, 0, LIGHT_MODE_SETTINGS),",
            f"    SCENE_CMD_EXIT_LIST({name}Exits),",
            f"    SCENE_CMD_ENV_LIGHT_SETTINGS({prefix}_LIGHT_SETTINGS_SIZE / sizeof(EnvLightSettings),",
            f"                                 {_hole_expr(piece, 'LIGHT_SETTINGS', 'EnvLightSettings')}),"]
    if scene.region is not None:
        out.append("    SCENE_CMD_SET_REGION_VISITED(),")
    if materials:
        out.append(f"    SCENE_CMD_ANIMATED_MATERIAL_LIST({name}Materials),")
    if scene.paths:
        out.append(f"    SCENE_CMD_PATH_LIST({name}Paths),")
    out += [f"    SCENE_CMD_ACTOR_CUTSCENE_LIST({len(PLAYER_CUTSCENES)}, {name}Cutscenes),", "    SCENE_CMD_END(),", "};", ""]
    out += ["// Link's spawns (each an entrance's: ENTRANCE(scene, spawn), its number by name in src/mod_scene_names.h)"]
    out += [f"ActorEntry {name}Spawns[] = {{"]
    for i, s in enumerate(scene.spawns):
        out.append(f"    {{ ACTOR_PLAYER, {{ {s.pos[0]}, {s.pos[1]}, {s.pos[2]} }}, {{ 0, {_rot(s.yaw, PLAYER_CUTSCENE_HEAD)}, 0 }}, "
                   f"PLAYER_PARAMS(0xFF, {s.mode}) }}, // {i}: {s.name}, facing {s.yaw % 360} degrees, room {s.room}")
    out += ["};", "", f"EntranceEntry {name}Entrances[] = {{"]
    out += [f"    {{ {i}, {s.room} }}," for i, s in enumerate(scene.spawns)]
    out += [f"    {{ 0, {scene.spawns[0].room} }}, // entrance {i}: spawn 0's"
            for i in range(len(scene.spawns), getattr(scene, "entrances", 0))]
    out += ["};", "", f"RomFile {name}Rooms[] = {{"]
    out += [f"    ROM_FILE({r})," for r in rooms]
    out += ["};", "", "// Where its floors' exits lead (the piece's floors name them), from exit 1"]
    out += [f"u16 {name}Exits[] = {{"] + [f"    {e}, // exit {i}" for i, e in enumerate(scene.exits, 1)] + ["};", ""]
    if materials:
        out += materials_c(name, scene)
    if scene.paths:
        out += paths_c(name, scene)
    out += player_cutscenes_c(name)
    if scene.doors:
        out += ["// The ways between its rooms (the game's transition actors): each side's room (side 0 behind it, on",
                "// its local -z; side 1 the room it faces) with the camera for going through (-1: the game's door",
                "// camera), its actor, place, rotation (degrees << 7, its cutscene 0x7F: none) and params. The game",
                "// sizes its room buffer from the rooms these join",
                f"TransitionActorEntry {name}Doors[] = {{"]
        for i, d in enumerate(scene.doors):
            out.append(f"    {{ {{ {{ {d.rooms[0]}, -1 }}, {{ {d.rooms[1]}, -1 }} }}, {DOOR_KINDS[d.kind][0]}, "
                       f"{{ {d.pos[0]}, {d.pos[1]}, {d.pos[2]} }}, {_rot(d.yaw, 0x7F)}, 0x{d.params():04X} }}, "
                       f"// {i}: a {d.kind}, rooms {d.rooms[0]} and {d.rooms[1]}, facing {d.yaw % 360} degrees")
        out += ["};", ""]
    out += [f"// The piece {piece}'s hole, last in the file: zeros until the patcher fills it (its collision, its light",
            "// settings, the textures its rooms read)", _hole_line(piece, facts[piece][0])]
    return "\n".join(out) + "\n"


def foreign_room_c(name, scene, index):
    """A room of a scene of another game's pieces' file (src/scenes/<name>/<name>_room_NN.c): its header first, its
    shape (each entry's lists the piece's, pointers into its hole), its actors (the clock first, then the mod's own)
    and objects, and the hole last"""
    scene.check(name)
    facts = _foreign_sizes(scene, name)
    room = scene.rooms[index]
    piece = room.piece
    r = f"{name}_room_{index:02}"
    places = room_actors(scene, index)
    entries = scene.room_entries(index)
    out = _generated(f"Room {index} of the scene {name}: {scene.about}" + (f" ({room.about})" if room.about else ""),
                     f"tools/scenes/{name}.py")
    out += ["// Segment 3: its header is the file's first bytes, and nothing of it is const (IDO would put that in",
            f"// .rodata, after the header's .data): tools/check_scenes.py reads the object to see it. Its lists are",
            f"// the piece {piece}'s (src/mod_foreign.def), the hole at the end of the file the patcher fills.", "",
            '#include "global.h"', '#include "command_macros_base.h"',
            '#include "mod_solid.h" // A solid piece in its actors: MODSOLID_PARAMS',
            '#include "mod_enemy.h" // An enemy in its actors: MODENEMY_PARAMS', f'#include "foreign/{piece}.h"', "",
            f"extern RoomShapeNormal {r}Shape;", f"extern RoomShapeDListsEntry {r}DLists[];",
            f"extern ActorEntry {r}Actors[];", f"extern u64 gMod{pascal_name(piece)}[];"]
    if room.objects:
        out.append(f"extern s16 {r}Objects[];")
    out += ["", f"SceneCmd {r}Header[] = {{",
            f"    SCENE_CMD_ROOM_BEHAVIOR({room.kind}, ROOM_ENV_DEFAULT, LENS_MODE_SHOW_ACTORS, false, false, false),",
            "    SCENE_CMD_SKYBOX_DISABLES(true, true),",
            f"    SCENE_CMD_TIME_SETTINGS(0xFF, 0xFF, {room.time_speed}),",
            f"    SCENE_CMD_ECHO_SETTINGS({room.echo}),",
            f"    SCENE_CMD_ROOM_SHAPE(&{r}Shape),"]
    if room.objects:
        out.append(f"    SCENE_CMD_OBJECT_LIST({len(room.objects)}, {r}Objects),")
    out += [f"    SCENE_CMD_ACTOR_LIST({len(places)}, {r}Actors),", "    SCENE_CMD_END(),", "};", ""]
    out += [f"RoomShapeNormal {r}Shape = {{ {{ ROOM_SHAPE_TYPE_NORMAL }}, {len(entries)}, {r}DLists, "
            f"{r}DLists + {len(entries)} }};", "",
            "// Its lists, the piece's (each entry's solid and see-through display lists)",
            f"RoomShapeDListsEntry {r}DLists[] = {{"]
    for opa, xlu in entries:
        out.append("    { " + ", ".join(_hole_expr(piece, root, "Gfx") if root else "NULL" for root in (opa, xlu))
                   + " },")
    out += ["};", ""]
    out += ["// Its actors: rotations in degrees, each `rotation << 7 | flags` (x's and z's flags its half-days, 0 all",
            "// of them; y's its cutscene, 0x7F none), as the game's own lists have them. The clock first in every",
            "// room, so no list is empty (scenekit.room_actors)",
            f"ActorEntry {r}Actors[] = {{"]
    for p in places:
        half = p.half_days
        cs = scene.place_cs(p) if hasattr(scene, "place_cs") else 0x7F
        rot = (_rot(p.rot[0], (half >> 7) & 7), _rot(p.rot[1], cs), _rot(p.rot[2], half & 0x7F))
        raw = getattr(p, "raw", "")
        out.append(f"    {{ {entry_actor(p)}, {{ {p.pos[0]}, {p.pos[1]}, {p.pos[2]} }}, "
                   f"{{ {rot[0]}, {rot[1]}, {rot[2]} }}, {_params(p.params)} }}, "
                   f"// rot ({p.rot[0]}, {p.rot[1]}, {p.rot[2]}{f' plain ({raw})' if raw else ''})"
                   + (f", half-days 0x{half:03X}" if half else "") + (f", cutscene {cs}" if cs != 0x7F else ""))
    out += ["};", ""]
    if room.objects:
        out += [f"s16 {r}Objects[] = {{", "    " + ", ".join(room.objects) + ",", "};", ""]
    out += [f"// The piece {piece}'s hole, last in the file: zeros until the patcher fills it (the room's lists)",
            _hole_line(piece, facts[piece][0])]
    return "\n".join(out) + "\n"


def named_places(scene):
    """[(room index, Place)] of a scene's places that have a name (an actor another aims at)"""
    return [(i, p) for i, room in enumerate(getattr(scene, "rooms", ())) for p in getattr(room, "places", ())
            if getattr(p, "name", None)]


def place_name_errors(rooms):
    """What's wrong with a scene's places' names: each upper case and once in the scene"""
    errors = []
    names = [p.name for room in rooms for p in getattr(room, "places", ()) if getattr(p, "name", None)]
    for n in names:
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", n):
            errors.append(f"a place is named {n!r}: upper case (its define's)")
        elif names.count(n) > 1:
            errors.append(f"two places are named {n}")
    return errors


def names_h(lines, scenes):
    """src/mod_scene_names.h: every scene's named spawns (MOD_<SCENE>_SPAWN_<NAME>, its number: ENTRANCE(MOD_<SCENE>,
    MOD_<SCENE>_SPAWN_<NAME>)), landmarks (MOD_<SCENE>_LANDMARK_<NAME>_X, _Y, _Z and _ROOM) and named places (an actor's
    spot another aims at: MOD_<SCENE>_PLACE_<NAME>_X, _Y, _Z and _ROOM), the names the code and the play test use, never
    the numbers"""
    out = _generated("The named spawns and landmarks of the mod's own scenes (their descriptions' names)",
                     "src/mod_scenes.def and tools/scenes/")
    out += ["// A spawn is an entrance's: ENTRANCE(MOD_<SCENE>, MOD_<SCENE>_SPAWN_<NAME>). A landmark is a named spot on a",
            "// floor of its room's (world units), where a part's actor or the play test walks Link to, read from here",
            "// or the description, never written by hand. A named place is an actor's spot in its room's list, where",
            "// another actor aims (a shot of it).", "",
            "#ifndef MOD_SCENE_NAMES_H", "#define MOD_SCENE_NAMES_H"]
    for line in lines:
        scene = scenes[line["name"]]
        prefix = line["name"].upper()
        named = [(i, s) for i, s in enumerate(scene.spawns) if getattr(s, "name", None)]
        # (a named spawn is a landmark too, at its place: Scene.landmark's)
        marks = [Landmark(s.name, s.pos, s.room, f"spawn {i}") for i, s in named] + list(getattr(scene, "landmarks", ()))
        places = named_places(scene)
        if not named and not marks and not places:
            continue
        out += ["", f"// {line['name']}: {scene.about}"]
        out += [f"#define {prefix}_SPAWN_{s.name} {i}" for i, s in named]
        for m in marks:
            out += [f"#define {prefix}_LANDMARK_{m.name}_{k} {v}" for k, v in zip("XYZ", m.pos)]
            out.append(f"#define {prefix}_LANDMARK_{m.name}_ROOM {m.room}" + (f" // {m.about}" if m.about else ""))
        for room, p in places:
            out += [f"#define {prefix}_PLACE_{p.name}_{k} {v}" for k, v in zip("XYZ", p.pos)]
            out.append(f"#define {prefix}_PLACE_{p.name}_ROOM {room} // {p.actor}'s place")
    out += ["", "#endif"]
    return "\n".join(out) + "\n"


def entrance_flags(line, spawn):
    """A spawn's entrance flags (EntranceTableEntry.flags): a black fade in (<< 7) and out, and the title card (0x4000)
    when the scene has one and the spawn shows it (Cutscene_HandleEntranceTriggers, z_demo.c)"""
    fade = 2  # TRANS_TYPE_FADE_BLACK
    title = 0x4000 if (line["title"] != "0" and spawn.title_card) else 0
    return title | (fade << 7) | fade


def entrances_c(lines, scenes):
    """src/code/mod_scene_entrances.inc.c: every scene's spawns, each its entrance (one layer), in the list's order,
    for sSceneEntranceTable's rows (src/mod_scene_table.h)"""
    out = _generated("The spawns of the mod's own scenes, each an entrance (ENTRANCE(MOD_X, spawn)), for the rows of "
                     "sSceneEntranceTable", "src/mod_scenes.def and tools/scenes/")
    out += ["// src/code/z_scene_table.c includes this file just above the table (the patch); src/mod_scene_table.h",
            "// adds each scene's row, naming its <name>EntranceTable, in the same order as the ids.", "",
            "// The mod's scenes fit the save's flags for scenes (permanentSceneFlags[120]) and an entrance's 7 bits",
            "typedef char sModScenesFitTheSave[(SCENE_MAX <= 120) ? 1 : -1];",
            "typedef char sModScenesFitAnEntrance[(ENTR_SCENE_MAX <= 0x80) ? 1 : -1];"]
    for i, line in enumerate(lines):
        name = line["name"]
        scene = scenes[name]
        out += ["", f"// {name}: {scene.about}"]
        for s, spawn in enumerate(scene.spawns):
            out += [f"static EntranceTableEntry {name}Entrance{s}[] = {{",
                    f"    {{ {line['scene']}, {s}, 0x{entrance_flags(line, spawn):04X} }},", "};"]
        out += [f"static EntranceTableEntry* {name}EntranceTable[] = {{"]
        out += [f"    {name}Entrance{s}," for s in range(len(scene.spawns))]
        out += ["};", "// Its ids are its line's place in the list (they're saved: a line never moves)",
                f"typedef char s_{name}_Ids[(({line['scene']} == 0x{FIRST_MOD_SCENE + i:02X}) && "
                f"({line['entrance']} == 0x{FIRST_MOD_ENTRANCE_SCENE + i:02X})) ? 1 : -1];"]
    return "\n".join(out) + "\n"


def regions_h(lines, scenes):
    """src/mod_scene_regions.h: each world map region's scenes of the mod's (MOD_SCENES_IN_REGION_*, put before the end
    of its row of gSceneIdsPerRegion by the patch, src/code/z_inventory.c) and how much longer the rows are for them
    (MOD_SCENE_REGION_EXTRA: the most in one region, so every row has room; z64inventory.h includes this file)"""
    out = _generated("The mod's own scenes in the world map's regions (each scene's description's region), for "
                     "gSceneIdsPerRegion", "src/mod_scenes.def and tools/scenes/")
    out += ["// The pause map puts Link's face on the region whose row has the scene he's in, and a scene's",
            "// SCENE_CMD_SET_REGION_VISITED marks its region visited (z_kaleido_map.c, z_scene.c). A scene in no region",
            "// is in no row: no face on the map, as the game does for one of its own in none.", "",
            "#ifndef MOD_SCENE_REGIONS_H", "#define MOD_SCENE_REGIONS_H", ""]
    by_region = {region: [] for region in REGIONS}
    for line in lines:
        region = scenes[line["name"]].region
        if region in by_region:
            by_region[region].append(line["scene"])
    extra = max((len(v) for v in by_region.values()), default=0)
    out += ["// Each row's room for them: the most in one region (the game's longest row, Clock Town's, is full)",
            f"#define MOD_SCENE_REGION_EXTRA {extra}", ""]
    for region in REGIONS:
        scenes_in = "".join(f" {s}," for s in by_region[region])
        out.append(f"#define MOD_SCENES_IN_{region}{scenes_in}")
    out += ["", "#endif"]
    return "\n".join(out) + "\n"


def spec_inc(lines, scenes):
    """spec/mod_scenes.inc: each scene's file (segment 2) and its rooms' (segment 3), named as the scene table names
    them (DEFINE_SCENE's name, ROM_FILE(<name>_room_NN)), compressed as the game's are (but a scene of another
    game's pieces: its holes are filled in place)"""
    out = _generated("The mod's own scenes in the ROM layout: each scene's file, linked at segment 2, and its rooms', at",
                     "src/mod_scenes.def and tools/scenes/")
    out += ["// segment 3, as the game's own (their headers first: the game runs them from the file's start). spec/spec",
            "// includes this file at its very end, so no vanilla file moves; setup.sh copies it into the decomp's spec/.",
            "// The game's scene table names each scene's segment by its name (gSceneTable, SEGMENT_ROM_START), and the",
            "// scene's room list each room's (ROM_FILE)."]
    if not lines:
        out += ["", "// (No scenes yet: tools/kit.py new-scene adds one.)"]
    for line in lines:
        name = line["name"]
        segments = [(name, f"src/scenes/{name}/{name}.o", 2)]
        segments += [(f"{name}_room_{i:02}", f"src/scenes/{name}/{name}_room_{i:02}.o", 3)
                     for i in range(len(scenes[name].rooms))]
        # (a scene of another game's pieces: each file holds a hole the patcher fills in place, so none is
        # compressed: tools/check_foreign.py)
        foreign = getattr(scenes[name], "foreign", False)
        for seg, obj, number in segments:
            out += ["", "beginseg", f'    name "{seg}"'] + ([] if foreign else ["    compress"]) + \
                   [f'    include "$(BUILD_DIR)/{obj}"', f"    number {number}", "endseg"]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------------------------------------------------
# The binary backend: a scene's files in the game's own bytes, assembled from the C above by tools/binkit.py (no
# compiler, no file read: the Zelda maker's makerkit runs it in a browser), byte for byte what the decomp's build makes
# of the same C (tools/check_scene_binary.py, on every check)

# The headers whose names a scene's C can use besides the GBI's (binkit.GBI), each with what's taken from it: a name
# ending in _ every name it starts, any other that name (and what a taken macro names, read from the same headers).
# The decomp's own headers and the kit's (setup.sh copies src/ in)
SCENE_NAME_HEADERS = (
    ("include/command_macros_base.h", ("CMD_",)),
    ("include/segment_symbols.h", ("DECLARE_ROM_SEGMENT",)),
    ("include/romfile.h", ("ROM_FILE",)),
    ("include/gfx.h", ("VTX",)),
    ("include/z64math.h", ()),
    ("include/sequence.h", ("AMBIENCE_ID_",)),
    ("include/z64camera.h", ("CAM_SET_",)),
    ("include/z64actor.h", ("LENS_MODE_", "HALFDAYBIT_")),
    ("include/z64player.h", ("PLAYER_START_MODE_", "PLAYER_PARAMS")),
    ("include/z64skybox.h", ("SKYBOX_",)),
    ("include/z64environment.h", ("LIGHT_MODE_",)),
    ("include/z64cutscene.h", ("CS_CAM_ID_", "CS_SCRIPT_ID_", "CS_ID_", "CS_END_SFX_")),
    ("include/z64bgcheck.h", ("FLOOR_TYPE_", "WALL_TYPE_", "FLOOR_PROPERTY_", "SURFACE_MATERIAL_", "FLOOR_EFFECT_",
                              "CONVEYOR_SPEED_", "WATERBOX_", "COLPOLY_", "SURFACETYPE0", "SURFACETYPE1")),
    ("include/z64path.h", ("ADDITIONAL_PATH_INDEX_",)),
    ("include/z64scene.h", ("SCENE_CMD_", "ROOM_TYPE_", "ROOM_ENV_", "ROOM_SHAPE_TYPE_", "NAVI_QUEST_HINTS_",
                            "ENTRANCE")),
    ("src/mod_flags.h", ("MOD_PLACE_FLAG_",)),
    ("src/mod_solid.h", ("MODSOLID_",)),
    ("src/mod_enemy.h", ("MODENEMY_",)),
)
# The build's own -D names a header's conditionals ask (scripts/check.sh's ido_cc)
SCENE_NAME_DEFINES = ("F3DEX_GBI_2", "F3DEX_GBI_PL", "GBI_DOWHILE", "_LANGUAGE_C", "NON_MATCHING", "AVOID_UB")


def _taken(name, wanted):
    return any(name.startswith(w) if w.endswith("_") else name == w for w in wanted)


def scene_names(decomp):
    """{name: its value} of every name a scene's C can use besides the GBI's, as binkit.Assembler takes them: the
    actors (ACTOR_*), objects (OBJECT_*, GAMEPLAY_*), songs (NA_BGM_*), entrance scenes (ENTR_SCENE_*) and solid pieces
    (MOD_SOLID_*) from their tables, the mod's own after the game's, and SCENE_NAME_HEADERS's: a number each, or a macro
    {"params": [...] or None, "body": its C}. Read from the decomp (the source, never the ROM); the Zelda maker's
    runtime carries it in its manifest, so the browser never reads a header"""
    import binkit  # noqa: E402

    decomp = Path(decomp)
    names, macros, read = {}, {}, {}
    defined = SCENE_NAME_DEFINES
    for header, wanted in SCENE_NAME_HEADERS:
        defines, enums = binkit.read_header((decomp / header).read_text(errors="replace"), defined, macros)
        defined = ()
        read.update(defines)
        for name, value in enums.items():
            if _taken(name, wanted):
                names[name] = value
        for name in defines:
            if _taken(name, wanted):
                read[name] = defines[name]
                names.setdefault(name, None)
    values = binkit._Preprocessor(macros)
    todo = [n for n, v in names.items() if v is None]
    while todo:
        name = todo.pop()
        params, body = read[name]
        if params is None:
            try:
                v = values.value(list(body))
            except binkit.BinError:
                v = None
            # A number only where it keeps its C type (an int, or unsigned past int's range): `1u` stays a macro
            if v is not None and not isinstance(v, binkit.Addr) and binkit._number(v[0]) == v:
                names[name] = v[0]
                continue
        names[name] = {"params": list(params) if params is not None else None, "body": " ".join(body)}
        for t in body:
            if t in read and t not in names and t not in binkit._gbi_macros():
                names[t] = None
                todo.append(t)
    names.update({name: i for name, (i, _, _) in actors(decomp).items()})
    names.update(objects(decomp, mod=True))
    names.update({name: i for i, name in sequence_names(decomp).items()})
    names.update({f"ENTR_SCENE_{name}": i for name, i in entrance_scenes(decomp).items()})
    solids = decomp / "src/mod_solids.def"
    if solids.exists():
        pieces = re.findall(r"^MOD_SOLID\(\s*(\w+)\s*,", solids.read_text(), re.M)
        names.update({piece: i for i, piece in enumerate(pieces)})
    return names


def scene_files(scene, names, room_vroms=None, name="scene", places=None):
    """A scene's files as the game's bytes: (its scene file, linked at segment 2, [each room's file, at segment 3]),
    byte for byte what the decomp's build makes of scene_c's and room_c's C (binkit.py assembles the same text).
    `names` is scene_names' dict (or a binkit.Assembler made from it, kept for several scenes). The room list's ROM
    places are `room_vroms` [(start, end)], or zeros to put in later with put_room_vroms (a caller that places the
    files in the ROM). `places`, a dict, is given where in its scene file each of its Filled materials' holes is ({its
    name: offset}). A scene of another game's pieces (a ForeignScene) is C only"""
    import binkit  # noqa: E402

    if getattr(scene, "foreign", False):
        raise ValueError(f"{name}: a scene of another game's pieces has no binary backend (its C is the build's)")
    asm = names if isinstance(names, binkit.Assembler) else binkit.Assembler(names)
    unit = asm.assemble(scene_c(name, scene))
    at = unit.addresses(2)
    if places is not None:
        places.update((hole, unit.symbols[f"{name}Filled_{hole}"]) for hole in scene.filled_textures())
    rooms = [asm.assemble(room_c(name, scene, i, checked=True)).link(3, at) for i in range(len(scene.rooms))]
    vroms = {}
    for i in range(len(rooms)):
        start, end = room_vroms[i] if room_vroms is not None else (0, 0)
        vroms[f"_{name}_room_{i:02}SegmentRomStart"], vroms[f"_{name}_room_{i:02}SegmentRomEnd"] = start, end
    return unit.link(2, vroms), rooms


def room_list_offset(scene_file):
    """Where a scene file's room list is (its header's SCENE_CMD_ROOM_LIST: its RomFile [start, end] pairs), and how
    many rooms it lists"""
    for off in range(0, len(scene_file), 8):
        code, count, _, addr = struct.unpack_from(">BBHI", scene_file, off)
        if code == CMD_ROOM_LIST:
            return addr - 0x02000000, count
        if code == CMD_END:
            break
    raise ValueError("a scene file without a room list")


def put_room_vroms(scene_file, room_vroms):
    """The scene file with its room list's ROM places [(start, end)] put in"""
    out = bytearray(scene_file)
    off, count = room_list_offset(out)
    if count != len(room_vroms):
        raise ValueError(f"{len(room_vroms)} rooms' places for a room list of {count}")
    for i, (start, end) in enumerate(room_vroms):
        struct.pack_into(">II", out, off + 8 * i, start, end)
    return bytes(out)
