#!/usr/bin/env python3
"""
Walls back to back in a scene of the mod's own (tools/check_scenes.py's walls_back_to_back and back_to_back_errors,
scenekit.LINK_PUSH), on scenes made up here: two rooms' walls on one plane facing away from each other fail, wherever
they are, and so do two stood closer than Link's push, while walls facing each other across a passage and walls side by
side don't; and the generator's own ways (scenekit.Scene.stood): the template's scene with each kind of way between its
rooms (tools/templates/scene.py.in), whose walls are written back to back on the way's plane, passes as the generator
writes it, its way where it was, its walls WAY_WALL apart and its doorway walled round between them; the trial's
dungeon (tools/trial/mod_trial_dungeon.py) passes, its side chamber's wall moved off the wooden door's plane closed at
its south doorway (Scene.way_wall_errors finds the slot without the generator's end caps); and a room drawn by an
imported model is left as it was made, its wall on a way's plane refused; and the ways locked by a key (a door, a
shutter and the boss door, scenekit.KEY_LOCKS) take the game's own lock types, the boss door's object in both its
rooms' lists, a boss door with no key and a hall with one refused. The way walls' check's faces (scenekit._FaceFinder)
answer as _on_face does for every point tried, their boxes hold every point on them, and points a face holds have
every point between them on it. Run by scripts/check.sh, with no ROM.

Usage: tools/test_scenes.py
"""

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import check_scenes  # noqa: E402
import scenekit  # noqa: E402
from modelkit import collision, rect  # noqa: E402
from scenekit import WAY_BACK, Door, Room, Scene, Spawn  # noqa: E402

FAILS = []
STONE = ((128, 118, 104), (150, 142, 130), (96, 90, 84))


def check(what, ok):
    if not ok:
        FAILS.append(what)
        print(f"test_scenes: FAILED: {what}")


def box(x, z, h=200):
    """A closed room's faces, its walls facing in"""
    return ([rect("y", 0, x, z, 1), rect("y", h, x, z, -1), rect("z", z[0], x, (0, h), 1),
             rect("z", z[1], x, (0, h), -1), rect("x", x[0], (0, h), z, 1), rect("x", x[1], (0, h), z, -1)])


def errors_of(faces_by_room, doors=()):
    """back_to_back_errors on a scene of these rooms' faces (each room's camera its own)"""
    parts = [("stone", faces, {"camera": i}) for i, faces in enumerate(faces_by_room)]
    return check_scenes.back_to_back_errors(collision("t", parts, "NULL", scenekit.STATIC_POLYS_MAX, ""))


def made_up():
    """Rooms side by side, their walls as far apart as asked"""
    a = box((-200, 0), (0, 400))
    for gap, fails in ((0, True), (10, True), (int(scenekit.LINK_PUSH) - 1, True), (int(scenekit.LINK_PUSH) + 1, False),
                       (scenekit.WAY_WALL, False)):
        errors = errors_of([a, box((gap, 200 + gap), (0, 400))])
        check(f"two rooms' walls {gap} apart, back to back, {'fail' if fails else 'pass'} ({errors})",
              bool(errors) == fails)
        if errors:
            check(f"the error names both rooms and where ({errors[0]})",
                  "room 0's and room 1's walls" in errors[0] and f"{gap} units apart" in errors[0] and
                  f"between (0, 0, 0) and ({gap}, 200, 400)" in errors[0])
    # Back to back but not overlapping: the second room further along (its walls on the plane, beside the first's)
    check("walls on one plane, one beside the other, pass", errors_of([a, box((0, 200), (400, 800))]) == [])
    # Two walls on one plane facing the same way (a room's wall doubled) never count
    check("walls facing the same way pass",
          errors_of([[rect("x", 0, (0, 100), (0, 200), 1)], [rect("x", 1, (0, 100), (0, 200), 1)]]) == [])
    # Facing each other across a passage 30 wide (in front of each other): a passage, not walls back to back
    passage = [rect("x", -15, (0, 100), (0, 200), 1), rect("x", 15, (0, 100), (0, 200), -1)]
    check("walls facing each other across a passage pass", errors_of([passage]) == [])
    # Facing each other on one plane, or nearly (each just in front of the other): as good as back to back
    check("walls facing each other 1 apart fail",
          errors_of([[rect("x", 0, (0, 100), (0, 200), 1)], [rect("x", 1, (0, 100), (0, 200), -1)]]) != [])
    # One room's own wall, doubled the other way (a thin wall in a room)
    check("a thin wall in one room fails",
          any("room 0's walls" in e for e in errors_of([[rect("z", 0, (0, 100), (0, 100), 1),
                                                         rect("z", 0, (0, 100), (0, 100), -1)]])))


TEMPLATE = HERE / "templates/scene.py.in"


def template(join, rooms=2):
    text = TEMPLATE.read_text()
    for key, value in (("NAME", "mod_test"), ("ABOUT", "a test"), ("ROOMS", str(rooms)), ("KIND", "ROOM_TYPE_DUNGEON"),
                       ("JOIN", join), ("OUTDOOR", "False"), ("REGION", "None")):
        text = text.replace(f"@{key}@", value)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "mod_test.py"
        path.write_text(text)
        return scenekit.load_description(path)


def generator():
    for join in ("door", "shutter", "hall", "opening"):
        scene = template(join)
        col = scene.check("mod_test")
        check(f"the template's scene with a {join} passes as the generator writes it "
              f"({check_scenes.back_to_back_errors(col)})", check_scenes.back_to_back_errors(col) == [])
        written = [p for i in range(len(scene.rooms)) for p in scene.room_parts(i, written=True)]
        written_col = collision("w", written, "NULL", scenekit.STATIC_POLYS_MAX, "")
        check(f"... and fails as its description writes it (both rooms' walls on the {join}'s plane)",
              any("room 0's and room 1's walls stand back to back 0 units apart" in e
                  for e in check_scenes.back_to_back_errors(written_col)))
        check(f"... its doorway still cut at its model's size on the {join}'s plane ({scene.doorway_errors()})",
              scene.doorway_errors() == [])
        way = scene.doors[0]
        check(f"... the {join} where the description put it", way.pos == (0, 0, -300))
        # Each room's wall on the way's plane stood WAY_WALL / 2 back into the room, the room's other walls where they
        # were; the doorway walled round between (a side WAY_WALL / 2 deep at each edge of the gap)
        for room, out in ((0, scenekit.WAY_WALL // 2), (1, -scenekit.WAY_WALL // 2)):
            faces = [f for part in scene.room_parts(room) for f in part[1]]
            plane = [f for f in faces if all(abs(p[2] - (-300 + out)) < 1e-6 for p in f)
                     and abs(scenekit._face_normal(f)[2]) > 0.99]
            check(f"... room {room}'s wall on the {join}'s plane is {abs(out)} back in it", len(plane) == 3)
            sides = [f for f in faces if abs(scenekit._face_normal(f)[0]) > 0.99 and
                     sorted({p[2] for p in f}) == sorted({-300, -300 + out})]
            check(f"... and the doorway's sides between ({len(sides)})", len(sides) == 2)
            model = [f for part in scene.room_model(room) for f in part[1]]
            check(f"... drawn too", sum(1 for f in model if all(abs(p[2] - (-300 + out)) < 1e-6 for p in f)) >= 3)
        if join in ("door", "shutter"):
            near = [min(abs(p[2] - way.pos[2]) for p in f) for f in way.wall()]
            check(f"... the closed {join}'s faces WAY_WALL / 2 out either side ({near})",
                  near == [scenekit.WAY_WALL // 2] * 2)
        check(f"... no moved wall's end left open ({scene.way_wall_errors()})", scene.way_wall_errors() == [])
    imported_room()


class _Model:
    name, output = "test_room", "room"


def imported_room():
    """A room drawn by an imported model: its walls aren't moved (its model is drawn as it was made), and its wall on a
    way's plane is refused"""
    from modelkit import Imported

    scene = template("door")
    written = [list(f) for part in scene.rooms[1].collision for f in part[1]]
    imp = Imported.__new__(Imported)
    imp.model, imp.units, imp.collision = _Model(), 1, scene.rooms[1].collision
    scene.rooms[1].model = [(imp, [])]
    stood = [list(f) for part in scene.stood()[1][1] for f in part[1]]
    check("an imported room's collision is left as it was written", stood == written)
    errors = scene.imported_way_errors()
    check(f"... and its wall on the door's plane refused ({errors})",
          len(errors) == 1 and "room 1 is an imported model's" in errors[0])


def trial():
    scene = scenekit.load_description(HERE / "trial/mod_trial_dungeon.py")
    errors = check_scenes.back_to_back_errors(scene.check("mod_trial_dungeon"))
    check(f"the trial's dungeon has no walls back to back ({errors})", errors == [])
    check(f"... nor a moved wall's end left open ({scene.way_wall_errors()})", scene.way_wall_errors() == [])
    # The side chamber's (room 3's) east wall, moved 20 off the wooden door's plane (x -200 to -220), ends at its south
    # doorway's right edge (x -210, z 200): a cap closes x -220 to -210 there, facing the passage (+z), in both
    cap = [f for part in scene.stood()[3][1] for f in part[1]
           if sorted({p[0] for p in f}) == [-220, -210] and {p[2] for p in f} == {200}]
    check(f"... the side chamber's east wall closed at its south doorway ({cap})",
          len(cap) == 1 and scenekit._face_normal(cap[0]) == (0.0, 0.0, 1.0))
    # Without its end caps the check finds the slot (the fault the generator had)
    caps = scenekit.Scene._way_caps
    try:
        scenekit.Scene._way_caps = lambda self, *args: []
        open_ = scenekit.load_description(HERE / "trial/mod_trial_dungeon.py").way_wall_errors()
    finally:
        scenekit.Scene._way_caps = caps
    check(f"... and without the generator's end caps, the slot found ({open_})",
          any("room 3's wall on its plane" in e and "open at (-211, 4, 200)" in e for e in open_))


def tiled():
    """A still material (scenekit.Tiled): its texture in the scene's file once, however many rooms and parts draw it, each
    room loading it from there before its parts; a texture that isn't one, an alpha, or a face over 32 textures across
    refused"""
    from scenekit import Light, Tiled  # noqa: E402

    floor = [rect("y", 0, (-400, 400), (-400, 400), 1)]
    walls = box((-400, 400), (-400, 400))[2:]

    def scene(parts):
        rooms = [Room(model=parts, collision=[("stone", floor + walls)])]
        return Scene("a test", rooms, [Spawn((0, 0, 0))], [WAY_BACK], light=Light())

    good = scene([(Tiled("rock", (90, 80, 70)), floor), (Tiled("rock", (60, 60, 60), 300), walls[:2]),
                  (Tiled("strata", (70, 60, 50)), walls[2:])])
    try:
        good.check("mod_test")
        room, head = scenekit.room_c("mod_test", good, 0), scenekit.scene_c("mod_test", good)
    except ValueError as e:
        check(f"a scene with still materials makes ({e})", False)
        return
    check(f"its textures listed once each in first use's order ({good.tiled_textures()})",
          good.tiled_textures() == ["rock", "strata"])
    check("the scene's file has each texture once",
          head.count("u64 mod_testTiled_rock[]") == 1 and head.count("u64 mod_testTiled_strata[]") == 1)
    check("the room loads each from the scene's file once, before its parts",
          room.count("gsDPLoadTextureBlock_4b(mod_testTiled_rock,") == 1 and
          room.count("extern u64 mod_testTiled_rock[];") == 1 and
          room.index("gsDPLoadTextureBlock_4b(mod_testTiled_rock,") < room.index("gsDPLoadTextureBlock_4b(mod_testTiled_strata,"))
    check("a still material is no animated one (no segment, its draw config unchanged)",
          good.materials() == [] and good.draw_config("SCENE_DRAW_CFG_DEFAULT") == "SCENE_DRAW_CFG_DEFAULT")
    for what, part in (("a texture that isn't one", (Tiled("velvet", (90, 80, 70)), floor)),
                       ("an alpha", (Tiled("rock", (90, 80, 70, 128)), floor)),
                       ("a face over 32 textures across", (Tiled("rock", (90, 80, 70), 20), floor))):
        try:
            scene([part]).check("mod_test")
            check(f"a still material with {what} is refused", False)
        except ValueError as e:
            check(f"a still material with {what} is refused ({e})", "Tiled" in str(e))


def locks():
    """A way locked by a key (scenekit.KEY_LOCKS, lock={"key": n}) and the boss door: their params the game's lock with
    its switch flag, a boss door refused without its key lock, its doorway its model's (120 by 160) and its object in
    both its rooms' lists (Scene.room_objects), its scene's and rooms' files written (scene_c, room_c); a key lock on a
    hall refused; and the locks' types the decomp's own (En_Door's and Door_Shutter's enums, only with the decomp)"""
    for join, flag, params in (("door", 0x03, 0x83), ("shutter", 0x05, 0x205), ("boss", 0x07, 0x287)):
        scene = template(join)
        scene.doors[0].lock = {"key": flag}
        check(f"a {join} locked by a key has the game's params (0x{scene.doors[0].params():04X})",
              scene.doors[0].params() == params)
        try:
            scene.check("mod_test")
            ok = True
        except ValueError as e:
            ok = str(e)
        check(f"... and passes ({ok})", ok is True)
        check(f"... its doorway cut at its model's size ({scene.doorway_errors()})", scene.doorway_errors() == [])
        check(f"... no moved wall's end left open ({scene.way_wall_errors()})", scene.way_wall_errors() == [])
        has = [scenekit.BOSS_DOOR_OBJECT in scene.room_objects(i) for i in range(2)]
        check(f"... the boss door's object in both its rooms' lists, none for another ({has})",
              has == [join == "boss"] * 2)
        if join == "boss":
            scene.rooms[0].objects, scene.rooms[1].objects = ["OBJECT_FIREFLY"], ["OBJECT_DEKUBABA", "OBJECT_BDOOR"]
            lists = [scene.room_objects(i) for i in range(2)]
            check(f"... at the head of both, each room's own after it ({lists})",
                  lists == [["OBJECT_BDOOR", "OBJECT_FIREFLY"], ["OBJECT_BDOOR", "OBJECT_DEKUBABA"]])
        said = [t for t in scenekit.scene_c("mod_test", scene).splitlines() if f"// 0: a {join}" in t]
        key = "the boss key" if join == "boss" else "a small key"
        check(f"... its files written, its line saying so ({said})", len(said) == 1 and
              f"the {key.split()[-2]} key opens it, switch flag 0x{flag:02X}" in said[0])
        for i in range(2):
            scenekit.room_c("mod_test", scene, i)
    scene = template("boss")
    try:
        scene.check("mod_test")
        refused = ""
    except ValueError as e:
        refused = str(e)
    check(f"a boss door without its key lock is refused ({refused})", "always locked by the boss key" in refused)
    scene = template("hall")
    scene.doors[0].lock = {"key": 1}
    check(f"a hall locked by a key is refused ({scene.check_doors()})",
          any("a lock by a key is a door's" in e for e in scene.check_doors()))
    decomp = HERE.parent / "decomp"
    door_h = decomp / "src/overlays/actors/ovl_En_Door/z_en_door.h"
    shutter_h = decomp / "src/overlays/actors/ovl_Door_Shutter/z_door_shutter.h"
    if not (door_h.exists() and shutter_h.exists()):
        print("== the locks' types: not checked against the decomp's enums, no decomp")
        return
    door = {v: k for k, v in scenekit.enum_names(door_h, "ENDOOR_TYPE_").items()}
    shutter = {v: k for k, v in scenekit.enum_names(shutter_h, "DOORSHUTTER_TYPE_").items()}
    for kind, value in (("door", door.get("ENDOOR_TYPE_LOCKED")), ("shutter", shutter.get("DOORSHUTTER_TYPE_4")),
                        ("boss", shutter.get("DOORSHUTTER_TYPE_BOSS_DOOR"))):
        check(f"KEY_LOCKS[{kind!r}] is the decomp's type ({value})", value is not None and
              scenekit.KEY_LOCKS[kind] == value << 7)


def way_heads():
    """A way's object (scenekit.WAY_OBJECTS) at the same place in both its rooms' lists, only the same objects before
    it (the game keeps a list's head through a room change only as far as it matches: Scene_CommandObjectList): a room
    of several boss doors, a room of none, and two kinds of way objects (a made-up second, as a later kind's would be)
    met in either order"""
    ways = [("boss", (0, 1)), ("boss", (0, 2)), ("door", (2, 3)), ("hall", (3, 4))]
    heads = scenekit.way_heads(ways)
    check(f"each of a room's boss doors' rooms starts with its object, the rest none ({heads})",
          heads == {0: ["OBJECT_BDOOR"], 1: ["OBJECT_BDOOR"], 2: ["OBJECT_BDOOR"]})
    saved = dict(scenekit.WAY_OBJECTS)
    try:
        scenekit.WAY_OBJECTS["hall"] = "OBJECT_MADE_UP"
        for ways in ([("boss", (0, 1)), ("hall", (1, 2)), ("hall", (2, 3)), ("boss", (3, 4))],
                     [("hall", (1, 2)), ("boss", (0, 1)), ("boss", (3, 4)), ("hall", (2, 3))]):
            heads = scenekit.way_heads(ways)
            lists = {room: scenekit.room_object_list(["OBJECT_FIREFLY"], heads.get(room, [])) for room in range(5)}
            kept = []
            for kind, (a, b) in ways:
                both = 0
                while both < min(len(lists[a]), len(lists[b])) and lists[a][both] == lists[b][both]:
                    both += 1
                kept.append(scenekit.WAY_OBJECTS[kind] in lists[a][:both])
            check(f"... with two kinds, each way's object kept through its room change ({lists}: {kept})",
                  all(kept))
    finally:
        scenekit.WAY_OBJECTS.clear()
        scenekit.WAY_OBJECTS.update(saved)


def room_objects():
    """A room's actors' objects in its list, and its list within the object space (check_scenes.room_object_errors):
    the trial's dungeon passes as it is; its Keese's object left out, or the list grown past the slots, is refused. Only
    with the decomp's object table (setup's)"""
    decomp = HERE.parent / "decomp"
    if not (decomp / "include/tables/object_table.h").exists():
        print("== a room's objects: not tried, no decomp")
        return
    scene = scenekit.load_description(HERE / "trial/mod_trial_dungeon.py")
    check(f"the trial's dungeon's rooms' objects pass ({check_scenes.room_object_errors(scene, decomp, HERE.parent)})",
          check_scenes.room_object_errors(scene, decomp, HERE.parent) == [])
    keese = next(r for r in scene.rooms if any(p.actor == "ACTOR_EN_FIREFLY" for p in r.places))
    keese.objects = [o for o in keese.objects if o != "OBJECT_FIREFLY"]
    errors = check_scenes.room_object_errors(scene, decomp, HERE.parent)
    check(f"a Keese without its object is refused ({errors})",
          errors and all("ACTOR_EN_FIREFLY needs OBJECT_FIREFLY" in e for e in errors))
    ids = [o for o in scenekit.objects(decomp) if o.startswith("OBJECT_")][:scenekit.OBJECT_SLOTS]
    keese.objects = ids + ["OBJECT_FIREFLY"]
    errors = check_scenes.room_object_errors(scene, decomp, HERE.parent)
    check(f"a room's list past the object slots is refused ({errors})", any("object slots" in e for e in errors))


def face_finder():
    """scenekit._FaceFinder, what Scene.way_wall_errors tries its points against: its answer _on_face's for random points
    round each of the trial dungeon's faces as the generator writes them and made-up ones (a sliver, a face out of its
    plane, one not convex, one with an edge of no length), many right on a tolerance; its box round a face holding every
    point _on_face finds on it; and where it says a face holds two points, every point between them on that face"""
    import random

    rng = random.Random(7)
    scene = scenekit.load_description(HERE / "trial/mod_trial_dungeon.py")
    faces = [f for model, col in scene.stood() for part in model + col if isinstance(part[1], (list, tuple))
             for f in part[1]]
    faces += [[(0, 0, 0), (100, 0, 0), (100, 0.3, 1)], [(0, 0, 0), (100, 0, 0), (50, 10, 2), (0, 10, 0)],
              [(0, 0, 0), (10, 0, 0), (10, 10, 0), (5, 2, 0), (0, 10, 0)], [(0, 0, 0), (0, 0, 0), (10, 0, 0), (0, 10, 0)]]
    wrong, held, between = [], 0, 0
    for face in faces:
        finder, n = scenekit._FaceFinder([face], 0.5), scenekit._face_normal(face)
        box = scenekit._face_box(face, n, 0.5) if n else None

        def near(spread):
            a, b, t = rng.choice(face), rng.choice(face), rng.random()
            return tuple(round((a[k] + (b[k] - a[k]) * t + rng.uniform(-spread, spread)) * 2) / 2 for k in range(3))

        for _ in range(12):
            pt = near(rng.choice((0.3, 0.6, 1, 3)))
            on = scenekit._on_face(pt, face, 0.5)
            if on != finder.on(pt) or (on and box and not all(box[k] <= pt[k] <= box[k + 3] for k in range(3))):
                wrong.append((face, pt))
            p, q = near(0), near(0)
            if finder.holds(p, q):
                held += 1
                between += all(scenekit._on_face(tuple(p[k] + (q[k] - p[k]) * i / 7 for k in range(3)), face, 0.5)
                               for i in range(1, 7))
    check(f"the way walls' face finder answers as _on_face for every point tried, its boxes holding them ({wrong[:2]})",
          not wrong)
    check(f"... and points it says a face holds have every point between on it ({between} of {held})",
          held > 100 and between == held)


def main():
    made_up()
    face_finder()
    generator()
    trial()
    tiled()
    locks()
    way_heads()
    room_objects()
    if FAILS:
        sys.exit(f"test_scenes: {len(FAILS)} failed")
    print("== walls back to back: found in made-up scenes, none where the generator stands a way's walls apart (their "
          "ends closed), none in the trial's dungeon; the way walls' face finder _on_face's; still materials' textures "
          "in the scene's file once; ways locked by a key with the game's lock types, the boss door's object at the "
          "head of its rooms' lists; a room's objects in its list and its space")


if __name__ == "__main__":
    main()
