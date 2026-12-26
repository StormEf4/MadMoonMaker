#ifndef MOD_BLADE_H
#define MOD_BLADE_H

#include "ultra64.h"
#include "z64math.h"
#include "mod_wear.h"

struct Actor;
struct GraphicsContext;
struct PlayState;
struct Player;

/**
 * Mod: the blade registry, the blades Link can swing on B (z_mod_blade.c). Each is a line of src/mod_blades.def, by
 * its id (MOD_BLADE_*): the game's item it is (or the mod's icon and name), who owns it, what it does in his hand (its
 * damage, reach, whether the Razor Sword under it dulls, its hit source), its look (a wear, mod_wears.def), what a
 * stomp does to it, its effects' actor, and its fight rule (MOD_ABILITY_BLADE, the ability registry's line made from
 * it). Start one with tools/kit.py new-blade.
 *
 * The save keeps the game's own sword on B; the chosen blade (modSave.blade) is put on it at one read,
 * Inventory_GetBtnBItem (ModBlade_BItem): human Link with a sword on B and a two-handed blade chosen swings the Great
 * Fairy's Sword's moves from B; a one-handed blade keeps his own sword's moves, and its look is drawn over his fist
 * (its wear, asked by the row's drawLink). Everything downstream (Player's item action, his reach, a blow's damage
 * and source) reads what's in his hand (ModBlade_InHand), so a choice in the pause menu takes effect at once.
 *
 * The blade slot: the pause menu's Great Fairy's Sword slot (SLOT_SWORD_GREAT_FAIRY), once Link owns an offered blade
 * besides his own sword. A turns it to the next blade he owns and chooses it (the decide sound, the B icon changed),
 * a blade the fight refuses skipped; the C buttons refuse (the error sound): the Great Fairy's Sword is a B blade now,
 * never a C item. A mod blade's cursorItem and namedItem are MOD_BLADE_PAUSE_ID(line), past every item id: only the
 * slot's own code and ModBlade_LoadName read them.
 *
 * Kept in the save: the choice, the blades owned (the bits of the MOD_BLADE_OWNED_BIT lines) and the blades flat (a
 * stomp's, until an owl statue or a gossip stone mends it: MOD_ACTOR_MENDS_BLADES), all through the Song of Time.
 * His own sword's flat bit is the sword that was stomped's (bladeFlatSword): a new sword is whole, and of his own
 * swords only the Gilded Sword flattens (a Kokiri or Razor Sword, after a theft, is unharmed). A flat blade that isn't
 * his any more (stolen, taken) loses its flat bit: bought back, it's whole.
 *
 * Mending: a blow of a flat blade in his hand on a mender (MOD_ACTOR_MENDS_BLADES) makes it whole, with a chime
 * (NA_SE_MOD_BLADE_MEND) and a grey puff at the mender, counted (gModBlade.mends). A mender's collider is AC_HARD, so
 * the game's damage pass (and the onHit point) never sees the blow: frameInput reads it from Player's own sword quads
 * as the frame's collision pass left them (AT_HIT, and the actor it hit), before his update clears them.
 */

// A blade's id: its line's place in src/mod_blades.def
typedef enum ModBladeId {
#define MOD_BLADE(blade, item, owned, flags, look, flat, size, reach, dmg, dmgStrong, dmgFlat, src, fx, fxFlat,   \
                  awakensTo, fight, can, icon, name)                                                              \
    blade,
#include "mod_blades.def"
#undef MOD_BLADE
    MOD_BLADE_COUNT
} ModBladeId;
#define MOD_BLADE_NONE (-1) // No blade (nothing in his hand)
#define MOD_BLADE_MAX 16    // Lines at most (a bit each of modSave.bladeOwned and bladeFlat)

// A line's item besides the game's: Link's own sword as equipped
#define MOD_BLADE_ITEM_OWN 0xFE
// The item whose slot is the blade slot (SLOT_SWORD_GREAT_FAIRY): a B blade now, never on a C button (the save area's
// version 3 takes it off them)
#define MOD_BLADE_SLOT_ITEM ITEM_SWORD_GREAT_FAIRY
// A line's owned
#define MOD_BLADE_OWNED_GAME 0 // The game's own: his sword equipped, the Great Fairy's Sword's slot, the Fierce Deity's
#define MOD_BLADE_OWNED_BIT 1  // Its bit of modSave.bladeOwned (ModBlade_Give)
// A line's flags
#define MOD_BLADE_CHOOSE (1 << 0)     // Offered in the blade slot
#define MOD_BLADE_TWO_HANDED (1 << 1) // B swings it with the Great Fairy's Sword's two-handed moves
#define MOD_BLADE_NO_DULL (1 << 2)    // The Razor Sword under it never dulls
#define MOD_BLADE_FLATTENS (1 << 3)   // A stomp flattens it
#define MOD_BLADE_REFUSES (1 << 4)    // A stomp is refused (it has a will)
#define MOD_BLADE_AWAKENS (1 << 5)    // A stomp awakens it into its awakensTo
#define MOD_BLADE_FORM_FD (1 << 6)    // The Fierce Deity's own: in hand only in his form, never offered
#define MOD_BLADE_TAKES_SPIN (1 << 7) // Its effects' actor (ModBlade_FxOf) takes a full charged spin over: B claimed
                                      // and Link held (MOD_HOLD_ANIMATION, by the actor) in the frame B is let go of,
                                      // its charge at its cap (ModBlade_SpinFull), before Player sees it; only while
                                      // the actor said it would this frame (gModBlade.spinReady: it asks its fight rule
                                      // and whether there's anything to take it over for; frozen in a time stop, it
                                      // never does) and time isn't stopped. The actor hands Link on (ModHold_Pass) or
                                      // lets him go (ModHold_End) the update after, and in its Destroy

// A mod blade's cursorItem and namedItem in the pause menu: past every item id, below PAUSE_ITEM_NONE (999)
#define MOD_BLADE_PAUSE_ID(b) (0x100 + (b))
#define MOD_BLADE_IS_PAUSE_ID(id) (((id) >= 0x100) && ((id) < 0x100 + MOD_BLADE_COUNT))

// ModBlade_Stomp's answers
#define MOD_BLADE_STOMP_UNHARMED 0  // Nothing happens to it
#define MOD_BLADE_STOMP_FLATTENED 1 // Flat now
#define MOD_BLADE_STOMP_ALREADY 2   // It was flat already
#define MOD_BLADE_STOMP_AWAKENED 3  // It woke into its awakensTo (ModBlade_Replace)
#define MOD_BLADE_STOMP_REFUSED (-1) // It refused (the katana)

// A line, as the registry keeps it
typedef struct ModBlade {
    u8 item;       // ItemId, MOD_BLADE_ITEM_OWN or ITEM_NONE
    u8 owned;      // MOD_BLADE_OWNED_*
    u8 flags;      // MOD_BLADE_*
    s8 look;       // MOD_WEAR_* or MOD_WEAR_NONE
    s8 flat;
    s8 dmg;
    s8 dmgStrong;
    s8 dmgFlat;
    u8 src;        // ModBossSource
    s8 awakensTo;  // MOD_BLADE_* or MOD_BLADE_NONE
    s16 fx;        // ActorId, or 0: its effects' actor while it's whole (ModBlade_FxOf)
    s16 fxFlat;    // ActorId, or 0: its effects' actor while it's flat
    u16 size;      // Thousandths
    u16 reach;     // 0: the game's
    const void* icon;
    const void* name;
} ModBlade;

// The struck notes: a blow of Link's blade on an actor whose trait wants it read, noted by the registry's onHit as
// the frame's collision pass applies it (CollisionCheck_ApplyDamage, before the actors update), so an actor that
// updates later that frame reads what it struck without touching it (a pot is gone by its own update). Read with
// the swing kit's ModBladeSwing_Struck (src/kit/mod_blade_swing.inc.c): only the frame's own notes, none of another
#define MOD_BLADE_STRUCK_MAX 4    // Actors noted in one frame (a spin through grass: the rest unnoted)
#define MOD_BLADE_STRUCK_BREAKS 1 // Its kind: MOD_ACTOR_BREAKABLE, the blow breaks it (the gold leaf's sparkles)

typedef struct ModBladeStruck {
    /* 0x0 */ struct Actor* actor; // Only compared, never followed: it can be gone
    /* 0x4 */ Vec3s pos;           // Its world.pos at the blow
    /* 0xA */ s16 id;              // Its actor id
    /* 0xC */ u8 kind;             // MOD_BLADE_STRUCK_*: the trait it was noted for
    /* 0xD */ s8 blade;            // The line in Link's hand that struck it (ModBlade_InHand)
} ModBladeStruck; // size = 0x10

// What the registry keeps in RAM
typedef struct ModBladeState {
    u16 refused;       // The lines the fight refuses this frame, a bit each (ModBoss_Allows, asked in frameInput)
    s8 inHand;         // The line in Link's hand at his last draw (MOD_BLADE_NONE)
    s8 shownB;         // The line whose icon B shows (MOD_BLADE_OWN: the game's own)
    u16 swings;        // Swings begun, counted (post)
    u8 swinging;       // A swing was under way at the last post (Player's meleeWeaponState)
    u8 charging;       // A spin was charging at the last frameInput
    u8 spinTaken;      // A charged spin was taken over this frame (its fx actor reads it)
    s8 stomped;        // The blade note: the line a stomp last did something to (ModBlade_TakeStomped), or NONE
    s8 stompAnswer;    // The last stomp's answer (MOD_BLADE_STOMP_*), never cleared (the play test's)
    s8 laid;           // The line laid on a blade rest (ModBlade_Lay), or NONE: not in his hand in laidForm
    struct Actor* fx;  // The effect actor kept while its line's in hand (scene): of ModBlade_FxOf's id, its params
                       // the line (another actor of its id, a bubble it blew, is never it)
    u16 stomps;        // Stomps on a line (ModBlade_Stomp), counted, never taken or cleared (the play test's)
    s8 laidForm;       // The form Link laid it in (PLAYER_FORM_*)
    u8 numStruck;      // The struck notes in struck[] (of the frame struckFrame), none at a scene's start
    u32 struckFrame;   // The gameplayFrames the notes are of
    ModBladeStruck struck[MOD_BLADE_STRUCK_MAX];
    u16 mends;         // Flat blades mended (a blow on a MOD_ACTOR_MENDS_BLADES actor), counted, never cleared
    u8 spinReady;      // The line's effects' actor would take a full charged spin over this frame (a TAKES_SPIN
                       // line's: said each of its updates, before Player's; read and cleared each frameInput)
} ModBladeState;

extern ModBladeState gModBlade;

// A line (NULL past the last)
const ModBlade* ModBlade_Line(s32 blade);
// Whether Link owns it (the game's lines as the game has them, the others their bit; every CHOOSE line while the
// developer kit's All blades is on), and whether the save says he does, the tool aside (what a story that gives a
// blade asks: a boss's reward)
s32 ModBlade_Owned(s32 blade);
s32 ModBlade_OwnedSaved(s32 blade);
// Gives it (its bit; a game line refuses: the game gives those), takes it (back to his own sword if it was chosen),
// and moves ownership and choice from one to another (the Master Sword awakened)
void ModBlade_Give(s32 blade);
void ModBlade_Take(s32 blade);
void ModBlade_Replace(s32 from, s32 to);
// The blade chosen (modSave.blade; his own when it's not owned, not offered or out of range), and the one he swings
// (the chosen, or his own while the fight refuses it)
s32 ModBlade_Chosen(void);
s32 ModBlade_Effective(void);
// Chooses it (false if it isn't offered: not CHOOSE, not owned, or refused by the fight), the B icon reloaded. The
// slot's A, the next one offered chosen (ModBlade_ChooseNext: MOD_BLADE_NONE when none is but the one chosen), is the
// pause menu's overlay kit's, src/kit/mod_pause_slots.inc.c
s32 ModBlade_Choose(struct PlayState* play, s32 blade);
// Whether it's flat; made flat or whole (an owl statue or a gossip stone mends it: phase 3)
s32 ModBlade_Flat(s32 blade);
void ModBlade_SetFlat(s32 blade, s32 flat);
// Whether any blade Link owns is flat (a table asks it: MODCOND_BLADE_FLAT with MODCOND_BLADE_ANY, mod_boss_spawn.h)
s32 ModBlade_AnyFlat(void);
// A stomp on it (MOD_BLADE_STOMP_*): flattened, awakened, refused or unharmed by its line. It keeps the blade note
// (the line and its answer, for ModBlade_TakeStomped), counts the stomp (gModBlade.stomps) and keeps its answer
// (gModBlade.stompAnswer): the play test's, never taken. Nothing for a line that isn't one (UNHARMED, no note)
s32 ModBlade_Stomp(struct PlayState* play, s32 blade);
// The blade note, taken once: the line a stomp last did something to (MOD_BLADE_NONE when there's none) and, in
// `answer` (NULL: not wanted), its answer (MOD_BLADE_STOMP_*; UNHARMED with no note). Its one taker is the sword
// master in his school, the stomps of the body mask quest's lesson, the AWAKENED one too (his double take and bow).
// A scene's start forgets it, so a stomp elsewhere never reaches him
s32 ModBlade_TakeStomped(s32* answer);
// The line B swings in Link's form now, drawn or sheathed (the player Link only): the Fierce Deity's own in his form,
// the one he swings as himself (ModBlade_Effective) while B has a sword of his own (none after a theft) and he isn't
// jinxed, MOD_BLADE_NONE in any other form. What a blade rest lays down
s32 ModBlade_OnB(struct Player* player);
// The line in Link's hand now (the player Link only), or MOD_BLADE_NONE: none for the line laid on a blade rest
// while he's in the form he laid it in (its look, its effects' actor and its damage go with it), what his form holds
// in another
s32 ModBlade_InHand(struct Player* player);
// Which of his own swords is his (the game's sword on the save's B equipment): 0 none (stolen), 1 the Kokiri Sword, 2
// the Razor Sword, 3 the Gilded Sword. What a body draws for MOD_BLADE_OWN (the body-items kit's three looks, in this
// order): no file but the registry's names the game's swords
s32 ModBlade_OwnSword(void);
// The laid blade (RAM, the registry's): ModBlade_Lay(blade, form) lays `blade` down as Link is in `form`
// (PLAYER_FORM_*: player->transformation), out of his hand in that form until ModBlade_Unlay() (a line that isn't one
// lays nothing). One at a time, set only through these two (by the blade rest, its one user) and forgotten at a
// scene's start: the blade never leaves the registry, owned and chosen throughout, its icon still on B
void ModBlade_Lay(s32 blade, s32 form);
void ModBlade_Unlay(void);
// The charge a charged spin has at its cap, as Player steps it (Player_Action_30's Math_StepToF: 1.0 with the Great
// Spin Attack, 0.5 without): 0.85 with it (the game's own big spin asks 0.85), 0.45 without. What a spin taken over
// (MOD_BLADE_TAKES_SPIN) asks, and what its actor reads as "full"
f32 ModBlade_SpinFull(void);
// Its effects' actor now (an ActorId; 0: none, or MOD_BLADE_NONE): its fxFlat while it's flat (ModBlade_Flat), its fx
// while it's whole. The registry keeps it alive while the line's in Link's hand (ModBlade_InHand: drawn, not sheathed),
// spawned with params = the line (MOD_SPAWN_ALL_ROOMS), one at a time (gModBlade.fx); the actor ends itself the frame
// gModBlade.inHand isn't its line or this isn't its id any more (a blade_fx actor's template does both)
s16 ModBlade_FxOf(s32 blade);
// Drawn at the current matrix on something else (the second boss's planted katana): its look, asked (false until it's
// in)
s32 ModBlade_DrawHere(struct PlayState* play, struct Actor* holder, s32 blade);
// How `blade` lies on something (a blade rest): a wear to draw there with ModWear_DrawHere (its flat look while it's
// flat, its look, or a stand-in's), or MOD_WEAR_NONE and the game's
// get-item model in `objectId` and `drawId` (GetItem_Draw, its object at segment 6: his own sword's as equipped, the
// Great Fairy's Sword's, and for a look of a piece this ROM hasn't (ModWear_Absent: the Master Sword's, awakened or
// not) his own sword's). Nothing (MOD_WEAR_NONE, OBJECT_INVALID, GID_NONE) for a line that isn't one. The game's
// swords' ids stay here: the rest never names them
s32 ModBlade_LaidLook(s32 blade, s16* objectId, s16* drawId);

// The game's reads (the patch's lines): B's item (Inventory_GetBtnBItem: the Great Fairy's Sword for a two-handed
// blade chosen; none at all where a blade in his hands is refused, MOD_POWER_BLADE: Mario's standing rules); a blow's
// damage (`strong`: a jump attack's or a spin's), reach and dulling, the blade in his hand's or the game's; the hit
// source of a blow of his (ModHit_Source)
u8 ModBlade_BItem(struct PlayState* play, u8 item);
// Whether `item` is a blade's (one of his own swords, or a line's item: the Great Fairy's Sword), for a rule that
// asks of any blade (MOD_POWER_BLADE: ModBoss_ItemBlocked) without naming the game's swords
s32 ModBlade_IsBlade(u8 item);
s32 ModBlade_Damage(struct Player* player, s32 strong, s32 damage);
f32 ModBlade_Reach(struct Player* player, f32 reach);
s32 ModBlade_Dulls(struct Player* player);
s32 ModBlade_Source(struct Player* player);
// The interface's B icon (Interface_LoadItemIconImpl: B only, the chosen blade's; false otherwise, the game loads its
// own)
s32 ModBlade_LoadIcon(u8 btn, void* dest);
// Whether B's icon shows a flat blade (Interface_DrawItemIconTexture draws it squashed): the line B swings in Link's
// form (ModBlade_OnB) flat
s32 ModBlade_BFlat(struct Player* player);
// The pause menu's own code is its overlay kit's, src/kit/mod_pause_slots.inc.c (included by z_kaleido_item.c and
// z_kaleido_scope_NES.c): the name (ModBlade_LoadName, Kaleido_LoadItemNameStatic: a MOD_BLADE_PAUSE_ID's; false
// otherwise) and the blade slot (z_kaleido_item.c): whether it's shown (ModBlade_SlotShown: an offered blade owned
// besides his own), whether the chosen one is flat (_SlotFlat: its icon drawn squashed) or refused by the fight
// (_SlotRefused: its icon and name grey, B swings his own), its icon this frame (_SlotIcon: NULL, none this frame), and
// its cursorItem (_SlotCursorItem: the game's item, or a MOD_BLADE_PAUSE_ID). The item the slot stands for, which the
// kit asks here: his own sword's, the game's line's, or ITEM_NONE for a mod blade
u8 ModBlade_SlotItem(s32 blade);

// Its row (z_mod_hooks.c)
void ModBlade_OnSceneStart(struct PlayState* play);
void ModBlade_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModBlade_FrameWorld(struct PlayState* play, struct Player* player);
void ModBlade_Post(struct PlayState* play, struct Player* player);
f32 ModBlade_OnHit(struct PlayState* play, struct Actor* actor, struct Actor* by, s32 atFlags, u32 dmgFlags,
                   f32 damage);
void ModBlade_DrawLink(struct PlayState* play, struct Player* player);
// A new file of the mod's (the story's onNewFile): his own sword the Gilded Sword
void ModBlade_OnNewFile(void);

#endif
