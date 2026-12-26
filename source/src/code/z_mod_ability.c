/*
 * File: z_mod_ability.c
 * Description: Mod: the ability registry (see mod_ability.h). One line per item, power, form, transformation ability
 * and mask that changes what Link can do, with what it can do (MOD_CAN_*) and whether it's refused while a boss fight
 * is on. scripts/check.sh (tools/check_abilities.py) fails when something that gives Link an ability has no line here.
 *
 * The fight rules follow the boss kit's item survey: what would break a fight's story or let Link leave it (the shard's
 * arrow, eating the fruit, driving or flying off) is refused; what only helps him fight is allowed, and the kit copes
 * with how it moves him (an arena puts back whatever got him out, a cutscene waits for whatever holds him). No line is
 * LIMITED: heals and refills are unlimited in every fight unless its boss limits them (ModBossRules). Each line is the
 * kit's default; the boss kit answers every use (ModBoss_Allows, z_mod_boss_rules.c).
 */

#include "global.h"
#include "mod_body.h"
#include "mod_vehicle.h"
#include "mod_ability.h"
#include "mod_actor.h"
#include "mod_boss.h"
#include "mod_song.h"
#include "mod_link.h"
#include "mod_blade.h"
#include "mod_item.h"

// clang-format off
static const ModAbility sAbilities[] = {
    // The pouch: the mod's own items, from their lines in the item registry (mod_items.def)
#define MOD_ITEM(item, id, owned, fight, can, icon, name, use, press, here, start, stop, isOn, forms, given) { MOD_ABILITY_ITEM, item, fight, can },
#include "mod_items.def"
#undef MOD_ITEM

    // The mod's own ocarina songs, from their lines in the songs' registry (mod_songs.def), each asked as it's heard
    // (z_mod_song.c). The game's songs are the ocarina's line below, and a fight's own song locks
#define MOD_SONG(song, title, notes, instrument, learned, fight, can, does, entrance, onSong) { MOD_ABILITY_SONG, song, fight, can },
#include "mod_songs.def"
#undef MOD_SONG

    // The blades Link swings on B, from their lines in the blade registry (mod_blades.def), each asked every frame
    // (z_mod_blade.c: one the fight refuses is out of his hand, and skipped in the blade slot)
#define MOD_BLADE(blade, item, owned, flags, look, flat, size, reach, dmg, dmgStrong, dmgFlat, src, fx, fxFlat, awakensTo, fight, can, icon, name) { MOD_ABILITY_BLADE, blade, fight, can },
#include "mod_blades.def"
#undef MOD_BLADE

    // The songs of the game's taken in one place, from their lines (mod_game_songs.def), each asked as its song is heard
    // (z_mod_song.c: refused in a fight, the line doesn't hold and the song is the game's); a warp travels
#define MOD_GAME_SONG(name, song, scene, when, does, text, entrance, onSong, fight) { MOD_ABILITY_GAME_SONG, name, fight, ((does) == MODSONG_WARP) ? MOD_CAN_TRAVEL : 0 },
#include "mod_game_songs.def"
#undef MOD_GAME_SONG

    // The game's own items that change a fight (a sword, a shield or a bottle of milk needs no line)
    { MOD_ABILITY_ITEM, ITEM_HOOKSHOT, MOD_FIGHT_ALLOWED, MOD_CAN_REACH_FAR | MOD_CAN_MOVE_FAR | MOD_CAN_GRAB }, // Pulls Link to anything (MOD_POWER_HOOKSHOT_ANY)
    { MOD_ABILITY_ITEM, ITEM_BOW, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR },
    { MOD_ABILITY_ITEM, ITEM_ARROW_FIRE, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR | MOD_CAN_BURN },
    { MOD_ABILITY_ITEM, ITEM_ARROW_ICE, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR | MOD_CAN_STUN },
    { MOD_ABILITY_ITEM, ITEM_ARROW_LIGHT, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR },
    { MOD_ABILITY_ITEM, ITEM_BOMB, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_EXPLODE },
    { MOD_ABILITY_ITEM, ITEM_BOMBCHU, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_EXPLODE | MOD_CAN_REACH_FAR },
    { MOD_ABILITY_ITEM, ITEM_POWDER_KEG, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_EXPLODE },
    { MOD_ABILITY_ITEM, ITEM_DEKU_NUT, MOD_FIGHT_ALLOWED, MOD_CAN_STUN },
    { MOD_ABILITY_ITEM, ITEM_DEKU_STICK, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_BURN },
    { MOD_ABILITY_ITEM, ITEM_FAIRY, MOD_FIGHT_ALLOWED, MOD_CAN_HEAL },                                   // Revives Link when he falls
    { MOD_ABILITY_ITEM, ITEM_POTION_RED, MOD_FIGHT_ALLOWED, MOD_CAN_HEAL },
    { MOD_ABILITY_ITEM, ITEM_POTION_GREEN, MOD_FIGHT_ALLOWED, MOD_CAN_RESTORE_MAGIC },
    { MOD_ABILITY_ITEM, ITEM_POTION_BLUE, MOD_FIGHT_ALLOWED, MOD_CAN_HEAL | MOD_CAN_RESTORE_MAGIC },
    { MOD_ABILITY_ITEM, ITEM_CHATEAU, MOD_FIGHT_ALLOWED, MOD_CAN_RESTORE_MAGIC },
    { MOD_ABILITY_ITEM, ITEM_OCARINA_OF_TIME, MOD_FIGHT_ALLOWED, MOD_HOLDS_LINK | MOD_CAN_TRAVEL },     // Songs: the fight's own song locks decide
    { MOD_ABILITY_ITEM, ITEM_LENS_OF_TRUTH, MOD_FIGHT_ALLOWED, 0 },

    // Player's forms (the Fierce Deity anywhere, in this mod: the game's people take him for Human Link, whose text,
    // rows and doubles they have, ModAbility_SeenForm)
    { MOD_ABILITY_FORM, PLAYER_FORM_FIERCE_DEITY, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR | MOD_IS_MASK }, // Sword beams
    { MOD_ABILITY_FORM, PLAYER_FORM_GORON, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_MOVE_FAR | MOD_CAN_GUARD | MOD_IS_MASK }, // Rolling, curled up
    { MOD_ABILITY_FORM, PLAYER_FORM_ZORA, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_CAN_REACH_FAR | MOD_CAN_GUARD | MOD_IS_MASK }, // Fins, the barrier
    { MOD_ABILITY_FORM, PLAYER_FORM_DEKU, MOD_FIGHT_ALLOWED, MOD_CAN_FLY | MOD_CAN_STUN | MOD_IS_MASK }, // Flowers, gliding, bubbles
    { MOD_ABILITY_FORM, PLAYER_FORM_HUMAN, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE },

    // Masks worn as themselves, for what they do on their own (most of the others are transformations below), and every
    // other mask of the game's, MOD_IS_MASK on each (and on every form's but the human's: one mask at a time, a body's
    // rules refusing them all by the flag, tools/check_abilities.py)
    { MOD_ABILITY_MASK, PLAYER_MASK_STONE, MOD_FIGHT_ALLOWED, MOD_CAN_HIDE | MOD_IS_MASK }, // Enemies don't see Link
    { MOD_ABILITY_MASK, PLAYER_MASK_BUNNY, MOD_FIGHT_ALLOWED, MOD_CAN_MOVE_FAR | MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_TRUTH, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_KAFEIS_MASK, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_ALL_NIGHT, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_KEATON, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_GARO, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_ROMANI, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_CIRCUS_LEADER, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_POSTMAN, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_COUPLE, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_GREAT_FAIRY, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_GIBDO, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_DON_GERO, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_KAMARO, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_CAPTAIN, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_BREMEN, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_BLAST, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_SCENTS, MOD_FIGHT_ALLOWED, MOD_IS_MASK },
    { MOD_ABILITY_MASK, PLAYER_MASK_GIANT, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE | MOD_IS_MASK }, // Twinmold's lair only

    { MOD_ABILITY_POWER, MOD_POWER_DRIVING, MOD_FIGHT_ALLOWED, MOD_IS_VEHICLE | MOD_CAN_MOVE_FAR | MOD_CAN_DAMAGE },
    { MOD_ABILITY_POWER, MOD_POWER_HOOKSHOT_ANY, MOD_FIGHT_ALLOWED, MOD_CAN_MOVE_FAR | MOD_HOLDS_LINK },
    // The fight's boss: held by telekinesis it's frozen for nothing, for as long as Link likes, and can be carried off
    // its ground (no level lifts bosses yet); the mod's hookshot holds bosses, and pulls Link to them
    { MOD_ABILITY_POWER, MOD_POWER_PSI_LIFT_BOSS, MOD_FIGHT_REFUSED, MOD_CAN_GRAB },
    { MOD_ABILITY_POWER, MOD_POWER_HOOKSHOT_BOSS, MOD_FIGHT_ALLOWED, MOD_CAN_MOVE_FAR | MOD_CAN_REACH_FAR },
    // A blade in his hands, whichever (each blade's own line is its fight rule: MOD_ABILITY_BLADE): what a body whose
    // hands hold none refuses (Mario's standing rules), asked by the blade registry for B's item and a sword on C
    { MOD_ABILITY_POWER, MOD_POWER_BLADE, MOD_FIGHT_ALLOWED, MOD_CAN_DAMAGE },
};
// clang-format on

// The asked lines (mod_ability.h, ModAbilityAsk): a line whose flags and fight rule are data read when it's asked (the
// Zelda maker's items, from a project's pool), its `ask` answering in place of its columns
typedef struct ModAbilityAsked {
    u8 kind;
    u8 id;
    ModAbilityAsk ask;
} ModAbilityAsked;

static const ModAbilityAsked sAsks[] = {
    { 0, 0, NULL }, // (Not a row: C89 wants the table to hold one)
};

// An asked line's answer, the last one (ModAbility_Find's for a row of sAsks: good until the next ask). Not static: the
// play test reads it by name
ModAbility gModAbilityAsked;

// Whether a line with `flags` can have the fight rule `fight` (check_abilities.py's rule for a line's columns):
// ALLOWED, REFUSED, or LIMITED for one that heals or restores magic (the budget it draws on)
static s32 ModAbility_FightFits(u8 fight, u32 flags) {
    return (fight == MOD_FIGHT_ALLOWED) || (fight == MOD_FIGHT_REFUSED) ||
           ((fight == MOD_FIGHT_LIMITED) && (flags & (MOD_CAN_HEAL | MOD_CAN_RESTORE_MAGIC)));
}

/**
 * Line `i` asked of its row's `ask`, the answer kept to the rules a line keeps (check_abilities.py's, which can't read
 * data): its fight rule one that fits its flags (else the column's, if that fits; else allowed), and never
 * MOD_SEEN_AS_HUMAN, a form's
 */
static const ModAbility* ModAbility_Asked(s32 i, ModAbilityAsk ask) {
    ModAbility answer = sAbilities[i];

    if (!ask(answer.kind, answer.id, &answer)) {
        return &sAbilities[i];
    }
    answer.kind = sAbilities[i].kind;
    answer.id = sAbilities[i].id;
    answer.flags &= ~MOD_SEEN_AS_HUMAN;
    if (!ModAbility_FightFits(answer.inFight, answer.flags)) {
        answer.inFight =
            ModAbility_FightFits(sAbilities[i].inFight, answer.flags) ? sAbilities[i].inFight : MOD_FIGHT_ALLOWED;
    }
    gModAbilityAsked = answer;
    return &gModAbilityAsked;
}

const ModAbility* ModAbility_Find(u8 kind, u8 id) {
    s32 i;
    s32 j;

    for (i = 0; i < ARRAY_COUNT(sAbilities); i++) {
        if ((sAbilities[i].kind == kind) && (sAbilities[i].id == id)) {
            // Asked, if it's a row of sAsks
            for (j = 0; j < ARRAY_COUNT(sAsks); j++) {
                if ((sAsks[j].ask != NULL) && (sAsks[j].kind == kind) && (sAsks[j].id == id)) {
                    return ModAbility_Asked(i, sAsks[j].ask);
                }
            }
            return &sAbilities[i];
        }
    }
    return NULL;
}

u32 ModAbility_Flags(u8 kind, u8 id) {
    const ModAbility* ability = ModAbility_Find(kind, id);

    return (ability != NULL) ? ability->flags : 0;
}

s32 ModAbility_SeenForm(s32 form) {
    return (ModAbility_Flags(MOD_ABILITY_FORM, form) & MOD_SEEN_AS_HUMAN) ? PLAYER_FORM_HUMAN : form;
}

u32 ModAbility_Active(PlayState* play) {
    Player* player = GET_PLAYER(play);
    u32 flags;

    if (player == NULL) {
        return 0;
    }
    // (Whom the game's people take him for isn't something he's using)
    flags = ModAbility_Flags(MOD_ABILITY_FORM, player->transformation) & ~MOD_SEEN_AS_HUMAN;

    flags |= ModAbility_Flags(MOD_ABILITY_MASK, player->currentMask);

    // At the wheel, or at the stick; or carried inside the third boss's colossus (Player's driving action too): its
    // vehicle's line (the vehicle kit's, mod_vehicle.h)
    if (ModLink_Seated(player)) {
        const ModVehicleLine* line = ModVehicle_Line(player);

        flags |= (line != NULL) ? ModAbility_Flags(line->kind, line->id)
                                : ModAbility_Flags(MOD_ABILITY_POWER, MOD_POWER_DRIVING);
    }
    if (player->stateFlags3 & PLAYER_STATE3_FLYING_WITH_HOOKSHOT) {
        flags |= ModAbility_Flags(MOD_ABILITY_POWER, MOD_POWER_HOOKSHOT_ANY);
    }
    return flags;
}

s32 ModAbility_GiantFits(PlayState* play) {
    // The Giant's Mask as the game has it: in Twinmold's lair only (a mod that lets it go anywhere asks its own test
    // here: where giant Link fits, with memory for his body)
    return play->sceneId == SCENE_INISIE_BS;
}

f32 ModAbility_SeatHeight(Player* player) {
    // Its seat's own, while a vehicle has him (the vehicle kit's line, mod_vehicle.h)
    const ModVehicleLine* line = ModVehicle_Line(player);

    return (line != NULL) ? line->cameraHeight : 0.0f;
}

f32 ModAbility_LinkHeight(Player* player, f32 height) {
    // A body drawn on his form is that much taller (adult Link: the body kit's)
    height += ModBody_Taller(player);
    return height;
}

/*
 * The hookshot holds onto anything (patch-tools-hookshot-query: its queries are the registry's, with
 * MOD_POWER_HOOKSHOT_ANY's and _BOSS's lines). Every wall, floor and ceiling holds it (ovl_Arms_Hook's own business),
 * and so does anything with a body: people, monsters, signs, chests, bosses, the first boss's truck. Link is pulled
 * over to whatever it hooks, except what the hookshot already pulled back to Link (that still comes to him, as before).
 * The tip's own hits come first, as before (ModAbility_HookHolds), so the monsters it stuns are still stunned (and then
 * Link flies at them); then, a frame later, whatever it passed through without hitting (the overlay kit
 * src/kit/mod_line.inc.c's ModActor_LineHits, in ovl_Arms_Hook, which asks ModAbility_HookHolds of each body).
 */
s32 ModAbility_HookHolds(PlayState* play, Actor* actor) {
    Player* player = GET_PLAYER(play);

    // The game's own hookshot unless the mod says otherwise (MOD_HOOKSHOT_HOLDS_ANYTHING)
    if (!MOD_HOOKSHOT_HOLDS_ANYTHING) {
        return false;
    }
    // Updating and drawn, and not something it goes through: Link and what's his (his Stand, his telekinesis, his own
    // mask's disguise), Tatl, itself, and the grass (as before: tufts at hand height everywhere would catch it before
    // it got anywhere): MOD_ACTOR_HOOK_PASSES
    if ((actor == NULL) || (actor->update == NULL) || (actor->draw == NULL) ||
        ModActor_Has(actor, MOD_ACTOR_HOOK_PASSES)) {
        return false;
    }
    // Projectiles and dropped items (it went through those before too)
    if ((actor->category == ACTORCAT_ITEMACTION) || (actor->category == ACTORCAT_MISC)) {
        return false;
    }
    // Whatever Link is carrying or riding
    if ((actor == player->heldActor) || (actor == player->rideActor) || (actor->parent == &player->actor)) {
        return false;
    }
    // In a boss fight, as its rules say: anything at all, and its boss (the kit's)
    return ModBoss_Allows(play, MOD_ABILITY_POWER, MOD_POWER_HOOKSHOT_ANY) &&
           (!ModBoss_IsFightBoss(actor) || ModBoss_Allows(play, MOD_ABILITY_POWER, MOD_POWER_HOOKSHOT_BOSS));
}


