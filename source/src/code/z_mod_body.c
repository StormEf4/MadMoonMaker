/*
 * File: z_mod_body.c
 * Description: Mod: the body kit, bodies drawn on Link: adult Link, Mario later (see mod_body.h)
 *
 * Made by tools/kit.py new-module. A registry (src/mod_bodies.def) and the state between Player's Init, his draw and
 * the rules: the code segment's, because Player's draw (z_player_lib.c) and his Init ask it in every scene. Its row in
 * the lifecycle dispatcher (sModules, z_mod_hooks.c) guards the body at a scene's start and ends it with the cycle and
 * a loaded file. The patch's three calls are ModBody_Age (Player_Init), ModBody_DrawBegin and _DrawEnd
 * (Player_DrawImpl) and ModBody_SkeletonForm (Player_AdjustSingleLeg); nothing else here is a vanilla file's.
 *
 * A body is drawn on Player's own skeleton draw: its piece (packed for MODBODY_SEGMENT) streamed by its wear line's
 * look (ModWear_LookBuf) while he's drawn as it, its skeleton answered in place of his own, segment MODBODY_SEGMENT
 * borrowed for the draw and given back, and every list Player picks for the human handed to the body-items map.
 * Segment 6 stays Link's own object the whole time. That work, and the body made his (its age row worked out), runs
 * only while a body is: it's the kit's code, an overlay kit (src/kit/mod_body_draw.inc.c) in En_Mod_Body_Items'
 * overlay, reached through gModBodyItem.kit; here are only the lines, the state, the queries, the thin names the
 * patch calls and the rows (the memory rule: docs/how-it-works.md, "Memory").
 *
 * Every byte of it, .bss too, comes off the actors' memory in every scene (docs/how-it-works.md, "Memory").
 */

#include "global.h"
#include "mod_body.h"
#include "mod_body_item.h"
#include "mod_pose.h"
#include "mod_boss_rules.h"
#include "mod_boss_spawn.h"
#include "mod_scene.h"

ModBodyState gModBody;
ModBodyOwn gModBodyOwn;

// clang-format off
const ModBodyLine gModBodyLines[] = {
#define MOD_BODY(body, kind, piece, look, form, skeletonForm, sizeNum, sizeDen, taller, tunicR, tunicG, tunicB, home, \
                 wearBody, places, rules, actor, voice)                                                              \
    { kind, piece, look, form, skeletonForm, sizeNum, sizeDen, taller, { tunicR, tunicG, tunicB }, wearBody, home,  \
      places, rules, actor, voice },
#include "mod_bodies.def"
#undef MOD_BODY
    // (Not a line: C89 wants the table to hold one; MODBODY_LINK has none)
    { MODBODY_KIND_LIMBS, 0, MOD_WEAR_NONE, PLAYER_FORM_HUMAN, -1, 1, 1, 0, { 0, 0, 0 }, MODWEAR_BODY_HUMAN,
      MODBODY_ANYWHERE, NULL, NULL, MODBODY_NO_ACTOR, 0 },
};
// clang-format on

s32 ModBody_Can(s32 body) {
    return (body == MODBODY_LINK) || ModForeign_Usable(ModBody_Line(body)->piece);
}

// Why `line` can't be Link's in this scene (MODBODY_REFUSED_*: its piece isn't in, this isn't its home, a flashback),
// or MODBODY_REFUSED_NONE: what ModBody_Become refuses first and what ends a body as a scene starts
static s32 ModBody_Away(PlayState* play, const ModBodyLine* line) {
    // (Usable: every piece that belongs with its object, its animations' and its voice's too)
    if (!ModForeign_Usable(line->piece)) {
        return MODBODY_REFUSED_PIECE;
    }
    if ((line->home != MODBODY_ANYWHERE) && (line->home != play->sceneId)) {
        return MODBODY_REFUSED_AWAY;
    }
    return ModScene_InFlashback() ? MODBODY_REFUSED_FLASHBACK : MODBODY_REFUSED_NONE;
}

// The line of the body this Player is drawn as now (the real Link, in its form, at his last draw), or NULL
static const ModBodyLine* ModBody_ShownLine(Player* player) {
    const ModBodyLine* line;

    if ((player->actor.id != ACTOR_PLAYER) || (gModBody.drawn == MODBODY_LINK) ||
        (gModBody.drawn != gModBody.shown)) {
        return NULL;
    }
    line = ModBody_Line(gModBody.drawn);
    return (player->transformation == line->form) ? line : NULL;
}

// Whether the shown body applies to this Player: the real Link, in its form
static s32 ModBody_Applies(Player* player) {
    return (gModBody.shown != MODBODY_LINK) && (player->actor.id == ACTOR_PLAYER) &&
           (player->transformation == ModBody_Line(gModBody.shown)->form);
}

PlayerAgeProperties* ModBody_Age(PlayState* play, Player* player, PlayerAgeProperties* table) {
    if (player->actor.id == ACTOR_PLAYER) {
        gModBody.table = table;
    }
    // (The shown body's row was worked out by the kit's code as it was made his: it stays his till it ends)
    return ModBody_Applies(player) ? &gModBody.age : &table[player->transformation];
}

s32 ModBody_Become(PlayState* play, s32 body) {
    Player* player = GET_PLAYER(play);
    s32 refused = MODBODY_REFUSED_NONE;

    if (body != MODBODY_LINK) {
        refused = ModBody_Away(play, ModBody_Line(body));
    }
    if (refused == MODBODY_REFUSED_NONE) {
        // The rest is the kit's code's: spawned now if it isn't in (a passive Init: it sets the kit at once)
        if ((player != NULL) && (gModBodyItem.actor == NULL)) {
            ModActor_Spawn(play, NULL, ACTOR_EN_MOD_BODY_ITEMS, &player->actor.world.pos, 0, 0, MOD_SPAWN_ALL_ROOMS);
        }
        if ((player != NULL) && (gModBodyItem.kit != NULL)) {
            return gModBodyItem.kit->become(play, player, body);
        }
        if ((player != NULL) && (body == MODBODY_LINK)) {
            // His own again with no room for the kit's code: as it would, his own row re-pointed (never refused)
            gModBody.body = gModBody.shown = MODBODY_LINK;
            player->ageProperties = ModBody_Age(play, player, gModBody.table);
            player->actor.shape.shadowScale = player->ageProperties->shadowScale;
            gModBody.refused = MODBODY_REFUSED_NONE;
            return true;
        }
        refused = (player == NULL) ? MODBODY_REFUSED_FORM : MODBODY_REFUSED_ROOM;
    }
    gModBody.refused = refused;
    return false;
}

s32 ModBody_Is(s32 body) {
    return gModBody.body == body;
}

s32 ModBody_Drawn(s32 body) {
    return gModBody.drawn == body;
}

s32 ModBody_Shown(Player* player) {
    return (ModBody_ShownLine(player) != NULL) ? gModBody.drawn : MODBODY_LINK;
}

s32 ModBody_WearBody(Player* player) {
    const ModBodyLine* line = ModBody_ShownLine(player);

    return (line != NULL) ? line->wearBody : player->transformation;
}

s32 ModBody_SkeletonForm(Player* player) {
    const ModBodyLine* line = ModBody_ShownLine(player);

    return (line != NULL) ? line->skeletonForm : player->transformation;
}

f32 ModBody_Taller(Player* player) {
    const ModBodyLine* line = ModBody_ShownLine(player);

    return (line != NULL) ? line->taller : 0;
}

const ModBossBodyRules* ModBody_Rules(void) {
    return (gModBody.body != MODBODY_LINK) ? ModBody_Line(gModBody.body)->rules : NULL;
}

void** ModBody_DrawBegin(PlayState* play, Actor* actor, void** skeleton, s32 eyeIndex, s32 mouthIndex,
                         OverrideLimbDrawFlex* override) {
    gModBody.drawing = false;
    if (actor != &GET_PLAYER(play)->actor) {
        // Another Player (Kafei, a test's): his own body, always
        return skeleton;
    }
    // A pose asked for him this frame (the pose layer, mod_pose.h): laid over his own limb callback, before a body's
    // wraps it in turn
    ModPose_LinkDraw(play, actor, override);
    gModBody.drawn = MODBODY_LINK;
    if (!ModBody_Applies((Player*)actor)) {
        gModBody.hidden = 0;
        return skeleton;
    }
    if (gModBodyItem.kit == NULL) {
        // The kit's code not in yet: a LIMBS body's his own body meanwhile (as while its look streams); an OWN body's
        // nothing at all, never Link (ModBodyItem_FrameInput ends it the next frame: no room for the kit's actor)
        if (ModBody_Line(gModBody.shown)->kind != MODBODY_KIND_OWN) {
            gModBody.hidden = 0;
            return skeleton;
        }
        if (gModBody.hidden < 0xFF) {
            gModBody.hidden++;
        }
        return NULL;
    }
    return gModBodyItem.kit->drawBegin(play, (Player*)actor, skeleton, eyeIndex, mouthIndex, override);
}

void ModBody_DrawEnd(PlayState* play, Actor* actor) {
    // (The kit's code, which took the segment, is in for the whole draw: an overlay goes only with its actor's update)
    if (gModBody.drawing) {
        gModBodyItem.kit->drawEnd(play);
    }
}

/**
 * A new scene, before its actors are spawned and before Player_Init: a body whose piece isn't in, away from its home,
 * or in a flashback ends; the shown body catches up with it (the Song of Time's child is drawn from here)
 */
void ModBody_OnSceneStart(PlayState* play) {
    s32 away;

    if (gModBody.body != MODBODY_LINK) {
        away = ModBody_Away(play, ModBody_Line(gModBody.body));
        if (away != MODBODY_REFUSED_NONE) {
            gModBody.ended = (away == MODBODY_REFUSED_PIECE) ? MODBODY_ENDED_PIECE : MODBODY_ENDED_AWAY;
            gModBody.body = MODBODY_LINK;
        }
    }
    gModBody.shown = gModBody.body;
    gModBody.drawn = MODBODY_LINK;
    gModBody.hidden = 0;
}

/**
 * Before Player's update (in stopped time too: Link's things never freeze): an OWN body's moves, while its actor is in
 * and he's shown as a body (the body-items kit's row, just before, may have ended it this frame: his own moves then)
 */
void ModBody_FrameInput(PlayState* play, Player* player, void* input) {
    if ((gModBody.move != NULL) && (gModBody.shown != MODBODY_LINK)) {
        gModBody.move(play, player);
    }
}

/**
 * After Player's update: an OWN body's step (its animation picked and stepped), while its actor is in
 */
void ModBody_Post(PlayState* play, Player* player) {
    if (gModBody.step != NULL) {
        gModBody.step(play, player);
    }
}

/**
 * The Song of Time, a moon crash: the body ends in logic now, still drawn until the scene ends
 */
void ModBody_OnCycleReset(void) {
    if (gModBody.body != MODBODY_LINK) {
        gModBody.body = MODBODY_LINK;
        gModBody.ended = MODBODY_ENDED_CYCLE;
    }
}

/**
 * A file loaded (right after every module's onCycleReset): a body that ended with it ended for the file
 */
void ModBody_OnFileLoad(void) {
    if (gModBody.ended == MODBODY_ENDED_CYCLE) {
        gModBody.ended = MODBODY_ENDED_FILE;
    }
}
