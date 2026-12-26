#ifndef MOD_BODY_ITEM_H
#define MOD_BODY_ITEM_H

#include "ultra64.h"
#include "z64math.h"
#include "z64animation.h"

struct PlayState;
struct Player;

/**
 * Mod: the body-items kit, what a body drawn on Link holds in place of the human's lists: z_mod_body_item.c
 * (docs/how-it-works.md, "On another body").
 *
 * Its lines are src/mod_body_items.def (a body's roots, the human list each replaces, the sheath's states, frames round
 * the game's own held draws, vector sites and blade looks). Three ways a human thing reaches the body:
 * - the list map: every list Player's overrides pick for the human (a hand, the sheath, the waist, first person's)
 *   reaches the map (EnModBodyItems_List) through the body kit's wrapper (src/kit/mod_body_draw.inc.c), which answers
 *   the body's root for it, or the limb's own list (`own`, the body skeleton's) when no line knows it;
 * - wears: what the body's piece has no list for is a wear line placed on the body's wear body (mod_wears.def), asked
 *   from the drawLink row (ModBodyItem_DrawLinkRow) or the blade registry's (through ModBodyItem_BladeLook);
 * - frames and vectors: the game's own draws of a held thing (a bottle, a mask, the bow string) scaled and moved for the
 *   body (ModBodyItem_FrameBegin/_End round them), and the places the game reads in the hand (the nocked arrow, the
 *   hookshot's: ModBodyItem_Vec).
 * For Link's own body (ModBody_Native) every call answers as if it weren't there. No item's logic changes: his form is
 * the human's.
 *
 * Where its code lives (memory): the names here are the code segment's (Player's draw asks them in every scene), each
 * a call through gModBodyItem.kit; the code behind them and the lines are an actor's overlay, En_Mod_Body_Items, which
 * the module's frameInput row keeps alive only while Link is drawn as another body (the adult: in the Temple of Time
 * alone), so they cost the actors' memory nothing anywhere else. Its Init sets the kit, its Destroy clears it.
 */

// A root of a body's piece: its id (MOD_BODY_ROOT's place)
typedef enum ModBodyRootId {
#define MOD_BODY_ROOT(body, root) MODBODY_ROOT_##root,
#define MOD_BODY_LIST(body, table, index, cond, root)
#define MOD_BODY_SHEATH(body, back, sheathed, root)
#define MOD_BODY_FRAME(body, site, rsp, sx, sy, sz, x, y, z)
#define MOD_BODY_VEC(body, site, mode, x, y, z)
#define MOD_BODY_BLADE(body, blade, wear)
#include "mod_body_items.def"
#undef MOD_BODY_ROOT
#undef MOD_BODY_LIST
#undef MOD_BODY_SHEATH
#undef MOD_BODY_FRAME
#undef MOD_BODY_VEC
#undef MOD_BODY_BLADE
    MODBODY_ROOT_COUNT
} ModBodyRootId;

// A site where the game draws or reads something in a hand or on the face (MOD_BODY_FRAME's and MOD_BODY_VEC's `site`):
// its bit in ModBodyItemState's frames
#define MODBODY_SITE_HELD 0      // Frame: the left hand's held thing (func_80128640: a mask in hand, a Deku Stick, a bottle)
#define MODBODY_SITE_FACE 1      // Frame: the mask on his face (the head's mask block)
#define MODBODY_SITE_BOWSTRING 2 // Frame: the bow's string (the right hand's string draw)
#define MODBODY_SITE_ARROW 3     // Vector: the nocked arrow's place in the left hand
#define MODBODY_SITE_HOOKSHOT 4  // Vector: the hookshot's two places in the right hand (its chain, the held actor)

// A list line's condition (MOD_BODY_LIST's `cond`)
#define MODBODY_IF_ANY 0        // Always
#define MODBODY_IF_MASTER 1     // The blade in his hand is the Master Sword (ModBlade_InHand), awakened too
#define MODBODY_IF_NOT_MASTER 2 // Any other

// A list line's index (MOD_BODY_LIST's `index`) besides an equip index
#define MODBODY_KEY_FORM (-1) // The table's human pair (near and far)
#define MODBODY_KEY_LIST (-2) // `table` is one list's symbol (first person's)

// The sheath's states (MOD_BODY_SHEATH's `back` and `sheathed`)
#define MODBODY_BACK_NONE 0   // No shield on his back
#define MODBODY_BACK_HERO 1   // The Hero's Shield
#define MODBODY_BACK_MIRROR 2 // The Mirror Shield
#define MODBODY_SHEATHED_NONE 0   // No sword in the sheath (drawn, or none)
#define MODBODY_SHEATHED_MASTER 1 // The Master Sword
#define MODBODY_SHEATHED_OTHER 2  // Another (his own, a great blade): OoT's empty scabbard

// A frame's `rsp` and a vector's `mode`
#define MODBODY_FRAME_RSP 1   // The game's draw there doesn't load its own matrix: the frame loads it
#define MODBODY_VEC_SET 0     // The site's place is the line's
#define MODBODY_VEC_SCALE 1   // The site's place times x thousandths

// The kit's code (En_Mod_Body_Items' overlay, kept while Link is drawn as another body): what the code segment's
// names below, and the body kit's ModBody_Become, _DrawBegin and _DrawEnd (mod_body.h), answer through while it's in
typedef struct ModBodyItemKit {
    s32 (*become)(struct PlayState* play, struct Player* player, s32 body);
    void** (*drawBegin)(struct PlayState* play, struct Player* player, void** skeleton, s32 eyeIndex, s32 mouthIndex,
                        OverrideLimbDrawFlex* override);
    void (*drawEnd)(struct PlayState* play);
    void (*frame)(struct PlayState* play, struct Player* player, s32 site, s32 begin);
    Vec3f* (*vec)(struct Player* player, s32 site, Vec3f* v);
    s32 (*bladeLook)(struct Player* player, s32 blade, s32 look);
    void (*drawLink)(struct PlayState* play, struct Player* player);
    s32 (*own)(struct PlayState* play, struct Player* player); // An OWN body's actor spawned again if there's room
} ModBodyItemKit;

typedef struct ModBodyItemState {
    /* 0x00 */ s8 roots[5];  // The root (MODBODY_ROOT_*) the map answered at the last draw on PLAYER_LIMB_LEFT_HAND and
                             // the limbs after it (-1: none, the limb's own): [0] the left hand, [3] the right, [4] the
                             // sheath
    /* 0x05 */ u8 framesNow; // The sites framed in this draw (1 << MODBODY_SITE_*)
    /* 0x06 */ u8 frames;    // The sites framed in the last whole draw (the play test's)
    /* 0x08 */ u16 mapped;   // Lists mapped to a body's root, counted
    /* 0x0C */ const ModBodyItemKit* kit; // The kit's code while its actor is (NULL: every name answers as for Link)
    /* 0x10 */ struct Actor* actor;       // Its actor (En_Mod_Body_Items), NULL while there's none
} ModBodyItemState; // size = 0x14

extern ModBodyItemState gModBodyItem;

// The Gilded Sword's hilt and blade without the hand (Link's own object), the adult's own-sword look's (mod_wears.def)
extern Gfx gModBodyItemGildedDL[];

/**
 * Round the game's own draw at `site` (Player's post-limb draw, the patch's): the body's frame for it begun (Begin) and
 * ended (End), its bit set in framesNow. Nothing for Link's own body, or a body with no frame there. One function
 * (ModBodyItem_Frame, `begin` true or false) under the patch's two names
 */
void ModBodyItem_Frame(struct PlayState* play, struct Player* player, s32 site, s32 begin);
#define ModBodyItem_FrameBegin(play, player, site) ModBodyItem_Frame(play, player, site, true)
#define ModBodyItem_FrameEnd(play, player, site) ModBodyItem_Frame(play, player, site, false)

/**
 * The place the game reads at vector `site` (the patch's): `v` for Link's own body or a body with no line there, else
 * the line's place (MODBODY_VEC_SET) or `v` scaled (MODBODY_VEC_SCALE: a copy, kept until the next call)
 */
Vec3f* ModBodyItem_Vec(struct Player* player, s32 site, Vec3f* v);

/**
 * The look `blade` (MOD_BLADE_*, a line) is drawn with on the body this Player is drawn as, `look` its line's look now
 * (whole or flat): `look` for Link's own body, for a flat look and for a blade with no MOD_BODY_BLADE line (its look
 * is placed on the body: tools/check_body_items.py); else that line's wear (MOD_WEAR_NONE: nothing, the list map's
 * own; MOD_BLADE_OWN's the first of three, by ModBlade_OwnSword). The blade registry's drawLink row and its keep ask it
 */
s32 ModBodyItem_BladeLook(struct Player* player, s32 blade, s32 look);

// The dispatcher's rows (z_mod_hooks.c): the kit's actor and the body's look kept while Link is to be drawn as another
// body, in every form (frameInput, any time: its Init is passive, its Update kills it once he's his own again), an OWN
// body's actor tried again each frame it isn't in (before the body kit's moves row), and the body ended
// (MODBODY_ENDED_ROOM) at once when it can't come in, or once it has been drawn as nothing for MODBODY_LOOK_WAIT draws; the body's own wears asked (the adult's hookshot) and the last whole draw's map
// and frames kept for the play test (drawLink)
void ModBodyItem_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModBodyItem_DrawLinkRow(struct PlayState* play, struct Player* player);

#endif
