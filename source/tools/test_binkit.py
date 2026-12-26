#!/usr/bin/env python3
"""
tools/binkit.py's own tests, and the scene description that tries every part of a scene the binary backend writes.

Run alone (scripts/check.sh does), it holds binkit's C to C's rules where they're easy to get wrong: a literal's type,
signed and unsigned shifts and division, casts, macros (## and an argument expanded before it's put in), brace
elision, IDO's layout of .data, and an error for every name, macro, type and construct it doesn't know.

As a description (scenekit.load_description: its scene()), it's six halls in a row under the sky (the template's halls,
tools/templates/scene.py.in, each joined to the next by another kind of way: a door, a shutter barred until its room is
cleared, a shutter barred until a switch flag, a dark hall and an opening), with a still texture (Tiled) in two rooms
and once more on another part, a scrolling texture both see-through and opaque (Scroll), a colour that pulses (Pulse),
water boxes (one room's, every room's), two paths, actors with half-days, their own cutscenes and the kit's params
macros (MODSOLID_PARAMS, MODENEMY_PARAMS, MODENEMY_OWN), objects, spawns in three rooms, a room of each kind with its own
camera, echo and clock speed, and exits both ways (back the way Link came, and the game's South Clock Town).
tools/check_scene_binary.py writes it lit by the day (DayLight, its own description: outdoors, a sky and a region)
and indoors with its light baked in (a Light), and holds both to IDO's bytes.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from modelkit import rect  # noqa: E402
from scenekit import (DOORWAY, DOORWAYS, WAY_BACK, Cutscene, DayLight, Door, Light, Place, Pulse, Room,  # noqa: E402
                      Scene, ScenePath, Scroll, Spawn, Tiled, Water, entrance)

ROOMS = 6
JOINS = (("door", None), ("shutter", "clear"), ("shutter", 0x05), ("hall", None), ("opening", None))
KINDS = ("ROOM_TYPE_NORMAL", "ROOM_TYPE_DUNGEON", "ROOM_TYPE_INDOORS", "ROOM_TYPE_NORMAL", "ROOM_TYPE_DUNGEON",
         "ROOM_TYPE_NORMAL")
FLOOR, WALL, CEILING, DARK = (128, 118, 104), (150, 142, 130), (96, 90, 84), (14, 12, 12)
ROCK = Tiled("rock", (150, 140, 128), size=192)
STRATA = Tiled("strata", (170, 150, 120), size=160)
WATER = Scroll("water", (80, 140, 210, 170), speed=(2, 3), size=160)
LAVA = Scroll("lava", (255, 120, 40), speed=(0, 2), size=128)
GLOW = Pulse([(255, 90, 20), (255, 200, 60), (255, 140, 30)], frames=40)
W, DEPTH, FRONT, H = 200, 500, 200, 240
DOOR, DOOR_H, PASSAGE, EXIT_AT = 50, 150, 280, 240


def _gap(kind):
    return DOORWAYS.get(kind, DOORWAY)[0] // 2, DOORWAYS.get(kind, DOORWAY)[1]


def wall_with_gap(at, facing, half, top):
    return [rect("z", at, (-W, -half), (0, H), facing), rect("z", at, (half, W), (0, H), facing),
            rect("z", at, (-half, half), (top, H), facing)]


def hall(i, outdoor):
    """Hall i: the template's, its front the way from the hall before (or the doorway out), its back the way on"""
    front, back = FRONT - DEPTH * i, FRONT - DEPTH * (i + 1)
    floor = [rect("y", 0, (-W, W), (back, front), 1)]
    if i == ROOMS - 1:  # (its back strip the exit to South Clock Town, exit 2)
        floor = [rect("y", 0, (-W, W), (back + 80, front), 1)]
        pad = [rect("y", 0, (-W, W), (back, back + 80), 1)]
    sides = [rect("x", -W, (0, H), (back, front), 1), rect("x", W, (0, H), (back, front), -1)]
    walls = sides + (wall_with_gap(front, -1, DOOR, DOOR_H) if i == 0 else wall_with_gap(front, -1, *_gap(JOINS[i - 1][0])))
    walls += wall_with_gap(back, 1, *_gap(JOINS[i][0])) if i < ROOMS - 1 else [rect("z", back, (-W, W), (0, H), 1)]
    ceiling = [] if outdoor else [rect("y", H, (-W, W), (back, front), -1)]
    floor_look = {2: ROCK, 3: WATER, 4: LAVA}.get(i, FLOOR)
    wall_look = {4: GLOW, 5: STRATA}.get(i, WALL)
    model = [(floor_look, floor), (wall_look, walls)] + ([(CEILING, ceiling)] if ceiling else [])
    collision = [("stone", floor + walls + ceiling)]
    if i == 5:
        model.append((ROCK, sides[:1]))  # (Tiled again, a texture already in the scene's file)
        model[1] = (STRATA, walls[1:])
        model.append((DARK, pad))
        collision.append(("stone", pad, {"exit": 2}))
    if i == 0:
        passage = [rect("y", 0, (-DOOR, DOOR), (FRONT, EXIT_AT), 1), rect("x", -DOOR, (0, DOOR_H), (FRONT, PASSAGE), 1),
                   rect("x", DOOR, (0, DOOR_H), (FRONT, PASSAGE), -1), rect("y", DOOR_H, (-DOOR, DOOR), (FRONT, PASSAGE), -1)]
        way_out = [rect("y", 0, (-DOOR, DOOR), (EXIT_AT, PASSAGE), 1)]
        dark = [rect("z", PASSAGE, (-DOOR, DOOR), (0, DOOR_H), -1)]
        model += [(FLOOR, passage[:1]), (WALL, passage[1:3]), (CEILING, passage[3:]), (DARK, way_out + dark)]
        collision += [("stone", passage + dark), ("stone", way_out, {"exit": 1})]
    places, objects = [], []
    if i == 0:
        places.append(Place("ACTOR_OBJ_MOD_SOLID", (100, 0, 0), (0, 45, 0),
                            params="MODSOLID_PARAMS(MOD_SOLID_FLOOR_SWITCH, 0x05, MODSOLID_HOLD)"))
    if i == 1:
        places.append(Place("ACTOR_EN_FIREFLY", (0, 60, -700), (0, 180, 0), half_days=0x0F0,
                            params="MODENEMY_PARAMS(0x90, 3, MODENEMY_STAY_SWITCH | MODENEMY_OWN(2))",
                            cs=Cutscene(priority=700, chime=True)))
        objects.append("OBJECT_FIREFLY")
    if i == 2:
        places += [Place("ACTOR_OBJ_TSUBO", (-120, 0, -1150), params=0x0010, half_days=0x003),
                   Place("ACTOR_OBJ_TSUBO", (120, 0, -1150), (10, 0, 350), params=-2,
                         cs=(Cutscene(), Cutscene(priority=600, hud=1, end_cam=0, letterbox=27, length=90))),
                   # (a chest's switch flag in its plain z rotation, the id's 0x2000 bit: the Zelda maker's chests)
                   Place("ACTOR_EN_BOX", (0, 0, -1250), (0, 90, 12), params=0x0C2A, half_days=0x005, raw_z=True)]
        objects += ["OBJECT_TSUBO", "OBJECT_BOX"]
    return Room(model=model, collision=collision, places=places, objects=objects, kind=KINDS[i],
                echo={3: 5}.get(i, 0), time_speed={3: 0}.get(i, 3), camera={4: "CAM_SET_DUNGEON1"}.get(i))


def scene(outdoor=True):
    return Scene(
        about="the binary backend's test: every part of a scene it writes",
        rooms=[hall(i, outdoor) for i in range(ROOMS)], entrances=5,
        spawns=[Spawn((0, 0, FRONT - 10), yaw=180), Spawn((0, 0, -1050), yaw=90, room=2, mode="PLAYER_START_MODE_B"),
                Spawn((50, 0, -2300), yaw=0, room=5, mode="PLAYER_START_MODE_F")],
        exits=[WAY_BACK, entrance("SOUTH_CLOCK_TOWN", 0)],
        light=DayLight() if outdoor else Light(fog=(40, 40, 60), z_far=6400),
        music="NA_BGM_TERMINA_FIELD", ambience="AMBIENCE_ID_13",
        doors=[Door(kind, (0, 0, FRONT - DEPTH * (i + 1)), 180, (i, i + 1), lock=lock)
               for i, (kind, lock) in enumerate(JOINS)],
        water=[Water(-20, (-150, -1450), (150, -1350), room=3), Water(-40, (-100, -2000), (100, -1900))],
        outdoor=outdoor, sky=1 if outdoor else 0, region="REGION_CLOCK_TOWN" if outdoor else None,
        paths=[ScenePath([(0, 0, FRONT - 120), (0, 0, FRONT - DEPTH + 120), (W - 80, 0, FRONT - DEPTH + 120)]),
               ScenePath([(-100, 0, -2200), (100, 0, -2200)])],
    )


# ---------------------------------------------------------------------------------------------------------------------
# binkit's own tests

FAILED = []


def check(what, ok):
    print(("ok: " if ok else "FAILED: ") + what)
    if not ok:
        FAILED.append(what)


def refuses(what, fn, needle):
    import binkit  # noqa: E402

    try:
        fn()
    except binkit.BinError as e:
        check(f"{what} ({e})", needle in str(e))
        return
    check(f"{what}: taken", False)


def main():
    import binkit  # noqa: E402

    lit = binkit.literal
    check("0x7FFFFFFF is an int, 0x80000000 unsigned, 3000000000 unsigned long, 0xDDDDDDDDDD68DDDD a long long",
          lit("0x7FFFFFFF") == (0x7FFFFFFF, False, 32) and lit("0x80000000")[1] and lit("3000000000")[1]
          and lit("0xDDDDDDDDDD68DDDD") == (0xDDDDDDDDDD68DDDD, True, 64) and lit("0x3F")[0] == 63 and lit("010")[0] == 8)
    asm = binkit.Assembler({"A": 5, "PASTE": {"params": ["x"], "body": "A_##x"}, "A_B": 7,
                            "TWICE": {"params": ["x"], "body": "((x) * 2)"}})
    value = asm._pp.value
    tok = binkit.tokenize
    check("(-1) >> 1 is -1, (u32)-1 >> 1 is 0x7FFFFFFF, -7 / 2 is -3, -7 % 2 is -1",
          value(tok("(-1) >> 1"))[0] == -1 and value(tok("(u32)-1 >> 1"))[0] == 0x7FFFFFFF
          and value(tok("-7 / 2"))[0] == -3 and value(tok("-7 % 2"))[0] == -1)
    check("(u8)-1 is 255, (s8)0x80 is -128, ~0 is -1, 1 << 31 is negative, -1 < 0u is false",
          value(tok("(u8)-1"))[0] == 255 and value(tok("(s8)0x80"))[0] == -128 and value(tok("~0"))[0] == -1
          and value(tok("1 << 31"))[0] < 0 and value(tok("-1 < 0u"))[0] == 0)
    check("## pastes before expanding (PASTE(B) is A_B, 7), an argument is expanded before it's put in (TWICE(A) 10)",
          value(tok("PASTE(B)"))[0] == 7 and value(tok("TWICE(A)"))[0] == 10)
    unit = asm.assemble("u8 a[1] = { 1 };\ns16 b[] = { 2 };\nu8 c[3] = { 3, 4 };\nVec3s v[] = { 1, 2, 3, { 4 } };\n"
                        "Gfx g[] = { gsSPEndDisplayList() };\nu8 last[1] = { 0x55 };\n"
                        "extern Vec3s other[];\nu32 p[] = { (u32)&v[1], (uintptr_t)(other + 2), 0 };\n")
    check(f"IDO's .data layout: each object at 4 at least, 8 for a Gfx, the whole padded to 16 ({unit.symbols})",
          unit.symbols == {"a": 0, "b": 4, "c": 8, "v": 12, "g": 24, "last": 32, "p": 36} and len(unit.data) == 48)
    check("brace elision and zeros after the last given", bytes(unit.data[8:24]).hex() ==
          "030400000001000200030004" + "00000000")
    linked = unit.link(3, {"other": 0x02000100})
    check("addresses linked at the segment, an extern's given", linked[36:44].hex() == "030000120200010c")
    check("a display list macro as the GBI writes it", bytes(unit.data[24:32]).hex() == "df00000000000000")
    refuses("a name it doesn't know", lambda: asm.assemble("s16 x[] = { NOPE };"), "NOPE")
    refuses("a type it doesn't know", lambda: asm.assemble("Nope x[] = { 1 };"), "Nope")
    refuses("a const object", lambda: asm.assemble("const s16 x[] = { 1 };"), "const")
    refuses("a float", lambda: asm.assemble("s16 x[] = { 1.5f };"), "float")
    refuses("a macro without its arguments", lambda: asm.assemble("s16 x[] = { TWICE };"), "TWICE")
    refuses("a conditional", lambda: asm.assemble("#if 1\ns16 x[] = { 1 };\n#endif"), "#if")
    refuses("an object without an initializer", lambda: asm.assemble("s16 x[4];"), ".bss")
    refuses("a call", lambda: asm.assemble("s16 x[] = { f(1) };"), "f")
    refuses("too many items", lambda: asm.assemble("Vec3s x = { 1, 2, 3, 4 };"), "more items")
    refuses("an address in a halfword", lambda: asm.assemble("s16 y[] = { 1 };\ns16 x[] = { (s16)y };"), "address")
    if FAILED:
        sys.exit(f"{len(FAILED)} failed")
    print("binkit: all passed")


if __name__ == "__main__":
    main()
