#ifndef Z_EN_VOICE_H
#define Z_EN_VOICE_H

#include "global.h"
#include "mod_talk.h"
#include "mod_voice.h"

struct EnVoice;

// What it's doing (EnVoice's `phase`)
#define ENVOICE_TALK 0   // MODVOICE_SPEAKS: its talk on (Player was handed it as he took the person's offer)
#define ENVOICE_STAND 1  // MODVOICE_STANDS: offering for a person that can't, as long as it's asked (ModVoice_Stand)
#define ENVOICE_LINGER 2 // Its talk over: waiting for Player to be done with it, then gone (and Link handed back)

typedef struct EnVoice {
    /* 0x000 */ Actor actor;
    /* 0x144 */ ModTalk talk;
    /* 0x160 */ ModTalkLine lines[3]; // A line said first or instead (ENDS, THEN_THEIRS): its box, its flag, the end
    /* 0x184 */ ModFlag flags[1];     // Its "said" flag (ModSay's)
    /* 0x188 */ ModSay say;           // What it was spawned for (ModVoice_Take)
    /* 0x190 */ Actor* person;        // Whom it speaks for (NULL once it's gone)
    /* 0x194 */ s16 personId;         // Its id, as it was (ModActor_Alive)
    /* 0x196 */ s16 timer;            // Frames into its phase
    /* 0x198 */ u8 kind;              // MODVOICE_SPEAKS or _STANDS
    /* 0x199 */ u8 phase;             // ENVOICE_*
    /* 0x19A */ u8 theirs;            // Link handed back to the person once its talk is over (MODVOICE_STEP_THEIRS)
    /* 0x19B */ u8 attention;         // STANDS: the person's attention taken (put back as it goes)
    /* 0x19C */ u8 held;              // SPEAKS: the person held still by it (let go as it goes)
} EnVoice; // size = 0x1A0

#endif
