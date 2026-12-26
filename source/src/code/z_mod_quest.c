/*
 * File: z_mod_quest.c
 * Description: Mod - the quest log (see mod_quest.h): the quests' lines, their steps in the save, the notice as one
 * moves on, and the journal
 */

#include "global.h"
#include "libc/assert.h"
#include "zelda_arena.h"
#include "mod_quest.h"
#include "mod_save.h"
#include "mod_hud.h"
#include "mod_input.h"

typedef struct ModQuestLine {
    u8 keep;  // MODQUEST_KEEP or MODQUEST_CYCLE
    u8 steps; // 1 to MODQUEST_STEPS_MAX
    u16 text; // Its first step's message
} ModQuestLine;

static const ModQuestLine sQuests[] = {
#define MOD_QUEST(quest, keep, text, steps) { keep, steps, text },
#include "mod_quests.def"
#undef MOD_QUEST
    { 0, 0, 0 }, // (The end: C89 wants a table to have something in it)
};

// The save has a nibble for each line (modSave.questSteps), and fits every step and MODQUEST_DONE
static_assert(MOD_QUEST_COUNT <= MOD_QUEST_MAX, "mod_quests.def has more lines than modSave.questSteps has nibbles");
static_assert(2 * sizeof(gSaveContext.save.saveInfo.modSave.questSteps) == MOD_QUEST_MAX,
              "modSave.questSteps has a nibble for each of MOD_QUEST_MAX lines");
static_assert(MODQUEST_STEPS_MAX < MODQUEST_DONE, "a step past every line's last is done");
// The area's size never changes: everything after it in the save would move
static_assert(sizeof(ModSave) == 0x54, "SaveInfo.modSave is 0x54 bytes (mod_save.h)");

// The notice: how long it shows, and the frames it's kept after it's last drawn (the frame before can still be being
// drawn from it while the next is built), before it's let go
#define NOTICE_FRAMES 50
#define NOTICE_KEPT 2
// Where: mod_quest.h's MODQUEST_NOTICE_X and _Y
#define NOTICE_SIZE (MODHUD_HINT_WIDTH * MODHUD_HINT_HEIGHT)

// The notice's texture, in the ROM only (src/static/mod_quest_static.c): only its address is taken, for where it is in
// the file
extern u64 gModQuestNoticeTex[];
DECLARE_SEGMENT(mod_quest_static)
DECLARE_ROM_SEGMENT(mod_quest_static)

// The notice read into the actors' heap while it shows (NULL: not), and the frames it has left
static void* sNotice;
static s16 sNoticeTimer;
// The journal: open, and the quest whose box is up (-1: its "none" box)
static u8 sJournalOpen;
static s8 sJournalQuest;

s32 ModQuest_Step(s32 quest) {
    if ((quest < 0) || (quest >= MOD_QUEST_COUNT)) {
        return 0;
    }
    return (gSaveContext.save.saveInfo.modSave.questSteps[quest >> 1] >> ((quest & 1) * 4)) & 0xF;
}

static void ModQuest_SetStep(s32 quest, s32 step) {
    u8* nibbles = &gSaveContext.save.saveInfo.modSave.questSteps[quest >> 1];
    s32 shift = (quest & 1) * 4;

    *nibbles = (*nibbles & ~(0xF << shift)) | ((step & 0xF) << shift);
}

s32 ModQuest_Done(s32 quest) {
    return (quest >= 0) && (quest < MOD_QUEST_COUNT) && (ModQuest_Step(quest) > sQuests[quest].steps);
}

s32 ModQuest_Advance(PlayState* play, s32 quest, s32 step) {
    if ((quest < 0) || (quest >= MOD_QUEST_COUNT) || (step <= ModQuest_Step(quest))) {
        return false;
    }
    // Past its last step: done
    if (step > sQuests[quest].steps) {
        step = MODQUEST_DONE;
        if (ModQuest_Step(quest) == MODQUEST_DONE) {
            return false;
        }
    }
    ModQuest_SetStep(quest, step);
    // The game's notebook jingle, and the notice: its texture read in from the ROM as it starts (in the actors' heap:
    // with none to spare, only the jingle)
    Audio_PlaySfx(NA_SE_SY_SCHEDULE_WRITE);
    if (sNotice == NULL) {
        sNotice = ZeldaArena_Malloc(NOTICE_SIZE);
        if (sNotice != NULL) {
            DmaMgr_RequestSync(sNotice,
                               SEGMENT_ROM_START(mod_quest_static) +
                                   ((uintptr_t)gModQuestNoticeTex - (uintptr_t)SEGMENT_START(mod_quest_static)),
                               NOTICE_SIZE);
        }
    }
    sNoticeTimer = NOTICE_FRAMES + NOTICE_KEPT;
    return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The journal

// The first quest under way after `from` (-1: from the first), or -1
static s32 ModQuest_NextOpen(s32 from) {
    s32 quest;
    s32 step;

    for (quest = from + 1; quest < MOD_QUEST_COUNT; quest++) {
        step = ModQuest_Step(quest);
        if ((step >= 1) && (step <= sQuests[quest].steps)) {
            return quest;
        }
    }
    return -1;
}

// A quest's message for where it is
static u16 ModQuest_Text(s32 quest) {
    return sQuests[quest].text + ModQuest_Step(quest) - 1;
}

s32 ModQuest_ShowJournal(PlayState* play) {
    s32 first;

    if (sJournalOpen || (Message_GetState(&play->msgCtx) != TEXT_STATE_NONE)) {
        return false;
    }
    first = ModQuest_NextOpen(-1);
    // No actor: the box's place is its header's
    Message_StartTextbox(play, (first >= 0) ? ModQuest_Text(first) : MOD_QUEST_TEXT_NONE, NULL);
    sJournalQuest = first;
    sJournalOpen = true;
    return true;
}

/**
 * While the journal's open: Link stands still (Player gets no buttons and no stick), and A at the end of a quest's
 * box goes on to the next quest's, before the game's own text update would close it (Player's update, and so this,
 * comes first in a frame). B closes it, the game's way, and so does A on the last
 */
static void ModQuest_UpdateJournal(PlayState* play) {
    s32 next;

    if (Message_GetState(&play->msgCtx) == TEXT_STATE_NONE) {
        // Closed (by B, by A on the last, or by something else)
        sJournalOpen = false;
        return;
    }
    ModInput_Take(MODINPUT_BUTTONS | MODINPUT_STICK, MODINPUT_OWNER_JOURNAL);
    if ((Message_GetState(&play->msgCtx) != TEXT_STATE_DONE) || !ModInput_Pressed(MODINPUT_OWNER_JOURNAL, BTN_A) ||
        (sJournalQuest < 0)) {
        return;
    }
    next = ModQuest_NextOpen(sJournalQuest);
    if (next >= 0) {
        Audio_PlaySfx(NA_SE_SY_MESSAGE_PASS);
        Message_ContinueTextbox(play, ModQuest_Text(next));
        sJournalQuest = next;
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// The dispatcher's row

void ModQuest_OnSceneStart(PlayState* play) {
    // The actors' heap is a new one (the notice's memory went with the old), and a box doesn't outlive its scene
    sNotice = NULL;
    sNoticeTimer = 0;
    sJournalOpen = false;
}

void ModQuest_OnCycleReset(void) {
    s32 quest;

    // A cycle's quest is begun again (a loaded file's are its own: this runs before it's read in)
    for (quest = 0; quest < MOD_QUEST_COUNT; quest++) {
        if (sQuests[quest].keep == MODQUEST_CYCLE) {
            ModQuest_SetStep(quest, 0);
        }
    }
}

void ModQuest_FrameInput(PlayState* play, Player* player, void* input) {
    if ((sNoticeTimer > 0) && (--sNoticeTimer == 0) && (sNotice != NULL)) {
        ZeldaArena_Free(sNotice);
        sNotice = NULL;
    }
    if (sJournalOpen) {
        ModQuest_UpdateJournal(play);
    }
}

void ModQuest_DrawHud(PlayState* play) {
    u8 alpha;

    if ((sNotice == NULL) || (sNoticeTimer <= NOTICE_KEPT) || IS_PAUSED(&play->pauseCtx)) {
        return;
    }
    // Fading out over its last ten frames
    alpha = (sNoticeTimer - NOTICE_KEPT >= 10) ? 255 : (sNoticeTimer - NOTICE_KEPT) * 25;
    ModHud_Hint(play, &sNotice, sNotice, MODQUEST_NOTICE_X, MODQUEST_NOTICE_Y, 255, 230, 140, alpha);
}

/**
 * The journal's C button, pressed with Link free enough (its line in mod_items.def: the fight rule, where, and what it
 * needs of him, tested first): the journal opened, each quest under way a box (or the box saying none is). True when
 * it opened; false (a box up already, or the journal open) plays the error sound
 */
s32 ModQuest_UseJournal(PlayState* play, Player* player, s32 btn) {
    return ModQuest_ShowJournal(play);
}
