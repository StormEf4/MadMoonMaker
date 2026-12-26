#ifndef MOD_GAME_TEXT_H
#define MOD_GAME_TEXT_H

/**
 * Mod: the game's own lines by name (src/mod_game_texts.def). MOD_GAME_TEXT_<NAME> is its line's first message; a
 * line of several is picked by what picks it in the game (MOD_GAME_TEXT_<NAME> + 2 x the day...), as its comment in
 * the def says. A remake shows one with a talk's MODTALK_TEXT_PICKED line, after ModTalk_Pick (src/mod_talk.h): a game
 * person's own words, his by day, form or mask, never copied into the repo and never a number in the mod's code
 * (tools/check_game_text_ids.py). Defines only: no bytes.
 */

typedef enum ModGameText {
#define MOD_GAME_TEXT(name, actor, firstId, count) MOD_GAME_TEXT_##name = (firstId),
#include "mod_game_texts.def"
#undef MOD_GAME_TEXT
    MOD_GAME_TEXT_ENUM_END // (The end: C89 wants an enum to have something in it)
} ModGameText;

#endif
