#ifndef MOD_VEHICLE_H
#define MOD_VEHICLE_H

#include "ultra64.h"
#include "z64math.h"

struct Actor;
struct PlayState;
struct Player;

/**
 * Mod: the vehicle kit (ModVehicle). Link carried by something of the mod's: at the truck's wheel, the flyer's stick,
 * inside the third boss's colossus. All three put him in Player's driving action (Link's seat, ModLink_Seat in
 * mod_link.h: Player gets no input at all) and move him every frame; the vehicle reads the pad through its input owner.
 *
 * Two parts:
 * - The registry, in the code segment (z_mod_link.c, beside the seat; Enter, Leave and TakeEject are the kit's, below,
 *   on its state): which vehicle has Link now, its line in
 *   sVehicles (its ability line, the item that calls it, the camera's raise at its seat, whether it flies), and a
 *   request to put him out. The kit and the ability registry ask it, never an actor id or a vehicle's own flag:
 *   - ModVehicle_Enter(play, vehicle): Link into `vehicle`'s seat (the driving action, his parent the vehicle) and the
 *     registry's vehicle, the camera started over (it reads his height only as it sets itself up);
 *   - ModVehicle_Leave(play, vehicle, door): out of it, put on his feet at `door` (on the ground under it, looked for
 *     from MODVEHICLE_DOOR_ABOVE over it), or with `door` NULL left where he is (he was knocked out of the seat: he's
 *     out of the driving action already; and by a door, he's put back on his feet only from the seat). Only
 *     `vehicle`'s own. With `play` NULL (its Destroy: Link and the camera may
 *     be gone already) the registry only;
 *   - ModVehicle_Driving(): whether a vehicle has Link (what MOD_LINK_NOT_DRIVING asks);
 *   - ModVehicle_Current(play): that vehicle, or NULL;
 *   - ModVehicle_LineOf(vehicle): `vehicle`'s line (the truck's, the first, for one with none);
 *   - ModVehicle_Line(player): its line in sVehicles (NULL on foot), for its ability line (MOD_POWER_DRIVING,
 *     or an item's: ModAbility_Active, the fight rules) and the camera's raise at its
 *     seat (ModAbility_SeatHeight, which Player_GetHeight asks);
 *   - ModVehicle_Eject(): Link wanted out of whatever carries him (a boss's cutscene, an arena's wall, a fight that
 *     refuses it: ModBoss_FreePlayer). A latch only a vehicle that has him takes, with ModVehicle_TakeEject(vehicle),
 *     next frame, putting him out its own way (by its door, down on the ground, its body turned back).
 *   The first boss's windshield shot is ModBoss_FreePlayer's too: nothing of the old seat is left.
 * - The overlay kit, src/kit/mod_vehicle.inc.c, which each vehicle's actor includes (static, UNUSED): its door's A
 *   prompt (ModVehicle_Door: Link free, the calling item's fight rule, in range, its input owner), getting in and out
 *   (ModVehicle_GetIn, _GetOut: its body's push off while he's in), the seat (ModVehicle_Seat: Link at its seat every
 *   frame), knocked out of it (ModVehicle_KnockedOut), its controls (ModVehicle_Controls: A, B, R, Z and the stick
 *   claimed for its owner and read through the input arbiter, never off the pad; ModVehicle_ControlsZ when A and B do
 *   something else with Z held, as the colossus's do), Link's animation at the wheel
 *   (ModVehicle_LinkAnim: ModBoss_PlayerAct refuses there, the kit's hold being no part of it), and how high a flying
 *   one goes (ModVehicle_FlyHeight).
 *
 * Anywhere it fits: in a scene of several rooms Link's seat is never higher than MODVEHICLE_ROOMS_SEAT over the ground
 * under it, whatever carries him (ModVehicle_Seat, through ModVehicle_RoomsSeat: the rooms' loading planes reach 200
 * over their floor, EnHoll), so he crosses from room to room through them as on foot and never over a wall into a room
 * that isn't loaded. A vehicle that flies (MODVEHICLE_FLIES) keeps itself that low there (ModVehicle_FlyHeight: its fit
 * test the boss kit's ModBoss_RoomForBody with MODBOSS_BODY_LOW); one that carries him high and bounds (the colossus)
 * checks its way to the seat at the seat's height and leaps only where ModVehicle_BoundKeepsRooms says (no wall
 * cleared, no way between rooms crossed at a bound), and puts him down on his own side of every way between rooms
 * (ModVehicle_CrossesWay): its fit test ModBoss_RoomForBody with MODBOSS_BODY_KEEPS_ROOMS. A scene of several rooms is
 * no bar to either.
 */

// A line for its actor whatever its params
#define MODVEHICLE_ANY_PARAMS -1

// What a line says about its vehicle
#define MODVEHICLE_FLIES (1 << 0) // It flies: in a scene of several rooms it keeps under the loading planes

// Link's seat at most this high over the ground in a scene of several rooms (every vehicle's): under the rooms'
// loading planes' top (200 over their floor, with some to spare for a slope)
#define MODVEHICLE_ROOMS_SEAT 160.0f
// A line through the plane of a way between rooms within this of its middle, across or up and down, goes through it
// (ModVehicle_CrossesWay: the widest loading hall's half, Ikana Canyon's 280, and some to spare)
#define MODVEHICLE_WAY_REACH 320.0f
// The most Link's seat moves in a frame across a way between rooms or within MODVEHICLE_WAY_NEAR of it (ModVehicle_Seat):
// under the narrowest band a hall sees him in (a transparent hall's, between its planes at 50 and 100; a visible one's
// 150 to 200), out to the furthest any hall acts (a visible one's 200)
#define MODVEHICLE_WAY_GLIDE 40.0f
#define MODVEHICLE_WAY_NEAR 200.0f
// Link put out by a door: the ground under it, looked for from this far over it
#define MODVEHICLE_DOOR_ABOVE 100.0f

typedef struct ModVehicleLine {
    s16 actorId;      // The vehicle's actor (ACTOR_*)
    s16 params;       // Its params (MODVEHICLE_ANY_PARAMS: any): one actor, two vehicles (the head's colossus and the
                      // disguise mask's, each its own ability line)
    u8 kind;          // Its ability line while Link's in it (ModAbilityKind, and its id)
    u8 id;
    u8 callItem;      // The item that calls it (or turns Link into it): its fight rule is asked at its door
    u8 flags;         // MODVEHICLE_*
    u8 cameraHeight;  // How much taller Link counts for the camera in its seat (the camera rises and pulls back)
} ModVehicleLine;

// ModVehicle_Enter(play, vehicle), ModVehicle_Leave(play, vehicle, door) and ModVehicle_TakeEject(vehicle) are the
// vehicle kit's (src/kit/mod_vehicle.inc.c), on the registry's vehicle and eject (z_mod_link.c's)
extern struct Actor* gModVehicle;
extern u8 gModVehicleEject;
s32 ModVehicle_Driving(void);
struct Actor* ModVehicle_Current(struct PlayState* play);
const ModVehicleLine* ModVehicle_LineOf(struct Actor* vehicle);
const ModVehicleLine* ModVehicle_Line(struct Player* player);
void ModVehicle_Eject(void);

// The dispatcher's (the link row's scene start): no vehicle has him in a new scene
void ModVehicle_OnSceneStart(struct PlayState* play);

/**
 * A body that takes Link's blows while it carries him (the disguise mask's colossus: Link's own body, as big as it is).
 * Set by the vehicle every frame it's his body (ModVehicle_SetBody, from its update), it's what the boss kit reads for
 * Link while he's in it: ModBoss_PlayerSituation's MODBOSS_LINK_COLOSSUS, ModBoss_PlayerBody (its cylinder and chest:
 * what a boss aims at and touches), ModBoss_PlayerMark (where the kit's pieces find him: its feet, its chest, its
 * width), ModBoss_PlayerFooting (its feet on the ground or in the air), and ModStrike, which hands every blow that
 * reaches it to the body (ModVehicle_Strike: his seat's own invincibility aside, which keeps him out of what's aimed at
 * him up there). The vehicle takes them from its update (ModVehicle_TakeBlow: the hardest since it last took them) and
 * pays them its own way: the colossus's are Link's own hearts (ModVehicle_HurtLink), its flinch and its shove. A body
 * not set this frame or the last is gone (the vehicle's update didn't run: it's gone, or frozen), and so is one at a
 * scene's start or as he leaves it. The head's colossus sets none: nothing reaches Link in it, and the enemies'
 * colliders strike its own body
 */
#define MODVEHICLE_BODY_GROUND (1 << 0) // On its feet on the ground (its footing MODBOSS_FOOT_GROUND), else in the air
#define MODVEHICLE_BODY_SAFE (1 << 1)   // Nothing lands on it now (its own moment after a blow, as Link's after his)

typedef struct ModVehicleBody {
    /* 0x00 */ struct Actor* vehicle; // Whose (compared, never read), NULL: none
    /* 0x04 */ u32 frame;             // The frame it was last set (play->gameplayFrames)
    /* 0x08 */ Vec3f base;            // Its feet
    /* 0x14 */ f32 radius;
    /* 0x18 */ f32 height;
    /* 0x1C */ f32 chestUp;           // Its chest this far up its height (0 to 1)
    /* 0x20 */ u8 flags;              // MODVEHICLE_BODY_*
    /* 0x21 */ u8 struck;             // Blows landed on it since it last took them
    /* 0x22 */ s16 blowYaw;           // The hardest of them: the way it pushes the body,
    /* 0x24 */ s16 blowDamage;        // its damage (Link's own, as ModStrike's: 0x10 a heart),
    /* 0x26 */ u8 blowReact;          // its MOD_REACT_*,
    /* 0x28 */ f32 blowKnockback;     // its knockback,
    /* 0x2C */ u32 blowFlags;         // and its MOD_HIT_* (MOD_HIT_BURNS: fire)
} ModVehicleBody; // size = 0x30

// A blow it took (ModVehicle_TakeBlow)
typedef struct ModVehicleBlow {
    s16 yaw;
    s16 damage;
    u8 react;
    f32 knockback;
    u32 flags;
} ModVehicleBlow;

extern ModVehicleBody gModVehicleBody; // (Read only through ModVehicle_Body: the play test writes a blow in)

// From the vehicle's update, every frame it's Link's body: its feet at its own place, its cylinder (`radius`, `height`)
// and its chest (`chestUp` of its height), MODVEHICLE_BODY_* `flags`
void ModVehicle_SetBody(struct PlayState* play, struct Actor* vehicle, f32 radius, f32 height, f32 chestUp, u32 flags);
// The body taking Link's blows now (set this frame or the last, by the vehicle that has him), or NULL
ModVehicleBody* ModVehicle_Body(struct PlayState* play);
// A blow on the body (ModStrike's, through the kit's pieces): noted for the vehicle, the hardest since it last took
// them kept. False when it doesn't land (no body, or its moment after a blow)
s32 ModVehicle_Strike(struct PlayState* play, s32 damage, s32 react, f32 knockback, s16 yaw, u32 flags);
// From the vehicle's update: the hardest blow noted on its body since the last call, into `out`; false for none
s32 ModVehicle_TakeBlow(struct Actor* vehicle, ModVehicleBlow* out);
// Link's own hearts lost to a blow on his body: Player's damage, its sound and his moment after a hit, through the
// invincibility his seat keeps (put back as it was). False when the game's own rules refuse it (a cutscene, dying)
s32 ModVehicle_HurtLink(struct PlayState* play, s32 damage);

#endif
