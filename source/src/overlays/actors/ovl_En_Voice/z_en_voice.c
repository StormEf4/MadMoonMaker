/*
 * File: z_en_voice.c
 * Overlay: ovl_En_Voice
 * Description: Mod - A voice: an invisible person of the mod's that says its lines to Link for a game person (onTalk)
 *
 * Made by tools/kit.py new-actor (--kind prop --plain) from tools/templates/actor.c.in, then made the voice of
 * mod_voice.h. The rules it starts from are each commented with the commit that paid for them: keep them as it grows.
 *
 * Spawned by the voice module (z_mod_voice.c) at a game person's focus, for what an onTalk row claimed (ModVoice_Take):
 * - MODVOICE_SPEAKS: Link has taken the person's offer, and Player is handed this voice instead (ModHooks_TalkStart):
 *   its first box is made ready in Init (ModTalk_Prime), Player shows it, and the talk kit takes it up as an offer
 *   taken. The person is held still while it speaks. Its talk over, it waits for Player to be done with it, hands his
 *   lock-on back to the person, and, for a line said first (MODVOICE_STEP_THEIRS), hands Link back to the person, whose
 *   own talk begins as when it calls out to him (ModVoice_HandBack);
 * - MODVOICE_STANDS: a person that can't offer (frozen, held, squashed): it offers for it, as long as it's asked
 *   (ModVoice_StillWanted), with the person's attention (Z locks onto it; the person's own put back as it goes).
 * Its talk is the conversation kit's (src/kit/mod_talk.inc.c): a line said first or instead is a table of its own of
 * three lines (the box, its "said" flag, the end or the hand-back), a whole conversation one of mod_voices.def's
 * tables (voices.inc.c). It draws nothing and has no body: the person is what Link sees.
 */

#include "z_en_voice.h"
#include "mod_boss.h"
#include "mod_actor.h"
#include "mod_link.h"
#include "mod_flags.h"
#include "kit/mod_talk.inc.c"

// Both culling flags, always: without them an actor outside its culling volume doesn't update at all (not just isn't
// drawn), so it freezes mid-move as soon as the camera turns away (z_actor.c:2734-2741). Every actor of the mod's has
// had both since its first boss (230e826)
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((EnVoice*)thisx)

// Frames the person's hold is topped up to, every frame it speaks for it (ModActor_Freeze)
#define ENVOICE_HOLD_FRAMES 2
// Frames its talk may go untaken before it's given up (Player is handed it at once: a talk he never began)
#define ENVOICE_UNTAKEN_FRAMES 3
// How far beyond the person's cylinder a standing voice offers (as the game's people offer, a little off them)
#define ENVOICE_STAND_REACH 40.0f

void EnVoice_Init(Actor* thisx, PlayState* play);
void EnVoice_Destroy(Actor* thisx, PlayState* play);
void EnVoice_Update(Actor* thisx, PlayState* play);

// Its object is GAMEPLAY_KEEP, which is always loaded: an actor whose object isn't loaded in the scene is killed every
// frame (z_actor.c:2645-2646), so every actor of the mod's is GAMEPLAY_KEEP (230e826). ACTORCAT_NPC: Player talks to
// it as to a person (his backspace or free-talk animation, z_player.c's Player_StartTalking). No draw: it's invisible
ActorProfile En_Voice_Profile = {
    /**/ ACTOR_EN_VOICE,
    /**/ ACTORCAT_NPC,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(EnVoice),
    /**/ EnVoice_Init,
    /**/ EnVoice_Destroy,
    /**/ EnVoice_Update,
    /**/ NULL,
};

#include "voices.inc.c"

/**
 * A line said first or instead (MODSAY_ENDS, _THEN_THEIRS): its own table of three lines, its box, its "said" flag
 * (set once the box has been read: none for MOD_FLAG_NONE) and the end, or the hand-back's EVENT
 */
static void EnVoice_SayLine(EnVoice* this) {
    ModTalkLine* line;

    bzero(this->lines, sizeof(this->lines));
    this->flags[0] = this->say.flag;
    line = &this->lines[0];
    line->what = MODTALK_SAY;
    line->text = this->say.text;
    line->next[0] = (this->say.flag.kind != MOD_FLAG_NONE) ? 1 : 2;
    line = &this->lines[1];
    line->what = MODTALK_FLAG;
    line->flag = 0;
    line->next[0] = 2;
    line = &this->lines[2];
    if (this->say.how == MODSAY_THEN_THEIRS) {
        // After a plain box the game closes it on its last A: the EVENT is reached with no box up (mod_talk.h)
        line->what = MODTALK_EVENT;
        line->item = MODVOICE_STEP_THEIRS;
        line->next[0] = MODTALK_DONE;
    } else {
        line->what = MODTALK_END;
    }
}

void EnVoice_Init(Actor* thisx, PlayState* play) {
    EnVoice* this = THIS;
    Actor* person;
    const EnVoiceTable* table;

    // A passive Init: it runs inside Actor_Spawn, even in stopped time and in the middle of another
    // actor's update (Player's, here), and Destroy runs after an Init that kills itself. So Init only sets this
    // instance up: nothing starts here and nothing global is taken but what it was spawned for, the voice module's
    // pending slot, emptied (03abc77: a duplicate killed in Init must never have begun anything; 7d534bc)
    this->kind = ModVoice_Take(&this->say, &person);
    this->person = person;
    if ((this->kind == MODVOICE_NONE) || (person == NULL)) {
        Actor_Kill(&this->actor);
        return;
    }
    this->personId = person->id;
    // Where the person is, as Player reads it before this voice's first update (its distance picks his animation)
    this->actor.world.pos = person->focus.pos;
    this->actor.focus.pos = person->focus.pos;
    this->actor.shape.rot.y = this->actor.world.rot.y = person->shape.rot.y;
    this->actor.colChkInfo.cylRadius = person->colChkInfo.cylRadius;
    this->actor.colChkInfo.cylHeight = person->colChkInfo.cylHeight;
    this->actor.xzDistToPlayer = person->xzDistToPlayer;
    this->actor.playerHeightRel = person->playerHeightRel;
    this->actor.yawTowardsPlayer = person->yawTowardsPlayer;
    this->actor.xyzDistToPlayerSq = person->xyzDistToPlayerSq;
    this->actor.attentionRangeType = person->attentionRangeType;
    this->actor.hintId = person->hintId;
    if (this->say.how == MODSAY_TABLE) {
        // (Its sentinel row's lines NULL: one past the tables)
        if ((this->say.voice >= ARRAY_COUNT(sVoiceTables)) || (sVoiceTables[this->say.voice].lines == NULL)) {
            Actor_Kill(&this->actor);
            return;
        }
        table = &sVoiceTables[this->say.voice];
        ModTalk_Init(&this->talk, table->lines, table->conds, table->flags);
    } else {
        EnVoice_SayLine(this);
        ModTalk_Init(&this->talk, this->lines, NULL, this->flags);
    }
    // Its first box ready (its textId), as Player shows it at once: nothing to say (a table whose tests found no box),
    // and it's gone (the voice module hands Link the person's own talk instead)
    if (!ModTalk_Prime(&this->talk, play, &this->actor, 0)) {
        Actor_Kill(&this->actor);
        return;
    }
    if (this->kind == MODVOICE_STANDS) {
        // Z locks onto it while it stands (the person's own attention taken in its update, put back as it goes)
        this->actor.flags |= ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_FRIENDLY;
        this->phase = ENVOICE_STAND;
    } else {
        this->phase = ENVOICE_TALK;
    }
}

/**
 * What it took of the person given back: its hold (only its own, topped up every frame: never another's cut short)
 * and its attention
 */
static void EnVoice_LetGo(EnVoice* this, PlayState* play) {
    Actor* person = this->person;

    if ((person == NULL) || !ModActor_Alive(play, person, this->personId)) {
        this->held = false;
        this->attention = false;
        return;
    }
    if (this->held && (person->freezeTimer <= ENVOICE_HOLD_FRAMES)) {
        ModActor_Unfreeze(person);
    }
    this->held = false;
    if (this->attention) {
        person->flags |= ACTOR_FLAG_ATTENTION_ENABLED;
        this->attention = false;
    }
    this->actor.flags &= ~ACTOR_FLAG_ATTENTION_ENABLED;
}

void EnVoice_Destroy(Actor* thisx, PlayState* play) {
    EnVoice* this = THIS;

    // Whatever it started ends here, as it goes (a room change, a scene change, killed in Init), and only what it
    // started: its own box and Link's talk with it let go (ModTalk_End), and what it took of the person given back,
    // unless the scene is being taken down (the person is being destroyed too). The voice module keeps no pointer to it
    // that it doesn't ask after (ModActor_Alive) (353de84; 5e1cd8d)
    ModTalk_End(&this->talk, play, &this->actor);
    if (!ModBoss_SceneEnding(play)) {
        EnVoice_LetGo(this, play);
    }
}

/**
 * Its talk's EVENT steps: MODVOICE_STEP_THEIRS (Link handed back to the person once it's over), the only one
 */
static void EnVoice_Steps(EnVoice* this) {
    s32 step = ModTalk_Event(&this->talk);

    if (step < 0) {
        return;
    }
    if (step == MODVOICE_STEP_THEIRS) {
        this->theirs = true;
    }
    ModTalk_Go(&this->talk);
}

void EnVoice_Update(Actor* thisx, PlayState* play) {
    EnVoice* this = THIS;
    Actor* person;
    s32 state;

    // Everything it does runs from here: a time stop freezes an actor by holding its freeze
    // timer, which stops this update, so all of it freezes with it (7d534bc; da47a91)
    this->timer++;
    if ((this->person != NULL) && !ModActor_Alive(play, this->person, this->personId)) {
        this->person = NULL;
        this->held = false;
        this->attention = false;
    }
    person = this->person;
    if (person != NULL) {
        // At the person's focus, wherever it goes
        this->actor.world.pos = person->focus.pos;
        this->actor.focus.pos = person->focus.pos;
    }

    switch (this->phase) {
        case ENVOICE_TALK:
            // The person held still while it speaks for it (a person on a path doesn't walk off), its own hold topped
            // up every frame and let go as it goes
            if (person != NULL) {
                ModActor_Freeze(person, ENVOICE_HOLD_FRAMES);
                this->held = true;
            }
            state = ModTalk_Update(&this->talk, play, &this->actor, 0.0f, 0);
            EnVoice_Steps(this);
            if ((state == MODTALK_STATE_ENDED) ||
                ((state == MODTALK_STATE_IDLE) && (this->timer > ENVOICE_UNTAKEN_FRAMES))) {
                this->phase = ENVOICE_LINGER;
                this->timer = 0;
            }
            break;

        case ENVOICE_STAND:
            if (person == NULL) {
                Actor_Kill(&this->actor);
                return;
            }
            // The person's attention its own while it stands (put back as it goes): one target, the one that talks
            if (person->flags & ACTOR_FLAG_ATTENTION_ENABLED) {
                person->flags &= ~ACTOR_FLAG_ATTENTION_ENABLED;
                this->attention = true;
            }
            if (!ModTalk_On(&this->talk) && !ModVoice_StillWanted(&this->actor, person)) {
                // No longer asked for (the person can offer again, or another nearer is asked): gone, never mid-talk
                EnVoice_LetGo(this, play);
                ModLink_PassFocus(play, &this->actor, person);
                ModLink_Forget(play, &this->actor);
                Actor_Kill(&this->actor);
                return;
            }
            state = ModTalk_Update(&this->talk, play, &this->actor,
                                   this->actor.colChkInfo.cylRadius + ENVOICE_STAND_REACH, 0);
            EnVoice_Steps(this);
            if (state == MODTALK_STATE_ENDED) {
                this->phase = ENVOICE_LINGER;
                this->timer = 0;
            }
            break;

        case ENVOICE_LINGER:
        default:
            // Player reads its talk actor until his talk is over (the box closing): gone only once he's done with it
            if (!ModLink_CanAct(play, MOD_LINK_NOT_TALKING | MOD_LINK_NO_TEXT)) {
                break;
            }
            EnVoice_LetGo(this, play);
            // His lock-on handed back to the person (Z-targeting stays where it was), then Link handed back for a line
            // said first: the person's own talk begins as when it calls out to him
            ModLink_PassFocus(play, &this->actor, person);
            if (this->theirs && (this->kind == MODVOICE_SPEAKS)) {
                ModVoice_HandBack(play, person);
            }
            Actor_Kill(&this->actor);
            return;
    }
}
