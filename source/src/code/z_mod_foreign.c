/*
 * File: z_mod_foreign.c
 * Description: Mod - the fill's registry: which pieces of other games (Ocarina of Time's, Super Mario 64's) the
 * patcher filled into this ROM, and the kit's guards on the ones that aren't (see mod_foreign.h)
 *
 * The marks are the fill table's last words in the ROM (src/static/mod_foreign_static.c, an uncompressed file of its
 * own, never loaded): read once by DMA as the first scene is entered (the title screen's), a word for each piece, which
 * is filled when its mark is MOD_FOREIGN_MARK(id). A registry, so it's a module: a few hundred bytes of code and the
 * present bits.
 */

#include "global.h"
#include "segment_symbols.h"
#include "mod_foreign.h"
#include "mod_scene.h"

// The fill table's marks (tools/foreign.py fixup checks they follow the table, at an 8-byte boundary)
extern u32 gModForeignMarks[];
DECLARE_SEGMENT(mod_foreign_static)
DECLARE_ROM_SEGMENT(mod_foreign_static)

u32 gModForeignPresent[(MOD_FOREIGN_COUNT + 32) / 32];
u8 gModForeignLoaded;

// Each piece's kind and target, by id (src/mod_foreign.def)
typedef struct ModForeignLine {
    u8 kind;
    s16 target;
} ModForeignLine;

#define DEFINE_FOREIGN(name, id, kind, target, size) { kind, target },
static const ModForeignLine sLines[MOD_FOREIGN_COUNT + 1] = {
#include "mod_foreign.def"
    { MOD_FOREIGN_DATA, 0 },
};
#undef DEFINE_FOREIGN

// The marks a DMA at a time: 8 words, 8-aligned in RAM as the ROM side is
#define MOD_FOREIGN_CHUNK 8

static void ModForeign_Load(void) {
    u64 buf[MOD_FOREIGN_CHUNK / 2];
    u32* marks = (u32*)buf;
    uintptr_t rom = SEGMENT_ROM_START(mod_foreign_static) +
                    ((uintptr_t)gModForeignMarks - (uintptr_t)SEGMENT_START(mod_foreign_static));
    s32 i;
    s32 n;

    gModForeignLoaded = true;
    for (i = 0; i < MOD_FOREIGN_COUNT; i += MOD_FOREIGN_CHUNK) {
        n = MOD_FOREIGN_COUNT - i;
        if (n > MOD_FOREIGN_CHUNK) {
            n = MOD_FOREIGN_CHUNK;
        }
        // An even count of words: the PI's DMA moves 8 bytes at a time (a word past the last mark is ROM's, unread)
        DmaMgr_RequestSync(buf, rom + 4 * i, ALIGN8(4 * n));
        while (n-- > 0) {
            if (marks[n] == (u32)MOD_FOREIGN_MARK(i + n)) {
                gModForeignPresent[(i + n) >> 5] |= 1 << ((i + n) & 31);
            }
        }
    }
}

s32 ModForeign_Has(s32 id) {
    if (!gModForeignLoaded) {
        ModForeign_Load();
    }
    return (id >= 0) && (id < MOD_FOREIGN_COUNT) && ((gModForeignPresent[id >> 5] >> (id & 31)) & 1);
}

/**
 * Whether any piece of `kind`'s family whose target is `target` isn't in this ROM: a scene is several pieces (its scene
 * file's and each room's), and one refused by its own check would leave a room of zeros, so the scene is absent if any
 * is; an object's family is the object and the data pieces that name it as their target (Mario's body and his
 * animations: one question answers for both). A target of 0 (a data piece of its own) is no family.
 */
static s32 ModForeign_Absent(s32 kind, s16 target) {
    s32 id;
    s32 scene = (kind == MOD_FOREIGN_SCENE);

    if (target == 0) {
        return false;
    }
    for (id = 0; id < MOD_FOREIGN_COUNT; id++) {
        if (((sLines[id].kind == MOD_FOREIGN_SCENE) == scene) && (sLines[id].target == target) &&
            !ModForeign_Has(id)) {
            return true;
        }
    }
    return false;
}

s32 ModForeign_ObjectAbsent(s16 objectId) {
    return ModForeign_Absent(MOD_FOREIGN_OBJECT, objectId);
}

s32 ModForeign_SceneAbsent(s16 sceneId) {
    return ModForeign_Absent(MOD_FOREIGN_SCENE, sceneId);
}

s32 ModForeign_Usable(s32 id) {
    return ModForeign_Has(id) && !ModForeign_Absent(sLines[id].kind, sLines[id].target);
}

/**
 * A scene about to be entered, before its file is read (the dispatcher's onSceneEnter, in Play_Init): the marks read at
 * the first one (the title screen's), and a scene that's an absent piece's turned into the way out, however Link came
 * to it (a void-out's or a game over's respawn, a continue, a developer tool, an old save from a filled ROM played on a
 * hollow one): its file, a hole of zeros, is never read
 */
void ModForeign_OnSceneEnter(void) {
    if (!gModForeignLoaded) {
        ModForeign_Load();
    }
    if (ModForeign_SceneAbsent(Entrance_GetSceneIdAbsolute(gSaveContext.save.entrance))) {
        ModScene_EnterInstead(MOD_FOREIGN_WAY_OUT);
    }
}
