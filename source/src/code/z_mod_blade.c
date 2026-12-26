/*
 * File: z_mod_blade.c
 * Description: Mod: the blade registry, the blades Link can swing on B, chosen in the pause menu's blade slot (see
 * mod_blade.h)
 *
 * A registry (src/mod_blades.def, its lines in the code segment) and its row in the lifecycle dispatcher (sModules,
 * z_mod_hooks.c): the fight's rules asked, the B icon kept and the chosen blade's look kept streamed before Player
 * reads his input (frameInput, in stopped time too), and a charged spin a blade takes over taken there; its effects'
 * actor kept while it's in his hand (frameWorld); a swing counted (post); a blow of his blade on a breakable noted
 * (onHit), and a flat blade's on a mender mended (frameInput, from his sword's own hit: a mender is AC_HARD); the
 * blade in his hand asked as he's drawn (drawLink: the wear kit draws it). The game's reads (Player's
 * damage, reach and dulling, B's item and icon, the pause menu's slot and name) are its queries, the patch's lines.
 *
 * The only file of the mod's that tells the game's swords apart (tools/check_blades.py): everything else asks what's in
 * Link's hand here (ModBlade_InHand) or its line.
 */

#include "global.h"
#include "sys_cmpdma.h"
#include "mod_blade.h"
#include "mod_body_item.h"
#include "mod_wear.h"
#include "mod_ability.h"
#include "mod_actor.h"
#include "mod_boss.h"
#include "mod_dev.h"
#include "mod_hold.h"
#include "mod_input.h"
#include "mod_item.h"

// The mod blades' icons and names: in the ROM file mod_item_static only (tools/gen_item_textures.py's BLADES), their
// addresses all the registry needs (ModItem_StaticRom)
#define MOD_BLADE_TEXTURE_NAMES
#include "mod_item_textures.inc.c"
#undef MOD_BLADE_TEXTURE_NAMES

ModBladeState gModBlade;

// clang-format off
static const ModBlade sBlades[] = {
#define MOD_BLADE(blade, item, owned, flags, look, flat, size, reach, dmg, dmgStrong, dmgFlat, src, fx, fxFlat,   \
                  awakensTo, fight, can, icon, name)                                                              \
    { item, owned, flags, look, flat, dmg, dmgStrong, dmgFlat, src, awakensTo, fx, fxFlat, size, reach, icon, name },
#include "mod_blades.def"
#undef MOD_BLADE
};
// clang-format on

// A bit each of modSave.bladeOwned and bladeFlat (IDO names the assert by its line: never one of sfx.h's, 63 to 69)
static_assert(MOD_BLADE_COUNT <= MOD_BLADE_MAX, "mod_blades.def has more lines than MOD_BLADE_MAX");

#define MODSAVE (gSaveContext.save.saveInfo.modSave)
#define OWN_SWORD() GET_CUR_EQUIP_VALUE(EQUIP_TYPE_SWORD)
// One of his own swords (the item B keeps)
#define IS_OWN_SWORD(item) (((item) >= ITEM_SWORD_KOKIRI) && ((item) <= ITEM_SWORD_GILDED))

const ModBlade* ModBlade_Line(s32 blade) {
    return ((blade >= 0) && (blade < MOD_BLADE_COUNT)) ? &sBlades[blade] : NULL;
}

s32 ModBlade_OwnSword(void) {
    s32 sword = OWN_SWORD();

    return ((sword >= EQUIP_VALUE_SWORD_KOKIRI) && (sword <= EQUIP_VALUE_SWORD_GILDED)) ? sword : 0;
}

s32 ModBlade_Owned(s32 blade) {
    const ModBlade* line = ModBlade_Line(blade);

    // The developer kit's All blades: every blade the slot offers (nothing saved changes)
    if ((line != NULL) && (line->flags & MOD_BLADE_CHOOSE) && ModDev_On(MOD_DEV_ALL_BLADES)) {
        return true;
    }
    return ModBlade_OwnedSaved(blade);
}

s32 ModBlade_OwnedSaved(s32 blade) {
    const ModBlade* line = ModBlade_Line(blade);

    if (line == NULL) {
        return false;
    }
    if (line->owned == MOD_BLADE_OWNED_BIT) {
        return (MODSAVE.bladeOwned >> blade) & 1;
    }
    if (line->item == MOD_BLADE_ITEM_OWN) {
        return OWN_SWORD() != EQUIP_VALUE_SWORD_NONE;
    }
    if (line->item == ITEM_SWORD_DEITY) {
        return INV_CONTENT(ITEM_MASK_FIERCE_DEITY) == ITEM_MASK_FIERCE_DEITY;
    }
    return INV_CONTENT(line->item) == line->item;
}

void ModBlade_Give(s32 blade) {
    const ModBlade* line = ModBlade_Line(blade);

    // The game's own lines are the game's to give
    if ((line != NULL) && (line->owned == MOD_BLADE_OWNED_BIT)) {
        MODSAVE.bladeOwned |= 1 << blade;
    }
}

void ModBlade_Take(s32 blade) {
    const ModBlade* line = ModBlade_Line(blade);

    if ((line != NULL) && (line->owned == MOD_BLADE_OWNED_BIT)) {
        MODSAVE.bladeOwned &= ~(1 << blade);
        if (MODSAVE.blade == blade) {
            MODSAVE.blade = MOD_BLADE_OWN;
        }
    }
}

void ModBlade_Replace(s32 from, s32 to) {
    if ((ModBlade_Line(from) == NULL) || (ModBlade_Line(to) == NULL)) {
        return;
    }
    if ((MODSAVE.bladeOwned >> from) & 1) {
        ModBlade_Give(to);
    }
    if (MODSAVE.blade == from) {
        MODSAVE.blade = to;
    }
    ModBlade_Take(from);
    MODSAVE.bladeFlat &= ~(1 << from);
}

s32 ModBlade_Chosen(void) {
    s32 blade = MODSAVE.blade;

    if ((blade >= MOD_BLADE_COUNT) || !(sBlades[blade].flags & MOD_BLADE_CHOOSE) || !ModBlade_Owned(blade)) {
        return MOD_BLADE_OWN;
    }
    return blade;
}

s32 ModBlade_Effective(void) {
    s32 blade = ModBlade_Chosen();

    return ((gModBlade.refused >> blade) & 1) ? MOD_BLADE_OWN : blade;
}

// Whether the slot offers it now: a line it offers, owned, its fight rule allowing it
static s32 ModBlade_Offered(s32 blade) {
    return (sBlades[blade].flags & MOD_BLADE_CHOOSE) && ModBlade_Owned(blade) && !((gModBlade.refused >> blade) & 1);
}

// B's icon loaded again (human Link with a sword of his own on B: the one chosen's)
static void ModBlade_ReloadB(PlayState* play) {
    if ((GET_PLAYER_FORM == PLAYER_FORM_HUMAN) && IS_OWN_SWORD(BUTTON_ITEM_EQUIP(0, EQUIP_SLOT_B))) {
        Interface_LoadItemIconImpl(play, EQUIP_SLOT_B);
    }
}

s32 ModBlade_Choose(PlayState* play, s32 blade) {
    if ((ModBlade_Line(blade) == NULL) || !ModBlade_Offered(blade)) {
        return false;
    }
    MODSAVE.blade = blade;
    ModBlade_ReloadB(play);
    return true;
}

// The slot's A (ModBlade_ChooseNext) is the pause menu's overlay kit's, src/kit/mod_pause_slots.inc.c, through
// ModBlade_Choose

s32 ModBlade_Flat(s32 blade) {
    if ((ModBlade_Line(blade) == NULL) || !((MODSAVE.bladeFlat >> blade) & 1)) {
        return false;
    }
    // His own sword's: the sword that was stomped's
    return (sBlades[blade].item != MOD_BLADE_ITEM_OWN) || (MODSAVE.bladeFlatSword == OWN_SWORD());
}

s32 ModBlade_AnyFlat(void) {
    s32 blade;

    for (blade = 0; blade < MOD_BLADE_COUNT; blade++) {
        if (ModBlade_Flat(blade) && ModBlade_Owned(blade)) {
            return true;
        }
    }
    return false;
}

void ModBlade_SetFlat(s32 blade, s32 flat) {
    if (ModBlade_Line(blade) == NULL) {
        return;
    }
    if (flat) {
        MODSAVE.bladeFlat |= 1 << blade;
        if (sBlades[blade].item == MOD_BLADE_ITEM_OWN) {
            MODSAVE.bladeFlatSword = OWN_SWORD();
        }
    } else {
        MODSAVE.bladeFlat &= ~(1 << blade);
    }
}

s32 ModBlade_Stomp(PlayState* play, s32 blade) {
    const ModBlade* line = ModBlade_Line(blade);
    s32 result = MOD_BLADE_STOMP_UNHARMED;

    if (line == NULL) {
        return result;
    }
    if (line->flags & MOD_BLADE_REFUSES) {
        result = MOD_BLADE_STOMP_REFUSED;
    } else if ((line->flags & MOD_BLADE_AWAKENS) && (ModBlade_Line(line->awakensTo) != NULL)) {
        ModBlade_Replace(blade, line->awakensTo);
        result = MOD_BLADE_STOMP_AWAKENED;
    } else if ((line->flags & MOD_BLADE_FLATTENS) &&
               ((line->item != MOD_BLADE_ITEM_OWN) || (OWN_SWORD() == EQUIP_VALUE_SWORD_GILDED))) {
        // (Of his own swords only the Gilded Sword: a Kokiri or Razor Sword, after a theft, is unharmed)
        result = ModBlade_Flat(blade) ? MOD_BLADE_STOMP_ALREADY : MOD_BLADE_STOMP_FLATTENED;
        ModBlade_SetFlat(blade, true);
    }
    // The blade note with its answer (the sword master takes it after a stomp), and the play test's count and answer
    gModBlade.stomped = blade;
    gModBlade.stompAnswer = result;
    gModBlade.stomps++;
    return result;
}

s32 ModBlade_TakeStomped(s32* answer) {
    s32 blade = gModBlade.stomped;

    if (answer != NULL) {
        *answer = (blade != MOD_BLADE_NONE) ? gModBlade.stompAnswer : MOD_BLADE_STOMP_UNHARMED;
    }
    gModBlade.stomped = MOD_BLADE_NONE;
    return blade;
}

// The line Player holds now, laid or not
static s32 ModBlade_Held(Player* player) {
    s32 melee;
    s32 blade;

    if (player->actor.id != ACTOR_PLAYER) {
        return MOD_BLADE_NONE;
    }
    melee = Player_GetMeleeWeaponHeld(player);
    if (player->transformation == PLAYER_FORM_FIERCE_DEITY) {
        return (melee == PLAYER_MELEEWEAPON_SWORD_TWO_HANDED) ? MOD_BLADE_FIERCE_DEITY : MOD_BLADE_NONE;
    }
    if (player->transformation != PLAYER_FORM_HUMAN) {
        return MOD_BLADE_NONE;
    }
    blade = ModBlade_Effective();
    if ((melee >= PLAYER_MELEEWEAPON_SWORD_KOKIRI) && (melee <= PLAYER_MELEEWEAPON_SWORD_GILDED)) {
        // A one-handed blade chosen is over his own sword
        return (sBlades[blade].flags & MOD_BLADE_TWO_HANDED) ? MOD_BLADE_OWN : blade;
    }
    if (melee == PLAYER_MELEEWEAPON_SWORD_TWO_HANDED) {
        return (sBlades[blade].flags & MOD_BLADE_TWO_HANDED) ? blade : MOD_BLADE_GREAT_FAIRY;
    }
    return MOD_BLADE_NONE;
}

s32 ModBlade_OnB(Player* player) {
    if ((player->actor.id != ACTOR_PLAYER) || (gSaveContext.jinxTimer != 0)) {
        return MOD_BLADE_NONE;
    }
    if (player->transformation == PLAYER_FORM_FIERCE_DEITY) {
        return MOD_BLADE_FIERCE_DEITY;
    }
    // (B with no sword of his own on it, Takkuri's theft: nothing, whatever's chosen)
    if ((player->transformation != PLAYER_FORM_HUMAN) || !IS_OWN_SWORD(BUTTON_ITEM_EQUIP(0, EQUIP_SLOT_B))) {
        return MOD_BLADE_NONE;
    }
    return ModBlade_Effective();
}

s32 ModBlade_InHand(Player* player) {
    s32 blade = ModBlade_Held(player);

    // The line laid on a rest is out of his hand in the form he laid it in (in another, his hand holds what it holds)
    if ((blade != MOD_BLADE_NONE) && (blade == gModBlade.laid) && (player->transformation == gModBlade.laidForm)) {
        return MOD_BLADE_NONE;
    }
    return blade;
}

void ModBlade_Lay(s32 blade, s32 form) {
    gModBlade.laid = (ModBlade_Line(blade) != NULL) ? blade : MOD_BLADE_NONE;
    gModBlade.laidForm = form;
}

void ModBlade_Unlay(void) {
    gModBlade.laid = MOD_BLADE_NONE;
}

s16 ModBlade_FxOf(s32 blade) {
    if (ModBlade_Line(blade) == NULL) {
        return 0;
    }
    return ModBlade_Flat(blade) ? sBlades[blade].fxFlat : sBlades[blade].fx;
}

// The effects' actor kept for `blade` now (ModBlade_FxOf's) alive: the one the registry spawned (gModBlade.fx), of that
// id, its params the line (an fx overlay's other actors of its id, a bubble it blew, never count). FrameWorld's spawn
// and the spin taken over ask the same
static s32 ModBlade_FxAlive(PlayState* play, s32 blade) {
    s16 fx = ModBlade_FxOf(blade);

    return (fx != 0) && ModActor_Alive(play, gModBlade.fx, fx) && (gModBlade.fx->params == blade);
}

// `blade`'s look now: flat or whole (MOD_WEAR_NONE: the game draws its own)
static s32 ModBlade_Look(s32 blade) {
    return ModBlade_Flat(blade) ? sBlades[blade].flat : sBlades[blade].look;
}

s32 ModBlade_DrawHere(PlayState* play, Actor* holder, s32 blade) {
    if ((ModBlade_Line(blade) == NULL) || (sBlades[blade].look == MOD_WEAR_NONE)) {
        return false;
    }
    return ModWear_DrawHere(play, holder, sBlades[blade].look, sBlades[blade].size * 0.001f);
}

s32 ModBlade_LaidLook(s32 blade, s16* objectId, s16* drawId) {
    // His own sword's get-item model by the one equipped (EQUIP_VALUE_SWORD_KOKIRI to _GILDED)
    static const s16 sOwnObjects[] = { OBJECT_GI_SWORD_1, OBJECT_GI_SWORD_2, OBJECT_GI_SWORD_3 };
    static const s8 sOwnDraws[] = { GID_SWORD_KOKIRI, GID_SWORD_RAZOR, GID_SWORD_GILDED };
    s32 sword = OWN_SWORD();

    *objectId = OBJECT_INVALID;
    *drawId = GID_NONE;
    if (ModBlade_Line(blade) == NULL) {
        return MOD_WEAR_NONE;
    }
    // A look of another game's piece this ROM hasn't (the Master Sword's, awakened or not) never streams: his own
    // sword's model in its place, as in his hand
    if ((ModBlade_Look(blade) != MOD_WEAR_NONE) && !ModWear_Absent(ModBlade_Look(blade))) {
        return ModBlade_Look(blade);
    }
    if (sBlades[blade].item == ITEM_SWORD_GREAT_FAIRY) {
        *objectId = OBJECT_GI_SWORD_4;
        *drawId = GID_SWORD_GREAT_FAIRY;
    } else {
        // His own sword, and a look whose piece is absent (his own sword's model is in his hand then too)
        if ((sword < EQUIP_VALUE_SWORD_KOKIRI) || (sword > EQUIP_VALUE_SWORD_GILDED)) {
            sword = EQUIP_VALUE_SWORD_KOKIRI;
        }
        *objectId = sOwnObjects[sword - EQUIP_VALUE_SWORD_KOKIRI];
        *drawId = sOwnDraws[sword - EQUIP_VALUE_SWORD_KOKIRI];
    }
    return MOD_WEAR_NONE;
}

u8 ModBlade_BItem(PlayState* play, u8 item) {
    // No blade in his hands where the body he is (its standing rules) or a fight refuses them: B empty, so no sword is
    // drawn, swung, charged or jumped with
    if (IS_OWN_SWORD(item) && (GET_PLAYER_FORM == PLAYER_FORM_HUMAN) &&
        !ModBoss_Allows(play, MOD_ABILITY_POWER, MOD_POWER_BLADE)) {
        return ITEM_NONE;
    }
    // The jinx keeps the game's B (its own message refuses his sword)
    if ((gSaveContext.jinxTimer != 0) || !IS_OWN_SWORD(item) || (GET_PLAYER_FORM != PLAYER_FORM_HUMAN)) {
        return item;
    }
    return (sBlades[ModBlade_Effective()].flags & MOD_BLADE_TWO_HANDED) ? ITEM_SWORD_GREAT_FAIRY : item;
}

s32 ModBlade_IsBlade(u8 item) {
    s32 blade;

    if (IS_OWN_SWORD(item)) {
        return true;
    }
    for (blade = 0; blade < MOD_BLADE_COUNT; blade++) {
        if ((item != ITEM_NONE) && (sBlades[blade].item == item)) {
            return true;
        }
    }
    return false;
}

s32 ModBlade_Damage(Player* player, s32 strong, s32 damage) {
    s32 blade = ModBlade_InHand(player);
    const ModBlade* line;
    s32 own;

    if (blade == MOD_BLADE_NONE) {
        return damage;
    }
    line = &sBlades[blade];
    own = ModBlade_Flat(blade) ? line->dmgFlat : strong ? line->dmgStrong : line->dmg;
    return (own != 0) ? own : damage;
}

f32 ModBlade_Reach(Player* player, f32 reach) {
    s32 blade = ModBlade_InHand(player);

    return ((blade == MOD_BLADE_NONE) || (sBlades[blade].reach == 0)) ? reach : (f32)sBlades[blade].reach;
}

s32 ModBlade_Dulls(Player* player) {
    s32 blade = ModBlade_InHand(player);

    return (blade == MOD_BLADE_NONE) || !(sBlades[blade].flags & MOD_BLADE_NO_DULL);
}

s32 ModBlade_Source(Player* player) {
    s32 blade = ModBlade_InHand(player);

    return (blade == MOD_BLADE_NONE) ? MOD_SRC_SWORD : sBlades[blade].src;
}

s32 ModBlade_LoadIcon(u8 btn, void* dest) {
    s32 blade = ModBlade_Effective();
    const ModBlade* line = &sBlades[blade];

    if (btn != EQUIP_SLOT_B) {
        return false;
    }
    if ((GET_PLAYER_FORM != PLAYER_FORM_HUMAN) || !IS_OWN_SWORD(BUTTON_ITEM_EQUIP(0, EQUIP_SLOT_B)) ||
        (line->item == MOD_BLADE_ITEM_OWN)) {
        gModBlade.shownB = MOD_BLADE_OWN;
        return false;
    }
    if (line->icon != NULL) {
        DmaMgr_RequestSync(dest, ModItem_StaticRom(line->icon), ICON_ITEM_TEX_SIZE);
    } else {
        CmpDma_LoadFile(SEGMENT_ROM_START(icon_item_static_yar), line->item, dest, ICON_ITEM_TEX_SIZE);
    }
    gModBlade.shownB = blade;
    return true;
}

// The pause menu's name (ModBlade_LoadName) is the pause menu's overlay kit's, src/kit/mod_pause_slots.inc.c

s32 ModBlade_BFlat(Player* player) {
    return ModBlade_Flat(ModBlade_OnB(player));
}

// The blade slot's own code (ModBlade_SlotShown, _SlotFlat, _SlotRefused, _SlotIcon, _SlotCursorItem) is the pause
// menu's overlay kit's, src/kit/mod_pause_slots.inc.c, through ModBlade_Line, _Owned, _Chosen, _Effective, _Flat and
// this, which names the game's swords (only the registry does)
u8 ModBlade_SlotItem(s32 blade) {
    if (sBlades[blade].item == MOD_BLADE_ITEM_OWN) {
        return (OWN_SWORD() != EQUIP_VALUE_SWORD_NONE) ? ITEM_SWORD_KOKIRI + OWN_SWORD() - EQUIP_VALUE_SWORD_KOKIRI
                                                       : ITEM_SWORD_KOKIRI;
    }
    return sBlades[blade].item;
}

void ModBlade_OnSceneStart(PlayState* play) {
    // Its effects' actor went with the scene before; nothing in his hand until he's drawn
    gModBlade.fx = NULL;
    gModBlade.inHand = MOD_BLADE_NONE;
    gModBlade.swinging = false;
    gModBlade.charging = false;
    gModBlade.spinTaken = false;
    gModBlade.stomped = MOD_BLADE_NONE;
    gModBlade.numStruck = 0;
    // A blade laid on a rest lay in the scene before: back in his hand
    gModBlade.laid = MOD_BLADE_NONE;
}

/**
 * A flat blade in Link's hand made whole by its blow on a mender (MOD_ACTOR_MENDS_BLADES: an owl statue, a gossip
 * stone), a chime and a grey puff at it, the mends counted. The mender's collider is AC_HARD, so the game's damage pass
 * (and onHit) never sees the blow: it's read from his sword's own quads as this frame's collision pass left them (AT_HIT
 * and the actor hit, which updates after him), before his update clears them (Player_UpdateCommon)
 */
static void ModBlade_Mend(PlayState* play, Player* player) {
    s32 blade = ModBlade_InHand(player);
    ColliderQuad* quad;
    Actor* mender;

    if ((blade == MOD_BLADE_NONE) || !ModBlade_Flat(blade)) {
        return;
    }
    for (quad = player->meleeWeaponQuads; quad < player->meleeWeaponQuads + ARRAY_COUNT(player->meleeWeaponQuads);
         quad++) {
        mender = quad->base.at;
        if ((quad->base.atFlags & AT_HIT) && (mender != NULL) && ModActor_Has(mender, MOD_ACTOR_MENDS_BLADES)) {
            ModBlade_SetFlat(blade, false);
            gModBlade.mends++;
            ModFx_Puff(play, &mender->focus.pos, 80, MODFX_PUFF_GREY);
            SoundSource_PlaySfxAtFixedWorldPos(play, &mender->focus.pos, 30, NA_SE_MOD_BLADE_MEND);
            return;
        }
    }
}

void ModBlade_FrameInput(PlayState* play, Player* player, void* input) {
    const ModBlade* line;
    s32 blade;

    // The fight's rules, for the frame's queries (Player's have no PlayState): his own sword is never refused
    gModBlade.refused = 0;
    for (blade = MOD_BLADE_OWN + 1; blade < MOD_BLADE_COUNT; blade++) {
        if (!ModBoss_Allows(play, MOD_ABILITY_BLADE, blade)) {
            gModBlade.refused |= 1 << blade;
        }
    }
    // His own sword's flat bit is the stomped sword's: another sword equipped (the smithy's, the Song of Time's) is whole
    if (((MODSAVE.bladeFlat >> MOD_BLADE_OWN) & 1) && (MODSAVE.bladeFlatSword != OWN_SWORD())) {
        MODSAVE.bladeFlat &= ~(1 << MOD_BLADE_OWN);
    }
    // A flat blade that isn't his any more (Takkuri's theft, taken) loses its flat bit: bought back, it's whole
    for (blade = MOD_BLADE_OWN + 1; blade < MOD_BLADE_COUNT; blade++) {
        if (((MODSAVE.bladeFlat >> blade) & 1) && !ModBlade_Owned(blade)) {
            MODSAVE.bladeFlat &= ~(1 << blade);
        }
    }
    ModBlade_Mend(play, player);
    blade = ModBlade_Effective();
    line = &sBlades[blade];
    if (player->transformation == PLAYER_FORM_HUMAN) {
        // B shows the blade he swings (a choice changed, or the fight refusing one)
        if (blade != gModBlade.shownB) {
            ModBlade_ReloadB(play);
        }
        // Its look kept streamed while it's chosen, sheathed too: in before the first swing (its look on the body
        // he's drawn as: the body-items kit's)
        ModWear_Keep(ModBodyItem_BladeLook(player, blade, ModBlade_Look(blade)));
    } else if (player->transformation == PLAYER_FORM_FIERCE_DEITY) {
        // The Fierce Deity's own (flat, his paddle), the same
        ModWear_Keep(ModBlade_Look(MOD_BLADE_FIERCE_DEITY));
    }

    // The line laid on a rest, on B in the form it was laid in: B kept from Player wherever the rest's own claim
    // ("Return") isn't made (a time stop freezes the rest; a disguise has B there), so he never swings the laid blade
    if ((gModBlade.laid != MOD_BLADE_NONE) && (player->transformation == gModBlade.laidForm) &&
        (ModBlade_OnB(player) == gModBlade.laid)) {
        ModInput_Take(BTN_B, MODINPUT_OWNER_BLADE);
    }

    // A charged spin let go of, its charge at its cap, with a blade whose effects take it over (their actor, kept
    // while it's in hand, which said this frame it would: spinReady), time moving: B claimed and Link held before
    // Player sees the release, the actor's to carry out. The actor's word is this frame's only (cleared here)
    gModBlade.spinTaken = false;
    if (gModBlade.charging && gModBlade.spinReady && (line->flags & MOD_BLADE_TAKES_SPIN) &&
        (ModBlade_InHand(player) == blade) && ModBlade_FxAlive(play, blade) && !ModBoss_TimeStopped() &&
        !CHECK_BTN_ALL(((Input*)input)->cur.button, BTN_B) && (player->unk_B08 >= ModBlade_SpinFull()) &&
        ModInput_Claim(BTN_B, MODINPUT_OWNER_BLADE, MODINPUT_NO_LABEL)) {
        gModBlade.spinTaken = ModHold_Begin(play, gModBlade.fx, MOD_HOLD_ANIMATION);
    }
    gModBlade.spinReady = false;
    gModBlade.charging = (player->stateFlags1 & PLAYER_STATE1_CHARGING_SPIN_ATTACK) != 0;
}

f32 ModBlade_SpinFull(void) {
    return CHECK_WEEKEVENTREG(WEEKEVENTREG_RECEIVED_GREAT_SPIN_ATTACK) ? 0.85f : 0.45f;
}

void ModBlade_FrameWorld(PlayState* play, Player* player) {
    s32 blade = ModBlade_InHand(player);

    // Its effects' actor now (whole or flat), while it's in his hand: it goes by itself once it isn't (it reads
    // gModBlade.inHand and ModBlade_FxOf)
    if ((blade != MOD_BLADE_NONE) && (ModBlade_FxOf(blade) != 0) && !ModBlade_FxAlive(play, blade)) {
        gModBlade.fx =
            ModActor_Spawn(play, NULL, ModBlade_FxOf(blade), &player->actor.world.pos, 0, blade, MOD_SPAWN_ALL_ROOMS);
    }
}

void ModBlade_Post(PlayState* play, Player* player) {
    s32 swinging = player->meleeWeaponState != 0;

    // A swing begun
    if (swinging && !gModBlade.swinging) {
        gModBlade.swings++;
    }
    gModBlade.swinging = swinging;
}

f32 ModBlade_OnHit(PlayState* play, Actor* actor, Actor* by, s32 atFlags, u32 dmgFlags, f32 damage) {
    ModBladeStruck* note;
    s32 blade;
    s32 i;

    // A blow of Link's blade (his weapon's quads: DMG_SWORD, whatever the blade) on a breakable: a struck note for
    // the frame, its damage left as it is. A mender (MOD_ACTOR_MENDS_BLADES) is AC_HARD: its blows never reach here
    // (frameInput reads them from his sword's own hit: ModBlade_Mend)
    if ((by == NULL) || (by != &GET_PLAYER(play)->actor) || !(dmgFlags & DMG_SWORD) ||
        !ModActor_Has(actor, MOD_ACTOR_BREAKABLE)) {
        return damage;
    }
    blade = ModBlade_InHand((Player*)by);
    if (blade == MOD_BLADE_NONE) {
        return damage;
    }
    if (gModBlade.struckFrame != play->gameplayFrames) {
        gModBlade.struckFrame = play->gameplayFrames;
        gModBlade.numStruck = 0;
    }
    // One note an actor (a body of several elements is hit once for each)
    for (i = 0; i < gModBlade.numStruck; i++) {
        if (gModBlade.struck[i].actor == actor) {
            return damage;
        }
    }
    if (gModBlade.numStruck < MOD_BLADE_STRUCK_MAX) {
        note = &gModBlade.struck[gModBlade.numStruck++];
        note->actor = actor;
        note->pos.x = actor->world.pos.x;
        note->pos.y = actor->world.pos.y;
        note->pos.z = actor->world.pos.z;
        note->id = actor->id;
        note->kind = MOD_BLADE_STRUCK_BREAKS;
        note->blade = blade;
    }
    return damage;
}

void ModBlade_DrawLink(PlayState* play, Player* player) {
    s32 blade = ModBlade_InHand(player);
    s32 look;

    gModBlade.inHand = blade;
    if (blade == MOD_BLADE_NONE) {
        return;
    }
    // Its look on the body he's drawn as (the body-items kit's: adult Link's own sword in his fist, the Master Sword his
    // own game's list), its line's look on his own
    look = ModBodyItem_BladeLook(player, blade, ModBlade_Look(blade));
    if (look != MOD_WEAR_NONE) {
        ModWear_On(play, look, sBlades[blade].size * 0.001f);
    }
}

void ModBlade_OnNewFile(void) {
    // Link's own sword is the Gilded Sword (the player starts with the game's items whole)
    SET_EQUIP_VALUE(EQUIP_TYPE_SWORD, EQUIP_VALUE_SWORD_GILDED);
    BUTTON_ITEM_EQUIP(0, EQUIP_SLOT_B) = ITEM_SWORD_GILDED;
}
