#ifndef MOD_QUEST_H
#define MOD_QUEST_H

#include "ultra64.h"

struct PlayState;
struct Player;

/**
 * Mod: the quest log (z_mod_quest.c), the mod's own Bombers' Notebook. Each quest is a line of mod_quests.def (append
 * only: its place is its slot in the save), with its steps, a message each. Where a quest is, is a nibble of the save
 * (SaveInfo.modSave.questSteps): 0 not begun, 1 to its line's steps under way at that step, MODQUEST_DONE done. A
 * MODQUEST_CYCLE quest is begun again each cycle (the Song of Time and a moon crash put it back at 0), a MODQUEST_KEEP
 * one stays where it is.
 *
 * - ModQuest_Advance(play, quest, step): the quest moves on to `step` (1 to its steps, or MODQUEST_DONE: anything past
 *   its last step is done), with the game's notebook jingle and a notice on the HUD. Only forward: false, and nothing
 *   happens, if it's there already or further on (so asking again every frame is the same as asking once).
 * - ModQuest_Step(quest), ModQuest_Done(quest): where it is.
 * - ModQuest_ShowJournal(play): the journal, for a pouch item's C button (tools/kit.py new-item JOURNAL, its use
 *   calling this): each quest under way, its step's message, a box each in the log's order (A the next, B closes;
 *   A on the last closes it), or one box saying there's none. Link stands still while it's open. False when a text
 *   box is already up.
 *
 * A time stop wins: a quest moves on only from what advances it (an actor's update, frozen with it); the
 * journal is Link's own, read in stopped time too. The game's own Bombers' Notebook is the game's (its people, photos
 * and pages are fixed tables of its own): the quest log is the mod's.
 */

#define MODQUEST_KEEP 0  // Kept through the Song of Time
#define MODQUEST_CYCLE 1 // Begun again each cycle

#define MODQUEST_STEPS_MAX 14 // A line's steps: 1 to this
#define MODQUEST_DONE 15      // Every quest's step once it's done (past its last)
#define MOD_QUEST_MAX 16      // Lines: a nibble each in the save (modSave.questSteps), the last kept for the trial
#define MOD_QUEST_NONE -1     // No quest (what a minigame of the template's belongs to, until it's given one)

// A ModFlag of kind MOD_FLAG_QUEST (mod_boss_spawn.h): `quest` (MOD_QUEST_*) at `step` (1 to its steps, or
// MODQUEST_DONE) or further on. Asked by a table (a place line's condition, a talk's IF), and set by one (a talk's
// FLAG: the quest moved on to it)
#define MOD_QUEST_FLAG(quest, step) ((u16)(((quest) << 4) | ((step) & 0xF)))

// The quests' names, MOD_QUEST_*, from their lines
typedef enum ModQuestId {
#define MOD_QUEST(quest, keep, text, steps) quest,
#include "mod_quests.def"
#undef MOD_QUEST
    MOD_QUEST_COUNT
} ModQuestId;

// The notice a step's begun or a quest's done (a hint strip, MODHUD_HINT_WIDTH by MODHUD_HINT_HEIGHT): in the screen's
// middle, under the HUD's top band (the hearts, the magic meter, the B, A and C buttons, drawn after the hints and over
// them, down to about y 68) and under where a timer starts (115, 80: the clock and its digits to about y 98, as one
// comes on with a minigame's notice), above the other hints (x 22, from y 128). The play test reads them
#define MODQUEST_NOTICE_X ((SCREEN_WIDTH - MODHUD_HINT_WIDTH) / 2)
#define MODQUEST_NOTICE_Y 104

s32 ModQuest_Step(s32 quest);
s32 ModQuest_Done(s32 quest);
s32 ModQuest_Advance(struct PlayState* play, s32 quest, s32 step);
s32 ModQuest_ShowJournal(struct PlayState* play);

// The dispatcher's row: the notice and the journal gone with the scene, the cycle's quests begun again, the journal's
// boxes taken on from one to the next (and Link kept still under them), the notice drawn
void ModQuest_OnSceneStart(struct PlayState* play);
void ModQuest_OnCycleReset(void);
void ModQuest_FrameInput(struct PlayState* play, struct Player* player, void* input);
void ModQuest_DrawHud(struct PlayState* play);

// Its text (assets/text/mod_message_data.h)
#define MOD_QUEST_TEXT_NONE 0x3EF0 // The journal with no quest under way (ModQuest_ShowJournal)
#define MOD_JOURNAL_TEXT_GOT 0x3E18 // The journal: held up as it's given

// The item registry (z_mod_item.c): the journal's C button was pressed, with Link free enough (its line in
// mod_items.def): the journal opened. True when it was
s32 ModQuest_UseJournal(struct PlayState* play, struct Player* player, s32 btn);

#endif
