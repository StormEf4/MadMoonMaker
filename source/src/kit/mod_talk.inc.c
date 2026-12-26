/*
 * File: mod_talk.inc.c
 * Description: Mod - conversations (src/mod_talk.h): a person's table of lines, run from its update
 *
 * An overlay kit: static functions that each actor that talks includes once, after its own header
 * (`#include "kit/mod_talk.inc.c"`), so they're compiled into its overlay and loaded only while it lives (two overlays
 * never define one symbol: every overlay is linked into the same ELF). The code segment has none of it, so it costs no
 * actor heap in any scene where no person is (docs/how-it-works.md, "Memory").
 *
 * Talking is the game's own, step by step as its people do it (z_actor.c, z_message.c, z_player.c):
 * - the offer: Actor_OfferTalk with the first box's text in the actor's textId; Player takes it on A and shows that
 *   box (Player_StartTalking, Player_SetupTalk), and the actor sees its offer taken (Actor_TalkOfferAccepted);
 * - each box answered: Message_GetState says where the box is, Message_ShouldAdvance whether it was answered this
 *   frame (A, B or C-up on a plain box, A only on a choice box: msgCtx.choiceIndex), and the next box goes on in the
 *   same box (Message_ContinueTextbox) before the game's own update, which runs after the actors', can close it;
 * - a game item: the box closed and the item offered from any distance on that frame (Actor_OfferGetItemFar: Player
 *   takes only the talk's own actor's offer as his talk ends, and a locked-on talk can begin well beyond the game's
 *   300), then offered near while Link is free until he has it (the actor's parent: cleared, or a time stop would leave
 *   it unfrozen) or a moment has gone by; then the talk offered again with PLAYER_IA_MINUS1, which Player takes up by
 *   himself as his get-item ends (and ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED, for Link already free);
 * - one of the mod's items with the give kit included first (src/kit/mod_give.inc.c) and the actor's ModGive set: its
 *   box closed as for a game item, Link held up with it once he's free (ModGive_Begin), and the talk taken up again,
 *   as after a game item, once he's let go;
 * - an item shown: the game's item prompt (message 0xFF), read as func_80123810 reads it, but with the mod's own items
 *   asked of the item registry first and Player never told (his table refuses the mod's items with the error sound);
 * - a conversation the actor begins itself (ModTalk_StartAt: a minigame's result): its box opened by the actor, as the
 *   game's own minigame hosts call out to Link wherever he is (Message_StartTextbox with the actor), once he's free of
 *   cutscenes and text, then run as any other;
 * - a person calling Link over (ModTalk_Call: the sword master's verdict on a stomp): Player's own talk offered from
 *   MODTALK_RESUME_RANGE and taken up by himself (ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED, PLAYER_IA_MINUS1), as the game's
 *   sword master calls him: Link turns to the person and is held in a real talk.
 */

#include "global.h"
#include "mod_talk.h"
#include "mod_song.h"
#include "mod_item.h"
#include "mod_link.h"
#include "mod_input.h"
#include "mod_music.h"

// Where a conversation is in its line (ModTalk's `step`)
#define MODTALK_STEP_OFFER 0  // Idle: offering to talk
#define MODTALK_STEP_START 1  // Its offer taken: its first box on its way (Player puts away what he holds first)
#define MODTALK_STEP_BOX 2    // Its line's box is up, waiting for its answer
#define MODTALK_STEP_PROMPT 3 // TAKE: the game's item prompt is up, waiting for an item
#define MODTALK_STEP_GIVE 4   // GIVE: its box closed, the game's item offered until Link has it
#define MODTALK_STEP_RESUME 5 // No box up (an item given, an EVENT done): the talk offered again, its line's box next
#define MODTALK_STEP_EVENT 6  // EVENT: the actor's own step, until ModTalk_Go
#define MODTALK_STEP_HOLD 7   // GIVE of a mod item with the give kit: its box closed, Link to be free to be held up
#define MODTALK_STEP_HELD 8   // GIVE of a mod item: Link holding it up (ModGive), until he's let go
#define MODTALK_STEP_CALL 9   // Begun by the actor (ModTalk_StartAt): its box opened by the actor once Link's free

// Lines followed in one frame at most: a table whose IFs and FLAGs go round in a loop ends instead
#define MODTALK_FOLLOW_MAX 32
// Frames its first box may take to come up once the offer's taken (Player puts away what he holds)
#define MODTALK_START_FRAMES 60
// (How long and from how far the talk is taken up again: MODTALK_RESUME_FRAMES and _RANGE, mod_talk.h)
// How far off a game item is offered from once its box has closed (the game's people's)
#define MODTALK_GIVE_RANGE 300.0f
// Frames Link may be free with a game item not taken before it's given up (nothing given, its next line not run)
#define MODTALK_GIVE_FRAMES 30
// What Link must be free of for a game item to be offered after its box has closed (ModReward_Offer's): Player
// takes one by himself, without A, as soon as he's free and near
#define MODTALK_GIVE_NEEDS (MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT | MOD_LINK_NOT_EPONA | MOD_LINK_NOT_DRIVING)
// What Link must be free of to be offered a conversation (ModLink_CanAct): a cutscene, a text box, a boss fight,
// a time stop, a scene change; and on his feet (the game's get-item holds him on Epona or at a wheel: it crashes)
#define MODTALK_LINK_NEEDS                                                                                   \
    (MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT | MOD_LINK_NO_FIGHT | MOD_LINK_TIME_MOVES | MOD_LINK_NOT_EPONA | \
     MOD_LINK_NOT_DRIVING | MOD_LINK_NO_TRANSITION)

static void ModTalk_Init(ModTalk* talk, const ModTalkLine* lines, const ModCond* conds, ModFlag* flags) {
    bzero(talk, sizeof(ModTalk));
    talk->lines = lines;
    talk->conds = conds;
    talk->flags = flags;
    talk->line = MODTALK_DONE;
    talk->shown = ITEM_NONE;
}

/**
 * The text a line's box shows: its own, or for MODTALK_TEXT_PICKED the one its actor picked (ModTalk_Pick)
 */
static u16 ModTalk_TextOf(ModTalk* talk, const ModTalkLine* line) {
    return (line->text == MODTALK_TEXT_PICKED) ? talk->picked : line->text;
}

/**
 * Whether a line shows a box of its own (SAY, ASK, TAKE)
 */
static s32 ModTalk_IsBox(const ModTalkLine* line) {
    return (line->what == MODTALK_SAY) || (line->what == MODTALK_ASK) || (line->what == MODTALK_TAKE) ||
           (line->what == MODTALK_TEACH);
}

/**
 * Its line's box has just opened: a TEACH line's song taught as it shows (its melody on the ocarina, its place flag)
 */
static void ModTalk_Opened(ModTalk* talk, PlayState* play, const ModTalkLine* line) {
    if (line->what == MODTALK_TEACH) {
        ModSong_Teach(play, line->item);
    }
}

/**
 * Whether the box it showed last is up (not closed, not closing, nobody else's)
 */
static s32 ModTalk_BoxUp(ModTalk* talk, PlayState* play) {
    s32 state = Message_GetState(&play->msgCtx);

    return (play->msgCtx.currentTextId == talk->text) && (state != TEXT_STATE_NONE) && (state != TEXT_STATE_CLOSING);
}

/**
 * From line `index`, the first line that waits (a box, a game item given, an EVENT, the end), past those that don't:
 * IFs always (a pure question), and, once the conversation is on (`run`), the FLAGs set, the rupees paid and the
 * mod's items given on the way. MODTALK_DONE at the end, or past MODTALK_FOLLOW_MAX lines (a loop)
 */
static s32 ModTalk_Follow(ModTalk* talk, PlayState* play, s32 index, s32 run) {
    const ModTalkLine* line;
    s32 n;

    for (n = 0; (n < MODTALK_FOLLOW_MAX) && (index != MODTALK_DONE); n++) {
        line = &talk->lines[index];
        switch (line->what) {
            case MODTALK_END:
                return MODTALK_DONE;

            case MODTALK_IF:
                index = line->next[ModCond_Check(&talk->conds[line->cond], play) ? 0 : 1];
                break;

            case MODTALK_FLAG:
                if (!run) {
                    return index;
                }
                ModFlag_Set(play, &talk->flags[line->flag]);
                index = line->next[0];
                break;

            case MODTALK_PAY:
                if (!run) {
                    return index;
                }
                // What the HUD has yet to count out (the accumulator) is counted with the wallet (Rupees_ChangeBy
                // only adds to it): what's still to be taken off all of it, what's still coming only up to the
                // wallet's size (Interface_Update drops the rest once it's full)
                if ((MIN(gSaveContext.save.saveInfo.playerData.rupees + MAX(gSaveContext.rupeeAccumulator, 0),
                         CUR_CAPACITY(UPG_WALLET)) +
                     MIN(gSaveContext.rupeeAccumulator, 0)) >= line->price) {
                    Rupees_ChangeBy(-line->price);
                    index = line->next[0];
                } else {
                    index = line->next[1];
                }
                break;

            case MODTALK_GIVE:
                // One of the mod's items is given at once (it has no get-item of the game's to be held up with); a
                // game item waits for its box to close
                if (!run || !MOD_ITEM_IS_OWN_ID(line->item)) {
                    return index;
                }
#ifdef MODGIVE_KIT
                if (talk->give != NULL) {
                    // Held up (ModGive): it waits, as a game item does, for its box to close
                    return index;
                }
#endif
                ModItem_Give(play, line->item);
                ModMusic_Fanfare(NA_BGM_GET_SMALL_ITEM);
                index = line->next[0];
                break;

            default:
                return index;
        }
    }
    return MODTALK_DONE;
}

/**
 * Over: its auto-accepted talk let go, and idle from the next frame
 */
static void ModTalk_Stop(ModTalk* talk, Actor* actor) {
    actor->flags &= ~ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED;
    talk->state = MODTALK_STATE_ENDED;
    talk->line = MODTALK_DONE;
    talk->step = MODTALK_STEP_OFFER;
}

/**
 * On to line `index`, the line it's on done. With its box up (answered this frame: before the game's own update, which
 * would close a plain box), the next box goes on in it, or it's closed for a game item or the end, or kept as it is at
 * an EVENT line. With none up, the next box is the talk taken up again
 */
static void ModTalk_Next(ModTalk* talk, PlayState* play, Actor* actor, s32 index, s32 boxUp) {
    const ModTalkLine* line;

    index = ModTalk_Follow(talk, play, index, true);
    talk->timer = 0;
    if (index == MODTALK_DONE) {
        if (boxUp) {
            Message_CloseTextbox(play);
        }
        ModTalk_Stop(talk, actor);
        return;
    }
    talk->line = index;
    line = &talk->lines[index];
    talk->state = MODTALK_STATE_TALKING;
    if (ModTalk_IsBox(line)) {
        talk->text = ModTalk_TextOf(talk, line);
        if (boxUp) {
            Message_ContinueTextbox(play, talk->text);
            talk->step = MODTALK_STEP_BOX;
            ModTalk_Opened(talk, play, line);
        } else {
            talk->step = MODTALK_STEP_RESUME;
        }
#ifdef MODGIVE_KIT
    } else if ((line->what == MODTALK_GIVE) && (talk->give != NULL) && MOD_ITEM_IS_OWN_ID(line->item)) {
        // One of the mod's, held up: its box closed first (Player takes no cutscene action mid-talk), then Link held up
        // with it once he's free, and the talk taken up again after with the next box
        if (boxUp) {
            Message_CloseTextbox(play);
        }
        talk->step = MODTALK_STEP_HOLD;
#endif
    } else if (line->what == MODTALK_GIVE) {
        // A game item, held up once the box has closed: offered on this frame too, so Player takes it as his talk ends
        // (Player_Action_Talk goes straight on to the get-item when the talk's actor is the one offering it). From any
        // distance then: a talk with the actor locked on begins as far off as the lock-on holds (Actor_OfferTalk tests
        // no range then), past the game's 300, and only this talk's closing takes it. With no box up (after an EVENT
        // whose box went, another item), it's offered near, as in STEP_GIVE
        if (boxUp) {
            Message_CloseTextbox(play);
            Actor_OfferGetItemFar(actor, play, line->item);
        } else if (ModLink_CanAct(play, MODTALK_GIVE_NEEDS)) {
            Actor_OfferGetItem(actor, play, line->item, MODTALK_GIVE_RANGE, MODTALK_GIVE_RANGE);
        }
        talk->step = MODTALK_STEP_GIVE;
    } else {
        // EVENT: the box before it (ending in EVENT) stays as it is
        talk->state = MODTALK_STATE_EVENT;
        talk->step = MODTALK_STEP_EVENT;
        talk->go = false;
    }
}

/**
 * The game's item prompt let go, as Player's reading of it does (func_80123810): B's "Stop" off, the HUD as it was
 */
static void ModTalk_EndPrompt(PlayState* play) {
    play->interfaceCtx.bButtonInterfaceDoActionActive = false;
    play->interfaceCtx.bButtonInterfaceDoAction = 0;
    Interface_SetHudVisibility(play->msgCtx.hudVisibility);
}

/**
 * ModTalk_Shown (mod_talk.h), and the C button it was on in `button` (EQUIP_SLOT_C_*; NULL: not wanted). A, B and the
 * C buttons are the prompt's while it's up (the input arbiter's MODINPUT_OWNER_TALK_SHOW, claimed every frame it's
 * asked: Player doesn't see them), and its presses are read through the arbiter
 */
static s32 ModTalk_ShownOn(PlayState* play, s32* button) {
    static u16 sCButtons[] = { BTN_CLEFT, BTN_CDOWN, BTN_CRIGHT };
    Player* player = GET_PLAYER(play);
    s32 item;
    s32 i;

    ModInput_Claim(BTN_A | BTN_B | BTN_CLEFT | BTN_CDOWN | BTN_CRIGHT, MODINPUT_OWNER_TALK_SHOW, MODINPUT_NO_LABEL);
    // A and B close it once its moment is over (Message_OpenText holds them off: the press that opened it)
    if (gSaveContext.save.unk_06 != 0) {
        gSaveContext.save.unk_06--;
    } else if (ModInput_Pressed(MODINPUT_OWNER_TALK_SHOW, BTN_A) || ModInput_Pressed(MODINPUT_OWNER_TALK_SHOW, BTN_B)) {
        ModTalk_EndPrompt(play);
        return -1;
    }
    for (i = 0; i < ARRAY_COUNT(sCButtons); i++) {
        if (!ModInput_Pressed(MODINPUT_OWNER_TALK_SHOW, sCButtons[i])) {
            continue;
        }
        item = Player_GetItemOnButton(play, player, EQUIP_SLOT_C_LEFT + i);
        ModTalk_EndPrompt(play);
        if (button != NULL) {
            *button = EQUIP_SLOT_C_LEFT + i;
        }
        // The mod's own items first: the registry's, never Player's table (which ends before their ids)
        if (ModItem_IsModItem(item)) {
            return item;
        }
        if (item >= ITEM_FD) {
            // An empty button, as the game answers it
            Audio_PlaySfx(NA_SE_SY_ERROR);
            return -1;
        }
        return item;
    }
    return ITEM_NONE;
}

/**
 * What's used up when it's handed over goes: a bottle's content (the bottle stays, empty, on its C button), a trade
 * item (the Moon's Tear to the Pendant of Memories: gone, and off its C button). Anything else is only shown: a mask,
 * a sword, and the mod's own items (the registry gives, never takes back). Only ever the item a TAKE line names
 */
static void ModTalk_TakeItem(PlayState* play, s32 item, s32 button) {
    if (ModItem_IsModItem(item)) {
        return;
    }
    if ((item >= ITEM_POTION_RED) && (item <= ITEM_OBABA_DRINK)) {
        Inventory_UpdateBottleItem(play, ITEM_BOTTLE, button);
    } else if ((item >= ITEM_MOONS_TEAR) && (item <= ITEM_PENDANT_OF_MEMORIES)) {
        Inventory_DeleteItem(item, SLOT(item));
    }
}

/**
 * The conversation begun by the actor itself at line `line` (the FLAGs before its first box set at once), its first box
 * reached by `step`: MODTALK_STEP_CALL (opened by the actor) or MODTALK_STEP_RESUME (Player's own talk, taken up by
 * himself). Nothing while one is on, or with no box to begin with
 */
static UNUSED void ModTalk_Begin(ModTalk* talk, PlayState* play, s32 line, s32 step) {
    s32 first;

    if ((talk->state == MODTALK_STATE_TALKING) || (talk->state == MODTALK_STATE_EVENT)) {
        return;
    }
    first = ModTalk_Follow(talk, play, line, true);
    if ((first == MODTALK_DONE) || !ModTalk_IsBox(&talk->lines[first])) {
        return;
    }
    talk->line = first;
    talk->text = ModTalk_TextOf(talk, &talk->lines[first]);
    talk->state = MODTALK_STATE_TALKING;
    talk->step = step;
    talk->timer = 0;
    talk->choice = 0;
    talk->shown = ITEM_NONE;
}

/**
 * The conversation begun by the actor itself at line `line` (no A: a minigame's result, its won or lost line), its box
 * opened by the actor as soon as Link's free of cutscenes and text, wherever he is (the game's minigame hosts call out
 * to him from afar: no talk of Player's, which reaches only MODTALK_RESUME_RANGE). Nothing while one is on
 */
static UNUSED void ModTalk_StartAt(ModTalk* talk, PlayState* play, Actor* actor, s32 line) {
    ModTalk_Begin(talk, play, line, MODTALK_STEP_CALL);
}

/**
 * Link called over by the actor at line `line` (a person's verdict on what it saw: the sword master's on a stomp):
 * Player's own talk offered from MODTALK_RESUME_RANGE with its first box, taken up by Link himself, without A
 * (auto-accepted, PLAYER_IA_MINUS1), as the game's sword master calls him to a lesson: he turns to the actor, the talk's
 * camera on, held in a real talk. Player refuses it while he's in the air or locked on to another actor, and an offer
 * free Link doesn't take in MODTALK_RESUME_FRAMES (out of range) is given up: the caller that must be heard asks again
 * (ModTalk_On false). Never taken by a voice (src/mod_voice.h: an auto-accepted offer is the person's own). Nothing
 * while one is on
 */
static UNUSED void ModTalk_Call(ModTalk* talk, PlayState* play, Actor* actor, s32 line) {
    ModTalk_Begin(talk, play, line, MODTALK_STEP_RESUME);
}

/**
 * The conversation's first box from line `start`, past its IFs (a pure question: nothing is set, given or paid before
 * it's begun), made ready: its line kept and its text the actor's textId, which Player shows as he takes the talk.
 * False with nothing to say, or a conversation that doesn't begin with a box. ModTalk_Offer's first half, and all of
 * it for an actor whose talk Player is given without an offer of its own (a voice, mod_voice.h: its first box ready
 * in its Init, as Player shows it at once)
 */
static s32 ModTalk_Prime(ModTalk* talk, PlayState* play, Actor* actor, s32 start) {
    s32 first = ModTalk_Follow(talk, play, start, false);

    if ((first == MODTALK_DONE) || !ModTalk_IsBox(&talk->lines[first])) {
        talk->line = MODTALK_DONE;
        return false;
    }
    talk->line = first;
    actor->textId = ModTalk_TextOf(talk, &talk->lines[first]);
    return true;
}

/**
 * Idle: the conversation's first box (ModTalk_Prime) offered while Link is free for it; its offer taken (the box
 * offered last frame, which Player shows), it's begun
 */
static void ModTalk_Offer(ModTalk* talk, PlayState* play, Actor* actor, f32 radius, s32 start) {
    if (Actor_TalkOfferAccepted(actor, &play->state) && (talk->line != MODTALK_DONE)) {
        talk->state = MODTALK_STATE_TALKING;
        talk->step = MODTALK_STEP_START;
        talk->timer = 0;
        talk->choice = 0;
        talk->shown = ITEM_NONE;
        talk->text = ModTalk_TextOf(talk, &talk->lines[talk->line]);
        return;
    }
    // Nothing to say, or a conversation that doesn't begin with a box: none is offered
    if (ModTalk_Prime(talk, play, actor, start) && ModLink_CanAct(play, MODTALK_LINK_NEEDS)) {
        Actor_OfferTalk(actor, play, radius);
    }
}

static s32 ModTalk_Update(ModTalk* talk, PlayState* play, Actor* actor, f32 radius, u8 start) {
    const ModTalkLine* line;
    s32 state;
    s32 shown;
    s32 button;

    if (talk->state == MODTALK_STATE_ENDED) {
        talk->state = MODTALK_STATE_IDLE;
    }
    if (talk->state == MODTALK_STATE_IDLE) {
        ModTalk_Offer(talk, play, actor, radius, start);
        return talk->state;
    }
    if (talk->timer < 0x7FFF) {
        talk->timer++;
    }
    line = &talk->lines[talk->line];
    switch (talk->step) {
        case MODTALK_STEP_START:
            // Player shows the first box (Player_SetupTalk), at once or once he's put away what he holds
            if (ModTalk_BoxUp(talk, play)) {
                talk->step = MODTALK_STEP_BOX;
                ModTalk_Opened(talk, play, line);
            } else if ((talk->timer > MODTALK_START_FRAMES) && ModLink_CanAct(play, MOD_LINK_NOT_TALKING)) {
                ModTalk_Stop(talk, actor);
            }
            break;

        case MODTALK_STEP_BOX:
            state = Message_GetState(&play->msgCtx);
            if (!ModTalk_BoxUp(talk, play)) {
                // Its box closed early, or someone else's text took over: the conversation stops where it is
                ModTalk_Stop(talk, actor);
            } else if (line->what == MODTALK_ASK) {
                if ((state == TEXT_STATE_CHOICE) && Message_ShouldAdvance(play)) {
                    talk->choice = CLAMP_MAX(play->msgCtx.choiceIndex, 2);
                    Audio_PlaySfx_MessageDecide();
                    ModTalk_Next(talk, play, actor, line->next[talk->choice], true);
                } else if (((state == TEXT_STATE_DONE) || (state == TEXT_STATE_EVENT)) &&
                           Message_ShouldAdvance(play)) {
                    // A question box with no choices in it (its text isn't new-text --choices'): its first answer
                    talk->choice = 0;
                    ModTalk_Next(talk, play, actor, line->next[0], true);
                }
            } else if (((state == TEXT_STATE_DONE) || (state == TEXT_STATE_EVENT)) && Message_ShouldAdvance(play)) {
                if (line->what == MODTALK_TAKE) {
                    // The game's item prompt, as its own people ask: Message_OpenText lights the C buttons for it
                    // (C_BTN_ITEM reads them only then), puts "Stop" on B and holds A and B off a moment
                    talk->text = MODTALK_TEXT_ITEM_PROMPT;
                    talk->shown = ITEM_NONE;
                    Message_ContinueTextbox(play, MODTALK_TEXT_ITEM_PROMPT);
                    talk->step = MODTALK_STEP_PROMPT;
                    talk->timer = 0;
                } else {
                    ModTalk_Next(talk, play, actor, line->next[0], true);
                }
            }
            break;

        case MODTALK_STEP_PROMPT:
            if (!ModTalk_BoxUp(talk, play)) {
                ModTalk_Stop(talk, actor);
                break;
            }
            if (Message_GetState(&play->msgCtx) != TEXT_STATE_PAUSE_MENU) {
                break;
            }
            button = EQUIP_SLOT_C_LEFT;
            shown = ModTalk_ShownOn(play, &button);
            if (shown == ITEM_NONE) {
                break;
            }
            talk->shown = (shown < 0) ? ITEM_NONE : shown;
            talk->button = button;
            if ((shown >= 0) && (shown == line->item)) {
                // The item it asks for: taken if it's used up
                ModTalk_TakeItem(play, shown, button);
                ModTalk_Next(talk, play, actor, line->next[0], true);
            } else if ((shown >= 0) && (line->item == MODTALK_ANY)) {
                // Whatever he shows is only looked at, never taken: shown a quest's one-off (the Room Key, a Zora
                // Egg), "let me see" mustn't keep it
                ModTalk_Next(talk, play, actor, line->next[0], true);
            } else {
                ModTalk_Next(talk, play, actor, line->next[1], true);
            }
            break;

        case MODTALK_STEP_GIVE:
            if (Actor_HasParent(actor, play)) {
                // He has it (Player made the giver his item's parent, which a time stop would leave unfrozen)
                actor->parent = NULL;
                ModTalk_Next(talk, play, actor, line->next[0], false);
            } else if (!ModLink_CanAct(play, MODTALK_GIVE_NEEDS)) {
                // Not free (the box still closing, a cutscene, another get-item): nothing offered, and the moment he
                // has to take it starts again once he is (Player takes an offer by himself, without A, wherever he is)
                talk->timer = 0;
            } else if (talk->timer > MODTALK_GIVE_FRAMES) {
                // Free and not taking it (he's walked off): given up, nothing given and its next line not run (no flag
                // set: it's offered again next time), never held up later out of nowhere
                ModTalk_Stop(talk, actor);
            } else {
                Actor_OfferGetItem(actor, play, line->item, MODTALK_GIVE_RANGE, MODTALK_GIVE_RANGE);
            }
            break;

        case MODTALK_STEP_RESUME:
            if (Actor_TalkOfferAccepted(actor, &play->state)) {
                actor->flags &= ~ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED;
                talk->step = MODTALK_STEP_START;
                talk->timer = 0;
                break;
            }
            // Given up before anything's offered: an offer made on the frame it ends would still be Player's on the
            // next (he lets it go only at the end of his update), and A then would show a box the kit no longer runs (a
            // choice box nobody closes)
            if (!ModLink_CanAct(play, MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT | MOD_LINK_NOT_TALKING)) {
                talk->timer = 0;
            } else if (talk->timer > MODTALK_RESUME_FRAMES) {
                // Link free, and the talk not taken up again (he's walked off): it's over
                ModTalk_Stop(talk, actor);
                break;
            }
            // Taken up again by Player himself: as his get-item ends (PLAYER_IA_MINUS1, as the game's people go on
            // after a gift), or with Link already free, without A (auto-accepted)
            actor->textId = talk->text;
            actor->flags |= ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED;
            Actor_OfferTalkExchange(actor, play, MODTALK_RESUME_RANGE, MODTALK_RESUME_RANGE, PLAYER_IA_MINUS1);
            break;

        case MODTALK_STEP_CALL:
            // Its own box, once Link's free for it (the game's own minigame hosts' Message_StartTextbox)
            if (ModLink_CanAct(play, MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT)) {
                Message_StartTextbox(play, talk->text, actor);
                talk->step = MODTALK_STEP_BOX;
                talk->timer = 0;
                ModTalk_Opened(talk, play, line);
            }
            break;

#ifdef MODGIVE_KIT
        case MODTALK_STEP_HOLD:
            // Once Link's free of the box and the talk: held up (given at once, and on, where he can't be)
            if (!ModLink_CanAct(play, MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT | MOD_LINK_NOT_TALKING)) {
                break;
            }
            if (ModGive_Begin(talk->give, play, actor, line->item, line->text)) {
                talk->step = MODTALK_STEP_HELD;
            } else {
                ModTalk_Next(talk, play, actor, line->next[0], false);
            }
            break;

        case MODTALK_STEP_HELD:
            if (ModGive_Update(talk->give, play, actor)) {
                ModTalk_Next(talk, play, actor, line->next[0], false);
            }
            break;

#endif
        case MODTALK_STEP_EVENT:
            if (talk->go) {
                talk->go = false;
                ModTalk_Next(talk, play, actor, line->next[0], ModTalk_BoxUp(talk, play));
            }
            break;

        default:
            ModTalk_Stop(talk, actor);
            break;
    }
    return talk->state;
}

static void ModTalk_End(ModTalk* talk, PlayState* play, Actor* actor) {
    Player* player = GET_PLAYER(play);

    // Its own box closed (never another's), and nothing of the game's left pointing at it
    if (ModTalk_On(talk) && ModTalk_BoxUp(talk, play)) {
        Message_CloseTextbox(play);
    }
    if (play->msgCtx.talkActor == actor) {
        play->msgCtx.talkActor = NULL;
    }
    if ((player != NULL) && (player->talkActor == actor)) {
        player->talkActor = NULL;
        player->talkActorDistance = FLT_MAX;
        player->exchangeItemAction = PLAYER_IA_NONE;
    }
    actor->flags &= ~ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED;
#ifdef MODGIVE_KIT
    // A hold-up under way let go (the item was given as it began)
    if (talk->give != NULL) {
        ModGive_End(talk->give, play, actor);
    }
#endif
    talk->state = MODTALK_STATE_IDLE;
    talk->line = MODTALK_DONE;
}
