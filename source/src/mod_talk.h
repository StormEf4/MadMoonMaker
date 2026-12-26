#ifndef MOD_TALK_H
#define MOD_TALK_H

#include "ultra64.h"
#include "mod_event.h"

struct Actor;
struct PlayState;
struct ModGive;

/**
 * Mod: conversations (6.3). A person's conversation is a table of lines in its own data, ModTalkLine, each one thing
 * it does: a box it says (SAY), a question with two or three answers (ASK), a test (IF, a ModCond), an item it gives
 * (GIVE) or asks to see (TAKE), rupees it takes (PAY), a flag it sets (FLAG), a step of the actor's own (EVENT), and
 * the end. A line goes on to the line its `next` says (MODTALK_DONE: the end), so the table branches on the answer,
 * the test, the item shown and the rupees: a greeting, a question, a gift given once, the line after it.
 *
 *     static const ModTalkLine sTalk[] = {
 *         { MODTALK_ASK, { MODTALK_DONE, 1, 4 }, MOD_X_TEXT_HELLO, 0, 0, 0, 0 }, // 0: "Bye" / "A gift?" / "Look!"
 *         { MODTALK_IF, { 2, 5, 0 }, 0, 0, 0, X_COND_NOT_GIVEN, 0 },            // 1: given before?
 *         { MODTALK_SAY, { 3, 0, 0 }, MOD_X_TEXT_GIFT, 0, 0, 0, 0 },            // 2: "Here you go!"
 *         { MODTALK_GIVE, { 6, 0, 0 }, 0, GI_RUPEE_RED, 0, 0, 0 },               // 3: held up with its fanfare
 *         ...
 *     };
 *
 * The actor runs it from its update, every frame: ModTalk_Update offers to talk while Link is near and free, starts at
 * the line it's given (past its IFs: the first line it comes to is a box), and from there runs the table: each box
 * shown, its answer read (a plain box goes on with A, B or C-up, as the game's own do; a choice box only with A), the
 * item given or the one shown taken, and it ends cleanly if a box closes early or someone else's text takes over (the
 * conversation stops where it is). Talking is the game's own: Player accepts the offer on A and shows the first box,
 * and the conversation goes on in it (Message_ContinueTextbox); a game item is offered after its box closes and held
 * up with its fanfare (Actor_OfferGetItem), then the talk goes on by itself (PLAYER_IA_MINUS1, as the game's people
 * do). Its text comes from tools/kit.py new-text: a choice box with --choices, Tatl's hint with --tatl-hint.
 *
 * Its code is an overlay kit (docs/how-it-works.md, "Memory"): src/kit/mod_talk.inc.c, static functions each actor that
 * talks includes once, after its own header (`#include "kit/mod_talk.inc.c"`), so its bytes are in that actor's
 * overlay, loaded only while it lives, and the code segment has none of it. A person starts from tools/kit.py
 * new-actor --kind npc (tools/templates/npc.c.in; docs/adding-things.md, "A person").
 *
 * A time stop wins: all of it runs from the actor's update, so a time stop freezes a conversation with its
 * person (no offer in stopped time); a box already open is the game's, and stays as it is.
 *
 * The functions (src/kit/mod_talk.inc.c):
 * - void ModTalk_Init(ModTalk* talk, const ModTalkLine* lines, const ModCond* conds, ModFlag* flags): from Init. Its
 *   tests and flags are the actor's own lists (IF's `cond` and FLAG's `flag` are places in them; NULL with none).
 * - s32 ModTalk_Update(ModTalk* talk, struct PlayState* play, struct Actor* actor, f32 radius, u8 start): every frame
 *   from the actor's update, whatever it's doing: MODTALK_STATE_* (talking, at an EVENT line, the frame it ended, or
 *   idle). Idle, it offers to talk within `radius` while Link is free for it (no cutscene, text or fight, time
 *   moving, on his feet: not on Epona or at a wheel), the first box being the first line it comes to from `start`
 *   past its IFs (a conversation that would start with anything else isn't offered). It sets the actor's textId.
 * - s32 ModTalk_Prime(ModTalk* talk, struct PlayState* play, struct Actor* actor, s32 start): the first box from
 *   `start` made ready (its textId), as ModTalk_Update does before it offers, without the offer: for an actor whose
 *   talk Player is handed without one (a voice of the mod's, mod_voice.h, whose first box Player shows at once). False
 *   with nothing to say. ModTalk_Update then takes the talk up as an offer taken.
 * - void ModTalk_End(ModTalk* talk, struct PlayState* play, struct Actor* actor): from Destroy: its box closed if it's
 *   up, and Link's talk with it let go. Only ever its own.
 * - ModTalk_StartAt and ModTalk_Call (below): a conversation the actor begins itself, without A.
 * - ModTalk_Shown(play) (below): what Link showed at the game's item prompt.
 */

// What a line does (its `what`)
typedef enum ModTalkDo {
    /* 0 */ MODTALK_END,   // Closes the box: the conversation is over (a zeroed line is one)
    /* 1 */ MODTALK_SAY,   // Shows `text`, then next[0] (on A, B or C-up)
    /* 2 */ MODTALK_ASK,   // Shows `text`, a two- or three-choice box (new-text --choices), and goes to next[choice]
    /* 3 */ MODTALK_IF,    // conds[`cond`] holds (ModCond_Check): next[0], else next[1]
    /* 4 */ MODTALK_GIVE,  // Gives `item`, then next[0]: a GI_* of the game's, held up with its fanfare once its box
                           // has closed (the talk goes on after, with the next box; if Link is free a moment without
                           // taking it, the conversation ends there, nothing given); or one of the mod's items
                           // (ITEM_MOD_*: ModItem_Give, at once, with the small item fanfare: no box closes),
                           // or held up by the give kit when the actor has one (ModTalk.give, src/mod_give.h: its box
                           // closed, Link held up with it, its `text` the "got it" box or 0, then the talk taken up
                           // again with the next box, as after a game item)
    /* 5 */ MODTALK_TAKE,  // Shows `text`, then the game's item prompt (message 0xFF: the C buttons lit, B to stop):
                           // `item` shown (ITEM_* or a mod item's ITEM_MOD_*) goes to next[0], taken if it's used up (a
                           // bottle's content leaves the bottle empty; a trade item, the Moon's Tear to the Pendant of
                           // Memories, is gone from the inventory and its C button), kept otherwise (a mask, the mod's
                           // own); with MODTALK_ANY, any item shown goes to next[0], only looked at (never taken);
                           // anything else shown, or none (A or B), to next[1]
    /* 6 */ MODTALK_PAY,   // Takes `price` rupees: next[0] paid, next[1] not enough (what the HUD has yet to count out,
                           // the accumulator, counted with the wallet: a gain only up to the wallet's size)
    /* 7 */ MODTALK_FLAG,  // Sets flags[`flag`] (ModFlag_Set: a place flag, a switch...), then next[0]
    /* 8 */ MODTALK_EVENT, // The actor's own step `item`: the conversation waits (MODTALK_STATE_EVENT, ModTalk_Event
                           // says which) until the actor calls ModTalk_Go, then goes on to next[0]. Its box (the line
                           // before's, ending in EVENT: new-text --event) stays up while it waits. After a plain box
                           // (not --event) the game closes it on its last A as ever, and the EVENT is reached with no
                           // box up: a step begun once the talk is over (ModTalk_Go at once, next[0] the end: a
                           // dance once the talk ends)
    /* 9 */ MODTALK_TEACH  // Shows `text` (its notes in the buttons' glyphs: new-song --teacher's) and teaches song
                           // `item` (MOD_SONG_*) as its box opens (ModSong_Teach: its melody on the ocarina, its place
                           // flag), then next[0] as a SAY
} ModTalkDo;

// A `next` that ends the conversation
#define MODTALK_DONE 0xFF
// TAKE's `item`: whatever Link shows, looked at and never taken
#define MODTALK_ANY -1
// The game's own item prompt: Message_OpenText lights the C buttons, puts "Stop" on B and holds A and B off a moment
// for it (z_message.c), as for every person of the game's who asks to see something
#define MODTALK_TEXT_ITEM_PROMPT 0xFF
// SAY, ASK: the text the actor picked for this conversation (ModTalk_Pick), shown in the line's place: a game person's
// own line by day, form or mask, named by src/mod_game_texts.def (MOD_GAME_TEXT_*, mod_game_text.h), never a number.
// Only for SAY and ASK lines (a GIVE's `text` is its "got it" box, a TAKE's its question: the mod's own). A game line
// picked so is one box run that ends there: tools/kit.py new-game-text refuses one whose header names a next message
// or that ends in a choice (the game would go on, or ask, past where the kit reads it)
#define MODTALK_TEXT_PICKED 0xFFFE

typedef struct ModTalkLine {
    /* 0x0 */ u8 what;    // ModTalkDo
    /* 0x1 */ u8 next[3]; // The lines to go to (MODTALK_DONE: the end)
    /* 0x4 */ u16 text;   // SAY, ASK, TAKE: MOD_<FEATURE>_TEXT_* (tools/kit.py new-text)
    /* 0x6 */ s16 item;   // GIVE: GI_* or ITEM_MOD_*; TAKE: ITEM_*, ITEM_MOD_* or MODTALK_ANY; EVENT: its step
    /* 0x8 */ s16 price;  // PAY
    /* 0xA */ u8 cond;    // IF: a place in the actor's ModCond list
    /* 0xB */ u8 flag;    // FLAG: a place in its ModFlag list
} ModTalkLine; // size = 0xC

// What ModTalk_Update says
#define MODTALK_STATE_IDLE 0    // No conversation: offering one while Link is near and free
#define MODTALK_STATE_TALKING 1 // A conversation is on (a box up, an item on its way)
#define MODTALK_STATE_EVENT 2   // At an EVENT line: the actor's own step (ModTalk_Event), until ModTalk_Go
#define MODTALK_STATE_ENDED 3   // The frame it ended (idle from the next)

typedef struct ModTalk {
    /* 0x00 */ const ModTalkLine* lines;
    /* 0x04 */ const ModCond* conds;
    /* 0x08 */ ModFlag* flags;
    /* 0x0C */ u8 state;  // MODTALK_STATE_*
    /* 0x0D */ u8 line;   // The line it's on
    /* 0x0E */ u8 step;   // Where it is in that line (the kit's own)
    /* 0x0F */ u8 choice; // The answer to the last question (0 to 2)
    /* 0x10 */ s16 shown; // The item shown at the last TAKE (ITEM_NONE: none)
    /* 0x12 */ s16 timer; // Frames into its step
    /* 0x14 */ u8 go;     // ModTalk_Go was called (an EVENT line goes on)
    /* 0x15 */ u8 button; // The C button the item was shown on (EQUIP_SLOT_C_*)
    /* 0x16 */ u16 text;  // The box it showed last (the item prompt's, at a TAKE)
    /* 0x18 */ struct ModGive* give; // The actor's hold-up for the mod's items it gives (src/mod_give.h; the kit
                                     // included first), set after ModTalk_Init; NULL: given at once
    /* 0x1C */ u16 picked;           // The text a MODTALK_TEXT_PICKED line shows (ModTalk_Pick; 0 none picked)
} ModTalk; // size = 0x20

// The actor's own conversation begun at line `line`, without Link's A (the FLAGs before its first box set at once),
// the talk kit's two ways:
// - ModTalk_StartAt(talk, play, actor, line): its box opened by the actor as soon as Link's free of cutscenes and text,
//   wherever he is, as the game's minigame hosts call out to him (a minigame's result: its won or lost line, the
//   minigame's offer an ASK whose EVENT begins it), then run as any other. For a box over a moment Link's held in;
// - ModTalk_Call(talk, play, actor, line): Link called over, as the game's sword master calls him: Player's own talk
//   offered from MODTALK_RESUME_RANGE and taken up by Link himself (auto-accepted: no A), so he turns to the actor and
//   is held in a real talk. Player refuses it in the air or locked on to another actor: call once Link's free and on
//   his feet (ModLink_CanAct). An offer free Link hasn't taken in MODTALK_RESUME_FRAMES is given up (ModTalk_On false
//   again): what must be said is kept by the caller until its box is up, and called again. No voice ever takes it
//   (mod_voice.h: an auto-accepted offer is the person's own)
// Frames Link may be free with a talk offered to be taken up by himself (after a gift, an EVENT, a call) before it's
// given up, and how far off it's offered (the game's people's: the play test reads both)
#define MODTALK_RESUME_FRAMES 30
#define MODTALK_RESUME_RANGE 400.0f

// The text a MODTALK_TEXT_PICKED line shows (a MOD_GAME_TEXT_* plus what picks it: the day, the form, the mask), set
// by the actor while no conversation is on (every frame before ModTalk_Update, so its offer's first box is the one
// picked); a conversation keeps what it began with
#define ModTalk_Pick(talk, textId) ((talk)->picked = (textId))
// The EVENT line's step while the conversation waits at one, else -1
#define ModTalk_Event(talk) (((talk)->state == MODTALK_STATE_EVENT) ? (talk)->lines[(talk)->line].item : -1)
// The actor's step is done: the conversation goes on to the EVENT line's next[0] at its next ModTalk_Update
#define ModTalk_Go(talk) ((talk)->go = true)
// The answer to the last question (ASK): 0 to 2
#define ModTalk_Choice(talk) ((talk)->choice)
// Whether a conversation is on (talking, or at an EVENT line)
#define ModTalk_On(talk) (((talk)->state == MODTALK_STATE_TALKING) || ((talk)->state == MODTALK_STATE_EVENT))
// At the game's item prompt (TEXT_STATE_PAUSE_MENU), what Link showed: the item on the C button he pressed, the mod's
// own included (asked of the item registry first, never through Player's table: Player isn't touched, and his table
// refuses the mod's items), ITEM_NONE while he hasn't, -1 when he closed it (A or B) or pressed an empty button. A
// TAKE line asks it; it's there for an actor's own EVENT step too (src/kit/mod_talk.inc.c). While it's asked, A, B and
// the C buttons are the input arbiter's MODINPUT_OWNER_TALK_SHOW's (claimed, its presses read through the arbiter)
#define ModTalk_Shown(play) ModTalk_ShownOn((play), NULL)

// ---------------------------------------------------------------------------------------------------------------------
// Tatl, on any actor (mod_boss_show.h, which mod_event.h includes: a boss calls them ModBoss_SetTatlHint and
// ModBoss_TatlCallOut, mod_boss_names.h)
// - ModTatl_SetHint(actor, hint): her C-up hint on the actor while Link targets it: MOD_<FEATURE>_HINT_* (tools/kit.py
//   new-text --tatl-hint: the next hint id from 0x65, its message 0x1900 plus it), or TATL_HINT_ID_NONE. Needs
//   ACTOR_FLAG_ATTENTION_ENABLED;
// - ModTatl_Say(play, text): she speaks up by herself (Link on the ground, in the water or on Epona, doing nothing
//   else): every frame until it's true (the request lasts a frame). A Tatl box: tools/kit.py new-text --tatl

#endif
