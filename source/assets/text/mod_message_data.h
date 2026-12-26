/*
 * The mod's own messages, in the 0x3Exx range (their ids are defined in each feature's header, as MOD_*_TEXT_*).
 * The game's text table, assets/text/message_data.h, includes this file once, just before its last two messages.
 *
 * Text format: a box is four lines and BOX_BREAK starts a new one; a line is no wider than the game's own widest in
 * its box (tools/textkit.py measures it with the font's widths: 201 px in the plain box, 194 in Tatl's), which
 * scripts/check.sh checks. Keep to the characters the game's font has. A Tatl box uses HEADER(0x0200, ...) with DEFINE_MESSAGE(id, 0x02, 0x00, ...).
 */

// MOD_BOSS_TEXT_CONTINUE: the boss kit's continue choice, after a game over back at a fight's start (z_mod_boss.c).
// The game's two-choice box: the question on the first line, the choices (in green) on the two after it; the first
// is choiceIndex 0
DEFINE_MESSAGE(0x3E44, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Where will you start again?\n"
TWO_CHOICE COLOR_GREEN "Back into the fight\nWhere I came in" COLOR_DEFAULT
)
)

// Mod: the boss kit's own lines (mod_boss_show.h). MOD_BOSS_TEXT_TAUNT: a boss's taunt mid-fight (ModBoss_Say), at the
// top of the screen (HEADER(0x0010, ...)), closing itself (FADE)
DEFINE_MESSAGE(0x3E45, 0x00, 0x00,
MSG(
HEADER(0x0010, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Is that all you've got?"
FADE(40)
)
)

// MOD_BOSS_TEXT_TATL_STOMP: Tatl, speaking up by herself (ModBoss_TatlCallOut) the first time a boss rises to stomp
DEFINE_MESSAGE(0x3E46, 0x02, 0x00,
MSG(
HEADER(0x0200, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Watch out! When it rises\nup like that, it's about\nto stomp the ground!"
BOX_BREAK
"Jump over the shockwave,\nor get your guard up!"
)
)

// MOD_BOSS_HINT_CORE: Tatl's C-up hint on a boss (ModBoss_SetTatlHint), the message 0x1900 plus the hint id
DEFINE_MESSAGE(0x1965, 0x02, 0x00,
MSG(
HEADER(0x0200, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"That glowing core on top of it...\nThat's got to be its weak spot!\nHit it there!"
)
)

// The journal with no quest under way (ModQuest_ShowJournal): MOD_QUEST_TEXT_NONE (src/mod_quest.h). (Its id is from
// the range's end, 0x3EF0: Wave 6's parts were built side by side, and new-text gives each the first free id)
DEFINE_MESSAGE(0x3EF0, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"There's nothing in your journal yet."
)
)

// The Developer Kit's menu, One hit kills off: MOD_DEV_TEXT_ONE_HIT_KILL_OFF (src/mod_dev.h)
DEFINE_MESSAGE(0x3E03, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Dev Kit - One hit kills: OFF\n"
THREE_CHOICE COLOR_GREEN "Turn it on\nNext tool\nClose" COLOR_DEFAULT
)
)

// The Developer Kit's menu, One hit kills on: MOD_DEV_TEXT_ONE_HIT_KILL_ON (src/mod_dev.h)
DEFINE_MESSAGE(0x3E04, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Dev Kit - One hit kills: ON\n"
THREE_CHOICE COLOR_GREEN "Turn it off\nNext tool\nClose" COLOR_DEFAULT
)
)

// The Developer Kit's menu, Boss blows off: MOD_DEV_TEXT_BOSS_BLOWS_OFF (src/mod_dev.h)
DEFINE_MESSAGE(0x3E07, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Dev Kit - Boss blows: OFF\n"
THREE_CHOICE COLOR_GREEN "Turn it on\nNext tool\nClose" COLOR_DEFAULT
)
)

// The Developer Kit's menu, Boss blows on: MOD_DEV_TEXT_BOSS_BLOWS_ON (src/mod_dev.h)
DEFINE_MESSAGE(0x3E08, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Dev Kit - Boss blows: ON\n"
THREE_CHOICE COLOR_GREEN "Turn it off\nNext tool\nClose" COLOR_DEFAULT
)
)

// The Developer Kit's menu, All blades off: MOD_DEV_TEXT_ALL_BLADES_OFF (src/mod_dev.h)
DEFINE_MESSAGE(0x3E13, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Dev Kit - All blades: OFF\n"
THREE_CHOICE COLOR_GREEN "Turn it on\nNext tool\nClose" COLOR_DEFAULT
)
)

// The Developer Kit's menu, All blades on: MOD_DEV_TEXT_ALL_BLADES_ON (src/mod_dev.h)
DEFINE_MESSAGE(0x3E14, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Dev Kit - All blades: ON\n"
THREE_CHOICE COLOR_GREEN "Turn it off\nNext tool\nClose" COLOR_DEFAULT
)
)

// The Developer Kit's menu, Head marker off: MOD_DEV_TEXT_HEAD_MARKER_OFF (src/mod_dev.h)
DEFINE_MESSAGE(0x3E15, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Dev Kit - Head marker: OFF\n"
THREE_CHOICE COLOR_GREEN "Turn it on\nNext tool\nClose" COLOR_DEFAULT
)
)

// The Developer Kit's menu, Head marker on: MOD_DEV_TEXT_HEAD_MARKER_ON (src/mod_dev.h)
DEFINE_MESSAGE(0x3E16, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Dev Kit - Head marker: ON\n"
THREE_CHOICE COLOR_GREEN "Turn it off\nNext tool\nClose" COLOR_DEFAULT
)
)

// The journal: held up as it's given: MOD_JOURNAL_TEXT_GOT (src/mod_quest.h)
DEFINE_MESSAGE(0x3E18, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"You got the " COLOR_RED "Journal" COLOR_DEFAULT "!\nYour quests are written in it."
BOX_BREAK
"Equip it to a C Button and press it\nto read each quest under way."
)
)

// MOD_FOREIGN_TEXT_NEEDS_OOT (src/mod_foreign.h)
DEFINE_MESSAGE(0x3E6B, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"This needs pieces of Ocarina of\nTime, filled from your own ROM by\nthe mod's patcher."
)
)

// The Developer Kit's menu, All songs off: MOD_DEV_TEXT_ALL_SONGS_OFF (src/mod_dev.h)
DEFINE_MESSAGE(0x3E87, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Dev Kit - All songs: OFF\n"
THREE_CHOICE COLOR_GREEN "Turn it on\nNext tool\nClose" COLOR_DEFAULT
)
)

// The Developer Kit's menu, All songs on: MOD_DEV_TEXT_ALL_SONGS_ON (src/mod_dev.h)
DEFINE_MESSAGE(0x3E88, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"Dev Kit - All songs: ON\n"
THREE_CHOICE COLOR_GREEN "Turn it off\nNext tool\nClose" COLOR_DEFAULT
)
)

// the kit's notice: Super Mario 64's pieces absent: MOD_FOREIGN_TEXT_NEEDS_SM64 (src/mod_foreign.h)
DEFINE_MESSAGE(0x3EDD, 0x00, 0x00,
MSG(
HEADER(0x0000, 0xFE, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF)
"This needs pieces of Super Mario\n64, filled from your own ROM by\nthe mod's patcher."
)
)
