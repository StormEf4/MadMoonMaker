/*
 * File: z_mod_voice.c
 * Description: Mod: a game person's talk: the voice that says the mod's lines first or instead (see mod_voice.h)
 *
 * Made by tools/kit.py new-module from tools/templates/module.c.in. Part of the code segment because Player's one line
 * (ModHooks_TalkStart) asks it, and the voice (ovl_En_Voice) and the features that leave whom Link talks to alone ask
 * it: what's here is what has to outlive a voice (whom it's spawned for, the hand-back, the standing voice) and the
 * voices' rows (mod_voices.def). The voice itself, its talk on the conversation kit, is an overlay, loaded only while a
 * voice speaks or stands.
 *
 * Its row in the dispatcher: onSceneStart (nothing carried over), post (the hand-back's flag let go once Player has
 * taken it) and onTalk (the voices' tables, the last row asked: a squashed person's filler and a reaction come first).
 * Never a new call in a vanilla file (0edaaa1).
 */

#include "global.h"
#include "mod_voice.h"
#include "mod_boss.h"
#include "mod_link.h"
#include "mod_place.h"
#include "mod_actor.h"
#include "overlays/actors/ovl_En_Voice/z_en_voice.h"

// The voices' rows (mod_voices.def): the person a table speaks for, and its gate. A sentinel row (no person, -1) ends it
// (C89 wants the table to hold one line)
typedef struct ModVoiceRow {
    s16 person;                   // ACTOR_*: the game's person, or the one a REPLACE line's remake stands in for
    s32 (*when)(PlayState* play); // Must hold too (NULL: always)
} ModVoiceRow;

static const ModVoiceRow sVoiceRows[] = {
#define MOD_VOICE(name, person, when) { person, when },
#include "mod_voices.def"
#undef MOD_VOICE
    { -1, NULL },
};

// Frames the hand-back's offer has to be taken by Player before it's given up (a person that offers only when faced
// or near may not offer again: then nothing happens, and Link's next A gives its own talk)
#define MODVOICE_HAND_BACK_FRAMES 30
// Frames a standing voice outlives its last ask
#define MODVOICE_STAND_FRAMES 2
// Frames between a standing voice's spawns (none tried every frame while the heap has no room, or its table no box)
#define MODVOICE_STAND_RETRY_FRAMES 20

// What the voice being spawned is for: taken by its Init (ModVoice_Take), emptied whatever the spawn returns
static ModSay sPendingSay;
static Actor* sPendingPerson;
static u8 sPending; // MODVOICE_*
// The hand-back: the person whose AUTO_ACCEPTED the kit set (compared, never read once it's gone), until Player takes
// its talk, the frames run out or it's gone
static Actor* sHandBack;
static s16 sHandBackId;
static u8 sHandBackTimer;
// The standing voice (ModVoice_Stand): the person it stands at, what it says, the voice once spawned, and the frames
// since the last ask
static Actor* sStandPerson;
static ModSay sStandSay;
static Actor* sStandVoice;
static u8 sStandAge;
static u8 sStandWait; // Frames until a voice may be spawned for it again

s32 ModVoice_MayTake(PlayState* play, Actor* person) {
    Player* player = GET_PLAYER(play);

    // Link's own A on the person's offer: not the C-up to Tatl (which clears talkActor), Tatl's lines, a voice's own
    // offer, a person calling Link (its own call-out, the conversation kit's talk taken up again, a hand-back), its
    // cutscene offer (0xFFFF: stand and look), an item shown or a talk going on after one (an exchange)
    return (person != NULL) && (player->talkActor == person) && (person != player->tatlActor) &&
           (person->id != ACTOR_EN_VOICE) && !(person->flags & ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED) &&
           (person->textId != 0xFFFF) && (player->exchangeItemAction == PLAYER_IA_NONE) &&
           ModLink_CanAct(play, MODVOICE_LINK_NEEDS);
}

/**
 * A voice spawned at `person` for `say` (`kind` MODVOICE_*): the voice, or NULL with no room for it, or when it had
 * nothing to say (its table found no box: it killed itself in its Init). The pending slot is emptied whatever it gives
 */
static Actor* ModVoice_Spawn(PlayState* play, Actor* person, const ModSay* say, s32 kind) {
    Actor* voice;

    if (!ModBoss_RoomForActor(play, ACTOR_EN_VOICE, sizeof(EnVoice), 0)) {
        return NULL;
    }
    sPendingSay = *say;
    sPendingPerson = person;
    sPending = kind;
    voice = ModActor_Spawn(play, NULL, ACTOR_EN_VOICE, &person->focus.pos, person->shape.rot.y, 0, MOD_SPAWN_NO_CULL);
    sPending = MODVOICE_NONE;
    sPendingPerson = NULL;
    if ((voice == NULL) || (voice->update == NULL) || (voice->textId == 0)) {
        return NULL;
    }
    return voice;
}

Actor* ModVoice_Speak(PlayState* play, Actor* person, const ModSay* say) {
    return ModVoice_Spawn(play, person, say, MODVOICE_SPEAKS);
}

s32 ModVoice_Take(ModSay* say, Actor** person) {
    s32 kind = sPending;

    *say = sPendingSay;
    *person = sPendingPerson;
    sPending = MODVOICE_NONE;
    sPendingPerson = NULL;
    return kind;
}

Actor* ModVoice_Person(Actor* talkActor) {
    if ((talkActor != NULL) && (talkActor->id == ACTOR_EN_VOICE) && (((EnVoice*)talkActor)->person != NULL)) {
        return ((EnVoice*)talkActor)->person;
    }
    return talkActor;
}

s32 ModVoice_HandingBack(void) {
    return sHandBack != NULL;
}

void ModVoice_HandBack(PlayState* play, Actor* person) {
    // Only to a person still there, free and not calling out already: its own next offer is taken by Player at once
    // (Player_ActionHandler_Talk), and ModVoice_MayTake lets it through, as when it calls out to Link
    if ((person == NULL) || !ModActor_Alive(play, person, -1) || (person->freezeTimer > 0) ||
        (ModActor_Holder(play, person) != MOD_ACTOR_HOLD_NONE) ||
        (person->flags & ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED)) {
        return;
    }
    person->flags |= ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED;
    sHandBack = person;
    sHandBackId = person->id;
    sHandBackTimer = 0;
}

void ModVoice_Stand(PlayState* play, Actor* person, const ModSay* say) {
    Player* player = GET_PLAYER(play);

    if ((person == NULL) || (say->how == MODSAY_NONE)) {
        return;
    }
    // One at a time: the one asking for the person nearest Link this frame, unless the one standing is talking
    if ((sStandPerson != NULL) && (sStandPerson != person) && (sStandAge == 0)) {
        if ((sStandVoice != NULL) && (player->talkActor == sStandVoice)) {
            return;
        }
        if (Actor_WorldDistXZToActor(&player->actor, person) >=
            Actor_WorldDistXZToActor(&player->actor, sStandPerson)) {
            return;
        }
    }
    if (sStandPerson != person) {
        sStandVoice = NULL;
    }
    sStandPerson = person;
    sStandSay = *say;
    sStandAge = 0;
    if (((sStandVoice == NULL) || !ModActor_Alive(play, sStandVoice, ACTOR_EN_VOICE)) && (sStandWait == 0)) {
        sStandVoice = ModVoice_Spawn(play, person, say, MODVOICE_STANDS);
        sStandWait = MODVOICE_STAND_RETRY_FRAMES;
    }
}

s32 ModVoice_StillWanted(Actor* voice, Actor* person) {
    return (voice == sStandVoice) && (person == sStandPerson) && (sStandAge <= MODVOICE_STAND_FRAMES);
}

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's row

void ModVoice_OnSceneStart(PlayState* play) {
    // The last scene's actors are gone: nothing pending, no hand-back, no voice standing
    sPending = MODVOICE_NONE;
    sPendingPerson = NULL;
    sHandBack = NULL;
    sStandPerson = NULL;
    sStandVoice = NULL;
    sStandWait = 0;
}

void ModVoice_Post(PlayState* play, Player* player) {
    // The hand-back's flag, the kit's own, let go once Player has taken the person's talk, after its frames, or with the
    // person gone (the game itself never clears it: only actors do)
    if (sHandBack != NULL) {
        if (!ModActor_Alive(play, sHandBack, sHandBackId)) {
            sHandBack = NULL;
        } else if (((player->talkActor == sHandBack) && (player->stateFlags1 & PLAYER_STATE1_TALKING)) ||
                   (++sHandBackTimer > MODVOICE_HAND_BACK_FRAMES)) {
            sHandBack->flags &= ~ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED;
            sHandBack = NULL;
        }
    }
    // The standing voice's asks age (the voice lets itself go once they stop, never mid-talk)
    if (sStandWait > 0) {
        sStandWait--;
    }
    if (sStandPerson != NULL) {
        if (sStandAge < 0xFF) {
            sStandAge++;
        }
        if ((sStandAge > MODVOICE_STAND_FRAMES) &&
            ((sStandVoice == NULL) || !ModActor_Alive(play, sStandVoice, ACTOR_EN_VOICE))) {
            sStandPerson = NULL;
            sStandVoice = NULL;
        }
    }
}

s32 ModVoice_OnTalk(PlayState* play, Actor* person, ModSay* say) {
    s32 i;

    for (i = 0; i < MODVOICE_MAX; i++) {
        if (ModPlace_Is(person, sVoiceRows[i].person) &&
            ((sVoiceRows[i].when == NULL) || sVoiceRows[i].when(play))) {
            say->how = MODSAY_TABLE;
            say->voice = i;
            return true;
        }
    }
    return false;
}
