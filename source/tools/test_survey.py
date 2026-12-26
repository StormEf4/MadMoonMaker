#!/usr/bin/env python3
"""
The map survey's open space (tools/survey_scenes.py, OpenSpace) on a field made up here, not read from a ROM: a flat
square of ground with a walled block in it (a town), a pond, a strip of loading zone and a ledge over the ground, so
what closes the open space, and how far from it a point is clear, can be checked without the user's ROM. Run by
scripts/check.sh.
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from scenekit import Collision  # noqa: E402
from survey_scenes import OpenSpace  # noqa: E402

SIZE = 6000.0  # The field: x and z from 0 to this
TOWN = (2000.0, 2000.0, 1000.0)  # The walled block's corner (x, z) and side: its walls 600 high
POND = {"x": 0, "y": 0, "z": 4800, "xlen": 1200, "zlen": 1200, "props": 0}  # Water over the ground in a corner
EXIT = (5700.0, 6000.0)  # A strip of loading zone along the far x edge (x from, to)
LEDGE = (300.0, 300.0, 600.0, 300.0)  # A floor 300 over the ground: x, z, side, height


def floor(x0, z0, x1, z1, y, **kw):
    """Two triangles facing up"""
    return [dict(v=((x0, y, z0), (x0, y, z1), (x1, y, z0)), **kw),
            dict(v=((x1, y, z0), (x0, y, z1), (x1, y, z1)), **kw)]


def wall(ax, az, bx, bz, lo, hi):
    """A wall from (ax, az) to (bx, bz), from `lo` to `hi`"""
    return [dict(v=((ax, lo, az), (bx, lo, bz), (ax, hi, az))), dict(v=((bx, lo, bz), (bx, hi, bz), (ax, hi, az)))]


def field(extra=()):
    polys = list(extra)
    # The ground, but for the exit strip (its own floor) and the town (which has no ground in it, as Clock Town has
    # none in Termina Field's collision)
    tx, tz, side = TOWN
    polys += floor(0, 0, EXIT[0], tz, 0.0)
    polys += floor(0, tz + side, EXIT[0], SIZE, 0.0)
    polys += floor(0, tz, tx, tz + side, 0.0)
    polys += floor(tx + side, tz, EXIT[0], tz + side, 0.0)
    polys += floor(EXIT[0], 0, EXIT[1], SIZE, 0.0, exit=1)
    # The town's walls
    for (ax, az), (bx, bz) in (((tx, tz), (tx + side, tz)), ((tx + side, tz), (tx + side, tz + side)),
                               ((tx + side, tz + side), (tx, tz + side)), ((tx, tz + side), (tx, tz))):
        polys += wall(ax, az, bx, bz, 0.0, 600.0)
    # The ledge: a floor over the ground
    lx, lz, lside, ly = LEDGE
    polys += floor(lx, lz, lx + lside, lz + lside, ly)
    return Collision.from_polys(polys, water=[POND])


def check(what, ok):
    if not ok:
        print(f"test_survey: {what}")
        sys.exit(1)


def ground_queries():
    """The ground queries kit.py room --at prints (Collision.ground_at, water_at, ceiling_at, walls_at), as the boss
    kit's ground reads a floor (ModBoss_ClassifyGround), on the same made-up field"""
    px, pz = POND["x"] + 600.0, POND["z"] + 600.0

    def kind(col, x, z, room=None, wade=30.0):
        g = col.ground_at(x, z, room, wade)
        return g[0]["kind"] if g else None

    check("dry ground is land and safe", field().ground_at(4200.0, 500.0)[0]["safe"] and
          kind(field(), 4200.0, 500.0) == "land")
    # The pond's water over the ground: shallow within the wade, deep past it
    pond = dict(POND, y=20)
    check("the pond is shallow at wade 30", kind(Collision.from_polys(field().polys, [pond]), px, pz) == "shallow")
    deep = Collision.from_polys(field().polys, [dict(POND, y=60)])
    check("a higher pond is deep", kind(deep, px, pz) == "deep" and not deep.ground_at(px, pz)[0]["safe"])
    # A box of another room's doesn't wet it when the room is asked, nor one turned off
    other = Collision.from_polys(field().polys, [dict(POND, y=60, room=3)])
    check("another room's water doesn't wet it", kind(other, px, pz, room=0) == "land" and
          kind(other, px, pz, room=3) == "deep")
    off = Collision.from_polys(field().polys, [dict(POND, y=60, disabled=1)])
    check("a box turned off doesn't wet it", kind(off, px, pz) == "land")
    # The void floors and the exit
    voids = field(floor(4000.0, 100.0, 4100.0, 200.0, 50.0, floor_prop=5)
                  + floor(4300.0, 100.0, 4400.0, 200.0, 50.0, floor_type=9))
    check("a floor_prop 5 floor is void", kind(voids, 4050.0, 150.0) == "void")
    check("a floor_type 9 floor is void-touch", kind(voids, 4350.0, 150.0) == "void-touch")
    ex = field().ground_at((EXIT[0] + EXIT[1]) / 2, 1000.0)[0]
    check("an exit floor is EXIT and not safe", "EXIT" in ex["flags"] and not ex["safe"])
    # A floor the entities' raycasts skip
    ghost = field(floor(4000.0, 100.0, 4100.0, 200.0, 50.0, flags=2))
    check("an entity-ignored floor is left out", [round(g["y"]) for g in ghost.ground_at(4030.0, 120.0)] == [0] and
          len(ghost.floors_at(4030.0, 120.0)) == 2)
    # On two triangles' shared edge (floor()'s diagonal): one floor
    check("a shared edge is one floor", len(field().ground_at(2850.0, 1000.0)) == 1 and
          len(field().floors_at(2850.0, 1000.0)) == 2)
    # Under the ledge: its floor, 300 up, is the ceiling
    lx, lz, lside, ly = LEDGE
    c = field().ceiling_at(lx + lside / 2, lz + lside / 2, 0.0)
    check(f"under the ledge the ceiling is 300 ({c and c[0]})", c is not None and abs(c[0] - ly) < 0.01)
    check("over the ledge it's open", field().ceiling_at(lx + lside / 2, lz + lside / 2, ly) is None)
    # Outside the box round the collision: none
    check("the box reaches 50 past the polygons", field().in_bounds(-40.0, 100.0) and
          not field().in_bounds(-60.0, 100.0))
    out = Collision.from_polys(field().polys)
    out.min, out.max = (0, 0, 0), (100, 100, 100)
    check("past the box is none", kind(out, 4200.0, 500.0) == "none")
    tx, tz, side = TOWN
    check("the town's wall is near", field().walls_at(tx + side + 50.0, tz + side / 2, 100.0, 10.0, 140.0) and
          not field().walls_at(4200.0, 500.0, 100.0, 10.0, 140.0))
    # The old queries are untouched: wet() still sees any room's box, floors_at every floor
    check("wet still sees any room's box", other.wet(px, pz, 0.0))


def scene_settings():
    """read_scene's settings (kit.py room --header) on a scene file and a room file made here, byte by byte"""
    import struct
    import tempfile

    from scenekit import read_scene

    def cmd(code, data1, data2):
        return struct.pack(">BBxxI", code, data1, data2)

    # The scene: its commands, then one light setting (0x16 bytes) and one actor cutscene (0x10 bytes)
    head = [cmd(0x07, 0, 3), cmd(0x11, 0, 0x01020000), cmd(0x15, 5, 0x00001344), cmd(0x04, 1, 0x02000000)]
    lights_at = 8 * (len(head) + 3)
    cs_at = lights_at + 0x18
    head += [cmd(0x0F, 1, 0x02000000 | lights_at), cmd(0x1B, 1, 0x02000000 | cs_at), cmd(0x14, 0, 0)]
    light = bytes(0x12) + struct.pack(">hh", 0x7C00 | 990, 12800) + bytes(2)
    cs = struct.pack(">hhhhhBBhBB", 700, -1, -3, -1, 1, 0, 255, 0, 0, 0)
    scene = b"".join(head) + light + cs
    room = b"".join([cmd(0x08, 2, 0x1000), cmd(0x10, 0, 0xFFFF0300), cmd(0x16, 0, 4), cmd(0x14, 0, 0)])
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "Z2_TEST").write_bytes(scene)
        (Path(d) / "Z2_TEST_room_00").write_bytes(room)
        data = read_scene(d, "Z2_TEST")
    s = data["layers"][0]["settings"]
    check("the sub-keep is read", s["keep"] == 3 and data["layers"][0]["keep"] == 3)
    check("the sky is read", s["sky"] == (1, 2, 0))
    check("the sound is read", s["sound"] == (5, 0x13, 0x44))
    check(f"the light settings are read ({s['lights']})", s["light_count"] == 1 and s["lights"] == [(990, 12800)])
    check("the actor cutscenes are read", len(s["cutscenes"]) == 1 and s["cutscenes"][0]["priority"] == 700 and
          s["cutscenes"][0]["cs_cam"] == -3 and s["cutscenes"][0]["custom"] == 255)
    r = data["rooms"][0][0]["settings"]
    check(f"the room's settings are read ({r})", r["type"] == 2 and r["environment"] == 0x1000 and
          r["time_speed"] == 3 and r["echo"] == 4)


def ways_out():
    """room_ways (kit.py room's ways out of each room, as the boss kit's seal counts them) on a made-up scene"""
    from scenekit import room_ways

    names = ["ACTOR_PLAYER", "ACTOR_EN_DOOR", "ACTOR_DOOR_ANA"]
    trans = [{"index": 0, "rooms": (0, 1), "id": 1}, {"index": 1, "rooms": (0, 0), "id": 1},
             {"index": 2, "rooms": (1, 2), "id": 1}]
    grotto = {"id": 2, "pos": (0, 0, 0), "params": 0}
    scene = {"layers": {0: {"transitions": trans}, 1: {"transitions": trans[:1]}},
             "rooms": [{0: {"actors": [grotto, grotto, {"id": 1}]}}, {0: {"actors": []}}, {}]}
    ways = room_ways(scene, names)
    check("a door is counted once in each of its rooms", [len(ways[0][r][0]) for r in range(3)] == [2, 2, 1])
    check("a door with the room on both sides is counted once", sum(t["index"] == 1 for t in ways[0][0][0]) == 1)
    check("grotto holes are counted", len(ways[0][0][1]) == 2 and len(ways[0][1][1]) == 0)
    check("a layer without a room list of its own reads layer 0's", len(ways[1][0][1]) == 2 and len(ways[1][0][0]) == 1)
    # The kit's kinds (ModBossWay_SetZone) and what refuses a seal
    from scenekit import seal_refusals, way_kind, way_side

    names = ["ACTOR_PLAYER", "ACTOR_EN_DOOR", "ACTOR_DOOR_ANA", "ACTOR_EN_HOLL"]
    door = {"index": 0, "rooms": (0, 1), "id": 1, "params": 0}
    hall = {"index": 1, "rooms": (1, 0), "id": 3, "params": 2 << 7}
    cover = {"index": 2, "rooms": (0, 2), "id": 3, "params": 3 << 7}
    kinds = [way_kind(names[t["id"]], t["params"]) for t in (door, hall, cover)] + [way_kind("ACTOR_DOOR_ANA", 0)]
    check(f"the ways' kinds ({kinds})", kinds == ["door", "hall", "hole (blacks out)", "grotto"])
    check("the ways' sides", [way_side(t, 0) for t in (door, hall)] == [-1, 1] and
          way_side({"rooms": (0, 0)}, 0) == 0)
    check("a hole that blacks out refuses the seal", len(seal_refusals([door, hall, cover], [grotto], names, 16)) == 1)
    check("a room past the ways' cap refuses it", seal_refusals([door] * 17, [], names, 16) and
          not seal_refusals([door, hall], [grotto], names, 16))


def finding():
    """find_entries and named_exits (kit.py room --find and --into) on a made-up scene"""
    from scenekit import find_entries, named_exits

    names = ["ACTOR_PLAYER", "ACTOR_EN_BOX", "ACTOR_EN_HOLL", "ACTOR_DOOR_ANA"]
    box = {"index": 0, "id": 1, "pos": (1, 2, 3), "params": 0x5080}
    hole = {"index": 1, "id": 3, "pos": (0, 0, 0), "params": 0x0305}
    scene = {"layers": {0: {"transitions": [{"index": 0, "id": 2, "rooms": (0, 1), "params": 0}]}},
             "rooms": [{0: {"actors": [box, hole]}, 1: {"actors": [box]}}], "floor_exits": {2}}
    found = list(find_entries(scene, {1}))
    check("find_entries finds each layer's entry", [(r, layer) for r, layer, _ in found] == [(0, 0), (0, 1)])
    trans = list(find_entries(scene, {2}))
    check("find_entries finds a transition actor", len(trans) == 1 and trans[0][0] is None and
          trans[0][2]["transition"])
    named = named_exits(scene, names)
    check(f"named_exits names the floors' and the actors' exits ({named})", named.get(2) == {"a floor"} and
          named.get(5) == {"ACTOR_DOOR_ANA in room 0"})


def exit_types():
    """EXIT_PARAMS by the actors' types, exits_named and exit_errors (check_places.py's exit rules) on made-up scenes"""
    from scenekit import EXIT_PARAMS, exit_errors

    zov = EXIT_PARAMS["ACTOR_EN_ZOV"]
    check("a Zora of another type names no exit", zov(0xFE0F) is None and zov(0xFE02) is None)
    check("a Zora of type 1 names its exit", zov(0x0E01) == 7)
    names = ["ACTOR_PLAYER", "ACTOR_EN_HOLL"]

    def scene(params):
        return {"layers": {0: {"transitions": [{"index": 0, "id": 1, "rooms": (0, 0), "params": params}],
                               "exit_list": 0}}, "rooms": [{0: {"actors": []}}], "floor_exits": {0}}

    door = [("line 1", "MODPLACE_DOOR", 0x40, [0])]
    check("a scene changer's exit is read from a transition",
          EXIT_PARAMS["ACTOR_EN_HOLL"]((4 << 7) | 0x45) == 0x45 and len(exit_errors(scene((4 << 7) | 0x45), names,
                                                                                   door, 0x40)) == 1)
    check("a plain hall's low bits are no exit", exit_errors(scene(0x7F), names, door, 0x40) == [])
    exit_line = [("line 2", "MODPLACE_EXIT", 3, [0])]
    check("an exit nothing names is refused", len(exit_errors(scene(0x7F), names, exit_line, 0x40)) == 1)
    none = scene(0x7F)
    none["layers"][0]["exit_list"] = None
    check("an exit on a layer with no exit list is refused",
          any("no exit list" in e for e in exit_errors(none, names, [("l", "MODPLACE_EXIT", 0, [0])], 0x40)))


def survey_ground():
    """The survey closes ground the boss kit refuses (scenekit.ground_safe): on a floor of tiles, a void tile, one that
    voids on touch, one that hurts and one that sinks; and the kit's own spots are read from the kit"""
    from survey_scenes import ground, kit_spots  # noqa: E402

    tile = 300.0
    patches = {(3, 3): {"floor_prop": 5}, (3, 6): {"floor_type": 9}, (6, 3): {"floor_type": 2},
               (6, 6): {"floor_type": 7}}
    polys = []
    for i in range(10):
        for j in range(10):
            polys += floor(i * tile, j * tile, (i + 1) * tile, (j + 1) * tile, 0.0, **patches.get((i, j), {}))
    col = Collision.from_polys(polys)
    space = OpenSpace(col)
    for (i, j), kw in patches.items():
        x, z = (i + 0.5) * tile, (j + 0.5) * tile
        g = ground(col, x, z)
        check(f"the survey's ground is the kit's on {kw} ({g['kind']}, safe {g['safe']})", not g["safe"])
        check(f"a floor of {kw} closes its cells", space.at(x, z)[0] == 0.0)
    check("a plain tile among them stays open", space.at(4.5 * tile, 4.5 * tile)[0] > 0.0 and
          ground(col, 4.5 * tile, 4.5 * tile)["safe"])
    spots = kit_spots()
    check(f"the kit's spots are read from the kit ({spots})",
          spots.get("GREAT_BAY_BEACH", {}).get("radius") == 420.0 and
          spots.get("FIELD_SOUTH_EAST", {}).get("radius") == 620.0)


def door_spots():
    """A door's place found near a point (scenekit.door_spot: the trial's door, new-place door --near-spawn) on the
    made-up field: in the open, a flat, dry floor off the exit strip and clear of the town's walls; boxed in, none"""
    from scenekit import door_spot  # noqa: E402

    def scene(col):
        return {"collision": col, "layers": {0: {"spawns": [], "transitions": []}}, "rooms": []}

    col = field()
    found = door_spot(scene(col), (1000.0, 0.0, 1000.0, 0.0))
    check("a door is found in the open", found is not None)
    (x, y, z), yaw, dist, side = found
    g = col.ground_at(x, z)[0]
    tx, tz, size = TOWN
    out = max(tx - x, x - (tx + size), 0.0), max(tz - z, z - (tz + size), 0.0)
    check(f"its floor is flat, dry and no exit ({x}, {y}, {z})", g["kind"] == "land" and not g["flags"] and y == 0)
    check("it's off the exit strip and clear of the town", x < EXIT[0] and math.hypot(*out) >= 80.0)
    check("it faces where it was looked for from", abs(((yaw - math.degrees(math.atan2(1000.0 - x, 1000.0 - z))) + 180)
                                                       % 360 - 180) <= 1)
    # A spawn on a floor 300 across, walled round: nowhere a door fits
    boxed = Collision.from_polys(floor(-150.0, -150.0, 150.0, 150.0, 0.0)
                                 + wall(-150.0, -150.0, 150.0, -150.0, 0.0, 600.0)
                                 + wall(150.0, -150.0, 150.0, 150.0, 0.0, 600.0)
                                 + wall(150.0, 150.0, -150.0, 150.0, 0.0, 600.0)
                                 + wall(-150.0, 150.0, -150.0, -150.0, 0.0, 600.0))
    check("boxed in, no door is found", door_spot(scene(boxed), (0.0, 0.0, 0.0, 0.0)) is None)


def way_back():
    """A scene whose way out is the way back takes no grotto (but the scene-exit kind) and no owl statue
    (scenekit.RESPAWN_WRITERS); one with a fixed way out takes both"""
    import kit  # noqa: E402 (the scene template, as new-scene writes it)
    from scenekit import WAY_BACK, Place  # noqa: E402

    def made(exits, places):
        ns = {}
        exec(compile(kit.scene_description("mod_test", "a test"), "mod_test", "exec"), ns)
        scene = ns["scene"]()
        scene.exits = exits
        scene.rooms[0].places = places
        try:
            scene.check("mod_test")
            return ""
        except ValueError as e:
            return str(e)

    grotto, owl = Place("ACTOR_DOOR_ANA", (0, 0, 0), params=0x0), Place("ACTOR_OBJ_WARPSTONE", (0, 0, 0))
    check("a grotto in a scene whose way out is the way back is refused",
          "ACTOR_DOOR_ANA" in made([WAY_BACK], [grotto]))
    check("a grotto named by an expression is refused", "ACTOR_DOOR_ANA" in made(
        [WAY_BACK], [Place("ACTOR_DOOR_ANA", (0, 0, 0), params="SOME_GROTTO")]))
    check("a scene-exit grotto there passes",
          made([WAY_BACK], [Place("ACTOR_DOOR_ANA", (0, 0, 0), params=0x300)]) == "")
    check("an owl statue there is refused", "ACTOR_OBJ_WARPSTONE" in made([WAY_BACK], [owl]))
    check("a fixed way out takes both", made(["ENTRANCE(SOUTH_CLOCK_TOWN, 0)"], [grotto, owl]) == "")


def doorways():
    """A door's gap in the template's walls is its model's size (scenekit.DOORWAYS); the old 80 by 120 is refused"""
    import kit  # noqa: E402

    src = kit.scene_description("mod_test", "a test", rooms=2)
    ns = {}
    exec(compile(src, "mod_test", "exec"), ns)
    check("the template's door fits its walls", ns["scene"]().doorway_errors() == [])
    old = "GAP_W, GAP_H = DOORWAYS.get(JOIN, DOORWAY)[0] // 2, DOORWAYS.get(JOIN, DOORWAY)[1]"
    check("the template's gap is DOORWAYS'", old in src)
    ns = {}
    exec(compile(src.replace(old, "GAP_W, GAP_H = 40, 120"), "mod_test", "exec"), ns)
    errors = ns["scene"]().doorway_errors()
    check(f"a gap wider and taller than the door is refused ({errors})",
          len(errors) == 6 and all("60 by 100" in e for e in errors))


def main():
    col = field()
    for p in col.polys:
        if p["v"][0][1] == p["v"][1][1] == p["v"][2][1]:
            check("a floor faces up", p["n"][1] > 0.99)
    space = OpenSpace(col)
    tx, tz, side = TOWN
    g = space.grid
    # A segment's crossings (Collision.crossings): through the town's west wall once, nearest first; over the walls,
    # none; down through the ledge and onto the ground, two floors in order; along the ground at its height, a touch
    through = col.crossings((tx - 500, 200, tz + side / 2), (tx + 500, 200, tz + side / 2))
    check(f"a line into the town crosses its west wall once ({len(through)})",
          len(through) == 1 and abs(through[0][0] - 0.5) < 1e-6 and abs(through[0][1]["n"][1]) < 0.01)
    check("a line over the town's walls crosses nothing",
          not col.crossings((tx - 500, 700, tz), (tx + side + 500, 700, tz)))
    lx, lz, lside, ly = LEDGE
    down = col.crossings((lx + 100, 500, lz + 100), (lx + 100, -100, lz + 100))
    check(f"a line down through the ledge meets it, then the ground ({[round(t, 2) for t, _ in down]})",
          len(down) == 2 and down[0][0] < down[1][0] and abs(down[0][0] - (500 - ly) / 600) < 1e-6)
    # The town has no ground: closed
    clear, y = space.at(tx + side / 2, tz + side / 2)
    check("the town is closed", clear == 0.0 and y is None)
    # Its walls close the ground next to them: a point 500 out from the town's east wall is about 500 clear (the town
    # is the nearest closed thing to it)
    clear, y = space.at(tx + side + 500.0, tz + side / 2)
    check(f"500 from the town's wall is about 500 clear ({clear})", abs(clear - 500.0) <= g * 1.5 and y == 0.0)
    # The pond, the exit strip and the ground under the ledge are closed
    check("the pond is closed", space.at(POND["x"] + 600.0, POND["z"] + 600.0)[0] == 0.0)
    check("the loading zone is closed", space.at((EXIT[0] + EXIT[1]) / 2, 1000.0)[0] == 0.0)
    lx, lz, lside, _ = LEDGE
    check("under the ledge is closed", space.at(lx + lside / 2, lz + lside / 2)[0] == 0.0)
    # A wall Link can step over doesn't close anything: a kerb 30 high in the open
    kerb = field(wall(4000.0, 500.0, 4400.0, 500.0, 0.0, 30.0))
    check("a kerb Link steps over leaves it open", OpenSpace(kerb).at(4200.0, 500.0)[0] > 0.0)
    # A wall rising over a flyer's height still closes the cells it crosses, however high its foot: one hanging from 300
    # to 1000 over the ground (the ledge's wall, a bridge's side) is in a flyer's way
    hang = field(wall(4000.0, 500.0, 4400.0, 500.0, 300.0, 1000.0))
    check("a wall in a flyer's way closes it", OpenSpace(hang).at(4200.0, 500.0)[0] == 0.0)
    # The roomiest spot: the open ground's middle away from the town, the pond, the strip and the edges is south of the
    # town (z under 2000) or north of it; it's at least OPEN_MIN clear, flat, and its clear radius is what at() says
    spots = space.spots(least=600.0)
    check("there are spots", len(spots) > 0)
    best = spots[0]
    clear, _ = space.at(best["x"], best["z"])
    check("a spot's clear radius is at()'s", abs(best["clear"] - round(clear)) <= 1)
    check("the flat field's spots are flat", best["arena_spread"] == 0)
    # Nothing closed within its clear radius: walk a ring just inside it
    for k in range(32):
        a = 2 * math.pi * k / 32
        x = best["x"] + math.cos(a) * (best["clear"] - g * 1.5)
        z = best["z"] + math.sin(a) * (best["clear"] - g * 1.5)
        check(f"inside the best spot's clear radius is open ({x:.0f}, {z:.0f})", space.at(x, z)[0] > 0.0)
    # The spots keep apart: no spot's centre is inside a roomier one's clear radius
    for i, a in enumerate(spots):
        for b in spots[:i]:
            check("the spots keep apart", math.hypot(a["x"] - b["x"], a["z"] - b["z"]) >= b["clear"])
    ground_queries()
    scene_settings()
    ways_out()
    finding()
    exit_types()
    survey_ground()
    door_spots()
    way_back()
    doorways()
    print(f"test_survey: ok ({len(spots)} spots, the roomiest {best['clear']} clear at ({best['x']}, {best['z']}))")


if __name__ == "__main__":
    main()
