#ifndef MOD_VOICE_H
#define MOD_VOICE_H

#include "ultra64.h"
#include "mod_event.h"

struct Actor;
struct PlayState;
struct Player;

/**
 * Mod: a game person's talk (z_mod_voice.c). Where a person of the game's says something of the mod's (a line when Link
 * has one of its items, a squashed person's filler, a whole conversation of the mod's in place of theirs), no line of
 * the patch is that person's: Player's one line (Player_ActionHandler_Talk, where Link accepts an offer on A) asks the
 * dispatcher's onTalk point whom he talks to, and each onTalk row may claim the person, filling a ModSay. The first
 * claim wins: a voice is spawned (ovl_En_Voice, an invisible person of the mod's at the person's focus, on the
 * conversation kit), Player talks to it, and it says the line (or runs the table) and, for a line said first, hands
 * Link back to the person, whose own talk then begins as when it calls out to him. With no claim, or no room for the
 * voice, Link talks to the person as ever.
 *
 * The person's fields are written only as changes the kit owns and puts back: the hand-back's
 * ACTOR_FLAG_TALK_OFFER_AUTO_ACCEPTED (set only when it's clear, cleared only by the kit that set it), its stillness
 * while a voice speaks for it (ModActor_Freeze, topped up every frame and let go as the voice goes, so a person on a
 * path doesn't walk off), and a standing voice's hold on its attention (ATTENTION_ENABLED cleared while the voice
 * stands, so Z locks onto the voice, and put back as it goes). To the person, the voice's talk is an offer not taken
 * that frame, and the hand-back an offer auto-accepted: both happen to every person of the game's all the time.
 *
 * A talk is taken (the rows asked) only when nothing of the game's depends on it (ModVoice_MayTake): Link's own A on an
 * offer of the person's (never the C-up to Tatl, a cutscene offer, textId 0xFFFF, an item shown or a talk going on
 * after one, a person calling out to Link, a hand-back), no cutscene, text, fight, a time stop, scene change, Epona or
 * wheel. A person that can't offer itself (frozen, held, squashed) is talked to through ModVoice_Stand.
 *
 * The rows (z_mod_hooks.c), asked in order: the squash's (a squashed person's filler), the item registry's (the
 * reactions, mod_reactions.def), the voice module's own (a whole conversation: mod_voices.def).
 */

// How a row's line is said (ModSay's `how`)
#define MODSAY_NONE 0        // Not claimed
#define MODSAY_ENDS 1        // The line, and the talk ends there (theirs not begun)
#define MODSAY_THEN_THEIRS 2 // The line, then their own talk, as if A were pressed again (the hand-back)
#define MODSAY_TABLE 3       // A whole conversation of the mod's instead of theirs: mod_voices.def's line `voice`
                             // (which may end in EVENT MODVOICE_STEP_THEIRS to hand back after it)

// What an onTalk row hands over
typedef struct ModSay {
    /* 0x0 */ u16 text;     // ENDS, THEN_THEIRS: its box (a define of tools/kit.py new-text, a plain box)
    /* 0x2 */ u8 how;       // MODSAY_*
    /* 0x3 */ u8 voice;     // TABLE: MODVOICE_<NAME>, its place in mod_voices.def
    /* 0x4 */ ModFlag flag; // ENDS, THEN_THEIRS: set once its box has been read (MOD_FLAG_NONE: none), a "said once"
                            // line: a place flag, a week event row, or a bit a module keeps in RAM (MOD_FLAG_RAM)
} ModSay; // size = 0x8

// A voices table's EVENT step (its only one): hand Link back to the person once the table's talk is over
#define MODVOICE_STEP_THEIRS 1

// What Link must be free of for a talk to be taken, and for a standing voice to offer (ModLink_CanAct)
#define MODVOICE_LINK_NEEDS                                                                                  \
    (MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT | MOD_LINK_HAS_CONTROLS | MOD_LINK_NOT_EPONA | MOD_LINK_NOT_DRIVING | \
     MOD_LINK_NO_FIGHT | MOD_LINK_TIME_MOVES | MOD_LINK_NO_TRANSITION)

// What a voice is spawned for (ModVoice_Take)
#define MODVOICE_NONE 0   // Nothing: it was spawned by no one (it kills itself)
#define MODVOICE_SPEAKS 1 // Link has accepted the person's offer: it speaks now
#define MODVOICE_STANDS 2 // It stands at a person that can't offer, offering for it (ModVoice_Stand)

// The voices' tables (mod_voices.def): MODVOICE_<NAME>, a line's place
typedef enum ModVoiceId {
#define MOD_VOICE(name, person, when) MODVOICE_##name,
#include "mod_voices.def"
#undef MOD_VOICE
    MODVOICE_MAX
} ModVoiceId;

// Who Link talks to: the person a voice speaks for (while it's still there), or `talkActor` itself (any actor, NULL
// too). What notes or leaves alone whom Link talks to asks it (the boss kit's talk note, telekinesis, the gathering)
struct Actor* ModVoice_Person(struct Actor* talkActor);
// Whether Link is between a voice's line and the person's own talk (the hand-back pending): still talking, for a note
s32 ModVoice_HandingBack(void);
// A person that can't offer itself (frozen, held, squashed): a voice stands at it offering `say` (MODSAY_ENDS or
// _TABLE) for it, as long as this is asked, every frame, from whoever keeps the person so (it lapses two frames after
// the last ask, never while its talk is on). It takes the person's attention while it stands (Z locks onto the voice;
// the person's own put back as it goes). One at a time: the nearest asking to Link
void ModVoice_Stand(struct PlayState* play, struct Actor* person, const ModSay* say);

// The voice's own (ovl_En_Voice), from its Init: what it was spawned for (MODVOICE_*), its line and its person, the
// pending slot emptied
s32 ModVoice_Take(ModSay* say, struct Actor** person);
// From the voice's update, while it stands: whether it's still wanted (asked within the last two frames, its person
// the one asked for)
s32 ModVoice_StillWanted(struct Actor* voice, struct Actor* person);
// From the voice, its talk over: Link handed back to `person`, whose own talk begins as when it calls out to him (its
// auto-accepted offer; nothing for a person gone, held, frozen or already calling out)
void ModVoice_HandBack(struct PlayState* play, struct Actor* person);

// The dispatcher's: Player's line (ModHooks_TalkStart) asks whether a talk may be taken (ModVoice_MayTake) and has a
// claim's voice spawned (ModVoice_Speak: the voice, or NULL with no room, or nothing to say); the voice row's
// scene start, post (the hand-back's flag let go) and onTalk (mod_voices.def's lines)
s32 ModVoice_MayTake(struct PlayState* play, struct Actor* person);
struct Actor* ModVoice_Speak(struct PlayState* play, struct Actor* person, const ModSay* say);
void ModVoice_OnSceneStart(struct PlayState* play);
void ModVoice_Post(struct PlayState* play, struct Player* player);
s32 ModVoice_OnTalk(struct PlayState* play, struct Actor* person, ModSay* say);

#endif
