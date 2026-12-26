#ifndef MOD_MAKER_OCARINA_H
#define MOD_MAKER_OCARINA_H

#include "ultra64.h"
#include "mod_maker.h"
#include "z64environment.h"

struct ActorContext;

/**
 * Mod: Ocarina of Time's creatures and bosses by their own code (maker/README.md, "Ocarina of Time's creatures").
 *
 * Each is that game's own actor: its overlay, put in from the player's Ocarina ROM as the game is made (the kit's
 * fill), with its numbers made Majora's Mask's (where a structure's field is, which function a call goes to, which
 * actor, object or sound a number names) by makerkit's list of them (maker/makerkit/oot_actors.json, derived numbers
 * only). So this game runs it as an actor of its own: a row of the actor table (ACTOR_MAKER_OCARINA_0 on), its place in
 * the project's file its record's.
 *
 * What it calls that this game hasn't, or has otherwise, is the host's (ovl_En_Maker_Ocarina): an unseen actor brought
 * in with the first of them in a scene. A call to one of its functions goes through gModMakerOcarinaCalls, whose
 * addresses makerkit knows (an overlay's own moves). The host also has a blow on one of them land by Ocarina's rules:
 * Link's weapons as the ones that game's tables of damage know (ModMakerOcarina_Strikes, _Hurts).
 */

// One actor's record (MOD_MAKER_TABLE_OCARINA), ACTOR_MAKER_OCARINA_0's the first: where its overlay is in the
// project's file of them (a hole, as an object's is), and where it was linked
#define MOD_MAKER_OCARINA_SLOTS 40
// The last of them, which stays empty: who their code gets for an actor that's nowhere in this game (its actor_names.py)
#define ACTOR_MAKER_OCARINA_LAST ACTOR_MAKER_OCARINA_39
typedef struct ModMakerOcarinaRec {
    /* 0x00 */ ModMakerFile file;
    /* 0x08 */ u32 markAt; // As ModMakerObjectRec's
    /* 0x0C */ u32 mark;
    /* 0x10 */ u32 vramStart;
    /* 0x14 */ u32 vramEnd; // (its unset data past its file's end too)
    /* 0x18 */ u32 profile;
    /* 0x1C */ u32 part; // Whether it's that game's En_Part, a piece of a body, which the host makes
} ModMakerOcarinaRec; // size = 0x20

// What's at the start of that file: tables of Ocarina's that its creatures' code asks for by number
#define MOD_MAKER_OCARINA_DAMAGE_TABLES 23
#define MOD_MAKER_OCARINA_DROP_TABLES 15
#define MOD_MAKER_OCARINA_DROPS 16
typedef struct ModMakerOcarinaData {
    /* 0x000 */ u8 damage[MOD_MAKER_OCARINA_DAMAGE_TABLES][0x20];
    /* 0x2E0 */ u8 dropIds[MOD_MAKER_OCARINA_DROP_TABLES][MOD_MAKER_OCARINA_DROPS];
    /* 0x3D0 */ u8 dropCounts[MOD_MAKER_OCARINA_DROP_TABLES][MOD_MAKER_OCARINA_DROPS];
} ModMakerOcarinaData; // size = 0x4C0

// Then the lights of each of that game's scenes one of its bosses is fought in, as Boss_Maker_Game asks for them
#define MOD_MAKER_OCARINA_LIGHTS 32
typedef struct ModMakerOcarinaLights {
    /* 0x000 */ s32 count;
    /* 0x004 */ EnvLightSettings lights[MOD_MAKER_OCARINA_LIGHTS];
    /* 0x2C4 */ u8 pad[0xC];
} ModMakerOcarinaLights; // size = 0x2D0

// What Ocarina's save has that this game's hasn't, and its creatures' code reads or writes: after this game's own
// (SaveContext's last field, maker/runtime/parts/ocarina.py), which is never saved: whether Link is a child there, and
// the marks of that game's story, none of them set as a file begins
typedef struct ModMakerOcarinaSave {
    /* 0x00 */ s32 linkAge; // MOD_MAKER_OCARINA_ADULT, _CHILD
    /* 0x04 */ u16 eventChkInf[14];
    /* 0x20 */ u16 itemGetInf[4];
    /* 0x28 */ u16 infTable[30];
    /* 0x64 */ s32 gsFlags[6];
    /* 0x7C */ s16 subTimerState;
    /* 0x7E */ s16 subTimerSeconds;
    /* 0x80 */ u8 inventory[0x60];
    /* 0xE0 */ u8 equips[0xA];
    /* 0xEA */ u8 pad[2];
} ModMakerOcarinaSave; // size = 0xEC
#define MOD_MAKER_OCARINA_ADULT 0
#define MOD_MAKER_OCARINA_CHILD 1
#define gModMakerOcarinaSave (*(ModMakerOcarinaSave*)gSaveContext.ocarina)

// The host's functions, a line each (their order is makerkit's to know: the manifest's)
#define OCARINA_CALL(name) MOD_MAKER_OCARINA_CALL_##name,
typedef enum ModMakerOcarinaCall {
#include "mod_maker_ocarina_calls.def"
    MOD_MAKER_OCARINA_CALL_MAX
} ModMakerOcarinaCall;
#undef OCARINA_CALL

// A call of theirs: two instructions, a jump to the host's function and its empty slot (a return, with no host)
extern u32 gModMakerOcarinaCalls[MOD_MAKER_OCARINA_CALL_MAX][2];

struct Collider;
typedef struct ModMakerOcarina {
    /* 0x0 */ void* host;  // The host (an EnMakerOcarina), NULL: none in this scene
    /* 0x4 */ u32 data;    // Where ModMakerOcarinaData is (VROM), 0: no creature of Ocarina's is in
    // The host's rules for a blow (the colliders are the game's Collider and ColliderElement, `vs` its ColChkVsFunc)
    /* 0x8 */ void (*strikes)(struct PlayState* play, void* colChkCtx, void* atCol, void* acCol, void* vs);
    /* 0xC */ void (*hurts)(struct PlayState* play, void* col, void* elem);
    /* 0x10 */ s16 part; // The actor a piece of a body is (ACTOR_MAKER_OCARINA_n), 0: none's in the project
    /* 0x12 */ u8 missed; // Whether one was asked for this frame that couldn't come (no Ocarina ROM: ModMakerOcarina_Read)
} ModMakerOcarina; // size = 0x14

extern ModMakerOcarina gModMakerOcarina;

// What a few functions of its bosses can't reach where this game keeps it (maker/oot/actor_shim.py's MIRRORS): copies of
// it, in the last bytes of play->envCtx, which nothing of the game's uses. The host keeps them, each frame
#define MOD_MAKER_OCARINA_ROOM(play) (*(s8*)&(play)->envCtx.unk_F7[0])       // roomCtx.curRoom.num
#define MOD_MAKER_OCARINA_EFFECTS(play) (*(void**)&(play)->envCtx.unk_F7[1]) // specialEffects
#define MOD_MAKER_OCARINA_FRAMES(play) (*(u32*)&(play)->envCtx.unk_F7[5])    // gameplayFrames

// Whether an actor is one of them
#define ModMakerOcarina_Is(actor) \
    (((actor) != NULL) && ((u32)((actor)->id - ACTOR_MAKER_OCARINA_0) < MOD_MAKER_OCARINA_SLOTS))

// The project's records read into the actor table (ModMaker_ReadHeader)
void ModMakerOcarina_Read(void);
// A new scene: the host is gone with the last one's actors (the dispatcher's onSceneStart)
void ModMakerOcarina_OnSceneStart(struct PlayState* play);
// A room whose every enemy is one that couldn't come is as good as cleared (the dispatcher's frameWorld): what waits for
// that isn't shut for good on someone with no Ocarina ROM
void ModMakerOcarina_UpdateWorld(struct PlayState* play, struct Player* player);
// Actor_LoadOverlay (ModHooks_MayLoad): whether actor `index` may be loaded: for one of them, the host is in first
s32 ModMakerOcarina_MayLoad(struct ActorContext* actorCtx, s32 index);
// CollisionCheck_AC (ModHooks_Strikes) and CollisionCheck_ApplyDamage (ModHooks_Hurts): a blow on one of them, by the
// host's rules: false, nothing done, for a blow on any other actor
s32 ModMakerOcarina_Strikes(struct PlayState* play, void* colChkCtx, void* atCol, void* acCol, void* vs);
s32 ModMakerOcarina_Hurts(struct PlayState* play, void* col, void* elem);

#endif
