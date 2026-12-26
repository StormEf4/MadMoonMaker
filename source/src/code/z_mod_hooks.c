/*
 * File: z_mod_hooks.c
 * Description: Mod: the lifecycle dispatcher (see mod_hooks.h). The game's hook points call the ModHooks_* functions
 * below, and each goes down sModules, one row per module of the mod's in the code segment.
 */

#include "global.h"
#include "mod_hooks.h"
#include "mod_flags.h"
#include "mod_boss.h"
#include "mod_scene.h"
#include "mod_hold.h"
#include "mod_input.h"
#include "mod_save.h"
#include "mod_hud.h"
#include "mod_music.h"
#include "mod_place.h"
#include "mod_solid.h"
#include "mod_song.h"
#include "mod_timer.h"
#include "mod_quest.h"
#include "mod_dev.h"
#include "mod_link.h"
#include "mod_actor.h"
#include "mod_foreign.h"
#include "mod_wear.h"
#include "mod_blade.h"
#include "mod_voice.h"
#include "mod_body.h"
#include "mod_body_item.h"
#include "mod_item.h"
#include "mod_pose.h"

/**
 * Every module, in the order its functions run at each point. What has to come first:
 * - in frameInput, telekinesis before the fire power: telekinesis claims every button while it's on, and the Devil
 *   Fruit asks whether L is free of it (ModInput_Free). Which claim wins A or B is the arbiter's priorities, not the
 *   rows' order, and Player's input is filtered after every row (ModInput_Filter);
 * - in onSceneStart and frameInput, the music arbiter's row last: the truck (the statue's song), the boss kit's
 *   presentation (a boss's theme) and the march (the Giants' theme) say what they want first, and which of them has
 *   the music is the arbiter's priorities, not the rows' order (a new module that wants the music goes above it);
 * - in onSaveRead, the save area (an older file's borrowed item ids become the items' own) before the item registry's
 *   pouch (which moves items with those ids out of the bottle slots): an older file's items are in the pouch before
 *   any scene starts;
 * - in onTalk, the squash's row (a squashed person's filler), then the item registry's (the reactions), then the voice
 *   module's (a whole conversation of the mod's) last: the first claim wins, so a person squashed says its filler
 *   before anything else, and a reaction to an item Link has comes before a person's table.
 *
 * One thing is left where it was: a time stop's freeze runs in the companion's frameInput, so an actor that a later
 * module spawns in the same frame escapes it for that frame.
 */
// An entry: `point` (a ModHookPoint's name without its MODHOOK_) and the module's function for it. The host compiler's
// check (CC_CHECK: tools/syntax_check.sh, in scripts/check.sh) has the function's type be the point's, as a field of
// the point's type would; IDO (C89, no compound literals) builds it without the test
#ifdef CC_CHECK
#define MODHOOK_TYPED(point, fn) (0 * sizeof((struct { ModHook_##point f; }){ (fn) }))
#else
#define MODHOOK_TYPED(point, fn) 0
#endif
#define MODHOOK_AT(point, fn) { MODHOOK_##point + MODHOOK_TYPED(point, fn), (void (*)(void))(fn) }

// Each entry at `point`, in table order: `h` the entry, its function `fn` as the point's type
#define MODHOOK_EACH(h, at)                                       \
    for (h = sModules; h < sModules + ARRAY_COUNT(sModules); h++) \
        if (h->point == MODHOOK_##at)
#define MODHOOK_FN(h, at) ((ModHook_##at)(h)->fn)

// clang-format off
static const ModHook sModules[] = {
    /* MOD_MODULE(name): its file, src/code/z_mod_<name>.c (read by scripts/check.sh and tools/kit.py, not built),
       then MODHOOK_AT(point, function) for each point it has, in the points' order (ModHookPoint, mod_hooks.h:
       onSceneStart, onSceneSettled, onCycleReset, onFileLoad, onMoonCrashBefore, onMoonCrashAfter, onSaveRead,
       onRoomActors, frameInput, onDied, frameWorld, post, telescope, drawHud, onOcarina, onHit, onOptions,
       optionsMenu, optionsDraw, onNewFile, onFirstCycle, onEntrySpawned, onLinkHurt, drawMoon, onTalk, onGameSong,
       drawLink, drawActor, onSceneEnter; check.sh
       fails on one out of it);
       a module with none has its MOD_MODULE line alone */
    // First: an older file is brought up to date as it's read in, before anyone reads it (its borrowed item ids
    // become the items' own before the item registry's pouch moves them out of the bottle slots)
    MOD_MODULE("save")
        MODHOOK_AT(onSaveRead, ModSave_OnSaveRead),
    // What the scene before carried has arrived before anyone looks
    MOD_MODULE("scene")
        MODHOOK_AT(onSceneStart, ModScene_OnSceneStart), MODHOOK_AT(onCycleReset, ModScene_OnCycleReset),
    // The fill's registry: which pieces of other games the patcher filled, read as the first scene is entered (the
    // title screen's), before any row can ask; and a scene that's an absent piece's turned into the way out before its
    // file is read, however Link came to it (onSceneEnter)
    MOD_MODULE("foreign")
        MODHOOK_AT(onSceneEnter, ModForeign_OnSceneEnter),
    // The body-items kit (mod_body_items.def): its actor spawned while he's to be drawn as another body, and through it
    // an OWN body's actor, or the body ended when there's no room for it (frameInput: before the body kit's row, so
    // the moves of an actor spawned this frame run this frame, its claims counted: never a frame of Player's own
    // buttons), and what a body holds in place of the human's lists, its wears asked as Link is drawn (drawLink). Then
    // the body kit (mod_bodies.def): a body away from its home, in a flashback or without its piece ended as a scene
    // starts, before Player_Init reads it, and the shown body caught up (after the scene's row: a flashback's arrival
    // is known); a new cycle and a loaded file end it. An OWN body's actor's moves before Player's update (frameInput,
    // before the input arbiter filters Player's copy: its claims count this frame) and its step after it (post)
    MOD_MODULE("body_item")
        MODHOOK_AT(frameInput, ModBodyItem_FrameInput), MODHOOK_AT(drawLink, ModBodyItem_DrawLinkRow),
    MOD_MODULE("body")
        MODHOOK_AT(onSceneStart, ModBody_OnSceneStart), MODHOOK_AT(onCycleReset, ModBody_OnCycleReset),
        MODHOOK_AT(onFileLoad, ModBody_OnFileLoad), MODHOOK_AT(frameInput, ModBody_FrameInput),
        MODHOOK_AT(post, ModBody_Post),
    // The blade registry (mod_blades.def): before the input arbiter's and the holds' rows, so a charged spin a blade
    // takes over claims B and holds Link in the frame B is let go of, before Player sees it (frameInput, in stopped
    // time too: the fight's rules asked, the B icon kept, its look kept streamed); its effect actor kept while it's in
    // hand (frameWorld); a swing counted after Player's update (post); a blow of it noted (onHit); the blade in his
    // hand asked as he's drawn (drawLink)
    MOD_MODULE("blade")
        MODHOOK_AT(onSceneStart, ModBlade_OnSceneStart), MODHOOK_AT(frameInput, ModBlade_FrameInput),
        MODHOOK_AT(frameWorld, ModBlade_FrameWorld), MODHOOK_AT(post, ModBlade_Post),
        MODHOOK_AT(onHit, ModBlade_OnHit), MODHOOK_AT(drawLink, ModBlade_DrawLink),
    // The wear kit (mod_wears.def): its looks forgotten with the scene, and polled after the blade row has asked to
    // keep its look, in frameInput (Link's own things don't freeze with the world: a blade chosen in a time stop
    // still streams in)
    MOD_MODULE("wear")
        MODHOOK_AT(onSceneStart, ModWear_OnSceneStart), MODHOOK_AT(frameInput, ModWear_FrameInput),
    // The input arbiter: no claims carry over from the scene before, and a frame's claims end with it (Player's copy
    // of the pad is filtered after every frameInput: ModHooks_Frame)
    MOD_MODULE("input")
        MODHOOK_AT(onSceneStart, ModInput_OnSceneStart), MODHOOK_AT(post, ModInput_UpdatePost),
    // The boss kit's spawning: how Link came in, at a scene start; the bosses' SESSION and CYCLE saves and spots at a
    // cycle reset; what a frozen boss can't see (a song, a talk, a cutscene's end), noted every frame before anyone
    // takes it; the encounters (the first boss's stages, the second boss's summon, any boss's place) brought in while
    // time moves
    MOD_MODULE("boss_spawn")
        MODHOOK_AT(onSceneStart, ModBossSpawn_OnSceneStart), MODHOOK_AT(onCycleReset, ModBossSpawn_OnCycleReset),
        MODHOOK_AT(frameInput, ModBossSpawn_FrameInput), MODHOOK_AT(frameWorld, ModBossSpawn_FrameWorld),
    // The boss kit's rooms: the exits a seal cleared, the holds on a room's clear and the objects kept for the scene
    // of the scene before forgotten (the scene's collision and its actor lists are new); the kept objects asked again
    // with each room's actors (MODOBJECT_PERSIST); everything else runs from a boss's update
    MOD_MODULE("boss_room")
        MODHOOK_AT(onSceneStart, ModBossRoom_OnSceneStart), MODHOOK_AT(onRoomActors, ModBossRoom_OnRoomActors),
    MOD_MODULE("boss")
        MODHOOK_AT(onSceneStart, ModBoss_OnSceneStart), MODHOOK_AT(post, ModBoss_UpdatePost),
    // The boss kit's part about Link: no horse asked to let him off and no boss holding him in a new scene; a boss
    // frozen with hold of him lets him go once he struggles free, before he acts (in stopped time too)
    MOD_MODULE("boss_link")
        MODHOOK_AT(onSceneStart, ModBossLink_OnSceneStart), MODHOOK_AT(frameInput, ModBossLink_FrameInput),
    // The boss kit's fight rules: none carry over from the scene before; what the fight refuses that Link has going
    // is ended while time moves
    MOD_MODULE("boss_rules")
        MODHOOK_AT(onSceneStart, ModBossRules_OnSceneStart), MODHOOK_AT(frameWorld, ModBossRules_UpdateWorld),
    // The boss kit's ground, arena and sky: no arena of the scene before holds Link (everything else runs from a
    // boss's update)
    MOD_MODULE("boss_terrain")
        MODHOOK_AT(onSceneStart, ModBossTerrain_OnSceneStart),
    // The boss kit's fighting: nothing of its own to do (everything runs from a boss's update, and keeps nothing)
    MOD_MODULE("boss_combat")
    // The boss kit's cutscene camera (it runs from a boss's update) and its quakes: none carried over from the scene
    // before, and those on stopped when a time stop begins (the game's quakes run from the camera, which it doesn't
    // freeze); a camera for play lent back to the game before Player reads a press that takes his own view
    MOD_MODULE("boss_cam")
        MODHOOK_AT(onSceneStart, ModBossCam_OnSceneStart), MODHOOK_AT(frameInput, ModBossCam_FrameInput),
        MODHOOK_AT(post, ModBossCam_UpdatePost),
    // The boss kit's presentation: no health bar, held time-of-day music or screen fill carries over from the scene
    // before; a fill whose boss stopped updating it is taken off; the health bar is drawn with the interface (after the
    // fruit's HUD, as it always was)
    MOD_MODULE("boss_show")
        MODHOOK_AT(onSceneStart, ModBossShow_OnSceneStart), MODHOOK_AT(frameInput, ModBossShow_FrameInput),
        MODHOOK_AT(post, ModBossShow_UpdatePost), MODHOOK_AT(drawHud, ModBoss_DrawHud),
    // The quest log (ModQuest, 6.10): the notice and the journal gone with the scene, the cycle's quests begun again at
    // a cycle reset, the journal's boxes taken on one to the next (Link kept still under them) in frameInput, and the
    // notice asked for as a hint in drawHud: above the HUD's row, which draws the hints asked for before it
    MOD_MODULE("quest")
        MODHOOK_AT(onSceneStart, ModQuest_OnSceneStart), MODHOOK_AT(onCycleReset, ModQuest_OnCycleReset),
        MODHOOK_AT(frameInput, ModQuest_FrameInput), MODHOOK_AT(drawHud, ModQuest_DrawHud),
    // The HUD's hints, stacked: none carried over from the scene before; drawn with the interface after every feature
    // has asked for its own this frame (the actors in their Draw, the fire power's in its drawHud row above)
    MOD_MODULE("hud")
        MODHOOK_AT(onSceneStart, ModHud_OnSceneStart), MODHOOK_AT(drawHud, ModHud_Draw),
    // The save-flag registry's keep+crash bits (the story's prologue and Tatl's lines seen), kept over a moon crash
    MOD_MODULE("flags")
        MODHOOK_AT(onMoonCrashBefore, ModFlags_OnMoonCrashBefore),
        MODHOOK_AT(onMoonCrashAfter, ModFlags_OnMoonCrashAfter),
    // The item registry: its pouch moves an older file's items out of its bottle slots, as soon as the file is read in;
    // what a game person says to an item Link has (its reactions, mod_reactions.def) claimed as Link talks to it; its
    // icons' space given back two frames after the last draw (frameInput: in stopped time too), forgotten at a scene's
    // start
    MOD_MODULE("item")
        MODHOOK_AT(onSceneStart, ModItem_OnSceneStart), MODHOOK_AT(onSaveRead, ModItem_OnSaveRead),
        MODHOOK_AT(frameInput, ModItem_FrameInput), MODHOOK_AT(onTalk, ModItem_OnTalk),
    // A game person's talk (mod_voice.h): nothing pending, handed back or standing carried into a new scene; the
    // hand-back's flag let go once Player has taken it (post); the voices' tables (mod_voices.def) claimed as Link
    // talks to their person, the last row asked
    MOD_MODULE("voice")
        MODHOOK_AT(onSceneStart, ModVoice_OnSceneStart), MODHOOK_AT(post, ModVoice_Post),
        MODHOOK_AT(onTalk, ModVoice_OnTalk),
    // The ability registry: called by the others (each use asks its line where it's used), nothing of its own to do
    MOD_MODULE("ability")
    // Called by the others and by the game's own code: its owned holds on other actors forgotten with the scene
    MOD_MODULE("actor")
        MODHOOK_AT(onSceneStart, ModActor_OnSceneStart),
    // Link's kit (ModLink_CanAct, called by the others): what Link rolled into kept for the actors to ask
    // (ModLink_Bonked), forgotten with the scene, and the frames the actors updated in counted (in frameWorld)
    MOD_MODULE("link")
        MODHOOK_AT(onSceneStart, ModLink_OnSceneStart),
    // Link's movement requests, what he lands on and bumps into, his falls and his dash (z_mod_link_move.c): a new
    // scene's Player has nothing asked of him and no contact known; frameWorld notes the frames time moves in, when the
    // contacts' window is published (ModHooks_OnBonk and ModHooks_OnBodies, below, note them)
    MOD_MODULE("link_move")
        MODHOOK_AT(onSceneStart, ModLink_MoveSceneStart), MODHOOK_AT(frameWorld, ModLink_FrameWorld),
    // Owned holds on Link: a new scene's Player is held by no one; a hold reserved from a press takes his input and
    // momentum before he acts (in stopped time too: he's held)
    MOD_MODULE("hold")
        MODHOOK_AT(onSceneStart, ModHold_OnSceneStart), MODHOOK_AT(frameInput, ModHold_FrameInput),
    // An object of the game's streamed into a buffer of an actor's own (ModObjStream): every stream is an actor's,
    // updated from it, so nothing to do here
    MOD_MODULE("objstream")
    // Places, the scene additions table: the scene's lines found, its exits taken and its doors between rooms changed
    // at its start (before any of its actors); a room's list changed and its additions spawned as it's spawned; the
    // exits sent elsewhere before Player's update (in stopped time too); a door's way back marked as Link goes through
    MOD_MODULE("place")
        MODHOOK_AT(onSceneStart, ModPlace_OnSceneStart), MODHOOK_AT(onRoomActors, ModPlace_OnRoomActors),
        MODHOOK_AT(frameInput, ModPlace_FrameInput), MODHOOK_AT(post, ModPlace_Post),
    // Solid pieces (ModSolid): the scene's solid budget asked by a piece as its collision goes on. Every piece is an
    // actor, run from its own update, so nothing to do here
    MOD_MODULE("solid")
    // Ocarina songs of the mod's own: a song heard in the scene before, and a teaching melody, go with it; the melody's
    // end looked for before Player reads his input (in stopped time too: Link can't take his ocarina out over it); what
    // a song heard does, once Link is free and time moves; and the listener, as Link plays (the message system asks
    // ModHooks_Ocarina before it looks for a song of the game's); a song of the game's taken where a line of
    // mod_game_songs.def holds (onGameSong: the message system asks once it's heard, before the game decides)
    MOD_MODULE("song")
        MODHOOK_AT(onSceneStart, ModSong_OnSceneStart), MODHOOK_AT(frameInput, ModSong_FrameInput),
        MODHOOK_AT(frameWorld, ModSong_UpdateWorld), MODHOOK_AT(onOcarina, ModSong_OnOcarina),
        MODHOOK_AT(onGameSong, ModSong_OnGameSong),
    // The HUD's timer, owned (ModTimer, 6.10): none carried into a new scene or past a game over; held still while The
    // World has time stopped, in its frameInput (in stopped time too), and given the stopped time back after it
    MOD_MODULE("timer")
        MODHOOK_AT(onSceneStart, ModTimer_OnSceneStart), MODHOOK_AT(frameInput, ModTimer_FrameInput),
        MODHOOK_AT(onDied, ModTimer_OnDied),
    // The developer kit (its tools' registry, mod_dev.def): its menu's box and what was Link's gone with the scene; its
    // pouch item in every file as it's read in (after the item row: an older file's items are in the pouch first);
    // the menu's box read before Player's update (Link kept still under it, in stopped time too); after it, what Link
    // holds or set off kept as his (an explosion is anyone's); a blow of Link's as its tools have it (one hit kills);
    // its tools kept in the flash's options page for every file, and its row on the title screen's Options page; its
    // head marker asked as Link is drawn
    MOD_MODULE("dev")
        MODHOOK_AT(onSceneStart, ModDev_OnSceneStart), MODHOOK_AT(onSaveRead, ModDev_OnSaveRead),
        MODHOOK_AT(frameInput, ModDev_FrameInput), MODHOOK_AT(post, ModDev_Post), MODHOOK_AT(onHit, ModDev_OnHit),
        MODHOOK_AT(onOptions, ModDev_OnOptions), MODHOOK_AT(optionsMenu, ModDev_OptionsMenu),
        MODHOOK_AT(optionsDraw, ModDev_OptionsDraw), MODHOOK_AT(drawLink, ModDev_DrawLink),
    // Poses: Link's asked pose forgotten with its asker's scene (the pose layer itself is drawn from Player's draw)
    MOD_MODULE("pose")
        MODHOOK_AT(onSceneStart, ModPose_OnSceneStart),
    // Last: the music arbiter looks at what every row above wanted (a new scene's music at its start, every frame's
    // in frameInput, in stopped time too); a cycle reset forgets it. The sounds held for a time count down while time
    // moves, and stop with the scene
    MOD_MODULE("music")
        MODHOOK_AT(onSceneStart, ModMusic_OnSceneStart), MODHOOK_AT(onCycleReset, ModMusic_OnCycleReset),
        MODHOOK_AT(frameInput, ModMusic_Update), MODHOOK_AT(frameWorld, ModSfx_UpdateWorld),
};
// clang-format on

// Whether this scene has had its first frame with no transition on
static u8 sSettled;
// The drawActor entries' span of sModules (the first, and one past the last), found at the first scene start: asked
// twice for every actor drawn, so only the span is walked
static const ModHook* sDrawFirst;
static const ModHook* sDrawEnd;
// The room the last pass over a room's actors was for: a room with no actor list of its own is told by these
static void* sRoomSegment;
static s8 sRoomNum;

void ModHooks_OnSceneEnter(void) {
    const ModHook* h;

    MODHOOK_EACH(h, onSceneEnter) {
        MODHOOK_FN(h, onSceneEnter)();
    }
}

void ModHooks_OnSceneStart(PlayState* play) {
    const ModHook* h;

    sSettled = false;
    sRoomSegment = NULL;
    if (sDrawEnd == NULL) {
        sDrawFirst = sDrawEnd = sModules + ARRAY_COUNT(sModules);
        MODHOOK_EACH(h, drawActor) {
            if (sDrawFirst > h) {
                sDrawFirst = h;
            }
            sDrawEnd = h + 1;
        }
    }
    MODHOOK_EACH(h, onSceneStart) {
        MODHOOK_FN(h, onSceneStart)(play);
    }
}

void ModHooks_OnCycleReset(void) {
    const ModHook* h;

    MODHOOK_EACH(h, onCycleReset) {
        MODHOOK_FN(h, onCycleReset)();
    }
}

void ModHooks_OnFileLoad(void) {
    const ModHook* h;

    // The file played before's cycle is over too
    ModHooks_OnCycleReset();
    MODHOOK_EACH(h, onFileLoad) {
        MODHOOK_FN(h, onFileLoad)();
    }
}

void ModHooks_OnMoonCrashBefore(void) {
    const ModHook* h;

    MODHOOK_EACH(h, onMoonCrashBefore) {
        MODHOOK_FN(h, onMoonCrashBefore)();
    }
    // The cycle the moon fell on is over
    ModHooks_OnCycleReset();
}

void ModHooks_OnMoonCrashAfter(void) {
    const ModHook* h;

    MODHOOK_EACH(h, onMoonCrashAfter) {
        MODHOOK_FN(h, onMoonCrashAfter)();
    }
    // The file's last save has been read back in
    ModHooks_OnSaveRead();
}

void ModHooks_OnSaveRead(void) {
    const ModHook* h;

    MODHOOK_EACH(h, onSaveRead) {
        MODHOOK_FN(h, onSaveRead)();
    }
}

void ModHooks_RoomActors(PlayState* play) {
    Room* room = &play->roomCtx.curRoom;
    s32 prevHalfDay;
    s32 halfDay;
    const ModHook* h;

    if (play->numSetupActors > 0) {
        // The room's list is about to be spawned: as the room loads (its list's command zeroes the half-day) or at a
        // dawn or dusk (En_Test4 hands the list back)
        prevHalfDay = play->actorCtx.halfDaysBit;
    } else if ((room->segment != NULL) && ((room->segment != sRoomSegment) || (room->num != sRoomNum))) {
        // A room with no list of its own has loaded: the game makes no pass for it
        prevHalfDay = 0;
    } else {
        return;
    }
    sRoomSegment = room->segment;
    sRoomNum = room->num;
    // The half-day coming, as the game's pass is about to give it (Actor_InitHalfDaysBit)
    halfDay = ModCond_HalfDay();
    MODHOOK_EACH(h, onRoomActors) {
        MODHOOK_FN(h, onRoomActors)(play, prevHalfDay, halfDay);
    }
}

void ModHooks_Frame(PlayState* play, Player* player, void* input) {
    s32 settledNow = !sSettled && (play->transitionTrigger == TRANS_TRIGGER_OFF) &&
                     (play->transitionMode == TRANS_MODE_OFF);
    // A game over, not a fairy bringing Link round
    s32 died = (play->gameOverCtx.state >= GAMEOVER_DEATH_START) && (play->gameOverCtx.state < GAMEOVER_REVIVE_START);
    const ModHook* h;

    if (settledNow) {
        sSettled = true;
    }
    // Each row's onSceneSettled, frameInput and onDied in turn, as its entries come (in the points' order)
    for (h = sModules; h < sModules + ARRAY_COUNT(sModules); h++) {
        if (settledNow && (h->point == MODHOOK_onSceneSettled)) {
            MODHOOK_FN(h, onSceneSettled)(play, player);
        } else if (h->point == MODHOOK_frameInput) {
            MODHOOK_FN(h, frameInput)(play, player, input);
        } else if (died && (h->point == MODHOOK_onDied)) {
            MODHOOK_FN(h, onDied)(play);
        }
    }
    // Player's copy of the pad, without what the mod has claimed or taken (the code segment's claims, just made, and
    // the actors', made last frame)
    ModInput_Filter(input);

    // The world around Link stays still while time is stopped
    if (ModBoss_TimeStopped()) {
        return;
    }
    MODHOOK_EACH(h, frameWorld) {
        MODHOOK_FN(h, frameWorld)(play, player);
    }
}

void ModHooks_Post(PlayState* play, Player* player) {
    const ModHook* h;

    MODHOOK_EACH(h, post) {
        MODHOOK_FN(h, post)(play, player);
    }
}

void ModHooks_Telescope(PlayState* play, Player* player) {
    const ModHook* h;

    MODHOOK_EACH(h, telescope) {
        MODHOOK_FN(h, telescope)(play, player);
    }
}

void ModHooks_DrawHud(PlayState* play) {
    const ModHook* h;

    MODHOOK_EACH(h, drawHud) {
        MODHOOK_FN(h, drawHud)(play);
    }
}

s32 ModHooks_Ocarina(PlayState* play) {
    const ModHook* h;

    MODHOOK_EACH(h, onOcarina) {
        if (MODHOOK_FN(h, onOcarina)(play)) {
            return true;
        }
    }
    return false;
}

f32 ModHooks_Hit(PlayState* play, Actor* actor, Actor* by, s32 atFlags, u32 dmgFlags, f32 damage) {
    const ModHook* h;

    MODHOOK_EACH(h, onHit) {
        damage = MODHOOK_FN(h, onHit)(play, actor, by, atFlags, dmgFlags, damage);
    }
    return damage;
}

void ModHooks_OptionsRead(u8* page) {
    const ModHook* h;

    MODHOOK_EACH(h, onOptions) {
        MODHOOK_FN(h, onOptions)(page, false);
    }
}

void ModHooks_OptionsWrite(u8* page) {
    const ModHook* h;

    MODHOOK_EACH(h, onOptions) {
        MODHOOK_FN(h, onOptions)(page, true);
    }
}

s32 ModHooks_OptionsMenu(GameState* state, s32 stickX, s32 stickY, u8* cursor) {
    const ModHook* h;

    MODHOOK_EACH(h, optionsMenu) {
        if (MODHOOK_FN(h, optionsMenu)(state, stickX, stickY, cursor)) {
            return true;
        }
    }
    return false;
}

void ModHooks_OptionsDraw(GameState* state, u8* font, s16 alpha, s32 cursor) {
    const ModHook* h;

    MODHOOK_EACH(h, optionsDraw) {
        MODHOOK_FN(h, optionsDraw)(state, font, alpha, cursor);
    }
}

void ModHooks_OnNewFile(void) {
    const ModHook* h;

    MODHOOK_EACH(h, onNewFile) {
        MODHOOK_FN(h, onNewFile)();
    }
}

void ModHooks_OnFirstCycle(void) {
    const ModHook* h;

    MODHOOK_EACH(h, onFirstCycle) {
        MODHOOK_FN(h, onFirstCycle)();
    }
}

void ModHooks_EntrySpawned(PlayState* play, ActorEntry* entry, Actor* actor) {
    const ModHook* h;

    if (actor == NULL) {
        return;
    }
    MODHOOK_EACH(h, onEntrySpawned) {
        MODHOOK_FN(h, onEntrySpawned)(play, entry, actor);
    }
}

// In the rows' order, each given the one before's: the companion's row (its guard halves a blow) is above the fire
// power's (its fire hearts soak up what's left), so keep them so
s32 ModHooks_LinkHurt(PlayState* play, s32 damage) {
    const ModHook* h;

    MODHOOK_EACH(h, onLinkHurt) {
        damage = MODHOOK_FN(h, onLinkHurt)(play, damage);
    }
    return damage;
}

Actor* ModHooks_TalkStart(PlayState* play, Actor* person) {
    const ModHook* h;
    ModSay say;
    Actor* voice;

    if (!ModVoice_MayTake(play, person)) {
        return person;
    }
    MODHOOK_EACH(h, onTalk) {
        say.text = 0;
        say.how = MODSAY_NONE;
        say.voice = 0;
        say.flag.kind = MOD_FLAG_NONE;
        say.flag.id = 0;
        if (MODHOOK_FN(h, onTalk)(play, person, &say) && (say.how != MODSAY_NONE)) {
            // The first claim a voice can be spawned for: no room (or nothing to say), and the next row is asked
            voice = ModVoice_Speak(play, person, &say);
            if (voice != NULL) {
                return voice;
            }
        }
    }
    return person;
}

s32 ModHooks_GameSong(PlayState* play, s32 song) {
    const ModHook* h;
    s32 took;

    MODHOOK_EACH(h, onGameSong) {
        took = MODHOOK_FN(h, onGameSong)(play, song);
        if (took != MODHOOK_SONG_OWN) {
            return took;
        }
    }
    return MODHOOK_SONG_OWN;
}

void ModHooks_DrawMoon(PlayState* play, Actor* moon) {
    const ModHook* h;

    MODHOOK_EACH(h, drawMoon) {
        MODHOOK_FN(h, drawMoon)(play, moon);
    }
}

void ModHooks_DrawLink(PlayState* play, Actor* actor) {
    const ModHook* h;

    if (actor != &GET_PLAYER(play)->actor) {
        return;
    }
    // Only asks: what's worn is drawn after his skeleton (ModWear_DrawLink)
    ModWear_RowsAsking(play, true);
    MODHOOK_EACH(h, drawLink) {
        MODHOOK_FN(h, drawLink)(play, (Player*)actor);
    }
    ModWear_RowsAsking(play, false);
}

void ModHooks_ActorDraw(PlayState* play, Actor* actor) {
    const ModHook* h;

    for (h = sDrawFirst; h < sDrawEnd; h++) {
        if (h->point == MODHOOK_drawActor) {
            MODHOOK_FN(h, drawActor)(play, actor, false);
        }
    }
}

void ModHooks_ActorDrawn(PlayState* play, Actor* actor) {
    const ModHook* h;

    for (h = sDrawFirst; h < sDrawEnd; h++) {
        if (h->point == MODHOOK_drawActor) {
            MODHOOK_FN(h, drawActor)(play, actor, true);
        }
    }
}

void ModHooks_OnBonk(PlayState* play, Actor* actor) {
    ModLink_OnBonk(play, actor);
}

void ModHooks_OnBodies(PlayState* play, void* leftCol, void* leftElem, void* rightCol, void* rightElem) {
    ModLink_OnBodies(play, leftCol, leftElem, rightCol, rightElem);
}

s32 ModHooks_FindMessage(PlayState* play, u16 textId) {
    // No text bank of a mod's own yet: the game's table
    return false;
}

s32 ModHooks_DayAdvances(void) {
    // The game's three days
    return true;
}

s32 ModHooks_MoonGone(PlayState* play) {
    return false;
}

s32 ModHooks_DayScreen(GraphicsContext* gfxCtx, void** left, void** right) {
    return false;
}

s32 ModHooks_DayNumber(void* dest) {
    return false;
}

void ModHooks_PlayerInit(void (*seat)(PlayState* play, Player* player, Actor* vehicle), s32 (*seated)(Player* player)) {
    ModLink_OnPlayerInit(seat, seated);
}
