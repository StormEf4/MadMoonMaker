#ifndef Z_EN_MAKER_PERSON_H
#define Z_EN_MAKER_PERSON_H

#include "global.h"
#include "mod_maker.h"
#include "mod_boss.h" // The flags (ModBossFlag, MOD_FLAG_*) and conditions (ModCond)
#include "mod_talk.h"
#include "mod_anim.h"
#include "mod_schedule.h"
#include "mod_shop.h"
#include "mod_give.h"
#include "mod_maker_model.h"
// Its texts' and Tatl's hint's ids, as tools/kit.py new-actor and new-text gave them (maker/runtime/parts/people.py)
#include "z_en_maker_person_texts.h"
#include "overlays/actors/ovl_En_Maker_Cutscene/z_en_maker_cutscene.h"

/**
 * The Zelda maker's general person (maker/README.md, "People"): its look, its talk, its hours and its shop are its
 * records in the maker's pool (mod_maker.h), written by makerkit from a project, so a new person needs no compiler. Its
 * params are its record's index in MOD_MAKER_TABLE_PEOPLE; the record names its talk's lines (MOD_MAKER_TABLE_TALKS),
 * its hours (_HOURS) and its stock (_SHOPS) as spans of their tables. At Init they're made into the kit's own lines
 * (as the core makes place records into ModPlaceLines): a conversation of ModTalkLines (mod_talk.h), a ModSchedule
 * (mod_schedule.h) and a ModShop (mod_shop.h), in the instance's own memory.
 */

// Its looks: the game's own people (and a signpost), each its object, skeleton and idle animation by symbol from the
// decomp's object headers (z_en_maker_person.c's sLooks, in this order). A look's object is in its room's object list
// (makerkit puts it there) or asked for (ModObject_Request)
#define EN_MAKER_PERSON_LOOK_MAN 0       // A carpenter of Clock Town (En_Daiku's)
#define EN_MAKER_PERSON_LOOK_WOMAN 1     // A woman of Clock Town (En_Ah's)
#define EN_MAKER_PERSON_LOOK_CHILD 2     // A child, Romani of the ranch (En_Ma4's)
#define EN_MAKER_PERSON_LOOK_OLD_WOMAN 3 // The bomb shop's old lady (En_Baba's)
#define EN_MAKER_PERSON_LOOK_GORON 4     // A Goron (En_Go's)
#define EN_MAKER_PERSON_LOOK_ZORA 5      // A Zora (En_Zo's)
#define EN_MAKER_PERSON_LOOK_DEKU 6      // A business scrub (En_Akindonuts')
#define EN_MAKER_PERSON_LOOK_SCHOLAR 7   // The marine researcher (En_Mk's)
#define EN_MAKER_PERSON_LOOK_SIGN 8      // A signpost (En_Kanban's): read with A, never turns
#define EN_MAKER_PERSON_LOOKS 9
#define EN_MAKER_PERSON_LOOK_MODEL 0x40  // Any of the game's models (its record's `model`: mod_maker_model.h)

#define EN_MAKER_PERSON_OBJECT_MAN OBJECT_DAIKU
#define EN_MAKER_PERSON_OBJECT_WOMAN OBJECT_AH
#define EN_MAKER_PERSON_OBJECT_CHILD OBJECT_MA1
#define EN_MAKER_PERSON_OBJECT_OLD_WOMAN OBJECT_BBA
#define EN_MAKER_PERSON_OBJECT_GORON OBJECT_OF1D_MAP
#define EN_MAKER_PERSON_OBJECT_ZORA OBJECT_ZO
#define EN_MAKER_PERSON_OBJECT_DEKU OBJECT_DNT
#define EN_MAKER_PERSON_OBJECT_SCHOLAR OBJECT_MK
#define EN_MAKER_PERSON_OBJECT_SIGN OBJECT_KANBAN

// Its looks' talking animations: the game's own for each skeleton, by symbol (from the decomp's object headers, which
// z_en_maker_person.c includes), played while a talk is on and the look's idle again after (sLooks'; the play test
// reads them here, by name, and finds them in the build's ELF)
#define EN_MAKER_PERSON_TALK_MAN object_daiku_Anim_00D328        // The carpenter's stance as Mutoh's men talk (En_Daiku2)
#define EN_MAKER_PERSON_TALK_WOMAN object_ah_Anim_000968         // En_Ah's talking loop (its ENAH_ANIM_3)
#define EN_MAKER_PERSON_TALK_CHILD gRomaniLookAroundAnim          // Romani looking about (En_Ma4's)
#define EN_MAKER_PERSON_TALK_OLD_WOMAN gBombShopLadySwayAnim      // The bomb shop lady's sway (En_Baba's)
#define EN_MAKER_PERSON_TALK_GORON gGoronStandingHandTappingAnim // A Goron tapping his hands (En_Go's)
#define EN_MAKER_PERSON_TALK_ZORA gZoraBobHandAnim                // A Zora's hand bobbing (En_Zot's)
#define EN_MAKER_PERSON_TALK_DEKU gBusinessScrubBobAnim           // A business scrub's bob (En_Akindonuts')
#define EN_MAKER_PERSON_TALK_SCHOLAR gMarineResearcherStrokeChinAnim // The researcher stroking his chin (En_Mk's)

// A look's head turn put onto its head limb's own axes (its `yaw` and `pitch` in sLooks), as its vanilla actor's limb
// callback adds its head's turn: the axis, negative for the other way, 0 for none
#define EN_MAKER_PERSON_AXIS_X 1
#define EN_MAKER_PERSON_AXIS_Y 2
#define EN_MAKER_PERSON_AXIS_Z 3

// Its limits (a record past them is clamped: a bad project never crashes the game)
#define EN_MAKER_PERSON_LIMBS 32     // Its joint tables: the most limbs (and the root) of any look's skeleton
#define EN_MAKER_PERSON_TALK_MAX 48  // Lines of its own talk (its shop's lines come after them)
#define EN_MAKER_PERSON_CONDS 12     // Tests (a talk's IFs, an hour's condition)
#define EN_MAKER_PERSON_FLAGS 16     // Flags it sets, clears or sells by
#define EN_MAKER_PERSON_HOURS_MAX 8  // Stretches of its hours
#define EN_MAKER_PERSON_POINTS 4     // Points of a walk
#define EN_MAKER_PERSON_STEPS 8      // Its own talk steps (rupees, a heal, a flag cleared) done in one frame at most
#define EN_MAKER_PERSON_HEAL_MAX (20 * 16) // Health a HEAL gives at most (all of it)
#define EN_MAKER_PERSON_RUPEES_MAX 999      // Rupees a RUPEES gives or a PAY takes at most
#define EN_MAKER_PERSON_DONE 0xFF    // A talk record's `next` that ends the talk

// What a talk record does (ModMakerTalkRec's `what`), as the kit's ModTalkLine (mod_talk.h) where the kit has the line
#define EN_MAKER_PERSON_DO_END 0
#define EN_MAKER_PERSON_DO_SAY 1    // A box: `text`, then next[0]
#define EN_MAKER_PERSON_DO_ASK 2    // A two- or three-choice box: `text`, then next[choice]
#define EN_MAKER_PERSON_DO_IF 3     // `flag` set: next[0], else next[1]
#define EN_MAKER_PERSON_DO_GIVE 4   // `item` given, then next[0]: a GI_* of the game's, held up with its fanfare, or
                                    // one of the maker's (ITEM_MOD_MAKER_*), held up by the give kit, `text` its box
#define EN_MAKER_PERSON_DO_PAY 5    // `amount` rupees taken: next[0], or next[1] with too few
#define EN_MAKER_PERSON_DO_SET 6    // `flag` set, then next[0]
#define EN_MAKER_PERSON_DO_CLEAR 7  // `flag` cleared, then next[0] (its own step: the kit's FLAG only sets)
#define EN_MAKER_PERSON_DO_RUPEES 8 // `amount` rupees given, then next[0] (its own step)
#define EN_MAKER_PERSON_DO_HEAL 9   // `amount` health given (16 a heart), then next[0] (its own step)
#define EN_MAKER_PERSON_DO_SHOP 10  // Its shop's welcome (a line going here goes there)
#define EN_MAKER_PERSON_DO_MAX 11

// Its own steps (the kit's EVENT lines' `item`): done at once, its box kept up (z_en_maker_person.c)
#define EN_MAKER_PERSON_STEP_RUPEES 1
#define EN_MAKER_PERSON_STEP_HEAL 2
#define EN_MAKER_PERSON_STEP_CLEAR 3

// What its hours have it doing (a ModScheduleLine's `doing`)
#define EN_MAKER_PERSON_STAND 0
#define EN_MAKER_PERSON_WALK 1

// Its record, a row of MOD_MAKER_TABLE_PEOPLE (written by makerkit's people part, its size checked against
// maker/out/runtime.json's)
typedef struct ModMakerPersonRec {
    /* 0x00 */ u8 look;        // EN_MAKER_PERSON_LOOK_*
    /* 0x01 */ u8 talkCount;   // Its talk: records talkFirst on of MOD_MAKER_TABLE_TALKS, the first its start (0: none)
    /* 0x02 */ u16 talkFirst;
    /* 0x04 */ u16 hoursFirst; // Its hours: records of MOD_MAKER_TABLE_HOURS (0 of them: always here)
    /* 0x06 */ u8 hoursCount;
    /* 0x07 */ u8 shopCount;   // Its stock: records of MOD_MAKER_TABLE_SHOPS (0: no shop)
    /* 0x08 */ u16 shopFirst;
    /* 0x0A */ s16 scale;      // Its size in hundredths of its look's (100: the game's own)
    /* 0x0C */ u16 shopText[5]; // Its shop's own boxes, project messages: welcome, can't carry, too few rupees,
                                // thanks, sold out (ModShopTexts' order)
    /* 0x16 */ u16 range;      // How near Link is offered a talk (0: EN_MAKER_PERSON_TALK_RANGE)
    /* 0x18 */ u16 model;      // LOOK_MODEL: its model, a row of MOD_MAKER_TABLE_MODELS (its second animation as it talks)
    /* 0x1A */ u8 stays;       // It never turns to Link
    /* 0x1B */ u8 actCount;    // What it does as it stands: a move of the maker's own, going round, its keys records
    /* 0x1C */ u16 actFirst;   // actFirst on of MOD_MAKER_TABLE_POSE_KEYS (0 of them: its look's idle alone)
    /* 0x1E */ s16 actFrames;  // How long the move is, once round
} ModMakerPersonRec; // size = 0x20

// A line of its talk, a row of MOD_MAKER_TABLE_TALKS
typedef struct ModMakerTalkRec {
    /* 0x00 */ u8 what;     // EN_MAKER_PERSON_DO_*
    /* 0x01 */ u8 next[3];  // Lines of its own talk, from its first (EN_MAKER_PERSON_DONE: the end)
    /* 0x04 */ u16 text;    // SAY, ASK: a project message's id (MOD_MAKER_TEXT_FIRST on); GIVE of one of the
                            // maker's items: its "got it" box as it's held up (0: none)
    /* 0x06 */ s16 item;    // GIVE: a GI_* of the game's, or one of the maker's items (ITEM_MOD_MAKER_*)
    /* 0x08 */ s16 amount;  // PAY, RUPEES: rupees; HEAL: health
    /* 0x0A */ u8 pad[2];
    /* 0x0C */ ModMakerFlag flag; // IF, SET, CLEAR
} ModMakerTalkRec; // size = 0x10

// A stretch of its hours, a row of MOD_MAKER_TABLE_HOURS: the first that holds is where it is; none, it's away
typedef struct ModMakerHoursRec {
    /* 0x00 */ u8 days;     // MODSCHEDULE_DAY_* together (0: every day)
    /* 0x01 */ u8 points;   // 0: at home (where it's put); 1: at a spot; 2 or more: walking them from `from` to `to`
    /* 0x02 */ u16 from;    // CLOCK_TIME(h, m): from, up to `to` (to < from: across midnight; the same: all day)
    /* 0x04 */ u16 to;
    /* 0x06 */ u8 pad[2];
    /* 0x08 */ Vec3s point[EN_MAKER_PERSON_POINTS]; // In the world (the scene's units)
    /* 0x20 */ ModMakerFlag need; // Only while this is set (MOD_FLAG_NONE: always)
} ModMakerHoursRec; // size = 0x24

// An item of its stock, a row of MOD_MAKER_TABLE_SHOPS
typedef struct ModMakerShopRec {
    /* 0x00 */ s16 item;    // A GI_* of the game's, or one of the maker's items (ITEM_MOD_MAKER_*)
    /* 0x02 */ s16 price;   // Rupees
    /* 0x04 */ u16 text;    // Its box: a project message, a three-choice box (buy, something else, no thanks)
    /* 0x06 */ s16 object;  // A game item's get-item model's object on the counter (0: none; one of the maker's items
                            // shows its icon there)
    /* 0x08 */ s8 drawId;   // That model (GID_*; GID_NONE: none), as the game's get-item table pairs them
    /* 0x09 */ u8 pad;
    /* 0x0A */ u16 got;     // One of the maker's items: its "got it" box as it's held up, a project message (0: none)
    /* 0x0C */ ModMakerFlag once; // Sold once: set as it's sold, then it's gone (MOD_FLAG_NONE: every time)
} ModMakerShopRec; // size = 0x10

// What a cutscene's cast row has it play (castShows)
#define EN_MAKER_PERSON_CAST_OWN 0  // Its own idle, or its talking animation while it speaks
#define EN_MAKER_PERSON_CAST_WALK 1 // Its look's walk (or run), while the cutscene walks it
#define EN_MAKER_PERSON_CAST_ACT 2  // An animation of its look's the cutscene gave it
#define EN_MAKER_PERSON_CAST_DOLL 3 // A stop motion film's doll: its idle's first frame, held

typedef struct EnMakerPerson {
    /* 0x000 */ Actor actor;
    /* 0x144 */ ModSkel skel;   // Its skeleton (right after the actor, where the play test reads its frame)
    Vec3s jointTable[EN_MAKER_PERSON_LIMBS];
    Vec3s morphTable[EN_MAKER_PERSON_LIMBS];
    ModSkelTurn turns[1];       // Its head's turn toward Link on its look's head limb (the kit's limb callback adds it)
    Vec3s headRot;              // That turn, the game's way (Actor_TrackPlayer: x its pitch, y its yaw)
    Vec3s torsoRot;             // (Actor_TrackPlayer's: not drawn, the person turns whole)
    ModMakerPersonRec rec;      // Its record, read at Init (its params the record's index)
    u8 ready;                   // Its look's object is in and its skeleton set up on it: drawn from then on
    u8 here;                    // Its hours have it here (always, with none)
    u8 steps;                   // Its own talk steps done (rupees, heals, flags cleared): read by the play test
    u8 start;                   // The line its talk starts at (MODTALK_DONE: it has nothing to say)
    u8 lineCount;               // Its own talk's lines (its shop's come after)
    u8 stockCount;              // Its shop's items (0: no shop)
    u8 hourCount;               // Its hours' stretches (0: always here)
    u8 condCount;
    u8 flagCount;
    s8 slot;                    // Its look's object's slot
    u8 talking;                 // Its look's talking animation on (a talk is): read by the play test
    u8 castShows;               // What a cutscene has it play (EN_MAKER_PERSON_CAST_*): read by the play test
    u8 castSerial;              // The cast row's act it last began (the row's animSerial)
    ColliderCylinder collider;
    ModMakerModel model;        // Its look, one of the game's models (LOOK_MODEL)
    ModTalk talk;               // Its conversation (src/mod_talk.h): ended in Destroy whether or not one began
    // Its conversation's table, made from its records (ModShop_Update writes where each of its shop's answers goes)
    ModTalkLine lines[EN_MAKER_PERSON_TALK_MAX + MODSHOP_LINES(MODSHOP_STOCK_MAX)];
    ModCond conds[EN_MAKER_PERSON_CONDS]; // Its tests (its talk's IFs, its hours' conditions)
    ModFlag flags[EN_MAKER_PERSON_FLAGS]; // Its flags (its talk's, its stock's sold-once)
    ModSchedule schedule;       // Its hours (src/mod_schedule.h)
    ModScheduleLine hours[EN_MAKER_PERSON_HOURS_MAX];
    ModPath paths[EN_MAKER_PERSON_HOURS_MAX];
    Vec3s points[EN_MAKER_PERSON_HOURS_MAX][EN_MAKER_PERSON_POINTS];
    ModShop shop;               // Its shop (src/mod_shop.h)
    ModGive give;               // A mod item it gives or sells, held up (src/mod_give.h)
    ModShopItem stock[MODSHOP_STOCK_MAX];
    ModShopTexts shopTexts;
    ModMakerPoseKeyRec actKeys[2]; // Its move's keys either side of now
    ModPose act;                // Its move's pose now, laid over its idle
    f32 actPart;                // How far it's in it (0 to 1: it stops to talk)
    s16 actFrame;               // Frames into it: read by the play test
    s16 actSpin;                // How far round it has turned it
    u8 actKey;                  // The first of actKeys' place among its keys
    u8 actOn;                   // actKeys are read
} EnMakerPerson;

#endif
