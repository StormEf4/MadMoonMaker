#!/usr/bin/env python3
"""
The kit-only call lint: the game's calls that the boss kit (src/mod_boss.h, src/code/z_mod_boss.c, its parts by
domain, src/mod_boss_<domain>.h and src/code/z_mod_boss_<domain>.c, and its overlay kits, src/kit/mod_boss_*.inc.c),
the owned holds (src/mod_hold.h,
src/code/z_mod_hold.c), the object streams (src/mod_objstream.h, src/code/z_mod_objstream.c) and the music arbiter
(src/mod_music.h, src/code/z_mod_music.c) wrap fail anywhere else in the mod's src/, so a boss or a feature can't go
around them. Each went wrong when called by hand:

- cutscene cameras and cutscenes (Play_CreateSubCamera, func_80169AFC, Play_ClearCamera, Cutscene_StartManual,
  Cutscene_StopManual, Player_SetCsActionWithHaltedActors): ModBossCam;
- quakes (Quake_Request, Actor_RequestQuakeAndRumble: the game's shakes only the main camera): ModBoss_Quake, or a
  sway of an actor's own, the effects kit's ModBoss_QuakeEx (src/kit/mod_fx.inc.c);
- screen distortions (Distortion_Request: never ended by their callers, and on in a time stop): the effects kit's
  ModBoss_Distort, ended by its actor and taken off by the kit in stopped time, or the world's warp, ModBossWarp (the
  overlay kit src/kit/mod_boss_warp.inc.c); the screen's tint (writes to gPlayVisMonoColor: the game's own sepia
  shares it): ModScreen_Tint, owned;
- the screen's fill (Play_FillScreen: one register, which Player's respawn and room fades run on as a speed, so a write
  in the middle of one holds Link for good): ModBossFlash, owned;
- title cards (TitleCard_InitBossName, and the card's state, titleCtx): ModBoss_ShowTitleEx (the kit copies the card,
  so the actor that shows it can go at once) and ModBoss_TitleShowing; a title that's a message
  (Message_DisplaySceneTitleCard): ModBoss_ShowTitleText, never over another message or in stopped time;
- themes (Audio_PlayBgm_StorePrevBgm, Audio_RestorePrevBgm): ModBoss_PlayTheme and ModBoss_EndTheme/_EndThemeSeq;
- Link's cutscene actions (Player_SetCsAction): ModHold_Begin/_End, or ModBossCam;
- an object streamed in by hand (DmaMgr_RequestAsync: freed under its DMA, or under the frame that drew it, or a DMA
  waited on twice, 12d09fc): ModObjStream;
- a song started on the main music by hand (SEQCMD_PLAY_SEQUENCE on SEQ_PLAYER_BGM_MAIN, or a scene's first music
  through gSaveContext.forcedSeqId: songs fighting over it, 353de84, 34a39a9, 12d09fc): the music arbiter
  (ModMusic_Want, ModMusic_Play), or the boss kit for a theme;
- a colour filter on an actor other than the caller (Actor_SetColorFilter: enemies use it as their stun timer):
  ModActor_Tint (src/mod_actor.h, src/code/z_mod_actor.c: only Link and an NPC the mod froze), ModLink_Tint for Link
  (owned), ModActor_Burn for a burning NPC (the effects kit, src/kit/mod_fx.inc.c);
- a game timer started by hand (Interface_StartTimer: the game's timers run on in a time stop, and two features
  would share one), or its state set by hand (a write to gSaveContext's timerStates, timerCurTimes, timerTimeLimits,
  timerStartOsTimes, timerStopTimes or timerPausedOsTimes: the kit reads a stopped state as its count-down run out,
  and holds the timer in a time stop by its state): the HUD's timer, ModTimer (src/mod_timer.h,
  src/code/z_mod_timer.c, src/kit/mod_timer.inc.c);
- a continuous sound played once: a sound effect whose sequence 0 layer loops forever (tools/check_sfx.py's
  looping_sfx, from the decomp's sequence 0) named without `- SFX_FLAG` in a call with no actor's position
  (Audio_PlaySfx, Audio_PlaySfx_2, a call given gSfxDefaultPos, or Audio_PlaySfx_AtPos* at anything but an actor's
  projectedPos), in a file with no AudioSfx_StopById of it: it plays until it's stopped, as the play test's stuck-sound
  watch sees (tools/playtest/route.py, watch_stuck_sounds). At an actor's position it stops with the actor;
- the old fight flags gModBossFight and gModSecondFight, which are gone: ModBoss_FightOn() and ModBossFight. These
  fail in the kit too.

The rules below have owners of their own (RULES: the files that may make the call), and the rest of the boss kit is
counted like any other file, so the kit's own sites can move onto their owner too (docs/handoff/kit-alignment, X10):

- the main music or the fanfare stopped (SEQCMD_STOP_SEQUENCE on SEQ_PLAYER_BGM_MAIN or SEQ_PLAYER_FANFARE), a fanfare
  played (Audio_PlayFanfare) or the main music's volume set (Audio_SetMainBgmVolume) by hand: the music arbiter and
  the boss kit's themes;
- a scene change by hand (a write to transitionTrigger or nextEntrance): the scene mailbox (src/mod_scene.h);
- a picture drawn on the HUD by hand (anything drawn on the overlay display list, OVERLAY_DISP or a graphics context's
  overlay.p, however it's drawn: a texture or a filled rectangle, by a helper handed &OVERLAY_DISP; counted once a
  function): the HUD's stack (z_mod_hud.c, and its meter, src/kit/mod_hud_meter.inc.c) and the boss kit's bar and card
  (z_mod_boss_show.c);
- the game's dust and smoke (func_800B0F18, func_800B3030): the effects kit (z_mod_boss_show.c, mod_boss_show.h's
  ModFx_Dust, and its overlay kit src/kit/mod_fx.inc.c);
- the main camera put on another actor by hand (Camera_SetFocalActor: left on an actor that's gone, it follows
  freed memory): ModCam_Follow (src/kit/mod_cam_follow.inc.c), given back to Link as its user ends;
- a raycast or wall test by hand (BgCheck_Entity*): the terrain kit (src/mod_boss_terrain.h, ModBoss_ProbeGround);
- Link's animation set by hand (PlayerAnimation_Change on Player's skelAnime or skelAnimeUpper: GET_PLAYER, a
  `player`, a cast to Player* or any name the file declares as a Player*): ModBoss_PlayerAct (src/mod_boss_link.h, and
  its overlay kit src/kit/mod_link_act.inc.c), or at a vehicle's wheel ModVehicle_LinkAnim (src/kit/mod_vehicle.inc.c);
- the pad read by hand (CONTROLLER1 to CONTROLLER4, or a game state's input[] read directly): the input arbiter
  (src/mod_input.h; the title screen's stays);
- the day's clock stopped or started by hand (Environment_StopTime, Environment_StartTime: one switch with no owner,
  so a feature that started it again started a clock another had stopped): the clock's holds, ModClock_Hold and
  _Release (src/mod_timer.h, src/code/z_mod_timer.c);
- an actor frozen by hand (a write to its freezeTimer): ModActor_Freeze (src/mod_actor.h; ModActor_Unfreeze for a
  hold of the caller's own it tops up every frame), ModStatus (the kit's stuns and ice, a boss's or an enemy's) and
  ModHitStop (a heavy blow's moment: the trail kit, src/kit/mod_boss_trail.inc.c);
- an actor of the mod's spawned by hand (Actor_Spawn, Actor_SpawnAsChild or Actor_SpawnAsChildAndCutscene of an
  ACTOR_ id marked `// Mod` in the actor table, named anywhere in the id's argument, through a cast or a ternary, or
  by a name the file sets to one: it stays in its room, and the room change kills it): ModActor_Spawn
  (src/mod_boss_spawn.h, MOD_SPAWN_ALL_ROOMS for a companion) or a place line;
- the ocarina's staff opened or its notes and songs read by hand (Message_DisplayOcarinaStaff,
  AudioOcarina_GetPlayingStaff, ocarinaAvailableSongs, lastPlayedSong: the truck's horn kept its own buffer of buttons,
  so a bent note counted): the songs' registry (src/mod_song.h: a line of mod_songs.def, ModSong_OpenFreePlay for
  another instrument) and the kit's note (ModNote_Song);
- the scene's light written by hand (adjLightSettings: the burned town's wrote it beside a boss's weather, which saves
  and puts back exactly these): ModBossWeather (src/mod_boss_terrain.h), a boss's or a module's;
- Link moved by hand (a write through a Player pointer, GET_PLAYER or a name the file declares a Player*, to his
  actor's world.pos, prevPos, home.pos, velocity, speed, or his speedXZ, fallStartHeight or fallDistance, by `=` or a
  Math_ step on its address: a jump, a glide or a blink written by hand fought Player's own and every other feature's):
  Link's movement requests (src/mod_link.h: ModLink_RequestJump, _AirVelocity, _FallLimit, _FallScale...,
  src/code/z_mod_link_move.c), the dash kit (src/kit/mod_link_dash.inc.c), and the kit pieces that put him somewhere
  (ModBoss_MovePlayer, a hold's stop, a grab, a room's walls, a vehicle's seat, a cutscene's place);
- a dash asked by hand (ModLink_Dash): the dash kit's ModLinkDash_Try (src/kit/mod_link_dash.inc.c), which makes its
  checks first (a wall, safe ground, room for him, a fight's playable area);
- the projection matrix changed by hand (G_MTX_PROJECTION: the view's own, loaded once a frame, which every actor drawn
  after it goes through): ModActor_ReshapeBegin and _End (src/mod_actor.h, src/code/z_mod_actor.c), from a drawActor
  row, which put it back after the one actor;
- the game's colour filter called by hand (func_800AE434, func_800AE5A0, func_800AE5E4, func_800AE778, func_800AE8EC:
  the hit flash's fog, which an actor's own filter sets around its draw), or the fog's colour set in the code segment
  (gDPSetFogColor in src/code/z_mod_*.c, where a drawActor row draws for another actor; an overlay's own draw may fog
  itself): ModActor_ColourBegin and _End (src/mod_actor.h, src/code/z_mod_actor.c), from a drawActor row, which give
  way to the actor's own filter and put the scene's fog back after it;
- Player's weapon fields read by hand (meleeWeaponInfo, meleeWeaponState, meleeWeaponQuads, meleeWeaponAnimation,
  meleeWeaponEffectIndex, through `.` or `->`, each one counted: they're written at his draw, so a read is a frame
  behind his pose, and a blade's line can turn his swing into something else): the swing kit
  (src/kit/mod_blade_swing.inc.c: ModBladeSwing_Update, _Edge, _Reaches) and the blade registry
  (src/code/z_mod_blade.c), and the boss kit's two counted sites (ModBoss_PlayerSituation's jump attack,
  ModBoss_PlayerDeflects' blade);
- the way back's respawn data named by hand (RESPAWN_MODE_UNK_3: Play_SetRespawnData into it, or respawn[] read or
  written: the way back's door, an ARRIVE exit and a round trip all land Link by it, and a fourth writer would send
  an exit 0xFFFF elsewhere): the place kit (src/code/z_mod_place.c: MODPLACE_WAY_BACK, MODPLACE_ARRIVE,
  ModPlace_MarkReturn and _GoReturn);
- the scene about to be entered turned into another (ModScene_EnterInstead) anywhere but a function that is an
  onSceneEnter row of sModules (src/code/z_mod_hooks.c): it writes the save's entrance, which only Play_Init's point,
  before the scene's file is read, may change;
- a round trip's return (ModPlace_GoReturn) in a file that asks no mailbox bit (ModScene_Arrived, or a header's macro
  of it, ModScene_InFlashback) that a file calling ModPlace_MarkReturn carries (ModScene_Carry): a return with no mark
  of its own would take Link to whatever the respawn data last held;
- Link hidden by hand (PLAYER_STATE2_20000000, which Player_Draw skips him by, and which Player never clears itself):
  the cutscene camera's hideLink (src/code/z_mod_boss_cam.c), which sets it only while its cutscene holds him and
  clears it at its End only if it set it; the colossus's seat is the counted site (it moves onto the vehicle kit);
- Link's body changed by hand (a write to a Player's ageProperties: his age row, which his camera, ledges and legs read):
  the body kit (src/code/z_mod_body.c: ModBody_Age; its overlay kit src/kit/mod_body_draw.inc.c: ModBody_Become's
  work), and the giant's two (src/code/z_mod_giant.c,
  the giant's actor ovl_En_Kyojin), which keep the row they found and put it back;
- Link drawn as another skeleton by hand (a write to a skelAnime's skeleton, the game's gPlayerSkeletons named, or
  segment 0x0E taken: gSPSegment on 0x0E or MODBODY_SEGMENT, gSegments[0x0E] read or written; 0x0E is gGfxMasterDL,
  which the body kit lends a piece's object around Player's skeleton draw and gives back after it): the body kit only
  (src/code/z_mod_body.c: ModBody_DrawBegin and _DrawEnd, and their work in its overlay kit
  src/kit/mod_body_draw.inc.c; a second piece of an OWN body's own inside the lend, Mario's far body, its overlay kit
  src/kit/mod_body_segment.inc.c, which was ModBody_OwnSegment in z_mod_body.c until phase 9's join);
- Link's places written by hand (a Player's bodyPartsPos, leftHandWorld, rightHandWorld, focus or feetPos, which his
  limb callbacks write as he's drawn): an OWN body's draw, its second writer (Mario's, src/kit/mod_mario_draw.inc.c).

A lint reads spellings, not meaning: an id from a table, or Link reached through a pointer that isn't declared a
Player*, still passes. The rules read the spellings the mod uses and the ones a hand would reach for next.

Comments and strings don't count. Today's sites outside the kit are in ALLOWED, by file and call with their count,
and that list may only shrink: a new site fails, and so does an allowed one that's gone (lower or remove its line, so
the list stays exact). Move a site onto the kit rather than adding a line.

Usage: check_kit_calls.py <mod dir> [decomp dir]   (the decomp's sequence 0 for the looping sounds; <mod>/decomp
                                                    without one)
"""

import re
import sys
from pathlib import Path

# The boss kit: mod_boss.h and z_mod_boss.c, its parts by domain, mod_boss_<domain>.h and z_mod_boss_<domain>.c, and
# its overlay kits, src/kit/mod_boss_<piece>.inc.c (compiled into the boss that includes one)
KIT_FILES = re.compile(r"src/mod_boss(_\w+)?\.h|src/code/z_mod_boss(_\w+)?\.c|src/kit/mod_boss_\w+\.inc\.c")
HOLD = {"src/mod_hold.h", "src/code/z_mod_hold.c"}
OBJSTREAM = {"src/mod_objstream.h", "src/code/z_mod_objstream.c"}

# Call: what to use instead
KIT_ONLY = {
    "Play_CreateSubCamera": "ModBossCam",
    "func_80169AFC": "ModBossCam (this one wipes every sub-camera)",
    "Play_ClearCamera": "ModBossCam",
    "Cutscene_StartManual": "ModBossCam",
    "Cutscene_StopManual": "ModBossCam",
    "Player_SetCsActionWithHaltedActors": "ModBossCam",
    "Actor_RequestQuakeAndRumble": "ModBoss_Quake",
    "Quake_Request": "ModBoss_Quake (or the effects kit's ModBoss_QuakeEx for a kind of its own: a slow sway)",
    "Distortion_Request": "the effects kit's ModBoss_Distort (src/kit/mod_fx.inc.c): held by its actor, ended by it "
                          "(ModBoss_SwayEnd, in Destroy too), taken off in stopped time; or the world's warp, "
                          "ModBossWarp (src/kit/mod_boss_warp.inc.c)",
    "Play_FillScreen": "ModBossFlash (the kit's owned fill, which gives way to Player's fades)",
    "TitleCard_InitBossName": "ModBoss_ShowTitleEx (or ModBoss_ShowTitle)",
    "titleCtx": "ModBoss_TitleShowing (and no actor waits for a card: it's the kit's copy)",
    "Message_DisplaySceneTitleCard": "ModBoss_ShowTitleText (a title that's a message: never over another message "
                                     "or in stopped time)",
    "Audio_PlayBgm_StorePrevBgm": "ModBoss_PlayTheme",
    "Audio_RestorePrevBgm": "ModBoss_EndTheme or ModBoss_EndThemeSeq",
}
HOLD_ONLY = {"Player_SetCsAction": "ModHold_Begin/_End (or ModBossCam in a boss cutscene)"}
OBJSTREAM_ONLY = {"DmaMgr_RequestAsync": "ModObjStream (mod_objstream.h): an object streamed into an actor's buffer"}
MUSIC = {"src/mod_music.h", "src/code/z_mod_music.c"}
# The colour filter on an actor that isn't the caller: ModActor_Tint (and ModLink_Tint on it), and the effects kit's
# burn (src/kit/mod_fx.inc.c, an overlay kit)
TINT = {"src/code/z_mod_actor.c", "src/kit/mod_fx.inc.c"}
# An actor's own sway and ripple (ModBoss_QuakeEx, ModBoss_Distort): the effects kit's, which the boss kit takes off in
# A time stop (ModBossCam_Keep)
FX = "src/kit/mod_fx.inc.c"
FX_ONLY = {"Quake_Request", "Distortion_Request"}
TIMER = {"src/mod_timer.h", "src/code/z_mod_timer.c", "src/kit/mod_timer.inc.c"}
TIMER_WRITE = "a game timer's state set by hand (timerStates and the rest)"
TIMER_ONLY = {"Interface_StartTimer": "ModTimer_Start (mod_timer.h): the HUD's timer, owned, held still by a time stop",
              TIMER_WRITE: "ModTimer_Start and ModTimer_Stop (mod_timer.h): the kit owns the timer's state"}
MAIN_MUSIC = "SEQCMD_PLAY_SEQUENCE (the main music)"
FORCED_SEQ = "forcedSeqId"
MUSIC_ONLY = {MAIN_MUSIC: "ModMusic_Want or ModMusic_Play (mod_music.h), or the boss kit's ModBoss_PlayTheme",
              FORCED_SEQ: "ModMusic_Want from an onSceneStart (mod_music.h)"}
GONE = {"gModBossFight": "ModBoss_FightOn() or the boss's ModBossFight",
        "gModSecondFight": "ModBoss_FightOn() or the boss's ModBossFight"}
LOOPING = "a looping sound played once (no actor's position, no AudioSfx_StopById)"

# The rules with owners of their own: (name, what to use instead, the files that may make the call). Their sites are
# found by rule_sites below; the boss kit isn't exempt from them unless it's an owner
MUSIC_STOP = "SEQCMD_STOP_SEQUENCE (the main music or the fanfare)"
SCENE_GO = "transitionTrigger or nextEntrance ="
HUD_RECT = "the HUD drawn on by hand (OVERLAY_DISP)"
BGCHECK = "BgCheck_Entity*"
PLAYER_ANIM = "PlayerAnimation_Change (Player's skelAnime)"
FREEZE = "freezeTimer ="
MOD_SPAWN = "Actor_Spawn (an actor of the mod's)"
PAD = "the pad read by hand (CONTROLLER1, a game state's input)"
FREE_PLAY = "the ocarina's staff or its songs by hand (Message_DisplayOcarinaStaff, lastPlayedSong)"
LIGHT = "the scene's light by hand (adjLightSettings)"
LINK_MOVE = "Link moved by hand (his place, speed or fall written through a Player pointer)"
LINK_DASH = "ModLink_Dash"
RESHAPE = "G_MTX_PROJECTION (the view's projection changed by hand)"
COLOUR = "the game's colour filter by hand (func_800AE434 and its kind, or the fog's colour in the code segment)"
WEAPON = "Player's weapon fields by hand (meleeWeaponInfo, meleeWeaponState, meleeWeaponQuads...)"
RESPAWN_RETURN = "the way back's respawn data by hand (RESPAWN_MODE_UNK_3)"
ENTER_INSTEAD = "ModScene_EnterInstead (outside an onSceneEnter row)"
HIDE_LINK = "Link hidden by hand (PLAYER_STATE2_20000000, which Player_Draw skips him by)"
BODY_AGE = "Link's age row by hand (a Player's ageProperties written)"
BODY_DRAW = "Link's skeleton or segment 0x0E by hand (skelAnime.skeleton, gPlayerSkeletons, gSegments[0x0E])"
BODY_PLACES = ("Link's places by hand (a Player's bodyPartsPos, leftHandWorld, rightHandWorld, focus or feetPos "
               "written)")
# Link's places, as a Player pointer reaches them: what Player's limb callbacks write as he's drawn
PLACE_FIELDS = (r"(?:bodyPartsPos|leftHandWorld|rightHandWorld|actor\s*\.\s*focus|actor\s*\.\s*shape\s*\.\s*feetPos)"
                r"\b(?:\s*\[[^\]]*\])?(?:\s*\.\s*\w+)*")
GO_RETURN = "ModPlace_GoReturn with no mark of its own (no mailbox bit a ModPlace_MarkReturn's file carries)"
# Link's motion fields, as a Player pointer reaches them (his actor's place and speeds, his own speed and fall)
LINK_FIELDS = (r"(?:actor\s*\.\s*)?(?:world\s*\.\s*pos|velocity|prevPos|home\s*\.\s*pos|speed|speedXZ"
               r"|fallStartHeight|fallDistance)\b(?:\s*\.\s*[xyz]\b)?")
# The Math_ steps that write their first argument
MATH_WRITES = r"Math_(?:Vec3f_Copy|StepToF|SmoothStepToF|ApproachF|ApproachZeroF|AsymStepToF)"
# The effects kit: the boss kit's (mod_boss_show.h) and its overlay kit for effects only a few actors make (FX)
EFFECTS = {"src/code/z_mod_boss_show.c", "src/mod_boss_show.h", FX}
MUSIC_OWNERS = MUSIC | {"*kit"}
RULES = {
    MUSIC_STOP: ("ModMusic (mod_music.h: an owner's song stops when it's no longer wanted), or the boss kit's "
                 "ModBoss_EndTheme", MUSIC_OWNERS),
    "Audio_PlayFanfare": ("the music arbiter or the boss kit (a kit piece for a fanfare: add it there)", MUSIC_OWNERS),
    "Audio_SetMainBgmVolume": ("the music arbiter or the boss kit's theme (a kit piece for the music's volume: add it "
                               "there)", MUSIC_OWNERS),
    SCENE_GO: ("the scene mailbox (mod_scene.h: a kit piece for a scene change, ModScene_Go)",
               {"src/mod_scene.h", "src/code/z_mod_scene.c"}),
    HUD_RECT: ("ModHud_Hint or ModHud_Number (mod_hud.h): the HUD's stack keeps two features' pictures apart",
               {"src/code/z_mod_hud.c", "src/mod_hud.h", "src/code/z_mod_boss_show.c", "src/kit/mod_hud_meter.inc.c"}),
    "func_800B0F18": ("the effects kit (mod_boss_show.h: ModFx_Dust, ModFx_DustRing; src/kit/mod_fx.inc.c: "
                      "ModFx_Steam)",
                      EFFECTS),
    "func_800B3030": ("the effects kit (mod_boss_show.h: ModFx_Vanish)", EFFECTS),
    "Camera_SetFocalActor": ("ModCam_Follow (src/kit/mod_cam_follow.inc.c): the main camera on another actor, "
                             "given back to Link as its user ends", {"src/kit/mod_cam_follow.inc.c"}),
    BGCHECK: ("ModBoss_ProbeGround and the terrain kit (mod_boss_terrain.h)",
              {"src/code/z_mod_boss_terrain.c", "src/mod_boss_terrain.h", "src/kit/mod_boss_arena.inc.c",
               "src/kit/mod_boss_fx.inc.c"}),
    PLAYER_ANIM: ("ModBoss_PlayerAct (mod_boss_link.h), under the kit's hold, or ModVehicle_LinkAnim at a vehicle's "
                  "wheel (src/kit/mod_vehicle.inc.c)",
                  {"src/code/z_mod_boss_link.c", "src/mod_boss_link.h", "src/kit/mod_link_act.inc.c",
                   "src/kit/mod_vehicle.inc.c"}),
    PAD: ("the input arbiter (mod_input.h: an owner in sOwners, ModInput_Claim and ModInput_Pressed)",
          {"src/code/z_mod_input.c", "src/mod_input.h"}),
    "Environment_StopTime": ("ModClock_Hold (mod_timer.h): the day's clock, held by owners, or a fight's "
                             "MODBOSSFIGHT_HOLD_CLOCK", TIMER),
    "Environment_StartTime": ("ModClock_Release (mod_timer.h): it runs again once its last owner lets go",
                              TIMER),
    FREEZE: ("ModActor_Freeze (mod_actor.h), ModStatus for the kit's stuns and ice, or ModHitStop for a heavy blow",
             {"src/code/z_mod_actor.c", "src/mod_actor.h", "src/kit/mod_boss_trail.inc.c", "src/mod_boss_combat.h"}),
    MOD_SPAWN: ("ModActor_Spawn (mod_boss_spawn.h: MOD_SPAWN_ALL_ROOMS for a companion), or a place line",
                {"src/code/z_mod_boss_spawn.c", "src/mod_boss_spawn.h", "src/code/z_mod_place.c"}),
    FREE_PLAY: ("a line of the songs' registry (mod_song.h; ModSong_OpenFreePlay for an instrument of the mod's own), "
                "taken with ModNote_Song", {"src/code/z_mod_song.c", "src/mod_song.h", "src/code/z_mod_boss_spawn.c"}),
    LIGHT: ("ModBossWeather (mod_boss_terrain.h): a boss's, or a module's own held while something lasts",
            {"src/code/z_mod_boss_terrain.c", "src/mod_boss_terrain.h"}),
    LINK_MOVE: ("Link's movement requests (mod_link.h: ModLink_RequestJump, _AirVelocity, _FallLimit, _FallScale, "
                "_SpeedFloor...), the dash kit (src/kit/mod_link_dash.inc.c), or ModBoss_MovePlayer to put him "
                "somewhere", {"src/code/z_mod_link_move.c", "src/code/z_mod_link.c", "src/code/z_mod_boss.c",
                              "src/code/z_mod_boss_terrain.c", "src/kit/mod_boss_arena.inc.c", "src/code/z_mod_hold.c",
                              "src/kit/mod_link_act.inc.c",
                              "src/kit/mod_vehicle.inc.c", "src/kit/mod_boss_grab.inc.c",
                              "src/kit/mod_boss_room.inc.c", "src/kit/mod_link_dash.inc.c"}),
    LINK_DASH: ("ModLinkDash_Try (src/kit/mod_link_dash.inc.c): its checks first", {"src/mod_link.h",
                "src/code/z_mod_link_move.c", "src/kit/mod_link_dash.inc.c"}),
    RESHAPE: ("ModActor_ReshapeBegin and _End (mod_actor.h), from a drawActor row: another shape for one actor, the "
              "view's projection put back after it", {"src/code/z_mod_actor.c"}),
    COLOUR: ("ModActor_ColourBegin and _End (mod_actor.h), from a drawActor row: another colour for one actor, the "
             "scene's fog put back after it (a filter on the caller is Actor_SetColorFilter)",
             {"src/code/z_mod_actor.c"}),
    RESPAWN_RETURN: ("the place kit (mod_place.h: a door's or a threshold's MODPLACE_WAY_BACK, an EXIT's "
                     "MODPLACE_ARRIVE, or a round trip's ModPlace_MarkReturn and _GoReturn): the way back reads it",
                     {"src/code/z_mod_place.c"}),
    ENTER_INSTEAD: ("a function that is an onSceneEnter row of sModules (z_mod_hooks.c): Play_Init's, before the "
                    "scene's file is read; anywhere else, ModScene_Go or _Redirect", {"src/code/z_mod_scene.c",
                                                                                     "src/mod_scene.h"}),
    GO_RETURN: ("ModPlace_MarkReturn in the actor that sends Link (mod_place.h), which carries a mailbox bit "
                "(ModScene_Carry) that the file calling ModPlace_GoReturn asks with ModScene_Arrived (or a macro of "
                "it, ModScene_InFlashback)", {"src/code/z_mod_place.c", "src/mod_place.h"}),
    HIDE_LINK: ("a cutscene's hideLink (mod_boss_cam.h: MODBOSSCAM_HIDE, set before ModBossCs_Begin), which hides him "
                "only while it holds him and shows him again at its End", {"src/code/z_mod_boss_cam.c"}),
    WEAPON: ("the swing kit (src/kit/mod_blade_swing.inc.c: ModBladeSwing_Update for a swing begun, _Edge for the "
             "blade's edge, _Reaches for whether it reaches an actor), or the blade registry's queries (mod_blade.h)",
             {"src/code/z_mod_blade.c", "src/kit/mod_blade_swing.inc.c"}),
    BODY_AGE: ("the body kit (mod_body.h: ModBody_Become; ModBody_Age at Player_Init)",
               {"src/code/z_mod_body.c", "src/kit/mod_body_draw.inc.c"}),
    BODY_DRAW: ("the body kit (mod_body.h: a line of src/mod_bodies.def, drawn by ModBody_DrawBegin and _DrawEnd; a "
                "second piece inside an OWN draw's lend, ModBodySegment_Own)",
                {"src/code/z_mod_body.c", "src/kit/mod_body_draw.inc.c", "src/kit/mod_body_segment.inc.c"}),
}
# Where each spawn call names its actor (the argument's place)
SPAWN_ID_ARG = {"Actor_Spawn": 2, "Actor_SpawnAsChild": 3, "Actor_SpawnAsChildAndCutscene": 2}
WRITE = r"\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)"
MONO = "gPlayVisMonoColor ="
FILTER = "Actor_SetColorFilter (another actor)"

# Today's sites outside the kit: (file, call): count. May only shrink.
# A branch that started before a rule came in and rebuilds a file listed here (the second boss's rebuild, the disguise
# spawned only while worn, the story's moon fix were in flight when X10 froze these counts) is merged with check.sh
# run at once: each error names the file, the rule and both counts. A count that went down is lowered to the rebuilt
# file's; one that went up is a site the rebuild moves onto its kit piece before the merge lands, never a raised line.
ALLOWED = {
    # The rules with owners of their own (RULES), each frozen at its count when it was added (X10): the kit-alignment
    # batches move these onto their kit pieces (docs/handoff/kit-alignment/AUDIT.md), and the lines only go down.
    # The pad read by hand. The title screen's options (z_mod_dev.c) stay; the rest moved onto the arbiter (the truck's
    # and the flyer's are the vehicle kit's controls now, the disguise's its owner's: patch-tools-disguise-input)
    ("src/code/z_mod_dev.c", PAD): 1,
    # Player's weapon fields, frozen when the swing kit came in (phase 3): the boss kit's jump attack in
    # ModBoss_PlayerSituation (his swing's state and its animation) and ModBoss_PlayerDeflects' blade (its state, tip and
    # base). They move onto the swing kit's queries, never a new site
    ("src/code/z_mod_boss.c", WEAPON): 3,
    ("src/code/z_mod_boss_combat.c", WEAPON): 4,
    # (The boss kit's raycasts are the terrain kit's, ModBoss_LineSolid and ModBoss_SceneFaceBetween; the boss room's
    # doorways and warp are held with ModActor_Freeze and let go with ModActor_Unfreeze; the giant's body and the
    # colossus come by ModActor_Spawn; the Salesman's dance is a person of the mod's own, put in by a place line)
}


def strip_c(text):
    """The text with its comments, strings and character constants blanked out (lines kept where they were)"""
    def blank(m):
        s = m.group(0)
        if s[0] == "/":
            return re.sub(r"[^\n]", " ", s)
        return s[0] + re.sub(r"[^\n]", " ", s[1:-1]) + s[-1]
    return re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^\\"\n])*"|\'(?:\\.|[^\\\'\n])*\'', blank, text, flags=re.S)


def strip_c_keep_defines(text):
    """The text with its comments blanked out (a header's macros read as written)"""
    return re.sub(r"//[^\n]*|/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)


def first_argument(text, start):
    """The first argument of the call whose '(' is at text[start]"""
    depth = 0
    for i in range(start, len(text)):
        c = text[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i].strip()
        elif c == "," and depth == 1:
            return text[start + 1:i].strip()
    return ""


def arguments(text, start):
    """The arguments of the call whose '(' is at text[start], each stripped"""
    depth, args, begin = 0, [], start + 1
    for i in range(start, len(text)):
        c = text[i]
        if c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if depth == 0:
                return args + [text[begin:i].strip()]
        elif c == "," and depth == 1:
            args.append(text[begin:i].strip())
            begin = i + 1
    return args


def top_block(code, pos):
    """Where the top-level braced block (a function's body) holding code[pos] begins (-1 outside every block)"""
    depth, start = 0, -1
    for i, c in enumerate(code[:pos]):
        if c == "{":
            if depth == 0:
                start = i
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                start = -1
    return start


def function_name(code, pos):
    """The name of the function whose body holds code[pos] ("" outside every function)"""
    start = top_block(code, pos)
    m = re.search(r"\b(\w+)\s*\([^;{}]*\)\s*$", code[:start]) if start >= 0 else None
    return m.group(1) if m else ""


def on_scene_enter_rows(mod):
    """The functions that are onSceneEnter rows of sModules (src/code/z_mod_hooks.c's MODHOOK_AT entries)"""
    hooks = mod / "src/code/z_mod_hooks.c"
    return set(re.findall(r"\bMODHOOK_AT\s*\(\s*onSceneEnter\s*,\s*(\w+)\s*\)",
                          strip_c(hooks.read_text()) if hooks.exists() else ""))


def arrived_macros(texts):
    """{macro: MOD_CARRY_ bit} of the headers' `#define Name(...) ModScene_Arrived(MOD_CARRY_X)`
    (ModScene_InFlashback)"""
    found = {}
    for text in texts:
        for m in re.finditer(r"#define\s+(\w+)\s*\([^)]*\)\s*\(?\s*ModScene_Arrived\s*\(\s*(MOD_CARRY_\w+)\s*\)",
                             text):
            found[m.group(1)] = m.group(2)
    return found


def carry_asked(code, macros):
    """The MOD_CARRY_ bits a file's code asks with ModScene_Arrived, or with a macro of it"""
    asked = set(re.findall(r"\bModScene_Arrived\s*\(\s*(MOD_CARRY_\w+)\s*\)", code))
    for name, bit in macros.items():
        if re.search(r"\b" + name + r"\s*\(", code):
            asked.add(bit)
    return asked


def carry_marked(code):
    """The MOD_CARRY_ bits a file that calls ModPlace_MarkReturn carries (ModScene_Carry, _CarryValue): the round
    trips it begins (none for a file that never marks one)"""
    if not re.search(r"\bModPlace_MarkReturn\s*\(", code):
        return set()
    return set(re.findall(r"\bModScene_Carry(?:Value)?\s*\(\s*(MOD_CARRY_\w+)", code))


# Read once by main before the files are linted: the onSceneEnter rows, the mailbox's macros, and the bits the files
# that mark a round trip carry
enter_rows = set()
arrived_macros_found = {}
marked_bits = set()


def rule_sites(code, mod_actors):
    """(rule, position) for every site of the rules with owners of their own (RULES) in a file's code"""
    arrived_macros = arrived_macros_found
    found = []
    for m in re.finditer(r"\bSEQCMD_STOP_SEQUENCE\s*\(\s*SEQ_PLAYER_(?:BGM_MAIN|FANFARE)\b", code):
        found.append((MUSIC_STOP, m.start()))
    for m in re.finditer(r"\b(Audio_PlayFanfare|Audio_SetMainBgmVolume|func_800B0F18|func_800B3030"
                         r"|Environment_StopTime|Environment_StartTime|Camera_SetFocalActor)\b", code):
        found.append((m.group(1), m.start()))
    for m in re.finditer(r"\bCONTROLLER[1-4]\b|(?:\.|->)\s*input\b", code):
        found.append((PAD, m.start()))
    for m in re.finditer(r"\b(?:transitionTrigger|nextEntrance)" + WRITE, code):
        found.append((SCENE_GO, m.start()))
    hud = {}
    for m in re.finditer(r"\bOVERLAY_DISP\b|(?:\.|->)\s*overlay\s*\.\s*p\b", code):
        hud.setdefault(top_block(code, m.start()), m.start())
    for pos in hud.values():
        found.append((HUD_RECT, pos))
    for m in re.finditer(r"\bBgCheck_Entity\w*", code):
        found.append((BGCHECK, m.start()))
    links = set(re.findall(r"\bPlayer\s*\*\s*(?:const\s+)?(\w+)", code)) - {"const"}
    link = r"\bplayer\b|GET_PLAYER|\bPlayer\s*\*" + "".join(rf"|\b{n}\b" for n in sorted(links))
    for m in re.finditer(r"\bPlayerAnimation_Change\s*\(", code):
        args = arguments(code, m.end() - 1)
        if len(args) > 1 and re.search(link, args[1], re.I):
            found.append((PLAYER_ANIM, m.start()))
    who = (r"(?:\bGET_PLAYER\s*\([^()]*\)|\(\s*\(\s*Player\s*\*\s*\)[^()]*\)|\b(?:"
           + "|".join(re.escape(n) for n in sorted(links | {"player"})) + r")\b)\s*(?:->|\.)\s*" + LINK_FIELDS)
    for m in re.finditer(who + WRITE, code):
        found.append((LINK_MOVE, m.start()))
    for m in re.finditer(r"\b" + MATH_WRITES + r"\s*\(\s*&\s*" + who, code):
        found.append((LINK_MOVE, m.start()))
    for m in re.finditer(r"\bModLink_Dash\s*\(", code):
        found.append((LINK_DASH, m.start()))
    for m in re.finditer(r"\bG_MTX_PROJECTION\b", code):
        found.append((RESHAPE, m.start()))
    for m in re.finditer(r"\bfunc_800AE(?:434|5A0|5E4|778|8EC)\b", code):
        found.append((COLOUR, m.start()))
    for m in re.finditer(r"(?:\.|->)\s*meleeWeapon(?:Info|State|Quads|Animation|EffectIndex)\b", code):
        found.append((WEAPON, m.start()))
    for m in re.finditer(r"\bfreezeTimer" + WRITE, code):
        found.append((FREEZE, m.start()))
    for m in re.finditer(r"\b(?:Message_DisplayOcarinaStaff|AudioOcarina_GetPlayingStaff|ocarinaAvailableSongs"
                         r"|lastPlayedSong)\b", code):
        found.append((FREE_PLAY, m.start()))
    for m in re.finditer(r"\badjLightSettings\b", code):
        found.append((LIGHT, m.start()))
    for m in re.finditer(r"\bRESPAWN_MODE_UNK_3\b", code):
        found.append((RESPAWN_RETURN, m.start()))
    for m in re.finditer(r"\bPLAYER_STATE2_20000000\b", code):
        found.append((HIDE_LINK, m.start()))
    for m in re.finditer(r"(?:\.|->)\s*ageProperties\s*=(?!=)", code):
        found.append((BODY_AGE, m.start()))
    for m in re.finditer(who.replace(LINK_FIELDS, PLACE_FIELDS) + WRITE, code):
        found.append((BODY_PLACES, m.start()))
    for m in re.finditer(r"\b(?:" + MATH_WRITES + r")\s*\(\s*&\s*" + who.replace(LINK_FIELDS, PLACE_FIELDS)
                         + r"|\bMatrix_MultVec3f\s*\([^;]*?,\s*&\s*" + who.replace(LINK_FIELDS, PLACE_FIELDS)
                         + r"|\bActor_SetFeetPos\s*\(\s*&\s*" + who.replace(LINK_FIELDS, r"actor\b"), code):
        found.append((BODY_PLACES, m.start()))
    for m in re.finditer(r"\bskelAnime\s*\.\s*skeleton\s*=(?!=)|\bgPlayerSkeletons\b"
                         r"|\bgSPSegment\s*\([^;]*?,\s*(?:0[xX]0*[eE]|14|MODBODY_SEGMENT)\s*,"
                         r"|\bgSegments\s*\[\s*(?:0[xX]0*[eE]|14|MODBODY_SEGMENT)\s*\]", code):
        found.append((BODY_DRAW, m.start()))
    for m in re.finditer(r"\bModScene_EnterInstead\s*\(", code):
        if function_name(code, m.start()) not in enter_rows:
            found.append((ENTER_INSTEAD, m.start()))
    if re.search(r"\bModPlace_GoReturn\s*\(", code) and not (carry_asked(code, arrived_macros) & marked_bits):
        for m in re.finditer(r"\bModPlace_GoReturn\s*\(", code):
            found.append((GO_RETURN, m.start()))
    # Names the file sets to an actor of the mod's (`s16 id = ACTOR_EN_PSI;`, `id = cond ? ACTOR_A : ACTOR_B;`)
    named = {m.group(1) for m in re.finditer(r"\b(\w+)\s*=(?!=)([^;]*)", code)
             if mod_actors & set(re.findall(r"\bACTOR_\w+", m.group(2)))}
    for m in re.finditer(r"\b(" + "|".join(SPAWN_ID_ARG) + r")\s*\(", code):
        args = arguments(code, m.end() - 1)
        n = SPAWN_ID_ARG[m.group(1)]
        if len(args) > n and (mod_actors & set(re.findall(r"\bACTOR_\w+", args[n])) or
                              named & set(re.findall(r"\b\w+", args[n]))):
            found.append((MOD_SPAWN, m.start()))
    return found


def mod_actor_ids(decomp):
    """The ACTOR_ ids of the actor table's lines marked `// Mod` (the patched decomp's)"""
    table = decomp / "include/tables/actor_table.h"
    if not table.exists():
        return set()
    return set(re.findall(r"DEFINE_ACTOR\w*\(\s*\w+\s*,\s*(ACTOR_\w+)[^\n]*//\s*Mod\b", table.read_text()))


def owned(path, owners):
    """Whether a file is one of a rule's owners ("*kit": the boss kit's files)"""
    return path in owners or ("*kit" in owners and KIT_FILES.fullmatch(path) is not None)


def looping_sites(code, looping):
    """Lines of a file's calls that play a looping sound once with no actor's position, and no stop of it in the file"""
    if not looping:
        return []
    found = []
    for m in re.finditer(r"\b(" + "|".join(sorted(looping, key=len, reverse=True)) + r")\b(?!\s*-\s*SFX_FLAG)", code):
        if re.search(r"\bAudioSfx_StopById\s*\(\s*" + m.group(1) + r"\b", code):
            continue
        start = max(code.rfind(c, 0, m.start()) for c in ";{}") + 1
        statement = code[start:code.find(";", m.end())]
        if re.search(r"\bAudio_PlaySfx(_2)?\s*\(|\bgSfxDefaultPos\b", statement) or \
                (re.search(r"\bAudio_PlaySfx_AtPos\w*\s*\(", statement) and "projectedPos" not in statement):
            found.append(code.count("\n", 0, m.start()) + 1)
    return found


def sites(path, text, looping=None, mod_actors=frozenset()):
    """(call, line) for every kit-only use in a file"""
    code = strip_c(text)
    found = [(LOOPING, n) for n in looping_sites(code, looping)]

    def line(pos):
        return code.count("\n", 0, pos) + 1

    for rule, pos in rule_sites(code, mod_actors):
        found.append((rule, line(pos)))
    # The fog's colour in the code segment, where a drawActor row draws for another actor (an overlay's own draw may fog
    # itself: no other actor's draw is its)
    if re.fullmatch(r"src/code/z_mod_\w+\.c", path):
        for m in re.finditer(r"\bgDPSetFogColor\b", code):
            found.append((COLOUR, line(m.start())))

    names = "|".join(list(KIT_ONLY) + list(HOLD_ONLY) + list(OBJSTREAM_ONLY) + list(GONE) + [FORCED_SEQ] +
                     [n for n in TIMER_ONLY if n != TIMER_WRITE])
    for m in re.finditer(r"\b(" + names + r")\b", code):
        found.append((m.group(1), line(m.start())))
    for m in re.finditer(r"\bSEQCMD_PLAY_SEQUENCE\s*\(\s*SEQ_PLAYER_BGM_MAIN\b", code):
        found.append((MAIN_MUSIC, line(m.start())))
    for m in re.finditer(r"\btimer(?:States|CurTimes|TimeLimits|StartOsTimes|StopTimes|PausedOsTimes)\s*\[[^]=;]*\]\s*"
                         r"(?:[-+*/|&^]?=(?!=)|\+\+|--)", code):
        found.append((TIMER_WRITE, line(m.start())))
    for m in re.finditer(r"\bgPlayVisMonoColor\b(?:\s*\.\s*\w+)?\s*(?:[-+*/|&^]?=(?!=)|\+\+|--)", code):
        found.append((MONO, line(m.start())))
    for m in re.finditer(r"\bActor_SetColorFilter\s*\(", code):
        target = re.sub(r"\s+", "", first_argument(code, m.end() - 1))
        if target not in ("this", "&this->actor"):
            found.append((FILTER, line(m.start())))
    return found


def generated(f):
    """A file a generator writes (a *.inc.c headed "Generated by tools/", as check.sh's generated-file check reads it),
    checked against its generator instead: a hand-written *.inc.c (an overlay kit, src/kit/) is linted like any file"""
    if not f.name.endswith(".inc.c"):
        return False
    with open(f, errors="replace") as fh:
        return "Generated by tools/" in "".join(fh.readline() for _ in range(3))


def main():
    mod = Path(sys.argv[1])
    decomp = Path(sys.argv[2]) if len(sys.argv) > 2 else mod / "decomp"
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import check_sfx
    looping = set(check_sfx.looping_sfx(decomp))
    mod_actors = mod_actor_ids(decomp)
    counts = {}
    where = {}
    errors = []
    files = [f for f in sorted(list((mod / "src").rglob("*.c")) + list((mod / "src").rglob("*.h"))) if not generated(f)]
    enter_rows.update(on_scene_enter_rows(mod))
    arrived_macros_found.update(arrived_macros(strip_c_keep_defines(f.read_text()) for f in files
                                               if f.suffix == ".h"))
    for f in files:
        marked_bits.update(carry_marked(strip_c(f.read_text())))
    for f in files:
        path = f.relative_to(mod).as_posix()
        for call, line in sites(path, f.read_text(), looping, mod_actors):
            if call in GONE:
                errors.append(f"{path}:{line}: {call} is gone: use {GONE[call]}")
                continue
            if call in RULES:
                if owned(path, RULES[call][1]):
                    continue
            elif KIT_FILES.fullmatch(path) or (call in HOLD_ONLY and path in HOLD) or \
                    (call in OBJSTREAM_ONLY and path in OBJSTREAM) or (call in MUSIC_ONLY and path in MUSIC) or \
                    (call in TIMER_ONLY and path in TIMER) or (call == FILTER and path in TINT) or \
                    (call in FX_ONLY and path == FX):
                continue
            counts[(path, call)] = counts.get((path, call), 0) + 1
            where.setdefault((path, call), []).append(line)

    for key in sorted(set(counts) | set(ALLOWED)):
        path, call = key
        have, allowed = counts.get(key, 0), ALLOWED.get(key, 0)
        lines = ", ".join(str(n) for n in where.get(key, []))
        if have > allowed:
            instead = KIT_ONLY.get(call) or HOLD_ONLY.get(call) or OBJSTREAM_ONLY.get(call) or MUSIC_ONLY.get(call) or \
                TIMER_ONLY.get(call) or RULES.get(call, ("",))[0]
            if call == LOOPING:
                instead = ("- SFX_FLAG every frame it's wanted, an actor's position (it stops with the actor), or "
                           "AudioSfx_StopById at its cue's end: it plays until it's stopped")
            elif call == MONO:
                instead = "ModScreen_Tint (mod_boss_show.h): the screen's tint, owned, giving way to the game's sepia"
            elif call == FILTER:
                instead = ("a filter on the caller only (`this` or `&this->actor`): other actors use theirs as a timer; "
                           "Link's is ModLink_Tint, a frozen NPC's ModActor_Tint or ModActor_Burn")
            outside = "its kit" if call in RULES else "the kit"
            errors.append(f"{path}:{lines}: {call} outside {outside} ({have}, {allowed} allowed): use {instead}")
        elif have < allowed:
            errors.append(f"{path}: {call}: {allowed} allowed but {have} left: lower its line in ALLOWED "
                          "(tools/check_kit_calls.py), so the list stays exact")
    for e in errors:
        print(f"error: kit-only calls: {e}", file=sys.stderr)
    if errors:
        sys.exit(1)
    print(f"== {sum(counts.values())} allowed sites outside the kit, in {len({p for p, _ in counts})} files")


if __name__ == "__main__":
    main()
