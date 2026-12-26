#ifndef MOD_BOSS_TERRAIN_H
#define MOD_BOSS_TERRAIN_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_boss_names.h" // A boss's names for the general pieces

struct Actor;
struct Player;
struct PlayState;
struct ModBossRoom;

/**
 * Mod: the boss kit's part about the ground, the arena and the sky (z_mod_boss_terrain.c): what the ground under a
 * point is, the wall round a fight, and the light. Included at the end of mod_boss.h: a boss includes only that.
 *
 * A time stop wins: everything here is a query or is called from a boss's own update, so it's frozen with
 * the boss.
 */

// ---------------------------------------------------------------------------------------------------------------------
// The ground

// The ground (or a roof) under `pos`, looking down from `above` higher; BGCHECK_Y_MIN if there's nothing
f32 ModBoss_FloorBelow(struct PlayState* play, Vec3f* pos, f32 above);
// Whether the ground under `pos` is dry land: a floor within 80 above it or anywhere below, under no more than 20 of
// water. Older than ModBoss_ProbeGround, and kept as it was (the first boss's spots are picked on it): it calls a pit's
// void floor, lava and a loading zone dry land. New code asks ModBoss_ProbeGround and ModBoss_IsSafeGround
s32 ModBoss_IsDryLand(struct PlayState* play, Vec3f* pos);
// Whether there's open ground at `to` (its x and z) that something standing at `from` could walk to: dry land, at
// most `maxStep` higher or lower, and nothing solid in between (a wall, a cliff, a rise in the ground: checked at
// chest height). If there is, `to` is put on it. For a spot to bring something in where it can be seen, or a way to
// run that doesn't end in a wall or the sea
s32 ModBoss_OpenGround(struct PlayState* play, Vec3f* from, Vec3f* to, f32 maxStep);

// What the ground under a point is (ModBoss_ProbeGround)
typedef enum ModBossGroundKind {
    /* 0 */ MODBOSS_GROUND_NONE,      // No floor under it (a bottomless drop), or it's outside the scene's collision
    /* 1 */ MODBOSS_GROUND_LAND,
    /* 2 */ MODBOSS_GROUND_SHALLOW,   // Water over ground, no deeper than the `wade` asked
    /* 3 */ MODBOSS_GROUND_DEEP,      // Water too deep to stand in
    /* 4 */ MODBOSS_GROUND_VOID,      // A pit's floor: it voids Link out as he falls near it (a scene reload)
    /* 5 */ MODBOSS_GROUND_VOID_TOUCH // A floor that voids him the moment he stands on it
} ModBossGroundKind;

// What it does to whoever stands on it (ModBossGround's flags)
#define MODBOSS_GROUND_HURTS (1 << 0)    // It burns: lava, hot rock (a Goron walks it unhurt)
#define MODBOSS_GROUND_ICE (1 << 1)      // Slippery
#define MODBOSS_GROUND_SINKS (1 << 2)    // Sand, quicksand, deep snow
#define MODBOSS_GROUND_STEEP (1 << 3)    // A slide, or steeper than about 45 degrees
#define MODBOSS_GROUND_CONVEYOR (1 << 4) // It carries what stands on it
#define MODBOSS_GROUND_MOVING (1 << 5)   // A platform's (an actor's): it may move away
#define MODBOSS_GROUND_EXIT (1 << 6)     // A loading zone: Link on it leaves the scene

typedef struct ModBossGround {
    f32 floorY;    // BGCHECK_Y_MIN when there's none
    f32 waterY;    // The water's surface over it, BGCHECK_Y_MIN when there's none
    Vec3f normal;  // The floor's facing (straight up when there's none)
    struct CollisionPoly* poly; // NULL when there's none
    s32 bgId;      // BGCHECK_SCENE, or the platform's
    void* waterBox; // The water box it's under (the same pointer: the same water), NULL when none
    u8 kind;       // ModBossGroundKind
    u8 flags;      // MODBOSS_GROUND_*
    u8 floorType;  // The game's FloorType
    u8 material;   // The game's SurfaceMaterial (its footsteps, its dust)
} ModBossGround;

// What's under `pos`, looking down from `above` higher, as the game will treat whoever stands there: its height, any
// water over it (SHALLOW when it's no deeper than `wade`) and what it does (flags). `forActor`: NULL for a spot or a
// projectile; the boss, so its own platform isn't its ground; Link (&player->actor), so his own floors count, though
// for where he stands Player's own floor (player->actor.floorPoly, floorHeight, player->floorProperty) is what his void
// test reads. Only the water that's on in Link's room is known (the game's water lookup is his room's): a boss in
// another room sees none. Returns the kind
s32 ModBoss_ProbeGround(struct PlayState* play, struct Actor* forActor, Vec3f* pos, f32 above, f32 wade,
                        ModBossGround* out);
// Ground something may be put or stand on: land or shallow water, not burning, steep, an exit or quicksand
s32 ModBoss_IsSafeGround(ModBossGround* ground);
// `pos` put on the ground that belongs to it on uneven, many-levelled ground: the floor under it within `down`, or,
// with none that near (it's inside a rise), the highest within `up` above it. A roof, bridge or balcony over it isn't
// taken while there's ground below, and a valley far under a cliff's edge isn't taken at all. False, `pos` as it was,
// when there's neither. (Inside a hill with a cave under it, the cave's floor within `down` is taken)
s32 ModBoss_SnapToGround(struct PlayState* play, Vec3f* pos, f32 up, f32 down);
// The underside of whatever's over `pos` within `reach` (a ceiling, a bridge, the storey above, a ledge), or
// BGCHECK_Y_MAX if it's open
f32 ModBoss_CeilingAbove(struct PlayState* play, Vec3f* pos, f32 reach);
// The ground under `pos`, looked for from `above` higher but never from over a ceiling above it (not the storey above,
// not a roof): ModBoss_FloorBelow for rooms with ceilings. BGCHECK_Y_MIN if there's nothing
f32 ModBoss_GroundBelow(struct PlayState* play, Vec3f* pos, f32 above);
// Whether `pos` is under the open sky: the scene draws one, and nothing is over it within `reach`
s32 ModBoss_UnderSky(struct PlayState* play, Vec3f* pos, f32 reach);
// How much room is clear over `pos`, up to `reach`: to the underside of whatever's over it (ModBoss_CeilingAbove), and
// in a scene with no sky (or a room that turns it off) never past the top of the scene's own collision either (indoors,
// a ceiling is often only drawn, never solid over the open floor: the walls go up to it). `reach` when it's open
f32 ModBoss_Headroom(struct PlayState* play, Vec3f* pos, f32 reach);
// How ModBoss_RoomForBody asks
#define MODBOSS_BODY_GROUNDED (1 << 0) // It stays on the ground, on wheels or feet no taller than a door (the truck): a
                                       // scene of several rooms is no bar, as it crosses their loading planes as Link
                                       // walks them (its actor in all rooms, room -1, while it's driven, so it
                                       // isn't unloaded behind him)
#define MODBOSS_BODY_LOW (1 << 1)      // It flies, but in a scene of several rooms no higher than their loading planes
                                       // take Link (the vehicle kit's ModVehicle_FlyHeight: the flyer): a scene of
                                       // several rooms is no bar
#define MODBOSS_BODY_KEEPS_ROOMS (1 << 2) // It's taller than the walls between rooms, but in a scene of several rooms it
                                          // keeps to their ways as Link does: it climbs no higher than he climbs (the
                                          // Giants' ledges), carries him no higher than their loading planes take him
                                          // (the vehicle kit's seat, MODVEHICLE_ROOMS_SEAT) and bounds over no wall or
                                          // way between rooms (ModVehicle_BoundKeepsRooms: the colossus's leap): a
                                          // scene of several rooms is no bar
// Whether something `height` tall can come out at `pos`, anywhere it fits, indoors or out: `height` clear over it
// (ModBoss_Headroom: the open sky, or a ceiling, or an indoor scene's walls, that high or higher), open ground (no
// wall, cliff or drop between) `room` out from it at least 6 ways of 8 round, and, unless it's GROUNDED, LOW or
// KEEPS_ROOMS, a scene of one room (something that rises over walls or flies would go into a room that never loads).
// The vehicles' and the bodies' fit test: the truck (GROUNDED), the flyer (LOW), colossus mode's rise and the
// Giant's Mask (KEEPS_ROOMS)
s32 ModBoss_RoomForBody(struct PlayState* play, Vec3f* pos, f32 height, f32 room, s32 flags);
// ModBoss_RoomToStand(play, pos, height, room): ModBoss_RoomForBody of something that rises over walls (flags 0: a scene
// of one room). The steer kit's, src/kit/mod_boss_steer.inc.c (below)

// ---------------------------------------------------------------------------------------------------------------------
// Lines and sight

// Whether something solid lies between `from` and `to` for a thing that flies: the projectiles' rules, so what the
// game's arrows pass through (fences, grates), it passes through, and platforms count. `hit` gets where it's stopped
// and `normal` that surface's facing (a bounce, a scorch mark); either may be NULL. Water isn't solid:
// ModBoss_LineHitsWater
s32 ModBoss_LineBlocked(struct PlayState* play, Vec3f* from, Vec3f* to, Vec3f* hit, Vec3f* normal);
// Whether anything solid at all lies between `from` and `to`: walls, floors and ceilings from their front, fences and
// grates too (what a bullet stops at, unlike LineBlocked's arrows). `hit` (or NULL) gets where
s32 ModBoss_LineSolid(struct PlayState* play, Vec3f* from, Vec3f* to, Vec3f* hit);
// Whether a wall stands between `from` and `to` (the scene's own, or a solid actor's side: a block, a platform), as
// something carried or falling meets it: walls only (floors and ceilings are the ground's: ModBoss_FloorBelow), from
// their front, and fences and grates stop it too (unlike LineBlocked's). `hit` (or NULL) gets where
s32 ModBoss_WallBetween(struct PlayState* play, Vec3f* from, Vec3f* to, Vec3f* hit);
// ModBoss_WallBetween's wall, with its facing (`normal`) and its kind (`kind`: MODLINK_WALL_*, ModLink_WallKindOf: a
// ladder or vines Player climbs, a face no ledge of is grabbed); any of the three may be NULL
s32 ModBoss_WallMet(struct PlayState* play, Vec3f* from, Vec3f* to, Vec3f* hit, Vec3f* normal, s32* kind);
// Whether the first thing met going from `from` to `to` is a wall or a ceiling of the scene's own, from its front
// (floors aren't looked for; a solid actor's side met first, a moving platform's, hides what's behind it): a body
// through the edge of the playable area since it was last in (ModBossFight_Update)
s32 ModBoss_SceneFaceBetween(struct PlayState* play, Vec3f* from, Vec3f* to);
// Whether `boss` can see Link: from `eyeHeight` over its feet to the middle of his body, within `range`, within
// `halfAngle` either side of where it faces (0, or 0x8000 and over: all round), nothing solid between (LineBlocked)
s32 ModBoss_CanSeePlayer(struct PlayState* play, struct Actor* boss, f32 eyeHeight, f32 range, u16 halfAngle);
// Whether going from `from` to `to` crosses the water's surface (either way), and where (`surface`, may be NULL). Only
// the water that's on in Link's room is known
// s32 ModBoss_LineHitsWater(struct PlayState* play, Vec3f* from, Vec3f* to, Vec3f* surface) (the boss effects kit's, src/kit/mod_boss_fx.inc.c: static there)

// Where Link is and how he moves (ModBoss_PlayerFooting), for attacks that reach only some of it: a shockwave along
// the ground misses him in the air, lightning on the water reaches him anywhere in it
typedef enum ModBossFooting {
    /* 0 */ MODBOSS_FOOT_GROUND,   // On his feet (rolling, as a Goron, too)
    /* 1 */ MODBOSS_FOOT_AIR,      // Jumping, falling, thrown back, or held by something
    /* 2 */ MODBOSS_FOOT_FLYING,   // A Deku flower's flight, or pulled by the hookshot
    /* 3 */ MODBOSS_FOOT_SWIMMING, // At the surface
    /* 4 */ MODBOSS_FOOT_DIVING,   // Under it
    /* 5 */ MODBOSS_FOOT_CLIMBING, // On a wall or a ladder, or hanging from a ledge
    /* 6 */ MODBOSS_FOOT_RIDING,   // On Epona
    /* 7 */ MODBOSS_FOOT_DRIVING,  // At the wheel of the truck or his flyer
    /* 8 */ MODBOSS_FOOT_GONE      // Dead, voiding out or being put back by the game: no hit lands then
} ModBossFooting;

// Where Link is (ModBossFooting), from ModBoss_PlayerSituation's bits
s32 ModBoss_PlayerFooting(struct PlayState* play);

// ---------------------------------------------------------------------------------------------------------------------
// Water

// A splash where something meets the water at `pos` (on its surface), about `size` across what went in: spray, rings
// and the sound
// void ModFx_Splash(struct PlayState* play, Vec3f* pos, f32 size) (the boss effects kit's, src/kit/mod_boss_fx.inc.c: static there)

typedef struct ModBossWaterFx {
    f32 prevDepth; // The kit's
    s16 timer;
} ModBossWaterFx;

// A boss's own splashes, rings and bubbles: ModWaterFx_Update(&fx, play, boss, size), a function of the overlay kit
// src/kit/mod_boss_fx.inc.c (the boss's C file includes it after mod_boss.h)

// ---------------------------------------------------------------------------------------------------------------------
// The arena's wall

#define MOD_BOSS_ARENA_RING 28       // The fewest flames any wall has
#define MOD_BOSS_ARENA_FLAMES 48     // The most: a big wall has one every MOD_BOSS_ARENA_SPACING round its edge
#define MOD_BOSS_ARENA_SPACING 150.0f
#define MOD_BOSS_ARENA_POINTS 16     // A polygon's corners at most (ModBossArena_PlaceWalls measures this many)

typedef enum ModBossArenaShape {
    /* 0 */ MODBOSS_ARENA_CIRCLE,
    /* 1 */ MODBOSS_ARENA_POLYGON   // Any shape of corners, round it either way, convex or not (a box is one)
} ModBossArenaShape;

// What the wall looks like and does to Link at it (ModBossArena_SetStyle, after a Place)
typedef enum ModBossArenaStyle {
    /* 0 */ MODBOSS_ARENA_FIRE,     // Flames: they burn him (half a heart) and throw him back in
    /* 1 */ MODBOSS_ARENA_SHOCK,    // Crackling posts with arcs between them: they shock him and throw him back in
    /* 2 */ MODBOSS_ARENA_DARK,     // Violet flames that only push him back in
    /* 3 */ MODBOSS_ARENA_WATER,    // Columns of spray that only push him back in
    /* 4 */ MODBOSS_ARENA_INVISIBLE // Nothing seen or heard (the room's walls show it): it only pushes him back in
} ModBossArenaStyle;

typedef struct ModBossArena {
    Vec3f centre;
    f32 radius;   // A circle's; for a polygon the farthest its corners are from the centre
    f32 height;   // 0 to 1: the flames rising, or dying down
    u8 on;        // Keeping Link in
    u8 fetched;   // Its last update had to fetch Link back from well outside it (ModBoss_PlayerLeft)
    s16 timer;
    u8 prim[3];   // The flames' colours: the style's, unless the boss wants hellfire or the like (set after the style)
    u8 env[3];
    u8 shape;     // ModBossArenaShape
    u8 style;     // ModBossArenaStyle
    u8 damage;    // What touching it costs: the style's (0: it only pushes)
    u8 numFlames;
    u8 numPoints;
    f32 ceiling;  // How high over the centre Link may go (0: no limit): set after a Place
    Vec2f point[MOD_BOSS_ARENA_POINTS];  // A polygon's corners (x, z)
    Vec3f flame[MOD_BOSS_ARENA_FLAMES];  // Where each flame (or post) stands
    // ModBossArena_Ignite: the flames nearest the two fronts it catches from, the frames each flame round from them
    // waits (0: no ignition, every flame as high as the wall), and the frames since it was lit
    u8 frontA;
    u8 frontB;
    u8 igniteStep;
    s16 igniteTimer;
} ModBossArena;

// Every Place below fits the arena to its ground first, but the room's walls (measured from them, they fit): no arena is
// ever half outside the playable area. A circle (ModBossArena_Fit) is moved away from the sides it's short on and shrunk
// where it had most room; a box or a polygon is shrunk towards its centre along its own shape, never moved. The scene's
// own walls count, an actor's (a gate, a block) don't. Fit: true if it fits (shrunk or not), false if it still doesn't
// at its least. Read the arena's centre and radius after a Place: they're the fitted ones
// They're the arena kit's, the overlay kit src/kit/mod_boss_arena.inc.c (a boss that has an arena includes it after
// mod_boss.h; the room kit includes it too), compiled into the boss: ModBossArena_Fit(play, centre, radius).
// A wall round `centre`, not risen yet, in fire (ModBossArena_SetStyle changes it): a circle; a box `halfX` by `halfZ`
// turned to `yaw` (its length along yaw); a polygon of `count` corners (x, z: 3 to MOD_BOSS_ARENA_POINTS, round it
// either way); or the room's own walls, measured along 16 ways from `centre` as far as `reach` and invisible (in a
// room with ceilings and walls; a ray through a loading hall or an open door runs on into the next room as far as
// `reach`, which is all that stops it until the kit knows a room's doorways). Their flames are spread round the edge,
// each on the ground near the centre's height (not a roof, a balcony or a valley under a cliff) or on the water there.
// They hold Link however he moves: at the wall the hookshot's pull ends, Epona or a vehicle carrying him is held with
// him, a Deku flight or a Goron roll loses its speed; under `ceiling` he can't fly over it; never while he's being
// voided out or put back by the game; and only one arena holds him in a frame (gModBossArenaHolder, below).
// ModBossArena_PlaceCircle(arena, play, centre, radius), ModBossArena_PlaceBox(arena, play, centre, halfX, halfZ, yaw),
// ModBossArena_PlacePolygon(arena, play, centre, points, count), and the room's walls the room kit's,
// src/kit/mod_boss_room.inc.c (ModBossArena_PlaceWalls(arena, play, centre, reach, room): in `room`, a ModBossRoom or
// NULL, each way out stops at the room's doorways, as a hall or an open door has no wall to stop it and the next room's
// walls are in the scene's collision too).
// ModBossArena_Ignite(arena, yawA, yawB, framesPerFlame): the wall lit from two places on its edge (round from the
// centre at `yawA` and `yawB`; the same twice for one): it's on at once, keeping Link in, but its flames catch one after
// another, racing round from there, `framesPerFlame` apart (the first boss plan's gasoline trail catching). Call it in
// place of setting `on`, after a Place.
// ModBossArena_SetStyle(arena, style): its style (ModBossArenaStyle): its colours and what touching it costs. After a
// Place (which makes it fire, or invisible for the walls).
// The pieces the Places are built on, not a boss's to call: ModBossArena_SceneWall(play, from, to, hit), the first wall
// of the scene's own between `from` and `to` (faces turned towards `from`; an actor's collision never counts), where it
// is in `hit` (the terrain part's raycast, so the kits make none of their own); ModBossArena_OpenAlong(play, centre,
// yaw, radius), how far the ground is open from `centre` along `yaw` up to `radius` (ModBossArena_Fit's measure, along
// MODBOSS_ARENA_FIT_WAYS ways, shrinking to MODBOSS_ARENA_FIT_LEAST at the least); ModBossArena_Begin(arena, centre,
// shape), a new shape begun (fire, nothing risen, nothing over it); and ModBossArena_LayFlames(arena, play), its flames
// laid round its edge, each on the ground near the centre's height or on the water there.
// ModBossArena_Update(arena, play, boss), every frame from the boss's update: the wall rises (or dies down), and Link at
// it is put back inside, hurt as its style says, and thrown or pushed in (fetched, from well outside: ModBoss_PlayerLeft
// says so); ModBossArena_Draw(arena, play) from its draw.
// ModBoss_PlayerMover(play): what carries Link: the truck or his flyer while he drives, Epona while he rides, the
// hookshot pulling him; NULL on his own feet
#define MODBOSS_ARENA_FIT_WAYS 16
#define MODBOSS_ARENA_FIT_LEAST 0.6f
// What stays the code segment's, asked of an arena that's up by the fight and the modules:
// Keeps `pos` (a boss) this far inside the wall
void ModBossArena_KeepInside(ModBossArena* arena, Vec3f* pos, f32 margin);
// How far `pos` (x, z) is inside the wall (negative: outside it), and the way back in from there (`inwardYaw`, may be
// NULL)
f32 ModBossArena_EdgeDist(ModBossArena* arena, Vec3f* pos, s16* inwardYaw);
// The same, and the nearest point of the wall to `pos` (`edge`, at pos's height): the arena kit's update asks it
f32 ModBossArena_Nearest(ModBossArena* arena, Vec3f* pos, Vec3f* edge);
// Whether `pos` is inside the wall, at least `margin` from it
s32 ModBossArena_Contains(ModBossArena* arena, Vec3f* pos, f32 margin);
// How far inside an arena's wall Link's kept (ModBossArena_Update): 15, as it always was, or his body's radius once he's
// bigger than the Fierce Deity (the Giant's Mask), so a giant's body stays inside a ring's flames
f32 ModBoss_PlayerMargin(struct Player* player);
// The arena that held Link last, and on which frame (only one holds him in a frame): only compared, never read
// (z_mod_boss_terrain.c's, forgotten at a scene's start)
extern ModBossArena* gModBossArenaHolder;
extern u32 gModBossArenaHolderFrame;

// ---------------------------------------------------------------------------------------------------------------------
// Fight spots

// The Map survey's spots (tools/survey_scenes.py, run on the scenes' own collision): the flattest open ground there is,
// clear of walls, and big enough for a fight. One table for every boss (sArenaSpots, the steer kit's: src/kit/mod_boss_steer.inc.c), each spot
// with how much room it has; a boss's own fixed spots are named from these
// Great Bay Coast: the sand where the road from Termina Field comes down onto the beach (the first boss's first fight)
#define MODBOSS_SPOT_GREAT_BAY_BEACH_X 820.0f
#define MODBOSS_SPOT_GREAT_BAY_BEACH_Y 80.0f
#define MODBOSS_SPOT_GREAT_BAY_BEACH_Z 2820.0f
// Termina Field: the open grass south-east of Clock Town's south gate (the first boss's third, out of the lower arena)
#define MODBOSS_SPOT_FIELD_SOUTH_EAST_X 1108.0f
#define MODBOSS_SPOT_FIELD_SOUTH_EAST_Y (-90.0f)
#define MODBOSS_SPOT_FIELD_SOUTH_EAST_Z 1780.0f

typedef struct ModBossArenaSpot {
    s16 sceneId;  // SCENE_*
    s8 room;      // -1: any room
    Vec3f centre;
    f32 radius;   // The room it has: an arena this big fits
} ModBossArenaSpot;

// The survey's spot in this scene (and room) nearest `near`, within `reach` of it, with room for an arena `radius`
// across: its centre (`centre`, the survey's height: put it on the ground). False when there's none: a boss then uses
// its own place. The table, not a search at run time: looking for open ground costs about 115 collision queries a frame.
// ModBoss_DesignatedSpot(play, near, reach, radius, centre): the steer kit's, src/kit/mod_boss_steer.inc.c (below)

// ---------------------------------------------------------------------------------------------------------------------
// Moving: steering, standing, flying, being put back

// How a boss moves (ModSteer_Set): each mode picks a heading and a speed towards or round its target, and the kit's
// feelers turn it off walls, ledges, steps too big, the void, deep water, what it avoids and its arena's wall
typedef enum ModBossSteerMode {
    /* 0 */ MOD_STEER_STAND,      // Still
    /* 1 */ MOD_STEER_CHASE,      // Towards the target (stopping `nearDist` from it)
    /* 2 */ MOD_STEER_KEEP_RANGE, // In past `farDist`, out within `nearDist`, round it between
    /* 3 */ MOD_STEER_CIRCLE,     // Round it, in the band between nearDist and farDist
    /* 4 */ MOD_STEER_FLEE,       // Away from it
    /* 5 */ MOD_STEER_CHARGE,     // Straight along a heading for some frames (ModSteer_Charge): a wall stops it
    /* 6 */ MOD_STEER_LEAP,       // An arc that lands exactly on a spot (ModSteer_Leap)
    /* 7 */ MOD_STEER_FLY,        // As CHASE, held `altitude` over the ground or the water and under any roof
    /* 8 */ MOD_STEER_BURROW      // As CHASE, under the ground: dust over it, and nothing locks on to it or aims at
                                  // it until another mode brings it up (the boss doesn't draw its body meanwhile)
} ModBossSteerMode;

// What happened (ModSteer_Update's bits)
#define MOD_STEER_EV_WALL (1 << 0)     // A charge ran into a wall (its opening): it stands
#define MOD_STEER_EV_LANDED (1 << 1)   // A leap landed: it stands
// Frames past a leap's own that it may take to come down on the ground under its spot before it's set down there
#define MODBOSS_LEAP_LATE 30
#define MOD_STEER_EV_SURFACED (1 << 2) // Up out of its burrow

typedef struct ModBossSteer {
    // Its body, and what it keeps off (ModSteer_Init's, then the boss's to change)
    f32 radius;     // Round its feet
    f32 height;     // Walls are felt for at half of it; a flier keeps this far under a roof
    f32 maxStep;    // The highest step up, and the deepest down, it takes (40)
    f32 wade;       // The deepest water it walks into (0: it stays dry)
    u8 avoid;       // MODBOSS_GROUND_* it keeps off (burning, sinking, steep ground and exits)
    s8 side;        // The way it turns round things and circles (1 or -1)
    u8 mode;        // ModBossSteerMode
    u8 underground; // BURROW: it's under the ground now
    struct ModBossArena* arena; // Kept `margin` inside it while it's on, if set
    f32 margin;
    // How it moves
    f32 speed;      // In this mode
    s16 turn;       // How fast it turns, a frame at most (0x600)
    s16 heading;    // The way it's going: steered, or a charge's
    f32 nearDist;   // CHASE, KEEP_RANGE, CIRCLE
    f32 farDist;    // KEEP_RANGE, CIRCLE
    f32 altitude;   // FLY
    s16 timer;      // CHARGE and LEAP: frames left
    s16 asked;      // ModBossSteer_Along's (the overlay kit src/kit/mod_boss_steer.inc.c): the way last felt for
    Vec3f target;   // LEAP: where it lands
    f32 gravity;    // Its own (the boss's at Init): a walker's, put back after a leap or a flight
    f32 lastGroundY; // FLY: the last ground it flew over, held over the void
} ModBossSteer;

// Its body: `radius` round its feet, `height` tall, and the boss's own gravity as it walks
void ModSteer_Init(ModBossSteer* steer, struct Actor* boss, f32 radius, f32 height);
void ModSteer_Set(ModBossSteer* steer, s32 mode, f32 speed);
// Straight along `yaw` at `speed` for `frames`; a wall stops it (MOD_STEER_EV_WALL)
// ModSteer_Charge(steer, yaw, speed, frames): the steer kit's (below)
// An arc from where it is that lands on `to` after `frames` (gravity negative, a frame's): ModSteer_CanStandAt first.
// It lowers the boss's terminalVelocity if the fall needs it. Planned at the game's own movement scale (Actor_UpdatePos
// moves an actor 1.5 times its velocity a frame at 20 frames a second), its way along the ground steered by
// ModSteer_Update the rest of the way to `to` evenly over its frames left, so it comes down on the spot whether that
// starts the frame it's told or the next. Past its frames it only falls, straight down there (never on past the spot at
// the leap's speed), and it's set down on the spot's ground if none has come under it MODBOSS_LEAP_LATE frames later
// ModSteer_Leap(steer, boss, to, frames, gravity): the steer kit's (below)
// Every frame from the boss's update, before it moves (Actor_MoveWithGravity, Actor_UpdateBgCheckInfo: the boss's
// own): its heading (world.rot.y), speed, gravity and a flier's climb, for its mode, towards or round `target`. The
// way it can go is felt every 4 frames, and at once on a wall. Returns what happened (MODBOSS_STEER_EV_*)
s32 ModSteer_Update(ModBossSteer* steer, struct PlayState* play, struct Actor* boss, Vec3f* target);
// The nearest heading to `yaw` that `boss` can go along now: `yaw` itself, or up to half a turn either way. Nothing
// solid in the way at half its height, ground ahead it can step to (no drop or rise past maxStep; a flier needs only
// not to be over the void), none of what it avoids, inside its arena. False when `yaw` itself is shut: `out` is the
// nearest open way, or straight back when every way is shut (stand, or leap: ModSteer_CanStandAt)
s32 ModBoss_Steer(struct PlayState* play, struct Actor* boss, ModBossSteer* steer, s16 yaw, s16* out);
// Whether it could be at `pos` (a leap's landing, a teleport's end, an add's spawn): ground within maxStep of it
// (`pos` is put on it) that's none of what it avoids, no wall within its radius, inside its arena
// ModSteer_CanStandAt(play, steer, pos): the steer kit's (below).
// The boss's body (a column round its feet) shoving what carries Link (the colossus) out of it, to its radius plus the
// vehicle's own, a step a frame at most, while it's down within the vehicle's height; only to where the vehicle could
// stand (_CanStandAt with its body, the arena if up) with no wall on the way, never into the void
// ModSteer_ShoveOut(steer, play, arena, feet, radius, height, faceYaw, step): the steer kit's (below).
// The steer kit, src/kit/mod_boss_steer.inc.c (a boss includes it after mod_boss.h): ModSteer_Charge, _Leap,
// _CanStandAt, _ShoveOut, ModHome_Update, ModBoss_DesignatedSpot, _RoomToStand and ModBossSteer_Along, compiled into
// the boss.
// What they build on stays here: whether ground is somewhere `steer`'s boss may be (safe ground, in water no deeper
// than its wade, none of what it avoids; a flier only keeps off the void), and how far the game moves an actor a frame
// for each unit of its velocity (Actor_UpdatePos's movement scale)
s32 ModBossSteer_GroundOk(ModBossSteer* steer, ModBossGround* ground);
f32 ModBossSteer_MoveScale(void);
// The height a flier holds over `pos`: `altitude` over the ground or the water's surface, kept `clearance` under any
// roof; over the void, over the last ground it flew over (`*lastGroundY`, kept by the call: start it at its y)
f32 ModBoss_FlyHeight(struct PlayState* play, Vec3f* pos, f32 altitude, f32 clearance, f32* lastGroundY);

// A boss put back where it last stood when it's been thrown or knocked somewhere it can't come back from (the leash).
// The kit's ModBoss_KeepPlaced (mod_boss_rules.h) is for what moved it while it was frozen (telekinesis): this is for
// its own update's falls and knockbacks
typedef struct ModBossHome {
    Vec3f safePos; // Where it last stood on ground its steering allows
    u8 valid;
    s16 lost;      // Frames it's been somewhere it can't come back from
} ModBossHome;

// Every frame from the boss's update, after it moved: notes where it stands on ground `steer` allows, inside its
// arena; when it's been over the void or out of the scene, 400 under its last ground, in water deeper than its wade
// (a walker), or 100 out of its arena, for more than `grace` frames, it's put back there in a puff. A flier
// (MOD_STEER_FLY) is fine over deep water, not over the void. True the frame it's put back (its own effect, a
// laugh)
// ModHome_Update(home, play, boss, steer, grace): the steer kit's, src/kit/mod_boss_steer.inc.c

// A boss on a line (the third boss's line gear; a whip, a hook): a hook fired into something solid (a body, the ground,
// a wall), then the boss swinging on it, reeled in along it, and flying on when it lets go, until it lands. The line
// moves the boss from its own update (frozen with it), never through a wall of the scene's or under the ground; what it
// hooks is the boss's to choose (a point on a body it knows, the ground behind Link), asked of ModBossGrapple_CanHook
// first
#define MODBOSSGRAPPLE_OFF 0
#define MODBOSSGRAPPLE_FIRED 1 // The hook on its way to its anchor: the boss moves on its own meanwhile
#define MODBOSSGRAPPLE_TAUT 2  // Hooked: the boss on the line, never further from the anchor than its length
#define MODBOSSGRAPPLE_FREE 3  // Let go: the boss flies on as it was going, falling, until it lands

// What happened this frame (ModBossGrapple_Update's bits)
#define MODBOSSGRAPPLE_EV_HOOKED (1 << 0) // The hook bit: the line's taut from now, at the boss's distance
#define MODBOSSGRAPPLE_EV_MISSED (1 << 1) // Something solid in its way, or it flew its furthest: nothing hooked, it's off
#define MODBOSSGRAPPLE_EV_HIT (1 << 2)    // The boss ran into a wall: it let go there, its speed along the ground gone
#define MODBOSSGRAPPLE_EV_LANDED (1 << 3) // On the ground (from the line or free): it's off, the boss stands there. Never
                                          // while it's reeled in: the line drags it over the ground to reelTo, and its
                                          // speed is the reel's (let go then, it flies on along the line)
#define MODBOSSGRAPPLE_EV_REELED (1 << 4) // Reeled in to `reelTo`: still on the line

typedef struct ModBossGrapple {
    Vec3f anchor;   // Where the hook bites (FIRED: where it's flying)
    Vec3f hook;     // Where it is now
    Vec3f velocity; // The boss's on the line or free, a frame
    f32 length;     // The line's, once it bit: the boss is never further than this from the anchor
    f32 reelTo;     // Reeled in to this (shorter than the length: the boss is pulled along the line); 0: no reeling
    f32 reelSpeed;  // How fast, a frame
    f32 hookSpeed;  // The hook's flight, a frame (40 by Init)
    f32 gravity;    // The boss's fall, a frame, on the line and free (1.5 by Init)
    f32 maxLength;  // The furthest the hook flies from the boss (1500 by Init)
    f32 maxSpeed;   // The boss's speed held under this (40 by Init)
    u8 state;       // MODBOSSGRAPPLE_*
    u8 reeled;      // It's been reeled in to reelTo (EV_REELED once)
    s16 timer;      // Frames in the state
    s16 arc;        // FREE on an arc to a spot (ModBossGrapple_Lob): frames until it comes down there (0: none)
} ModBossGrapple;

// Whether the line moves the boss now (TAUT or FREE): its own walking, steering and gravity wait meanwhile
#define MODBOSSGRAPPLE_MOVING(gr) ((gr)->state >= MODBOSSGRAPPLE_TAUT)
// Its functions (Init, CanHook, Fire, Boost, Release, Lob, Stop, Update, Draw) are the overlay kit
// src/kit/mod_boss_grapple.inc.c's: a boss on a line includes it after mod_boss.h

// ---------------------------------------------------------------------------------------------------------------------
// Link's safety: pits and the void

// A void-out mid-fight reloads the scene: the boss and its fight go with it. ModBossSafety catches Link falling into a
// pit or the void (or about to fall into water his form sinks in) before the game commits to it, and puts him back on
// the last safe ground he stood on inside the fight
typedef struct ModBossSafety {
    Vec3f safePos;   // Where Link last stood on safe ground inside the fight (the scene's own, not a platform)
    s16 safeYaw;
    u8 valid;
    u8 edgeGuard;    // He can't walk off into a pit, the void or a loading zone (off unless the boss sets it). Deep
                     // water is always kept from a Link who sinks in it (a Goron, the fire power's curse): the game
                     // voids him out at once there, so no catch can help
    u8 damage;       // What being caught costs (ModBossSafety_Init: 0x08)
} ModBossSafety;

void ModBossSafety_Init(ModBossSafety* safety);
// Every frame from the boss's update, after its arena's: notes where Link stands safely (inside `arena` if it's on;
// may be NULL), and catches him a few frames before Player's own void test would take him (Player's void-out can't be
// undone once it's begun, so it never acts then, nor in a cutscene, on Epona or at the wheel). True the frame he's
// caught and put back (a little hurt, with the void's sound). A blow's throw (Player's own knockback too) is stopped
// short of a loading zone; his own walking out isn't. Frozen with the boss: a fall in stopped time is a
// real void-out (ModBoss_SetRespawn sends it back to the fight)
s32 ModBossSafety_Update(ModBossSafety* safety, struct PlayState* play, struct Actor* boss, ModBossArena* arena);
// A void-out that gets through (in stopped time, onto a floor that voids him at once, crushed) brings Link back to
// `pos` in this room, not to the doorway he came in by: the game's void-out point, until the fight ends (the kit puts
// the old one back then, if no door or room has written its own since) or a door or room writes its own. A game over
// still starts him at the scene's entrance (or the fight's continuePos, MODBOSSFIGHT_CONTINUE_HERE), as do the voids
// of sand and the floors that send him back to the top. Call once the fight's on, from the boss's update
void ModBoss_SetRespawn(struct PlayState* play, Vec3f* pos, s16 yaw);
// The void-out point back as it was before ModBoss_SetRespawn (ModBossFight_End does this for every fight)
void ModBoss_ClearRespawn(struct PlayState* play);

// ---------------------------------------------------------------------------------------------------------------------
// The sky

// The light and the sky turned towards a colour: offsets for the scene's light (each -255 to 255), `amount` of
// the way there (0 to 1). Every frame while it should last; ModBoss_ClearSky puts the scene's own back
void ModBoss_TintSky(struct PlayState* play, s16 r, s16 g, s16 b, f32 amount);
void ModBoss_ClearSky(struct PlayState* play);
// The same by part, for a sky that colours the world without painting over it (the Moon's blood-red night): the
// ambient light (lowered rather than tinted, so faces and Link keep their own colours), the key light (the one that
// casts the colour), the fog's colour, and the fog's start moved (0 keeps the scene's own distance; less pulls it in
// over everything, the wash ModBoss_TintSky gives at -80). Every frame while it should last, `amount` of the way
typedef struct ModBossSkyTint {
    s16 ambient[3];
    s16 light[3];
    s16 fog[3];
    s16 fogNear;
} ModBossSkyTint;
void ModBoss_TintSkyEx(struct PlayState* play, ModBossSkyTint* tint, f32 amount);

// The weather and the light for a fight, saved and put back exactly: what the boss wants (set any time; the update
// eases towards it over about a second), on top of what the scene has. A module holds one too (a static of its own:
// the burned town's red light), for as long as something lasts: started and updated from its row every frame while it
// wants it, forgotten at its scene start (ModBossWeather_Forget), its own ease (`ease`) so that what it wants can change
// and the light follow (set its channels back to 0 and it eases back to the scene's own)
typedef struct ModBossWeather {
    u8 rain;            // Drops, 0 to 58 (the Song of Storms' rain: held under 60, which waters soft soil). Under a
                        // roof or in the water it isn't drawn. The song's own storm (a boss it brought) is taken over
                        // as it comes in, and there's none of the song's after
    u8 snow;            // Flakes, 0 to 128 (a snow maker is brought in where the scene has none, and taken away)
    u8 sandstorm;       // On or off
    u8 storm;           // The storm's sounds with the rain
    s16 lightningEvery; // Frames between strikes, give or take half (0: none): the sky's flash, only under the sky
    s16 tint[3];        // The light's colour offsets (-255 to 255), as ModBoss_TintSky
    f32 tintAmount;     // 0 to 1
    s16 fogNear;        // An offset to the fog's start: negative brings the fog in
    s16 zFar;           // The view reaches at least this far (0: the scene's own): ModBoss_SeeFar
    s16 ambient[3];     // Each channel's own offsets (-255 to 255), on top of tint: the ambient light,
    s16 light1[3];      // the sun's or the moon's,
    s16 fog[3];         // and the fog's colour; or, with fogSet, the fog's colour itself (0 to 255), whatever the
    u8 fogSet;          // scene's is through the day
    f32 ease;           // 0: the kit's blend, in over about a second (a boss's). Else each frame the light comes this
                        // much of the way from where it is to what's wanted (at least a step): what's wanted can change
                        // (a module's: back to 0, and it eases back to the scene's own)
    // The kit's
    u8 on;
    u8 stormOn;
    s16 timer;
    f32 blend;
    u8 savedPrecip[5];
    u8 savedSandstorm;
    s16 savedLight[14]; // The scene's light offsets (AdjLightSettings) as they were
    u8 rainOn;          // Its rain come in (the song's own storm taken over)
    struct Actor* snowMaker; // The snow maker it brought in, if it did
} ModBossWeather;

// Saves the scene's weather and light as they are (from the boss's update, as the fight begins; a module's every frame
// it wants it: again does nothing)
void ModBossWeather_Start(ModBossWeather* weather, struct PlayState* play);
// Every frame from the boss's update while it lasts: eases towards what it wants, and strikes its lightning. Frozen
// with the boss in a time stop (its lightning's clock too; the game's storm is never turned on, its strikes would go
// on)
void ModBossWeather_Update(ModBossWeather* weather, struct PlayState* play);
// The scene's own weather and light back, the storm's sounds stopped and a snow maker it brought in gone (the fight's
// end, and always from Destroy: safe twice, and while the scene is being taken down). A sandstorm it raised dies down
void ModBossWeather_End(ModBossWeather* weather, struct PlayState* play);
// A module's weather at its scene start: the scene it changed is gone, its own set up afresh, so nothing is put back
void ModBossWeather_Forget(ModBossWeather* weather);
// The view reaches at least `zFar` this frame (a big arena, a marker seen across the field; never past the furthest
// the game draws): every frame, since the game's own lights, fog and cutscenes write it too. 0 gives the scene's back.
// The rooms drawn reach further with it, so ask only what's needed
void ModBoss_SeeFar(struct PlayState* play, s16 zFar);

// ---------------------------------------------------------------------------------------------------------------------

// Called before a new scene's actors are spawned
void ModBossTerrain_OnSceneStart(struct PlayState* play);

#endif
