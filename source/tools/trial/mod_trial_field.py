"""
The trial build's field (tools/kit.py trial writes it into a throwaway checkout as tools/scenes/mod_trial_field.py, over
what new-scene --outdoor --region CLOCK_TOWN started: never into the mod's own lists). A description like any scene's
(tools/scenekit.py), made to try what an outdoor scene has (5.4c): the game's sky over it, its light through the day,
its world map region, and the animated materials:

- one room, a walled square of grass 1600 across under the sky (scenekit.Scene's outdoor, sky 0: clear the first two
  days, clouded the third), its light the game's through the day (scenekit.DayLight's dawn, day, dusk and night, the
  sun moving with the clock) falling on its model, and the clock (En_Test4) in its list, so the day turns in it;
- a pond in its north-east corner, deep enough to swim in (a water box), its surface a see-through scrolling water
  texture (scenekit.Scroll "water");
- a strip of ember paving across it, an opaque scrolling texture (Scroll "lava": only a look, no heat);
- a stone in its north-west corner whose top glows, its colour going round (scenekit.Pulse), its sides cracked rock (a
  still texture, scenekit.Tiled "rock", lit by the day's light as the field is);
- Link comes in from a dark passage in its south wall, whose far floor is the way back out (exit 1), out of the
  trial's door in South Clock Town;
- its region is Clock Town's (REGION_CLOCK_TOWN): the pause map shows Link's face on Clock Town while he's in it;
- two imported models (6.6: tools/trial/trial_models.py's, imported by tools/kit.py trial) on the grass south of the
  ember strip: the crate (Obj_Trial_Crate, a prop drawing its own model) on Link's left as he comes in, and the statue
  (Obj_Trial_Statue, drawing the object of the mod's own OBJECT_MOD_TRIAL_STATUE, which the room's object list loads)
  on his right;
- two skeletons (6.7: tools/kit.py trial's, animated by the game's SkelAnime) straight ahead past them, just before the
  ember strip, either side of the middle: the wooden puppet (Obj_Trial_Puppet, a rig built in Python, in its own
  overlay) on Link's left as he comes in, and the flower (Obj_Trial_Flower, made as in Blender: its skeleton the object
  of the mod's own OBJECT_MOD_TRIAL_FLOWER, which the room's object list loads) on his right, both facing him; and
  left of the puppet the cow (Obj_Trial_Body, new-actor --body: the game's own gCowSkel named by symbol, its object
  the game's OBJECT_COW, which the room's object list loads), facing him too;
- the trial's minigame (6.10): its runner (En_Trial_Runner, tools/kit.py trial makes him with new-actor --kind
  minigame) on the grass west of the way in, facing north: his mark is 700 ahead of him (EN_TRIAL_RUNNER_MARK_DIST),
  past the ember strip.
- the scene kit's climbs and slides: a stone tower east of the pond (TOWER_AT, TOWER: 120 across, 100 high), its
  north face climbable (a ladder's, the surface preset "climbable") and its other three plain, ledges to grab; a small
  tree of the game's (Obj_Tree, its object OBJECT_TREE in the room's list) west of the glow stone; and a slide ramp
  against the north wall (RAMP: 45 degrees, its slope the surface preset "slide", FLOOR_EFFECT_1, the grass at its
  foot), each clear of every other thing of the trial's by LINK_PUSH and 60 at least.

The Trial Dungeon's side chamber leads here (its exit 3).
"""

from modelkit import box, fix_winding_centre, rect
from scenekit import WAY_BACK, DayLight, Place, Pulse, Room, Scene, Scroll, Spawn, Tiled, Water  # noqa: F401

GRASS = (84, 132, 62)
STONE = (150, 142, 130)
SAND = (170, 150, 110)
DARK = (14, 12, 12)
CLIMB = (120, 86, 52)  # The tower's climbable face, a ladder's wood
SLIDE = (128, 124, 120)  # The ramp's slope, smooth grey stone

WATER = Scroll("water", (80, 140, 210, 170), speed=(2, 3), size=160)
EMBERS = Scroll("lava", (255, 120, 40), speed=(0, 2), size=128)
GLOW = Pulse([(255, 90, 20), (255, 200, 60), (255, 140, 30)], frames=60)
CRACKED = Tiled("rock", STONE, size=96)  # The glowing stone's sides: a still texture, lit by the day's light

S = 800  # The square: x and z from -S to S
H = 240  # Its wall's height
POND = ((200, 520), (-480, -160), -120, -20)  # x, z, its floor's height, its water's
SHALLOWS = (260, -30)  # The pond's shallows (wading water): a shelf along its west side, from its west edge to this x,
#                        its top this high (10 under the water)
STRIP = (200, 260)  # The ember paving's z
GLOW_STONE = ((-460, -340), (-460, -340), 60)  # x, z, its height
DOOR, DOOR_H, PASSAGE, EXIT_AT = 50, 150, S + 80, S + 40
# The imported models (6.6): where each stands, its yaw (degrees), and the object the room loads for the statue
CRATE_AT, CRATE_YAW = (-260, 0, 480), 30
STATUE_AT, STATUE_YAW = (260, 0, 440), 200
MODEL_OBJECTS = ["OBJECT_MOD_TRIAL_STATUE"]
RUNNER = (-560, 0, 480)  # The trial's minigame's runner, facing north (his mark at -560, 0, -220)
# The skeletons (6.7): where each stands (facing the way in, +z), and the flower's object
PUPPET_AT = (-90, 0, 340)
FLOWER_AT = (90, 0, 340)
SKELETON_OBJECTS = ["OBJECT_MOD_TRIAL_FLOWER"]
# The body of the game's own (new-actor --body: the cow's skeleton, its object the game's OBJECT_COW, which the room's
# object list loads), on the grass left of the puppet, facing the way in
BODY_AT = (-230, 0, 300)
BODY_OBJECTS = ["OBJECT_COW"]
# The climbs and slides. The tower: its middle (x, z) and its size (x, z across, its height), north face (-z) climbable,
# east of the pond (x 200 to 520) and west of the east wall
TOWER_AT, TOWER = (670, -400), (120, 120, 100)
# The pole: one of the game's small trees (Obj_Tree, params bit 0x8000 clear: small, its top standable), north-west of
# the runner's mark and south of the gallery's chamber, west of the glow stone
TREE_AT, TREE_PARAMS = (-680, 0, -330), 0x0000
TREE_OBJECTS = ["OBJECT_TREE"]
# The slide ramp: its x (west, east), its z (its top against the north wall, its foot), its height; 45 degrees (the
# rise its run), the slope "slide" (FLOOR_EFFECT_1: Player's SlideOnSlope), sliding south onto the grass between the
# glow stone and the middle (x 0). Its top's middle is RAMP_TOP, where a play test step would put him
RAMP = ((-380, -220), (-800, -620), 180)
RAMP_TOP = (-300, 150, -770)  # On the slope, 30 from the wall (Link's radius is 27)
RAMP_YAW = 0  # Down the slope: +z, south


def tower():
    """The tower: (its plain faces, its climbable north face, its top)"""
    (cx, cz), (wx, wz, h) = TOWER_AT, TOWER
    faces = box(cx - wx / 2, cx + wx / 2, 0, h, cz - wz / 2, cz + wz / 2)
    faces = fix_winding_centre(faces, (cx, h / 2, cz))
    # box's faces: +z, -z (north), -x, +x, top, bottom (never seen: the ground's)
    south, north, west, east, top = faces[0], faces[1], faces[2], faces[3], faces[4]
    return [south, west, east], [north], [top]


def ramp():
    """The slide ramp, a wedge against the north wall: (its slope, its two sides)"""
    (x0, x1), (z0, z1), h = RAMP
    slope = [(x0, h, z0), (x1, h, z0), (x1, 0, z1), (x0, 0, z1)]
    west = [(x0, 0, z0), (x0, h, z0), (x0, 0, z1)]
    east = [(x1, 0, z0), (x1, h, z0), (x1, 0, z1)]
    faces = fix_winding_centre([slope, west, east], ((x0 + x1) / 2, h / 3, z0 + (z1 - z0) / 3))
    return [faces[0]], faces[1:]


def ground():
    """The grass around the pond, with the ember strip: (model parts, its floor's faces)"""
    (px0, px1), (pz0, pz1), _, _ = POND
    grass = [rect("y", 0, (-S, S), (-S, pz0), 1),            # north of the pond
             rect("y", 0, (-S, px0), (pz0, pz1), 1),         # west of it
             rect("y", 0, (px1, S), (pz0, pz1), 1),          # east of it
             rect("y", 0, (-S, S), (pz1, STRIP[0]), 1),      # between it and the strip
             rect("y", 0, (-S, S), (STRIP[1], S), 1)]        # south of the strip
    strip = [rect("y", 0, (-S, S), STRIP, 1)]
    return [(GRASS, grass), (EMBERS, strip)], grass + strip


def walls():
    """The square's wall, facing in, with the doorway into the passage in the south side"""
    out = [rect("z", -S, (-S, S), (0, H), 1),       # north
           rect("x", -S, (0, H), (-S, S), 1),       # west
           rect("x", S, (0, H), (-S, S), -1),       # east
           rect("z", S, (-S, -DOOR), (0, H), -1),   # south, either side of the doorway, and over it
           rect("z", S, (DOOR, S), (0, H), -1),
           rect("z", S, (-DOOR, DOOR), (DOOR_H, H), -1)]
    return out


def pond():
    """The pond's pit (its floor, the shallows' shelf on it and its sides) and its water's surface"""
    (x0, x1), (z0, z1), floor_y, water_y = POND
    sx, sy = SHALLOWS
    floor = [rect("y", floor_y, (sx, x1), (z0, z1), 1), rect("y", sy, (x0, sx), (z0, z1), 1)]
    sides = [rect("z", z0, (x0, x1), (floor_y, 0), 1), rect("z", z1, (x0, x1), (floor_y, 0), -1),
             rect("x", x0, (sy, 0), (z0, z1), 1), rect("x", x1, (floor_y, 0), (z0, z1), -1),
             rect("x", sx, (floor_y, sy), (z0, z1), 1)]
    surface = [rect("y", water_y, (x0, x1), (z0, z1), 1)]
    return floor, sides, surface


def glow_stone():
    """A low stone, its top glowing: (its sides, its top)"""
    (x0, x1), (z0, z1), h = GLOW_STONE
    sides = [rect("z", z0, (x0, x1), (0, h), -1), rect("z", z1, (x0, x1), (0, h), 1),
             rect("x", x0, (0, h), (z0, z1), -1), rect("x", x1, (0, h), (z0, z1), 1)]
    top = [rect("y", h, (x0, x1), (z0, z1), 1)]
    return sides, top


def passage():
    """The dark passage out through the south wall: its floor, sides and ceiling, the exit's floor and its dark end"""
    floor = [rect("y", 0, (-DOOR, DOOR), (S, EXIT_AT), 1)]
    sides = [rect("x", -DOOR, (0, DOOR_H), (S, PASSAGE), 1), rect("x", DOOR, (0, DOOR_H), (S, PASSAGE), -1),
             rect("y", DOOR_H, (-DOOR, DOOR), (S, PASSAGE), -1)]
    way_out = [rect("y", 0, (-DOOR, DOOR), (EXIT_AT, PASSAGE), 1)]
    dark = [rect("z", PASSAGE, (-DOOR, DOOR), (0, DOOR_H), -1)]
    return floor, sides, way_out, dark


def field():
    ground_model, ground_floor = ground()
    pond_floor, pond_sides, surface = pond()
    stone_sides, stone_top = glow_stone()
    p_floor, p_sides, way_out, dark = passage()
    wall = walls()
    t_plain, t_climb, t_top = tower()
    r_slope, r_sides = ramp()
    model = ground_model + [(STONE, wall), (SAND, pond_floor), (STONE, pond_sides), (WATER, surface),
                            (CRACKED, stone_sides), (GLOW, stone_top), (STONE, p_floor + p_sides), (DARK, way_out + dark),
                            (STONE, t_plain + t_top), (CLIMB, t_climb), (SLIDE, r_slope), (STONE, r_sides)]
    collision = [("grass", ground_floor), ("stone", wall + pond_sides + stone_sides + stone_top + p_sides + dark),
                 ("dirt", pond_floor), ("stone", p_floor), ("stone", way_out, {"exit": 1}),
                 ("stone", t_plain + t_top + r_sides), ("climbable", t_climb), ("slide", r_slope)]
    models = [Place("ACTOR_OBJ_TRIAL_CRATE", CRATE_AT, rot=(0, CRATE_YAW, 0)),
              Place("ACTOR_OBJ_TRIAL_STATUE", STATUE_AT, rot=(0, STATUE_YAW, 0))]
    skeletons = [Place("ACTOR_OBJ_TRIAL_PUPPET", PUPPET_AT, rot=(0, 0, 0)),
                 Place("ACTOR_OBJ_TRIAL_FLOWER", FLOWER_AT, rot=(0, 0, 0)),
                 Place("ACTOR_OBJ_TRIAL_BODY", BODY_AT, rot=(0, 0, 0))]
    runner = [Place("ACTOR_EN_TRIAL_RUNNER", RUNNER, rot=(0, 180, 0))]
    pole = [Place("ACTOR_OBJ_TREE", TREE_AT, rot=(0, 0, 0), params=TREE_PARAMS)]
    return Room(model=model, collision=collision, places=models + skeletons + runner + pole,
                objects=MODEL_OBJECTS + SKELETON_OBJECTS + BODY_OBJECTS + TREE_OBJECTS)


def scene():
    return Scene(
        about="The trial build's field: the sky, a day's light, a pond, ember paving and a glowing stone",
        rooms=[field()],
        # Link comes in at the passage's mouth, facing into the square (-z), and walks in
        spawns=[Spawn((0, 0, S - 10), yaw=180)],
        exits=[WAY_BACK],
        light=DayLight(),
        music="NA_BGM_TERMINA_FIELD",
        water=[Water(POND[3], (POND[0][0], POND[1][0]), (POND[0][1], POND[1][1]))],
        outdoor=True,
        sky=0,
        region="REGION_CLOCK_TOWN",
    )
