#ifndef MOD_GIVE_H
#define MOD_GIVE_H

#include "ultra64.h"

struct Actor;
struct PlayState;

/**
 * Mod: one of the mod's items held up as it's given (the kit's own hold-up: the mod's items have no get-item of the
 * game's, so Player's own can't show one). Link is held (ModHold, a cutscene's kind), the item given at once (before
 * he's let go: CLAUDE.md), he raises it (gPlayerAnim_link_demo_get_itemB) with the get-item fanfare, its icon over his
 * hands, then its "got it" box if it has one, and he's let go once that's closed. The same idiom the mod's own hold-ups
 * were written in by hand (the gathering, the first boss's shard...; the third boss's head is on it), shared.
 *
 * Its code is an overlay kit (docs/how-it-works.md, "Memory"): src/kit/mod_give.inc.c, static functions an actor that
 * gives includes once, before the conversation kit (`#include "kit/mod_give.inc.c"`, then `#include
 * "kit/mod_talk.inc.c"`): the conversation kit's GIVE of a mod item and the minigame kit's MODGAME_REWARD_MOD_ITEM hold
 * it up when the actor gives them a ModGive (ModTalk.give, ModGame.give; NULL, or the kit not included: given at once,
 * as before). The shop kit needs it (its counter's icons are drawn by ModGive_DrawIcon). tools/kit.py new-actor --kind
 * npc --shop and --kind minigame include it.
 *
 * Where Link can't be held up (in a cutscene, on Epona, at a wheel, in the air or the water, while a side cutscene
 * couldn't start: a boss fight), the item is given at once with the small item fanfare, as before, and Begin says so.
 *
 * The functions (src/kit/mod_give.inc.c):
 * - s32 ModGive_Begin(ModGive* give, PlayState* play, Actor* actor, u8 item, u16 text): the item given, held up when
 *   it can be (true), or at once (false: done). `text` its "got it" box (tools/kit.py new-item's MOD_<NAME>_TEXT_GOT),
 *   or 0 for none (a conversation's next box follows). An item out of the pool (ModItem_InPool, the player's choice
 *   on the patcher's page) is neither given nor held up (false: done); ModGive_BeginHeld's the same, its Update done.
 * - s32 ModGive_Update(ModGive* give, PlayState* play, Actor* actor): every frame from the actor's update (so a time
 *   stop freezes it) while it's on: true once Link is let go (and with nothing on).
 * - void ModGive_Draw(ModGive* give, PlayState* play): from the actor's Draw: the item's icon over Link's hands while
 *   he holds it up.
 * - void ModGive_End(ModGive* give, PlayState* play, Actor* actor): from Destroy: its hold let go, only its own.
 * - void ModGive_DrawIcon(PlayState* play, s32 item, Vec3f* pos): one of the mod's items' icon, standing at `pos` and
 *   turned to the camera (the shop's counter draws with it too).
 * - void ModGive_DrawIconEx(PlayState* play, s32 item, Vec3f* pos, f32 size, s16 roll): the same, `size` units across
 *   (16: DrawIcon's) and rocked `roll` about its middle (the gathering's faces over the heads of everyone it takes).
 * - s32 ModGive_BeginHeld(ModGive* give, PlayState* play, Actor* actor, u8 item, u16 text): the same, with Link held
 *   already by the caller (its own ModHold, or a boss's ModBossCam: a cutscene that ends with the item given): the
 *   raise, title card and box run on it, and the caller lets him go after Update says it's done. True (always held up).
 * - f32 ModGive_Lift(ModGive* give): how far up what's held is, 0 (not shown) to 1 (over his head), for MODGIVE_OWN_LOOK.
 * - void ModGive_HandsPos(PlayState* play, Vec3f* pos): where his raised hands hold it (its lift's top).
 *
 * A chest of the mod's (one that holds a mod item: the game's En_Box holds only a get-item of the game's) is
 * ModChestMod, in the same kit: ModReward_ChestModInit(chest, item, text, cam) from Init, ModReward_ChestMod(chest,
 * play, actor) every frame from its update (Link in front of it and A, its prompt shown only while a side cutscene can
 * start, ModEvent_CanStartCutscene: the kit's A, Link put there and his chest-opening
 * animation, the lid, the chest's sounds and fanfare, what's in it rising, then the item held up through ModGive:
 * its flags and title set on chest->give before), and ModReward_ChestModEnd in Destroy. The chest's model is the
 * actor's own, its lid turned by chest->lid; what rises is the actor's own at ModReward_ChestModRise (with
 * MODGIVE_OWN_LOOK), or the item's icon.
 */

#define MODGIVE_STAGE_NONE 0  // Nothing on
#define MODGIVE_STAGE_HOLD 1  // Link held: his raise waits for the hold's first frame (ModBoss_PlayerAct)
#define MODGIVE_STAGE_RAISE 2 // He raises it, its fanfare on
#define MODGIVE_STAGE_BOX 3   // Its "got it" box up

// What the giver sets on its ModGive before Begin (`flags`, and `cam` and `title`; zeroed: none of it):
// - MODGIVE_OWN_LOOK: no icon: the giver draws what's held itself (its own model, a head, a fruit), at
//   ModGive_HandsPos as ModGive_Lift (0 to 1) raises it, from its Draw.
// - MODGIVE_CAMERA: a two-shot of Link and the giver on `cam` (a ModBossCam of the giver's own) for the hold-up's
//   length, started only when a side cutscene can (else the hold-up as without it), ended with it.
// - MODGIVE_CAMERA_WIDE: with MODGIVE_CAMERA, the two-shot twice as far back and higher (something big held: a
//   colossus's head lying where it fell).
// - MODGIVE_FORM_POSE: he raises it in his form's own get-item pose, as the game picks it (Deku Link's
//   gPlayerAnim_pn_getB), not the kit's one for every form.
// - MODGIVE_DIRECTOR: the hold-up is part of a cutscene of the giver's on the cutscene director (ModBossCs,
//   mod_boss_cam.h): `cam` is that director's camera (`&cs.cam`, its first member), its box is said through it
//   (ModBossCs_Say), so the director's clock holds under it (the box the cutscene waits for), and a chest of the mod's
//   (ModChestMod, `cam` its director's camera, the flag on its `give`) begins and ends its opening on it
//   (ModBossCs_Begin, ModBossCs_End). With ModGive_BeginHeld (the giver's own cutscene holds Link) or a chest.
// - Something that isn't a pouch item (a blade, given by ModBlade_Give first) is held up with `item` ITEM_NONE and
//   MODGIVE_OWN_LOOK (the giver draws it): the kit gives nothing (ModItem_Give gives only the mod's own items) and
//   only holds it up, with its fanfare and its title.
// - `title`: a title card (128 by 40 IA8, the boss kit's ModBoss_ShowTitleEx, silent under the fanfare) as he raises it;
//   MODGIVE_TITLE_TALL: 128 by 64 (the fire power's).
#define MODGIVE_OWN_LOOK (1 << 0)
#define MODGIVE_CAMERA (1 << 1)
#define MODGIVE_TITLE_TALL (1 << 2)
#define MODGIVE_CAMERA_WIDE (1 << 3)
#define MODGIVE_FORM_POSE (1 << 4)
#define MODGIVE_DIRECTOR (1 << 5)

typedef struct ModGive {
    /* 0x00 */ u8 item;   // The mod item given (ITEM_MOD_*)
    /* 0x01 */ u8 stage;  // MODGIVE_STAGE_*
    /* 0x02 */ s16 timer; // Frames into its stage
    /* 0x04 */ u16 text;  // Its "got it" box, or 0
    /* 0x06 */ u8 flags;  // MODGIVE_*: the giver's, set before Begin
    /* 0x07 */ u8 hold;   // How Link is held for it: MODGIVE_HOLD_* (the kit's own, its camera's, or the caller's)
    /* 0x08 */ struct ModBossCam* cam; // MODGIVE_CAMERA's camera (the giver's own), MODGIVE_DIRECTOR's, or NULL
    /* 0x0C */ void* title; // A title card shown as he raises it, or NULL
} ModGive; // size = 0x10

#define MODGIVE_HOLD_KIT 0    // ModHold, begun and ended by the kit
#define MODGIVE_HOLD_CAMERA 1 // MODGIVE_CAMERA's camera, started and ended by the kit (it holds Link)
#define MODGIVE_HOLD_CALLER 2 // The caller's own (ModGive_BeginHeld): never begun or ended by the kit

#define MODCHEST_SHUT 0   // Waiting for Link's A in front of it
#define MODCHEST_OPEN 1   // Its lid opening, what's in it rising
#define MODCHEST_GIVE 2   // The item held up (ModGive, on the chest's hold)
#define MODCHEST_EMPTY 3  // Opened

typedef struct ModChestMod {
    /* 0x00 */ ModGive give;           // The hold-up (set give.flags and give.title before it opens)
    /* 0x10 */ struct ModBossCam* cam; // The chest's own camera for its shots, or NULL (Link held, the game's camera)
    /* 0x14 */ s16 timer;
    /* 0x16 */ s16 lid;                // The lid's turn: 0 shut, MODCHEST_LID_OPEN open
    /* 0x18 */ u16 text;               // The item's "got it" box
    /* 0x1A */ u8 item;                // ITEM_MOD_*
    /* 0x1B */ u8 state;               // MODCHEST_*
} ModChestMod; // size = 0x1C

#define MODCHEST_LID_OPEN (-0x5000)

#endif
