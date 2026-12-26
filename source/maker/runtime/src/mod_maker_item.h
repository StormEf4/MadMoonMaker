#ifndef MOD_MAKER_ITEM_H
#define MOD_MAKER_ITEM_H

#include "ultra64.h"
#include "mod_maker.h"
#include "mod_item.h"
#include "mod_maker_item_text.h"

struct PlayState;
struct Player;
struct ModAbility;

/**
 * Mod: the Zelda maker's items (maker/README.md, "Items"): MOD_MAKER_ITEM_SLOTS pouch items of the item registry's,
 * ITEM_MOD_MAKER_0 on (lines of src/mod_items.def started by tools/kit.py new-item: each with its pouch flag, its tick
 * box in the item pool and its line in the ability registry, MOD_FIGHT_ALLOWED), whose name, icon and use are a
 * project's: slot n's are record n of MOD_MAKER_TABLE_ITEMS (ModMakerItemRec), read when they're asked for. With no
 * project, or no record for a slot, it keeps its line's stand-in look and does nothing.
 *
 * - Its icon and name are the item registry's look (sLooks, ModItemLookLoad: mod_item.h): read wherever the game shows
 *   them (the pause menu's pouch, its name panel and equipping, the C buttons, a give's hold-up over Link's head), the
 *   icon from the pool's blob table (32x32 RGBA32, the game's own icon format) or the game's own icon of one of its C
 *   button items, the name drawn into the pause menu's 128x16 IA4 in the game's own message font;
 * - its C button's use is one of a fixed menu (MOD_MAKER_ITEM_USE_*): nothing (a key: what owning it opens is a
 *   place's MODCOND_ITEM), health or magic (through the fight's rules, ModBoss_Spend), rupees, a flag set, a shot
 *   (En_Maker_Shot: the project's speed, damage, reach and colour, striking for Link as an arrow does, its blows the
 *   kit's hit source's), a fire shot (lights torches, burns what fire burns), a swing (shots out all round Link, a
 *   short way), a throw (out and back to his hand), a smash (a heavy blow before him), a guard (nothing hurts him for a
 *   while), a return (a spot marked, then gone back to) or a mask (worn on his face, one mask at a time: its power, a run
 *   faster, a jump higher on A, no fall damage, a while on the air or a slow fall, asked of the kit every frame it's
 *   worn: ModLink_SpeedScale, _JumpOnA, _FallScale, _AirVelocity, _FallLimit); refused (the error sound, nothing used)
 *   when it would change nothing; `cost` takes magic for each use; `consumed` takes it back once it's used;
 * - its line in the ability registry is an asked line (ModAbilityAsk, mod_ability.h): its flags are its use's
 *   (ModMakerItem_Ability: a heal MOD_CAN_HEAL, a shot MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR, a mask MOD_IS_MASK and its
 *   power's...) and its fight rule its record's `fight`, read from its record whenever the line is asked, so a boss's
 *   rules (and a body's or a minigame's refusals by flag) see what it truly does;
 * - Link gets one from a pickup or a chest of the maker's (En_Maker_Item: held up with the give kit, its record's
 *   `aboutText` its box), or from anything of another part's that gives it with ModItem_Give (its id:
 *   ModMakerItem_Id) before Link is let go. Owning it is the registry's saved state (its pouch flag), never the
 *   maker's flags.
 */

// The slots (maker/runtime/parts/items.py's SLOTS): every id of the kit's items the blank kit leaves (src/mod_item.h's
// 0xD0 to 0xEF, less its two), ITEM_MOD_MAKER_0 to _29, each an entry of the item pool (its 32, less the kit's two)
#define MOD_MAKER_ITEM_SLOTS 30
// A slot in an actor's params (En_Maker_Item's and En_Maker_Shot's): its low bits, this many
#define MOD_MAKER_ITEM_SLOT_BITS 5

// What its C button does (ModMakerItemRec's `use`)
#define MOD_MAKER_ITEM_USE_NONE 0   // Nothing (a key item, to have and show): the error sound
#define MOD_MAKER_ITEM_USE_HEAL 1   // `amount` health (16 a heart), as much as the fight's rules let it (ModBoss_Spend)
#define MOD_MAKER_ITEM_USE_MAGIC 2  // `amount` magic, likewise (Link needs his magic)
#define MOD_MAKER_ITEM_USE_RUPEES 3 // `amount` rupees
#define MOD_MAKER_ITEM_USE_FLAG 4   // Sets its `flag` (a maker flag, a switch...): a lamp lit, a lock turned
#define MOD_MAKER_ITEM_USE_SHOT 5   // A shot along Link's facing (En_Maker_Shot): `speed`, `amount` its damage, `reach`
#define MOD_MAKER_ITEM_USE_FIRE 6   // The same, a fire shot: lights torches, burns what fire burns
#define MOD_MAKER_ITEM_USE_SWING 7  // Shots out all round Link (En_Maker_Shot), `reach` from him: a swing that strikes
#define MOD_MAKER_ITEM_USE_MASK 8   // Worn on his face (on until pressed again): its `power` while it's worn
#define MOD_MAKER_ITEM_USE_THROW 9  // Thrown the way he faces and back to his hand (En_Maker_Shot): `speed`, `amount` its
                                    // damage, `reach`; it strikes both ways, and brings back the drops it touches
#define MOD_MAKER_ITEM_USE_SMASH 10 // A heavy blow on the ground before him (En_Maker_Shot), `reach` across: it breaks what
                                    // a bomb or a Goron's fist does
#define MOD_MAKER_ITEM_USE_GUARD 11 // For `seconds` nothing hurts him (ModMakerItem_FrameInput), a glow on him
#define MOD_MAKER_ITEM_USE_RETURN 12 // Its first press marks the spot he stands on, its next takes him back there from
                                    // wherever he is (his respawn data), the mark spent
#define MOD_MAKER_ITEM_USE_MAX 13

// What a blow is made of (ModMakerItemRec's `element`: a shot's, a swing's, a throw's, a smash's), its damage bits: what
// a target's own table says of them
#define MOD_MAKER_ITEM_ELEMENT_NONE 0  // Its use's own
#define MOD_MAKER_ITEM_ELEMENT_FIRE 1  // A fire arrow's: lights torches, burns
#define MOD_MAKER_ITEM_ELEMENT_ICE 2   // An ice arrow's: freezes
#define MOD_MAKER_ITEM_ELEMENT_LIGHT 3 // A light arrow's
#define MOD_MAKER_ITEM_ELEMENT_STUN 4  // A Deku Nut's: stuns, and hurts little or nothing
#define MOD_MAKER_ITEM_ELEMENT_MAX 5

// A mask's power (ModMakerItemRec's `power`), asked of the kit every frame it's worn, while the fight's rules allow it
#define MOD_MAKER_ITEM_POWER_NONE 0
#define MOD_MAKER_ITEM_POWER_RUN 1  // Faster on his feet (ModLink_SpeedScale: MOD_MAKER_ITEM_RUN_SCALE)
#define MOD_MAKER_ITEM_POWER_JUMP 2 // A jump on A, held for its height (ModLink_JumpOnA: MOD_MAKER_ITEM_JUMP_HEIGHTS)
#define MOD_MAKER_ITEM_POWER_FALL 3 // No fall damage (ModLink_FallScale 0)
#define MOD_MAKER_ITEM_POWER_HOVER 4 // Off a ledge, or at the top of a jump, he stays up a while (ModLink_AirVelocity 0 for
                                     // MOD_MAKER_ITEM_HOVER_FRAMES)
#define MOD_MAKER_ITEM_POWER_GLIDE 5 // He falls slowly, unhurt (ModLink_FallLimit: MOD_MAKER_ITEM_GLIDE_SPEED)
#define MOD_MAKER_ITEM_POWER_MAX 6
#define MOD_MAKER_ITEM_HOVER_FRAMES 40
#define MOD_MAKER_ITEM_GLIDE_SPEED 2.5f
#define MOD_MAKER_ITEM_RUN_SCALE 1.5f
#define MOD_MAKER_ITEM_JUMP_HEIGHTS 1.5f // Of his own height

// A shot's numbers, as makerkit keeps them (its record's): its speed (units a frame), its damage and its reach (how
// far it flies, or round Link a swing's go)
#define MOD_MAKER_ITEM_SPEED_MIN 4
#define MOD_MAKER_ITEM_SPEED_MAX 60
#define MOD_MAKER_ITEM_DAMAGE_MAX 16
#define MOD_MAKER_ITEM_REACH_MIN 40
#define MOD_MAKER_ITEM_REACH_MAX 2000
#define MOD_MAKER_ITEM_SHOTS_OUT 3 // Shot actors of the maker's out at once, at most (a press past them: refused)

// Where its icon is (ModMakerItemRec's `iconKind`)
#define MOD_MAKER_ITEM_ICON_STANDIN 0 // Its line's own stand-in
#define MOD_MAKER_ITEM_ICON_BLOB 1    // ICON_ITEM_TEX_SIZE bytes (32x32 RGBA32) of the blob table, at `icon`
#define MOD_MAKER_ITEM_ICON_GAME 2    // The game's own icon of item `gameIcon`, one of its C button items (to
                                      // ITEM_MASK_GIANT: icon_item_static's, as the interface loads them)
#define MOD_MAKER_ITEM_ICON_FILLED 3  // ICON_ITEM_TEX_SIZE bytes of the ROM at `icon` (a file's vromStart and a place in
                                      // it), another game's icon the player's own ROM fills in; its line's stand-in
                                      // while they're all 0

#define MOD_MAKER_ITEM_NAME_MAX 23 // Its pause menu name's characters (' ' to '~', the message font's)
#define MOD_MAKER_ITEM_NAME_WIDTH 128 // ... drawn this wide at most (the name panel's)

// Its record, a row of the maker's MOD_MAKER_TABLE_ITEMS: slot n's is record n (written by makerkit's items part,
// its size checked against maker/out/runtime.json's)
typedef struct ModMakerItemRec {
    /* 0x00 */ u8 use;        // MOD_MAKER_ITEM_USE_*
    /* 0x01 */ u8 iconKind;   // MOD_MAKER_ITEM_ICON_*
    /* 0x02 */ u8 gameIcon;   // _ICON_GAME: the game's item whose icon it has
    /* 0x03 */ u8 consumed;   // Taken back from Link once it's used (ModItem_Take: off its C buttons too)
    /* 0x04 */ u32 icon;      // _ICON_BLOB: its offset in the blob table
    /* 0x08 */ u16 nameText;  // Its name, a project message (0: none): for the other parts' talks and shops
    /* 0x0A */ u16 aboutText; // What it is, a project message (0: none): its box as it's held up, given
    /* 0x0C */ s16 amount;    // _HEAL, _MAGIC, _RUPEES: how much
    /* 0x0E */ u8 pad[2];
    /* 0x10 */ ModMakerFlag flag; // _FLAG: the flag it sets
    /* 0x14 */ char name[MOD_MAKER_ITEM_NAME_MAX + 1]; // Its pause menu name, ended by a 0
    /* 0x2C */ u8 fight;      // Its fight rule (MOD_FIGHT_*: MOD_FIGHT_DEFAULT, its use's own, allowed)
    /* 0x2D */ u8 power;      // _MASK: MOD_MAKER_ITEM_POWER_*
    /* 0x2E */ u8 speed;      // _SHOT, _FIRE: units a frame (MOD_MAKER_ITEM_SPEED_MIN to _MAX)
    /* 0x2F */ u8 pad2F;
    /* 0x30 */ u8 color[3];   // _SHOT, _FIRE, _SWING: its streaks' colour
    /* 0x33 */ u8 pad33;
    /* 0x34 */ s16 reach;     // _SHOT, _FIRE: how far it flies; _SWING: how far round Link
    /* 0x36 */ u8 element;    // What its blows are made of (MOD_MAKER_ITEM_ELEMENT_*)
    /* 0x37 */ u8 cost;       // Magic each use takes (0: none); refused without as much
    /* 0x38 */ s16 model;     // Drawn as a shot flies (or a throw, or the hammer of a smash): its MOD_MAKER_TABLE_MODELS
                              // record's index plus one (0: none, a streak)
    /* 0x3A */ u8 seconds;    // _GUARD: how long
    /* 0x3B */ u8 reserved;
    /* 0x3C */ s16 size;      // How big the model's drawn, over its own size (0x100: 1)
    /* 0x3E */ s16 turn[3];   // How it's turned as it flies or is held (x, y, z): its length along the way, its head up
    /* 0x44 */ s16 shift[3];  // And moved first, tenths of a unit: its middle (a hammer's, its handle's end) to the spot
    /* 0x4A */ s16 reserved2;
} ModMakerItemRec; // size = 0x4C

// The pouch item of slot `slot` (0 to MOD_MAKER_ITEM_SLOTS - 1)
#define ModMakerItem_Id(slot) (ITEM_MOD_MAKER_0 + (slot))

// The item registry's look of a maker item (sLooks): its icon or name, as its record says (false: its stand-in)
s32 ModMakerItem_Look(u8 item, s32 what, void* dest);
// The ability registry's asked line of a maker item (sAsks, ModAbilityAsk): its use's flags and its record's fight
// rule (false, no record: its line's columns, the stand-in's, which do nothing)
s32 ModMakerItem_Ability(u8 kind, u8 id, struct ModAbility* line);
// The module's row: a mask's power every frame it's worn, before Player reads his input (and the mask taken off when
// it's no longer his to wear: given away, another mask on his face, another form)
void ModMakerItem_FrameInput(struct PlayState* play, struct Player* player, void* input);
// Each slot's two functions of its line in mod_items.def (MOD_MAKER_ITEM_SLOT_FNS, z_mod_maker_item.c): its C button
// pressed (the item registry's, z_mod_item.c: with Link free enough, true when it was used) and whether its mask is worn
// (its line's isOn: its C button turns it off, past the fight's rules)
#define MOD_MAKER_ITEM_SLOT_DECLS(n)                                                    \
    s32 ModMakerItem_UseMaker##n(struct PlayState* play, struct Player* player, s32 btn); \
    s32 ModMakerItem_IsOnMaker##n(void);
MOD_MAKER_ITEM_SLOT_DECLS(0)
MOD_MAKER_ITEM_SLOT_DECLS(1)
MOD_MAKER_ITEM_SLOT_DECLS(2)
MOD_MAKER_ITEM_SLOT_DECLS(3)
MOD_MAKER_ITEM_SLOT_DECLS(4)
MOD_MAKER_ITEM_SLOT_DECLS(5)
MOD_MAKER_ITEM_SLOT_DECLS(6)
MOD_MAKER_ITEM_SLOT_DECLS(7)
MOD_MAKER_ITEM_SLOT_DECLS(8)
MOD_MAKER_ITEM_SLOT_DECLS(9)
MOD_MAKER_ITEM_SLOT_DECLS(10)
MOD_MAKER_ITEM_SLOT_DECLS(11)
MOD_MAKER_ITEM_SLOT_DECLS(12)
MOD_MAKER_ITEM_SLOT_DECLS(13)
MOD_MAKER_ITEM_SLOT_DECLS(14)
MOD_MAKER_ITEM_SLOT_DECLS(15)
MOD_MAKER_ITEM_SLOT_DECLS(16)
MOD_MAKER_ITEM_SLOT_DECLS(17)
MOD_MAKER_ITEM_SLOT_DECLS(18)
MOD_MAKER_ITEM_SLOT_DECLS(19)
MOD_MAKER_ITEM_SLOT_DECLS(20)
MOD_MAKER_ITEM_SLOT_DECLS(21)
MOD_MAKER_ITEM_SLOT_DECLS(22)
MOD_MAKER_ITEM_SLOT_DECLS(23)
MOD_MAKER_ITEM_SLOT_DECLS(24)
MOD_MAKER_ITEM_SLOT_DECLS(25)
MOD_MAKER_ITEM_SLOT_DECLS(26)
MOD_MAKER_ITEM_SLOT_DECLS(27)
MOD_MAKER_ITEM_SLOT_DECLS(28)
MOD_MAKER_ITEM_SLOT_DECLS(29)

#endif
