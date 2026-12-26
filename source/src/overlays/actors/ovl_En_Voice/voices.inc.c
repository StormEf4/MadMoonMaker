/*
 * The voices' tables: a whole conversation of the mod's said instead of a game person's own, one per line of
 * src/mod_voices.def, in its order (see mod_voice.h). Each is the conversation kit's (mod_talk.h): its lines, its
 * tests (IF's ModCond list) and its flags (FLAG's ModFlag list), named sVoice<Name>Lines, _Conds and _Flags. A table
 * may end in an EVENT MODVOICE_STEP_THEIRS (the only step a voice has): Link handed back to the person once it's over,
 * whose own talk then begins. tools/kit.py new-voice writes a new one above the marker from
 * tools/templates/voice_table.c.in (its texts new-text's, its "said" flag a cycle place flag); tools/check_voices.py
 * checks each line has its table and each table's steps. Part of ovl_En_Voice: loaded only while a voice speaks.
 */

// A voice's table, as the kit runs it
typedef struct EnVoiceTable {
    const ModTalkLine* lines;
    const ModCond* conds; // NULL: none
    ModFlag* flags;       // NULL: none
} EnVoiceTable;

// (tools/kit.py new-voice: a new table goes above this line)

// One per line of mod_voices.def, in its order: MODVOICE_<NAME> is its place. A sentinel row ends it (C89 wants the
// table to hold one line)
static const EnVoiceTable sVoiceTables[] = {
#define MOD_VOICE(name, person, when) { sVoice##name##Lines, sVoice##name##Conds, sVoice##name##Flags },
#include "mod_voices.def"
#undef MOD_VOICE
    { NULL, NULL, NULL },
};
