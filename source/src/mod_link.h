#ifndef MOD_LINK_H
#define MOD_LINK_H

#include "ultra64.h"
#include "z64math.h"

struct Actor;
struct Player;
struct PlayState;

/**
 * Mod: whether Link can do something now. Each feature that starts something (an item used, a vehicle got into, a
 * power switched on) says what it needs of Link, as MOD_LINK_* needs, and asks ModLink_CanAct. Only the needs asked
 * for are tested: there's no set that's always required, because what Link may be doing differs from one feature to
 * the next (the gathering works while he swims, rides Epona, is in mid-air or carries a pot; telekinesis's off switch
 * works whatever he does). A feature that needs something none of these says adds a need here.
 *
 * Link is GET_PLAYER(play). All of it is read fresh at each call. Only MOD_LINK_CUTSCENE_CAN_START calls into Player's
 * overlay (ModAbility_Active, through the seat's ModLink_Seated, below): never ask for it from a drawHud.
 */

// Not in a cutscene: neither the scene's (Play_InCsMode) nor one of Link's own (his csAction)
#define MOD_LINK_NO_CUTSCENE (1 << 0)
// Player isn't in the game's cutscene mode (Player_InCsMode: dead, a cutscene action, a scene change starting,
// flying on the hookshot, the game overriding his input, and such)
#define MOD_LINK_NOT_IN_CS_MODE (1 << 1)
// No text box up (Message_GetState is TEXT_STATE_NONE)
#define MOD_LINK_NO_TEXT (1 << 2)
// Not talking to anyone (PLAYER_STATE1_TALKING)
#define MOD_LINK_NOT_TALKING (1 << 3)
// Not carrying anything over his head (PLAYER_STATE1_CARRYING_ACTOR)
#define MOD_LINK_NOT_CARRYING (1 << 4)
// Not dead or dying (PLAYER_STATE1_DEAD)
#define MOD_LINK_ALIVE (1 << 5)
// Not swimming (PLAYER_STATE1_8000000)
#define MOD_LINK_NOT_SWIMMING (1 << 6)
// Not riding Epona (PLAYER_STATE1_800000)
#define MOD_LINK_NOT_EPONA (1 << 7)
// The game hasn't taken his controls (PLAYER_STATE1_20: a boat ride, a minigame)
#define MOD_LINK_HAS_CONTROLS (1 << 8)
// Standing on the ground (BGCHECKFLAG_GROUND)
#define MOD_LINK_ON_GROUND (1 << 9)
// (1 << 10) is free
// In his own form
#define MOD_LINK_HUMAN (1 << 11)
// In his own form or the Fierce Deity's
#define MOD_LINK_HUMAN_OR_FIERCE_DEITY (1 << 12)
// A is his: no owner that takes his controls over holds it (telekinesis: ModInput_TakenOver, mod_input.h)
#define MOD_LINK_A_FREE (1 << 13)
// Not carried by a vehicle: the truck's wheel, the flyer's stick, inside the colossus (ModVehicle_Driving,
// mod_vehicle.h)
#define MOD_LINK_NOT_DRIVING (1 << 14)
// No boss fight on (ModBoss_FightOn)
#define MOD_LINK_NO_FIGHT (1 << 15)
// A boss's cutscene could start now (ModBoss_CanStartCutscene)
#define MOD_LINK_CUTSCENE_CAN_START (1 << 16)
// Time moves: a time stop isn't on (ModBoss_TimeStopped)
#define MOD_LINK_TIME_MOVES (1 << 17)
// No scene change going on (neither play->transitionTrigger nor play->transitionMode)
#define MOD_LINK_NO_TRANSITION (1 << 18)
// Not held by something that grabbed him (PLAYER_STATE2_80: a Like Like, a ReDead, a boss's grab)
#define MOD_LINK_NOT_GRABBED (1 << 19)
// No mask of the game's on his face (currentMask is PLAYER_MASK_NONE): one mask at a time (the body mask, the Holy
// charm)
#define MOD_LINK_NO_MASK (1 << 20)
// No text box up, as MOD_LINK_NO_TEXT, but the scene's title card isn't one (msgMode MSGMODE_SCENE_TITLE_CARD_*: the
// game lets Link act under it): a body's moves (Mario's), which must have him from a scene's first free frame
#define MOD_LINK_NO_TEXT_BOX (1 << 21)

// Whether Link has everything in `needs` (MOD_LINK_*) right now
s32 ModLink_CanAct(struct PlayState* play, u32 needs);
// The game's main camera made to set itself up again, so it re-reads Link's height and place (Player_GetHeight: he's
// grown or shrunk, a seat has raised him or let him down, he's been carried up into a vehicle or put back down out of
// one: the camera reads them only as it sets itself up). Never its animState written by hand
#define ModLink_ReloadCamera(play) (Play_GetCamera((play), CAM_ID_MAIN)->animState = 0)
// Link lets go of `actor` (frozen, gone, no longer his to deal with): his lock-on on it ended, a talk it offered, an
// item exchange and an ocarina interaction with it dropped, so nothing of Player's goes on with it. Never Player's
// fields cleared by hand
void ModLink_Forget(struct PlayState* play, struct Actor* actor);
// A talk `actor` offered Link that he hasn't taken yet (Actor_OfferTalk's, from its last update: Player takes it on A
// the frame after) is dropped, his lock-on and all else left as they are: for an actor held still from this frame (The
// World's stopped time), whose offer would otherwise still be good for one frame. Nothing once the talk is his
void ModLink_RefuseTalk(struct PlayState* play, struct Actor* actor);
// Link's lock-on on `from` handed to `to` (an actor that speaks for another gone, the one it spoke for: a voice of the
// mod's, mod_voice.h), so Z-targeting stays where it was; `to` NULL lets it go. Nothing when his lock-on is elsewhere
void ModLink_PassFocus(struct PlayState* play, struct Actor* from, struct Actor* to);
// Link's lock-on dropped, whatever it's on (or Switch targeting's parallel with nothing): Z-targeting cleared, as Player
// clears it, for a power that takes his aim (telekinesis). Never Player's fields cleared by hand
void ModLink_DropLockOn(struct PlayState* play);

// Link's colour filter (a glow: red hot, a flash), owned: `by` (its actor, or a static of its module) tints him
// `colorFlag` (COLORFILTER_COLORFLAG_*) at `intensity` (0 to 255) for `frames`, called again every frame to keep it on.
// The newest tint is the one on him; ModLink_TintEnd(play, by) takes it off now, only if it's still `by`'s (from
// Destroy: safe when it isn't). Never Actor_SetColorFilter on Player by hand (tools/check_kit_calls.py)
void ModLink_Tint(struct PlayState* play, void* by, u16 colorFlag, u16 intensity, u16 frames);
void ModLink_TintEnd(struct PlayState* play, void* by);

// ---------------------------------------------------------------------------------------------------------------------
// A blow of Link's put on an actor (z_mod_link.c): what a feature of his strikes with that isn't a swing of his own (a
// stomp's sword blow and its nut stun, say). ModLink_Blow(play, actor, dmgFlags, damage) puts up an
// AT cylinder of the player's (AT_TYPE_PLAYER, `dmgFlags` and `damage`, as his own sword's element) round `actor` for
// this frame (its body's radius and height and a margin: a neighbour inside it may take it too); the game's collision
// check takes it as the next frame begins, as it takes his sword, and the actor's own damage table decides what it does
// (the kit's enemies read it through ModHit_Source, a blow of Link's), reading it in its update that frame: a blow put
// up then goes in another cylinder, never over the one it reads. One a frame; false (nothing put up) in stopped time
// or for an actor that's gone (ModActor_Alive). Asked from frameWorld (Player's update comes before the enemies'), the
// actor sets its body against it in its own update after: put it up only in a frame the actor will update in (not held
// still by a freezeTimer, culled, or its category frozen), and try again where it didn't land.
// ModLink_BlowLanded(play, actor), the frame after: whether the last blow on `actor` was found on it by the collision
// check (AT_HIT, on that actor). What it did is the actor's own to read
s32 ModLink_Blow(struct PlayState* play, struct Actor* actor, u32 dmgFlags, s32 damage);
s32 ModLink_BlowLanded(struct PlayState* play, struct Actor* actor);

/**
 * Link's seat: Player's driving action, in which he sits at a vehicle's wheel (the truck, the flyer) or inside one (the
 * third boss's colossus), the vehicle moving him and reading the pad itself. Player is an overlay, which the vehicles
 * can't call, so Player_Init hands its two functions over (ModHooks_PlayerInit) and the seat keeps them.
 * - ModLink_Seat(play, vehicle): Link at `vehicle`'s wheel, his hands emptied (his parent the vehicle), or with NULL,
 *   back on his feet (Player's idle).
 * - ModLink_Seated(player): whether Link is in the driving action (false until Player_Init has run). It calls into
 *   Player's overlay: never from a drawHud (the pause menu unloads it).
 * The camera's raise at the wheel is ModAbility_SeatHeight (mod_ability.h), which Player_GetHeight asks. A vehicle
 * takes the seat through the vehicle kit (ModVehicle_Enter, _Leave: mod_vehicle.h), which keeps which vehicle has him.
 */
// ModLink_Seat(play, vehicle): the vehicle kit's, src/kit/mod_vehicle.inc.c, on Player's seat function as Player_Init
// handed it over (z_mod_link.c's)
extern void (*gModLinkSeat)(struct PlayState* play, struct Player* player, struct Actor* vehicle);
s32 ModLink_Seated(struct Player* player);

// ---------------------------------------------------------------------------------------------------------------------
// Link's body (what the wear kit places things on, mod_wear.h)

/**
 * Link's body: the body he's drawn as now (MODWEAR_BODY_*, mod_wear.h), what the wear kit places things on. His forms
 * are their PLAYER_FORM_* numbers; a body drawn on his form by the body kit (adult Link on his human form, Mario later:
 * mod_body.h) answers its line's wear body, so a feature that asks about his body asks this, never his form
 */
s32 ModBody_WearBody(struct Player* player);
#define ModLink_Body(player) ModBody_WearBody(player)

// ---------------------------------------------------------------------------------------------------------------------
// Link's movement requests, what he lands on and bumps into, his falls and his dash (z_mod_link_move.c: its own file,
// which tools/test_link_moves.py builds on the host)

/**
 * Link's movement requests: a feature asks the kit to move Link (a jump, a run of his own, his speed held up or
 * scaled, his fall slowed or not counted), never Player's fields or the pad by hand. Each is asked every frame it's
 * wanted (a jump once), as an input claim is: one made before Player's update (a module's frameInput) moves him that
 * frame, one from an actor's update (after Player's) the next, and all of them end with Player's frame. Of a jump, a
 * run, a speed floor or scale and an air velocity the newest asked is the one Player acts on; of a fall limit and a
 * fall scale the gentlest. Player acts on them only while Link's on his feet (ModLink_OnFeet), a jump and a speed floor
 * only on the ground; the air's only while he's airborne (ModLink_Airborne) and off the ground.
 *
 * A feature that moves Link for an ability asks the fight's rules first, with its ability line (ModBoss_Allows, or
 * ModBoss_TryUse on a press), before it asks ModLink_JumpOnA, _StompBounce, _FallScale or a dash; the developer kit's
 * tools are exempt.
 * - ModLink_RequestJump(play, velocity): a jump up at `velocity` from where he stands (Player's own jump: its
 *   animation, no voice). False, nothing asked, unless he's on his feet on the ground.
 * - ModLink_RequestJumpEx(play, jump): the same with a ModLinkJump's choices: HELD (the rise cut by `cut` the first
 *   frame A is up while he rises: a tap a low jump, held the whole height), IN_AIR (also from Player's jump action in
 *   the air: a bounce), TURN (he leaves along `yaw` at `speed`). False, nothing asked, when he can't jump.
 * - ModLink_JumpFor(play, heights): the velocity that takes Link `heights` of his own height up (Player_GetHeight, at
 *   the gravity Player's jump falls by and the game's movement scale), never a velocity by hand.
 * - ModLink_JumpOnA(play, owner, jump): a held-A jump, asked every frame it's wanted by the input arbiter's `owner`:
 *   in his own form, on his feet, A is idle-claimed (DO_ACTION_JUMP, MODINPUT_IDLE_TAKES_ROLL: where A would roll or
 *   do nothing, never the lock-on's jump attack, a talk, a door or a climb), and its press jumps (`jump`, HELD). Other
 *   forms keep their A (the Goron's curl, the Deku's spin). True the frame it jumps.
 * - ModLink_ForceRun(play, yaw): with the stick idle (pushed less than 8), Link runs along `yaw` as if the stick were
 *   pushed fully that way (a dash on its own: the Postman's wind-up).
 * - ModLink_SpeedFloor(play, speed): on the ground, his speed is at least `speed`, along the way he faces (a kick off).
 * - ModLink_SpeedScale(play, scale): his walk's and run's target speed times `scale` (0 holds him on the spot), 1 when
 *   nobody asks.
 * - ModLink_AirVelocity(play, velocityY): in the air, his speed up is `velocityY` (a rise held, a pound down).
 * - ModLink_FallLimit(play, speed): in the air, he falls no faster than `speed` (a glide).
 * - ModLink_FallScale(play, scale): his falls count for `scale` of their height (0: none counts at all, every landing
 *   a step's), re-based whenever Player begins a fall again (a ledge, a hookshot); a jump never hurts when he lands
 *   no lower than he left from, with or without it.
 * - ModLink_FallHeight(play): how far he's fallen since his fall began, whatever scale was asked.
 * - ModLink_StompBounce(play, velocity): off any body he comes down on this frame (a stomp that counts, below) he
 *   jumps again at `velocity`, never cut (a solid's top is landed on, never bounced off). ModLink_StompBounceOff(play,
 *   off, velocity): the same, asked after the stomp was seen, off `off` alone (the stomped actor deciding, or a
 *   feature's rule per target): Player jumps at his next update while he's still in the air.
 * - ModLink_OnFeet(play): whether Link stands, turns on the spot, walks or runs freely (Player's idle, turning,
 *   walking and running: what a jump or a transformation needs), as Player's last update ended.
 * - ModLink_Airborne(play): whether he's jumping or falling (Player's jump), as Player's last update ended.
 * The state they're kept in is gModLinkMove (the play test reads it).
 */
typedef struct ModLinkJump {
    /* 0x0 */ f32 velocity; // Up, as he leaves (ModLink_JumpFor)
    /* 0x4 */ f32 speed;    // With MODLINK_JUMP_TURN: his speed along `yaw` as he leaves
    /* 0x8 */ f32 cut;      // With MODLINK_JUMP_HELD: his speed up times this the first frame A is up as he rises
    /* 0xC */ s16 yaw;      // With MODLINK_JUMP_TURN
    /* 0xE */ u8 flags;     // MODLINK_JUMP_*
} ModLinkJump; // size = 0x10

#define MODLINK_JUMP_HELD (1 << 0)   // The rise cut when A is let go (Player's own copy of the pad)
#define MODLINK_JUMP_IN_AIR (1 << 1) // Also from the air (Player's jump action): a bounce
#define MODLINK_JUMP_TURN (1 << 2)   // He leaves along `yaw` at `speed`

s32 ModLink_RequestJump(struct PlayState* play, f32 velocity);
s32 ModLink_RequestJumpEx(struct PlayState* play, const ModLinkJump* jump);
f32 ModLink_JumpFor(struct PlayState* play, f32 heights);
s32 ModLink_JumpOnA(struct PlayState* play, s32 owner, const ModLinkJump* jump);
void ModLink_ForceRun(struct PlayState* play, s16 yaw);
void ModLink_SpeedFloor(struct PlayState* play, f32 speed);
void ModLink_SpeedScale(struct PlayState* play, f32 scale);
void ModLink_AirVelocity(struct PlayState* play, f32 velocityY);
void ModLink_FallLimit(struct PlayState* play, f32 speed);
void ModLink_FallScale(struct PlayState* play, f32 scale);
s32 ModLink_FallHeight(struct PlayState* play);
void ModLink_StompBounce(struct PlayState* play, f32 velocity);
void ModLink_StompBounceOff(struct PlayState* play, struct Actor* off, f32 velocity);
s32 ModLink_OnFeet(struct PlayState* play);
s32 ModLink_Airborne(struct PlayState* play);

/**
 * Link moved by a body with physics of its own (phase 8's Mario moves): ModLink_Drive(play, drive), asked every frame
 * it's wanted from a frameInput (before Player's update), puts his speed, way and facing and, in the air, his speed
 * up, gravity and fall cap on him as his update begins (ModLink_MoveStart), so his move this frame is exactly that.
 * MODLINK_DRIVE_GROUND acts while he's on his feet on the ground, _AIR while he's airborne off it. The newest asked
 * wins; it ends with the frame's requests (ModLink_MoveEnd). Player's collision (floor, walls, ceiling), landing and
 * actions stay his own. ModLink_Motion(play, &speed, &velocityY): his speed and speed up as his last update ended
 * (what a bounce, a ceiling or Player's own action left them), the moves' one read of Player
 */
typedef struct ModLinkDrive {
    /* 0x00 */ f32 speed;     // Along moveYaw, signed (a backflip goes backwards), world units a frame
    /* 0x04 */ f32 velocityY; // His speed up as the move begins (in the air)
    /* 0x08 */ f32 gravity;   // His gravity in this frame's move (in the air; negative)
    /* 0x0C */ f32 terminal;  // His fall's cap (in the air), negative as actor.terminalVelocity is
    /* 0x10 */ s16 moveYaw;
    /* 0x12 */ s16 faceYaw;   // shape.rot.y
    /* 0x14 */ u8 flags;      // MODLINK_DRIVE_*
} ModLinkDrive; // size = 0x18

#define MODLINK_DRIVE_GROUND (1 << 0) // On his feet on the ground (or locked on there: MODLINK_MOVE_LOCKED): speed,
                                      // moveYaw, faceYaw
#define MODLINK_DRIVE_AIR (1 << 1)    // In his jump, off the ground: all of it
#define MODLINK_DRIVE_WATER (1 << 2)  // Swimming (MODLINK_MOVE_SWIMMING as his last update ended, still in the water):
                                      // all of it, as given (gravity 0 while he swims)

void ModLink_Drive(struct PlayState* play, const ModLinkDrive* drive);
void ModLink_Motion(struct PlayState* play, f32* speed, f32* velocityY);
// Whether the drive asked this frame is MODLINK_DRIVE_GROUND: Player's own slide on a slippery slope gives way to it
// (the patch's Player_HandleSlopes asks, check_hooks' QUERIES)
s32 ModLink_DrivesGround(struct PlayState* play);
// ModLink_Settle(play): a body's moves taking Link back (asked every frame it's wanted, before Player's update, by
// a body whose moves would drive him: Mario's, on a frame they've let him go): free in his lock-on's walk or with his
// shield up (Player's actions the moves never drive), he's put in his stand (Player's own, or his lock-on's) as his
// update begins and kept there through it (the stick walks him from his lock-on's stand no more that frame: a Switch
// lock-on outlasts Z), so the moves have him from the next frame, never Z held or R pressed as the body came on keeping
// him Link. ModLink_Settles: whether it's asked this frame (the patch's Player_UpdateModPre, Player_Action_2 and _3
// ask, check_hooks' QUERIES)
void ModLink_Settle(struct PlayState* play);
s32 ModLink_Settles(struct PlayState* play);

/**
 * What a body with physics of its own reads of where Link is (phase 9's Mario: his swimming, climbing and lock-on),
 * as his last update ended (ModLink_MoveEnd), never Player's fields by hand:
 * - ModLink_Swimming(play): in one of Player's free swim actions (MODLINK_MOVE_SWIMMING).
 * - ModLink_WaterDepth(play): his feet's depth under the water's surface (negative above it), MODLINK_NO_WATER over
 *   no water.
 * - ModLink_WallKind(play): the steep wall against him (MODLINK_MOVE_WALL), its kind: MODLINK_WALL_CLIMBABLE (a
 *   ladder or vines: Player's own climb), _NO_GRAB (WALL_FLAG_0: no ledge of it to grab), or 0.
 * - ModLink_WallKindOf(play, poly, bgId): the same kind of any wall (one a line met: ModBoss_WallMet).
 * - ModLink_Touching(play, &top): the actor he touched (a dyna-poly wall's as his update ended, or a body his
 *   overlapped in the collision pass after it: one with MOD_ACTOR_POLE first), NULL none, and its top (world: a
 *   dyna-poly's highest point, a cylinder's top). Only compared and read for its trait and place: it can be gone.
 * - ModLink_LockedOn(play): what he's locked on to (Z-targeting, standing or moving: MODLINK_MOVE_LOCKED), NULL for
 *   none (or a lock-on with no target, a parallel). Only compared and read: it can be gone.
 * - ModLink_Put(play, pos, yaw): his feet put at `pos` facing `yaw`, still, as his next update begins
 *   (ModBoss_MovePlayer: no fall counted), asked every frame it's wanted, as the requests are: a hang's top, a pole.
 */
s32 ModLink_Swimming(struct PlayState* play);
f32 ModLink_WaterDepth(struct PlayState* play);
s32 ModLink_WallKind(struct PlayState* play);
s32 ModLink_WallKindOf(struct PlayState* play, struct CollisionPoly* poly, s32 bgId);
struct Actor* ModLink_Touching(struct PlayState* play, f32* top);
struct Actor* ModLink_LockedOn(struct PlayState* play);
void ModLink_Put(struct PlayState* play, Vec3f* pos, s16 yaw);
#define MODLINK_NO_WATER (-32000.0f)    // ModLink_WaterDepth over no water box (the game's BGCHECK_Y_MIN)
#define MODLINK_WALL_CLIMBABLE (1 << 0) // A wall Player climbs (WALL_FLAG_1, _3, or the wall flag 2's)
#define MODLINK_WALL_NO_GRAB (1 << 1)   // WALL_FLAG_0: never a ledge to grab

// What Player said of Link as his last update ended (ModLink_MoveEnd)
#define MODLINK_MOVE_ON_FEET (1 << 0)
#define MODLINK_MOVE_AIRBORNE (1 << 1)
#define MODLINK_MOVE_WALL (1 << 2)    // Against a steep wall (|normal.y| < 0.5: a step's edge isn't one): wallYaw
#define MODLINK_MOVE_CEILING (1 << 3) // His head hit a ceiling
#define MODLINK_MOVE_LANDED (1 << 4)  // He touched the ground this update
#define MODLINK_MOVE_SWIMMING (1 << 5) // In one of Player's free swim actions (the patch's Player_UpdateModPost)
#define MODLINK_MOVE_FLOOR (1 << 6)    // On a floor as his update ended (BGCHECKFLAG_GROUND), in any action
#define MODLINK_MOVE_LOCKED (1 << 7)   // Locked on (Player's lock-on stand and walk, the patch's Player_UpdateModPost):
                                       // the GROUND drive acts on him there, and a jump asked with it, as on his feet

typedef struct ModLinkMove {
    /* 0x00 */ f32 jump;       // A jump's velocity (0: none)
    /* 0x04 */ f32 speedFloor; // His speed on the ground at least this (0: none)
    /* 0x08 */ f32 speedScale; // His walk's and run's target speed times this (1: none)
    /* 0x0C */ s16 runYaw;     // The way a forced run goes
    /* 0x0E */ u8 run;         // A forced run asked for
    /* 0x0F */ u8 state;       // MODLINK_MOVE_*, as Player's last update ended
    /* 0x10 */ f32 jumpSpeed;  // The jump's ModLinkJump.speed, .cut, .yaw and .flags
    /* 0x14 */ f32 jumpCut;
    /* 0x18 */ f32 airVelocity; // In the air his speed up is this (with `air`)
    /* 0x1C */ f32 fallLimit;  // In the air he falls no faster (0: none)
    /* 0x20 */ f32 fallScale;  // His falls count for this of their height (1: none)
    /* 0x24 */ f32 bounce;     // Off a body he comes down on he jumps at this (0: none)
    /* 0x28 */ f32 bounceOff;  // Off bounceActor he jumps at this, at his next update (0: none)
    /* 0x2C */ struct Actor* bounceActor; // Only compared
    /* 0x30 */ f32 jumpRise;   // The rise of the last jump Player started (at his gravity and the movement scale), kept
    /* 0x34 */ s16 jumpYaw;
    /* 0x36 */ u8 jumpFlags;
    /* 0x37 */ u8 air;         // An air velocity asked
    /* 0x38 */ ModLinkDrive drive; // The drive asked this frame (flags 0: none)
    /* 0x50 */ s16 wallYaw;    // The steep wall's yaw with MODLINK_MOVE_WALL, as his last update ended
    /* 0x54 */ f32 depth;      // His feet's depth in water as his last update ended (MODLINK_NO_WATER: none)
    /* 0x58 */ Vec3f putPos;   // ModLink_Put's place and yaw, asked this frame (with `put`)
    /* 0x64 */ s16 putYaw;
    /* 0x66 */ u8 put;
    /* 0x67 */ u8 wallKind;    // MODLINK_WALL_* of the wall with MODLINK_MOVE_WALL
    /* 0x68 */ struct Actor* touch; // What he touched (ModLink_Touching), NULL none: only compared and read
    /* 0x6C */ f32 touchTop;   // Its top (world)
    /* 0x70 */ struct Actor* target; // What he's locked on to with MODLINK_MOVE_LOCKED (Player's focusActor), or NULL
} ModLinkMove; // size = 0x74

extern ModLinkMove gModLinkMove;

/**
 * What Link lands on and bumps into: his contacts, each frame's, for any actor or module to ask.
 * - A body (an actor's OC collider) he comes down on is a STOMP, one he hits from below with his head a BUMP: the
 *   game's collision pass (ModHooks_OnBodies) sees his body overlap it, his collider's bottom (or top) before his last
 *   update no lower (no higher) than its top (bottom) give or take his speed up or down, while he was in the air or
 *   landing. Any airborne action counts, the game's jump attack and backflip too.
 * - A solid's top he lands on is a STOMP and its underside he hits a BUMP (`solid` set), seen as his update ends. A
 *   thing that lies flat on the floor and must be stomped is a solid (mod_solids.def): a body that low is landed past.
 * - Player's roll into a tree (or a Beaver Race ring) is a ROLL (ModHooks_OnBonk).
 * Who never counts: a boss (ACTORCAT_BOSS: the game's bosses and mini-bosses, the mod's), an actor with
 * MOD_ACTOR_NO_STOMP (a row, or a fight's claim: the traits table), and what he rides, holds or is in a cutscene with
 * (while he is: a holder that has let him go counts again).
 *
 * Each is seen once by each actor: the window is published as Player's update ends in a frame the actors move in
 * (the contacts since the last such frame), so an actor that updates after Player sees it that frame, a solid (it
 * updates before Player) the next, and an actor frozen by a time stop the first frame it moves again (in stopped time
 * the window is empty, and what came then waits). One of Link's own things that moves in stopped time sees what came
 * then only once time moves.
 * - ModLink_Contact(play, kinds, actor): the window's first contact of one of `kinds` (MODLINK_CONTACT_*) with `actor`
 *   (NULL: with anything), or NULL. Only ever compared: the actor can be gone.
 * - ModLink_Stomped(play, actor), _Bumped: whether Link came down on `actor` (bumped it) in the window.
 * - ModLink_Bonked(play): what he rolled into, or NULL.
 * - ModLink_ContactCount(play), ModLink_ContactAt(play, i): every contact of the window, for a module that acts on
 *   the game's own actors (which never ask about themselves).
 * - ModLink_Landed(play): the height (unscaled) of the fall he landed from in the window, -1 if he didn't land: from
 *   its peak, the highest he's been since he left the ground (or since Player began his fall again in the air: a
 *   bounce, a glide's or a flight's every frame, a climb), down to where he landed, so a high jump that lands where
 *   it began reads its whole height.
 * - ModLink_StompBounced(play, actor): whether he came down on `actor` (a body) in the window and
 *   ModLink_StompBounce's bounce went off it (the charm's, Springs'): whatever else would bounce him off it
 *   asks no second (a bubble's ModLink_StompBounceOff). A StompBounceOff, asked after the window showed the stomp, is
 *   its asker's own to know.
 * The window is gModLinkContacts (the play test reads it).
 */
typedef struct ModLinkContact {
    /* 0x0 */ struct Actor* actor; // Only compared, never followed
    /* 0x4 */ f32 speedY;          // His speed up or down as it happened (a pound tells itself from a hop)
    /* 0x8 */ s16 id;              // The actor's id (the play test's)
    /* 0xA */ u8 kind;             // MODLINK_CONTACT_*
    /* 0xB */ u8 solid;            // A solid's top or underside (seen as his update ends), not a body
} ModLinkContact; // size = 0xC

#define MODLINK_CONTACT_ROLL (1 << 0)  // He rolled into it (Player's bonk)
#define MODLINK_CONTACT_STOMP (1 << 1) // He came down on it
#define MODLINK_CONTACT_BUMP (1 << 2)  // His head hit it from below
#define MODLINK_CONTACTS_MAX 4

typedef struct ModLinkContacts {
    /* 0x00 */ ModLinkContact out[MODLINK_CONTACTS_MAX];     // The window's
    /* 0x30 */ ModLinkContact pending[MODLINK_CONTACTS_MAX]; // Since it was last published
    /* 0x60 */ u32 outFrame;      // The game frame it was published in
    /* 0x64 */ s16 landed;        // The unscaled height of the fall he landed from in the window, -1 none
    /* 0x66 */ s16 pendingLanded;
    /* 0x68 */ u8 outCount;
    /* 0x69 */ u8 pendingCount;
    /* 0x6A */ u8 dropped;        // Contacts past MODLINK_CONTACTS_MAX in a window, dropped (counted for the play test)
    /* 0x6B */ u8 bounced;        // ModLink_StompBounce's bounce went off the window's bodies (ModLink_StompBounced)
} ModLinkContacts; // size = 0x6C

extern ModLinkContacts gModLinkContacts;

ModLinkContact* ModLink_Contact(struct PlayState* play, u32 kinds, struct Actor* actor);
s32 ModLink_ContactCount(struct PlayState* play);
ModLinkContact* ModLink_ContactAt(struct PlayState* play, s32 i);
s32 ModLink_Landed(struct PlayState* play);
s32 ModLink_StompBounced(struct PlayState* play, struct Actor* actor);
struct Actor* ModLink_Bonked(struct PlayState* play);
#define ModLink_Stomped(play, actor) (ModLink_Contact((play), MODLINK_CONTACT_STOMP, (actor)) != NULL)
#define ModLink_Bumped(play, actor) (ModLink_Contact((play), MODLINK_CONTACT_BUMP, (actor)) != NULL)

/**
 * Link's dash: carried from where he is to a point, frame by frame (or at once: a blink), by an actor holding him
 * with an ANIMATION hold (ModHold_Begin: a time stop goes on, and so does the dash). Asked only through the dash kit
 * (src/kit/mod_link_dash.inc.c: ModLinkDash_Try, the checks first), never by hand; one with no hold is a blink only.
 * - ModLink_Dash(play, by, to, yaw, frames, flags): his feet carried to `to` over `frames` frames (0: at once),
 *   facing `yaw`, while `by`'s ANIMATION hold has him: MODLINK_DASH_GO, or WAIT while the hold hasn't begun (in
 *   mid-air he lands first), NOT_HELD, ROOM (on Epona). With MODLINK_DASH_ON_FOOT and no `by`, a blink (frames 0)
 *   wherever he's free (not on Epona, not in the game's cutscene mode, not grabbed). Asked again while it runs, it's
 *   aimed again (a moving target).
 * - ModLink_Dashing(play, by): the frames left of `by`'s dash (0: none). ModLink_DashEnd(play, by): it stops.
 * A dash stops where he is (NOT_HELD) the frame `by`'s hold ends. Its state is gModLinkDash (the play test reads it).
 */
typedef struct ModLinkDashState {
    /* 0x00 */ Vec3f from;
    /* 0x0C */ Vec3f to;
    /* 0x18 */ struct Actor* by; // Only compared
    /* 0x1C */ s16 yaw;
    /* 0x1E */ u8 frames;
    /* 0x1F */ u8 left;   // Frames left (0: none)
    /* 0x20 */ u8 result; // MODLINK_DASH_*: the last try's, or how the dash ended
} ModLinkDashState; // size = 0x24

extern ModLinkDashState gModLinkDash;

// What a dash came to (ModLink_Dash, ModLinkDash_Try)
#define MODLINK_DASH_GO 0
#define MODLINK_DASH_WAIT 1      // The holder's hold hasn't begun (in mid-air he lands first): try again next frame
#define MODLINK_DASH_NOT_HELD 2  // Not its holder's ANIMATION hold (or it ended: the dash stopped where he was)
#define MODLINK_DASH_WALL 3      // A wall between
#define MODLINK_DASH_NO_GROUND 4 // A void, an exit, deep water, a climb or a drop too far
#define MODLINK_DASH_NO_ROOM 5   // No room there for his body
#define MODLINK_DASH_ARENA 6     // Outside a fight's playable area (ModBoss_PlayerMayStand)
#define MODLINK_DASH_ROOM 7      // Another room, too far, or on Epona
#define MODLINK_DASH_DONE 8      // Arrived
// How a dash is asked (ModLink_Dash's and the kit's ModLinkDash.flags)
#define MODLINK_DASH_ON_FOOT (1 << 0)    // A blink with no hold (frames 0)
#define MODLINK_DASH_DROP_OK (1 << 1)    // To a point any distance over the ground (he falls from there)
#define MODLINK_DASH_KEEP_HEIGHT (1 << 2) // His feet stay as high as the point asked, over lower ground (the blink)

s32 ModLink_Dash(struct PlayState* play, struct Actor* by, Vec3f* to, s16 yaw, u8 frames, u8 flags);
s32 ModLink_Dashing(struct PlayState* play, struct Actor* by);
void ModLink_DashEnd(struct PlayState* play, struct Actor* by);

// Player's (the patch asks these, check_hooks' QUERIES): ModLink_MoveStart before his update (the forced run put on his
// copy of the pad, `input`, the speed floor on his speed, his fall's start re-based, the air's asks and a dash's step:
// the jump wanted returned, for him to start, 0 for none), ModLink_MoveScale in his walk and run (what his target speed
// is multiplied by), and ModLink_MoveEnd after it (what he is now, `state` MODLINK_MOVE_*: what he landed on or bumped,
// the window published, the frame's requests ended)
f32 ModLink_MoveStart(struct PlayState* play, struct Player* player, void* input);
f32 ModLink_MoveScale(void);
void ModLink_MoveEnd(struct PlayState* play, struct Player* player, u32 state);

// The dispatcher's: ModHooks_OnBonk and ModHooks_OnBodies (two of the game's collider overlaps, one Link's body), and
// the link_move row's scene start and frameWorld (a frame time moves in)
void ModLink_OnBonk(struct PlayState* play, struct Actor* actor);
void ModLink_OnBodies(struct PlayState* play, void* leftCol, void* leftElem, void* rightCol, void* rightElem);
void ModLink_MoveSceneStart(struct PlayState* play);
void ModLink_FrameWorld(struct PlayState* play, struct Player* player);

// The dispatcher's: ModHooks_PlayerInit, and the link row's scene start
void ModLink_OnPlayerInit(void (*seat)(struct PlayState* play, struct Player* player, struct Actor* vehicle),
                          s32 (*seated)(struct Player* player));
void ModLink_OnSceneStart(struct PlayState* play);

#endif
