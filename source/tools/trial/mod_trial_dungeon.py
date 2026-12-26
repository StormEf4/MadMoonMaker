"""
The trial build's dungeon (tools/kit.py trial writes it into a throwaway checkout as tools/scenes/mod_trial_dungeon.py,
over what new-scene --rooms 6 --dungeon started: never into the mod's own lists). A description like any scene's
(tools/scenekit.py), made to try every way between rooms the kit has, a camera a room, a puzzle on the kit's pieces and
names, a fight behind a shutter, water, and exits both ways:

- room 0, the entry (stone): Link comes in at its south doorway, whose dark passage is the way back out (exit 1); a
  corridor north through a dark loading hall (En_Holl) into room 1, a wooden door (En_Door) west into room 3, and an
  east doorway whose dark passage leads to South Clock Town (exit 4), where tools/kit.py trial's place line (an EXIT
  with MODPLACE_ARRIVE) lands Link at a spot of its own, in sight of the trial's door;
- room 1, the puzzle (green): a floor switch in the middle, a gate (5.3's pieces, both on switch flag 0x01) against
  the shutter in its north wall, and the event Obj_Trial_Event (5.2's names: tools/kit.py new-actor --kind event) by
  the west wall, which waits on the same flag and shows its chest appearing (chest flag 0x01); once it's solved, a
  stone block of the kit's in the south-east corner (200, 0, -550), from a place line of tools/kit.py trial's that needs
  the event's place flag (not this description's: it's there only while the flag is set);
- room 2, the fight (red, its own camera, CAM_SET_DUNGEON1), its south wall on the puzzle room's north wall's plane,
  the shutter's (the generator stands the two apart, scenekit.WAY_WALL: two rooms' walls back to back push Link
  through, scenekit.LINK_PUSH): three Keese, and the trial's enemy En_Trial_Enemy (the enemy template's: tools/kit.py
  new-actor --kind enemy) facing the way in, its drop the game's table 0x90 (rupees,
  always) and kept dead for the cycle by switch flag 0x02; the shutter Link came in by is barred until they're all dead
  (the game's room clear, lock "clear"), and stays open once the room's cleared. A second of it in the far corner,
  facing the far wall (it doesn't see Link come in), kept dead by switch flag 0x03: the developer kit's (its one hit
  kills, the play test's step after the first enemy's); two more for the enemy kit's own pieces (the play test's "the
  trial's enemy: the kit"): one by the shutter facing the east wall, hidden but to the Lens of Truth (its params' own
  first bit, MODENEMY_OWN(1)) and kept dead by switch flag 0x04, and one in the far west corner facing the west wall,
  kept dead by a place flag of the trial's (MOD_PLACE_FLAG_EN_TRIAL_ENEMY_KILLED, a cycle row tools/kit.py trial adds);
- room 3, the side chamber (blue): a shallow pool (a water box) and a passage west whose far floor leads to the Trial
  Hall (exit 2), the template's own scene, whose way back takes Link out of the trial's door, and a passage south whose
  far floor leads to the Trial Field (exit 3: tools/trial/mod_trial_field.py, outdoors), whose way back does too;
- room 4, the niche (green, like the puzzle room): a small chamber east of the puzzle room behind a shutter in its east
  wall that's barred from the puzzle room until the floor switch's flag (0x01) is set (a shutter's switch lock).
- room 5, the boss room (purple): a hall north of the side chamber behind a shutter in its north wall, the trial's room
  boss (Boss_Trial_Room, the room boss template's: tools/kit.py new-actor --kind room_boss) brought in by its encounter
  line (tools/kit.py trial's) each time Link comes in, waiting in its middle facing the shutter; the shutter is barred
  from inside until the room's cleared (lock "clear"), which the boss's fight holds off until it's beaten
  (ModRoom), and stays open once it is.

Every room is a dungeon's (the game spawns the clock as the scene starts; the sub-keep GAMEPLAY_DANGEON_KEEP). Its
world map region is Clock Town's (5.4c): the pause map shows Link's face there while he's inside.

Its rooms' walls are written where the rooms meet, on each way's plane: the generator stands them WAY_WALL apart there
(each 20 back into its own room, scenekit.Scene.stood), so the rooms Link walks in are that much smaller at a way's
wall than their boxes here. Walls of two rooms that face away from each other with no way between them stand
scenekit.LINK_PUSH apart or more as written (tools/check_scenes.py fails them otherwise): the boss room's east wall
and the puzzle room's west wall.
"""

from modelkit import rect
from scenekit import WAY_BACK, WAY_WALL, Door, Light, Place, Room, Scene, Spawn, Water, entrance

STONE = ((128, 118, 104), (150, 142, 130), (96, 90, 84))
GREEN = ((100, 128, 96), (120, 150, 112), (76, 96, 70))
RED = ((132, 96, 88), (156, 112, 100), (96, 70, 64))
BLUE = ((96, 108, 132), (112, 126, 156), (70, 80, 96))
PURPLE = ((112, 96, 128), (132, 112, 150), (84, 70, 96))
DARK = (14, 12, 12)
POOL = (40, 90, 150)

SWITCH, CHEST = 0x01, 0x01
EVENT_PARAMS = (CHEST << 7) | SWITCH  # Obj_Trial_Event's (chest << 7) | switch
KEESE = 2  # KEESE_NORMAL_FLY (ovl_En_Firefly)
# The trial's enemy's params (mod_enemy.h): rupees always (the game's drop table 0x90), and dead for the cycle once
# killed (the room's switch flag 0x02)
ENEMY_FLAG = 0x02
ENEMY_PARAMS = f"MODENEMY_PARAMS(0x90, {ENEMY_FLAG}, MODENEMY_STAY_SWITCH)"
# The second, for the developer kit's one hit kills (src/mod_dev.h): its own switch flag, and where it waits, facing
# the far wall (-z) in the far right corner, so the first enemy's fight is between Link and the first alone
DEV_ENEMY_FLAG = 0x03
DEV_ENEMY_PARAMS = f"MODENEMY_PARAMS(0x90, {DEV_ENEMY_FLAG}, MODENEMY_STAY_SWITCH)"
DEV_ENEMY_POS = (170, 0, -1440)
# Two more for the enemy kit's own pieces (the play test's "the trial's enemy: the kit"): one hidden but to the Lens of
# Truth (the template's own first bit, MODENEMY_OWN(1)), by the shutter's east side facing the east wall, kept dead by
# its own switch flag; and one kept dead by a place flag of the trial's (a cycle row tools/kit.py trial adds), in the
# far west corner facing the west wall. Both face away from where the first two are fought, so neither joins in
LENS_ENEMY_FLAG = 0x04
LENS_ENEMY_PARAMS = f"MODENEMY_PARAMS(0x90, {LENS_ENEMY_FLAG}, MODENEMY_STAY_SWITCH | MODENEMY_OWN(1))"
LENS_ENEMY_POS = (170, 0, -1100)
PLACE_ENEMY_FLAG = "MOD_PLACE_FLAG_EN_TRIAL_ENEMY_KILLED"
PLACE_ENEMY_PARAMS = f"MODENEMY_PARAMS(0x90, {PLACE_ENEMY_FLAG}, MODENEMY_STAY_PLACE)"
PLACE_ENEMY_POS = (-120, 0, -1440)


def wall(axis, at, span, facing, h, gaps=()):
    """A wall across `axis` ("x" or "z") at `at`, along `span` (the other way), `h` tall, facing `facing`, with
    gaps (from, to, top) in it: a doorway's sides and the wall over it"""
    pieces, at_ = [], span[0]
    for g0, g1, top in sorted(gaps):
        if g0 > at_:
            pieces.append(((at_, g0), (0, h)))
        pieces.append(((g0, g1), (top, h)))
        at_ = g1
    if at_ < span[1]:
        pieces.append(((at_, span[1]), (0, h)))
    if axis == "z":
        return [rect("z", at, a, b, facing) for a, b in pieces]
    return [rect("x", at, b, a, facing) for a, b in pieces]


def box(x, z, h, colours, south=(), north=(), west=(), east=()):
    """A room x[0]..x[1] by z[0]..z[1], `h` tall, its walls with gaps (from, to, top) in them: (model, collision)"""
    floor, wall_c, ceiling_c = colours
    floors = [rect("y", 0, x, z, 1)]
    ceiling = [rect("y", h, x, z, -1)]
    walls = (wall("z", z[0], x, 1, h, north) + wall("z", z[1], x, -1, h, south) +
             wall("x", x[0], z, 1, h, west) + wall("x", x[1], z, -1, h, east))
    return [(floor, floors), (wall_c, walls), (ceiling_c, ceiling)], [("stone", floors + walls + ceiling)]


def corridor(x, z, h, colours):
    """A corridor along z, open at both ends: (model, collision)"""
    floor, wall_c, ceiling_c = colours
    floors, ceiling = [rect("y", 0, x, z, 1)], [rect("y", h, x, z, -1)]
    walls = [rect("x", x[0], (0, h), z, 1), rect("x", x[1], (0, h), z, -1)]
    return [(floor, floors), (wall_c, walls), (ceiling_c, ceiling)], [("stone", floors + walls + ceiling)]


def room(parts, places=(), objects=(), camera=None):
    model, collision = [], []
    for m, c in parts:
        model += m
        collision += c
    return Room(model=model, collision=collision, places=places, objects=objects, kind="ROOM_TYPE_DUNGEON",
                camera=camera)


def entry():
    # Its west gap the wooden door's model's size (scenekit.DOORWAYS["door"], 60 by 100)
    hall = box((-200, 200), (-300, 200), 240, STONE, south=[(-50, 50, 150)], north=[(-60, 60, 160)],
               west=[(-30, 30, 100)], east=[(-50, 50, 150)])
    floor, wall_c, ceiling_c = STONE
    passage = [rect("y", 0, (-50, 50), (200, 240), 1)]
    sides = [rect("x", -50, (0, 150), (200, 280), 1), rect("x", 50, (0, 150), (200, 280), -1),
             rect("y", 150, (-50, 50), (200, 280), -1)]
    way_out = [rect("y", 0, (-50, 50), (240, 280), 1)]
    dark = [rect("z", 280, (-50, 50), (0, 150), -1)]
    out = ([(floor, passage), (wall_c, sides[:2]), (ceiling_c, sides[2:]), (DARK, way_out + dark)],
           [("stone", passage + sides + dark), ("stone", way_out, {"exit": 1})])
    # The east doorway's passage, to South Clock Town (exit 4)
    e_passage = [rect("y", 0, (200, 240), (-50, 50), 1)]
    e_sides = [rect("z", -50, (200, 280), (0, 150), 1), rect("z", 50, (200, 280), (0, 150), -1),
               rect("y", 150, (200, 280), (-50, 50), -1)]
    e_way_out = [rect("y", 0, (240, 280), (-50, 50), 1)]
    e_dark = [rect("x", 280, (0, 150), (-50, 50), -1)]
    east = ([(floor, e_passage), (wall_c, e_sides[:2]), (ceiling_c, e_sides[2:]), (DARK, e_way_out + e_dark)],
            [("stone", e_passage + e_sides + e_dark), ("stone", e_way_out, {"exit": 4})])
    return room([hall, out, east, corridor((-60, 60), (-400, -300), 160, STONE)])


# The niche's shutter in the puzzle room's east wall (its doorway the shutter's model's size, scenekit.DOORWAYS)
NICHE_Z = -800


def puzzle():
    hall = box((-250, 250), (-1000, -500), 260, GREEN, south=[(-60, 60, 160)], north=[(-40, 40, 110)],
               east=[(NICHE_Z - 40, NICHE_Z + 40, 110)])
    places = [
        Place("ACTOR_OBJ_MOD_SOLID", (0, 0, -700), params=f"MODSOLID_PARAMS(MOD_SOLID_FLOOR_SWITCH, {SWITCH}, 0)"),
        # (in front of the shutter's doorway: the wall's face there 20 out from the shutter, scenekit.WAY_WALL, and the
        # gate 15 thick)
        Place("ACTOR_OBJ_MOD_SOLID", (0, 0, -1000 + WAY_WALL // 2 + 8), params=f"MODSOLID_PARAMS(MOD_SOLID_GATE, "
              f"{SWITCH}, 0)"),
        Place("ACTOR_OBJ_TRIAL_EVENT", (-200, 0, -800), rot=(0, 90, 0), params=EVENT_PARAMS),
    ]
    return room([hall, corridor((-60, 60), (-500, -400), 160, GREEN)], places)


def fight():
    hall = box((-250, 250), (-1500, -1000), 240, RED, south=[(-40, 40, 110)])
    keese = [Place("ACTOR_EN_FIREFLY", pos, params=KEESE)
             for pos in ((-120, 100, -1250), (120, 100, -1300), (0, 120, -1400))]
    # The template's enemy, in the middle facing the shutter Link comes in by (+z)
    enemy = [Place("ACTOR_EN_TRIAL_ENEMY", (0, 0, -1250), params=ENEMY_PARAMS)]
    # The developer kit's: facing the far wall, away from the way in
    enemy.append(Place("ACTOR_EN_TRIAL_ENEMY", DEV_ENEMY_POS, rot=(0, 180, 0), params=DEV_ENEMY_PARAMS))
    # The kit's own pieces': hidden but to the Lens, facing east; kept by a place flag, facing west
    enemy.append(Place("ACTOR_EN_TRIAL_ENEMY", LENS_ENEMY_POS, rot=(0, 90, 0), params=LENS_ENEMY_PARAMS))
    enemy.append(Place("ACTOR_EN_TRIAL_ENEMY", PLACE_ENEMY_POS, rot=(0, 270, 0), params=PLACE_ENEMY_PARAMS))
    return room([hall], keese + enemy, objects=["OBJECT_FIREFLY"], camera="CAM_SET_DUNGEON1")


def niche():
    """A small chamber behind the switch-locked shutter, east of the puzzle room"""
    hall = box((250, 450), (NICHE_Z - 100, NICHE_Z + 100), 160, GREEN, west=[(NICHE_Z - 40, NICHE_Z + 40, 110)])
    return room([hall])


# The boss room's shutter in the side chamber's north wall (its doorway the shutter's model's size, scenekit.DOORWAYS)
BOSS_DOOR_X = -500
# Its east wall: back to back with the puzzle room's west wall (x -250), with no way between them, so WAY_WALL behind it
# (closer than scenekit.LINK_PUSH, the game would push Link through from one room into the other)
BOSS_EAST = -250 - WAY_WALL


def side():
    hall = box((-600, -200), (-200, 200), 200, BLUE, east=[(-30, 30, 100)], west=[(-50, 50, 150)],
               south=[(-290, -210, 150)], north=[(BOSS_DOOR_X - 40, BOSS_DOOR_X + 40, 110)])
    floor, wall_c, ceiling_c = BLUE
    passage = [rect("y", 0, (-640, -600), (-50, 50), 1)]
    sides = [rect("z", -50, (-680, -600), (0, 150), 1), rect("z", 50, (-680, -600), (0, 150), -1),
             rect("y", 150, (-680, -600), (-50, 50), -1)]
    way_out = [rect("y", 0, (-680, -640), (-50, 50), 1)]
    dark = [rect("x", -680, (0, 150), (-50, 50), 1)]
    pool = [rect("y", 30, (-500, -300), (60, 180), 1)]
    out = ([(floor, passage), (wall_c, sides[:2]), (ceiling_c, sides[2:]), (DARK, way_out + dark), (POOL, pool)],
           [("stone", passage + sides + dark), ("stone", way_out, {"exit": 2})])
    # The passage south, to the Trial Field (exit 3)
    s_passage = [rect("y", 0, (-290, -210), (200, 240), 1)]
    s_sides = [rect("x", -290, (0, 150), (200, 280), 1), rect("x", -210, (0, 150), (200, 280), -1),
               rect("y", 150, (-290, -210), (200, 280), -1)]
    s_way_out = [rect("y", 0, (-290, -210), (240, 280), 1)]
    s_dark = [rect("z", 280, (-290, -210), (0, 150), -1)]
    south = ([(floor, s_passage), (wall_c, s_sides[:2]), (ceiling_c, s_sides[2:]), (DARK, s_way_out + s_dark)],
             [("stone", s_passage + s_sides + s_dark), ("stone", s_way_out, {"exit": 3})])
    return room([hall, out, south])


def boss():
    """The boss room north of the side chamber: its boss is its encounter line's (tools/kit.py trial), not this list's"""
    hall = box((-760, BOSS_EAST), (-760, -200), 240, PURPLE, south=[(BOSS_DOOR_X - 40, BOSS_DOOR_X + 40, 110)])
    return room([hall])


def scene():
    return Scene(
        about="The trial build's dungeon: a loading hall, a door, shutters, a puzzle, a fight, a pool, two ways on and a "
              "boss's room",
        rooms=[entry(), puzzle(), fight(), side(), niche(), boss()],
        # Link comes in at room 0's south doorway, facing into it (-z), and walks in
        spawns=[Spawn((0, 0, 190), yaw=180)],
        exits=[WAY_BACK, entrance("MOD_TRIAL_HALL", 0), entrance("MOD_TRIAL_FIELD", 0),
               entrance("SOUTH_CLOCK_TOWN", 0)],
        light=Light(),
        music="NA_BGM_CAVERN",
        keep="GAMEPLAY_DANGEON_KEEP",
        doors=[
            # The dark hall in the corridor north of room 0: it faces room 0 (+z), room 1 behind it
            Door("hall", (0, 0, -400), 0, (1, 0)),
            # The fight's shutter in room 1's north wall, facing room 2 (-z): barred from room 2 until it's cleared
            Door("shutter", (0, 0, -1000), 180, (1, 2), lock="clear"),
            # The wooden door in room 0's west wall, facing room 3 (-x)
            Door("door", (-200, 0, 0), 270, (0, 3)),
            # The niche's shutter in room 1's east wall, facing room 1 (-x): barred from it until switch flag 0x01
            Door("shutter", (250, 0, NICHE_Z), 270, (4, 1), lock=SWITCH),
            # The boss room's shutter in room 3's north wall, facing room 5 (-z): barred from it until it's cleared
            Door("shutter", (BOSS_DOOR_X, 0, -200), 180, (3, 5), lock="clear"),
        ],
        water=[Water(30, (-500, 60), (-300, 180), room=3)],
        region="REGION_CLOCK_TOWN",
    )
